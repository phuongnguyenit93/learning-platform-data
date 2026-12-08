# NUMA: Allocation Placement, Remote Memory Access, and Thread-to-CPU Pinning

In the `COMPUTER_SCIENCE_SYSTEM_FOUNDATIONS` module, lessons on the memory hierarchy connect how the CPU accesses data with how the operating system allocates pages and schedules threads. On multi-socket servers, performance also depends on the physical location of RAM pages relative to the CPU running a thread. NUMA (Non-Uniform Memory Access) describes this characteristic: memory access latency and bandwidth vary depending on the relative locations of the CPU and memory.

When a program has many threads, merely increasing thread or core count does not guarantee faster execution. If threads frequently read data residing on another memory node, traffic must traverse the inter-node interconnect. Understanding NUMA helps organize data, place threads, and measure performance so CPUs can use memory close to them.

## 1. What Is NUMA?

In a UMA (Uniform Memory Access) system, CPUs typically access a shared memory pool at roughly uniform cost. In a NUMA system, the machine is divided into multiple **NUMA nodes**. Each node typically contains one or more CPUs, a memory controller, and a portion of RAM attached directly to that node. Nodes can still access each other's RAM via an inter-node interconnect, yet accessing memory belonging to another node typically incurs higher latency and lower bandwidth than accessing local RAM.

The high-level diagram below illustrates two nodes. Actual topology can be more complex: a single socket may contain multiple nodes, and a node may have multiple core groups or memory channels.

```mermaid
flowchart LR
  subgraph N0["NUMA node 0"]
    C0["CPU / cores 0"] --> MC0["Memory controller 0"]
    MC0 --> M0["Local RAM 0"]
  end
  subgraph N1["NUMA node 1"]
    C1["CPU / cores 1"] --> MC1["Memory controller 1"]
    MC1 --> M1["Local RAM 1"]
  end
  C0 <-->|"Inter-node interconnect"| M1
  C1 <-->|"Inter-node interconnect"| M0
```

A CPU in node 0 accesses node 0 RAM over a local path. If that CPU needs data in node 1 RAM, the request must cross the inter-node interconnect and node 1's memory controller. Thus:

- **Local memory:** RAM pages placed on the node containing the accessing CPU.
- **Remote memory:** RAM pages located on a different node from the accessing CPU.
- **NUMA distance:** a relative metric describing access cost between nodes. Distances can vary across pairs of nodes; do not assume all remote nodes have the same cost.

Remote RAM is still main RAM of the machine, not swap or disk. The difference lies in the path of the memory request and the access cost.

## 2. Why Does Memory Placement Affect Performance?

A data access can be served from CPU registers or core caches, from a shared cache, or from DRAM. When caches miss and the CPU must fetch data from DRAM, the location of the physical page matters. Accessing local DRAM typically has a shorter path. Accessing remote DRAM requires extra hops across the inter-node link.

Typical consequences:

1. **Increased latency:** a remote read or write can take more time than a local access.
2. **Shared bandwidth:** threads crossing the inter-node interconnect can contend for link bandwidth.
3. **Sublinear scaling:** adding CPUs or threads can increase remote traffic, making computation faster while waiting on data takes longer.
4. **Unstable latency:** under higher load, contention on links or memory controllers can cause access times to fluctuate.

There is no fixed slowdown factor applying to every machine. The gap depends on CPU architecture, link speed, firmware configuration, system load, access pattern, and contention levels. Therefore, measure on the target machine rather than inferring performance solely from node count.

## 3. Where Does the Operating System Place Memory Pages?

The CPU sees a process's virtual addresses. The operating system and virtual memory hardware map virtual pages to physical page frames. In a NUMA system, each physical page frame also belongs to a specific node. The NUMA policy determines which node is preferred when allocating pages.

### First-Touch Policy

On Linux, default allocation for anonymous memory is commonly described by the **first-touch** principle: a physical page is typically allocated on the node of the CPU handling the first touch that triggers a page fault, policy and resources permitting. Consequently, when and which CPU initializes data can dictate where pages reside for their entire lifetime.

