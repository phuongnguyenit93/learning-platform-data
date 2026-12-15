# Location, Camera, Microphone, and Contacts: Protecting Privacy in Mobile Applications

> **Chapter:** Mobile Applications and Devices  
> **Module:** SECURITY_DATA_PROTECTION_PRIVACY — protecting privacy throughout the entire personal data lifecycle, from purpose specification, data minimization, transparent notice, and exercising data subject rights to Privacy by Design, sharing management, retention, deletion, and privacy impact assessment.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain why **location, camera images/video, microphone audio, and contacts** are data sources requiring special protection in mobile applications.
2. Distinguish **OS-granted permissions (OS permissions)** from processing purposes, privacy notices, valid user choices, and organizational obligations for collected data.
3. Design permission requests that are **just-in-time, properly scoped, and provide alternatives** when users deny or grant only partial access.
4. Choose lower-collection alternatives, such as approximate location, photo pickers, contact pickers, or on-device audio processing when appropriate.
5. Identify leakage paths via SDKs, metadata, logs, caches, backups, and data recipients; establish retention, deletion, and testing plans.
6. Apply **Privacy by Design** to real products and conduct privacy impact assessments for mobile features.

## 2. Why Do These Four Data Types Require Strict Management?

A mobile application can access sensors and datasets that reveal a great deal about a user's life. Data sometimes involves **other people**: individuals appearing in photos, speakers in an audio recording, or people saved in contacts. Asking permission solely from the phone holder does not resolve all privacy issues.

| Data Source | What Can It Reveal? | Risk Example |
|---|---|---|
| **Location** | Home, workplace, travel routines, sensitive places, meeting times | Tracking precise routes over long periods even when the feature only needs to find nearby stores |
| **Camera / Images** | Faces, documents, addresses, screen contents, bystanders in background; EXIF metadata | Receipt photo still containing coordinates or exposing documents in the background |
| **Microphone / Audio** | Voice, conversation content, background noise, participants, inferable signals | Continuing to record after the user thinks it stopped, or sending raw audio files to third parties |
| **Contacts** | Names, phone numbers, emails, social relationships, and third-party info | Uploading the entire contact list to a server just for the user to pick one invite recipient |

These four data types do not share identical sensitivity in all cases. **Purpose, granularity, duration, context, recipients, and linkability** determine risk level. An approximate location to display a weather forecast requires different handling from continuous precise coordinate trails. A landscape photo also differs from a passport photo.

### 2.1. OS Access Permission Is Not the Entirety of Privacy Governance

Separate three layers:

1. **Technical permission:** Which APIs, sensors, or data Android/iOS allows the app to use, in what scope, and when.
2. **Purpose and processing basis:** Why the organization collects, uses, shares, and stores data; whether consent or another legal basis is required under applicable regulations.
3. **Post-collection controls:** Who receives the data, how long it is kept, who can view it, and how permissions/choices can be withdrawn and data rights exercised.

For example, a user tapping **"Allow location access while using the app"** does not automatically authorize the company to share movement history for advertising purposes. Likewise, revoking camera permission in Settings does not automatically delete photos previously uploaded to servers. Each layer must be designed and tested separately.

## 3. Privacy by Design Principles for Sensor Data

Before writing code that calls sensitive APIs, answer:

- **Specific purpose:** Which feature will use the data? Can users understand and anticipate it?
- **Necessity:** Is there a less intrusive way to achieve the same goal?
- **Minimization:** Do we need one location or an entire journey; one selected photo or the full library; one contact or all contacts?
- **Timing:** Collected only upon user action or continuously in the background?
- **Processing location:** Can it be processed on-device, sending only results or reduced-detail versions?
- **Recipients:** Do analytics SDKs, AI vendors, maps, speech recognition, or other partners receive the data?
- **Retention and deletion:** How long must it be kept, who can delete it, and are there copies, caches, backups, and exports?
- **Rights and transparency:** Do explanatory text and ability to modify choices match actual behavior?

### 3.1. Choose the Lowest Collection Level First

