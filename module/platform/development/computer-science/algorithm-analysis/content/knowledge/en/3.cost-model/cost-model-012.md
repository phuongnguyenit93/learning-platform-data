# Choosing a model for the analysis goal and stating assumptions explicitly

A conclusion such as "the algorithm runs in \(O(n\log n)\)" is meaningful only when readers know what we are counting and how the computer is assumed to operate. An algorithm can be evaluated by comparison count, machine-word operations, bit operations, data block transfers, total processor work, or time measured on a specific system. Each perspective answers a different question.

A **computational model** specifies which operations the algorithm is allowed to perform and how data is represented. A **cost model** specifies how each operation or resource type is accounted for. Choosing the right model aligns analysis results with the goal; stating assumptions completely allows others to verify, reuse, and compare results.

This lesson belongs to the **Cost Models** chapter of the algorithm analysis module. Its content places model selection in a broader context: evaluating correctness, time, memory, asymptotic growth, probability, amortization, lower bounds, I/O, parallel processing, and empirical measurement.

## 1. Learning objectives

After this lesson, you can:

- Distinguish computational model, cost model, measured quantity, and input size.
- Choose a model matching the analysis question and data characteristics.
- Identify primitive operations, cost units, numeric representation, and memory assumptions.
- Know when to use the RAM model, bit-cost model, word RAM, I/O model, parallel model, or empirical measurement.
- Distinguish worst-case time, average time under an input distribution, expected time, and amortized cost.
- Present multiple input parameters and multiple resource types without arbitrarily conflating them.
- Write verifiable conclusions by clearly stating the model, assumptions, scope, and limitations.

## 2. The model is part of an analysis statement

An algorithm does not carry a single fixed time value on its own. Cost depends on input, representation, operation set, abstracted hardware, and the quantity we wish to measure.

An analysis statement can be described using the following components:

1. **Problem and algorithm:** what task must the algorithm solve, with what correctness requirements?
2. **Input family:** what data is allowed to appear, and which parameters measure size?
3. **Data representation:** how many bits for integers, adjacency list or adjacency matrix for graphs, what encoding for strings?
4. **Computational model:** RAM, word RAM, bit model, I/O model, or parallel model?
5. **Cost rules:** how much do a comparison, an addition, reading a word, or transferring a block cost?
6. **Measured resource:** time, memory, operation count, I/O count, work, span, or another quantity?
7. **Guarantee type:** worst-case, best-case, average over distribution, expected, or amortized?
8. **Scope of conclusion:** for what sizes, assumptions, and limits does the result hold?

We can express the cost of a run on input \(x\) as:

\[
C(x)=\sum_{j=1}^{k(x)}c(op_j,\ state_j),
\]

where \(op_j\) is the \(j\)-th operation, \(state_j\) is the relevant state when the operation occurs, and \(c\) is the cost function specified by the model. In a unit-cost model, \(c=1\) for each primitive operation. In other models, cost can depend on operand length, number of words processed, or number of data blocks transferred.

Therefore, an \(O(n)\) result is incomplete without knowing what \(n\) is and by what rule each step is counted. Operation count may be linear in element count yet nonlinear in total bits, disk transfers, or actual running time.

## 3. Starting from the question to answer

Do not pick a model just because it is familiar. Start by identifying the goal.

| Analysis goal | Main question | Usually suitable model or metric |
|---|---|---|
| Comparing general algorithm structure | How does operation count grow with input? | RAM or word RAM |
| Processing large or exact integers | How does cost depend on bit count? | Bit-cost model |
| Comparison-based sorting or searching | How many comparisons are needed? | Comparison model |
| Data larger than main memory | How many block reads/writes are needed? | I/O or external-memory model |
| Exploiting multiple cores or processors | How large are total work and dependency path? | Parallel model, work, and span |
| Data structure with infrequent costly operations | What is the total cost of the operation sequence? | Amortized analysis |
| Algorithm with random choices | What is the expected cost or exceedance probability? | Probabilistic model |
| Comparing real-machine implementations | How fast does the program run in the target environment? | Benchmarking and empirical measurement |

A model may fit a theoretical question yet be insufficient for deployment decisions. Conversely, measurements on a specific machine are useful for engineers yet do not by themselves prove an asymptotic bound for all inputs.

## 4. Determining input size accurately

Choosing a model without defining input size easily leads to wrong conclusions. Size is not always merely the number of elements.

### 4.1. Single parameter or multiple parameters

For an array of \(n\) elements, \(n\) is usually the natural parameter. For graphs, two important parameters are:

- \(V\): number of vertices.
- \(E\): number of edges.

