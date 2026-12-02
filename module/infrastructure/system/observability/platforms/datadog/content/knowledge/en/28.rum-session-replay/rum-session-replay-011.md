# Quan sát ứng dụng mobile theo SDK và nền tảng hỗ trợ

Một màn hình mobile có thể tải nhanh trên Wi-Fi nhưng chậm trên mạng yếu, chạy ổn ở một OS version nhưng crash ở phiên bản khác. Để hiểu ảnh hưởng với người dùng, cần ghép hành trình màn hình, tương tác, network, errors và những tín hiệu về độ ổn định của ứng dụng.

Datadog Mobile RUM cung cấp góc nhìn từ thiết bị người dùng. Phạm vi thực sự quan sát được phụ thuộc SDK, OS, UI framework, network client và cách build ứng dụng. Bài này hướng dẫn chọn tổ hợp hỗ trợ, triển khai một baseline và kiểm chứng dữ liệu trước khi mở rộng thu thập hoặc bật Session Replay.

## 1. Bắt đầu từ stack thực tế của ứng dụng

Không chỉ ghi “Android và iOS”. Một bản inventory hữu ích gồm:

```text
Loại app: native / React Native / Flutter / KMP / .NET MAUI / hybrid
Target OS và phiên bản thấp nhất của sản phẩm:
UI framework và navigation library:
Network clients và các adapters:
Datadog SDK cùng modules/plugins:
Build toolchain, variant và release version:
Crash symbols/mapping files:
WebViews và hosts được nhúng:
RUM, Error Tracking, Replay và tính năng cần dùng:
```

Bốn điều kiện cần phân biệt:

| Điều kiện | Ví dụ |
|---|---|
| Build được SDK | Toolchain resolve dependency và tạo binary |
| OS được hỗ trợ | Thiết bị nằm trong bảng phiên bản của release SDK |
| UI/network được instrument | Router hoặc HTTP client thật có adapter thích hợp |
| Tính năng cần dùng có sẵn | Có RUM không tự suy ra có Replay hay đầy đủ auto tracking |

Chọn SDK theo kiến trúc ứng dụng. React Native và Flutter cần integration của chính framework đó để hiểu navigation, errors hoặc lớp thực thi liên quan; chỉ thêm một native dependency ở dưới chưa bảo đảm quan sát được đầy đủ phần ứng dụng phía trên.

## 2. Đối chiếu bảng hỗ trợ theo từng họ SDK

Các mốc dưới đây là thông tin để định hướng từ tài liệu được đối chiếu, không phải yêu cầu giữ một release cũ hoặc thay thế compatibility check của build cụ thể.