| User Need | Over-Collection Approach | Approach to Consider First |
|---|---|---|
| View nearby stores | Track precise GPS at all times | User selects region or retrieves **one approximate location** when tapping "Find nearby" |
| Submit an invoice photo | Read entire photo library | Use **system photo picker**, receiving only the photo the user selects |
| Send a voice note | Microphone active continuously in background | Record when user presses start, with status indicator and stop button |
| Invite a friend | Sync entire contact list to server | Use **contact picker**, manual entry, or share via OS sharing sheet |
| Verify age eligibility | Store ID document photo and full date of birth | Consider verifying and keeping only the **eligibility result**, if the workflow permits |

These approaches are design suggestions. Product requirements, OS version support, and legal obligations must be reviewed before selecting an implementation.

## 4. Location Data: How Accurate, How Frequent?

Location sources extend beyond GPS: apps and location providers may rely on Wi-Fi, cellular networks, Bluetooth, IP addresses, or fused sources. Actual accuracy depends on device, environment, settings, and granted permissions.

### 4.1. Levels of Location Usage

| Access Level | Task Example | Privacy Questions |
|---|---|---|
| **No device location** | Enter district/city, select on map | Is location permission needed? Usually no. |
| **Approximate / regional location** | View city services, local content | Must raw coordinates be stored, or only a region code? |
| **One-time precise location** | Navigation or ride-hailing pickup point | Is long-term retention really needed after task completion? |
| **While-in-use location updates** | Display ongoing navigation progress | How are frequency, precision, and active duration controlled? |
| **Background location** | User-initiated trip tracking | Is there a clear reason, understandable notice, and stop mechanism? |

**Do not start with the broadest permission.** On modern Android/iOS versions, users may be offered approximate/precise location choices, one-time permissions, while-in-use, or persistent scopes; details vary by platform and version. The app must read the actual permission state and function properly when given only approximate location.

### 4.2. Preventing Unintended Tracking

- Request location **when the user invokes the relevant feature**; avoid asking on the welcome screen if not yet needed.
- Prefer one-time retrieval for one-time tasks. If updates are needed, set **interval, precision, and stop conditions** per requirement.
- Do not write detailed coordinates into logs, analytics events, URLs, or error messages.
- Do not send precise location to every SDK by default; pass a region code or generalized result if sufficient.
- When moving to background, stop updates if the feature does not require background operation; if background is used, comply with platform technical and disclosure requirements.
- When the user denies location, allow manual location entry or map pin selection if the feature permits.
- Do not infer permission to track location simply because the app **is running in the foreground**; check actual permission and specific purpose.

### 4.3. Single Coordinates vs. Location Sequences Differ

A sequence of `(longitude, latitude, timestamp)` points can reveal commute routes, home arrival times, workplaces, or sensitive stops. Even if account names are stripped, the combination of locations and timestamps can allow linkage back to an individual.

If the business only needs a **delivery zone** or **distance bucket**, convert coordinates to zones on-device when reasonable and transmit only the necessary result. Coarsening coordinates does not automatically make data anonymous; combinations with history, timestamps, and auxiliary data must be assessed.

## 5. Camera and Images: Selecting the Right Resource

Camera permission is commonly used for QR scanning, receipt capture, document verification, or video recording. However, **live camera** and **selecting existing photos** are two distinct needs.

### 5.1. Need a New Capture or Just Selecting an Image?

- If the user only needs to **attach an existing photo**, prioritize the OS-provided photo picker, where the user picks a specific item. Do not request full library read permission if the platform and task do not require it.
- If a **new capture** is needed, consider using the system camera via an appropriate flow; some flows only require user interaction within the system camera app without needing the app itself to receive direct camera permission. Actual requirements depend on the API.
- If the app needs **live frame processing**, such as scanning QR codes inside the app's own UI, camera permission may be necessary. Activate only during the step chosen by the user.

Operating systems and versions offer limited photo access or dedicated photo pickers. Check APIs and behavior for target versions; **never assume users must grant full album access** to attach a single file.

### 5.2. Sensitive Data Can Exist Outside the User's Focus

Images may contain:

- Faces, license plates, addresses, documents, computer screens, and bystanders in the background.
- OCR text extracted from photos: names, account numbers, invoices, medical records, or tracking numbers.
- **Metadata** such as EXIF: capture timestamp, device details, and sometimes location coordinates.
- Thumbnails, previews, intermediate images, or compressed copies remaining in caches.

If images are uploaded to a server for OCR, evaluate whether **only the necessary extracted results** can be retained post-processing; delete original photos, temporary files, and copies per appropriate policy. Do not assume renaming files or downscaling resolution removes metadata and identifying details.

### 5.3. When the Camera Records Video

Video can simultaneously capture **visuals and audio**. Microphone permission and purpose must be assessed if audio is included; clearly display recording status, stop controls, and subjects who may appear. Never silently record video with audio just because the user granted camera permission.

## 6. Microphone and Audio: Protecting Both Speakers and Bystanders

The microphone can serve voice notes, voice input, calls, command recognition, or speech-to-text. Raw audio contains more information than resulting transcripts, such as voice biometrics, background noise, and third parties.

### 6.1. Designing Predictable Interactions

A sound recording flow typically includes:

1. User taps **"Start Recording"** after understanding the purpose.
2. App checks and requests microphone permission when actually needed.
3. Screen clearly displays **recording status**, duration, and **"Stop"/"Cancel"** buttons.
4. App stops recording accurately per user action, state changes, and background policy.
5. User can review/listen, delete, or confirm sending, depending on purpose.
6. Generated files and data are stored, transmitted, and deleted within defined limits.

OS microphone lights or indicators are **supplementary signals**, not replacements for clear in-app UI explanations. When the user denies permission, the feature can fall back to text input or alternatives instead of locking the entire app.

### 6.2. Sending Audio Off-Device Requires a Separate Decision

If the purpose only needs recognized text, consider on-device processing where technology and quality permit; if using cloud services, ensure:

- Clear disclosure of **what data will be sent and to which recipients**.
- Minimization choice: send raw audio, audio clips, or resulting text.
- Access controls on recordings, transcripts, model-improvement data, and technical logs.
- Retention limits and deletion mechanisms for both audio and transcripts.
- Assessment of third parties who may appear in audio, especially in workplace or public environments.

Never infer "granted microphone permission by user" means "allowed to store voice indefinitely for model training".

### 6.3. Caution With Background Recording

Continuing audio capture when the screen turns off or the app enters the background can be unexpected and carries distinct technical and platform policy requirements. Implement only when it is a core feature, clearly understood by the user, with an unmistakable active status and stop mechanism. A previously granted permission is not a license for continuous recording.

## 7. Contacts: One User Selection Can Expose Many People's Data

Contacts represent a collection of social relationships: phone numbers, emails, names, nicknames, photos, organizations, addresses, or notes. The phone owner may store details of many individuals who **do not directly use the app**.

### 7.1. Going From One Invite Recipient to the Full Address Book Is a Big Leap

Suppose an "Invite a Friend" feature only needs one recipient. If the app requests access to the entire contact list to find someone, it has expanded processing scope beyond the initial need.

Prioritize in an appropriate order:

1. **Manual entry** of phone number/email when simple and without major UX degradation.
2. **System contact picker** so the user actively chooses one or a few contacts; the app receives only selected data per API behavior.
3. **OS sharing mechanism** so the user sends the invite themselves via their chosen app.
4. Consider broader contact access only if the feature truly requires it, with transparent explanation, recipient data controls, and clear retention limits.

Some platforms support limited contact access or per-contact selection UI depending on OS version. The app should support that state instead of treating it as an error and demanding broader permission.

### 7.2. "Hashing Phone Numbers Before Uploading" Can Still Reveal Identity

Phone numbers or emails have predictable structures and value sets; direct SHA-256 hashing does not guarantee anonymity. A service holding candidate lists can hash and match them; stable hashes also link data across multiple syncs.

If finding acquaintances who also use the service is needed, evaluate **privacy-preserving matching** solutions, data inferable from results, query rate limits, keys/secrets, party roles, and opt-out choices. Never present simple hashing as sufficient justification to freely sync all contacts.

