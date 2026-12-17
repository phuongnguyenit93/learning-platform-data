# Quản lý availability và tương thích nhiều phiên bản iOS

Ứng dụng iOS không chỉ phải chạy trên một chiếc iPhone cài phiên bản hệ điều hành giống máy của lập trình viên. Khi phát hành, người dùng có thể sử dụng **những phiên bản iOS khác nhau**, thiết bị có khả năng phần cứng khác nhau, hoặc một phiên bản hệ điều hành chưa hỗ trợ API mới mà nhóm muốn dùng. Một tính năng hiển thị tốt trên simulator mới nhất vẫn có thể không xuất hiện, hoạt động khác hoặc làm ứng dụng gặp lỗi trên thiết bị cũ.

**Availability** là thông tin về **nền tảng và phiên bản tối thiểu** mà một API, kiểu dữ liệu, thuộc tính hoặc hành vi được hỗ trợ. **Quản lý tương thích** là quá trình lựa chọn phiên bản iOS tối thiểu, kiểm tra API ở thời điểm biên dịch/chạy, xây dựng phương án thay thế (*fallback*) và kiểm thử trên ma trận thiết bị/OS thực tế.

Bài thuộc chương **Nền tảng iOS** của lĩnh vực phát triển ứng dụng di động: thiết kế, kiểm thử và phát hành ứng dụng Android/iOS; làm việc với SDK gốc, vòng đời ứng dụng, quyền, lưu trữ ngoại tuyến và tác vụ nền. Những nguyên tắc về tách API mới khỏi nghiệp vụ chung cũng hữu ích khi dùng Flutter, React Native hoặc Kotlin Multiplatform với mã native iOS.

> **Phạm vi ví dụ:** các phiên bản iOS 15, 16 và 17 dưới đây là một **tình huống học tập minh họa**, không phải nhận định đây là các phiên bản iOS mới nhất tại thời điểm đọc. Với dự án thật, phải tra availability của từng API trong bộ SDK/Xcode đang dùng và kiểm tra chính sách phân phối hiện hành.

## 1. Kết quả học tập và thuật ngữ

Sau bài này, người học có thể:

1. Phân biệt **deployment target**, **SDK biên dịch**, **phiên bản hệ điều hành đang chạy** và **phiên bản Swift/toolchain**.
2. Dùng `#available` để gọi API mới có điều kiện, dùng `@available` để đánh dấu khai báo và nhận biết deprecation.
3. Thiết kế nhánh fallback đúng nghiệp vụ, không chỉ che lỗi biên dịch.
4. Tách phần phụ thuộc API iOS mới khỏi tầng domain, lưu trữ offline và luồng xác thực.
5. Lập ma trận kiểm thử iOS/iPadOS, thiết bị, lifecycle, permission và background work; xác minh binary trước phát hành.

| Thuật ngữ | Câu hỏi nó trả lời | Ví dụ minh họa |
| --- | --- | --- |
| **Deployment target** | Phiên bản OS thấp nhất app/target dự định hỗ trợ để cài và chạy? | `IPHONEOS_DEPLOYMENT_TARGET = 15.0` |
| **Base SDK / SDK biên dịch** | Xcode đang biên dịch dựa trên bộ header/module/framework nào? | Xcode có iOS SDK chứa API được giới thiệu từ iOS 16 |
| **Runtime OS** | Thiết bị/simulator thực sự đang chạy iOS nào? | Người dùng mở app trên iOS 15 |
| **Availability annotation** | API được giới thiệu, ngừng khuyến nghị hoặc không hỗ trợ trên OS nào? | `@available(iOS 16.0, *)` |
| **Runtime availability check** | Code hiện tại có được phép dùng API trên OS đang chạy không? | `if #available(iOS 16.0, *)` |
| **Fallback** | Thiết bị chưa có API mới sẽ làm việc đó bằng gì? | Dùng sheet UIKit khi chưa có `ShareLink` |
| **Deprecation** | API còn tồn tại nhưng nhà cung cấp khuyến nghị thay thế? | Compiler warning hoặc thông báo từ tài liệu SDK |
| **Capability/feature detection** | Ngoài OS version, thiết bị, quyền và môi trường có thật sự đáp ứng? | Có camera, người dùng cấp quyền, mạng khả dụng |

**Một ứng dụng tương thích không có nghĩa là mọi phiên bản iOS hiển thị y hệt.** Một tính năng có thể dùng giao diện mới trên iOS mới, nhưng đáp ứng cùng yêu cầu cốt lõi bằng UI cũ trên OS thấp hơn.

## 2. Bốn trục phiên bản thường bị nhầm

Giả sử nhóm muốn hỗ trợ từ **iOS 15** nhưng sử dụng Xcode có SDK biết một API xuất hiện từ **iOS 16**.

~~~mermaid
flowchart LR
    SRC["Swift source code"] --> BUILD["Xcode / Swift compiler + iOS SDK"]
    BUILD --> TARGET["App binary: deployment target iOS 15"]
    TARGET --> D15["Thiết bị iOS 15: nhánh fallback"]
    TARGET --> D16["Thiết bị iOS 16: có thể dùng API mới"]
    TARGET --> D17["Thiết bị iOS 17: có thể dùng API mới"]
~~~

Bốn điều kiện cần phân biệt:

- **Compiler/Swift language:** phiên bản ngôn ngữ và compiler có hiểu cú pháp mã nguồn không? Một macro hoặc tính năng ngôn ngữ mới không thể được biên dịch bằng compiler quá cũ chỉ nhờ đặt `#available`.
- **SDK:** kiểu/hàm có được khai báo trong bộ SDK của phiên bản Xcode đang dùng không? Một SDK cũ không biết API mới sẽ không biên dịch lời gọi, dù bạn có viết kiểm tra phiên bản runtime.
- **Deployment target:** app tuyên bố chạy được từ OS nào? Nếu đặt minimum iOS 15, mã được thực thi trên iOS 15 không được gọi thẳng một API chỉ tồn tại từ iOS 16.
- **Runtime OS và capability:** thiết bị có triển khai API đó hay không, cùng các điều kiện bổ sung như permission, phần cứng, entitlement, trạng thái đăng nhập hoặc kết nối mạng.

| Tình huống | Kết quả cần hiểu |
| --- | --- |
| Dùng SDK có API iOS 16, app min iOS 15, gọi API mà không guard | Có thể phát sinh lỗi availability từ compiler; cách sửa đúng là kiểm tra availability và fallback |
| Gọi API iOS 16 trong nhánh `if #available(iOS 16, *)` | Có thể biên dịch khi SDK biết API; iOS 15 đi qua nhánh khác |
| Dùng Xcode/SDK chưa biết API mới | Compiler không nhận diện symbol, dù runtime check đã viết |
| Tăng deployment target từ iOS 15 lên iOS 16 | Có thể bỏ một số guard, nhưng người dùng iOS 15 sẽ không còn được hỗ trợ/cài bản mới theo policy phân phối |
| Đặt `#if DEBUG` quanh lời gọi API mới | Chỉ phân biệt cấu hình build, **không** kiểm tra iOS runtime |
| iOS đủ mới nhưng người dùng không cấp quyền camera | API có thể tồn tại; hành động vẫn có thể bị từ chối |

**Deployment target không phải target SDK kiểu Android.** Android `targetSdk` tác động tới các chính sách hành vi theo Android API level; iOS không có một trường `targetSdk` tương đương một-một. Trên iOS, deployment target là mức OS tối thiểu, còn SDK/Xcode và hành vi runtime quyết định các phần khác.

## 3. Xác định deployment target và phạm vi hỗ trợ

Trong Xcode, thông số **iOS Deployment Target** của app target tương ứng build setting `IPHONEOS_DEPLOYMENT_TARGET`. Dự án có thể gồm nhiều target (app, widget extension, share extension, framework) hoặc nhiều build configuration/scheme; phải kiểm tra **giá trị được resolve cho đúng target và bản build cần phát hành**.