If using an adjacency list, traversing all vertices and edges typically needs \(O(V+E)\) operations. If using an adjacency matrix, scanning all cells may need \(O(V^2)\). Writing only \(O(n)\) hides the data structure and relationship between the two parameters.

For an \(r\times c\) matrix, keep both row count \(r\) and column count \(c\) when they can vary independently. For an algorithm handling \(m\) queries on data of \(n\) elements, total cost may depend on both \(n\) and \(m\).

Do not replace multiple parameters with a single symbol if doing so loses information. Use a single composite parameter only when the relationship among parameters has been stated clearly.

### 4.2. Element count and bit count

Consider an integer \(N\). Its binary representation length is:

\[
b=\lfloor\log_2 N\rfloor+1
\]

for \(N>0\). An algorithm may execute a number of operations proportional to element count, yet each operation on a large integer takes time depending on \(b\).

For example, adding \(n\) integers, each at most \(b\) bits, in a machine-word model can take \(O(n)\) additions if each number fits in one word. In the bit model, reading and adding numbers of length \(b\) bits can take \(O(nb)\) bit operations under a simple bound; the length of the intermediate sum must also be considered.

For text, character count and byte count can differ due to encoding. For compressed data, file size and decompressed size also differ. One must use the exact quantity the algorithm actually processes.

### 4.3. Input family and data constraints

Besides size, state properties that can affect cost:

- Whether data is sorted or in arbitrary order.
- Whether the graph is sparse or dense.
- Whether integers lie in a small range or have arbitrary length.
- Whether strings use characters from a fixed alphabet or multi-byte Unicode encoding.
- Whether data has duplicates or all keys are distinct.
- Whether query sets are uniformly distributed or concentrated on one data region.

These traits can alter actual operation counts, best cases, expectations, or cache effectiveness. If a result holds only for a specific input family, describe that family.

## 5. Defining primitive operations and cost calculation

After specifying the input, state which operation is treated as one unit. Several common choices:

- **Comparison count:** suitable when restricting information the algorithm acquires to comparisons.
- **Machine-word operation count:** suitable when data fits in words and word operations are treated as constant.
- **Bit operation count:** suitable when representation length is an important factor.
- **Memory access count:** useful when studying read/write traffic.
- **I/O block transfer count:** suitable for out-of-memory data.
- **Work and span:** suitable for parallel algorithms.
- **Wall-clock time:** suitable when measuring an implementation in a defined environment.

Not all operations cost the same. In a more detailed model, we can use weighted cost:

\[
C=\alpha N_{\mathrm{read}}
+\beta N_{\mathrm{write}}
+\gamma N_{\mathrm{compare}}
+\delta N_{\mathrm{arith}},
\]

where \(N_{\mathrm{read}}\), \(N_{\mathrm{write}}\), \(N_{\mathrm{compare}}\), and \(N_{\mathrm{arith}}\) are the counts of each operation type; coefficients represent relative costs under the model.

If all coefficients are positive constants independent of \(n\), changing weights usually does not change the asymptotic order of the sum of a fixed set of operation types. However, weights can strongly affect actual time and implementation choices. If operation cost depends on operand size or data location, one cannot simply treat every weight as constant.

### 5.1. Example: finding an element in an array

If the element's index is known, reading \(A[i]\) is a single access by address. In RAM or word RAM, that operation costs \(O(1)\) under assumptions of valid address and element fitting in a word.

If value \(x\) must be found in an unsorted array, linear search may have to read \(n\) elements. Worst-case time is \(\Theta(n)\) comparisons and element reads.

The two tasks both use arrays and RAM access, yet have different operation counts. The model does not replace identifying what the algorithm executes.

## 6. Choosing among RAM, word RAM, and bit-cost models

These three views frequently appear in sequential analysis, yet carry different assumptions.

### 6.1. Unit-cost RAM

The unit-cost RAM model treats each primitive operation on valid operands as having constant cost. It is useful when focusing on abstract operation counts and data can be viewed as machine values.

When using this model, state which operations are counted as constant. Do not implicitly assume an operation on arbitrarily long integers also has constant cost.

### 6.2. Word RAM

Word RAM divides memory into words, each of \(w\) bits. Operations defined on one word or a fixed number of words are typically counted as \(O(1)\). This model fits many algorithms handling machine integers, indices, pointers, and bitwise operations.

State the relationship between \(w\) and input size. For instance, if \(w=\Theta(\log n)\), one word can hold addresses of \(O(n^c)\) memory cells for a suitable constant \(c\). If data exceeds one word, the number of words to process must be counted.

### 6.3. Bit-cost model

