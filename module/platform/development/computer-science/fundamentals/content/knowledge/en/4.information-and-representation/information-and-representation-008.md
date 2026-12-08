# Representing Images, Audio, and Sampling Trade-Offs

A photograph taken with a phone and a voice clip recorded on a microphone share a key trait: the physical world contains near-continuous variations, whereas computers store and process **discrete values encoded in bits**. From light to pixels, and from sound waves to PCM samples, digital data is produced through a series of choices. Each choice impacts **fidelity, storage size, processing time, latency, and network transmissibility**.

This topic sits at the intersection of mathematics, computational thinking, and computer systems. To design an online learning app that serves lecture slides, records speech, or streams video, we must understand not only file formats but also **what information is preserved, what is lost, and why**.

## 1. From Physical Phenomena to Digital Representation

An image captures the distribution of light across space and often over time. Sound is pressure variation over time, converted by a microphone into an electrical signal. A computer does not directly store "light" or "sound"; it stores values representing measurement outcomes.

A general model:

~~~text
Physical phenomenon
    |
    v
Sensor: light -> electrical signal / pressure -> electrical signal
    |
    v
Signal conditioning and pre-sampling filtering (if needed)
    |
    v
SAMPLING: choose positions or instants to measure
    |
    v
QUANTIZATION: map measured values to discrete levels
    |
    v
ENCODING: represent values, channels, and format info as bits
    |
    v
Compression / packaging / storage / networking / decoding / rendering
~~~

Steps may be performed in hardware, software, or both. Digital devices may already integrate filtering, sampling, and analog-to-digital conversion (ADC) before the application receives any data.

Three concepts to distinguish:

| Concept | Question | Example |
| --- | --- | --- |
| **Sampling** | **Where** and **when** to measure? | 48,000 audio samples per second; image 1,920 pixels wide by 1,080 high. |
| **Quantization** | At **what level** is each measured value represented? | 8 bits for one color channel, 16 bits for one PCM sample. |
| **Encoding / compression** | Into **which bits** are those values packed? | PCM/WAV, PNG, JPEG, FLAC, AAC. |

These concepts are related yet non-interchangeable. **Increasing sample count** does not automatically make **each sample more accurate**. **Increasing bit depth** cannot recover details missed due to overly sparse sampling. **Compression** may preserve data losslessly upon decoding or discard additional information depending on the algorithm.

## 2. Sampling and Quantization: Two Orthogonal Resolution Axes

### 2.1. Temporal Sampling

Denote a continuous audio signal by \(x(t)\). Measuring uniformly in time at sampling rate \(f_s\) (in Hz, i.e., samples/second) produces the sequence:

\[
x[n] = x\!\left(\frac{n}{f_s}\right),\qquad n=0,1,2,\ldots
\]

The time interval between two samples is:

\[
\Delta t=\frac{1}{f_s}.
\]

For instance, \(f_s=48\,000\) Hz means each channel takes 48,000 samples per second; two samples are spaced about \(20.83\) microseconds apart. This is the **measurement rate**, not the bit count per sample or the pitch frequency of the sound itself.

### 2.2. Spatial Sampling

For images, continuous brightness over a plane can be modeled by \(I(x,y)\). Sampling produces values on a grid:

\[
I[i,j]=I(i\Delta x,j\Delta y),
\]

where \(\Delta x,\Delta y\) are spacings between sample positions along the two axes. In practice, a sensor pixel integrates light over **a physical area and an exposure interval**, so "point sampling" is an idealization. Optical filters and image processing pipelines also affect the result.

A 1,920 × 1,080 image has \(1,920\times1,080=2,073,600\) pixel positions. That figure describes **the sample grid size of the represented image**, not by itself the sharpness of the lens, sensor noise level, or visual quality.

### 2.3. Amplitude Quantization

After sampling, measured values must be assigned to a finite set of levels. With \(b\) bits per sample/channel, there are at most:

\[
L=2^b
\]

distinct representation levels.

| Bit depth per sample/channel | Levels | Meaning |
| --- | ---: | --- |
| 1 bit | 2 | Two distinct states. |
| 8 bits | 256 | Common per RGB channel in standard images. |
| 10 bits | 1,024 | Finer levels per channel in capable photo/video workflows. |
| 16 bits | 65,536 | Standard for audio PCM sample representation. |
| 24 bits | 16,777,216 | Used in high-depth PCM or imaging workflows. |

