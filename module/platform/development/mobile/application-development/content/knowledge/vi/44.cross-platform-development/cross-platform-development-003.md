# Đánh giá mô hình render, tích hợp native và hành vi theo nền tảng

Một ứng dụng Android và iOS có thể dùng chung gần như toàn bộ mã nguồn mà vẫn phải xử lý những khác biệt sâu của hai hệ điều hành. Màn hình đăng nhập, danh sách, biểu mẫu và quy tắc nghiệp vụ có thể giống nhau; nhưng bàn phím, quyền camera, vòng đời process, thông báo, tác vụ nền, bảo mật kho khóa và cách người dùng quay lại ứng dụng lại phụ thuộc nền tảng. Chọn framework chỉ vì “viết một lần” dễ tạo ra một dự án có giao diện chung nhưng phần native integration, kiểm thử và bảo trì lại phức tạp hơn dự kiến.

Bài **“Đánh giá mô hình render, tích hợp native và hành vi theo nền tảng”** thuộc chương **Giải pháp đa nền tảng**, module **MOBILE_APPLICATION_DEVELOPMENT** — thiết kế, kiểm thử và phát hành ứng dụng di động Android/iOS, làm việc với SDK gốc, vòng đời ứng dụng, quyền truy cập, lưu trữ offline và tác vụ nền, đồng thời đánh giá khi nào nên chọn giải pháp đa nền tảng. Mục tiêu là đánh giá **phần nào nên chia sẻ, phần nào phải giữ native, UI được vẽ theo cách nào và chi phí tích hợp thực tế nằm ở đâu**.

Ví dụ xuyên suốt là **FieldNotes**, ứng dụng giả định dành cho kỹ thuật viên hiện trường: tạo phiếu, chụp ảnh, quét mã, ghi chú offline, đồng bộ khi có mạng và nhận thông báo công việc. Ứng dụng có thể cần camera, Bluetooth, vị trí theo quyền, secure storage, background scheduling và dữ liệu theo tenant. Các package, mã build, số liệu, kết quả kiểm thử và quyết định kiến trúc trong bài là **fixtures học tập**, không phải ứng dụng đã triển khai hoặc benchmark đã chạy.

**Nguyên tắc chính:** không có một framework tốt nhất cho mọi ứng dụng. Hãy chọn theo **rendering requirements, native API surface, lifecycle, offline/data integrity, UX/accessibility, performance, đội ngũ, hệ sinh thái thư viện và tổng chi phí sở hữu**. Tỷ lệ code dùng chung chỉ là một đầu vào của quyết định.

## 1. Mục tiêu học tập

Sau bài, người học có thể:

1. Phân biệt **native app, cross-platform app, hybrid app, WebView app và shared business logic**.
2. Giải thích khác nhau giữa **native platform UI, custom rendering engine, host-native component renderer và web DOM renderer**.
3. Phân tích đường đi từ state/model tới layout, render tree, compositing và frame xuất hiện trên màn hình.
4. Hiểu SwiftUI/UIKit và Jetpack Compose/Android Views là các lựa chọn UI native theo hệ sinh thái, nhưng không mặc định mỗi declarative element là một OS widget.
5. Mô tả Flutter widget/element/render-object pipeline và engine vẽ giao diện.
6. Giải thích platform embedder, platform channel, platform view và FFI trong Flutter.
7. Mô tả React Native Fabric, JSI, Turbo Native Modules và Codegen ở mức kiến trúc.
8. Hiểu React Native component thường ánh xạ tới native host views, và native integration vẫn cần code Kotlin/Java/Swift/Objective-C/C++.
9. Phân biệt Kotlin Multiplatform (KMP) với Compose Multiplatform (CMP).
10. Biết chia sẻ business logic nhưng giữ UI native, chia sẻ một phần UI hoặc chia sẻ gần như toàn bộ UI.
11. Hiểu expect/actual, Kotlin/Native và ranh giới interop với Swift/Objective-C.
12. Đánh giá WebView/PWA cho nội dung, form và workflow đơn giản so với native UI.
13. So sánh trade-off về fidelity, consistency, accessibility, text/input, animation, platform views và OS updates.
14. Thiết kế native integration boundary cho camera, Bluetooth, NFC, biometrics, notifications, background tasks và secure storage.
15. Xử lý lifecycle của Android Activity/process và iOS app/scene khi framework quản lý runtime riêng.
16. Phân tích hiệu năng UI thread, render/raster thread, JavaScript runtime, platform channels và native callbacks.
17. Đánh giá ảnh hưởng của platform views/native components trong màn hình custom-rendered.
18. Thiết kế UI phù hợp keyboard/IME, safe area, navigation, back gesture, Dynamic Type, font scaling, dark mode và accessibility.
19. Xử lý permission denied, limited access, revoked permission, app resume và OS version differences.
20. Thiết kế offline-first local storage, outbox, sync ACK và tenant cache isolation trong kiến trúc dùng chung.
21. Không giả định background tasks chạy đúng giờ hoặc tiếp tục sau process kill.
22. Kiểm tra plugin/library support, ownership, release cadence, API coverage và migration risk.
23. Lập test matrix theo platform, OS version, device class, lifecycle state và native feature.
24. Đo startup, frame time, jank, memory, battery, native API latency và bundle size trên thiết bị thật.
25. Quyết định native, Flutter, React Native, KMP/CMP hoặc WebView dựa vào yêu cầu và năng lực đội.
26. Tính tổng chi phí sở hữu gồm native modules, platform QA, upgrades, CI/macOS/Xcode và on-call.
27. Dùng kiến trúc hybrid/gradual adoption mà không tạo hai nguồn state hoặc hai hệ thống navigation cạnh tranh.
28. Xây ADR có scoring, assumptions, proof-of-concept và exit strategy.
29. Phân biệt khả năng của framework với chất lượng plugin/vendor cụ thể.
30. Giải ba tình huống FieldNotes độc lập và kiểm tra phép tính của scorecard.
31. Viết 60 ca kiểm thử render/native integration/platform behavior.
32. Nhận diện anti-patterns và tạo checklist trước khi chọn/ra mắt framework.

## 2. Từ điển: “cross-platform” không chỉ có một mô hình

| Mô hình | Cách xây UI | Phần thường được chia sẻ | Tích hợp OS |
|---|---|---|---|
| **Native UI + native logic** | SwiftUI/UIKit, Compose/Views | Có thể chia sẻ API/schema/server | SDK trực tiếp theo từng nền tảng |
| **Shared logic, native UI** | Mỗi OS có UI riêng | Domain, validation, sync, networking, data policy | Native app gọi shared module |
| **Shared UI framework** | Một UI codebase chạy trên nhiều OS | UI, state và thường cả domain | Plugins, platform APIs và native adapters |
| **Host-native component renderer** | Shared declarative tree ánh xạ host components | UI tree, state, business logic | Native components/modules |
| **Custom renderer** | Framework vẽ scene qua engine riêng | UI tree, layout, paint, interaction | Channels, plugins, embedded platform views |
| **WebView/hybrid** | HTML/CSS/JS trong browser engine | Web app, business rules | JavaScript bridge/native wrapper |
| **PWA/web app** | Browser DOM và web platform | Gần như toàn bộ web app | Browser APIs; native integration có giới hạn |

### 2.1. Chia sẻ code và chia sẻ UI là hai quyết định khác nhau

Có thể dùng **Kotlin Multiplatform** để chia sẻ domain, database access và sync policy trong khi Android dùng Compose và iOS dùng SwiftUI. Ngược lại, một app có thể dùng Flutter/React Native cho UI chính nhưng viết một module camera native riêng. Không nên hỏi “có chọn cross-platform không?” trước khi xác định **mức chia sẻ ở từng layer**.

### 2.2. “Native” có nhiều nghĩa

- **Native binary/ABI:** code được build theo target platform.
- **Native API:** gọi API của Android/iOS.
- **Native UI component:** control thuộc hệ UI framework của platform.
- **Native look and feel:** ứng dụng tuân conventions, input, accessibility và hành vi mà người dùng mong đợi.
- **Native team skill:** đội có thể debug/build/release theo toolchain platform.

Một Flutter view có thể chạy trong native Activity/UIViewController nhưng phần lớn UI được Flutter engine vẽ. Một Kotlin/Native shared module chạy dưới dạng native binary nhưng UI có thể là SwiftUI. Một React Native app hiển thị host-native views nhưng logic nhiều phần viết bằng TypeScript. Đừng dùng một chữ “native” để gộp cả năm nghĩa.

### 2.3. Hai trục cần vẽ riêng

~~~mermaid
quadrantChart
    title Mô hình UI theo mức chia sẻ và phụ thuộc host UI
    x-axis "Ít phụ thuộc host UI" --> "Phụ thuộc host UI nhiều"
    y-axis "UI riêng theo nền tảng" --> "UI dùng chung"
    quadrant-1 "Shared UI + native components"
    quadrant-2 "Custom renderer / WebView"
    quadrant-3 "Native UI riêng"
    quadrant-4 "Native UI với shared modules"
~~~

Sơ đồ chỉ minh họa khái niệm, không xếp hạng framework. Vị trí thực tế thay đổi theo cách tích hợp và tỷ lệ platform-specific code của từng sản phẩm.

### 2.4. Câu hỏi quan trọng hơn tỷ lệ code dùng chung

Nếu 80% code dùng chung nhưng 20% còn lại gồm camera pipeline, secure storage, Bluetooth, offline DB migration, permissions, background execution và release engineering, thì 20% đó có thể quyết định phần lớn rủi ro. Tính **chi phí ownership của phần khác biệt**, không chỉ số dòng được tái sử dụng.

## 3. Các tầng của một ứng dụng di động

### 3.1. Phân lớp kiến trúc

Một ứng dụng FieldNotes có thể chia thành:

1. **Presentation:** screens, navigation, focus, accessibility, visual state.
2. **Application/use cases:** tạo phiếu, chụp/đính kèm ảnh, gửi phiếu, xử lý deep link.
3. **Domain:** quyền nghiệp vụ, validation, trạng thái phiếu, sync policy.
4. **Data:** repositories, local DB, outbox, remote API, cache.
5. **Platform adapters:** camera, permissions, secure storage, notifications, background scheduler, file picker.
6. **OS shell:** Activity/Scene/AppDelegate, lifecycle, intents, entitlements, signing, store distribution.

Shared code có thể nằm ở domain/data/application. Presentation và platform adapters có thể native hoặc cross-platform tùy requirements. OS shell luôn cần cấu hình và kiểm thử riêng cho từng target.

### 3.2. Một dependency rule dễ kiểm soát

~~~mermaid
flowchart TD
    UI["Native UI or Shared UI"] --> APP["Application / Use Cases"]
    APP --> DOMAIN["Domain contracts and rules"]
    APP --> REPO["Repository interfaces"]
    REPO --> DATA["Local DB / API / Outbox"]
    APP --> PORTS["Platform capability interfaces"]
    PORTS --> AND["Android implementations"]
    PORTS --> IOS["iOS implementations"]
    AND --> OS["Android SDK / OS"]
    IOS --> APPLE["Apple SDK / OS"]
~~~

Domain không cần biết Activity, UIViewController, FlutterEngine hay JS runtime. Use case gọi interface có kiểu dữ liệu ổn định; platform adapter chịu trách nhiệm xin permission, chuyển dữ liệu và xử lý callback.

### 3.3. Chia sẻ những gì có semantics giống nhau

Những phần thường hợp lý để chia sẻ:
- Domain validation và quy tắc nghiệp vụ thuần;
- API models/serialization khi schema tương thích;
- Sync state machine và retry policy;
- Calculation, pricing, form validation;
- Repository contracts, caching policy và test fixtures;
- Analytics event schema đã giảm dữ liệu;
- Design tokens, localization catalogs và API contracts.

Những phần thường cần adapter hoặc native implementation:
- Permission prompts, camera capture, media picker;
- Bluetooth/NFC, background location;
- Keychain/Keystore và biometric prompts;
- Push notifications, app extensions, widgets;
- Background execution, lifecycle, OS share sheet;
- Platform-specific navigation/accessibility/keyboard behavior.

### 3.4. Không chia sẻ vì hai đoạn code trông giống nhau

Hai màn hình Android/iOS có thể trông giống nhưng semantics khác: back stack, modal presentation, keyboard dismissal, permission explanation, date/time picker và share sheet. Chia sẻ toàn bộ implementation chỉ để loại bỏ vài file trùng có thể tạo conditional logic dày đặc. Chia sẻ **business contract** đôi khi tốt hơn chia sẻ từng pixel.

## 4. Native UI: UIKit/SwiftUI và Android Views/Jetpack Compose

### 4.1. UIKit và SwiftUI trên iOS

**UIKit** cung cấp views, view controllers, event handling, Auto Layout, accessibility và nhiều hệ thống lâu đời của iOS. **SwiftUI** là declarative framework: UI được mô tả theo state, system quản lý update và render. Ứng dụng có thể dùng SwiftUI, UIKit hoặc kết hợp hai hệ thống; không cần rewrite toàn bộ để adopt framework mới.

### 4.2. Android Views và Jetpack Compose

**Android Views** là view hierarchy truyền thống với ViewGroup, measurement/layout/draw, input và accessibility. **Jetpack Compose** là declarative UI toolkit của Android, dùng Kotlin composables và state-driven recomposition. Compose không có nghĩa mỗi composable là một Android View độc lập; Compose runtime quản lý tree/semantics và render theo framework.

### 4.3. Lợi thế của native UI

- Tích hợp trực tiếp với OS controls và navigation conventions;
- Cập nhật theo platform behavior, input, keyboard và accessibility semantics;
- Dùng SDK/API mới sớm và ít phải chờ plugin;
- Debug bằng toolchain chính thức;
- Phù hợp khi camera/media, accessibility, system UI hoặc interaction đặc thù chi phối sản phẩm.

### 4.4. Chi phí của hai UI codebases

- Hai implementation cần feature parity và regression tracking;
- Design system, form validation và navigation có thể drift;
- Fix một lỗi logic có thể phải port và review hai lần;
- Cần Android/iOS ownership, CI signing/build và QA riêng;
- Release cadence khác nhau có thể khiến backend hỗ trợ nhiều client behaviors.

Native không tự làm app tốt; code rời rạc, duplicated business rules và thiếu tests vẫn có thể gây sai khác.

### 4.5. Interoperability để migrate từng màn

Android có thể nhúng Compose vào View hierarchy bằng ComposeView hoặc dùng AndroidView để host một View trong Compose. iOS có thể host SwiftUI trong UIKit bằng UIHostingController, hoặc nhúng UIKit view/controller trong SwiftUI bằng representable wrappers. Đây là cơ sở cho migration từng phần và tích hợp SDK UI cũ, nhưng cần quản lý lifecycle, ownership và state synchronization.

### 4.6. Khi native UI là lựa chọn rõ ràng

Ưu tiên native UI nếu:
- Interaction phụ thuộc sâu vào system navigation/accessibility;
- App là companion cho hardware/platform services;
- Platform API mới và extension/widget là phần lõi;
- Product yêu cầu khác biệt UI/UX rõ giữa Android và iOS;
- Tổ chức đã có hai đội native mạnh và chi phí parity chấp nhận được.

## 5. Flutter: custom rendering pipeline và platform embedding

### 5.1. Mô hình render

