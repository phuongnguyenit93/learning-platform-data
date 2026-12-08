# Phased Aspect Rollout, Monitoring, and Rollback Readiness in AOP

## 1. Why Does AOP Require a Dedicated Rollout Plan?

Aspect-Oriented Programming (AOP) injects cross-cutting behavior across many application points: logging, timing, access control, auditing, rate limiting, retries, or error handling. A tiny change in a **pointcut** can affect hundreds of methods, including rarely tested branches. With `around` advice, changes can also decide whether to call `proceed()`, how many times to call it, or whether to throw exceptions, so risks go beyond latency to directly impacting business outcomes.

Consequently, a safe AOP rollout must solve three questions simultaneously:

1. **Where, for whom, and at what level should it be enabled?** Choose canary units, pointcut scope, host/version cohorts, and advice execution mode.
2. **What should be monitored to decide whether to advance or halt?** Measure both advice behavior and business outcomes, compare against baselines, track correlation IDs, and watch for unintended side effects.
3. **If rollback is needed, how is it turned off and how long does it take?** Disabling an advice branch at runtime differs from removing proxies, reverting woven bytecode, or handling classes already loaded by the JVM.

**Principle:** expand scope only with evidence from the previous stage and a verified rollback path; never treat "the app still boots" or "no exceptions in logs" as sufficient proof that AOP is safe.

## 2. Understanding What Can Actually Be Toggled On or Off

In AOP, an **aspect** holds cross-cutting concerns; a **pointcut** describes the join point set; **advice** executes at matching join points. However, "enabling an aspect" can mean very different things:

| Control level | What can be changed | What is not guaranteed to change |
| --- | --- | --- |
| Feature flag directly inside advice | Skip or apply **advice-controlled logic** on subsequent calls | Does not remove woven bytecode; does not eliminate advice-entry overhead; does not guarantee disabling other behaviors |
| Dynamic predicate/pointcut (if engine supports it) | Toggle matching by context, target, or arguments | Matcher/interceptor cost may remain; not all join points are dynamically toggleable |
| Interceptor/proxy chain configuration | Swap interceptors for new calls per config lifecycle | Already-distributed proxy/target references or in-flight tasks may retain old state |
| Compile-time weaving (CTW) | Release an artifact with woven classes vs. plain artifact | A runtime flag does not strip already-woven code |
| Post-compile/binary weaving (PCW) | Redeploy pre- or post-weaving artifacts | Old instances keep running old bytecode until replaced |
| Load-time weaving (LTW) | Update agent, weave config, and start new processes | **Already-defined** classes do not automatically "unweave" when agent config is disabled; depends on class-reloading tech |
| Proxy/interception AOP | Adjust proxy call paths or interceptor modes | Calls bypassing proxies remain unintercepted; reference updates do not auto-propagate to every caller |

Therefore, maintain **two separate maps**: (a) methods affected by the pointcut; (b) hosts, processes, classloaders, and artifacts actually carrying that AOP mechanism. A flag disabling advice logic only acts where that flag is checked; it is not a universal undo button across all AOP technologies.

## 3. Classifying Risk Levels Before Rollout

Never roll out all advice types with the same strategy.

| Advice category | Typical impact | Deployment conditions to watch |
| --- | --- | --- |
| Observability-only tracing and metrics | CPU, memory allocation, cardinality, exporter I/O | Sampling rates, overhead budget, whether dropped telemetry is acceptable |
| Audit / sensitive logging | I/O, personal data, latency, duplicate records | Data scrubbing, retry/idempotency, mandatory audit requirements |
| Cache / circuit breaker / rate limiter | Alters return paths, timeouts, request rejections | Behavior on dependency failure, scope bounds, fallback |
| Authorization / security | Permits or blocks business actions | **Fail-open vs. fail-closed** policy must be approved by security requirements |
| Retry / transaction advice | Calls `proceed()` multiple times, alters side-effect counts or transaction boundaries | Idempotency keys, data recovery, and partial-completion handling |

