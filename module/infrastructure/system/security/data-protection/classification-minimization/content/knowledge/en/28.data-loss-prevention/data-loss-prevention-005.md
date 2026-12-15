# Preventing Screenshots

## 1. What problem is screenshot prevention in Data Loss Prevention?

**Preventing screenshots** is the set of measures designed to **reduce the likelihood of sensitive data being screenshotted, screen-recorded, screen-shared, or captured from a displayed interface**. In Data Loss Prevention (DLP), the goal is not merely blocking a keyboard shortcut, but controlling **who can see what content, when, on which device/session, and through which paths data can leave the system**.

Most importantly: **no conventional software mechanism can guarantee absolute prevention of every way displayed content can be captured**. Even when the OS or application blocks known screenshot and screen-recording APIs, a viewer can still use a **camera or second device**, hand-transcribe information, or access data via another path. Consequently, "preventing screenshots" must be accurately described as **resisting or restricting specific capture channels within a threat model**, combined with **minimizing displayed info, authorization, environment controls, and traceability**.

**Example:** a support agent opens a customer profile containing phone number, address, and ID document photos. A **"Block screenshots"** toggle on the frontend does not prevent the user from calling the API to extract data, photographing with a camera, or using another machine. The solution must ask: does the agent need to view the **full original image**? Can we display only **verification status**, mask fields, require temporary scoped view access, enforce managed environments, and apply appropriate tracing marks?

The lesson **"Preventing Screenshots"** belongs to the **Data loss prevention** chapter of the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module. The module aims to design data classification and minimization policies from inventory and sensitivity labels to defining processing purposes and sharing scope. Learners apply **masking, collection limits, retention, deletion, and protecting logs, copies, and test data throughout the entire lifecycle**. This lesson focuses on **exposure risk at the display layer**, the moment when data—even if encrypted at rest and in transit—must be decrypted for a person or application to see.

### Learning Outcomes

After this lesson, learners can:

1. Describe the threat model for **screenshots, screen recording, screen sharing, remote capture, external cameras, and data copied outside the UI**.
2. Distinguish **OS/app capture restriction capabilities, capture detection, watermarking, masking, and access controls**.
3. State accurate limits across **web browsers, Android, iOS/iPadOS, Windows, macOS/Linux, managed devices, and VDI/RBI**.
4. Design policies by **classification label, data category, actor, record relationship, purpose, device, and action**.
5. Build **sensitive views** with minimal data, permissioned reveals, time bounds, and commensurate protection obligations.
6. Design privacy-aware tracing watermarks and handle screen-sharing/recording cases.
7. Write illustrative policy-as-code, server-side pseudocode, and client configuration samples.
8. Create negative/positive tests and metrics distinguishing **enforcement coverage** from **real-world leakage resistance**.
9. Analyze incidents and manage logs, screenshot evidence, copies, AI/OCR, retention, and deletion.
10. Avoid overstatements such as "web prevents screenshots," "watermarks are encryption," or "blocking screenshots eliminates leakage."

## 2. Threat model: ways displayed content is captured

A screenshot is one of many ways to **turn displayed information into a new copy**. A DLP design must inventory the following paths:

| Channel | Description | Realistic Control Capability |
| --- | --- | --- |
| **OS screenshot** | Screen capture via shortcuts or OS APIs | Some OSes/apps provide restriction mechanisms; varies by version |
| **Screen recording** | Recording screen video via tool or OS APIs | Some platforms allow detection/restriction, never absolute |
| **Screen sharing** | Broadcasting screen over meetings, remote support | May minimize/mask content or restrict features per platform |
| **Remote desktop capture** | RDP/VDI/remote tool recording or mirroring session | Controlled at server/client/VDI, product- and endpoint-dependent |
| **Browser capture API** | Web app requests tab/window/screen capture permission | App can avoid capturing itself, yet cannot ban all other apps |
| **External camera** | Phone photographing another device's screen | Virtually impossible to block absolutely via software on the displaying device |
| **Clipboard/copy** | Selecting, copying, pasting text/images | Distinct from screenshots, same exfiltration risk |
| **Print/PDF/export** | Printing or exporting to file | Requires separate permissions; do not ignore while focusing on screenshots |
| **Browser developer tools/APIs** | Reading data received by client via network/state | Screenshot controls do not protect data already sent to client |
| **Video conferencing recording** | Third party recording a meeting sharing content | Requires presentation/recording policies and participant controls |
| **Accessibility/automation** | Assistive or automation tools reading displayed content by permission | Must design proper permissions and accessibility; never treat all as attacks |
| **Device mirroring/casting** | Content sent to external monitors, TVs, AirPlay/casting | Some platforms expose capture/external display state; requires testing |

### 2.1. Defining attacker capabilities

The threat model must describe **what actors can do**:

- **Inadvertent user:** takes a screenshot and sends it to the wrong chat.
- **Authorized internal staff:** saves screenshots for another purpose or sends them externally.
- **Compromised account:** attacker uses a valid session to view and capture data.
- **Unmanaged device:** app cannot reliably control the OS, capture tools, or saved files.
- **Authorized recipient whose access later expired:** kept screenshots taken prior to revocation.
- **Third party during screen sharing:** can record video on their own device.
- **Actor with a physical camera:** captures on-screen pixels directly.

Never design a policy stating only "must block PrtSc" while ignoring the other 6 paths.

### 2.2. Defining scope of claims

Example of an accurate statement: "In the managed Android app, screens governed by the `RESTRICTED` policy use OS-supported screen capture restriction mechanisms, tested across the listed devices/versions; external camera risk and out-of-scope clients remain."

Example of a false statement: "`RESTRICTED` data can never be screenshotted."

## 3. Prevention, detection, impact limitation, and tracing are four distinct goals

| Approach | Goal | Limitation |
| --- | --- | --- |
| **Prevent at OS/app** | Block specific OS/API screen captures or blank frames as supported | Does not stop all devices or external cameras |
| **Detect capture state/event** | Know screen is being recorded/shared or a screenshot event occurred | Notification may arrive **after** capture; does not mean blocked |
| **Minimize display** | Do not render fields unnecessary for the task | Does not protect already-displayed data; must fit use case |
| **Mask/reveal** | Masked by default; reveal permitted subset when needed | Once revealed, viewer can capture it |
| **Dynamic watermark** | Add tracing marks/encourage caution when capturing | Can be cropped/edited; does not prove capturer identity absolutely |
| **Managed device/VDI** | Reduce capture/copy paths inside managed environment | Cannot control external cameras or all clients |
| **Disable print/download/copy** | Reduce alternative data export channels | Does not block screenshots |
| **Audit/anomaly** | Spot excessive viewing, aid investigations | Logs rarely prove a screenshot occurred |
| **Recipient/legal controls** | Define usage and sharing obligations | Not an absolute technical control |
| **Encryption** | Protect stored/transmitted data under specific conditions | Data must appear decrypted on screen for humans to read |

### 3.1. Claiming capabilities by "channel"

A policy can track explicit attributes:
- `OS_CAPTURE_RESTRICTION_SUPPORTED`: app enabled platform-supported OS mechanisms.
- `CAPTURE_DETECTION_AVAILABLE`: specific events or states can be observed.
- `DISPLAY_MINIMIZED`: rendered content is narrowly scoped.
- `WATERMARK_VISIBLE`: overlay verified on the view.
- `SCREEN_SHARE_HANDLING`: handling path exists when screen sharing is detected.
- `EXTERNAL_CAMERA_UNCONTROLLED`: risk outside technical scope.
- `UNMANAGED_DEVICE_RESTRICTED`: sensitive content disallowed on non-compliant devices.

Do not collapse these attributes into a single `screenshot_proof=true` flag.

## 4. Classification-aware screen protection

Assets labeled `PUBLIC`, `INTERNAL`, `CONFIDENTIAL`, `RESTRICTED`, or `UNKNOWN` may require different display experiences. However, **a label is an attribute**, not an automatic authorization mechanism.

| Illustrative Label/Category | Typical Display Design Considerations | Notes |
| --- | --- | --- |
| **PUBLIC / published** | No confidentiality screenshot block needed; may need integrity and publish controls | Drafts/sources may carry different labels |
| **INTERNAL / operations** | Scoped internal users only, light watermark or share warning if needed | Not automatically open to all devices/recipients |
| **CONFIDENTIAL / personal_contact** | Mask phones/addresses by default; task-scoped reveal, few fields | "Support role" must not reveal whole tenant |
| **CONFIDENTIAL / financial_record** | Transaction scope, avoid extra fields, limit export/copy | Vouchers may require specialized permissions |
| **RESTRICTED / identity_document** | Reduced preview, step-up auth, approved devices/workflows, capture restriction if supported | Never promise photo cannot be captured |
| **RESTRICTED / authentication_secret** | Prefer secret managers, avoid raw display unnecessarily; ultra-narrow reveal | Screenshot controls do not excuse secret exposure |
| **Sensitive derived data** | Inspect actual content of summaries/OCR/AI outputs before labeling | Never default summaries/embeddings to PUBLIC |
| **UNKNOWN/REVIEW_REQUIRED** | Hold safely, restrict display/preview until decided | Never treat missing labels as low risk |

**These taxonomies and measures are illustrative**, not mandatory legal rules for every organization. Final rules must be established by data owners and Security/Privacy based on purpose, threat model, and processing conditions.

### 4.1. High-clearance users still need purpose and business relationship

A Finance staff member authorized to view transaction payslips does not automatically have permission to view ID document photos in support cases. Before rendering any content, the server must verify **actor, action, tenant, record/case relationship, label/category, purpose, and approval if required**.

### 4.2. Do not trust classification from the browser

