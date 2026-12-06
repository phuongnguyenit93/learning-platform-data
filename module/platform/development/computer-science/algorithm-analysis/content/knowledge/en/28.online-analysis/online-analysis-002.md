# Online decision-making and state storage limits as independent properties

An online algorithm receives data over time and must make decisions while knowing only the portion of the input that has already appeared. An offline algorithm is allowed to know the entire input before deciding. This is a distinction about **available information and the time of decision commitment**.

Data storage capability is a separate issue. A program can store the entire history, keep only a small state, or write data to external storage to read back later. An online algorithm can still store all data it has received; an offline algorithm can still be limited by RAM and have to process data in multiple passes on disk.

Therefore, one cannot deduce "online means little memory" or "offline means keeping all data in RAM". To analyze properly, two separate axes must be described: how far into the future the algorithm knows, and how the algorithm is allowed to store/re-read data.

This lesson belongs to the **Online Analysis** chapter of the **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS** module. The module analyzes correctness, time, and memory using asymptotic notation, loops, recurrence relations, amortized analysis, and probability; it also combines lower bounds, hardness, parallel algorithms, I/O cost, and empirical measurement to evaluate solutions by input scale.

## Learning objectives

After this lesson, you can:

- Distinguish online and offline algorithms by input information and decision timing.
- Distinguish storage capability, memory capacity, and data re-reading rights.
- Describe the four combinations of online/offline decision-making and full/limited storage.
- Analyze examples of ski rental, scheduling, stream processing, and external-memory sorting.
- Identify when buffering changes latency and decision properties.
- Compare algorithms by time, memory, I/O, and competitive ratio.

## 1. Two different questions

When designing algorithms for data arriving over time, two independent questions must be answered.

**The decision question:** at the moment it must act, does the algorithm know the future portion of the data? If it must commit before seeing the future, the problem is online. If the entire input is ready for planning beforehand, we have an offline model.

**The storage question:** how much data can the algorithm retain, for how long, and can it re-read old data? Memory can be unbounded in theoretical models, bounded in terms of n, or extended with files and external storage.

The two questions do not imply each other. A router can decide to forward a packet immediately upon arrival while simultaneously writing every packet to a log. A sorting program can know the entire input file yet have only small RAM, so it must create runs on disk and merge them in multiple passes.

### 1.1. Online is a limit on information and commitment

Suppose the input is a sequence:

~~~text
x_1, x_2, ..., x_n
~~~

When processing x_t, an online algorithm may only rely on the received prefix:

~~~text
x_1, x_2, ..., x_t
~~~

and the internal state it has maintained. It must not use x_(t+1), ..., x_n if those elements have not yet been revealed.

In many online problems, the decision at time t must be made immediately or before a deadline. For example, when a request arrives at a server, the system must accept, reject, or route the request before knowing the entire future load. A committed decision may not be revisable after seeing subsequent requests.

An algorithm can know the entire prefix, store that prefix, and still be online. Storing history does not provide information about the future.

### 1.2. Offline is the right to know the entire input

An offline algorithm is provided the entire sequence or has access to its complete description before making a plan. It can reorder processing, schedule globally, or choose the current decision based on future elements.

Offline does not necessarily mean all data must reside in RAM. Data can reside on disk or storage devices, and the algorithm reads it in passes. What matters is that information about the entire input is ready for the planning process.

### 1.3. Storage is a limit on resources

Data storage capability includes several aspects:

- **Capacity:** can keep O(1), O(log n), O(n), or a bounded number of bytes.
- **Retention duration:** keep data for the entire session or only in a most recent window.
- **Re-read capability:** old data can be accessed randomly, read sequentially in multiple passes, or viewed only once.
- **Storage location:** registers, RAM, cache, SSD, disk, or remote storage services.
- **Access cost:** storing on disk increases capacity but can make I/O a bottleneck.

Therefore, the statement "O(n) memory" must specify whether it counts RAM, auxiliary memory, external storage, or total storage capacity.

## 2. Four possible combinations

Two axes form four combinations. All four appear in real-world systems.

