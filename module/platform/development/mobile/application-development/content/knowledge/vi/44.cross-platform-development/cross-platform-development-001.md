# So sánh Flutter, React Native và Kotlin Multiplatform theo phạm vi chia sẻ

## 1. Chọn kiến trúc theo phần cần dùng chung, không theo tỷ lệ code share

Khi phát triển Android và iOS, một câu hỏi thường xuất hiện rất sớm: nên viết một codebase cho cả hai nền tảng hay duy trì hai ứng dụng native? Câu hỏi này dễ dẫn đến một cuộc so sánh tên framework, số package hoặc phần trăm code có thể dùng lại. Những chỉ số đó không tự nói được chi phí vận hành, chất lượng trải nghiệm, độ tin cậy của tích hợp hệ điều hành hoặc khả năng phát hành.

Bài **“So sánh Flutter, React Native và Kotlin Multiplatform theo phạm vi chia sẻ”** thuộc chương **“Giải pháp đa nền tảng”** của module **MOBILE_APPLICATION_DEVELOPMENT**. Module tập trung thiết kế, kiểm thử và phát hành ứng dụng Android/iOS bằng SDK gốc, xử lý lifecycle, quyền truy cập, lưu trữ offline, background work và đánh giá giải pháp đa nền tảng. Vì vậy, quyết định trong bài phải xem cả kiến trúc ứng dụng lẫn công việc thật của hai hệ điều hành.

**Nguyên tắc cốt lõi:** chia sẻ phần có quy tắc nghiệp vụ ổn định và hành vi thực sự giống nhau; giữ riêng phần phụ thuộc sâu vào UI, lifecycle, permission, thiết bị, background scheduling và chính sách của từng hệ điều hành. Chọn công nghệ sau khi xác định ranh giới đó.

Không có công nghệ nào luôn tốt nhất. Flutter và React Native thường phù hợp khi muốn dùng chung cả UI lẫn phần lớn logic. Kotlin Multiplatform (KMP) cho phép bắt đầu từ một module logic nhỏ và giữ SwiftUI/UIKit cùng Android UI riêng; nếu muốn dùng chung UI bằng Kotlin, có thể bổ sung Compose Multiplatform. Đây là những **mô hình chia sẻ khác nhau**, không phải ba bản sao của cùng một framework.

### 1.1. Kết quả học tập

Sau bài học, người học có thể:

1. Phân biệt cross-platform UI framework, code-sharing technology và shared UI toolkit.
2. Vẽ được phạm vi chia sẻ ở từng lớp: presentation, domain, data, storage, native integration, lifecycle và release.
3. So sánh đúng Flutter, React Native và KMP; hiểu Compose Multiplatform là lựa chọn UI bổ sung trên KMP.
4. Chọn phần dùng chung dựa trên mức trùng lặp nghiệp vụ, mức khác biệt UX, yêu cầu native API và năng lực đội ngũ.
5. Thiết kế ranh giới native cho camera, file, secure storage, permission, background work, notification và platform lifecycle.
6. Giữ dữ liệu offline, idempotency, authorization và privacy đúng khi code được chia sẻ.
7. Đánh giá performance bằng release build, profiler và thiết bị thật thay vì kết luận theo ngôn ngữ/framework.
8. Lập chiến lược kiểm thử, CI, signing, phân phối và nâng cấp dependency cho cả hai nền tảng.
9. Áp dụng kiến trúc lai hoặc migration từng phần cho ứng dụng native hiện hữu.
10. Đưa ra quyết định có thể giải thích, đo lường và điều chỉnh khi sản phẩm thay đổi.

## 2. Fixture Delivery: một ứng dụng, hai hệ điều hành, nhiều ranh giới native

Bài sử dụng **Delivery**, một ứng dụng giao nhận giả định. Người giao hàng có thể xem đơn, chụp chứng từ, lưu chứng từ khi offline và đồng bộ lên server khi có mạng. Đây là dữ liệu học tập tổng hợp, không phải production records.

| Thuộc tính | Giá trị fixture | Hệ quả kiến trúc |
| --- | --- | --- |
| Client | Android và iOS | Hai app entry points và hai gói phát hành |
| Native UI hiện có | Android Jetpack Compose, iOS SwiftUI | Có thể giữ UI riêng hoặc thay một số màn |
| Tài khoản A | `A / org-1`, order73 | Chỉ A được đọc proof73 |
| Tài khoản B | `B / org-2`, order91 | B không được đọc order73 |
| Chứng từ | `proof-73`, 18 MiB | Cần file streaming, không giữ toàn bộ trong RAM |
| Upload operation | `op-73` | ID ổn định qua retry |
| Receipt | `BB-73` | Server authoritative, tối đa một receipt/op |
| Camera | Capture ảnh, chọn/chỉnh sửa | Native camera/permission integration |
| Offline | Durable local outbox, resume upload | File persistence, database, background scheduler |
| Notifications | Nhắc đơn và trạng thái upload | Push/local notification theo OS |
| Security | Keystore/Keychain, auth, tenant scope | Platform secure storage + backend enforcement |
| Accessibility | TalkBack và VoiceOver | Kiểm semantics, focus, dynamic type và gesture |
| Release | Google Play và App Store | Android signing, Xcode signing, phased rollout |

### 2.1. Các bất biến nghiệp vụ

- Ảnh proof 18 MiB phải được ghi bền vững trước khi UI thông báo đã lưu; force-stop hoặc app upgrade không làm mất file.
- Khi upload, nhiều network attempts vẫn dùng cùng `op-73`. Nếu server đã commit nhưng ACK bị mất, retry phải trả về cùng receipt `BB-73`; không tạo side effect thứ hai.
- B chỉ được xem order91. API phải trả `403` khi B gọi order73; UI cache hoặc shared state không được làm lộ ảnh của A.
- Offline pending là trạng thái hợp lệ. App phải hiển thị rõ “đang chờ đồng bộ”, không giả “đã đồng bộ”.
- Permission bị từ chối không được làm app crash; cần giải thích, fallback và đường vào Settings phù hợp.
- Một shared module không được làm mất khả năng dùng API native, accessibility hoặc release riêng cho từng OS.

### 2.2. Một quyết định sai có thể tăng chi phí ở cả hai nền tảng

Giả sử team chọn framework vì muốn “100% code share”, sau đó nhận ra background upload phải dùng WorkManager trên Android và background URLSession/BGTaskScheduler trên iOS. Team viết một abstraction chung buộc hai cơ chế có cùng semantics, trong khi OS không đảm bảo lịch chạy giống nhau. Code share tăng, nhưng behavior bị che khuất, test khó hơn và incident khó điều tra.

Ngược lại, nếu hai team viết lại cùng một quy tắc tính phí, validation, retry budget và mapping trạng thái đơn hàng bằng hai ngôn ngữ, bug có thể xuất hiện lệch nhau. Phần logic này thường là ứng viên tốt để chia sẻ.

## 3. Trước khi so sánh: phân biệt ba mô hình công nghệ

**Cross-platform UI framework** cung cấp một cách xây dựng giao diện và thường cho phép dùng chung phần lớn logic ứng dụng. Flutter là ví dụ với Dart và widget/rendering system riêng; React Native là ví dụ với React/JavaScript hoặc TypeScript và các native components.

**Code-sharing technology** cho phép dùng chung một phần code nhưng không bắt buộc thay UI native. KMP là công nghệ trong nhóm này: common Kotlin có thể chứa domain logic, networking, validation, persistence abstractions hoặc state management, trong khi app Android/iOS vẫn có entry point và UI riêng.

**Shared UI toolkit** cho phép dùng chung cả presentation layer. Compose Multiplatform là UI framework dựa trên Kotlin Multiplatform; team có thể dùng nó cho cả hai nền tảng hoặc chỉ một số màn. Do đó, cần phân biệt **KMP không đồng nghĩa Compose Multiplatform**.

### 3.1. Ba lựa chọn ở mức kiến trúc

~~~text
FLUTTER
Dart app + shared widget tree + Flutter engine
       |                         |
 Android embedder             iOS embedder
       |                         |
 Android APIs                 iOS APIs

REACT NATIVE
Shared JS/TS + React component tree
       |                         |
 Fabric/native components   Fabric/native components
       |                         |
 Android native modules     iOS native modules

KOTLIN MULTIPLATFORM
            shared Kotlin modules
          /                       \
 Android app/UI                 iOS app/UI
 Kotlin/Compose/Views            SwiftUI/UIKit
          \                       /
        platform-specific adapters
~~~

Đây là sơ đồ khái niệm, không phải đầy đủ dependency graph. Trong thực tế, cả ba lựa chọn vẫn đóng gói thành ứng dụng có manifest/entitlements, native libraries, signing và app lifecycle riêng.

## 4. Thang phạm vi chia sẻ: từ quy tắc nghiệp vụ đến toàn bộ UI

Không nên bắt đầu bằng câu “framework nào share được nhiều nhất?”. Hãy xếp từng thành phần vào các mức sau:

| Mức | Thành phần | Khả năng dùng chung | Câu hỏi cần trả lời |
| --- | --- | --- | --- |
| 1 | Domain model, validation, pricing, state machine | Cao nếu quy tắc giống nhau | Hai platform có cùng nghiệp vụ không? |
| 2 | API contract, serialization, retry/idempotency policy | Cao | Error handling và auth semantics có giống không? |
| 3 | Repository/cache/outbox orchestration | Khá cao | Storage engine và transaction semantics có thể trừu tượng hóa an toàn không? |
| 4 | ViewModel/presentation state | Trung bình | Navigation, lifecycle và state restoration có khác không? |
| 5 | UI components/design system | Trung bình | UI có thể giữ cùng interaction và accessibility không? |
| 6 | Screens/navigation | Tùy sản phẩm | Back gesture, tabs, system sheets, deep links có cần khác nhau? |
| 7 | Camera, secure storage, notification, background scheduler | Thấp đến trung bình | API native, permission và OS policy khác nhau ra sao? |
| 8 | App entry point, signing, store release | Thường riêng | Ai chịu trách nhiệm cho native project và phát hành? |

Một kiến trúc có thể chia sẻ mức 1–3 hoàn toàn, chia sẻ một số component mức 4–5 và giữ riêng phần còn lại. Đây vẫn là kiến trúc đa nền tảng có giá trị. Mục tiêu không phải tối đa hóa số dòng common code; mục tiêu là giảm chi phí lặp lại **mà không làm mất khả năng diễn đạt khác biệt của từng OS**.

### 4.1. Dấu hiệu nên giữ code riêng

- Một tính năng có hành vi khác nhau theo permission/lifecycle hoặc quy tắc nền của OS.
- UI cần native navigation, system picker, camera preview, accessibility semantics hoặc gesture đặc thù.
- Một thư viện common đòi hỏi workaround dài hơn hai adapter nhỏ.
- Shared abstraction buộc app chờ một platform có API yếu hơn, hoặc làm mất capability sẵn có ở platform còn lại.
- Bug chỉ tái hiện trên một OS và việc debug qua nhiều bridge khiến team mất khả năng quan sát.

### 4.2. Dấu hiệu nên chia sẻ

- Hai platform đang có bug fix giống nhau cho cùng một business rule.
- Domain state machine cần giống nhau để đảm bảo consistency.
- Validation, serialization, API contracts, retry/backoff và idempotency thường xuyên bị lệch giữa hai codebase.
- Cùng một nhóm chịu trách nhiệm và có thể test common code trên cả hai targets.
- Adapter native có interface nhỏ, rõ ràng và không kéo platform types vào common layer.

## 5. Bảng so sánh nhanh Flutter, React Native và Kotlin Multiplatform

| Tiêu chí | Flutter | React Native | Kotlin Multiplatform |
| --- | --- | --- | --- |
| Bản chất | UI toolkit + framework + engine | React framework dùng native UI components | Công nghệ chia sẻ code có phạm vi tùy chọn |
| Ngôn ngữ common | Dart | JavaScript/TypeScript | Kotlin |
| UI strategy mặc định | Widget UI dùng chung, Flutter render | React components dùng chung, map sang native components | UI native riêng là lựa chọn phổ biến; Compose Multiplatform là tùy chọn |
| Rendering | Flutter engine vẽ scene; có platform views khi cần native view | Native component tree; Fabric trong New Architecture | Native SwiftUI/UIKit + Android UI hoặc shared Compose UI |
| Native API | Plugin, platform channels, Pigeon/FFI/JNI interop | Native modules/components, TurboModules/Fabric, libraries | Kotlin/Native APIs, source sets, expect/actual, framework interop |
| Chia sẻ business logic | Thường nằm cùng Dart codebase | Thường nằm trong JS/TS modules | Common Kotlin module rõ ràng |
| Giữ nguyên UI native hiện hữu | Có add-to-app, nhưng cần quản lý Flutter engine/module | Có tích hợp từng screen/flow vào app native | Tự nhiên: chia sẻ logic, giữ UI native |
| Phù hợp đội ngũ | Muốn tập trung Dart/Flutter | Có kinh nghiệm React/TS và native integration | Có Kotlin/Android skill, sẵn sàng tích hợp iOS framework |
| Rủi ro chính | Plugin/native view/lifecycle/rendering interop và phụ thuộc Flutter | JS runtime, native dependency compatibility, New Architecture và package ecosystem | Swift interop/build pipeline, ranh giới common/platform và coordination Gradle/Xcode |
| Thích hợp khi | UI/feature parity là ưu tiên, app mới, team muốn một UI system | Team React muốn UI native dùng chung và ecosystem React Native | Muốn chia sẻ logic từng phần, bảo toàn native UX hoặc migrate dần |

**Không đọc bảng này như bảng xếp hạng.** Mỗi dòng phụ thuộc vào phiên bản framework, thư viện thực tế, thiết bị, team và yêu cầu sản phẩm. Ví dụ, “native UI” trong React Native là component được render bằng native platform components; Flutter chủ yếu dùng widget/rendering pipeline của Flutter. Compose Multiplatform chia sẻ UI bằng Compose, còn KMP thuần không buộc thay UI SwiftUI/UIKit.

## 6. Một khung quyết định có thể kiểm chứng

Trước khi chấm điểm framework, nhóm dự án cần trả lời sáu câu hỏi:

1. **Tỷ lệ nghiệp vụ trùng nhau:** Android/iOS có cùng rules và data flow, hay product yêu cầu nhiều khác biệt?
2. **Độ native của UX:** app dùng form/feed/dashboard nhiều hay camera, media, map, Bluetooth, widgets, system extensions và platform-specific navigation?
3. **Mức tích hợp OS:** cần bao nhiêu API native, background task, secure storage, lifecycle hooks và SDK vendor?
4. **Đội ngũ hiện có:** ai bảo trì Kotlin/Swift, Dart, JS/TS, Gradle, Xcode, plugin/native modules và CI?
5. **Tốc độ release:** cần đồng bộ UI/business logic hay cần từng platform phát hành độc lập?
6. **Chi phí vòng đời:** package upgrades, bridge, debugging, test matrix, signing, migration và on-call có thể quản lý không?