If a client sends `classification=PUBLIC` to disable capture protection, it is untrusted. The backend must use the **effective verified label** of the exact record/version; responses and client policies must come from authoritative sources bound to the session. A modified browser must never alter server authorization.

### 4.3. One screen containing multiple data tiers

A dashboard may display **INTERNAL order status, CONFIDENTIAL phone number, and RESTRICTED ID image** simultaneously. Do not infer the entire page's label from the route `"order details"`. Apply **component/field/asset-level protection** to decide what renders, what requires reveal, and when a separate protected environment is required.

## 5. Most important principle: display the least data possible

**The most effective screenshot prevention for unnecessary fields is not displaying those fields.** When data is absent from pixels, a screenshot cannot capture that data from the screen. This is **data minimization at the presentation layer**, paired with API minimization.

For example, a staff member checking a delivery needs:
- Required: **order ID, status, expected delivery window**.
- Conditionally needed: **partial phone number** or a proxy-contact button.
- Unneeded: **entire purchase history, ID photos, payment methods, and dozens of profile fields**.

| Display Pattern | Screenshot Risk | Better Approach |
| --- | --- | --- |
| Full customer entity in one table | One screenshot captures full PII | Query/serialize only needed fields |
| All phone numbers shown all session | Easy bulk capture | Mask and reveal per task with expiry |
| Full-resolution ID photo in list view | Especially high risk | Show status only; controlled preview when needed |
| "Hidden via CSS" while API sends raw PII | DevTools/network reveals data | Server-side projection; send only after authorization |
| Generating raw PDF to render preview | Can be downloaded/cached | Render field-restricted preview, protect object/version |
| Sensitive doc name in browser tab/title | Exposed even when body is blurred | Limit metadata/names in UI and window titles |
| Notification bars containing PII | Appears in captures or lock screens | Notifications use safe references only |

### 5.1. "Show info" buttons must authorize on the server

A UI toggle switching CSS from blur to normal does not stop raw data from existing in the DOM. For sensitive fields, **do not transmit raw values** to the client until the server authorizes the reveal for a specific task/purpose. Each reveal needs **scope and TTL or termination condition**, never a permanent entitlement.

### 5.2. Masking must fit the purpose

Showing the last 4 digits can support verification, yet for some identifiers even 4 characters plus surrounding metadata can link to an individual. **Threat-model re-identification risk.** Never assume masking makes data "anonymous."

## 6. Architecture for controls before and during rendering

~~~mermaid
flowchart TD
    A[User/service requests sensitive view] --> AUTHN[Authenticated identity/session]
    AUTHN --> PEP[Application PEP]
    RESOURCE[Trusted asset label category owner version] --> PDP[Policy decision]
    TASK[Task/tenant/record relationship] --> PDP
    DEVICE[Managed device/capture capabilities] --> PDP
    PURPOSE[Approved purpose and recipient] --> PDP
    PEP --> PDP
    PDP -->|DENY/REVIEW| STOP[Do not send raw field/asset]
    PDP -->|ALLOW_MINIMIZED| PROJ[Server-side field/record projection]
    PDP -->|Conditional ALLOW_REVEAL| REVEAL[Step-up + scoped/expiring reveal]
    PROJ --> UI[Client sensitive view]
    REVEAL --> UI
    UI --> CAPTURE[OS capture restriction if supported]
    UI --> MARK[Appropriate watermark/overlay]
    UI --> EVENT[Capture state or lifecycle signals]
    EVENT --> DECIDE[Hide/pause/review per policy]
    REVEAL --> AUDIT[Minimal decision/audit metadata]
    CAPTURE --> AUDIT
    DECIDE --> AUDIT
~~~

A **PEP (Policy Enforcement Point)** must exist at the backend/data-access layer; the client is a **supplementary presentation enforcement layer**. The **PDP** issues conditional decisions, while device/capture-support signals may arrive from managed clients with trusted attestation when available. Never treat a self-declared `secureDevice=true` client header as device verification.

### 6.1. Policies must distinguish "allowed to view" from "allowed to export"

An `ALLOW_VIEW` decision does not imply `ALLOW_DOWNLOAD_ORIGINAL`, `ALLOW_EXPORT`, `ALLOW_PRINT`, `ALLOW_COPY`, `ALLOW_SCREEN_SHARE`, or `ALLOW_AI_UPLOAD`. Preventing leakage requires governing every egress path of raw data, not only screenshots.

### 6.2. Do not ask the client to prove the impossible

A web server generally cannot verify "no external camera is pointed at the screen" or "no capture software is running." A managed-device signal can carry value in enterprise setups, yet still requires recording **attestation source, trust level, freshness, and verifiable control types**.

## 7. Masking, reveals, and permission-bounded sessions

A practical pattern is **hiding sensitive info by default and authorizing display only when the task genuinely requires it**.

### 7.1. Illustrative reveal flow

1. User views an assigned record/case; API returns only **masked/safe fields**.
2. User clicks **Reveal protected field** and provides an approved workflow purpose.
3. Server re-verifies identity, session assurance, role, tenant, record/case, purpose, asset label/version.
4. For sensitive actions, policy may require **MFA/step-up, approval, or a managed environment**.
5. Server returns **minimal fields** for the permitted session, never the whole entity.
6. UI applies platform-supported capture restrictions, watermarks, and usage notices.
7. Upon timeout, navigating away, losing focus/switching apps, or revocation, **re-mask fields and stop serving new data** per policy.
8. Audit logs record only **who, field/category, task, decision, timestamp, and reason ref**, never raw values.

### 7.2. Clearing UI does not wipe transmitted bytes

Returning the UI to masked state does not erase browser memory, network caches, prior screenshots, or user devices containing plaintext. Therefore, **minimize server responses from the start**, apply proper cache policies, and avoid shared response caches for sensitive data. Never claim values were "recalled" just because on-screen fields were re-masked.

### 7.3. Avoid timeouts so short they break workflows

Overly short timeouts force staff to repeatedly reveal fields, encouraging them to photograph the screen "for convenience." Run **positive tests** and gather workflow feedback; calibrate TTLs, workflows, and field counts by risk rather than guesswork.

## 8. Dynamic watermarks: traceability, not content locking

**Visible dynamic watermarks** can display **organization name, purpose, safe session identifier, timestamp, and protected-content notice** across key regions of a sensitive view. Their purpose is **increasing traceability and deterring unauthorized sharing**, not rendering captured images unusable.

### 8.1. Effective watermarks account for cropping

Design choices:
- Place in **multiple positions**, faintly legible without obscuring operational fields.
- Bind to a **safe session/case ref** rather than employee/customer raw PII.
- Avoid placing a single label in one corner where it is easily cropped out.
- Define watermarks for **permitted exports/prints** separately from UI overlays.
- Test **zoom, responsiveness, dark mode, multi-monitor, screen sharing, and accessibility**.
- Protect the mapping between watermark tokens and identities in audit stores with restricted access.
- Never embed raw emails/employee IDs/addresses in watermarks since screenshots may leak.

### 8.2. Watermarks can be edited or removed

Screenshots can be cropped, edited, OCR'd, and re-rendered; watermarks do not prove conclusively **who took the photo**, as devices/systems may be shared or accounts compromised. Never use watermarks as **sole proof** for attribution; combine logs, session evidence, and fair investigative procedures.

### 8.3. Watermarks do not replace data policies

A screen displaying 200,000 customers with a watermark **still allows capturing huge datasets**. Reduce lists and fields first, then add watermarks where helpful.

## 9. Web browsers: what is possible and what is not?

In standard web browsers, **page JavaScript has no universal, standard API to ban OS screenshots** of a tab or window. Browsers do not control the underlying OS, external applications, or physical cameras.

### 9.1. Feasible measures

- Minimize records/fields on the server; render **masked views** by default.
- Reveal only via **server authorization** when needed.
- Apply UI watermarks; consider controlled time/session/case references.
- Apply appropriate `Cache-Control` headers to sensitive responses, avoiding shared caches.
- Optionally restrict **print/download/copy menus** as defense-in-depth for permitted paths, without calling it screenshot prevention.
- When the page loses focus/visibility, **re-mask content** per policy (weighing UX trade-offs); never promise the event always fires before a screenshot.
- Check **screen sharing initiated by the web app itself**: if the app integrates capture, enforce permission/consent and restrict shared content.
- Pair with **managed browsers, endpoint DLP, CASB/SWG** when the organization controls devices and channels.

### 9.2. Techniques that must NOT be marketed as "screenshot locking"

| Technique | Why Insufficient |
| --- | --- |
| Intercepting **PrintScreen** key events | OS/other tools/other shortcuts need not route through the page |
| Disabling right-click, text selection | Does not stop APIs, OS screenshots, external cameras |
| CSS `user-select: none` | Limits selection only; DOM/network may still hold data |
| Blocking `Ctrl+P` | Blocks one print shortcut; has no effect on OS capture |
| CSS overlay shown only on blur/focus loss | Captures can occur while the page has focus |
| Blurring/hiding values while API returns raw | DevTools, state, cache retain raw data |
| Blocking DevTools via JavaScript | Not a trustworthy security control |
| Claiming "screen record detector for all browsers" | Web apps generally cannot detect every screen recorder |
| Corner watermark | Easily cropped, edited, or absent from captured region |

### 9.3. Browser apps and native wrappers

A WebView running inside an Android/iOS app can invoke **native OS mechanisms on the host window containing the WebView** if supported and properly implemented. That is a **native host/platform capability**, not generic web JavaScript. Test navigation, popups, picture-in-picture, system dialogs, and secondary windows.

## 10. Android: FLAG_SECURE and practical scope

On Android, apps can use `WindowManager.LayoutParams.FLAG_SECURE` to ask the system to protect window content from **certain screenshots/screen recordings/insecure displays** as supported by the device and Android version.

