# Optimal substructure and reasoning for dynamic programming

Dynamic programming is an algorithm design method that describes a large problem through subproblems, stores the results of those subproblems, and combines them to construct a solution. The basis for doing this is **optimal substructure**: an optimal solution to the problem must be constructible from optimal solutions to appropriately defined subproblems. However, merely noticing a few subproblems is not enough. We must also define a state containing sufficient information, construct the right transition formula, specify base cases, and prove that the formula truly produces an optimal result.

This lesson belongs to the chapter **Specification and Correctness** of the module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**. The module studies how to analyze the correctness, time, and memory of algorithms using asymptotic notation, loop analysis, recurrence relations, amortized analysis, and probability. Evaluation also combines lower bounds, problem hardness, parallel algorithms, I/O costs, and empirical measurement. For dynamic programming, reasoning about optimal substructure bridges problem specification and correctness proof; only afterward do we analyze the number of states, transitions, time, and memory.

## 1. What is optimal substructure?

A problem has **optimal substructure** if an optimal solution to it contains or is formed from optimal solutions to suitable subproblems. In other words, after committing a decision in the solution, the remainder must be an optimal solution for the corresponding subproblem. If the remainder were not optimal, we could replace it with a better solution while keeping the committed decision, thereby improving the original solution. This contradicts the assumption that the original solution is optimal.

For example, consider finding a shortest path from vertex \(s\) to vertex \(v\). If a shortest path ends with edge \((u,v)\), then the segment from \(s\) to \(u\) on that path must also be a shortest path from \(s\) to \(u\), provided the problem and path model are suitably defined. If another shorter path from \(s\) to \(u\) existed, we could replace the initial segment with that shorter path and proceed across edge \((u,v)\), creating a shorter path to \(v\). This contradiction shows that an optimal solution to the large problem relies on an optimal solution to the subproblem.

The example above is a way to recognize optimal substructure: inspect a part of an optimal solution, then prove that part must also be optimal for a well-defined subproblem.

### 1.1. Do not confuse optimal substructure with arbitrary splitting

Simply dividing an input into pieces and solving each piece does not yield optimal substructure. The subproblems must accurately reflect the remaining choices and preserve their relation to the original objective.

For instance, when finding a shortest path, storing only the distance to a vertex while omitting necessary information about previously used constraints may leave the state insufficient to describe valid next choices. In some simple-path problems (no repeated vertices), the set of visited vertices can affect the ability to continue; a state consisting only of the current vertex may be insufficient. State design must examine the exact problem conditions.

### 1.2. Optimal substructure and overlapping subproblems

Two concepts often appear together yet have different meanings:

- **Optimal substructure** allows expressing an optimal solution in terms of optimal solutions to subproblems.
- **Overlapping subproblems** occur when the decomposition process needs to solve the same subproblem multiple times.

Dynamic programming is especially useful when both characteristics hold: optimal substructure helps build the right formula, while overlap enables saving work by storing and reusing results. If subproblems do not overlap, divide and conquer may fit better; if they overlap yet the formula does not guarantee optimality, storing results alone does not make the algorithm correct.

## 2. Principle of optimality and recurrence relations

The principle of optimality is commonly stated as: an optimal decision at the present must lead to an optimal remainder for the next state. From this principle, we build a **recurrence relation** for the optimal value.

Suppose \(F(s)\) is the optimal value of the subproblem described by state \(s\). If in state \(s\) we can choose one of the decisions \(a\) in set \(A(s)\), and after that decision transition to substate \(s_a\), a common formula form is:

\[
F(s)=\min_{a\in A(s)}\{c(s,a)+F(s_a)\},
\]

for a minimization problem. Here \(c(s,a)\) is the immediate cost incurred upon choosing \(a\). For a maximization problem, we usually use:

\[
F(s)=\max_{a\in A(s)}\{g(s,a)+F(s_a)\}.
\]

