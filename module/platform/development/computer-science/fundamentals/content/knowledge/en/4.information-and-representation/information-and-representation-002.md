# Discrete Representation and Converting Continuous Signals to Digital Data

A recording microphone, a camera capturing images, or a temperature sensor all observe physical phenomena that vary continuously. Meanwhile, computer programs primarily operate on **values represented by a finite number of bits**: integers, arrays of audio samples, pixel matrices, or sensor records. For a program to analyze such phenomena, we need to understand how to convert from continuous quantities to discrete representations.

This process is not merely "turning a signal into numbers." We must decide **at which times/positions to measure**, **how many value levels to distinguish**, **how to encode the results**, and **what contextual information to preserve** so the receiver understands the data properly. Every decision can discard information or introduce discrepancies between the real phenomenon and the data processed by the program.

In the *Information and Representation* chapter of Computer Science Fundamentals, this topic serves as a bridge between computational thinking, information representation, discrete mathematics, algorithms, data structures, and real-world systems such as operating systems, networks, and databases.

## 1. Where Do Continuous and Discrete Differ?

A continuous-time signal can be modeled as a function:

\[
x(t),\qquad t\in\mathbb{R}.
\]

Here `t` may be time and `x(t)` the voltage from a microphone, ambient temperature, or pressure. In the ideal model, we can query the value at **any** instant.

A discrete-time sequence has the form:

\[
x[n],\qquad n\in\mathbb{Z}.
\]

Instead of being continuous in time, we only have values at integer indices `n`. With uniform sampling of period `T_s`:

\[
t_n=nT_s,\qquad x[n]=x(nT_s).
\]

A key distinction: **discrete in time** does not automatically mean **discrete in amplitude**. If each ideal sample can still take any real value, we have only discretized one dimension of the signal. To store each sample in a finite number of bits, amplitude quantization is normally also required.

| Representation Form | Time/Position Domain | Value Domain | Example |
| --- | --- | --- | --- |
| Continuous analog signal | Instant can vary continuously | Value modeled continuously | Voltage on a microphone wire before the converter |
| Sampled, unquantized signal (ideal model) | Specific instants | Any real value | Sequence `x(nT_s)` in mathematical analysis |
| Digital data | Discrete sample/pixel indices | Finite value codes | PCM audio array, sensor ADC codes |
| Inherently discrete symbolic data | Symbolic units | Agreed symbol set | UTF-8 text, product codes, click counts |

Text typed by a user is symbolic data; not all digital data must pass through an analog-to-digital converter. Conversely, sensors measuring physical quantities usually perform multiple steps to produce numbers suitable for storage and transmission.

### Do Not Equate "Discrete" with "Inaccurate"

Digital representation enables consistent storage, copying, error checking, and algorithmic processing. However, digitized data still has **resolution limits**, measurement errors, and sampling errors. Real-world physical signals are also subject to noise and hardware limits; an infinitely precise continuous model is only a mathematical tool.

A more meaningful question is: **does the current representation retain enough information for the target problem, within an acceptable error bound?**

## 2. Steps of the Digitization Process

A typical processing pipeline:

```mermaid
flowchart LR
    A["Continuous physical phenomenon"] --> B["Sensor / transducer"]
    B --> C["Analog filtering, bandlimiting"]
    C --> D["Sampling in time or space"]
    D --> E["Quantization into levels"]
    E --> F["Encoding into bits"]
    F --> G["Packaging with timestamps and metadata"]
    G --> H["Storage / transmission / processing"]
```

On real hardware, several stages may reside together inside an ADC (analog-to-digital converter) circuit, digital sensor module, or software. The diagram above clarifies the **logical role** of each step:

| Step | Key Decision | Information That Can Be Lost or Altered |
| --- | --- | --- |
| Sensor and conversion to electrical signal | Which quantity is measured, and over what range? | Phenomena outside sensor capability, noise, offset |
| Pre-sampling filtering | Which frequency band to keep? | Filtered-out frequency components |
| **Sampling** | Measure at which times/positions, and at what density? | Details of changes between samples; aliasing |
| **Quantization** | Divide the value range into how many levels? | Small differences between values falling in the same level |
| **Encoding** | Map quantized levels to which bit sequences? | A one-to-one encoding itself introduces no new loss; limits come from earlier steps |
| Packaging and storage/transmission | Which structure, units, timestamps, and protocol to use? | Metadata or samples can be lost if design/transport does not preserve them |