### 10.1. Accurate understanding

- The flag applies to a **window** or managed display surface, not automatically per field.
- Set/update before/when opening a **sensitive activity/view**; check dialogs, popups, and lifecycles.
- When rendering `RESTRICTED` alongside other components in one window, protect the **entire window** or isolate onto a dedicated screen.
- Enabling the flag never justifies claiming **external cameras cannot photograph it**, nor does it replace API authorization.
- Test across in-scope **Android versions, devices/OEMs, screen recorders, task switchers, recent apps, casting, and external displays**.
- OS behaviors and APIs evolve; verify against **official documentation for target versions** before rollout.

### 10.2. UX and policy considerations

Banking or evidence apps may require the flag on sensitive screens; however, locking every screen may prevent users from saving **legitimate receipts** or requesting technical support. Separate **permitted receipt/statement exports** from **raw evidence views** instead of breaking valid features. For use cases where users are entitled to copies, provide an **authorized export channel**.

### 10.3. The flag is one component of a control program

Defense model: **minimal-data APIs + user/case authorization + `FLAG_SECURE` on sensitive windows + watermarks where appropriate + session restrictions + auditing**. If the backend still returns out-of-scope raw records, the flag cannot fix that flaw.

## 11. iOS/iPadOS: never promise universal screenshot blocking

On iOS/iPadOS, apps receive certain **screen capture/recording signals and screenshot notifications**, yet must not assume a **universal public API that prevents all screenshots of arbitrary views** like a master switch.

### 11.1. Distinguish detection from prevention

- A **screenshot event notification** may fire **after the user has already captured the image**; reacting then cannot block bytes of the prior screenshot.
- For **screen recording, mirroring, or capture state**, APIs/signals may allow the app to **hide or replace displayed content upon observing the condition**, depending on OS version and capture region.
- Swapping views after an event **does not guarantee the first frame was uncaptured**. Test timing and lifecycle edge cases.
- Avoid hacks embedding arbitrary UI inside **secure text entry** fields or using private APIs to claim screenshot blocking; these can be unsupported, brittle, and break accessibility.
- External screen sharing and external cameras can still record content.

### 11.2. Viable design

Minimize fields pre-render, mask by default, enable task-scoped reveals, detect capture state where platform supports it, switch to a **safe placeholder** when policy demands, apply watermarks, and restrict permitted devices/channels. Review **version-exact platform APIs** and test on real devices, especially regarding delayed notifications.

### 11.3. Anti-pattern example

An app catching a screenshot notification and displaying `"Image deleted"` has **no technical basis** if the OS already saved the image. A more appropriate response is **logging the signal within permitted bounds, masking subsequent frames, and showing guidance/warnings**—never automatically accusing the user of misconduct when screenshots may serve valid needs.

## 12. Windows desktop: display affinity and limits

Windows provides `SetWindowDisplayAffinity` with modes such as `WDA_EXCLUDEFROMCAPTURE` on supported versions, which can ask the OS to **exclude a specific application window's contents from certain OS-managed capture paths**.

Key caveats:
- Applies only under specific API conditions and to **windows owned by the process**, not banning all screenshots system-wide.
- Behavior can vary across Windows versions, DWM/desktop composition, remote sessions, and capture APIs.
- Does not prevent **physical cameras, capture tools/hardware outside the supported model, or deeply compromised endpoints**.
- If the app spawns **popups, child processes, new windows, or browsers** without protection, gaps appear.
- Check **return/error codes** and verify runtime effect rather than calling the API and marking `"secure"`.
- This is not **DRM** or proof of absolute leak prevention.

### 12.1. When to use?

In a managed desktop app, use it as an **additional layer** for windows displaying `RESTRICTED` records. Still restrict **data queries, copy/export capabilities, service accounts, local caches, and alternate interfaces**. If runtime affinity cannot be verified, report `UNKNOWN/UNSUPPORTED` rather than `PASS`.

## 13. macOS, Linux, and other desktop environments

Screen capture restriction capabilities **depend on desktop environment, compositor, APIs, and OS management mechanisms**, with no universal command reliable across all machines.

- **macOS:** the OS governs app screen-recording/screen-capture permissions and window observation APIs; specific view protection behavior must be verified per OS version and capture method. Never claim disabling one app's own permission **stops all other apps from capturing**.
- **Linux:** X11 and Wayland differ in permission models, compositors, and capture paths. Never equate sandbox/browser/Wayland with a guaranteed DLP feature blocking all screenshots.
- **Remote desktop, virtualization, containerized UI:** display passes through an extra rendering layer; native flags may not apply reliably outside tested scope.
- **Multi-monitor/casting:** windows can be dragged, mirrored, or cast to external displays. Test against the real architecture.

### 13.1. Capability detection and fail-safe design

If a use case mandates capture restrictions that a device lacks or cannot reliably attest, **do not deliver raw `RESTRICTED` content**; offer **masked views, server-side computation, managed environments, or approved channels** instead. For lower-risk use cases, policy may permit display while documenting residual risk. Never stamp `CAPTURE_BLOCKED` on platforms lacking verification evidence.

## 14. MDM/UEM, managed devices, and endpoint DLP

Device management platforms such as **Mobile Device Management (MDM)** or **Unified Endpoint Management (UEM)** can enforce constraints on apps, devices, and certain capture/sharing features depending on **OS, enrollment mode, policy, and license edition**. They do not make any device photograph-proof.

| Control Group | Role | Points to Verify |
| --- | --- | --- |
| **Enrollment/managed app** | Identifies governed device or app | Attestation trust and device state |
| **OS screen-capture restriction** | Applies restriction if OS/management mode supports | Mode, OS version, user override limits |
| **App protection policy** | Reduces copy/paste, save-as, unapproved sharing | Exact apps/actions supported |
| **Conditional access** | Restricts `RESTRICTED` views on unmanaged devices | Whether client/app/backend truly enforces |
| **Endpoint DLP** | Detects or blocks copying/capturing per product capability | Uncovered platforms and channels |
| **Managed browser** | Controls SaaS access, downloads/uploads, sometimes capture | Does not automatically govern other apps |
| **Remote wipe** | Handles managed device/app stores when supported | Does not wipe photos moved to another device |
| **Device posture** | Evaluates compliance and device risk | Stale/spoofed attestation, offline state |

### 14.1. Using managed-device status properly

Sensitive decisions must not trust **client-added HTTP headers** or user-agent strings. Use protected signals and verify freshness via approved mechanisms. A "managed" device does not prove all capture software is disabled.

### 14.2. Personal devices and exceptions

Tasks requiring `RESTRICTED` data may mandate organization-managed environments. When supporting **BYOD or specialized assistive devices**, provide **data-reduced views, protected remote workflows, or case-scoped grants** rather than ignoring user needs or driving users to unofficial channels.

## 15. VDI, remote browser isolation, and thin clients

**Virtual Desktop Infrastructure (VDI)**, **Remote Browser Isolation (RBI)**, and remote app models help **keep original data inside organization-controlled infrastructure**, reducing downloads, clipboard transfers, local disk writes, and certain client-side captures depending on the product.

### 15.1. Separating content and pixels

A remote application can render content server-side and stream **pixels** to the endpoint. This avoids sending full raw JSON/files or direct access to the device, yet **pixels are still information**: viewers can still take screenshots, record video, or use external cameras whenever the endpoint displays them.

### 15.2. Helpful measures

- Disallow out-of-scope downloads/clipboard/printing from `RESTRICTED` sessions.
- Restrict permitted users, devices, regions, and applications.
- Apply session/case watermarks in server-rendered views where appropriate.
- Limit temp file storage on endpoints and enforce controlled session timeouts.
- Audit record opens/reveals rather than recording full session video without purpose.
- Govern screen sharing/recording per actual VDI and endpoint capabilities.
- Test **browser VDI, desktop clients, multi-monitor, reconnect, resume, and screen sharing**.
- Evaluate latency, availability, accessibility, and legitimate business needs.

### 15.3. Do not equate VDI with camera resistance

A report stating "cannot screenshot in VDI" is valid only if it specifies **the exact APIs/tools/devices tested**. There is no basis to claim a smartphone camera cannot photograph pixels shown on screen.

## 16. Screen sharing, online meetings, and presenting sensitive content

Risks often stem from **authorized viewers accidentally sharing their entire screen** during meetings, demos, remote support, or training.

| Context | Controls to Consider |
| --- | --- |
| Production demos | Prefer synthetic fixtures, approved staging, dedicated screens |
| Remote support | Share only the required window; hide notifications and customer fields |
| Evidence reviews | Use secure review workflows, restrict attendees/recording, minimize fields |
| Recorded meetings | Define recorder, video storage, and retention |
| Sharing with vendors | Recipient/purpose review, minimize content pre-share |
| Remote helpdesk | Specific session permissions, audit, never grant full file/API access |
| Internal training | Never use raw production PII when synthetic suffices |
| Multi-monitor | Isolate sensitive content; test screen/window picker |

### 16.1. Proactively build a "safe presentation mode"

Applications can provide a **presentation/demo mode** rendering only minimized fields, blurring identifiers per policy, and warning before app-managed screen sharing starts. This is a **source-side control** and does not promise detecting every OS screen-sharing tool.

### 16.2. When the app detects active capture

If the platform provides trusted signals of recording/mirroring state, policies can **hide protected views or show placeholders**, log event metadata, and guide users. Never claim all frames prior to the event were protected or that all recorders are detected.

### 16.3. Meeting videos are derived data

If a meeting displays `CONFIDENTIAL`/`RESTRICTED` records, **recordings, transcripts, thumbnails, and AI meeting notes** can hold the same sensitive content. They require separate classification, permissions, purposes, retention, and deletion—never assume meeting videos are `INTERNAL` by default.

