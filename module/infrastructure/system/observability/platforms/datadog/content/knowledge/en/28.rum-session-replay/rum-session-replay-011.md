# Observing Mobile Applications by SDK and Supported Platforms

A mobile screen can load smoothly on Wi-Fi yet crawl on weak cellular networks, or run cleanly on one OS version while crashing on another. Understanding user impact requires combining screen journeys, interactions, network calls, errors, and application stability signals.

Datadog Mobile RUM provides visibility from user devices. What is actually observable depends on the SDK, OS, UI framework, network client, and build pipeline. This lesson shows how to choose a supported combination, deploy a baseline, and verify telemetry before expanding collection or enabling Session Replay.

## 1. Start from the Application's Actual Stack

Do not write down merely "Android and iOS." A useful inventory captures:

```text
App type: native / React Native / Flutter / KMP / .NET MAUI / hybrid
Target OS and minimum supported version:
UI framework and navigation library:
Network clients and adapters:
Datadog SDK and modules/plugins:
Build toolchain, variant, and release version:
Crash symbols / mapping files:
Embedded WebViews and allowed hosts:
RUM, Error Tracking, Replay, and required features:
```

Distinguish four separate conditions:

| Condition | Example |
|---|---|
| SDK builds cleanly | Toolchain resolves dependencies and outputs binary |
| OS is supported | Device falls within that SDK release's support matrix |
| UI/network is instrumented | Actual router or HTTP client has a compatible adapter |
| Required feature exists | Having RUM does not guarantee Replay or full auto-tracking |

Pick the SDK matching your architecture. React Native and Flutter require framework-specific integrations to understand navigation, JS/Dart errors, and runtime layers; adding only a native SDK underneath does not automatically observe the upper application framework.

## 2. Check Support Matrices by SDK Family

Milestones below orient you to referenced documentation—not mandates to stay on old releases or substitutes for build-specific compatibility checks.