| Prior input knowledge | Data storage capability | Example |
| --- | --- | --- |
| Online | Can store much or all of the history | A service receiving requests, deciding immediately, and logging fully |
| Online | Memory-bounded | A router or streaming algorithm keeping only counters/summaries |
| Offline | Can store much data in RAM | Sorting an already-available array, dynamic programming on a memory-fitting table |
| Offline | Limited RAM, using external storage or multiple passes | External-memory sorting on a large file |

### 2.1. Online and able to store the entire history

A transaction processing system can receive each transaction, decide immediately to accept or reject it, and then write the transaction to a persistent log. When the t-th transaction appears, the system does not know future transactions; the decision is still online. The log helps with auditing, recovery, and later analysis, but does not turn the prior decision into an offline one.

If the system is allowed to look back at the recorded history to compute new state, it can leverage a lot of past data. That still does not allow predicting requests that have not yet arrived.

### 2.2. Online and memory-bounded

A network router can update per-flow counters, decide forwarding for each packet, and keep only a bounded-size state table. A streaming algorithm can also read data in one pass and keep a small summary instead of storing every element.

Here there are two simultaneous constraints: decisions or updates must follow arrival order, and stored state is bounded. However, these are two separate assumptions; changing one does not automatically change the other.

### 2.3. Offline and able to store all data

If an array already resides in RAM before the algorithm starts, the algorithm can inspect all elements, choose pivots, sort, or plan globally. This is an offline situation with sufficient storage capacity for the data.

Being able to read the entire data beforehand does not guarantee the algorithm is fast. Time complexity, auxiliary memory, and data structures still need to be analyzed.

### 2.4. Offline but limited RAM

A multi-terabyte file may already exist on an SSD before sorting. The algorithm knows the entire dataset and can plan processing, yet RAM is only large enough to hold a small portion. External-memory sorting divides the data into RAM-sized runs, writes them to disk, and then merges the runs in blocks.

This is offline regarding input information, yet limited in internal memory. An algorithm optimal in comparison count may not be optimal in block reads/writes; the I/O model needs to be considered separately.

## 3. Modeling the two axes accurately

To avoid ambiguity, describe an algorithm using two groups of assumptions.

### 3.1. Information model and decision timing

An online problem typically has:

- A sequence of requests or events arriving in order x_1, x_2, ... .
- The reveal time of each x_t.
- The set of allowed decisions at time t.
- The deadline by which to respond or commit the decision.
- Rules on whether old decisions are allowed to be revised.

An online algorithm A produces decision a_t based on prefix x_1,...,x_t and state S_t. It must not use unarrived requests. If decisions can be delayed until receiving an additional window of data, that window must be counted in the latency and information model.

An offline algorithm can optimize over the entire sequence x_1,...,x_n at once. The optimal offline result is often used as a benchmark to evaluate online algorithms, because it has the advantage of knowing the future in advance.

### 3.2. Storage and access model

It must be clearly stated whether the algorithm is allowed to:

- Keep every received element or keep only a compressed state.
- Re-read old data from RAM or from a file.
- Make one pass or multiple passes over the data.
- Access randomly or only read sequentially.
- Use bounded auxiliary memory or large storage capacity.

A model can restrict working memory to S(n) bits while still allowing all data to be written to disk. In that case, RAM may be O(S(n)), while auxiliary storage capacity is O(n) or larger. The two numbers describe two different resources.

### 3.3. Table of assumptions to include in reports

| Component | Question to answer | Example description |
| --- | --- | --- |
| Input reveal | Are future elements known? | Only arrived prefix is known |
| Decision timing | Must it commit immediately? | Accept/reject upon receiving request |
| Decision revision | Can old decisions be changed? | Cannot recall forwarded packet |
| RAM | What is the maximum state? | O(log n) bits or O(k) words |
| External storage | Can it write and re-read? | Log on SSD, multiple sequential passes |
| Number of passes | How many times is data read? | One pass or multiple passes |
| I/O cost | What is the transfer unit? | Block of B bytes |

Without stating these assumptions, two algorithms both called "online" might be compared under completely different memory limits.

## 4. Online does not mean streaming

The two concepts often appear together, but they are not synonymous.

**Online algorithms** emphasize that decisions must be made without knowing the future, often irreversibly. **Streaming algorithms** emphasize that data is processed as a stream with small memory and limited scan passes. A streaming algorithm might only update a summary and output a final result when the stream ends; it does not necessarily have to make an irrevocable optimization decision after every element.

