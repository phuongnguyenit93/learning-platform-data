# Tiered Phasers for Large Participant Counts — Java Concurrent

## 1. Context: one barrier for too many participants

An iterative parallel problem advancing round by round (phase) often requires: **every worker in the current round must finish before any worker starts the next round**. Examples include physics simulations, processing multiple partitions, batch aggregation, or a step-synchronized pipeline.

`java.util.concurrent.Phaser` is a **reusable synchronization barrier** that can add and remove participants (*parties*) at runtime. This API has existed since **Java 7** and remains supported on current JDKs. When hundreds or thousands of participants update the same Phaser, contention on its counters can become significant. The Javadoc allows organizing **tiered phasers**: multiple child Phasers group smaller sets of parties and coordinate through a parent/root.

~~~text
FLAT
 Root Phaser (1 coordinator + 12 worker parties)
   / / / / / / / / / / / /
  12 workers all synchronize at root

TIERED
           Root Phaser
      (1 coordinator + 4 children)
         /      |      \      \
      Group 0 Group 1 Group 2 Group 3
       / | \    / | \   / | \   / | \
     3 workers per group = 12 logical workers

Root only sees each active child as a single party.
~~~

Tiering **can reduce contention** and improve throughput when many parties synchronize very frequently, while also increasing per-operation cost and lifecycle complexity. It is **not automatically faster** than every flat Phaser, nor does it create extra CPU threads.

**Goal:** accurately understand parent–child registration, arrival propagation, global phase advance, root callbacks, groups changing members, timeouts, termination, party limits, and how to design, test, and benchmark reliably.

**Version:** The complete Java examples below use currently supported APIs compatible with **JDK 17+**, compiled with `javac -encoding UTF-8 --release 17`, and run on JDK 17. References match Oracle Java SE 17/25. The test suite has 13 standalone classes, each a separate program.

## 2. What does a party in Phaser mean?

`Phaser` manages **logical participation counts** without storing thread identities. One party does not necessarily equate to one platform thread:

- `getRegisteredParties()` returns the number of parties **registered on the specific Phaser queried**.
- `getArrivedParties()` is the count arrived in the current phase.
- `getUnarrivedParties()` is the count not yet arrived in the current phase.
- These values are **snapshots** that can change while being read; do not use them to replace synchronization calls.
- A party must report arrival **exactly once per phase** while still registered.
- Phasers do not record party identities; duplicate `arrive` calls are a misuse that may not be caught immediately.
- `getPhase()` initially starts at `0`, increments when all parties reach the barrier, and can be negative after termination.

### 2.1. Core APIs

| Method / constructor | Meaning |
| --- | --- |
| `new Phaser()` | Root with no registered parties |
| `new Phaser(1)` | Root with a coordinator party |
| `new Phaser(parent)` | Child with 0 initial parties |
| `new Phaser(parent, n)` | Child with `n` parties; if `n` > 0, parent automatically receives one registration |
| `register()`, `bulkRegister(n)` | Registers additional parties |
| `arrive()` | Records arrival **without waiting** |
| `arriveAndAwaitAdvance()` | Records arrival and waits for phase advance |
| `arriveAndDeregister()` | Records arrival and removes party from subsequent phases |
| `awaitAdvance(phase)` | Waits for phase change **without** reporting arrival |
| `awaitAdvanceInterruptibly(phase, timeout, unit)` | Waits with timeout and interruption |
| `getParent()`, `getRoot()` | Gets immediate parent and tree root |
| `onAdvance(phase, parties)` | Callback on **root** when the tree advances phases; can decide termination |
| `forceTermination()` | Terminates the entire tree to release waiting parties |

`arrive()` and `arriveAndDeregister()` do not wait for other parties. Conversely, `arriveAndAwaitAdvance()` can block the thread until the entire tree has sufficient arrivals and **has no timeout parameter**.

### 2.2. Automatic registration rules in a tree

This is the most important mechanism:

1. A child `new Phaser(parent,0)` does **not yet** occupy a party on the parent.
2. When a child transitions from 0 to a positive party count via constructor/`register()`/`bulkRegister(n>0)`, **the parent increments by exactly one**.
3. When a child already has multiple parties and at least one remains, the parent still counts that child as **one party**.
4. When a child uses `arriveAndDeregister()` to drop parties to 0, **the parent automatically deregisters one party**.
5. In a multi-level tree, an intermediate Phaser reaching 0 parties also auto-deregisters up to its ancestor.
6. The parent does not need to — and should not — manually `register()` a child that already auto-registered via its constructor.

~~~text
Root(1) — child A(3), child B(2)

Root registered = 1 coordinator + 1(A) + 1(B) = 3
A registered    = 3
B registered    = 2

A drops 3 -> 2 -> 1: root stays 3
A drops 1 -> 0: root drops to 2
B drops 2 -> 1: root stays 2
B drops 1 -> 0: root drops to 1
Root coordinator leaves: root has 0 parties
~~~

### 2.3. Why does the phase on root coordinate the whole tree?

Workers call arrival on their **child**, not directly on root. When enough parties in a child arrive for the phase, the child **contributes one arrival to the parent**. Parent advances only when all its own parties arrive: active children and coordinator (if any). Advancing the shared phase releases workers waiting on children. A child has no authority to advance the global phase on its own while root still lacks arrivals.

**Common pitfall:** If you registered a coordinator party on root, the coordinator must arrive every phase or deregister per an appropriate protocol. Forgetting coordinator arrival leaves every worker waiting even when each child has enough arrivals.

## 3. Notes on concurrency, ownership, and lifecycle

