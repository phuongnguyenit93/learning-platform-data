# Application Areas: Data Processing, Graphics, Artificial Intelligence, and Embedded Systems

Computer science is not just learning a programming language. From the same foundations—**information representation, logic, algorithms, data structures, and complexity**—people build data analytics systems, graphics software, artificial intelligence (AI) applications, and embedded devices. These four areas differ in input types, expected outputs, and operational constraints, yet all must answer common questions: **How is data encoded? How does the program transform data? How accurate is the result? How much time, memory, and energy are needed?**

This lesson belongs to the **Overview of the Discipline** chapter of **COMPUTER_SCIENCE_FUNDAMENTALS**, aiming to build a big-picture view before diving into programming, algorithms, operating systems, computer networks, and databases.

## 1. Learning Outcomes

After this lesson, learners will be able to:

1. Distinguish goals, input/output data, and typical products of the four application areas.
2. Explain the role of data representation, algorithms, data structures, and complexity in each area.
3. Read and analyze simple examples of data processing, pixel representation, AI classification, and embedded device control.
4. Recognize real-world constraints such as latency, throughput, memory, power consumption, accuracy, and safety.
5. Describe how the operating system, network, and database connect components into a complete application.

## 2. One Foundation, Four Application Areas

| Application Area | Common Data | Primary Outputs | Typical Engineering Questions |
| --- | --- | --- | --- |
| **Data Processing** | Transaction records, logs, sensor readings, text | Cleaned data, reports, metrics, queries | How to process millions of records accurately and resource-efficiently? |
| **Computer Graphics** | Points, lines, triangle meshes, images, colors, lighting | 2D/3D imagery, animations, user interfaces | How to turn numeric models into rendered pixels in time? |
| **Artificial Intelligence** | Labeled examples, images, audio, numeric series, text | Predictions, classifications, recommendations, generated content | How to learn patterns from data and verify generalization? |
| **Embedded Systems** | Sensor signals, switch states, packets | Control commands, measurements, physical feedback | How to react reliably with scarce resources and strict time deadlines? |

The four areas **are not mutually exclusive**. A factory monitoring system can collect readings from microcontrollers, process and store them in a database, render charts, and use AI to detect anomalies.

### 2.1. Foundational Concepts Appearing in All Four Areas

- **Information representation:** Computers store everything as bits. Measurements can be integers or floats; text is encoded character strings; images are pixel matrices; 3D models are coordinates and attributes; AI models can consist of numeric parameters.
- **Algorithms and logic:** Every program follows a sequence of steps and conditions. Filtering data, coloring an image region, finding the nearest data point, or turning on a fan by threshold are all algorithms.
- **Data structures:** Arrays suit sequences of pixels or measurements; hash tables enable fast lookup by device ID; queues buffer events; graphs describe networks or object relationships.
- **Complexity:** A correct algorithm that consumes too much time or memory may still be unusable in practice. **O(n)** notation describes how cost grows as input scale increases, rather than directly telling you how many milliseconds a program runs.
- **System layers:** The operating system manages processes, memory, and devices; networks move data between machines; databases persist and serve queries. Programs must coordinate with these layers to operate beyond textbook examples.

## 3. First Area: Data Processing

### 3.1. What Problem Does Data Processing Solve?

Raw data is often messy: duplicate records, missing fields, inconsistent units, or out-of-order events. **Data processing** turns such inputs into trustworthy information for searching, aggregation, and decision-making.

For example, a store wants daily revenue; a hospital needs visit statistics; an app needs to detect errors from system logs. These tasks share a common pipeline:

1. **Ingest:** Receive data from files, forms, databases, APIs, or event streams.
2. **Validate and clean:** Verify data types, units, and domains; handle missing values and duplicate records according to defined rules.
3. **Transform:** Normalize formats, compute derived fields, join data sources, filter, and group records.
4. **Store and query:** Choose storage structures suited to searching, aggregating, and updating.
5. **Consume results:** Produce reports, dashboards, alerts, or inputs for AI models.

