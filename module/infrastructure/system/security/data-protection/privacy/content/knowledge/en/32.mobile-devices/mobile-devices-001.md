# Device Permissions

> **Chapter:** Mobile Applications and Devices  
> **Scope:** Privacy protection across the entire personal data lifecycle: purpose specification, data minimization, transparent notice, Privacy by Design, sharing limitation, retention, deletion, exercising data subject rights, and privacy impact assessment.

## 1. Why Are Device Permissions a Privacy Issue?

Mobile applications often need to use resources managed by the operating system: location, camera, microphone, photo library, contacts, calendar, Bluetooth connections, or nearby devices. These resources may contain private information about the user as well as **third parties**: photos of friends, phone numbers in contacts, voices of people nearby, or places the user has visited.

For example, a delivery app needs location to suggest a delivery address. If the app requests continuous background precise location as soon as it opens, users may mistakenly think tracking everywhere is mandatory to place an order. Meanwhile, a manual address entry feature can fulfill the same purpose without reading GPS.

**Device permission** is a protection layer at the boundary between the application and device resources. Users can allow, deny, or modify the access scope according to the mechanisms provided by the operating system. However, **being granted a permission by the OS does not mean the application is allowed to use the data for any purpose**. Processing, sharing, retaining, and using data must still comply with privacy notices, user choices, and applicable legal obligations.

### Learning Objectives

After this lesson, learners will be able to:

1. Explain the difference between OS permissions, business authorization, and personal data processing bases.
2. Identify privacy risks of common device resources.
3. Apply the **least privilege** principle, contextual requests, and access time limits.
4. Design flows for requesting permissions, denial, partial limits, modification, and revocation.
5. Propose technical measures to prevent applications or SDKs from collecting data beyond stated purposes.
6. Test compliance with Privacy by Design, data deletion, and data subject rights.

## 2. Distinguishing Three Commonly Confused Decision Layers

| Layer | What Does It Decide? | Example | Key Takeaway |
| --- | --- | --- | --- |
| **OS Permission** | Is the app allowed to access the device resource at the operating system level? | Allowing the app to use the camera or location while in use. | Scope and state depend on OS version, platform, and user choice. |
| **In-App Authorization** | Which user/account can act on business data or features? | Support staff can only view order status, not uploaded ID document photos. | Even with camera permission, the app must still check data read/write authorization on the server. |
| **Basis, Purpose, and Data Processing Choices** | For what purposes is the organization permitted to collect, use, share, and retain data? | Location is only for suggesting delivery points; not used for advertising journey analytics outside permitted scope. | An "Allow location" dialog does not replace privacy notices and related legal requirements. |

For example: a user taps "Allow access to photos" to attach a receipt to a support request. This action does not automatically allow the app to scan all existing photos, run facial analysis, keep photos indefinitely, or send photos to an ad network. **Technical scope and processing purpose scope must be controlled simultaneously.**

### 2.1. "Not Requesting Permission" Does Not Mean "Not Processing Personal Data"

An application can receive data via APIs, OS file pickers, clipboard content actively pasted by the user, push notifications, or embedded SDKs. Some flows do not require broad permission dialogs yet can still collect personal data. Conversely, an OS permission may be granted while the app has not actually used the resource.

Therefore, privacy assessments must be based on **data actually accessed and actual processing flows**, not solely the permission list in the app configuration.

## 3. Device Resources That Require Careful Management

| Resource | Potential Data / Risks | Data Minimization and Control Design |
| --- | --- | --- |
| **Location** | Coordinates, movement history, home/workplace, routines, sensitive locations | Prioritize manual address entry, approximate location, when using the feature; request background/precise only if truly needed. |
| **Camera** | Document photos, faces, private spaces, people nearby | Open when the user initiates capture; preview and allow deletion, do not auto-upload beyond purpose. |
| **Microphone** | Voice, conversations, background audio | Record only when requested by user, clearly indicate status, stop and release mic when finished. |
| **Photos / Video** | Private images, location/time metadata, content of others | Use photo/file picker for individually selected items instead of full library access. |
| **Contacts** | Names, numbers, emails, and social relationships of user and third parties | Allow entering/using a single selected contact; avoid syncing the entire address book unless essential. |
| **Calendar** | Times, locations, attendees, event descriptions | Prefer adding a specific event upon user action rather than reading the entire calendar. |
| **Bluetooth / Nearby Devices** | Device lists, proximity signals, interactions that may infer location or behavior | Scan only during connection window; filter devices needed for the feature and stop scanning afterward. |
| **Sensors and Motion Data** | Steps, movement direction, physical activity, behavioral patterns | Collect only minimal metrics at appropriate frequency; do not extrapolate into unnecessary personal profiles. |
| **Files / Storage** | Documents, audio recordings, business data, photos, and private content | Use file pickers, limited URI/scoped access; avoid requesting full storage read permission without justification. |
| **Notifications** | Notification content on lock screen, interactions, and push tokens | Let users choose notification categories, minimize sensitive content, and manage tokens securely. |
| **Health / Biometric Data** | Health, activity, highly sensitive information; biometric authentication results | Use dedicated platform APIs and permissions, process within specific scope and obligations; do not collect raw data when only auth results are needed. |