The bit model counts cost by the number of bits to read, write, or process. This is the right choice when numbers can be arbitrarily large, when representation length varies with input, or when exact arithmetic is part of the requirement.

For example, adding two \(b\)-bit numbers using the basic binary algorithm takes \(O(b)\) bit operations. Multiplying two \(b\)-bit numbers using schoolbook multiplication takes \(O(b^2)\) bit operations. If the problem requires exact arithmetic on very large numbers, the bit model usually describes cost more closely than the unit-cost model.

### 6.4. Example: choosing a model for big-number calculation

Suppose we need to add \(n\) integers of at most \(b\) bits.

| Question | Assumption | How to report |
|---|---|---|
| Machine-word addition count | Each number fits in one word, word addition has constant cost | \(O(n)\) word additions |
| Cost of processing binary representation | Each operand has at most \(b\) bits | Simple bound \(O(nb)\) bit operations, plus considering intermediate sum length |
| Time on a specific machine | Numeric type, compiler, and CPU specified | Benchmark with data of recorded bit length |

A conclusion stating only "\(O(n)\)" without saying whether additions occur on machine words or long integers can easily cause misunderstanding.

## 7. Choosing models for memory, cache, and I/O

CPU time is not always the dominant resource. When data is large or memory access patterns strongly impact performance, choose an appropriate model.

### 7.1. Auxiliary space and peak space

If the question is how much extra space the algorithm needs, distinguish:

- Input space: region holding initial data.
- Auxiliary space: extra memory beyond input.
- Peak space: maximum simultaneous memory during execution.
- Total allocation: total size of memory regions allocated throughout the entire run, including freed regions.

Also choose units: bits, bytes, machine words, or memory cells. When reporting \(O(1)\) auxiliary space, clarify whether recursion stack and buffers are included.

### 7.2. Cache model

Basic RAM treats every memory cell access as having equal cost. On a real machine, cache keeps recently used data blocks. Algorithms accessing sequentially usually exploit locality better than algorithms accessing scattered locations.

To compare two matrix traversal orders, one may need to consider row/column order, cache line size, and cache miss counts. In that case, a cache model or controlled empirical measurement fits better than counting only additions.

### 7.3. I/O model

For data larger than main memory, an I/O model typically uses two parameters:

- \(M\): internal memory capacity, measured in elements or words.
- \(B\): number of elements or words transferred in one block.

Cost is measured by the number of block reads or writes between external memory and internal memory. Sequentially scanning \(n\) contiguously laid-out elements usually requires \(\Theta(1+n/B)\) block transfers, when memory and block-reading assumptions hold.

This model helps distinguish CPU-intensive algorithms from algorithms requiring many storage accesses. If a system is I/O-bound, reducing block transfers can matter more than eliminating a few arithmetic operations.

## 8. Choosing models for parallel algorithms

Sequential RAM counts a single sequence of operations on one processor. When there are multiple processors, additional quantities are needed:

- **Work \(W(n)\):** total number of operations across all processes or processors.
- **Span \(S(n)\):** length of the longest dependency path in the computation graph.
- **Processor count \(P\):** level of available parallel resources.
- **Communication and synchronization cost:** time or operations needed to exchange data and coordinate.

In an ideal scheduling model, parallel time cannot be smaller than:

\[
T_P(n)\ge \max\left(\frac{W(n)}{P},S(n)\right).
\]

Under appropriate scheduling assumptions, the work-span theorem provides an upper bound commonly written as:

\[
T_P(n)=O\left(\frac{W(n)}{P}+S(n)\right).
\]

These formulas do not fully account for communication, memory contention, synchronization, and startup costs. If those factors matter, the model must add them or combine with empirical measurement.

An algorithm with low work yet large span may not speed up well as processor count increases. Therefore, reporting only sequential operation count is insufficient to assess parallelizability.

## 9. Choosing probabilistic and amortized models

Not every form of averaging has the same meaning.

### 9.1. Average over input distribution

For deterministic algorithms, average time depends on the input distribution. If \(X_n\) is a random input drawn from distribution \(D_n\), one can consider:

\[
\mathbb{E}_{X_n\sim D_n}[T(X_n)].
\]

Distribution \(D_n\) must be stated. Assuming uniformly distributed data, a real distribution collected from users, or a specific probabilistic model can lead to different results.

### 9.2. Expectation over random choices of the algorithm

If an algorithm chooses pivots or samples randomly itself, holding the input fixed can still yield runs with different costs. Then expectation must be taken over the algorithm's random choices:

\[
\mathbb{E}_{R}[T(x,R)].
\]