Data can be processed in **batches**, such as end-of-day reports, or as **streams** when near-real-time response is needed. Stream processing demands additional handling for late-arriving events, duplicate deliveries, and connection drops.

### 3.2. Example: Reading One Measurement at a Time Instead of Keeping Everything in Memory

Suppose a device sends a stream of temperatures in °C; some samples are missing or non-finite numbers. We need to count valid samples, compute the average, and find the maximum.

~~~python
from math import isfinite

def thong_ke_nhiet_do(cac_mau):
    so_mau = 0
    tong = 0.0
    lon_nhat = None

    for gia_tri in cac_mau:
        if (isinstance(gia_tri, bool)
                or not isinstance(gia_tri, (int, float))
                or not isfinite(gia_tri)):
            continue

        so_mau += 1
        tong += gia_tri
        if lon_nhat is None or gia_tri > lon_nhat:
            lon_nhat = gia_tri

    return {
        "so_mau_hop_le": so_mau,
        "trung_binh_c": tong / so_mau if so_mau else None,
        "lon_nhat_c": lon_nhat,
    }

mau = [24.5, None, 25.0, float("nan"), 26.5]
print(thong_ke_nhiet_do(mau))
# {'so_mau_hop_le': 3, 'trung_binh_c': 25.333333333333332,
#  'lon_nhat_c': 26.5}
~~~

The program inspects each value exactly once: for **n** samples, time is **O(n)**; extra memory used to compute statistics is **O(1)**. The input can be a generator reading from a file or network, so all samples do not need to be loaded into RAM at once. When grouping by **k** devices, a hash map storing sums and counts per device typically needs **O(k)** extra memory.

This example illustrates **rule-based deterministic processing**, not AI: we explicitly specify which values are valid and the formulas to compute results.

### 3.3. Choosing Data Structures and Databases

Suppose you need to locate records by device ID:

- Linearly scanning an **n**-element list typically takes **O(n)**.
- Hash-table lookup by key typically takes **O(1) on average**, with memory cost and potential key collisions.
- In databases, **indexes** speed up many queries in exchange for storage space and write maintenance overhead.
- If all **n** records must be sorted, efficient comparison-sorting algorithms have **O(n log n)** complexity.

Not all data belongs in a single relational table. Choices depend on record structure, query patterns, write frequency, consistency requirements, and data volume. Beyond algorithms, systems must also address access control, backup, recovery, and data lifecycle.

### 3.4. Common Errors That Corrupt Results

- **Unit mismatches:** Directly adding °C and °F temperatures produces nonsense.
- **Duplicate events:** A retried packet can double-count revenue if no event ID prevents duplication.
- **Time errors:** Mixing local time and UTC can assign reports to the wrong day; arrival order does not always equal event occurrence order.
- **Statistical scope errors:** The average of group averages generally does not equal the overall average when group sizes differ.
- **Missing access controls:** Personal or sensitive operational data requires restricting which users and services can access it.

**Core takeaway:** Data is useful when builders understand both transformation algorithms and record semantics.

## 4. Second Area: Computer Graphics

### 4.1. How Do Computers Create Images?

In graphics, a program transforms a **scene description** into an image a display can show. Objects may be 2D shapes, 3D models, text, lighting, or UI components.

Two common description approaches:

- **Vector graphics:** Store points, line segments, curves, and geometry. Can be resized while recomputing crisp edges; commonly used for icons, CAD drawings, and typography.
- **Raster graphics:** Store images as grids of picture elements (**pixels**). Photographs and framebuffers take this form; zooming in too far exposes individual pixels.

A pixel can store red, green, and blue color channels (**RGB**). Using 8 bits per channel, a **1920 × 1080** image has about **2.07 million pixels**; the three color channels alone require **1920 × 1080 × 3 = 6,220,800 bytes**, about **6.22 MB** (or **5.93 MiB**), excluding memory for alpha, depth, multiple buffers, and auxiliary structures.