### 7.3. Controlling Updates and Deletion

If contacts are synced, data changes over time; behavior must be addressed when:

- The user deletes a contact from their phone.
- The user revokes permission or disables syncing.
- The user requests account or related data deletion.
- The user no longer wants acquaintance suggestions.
- Contacts contain information of non-customers.

Do not treat revoking contact read permission on the phone as proof that synced data on the backend has been deleted. Deletion workflows must cover recipients and derived data within applicable obligations.

## 8. Just-in-Time Permission Requests and Handling Denial

A good flow connects permissions to an action the user **has just actively chosen**. Prompting for all permissions at launch often confuses users due to lack of context.

### 8.1. Recommended Flow

~~~mermaid
flowchart TD
    A["User selects feature"] --> B{"Is there a lower-data alternative?"}
    B -->|Yes and meets purpose| C["Use manual input, picker, or local processing"]
    B -->|Needs sensor or protected data| D["Explain purpose and minimal data"]
    D --> E{"OS permission state?"}
    E -->|Appropriately granted| F["Execute within exact scope and duration"]
    E -->|Not determined| G["Request permission via OS API"]
    G --> H{"User choice"}
    H -->|Allows full scope| F
    H -->|Allows limited scope| I["Reduce precision / restrict resource"]
    H -->|Denies| J["Alternative path or explain feature limitation"]
    E -->|Already denied or revoked| J
    I --> F
    C --> K["Process only necessary results"]
    F --> K
    K --> L["Protect in transit/storage, stop collection, and delete per policy"]
~~~

This is a conceptual diagram; exact state names and options differ by OS, API, and version.

### 8.2. User Experience Principles

- **Explain first, ask second:** Use task-specific wording: "Allow location access when finding nearby stores", instead of "App needs all permissions to work".
- **Just in time:** Prompt for camera when entering QR scan; prompt for mic when about to record.
- **Denial still has a path forward:** Manual address entry, file upload, typing text, or entering a contact.
- **No unnecessary coercion:** Do not lock the entire app because a user denies a non-essential permission.
- **No nagging loops:** If the user has denied multiple times or the OS suppresses further prompts, guide them to Settings only when they choose to enable the feature.
- **Do not turn one-time grants into expectations of permanent access:** Check status every time a sensitive feature runs and handle permission changes.
- **Do not use fake OS-style screens** to mislead; the OS dialog remains where users make technical permission grants.

### 8.3. Limited Permissions Are Valid States

For instance, a user grants only **approximate location** for a location-based feature. The app should still provide stores in a broad area and explain only if a specific step genuinely requires higher precision. Similarly, when a user selects only one photo or one contact, the app must handle that single resource cleanly.

**Note:** Permissions can be automatically revoked or limited by platform policies; behavior varies across versions. Design must not rely on the assumption "granted once means always available".

## 9. Platform-Neutral Implementation Pattern: Purpose-Driven Collection

The following TypeScript snippet is **architectural pseudocode** with abstract adapters. It is not a directly callable Android/iOS API.

~~~ts
type LocationPermission = "granted_approximate" | "granted_precise" | "denied";

type AreaResult = { cityCode: string; nearbyStoreIds: string[] };

interface LocationPlatformAdapter {
  requestForegroundLocation(): Promise<LocationPermission>;
  getCurrentLocation(): Promise<{ latitude: number; longitude: number }>;
}

interface NearbyStoreService {
  // This design passes only an area code; raw coordinates are not sent.
  findByArea(cityCode: string): Promise<string[]>;
}

interface LocalAreaResolver {
  toCityCode(lat: number, lon: number): string;
}

async function findNearbyStores(
  platform: LocationPlatformAdapter,
  resolver: LocalAreaResolver,
  stores: NearbyStoreService,
  openManualCityPicker: () => Promise<AreaResult>
): Promise<AreaResult> {
  // Called only after the user actively taps "Find stores near me"
  // and has been shown the purpose for using location.
  const permission = await platform.requestForegroundLocation();

  if (permission === "denied") {
    return openManualCityPicker();
  }

  const position = await platform.getCurrentLocation();
  const cityCode = resolver.toCityCode(
    position.latitude,
    position.longitude
  );

  // Do not log or include lat/lon in analytics; use only required result.
  const nearbyStoreIds = await stores.findByArea(cityCode);
  return { cityCode, nearbyStoreIds };
}
~~~