The formulas above are only templates. Some problems have multiple subproblems after one decision, some combine multiple subresults, and some need multi-dimensional states. The key requirement is that all valid choices are examined and substates accurately describe the remaining work.

A complete recurrence relation must have:

1. **State definition:** which subproblem a state represents and what the stored value means.
2. **Choices or transitions:** valid ways to move from the current state to smaller states.
3. **Combining formula:** how to compute the current value from subvalues and incurred costs.
4. **Base cases:** results for the smallest states, requiring no further decomposition.
5. **Dependency order:** how to ensure substates already have results before computing the current state.

Missing any of these components can leave the formula undefined, inaccurate, or impossible to evaluate in a finite order.

## 3. State design: storing enough necessary information

A state is a compact description of a subproblem. A good state retains every piece of information that affects remaining decisions, while discarding details that are no longer needed.

For example, in the weighted interval scheduling problem, once jobs are sorted by finish time, a state may need only one index \(j\): the optimal value when considering only the first \(j\) jobs. Index \(j\) suffices because if job \(j\) is chosen, all preceding compatible jobs lie in a prefix determined by index \(p(j)\).

Conversely, if a state omits a factor that can alter future choices, two different situations may be mistakenly merged into the same state. Then a single stored value cannot accurately represent both situations.

### 3.1. Principles for checking a state

When proposing a state, ask:

- Which exact subproblem is this state solving?
- Do two different histories with the same state truly have the same set of valid future choices?
- Is the optimal value of the state independent of the discarded history details?
- After each decision, is the substate smaller or closer to a base case?
- Can the current state be computed solely from the defined substates?

If the answer to the question about future choices is no, the state may lack information. We need to add a state dimension or change the decomposition.

### 3.2. States do not have to be single-indexed

Many problems require multiple parameters. In the 0/1 knapsack problem, the state is typically \(DP[i,w]\): the maximum value achievable when considering only the first \(i\) items with remaining capacity limited to \(w\). Index \(i\) describes the allowed item set; \(w\) describes the remaining usable resource. Storing only \(i\) fails to distinguish two different capacities and can lead to selecting invalid combinations.

For problems on two strings, the state can be \(L[i,j]\), the length of the longest common subsequence of two prefixes of lengths \(i\) and \(j\). Two indices are needed because the processed part of each string can have different lengths.

Multi-dimensional states usually increase the number of states. This is a trade-off between model completeness and computational cost. One must not drop a dimension just to reduce complexity if that dimension is necessary for correctness.

## 4. Main example: selecting non-overlapping jobs with maximum total value

Consider \(n\) jobs. Job \(j\) has start time \(s_j\), finish time \(f_j\), and value \(v_j\). Two jobs are compatible if they do not overlap; by convention here, an earlier job can finish exactly when a later job starts, i.e., \(f_i\leq s_j\).

The goal is to choose a set of pairwise compatible jobs maximizing total value. It is allowed to skip all jobs and receive value 0.

### 4.1. Data preparation

Sort jobs in non-decreasing order of finish time:

\[
f_1\leq f_2\leq \cdots \leq f_n.
\]

For each job \(j\), define \(p(j)\) as the largest index \(i<j\) such that:

\[
f_i\leq s_j.
\]

If no such job exists, set \(p(j)=0\). Because the data is sorted by finish time, all preceding jobs compatible with \(j\) lie in the prefix from 1 to \(p(j)\).

### 4.2. State definition

Let:

\[
OPT(j)=\text{maximum value achievable when considering only jobs }1,\ldots,j.
\]

State \(j\) suffices because we sorted by finish time and use \(p(j)\) to determine the exact compatible prefix if job \(j\) is chosen.

Base case:

\[
OPT(0)=0.
\]

With no jobs, the best value is 0.

### 4.3. Building the transition formula

Consider an optimal schedule among jobs 1 through \(j\). There are only two cases:

- **Do not choose job \(j\):** then the entire schedule lies in jobs 1 through \(j-1\). The best value is \(OPT(j-1)\).
- **Choose job \(j\):** every other job in the schedule must finish no later than \(s_j\). They belong to the prefix from 1 to \(p(j)\). The best value of that part is \(OPT(p(j))\), plus \(v_j\).

Since we must pick the better option of the two cases:

\[
OPT(j)=\max\left(OPT(j-1),\ v_j+OPT(p(j))\right).
\]

This is the problem's recurrence relation. It exhaustively covers both possibilities: skipping or taking the last job of the prefix.

### 4.4. A numerical example

Suppose the following jobs are already sorted by finish time:

| Job \(j\) | Start \(s_j\) | Finish \(f_j\) | Value \(v_j\) | \(p(j)\) |
|---:|---:|---:|---:|---:|
| 1 | 1 | 3 | 5 | 0 |
| 2 | 2 | 5 | 6 | 0 |
| 3 | 4 | 6 | 5 | 1 |
| 4 | 6 | 7 | 4 | 3 |
| 5 | 5 | 8 | 11 | 2 |
| 6 | 8 | 9 | 2 | 5 |

Compute sequentially:

| \(j\) | \(OPT(j-1)\) | \(v_j+OPT(p(j))\) | \(OPT(j)\) |
|---:|---:|---:|---:|
| 0 | — | — | 0 |
| 1 | 0 | \(5+0=5\) | 5 |
| 2 | 5 | \(6+0=6\) | 6 |
| 3 | 6 | \(5+5=10\) | 10 |
| 4 | 10 | \(4+10=14\) | 14 |
| 5 | 14 | \(11+6=17\) | 17 |
| 6 | 17 | \(2+17=19\) | 19 |

The optimal value is \(OPT(6)=19\). Tracing decisions in the table gives the job set 2, 5, and 6: job 2 finishes at 5, job 5 starts at 5 and finishes at 8, job 6 starts at 8. The three jobs are compatible and have total value \(6+11+2=19\).

This example shows the formula does not simply add high-value jobs. It only adds the value of job \(j\) to a substate proved to be compatible.

### 4.5. Dynamic programming algorithm

After sorting and computing \(p(j)\), the table can be filled in increasing order of \(j\):

~~~text
sap_xep cong_viec theo thoi_diem_ket_thuc

for j = 1 to n:
    p[j] = chi_so_lon_nhat_i_nho_hon_j
           sao_cho ket_thuc[i] <= bat_dau[j]
    neu_khong_co_thi p[j] = 0

OPT[0] = 0
for j = 1 to n:
    bo_qua = OPT[j - 1]
    chon = gia_tri[j] + OPT[p[j]]
    OPT[j] = max(bo_qua, chon)

return OPT[n]
~~~

One can find \(p(j)\) using binary search over the finish times of jobs preceding \(j\). Sorting and finding predecessor indices take \(O(n\log n)\); the dynamic programming table takes \(O(n)\) time. Total time is \(O(n\log n)\), and auxiliary memory is \(O(n)\).

### 4.6. Recovering the selected job set

The \(OPT\) table gives the optimal value, yet if the job list is needed, we must trace the decisions:

~~~text
j = n
danh_sach = rong

while j > 0:
    neu gia_tri[j] + OPT[p[j]] == OPT[j]:
        them j vao danh_sach
        j = p[j]
    else:
        j = j - 1

dao_nguoc(danh_sach)
return danh_sach
~~~

If both options are equal, choosing job \(j\) still produces an optimal solution; choosing to skip can also produce an optimal solution. The equality condition in the code above selects the branch that takes the job. Tracing takes \(O(n)\) time in the worst case and requires memory for the result list.

## 5. Proving correctness of dynamic programming

Writing down a formula does not yet prove the algorithm is correct. We must prove that the value the algorithm computes for each state equals the optimal value defined for that state.

For the job selection problem, we can use induction on \(j\).

### 5.1. Base case

When \(j=0\), there are no jobs. The only possible schedule is the empty schedule, with total value 0. The algorithm sets \(OPT(0)=0\), so the result is correct.