For pure observability, you can deploy **shadow/observe-only** mode: still evaluate predicates and record lightweight measurements without altering business outcomes. For access control, shadow mode only compares new vs. old policies; **never use shadow mode as a substitute for mandatory access enforcement**. Never turn off fail-closed security logic solely to reduce error alerts.

Write down explicit **invariants** before rollout—for example: a successful transaction creates at most one payment record; advice never swallows business exceptions; audits never store credentials; toggling flags never breaks the ordering of mandatory advice.

## 4. Recommended Rollout Stages

A practical progression can use these states (state names illustrate design, not a standard AOP API):

```text
DESIGNED
   |
   v
OFF / instrument-ready
   |
   v
SHADOW (read, observe, do not alter business decisions)
   |
   v
CANARY (small cohort, explicit stop criteria)
   |
   v
EXPAND (stepwise expansion driven by metrics)
   |
   v
FULL (all targets within approved scope)
   |
   +------> HOLD (pause expansion, investigate)
   |
   +------> ROLLBACK (return to known-safe state)
```

### 4.1. OFF — Establishing Monitoring Baselines and Scope

Before enabling new logic:

- Scope the **pointcut** to exact classes/packages/methods. Verify overloads, implementations, annotations, interfaces, join point kinds (`call`, `execution`, etc.), and self-calls if supported by the weaver.
- Confirm affected join point counts from weave reports, matched-method lists, or instrumentation dry runs. Never let a wildcard accidentally match logging helpers, serializers, or the advice itself.
- Capture baseline metrics: p50/p95/p99 latency, error/timeout rates, request throughput, CPU, heap/GC, queue depth, business call counts, and unintended side-effect rates.
- Verify independent **rollback paths** for artifacts, configs, agents, and data. Record current artifact versions/hashes and reverse deployment commands.
- Prepare operational permissions, dashboards, alerts, go/no-go decision owners, and observation windows.

With CTW/PCW, even when a flag is OFF, woven bytecode differs from the prior build. Measure separate baselines comparing the **original artifact** vs. the **woven artifact in OFF mode**, since weaving overhead or bugs can exist even when the main advice branch is inactive.

### 4.2. SHADOW — Observe Without Altering Outcomes

In shadow mode, advice can evaluate conditions or compute intended decisions without blocking calls, retrying, mutating parameters/return values, creating business side effects, or replacing exceptions. For example, a policy guard can count "would deny" events while letting existing logic decide.

Verify during shadow:

- Match counts by join point kind and signature, compared against business invocation counts.
- Decision divergence between the new policy and live behavior; log **aggregate stats**, avoiding sensitive data.
- Overhead from matching, argument capture, instrumentation, logging, and exporters.
- Any recursion, repeated advice firing, ordering shifts, or broken context propagation.
- Whether exception paths preserve stack traces, types, and cleanup ordering.

Shadow mode **can still cause harm** if advice sends network requests, allocates large objects, calls side-effecting `toString()` on arguments, or overwhelms logging pipelines. "Does not alter business results" does not mean "zero risk."

### 4.3. CANARY — Activating for a Defined Cohort

Select a stable partition, such as specific hosts/instances, test tenants, or consistently mapped requests. If AOP is woven into artifacts, deploy the **canary artifact** to a subset of instances; if advice supports runtime feature flags, enable logic for the approved cohort.

Notes:

- Multi-request or multi-service workflows should use **consistent cohort assignment**; re-rolling randomness at each join point leaves workflows half-enabled, half-disabled.
- Base percentages on an **appropriate business unit** (e.g., tenant or session), not solely raw request counts.
- If the canary cohort differs from the control group in load, features, or network zone, do not attribute differences to the aspect without controlling for those variables.
- Start at an acceptable risk slice and expand per approved plan. Numbers like 1% → 5% → 25% → 100% are **examples**, not universally safe defaults.