Flutter dùng Dart và một framework UI dựa trên widgets. Widget mô tả cấu trúc; framework quản lý element tree và render-object tree. Render objects chịu layout, paint và hit testing. Engine nhận scene/frame và rasterize qua graphics backend được hỗ trợ trên target. Phần lớn Flutter UI **được Flutter engine vẽ**, không phải mỗi widget biến thành một UIKit/Android View. Theo tài liệu Flutter hiện hành, **Impeller là renderer mặc định trên iOS và Android API 29+ từ Flutter 3.27**; Android target cũ hoặc thiết bị không hỗ trợ Vulkan có thể fallback sang renderer OpenGL legacy. Renderer backend/availability cần được kiểm theo Flutter version và device matrix, không giả mọi Android device chạy cùng backend.

### 5.2. Luồng render khái quát

~~~mermaid
flowchart TD
    STATE["Application state"] --> W["Widget tree"]
    W --> E["Element tree / reconciliation"]
    E --> R["RenderObject tree"]
    R --> L["Layout constraints and sizes"]
    L --> P["Paint / scene composition"]
    P --> GPU["Engine graphics backend / GPU"]
    GPU --> FRAME["Platform surface / display"]
    INPUT["Touch / keyboard / semantics"] --> EMBED["Platform embedder"]
    EMBED --> W
~~~

Đây là sơ đồ giản lược. Chi tiết thread, engine và renderer phụ thuộc phiên bản Flutter và platform. Không suy mọi callback Dart đều chạy trên một thread cố định qua tất cả phiên bản.

### 5.3. Ưu điểm của custom renderer

- UI consistency cao giữa Android/iOS;
- Có thể kiểm soát typography, layout, animation và visual details;
- Ít bị đổi style tự động khi OS cập nhật native controls;
- Widget ecosystem và hot reload hỗ trợ iteration;
- Dễ triển khai design system chung khi sản phẩm cần giao diện đồng nhất.

### 5.4. Trade-off của UI không phải host-native control

- Native system control cần embed bằng platform views hoặc tái tạo behavior;
- Font/text input, selection, accessibility, keyboard, system gestures phải test;
- Native view composition có thể có performance/compositing constraints;
- OS-specific behavior cần adapter, plugin hoặc platform channel;
- Framework UI không tự cập nhật mọi interaction theo platform conventions.

Custom render không đồng nghĩa “không thể native look”; nó có nghĩa đội phải **chủ động thực hiện và kiểm thử** phần look/behavior đó.

### 5.5. Platform embedder

Flutter chạy trong một host app native. Embedder tích hợp engine với Activity/UIViewController/scene lifecycle, input, threads, textures, plugin registry và platform messages. Khi app chuyển foreground/background, native shell vẫn là nơi nhận lifecycle callbacks; framework cần phối hợp với host để khôi phục state và quản lý engine.

### 5.6. Platform channels và native code

Flutter có MethodChannel/BasicMessageChannel/EventChannel để Dart trao đổi message với Kotlin/Java hoặc Swift/Objective-C. Message thường được encode/decode qua codec. Đây là boundary cần contract, error mapping, threading và lifecycle rõ; **không gửi hàng nghìn frame camera hoặc audio buffers qua method channel từng message** nếu có API/native streaming phù hợp hơn.

### 5.7. Platform views

Flutter có AndroidView/UiKitView để host native controls như bản đồ, browser view hoặc SDK UI. Cách composition phụ thuộc platform, renderer và version; có thể phát sinh overhead về input, semantics, texture/compositing và z-order. Dùng cho thành phần native thực sự cần thiết, benchmark trên thiết bị mục tiêu; không nhúng cả màn hình native lớn vào một cây Flutter mà không có ownership/state plan.

### 5.8. Khi Flutter phù hợp

Flutter thường đáng cân nhắc khi:
- Product muốn UI/design system thống nhất;
- Phần lớn UI là custom screens, forms, dashboards, commerce hoặc workflow;
- Đội có kinh nghiệm Dart/Flutter hoặc sẵn sàng đầu tư;
- Native integrations được đóng gói thành plugin/adapter có ownership;
- Performance/UI fidelity được benchmark với native components thực tế.


## 6. React Native: JavaScript/TypeScript và host-native components

### 6.1. Mô hình render

React Native cho phép mô tả UI bằng React components trong JavaScript/TypeScript. Các component nền tảng như View, Text, TextInput, ScrollView và native components khác được renderer ánh xạ tới host platform views/controllers. Đây không phải WebView chứa DOM. UI tree được điều phối qua React runtime và React Native renderer.

### 6.2. New Architecture: Fabric, JSI và TurboModules

- **Fabric** là hệ thống render mới, chia sẻ nhiều render logic trong C++ và cải thiện interoperability với host platform.
- **JSI (JavaScript Interface)** cung cấp giao diện để JavaScript runtime và C++ objects tương tác trực tiếp; thay đổi mô hình giao tiếp so với legacy asynchronous bridge.
- **Turbo Native Modules** cho phép định nghĩa typed JS/TS specification, chạy Codegen và implement module native cho Android/iOS.
- **Fabric Native Components** hỗ trợ native UI components theo New Architecture.
- **Concurrent rendering/React features** cho phép quản lý ưu tiên cập nhật và transitions khi ứng dụng sử dụng đúng cách.

React Native New Architecture được bật mặc định trong các project mới từ **React Native 0.76**. Tài liệu React Native 0.82 thông báo Legacy Architecture đã bị loại bỏ khỏi các bản phát hành mới; khi nâng cấp project cũ, kiểm tra migration path, interop layers và dependency compatibility theo đúng version, không suy chỉ từ package.json.

### 6.3. Luồng tương tác giản lược

~~~mermaid
flowchart TD
    TS["TypeScript / React state"] --> REACT["React reconciliation"]
    REACT --> FAB["Fabric renderer / shared C++ core"]
    FAB --> HOST["Host platform components"]
    HOST --> OS["UIKit / Android UI platform"]
    TS --> JSI["JSI interface"]
    JSI --> TURBO["Turbo Native Module"]
    TURBO --> API["Swift / Objective-C / Kotlin / Java / C++ API"]
~~~

Sơ đồ biểu diễn các boundary chính, không phải thứ tự mọi lệnh chạy. New Architecture giảm một số chi phí interop nhưng không tự làm mọi màn hình nhanh; bottleneck có thể nằm ở JS computations, re-render, native layout, images, network, database hoặc main thread.

### 6.4. Native modules và components

Dùng **Turbo Native Module** cho capability không có UI trực tiếp, ví dụ secure storage, native file operations, background scheduler adapter hoặc event source. Dùng **Fabric Native Component** khi cần host view/controller có UI như camera preview hoặc custom platform widget. Native module cần typed contract, error mapping, threading, lifecycle, permission policy và tests trên cả hai nền tảng.

### 6.5. Platform-specific files là công cụ thiết kế

React Native hỗ trợ Platform API và file extensions như **.ios.tsx / .android.tsx**. Dùng khi behavior thực sự khác, ví dụ:
- iOS dùng PHPicker/AVFoundation flow;
- Android dùng Photo Picker/CameraX flow;
- Permission UX và settings deep link khác nhau;
- Background execution dùng API/constraints khác nhau.

Không ép một abstraction có hàng chục if/else platform nếu semantics của hai API không giống nhau. Một shared interface nhỏ với implementation riêng thường rõ hơn.

### 6.6. Ưu điểm và chi phí

React Native phù hợp khi đội có JavaScript/TypeScript/React skills, muốn chia sẻ UI logic và có hệ sinh thái native modules phù hợp. Chi phí cần tính gồm Node/Metro/toolchain, Gradle/Xcode/CocoaPods, native dependency upgrades, Hermes/JS runtime, New Architecture migration và on-call cho native crashes. Cần có ít nhất năng lực build/debug Android và iOS.

### 6.7. Khi nào React Native phù hợp

- App nhiều forms, feeds, catalog, workflow và UI dựa host components;
- Đội có TypeScript/React mạnh;
- Có native module/plugin chất lượng cho các thiết bị cần dùng;
- UX cần tích hợp platform components và không đòi một engine tự vẽ toàn bộ;
- Đội sẵn sàng quản lý New Architecture và native dependency matrix.

## 7. Kotlin Multiplatform: chia sẻ logic theo ranh giới chọn lọc

### 7.1. KMP không bắt buộc chia sẻ UI

Kotlin Multiplatform (KMP) cho phép chia sẻ code giữa các target. Một lựa chọn phổ biến là:
- Android: Kotlin + Jetpack Compose/Views;
- iOS: Swift + SwiftUI/UIKit;
- Shared module: domain, validation, networking, serialization, repositories, sync rules hoặc một số state management.

KMP có thể được đưa vào dự án native hiện có theo từng module. Đây là cách giảm duplication của business logic mà vẫn giữ UI theo conventions của mỗi OS.

### 7.2. Kotlin/Native và interop

Kotlin shared code cho iOS được compile thành native framework/binary phù hợp target, rồi tích hợp vào Xcode. Swift có thể gọi API được export từ Kotlin qua interoperability được hỗ trợ; code Kotlin cũng có thể gọi platform-specific APIs qua mechanisms phù hợp như expect/actual hoặc cinterop. API design cần cân nhắc nullability, collections, exceptions, concurrency, ownership và Swift ergonomics.

### 7.3. expect/actual minh họa

~~~kotlin
// commonMain
expect fun currentPlatformName(): String

// androidMain
actual fun currentPlatformName(): String = "Android"

// iosMain
actual fun currentPlatformName(): String = "iOS"
~~~

Đây là ví dụ rút gọn. Không dùng expect/actual cho mọi dependency; nếu interface có thể inject từ composition root, dependency inversion thường giúp tests và platform ownership rõ hơn.

### 7.4. Lợi thế của shared domain logic

- Một nơi thực thi validation và business rules;
- Giảm sai khác khi hai platform xử lý sync/permissions/data state;
- Dễ test domain logic bằng common tests;
- Có thể tái sử dụng network/database policies;
- Giữ native UI, navigation và lifecycle.

### 7.5. Chi phí KMP

- Android Studio/Gradle và Xcode/CocoaPods integration;
- Swift interop ergonomics và debugging xuyên Kotlin/Swift;
- Library support khác nhau theo target;
- Build configuration và CI cần macOS cho iOS;
- Shared API phải ổn định và không leak Android/JVM assumptions;
- Team cần cả Kotlin architecture và iOS platform knowledge.

KMP **không loại bỏ việc viết Swift/iOS adapter**. Người chịu trách nhiệm native iOS vẫn cần hiểu lifecycle, permissions, signing, background tasks và App Store behavior.

### 7.6. Khi KMP phù hợp

- Business logic phải nhất quán trên hai platform;
- Đội Android có Kotlin experience và đội iOS vẫn muốn giữ SwiftUI/UIKit;
- Có thể bắt đầu với một module rủi ro thấp như validation/sync policy;
- UI cần native fidelity, platform-specific interaction hoặc accessibility;
- Muốn giảm duplicated domain logic mà không chuyển toàn bộ app.

## 8. Compose Multiplatform: UI Kotlin dùng chung

### 8.1. Phân biệt với KMP

**KMP** là nền tảng chia sẻ code. **Compose Multiplatform (CMP)** là UI framework declarative dựa trên Jetpack Compose APIs, cho phép chia sẻ UI code ở các platform được hỗ trợ. Có thể dùng KMP mà không dùng CMP; cũng có thể dùng CMP cho một màn hình trong app native.

Theo bảng hỗ trợ chính thức được kiểm tra ngày 15/12/2026, **Compose Multiplatform UI framework Stable trên Android, iOS và Desktop; WebAssembly target vẫn Beta**. Trạng thái stability phải kiểm lại theo version/platform/library, không suy một thành phần trong hệ sinh thái stable kéo theo tất cả plugin đều stable.

### 8.2. Entry point vẫn native

Trên Android, Activity có thể gọi common composable bằng setContent. Trên iOS, ứng dụng tạo ComposeUIViewController rồi host trong UIKit/SwiftUI. App lifecycle, signing, entitlements, permission prompts và platform services vẫn đi qua native application shell. Trên iOS, shared composables được render bởi Compose UI runtime/renderer trong surface được host bởi UIKit; **mỗi composable không tự trở thành một UIView native riêng**. Native UIKit/SwiftUI controls có thể được embed qua interop khi cần. Vì vậy shared UI có thể giữ visual consistency qua OS updates, nhưng system controls, gestures, accessibility và platform conventions vẫn cần chủ động tích hợp/kiểm thử.

### 8.3. UI chia sẻ và native component interop

CMP có thể host UIKit/SwiftUI components trong Compose UI, hoặc embed Compose screens vào UIKit/SwiftUI. Cách interop cho phép dùng native map/camera/control ở nơi cần thiết. Nhưng nested UI frameworks có ownership, layout, accessibility, focus và event lifecycle phức tạp; test trên thiết bị thật.

### 8.4. Lợi thế và trade-off

**Lợi thế:** shared declarative UI, Kotlin code reuse, common state, có thể nhúng từng screen và giữ native shell. **Trade-off:** visual/interaction không tự giống native control; platform API coverage và third-party libraries khác nhau; UI interop cần kỹ năng Swift/Objective-C; platform-specific navigation/accessibility/keyboard vẫn phải xử lý.

### 8.5. Khi CMP phù hợp

- Đội đã đầu tư Kotlin/Compose;
- Product có UI custom và muốn reuse screens;
- Có thể duy trì native adapters cho camera, share, permissions, system UI;
- Muốn migration incremental từ app native;
- Đã benchmark rendering, accessibility và native interop trên iOS/Android.

### 8.6. Không suy stability framework thành readiness sản phẩm

Một framework Stable không bảo đảm:
- mọi plugin của bên thứ ba stable;
- app startup, memory hoặc animations đạt target;
- mọi accessibility interaction hoạt động đúng;
- native views được nhúng không có composition limits;
- toolchain CI/signing/release tự nhiên đơn giản;
- team có đủ năng lực xử lý platform bugs.

Hãy kiểm version matrix, dependency maturity, open issues, release cadence và support ownership cho từng use case.

## 9. WebView và PWA: render bằng browser engine

### 9.1. Mô hình

WebView app host nội dung web trong **WKWebView trên iOS** hoặc **Android WebView**. UI chủ yếu là HTML/CSS/JavaScript được browser engine layout, paint và xử lý DOM events. Native shell có thể expose JS bridge hoặc native APIs. PWA thường chạy trong browser/installed web app experience, không đồng nghĩa một native binary đầy đủ.

### 9.2. Điểm mạnh

- Chia sẻ web application code với desktop/mobile web;
- Content, catalog, knowledge base và form đơn giản có thể ship nhanh;
- Web team, browser tooling và deployment cadence đã có;
- Server-side updates không cần phát hành binary cho mọi thay đổi nội dung;
- Hữu ích cho embedded help/support hoặc workflow ít phụ thuộc OS.

### 9.3. Giới hạn

- Native navigation, gestures, keyboard, accessibility và platform controls có thể khác;
- JS bridge mở thêm security boundary;
- Camera/Bluetooth/background tasks có API availability khác theo browser/OS;
- Offline storage/service worker không tự tương đương native DB/outbox;
- WebView lifecycle, cookie/session, memory và process termination phải kiểm;
- Store review/distribution rules và app purpose có thể ảnh hưởng khả năng phát hành.

### 9.4. Bridge không phải đường tắt cho mọi native capability

Nếu JS có thể gọi arbitrary native method hoặc mở arbitrary URL, bridge dễ trở thành security boundary quá rộng. Chỉ expose **allowlisted methods, typed parameters, origin checks, user gesture requirements, permission state và safe error handling**. Không cho remote content không tin cậy gọi native file/biometric/payment APIs.

### 9.5. Khi WebView/PWA phù hợp

- Sản phẩm chủ yếu là content, documentation, dashboards hoặc forms;
- Web UX đủ tốt và browser capabilities đáp ứng;
- Native features là ít hoặc có approved bridge nhỏ;
- Offline behavior có thể chấp nhận theo web platform;
- Đội có web ownership và đã kiểm accessibility/performance trên mobile browsers.