### 5.2. Inductive hypothesis

Assume that for all indices smaller than \(j\), the values computed by the algorithm are correct: \(OPT(i)\) is the maximum value achievable when considering only the first \(i\) jobs.

### 5.3. Inductive step

Consider an optimal schedule \(S\) among jobs 1 through \(j\). We split into two mutually exclusive cases.

**Case 1: \(S\) does not contain job \(j\).**

Then \(S\) contains only jobs from 1 to \(j-1\). By definition and the inductive hypothesis, the value of an optimal schedule in this prefix is \(OPT(j-1)\). Hence the option of skipping \(j\) achieves the optimal value of this case.

**Case 2: \(S\) contains job \(j\).**

Because jobs in the schedule must be pairwise compatible, every other job in \(S\) must finish no later than start time \(s_j\). By definition of \(p(j)\), those jobs all belong to the prefix from 1 to \(p(j)\).

The part of \(S\) excluding job \(j\) must be an optimal schedule for this prefix. If it were not optimal, there would exist another schedule among jobs 1 through \(p(j)\) with larger value. Every job in the replacement schedule finishes no later than \(s_j\), so we can combine them with job \(j\). We would obtain a compatible schedule with greater value than \(S\), contradicting the assumption that \(S\) is optimal.

Therefore, the best value when choosing \(j\) is \(v_j+OPT(p(j))\), by the inductive hypothesis.

The two cases cover all possible schedules. Taking their maximum yields:

\[
OPT(j)=\max\left(OPT(j-1),v_j+OPT(p(j))\right).
\]

This is precisely the value the algorithm assigns to state \(j\). By induction, every state \(OPT(j)\) is correct, and in particular \(OPT(n)\) is the optimal value of the whole problem.

### 5.4. Separating two meanings of the proof

A complete proof usually needs two parts:

- **Optimal formula:** proving every optimal solution must fall into one of the examined cases and each case is accurately represented by substates.
- **Correct evaluation order:** proving the algorithm computes substates before using them, so values retrieved in the formula are already valid.

In this example, \(p(j)<j\) and \(j-1<j\). Therefore, when computing \(OPT(j)\) in ascending order, both \(OPT(j-1)\) and \(OPT(p(j))\) are already available. Induction confirms the result of each state; loop order guarantees the implementation faithfully executes the recurrence relation.

## 6. Another short example: longest common subsequence

Given two strings \(X\) and \(Y\), of lengths \(n\) and \(m\) respectively. A subsequence does not have to consist of contiguous characters, yet must preserve order of appearance. We want to find the length of the longest common subsequence (LCS).

Define \(L[i,j]\) as the LCS length of the two prefixes \(X[1..i]\) and \(Y[1..j]\). Base cases:

\[
L[i,0]=0,\qquad L[0,j]=0.
\]

If the last characters of both prefixes match, i.e., \(X[i]=Y[j]\), we can append that character to an LCS of the two shorter prefixes:

\[
L[i,j]=L[i-1,j-1]+1.
\]

If the two last characters differ, an LCS cannot simultaneously end with both of them. At least one of the two last characters must go unused; we consider dropping the last character of \(X\) or dropping the last character of \(Y\):

\[
L[i,j]=\max(L[i-1,j],L[i,j-1]).
\]

State \((i,j)\) contains enough information because the processed portion of each string is determined by the two prefixes. States depend on smaller indices, so the table can be computed row by row or column by column in increasing order. There are \(O(nm)\) states, each needing \(O(1)\) work, so time is \(O(nm)\). The full table takes \(O(nm)\) memory; if only length is needed, memory can be reduced to \(O(\min(n,m))\) by retaining only necessary rows. If the subsequence itself must be recovered, extra tracing information must be stored or a suitable recovery method used.

This example illustrates a two-dimensional state. It also demonstrates the same idea: describing subproblems with prefixes, splitting cases based on the last character, and proving the formula by classifying optimal solutions.