## 17. Accessibility, usability, and legitimate user rights

An "anti-screenshot" mechanism can hinder **users needing assistive devices, screen readers, remote assistance, or lawful copy retention**. Sound security addresses these scenarios by policy without opening blanket permissions.

### 17.1. Balancing by use case

- **Omit excess data by default** rather than hiding text behind unreadable overlays.
- Maintain proper **contrast, font scaling, focus order, and keyboard navigation** on permitted views.
- Watermarks must not obscure critical fields or create excessive noise for visually impaired users.
- For screen readers/assistive technologies, protection decisions must weigh **legitimate accessibility rights and data received by tools**, rather than disabling accessibility globally.
- For legitimate receipts/evidence needs, provide **attested exports/receipts** scoped by action/record/purpose instead of forcing users to take screenshots.
- Maintain **authorized review/exception paths** with bounded scope and duration.
- Measure task completion, workaround capture rates, and user feedback—not solely block counts.

### 17.2. False sense of security causes operational harm

If a system claims "nobody can take screenshots" yet staff easily snap photos with phones, they may misunderstand protection levels. Product messaging should be **accurate**: "This screen restricts specific capture methods on supported devices; do not share data outside approved purposes."

## 18. Display decision matrix by actor, data, and device

The following matrix is an **illustrative learning example**, not granted permissions for any organization.

| Actor and Task | Asset | Device/Channel | Decision and Obligations |
| --- | --- | --- | --- |
| Guest views published FAQ | `PUBLIC`/published | Standard browser | `ALLOW_VIEW`, no confidentiality capture restriction needed |
| Support views assigned ticket status | `INTERNAL`/`CONFIDENTIAL` | Authenticated browser | `ALLOW_MINIMIZED`; only required fields |
| Support needs to contact customer in ticket | `CONFIDENTIAL`/personal_contact | Managed browser/desktop | `MASK` by default; task-limited reveal, audit |
| Reviewer opens identity document photo | `RESTRICTED`/identity_document | Policy-supporting native managed app | Step-up, secure view, capture restriction if supported, watermark |
| Reviewer opens same photo on unmanaged device | `RESTRICTED`/identity_document | BYOD browser | `DENY_RAW`, offer safe summary/approved device |
| Finance opens transaction voucher | `CONFIDENTIAL`/financial_record | Approved workspace | Record and action scope; no bulk export |
| Platform admin fixes infrastructure | `RESTRICTED` data in storage | Admin console | No default raw content decryption |
| User entitled to own copy | Data subject record | Authenticated channel | Scoped export, never blocked solely by screen policy |
| AI assistant retrieves `RESTRICTED` content | Sensitive chunk | Tool/RAG | `DENY` out of scope; screenshot flag irrelevant |
| Staff demos product | Formerly used production PII | Meeting screen share | Switch to synthetic/presentation-safe data |
| User holds reveal yet assignment expires | `CONFIDENTIAL` | Any client | Revalidate, deny further raw data |
| `UNKNOWN` label yet client claims `PUBLIC` | `UNKNOWN` | Unmanaged browser | `REVIEW_REQUIRED`; distrust client label |

### 18.1. Mixed policies

A system can let **support agents** see order status on any authenticated device, yet allow **ID photos** only on managed desktops with dedicated permissions. That is why a rigid "all screens must block capture" policy fails.

### 18.2. Obligations must actually be enforced

A PDP may return `ALLOW_WITH_MASKING_AND_CAPTURE_RESTRICTION`. If the client lacks the restriction yet policy marks it mandatory, the app must return `DENY_RAW` or an alternate environment—never silently drop the obligation and keep sending data.

## 19. Policy-as-code: defining label-based screenshot protection

The YAML below is an **illustrative policy configuration**, not syntax for a specific MDM, DLP, or OS. Fields like `approved`/`reviewed` must connect to **real registries and approvals** prior to enforcement.

~~~yaml
policy_id: classification-aware-screen-protection-v3
version: 3
state: APPROVED_POLICY
service: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION
chapter: Data loss prevention
topic: Screenshot prevention
policy_owner: information-security-and-privacy
data_owner_registry_ref: trusted-data-catalog
classification_registry_ref: trusted-effective-labels
purpose_registry_ref: approved-processing-purposes
device_registry_ref: approved-managed-device-posture
user_authorization_ref: trusted-identity-and-relationship-policy

defaults:
  unknown_label: REVIEW_REQUIRED
  missing_purpose: DENY_RAW
  missing_record_relationship: DENY_RAW
  client_claimed_capture_support: NOT_TRUSTED
  unsupported_mandatory_capture_control: DENY_RAW
  policy_engine_unavailable: DENY_RAW_AND_ALERT
  unverified_device: MINIMIZED_ONLY

actions:
  - view_minimized
  - reveal_field
  - view_original_document
  - download_original
  - export_authorized_copy
  - print
  - screen_share
  - use_ai_tool

label_controls:
  - label: PUBLIC
    required:
      - authorized_publication_version
    display: APPROVED_CONTENT_ONLY
    capture_restriction_required: false

  - label: INTERNAL
    required:
      - authenticated_identity
      - tenant_and_task_scope
      - approved_purpose
    display: MINIMIZED_BY_DEFAULT
    watermark: OPTIONAL_BY_RISK
    capture_restriction_required: false

  - label: CONFIDENTIAL
    required:
      - authenticated_identity
      - current_record_relationship
      - approved_purpose
      - field_allowlist
    display: MASKED_BY_DEFAULT
    reveal:
      require_server_authorization: true
      time_bound: true
      audit_metadata_only: true
    watermark: DYNAMIC_WITH_SAFE_SESSION_REF
    capture_restriction: ENABLE_WHERE_SUPPORTED
    unmanaged_device: MINIMIZED_ONLY

  - label: RESTRICTED
    required:
      - authenticated_identity
      - current_record_relationship
      - purpose_and_case_specific_authorization
      - category_specific_controls
      - approved_processing_environment
    display: SAFE_SUMMARY_UNLESS_REVEAL_APPROVED
    original_document:
      require_separate_action: true
      require_step_up_by_risk_policy: true
      no_shared_response_cache: true
    watermark: DYNAMIC_WITH_SAFE_SESSION_REF
    capture_restriction: REQUIRED_WHEN_APPROVED_WORKFLOW_SUPPORTS_IT
    unsupported_client: DENY_ORIGINAL_OFFER_SAFE_ALTERNATIVE

category_overrides:
  - category: authentication_secret
    render_original_by_default: false
    redirect_to_secret_workflow: true
    prohibit_unapproved_prompt_log_and_export: true

  - category: identity_document
    preview_only_when_possible: true
    watermark: DYNAMIC_WITH_SAFE_SESSION_REF
    limit_original_view_to_approved_reviewers: true

  - category: personal_contact
    allowed_fields_source: purpose_specific_field_allowlist
    default_render: MASKED

capture_capabilities:
  browser:
    cannot_guarantee_os_screenshot_block: true
    measures:
      - server_side_minimization
      - reveal_by_authorized_action
      - watermark_if_required
      - sensitive_cache_controls
  android_managed_native:
    request_os_capture_restriction_if_supported: true
    verify_activity_and_window_scope: true
  ios_ipados_native:
    distinguish_capture_detection_from_prevention: true
    on_observable_capture_state: MASK_OR_PAUSE_BY_POLICY
  windows_native:
    use_supported_window_capture_exclusion_if_reviewed: true
    verify_runtime_affinity_result: true
  desktop_other:
    capability_assessment_required: true
    claim_universal_prevention: false

watermark:
  use_opaque_session_reference: true
  do_not_embed_raw_personal_identifiers: true
  test_accessibility_and_visibility: true
  linkage_registry_access: need_to_know
  absolute_proof_of_capturer: false

lifecycle:
  on_label_or_assignment_change:
    - revalidate_access
    - invalidate_authorized_reveal
    - update_client_display_state
  on_session_end:
    - mask_sensitive_fields
    - expire_sensitive_view_capabilities
  on_deletion_or_retention_expiry:
    - stop_new_access
    - process_source_and_derived_copies
  on_restore:
    - reapply_current_acl_label_and_deletion_ledger

audit:
  allowed:
    - safe_actor_and_asset_refs
    - policy_version
    - label_version
    - action
    - decision_and_reason_code
    - device_capability_class
    - time_and_outcome
  prohibited:
    - raw_secret
    - full_customer_record
    - screenshot_image_by_default
    - clipboard_content
    - unredacted_camera_frame
    - full_signed_url

exceptions:
  approval_ref: authorized-sensitive-access-review
  require:
    - specific_asset_version
    - action_purpose_and_recipient
    - actor_scope
    - justification
    - expiration
    - compensating_controls
    - minimal_audit_evidence

review_triggers:
  - new_client_os_version_or_capture_api
  - new_data_category_or_classification
  - new_device_management_profile
  - new_screen_sharing_or_ai_integration
  - changed_session_record_or_export_policy
  - observed_capture_bypass_or_data_incident
  - changed_retention_or_backup_workflow
~~~

### 19.1. Policy intent differs from enforcement capability

In YAML, `capture_restriction: REQUIRED` is only a **requirement**, not proof the OS enforced it. Tooling or PEPs must translate it into real configurations, test outcomes, and **restrict raw display** if unmet rather than serving data and marking `PASS`.

### 19.2. Conflict precedence

Category rules such as `authentication_secret: render_original_by_default=false` must be evaluated alongside general `RESTRICTED` rules. Never let high-clearance viewers unlock secrets automatically, or let under-authorized exceptions override mandatory restrictions. Define **deny-overrides, exception scope, and auditing** inside the policy engine.