Ví dụ cấu hình minh họa trong `.xcconfig`:

~~~text
IPHONEOS_DEPLOYMENT_TARGET = 15.0
~~~

Đây là **một build setting trong file cấu hình hiện có**, không phải nguyên tệp `.xcconfig` và cũng không chứng minh Xcode/bộ SDK hiện tại chấp nhận mức tối thiểu này. Mỗi phiên bản toolchain và yêu cầu phát hành có thể đặt giới hạn hỗ trợ; hãy xác minh trực tiếp bằng Xcode và build thực tế.

### 3.1. Quyết định hỗ trợ OS cũ dựa trên bằng chứng

Không nên tăng minimum OS chỉ vì một developer muốn dùng một thành phần giao diện mới. Nên đối chiếu:

| Tiêu chí | Dữ liệu cần thu | Ảnh hưởng đến quyết định |
| --- | --- | --- |
| **Người dùng hiện có** | Phân bố OS từ số liệu telemetry đã được phép thu thập, theo thiết bị/khách hàng | Nâng minimum có thể khiến một nhóm người dùng không thể cài bản mới |
| **Yêu cầu nghiệp vụ** | Tính năng nào thực sự cần API mới? Có giải pháp cũ đạt yêu cầu không? | Quyết định có cần fallback hay bắt buộc nâng minimum |
| **Khả năng SDK/thư viện** | Minimum OS của Swift Package, binary framework và SDK dịch vụ | Dependency có thể không còn hỗ trợ target thấp |
| **Bảo mật/vận hành** | Quy định quản trị thiết bị, vòng đời cập nhật OS, chính sách tổ chức | Có thể cần giảm dải OS vì yếu tố bảo mật và hỗ trợ |
| **Chi phí kiểm thử** | Số OS/thiết bị cần duy trì, lỗi chỉ tái hiện trên OS cũ | Dải hỗ trợ rộng tăng số tổ hợp cần QA |
| **Khả năng phần cứng** | Camera, NFC, sinh trắc, bộ nhớ, đa cửa sổ iPad | OS mới không bảo đảm mọi tính năng phần cứng có mặt |
| **Yêu cầu phân phối** | Xcode, SDK, signing, App Store Connect/TestFlight và công cụ hiện hành | Toolchain/kênh phát hành có thể áp điều kiện riêng |

Một cách ghi quyết định:

> “Sản phẩm thử nghiệm hỗ trợ từ iOS 15. Chức năng chia sẻ dùng `ShareLink` trên iOS 16 trở lên, có sheet UIKit trên iOS 15. Việc nâng minimum chỉ xem xét khi số liệu người dùng, chi phí QA và yêu cầu SDK mới chứng minh phù hợp.”

**Quy tắc:** nếu không có fallback đủ an toàn cho một chức năng cốt lõi, hoặc SDK bắt buộc nâng minimum, cần công bố thay đổi rõ ràng. Tránh giải pháp “app vẫn mở nhưng phần nghiệp vụ quan trọng âm thầm biến mất” đối với người dùng OS cũ.

## 4. Dùng #available để kiểm tra ở thời điểm chạy

Trong Swift, `if #available(iOS 16.0, *)` kiểm tra điều kiện availability để chạy nhánh có API mới **chỉ khi phiên bản nền tảng đáp ứng**.

~~~swift
import SwiftUI

struct ShareAction: View {
    let text: String

    var body: some View {
        if #available(iOS 16.0, *) {
            ShareLink(item: text) {
                Label("Chia sẻ", systemImage: "square.and.arrow.up")
            }
        } else {
            LegacyShareButton(text: text)
        }
    }
}
~~~

Giả định app target từ iOS 15 và SDK/Xcode biết `ShareLink` (API SwiftUI được giới thiệu từ iOS 16). Trên iOS 16+, nhánh `ShareLink` có thể được sử dụng; trên iOS 15, nhánh fallback phải cung cấp trải nghiệm chia sẻ tương đương. `*` trong cú pháp availability là bắt buộc để bao quát những nền tảng khác trong điều kiện tổng quát; nó không phải lời hứa một API tồn tại trên mọi OS.

**Nội dung trong nhánh else phải triển khai thật.** Một nút trống hoặc lệnh `fatalError()` không phải fallback.

### 4.1. Một fallback UIKit dùng được trong ứng dụng SwiftUI

`UIActivityViewController` là API UIKit có từ trước iOS 15. Ta có thể dùng `UIViewControllerRepresentable` để trình bày hệ thống chia sẻ trong SwiftUI:

~~~swift
import SwiftUI
import UIKit

struct LegacyShareSheet: UIViewControllerRepresentable {
    let items: [Any]

    func makeUIViewController(context: Context) -> UIActivityViewController {
        UIActivityViewController(
            activityItems: items,
            applicationActivities: nil
        )
    }

    func updateUIViewController(
        _ controller: UIActivityViewController,
        context: Context
    ) {
        // Không cần cập nhật cho ví dụ này.
    }
}

struct LegacyShareButton: View {
    let text: String
    @State private var isShowing = false

    var body: some View {
        Button("Chia sẻ") {
            isShowing = true
        }
        .sheet(isPresented: $isShowing) {
            LegacyShareSheet(items: [text])
        }
    }
}
~~~

Với mã gồm ba `View` nói trên, bản iOS 15 vẫn cho người dùng chia sẻ văn bản; bản iOS 16+ dùng API SwiftUI mới. Trên iPad, `UIActivityViewController` có yêu cầu trình bày phù hợp với popover nếu dùng UIKit trực tiếp; khi tích hợp thật phải kiểm thử trên cả iPhone và iPad, các cách trình bày modal và accessibility.

Tính đúng của ví dụ còn phụ thuộc **ngữ cảnh dữ liệu**: không đưa mật khẩu, access token hoặc ảnh chứa thông tin riêng tư vào sheet chia sẻ chỉ vì API sẵn có. Trên thiết bị không cài ứng dụng nhận phù hợp, nội dung chọn chia sẻ có thể khác; app phải xử lý tình huống người dùng hủy.

### 4.2. Dùng guard #available khi một thao tác chỉ có nhánh thành công

~~~swift
func showEnhancedOptions() {
    guard #available(iOS 16.0, *) else {
        showLegacyOptions()
        return
    }

    // Chỉ đặt lời gọi API từ iOS 16+ sau khi guard đã qua.
    showModernOptions()
}
~~~

`showModernOptions()` và `showLegacyOptions()` là hàm ứng dụng phải tự định nghĩa; nếu `showModernOptions()` bên trong cần gọi API iOS 16+, bản thân implementation cũng phải đặt API đúng availability context hoặc được đánh dấu phù hợp. Một `guard` bên ngoài không “miễn kiểm tra” cho mã của hàm độc lập nếu hàm đó gọi API mới không được bảo vệ.

### 4.3. Cái gì không nên dùng để thay #available?

~~~swift
// KHÔNG khuyến nghị để bảo vệ lời gọi API iOS mới:
let isNew = UIDevice.current.systemVersion >= "16.0"
~~~

So sánh chuỗi có thể sai về thứ tự phiên bản (`"16.10"`, `"16.9"`), và kiểm tra chuỗi không làm compiler nhận biết branch an toàn cho API mới. Khi mục tiêu là availability của symbol, hãy dùng `#available`; khi mục tiêu là khả năng phần cứng/quyền/môi trường, kiểm tra API capability hoặc trạng thái permission chuyên biệt.

## 5. Dùng @available để khai báo hỗ trợ và deprecation

`@available` áp dụng cho khai báo: type, function, property, extension hoặc API mà nhóm tự xây dựng. Nó giúp compiler ngăn caller dùng một khai báo trên OS chưa đủ mới.

~~~swift
import SwiftUI