### 6.1. Không dùng phần trăm code share làm KPI duy nhất

Ví dụ một team chia sẻ 85% code nhưng 15% còn lại gồm camera, background upload, security và store release. Nếu phần 15% đó tạo phần lớn sự cố, code-share cao không đồng nghĩa tổng chi phí thấp. Ngược lại, KMP có thể chỉ chia sẻ 45% code nhưng 45% đó là business rules có nhiều bug nếu copy; lợi ích vẫn rất lớn.

Nên đo:
- số business rules chỉ có một implementation;
- tỷ lệ regression khác nhau giữa Android/iOS;
- lead time cho feature đồng nhất;
- số native integration failures và thời gian khắc phục;
- thời gian build/test/release cho từng platform;
- chi phí nâng cấp dependency/plugin;
- crash/ANR, startup, memory, frame timing và offline reliability trên thiết bị thật.

### 6.2. Quy tắc chọn sơ bộ

- App mới, UI tương tự trên hai OS, team chấp nhận Dart và muốn một rendering system → đánh giá **Flutter**.
- Team đã có React/TypeScript, muốn UI code dùng chung nhưng vẫn dùng native components, sẵn sàng quản lý native packages → đánh giá **React Native** (thường bắt đầu với framework như Expo).
- Có Android/Kotlin team mạnh, muốn giữ SwiftUI/UIKit và chia sẻ domain/data logic → đánh giá **KMP**.
- Đang có app native lớn và muốn giảm duplication dần → thử **KMP shared logic** hoặc tích hợp Flutter/React Native theo từng screen/flow; không rewrite chỉ vì framework mới.
- Cần trải nghiệm native sâu và gần như mọi feature phụ thuộc SDK OS → native riêng có thể có tổng chi phí thấp hơn.

## 7. Flutter: chia sẻ UI và logic trong một Dart application

Flutter là UI toolkit đa nền tảng. App thường chứa Dart code, Flutter framework, engine và embedder tương ứng với platform. Flutter widget tree mô tả UI; engine xử lý rendering; embedder tích hợp với hệ điều hành về surface, input, accessibility và event loop. App có thể dùng Flutter cho toàn bộ UI hoặc nhúng một Flutter module vào ứng dụng native đang tồn tại. [Flutter architectural overview](https://docs.flutter.dev/resources/architectural-overview).

### 7.1. Mô hình lớp Flutter

~~~text
Dart application
  ├─ Screens / Widgets
  ├─ State management
  ├─ Domain and repositories
  └─ Plugins / interop adapters
          |
Flutter framework
          |
Flutter engine
  ├─ Rendering / text / graphics
  └─ Dart runtime
          |
Android embedder / iOS embedder
          |
Native OS APIs and application lifecycle
~~~

Trong Flutter, UI dùng widget tree chung. Điều đó giúp nhóm phát triển design system và màn hình nhất quán, nhưng **không tự động khiến trải nghiệm giống native ở mọi chi tiết**. Team vẫn phải điều chỉnh safe area, keyboard, text scale, navigation/back behavior, system permission, accessibility và platform conventions.

### 7.2. Một widget dùng chung

~~~dart
import 'package:flutter/material.dart';

class ProofStatusCard extends StatelessWidget {
  const ProofStatusCard({
    super.key,
    required this.status,
    required this.onRetry,
  });

  final String status;
  final VoidCallback onRetry;

  @override
  Widget build(BuildContext context) {
    return Card(
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Text('Trạng thái chứng từ: $status'),
          const SizedBox(height: 8),
          FilledButton(
            onPressed: onRetry,
            child: const Text('Thử đồng bộ lại'),
          ),
        ],
      ),
    );
  }
}
~~~

Widget này có thể được dùng trên Android và iOS, nhưng logic retry vẫn cần đi qua use case/domain coordinator. Không để nút UI tự tạo operation ID mới mỗi lần user tap nếu nghiệp vụ yêu cầu idempotency theo chứng từ.

### 7.3. Điểm mạnh của Flutter

