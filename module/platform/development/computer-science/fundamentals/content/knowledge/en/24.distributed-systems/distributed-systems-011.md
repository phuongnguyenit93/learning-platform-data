# When to Keep a Single-Machine or Monolithic Architecture

A team of three developers is building a learning platform. The product needs account registration, lesson reading, assignment submission, grading, and progress tracking. In a design meeting, one developer proposes splitting the system into six microservices from week one: `identity-service`, `courses-service`, `progress-service`, `grading-service`, `notification-service`, and `analytics-service`. Another proposes starting with **one application with well-defined modules**, running on a right-sized server using a transactional database, and splitting only when there is evidence that it is needed.

The second choice is not necessarily outdated. In many cases, it is how you **reduce the number of failure-prone boundaries, keep business invariants easy to enforce, and increase the speed of learning from users**. However, a single machine cannot satisfy every need: resource limits, availability requirements across multiple failure domains, data sovereignty, geographic distribution, or independent scaling needs can all require distribution.

This lesson answers the question **"When should you keep a single-machine or monolithic architecture?"** using verifiable criteria rather than technology trends. In the **Distributed Systems** chapter of the **COMPUTER_SCIENCE_FUNDAMENTALS** module, we connect algorithmic thinking, complexity measurement, modular organization, memory management, operating systems, networking, and databases to understand **the real cost of a distributed boundary**.

One principle worth remembering:

> **There is no obligation to distribute a system simply because an application has many features. Distribute when the identified benefits outweigh the costs of coordination, operations, and recovery.**

After this lesson, you will be able to:

1. Distinguish between **a single machine**, **a single process**, **a monolith**, **a modular monolith**, **multiple replicas**, and **microservices**.
2. Explain why an in-process call differs in latency, failure modes, security, and consistency from **an RPC over the network**.
3. Evaluate requirements using **throughput, latency, CPU/RAM/I/O utilization, data volume, SLA/SLO, RPO/RTO, and budget**.
4. Apply **Little's law, Amdahl's law, queueing models, and RPC cost models** correctly within their assumptions.
5. Analyze the advantages of **local transactions, simpler programming, testing, debugging, and monolithic deployment**.
6. Recognize when a single machine/monolith becomes **a bottleneck, an oversized failure domain, or an unsuitable ownership boundary**.
7. Design a **modular monolith capable of gradual extraction**, without prematurely building a fake microservices network.
8. Plan a progression of **measure → optimize → scale vertically → replicate → split with targeted extraction**, while preserving reversibility.

## 1. First, what is the actual design question?

Discussions about monoliths vs. distributed systems often conflate three distinct decisions:

- **Code structure:** how are features organized into modules, packages, and interfaces?
- **Deployment unit:** one artifact/process, or multiple independently deployed services?
- **Runtime placement and state ownership:** one machine/one DB, multiple machines/replicas, or multiple independent data domains?

These three decisions are **related, but not identical**.

### 1.1. A large but well-organized application

~~~text
learning-platform application
  |
  +-- identity/
  +-- courses/
  +-- enrollment/
  +-- grading/
  +-- progress/
  +-- notifications/
  |
  +-- one deployable artifact
  +-- one primary transactional database
~~~

Modules can have internal APIs, separate tests, and explicit dependency rules. They can still be **built, released, and operated as a single unit**.

### 1.2. A system with few features that is still distributed

~~~text
API process -> Network -> Remote database
                         |
                         +-> Object storage
~~~

Even if the API has only one endpoint, it already has **distributed dependencies**: the DB can lose connectivity, retries can produce unknown outcomes, and latency differs from local function calls.

Therefore, saying "a monolith uses no network" is wrong. Many real-world monoliths call external databases, email providers, object storage, CDNs, or payment gateways.

### 1.3. Decisions should be stated in testable terms

Instead of:

> "Microservices are more modern, so we must use them."

Ask:

> "Under current and forecasted load, can one deployable and one transactional data cluster meet our SLOs? What costs appear when splitting capabilities, and which risks are actually reduced?"

Do not choose the number of services based on the number of product menus or database tables.

## 2. "Single machine", "monolith", and "distributed" are independent axes

### 2.1. Single machine

A physical or virtual machine has CPU, RAM, storage, networking, and an operating system. On it, you can run:

- One application process.
- Multiple application processes.
- A web server, worker, cache, and DB on the same host.
- Multiple containers, each running a process.

Running **multiple processes on the same machine** does not automatically provide fault tolerance if **the entire machine loses power**.

### 2.2. Monolith

A **monolith** is an organizational/deployment approach in which multiple application capabilities are packaged and released as one **primary unit**. It can be:

- **Messy monolith (big ball of mud):** every module edits shared data/code without boundaries.
- **Modular monolith:** a single deployable, but structured into modules with clear interfaces and ownership.

The label "monolith" **does not prove bad code**, just as the label "microservice" does not prove good modularity.

### 2.3. Multiple replicas of the same monolith

~~~text
               Load balancer
                /         \
               v           v
        Monolith A     Monolith B
                \         /
                 v       v
               Shared DB
~~~

This is an application **deployed as multiple replicas**, which has operational distribution while still remaining **one monolithic codebase/deployable**. Under appropriate assumptions, it can support load balancing, replacing a failed node, and rolling deployments.

### 2.4. Microservices

~~~text
Client
  |
  v
Gateway
  |-----> Identity service ---> Identity store
  |-----> Courses service ----> Courses store
  |-----> Grading service ----> Grading store
  |              |
  |              +----event/message----> Progress service
~~~

Services can have **independent deployment units, API contracts, and data ownership**. The benefits of independence come with costs in **networking, contracts, integration, and cross-service consistency**.

### 2.5. Two-axis comparison table

| Application structure | Deployment | Common in practice? | What to watch out for |
| --- | --- | --- | --- |
| Simple single codebase | Single machine | Yes | Shares the machine's failure domain |
| Modular monolith | Single machine | Yes | Modular boundaries and maintainability |
| Modular monolith | Multiple replicas | Yes | Session/state, DB, deployment coordination |
| Multiple services | Same machine | Yes in dev/edge | Still has IPC/process failures while sharing host failure |
| Multiple services | Multiple machines | Yes | Network partitions, discovery, tracing, coordination |
| Single backend service | Managed DB provider | Yes | Overall system still has distributed dependencies |

**Conclusion:** to make sound decisions, do not force a false dichotomy between "single machine or microservices." There are **many intermediate steps**.

## 3. What issues does a network boundary add?

An in-process function call:

~~~python
score = grading.grade(submission)
~~~

and an RPC/HTTP call:

~~~text
POST https://grading.internal/api/grade
~~~

may serve the same "grade submission" intent, but they **differ fundamentally in their failure model**.

### 3.1. Local function call

An internal call can:

- Pass references or objects according to the language interface.
- Share process memory.
- Return a result or raise an exception with runtime semantics.
- Be debugged within the same call stack.
- Participate in the same transaction/locking context if designed to do so.

However, local calls are not immune to **bugs, deadlocks, out-of-memory errors, or resource exhaustion**.

### 3.2. Call over the network

A call from service A to B adds:

- Encoding/serialization.
- Service-to-service authentication/authorization.
- DNS/service discovery/endpoint routing.
- Connect timeouts, TLS, connection pooling.
- Network latency, packet loss, retransmissions.
- Slow, crashed, or disconnected server B.
- Retries/circuit breakers/backpressure.
- API version compatibility between A and B.
- Distributed tracing.

A connection timeout **does not mean** the request was definitely not processed. Especially for **side effects** such as payments or score recording, the application needs **idempotency and reconciliation**.

### 3.3. Partial failure

Within a single process, when the process crashes, in-memory variables disappear together (aside from persisted durable data). In a multi-service system:

~~~text
Service A: running
Service B: running
Network A<->B: partitioned
Database: running
~~~

A does not know whether B executed the request, even though B is still running. **Some components can succeed while others fail**.

### 3.4. Distribution also introduces stale/divergent views over time

If identity and enrollment have separate databases, an enrollment permission change in identity will not necessarily appear immediately in enrollment. You must choose **consistency guarantees, event ordering, and transaction scopes**.

### 3.5. When is a boundary beneficial?

An RPC is not purely a cost. It can provide:

- Independent resource scaling for a distinct workload.
- Failure isolation if **genuinely configured and tested**.
- Independent deploy/release cycles for owning teams.
- Separation of trust zones or regulatory compliance boundaries.
- Placing compute/data closer to data sources or users.

These benefits must be **large enough to pay for the cost**.

## 4. Start from requirements and hypotheses, not "pretty architecture"

Before designing a topology, gather requirements **with concrete numbers and scope**.

### 4.1. Functional requirements

Example for a learning platform:

- Registration/login.
- Reading lessons.
- Submitting assignments and grading.
- Viewing history, progress, and badges.
- Sending notifications.

These features **do not automatically require** each feature to be its own service.

### 4.2. Non-functional requirements

| Question | Example metric / definition needed |
| --- | --- |
| Current traffic | 20 requests/s average, 150 requests/s peak |
| Latency | p95 GET lesson under 200 ms from measurement vantage point |
| Storage | 100 GB learner data, growing 5 GB/month |
| Availability | Target 99.9% within a clearly defined measurement window |
| RPO/RTO | At most 15 minutes of data loss, recovery within 2 hours |
| Budget | Infrastructure cost ceiling and operational staffing |
| Staffing | 3 software engineers, 0 dedicated full-time SREs |
| Geography | Single serving region or multiple continents? |
| Data policy | Country/tenant data residency isolation required? |

All numbers in this table are **illustrative assumptions**, not actual benchmarks or real-world organization requirements.

### 4.3. A requirement must include measurement conditions

Saying "the system must be fast" is not enough. You need:

~~~text
Over a 7-day window, under expected load,
95% of GET /courses/{id} complete within 200 ms
measured from a client in the serving region,
excluding UI rendering time.
~~~

Without defining the **measurement point, traffic mix, percentile, and window**, it is very hard to tell whether a monolith fails or succeeds.

### 4.4. Formulate a testable hypothesis

~~~text
H0: The current single deployable + DB meets SLOs
    under 2x expected traffic.

Experiment:
  - load test matching real request distribution
  - profile CPU/DB/queries
  - measure p50/p95/p99 and error rate
  - test restarts/failover

Decision:
  keep the architecture if requirements are met,
  optimize or extract the true bottleneck if not.
~~~

**Producing evidence before adding distributed state** is usually cheaper than building a complex system and later looking for reasons to justify it.

## 5. Measure scale properly: users are not requests per second

A system with one million registered accounts might have only a few hundred concurrent active users. A system with 5,000 users where everyone submits an assignment at exactly 23:59 can experience a **sharp traffic spike**.

### 5.1. Metrics to separate

- Registered users: total accounts.
- Daily/monthly active users: activity over a period.
- Concurrent sessions: sessions currently active.
- Active requests: requests currently in flight.
- Request rate \( \lambda \): requests/second.
- CPU demand per request.
- Database transactions/second.
- Queue depth.
- Bytes/s across network and disk.

**Do not infer server counts from account counts** without knowing usage patterns.

### 5.2. Average load cannot substitute for peak load

Suppose:

~~~text
Average:  25 requests/s
Peak:     400 requests/s for 3 minutes
~~~

If designed only for 25 requests/s, the system may collapse right during simultaneous assignment submissions. Conversely, if spikes are rare and the workload tolerates queueing, a durable queue can absorb them without needing 20 microservices.

### 5.3. Identifying saturated resources

| Resource | Symptoms | Checks before distributing |
| --- | --- | --- |
| CPU | Process saturates cores, queue grows | Profiler, algorithms, batching, parallelism |
| RAM | OOM, GC/paging, cache misses | Memory profile, retained data, leaks |
| Disk IOPS | High read/write latency | Indexes, I/O patterns, storage tier |
| Disk throughput | Backups or large payloads saturate bandwidth | Batching, compression, I/O partitioning |
| DB connections | Pool exhaustion, lock waits | Pool sizing, slow queries, transaction scope |
| Network | High RTT or link saturation | Eliminate N+1, caching, CDN, payload size |
| External API | Provider rate limits/timeouts | Backoff, queueing, caching, contracts |

Splitting services **does not increase total disk speed** if all of them still hit the same saturated DB.

### 5.4. Measure real load using distributions

A good load test examines:

- Read/write request ratio?
- Payload sizes?
- Hourly/exam-period spikes?
- Cache hit ratio?
- How many secondary requests does one user trigger?
- Are there long-running transactions or heavy grading jobs?

