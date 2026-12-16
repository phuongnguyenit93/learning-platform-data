# Distinguishing Relational Inference from Side-Effecting Actions

In logic programming, a set of facts and rules describes which relations hold. The inference engine uses those facts and rules to find derivable relations. The output is usually a set of answers or derived facts. Inference answers the question **what is true according to the declared model**.

A side-effecting action mutates state or interacts with the outside environment: writing to a database, sending messages, calling APIs, creating resources, dispatching emails, or writing files. Actions answer the question **what the system will do after reaching a conclusion**.

These two parts often sit side by side in rule-driven applications, yet they carry different semantics and operational requirements. An inference engine may recompute results, explore multiple branches, evaluate rules in different orders, or execute in parallel. An external action can be unsafe if repeated, reordered, or only half-executed. Good design therefore draws a crisp boundary between deriving a fact and performing a mutation.

## 1. What is relational inference?

A logic program expresses knowledge through **facts** and **rules**. Facts state known relations; rules describe when a new relation can be derived from others.

For example, an organizational system might store parent relations:

~~~prolog
parent(An, Binh).
parent(Binh, Chi).

grandparent(X, Z) :-
    parent(X, Y),
    parent(Y, Z).
~~~

The first two facts declare parent relations. The grandparent rule says X is a grandparent of Z when there exists Y such that X is a parent of Y and Y is a parent of Z.

Query:

~~~prolog
?- grandparent(An, Who).
~~~

can infer:

~~~text
Who = Chi
~~~

The rule does not command "read line one, assign variable Y, then read line two". It describes the conditions for the grandparent relation to hold. The inference engine chooses how to find solutions according to the language and engine mechanics.

### 1.1. Facts, rules, and queries have distinct roles

| Component | Role | Example |
|---|---|---|
| Fact | Input knowledge treated as true in the model | parent(An, Binh) |
| Rule | Relation derivable from other conditions | grandparent(X, Z) if two parent relations chain together |
| Query | Question seeking solutions | grandparent(An, Who)? |
| Inference result | Answers or proved relations | grandparent(An, Chi) |

An inference result is knowledge within the model. It does not automatically mean sending a notification, creating a record, or calling a service. An answer like "order is eligible for refund" is a conclusion; transferring money is a separate action.

### 1.2. Datalog: relations defined in terms of other relations

Datalog illustrates relational thinking clearly. Suppose we have relations:

~~~text
employee(alice).
employee(bob).
manager(alice, bob).

reports_to(X, Y) :- manager(Y, X).
coworker(X, Y) :-
    reports_to(X, M),
    reports_to(Y, M),
    X != Y.
~~~

The rules describe reports_to and coworker relations. The query coworker(X, Y) asks the engine to find matching pairs. Depending on the engine, results may be computed bottom-up from input data to a fixed point, or top-down from the query goal.

A pure Datalog program focuses on relations and conclusions. The engine can cache intermediate results, recompute, or optimize evaluation order while keeping the exact same answer set per program semantics.

### 1.3. Inference can yield multiple solutions

A logic query can have zero, one, or many solutions. For example, an employee may report to multiple managers in a data model, or multiple paths may lead to the same relation.

Consequently, "what is the first solution?" differs from "what is the set of all solutions?". If ordering or selecting one specific solution matters to the business, state explicit priority or sorting criteria. Never rely on the incidental order in which the engine happens to find solutions.

## 2. What is a side-effecting action?

A side effect occurs when evaluating an expression or firing a rule changes something observable outside the logical result.

Examples include:

- Inserting or updating rows in a database.
- Sending emails, SMS, or push notifications.
- Calling a payment gateway or partner API.
- Publishing messages to a queue or event bus.
- Creating, modifying, or deleting files and infrastructure resources.
- Mutating global variables, shared collections, or dynamic program state.
- Writing audit logs or incrementing operational counters.

For example, concluding that a customer qualifies for an offer can be derived from relations:

~~~prolog
eligible(Customer) :-
    customer(Customer),
    active_membership(Customer),
    total_spend(Customer, Amount),
    Amount >= 10000000.