@available(iOS 16.0, *)
struct ModernDraftNavigation: View {
    var body: some View {
        NavigationStack {
            Text("Danh sách bản nháp")
        }
    }
}
~~~

Khi khai báo type chỉ dùng cho iOS 16+, caller muốn dùng type ở app hỗ trợ iOS 15 cần một nhánh `if #available(iOS 16, *)` tương ứng:

~~~swift
struct DraftRoot: View {
    var body: some View {
        if #available(iOS 16.0, *) {
            ModernDraftNavigation()
        } else {
            NavigationView {
                Text("Danh sách bản nháp")
            }
        }
    }
}
~~~

`NavigationStack` được giới thiệu từ iOS 16; `NavigationView` đã có từ trước, có thể đóng vai trò fallback. Hai cấu trúc có thể khác nhau về route/state restoration, nên fallback cần giữ logic điều hướng nghiệp vụ phù hợp chứ không chỉ đổi tên view.

### 5.1. API không còn được khuyến nghị

~~~swift
@available(
    iOS,
    introduced: 15.0,
    deprecated: 17.0,
    message: "Dùng giao diện chỉnh sửa mới khi có thể"
)
func presentLegacyEditor() {
    // Mã tương thích cũ của ứng dụng.
}
~~~

Đây là cách **đánh dấu API của chính dự án**, không có nghĩa Apple đã deprecated một hàm như vậy. `deprecated` nghĩa là một API có thể vẫn sử dụng được nhưng compiler có thể cảnh báo và dự án cần lộ trình thay thế. **Deprecated khác removed/unavailable**; không nên xóa fallback chỉ vì compiler báo deprecated, khi app vẫn cam kết hỗ trợ OS cũ.

Một số khai báo có thể bị đánh dấu unavailable ở nền tảng nhất định:

~~~swift
@available(*, unavailable, message: "Chỉ dùng API mới thay cho lối cũ")
func forbiddenEntryPoint() {}
~~~

Ví dụ này cố ý làm hàm không thể được gọi từ Swift source; không dùng cơ chế này để “xử lý” API chưa hỗ trợ trên OS cũ nếu nhu cầu thực tế là một fallback.

### 5.2. Chú ý type xuất hiện trong chữ ký

Nếu một type chỉ có từ iOS 17, không thể đơn giản đặt nó làm kiểu của thuộc tính public trong lớp dùng cho iOS 15 rồi hy vọng `if #available` tại call site sẽ giải quyết hết. Chữ ký và sự phụ thuộc type vẫn phải biên dịch và có điều kiện availability hợp lệ.

Thiết kế nên tách lớp/extension đặc thù cho iOS mới, hoặc dùng contract/cấu trúc dữ liệu chung ở tầng domain và chỉ chuyển đổi sang type mới bên trong adapter có guard. Điều này cũng giúp tránh buộc toàn bộ ứng dụng nâng minimum chỉ vì một model giao diện.

## 6. Phân biệt điều kiện biên dịch với điều kiện runtime

Trong Swift, `#if` và `#available` xử lý hai loại câu hỏi khác nhau:

| Cú pháp | Được đánh giá khi nào? | Mục đích |
| --- | --- | --- |
| `#if DEBUG` | Biên dịch, theo compilation conditions | Mã debug-only hoặc instrumentation được kiểm soát |
| `#if canImport(UIKit)` | Biên dịch | Module/platform có thể import UIKit hay không |
| `#if swift(>=5.9)` | Biên dịch | Phiên bản ngôn ngữ Swift theo điều kiện compile |
| `if #available(iOS 16.0, *)` | Kiểm tra availability cho control flow và runtime | API chỉ tồn tại từ iOS 16 |
| `@available(iOS 16.0, *)` | Được compiler dùng để kiểm tra hợp lệ của khai báo/call site | Đánh dấu type/hàm chỉ có từ OS cụ thể |

**Đừng dùng `#if DEBUG` như một kiểm tra iOS 16.** Một app `Release` chạy iOS 16 vẫn có API đó; một app `Debug` chạy iOS 15 vẫn không có. Tương tự `#if canImport(UIKit)` cho biết bộ công cụ có UIKit, không chứng minh một method được giới thiệu trên iOS 17 đang tồn tại trên OS 15.

### 6.1. SDK cũ không biết symbol mới

Nếu nhóm vẫn dùng Xcode có iOS SDK không định nghĩa `ModernFeature`, code như sau vẫn không nhất thiết biên dịch:

~~~swift
if #available(iOS 17.0, *) {
    // ModernFeature() // SDK cũ không biết symbol này.
}
~~~

**Giải pháp là chọn toolchain có SDK chứa API cần dùng**, sau đó guard theo deployment target. Availability check không tải thêm framework mới vào SDK cũ và không làm compiler cũ hiểu cú pháp mới.

### 6.2. Thư viện binary và weak linking

Apple SDK/framework có metadata availability và cơ chế liên kết cho phép API mới được tham chiếu có điều kiện trong nhiều trường hợp. Tuy nhiên, một **framework bên thứ ba** biên dịch với minimum OS cao hơn app, hoặc SDK riêng dùng symbol không được guard, vẫn có thể khiến app không cài/chạy đúng trên OS cũ.

Quy tắc:

- Xem minimum deployment target của **app và từng dependency/module/extension**.
- Không giả định “guard lời gọi” là đủ nếu bản thân framework không hỗ trợ OS cũ.
- Kiểm tra startup trên **thiết bị OS thấp nhất**: một lỗi load framework có thể xảy ra trước khi code đi tới nhánh `if #available`.
- Nếu cần module mới riêng cho iOS mới, đánh giá kiến trúc đóng gói/linking một cách có chủ đích hoặc chọn phiên bản dependency tương thích.

Đối với mã Objective-C/dynamic runtime và selector kiểm tra bằng `responds(to:)`, cần hiểu cơ chế động của API đó; không thay thế bừa `#available` bằng việc gọi selector qua string.

## 7. Thiết kế fallback theo hợp đồng nghiệp vụ, không theo cú pháp

Một tính năng có nhiều tầng:

~~~mermaid
flowchart TD
    UI["UI / SwiftUI / UIKit"] --> CAP["Feature routing theo availability và capability"]
    CAP --> MODERN["Adapter API iOS mới"]
    CAP --> LEGACY["Adapter tương thích OS cũ"]
    MODERN --> DOMAIN["Use case / repository chung"]
    LEGACY --> DOMAIN
    DOMAIN --> DB["Lưu trữ ngoại tuyến"]
    DOMAIN --> API["Backend/đồng bộ được kiểm soát"]
~~~

Ở đây **tầng domain** không được buộc vào một type chỉ tồn tại ở phiên bản iOS mới. Cả hai nhánh UI vẫn phải cùng tuân thủ hợp đồng: kiểm tra quyền người dùng, xử lý lỗi, lưu bản nháp và trạng thái đồng bộ.

### 7.1. Phân loại fallback trước khi triển khai

| Loại tính năng | Fallback có thể chấp nhận | Khi nào phải thay đổi phạm vi hỗ trợ |
| --- | --- | --- |
| Trang trí/giao diện mới | Dùng thành phần UI cũ có hành vi tương đương | Thường không cần nâng minimum chỉ vì hiệu ứng thị giác |
| Điều hướng mới | Giữ khả năng điều hướng bằng NavigationView/coordinator cũ | Nếu flow nghiệp vụ không thể hiện đúng trên OS cũ |
| Chia sẻ văn bản/tệp | Dùng UIActivityViewController thay cho UI API mới | Nếu loại nội dung/điều kiện bảo mật không thể đáp ứng |
| Chụp/chọn ảnh | Dùng picker/framework phù hợp phiên bản; kiểm tra permission/capability | Nếu chức năng bắt buộc phụ thuộc framework chỉ có ở OS mới |
| Lưu bản nháp ngoại tuyến | Dùng storage API tương thích, migration được kiểm thử | Nếu lựa chọn storage mới không thể hỗ trợ dữ liệu cũ an toàn |
| Background sync | Dùng OS background mechanism được hỗ trợ, không hứa chạy đúng giờ | Nếu SLA sản phẩm không thể thực hiện trên dải OS đã cam kết |
| Quyền riêng tư/bảo mật | Thực hiện policy an toàn nhất mà OS cho phép | Nếu bản OS cũ không thể đáp ứng yêu cầu bảo mật bắt buộc |