Sampling, quantization, and encoding are three related operations, yet **not synonymous**. For example, increasing bits per sample improves quantization granularity but does not automatically fix sampling that is too sparse.

## 3. Time-Domain Sampling: From `x(t)` to `x[n]`

With **uniform sampling**, we define:

\[
f_s=\frac{1}{T_s},
\]

where:

- `f_s` is the **sampling rate / sampling frequency** (samples per second, often written Hz or samples/s);
- `T_s` is the **sampling period** (seconds/sample);
- `n` is the sample index, usually starting at 0.

For instance, `f_s = 100` samples/second means two consecutive measurements are separated by `T_s = 0.01` seconds, i.e., 10 milliseconds. That is the **temporal observation density**, not the number of distinct measurable value levels.

### Example: A Sine Wave

Suppose the ideal signal is:

\[
x(t)=\sin(2\pi\cdot3t),
\]

meaning a wave with frequency 3 Hz. Sampling at `f_s = 8` samples/second gives:

\[
x[n]=\sin\left(2\pi\frac{3n}{8}\right).
\]

Some initial samples, rounded to three decimal places:

| Index `n` | Time `t_n` (seconds) | Value `x[n]` |
| ---: | ---: | ---: |
| 0 | 0 | 0 |
| 1 | 0.125 | 0.707 |
| 2 | 0.250 | −1 |
| 3 | 0.375 | 0.707 |
| 4 | 0.500 | 0 |
| 5 | 0.625 | −0.707 |
| 6 | 0.750 | 1 |
| 7 | 0.875 | −0.707 |

After this step, the program has a sequence of values at eight instants in the first second. The table **does not yet specify how those values are rounded into binary codes**; that is decided by quantization and encoding.

Uniform sampling is convenient for audio and many sensors. However, not every system measures at a fixed period: a sensor might record events when a threshold is crossed or when state changes. In that case, the **actual timestamp** must be stored rather than implicitly assuming all samples are equally spaced.

### Is a Higher Sampling Rate Always Better?

Increasing `f_s` narrows the spacing between samples and can capture faster variations. However, it also increases the number of points to process, transmission bandwidth, and storage size. If the useful signal changes very slowly, oversampling may generate lots of redundant data without meaningfully increasing useful information.

For example, room temperature typically changes much more slowly than an audio waveform. A temperature monitoring system may care about data per second or per minute; an audio recording system needs tens of thousands of samples per second. **The problem and the signal's variation spectrum** determine the appropriate rate.

## 4. Aliasing: When a Fast Signal Appears as a Slow Signal

**Aliasing (spectral folding, frequency misidentification)** occurs when different continuous signals produce the exact same sequence of samples at the sampling rate in use. This prevents a program from uniquely determining the original signal from those samples alone.

For uniformly sampled sine waves, frequencies differing by an integer multiple of `f_s` can yield identical or phase-equivalent sample sequences. We have:

\[
\sin\left(2\pi\frac{(f+kf_s)n}{f_s}\right)
=\sin\left(2\pi\frac{fn}{f_s}\right),
\qquad k\in\mathbb{Z}.
\]

### Example: 120 Hz Observed as 20 Hz

Suppose a sensor observes a 120 Hz signal while taking only `f_s=100` samples/second:

\[
\begin{aligned}
x[n]
&=\sin\left(2\pi\frac{120n}{100}\right)\\
&=\sin\left(2\pi\left(n+\frac{20n}{100}\right)\right)\\
&=\sin\left(2\pi\frac{20n}{100}\right).
\end{aligned}
\]

For every integer `n`, the two signals **120 Hz** and **20 Hz** yield the exact same sample sequence. Looking only at the sampled data, one might mistakenly conclude that the original signal oscillates at only 20 Hz.

This is a flaw of the **sampling process**, and cannot be resolved merely by adding more quantization bits or "smoothing" the plot after the information has been lost.