### 4.4. EXPAND — Stepping Up After Passing Criteria

At each step, wait for sufficient traffic and observation duration for statistically meaningful data—not necessarily a fixed wall-clock timer. Compare against baselines and control groups over identical time windows, covering peak loads, dependency faults, and key exception paths.

Define "go/no-go" thresholds **before** rollout: budgets for latency, errors, side effects, resources, queue depth, advice/`proceed` counts, and security alerts. When data is missing or sample sizes are insufficient, **HOLD** rather than treating "no errors yet" as proof of success.

### 4.5. FULL — Complete Yet Still Stoppable

Upon full rollout, record pointcut scope, advice version, artifact hash, classloader/agent config, flag state, and transition timestamps. Keep post-rollout monitoring active to catch low-traffic, periodic, or batch workloads absent during canary.

## 5. Designing Feature Flags Properly for AOP

An advice can capture an **immutable configuration snapshot per invocation**:

```text
join point entered
  -> capture rollout version/mode once
  -> determine target cohort
  -> OFF? proceed normally
  -> SHADOW? observe then proceed
  -> ON? apply advice per contract then proceed/return/throw
```

Key rules:

1. **Per-invocation consistency:** if mode changes mid-`around`, use the snapshot read at entry so cleanup and result handling do not mix old and new logic.
2. **Per-workflow consistency:** a multi-step operation may need the cohort decided up front and propagated to downstream calls instead of re-randomizing.
3. **Config failure policy:** if the flag service is unreachable, fallback must reflect business/security requirements. Observability metrics may accept OFF; mandatory authorization must retain protective enforcement rather than bypassing automatically.
4. **Never call config services on every join point:** use versioned caches/snapshots and update paths that cannot trigger recursive advice.
5. **Minimize side effects in SHADOW:** never duplicate DB writes, transactions, emails, payment requests, or `proceed()` calls; compute comparisons via pure functions or safe state copies.
6. **Separate rollout flags from kill switches:** rollout flags adjust cohorts; kill switches rapidly disable non-mandatory behavior on threshold breaches, with explicit ownership and access controls.

Remote flag toggles only matter if **every relevant process actually receives the update**. Measure config propagation latency, per-instance effective state, behavior when disconnected instances keep stale configs, and how in-flight invocations behave when a flag flips OFF.

## 6. Standalone Java 17 Example: OFF → SHADOW → ON → ROLLBACK

This example uses a **JDK dynamic proxy** to illustrate an interceptor acting as runtime-mode-controlled advice. It models delegation-proxy AOP, **not bytecode weaving**, and needs no libraries outside the JDK. All state stays inside one process so output is deterministic.

Create **`AopRolloutDemo.java`**:

```java
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Method;
import java.lang.reflect.Proxy;
import java.util.concurrent.atomic.AtomicReference;

public final class AopRolloutDemo {
    enum Mode { OFF, SHADOW, ON }

    interface PaymentService {
        void pay(String reference);
        void health();
    }

    static final class PaymentServiceImpl implements PaymentService {
        @Override
        public void pay(String reference) {
            System.out.println("target pay " + reference);
        }

        @Override
        public void health() {
            System.out.println("target health");
        }
    }

    private static final AtomicReference<Mode> MODE =
            new AtomicReference<>(Mode.OFF);

    private static Object invokeTarget(
            PaymentService target, Method method, Object[] args) throws Throwable {
        try {
            return method.invoke(target, args);
        } catch (InvocationTargetException failure) {
            throw failure.getCause();
        }
    }

    public static void main(String[] args) {
        PaymentService target = new PaymentServiceImpl();
        PaymentService proxy = (PaymentService) Proxy.newProxyInstance(
            PaymentService.class.getClassLoader(),
            new Class<?>[] { PaymentService.class },
            (ignoredProxy, method, methodArgs) -> {
                // Illustrative pointcut: only pay calls through the proxy.
                if (!method.getName().equals("pay")) {
                    return invokeTarget(target, method, methodArgs);
                }

                // Single snapshot per invocation.
                Mode snapshot = MODE.get();
                if (snapshot != Mode.OFF) {
                    System.out.println(
                        "observe mode=" + snapshot + " ref=" + methodArgs[0]);
                }
                if (snapshot == Mode.ON) {
                    System.out.println("advice active ref=" + methodArgs[0]);
                }
                return invokeTarget(target, method, methodArgs);
            }
        );

        System.out.println("phase OFF");
        proxy.pay("P1");

        MODE.set(Mode.SHADOW);
        System.out.println("phase SHADOW");
        proxy.pay("P2");

        MODE.set(Mode.ON);
        System.out.println("phase ON");
        proxy.pay("P3");

        MODE.set(Mode.OFF); // Illustrative kill switch.
        System.out.println("phase ROLLBACK");
        proxy.pay("P4");
        proxy.health();
    }
}
```