### 4.2. From Coordinates to Pixels

In 2D graphics, we define point coordinates, map them to image positions, and color the corresponding pixels. Understanding the **coordinate origin** is essential: mathematical coordinate systems usually increase y upward, whereas image arrays are typically stored from the top row downward.

The example below plots three points on a character grid. It is a minimal version of rasterization:

~~~python
rong, cao = 12, 6
khung = [["."] * rong for _ in range(cao)]
cac_diem = [(1, 1), (3, 4), (8, 2)]

for x, y in cac_diem:
    if 0 <= x < rong and 0 <= y < cao:
        khung[cao - 1 - y][x] = "*"

for hang in khung:
    print("".join(hang))
~~~

The expression **cao − 1 − y** converts upward y coordinates into downward row indexes. Creating the grid array takes **O(W × H)** time and memory for width **W** and height **H**; placing **p** points takes **O(p)** additional time. In real applications, line drawing, triangle filling, and clipping algorithms handle far more pixels.

### 4.3. 3D Graphics and the GPU

A typical 3D rendering pipeline includes:

1. **Modeling:** Represent objects with vertices, edges, triangles, and materials.
2. **Coordinate transformations:** Translate, rotate, and scale objects; position the camera.
3. **Projection:** Map 3D spatial positions onto a 2D plane.
4. **Rasterization:** Determine which pixels are covered by triangles.
5. **Shading and depth testing:** Compute color from materials, lighting, and occlusion.
6. **Display:** Write results into the framebuffer for screen output.

**GPUs** excel at highly parallel computations across vertices and pixels; **CPUs** usually coordinate program control, prepare data, and handle other tasks. A GPU does not automatically accelerate every algorithm: efficiency depends on splitting work, memory access patterns, and data transfer overhead.

To display **60 frames per second**, the average time budget per frame is only about **16.7 ms**. That budget covers all work needed to produce the frame, not just a single draw call. Missing even a few frames causes noticeable stutter even if the final image is still accurate.

### 4.4. Where Does Graphics Appear?

Beyond games and animation, graphics supports data visualization, mapping, scientific simulation, design tools, medical interfaces, and virtual reality. A plotted chart sits at the intersection of **data processing** and **graphics**: aggregations must be right, and scales and presentation must not mislead.

## 5. Third Area: Artificial Intelligence

### 5.1. From Human-Written Rules to Data-Learned Models

In conventional programs, programmers directly specify rules: if temperature exceeds a threshold, trigger an alert. In **machine learning**, a program builds or tunes a model from examples, then uses that model to infer outputs for new data.

Common problem categories:

- **Classification:** Determine whether an email is spam or legitimate; predict whether a device shows signs of a fault.
- **Regression:** Estimate a continuous quantity, such as electricity demand in the next hour.
- **Clustering:** Group objects with similar traits when labels are not provided.
- **Language, vision, and content generation:** Analyze text, detect objects in images, generate answers or images.

AI is broader than machine learning; not every AI system must use neural networks, and not every problem requires AI. A simple threshold comparison can be far more reliable and verifiable than a complex model when rules are clear.

### 5.2. Model-Building Workflow

1. **Define problem and labels:** What must be predicted? How is right/wrong measured?
2. **Collect and prepare data:** Clean, handle missing values, choose features, and normalize if needed.
3. **Split datasets:** Use training set to build the model; validation set to pick configurations; independent test set for final evaluation.
4. **Train or fit the model:** Learn patterns or parameters from training data.
5. **Evaluate:** Choose metrics matching problem risks and compare against a simple baseline.
6. **Deploy and monitor:** Run **inference** on new data; track performance, data distribution drift, and real-world errors.

Splitting data **chronologically** may be essential for time-series forecasting. If near-duplicate samples from the same device appear in both training and test sets, evaluation results can become overly optimistic due to **data leakage**.

### 5.3. Example: Nearest-Neighbor Classifier