With uniform quantization over \([a,b]\), the quantization step approximates interval width divided by level count or interval count, depending on the mapping rule. Ideal rounding error per sample with step \(\Delta\) does not exceed \(\Delta/2\), **provided the input stays within the representable range without clipping**. When signals exceed bounds, **clipping** occurs and error can grow much larger.

Simple example: mapping a normalized brightness value in \([0,1]\) to 8 bits:

~~~python
def to_u8(value):
    value = min(1.0, max(0.0, value))  # Clamp to range
    return round(value * 255)


assert to_u8(0.0) == 0
assert to_u8(1.0) == 255
assert to_u8(0.5) == 128
~~~

This is an educational model of **quantization**, not the full brightness, gamma, or color-profile pipeline of real imaging.

## 3. Image Representation: Pixels, Color Channels, and Resolution

### 3.1. What Does a Pixel Contain?

In an 8-bit **grayscale** image, each pixel usually holds one value from 0 to 255 representing gray level under an encoding convention. In an 8-bit/channel **RGB** image, each pixel holds three values for red, green, and blue:

~~~text
RGB Pixel (8 bits per channel)
  R = 255
  G = 128
  B =   0

=> 3 channels × 8 bits = 24 bits of color data per pixel
~~~

Images may also include an **alpha** channel describing opacity/coverage, or use other color spaces and encodings like YCbCr. In video, color components are often **chrominance subsampled** (*chroma subsampling*) relative to luminance to save data. Never assume every real image stores exactly three RGB bytes per pixel.

**Numeric values alone are insufficient to determine displayed color accurately.** You need the color space, transfer function (e.g., sRGB), gamut, white point, and how the display turns values into light. Identical RGB triples under different profiles or color transforms can produce different physical colors.

### 3.2. Pixel Resolution Does Not Equal Quality

Factors affecting the final outcome include:

- **Pixel grid dimensions:** number of sample locations horizontally and vertically.
- **Optics and sensor quality:** lens sharpness, noise, light-gathering limits.
- **Dynamic range:** span of brightness levels recordable usefully before drowning in noise or saturating.
- **Bit depth and color encoding:** number of stored levels and their mapping rules.
- **Filtering, denoising, interpolation, and compression:** how software produces the final image.
- **Viewing conditions:** screen size, pixel density, viewing distance.

For example, scaling dimensions from 640 × 480 to 1,280 × 960 multiplies pixel count **fourfold**, because both axes double. Yet merely upscaling an existing 640 × 480 image via interpolation **cannot recover physical detail that was never captured**.

### 3.3. Raster Images vs. Vector Graphics

**Raster** graphics use pixel grids, suited to photographs and sensor captures. **Vector** graphics represent objects geometrically using points, lines, curves, and fills, suited to icons, diagrams, and typography in many contexts.

For example, a vector circle stores center, radius, and fill color. When displayed at another resolution, the system **rasterizes** that geometry onto the new pixel grid. An existing raster image must be **interpolated** when changing grids; crisp edge geometry cannot be inferred perfectly just by adding pixels.

In a learning platform, scanned book pages are typically raster, whereas algorithm diagrams can stay in vector format so they stay crisp when zoomed.

### 3.4. Estimating Uncompressed Image Size

For **8-bit/channel RGB raster, no alpha, no padding, uncompressed**, the formula is:

\[
S_{\text{image}}=W\times H\times 3\ \text{bytes}.
\]

A 1,920 × 1,080 image:

\[
S=1\,920\times1\,080\times3
=6\,220\,800\ \text{bytes}
\approx 5.93\ \text{MiB}.
\]

Here \(1\ \text{MiB}=1,048,576\) bytes, whereas \(1\ \text{MB}=1,000,000\) bytes. File sizes of PNG/JPEG/AVIF can differ drastically due to compression, content complexity, codec settings, and metadata. The formula above **does not predict JPEG file size**.

## 4. Audio Representation: Samples, Channels, and PCM

Sound can be viewed as a pressure wave varying over time. Microphones and circuitry generate an analog signal; after filtering and conversion, a digital audio channel consists of a sequence of samples at regular intervals.

