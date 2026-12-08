# Image Processing on OSS and Designing Image Variants

Along the **CLOUD_PROVIDERS_ALIBABA** learning path, learners build and operate Alibaba Cloud applications across accounts, RAM, VPC, ECS, OSS, databases, containers, serverless, and event integration services. This lesson in the **Content Delivery and Processing** chapter focuses on a requirement shared by nearly every web and mobile product: users upload **a single source image**, while listing pages, product cards, avatars, banners, and detail views require **different dimensions, aspect ratios, and formats**.

**Object Storage Service (OSS) Image Processing (IMG)** can transform source images on read: resizing, cropping, rotating, adjusting quality, converting formats, adding watermarks, and applying bucket-configured **image styles**. Properly combined with **CDN**, access management, and variant naming conventions, this reduces payload sizes, speeds up page loads, and controls variant proliferation.

> The goal is not to let clients generate unbounded images on demand. A sound design **retains the original**, defines **a curated set of standard variants**, protects access paths, and measures loading and caching efficiency before rolling out broadly.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain the differences between an **original image**, an **on-demand processed image (dynamic rendition)**, and a **pre-saved variant object (materialized variant)**.
2. Use the `x-oss-process` parameter to resize, crop, convert formats, and tune image quality in OSS.
3. Distinguish `m_lfit`, `m_mfit`, `m_fill`, `m_pad`, and `m_fixed` modes and select the right mode for each UI slot.
4. Create named **image styles**, version styles cleanly, and build a minimal yet sufficient variant set for responsive web/mobile.
5. Serve images through OSS/CDN with accurate cache keys so variants are never mixed up by ignored query strings.
6. Distinguish public images from **private buckets** requiring **signed URLs**, and understand why processing parameters must be included in the signature at signing time.
7. Manage image resource limits, untrusted file uploads, sensitive metadata, error handling, and costs.
8. Practice creating styles, generating URLs, using `srcset`/`picture`, verifying dimensions, and observing cache hits.

## 2. Visualizing the Problem: One Original Image, Many Display Purposes

Suppose an e-commerce platform stores a source product photo of **2400 × 1600 px** in an OSS bucket in the application's Region. The UI requires:

| Display Slot | Illustrative Output Size | Aspect Ratio | Typically Suitable Strategy |
| --- | ---: | --- | --- |
| Mobile search results list | 320 × 240 | 4:3 | `m_fill`, prefer WebP when client supports |
| Desktop/high-DPR product card | 640 × 480 | 4:3 | `m_fill`, same aspect ratio as 320 version |
| Product detail view | Max width 1280 | Keep original ratio | `m_lfit`, no cropping |
| Seller avatar | 160 × 160 | 1:1 | `m_fill`, verify face positioning |
| Banner image | 1200 × 400 | 3:1 | Intentional crop; may need dedicated banner source |
| Evidence download | Original per access control | Original ratio | Only authorized users receive original download URL |

Never ship the full **2400 × 1600** image to every 160 px thumbnail; browsers still download all the bytes even when CSS scales the display down. Conversely, creating only a 160 px thumbnail and stretching it into a wide banner looks blurry.

### 2.1. Variant Types

- **Dynamic rendition:** client requests `image/resize,...` or `style/name` on `GetObject`; OSS processes the image on read (and CDN can cache it). No need to proactively store every variant as a separate object.
- **Materialized variant:** a pre-processing workflow generates fixed sizes and **writes results as objects** (e.g., `variants/abc/card-640.webp`); eliminates first-request processing latency and fits heavy traffic or images needing moderation or expensive transforms.
- **Source/original:** source object with a clear version or identifier key—never named from raw user filenames, preventing overwrites and info leaks.

A hybrid design works well: keep originals private, expose a curated set of public variants for CDN, and serve infrequently accessed variants via dynamic styles. Decide based on **access frequency, processing cost, data policy, and latency requirements**.

~~~mermaid
flowchart TB
  U["App uploads original image"] --> V["Validate file: type, size, permissions, metadata"]
  V --> O["OSS bucket: originals/{id}/source.jpg"]
  O --> IMG["OSS Image Processing / IMG"]
  IMG --> ST["Style catalog: card, detail, avatar"]
  ST --> CDN["CDN cache by URL/style"]
  CDN --> WEB["Web/mobile: srcset & picture"]
  IMG --> SAVE["Optionally materialize variant as object"]
  SAVE --> CDN
  AUTH["Backend + RAM/STS + signed URL when private"] -.-> O
  AUTH -.-> IMG
~~~

## 3. `x-oss-process` Syntax and Operation Order

OSS IMG processes images during `GetObject` via query parameters:

~~~text
https://<bucket>.oss-<region>.aliyuncs.com/<object-key>
    ?x-oss-process=image/<action1>,<parameter1>_<value1>/<action2>,<parameter2>_<value2>
~~~

Examples for a **public-read** image:

~~~text
# Constrain image within 400 px width, keeping original aspect ratio:
https://example-bucket.oss-ap-southeast-1.aliyuncs.com/photos/item-01.jpg?x-oss-process=image/resize,w_400

# Scale and center-crop to 320 × 240:
https://example-bucket.oss-ap-southeast-1.aliyuncs.com/photos/item-01.jpg?x-oss-process=image/resize,m_fill,w_320,h_240

# 320 × 240, output WebP at relative quality 80:
https://example-bucket.oss-ap-southeast-1.aliyuncs.com/photos/item-01.jpg?x-oss-process=image/resize,m_fill,w_320,h_240/quality,q_80/format,webp
~~~

These addresses show **illustrative syntax**; replace bucket, object, and Region with real values. Paths and object names with special characters must be **properly URL-encoded**; never concatenate unvalidated user input directly.

OSS executes operations **in the order they appear** after `image/`. For instance, `resize → quality → format` behaves differently from `crop → resize` when crop coordinates are defined against the original image dimensions.

Common operation groups:

| Operation | Example Parameter | Effect |
| --- | --- | --- |
| Resize | `resize,w_400` | Resizes by width |
| Fit inside box | `resize,m_lfit,w_640,h_480` | Preserves aspect ratio without exceeding box |
| Fill box | `resize,m_fill,w_640,h_480` | Scales to cover box, center-cropping excess |
| Pad to box | `resize,m_pad,w_160,h_160,color_FFFFFF` | Preserves aspect ratio and pads with white |
| Adjust quality | `quality,q_80` | Tunes relative quality; applies mainly to JPG/WebP |
| Convert format | `format,webp` or `format,jpg` | Outputs supported target format |
| Coordinate crop | `crop,w_300,h_200,x_50,y_20` | Extracts a rectangle at that pipeline step |
| Inspect metadata | `image/info` | Reads dimensions, format, and EXIF info |
| Watermark | `watermark,...` | Overlays text or image onto rendition |
| Auto orientation | `auto-orient,...` | Applies EXIF orientation; check IMG version parameter values |

**Important distinction:** OSS image processing uses `x-oss-process=image/...`, whereas **Alibaba Cloud CDN/DCDN's built-in edge image editing** uses different parameters such as `image_process`. They are two distinct services; **do not** mix their syntaxes, pricing, or limits.

## 4. Choosing Resize Modes by Aspect Ratio and Display Goal

Exact behavior of `resize,m_<mode>`:

| Mode | Rule | Source 200 × 100, Box 150 × 80 | When to Use |
| --- | --- | --- | --- |
| **`m_lfit`** (default) | Proportionally scale to **fit completely inside** box | **150 × 75** | Detail views, images where full content must remain visible |
| **`m_mfit`** | Proportionally scale to **cover** box; **no auto-crop** | **160 × 80** | When sizing up before an explicit downstream crop step |
| **`m_fill`** | Scale to cover box then **center-crop** | **150 × 80** | Product cards, avatars, fixed-aspect thumbnails |
| **`m_pad`** | Scale to fit inside then **pad background** to target size | **150 × 80** (with borders) | Product photos that must stay uncropped, logos |
| **`m_fixed`** | Force exact width/height, potentially **distorting image** | **150 × 80** (stretched) | Only when aspect-ratio distortion is explicitly acceptable |

With `m_lfit`, if the UI renders inside a fixed CSS frame, let CSS style the remaining whitespace. With `m_fill`, watch out for faces, overlaid text, or logos getting **cropped out**. When key subjects lie off-center, use user-selected focal-point cropping or a dedicated image tool.

Syntax examples:

~~~text
# Detail view: max 1280 × 960, preserving full content:
?x-oss-process=image/resize,m_lfit,w_1280,h_960

# 4:3 card image, center-cropped:
?x-oss-process=image/resize,m_fill,w_320,h_240

# Logo completely visible inside 160 × 160 avatar, white background:
?x-oss-process=image/resize,m_pad,w_160,h_160,color_FFFFFF

# Avoid squashing a 16:9 image into a square with m_fixed unless intentional.
~~~

### 4.1. Logical Dimensions, DPI/DPR, and Quality

Devices with **device pixel ratio (DPR) = 2** typically need intrinsic image resolution around **twice** the CSS pixel size to stay crisp. A card rendered at **320 CSS px** wide can use a **640 px** rendition at matching height/aspect ratio. In HTML, use `srcset` so browsers pick the optimal rendition for `sizes` and DPR instead of always fetching the largest file.