### 9.6. Khi WebView không phù hợp

Ứng dụng camera/AR, real-time audio/video, Bluetooth, background sync quan trọng, high-frequency touch, deep platform navigation hoặc secure offline records thường cần native hoặc cross-platform framework có native integration mạnh. WebView vẫn có thể là một phần nhỏ của app, không nhất thiết là app architecture toàn bộ.

## 10. So sánh mô hình render và native integration

| Tiêu chí | Native UI | Flutter | React Native | KMP + native UI | Compose Multiplatform | WebView/PWA |
|---|---|---|---|---|---|---|
| UI renderer | SwiftUI/UIKit, Compose/Views | Flutter engine custom render | Fabric host-native components | Native renderer mỗi OS | Compose shared renderer | Browser DOM engine |
| UI consistency | Cần đồng bộ hai codebases | Cao nếu dùng shared UI | Cao về logic, host behavior có khác | Visual có thể khác theo OS | Cao với shared components | Cao theo web CSS, browser differences |
| Native controls | Trực tiếp | Platform views/plugins | Host components/native components | Trực tiếp | Interop/native views | Browser controls/bridge |
| Native API access | Trực tiếp | Plugins/channels/FFI | TurboModules/components | expect/actual/native adapters | KMP adapters/interop | Web APIs/JS bridge |
| Share business logic | Qua shared libs/contracts | Dart shared code | JS/TS shared code | Rất linh hoạt | KMP common code | Web/backend code |
| Share UI | Không bắt buộc | Có | Có | Giữ native UI | Có | Có web UI |
| OS look & feel | Dễ kiểm soát theo OS | Chủ động tái tạo | Host controls hỗ trợ nhiều | Native | Cần design/interoperability | Browser/web conventions |
| Platform lifecycle | Native trực tiếp | Embedder + plugins | Native shell + RN runtime | Native shell | Native shell + Compose runtime | WebView/browser + shell |
| Toolchains | Xcode + Android SDK | Flutter + Xcode + Android SDK | Node/Metro + Xcode + Android SDK | Gradle/Kotlin + Xcode | Gradle/Kotlin + Xcode | Web toolchain + wrapper |
| Rủi ro chính | Duplicate implementations | Plugin/platform-view limits | Native module/version compatibility | Swift interop/library support | UI interop/platform maturity | JS bridge/security/browser limits |

**Không có hàng nào tự chứng minh framework nhanh hơn.** Hiệu năng phụ thuộc screen complexity, state updates, image pipeline, GPU, host view composition, native modules và thiết bị. Dùng benchmark cùng workload, same hardware/OS, release build và measurement definitions.

## 11. Native integration boundary: hợp đồng trước khi viết adapter

### 11.1. Thiết kế interface theo capability

Không để shared domain trực tiếp gọi CameraX hoặc AVFoundation. Tạo capability contract có ý nghĩa sản phẩm:

~~~kotlin
interface PhotoCapture {
    suspend fun capture(request: CaptureRequest): CaptureResult
}

data class CaptureRequest(
    val maxWidth: Int,
    val maxHeight: Int,
    val includeLocation: Boolean
)

sealed interface CaptureResult {
    data class Saved(val localUri: String) : CaptureResult
    data object Cancelled : CaptureResult
    data class PermissionDenied(val canAskAgain: Boolean) : CaptureResult
    data class Failed(val reason: CaptureFailure) : CaptureResult
}
~~~

Đây là domain contract minh họa. Production contract cần quyết định ownership file, encryption, EXIF stripping, temporary file cleanup, lifecycle cancellation và permission semantics. Tránh trả raw native handles qua shared API nếu không có ownership rules.

### 11.2. Một capability có thể có implementation khác nhau

- Android capture: CameraX/Camera2, runtime permissions, URI/file provider, lifecycle owner.
- iOS capture: AVFoundation, authorization states, AVCaptureSession, scene/app lifecycle, photo library policy.
- UI có thể shared, nhưng permission explanation, settings recovery và system picker có thể platform-specific.
- Use case nhận kết quả có kiểu thống nhất, không giả hai platform trả cùng metadata/quality/format.

### 11.3. Native module phải có contract

Một adapter cần ghi:
- Input/output types và version;
- Thread/queue/dispatcher và callback semantics;
- Cancellation, timeout và process lifecycle;
- Permission denied/revoked/limited states;
- File/data ownership, cleanup và encryption;
- Error mapping và retryability;
- OS minimum/maximum support;
- Build/linking/entitlement requirements;
- Automated tests và manual device matrix;
- Maintainer, version support và deprecation policy.

### 11.4. Không để native module thành business logic thứ hai

Adapter nên chuyển API/platform semantics sang contract, không tự tính giá, quyết định trạng thái phiếu hay retry sync theo policy riêng. Nếu native code và shared layer đều quyết định “đã đồng bộ”, hai nền tảng sẽ drift. Giữ business rules ở một nơi có ownership rõ, còn native adapter quản lý API lifecycle.

## 12. Plugin, SDK và thư viện: chi phí nằm ở vòng đời phụ thuộc

### 12.1. “Có plugin” chưa đủ để chọn framework

Một plugin camera có thể chỉ mở system picker, trong khi sản phẩm cần live preview, manual focus, torch, frame analysis và lifecycle recovery. Một plugin Bluetooth có thể chỉ scan/connect cơ bản, không hỗ trợ background reconnect, bonding edge cases hoặc manufacturer-specific behavior. Đánh giá **API coverage theo use cases**, không dựa tên package hoặc số downloads.

### 12.2. Plugin due diligence

| Câu hỏi | Bằng chứng cần xem |
|---|---|
| Có support Android/iOS đúng phiên bản? | Platform/OS compatibility matrix |
| New Architecture compatible? | Fabric/TurboModule support hoặc interop plan |
| Native code cập nhật? | Release cadence, changelog, commits |
| Có người bảo trì? | Maintainers, issue response, support policy |
| Permissions có đúng? | Manifest/Info.plist/entitlements/runtime flow |
| Có background behavior? | Doze/BGTaskScheduler tests |
| Có privacy/data egress? | Network behavior, SDK disclosure, privacy manifest |
| Có license/security concerns? | License, CVEs, dependency provenance |
| Có fallback? | Adapter abstraction, native implementation option |
| Có exit path? | Migration plan, replacement strategy |

### 12.3. Third-party plugin là một dependency có lifecycle

Framework update có thể thay APIs; plugin có thể chậm hỗ trợ target SDK, Xcode, Kotlin, Gradle, iOS privacy manifest hoặc New Architecture. Đội phải sở hữu dependency matrix và upgrade cadence. Không để plugin quan trọng cho auth/camera/sync là một package không ai trong tổ chức hiểu.

### 12.4. Fork plugin là cam kết dài hạn

Fork giúp vá tạm nhưng tạo trách nhiệm theo dõi upstream security fixes, API changes và merge conflicts. Trước khi fork, xác định owner, upstream strategy, tests, release tags và điều kiện bỏ fork. Đừng xem fork là miễn phí chỉ vì lần đầu sửa vài dòng.

### 12.5. Platform API coverage nên được đo theo capability

Tạo catalog capability: **camera, media picker, biometric, secure storage, BLE, NFC, location, push, app links, background tasks, share sheet, file provider, accessibility, widgets/extensions**. Mỗi capability ghi native API, shared abstraction, platform differences, plugin version, permissions, test evidence và owner.

## 13. Lifecycle: shared runtime không thay lifecycle của Android/iOS

### 13.1. Android lifecycle và process death

Android Activity có callbacks như onCreate/onStart/onResume/onPause/onStop/onDestroy, nhưng process có thể bị OS kill khi app ở background mà không gọi onDestroy. Task stack, Activity recreation, configuration changes và saved state ảnh hưởng UI. Framework cross-platform vẫn phải host trong Activity/Application và khôi phục state đúng.

### 13.2. iOS application và scene lifecycle

iOS quản lý app/scene states như foreground active, inactive, background và suspended. Scene-based apps nhận callbacks theo scene; app có thể bị terminate khi background. Background execution được giới hạn và chỉ một số modes/tasks được phép. Một shared state machine không thể yêu cầu OS tiếp tục chạy vô hạn.

### 13.3. Framework runtime và host lifecycle

| Framework | Host integration | Điều cần xác minh |
|---|---|---|
| Native | Activity/Application, AppDelegate/SceneDelegate | Native callbacks và restoration |
| Flutter | FlutterActivity/FlutterViewController/engine | Engine attach/detach, state restoration, plugin callbacks |
| React Native | Native Activity/AppDelegate + React host/surface | React instance/surface lifecycle, native events |
| KMP + native UI | Native app shell gọi shared module | Coroutine scope, cancellation, native UI lifecycle |
| Compose Multiplatform | Activity/ComposeUIViewController | Compose runtime dispose/restore, UIKit scene |
| WebView | Activity/UIViewController + WebView process | Web content process termination, navigation/session |

### 13.4. Không gắn công việc dài vào screen lifecycle

Nếu sync chạy trong composable/View/ViewController scope, điều hướng ra khỏi màn hình có thể cancel hoặc leak task sai cách. Tách:
- UI state theo lifecycle;
- use-case operation có cancellation policy;
- persistent outbox/background scheduler;
- server ACK/reconciliation;
- user-visible pending state.

Android có WorkManager/foreground services theo policy; iOS có BGTaskScheduler/background modes và scheduling constraints. Không framework nào có thể bảo đảm một background task chạy đúng phút đã hẹn.

### 13.5. Process restart và runtime recreation

Test cold start, warm resume, process kill, scene reconnect, configuration change, memory pressure, app upgrade và account switch. Persist **domain state cần phục hồi**; không persist native view objects, Activity, UIViewController, CameraSession hoặc stale callback references. Shared UI framework không tự giải quyết ownership.

### 13.6. Lifecycle ownership rule

Mỗi long-lived capability phải có owner rõ: app scope, scene scope, screen scope, service scope hay platform scheduler. Khi owner kết thúc, listener/camera session/Bluetooth scan/channel subscription phải release hoặc chuyển giao có kiểm soát. Không để Dart isolate, JS runtime, Kotlin coroutine và native callback cùng nghĩ mình sở hữu một session.

## 14. Performance: đo render pipeline thay vì tranh luận framework

### 14.1. Frame budget

Ở 60 Hz, một frame có khoảng **16,67 ms**; ở 120 Hz, khoảng **8,33 ms**. Đây là tổng thời gian frame cadence, không phải ngân sách riêng cho business logic. Layout, image decode, main/UI thread, GPU/raster, synchronization và platform composition đều cạnh tranh. Một thao tác có thể mượt ở 60 Hz nhưng jank ở 120 Hz.

### 14.2. Các vùng bottleneck

- **CPU/UI thread:** layout, text, event handling, native view hierarchy.
- **JS/Dart/Kotlin runtime:** state calculation, serialization, allocations, garbage collection.
- **Raster/GPU:** shaders, overdraw, texture upload, complex compositing.
- **Native interop:** channel serialization, JNI/JSI/ObjC calls, platform view sync.
- **I/O:** local database, file decode, network, camera pipeline.
- **Memory pressure:** image cache, multiple UI runtimes, WebView process, native buffers.

Không đo một frame time rồi kết luận engine là nguyên nhân. Dùng profiler/traces theo từng pipeline.

### 14.3. React Native không tự nhanh chỉ vì có JSI

JSI loại bỏ một số chi phí của legacy asynchronous bridge và mở khả năng tương tác trực tiếp với native/C++ objects. Nhưng nếu component render lại quá nhiều, list keys sai, JS thread tính toán nặng hoặc native main thread bị block, app vẫn lag. New Architecture không tự sửa kiến trúc state hoặc tối ưu mọi app.

### 14.4. Flutter không tự mượt chỉ vì custom renderer

Flutter có thể kiểm soát scene/render pipeline, nhưng expensive build/layout, image decode, shader compilation, platform views hoặc native plugin blocking vẫn gây jank. Build method cần nhanh và không side effects; profile release build trên thiết bị target. Renderer/graphics backend khác nhau theo platform/version.

### 14.5. Native UI không miễn phí performance

Native view hierarchy phức tạp, nested scrolling, text layout, image loading, main-thread work hoặc compositing cũng có thể chậm. So sánh native và cross-platform phải dùng **cùng workload, device, OS, data, build mode và measurement**.

### 14.6. Benchmark có kiểm soát

Một benchmark nên ghi:
- Device model/class, RAM, SoC, refresh rate;
- OS version, thermal/battery state, power mode;
- Debug/profile/release build và compiler flags;
- Cold/warm launch, cache state, data volume;
- Workload: list size, image sizes, animation, native calls;
- Startup p50/p95, frame/jank, memory peak, CPU/GPU, energy;
- Error rates, crash/hang, test repetitions và confidence;
- Framework/plugin/native module versions.

Không lấy một video animation đẹp làm benchmark; không so emulator của framework A với iPhone thật của framework B.

### 14.7. Native interop performance

Method channels thường phù hợp request/response hoặc events có payload vừa phải; không nên chuyển camera frame, audio sample hoặc large binary payload từng message nếu có native pipeline/texture/FFI phù hợp hơn. React Native JSI cũng không loại bỏ chi phí ownership, copy, synchronization và native API. Shared module call nhanh không bảo đảm camera/render pipeline nhanh.

## 15. UX và accessibility: consistency không có nghĩa ép hai OS giống nhau

### 15.1. Shared design system, platform adaptation

Dùng chung color/spacing/type scale, validation rules và content hierarchy; cho phép navigation, back gesture, menus, system pickers, dialogs và control behavior tuân platform conventions. Một design token có thể map sang Dynamic Type trên iOS và font scaling trên Android theo cách khác nhau.

### 15.2. Keyboard và text input

Test:
- iOS keyboard safe area, return key, text selection, dictation;
- Android IME actions, back-to-hide, resize/pan behavior;
- Numeric/date/decimal locale formats;
- Autofill/password managers;
- Multiline input, paste, long text, emoji/IME composition;
- Focus restoration sau dialog, navigation và app resume.

Một framework shared input component không bảo đảm semantics giống nhau ở mọi OS version/keyboard.

### 15.3. Accessibility semantics

Native accessibility tree/semantics phải expose label, role, value, hint, actions, focus order và state. Flutter có semantics tree; React Native maps accessibility props to host components; Compose có semantics; SwiftUI/UIKit có accessibility APIs. Test VoiceOver, TalkBack, Switch Control/keyboard access và font scaling. Screenshot test không thay accessibility test.

### 15.4. Dynamic Type và font scaling

Không khóa chiều cao control theo một font size. Text dài, localization, bold text, display zoom và font scaling có thể làm layout tràn. Test font lớn nhất được hỗ trợ, landscape, split screen/tablet và narrow device. Shared design system cần responsive constraints, không hardcode pixel.

### 15.5. Gestures và navigation

iOS back swipe, tab/navigation conventions, modal sheet và safe areas có thể khác Android system back, predictive back, edge-to-edge, navigation bar và system bars. Nếu custom renderer vẽ mọi thứ, phải tự đảm bảo gesture không xung đột OS edge gestures. Nếu host-native renderer, vẫn cần kiểm library wrappers.

### 15.6. Localization, RTL và platform resources

Test date/time/number/currency, calendar differences, 12/24-hour, right-to-left, pluralization, dynamic strings, font fallback và text expansion. Không build locale-specific strings bằng nối chuỗi; không assume glyphs có cùng metrics giữa font stacks Android/iOS.

### 15.7. Hành vi hệ thống là một phần UX