- **Registration does not create threads.** `bulkRegister(500)` only changes counters; the application must supply enough tasks/work units responsible for arrivals.
- **No automatic party identification.** You must bind party ownership clearly to workers/jobs; avoid double-arriving or forgetting to arrive.
- **Do not routinely call arrival directly on the parent instead of the child**; parent-child forwarding happens automatically.
- **An empty child disappears from the parent's count**, so the parent does not wait for a group that completely departed in the next phase.
- **Root terminates by default when dropping to 0 parties**. If you need groups to empty out and become active again, keep a coordinator at root or explicitly override root policy.
- **Never run long blocking tasks inside `onAdvance`**, and never call arrival/register/waiting on the same Phaser from the callback (the Javadoc states effects are not guaranteed).
- **Phaser does not auto-cancel external work.** `forceTermination()` does not shut down an `ExecutorService` or close resources.
- **A fixed-size thread pool** with fewer threads than total waiting workers can cause starvation; blocked workers occupy all threads while unstarted tasks also need to reach the barrier.

## 4. Standalone runnable example suite

Each example is a complete Java class. If copying into a study directory, save under the exact filename in the heading and run with the accompanying two commands. Single-threaded tests are used **to verify structural counters**, not to masquerade as concurrent benchmarks. Multi-threaded tests include timeouts and termination recovery to prevent hanging on errors.
## 5. Example 1 — Parent counts active children, not every worker

Root has a coordinator and two children with 3 and 2 parties respectively. As each child empties, root automatically decrements by one party. This is the most basic test against registering the parent twice by mistake.

Create file `ParentChildCountsDemo.java`:

~~~java
import java.util.concurrent.*;
public class ParentChildCountsDemo {
 public static void main(String[] args) {
  Phaser root=new Phaser(1);
  Phaser east=new Phaser(root,3),west=new Phaser(root,2);
  System.out.println("rootParties="+root.getRegisteredParties());
  System.out.println("eastParties="+east.getRegisteredParties());
  System.out.println("westParties="+west.getRegisteredParties());
  System.out.println("eastParentIsRoot="+(east.getParent()==root));
  System.out.println("westRootIsRoot="+(west.getRoot()==root));
  System.out.println("initialPhase="+root.getPhase());
  for(int i=0;i<3;i++)east.arriveAndDeregister();
  System.out.println("rootAfterEast="+root.getRegisteredParties());
  for(int i=0;i<2;i++)west.arriveAndDeregister();
  System.out.println("rootAfterWest="+root.getRegisteredParties());
  root.arriveAndDeregister();
  System.out.println("rootTerminated="+root.isTerminated());
 }
}
~~~

Compile and run:

~~~bash
javac -encoding UTF-8 --release 17 ParentChildCountsDemo.java
java ParentChildCountsDemo
~~~

Verified stdout:

~~~text
rootParties=3
eastParties=3
westParties=2
eastParentIsRoot=true
westRootIsRoot=true
initialPhase=0
rootAfterEast=2
rootAfterWest=1
rootTerminated=true
~~~

**Explanation:** Calling `east.arriveAndDeregister()` three times stands in for three logical parties without spawning three threads. Root starts at 3; after child A empties, 2 remain; child B empties, 1 remains; finally the coordinator deregisters, terminating root under default policy.

## 6. Example 2 — Empty child, bulkRegister then auto-deregister from parent

Verifies the exact 0→n and n→0 transitions, as well as the child's ability to re-register while root is not yet terminated.

Create file `LazyChildRegistrationDemo.java`:

~~~java
import java.util.concurrent.*;
public class LazyChildRegistrationDemo {
 public static void main(String[] args){
  Phaser root=new Phaser(1),child=new Phaser(root,0);
  System.out.println("rootInitially="+root.getRegisteredParties());
  System.out.println("childInitially="+child.getRegisteredParties());
  child.bulkRegister(2);
  System.out.println("rootAfterBulk="+root.getRegisteredParties());
  System.out.println("childAfterBulk="+child.getRegisteredParties());
  child.arriveAndDeregister();
  System.out.println("rootAfterFirstDeparture="+root.getRegisteredParties());
  child.arriveAndDeregister();
  System.out.println("rootAfterEmpty="+root.getRegisteredParties());
  child.register();
  System.out.println("rootAfterRevive="+root.getRegisteredParties());
  child.arriveAndDeregister();
  root.arriveAndDeregister();
  System.out.println("terminated="+root.isTerminated());
 }
}
~~~

Compile and run:

~~~bash
javac -encoding UTF-8 --release 17 LazyChildRegistrationDemo.java
java LazyChildRegistrationDemo
~~~

Verified stdout:

~~~text
rootInitially=1
childInitially=0
rootAfterBulk=2
childAfterBulk=2
rootAfterFirstDeparture=2
rootAfterEmpty=1
rootAfterRevive=2
terminated=true
~~~

**Explanation:** When the child gets 2 parties, root still only adds one. One party leaves while 1 stays in child, so root stays 2; when the final party leaves, root drops back to 1. A subsequent `child.register()` brings root back to 2 because root still has an active coordinator.

## 7. Example 3 — Three-level tree: root → region → team

This is a multi-level hierarchy example where two region Phasers each hold only one party representing a leaf. Also verifies `getRoot()` returns the outermost ancestor.

Create file `ThreeLevelTreeDemo.java`:

~~~java
import java.util.concurrent.*;
public class ThreeLevelTreeDemo {
 public static void main(String[] args) {
  Phaser root=new Phaser(1);
  Phaser regionA=new Phaser(root,0),regionB=new Phaser(root,0);
  Phaser teamA=new Phaser(regionA,4),teamB=new Phaser(regionB,4);
  System.out.println("rootParties="+root.getRegisteredParties());
  System.out.println("regionAParties="+regionA.getRegisteredParties());
  System.out.println("regionBParties="+regionB.getRegisteredParties());
  System.out.println("teamAParties="+teamA.getRegisteredParties());
  System.out.println("teamBParties="+teamB.getRegisteredParties());
  System.out.println("teamBRootIsRoot="+(teamB.getRoot()==root));
  for(int i=0;i<4;i++){teamA.arriveAndDeregister();teamB.arriveAndDeregister();}
  System.out.println("rootAfterLeavesGone="+root.getRegisteredParties());
  root.arriveAndDeregister();
  System.out.println("rootTerminated="+root.isTerminated());
 }
}
~~~

Compile and run:

~~~bash
javac -encoding UTF-8 --release 17 ThreeLevelTreeDemo.java
java ThreeLevelTreeDemo
~~~

Verified stdout:

~~~text
rootParties=3
regionAParties=1
regionBParties=1
teamAParties=4
teamBParties=4
teamBRootIsRoot=true
rootAfterLeavesGone=1
rootTerminated=true
~~~

**Explanation:** Root has 1 coordinator + two regions. Each region has only one party represented by its underlying team, not four. When the teams completely withdraw, registrations propagate removal up to root.

## 8. Example 4 — Six real workers, two groups, and three synchronization phases

This example uses real threads: `root(1)`, two `child(3)`, a fixed 6-thread executor, and three rounds. The coordinator uses `arrive()` and `awaitAdvanceInterruptibly(...,10,SECONDS)` for timeout support; `Future.get` verifies workers complete, and `finally` force-terminates/shuts down as needed.

Create file `TwoRoundsTieredDemo.java`:

~~~java
import java.util.*;
import java.util.concurrent.*;
import java.util.concurrent.atomic.*;
public class TwoRoundsTieredDemo{
 public static void main(String[] args)throws Exception{
  final int workers=6,rounds=3;
  Phaser root=new Phaser(1);
  Phaser[] groups={new Phaser(root,3),new Phaser(root,3)};
  AtomicIntegerArray completed=new AtomicIntegerArray(rounds);
  ExecutorService exec=Executors.newFixedThreadPool(workers);
  List<Future<?>> futures=new ArrayList<>();
  try{
   for(int id=0;id<workers;id++){
    final Phaser local=groups[id/3];
    futures.add(exec.submit(()->{
     try{
      for(int phase=0;phase<rounds;phase++){
       completed.incrementAndGet(phase);
       int next=local.arriveAndAwaitAdvance();
       if(next<0)throw new IllegalStateException("terminated early");
      }
     }finally{local.arriveAndDeregister();}
    }));
   }
   for(int i=0;i<rounds;i++){
    int previous=root.arrive();
    int next=root.awaitAdvanceInterruptibly(previous,10,TimeUnit.SECONDS);
    if(next<0)throw new IllegalStateException("terminated unexpectedly");
    System.out.println("phase="+next+" completed="+completed.get(i));
   }
   for(Future<?> f:futures)f.get(10,TimeUnit.SECONDS);
   System.out.println("parentPartiesAfter="+root.getRegisteredParties());
   root.arriveAndDeregister();
   System.out.println("terminated="+root.isTerminated());
  }finally{
   root.forceTermination();
   exec.shutdownNow();
   exec.awaitTermination(2,TimeUnit.SECONDS);
  }
 }
}
~~~

Compile and run:

~~~bash
javac -encoding UTF-8 --release 17 TwoRoundsTieredDemo.java
java TwoRoundsTieredDemo
~~~

Verified stdout:

~~~text
phase=1 completed=6
phase=2 completed=6
phase=3 completed=6
parentPartiesAfter=1
terminated=true
~~~

**Explanation:** Each worker increments the round counter before arriving. Root only advances once every child completes, so main observes all six completions per phase. `arriveAndAwaitAdvance()` has no timeout; therefore the coordinator splits arrival and `awaitAdvanceInterruptibly`. Workers call `arriveAndDeregister()` after all three rounds, returning root to a single coordinator party. Important: a fixed pool with too few threads can starve if all workers wait for tasks not yet running.

## 9. Example 5 — In a tree, onAdvance runs at root, not on children

Uses `AtomicInteger` to count callbacks: even though the child overrides `onAdvance`, in a tiered set only the root callback executes when the whole tree advances. Root terminates after the second round.

Create file `RootOnAdvanceDemo.java`:

~~~java
import java.util.concurrent.*;
import java.util.concurrent.atomic.*;
public class RootOnAdvanceDemo{
 public static void main(String[] args) {
  AtomicInteger rootCallbacks=new AtomicInteger(),childCallbacks=new AtomicInteger();
  Phaser root=new Phaser(1){
   @Override protected boolean onAdvance(int phase,int parties){
    rootCallbacks.incrementAndGet();return phase>=1||parties==0;
   }
  };
  Phaser child=new Phaser(root,1){
   @Override protected boolean onAdvance(int phase,int parties){
    childCallbacks.incrementAndGet();return false;
   }
  };
  for(int i=0;i<2;i++){root.arrive();child.arriveAndAwaitAdvance();}
  System.out.println("rootCallbacks="+rootCallbacks.get());
  System.out.println("childCallbacks="+childCallbacks.get());
  System.out.println("rootTerminated="+root.isTerminated());
  System.out.println("childTerminated="+child.isTerminated());
 }
}
~~~

Compile and run:

~~~bash
javac -encoding UTF-8 --release 17 RootOnAdvanceDemo.java
java RootOnAdvanceDemo
~~~

Verified stdout:

~~~text
rootCallbacks=2
childCallbacks=0
rootTerminated=true
childTerminated=true
~~~