Quality **`q_80` does not mean the output file is 80% of the original file size**. Output bytes depend on image content, format, source dimensions, target size, and encoder algorithms. Evaluate visual quality and real byte sizes—for instance, start testing JPEG/WebP around `q_75`–`q_85` and adjust on real samples.

### 4.2. Source Formats, Output Formats, and Animation

- JPEG suits photographs but lacks transparency; WebP delivers strong compression across most web scenarios.
- PNG suits transparent backgrounds, icons, and sharp graphics; converting PNG to JPEG drops the alpha channel.
- AVIF/HEIC offer high compression efficiency, yet **output encoding support varies by Region**; never assume every bucket supports them.
- Animated images like GIF require careful handling to preserve **animation**: image-style docs note you must configure appropriate GIF output settings to keep animation intact. Converting to JPG or certain operations yields a static frame only.
- **EXIF orientation** metadata can cause rotated crops or resizes; check orientation data before finalizing operation order.

## 5. Image Styles: Named and Versioned Variant Contracts

An **image style** is a named IMG operation chain created **per OSS bucket** and invoked via:

~~~text
https://<bucket>.oss-<region>.aliyuncs.com/<object-key>?x-oss-process=style/<style-name>
~~~

Example:

~~~text
# Style card_320_webp_v1 contains:
image/resize,m_fill,w_320,h_240/quality,q_80/format,webp

# Invoke the registered style:
https://example-bucket.oss-ap-southeast-1.aliyuncs.com/photos/item-01.jpg?x-oss-process=style/card_320_webp_v1
~~~

You can use a **custom separator** such as `!` to write `/photos/item-01.jpg!card_320_webp_v1` when configured on the bucket. That shorthand is not a generic HTTP convention—it only works when **the OSS bucket has defined both the style and the delimiter**.

Per 2026 Alibaba Cloud documentation, a bucket supports **up to 50 styles by default**; higher limits require a support request. Style names accept letters, digits, underscores, hyphens, and periods, with length **1–63 characters**. Never generate a new style per user or per arbitrary pixel size.

### 5.1. Sample Product Style Catalog

| Style | Suggested Processing Definition | Purpose |
| --- | --- | --- |
| `avatar_160_webp_v1` | `image/resize,m_fill,w_160,h_160/quality,q_80/format,webp` | Square avatar |
| `card_320_webp_v1` | `image/resize,m_fill,w_320,h_240/quality,q_80/format,webp` | Mobile card, 1× |
| `card_640_webp_v1` | `image/resize,m_fill,w_640,h_480/quality,q_80/format,webp` | High-density card, 2× |
| `card_640_jpg_v1` | `image/resize,m_fill,w_640,h_480/quality,q_82/format,jpg` | JPEG fallback option |
| `detail_1280_webp_v1` | `image/resize,m_lfit,w_1280,h_1280/quality,q_83/format,webp` | Uncropped detail image |
| `logo_240_png_v1` | `image/resize,m_pad,w_240,h_240,color_FFFFFF/format,png` | Logo needing crisp detail and square frame |

This catalog is a **design proposal**, not built-in OSS default styles. Styles carry `_v1` to keep an **immutable output contract**. If changing crop or quality alters visible output, create `_v2` and update app URLs instead of silently mutating `v1` while CDNs and browsers still cache old outputs.

### 5.2. Creating a Style via OSS Console

1. Select the **Region** and bucket holding originals; go to **OSS Console → Buckets → [bucket] → Data Processing → IMG**.
2. Click **Create Style** and enter a name, e.g., `card_320_webp_v1`.
3. Under **Advanced Settings**, enter `image/resize,m_fill,w_320,h_240/quality,q_80/format,webp`.
4. Save and test against landscape, portrait, text-overlay, and transparent images; verify actual output dimensions and format.
5. Record the style catalog in app configuration with purpose, owner, change date, and consuming URLs.
6. Repeat only for necessary sizes—never build every permutation of width × height × format × quality.

**Note:** styles belong to the **specific bucket** where they are created; two buckets do not share a style catalog automatically. Across `dev`/`prod` environments or multiple Regions, synchronize styles via IaC/API or a controlled, tested deployment workflow.

## 6. Integrating Responsive Images into the Frontend

The goal is letting browsers select the right size and format while preserving `alt` text, aspect ratios, and preventing layout shifts.

Example using **created styles** for a **publicly permitted image** via a content domain:

~~~html
<picture>
  <source
    type="image/webp"
    srcset="
      https://img.example.com/photos/item-01.jpg?x-oss-process=style/card_320_webp_v1 320w,
      https://img.example.com/photos/item-01.jpg?x-oss-process=style/card_640_webp_v1 640w
    "
    sizes="(max-width: 640px) 90vw, 320px"
  />
  <img
    src="https://img.example.com/photos/item-01.jpg?x-oss-process=style/card_640_jpg_v1"
    width="320"
    height="240"
    loading="lazy"
    decoding="async"
    alt="Illustrative product image"
  />
</picture>
~~~

**Explanation:**

- `<picture>` prefers WebP when supported; `<img>` provides the JPEG fallback.
- `srcset` declares the **intrinsic width** of each variant (`320w` and `640w`); `sizes` declares expected display width.
- `width`/`height` lock the 4:3 layout ratio, reducing **CLS** (Cumulative Layout Shift).
- `loading="lazy"` fits below-the-fold images; above-the-fold **hero/LCP** images generally should not be lazy-loaded and may benefit from `fetchpriority="high"` and proper sizing.
- `img.example.com` must be properly configured with OSS/CDN and HTTPS; the example domain **does not imply** it exists or that the bucket is public.

For banners containing critical content in a specific region, apply **art direction**: create distinct mobile and desktop renditions with `<source media="...">` and verify subjects aren't mis-cropped.

### 6.1. Object Key Naming and Mapping Conventions

Suggested structure:

~~~text
originals/
  tenant-01/
    product-458/
      a1b2c3...jpg              # original not derived from user filename
variants/                      # only used if pre-generating files
  tenant-01/
    product-458/
      a1b2c3.../
        card_320_webp_v1.webp
        card_640_webp_v1.webp
~~~

Applications should store the **original object key**, image ID, owner, verified MIME type, dimensions, and source version in the database; delivery URLs are assembled from **object key + style/version + domain + access policy**. Avoid storing unbounded variant URL lists in core tables, and never trust client-supplied filename extensions as proof of file type.

For new uploads, store objects under **immutable keys** (e.g., UUID or content hash with proper security policies). On image replacement, issue a new object key and update references—far cleaner for caching than overwriting the same URL.

## 7. Public vs. Private Images: Signatures Must Include Processing Parameters

### 7.1. Public-Read Images

For objects legitimately marked **anonymous public-read**, URLs with `?x-oss-process=image/...` or `?x-oss-process=style/...` can be fetched without a signature. This fits public product photos, marketing banners, or non-sensitive thumbnails.

Never use `public-read-write` for quick URL testing: allowing anonymous users to **write** objects risks unauthorized content tampering. Bucket and object policies should still enforce least privilege.

### 7.2. Private Images and Signed URLs

For **private buckets/objects**, callers must have read authorization. You cannot take a signed URL minted for the original object and **append** `&x-oss-process=...` afterward; processing parameters must be **included at signing time** via the SDK/API, or OSS will reject the request with a signature mismatch.

An **OSS Java SDK V1** example using **Signature V4** to generate a presigned GET URL with image processing (educational sample; adjust library version as needed):

~~~java
import com.aliyun.oss.*;
import com.aliyun.oss.common.auth.*;
import com.aliyun.oss.common.comm.SignVersion;
import com.aliyun.oss.model.GeneratePresignedUrlRequest;

import java.net.URL;
import java.time.Duration;
import java.time.Instant;
import java.util.Date;

public class SignedImageUrlExample {
    public static void main(String[] args) {
        String region = "ap-southeast-1"; // Bucket Region
        String endpoint = "https://oss-ap-southeast-1.aliyuncs.com";
        String bucket = "your-private-bucket";
        String objectKey = "originals/product-458/source.jpg";

        // Use a credential provider; never embed AccessKeys in source code.
        CredentialsProvider credentials =
            CredentialsProviderFactory.newEnvironmentVariableCredentialsProvider();

        ClientBuilderConfiguration cfg = new ClientBuilderConfiguration();
        cfg.setSignatureVersion(SignVersion.V4);

        OSS client = OSSClientBuilder.create()
            .endpoint(endpoint)
            .region(region)
            .credentialsProvider(credentials)
            .clientConfiguration(cfg)
            .build();

        try {
            GeneratePresignedUrlRequest req =
                new GeneratePresignedUrlRequest(bucket, objectKey, HttpMethod.GET);
            req.setExpiration(Date.from(Instant.now().plus(Duration.ofMinutes(10))));
            // This parameter participates in signature calculation.
            req.setProcess("image/resize,m_fill,w_320,h_240/format,webp");

            URL signed = client.generatePresignedUrl(req);
            System.out.println(signed); // Illustrative only: never log real URLs in production.
        } finally {
            client.shutdown();
        }
    }
}
~~~