Example of computing a sum:

~~~text
sum = 0
for each x in stream:
    sum = sum + x
return sum
~~~

The algorithm only keeps a sum variable, so state memory is small and it can process in one pass. It updates per element, yet it is not a typical example of an online problem with committed decisions like scheduling or ski rental. The final result is only output after the stream ends.

Conversely, an online scheduler may have to assign a job to a machine immediately when the job arrives. Even if the system stores a full log on disk, the machine-assignment decision still cannot use information about future jobs.

### 4.1. Streaming with bounded memory

A streaming algorithm is typically described by:

- Stream size n.
- Value domain size or number of distinct keys.
- Number of read passes p.
- Working memory S(n) bits.
- Allowed error if the algorithm is approximate.

For example, summing n integers with absolute value at most U can maintain a sum and a counter. Memory needed is O(log(nU)) bits for the sum and O(log n) bits for the element count, instead of storing O(n) numbers. If it is necessary to answer any query about the t-th element or reconstruct the entire input, a simple sum state is insufficient.

### 4.2. Logging does not turn streaming into offline

A log collector can both update statistics online and write every event to storage. The immediate update part still knows only the prefix. However, an analysis job running afterward can read the complete log and perform offline analysis. The same system can contain both stages with two different models.

Each task must be classified separately; do not attach a single online/offline label to the entire system if stages have different information rights and decision timings.

## 5. Online example: the ski rental problem

A person needs to use equipment for an unknown number of days T. Each day of renting costs 1 unit; buying the equipment costs B units, and after buying, renting is no longer needed. The algorithm must decide each day whether to continue renting or buy. It does not know T, the total number of usage days in the future.

If T is known in advance, the offline algorithm chooses the cheaper option:

~~~text
OPT(T) = min(T, B)
~~~

If T is less than B, renting for all T days is cheaper. If T is at least B, buying right from the start costs B.

### 5.1. An online strategy

A simple strategy is to rent up to near threshold B and then buy:

~~~text
rent_cost = 0
each day:
    if rent_cost < B - 1:
        rent for one day
        rent_cost += 1
    else:
        buy the device
        stop paying rent
~~~

If the usage season ends before the purchase day, the algorithm only pays rent and the total cost does not exceed OPT. If the season lasts until the purchase day, the algorithm has paid at most B-1 in rent and then pays B to buy, for a total cost of at most 2B-1. Since OPT in this case equals B, the algorithm's cost is less than 2B.

Thus the strategy has a competitive ratio of at most 2:

~~~text
ALG(T) <= 2 * OPT(T)
~~~

This is a guarantee for all T in the stated cost model. The algorithm only needs to keep the number of days rented or total rent cost, i.e., O(log B) bits to store the counter if B is represented in binary. It does not need to store the entire day-by-day history.

### 5.2. Why does storing the entire history not help know T?

The algorithm can record every rental day into a log. The log tells how many days were used in the past, but does not reveal whether the season will end tomorrow or last for many more months. The main limitation is the lack of future information, not the lack of space to store the past.

If the problem allows knowing a forecast of T in advance or has a reliable signal about the ending time, the information model changes. Simply increasing memory capacity without adding future information does not change the decision advantage.

## 6. Online example: scheduling and job admission

Suppose jobs arrive one by one. Each job j has processing time p_j, deadline d_j, and value v_j. The system must decide to accept or reject immediately when the job arrives, because the client needs an immediate response.

An online algorithm only knows the jobs that have arrived. It can keep the current schedule, the list of accepted jobs, and a full log on disk. However, when accepting a new job, it does not know whether a job with higher value will arrive afterward.

An offline algorithm knowing the entire set of jobs can select a subset and execution order to maximize value or the number of completed jobs. This is an ideal benchmark, though it may not be deployable in a system requiring immediate response.

### 6.1. Decisions and state storage

Online state may include:

- Jobs that have been accepted but not yet completed.
- Remaining free resources per time interval.
- Total committed value.
- Active deadlines and counters.

If only the current schedule is needed, information about completed jobs can be deleted. If auditing is needed, the system writes a full log. Both ways can keep the same online admission policy; they differ only in storage capability and recovery purposes.

### 6.2. Consequences of irrevocable commitment

