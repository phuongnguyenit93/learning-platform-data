# Energy, Storage Costs, and Choosing Appropriate Resource Usage

A functionally correct program can still consume excessive memory, keep servers running constantly, retain data longer than needed, or transmit the same payload thousands of times. Those choices affect operating costs, service capacity, reliability, privacy, and environmental impact. Therefore, **appropriate resource usage is part of a computing professional's responsibility**.

Within computer science foundations, computational thinking, information representation, algorithms, data structures, and complexity help us understand **why a program consumes resources**. Knowledge of operating systems, networks, and databases helps identify **where resources are spent**. This lesson connects those concepts to practical design and operational decisions.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish **power**, **energy**, **storage capacity**, **network traffic**, **monetary cost**, and **estimated emissions**.
2. Explain why programs or services require CPU/GPU, RAM, disk, network, and electricity.
3. Calculate sample energy use, physical storage, and storage costs with explicit assumptions and units.
4. Compare algorithms, data retention policies, backups, caching, and deployment options alongside trade-offs in performance, security, and availability.
5. Propose a workflow to measure and improve resource efficiency while preserving user requirements.

## 1. Where Do a System's Resources Come From?

A single request to load a product image can involve the user's device, data networks, application servers, databases, object storage, and backup systems.

~~~mermaid
flowchart LR
    A["User device"] -->|"Requests and data"| B["Network / CDN"]
    B --> C["Application server"]
    C --> D[("Database")]
    C --> E[("Storage")]
    E --> F[("Backup / long-term archive")]
    G["Power, cooling, physical hardware"] -.-> B
    G -.-> C
    G -.-> D
    G -.-> E
    G -.-> F
~~~

| Resource | Common Units or Indicators | When Demand Arises |
|---|---|---|
| **CPU/GPU** | Processing time, utilization, operation count | Computation, decoding, ML, image processing, complex queries |
| **RAM** | MB, GB; peak usage | Holding data structures, processes, caches, buffers |
| **Storage** | GB, TB; read/write ops, IOPS | Storing files, records, logs, replicas, indexes |
| **Network** | GB transferred, bandwidth, latency | Sending images/video, API calls, data syncing |
| **Power and cooling** | W, kW, kWh; facility efficiency | Operating compute, network gear, and facility infrastructure |
| **Hardware and materials** | Machine count, lifespan, components | Manufacturing, repairing, upgrading, and disposing of hardware |

These quantities are **related but not interchangeable**. For example, lowering RAM does not automatically cut electricity use; compressing data reduces bytes sent yet costs extra CPU time; idle servers still draw power.

### Lifecycle Costs

Technology's impact should be examined across three phases:

1. **Infrastructure manufacturing:** producing chips, drives, servers, and networking gear requires raw materials, energy, and shipping.
2. **Operation:** electricity, cooling, maintenance, network links, and in some facilities water usage.
3. **Upgrade, reuse, disposal:** extending lifespans, repairing, replacing, and recycling equipment.

One must not look solely at runtime electricity while ignoring hardware procurement demand. Yet one also cannot claim keeping old hardware longer is always better: aging gear can be inefficient or fail security and reliability needs.

## 2. Power, Energy, and Cost: Avoid Confusing Units

**Power** is the rate of energy use, measured in **watts (W)** or **kilowatts (kW)**. **Energy** is total energy consumed over a period, typically measured in **watt-hours (Wh)** or **kilowatt-hours (kWh)**.

\[
1\,\text{kW}=1\,000\,\text{W},\qquad
1\,\text{kWh}=1\,000\,\text{Wh}.
\]

If power draw is roughly constant:

\[
E_{\text{kWh}}=\frac{P_{\text{W}}\times t_{\text{hours}}}{1\,000}.
\]

If power varies over time, sum energy across measurement intervals or integrate \(E=\int P(t)\,dt\).

**Example:** a device draws an average of **200 W**, running **24 hours/day for 30 days**:

\[
t=24\times30=720\ \text{hours},\quad
E=\frac{200\times720}{1\,000}=144\ \text{kWh}.
\]

Assuming a **hypothetical** electricity rate of **2,000 VND/kWh**, the device's electricity cost is:

\[
C=144\times2\,000=288\,000\ \text{VND}.
\]

Actual prices vary by contract, tariff, time of day, and location. This is an **illustrative calculation**, not a quote for a specific server.

### PUE: Facility-Wide Data Center Electricity

Data centers also consume electricity for cooling and power distribution. **PUE (Power Usage Effectiveness)** is defined over a consistent boundary and period:

\[
\mathrm{PUE}=
\frac{\text{Total facility energy}}
{\text{IT equipment energy}}.
\]

If all IT gear within scope uses **144 kWh** and an **assumed PUE of 1.4**, total facility energy is:

\[
E_{\text{facility}}=144\times1.4=201.6\ \text{kWh}.
\]

Allocating cost at the same hypothetical rate gives \(201.6\times2\,000=403\,200\) VND.

**Limitation:** PUE is a facility-level or scoped metric. Multiplying a single app's energy by facility PUE yields only an **approximate allocation**, not necessarily the actual electricity saved by shutting down one process. Idle power, shared gear, and cooling dynamics can make actual savings differ from allocated figures.

### Energy Does Not Equal Emissions

To estimate electricity-related emissions, one may use:

\[
M_{\mathrm{CO_2e}}=E_{\text{kWh}}\times
f_{\mathrm{kgCO_2e/kWh}}.
\]

Assuming an emissions factor of **0.45 kg CO₂e/kWh** with \(201.6\) kWh of facility energy:

\[
M=201.6\times0.45=90.72\ \text{kg CO₂e}.
\]

**0.45 is purely a hypothetical factor**. Actual emissions depend on grid mix, region, timing, and accounting methodology. This calculation **excludes full lifecycle impacts** such as hardware manufacturing, facility construction, or e-waste handling. Monetary cost, kWh, and kg CO₂e must be reported separately.

## 3. How Do Algorithms and Data Structures Affect Usage?

**Algorithmic complexity** describes how work scales with input size. It does not directly yield kWh, yet helps spot wasted operations.

### Example: Detecting Duplicates

Suppose we check whether a list of codes contains duplicates. The first method compares every pair; the second uses a **set** to remember seen items.

~~~python
def co_trung_lap_so_sanh_doi(ds):
    for i in range(len(ds)):
        for j in range(i + 1, len(ds)):
            if ds[i] == ds[j]:
                return True
    return False

def co_trung_lap_dung_set(ds):
    da_thay = set()
    for phan_tu in ds:
        if phan_tu in da_thay:
            return True
        da_thay.add(phan_tu)
    return False

ma_so = ["A12", "B03", "C07", "B03"]
print(co_trung_lap_so_sanh_doi(ma_so))  # True
print(co_trung_lap_dung_set(ma_so))      # True
~~~

| Approach | Time on Large Inputs | Extra Memory | Trade-off |
|---|---|---|---|
| Pairwise comparison | \(O(n^2)\) worst case | \(O(1)\) | Minimal extra RAM, though comparisons grow rapidly |
| Using a set | \(O(n)\) **average** with expected constant hashing | \(O(n)\) | Consumes extra RAM, requires hashable items; worst case can be slower |

For tiny lists, building a hash table incurs overhead; a set may not save noticeable energy. For very large lists, cutting comparisons saves CPU time while raising memory demand. **Measure on representative inputs and hardware**: Big-O describes growth trends, not actual energy draw.

### Common Sources of Redundant Processing