**Warning on inference capability:** Data other than names or phone numbers can still reveal identity and personal life. For instance, a time-series of coordinates can reveal a home address, medical clinic, or work schedule; a list of nearby Bluetooth devices can reflect places a user frequently visits.

### 3.1. Data About Other People Is Also Within Scope of Protection

When someone grants access to contacts, people listed in those contacts usually have not directly interacted with the app. When a user records a meeting or uploads a group photo, the data may also involve multiple people. Collection decisions must consider the privacy of **other data subjects**, rather than assuming the phone holder has the right to consent on behalf of everyone.

## 4. Privacy by Design Principles When Requesting Permissions

### 4.1. Request Only When the Feature Truly Needs It: Least Privilege

The **least privilege** principle requires the app to request only the permission type, scope, and duration needed for a feature actively requested by the user. If a less intrusive solution achieves the goal, prioritize that solution.

| Need | Overly Broad Permission Request | Minimized Permission Design |
| --- | --- | --- |
| User selects a profile photo | Request full photo library read access | Open OS photo picker to select a single photo. |
| Suggest delivery address | Request always-on precise background location | Allow address entry; if locating, prioritize while-in-use access and required accuracy. |
| Submit a saved QR code | Request camera immediately on app launch | Allow selecting a QR image or request camera only when user taps "Scan QR". |
| Create a calendar reminder | Read/write entire calendar | Use specific add-event action or event picker via appropriate API. |
| Connect a peripheral device | Continuous Bluetooth scanning even when app is idle | Scan when user taps "Connect", limit duration, and stop after selection. |
| Invite a friend | Upload entire address book to server | Allow sharing an invite link or selecting one contact via OS UI. |

**It is not possible to replace features with lower-permission alternatives in every case.** For example, active turn-by-turn navigation needs frequent location updates; safety-assist devices may have specific background needs. However, exceptions must be justified and assessed separately regarding purpose, accuracy level, duration, and risk.

### 4.2. Just-in-Time Permission Requests

An app should not launch for the first time and immediately prompt for camera, microphone, location, contacts, and notifications before the user knows which features they will use. A sound flow:

1. User actively selects a feature, e.g., **"Scan QR Code"**.
2. App explains briefly: "Allow camera access to scan the code. We do not automatically upload scanned images to the server."
3. App checks current permission state.
4. If not yet granted and the OS allows prompting, app displays the OS permission request.
5. If granted, app opens the camera for the action; if denied, display manual code entry or image selection.
6. When the task completes, app stops the camera session and releases resources.

This approach ties the permission request to an **understandable purpose**, helping users evaluate their choice based on real need instead of tapping allow just to dismiss a screen.

### 4.3. Provide Transparent Information Without Pressure

Pre-permission messaging should concisely answer:

- Which permission is needed?
- What is it used for and when?
- Does the data leave the device; if so, where is it sent and why?
- If denied, which features are unavailable and are there alternatives?
- Where can the user change their choice?

Avoid misleading prompts such as "Must allow location for security" if the feature is only used for advertising. Also avoid hiding the deny button, repeatedly looping prompts, or locking unrelated features to coerce user consent.

## 5. Lifecycle and States of Device Permissions

Permission states vary across Android, iOS, OS versions, resource types, and device policies. App design must support the following conceptual states:

| State | Meaning | Expected App Behavior |
| --- | --- | --- |
| **Not determined** | User has not decided on the relevant request | Request only when the feature is triggered; explain context. |
| **Fully granted** | Accessible within the scope allowed by the OS | Use only for the stated purpose and duration; still enforce internal limits. |
| **Partially granted (Limited)** | E.g., only selected photos, approximate location, or only while in use | Respect the scope; do not treat it as full permission. |
| **Temporarily granted** | One-time or session-based permission where supported by platform | Handle expiration; do not rely on previously cached state. |
| **Denied** | User did not grant permission | Explain impact and offer alternatives; avoid infinite re-prompting. |
| **System-restricted / blocked** | Permission cannot be granted due to device policy, parental controls, or settings | Inform honestly, provide reasonable guidance if needed, and keep non-dependent features working. |
| **Revoked after grant** | User changed settings or OS automatically adjusted it | Stop access, handle errors safely, refresh UI and feature state. |

### 5.1. Conceptual State Model

```mermaid
stateDiagram-v2
    [*] --> NotDetermined
    NotDetermined --> Requesting: User enables feature
    Requesting --> FullyGranted: OS grants full access
    Requesting --> Limited: OS grants limited access
    Requesting --> Denied: User denies
    Requesting --> Restricted: System policy restricts
    FullyGranted --> Revoked: User/OS revokes
    Limited --> Revoked: User/OS revokes
    Revoked --> Denied: Further access not permitted
    Denied --> Requesting: Re-request if still permitted and contextual
    Limited --> FullyGranted: User expands scope
```

This is a conceptual diagram; actual APIs may return different states, and not every state transition guarantees a system dialog. **Never assume that because permission was granted last time, it is still granted this time.**

### 5.2. Limited Permissions Can Also Meet Requirements

Users may choose to share only a few photos instead of the entire library; share only approximate location instead of precise coordinates; or allow location access only while using the app. The app should be designed to support flows compatible with this scope.

For example, a weather forecast app can show regional forecasts using approximate location. If the user has not granted location, they can still search and select a city. There is no reason to automatically request precise and continuous permission merely because it is technically possible.

### 5.3. When Users Revoke Permissions

When the app returns to the foreground or starts a new operation, it must re-check permission status. If permission has been revoked:

- Stop accessing the resource and do not call APIs as if permission were still present.
- Disable the related action while keeping other parts of the app functional.
- Do not automatically re-enable SDKs or processing pipelines requiring that permission.
- Show why the feature is limited and how to change it via OS settings when appropriate.
- Handle pending requests, caches, and collected data copies according to policy and data subject rights.

**Revoking a device permission generally prevents future access; it does not automatically delete data already uploaded to the server.** Therefore, separate retention management and data deletion request mechanisms must exist.

## 6. Android and iOS: Differences to Account For in Design

Platforms provide different permission sets, APIs, and UX mechanisms, and capabilities may change across versions. Rely on platform documentation and test on the actual OS versions supported by the app.

### 6.1. Android

- Certain sensitive permissions are requested **at runtime**; the app must declare corresponding permissions when required by APIs and check status before access.
- For location, the OS provides mechanisms for **approximate/precise**, **while-in-use/background**, and **one-time** permissions on supported versions. Background location request flows may be handled differently from while-in-use location.
- For photos and videos, the **system photo picker** is a good choice when the user only selects one or a few files, instead of requesting permission to read all media.
- Different Android versions may split permissions by media type, Bluetooth/nearby devices, or notifications. Do not build flows relying on a single permission across all versions.
- Permissions can be revoked via Settings or OS auto-management mechanisms. The app must handle permissions disappearing while not running.

### 6.2. iOS/iPadOS

- Many sensitive resources require the app to declare a **purpose string** in clear language and use the appropriate permission request API. Descriptions that do not match behavior confuse users and undermine transparency.
- For location, there are choices related to **when access is allowed** and **precision**; requesting background location requires justification and configuration aligned with feature needs.
- For photos, **Photos Picker/PHPicker** lets users choose specific items without many flows needing full library read access. Photo library access levels can be limited based on user selection.
- Camera, microphone, contacts, calendar, or health data permissions have distinct mechanisms. Displaying purpose info and handling restricted states must fit each API.
- Mechanisms such as requests regarding **tracking across apps and websites** are separate decisions from camera, mic, or location permissions; they do not replace defining processing purposes and legal bases.

### 6.3. Two General Principles

1. **Do not equate permission APIs with business logic.** The business layer should express "need to select one photo" or "need approximate location to suggest stores" rather than always calling "request full library access" or "request precise location".
2. **Do not infer state from the other OS.** Platform-specific adapters are needed to check, request, receive changes, and support fallbacks. A "limited" state on one OS may not map directly to a state on the other.

## 7. Designing Permission Flows Around User Actions

### 7.1. Example: Selecting a Receipt Photo

A refund app asks the user to attach a receipt photo. Appropriate steps:

1. User taps **"Attach Receipt"**.
2. App displays options **"Choose Existing Photo"** or **"Take New Photo"**.
3. If choosing existing, open the **system photo picker** and receive only the photo selected by the user.
4. If taking a new photo, request camera permission only when opening the camera.
5. Show a preview; let the user confirm or discard before uploading.
6. Handle image metadata according to purpose: if EXIF coordinates are not needed, strip them before sharing or long-term storage.
7. Retain the image according to case retention requirements; restrict viewing permissions and provide deletion workflows where applicable.

This flow does not need to browse the entire library, scan other photos, or upload albums to the backend. If the user denies camera access, **"Choose Existing Photo"** still works if supported by the platform.

### 7.2. Example: Suggesting a Delivery Address

| Case | Recommended Behavior |
| --- | --- |
| User enters address manually | No need to request location permission. |
| User selects "Use Current Location" | Explain and request location only at the scope needed to suggest an address. |
| User grants only approximate location | Display suggested area; allow editing the address. |
| User denies location | Keep manual address entry, postal code, or map pin selection available. |
| Active delivery where driver app needs positioning | Separately assess foreground/background permission for the specific task, transparently and time-bounded. |
| Task completed | Stop continuous location reading; apply published retention period to recorded coordinates. |

**Do not turn location permission into a basis for behavioral profiling.** Frequency, precision, reading times, and location sharing scope must match the feature.

## 8. Pseudocode Example: Purpose-Based Permission Management

Instead of tying processing logic directly to a global `permissionGranted` boolean, design a coordinator based on **feature, requested scope, and processing purpose**.

### 8.1. Checking and Requesting Only When Needed

```ts
// TypeScript pseudocode, independent of specific Android/iOS APIs.
type DeviceCapability = "camera" | "microphone" | "location" | "photos";
type AccessStatus =
  | "not_determined"
  | "granted"
  | "limited"
  | "denied"
  | "restricted";

interface AccessRequest {
  capability: DeviceCapability;
  purpose: string;             // Approved business purpose
  requestedScope: string;      // e.g., camera-once, approximate-foreground
}

interface PermissionPlatform {
  check(request: AccessRequest): Promise<AccessStatus>;
  request(request: AccessRequest): Promise<AccessStatus>;
}

declare const platformPermissions: PermissionPlatform;
declare function showContextExplanation(request: AccessRequest): Promise<void>;
declare function offerAlternative(request: AccessRequest): void;

async function withDeviceAccess(
  request: AccessRequest,
  execute: () => Promise<void>
): Promise<boolean> {
  let status = await platformPermissions.check(request);

  if (status === "not_determined") {
    await showContextExplanation(request);
    status = await platformPermissions.request(request);
  }

  if (status === "granted") {
    // All read operations must still adhere to the defined purpose and scope.
    await execute();
    return true;
  }

  if (status === "limited" && canFulfillWithLimitedAccess(request)) {
    await execute();
    return true;
  }

  offerAlternative(request);
  return false;
}

declare function canFulfillWithLimitedAccess(
  request: AccessRequest
): boolean;
```

Key point: processing logic must ensure `execute()` uses only the capability actually granted. OS APIs determine the exact status; one cannot simply assign `requestedScope` to fabricate a permission. For permissions that no longer display a re-prompt dialog, the app should only guide users to Settings when needed, without repeatedly calling APIs or triggering annoying loops.

### 8.2. Separating Access Permission From Data Sharing Permission

For example, taking a photo to submit a receipt may require the camera, but sharing it with a moderation team and deciding retention duration are separate processing decisions:

```text
request.cameraPermission()             # Ask OS at capture time
capturedImage = camera.capture()        # Process locally
preview(capturedImage)                  # User previews

if userConfirmsUpload():
    minimized = removeUnneededMetadata(capturedImage)
    uploadForPurpose(minimized, "verify_refund")
    applyRetentionPolicy("refund_document")
else:
    deleteTemporaryLocalImage(capturedImage)
```

This is pseudocode illustrating the flow, **not a complete security implementation**. Real implementations must handle temporary images, memory, data transmission, network errors, recipients, and deletion rights per application policy.

### 8.3. What Should Logs Record?

```json
{
  "event": "device_permission_flow",
  "capability": "camera",
  "feature": "receipt_capture",
  "result": "denied",
  "request_id": "req-demo-42",
  "timestamp": "2026-11-30T03:00:00Z"
}
```