### 4.1. Sample Rate, Bit Depth, and Channels Are Three Distinct Parameters

| Parameter | Meaning | Example |
| --- | --- | --- |
| **Sample rate** \(f_s\) | Samples per second **per channel** | 44.1 kHz or 48 kHz. |
| **Bit depth** \(b\) | Bits used to store one PCM sample/channel | 16 or 24 bits. |
| **Channels** \(c\) | Number of simultaneous audio streams | Mono: 1; stereo: 2. |
| **Duration** \(T\) | Signal length in time | 60 seconds. |
| **Codec / format** | How data is encoded, packaged, and possibly compressed | PCM in WAV, FLAC, AAC. |

**PCM** (*Pulse Code Modulation*) stores a sequence of quantized amplitude samples. Samples may use signed integers or floating-point formats; "16-bit PCM" usually means 16-bit signed integer samples.

Stereo does not mean "double bit depth"; it means **two audio channels**, each with its own sample sequence. 48 kHz does not mean the audio has a pitch frequency of 48 kHz; it is the sampling cadence.

### 4.2. Uncompressed PCM Size

With \(b\) bits per sample per channel, \(c\) channels, and sample rate \(f_s\), the raw audio bitrate is:

\[
R_{\text{PCM}}=f_s\times b\times c\quad(\text{bits/s}).
\]

For duration \(T\) seconds and \(b\) a multiple of 8, raw sample data size is:

\[
S_{\text{PCM}}=\frac{f_s\times b\times c\times T}{8}\quad(\text{bytes}).
\]

Example lecture recording: **60 seconds, 48 kHz, stereo, 16-bit PCM**:

\[
R=48\,000\times16\times2=1\,536\,000\ \text{bits/s}
\]

\[
S=48\,000\times16\times2\times60/8
=11\,520\,000\ \text{bytes}\approx10.99\ \text{MiB}.
\]

This is the **raw PCM sample size**, excluding container headers and metadata, and does not apply directly to compressed audio like AAC or Opus. Switching from stereo to mono with other parameters unchanged halves raw sample size; that can be sensible for a single speaker's voice, though unsuitable when spatial stereo information is needed.

### 4.3. Bit Depth Does Not Govern Every Quality Aspect

Higher bit depth allows more quantization levels. For ideal uniform quantization of a full-scale sine wave, the signal-to-quantization-noise ratio is commonly approximated by:

\[
\mathrm{SQNR}\approx6.02b+1.76\ \mathrm{dB}.
\]

At 16 bits, the ideal model gives roughly 98 dB. This **does not guarantee** a 16-bit file actually achieves 98 dB of real dynamic range: microphone noise, preamp noise, room ambience, clipping, filtering, and signal processing all affect the outcome. In audio production, 24 bits can help with headroom and processing; that does not mean every listener hears a difference under all playback conditions.

## 5. The Sampling Theorem: Why Information Limits Exist

The core message of sampling theory is: **you cannot deduce an arbitrary continuous signal from finite samples without assumptions about the signal**.

For a continuous signal **bandlimited** to frequencies with magnitude below \(B\) Hz, uniform sampling at \(f_s>2B\) Hz permits ideal reconstruction from samples under the sampling theorem's conditions and with an appropriate reconstruction method.

\[
\boxed{f_s>2B}
\]

The threshold \(f_s/2\) is called the **Nyquist frequency** of the sampling system. At 48 kHz, the Nyquist frequency is 24 kHz. This does not mean sampling at 48,000 samples/second captures every component cleanly right up to 24 kHz without attenuation. Analog filters, sensor response, filter transition bands, and playback hardware all impose real-world limits.

**Important:** the theorem does not say raising sample rate automatically makes every recording sound better. It states the condition to recover **a bandlimited signal** from ideal samples. If the source is already noisy, distorted, or clipped, taking more samples will not cure those defects.

### 5.1. Aliasing: High Frequencies Masquerading as Low Frequencies

When sampling too sparsely relative to signal frequencies, multiple distinct continuous waves can produce **the exact same sample sequence**, making it impossible to distinguish them from the digital data alone.

Consider the signal:

\[
x(t)=\sin(2\pi\cdot 9000t)
\]