An expected result does not guarantee every run costs near the mean. If high-probability guarantees or exceedance bounds are needed, analyze the distribution or tail bounds further.

### 9.3. Amortized analysis

Amortized analysis bounds the total cost of a valid sequence of operations. It requires no probabilistic assumptions. An individual operation can be expensive, yet the total cost of \(m\) operations can be proved \(O(m)\), yielding \(O(1)\) amortized cost per operation.

When choosing a model, ask: do you want an average under probability, or do you want to prove a total-cost bound for every sequence of operations? Those two goals differ.

## 10. Combining theoretical analysis with empirical measurement

Theoretical analysis and benchmarking complement each other. Theoretical analysis explains growth under a chosen model. Benchmarking shows how a specific implementation behaves on specific hardware, data, and environment.

### 10.1. Questions a benchmark must answer

Before measuring, specify:

- Which program and source code version are measured?
- Where is input data generated or obtained from?
- What are data size, distribution, and structure?
- Are we measuring CPU time, wall-clock time, peak memory, or I/O counts?
- Are file reading, input parsing, memory allocation, and result writing included?
- What are the hardware environment, operating system, compiler, and optimization flags?
- What are the iteration count and result aggregation method?

Do not vary multiple factors simultaneously if the goal is identifying the cause of a performance difference.

### 10.2. Designing repeatable measurements

A practical measurement procedure may include:

1. Define the set of sizes and data types to test beforehand.
2. Generate data conforming to the stated input family.
3. Run a warm-up step if the environment has JIT, cache, or initialization state affecting the first run.
4. Measure multiple times under the same conditions, recording raw data.
5. Report median or suitable percentiles; if needed, also report mean and spread.
6. Separate initialization, data loading, and processing times if they answer different questions.
7. Record machine configuration, software versions, and compilation settings.

A reliable benchmark avoids drawing conclusions from a single run. When measured durations are very short, noise from the operating system, background processes, and clock resolution can dominate the result.

### 10.3. Why benchmarks do not replace proofs

A benchmark observes only finitely many inputs and one specific environment. It does not prove an algorithm has an \(O(n\log n)\) bound for all inputs, nor does it prove no worse case exists.

Conversely, a theoretical bound may not accurately predict speed on small data due to constant factors, allocation overhead, cache, or implementation details. Good practice uses analysis to understand growth mechanisms and empirical measurement to evaluate implementations in the target context.

## 11. Comprehensive example: choosing models for a sorting algorithm

Suppose we need to sort \(n\) elements. The same task can be analyzed under multiple goals:

| Goal | Must state | Reportable result |
|---|---|---|
| Information limit via comparisons | Keys inspected only by comparison; distinct keys if using standard lower bound | Comparison count and lower bound in comparison model |
| Sequential time analysis | RAM or word RAM; cost of word reads, writes, comparisons, and operations | Operation count and time complexity |
| Sorting integers with bounded key range | Value domain, key bit count, machine-word operation set | Cost in terms of element count and key-domain size |
| Sorting files larger than memory | Memory capacity \(M\), block size \(B\), block transfer method | Number of I/O operations |
| Sorting on multiple cores | Work, span, processor count, and communication cost | Parallel time bound and speedup |
| Choosing a library for an application | Data distribution, hardware, compiler, memory, and measurements | Repeatable benchmark |

One cannot directly compare one algorithm's comparison count against another algorithm's I/O count as if they shared the same unit. Nor can one use the comparison-model lower bound to assert that an algorithm using special integer operations cannot be faster.

Each model should be viewed as a conditional perspective. When conditions differ, state conclusions separately instead of merging them into a single number.

## 12. Assumption-disclosure template

An analysis report should help readers reconstruct the counting. The following template can be used, omitting irrelevant items:

~~~text
Bài toán:
Thuật toán và yêu cầu đúng đắn:

Họ đầu vào:
- Tham số kích thước:
- Ràng buộc hoặc phân phối dữ liệu:
- Cách biểu diễn dữ liệu:

Mô hình tính toán:
- RAM / word RAM / chi phí bit / I/O / song song / mô hình khác:
- Kích thước từ hoặc dung lượng bộ nhớ nếu có:

Mô hình chi phí:
- Các thao tác được tính là cơ bản:
- Chi phí của thao tác có phụ thuộc kích thước toán hạng hay không:
- Đơn vị đo:

Tài nguyên:
- Thời gian / bộ nhớ / số phép toán / I/O / work / span:

Loại bảo đảm:
- Tốt nhất / xấu nhất / trung bình / kỳ vọng / khấu hao:

Kết quả:
- Cận tiệm cận:
- Điều kiện áp dụng:

Đo thực nghiệm (nếu có):
- Phần cứng và phần mềm:
- Dữ liệu và số lần chạy:
- Cách tổng hợp số đo:

Giới hạn:
- Những chi phí hoặc trường hợp chưa được mô hình hóa:
~~~

This template is not a mandatory formal procedure for every problem. The goal is exposing assumptions that can affect conclusions. A short statement can still be complete if it states the essential information.

## 13. Common pitfalls when choosing a model

- **Choosing a model before defining the goal.** Ask whether you want to bound comparisons, CPU time, I/O, or real-world time.
- **Using a single size parameter for multi-dimensional data.** Graphs, matrices, and query sequences may need multiple independent parameters.
- **Equating element count with bit count.** Large integers and encoded text have costs depending on representation length.
- **Not stating the primitive operation set.** A time conclusion must state how addition, comparison, memory access, or special operations are counted.
- **Treating all memory accesses as having equal actual cost.** Basic RAM ignores cache and locality; when they matter, use another model or measurement.
- **Using RAM for out-of-memory data while ignoring I/O.** Few CPU operations do not imply few block transfers.
- **Using work alone to conclude parallel time.** Span, processor count, and communication must also be considered.
- **Calling amortized cost expected cost.** Amortized is a total bound over an operation sequence; expected requires a probability distribution.
- **Reporting average time without stating the distribution.** The input distribution defines the meaning of an average result.
- **Using benchmarks to claim bounds for all inputs.** Finite measurements do not replace theoretical proofs.
- **Comparing results from different models as the same unit.** Convert or report separately by resource.
- **Hiding favorable assumptions.** If a result needs distinct keys, integers fitting in one word, or memory sufficient to hold all data, state that condition explicitly.

## 14. Self-check exercises

### Exercise 1: Choosing input size

An algorithm processes \(n\) integers, each at most \(b\) bits. When should results be reported in terms of \(n\), and when should \(b\) be added?

**Solution.** If the goal is machine-word operations and each number fits in one word, one can report in terms of \(n\) together with the word-size assumption. If arithmetic cost depends on representation length, add \(b\) or total input bits. Do not omit \(b\) when it can grow independently of \(n\).

### Exercise 2: Choosing a model for a graph

An algorithm traverses a sparse graph with \(V\) vertices and \(E\) edges. Data resides in main memory. Which parameters should be kept and which model is a reasonable starting point?

**Solution.** Keep \(V\) and \(E\) separately, because they can vary independently. If represented by an adjacency list and counting vertex reads, writes, and marking in RAM, we can analyze \(O(V+E)\) time. If the graph resides on disk or access is non-sequential, add an I/O or cache model.

### Exercise 3: Choosing between expected and amortized

A data structure occasionally has an operation that must resize an array. We want to prove that every sequence of \(m\) operations has total cost \(O(m)\). Which model should be used?

**Solution.** Use amortized analysis, such as the aggregate, accounting, or potential method. No probability distribution is needed because the conclusion applies to every valid sequence of operations under the assumptions.

### Exercise 4: Choosing a model for a large file

A file has \(n\) records, larger than main memory. An algorithm scans the file in one pass using blocks of size \(B\). Which quantity should be counted?

**Solution.** Use the I/O model, in which one block read or write is one operation. With sequential access and assuming memory suffices to handle a block, the read count has order \(\Theta(1+n/B)\). RAM operation counts can still be useful yet do not fully describe data transfer cost.

### Exercise 5: Reading a conclusion

A report writes: "The algorithm takes \(O(n\log n)\) time and runs faster than another algorithm in testing." What information needs to be added to evaluate the conclusion?

**Solution.** It must state what \(n\) measures, the model and primitive operations, the case or input distribution of the \(O(n\log n)\) bound, and the measured resource. For testing, state data, sizes, hardware, software, run counts, result aggregation, and measurement scope. Theoretical bounds and benchmark results should be presented as two distinct kinds of evidence.

## 15. Conclusion

Choosing a model means choosing how to formulate a question about cost precisely. RAM and word RAM fit many sequential analyses; the bit model is necessary when operand length matters; the I/O model fits out-of-memory data; parallel models need work, span, and communication cost; probability and amortization answer different questions about average cost and operation sequences. Benchmarks reveal how a specific implementation behaves in the measured environment.

A verifiable conclusion must state input size, data representation, primitive operations, cost units, resources, guarantee type, and applicability conditions. When assumptions are disclosed clearly, readers can understand what the result guarantees, compare it fairly against other results, and recognize when a supplementary model is needed.