**Secure practice:** in production, supply credentials via **RAM roles/STS** and appropriate credential providers for ECS, containers, or Function Compute. A signed URL acts as a **bearer token during its validity window**: anyone possessing the URL holds the signed read permission, so keep real URLs out of analytics, public logs, and uncontrolled referrers.

**For private images behind a CDN:** use **private bucket back-to-origin** combined with CDN client authentication/token URLs if needed. Per CDN docs, when origin authentication is enabled for a private OSS bucket, **clients should use URLs without OSS signatures**, letting the CDN sign origin requests itself. Never mix OSS-presigned URLs into a CDN origin-signing flow like the direct public example above. Design end-user access checks at the delivery layer separately.

### 7.3. Protecting Source Images

OSS provides **source image protection** to restrict anonymous access to original images so they can only be accessed via **styles** or signed URLs. Per 2026 documentation, this is a **public preview feature requiring a support request** and applies to `public-read` objects under specific conditions; it **is not** a replacement for private buckets, IAM, or absolute copy prevention.

If your business sells preview images with watermarks, keep originals **private**, enforce separate authorization for original downloads, and never assume watermarks or style-only URLs protect files already distributed publicly.

## 8. Combining with CDN: Cache Keys Must Distinguish Variants

When images flow through a CDN, requests typically follow this path:

~~~mermaid
sequenceDiagram
    participant Browser as Browser
    participant CDN as Alibaba Cloud CDN
    participant OSS as OSS IMG
    Browser->>CDN: GET /item.jpg?x-oss-process=style/card_320_webp_v1
    alt CDN holds cached copy for exact style
      CDN-->>Browser: HIT: 320 WebP image
    else Cache miss
      CDN->>OSS: Origin fetch RETAINING x-oss-process
      OSS-->>CDN: Resized/converted image
      CDN-->>Browser: MISS: processed image, cached under proper key
    end
~~~

**Very common misconfiguration:** enabling **Ignore Parameters** / stripping all query strings in the CDN. When that happens:

- `/item.jpg` and `/item.jpg?x-oss-process=image/resize,w_320` may share **the exact same cache key**.
- The CDN may **strip the parameter when calling origin**, causing OSS to return the full original image instead of the small rendition.
- The 320 and 640 variants may return identical responses, breaking layouts and wasting bandwidth.

With **OSS IMG running at the origin**, configure the CDN to **retain query parameter `x-oss-process`** in both the cache key and back-to-origin requests, or configure matching **Custom Cache Key** rules. If using `!styleName` in the path, configure the custom separator on OSS and verify the CDN preserves that path segment.

**Do not confuse with CDN Image Editing:** when performing image processing **directly at the CDN edge** instead of OSS IMG, parameter names, supported formats, cache policies, and pricing differ. Pick one processing tier explicitly to avoid double-compressing/cropping and never assume one product's config applies automatically to the other.

### 8.1. Versioning and Invalidation

A variant can be cached across multiple layers: **browser → CDN → OSS/object**. When updating images or styles:

1. Prefer **new object keys** for new originals and **new style names** whenever output behavior changes.
2. Have the app emit the new URL; browsers/CDN can safely cache immutable URLs long-term.
3. If overwriting the same key/style is unavoidable, schedule a CDN **purge/refresh** and inspect cache headers—updating database metadata alone is insufficient.
4. For access-controlled images, prevent accidental public caching caused by overly permissive headers, cache policies, or CDN configs.

### 8.2. Observing Actual Caching

A common check:

~~~bash
# Replace URL with a configured, authorized CDN domain and style.
curl -sSI "https://img.example.com/photos/item-01.jpg?x-oss-process=style/card_320_webp_v1"

# Compare response sizes of two distinct styles via headers or actual download.
curl -sSI "https://img.example.com/photos/item-01.jpg?x-oss-process=style/card_640_webp_v1"
~~~

Inspect **`Content-Type`**, **`Content-Length`** (when returned), `HIT/MISS` status in CDN **`X-Cache`**, and response times. Never use **`ETag`** as proof of identical or differing bytes between 320 and 640 variants: per OSS FAQ, the ETag returned by image processing can **match the original image's ETag** regardless of IMG parameters. Check **`Content-Type`, actual image dimensions, and bytes**; if CDN mis-caching is suspected, cross-check against the OSS origin URL in an authorized environment.

## 9. Limits, Costs, and Large-Scale Architecture

### 9.1. OSS IMG Limits

Reference limits from 2026 documentation:

| Item | Reference Limit / Condition | Design Implication |
| --- | --- | --- |
| Input formats | JPG, PNG, BMP, GIF, WebP, TIFF, HEIC, and AVIF | Validate real MIME/magic bytes; other inputs need separate pipelines |
| Source file size | **20 MB** default | Validate uploads early; quota increases possible per docs |
| Source dimensions (most ops) | Max **30,000 px** per side, **250 million pixels** total | Small MB size does not guarantee safe pixel count |
| Output dimensions after resize | Max **16,384 px** per side, **16,777,216 pixels** total | Bound target width/height within limits |
| Image rotation | Separate limits, e.g., max **4,096 px** per side for rotation | Do not assume one uniform limit across all operations |
| Image styles | **50/bucket** default | Design variant catalog deliberately |
| AVIF/HEIC formats | Region-dependent with specific encode/decode limits | Provide WebP/JPEG fallbacks; verify target Region |
| IMG throughput and QPS | Limits vary by Region, operation type, and source image | High load requires Quota Center review or pre-generation/CDN |

These limits are for **planning**, not a substitute for testing on your actual bucket and Region. Animated images compute total pixels as **width × height × frame count**; a small GIF in megabytes can still exceed processing thresholds due to many frames.

### 9.2. Untrusted Images

Upload pipelines must treat user-submitted images as **untrusted input**:

- Verify **file type by content**, not just browser-supplied extensions or `Content-Type`.
- Cap upload file size, image dimensions, total pixels, and frame counts to defend against decompression/memory bombs.
- If malware scanning or content moderation is required, run a separate pipeline before public exposure.
- Strip or manage **EXIF/GPS/location** and personal metadata before exposing originals or variants per privacy rules.
- Allow only **a fixed set of styles/widths**; never let users pass arbitrary expensive processing chains or cause unbounded cache-key variants.
- Provide a fallback if source images are corrupt or unsupported—never expose unreviewed originals publicly as a "temporary fix."

### 9.3. Cost and Performance

Costs depend on Region, storage class, request count, transferred bytes, and pipeline services. OSS IMG docs note **`GetObject` request fees** and **outbound traffic fees based on processed image size**. Add OSS storage, **CDN requests/traffic**, origin cache misses, materialized variant storage (if used), SLS logs, extra processing pipelines, or IMM.

Qualitative cost model:

\[
\text{Total cost} =
\text{Storage} + \text{OSS GET/IMG and egress}
+ \text{CDN} + \text{materialized variant storage}
+ \text{pipeline and observability}
\]

Do not count an **image style** as storing a separate physical object if using dynamic processing only. Conversely, do not assume a CDN cache HIT triggers OSS IMG processing: **cache HITs serve directly from the edge**. Thus cache hit ratio, top styles, and origin fetches are critical forecasting inputs.

Choosing between **on-demand** and **pre-generated**:

| Criterion | On-Demand IMG + CDN | Pre-Generated Variants |
| --- | --- | --- |
| Number of variants | Flexible, ideal for small style catalogs | Must know variants upfront |
| First-hit latency | Slightly higher due to origin processing | More consistent once generated |
| Storage | Primarily stores originals (plus CDN cache) | Stores each variant object additionally |
| Operations | Manage OSS styles, CDN cache, and quotas | Manage generation pipelines, re-generation, and cleanup |
| High load / CPU-heavy formats | Monitor QPS/quotas and cache hit ratio | Fits hot variants with very high access rates |
| Private content | Signed URLs or private CDN policies | Private objects/URLs per variant with matching auth |

## 10. Lab: Building a Variant Catalog for a Product Image

### 10.1. Setup

Assume a learning account has:

- An OSS bucket in an appropriate Region, e.g., `ap-southeast-1`.
- A publicly shareable sample test photo (~2000 × 1500 px) named `photos/item-01.jpg`.
- RAM permissions to **manage image styles** on the bucket and `GetObject` on the sample image.
- If using CDN: a properly configured domain `img.example.com` with HTTPS and origin settings.

**Never flip a production bucket from private to `public-read` just for testing.** For private buckets, test using **signed URLs that include IMG parameters at signing time**, or use a lab bucket with non-sensitive images.

### 10.2. Execution Steps

1. **Inspect original:** fetch dimensions, format, file size, and orientation; use `?x-oss-process=image/info` where authorized.
2. **Create three styles:** `card_320_webp_v1`, `card_640_webp_v1`, and `detail_1280_webp_v1` via **Data Processing → IMG → Create Style**.
3. **Invoke style URLs:** test on both a landscape and a portrait photo; verify `m_fill` yields exact 4:3 while `m_lfit` preserves full content.
4. **Integrate responsive HTML:** build `<picture>`/`srcset` for a 320 CSS px card offering 320/640 px choices.
5. **Configure CDN:** retain `x-oss-process` in both cache key and origin fetch; send two requests per style and compare `HIT/MISS`.
6. **Upload a new image under a new object key:** update the app URL and verify caches never mix old and new images.
7. **Verify private access:** request a private object unsigned (expect `403 AccessDenied` per policy); then test a short-TTL signed URL generated with `setProcess`.
8. **Collect measurements:** fill a table of byte size, cold/warm latency, cache status, output format, and visual quality per variant.
9. **Clean up lab:** delete unused test styles, test CDN domains, and billable resources per organizational teardown rules; retain originals if needed by other labs.

