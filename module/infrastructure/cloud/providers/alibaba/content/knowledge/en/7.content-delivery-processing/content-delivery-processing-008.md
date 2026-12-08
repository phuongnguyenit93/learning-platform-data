# Overview of Video Processing, Live Streaming, and Video on Demand Services

## 1. Why Do We Need a Video Processing and Delivery System?

An online learning platform may need to stream pre-recorded lectures, broadcast live events to thousands of students, save recordings for replay, and clip highlight reels. An e-commerce site may need product videos, live shopping broadcasts, and short clips afterward. Simply uploading an MP4 file to an application server forces the system to handle large uploads, multi-device transcoding, thumbnail extraction, playback authorization, wide-area distribution, piracy deterrence, quality telemetry, and billing management on its own.

**Alibaba Cloud** offers specialized services to separate these responsibilities into dedicated stages. Within the **CLOUD_PROVIDERS_ALIBABA** module, learners build and run applications across accounts, RAM, VPC, ECS, OSS, databases, containers, serverless, event integration, monitoring, and cost control. This lesson in the **Content Delivery and Processing** chapter shows how to connect these video components into an operable architecture.

After this lesson, you will be able to:

- Distinguish **Video on Demand (VOD)** from **Live streaming** and **job/workflow media processing**.
- Describe the roles of **ApsaraVideo VOD**, **ApsaraVideo Live**, **ApsaraVideo Media Processing (MPS)**, **Intelligent Media Services (IMS)**, **OSS**, and **CDN**.
- Diagram the pipelines *upload → transcode/package → review → publish → playback*, *ingest → real-time processing → distribution*, and **Live-to-VOD**.
- Explain containers/codecs, bitrates, ABR, HLS, RTMP, SRT, RTS, latency, and CDN caching at an architectural level.
- Design upload/playback credentials, signed URLs, RAM policies, content moderation, data protection, and secure callback ingestion.
- Interpret video playback metrics, troubleshoot ingest/playback/transcoding failures, and model costs.
- Select appropriate services for an online learning or live e-commerce scenario.

**Scope:** this is an architectural overview. Commands, URLs, IDs, and numbers in examples are illustrative; no live video or cloud service is deployed by reading this document.

## 2. Map of Video Services on Alibaba Cloud

| Service | Primary Role | When to Consider |
| --- | --- | --- |
| **ApsaraVideo VOD** | Manages on-demand media lifecycle: upload, storage, transcoding, thumbnails/review, CDN, playback | Recorded courses, product videos, clip libraries, replay archives |
| **ApsaraVideo Live** | Receives live streams (*ingest*), processes in real time, distributes to viewers | Webinars, events, live shopping, broadcasts |
| **ApsaraVideo Media Processing (MPS)** | Runs media processing jobs or workflows on video/audio files, typically reading/writing OSS | Custom media pipelines needing multi-format output, watermarks, snapshots, packaging, or OSS integration |
| **Intelligent Media Services (IMS)** | Rich content production and editing, timelines, effects, templates, AI tasks | Highlight clipping, promo videos, subtitles, batch editing, repurposing livestreams |
| **Object Storage Service (OSS)** | Stores source objects, outputs, and recordings when architecture uses buckets | Durable file store, MPS inputs/outputs, or Live recordings |
| **CDN / video delivery network** | Moves content close to viewers, offloading origins and long-haul bandwidth | Geographically dispersed viewers |
| **ApsaraVideo Player SDK** | Plays video and integrates supported auth/formats and QoE telemetry | Web/mobile needing reliable playback and supported protection modes |
| **RAM, KMS, SLS, CloudMonitor, MNS** | Permissions, keys, logs, metrics, callbacks/events | Operational and security backbone of the pipeline |

**Product boundaries:** MPS typically reads files from OSS and runs processing jobs, whereas VOD bundles a media library, upload credentials, `VideoId` management, and playback. IMS specializes in *production/editing* and does not automatically replace VOD or Live as the viewer delivery system. Because capabilities overlap, select services based on inputs, outputs, permissions, and operational model rather than forcing every product into one pipeline.

~~~mermaid
flowchart TB
    Creator["Content creator / camera / OBS"] --> Choice{"Pre-existing file or live stream?"}
    Choice -->|Existing file| VOD["ApsaraVideo VOD"]
    Choice -->|Live stream| LIVE["ApsaraVideo Live"]
    OSS["OSS: media source"] --> MPS["ApsaraVideo Media Processing"]
    MPS --> OSSOUT["OSS: output files"]
    VOD --> VODCDN["CDN / VOD playback"]
    LIVE --> LIVECENTER["Live center: real-time processing"]
    LIVECENTER --> LIVECDN["Live acceleration / playback"]
    LIVECENTER --> REC["Record → VOD or OSS"]
    REC --> VOD
    VOD --> IMS["Intelligent Media Services: edit when needed"]
    IMS --> VOD
    VODCDN --> USER["Viewer player"]
    LIVECDN --> USER
    OSSOUT --> DIST["Separate CDN/website if configured"]
    DIST --> USER
~~~

This is a logical model—it does not imply integrations between two services turn on automatically. For every connection, verify **Region** support, formats, access permissions, link settings, and real pricing.

## 3. Foundational Media Concepts

| Term | Meaning | Why It Matters |
| --- | --- | --- |
| **Container** | Packaging format holding audio, video, and metadata; e.g., MP4, FLV, MPEG-TS | A container does not imply a single fixed codec |
| **Video codec** | Video compression algorithm: H.264/AVC, H.265/HEVC, AV1 per support | Governs compatibility, quality, encoding cost |
| **Audio codec** | Audio compression such as AAC | Must match target devices and playback stack |
| **Bitrate** | Media data rate per second, e.g., 2 Mbps | Affects visual quality, buffering, and traffic fees |
| **Resolution** | Frame dimensions 720p/1080p/4K | Drives bandwidth, encode compute, and device support |
| **Frame rate (fps)** | Frames per second | Smoothness and processing cost |
| **GOP / keyframe interval** | Interval between keyframes | Impacts seeking, HLS segmentation, and Live latency |
| **Transcoding** | Decoding and re-encoding into another codec/bitrate/resolution | Produces renditions for diverse networks |
| **Transmuxing / packaging** | Repackaging without necessarily re-encoding codecs | Creates MP4, HLS, or DASH per product support |
| **ABR (adaptive bitrate)** | Player switches renditions dynamically with network conditions | Prevents stalling as bandwidth fluctuates |
| **CDN POP/edge** | Delivery point close to viewers | Shortens distance to fetch files/segments from origin |
| **Origin** | Authoritative media source queried by CDN | Must enforce access control and monitor cache misses |