- Một widget/rendering model chung giúp UI consistency và design system dễ tái sử dụng.
- Dart code có thể chứa UI, state, business logic và data layer trong cùng project, thuận tiện cho feature ownership theo vertical slice.
- Flutter hỗ trợ hot reload, widget tests và integration tests trong toolchain.
- Có plugin ecosystem cho camera, storage, notifications, maps, networking; có thể viết plugin native khi package chưa đủ.
- Có thể nhúng Flutter module vào app Android/iOS hiện có bằng add-to-app; không bắt buộc rewrite cả ứng dụng. [Add Flutter to an existing app](https://docs.flutter.dev/add-to-app).

### 7.4. Trade-off cần kiểm tra

- Flutter UI chủ yếu được render bởi Flutter engine, vì vậy cần test semantics, screen reader, text input, platform view và system UI.
- Native views nhúng vào Flutter (ví dụ map view, camera preview hoặc SDK UI) có composition/performance constraints; không giả định platform view tương đương widget thuần. Android/iOS có strategy khác nhau và trade-offs riêng. [Android platform views](https://docs.flutter.dev/platform-integration/android/platform-views), [iOS platform views](https://docs.flutter.dev/platform-integration/ios/platform-views).
- Một plugin phụ thuộc vào maintainer bên ngoài có thể trễ khi OS thay API; kiểm commit, supported versions, issue history và native implementation.
- App lifecycle/background execution vẫn chịu quy tắc Android/iOS. Dart timer không biến background task thành job chạy đúng thời điểm.
- Build Flutter iOS vẫn cần pipeline Apple/Xcode và signing đúng; “một codebase” không loại bỏ release riêng cho iOS.
- Khi cần native SDK đặc thù, nhóm phải duy trì Dart↔native contract và test cả hai implementations.

## 8. Flutter native integration: plugin, platform channel, Pigeon và platform views

Khi API không có sẵn trong Dart package, Flutter có thể giao tiếp với host app. Có nhiều lựa chọn: platform channels cho message passing, Pigeon để sinh bindings typed, FFI cho native C APIs và JNI interop cho Java/Kotlin libraries. Tài liệu Flutter hiện khuyến nghị xem native interop overview và lựa chọn cách phù hợp; platform channels vẫn có ích cho message-based integration/legacy. [Platform channels](https://docs.flutter.dev/platform-integration/platform-channels).

### 8.1. Phân biệt loại tích hợp

| Cơ chế | Dùng khi | Cần lưu ý |
| --- | --- | --- |
| Plugin/package | Chức năng phổ biến, dùng lại giữa app | Pin version, kiểm Android/iOS implementation |
| Method/Event channel | Gửi command/event giữa Dart và native | Serialize payload, thread, error mapping, lifecycle |
| Pigeon | Cần API typed, sinh code cho host/client | Generated code và version phải đồng bộ |
| FFI | Gọi native C/C++ library hoặc API phù hợp | Memory ownership, pointer lifetime, ABI |
| JNI interop | Gọi Java/Kotlin library từ native interop phù hợp | JNI threading/lifecycle và Android-only boundary |
| Platform views | Cần nhúng native UI/control trong Flutter | Composition, accessibility, performance |

### 8.2. Ví dụ platform channel tối giản

~~~dart
import 'package:flutter/services.dart';

class DeviceCapabilities {
  static const _channel =
      MethodChannel('delivery/device_capabilities');

  Future<bool> canScheduleBackgroundUpload() async {
    return await _channel.invokeMethod<bool>(
          'canScheduleBackgroundUpload',
        ) ??
        false;
  }
}
~~~

Đây là interface Dart minh họa. Host Android và iOS phải implement cùng contract, định nghĩa rõ trường hợp unsupported, permission denied, app background, exception và timeout. Không để Dart tự suy “true” khi native callback không trả về.

### 8.3. Platform views và performance

Nếu một SDK bản đồ/camera chỉ cung cấp native view, Flutter có thể nhúng platform view. Điều này có lợi khi cần native SDK/UI sẵn có, nhưng composition strategy ảnh hưởng rendering, transforms, scrolling, accessibility và frame timing. Android có nhiều composition modes; iOS dùng cơ chế khác. Vì vậy, nếu màn Delivery hiển thị bản đồ với nhiều marker và overlay, cần benchmark trên thiết bị mục tiêu, không kết luận từ emulator.

### 8.4. Khi nào Flutter phù hợp?

Flutter thường đáng đánh giá khi:
- app mới hoặc có thể thay UI phần lớn;
- hai platform cần giao diện và hành vi phần lớn tương tự;
- design system custom, form, dashboard, catalog, workflow nghiệp vụ là trọng tâm;
- team muốn sở hữu một UI stack thống nhất;
- các API native quan trọng có plugin tin cậy hoặc có khả năng duy trì plugin nội bộ.

Flutter cần cân nhắc kỹ hơn khi:
- ứng dụng native lớn cần thay từng màn mà không muốn quản lý engine/interop;
- UI phụ thuộc nhiều native SDK controls hoặc system extension;
- team không muốn duy trì Dart/native boundary;
- trải nghiệm platform-specific là lợi thế sản phẩm và không thể ép vào một widget model.

## 9. React Native: dùng React/TypeScript để xây UI bằng native components

React Native đưa mô hình React (components, props, state, hooks) vào ứng dụng mobile. UI được mô tả bằng JavaScript/TypeScript và render thành native platform components như View/Text. Đây là điểm khác Flutter: React Native tập trung vào component/native view tree, trong khi Flutter dùng rendering system của riêng nó cho phần lớn UI. [React Native components](https://reactnative.dev/docs/intro-react-native-components).

### 9.1. Mô hình khái niệm

~~~text
JavaScript / TypeScript
  ├─ React components
  ├─ Hooks and state
  ├─ Domain / data modules
  └─ Native module specifications
          |
React Native runtime and New Architecture
  ├─ JSI
  ├─ Fabric renderer
  └─ Turbo Native Modules
          |
Android native views/APIs    iOS native views/APIs
          |                         |
       Android OS                 iOS OS
~~~

### 9.2. Component dùng chung

~~~tsx
import { Pressable, Text, View } from 'react-native';

type ProofStatusProps = {
  status: string;
  onRetry: () => void;
};

export function ProofStatusCard({
  status,
  onRetry,
}: ProofStatusProps) {
  return (
    <View>
      <Text>Trạng thái chứng từ: {status}</Text>
      <Pressable
        accessibilityRole="button"
        accessibilityLabel="Thử đồng bộ lại chứng từ"
        onPress={onRetry}
      >
        <Text>Thử đồng bộ lại</Text>
      </Pressable>
    </View>
  );
}
~~~

Component có thể dùng chung, nhưng các thành phần native bên dưới vẫn có khác biệt về focus, safe area, navigation, keyboard, accessibility và layout. TypeScript types giúp phát hiện một số lỗi contract khi compile; không thay runtime validation và native tests.

### 9.3. New Architecture: JSI, Fabric và Turbo Native Modules

React Native New Architecture thay mô hình bridge bất đồng bộ cũ bằng cơ chế JSI cho tương tác JavaScript/native, dùng Fabric cho renderer và Turbo Native Modules cho native modules typed/codegen. Mục tiêu là cải thiện interop và mở ra khả năng tích hợp native hiệu quả hơn. [New Architecture](https://reactnative.dev/architecture/landing-page), [Turbo Native Modules](https://reactnative.dev/docs/turbo-native-modules-introduction).

Điều này không có nghĩa mọi call native đều miễn phí hoặc không có lifecycle. JS runtime vẫn cần thời gian chạy; native module vẫn phải xử lý thread, permission, app background, resource release và platform API. Các thư viện cũ có thể dùng interop layer, nhưng cần kiểm compatibility và lộ trình nâng cấp trước khi dựa vào chúng.

### 9.4. Expo và framework cho React Native

React Native khuyến nghị bắt đầu app mới bằng một framework như **Expo**, vì framework cung cấp routing, native modules, project configuration và quy trình build/development tích hợp. Vẫn có thể dùng React Native Community CLI khi có constraints hoặc muốn tự quản lý framework. [React Native environment setup](https://reactnative.dev/docs/environment-setup).

Expo không làm biến mất native layer. Khi dùng SDK/native package cần config plugin, entitlement, custom native code hoặc development build, team vẫn phải hiểu Gradle, Xcode và compatibility matrix. Dịch vụ build/deploy từ hệ sinh thái Expo là lựa chọn workflow, không phải bằng chứng mọi SDK đều hỗ trợ mọi OS version.

### 9.5. Điểm mạnh của React Native

- Phù hợp team đã có React/TypeScript, tooling JavaScript và component architecture.
- UI component tree dùng native components; nhiều interaction có thể dùng platform-native behavior.
- Có native module/component APIs cho SDK không được core cung cấp.
- Có thể tích hợp từng screen hoặc user flow vào app Android/iOS native hiện có.
- Có hệ sinh thái framework, package, navigation, testing và development tools phong phú.

### 9.6. Trade-off cần kiểm tra

- Package có native code phải tương thích React Native version, New Architecture, Android Gradle/Xcode và dependency native.
- JS thread bận có thể làm event handling/business UI chậm; release build và profiler mới phản ánh performance thực. [React Native performance](https://reactnative.dev/docs/performance).
- Dependency graph npm có thể thay đổi nhanh; pin lockfile, review maintenance, security và native build scripts.
- Một số thư viện UI/navigation có behavior khác nhau theo platform; “component dùng chung” không đảm bảo UX/semantics hoàn toàn giống nhau.
- Team cần kiến thức React lifecycle/state, JS runtime, native integration và mobile lifecycle; React web experience đơn thuần chưa đủ cho background/permission.
- Khi tích hợp vào app native hiện hữu, phải quản lý React runtime lifecycle, native navigation và app state. [Integrating with existing apps](https://reactnative.dev/docs/integration-with-existing-apps).

## 10. React Native native integration: TurboModules, Fabric và brownfield screens

Khi JS/TS cần gọi camera, secure storage, Bluetooth, SDK payment hoặc native background API, React Native cung cấp native modules cho logic không có UI và native components cho view native. New Architecture dùng Turbo Native Modules/Fabric; native integration vẫn cần owner ở Android/iOS. [Native Platform](https://reactnative.dev/docs/native-platform).

### 10.1. Contract trước, implementation sau

Ví dụ một module capability cần có contract:

~~~typescript
export type ProofCaptureResult = {
  localProofId: string;
  byteLength: number;
  sha256: string;
};

export interface ProofCapture {
  capture(): Promise<ProofCaptureResult>;
  requestPermission(): Promise<
    'granted' | 'denied' | 'restricted'
  >;
}
~~~

Đây là TypeScript domain contract minh họa, chưa phải TurboModule Codegen spec hoàn chỉnh. Khi chuyển thành TurboModule, dùng đúng schema được hỗ trợ, chạy Codegen và implement host native module cho Android/iOS. Không đưa raw image bytes 18 MiB qua JS bridge nếu chỉ cần opaque local ID và metadata; native file store có thể giữ file và trả reference có scope.

### 10.2. Native module phải chịu trách nhiệm gì?

- Permission prompt và OS settings state.
- Camera session, file creation, background resource lifecycle.
- Secure storage, key lifecycle và access control.
- Mapping native error sang typed result, không chỉ ném chuỗi tùy ý.
- Cleanup/cancel khi Activity/UIViewController/React surface bị destroy.
- Threading và callback ordering; không gọi UI API trên background thread.
- Tests trên cả Android/iOS implementations, không chỉ JS mock.

### 10.3. Tích hợp vào app native đang có

React Native hỗ trợ đưa một view hoặc flow vào ứng dụng Android/iOS hiện hữu. Điều này hữu ích khi team muốn thử một màn onboarding, catalog hoặc workflow mới, trong khi native shell tiếp tục quản lý login, push, app lifecycle và native navigation. Nhưng mỗi ranh giới giữa native và JS runtime cần contract về navigation, authentication context, state restoration, deep link, memory và logging. [Integration with Existing Apps](https://reactnative.dev/docs/integration-with-existing-apps).

### 10.4. Khi nào React Native phù hợp?

React Native thường đáng đánh giá khi:
- team có kinh nghiệm React/TypeScript và muốn dùng component model chung;
- UI phần lớn là screens/forms/lists/content và native components đáp ứng tốt;
- app cần phát triển feature parity nhanh;
- có khả năng kiểm soát native packages và duy trì bridge/module code;
- muốn thêm một số flow vào native app hiện có.

Cần cân nhắc kỹ hơn khi:
- app có nhiều SDK native phức tạp, custom C++/media pipeline hoặc native lifecycle;
- native package phụ thuộc không có maintainer/không hỗ trợ New Architecture;
- JS thread performance, memory hoặc app startup là yêu cầu rất chặt;
- team không có người phụ trách Gradle/Xcode/Swift/Kotlin integration.

## 11. Kotlin Multiplatform: chia sẻ code có chọn lọc, không buộc chia sẻ UI

Kotlin Multiplatform (KMP) là công nghệ để biên dịch và chia sẻ Kotlin code tới nhiều targets. Một shared module có thể chứa model, business rules, networking, serialization, caching, validation và state machine. Android app dùng phần Kotlin/JVM; iOS app tích hợp framework được build từ Kotlin/Native. **UI có thể tiếp tục dùng Jetpack Compose/Android Views và SwiftUI/UIKit**. [Kotlin Multiplatform overview](https://kotlinlang.org/docs/multiplatform/kmp-overview.html).

### 11.1. Source sets

Một project KMP thường có:

| Source set | Mục đích |
| --- | --- |
| `commonMain` | Code không phụ thuộc API riêng một target, chia sẻ cho targets |
| `commonTest` | Tests dùng API multiplatform như `kotlin.test` |
| `androidMain` | Android-specific implementation, có thể dùng Android APIs |
| `iosMain` | iOS-specific implementation, có thể dùng Kotlin/Native interop |
| Target-specific tests | Tests cần Android/JVM hoặc iOS/XCTest-specific behavior |

Code ở platform source set có thể dùng common code; commonMain không được gọi thẳng Android/iOS-only API. Khi một behavior có khác biệt, dùng interface + dependency injection hoặc `expect`/`actual` cho platform implementation. [Project structure](https://kotlinlang.org/docs/multiplatform/multiplatform-discover-project.html), [platform-specific APIs](https://kotlinlang.org/docs/multiplatform/multiplatform-connect-to-apis.html).

### 11.2. Shared domain service không chứa Android/iOS UI

~~~kotlin
data class ProofMetadata(
    val proofId: String,
    val operationId: String,
    val ownerSubject: String,
    val byteLength: Long,
    val checksum: String
)

interface ProofStore {
    suspend fun metadata(proofId: String): ProofMetadata?
    suspend fun markReceiptConfirmed(
        proofId: String,
        receiptId: String
    )
}

interface ProofUploadGateway {
    suspend fun uploadAndGetReceipt(
        metadata: ProofMetadata
    ): String
}

class SyncProofUseCase(
    private val store: ProofStore,
    private val gateway: ProofUploadGateway
) {
    suspend fun execute(proofId: String): String {
        val proof = requireNotNull(store.metadata(proofId))
        val receiptId =
            gateway.uploadAndGetReceipt(proof)
        store.markReceiptConfirmed(proofId, receiptId)
        return receiptId
    }
}
~~~

Đây là ví dụ domain boundary rút gọn. Implementation thực tế phải stream bytes, kiểm owner/account, checksum, idempotency, retry, cancellation và transaction; không tải toàn bộ file 18 MiB vào RAM chỉ để dùng chung code. `ProofStore` có thể được implement riêng bằng Android file/database APIs và iOS FileManager/Core Data/SQLite, trong khi use case giữ chung quy tắc.

### 11.3. Native iOS integration

Shared Kotlin module được build thành framework cho iOS app rồi tích hợp như dependency. Có thể chọn local integration để phát triển trong cùng codebase hoặc remote artifact để tách version/release workflow. Swift/Objective-C interoperability cần được thiết kế có chủ ý: API naming, nullability, generics, suspend/coroutines, error handling và ownership phải dễ dùng từ Swift. [iOS integration methods](https://kotlinlang.org/docs/multiplatform/multiplatform-ios-integration-overview.html).

### 11.4. Điểm mạnh của KMP

- Có thể bắt đầu bằng một module domain nhỏ, không cần thay UI.
- Android/iOS dùng cùng business rules, API models, validation và state machines.
- App native vẫn gọi trực tiếp UIKit/SwiftUI, Android APIs và native SDK.
- Có thể mở rộng dần sang shared data/presentation hoặc Compose Multiplatform.
- Phù hợp khi team muốn giữ ownership native nhưng giảm duplication và drift logic.

### 11.5. Trade-off cần kiểm tra

- iOS build tích hợp Gradle-generated framework với Xcode; CI, caching, framework packaging và Swift interop cần owner rõ.
- Kotlin common code không được sử dụng Java/JVM/Android/iOS API tùy tiện; phải thiết kế abstraction đúng source set.
- Coroutine/Flow interop từ Kotlin sang Swift có thể cần adapter/thư viện bổ trợ và lifecycle cancellation rõ.
- Shared logic không làm native background scheduling giống nhau; Android/iOS vẫn có implementation riêng.
- Nếu chia sẻ quá nhiều interface/expect-actual, module có thể trở thành abstraction maze khó hiểu.
- Nếu team iOS không quen Kotlin, phải đầu tư debugging, code review, API ergonomics và kiến thức Gradle/Kotlin/Native.

## 12. Compose Multiplatform: khi nào KMP chia sẻ cả UI?

KMP tự nó không thay UI native. Nếu team muốn dùng Kotlin cho presentation layer trên Android và iOS, có thể dùng **Compose Multiplatform**. Đây là UI framework declarative nằm trong hệ sinh thái KMP. KMP chia sẻ code; Compose Multiplatform cung cấp lựa chọn chia sẻ UI. JetBrains công bố hỗ trợ iOS của Compose Multiplatform đạt Stable vào năm 2025; tuy nhiên, maturity của từng thư viện, native interop và use case cụ thể vẫn cần đánh giá. [Compose Multiplatform](https://kotlinlang.org/compose-multiplatform/), [KMP FAQ](https://kotlinlang.org/docs/multiplatform/faq.html).

### 12.1. Ba cách dùng

1. **KMP logic only:** Android dùng Compose/Views; iOS dùng SwiftUI/UIKit; common module chia sẻ domain/data.
2. **KMP + Compose shared UI:** screens/components viết bằng Compose, Android/iOS dùng presentation chung.
3. **Hybrid UI:** một số màn native, một số component/screen Compose; tích hợp theo từng vùng có lợi.

### 12.2. Compose Multiplatform phù hợp với loại UI nào?

- Dashboard, feed, catalog, form và internal tools có design system thống nhất.
- Màn cần logic/state chung và cùng một component behavior.
- Team Kotlin có kinh nghiệm Jetpack Compose, sẵn sàng học iOS interop.
- Sản phẩm muốn tăng dần UI sharing nhưng vẫn giữ native entry point/OS integration.

Cần đánh giá kỹ:
- System navigation, back gesture, keyboard, text input, selection, accessibility focus và dynamic type.
- Native view interop, SDK vendor UI, camera preview, map surface, WebView.
- UI behavior khi app vào background/foreground, scene/window lifecycle và restoration.
- iOS-specific patterns như sheets, navigation, share sheet, picker và permission prompts.
- Test thật trên VoiceOver/TalkBack và thiết bị, không chỉ preview.

### 12.3. Không nhầm “Stable” với “mọi thư viện đều hoàn thiện”

Một framework có thể stable nhưng một plugin camera, navigation library, charting component hoặc SDK vendor vẫn có giới hạn riêng. Maturity cần xem theo **use case + library + OS version + team**, không suy từ nhãn framework chung. Compose Multiplatform cũng không loại bỏ Swift/Xcode hay Android native knowledge khỏi team.

## 13. Quyết định phạm vi chia sẻ theo từng lớp của ứng dụng

Không cần chọn một công nghệ cho mọi lớp. Một app có thể dùng Flutter UI nhưng gọi native service cho camera/background; React Native có shared screens nhưng native navigation shell; hoặc KMP chia sẻ domain/data và giữ toàn bộ UI native. Bảng dưới là cách bắt đầu thảo luận, không phải luật cứng.

| Lớp | Flutter | React Native | KMP |
| --- | --- | --- | --- |
| Domain model/validation | Dart shared | TS/JS shared | Common Kotlin |
| API client/serialization | Dart packages/shared | TS packages/shared | Common Kotlin libraries, platform adapters |
| Business state machine | Dart shared | TS/JS shared | Common Kotlin |
| Cache/repository | Shared abstraction, plugin/native storage | Shared JS layer, native storage module | Common interfaces + platform storage or KMP library |
| UI components/screens | Flutter widgets | React components/native views | Native UI or Compose Multiplatform |
| Navigation | Shared routing framework, platform adaptations | React navigation/framework + native integration | Native navigation or shared Compose navigation |
| Camera/biometrics | Plugin/native channel | Native module/package | Native Android/iOS adapter |
| Background scheduling | Plugin plus native scheduler | Native module/background library | Native WorkManager/BGTaskScheduler/URLSession adapter |
| Secure storage | Plugin/native secure store | Native secure storage module | Android Keystore/iOS Keychain adapter |
| App lifecycle | Flutter binding + native hooks | React Native app state + native lifecycle | Native entry points + shared domain state |
| CI/release | Flutter + Gradle/Xcode | Metro/Gradle/Xcode/Expo workflow | Gradle shared framework + native Gradle/Xcode |

### 13.1. Câu hỏi cho mỗi module

Với mỗi module, ghi rõ:
- Có bao nhiêu platform-specific APIs?
- Logic có giống thật hay chỉ giống tên hàm?
- Có cần UI/native view không?
- Data model và error semantics có giống nhau?
- Có cần chạy trong background hoặc process restart?
- Ai chịu trách nhiệm test Android và iOS?
- Nếu dependency ngừng maintenance, team có thể tự sửa adapter không?

### 13.2. Quy tắc giữ interface nhỏ

Một shared abstraction tốt mô tả **khả năng nghiệp vụ** (ví dụ “lưu file chứng từ bền vững” hoặc “yêu cầu upload operation”) chứ không phơi toàn bộ API Android/iOS vào common layer. Tuy nhiên, abstraction không được làm mất capability quan trọng. Nếu iOS và Android có semantics khác nhau, trả về trạng thái khác nhau hoặc capability flags thay vì ép thành một Boolean.

## 14. App lifecycle và background work: nơi khác biệt hệ điều hành quan trọng nhất

Cross-platform framework không thay thế lifecycle của host OS. Android có Activity/Application lifecycle, process death, WorkManager, foreground service và background restrictions; iOS có app/scene lifecycle, BGTaskScheduler, background URLSession và giới hạn thời gian thực thi. Scheduler có quyền trì hoãn task; không nền tảng nào đảm bảo app chạy ngay chỉ vì timer đã đến hạn.

### 14.1. Chia sẻ điều gì?

Có thể chia sẻ:
- State machine `PENDING → ELIGIBLE → UPLOADING → RECEIPT_CONFIRMED`.
- Retry/backoff policy và idempotency operation ID.
- Business deadline, điều kiện nghiệp vụ và reconciliation.
- Mapping server error thành domain result.
- Quy tắc không đánh dấu complete trước authoritative receipt.

Nên giữ native:
- Đăng ký WorkManager/foreground service và constraints Android.
- BGTaskScheduler/background URLSession, scene/lifecycle hooks trên iOS.
- Notification scheduling và xử lý user action.
- Native process restoration, background execution budget và OS-specific recovery.
- Permission/entitlement liên quan tới task và file access.

### 14.2. Interface diễn tả capability thay vì hứa giờ chạy

~~~kotlin
enum class WorkAvailability {
    SCHEDULED,
    DEFERRED_BY_SYSTEM,
    UNSUPPORTED,
    PERMISSION_REQUIRED
}

interface BackgroundSyncScheduler {
    suspend fun requestSync(
        operationId: String
    ): WorkAvailability
}
~~~

Interface trên có thể đặt trong shared domain contract; Android/iOS adapter quyết định cách schedule. `SCHEDULED` chỉ có nghĩa OS đã nhận yêu cầu lập lịch, **không** có nghĩa task đã chạy hoặc receipt đã commit.

### 14.3. Lifecycle của engine/runtime

- Flutter engine có thể sống lâu hơn một screen; add-to-app cần quản lý engine instance, route và state.
- React Native runtime/Native Modules có lifecycle riêng; khi host app nhúng nhiều React surfaces, phải xử lý module invalidation/resource cleanup.
- KMP shared module không thay native app lifecycle; SwiftUI/ UIKit và Android app entry point tiếp tục quản lý scene/activity.
- Shared ViewModel/state cần rõ scope: app-wide, screen, account, session hay operation; không để account A state còn sống sau khi B login.
- Background callback đến muộn phải kiểm lại auth subject, account scope và operation status trước khi ghi UI state.

## 15. Camera, permission, location, notification và native SDK

Các API này có vẻ dễ bọc thành một hàm chung, nhưng permission UX, native view, OS settings, privacy declarations và lifecycle thường khác nhau.

| Capability | Phần có thể chia sẻ | Phần nên giữ native |
| --- | --- | --- |
| Camera | Use case, metadata validation, file naming policy | Camera session, permission prompt, preview, capture lifecycle |
| Photo picker | Kết quả nghiệp vụ/metadata | System picker, URI/URL access, scoped permissions |
| Location | Geofence/business rule, coarse domain model | Location permission, background location, accuracy, OS policy |
| Push notification | Notification payload schema, routing rule | APNs/FCM registration, token lifecycle, notification permission |
| Biometrics | Auth state machine, business authorization | Face ID/Touch ID/BiometricPrompt, key policy |
| Bluetooth/NFC | Protocol/domain parsing nếu giống | Pairing, radio permission, native session/connection |
| Secure storage | Key/value contract, data classification | Android Keystore, iOS Keychain/Secure Enclave |
| Share sheet | Business action | Android Intent chooser, iOS UIActivityViewController/ShareLink |
| Background upload | Retry/idempotency and state machine | WorkManager, URLSession background transfer, BGTaskScheduler |
| Widgets/extensions | Data contract | WidgetKit, App Widgets, app groups, extension lifecycle |

### 15.1. Không biến permission thành một Boolean chung

Ví dụ `hasCameraPermission=true` không đủ diễn đạt tất cả:
- iOS camera permission có thể notDetermined/authorized/denied/restricted;
- Android permission có runtime grant, one-time, denied/permanent-denial-like UX và các OS version differences;
- Photo picker có thể cho truy cập chọn lọc mà không cấp toàn bộ library;
- Background location/notification có flow và disclosure riêng.

Shared code nên nhận một domain result như `CameraAccess.Available`, `NeedsUserAction`, `Denied` hoặc `Unavailable`. Platform adapter chịu trách nhiệm gọi OS API và giải thích cách mở Settings phù hợp.

### 15.2. Vendor SDK không tự động trở thành multiplatform

Một vendor có package Dart/React Native/KMP không có nghĩa native SDK bên dưới hỗ trợ đầy đủ các tính năng giống nhau. Kiểm tra:
- SDK versions và platform versions;
- camera/background callbacks;
- privacy manifest/Data Safety declarations;
- thread safety và process restart;
- offline queue/retention;
- native dependency conflicts và signing;
- plugin maintainer/support window.

### 15.3. Bài học từ file proof 18 MiB

Đừng truyền toàn bộ file ảnh qua UI bridge chỉ để gọi hàm upload. Native file store nên giữ bytes, trả opaque reference/metadata; shared logic điều phối chunking, checksum, operation ID và receipt. Nếu platform plugin trả một file path raw, không đưa path đó sang tài khoản khác hoặc log/analytics; file handle phải có owner và lifetime rõ.

## 16. Offline-first và local storage: chia sẻ state machine, giữ implementation đúng OS

Offline-first thường là một trong những lý do quan trọng để chọn phạm vi chia sẻ. Business state và sync policy có thể giống nhau, nhưng storage durability, encryption, background transfer, file URI, backup/restore và transaction behavior không nhất thiết giống.

### 16.1. Phân chia trách nhiệm

~~~text
Shared domain / use cases
  ├─ Validate proof metadata
  ├─ Assign stable operation ID
  ├─ Track PENDING / UPLOADING / ACK_UNKNOWN
  ├─ Retry same operation idempotently
  ├─ Verify authoritative receipt
  └─ Decide user-facing business state

Native platform adapters
  ├─ Camera and file capture
  ├─ Durable encrypted file persistence
  ├─ Database transaction / outbox
  ├─ Background scheduling / network constraints
  ├─ Secure keys and account scope
  └─ Lifecycle/process restoration
~~~

### 16.2. Các trạng thái không được nhập nhằng

| State | Nghĩa | Có thể dùng chung? |
| --- | --- | --- |
| `CAPTURING` | Camera đang tạo chứng từ | Domain state chung, native capture |
| `STAGED_DURABLE` | File và metadata đã commit bền | State chung, storage adapter riêng |
| `PENDING_OFFLINE` | Chưa có điều kiện upload | Shared policy + native connectivity |
| `UPLOAD_REQUESTED` | OS/app đã yêu cầu upload | Shared intent, native scheduler |
| `UPLOADING` | Request đang chạy | Shared operation state + native task |
| `ACK_UNKNOWN` | Server có thể commit nhưng response mất | Shared reconciliation rule |
| `RECEIPT_CONFIRMED` | Server receipt xác thực và local state commit | Shared business state |
| `FAILED_RETRYABLE` | Có thể retry cùng op ID | Shared retry policy |
| `FAILED_PERMANENT` | User/action cần can thiệp | Shared result, native UX |

### 16.3. Bảo vệ tính bền vững

- Không giữ file 18 MiB duy nhất trong RAM hoặc state object của UI.
- Lưu metadata và file commit có transaction/atomicity phù hợp; nếu app kill giữa hai bước, recovery phải phát hiện orphan file hoặc record thiếu.
- Operation ID phải bền qua process restart và upgrade.
- ACK mất không được tạo operation ID mới; query/reconcile server receipt trước khi tạo side effect mới.
- Encryption-at-rest và key access phải theo native platform; không tự ghi credential vào common preferences.
- Account switch phải detach state của A; B không được mở file, preview, thumbnail hoặc callback A.
- Migration DB/file format phải có rollback/recovery và kiểm chứng trên dữ liệu đã tồn tại.
- Nếu iOS/Android background scheduler trì hoãn, app vẫn phải hiển thị pending trung thực.

### 16.4. Quy tắc đồng bộ chung không phụ thuộc framework

~~~text
1. Load operation and owner from durable local store.
2. Verify current authenticated subject == operation owner.
3. Check network/policy eligibility.
4. Send using the original idempotency key.
5. If response is lost, query/reconcile by the same key.
6. Verify receipt owner and operation ID on server.
7. Commit receipt to local durable store.
8. Update UI only after local commit succeeds.
~~~

Đây là domain flow có thể implement bằng Dart, TypeScript hoặc common Kotlin. Server vẫn là authority về authorization, tenant ownership và receipt uniqueness; client framework không thay thế server enforcement.

## 17. UI, navigation và accessibility: dùng chung màn hình không có nghĩa UX giống nhau

UI sharing giúp consistency, nhưng mỗi OS có platform conventions riêng: back navigation, swipe gestures, modal sheets, keyboard, text selection, focus, safe areas, system bars và accessibility. Một screen trông giống nhau trong screenshot vẫn có thể đọc sai bằng VoiceOver/TalkBack hoặc không hoạt động với dynamic text size.

### 17.1. Kiểm UI theo behavior

| Chủ đề | Android | iOS | Câu hỏi khi dùng shared UI |
| --- | --- | --- | --- |
| Navigation | System Back, predictive back, task stack | Navigation stack, swipe-back, sheets | Back behavior có nhất quán và tự nhiên không? |
| Permission | Runtime prompts/Settings | Usage descriptions/OS prompts/Settings | Denied/restricted/limited được diễn tả đúng không? |
| Keyboard | IME, resize/pan, hardware keyboard | Keyboard safe area, input traits | Focus/scroll/submit có đúng không? |
| Text | Font scale, display size | Dynamic Type, content size category | Layout có vỡ ở cỡ lớn không? |
| Accessibility | TalkBack, accessibility services | VoiceOver, accessibility actions | Semantics, focus order và labels đúng không? |
| System UI | Status/navigation bars, edge-to-edge | Safe areas, status bar, home indicator | Content có bị che/crop không? |
| Share/picker | Android chooser/Photo Picker | Share sheet/Photos picker | Có dùng system UI đúng platform không? |

### 17.2. Checklist accessibility

- Test TalkBack và VoiceOver trên thiết bị, không chỉ kiểm accessibility tree.
- Mỗi control có role/label/hint/value và focus order hợp lý.
- Trạng thái upload thay đổi được thông báo theo mức độ phù hợp, không đọc liên tục gây nhiễu.
- Text scaling/dynamic type không cắt nút “Lưu chứng từ” hoặc “Thử lại”.
- Touch targets đủ lớn; contrast và màu sắc không phải kênh truyền thông duy nhất.
- Navigation và modal có focus restoration sau khi đóng.
- Form error gắn với trường và thông báo cách sửa.
- UI dùng native system picker/permission prompt khi cần thay vì tự vẽ hộp thoại giả lập permission.

Flutter cung cấp semantics và accessibility APIs trong widget system; React Native có `accessibilityLabel`, `accessibilityRole` và native accessibility mappings; native UI trong KMP tận dụng APIs gốc. Dù công nghệ nào, phải test trải nghiệm thật bằng assistive technology. [Flutter accessibility](https://docs.flutter.dev/ui/accessibility), [React Native accessibility](https://reactnative.dev/docs/accessibility).

## 18. Performance: đo trên release build và đúng loại workload

Không thể kết luận Flutter chậm hơn React Native hay KMP nhanh hơn native chỉ từ tên runtime. Performance phụ thuộc workload, UI architecture, native calls, startup, memory, frame scheduling, database, image pipeline, device tier và chất lượng code.

### 18.1. Những phép đo cần tách

| Metric | Đo điều gì? | Cách kiểm |
| --- | --- | --- |
| Cold start | Từ launch đến màn usable | Physical devices, release build |
| Frame time/jank | UI có giữ frame budget không | Scroll, animation, camera preview |
| JS/Dart/Kotlin work | Thread/runtime bị block? | Framework profiler + native profiler |
| Native interop latency | Call/serialization/callback overhead | Trace boundary và payload size |
| Memory peak | Ảnh, lists, engine/runtime, cache | Heap/native memory tools |
| Battery/background | CPU/network/wakeups | Long-running device test |
| Binary size | App + framework + plugins/native deps | Signed artifact size |
| Offline recovery | Resume upload, DB/file migration | Force-stop/reboot/network toggles |
| Accessibility responsiveness | Screen reader/focus/large text | Real device assistive tools |

### 18.2. Các đặc điểm cần hiểu đúng

- **Flutter:** UI render qua Flutter engine; platform views có composition costs và accessibility/performance trade-offs. Dùng profile/release modes phù hợp với câu hỏi đo.
- **React Native:** JS runtime và native components cùng tham gia; New Architecture cải thiện native interop, nhưng JS thread vẫn có thể bị nghẽn. Test release build, không benchmark Metro/dev mode.
- **KMP native UI:** shared Kotlin domain code không thay UI native; Kotlin/Native/JVM code vẫn cần profile. Boundary Kotlin↔Swift và coroutine interop có thể có overhead/ergonomic costs.
- **Compose Multiplatform:** shared UI có lifecycle/rendering và native interop riêng; đo trên iOS/Android thực, không suy từ Android Compose benchmark.
- **Native UI:** không miễn lỗi performance; một SwiftUI/Compose screen có thể chậm do state invalidation, layout, image decode hoặc main-thread work.

### 18.3. Benchmark công bằng

1. Dùng cùng thiết bị/OS, backend, dữ liệu, network và thao tác người dùng.
2. Build release, pin framework/dependency version và tắt dev instrumentation.
3. Đo cold/warm start, median/p95 frame time, memory peak, battery và upload throughput.
4. Test thiết bị thấp cấu hình, không chỉ flagship.
5. Chạy camera/scroll/list 1.000 items/large image/offline queue.
6. Đo cả native integration path; không loại plugin call khỏi benchmark nếu sản phẩm sẽ dùng nó.
7. Ghi phiên bản, commit, build variant và môi trường để tái lập.
8. Đánh giá theo SLO sản phẩm, không theo một số benchmark marketing.

## 19. Team skills, ownership và tổng chi phí sở hữu

Chi phí framework không chỉ là thời gian viết screen đầu tiên. Cần tính cả tuyển dụng, onboarding, review, native integration, dependency upgrades, test lab, CI, debugging và incident response.

### 19.1. Năng lực đội ngũ

| Năng lực | Flutter | React Native | KMP |
| --- | --- | --- | --- |
| Ngôn ngữ chính | Dart | JavaScript/TypeScript, React | Kotlin; Swift/Objective-C ở iOS boundary |
| UI architecture | Widget tree, state management | React component/hook/state | Native UI hoặc Compose |
| Android native | Kotlin/Java khi viết plugin | Kotlin/Java khi viết modules | Kotlin/Android source sets |
| iOS native | Swift/Objective-C cho plugin | Swift/Objective-C cho native modules | Swift/Objective-C cho UI/integration |
| Build system | Flutter CLI, Gradle, Xcode | Node/Metro, Gradle, Xcode; Expo/EAS nếu chọn | Gradle/Kotlin Multiplatform + Xcode |
| Debugging | Dart/Flutter DevTools + native profilers | JS debugger + native profilers | Kotlin/Native/Gradle + Xcode/Android Studio |
| Release owner | Flutter + native signing | JS bundle + native signing | Shared framework version + native app signing |

### 19.2. Không đánh giá theo số người biết framework

Cần xác định ai chịu trách nhiệm cho:
- native crash và lifecycle;
- package/plugin upgrades;
- iOS signing/provisioning và Android signing;
- privacy/permission manifests;
- CI build cache và reproducible build;
- migration database/offline files;
- store release và phased rollout;
- incident sau release.

Nếu team chỉ có web developers và không có ai có thể debug native crash, chọn React Native không làm mất nhu cầu native knowledge. Nếu team Android mạnh Kotlin nhưng iOS team không thể tích hợp framework KMP, shared module có thể làm bottleneck cho release. Nếu Flutter team không có owner cho plugin camera/background, app vẫn bị chặn ở phần native.

### 19.3. TCO model

Có thể so sánh theo chu kỳ 2–3 năm bằng công thức:

\[
TCO = C_{initial} + C_{features} + C_{native\_integration}
+ C_{testing} + C_{release} + C_{maintenance} + C_{incidents}.
\]

Mỗi hạng mục có thể tính person-days, infrastructure cost hoặc risk-adjusted estimate. Không dùng công thức này để tạo con số chính xác giả; dùng nó để làm rõ các nhóm chi phí bị bỏ quên.

### 19.4. Dependency governance

- Pin framework, plugin, npm/Gradle/CocoaPods/SwiftPM dependencies và lockfiles.
- Đánh giá release cadence, security advisories, maintainer activity và native compatibility.
- Theo dõi breaking changes và migration guide.
- Kiểm license, privacy behavior, permissions và data collection của SDK.
- Duy trì SBOM/dependency inventory và owner cho package quan trọng.
- Có fallback/replace plan khi một plugin ngừng support.
- Tránh một package wrapper không có source native rõ ràng cho camera, payment, secure storage hoặc background execution.

## 20. Incremental adoption: không cần rewrite toàn bộ app

Một ứng dụng native hiện hữu có thể thêm cross-platform code theo từng vùng. Flutter có add-to-app; React Native có integration với existing apps; KMP được thiết kế cho chia sẻ module dần. Việc tích hợp từng phần thường giúp team đo được chi phí thật trước khi mở rộng.

### 20.1. Các con đường tích hợp

| Cách | Flutter | React Native | KMP |
| --- | --- | --- | --- |
| Share logic trong app native | Dart package/interoperability hoặc module | JS/TS module trong runtime | Shared Kotlin framework/module |
| Nhúng một screen | Flutter module/engine | React Native view/surface | Compose Multiplatform view hoặc native UI dùng shared logic |
| Chuyển dần nhiều screen | Hybrid navigation/add-to-app | React surfaces trong native navigation | Hybrid native/Compose UI |
| Giữ native shell | Có thể | Có thể | Mô hình tự nhiên |
| Rủi ro lớn | Engine/memory/navigation/interop | Runtime lifecycle/JS bundle/native deps | Framework integration/Swift interop/Gradle-Xcode |

### 20.2. Quy trình migration an toàn

1. Chọn một feature có business boundary rõ và ít rủi ro dữ liệu.
2. Định nghĩa API contract và ownership giữa native shell/shared feature.
3. Không chuyển auth, storage hay navigation cốt lõi cùng lúc nếu chưa có test.
4. Thêm feature mới sau feature flag hoặc rollout ring.
5. Đo startup, memory, navigation latency, crash và user journey.
6. Test cold start, warm start, process death, account switch và deep link.
7. Test store release artifact; debug build không đại diện native dependencies của release.
8. Đánh giá lợi ích sau một chu kỳ release trước khi mở rộng.
9. Có khả năng tắt hoặc quay lại screen native nếu feature regression.
10. Chỉ xóa đường cũ sau khi dữ liệu, telemetry và migration đã được kiểm chứng.

### 20.3. Anti-pattern migration

- Rewrite app vì “một codebase nhìn đẹp hơn”.
- Chuyển UI trước khi biết cách giữ native auth/navigation.
- Cùng lúc đổi database schema, file format, framework và API contract.
- Xóa code native trước khi chứng minh feature parity.
- Chỉ test trên emulator và bỏ qua camera, push, background, biometric, accessibility.
- Tính “100% share” nhưng không có owner cho native plugins và release.

## 21. Chiến lược kiểm thử: common logic không thay native device tests

Một codebase dùng chung có thể làm giảm số test cho business rules, nhưng không giảm nhu cầu test OS-specific behavior. Cần nhiều tầng kiểm thử.

### 21.1. Ma trận theo framework

| Tầng test | Flutter | React Native | KMP |
| --- | --- | --- | --- |
| Pure domain | Dart unit tests | Jest/TS unit tests | `commonTest` với `kotlin.test` |
| UI component | Widget tests | Component tests/React Native Testing Library | Compose UI tests hoặc native UI tests |
| Native adapter | Plugin tests/mocks + native tests | TurboModule/native module tests | `androidUnitTest`/XCTest và adapter tests |
| End-to-end | `integration_test`, native-aware tooling khi cần | E2E framework trên thiết bị/emulator | Android instrumentation + iOS XCTest/UI tests |
| Platform behavior | Permission dialogs, camera, notifications, lifecycle | Cùng OS interactions và native module behavior | Native permission/background/storage behavior |
| Performance | Profile/release build + DevTools/native tools | Release build + JS/native profiler | Native profiler + shared framework boundary |

Flutter phân biệt unit/widget/integration tests; integration_test không tương tác được mọi native platform UI (ví dụ permission dialogs/notifications), nên có thể cần native-aware tooling. React Native có testing overview/Jest và component tests; test rendered behavior theo cách người dùng nhìn/nghe. KMP có commonTest cùng tests platform-specific, ví dụ JUnit/XCTest. [Flutter testing](https://docs.flutter.dev/testing/overview), [React Native testing](https://reactnative.dev/docs/testing-overview), [KMP tests](https://kotlinlang.org/docs/multiplatform-run-tests.html).

### 21.2. Test contract ở ranh giới native

Với mỗi adapter, test:
- permission granted/denied/restricted/notDetermined;
- user đổi Settings trong lúc app background;
- app process bị kill trong khi task đang chờ;
- file lớn, disk full, database migration;
- callback trả về sau account switch;
- network mất sau server commit nhưng trước ACK;
- SDK native lỗi hoặc không có trên thiết bị;
- platform version không hỗ trợ capability;
- cancellation và resource cleanup;
- accessibility focus/keyboard/navigation.

### 21.3. Một logic, hai adapter

Nếu shared use case `SyncProofUseCase` được test một lần trong common layer, vẫn cần tests cho:
- Android `ProofStore` ghi file đúng nơi, dùng URI/permission phù hợp và survive process restart;
- iOS `ProofStore` ghi file đúng container/protection class và survive lifecycle;
- WorkManager và iOS background URLSession/BGTaskScheduler thực thi/reconcile đúng;
- Camera native trả metadata và file reference đúng;
- UI Android/iOS chỉ hiển thị receipt sau local commit và không leak A sang B.

### 21.4. Test trên release build

Debug mode có instrumentation, assertion và runtime behavior khác release. Kiểm startup, memory, rendering, plugin linking, minification/AOT và crash trên signed/release-like artifacts. Với Flutter, phân biệt debug/profile/release; với React Native, đo release build thay vì Metro dev mode; với KMP, build đúng Android/iOS targets và Xcode configuration. Không dùng kết quả unit test common code để tuyên bố native integration đã hoạt động.

## 22. CI/CD và build: “một source” vẫn có hai pipeline platform

Mỗi framework có thể chia sẻ source, nhưng artifact Android/iOS vẫn có dependencies, signing, entitlements, bundle IDs, versioning và store validation riêng.

### 22.1. Pipeline khái niệm

~~~mermaid
flowchart TD
 A["Commit / Pull Request"]
 B["Lint + format + static analysis"]
 C["Common unit/domain tests"]
 D["Android build + adapter tests"]
 E["iOS framework/app build + adapter tests"]
 F["Device / E2E matrix"]
 G["Signed release artifacts"]
 H["Internal / TestFlight / Play testing"]
 I["Phased rollout / production"]
 J["Post-release monitoring"]
 A --> B --> C
 C --> D --> E --> F --> G --> H --> I --> J
~~~

### 22.2. Điểm riêng theo công nghệ

| Build concern | Flutter | React Native | KMP |
| --- | --- | --- | --- |
| Main toolchain | Flutter/Dart SDK | Node/Metro/React Native | Kotlin/Gradle |
| Android artifact | Gradle + Flutter tooling | Gradle + JS bundle | Gradle + Android app + shared module |
| iOS artifact | Xcode + Flutter iOS engine/plugins | Xcode + native deps + JS bundle | Xcode app + KMP iOS framework |
| Dependency manager | pub + native managers | npm/yarn/pnpm + native managers | Gradle + SwiftPM/CocoaPods integration |
| Version pinning | Flutter/Dart/pub lock | RN/Node/JS lockfile + native lockfiles | Kotlin/Gradle/AGP/Xcode + dependency locks |
| CI host | Android build hosts; macOS for iOS signing/build | Android build hosts; macOS for iOS signing/build | Android Gradle host; macOS/Xcode for iOS app build/test |
| Release ownership | Flutter + native signing | JS bundle + native signing | Shared framework version + native app signing |

### 22.3. Release checklist

- Bundle ID/application ID, version/build number và signing identity riêng theo platform.
- iOS archive/provisioning/entitlements và Android keystore/Play App Signing đúng môi trường.
- Native plugins/modules và privacy declarations được đóng gói vào artifact.
- ProGuard/R8/minification, AOT, symbolication/dSYM và source maps được kiểm tra.
- Permissions/background modes/URL schemes/deep links khai đúng.
- Offline data migration được test từ bản đang production.
- Store screenshots, metadata, privacy labels/Data Safety và reviewer account phù hợp.
- TestFlight/internal testing trước rollout.
- Có rollback/feature flag/server mitigation an toàn, không làm mất local data.
- Post-release monitoring phân biệt build, OS, device cohort và framework plugin version.

### 22.4. Đừng đánh đồng build server với quyền phát hành

Một dịch vụ cloud CI có thể build iOS theo workflow của nhà cung cấp, nhưng team vẫn cần quyền truy cập Apple signing assets, certificates/profiles, App Store Connect và trách nhiệm review. Build Android thành công không chứng minh iOS framework đã tích hợp đúng. KMP shared module compile được trên JVM không chứng minh iOS framework hoặc Swift API compile thành công.

## 23. Kiến trúc gợi ý cho Delivery: chia sẻ business core, native boundary rõ ràng

Không có một cấu hình duy nhất cho Delivery. Dưới đây là hai mẫu kiến trúc, mỗi mẫu phù hợp với mục tiêu khác nhau.

### 23.1. Mẫu A: UI dùng chung, native adapter riêng

Có thể dùng Flutter hoặc React Native; Compose Multiplatform cũng có thể được cân nhắc nếu team Kotlin chọn shared UI.

~~~text
Shared UI / Presentation
  ├─ Order screens
  ├─ Proof status
  ├─ Offline queue
  └─ Account navigation
          |
Shared domain/data logic
  ├─ ProofSyncUseCase
  ├─ Operation ID / idempotency
  ├─ API models and validation
  ├─ Tenant-scoped state
  └─ Retry / reconciliation policy
          |
Platform adapters
  ├─ Camera / photo picker
  ├─ File store / secure key
  ├─ Background scheduler
  ├─ Push / local notifications
  └─ OS lifecycle / permission
          |
Android host                    iOS host
~~~

### 23.2. Mẫu B: UI native, shared Kotlin logic

~~~text
Android app
  ├─ Jetpack Compose / Android Views
  ├─ Android lifecycle and WorkManager
  └─ Android storage/camera adapters
          |
       shared Kotlin
  ├─ Domain models
  ├─ Proof state machine
  ├─ API client / validation
  ├─ Idempotency and receipt rules
  └─ Common tests
          |
iOS app
  ├─ SwiftUI / UIKit
  ├─ iOS lifecycle/background URLSession
  └─ iOS storage/camera adapters
~~~

### 23.3. Phân chia trách nhiệm gợi ý

| Thành phần | Chia sẻ? | Lý do |
| --- | --- | --- |
| `ProofMetadata`, `OrderStatus`, validation | Có | Business contract phải nhất quán |
| Retry/backoff/idempotency state machine | Có | Tránh logic khác nhau gây duplicate |
| API error mapping | Có phần lớn | Shared domain outcomes; platform UX khác |
| File persistence | Interface chung, implementation native | File protection, URI, transaction khác |
| Camera capture | Không chia implementation | API/lifecycle/permission khác |
| Background scheduler | Không chia implementation | OS scheduling semantics khác |
| Screen UI | Tùy chiến lược | Shared UI nếu interaction tương tự; native nếu UX khác |
| Notification display | Native adapter | APNs/FCM and OS permission |
| Backend auth/tenant enforcement | Server-owned | Không phụ thuộc framework client |

### 23.4. Invariant không được đặt trong UI framework

- Server xác minh subject/tenant cho mọi request.
- Một operation ID không tạo nhiều authoritative receipts.
- Local file không bị xóa trước khi receipt được xác nhận và retention policy cho phép.
- User A/B state được tách cả ở storage lẫn presentation.
- UI “đã đồng bộ” chỉ xuất hiện khi receipt được xác thực và local state đã commit.
- Không truyền raw proof, token hoặc tenant identifiers vào analytics/debug logs không cần thiết.

## 24. Migration roadmap: chọn phạm vi, đo giá trị, mở rộng có kiểm soát

### 24.1. Giai đoạn 0 — Baseline

- Inventory native modules, dependencies, platform-specific code và release pipeline.
- Đo duplication thực tế ở domain/data rules, không chỉ số dòng.
- Ghi bug divergence Android/iOS, release lead time, crash/ANR, startup, offline recovery.
- Liệt kê các SDK/capabilities có native-only requirements.
- Chọn một feature có ranh giới nhỏ, có test và có thể rollback.

### 24.2. Giai đoạn 1 — Shared domain/data pilot

- Với KMP, chuyển một module validation, pricing, API model hoặc sync state machine vào common code.
- Với Flutter/RN, tạo một feature slice nhưng giữ native shell nếu đang migrate app.
- Định nghĩa typed contracts cho storage/camera/background và error mapping.
- Chạy unit tests common + adapter tests trên Android/iOS.
- Đo thời gian build, debugging, release và chất lượng thực.

### 24.3. Giai đoạn 2 — Shared presentation có chọn lọc

- Chọn một screen/component ít phụ thuộc native UI.
- Test navigation, back gesture, keyboard, accessibility và dynamic text.
- Tích hợp feature flag để có thể quay về màn native.
- So sánh user journey và crash/performance trước/sau.
- Không migrate camera preview/payment/system picker chỉ để tăng code share.

### 24.4. Giai đoạn 3 — Scale hoặc dừng

Mở rộng khi pilot chứng minh:
- giảm duplication và business-rule drift;
- native integrations có owner và tests;
- build/release không trở thành bottleneck;
- user experience và performance đạt SLO;
- đội ngũ có khả năng bảo trì dependency/framework lâu dài.

Dừng hoặc điều chỉnh phạm vi khi:
- shared abstraction buộc code platform-specific trở nên khó hiểu;
- plugin/vendor support không đủ;
- CI build times hoặc iOS interop tạo bottleneck;
- UX regression lớn hơn lợi ích reuse;
- team không thể test native behavior đúng cách.

### 24.5. Tiêu chí hoàn tất migration

Migration không hoàn tất khi chỉ xóa code cũ. Cần chứng minh data migration, account isolation, offline recovery, analytics/diagnostics, accessibility, signing, store release và rollback đã hoạt động ở đúng platform. Chỉ xóa implementation cũ sau khi telemetry và test evidence cho thấy đường mới ổn định qua chu kỳ phát hành thực.

## 25. Scorecard lựa chọn: đánh giá theo dự án và khả năng bảo trì

Một scorecard giúp thảo luận có cấu trúc, nhưng không thay proof-of-concept. Mỗi tiêu chí được chấm 1–5 theo bằng chứng của dự án: 1 = rất yếu/chi phí cao, 3 = chấp nhận được, 5 = phù hợp tốt. Nếu một tiêu chí là **hard constraint** (ví dụ vendor SDK bắt buộc chỉ có native integration), đừng để tổng điểm cao ở tiêu chí khác bù trừ nó.

### 25.1. Trọng số tham khảo

| Tiêu chí | Trọng số ví dụ | Bằng chứng cần thu |
| --- | ---: | --- |
| Native API/lifecycle/background integration | 20% | Camera, Bluetooth, secure storage, background task, extensions |
| Offline/data integrity | 15% | Durable files, transaction, retry, process death, migrations |
| UI/UX parity và native conventions | 15% | Navigation, keyboard, accessibility, system views |
| Năng lực đội ngũ hiện có | 15% | Kotlin/Swift/Dart/TS, build, debugging, ownership |
| Scope logic/UI có thể chia sẻ | 10% | Domain overlap, duplicated rules, platform differences |
| Performance/startup/memory | 10% | Release benchmark, low-end devices, workload |
| Ecosystem/SDK compatibility | 10% | Plugin maturity, support, security, vendor roadmap |
| CI/release/maintenance cost | 5% | Build time, signing, artifact size, upgrade effort |
| **Tổng** | **100%** | Trọng số phải được sản phẩm/team phê duyệt |

### 25.2. Cách chấm để không biến thành cuộc thi framework

1. Chấm **Flutter, React Native, KMP logic-only và KMP+Compose** thành các cấu hình riêng; không gộp KMP với Compose thành một điểm.
2. Ghi lý do và nguồn bằng chứng cho từng điểm, không chấm theo cảm giác.
3. Chỉ chấm 5 khi có proof-of-concept/test evidence hoặc kinh nghiệm production tương đương.
4. Hard constraint có quyền loại một cấu hình dù tổng điểm cao.
5. Thử trên ít nhất một thiết bị Android và một iPhone mục tiêu, release-like build.
6. Tính thêm chi phí giữ native adapters, platform specialists và upgrade work.
7. Nếu hai cấu hình gần điểm nhau, ưu tiên pilot nhỏ, dễ rollback và có thể mở rộng.
8. Đánh giá lại sau 1–2 chu kỳ phát hành, không xem lựa chọn ban đầu là bất biến.

### 25.3. Ma trận câu hỏi cho từng cấu hình

| Câu hỏi | Flutter | React Native | KMP logic-only | KMP + Compose |
| --- | --- | --- | --- | --- |
| Có thể giữ UI native hiện tại không? | Có qua add-to-app, nhưng thêm engine/module boundary | Có qua integration với native app | Có, đây là cách dùng trực tiếp | Có thể kết hợp screen native/shared |
| UI chung nằm ở đâu? | Dart widgets | React components | Không bắt buộc chia sẻ | Kotlin Compose |
| Business logic chung nằm ở đâu? | Dart modules | TS/JS modules | Kotlin common modules | Kotlin common modules |
| Native API integration | Plugin/platform interop | Native modules/components | Native source sets/adapters | Native source sets + Compose interop |
| Ai cần biết native? | Người phụ trách plugins/host app | Người phụ trách modules/host app | iOS/Android integration owners | iOS/Android integration owners + shared UI |
| Rủi ro cần POC | Engine/platform view/plugin | JS/native module compatibility | Swift framework interop/build | UI interop/accessibility/navigation/perf |

### 25.4. Ví dụ quyết định cho ba loại sản phẩm

**Sản phẩm A — Ứng dụng nội bộ nhiều form và dashboard:** UI giống nhau, nhiều biểu mẫu, workflow và data entry, ít SDK đặc thù. Flutter hoặc React Native có thể giảm duplication ở presentation; lựa chọn giữa hai bên phụ thuộc Dart vs React/TS skill, component needs và native package compatibility. Compose Multiplatform cũng đáng xem nếu team Kotlin đã dùng Compose.

**Sản phẩm B — Ứng dụng tài chính cần UI native và bảo mật sâu:** biometric, secure storage, payment SDK, native lifecycle, permission và audit là trọng tâm; domain rules có nhiều logic trùng. KMP logic-only là cấu hình đáng thử để chia sẻ rule mà giữ SwiftUI/UIKit và Android native UI. Native hoàn toàn vẫn là phương án hợp lệ nếu integration/interop không tạo lợi ích.

**Sản phẩm C — App consumer mới, trải nghiệm hình ảnh/brand nhất quán:** UI custom, feature parity quan trọng và team muốn một presentation layer. Flutter có thể phù hợp với widget/rendering model; React Native phù hợp nếu team React và native components đáp ứng design; KMP+Compose phù hợp nếu Kotlin/Compose là năng lực lõi. Phải POC native view, animation, accessibility và release.

## 26. Các mẫu quyết định thường gặp

### 26.1. Khi ưu tiên native UI nhưng muốn bỏ duplication logic

Chọn KMP logic-only làm thử nghiệm:
- đưa validation, API models, retry/idempotency và domain state machine vào common Kotlin;
- giữ native screens và navigation;
- viết adapter riêng cho storage, camera, background scheduling;
- kiểm Swift API ergonomics và Xcode build pipeline;
- mở rộng shared presentation chỉ khi có bằng chứng.

### 26.2. Khi ưu tiên shared UI và team có React experience

Đánh giá React Native + framework như Expo:
- xác định native dependencies và config plugins;
- kiểm New Architecture compatibility;
- kiểm release build trên Android/iOS;
- đo JS thread và native interop;
- duy trì native owners cho permission, background, signing và debugging.

### 26.3. Khi muốn custom UI đồng nhất và một Dart stack

Đánh giá Flutter:
- xây widget design system;
- kiểm platform views/SDK UI và camera preview;
- kiểm semantics, VoiceOver/TalkBack, keyboard và safe areas;
- thử add-to-app nếu app native hiện hữu;
- benchmark profile/release trên low-end devices.

### 26.4. Khi muốn shared UI bằng Kotlin

Đánh giá KMP + Compose Multiplatform:
- phân chia shared logic và shared UI modules;
- giữ native entry points, permissions và background APIs;
- POC Swift interop, native navigation, UIKit/SwiftUI interop;
- test accessibility và platform-specific patterns;
- pin Kotlin/Compose/Xcode versions và kiểm CI.

### 26.5. Khi nên giữ native hoàn toàn

Native vẫn có thể là lựa chọn tối ưu khi:
- phần lớn feature dùng sâu API OS và native SDK;
- UX từng platform là lợi thế cạnh tranh;
- hai nhóm native đã có kiến trúc, test và release pipeline tốt;
- chi phí tạo/duy trì cross-platform boundary lớn hơn duplication;
- vendor/platform changes yêu cầu phản ứng nhanh ở native code.

### 26.6. Khi nào nên dùng kiến trúc lai?

Kiến trúc lai có ích khi:
- một số module domain/data trùng, nhưng UI khác nhiều;
- app hiện hữu cần migration từng screen;
- một flow có thể chia sẻ, trong khi camera/payment/settings vẫn native;
- nhóm muốn thử framework trước khi commit toàn sản phẩm;
- platform-specific release cadence cần giữ độc lập.

Kiến trúc lai không tự nhiên rẻ hơn: nó có thể thêm runtime, navigation boundary, multiple toolchains và ownership phức tạp. Chỉ áp dụng khi ranh giới rõ và lợi ích có thể đo.

## 27. Ma trận 48 tình huống lựa chọn và kiểm thử phạm vi chia sẻ

Ma trận **CP-01…CP-48** là kế hoạch phân tích/kiểm thử. Các dòng độc lập trừ khi nêu chuỗi phụ thuộc. Fixture Delivery dùng Android/iOS, A/org-1/order73 và B/org-2/order91, proof 18 MiB, op-73 và receipt BB-73. Kết quả kỳ vọng là tiêu chí thiết kế, **không phải test đã chạy**.

| ID | Tình huống | Tiêu chí lựa chọn/kiểm chứng |
| --- | --- | --- |
| **CP-01** | App mới, UI gần như giống nhau, team Dart mạnh | Flutter là ứng viên; POC widgets, platform views và release |
| **CP-02** | App mới, team React/TS mạnh | React Native + framework như Expo là ứng viên; kiểm native dependencies |
| **CP-03** | Team Kotlin mạnh, iOS team giữ SwiftUI | KMP logic-only phù hợp để pilot |
| **CP-04** | Cần chia sẻ cả UI bằng Kotlin | Đánh giá KMP + Compose Multiplatform, không nhầm với KMP core |
| **CP-05** | Hai UI cần khác sâu theo OS | Native UI hoặc KMP logic-only; không ép shared screen |
| **CP-06** | Nhiều business rules bị lệch giữa hai app | Chia sẻ domain validation/state machine |
| **CP-07** | Native app hiện hữu, muốn thêm một flow | So Flutter add-to-app, RN integration và KMP module |
| **CP-08** | App có nhiều native screens, chỉ muốn chia sẻ API/domain | KMP logic-only hoặc shared library phù hợp |
| **CP-09** | Team không có owner Gradle/Xcode | Chưa GO cho bất kỳ lựa chọn nào; bổ sung ownership trước |
| **CP-10** | App có camera preview phức tạp và vendor SDK native | POC native view/plugin/module, frame timing và lifecycle |
| **CP-11** | Dùng camera capture nhưng preview đơn giản | Có thể dùng plugin/native module; kiểm permission/file lifecycle |
| **CP-12** | App cần Bluetooth/NFC và background connection | Native adapters; kiểm vendor support từng OS |
| **CP-13** | Cần Face ID/Touch ID và Android BiometricPrompt | Business auth flow có thể chung, prompt/key implementation native |
| **CP-14** | Photo picker chỉ cần chọn file | Dùng system picker; shared contract trả opaque file reference |
| **CP-15** | Background upload có deadline | State machine chung, scheduler và transfer native |
| **CP-16** | Muốn timer Dart/JS chạy khi app đóng | Sai giả định; dùng OS scheduler và kiểm constraints |
| **CP-17** | Offline proof 18 MiB | Shared sync policy, native durable storage/streaming |
| **CP-18** | Muốn truyền toàn bộ ảnh 18 MiB qua UI bridge | Không nên; native file store + opaque handle/chunk stream |
| **CP-19** | Server commit nhưng ACK mất | Shared idempotency/reconciliation logic, same op ID |
| **CP-20** | Retry op-73 tạo 2 BB-73 | Integrity defect; test common use case và server contract |
| **CP-21** | B xem được thumbnail A do cache chung | P0 isolation defect; scope storage/cache by subject |
| **CP-22** | A logout, callback native về sau | Check owner/session epoch trước update shared state |
| **CP-23** | App bị process death khi upload | Test durable state/restart recovery trên hai OS |
| **CP-24** | DB schema thay đổi khi update | Migration/recovery riêng theo storage engine |
| **CP-25** | Native SDK chỉ hỗ trợ một OS version | Isolate capability and graceful unsupported path |
| **CP-26** | Flutter platform view bị jank khi scroll | Benchmark composition mode hoặc thay native integration |
| **CP-27** | React Native JS thread block do parse ảnh lớn | Chuyển processing sang native/worker, profile release |
| **CP-28** | KMP shared logic nhưng Swift API khó dùng | Điều chỉnh API/interoperability boundary; giữ UI native |
| **CP-29** | Compose Multiplatform screen thiếu VoiceOver semantics | Accessibility release blocker cho screen đó |
| **CP-30** | RN component không có accessibility label/role | Sửa semantics và test TalkBack/VoiceOver |
| **CP-31** | Flutter custom widget không có semantics | Thêm Semantics/labels/actions và screen-reader test |
| **CP-32** | Dynamic Type/font scale làm nút bị cắt | Test large text và responsive layout từng OS |
| **CP-33** | Android Back và iOS swipe-back có behavior khác | Navigation policy/adapter rõ, không giả định cùng gesture |
| **CP-34** | Push token và notification action | Payload/business route có thể chung, APNs/FCM lifecycle native |
| **CP-35** | App cần share sheet | Shared business action, native system share UI |
| **CP-36** | iOS framework KMP build fail trong CI | Kiểm Xcode/Gradle framework integration và host architecture |
| **CP-37** | Android build pass, iOS chưa build | Chưa đủ evidence; không gọi cross-platform release ready |
| **CP-38** | RN library cũ chưa hỗ trợ New Architecture | Kiểm interop/upgrade/fork/replace trước chọn |
| **CP-39** | Flutter plugin ít maintainer | Kiểm native source, support window và fallback |
| **CP-40** | KMP library không có API iOS cần thiết | Dùng platform source set/adapter hoặc chọn library khác |
| **CP-41** | Muốn chia sẻ domain logic nhưng không UI | KMP logic-only hoặc package shared phù hợp |
| **CP-42** | Muốn thống nhất UI design system, ít native views | Flutter/RN/Compose Multiplatform POC theo team skill |
| **CP-43** | Store release cadence khác nhau | Giữ versioning/pipeline và native signing ownership riêng |
| **CP-44** | Team chỉ benchmark debug build | Không hợp lệ; đo release/profile trên thiết bị thật |
| **CP-45** | Unit tests common pass, native adapter chưa test | Chưa GO; bổ sung device/integration tests |
| **CP-46** | Muốn migration không downtime | Chia module/screen theo feature flag, backward-compatible contracts |
| **CP-47** | Tổng code share tăng nhưng incident/native bugs tăng | Đánh giá lại boundary; không tối ưu tỷ lệ share |
| **CP-48** | POC cho thấy native API boundary khó duy trì | Giảm scope chia sẻ hoặc giữ native; không ép chọn framework |

### 27.1. Nhóm coverage

| Nhóm | Cases | Evidence |
| --- | --- | --- |
| Strategy/team | CP-01…CP-09 | Decision scorecard, skills/ownership, pilot |
| Native features/lifecycle | CP-10…CP-16 | Camera, Bluetooth, permission, background test |
| Offline/data/security | CP-17…CP-24 | File durability, idempotency, A/B isolation, migrations |
| UI/performance/accessibility | CP-25…CP-35 | Device profiling, screen readers, navigation |
| Ecosystem/build/release | CP-36…CP-45 | Native CI, SDK compatibility, release artifacts, tests |
| Migration/decision review | CP-46…CP-48 | Rollback plan, TCO evidence, architecture review |

### 27.2. Test evidence record chưa chạy

~~~json
{
  "caseId": "CP-17",
  "project": "Delivery",
  "framework": "NOT_SELECTED",
  "androidBuild": "NOT_BUILT",
  "iosBuild": "NOT_BUILT",
  "deviceMatrix": [],
  "expected": "Proof file remains durable and sync uses stable operation id",
  "actual": null,
  "status": "NOT_RUN",
  "evidence": null
}
~~~

Không ghi PASS chỉ vì kiến trúc trên giấy có adapter interface. Test phải gắn framework/version, commit, native dependency, OS/device, test data và outcome thực.

## 28. Bài thực hành: chọn phạm vi chia sẻ cho Delivery và các sản phẩm khác

### 28.1. Dữ kiện D1–D5 độc lập

Mỗi nhánh **P01–P20 độc lập** trừ khi ghi rõ dùng chung dữ kiện. Đây là fixture học tập, không phải dữ liệu production.

**D1 — Team và app hiện tại:**

~~~text
Delivery has native Android (Kotlin + Jetpack Compose)
and native iOS (Swift + SwiftUI) apps.
The two teams implement the same order validation,
proof sync state machine, and retry/idempotency rules.
The UI and native camera/background APIs differ.
Android team has 4 Kotlin developers.
iOS team has 3 Swift developers.
There is no Dart or React/TypeScript specialist yet.
The team can add one platform engineer but not two.
~~~

**D2 — Native integration:**

~~~text
App needs:
- Camera capture and photo picker.
- Durable encrypted 18 MiB offline proof.
- File size: 1 MiB = 1,048,576 bytes; chunk size = 256 KiB.
- Background upload with OS-controlled scheduling.
- APNs/FCM notifications and deep links.
- Keystore/Keychain for protected credentials.
- VoiceOver and TalkBack.
- Existing native login/navigation shell.
~~~

**D3 — Build/release constraints:**

~~~text
Android builds run on Linux CI using Gradle.
iOS archive/signing/tests require macOS + Xcode.
Store releases are owned separately by each platform team.
A shared module must not block one platform's hotfix release.
Native SDK versions can differ by platform.
~~~

**D4 — Business integrity:**

~~~text
A/org-1 owns order73 and proof-73 (18 MiB).
B/org-2 owns order91 and cannot read order73.
Upload uses stable op-73 and server receipt BB-73.
ACK may be lost after server commit.
No framework may bypass backend tenant authorization.
~~~

**D5 — Candidate approaches:**

~~~text
A. Flutter app with shared Dart UI/domain, native plugins.
B. React Native + Expo/TypeScript UI/domain, native modules.
C. KMP logic-only; keep Compose and SwiftUI native.
D. KMP + Compose Multiplatform for shared UI, native adapters.
E. Keep native apps and extract shared server/API contracts only.
No actual POC scores or benchmark results are provided.
~~~

### 28.2. Hai mươi nhánh câu hỏi

| Nhánh | Input | Câu hỏi |
| --- | --- | --- |
| **P01 — D1** | Logic trùng, UI khác, team Kotlin/Swift native | Lớp nào nên chia sẻ đầu tiên? |
| **P02 — D1/D2** | Camera/background native sâu | Có nên bắt đầu bằng shared UI toàn bộ không? |
| **P03 — D1** | Không có Dart/React specialist, chỉ thêm được 1 engineer | Framework skill nào là chi phí bổ sung? |
| **P04 — D1/D3** | iOS hotfix không được chờ Android build | Kiến trúc cần giữ ranh giới nào? |
| **P05 — D2** | File proof 18 MiB, chunk 256 KiB | Tính bytes/chunks; nên truyền qua UI bridge hay dùng opaque file handle? |
| **P06 — D2/D4** | Retry upload và ACK lost | Logic nào cần dùng chung? |
| **P07 — D4** | B truy cập order73 | Framework client có thể thay server authorization không? |
| **P08 — D2** | Background upload | Có thể dùng một Dart/JS/Kotlin timer đảm bảo chạy ở cả hai OS không? |
| **P09 — D2** | Keystore/Keychain | Chia sẻ interface hay implementation? |
| **P10 — D2** | APNs/FCM | Phần nào chung, phần nào native? |
| **P11 — D2** | VoiceOver/TalkBack | Shared UI có tự đảm bảo accessibility không? |
| **P12 — D5-A** | Flutter candidate | Các rủi ro native nào cần POC? |
| **P13 — D5-B** | React Native + Expo candidate | Expo có loại bỏ nhu cầu native knowledge không? |
| **P14 — D5-C** | KMP logic-only | Vì sao phù hợp với baseline hiện tại? |
| **P15 — D5-D** | KMP + Compose | Điều gì cần chứng minh trước khi thay SwiftUI? |
| **P16 — D5-E** | Giữ native, share API contract | Khi nào đây là quyết định tốt? |
| **P17 — D3** | Android CI Linux, iOS macOS/Xcode | Shared source có nghĩa chỉ cần một pipeline không? |
| **P18 — D1/D5** | Chưa có POC/benchmark | Có thể chọn framework theo phần trăm code share dự đoán không? |
| **P19 — D5** | Muốn migration từng phần | Cấu hình nào có ranh giới increment rõ? |
| **P20 — D1–D5** | Phải đưa ra quyết định đầu tiên | Đề xuất pilot, tiêu chí GO/NO_GO và evidence cần thu? |

### 28.3. Bài nộp mở rộng

1. Vẽ layer map của Delivery: UI, domain, data, storage, native APIs, lifecycle, build/release.
2. Viết decision scorecard cho Flutter, React Native, KMP logic-only, KMP+Compose và native.
3. Tách domain rules thành common contract; định nghĩa platform adapters.
4. Thiết kế file proof store không copy 18MiB qua UI bridge.
5. Viết sync state machine giữ op-73 qua retry và ACK unknown.
6. Viết test server B→order73=403 và one BB-73 per operation.
7. Thiết kế background scheduler adapter Android/iOS.
8. Thiết kế permission results có denied/restricted/needs-settings/unsupported.
9. Tạo UI prototype trên từng platform và test VoiceOver/TalkBack.
10. Benchmark cold start, frame time, memory và camera preview ở release build.
11. Tạo Flutter platform channel/Pigeon prototype hoặc React Native TurboModule prototype.
12. Tạo KMP commonMain + androidMain + iosMain sample.
13. Kiểm Swift interop và Xcode framework build.
14. Viết common unit tests và native adapter tests.
15. Kiểm plugin/native SDK compatibility, license và maintenance.
16. Thiết kế CI tách Android và iOS artifacts.
17. Lập migration/rollback strategy bằng feature flag.
18. Tính TCO 2–3 năm gồm upgrade, native work, CI, QA và incidents.
19. Định nghĩa post-release SLI cho proof durability và receipt correctness.
20. Viết architecture decision record (ADR) nêu quyết định, alternatives, trade-offs và revisit trigger.

### 28.4. Đáp án tự đối chiếu

| Nhánh | Đáp án |
| --- | --- |
| **P01** | Bắt đầu với domain validation, API models, sync state machine và idempotency; UI giữ native |
| **P02** | Không mặc định; camera/background là native-heavy, thử native adapters trước khi chia UI |
| **P03** | Flutter cần Dart/Flutter expertise; RN cần React/TS/JS + native; KMP tận dụng Kotlin nhưng vẫn cần iOS integration |
| **P04** | Tách shared module/artifact và native app release; shared code không được khóa hotfix native |
| **P05** | 18 MiB = 18.874.368 bytes; 256 KiB/chunk = 72 chunks. Native file store giữ bytes; shared logic dùng opaque ID/metadata và streaming |
| **P06** | Stable operation ID, retry/backoff, ACK-unknown reconciliation, receipt state machine |
| **P07** | **Không**; backend là authority, B→73 phải 403 ở server |
| **P08** | **Không**; OS có thể trì hoãn task, cần WorkManager/BGTaskScheduler/URLSession adapters |
| **P09** | Shared secure-storage interface/data classification; Keychain/Keystore implementation native |
| **P10** | Notification payload/deep-link domain mapping có thể chung; APNs/FCM token, permission và callbacks native |
| **P11** | **Không**; semantics/focus/labels/gesture phải test VoiceOver và TalkBack |
| **P12** | Plugin coverage, engine/add-to-app, platform views, native lifecycle, camera/background, accessibility, iOS signing |
| **P13** | **Không**; Expo giúp workflow nhưng custom native packages/config, Gradle/Xcode và release vẫn cần knowledge |
| **P14** | Vì logic trùng, UI và native APIs khác, KMP chia sẻ domain mà giữ native UX |
| **P15** | Native navigation, screen-reader behavior, UIKit/SwiftUI interop, performance, app lifecycle và release POC |
| **P16** | Khi native apps tốt, UI khác sâu và chỉ API/domain contract có thể dùng chung hoặc server là source of truth |
| **P17** | **Không**; Android Gradle và iOS Xcode/signing/device tests vẫn tách |
| **P18** | **Không**; cần POC, dependency audit, release benchmark và TCO evidence |
| **P19** | KMP module logic-only hoặc Flutter/RN add-to-app/integration từng screen; chọn theo boundary và team |
| **P20** | Pilot domain module nhỏ, giữ native shell, test A/B/op-73/proof 18 MiB, iOS/Android build, accessibility/perf; GO chỉ khi evidence đạt |

### 28.5. Rubric

- **Phạm vi chia sẻ và đúng khái niệm (30%)**: phân biệt Flutter/RN/KMP/Compose và ranh giới native.
- **Mobile integration và data integrity (30%)**: lifecycle, permission, offline, secure storage, idempotency, A/B.
- **Testing/build/release (25%)**: Android+iOS native tests, CI, signing, accessibility, performance.
- **Decision quality (15%)**: TCO, team skill, alternatives, rollback và revisit triggers.

Không có một đáp án duy nhất cho P20. Bài đạt khi người học nêu được **vì sao chọn phạm vi chia sẻ**, phần nào giữ native, rủi ro nào phải POC và bằng chứng nào khiến team thay đổi quyết định.

## 29. Runbook chọn công nghệ và checklist trước khi commit kiến trúc

### 29.1. Quy trình 15 bước

1. **Mô tả sản phẩm:** Android/iOS versions, audience, workflows, offline requirements, accessibility, target devices.
2. **Vẽ user journeys:** login, permission, camera, save proof, offline, sync, receipt, account switch, notification/deep link.
3. **Inventory native APIs/SDK:** camera, maps, BLE/NFC, payment, biometrics, push, file protection, background work, widgets/extensions.
4. **Đo duplication:** business rules, API/data models, validation, state machine và tests đang bị copy ở đâu.
5. **Đo khác biệt UX:** navigation, forms, keyboard, system sheets, accessibility, platform-specific behavior.
6. **Ghi constraints:** release cadence, store policy, CI host, signing, vendor SDK support, native hotfix.
7. **Chọn phạm vi thử:** domain only, shared UI component, one screen hay full UI.
8. **Tạo prototype native boundary:** một capability rủi ro cao như camera/file/background/secure storage.
9. **Kiểm team skill/owner:** Dart, React/TS, Kotlin, Swift, Gradle, Xcode, native modules/plugins.
10. **Chạy test logic:** common/domain unit tests, contract tests và migration tests.
11. **Chạy native tests:** permission/lifecycle/process death/background/file/notifications/accessibility.
12. **Benchmark release-like build:** startup, memory, frame time, large file, camera preview và low-end devices.
13. **Kiểm CI và signing:** Android artifact, iOS archive, store metadata, symbols, privacy manifests và reproducibility.
14. **So sánh TCO:** build/QA/maintenance/upgrades/incidents/on-call trong horizon 2–3 năm.
15. **Ghi ADR và quyết định:** scope, alternatives, evidence, risks, rollback, owner, success criteria và revisit date.

### 29.2. Checklist architecture review

- [ ] Đã phân biệt KMP core với Compose Multiplatform.
- [ ] Đã nêu rõ UI nào dùng chung và UI nào native.
- [ ] Domain rules có source of truth và tests chung.
- [ ] Shared code không gọi trực tiếp API Android/iOS-only.
- [ ] Native adapters có contract typed và mapping errors/capabilities rõ.
- [ ] Camera/permission/file/background/secure storage có native owner.
- [ ] Offline proof 18 MiB không phải đi qua UI bridge toàn bộ bytes.
- [ ] Retry giữ op-73, ACK unknown có reconciliation, server one BB-73.
- [ ] Backend B→order73=403; UI/cache không leak dữ liệu A.
- [ ] App lifecycle/process death/account switch được test.
- [ ] OS background scheduler được xem là best-effort theo policy, không hứa thời gian chạy.
- [ ] Plugin/native SDK có supported versions, maintenance owner và fallback.
- [ ] New Architecture compatibility được kiểm với React Native packages.
- [ ] Flutter platform views/native interop được benchmark nếu có.
- [ ] KMP Swift API và Gradle/Xcode integration được build/test.
- [ ] Compose shared UI đã test VoiceOver/TalkBack, navigation và UIKit interop.
- [ ] Accessibility semantics, dynamic text, focus order và touch targets được test trên thiết bị.
- [ ] Performance benchmark dùng release/profile builds và cùng workload.
- [ ] Android/iOS CI artifacts/signing/release vẫn có ownership riêng.
- [ ] Migration có feature flag/rollback và data compatibility.
- [ ] Dependency lockfiles/SBOM/security review có trong pipeline.
- [ ] Test matrix bao gồm OS versions, device tiers, network/offline và permission states.
- [ ] Architecture decision record có trade-offs, alternatives và revisit triggers.
- [ ] Không dùng tỷ lệ code share làm tiêu chí GO duy nhất.
- [ ] Có người trực native để xử lý crash, signing, store rejection và OS changes.

### 29.3. Anti-pattern và cách sửa

| Anti-pattern | Vấn đề | Cách sửa |
| --- | --- | --- |
| “100% share là tốt nhất” | Tối ưu chỉ số không gắn outcome | Share theo business value và TCO |
| “KMP là framework UI giống Flutter” | Nhầm code-sharing core với Compose UI | Chọn KMP logic-only hoặc KMP+Compose riêng |
| “React Native chỉ là webview” | Mô tả sai native component model | Hiểu native views, JSI, Fabric, TurboModules |
| “Flutter UI là native widgets” | Nhầm Flutter rendering với native component tree | Đánh giá engine/semantics/platform views |
| “Có plugin là xong native API” | Plugin có thể thiếu lifecycle/OS coverage | Audit source, versions, tests và owner |
| “Timer chạy nền đúng giờ” | OS scheduling bị giới hạn | Dùng scheduler native và reconcile |
| “Permission là Boolean” | Mất trạng thái restricted/denied/limited | Typed state và platform adapter |
| “Shared state có thể dùng chung mọi account” | A/B data leak | Subject-scoped store/cache/session |
| “Gửi file lớn qua UI bridge” | Memory/copy overhead và leak | Native file handle/streaming |
| “Common unit tests pass là đủ” | Chưa test native integration | Native device/instrumentation tests |
| “Android build pass chứng minh iOS OK” | Toolchain/dependency khác | Xcode archive/framework tests |
| “Debug benchmark đại diện release” | Runtime/dev instrumentation khác | Profile/release build |
| “Stable framework nghĩa mọi package stable” | Plugin/vendor maturity khác nhau | Audit từng dependency |
| “Thêm cross-platform screen là migration xong” | Navigation/runtime/state boundaries chưa rõ | Brownfield integration tests |
| “Shared abstraction che mọi khác biệt” | Capability bị mất hoặc sai semantics | Expose platform capability/error states |
| “Store release chỉ cần một pipeline” | Signing/provisioning/artifacts riêng | Native platform pipelines and owners |
| “Chọn theo demo đầu tiên” | Không test offline, background, security | POC theo highest-risk journeys |
| “Xóa native code ngay sau pilot” | Khó rollback, data migration chưa kiểm | Giữ compatibility cho tới khi release evidence đủ |

### 29.4. Mẫu Architecture Decision Record (ADR)

~~~markdown
# ADR-XXX: Cross-platform scope for Delivery

## Context
- Platforms and supported OS versions:
- Current native architecture:
- Shared business rules:
- Native APIs / SDKs / offline requirements:
- Team skills and release constraints:

## Decision
- Selected approach:
- Shared layers:
- Native layers:
- Framework and dependency versions:

## Alternatives considered
- Flutter:
- React Native:
- KMP logic-only:
- KMP + Compose Multiplatform:
- Fully native:

## Evidence
- POC commit/build:
- Device matrix:
- Performance results:
- Accessibility results:
- Native integration tests:
- CI/signing/release results:
- TCO estimate:

## Risks and mitigations
- Plugin/vendor lifecycle:
- Swift/Kotlin/JS/Dart ownership:
- Offline data and migrations:
- Release/rollback:

## Revisit triggers
- OS/API changes:
- Team skill changes:
- Plugin support changes:
- User-impact/performance SLO regressions:
- Maintenance cost:
~~~

### 29.5. Điều kiện GO/NO_GO cho pilot

**GO** khi:
- pilot feature có boundary và owner;
- domain contract rõ, tests độc lập;
- native adapters có implementation cho hai platform;
- release-like builds thành công và device tests đạt;
- accessibility/offline/lifecycle/performance đạt SLO;
- rollback và data migration được kiểm chứng.

**NO_GO** khi:
- native API bắt buộc chưa có support/owner;
- file/offline data có nguy cơ mất hoặc leak giữa accounts;
- iOS build/signing không thể lặp lại;
- plugin quan trọng không có maintenance path;
- team không thể debug native failure;
- performance/accessibility regression vượt ngưỡng;
- chỉ có demo/debug build mà không có release/device evidence.

## 30. Tài liệu chính thức, câu hỏi tự đánh giá và kết luận

### 30.1. Flutter

- Flutter — [Architectural overview](https://docs.flutter.dev/resources/architectural-overview): framework layers, engine, embedder, rendering và native integration.
- Flutter — [Add Flutter to an existing app](https://docs.flutter.dev/add-to-app): tích hợp Flutter module vào Android/iOS app native, multi-engine và hybrid navigation.
- Flutter — [Platform channels](https://docs.flutter.dev/platform-integration/platform-channels): giao tiếp Dart với host platform; xem native interop/Pigeon/FFIgen/JNIgen theo use case.
- Flutter — [Android platform views](https://docs.flutter.dev/platform-integration/android/platform-views): composition strategies, accessibility và performance trade-offs.
- Flutter — [iOS platform views](https://docs.flutter.dev/platform-integration/ios/platform-views): native UIView/SwiftUI embedding và lifecycle.
- Flutter — [Testing overview](https://docs.flutter.dev/testing/overview): unit, widget, integration và giới hạn native platform UI.
- Flutter — [Accessibility](https://docs.flutter.dev/ui/accessibility): semantics, TalkBack/VoiceOver, contrast, touch targets và scaling.
- Flutter — [Build modes](https://docs.flutter.dev/testing/build-modes): debug, profile và release mode.

### 30.2. React Native

- React Native — [Get started](https://reactnative.dev/docs/environment-setup): framework recommendation và Expo workflow.
- React Native — [Core components](https://reactnative.dev/docs/intro-react-native-components): React components và native UI building blocks.
- React Native — [New Architecture](https://reactnative.dev/architecture/landing-page): JSI, Fabric và native interoperability.
- React Native — [Native Platform](https://reactnative.dev/docs/native-platform): native modules và native components.
- React Native — [Turbo Native Modules](https://reactnative.dev/docs/turbo-native-modules-introduction): typed specs, Codegen và host implementation.
- React Native — [Integration with existing apps](https://reactnative.dev/docs/integration-with-existing-apps): thêm React Native screen/flow vào native Android/iOS app.
- React Native — [Performance](https://reactnative.dev/docs/performance): JS thread, native UI thread và release-build profiling.
- React Native — [Testing overview](https://reactnative.dev/docs/testing-overview): unit/component testing và test theo hành vi người dùng.
- React Native — [Accessibility](https://reactnative.dev/docs/accessibility): labels, roles, hints và VoiceOver/TalkBack.

### 30.3. Kotlin Multiplatform và Compose Multiplatform

- Kotlin — [What is Kotlin Multiplatform](https://kotlinlang.org/docs/multiplatform/kmp-overview.html): chia sẻ code, UI optional và native integration.
- Kotlin — [Share code between platforms](https://kotlinlang.org/docs/multiplatform/multiplatform-share-on-platforms.html): common source set và hierarchical sharing.
- Kotlin — [Project structure](https://kotlinlang.org/docs/multiplatform/multiplatform-discover-project.html): commonMain/commonTest, platform source sets và target builds.
- Kotlin — [Use platform-specific APIs](https://kotlinlang.org/docs/multiplatform/multiplatform-connect-to-apis.html): interfaces, dependency injection và expect/actual.
- Kotlin — [iOS integration methods](https://kotlinlang.org/docs/multiplatform/multiplatform-ios-integration-overview.html): framework generation, local/remote integration và Xcode.
- Kotlin — [Test your multiplatform app](https://kotlinlang.org/docs/multiplatform-run-tests.html): common tests và platform-specific tests.
- Kotlin — [Recommended project structure](https://kotlinlang.org/docs/multiplatform/multiplatform-project-recommended-structure.html): tách shared logic/shared UI và entry points.
- JetBrains — [Compose Multiplatform](https://kotlinlang.org/compose-multiplatform/): shared UI và mức độ hỗ trợ các targets.
- Android Developers — [Kotlin Multiplatform setup](https://developer.android.com/kotlin/multiplatform/setup): project setup, source sets và platform-specific dependencies.

### 30.4. Nguồn native cần đối chiếu song song

- Android Developers — [Background work](https://developer.android.com/develop/background-work/background-tasks): task scheduling, constraints và giới hạn nền.
- Android Developers — [WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager): persistent work và retry constraints.
- Android Developers — [CameraX](https://developer.android.com/training/camerax): camera lifecycle và use cases.
- Android Developers — [Keystore system](https://developer.android.com/privacy-and-security/keystore): key protection trên Android.
- Apple Developer — [App lifecycle](https://developer.apple.com/documentation/uikit/app_and_scenes): app/scene lifecycle và state transitions.
- Apple Developer — [Background Tasks](https://developer.apple.com/documentation/backgroundtasks): scheduled background work.
- Apple Developer — [Background URLSession](https://developer.apple.com/documentation/foundation/urlsessionconfiguration/background%28withidentifier%3A%29): background transfer sessions.
- Apple Developer — [Keychain Services](https://developer.apple.com/documentation/security/keychain_services): secure storage và credential access.
- Apple Developer — [Human Interface Guidelines](https://developer.apple.com/design/human-interface-guidelines/): navigation, controls, platform interaction và accessibility.
- Android Developers — [Accessibility](https://developer.android.com/guide/topics/ui/accessibility): semantics, TalkBack và assistive technologies.

**Cập nhật kiến thức:** Các trang chính thức đã được đối chiếu vào **15/12/2026**. Frameworks, native APIs, SDK compatibility, build tools và policy có thể thay đổi. Trước khi triển khai, kiểm version cụ thể của Flutter/Dart, React Native/Expo, Kotlin/Gradle/Compose, Android SDK, Xcode/iOS và các plugin/vendor trong project. Tài liệu framework không thay thế test release build, device matrix, security review hoặc store validation.

### 30.5. Hai mươi câu hỏi tự kiểm

1. Cross-platform UI framework khác code-sharing technology ở điểm nào?
2. Vì sao KMP không đồng nghĩa Compose Multiplatform?
3. Flutter UI thường được render bằng cơ chế nào?
4. React Native sử dụng native components và New Architecture gồm những thành phần chính nào?
5. Vì sao React Native JS/TS experience chưa đủ để bảo trì mọi native integration?
6. KMP commonMain có được gọi thẳng Android/iOS API không?
7. Khi nào nên dùng interface/DI hoặc expect/actual trong KMP?
8. Vì sao chia sẻ domain logic thường ít rủi ro hơn chia sẻ camera/background implementation?
9. Một screen dùng chung có tự đảm bảo VoiceOver/TalkBack không?
10. Vì sao background timer của Dart/JS không đảm bảo chạy đúng thời điểm?
11. Khi nào Flutter platform view có thể tạo performance/accessibility trade-off?
12. Khi nào một React Native library cần kiểm New Architecture compatibility?
13. Vì sao KMP iOS framework cần kiểm cả Gradle và Xcode integration?
14. File proof 18 MiB nên đi qua UI bridge hay được giữ trong native file store?
15. Nếu server đã commit op-73 nhưng ACK mất, shared logic phải làm gì?
16. B gọi order73 và nhận 403: đây là bug framework hay expected server authorization?
17. Một codebase chung có loại bỏ hai native signing/release pipelines không?
18. Vì sao common unit tests pass chưa chứng minh native adapter hoạt động?
19. Khi nào nên migration từng screen/module thay vì rewrite?
20. Tiêu chí nào khiến team giảm phạm vi chia sẻ hoặc quay lại native?

**Đáp án tự đối chiếu:**
1. UI framework thường cung cấp presentation/rendering model chung; code-sharing technology có thể chỉ chia sẻ logic và giữ UI native.
2. KMP chia sẻ Kotlin code; Compose Multiplatform là lựa chọn UI trên KMP.
3. Flutter framework/engine render widget scene qua platform embedder.
4. React components map sang native views; New Architecture gồm JSI, Fabric và Turbo Native Modules.
5. Permission, lifecycle, background, native dependencies, Gradle/Xcode và signing vẫn cần native knowledge.
6. **Không**; common code chỉ dùng API khả dụng cho tất cả targets.
7. Khi common domain cần capability do từng platform implement khác nhau.
8. Domain rules thường giống nhau; camera/background gắn chặt OS APIs và lifecycle.
9. **Không**; phải test semantics, focus, labels, gestures, dynamic text trên assistive technology.
10. OS có thể suspend/kill process và trì hoãn background work.
11. Khi native view composition ảnh hưởng frame timing, transforms, scrolling hoặc accessibility.
12. Khi library còn legacy native modules/components hoặc chưa có support tương thích New Architecture.
13. Shared Kotlin phải được build thành iOS framework và được Xcode consume đúng target/configuration.
14. Giữ file trong native file store, dùng opaque handle/metadata/streaming.
15. Reconcile bằng cùng idempotency key, xác nhận receipt authoritative, không tạo operation mới.
16. **Expected** nếu B không có quyền; server authorization độc lập framework.
17. **Không**; Android/iOS artifacts, signing, entitlements và store release vẫn riêng.
18. Unit test common không chạy permission, camera, native lifecycle, storage và platform build.
19. Khi app native lớn, native UI cần giữ hoặc muốn pilot có rollback.
20. Native API/UX/performance/plugin/maintenance/build risks lớn hơn lợi ích share, hoặc không có owner/test evidence.

### 30.6. Mười nguyên tắc mang đi làm

1. **Xác định phạm vi chia sẻ trước khi chọn framework.**
2. **KMP core và Compose Multiplatform là hai lựa chọn liên quan nhưng khác nhau.**
3. **Flutter chia sẻ widget/rendering stack; React Native chia sẻ React component code dùng native components.**
4. **Không ép share lifecycle, permission, camera, secure storage và background scheduler nếu semantics khác nhau.**
5. **Domain state machine, validation, API contract và idempotency thường là ứng viên tốt để chia sẻ.**
6. **Native adapter phải có owner, typed contract và tests trên từng OS.**
7. **UI sharing không miễn accessibility, navigation và platform conventions.**
8. **Benchmark release builds trên thiết bị thật và workload thật.**
9. **Một codebase vẫn cần hai native build/signing/store release pipelines.**
10. **Chọn kiến trúc có thể migration từng phần và revisit khi evidence thay đổi.**

**Kết luận:** So sánh Flutter, React Native và Kotlin Multiplatform có ý nghĩa nhất khi đánh giá **phần nào nên chia sẻ**. Flutter thường phù hợp khi muốn dùng chung UI/rendering system và logic bằng Dart; React Native phù hợp khi team React/TypeScript muốn xây UI bằng native components và quản lý native modules; KMP phù hợp khi muốn chia sẻ Kotlin business/data logic nhưng giữ UI và OS integrations native, hoặc bổ sung Compose Multiplatform khi có lý do chia sẻ presentation. Không lựa chọn nào loại bỏ native lifecycle, permission, background scheduling, secure storage, testing, signing hay release. Với Delivery, một điểm bắt đầu hợp lý là chia sẻ validation, API contract và proof-sync state machine; giữ camera, file persistence, background scheduling, secure storage và app lifecycle ở native adapters; sau đó thử shared UI từng màn nếu UX và đội ngũ chứng minh được lợi ích. Quyết định cuối cùng phải dựa trên **POC, device tests, release build, accessibility, performance và tổng chi phí bảo trì**, không dựa vào khẩu hiệu “một codebase”.

**Phạm vi thực hiện:** Đây là **một bài Markdown đào tạo** có bảng so sánh, sơ đồ, ví dụ Dart/TypeScript/Kotlin, ma trận 48 tình huống và 20 bài tập. **Chưa tạo project Flutter/React Native/KMP, chưa chạy Gradle/Xcode, chưa build hoặc ký ứng dụng, chưa benchmark thiết bị thật và chưa thực hiện QA học thuật STEP 6.**