**“Fallback là không làm gì”** chỉ phù hợp với tính năng tùy chọn được giải thích rõ trong UI, không phù hợp với hành động quan trọng như lưu dữ liệu, xác nhận thanh toán hoặc bảo đảm quyền truy cập.

### 7.2. Capability và availability là hai lớp kiểm tra

~~~mermaid
flowchart TD
    START["Người dùng yêu cầu tính năng"] --> OS{"API có sẵn trên OS?"}
    OS -->|"Không"| FALLBACK["API tương thích hoặc giải thích không hỗ trợ"]
    OS -->|"Có"| HW{"Thiết bị/entitlement hỗ trợ?"}
    HW -->|"Không"| FALLBACK
    HW -->|"Có"| PERM{"Quyền & tài khoản hợp lệ?"}
    PERM -->|"Không"| DENY["Xin quyền/hướng dẫn hoặc từ chối an toàn"]
    PERM -->|"Có"| ACTION["Thực thi qua SDK"]
    ACTION --> RESULT["Kiểm tra kết quả, lỗi và lưu bền vững"]
~~~

Một camera API có mặt trên iOS không có nghĩa thiết bị hoặc simulator có camera phần cứng. Một background API tồn tại không có nghĩa OS cấp cơ hội chạy ngay. Một permission đã được cấp tháng trước không có nghĩa nó chưa bị thu hồi.

## 8. Kiến trúc SwiftUI/UIKit cùng hỗ trợ nhiều OS

SwiftUI thường thêm component/modifier mới theo từng phiên bản hệ điều hành. UIKit có thể có API tương thích lâu hơn cho một số thao tác. Cách bền vững là **chọn UI mới ở ranh giới nhỏ**, còn use case và model nghiệp vụ duy trì chung.

### 8.1. Điều hướng iOS 15 và iOS 16+

Trong ví dụ ở mục 5, iOS 16+ sử dụng `NavigationStack`, còn iOS 15 sử dụng `NavigationView`. Cần chú ý các điểm không giống nhau:

- Cơ chế quản lý navigation path và deep link state.
- Trạng thái màn hình sau scene restoration hoặc khi app được mở bằng URL.
- Hành vi nút Back, toolbar và presentation.
- Cách giao diện thích ứng trên iPhone/iPad, chia nhiều cửa sổ hoặc thay đổi kích thước.
- Hành vi với Dynamic Type, VoiceOver và Reduce Motion.

**Không copy toàn bộ logic nghiệp vụ thành hai bản chỉ vì navigation API khác.** Đưa lệnh `openDraft(id)`, `saveDraft`, `synchronize` về model/use case chung, và để adapter UI quyết định điều hướng.

### 8.2. Observation mới không buộc phải nâng toàn bộ app

Hệ thống **Observation** với macro `@Observable` được giới thiệu trong hệ sinh thái iOS 17. Ứng dụng có minimum thấp hơn có thể tiếp tục sử dụng `ObservableObject` cùng `@StateObject`/`@ObservedObject` theo API phù hợp.

Sự lựa chọn cần đánh giá:

1. Code đang quản lý trạng thái ở đâu? Có gắn với scene/feature owner?
2. Thay đổi framework observation có lợi ích rõ ràng nào?
3. Toolchain có hỗ trợ macro và API cần thiết không?
4. Nếu có hai loại model, ai chuyển đổi giữa chúng?
5. UI test và memory graph có phát hiện task/observer bị giữ lại sau khi đóng màn hình không?

Chỉ “bọc `@Observable` bằng `#available`” mà không tách khai báo và caller có thể không đủ nếu type bị tham chiếu ở nơi chưa đảm bảo availability. Tốt hơn là giữ contract độc lập OS, đánh dấu phần adapter mới và kiểm thử cả hai nhánh.

### 8.3. Tài liệu API có thể có deprecation trên OS mới

Một API cũ có thể được ghi “deprecated từ iOS X” trong SDK nhưng vẫn là **fallback hợp lệ** cho app hỗ trợ iOS thấp hơn. Nhóm nên:

- bọc code cũ vào adapter có trách nhiệm rõ;
- ghi lý do còn giữ và OS tối thiểu của sản phẩm;
- đo mức độ người dùng OS cũ;
- xác định điều kiện bỏ fallback khi chính sách sản phẩm thay đổi;
- tránh để warnings quan trọng khác bị chìm trong hàng loạt warning deprecation chưa quản lý.

## 9. Tính tương thích của quyền truy cập và phần cứng

Availability là **điều kiện cần nhưng chưa đủ** khi gọi camera, ảnh, vị trí, thông báo hoặc sinh trắc học.

### 9.1. Photo Picker không đồng nhất với quyền đọc toàn bộ thư viện

Ví dụ nhóm muốn cho người dùng chọn ảnh cho bản nháp:

- `PHPickerViewController` (PhotosUI) có từ iOS 14.
- SwiftUI `PhotosPicker` có từ iOS 16.
- Nếu minimum iOS 15, có thể dùng `PhotosPicker` trên OS đủ mới và fallback sang `PHPickerViewController` trong UIViewControllerRepresentable trên OS thấp hơn.
- System picker do người dùng điều khiển thường cho phép lựa chọn ảnh mà **không cần xin quyền truy cập toàn bộ thư viện** theo cùng cách như một app muốn duyệt tất cả ảnh qua Photo Library API.

**Bẫy availability:** không đặt một thuộc tính `PhotosPickerItem` chỉ có từ OS mới vào một View model dùng rộng rãi trên iOS 15 mà không cấu trúc availability hợp lệ. Một cách tránh ràng buộc là trả về dữ liệu đã chuẩn hóa như file/asset ID, kích thước, MIME type và URL tạm được kiểm soát qua interface chung.

### 9.2. Camera/Location/Notification còn phụ thuộc quyền

Ví dụ kịch bản camera:

1. Xác định API có trong SDK và runtime iOS hiện tại.
2. Kiểm tra thiết bị có camera phù hợp.
3. Có `NSCameraUsageDescription` trong Info.plist khi sử dụng camera, diễn giải mục đích xin quyền phù hợp.
4. Kiểm tra trạng thái authorization và xử lý các nhánh `authorized`, `denied`, `restricted`, `notDetermined` theo API thực tế.
5. Thực hiện session trên các queue/actor phù hợp và dừng khi không còn owner.
6. Xử lý việc quyền thay đổi ở Settings hoặc khi app quay lại foreground.

**Không dùng `if #available` thay thế cho permission check**, và không dùng thông điệp “iOS quá cũ” khi nguyên nhân là quyền bị từ chối. Tương tự, iOS có thể thay đổi chính sách riêng tư/giới hạn background theo phiên bản; cần đọc hướng dẫn SDK đúng OS thay vì dùng một logic cố định cho mọi thiết bị.

### 9.3. Phần cứng và mô hình thiết bị

iPadOS dùng availability được khai báo theo nền tảng iOS đối với nhiều API, nhưng giao diện nhiều cửa sổ, camera, bàn phím, bộ nhớ và phương thức trình bày có thể khác iPhone. Một thiết bị có iOS mới vẫn có thể thiếu phần cứng hoặc tính năng cần thiết. Cần kiểm tra các API capability chuyên biệt thay vì dùng bảng “OS >= X thì chắc chắn có NFC/camera/sinh trắc”.