If accepting a job occupies resources for a long interval, the algorithm may lose the ability to accept a better job arriving later. If canceling or moving old jobs is allowed, the problem becomes an online model with reoptimization capability (recourse); cancellation costs and the number of revisions must be included in the model.

One should not compare an online algorithm not allowed to cancel with an online algorithm allowed to revise decisions without clearly stating the different rights.

## 7. Evaluating online algorithms with competitive analysis

For online optimization problems, it is usually impossible to require the algorithm to always achieve the optimal solution for every prefix because it does not yet know the future. Instead, we compare the cost of the online algorithm with the cost of the optimal offline solution on the same input sequence.

For a minimization problem, let ALG(I) be the cost of the online algorithm on sequence I and OPT(I) be the optimal offline cost. The algorithm is c-competitive if there exists a non-negative constant β such that:

~~~text
ALG(I) <= c * OPT(I) + beta
~~~

for all valid input sequences I. If β = 0, the inequality does not need an additive constant. For maximization problems, the definition typically reverses the ratio or compares obtained values; the convention must be stated before computing.

The competitive ratio measures the loss due to not knowing the future in the chosen model. It does not measure memory. An algorithm can use O(n) memory and still have a good competitive ratio; another algorithm uses O(1) memory yet has a poor ratio. Both must be reported.

### 7.1. Adversaries creating hard inputs

One way to prove a lower bound on the competitive ratio is to construct an input sequence forcing the online algorithm to decide without knowing what comes next. The adversary can choose the next request based on the algorithm's prior behavior (adaptive adversary), or choose a fixed sequence in advance (oblivious adversary). The two adversary models have different strengths and must be clearly noted.

In the ski rental problem, if the algorithm buys too early, the adversary can end the season right afterward to make the purchase cost higher than renting. If the algorithm rents too long, the adversary can extend the season so rent exceeds the purchase price. A threshold-balancing rental strategy is a way to control both types of risk.

### 7.2. Randomized algorithms

An online algorithm can use randomness to choose decisions. In that case, expected cost is typically evaluated:

~~~text
E[ALG(I)] <= c * OPT(I) + beta
~~~

It must be stated clearly what random choices of the algorithm the expectation is taken over, and what the adversary is allowed to know about those choices. Randomization can improve the competitive ratio in some models, but does not by itself eliminate the lack of future information.

### 7.3. Competitive ratio does not replace resource analysis

A complete report can state simultaneously:

- Competitive ratio or cost bound relative to OPT.
- Processing time per request and total time.
- State memory in RAM.
- Volume of logs or externally stored data.
- Number of re-read passes and total I/O.
- Response latency, throughput, and scalability.

Two algorithms with the same competitive ratio can differ greatly in memory, I/O, or latency.

## 8. Offline with limited memory: external-memory data processing

An offline algorithm can know the entire input file yet not have enough RAM to load all data. This is a common situation when processing logs, transactions, scientific data, or large record sets.

### 8.1. External-memory sorting

Suppose there are N records, RAM holds M records, and one I/O transfers B records. One method of external-memory sorting consists of two phases:

1. Read chunks of at most M records into RAM, sort the chunk, and write it as a sorted run.
2. Merge multiple runs by blocks, keeping one buffer for each run being merged, and write the result to a new file.

The algorithm knows the entire input file before starting, so it is offline. Yet RAM is still limited to M; data is stored on disk and accessed in blocks. The important cost is the number of I/Os, not just the number of comparisons.

In the standard external-memory comparison sorting model, under typical conditions N >= M >= 2B, the number of I/Os is of order:

~~~text
Theta((N/B) * log_(M/B)(N/B))
~~~

The formula expresses the benefit of utilizing RAM to process in blocks. An algorithm reading records randomly one by one can incur much more I/O even if the number of CPU operations is low.

### 8.2. Why does offline not mean keeping everything in RAM?

Offline says that the algorithm has the right to know what data exists and can plan based on all the data. The data can still reside on SSD, disk, or distributed storage. The algorithm can sort indices, schedule read passes, and process piece by piece to respect RAM limits.

### 8.3. When multiple read passes are needed

An offline algorithm can scan a file multiple times. Each read pass can compute a statistic, build an index, or filter a subset of the data. The number of passes and total bytes transferred must be counted in the cost. If the file resides on slow storage, one extra scan pass can be more expensive than many operations in RAM.