The **load pattern determines the bottleneck**, not merely peak CPU specs.

## 6. Latency modeling: every hop adds cost

Suppose an API that reads learner progress needs three logical components: enrollment, grading, and progress.

### 6.1. Inside a monolith

~~~text
HTTP request
    |
    v
progress handler
    |-- function call: enrollment.check()
    |-- function call: grading.summary()
    |-- DB query / computation
    v
HTTP response
~~~

When calls share a process and an appropriate DB context, there is no need for three **RPC serialize/deserialize** cycles just to pass data between internal logic.

### 6.2. Inside a synchronous service chain

~~~text
HTTP request
    |
    v
Progress service
    |
    +--RPC--> Enrollment service
                 |
                 +--RPC--> Grading service
                              |
                              +--RPC--> Data service
~~~

A single request is constrained by multiple sequential hops. If any dependency slows down, the entire request slows down.

### 6.3. Approximate formula

With \(k\) sequential steps, total latency is approximately:

\[
T_{\mathrm{total}} \approx
\sum_{i=1}^{k} \left(
T_{\mathrm{service},i}
+T_{\mathrm{network},i}
+T_{\mathrm{queue},i}
\right).
\]

Suppose three sequential RPCs are added, each with 3 ms of network+serialization and 4 ms of processing at the target service; the assumed overhead is:

\[
3(3+4)=21\ \mathrm{ms}.
\]

These illustrative numbers are **not a universal network benchmark**: local environments can have much lower RTT, while cross-region links are much higher.

### 6.4. Are parallel RPCs really free?

If three requests are **independent**, they can run in parallel:

\[
T_{\mathrm{parallel}} \approx
\max(T_1,T_2,T_3)+T_{\mathrm{coordination}}.
\]

However:

- Steps that depend on prior results cannot be parallelized.
- Fanning out across many branches increases the probability of hitting a slow branch.
- More resources and downstream limits are consumed concurrently.
- Partial failures must still be handled.

### 6.5. p99 matters more than "3 ms average per RPC"

If one of five dependencies occasionally takes 2 seconds due to GC or queueing, a fan-out request can be dominated by the **slowest dependency**. Optimizing the mean is insufficient; you must measure **tail latency and timeout budgets**.

### 6.6. An N+1 RPC anti-pattern

~~~python
# Pseudocode: each learner triggers a separate RPC.
for learner in learners:
    progress = progress_service.get_progress(learner.id)
    render_row(learner, progress)
~~~

With \(n=500\) learners, this code can issue 500 network calls. Consider instead:

- Batch endpoints.
- Controlled joins/aggregations.
- Caches/projections.
- Moving logic closer to data locality.

**Distribution does not fix N+1 problems**; it often makes them far more expensive.

## 7. Queueing models: running near capacity causes sharp slowdowns

A server has mean service capacity \(\mu\) requests/s and arrival rate \(\lambda\) requests/s. In the simple **M/M/1** queueing model (Poisson arrivals, exponential service times, single server, steady-state assumptions):

\[
\rho=\frac{\lambda}{\mu},\qquad \rho<1
\]

is utilization, and average time in the system is:

\[
W=\frac{1}{\mu-\lambda}.
\]

### 7.1. A quantitative example

Suppose \(\mu=100\) requests/s:

| \(\lambda\) | \(\rho\) | \(W\) under M/M/1 |
| ---: | ---: | ---: |
| 20 req/s | 20% | 12.5 ms |
| 60 req/s | 60% | 25 ms |
| 80 req/s | 80% | 50 ms |
| 90 req/s | 90% | 100 ms |
| 95 req/s | 95% | 200 ms |
| 99 req/s | 99% | 1000 ms |

As load approaches capacity, **latency rises nonlinearly** due to queueing.

### 7.2. This is not a formula for every web server

Real web servers have multiple workers, async I/O, non-exponential service times, batching/caching, and rate limits. M/M/1 only gives **intuition**: do not plan to run near 100% capacity continuously and expect stable p99 latency.

### 7.3. A single-machine system still has many ways to scale capacity

Before splitting into services:

- Reduce CPU time per request.
- Optimize slow queries and indexes.
- Improve cache hit ratios.
- Set sensible concurrency limits.
- Use appropriate worker processes/threads/event loops.
- Batch work and offload tasks that do not need an immediate synchronous response.
- Upgrade RAM/CPU/storage.

If the bottleneck is **contention on a single DB lock**, adding microservices hitting the same table can make queues grow even longer.

### 7.4. Little's law and concurrency

In a stable system, using the same measurement boundary:

\[
L=\lambda W
\]

where \(L\) is the average number of requests in the system, \(\lambda\) is completion throughput, and \(W\) is average time in the system.

For example, at 50 req/s with each request spending 0.2 s on average in the system:

\[
L=50\times0.2=10
\]

requests in-flight/waiting on average.

**Little's law does not prove every request waits 0.2 s**, and it cannot be applied blindly when the system is unstable or when \(\lambda, L, W\) are measured over mismatched scopes.

## 8. Amdahl's law: adding cores also has limits

A system does not need microservices to use **multiple cores**. A codebase can run worker processes, threads, or parallel algorithms. Still, not all work can be parallelized.

If the **non-parallelizable (serial)** fraction of work is \(s\), and the remaining \(1-s\) can be split across \(p\) processors, Amdahl's model gives speedup:

\[
S(p)=\frac{1}{s+\frac{1-s}{p}}.
\]

### 8.1. Example

If \(s=0.2\) and \(p=8\):

\[
S(8)=\frac{1}{0.2+0.8/8}
=\frac{1}{0.3}\approx3.33.
\]

For a fixed workload, even as the number of cores grows very large:

\[
\lim_{p\to\infty}S(p)=\frac1s=5.
\]

### 8.2. Distribution does not erase the serial portion

If 20% of time is spent waiting on a serialized lock/transaction, splitting into 10 services **does not eliminate that wait**. Network calls can even lengthen it.

### 8.3. When are multiple machines still needed?

If, after optimizing and utilizing single-machine resources appropriately, throughput or capacity is still insufficient, multiple machines may be necessary to:

- Map/reduce independent data workloads.
- Serve request volumes exceeding one host's capacity.
- Store datasets larger than one node can hold.
- Distribute across geographic regions or failure domains.

Even then, the problem needs a **way to partition work and state**—not merely duplicating processes and hoping everything balances automatically.

## 9. A machine has multiple resources, not just CPU

Many scaling mistakes happen because teams look only at CPU while ignoring **RAM, page cache, storage, and network**.

### 9.1. RAM

A host with ample RAM can keep much of its working set in memory, reducing disk reads and **network cache misses**. Splitting state across many services can duplicate object caches and increase total memory footprint.

### 9.2. Disk and I/O

A well-indexed DB on SSD can handle substantial workloads efficiently. However, when:

- IOPS is too high,
- Data volume exceeds single-node limits,
- Backup windows grow too long, or
- Write amplification or lock contention becomes severe,

you should evaluate storage scaling, partitioning, read replicas, or distributed databases according to requirements.

### 9.3. Network

A single machine is by no means "network-free": clients and remote DBs still traverse the network. Still, **communication among internal modules** avoids serialization and extra RPCs compared to separated services.

### 9.4. GPUs and specialized compute workloads

Grading powered by ML models or video processing may require GPUs. A practical solution is a **dedicated compute worker** rather than splitting the entire application into dozens of microservices.

### 9.5. Resource overhead when splitting services

Each service typically needs:

- Base runtime/process memory.
- Connection pools.
- Metrics/logging agents.
- TLS/config/secret handling.
- Health checks and deployment artifacts.

With \(m\) services and average fixed overhead \(h\) RAM per service, memory overhead is roughly:

\[
M_{\mathrm{overhead}}\approx m h,
\]

before accounting for actual workload and sharing mechanisms. This formula is **an estimate**—not every process has a fixed \(h\).

### 9.6. A single bottleneck cannot be solved by multiplying everything

If the DB writes serially on a hot resource, adding application instances creates more **concurrent writers contending on the same lock**. You need to address data boundaries, transactions, sharding, or algorithms—not push congestion down to the DB by spawning unbounded processes.

## 10. Local transactions are a major advantage

A learning platform has a rule:

> When a learner submits a valid assignment, the system must record the **submission**, update the **attempt status**, and create a **receipt** as one business decision.

### 10.1. One transactional database

In a simple architecture, you can structure this as:

~~~sql
BEGIN;

INSERT INTO submissions (attempt_id, learner_id, answers_ref)
VALUES (:attempt_id, :learner_id, :answers_ref);

UPDATE attempts
SET state = 'SUBMITTED'
WHERE attempt_id = :attempt_id
  AND state = 'OPEN';

INSERT INTO receipts (attempt_id, receipt_id)
VALUES (:attempt_id, :receipt_id);

COMMIT;
~~~

**This is a business-logic sketch**, not a complete production transaction: you must check affected row counts, permissions, unique constraints, concurrency control, and rollback conditions when the attempt is not `OPEN`.

Still, when all three tables live in the same DB transaction, you can rely on the DBMS to enforce **atomicity** by contract. A single process and transactional database make invariant scope easier to state and verify.

### 10.2. If split into three services with three databases

~~~text
Submissions service -> DB A
Attempts service ----> DB B
Receipts service ----> DB C
~~~

Now the following can happen:

~~~text
DB A commit SUCCESS
DB B update FAIL / timeout
DB C never received request
~~~

There is no simple local DB transaction spanning all three sources. You must choose among:

- Distributed coordination/transaction protocols if appropriate and supported.
- Sagas with persisted state and compensating steps.
- Event-driven workflows with idempotency.
- Redesigning invariants so step-by-step synchronous coupling is unnecessary.

Each option introduces extra cost and failure states.

### 10.3. Enforcing invariants at the data source

For example, a course has one last seat available. Two concurrent enrollment requests arrive. Invariant:

\[
\text{enrolled\_count}\le\text{capacity}.
\]

Within a single DB, you can use **transactions, conditional updates, unique constraints, and appropriate isolation levels** to enforce it. If seat count and enrollments are split across two data stores, the consistency model and failure recovery become significantly harder.

### 10.4. "In the same process" does not automatically mean atomic

If a monolith runs:

~~~python
seat_count -= 1
send_payment_request()
write_json_file()
~~~

these three steps do not automatically share a transaction. A monolith removes **some network boundaries**, but it does not make arbitrary side effects atomic.

### 10.5. The goal is choosing the right transaction boundary

Ask:

- Which pieces of data must always be consistent immediately after commit?
- Which changes can be processed asynchronously?
- Do steps outside the DB need an outbox or idempotency?
- Can **business boundaries be redesigned** to avoid cross-service transactions?

Do not split a workflow that requires atomic updates simply because the tables have different names.

## 11. "Unknown outcome" makes retries complex

When service A calls service B over the network, a timeout can occur **before or after B commits**.

~~~text
Service A                 Service B
    |                         |
    |-------- POST ---------->|
    |                         +--> DB COMMIT
    |                         |
    |<------- X response -----|
    |
    +--> TIMEOUT
~~~

### 11.1. A timeout does not prove "B did not execute"

If A retries an enrollment `POST` without an operation ID or idempotency key, B may execute it **twice**.

### 11.2. Every boundary increases the number of contracts needed

In a monolith, there may be one DB transaction and one client→server API. After splitting services:

~~~text
Client -> Gateway -> Enrollment -> Payment -> Progress
~~~

every hop may need:

- Timeouts.
- Retries.
- Handling unknown state.
- Propagated idempotency keys.
- Observability correlation IDs.
- Backpressure policies.

This does not mean **every call will fail**, but the number of failure paths to engineer grows substantially.

### 11.3. Retry storms

If each layer retries up to three attempts, a three-layer chain can generate up to:

\[
3^3=27
\]

calls at the deepest layer in a nested retry multiplication scenario. This is **an illustrative bound under stated assumptions**, not a rule for all RPCs.

### 11.4. A monolith still has timeouts

Reading a remote DB over the network, sending email, calling a payment provider, or serving browser requests still requires timeouts, retries, and idempotency. The advantage of **not distributing internal modules prematurely** is reducing **the number of hops and unknown-outcome points**, not eliminating all distributed errors.

### 11.5. When you do split, apply end-to-end principles

A TCP ACK confirms bytes at the TCP layer, not that a learner has been enrolled. An HTTP `202` may only confirm that a request was accepted. A critical operation should include:

~~~text
business_operation_id
idempotency key
durable state/receipt
status query
bounded retry/deadline
reconciliation
~~~

These must be designed whenever an internal call is turned into network communication.

## 12. Consistency and CAP: do not replace design with slogans

One reason to keep a single transactional DB is that **cross-table invariants** are easier to control. Distributing data raises questions about replicas, consistency, and availability during network partitions.

### 12.1. Access-change example

A learner is granted access to a lesson at 10:00. If the Identity service updates first and the Courses service receives the event 3 seconds later, the two views can observe **different states** during that window.

This may be:

- Acceptable for view-count displays.
- Unacceptable for immediate revocation of sensitive access.

The decision depends on **business invariants**, not vague claims about whether "eventual consistency is good or bad."

### 12.2. Linearizability

An operation is **linearizable** if invocations appear to take effect at a single **atomic point in time** and respect the real-time ordering of non-overlapping operations. This is a strong single-operation consistency property and does not automatically imply transactional guarantees across multiple items.

### 12.3. Serializability

**Serializability** means concurrent transactions produce a result equivalent to some serial execution schedule under the system's model. By default, it does not guarantee real-time ordering across transactions like **strict serializability** does.

Keeping local transaction scope helps target the right level, though you must still **configure isolation levels and enforce invariants properly**.

### 12.4. CAP in its proper context

In models of distributed data stores subject to **network partitions**, CAP addresses the impossibility of simultaneously guaranteeing:

- **Consistency** in the strong single-copy/linearizable sense defined by the model.
- **Availability** in the sense that every request to a non-failing node receives a valid response.
- **Partition tolerance** under lost communication between node groups.

It **does not mean** "every application must pick two of three properties every day," or that "C in CAP covers all forms of ACID consistency."

### 12.5. A partition example

~~~text
Partition A                 Partition B
   Replica 1      X           Replica 2
      |                           |
   Client A                    Client B
~~~

If both sides accept writes as an independent authority while disconnected, strong consistency can be lost. If strong consistency is required, one side may have to **reject or block requests**, reducing availability for some requests during the partition.

### 12.6. A single machine is not immune to failure

A single-node system can stop completely when the host fails. However, it avoids **two split replica groups both believing they can commit**. That is the trade-off: **simpler consensus** in exchange for a more concentrated failure domain.

### 12.7. Do not build your own consensus just to handle a few requests

If a standard transactional DB satisfies your fault-tolerance and RPO/RTO needs, implementing custom Raft/quorum state for a small app brings high cost and risk. If you truly need consensus, use **battle-tested components operated properly**, rather than inventing "leader election" with a boolean flag across two processes.

## 13. Availability: one machine is one failure domain

The advantage of a single machine is having fewer moving parts; the drawback is that the machine can become a **single point of failure (SPOF)**.

### 13.1. A node loses power

~~~text
Users ---> One app host ---> Local DB
               X
            host down
~~~

If everything depends on the same host, losing that host takes the entire application offline.

### 13.2. Availability SLO

Suppose an availability target of \(A=99.9\%\) over a 365-day year:

\[
\text{unavailable budget}
=(1-A)\cdot365\cdot24\cdot60.
\]

With \(A=0.999\):

\[
=0.001\cdot525600=525.6\ \text{minutes/year},
\]

which is roughly **8 hours 45 minutes 36 seconds** under this simple calculation. Real SLAs may exclude scheduled maintenance or define different windows and measurement rules; the calculation above merely illustrates the percentage-to-time relationship.

### 13.3. Do multiple replicas help?

Two application replicas on **two hosts** behind a load balancer can allow the system to keep serving if one app host fails. But if they share dependencies such as:

~~~text
Single-node database
Shared network switch
DNS provider
Identity service
~~~

any of those shared components can still take the system down.

### 13.4. Is availability just the product of dependencies?

In a simplified model of **independent** serial dependencies with availabilities \(A_i\), the probability that all are up simultaneously is approximately:

\[
A_{\mathrm{system}}=\prod_i A_i.
\]

If three independent dependencies are each at 99.9%:

\[
0.999^3\approx99.7003\%.
\]

In reality, failures can be **correlated**, and fallback paths can handle partial outages; do not treat this multiplication as an exact forecast without inspecting the actual topology.

### 13.5. Redundancy has costs

Replication requires:

- Health checks and traffic routing.
- State/session management.
- Database failover or shared storage.
- Consistency management across writers.
- Monitoring and failover drills.

Running two instances does not automatically grant **RPO = 0 or zero downtime**.

### 13.6. Single machine + backups is sometimes enough

For an internal tool that can tolerate a 2-hour outage on host failure and has tested RPO/RTO procedures, a single-machine deployment with independent backups may meet requirements at lower cost than an always-on multi-node setup.

### 13.7. When HA is genuinely mandatory

If operations cannot stop when one host fails, evaluate:

- At least two independent failure domains where appropriate.
- Planned failover procedures.
- State replication and write handling.
- Shared dependencies.
- Testing by **deliberately cutting a node or network link**.

**Availability targets must be engineered end-to-end**, not merely by increasing the number of services.

## 14. Backup and disaster recovery are not the same as high availability

A single-machine monolith can have a solid backup strategy and a few hours of RTO; a multi-node microservices system may keep running when a host crashes yet still **lose data when an accidental delete replicates across nodes**.

### 14.1. Three separate questions

| Objective | Question |
| --- | --- |
| High availability | Does the service keep running when a component fails? |
| Recovery Point Objective (RPO) | How much data (measured in time) can we afford to lose? |
| Recovery Time Objective (RTO) | How long can it take to restore functionality? |

Neither monoliths nor microservices answer these automatically.

### 14.2. A single machine still needs a recovery plan

~~~text
App + DB primary on Host A
           |
           +-- encrypted backups in separate failure domain
           +-- archived transaction logs if needed
           +-- tested restore runbook to Host B
~~~

If Host A fails, Host B can be provisioned following the runbook. That is **different from uninterrupted automatic failover**.

### 14.3. A cluster still needs backups

If an accidental delete is committed and replicated, all replicas lose the records together. You need historical backups / PITR (point-in-time recovery) to restore to before the faulty operation.

### 14.4. Design for each failure mode

| Failure mode | Measures commonly considered |
| --- | --- |
| Process crash | Supervisor/restart, durable state |
| Host failure | Replica on another host or restore from backup |
| Disk failure | Appropriate RAID/redundancy + independent backups |
| Region outage | Multi-region/DR depending on RTO |
| Accidental deletion | PITR/versioned backups |
| Credential compromise | Immutable/offline backups, least privilege |
| Software corruption | Multi-point retention + restore verification |

RAID is not a backup. Nor does a replica replace immutable historical backups.

### 14.5. When a single machine is an acceptable choice

If the business **tolerates bounded downtime** and recovery drills meet targets, a single machine **is not a wrong decision**. Do not build a complex HA cluster without verified requirements, operators, and drills proving its value.

## 15. Operational cost of distributed systems

Developers often estimate **the cost of writing APIs**, while underestimating the cost of **keeping many services running together**.

### 15.1. Minimum supporting infrastructure

With many services, you typically need:

- Build pipelines and artifact versioning.
- Deployment orchestration.
- Service discovery/routing.
- Secrets/configuration management.
- TLS/service identity between components.
- Metrics, centralized logs, and distributed tracing.
- Monitoring/alerting and on-call incident response.
- Schema/API version compatibility.
- Resource quotas, autoscaling, backpressure.
- Incident runbooks, retries/circuit breakers.

Not every piece has to be built from scratch by the team; managed platforms reduce toil, but **contracts, costs, and failure modes still exist**.

### 15.2. Every new service is an operational unit

Each service brings:

- A runtime needing patches/updates.
- Access permissions to restrict.
- Resource/cost allocation.
- SLOs and alert thresholds.
- Potential crashes, timeouts, memory leaks.
- Dependency relationships with other services.

The number of service pairs communicating in an **arbitrary mesh** can grow as \(O(n^2)\). This does not mean every system of \(n\) services literally has \(n(n-1)/2\) connections: good architecture trims dependency graphs and limits coupling.

### 15.3. Observability

In a monolith, a request can be followed through a single call stack and local trace. Across multiple services:

~~~text
request_id -> gateway
              -> enrollment-service
              -> payment-service
              -> event-bus
              -> progress-worker
~~~

you must propagate **trace/operation IDs** across hops, respect privacy constraints, and correlate logs with network delay and clock skew.

### 15.4. Versioning issues

If service A rolls out a new version before B, the contract must allow **new A to talk to old B** during rollout. Changing a Python method inside one deployable avoids much of this version skew, though a monolith still needs carefully sequenced schema migrations.

### 15.5. No operations team means higher risk

A small team can still run microservices with the right platform and skills, but must budget time for:

- Investigating incidents.
- Rotating certificates/secrets.
- Patching security vulnerabilities.
- On-call rotations.
- Recovering failed dependencies.
- Testing cross-version deployments.

That overhead is **time taken away from improving the product**.

### 15.6. Do not compare infrastructure solely by VM prices

Three containers may look cheap on paper, but **total cost of ownership (TCO)** includes engineering hours, alert fatigue, operational toil, downtime, and slower feature delivery due to integration work.

## 16. Team size and independent deployability

One valid reason to split services is when multiple teams have **different release cadences, responsibilities, and engineering goals**.

### 16.1. With a small team

If a three-person team jointly modifies identity, courses, and progress, splitting into multiple services can cause:

- A single feature change requiring edits across multiple repositories.
- Running multiple test environments.
- Constant API churn.
- Debugging across log and network boundaries.

Every internal refactoring becomes a **versioned contract problem** when services deploy independently.

### 16.2. With multiple larger teams

If there are three autonomous teams:

- Team A owns billing and compliance.
- Team B builds grading requiring specialized compute.
- Team C owns content and search.

then service boundaries can enable independent **deployment, access control, and scaling** once domain boundaries stabilize.

### 16.3. Team boundaries should follow business capabilities

Splitting by technical layers:

~~~text
Controller service
Business-logic service
Repository service
~~~

creates extra network hops for simple workflows without establishing clear **capability ownership**.

A business-aligned boundary like `billing` with its own data and contracts is far easier to justify when requirements call for it.

### 16.4. Independent deployment is more than multiple Dockerfiles

If deploying `progress-service` requires simultaneously deploying `courses-service` and running tightly coupled migrations, the two services are **not truly independent** in release cadence.

Real independence requires:

- Backward/forward-compatible APIs.
- Contract testing.
- Proper data ownership.
- Independent rollout/rollback.
- Controlled dependencies.

### 16.5. A monolith can also reduce team friction

A **modular monolith** enforces boundaries using package/module interfaces, code ownership, lint/architecture tests, and rules. Teams can still work in parallel while coordinating releases of a shared artifact.

Only when release coordination itself becomes a real bottleneck should you consider **splitting deployment units**.

## 17. Security: fewer boundaries do not mean automatic security

A monolith typically has **fewer service-to-service connections**, but a compromised process may gain access to many modules and tables at once.

### 17.1. Security advantages of fewer services

- Fewer internal endpoints exposed.
- Fewer inter-service certificates/secrets to rotate.
- Fewer network policy rules to manage.
- Fewer image/runtime variants to patch.

### 17.2. Risk of an over-privileged monolith

If the monolith process holds a single DB credential with read/write access to every table, a vulnerability in file upload could expose unrelated sensitive data. **Code-level modular boundaries are not OS security sandboxes**.

### 17.3. When strong security boundaries are needed

Requirements that can justify separate processes/services:

- Payment or PII handling under compliance rules.
- Executing untrusted user-submitted code.
- Requiring distinct sandboxes, OS privileges, or network policies.
- Isolating credentials and audit trails.
- Limiting the blast radius of a high-risk component.

### 17.4. Splitting services does not automatically secure a system

If every service shares one admin key, sits on an open flat network, and performs no inter-service authentication, splitting processes may simply create **more attack surfaces**.

### 17.5. Middle-ground strategy

Keep standard business modules in the monolith, while isolating **workers that execute untrusted code** into minimally privileged sandbox processes/containers. You do not need to convert the whole system to microservices to isolate one special workload.

### 17.6. Principle of least privilege still applies

Whether one service or many, apply:

- Per-request authentication and authorization.
- Appropriately scoped DB roles.
- Secret management.
- Validation at trust boundaries.
- Audit trails.
- Network policies and egress control where needed.