### The Nyquist Limit and the Sampling Theorem

If an ideal signal is **bandlimited** with all useful components below `B` Hz, the sampling theorem states that the signal can be reconstructed accurately from uniform samples when ideal conditions are satisfied, including:

\[
f_s>2B.
\]

The value `f_s/2` is often called the **Nyquist frequency**. For instance, if we only care about components below 3 kHz, the sampling rate must exceed 6 kHz in the ideal model. In practical implementations, transition bands for filters and hardware tolerances must be accommodated, so one cannot simply pick the exact `2B` boundary and assume safety.

Crucial point: `f_s > 2B` only helps when **the signal entering the sampler has actually been properly bandlimited**. A signal containing components above the Nyquist frequency can still cause aliasing, even if the part of the signal we *intend* to measure is low-frequency.

### Anti-Aliasing Filters Must Be Placed Before Sampling

To prevent high-frequency components from "folding down" into low frequencies, systems usually use an **analog low-pass filter (anti-aliasing filter)** before the ADC. The filter attenuates components beyond the desired band; the ADC then samples the bandlimited signal.

```mermaid
flowchart LR
    A["Signal containing low and high frequencies"] --> B["Anti-aliasing filter"]
    B --> C["Sampling"]
    C --> D["Digital samples"]
    D --> E["Processing / display"]
```

A digital filter placed **after** sampling can aid digital processing, but it generally cannot distinguish a true 20 Hz component from a 120 Hz component that has already aliased to 20 Hz in the example above. The distinguishing information was already lost during sampling.

In practice, one may sample at a higher rate than ultimately needed, then digitally filter and reduce the sampling rate (**decimation**). This approach still requires ensuring the signal does not alias during the initial sampling stage or at each subsequent rate reduction.

## 5. Quantization: Turning Real Values into Finite Levels

After sampling, each `x[n]` can still be a real number in the mathematical model. But if one code holds only `b` bits, the maximum number of distinct codes is:

\[
L=2^b.
\]

**Quantization** maps a continuous range of values into those finite levels. For example, with `b=3` bits, there are `2^3=8` codes from `000` to `111`. Those are **eight distinct amplitude levels**, not eight time samples.

### Uniform Quantization Model

Suppose a converter has a measurement range `[V_{\min},V_{\max})`, divided into `L=2^b` equal intervals. The width of each interval is:

\[
\Delta=\frac{V_{\max}-V_{\min}}{2^b}.
\]

For an input value within range, the ideal code can be defined by:

\[
c=\left\lfloor\frac{V-V_{\min}}{\Delta}\right\rfloor,
\qquad c\in\{0,\ldots,L-1\}.
\]

To illustrate reconstruction, one can adopt the convention of a representative value at the **interval midpoint**:

\[
\hat V=V_{\min}+\left(c+\frac12\right)\Delta.
\]

This is one **specific quantization model**. Real ADCs may define thresholds and code points differently, so converting codes to physical units must follow the device's documentation and calibration.

### Hand-Calculable Example: 3 Bits Over 0–8 V

With `b=3`, `V_{\min}=0`, `V_{\max}=8` V:

\[
L=8,\qquad\Delta=\frac{8-0}{8}=1\ \mathrm V.
\]

| Input Voltage | Decimal Code | Binary Code | Representative Value |
| ---: | ---: | --- | ---: |
| 0.2 V | 0 | `000` | 0.5 V |
| 2.3 V | 2 | `010` | 2.5 V |
| 6.9 V | 6 | `110` | 6.5 V |
| 7.9 V | 7 | `111` | 7.5 V |

Voltages 2.3 V and 2.4 V are both encoded as `010` under this rule; they cannot be distinguished using the quantized code alone. The binary code `010` represents the integer `2`, not a true voltage of 2 V.

If the sensor receives **8.4 V**, the value exceeds the specified range. A converter may saturate at the maximum code (**clipping/saturation**) or report an out-of-range error by design. With saturation, the error is no longer bounded by half a quantization step.

### Quantization Error

With a uniform quantizer using the **interval midpoint**, if the input lies within the valid range and ignoring hardware errors:

\[
e=\hat V-V,\qquad |e|\le\frac{\Delta}{2}.
\]

Increasing `b` by one bit doubles `L` and halves `\Delta` **if the measurement range stays the same**. However, high bit count does not automatically make a sensor absolutely accurate: offset, noise, nonlinearity, and environmental conditions can still exceed the quantization error.

In audio analysis, for an ideal full-scale sine wave and uniform quantization with appropriate quantization noise assumptions, the approximation commonly used is:

\[
\mathrm{SQNR}\approx 6.02b+1.76\ \mathrm{dB}.
\]

This is **not** a formula guaranteeing the SNR of every sensor or every signal; it describes an ideal model under specific assumptions. Real devices also suffer from circuit noise, distortion, jitter, and other limitations.

## 6. Encoding: From Quantized Levels to Bits, Bytes, and Meaning

After quantization, each sample is assigned a **numeric code**; after encoding, that code is represented as bits. With `b=12` bits, there are up to:

\[
2^{12}=4096
\]

codes, numbered 0 through 4095. A digital temperature sensor might send this code as an integer in its device data frame. To convert the code to degrees Celsius, the program needs **mapping rules and calibration information**.

For example, if an ideal ADC measures over 0–3.3 V under the uniform quantization model above:

\[
\Delta=\frac{3.3}{4096}\ \mathrm V\approx0.806\ \mathrm{mV}.
\]

A voltage of **1.65 V** lies on the boundary between two intervals and receives code `2048` under the stated `floor` formula. For another sensor, converting code `2048` into temperature requires the relationship between voltage and temperature: for example, 10 mV per degree Celsius, with or without a base offset.

### What Must Be Known to Read the Bits

Bit sequences do not inherently carry meanings like "temperature", "audio", or "color." A **representation convention** is required:

| Property | Question to Specify |
| --- | --- |
| Bit width / data type | Is the sample an 8-, 12-, or 16-bit integer, or a floating-point number? |
| Signedness | Is `11111111` 255 in 8-bit unsigned, or −1 in 8-bit signed two's complement? |
| Byte order | For multi-byte values, does the most significant byte come first or last (big-endian/little-endian)? |
| Scale and unit | How many volts, °C, or Pascals does one code unit correspond to? |
| Calibration and range | Are there gain factors, offsets, saturation thresholds, or calibration versions? |
| Timing and ordering | When was the sample recorded; can samples be lost, duplicated, or arrive out of order? |

A **12-bit** ADC is sometimes stored in a **16-bit** field in a program or protocol. In that case, the data may take 2 bytes/sample even though only 12 bits carry the ADC code; one must distinguish **quantization resolution** from **container size**.

Bits in a file or packet may also include headers, error-detection codes, timestamps, channels, and padding. Hence, "12 bits/sample" does not automatically mean a file takes exactly 1.5 bytes per sample.

## 7. Computing Storage Size from Sampling Rate and Bit Depth

When recording an uncompressed signal at a uniform rate, a basic formula for the theoretical data rate is:

\[
\text{bitrate}
= f_s\times b\times k,
\]

where:

- `f_s`: samples per second **per channel**;
- `b`: storage bits **per sample per channel**;
- `k`: number of channels.

Over `T` seconds, the number of sample data bits is:

\[
N_{\mathrm{bit}}=T f_s b k.
\]

**Example: 48 kHz, 16-bit, stereo PCM audio.** Two-channel audio takes 48,000 samples/second per channel, storing 16 bits per sample:

\[
48\,000\times16\times2
=1\,536\,000\ \text{bits/second}.
\]

Dividing by 8 gives **192,000 bytes/second**. One minute of PCM sample data occupies:

\[
192\,000\times60=11\,520\,000\ \text{bytes}
\]

which is **11.52 MB** under the decimal convention (1 MB = 1,000,000 bytes), or about **10.99 MiB** under the binary convention (1 MiB = 1,048,576 bytes).

This is the size of **uncompressed sample data**, excluding file headers, metadata, and overhead. Compressed audio files can be significantly smaller; compressed size depends on the algorithm, encoding mode, and content.

### Comparing Parameter Changes

Assume all rows represent two-channel uncompressed PCM audio:

| Sampling Rate | Bits per Sample | Sample Data Bitrate | Bytes/second |
| ---: | ---: | ---: | ---: |
| 24,000 samples/s | 16 | 768,000 bits/s | 96,000 |
| 48,000 samples/s | 16 | 1,536,000 bits/s | 192,000 |
| 48,000 samples/s | 24 | 2,304,000 bits/s | 288,000 |
| 96,000 samples/s | 24 | 4,608,000 bits/s | 576,000 |

Increasing the sampling rate mainly changes the ability to represent **rapid time variations**. Increasing bit depth mainly reduces the **value quantization step** within the same range. These are two distinct axes, even though both increase sample data volume.

For network transmission, additional bandwidth is needed for headers, transport mechanisms, error protection, and jitter headroom. For writing to disk, sustained write throughput, buffering, and OS scheduling delays must be considered. The sample bitrate formula is a starting point, not the entire system budget.

## 8. Digital Images: Spatial Sampling

Not only time, **space** can also be sampled. A scene has a light distribution that varies continuously with position. A camera and optics form an image on a sensor, which then captures information at finite sensor locations.

If the continuous brightness model is `I(x,y)`, a digital image can be simply described as:

\[
I[m,n] = I(m\Delta_x,n\Delta_y),
\]

where `\Delta_x` and `\Delta_y` are sampling steps in the two directions. In a real camera, each sensor element usually **integrates light over an area and exposure interval**, so sampling at an exact mathematical point is an idealization.

| Concept in Images | Counterpart in Audio / Time Sensors |
| --- | --- |
| Spacing between image positions (pixel pitch and optics) | Sampling period `T_s` |
| Pixel count across width and height | Number of samples over a time interval |
| Bit depth of a color channel value | Bits per sample |
| Jagged edges, moiré patterns | Aliasing from insufficient sampling |
| Optical blurring/filtering before capture | Anti-aliasing filter before ADC |

**Example: 8 bits per RGB channel:** each red, green, and blue channel can represent 256 levels, giving `256^3` color combinations under the three-channel encoding model. That **does not mean** a camera directly measures all three channels at every physical site. Many sensors use a color filter array such as Bayer, where each photosite captures one color component and an algorithm reconstructs the remaining channels (**demosaicing**).

### Spatial Resolution Differs from Color Depth

- Increasing **pixel count** can retain finer spatial detail if the optics and sensor provide sufficient information.
- Increasing **bits per channel** gives more brightness/color levels, which can reduce visible color banding.
- An image with many pixels that is optically blurred does not automatically become sharp; a 16-bit/channel image does not automatically have "accurate" color if the sensor or calibration is wrong.

Closely spaced lines or repeating high-spatial-frequency patterns can produce **moiré** after sampling. This is spatial aliasing. In practice, optical filters, changing sampling density, or appropriate anti-aliasing techniques can be used.

**Image compression** is separate from sensor sampling/quantization. PNG can preserve the encoded pixel values exactly; standard JPEG uses transforms and lossy quantization to shrink file size. "Lossless storage" does not mean recovering every detail of the physical scene before camera sampling.

## 9. Sensor Example: From Voltage to Program Data

Suppose a device captures voltage `V` in the 0–3.3 V range using a 12-bit ADC. The goal is to store ADC codes over time so an application can display and analyze the data.

### 9.1. Simulating Quantization Codes

The Python snippet below **simulates an ideal quantization rule**, not a real ADC hardware driver:

```python
def quantize_adc(voltage: float, vref: float = 3.3, bits: int = 12) -> int:
    """Uniformly quantize over [0, vref]; out-of-range values saturate."""
    if vref <= 0 or bits <= 0:
        raise ValueError("vref and bits must be positive")

    levels = 1 << bits
    clipped = min(max(voltage, 0.0), vref)
    return min(int(clipped / vref * levels), levels - 1)


def nominal_voltage(code: int, vref: float = 3.3, bits: int = 12) -> float:
    """Representative value at the quantization interval midpoint."""
    levels = 1 << bits
    if not 0 <= code < levels:
        raise ValueError("ADC code out of range")
    return (code + 0.5) * vref / levels


code = quantize_adc(1.65)
print(code)                         # 2048
print(round(nominal_voltage(code), 6))  # 1.650403
```