Suppose each device is represented by two features scaled into 0 to 1: normalized temperature and normalized vibration. The **1-nearest neighbor (1-NN)** algorithm assigns a new sample the label of the closest training example.

~~~python
# Each sample: ((normalized temperature, normalized vibration), label)
du_lieu_mau = [
    ((0.24, 0.30), "binh_thuong"),
    ((0.29, 0.34), "binh_thuong"),
    ((0.72, 0.84), "can_kiem_tra"),
    ((0.76, 0.80), "can_kiem_tra"),
]

def phan_loai(mau_moi):
    gan_nhat = min(
        du_lieu_mau,
        key=lambda item: sum(
            (a - b) ** 2 for a, b in zip(mau_moi, item[0])
        ),
    )
    return gan_nhat[1]

print(phan_loai((0.74, 0.82)))  # can_kiem_tra
~~~

The function compares **squared Euclidean distance**; taking the square root is unnecessary since distance ordering does not change. With **n** training samples of **d** features each, predicting once by scanning every sample takes about **O(n × d)** time. Storing samples takes about **O(n × d)** memory. This example only explains the mechanism; four synthetic samples **do not prove** a model can detect real-world failures.

Distances depend heavily on feature scales. Scaling parameters must therefore be computed **only from training data**, then applied consistently to test and new data. In large applications, different models or indexing structures are considered to optimize prediction speed.

### 5.4. Evaluating AI: Looking Beyond Accuracy

For fault detection, four outcomes exist:

| Actual | Predicted | Name |
| --- | --- | --- |
| Fault present | Fault present | True Positive (**TP**) |
| Normal | Fault present | False Positive (**FP**) |
| Fault present | Normal | False Negative (**FN**) |
| Normal | Normal | True Negative (**TN**) |

**Precision = TP / (TP + FP)** answers: among raised alerts, what fraction are real faults? **Recall = TP / (TP + FN)** answers: among actual faults, what fraction did the system catch? When positive cases are rare, overall **accuracy** (correct predictions divided by total predictions) can look high while hiding the fact that most faults are missed. When a denominator is 0, how to handle the metric must be explicitly specified; it cannot simply be assumed to be 100%.

AI evaluation also includes inference latency, memory, compute cost, robustness to shifting data, explainability, and the impact of wrong predictions. For sensitive data, access permissions, retention periods, and usage boundaries must be enforced.

## 6. Fourth Area: Embedded Systems

### 6.1. Software Acting on the Physical World

An **embedded system** is a computing system designed to perform dedicated functions inside a larger device or machine. Examples: fan controllers, smartwatches, environmental sensors, medical devices, motor controllers, network appliances, and automotive electronics.

Common components include:

- **Processor / microcontroller:** Runs control software, often integrating memory and I/O pins.
- **Sensors:** Measure temperature, light, pressure, acceleration, or physical state.
- **Actuators:** Switch relays, adjust motors, emit sound, or move mechanisms.
- **Interfaces:** GPIO, ADC, PWM, UART, SPI, I²C, or network protocols, depending on hardware.
- **Firmware:** Software running on the device, potentially using a main loop, interrupts, or a real-time operating system (**RTOS**).

Unlike analytics code running on servers, many embedded devices have tiny RAM, constrained CPUs, tight power budgets, and must operate continuously. **Timeliness** can matter as much as output value correctness: a command processed too late may no longer be useful.

### 6.2. Example: Dual-Threshold Fan Control

Suppose a controller reads component temperature every **100 ms**. The fan turns on at **70 °C** or above and turns off only when temperature drops to **65 °C** or below. The gap between the two thresholds is called **hysteresis**, preventing rapid on/off cycling when temperature hovers near one threshold.

~~~cpp
#include <math.h>

// Functions provided by hardware libraries/drivers.
float read_temperature_c();
void set_fan(bool enabled);

const unsigned long SAMPLE_PERIOD_MS = 100;
unsigned long last_sample_ms = 0;
bool fan_on = false;