The sample above is illustrative only. Avoid logging images, audio recordings, precise locations, or contact lists "for debugging". Even permission states tied to an account can reveal usage behavior, so log only when necessary, restrict access, and retain appropriately. Do not attach direct identifiers such as email or phone number to logs.

## 9. Data Controls After Permission Is Granted

OS permissions only decide whether the API allows access; inside the app, **data minimization and purpose limitation** are still required. Control layers should include:

| Layer | Recommended Control | Risk If Missing |
| --- | --- | --- |
| **Resource API Call Sites** | Initialize only after user action, read minimal scope, stop when finished | Excessive collection or background tracking. |
| **In-Memory Processing** | Avoid unnecessary copies, release camera/mic, limit caches | Content exposure from buffers/temporary images. |
| **Local Storage** | Time-limited retention, access control, use appropriate device data protection | Data read upon device loss or via backups. |
| **Network Communication** | Send only when justified by purpose and processing basis; transmit over secure channels | Photos, coordinates, or contacts sent to servers unnecessarily. |
| **Backend and Third-Party Services** | Control recipients, shared fields, retention, access rights | SDK vendors or partners receiving out-of-scope data. |
| **Logging and Analytics** | Record only necessary metadata; do not log device payloads | Sensitive data persisting in broad-access monitoring systems. |
| **Deletion and Subject Rights** | Processes to delete stored records, caches, copies, and recipient pipelines | Device permission revoked while old data persists indefinitely. |

### 9.1. Controlled Processing Architecture

```mermaid
flowchart LR
    A[User selects feature] --> B[Explain purpose and scope]
    B --> C[Check / request OS permission]
    C -->|Appropriately granted| D[Read minimal resource]
    C -->|Denied / limited| E[Alternative path]
    D --> F[Verify purpose and select needed data]
    F --> G[Process locally when possible]
    F --> H[Send necessary data via protected channel]
    H --> I[Retain by duration and access controls]
    I --> J[Fulfill rights, delete / restrict when applicable]
```

An app can perform OCR directly on the device without uploading the original image to the server. If the purpose only requires digitizing the total amount on a receipt, it can send only the extracted field after user verification instead of the entire image. This is an example of **architectural data minimization**.

### 9.2. For Third-Party SDKs

Analytics, advertising, crash reporting, or connected-device SDKs may use data without the development team directly calling APIs. Before integrating, verify:

- Does the SDK auto-initialize, scan resources, or send metadata on app launch?
- What data is collected, by whom, via which endpoints, and for what purpose?
- Can unnecessary features be turned off, background activity disabled, and purposes separated?
- Does the SDK inherit permissions simply because the app was granted a broad permission?
- Is there a record of choice status and enforcement mechanisms reaching backends/vendors?

**Do not assume the OS controls all SDKs on the app's behalf.** If an SDK uses device information or telemetry that does not require a system dialog, that collection must still undergo privacy assessment. If an SDK uses camera/location through the app's permissions, the app must verify its ability to limit purpose and actual transmission paths.

## 10. Background Access, Location, and Audio Recording: High-Risk Group

### 10.1. Foreground and Background

**Foreground access** is typically tied to an active user task. **Background access** can continue when the app is no longer visible, making it hard for users to notice collection behavior. Background design must answer:

1. Is there a task the user expects to continue running in the background?
2. What type of data is needed, at what frequency, and for how long?
3. How can the user see active status, pause, and stop?
4. Can it be replaced with a less intrusive mechanism such as session-based or event-based processing?
5. Where is background-generated data stored and shared?

For instance, a running-route tracker app may need location when the user taps "Start Run" and moves the app to the background. However, it should provide a "Finish" action, a visible active recording status, and a mechanism to stop collection once the run ends.

### 10.2. Precise and Approximate

Precise location can reveal specific addresses or exact routes. For showing regional weather or nearest stores, approximate location may suffice. If an exact pickup point is needed, the user can actively drop a pin on the map instead of granting continuous precise access.

An "approximate location only" choice should not lead the app to reconstruct precise coordinates using Wi-Fi, Bluetooth, IP addresses, or fingerprinting to bypass the user's chosen scope. Indirect positioning sources remain subject to purpose principles and appropriate controls.

### 10.3. Camera and Microphone

For camera/microphone tasks, the app should provide clear UI indicators when starting and stopping, release resources immediately upon completion, and protect temporary recordings. The OS may show sensor-usage indicators, but system indicators **do not replace** in-app purpose explanations and upload controls.