Under this model, 1.65 V receives code 2048. The reconstruction function returns the **code interval midpoint** of roughly 1.650403 V; it cannot know the pre-quantization voltage down to microvolts. The discrepancy between the two values here reflects only the quantization convention, excluding sensor and ADC circuit inaccuracy.

Additionally, `NaN`, infinities, or faulty device readings require separate handling policies; the simulation above only illustrates ordinary finite inputs.

### 9.2. Useful Data Needs Context

A sensor data record can be structured as follows:

```json
{
  "sensor_id": "temp-07",
  "timestamp_utc": "2026-01-15T08:00:01.250Z",
  "adc_code": 2048,
  "adc_bits": 12,
  "reference_voltage_v": 3.3,
  "calibration_version": "v2"
}
```

These values illustrate structure and do not imply that `adc_code` is temperature or that a real sensor has a specific accuracy. To compute temperature from voltage, one must know the **sensor characteristic curve and calibration coefficients**. Omitting units, timestamps, or calibration versions can cause the same number 2048 to be misinterpreted later.

In time-series data systems, handling should also be specified for:

- **Missing samples:** distinguish an absent record from a measured value of 0.
- **Duplicate samples:** use an identifier, timestamp, or sequence number to detect retransmissions.
- **Late / out-of-order arrival:** distinguish when the sensor measured from when the server received the data.
- **Irregular timing:** store actual timestamps when the measurement interval may drift; analysis algorithms must not assume perfectly uniform spacing.
- **Unit and range mismatches:** explicitly state °C, K, V, mV, measurement span, resolution, and acceptable limits.

### 9.3. Resolution Does Not Equal Accuracy

Suppose an ADC has an ideal step of 0.806 mV, while the sensor has voltage noise of several mV. Then the output code can fluctuate across multiple levels even when the physical phenomenon barely changes. Upgrading the ADC from 12 to 16 bits under the same conditions **does not automatically** make measurements proportionally more trustworthy.

We must distinguish:

| Term | Question |
| --- | --- |
| **Resolution** | How far apart are two adjacent output levels? |
| **Accuracy** | How close is the result to the true value? |
| **Repeatability / precision** | Do repeated measurements under identical conditions give close results? |
| **Measurement range** | What span of quantities can be measured without exceeding limits? |
| **Update rate** | How quickly does the device provide new measurements? |

A good system selects these specifications based on practical requirements rather than merely maximizing the bit count on a datasheet.

## 10. Reconstructing and Interpreting Digitized Data

Computers typically hold only sequences of samples or pixel matrices, whereas users want to hear audio, view images, or understand temperature over time. This requires **decoding** and, when producing a continuous signal, a **reconstruction** method.

For digital audio, a digital-to-analog converter (**DAC**) with an output filter turns a sequence of numbers into a varying voltage sent to speakers. Techniques such as **zero-order hold** or **interpolation** generate values between sample instants. Drawing a smooth connecting curve does not prove that the curve is the original signal.

Under the ideal conditions of the sampling theorem — a bandlimited signal, sufficiently fast sampling, infinitely precise sample values, and ideal reconstruction — the signal can be recovered from its samples. However, quantization, noise, clipping, lost samples, or aliasing that already occurred can make the original information **impossible to recover completely**.

In many applications, reconstructing the original physical signal is unnecessary. An alert program only needs to know "temperature exceeded threshold", speech recognition needs acoustic features, and a camera system needs object detection. **What constitutes an adequate representation** depends directly on the processing goal.

## 11. At Which Stages Can Discrepancies Arise?

When digital data does not match the measured phenomenon, do not assume every error is caused by "too few bits." Identify which layer introduced the discrepancy.