## 10. Availability của API không bảo đảm tác vụ nền

Ví dụ một ứng dụng khảo sát cần đồng bộ bản nháp khi kết nối mạng trở lại. `BGTaskScheduler` là API nền có từ iOS 13; dùng được một API không có nghĩa yêu cầu sẽ chạy **đúng thời điểm** hoặc **sống vô điều kiện khi người dùng force-quit**.

Cần kiểm tra riêng:

- API và loại `BGTask` được hỗ trợ trên OS/toolchain đang dùng.
- App capabilities/background modes và Info.plist identifiers khi contract yêu cầu.
- Lúc đăng ký handler, đặt lịch, điều kiện mạng/nguồn điện và hạn xử lý.
- Cách lưu phiếu/job state vào database để khôi phục nếu process bị thu hồi.
- Hành vi expiration/cancellation; không giữ `UIViewController` hay SwiftUI View trong background handler.
- Sự khác biệt giữa **app bị hệ thống kết thúc** và **người dùng chủ động force-quit**, cùng giới hạn scheduling theo OS.

### 10.1. Không nhầm Swift Task với công việc bền vững

~~~swift
Task {
    await viewModel.refreshDrafts()
}
~~~

Swift concurrency `Task` thuận tiện để chạy hàm async khi màn hình đang hoạt động, nhưng bản thân Task trong process **không được đảm bảo tiếp tục sau process death**. SwiftUI `.task` gắn với view lifecycle/identity có thể bị cancel khi view biến mất.

Với đồng bộ bền vững:

~~~text
UI: Lưu bản nháp vào persistent store
  → Ghi trạng thái PENDING và draftId
  → Đề nghị background work theo cơ chế được OS hỗ trợ
Process có thể kết thúc
  → Handler được tạo lại nếu/ khi OS cấp thời gian
  → Đọc draftId + state từ storage
  → Kiểm tra auth/permission hiện hành
  → Gửi request với idempotency key và cập nhật DB
UI mới
  → Nạp/quan sát trạng thái từ storage
~~~

Nguyên tắc này vẫn đúng khi app chọn fallback UI khác nhau trên iOS 15/16/17: **khả năng lưu offline và khôi phục không được phụ thuộc vào một view API chỉ có trên OS mới**.

### 10.2. Background URLSession và các giới hạn riêng

Với truyền tải tệp phù hợp, background `URLSession` là cơ chế được hệ thống hỗ trợ. Hành vi khi app bị suspend, terminate hay người dùng force-quit không giống nhau; cần kiểm tra contract theo từng trường hợp. Không tự tạo vòng lặp polling bằng timer trong `AppDelegate` rồi gọi đó là background sync đáng tin.

## 11. Framework, Swift Package và deployment target phụ thuộc

Không phải lỗi tương thích nào cũng nằm ở phần app source. Dependency có thể nâng minimum OS hoặc đòi toolchain mới.

Ví dụ một Swift Package khai báo:

~~~swift
// Bên trong Package.swift của một package, dưới dạng ví dụ:
platforms: [
    .iOS(.v15)
],
~~~

Đoạn trên là **một phần trong lời gọi `Package(...)`**, không phải toàn bộ manifest package có thể build độc lập. Nó cho biết package dự định hỗ trợ iOS 15 trở lên. Nếu app min iOS 15 phụ thuộc package chỉ hỗ trợ iOS 17, không thể mặc nhiên giải quyết bằng một guard quanh hàm gọi; trước tiên phải xem dependency có thể được tích hợp vào app với deployment target đó không.

### 11.1. Checklist trước khi nâng SDK

1. Đọc minimum deployment target và Swift language/toolchain requirement của package/framework.
2. Kiểm tra tất cả extension target, widget, share extension, framework nội bộ dùng cùng dependency.
3. Xem API đã bị thay đổi, đánh dấu deprecated, removed hoặc cần entitlement mới hay không.
4. Build cả cấu hình Debug và Release/Archive, vì khả năng tối ưu/linking có thể làm lộ lỗi khác.
5. Chạy trên thiết bị/simulator **đang ở minimum OS thật**, không chỉ compile bằng SDK mới.
6. Kiểm tra privacy manifest, signing, Info.plist usage descriptions và chính sách phân phối khi áp dụng.
7. Ghi lại dependency resolution và phiên bản Xcode để có thể tái lập build.

Framework nhị phân có thể gây lỗi lúc load trước khi tới nhánh fallback. Khi nghi ngờ, xem console crash, dyld/symbol errors, binary linkage và deployment target đã resolve thay vì chỉ tìm `#available` trong Swift source.

### 11.2. Dùng mã native trong dự án đa nền tảng

Flutter và React Native có plugin native iOS, Kotlin Multiplatform có iOS implementation của interface chung. Một lớp Dart/JS/Kotlin common **không xóa giới hạn availability của framework Apple**.

Nên đặt adapter iOS ở ranh giới:

~~~text
Cross-platform feature layer
     ↓ interface: pickPhoto / shareDraft / scheduleSync
iOS adapter
     ├── API mới nếu runtime + capability hỗ trợ
     └── API tương thích hoặc trả trạng thái “không hỗ trợ”
     ↓
iOS permissions, system picker, OS background APIs
~~~

Phải khai báo minimum iOS của cả plugin/framework và app runner, kiểm thử binary trên OS thấp nhất. Không bắt buộc viết một check `if #available` trong mọi file JS/Dart nếu logic gốc chỉ cần adapter native trả capability đúng.

## 12. Kiểm thử đa phiên bản: ma trận tối thiểu có ý nghĩa

Lấy chính sách **min iOS 15** làm ví dụ. Vì không có một OS duy nhất đại diện cho mọi người dùng, cần ít nhất các mức:

| Nhóm thử | OS minh họa | Mục tiêu | Tình huống ưu tiên |
| --- | --- | --- | --- |
| **Minimum supported** | iOS 15.x | Chứng minh fallback, khả năng cài/khởi chạy và các dependency cũ hoạt động | Mở app, Share fallback, lưu offline, permission denied, process restart |
| **Ranh giới API mới** | iOS 16.x | Chứng minh nhánh API vừa có được gọi đúng | ShareLink, NavigationStack, deep link, luồng chọn ảnh |
| **Một phiên bản cao hơn** | iOS 17.x | Kiểm tra API vẫn hoạt động, cảnh báo deprecation và hành vi mới | UI state, đa cửa sổ iPad, background, accessibility |
| **Bản OS mới nhất nằm trong phạm vi phát hành** | Xác định ở thời điểm release | Phát hiện thay đổi hệ điều hành mà bộ test cũ chưa biết | Startup, SDK bên thứ ba, permissions, performance, release build |

Số phiên bản trong bảng chỉ là **ma trận mẫu**, không giới hạn QA ở ba bản này. Trong dự án thực, chọn **minimum thực tế**, bản có API introduction quan trọng, bản OS được người dùng sử dụng nhiều và các bản mới cần hỗ trợ. Có thể cần nhiều patch version nếu lỗi chỉ xuất hiện sau bản cập nhật nhỏ.

### 12.1. Đừng chỉ test simulator mới

- **Simulator:** hữu ích cho UI, chuyển nhánh `#available`, unit/UI test, giao diện iPhone/iPad ở các OS runtime được Xcode cài đặt hỗ trợ.
- **Thiết bị thật:** cần cho camera, hiệu năng, bộ nhớ, pin, quyền riêng tư, mạng di động, background scheduling và tương tác phần cứng.
- **Bản build Release/TestFlight:** phát hiện khác biệt tối ưu, ký/capabilities, bundle ID, dữ liệu sản xuất thử và symbolication so với Debug.
- **Thiết bị cũ dung lượng thấp:** có thể lộ lỗi memory pressure hoặc khôi phục sau process death mà simulator cấu hình mạnh khó tái hiện.