Compile and run:

```bash
javac AopRolloutDemo.java
java AopRolloutDemo
```

**Exact standard output:**

```text
phase OFF
target pay P1
phase SHADOW
observe mode=SHADOW ref=P2
target pay P2
phase ON
observe mode=ON ref=P3
advice active ref=P3
target pay P3
phase ROLLBACK
target pay P4
target health
```

Interpretation:

- In **OFF**, calling `pay` still passes through the proxy/interceptor without printing observation/advice lines; the target always runs once.
- In **SHADOW**, an observation marker prints and the target runs normally without altering business behavior.
- In **ON**, the illustrative advice runs before invoking the target once.
- After reverting to **OFF**, subsequent calls skip advice logic while the proxy remains in place.
- `health()` does not match the illustrative pointcut and delegates straight to the target.

This is a **controlled demonstration**, not a distributed config system or production security code. In production, never log sensitive IDs; use low-cardinality labels on histograms/counters and protected correlation IDs. `AtomicReference` here manages a snapshot for **a single JVM**—it does not sync flags across instances, strip weaving, or intercept callers holding raw target references.

A production `around` implementation must also preserve exceptions, return values, and `proceed()` counts per contract, placing timing/cleanup in `finally` where needed. Toggling a flag must never disable mandatory protective advice.

## 7. Monitoring: Track Both Advice and Business Outcomes

Counting advice logs alone is insufficient. Measure across at least four layers:

| Layer | Metrics/events | Question answered |
| --- | --- | --- |
| **Rollout/config** | `aspect_version`, `rollout_mode`, config revision, instance counts per cohort | How many processes actually received the new config? |
| **AOP engine** | Matched join points, advice enter/exit, exceptions, `proceed()` counts, depth | Is advice hitting the right places, counts, and order? |
| **Performance** | p50/p95/p99 latency, CPU, allocations, GC, queues, I/O, exporter backlog | Are weaving and advice slowing or overloading the system? |
| **Business and safety** | Error rates, timeouts, valid denials, transaction outcomes, duplicate side effects | Did decisions or correctness shift? |

Break down metrics by **artifact version**, **cohort**, **deployment region**, **aspect/pointcut ID**, **join point group**, and **mode**, while avoiding high-cardinality labels like user IDs, emails, payment IDs, or stack traces in metrics. Keep detailed records inside access-controlled, retention-bounded traces/logs.

**Never assume advice count equals request count.** One request can hit multiple join points or retries; an `around` advice can invoke `proceed()` multiple times; async callbacks can belong to separate invocations. Define explicit ratios:

- `advice_invocations / eligible_join_point_invocations` to estimate coverage.
- `business_errors / business_attempts` to track business failure rates.
- `duplicated_side_effects / confirmed_business_operations` where confirmation data exists.
- Relative overhead of canary vs. control under comparable workloads.
- `config_applied_instances / expected_instances` to track flag propagation.