**Explanation:** This is a single-threaded test of callback semantics, not a throughput measurement. The root callback returns true when `phase>=1` and the whole tree terminates; wait calls after termination return negative phases. Never call registration/arrival/waiting on the Phaser itself inside `onAdvance`: the Javadoc states the effects are undefined.

## 10. Example 6 — forceTermination propagates across the entire tree without clearing party counts

Distinguishes barrier termination from resource and logical-registration cleanup.

Create file `ForceTerminationDemo.java`:

~~~java
import java.util.concurrent.*;
public class ForceTerminationDemo{
 public static void main(String[] args){
  Phaser root=new Phaser(1),child=new Phaser(root,2);
  System.out.println("rootPartiesBefore="+root.getRegisteredParties());
  root.forceTermination();
  System.out.println("rootTerminated="+root.isTerminated());
  System.out.println("childTerminated="+child.isTerminated());
  System.out.println("registrationNegative="+(child.register()<0));
  System.out.println("awaitReturnsNegative="+(child.arriveAndAwaitAdvance()<0));
  System.out.println("rootPartiesAfter="+root.getRegisteredParties());
  System.out.println("childPartiesAfter="+child.getRegisteredParties());
 }
}
~~~

Compile and run:

~~~bash
javac -encoding UTF-8 --release 17 ForceTerminationDemo.java
java ForceTerminationDemo
~~~

Verified stdout:

~~~text
rootPartiesBefore=2
rootTerminated=true
childTerminated=true
registrationNegative=true
awaitReturnsNegative=true
rootPartiesAfter=2
childPartiesAfter=2
~~~

**Explanation:** Both root and child terminate, yet party counts remain 2 and 2. `forceTermination()` does not cancel threads, shut down `ExecutorService`, zero out counters, or roll back work. On a terminated Phaser, `register` does not revive the tree and returns a negative result.

## 11. Example 7 — Timeout does not automatically deregister a party

Simulates a child having arrived while the coordinator has not arrived: `awaitAdvanceInterruptibly` times out and then explicitly terminates the whole tree. Never call `arriveAndDeregister` a second time for the same party in the same phase to try to recover.

Create file `TimedWaitRecoveryDemo.java`:

~~~java
import java.util.concurrent.*;
public class TimedWaitRecoveryDemo{
 public static void main(String[] args)throws Exception{
  Phaser root=new Phaser(1),child=new Phaser(root,1);
  int arrived=child.arrive();
  boolean timedOut=false;
  try{child.awaitAdvanceInterruptibly(arrived,100,TimeUnit.MILLISECONDS);}
  catch(TimeoutException e){timedOut=true;}
  System.out.println("timedOut="+timedOut);
  System.out.println("rootRegisteredAfterTimeout="+root.getRegisteredParties());
  System.out.println("rootUnarrivedAfterTimeout="+root.getUnarrivedParties());
  root.forceTermination();
  System.out.println("rootTerminated="+root.isTerminated());
  System.out.println("childTerminated="+child.isTerminated());
 }
}
~~~

Compile and run:

~~~bash
javac -encoding UTF-8 --release 17 TimedWaitRecoveryDemo.java
java TimedWaitRecoveryDemo
~~~

Verified stdout:

~~~text
timedOut=true
rootRegisteredAfterTimeout=2
rootUnarrivedAfterTimeout=1
rootTerminated=true
childTerminated=true
~~~

**Explanation:** The timeout occurred because the root coordinator remained an unarrived party. Parent still has 2 registered parties, one arrived (child) and one unarrived (coordinator). Timeout does not reduce registrations; to recover, an explicit policy is needed, such as force-terminating and cleaning up tasks.

## 12. Example 8 — Same 12 logical workers: flat root 13 parties, tiered root 5 parties

Contrasts the registration count structure of a flat Phaser against 4 child groups of 3 parties each. This test counts registrations sequentially, not a contention benchmark.

Create file `FlatVsTieredCountsDemo.java`:

~~~java
import java.util.concurrent.*;
public class FlatVsTieredCountsDemo{
 public static void main(String[] args){
  Phaser flat=new Phaser(13);
  Phaser root=new Phaser(1);
  Phaser[] groups=new Phaser[4];
  for(int i=0;i<4;i++)groups[i]=new Phaser(root,3);
  System.out.println("flatPartiesInitially="+flat.getRegisteredParties());
  System.out.println("tieredRootPartiesInitially="+root.getRegisteredParties());
  int sum=0;for(Phaser g:groups)sum+=g.getRegisteredParties();
  System.out.println("totalChildParties="+sum);
  for(int i=0;i<12;i++){flat.arriveAndDeregister();groups[i/3].arriveAndDeregister();}
  System.out.println("flatPartiesAfterWorkers="+flat.getRegisteredParties());
  System.out.println("rootPartiesAfterWorkers="+root.getRegisteredParties());
  flat.arriveAndDeregister();root.arriveAndDeregister();
  System.out.println("bothTerminated="+(flat.isTerminated()&&root.isTerminated()));
 }
}
~~~

Compile and run:

~~~bash
javac -encoding UTF-8 --release 17 FlatVsTieredCountsDemo.java
java FlatVsTieredCountsDemo
~~~

Verified stdout:

~~~text
flatPartiesInitially=13
tieredRootPartiesInitially=5
totalChildParties=12
flatPartiesAfterWorkers=1
rootPartiesAfterWorkers=1
bothTerminated=true
~~~

**Explanation:** The tree's root holds only 1 coordinator + 4 children = 5 parties, despite 12 logical workers at the leaves. You cannot infer the tree is faster solely from the numbers 13 and 5: evaluating throughput requires multiple threads, repeated phases, and fair measurement.

