# ConcurrentLinkedDeque for Double-Ended Operations — Java Concurrent

## 1. Why Do We Need a Concurrent Double-Ended Queue?

In a multithreaded program, new tasks must sometimes be added to the **head** or **tail** of a queue, and multiple workers may pull work from **both ends**. Examples include a simple priority work queue (head holds earlier work), an operation history retrieving newest/oldest entries, or a pipeline where multiple producers and consumers share a single data-exchange structure.

`java.util.concurrent.ConcurrentLinkedDeque<E>` is an **unbounded double-ended queue** (*deque*) without a fixed capacity limit, backed by linked nodes and designed for **concurrent** access across multiple threads. Introduced in **Java 7**, this structure remains supported in current Java releases. Insertion and removal at either end do not require callers to wrap the entire deque in a single global `synchronized` lock.

~~~text
                    ConcurrentLinkedDeque
  Head / front                                     Tail / back
       |                                                |
       v                                                v
    [A] <-> [B] <-> [C] <-> [D] <-> [E]
       ^                                 ^              ^
  addFirst / pollFirst                     addLast / pollLast
  offerFirst / peekFirst                   offerLast / peekLast

Operations at head and tail can be invoked from different threads.
~~~

**Key points to distinguish immediately:**

- **Thread-safe:** insertion, removal, and traversal operations are coordinated safely by the library when used concurrently by multiple threads.
- **Non-blocking deque:** `pollFirst()` / `pollLast()` **do not wait** for an element to appear. If empty at operation time, they return `null`.
- **Unbounded:** `ConcurrentLinkedDeque` takes no capacity parameter; insertions provide no built-in backpressure. *Unbounded does not mean infinite RAM.*
- **Two-ended:** `addFirst` and `addLast`, `pollFirst` and `pollLast` are all available, not solely one-way FIFO.
- **Not a transaction:** a `peek() → process → poll()` sequence is **not atomic**. Other threads can interleave.
- **No snapshot iterator:** iterators and spliterators are *weakly consistent* under concurrent modifications.
- **Do not use `size()` as a synchronization condition:** computing size traverses nodes and can become inaccurate while the deque is changing.

**Compatibility:** All standalone examples in this lesson were compiled with `javac -encoding UTF-8 --release 17` and executed on JDK 17. Content aligns with Oracle Java SE 26 (current) and SE 17 APIs. Only currently applicable Java knowledge is used; no legacy APIs are relied upon.

## 2. Deque, Queue, and Stack: One Structure, Multiple Ways to Use It

`Deque` stands for **double-ended queue**. A `ConcurrentLinkedDeque<E>` implements `Deque<E>` and can be used as:

- **Queue (FIFO):** producers append at the tail via `offerLast`; consumers remove from the head via `pollFirst`.
- **Stack (LIFO):** push onto the head via `push` / `addFirst` and pop from the head via `pop` / `pollFirst`.
- **Two-ended queue:** producers or consumers operate on both ends according to an application protocol.

Simply calling `pollLast` from another thread does not give you "work stealing" like `ForkJoinPool`'s scheduler. A shared deque can serve as a component in a work schedule; a **work-stealing scheduler** also adds ownership policies, task stealing, task scheduling, and dedicated performance management.

### 2.1. Double-Ended API and Empty Behavior

| Purpose | Head (first) | Tail (last) | When empty |
| --- | --- | --- | --- |
| Insert | `addFirst(e)` | `addLast(e)` | Not applicable |
| Insert returning boolean | `offerFirst(e)` | `offerLast(e)` | `true` if inserted; no internal capacity quota |
| Inspect without removing | `peekFirst()` | `peekLast()` | Returns `null` |
| Inspect, require element | `getFirst()` | `getLast()` | Throws `NoSuchElementException` |
| Retrieve and remove | `pollFirst()` | `pollLast()` | Returns `null` |
| Retrieve and remove, require element | `removeFirst()` | `removeLast()` | Throws `NoSuchElementException` |
| Remove by value | `removeFirstOccurrence(o)` | `removeLastOccurrence(o)` | Returns `false` if value not found |
| Traverse | `iterator()` | `descendingIterator()` | Empty iterator |

**Selection rule:** for concurrent consumers, usually prefer `pollFirst()` / `pollLast()` because another consumer might take the last element right before you. `getFirst()` or `removeFirst()` throws an exception when empty; use those only when **emptiness is genuinely an error**.

### 2.2. Queue/Stack Equivalent Methods

| Method | Meaning on `ConcurrentLinkedDeque` |
| --- | --- |
| `add(e)` / `offer(e)` | Insert at tail — equivalent to `addLast(e)` / `offerLast(e)` |
| `poll()` / `remove()` | Retrieve and remove head — equivalent to `pollFirst()` / `removeFirst()` |
| `peek()` / `element()` | Inspect head — equivalent to `peekFirst()` / `getFirst()` |
| `push(e)` | Insert at head — equivalent to `addFirst(e)` |
| `pop()` | Retrieve and remove head — equivalent to `removeFirst()` |
| `remove(o)` | Remove first occurrence via `equals` |
| `iterator()` | Typically traverses in first → last order |
| `descendingIterator()` | Typically traverses in last → first order |

**Note on `remove` calls:** zero-arg `remove()` removes the head element (throwing if empty); `remove(Object o)` removes an element **by value**. These two overloads have completely different meanings.

### 2.3. Nulls Are Not Supported

`ConcurrentLinkedDeque` forbids `null` values. Calling `addFirst(null)`, `offerLast(null)`, or `push(null)` throws `NullPointerException`. Because of this, `pollFirst() == null` / `pollLast() == null` unambiguously means **no element was retrieved**.

If your domain legitimately has "absent values," represent them with a dedicated object, `Optional` inside an appropriate payload, or an explicitly typed message—never insert `null` into the deque.

## 3. Concurrency Does Not Mean Every Sequence of Statements Is Atomic

A single call to `offerFirst` or `pollLast` executes per the concurrent collection contract. However, **combining multiple method calls is another story**:

~~~java
if (!deque.isEmpty()) {
    E item = deque.pollFirst(); // Can still be null!
}
~~~

This is a **non-standalone illustrative snippet** inside a method holding `Deque<E> deque`. Another thread can remove the last element between `isEmpty()` and `pollFirst()`. Better:

~~~java
E item = deque.pollFirst();
if (item != null) {
    process(item);
}
~~~

This is also illustrative code; `process` must be defined by the application. **A single `pollFirst` call is the decisive operation** determining which consumer claims the element. Never use `peekFirst` to "reserve" an element, because `peek` holds no lock or ownership.

### 3.1. Do Not Add Gratuitous `synchronized` Around Individual `offer`/`poll` Calls

If the goal is merely thread-safe insertion/removal, `ConcurrentLinkedDeque` already provides it. Wrapping **every** operation in `synchronized(deque)` negates concurrent access benefits and creates needless lock contention. Conversely, if the domain needs a **multi-step transaction** (such as checking conditions across multiple elements or atomically moving items between two collections), the deque alone does not provide that transaction; design separate synchronization.