### 10.3. Measurement Log Template

| Style/URL | Measured Dimensions | Content-Type | Transfer Size | 1st HIT/MISS | 2nd HIT/MISS | Any Bad Crop? |
| --- | --- | --- | --- | --- | --- | --- |
| Original | Measure | Measure | Measure | Measure | Measure | Measure |
| `card_320_webp_v1` | Measure | Measure | Measure | Measure | Measure | Measure |
| `card_640_webp_v1` | Measure | Measure | Measure | Measure | Measure | Measure |
| `detail_1280_webp_v1` | Measure | Measure | Measure | Measure | Measure | Measure |

Every **"Measure"** cell must be populated from real measurements; this lesson never fabricates benchmark numbers or guarantees WebP is always smaller than JPEG.

## 11. Common Errors and Troubleshooting

| Symptom | Causes to Check | Resolution |
| --- | --- | --- |
| `x-oss-process` URL returns full original | CDN stripped query string, invalid action syntax, or rule inactive | Inspect cache key and origin request, then test directly on OSS |
| `320` and `640` images return identical bytes/dimensions | CDN uses shared cache key or styles defined identically | Retain `x-oss-process` in cache key; compare real output dimensions |
| Private object returns `403` | Missing signature/permissions; query appended after signing | Generate signed URL including process params at signing time; check RAM/STS and TTL |
| `The channel can be only accessed using style` | Source image protection active and anonymous request uses raw IMG params | Use valid style URL or signed URL per policy |
| Head/logo cropped off | `m_fill` center-crops off-center subjects | Use focal-point/custom crop or `m_pad`/`m_lfit` |
| Image looks stretched | `m_fixed` applied with mismatched target aspect ratio | Switch to `m_lfit`/`m_fill`/`m_pad` |
| Portrait photo appears rotated sideways | EXIF orientation unhandled | Check `image/info` and apply auto-orientation before resize |
| Animated GIF turns into static image | Style fails to preserve animated format or uses unsupported op/format | Keep GIF format and verify animated IMG limits |
| AVIF/HEIC fails to export | Region/format/encoding limits unsupported | Fall back to WebP/JPEG or move pipeline to supported environment |
| Image replaced yet browsers show old version | Unchanged URL, unexpired cache TTL | Use new key/style version; purge selectively if needed |
| `<img>` triggers file download instead of preview | Default OSS endpoint and `Content-Disposition` / custom domain | Bind custom domain + CNAME per OSS guide; check response headers |
| OSS IMG slow with many variants | High cache miss rate, huge source images/heavy formats, IMG quotas | Trim style catalog, monitor quotas/hit ratio, pre-generate hot variants |
| CDN/OSS bills surge | Excessive redundant variants, request churn, uncached variants, oversized sources | Audit top URLs/styles, processed bytes, cache keys, and billing |
| Identical ETag despite different image sizes | OSS IMG may emit original's ETag | Verify real dimensions and byte payloads, not ETag alone |

Follow a layered diagnostic sequence: **access permissions → URL/Region/object key → processing syntax or style → format/dimension limits → CDN cache key/origin fetch → Content-Type/actual bytes → browser**. Fix the layer causing the error before widening IAM or enabling `public-read`.

## 12. Case Study Exercise and Completion Criteria

**Context:** An online marketplace holds 500,000 images in OSS. Web, Android, and iOS clients display 4:3 thumbnails, 1:1 avatars, and aspect-preserving detail views. Product images are public; seller identity documents sit in a private bucket. Currently, the frontend downloads raw 4000 × 3000 images everywhere, causing slow page loads and high egress bills. The team is deploying CDN and must prevent exposing seller ID documents.

**Requirements:**