Không bắt buộc mọi test chạy trên mọi tổ hợp; hãy thiết kế phân tầng smoke, regression, compatibility và thiết bị chuyên biệt dựa trên rủi ro.

### 12.2. Các chiều kiểm thử ngoài OS

| Chiều | Trường hợp cần kiểm tra |
| --- | --- |
| **Kích thước thiết bị** | iPhone nhỏ/lớn, iPad, Split View/multiwindow khi ứng dụng hỗ trợ |
| **Ngôn ngữ và chữ** | Tiếng Việt/Anh, text dài, Dynamic Type, VoiceOver, RTL nếu có |
| **Hiển thị** | Dark Mode, contrast, Reduce Motion |
| **Mạng** | Wi-Fi, offline, kết nối chậm, timeout, đổi mạng, trả lỗi API |
| **Quyền** | Not determined, denied, restricted, granted; thu hồi trong Settings |
| **Vòng đời** | Active → background → foreground, scene recreation, OS termination |
| **Đăng nhập** | Chưa login, token hết hạn, logout/account switch |
| **Dữ liệu ngoại tuyến** | Bản nháp đã ghi, migration sau upgrade, sync retry/idempotency |
| **Phân phối** | Debug, Release, TestFlight; bundle ID và entitlement phù hợp |
| **Thư viện** | Cập nhật SDK, thay toolchain, package minimum OS và lỗi load framework |

**Test nâng cấp ứng dụng khác với test cài mới.** Người dùng nâng từ một bản dùng storage schema cũ có dữ liệu thật; ngay cả khi iOS đủ mới, migration lỗi có thể làm mất bản nháp. Cần thử nâng cấp trên dữ liệu test có schema trước đó, đồng thời thử khôi phục sau process death.

## 13. Dùng công cụ Xcode để kiểm tra build và runtime

### 13.1. Xác minh target và configuration

Trong Xcode:

1. Chọn project và **app target**.
2. Mở **General / Minimum Deployments** hoặc **Build Settings** tương ứng với phiên bản Xcode đang dùng.
3. Xem giá trị `iOS Deployment Target` theo các build configuration (ví dụ Debug/Release hoặc staging/prod).
4. Kiểm tra app extension/target liên quan, SDK/framework và package dependencies.
5. Với scheme cụ thể, kiểm tra action `Run` và `Archive` có đang dùng đúng configuration.

Một lệnh minh họa trên **macOS có Xcode**, chạy từ thư mục dự án thực:

~~~bash
xcodebuild -project FieldNotes.xcodeproj \
  -scheme FieldNotes \
  -configuration Release \
  -showBuildSettings | grep IPHONEOS_DEPLOYMENT_TARGET
~~~

`FieldNotes.xcodeproj` và `FieldNotes` chỉ là tên mẫu. Nếu dự án dùng workspace (ví dụ quản lý dependency bằng workspace), dùng các tham số `-workspace` và `-scheme` phù hợp. Kết quả dòng build settings được resolve mới là nguồn cần đối chiếu; không giả định một giá trị trong file `.xcconfig` luôn thắng override tại target.

### 13.2. Xem runtime simulator có sẵn

~~~bash
xcrun simctl list devices available

xcodebuild -project FieldNotes.xcodeproj \
  -scheme FieldNotes \
  -showdestinations
~~~

Dùng danh sách simulator mà **Xcode của máy hiện có**; không giả định mọi runtime OS đều được cài hoặc tương thích với bản Xcode đó. Nếu muốn test OS cụ thể chưa có simulator, phải cài runtime hỗ trợ hoặc sử dụng thiết bị thật/thông qua hạ tầng test được phép.

### 13.3. Lệnh chạy UI/unit test trên simulator được chọn

~~~bash
xcodebuild test \
  -project FieldNotes.xcodeproj \
  -scheme FieldNotes \
  -destination 'platform=iOS Simulator,id=SIMULATOR_UDID'
~~~

Thay `SIMULATOR_UDID` bằng ID từ danh sách simulator hợp lệ, không lấy string mẫu làm ID thật. CI nên cố định Xcode/toolchain và ghi OS version của simulator trong kết quả test, tránh chỉ ghi “tests passed”.

### 13.4. Debug khi nhánh fallback không chạy đúng

- Đặt breakpoint tại điều kiện `#available` và nhánh API mới/fallback.
- Xác định **OS của thiết bị đang chạy thật**, không chỉ phiên bản SDK ở build log.
- Quan sát UI qua Debug View Hierarchy, Xcode console/Logger và call stack.
- Trên iOS cũ, nếu app crash trước khi mở màn hình, kiểm tra **linking/dyld/framework availability** thay vì đổ lỗi cho ViewBuilder.
- Dùng Instruments/Memory Graph nếu adapter mới tạo vòng retain cycle hoặc background task giữ UI quá lâu.
- Kiểm tra symbolication đúng dSYM cho bản Release/TestFlight khi lỗi chỉ xuất hiện trên bản phân phối.

Không đưa access token, dữ liệu camera, GPS hoặc nội dung bản nháp thật vào log. Có thể log an toàn `feature=share, route=legacy, os_major=15` theo quy định telemetry và quyền riêng tư của dự án; không cần ghi toàn bộ thông tin cá nhân để xác minh availability branch.

## 14. Test chính sách bằng abstraction thay vì giả mạo OS

Một unit test thông thường không thể biến iOS runtime thành phiên bản khác chỉ bằng sửa `UIDevice.current.systemVersion`. Hãy **tách chính sách lựa chọn** khỏi kiểm tra API cụ thể:

~~~swift
enum ShareRoute: Equatable {
    case modern
    case legacy
}

struct SharePolicy {
    func route(
        modernAPIAvailable: Bool,
        userAllowedToShare: Bool
    ) -> ShareRoute? {
        guard userAllowedToShare else { return nil }
        return modernAPIAvailable ? .modern : .legacy
    }
}
~~~

Unit test có thể kiểm tra các tổ hợp input/permission:

~~~swift
import XCTest

final class SharePolicyTests: XCTestCase {
    func testFallbackWhenModernAPIUnavailable() {
        let policy = SharePolicy()
        XCTAssertEqual(
            policy.route(
                modernAPIAvailable: false,
                userAllowedToShare: true
            ),
            .legacy
        )
    }

    func testDoNotShareWithoutPermission() {
        let policy = SharePolicy()
        XCTAssertNil(
            policy.route(
                modernAPIAvailable: true,
                userAllowedToShare: false
            )
        )
    }
}
~~~

**Nhưng đây chưa phải test iOS availability thực tế.** Adapter phải chuyển kết quả của `if #available(iOS 16, *)` thành input/nhánh đúng khi chạy trên iOS 15 và 16+, và phải có test UI/integration trên OS tương ứng. Không sử dụng boolean giả như một cách vượt qua bảo vệ compiler cho symbol mới.

Cũng cần phân biệt **quyền ứng dụng cho phép chia sẻ** (ví dụ role đối với tài liệu) với **OS permission**. Đoạn policy trên minh họa điều kiện nghiệp vụ; API system share sheet riêng có contract quyền của nó.

## 15. Tình huống xuyên suốt: phiếu hiện trường và ảnh ngoại tuyến

Giả sử ứng dụng `FieldNotes` chạy từ iOS 15, cho nhân viên tạo phiếu **F-204** (dữ liệu giả), chụp hoặc chọn ảnh, lưu offline, chia sẻ bản tóm tắt và đề nghị đồng bộ khi có mạng.

Yêu cầu:

- Người dùng iOS 15 phải lưu/khôi phục phiếu được, dù chưa có `ShareLink` hoặc `PhotosPicker` của iOS 16.
- Trên iOS 16+, app tận dụng UI API mới nếu không làm thay đổi quyền và logic nghiệp vụ.
- Khi người dùng đóng app hoặc OS thu hồi process, dữ liệu đã lưu không mất.
- Chia sẻ chỉ chứa thông tin được phép; đồng bộ không gửi dữ liệu của account cũ sau logout.
- iOS/iPadOS có thể khác nhau về presentation và số cửa sổ, nhưng không được trộn state giữa hai phiếu.

### 15.1. Sơ đồ thành phần

~~~mermaid
flowchart TD
    EDIT["DraftEditor: SwiftUI"] --> PICK["PhotoPickerAdapter"]
    PICK --> MOD["PhotosPicker khi OS hỗ trợ"]
    PICK --> OLD["PHPicker fallback"]
    EDIT --> SAVE["SaveDraftUseCase"]
    SAVE --> LOCAL["Persistent DraftStore: F-204"]
    EDIT --> SHARE["ShareAdapter"]
    SHARE --> NEW["ShareLink từ iOS 16+"]
    SHARE --> LEGACY["UIActivityViewController"]
    SAVE --> SCHED["Background sync request"]
    SCHED --> HANDLER["Handler được tạo lại theo OS lifecycle"]
    HANDLER --> LOCAL
    HANDLER --> API["HTTPS API / auth / idempotency"]
    LOCAL --> EDIT
~~~

Ghi chú: sơ đồ diễn tả **cách tách trách nhiệm**, không có nghĩa UI trực tiếp cầm toàn bộ API mới/fallback trong một type duy nhất. Adapter nên có hợp đồng đầu vào/đầu ra rõ và kiểm soát data privacy.

### 15.2. Hai lỗi dễ nhầm với vấn đề availability

**Lỗi A — chỉ iOS 15 không thấy nút Chia sẻ.** Developer đã dùng `ShareLink` trực tiếp trong view mà không tạo fallback, hoặc đã guard nhưng nhánh else là `EmptyView()`. Cách sửa: cung cấp sheet UIKit tương đương, test iOS 15, xác nhận dữ liệu được phép chia sẻ.

**Lỗi B — bản nháp biến mất khi process bị kết thúc trên iOS cũ.** Nguyên nhân có thể là ViewModel chỉ giữ state trong RAM, không phải `#available`. Cách sửa: ghi dữ liệu vào persistent repository trước khi hiển thị trạng thái “đã lưu”, khôi phục bằng ID khi app khởi chạy lại và kiểm thử storage migration.

**Lỗi C — task đồng bộ không chạy ngay ở iOS 17.** Điều đó không tự chứng minh API bị lỗi. Background scheduler chịu policy của OS, quyền, mạng, pin và trạng thái app. Phải xem handler có được gọi, job đã đăng ký hợp lệ chưa, trạng thái offline có bền không và thiết bị có đủ điều kiện không.

### 15.3. Quy trình xác minh tính năng

1. Build app với deployment target iOS 15 và SDK có các API dùng trong cả hai nhánh.
2. Trên iOS 15: tạo F-204, chọn ảnh bằng fallback phù hợp, lưu offline, chia sẻ qua sheet UIKit.
3. Trên iOS 16+: cùng dữ liệu và thao tác, xác minh `ShareLink`/`PhotosPicker` đúng permission/UX.
4. Trên các OS được hỗ trợ: thoát màn hình, đưa app xuống nền, kiểm tra UI restoration và dữ liệu persistent.
5. Kiểm tra trường hợp chưa login, hết phiên, quyền camera bị từ chối, ảnh không còn truy cập được.
6. Thử đồng bộ sau khi mạng phục hồi, xem log đã ẩn PII, đảm bảo idempotency và không gửi nhầm account.
7. Kiểm tra bản Release/TestFlight trên thiết bị thật và lưu build/OS/test result.

Không gộp “không có API mới” với “quyền bị từ chối” thành cùng một thông báo. Mỗi trường hợp cần thông báo và cách xử lý khác nhau.

## 16. Những lỗi phổ biến và cách sửa

| Triệu chứng | Nguyên nhân cần xác minh | Hướng khắc phục |
| --- | --- | --- |
| Swift báo API chỉ có từ iOS 16 | Minimum app thấp hơn API introduction | Guard `if #available` hoặc đánh dấu khai báo và thêm fallback |
| Compiler không tìm thấy symbol dù đã có `#available` | SDK/Xcode quá cũ hoặc import sai module | Dùng toolchain phù hợp, import module chính xác |
| App crash khi khởi động trên iOS thấp nhất | Dependency/framework không hỗ trợ OS hoặc linking lỗi | Kiểm tra binary/framework minima, dyld log, startup trên thiết bị OS thấp nhất |
| App cài được nhưng nút chia sẻ mất trên iOS 15 | Fallback UI chưa được xây | Dùng UIActivityViewController/adapter hoặc thông báo rõ nếu optional |
| `@available` đặt trên type mới nhưng caller không có guard | Chữ ký/type được tham chiếu từ nơi chạy trên OS cũ | Tách adapter, guard caller, giữ domain types trung lập |
| `#if DEBUG` bật/tắt code theo OS | Nhầm compiler flag với runtime availability | Dùng `#available` cho API, `#if DEBUG` cho instrumentation |
| iPad popover/share sheet khác iPhone | Presentation style/hardware và scene khác | Kiểm thử iPad, điểm neo popover, accessibility |
| iOS đủ mới nhưng camera báo lỗi | Quyền/thiết bị/entitlement/capability chưa đáp ứng | Kiểm tra API riêng cho capability và authorization |
| Job nền không chạy ngay | Scheduler chịu chính sách runtime, không đảm bảo giờ | Kiểm tra BGTask registration, constraints, expiration, storage |
| Bản nháp mất sau process death | Chỉ nằm trong `@StateObject` hoặc RAM | Ghi persistent storage, đọc lại theo ID |
| Nâng Swift Package làm lỗi build OS cũ | Package/framework min OS cao hơn app | Chọn version hỗ trợ, thay dependency hoặc quyết định tăng min |
| Release hoạt động khác Debug | Scheme/config, optimizer/linking/entitlement khác | Test Archive/TestFlight và kiểm tra build settings được resolve |
| Simulator mới chạy tốt nhưng thiết bị cũ chậm | Memory/thermal/hardware khác | Profile/test thiết bị thật và cải thiện fallback |
| Cảnh báo deprecation dày đặc | Chưa có kế hoạch migration | Khoanh adapter, quy định thời điểm bỏ, tránh che warning quan trọng |
| Một nhánh UI không kiểm tra quyền dữ liệu | Mới/cũ có logic nghiệp vụ khác nhau | Chia sẻ use case, auth và validation ở tầng domain |

## 17. Bài tập thực hành

### Bài A — Dự đoán nhánh chạy

Ứng dụng có deployment target iOS 15, được build bằng SDK có `ShareLink`. Xét mã:

~~~swift
if #available(iOS 16.0, *) {
    print("modern")
} else {
    print("legacy")
}
~~~

Hãy cho biết output khi chạy trên thiết bị iOS 15, iOS 16 và iOS 17. Nếu chuyển sang `#if DEBUG` thì vì sao không còn kiểm tra đúng mục tiêu?

### Bài B — Thiết kế fallback chia sẻ

Ứng dụng cho người dùng chia sẻ một đoạn văn bản từ phiếu khảo sát. Trên iOS 16+ dùng `ShareLink`. Hãy thiết kế bản iOS 15 bằng `UIActivityViewController`, kèm cách bảo đảm cả hai nhánh không chia sẻ access token và không bỏ qua kiểm tra quyền nghiệp vụ.

### Bài C — Phân biệt lỗi SDK với lỗi runtime

Developer dùng Xcode/SDK cũ và nhận lỗi “Cannot find … in scope” cho một API mới, dù đã đặt `if #available(iOS 17, *)`. Cần kiểm tra những gì? Nếu sau khi cập nhật Xcode mã build được nhưng app không khởi động trên OS min thì nghi vấn khác gì?