sampled at \(f_s=12\,000\) Hz. The sample values are:

\[
x[n]=\sin\!\left(2\pi\cdot\frac{9000}{12000}n\right)
=\sin(1.5\pi n).
\]

Since \(1.5\pi n = 2\pi n - 0.5\pi n\), for integer \(n\):

\[
\sin(1.5\pi n)=-\sin(0.5\pi n).
\]

Thus, samples of a **9 kHz** sine wave match samples of an inverted **3 kHz** sine wave. Looking only at the sample sequence without extra assumptions, we cannot tell which original wave produced it. The 9 kHz component has **aliased** into the lower frequency band.

A pure Python illustration:

~~~python
from math import sin, pi

sample_rate = 12_000
samples_high = [
    sin(2 * pi * 9_000 * n / sample_rate)
    for n in range(12)
]
samples_low_inverted = [
    -sin(2 * pi * 3_000 * n / sample_rate)
    for n in range(12)
]

assert all(
    abs(a - b) < 1e-10
    for a, b in zip(samples_high, samples_low_inverted)
)
~~~

Two distinct continuous signals yielding identical numbers is the fundamental reason why **information lost to aliasing cannot be reliably recovered from recorded samples**.

### 5.2. Where Does the Anti-Aliasing Filter Go?

The standard solution is **low-pass filtering before reducing or performing sampling**, sufficiently attenuating components that could fold into the desired band:

~~~text
Signal with wide frequency components
       |
       v
Anti-aliasing filter
       |
       v
Sample at rate fs
       |
       v
Digital data with useful bandwidth matching fs
~~~

In recording hardware, filtering may sit in the analog path before the ADC alongside *oversampling* converters. When **reducing the sample rate of already-digital data**, apply appropriate digital low-pass filtering **before dropping samples**.

Because real filters lack infinitely sharp cutoffs, engineers leave a **transition band** between the passband and stopband. This trades off usable bandwidth, filter complexity, phase/amplitude distortion, and latency.

### 5.3. Upsampling After Recording Does Not Create Original Detail

If an 8 kHz signal was sampled at 12 kHz without proper filtering, an aliased component may appear at 4 kHz in the samples. **Interpolating up to 48 kHz** merely synthesizes values between samples per the algorithm's reconstruction assumptions; it cannot reconstruct components that already exceeded the Nyquist limit earlier.

Increasing sample density during **acquisition** can preserve wider bandwidth if sensors and filters support it; increasing density via **post-capture interpolation after information loss** is something else entirely.

## 6. Aliasing in Images: Jaggies and Moiré Patterns

In images, the same issue occurs **spatially**. Fine stripes, window screens, woven fabrics, or diagonal edges can vary faster than the pixel grid can capture.

When sampled directly on too coarse a grid, fine details can:

- Disappear or turn into features with different orientation or scale.
- Produce **jaggies** (stair-stepping) along diagonal edges.
- Produce false **moiré** interference bands when two repeating patterns interact.

### 6.1. An Example of Binary Image Downsampling

Consider a 4 × 4 grayscale image with alternating dark and bright pixels:

~~~text
  0 255   0 255
255   0 255   0
  0 255   0 255
255   0 255   0
~~~

Downsampling to 2 × 2 by **taking only pixels at even coordinates** along both axes yields:

~~~text
0 0
0 0
~~~

The image turns completely dark even though half the original pixels were bright. This is **spatial aliasing** caused by sparse sampling and phase alignment.

If before shrinking we average each 2 × 2 block, the result is close to neutral gray:

~~~text
128 128
128 128
~~~

Python example:

~~~python
pixels = [
    [0 if (x + y) % 2 == 0 else 255 for x in range(4)]
    for y in range(4)
]

naive = [row[::2] for row in pixels[::2]]
averaged = [
    [
        round(sum(
            pixels[2 * y + dy][2 * x + dx]
            for dy in range(2)
            for dx in range(2)
        ) / 4)
        for x in range(2)
    ]
    for y in range(2)
]

assert naive == [[0, 0], [0, 0]]
assert averaged == [[128, 128], [128, 128]]
~~~