- **Repeated queries:** screens querying databases repeatedly instead of batching; unindexed queries scanning excessive rows.
- **Recomputing outputs:** recalculating identical results instead of caching with proper expiration.
- **Over-frequent polling:** pinging servers constantly for rarely changing data; consider push events or longer intervals.
- **Unnecessary work:** rerunning whole pipelines when inputs are unchanged, or invoking large AI models for simple rules.
- **Over-provisioning:** allocating GPUs, servers, or RAM far above actual demand without clear redundancy reasons.

Cutting operations does not always lower total cost. Caching reduces CPU and bandwidth yet consumes RAM, adds synchronization complexity, and risks stale reads. Decisions must evaluate the **entire system**, including latency, errors, and user-device resources.

## 4. Storage: Right-Sizing Capacity to the Data Lifecycle

Raw payload bytes are only part of required storage. Systems also store indexes, metadata, distributed replicas, older versions, snapshots, backups, and spare headroom.

- **Logical capacity:** bytes the application treats as stored data, e.g., 4 TB of original photos.
- **Physical capacity:** actual hardware space consumed, shaped by replication, encryption overhead, compression, deduplication, and filesystem layout.
- **Billed capacity:** what providers charge under contract; may bill by logical size, actual usage, provisioned space, or storage tier.

**Example:** storing **4 TB of logical data** with **3 full replicas**, uncompressed and excluding metadata:

\[
S_{\text{physical}}\approx4\times3=12\ \text{TB}.
\]

Assuming a billing rate of **400 VND/physical GB/month** with \(1\text{ TB}=1,000\text{ GB}\):

\[
C_{\text{month}}=12\,000\times400=4\,800\,000\ \text{VND}.
\]

**This is purely a hypothetical unit price**. Real providers may bill per **logical** GB-month with replication baked in, plus query, retrieval, egress, or minimum-duration fees. Beyond full replication, systems use erasure coding, incremental snapshots, and other schemes, so multiplying by 3 does not apply universally.

### Define Lifecycle Policies Before Storing

1. **Purpose:** which feature or requirement does storing this data serve?
2. **Duration:** how long is it needed for operations, audits, or legal duties?
3. **Access frequency:** read every minute, monthly, or almost never?
4. **Protection:** does sensitive info require encryption, access limits, or de-identification?
5. **Recovery:** maximum tolerable data loss (RPO) and outage duration (RTO)?
6. **End of life:** once purpose and obligations end, what workflow deletes it?

| Data Type | Suitable Handling Options | Controls Needed |
|---|---|---|
| Active transactions | Store on low-latency primary storage | Correctness, latency, backups |
| User photos | Keep originals when needed, generate display sizes | Privacy, deletion rights, versioning |
| Technical logs | Set retention aligned with ops needs and obligations | Avoid logging unnecessary sensitive info |
| Rarely accessed reports | Move to infrequent-access tiers where suitable | Retrieval fees and restore latency |
| Backups | Schedule per RPO/RTO; test restores regularly | Fault isolation, versioning, accidental-delete protection |

**Replication and backups serve different goals.** Synchronous replicas support availability when a node fails, yet can replicate accidental deletions too. Backups need versioning, isolation, and restore drills to recover from such errors. Never delete backups merely to save space without assessing data-loss risks.

### Storage-Reduction Choices and Trade-offs

- **Compression:** reduces stored and transferred bytes at the cost of CPU and decompression latency; savings vary by data type.
- **Deduplication:** avoids storing identical blocks multiple times, requiring careful security, access control, and reference tracking.
- **Tiering:** moves cold data to cheaper tiers while accepting differences in fees, restore latency, and availability.
- **Policy-based deletion:** purges info lacking valid purpose while honoring mandatory retention periods and recovery rules.

Keeping only purpose-aligned data cuts both resource waste and sensitive-data blast radius during incidents.

## 5. Networks: Transmitting Data Also Has a Cost

An application can be CPU-light yet transmit excessive data. That strains bandwidth, page load times, user device batteries, and sometimes mobile data plans or cloud egress bills.

### Product Image Optimization Example