### Bài D — Ma trận iOS tối thiểu

Sản phẩm cam kết iOS 15+, có mã SwiftUI dùng API giới thiệu từ iOS 16 và một thư viện mới chỉ hỗ trợ iOS 17+. Đề xuất ít nhất ba phương án kiến trúc/sản phẩm và phân tích chi phí, người dùng bị ảnh hưởng, test burden và rủi ro phát hành.

### Bài E — Offline và background

Một phiếu F-204 đã được người dùng lưu ở iOS 15 rồi đưa app xuống nền. Sau process death, app mở lại và không tìm thấy phiếu dù màn hình trước đó đã hiển thị “Đã lưu”. Đây có chắc là lỗi availability không? Thiết kế đường dữ liệu và test giúp xác nhận nguyên nhân.

### Bài F — Quyền và capability

Cùng chạy iOS 17, một thiết bị chọn ảnh thành công, một thiết bị khác báo lỗi camera. Hãy phân biệt OS API availability với phần cứng, quyền, cấu hình Info.plist và trạng thái đăng nhập; chọn loại log và test cần thiết.

<details>
<summary>Gợi ý tự đối chiếu</summary>

- **A:** iOS 15 in `legacy`; iOS 16 và iOS 17 in `modern`. `#if DEBUG` chỉ xét cấu hình build và không thay đổi theo phiên bản OS trên thiết bị.
- **B:** Dùng `UIViewControllerRepresentable` bọc `UIActivityViewController` hoặc coordinator UIKit tương đương. Tầng nghiệp vụ kiểm tra tài liệu được phép chia sẻ, tạo nội dung an toàn rồi adapter chỉ lo trình bày trên OS tương ứng.
- **C:** Kiểm tra phiên bản Xcode/SDK, import module, cú pháp/tên symbol. Nếu crash khởi động ở OS min sau khi build thành công, xem framework minimum/linking/dyld và code tại startup; guard ở call site không luôn giải quyết framework không hỗ trợ.
- **D:** (1) Giữ iOS 15 và phiên bản dependency tương thích; (2) thay dependency bằng adapter/tự triển khai hợp đồng cũ; (3) nâng minimum lên iOS 17 và thông báo tác động tới người dùng. Không thể chỉ dùng `#available` để bỏ qua minimum của dependency bắt buộc.
- **E:** Không chắc. State chỉ ở RAM không sống qua process death. Cần ghi bền vững, xác nhận commit, lưu ID và khôi phục từ database; đồng bộ nền là job có trạng thái riêng, không thay persistence.
- **F:** Kiểm tra camera/device capability, trạng thái authorization, usage description, session lifecycle, loại ảnh/tệp và nguồn lỗi SDK; OS version chỉ trả lời một phần.

</details>

## 18. Checklist trước khi phát hành

### Quyết định kỹ thuật

- [ ] Minimum iOS được chọn theo người dùng, SDK và chi phí hỗ trợ; có người chịu trách nhiệm phê duyệt.
- [ ] Các build configuration, app target và extension target được kiểm tra deployment target thực tế.
- [ ] Các API mới có `#available`/`@available` đúng nơi cần; không dùng `#if DEBUG` hoặc so chuỗi OS để thay thế.
- [ ] Mỗi tính năng cốt lõi có fallback khả thi hoặc quyết định ngừng hỗ trợ OS cũ được công bố rõ.
- [ ] Dependency/framework và Swift toolchain tương thích với minimum OS.
- [ ] Domain, auth, lưu trữ offline và job state không phụ thuộc trực tiếp vào type của API UI chỉ có trên OS mới.

### Kiểm thử chất lượng và an toàn

- [ ] Test **minimum OS** trên simulator hoặc thiết bị thật phù hợp, gồm launch, auth, permission, lưu/khôi phục bản nháp.
- [ ] Test cả hai phía của ranh giới introduction của API quan trọng.
- [ ] Test iPad/scene/màn hình nhỏ, Dynamic Type, VoiceOver và cách trình bày fallback.
- [ ] Test offline → online, process termination, background task theo điều kiện OS và không gửi trùng.
- [ ] Test cài mới và nâng cấp từ phiên bản đã phát hành, bao gồm database migration.
- [ ] Test Release/TestFlight trên thiết bị thật, giữ dSYM và thông tin binary để đọc crash.
- [ ] Log chẩn đoán không để lộ token, ảnh riêng tư, GPS hoặc payload nghiệp vụ.
- [ ] Kiểm tra thay đổi toolchain/App Store policy tại thời điểm phát hành, không dựa trên một ma trận cũ cố định.

## 19. Tổng kết

- **Deployment target** quy định OS tối thiểu mà app muốn hỗ trợ; **SDK/Xcode** quyết định API nào compiler biết; **runtime OS** quyết định API thực sự có sẵn khi chạy.
- **`#available` kiểm tra nhánh sử dụng API**, còn **`@available` mô tả điều kiện hợp lệ của khai báo**. `#if DEBUG` và điều kiện compiler không thay thế kiểm tra runtime OS.
- **Compatibility không chỉ là build thành công**: phải có fallback đúng nghiệp vụ, kiểm tra phần cứng, permission, dependency, signing và lifecycle.
- **API mới không làm Task/worker chạy bền vững hơn**, không tự lưu bản nháp hay giữ quyền đã bị thu hồi. Công việc ngoại tuyến và background cần storage/scheduler đúng contract của hệ thống.
- **Thiết kế adapter và contract chung** giúp một tính năng có nhiều cách triển khai theo iOS version mà không nhân đôi logic nghiệp vụ.
- **Test ở minimum OS và các ranh giới API introduction** là điều kiện thiết yếu trước phát hành; simulator mới nhất không đại diện cho toàn bộ người dùng.

Một sản phẩm iOS được quản lý availability tốt là sản phẩm **biết chính xác phiên bản nào được hỗ trợ, nêu rõ khả năng trên từng thiết bị, không gọi API ngoài giới hạn, và vẫn bảo toàn dữ liệu/nghiệp vụ khi UI hoặc process thay đổi**.

## Tài liệu tham khảo chính thức

- Apple Developer — [Checking the availability of APIs](https://developer.apple.com/documentation/swift/checking-the-availability-of-apis).
- The Swift Programming Language — [Attributes: Available](https://docs.swift.org/swift-book/documentation/the-swift-programming-language/attributes/).
- The Swift Programming Language — [Statements: Availability Condition](https://docs.swift.org/swift-book/documentation/the-swift-programming-language/statements/).
- Apple Developer — [ShareLink](https://developer.apple.com/documentation/swiftui/sharelink).
- Apple Developer — [UIActivityViewController](https://developer.apple.com/documentation/uikit/uiactivityviewcontroller).
- Apple Developer — [NavigationStack](https://developer.apple.com/documentation/swiftui/navigationstack).
- Apple Developer — [PhotosPicker](https://developer.apple.com/documentation/photosui/photospicker).
- Apple Developer — [PHPickerViewController](https://developer.apple.com/documentation/photosui/phpickerviewcontroller).
- Apple Developer — [Observation](https://developer.apple.com/documentation/observation).
- Apple Developer — [BGTaskScheduler](https://developer.apple.com/documentation/backgroundtasks/bgtaskscheduler).
- Apple Developer — [Configuring background execution modes](https://developer.apple.com/documentation/xcode/configuring-background-execution-modes).
- Apple Developer — [Configuring your app's minimum deployment target](https://developer.apple.com/documentation/xcode/configuring-your-app-s-minimum-deployment-target).
- Apple Developer — [Xcode build settings reference](https://developer.apple.com/documentation/xcode/build-settings-reference).
- Apple Developer — [Running your app in Simulator or on a device](https://developer.apple.com/documentation/xcode/running-your-app-in-simulator-or-on-a-device).