## 7. Optimal substructure does not mean greedy choice

A greedy algorithm usually makes one local decision and proceeds with the remainder. For this approach to be correct, one must prove there exists an optimal solution containing that greedy choice (greedy choice property), together with optimal substructure of the remainder.

Dynamic programming also relies on optimal substructure, yet usually keeps multiple possibilities at each state and compares them using a formula. It does not assume that the choice looking best at the current step will lie in a globally optimal solution.

In the job selection problem above, picking the highest-value job first can cause missing several shorter jobs with larger total value. Picking the earliest-finishing job also fails to solve the problem when each job has its own value. The dynamic programming formula examines both taking and skipping the last job, then uses optimal values of substates to compare.

A problem having optimal substructure does not necessarily have a correct greedy algorithm. To use greedy, one needs an extra argument proving a local choice can be committed without losing all optimal solutions. When that has not been proved, dynamic programming can be a safer way to examine options.

## 8. From optimal relation to a runnable algorithm

After defining states and the formula, one must choose a computation method.

### 8.1. Top-down memoization

In recursive memoization, we write a function solving a state. Before computing, check whether that state already has a stored result. If yes, return immediately; if no, compute substates, store the result, and return it.

~~~text
giai(s):
    neu s la trang_thai_co_so:
        return ket_qua_co_so

    neu da_luu(s):
        return bang[s]

    ket_qua = ket_hop(giai(cac_trang_thai_con_cua_s))
    bang[s] = ket_qua
    return ket_qua
~~~

The advantage is computing only states actually requested from the initial state. This approach is often easy to translate from a recursive definition to code. Pay attention to recursion depth and call-stack cost.

### 8.2. Bottom-up tabulation

In iterative tabulation, we order states so that every dependent state has already been computed beforehand. Then we fill the table using loops.

For the job selection problem, state \(j\) depends only on smaller indices, so computing \(OPT[0],OPT[1],\ldots,OPT[n]\) is valid.

The advantage is clear control over computation order and usually avoiding recursive stack cost. However, unnecessary states may be computed if the entire table is traversed.

### 8.3. Both methods must use the same valid relation

Memoization and tabulation are two ways of executing the same state model and formula. Switching from recursion to loops does not automatically fix a wrong formula. Conversely, a right formula with an invalid evaluation order can cause the program to read an uncomputed table entry.

When implementing, clearly specify:

- Which states are base cases and where they are initialized.
- Which state depends on which states.
- What computation order ensures all dependencies are ready.
- How uncomputed values are distinguished from valid values.
- Whether decisions must be stored to reconstruct the solution or only the optimal value is needed.

## 9. How to construct a proof for a dynamic programming problem

A useful template for proving dynamic programming correct consists of the following steps.

**Step 1 — State the invariant of the state.** Write an exact sentence: what optimal quantity \(DP[s]\) equals, over what choice set, and under what constraints.

**Step 2 — Prove the decomposition covers all solutions.** Take an arbitrary optimal solution and show it must belong to at least one of the cases considered by the formula. Cases should cover all possibilities; if needed, they may overlap as long as taking min or max remains valid.

**Step 3 — Prove subsolutions must be optimal.** Suppose part of an optimal solution is not an optimal solution for the substate. Replace that part with a better solution for the substate. If the replacement still satisfies all constraints and improves the objective, we get a contradiction. This is usually the core step for proving optimal substructure.

**Step 4 — Prove the formula neither omits nor adds invalid choices.** Each transition must correspond to a valid choice. Every valid choice must be examined or represented by a case in the formula.

**Step 5 — Check base cases.** The smallest states must have exact answers directly from the specification. Do not assign a convenient base value that has no meaning for the problem.

**Step 6 — Prove evaluation order.** For bottom-up evaluation, show every dependent state is computed beforehand. For memoization, show each call goes to a smaller state or a stored state, and the process terminates.