1. Define **a catalog of at most six styles** covering 1×/2× mobile cards, avatars, details, and JPEG fallbacks; specify naming and versioning.
2. Explain the difference between `m_fill` and `m_lfit` for product images with edge-aligned text; when is `m_pad` appropriate?
3. Write two IMG URLs: a **320 × 240 WebP** card and a detail image bounded by **1280** on the longest side keeping aspect ratio.
4. Design `<picture>`/`srcset` for a 320 CSS px card supporting DPR 2 displays.
5. Propose a storage strategy for originals, dynamic renditions, and when to pre-generate variants; identify which object keys should be immutable.
6. Detail handling for **private seller documents**, covering RAM/STS, signed URLs with processing, and expiration windows—never putting everything in one `public-read` bucket.
7. Define CDN cache-key rules ensuring `style/card_320` never collides with `style/card_640`; describe verification via `X-Cache` and image dimensions.
8. Design an observability table tracking **processed bytes, cache hit ratio, `GetObject` requests, p95 latency, 403/4xx errors, IMG QPS, and OSS/CDN costs**.
9. Outline a safe workflow to adjust quality from `q_80` to `q_75` without serving inconsistent versions simultaneously.
10. If a user uploads a 300-frame GIF, explain why pixel limits must multiply by **frame count** and why animated output must be verified before release.

**Passing criteria:**

| Dimension | Requirement |
| --- | --- |
| Correctness | Proper resize modes and output formats; never confuse image styles with materialized objects |
| Security | Sensitive originals kept private; signatures include processing params; no long-lived AccessKeys shipped |
| Performance | Uses `srcset`, URL/style versioning, accurate cache keys, and cache-miss mitigation |
| Reliability | Format fallbacks, EXIF/crop checks, image bounds, and error handling |
| Operations | Real validation tests, cost tracking, safe style updates, and lab cleanup plan |

### Self-Check Questions

1. Why shouldn't a 4000 × 3000 image be sent verbatim for every 160 × 160 thumbnail across devices?
2. What is the key difference between `m_lfit` and `m_fill`?
3. Does an OSS image style automatically write a new object into the bucket?
4. Can you append `&x-oss-process=image/...` to an already-minted signed URL for a private object?
5. If a CDN strips all query strings, what breaks when two URLs request different resizes of the same object?
6. If the original image is overwritten while keeping the exact same URL, can caches serve the old image?
7. Why does quality `q_80` not mean output bytes equal 80% of original bytes?
8. When processing animated GIFs, what must you watch out for regarding output format and total pixels?
9. Why can source image protection not replace a private bucket for identity documents?
10. For public images, when should you pre-generate variants instead of running IMG on every cache miss?

**Answer guidance:** (1) wasted bytes, slow loads, and extra cost; (2) fit avoids cropping, fill center-crops to fill the box; (3) no, not with dynamic renditions; (4) no, processing params must be included at signing time; (5) cache-key collisions and/or wrong params sent to origin; (6) yes; (7) compression quality does not scale linearly with bytes; (8) preserve animation via style and include frame count in pixel totals; (9) does not restrict signed URLs or all access paths; (10) when hot variants drive high IMG throughput/latency or processing cost.

## 13. Summary and References

**OSS IMG transforms one original into multiple renditions via `x-oss-process`; image styles package operations into named contracts; CDN distributes renditions using accurate cache keys; frontends select optimal sizes via `srcset`; and RAM/STS/signed URLs safeguard private data.** Good designs keep variant counts small and monitor sharpness, transferred bytes, cache hit ratios, and costs while versioning both sources and styles for controlled evolution.

### Official Alibaba Cloud Documentation

- [OSS — Image processing (IMG) overview and limits](https://www.alibabacloud.com/help/en/oss/user-guide/overview-17)
- [OSS — Resize images](https://www.alibabacloud.com/help/en/oss/user-guide/resize-images-4)
- [OSS — Image processing methods: URL, SDK, API](https://www.alibabacloud.com/help/en/oss/user-guide/img-implementation-modes)
- [OSS — Image styles](https://www.alibabacloud.com/help/en/oss/user-guide/image-styles)
- [OSS — Convert image formats](https://www.alibabacloud.com/help/en/oss/user-guide/convert-image-formats-2)
- [OSS — Add watermarks](https://www.alibabacloud.com/help/en/oss/user-guide/add-watermarks)
- [OSS — Process private images with signed URLs (Java example)](https://www.alibabacloud.com/help/en/oss/user-guide/resize-images-4)
- [OSS — Protect source images](https://www.alibabacloud.com/help/en/oss/user-guide/protect-source-images)
- [OSS — Image processing FAQ (ETag, troubleshooting)](https://www.alibabacloud.com/help/en/oss/user-guide/faq-2)
- [OSS — Accelerate OSS access with CDN](https://www.alibabacloud.com/help/en/oss/user-guide/cdn-acceleration)
- [CDN — Custom cache key](https://www.alibabacloud.com/help/en/cdn/user-guide/create-custom-cache-keys)
- [CDN — CDN acceleration OSS FAQ](https://www.alibabacloud.com/help/en/cdn/use-cases/cdn-acceleration-oss-faq)