Limitations to understand:

- `getCurrentLocation()` can return stale, inaccurate coordinates or fail despite permission being granted; the app must handle errors and timeouts.
- `toCityCode()` is still location processing; a city code can become personal data when combined with an account or timestamp.
- The app must avoid keeping `position` in state longer than needed, caches, analytics, or logs.
- If the feature requires precise coordinates for navigation, use a different flow and justify that precision requirement.
- OS permissions and legal processing bases/consent must be evaluated independently.

In real designs, use official platform APIs, handle one-time/limited permissions, re-check status when returning to the app, and clarify flows for network errors, low battery, and airplane mode.

## 10. Leakage Risks Outside the Permission Prompt

OS dialogs only govern part of sensor access pathways. Once data is obtained, an app can expose it in many places:

| Location | Mistake Example | Risk Mitigation |
|---|---|---|
| **Analytics / SDK** | Automatically attaching coordinates, contact names, or transcripts to all events | Send only inventoried events and attributes; audit SDKs pre-release |
| **Logs / Crash Reports** | Logging latitude/longitude, image paths, mic content, or full contact objects | Field allowlists, strip sensitive values at source; inspect crash SDKs |
| **Upload / Cloud** | Original photos retaining EXIF and bystanders in background | Upload only required resources; strip unnecessary metadata when appropriate; transmit securely |
| **Caches** | Raw audio files or ID photos left in temp directories after completion | Delete temp files, run cleanup routines, restrict backups |
| **Device Database** | Keeping contacts or long-term location history unnecessarily | Minimize fields, retention, and read access; apply appropriate storage protection |
| **Notifications / Clipboard** | Transcripts or detailed addresses appearing on lock screen | Minimize notification content; control sharing/copying |
| **Screenshots / Preview** | Displaying ID photos or contact lists in public settings | Display only per purpose; consider visibility controls based on risk |
| **Deep Links and URLs** | Precise coordinates or sensitive content in URLs that get logged | Avoid sensitive data in query strings; use short-lived IDs when suitable |
| **Third Parties** | Maps or speech-recognition SDKs receiving more data than needed | Inventory recipients, purposes, contracts, sharing controls, and retention |
| **Backups / Exports** | Deleted in UI yet copies persist in backups or support tools | Design deletion lifecycle, document limits, and test enforcement |

Using TLS and encryption at rest is important, yet **does not replace data minimization**. An authorized recipient able to decrypt data may still receive excessive information if sharing design violates purpose boundaries.

## 11. Data Subject Rights and Third-Party Data

OS access permissions and rights over **processed personal data** operate at different layers.

For example:

- User revokes location permission: the app must cease operations no longer permitted under that scope; previously stored data must be reviewed under retention policies, deletion rights, and applicable bases.
- User deletes an audio recording: identify the original file, transcript, processing copies, and data sent to vendors.
- User removes a photo: check thumbnails, OCR outputs, caches, and original photos sent to processing systems.
- User disconnects contact sync: identify contact data uploaded to servers and conditions for deletion or processing restriction.

Provide UI or workflows helping users **understand how data is used**, manage features, view/update data appropriately, and exercise rights under applicable law. Never promise immediate deletion of every copy if the system cannot execute it or has legal retention duties; describe actual behavior transparently.

Data about others in photos, audio, or contacts must be evaluated separately by context. The phone owner granting contact read permission **does not automatically mean all contacts consented to marketing**.

## 12. Applying Minimization Across Stages