## 20. Pseudocode: server-side view and field reveal decisions

The pseudocode below illustrates **decisions starting from data and tasks**, not treating screenshot flags as the sole criterion. Services are abstract, not production libraries.

~~~python
def evaluate_sensitive_view(actor, asset_ref, task_ref, action, services):
    identity = services.identity.authenticate(actor)
    if not identity.active:
        return {"decision": "DENY", "reason": "identity"}

    asset = services.catalog.current_version(asset_ref)
    if asset is None or asset.deleted or asset.quarantined:
        return {"decision": "DENY", "reason": "asset_unavailable"}

    label = services.classification.verified_effective_label(asset)
    if label is None:
        return {"decision": "REVIEW_REQUIRED", "reason": "label_unknown"}

    task = services.workflow.current_task_for(identity, task_ref)
    if task is None or not services.relationship.assigned_to_asset(
        identity, task, asset
    ):
        return {"decision": "DENY", "reason": "record_scope"}

    purpose = services.workflow.approved_purpose(task, action)
    if purpose is None:
        return {"decision": "DENY", "reason": "purpose"}

    policy = services.policies.active_for(
        asset.record_class, label.name, asset.category_tags, action
    )
    if policy is None or not services.policies.is_trusted(policy):
        return {"decision": "DENY", "reason": "policy_unavailable"}

    device = services.device_trust.current_verified_posture(identity)
    if not services.authorization.allows(
        identity=identity, asset=asset,
        task=task, action=action, purpose=purpose, policy=policy
    ):
        return {"decision": "DENY", "reason": "authorization"}

    if action == "view_original_document":
        if not policy.original_view_permitted(device, identity):
            return {
                "decision": "MINIMIZED_ONLY",
                "reason": "client_or_permission_insufficient",
            }

    fields = policy.allowed_fields(identity, asset, purpose, action)
    if not fields:
        return {"decision": "DENY", "reason": "no_fields"}

    return {
        "decision": "ALLOW",
        "asset_version": asset.version,
        "label_version": label.version,
        "policy_version": policy.version,
        "fields": fields,
        "display_mode": policy.display_mode_for(action, device),
        "required_obligations": policy.obligations_for(device, action),
    }


def deliver_sensitive_view(actor, ref, task_ref, action, services):
    grant = evaluate_sensitive_view(
        actor, ref, task_ref, action, services
    )
    services.audit.metadata_only(actor, ref, action, grant)
    if grant["decision"] != "ALLOW":
        return services.responses.safe_masked_or_denied(grant)

    # Do not serialize the full entity and merely blur with CSS.
    data = services.data_access.project_authorized_fields(
        asset_ref=ref,
        exact_version=grant["asset_version"],
        allowed_fields=grant["fields"],
        enforce_tenant_scope=True,
    )

    if not services.authorization.revalidate_before_delivery(
        actor, ref, task_ref, grant
    ):
        return services.responses.safe_denied()

    return services.responses.apply_display_policy(
        data, display_mode=grant["display_mode"],
        obligations=grant["required_obligations"],
    )
~~~

### 20.1. Points to verify during implementation

- Omit **raw fields** from responses whenever the decision is `MINIMIZED_ONLY` or `DENY`.
- Only **trusted server data** determines labels, asset versions, purposes, and record scope.
- Client obligations like screenshot restrictions **cannot be verified conclusively from the web**.
- Time-limited reveal tokens do not ensure the recipient erases previously fetched bytes.
- Sensitive response caches must key on **principal/tenant/purpose/asset version** or enforce `no-store`.
- Re-check permissions when **record ownership changes, labels escalate, or roles are revoked**.
- Every list/search/preview/download/export endpoint needs a **separate action policy**.
- Pseudocode is conceptual and lacks full concurrency, distributed cache, and framework controls.

## 21. Android Kotlin example: restricting screenshots of a sensitive window

The snippet illustrates **toggling `FLAG_SECURE`** on a managed Android Activity. It is a **minimal API illustration**, not a standalone security module; confirm behavior against target Android SDKs and devices.

~~~kotlin
import android.os.Bundle
import android.view.WindowManager
import androidx.appcompat.app.AppCompatActivity

class SensitiveEvidenceActivity : AppCompatActivity() {

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)

        // Ask the OS to restrict supported capture mechanisms.
        window.addFlags(WindowManager.LayoutParams.FLAG_SECURE)

        // This UI must render only server-authorized fields.
        // Do not pass the original file to the Activity unless truly required.
        setContentView(R.layout.activity_sensitive_evidence)
    }

    override fun onDestroy() {
        // Keep lifecycle clear: an insensitive window is not automatically
        // protected by this Activity.
        super.onDestroy()
    }
}
~~~

### 21.1. What this snippet does NOT do

- Does not check identity, tenant, case assignment, or purpose.
- Does not stop **external cameras**.
- Does not guarantee every **popup, dialog, surface, external display, and embedded WebView** on every device receives identical protection.
- Does not remove plaintext from logs, clipboards, local caches, or network responses.
- Does not provide legitimate user exports, UX, accessibility, or auditing.
- Does not prove the OS blocked any capture without **runtime testing**.

### 21.2. Setting the flag properly

Apply the flag **before rendering sensitive data**. When transitioning views, manage window lifecycles carefully; never drop protection accidentally during animations, dialogs, or activity transitions. Where sensitive content appears across multiple windows, **inventory and test each window**. Never toggle the flag based on client-declared labels.

### 21.3. API checks vs. real-world testing

Tests must open an authorized session and test screenshots/recordings using **representative methods** on in-scope devices/versions; if content is blanked in captured images, conclude **the tested path was restricted**, not universal prevention.

## 22. Browsers and capture events: supporting UI logic, not OS blocking

On the web, build **sensitive content view state** to hide when the user is no longer actively working, without advertising JavaScript as a screenshot blocker.

~~~javascript
// UI concept pseudocode; does not replace backend authorization.
// visibilitychange behavior varies by browser/OS.
let revealActive = false;

async function requestReveal(taskRef, assetRef) {
  const result = await requestServerApprovedReveal(taskRef, assetRef);

  if (result.decision !== "ALLOW") {
    renderMaskedView();
    revealActive = false;
    return;
  }

  // Use only fields actually returned by server per authorization.
  renderAuthorizedFields(result.allowedFields);
  revealActive = true;
  enableApprovedWatermark(result.safeSessionRef);
}

function hideSensitiveUi() {
  if (revealActive) {
    renderMaskedView();
    revealActive = false;
  }
}

document.addEventListener("visibilitychange", () => {
  if (document.hidden) {
    hideSensitiveUi();
  }
});

// None of this JS guarantees preventing OS screenshots.
~~~

### 22.1. Web application risks

This snippet cannot "erase" raw values from network logs, browser memory, script state, or already-taken screenshots. Never return raw JSON pre-reveal hoping CSS masking suffices. Captures **while the page remains visible** occur routinely without firing `visibilitychange`.

### 22.2. How to improve

Backends must return **authorized projections**; clients minimize caching/persistence; watermarks use safe references; focus loss and session timeouts are tested on target browsers. For `RESTRICTED` data mandating OS capture blocking, require **verified native/managed environments or avoid displaying originals on ordinary web browsers**.

## 23. State machine for sensitive views and capture handling

A state machine separates **granted view, active display, capture observation, and revocation states**.

~~~mermaid
stateDiagram-v2
    [*] --> MASKED
    MASKED --> AUTHORIZING: Request reveal
    AUTHORIZING --> MASKED: DENY / REVIEW
    AUTHORIZING --> PROTECTED_VIEW: ALLOW + obligations satisfied
    PROTECTED_VIEW --> MASKED: Timeout / task changed
    PROTECTED_VIEW --> CAPTURE_OBSERVED: Capture signal if supported
    CAPTURE_OBSERVED --> MASKED: Policy requires hide/pause
    CAPTURE_OBSERVED --> PROTECTED_VIEW: Reviewed continuation
    PROTECTED_VIEW --> REVOKED: Assignment or label changes
    MASKED --> REVOKED: Session revoked
    REVOKED --> [*]
~~~

**`CAPTURE_OBSERVED` does not mean `CAPTURE_PREVENTED`.** Notifications may arrive post-screenshot, or indicate recording state without revealing which frames were saved.

### 23.1. Mid-session permission changes

If a record is reassigned, escalated to `RESTRICTED`, or the device loses compliance, the app must **stop serving new raw data, invalidate scoped reveals, and update the view** within observable limits. Never claim this deletes previously taken photos. For long-lived sessions and offline clients, implement **session expiry, revocation, and reconnect checks**.

### 23.2. Preventing races and TOCTOU

Checking rights only when opening a tab fails if an original document fetch finishes seconds later after access was revoked. Revalidate at **data delivery**, binding asset/label/policy versions; for video streams/remote views, define mid-session revocation semantics.

## 24. Non-screenshot bypasses: APIs, caches, exports, and AI

When designing screenshot resistance, check **where data exits via other routes**. Restricting window capture while leaving APIs returning raw data renders the control ineffective.

| Data Path | Example | Control |
| --- | --- | --- |
| **GET API** | User changes object ID to read another record | Object-level authorization, tenant/relationship |
| **GraphQL** | Sensitive field resolver despite UI omission | Field-level policy on resolvers |
| **Search/list** | Snippets or titles containing PII | Metadata ACLs, query scoping |
| **Download endpoint** | Original photo despite preview-only UI | Separate action, recipient, and channel controls |
| **Export/print** | CSV/PDF holding bulk records | Bulk entitlements, minimization, and lifecycle |
| **Clipboard** | Copying raw fields while UI is revealed | Controlled action; never equate copy-disable with screenshot block |
| **Browser cache** | Raw responses cached across users | `No-store`/scope isolation and TTL |
| **Mobile local store** | SQLite/cache keeps plaintext post-logout | Data minimization, secure storage, deletion |
| **CDN/presigned URL** | Original file accessible outside UI | Link TTL/scope, proxy if needed, access revalidation |
| **RAG/AI tools** | Agent calls `readAllCustomers` instead of exact record | Tool gateway scoped by user/tenant/field/purpose |
| **Logs/APM** | Raw screenshots or request payloads logged | Metadata-only observability |
| **Meeting recordings** | Screen shares saved in SaaS video | Recording controls, recipient/retention |
| **Backup/restore** | Resurrects deleted data/old permissions | Reapply current labels/ACLs/deletion ledger |