Suppose an original image weighs **8 MB**, a screen-sized variant weighs **0.3 MB**, and the image loads **10,000 times/day**. Using the illustrative convention \(1\text{ GB}=1,000\text{ MB}\):

| Approach | Data per View | Daily Total |
|---|---|---|
| Send original image for every view | 8 MB | \(8\times10\,000=80\,000\) MB = **80 GB** |
| Send display-sized image | 0.3 MB | \(0.3\times10\,000=3\,000\) MB = **3 GB** |
| **Difference** | **7.7 MB** | **77 GB/day**, **96.25% byte reduction** |

Transferred bytes drop sharply under these assumptions; pages also load faster on slow networks. However, **one cannot infer network-wide electricity drops by 96.25%**: network equipment draws baseline power even at low traffic, while compressing and storing variants adds CPU/storage cost.

Measures to consider include responsive image sizes, modern formats, pagination, lazy loading, returning only needed fields, compressing API responses, and proper caching. Always verify visual or audio quality so user experience—especially accessibility—is preserved.

### Where to Process and Transfer Data Between Systems

- **Move computation closer to data:** avoids shipping large tables over the network; watch data-warehouse compute costs and access boundaries.
- **CDNs or edge caches:** cut origin server hits, though cached copies require timely invalidation and syncing.
- **Delta syncing:** saves bandwidth over copying whole files when few bytes change.
- **On-device processing:** avoids transmitting sensitive inputs and cuts server load, yet raises phone/PC RAM, CPU, and battery demands.

Placement decisions must also consider latency, network reliability, user reach, and data residency rules. No single execution location is best in every scenario.

## 6. Operating Systems and Infrastructure: Provision Just Enough, Run When Needed

Operating systems manage CPU, memory, and devices across processes; servers and clouds provide quotas, autoscaling, and resource shrinking. These controls work only when tuned to real demand.

| Choice | Potential Benefit | Trade-offs to Evaluate |
|---|---|---|
| **CPU/RAM limits** | Prevents one process from starving shared resources | Too low causes throttling, OOM crashes, errors |
| **Autoscaling** | Scales down machines during quiet periods | Startup lag, oscillation, headroom needs |
| **Shutting down dev/test off-hours** | Avoids running idle machines overnight | Impacts work schedules and long-running jobs |
| **Batch processing** | Groups jobs, utilizing idle windows and hardware | Higher latency; needs queue and retry management |
| **Caching or precomputation** | Cuts repeated queries and calculations | Consumes RAM/disk; risks stale data |
| **Smaller AI models** | Can lower RAM, energy, and inference latency | Must re-check accuracy and fairness across user groups |
| **Hardware upgrades** | Can improve work done per unit energy | Purchase cost, manufacturing, and disposal impacts |

Packing workloads onto shared machines improves utilization over many idle hosts. Yet over-packing causes CPU/RAM contention, latency spikes, or weaker fault isolation. **Resource efficiency matters only if services still meet operational targets.**

Servers still draw considerable power at low CPU utilization. Consequently, "10% CPU" or "40% RAM" **does not directly reveal kWh**. Whenever possible, use power meters, hardware energy counters, or provider telemetry; when estimating from time and wattage, state every assumption clearly.

## 7. Professional Responsibility: Efficiency Must Not Compromise Core Duties

"Use the fewest resources" is not an absolute mandate. Developers must balance efficiency against other duties:

1. **Security:** never disable encryption, authentication, access controls, or patches to save CPU.
2. **Reliability:** never drop essential backups or redundancy without evaluating and accepting data-loss and outage risks.
3. **Privacy:** never retain personal-data logs forever just because storage is cheap; nor delete data prematurely when retention is required.
4. **Accessibility:** apps tuned for low-end devices must still support assistive needs; content quality must stay within acceptable bounds.
5. **Transparency:** distinguish measured figures from estimates, state scope and conversion factors; never claim emissions fell proportionally with cloud bills lacking evidence.
6. **Fair burden sharing:** cutting server costs can push electricity, mobile data, and compute work onto end users.