If audio recording can capture voices of bystanders or meetings, responsibilities toward affected individuals, applicable recording regulations, and how users are notified prior to recording must be considered.

## 11. Notifications, Tracking, and Commonly Confused Permissions

### 11.1. Notification Permission Is Not Permission to Use Data for Marketing

An app may request permission to show push notifications for order status updates. That does not automatically permit sending promotional notifications at any time. Content, frequency, and notification types must adhere to the explained purpose, user choices, and applicable regulations.

The lock screen can expose sensitive content, such as test result titles or private messages. For sensitive notifications, show a generic prompt such as "You have a new update in the app", then require authentication before viewing details.

### 11.2. Tracking Permission Is a Separate Issue

Tracking users across apps, websites, advertising identifiers, or fingerprinting techniques carries distinct risks. An app permitted to read location to find a store does not automatically gain the right to combine location history with ad networks.

Therefore, separate:

- **OS resource permission:** whether location, camera, or photos can be read.
- **Processing/tracking choice:** whether data may be used or shared for analytics, advertising, or personalization.
- **Platform policies:** additional restrictions and notices for tracking activities.

Choosing "Ask App Not to Track" does not mean all technical features of the app must stop; and choosing "Allow Camera" does not mean the user consented to ad tracking.

## 12. Protecting Privacy Across the Entire Device Data Lifecycle

Permission management is effective when connected to the stages data passes through.

| Stage | Questions to Answer | Practical Controls |
| --- | --- | --- |
| **Purpose Specification** | Which feature truly needs the device resource? | Remove unneeded permissions; clearly document purpose and usage. |
| **Notice and Choice** | Do users understand which permission is requested and are alternatives available? | Contextual explanation, runtime requests, no coercion. |
| **Collection** | Is the entire contact list/album/route needed? | Pickers, limited scope, minimal accuracy/frequency. |
| **Processing** | Can it be processed locally instead of sent to servers? | Minimize transmitted data, internal authorization, and protect memory/caches. |
| **Sharing** | Which SDKs, vendors, and staff receive data? | Limit fields, contracts and usage policies; ability to disable unneeded flows. |
| **Retention** | How long is device data kept? | Purpose-based retention, restrict backups and exports. |
| **Modification / Revocation** | What happens after the user turns off a permission? | Stop new collection, handle running processes, adjust UI and sharing choices. |
| **Data Subject Rights** | Can collected data be located, accessed, corrected, or deleted under applicable conditions? | Link data to appropriate requests, coordinate storage locations and recipients. |
| **End of Processing** | How are temporary copies, caches, logs, backups, and vendors handled? | Controlled deletion/anonymization and verification per applicable policy. |

### 12.1. Revoking Permission Differs From Withdrawing Consent and Requesting Deletion

Three related actions have different effects:

- **Revoking device permission:** the OS blocks the app from further reading the resource within the relevant scope.
- **Withdrawing consent / changing processing choices:** the organization must apply the change to activities relying on that choice per applicable requirements and obligations.
- **Deletion request:** handles data stored on the device, servers, copies, and recipients per applicable rights and conditions.

For example, a user disables location permission after a trip. The app must stop reading GPS, but coordinates already uploaded for delivery tracking may still require a separate retention or deletion workflow. Do not promise "Turning off GPS deletes all location data" when the system does not enforce that.

### 12.2. Protecting Local Data

Temporary photos and audio recordings can exist in caches, temp folders, exports, or backup mechanisms. Avoid plaintext storage when unnecessary, use appropriate OS data protection mechanisms, and delete temporary data upon task completion. Consider private info in thumbnails, log files, crash dumps, and synced copies.

## 13. Privacy Impact Assessment (PIA)

When a feature requires sensitive data, frequent tracking, background collection, or access to third-party info, the organization should conduct a privacy impact assessment before deployment according to applicable procedures and obligations.

### 13.1. Assessment Questionnaire

| Question | Required Evidence or Decision |
| --- | --- |
| Which purpose requires the resource? | Feature description, data need, and why a lower-permission alternative cannot be used. |
| Which permission type and scope are minimal? | Platform permission matrix, foreground/background, accuracy, frequency. |
| Has it been clearly disclosed? | Contextual explanation copy, OS permission strings, privacy policy. |
| Can users deny or revoke? | Fallback screens, behavior on denial, Settings flow, and test results. |
| Is third-party data involved? | Assessment of contacts, group photos, audio recordings, calendar, and related permissions. |
| Where is data processed? | Data flow diagram from device through backend, SDKs, storage, recipients. |
| Is there background reading or transmission? | Duration, visibility indicator, stop mechanism, and frequency limits. |
| How is data retained and deleted? | Retention, cache, backup, export, logs, and deletion workflows. |
| What if the device, SDK, or app permissions are abused? | Risk scenarios, impact severity, and additional controls. |
| Who reviews and approves? | Feature owner, engineering, information security, and privacy lead. |