**Architecture topology does not replace threat modeling.**

## 18. Advantages for coding, testing, and changing requirements

During product discovery, data models and behaviors can change weekly. A premature microservice boundary turns every small change into a **versioned API migration**.

### 18.1. Refactoring in a single codebase

Suppose the "lesson progress" feature adds a notion of **partial completion**:

~~~text
Old:
  Lesson.completed: bool

New:
  Lesson.progress: 0..100
  Lesson.status: NOT_STARTED | IN_PROGRESS | COMPLETED
~~~

In a modular monolith, multiple internal functions and interfaces can be updated in **one test-covered refactor** and shipped in one release. In a distributed system, that change may demand **schema evolution, dual reads/writes, contract versioning, and multi-stage rollouts**.

### 18.2. Easier-to-trace call paths

~~~text
HTTP handler
  -> enrollment service object
  -> progress domain policy
  -> repository
  -> transaction
~~~

A local call stack is easier to debug than a web of services, especially for small teams. Still, a messy monolith full of global state remains hard to reason about; **modular structure** is what actually makes it manageable.

### 18.3. Integration tests

A single test suite can spin up:

- The application.
- A test database.
- A fake payment adapter.

And verify the entire workflow within one test fixture/transaction. With microservices, you also need to test **API versions, timeouts, retries, message ordering, and deployment skew**.

### 18.4. You do not need to put everything into one function

Keeping a single deployable **does not mean**:

~~~python
def handle_everything(request):
    # A 2000-line function handling all business logic.
    ...
~~~

A modular monolith can follow **single responsibility, information hiding, dependency inversion, and testability** just like any well-engineered system.

### 18.5. Simplicity does not mean lack of discipline

Without boundaries, if the same table is modified from 30 places, coupling grows even on a single machine. Establish:

- Module ownership.
- Public APIs vs. private implementations.
- Domain invariants.
- Linting/architecture checks.
- Disciplined migrations.
- Unit and integration tests.

**Keeping a healthy monolith** usually means enforcing strong code boundaries **before** introducing network boundaries.

## 19. Modular monolith: one artifact, multiple modules with contracts

A **modular monolith** is an especially important middle ground: the application ships as a single unit, but modules cannot reach arbitrarily into each other's internal data.

### 19.1. Dependency diagram

~~~text
                   HTTP / CLI / Jobs
                          |
                          v
                   Application layer
                          |
             +------------+-------------+
             |            |             |
             v            v             v
          Courses      Enrollment     Grading
             |            |             |
             +------------+-------------+
                          |
                          v
                     Shared kernel
                (only truly shared parts)

          Repository interfaces/adapters
                          |
                          v
                    Transactional DB
~~~

This diagram shows one way to organize code—it is **not a mandate to create a massive shared kernel**. An oversized shared kernel tightly couples all modules again.

### 19.2. Module ownership

Example layout:

~~~text
courses/
  api.py
  domain.py
  repository.py
  _internal/

enrollment/
  api.py
  policy.py
  repository.py
  _internal/

grading/
  api.py
  policy.py
  repository.py
  _internal/
~~~

Each module exposes its interface in `api.py`. Other modules must not import `_internal` or directly mutate data they do not own.

### 19.3. Python interface example using Protocol

~~~python
from typing import Protocol


class EnrollmentReadPort(Protocol):
    def is_enrolled(self, learner_id: str, course_id: str) -> bool:
        ...


class CourseAccessPolicy:
    def __init__(self, enrollment: EnrollmentReadPort) -> None:
        self.enrollment = enrollment

    def can_access(self, learner_id: str, course_id: str) -> bool:
        return self.enrollment.is_enrolled(learner_id, course_id)
~~~

This is an **internal interface**. If enrollment is later extracted into its own service, you can implement an RPC adapter preserving the contract semantics—while adding new **timeout and error semantics**. Swapping one constructor line alone does not make distributed behavior automatically correct.

### 19.4. Expose only needed capabilities

If Courses only needs to ask "does this learner have access?", do not expose the entire enrollment table and arbitrary mutation methods. A narrow interface reduces coupling and serves as a **clean future extraction seam**.

### 19.5. Acyclic dependency paths

A clean structure maintains:

~~~text
web -> application -> domain -> port
                                  ^
                                  |
                            persistence adapter
~~~

If Courses imports Enrollment, Enrollment imports Grading, and Grading imports Courses, module boundaries are blurred. Break dependency cycles by **moving policy to the proper owner, using internal events, or extracting small interfaces**—not by turning circular imports into HTTP calls.

### 19.6. Module-level testing

~~~python
class FakeEnrollment:
    def is_enrolled(self, learner_id: str, course_id: str) -> bool:
        return learner_id == "L42" and course_id == "CS101"


policy = CourseAccessPolicy(FakeEnrollment())
assert policy.can_access("L42", "CS101")
assert not policy.can_access("L43", "CS101")
~~~

This test does not require a network of services just to verify an access rule. In production, the policy also needs to account for **access revocation, invariant enforcement, and authoritative data sources** per the real contract.

### 19.7. When a modular monolith remains a long-term solution

If business domains are closely related, share release cadences, share transaction scopes, and load fits infrastructure capacity, this architecture can **remain effective for years**. There is no law stating "at user count N, you must split."

## 20. Databases in a modular monolith: separate ownership without premature DB splitting

A shared DB simplifies transactions, yet creates the temptation for **every module to edit every table**.

### 20.1. Assign schema/table ownership

~~~text
Courses module owns:
  courses, lessons

Enrollment module owns:
  enrollments, seats

Grading module owns:
  submissions, scores
~~~

"Ownership" here refers to **code conventions and access policies**, not forcing each module onto a separate DB server.

### 20.2. Forbid direct writes across boundaries

If Courses wants to grant access:

~~~text
Courses -> EnrollmentAPI.grant_access(...)
~~~

instead of:

~~~text
Courses -> UPDATE enrollments SET ...
~~~

even when both modules share one DB, the interface **protects invariants**.

### 20.3. Should all cross-module joins be forbidden?

There is no absolute rule. An aggregated report may use a SQL join or read-only view for performance and snapshot consistency. Still, you should:

- Know which table belongs to which module.
- Avoid scattering business write logic across ad-hoc queries.
- Account for migration cost if DBs are split later.
- Use reporting models or materialized views where appropriate.

Dogmatically enforcing "no module may ever read another's tables" inside a shared DB can cause **N+1 calls and painful reporting** with no real payoff.

### 20.4. Cross-module transactions in the same DB

In a monolith, an application service can coordinate changes across two modules inside the **same DB transaction** when an invariant truly requires it. This is convenient, while also making visible that the two modules have **transactional coupling**.

Before splitting later, decide **who owns the invariant** or whether eventual consistency is acceptable.

### 20.5. Schema migrations

When changing `completed BOOLEAN` to `status ENUM`, use:

1. Add the new compatible field.
2. Backfill in a controlled way.
3. Gradually switch code to the new field.
4. Verify invariants and monitor.
5. Remove the old field once no dependencies remain.

This **expand–migrate–contract** discipline helps even inside a monolith, and becomes critical when multiple versions run concurrently.

### 20.6. A shared DB is not infinite

If the database saturates on CPU, locking, I/O, or size, you still need to:

- Tune queries and indexes.
- Balance isolation levels and transaction durations.
- Add read replicas if read-heavy and consistency permits.
- Partition or shard when needed.
- Offload analytics workloads off the transactional path where appropriate.

**Do not multiply application services to pretend the DB has been scaled.**

## 21. Background jobs do not require system-wide microservices

Some tasks do not need to finish before responding to the user:

- Sending notification emails.
- Generating thumbnails.
- Running heavy grading jobs.
- Computing aggregate reports.
- Rebuilding search indexes.

You can run **background workers** while keeping business logic in the same repository/artifact or package group.

### 21.1. One application, two process types

~~~text
                +----------------------+
Web requests -> | Application codebase |
                +----------------------+
                         |
                 +-------+--------+
                 |                |
              Web worker      Job worker
                 |                |
                 +-------+--------+
                         |
                      Database
~~~

These processes can run on the same host initially or on separate hosts later, while still sharing **one code release cycle** if designed that way.

### 21.2. Avoid storing critical jobs only in RAM

~~~python
# Anti-pattern if jobs must survive process crashes.
pending_jobs.append(("grade", submission_id))
~~~

When the process restarts, the in-memory list disappears. If jobs must be durable, use a queue/table/outbox with appropriate guarantees and **idempotent workers**.

### 21.3. Job states

~~~text
QUEUED -> RUNNING -> COMPLETED
    |        |
    |        +--> RETRYABLE_FAILURE -> QUEUED
    |
    +--> CANCELLED (per business rules)
~~~

A worker crashing after committing a score but before acknowledging the job can cause redelivery. You must **deduplicate by submission ID**, even when web and worker share the same codebase.

### 21.4. Advantages of async jobs

If grading takes 20 seconds, the browser does not have to hold an HTTP request open for 20 seconds:

~~~text
POST /submissions -> 202 Accepted + operation_id
Worker grades asynchronously
GET /operations/{id} -> COMPLETED / PENDING
~~~

This is an illustrative API. Define when the job is **durably persisted** so you never return `202` before the work can survive a crash.

### 21.5. Extract workloads rather than every domain

If grading needs GPUs, you can place **grading workers** on GPU machines while keeping the API and remaining modules in one monolith. That **extracts the real bottleneck**, without creating microservices for identity, lessons, and progress.

### 21.6. Deployment notes for shared codebases

Even when web and worker share a codebase across separate processes, you still face:

- Version compatibility between job payloads and workers.
- Retries and redeliveries.
- Queue latency.
- Worker lifecycle management.

"Same repo" does not eliminate these concerns; it just makes managing shared source and releases easier.

## 22. Caching, CDNs, and read data: scale without splitting all business logic

Many systems see the majority of traffic in **content reads**. This is often a large optimization opportunity before splitting into microservices.

### 22.1. Caching at multiple layers

~~~text
Browser cache
    |
    v
CDN / edge cache
    |
    v
App process cache
    |
    v
Database
~~~

Not every request needs to reach the DB. Static lessons, images, and documents can often be served via **caches/CDNs** according to policy.

### 22.2. Cache hits reduce origin load

If there are 1,000 requests/s and 90% are served by cache before hitting the origin, in a simplified model:

\[
\lambda_{\mathrm{origin}}=1000(1-0.9)=100\ \mathrm{req/s}.
\]

This mathematical relation assumes the hit rate applies uniformly to that request set and omits invalidation, refreshes, and internal traffic.

### 22.3. But caches can serve stale or wrong data

Scores, access permissions, and payment status require policies for:

- TTL.
- Invalidation.
- Versioning.
- Per-user/tenant isolation.
- Freshness consistency.

Caching sensitive data without scoping keys and authorization checks can **leak data across users**.

### 22.4. Do not use a cache as the source of truth

A cache cleared on restart must never be the sole store for **committed exam scores**. The authoritative record requires durable storage and recovery rules.

### 22.5. Read replicas

If DB reads are the bottleneck, you can add read replicas supported by your DBMS. Keep in mind:

- Data may lag.
- Read-your-writes is not always guaranteed.
- Replicas also apply committed logical bugs.
- You still need independent backups.

**Adding a read replica** introduces a distributed element, yet still does not require splitting the application into microservices.

## 23. Vertical scaling, multiple processes, and monolith replicas

Rather than jumping straight to distributed domain services, there is a sensible "scaling ladder."

### 23.1. Step 1 — Optimize what is slow

Use profilers, SQL query plans, memory allocation profiles, connection pool metrics, and cache analysis. A proper index can improve a query far more than extracting a service.

### 23.2. Step 2 — Vertical scaling

**Vertical scaling** upgrades resources on one machine/node: CPU, RAM, storage, or I/O tier. Benefits include:

- No changes to business APIs.
- Preserved transaction boundaries.
- Simple deployment and debugging.

Limits:

- Hardware ceiling of a single machine.
- Nonlinear cost at high tiers.
- Possible downtime during resizing.
- Still a single failure domain without replicas/failover.

### 23.3. Step 3 — Increase intra-host concurrency

Multiple web workers, threads, or async I/O can exploit multi-core CPUs and hide I/O latency. However, **in-memory RAM state is not shared across processes**; important sessions/counters must use an appropriate shared store.

### 23.4. Step 4 — Replicate the monolith

~~~text
                     Load balancer
                    /             \
                   v               v
               App Node A       App Node B
                    \             /
                     v           v
                        DB