**Example:** moving all photo processing from servers to phones reduces data-center load and avoids uploading private photos, yet on weak phones causes overheating, battery drain, or sluggish responses. Sound decisions evaluate the **whole system and affected user groups**.

### Presenting Trade-offs Transparently

| Criterion | Option A: Always Run 3 Hosts | Option B: Autoscale 1 to 3 Hosts |
|---|---|---|
| Low load | All 3 hosts keep running | Can scale down to 1 host |
| High load | 3 hosts already warm | Needs time to spin up |
| Energy | Measure wattage and runtime | Measure startup overhead and transitions too |
| Latency | Built-in headroom | Must test sudden traffic spikes |
| Availability | Depends on distributed fault design | Must maintain minimum replicas and recovery |
| Conclusion | Grounded in SLA, load, power, and cost | Grounded in SLA, load, power, and cost |

One cannot conclude Option B uses less electricity from the table alone. The table merely frames **testable hypotheses**; real measurement across config and traffic is required.

## 8. Process for Measuring and Improving Resource Efficiency

A practical improvement cycle consists of seven steps.

### Step 1: Define Service Targets

Document required functionality and quality thresholds—such as "95% of requests respond within 300 ms," error rates under agreed bounds, compliant data retention, and reliable incident recovery.

### Step 2: Pick a Unit of Work and Measurement Scope

Units might be **one page view**, **1,000 API requests**, **one processed image**, **one generated report**, or **one operational day**. Define scope boundaries across servers, user devices, networks, storage, backups, and cooling. Compare only numbers sharing **matching units and scope**.

### Step 3: Measure the Baseline

Record:

- Request volume, load profile, median and p95/p99 latency, error rate.
- CPU/GPU time, peak RAM, I/O ops, and GB transferred.
- Logical and physical storage, replicas, and growth rate.
- Measured energy if available; if estimated, log wattage, hours, PUE, and allocation rules.
- Billed cost broken down by resource group and pricing model.

**Peak values matter:** optimizing averages while ignoring peaks can trigger OOM crashes or outages when users rely on the service most.

### Step 4: Identify Primary Consumption Drivers

Use profiling, query analysis, load charts, and privacy-compliant logs to spot N+1 queries, oversized images, ineffective caches, over-retained logs, or idle VMs.

### Step 5: Apply Controlled Changes

Select explainable, re-measurable changes: adding suitable indexes, swapping algorithms, trimming payloads, batching calls, enforcing retention TTLs, or tuning autoscaling. Check impacts on reliability, security, privacy, and accessibility.

### Step 6: Re-measure Under Representative Load

Compare against baseline using equivalent inputs, traffic, conditions, and output quality. A change cutting CPU by 30% that raises error rates or slows older phones cannot be declared an unqualified success.

### Step 7: Monitor Post-Deployment

As traffic grows, behavior shifts, or data expands, initial gains can erode. Continuously monitor bills, utilization, storage, errors, latency, and retention rules. Lacking reliable energy meters, **report actual measured metrics** like CPU time, GB stored/transferred, or monetary cost rather than arbitrarily converting them into kWh or CO₂e.

~~~mermaid
flowchart TD
    A["Functional goals and mandatory limits"] --> B["Select unit, scope, and metrics"]
    B --> C["Measure baseline under representative load"]
    C --> D["Analyze resource drivers"]
    D --> E["Propose change and assess trade-offs"]
    E --> F["Re-measure resources, performance, and errors"]
    F --> G{"Meets quality requirements?"}
    G -->|No| D
    G -->|Yes| H["Deploy and monitor"]
    H --> C
~~~

## 9. Python Example: Estimating with Explicit Assumptions

The program below uses **assumed average wattage**, runtime, PUE, and emissions factor to compute estimates. It does not measure power directly from CPU or network hardware.