void loop() {  // Arduino-style loop, illustrative code
    unsigned long now = millis();

    if (now - last_sample_ms < SAMPLE_PERIOD_MS) {
        return;
    }
    last_sample_ms = now;

    float temperature = read_temperature_c();

    if (!isfinite(temperature)) {
        // Illustrative fallback policy: keep fan running if sensor fails.
        fan_on = true;
    } else if (!fan_on && temperature >= 70.0f) {
        fan_on = true;
    } else if (fan_on && temperature <= 65.0f) {
        fan_on = false;
    }

    set_fan(fan_on);
}
~~~

The code uses a millisecond clock to avoid blocking via a long sleep call, allowing the loop to service other tasks. With a fixed operation count, processing **each sample** has **O(1)** complexity. However, O(1) notation **does not guarantee** the 100 ms deadline: real timing still depends on drivers, interrupts, task scheduling, and competing tasks. On real systems, **worst-case execution time** and sampling jitter must be measured.

Thresholds, sampling period, and sensor-failure policies here are illustrative. Real devices must define safe states per hardware specifications, test sensor faults, and consider a **watchdog** timer, power limits, noise immunity, and reset behavior.

### 6.3. Difference Between Real-Time Requirements and High Speed

- **Latency:** How long from an event occurring until the system responds.
- **Throughput:** How many samples or tasks are processed per unit time.
- **Predictability:** How tightly response time can be guaranteed or upper-bounded.

A server processing millions of records per second may have high throughput yet occasionally pause. A simple controller handling very little data may still need strict deadlines. Systems with hard real-time constraints require proper real-time design and verification, not merely a faster CPU.

## 7. An Application Combining All Four Areas: Industrial Equipment Monitoring

Consider a system tracking motor temperature and vibration to support maintenance. It may follow this pipeline:

~~~mermaid
flowchart LR
    S["Temperature & vibration sensors"] --> E["Embedded device: sample & validate"]
    E --> N["Network and event queue"]
    N --> D["Data processing and database"]
    D --> G["Graphics: operational charts"]
    D --> A["AI: anomaly detection"]
    A --> C["Alerts to operators"]
    E --> P["Local protection by safety rules"]
~~~

A record sent through the system might have this structure:

~~~json
{
  "event_id": "motor-17-000042",
  "device_id": "motor-17",
  "sampled_at": "2026-11-29T08:00:00Z",
  "temperature_c": 63.2,
  "vibration_rms_mm_s": 4.1
}
~~~

Here, **event_id** helps identify duplicate records; **sampled_at** records measurement time in UTC; field names explicitly state units. Data must still be validated upon receipt because a syntactically valid JSON record does not guarantee sensible values.

| Component | Role in System | Issues to Solve |
| --- | --- | --- |
| **Embedded** | Read sensors, timestamp, emit records, enforce local safety control | Sensor dropouts, RAM/power limits, meeting deadlines |
| **Data Processing** | Deduplicate, store history, compute per-minute averages, find trends | Data quality, late events, efficient queries |
| **Graphics** | Plot temperature curves, alert bands, fluctuation history | Honest scales, smooth updates, readability |
| **AI** | Identify abnormal fluctuation patterns, prioritize inspections | Training data, false alarms, missed faults, degradation |

**Connections to core subjects:**

- **Operating systems:** Servers need processes receiving events, scheduling work, managing memory, and writing logs; embedded devices may use an RTOS or control loop.
- **Computer networks:** Packets can be delayed, duplicated, reordered, or lost entirely. Retries, device authentication, and offline operation scenarios must be designed.
- **Databases:** Store records by device ID and timestamp; pick indexes aligned with primary queries while managing backups and retention.
- **Algorithms and data structures:** Queues to buffer messages, hash tables to deduplicate, time windows for statistics, graphs to represent processing flows.
- **System safety:** Local protective control must have reliable logic even when the network or AI goes down; AI alerts supply supporting information to operators.