~~~

Benefits:

- Increases HTTP capacity when the app tier is the bottleneck.
- Tolerates loss of one app node under proper assumptions.
- Enables rolling/canary deployments.

Costs:

- Session management.
- Shared caches/stores.
- Cross-instance idempotency.
- Health checks and load balancing.
- The DB can still become the bottleneck.

### 23.5. Stateless app tier

To replicate easily, minimize reliance on **unique in-memory state in a single instance**. Use:

- Appropriate signed sessions/tokens or a shared state store per policy.
- Stable operation IDs.
- Durable queues.
- The DB for business data and authoritative state.

"Stateless" does not mean the app **has no database**; it means any instance can be replaced without losing required session or operation state.

### 23.6. Step 5 — Extract specialized workloads

Examples:

- Dedicated search indexing/query engine.
- GPU grading workers.
- Analytics batch store.
- Media transcoding.

Extracting one **proven bottleneck** is much easier to control than splitting every feature at once.

### 23.7. Step 6 — Extract independent bounded contexts

Consider splitting into multiple domain services only when operational, team, or data pressures are clear. Re-measure **latency, consistency, and total cost** after each extraction.

### 23.8. The ladder does not have to be followed rigidly

If regulatory requirements force regional data isolation or you must sandbox untrusted code from day one, you can isolate specific components **before hitting CPU limits**. This ladder is a **mental framework**, not a rigid law.

## 24. Total cost of ownership: an engineering economics problem

Architecture choices are not just server bills; you must consider **build time, operational staffing, outage impact, and missed business opportunities**.

### 24.1. A TCO model

A simple model:

\[
C_{\mathrm{total}}
=C_{\mathrm{infra}}
+C_{\mathrm{operations}}
+C_{\mathrm{development}}
+C_{\mathrm{incidents}}
+C_{\mathrm{migration}}.
\]

Terms can be estimated per quarter or year:

- \(C_{\mathrm{infra}}\): compute, DB, storage, bandwidth, queues.
- \(C_{\mathrm{operations}}\): maintenance labor, on-call, training, security.
- \(C_{\mathrm{development}}\): integration, contract tests, CI/CD, feature changes.
- \(C_{\mathrm{incidents}}\): downtime and recovery labor under a risk model.
- \(C_{\mathrm{migration}}\): one-time or amortized across years.

### 24.2. Hypothetical comparison of two approaches

| Monthly cost | Modular monolith | Multiple domain services |
| --- | ---: | ---: |
| App compute | 200 units | 300 units |
| DB/storage | 300 | 400 |
| Extra networking, tracing, queues | 50 | 250 |
| Engineering operations | 400 | 1,000 |
| **Example total** | **950** | **1,950** |

The units are arbitrary and **purely hypothetical**, excluding development drag and incident costs. This table does not prove a monolith is always cheaper: large systems can save substantially by **autoscaling only one hot service**.

### 24.3. When splitting a service can save money

Suppose grading needs expensive GPUs while reading lessons only needs small CPUs:

~~~text
All-in-one monolith instances:
  every instance carries a GPU?

Separated grading worker:
  API instances: CPU
  Grading pool: GPU only when needed
~~~

Extracting that workload can cut costs **if the workload and platform would otherwise force co-located hardware** in the monolithic setup. Even so, you can keep one codebase with a separate GPU worker pool; **splitting compute resources does not require splitting all business domains and data ownership**.

### 24.4. Expected cost of risk

An expected-value model:

\[
E[C_{\mathrm{incident}}]
=\sum_i P_i\cdot L_i
\]

where \(P_i\) is the probability of incident type \(i\) per period and \(L_i\) is estimated loss. Keep in mind such estimates carry high uncertainty and incidents **can be correlated**.

### 24.5. Do not optimize for the lowest VM bill alone

A cheap infrastructure setup where nobody knows how to restore backups carries huge risk. A microservices setup that looks impressive on paper yet floods the team with alerts can cause critical signals to be missed. TCO should reflect **reliability and actual operational capacity**.

### 24.6. The option value of deferring irreversible splits

A modular monolith with clean boundaries creates **option value**: you can wait until you know for certain which domain is hot or needs independence, and extract it then. Early commitments rarely pay off while the product is still shifting.

## 25. Signals favoring keeping a single machine or monolith

This is a list of **decision-supporting conditions**, not mathematical necessary-and-sufficient criteria.

### 25.1. New product with rapidly changing domain models

When validating product ideas, **shipping and learning from feedback** matters more than independent deployments for unstable domains.

### 25.2. Load remains comfortably below capacity

If realistic load tests show:

- Latency and error rates meet SLOs,
- CPU/RAM/DB retain healthy headroom,
- Backups/restores meet RPO/RTO, and
- Spikes can be handled via queues/caches,

then capacity gives no reason to split into distributed domain services.

### 25.3. Workflows require cross-table transactions

If enrollment, capacity, and receipts are tightly tied in one transaction, keeping one DB and simple application boundaries greatly reduces the risk of **partial commits**.

### 25.4. One small team owns the whole system

Without multiple independent release schedules, splitting services mostly adds deployment and contract churn.

### 25.5. Tightly coupled data and queries

If a single request frequently joins across domains with immediate consistency, splitting DBs along module names invites **distributed joins, API fan-out, and replication lag**.

### 25.6. Recovery targets permit a single host

If losing a host allows bounded downtime and tested backup/DR drills meet targets, single-machine hosting can satisfy availability needs. This must be **approved against business requirements**, not chosen merely because the team likes simplicity.

### 25.7. Immature distributed operations

Without cross-service request tracing, network-fault testing, or on-call practices, increasing the number of services can **lower real-world reliability**.

### 25.8. Only one capability has a distinct workload profile

For example, only grading requires GPUs: extracting a grading worker is enough at this stage. There is no inherent reason to break out identity, courses, enrollment, and notifications right away.

### 25.9. No geographical or data sovereignty constraints

If data can reside centrally, latency from one region meets SLOs, legal partitioning is unnecessary, and multi-site offline use is not required, one region and one primary store may suffice.

### 25.10. The team already has effective modularization

If changing a feature mostly edits the owning module without breaking others, many of the **maintainability benefits** promised by microservices are already being achieved without adding a network layer.

## 26. Signals to consider distribution or service extraction

There is no single threshold like "100,000 users" to turn on microservices. Notable signals include:

### 26.1. Load exceeds single-machine capacity after optimization

Profilers, load tests, and capacity planning show a single host can no longer satisfy **latency/throughput/cost SLOs** despite reasonable optimization.

### 26.2. Data outgrows a single DB node

The dataset exceeds the storage, IOPS, or write throughput of one node; partitioning/sharding, data separation, or specialized stores are needed.

This is a **distributed data decision**, not necessarily a reason to split every application module simultaneously.

### 26.3. Availability SLOs exceed what one host can offer

Requiring uninterrupted service across a **host/AZ/region** failure calls for redundancy across independent failure domains. This can be achieved with **multiple monolith replicas and HA databases**—microservices are not mandatory.

### 26.4. Sharply different workload profiles

Search, video processing, AI inference, and transactional checkout have **different resource and latency profiles**. Separating worker/compute pools enables efficient autoscaling and isolation.

### 26.5. Genuine fault-isolation requirements

If an untrusted or CPU-hungry component can crash an entire process, **process isolation and resource quotas** may be mandatory. Test to verify that failure in that component **does not halt** critical capabilities.

### 26.6. Multiple teams owning stable domains

Teams need independent deployments, clear contracts, and autonomous change processes; monolith release coordination across domains has become a recurring bottleneck.

### 26.7. Legal or security boundaries

Requirements separating data by region, system, or privilege level can demand harder boundaries than in-process code modules.

### 26.8. Multi-site operation required when disconnected

For example, schools at multiple locations needing offline operation and later synchronization. That is a **true distributed requirement** needing conflict resolution and merge protocols—impossible to satisfy purely with a central single-machine app.

### 26.9. Change analysis shows persistent cross-team coupling

If two stable domains continually force joint releases due to shared code/configs and separate ownership, consider **extracting** a bounded context—after checking whether stricter module boundaries inside the deployable can solve it first.

### 26.10. Signals should lead to proportionate solutions

| Signal | First option to evaluate | Do not jump blindly to |
| --- | --- | --- |
| App CPU rising | Profile, add workers/CPU, replicas | 20 microservices |
| Slow DB queries | Indexes, schema, query plans | Separate DB per endpoint |
| Grading API hurts lesson reads | Worker pool and resource isolation | Distributing every domain |
| Host crash causes downtime | Replicas, failover, DR | Service-per-table |
| Multi-team deploy conflicts | Modular boundaries, release process | Instant microservices |
| Regional data residency | Regional data architecture | One global DB unconditionally |
| Write throughput exceeds one node | Partitioning/sharding/right store | Turning all logic into RPCs |

### 26.11. When deciding to split, write an explicit hypothesis

Example:

~~~text
Extracting the Grading worker to a GPU pool will:
  - keep lesson-reading API p95 latency under 200 ms
  - reduce GPU cost during low load
  - avoid losing or duplicating jobs on worker crashes
  - preserve existing access controls and authoritative grade data

Accepted additional overhead:
  - queue and job versioning
  - retries, idempotency, dead-letter handling
  - backlog monitoring
~~~

Such a decision **can be verified with benchmarks and fault tests**.

## 27. Anti-patterns: an over-tangled monolith vs. premature distribution

Do not turn "keeping a monolith" into an excuse to avoid design:

### 27.1. Big ball of mud

~~~text
courses imports progress
progress imports billing
billing imports courses
every module writes directly to the users table
~~~

This signals **code and data coupling**, not proof that a network boundary is needed. Fix boundaries and ownership first.

### 27.2. Distributed monolith

A system with 15 services where:

- Every feature requires deploying all of them together,
- Services freely read/write the same tables,
- Long synchronous RPC chains exist, and
- Services share a common model package requiring lockstep updates,

pays **distributed costs** without gaining **independent benefits**.

### 27.3. Microservice per table

~~~text
users table -> users service
courses table -> courses service
lessons table -> lessons service
submissions table -> submissions service
~~~

If every workflow must join across four services, the design creates **chatty networks** and difficult transactions. Splitting by **business capability / bounded context and owned data** is sensible; one table = one service is not.

### 27.4. Shared database without ownership

Independently deployed services directly mutate one schema without contracts. A migration in service A can break service B unexpectedly. For real independence, you need **data ownership and API design**, not just separate Dockerfiles.

### 27.5. Using events for every interaction

An operation requiring an immediate read result and strict invariants does not automatically fit eventual consistency. Using events "because it is modern" can increase debugging difficulty and correctness risk.

### 27.6. Turning every internal call into synchronous RPC

Extracting a module while converting every fine-grained internal method directly to HTTP creates **N+1 calls, fan-out, and timeout chains**. Design **coarse-grained** business APIs before splitting.

### 27.7. Putting all "microservices" on one host for HA

Running 12 containers on the same VM does not survive losing that VM. They still share the host failure domain, while adding more distinct process failure points.

### 27.8. Kube-first without requirements

Container orchestration is valuable at the right scale. Building a full service mesh, autoscaling, and tracing stack for a small deployment can **increase operational toil** without advancing business goals. Choose tooling based on concrete needs.

### 27.9. "Monoliths never scale"

A monolith can scale vertically, add workers, leverage caches/CDNs, replicate the app tier, and scale its DB appropriately. Limits appear for **specific workloads and deployments**, not from the architectural label.

### 27.10. "Microservices automatically increase availability"

Adding serial dependencies without fallbacks and failover can **reduce** end-to-end availability. Verify blast radius and fault isolation by testing, not on architecture diagrams.

## 28. Gradual extraction roadmap: preserve reversibility

When evidence shows a bounded context should be extracted, the safe path is usually **incremental**, not a full rewrite.

### 28.1. Step 1 — Clean up boundaries in code

Before:

~~~text
Progress reads grading internal table
Enrollment edits grading status
Grading imports progress internals
~~~

After:

~~~text
Progress -> GradingReadPort
Enrollment -> GradingCommandPort
Grading owns its data/invariants
~~~

This happens **inside the monolith**, with no network yet, and can be thoroughly tested.

### 28.2. Step 2 — Measure cross-boundary traffic

Record:

- Methods and payloads.
- Calls/second and payload sizes.
- Cross-module queries.
- Cross-boundary transactions.
- Latency/error budgets.
- Invariant ownership.