These metrics are **meaningful formulas**, not rigid universal denominators. When filtering canary cohorts, use identical time windows, units, and exclusion filters across both groups.

### 7.1. Sample Trace

```text
seq=01 req=R8 inv=I1 app=v17 cohort=canary mode=SHADOW advice=AuditCheck phase=enter
seq=02 req=R8 inv=I1 app=v17 cohort=canary mode=SHADOW advice=AuditCheck phase=decision decision=would-allow
seq=03 req=R8 inv=I1 app=v17 cohort=canary mode=SHADOW advice=AuditCheck phase=exit outcome=success
```

This is an **illustrative log format**, not output from the Java demo. It lets you correlate one `invocationId` across phases and inspect the active mode at entry. In production logs, omit sensitive user data from `decision` or `args`; aggregate by decision category and store trace references under proper access controls.

### 7.2. Alerts and Stop Criteria

Predefine **alert thresholds and rollback triggers** from error budgets and concrete baselines—for example:

- Error/timeout rates, p99 latency, or CPU exceeding approved budgets over a sufficient sample window.
- Detected duplicate side effects, access-control mismatches, invariant violations, wrong `proceed()` counts, or recursion loops.
- Missing mandatory audit events or sensitive data appearing in logs.
- Inconsistent weaving signals: some instances missing aspects, mismatched artifact checksums, disabled agents, or config lag exceeding limits.
- Insufficient canary validation data due to dropped telemetry.

For security or data-integrity violations, **immediate stop rules** may be stricter than statistical performance thresholds. Define kill-switch authority and incident ownership beforehand; never leave operators guessing during an outage.

## 8. Monitoring and Control in Multithreaded Systems

In concurrent/async Java code, advice invoked on another thread may belong to the same business operation yet execute after a mode transition. Therefore:

- Propagate `requestId`, `rollout cohort`, and config snapshots across async boundaries when contracts require one consistent mode per workflow.
- Never assume `ThreadLocal` copies automatically to executor threads. If using `ThreadLocal` for reentrancy guards, clean up in `finally`.
- Ensure telemetry still flushes if advice throws an exception or tasks cancel early.
- Distinguish **flag update time**, **new invocation start time**, and **in-flight invocation completion time**.
- Measure workflows still running on the old mode before taking actions that assume the whole fleet has switched.

Even when a runtime flag syncs instantly across JVMs, invocations that read an ON snapshot before the toggle can finish advice logic after an operator hits OFF. A kill switch **prevents new activations**, but does not automatically undo already-executed side effects.

## 9. Rollback Strategies by AOP Mechanism

### 9.1. Runtime Flags or Proxy/Interceptor

When interception remains active and advice checks flags:

1. Switch mode to a predefined safe state—typically OFF for non-essential instrumentation, or the approved prior protective policy for security advice.
2. Confirm how many instances applied the new config revision; require confirmation from config/telemetry systems.
3. Monitor ON-branch invocation counts dropping and allow in-flight workflows to complete where business contracts require.
4. If failures persist due to proxy or weaving overhead, roll back the artifact instead of repeatedly toggling flags.

**Limitation:** OFF inside advice does not remove interceptors, woven hooks, or advice-entry cost; if faults lie in class verification, initialization, classloaders, or woven bytecode, runtime flags cannot fix them.

### 9.2. Compile-Time and Post-Compile Weaving

Rollback normally means **redeploying the previously verified artifact**:

```text
known-good artifact A  -- rollout -->  woven artifact B
                                      |
                             incident detected
                                      |
                                      v
                         deploy verified artifact A
                         + restore matching config
                         + verify business invariants
```

Pin JAR/class artifacts by hash and dependency lock, not source tags alone. Especially avoid rebuilding the "old version" with a different unverified toolchain: bytecode, dependencies, or weaving results may differ. During distributed rollbacks, B instances may still process tasks while A redeploys; data contracts and protocols must stay compatible during the transition window.