### 3.2. Ordering and Scheduling

- Without concurrent modifications, `addFirst`/`addLast` and `pollFirst`/`pollLast` follow expected double-ended ordering.
- When multiple producers concurrently offer, global ordering depends on when operations actually execute, **not** thread IDs or the order you called `submit`.
- Calling `pollLast` while a producer continuously calls `addFirst` can yield non-FIFO prioritization; manage starvation/fairness at the application layer.
- The deque does not automatically attach priority numbers, deadlines, fairness guarantees, or retry policies to elements.

## 4. Standalone Runnable Java 17+ Examples

All programs below match their filenames to their `public class`. For each example, save the `java` snippet verbatim to its corresponding file and run the two `javac` and `java` commands. Outputs were verified directly on JDK 17; non-deterministic thread ordering is never treated as fixed output.

Examples simulating concurrency use `ExecutorService`, `Future.get(timeout)`, and cleanup in `finally`. Classes generating larger item counts are **functional tests**, not speed benchmarks.

## 5. Example 1 — Inserting, Inspecting, and Removing at Both Ends

The most basic example: construct `[START, A, B, C, D]` using double-ended operations, then remove one element from each end. Operations in this demo are sequential so API semantics are easy to inspect.

Create `TwoEndsDemo.java`:

~~~java
import java.util.*;
import java.util.concurrent.*;
public class TwoEndsDemo {
 public static void main(String[] args){
  ConcurrentLinkedDeque<String> q=new ConcurrentLinkedDeque<>();
  q.addFirst("B");q.addFirst("A");q.addLast("C");
  System.out.println("offerLast="+q.offerLast("D"));
  System.out.println("offerFirst="+q.offerFirst("START"));
  System.out.println("all="+new ArrayList<>(q));
  System.out.println("first="+q.peekFirst());
  System.out.println("last="+q.peekLast());
  System.out.println("removedFirst="+q.pollFirst());
  System.out.println("removedLast="+q.pollLast());
  System.out.println("remaining="+new ArrayList<>(q));
 }
}
~~~

Compile and run:

~~~bash
javac -encoding UTF-8 --release 17 TwoEndsDemo.java
java TwoEndsDemo
~~~

Verified stdout:

~~~text
offerLast=true
offerFirst=true
all=[START, A, B, C, D]
first=START
last=D
removedFirst=START
removedLast=D
remaining=[A, B, C]
~~~

**Explanation:** `addFirst(B)` then `addFirst(A)` places `A` ahead of `B`. `offerLast(D)` and `offerFirst(START)` insert at their respective ends. `peekFirst`/`peekLast` **do not remove**, whereas `pollFirst`/`pollLast` retrieve and remove. `new ArrayList<>(q)` is used here solely for display with no concurrent writers; under concurrent modifications, never treat a copy as an atomic snapshot.

## 6. Example 2 — Distinguishing `null` When Empty From Exceptions

Learn how `poll`/`peek` contrast with `remove`/`get`, while confirming `null` is invalid as an item: calling `push(null)` / `offerLast(null)` must throw `NullPointerException`.

Create `EmptyContractsDemo.java`:

~~~java
import java.util.*;
import java.util.concurrent.*;
public class EmptyContractsDemo{
 public static void main(String[] args){
  ConcurrentLinkedDeque<String> q=new ConcurrentLinkedDeque<>();
  System.out.println("pollFirstEmpty="+q.pollFirst());
  System.out.println("pollLastEmpty="+q.pollLast());
  System.out.println("peekFirstEmpty="+q.peekFirst());
  System.out.println("peekLastEmpty="+q.peekLast());
  boolean getFirstThrows=false,removeLastThrows=false,pushNullThrows=false,offerNullThrows=false;
  try{q.getFirst();}catch(NoSuchElementException e){getFirstThrows=true;}
  try{q.removeLast();}catch(NoSuchElementException e){removeLastThrows=true;}
  try{q.push(null);}catch(NullPointerException e){pushNullThrows=true;}
  try{q.offerLast(null);}catch(NullPointerException e){offerNullThrows=true;}
  System.out.println("getFirstThrows="+getFirstThrows);
  System.out.println("removeLastThrows="+removeLastThrows);
  System.out.println("pushNullThrows="+pushNullThrows);
  System.out.println("offerNullThrows="+offerNullThrows);
  System.out.println("isEmpty="+q.isEmpty());
 }
}
~~~

Compile and run:

~~~bash
javac -encoding UTF-8 --release 17 EmptyContractsDemo.java
java EmptyContractsDemo
~~~

Verified stdout:

~~~text
pollFirstEmpty=null
pollLastEmpty=null
peekFirstEmpty=null
peekLastEmpty=null
getFirstThrows=true
removeLastThrows=true
pushNullThrows=true
offerNullThrows=true
isEmpty=true
~~~

**Explanation:** When empty, `peek`/`poll` return `null` without throwing; the corresponding `get`/`remove` methods throw `NoSuchElementException`. Never treat `null` as a valid payload because the structure cannot store nulls.

## 7. Example 3 — One Deque Supporting FIFO and LIFO

Compare `Queue` aliases (insert at tail, remove from head) with `Stack` aliases (`push`/`pop` at head).

Create `QueueStackAliasesDemo.java`:

~~~java
import java.util.*;
import java.util.concurrent.*;
public class QueueStackAliasesDemo{
 public static void main(String[] args){
  ConcurrentLinkedDeque<String> q=new ConcurrentLinkedDeque<>();
  q.offer("first");q.add("second");q.offerLast("third");
  System.out.println("queueView="+new ArrayList<>(q));
  System.out.println("pollQueue="+q.poll());
  q.push("top");
  System.out.println("stackView="+new ArrayList<>(q));
  System.out.println("popStack="+q.pop());
  System.out.println("element="+q.element());
  System.out.println("removeQueue="+q.remove());
  System.out.println("peekQueue="+q.peek());
  System.out.println("remaining="+new ArrayList<>(q));
 }
}
~~~

Compile and run:

~~~bash
javac -encoding UTF-8 --release 17 QueueStackAliasesDemo.java
java QueueStackAliasesDemo
~~~

Verified stdout:

~~~text
queueView=[first, second, third]
pollQueue=first
stackView=[top, second, third]
popStack=top
element=second
removeQueue=second
peekQueue=third
remaining=[third]
~~~

**Explanation:** `offer`/`add` append to the tail, `poll`/`remove` remove from the head, `push` inserts at the head, and `pop` removes from the head. `element` inspects the head and throws if empty; `peek` inspects the head and returns `null` if empty. Across multiple threads, never extrapolate global execution order from sequential `println` calls.

## 8. Example 4 — Removing First and Last Occurrences, Reverse Traversal

When a deque holds duplicates, `removeFirstOccurrence(x)` and `removeLastOccurrence(x)` remove different occurrences. `descendingIterator` traverses from last to first.

Create `OccurrencesDemo.java`:

~~~java
import java.util.*;
import java.util.concurrent.*;
public class OccurrencesDemo{
 public static void main(String[] args){
  ConcurrentLinkedDeque<String> q=new ConcurrentLinkedDeque<>(List.of("a","b","a","c","b"));
  System.out.println("start="+new ArrayList<>(q));
  System.out.println("removedFirstA="+q.removeFirstOccurrence("a"));
  System.out.println("afterFirst="+new ArrayList<>(q));
  System.out.println("removedLastB="+q.removeLastOccurrence("b"));
  System.out.println("afterLast="+new ArrayList<>(q));
  List<String> reversed=new ArrayList<>();
  q.descendingIterator().forEachRemaining(reversed::add);
  System.out.println("reverse="+reversed);
  System.out.println("removedMissing="+q.removeFirstOccurrence("z"));
 }
}
~~~

Compile and run:

~~~bash
javac -encoding UTF-8 --release 17 OccurrencesDemo.java
java OccurrencesDemo
~~~

Verified stdout:

~~~text
start=[a, b, a, c, b]
removedFirstA=true
afterFirst=[b, a, c, b]
removedLastB=true
afterLast=[b, a, c]
reverse=[c, a, b]
removedMissing=false
~~~

**Explanation:** Both occurrence methods return a boolean indicating whether an element was removed. Unlike FIFO/LIFO `poll`, they **search by equality**, which can be costly on large deques. When multiple threads modify concurrently, never use one search/remove result to assume the entire deque remains unchanged.

## 9. Example 5 — `ConcurrentLinkedDeque` Iterator Supports `remove`

The Javadoc of the class and iterator implements the optional methods of `Deque`/`Iterator`, including `Iterator.remove()`. This example verifies both forward and descending iterators without concurrent mutations.

Create `IteratorRemoveDemo.java`:

~~~java
import java.util.*;
import java.util.concurrent.*;
public class IteratorRemoveDemo {
 public static void main(String[] args){
  ConcurrentLinkedDeque<String> q=new ConcurrentLinkedDeque<>(List.of("a","b","c"));
  Iterator<String> it=q.iterator();
  System.out.println("firstByIterator="+it.next());
  it.remove();
  System.out.println("afterIteratorRemove="+new ArrayList<>(q));
  Iterator<String> desc=q.descendingIterator();
  System.out.println("lastByDescendingIterator="+desc.next());
  desc.remove();
  System.out.println("afterDescendingRemove="+new ArrayList<>(q));
 }
}
~~~

Compile and run:

~~~bash
javac -encoding UTF-8 --release 17 IteratorRemoveDemo.java
java IteratorRemoveDemo
~~~

Verified stdout:

~~~text
firstByIterator=a
afterIteratorRemove=[b, c]
lastByDescendingIterator=c
afterDescendingRemove=[b]
~~~

**Explanation:** `Iterator.remove()` removes the last element returned by the iterator; never call `remove` before `next()` or twice in a row without another `next()`. This tests a quiescent deque and does not imply an atomic snapshot under concurrent modifications.

## 10. Example 6 — Weakly Consistent Iterator While Another Thread Mutates the Deque

Create an iterator before another worker adds 100 items and removes 50 items. Do not print the elements visited by the iterator, because it **may or may not observe** concurrent updates; verify only that traversal finishes without throwing `ConcurrentModificationException` and check the final state once all threads finish.

Create `WeakIteratorConcurrentDemo.java`:

~~~java
import java.util.*;
import java.util.concurrent.*;
public class WeakIteratorConcurrentDemo {
 public static void main(String[] args)throws Exception{
  ConcurrentLinkedDeque<Integer> q=new ConcurrentLinkedDeque<>();
  for(int i=0;i<100;i++)q.offerLast(i);
  Iterator<Integer> it=q.iterator();
  ExecutorService e=Executors.newSingleThreadExecutor();
  CountDownLatch start=new CountDownLatch(1);
  try{
   Future<?> mutation=e.submit(()->{
    try{start.await();}catch(InterruptedException ex){Thread.currentThread().interrupt();return;}
    for(int i=100;i<200;i++)q.offerLast(i);
    for(int i=0;i<50;i++)q.pollFirst();
   });
   start.countDown();
   while(it.hasNext())it.next();
   mutation.get(5,TimeUnit.SECONDS);
   System.out.println("iteratorCompletedWithoutCME=true");
   System.out.println("mutatorCompleted="+mutation.isDone());
   System.out.println("quiescentRemaining="+q.size());
  }finally{e.shutdownNow();e.awaitTermination(2,TimeUnit.SECONDS);}
 }
}
~~~

Compile and run:

~~~bash
javac -encoding UTF-8 --release 17 WeakIteratorConcurrentDemo.java
java WeakIteratorConcurrentDemo
~~~

Verified stdout:

~~~text
iteratorCompletedWithoutCME=true
mutatorCompleted=true
quiescentRemaining=150
~~~

**Explanation:** A weakly consistent iterator **does not fail-fast** under concurrent modifications. It neither locks the deque nor promises a snapshot at creation time. After the mutation future finishes, the deque holds 100 initial + 100 added − 50 polled = 150 elements; `size()` is called then with no writers active to get a stable count.

## 11. Example 7 — Spliterator Reports `CONCURRENT`, `ORDERED`, and `NONNULL`

Inspect the official characteristics of `ConcurrentLinkedDeque.spliterator()` on JDK 17. `ORDERED` reflects traversal order; `CONCURRENT` allows traversal alongside modifications; `NONNULL` holds because null elements are forbidden. It does not report `SIZED`.

Create `SpliteratorFlagsDemo.java`:

~~~java
import java.util.*;
import java.util.concurrent.*;
public class SpliteratorFlagsDemo{
 public static void main(String[] args){
  ConcurrentLinkedDeque<String> q=new ConcurrentLinkedDeque<>(List.of("a","b","c"));
  int flags=q.spliterator().characteristics();
  System.out.println("CONCURRENT="+((flags&Spliterator.CONCURRENT)!=0));
  System.out.println("ORDERED="+((flags&Spliterator.ORDERED)!=0));
  System.out.println("NONNULL="+((flags&Spliterator.NONNULL)!=0));
  System.out.println("SIZED="+((flags&Spliterator.SIZED)!=0));
 }
}
~~~

Compile and run:

~~~bash
javac -encoding UTF-8 --release 17 SpliteratorFlagsDemo.java
java SpliteratorFlagsDemo
~~~

Verified stdout:

~~~text
CONCURRENT=true
ORDERED=true
NONNULL=true
SIZED=false
~~~

**Explanation:** Do not assume parallel streams automatically run faster from these flags. The Javadoc notes `trySplit` provides **limited parallelism**; stream performance depends on workload and concurrent churn. Never confuse `ORDERED` with a snapshot or global producer fairness.

## 12. Example 8 — Three Producers, Four Consumers Pulling From Both Ends, 1,200 Items