### 24.1. Do not use "no screenshot" to mask access flaws

If a user can read all data via APIs, a browser script or HTTP client can copy everything **without taking a screenshot**. The foundation remains **data classification, need-to-know, least privilege, field projection, purpose, and recipient rules**.

### 24.2. When users are entitled to copies

An individual may have legitimate rights to receive their own records or savable receipts. Screenshot restrictions must not block lawful rights/workflows. Design dedicated **authenticated, protected, time-bounded copy export channels** so users do not need screenshots.

## 25. Logs, screenshot evidence, and privacy

Systems must not automatically **capture screenshots of entire user sessions** simply to check if someone took a screenshot. Surveillance images often capture **excess PII, secrets, and out-of-purpose info**, creating greater risk than the capture being prevented.

### 25.1. Minimum audit metadata

| Event | Acceptable to Store | Avoid Storing by Default |
| --- | --- | --- |
| Sensitive view requested | Safe actor/asset refs, task/action, label/version, time | Raw record |
| Reveal approved | Policy ID/version, purpose, field categories, TTL | Full revealed values |
| Capture restriction enabled | Platform, capability class, result, OS version band | Full screen capture |
| Capture state observed | Event type, timestamp, scope/confidence | Actual image or arbitrary device filenames |
| Reveal ended/revoked | End reason, asset version, and outcome | End-of-session screen snapshot |
| Export/print permitted | Action, scope, recipient, delivery state | Raw file inside audit logs |
| Exception approved | Approver ref, case, purpose, expiry | Record copy inside general tickets |
| Suspected leak | Safe evidence ref, incident scope, reviewer | Unprotected screenshots in APM |

### 25.2. A screenshot event does not prove a violation

A user may screenshot non-sensitive content, save support evidence, or act outside the app. **A capture event does not automatically prove a leak occurred, malicious intent, or data left the device.** Investigations must weigh context, policies, permissions, and independent evidence.

### 25.3. Watermark mappings are sensitive assets

If watermarks use opaque session IDs for tracing, the mapping table **session ID → identity/case/device** reveals individuals and access behavior. Restrict IAM, purpose, retention, and queries on that table; never put raw emails/employee IDs on screen merely for investigative convenience.

### 25.4. Employee monitoring requires authority and limits

Screen/recording monitoring impacts privacy. Define **purpose, work scope, notice methods, stored data, owners, and inspection/investigation rights** per applicable regulations. Never turn DLP into continuous collection of personal device contents.

## 26. Retention, deletion, and capture-created copies

When screenshots, recordings, or transcripts are created, **new copies** may exist outside the original data map. Policies must govern **within realistic control boundaries and obligations**.

| Copy | Asset Requiring Governance |
| --- | --- |
| User-saved screenshots | Devices, photo folders, personal or corporate backups/syncs |
| Meeting recordings | Video, audio, transcripts, AI meeting notes, thumbnails |
| Watermark/audit evidence | Event metadata and session mappings |
| Incident tickets | Attachments/evidence requiring separate permissions and retention |
| QA-created sensitive-view screenshots | Synthetic test fixtures, test environments, cleanup |
| Browser/mobile caches | Stale raw fields, local storage, service workers/SQLite |
| VDI session recordings | Remote solution stores if enabled |
| Permitted exports | PDFs/CSVs and post-delivery recipients |
| Source and derivative backups | Versions, access policies, and restore ledgers |

### 26.1. Do not conflate access expiration with image deletion

Disabling an account or revoking a task **does not delete saved screenshots**. Copies on managed systems/devices can be handled per tooling and obligations, and partners/recipients asked to delete per procedure, while explicitly logging **which copies are verified and which remain unverified**.

### 26.2. Retention by record class and purpose

An incident screenshot, a valid receipt image, and a training video may have **different retention periods**, never derived blindly from `PUBLIC/RESTRICTED`. If under legal hold, scope precisely to authorized records; never keep all recordings/telemetry indefinitely.

### 26.3. Restores must apply current policies

When restoring backups, previously deleted or reclassified `RESTRICTED` data must not become public under old ACLs. Before serving, apply **current classification, access permissions, correction/deletion ledgers, and retention/hold states**, including in-scope recordings and derivatives.

## 27. Governance: who decides and operates?

| Role | Responsibility |
| --- | --- |
| **Data owner** | Defines labels/categories, use-case scope, view and export rights |
| **Data steward** | Maintains inventory/lineage and governs screen-derived copies |
| **Product/business owner** | Legitimate tasks, UX, accessibility, and document retention needs |
| **IAM/Authorization owner** | Identity, case/tenant relationships, least privilege, and revocation |
| **Security/DLP architect** | Threat models, capture control requirements, testing |
| **Mobile/desktop engineer** | Implements OS-supported flags/affinity and lifecycles |
| **Web/frontend engineer** | Masking/reveal, watermarks, browser caching, and safe views |
| **Backend/API engineer** | Server-side field projection and policy enforcement |
| **UEM/endpoint owner** | Managed devices, posture, restrictions, and attestation |
| **VDI/remote access owner** | Session controls, clipboard, download, and recording policies |
| **Privacy/Legal/Compliance** | Monitoring, purpose, evidence handling, retention, and user rights |
| **SRE/Operations** | Monitoring, drift, capture-control failures, and availability |
| **Incident response** | Leak investigation, evidence, containment, and post-hoc review |
| **User support/accessibility** | Supports legitimate users without workarounds |

### 27.1. Approval workflows by action type

Never rely on one `"admin"` role allowed to disable all protections. **View original, screen share, export, break-glass, capture restriction override, and declassification** require distinct privilege levels and evidence. Record creators must not self-approve downgrades or raw exports.

### 27.2. Review triggers

- Adding **labels/categories, PII fields, or sensitive record classes**.
- Adding **OSes/platforms, browsers, managed-device profiles, VDI clients**.
- Changing **APIs/schemas, exports, downloads, screen sharing, AI tools/meeting services**.
- Changing **watermark designs, capture event/OS API versions, or remote displays**.
- Asset label changes, assignment/role revocations, or tenant architecture shifts.
- Observing **screen capture leaks, false capture alarms, or client bypasses**.
- Changing **retention, backups, incident evidence, privacy, and accessibility requirements**.

## 28. Incident response when sensitive screenshots are circulated

A screenshot of a `RESTRICTED` record sent to an unauthorized chat group may constitute an incident; investigate within real scope without creating extra copies.

1. **Receive signal** from users, DLP alerts, watermarks, or partner reports.
2. **Verify actual content**: which data/label/category and timestamp—never guess from filename.
3. **Identify recipients and scope** of sharing—which groups or systems received it.
4. **Containment:** stop new shares/links/access, request halting onward distribution within authority.
5. **Preserve controlled evidence:** use narrow-access vaults/incident cases; never repost images in general chats.
6. **Correlate watermarks + access logs + session evidence**; never use watermarks alone for attribution.
7. **Distinguish viewed data from transmitted data**; screenshot events do not prove delivery.
8. **Assess root cause:** over-broad APIs, unnecessary raw views, out-of-scope devices, caches, recorders, user workflows.
9. **Check derived data:** OCR of screenshots, videos, AI captions, copies saved in clouds or chats.
10. **Security/Privacy/Legal assess notification obligations and stakeholder support** per scenario.
11. **Remediate and retest:** view policies, OS controls, user guidance, device scope, monitoring.
12. **Document limits:** never claim "completely deleted" when copies exist externally unverifiable.

### 28.1. If the screenshot contains credentials

Beyond handling the image, evaluate **revocation/rotation of active credentials**, token scopes, and related logs. Masking UI screens does not protect a secret exposed in a saved copy.

### 28.2. Do not investigate by circulating more raw PII

Involve authorized responders, access logs, and dedicated artifact handling. Posting leaked screenshots into public incident chats "for everyone to see" creates a new leak cycle. Prefer content-reduced metadata/thumbnails and governed evidence vaults.

## 29. Negative tests: verifying every technical claim