For example, a main thread running on node 0 allocates a large array and writes zeros across the whole array. That first write allocates the pages on node 0. Later, threads on node 1 processing half of that array may have to read and write remote RAM, even though each thread works only on its own slice of data.

First-touch is a useful practical rule of thumb, not an absolute guarantee. Outcomes also depend on memory region type, configured policies, allowed node sets, memory pressure, huge pages, and the OS's automatic NUMA balancing mechanism.

### Common Memory Placement Policies

| Policy | How It Works | When Useful |
|---|---|---|
| Default / local | Prefers allocating on the node local to the allocating CPU, per system default policy | Normal behavior when threads and data are closely paired |
| Bind | Restricts allocation to one or a specified group of nodes | When strict data placement or reproducible experiments are needed |
| Preferred | Prefers a specific node; falls back to others if the preferred node cannot satisfy allocation | When locality is desired while retaining fallback capability |
| Interleave | Distributes pages round-robin across selected nodes | When multiple threads read/write a large shared region and aggregate bandwidth is needed |

Bind and preferred behave differently when the preferred node runs out of resources. Bind can cause allocation failure if no suitable pages exist on the bound nodes; preferred lets the system fall back elsewhere when needed. Interleave spreads pages across nodes, yet does not automatically ensure every thread accesses local data. The policy must match how the program partitions data.

On Linux, policies can be set at the process or memory-region level via tools like `numactl`, or APIs like `set_mempolicy()` and `mbind()`. Available choices depend on the OS and the privileges granted to the process.

## 4. Pinning Threads to CPUs and Placing Data on the Same Node

**CPU affinity** is a constraint defining which CPU or set of CPUs a thread is allowed to run on. Pinning threads to a set of cores can reduce thread migration across nodes and help preserve cache locality. However, CPU affinity does not automatically place RAM pages on the corresponding node. To keep locality, coordinate both where threads run and where data is allocated.

An approach that is often effective:

1. Identify which CPUs belong to each NUMA node.
2. Partition data into regions, each handled by a group of threads on one node.
3. Pin each thread group to CPUs belonging to its corresponding node.
4. Have those threads initialize or first-touch the data pages they will process.
5. Keep data ownership stable across subsequent processing phases, limiting frequent cross-node accesses by threads on other nodes.

For example, with two nodes: the thread group on node 0 processes the first half of an array and the thread group on node 1 processes the second half. If each group initializes its own slice after being pinned to CPUs on the right node, first-touch has a chance to place pages close to the consumer group. This is usually better than letting a single thread initialize the entire array before distributing work.

APIs like `pthread_setaffinity_np()` or `sched_setaffinity()` can set thread affinity on Linux. The `taskset` tool restricts CPUs for a process or command. When using affinity, check the actual CPU list of each node; never assume consecutive CPU numbers always belong to the same socket or node.

### Running Experiments with `numactl`

First, view the topology and nodes exposed by the system:

```bash
lscpu -e=CPU,NODE,SOCKET
numactl --hardware
```

Assuming the machine has node 0 and node 1, these commands illustrate different configurations:

```bash
# Bind both CPU and memory to node 0
numactl --cpunodebind=0 --membind=0 ./app

# Interleave memory pages across all allowed nodes
numactl --interleave=all ./app

# Deliberate experiment: run CPUs on node 0, prefer memory on node 1
numactl --cpunodebind=0 --membind=1 ./app
```

The last command creates a remote-access scenario for comparison, if machine topology and allocation permissions allow. It is not a default configuration for production applications. Node IDs in the example are illustrative; substitute the node IDs reported by `numactl --hardware` on your host.

## 5. Observing and Diagnosing NUMA Behavior

When an application scales poorly on a multi-socket machine, check both CPU affinity and memory page distribution. Useful Linux tools:

| Tool / Information | Purpose |
|---|---|
| `lscpu -e=CPU,NODE,SOCKET` | Inspect which node and socket each CPU belongs to |
| `numactl --hardware` | View node list, memory sizes, and NUMA distances |
| `numastat` | View system-wide NUMA allocation and access statistics |
| `numastat -p <PID>` | View NUMA memory distribution of a specific process |
| `/proc/<PID>/numa_maps` | Inspect memory region mappings and per-node page distribution of a process |
| `taskset -pc <PID>` | Check current CPU affinity of a process |

A diagnostic workflow can start by confirming topology, then checking whether threads run on the intended nodes, and then inspecting which nodes hold the memory pages. If a thread group's CPUs are on node 1 yet most of its data pages sit on node 0, review initialization order, allocation policies, or thread migration.

When benchmarking, compare configurations on the same machine with identical inputs, thread counts, runtimes, and comparable background load. Run multiple trials, discard warm-up if it skews results, and watch both throughput and latency. A single measurement is not enough to conclude remote access is the sole cause.

## 6. Common Design Mistakes

- **Initializing all data on one node:** the main thread touches every page before work is split across other nodes, leaving most data near the main thread.
- **Pinning CPUs while forgetting memory:** affinity keeps threads on the right node, yet data pages remain on another node.
- **Binding memory without controlling threads:** pages sit on the right node, yet threads keep running on other nodes.
- **Mismatched thread and data partitioning:** thread groups frequently cross-access each other's data, inflating inter-node traffic.
- **Assuming node IDs map 1-to-1 to sockets:** a single socket can be split into multiple NUMA nodes; always check actual topology.
- **Ignoring environment constraints:** VMs, containers, cpusets, or orchestrator configurations may expose only partial topology or a restricted set of allowed nodes.
- **Overly strict binding:** running out of RAM on one node can cause allocation failures or prevent an application from starting.
- **Ignoring automatic balancing:** Linux can monitor accesses and migrate pages or threads to improve locality; measurements may vary by configuration and runtime duration.

NUMA is not always the bottleneck. For small tasks, or applications bound by compute, I/O, or network, tuning locality may yield negligible gains. Measure first, identify hot data regions, and optimize parts with clear impact.

## 7. Illustrative Case Study

A server has two NUMA nodes. A program processes a large array using 16 threads, split evenly with 8 threads per node. Initially, the main thread on node 0 allocates and initializes the entire array. Afterward, 8 threads on node 0 process the first half and 8 threads on node 1 process the second half.

**Problem:** most pages may have been first-touched on node 0. The node 1 threads processing the second half must access many remote pages.

**Adjustment:** split the array into two regions by node. Pin the first thread group to node 0 CPUs and the second group to node 1 CPUs. Each group initializes the region it will process after affinity is set. Maintain stable work partitioning to minimize cross-accesses.

**Verification:** use `numastat -p <PID>` or `/proc/<PID>/numa_maps` to inspect page distribution before and after the change; re-measure runtime and throughput under identical conditions. If pages are placed on the right nodes yet performance does not improve, check other causes such as DRAM bandwidth, cache contention, cross-thread synchronization, or compute limits.

## 8. Key Takeaways

NUMA brings the physical location of RAM into multithreaded program design. To leverage locality, coordinate three decisions: **which CPU a thread runs on, which node allocates memory pages, and how data is partitioned across threads**. First-touch explains why initialization can dictate data placement; CPU affinity controls where threads run; bind, preferred, and interleave policies govern or guide where allocations go.

When analyzing a NUMA application, inspect topology, page distribution, and affinity before changing configurations. Then re-measure under realistic load to confirm whether increased locality improves latency or throughput.

## Self-Check Questions

1. Why does a CPU accessing RAM on another node usually incur higher cost than local RAM?
2. Under first-touch, what can happen if the main thread initializes an entire array before threads on other nodes process it?
3. What two different aspects do CPU affinity and memory binding control?
4. When can interleaving be helpful, and why does it not automatically guarantee every access is local?
5. Which Linux tools would you use to inspect topology, affinity, and per-node page distribution of a process?