~~~

The rule above describes the eligible relation. Replacing it with a rule that both derives eligibility and calls a coupon-dispatch service mixes two responsibilities. When the engine re-finds solutions, replays events, or tries another branch, coupons may be sent multiple times.

### 2.1. A conclusion is not an imperative command

Suppose a query answers:

~~~text
eligible(alice)
eligible(binh)
~~~

The result states that Alice and Binh satisfy the conditions. It does not specify:

- Should a coupon be sent immediately?
- Which type of coupon should be sent?
- What happens if the customer already received a coupon?
- When to retry if the notification service fails?
- How to prevent duplicate sends if two workers process Alice concurrently?
- Who holds authority to approve the action?

These are orchestration decisions and side-effect policies. They belong in a separate contract.

### 2.2. An action can fail mid-flight

A logic query ends with either an empty solution set or a valid solution set. An external action has many intermediate states: started, request sent, received by remote system, completed, or outcome unknown due to timeout.

For example, a client calls a payment API and times out. The client does not know whether the partner charged the card. Retrying without an idempotency key can double-charge the customer. This is not a solution-finding problem; it is a distributed transaction and action-execution problem.

## 3. Why should inference and side effects not be mixed?

Relational inference is generally designed so the engine can evaluate flexibly. Side effects demand strict control over multiplicity, ordering, atomicity, and recoverability.

### 3.1. Backtracking can re-evaluate expressions

In Prolog, the engine backtracks to find subsequent solutions. If a predicate logs output or sends a message, that action can occur across multiple search branches.

For example:

~~~prolog
candidate(alice).
candidate(binh).

notify_if_eligible(Person) :-
    candidate(Person),
    write(Person),
    nl.
~~~

The query notify_if_eligible(Person) can print multiple candidates as the user asks for subsequent solutions. write is a side effect; it is not part of the candidate relation. If a branch fails after printing, what was written to the screen is not "undone" when the engine backtracks.

A pure logic query can be re-evaluated without altering the external world. Embedding I/O or state mutation inside predicates makes observable behavior depend on search strategy and backtracking.

### 3.2. The engine can re-evaluate or reorder execution

An inference engine may:

- Recompute relations when input facts change.
- Cache intermediate results and reuse them.
- Reorder equivalent condition evaluations.
- Execute independent branches in parallel.
- Stop early once enough answers are found.
- Retry a rule or evaluation pass after an error.

These optimizations are generally valid for inference as long as relational semantics are preserved. However, they can alter API call counts, email ordering, or written records if actions are embedded inside evaluation.

### 3.3. Side effects break purity and reproducibility

A pure relation is determined solely by facts and rules. Identical logical inputs in the same context produce the same conclusion set.

If a predicate reads wall-clock time, calls an API, generates random numbers, or mutates global state, results can depend on environment and timing. Re-running the same query can produce different answers or trigger extra actions.

This makes it difficult to:

- Test results against fixed datasets.
- Explain why a relation was derived.
- Cache or reuse results.
- Execute in parallel.
- Compare outputs before and after rule changes.
- Recover cleanly from mid-flight failures.

## 4. Prolog: relational predicates vs. impure predicates

Prolog allows writing pure logic relations, yet also provides predicates with side effects or search control. Authors must recognize the difference.

### 4.1. Pure relational predicates

Example ancestor relation:

~~~prolog
parent(An, Binh).
parent(Binh, Chi).
parent(Chi, Dung).

ancestor(X, Y) :-
    parent(X, Y).

ancestor(X, Y) :-
    parent(X, Z),
    ancestor(Z, Y).
~~~

The query ancestor(An, Who) finds An's descendants. The predicate describes a relation and can be reused across varied queries.

### 4.2. I/O is an action

~~~prolog
print_ancestor(Person) :-
    ancestor(An, Person),
    write(Person),
    nl.
~~~

write and nl write to an output stream. They create visible side effects even if a later branch fails. Requesting more solutions produces additional output.