| Test | Expected |
| --- | --- |
| Standard browser attempts OS screenshot | Never claim blocked if relying solely on JS/CSS |
| Web page blocks PrintScreen yet other OS capture runs | Test demonstrates limits; do not mark absolute `PASS` |
| User opens DevTools to read CSS-hidden raw field | Fails to trigger fixing API projection |
| Correct role yet cross-tenant case | Server `DENY` before sending raw |
| Client declares `PUBLIC` yet catalog says `RESTRICTED` | Effective verified label enforced |
| Record reassigned while view is open | Stop serving new raw data, re-mask/revalidate |
| `RESTRICTED` view on unmanaged browser | Never send originals if policy requires protected environments |
| Android sensitive Activity omits flag | Capture test catches implementation gap |
| Android flag on yet dialog/popup in separate window | Inspect unprotected surfaces |
| Android app switches tasks/recent apps | Test previews and captures on in-scope devices |
| Android casting/external display | Test real behavior, report unsupported paths |
| iOS screenshot notification fires post-capture | Never log `"prevented"`; handle event accurately |
| iOS recording/mirroring signal | Mask/pause if supported; test timing |
| Windows display-affinity API returns error | Do not report capture protection active |
| Windows secondary window/process | Never assume main window protects all UI |
| macOS/Linux lacking reliable mechanism | Deny raw if mandatory control unmet |
| Stale managed-device attestation | Revalidate; distrust stale compliance status |
| Client header asserts `capture-blocked=true` | Distrusted for unlocking raw data |
| VDI clipboard/download restricted yet external camera | Document limit; never claim universal block |
| Meeting recording shows `RESTRICTED` screen | Video/transcript receive classification and retention |
| Screenshot file from authorized user uploaded to AI | Recipient/purpose/DLP blocks if unapproved |
| Reveal button lacks server check | Fails object/action authorization |
| Reveal across different tab/session/user | Raw responses never shared in cache |
| Download-original still open while screenshot protected | Separate export permission test catches gap |
| Watermark placed in corner and cropped off | Test identifies design weakness |
| Watermark exposes staff email/phone | Privacy review FAILS |
| Screen reader cannot read permitted portions | Accessibility positive test FAILS |
| Legitimate receipts completely blocked | Positive workflow test FAILS |
| External camera photograph | Record residual risk; not absolute failure of OS controls |
| Screenshot event logs whole image to APM | Data minimization test FAILS |
| Session revoked yet image already saved off-device | Never claim copies deleted |
| Snapshot restore exposes old view | Reapply current ACL/label/deletion before serving |
| AI tool fetches out-of-scope record via API | Tool gateway `DENY` before model context |
| User screen-shares while view is revealed | Safe mode/mitigation per observable capability |
| Local browser cache keeps raw post-logout | Test cache/storage and data expiry |
| False screenshot alert auto-creates incident | Requires triage and supporting evidence |

### 29.1. Test matrix by platform and capability

Each test must record:
- OS, version, device/OEM, or browser/VDI client.
- Window/activity/view and current label/category.
- Capture path attempted: shortcut, OS API, recording, sharing, recent apps.
- User role, tenant/case, purpose, and policy version.
- Result: **blocked-on-tested-path, detected-after-event, masked, still-visible, unsupported, unknown**.
- Evidence metadata and tester, avoiding storing raw screenshots with production PII.
- Regression window upon OS upgrades or UI/client changes.

### 29.2. Positive tests are mandatory

A system showing records to nobody "blocks screenshots" yet breaks business operations. Test that **authorized staff see exact needed fields, users needing receipts obtain valid copies, users with disabilities use assistive tech, and support resolves tickets within acceptable times**. Security controls must be workable and measurable.

## 30. Metrics: measuring control without feigning absolute safety

| KPI | How to Measure | Pitfalls to Avoid |
| --- | --- | --- |
| **Sensitive-view inventory coverage** | Inventoried views/routes/windows / total discovered sources | Missing shadow endpoints/previews |
| **Server-side minimization coverage** | Sensitive fields protected via policy projection | Counting CSS-only UI masks |
| **Conditional reveal coverage** | Reveals enforcing authz, purpose, scope, and TTL | Client-side blur is not a reveal control |
| **Platform protection capability** | Views with verified in-scope OS-supported controls | Counting browser JS as OS capture block |
| **Capture-path test pass** | Tested capture paths restricted/masked / total required matrix paths | Extrapolating universally from a few devices |
| **Unsupported-platform footprint** | Sensitive sessions on clients lacking mandatory capability | Sampling denominator solely from passing devices |
| **Watermark presence & quality** | In-scope views carrying proper watermarks | Presence does not equal leak prevention |
| **Unmanaged sensitive exposure** | `RESTRICTED` sessions/assets displayed out of scope | Requires real audit/authorization |
| **Excessive-field exposure** | Raw fields rendered out of purpose | Can create higher risk than any flag |
| **Revocation propagation latency** | From permission/label change to halting raw delivery | Never promise recalling old photos |
| **Sensitive export exceptions** | Reviewed original/print/download exceptions | Avoid permanent temporary grants |
| **Capture signal incidence** | Observed events within OS-supported scope | Does not equal leak count |
| **Incident evidence quality** | Cases with scope/recipient/time and valid evidence | Never record continuous screens to boost scores |
| **User task completion** | Valid tasks completed alongside controls | Deny-all yields "zero leaks" |
| **Accessibility impact** | Issues from screen readers/assistive workflows | Security breaking accessibility |
| **Derived-copy disposition** | Video/screenshot/incident artifacts with owners/retention | Never claim control over out-of-scope devices |

### 30.1. Example of bounded coverage

Suppose **40 sensitive views** are governed by control policy: 30 views have server-side minimization, 8 are masked only with CSS, and 2 are uninspected. **Server-side minimization coverage = 30/40 = 75%**—never count the 8 CSS views as compliant. Among those 30 views, only 12 run on native clients with tested capture restrictions; **report OS-capture coverage separately by platform**, rather than combining into "75% screenshot prevention."

### 30.2. Do not measure DLP by low screenshot counts

Decreasing screenshot events may reflect fewer users, silent OSes, external devices, or policies hiding raw content. Zero logged capture events **does not prove nobody took photos**. Measure **content and data-path controls** alongside verified outcomes.

## 31. Case study: Support viewing customer documents in a browser

**Context.** A commerce platform runs a Support portal. Support users can view any ticket in the same tenant with the `SUPPORT` role. `GET /customers` returns the entire `CustomerEntity` including address, phone number, purchase history, and ID document photos. The frontend masks numbers via CSS only. Management demands "ban screenshots," so Frontend blocks `PrintScreen`, right-click, and adds a watermark displaying the employee's email. Staff use personal browsers or smartphone cameras. Support's screen-sharing tool records videos to SaaS with AI-generated transcripts. After a leak, investigators screenshot the incident and attach it to a public ticket; logs record raw `CustomerEntity` for traceability.

### 31.1. Broken boundaries

| Boundary | Problem | Remediation Design |
| --- | --- | --- |
| Role → record | `SUPPORT` views all tenant tickets | Record/case assignment, need-to-know |
| API → frontend | Raw `CustomerEntity` despite UI masking | Server projection/field allowlists |
| Web screenshot | Blocking `PrintScreen` does not stop OS capture | Never claim web screenshot prevention; reduce raw display |
| Watermark | Employee email embedded in images | Use opaque session reference, restrict mapping |
| BYOD/unmanaged | Cannot verify mandatory capture restriction | Deny original `RESTRICTED`, offer managed workflow |
| ID documents | Full-size raw image shown unconditionally | Scoped safe summary/preview and step-up when needed |
| Screen share | SaaS video retains raw sensitive content | Presentation mode, recipient/recording controls |
| AI transcript | Derived asset contains personal data | Classify, minimize, retention, and deletion |
| Incident evidence | Screenshots posted in shared tickets | Protected evidence store, access scoping |
| Logs | Raw `CustomerEntity` in APM | Metadata-only logs, incident handling |

### 31.2. Target architecture

~~~mermaid
flowchart TD
    USER[Support agent with task] --> GATE[Identity + current case assignment]
    GATE --> POLICY[Classification, purpose, action, device]
    POLICY -->|DENY| NO[Do not send raw asset]
    POLICY -->|MINIMIZED| SAFE[Safe order status/case summary]
    POLICY -->|Approved sensitive review| NATIVE[Managed secure viewer]
    SAFE --> WEB[Web portal required fields only]
    NATIVE --> CAP[OS capture restriction if supported]
    NATIVE --> WM[Opaque session watermark]
    NATIVE --> TEMP[Time-bound reveal / step-up]
    WEB --> AUDIT[Metadata audit]
    NATIVE --> AUDIT
    POLICY --> EXPORT[Separate authorized export path]
    EXPORT --> AUDIT
    AUDIT --> LIFE[Retention/incident evidence controls]
~~~

### 31.3. Risk-based implementation plan

1. **Close out-of-scope API exposure:** add record-level/tenant/purpose checks; stop returning full entities.
2. **Reduce fields:** status and support-essential details; task-scoped contact reveal.
3. **Separate original evidence:** inside review workflows with authorization/step-up and managed viewers when mandatory.
4. **Define capture claims:** browsers cannot generally stop OS screenshots; native controls apply only within tested scope.
5. **Safe watermarks:** session references, omitting raw emails or customer names.
6. **Support legitimate needs:** authorized receipts/exports, UX, and accessibility.
7. **Control screen sharing:** demo with synthetic data, limit recording/review recipients.
8. **Assess derived data:** videos, transcripts, AI summaries, previews, and backups.
9. **Fix logs/evidence:** stop logging raw `CustomerEntity`; handle legacy copies.
10. **Test and measure:** cross-tenant, web raw bypass, device capabilities, capture paths, watermarks, role revocation.
11. **Incident process:** metadata and secure evidence, trace distribution, avoid creating new copies.
12. **Reassess when OS/clients change** and when new data categories appear.

### 31.4. Valid conclusion statements

Post-change, the team can report: "Selected screens minimize data server-side; `RESTRICTED` documents open only via authorized workflows on supported devices with tested screen-capture restrictions; camera capture risk and previously distributed images remain."

**Never report:** "The application prevents all screenshots; all leakage is eliminated."

## 32. Practical exercise and solution guide

### 32.1. Prompt

A company shares one web portal across HR and Support. Assets include:
- **A:** employee phone directory, `CONFIDENTIAL/personal_contact`.
- **B:** payslips, `CONFIDENTIAL/financial_record`.
- **C:** uploaded ID profiles, `RESTRICTED/identity_document`.
- **D:** internal onboarding guide, `INTERNAL/operations`.
- **E:** API token for a service, `RESTRICTED/authentication_secret`.