A real concurrency test with two consumers pulling from the head and two pulling from the tail. Each producer generates 400 unique IDs; `ConcurrentHashMap.newKeySet()` verifies zero loss and zero duplicates, `CountDownLatch` marks when all producers finish, and `Future.get(timeout)` supervises the tasks.

Create `ProducerConsumerDemo.java`:

~~~java
import java.util.*;
import java.util.concurrent.*;
import java.util.concurrent.atomic.*;
import java.util.concurrent.locks.*;
public class ProducerConsumerDemo {
 public static void main(String[] args)throws Exception{
  final int producers=3,perProducer=400,consumers=4,expected=producers*perProducer;
  ConcurrentLinkedDeque<Integer> q=new ConcurrentLinkedDeque<>();
  Set<Integer> unique=ConcurrentHashMap.newKeySet();
  AtomicInteger count=new AtomicInteger(),duplicates=new AtomicInteger();
  CountDownLatch producersDone=new CountDownLatch(producers);
  ExecutorService e=Executors.newFixedThreadPool(producers+consumers);
  List<Future<?>> tasks=new ArrayList<>();
  try{
   for(int p=0;p<producers;p++){
    final int producer=p;
    tasks.add(e.submit(()->{
     try{for(int i=0;i<perProducer;i++)q.offerLast(producer*perProducer+i);}
     finally{producersDone.countDown();}
    }));
   }
   for(int c=0;c<consumers;c++){
    final boolean fromFirst=(c%2==0);
    tasks.add(e.submit(()->{
     for(;;){
      Integer value=fromFirst?q.pollFirst():q.pollLast();
      if(value!=null){
       if(!unique.add(value))duplicates.incrementAndGet();
       count.incrementAndGet();
      }else if(producersDone.getCount()==0 && q.isEmpty())break;
      else LockSupport.parkNanos(100_000L);
     }
    }));
   }
   for(Future<?> f:tasks)f.get(20,TimeUnit.SECONDS);
   System.out.println("expected="+expected);
   System.out.println("consumed="+count.get());
   System.out.println("unique="+unique.size());
   System.out.println("duplicates="+duplicates.get());
   System.out.println("allPresent="+(unique.size()==expected));
   System.out.println("empty="+q.isEmpty());
  }finally{e.shutdownNow();e.awaitTermination(2,TimeUnit.SECONDS);}
 }
}
~~~

Compile and run:

~~~bash
javac -encoding UTF-8 --release 17 ProducerConsumerDemo.java
java ProducerConsumerDemo
~~~

Verified stdout:

~~~text
expected=1200
consumed=1200
unique=1200
duplicates=0
allPresent=true
empty=true
~~~

**Explanation:** Never rely on `queue.isEmpty()` alone to assume all work is finished, since a producer can offer right after a consumer sees empty. Consumers exit only when **`producersDone == 0` and the deque is empty**, under the precondition that **no other offer source exists**. `parkNanos` prevents 100% CPU spinning in the demo, though it is still polling; production systems should use blocking/backpressure mechanisms when polling is undesirable.

## 13. Example 9 — `peekFirst` Followed by `pollFirst` Is Not a Transaction

Two threads inspect the single item via `peekFirst()` before an artificial barrier; once both have peeked, both call `pollFirst()`. Only one retrieves it, and the other receives `null`. Output is deterministic despite non-deterministic thread scheduling.

Create `PeekPollRaceDemo.java`:

~~~java
import java.util.concurrent.*;
public class PeekPollRaceDemo{
 public static void main(String[] args)throws Exception{
  ConcurrentLinkedDeque<Integer> q=new ConcurrentLinkedDeque<>();
  q.add(42);
  CountDownLatch bothPeeked=new CountDownLatch(2);
  ExecutorService e=Executors.newFixedThreadPool(2);
  Callable<Boolean> work=()->{
   Integer peek=q.peekFirst();
   if(peek==null)throw new IllegalStateException("peek should see initial item");
   bothPeeked.countDown();
   if(!bothPeeked.await(5,TimeUnit.SECONDS))throw new TimeoutException("barrier");
   return q.pollFirst()!=null;
  };
  try{
   Future<Boolean> a=e.submit(work),b=e.submit(work);
   boolean x=a.get(5,TimeUnit.SECONDS),y=b.get(5,TimeUnit.SECONDS);
   int successes=(x?1:0)+(y?1:0);
   System.out.println("bothPeekedNonNull=true");
   System.out.println("pollSuccesses="+successes);
   System.out.println("pollMisses="+(2-successes));
   System.out.println("empty="+q.isEmpty());
  }finally{e.shutdownNow();e.awaitTermination(2,TimeUnit.SECONDS);}
 }
}
~~~

Compile and run:

~~~bash
javac -encoding UTF-8 --release 17 PeekPollRaceDemo.java
java PeekPollRaceDemo
~~~

Verified stdout:

~~~text
bothPeekedNonNull=true
pollSuccesses=1
pollMisses=1
empty=true
~~~

**Explanation:** Both threads can observe `42` because `peek` does not remove. When both poll, exactly one succeeds. Thus `if (peekFirst() != null) { return pollFirst(); }` must still handle `null`; the API does not lock or reserve the element across two calls. The safe consumption pattern is a **single `poll`**, followed by checking the returned value.

## 14. Example 10 — Happens-Before When Passing Objects Through the Deque

The producer populates object fields before calling `offer`; a consumer on another thread polls and reads those fields. The concurrent collection Javadoc guarantees actions prior to placing an object into the deque *happen-before* actions subsequent to accessing or removing that object in another thread.

Create `MemoryPublicationDemo.java`:

~~~java
import java.util.concurrent.*;
import java.util.concurrent.locks.*;
public class MemoryPublicationDemo {
 static final class Job{int number;String state;}
 public static void main(String[] args)throws Exception{
  ConcurrentLinkedDeque<Job> q=new ConcurrentLinkedDeque<>();
  ExecutorService e=Executors.newFixedThreadPool(2);
  try{
   Future<String> consumer=e.submit(()->{
    long deadline=System.nanoTime()+TimeUnit.SECONDS.toNanos(5);
    Job job;
    while((job=q.pollFirst())==null){
     if(System.nanoTime()>=deadline)throw new TimeoutException("consumer");
     LockSupport.parkNanos(100_000L);
    }
    return job.number+":"+job.state;
   });
   Future<?> producer=e.submit(()->{
    Job job=new Job();job.number=42;job.state="ready";q.offerLast(job);
   });
   producer.get(5,TimeUnit.SECONDS);
   System.out.println("payload="+consumer.get(5,TimeUnit.SECONDS));
   System.out.println("empty="+q.isEmpty());
  }finally{e.shutdownNow();e.awaitTermination(2,TimeUnit.SECONDS);}
 }
}
~~~

Compile and run:

~~~bash
javac -encoding UTF-8 --release 17 MemoryPublicationDemo.java
java MemoryPublicationDemo
~~~

Verified stdout:

~~~text
payload=42:ready
empty=true
~~~

**Explanation:** `Job`'s fields are non-`volatile`, yet initialized **before** `offer` and read by the consumer after retrieval. This is **safe publication** via a concurrent collection. It does not make `Job` thread-safe if the producer keeps mutating fields **after** `offer` without synchronization.