~~~python
def uoc_tinh_dien_nang(
    cong_suat_w,
    so_gio,
    pue,
    gia_dong_moi_kwh,
    he_so_phat_thai_kg_moi_kwh,
):
    if cong_suat_w < 0 or so_gio < 0:
        raise ValueError("Power and duration must be non-negative")
    if pue < 1:
        raise ValueError("Valid PUE cannot be less than 1")
    if gia_dong_moi_kwh < 0 or he_so_phat_thai_kg_moi_kwh < 0:
        raise ValueError("Electricity rate and emissions factor cannot be negative")

    dien_nang_it = cong_suat_w * so_gio / 1000
    dien_nang_co_so = dien_nang_it * pue
    tien_dien = dien_nang_co_so * gia_dong_moi_kwh
    co2e = dien_nang_co_so * he_so_phat_thai_kg_moi_kwh
    return dien_nang_it, dien_nang_co_so, tien_dien, co2e


dien_it, dien_co_so, chi_phi, co2e = uoc_tinh_dien_nang(
    cong_suat_w=200,
    so_gio=24 * 30,
    pue=1.4,
    gia_dong_moi_kwh=2000,
    he_so_phat_thai_kg_moi_kwh=0.45,
)

print(f"IT equipment energy: {dien_it:.1f} kWh")
print(f"Allocated facility energy: {dien_co_so:.1f} kWh")
print(f"Estimated electricity cost: {chi_phi:,.0f} VND")
print(f"Emissions under assumed factor: {co2e:.2f} kg CO2e")
~~~

Output under the exact assumptions in code:

~~~text
IT equipment energy: 144.0 kWh
Allocated facility energy: 201.6 kWh
Estimated electricity cost: 403,200 VND
Emissions under assumed factor: 90.72 kg CO2e
~~~

If real power fluctuates, sum energy across measurement intervals. Changing electricity prices, PUE, emissions factors, or scope changes results. Never present estimated values as direct meter readings.

## 10. Real-World Product Decision Scenarios

### Scenario A: Bloating Technical Logs

A service generates **2 GB of logs/day**. Retaining detailed logs for **365 days**, uncompressed and excluding replicas, requires:

\[
S_{365}=2\times365=730\ \text{GB}.
\]

Retaining detailed records for **30 days** gives a steady-state footprint of roughly:

\[
S_{30}=2\times30=60\ \text{GB}.
\]

The difference is **670 GB** before counting metadata, backups, and indexes. Yet one cannot decide to purge the other 335 days from multiplication alone: check audit requirements, incident forensics, retention obligations, sensitive data, and value decay. Teams can keep **low-detail sanitized summary reports** longer while purging granular logs under approved policies.

### Scenario B: Querying Large Tables

System A fetches an entire table to the application server and filters in code. System B pushes filter predicates into the database query with an appropriate index. B **can** cut network bytes, app memory, and response time.

However, indexes consume disk, slow down writes during updates, and offer little benefit for low-selectivity filters. Measure **rows scanned, query plans, latency, RAM, bytes transferred, and write overhead** before deciding. "Add an index" is not always the right answer.

### Scenario C: Running AI Models on Servers vs. Phones

| Factor | Server Processing | On-Device Processing |
|---|---|---|
| Network data transfer | May need to send inputs to service | Can keep data on the device |
| Compute resources | Uses server infrastructure and possibly GPUs | Uses device CPU/GPU/NPU, RAM, and battery |
| Model updates | Typically deployed centrally | Must manage updates across varied devices |
| Latency | Depends on network and server load | Depends on device specs and model size |
| Privacy | Must protect data in transit and at rest | Reduces transmission, yet still requires on-device protection |

Decisions must assess model quality, low-end device compatibility, battery, connectivity limits, privacy, and total cost. There is no basis to assert one deployment always uses less energy without measurements.