| Stage | Location | Camera / Images | Microphone / Audio | Contacts |
|---|---|---|---|---|
| **Purpose Specification** | Find place, navigate, or track route? | Scan QR, OCR, or store photo? | Voice note, call, or speech-to-text? | Pick one contact or find acquaintances? |
| **Collection** | Prefer manual input / approximate / one-time | Prefer picker or capture single resource | Start only on explicit user action | Prefer picker over reading full list |
| **Processing** | Convert to area or distance if sufficient | On-device OCR / blur excess details if possible | Process locally or send only needed segment | Use only selected fields for task |
| **Sharing** | Limit partners receiving precise coords | Strip unneeded metadata before sending | Vet speech-recognition vendor | Do not auto-upload address book |
| **Retention** | Do not keep history if unneeded | Delete original/cache per policy | Set expiry on audio and transcripts | Limit retention of recipient and purpose |
| **Deletion / User Rights** | Handle server history and copies | Handle images, metadata, OCR, copies | Handle audio, transcripts, vendors | Handle synced data and partners |
| **Re-assessment** | When adding background tracking | When adding AI/OCR or video storage | When changing transcription vendor | When switching to full sync |

A seemingly minor change—such as moving from picking one contact to "syncing contacts to suggest friends"—can drastically alter data subjects, scale, and risk. This triggers a privacy re-assessment, not just adding another OS permission.

## 13. Design Scenario: Delivery App

A hypothetical delivery app has these features:

- **Find nearby drop-off points** using location.
- **Take receipt photo** to confirm order.
- **Send voice note** to support staff.
- **Select a recipient** from contacts.

### 13.1. Risky Initial Design

The app demands "always allow" precise location, camera, microphone, and full contacts upon first launch; then uploads original photos with EXIF, raw audio, and all contacts to the server for "convenience". Logs record coordinates and recipient phone numbers.

Risks include over-collection, processing data of non-users, lack of clear stopping points, difficulty fulfilling deletion requests, and log leakage.

### 13.2. Recommended Design

1. On first launch, introduce features only without requesting the four unneeded permissions.
2. When the user taps **"Find nearby points"**, allow manual address entry or approximate location; request precise permission only when a specific task genuinely requires it.
3. When the user taps **"Add receipt"**, allow photo picker or taking a new photo; process only the selected item, strip metadata, and delete temp files after the appropriate step.
4. When the user taps **"Send voice note"**, explain recording and processing location; show record/stop, review, and delete buttons.
5. When the user taps **"Select recipient"**, use the contact picker and extract only needed fields for the chosen contact; provide manual entry fallback.
6. Keep location, photos, audio, and contacts out of default logs/analytics; share only with vendors serving the specific purpose.
7. In privacy settings, display feature status and provide workflows to exercise rights and process deletion per policy.

### 13.3. Acceptance Criteria

**Location:** Users who deny or grant only approximate access can still find drop-off points appropriately. No background updates occur if the feature only needs a one-time lookup.

**Camera / Images:** Selecting one photo does not cause the app to read the whole library. EXIF data and temp files are handled per policy.

**Microphone:** No recording before start action, clear active recording indicator; stop and cancel work effectively.

**Contacts:** Full address book is not uploaded to server when user selects one recipient. Other contact entries are absent from requests.

**Lifecycle:** Logs and SDKs contain only approved fields; data can be handled per retention limits, deletion requests, and sharing scope.

## 14. Testing Permissions and Data Flows on Android/iOS

Testing goes beyond checking whether a dialog appears. It must cross-check **permissions, API calls, generated data, network requests, and storage**.

### 14.1. Mandatory State Matrix

| State / Scenario | What to Verify |
|---|---|
| **Permission never requested** | No auto-collection; requests only when feature with matching purpose is activated |
| **User denies** | Blocked APIs are not called; fallback or appropriate message shown |
| **Limited permission granted** | Supports approximate location, selected photos/contacts where platform supports |
| **One-time permission granted** | Does not assume permission remains valid on subsequent usage |
| **User revokes in Settings** | App detects change, stops corresponding feature, and does not crash |
| **App backgrounded / screen locked** | Collection stops or continues strictly per disclosed feature and platform rules |
| **Interrupted during capture** | Handles phone calls, lost connectivity, OS suspension, app termination |
| **Logout / switch account** | Does not display previous account's photos, transcripts, contacts, or location data |
| **Network error / retry** | Does not auto-reupload canceled or no-longer-permitted data |
| **Deletion and retention expiry** | Properly clears original data, temp files, copies, and shared data per policy |