## 15. Example 11 — Bulk Operations Are Valid but Non-Atomic With Concurrent Writers

`addAll` and `removeIf` in the demo run **with no other writers**, yielding deterministic results. Under concurrent operations, the Javadoc does not guarantee an entire batch is seen or removed atomically like a transaction.

Create `BulkOpsDemo.java`:

~~~java
import java.util.*;
import java.util.concurrent.*;
public class BulkOpsDemo{
 public static void main(String[] args){
  ConcurrentLinkedDeque<Integer> q=new ConcurrentLinkedDeque<>(List.of(2,1,2,3,4));
  System.out.println("addAllChanged="+q.addAll(List.of(5,6)));
  System.out.println("beforeFilter="+new ArrayList<>(q));
  System.out.println("removedEvens="+q.removeIf(x->x%2==0));
  System.out.println("afterFilter="+new ArrayList<>(q));
  int sum=0;for(int x:q)sum+=x;
  System.out.println("sumWhenQuiescent="+sum);
  q.clear();
  System.out.println("emptyAfterClear="+q.isEmpty());
 }
}
~~~

Compile and run:

~~~bash
javac -encoding UTF-8 --release 17 BulkOpsDemo.java
java BulkOpsDemo
~~~

Verified stdout:

~~~text
addAllChanged=true
beforeFilter=[2, 1, 2, 3, 4, 5, 6]
removedEvens=true
afterFilter=[1, 3, 5]
sumWhenQuiescent=9
emptyAfterClear=true
~~~

**Explanation:** `addAll`, `removeIf`, `forEach`, and multi-element traversals/removals can interleave with other writers without atomic batch guarantees. `clear()` is likewise not a transactional deletion blocking new producers; after `clear`, other threads can continue offering. If multi-element snapshots/transactions are required, add application-level synchronization.

## 16. Example 12 — `size()` Is O(n), and `toArray` Does Not Guarantee a Concurrent Atomic Snapshot

With no concurrent writers, element count is stable and `toArray` returns an independent array. Under concurrent updates, `size()` must traverse nodes and can return a stale count; `toArray` must not be assumed to be an atomic point-in-time snapshot.

Create `SnapshotAndSizeDemo.java`:

~~~java
import java.util.*;
import java.util.concurrent.*;
public class SnapshotAndSizeDemo{
 public static void main(String[] args){
  ConcurrentLinkedDeque<String> q=new ConcurrentLinkedDeque<>(List.of("a","b","c"));
  String[] copy=q.toArray(new String[0]);
  System.out.println("sizeWhenQuiescent="+q.size());
  q.addFirst("z");
  System.out.println("snapshot="+Arrays.toString(copy));
  System.out.println("now="+new ArrayList<>(q));
  System.out.println("sizeAfterAddWhenQuiescent="+q.size());
  System.out.println("snapshotUnchanged="+Arrays.equals(copy,new String[]{"a","b","c"}));
 }
}
~~~

Compile and run:

~~~bash
javac -encoding UTF-8 --release 17 SnapshotAndSizeDemo.java
java SnapshotAndSizeDemo
~~~

Verified stdout:

~~~text
sizeWhenQuiescent=3
snapshot=[a, b, c]
now=[z, a, b, c]
sizeAfterAddWhenQuiescent=4
snapshotUnchanged=true
~~~

**Explanation:** The array `copy` does not change when the deque is later modified. However, this demo is strictly sequential; never infer that `toArray()` provides an atomic snapshot under concurrency. Avoid calling `size()` repeatedly on hot paths for capacity/backpressure because it traverses nodes and can become stale immediately.

## 17. Example 13 — `LinkedBlockingDeque` When Capacity and Waiting Are Needed

Unlike unbounded/non-blocking-poll `ConcurrentLinkedDeque`, `LinkedBlockingDeque<>(2)` has capacity 2. `offerLast` returns `false` when full, and timed `pollFirst(timeout)` waits before returning `null`. This is an alternative API for producer–consumer workflows needing backpressure.

Create `BlockingContrastDemo.java`:

~~~java
import java.util.concurrent.*;
public class BlockingContrastDemo{
 public static void main(String[] args)throws Exception{
  BlockingDeque<String> q=new LinkedBlockingDeque<>(2);
  System.out.println("offerFirstA="+q.offerFirst("A"));
  System.out.println("offerLastB="+q.offerLast("B"));
  System.out.println("offerWhenFull="+q.offerLast("C"));
  System.out.println("remainingCapacity="+q.remainingCapacity());
  System.out.println("pollFirst="+q.pollFirst());
  System.out.println("pollLast="+q.pollLast());
  System.out.println("timedPollEmpty="+q.pollFirst(30,TimeUnit.MILLISECONDS));
  System.out.println("empty="+q.isEmpty());
 }
}
~~~

Compile and run:

~~~bash
javac -encoding UTF-8 --release 17 BlockingContrastDemo.java
java BlockingContrastDemo
~~~

Verified stdout:

~~~text
offerFirstA=true
offerLastB=true
offerWhenFull=false
remainingCapacity=0
pollFirst=A
pollLast=B
timedPollEmpty=null
empty=true
~~~

**Explanation:** `LinkedBlockingDeque` offers `putFirst`/`putLast` to wait when full and `takeFirst`/`takeLast` to wait when empty, plus timed `offer`/`poll`. `ConcurrentLinkedDeque` **lacks** these `BlockingDeque` operations. If you need to cap memory and avoid manual polling, pick a bounded `BlockingDeque` instead of assuming a linked deque applies backpressure automatically.

## 18. Example 14 — Limiting Pending Work With an External `Semaphore`

Even though `ConcurrentLinkedDeque` has no built-in capacity, an application can enforce its own **admission budget**. This demo uses two permits: only offering after acquiring a permit, releasing upon dequeue. If offering fails with an exception, the permit must be returned.

Create `SemaphoreBudgetDemo.java`:

~~~java
import java.util.*;
import java.util.concurrent.*;
public class SemaphoreBudgetDemo{
 static boolean offerLimited(
  ConcurrentLinkedDeque<String> q,Semaphore budget,String value){
  if(!budget.tryAcquire())return false;
  boolean published=false;
  try{q.offerLast(value);published=true;return true;}
  finally{if(!published)budget.release();}
 }
 static String pollRelease(ConcurrentLinkedDeque<String> q,Semaphore budget){
  String item=q.pollFirst();
  if(item!=null)budget.release();
  return item;
 }
 public static void main(String[] args){
  ConcurrentLinkedDeque<String> q=new ConcurrentLinkedDeque<>();
  Semaphore budget=new Semaphore(2);
  System.out.println("offerA="+offerLimited(q,budget,"A"));
  System.out.println("offerB="+offerLimited(q,budget,"B"));
  System.out.println("offerCWhileFull="+offerLimited(q,budget,"C"));
  System.out.println("queued="+new ArrayList<>(q));
  System.out.println("poll="+pollRelease(q,budget));
  System.out.println("offerCAfterPoll="+offerLimited(q,budget,"C"));
  System.out.println("remaining="+new ArrayList<>(q));
  System.out.println("permitsAvailable="+budget.availablePermits());
 }
}
~~~