**Step 7 — Conclude the target state is the answer.** Indicate which state represents the original problem. In some problems the answer sits in one cell; in others one must take min or max across multiple final states.

This template helps avoid a common mistake: proving a formula looks plausible without proving it accurately represents every optimal solution.

## 10. Signs that a state or formula is not yet right

### 10.1. State does not contain enough information

If two different histories map to the same state yet have different sets of valid future choices, the state is insufficient. For example, a path problem with a no-revisit constraint may require storing the set of visited vertices; storing only the current vertex cannot determine which edges remain permitted.

### 10.2. Combining subproblems creates an invalid solution

When adding two optimal subvalues, one must prove the two subsolutions can be combined without violating constraints. In job selection, we only add \(v_j\) to \(OPT(p(j))\) because every job in prefix \(p(j)\) finishes before or exactly when \(j\) starts. Choosing the wrong prefix could create an overlapping schedule.

### 10.3. Using an optimal subresult that is not optimal for the exact state

A state must have the same bounds and conditions as the remainder of the problem after the decision. If an item has been chosen in knapsack, remaining capacity decreases; one cannot use the optimal result for the initial capacity.

### 10.4. Missing a case in the formula

If an optimal solution can start with a choice not examined by the formula, the algorithm may miss the answer. Classify optimal solutions by a clear decision, such as taking or not taking the last element, or the last edge of a path.

### 10.5. Base case does not match specification

For instance, a maximization problem might allow choosing the empty set, in which case the base value is usually 0. If at least one element is required to be chosen, the base value and final states must change. The same transition formula can be right for one specification yet wrong for another.

### 10.6. Optimal substructure exists yet the number of states is too large

Optimal substructure guarantees solution decomposition, not an efficient algorithm. If the number of states is exponential in input size or each state has too many transitions, dynamic programming can still take huge time. Count both the number of states and the number of choices examined per state.

## 11. Complexity of dynamic programming

For many dynamic programming algorithms, time can be estimated by:

\[
\text{Time}
=
\text{number of states}
\times
\text{processing cost per state}.
\]

If each state has a constant number of transitions, processing cost is \(O(1)\), so time is usually proportional to the number of states. If a state examines \(n\) choices, multiply by \(n\) or count the actual total number of transitions.

For the job selection problem:

- There are \(n+1\) states \(OPT(0),\ldots,OPT(n)\).
- Each state examines two options, so table filling is \(O(n)\).
- Finding \(p(j)\) via binary search for each job takes \(O(n\log n)\) total time.
- Sorting jobs also takes \(O(n\log n)\).
- Table \(OPT\), array \(p\), and job data need \(O(n)\) auxiliary memory.

Hence total time is \(O(n\log n)\), and auxiliary memory is \(O(n)\). If jobs are already sorted and predecessor indices are computed by an appropriate linear method, the preparation phase can be optimized, yet the scan order must be proved to compute exact \(p(j)\).

When analyzing another dynamic programming problem, do not assume it runs in linear or polynomial time by default. Identify the number of state dimensions, the domain of each dimension, and the number of transitions. For example, table \(DP[i,w]\) has \(O(nW)\) states if \(i\) runs from 0 to \(n\) and \(w\) from 0 to \(W\). If \(W\) is a large numeric value encoded in few bits, time \(O(nW)\) can be pseudo-polynomial in the input representation length.

## 12. Memory optimization and solution recovery

A dynamic programming table can store all states to support traceback, yet sometimes each row depends only on one or a few preceding rows. In that case memory can be reduced by keeping only the needed rows.

For example, in LCS, if only length is needed, we can keep the current row and previous row, reducing memory from \(O(nm)\) to \(O(\min(n,m))\) after picking the shorter dimension as the stored dimension. However, if the subsequence itself must be reconstructed, one cannot keep only two rows and expect to trace back through the full table. One must store decisions, store additional suitable structure, or use a divide-and-conquer reconstruction algorithm.