| Phenomenon | Stage Involved | Manifestation | What to Check |
| --- | --- | --- | --- |
| **Aliasing** | Sampling and pre-sampling filtering | Fast signal looks slow; moiré patterns in images | Signal frequency components, `f_s`, anti-alias filter |
| **Quantization error** | Quantization | Many nearby values collapse to the same code | Bit depth, range, step size `\Delta` |
| **Clipping / saturation** | Measurement range or representation | Signal peaks flat-topped at max/min value | Input amplitude, sensor/ADC span |
| **Sensor noise and bias** | Physical measurement | Samples fluctuate or show offset under near-constant conditions | Noise shielding, calibration, device specs |
| **Timing error (jitter)** | Clock and sampling schedule | Measurement times drift from expected ticks | Clocks, actual timestamps, real-time capability |
| **Misdecoding** | Format and protocol | Nonsensical values, wrong sign, swapped bytes, or wrong units | Signedness, endianness, scaling factor, protocol version |
| **Lost / duplicate samples** | Buffers, storage, network | Gaps, repeated data, wrong order | Sequence numbers, timestamps, integrity checks, retries |
| **Lossy compression** | File/stream encoder | Lost detail or artifacts | Compression algorithm, bitrate, quality settings |

Errors can compound. For instance, a noisy sensor might also be sampled too slowly; increasing bit depth will solve neither issue. Rely on **empirical measurements and signal models** to isolate the root cause.

## 12. Connections to Operating Systems, Networks, and Databases

Digitization creates storable and transmittable data. From there, efficiency and correctness depend on other system layers.

### Operating Systems and Buffers

If a device generates 192,000 bytes of PCM per second and a process cannot keep up, buffers can overflow. An operating system does not always guarantee user-space code runs at exact 1/48,000-second intervals; audio applications typically rely on hardware, drivers, and properly sized buffers. When actual sampling intervals are uneven, examine **jitter, timestamps, and dropped samples**.

### Data Networks

When streaming remotely, usable throughput must accommodate the data rate plus protocol overhead. Networks also exhibit latency, latency variation (**network jitter**), packet loss, duplication, and reordering. **Packet transmission jitter** differs from **sampling-time jitter**: the former concerns arrival time at the receiver, while the latter concerns when the signal was measured. The two concepts should not be used interchangeably.

### Databases

For sensors, a record typically needs a sensor key, timestamp, value, unit/format, and calibration info. Storing 1 million rows does not enable accurate queries if the data fails to identify which samples belong to which sensor or timestamp. Systems can use device-and-time indexes, retention policies, windowed aggregations, and gap detection. Those design choices relate to the **volume and semantics of digital representations**, without altering the original physical phenomenon.

### Algorithms and Complexity

With `N` samples collected, computing a direct average examines `N` values, typically `O(N)` time. A streaming algorithm processing each sample as it arrives can maintain a running sum and count in `O(1)` memory for a simple arithmetic mean. However, averaging hides brief spikes; detecting spikes requires choosing a different model and analysis method. **How data is represented** and **what question is asked** jointly determine appropriate data structures and algorithms.

## 13. Common Misconceptions

### Misconception 1: "Sampling directly turns a signal into bits"

Sampling only selects instants/positions. **Quantization** divides the value domain into finite levels, and **encoding** turns those levels into bits. When debugging errors, identify which stage failed.

### Misconception 2: "High bit depth compensates for slow sampling"

False. Bit depth addresses amplitude value discrimination; sampling rate addresses temporal/spatial discrimination. Aliasing that has already occurred cannot be fixed by storing more bits per sample.

### Misconception 3: "Choosing `f_s = 2f_{\max}` is always enough"

The sampling theorem relies on bandlimiting and reconstruction assumptions. Sitting right at the boundary leaves no room for real filters and can encounter edge-case phase issues. In practice, consider the **real input signal, filters, and transition band**, typically choosing `f_s` above the ideal minimum.

### Misconception 4: "Resolution equals accuracy"

A 16-bit ADC has more codes than a 12-bit one, yet it is not guaranteed to measure closer to the true physical value if the sensor has bias, heavy noise, or improper calibration.

### Misconception 5: "Being able to read a number means understanding the data"

The code `2048` is meaningless without knowing bit width, signedness, scaling to physical units, measurement timestamp, and calibration state.

### Misconception 6: "Digitized data can perfectly reconstruct the original phenomenon"

True only in special models and conditions. Undersampling, quantization, clipping, lossy compression, and noise can remove unrecoverable information.