A "1080p MP4" file is not guaranteed to play on every device: its internal codec might lack browser support. Transcoding to H.264 + AAC in MP4 or HLS broadens compatibility, though target devices and Alibaba Cloud's supported codec/format lists must still be verified at deployment time.

### 3.1. Renditions and ABR

One source video can yield three illustrative renditions:

| Rendition | Illustrative Resolution | Illustrative Total Bitrate | Typical Target Network |
| --- | --- | --- | --- |
| Low | 360p | 0.5 Mbps | Weak connections |
| Medium | 720p | 1.5 Mbps | Typical mobile/Wi-Fi |
| High | 1080p | 3 Mbps | Stable Wi-Fi or broadband |

The player reads a **manifest** to pick a rendition and switches dynamically based on bandwidth and buffer health. Bitrates in the table are neither mandatory defaults nor universal optima; quality depends on motion complexity, codec, fps, and goals.

~~~text
Source video
  ├── encode 360p / 0.5 Mbps ──┐
  ├── encode 720p / 1.5 Mbps ──┼── packager → HLS manifest + segments
  └── encode 1080p / 3 Mbps  ──┘                 ↓
                                            CDN → ABR player
~~~

Generate only the renditions you actually need. Encoding every tier from 240p to 4K wastes cost if the source is low quality or target devices cannot decode it.

## 4. Video on Demand: ApsaraVideo VOD

**ApsaraVideo VOD** targets **pre-recorded files** or **saved recordings**: uploading, catalog management, automated processing, media lifecycle, playback URL/credential issuance, and CDN delivery.

### 4.1. Typical VOD Pipeline

~~~mermaid
sequenceDiagram
    participant U as Uploader
    participant APP as Application Backend
    participant VOD as ApsaraVideo VOD
    participant CDN as CDN
    participant P as Viewer/Player
    U->>APP: Request video upload
    APP->>VOD: API create upload authorization
    VOD-->>APP: VideoId + upload address/credential
    APP-->>U: Time-limited upload parameters
    U->>VOD: Upload media using credential
    VOD->>VOD: Transcode, snapshot, review when configured
    VOD-->>APP: Upload/transcode completion callbacks
    APP->>APP: Update video status
    P->>APP: Request authorized playback
    APP->>VOD: Fetch playback credential/info
    APP-->>P: PlayAuth or appropriate URL
    P->>CDN: Fetch manifest/segments or file
~~~

Key stages:

1. **Preparation:** activate VOD, select a supported Region, configure storage, accelerated domains, and RAM permissions.
2. **Initialize upload:** backend calls API/SDK to obtain an upload address/credential and **`VideoId`**. Issue temporary credentials to clients; never embed long-lived AccessKeys in web/mobile apps.
3. **Upload media:** client uses the upload SDK or supported upload method; for large files, leverage multipart/retry support.
4. **Processing:** VOD runs transcoding per template group/workflow if enabled, generates snapshots, and runs AI/moderation review if configured.
5. **Receive events:** handle **`FileUploadComplete`**, **`StreamTranscodeComplete`**, **`TranscodeComplete`**, or matching callbacks. Never treat upload-init API success as "ready to play."
6. **Playback:** authenticated and authorized viewers receive `PlayAuth` or playback URLs/SDK tokens matching the required protection level.

**Distinguishing statuses:** for transcoded videos, a single rendition becomes playable after **`StreamTranscodeComplete`** for that stream; wait for **`TranscodeComplete`** before assuming all quality tiers are ready. For untranscoded videos, wait for **`FileUploadComplete`** and valid media status. Creating a `VideoId` does not mean a playable video exists yet.

### 4.2. `VideoId`, Upload Credentials, and Playback Credentials

- **`VideoId`** is VOD's media identifier; store it alongside your lesson/product record and owner in your application database.
- **Upload credentials** grant scoped, time-bounded permission to upload to VOD's assigned target; never hardcode secrets in frontends.
- **Playback credentials (`PlayAuth`)** let compatible players fetch playback URLs; they expire and never by themselves imply user authorization for arbitrary videos.
- **Playback URLs** can carry signatures, expiry times, and other protections; never treat them as permanent secrets.
- **ApsaraVideo Player SDK** natively supports credential-based playback; third-party players typically consume URLs and do not automatically support proprietary Alibaba Cloud encryption modes.