Share sheet, document picker, photo picker, permission prompt, notification settings, biometric sheet và system navigation thường có semantics riêng. Dùng native APIs nơi hệ thống sở hữu interaction, kể cả khi phần còn lại của màn hình shared.

## 16. Permissions và hardware: abstraction phải giữ đủ semantics

### 16.1. Permission không phải Boolean đơn giản

Permission có thể là not requested, granted, denied, denied permanently/needs settings, limited access, restricted, provisional hoặc revoked. Android/iOS có semantics khác nhau theo permission và OS version. Shared contract nên trả **state + capability + recovery action**, không chỉ true/false.

### 16.2. Camera/media

Android có CameraX/Camera2, Photo Picker và runtime permission flows; iOS có AVFoundation, Photos picker/limited library access và usage descriptions. Test camera in-use conflicts, app background/foreground, permission revoked trong Settings, interrupted capture, storage full, orientation, EXIF/metadata và file ownership.

### 16.3. Bluetooth/NFC/location

- Bluetooth scanning/connecting và background behavior thay theo OS permission/version;
- NFC availability/capabilities khác giữa thiết bị và use case;
- Location foreground/background, approximate/precise, one-time permission và system restrictions;
- Hardware capability có thể absent dù framework API compile thành công.

Adapter phải query capability/runtime state và trả unsupported/denied rõ ràng; không assume mọi điện thoại có cùng sensor.

### 16.4. Notifications và app extensions

Push notification registration, notification permission, notification actions, widgets, shortcuts, app intents và extensions cần native configuration/signing. Shared UI không tự tạo extension target hay xử lý notification delivery khi app bị suspend.

### 16.5. Biometrics và secure storage

Dùng Android Keystore/BiometricPrompt và iOS Keychain/LocalAuthentication theo native policy. Không tự lưu token trong shared preferences/UserDefaults plaintext chỉ vì abstraction tiện. Contract cần account binding, key invalidation, device lock, biometric enrollment changes và recovery semantics.

### 16.6. Capability contract

~~~kotlin
sealed interface CapabilityState {
    data object Available : CapabilityState
    data object Unsupported : CapabilityState
    data object PermissionRequired : CapabilityState
    data object PermissionDenied : CapabilityState
    data object Restricted : CapabilityState
    data class TemporarilyUnavailable(val reason: String) : CapabilityState
}
~~~

Đây là mô hình minh họa; production code nên dùng reason codes allowlisted, không nhét raw native exception/permission content vào analytics. UI quyết định giải thích/CTA theo platform.

## 17. Offline storage và background work: đừng để framework che mất tính toàn vẹn

### 17.1. Chia sẻ sync policy, giữ native persistence nếu phù hợp

FieldNotes có thể dùng shared domain state machine cho sync nhưng native database adapters cho Android/iOS. Hoặc KMP shared database layer nếu driver/library maturity và performance phù hợp. Chọn dựa transaction semantics, migrations, encryption, file attachments, background integration và tests — không chỉ “cùng viết SQL”.

### 17.2. Outbox contract

~~~mermaid
stateDiagram-v2
    [*] --> LOCAL_EDIT
    LOCAL_EDIT --> LOCAL_COMMITTED: transaction succeeds
    LOCAL_COMMITTED --> PENDING_SYNC: outbox persisted
    PENDING_SYNC --> DEFERRED_OFFLINE: no network / OS delay
    DEFERRED_OFFLINE --> PENDING_SYNC: eligible retry
    PENDING_SYNC --> SERVER_ACKED: server confirms mutation
    PENDING_SYNC --> RETRYABLE_FAILURE: transient error
    RETRYABLE_FAILURE --> PENDING_SYNC: backoff / next worker
    PENDING_SYNC --> TERMINAL_FAILURE: permanent rejection
    SERVER_ACKED --> [*]
~~~

### 17.3. Queued không phải synced

UI phải phân biệt **Saved on device**, **Waiting to sync**, **Synced** và **Needs attention**. Nếu app hiển thị synced khi chỉ lưu outbox, người dùng có thể xóa local content và mất dữ liệu. Shared framework không thay đổi server ACK semantics.

### 17.4. Background scheduler khác nhau

Android WorkManager có constraints, backoff, unique work và OS scheduling; iOS BGTaskScheduler/background modes được OS cấp cơ hội chạy theo policy và điều kiện. Không đảm bảo chính xác thời gian, không chạy vô hạn, có thể bị trì hoãn/killed. Tác vụ quan trọng phải resumable/idempotent, có state persisted và foreground user recovery.

### 17.5. Coroutine/Future/Promise không phải persistent job

Một Kotlin coroutine, Dart Future hay JS Promise không tồn tại qua process death chỉ vì code dùng shared abstraction. Scheduler native phải khởi tạo work bền vững và gọi shared use case khi OS cho chạy. Khi process restart, restore từ database, không dựa callback còn trong RAM.

### 17.6. File attachments và cache ownership

Camera file, thumbnail, downloaded attachments và temporary paths có lifecycle riêng. Contract xác định ai xóa file, khi nào upload ACK, encryption at rest, backup policy, URI grants và account switch cleanup. Không chuyển raw filesystem path qua JS/Dart/shared module rồi assume path ổn định trên mọi OS.

### 17.7. Offline + account switch là security boundary

Khi USER-A logout và USER-B login, cache, thumbnails, DB rows, pending operations và key references phải scope đúng account/tenant. Shared repository có thể giảm code duplicate nhưng không tự đảm bảo isolation; native secure storage và backend ACL vẫn cần kiểm.

## 18. Security và privacy ở ranh giới cross-platform

### 18.1. Attack surface tăng ở bridge

Platform channel, JS bridge, native modules, FFI, plugin registries và WebView JavaScript interfaces đều là trust boundaries. Validate input, allowlist methods, bound payload size, enforce auth/authorization và không expose arbitrary file/URL/native command APIs.

### 18.2. Không tin dữ liệu từ UI/runtime

UI có thể gửi resource ID, tenant ID hoặc permission flag đã bị sửa. Backend phải xác minh quyền theo authenticated principal. Client-side shared validation cải thiện UX nhưng không thay server authorization. Native module cũng không được bypass backend policy.

### 18.3. Secret management

Tokens, encryption keys và refresh credentials thuộc secure storage/native auth architecture. Không embed secrets trong Dart/JS bundle, shared Kotlin constants, source maps hoặc remote config. Không log raw native exceptions có Authorization headers, file paths hoặc personal data.

### 18.4. Dependency supply chain

Framework/plugin dependency có quyền truy cập native code và data. Lock versions, review transitive dependencies, verify provenance/signatures where available, scan vulnerabilities, review licenses và có upgrade owner. Plugin update có thể thay permission manifest, privacy manifest hoặc entitlements.

### 18.5. Privacy disclosure theo actual data flow

Rà Apple App Privacy details, PrivacyInfo.xcprivacy và Google Play Data safety theo dữ liệu app/SDK thật thu và gửi. Một shared analytics wrapper không chứng minh SDK không auto-collect. Kiểm egress trên Android/iOS, consent behavior, retention và third-party processors.

### 18.6. WebView-specific protections

Restrict allowed origins/navigation, disable unnecessary file access, validate JS bridge callers, avoid mixed content, sanitize HTML/URLs, handle external intents safely và separate cookies/session according to policy. Không cho arbitrary remote page gọi native APIs chỉ vì nằm trong WebView của app.

### 18.7. Supply chain không dừng ở framework core

Một app Flutter/React Native/KMP còn dùng image picker, camera, maps, auth, database, analytics và crash SDK. Chất lượng kiến trúc bị giới hạn bởi critical dependency yếu nhất. Lập inventory và plan thay thế trước khi package bị abandon.

## 19. Kiểm thử cross-platform: một test suite chung không đủ

### 19.1. Các lớp test

- **Common/domain unit tests:** validation, state machines, sync rules.
- **Platform adapter unit tests:** permission mapping, native error mapping, file handling.
- **Renderer/component tests:** layout/state semantics, accessibility labels.
- **Integration tests:** DB/API/native SDK/bridge.
- **End-to-end device tests:** lifecycle, camera, keyboard, background, app switching.
- **Performance tests:** startup, frame, memory, energy, large data.
- **Release tests:** signing, entitlements, store metadata, crash symbols, app upgrade/migration.

### 19.2. Test cùng behavior, không bắt buộc cùng pixels

Một shared form có thể render khác nhẹ để tuân platform conventions. Test **outcome and semantics**: required validation, focus, keyboard action, screen reader label, save result. Screenshot pixel equality có thể gây false failures nếu fonts, system bars hoặc OS styles khác nhau.

### 19.3. Platform matrix

| Trục | Android | iOS |
|---|---|---|
| OS | API levels hỗ trợ | iOS deployment range |
| Device | Low/mid/high RAM, tablet, foldable | Older/newer devices, iPad |
| Lifecycle | Activity recreation/process kill | Scene reconnect/background termination |
| Input | IME, predictive back, keyboard | Keyboard, safe area, gestures |
| Permissions | Runtime/one-time/revoke | Limited/provisional/revoke |
| Background | WorkManager/Doze/foreground policy | BGTaskScheduler/background modes |
| Storage | Room/files/Keystore | Core Data/SwiftData/files/Keychain |
| Hardware | CameraX/Bluetooth/NFC | AVFoundation/CoreBluetooth/NFC |
| Accessibility | TalkBack/font scale | VoiceOver/Dynamic Type |
| Release | AAB/signing/Play track | IPA/entitlements/TestFlight/App Store |

### 19.4. Test platform interop riêng

Nếu app có Flutter PlatformView, React Native Fabric component, CMP embedded UIKit view hoặc WebView bridge, tạo tests cho **focus, gestures, z-order, accessibility, lifecycle disposal, memory, scroll nesting và event ordering**. Các lỗi interop thường không xuất hiện trong common unit tests.

### 19.5. Test process death và recovery

- Kill process trong lúc camera session mở;
- App background khi native callback đang chờ;
- Revoke permission khi app không chạy;
- OS terminate WebView/JS/Dart runtime;
- Kill sau local commit nhưng trước sync;
- Resume khi account đã đổi;
- Restore app sau upgrade/migration;
- Native plugin trả callback sau screen dispose.

Expected behavior phải có fallback/resume semantics, không crash hoặc duplicate mutation.

### 19.6. Benchmark release builds

Debug build/hot reload không đại diện production. Profile AOT/release build, real devices, cold/warm cache, low network và long sessions. Thu p50/p95, frame/jank, memory peak, CPU/GPU, battery, startup, crash/hang và data integrity; ghi tool/version và environment.

## 20. Build, CI/CD và phát hành: cross-platform vẫn có hai toolchains

### 20.1. Android và iOS build graph

Flutter/React Native/KMP/CMP không xóa native build:
- Android dùng Gradle, Android Gradle Plugin, SDK/NDK nếu cần, AAB signing và Play tracks;
- iOS dùng Xcode, Swift/Objective-C compilation, CocoaPods/SPM tùy dependency, provisioning profiles, entitlements, signing và App Store Connect;
- React Native còn Node/Metro/Codegen/Hermes dependencies;
- Flutter có Dart/Flutter SDK, engine/artifact cache và plugin registration;
- KMP/CMP có Kotlin Gradle plugin, Kotlin/Native, framework export và Xcode integration;
- WebView cần web bundling, asset versioning, browser compatibility và native shell signing.

### 20.2. Reproducible builds

Lock framework/plugin versions, package lockfiles, Gradle wrapper, Xcode/toolchain version, Ruby/Bundler/CocoaPods nếu dùng, Kotlin/Dart/Node versions và build scripts. Pin native SDK dependencies; không dựa vào latest unpinned package trên CI. Record commit, build number, artifact digest và generated code artifacts.

### 20.3. macOS/iOS CI requirement

Build/sign/release iOS target cần môi trường macOS với Xcode. KMP development trên Windows/Linux có thể xử lý shared/common code, nhưng full iOS build, simulator/device testing và signing cần macOS/Xcode. Chi phí runner, signing secrets, provisioning renewal và device farm phải tính trong TCO.

### 20.4. Plugin registration và generated code

Flutter plugin registrant, React Native Codegen/TurboModule/Fabric components, KMP framework export và CocoaPods integration đều có build-time generation/linking. CI cần clean build để phát hiện stale generated artifacts, platform-specific compile errors và plugin registration drift.

### 20.5. Release identity và staged testing

Một cross-platform commit tạo hai binaries có version/build IDs riêng. Test Android AAB và iOS IPA **độc lập**, bao gồm native permissions, entitlements, crash symbols, app links, push, background tasks và store metadata. Shared source commit không chứng minh binary parity hoặc cùng behavior.

### 20.6. Upgrade policy

Lập lịch framework/plugin upgrades; test OS betas/major updates, dependency breaking changes, migration notes và rollback compatibility. Không trì hoãn nâng toolchain tới lúc Apple/Google bắt buộc target SDK/Xcode mới, vì cross-platform plugin graph có thể cần nhiều vòng nâng cấp.

## 21. Hybrid và gradual adoption: chuyển đổi theo boundary

### 21.1. Không cần rewrite toàn bộ app

Một native app có thể nhúng Flutter module, React Native surface hoặc Compose Multiplatform screen; KMP module có thể được thêm vào app Android/iOS hiện có. Đây là các cách **gradual adoption**: bắt đầu từ một module có contract rõ, đo hiệu quả, sau đó mở rộng nếu có lợi.

### 21.2. Chọn một vertical slice

Ví dụ FieldNotes bắt đầu bằng shared validation/sync policy:
1. Tạo domain module không phụ thuộc Android/iOS UI.
2. Viết common unit tests và contract tests.
3. Tích hợp vào Android app, giữ Compose/Views.
4. Tích hợp vào iOS app, giữ SwiftUI/UIKit.
5. So kết quả nghiệp vụ và sync semantics.
6. Đo build time, interop cost và developer experience.
7. Chỉ sau đó cân nhắc shared UI.

Một vertical slice nên có end-to-end outcome và platform adapter thực, không chỉ một demo “Hello World”.

### 21.3. Hybrid cần navigation ownership

Nếu native shell có navigation và embedded framework cũng có navigation, define:
- Ai sở hữu root stack;
- Ai xử lý deep links/back gestures;
- Ai hiển thị system dialogs;
- Ai restore state sau process death;
- Ai sở hữu status bar/safe area/orientation;
- Cách chuyển auth/session state;
- Cách giải phóng engine/surface khi đóng screen.

Không để hai navigation stacks cùng nghĩ mình là root.

### 21.4. Shared state không nên nhân đôi

Nếu native app giữ một account session, Flutter module lại giữ một session cache và WebView giữ cookie riêng, account switch có thể không đồng bộ. Chọn source of truth cho auth, tenant, local database, feature flags và outbox; adapters chuyển typed events, không copy toàn bộ secrets vào từng runtime.

### 21.5. Module boundary và ownership

Mỗi module cần owner, API/version contract, lifecycle, build integration, error semantics và test matrix. Một module cross-platform không được tạo ra “team khác chịu trách nhiệm” cho mọi lỗi native. Ownership phải bao gồm incident triage và upgrade.

### 21.6. Khi nào nên dừng migration

Dừng mở rộng shared layer nếu:
- Native integration cost lớn hơn code reuse;
- Platform-specific conditionals chiếm phần lớn UI;
- Accessibility/UX/performance regression khó khắc phục;
- Plugin dependencies không có maintainer/support;
- Build/debug time hoặc release coupling tăng đáng kể;
- Team không thể duy trì native skills cần thiết.

Không sunk-cost vào một framework chỉ vì đã viết một nửa app.