**Residual risk assessment** must be specific. For example: allowing approximate location reduces granularity, yet multi-day location sequences can still reveal travel habits; encrypting uploads reduces eavesdropping risk, yet does not control how a receiving SDK exploits the data.

### 13.2. Illustrative Risk Level Matrix

| Scenario | Potential Privacy Impact | Handling Approach |
| --- | --- | --- |
| Select one photo via picker, upload only upon confirmation | Generally lower than full library read permission | Check metadata, viewing access, and retention of uploaded image. |
| Request full contacts to suggest one friend | High due to unnecessary third-party data collection | Switch to contact picker or sending an invite link. |
| Read approximate location for regional weather forecast | Can reduce sensitivity compared to precise GPS | While-in-use only, allow manual city selection, do not keep history. |
| Track precise GPS all day in background for ads | High risk due to behavior, location, and purpose | Re-evaluate necessity and processing basis; prioritize eliminating the activity. |
| Record calls/tasks without making start time clear | High risk for users and bystanders | Design notices, recording indicators, and appropriate legal controls. |

Actual assessments also depend on scale, number of affected individuals, duration, data sensitivity, recipients, and context.

## 14. Testing Device Permissions and Data Usage

Testing must verify both **OS permission behavior** and **data flow after permission is granted**. Ensuring the "Deny" button does not crash the app is necessary but insufficient.

### 14.1. Test Case Matrix

| Scenario | Test Action | Expected Result |
| --- | --- | --- |
| Fresh app install | Open app without using sensitive features | No bulk prompting for unrelated permissions; no unauthorized background device collection. |
| Start using camera | Select "Scan QR" for the first time | Contextual explanation shown; camera requested only when needed. |
| Deny camera | Deny at OS dialog | No crash/freeze; provides manual code entry or explains limitation. |
| Limit selected photos | Allow app to view only chosen photo | Does not request entire album if one photo suffices; does not access other photos. |
| Grant approximate location | Select approximate option on supported OS | Works within appropriate scope; does not force high precision unless essential. |
| Location while using app | Choose "When in use" / equivalent option | No unauthorized background tracking beyond permitted scope and purpose. |
| Revoke permission in Settings | Grant permission, background app, revoke, and return | App detects change, stops related APIs, updates UI, and does not process new data. |
| System-restricted permission | Device has restrictive policy | Honest notification and preserves features not dependent on permission. |
| Interrupt/switch task | Recording audio when user stops, switches screens, or receives interruption | Stops/releases mic per design, does not save or upload unnecessary temporary files. |
| Network unavailable | Camera allowed but upload fails | Does not log photo; handles temporary cache and retries per policy, avoiding unintended re-uploads. |
| Third-party SDK | Disable tracking choice, use feature with camera/location | SDK does not receive data beyond permitted purpose and choices. |
| Delete data | User requests deletion of uploaded photo/audio when eligible | System processes online data, copies, retention, and reports appropriate outcome. |

### 14.2. Verification Process

1. **Inventory declared permissions and actual API calls** for each supported Android/iOS version.
2. **Use real devices or emulators with test accounts**; test not-determined, denied, limited, fully granted, temporary, and revoked states.
3. **Observe network and storage behavior**: do requests contain coordinates, photos, metadata, contacts, or device IDs; are they sent to the right endpoints/partners?
4. **Check background and screen lifecycle**: app stop, screen transitions, restarts, offline mode, device switch, and OS updates.
5. **Inspect libraries/SDKs and logs**: do crash reports, analytics, or logs receive resource contents?
6. **Cross-check against purpose descriptions, privacy policy, and retention**; document unresolved risks.

For platform-specific features, prioritize testing on physical devices across supported OS versions. Simulating permissions on a single emulator may not reveal full hardware behavior or device policies.