If the goal is simply to display results, it is cleaner to let the query return answers and let the UI or application layer format and render them. The logic remains independently testable.

### 4.3. assert and retract mutate the program's dynamic database

Prolog offers predicates such as assertz/1 and retract/1 to add or remove clauses in the dynamic database. For example:

~~~prolog
remember_seen(Person) :-
    assertz(seen(Person)).
~~~

Each call adds a fact to program state. Subsequent queries observe the updated data. This is state mutation, no longer pure inference over a fixed fact set.

This mechanism can be useful in certain applications, yet requires defining data lifecycle, concurrency, deduplication, and recovery. If you only need to track seen items within one query, use local data structures or result collection rather than mutating the global logic database.

### 4.4. once and cut do not make side effects safe

once(Goal) limits evaluation to the first solution of Goal. Cut (!) prunes remaining backtracking branches. They affect search strategy and how many solutions are explored, yet provide no transactional guarantees for I/O or external mutations.

Using once to suppress extra calls to a side-effecting predicate masks symptoms without guaranteeing the action happens only once system-wide. Another request, worker, or retry after timeout can still repeat the action. Explicit idempotency and orchestration policies are required.

## 5. Datalog and the fixed-point model

Datalog is commonly used to derive relations from data. With recursive rules, the engine can repeatedly apply rules until no new facts are found. That stable state is the fixed point.

For example, graph reachability:

~~~text
edge(a, b).
edge(b, c).
edge(c, d).

reachable(X, Y) :- edge(X, Y).
reachable(X, Z) :-
    reachable(X, Y),
    edge(Y, Z).
~~~

From input edges, the engine derives reachable pairs. When no new pairs appear, the process reaches a fixed point.

Placing a message-sending action inside a recursive rule could trigger it on every round. The engine may also re-evaluate relations when new facts arrive or during full recomputation. Emitting messages mid-fixed-point risks sending far more messages than intended.

A cleaner model keeps derived relations strictly computational. Once final conclusions are settled, a separate component compares conclusions against processed state and decides which actions to run.

### 5.1. Monotonicity and negation

In monotonic Datalog programs, adding input facts generally only adds conclusions without removing prior ones. This supports incremental computation: the engine updates results as new facts arrive.

Negation complicates semantics. For example, concluding a customer has no overdue invoices depends on which scope makes the invoice set complete. Datalog often uses stratified negation or explicit semantic rules to avoid invalid cyclic negation dependencies.

If a "no violations" conclusion drives a critical action, confirm input data is complete first. Absence of a fact in a data source does not necessarily prove the event does not exist in reality.

## 6. Rule engines: activation conditions and consequences

Some rule engines separate the condition (`when`) from the consequence (`then`). When facts satisfy conditions, the engine creates an activation and places it on the agenda to await execution.

Rule-engine style illustration:

~~~text
rule "Flag high risk order"
when
    Order(status = "PENDING", amount > 10000000)
then
    insert(new RiskReviewRequired(order.id));
end
~~~

The `when` section specifies activation conditions. The `then` section executes the consequence—here inserting a risk-review request fact into working memory. Depending on the engine, consequences can mutate facts, emit events, or call external services.

This differs from pure relational models: rule engines can bind actions directly to rule activations. Authors must understand the engine's agenda policy and activation lifecycle.

### 6.1. Agenda and firing order

When multiple rules qualify, the engine may queue multiple pending activations. The agenda mechanism decides which activation runs first. Some engines support salience, activation groups, conflict resolution strategies, or loop controls.

If consequences cause external side effects, activation order can alter outcomes. For instance, one rule sending a notification before another rule updates order status can cause the notification to reflect stale status.

Do not rely on default activation order if ordering is a business requirement. Express dependencies or orchestration explicitly, and test overlapping rule matches.

### 6.2. An updated fact can re-activate rules

A consequence can insert, update, or delete facts in working memory. That alters other rules' conditions and can create new activations. If a rule updates a fact in a way that keeps its own conditions satisfied, it may fire repeatedly or loop.

Determine:

- Which facts are inputs vs. derived results?
- When is an activation considered already processed?
- Which updates cause rules to re-activate?
- Are processed markers or activation groups needed?
- Can consequences re-run upon session recovery?

For external actions, working memory alone cannot guarantee exactly-once execution. Idempotency keys, processed-state records, or reliable messaging protocols are needed.

## 7. SQL: relational SELECT vs. data-mutating DML

SQL also demonstrates the boundary between relational queries and actions.

A typical SELECT describes the set of rows to read:

~~~sql
SELECT order_id, customer_id, amount
FROM orders
WHERE status = 'PENDING'
  AND amount >= 10000000;
~~~

It returns matching orders. The application can use that result set to decide which orders need review.

INSERT, UPDATE, and DELETE statements mutate data:

~~~sql
UPDATE orders
SET status = 'REVIEW_REQUIRED'
WHERE status = 'PENDING'
  AND amount >= 10000000;
~~~

An UPDATE executes a write action. It can violate constraints, be rolled back by a transaction, or contend with concurrent operations. Transaction boundaries and error handling must be defined.

Note also that SELECT is not guaranteed completely side-effect-free: some DBMSs allow user-defined functions, sequence calls, or stateful functions inside queries. Never rely on evaluation order or call counts for such functions unless guaranteed by the DBMS. Declarative queries can be reordered and optimized within SQL semantics.

A clean pattern uses SELECT to identify candidates, checks business rules, and performs DML or service calls inside a controlled orchestration step.

## 8. Separating inference and actions into two phases

An architecture is usually easier to reason about when split into:

1. Receive and validate input data.
2. Infer relations or decisions from facts and rules.
3. Verify outcomes against business policy and permissions.
4. Generate identified action requests.
5. Execute actions via an orchestration component.
6. Record outcomes, errors, and processing status.
7. When needed, update facts and re-run inference.

This flow can be illustrated as:

~~~text
Events / input data
          |
          v
  Facts and relations
          |
          v
   Inference engine
          |
          v
Conclusions / decisions
          |
          v
    Policy checks
          |
          v
Action requests with IDs
          |
          v
Side-effect orchestrator
          |
          v
API / DB / Queue / Email
          |
          v
Outcomes and process state
~~~

The boundary between conclusions and actions enables testing rules in isolation. The same fact set can answer multiple questions or simulate a policy without actually sending messages or mutating external systems.

### 8.1. Example: identifying orders needing review and issuing review commands

Inference can identify risky orders:

~~~prolog
requires_review(Order) :-
    order(Order),
    order_status(Order, pending),
    order_amount(Order, Amount),
    Amount >= 10000000.
~~~

The query returns the list of orders needing review. The orchestrator takes that list and creates review commands:

~~~text
for each Order in inferred_review_orders:
    command_id = stable_id("risk-review", Order.id)
    submit ReviewCommand(command_id, Order.id)
~~~

Here `stable_id` represents a deterministic identifier derived from action type and target entity. The orchestrator or command receiver tracks `command_id` so re-sending the same request does not create duplicate business requests.

If order status changes after inference, the executor still must verify current conditions or use a transaction/atomic conditional update. A conclusion true at time T is not guaranteed still true at time T+1.

### 8.2. Decisions can be persisted as data

Rather than calling APIs mid-inference, the system can persist a decision record:

| Field | Meaning |
|---|---|
| decision_id | Unique identifier of the conclusion |
| subject_id | Entity evaluated |
| rule_version | Rule-set version |
| outcome | Conclusion such as APPROVED or REVIEW_REQUIRED |
| evidence | Facts supporting the conclusion |
| evaluated_at | Evaluation timestamp |
| status | Pending or processed status |

Decision records help explain why the system chose an action. They also support auditing and workflow replay. Define decision validity periods: an old conclusion may become stale when facts change or rules update.

## 9. Controlling side effects: idempotency, transactions, and retries

Even after separating inference from actions, execution still requires safe engineering.

### 9.1. Idempotency

An idempotent action leaves the target state identical when repeated. For example, setting a resource status to ACTIVE multiple times keeps the same final state. Yet the action might still write logs or emit messages multiple times.