## 22. Khung quyết định: bắt đầu từ yêu cầu và risk

### 22.1. Xác định workload trước

Liệt kê screens và capabilities:
- CRUD/forms/dashboard/content;
- Camera/video/audio/AR;
- Bluetooth/NFC/location;
- Offline database, file attachments và sync;
- Background scheduling;
- Widgets/extensions/share sheet/deep links;
- Biometric/payment/secure storage;
- Accessibility, localization và platform-specific UX;
- Device classes, OS support và performance targets.

Ước lượng **tần suất, criticality và failure impact** cho mỗi capability, không chỉ đánh dấu có/không.

### 22.2. Phân loại yêu cầu

| Nhóm | Câu hỏi | Ảnh hưởng quyết định |
|---|---|---|
| UI fidelity | Có cần controls/gestures đúng OS? | Native/host components |
| Visual consistency | Cần cùng pixel/layout giữa OS? | Shared UI/custom renderer |
| Native APIs | Có hardware/API sâu, ít plugin? | Native adapters/team skills |
| Offline integrity | Data loss có critical? | Storage/outbox ownership |
| Background | Có tác vụ bị OS giới hạn? | Native scheduler integration |
| Accessibility | Có yêu cầu WCAG/platform assistive? | Native semantics/testing |
| Performance | Real-time frames/low latency? | Native/FFI/engine benchmark |
| Team | Có kỹ năng Kotlin/Swift/Dart/TS? | TCO và delivery risk |
| Ecosystem | Plugins/library đủ maturity? | Maintenance risk |
| Migration | Existing native codebase? | KMP/hybrid incremental |

### 22.3. Scoring có trọng số

Chọn tiêu chí, gán trọng số tổng 100 và chấm mỗi phương án từ **1 (rất yếu) đến 5 (rất phù hợp)**. Điểm quy đổi:

\[
\text{Score}=\frac{\sum_i w_i s_i}{5\sum_i w_i}\times100\%.
\]

Scoring giúp làm rõ giả định, không phải kết quả khoa học khách quan. Điểm phải đi kèm **must-have gates**; một phương án điểm cao nhưng không đáp ứng security/background/Accessibility P0 bị loại.

### 22.4. Bảng scorecard template

| Tiêu chí | Weight | Native | Flutter | React Native | KMP + native UI | CMP |
|---|---:|---:|---:|---:|---:|---:|
| Native behavior/hardware |  |  |  |  |  |  |
| UI fidelity/consistency |  |  |  |  |  |  |
| Offline/data integrity |  |  |  |  |  |  |
| Performance/accessibility |  |  |  |  |  |  |
| Team skills/delivery |  |  |  |  |  |  |
| Plugin/library maturity |  |  |  |  |  |  |
| Long-term TCO |  |  |  |  |  |  |
| **Weighted score** | **100** |  |  |  |  |  |

WebView/PWA có thể thêm cột nếu nội dung/web workload là trọng tâm. Không nên cố so mọi giải pháp trong mọi sản phẩm.

### 22.5. Must-have gates trước scoring

Một phương án không qua gate sẽ không được chọn dù score tổng cao:
- Camera/biometric/security policy đáp ứng;
- Background execution có cách hoạt động theo OS;
- Offline data durability và tenant isolation;
- Accessibility requirements;
- OS minimum/target support;
- Build/sign/release pipeline khả thi;
- Critical plugin/API có owner và test;
- Team có thể xử lý production incidents.

### 22.6. Proof of concept có câu hỏi cụ thể

POC nên kiểm 1–2 vertical slices rủi ro cao:
- Camera capture + lifecycle interruption;
- Offline DB save + process kill + sync ACK;
- Native view embedded + keyboard/accessibility;
- Bluetooth scan/connection/background behavior;
- Login/biometric/account switch;
- Build/sign/TestFlight/Play internal distribution.

Đặt success criteria trước khi bắt đầu. Một prototype UI không có camera/offline integration không đủ để chọn architecture cho FieldNotes.

## 23. TCO và năng lực đội ngũ: code reuse không phải toàn bộ chi phí

### 23.1. Chi phí ban đầu và chi phí duy trì

TCO nên tính:
- Framework learning/migration;
- Native adapter/plugin implementation;
- Shared domain/UI design;
- Android/iOS CI runners, signing và store release;
- Test devices/device farms;
- Plugin upgrades, security fixes và dependency audits;
- OS major updates, accessibility and policy changes;
- Debugging crash/native interop;
- Hiring, retention và on-call;
- Exit/migration cost.

### 23.2. Một công thức planning

\[
TCO_{3y}=C_{build}+C_{native\ adapters}+C_{CI}+C_{QA}
+C_{upgrades}+C_{operations}+C_{migration\ risk}.
\]

Đây là cấu trúc ước lượng, không phải công thức kế toán chuẩn. Cần đưa effort, loaded labor cost, vendor/tool costs, uncertainty và probability/impact của risk vào model.

### 23.3. Team topology

Một team TypeScript mạnh có thể ship React Native nhanh, nhưng cần native Android/iOS reviewers cho modules, lifecycle và release. Một team Kotlin mạnh có thể dùng KMP để chia sẻ logic, nhưng iOS app vẫn cần Swift/Xcode competence. Một team Flutter mạnh vẫn cần Kotlin/Swift cho plugin/hardware/OS integration.

### 23.4. Ownership không thể “outsourcing” cho plugin

Critical plugin phải có người hiểu source/behavior và khả năng debug. Nếu vendor/community ngừng hỗ trợ, tổ chức cần quyết định fork, replace hoặc bỏ capability. Không ghi “plugin handles camera” vào architecture diagram mà thiếu dependency owner.

### 23.5. Release cadence và feature parity

Nếu Android release hàng tuần và iOS mỗi hai tuần, shared UI/logic vẫn có thể bị lệch version/flag. Thiết kế backend compatibility, versioned API contracts, rollout gates và feature flags. Không giả một shared repo đồng nghĩa hai store binaries cùng đến user cùng thời điểm.

### 23.6. Skill concentration risk

Nếu một người duy nhất hiểu native camera plugin và mọi release phải chờ họ, architecture có bus-factor thấp. Tài liệu hóa integration, pair reviews, integration tests và succession plan. TCO bao gồm rủi ro phụ thuộc cá nhân.

## 24. FieldNotes: ba kiến trúc có thể triển khai và ranh giới chia sẻ

### 24.1. Phương án A — native UI hai platform + shared domain logic

- Android: Kotlin, Jetpack Compose/Views, CameraX, WorkManager, Room/Keystore.
- iOS: Swift, SwiftUI/UIKit, AVFoundation, BGTaskScheduler, native DB/Keychain.
- Shared: KMP domain, validation, sync state machine, API models, business policies.
- Native adapters: camera, media, secure storage, notifications, background scheduling, file access.

**Lợi ích:** native control/lifecycle trực tiếp, shared business rules giảm drift. **Chi phí:** native UI và platform adapters vẫn cần hai implementations; Kotlin/Swift interop/build matrix phải được vận hành.

### 24.2. Phương án B — shared UI + native capability modules

Dùng Flutter hoặc React Native/CMP cho screens, navigation và UI state; camera/Bluetooth/secure storage/background work nằm sau native adapters/plugins. Shared application layer gọi capability interfaces.

**Lợi ích:** UI/feature iteration có thể thống nhất. **Chi phí:** plugin/bridge/platform-view performance, accessibility và lifecycle phải kiểm; team vẫn cần native code skills.

### 24.3. Phương án C — native shell + WebView cho content

Native app giữ login, offline data, camera và task flows; help center, policy pages hoặc content catalog render trong WebView. JS bridge chỉ expose allowlisted navigation/share actions.

**Lợi ích:** web content cập nhật nhanh, giảm duplication. **Chi phí:** session/cookie, accessibility, offline/cache, browser process và bridge security phải quản lý.

### 24.4. Chọn theo vertical slice, không theo tỷ lệ 100%

Một tổ chức có thể:
- Share validation/sync policy trước;
- Giữ native camera flow;
- Dùng shared UI cho dashboard/form nếu benchmark đạt;
- Dùng WebView cho knowledge base;
- Giữ native app extensions và system settings integration.

Đây không phải architecture thiếu quyết đoán; đó là cách chia sẻ code theo **rủi ro và giá trị**.

### 24.5. Architecture boundary minh họa

~~~mermaid
flowchart TD
    UIA["Android native UI"] --> USE["Shared use cases / domain"]
    UII["iOS native UI"] --> USE
    UISH["Optional shared UI screens"] --> USE
    USE --> REPO["Shared repository contract"]
    REPO --> DATAA["Android DB / outbox adapter"]
    REPO --> DATAI["iOS DB / outbox adapter"]
    USE --> CAP["Platform capability interfaces"]
    CAP --> CAPA["CameraX / WorkManager / Keystore"]
    CAP --> CAPI["AVFoundation / BGTaskScheduler / Keychain"]
    HELP["WebView help content"] --> BRIDGE["Allowlisted navigation bridge"]
~~~

Sơ đồ không khẳng định phải dùng KMP hoặc shared UI; nó nhấn mạnh **domain contract độc lập với UI runtime**.

## 25. Integration failure modes và cách xử lý

### 25.1. Platform callback tới sau khi screen đã dispose

Camera/Bluetooth/biometric callback có thể đến sau khi user rời màn. Cancel subscription, check lifecycle owner và correlate operation ID. Không update UI disposed hoặc giữ Activity/UIViewController trong singleton.

### 25.2. Native error mapping bị mất ngữ nghĩa

Nếu native permission denied, unsupported hardware, user cancelled và temporary OS busy đều map thành generic exception, shared UI không thể đưa recovery đúng. Tạo typed error codes, retryability và platform metadata vừa đủ. Không dùng raw exception string làm API contract.

### 25.3. Threading và reentrancy

Native callback có thể chạy trên main queue, background queue hoặc framework dispatcher khác. Define callback threading, marshal UI updates đúng nơi, avoid blocking main thread và bảo đảm one-shot completion. Test duplicate callbacks, cancellation race và app background transitions.

### 25.4. Memory ownership và large payload

Image buffers, camera frames, native view references và WebView resources có thể tạo retain cycles/leaks hoặc copy lớn qua bridge. Dùng file/URI/texture/stream phù hợp; define release/dispose/ownership. Không pass full-resolution bitmap qua serialized message nếu native file pipeline phù hợp hơn.

### 25.5. Version drift của plugin

Một plugin cập nhật API hoặc bỏ legacy architecture có thể làm một platform build fail. Pin versions, test clean build, review release notes và có fallback. Không cập nhật package production tự động mà thiếu platform regression tests.

### 25.6. Navigation và system UI tranh quyền

Embedded framework và native shell cùng đổi status bar, orientation, keyboard, modal và back stack sẽ tạo behavior khó đoán. Xác định một owner per concern, chuyển commands qua typed API và test modal/cold start/back gesture.

### 25.7. Accessibility tree bị đứt ở embedded view

Platform view/Compose/Flutter/WebView có thể expose semantics khác host. Kiểm screen reader traversal, focus, labels/actions, dynamic text, zoom và keyboard navigation xuyên ranh giới. Nếu không thể đạt accessibility requirement, thay integration model hoặc giữ màn native.

### 25.8. Runtime update/config không được kiểm chứng

Remote config/JS bundle/content update có thể đổi behavior mà không đổi native binary. Version schema, signature/trust, rollout, rollback, offline cache và audit. Không dùng dynamic code delivery để lách platform store policies; tuân quy định hiện hành của Apple/Google.

## 26. Ma trận 60 ca kiểm thử cho render, native integration và platform behavior

Đây là **test plan**, không phải bằng chứng đã chạy. Mỗi ca cần exact framework/runtime/plugin versions, Android/iOS build IDs, device/OS, initial lifecycle state, action, expected behavior, observed behavior, PASS/FAIL/BLOCKED/NOT_RUN và evidence. Với hardware/permission/security, dùng thiết bị và tài khoản thử được phê duyệt; không giả lập P0 trên production data.

### 26.1. Rendering, UI interoperability và performance — R01–R20

| ID | Tình huống | Kết quả cần xác minh |
|---|---|---|
| **R01** | Native SwiftUI screen + UIKit hosted controller | State, layout và lifecycle đúng |
| **R02** | Native Compose screen + legacy Android View | ComposeView/View interop không mất focus |
| **R03** | Flutter custom UI ở Android/iOS | Layout/typography/accessibility đúng trên hai target |
| **R04** | Flutter UiKitView/AndroidView embed native control | Gesture, z-order, semantics và disposal đúng |
| **R05** | Flutter platform view trong animation/scroll | Frame/jank và composition constraints đạt target |
| **R06** | React Native Fabric list + rapid state updates | Không duplicate/stale render, scroll mượt |
| **R07** | React Native host TextInput + native keyboard | Focus, selection, IME/return action đúng |
| **R08** | React Native TurboModule callback sau screen dispose | Không update stale UI/leak |
| **R09** | KMP shared domain + native Android/iOS UI | Same input produces same business result |
| **R10** | CMP embedded trong UIKit/SwiftUI | Focus, safe area, semantics và ownership đúng |
| **R11** | UIKit component embed trong CMP | Callback/layout/lifecycle đúng |
| **R12** | WebView content trong native shell | Origin, navigation, cookie/session và safe area đúng |
| **R13** | Large list/virtualization 10k items | Memory, scroll, dropped frames theo target |
| **R14** | Image gallery nhiều ảnh high resolution | Decode/cache/memory pressure không crash |
| **R15** | 60 Hz và 120 Hz display | Frame/jank theo refresh rate |
| **R16** | Font scaling/Dynamic Type tối đa | Không clip/ẩn action, accessible layout |
| **R17** | VoiceOver/TalkBack traversal qua embedded UI | Semantics/focus không bị đứt |
| **R18** | RTL và localization string expansion | Layout/text order đúng |
| **R19** | Dark mode, safe area, orientation, split screen | Platform adaptation đúng |
| **R20** | Release build cold startup + warm resume | Startup distribution/memory đo đúng build |

### 26.2. Native capabilities, lifecycle và offline — N01–N20

| ID | Tình huống | Kết quả cần xác minh |
|---|---|---|
| **N01** | Camera permission granted, capture success | Native adapter returns owned local asset |
| **N02** | Camera permission denied/revoked in Settings | Typed denied state + recovery UI |
| **N03** | Camera session interrupted by phone call/background | Session resumes/releases safely |
| **N04** | Photo picker limited library access on iOS | Only selected assets accessible |
| **N05** | Android Photo Picker URI/process restart | URI grants/persistence đúng policy |
| **N06** | Bluetooth unavailable/permission denied | Unsupported/denied states not generic success |
| **N07** | Bluetooth connection drops in background | Reconnect respects OS restrictions |
| **N08** | Biometric enrollment changes | Secure key invalidation/recovery correct |
| **N09** | Keychain/Keystore data across logout/account switch | No cross-account secret access |
| **N10** | Push notification arrives while app killed | Native shell routes safely after bootstrap |
| **N11** | Deep link cold launch to shared UI | Exactly one route after auth/lifecycle ready |
| **N12** | Android Activity recreation/process kill | Persisted domain state restored |
| **N13** | iOS scene disconnect/reconnect | Scene state and framework runtime reattach |
| **N14** | WorkManager job deferred by constraints | Pending state remains truthful |
| **N15** | BGTaskScheduler not granted execution yet | No assumption of exact run time |
| **N16** | Local DB save then process kill | Durable note survives relaunch |
| **N17** | Outbox retries 3 times before server ACK | One logical operation, idempotent server |
| **N18** | Account A logout then B login | DB/cache/thumbnail isolation |
| **N19** | Native callback returns after cancellation | No duplicate mutation or stale state |
| **N20** | Offline attachment upload after app upgrade | File/schema compatibility and ACK semantics |