## 14. Practice Exercises

Before checking the hints, solve using formulas and state your assumptions clearly.

**Exercise 1 — Sampling period.** A sensor measures at `f_s=250` samples/second. How many milliseconds separate two ideal uniform measurements? In 20 seconds, how many samples does the device produce if it takes exactly 250 samples per second with no dropped samples?

**Exercise 2 — Audio size.** A mono PCM stream uses 16,000 samples/second at 16 bits/sample. Compute the bitrate and sample data size over 10 seconds (excluding headers and compression).

**Exercise 3 — Quantization step.** An ideal 10-bit ADC has a 0–5 V range. Under a uniform division into `2^{10}` intervals, what is the quantization step in mV? If increased to 11 bits while keeping the same range, how does the step change?

**Exercise 4 — Aliasing.** A 90 Hz sine wave is sampled at 70 samples/second. Find a frequency below 35 Hz that produces the exact same sample sequence (allowing an appropriate phase choice). Why does increasing from 8 to 16 bits/sample fail to fix this issue?

**Exercise 5 — Outdoor sensor.** An application wants to raise an alert when temperature rises sharply within a few seconds. The initial design stores only 10-minute averages. Identify at least two pieces of lost information and propose an appropriate measurement/storage change.

**Exercise 6 — Distinguishing quantities.** A sensor spec states "12-bit, 20 Hz, accuracy ±0.5 °C." Explain what each of the three parameters indicates and why you cannot derive the ±0.5 °C accuracy directly from the width of one code level.

### Reference Hints

- **Exercise 1:** `T_s=1/250=0.004` seconds = **4 ms**; there are **5,000 samples** in 20 seconds if the sample count is computed directly from the specified rate and observation interval.
- **Exercise 2:** `16,000×16×1=256,000` bits/second = **32,000 bytes/second**; over 10 seconds that is **320,000 bytes**, i.e., 320 kB decimal.
- **Exercise 3:** `5/1024≈0.004883` V = **4.883 mV**. With 11 bits: `5/2048≈2.441 mV`, half as large.
- **Exercise 4:** `90-70=20` Hz; the 90 Hz signal can alias to **20 Hz**. Increasing bit count only subdivides amplitude into more levels; it does not change the chosen sampling instants.
- **Exercise 5:** A 10-minute average can lose **peak height**, **peak timestamp**, or few-second rate of change. One must sample faster according to alert needs, store timestamps, and potentially run threshold detection on the data stream before aggregated storage.
- **Exercise 6:** 12 bits indicates a maximum of `4096` encoding levels; 20 Hz indicates a nominal sampling rate of 20 samples/second; ±0.5 °C is the measurement error spec under manufacturer-stated conditions. Resolution, rate, and accuracy are **three distinct aspects**.

## 15. Self-Check List When Designing a Digitization System

1. **What phenomenon is being measured?** What are the quantity, unit, measurement range, and acceptable error?
2. **How fast a variation must be preserved?** Have the signal's spectrum or change limits been analyzed and an appropriate sampling rate chosen?
3. **How is pre-sampling filtering handled?** Are there components above the Nyquist frequency that could cause aliasing?
4. **How many value levels need to be distinguished?** Are the bit depth and range sufficient; is there a risk of clipping?
5. **How are codes interpreted?** Are signedness, endianness, scaling, offset, units, and calibration documented?
6. **When was the data recorded?** Are actual timestamps and detection for missing/duplicate/late samples present?
7. **Can resources handle it?** Have bitrate, buffers, storage size, network bandwidth, and processing cost been calculated?
8. **What is the usage goal?** Signal reconstruction, trend display, peak detection, event recognition, or statistics only?
9. **Have boundary cases been tested?** Test zero level, near-maximum, out-of-range, noise, dropped samples, and frequencies near/beyond limits.

Discrete representation is how a phenomenon or piece of information is converted into units that computers can store and process. **Sampling** determines which instants/positions are kept; **quantization** determines which value levels are distinguished; **encoding** determines how those levels are represented as bits. Properly understanding these three steps helps choose suitable data structures and algorithms, budget resources, detect errors, and avoid over-interpreting the numbers a program displays.