Similarly, in 0/1 knapsack, one can compress dimension \(i\) and keep only a single array over capacity. However, \(w\) must be updated in decreasing order; iterating in increasing order can allow one item to be used multiple times in the same pass, changing the problem from 0/1 to unbounded. This illustrates how memory optimization can change transition meaning if update order is not carefully proved.

Before compressing memory, check:

- Which states are still used in subsequent steps?
- Is there dependence on the old value of the same cell within an update pass?
- Does the update order preserve the recurrence relation?
- Is solution reconstruction required, or only the optimal value?

## 13. Optimal substructure in other problem types

Several problem classes commonly admit dynamic programming formulations:

- **Shortest path in a DAG:** a shortest path to vertex \(v\) can be examined by its last edge \((u,v)\). The optimal value at \(v\) is computed from optimal values at predecessor vertices. Topological order ensures prior states are already computed.
- **0/1 Knapsack:** with state consisting of items considered and capacity, an optimal solution either skips the current item or selects it and solves the subproblem with reduced capacity.
- **Longest common subsequence:** the state consists of two prefixes; the formula depends on whether the two last characters match or differ.
- **Interval splitting or partitioning:** a state usually represents a prefix or an interval; the formula considers the last split position and combines subsegments.

Each class has its own formula and proof method. Do not apply a recurrence pattern merely because a problem looks like a known example. Return to the specification and prove that the decision under consideration produces the exact subproblems.

## 14. Self-check

**Question 1.** What does optimal substructure mean?

**Answer:** An optimal solution to the problem can be decomposed into optimal solutions of suitable subproblems. If part of a solution is not optimal for the corresponding subproblem and can be validly replaced with a better part, the global solution would no longer be optimal.

**Question 2.** How do optimal substructure and overlapping subproblems differ?

**Answer:** Optimal substructure is a property of how an optimal solution is formed. Overlapping subproblems is the phenomenon where the same subproblem appears multiple times. Dynamic programming takes advantage of storing results when subproblems overlap.

**Question 3.** In the job selection problem, why can state \(OPT(j)\) use only a single index?

**Answer:** Because jobs are sorted by finish time and \(p(j)\) identifies the prefix compatible with job \(j\). Index \(j\) determines the job set under consideration; compatibility is expressed via \(p(j)\).

**Question 4.** Why does the job selection formula have two branches?

**Answer:** Every schedule in the prefix from 1 to \(j\) either includes job \(j\) or does not include it. The two cases cover all possibilities and lead to the two values \(OPT(j-1)\) and \(v_j+OPT(p(j))\).

**Question 5.** What is the replacement step in an optimal substructure proof used for?

**Answer:** It proves that the part of the solution corresponding to a subproblem must be optimal. If there is a better replacement that remains valid, we construct a better global solution, contradicting initial optimality.

**Question 6.** Why must state evaluation order be proved?

**Answer:** The formula can only be used when dependent states already have correct results. A valid evaluation order guarantees the program does not read an uncomputed value.

**Question 7.** Does a problem with optimal substructure necessarily have a correct greedy algorithm?

**Answer:** No. Greedy requires the additional greedy choice property, meaning a local choice can be committed while still leaving at least one optimal solution. Dynamic programming typically examines multiple choices and compares them.

**Question 8.** Why can dynamic programming still be slow even with a right formula?

**Answer:** Because the number of states can be too large or each state can have too many transitions. Optimal substructure guarantees correctness of the decomposition, not automatically polynomial state count or time.

## Conclusion

Optimal substructure is the foundation for building dynamic programming: after committing a decision, the remainder of an optimal solution must be an optimal solution for the corresponding substate. To turn that property into an algorithm, define states with sufficient information, list all choices completely, write the transition formula, determine base cases, and prove via classifying optimal solutions together with a replacement argument. Finally, the evaluation order must respect dependencies; the number of states and number of transitions determine time and memory costs. Only when both the model and the proof align with the specification is a dynamic programming table trustworthy.