This problem demonstrates that components need a consistent **data contract**: identifiers, timestamps, units, valid ranges, and error semantics. If sampling records temperature in °F while processing assumes °C, even if algorithms, charts, and AI models all run cleanly, every conclusion can be wrong.

## 8. Choosing an Approach Based on Constraints

No single technology is optimal for every case. Before designing, ask:

| Constraint | Question to Answer | Trade-off Example |
| --- | --- | --- |
| **Correctness** | Does the output reflect the true meaning of the data? | Averaging with consistent units and handling zero valid samples |
| **Latency** | What is the maximum tolerable response delay? | Device control needs faster response than end-of-day reports |
| **Throughput** | How many events/frames/requests per second? | Batch processing can be more efficient for periodic summaries |
| **Memory and storage** | How much data can be held simultaneously? | Computing streaming averages instead of loading every record |
| **Prediction accuracy** | Which error type carries higher cost? | Fault detection may prioritize minimizing missed faults |
| **Power and hardware** | Does code run on a server, GPU, or microcontroller? | Large models may poorly suit battery-powered devices |
| **Reliability and security** | How does the system react to network loss, bad data, or unauthorized access? | Local protection continues operating even when telemetry cannot be sent |

A basic design loop is **understand the problem → model data → choose algorithms/data structures → estimate cost → implement → measure and test**. Big-O complexity reveals scalability; real measurements determine whether a system meets specific hardware and deadline constraints.

## 9. Self-Check Questions and Exercises

**Question 1.** A company wants monthly revenue reports from transactions. Which area does this primarily belong to? If charts are needed, which area must be added?

**Question 2.** Why should you not compute average temperature by summing every value in a file without checking data types and units?

**Question 3.** How many bytes do the color channels alone require for a 100 × 100 pixel raster image stored in 8-bit/channel RGB, excluding metadata?

**Question 4.** In a rare-fault detection problem, can a model predicting every device is normal achieve high accuracy? Which additional metrics must be inspected?

**Question 5.** Why does an O(1) complexity control loop still not prove an embedded system meets real-time deadlines?

**Mini exercise.** Design an automatic plant-watering system on paper. Describe at least one input and one output for each area (data processing, graphics, AI if genuinely needed, embedded). Point out which operation must still work when the network drops and propose one measurement to test reliability.

### Suggested Answers

1. **Data processing** to aggregate transactions; **graphics** to visualize the report.
2. Because values may be missing, invalid, duplicated, or in different units; a computation that runs does not imply a valid result.
3. **100 × 100 × 3 = 30,000 bytes**, approximately 30 KB in decimal units.
4. **Yes**, if most devices are genuinely normal. One must inspect **recall**, **precision**, and the confusion matrix weighted by the cost of both error types.
5. Because O(1) describes cost scaling with input size rather than placing an absolute bound on execution time; drivers, interrupts, and scheduling can delay response.

For the plant-watering exercise, a sensible design uses an embedded subsystem to measure moisture and control the pump within safe thresholds; stores reading history for analytics; plots daily moisture charts; and adds AI irrigation forecasting only when sufficient data, evaluation criteria, and clear value exist. Preventing the pump from running too long should execute locally without relying on network connectivity or AI predictions.

## 10. Things to Remember

- **Data processing** turns records into structured, verifiable information.
- **Graphics** turns numeric models into images, requiring attention to coordinates, pixels, and rendering speed.
- **AI** uses data and models to predict or infer; quality must be evaluated on appropriate data rather than training examples alone.
- **Embedded systems** connect computation to sensors and physical actuators, demanding attention to response times, resource limits, and safe states.
- **Computational thinking, information representation, logic, algorithms, data structures, and complexity** form the shared foundation. Operating systems, networks, and databases help these application areas combine into real systems.

Mastering these fundamentals helps learners not only pick a specialization to explore next, but also understand **why** different fields apply different engineering solutions to solve the same underlying problems.