Box averaging is a simple filter model to **suppress rapid variations before downsampling**. It is not high-quality for all images: production resamplers may use different kernels, edge handling, scaling, and operate in **linear-light space** for better color accuracy. In sRGB images, directly averaging encoded pixel values is generally not equivalent to averaging physical light intensities.

### 6.2. Why Can't We Shrink Pixel Count While Keeping Every Detail?

Suppose an image has densely packed brightness variations. Reducing the number of sample positions forces us to discard or summarize part of that spatial variation. Trying to retain components finer than the new grid can **turn them into false patterns** rather than cleanly omitting them.

Hence, when generating a *thumbnail*, systems typically:

1. Filter content to attenuate spatial components finer than the target grid.
2. Resample onto the smaller pixel grid.
3. Encode/save the resized image.

The trade-off is a smoother, artifact-free smaller image with **less actual detail**. That works well for course catalog cards, yet cannot substitute for the original image when learners need to zoom in on tiny text.

## 7. Key Trade-Offs: Resolution, Bit Depth, Quality, and Size

### 7.1. Increasing Pixel Count or Sample Rate

Holding other factors constant:

- Doubling image **width and height** increases pixel count **fourfold**.
- Doubling PCM **sample rate** doubles samples/second and raw bitrate.
- Doubling audio **channels** doubles raw PCM data.
- Going from 8 to 16 bits **per sample** doubles raw data size while expanding representable levels from 256 to 65,536.

However, whether an increase brings meaningful improvement depends on **source characteristics, sensor limits, processing, and intended use**. A source lacking higher-frequency content does not automatically become more useful just by being sampled faster.

### 7.2. Comparison of Decisions

| Change | Potential Benefit | Cost / Limitation |
| --- | --- | --- |
| Increase image resolution | Captures or displays finer spatial detail when source supports it | Increases memory, processing time, transfer volume; bounded by optics and screen. |
| Increase image bit depth | Reduces quantization error in suitable pipelines, helpful for tonal editing | Increases raw size; requires format and color-pipeline support. |
| Increase audio sample rate | Represents wider high-frequency band or eases filter design in some workflows | Increases data and processing load; does not fix noisy sources. |
| Increase PCM bit depth | Adds amplitude resolution and headroom in suitable workflows | Increases raw data; final quality still depends on capture and playback. |
| Use mono instead of stereo | Halves raw storage and throughput | Loses spatial/channel differences. |
| Lossless compression | Shrinks size while restoring exact compressed-layer input | Compression ratio depends on content; adds compute and format cost. |
| Lossy compression | Substantially lowers bitrate in many cases | Discards unrecoverable information; may introduce artifacts. |
| Reduce resolution / sample rate | Reduces storage, bandwidth, processing cost | Loses detail; must filter properly to avoid aliasing. |

### 7.3. Distinguishing Sampling Loss from Compression Loss

For example, a voice recording captured at 48 kHz PCM can be compressed to **FLAC** (lossless) or **Opus/AAC** (lossy by codec design).

- **FLAC** reconstructs the exact input PCM sample sequence given to the encoder, yet cannot restore acoustic detail missed by the microphone or ADC.
- **Opus/AAC** uses perceptual audio models to discard less audible information, achieving lower bitrates; after decoding, the sample sequence generally **does not exactly match** the source sequence.
- **Resampling** or **requantization** are separate transformations that can occur before or after compression and introduce further loss if mishandled.

Similarly, PNG normally stores encoded raster pixel data losslessly, whereas standard JPEG uses lossy compression. A PNG file can be large or small depending on content complexity and file structure, so file size cannot be inferred from the extension alone.

## 8. Video Adds a Temporal Sampling Axis

Video is a sequence of image frames over time, usually accompanied by audio. Besides per-frame pixel density, there is **frame rate** (frames per second, fps).

For example, 1,920 × 1,080 video at 30 fps has:

\[
1\,920\times1\,080\times30=62\,208\,000
\]

represented pixel positions per second. Assuming **uncompressed 24-bit RGB** per position, raw pixel data is:

\[
62\,208\,000\times3
=186\,624\,000\ \text{bytes/s}
\approx186.62\ \text{MB/s}.
\]

This excludes audio, sync info, metadata, padding, or compression. Real video formats use color transforms, chroma subsampling, and spatial/temporal compression, yielding far lower bitrates than this raw RGB model.