### 14.2. Recommended Tools and Evidence

- **Android:** Inspect permissions in app settings, real permission grant flows, controlled app logs, Network Inspector or authorized test proxy, storage sandbox, and background behavior.
- **iOS:** Inspect permissions in Settings and OS indicators, debuggers and appropriate network inspection tools, app lifecycle, limited permissions, and resource picker flows.
- **Both:** Use synthetic data; inspect requests to servers and SDKs; never put real ID photos, real audio, or personal contacts into QA evidence.

Document **OS version, app version, build config, permission state, user actions, synthetic data, and results**. Policies and permission UIs evolve over time; testing on one version does not cover all devices.

### 14.3. Anti-Leakage Testing

Example synthetic marker data:

~~~text
Test location: coordinates in emulator environment, not a real home
Image: TEST_IMAGE_ONLY_NO_REAL_PERSON.png
Audio: TEST_AUDIO_SYNTHETIC_ONLY.wav
Contact: TEST_CONTACT_NEVER_SYNC@example.invalid
~~~

After executing tasks, inspect **API payloads, logs, analytics, crash reports, temp files, caches, notifications, and third-party endpoints**. If unnecessary data is detected, fix at the collection or emission source and add regression tests. "No requests observed" results only hold under observed conditions; check delayed sends, queues, and server-side processing as well.

## 15. Privacy Impact Assessment When Expanding Features

The following changes typically warrant deeper risk review:

- From one-time location to multi-day location history or background tracking.
- From QR scanning to ID photo capture and facial recognition.
- From one-time voice note submission to voice repository storage or model training.
- From picking one contact to uploading the full contact list to build a social graph.
- From on-device processing to cloud providers, especially involving cross-border transfers.
- From an accountless feature to linking sensor data with persistent personal identifiers.

During impact assessment, document **purpose, processing basis, data types, scale, frequency, data subject groups, recipients, retention duration, re-identification potential, unauthorized access risks, and residual risk**. Specify mitigations, accountable owners, and review schedules.

This process also ties to transparent notices, data subject rights, vendor management, and deletion. The OS displaying a permission dialog does not replace these responsibilities.

## 16. Common Pitfalls

- **"We have OS permission so we can use the data for any purpose."** False. Technical permission governs access capability only, not arbitrary processing/sharing.
- **"We need one photo so we must ask to read the whole library."** False in many cases; prioritize pickers or flows receiving only chosen resources.
- **"One-time location permission is enough to track continuously."** False. Respect granted scope, timing, and permission state changes.
- **"Ask for precise location just to be sure, even though we only need city name."** Collects excessive detail, increasing risk.
- **"User granted contact access so everyone in contacts consented to messages."** False. Contact permission does not replace processing bases and requirements for third-party data.
- **"Hashing phone numbers before upload makes them anonymous."** False. Values can be guessed and linked; re-identification risk must be evaluated.
- **"Revoking mic permission deletes audio recordings already sent to servers."** False. Collected data must be managed through its own lifecycle.
- **"Encrypting data is enough to fully protect privacy."** False. Encryption does not fix illegitimate purposes, excess data, partner access rights, or over-retention.
- **"If data isn't visible in the UI, it isn't leaked."** False. Logs, caches, SDKs, metadata, and backends can retain data.
- **"Feature runs on one phone model, so permissions work properly."** False. Limited, one-time, revoked states, and OS versions must be tested across supported scope.

## 17. Applied Exercises

### Exercise A — Find Nearest Store

A map app only needs to list stores within a city yet wants to request **continuous background precise location** upon installation.

**Question:** Are purpose, permission scope, and collection behavior proportionate? Propose at least three changes.

**Hint:** Allow city input; retrieve only one approximate location on search tap; avoid background tracking; do not retain coordinate history; audit SDKs receiving location info.

### Exercise B — Document Scanning and OCR

An app photographs documents, sends full images to an OCR service, and keeps original images indefinitely for "debugging". Image files contain metadata and a bystander appears in the background.

**Question:** What data could be exposed? How can you minimize data across processing, retention, and sharing?