If a deployment includes database migrations or external side effects, rolling back code **does not auto-revert** schema changes, transaction states, or emitted messages. Design forward/backward-compatible migrations and compensation procedures where permitted; never equate bytecode rollback with data rollback.

### 9.3. Load-Time Weaving

With LTW via Java agents, rollback may require:

- Updating startup flags to revert to a known-good agent/aspect/config bundle, or launching without the agent if architecture allows.
- Starting fresh processes from verified artifacts and configurations.
- Draining traffic off old processes and replacing them; **already-loaded classes do not automatically unweave just because agent config changed**.
- Verifying agent, classloaders, `META-INF/aop.xml`, include/exclude patterns, and class versions apply cleanly at load time.

Some platforms support retransformation/redefinition with strict constraints; **never assume** arbitrary running classes can be unwoven live. Plan LTW rollbacks around replacing processes/classes from a clean state unless your exact tool guarantees tested live unweaving.

### 9.4. Rolling Back by Machine Group or Partition

Use rolling/canary rollback when risk is isolated; revert the entire fleet to the known-good version upon severe bugs affecting data integrity or security. Isolate failing instances while preserving capacity on healthy nodes, and ensure a "disabled" canary no longer pulls work from undrained schedulers or queues.

## 10. Incident Runbook for AOP Issues

A minimal runbook needs concrete operational steps and decision gates.

| Step | Action | Evidence to capture |
| --- | --- | --- |
| 1. Identify | Confirm symptom, rollout stage, version, cohort, and blast radius | Dashboard snapshot, sample errors, timestamps |
| 2. Isolate | Compare against control/previous version; check pointcuts and affected methods | Redacted traces, match summary |
| 3. Decide | HOLD, disable runtime advice, shrink cohort, or roll back artifact/agent | Predefined stop criteria, decision owner |
| 4. Execute | Trigger kill switch or redeploy known-good; keep config/ops paths available | Change ID, checksums, config revision |
| 5. Verify | Check updated instance counts, telemetry, and business invariants | Actual rollout percentage, smoke test results |
| 6. Recover | Remediate failed transactions/duplicate side effects if any; extend monitoring | Incident list, reconciliation, compensation tasks |
| 7. Postmortem | Update pointcut tests, thresholds, detection, and playbook | Regression tests, revised rollout plan |

Runbooks must answer **"Who is authorized to roll back?"**, **"Where is it disabled?"**, **"How do we verify it disabled everywhere?"**, and **"How are in-flight tasks handled?"** Writing "turn off the flag on error" is inadequate when classes are already woven, some instances missed config updates, or security guards cannot fail open.

## 11. Mandatory Pre-Release Testing

### 11.1. Testing Exact Pointcut Scope

- **Positive:** target methods receive exact expected advice, count, and join point kind.
- **Negative:** out-of-scope methods incur zero advice side effects.
- **Boundary:** overloads, generic bridge methods, interfaces/implementations, self-invocation, method modifiers, and classloaders where applicable.
- **Recursion:** helpers called by advice never trigger infinite advice loops; repeated `proceed()` cases have explicit contracts and idempotency.
- **Ordering:** precedence across multiple `around` and `before`/`after` advice, including exception paths.

### 11.2. Testing Functional Modes

Test a representative invocation in `OFF`, `SHADOW`, `ON`, and post-rollback, checking:

- Target invocation counts, return values, and exception types.
- Actual side effects in each mode.
- That shadow mode preserves identical business decisions.
- Flag-flip timing and behavior of already-started invocations.
- Accurate version, mode, cohort, and advice IDs in logs/metrics.

Never test "OFF has no advice" solely by checking **for absent logs**; verify both that the business path succeeds cleanly and that advice side effects do not execute.

### 11.3. Operational Testing