## 13. Example 9 — 16,000 logical parties split across 32 child Phasers

Demonstrates that total tree registrations can be large while each node stays below the limit. The program **does not** create 16,000 threads: it only registers and deregisters 16,000 logical slots.

Create file `LargeHierarchyCountsDemo.java`:

~~~java
import java.util.concurrent.*;
public class LargeHierarchyCountsDemo{
 public static void main(String[] args){
  final int groups=32,perGroup=500;
  Phaser root=new Phaser(1);
  Phaser[] children=new Phaser[groups];
  for(int i=0;i<groups;i++)children[i]=new Phaser(root,perGroup);
  System.out.println("groups="+groups);
  System.out.println("logicalParties="+(groups*perGroup));
  System.out.println("rootPartiesWithCoordinator="+root.getRegisteredParties());
  System.out.println("partiesPerChild="+children[0].getRegisteredParties());
  for(Phaser child:children)for(int j=0;j<perGroup;j++)child.arriveAndDeregister();
  System.out.println("rootAfterChildDepartures="+root.getRegisteredParties());
  root.arriveAndDeregister();
  System.out.println("terminated="+root.isTerminated());
 }
}
~~~

Compile and run:

~~~bash
javac -encoding UTF-8 --release 17 LargeHierarchyCountsDemo.java
java LargeHierarchyCountsDemo
~~~

Verified stdout:

~~~text
groups=32
logicalParties=16000
rootPartiesWithCoordinator=33
partiesPerChild=500
rootAfterChildDepartures=1
terminated=true
~~~

**Explanation:** Root initially has 33 parties (32 groups + coordinator), each child has 500, totaling 16,000 logical parties. Splitting into a tree lowers parties per node yet **does not** add CPU, automatically execute 16,000 tasks, or guarantee sufficient RAM/threads.

## 14. Example 10 — Per-Phaser limit and negative arguments

The JDK implementation is documented in the Javadoc as capping at **65,535 parties per Phaser**. Constructors exceeding the limit or taking negative values throw `IllegalArgumentException`; calling register past the maximum from an existing state can throw `IllegalStateException`.

Create file `ValidationCapDemo.java`:

~~~java
import java.util.concurrent.*;
public class ValidationCapDemo {
 public static void main(String[] args){
  boolean tooMany=false,negative=false,negativeChild=false,negativeBulk=false;
  try{new Phaser(65536);}catch(IllegalArgumentException e){tooMany=true;}
  try{new Phaser(-1);}catch(IllegalArgumentException e){negative=true;}
  Phaser root=new Phaser(1);
  try{new Phaser(root,-1);}catch(IllegalArgumentException e){negativeChild=true;}
  Phaser child=new Phaser(root,0);
  try{child.bulkRegister(-1);}catch(IllegalArgumentException e){negativeBulk=true;}
  System.out.println("maxPartiesRejected="+tooMany);
  System.out.println("negativeRootRejected="+negative);
  System.out.println("negativeChildRejected="+negativeChild);
  System.out.println("negativeBulkRejected="+negativeBulk);
  System.out.println("rootStillOne="+(root.getRegisteredParties()==1));
  root.arriveAndDeregister();
 }
}
~~~

Compile and run:

~~~bash
javac -encoding UTF-8 --release 17 ValidationCapDemo.java
java ValidationCapDemo
~~~

Verified stdout:

~~~text
maxPartiesRejected=true
negativeRootRejected=true
negativeChildRejected=true
negativeBulkRejected=true
rootStillOne=true
~~~

**Explanation:** The 65,535 limit is **per Phaser**, not the JVM thread limit and not the maximum total registrations across a whole tree. Never let untrusted input register huge numbers without memory/CPU budgets.

## 15. Example 11 — Memory visibility after phase advance through parent

Two workers write into disjoint indices and arrive on the child; the root coordinator reads only after the phase advances. This illustrates happens-before guaranteed by the barrier combined with non-overlapping writes.

Create file `VisibilityTieredDemo.java`:

~~~java
import java.util.*;
import java.util.concurrent.*;
public class VisibilityTieredDemo{
 public static void main(String[] args)throws Exception{
  Phaser root=new Phaser(1),child=new Phaser(root,2);
  int[] values=new int[2];
  ExecutorService exec=Executors.newFixedThreadPool(2);
  List<Future<?>> futures=new ArrayList<>();
  try{
   for(int id=0;id<2;id++){
    final int slot=id;
    futures.add(exec.submit(()->{
     values[slot]=10+slot;
     child.arriveAndAwaitAdvance();
     child.arriveAndDeregister();
    }));
   }
   int prior=root.arrive();
   int next=root.awaitAdvanceInterruptibly(prior,10,TimeUnit.SECONDS);
   System.out.println("phaseAdvanced="+(next>prior));
   System.out.println("sumAfterBarrier="+(values[0]+values[1]));
   for(Future<?> f:futures)f.get(10,TimeUnit.SECONDS);
   System.out.println("rootAfterWorkers="+root.getRegisteredParties());
   root.arriveAndDeregister();
   System.out.println("rootTerminated="+root.isTerminated());
  }finally{
   root.forceTermination();exec.shutdownNow();exec.awaitTermination(2,TimeUnit.SECONDS);
  }
 }
}
~~~

Compile and run:

~~~bash
javac -encoding UTF-8 --release 17 VisibilityTieredDemo.java
java VisibilityTieredDemo
~~~

Verified stdout:

~~~text
phaseAdvanced=true
sumAfterBarrier=21
rootAfterWorkers=1
rootTerminated=true
~~~

**Explanation:** Writes `values[0]=10` and `values[1]=11` occur prior to arrival. The root advance establishes happens-before so the coordinator sees the data after the barrier. Do not overgeneralize this into thinking a plain array is thread-safe if workers write to the same index concurrently.