## 15. Common Mistakes and Fixes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Requesting camera/mic/location on onboarding screen for all users | Users lack context, feel coerced; excess permissions | Request only when launching the feature needing the permission. |
| Assuming OS grant allows using data for ads | Exceeds user purpose and choices | Decouple permission logic from processing basis and tracking. |
| Requesting full photo read permission so user can send one photo | Accesses excessive private content | Use photo picker or scoped access where appropriate. |
| Denying a permission locks the entire app | Unnecessary coercion, reduced usability | Design fallbacks for features not dependent on the permission. |
| Checking permission only once during onboarding | Permission may be revoked or limited later | Re-check before access and when app state changes. |
| Requesting background location when only a one-time address is needed | Unnecessary route/time collection | Prefer while-in-use location or address input; stop reading after task. |
| Assuming disabling permission deletes server data | Old data persists | Build separate retention, access, and deletion workflows. |
| Logging full sensor data for debugging | Creates sensitive data copies in monitoring systems | Log event/status codes; do not store device payloads. |
| Sending contacts to an SDK to "suggest friends" without review | Impacts third parties, out-of-purpose sharing | Pick a single contact, send an invite link, or drop the feature. |
| Failing to test limited/restricted states | App breaks on specific OS/devices | Test full state matrix and supported OS versions. |

## 16. Checklist for Product, Engineering, and Privacy Teams

- [ ] Defined the genuine business purpose requiring each device permission.
- [ ] Inventoried declared permissions, accessed APIs, SDKs, and actually collected data.
- [ ] Evaluated lower-permission alternatives: pickers, manual entry, on-device processing, approximate location.
- [ ] Request permissions only when user triggers feature; provide clear explanation beforehand.
- [ ] OS permission descriptions, product UI, and privacy policy are consistent.
- [ ] No forced consent; fallbacks exist for features not requiring the denied resource.
- [ ] Handles limited, temporary, denied, restricted, and runtime-revoked permissions.
- [ ] No background, continuous, or higher-precision access beyond assessed need.
- [ ] Reads only minimal fields/data; avoids collecting third-party content unnecessarily.
- [ ] Device data is protected in memory, cache, local storage, transit, and backend.
- [ ] SDKs and third parties receive data only per approved purpose, choices, contracts, and limits.
- [ ] Precise coordinates, photo/audio contents, or contacts are not logged or sent to telemetry inappropriately.
- [ ] Policies exist for retention, temporary file cleanup, backups, and handling data subject requests.
- [ ] Tested permissions across platforms, states, OS versions, network conditions, and app lifecycle.
- [ ] Privacy impact assessment conducted for high-risk features or sensitive data.

## 17. Case Study Exercise

A healthcare app provides appointment scheduling, medication reminders, and prescription photo upload. Upon first launch, the app requests always-on precise location, camera, full photo access, contacts, and notifications. If the user denies any permission, they cannot enter the appointment page. An analytics SDK automatically sends coordinates and device IDs to a third-party server; uploaded prescription photos remain cached, and crash reports may include image file paths/metadata.

**Tasks:**

1. Identify at least five privacy risks or overly broad permission designs.
2. Redesign the permission flow for the "Upload Prescription Photo" feature.
3. Propose a medication reminder design that does not force users to allow all tracking.
4. Explain how to test the app when permissions are revoked and how to handle already-uploaded data.

**Suggested Solution:**

1. Prompting multiple permissions at onboarding without context; background precise location serves no clear appointment purpose; full photo library and contacts access are unnecessary for uploading one image; locking the calendar page when an unrelated permission is denied; analytics SDK sharing coordinates and IDs out of purpose; cache and crash reports risking exposure of health data.
2. Let users enter appointment scheduling without unrelated permissions. When selecting "Upload Prescription", open the photo picker to choose one image or request the camera only if the user wants to take a new photo; show preview, confirm upload, strip metadata, secure storage, and enforce retention duration.
3. Explain and request notification permission when the user enables medication reminders if required by the OS; lock screen notifications use minimal content. Never share medication schedules with ad SDKs or demand GPS by default.
4. Test denied, limited, restricted, revoked, and interrupted-network states; compare actual network requests against stated purpose. When the user revokes permission, stop reading the resource; for stored data, execute retention, access, or deletion workflows where applicable, covering cache, logs, backups, and third parties.

## 18. Key Takeaways

**Device permissions govern technical access capability; Privacy by Design governs whether that access and usage are necessary, transparent, and bounded.** Apps should request permissions just in time, with proper scope, prioritize less intrusive options, respect user denial or revocation, and never repurpose data merely because the OS granted access. After access, data must remain protected throughout processing, sharing, retention, and deletion while supporting data subject rights. Good design is proven by actual app and SDK behavior on the device, not merely by a permission dialog.