### 8.1. Frame Rate and Motion Blur

At 30 fps, frames sit \(1/30\) second apart on average when steady; at 60 fps, that gap shrinks to \(1/60\) second. Higher fps portrays motion more smoothly and raises compute/bandwidth demands, yet does not automatically eliminate all blur.

**Motion blur** also depends on exposure time per frame. Shooting fast-moving subjects with a long shutter blurs each frame even at high fps. Conversely, very short exposures yield crisp single frames while motion appears choppy at low fps.

**Temporal aliasing** in video can make fast-spinning wheels look like they rotate slowly or backward. This is a relative of audio aliasing: the same set of discrete snapshots can match multiple different continuous motions.

### 8.2. Audio–Video Synchronization

An online lecture may capture 30 fps video and 48 kHz audio. The two streams have **different units and sampling cadences**, so the system must store timestamps, manage buffers, and synchronize playback.

If audio plays ahead of or behind the speaker's lip movements, users notice desync even though each stream decodes fine individually. This is a **time-representation and system-execution** problem, not merely a file format issue.

## 9. Choosing Parameters for a Learning Platform

There is no single "highest is best" setting for all content. Consider four media types in the same platform:

| Content Type | Priority | Questions to Resolve Before Choosing Settings |
| --- | --- | --- |
| Course thumbnail image | Fast loading, clear at display size | At how many pixels is it rendered? Are high-DPI variants needed for sharp screens? |
| Document image with tiny text or formulas | Legible when zoomed | Is the source sharp enough? Use high-res raster, PDF/vector, or multi-level zoom? |
| Voice recording | Clear speech, reasonable file size | Mono or stereo? Mic and room noise? Target codec, bitrate, and latency? |
| Online video lecture | Audio–video sync, stable on variable networks | Resolution, fps, bitrate, and adaptive bitrate switching? |

### 9.1. Case A — Generating Preview Thumbnails

Suppose a source image is 4,000 pixels wide while the UI renders it 400 pixels wide. Sending the full original image on every catalog load wastes resources.

A sensible strategy:

1. Determine display dimensions and target pixel densities.
2. Generate one or more target image sizes matching UI layout.
3. Apply anti-aliased downsampling to curb aliasing on text, diagonal lines, and textures.
4. Encode in a format suited to content type and device support.
5. Evaluate both legibility and byte size **on real platform images**.

Original images should still be retained if business needs require detailed zooming or future re-exports. Thumbnail generation is a **representation transform to save resources**, not creating new detail.

### 9.2. Case B — Recording a Lecture

Suppose we record a lecturer speaking in a classroom. For speech where storage efficiency matters, mono may suffice if spatial separation is unnecessary. Capture PCM with suitable settings, then compress using an audio codec matching quality, device, and platform needs.

Check microphone quality, gain levels, clipping, noise floor, and room acoustics before raising sample rate or bit depth. Raising sample rate from 48 kHz to 96 kHz **doubles raw PCM data** for the same channels and bit depth, yet does not guarantee clearer speech if the mic or room is the bottleneck.

### 9.3. Case C — Streaming Lectures Over a Network

The application must balance three goal groups:

- **Perceived quality:** is slide text legible, voice clear, motion natural?
- **Bandwidth and latency:** can learners' networks keep up without excessive rebuffering?
- **System cost:** CPU/GPU encoding–decoding, buffer memory, storage, and server/CDN bandwidth.

Multiple quality tiers can be produced for adaptive switching under varying network conditions. Still, exact choices should be driven by measurements — stall rate, startup delay, text clarity, and resource utilization — rather than chasing 1080p or 60 fps blindly.

## 10. Latency: Trade-Offs Beyond Storage Size

When processing audio in sample blocks (*buffers*), the duration of one block is:

\[
T_{\text{buffer}}=\frac{N}{f_s},
\]

where \(N\) is **samples per channel** in one block. For example, at 48 kHz:

| Block size | Audio duration in block |
| ---: | ---: |
| 128 samples | \(128/48,000\approx2.67\) ms |
| 256 samples | \(\approx5.33\) ms |
| 1,024 samples | \(\approx21.33\) ms |