## 16. Example 12 — One group leaves after the first phase, the remaining group continues

Once `right` reaches 0 parties, root no longer waits for `right` in the next phase. The coordinator/root must still arrive each phase, while `left` retains valid parties.

Create file `DynamicDeregisterDemo.java`:

~~~java
import java.util.concurrent.*;
public class DynamicDeregisterDemo{
 public static void main(String[] args){
  Phaser root=new Phaser(1),left=new Phaser(root,2),right=new Phaser(root,1);
  root.arrive();
  left.arrive();
  right.arriveAndDeregister();
  int phase1=left.arriveAndAwaitAdvance();
  System.out.println("phaseAfterFirstRound="+phase1);
  System.out.println("rootAfterRightDeparts="+root.getRegisteredParties());
  root.arrive();
  left.arrive();
  left.arriveAndDeregister();
  System.out.println("phaseAfterSecondRound="+root.getPhase());
  System.out.println("leftPartiesNow="+left.getRegisteredParties());
  left.arriveAndDeregister();
  root.arriveAndDeregister();
  System.out.println("terminated="+root.isTerminated());
 }
}
~~~

Compile and run:

~~~bash
javac -encoding UTF-8 --release 17 DynamicDeregisterDemo.java
java DynamicDeregisterDemo
~~~

Verified stdout:

~~~text
phaseAfterFirstRound=1
rootAfterRightDeparts=2
phaseAfterSecondRound=2
leftPartiesNow=1
terminated=true
~~~

**Explanation:** Phase 0 has `left` and `right`; `right` leaves and root drops to 2 (coordinator + `left`). Phase 1 has only `left`; afterward one `left` party stays registered for phase 2 before cleanup. This is a single-threaded logic test to avoid nondeterministic logging.

## 17. Example 13 — Root stays active after total parties drop to 0

By default root terminates when dropping to 0 parties at an advance. If you need the tree to stay re-registrable when empty, override `onAdvance` at root to return false and terminate explicitly per service lifecycle.

Create file `StableRootDemo.java`:

~~~java
import java.util.concurrent.*;
public class StableRootDemo{
 public static void main(String[] args){
  Phaser root=new Phaser(0){
   @Override protected boolean onAdvance(int phase,int parties){return false;}
  };
  Phaser child=new Phaser(root,1);
  child.arriveAndDeregister();
  System.out.println("phaseAfterFirstDeparture="+root.getPhase());
  System.out.println("terminatedAfterZero="+root.isTerminated());
  child.register();
  System.out.println("rootAfterRevival="+root.getRegisteredParties());
  child.arriveAndDeregister();
  System.out.println("phaseAfterSecondDeparture="+root.getPhase());
  System.out.println("stillActive="+!root.isTerminated());
  root.forceTermination();
  System.out.println("terminatedOnDemand="+root.isTerminated());
 }
}
~~~

Compile and run:

~~~bash
javac -encoding UTF-8 --release 17 StableRootDemo.java
java StableRootDemo
~~~

Verified stdout:

~~~text
phaseAfterFirstDeparture=1
terminatedAfterZero=false
rootAfterRevival=1
phaseAfterSecondDeparture=2
stillActive=true
terminatedOnDemand=true
~~~

**Explanation:** Root drops to 0 yet stays unterminated because the callback returns false, allowing the child to re-register and re-add a party on root. When the service shuts down, `forceTermination()` is needed; never keep a tree around forever just to avoid lifecycle management.


## 18. Key takeaways when interpreting test results

The thirteen examples verify three distinct categories of conditions:

- **Registration structure:** parent/child/three-level tree, lazy/bulk registration, flat-vs-tiered party counts, 16,000 logical parties, and per-node cap.
- **Real phase synchronization:** 6-worker/3-phase example, post-barrier visibility, and dynamic group withdrawal.
- **Lifecycle and error management:** `onAdvance` at root, timeouts, `forceTermination`, and reusable root after zero parties.

Do not conflate these results into a promise that tiering is faster. Only dedicated contention/throughput measurements can evaluate performance benefits.

## 19. Recommended operational model

### 19.1. Choose topology based on workload, not intuition

A maintainable approach:

1. Determine the **logical participant count** and how many phases must complete.
2. Choose realistic worker threads/executor capacity.
3. Build a baseline with **a single flat Phaser** if party count is modest.
4. Once profiling confirms significant contention, group by ownership/locality (CPU partitions, shards, regions).
5. Each worker invokes synchronization on **its own child**, not directly on root.
6. On the parent, add a coordinator party only if the coordinator will arrive every phase.
7. Register all participating parties before the phase launches, or apply an explicit dynamic registration protocol.
8. Choose group sizes and two/three-level depth based on benchmarks.
9. Include timeouts/recovery and have callers handle exceptions.
10. Close the entire tree lifecycle, shut down the executor, and verify no resource leaks.

### 19.2. Do not equate party count with thread count

`new Phaser(parent,500)` means the child is waiting for **500 logical arrival slots**; it **does not** create 500 threads. If you only run 10 tasks yet register 500 parties, the barrier can wait forever for 490 missing arrivals. Conversely, if each thread handles multiple work units and reports arrival the proper number of times, party count can differ from thread count. That approach requires exact ownership to prevent double-arrivals.

### 19.3. Choosing group size

The `Phaser` Javadoc suggests `TASKS_PER_PHASER` depending on synchronization frequency: a small group around **4** can fit ultra-short phases with dense synchronization; when each phase does substantial work, **hundreds** of parties per group can be used. This is a **heuristic**, not a universal default for every CPU/JVM.