### 26.3. Security, build/release, accessibility và maintenance — D01–D20

| ID | Tình huống | Kết quả cần xác minh |
|---|---|---|
| **D01** | Platform bridge receives oversized/untrusted payload | Bounded validation and safe rejection |
| **D02** | WebView opens untrusted origin with JS bridge | Block or restrict native capability access |
| **D03** | Native module receives forged tenant/resource ID | Backend authorization still enforced |
| **D04** | Crash exception includes token/note content | Sanitized before telemetry egress |
| **D05** | Optional analytics SDK disabled/consent denied | Core app workflow still functions |
| **D06** | Plugin New Architecture compatibility missing | Build gate blocks unsupported dependency |
| **D07** | Plugin update changes Info.plist/manifest permission | Review and privacy gate detects drift |
| **D08** | Clean Android Gradle build with generated code | Reproducible artifacts |
| **D09** | Clean iOS Xcode build with pods/framework | Correct signing and module linkage |
| **D10** | CI runner without macOS attempts iOS signing | Explicitly blocked; no false release success |
| **D11** | Release AAB/IPA digest differs from tested artifact | Release gate FAIL |
| **D12** | Android/iOS version and plugin matrix mismatch | Compatibility review catches mismatch |
| **D13** | OS major update changes system UI/permission behavior | Platform regression suite identifies changes |
| **D14** | Screen reader + large font + keyboard together | Usable, accessible flow |
| **D15** | Rapid navigation while native camera callback pending | Ownership/cancellation safe |
| **D16** | Multiple embedded runtimes open/close repeatedly | No leak/duplicate engine/session |
| **D17** | Shared UI and native shell both handle back navigation | One deterministic navigation owner |
| **D18** | Dependency security advisory on critical plugin | Patch/replace plan and owner exist |
| **D19** | Cross-platform build has native crash on one OS only | Platform-specific symbolication/triage |
| **D20** | Store release and feature flag rollout diverge | Actual build and exposure recorded separately |

**Tổng cộng 60 ca:** R01–R20, N01–N20, D01–D20. Từng ca cần chạy trên platform tương ứng; một test Android không chứng minh iOS behavior. Test plan không phải report PASS và không thay QA chuyên môn.

### 26.4. Evidence record mẫu

~~~text
TEST_ID                 : N16
FRAMEWORK                : KMP shared domain + native storage adapters
ANDROID_BUILD            : [exact AAB/build]
IOS_BUILD                : [exact IPA/build]
DEVICE_OS                : [model and OS version]
INITIAL_STATE            : note committed locally, sync pending
ACTION                   : force-stop/terminate, relaunch same account
EXPECTED                 : note durable; outbox still pending; no duplicate
OBSERVED_ANDROID         : [to fill]
OBSERVED_IOS             : [to fill]
STORAGE_EVIDENCE         : [restricted synthetic test reference]
STATUS                   : NOT_RUN
OWNER                    : mobile data reliability
~~~

### 26.5. P0 gate cho native integration

Nếu test N18 hoặc D03 cho thấy USER-B đọc dữ liệu USER-A, **NO-GO** bất kể 59 tests khác pass. Nếu native module expose token, camera media hoặc private file ngoài intended scope, xử lý security/privacy incident. Không tính trung bình test score để bù lỗi authorization.

### 26.6. Performance evidence phải gắn cùng workload

R13/R14/R15 chỉ so sánh được khi cùng dataset, device/OS/thermal state, build mode và rendering scenario. Ghi warm/cold cache, refresh rate, image dimensions và repetition. Không kết luận Flutter/React Native nhanh hơn chỉ từ một emulator.

### 26.7. Accessibility evidence cần quan sát người dùng

R17/D14 cần screen reader traversal thật, focus order, labels/actions, font scaling và keyboard. Snapshot tests không xác minh spoken feedback hoặc interaction order. Nếu requirement quan trọng, có usability session với assistive technology users theo quy trình nghiên cứu được phê duyệt.

### 26.8. Release gate và ownership

Mỗi failure phải có owner và disposition: fix, accept with rationale, unsupported capability, blocked by OS hoặc not applicable. Không bỏ test khỏi matrix chỉ vì plugin không support; ghi limitation và chọn architecture/UX fallback khác.

## 27. Bài tập FieldNotes: ba quyết định kiến trúc độc lập

Ba ca dưới đây là **fixtures học tập**. Mỗi ca có requirements, weights, score 1–5 và assumptions riêng. Không lấy điểm của case A cộng case B; không coi score là benchmark đo trên framework. Mục tiêu là giải thích lựa chọn và điều kiện có thể làm thay đổi quyết định.

### 27.1. Cách tính điểm

Với mỗi tiêu chí i:
- Weight wi là mức quan trọng, tổng weights = 100;
- Score si từ 1 đến 5;
- Weighted points = wi × si;
- Maximum = 5 × tổng weights = 500;
- Percentage = tổng weighted points / 500 × 100%.

**Must-have gate** được kiểm trước hoặc song song. Nếu giải pháp không đáp ứng một requirement critical (ví dụ offline durability, hardware access, privacy, accessibility hoặc release pipeline), loại hoặc thiết kế mitigation; điểm trung bình không được bù.

### 27.2. Ca A — FieldNotes offline-first, camera và Bluetooth

Một công ty triển khai FieldNotes cho 2.000 kỹ thuật viên. App cần:
- Camera capture ảnh phiếu, scan mã và đôi lúc dùng Bluetooth accessory;
- Local database và outbox hoạt động khi offline 8–24 giờ;
- Sync idempotent, tenant isolation, secure storage;
- Background scheduling khi OS cho phép;
- UI có native navigation, camera permission UX và accessibility;
- Team có Android Kotlin và iOS Swift skills, có thể thử KMP;
- Phần camera/Bluetooth/background có khác biệt platform đáng kể.

**Weights của ca A**:

| Tiêu chí | Weight |
|---|---:|
| Native behavior/hardware | **25** |
| Offline/data durability | **20** |
| Platform UX/accessibility | **15** |
| Team skills | **15** |
| Code reuse | **10** |
| Plugin/library maturity | **10** |
| Long-term TCO | **5** |
| **Tổng** | **100** |

Scores là đánh giá theo assumptions của case:

| Phương án | Native/hardware | Offline | UX/a11y | Team | Reuse | Ecosystem | TCO | Weighted total |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Hai app native | 5 | 5 | 5 | 4 | 2 | 5 | 3 | **445/500 = 89%** |
| **KMP shared logic + native UI** | **5** | **5** | **5** | **4** | **4** | **4** | **4** | **460/500 = 92%** |
| Flutter | 3 | 4 | 3 | 3 | 5 | 4 | 4 | **355/500 = 71%** |
| React Native | 3 | 3 | 3 | 4 | 5 | 3 | 4 | **340/500 = 68%** |
| Compose Multiplatform UI | 4 | 4 | 3 | 4 | 5 | 3 | 4 | **385/500 = 77%** |

**Hướng giải thích:** KMP chia sẻ validation, sync policy, API/domain models và có thể repository logic; Android/iOS giữ UI, camera, Bluetooth, background scheduling và secure storage native. Đây không có nghĩa mọi storage module bắt buộc native; cần POC để kiểm driver/library, migrations và interoperability. Nếu KMP dependency support hoặc iOS ownership yếu, hai native apps có thể có TCO tốt hơn.

**Câu hỏi Ca A:**

1. Tổng weights của case A là bao nhiêu?
2. KMP shared logic + native UI có weighted points bao nhiêu trên 500?
3. Percentage score của KMP là bao nhiêu?
4. Hai app native có score bao nhiêu?
5. KMP hơn hai app native bao nhiêu điểm phần trăm?
6. Vì sao Flutter 71% vẫn không được tự động chọn dù code reuse cao?
7. Những layer nào nên chia sẻ trong case này?
8. Những capability nào nên có native adapter/implementation?
9. Một POC tối thiểu nên kiểm những vertical slices nào trước khi chọn?
10. Nếu đội iOS không có người hiểu Swift/Xcode/native integrations, kết luận KMP có còn hợp lý không? Cần điều kiện gì?

### 27.3. Ca B — Consumer shopping app, đội TypeScript mạnh

Một app mua sắm tiêu dùng có catalog, search, product details, cart, checkout, profile, push notifications và payment SDK. Khoảng 90% UI là forms/cards/lists/animations và cần design system nhất quán. Team có 8 developer TypeScript/React, chỉ 1 mobile native specialist; camera/Bluetooth/background work không phải core feature. Payment, push và biometric login có native SDK/vendor support.

**Weights của ca B**:

| Tiêu chí | Weight |
|---|---:|
| UI consistency | **20** |
| Team skills/time to market | **20** |
| Native integration | **10** |
| Performance/animation | **15** |
| Accessibility | **10** |
| Ecosystem | **10** |
| Long-term ownership | **10** |
| TCO | **5** |
| **Tổng** | **100** |

| Phương án | UI | Team/time | Native integration | Perf | A11y | Ecosystem | Ownership | TCO | Weighted total |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Native hai app | 3 | 2 | 5 | 5 | 5 | 5 | 4 | 2 | **375/500 = 75%** |
| Flutter | 5 | 4 | 4 | 4 | 4 | 4 | 4 | 4 | **420/500 = 84%** |
| **React Native New Architecture** | **4** | **5** | **4** | **4** | **4** | **5** | **4** | **5** | **435/500 = 87%** |
| KMP + native UI | 4 | 3 | 4 | 4 | 4 | 3 | 4 | 3 | **365/500 = 73%** |

**Hướng giải thích:** React Native phù hợp assumptions do đội TypeScript/React mạnh, UI dựa host components và native integration cần ở một số SDK. Cần POC payment/push/auth, verify New Architecture compatibility, accessibility, navigation và release pipeline. Flutter cũng là lựa chọn khả thi nếu team sẵn sàng đầu tư Dart; score 84% cho thấy khoảng cách không lớn. Nếu native payment SDK thiếu support hoặc checkout có yêu cầu đặc thù, score phải được tính lại.

**Câu hỏi Ca B:**

1. Tổng weights của case B là bao nhiêu?
2. React Native có weighted points bao nhiêu trên 500?
3. Percentage score của React Native là bao nhiêu?
4. Flutter có score bao nhiêu?
5. React Native hơn Flutter bao nhiêu điểm phần trăm?
6. Vì sao native hai app chỉ đạt 75% theo assumptions này?
7. Những native modules/components nào cần POC?
8. New Architecture có tự bảo đảm performance và không cần native engineer không?
9. Nếu team chủ yếu Kotlin/Swift thay vì TypeScript, score React Native cần thay đổi thế nào?
10. Nêu hai điều kiện có thể khiến quyết định chuyển từ React Native sang Flutter hoặc native.

### 27.4. Ca C — Knowledge/help app, web-first và native features ít

Một doanh nghiệp cần app tra cứu hướng dẫn, policy, catalog nội bộ và form phản hồi. Nội dung thay đổi hàng ngày, đội web mạnh, workflow online-first; user cần đăng nhập, notification cơ bản và share links. Camera/Bluetooth/AR, offline record editing và background sync không phải yêu cầu bắt buộc. Native wrapper có thể mở tài liệu, share sheet và deep links.

**Weights của ca C**:

| Tiêu chí | Weight |
|---|---:|
| Web code reuse | **25** |
| Content UX | **20** |
| Native requirements | **5** |
| Team skills | **20** |
| Offline needs | **10** |
| Accessibility | **10** |
| Long-term TCO | **10** |
| **Tổng** | **100** |

| Phương án | Web reuse | Content UX | Native | Team | Offline | A11y | TCO | Weighted total |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Native hai app | 2 | 4 | 5 | 2 | 5 | 5 | 4 | **335/500 = 67%** |
| Flutter | 3 | 3 | 4 | 3 | 4 | 4 | 4 | **335/500 = 67%** |
| React Native | 3 | 3 | 4 | 4 | 4 | 4 | 4 | **355/500 = 71%** |
| **Responsive web/PWA + native shell/WebView khi cần** | **5** | **5** | **2** | **5** | **3** | **4** | **4** | **445/500 = 89%** |

**Hướng giải thích:** Web-first có điểm cao vì nội dung và team web chi phối. Native shell chỉ nên expose capabilities cần thiết, bridge allowlisted và session/origin policy rõ. PWA/WebView không nên mở rộng thành app offline-first/hardware-heavy nếu requirements thay đổi; khi thêm camera, background sync hoặc sensitive offline records, phải chấm lại và có thể chuyển native/cross-platform.

**Câu hỏi Ca C:**

1. Tổng weights của case C là bao nhiêu?
2. Web/PWA/native shell có weighted points bao nhiêu trên 500?
3. Percentage score là bao nhiêu?
4. React Native có score bao nhiêu?
5. Web-first hơn React Native bao nhiêu điểm phần trăm?
6. Vì sao native requirements chỉ có weight 5 trong case này?
7. Những chức năng nào nên giữ native trong shell?
8. Cần kiểm những rủi ro WebView bridge/session nào?
9. Nếu sản phẩm thêm offline editing, camera và Bluetooth, criteria nào phải tăng trọng số?
10. Tại sao không thể dùng kết quả case C để chọn WebView cho FieldNotes?

### 27.5. Hồ sơ thực hành cần nộp

Ngoài 30 câu trả lời, người học nộp:
1. Bản đồ UI rendering model và host integration.
2. Dependency diagram cho domain/application/data/platform adapters.
3. Capability inventory camera/Bluetooth/permissions/background/storage.
4. Native API contract có error states/cancellation/thread ownership.
5. Flutter platform-channel hoặc React Native TurboModule prototype, nếu phương án yêu cầu.
6. KMP shared domain module hoặc CMP screen prototype, nếu phương án yêu cầu.
7. WebView origin/bridge security policy, nếu phương án yêu cầu.
8. Lifecycle matrix Android Activity/process và iOS app/scene.
9. Offline DB/outbox/ACK/account-switch test plan.
10. Performance benchmark protocol và device matrix.
11. Accessibility plan với TalkBack/VoiceOver/font scaling.
12. Plugin/library due diligence inventory.
13. Build/CI/release toolchain map.
14. TCO estimate 3 năm với assumptions.
15. Weighted ADR và must-have gates.
16. POC results/evidence cho 1–2 vertical slices rủi ro cao.
17. Migration/exit strategy nếu framework không đáp ứng.
18. 12 test cases R/N/D được chọn để thực thi trên thiết bị.
19. Security/privacy review của native bridge và SDK.
20. Kết luận architecture, owner, residual risks và review date.

### 27.6. Không cộng ba scorecard thành một “winner”

Case A ưu tiên hardware/offline/native fidelity; case B ưu tiên TypeScript team và shared consumer UI; case C ưu tiên web content/team. Điểm **92%, 87%, 89%** là kết quả của các weights khác nhau, không thể so để nói KMP/React Native/WebView có hiệu năng hoặc chất lượng phổ quát cao hơn. Khi assumptions đổi, score phải được tính lại.

## 28. Đáp án và giải thích ba bài FieldNotes

### 28.1. Ca A — KMP shared logic + native UI đạt 92%

**Câu 1:** Tổng weights **25+20+15+15+10+10+5 = 100**.

**Câu 2:** Weighted points KMP:
- Native/hardware: 25×5 = **125**;
- Offline/data: 20×5 = **100**;
- UX/accessibility: 15×5 = **75**;
- Team: 15×4 = **60**;
- Reuse: 10×4 = **40**;
- Ecosystem: 10×4 = **40**;
- TCO: 5×4 = **20**.