## 9. Online with external storage and windowed processing

An online system is not forced to forget data. It can write events to a log, save periodic snapshots, and query history afterward. However, the decision at time t is still based only on data that has arrived and other valid information.

### 9.1. Logs and summary state

A common architecture separates two components:

- **Hot state:** counters, small indices, or data needed to answer requests immediately.
- **Persistent history:** full log for auditing, recovery, or offline analysis.

Hot state can be reconstructed by reading the log, but reconstruction costs I/O and time. If online decisions require low latency, the system typically updates hot state simultaneously with writing the log.

### 9.2. Buffering and finite lookahead

An algorithm can hold B requests in a buffer before processing. It is allowed to observe a small window instead of just a single newest request. This can help sort batches, coalesce I/O, or choose a better processing order.

Buffering creates three costs or limitations:

1. Buffer memory grows with B.
2. Latency increases because requests may have to wait for the batch to fill or for a timeout.
3. The algorithm only knows B requests in the window, not the entire future.

This model is often called online with lookahead or bounded buffer. If the algorithm waits until the entire input ends before deciding, it has shifted that decision part into an offline model.

### 9.3. Batching does not create future information by itself

Batching can improve locality and reduce I/O count by grouping nearby requests. However, it only optimizes within the scope of the observed batch. Requests arriving later are still unknown, and the system must balance batch efficiency against response deadlines.

## 10. Memory, time, and history retention capability

When an algorithm stores more data, it can answer additional query types or avoid recomputation. However, storing increases memory cost, I/O, and sometimes update time.

### 10.1. Storing the entire history

If there are n events, each event occupying s bytes, storing the entire history requires O(ns) bytes, excluding indices and metadata. The benefit is the ability to replay, audit, recompute statistics, and answer historical queries.

### 10.2. Storing only state

If the problem only needs a sum or count, a small state can be updated instead of keeping every event. For example, summing n integers of magnitude at most U requires roughly O(log(nU)) bits to store the sum, plus bits for the counter. However, this state is insufficient to recover the order or individual received elements.

### 10.3. Storing lossy summaries

Some streaming algorithms keep sketches, histograms, or representative samples to answer queries approximately. They save memory but can introduce error. When analyzing, one must state:

- Summary size in terms of n and error parameter ε.
- Probability guarantee if the algorithm is randomized.
- Types of queries the summary supports.
- Information that cannot be recovered from the summary.

One cannot conclude an algorithm "stores enough data" simply because it answers certain statistical queries. A summary can preserve one quantity while losing much other information.

### 10.4. Persistent storage and working memory

RAM, cache, SSD, and storage repositories have different durability, latency, and capacity. Writing logs to disk helps data survive after the process stops, but does not make the data as fast to access as state in RAM. Analysis should separate:

- Working memory needed to make decisions.
- History storage volume.
- I/O buffers and indices.
- Costs of synchronous writes, flushes, and re-reads.

## 11. When can an online problem be turned into offline?

Some systems can delay decisions or group requests to obtain more information. This can improve decision quality, yet changes service requirements.

Common approaches:

- **Batching:** waiting for a group of requests and then optimizing processing order within the group.
- **Buffering:** holding a window of requests to obtain finite lookahead.
- **Timers:** accumulating requests arriving within a time interval and then processing them together.
- **Forecast-based planning:** using future forecasts, though forecast error must be modeled.
- **Reoptimization:** allowing revision of old decisions at a cancellation or migration cost.

None of these automatically turns an unbounded stream into completely offline. Batching only provides information within the batch; forecasts are not certain future data; reoptimization adds costs and constraints.

### Example: coalescing write requests

A service writing each record immediately upon receipt can incur many small I/O operations. If 1,000 records are buffered and then written as a batch, throughput can increase thanks to sequential I/O. In return, the first record must wait for the other records or for the flush timeout. The system needs to choose the batch size and wait time according to latency requirements.

### Example: scheduling with lookahead

An online scheduler can look ahead at 5 jobs that have arrived in a buffer and choose a better processing order. It still does not know the sixth job that has not arrived. If the buffer is larger, quality can increase, yet RAM and latency also increase.

## 12. How to analyze an online algorithm and storage capability