An idempotency key helps the system recognize duplicate submissions of the same business request. For example, `command_id` can be stored with a unique constraint in a commands table. When the same ID arrives again, the system returns the prior result or resumes per policy instead of applying a fresh effect.

Idempotency does not automatically solve all distributed failures. Define key scope, retention window, behavior when the same key arrives with a different payload, and handling for in-flight requests.

### 9.2. Transactions and transactional outbox

If a transaction must both update business state and publish an event, writing to a database and sending a message to a broker generally cannot be treated as one atomic operation when the two systems do not share a transaction.

Transactional outbox is a common pattern: within the same database transaction, the application updates business data and inserts a row into an outbox table. A separate process reads the outbox and publishes messages, then marks or tracks progress upon success.

This avoids committing database state while losing the message if the app crashes before sending. Consumers should still support deduplication because messages may be redelivered after errors or timeouts.

### 9.3. Retries must account for unknown outcomes

If a request times out, the client does not necessarily know whether the action succeeded. Safe retries require idempotency or a status-query protocol. For non-repeatable operations, handle the "unknown outcome" state and reconcile before retrying.

Never place ad-hoc retry loops inside inference predicates. Retries belong in the communication and action-execution layer, where timeouts, backoff, retry caps, dead-lettering, and failure observability can be managed.

### 9.4. Ordering and authorization

If action B must run only after action A succeeds, model that dependency in a workflow or orchestrator. If a conclusion requires human approval, inference should only emit a pending approval request. The executor must verify identity and authorization before acting.

A logic rule can prove an entity meets business criteria, yet does not automatically authorize the caller to mutate that entity.

## 10. Desired state: declare target state, let controllers apply changes

The desired-state model clearly illustrates the separation between describing state and performing concrete actions. The author declares desired resources, replica counts, or configuration. A controller observes current state, computes the diff, and runs operations to converge the system.

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: api
spec:
  replicas: 3
  selector:
    matchLabels:
      app: api
  template:
    metadata:
      labels:
        app: api
    spec:
      containers:
        - name: api
          image: example/api:v2
~~~

The config file describes the desired state. The controller may create Pods, replace unhealthy Pods, adjust replica counts, or run rollouts. Those operations are side effects on the cluster.

A controller may reconcile repeatedly due to new events, timeouts, or unconverged state. Thus it must be safe to re-run. Applying the same configuration repeatedly must not recreate every resource from scratch; the controller compares desired state against actual state and applies only necessary changes.

This parallels logic architecture: rules determine the desired state or conclusion; another component turns conclusions into controlled actions.

## 11. Java Stream: compute results first, perform side effects intentionally

Java Streams offer a smaller-scale illustration of this boundary. A pipeline should describe filtering and transformations over data:

~~~java
List<ReviewCommand> commands = orders.stream()
    .filter(Order::isPending)
    .filter(order -> order.amount().compareTo(limit) >= 0)
    .map(order -> new ReviewCommand(order.id()))
    .toList();
~~~

The code builds the list of commands to submit. Filter and map functions should avoid mutating the source or shared state.

After the pipeline completes, an orchestration layer can submit the commands:

~~~java
for (ReviewCommand command : commands) {
    reviewService.submit(command);
}
~~~

This loop marks clearly where actions occur. Transactions, retries, idempotency keys, and logging belong here. If using a parallel stream with `forEach` to call APIs directly, concurrency limits, ordering, partial failures, and safe repeatability must be managed; never treat parallel streams as a default side-effect orchestrator.

## 12. Testing inference and actions separately

The two layers have different correctness criteria. A rule set may infer accurate conclusions while the command executor has bugs. Conversely, the executor may reliably dispatch commands built from a flawed conclusion.