This is only the **sample duration held in one buffer**, not a guarantee of end-to-end device audio latency. Actual latency also includes ADC/DAC conversion, OS scheduling, drivers, codecs, buffer counts, and network transit.

Smaller blocks reduce collection wait time and improve responsiveness, yet raise processing/syscall frequency, risking glitches if deadlines are missed. Larger blocks reduce scheduling overhead but increase buffering delay. This is a trade-off between **latency, processing efficiency, and stability**.

In video streaming, systems may also buffer frames for encoding, decoding, or smoothing network jitter. Thus, maximizing visual quality can conflict with real-time interactivity.

## 11. Common Mistakes When Reading Specifications

| Misleading Claim | More Accurate Reality |
| --- | --- |
| "More megapixels always means a better photo." | Resolution is one factor; lens, sensor, noise, processing, color, and display matter too. |
| "48 kHz means the recording contains 48 kHz sound." | 48 kHz is **samples/second/channel**; the Nyquist limit is 24 kHz under uniform sampling. |
| "24-bit always sounds better than 16-bit." | Bit depth increases amplitude levels; perceived quality depends on source, chain, gear, and listening environment. |
| "Sparse sampling only loses detail without creating new errors." | **Aliasing** can appear: false patterns or frequencies from components exceeding grid capability. |
| "Upscaling an image 4× adds detail." | Interpolation adds pixels, not unrecorded physical information. |
| "Lossless compression means zero physical information loss." | It restores only **codec input data** exactly; prior losses remain. |
| "Image dimensions determine JPEG file size." | Dimensions, content, quality setting, color, and metadata all affect size. |
| "Audio bitrate is sample rate." | Bitrate is bits/second; sample rate is samples/second/channel. |
| "Upsampling after recording fixes aliasing." | Once aliased during capture, the original signal cannot be uniquely deduced from those samples. |
| "Higher fps always removes motion blur." | Motion blur also depends on shutter exposure time and frame processing. |

## 12. Systematic Reasoning When Designing Representations

Before picking parameters, follow a verifiable sequence:

### Step 1 — Describe the Signal to Preserve

Is it speech, music, photography, small text, or motion video? What information must users distinguish? For example, whiteboard photos must preserve **stroke sharpness and character contrast**; voice notes prioritize **speech intelligibility**.

### Step 2 — Identify Sampling Strategy and Assumptions

What is the signal's useful bandwidth? Does the image contain patterns finer than target pixels? Is pre-filtering needed before downsampling audio or resizing images? Never assume original signals are fully recoverable without bandlimiting assumptions.

### Step 3 — Choose Bit Depth and Value Representation

Ask which levels each sample must distinguish, whether clipping could occur, whether editing headroom is needed, and how color or PCM formats are specified. Remember **bit depth** and **sample rate** solve different problems.

### Step 4 — Estimate Raw Cost

Use pixels × bits/channel × channels, or samples/second × bits/sample × channels × duration. State units explicitly: bits, bytes, MB, MiB. This estimate grounds bandwidth/memory budgets before measuring codec and container effects.

### Step 5 — Select Filtering, Compression, and Transport

Apply anti-aliasing filtering when downsampling. Choose codecs and evaluate loss on representative content. For networks, account for latency, buffering, adaptive bitrates, and client support.

### Step 6 — Measure Both Quality and Operations

Do not measure file size alone. Check text legibility, image detail, compression artifacts, speech clarity, A/V sync, load time, CPU, RAM, and network usage.

## 13. Guided Exercises

### Exercise 1 — Computing Image Size

A 1,280 × 720 raster image, 8-bit/channel RGB, no alpha, no padding, uncompressed: how many bytes are needed for pixel data?

**Solution:** \(1,280\times720\times3=2,764,800\) bytes, roughly \(2.64\) MiB. With an 8-bit alpha channel, raw data becomes \(1,280\times720\times4=3,686,400\) bytes. Actual file size also depends on format and container structure.

### Exercise 2 — Computing PCM Bitrate

Mono audio, 44.1 kHz, 16-bit PCM, 10 seconds duration: what are its bitrate and raw sample data size?

**Solution:**

\[
R=44,100\times16\times1=705,600\ \text{bits/s}.
\]

\[
S=705,600\times10/8=882,000\ \text{bytes}.
\]