| Stack | Check carefully | Primary setup reference |
|---|---|---|
| Native Android | Setup docs currently list Android 6.0+ (API 23) plus Android TV | [Android Setup](https://docs.datadoghq.com/real_user_monitoring/application_monitoring/android/setup/) |
| Native Apple | iOS/iPadOS and other Apple targets have per-OS/module tables | [Apple Supported Versions](https://docs.datadoghq.com/real_user_monitoring/application_monitoring/ios/supported_versions/) |
| React Native | SDK wrapper, RN version, native build constraints, and navigation | [React Native Setup](https://docs.datadoghq.com/real_user_monitoring/application_monitoring/react_native/setup/) |
| Flutter | Plugin, Flutter version, Android/iOS targets, and router | [Flutter Setup](https://docs.datadoghq.com/real_user_monitoring/application_monitoring/flutter/setup/) |
| Kotlin Multiplatform | Common module, native targets, and release integrations | [KMP Monitoring](https://docs.datadoghq.com/real_user_monitoring/application_monitoring/kotlin_multiplatform/) |
| .NET MAUI | .NET/runtime targets and MAUI SDK capabilities | [MAUI Setup](https://docs.datadoghq.com/real_user_monitoring/application_monitoring/maui/setup/) |

For example, MAUI setup docs currently specify .NET 9/10, iOS 15+, and Android API 23+. Never take the native iOS SDK minimum and assume it applies to MAUI; wrappers impose their own constraints.

For Flutter, setup docs currently list Flutter 3.27+ for iOS, Android, and Web. Desktop targets are not automatically supported just because Flutter can compile for them. Each target carries distinct limits; Flutter Web runs through the Browser SDK path rather than mobile native.

### RUM and Replay Can Have Different Support Scopes

The Apple SDK family serves multiple Apple platforms, yet its module matrix notes Session Replay is unavailable on tvOS, watchOS, and visionOS; watchOS also lacks automatic view/action tracking, frame-rate monitoring, and memory warning detection. Check exact module capabilities before setting completion criteria. [Apple Module Support](https://docs.datadoghq.com/real_user_monitoring/application_monitoring/ios/supported_versions/#module-support-by-platform).

A package compiling into the project does not guarantee every feature works across all targets. For cross-platform apps, record both the wrapper version and transitive native SDK versions; never override native dependencies outside the compatibility matrix without verification.

## 3. Organize Signals Along the Device Journey

```mermaid
flowchart LR
    S[Mobile session] --> V[View: Product details]
    V --> A[Action: Add to cart]
    V --> R[Resource: API call]
    V --> E[Error: Result handling]
    V --> P[Performance and Mobile Vitals]
    R -.-> T[Backend trace when configured]
```

Each signal layer plays a different role:

| Signal | Question |
|---|---|
| Views | Which screen or screen segment was the user on? |
| Actions | Which interaction led to the state under investigation? |
| Resources | Which request was slow, failed, or was canceled? |
| Errors/crashes | Which code exception or abnormal termination occurred? |
| Mobile vitals | Was the app sluggish or consuming abnormal resources? |
| Replay if supported | Do recorded layout and interactions help reproduce? |

Follow actual IDs and timestamps when stitching signals. Sharing a view name does not mean the same visit, and one user can generate multiple sessions across app launches.

Mobile apps experience foreground/background transitions, process death, offline buffering, and OS lifecycle rules. Never apply browser-tab assumptions blindly to native runtimes. Background tasks also do not automatically have an active foreground view to attach events to.

## 4. Build an Initialization Baseline for the Right SDK

Use the RUM application and client token for the matching app type and site. Client tokens permit uploads from client apps; never embed a Datadog API key or application key inside a mobile binary.

Set `env`, `service`, and version/build consistently. Android variants, bundle/package IDs, and release metadata must align with the symbol/mapping artifacts used to unminify or symbolicate crashes. Never put device IDs, user IDs, or per-run random strings inside `service`.

### Android Example: Core and RUM Are Two Steps

After resolving pinned modules, initialize at the proper Application lifecycle point. This Kotlin snippet uses Android setup APIs and requires matching imports/dependencies in your project:

```kotlin
val coreConfig = Configuration.Builder(
    clientToken = "<CLIENT_TOKEN>",
    env = "lab",
    variant = "demo"
)
    .useSite(DatadogSite.US1)
    .build()

Datadog.initialize(
    applicationContext,
    coreConfig,
    TrackingConsent.NOT_GRANTED
)

val rumConfig = RumConfiguration.Builder("<RUM_APPLICATION_ID>")
    .setSessionSampleRate(100.0f)
    .build()

Rum.enable(rumConfig)
```

US1 is illustrative only. This snippet does not configure a view strategy or network interceptor yet; complete those in the sections below to produce meaningful journey telemetry. `100.0f` sampling is for controlled lab verification. [Android SDK Initialization](https://docs.datadoghq.com/real_user_monitoring/application_monitoring/android/setup/#manual-setup).

### Apple Example: Initialize Early and Enable RUM

The current iOS SDK uses modules such as `DatadogCore` and `DatadogRUM`. Initialize at an early lifecycle entry point, typically the launch delegate; in SwiftUI, wire an app delegate adapter rather than waiting for a late screen to initialize. [Apple Setup](https://docs.datadoghq.com/real_user_monitoring/application_monitoring/ios/setup/).

```swift
import DatadogCore
import DatadogRUM

Datadog.initialize(
    with: Datadog.Configuration(
        clientToken: "<CLIENT_TOKEN>",
        env: "lab",
        site: .us1,
        service: "ios-rum-lab"
    ),
    trackingConsent: .notGranted
)

RUM.enable(
    with: RUM.Configuration(
        applicationID: "<RUM_APPLICATION_ID>"
    )
)
```

This is an initialization snippet, not a full app with screen and network tracking. Initializing too late can miss app-start measurements and early journey events. Verify on an actual app launch for the target build.

## 5. Instrument Screens and Interactions by UI Framework

### Native Android

Pick a view strategy matching your Activities, Fragments, or navigation stack. For Jetpack Compose, follow the Compose integration guide for your SDK version; never assume a single-Activity setup automatically splits logical destinations.

When using manual tracking, keep view keys and lifecycles aligned. The snippet below shows starting and stopping a lab screen using a shared `viewKey`:

```kotlin
val viewKey = Any()
val viewAttributes = mapOf<String, Any?>("flow" to "catalog-lab")

// Call when the screen becomes visible and interactive.
GlobalRumMonitor.get().startView(
    viewKey,
    "catalog",
    viewAttributes
)

// Call when that exact screen leaves visibility per contract.
GlobalRumMonitor.get().stopView(viewKey, emptyMap())
```

Never invoke both back-to-back in the same callback as if that formed a screen lifecycle. In real apps, tie them to lifecycle or router callbacks with clear tracking ownership. [Android Custom Views](https://docs.datadoghq.com/real_user_monitoring/application_monitoring/android/advanced_configuration/#custom-views).

Do not combine automatic tracking and manual `startView` on the same screen if it produces duplicate logical views. For multi-fragment or nested navigation screens, decide which layer defines the observable unit.

### Apple UIKit and SwiftUI

UIKit offers predicates and strategies to select tracked view controllers. SwiftUI provides automatic and manual modifiers whose behavior can vary across OS versions. Test actual screens and appear/disappear callbacks rather than merely checking that the SDK compiled.

Example manual modifier documented for iOS:

```swift
import SwiftUI
import DatadogRUM

struct CatalogScreen: View {
    var body: some View {
        Text("Catalog lab")
            .trackRUMView(name: "catalog")
    }
}
```

If automatic view tracking already covers this screen, check before adding modifiers to prevent duplicates. SwiftUI action labeling also depends on OS and control type; unclear labels on older OS versions should not be misread as broken component names. [Apple UI Instrumentation](https://docs.datadoghq.com/real_user_monitoring/application_monitoring/ios/setup/#instrument-views).

### React Native, Flutter, and Wrappers

In React Native, wrapping with the SDK provider is only initialization. Wire view tracking to your navigation library and real app routes, keeping native and navigation package versions aligned with the wrapper. [React Native View Setup](https://docs.datadoghq.com/real_user_monitoring/application_monitoring/react_native/setup/).

In Flutter, place navigation observers and action detectors at the right widget/router layer. Navigator v1, Router/Navigator v2, and `go_router` require distinct setups. Keep route names stable; a widget rebuild is not a screen transition. [Flutter Views and Actions](https://docs.datadoghq.com/real_user_monitoring/application_monitoring/flutter/setup/#automatically-track-views).

In KMP or MAUI, clarify which layer—shared code or native bridge—actually owns UI lifecycle. Reusing business logic across targets does not guarantee identical UI or navigation instrumentation.

### Interactions and Outcomes Need Distinct Milestones

A tap on "Submit" does not prove a transaction succeeded. Emit selective custom milestones when measuring outcomes, keeping names stable (`checkout_started`/`checkout_finished`) and context bounded. Never attach phone numbers, form contents, or full response payloads as action attributes.

## 6. Observe the Network Clients the App Actually Uses

An app may have multiple network stacks: a shared REST client, an image loader, embedded WebViews, and native framework plugins. Instrumenting one stack leaves the others uncovered.

Verification map:

| Stack/call path | What to confirm |
|---|---|
| Android HTTP client | Supported interceptor/listener or adapter is registered on the live instance |
| iOS `URLSession` | RUM network config and session/delegate instrumentation match |
| React Native JS/native calls | Which layer the SDK captures, and whether direct native plugins are covered |
| Flutter HTTP/Dio or other client | Integration wraps the actual client used by repositories/APIs |
| MAUI `HttpClient` | Current SDK auto-tracking path and configuration |
| Custom clients | Whether manual resource start/stop/error tracking is needed |

iOS docs cover configuring `URLSession` tracking and delegate instrumentation for detailed timings. Third-party wrappers that hide delegates may require manual resource APIs. [Apple Network Setup](https://docs.datadoghq.com/real_user_monitoring/application_monitoring/ios/setup/#enable-urlsessioninstrumentation).

### Resource Timing Reflects the Device Perspective

Slow requests can involve DNS, connect, TLS, time to first byte, and download, depending on timings captured by the SDK/client. Never call total resource duration "server processing time."

Compare within matching OS, app version, connection type, and logical endpoint. Weak cellular links, caches, and connection reuse shift timings; missing fields do not equal zero.

To link with backend traces, configure first-party hosts and propagation on the mobile SDK alongside compatible backend instrumentation. List only intended first-party hosts—never attach tracing headers to arbitrary third parties just to hunt for links.

Keep secrets out of request URLs. Disable unnecessary header/body capture and verify the SDK's event mapper or scrubber. Features available in native Android do not automatically carry identical APIs or coverage on Flutter Web or other wrappers.

### Manual Resources Must Have Closed Lifecycles

For clients without adapters, follow this lifecycle using the SDK's API:

```text
Before sending:
  create a unique resource key for the in-flight request
  start resource with controlled method and URL

On response:
  stop resource with known status, type, and size

On failure before response:
  stop/error via SDK API with appropriate classification
```

Never call start without handling timeouts, cancellations, and errors, and never reuse one key across concurrent requests. If auto integration already tracks a client, adding manual tracking double-counts requests.

## 7. Verify Errors, Crashes, and Mobile Vitals Separately

| Evidence type | Meaning |
|---|---|
| Handled error | App caught an error and reported it intentionally per contract |
| Unhandled exception | Uncaught error in code layer monitored by the SDK |
| Native crash | Abnormal process termination captured by crash reporter |
| Android ANR | Application Not Responding event per supported Android mechanism |
| Apple hang/watchdog signals | Platform/API signals per active configuration |
| Slow/frozen frames, CPU, memory | Responsiveness and resource signals per SDK/OS |

Mobile Vitals expose responsiveness, stability, and resource telemetry. Match platform definitions in docs and UI; never apply identical frame or hang thresholds across every runtime. [Mobile Vitals](https://docs.datadoghq.com/real_user_monitoring/application_monitoring/mobile_vitals/).

ANR is not a generic label for every frozen app. A React Native JS thread error, a native crash, and a slow Dart isolate call require inspecting different layers.

### Mappings and Symbols Must Match the Exact Build

| Build | Artifacts commonly required |
|---|---|
| Minified/obfuscated Android | R8/ProGuard mapping matching exact version and variant |
| Native Apple | dSYM matching exact binary/build UUID |
| React Native | JS source maps/bundle metadata plus native symbols when needed |
| Flutter | Symbols/debug info matching exact build and obfuscation settings |

Obfuscated addresses or names do not mean an error is undiagnosable; verify uploaded artifacts match the exact failing release. Never upload a "close enough" mapping file and treat symbolication as done.

Apple docs require verifying crash reporting using a test crash (relaunching the app to upload the crash) paired with matching dSYMs. Test strictly in lab builds/environments under platform debugger guidelines. [Apple Crash Reporting Verification](https://docs.datadoghq.com/real_user_monitoring/application_monitoring/ios/error_tracking/).

A handled error does not terminate the process and therefore cannot test the native crash reporter. Likewise, never trigger intentional crashes or ANRs in production builds serving real users.

## 8. Consent and Offline Buffering Differ from Browser RUM

Native mobile SDKs often expose three consent states—`pending`, `granted`, and `not-granted` (exact naming varies by language). `pending` may still capture and batch events locally before sending; if policy forbids collection prior to approval, do not treat `pending` as `not-granted`. [Android Consent Behavior](https://docs.datadoghq.com/real_user_monitoring/application_monitoring/android/setup/#set-tracking-consent-gdpr-compliance).

Pull consent from the app's decision flow and verify transitions in your SDK. Initializing as ungranted in the baseline snippets above is a lab safeguard; grant consent to send your positive control.

Document how your app handles:

```text
App launch and persisted consent decision:
Login/logout or account switch:
Consent revocation:
Queued batches awaiting upload:
Events during foreground/background transitions:
Network recovery and battery constraints:
```

Mobile SDKs batch events on disk when offline and upload once conditions allow, subject to SDK age, size, and OS limits. Never promise infinite retention or zero loss across OS kills or disk pressure. [MAUI Offline Delivery Example](https://docs.datadoghq.com/real_user_monitoring/application_monitoring/maui/setup/#sending-data-when-device-is-offline).

When reviewing delayed events, separate event timestamp from ingestion timestamp. A batch uploaded after network recovery does not mean the user clicked the button when the chart refreshed.

## 9. Evaluate Session Replay and WebViews Separately

Enabling RUM does not enable Session Replay. An app with clean views, resources, and errors can still lack replays due to missing modules, sampling, settings, or unsupported UI components. Check the exact SDK/OS/UI matrix and test representative screens.

On Android, Replay builds on RUM view tracking, with Material and Compose integrations where required. For wrappers like React Native and Flutter, follow the wrapper's Replay guide and bundled native SDK versions rather than mixing native dependencies manually. [Session Replay Platform Setup](https://docs.datadoghq.com/session_replay/setup_and_configuration/).

Mobile Replay reconstructs UI representations supported by the SDK. It is not a pixel-by-pixel screen video, nor do Browser Replay DOM/CSS rules apply directly to native views. Custom canvases, video players, and third-party controls must be verified individually for visibility and masking. [Session Replay Overview](https://docs.datadoghq.com/session_replay/).

When testing Replay, record:

| Check | Evidence to collect |
|---|---|
| Is the session sampled? | Config and sampled lab session |
| Are RUM view lifecycles accurate? | View names, start/stop timing, back navigation |
| Does UI render as expected? | Native controls, Compose/SwiftUI, or actual wrapper widgets |
| How is sensitive data masked? | Inputs, text, images, and custom components using fake data |
| Is the right app version selected? | Release and SDK versions tied to the recording |

Never cite HTML attributes like `data-dd-privacy` to explain masking on a native text field. Use platform-specific privacy APIs and re-verify custom components after dependency upgrades.

### WebViews Are a Distinct Collection Boundary

If an app opens checkout inside a WebView, native RUM knowing the container exists does not mean it observes web content inside. Tracking WebViews typically requires the Browser SDK on the web page, a mobile bridge, and an explicit allowed-hosts list. Allow only scoped hosts and test redirects or external links. [Tracking WebViews in Mobile Apps](https://docs.datadoghq.com/real_user_monitoring/application_monitoring/web_view_tracking/).

Separate two questions:

1. Are WebView RUM events stitched into the mobile session context?
2. Is WebView visual content captured inside Session Replay?

Support can differ between the two. Current documentation notes MAUI lacks WebView tracking support and Flutter Replay does not capture WebView content. Never extrapolate WebView RUM support on one stack to WebView Replay or other SDK stacks. [WebView Support](https://docs.datadoghq.com/real_user_monitoring/application_monitoring/web_view_tracking/), [Replay Platform Setup](https://docs.datadoghq.com/session_replay/setup_and_configuration/).

## 10. Run a Controlled Lab on One Platform First

Use a demo app with fake data and a test endpoint capable of controlled latency and HTTP errors. The steps below are a lab exercise plan for learners—never send real customer data or inject faults in production.

### Build a Short Flow Rich in Signals

Start with native Android or iOS, or the exact wrapper used by your project. Build this journey:

```text
Launch app
  → Catalog screen
  → Tap a synthetic item
  → Details screen
  → Call lab API
  → Render result or handled error
  → Navigate back to Catalog
```

The lab API should support normal success, controlled HTTP errors, and artificial delay. Never hit random public URLs for traffic or assume uniform latency across calls.

Before each run, record app version/build, SDK version, OS, physical device or emulator/simulator, variant, env, consent state, and network type. Set `env`, `service`, and `version` consistently; avoid embedding user IDs, order IDs, or dynamic URLs in view names.

Initialize the SDK and enable RUM per platform guide. Enable matching view tracking for the UI framework and resource tracking for the actual HTTP client. Use sampling high enough for positive controls in the lab; 100% is strictly for lab visibility, not a production default.

### Execute Each Scenario and Check Expectations

| Scenario | Expected observation | Conclusion to avoid |
|---|---|---|
| Normal navigation | Catalog and details appear as clean non-duplicate views | Single Activity covers all screens automatically |
| Successful API call | Resource links to view with matching status and timing | Device timing equals server processing time |
| Lab API error | Resource shows status; app reports handled error if wired | Every HTTP 4xx becomes an identical app error |
| Slow API response | Resource duration increases during the run | Backend is the sole cause |
| Background then foreground | Timeline reflects actual lifecycle transitions | Background has identical capture/upload guarantees as foreground |
| Offline then reconnect | Inspect queued/sent events and timestamps | SDK buffers forever or uploads instantaneously |
| Revoke then grant consent in lab | Behavior matches SDK state and app policy | `pending` means zero collection |
| Build with matching mapping/symbols | Test error stack unminifies/symbolicates when supported | Artifacts from another build work interchangeably |

Locate the session by app, env, version, and test window. Inspect view details to compare interaction sequence against resources and errors. If batches arrive late after reconnecting, expand search windows by event time rather than repeating clicks frantically when charts look empty.

If your lab includes an instrumented backend, configure first-party hosts and trace propagation in the SDK, then check whether resources link to traces. A missing link does not prove the backend missed the request: check host matching, multi-hop propagation, sampling, and backend instrumentation. Backend traces supplement mobile evidence to isolate server-side slowness.

Once the baseline is clear on platform one, repeat the same business flow on platform two. Keep logical flow names aligned while documenting OS, framework, and SDK differences separately. Simulators never fully replicate real-device performance, radios, lifecycles, and crashes; include physical devices and release-like builds when evaluating those behaviors.

## 11. Segment Telemetry by Audience and Signal Type

Example: after release `3.4.0`, users report the details screen feels slow. Lock `service`, `env`, `view`, and `app version` before comparing; then group by OS version, device model, or connection type if those attributes exist and are permitted.

Form targeted hypotheses:

| Clue | Next hypothesis to test |
|---|---|
| Resources slow across many device groups | Network, DNS/TLS, endpoint, proxy, or backend |
| Resources normal while UI stutters | Main thread/UI work, rendering, or local computation |
| Errors cluster in one app version | Code, dependency, config, or artifact change in release |
| Only one OS/model impacted | OS compatibility, device limits, lifecycle, or platform API |
| Screen shows zero resources or errors | Missing instrumentation or untracked navigation is also possible |

Clues guide investigation. Verify using view timelines, error stacks, platform-appropriate Mobile Vitals, and backend traces where available. If CPU hotspots inside functions are needed, pair with a profiler/debugger—RUM does not replace full execution profiling.

When reporting error rates or crash-free rates, name the denominator: sessions, users, or views, plus time window, filters, and sampling method. Never divide error count by resource count and call it a session error rate. One session hitting multiple errors makes event counts distinct from affected-session counts.

Never compare an average against a p95 as though both describe the same distribution point. When cohorts are small or sampling differs, state evidence limits before claiming a release improved experience for everyone.

## 12. Isolate Issues When Signals Diverge from Expectations

| Symptom | First checkpoint |
|---|---|
| No RUM data visible | Core/RUM initialized, app ID/client token/site, consent, network, and time picker |
| Session exists without target screens | UI framework, navigation adapter, predicate/strategy, and view lifecycle |
| Screen counted twice | Auto tracking and manual tracking both firing on one lifecycle |
| Missing resource for specific call | Actual HTTP client, registered integration, native vs wrapper layer |
| Resource exists without trace link | First-party hosts, propagation format, and backend instrumentation |
| Stack frames stay obfuscated/hex | Exact mapping/dSYM/source map/symbols, build metadata, and release match |
| No Replay | SDK/module, platform support matrix, sampling, view tracking, and widget support |
| Native UI replays while WebView is blank | SDK's WebView capture support; RUM bridge alone does not imply replay |
| Events arrive late | Offline batching, upload rules, event time vs ingest time |
| Metric appears on Android only or iOS only | Per-platform metric definitions, OS support, and SDK/module scope |

SDK debug logs help during lab builds to verify init, sampling, and uploads, but never ship verbose logging capturing sensitive client payloads widely. When bugs appear right after an upgrade, preserve exact dependency graphs/lockfiles and consult official SDK changelogs.

Treat empty results as "no evidence yet" until you verify the signal is supported, enabled, and eligible. Missing values never equal zero.

## 13. Lock Scope Before Scaling Up

A mobile config can generate huge volumes without answering operational questions. Start from concrete questions such as "which release raised errors on Android details screens," then pick the views, errors, resources, and attributes needed to answer them.

Plan budgets and privacy separately for session sampling, Replay sampling, custom events/attributes, and captured metadata. Review product tier rules for sampling, features, and billing—never promote lab's 100% sampling to production. Expand instrumentation incrementally across versions and platforms once data proves accurate and useful.

Save a brief lab record:

```text
Application / env / service / version:
Native vs wrapper, UI stack, and HTTP client:
SDK and modules / OS / device:
Verified supported capabilities:
Consent / session sampling / Replay sampling:
Test flow and time window:
Observed views / resources / errors / vitals:
Linked traces or Replays if available:
Build mapping/symbol artifacts if required:
Remaining observability gaps and next steps:
```

You meet the lab goal when you can justify your SDK choice, trace one mobile flow's signals in Datadog, separate unsupported capabilities from misconfiguration, and articulate evidence limits. From that foundation, you can safely expand across additional OS versions, devices, wrappers, or Session Replay while keeping naming, lifecycles, and costs under control.