| Area to test | Question | Test examples |
|---|---|---|
| Facts and schema | Is input data valid in structure and domain? | Missing fields, duplicate keys, orphan relations |
| Rules | Do conclusions match facts? | Positive inference cases, zero-solution cases |
| Recursion and negation | Do results converge and respect data scope? | Cycles, late data, stratified negation |
| Multiple solutions | Do solution set and ordering match the contract? | Multiple inference paths, tie-breaking |
| Actions | Right command, target, and authorization? | Command payload, authorization |
| Retries and repetition | Does re-sending create duplicate side effects? | Same idempotency key, timeout after server success |
| Transactions | Are state and events consistent? | Rollback, failure before/after commit |
| Recovery | Does the system resume cleanly after interruption? | Unsent outbox rows, consumer reprocessing |
| Audit | Can conclusions and actions be explained? | Rule version, evidence, command ID, process state |

### 12.1. Testing rules with examples and properties

For each rule, prepare data verifying:

- Valid conditions produce the expected conclusion.
- Failing any single condition prevents the conclusion.
- Multiple derivation paths lead to the same conclusion.
- Duplicate facts do not corrupt results.
- Cycles or recursive relations do not cause infinite loops.
- Missing data and boundary values are handled per contract.

When results are relation sets, compare sets rather than assuming enumeration order. If ordering matters, declare and test ordering criteria explicitly.

### 12.2. Testing actions with simulated environments

Execution components should be tested separately with mocks or sandboxes for APIs, queues, and databases. Test pre-send failures, post-send timeouts, error responses, duplicate command IDs, and two workers concurrently processing the same command.

A test verifying an API is called once in the happy path does not prove the system avoids duplicates during retries or recovery. Test idempotency at the actual action receiver.

## 13. Common design mistakes

- **Calling APIs directly inside predicates:** a logic query may be evaluated multiple times or across multiple branches, causing duplicate API calls.
- **Writing business audit logs while searching for solutions:** backtracking or recomputation may log entries for branches ultimately discarded.
- **Using assert/retract as an uncontrolled state store:** subsequent queries see mutated state, making outputs history-dependent.
- **Relying on the first solution's ordering:** the engine can alter search strategy; if precedence matters, declare explicit criteria.
- **Confusing conclusions with authorization:** meeting business criteria does not automatically grant the caller permission to mutate resources.
- **Putting side effects in consequences without agenda control:** rules can re-fire when facts change or sessions recover.
- **Assuming exactly-once from a single function call:** timeouts and retries in distributed systems can replay identical commands.
- **Failing to store evidence and rule versions:** makes it hard to explain past decisions after data or rules evolve.
- **Lumping inference tests and integration tests together:** isolates neither logic bugs nor service-call failures cleanly.

## 14. Process for designing a system using logic and actions

1. **Define input facts.** Specify data sources, keys, scope, timestamps, and validity rules.
2. **Write pure relations and rules.** Express truth conditions cleanly; avoid I/O and state updates during inference.
3. **Define query semantics.** Clarify whether one or all solutions are needed, whether ordering or priority applies, and which complete dataset backs negation.
4. **Persist or explain conclusions.** Record target entity, outcome, rule version, and supporting evidence when decisions require auditing.
5. **Create explicit commands.** Give every action a type, target, payload, and stable ID for deduplication.
6. **Verify authorization and current state.** Confirm the conclusion remains valid and the caller is permitted to act.
7. **Execute via an orchestrator.** Apply transactions, outbox, retries, and idempotency as required.
8. **Record outcomes.** Persist succeeded, failed, or unknown status; support reconciliation and recovery.
9. **Test both layers independently.** Test conclusion sets separately from actions under failures, retries, and concurrency.

## 15. Takeaways

Relational inference determines what is true given facts and rules. Side-effecting actions change state or interact with the external world. Inference can be recomputed, optimized, cached, or parallelized; actions require strict control over multiplicity, ordering, permissions, transactions, and recovery.

Keep relational rules pure and feed inferred conclusions into an action-orchestration layer. Whenever a conclusion leads to data mutations, event emissions, or service calls, issue an identified request, check authorization and current state, and execute using mechanisms supporting idempotency and safe retries.

**Rules state what can be concluded; the orchestrator decides which actions are permitted and how to execute them.**