Tổng = **460/500**.

**Câu 3:** 460/500 × 100% = **92%**.

**Câu 4:** Hai app native: 25×5 + 20×5 + 15×5 + 15×4 + 10×2 + 10×5 + 5×3 = **445/500 = 89%**.

**Câu 5:** KMP hơn native **92−89 = 3 điểm phần trăm** trong scorecard giả định này, không phải “nhanh hơn 3%”.

**Câu 6:** Flutter đạt 71% nhưng native/hardware 3/5, offline 4/5, UX/accessibility 3/5 và team 3/5 theo assumptions. Code reuse 5/5 không đủ bù rủi ro camera/Bluetooth/background. Cần POC trước khi kết luận.

**Câu 7:** Chia sẻ domain models, validation, business rules, sync state machine, API contracts, retry/idempotency policy và phần repository/data logic có thư viện hỗ trợ phù hợp.

**Câu 8:** CameraX/AVFoundation, Bluetooth, permission prompts, secure storage, notifications, WorkManager/BGTaskScheduler, file access và OS-specific lifecycle adapter.

**Câu 9:** POC nên kiểm camera interruption/permission, offline DB save→process kill→restore→sync ACK, Bluetooth reconnect/background, account A→B cache isolation và clean iOS framework build/sign. Đây là vertical slices có failure impact cao.

**Câu 10:** Nếu thiếu Swift/Xcode/native ownership, KMP chưa chắc hợp lý. Cần bổ sung người có năng lực iOS, đào tạo/pairing và native integration owner; nếu không, so lại phương án hai native teams hoặc cross-platform framework có đội/plugin support thực tế.

### 28.2. Ca B — React Native đạt 87%, Flutter 84%

**Câu 1:** Tổng weights **20+20+10+15+10+10+10+5 = 100**.

**Câu 2:** React Native weighted points:
- UI: 20×4 = **80**;
- Team/time: 20×5 = **100**;
- Native integration: 10×4 = **40**;
- Performance: 15×4 = **60**;
- Accessibility: 10×4 = **40**;
- Ecosystem: 10×5 = **50**;
- Ownership: 10×4 = **40**;
- TCO: 5×5 = **25**.

Tổng = **435/500**.

**Câu 3:** 435/500 ×100% = **87%**.

**Câu 4:** Flutter: 100+80+40+60+40+40+40+20 = **420/500 = 84%**.

**Câu 5:** React Native hơn Flutter **3 điểm phần trăm** theo scorecard, không đủ để kết luận khác biệt kỹ thuật lớn; POC và plugin support có thể đảo thứ hạng.

**Câu 6:** Native apps được 75% vì team hiện tại chủ yếu TypeScript, nên hai codebases kéo dài time-to-market và cost theo assumptions. Native vẫn mạnh về control/integration; nếu hiring/ownership thay đổi, score sẽ khác.

**Câu 7:** POC payment SDK, push notifications, biometric login, secure storage, deep links, app links, native navigation/back, accessibility và release build/signing trên Android/iOS.

**Câu 8:** Không. JSI/Fabric/TurboModules mở khả năng interop và renderer mới, nhưng không tự giải quyết mọi bottleneck, native SDK compatibility, permissions, lifecycle hoặc cần native engineer.

**Câu 9:** Nếu team không có TypeScript/React mà mạnh Kotlin/Swift, giảm điểm team/time của React Native; tăng điểm native hoặc KMP theo skill thực tế. Phải tính lại scorecard và POC, không giữ 87% cũ.

**Câu 10:** Hai ví dụ: (a) payment/auth SDK không support New Architecture hoặc yêu cầu native UX/security sâu; (b) app phát triển thành camera/Bluetooth/background/offline-heavy, hoặc accessibility/performance requirements không đạt với host components. Khi đó Flutter/native/KMP-native UI cần được so lại theo requirements.

### 28.3. Ca C — Web-first/PWA + native shell đạt 89%

**Câu 1:** Tổng weights **25+20+5+20+10+10+10 = 100**.

**Câu 2:** Web-first weighted points:
- Web reuse: 25×5 = **125**;
- Content UX: 20×5 = **100**;
- Native requirements: 5×2 = **10**;
- Team: 20×5 = **100**;
- Offline: 10×3 = **30**;
- Accessibility: 10×4 = **40**;
- TCO: 10×4 = **40**.

Tổng = **445/500**.

**Câu 3:** 445/500 ×100% = **89%**.

**Câu 4:** React Native: 75+60+20+80+40+40+40 = **355/500 = 71%**.

**Câu 5:** Web-first hơn React Native **89−71 = 18 điểm phần trăm** trong case online-first content này.

**Câu 6:** Native features hiếm và không chi phối sản phẩm, nên weight chỉ 5. Nếu camera/biometric/background trở thành core, weight phải tăng.

**Câu 7:** Native shell nên giữ authentication/secure storage theo policy, push registration/notification routing, share sheet, deep links và system settings integration. Chỉ expose APIs thật cần thiết.

**Câu 8:** Allowlist origin/navigation, validate message schema và caller context, không expose arbitrary file/URL/native commands, bảo vệ cookie/session, chống script injection/mixed content, xử lý external intents, file access và user authorization.

**Câu 9:** Tăng weights offline/data durability, native hardware integration, background scheduling, secure storage, performance và accessibility; giảm tương đối web code reuse/content-only criteria. Phải chạy POC offline persistence và native hardware.

**Câu 10:** Case C không áp dụng cho FieldNotes vì FieldNotes có offline editing, camera, Bluetooth, outbox, background sync và tenant isolation. Requirements và weights khác; score WebView/PWA 89% không còn hợp lệ.

### 28.4. Bảng tổng kết ba case

| Case | Phương án cao nhất | Score | Lý do chính |
|---|---|---:|---|
| **A — FieldNotes** | KMP shared logic + native UI | **92%** | Hardware/offline/native UX và domain reuse |
| **B — Shopping** | React Native | **87%** | TypeScript team, shared consumer UI, integrations vừa phải |
| **C — Knowledge app** | Web-first/PWA + native shell | **89%** | Content và web team chi phối, native needs thấp |

Không xếp hạng 92% > 89% > 87% để chọn framework cho mọi dự án. **Mỗi case có weights, assumptions và must-have gates khác nhau.**

### 28.5. Chấm điểm thực hành

| Tiêu chí | Trọng số | Đạt khi |
|---|---:|---|
| Ca A và native/offline rationale | **25%** | Tính đúng 460/500, 92%, nêu native boundaries |
| Ca B và team/ecosystem rationale | **25%** | Tính đúng 435/500, 87%, nêu POC integrations |
| Ca C và web-first boundary | **25%** | Tính đúng 445/500, 89%, nêu bridge security |
| Technical correctness | **10%** | Phân biệt renderers/interop/lifecycle |
| Testing/security/accessibility | **10%** | Có evidence plan theo platform |
| Trung thực assumptions | **5%** | Không gọi score là benchmark hoặc universal ranking |

Tổng **100%**. Bài không đạt nếu dùng tỷ lệ code reuse làm tiêu chí duy nhất, nói Flutter widget là native OS view, gọi React Native là WebView, hoặc cho rằng KMP tự loại bỏ native iOS engineering.

## 29. 50 anti-patterns khi chọn và tích hợp cross-platform

1. **Chọn framework chỉ vì hứa reuse 90% code**, không kiểm native integration cost.
2. **Coi cross-platform là không cần Android/iOS engineer**, thiếu người xử lý OS behavior.
3. **Gọi Flutter widgets là Android/iOS native views**, sai render model.
4. **Gọi React Native là WebView**, nhầm host-native components với DOM.
5. **Nghĩ KMP bắt buộc share UI**, không phân biệt shared logic và Compose Multiplatform.
6. **Nghĩ Compose Multiplatform đồng nghĩa Jetpack Compose chạy nguyên bản trên iOS**, bỏ qua renderer/interop differences.
7. **Coi WebView là native app chỉ vì có icon trên home screen**, nhầm shell với render engine.
8. **Chọn framework trước khi liệt kê hardware/offline/background requirements**, bỏ sót risk.
9. **Chỉ benchmark một màn Hello World**, không có workload thật.
10. **So debug build framework A với release build framework B**, kết luận sai performance.
11. **Dùng emulator để khẳng định camera/Bluetooth/background behavior**, thiếu device evidence.
12. **Coi 60 FPS ở một máy là bảo đảm mọi thiết bị mượt**, bỏ refresh rate/device classes.
13. **Cho rằng JSI/Fabric tự sửa mọi React Native performance issues**, bỏ qua render logic/native main thread.
14. **Cho rằng Flutter custom renderer không cần test accessibility**, bỏ semantics/assistive tech.
15. **Nhúng quá nhiều native platform views trong custom renderer**, tạo composition/focus/performance overhead.
16. **Gửi camera frames/audio buffers qua method channel từng message**, sai data transport boundary.
17. **Dùng JS bridge WebView expose arbitrary native commands**, mở attack surface lớn.
18. **Không validate origin của WebView**, remote content có thể gọi bridge.
19. **Để shared domain gọi trực tiếp Activity/UIViewController**, khóa logic vào platform lifecycle.
20. **Dùng expect/actual cho mọi dependency**, tạo nhiều implementation phân mảnh không cần thiết.
21. **Chia sẻ business rules qua copy/paste rồi cho rằng đã cross-platform**, vẫn có drift.
22. **Chia sẻ UI mọi nơi dù navigation/keyboard semantics khác**, tạo conditional logic dày.
23. **Ép hai platform giống từng pixel**, làm mất native conventions/accessibility.
24. **Không test Dynamic Type/font scaling/RTL**, UI vỡ ở môi trường thật.
25. **Dùng Boolean permission abstraction**, không phân biệt denied/limited/restricted/revoked.
26. **Coi permission granted một lần là granted vĩnh viễn**, bỏ app settings changes.
27. **Không kiểm native entitlement/manifest sau plugin upgrade**, permissions/data disclosures drift.
28. **Chọn plugin theo downloads thay vì API coverage/maintenance**, phụ thuộc package không phù hợp.
29. **Không có owner cho plugin critical**, không ai xử lý khi upstream ngừng.
30. **Fork plugin nhưng không có upstream merge/security plan**, tăng maintenance debt.
31. **Coi shared Future/Promise/coroutine là background task persistent**, process death làm mất job.
32. **Giả WorkManager/BGTaskScheduler chạy đúng giờ**, vi phạm OS scheduling constraints.
33. **Lưu sync state trong UI runtime thay vì database**, mất state sau kill.
34. **Đếm network retry thành logical operation mới**, duplicate mutation.
35. **Đánh dấu synced trước server ACK**, có thể mất dữ liệu.
36. **Không test account A→B cache isolation**, cross-tenant data leak.
37. **Dùng shared preferences/UserDefaults plaintext cho secrets**, bỏ secure storage.
38. **Tin client-side permission/tenant flag là authorization**, không kiểm backend.
39. **Để camera/native callback cập nhật screen đã dispose**, crash/stale state.
40. **Không định nghĩa threading/cancellation cho native module**, race/reentrancy.
41. **Chuyển full-resolution bitmap qua bridge không giới hạn**, memory spike/copy overhead.
42. **Để native shell và shared runtime cùng sở hữu navigation root**, back stack hỗn loạn.
43. **Không test process death/scene reconnect**, state restore lỗi.
44. **Không test OS update/permission changes**, behavior regressions.
45. **Cho rằng plugin support Android nghĩa là iOS feature parity**, thiếu platform API.
46. **Không có clean CI build với generated code**, phụ thuộc artifacts local.
47. **Bỏ qua macOS/Xcode requirement trong TCO**, iOS release pipeline bị chặn.
48. **Coi cùng source commit nghĩa Android/iOS binaries tương đương**, bỏ signing/build/config differences.
49. **Không có migration/exit strategy**, framework/plugin lock-in.
50. **Chọn framework vì scorecard mà bỏ must-have P0 gate**, weighted average che rủi ro critical.

### 29.1. Anti-pattern nghiêm trọng nhất

Các lỗi **cross-tenant data exposure, token leakage, mất dữ liệu offline, unsafe JS bridge, unauthorized native file access** là security/data integrity blockers. Không được cân bằng chúng bằng UI consistency, code reuse hoặc benchmark score tốt.

### 29.2. Sửa đúng tầng

- Render/host-view mismatch → chọn đúng renderer/interoperability strategy.
- Plugin thiếu capability → native adapter hoặc đổi architecture, không hack hidden APIs.
- Lifecycle callback stale → ownership/cancellation and process restoration.
- Offline sync drift → shared domain state machine + durable platform storage.
- Permission semantics mất → typed capability contract.
- Accessibility tree broken → native/interop implementation and assistive tests.
- Build/CI drift → reproducible toolchain and binary identity.
- Team thiếu skill → training/ownership/hiring hoặc chọn phương án phù hợp skill.

### 29.3. Khi nào không nên ép cross-platform

Nếu phần lớn product differentiation nằm trong camera/AR/real-time media, system extensions, complex accessibility, hardware integration hoặc platform-specific UX, native implementation có thể ít rủi ro hơn. Nếu sản phẩm chủ yếu content/forms và team web mạnh, WebView/PWA có thể đơn giản hơn. **Chọn ít abstraction nhất mà vẫn đáp ứng requirements**, không chọn abstraction lớn nhất.

## 30. Checklist đánh giá và chốt architecture

Đây là checklist cho **architecture decision record (ADR)**. Mỗi mục cần evidence/owner, không chỉ tick vì framework quảng cáo capability. Nếu một must-have gate FAIL hoặc chưa được kiểm, giữ decision ở trạng thái **POC/UNKNOWN**, không chọn framework cho production chỉ từ scorecard.

### 30.1. Product và user experience

- [ ] Xác định platforms/devices/OS versions cần hỗ trợ.
- [ ] Liệt kê screens, navigation, forms, lists, media và custom interactions.
- [ ] Xác định mức visual consistency so với mức native fidelity.
- [ ] Ghi system controls/gestures/keyboard/safe area requirements.
- [ ] Rà Dynamic Type/font scaling, RTL, localization và text expansion.
- [ ] Xác định VoiceOver/TalkBack, switch/keyboard accessibility requirements.
- [ ] Xác định widgets/extensions/share sheet/app links/notifications.
- [ ] Phân biệt content web screens với core native workflows.

### 30.2. Rendering model

- [ ] Xác định UI được host-native components, custom-rendered hay browser DOM.
- [ ] Vẽ render tree/frame pipeline cho từng lựa chọn.
- [ ] Kiểm text input, selection, IME, focus và scroll.
- [ ] Kiểm animations, transitions, gestures và 60/120 Hz targets.
- [ ] Kiểm platform views/embedded native controls và composition limits.
- [ ] Kiểm accessibility semantics tree xuyên các embedded surfaces.
- [ ] Benchmark release build trên thiết bị thật.
- [ ] Ghi memory/CPU/GPU/startup/frame/jank results cùng workload.
- [ ] Không dùng screenshot pixel equality thay behavior tests.

### 30.3. Native integration và hardware

- [ ] Lập capability inventory camera/media/Bluetooth/NFC/location/biometric.
- [ ] Đánh giá native API coverage trên Android và iOS riêng.
- [ ] Kiểm plugin versions, maintainers, release cadence và architecture support.
- [ ] Xác định platform channels/TurboModules/FFI/expect-actual/JS bridge boundary.
- [ ] Define typed inputs/outputs/error codes/cancellation/thread ownership.
- [ ] Define file/URI/buffer ownership, cleanup và encryption.
- [ ] Define permission states: denied/limited/restricted/revoked/unsupported.
- [ ] Xác minh manifest/Info.plist/entitlements/signing.
- [ ] Kiểm lifecycle interruption và callback after disposal.
- [ ] Có fallback nếu hardware/plugin không khả dụng.