Compile and run:

~~~bash
javac -encoding UTF-8 --release 17 SemaphoreBudgetDemo.java
java SemaphoreBudgetDemo
~~~

Verified stdout:

~~~text
offerA=true
offerB=true
offerCWhileFull=false
queued=[A, B]
poll=A
offerCAfterPoll=true
remaining=[B, C]
permitsAvailable=0
~~~

**Explanation:** The `Semaphore` enforces an application policy of at most two **items currently in the deque** provided **every producer/consumer goes through the wrapper**. It does not make `ConcurrentLinkedDeque` itself bounded or govern direct `offer` calls from bypassing code. It releases on **dequeue**, not after **processing finishes**; to cap both queued and in-flight jobs, move the release to processing completion.

## 19. Deep Dive Into Performance and Concurrency Characteristics

### 19.1. Non-Blocking Does Not Mean Zero CPU Cost

`ConcurrentLinkedDeque` uses a linked-node concurrent algorithm with JDK atomic operations, avoiding a single coarse lock around every `offer`/`poll`. Even so:

- Every insertion can allocate or link a node, adding allocation/GC pressure.
- Many threads contending on the same end can cause state-update attempts to collide and retry.
- Not every execution path using the deque is **wait-free**; never interpret "non-blocking collection" as a hard latency SLA for every call.
- When empty, `pollFirst()` returns `null` immediately; it **never sleeps/waits** for a producer.
- When producers outpace consumers over time, the deque can grow until the machine runs out of memory.
- Using both ends does not guarantee fairness among workers or job types.

### 19.2. Measuring Workloads Properly

When benchmarking producer/consumer performance:

1. Use realistic producer/consumer counts and identical workloads across implementations.
2. Measure empty-poll latency, backlog depth, item throughput/s, GC, CPU, and memory.
3. Distinguish fast `poll` calls returning `null` from workers *actually waiting for real work*; a tight loop spinning quickly can burn CPU without doing useful throughput.
4. Prepare inputs, threads, and startup outside the timed region when measuring steady-state throughput.
5. Warm up the JVM, run multiple iterations, and measure variance.
6. Test producer bursts, consumer bursts, single-end contention, and split two-ended access.
7. Never log inside hot loops; `System.out.println` creates contention and blocking I/O.
8. For reliable JVM microbenchmarks, use **OpenJDK JMH** and design worker groups that cannot self-deadlock.
9. Never claim the lock-free version is **always** faster than `LinkedBlockingDeque`; for workloads requiring blocking/backpressure, match semantics first.
10. For complex work-stealing queues, compare against dedicated schedulers/executors before hand-rolling one around a shared deque without clear justification.