| Stack | Điểm cần đối chiếu | Nguồn setup chính |
|---|---|---|
| Android native | Tài liệu setup hiện nêu Android 6.0+, API 23, cùng Android TV | [Android setup](https://docs.datadoghq.com/real_user_monitoring/application_monitoring/android/setup/) |
| Apple native | iOS/iPadOS và các Apple targets có bảng OS/module riêng | [Apple supported versions](https://docs.datadoghq.com/real_user_monitoring/application_monitoring/ios/supported_versions/) |
| React Native | SDK wrapper, React Native version, native build constraints và navigation | [React Native setup](https://docs.datadoghq.com/real_user_monitoring/application_monitoring/react_native/setup/) |
| Flutter | Plugin, Flutter version, Android/iOS targets và router | [Flutter setup](https://docs.datadoghq.com/real_user_monitoring/application_monitoring/flutter/setup/) |
| Kotlin Multiplatform | Common module, native targets và integrations của release đã chọn | [KMP monitoring](https://docs.datadoghq.com/real_user_monitoring/application_monitoring/kotlin_multiplatform/) |
| .NET MAUI | .NET/runtime targets và features của SDK MAUI | [MAUI setup](https://docs.datadoghq.com/real_user_monitoring/application_monitoring/maui/setup/) |

Ví dụ tài liệu MAUI hiện nêu .NET 9/10, iOS 15+ và Android API 23+. Đừng lấy minimum của native iOS SDK rồi áp cho MAUI; wrapper có constraints riêng.

Với Flutter, setup hiện nêu Flutter 3.27+ cho iOS, Android và Web. Các target desktop không tự được hỗ trợ chỉ vì Flutter framework có thể build cho chúng. Từng target có giới hạn riêng; Flutter Web dùng đường Browser SDK và không đồng nhất với mobile.

### RUM và Replay có thể khác phạm vi hỗ trợ

Họ iOS SDK có thể phục vụ nhiều Apple platforms, nhưng bảng module ghi Session Replay không có trên tvOS, watchOS và visionOS; watchOS còn thiếu automatic view/action tracking, frame-rate monitoring và memory warning detection. Kiểm tra đúng module/capability trước khi lập tiêu chí hoàn tất. [Apple module support](https://docs.datadoghq.com/real_user_monitoring/application_monitoring/ios/supported_versions/#module-support-by-platform).

Một package được tải vào dự án không chứng minh tính năng chạy được trên mọi target. Với cross-platform app, ghi cả phiên bản wrapper và native SDK mà nó kéo theo; đừng override native dependency ngoài ma trận mà chưa kiểm chứng.

## 3. Tổ chức tín hiệu theo hành trình trên thiết bị

```mermaid
flowchart LR
    S[Session mobile] --> V[View: Product details]
    V --> A[Action: Add to cart]
    V --> R[Resource: gọi API]
    V --> E[Error: xử lý kết quả]
    V --> P[Performance và Mobile Vitals]
    R -.-> T[Backend trace khi đã cấu hình]
```

Các lớp có vai trò khác nhau:

| Tín hiệu | Câu hỏi |
|---|---|
| Views | Người dùng ở màn hình hoặc đoạn màn hình nào? |
| Actions | Tương tác nào dẫn tới trạng thái đang điều tra? |
| Resources | Request nào chậm, lỗi hoặc bị hủy? |
| Errors/crashes | Lỗi code hay kết thúc bất thường nào được ghi nhận? |
| Mobile vitals | Ứng dụng có kém phản hồi hoặc dùng tài nguyên bất thường không? |
| Replay nếu hỗ trợ | Bố cục và thao tác trong recording có giúp tái hiện không? |

Theo dõi các IDs và timestamps thực tế khi nối tín hiệu. Cùng một view name không có nghĩa cùng một lần truy cập, và một user có thể có nhiều sessions trên nhiều lần mở app.

Mobile có foreground/background, process death, offline buffering và lifecycle của hệ điều hành. Đừng áp trực tiếp giả định của browser tab vào native runtime. Một tác vụ nền cũng không đương nhiên có view foreground đang hoạt động để gắn mọi event.

## 4. Tạo baseline khởi tạo cho đúng SDK

Dùng RUM application/client token của loại ứng dụng tương ứng và site đúng. Client token phục vụ upload từ app; không đưa Datadog API key hoặc application key vào binary mobile để cấu hình SDK.

Đặt `env`, service và version/build theo quy tắc nhất quán. Android variant, bundle/package identity và release metadata cần khớp với những artifacts/symbols dùng để giải mã lỗi. Tên service không chứa device ID, user ID hoặc một giá trị thay đổi mỗi lần chạy.

### Ví dụ Android: core và RUM là hai bước

Sau khi resolve modules theo phiên bản đã pin, gọi ở lifecycle application thích hợp. Fragment cấu hình Kotlin dưới đây dùng APIs của đường setup Android, cần imports/dependencies tương ứng trong dự án:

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

US1 chỉ là site minh họa. Cấu hình trên chưa cài một view strategy hoặc network interceptor; cần hoàn tất instrumentation ở các phần sau để tạo dữ liệu hành trình có nghĩa. Mức sampling 100 dành cho lab có kiểm soát. [Android SDK initialization](https://docs.datadoghq.com/real_user_monitoring/application_monitoring/android/setup/#manual-setup).

### Ví dụ Apple: khởi tạo sớm và enable RUM

Đường iOS SDK hiện dùng các modules như `DatadogCore` và `DatadogRUM`. Đặt khởi tạo ở entry lifecycle phù hợp, thường tại launch delegate; với SwiftUI, nối đúng cơ chế app delegate thay vì chờ một màn hình muộn mới init. [Apple setup](https://docs.datadoghq.com/real_user_monitoring/application_monitoring/ios/setup/).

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

Đây là fragment khởi tạo, chưa phải một app đầy đủ có screen/network tracking. Nếu init quá muộn, app-start measurements hoặc những sự kiện đầu hành trình có thể không được thu đúng như mong đợi. Kiểm chứng trên launch thật của build cần đánh giá.

## 5. Instrument màn hình và tương tác theo UI framework

### Native Android

Chọn view strategy phù hợp với Activities, Fragments hoặc navigation đang dùng. Với Compose, dùng integration/hướng dẫn Compose của phiên bản SDK; đừng mặc định một Activity chứa toàn bộ app sẽ tự chia được mọi destination logic.

Nếu chọn manual tracking, giữ key của lần view và lifecycle rõ ràng. Ví dụ dưới đây là fragment để gọi khi màn hình lab xuất hiện/biến mất, dùng cùng `viewKey` cho start/stop:

```kotlin
val viewKey = Any()
val viewAttributes = mapOf<String, Any?>("flow" to "catalog-lab")

// Gọi khi màn hình trở nên hiển thị và tương tác được.
GlobalRumMonitor.get().startView(
    viewKey,
    "catalog",
    viewAttributes
)

// Gọi khi chính màn hình đó không còn hiển thị theo contract.
GlobalRumMonitor.get().stopView(viewKey, emptyMap())
```

Hai lệnh không được đặt nối tiếp trong cùng callback rồi coi đó là một screen lifecycle. Trong app thực, gắn chúng vào lifecycle hoặc router thích hợp và chọn nơi sở hữu tracking. [Android custom views](https://docs.datadoghq.com/real_user_monitoring/application_monitoring/android/advanced_configuration/#custom-views).

Không dùng đồng thời auto strategy và manual start cho cùng một screen nếu điều đó tạo hai events logic trùng nhau. Với views có nhiều fragments hoặc navigation lồng nhau, xác định màn hình/segment nào cần coi là đơn vị quan sát.

### Apple UIKit và SwiftUI

UIKit có các predicates/strategies để chọn controllers cần theo dõi. SwiftUI có cơ chế tự động và manual modifiers phù hợp; behavior có thể khác giữa OS versions. Kiểm tra màn hình thực tế và callbacks xuất hiện/biến mất, không chỉ việc SDK đã enable.

Ví dụ một modifier manual được tài liệu iOS mô tả:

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

Nếu đã chọn automatic view tracking cho vùng này, kiểm tra trước khi thêm modifier để tránh trùng. Actions ở SwiftUI còn phụ thuộc OS và control; một nhãn không rõ ở OS cũ không thể được đọc như tên component chính xác. [Apple UI instrumentation](https://docs.datadoghq.com/real_user_monitoring/application_monitoring/ios/setup/#instrument-views).

### React Native, Flutter và các wrappers

Với React Native, SDK provider chỉ là bước khởi tạo. Cần nối view tracking với navigation library và những routes thật của app. Giữ phiên bản các packages native/navigation integrations tương thích với wrapper. [React Native view setup](https://docs.datadoghq.com/real_user_monitoring/application_monitoring/react_native/setup/).

Với Flutter, navigation observer và action detector cần đặt ở cây widgets/router thích hợp. Navigator v1, Router/Navigator v2 hoặc `go_router` không có một cấu hình giống hệt cho mọi dự án. Tên route phải có nghĩa ổn định; một widget rebuild không phải một lần người dùng chuyển màn hình mới. [Flutter views and actions](https://docs.datadoghq.com/real_user_monitoring/application_monitoring/flutter/setup/#automatically-track-views).

Với KMP hoặc MAUI, kiểm tra phần shared code và native bridge có thực sự sở hữu UI lifecycle nào. Tái sử dụng business logic giữa targets không tự bảo đảm UI/navigation instrumentation cũng giống nhau.

### Tương tác và kết quả cần mốc riêng

Một tap “Gửi” chưa chứng minh giao dịch đã hoàn tất. Dùng custom milestone có chọn lọc khi cần đo kết quả, giữ tên ổn định như `checkout_started`/`checkout_finished` và context hữu hạn. Không đưa số điện thoại, nội dung form hoặc toàn bộ response vào action attributes.

## 6. Quan sát network client đang được app sử dụng

Một app có thể có nhiều đường network: REST API qua một client chung, tải ảnh qua library riêng, WebView và plugin native của framework. Cài adapter cho một đường không bao phủ mọi đường còn lại.

Bản đồ kiểm tra:

| Stack/đường gọi | Cần xác nhận |
|---|---|
| Android HTTP client | Interceptor/listener hoặc adapter được hỗ trợ có ở instance thật không |
| iOS `URLSession` | RUM network config và instrumentation cho session/delegate phù hợp |
| React Native JS/native calls | SDK đang thu lớp nào, plugin gọi trực tiếp native có được bao phủ không |
| Flutter HTTP/Dio hoặc thư viện khác | Integration được cài lên client mà repository/API dùng |
| MAUI `HttpClient` | Đường auto tracking và cấu hình hiện hành của SDK |
| Client tùy biến | Có cần manual resource start/stop/error không |

Tài liệu iOS hướng dẫn cấu hình `URLSession` tracking và delegate instrumentation cho timing chi tiết. Với thư viện không cho truy cập delegate phù hợp, có thể cần custom resource instrumentation theo API SDK. [Apple network setup](https://docs.datadoghq.com/real_user_monitoring/application_monitoring/ios/setup/#enable-urlsessioninstrumentation).

### Resource timing là góc nhìn từ thiết bị

Request chậm có thể gồm DNS, kết nối, TLS, chờ byte đầu và tải dữ liệu, tùy những timing được SDK/client thu. Không gọi tổng resource duration là thời gian server xử lý.

So sánh trong cùng OS, app version, loại kết nối và request endpoint logic. Network yếu, cache hoặc connection reuse có thể làm các mẫu khác nhau; field không có dữ liệu không tự bằng 0.

Nếu muốn nối tới backend trace, cấu hình first-party hosts/propagation trên app và instrumentation ở backend tương thích. Chỉ đưa hosts thuộc phạm vi dự kiến vào cấu hình; không gửi tracing headers tới mọi third-party để tìm một trace link.

Giữ request URL không chứa secrets. Tắt việc thu headers/body không cần thiết và kiểm tra khả năng scrub/event mapper của chính SDK. Một tính năng có trên native Android chưa chắc có cùng API hoặc coverage trong Flutter Web hay một wrapper khác.

### Manual resource phải có vòng đời khép kín

Với client chưa có adapter, thiết kế như sau bằng API đúng SDK:

```text
Trước khi gửi:
  tạo resource key riêng cho request đang chạy
  ghi start với method và URL đã được kiểm soát

Khi nhận kết quả:
  ghi stop với status/type/size có thể biết chính xác

Khi thất bại trước khi có kết quả:
  ghi stop/error theo API và phân loại phù hợp
```

Không chỉ start mà không xử lý timeout/cancel/error, và không dùng một key chung cho mọi requests đồng thời. Nếu auto integration đã thu request đó, thêm manual instrumentation có thể làm đếm trùng.

## 7. Lỗi, crash và Mobile Vitals cần được kiểm chứng riêng

| Loại bằng chứng | Ý nghĩa |
|---|---|
| Handled error | Ứng dụng đã xử lý một lỗi và chủ động báo theo contract |
| Unhandled exception | Lỗi không được xử lý ở lớp code được SDK theo dõi |
| Native crash | Process kết thúc bất thường theo khả năng crash reporter |
| Android ANR | Tình huống app không phản hồi theo cơ chế Android được hỗ trợ |
| Apple hang/watchdog signals | Tín hiệu theo platform/API và cấu hình tương ứng |
| Slow/frozen frames, CPU, memory | Dấu hiệu về phản hồi và tài nguyên, tùy SDK/OS |

Mobile Vitals cung cấp các góc nhìn về responsiveness, stability và tài nguyên. Chọn đúng nền tảng trong tài liệu/giao diện; không áp cùng ngưỡng hoặc cách tính frame/hang cho mọi runtime. [Mobile Vitals](https://docs.datadoghq.com/real_user_monitoring/application_monitoring/mobile_vitals/).

ANR không phải tên chung cho mọi app bị đứng. Một lỗi JavaScript của React Native, native crash và một tác vụ Dart xử lý chậm có thể cần những lớp quan sát khác nhau.

### Mapping và symbols phải khớp đúng build

| Build | Artifacts thường cần đối chiếu |
|---|---|
| Android đã minify/obfuscate | R8/ProGuard mapping đúng version và variant |
| Apple native | dSYM đúng binary/build UUID |
| React Native | JavaScript source maps/bundle metadata cùng symbols native khi cần |
| Flutter | Symbols/debug information phù hợp với build và obfuscation đang dùng |

Một stack trace có địa chỉ/hàm bị rút gọn chưa có nghĩa lỗi không thể chẩn đoán; kiểm tra artifacts đã upload có đúng release bị lỗi không. Không upload một file mapping gần giống rồi coi là đã hoàn tất symbolication.

Tài liệu Apple yêu cầu kiểm chứng crash reporting bằng test crash và mở lại app để gửi dữ liệu, cùng dSYM phù hợp. Chỉ thử trong build/environment lab và theo điều kiện debugger của hướng dẫn nền tảng. [Apple crash reporting verification](https://docs.datadoghq.com/real_user_monitoring/application_monitoring/ios/error_tracking/).

Handled error không làm process chết nên không phải phép thử thay thế cho native crash reporter. Cũng không thử gây crash/ANR trong app đang phục vụ người dùng thật để xem dashboard có dữ liệu không.

## 8. Consent và offline buffering khác Browser RUM

Các native mobile SDK có thể có ba trạng thái consent: pending, granted và not-granted theo cách đặt tên của ngôn ngữ. Pending có thể vẫn thu và giữ batch cục bộ nhưng chưa gửi; nếu yêu cầu là chưa được thu dữ liệu, không coi pending tương đương not-granted. [Android consent behavior](https://docs.datadoghq.com/real_user_monitoring/application_monitoring/android/setup/#set-tracking-consent-gdpr-compliance).

Lấy trạng thái từ cơ chế lựa chọn của ứng dụng và kiểm tra transitions bằng SDK đang dùng. Khởi tạo không thu trong fragments baseline ở trên chỉ là lựa chọn lab; consent cần được cấp để positive control có thể gửi.

Ghi rõ cách xử lý:

```text
App launch và quyết định được lưu:
Đăng nhập/đăng xuất hoặc đổi account:
Thu hồi consent:
Dữ liệu đang chờ upload:
Events xảy ra khi foreground/background:
Khôi phục mạng và battery constraints:
```

SDK mobile có thể lưu events thành batches trên thiết bị khi chưa gửi được, rồi upload khi điều kiện phù hợp. Có giới hạn tuổi/dung lượng/hành vi cụ thể theo SDK; đừng hứa giữ vô hạn hoặc không mất dữ liệu trong mọi tình huống OS/process/disk. [MAUI offline delivery example](https://docs.datadoghq.com/real_user_monitoring/application_monitoring/maui/setup/#sending-data-when-device-is-offline).

Khi kiểm tra dữ liệu đến muộn, phân biệt event time với thời điểm ingest. Một batch upload sau khi mạng hồi phục không chứng minh người dùng vừa thực hiện thao tác ở thời điểm chart được refresh.

## 9. Session Replay và WebView cần được đánh giá riêng

Bật RUM không đồng nghĩa đã bật Session Replay. Một app có views, resources và errors tốt vẫn có thể chưa có replay vì thiếu module, sampling, cấu hình hoặc thành phần UI chưa được hỗ trợ. Chọn feature từ ma trận của đúng SDK, OS và UI framework, rồi thử bằng màn hình đại diện.

Với Android, cấu hình Replay dựa trên RUM đã có view tracking; các thành phần Material hoặc Compose có phần tích hợp tương ứng khi cần. Với wrapper như React Native và Flutter, đọc hướng dẫn của wrapper và phiên bản native SDK đi kèm, tránh tự ghép các dependencies native tùy ý. [Session Replay setup theo nền tảng](https://docs.datadoghq.com/session_replay/setup_and_configuration/).

Replay mobile dựng lại biểu diễn UI được SDK hỗ trợ. Không coi nó là video quay mọi pixel của thiết bị, cũng không lấy cơ chế DOM/CSS của Browser Replay áp dụng nguyên xi lên native views. Ví dụ, một custom canvas, video player hoặc control của thư viện bên thứ ba cần được kiểm tra riêng về mức độ hiển thị và masking. [Session Replay overview](https://docs.datadoghq.com/session_replay/).

Khi thử Replay, ghi đủ:

| Kiểm tra | Bằng chứng cần thu |
|---|---|
| App có thuộc tập được lấy mẫu không? | Cấu hình và phiên session lab được chọn |
| RUM views có lifecycle đúng không? | Tên view, thời điểm mở/đóng, điều hướng trở lại |
| UI có hiển thị như mong đợi không? | Native controls, Compose/SwiftUI hoặc wrapper widgets thực tế |
| Dữ liệu nhạy cảm được che thế nào? | Input, text, hình ảnh và custom components bằng dữ liệu giả |
| Chọn đúng app version chưa? | Release và SDK version gắn với lần ghi |

Không dùng thuộc tính HTML như `data-dd-privacy` để giải thích masking cho một native text field. Cấu hình privacy cần theo API của nền tảng cụ thể; một component mới cũng phải được kiểm chứng sau khi nâng dependency.

### WebView là một ranh giới thu thập khác

Nếu app mở trang checkout trong WebView, native RUM chỉ biết container không có nghĩa đã quan sát đầy đủ nội dung trang web. Tracking WebView có thể cần Browser SDK trên trang, bridge phía mobile và danh sách host cho phép. Chỉ cho phép các host thuộc phạm vi đã xác định; kiểm tra cả trường hợp redirect và mở trang ngoài phạm vi. [Tracking WebView trong ứng dụng mobile](https://docs.datadoghq.com/real_user_monitoring/application_monitoring/web_view_tracking/).

Phân biệt hai câu hỏi:

1. Có nối events RUM của trang WebView với ngữ cảnh mobile không?
2. Có tái hiện được nội dung WebView trong Session Replay không?

Hai khả năng có thể khác nhau. Tài liệu hiện hành nêu MAUI SDK chưa hỗ trợ WebView tracking; hướng dẫn Replay của Flutter cũng nêu chưa hỗ trợ ghi nội dung WebView. Vì vậy, không dùng kết quả RUM WebView trên một stack để suy ra Replay WebView hoặc hỗ trợ trên stack khác. [WebView support](https://docs.datadoghq.com/real_user_monitoring/application_monitoring/web_view_tracking/), [Replay platform setup](https://docs.datadoghq.com/session_replay/setup_and_configuration/).

## 10. Thực hành có kiểm soát trên một nền tảng trước

Bài thực hành dùng ứng dụng demo với dữ liệu giả và endpoint thử nghiệm có thể điều khiển độ trễ/lỗi. Các thao tác dưới đây là kế hoạch để người học thực hiện trong môi trường lab; không cần gửi dữ liệu khách hàng thật hoặc tạo lỗi trên production.

### Chuẩn bị một đường đi ngắn nhưng đủ tín hiệu

Chọn native Android hoặc iOS làm nền tảng đầu tiên, hoặc chọn đúng wrapper đang dùng trong dự án. Chuẩn bị luồng:

```text
Mở app
  → Màn hình catalog
  → Bấm một item giả
  → Màn hình details
  → Gọi API lab
  → Hiển thị kết quả hoặc handled error
  → Quay lại catalog
```

API lab nên có các chế độ: trả kết quả bình thường, trả HTTP lỗi có kiểm soát và phản hồi chậm. Không dùng URL công cộng ngẫu nhiên để tạo tải hoặc giả định mọi lần gọi sẽ có cùng thời gian.

Trước mỗi lượt, ghi app version/build, SDK version, OS, thiết bị hoặc emulator/simulator, variant, môi trường, trạng thái consent và loại mạng. Đặt `env`, `service`, `version` theo quy ước dự án; tránh thêm user ID, order ID hoặc URL động vào tên view để tạo vô số nhóm không cần thiết.

Khởi tạo SDK và enable RUM theo hướng dẫn nền tảng. Bật đúng cơ chế view tracking cho UI framework và resource tracking cho HTTP client thực dùng. Để tỷ lệ lấy mẫu phù hợp cho positive control trong lab; cấu hình 100% trong ví dụ chỉ giúp dễ tìm session thử nghiệm, không phải khuyến nghị mặc định cho production.

### Chạy từng tình huống và đối chiếu kỳ vọng

| Tình huống | Quan sát mong đợi | Điều cần tránh kết luận vội |
|---|---|---|
| Điều hướng bình thường | Catalog và details là các view hợp lý, không nhân đôi | Activity duy nhất đã đại diện mọi screen |
| Gọi API thành công | Resource xuất hiện cùng view, status và timing phù hợp | Timing phía thiết bị bằng thời gian xử lý server |
| API lab trả lỗi | Resource phản ánh response; app có thể báo handled error theo logic | Mọi HTTP 4xx đều tự trở thành cùng một loại app error |
| API phản hồi chậm | Resource duration tăng trong lượt thử | Backend là nguyên nhân duy nhất |
| Background rồi foreground | Timeline phản ánh lifecycle thực tế | Background luôn có cùng khả năng thu/upload như foreground |
| Mất mạng rồi nối lại | Kiểm tra những events được giữ/gửi và timestamp của chúng | SDK lưu vô hạn hoặc upload ngay tức thì |
| Từ chối rồi cấp consent trong lab | Behavior đúng trạng thái SDK và chính sách app | Pending nghĩa hoàn toàn chưa thu |
| Build có mapping/symbols phù hợp | Stack của lỗi thử nghiệm đọc được khi tính năng hỗ trợ | Artifact của build khác vẫn dùng thay được |

Tìm session bằng app, môi trường, phiên bản và khoảng thời gian thử. Mở view chi tiết để đối chiếu thứ tự thao tác với resources/errors. Nếu events đến chậm sau khi nối mạng, mở rộng khoảng tìm kiếm theo event time; không tạo lại hàng loạt thao tác chỉ vì chart chưa refresh.

Nếu lab có backend được instrument, cấu hình first-party hosts và propagation theo SDK, sau đó kiểm tra resource có liên kết tới trace tương ứng. Thiếu liên kết chưa chứng minh backend không nhận request: còn có thể do host không khớp, propagation không qua đủ hop, sampling hoặc thiếu instrumentation backend. Bằng chứng backend trace là phần bổ sung để xác định phía gây chậm.

Khi baseline đã rõ, lặp lại trên nền tảng thứ hai với cùng kịch bản nghiệp vụ. Giữ cách đặt tên luồng tương đương nhưng ghi riêng OS/framework/SDK. Một lượt trên simulator không đại diện đầy đủ cho hiệu năng, mạng, vòng đời và crash của tất cả thiết bị thật; bổ sung thiết bị thật và build gần cấu hình phát hành khi cần đánh giá các hành vi đó.

## 11. Đọc dữ liệu theo nhóm người dùng và loại tín hiệu

Ví dụ: sau phát hành `3.4.0`, người dùng phản ánh màn hình details bị chậm. Trước khi so sánh, giới hạn cùng `service`, `env`, view và app version; sau đó phân nhóm theo OS version, model thiết bị hoặc loại mạng nếu attributes đó thực sự có trong dữ liệu và được phép dùng.

Có thể lập giả thuyết:

| Dấu hiệu | Giả thuyết để kiểm tra tiếp |
|---|---|
| Resource chậm trên nhiều nhóm thiết bị | Mạng, DNS/TLS, endpoint, proxy hoặc backend |
| Resource bình thường nhưng thao tác bị khựng | Main thread/UI, render hoặc công việc cục bộ |
| Lỗi tập trung ở một app version | Thay đổi code, dependency, cấu hình hoặc artifact của release |
| Chỉ một OS/model bị ảnh hưởng | Tương thích, khả năng thiết bị, lifecycle hoặc API nền tảng |
| Màn hình chưa có resource/error nào | Thiếu instrumentation hoặc điều hướng chưa được theo dõi đúng cũng là khả năng |

Dấu hiệu chỉ định hướng điều tra. Dùng timeline của view, event/error, mobile vitals phù hợp và trace backend nếu có để kiểm chứng. Nếu cần biết hàm nào chiếm CPU thì profiler/debugger là công cụ bổ sung; RUM không tự cung cấp mọi chi tiết thực thi bên trong ứng dụng.

Khi báo tỷ lệ lỗi hoặc crash-free, nêu rõ mẫu số: số session, số user hay số view; đồng thời nêu khoảng thời gian, bộ lọc và cách dữ liệu được lấy mẫu. Đừng lấy số lỗi chia cho số resources rồi đặt tên là tỷ lệ session lỗi. Nếu một session có nhiều errors, event count và affected-session count là hai phép đo khác nhau.

Cũng không so một giá trị trung bình với p95 như thể chúng biểu diễn cùng phân phối. Khi nhóm nhỏ hoặc sampling khác nhau, ghi giới hạn bằng chứng trước khi khẳng định release mới tốt hơn trên toàn bộ người dùng.

## 12. Khoanh vùng khi tín hiệu chưa như mong đợi

| Triệu chứng | Hướng kiểm tra đầu tiên |
|---|---|
| Không thấy dữ liệu RUM | SDK core/RUM đã bật, app ID/client token/site, consent, mạng và khoảng thời gian |
| Có session nhưng không có màn hình mong muốn | UI framework, navigation adapter, strategy/predicate và lifecycle view |
| Một màn hình bị đếm hai lần | Auto tracking và manual tracking có cùng ghi một lifecycle không |
| Không có resource của request cụ thể | HTTP client thật, integration đã gắn vào client đó, native hay wrapper layer |
| Resource có nhưng không nối trace | First-party host, propagation và instrumentation backend |
| Stack trace bị rút gọn | Đúng mapping/dSYM/source map/symbols, build metadata và release chưa |
| Không có Replay | SDK/module, nền tảng hỗ trợ, sampling, view tracking và component support |
| Native UI có Replay nhưng WebView trống | Khả năng WebView capture của đúng SDK; RUM bridge không đủ để suy ra replay |
| Events xuất hiện muộn | Offline batches, điều kiện upload, event time so với ingest time |
| Một chỉ số chỉ xuất hiện ở Android hoặc iOS | Định nghĩa và phạm vi metric theo nền tảng, OS, SDK/module |

Debug logs của SDK có ích trong build lab để xem initialization, sampling hoặc upload, nhưng không bật log chi tiết đại trà rồi lưu client payload nhạy cảm. Khi vấn đề chỉ xảy ra sau nâng phiên bản, lưu dependency graph/lockfile thực tế và đối chiếu changelog hoặc hướng dẫn chính thức của SDK tương ứng.

Một kết quả rỗng cần được phân loại là “chưa có bằng chứng” cho đến khi biết tín hiệu đó được hỗ trợ, đã enable và đủ điều kiện thu. Giá trị không tồn tại không tương đương giá trị bằng không.

## 13. Chốt phạm vi quan sát trước khi mở rộng

Một cấu hình mobile có thể ghi được nhiều dữ liệu nhưng vẫn chưa trả lời câu hỏi vận hành. Bắt đầu từ câu hỏi cụ thể như “release nào làm tăng lỗi ở màn hình details trên Android”, rồi chọn views, errors, resources và attributes phục vụ việc trả lời.

Đối với chi phí và privacy, lập quyết định riêng cho session sampling, Replay sampling, custom events/attributes và dữ liệu được thu. Tỷ lệ lấy mẫu, tính năng và cách tính phí cần đối chiếu gói sản phẩm đang dùng; không lấy 100% của lab làm ngân sách vận hành. Tăng instrumentation từng nhóm app version/nền tảng khi đã có bằng chứng dữ liệu đúng và hữu ích.

Lưu một biên bản ngắn sau lab:

```text
Ứng dụng / environment / service / version:
Native hay wrapper, UI và HTTP client:
SDK và các module / OS / thiết bị:
Tính năng hỗ trợ đã kiểm tra:
Consent / session sampling / Replay sampling:
Luồng và khoảng thời gian thử:
Views / resources / errors / vitals tìm thấy:
Trace hoặc Replay liên quan nếu có:
Mapping/symbols của build nếu cần:
Khoảng trống quan sát và bước xử lý tiếp:
```

Bài thực hành đạt mục tiêu khi người học giải thích được vì sao chọn SDK đó, chỉ ra tín hiệu của một luồng mobile trong Datadog, phân biệt tính năng chưa hỗ trợ với lỗi cấu hình, và biết giới hạn của bằng chứng. Từ nền tảng đó mới mở rộng sang thêm OS, thiết bị, wrapper hoặc Session Replay mà vẫn giữ được tên dữ liệu, lifecycle và chi phí có thể quản lý.