### 30.4. Lifecycle, storage và background

- [ ] Activity/process death và iOS scene/app lifecycle được mô hình hóa.
- [ ] Engine/runtime attach/detach/restore được kiểm.
- [ ] UI state tách persistent domain state.
- [ ] Long-running work không phụ thuộc screen lifetime.
- [ ] Android WorkManager/foreground service constraints được hiểu.
- [ ] iOS BGTaskScheduler/background modes được hiểu.
- [ ] Local save commit được test sau process kill.
- [ ] Outbox/server ACK/idempotency contract rõ.
- [ ] Retry/deferred/terminal failure semantics tách biệt.
- [ ] Account/tenant cache isolation và logout cleanup được test.
- [ ] Upgrade/DB migration/old-new backend compatibility được test.

### 30.5. Security và privacy

- [ ] Backend authorization là nguồn quyết định quyền truy cập.
- [ ] Bridge/native module chỉ expose allowlisted methods.
- [ ] WebView origin/navigation/file access policy được xác định.
- [ ] Tokens/keys không nằm trong JS/Dart/shared constants/plain storage.
- [ ] Native exceptions/crash events được sanitize.
- [ ] SDK data collection/consent/retention được rà.
- [ ] Apple App Privacy/PrivacyInfo.xcprivacy và Play Data safety phản ánh data flow thật.
- [ ] Dependency provenance/license/security advisories được kiểm.
- [ ] P0 cross-tenant/file/token leakage tests có evidence.
- [ ] Không dùng client-side flags để bypass server security.

### 30.6. Team, ecosystem và TCO

- [ ] Team skills Kotlin/Swift/Dart/TypeScript/Web được đánh giá thực.
- [ ] Có native Android và iOS owners cho critical integrations.
- [ ] Critical plugins có maintainer/upgrade plan.
- [ ] CI runners/macOS/Xcode/signing costs được tính.
- [ ] Build time/clean build/debugging complexity được đo.
- [ ] OS upgrades/dependency migration/on-call costs được tính.
- [ ] Release cadence Android/iOS và backend compatibility rõ.
- [ ] Bus factor và knowledge transfer được giải quyết.
- [ ] Có plan thay plugin/fork/framework nếu dependency sunset.
- [ ] TCO 3 năm có assumptions, uncertainty và exit cost.

### 30.7. POC và architecture decision

- [ ] POC có ít nhất một vertical slice rủi ro cao.
- [ ] Success criteria được đặt trước.
- [ ] POC chạy trên Android và iOS real devices.
- [ ] POC bao gồm lifecycle, permission, offline và native integration phù hợp.
- [ ] POC có performance/accessibility/security evidence.
- [ ] Scorecard weights tổng 100, assumptions được giải thích.
- [ ] Must-have gates được kiểm trước điểm tổng.
- [ ] Alternative options và reasons rejected được ghi.
- [ ] Migration/rollback/exit strategy được ghi.
- [ ] ADR có decision owner, date, review trigger và residual risks.

### 30.8. Mẫu Architecture Decision Record

~~~yaml
adr:
  id: "ADR-MOBILE-001"
  title: "Mobile rendering and native integration model"
  status: "POC"
  decisionOwner: "MOBILE_ARCHITECTURE_OWNER"
  reviewDate: "YYYY-MM-DD"
  productRequirements:
    platforms: ["android", "ios"]
    criticalCapabilities:
      - "offline_data"
      - "camera"
      - "background_sync"
      - "tenant_isolation"
  candidates:
    - "native_ui"
    - "flutter"
    - "react_native"
    - "kmp_shared_logic"
    - "compose_multiplatform"
    - "webview_pwa"
  selectedApproach: "TO_BE_DECIDED_AFTER_POC"
  mustHaveGates:
    nativeApiCoverage: "UNKNOWN"
    offlineDurability: "NOT_RUN"
    accessibility: "NOT_RUN"
    privacySecurity: "NOT_RUN"
    releaseToolchain: "NOT_RUN"
  scorecard:
    weightsTotal: 100
    assumptions: "DOCUMENTED"
    weightedResult: "NOT_FINAL"
  ownership:
    androidNativeOwner: "ASSIGNED_OWNER"
    iosNativeOwner: "ASSIGNED_OWNER"
    sharedRuntimeOwner: "ASSIGNED_OWNER"
  migration:
    firstVerticalSlice: "DEFINED"
    rollbackPlan: "PENDING"
  risks:
    - "PLUGIN_COMPATIBILITY"
    - "OS_LIFECYCLE"
    - "NATIVE_INTEROP"
~~~

Đây là template với placeholders. Không đánh status ACCEPTED cho đến khi POC/must-have gates được kiểm và owner phê duyệt. ADR nên cập nhật khi OS/framework version, product capabilities hoặc team skills thay đổi đáng kể.

### 30.9. Decision triggers cần review lại

Review architecture nếu:
- App bổ sung camera/AR/Bluetooth/background capabilities;
- OS nâng major version làm thay lifecycle/permissions/render behavior;
- Critical plugin deprecated/unmaintained;
- Framework upgrade làm native interop/build pipeline thay đổi;
- Performance/accessibility target không đạt;
- Team topology/skill ownership thay đổi;
- Offline data model hoặc security boundary thay đổi;
- WebView/PWA workflow chuyển thành core offline app.

## 31. Tài liệu chính thức và cách kiểm trạng thái framework

Các nguồn dưới đây được kiểm tra ngày **15/12/2026** để xác định render model, interoperability và platform support. Framework/plugin versions tiếp tục thay đổi; khi quyết định production, kiểm đúng version, OS target và library cụ thể. Tài liệu framework core không chứng minh mọi plugin hoặc mọi use case đã production-ready.

### 31.1. Flutter architecture và native integration

- [Flutter — Architectural overview](https://docs.flutter.dev/resources/architectural-overview)
- [Flutter — Platform channels](https://docs.flutter.dev/platform-integration/platform-channels)
- [Flutter — Host native iOS views with platform views](https://docs.flutter.dev/platform-integration/ios/platform-views)
- [Flutter — iOS platform integration](https://docs.flutter.dev/platform-integration/ios)
- [Flutter — Add-to-app](https://docs.flutter.dev/add-to-app)
- [Flutter — Impeller rendering engine](https://docs.flutter.dev/perf/impeller)

**Đã đối chiếu:** Flutter có widget/element/render-object pipeline, platform embedder, platform channels và platform views để host native controls. Platform views có composition/performance constraints tùy platform/version. Kiểm Flutter version và iOS scene lifecycle integration khi dùng platform views/plugin registration.

### 31.2. React Native New Architecture và native modules

- [React Native — About the New Architecture](https://reactnative.dev/architecture/landing-page)
- [React Native — 0.82 New Architecture only](https://reactnative.dev/blog/2025/10/08/react-native-0.82)
- [React Native — Fabric renderer](https://reactnative.dev/architecture/fabric-renderer)
- [React Native — Native Platform](https://reactnative.dev/docs/native-platform)
- [React Native — Turbo Native Modules introduction](https://reactnative.dev/docs/turbo-native-modules-introduction)
- [React Native — Platform-specific code](https://reactnative.dev/docs/platform-specific-code)
- [React Native — Native components](https://reactnative.dev/docs/native-components-android)

**Đã đối chiếu:** New Architecture gồm Fabric renderer và JSI, cùng typed Codegen/Turbo Native Modules. New Architecture mặc định cho projects mới từ React Native 0.76; React Native 0.82 chuyển sang New Architecture only và loại bỏ opt-out Legacy Architecture. Các dự án cũ/plugin legacy cần kiểm migration/interop theo version. JSI không tự bảo đảm app performance.

### 31.3. Kotlin Multiplatform và Compose Multiplatform

- [Kotlin Multiplatform — Overview](https://kotlinlang.org/docs/multiplatform/kmp-overview.html)
- [Kotlin Multiplatform — Share code between platforms](https://kotlinlang.org/docs/multiplatform/multiplatform-share-on-platforms.html)
- [Kotlin Multiplatform — Supported platforms and stability](https://kotlinlang.org/docs/multiplatform/supported-platforms.html)
- [Kotlin Multiplatform — FAQ](https://kotlinlang.org/docs/multiplatform/faq.html)
- [Kotlin Multiplatform — Share UI with Compose Multiplatform](https://kotlinlang.org/docs/multiplatform/compose-share-feature.html)
- [Kotlin Multiplatform — Integration with SwiftUI](https://kotlinlang.org/docs/multiplatform/compose-swiftui-integration.html)
- [Kotlin Multiplatform — Integration with UIKit](https://kotlinlang.org/docs/multiplatform/compose-uikit-integration.html)
- [Kotlin Multiplatform — Native application entry points](https://kotlinlang.org/docs/multiplatform/compose-multiplatform-entry-points.html)

**Đã đối chiếu:** KMP cho phép chia sẻ logic theo phạm vi chọn lọc; Compose Multiplatform là lựa chọn UI riêng. Tài liệu stability tại thời điểm kiểm nêu Android/iOS/Desktop UI targets Stable và WebAssembly target Beta. Kiểm chính xác library/interop API theo release version trước khi áp dụng.

### 31.4. Android UI, lifecycle và background work

- [Android Developers — Using Compose in Views](https://developer.android.com/develop/ui/compose/migrate/interoperability-apis/compose-in-views)
- [Android Developers — Using Views in Compose](https://developer.android.com/develop/ui/compose/migrate/interoperability-apis/views-in-compose)
- [Android Developers — Activity lifecycle](https://developer.android.com/guide/components/activities/activity-lifecycle)
- [Android Developers — Processes and app lifecycle](https://developer.android.com/guide/components/activities/process-lifecycle)
- [Android Developers — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager)
- [Android Developers — CameraX](https://developer.android.com/media/camera/camerax)

**Đã đối chiếu:** Compose và Views có thể interoperability hai chiều; WorkManager thực thi work bền vững theo constraints/scheduling của OS, không hứa thời gian chạy tuyệt đối. CameraX là native API lựa chọn cho nhiều camera use cases nhưng cần test device/feature support.

### 31.5. Apple UI, lifecycle và hardware

- [Apple Developer — UIKit integration with SwiftUI](https://developer.apple.com/documentation/swiftui/uikit-integration)
- [Apple Developer — SwiftUI](https://developer.apple.com/documentation/swiftui)
- [Apple Developer — UIKit](https://developer.apple.com/documentation/uikit)
- [Apple Developer — Designing for iOS (Human Interface Guidelines)](https://developer.apple.com/design/human-interface-guidelines/designing-for-ios)
- [Apple Developer — Managing your app's life cycle](https://developer.apple.com/documentation/uikit/app_and_environment/managing_your_app_s_life_cycle)
- [Apple Developer — BackgroundTasks](https://developer.apple.com/documentation/backgroundtasks)
- [Apple Developer — AVFoundation](https://developer.apple.com/documentation/avfoundation)
- [Apple Developer — Core Bluetooth](https://developer.apple.com/documentation/corebluetooth)

**Đã đối chiếu:** SwiftUI và UIKit có integration wrappers/hosting controllers; iOS lifecycle có app/scene states và background scheduling constraints. App phải xử lý callbacks, interruptions và process termination theo native lifecycle dù UI được chia sẻ.

### 31.6. Quy trình kiểm lại trước khi chọn framework

1. Xác định framework stable version và deployment targets hiện hành.
2. Đọc release notes của framework, runtime và native toolchains.
3. Kiểm plugin support trên **cả Android lẫn iOS**, gồm background/permissions/security.
4. Đọc native SDK docs cho capability critical, không chỉ wrapper docs.
5. Kiểm sample code theo đúng API version; loại tutorial cũ nếu đã deprecated.
6. Build clean signed artifact trên CI target thực.
7. Chạy POC trên device thật và OS versions của audience.
8. Kiểm accessibility, lifecycle, offline data, crash/performance và privacy.
9. Ghi source/SDK versions, evidence và unresolved risks vào ADR.
10. Review lại khi framework, plugin, OS, product requirements hoặc team ownership thay đổi.

## 32. Kết luận: chia sẻ đúng phần, giữ quyền kiểm soát platform behavior

Đánh giá cross-platform bắt đầu từ **mô hình render và boundary tích hợp native**, không phải số dòng code dùng chung. Native UI mang lại quyền kiểm soát trực tiếp; Flutter cung cấp custom rendering; React Native dùng host-native components với Fabric/New Architecture; KMP cho phép chia sẻ logic có chọn lọc và Compose Multiplatform mở rộng chia sẻ UI; WebView/PWA phù hợp với content/web-centric workflows. Mỗi mô hình có chi phí lifecycle, plugin, accessibility, performance và release riêng.

### 32.1. Sáu nguyên tắc mang về

1. **Chia sẻ business logic không đồng nghĩa chia sẻ UI.** KMP có thể giữ SwiftUI/UIKit và Compose/Views.
2. **Render model quyết định trade-offs.** Custom renderer, host-native components và browser DOM có behavior/accessibility khác nhau.
3. **Native integration là sản phẩm của architecture.** Camera, Bluetooth, secure storage, notifications và background tasks cần adapter/ownership rõ.
4. **OS vẫn kiểm soát lifecycle và background execution.** Dart/JS/Kotlin shared runtime không làm app chạy vô hạn khi background/process bị kill.
5. **Performance và UX phải đo trên thiết bị thật.** Benchmark release build, cùng workload, accessibility và native interop.
6. **Architecture phải phù hợp team và có exit strategy.** Plugin ownership, toolchain, CI, TCO và khả năng bảo trì quan trọng như code reuse.

### 32.2. Quy trình quyết định ngắn gọn

~~~text
List product workflows and platform-specific capabilities.
    -> Define rendering model and required native UI fidelity.
    -> Separate shared domain logic from UI/platform adapters.
    -> Inventory plugins/native APIs and lifecycle constraints.
    -> Set must-have gates for offline data, security, accessibility and background.
    -> Score native / Flutter / React Native / KMP / CMP / WebView by weighted requirements.
    -> Build a risky vertical-slice POC on Android and iOS devices.
    -> Benchmark release builds and test lifecycle, permissions, hardware, offline.
    -> Calculate TCO, assign platform owners and dependency maintenance.
    -> Record ADR, migration/rollback plan and review triggers.
    -> Adopt incrementally and re-evaluate when requirements change.
~~~

### 32.3. FieldNotes: lựa chọn là một boundary, không phải nhãn framework

Với FieldNotes, một thiết kế hợp lý có thể dùng KMP chia sẻ validation/sync/domain, Android Compose và iOS SwiftUI giữ native interaction, CameraX/AVFoundation và Bluetooth native adapters, outbox/database có durability tests và background scheduling theo từng OS. Nếu sau này dashboard/forms có lợi khi share UI, có thể thử CMP/Flutter/React Native cho một vertical slice. Help center có thể là WebView. Những lựa chọn này cùng tồn tại khi boundaries và ownership rõ.

**Mục tiêu của “Đánh giá mô hình render, tích hợp native và hành vi theo nền tảng” là giúp đội chọn mức chia sẻ phù hợp, giữ đúng semantics của Android/iOS và kiểm chứng được hiệu năng, bảo mật, lifecycle cùng chi phí vận hành.** Tệp này là bài kiến thức được soạn ở **STEP 4**; không có app thật được build, framework benchmark, plugin integration, native device tests hay production architecture decision nào được thực hiện khi viết. Quyết định triển khai phải dựa trên **POC, actual device evidence, plugin support và người chịu trách nhiệm của hai nền tảng**.