### Scenario D: Compression Degrading Image Quality

A traffic app compresses street-sign photos to transfer faster. Aggressive compression reduces network traffic yet blurs details needed by users or recognition systems. When byte savings threaten safety, options include:

- Use lower-resolution compressed photos only for **previews**, keeping full-quality copies for recognition or verification.
- Evaluate quality **on the actual downstream task**, not just file size.
- Grant controlled access to originals when high precision is needed.

This illustrates a core rule: **improving one resource metric must never silently compromise quality and safety requirements**.

## 11. Self-Check Exercises

**Exercise 1 — Energy:** a computer draws an average of **120 W** for **5 hours**. Compute energy and cost assuming **2,000 VND/kWh**.

<details>
<summary>Solution hint</summary>

\(E=120\times5/1,000=0.6\) kWh. Cost \(=0.6\times2,000=1,200\) VND. Watts cannot substitute for kWh.

</details>

**Exercise 2 — Storage:** a store holds **3 TB of logical data** with **2 full replicas**, excluding compression and metadata. What is the approximate physical capacity?

<details>
<summary>Solution hint</summary>

\(3\times2=6\) TB. This assumes two full replicas; erasure coding, delta snapshots, or compression require different calculations.

</details>

**Exercise 3 — Algorithms:** a new algorithm cuts average time complexity from \(O(n^2)\) to \(O(n)\) while tripling RAM usage. Can we conclude it uses less electricity?

<details>
<summary>Solution hint</summary>

Not yet. Complexity does not determine power or energy. Measure on representative inputs, checking peak RAM, runtime, hardware, energy (if instrumented), and output quality.

</details>

**Exercise 4 — Backups:** a team wants to delete all backups to trim storage bills. What must they check first?

<details>
<summary>Solution hint</summary>

Check recovery goals (RPO/RTO), risk of accidental deletion or attacks, retention obligations, reliability, restore drills, and user impact. Versioning, storage tiers, and retention windows can be optimized; never wipe out all protection purely to save cost.

</details>

**Exercise 5 — Networks:** does cutting transmitted bytes by 50% cut total service electricity by 50%?

<details>
<summary>Solution hint</summary>

No. Network gear and servers draw idle power; compression can raise CPU, and caching can raise storage. Measure all components within scope.

</details>

**Exercise 6 — PUE:** a server draws an average of **150 W**, running **12 hours/day for 20 days**. Compute machine energy and allocated facility energy assuming **PUE = 1.3**.

<details>
<summary>Solution hint</summary>

\(E_{\text{machine}}=150\times12\times20/1,000=36\) kWh. Approximate allocated facility energy \(=36\times1.3=46.8\) kWh. The second figure does not guarantee exact energy saved by turning off the server.

</details>

## 12. Checklist Before Deploying a Resource-Optimization Change

- [ ] Clearly documented **mandatory functionality**, user groups, and latency, error, security, accessibility, and recovery targets?
- [ ] Selected **work unit**, scope, and exact measurement units (W, kWh, GB, GB-month, VND)?
- [ ] Captured baseline and pinpointed which resources or operations drive high costs?
- [ ] Measured CPU, RAM, network, storage, and end-user device impacts?
- [ ] Accounted for **replicas, snapshots, backups, retention periods, privacy**, and retrieval/egress fees?
- [ ] Compared options on representative workloads, including peak load, errors, and output quality?
- [ ] When reporting energy or emissions, clearly marked **measured vs. estimated**, scope, factors, and assumptions?
- [ ] Assigned an owner responsible for monitoring and adjusting if load, data, or rules change?

**Conclusion:** Appropriate resource usage is a technical challenge tied to responsibility toward people and the environment. A reliable approach is **defining real needs, understanding algorithms and systems, measuring resources, comparing trade-offs, and preserving essential safety requirements**. The goal is eliminating computation, storage, and transmission that deliver no value while keeping systems accurate, secure, and sustainable.