Use the following procedure when reading a specification or designing a system:

1. **Identify the input stream:** which elements arrive, in what order, and whether it can arrive indefinitely.
2. **Identify information at decision time:** whether the algorithm knows a prefix, a lookahead window, or the entire input.
3. **Identify the deadline:** whether decisions must respond immediately, in a batch, or after the stream ends.
4. **Identify revision capability:** whether old decisions can be changed, canceled, or compensated.
5. **Measure state memory:** bits or words needed to keep in terms of n, number of keys, window size, and error.
6. **Identify external storage:** whether data is logged, re-read, accessed randomly, or scanned in multiple passes.
7. **Choose the cost model:** time, memory, I/O, latency, and throughput.
8. **Choose the benchmark:** offline OPT, lower bound, windowed optimal solution, or system SLA.
9. **Analyze worst-case and probability:** consider adversarial sequences, input distribution, and algorithm randomness.
10. **State trade-offs:** decision quality, memory, latency, storage cost, and recoverability.

### Short description template

~~~text
Information model: online / offline / lookahead-k
Decision deadline: immediate / batched / end-of-input
Revisions allowed: yes / no; revision cost = ...
Working memory: ... bits or words
Persistent storage: ... bytes; reread passes = ...
I/O model: sequential/random; block size = ...
Quality metric: competitive ratio / approximation / error
Time and latency: ...
~~~

This template helps readers know precisely under which assumptions the algorithm is being evaluated.

## 13. Cost analysis along both axes

An algorithm can have small processing time per element yet require memory that grows with the entire history. Another algorithm can keep very small state yet must re-read data or accept error. Therefore, a vector cost model should be constructed rather than writing only a single complexity.

### 13.1. Quantities to separate

Let n be the number of events or requests received, S(n) be working memory, D(n) be retained history volume, P be the number of re-read passes, and I(n) be total I/O data volume. A description can include:

~~~text
T(n) = total processing time
S(n) = peak working memory
D(n) = persistent data retained
P    = number of passes over stored input
I(n) = total bytes or blocks transferred
L    = response latency
~~~

The quantities cannot substitute for one another. Writing the entire history can make D(n) = O(n) while S(n) remains O(1) or O(log n) if the algorithm only updates a small state. Conversely, keeping a large index in RAM can increase S(n) even without storing a full log.

### 13.2. Example: event counting

Suppose we need to count the total number of arrived events:

~~~text
count = 0
for each event in stream:
    count += 1
~~~

If only the final result is needed, memory for the counter is O(log n) bits. If every event must be stored for auditing, storage capacity grows as O(n*s), where s is bytes per event. Both requirements can be satisfied simultaneously by updating count and writing event to the log.

If later it is necessary to answer "what field did event number 42,000 have?", the counter is insufficient; a log or an index structure allowing access must be kept. The subsequent query type determines the necessary storage capability, not the online label.

### 13.3. Example: sliding window

A system might only need the number of requests in the last 10 minutes. It does not need to keep infinite history; a time queue or interval buckets can be used to expire old data. Memory depends on the peak arrival rate within the window, not on the total number of events since system startup.

The algorithm still updates online as events arrive. Discarding old data is a storage decision based on query requirements; it does not make the algorithm offline.

## 14. Notes when using the competitive ratio

The competitive ratio suits online optimization problems, where the cost ALG and the optimal offline solution OPT can be determined on the same sequence. It is not a universal metric for every stream processor or every online service.

### 14.1. Cost must be defined

In the ski rental problem, cost is total rent and purchase price. In scheduling, cost can be total completion time, number of late jobs, or lost value. In caching, cost can be the number of cache misses or total page-load cost. Without defining cost, the statement "competitive ratio equals 2" has no clear meaning.

### 14.2. The same input sequence must be used

ALG(I) and OPT(I) must be evaluated on the same sequence I. OPT is allowed to know all of I before deciding, while ALG only sees the prefix. One must not compare ALG on one workload against OPT on a different workload and call that ratio a competitive ratio.

### 14.3. The case where OPT equals 0

If OPT(I) can equal 0, the ratio ALG(I)/OPT(I) is undefined. In that case, the form with an additive constant is typically used:

~~~text
ALG(I) <= c * OPT(I) + beta
~~~