Switching to stereo with the same settings doubles raw sample data to 1,764,000 bytes for 10 seconds.

### Exercise 3 — Detecting Aliasing

A 9 kHz sine wave is sampled at 12 kHz. What is the Nyquist frequency? Can exact reconstruction of the original wave be guaranteed?

**Solution:** Nyquist is \(12/2=6\) kHz. The 9 kHz component exceeds the limit and can alias to 3 kHz with phase inversion in the analyzed representation. The original wave cannot be uniquely reconstructed from samples without extra assumptions.

### Exercise 4 — Does 4K Double 1080p Data?

Suppose 4K UHD is 3,840 × 2,160 and Full HD is 1,920 × 1,080, with identical channel count and bit depth. What is the pixel count ratio?

**Solution:** each dimension of 4K UHD doubles Full HD, so total pixel count **quadruples (4×)**. **Raw pixel** data also quadruples under identical storage layout. Compressed size may not scale by exactly 4×.

### Exercise 5 — Downsampling a Signal

A 48 kHz digital recording contains a 15 kHz component. To reduce it to 24 kHz, can we simply keep every second sample?

**Solution:** not directly if you want to avoid aliasing. The new sample rate has a 12 kHz Nyquist limit, whereas 15 kHz exceeds it. Apply a low-pass filter before downsampling; real filters need an appropriate transition band and stopband attenuation.

### Exercise 6 — Choosing Images for Study Materials

Two images both have resolution 1,920 × 1,080. Image A was shot with camera shake and blurry text; Image B is sharp with good contrast. Can we conclude they provide equal text-reading information?

**Solution:** no. Identical pixel grids do not imply equal useful information. Shake, blur, noise, focus, contrast, sensor quality, and compression all affect legibility.

### Exercise 7 — Computing Buffer Duration

An audio system processes chunks of 240 samples/channel at 48 kHz. How many milliseconds of audio does each chunk hold?

**Solution:** \(240/48,000=0.005\) seconds, or **5 ms**. That is the sample duration inside one buffer; end-to-end latency includes additional components.

### Exercise 8 — Compression and Representation Conversion

An original 4,000 × 3,000 image is properly filtered and resized to 800 × 600, then saved as PNG. Does the PNG file retain enough information to restore the exact original 4,000 × 3,000 image?

**Solution:** no. PNG can preserve the **generated 800 × 600 image** losslessly, but the prior downsampling step already discarded or blended information. Lossless compression cannot invert a lossy downsampling step.

## 14. Connections to Other Areas of Computer Science

| Foundational Concept | Connection to Sampling and Representation |
| --- | --- |
| **Functions and sequences** | Continuous signal \(x(t)\) becomes sequence \(x[n]\); images are represented by 2D arrays. |
| **Binary numbers and data structures** | Quantized samples are encoded in bits; images are pixel arrays; PCM is a time-series sample array. |
| **Algorithms** | Filtering, interpolation, resampling, color transforms, compression, decompression. |
| **Complexity** | Higher-pixel images and higher-sample-rate audio demand more computation and memory; codecs carry distinct costs. |
| **Operating systems and hardware** | Drivers, ADC/DAC, GPU, buffers, and real-time threads govern capture and playback. |
| **Databases and storage** | Metadata, image variants, thumbnails, and media files must be organized, backed up, and retrieved. |
| **Networks** | Bitrate, bandwidth, latency, jitter, buffering, and sync determine streaming experience. |
| **Testing and specification** | Quality should be specified by measurable targets such as text legibility, speech clarity, and startup delay. |

### Mental Framework

~~~text
Which signal must be preserved?
        |
        v
Sampled densely enough and filtered against aliasing?
        |
        v
Bit depth sufficient for required precision?
        |
        v
Color / channel / codec representation suitable?
        |
        v
Storage, transfer, compute, and latency costs acceptable?
        |
        v
Measure again on real data and target hardware
~~~

Key takeaway: **sampling determines information density in time or space; quantization determines measurement value granularity; encoding and compression determine how they are stored and transmitted**. Together, these choices create unavoidable trade-offs between retained information and required resources. Understanding the differences leads to sound decisions for images, audio, video, and real systems—instead of assuming "more pixels, more kHz, or more bits is always better."