Example **application-level** metadata (not VOD's literal API JSON):

~~~json
{
  "courseId": "course-101",
  "lessonId": "lesson-5",
  "videoId": "example-video-id-from-vod",
  "status": "PROCESSING",
  "ownerId": "teacher-42",
  "visibility": "ENROLLED_ONLY",
  "durationSeconds": null,
  "publishedAt": null
}
~~~

The backend updates `status` upon receiving events and verifies learner entitlement before issuing `PlayAuth`. **Never treat knowing a `VideoId` as proof of viewing permission.**

### 4.3. When to Use VOD "No Transcoding"?

VOD provides a **No Transcoding template**. This fits when source media already uses player-compatible formats/codecs and extra renditions are unnecessary. It saves processing time and transcoding costs, at the trade-off of offering no lower-bitrate tiers on weak networks and risking playback failure if source codecs vary. Check format docs against target clients before choosing it.

## 5. Live Streaming: ApsaraVideo Live

**ApsaraVideo Live** handles **continuously generated and transmitted media** from cameras, OBS, or mobile SDKs. The typical chain is: camera/source → encoder → **ingest domain** → **live center** → CDN/edge → **streaming domain** → viewers.

~~~mermaid
flowchart LR
    CAM["Camera / OBS / mobile encoder"] --> PUSH["Ingest URL + auth: RTMP / SRT / ARTC if supported"]
    PUSH --> EDGE["Edge ingest POP"]
    EDGE --> LC["Live center"]
    LC --> TR["Transcode / mix / snapshot / record if enabled"]
    TR --> CDN["Streaming domain / acceleration"]
    CDN --> PLAYER["HLS / FLV / RTS player"]
    TR --> REC["Record → VOD or OSS"]
~~~

**Two domains must be distinguished:**

- **Ingest domain (push domain):** used by broadcasters/encoders to push streams into Alibaba Cloud.
- **Streaming domain (playback domain):** used by viewers to pull streams through the delivery network.

ApsaraVideo Live requires creating and **associating** an ingest + streaming domain pair. One domain cannot serve both roles in that configuration. Select a **live center** and bind domains/DNS per docs, even when broadcasters and viewers are geographically separated. Edge POPs accelerate ingest and distribution near endpoints, while **the live center performs real-time media processing**—a key consideration for data-residency constraints.

### 5.1. Distinguishing Ingest, Transcoding, and Playback

| Stage | Work Performed | Tools / Configuration |
| --- | --- | --- |
| Capture | Acquire camera, screen, mic | OBS, hardware encoder, Push SDK |
| Encode | H.264/H.265/AAC, fps, bitrate, GOP | Encoder settings |
| Ingest | Push stream to Alibaba Cloud | Signed ingest URL, supported protocol |
| Live processing | Transcode, record, time-shift, snapshot, moderation | Live center settings/features |
| Distribution | Deliver stream across edge to many viewers | Streaming domain, URL signing, CDN |
| Player | Decode, buffer, switch bitrates, report telemetry | ApsaraVideo Player SDK or compatible player |

For **RTSP camera** ingest, Live does not accept raw RTSP directly per current guidance. A gateway or encoder must convert RTSP to **RTMP or SRT** (or another supported ingest protocol) before pushing. Test real devices, codecs, and networks ahead of live events.

### 5.2. Why Live Requires Proper Encoder and GOP Settings

Lowering bitrate reduces stalling for viewers on poor networks, though cutting too far degrades visual detail. An overly long **GOP / keyframe interval** slows stream join times, seeking, and HLS segmentation. Alibaba Cloud commonly suggests a **1–2 second** GOP to balance latency and stability across many Live setups, though it is not a rigid constant for every device or codec.

If the encoder loses Internet connectivity and stops pushing, viewers receive no new frames. Network redundancy, encoder failover, and reconnect logic belong in the live architecture; ALB, ECS, or CDN cannot synthesize media once the source stops pushing.

## 6. Standard Live Streaming, RTS, and Protocol Selection

Not every "live" event demands sub-second latency. One-way lecture streams prioritize stability and compatibility, whereas live auctions, Q&A, or co-watching need near-real-time interaction.

| Delivery Mode | Strengths | Trade-offs and Requirements |
| --- | --- | --- |
| **HLS (HTTP Live Streaming)** | Fits HTTP/CDN delivery; broad player ecosystem support | Segmentation adds latency; depends on GOP, segment length, buffer |
| **HTTP-FLV / FLV** | Can achieve lower latency than standard HLS | Requires compatible player; uneven mobile browser support |
| **RTMP** | Standard for **ingest** from encoders like OBS | Do not expect modern browsers to play RTMP natively |
| **SRT** | More resilient ingest over packet-loss links in certain scenarios | Requires encoder and service support on the ingest path |
| **RTS / ARTC** | Very low latency, suited for interactive or live commerce | Verify player/SDK/protocol compatibility, pricing, and availability |
| **VOD via MP4 or HLS** | Replay anytime with seeking and caching | Not for real-time ongoing events |

Per 2026 Alibaba Cloud documentation, **RTS** can achieve end-to-end latencies around a few hundred milliseconds when properly configured; **standard Live** typically sees a few seconds with RTMP/FLV and higher with HLS. Product figures are **reference ranges**, not guaranteed SLAs for every viewer. Real latency depends on uplink, GOP, encoding, buffering, client devices, CDN, and network routes.

### 6.1. Lowering Latency Can Increase Buffering

Cutting latency shrinks buffer headroom. On unstable networks or high jitter, players stall more frequently. In labs, measure **end-to-end latency, startup time, rebuffer ratio, and error rate** together—never optimize latency in isolation.

**Example selection:**

- One-way class: Standard Live over HLS when a few seconds of delay is acceptable.
- Interactive live shopping Q&A: evaluate **RTS** and test across real mobile networks.
- Finished course videos: **VOD**—never re-broadcast finished recordings via Live for each student.

## 7. Media Processing with MPS: Jobs, Templates, and Workflows

**ApsaraVideo Media Processing (MPS)**, formerly Media Transcoding Service (MTS), handles elastic audio/video file processing, typically reading sources and writing outputs on **OSS**. A media job specifies **input, output, and processing parameters**; queues/pipelines orchestrate asynchronous execution.

Common tasks:

- **Analyze:** extract duration, resolution, codecs, and streams.
- **Transcode/Encode:** produce MP4, HLS, or multiple bitrates/resolutions.
- **Snapshot:** capture thumbnails or sprite sheets.
- **Pack:** package media into supported playback formats.
- **Watermark, subtitles:** embed branding/copyright marks or subtitle tracks.
- **Content moderation / Video AI:** analyze, moderate, or fingerprint per supported features.

### 7.1. Workflow-Driven Pipeline

~~~mermaid
flowchart LR
    OSSIN["OSS input bucket"] --> WF["MPS media workflow"]
    WF --> ANALYZE["Analyze"]
    ANALYZE --> TRANS["Transcode 360p/720p/1080p"]
    TRANS --> PACK["Pack / Snapshot / Review when configured"]
    PACK --> OUT["OSS output bucket"]
    OUT --> PUB["Publish / app / CDN"]
    WF -. "Job status / event" .-> APP["Backend state handler"]
~~~

In MPS, workflows connect an **Input node** and a **Publish node**, with Analyze, Encode, Snapshot, Pack, and other supported nodes in between. Workflows can trigger automatically when files land at a configured OSS path or run manually. Upload completion **does not mean the processing job is immediately done**.

| MPS Concept | Example | Operational Value |
| --- | --- | --- |
| **Input** | `oss://media-input/videos/lesson-01.mp4` | Locates source object |
| **Output** | `oss://media-output/lessons/01/` | Separates outputs for lifecycle control |
| **Template** | H.264, 720p, 1.5 Mbps | Reusable processing settings |
| **Job** | Single file transcode request | Tracks status, duration, notifications |
| **Pipeline/queue** | Regional job queue | Manages throughput and concurrency limits |
| **Workflow** | Analyze → Encode → Snapshot → Publish | Automates multi-step pipelines |

`oss://...` addresses above are illustrative only; do not assume every API takes that literal URI string. When invoking OpenAPI, supply the exact **Input/Output** JSON structures required by each operation, ensuring compatible buckets, Regions, and pipelines.

### 7.2. How Does MPS Differ from VOD?

If your application needs **a media library, `VideoId`, upload/playback credentials, state tracking, and integrated CDN playback**, VOD cuts substantial custom code. If your organization already maintains an **OSS media repository and custom processing pipelines** or needs specialized job orchestration, MPS fits well. You can pair MPS OSS outputs with your own CDN and player, though your application must then implement playback authorization, publishing state, and media catalog management itself.

Avoid inadvertently processing the same media through both VOD templates and MPS: duplicate transcodes produce redundant outputs and double transcoding bills.

## 8. IMS: Editing and Content Production from Video

**Intelligent Media Services (IMS)** adds video production tools including timeline editing, trimming/merging, subtitles, effects, templates, live stream editing, format conversion, and AI tasks. Marketing and training teams can turn long recordings into short clips or subtitled videos using standardized templates.

Example workflow:

~~~text
90-minute Live broadcast
       ↓ Live-to-VOD
VOD asset storing full recording
       ↓ IMS: select 00:10–00:45 segment, attach bumper + subtitles
35-second or 35-minute edited highlight video
       ↓ Render / content review
VOD delivers via CDN to enrolled viewers
~~~

Duration limits, AI features, render formats, and output destinations depend on configuration and edition. IMS **does not automatically replace** login systems, viewer authorization, CDN delivery, or source storage. Add IMS only when editing/production is needed; straight replay pipelines can use VOD without IMS.

## 9. Live-to-VOD: Turning Broadcasts into On-Demand Replays

A common scenario is **"today's live event becomes tomorrow's on-demand lesson."** Alibaba Cloud supports **Live-to-VOD**: capturing/recording streams from ApsaraVideo Live into ApsaraVideo VOD, followed by transcoding, editing, review, and CDN replay delivery.

~~~mermaid
sequenceDiagram
    participant E as Encoder
    participant L as ApsaraVideo Live
    participant V as ApsaraVideo VOD
    participant APP as Application
    participant P as Learner
    E->>L: Push live stream
    L-->>P: Live playback via streaming domain
    L->>V: Live-to-VOD record per recording cycle
    V-->>APP: AddLiveRecordVideoComplete + VideoId
    V->>V: Transcode/compose/review if configured
    V-->>APP: Processing complete callback
    APP->>APP: Verify permissions and mark PUBLISHED
    P->>APP: Open replay page
    APP-->>P: PlayAuth or authorized playback URL
~~~

The **recording cycle** dictates when recorded files appear: a 3-hour broadcast with a 1-hour recording cycle emits multiple segments, with the first ready before the broadcast ends. To produce a single seamless replay, configure **merge/compose + transcode** per supported settings and wait for job completion callbacks before displaying "watch replay."

### 9.1. Three Live-to-VOD Strategies

| Strategy | Description | Best Fit |
| --- | --- | --- |
| **Record then auto-transcode** | Automatically builds renditions/thumbnails after capture | Webinars needing fast replay with no editing |
| **Record and merge segments** | Stitches periodic recording segments together | Long events needing one unified VOD asset |
| **Record → review/edit → publish** | Moderates or trims clips before release | Training content or copyright-reviewed broadcasts |

Using **Live recording to OSS** alone writes files to the chosen bucket/path, leaving media cataloguing, playback permissions, or VOD ingestion to your own workflow. Never confuse "record to OSS" with "record to VOD" as identical workflows.

## 10. Asynchronous Events and Media State Machines

Uploads and transcodes can take minutes or longer depending on file size, templates, and queue depth. Applications must track state machines instead of returning playback links right after calling an API:

~~~mermaid
stateDiagram-v2
    [*] --> CREATED
    CREATED --> UPLOADING
    UPLOADING --> PROCESSING: UploadComplete
    UPLOADING --> FAILED: UploadFailed / timeout needing reconciliation
    PROCESSING --> REVIEW: TranscodeComplete
    PROCESSING --> FAILED: JobFailed
    REVIEW --> PUBLISHED: Eligible and approved
    REVIEW --> BLOCKED: Failed moderation
    PUBLISHED --> ARCHIVED: End of lifecycle
    FAILED --> PROCESSING: Valid retry
~~~

These states form an **illustrative application state machine**, not verbatim Alibaba Cloud `Status` enum strings. Read real service statuses via API/SDK and map them cleanly into your domain model.

### 10.1. Callbacks: HTTP or MNS

ApsaraVideo VOD supports **HTTP/HTTPS callbacks** and **Simple Message Queue (formerly MNS)**. With HTTP callbacks, your endpoint receives HTTP POST payloads containing event type, `VideoId`, status, and timestamp—and must **verify authenticity** before updating the database. With MNS, consumers pull events from a properly permissioned queue, decoupling processing from public HTTP receivers.

Useful events include **`FileUploadComplete`**, **`StreamTranscodeComplete`**, **`TranscodeComplete`**, **`AddLiveRecordVideoComplete`**, **`SnapshotComplete`**, and **`WorkflowTaskComplete`**. Never assume an event arrives exactly once or that events from multiple jobs arrive in strict order.

Example **backend-normalized event** (not Alibaba Cloud's literal callback schema):

~~~json
{
  "source": "alibaba-vod",
  "eventType": "TranscodeComplete",
  "videoId": "example-video-id",
  "status": "success",
  "eventTime": "2026-11-29T03:15:00Z",
  "jobId": "example-job-id"
}
~~~

Safe event ingestion workflow:

1. Verify callback HTTP method and signature/authentication per product docs. Never trust raw JSON payloads or client-supplied IPs alone.
2. Confirm `VideoId` belongs to your account/tenant and matches a tracked database job.
3. **Idempotency:** deduplicate by event ID (if provided) or business key (`videoId` + event type + job/task ID) to prevent duplicate processing.
4. Update states transactionally and guard against backward transitions (e.g., a late event must not revert `PUBLISHED` to `PROCESSING`).
5. On failure, log with correlation IDs; respond per retry conventions for HTTP callbacks, or configure retry/dead-letter queues on MNS.
6. Periodically reconcile stuck jobs via status-read APIs, because HTTP callbacks have finite retries and can be missed.

**Never write AccessKeys, signed ingest URLs, or `PlayAuth` tokens into callback logs.** Logging `VideoId`, event type, timestamp, and error code suffices for nearly all investigations.

## 11. Deployment Placement, Regions, and Data Processing Scope

Global CDN/POP distribution does not imply media processing occurs in the user's Region. When placing infrastructure, distinguish:

- **VOD storage region:** where source and managed media reside.
- **MPS workflow region:** where jobs run and which OSS input/output buckets are supported per product rules.
- **Live center:** where edge-ingested streams terminate for real-time processing.
- **Edge/CDN POPs:** where cached copies or segments are delivered to viewers.
- **Logs, backups, keys, and AI processing:** secondary processing/storage locations that must be audited separately.

When most viewers are in Vietnam, the Singapore Live center is a candidate to evaluate if product support and data obligations allow—it is a **candidate to verify**, not a latency or compliance guarantee. For classroom recordings, video featuring faces/voices, or customer contracts, check legal constraints, retention rules, lifecycle policies, and processing boundaries before enabling recording, CDN, or AI tasks.

Verify supported Regions, live centers, domains, DRM support, job types, and logging boundaries at deployment time. Some capabilities are restricted to specific centers/Regions—for example, Live **DRM** docs list live-center restrictions. Never assume uniform global feature parity across all products.

## 12. Security: Who Can Upload, Play, and Administer?

| Actor | Primary Risk | Controls |
| --- | --- | --- |
| Uploader | Unauthorized uploads, credential theft | User auth, upload quotas, short-lived credentials, media validation |
| Live streamer | Strangers pushing to event stream key | **Signed ingest URLs**, key rotation, restricted broadcasters |
| Viewer | Link sharing, hotlinking, watching unpaid videos | Signed playback URLs, `PlayAuth`, backend authorization, DRM if needed |
| Content owner | Sensitive/copyright leakage | Video encryption, content moderation, watermarks, publishing policies |
| Operator | Media deletion, data export, privilege changes | Least-privilege RAM, MFA, auditing, separate deploy/admin roles |
| Callback receiver | Spoofed "transcode complete" or "publish" events | Callback signature verification, idempotency, API reconciliation |
| CDN/cache | Private file leaks or unintended public caching | Cache policies, URL signing, token expiry, origin protection |

### 12.1. Distinguishing Permission Layers

- **RAM policies** authorize backends or operators to call VOD/Live/MPS/OSS APIs. Never embed long-lived AccessKey Secrets in web or mobile clients.
- **Application authorization** decides which learner purchased a course or holds an event ticket. This lives in application business logic—RAM policies never solve it.
- **Playback protection** uses signed URLs, playback credentials, video encryption, and DRM where supported. Expiring signatures curb casual reuse, but never replace entitlement checks.
- **CDN Referer/IP restrictions** deter basic hotlinking; `Referer` can be spoofed and is insufficient for high-value media.
- **HTTPS/TLS** secures data in transit; pick compatible protocols, SDKs, and TLS policies.

### 12.2. Limits of `PlayAuth` and Signed URLs

**`PlayAuth`** is a credential used by ApsaraVideo Player SDK to retrieve playback URLs—not a permanent playback link. Credential TTL and playback URL TTL **are two distinct durations**. Caching `PlayAuth` too long causes expiry errors; issuing overly long signed URLs makes links easy to share.

For paid content: check session/order → backend mints short-lived `PlayAuth` → player decodes supported format/DRM. When revoking a user's course access, account for **already-issued URLs remaining valid until expiry**, caching policies, and product-supported revocation mechanisms.

**DRM** differs from watermarking. Watermarks mark visible/invisible provenance; DRM encrypts media and manages decryption licenses via compliant players. DRM availability depends on live center, VOD edition, and client devices. Never claim "DRM enabled" guarantees absolute prevention of screen recording or analog capture.

## 13. Playback Design and User Experience

A video that "technically plays" still frustrates users if startup lags or playback rebuffers constantly. Key metrics:

| Metric | Meaning | What to Investigate |
| --- | --- | --- |
| **Startup time** | Time from pressing Play to first frame | DNS/TLS/CDN miss, manifest, token, player init |
| **Rebuffer ratio/time** | Share/duration of stalls waiting for buffer | High bitrate, weak network, slow CDN or origin |
| **Playback failure rate** | Fraction of sessions failing to play | 403/404/5xx, codec mismatch, DRM, expired URLs |
| **Average watch time / completion** | Viewing engagement | Product analytics, not always a technical bug |
| **Live end-to-end latency** | Delay between live action and viewer screen | Encoder, GOP, network, server buffer, player |
| **Live ingest stability** | Frequency of drops/disconnects/reconnects | Broadcaster uplink, encoder, signed URL |
| **Transcoding queue/job latency** | Time from upload until renditions are ready | Heavy templates, queue backlog, bad inputs |
| **CDN hit ratio / origin fetch** | Cache offload at edge | `Cache-Control`, signed URLs, key fragmentation |

Segment metrics by **device, ISP, region, protocol, rendition, and player version**. Global averages easily mask severe failures on cellular networks or older iOS devices.

## 14. Video Costs: Modeling the Full Pipeline

Total cost scales with video hours, rendition counts, concurrent viewers, watch time, CDN traffic, recording, storage, and AI features. You cannot estimate costs accurately from ECS instances or raw upload file sizes alone.

| Cost Area | VOD | Live | MPS/IMS |
| --- | --- | --- | --- |
| **Storage** | Source + renditions, thumbnails, recordings | Live recordings to OSS/VOD if enabled | OSS inputs/outputs, editing projects |
| **Transcoding** | By duration/spec/output | By live stream duration/resolution and template | By job, output duration, codec/resolution |
| **Delivery** | CDN traffic or bandwidth per config | Live/RTS playback acceleration | Separate CDN if serving outputs |
| **Add-on processing** | Review, DRM, AI, editing | Snapshots, recording, time-shifting, moderation, stream relay | Snapshots, packaging, fingerprinting, AI/edit/render |
| **Operations** | APIs, callbacks, logs, admins | Encoders/monitoring, live ops, alerts | Queues, retries, output QA, audit trails |

An **intentionally simplified** cost model:

~~~text
total_monthly_cost =
    storage_of_source_and_outputs
  + transcode_and_packaging
  + CDN_or_streaming_delivery
  + live_recording_and_processing
  + moderation_DRM_AI_editing_if_enabled
  + logs_monitoring_and_operations
~~~

**Traffic estimation example:** 100 concurrent viewers watching for 1 hour at an average 1 Mbps bitrate consume roughly **45 GB** of media download (`100 × 1 Mbps × 3,600 s ÷ 8`), before protocol overhead and codec/ABR variance. Multiplying viewers by 10× or doubling bitrate scales traffic proportionally. This is a data-volume estimate, **not an Alibaba Cloud invoice**; apply regional traffic/bandwidth measurement rules, plans, and real rates.

**Optimization levers:** right-size ABR ladders, pick widely supported codecs, place CDNs near viewers, tune TTL/caching, apply retention policies to stale sources/outputs, disable unused Live features, and prevent duplicate transcoding. Set anomaly billing alerts—especially for **misconfigured/disabled signed URLs** or hotlinked streams driving runaway traffic.

## 15. Lab A: Building an On-Demand Video Library

**Scenario:** An online training platform lets instructors upload MP4 lectures, transcodes them to 360p and 720p, and releases them to enrolled students after moderation. The backend uses Spring Boot and RDS on ECS/ACK; media runs on **VOD** and CDN.

### 15.1. Console and Backend Steps

1. **Activate VOD** in a suitable Region; configure storage and accelerated domains per requirements.
2. **Create a RAM role** for the backend scoped strictly to required VOD APIs: issuing upload credentials, checking statuses, playback authorization, and managing app media.
3. **Create a transcoding template group** covering 360p/720p and thumbnails; verify codecs, audio, aspect ratios, and product limits.
4. **Backend receives upload request** from an authenticated instructor, creates a `CREATED` media record, calls VOD for an upload credential, and stores **`VideoId`**.
5. **Client uploads** via the appropriate SDK. The backend avoids proxying entire large files through Spring Boot APIs when direct upload is supported.
6. **Configure VOD event notifications** via MNS or authenticated HTTP/HTTPS callbacks. On `FileUploadComplete`, update status to `PROCESSING`.
7. On `TranscodeComplete`, verify real media status, thumbnails, and moderation review; transition to `PUBLISHED` only upon reviewer/policy approval.
8. **Backend checks enrollment** on playback requests and issues short-lived `PlayAuth` or signed URLs for compatible players.
9. **Measure quality:** startup time, rebuffering, expired-credential 403s, failed transcode jobs, storage, and egress.

### 15.2. Backend Pseudocode (Illustrative)

~~~java
// Pseudocode illustrating business flow—not directly runnable Alibaba Cloud SDK code.
UploadSession startUpload(User user, MediaRequest request) {
    requireAuthenticated(user);
    requireUploaderPermission(user, request.courseId());
    validateFileTypeAndSize(request);
    VodUploadGrant grant = vod.issueTemporaryUploadGrant(request.title());
    mediaRepository.save(request.courseId(), user.id(), grant.videoId(), "UPLOADING");
    return new UploadSession(grant.videoId(), grant.uploadAddress(), grant.credential());
}

PlaybackGrant requestPlayback(User user, String videoId) {
    Media media = mediaRepository.findOwnedRecord(videoId);
    requirePublished(media);
    requireEnrollmentOrPurchase(user, media.courseId());
    return vod.issueShortLivedPlaybackGrant(videoId);
}
~~~

**Do not treat pseudocode class/method names as real SDK APIs.** In production, use official SDK/OpenAPI clients, handle upload-credential expiry/retries, and never log credentials.

### 15.3. Test Matrix

| Test | Input | Expected Outcome |
| --- | --- | --- |
| V1 | Authorized user uploads short MP4 | Receives `VideoId` + credential; media transitions accurately |
| V2 | Unauthenticated upload request | Rejected by application |
| V3 | Disallowed file format or oversized file | Validation rejects safely |
| V4 | Transcoding unfinished, user requests playback | No playback grant issued for non-PUBLISHED media |
| V5 | Valid `TranscodeComplete` arrives | Renditions ready; state can move to `REVIEW` |
| V6 | Duplicate callback delivered | No double-publishing or duplicate billing |
| V7 | Unenrolled student | Denied `PlayAuth` |
| V8 | Entitled student with valid credential | Plays via supported player |
| V9 | Playback credential expires | Handled via refresh/re-issuance per policy |
| V10 | Transcode fails or video Blocked | Never published; status displayed with bounded retry |

## 16. Lab B: Livestream with Replay Recording

**Scenario:** A store broadcasts a 60-minute live shopping event; viewers watch live and can replay afterward. Access must be restricted to authorized viewers, hotlinking curbed, and recordings published only after review.

### 16.1. High-Level Implementation Workflow

1. Activate **ApsaraVideo Live** and **VOD**; choose VOD Region, supported **live center**, and permitted data flows.
2. Provision **two domains**: push domain and playback domain; configure CNAMEs/certificates and **associate** them per docs.
3. Enable URL signing to protect both **ingest** and **playback**, keeping keys and signing logic securely on the backend. Never ship permanent stream keys in public code.
4. Configure OBS/mobile encoder: H.264/AAC with appropriate resolution, bitrate, and GOP on a supported ingest protocol.
5. Enable Live transcoding if multiple renditions are needed; pick **standard HLS/FLV** or **RTS** per latency and SDK targets.
6. Configure the **Live-to-VOD recording cycle** and template group; decide whether to keep separate segments or merge afterward.
7. Run a private rehearsal: push → receive Live → test playback from at least two ISPs/devices → disconnect/reconnect → verify record/transcode callbacks.
8. After the broadcast ends and jobs finish, capture the recording's `VideoId`, complete moderation review, and publish as VOD replay for buyers.
9. Monitor Live bandwidth/traffic, buffer ratio, startup time, ingest errors, recording/transcode costs, and traffic anomaly alerts.

### 16.2. Common Issues

| Symptom | Likely Causes | Checks |
| --- | --- | --- |
| OBS fails to connect | Bad/expired signed ingest URL, unassociated domain, wrong encoder/protocol | URL, system clock, DNS, encoder logs |
| Broadcaster pushes yet viewers cannot watch | Playback domain/CDN unconfigured, expired URL, no active stream | Domains, active stream status, playback URL, player |
| Viewers get 403 | URL signing/expiration, IP/referer policy, DRM/geo restriction | Error code and access-control policies |
| Choppy video | Weak uplink, high bitrate, GOP/buffer settings, CDN or player | Ingest metrics, QoE, test alternate network |
| High latency | Large HLS segments, long GOP/buffer | Protocol, latency settings, use-case alignment |
| Live stops after network drop | Encoder stopped pushing without reconnect | OBS/Push SDK, backup uplink |
| Missing VOD replay | Live-to-VOD disabled, recording cycle incomplete, job failed | Recording config, VOD media/events, logs |
| Recording exists yet won't play | Transcode/merge/review incomplete | `VideoId`, job status, `TranscodeComplete` |
| Bills keep climbing after event | Hotlinked URLs, recording/transcoding/traffic left active, uncontrolled domains | Billing, active streams, URL signing, alerts |

## 17. Operations and Monitoring Checklist

A production video service requires visibility across **ingest/upload**, **processing**, **delivery**, and **authorization**:

| Area | Metrics / Events to Monitor | Action on Threshold Breach |
| --- | --- | --- |
| Upload | Failure rate, upload duration, credential expiry | Conditional retry/re-upload, issue fresh credential |
| Transcoding | Queue wait time, job duration, failed jobs | Check templates/codecs/quotas, bounded retry |
| Live ingest | Disconnects, dropped frames, input bitrate | Check encoder/uplink, switch to backup |
| Live playback | End-to-end latency, viewer errors, rebuffering | Check protocol, GOP, adjust bitrate/buffer |
| VOD playback | Startup time, 403/404, 5xx, player failures | Check URL/credentials, media status, CDN |
| Security | URL-signing failures, anomalous requests, hotlinking | Rotate keys, tighten policies, alert |
| Events | Callback lag, retries, dead-letter/queue depth | Fix workers, reconcile jobs |
| Budget | Traffic/bandwidth, recording/transcoding minutes, storage | Optimize renditions/retention, billing alerts |

Propagate **correlation IDs** linking application records (`lessonId`/`eventId`), **`VideoId`/`StreamName`**, job IDs, and event timestamps. Never log raw signed URLs, AccessKeys, or sensitive learner information into observability logs.

### 17.1. Runbook When a Viewer Reports "Video Won't Play"

1. Determine **Live vs. VOD**, timestamp, device, ISP, URL domain, error code, and request ID.
2. Verify viewer entitlement and whether the backend issued an unexpired `PlayAuth`/URL.
3. For VOD, check `VideoId`, upload/transcode/review statuses, and player format compatibility.
4. For Live, check if encoder is pushing, active stream status, ingest/playback domain association, and live center.
5. Inspect DNS/CNAME, TLS, URL signing, referer/IP/geo/DRM—never disable protections just to test.
6. Inspect manifest/segment requests in browser DevTools Network tab for 403/404/5xx codes.
7. Cross-check CloudMonitor/CDN/player QoE, job logs, and callbacks; isolate device-specific issues from systemic outages.
8. Fix at the responsible layer (credentials, domain, codec, template, bitrate, network), retest from a representative client, and save evidence.

## 18. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Using Live for pre-recorded lectures | Wasted ingest effort and poor seeking/replay | Use VOD for stored media |
| Serving one high-bitrate MP4 to all viewers | Weak networks stall and start slowly | Proper transcoding and ABR |
| Treating upload-init success as playable | 404/Not Ready before transcoding finishes | Wait for events and verify media status |
| Treating ingest domain as playback domain | Encoder pushes fine yet players get nothing | Configure associated domain pair properly |
| Leaving ingest or playback URLs unsigned | Unauthorized pushes/hotlinking and cost spikes | Enforce URL signing and short-lived tokens |
| Using signed URLs instead of user auth | Paid links get shared freely | Enforce backend auth/entitlement before issuing URLs |
| Failing to verify callbacks | Spoofed events can prematurely publish videos | Verify signatures and reconcile via API |
| Optimizing latency blindly | Starving buffers causes heavy rebuffering | Balance latency, rebuffering, and startup time |
| Conflating Live center with CDN POP | Wrong assumptions about data processing residency | Inventory real data flows and Regions |
| Transcoding same media in both MPS and VOD | Double bills and messy rendition management | Pick one primary processing pipeline |
| Failing to budget bandwidth at scale | Bills surge with viewer traffic | Model `viewers × duration × bitrate` and set alerts |
| Leaving post-event recordings unmanaged | Content/copyright leaks or runaway storage bills | Enforce review, access policies, and retention |

## 19. Case Study: Online Learning Platform Combining Live and VOD

**Hypothetical scenario:** a coding platform serves 10,000 students with 200 pre-recorded lectures and 10 live classes per month. A Spring Boot app manages courses, enrollments, and orders on RDS, running on ECS or ACK with web/mobile frontends. Requirements: paid videos require authorization, live sessions stream reliably for students in Vietnam with replay available, and costs stay bounded.

**Proposed design:**

~~~mermaid
flowchart TB
    TEACHER["Instructor: upload MP4"] --> API["Spring Boot API + RAM role"]
    API --> VOD["ApsaraVideo VOD: VideoId, transcode, review"]
    OBS["Instructor: OBS / camera"] --> LIVE["ApsaraVideo Live: ingest / live center"]
    LIVE --> LIVEDIST["Streaming domain / CDN"]
    LIVE --> RECORD["Live-to-VOD record"]
    RECORD --> VOD
    VOD --> VODDIST["VOD accelerated domain / CDN"]
    API --> DB["RDS: course, entitlement, media status"]
    VOD -. "Completion events" .-> EVENT["MNS / authenticated HTTP callback"]
    EVENT --> API
    STUDENT["Learner"] --> API
    API -->|PlayAuth when entitled| STUDENT
    LIVEDIST --> PLAYER["ApsaraVideo Player"]
    VODDIST --> PLAYER
    PLAYER --> STUDENT
~~~

Key decisions:

1. **VOD** stores and delivers the 200 lectures, transcoding only needed renditions (e.g., 360p/720p/1080p when source quality warrants).
2. **Live** powers real-time classes: use HLS when broad device compatibility and stability come first, or evaluate RTS if ultra-low-latency interaction is required.
3. **Live-to-VOD** records live sessions, waits for callbacks, and runs **review** before releasing replays.
4. Backend checks enrollment **before** issuing playback credentials; backend RAM permissions are strictly scoped to required APIs.
5. Event notifications drive media status updates; viewers never toggle `Published` state.
6. Measure startup, rebuffering, failures, ingest stability, transcoding duration, and storage/traffic billing.
7. Audit Live center, VOD storage, CDN, and log data boundaries; apply retention policies to media and recordings.

**Trade-offs:** short clips already in compatible formats can use No Transcoding to save cost; full lessons needing smooth mobile playback and seeking justify multi-rendition ABR. For lecture-style live classes, RTS may not deliver enough benefit to outweigh added cost and compatibility constraints.

## 20. End-of-Lesson Practical Exercise

You are asked to design video capabilities for an e-commerce platform: every product features a 30–90 second clip, a 2-hour livestream runs weekly, buyers can watch replays for 30 days, selected videos are paid content, and QoE telemetry must cover everything.

**Requirements:**

1. Pick the primary services for pre-recorded clips, livestreams, 30-day replays, thumbnails, highlight clipping, and source storage. Explain why each product does or does not need MPS/IMS.
2. Draw three diagrams: VOD upload-to-playback, Live ingest-to-viewer, and Live-to-VOD recording.
3. Build a table of assumed protocols, codecs, and GOP/bitrates for 4G mobile vs. desktop; describe how to measure latency, rebuffering, and startup time.
4. Design upload and playback authorization for buyers; distinguish RAM, upload credentials, `PlayAuth`, signed URLs, and DRM.
5. Design a media state machine and safe ingestion for **`FileUploadComplete`**, **`TranscodeComplete`**, and **`AddLiveRecordVideoComplete`** with deduplication.
6. Create a test matrix covering expired Live URL, encoder disconnect, unfinished VOD processing, incompatible codec, non-buyer, spoofed callback, and CDN 403.
7. Estimate egress for 1,000 viewers watching a 1-hour event at 1.5 Mbps average bitrate; list assumptions and remaining cost lines.
8. Write runbooks for (a) livestream pushes cleanly yet mobile viewers stall, and (b) recording yields a `VideoId` yet fails playback.

**Passing criteria:** clearly state Live/VOD/MPS/IMS boundaries, trace where data flows, never publish before processing/review finishes, never substitute expiring URLs for user authorization, measure QoE and cost, and test failure paths.

## 21. Self-Check Questions

**1. What is the fundamental difference between VOD and Live?** VOD delivers pre-stored, managed media; Live processes and distributes streams being generated in real time.

**2. When should you use MPS?** When orchestrating custom media processing jobs/workflows, typically on OSS; choose VOD if you also want an integrated media library and playback workflow.

**3. Is a Live center the same as the CDN POP closest to viewers?** No. The Live center performs real-time media processing; POPs handle edge ingest and distribution.

**4. Why can't every video play immediately after obtaining a `VideoId`?** Upload and transcoding are asynchronous; you must wait for completion events and playable media status.

**5. Does `PlayAuth` replace enrollment/authorization checks?** No. Your backend must still determine who is allowed to receive `PlayAuth`.

**6. What must be configured to use Live-to-VOD?** Both Live and VOD must be active, with recording rules, target templates/destinations, callbacks, and permissions configured.

**7. Why does standard HLS usually have higher latency than RTS?** HLS relies on segmentation and buffering; RTS uses optimized transport/protocols for lower latency where environments permit.

**8. Once MPS finishes transcoding, is the video automatically ready for viewers?** Not yet. You still need storage, delivery URLs/CDN, a player, authorization, and published state management.

**9. If private videos are leaked, is enabling Referer restrictions enough?** No. Referer is easily spoofed; use signed URLs, `PlayAuth`, encryption/DRM, and application authorization.

**10. Which metrics reflect viewing quality better than viewer count alone?** Playback failure rate, startup time, rebuffer ratio, Live latency, effective bitrate, and error rates by network/device.

## 22. Official Alibaba Cloud Documentation

The official references below help verify product names, workflows, and limits. **Supported Regions, live centers, codecs, DRM, billing rules, and console UIs can change**; verify against live docs at deployment time.

1. [ApsaraVideo VOD – Overview](https://www.alibabacloud.com/help/en/vod/user-guide/overview-19): upload, storage, processing, CDN, and playback credentials.
2. [ApsaraVideo VOD – Media processing](https://www.alibabacloud.com/help/en/vod/user-guide/overview-media-processing/): transcoding, snapshots, watermarks, review, and workflows.
3. [ApsaraVideo VOD – Media upload](https://www.alibabacloud.com/help/en/vod/user-guide/media-uploader-t): upload credentials and upload/processing events.
4. [ApsaraVideo VOD – Media playback](https://www.alibabacloud.com/help/en/vod/user-guide/video-play-f): playback status, URLs, credentials, and video security.
5. [ApsaraVideo VOD – Obtain playback credential](https://www.alibabacloud.com/help/en/vod/user-guide/use-playback-credentials-to-play-videos): `PlayAuth`, expiry, and player requirements.
6. [ApsaraVideo VOD – Event notification](https://www.alibabacloud.com/help/en/vod/user-guide/overview-event-notification): HTTP/MNS callbacks, event types, and retries.
7. [ApsaraVideo VOD – Live to VOD](https://www.alibabacloud.com/help/en/vod/use-cases/live-to-vod): recording cycles, merging/transcoding, and `VideoId` callbacks.
8. [ApsaraVideo VOD – Billing overview](https://www.alibabacloud.com/help/en/vod/product-overview/billing-overview): storage, transcoding, CDN/egress, and add-on features.
9. [ApsaraVideo Live – What is ApsaraVideo Live?](https://www.alibabacloud.com/help/en/live/product-overview/what-is-apsaravideo-live): ingest, live center, processing, and streaming.
10. [ApsaraVideo Live – Streaming domain names](https://www.alibabacloud.com/help/en/live/user-guide/streaming-domains): push/playback domains and association.
11. [ApsaraVideo Live – Ingest a stream](https://www.alibabacloud.com/help/en/live/user-guide/live-stream-ingest): encoders, RTMP/SRT/ARTC, and RTSP handling.
12. [ApsaraVideo Live – Configure live streaming latency](https://www.alibabacloud.com/help/en/live/user-guide/configure-the-live-streaming-latency): GOP, HLS/FLV/RTMP, and buffering.
13. [ApsaraVideo Live – RTS overview](https://www.alibabacloud.com/help/en/live/rts-overview): comparing RTS against standard Live.
14. [ApsaraVideo Live – Access control](https://www.alibabacloud.com/help/en/live/user-guide/access-control): URL signing, hotlink protection, and policies.
15. [ApsaraVideo Live – Billing overview](https://www.alibabacloud.com/help/en/live/product-overview/billing-overview): traffic/RTS and media processing.
16. [MPS – What is ApsaraVideo Media Processing?](https://www.alibabacloud.com/help/en/mps/product-overview/what-is-apsaravideo-media-processing): transcoding and OSS-centric model.
17. [MPS – Workflow overview](https://www.alibabacloud.com/help/en/mps/workflow-overview): Input/Publish, Analyze/Encode/Snapshot/Pack.
18. [MPS – Features](https://www.alibabacloud.com/help/en/mps/product-overview/features): media processing, watermarks, AI/formats.
19. [IMS – Intelligent production](https://www.alibabacloud.com/help/en/ims/getting-started/introduction-of-intelligent-production-function): editing, templates, and production.

**Design takeaway:** start by determining **whether media is live or pre-recorded**, processing needs, target devices/latency, viewing permissions, and data residency. Only then choose services, pipelines, CDN/players, callbacks, and cost models. A solid video platform is proven by **delivering the right media to authorized viewers**, **consistent playback quality**, and **predictable costs**.