If a boundary still needs 1,000 tiny sequential calls/second, redesign the API before putting an RPC in the middle.

### 28.3. Step 3 — Pick a capability with clean inputs/outputs

For example, a grading worker accepts:

~~~json
{
  "operation_id": "grade-317",
  "submission_id": "S-317",
  "grading_policy_version": "v4"
}
~~~

The job executes idempotently and writes results to the authoritative store per contract. Extracting such a capability is usually much easier to validate than extracting a central module called on every request.

### 28.4. Step 4 — Strangler pattern

Old and new paths can coexist under control:

~~~text
                       Router / feature flag
                       /                   \
                      v                     v
                 Old grading         New grading worker
~~~

Running in parallel can support **shadow reads/comparisons** for pure or read-only operations. For **writes/side effects**, never trigger two real production side effects just to compare outputs; use a side-effect-free shadow mode or synthetic test data.

### 28.5. Step 5 — Contracts and compatibility

Design:

- Versioned schemas/payloads.
- Timeouts and retries.
- Idempotency/operation IDs.
- Service auth/identity.
- Consistency semantics.
- Backward compatibility.
- Observability.
- Contract tests.

### 28.6. Step 6 — Migrate data carefully

If a DB split is needed:

1. Identify the authoritative source of truth.
2. Take a snapshot / backfill data at a defined point.
3. Use CDC/outbox for ongoing updates according to rules.
4. Reconcile counts, hashes, and invariants.
5. Cut over write ownership in a controlled step.
6. Keep a rollback plan, while **not assuming rollback is trivial once writes occur on both sides**.

Non-atomic **dual writes** easily drift, requiring strict protocols and reconciliation.

### 28.7. Step 7 — Canary and observe

Shift a fraction of traffic under guardrails and measure:

- Correctness/invariant violations.
- p95/p99 latency.
- Error rate.
- Queue backlog.
- Retry/duplicate counts.
- Cost and incident burden.

If targets are missed, have **conditions to roll back or halt expansion**, rather than pressing onward solely due to sunk cost.

### 28.8. Step 8 — Remove old code only with evidence

Delete the legacy path only after:

- Zero remaining callers,
- Reconciled data,
- Verified retention/restore paths,
- The new service meets SLOs and on-call readiness, and
- No pending legacy side effects remain.

### 28.9. Reversibility is an engineering requirement

An extraction without rollback or data reconciliation is risky. Limit the blast radius of each step so that **if an experiment fails, prior behavior can be restored without losing valid data**.

## 29. Case study A: learning platform at launch

A team is building a coding platform for 15 pilot schools. This is a **hypothetical** decision-making exercise, not data from a real company.

### 29.1. Requirements

~~~text
Users registered:          12,000
Peak concurrent learners:  600
Peak requests/s:           120
App p95 target:            300 ms (primary read APIs)
Submissions/day:           7,000
Dataset DB:                80 GB
Team:                      4 developers
Availability objective:    99.5% over defined measurement window
RPO:                       <= 30 minutes
RTO:                       <= 3 hours
~~~

These numbers simply provide **exercise context**. Do not conclude any arbitrary server automatically handles 120 req/s: actual capacity depends on code, queries, hardware, payloads, and load profile.

### 29.2. Initial proposal

~~~text
                  Browser / mobile
                         |
                         v
                    Web server
                         |
                         v
                Modular monolith
        +-----------+-----------+--------+
        |           |           |        |
     Identity    Courses   Enrollment  Grading
        |           |           |        |
        +-----------+-----------+--------+
                         |
                         v
                 Transactional DB
                         |
                         +----> Backup + log archive
                         |
                  Background job queue
                         |
                         v
                   Grading worker
~~~

If the worker runs on the same host, it still shares a single host failure domain. If the queue/DB are managed external services, the **overall system already has distributed dependencies**, even while domain logic mostly stays inside a modular monolith.

### 29.3. Why not split into six microservices yet?

The team has four developers, business rules are still shifting, and enrollment and progress are tightly linked in data. Six services would introduce:

- Multiple API/version contracts.
- Multiple deployment units.
- More complex integration tests.
- Extra RPCs to render a single lesson page.
- Multiple state stores needing recovery procedures.

There is no evidence yet that those costs are offset by gains from independence.

### 29.4. What still must be designed from day one

Even a small monolith needs:

- Module boundaries and code ownership.
- DB constraints and transactions.
- Session/permission enforcement.
- Tested backup restores.
- Timeouts/retries for external providers.
- Queue/job idempotency for durable background jobs.
- Metrics and load testing.

**Keeping things simple does not mean accepting poor correctness or missing recovery.**

### 29.5. An empirical measurement run

Suppose a load test simulating the expected workload yields:

| Load level | Read API p95 | Error rate | App CPU | DB CPU |
| --- | ---: | ---: | ---: | ---: |
| 60 req/s | 80 ms | 0.0% | 18% | 15% |
| 120 req/s | 125 ms | 0.0% | 37% | 28% |
| 240 req/s | 220 ms | 0.1% | 70% | 53% |
| 360 req/s | 510 ms | 1.8% | 95% | 69% |

**These figures are fabricated for the lesson**, not real benchmark results. With a p95 target under 300 ms at 120 req/s and 2x expected headroom, the team has **evidence** to keep the modular monolith in the near term—while still testing submission bursts, dependency failures, and verifying the load mix.

### 29.6. Grading decision

Grading jobs can cause sharp CPU spikes. Instead of splitting every domain, use:

- A durable job queue/outbox.
- Dedicated workers with concurrency limits.
- Explicit states (`QUEUED/RUNNING/COMPLETED`).
- Idempotency keyed by submission ID.

If GPUs are needed later, move only the worker onto GPU hosts while keeping the same domain contract.

### 29.7. Availability decision

A 99.5% availability target does not justify ignoring outages. You still need:

- A single-host failure runbook.
- Independent, tested backups.
- Drill-verified RPO/RTO.
- Monitoring and automated restarts.

If the business later requires staying online **even when a host fails**, the next step can be **replicated app instances + DB failover**, without necessarily adopting microservices.

### 29.8. Case A conclusion

**Evidence-backed decision:** modular monolith, DB transactions, durable background workers, backups/observability, and load testing against realistic traffic. Do not add network boundaries for capabilities that do not yet need independence.

## 30. Case study B: the same product after growth

Three years later, the hypothetical situation has changed:

~~~text
Registered learners:       3,000,000
Peak requests/s:           9,000
Peak grading jobs/s:       500
Media uploaded/day:        8 TB
Regions served:            3
Engineering teams:         12
Strict score correctness:  required
Availability target:       higher than stage A
~~~

**Do not conclude from these numbers that every module must become a service.** Analyze each bottleneck and requirement individually.

### 30.1. Signal one: heavy lesson-read traffic

If most traffic reads static content:

~~~text
Browser -> CDN -> static lesson/media
            |
            +-> Origin on cache miss
~~~

A CDN and versioned static content can dramatically reduce origin load **without splitting the Courses domain into multiple microservices**.

### 30.2. Signal two: grading needs GPUs and batching

Grading can be extracted into a specialized worker pool:

~~~text
API monolith -> durable queue -> GPU grading workers
      |                              |
      +----------- DB/state --------+
~~~

Here one workload is distributed, requiring **job IDs, retries, idempotency, ordering, and model versioning**. Identity, courses, and enrollment can still remain in one deployable.

### 30.3. Signal three: database writes saturated

If 9,000 req/s is mostly reads, queries/indexes/caches might still suffice. If write throughput or lock contention genuinely exceeds one node, consider:

- Analyzing hot transactions.
- Evaluating partition keys.
- Read/write separation where contracts allow.
- Choosing storage/DB architectures suited to the required scale.
- Assessing cross-partition transaction costs.

**Splitting application code while still pointing everything at one bottlenecked DB** will not solve the root issue.

### 30.4. Signal four: teams and release cycles

The payments team faces different compliance, release, and security controls than the content team. If the bounded context is stable and needs independent ownership, **Billing** can be extracted into a service with its own datastore and protocols.

Extracting Billing requires:

- Stable operation/payment IDs.
- Idempotency and reconciliation.
- Clear source of truth.
- Auth and audit trails.
- Saga state if workflows span DBs.

Do not extract billing just because "every team wants its own service name."

### 30.5. Signal five: multiple geographic regions

If users span three regions with high RTT and data residency rules:

- Static content can be cached close to users.
- Read APIs may need regional replicas.
- Personal data may need regional storage.
- Some operations may require global coordination.

This is a **true distributed systems problem**. Determine which data **allows eventual consistency** and which requires **strong consistency**.

### 30.6. Danger of forcing everything onto a single machine

If measured capacity shows a single host cannot handle peak load, backups run too slowly, HA fails targets, and a team needs independent releases, insisting on **one host** invites frequent outages. "Simplicity" must never mean **ignoring physical limits**.

### 30.7. You do not have to move everything at once

One possible architecture:

~~~text
             Regional frontend / CDN
                       |
                       v
                Core modular monolith
                 /       |        \
                v        v         v
         Transactional  Search   Async Grading
            store        index    GPU worker pool
                 \
                  \--> Billing service (independent)
~~~

The actual topology depends on RPO/RTO and compliance rules; this diagram illustrates a **hybrid architecture**.

### 30.8. Criteria-based before/after comparison

| Metric | Before split | Target after split | How verified |
| --- | --- | --- | --- |
| Lesson read p95 | Exceeds SLO at peak | Meets SLO | Load test / canary |
| GPU load | Starves API | Grading isolated | Saturation test |
| Lost grading jobs | Unverified | No lost effects per contract | Kill worker / replay test |
| Billing releases | Coupled to core | Independent deployments | Contract / rollout test |
| Host-failure RTO | Too long | Meets target | DR drill |
| Cost | Measured baseline | Acceptable trade-off | Periodic TCO review |

No verification test in this table may be skipped simply because a diagram "looks scalable."

### 30.9. Case B conclusion

When requirements evolve, **some parts should be distributed**. Usually the right move is extracting **specific hotspots or clear bounded contexts**, keeping the rest simple until new signals appear. Decisions can evolve over time without invalidating the initial choice.

## 31. Cases that require distribution from day one

Do not turn "always start with a monolith" into dogma. Certain problems carry distributed requirements **directly in their specification**, even with few users.

### 31.1. Multi-site offline-first systems

Three schools must keep using the app even when Internet connectivity to headquarters drops. Each site needs **local data and offline processing**, syncing later.

This introduces:

- Conflict resolution.
- Replication and causal ordering.
- Data ownership.
- Merge rules and idempotency.
- Stale-data bounds.

A single monolith on a central server cannot meet the requirement to **keep operating when the link is down**.

### 31.2. Data sovereignty

Regulations require one user group's data to stay in one region and another group's in another. A single central DB cannot satisfy strict regional storage/control policies.

Even so, you may be able to deploy **the same monolithic codebase** independently per region with regional databases, rather than splitting every capability into microservices.

### 31.3. Device control / edge computing

A device must process sensor input within milliseconds even without cloud connectivity. Some computation must reside on **edge nodes**, while the cloud aggregates and coordinates; this is inherently distributed due to **data locality and offline autonomy**.

### 31.4. Distinct privilege and sandboxing needs

The app accepts untrusted user code for automated testing. That workload should not run in the same process or under the same credentials as the API holding passwords and grade records.

You need sandbox/process isolation with strict resource and network limits—which can be a **separate worker**, without forcing every business domain into microservices.

### 31.5. Surviving an entire region outage

If a system must survive a full region outage while continuing to accept writes under strict guarantees, it requires **multi-region replication, quorum/failover, or offline-write models**. That is a hard problem no single oversized machine can solve.

### 31.6. Data vastly exceeding a single node

If a workload processes petabytes of data or throughput beyond any reasonable single host, storage/compute must **partition and coordinate across multiple nodes** from the start. Even then, the front-end business API might remain a small monolith.

### 31.7. Distribute at the right layer

When distribution is required, ask **which layer must be distributed**:

- Storage?
- Compute?
- Deployment?
- Trust boundary?
- Geographic locations?
- Team ownership?

Sometimes only **one** of those layers needs to change.

## 32. Architecture decision matrix and scoring method

To avoid emotional debates, build a table of **evidence supporting each direction**.

### 32.1. Criteria table