or the input domain is restricted so OPT is always positive. The convention must be stated in the theorem.

### 14.4. Randomized competitive analysis

For randomized algorithms, one must distinguish an oblivious adversary that chooses the input sequence in advance from an adaptive adversary that can react to the algorithm's behavior. Expected guarantees under these two models can differ. It must be clearly stated what randomness the expectation is taken over and what the adversary is allowed to observe.

## 15. Common mistakes

- **Equating online with small memory:** online only limits future information and decision timing; it can still store the entire past.
- **Equating offline with keeping everything in RAM:** offline can read a pre-known file in multiple passes with limited RAM.
- **Treating every streaming algorithm as online optimization:** a streaming algorithm might only update a summary and return a final result, without committing decisions for each element.
- **Claiming logging makes decisions offline:** logs only store the past; they do not reveal the future.
- **Ignoring deadlines:** if the algorithm delays decisions to batch, latency and buffer size must be counted.
- **Failing to state decision revision rights:** allowing cancellation or movement of old decisions changes the online model.
- **Reporting only the competitive ratio:** ignoring memory, I/O, latency, and throughput.
- **Comparing with OPT on different inputs:** ALG and OPT must run on the same request sequence.
- **Failing to state the adversary:** deterministic and randomized online algorithms may be evaluated under different adversary models.
- **Confusing RAM with persistent storage:** log capacity on disk does not equate to working memory ready for immediate decisions.

## 16. Self-check exercises

### Exercise 1: Two-axis classification

A service receives requests, decides acceptance immediately, and simultaneously logs every request to SSD. Which combination does the service belong to? Why?

**Answer hint:** online and capable of storing full history. Decisions rely only on arrived requests; logging does not reveal the future.

### Exercise 2: Offline but small RAM

A file is already available on disk. A program sorts the file by splitting it into RAM-sized runs and then merging in multiple passes. Is this online or offline? Which resources are limited?

**Answer hint:** offline because the entire file is ready before planning. RAM is limited; external storage capacity and I/O count are the important resources.

### Exercise 3: Online or streaming?

A program reads a stream of numbers, maintains a sum and count, and prints the average when the stream ends. Does it need to store the entire history? Is it an online optimization problem?

**Answer hint:** it does not need to store the entire history; it only keeps the sum and counter. This is a one-pass streaming algorithm. It updates over the stream, yet is not a typical example of irrevocable optimal decision-making.

### Exercise 4: Competitive ratio of ski rental

Purchase price B = 20, daily rent equals 1. Strategy: rent for 19 days and then buy if still needed. If the season lasts 25 days, what are the costs of the algorithm and OPT?

**Answer hint:** the algorithm pays 19 in rent and 20 to buy, totaling 39. OPT knows in advance the season is longer than 20 days, so it buys immediately, costing 20. Ratio 39/20 = 1.95, less than 2.

### Exercise 5: Memory and logs

A counter processes n events, each s bytes. If only count is kept, how does state memory grow? If every event is written to a log, how does storage capacity grow?

**Answer hint:** count needs O(log n) bits (assuming the counter represents n); the log needs O(ns) bytes, excluding metadata and indices. Both resources can coexist.

### Exercise 6: Buffering

A system holds up to 100 requests before batch processing. Does it become completely offline? Name two costs of the buffer.

**Answer hint:** no; it only has finite lookahead within the batch, and future requests outside the batch remain unknown. The buffer uses memory and increases batch waiting latency.

## Conclusion

Online decision-making and data storage capability are two independent properties. Online describes what prefix the algorithm knows when it must act and whether it must commit before seeing the future. Offline describes the right to know the entire input for planning. Storage describes capacity, retention duration, re-read capability, and data access cost.

Therefore, an online system can write the entire history to a log; an offline algorithm can be RAM-limited and use multiple disk I/O passes. Streaming often combines stream processing with small memory, yet does not mean every decision of it is an irrevocable online decision.

When analyzing, state separately the information model, decision deadline, decision revision rights, working memory, external storage, number of passes, and I/O cost. For online optimization problems, the competitive ratio can be used to compare against offline OPT on the same input; at the same time, time, memory, latency, and history retention capability must still be reported. Only when the two axes are described separately will conclusions about the algorithm be accurate and applicable to real systems.