See [OpenJDK JMH](https://github.com/openjdk/jmh). All outputs in this lesson are **functional verification**, not standardized benchmarks.

### 19.3. Why Is `size()` Unsuitable as a Quota?

The Javadoc states `size()` is **not O(1)**: it traverses elements (~**O(n)**) and can be inaccurate if the deque changes during traversal. For example:

~~~java
if (deque.size() < 1000) {
    deque.offerLast(job);
}
~~~

This is **concurrency-broken code** if used to enforce a quota: between `size()` and `offerLast()`, other threads can offer and push size past 1,000. Even the returned `size` itself can be a transient figure under concurrent updates.

If you need an exact limit on queued items, use `LinkedBlockingDeque(capacity)` or an independent admission-control protocol (like `Semaphore`), ensuring **every add/remove path** obeys it.

## 20. Distinguishing Iteration Consistency, Snapshots, and Transactions

### 20.1. What Is a Weakly Consistent Iterator?

When the deque is concurrently modified:

- `iterator()` and `descendingIterator()` continue traversing **without failing fast via `ConcurrentModificationException`**.
- They **do not lock** the deque and do not take an atomic snapshot at iterator creation time.
- They may or may not see elements added or removed concurrently, depending on timing.
- Never treat traversal results as proof that all observed elements existed simultaneously at **one exact instant**.
- `Iterator.remove()` is supported, subject to iterator protocol rules (never call before `next()`).
- `spliterator()` is weakly consistent, reporting `CONCURRENT`, `ORDERED`, and `NONNULL`, **not** `SIZED`.
- Parallel streams on the deque do not turn iterations into snapshots, nor guarantee speedups on small workloads.

### 20.2. Bulk Methods Are Non-Atomic

`addAll`, `removeIf`, `forEach`, and bulk-style traversals/removals **are not guaranteed to be atomic**. For instance, a thread running `forEach` while another runs `addAll` can observe **only part** of the newly added batch; never treat `addAll` as a transactional batch publish.

When consistent batch handling is required:

- Wrap the batch in a **single message object** rather than publishing multiple items individually.
- Enforce writer pause/quiescence before taking a snapshot.
- Use an application-level lock/protocol when multi-step atomicity is required.
- Use a queue/executor where ownership of each item transfers once, instead of iterating live data as a snapshot.

### 20.3. `toArray()` Does Not Provide Atomicity Under Concurrency

With no mutations, `toArray` returns an array of current elements. When threads add/remove concurrently, results can reflect different moments during traversal. Identify your requirement:

- If you only need an **approximate** display snapshot, it may suffice.
- If you need financial accuracy, auditing, or a single-instant invariant, enforce a phase/quiescence or explicit synchronization contract.
- If you need confirmation that all items are drained and producers are finished, use a dedicated completion signal like `CountDownLatch`/Futures.

## 21. Proper Producer–Consumer Handling

### 21.1. Termination Must Not Rely Solely on `isEmpty()`

Wrong:

~~~java
while (!deque.isEmpty()) {
    Object item = deque.pollFirst();
    if (item != null) {
        process(item);
    }
}
~~~

This is a **non-standalone snippet**. If the deque is briefly empty before a producer adds more items, the consumer exits prematurely. You must know **no more producers will submit** or have an explicit termination signal.

In the 1,200-item demo:

~~~text
Producers 1, 2, 3: signal completion via CountDownLatch(3)
Consumers 1, 2: pollFirst()
Consumers 3, 4: pollLast()

Consumer stops when:
  no item retrieved
  AND producersDone.getCount() == 0
  AND deque.isEmpty()

After all Future tasks complete:
  count == 1200
  unique IDs == 1200
  duplicates == 0
  deque empty
~~~

Checking `producersDone == 0` works because every producer counts down **only after finishing all offers**, with no other offer sources remaining. Keep in mind that this protocol fits **that exact test structure**: if an app has other offer sources, it does not suffice to prove all work is done.

### 21.2. Polling vs. Blocking Capability

If a consumer needs to wait when the deque is empty:

- `ConcurrentLinkedDeque.pollFirst()` returns `null` immediately.
- Consumers can retry with backoff/yield/park, provided CPU usage and shutdown signals are managed.
- If business logic calls for *waiting for work*, `BlockingDeque.takeFirst()/takeLast()` or timed `pollFirst(timeout)` is the natural choice.
- If backlog needs capping, use `LinkedBlockingDeque<>(capacity)`.
- If only single-ended FIFO without blocking is needed, consider `ConcurrentLinkedQueue` for simpler code.
- If all operations occur on a single thread, `ArrayDeque` is simpler and avoids concurrent overhead.

## 22. Comparing Similar Choices

| Structure | Double-ended? | Thread-safe? | Waits when empty? | Bounded? | When to choose |
| --- | --- | --- | --- | --- | --- |
| `ConcurrentLinkedDeque<E>` | Yes | Yes | No | No fixed capacity | Multiple threads, two-ended ops, nonblocking |
| `ConcurrentLinkedQueue<E>` | Single-ended | Yes | No | Unbounded | Multiple threads needing FIFO only |
| `LinkedBlockingDeque<E>` | Yes | Yes | Yes via `take/put` or timed APIs | Optional capacity constructor | Need backpressure, bounded buffer, waiting |
| `ArrayDeque<E>` | Yes | No | No | Resizes as needed | Single thread or external synchronization |

**Note:** `LinkedBlockingDeque()` without a capacity argument also defaults to a huge capacity, so in production when backpressure is needed, explicitly use `new LinkedBlockingDeque<>(limit)`. `ConcurrentLinkedDeque` has no `takeFirst()`, `putLast()`, or `remainingCapacity()`.

### 22.1. Appropriate Use Cases

- **Simple task pool:** producers `offerLast`; consumers `pollFirst`. Use a separate completion flag/latch.
- **Coarse priority:** certain tasks use `offerFirst` to be taken earlier by `pollFirst` consumers. No strict priority guarantee under multi-producer/consumer contention; for true priority, use `PriorityBlockingQueue` or a custom scheduler.
- **LIFO:** `push`/`pop` when newest items should be processed first.
- **Two-ended scavenging:** workers call `pollFirst` or `pollLast` per policy; verify fairness and correctness, and avoid confusing this with a complete work-stealing scheduler.
- **Window/history:** append new entries at one end and trim old ones at the other; if exact size limits under concurrency are required, add synchronization or an admission-control protocol.

## 23. Memory Consistency: Objects Are Safely Published

The Javadoc states: **actions in a thread prior to placing an object into a `ConcurrentLinkedDeque` happen-before actions subsequent to the access or removal of that element from the deque in another thread.**

Example:

~~~text
Producer thread:
  Job j = new Job()
  j.state = "READY"
  deque.offerLast(j)  -- publication

Consumer thread:
  Job j = deque.pollFirst()
  if j != null: read j.state
~~~

Through concurrent-collection publication, writes **before `offer`** are visible via happens-before to the consumer that retrieved the object. However, if after `offer` the producer keeps mutating `j.state` while the consumer reads/writes it, that requires another synchronization protocol; the deque does not synchronize **subsequent field mutations**.

Designing immutable/record payloads where possible reduces risk. Likewise, avoid sharing mutable references across workers without clear ownership.

## 24. Reliable Concurrency Testing

Test multiple failure scenarios:

1. Empty deque, single element, duplicate values.
2. `null` rejection, exceptions on `get`/`remove` when empty.
3. Repeated concurrent producer/consumer runs with unique IDs.
4. Verify `count == unique.size() == expected` and `duplicates == 0`.
5. Two consumers racing for the final element: one `poll` must return `null`.
6. Concurrent iterator alongside writer does not fail-fast; never assert a fixed snapshot list.
7. Check `size()` after writers/consumers finish, **never** reading a changing size as an invariant.
8. Use deterministic seeds/IDs for reproducibility.
9. Timeouts and exception propagation via `Future.get()`.
10. Confirm producer completion before allowing consumers to exit.
11. Bound memory when producers temporarily outrun consumers.
12. Measure throughput/latency under realistic workloads instead of extrapolating from one functional test.

**If a test fails intermittently:** investigate ownership, `producerDone` signaling, double-consume logic, shared mutable payloads, error handling, and quiescence. Never "fix a race" by adding an arbitrary `Thread.sleep`.

## 25. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Calling `offerLast(null)` | Throws `NullPointerException` | Use valid payload objects |
| Using `removeFirst()` in consumers without empty handling | Throws `NoSuchElementException` | Use `pollFirst()` and check `null` |
| Checking `isEmpty` then polling | Check-then-act race | Act on the result of **one `poll`** |
| Checking `peek` assuming item is reserved | Another thread can still take it | Only `poll` claims ownership |
| Stopping workers when deque is briefly empty | Drops work producers add next | Separate completion signal |
| Using `size()` to cap capacity | O(n), inaccurate under concurrency | `BlockingDeque(capacity)` / `Semaphore` protocol |
| Treating `addAll` as a transaction | Readers see partial batch | Wrap batch as one item or add synchronization |
| Treating iterator as a snapshot | Miscounts or misses/sees concurrent updates | Quiescence or clear snapshot semantics |
| Treating `toArray` as an atomic snapshot | May span multiple points in time | Barrier/lock/protocol per business needs |
| Skipping `Future.get()` | Worker errors go unreported to coordinator | Collect and inspect Futures |
| Unthrottled empty-polling loop | Burns CPU with zero items | `BlockingDeque` or backoff |
| No backlog limit | Heap/GC growth; OOME risk | Bounded queue / admission budget |
| Sharing unsynchronized `ArrayDeque` | Data race/corruption | `ConcurrentLinkedDeque` or synchronization |
| Calling `ConcurrentLinkedDeque` a fair queue | No strict scheduling fairness | Application/scheduler policy |
| Treating 2 ends as a full work-stealing scheduler | Lacks policy/ownership/task control | Use an appropriate executor/scheduler |
| Mutating shared payload after `offer` | Publication does not cover later writes | Immutable payload or extra sync |
| Benchmarking with `println` in hot loop | Severely distorts timing | JMH / isolated timing |
| Confusing unbounded with infinite RAM | No backpressure; OOME possible | Enforce backlog limits |
| Releasing permit before actual dequeue | Exceeds queue budget | Align admission + removal protocol |
| Forgetting permit release when `offer` throws | Permit leak stalling producers | `try/finally` as shown |

## 26. Production Code Review Checklist

**API and semantics**

- [ ] Are the right ends chosen (`first` vs. `last`)?
- [ ] Does FIFO/LIFO match business requirements?
- [ ] Are `poll/peek` vs. `remove/get` chosen properly for empty behavior?
- [ ] Are nulls prevented from entering the deque?
- [ ] Are `remove()` and `remove(Object)` clearly distinguished?
- [ ] Are `push/pop` not confused with `offerLast/pollFirst`?

**Concurrency**

- [ ] Is each job processed by only one consumer after a successful `poll`?
- [ ] Is check-then-act avoided before `poll`?
- [ ] Are `ProducersFinished`/shutdown signals explicit rather than relying solely on `isEmpty`?
- [ ] Does the payload itself have clear ownership and a memory-visibility contract?
- [ ] Are `size`/`toArray`/iterators avoided as transactional snapshots?
- [ ] Are bulk operations recognized as non-atomic?
- [ ] Are weakly consistent iterators interpreted accurately?
- [ ] Are exceptions and timeouts from concurrent workers handled?

**Performance and lifecycle**

- [ ] Are max backlog and memory budgets explicitly defined?
- [ ] If blocking/bounded semantics are needed, was `LinkedBlockingDeque` considered?
- [ ] Are tight spin loops avoided when empty?
- [ ] Are executors shut down/cleaned up with deadlines?
- [ ] Do benchmarks test realistic workloads and measure variance?
- [ ] Is spawning a new thread pool per item avoided?
- [ ] Is `size()` avoided as a hot-path counter?
- [ ] Is double-ended access chosen only when both ends are truly needed?

## 27. Self-Check Questions

**1. Which package/API does `ConcurrentLinkedDeque` belong to?** `java.util.concurrent`, introduced in Java 7 and still current.

**2. Is it double-ended?** Yes, first/head and last/tail.

**3. What does `pollLast()` return when empty?** `null`.

**4. What does `removeLast()` do when empty?** Throws `NoSuchElementException`.

**5. Can it store `null`?** No, throws `NullPointerException`.

**6. Which methods implement FIFO?** `offerLast` and `pollFirst`.

**7. Which methods implement LIFO?** `push` and `pop` at the head.

**8. Does `peekFirst` reserve the element?** No.

**9. Is `peekFirst` followed by `pollFirst` a transaction?** No.

**10. Why can `size()` be expensive?** It traverses nodes, not O(1).

**11. Under concurrent updates, is `size()` guaranteed to be an exact snapshot?** Not guaranteed.

**12. Is the iterator fail-fast via `ConcurrentModificationException`?** No; it is weakly consistent.

**13. Can the iterator remove the element just returned by `next`?** Yes, `Iterator.remove` is supported.

**14. Which flags does `spliterator` report?** `CONCURRENT`, `ORDERED`, and `NONNULL`; it does not report `SIZED`.

**15. Is `addAll` atomic with respect to a traversing thread?** Not guaranteed.

**16. Will `forEach` necessarily see the entire new batch during a concurrent `addAll`?** Not necessarily.

**17. Is `toArray` under concurrent updates an atomic snapshot?** No such guarantee.

**18. Does `ConcurrentLinkedDeque` have `takeFirst`?** No.

**19. What should you use to block when empty and bound capacity?** `LinkedBlockingDeque<>(capacity)`.

**20. If only concurrent FIFO is needed, what can you use?** `ConcurrentLinkedQueue`.

**21. If a single thread operates on both ends, what is simpler?** `ArrayDeque`.

**22. How do you signal no producers remain?** E.g., `CountDownLatch`/Future completion or an equivalent protocol.

**23. What should a multi-consumer test verify?** Count, uniqueness, zero duplicates, zero missing items, final emptiness.

**24. Are data fields written before `offer` guaranteed visible after consumer `poll`?** Yes, via happens-before upon accessing/removing the object from the deque.

**25. If a producer keeps mutating the payload after `offer`, is it automatically thread-safe?** No.

**26. What does `SemaphoreBudgetDemo` limit?** The number of elements inserted into the deque and not yet dequeued under that example's protocol.

**27. Does unbounded mean the JVM cannot run out of memory?** No.

**28. Can we claim two-ended access is always faster than single-ended?** No; benchmark your workload.

**29. Why does `poll` return `null` even when a producer is about to `offer`?** `poll` does not wait and reflects only that moment.

**30. Three principles to remember most?** **Choose first/last properly, handle `null` from `poll`, and use completion/backpressure protocols outside the deque when needed.**

## 28. Official Documentation and Further Reading

- [Oracle Java SE 26 — ConcurrentLinkedDeque](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/ConcurrentLinkedDeque.html): official specification on unbounded deque, two-ended operations, weakly consistent iterators, `size`, bulk atomicity, and memory consistency.
- [Oracle Java SE 17 — ConcurrentLinkedDeque](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/ConcurrentLinkedDeque.html): API matching the JDK 17 examples.
- [Oracle Java SE 7 — ConcurrentLinkedDeque](https://docs.oracle.com/javase/7/docs/api/java/util/concurrent/ConcurrentLinkedDeque.html): Java 7 API origin, not a substitute for current Javadocs.
- [Oracle Java SE 26 — Deque](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Deque.html): first/last method table and queue/stack equivalences.
- [Oracle Java SE 26 — Queue](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Queue.html): `offer`/`poll`/`peek` vs. `add`/`remove`/`element`.
- [Oracle Java SE 26 — Iterator](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Iterator.html): `next`/`remove` protocol.
- [Oracle Java SE 26 — Spliterator](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Spliterator.html): `CONCURRENT`/`ORDERED`/`NONNULL`/`SIZED` characteristics.
- [Oracle Java SE 26 — LinkedBlockingDeque](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/LinkedBlockingDeque.html): bounded capacity and blocking methods.
- [Oracle Java SE 26 — BlockingDeque](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/BlockingDeque.html): `take`/`put`/timed `offer`/`poll`.
- [Oracle Java SE 26 — ConcurrentLinkedQueue](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/ConcurrentLinkedQueue.html): single-ended concurrent FIFO.
- [Oracle Java SE 26 — ArrayDeque](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/ArrayDeque.html): non-thread-safe deque for single-threaded use.
- [Oracle Java SE 26 — ConcurrentHashMap](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/ConcurrentHashMap.html): `newKeySet()` for testing ID uniqueness.
- [Oracle Java SE 26 — CountDownLatch](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/CountDownLatch.html): producer completion signal.
- [Oracle Java SE 26 — Semaphore](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/Semaphore.html): admission permits when capping pending items.
- [Oracle Java SE 26 — ExecutorService](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/ExecutorService.html): submit/shutdown and task management.
- [Oracle Java SE 26 — Future](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/Future.html): `get(timeout)` and failure propagation.
- [Oracle Java SE 26 — LockSupport](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/locks/LockSupport.html): `parkNanos` in test polling.
- [OpenJDK JMH](https://github.com/openjdk/jmh): microbenchmarking with JVM warmup and repeated iterations.

**Summary:** `ConcurrentLinkedDeque` is the modern choice when **multiple threads need to insert/remove at both ends** without waiting under `BlockingDeque` semantics. `offerFirst`/`offerLast` insert, and `pollFirst`/`pollLast` retrieve or return `null` when empty. Although individual operations are concurrency-safe, **`peek → poll` is not atomic**, `size()` is O(n) and can drift during updates, iterators are weakly consistent, and bulk operations do not form transactions. Production deployments require **completion signaling, backpressure/memory budgets, payload ownership, and concurrency testing**; when blocking or bounded capacity is needed, choose `LinkedBlockingDeque` or another suitable protocol.