| Criterion | Usually favors keeping a monolith | Usually favors targeted extraction |
| --- | --- | --- |
| Load/CPU/RAM | Clear headroom remains | Saturated even after optimization |
| Data | Fits one DB/node within RPO/RTO | Needs partitioning or independent store |
| Consistency | Many invariants need atomic transactions | Boundaries can operate independently |
| Team size | One team releasing together | Multiple teams with stable ownership |
| Availability | Planned recovery downtime allowed | Must survive node/region failures |
| Latency | RPCs would dominate request time | Compute near data/users reduces latency |
| Security | Single controlled trust domain | Mandatory sandbox/permission isolation |
| Workload | Uniform resource profiles | GPU/batch/search have distinct profiles |
| Operations | Limited ops capacity | Mature tooling and on-call practices |
| Cost | Extra services raise TCO | Targeted scaling measurably cuts TCO |

### 32.2. Should you sum scores?

You can assign numbers **to support discussion**, for instance per criterion:

~~~text
0 = no pressure to split
1 = early signs, unverified
2 = measured evidence
3 = mandatory requirement
~~~

Then document **the evidence, data source, owner, and measurement window**. Do not blindly sum everything into a single total and conclude:

> "Total score is 12, so we must use microservices."

One mandatory legal requirement can outweigh ten irrelevant performance criteria. **A decision matrix is a tool for structured questioning, not a mechanical decision algorithm.**

### 32.3. Architecture Decision Record (ADR) template

~~~text
Title: Keep core learning platform as modular monolith
Status: Proposed / Accepted / Superseded
Context:
  - measured peak load
  - team/ownership
  - consistency requirements
  - availability/DR objectives

Decision:
  - one deployable core
  - module APIs
  - transactional database
  - durable grading worker

Alternatives:
  - multiple domain services
  - multiple monolith replicas
  - managed queue/search service

Consequences:
  - simpler transactions
  - one release artifact for core
  - common failure domain until HA replicas

Revisit when:
  - p95/p99 or error budget violates SLO
  - compute/storage hits limit
  - independent team deployments become bottleneck
  - data locality/security boundary changes
~~~

Fill thresholds with **real measurements and requirements**, rather than copying example numbers into production specs.

### 32.4. Stopping points and reversal conditions

A strong ADR records:

- What proves the current architecture is no longer sufficient?
- How will a new alternative be validated?
- What are the rollback conditions?
- What data must be migrated and reconciled?
- Who operates it after transition?

Explicit **revisit triggers** prevent an initial choice from turning into irreversible technical debt.

## 33. An experimental process to validate architecture

Architecture is not validated by diagrams alone. You need **benchmarks, load tests, fault tests, and operational feedback** to verify whether a choice meets requirements.

### 33.1. Start with a representative workload

A workload mix might look like:

~~~text
GET /lessons/{id}          70%
GET /progress/{learner}    15%
POST /submissions          10%
POST /enrollments           5%
~~~

These percentages are illustrative; real mixes come from **production telemetry or authoritative specs**. Testing 100% `GET` requests with no writes hides lock contention and transaction bottlenecks.

### 33.2. Establish a baseline

Record:

- Completed requests/s.
- p50/p95/p99 latency.
- HTTP errors, timeouts, and retry counts.
- CPU/RAM/disk IOPS/DB locks.
- Queue depth/age.
- DB connection pool utilization.
- Infrastructure cost.

**Do not change architecture without a baseline** if your goal is proving performance or cost improvement.

### 33.3. Warm-up and caches

Initial benchmark runs can behave very differently from steady-state after:

- JIT warm-up,
- Full connection pools,
- Warm OS page caches,
- Primed DB buffer caches, and
- Autoscaler stabilization.

State **cold vs. warm conditions** explicitly and do not cherry-pick only the best run.

### 33.4. Open-loop vs. closed-loop load

A **closed-loop** load generator waits for each response before sending the next request. When the server slows down, the client automatically backs off, hiding queue buildup that occurs when real users keep arriving on schedule.

An **open-loop** test drives arrival rates independently of response time and exposes overload behavior. Both are useful depending on the goal; know which kind you are running.

### 33.5. Test spikes, not just steady averages

~~~text
0-5 min:    100 req/s
5-8 min:    500 req/s
8-15 min:   150 req/s
~~~

Observe whether the system **recovers after the spike**, or if queue backlogs keep growing even after traffic subsides.

### 33.6. Fault injection tests

Test cases:

1. Kill a web worker process.
2. Kill one replica in the cluster.
3. Slow down or disconnect the DB.
4. Crash a job worker after commit but before ack.
5. Drop an RPC response after remote side effects occur.
6. Throttle network bandwidth or inject high RTT.
7. Push a dependency into overload.
8. Restore a host from backup in an isolated environment.

The goal is verifying **invariants, error budgets, recovery time, and observability**—not just checking whether "the app is still up."

### 33.7. Comparing a monolith against two services

Hold constant or explicitly account for:

- Hardware/cost baseline (or explain differences).
- Request distribution.
- Dataset.
- Caching policy.
- Durability and consistency guarantees.
- Warm-up duration.
- Error budgets.

If a microservices setup uses 3x the CPU/RAM of a small VM monolith, you cannot compare requests/s while ignoring **cost and resource usage**.

### 33.8. Verify correctness alongside performance

Suppose adding workers raises throughput from 500 to 1,000 req/s, but **enrollments exceed course capacity** due to a race condition. That is not a valid improvement.

Invariants to verify:

~~~text
enrolled_count <= course.capacity
one final submission per attempt version
payment effect idempotent per operation ID
no unauthorized cross-tenant data access
durable job not silently lost
~~~

### 33.9. Test rollback

When extracting Grading, test:

- Shifting traffic back to the legacy path.
- Not losing or duplicating queued jobs.
- Reconciling state.
- Not breaking shared schemas.

An option lacking a **safe path back** must be rated as higher risk.

### 33.10. Summarize experiment findings

Document results clearly:

~~~text
Baseline:
  p95 = 450 ms @ 300 req/s
  error rate = 2.0%

After DB index + cache tuning:
  p95 = 180 ms @ 300 req/s
  error rate = 0.1%

Decision:
  Keep modular monolith.
  Reassess when forecast traffic or SLO changes.
~~~

Numbers here only illustrate **measurement-driven decision records**. If local optimization already meets requirements, distributing to "fix performance" lacks urgent evidence.

## 34. Guided practice exercises

### Exercise 1 — Is one machine the same as one process?

**Problem:** A VM runs two web workers, one job worker, and one DB process. Is this "one process" or "one machine"?

**Solution guide:** **One machine** running **multiple processes**. They share a host-level failure domain, rather than arbitrarily sharing RAM like threads inside one process.

### Exercise 2 — Can a monolith run on multiple nodes?

**Problem:** Two replicas run the same application and access a shared DB. Can the codebase still be a monolith?

**Solution guide:** Yes. The **logical/release unit** can remain a monolith even when replicated across hosts, though the deployment now has distributed characteristics.

### Exercise 3 — Modular monolith vs. ball of mud

**Problem:** Two systems each have one deployable. System A has module APIs and ownership; in System B every module writes to every table. Which is assumed easier to maintain?

**Solution guide:** System A has clear boundaries, reduced coupling, and preserves future extraction options. Being a single deployable **does not guarantee good code**.

### Exercise 4 — Single app with a remote DB

**Problem:** A single-process API queries a managed DB on another host. Which distributed failure modes apply?

**Solution guide:** Network timeouts, dropped connections, DB failover, unknown commit outcomes, retries, and network latency still occur. Monolith does not mean zero networking.

### Exercise 5 — Feature count vs. service count

**Problem:** A product has eight menus. Can you conclude it needs eight services?

**Solution guide:** No. Menu count does not determine bounded contexts, workloads, team ownership, or transaction boundaries.

### Exercise 6 — Users vs. load

**Problem:** One system has 1M accounts and peaks at 40 req/s; another has 10,000 accounts and peaks at 700 req/s. Which is a better sizing basis?

**Solution guide:** Measure **request rate, workload mix, CPU/IO demand, concurrency, and SLOs**; registered users alone are insufficient.

### Exercise 7 — Peak load

**Problem:** Average load is 20 req/s, but submission deadlines spike to 500 req/s. What is the risk of sizing for 20 req/s?

**Solution guide:** Queues/CPU/DB can saturate during peaks, causing timeouts. Design for peaks with headroom and potentially queues/backpressure.

### Exercise 8 — Calculating RPC latency

**Problem:** A workflow adds three sequential RPCs, each adding 2 ms network and 5 ms service time. What is the simplified additive total?

**Solution guide:** \(3(2+5)=21\) ms, excluding queueing and tail-latency effects.

### Exercise 9 — Parallel RPCs

**Problem:** Three independent RPCs take 20, 35, and 15 ms. Ignoring coordination overhead, what is the minimum parallel time?

**Solution guide:** Governed by the slowest branch, around **35 ms**. This does not apply if data dependencies exist among the calls.

### Exercise 10 — N+1 calls

**Problem:** A page lists 500 learners and calls the progress service once per learner. What is the risk and one fix?

**Solution guide:** It triggers **500 network calls**, inflating latency and load. Use a batch endpoint/query, projection, or controlled aggregation.

### Exercise 11 — M/M/1

**Problem:** Under an M/M/1 model with \(\mu=100\) req/s and \(\lambda=80\) req/s, compute \(\rho\) and \(W\).

**Solution guide:** \(\rho=80/100=0.8\). \(W=1/(100-80)=0.05\) s = **50 ms**. Valid only under steady-state M/M/1 assumptions.

### Exercise 12 — Near saturation

**Problem:** Still in M/M/1, increase \(\lambda\) from 80 to 95 req/s. How does average system time change?

**Solution guide:** From 50 ms to \(1/(100-95)=200\) ms. An 18.75% load increase quadruples latency here, showing queueing nonlinearities.

### Exercise 13 — Little's law

**Problem:** Steady throughput is 60 req/s with average time in system 0.25 s. What is the average number of requests in the system?

**Solution guide:** \(L=\lambda W=60\cdot0.25=15\). Do not assume exactly 15 requests are present at every instant.

### Exercise 14 — Amdahl's law

**Problem:** 25% of a workload is serial and 75% parallelizes across 4 cores. What is the modeled speedup?

**Solution guide:** \(S=1/(0.25+0.75/4)=1/0.4375\approx2.29\).

### Exercise 15 — Amdahl at infinite cores

**Problem:** With serial fraction \(s=0.1\), what is the asymptotic speedup limit as cores grow very large?

**Solution guide:** \(1/s=10\). Adding services or nodes does not eliminate non-parallelizable work.

### Exercise 16 — DB bottleneck

**Problem:** App CPU is 25% while DB CPU is 95% with many slow queries. Should you first scale app replicas from 2 to 20?

**Solution guide:** Fix the **DB bottleneck** (query plans/indexes/locks/pools/partitioning). Scaling app instances can increase concurrent queries and slow the DB further.

### Exercise 17 — Transactions

**Problem:** Creating a submission, updating an attempt, and writing a receipt must be atomic. What does one DB transaction offer compared to three independent DBs?

**Solution guide:** Atomic commit/rollback at one DB boundary. Three separate DBs require distributed workflows/protocols and partial-commit handling.

### Exercise 18 — Monoliths are not automatically atomic

**Problem:** A function calls a payment provider and then writes a JSON file. Why can it fail halfway even in one process?

**Solution guide:** Two separate side effects do not automatically share a transaction. A crash or timeout can succeed on payment while skipping the file write.

### Exercise 19 — Timeouts and unknown outcomes

**Problem:** Service A calls B to create an order; B commits, but the response is lost. A times out. Can A conclude no order was created?

**Solution guide:** No. A faces an **UNKNOWN** outcome; operation IDs, idempotency, and status queries/reconciliation are required.

### Exercise 20 — Layered retry amplification

**Problem:** Three nested layers each try up to 3 attempts. Under full multiplicative retries, what is the maximum number of calls reaching the bottom layer?

**Solution guide:** \(3^3=27\), illustrating retry-amplification risk.

### Exercise 21 — CAP

**Problem:** Is the statement "CAP says microservices must pick two of C, A, P regardless of whether partitions occur" accurate?

**Solution guide:** No. CAP concerns the trade-off between a **strong form of consistency and availability during a network partition** in distributed data stores as defined by the model.

### Exercise 22 — Linearizability vs. serializability

**Problem:** Are these two properties strictly synonymous?

**Solution guide:** No. Linearizability concerns real-time ordering of individual operations; serializability concerns equivalence of a transaction schedule to some serial schedule. Strict serializability combines stronger guarantees.