**Hint:** Crop capture area, consider stripping metadata and masking background; retain only needed results; limit lifetime of raw images/temp files; review OCR vendor sharing terms; provide appropriate deletion mechanisms.

### Exercise C — Invite Friends

An "Invite a Friend" app demands full contacts read access and sends SHA-256 hashes of all phone numbers to the server.

**Question:** Why can this still be linkable personal data? What design collects less data?

**Hint:** Use manual entry, picker, or sharing via another app; limit non-user data; do not treat direct hashing as anonymous; collect only with proper purpose, basis, and controls.

### Exercise D — Revoking Permission During Audio Recording

A user is recording audio, backgrounds the app, and revokes mic permission in Settings. The app returns to the foreground.

**Question:** What must the app check before allowing further recording? What happens to the in-progress recording file?

**Hint:** Check permission state, app lifecycle, and recording session status; halt unauthorized access, inform user, handle temporary file per user choice and retention policy; never auto-send or unexpectedly resume recording.

## 18. Pre-Release Checklist

- [ ] Every permission has a **clear purpose**, explained just in time.
- [ ] Does not request sensors or data broader than feature needs.
- [ ] Provides manual input / picker / on-device processing alternatives when feasible.
- [ ] Supports denial, limited grants, one-time grants, revocation, and access errors.
- [ ] Location has appropriate precision, frequency, usage duration, and background behavior.
- [ ] Camera/images access only needed resources; metadata and temp files are controlled.
- [ ] Microphone has clear start/stop controls and no unexpected recording.
- [ ] Contacts prioritize user-selected items; no default full sync.
- [ ] Third-party data in photos, audio, or contacts is included in risk assessments.
- [ ] APIs and SDKs do not receive sensitive info outside approved purposes.
- [ ] No raw data exposure via logs, analytics, crash reports, caches, URLs, or notifications.
- [ ] Controls exist for storage, transit, and appropriate access authorization.
- [ ] Retention periods and deletion workflows cover originals, copies, derived data, and recipients.
- [ ] Transparent notices and workflows to exercise data subject rights exist.
- [ ] Tested on Android/iOS across supported versions and permission states.
- [ ] Updated impact assessments when expanding from single reads to continuous, wide-scale collection, or third-party sharing.

## 19. Key Takeaways

**Request fewer permissions, collect less data, and process strictly within purpose** is the foundation of mobile privacy protection. For location, minimize accuracy, frequency, and duration to fit needs. For camera, prefer accessing only selected images and control metadata. For microphone, give users explicit start/stop control and visibility into where data goes. For contacts, remember that many other people's details can be exposed from a single permission grant.

OS permissions are an important control layer, but they do not replace Privacy by Design, sharing policies, retention limits, data deletion, and privacy impact assessments across the entire lifecycle.

### Reference Resources

- **Android Developers — App permissions best practices:** principles for feature-based permission requests and contextual explanations. https://developer.android.com/training/permissions/usage-notes
- **Android Developers — Request runtime permissions:** flows to check and request runtime permissions. https://developer.android.com/training/permissions/requesting
- **Android Developers — Photo picker:** selecting specific photos/videos instead of granting broad library read scope. https://developer.android.com/training/data-storage/shared/photopicker
- **Apple Developer — Human Interface Guidelines, Privacy:** guidance on privacy and permission request UX. https://developer.apple.com/design/human-interface-guidelines/privacy
- **Apple Developer — Core Location:** location APIs and platform permission mechanisms. https://developer.apple.com/documentation/corelocation
- **Apple Developer — Contacts UI:** contact selection interfaces. https://developer.apple.com/documentation/contactsui
- **OWASP MASVS:** mobile application security verification standard categories, including privacy. https://mas.owasp.org/MASVS/
- **GDPR, Articles 5, 25, and 32:** processing principles, data protection by design, and security of processing within applicable scope. https://eur-lex.europa.eu/eli/reg/2016/679/oj

These references provide technical guidance and general principles. Permission names, interfaces, APIs, and specific obligations may change by OS version, region, industry, and applicable regulations; verify against official documentation during implementation.