| Workload | Approach |
| --- | --- |
| 8 workers, very long computation per phase | Flat Phaser is usually easy to understand |
| 256 workers, many ultra-short phases | Consider tiering after measuring contention |
| 16,000 logical participants | Split into groups so each node stays under per-node cap; still manage threads |
| Multiple geographic zones/partitions | Root → region → team when ownership matches |
| Some groups frequently empty | Child lazy registration, intentional root policy |
| Workers at risk of failing | Coordinator timeout, `forceTermination`, and clear recovery |

### 19.4. Phase structure and memory consistency

The Javadoc specifies actions prior to arrival **happen-before** the corresponding phase advance/`onAdvance` and post-advance actions. Structure each phase as:

~~~text
Worker:    update owned data
Worker:    child.arriveAndAwaitAdvance()
Root:      wait for all child arrivals + coordinator arrival
Root:      advance shared phase
Worker:    process new phase data
~~~

The barrier does not automatically make data thread-safe if **within the same phase** two workers write to the same ordinary variable without synchronization.

## 20. Timeout, interruption, termination, and recovery

Wait APIs differ:

| Call | Arrival? | Waits? | Behavior |
| --- | --- | --- | --- |
| `arrive()` | Yes | No | Returns arrival phase |
| `arriveAndDeregister()` | Yes | No | Party leaves subsequent phases |
| `arriveAndAwaitAdvance()` | Yes | Yes | No timeout parameter |
| `awaitAdvance(phase)` | No | Yes | Keeps waiting even if thread is interrupted |
| `awaitAdvanceInterruptibly(phase)` | No | Yes | Interruptible |
| `awaitAdvanceInterruptibly(phase,timeout,unit)` | No | Yes | `TimeoutException`/`InterruptedException` |
| `forceTermination()` | No | No | Transitions entire tree to terminated, releases waiters |

On timeout:

- Never assume the party was automatically deregistered.
- Never call `arriveAndDeregister` a second time for the same party that just `arrive`d in that phase.
- Define job-level recovery; typically `root.forceTermination()`, then stop/clean up workers.
- Check for **negative** phase results and never proceed as if it were a normal barrier advance.
- `forceTermination()` does not cancel `Future`s, interrupt CPU/I/O threads, shut down pools, or reset counts.
- A terminated tree by default **cannot be revived** merely via `register()`; create a new tree or design a non-terminating root from the start.

## 21. How should the 65,535-party limit be understood?

The Javadoc states the `Phaser` implementation supports a maximum of **65,535** registered parties **per node**. Constructors with negative/excessive counts throw `IllegalArgumentException`; `register()`/`bulkRegister()` exceeding the maximum from a current state may throw `IllegalStateException`.

In a tiered tree:

- Each leaf, intermediate node, and root has its **own limit**.
- A parent counts only one party per currently nonempty child.
- Total logical registrations across **the whole tree** can exceed 65,535 if partitioned properly.
- CPU cores, RAM, thread counts, GC, and scheduling still impose practical limits.
- Never let user input drive arbitrary registration counts, even though a tree supports large totals.

Never claim "Phaser supports infinite workers", and never equate 65,535 with the JVM's maximum thread count.

## 22. Common mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Child already has parent, yet manually calling `parent.register()` | Phantom party on parent, causing hang | Register workers only on child |
| Root has coordinator party that never arrives | All groups wait forever | Coordinator arrives each phase or does not register as party |
| `child(4)` yet only three parties arrive | Child never advances | Match registration and ownership |
| Counting `root.getRegisteredParties()` as total workers | Wrong metrics | Track topology/leaf counts separately |
| Creating child with zero and assuming parent already registered | Root has fewer parties than imagined | Parent increments only when child becomes nonempty |
| `arrive()` then `arriveAndDeregister()` for same party in same phase | Double-arrive, wrong counts | Protocol of one arrival per party per phase |
| Timeout and assuming registration auto-decrements | Recovery bug / hung barrier | `forceTermination`/rebuild policy |
| Overriding `onAdvance` on a child | Callback does not run | Place callback on root |
| Running blocking I/O inside `onAdvance` | Waiters stall for long | Keep callback ultra-short |
| Calling register/await on same Phaser inside `onAdvance` | Unspecified semantics | Avoid reentrant Phaser calls in callback |
| Tiering too deeply with only a few parties | Added overhead | Benchmark and simplify |
| Fixed executor lacking threads for waiting parties | Starvation/deadlock | Ensure worker execution capacity |
| Root auto-terminates after all children empty | Next batch cannot re-register | Root keeps coordinator or `onAdvance` policy |
| Treating `forceTermination` as executor shutdown | Tasks keep running | Shut down/cancel and close resources separately |
| Using snapshots as synchronization conditions | Race condition | Use arrival/await methods |
| Treating 16k registered parties as 16k parallel threads | Bad resource planning | Parties are logical slots |

## 23. Benchmarking flat vs. tiered

The Javadoc confirms tiering can raise throughput under high synchronization contention **at the cost of extra per-operation overhead**. Meaningful metrics:

| Metric | Interpretation |
| --- | --- |
| Phases/second | How many **global** rounds complete per second |
| Arrival calls/second | Call rate, not phase rate |
| Worker wait latency | How long waiting for remaining groups |
| CPU usage | Contention, scheduling, and actual work |
| Allocations/GC | Task/Phaser object overhead |
| Group imbalance | How one slow child impacts root |
| Timeout/failure rate | Correctness of availability, not just throughput |

Benchmarking procedure:

1. Use the **same worker counts**, phases, and inter-phase work for flat and tiered.
2. Warm up the JVM; avoid counting thread creation on one side while the other reuses threads.
3. Test multiple workload sizes, group sizes, and tree depths.
4. Record JDK/OS/CPU/GC/thread counts.
5. Do not print logs inside each phase when measuring barrier overhead.
6. Measure multiple runs and report variance instead of a single `System.nanoTime()`.
7. Verify **every worker actually completes each phase** before measuring speedup.
8. If using JMH, ensure benchmark setup/barrier groups do not deadlock or introduce unintended differences.

Read more at [OpenJDK Java Microbenchmark Harness](https://github.com/openjdk/jmh). The thirteen programs in this lesson are **correctness and lifecycle tests**, not throughput benchmark results.

## 24. Pre-production checklist

- [ ] Root/region/team parent links configured properly; every worker has a clear child owner.
- [ ] Coordinator, if a registered party, arrives each phase.
- [ ] Child going from 0 to `n>0` increments parent by one party; going from `n` to 0 decrements parent.
- [ ] Never register a child twice on the parent.
- [ ] Party count per node does not exceed implementation limits.
- [ ] Logical parties and executor thread capacity planned separately.
- [ ] No thread pool starvation from tasks all waiting at the barrier.
- [ ] Each phase receives exact arrivals, no double-arrives.
- [ ] `arriveAndAwaitAdvance`/`awaitAdvance` and timeout methods used properly.
- [ ] Worker errors, timeouts, and cancellation have clear `forceTermination`/cleanup policies.
- [ ] `onAdvance` callback lives at root, is non-blocking, and never calls back into the same Phaser.
- [ ] Root termination policy fits whether groups can empty out and resume later.
- [ ] Never use root's `getRegisteredParties` as total tree workforce.
- [ ] Memory visibility/partition ownership ensured, avoiding races.
- [ ] Tested empty child, lazy registration, group deregister, multi-phase, three-level, and timeout.
- [ ] Add tiering only when benchmarks show gains outweigh overhead.

## 25. Self-check

**1. A child with 500 parties occupies how many slots on its parent?** One party, as long as the child still has at least one registered party.

**2. Does a child created with `new Phaser(parent,0)` occupy a parent party?** No.

**3. A child calls `bulkRegister(3)` from 0; by how much does the parent increment?** One.

**4. A child has 2 remaining, one party calls `arriveAndDeregister`; has the parent decremented yet?** Not yet, the child is still nonempty.

**5. A child drops from 1 to 0 via `arriveAndDeregister`; does the parent decrement automatically?** Yes.

**6. Is `root.getRegisteredParties` the total across the entire tree?** No, only at root.

**7. What does `getRoot()` on a grandchild return?** The root ancestor of the entire tree.

**8. Does `arriveAndAwaitAdvance()` have a timeout parameter?** No; split `arrive` and `awaitAdvanceInterruptibly` to use a timeout.

**9. Does timeout automatically withdraw the party?** No.

**10. In a tree, where does the `onAdvance` callback run?** Root.

**11. Can a terminated root be revived merely with `register()`?** No.

**12. Does `forceTermination()` clear counts or shut down the executor?** No.

**13. Does a tree with 16,000 total parties require 16,000 threads?** No.

**14. How does the implementation's 65,535 limit apply?** Per Phaser node, not the tree total.

**15. Is tiering always faster than flat?** No; it reduces contention while increasing per-operation overhead.

**16. Why might the root phase wait forever even though children finished?** Root still has an unarrived coordinator/party, or an extra phantom party was registered.

**17. Why does a fixed pool with too few threads cause starvation?** Existing threads may all wait on tasks not yet started; insufficient execution capacity.

**18. Why not use `getArrivedParties` snapshots to drive phases?** Snapshots can change immediately; use barrier methods.

**19. Must the root callback always return false?** No; return true when terminating per the exact lifecycle.

**20. What are the three most important takeaways?** **A nonempty child occupies one party on its parent; the whole tree advances at root; measure contention before deciding to tier.**

## 26. Official documentation sources

- [Oracle Java SE 25 — Phaser](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/Phaser.html): tiering, registration, arrival/await, timeouts, termination, callbacks, per-node limits, and memory consistency.
- [Oracle Java SE 17 — Phaser](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/Phaser.html): API version corresponding to JDK 17 used for testing.
- [Oracle Java SE 7 — Phaser](https://docs.oracle.com/javase/7/docs/api/java/util/concurrent/Phaser.html): confirms original Java 7 API; do not use as reference over current releases.
- [Oracle Java SE 25 — CyclicBarrier](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/CyclicBarrier.html): barrier with fixed party count.
- [Oracle Java SE 25 — CountDownLatch](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/CountDownLatch.html): one-shot mechanism, distinct from reusable Phaser.
- [Oracle Java SE 25 — ForkJoinPool](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ForkJoinPool.html): when combining with waiting parties and worker capacity.
- [Oracle Java SE 25 — ExecutorService](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ExecutorService.html): shutdown and worker lifecycles.
- [Oracle Java SE 25 — Future](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/Future.html): waiting on workers, timeouts, and errors.
- [Oracle Java SE 25 — AtomicIntegerArray](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/atomic/AtomicIntegerArray.html): multi-threaded completion counters.
- [OpenJDK JMH](https://github.com/openjdk/jmh): Java/JVM microbenchmarking.

**Conclusion:** Tiered `Phaser` is a barrier organization **still supported in modern Java**, useful when too many parties contend on a flat Phaser. Each nonempty child represents only **one party** on its parent and auto-deregisters when empty. The entire tree shares a phase, runs its callback at root, and propagates termination across all levels. Design ownership/arrival/timeouts properly, distinguish logical parties from threads, and **benchmark** flat vs. tiered on realistic workloads to pick the right group count and depth.