Security wants to "ban screenshots on all screens." Employees use **Chrome on Windows, Android native apps, personal iPhones, some VDI clients, and assistive accessibility devices**. Currently the app returns raw API JSON to anyone with the `HR` role, blurs a few fields with CSS, and watermarks with emails. Meeting screen recordings go to SaaS and AI summarization. HR managers must deliver payslips to employees via valid workflows; Support must verify IDs inside assigned tickets.

**Tasks:**
1. Build an asset–label/category–actor/action–purpose–device–recipient matrix.
2. Identify situations where **avoiding raw display** beats trying to block screenshots.
3. State exact capabilities and limits of **browsers, Android `FLAG_SECURE`, iOS, and Windows display affinity**.
4. Design **masked-by-default + time-bound reveal + server authorization** for A/B/C.
5. Handle E so raw secrets never appear in screenshots.
6. Choose PII-free watermarks and analyze why watermarks do not prove the capturer.
7. Design paths for users to obtain **legitimate payslips/receipts**.
8. Draw a state machine for sensitive views upon session/assignment changes or capture signals.
9. Propose at least 12 negative tests plus positive accessibility tests.
10. Propose logging/incident/retention controls for screen recordings, meeting transcripts, and evidentiary images.
11. Define metrics separating **sensitive view protection** from "zero screenshots."
12. Explain the dangers of a browser CSS-only solution.

### 32.2. Solution guide

**1–2:** HR views only task-relevant records; Support views only assigned cases; employees receive only their own payslips via valid channels; A can mask numbers and use contact proxies; B can offer authorized downloads/exports instead of default raw dashboards; C uses controlled review only; D is lower risk yet still scoped; E should never display raw tokens in normal UIs—use secret managers.

**3:** Browser JavaScript lacks a general OS screenshot block API; Android restricts certain capture paths via `FLAG_SECURE`; iOS offers version-dependent detection/capture-state signals without a universal screenshot off-switch; Windows display affinity is conditional and not DRM. None **block external cameras**.

**4:** Server returns data-reduced fields; on reveal, verify actor, record, purpose, label/version, device requirements, and TTL; client masks on timeout/capture state where supported. Once raw data is sent, "deleting all copies" cannot be guaranteed.

**5:** Use a workload secret manager, never log/render raw tokens; if exceptional rotation/reveal is required, enforce identity/approval/TTL/copy restrictions. Screenshot controls do not replace credential management.

**6:** Use reviewed opaque session refs or case refs—never real emails, phone numbers, or personal IDs in watermarks. Watermarks can be cropped and accounts/devices shared.

**7:** Export exact employee payslips with authentication, authorization, file protection, and proper retention. Never force users into taking screenshots by blocking lawful exports.

**8:** `MASKED` → `AUTHORIZING` → `PROTECTED_VIEW` → `MASKED/REVOKED`; capture events can transition to subsequent masking, not prove prior captures were blocked.

**9:** Test object-level/tenant isolation, raw JSON, browsers, Android OEMs/windows/dialogs, iOS timing, Windows OS/affinity outcomes, VDI camera residual risk, capture/recording, caches/backups, watermarks, and accessible workflows.

**10–11:** Videos/transcripts/AI notes are derived data needing categories, ACLs, purposes, and retention; incident evidence uses restricted vaults; metrics measure server-side minimization, tested capture-path coverage, unsupported device footprint, user task completion, and residual risk.

**12:** CSS hides only presentation; if raw data exists in the DOM/API, users extract it via other routes. **Backend projection and authorization** must come first.

## 33. Common misconceptions

| Misconception | Why Wrong | Fix |
| --- | --- | --- |
| "Disabling PrintScreen prevents screenshots." | OS/other tools/cameras still capture | Describe technical scope, reduce raw display |
| "Web JavaScript has an API blocking all screenshots." | No universal standard API exists | Server minimization, managed/native flows when needed |
| "`FLAG_SECURE` stops external cameras too." | Cameras capture physical photons | Never make absolute claims |
| "iOS screenshot event means image blocked." | Notification can arrive post-event | Separate detection/prevention, limit display |
| "Windows affinity is absolute DRM." | Applies conditionally by window/OS/capture | Runtime testing and caveats |
| "UI screenshot blocking is enough." | APIs, downloads, exports, caches still leak | End-to-end authorization |
| "CSS blur keeps data off the client." | DOM/network may hold raw data | Server-side projection |
| "All `RESTRICTED` data must always be hidden." | Valid operations/rights require originals | Approved controlled review/export |
| "Watermarks prove who took the screenshot." | Croppable/editable, shared accounts | Corroborating evidence and investigation |
| "Email watermarks are harmless." | Emails become new leaked data | Safe opaque refs |
| "Screen sharing detects every frame." | Platforms/apps miss certain captures | Capability-specific claims |
| "VDI cannot be photographed." | Endpoints display pixels to cameras | Data minimization and residual risk |
| "MDM management means capture is banned everywhere." | Depends on mode, OS, version, enrollment | Capability/integration testing |
| "One screenshot event equals a leak." | May be legitimate action, lacks delivery proof | Context-based triage |
| "Zero screenshot events = safe." | May reflect lack of observability | Coverage and access/exposure metrics |
| "Hiding after timeout deletes old photos." | Copies remain | Limited lifecycle/recipient actions |
| "Encrypted storage protects displayed images." | Rendered as plaintext to read | View policies and access control |
| "Banning screenshots replaces copy rights." | Impedes lawful obligations/rights | Separate authorized export path |
| "Record all user video for better forensics." | Creates vast PII/surveillance store | Metadata-first evidence |
| "Calling OS API means control PASSED." | May fail/be unsupported across windows/OSes | Runtime verification |
| "Screenshot DLP solves retention." | Recordings/screenshots have own lifecycles | Record class/purpose lifecycles |
| "All accessibility tools are dangerous." | Legitimate access needs exist | Accessible design and risk-based policies |

## 34. Checklist for implementing screenshot prevention

- [ ] Threat model covers OS screenshots, recording, screen sharing, remote display, and external cameras.
- [ ] Technical claims scoped by **platform/capture path**, avoiding absolute language.
- [ ] Data inventory covers sensitive views, fields, files, previews, exports, and recordings.
- [ ] Labels/categories come from **verified effective classification**, distrusting client claims.
- [ ] Authorization checks subject/action/resource/tenant/purpose and record relationship before raw rendering.
- [ ] APIs return only necessary fields; never rely solely on CSS masking.
- [ ] `CONFIDENTIAL`/`RESTRICTED` views have policy-matched masked/minimized defaults.
- [ ] Reveals enforce server authorization, scope, TTL, and audit metadata.
- [ ] Raw secrets managed in secret managers; unrendered unless needed.
- [ ] Download/print/copy/export/screen_share enforce separate permissions and conditions.
- [ ] Web never claims general capability to block OS screenshots.
- [ ] Browser UI applies cache controls, hide states, and watermarks where needed, documenting limits.
- [ ] Android `FLAG_SECURE` applied to exact sensitive windows and tested per device/OS.
- [ ] iOS detection and prevention distinguished; timing/lifecycle tested.
- [ ] Windows display affinity checked for return values/runtime behavior on supported versions.
- [ ] macOS/Linux/remote desktops assessed per actual compositor/platform.
- [ ] Managed-device attestations come from trusted sources with freshness checks.
- [ ] Unsupported clients denied raw assets when mandatory controls fail.
- [ ] VDI/RBI never claimed to block external cameras.
- [ ] Watermarks use safe session refs, avoiding leaking emails/IDs.
- [ ] Watermarks tested for cropping, zoom, responsiveness, accessibility, and multi-monitor.
- [ ] Screen sharing/demos use safe presentation mode and synthetic data where appropriate.
- [ ] Recordings/transcripts/AI notes classified with separate retention/deletion.
- [ ] APIs, GraphQL, search, caches, CDNs, signed URLs, and AI tools cannot bypass policy.
- [ ] Session/case/label changes trigger revalidation and stop serving new raw data.
- [ ] Never promise deleting screenshots that left the device or organization.
- [ ] Audits omit raw screens/PII/secrets by default.
- [ ] Capture events triaged without auto-accusing users.
- [ ] Incident evidence stored in narrow-access vaults with appropriate retention.
- [ ] Backups/restores apply current labels/ACLs/deletion ledgers before serving.
- [ ] Valid UX/export paths exist for receipts and user rights.
- [ ] Accessibility tested across authorized workflows.
- [ ] Negative tests cover OS capture, cross-tenant, stale policy, raw API, watermarks, logs.
- [ ] Positive tests confirm authorized users complete tasks.
- [ ] Metrics separate minimization coverage, capture capabilities, and actual incidents.
- [ ] Residual risks documented: physical cameras, unmanaged devices, already-delivered copies.
- [ ] Owners and review triggers assigned for OS, client, data category, or policy changes.

## 35. Summary: what actually reduces screenshot leakage?

Once sensitive content is displayed, viewers or nearby devices can copy it in multiple ways. Therefore, the sustainable strategy is **minimizing displayed content from the start, showing exact fields only to authorized users, bounding access windows and channels, and adding OS-supported capture restrictions, watermarks, managed environments, and risk-based auditing**. Good designs preserve valid paths for users needing copies, disclose technical limits honestly, and measure effectiveness with real evidence.

**Key takeaway:** **"Preventing screenshots" is not a universal on/off switch.** On select native platforms, applications can restrict specific capture paths; in standard browsers, OS screenshots cannot be reliably banned; external cameras can still capture displayed pixels. The foundation consists of **trusted classification, least privilege, purpose limitation, server-side data minimization, authorized masking/reveals, device management, careful watermarks, and copy/retention governance**. Claim success only for **exact tested capture paths, platform versions, and verified conditions**—never promise complete elimination of data leakage.