- Run a small canary deploy followed by rollback in a production-like environment.
- Temporarily sever the flag service to test defined fallback behavior.
- Generate concurrent/async load to test context propagation, overhead, queues, latency, CPU, and GC.
- For CTW/PCW: verify JAR/bytecode artifact versions; test the exact artifact scheduled for release.
- For LTW: test the exact launch command/agent/classloaders used in deployment; restart processes to verify weave points initialize properly.
- For transaction/security advice: simulate mid-chain exceptions, dependency timeouts, and partial completion; verify audits/access checks are never dropped and side effects never duplicate.

## 12. Common Pitfalls

1. **Enabling on 100% of instances straight after unit tests.** Unit tests rarely reflect production join point counts, contention, or exporter load.
2. **Assuming OFF flags remove weaving.** They only skip conditional advice bodies; bytecode and interception boundaries may remain.
3. **Evaluating a 5% rollout independently per invocation.** Multi-step workflows can run under mixed modes, causing inconsistent state.
4. **Watching only aspect metrics.** Advice logs may look normal while duplicating transactions, altering exceptions, or adding business latency.
5. **Using user IDs as metric labels.** Explodes cardinality and risks data leaks; group by cohort and type, keeping fine-grained IDs in protected traces.
6. **Running `proceed()` twice in shadow mode to compare.** Can double data mutations; shadow checks must compute without business side effects.
7. **Rolling back code while forgetting data.** Committed side effects, sent messages, and migrations do not auto-revert.
8. **Ignoring already-loaded classes in LTW.** Editing config files does not unweave loaded classes.
9. **Failing open on authorization to cut error counts.** Must obey defined security policies; rollbacks must never bypass mandatory controls.
10. **Omitting version/mode from telemetry.** Makes it impossible to distinguish cohorts, instances, or old vs. new advice in traces.
11. **Treating a few error-free minutes as proof of success.** Require adequate sample sizes covering meaningful business branches.
12. **Assuming all proxies behave identically.** Delegation proxies, subclass interception, and bytecode weaving have different constraints and rollback steps.

## 13. Rollout and Rollback Checklist

### Before Rollout

- [ ] Defined pointcut, join point kinds, advice types, and expected target classes/methods.
- [ ] Classified advice as observability, control-flow altering, side-effecting, or mandatory protection.
- [ ] Locked artifact versions, weaving config, agents, and policies; know exact production outputs.
- [ ] Established baselines, proper control groups, cohort/version dashboards, and agreed stop criteria.
- [ ] Tested OFF → SHADOW → ON → OFF plus positive/negative, exception, and concurrency smoke tests where relevant.
- [ ] Rehearsed real rollback for your exact mechanism: flags, proxy config, CTW/PCW artifacts, or LTW restarts.
- [ ] Verified logs/metrics never leak sensitive data or cause recursion.

### During Rollout

- [ ] Ramp percentages in stages with pinned cohorts for workflows needing consistency.
- [ ] Compare latency/errors/side effects, match counts, `proceed()` counts, and config propagation at every step.
- [ ] HOLD when telemetry/samples are insufficient or thresholds breach; never advance outside criteria.
- [ ] Maintain on-call operator/owner coverage with rollback commands and known-good artifacts ready.

### After Rollback or Completion

- [ ] Verify per-instance status, JVM/classloaders, and config revisions; do not rely solely on "flag flipped."
- [ ] Confirm metrics return to stable baselines and business invariants hold.
- [ ] Reconcile impacted data/tasks; run compensation if required by business rules.
- [ ] Archive evidence: redacted traces, logs, artifact hashes, executed steps, and timestamps.
- [ ] Add regression tests and refine pointcut scope/rollout limits before the next attempt.

**Remember:** phased AOP rollout means controlling **advice blast radius** and **the distribution of live versions**. Monitoring must prove business correctness, while rollbacks must match how aspects are wired into execution. An OFF switch is effective only within the boundaries permitted by your AOP mechanism and safety contracts.