### Exercise 23 — Availability budget

**Problem:** Under a simple calculation over a 365-day year, how much downtime does 99.9% availability permit?

**Solution guide:** \(0.001\times525600=525.6\) minutes, about **8 hours 45 minutes 36 seconds**. Actual SLAs may specify different measurement rules.

### Exercise 24 — Availability of dependencies

**Problem:** Three independent serial dependencies each have 99.9% availability. Under the multiplicative model, what is combined availability?

**Solution guide:** \(0.999^3\approx0.997003=99.7003\%\). Real failures may be correlated or mitigated by fallbacks.

### Exercise 25 — Two services on one host

**Problem:** Does running identity and grading in two containers on the same VM protect against losing the VM?

**Solution guide:** No. Separate processes/containers isolate certain faults, yet still share the host failure domain.

### Exercise 26 — HA vs. DR

**Problem:** A system has backups restoring within 3 hours and no replicas. Does it have zero-downtime HA?

**Solution guide:** No. It has procedural **disaster recovery**, not uninterrupted failover.

### Exercise 27 — Replicas and accidental deletion

**Problem:** Primary accidentally deletes rows and replicas apply the delete. Do replicas replace historical backups?

**Solution guide:** No. Replication propagates logical mistakes too; backups/PITR or versioned history are needed.

### Exercise 28 — TCO

**Problem:** Option A has cheaper VMs yet requires twice as many on-call hours. Why is a VM bill insufficient to conclude A is cheaper?

**Solution guide:** TCO covers operations labor, incidents, development, infrastructure, and migration; compare across the same full scope.

### Exercise 29 — Service-per-table

**Problem:** A team proposes one service per DB table. What drawbacks can arise?

**Solution guide:** Workflows needing joins/transactions turn into RPC fan-outs and consistency headaches; boundaries should follow **business capabilities and data ownership**.

### Exercise 30 — Independent deployment

**Problem:** Two services must always deploy together with synchronized migrations. Do they really have independent deployment?

**Solution guide:** Not yet. They have separate deployment artifacts yet tight **version coupling**. Contract compatibility and ownership are needed.

### Exercise 31 — Modular monolith

**Problem:** Progress directly imports `grading._internal.repository`. Should you fix this by immediately adding an HTTP call?

**Solution guide:** First define Grading's **public interface** and dependency rules; add RPC only when deployment, scaling, or isolation benefits are proven.

### Exercise 32 — DB ownership

**Problem:** Two modules share a DB and Module A directly updates Module B's table. What is the risk?

**Solution guide:** Breaking invariants and silent breakage during B's schema changes. Call B's API or enforce governed access policies.

### Exercise 33 — GPU workers

**Problem:** Only grading needs GPUs. Must Courses, Identity, and Progress all become microservices?

**Solution guide:** No. Extract a **GPU job worker** backed by a durable queue while keeping the core as a modular monolith.

### Exercise 34 — Durable jobs

**Problem:** A server returns `202` and appends jobs to an in-memory Python list; crashes lose jobs. Which promise is broken?

**Solution guide:** The guarantee of **durable acceptance for processing** is violated. Use a durable queue/table/outbox and crash recovery.

### Exercise 35 — Caching

**Problem:** At 1,000 req/s with 80% served from cache before origin, roughly what load reaches the origin under the simple model?

**Solution guide:** \(1000(1-0.8)=200\) req/s, excluding refreshes and uncacheable requests.

### Exercise 36 — Caching scores

**Problem:** Should individual learner scores be cached under a single shared key `latest_score`?

**Solution guide:** No. That risks cross-user data leakage. Scope cache keys/policies by user/tenant, authorization, and freshness.

### Exercise 37 — Vertical scaling

**Problem:** Does upgrading a VM from 4 CPUs to 16 CPUs eliminate host SPOF?

**Solution guide:** No. Vertical scaling increases capacity, yet **the host remains a single failure domain** without redundancy.

### Exercise 38 — Replicating a monolith

**Problem:** With three monolith replicas behind a load balancer, why can't login sessions stay exclusively in replica A's RAM if requests reach replica B?

**Solution guide:** B lacks that session state. Use a shared session store, signed tokens, or proper session management rather than assuming shared local RAM.

### Exercise 39 — Data exceeding one node

**Problem:** A dataset outgrows one DB node while API business logic remains simple. Must every business module become a microservice?

**Solution guide:** No. You may need **distributed storage/partitioning** while keeping the application as a single deployable.

### Exercise 40 — Offline-first

**Problem:** A school needs grading to work for hours without Internet access. Can a cloud-only monolith meet that requirement?

**Solution guide:** No without local capability. You need local logic/storage at the offline site and a **sync/merge protocol** afterward.

### Exercise 41 — Privileges and sandboxing

**Problem:** Learners submit arbitrary code to execute. Should it run inside the same process holding DB admin credentials?

**Solution guide:** No. Use sandbox/process isolation, least privilege, and resource/network limits—without necessarily splitting every domain into microservices.

### Exercise 42 — Distributed monolith

**Problem:** A system has 15 services where every feature requires deploying all of them and writing directly to one shared schema. Identify the problem.

**Solution guide:** It incurs distributed operational costs without achieving independent deployment or ownership. Reduce shared DB coupling and redesign boundaries.

### Exercise 43 — Safe migration

**Problem:** Why is migrating data ownership to a new service via non-atomic dual writes risky?

**Solution guide:** One write can succeed in the old DB while failing in the new DB, causing state divergence. Use outbox/CDC, reconciliation, controlled ownership cutover, and rollback plans.

### Exercise 44 — Shadow traffic

**Problem:** Should live payment requests be duplicated to both old and new services just to compare responses?

**Solution guide:** No if both paths can charge real money. Shadow only reads/pure computations, or use a side-effect-free mode or fake provider per contract.

### Exercise 45 — Benchmark-driven decisions

**Problem:** Monolith p95 is 450 ms; after indexing and caching, p95 drops to 180 ms against a 250 ms SLO, and forecasted traffic remains moderate. Must you extract microservices to meet the SLO?

**Solution guide:** No. Experiments show the SLO is met; continue monitoring headroom, correctness, spikes, and reliability.

### Exercise 46 — Availability isn't just app instances

**Problem:** Two app replicas run on separate hosts sharing one single-node DB. The DB fails. What happens?

**Solution guide:** The system still has a **DB SPOF**. App redundancy alone does not remove shared dependencies.

### Exercise 47 — User-count thresholds

**Problem:** Is "at 100,000 users you must switch to microservices" a law of computer science?

**Solution guide:** No. Decisions depend on measured load, data size, team ownership, latency, consistency, cost, and failure requirements.

### Exercise 48 — Mandatory compliance requirement

**Problem:** Regulators require two user groups' data to reside in separate regions. Benchmarks show one fast server handles all traffic easily. Can regional separation be skipped?

**Solution guide:** No. **Data sovereignty** is an independent constraint regardless of performance. You can still deploy the same codebase separately per region.

### Exercise 49 — ADR

**Problem:** An ADR states only "Choose monolith for simplicity," omitting load, RTO/RPO, and revisit criteria. What is missing?

**Solution guide:** Measurable context, alternatives, trade-offs, failure requirements, assumptions, and **triggers to re-evaluate**.

### Exercise 50 — Hybrid architecture label

**Problem:** The core is a modular monolith, grading runs on GPU workers, media is served via CDN, and the DB has replicas and backups. Is this a monolith or a distributed system?

**Solution guide:** **Both descriptions apply at different scopes**: the core application is a modular monolith, while the overall system is distributed across hosts and services. Avoid forcing a one-dimensional label.

## 35. Pre-decision checklist: keep or distribute?

~~~text
[ ] I distinguish code architecture, deployment units, and host topology.
[ ] I do not equate one machine with one process.
[ ] I know a modular monolith can run across multiple replicas.
[ ] I do not derive service count from menu count or table count.
[ ] I have stated business invariants before choosing an architecture.
[ ] I have concrete SLOs with measurement points and traffic mix.
[ ] I know average load, peak load, and time-of-day variance.
[ ] I measure requests/s, throughput, CPU, RAM, storage, and network.
[ ] I identified the true bottleneck rather than guessing.
[ ] I checked slow SQL queries, indexes, and DB connection pools.
[ ] I understand RPCs add latency, timeouts, retries, and version compatibility.
[ ] I checked for N+1 calls and synchronous fan-out.
[ ] I evaluate tail latency (p95/p99), not just averages.
[ ] I know M/M/1 is an assumption-bound model, not a benchmark.
[ ] I know Little's law requires stability and consistent measurement scope.
[ ] I understand serial bottlenecks via Amdahl's law.
[ ] I do not assume multiplying app instances scales a hot DB.
[ ] I considered caching/CDN/batching before splitting domains.
[ ] I evaluated vertical scaling and its limits.
[ ] I distinguish workers/threads/async execution from network services.
[ ] I know adding local processes does not survive host loss.
[ ] I mapped explicit DB transaction boundaries.
[ ] I know sharing a process does not make external side effects atomic.
[ ] I do not split data needing atomicity without a solid solution.
[ ] I understand unknown outcomes when network requests/responses drop.
[ ] I plan idempotency, deadlines, and reconciliation where retries occur.
[ ] I do not replace local calls with deep synchronous RPC chains.
[ ] I distinguish serializability, linearizability, and CAP.
[ ] I know consistency needs per business operation.
[ ] I distinguish HA from backups/PITR and disaster recovery.
[ ] I defined RPO/RTO and acceptable failure domains.
[ ] I do not assume replicas automatically eliminate all SPOFs.
[ ] I evaluate end-to-end availability and correlated failures.
[ ] I have a DR runbook and tested restore procedures.
[ ] I include labor, incidents, and development in TCO.
[ ] I assessed on-call readiness, tracing, security, and CI/CD capacity.
[ ] I know which team owns each module and dataset.
[ ] I verify modular boundaries and dependency graphs.
[ ] I forbid modules from arbitrarily modifying other modules' internal data.
[ ] I avoid circular imports and bloated shared common modules.
[ ] I have unit/module and integration tests within the deployable.
[ ] I follow compatible schema migration practices.
[ ] I know which data can tolerate stale reads and which cannot.
[ ] I evaluated sandbox/process isolation for untrusted code.
[ ] I do not treat microservices as providing automatic zero trust.
[ ] I can isolate GPU/analytics workloads while keeping the core monolithic.
[ ] I checked for data residency or offline-first requirements.
[ ] I split only when supported by measured signals or mandatory constraints.
[ ] I write ADRs covering context, decision, alternatives, and consequences.
[ ] I know which triggers require revisiting the ADR.
[ ] I have baselines, experiments, and before/after measurements.
[ ] I test correctness and failure recovery, not just throughput.
[ ] I know data migration needs cutover, reconciliation, and rollback.
[ ] I never shadow live writes with real side effects unprotected.
[ ] I verified splitting services will not pointlessly inflate TCO or risk.
[ ] I preserve safe reversibility as evidence evolves.
~~~

## 36. Summary: the least-distributed option that still meets requirements

**Single machine** describes resource placement and failure domains; **monolith** describes how software is packaged and released; **modular monolith** describes organizational discipline inside one deployable. An application can have **clean, well-structured modules** running on **one or more machines** without creating multiple domain services. Conversely, a deceptively simple app can already be a distributed system because it talks to a database, object storage, or external providers over the network.

When data volumes are moderate, SLOs are met with headroom, teams are small, business rules need cross-table transactions, and domain boundaries are still evolving, **keeping a modular monolith or single-machine deployment can be the right engineering call**. It cuts RPCs, version skew, partial-failure modes, and operational overhead. Yet "simplicity" is only valuable if paired with **backups, security, transactions, monitoring, testing, and recovery procedures**. An unmodularized tangle of code is not a sustainable solution simply because it runs on one server.

When workloads outgrow a single node, host/region failure tolerance is mandatory, multi-site offline work is required, trust boundaries must be hardened, or multiple teams need independent releases, **distributing at justified boundaries** becomes necessary. Extraction can target **compute pools, storage, replicas, data regions, or specific business capabilities**—without breaking the entire product into dozens of microservices.

The sustainable workflow is **specify → measure → optimize within current bounds → scale deliberately → inject faults → verify gains → adjust**. Good architectural judgment is not choosing the label "monolith" or "microservices"; it is **a set of tested hypotheses and an adaptable path that satisfies correctness, performance, cost, and resilience as requirements change**.
