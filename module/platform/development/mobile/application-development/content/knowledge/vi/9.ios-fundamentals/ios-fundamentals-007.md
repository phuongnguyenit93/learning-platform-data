# Phân biệt API hệ thống, framework và thư viện tích hợp

## Mục tiêu và phạm vi

Khi lập trình iOS, người học thường gặp các câu như “dùng API camera”, “import framework AVFoundation”, “cài SDK quét mã vạch”, hoặc “thêm thư viện bằng Swift Package Manager”. Những câu này mô tả **các cấp độ khác nhau** của hệ sinh thái phần mềm, không phải bốn lựa chọn đối lập. Hiểu đúng giúp nhóm chọn đúng công cụ, xác định phần nào hệ điều hành chịu trách nhiệm, phần nào là mã của ứng dụng và phần nào phải bảo trì cùng nhà cung cấp.

Bài thuộc chương **Nền tảng iOS** của module **MOBILE_APPLICATION_DEVELOPMENT**: thiết kế, kiểm thử và phát hành ứng dụng di động Android/iOS; sử dụng SDK gốc, quản lý vòng đời, quyền truy cập, dữ liệu ngoại tuyến, tác vụ nền; đồng thời cân nhắc giải pháp đa nền tảng. Bài này tập trung vào **khả năng của iOS và cách đóng gói, tích hợp thành phần vào ứng dụng Swift**, không giả định mọi API hay thư viện dùng được trên mọi phiên bản iOS.

Sau bài học, người học có thể:

- Giải thích sự khác nhau giữa **API**, **framework**, **library**, **module**, **SDK** và **package manager**.
- Tìm đúng framework Apple cho những nhu cầu như giao diện, mạng, camera, vị trí, thông báo, lưu trữ và tác vụ nền.
- Phân biệt API được hệ thống cung cấp với mã của ứng dụng và SDK bên thứ ba; xác định trách nhiệm cập nhật, ký và phân phối.
- Chọn cách tích hợp **Swift Package**, framework/XCFramework hoặc nguồn mã phù hợp với dự án.
- Đánh giá phiên bản iOS tối thiểu, tính khả dụng API, quyền riêng tư, entitlement, khả năng bảo trì và nguy cơ phụ thuộc.
- Thiết kế adapter để thay SDK mà không sửa hàng loạt màn hình và quy tắc nghiệp vụ.
- Xây dựng ma trận kiểm thử từ unit test tới thiết bị thật và bản phát hành.

## 1. Hiểu đúng các thuật ngữ

### 1.1. API: hợp đồng để sử dụng một khả năng

**Application Programming Interface (API)** là giao diện được một thành phần công bố để thành phần khác sử dụng: kiểu dữ liệu, hàm, phương thức, protocol, tham số, kết quả, callback, yêu cầu quyền và quy tắc lỗi.

Ví dụ:

- `URLSession.data(for:)` là API thực hiện yêu cầu mạng trong Foundation.
- `AVCaptureDevice.requestAccess(for:)` là API yêu cầu quyền sử dụng thiết bị ghi hình/âm thanh tương ứng.
- `UNUserNotificationCenter.requestAuthorization(options:)` là API xin quyền thông báo.
- `BGTaskScheduler.shared.submit(_:)` là API nộp yêu cầu lên lịch tác vụ nền theo cơ chế iOS.

Một API là **hợp đồng được gọi**, không nhất thiết là một tệp, một thư viện hoặc một dịch vụ mạng. “API” còn được dùng để chỉ REST API từ backend; đó là **một loại API khác** giao tiếp qua mạng thay vì một hàm Swift chạy trong tiến trình.

### 1.2. Framework: đơn vị tổ chức và phân phối tính năng

Trong hệ sinh thái Apple, **framework** thường là một đơn vị phần mềm có module/API và có thể kèm binary, headers, resources và metadata. Những framework của hệ thống như Foundation, UIKit, SwiftUI, AVFoundation hay CoreLocation công bố nhiều API liên quan.

Khi viết `import AVFoundation`, trình biên dịch cho phép mã Swift dùng các khai báo công khai thuộc module đó theo điều kiện build phù hợp. `import` **không tự xin quyền camera**, không cấu hình Info.plist, không khởi tạo thiết bị và không bảo đảm ứng dụng được chạy nền.

Khái niệm framework còn dùng cho **framework do đội phát triển hoặc bên thứ ba tạo**, ví dụ `InventoryScannerKit.framework`; cùng phần mở rộng tệp nhưng **khác nguồn sở hữu, cách cập nhật và trách nhiệm bảo trì** với framework hệ thống Apple.

### 1.3. Library, module, SDK và package

| Thuật ngữ | Trả lời câu hỏi | Ví dụ trên iOS | Điểm dễ nhầm |
|---|---|---|---|
| **API** | Có thể gọi thao tác nào và theo hợp đồng nào? | `URLSession`, `AVCaptureSession`, `requestAuthorization` | API không phải tên một gói để tự động cài |
| **Framework** | Thành phần công bố API được tổ chức/đóng gói ra sao? | `Foundation`, `UIKit`, framework đối tác | Không phải mọi framework đều do Apple phát triển |
| **Library** | Bộ mã dùng lại cung cấp chức năng nào? | Thư viện mã hóa, xử lý ảnh, lưu trữ | Có thể được phân phối dưới dạng framework, static library hoặc source |
| **Module** | Đơn vị mã có thể `import` và quản lý tên khai báo là gì? | `SwiftUI`, `LegacyScannerKit` | Tên module không phải lúc nào trùng tên sản phẩm hoặc package |
| **SDK** | Bộ công cụ/tài nguyên để lập trình trên nền tảng hay sử dụng dịch vụ nào? | iOS SDK trong Xcode; SDK thanh toán của đối tác | SDK có thể chứa nhiều framework/library và tài liệu |
| **Swift Package** | Một gói mô tả mã nguồn, targets, products và dependencies như thế nào? | Package chứa thư viện JSON/SDK client | Package là mô hình phân phối; product/library mới được liên kết vào target |
| **Package manager** | Ai giải quyết và quản lý phiên bản phụ thuộc? | Swift Package Manager trong Xcode | SPM không biến thư viện thành API hệ thống iOS |

Một thư viện bên thứ ba có thể **cung cấp API**, được **đóng gói thành framework**, xuất **module Swift**, phân phối qua **Swift Package** và được nhà cung cấp gọi là **SDK**. Những khái niệm này bổ sung cho nhau.

### 1.4. Sơ đồ quan hệ

```mermaid
flowchart TB
    APP["Ứng dụng iOS: SwiftUI và nghiệp vụ"] --> SYS["API do Apple công bố"]
    APP --> EXT["API của thư viện / SDK tích hợp"]
    SYS --> F["Framework hệ thống: Foundation, AVFoundation, UIKit..."]
    EXT --> LIB["Source / static library / framework / XCFramework"]
    LIB --> PKG["Tích hợp qua SPM, Xcode hoặc cơ chế phù hợp"]
    F --> IOS["Hệ điều hành iOS: dịch vụ, quyền, sandbox, lifecycle"]
    LIB --> OWN["Đội phát triển hoặc nhà cung cấp bảo trì"]
```

Sơ đồ mô tả **quan hệ khái niệm**, không phải một chuỗi phụ thuộc một chiều bắt buộc: SDK bên thứ ba thường **gọi API hệ thống** ở bên trong; Swift Package Manager cũng có thể phân phối nguồn mã hoặc binary target dạng XCFramework.

## 2. iOS SDK và framework hệ thống: ai cung cấp điều gì?

Apple cung cấp iOS SDK trong bộ công cụ phát triển phù hợp, thường qua Xcode. SDK chứa các khai báo API, thư viện/module để biên dịch, công cụ và tài nguyên liên quan. Một phần **implementation của framework hệ thống** có mặt trên chính thiết bị iOS; app dùng API được công bố thông qua hệ thống.

Đối chiếu:

| Bạn thấy trong dự án | Vai trò | Vị trí trách nhiệm |
|---|---|---|
| `import Foundation` | Dùng khai báo API dữ liệu, thời gian, URL và networking cơ bản | API/framework Apple |
| `import UIKit` | Dùng view, `UIViewController`, window và tương tác UI truyền thống | API/framework Apple |
| `import SwiftUI` | Xây giao diện khai báo và quản lý view/state theo SwiftUI | API/framework Apple |
| `import AVFoundation` | Truy cập camera, microphone, âm thanh/video qua API liên quan | API/framework Apple và quyền hệ thống |
| `import CoreLocation` | Yêu cầu/cập nhật vị trí theo quyền và dịch vụ hệ thống | API/framework Apple và quyền hệ thống |
| `import UserNotifications` | Yêu cầu quyền, lên lịch và xử lý thông báo | API/framework Apple và hệ thống thông báo |
| `import BackgroundTasks` | Đăng ký và nộp yêu cầu tác vụ nền được iOS lên lịch | API/framework Apple, iOS quyết định khi nào chạy |
| `import Security` | Sử dụng các API bảo mật, chẳng hạn Keychain | API/framework Apple |
| `import VendorPaySDK` | Dùng API do nhà cung cấp thanh toán công bố | SDK ngoài, có thể dùng API Apple bên dưới |

**Cần phân biệt ba điều:** framework có mặt để lập trình, API có sẵn trên **phiên bản hệ điều hành** dự kiến và **ứng dụng có quyền được sử dụng** API đó. Có thể import thành công nhưng gọi API mới trên iOS cũ không được hỗ trợ; cũng có thể biên dịch thành công nhưng chạy camera thất bại vì thiếu quyền.

### 2.1. Framework hệ thống không đồng nghĩa với “có quyền tự động”

Ví dụ camera:

1. App import AVFoundation để biên dịch API.
2. Khi muốn truy cập camera, app phải có lý do sử dụng phù hợp trong `Info.plist`, chẳng hạn `NSCameraUsageDescription`.
3. App kiểm tra trạng thái quyền và xin quyền theo đúng luồng.
4. Người dùng có thể từ chối hoặc thu hồi quyền; thiết bị/simulator có thể không có khả năng tương đương.
5. App xử lý trường hợp thiếu quyền bằng UI hợp lý, ví dụ **nhập mã hàng thủ công**.

Không có bước nào ở trên được giải quyết chỉ bằng `import AVFoundation`.

### 2.2. Framework Apple có thể yêu cầu capability hoặc entitlement riêng

Không phải tính năng nào cũng chỉ cần usage description. Push notification, Associated Domains, App Groups, một số dạng background mode và những dịch vụ đặc biệt có thể cần khai báo capability/entitlement hoặc cấu hình tại tài khoản phát triển, tùy API và chính sách nền tảng.

Ví dụ:

- `UserNotifications` có API xin quyền thông báo người dùng; **push từ server** còn liên quan APNs, device token và cấu hình signing/capability.
- `CoreLocation` phân biệt phạm vi sử dụng vị trí và điều kiện nền; không thể tự bật theo dõi nền liên tục chỉ nhờ import.
- `BackgroundTasks` cho phép đăng ký/nộp yêu cầu tác vụ thích hợp; **không bảo đảm chạy vào một mốc thời gian chính xác**.
- `Security` hỗ trợ Keychain; chính sách truy cập dữ liệu vẫn do ứng dụng lựa chọn và hệ thống kiểm soát.

## 3. Bản đồ framework Apple theo bài toán ứng dụng

Để chọn đúng thành phần, bắt đầu từ **nhu cầu nghiệp vụ và giới hạn thiết bị** thay vì nhớ tên module trước.

| Nhu cầu | API/framework Apple thường phù hợp | Những điều cần khảo sát |
|---|---|---|
| Màn hình, điều hướng, danh sách, biểu mẫu | SwiftUI, UIKit | Mức iOS tối thiểu, lifecycle, accessibility, phiên bản UI |
| Gọi REST API, tải dữ liệu | Foundation / `URLSession` | ATS/TLS, timeout, chuyển trạng thái mạng, retry và idempotency |
| Lưu cấu hình nhỏ | Foundation / `UserDefaults` | Loại dữ liệu, đồng bộ ghi, không lưu secret tùy tiện |
| Lưu dữ liệu nghiệp vụ | SwiftData, Core Data hoặc giải pháp SQLite thích hợp | Availability, migration, transaction, bảo toàn dữ liệu |
| Bảo quản thông tin xác thực | Security / Keychain | Access control, bảo vệ khi khóa máy, chia sẻ theo entitlement |
| Camera, quét mã, thu âm | AVFoundation; Vision cho một số tác vụ nhận dạng | Quyền, session, device capabilities, tài nguyên, vòng đời |
| Đọc ảnh người dùng chọn | PhotosUI hoặc API picker phù hợp | Phạm vi ảnh được chọn; không xin toàn bộ thư viện nếu không cần |
| Vị trí và geofencing | CoreLocation | Trạng thái quyền, mức chính xác, phạm vi nền, pin |
| Bluetooth/BLE | CoreBluetooth | Trạng thái radio, quyền, vòng đời và hạn chế nền |
| Local notification | UserNotifications | Authorization, triggers, lựa chọn người dùng |
| Remote push notification | UserNotifications + APNs và cấu hình app | Capability, token, backend, mạng, chính sách giao nhận |
| Tác vụ nền có điều kiện | BackgroundTasks và các API nền hợp lệ khác | Được OS cho chạy khi nào, hết hạn, trạng thái app |
| Xử lý ảnh/ML | Core Image, Vision, Core ML hoặc giải pháp khác | Model, độ trễ, kích thước, thiết bị, dữ liệu nhạy cảm |
| Bản đồ | MapKit | Dữ liệu bản đồ, quyền vị trí nếu dùng vị trí hiện tại |

**Lựa chọn có thể kết hợp:** một app có thể dùng SwiftUI cho UI, `URLSession` cho mạng, Core Data cho lưu trữ, Keychain cho token và một thư viện ngoài cho xử lý mã QR đặc thù. Việc dùng một SDK thứ ba không nhất thiết thay thế toàn bộ các framework Apple.

### 3.1. API được hệ thống cung cấp có luôn tốt hơn thư viện ngoài không?

Không phải mọi nhu cầu đều giống nhau:

- Với chức năng hệ thống tiêu chuẩn, **ưu tiên xem khả năng Apple đã công bố** trước để tránh phụ thuộc không cần thiết.
- Với nghiệp vụ đặc thù như giải mã chuẩn mã ngành, tích hợp máy quét chuyên dụng hoặc SDK thanh toán do đối tác yêu cầu, thư viện bên ngoài có thể cung cấp giá trị thực.
- Với tính năng hiệu năng cao hoặc tương thích nhiều OS, cần thử trên thiết bị mục tiêu. Một thư viện có API thuận tiện nhưng lỗi lifecycle, không có bản cập nhật hoặc chỉ hỗ trợ một kiến trúc thiết bị có thể là rủi ro.

Không nên quyết định bằng câu “native luôn tốt hơn” hoặc “SDK giúp tiết kiệm thời gian” nếu chưa kiểm tra điều kiện áp dụng.

## 4. Ví dụ thứ nhất: dùng API hệ thống qua framework Apple

Giả sử ứng dụng **Kiểm Kê Nhanh** có chức năng quét mã hàng bằng camera. Đội cần kiểm tra quyền trước khi mở phiên chụp và cho phép nhập mã thủ công nếu người dùng từ chối.

### 4.1. Yêu cầu quyền camera qua AVFoundation

```swift
import AVFoundation

enum CameraAccess {
    case granted
    case denied
    case restricted
}

struct SystemCameraPermission {
    func requestAccessIfNeeded() async -> CameraAccess {
        switch AVCaptureDevice.authorizationStatus(for: .video) {
        case .authorized:
            return .granted
        case .denied:
            return .denied
        case .restricted:
            return .restricted
        case .notDetermined:
            let allowed = await AVCaptureDevice.requestAccess(for: .video)
            return allowed ? .granted : .denied
        @unknown default:
            return .restricted
        }
    }
}
```

Đây là ví dụ Swift ở mức **quyền truy cập**, không phải ứng dụng camera hoàn chỉnh. `AVCaptureDevice` do **AVFoundation của Apple** cung cấp. Phương thức bất đồng bộ được dùng trên toolchain có API tương ứng; với SDK cũ có thể dùng dạng callback và adapter phù hợp.

Trước khi chạy, cần khai báo lý do truy cập camera trong Info.plist/target configuration, ví dụ:

```xml
<key>NSCameraUsageDescription</key>
<string>Dùng camera để quét mã hàng trong phiếu kiểm kê.</string>
```

Thiếu khai báo quyền riêng tư bắt buộc cho việc truy cập camera có thể khiến ứng dụng bị hệ thống chấm dứt khi yêu cầu truy cập. Dù có khai báo, người dùng vẫn có quyền từ chối. Khi họ từ chối, màn hình **không** nên yêu cầu lặp vô hạn; hãy cho tiếp tục với nhập tay hoặc hướng dẫn thay đổi quyền trong Settings khi thật sự cần.

### 4.2. Vì sao một API không đủ tạo thành tính năng hoàn chỉnh?

Được cấp quyền camera chưa có nghĩa mã đã được quét. Để xây máy quét bằng AVFoundation, cần thêm việc cấu hình `AVCaptureSession`, thiết bị đầu vào, đầu ra metadata/phân tích ảnh, queue xử lý, UI preview và lifecycle.

```mermaid
flowchart TD
    TAP["Người dùng chọn Quét mã"] --> UI["SwiftUI / UIKit"]
    UI --> PERM["SystemCameraPermission"]
    PERM -->|"Granted"| SCAN["Scanner adapter: AVCaptureSession"]
    PERM -->|"Denied / Restricted"| MANUAL["Nhập mã thủ công"]
    SCAN --> RESULT["Mã đọc được"]
    MANUAL --> RESULT
    RESULT --> VALIDATE["Use case kiểm tra mã"]
    VALIDATE --> DB["Repository lưu phiếu cục bộ"]
    DB --> OUTBOX["Outbox chờ đồng bộ"]
```

**Phân lớp:** quyền/camera thuộc biên nền tảng; kiểm tra mã hợp lệ thuộc nghiệp vụ; ghi phiếu và outbox thuộc tầng dữ liệu. Một thay đổi của API camera không nên khiến logic kiểm kê hoặc đồng bộ phải viết lại.

### 4.3. Đánh giá ưu tiên API hệ thống hay SDK quét bên thứ ba

| Câu hỏi | Cách khảo sát |
|---|---|
| Cần đọc loại mã nào? | Liệt kê chuẩn mã, chất lượng ảnh, thiết bị mục tiêu và mức chính xác cần thiết |
| Có thể dùng AVFoundation/Vision phù hợp không? | Tạo PoC đọc dữ liệu thử trong điều kiện thực tế |
| SDK ngoài bổ sung gì? | Chẳng hạn mã đặc thù, thuật toán cải thiện, API thống nhất với máy quét công nghiệp |
| Có cần framework ngoài chỉ để xin quyền camera? | Thường không; API hệ thống đã cung cấp chức năng xin quyền |
| SDK có tương thích lifecycle? | Đóng/mở camera, chuyển nền, xoay màn hình, ngắt session và giải phóng bộ nhớ |
| Chi phí và trách nhiệm là gì? | License, cập nhật, hỗ trợ, bảo mật, quyền riêng tư và đường thay thế |

Khi thử nghiệm, sử dụng **cùng bộ mã thử, cùng máy, cùng điều kiện ánh sáng** cho các giải pháp. Không suy kết luận từ một demo chạy thuận lợi trên simulator.

## 5. Ví dụ thứ hai: API mạng của Apple và thư viện HTTP bên ngoài

Ứng dụng cần gửi phiếu kiểm kê đã lưu trên thiết bị lên server. `URLSession` trong Foundation có thể thực hiện yêu cầu mạng mà không cần thêm SDK HTTP riêng.

### 5.1. Gọi API qua Foundation

```swift
import Foundation

struct InventoryUpload: Encodable {
    let operationId: String
    let code: String
    let quantity: Int
}

enum UploadError: Error {
    case unexpectedResponse
    case rejected(statusCode: Int)
}

struct InventoryAPI {
    let session: URLSession
    let endpoint: URL

    func upload(_ item: InventoryUpload) async throws {
        var request = URLRequest(url: endpoint)
        request.httpMethod = "POST"
        request.setValue("application/json", forHTTPHeaderField: "Content-Type")
        request.httpBody = try JSONEncoder().encode(item)

        let (_, response) = try await session.data(for: request)
        guard let http = response as? HTTPURLResponse else {
            throw UploadError.unexpectedResponse
        }
        guard (200...299).contains(http.statusCode) else {
            throw UploadError.rejected(statusCode: http.statusCode)
        }
    }
}
```

Mã dùng `URLSession`, `URLRequest`, `JSONEncoder` và các kiểu Foundation. Nó minh họa **networking API**, chưa phải một client production đầy đủ: còn thiếu xác thực, phân loại timeout, chính sách retry, phản hồi nghiệp vụ, kiểm thử giao thức backend và tuân thủ bảo mật.

**Quan trọng với dữ liệu ngoại tuyến:** sau khi `URLSession` trả lỗi, không mặc định server chưa xử lý. Có thể server đã ghi rồi phản hồi bị mất. Đội cần lưu `operationId` ổn định ở outbox và xây phía server xử lý idempotency; thư viện HTTP bên ngoài **không tự giải quyết** bài toán này.

### 5.2. Khi nào chọn thư viện HTTP bên thứ ba?

Một thư viện có thể cung cấp lớp API thuận tiện cho auth interceptor, retry, upload, logging, mô hình request hoặc hợp đồng nội bộ của tổ chức. Nhưng nếu yêu cầu thực tế chỉ gồm vài endpoint đơn giản, Foundation có thể đủ.

Quyết định dựa trên **tổng chi phí sở hữu**:

- Công triển khai/kiểm thử cần thiết nếu tự dùng API hệ thống.
- Chức năng thư viện bổ sung có thực sự cần và đã kiểm chứng không.
- Khả năng bảo trì, tương thích Swift/iOS và xử lý lỗi.
- Quyền truy cập dữ liệu/token và chính sách logging.
- Phụ thuộc bắc cầu, kích thước bản build, license và an ninh chuỗi cung ứng.

**Phân biệt REST API với iOS API:** REST endpoint `POST /inventory` do backend quy định; `URLSession` là API hệ thống giúp gọi endpoint đó. Một SDK dịch vụ bên thứ ba có thể vừa bọc `URLSession` vừa quy định hợp đồng REST riêng.

## 6. Thư viện ngoài có thể xuất hiện dưới những hình thức nào?

### 6.1. Source code, static library, dynamic framework và XCFramework

| Hình thức | Đặc điểm | Lưu ý khi tích hợp |
|---|---|---|
| **Swift/Objective-C source** | Mã được biên dịch cùng dự án hoặc dependency | Kiểm soát được nguồn nhưng cần quản lý phiên bản/license |
| **Static library** | Mã máy được liên kết vào sản phẩm khi build | Không nhúng như dynamic framework; chú ý symbol và linker flags |
| **Dynamic framework** | Thư viện động có module/binary, có thể kèm resource | Thư viện do app phân phối thường phải embed/sign phù hợp |
| **`.framework`** | Bundle framework; có thể chứa binary và resource | Phần mở rộng không đủ để kết luận static hay dynamic; cần kiểm tra |
| **`.xcframework`** | Bao nhiều biến thể framework/library theo platform/architecture | Kiểm tra iOS device, iOS simulator, deployment target và loại linkage |
| **Swift Package** | Manifest `Package.swift` quản lý targets/products/dependencies | Có thể phân phối source hoặc binary target, không quyết định static/dynamic một cách duy nhất |

**Framework hệ thống Apple** thường không được copy/“Embed & Sign” vào app như framework động do bên thứ ba phân phối. Với dependency ngoài, cần xem linkage thực tế và cấu hình “Frameworks, Libraries, and Embedded Content” trong Xcode hoặc cơ chế quản lý package. Không chọn “Embed & Sign” theo thói quen cho một static library, cũng không bỏ nhúng dynamic framework cần được app mang theo.

### 6.2. Vì sao XCFramework giải quyết một vấn đề cụ thể?

Máy Mac có thể biên dịch ứng dụng chạy trên **iOS Simulator** nhưng thiết bị iPhone thực dùng môi trường ABI và platform khác. XCFramework cho phép nhà cung cấp đóng các biến thể phù hợp trong một cấu trúc chuẩn. Nó **không** có nghĩa SDK hỗ trợ tất cả phiên bản iOS, kiến trúc, entitlement và quyền riêng tư.

Trước khi nhận `VendorScanner.xcframework` cần kiểm tra:

1. Có slice cho **iOS device** và **iOS Simulator** tương ứng cấu hình build không?
2. Có yêu cầu iOS tối thiểu cao hơn app không?
3. Module name, public headers và Swift/Objective-C compatibility đã phù hợp?
4. Có resource bundle, privacy manifest, entitlement hoặc framework phụ trợ không?
5. Thư viện static/dynamic? Có hướng dẫn embed/sign cụ thể?
6. Có test được trên thiết bị thật, build Release và TestFlight/kênh tương ứng?

Chỉ chạy được trên simulator không đủ để chốt tích hợp.

### 6.3. Objective-C interoperability

SDK cũ có thể viết bằng Objective-C. Swift thường sử dụng Objective-C framework thông qua module `import VendorModule`. Nếu mã Objective-C nằm trong **cùng app target**, Xcode có thể dùng Objective-C bridging header để Swift nhìn thấy những `.h` cần thiết. Chiều ngược Objective-C gọi Swift thường dùng generated header `<ProductModuleName>-Swift.h` cho API Swift tương thích.

Lưu ý: `nullable`/`nonnull`, `NSError`, delegate, block callback, `NSObject` ownership/ARC và selector đều có thể ảnh hưởng chữ ký Swift được import. **Không tự xem mọi `NSError` như lỗi mạng hoặc đưa nguyên exception SDK lên UI.** Có thể bọc SDK qua adapter chuyển sang kiểu lỗi miền nghiệp vụ.

## 7. Swift Package Manager: thêm dependency có kiểm soát

Swift Package Manager (SPM) được tích hợp với Xcode để resolve, tải và build packages. Dự án có thể thêm dependency qua giao diện Xcode hoặc định nghĩa trong package manifest khi đang phát triển package.

Một ví dụ **minh họa cấu trúc**, không phải package bắt buộc cho ứng dụng kiểm kê:

```swift
// swift-tools-version: 5.9
// Package.swift của một package Swift do nhóm quản lý.
// Đường dẫn repository bên dưới chỉ là ví dụ.
import PackageDescription

let package = Package(
    name: "InventoryCore",
    platforms: [.iOS(.v16)],
    products: [
        .library(name: "InventoryCore", targets: ["InventoryCore"])
    ],
    dependencies: [
        .package(
            url: "https://github.com/example-org/stock-codec.git",
            from: "1.2.0"
        )
    ],
    targets: [
        .target(
            name: "InventoryCore",
            dependencies: [
                .product(name: "StockCodec", package: "stock-codec")
            ]
        ),
        .testTarget(
            name: "InventoryCoreTests",
            dependencies: ["InventoryCore"]
        )
    ]
)
```

`example-org/stock-codec`, product `StockCodec` và version ở trên **là giả định để minh họa cấu trúc dependency**, không phải thư viện thật được bài học xác nhận. Một manifest thật phải khai báo package/product tồn tại và tương thích công cụ dự án; chỉ xem snippet này để hiểu mối quan hệ **package → product → target**.

### 7.1. Những bước phải phân biệt

1. **Chọn repository/package** phù hợp chức năng và license.
2. **Chọn quy tắc phiên bản** hoặc revision theo chính sách của nhóm; cân nhắc rủi ro của phạm vi cho phép nâng cấp.
3. **Resolve dependency graph**, lưu thông tin phiên bản thực tế qua cơ chế khóa của dự án khi phù hợp.
4. **Gắn product vào target** app/framework cụ thể, không chỉ thêm package vào workspace.
5. **Import module** từ mã Swift bằng tên module mà product xuất, có thể khác tên repository/package.
6. **Kiểm tra build và hành vi** trên simulator/device, Debug/Release và môi trường phân phối.

`Package.resolved` thường lưu kết quả giải phiên bản của dependencies theo cấu trúc workspace/package tương ứng. Với ứng dụng, nhóm nên thống nhất việc commit lockfile để CI có đầu vào có thể tái hiện; tránh nâng cấp ngầm một dependency mà không test hồi quy. **Không nên sử dụng bản không khóa chỉ vì demo chạy được.**

### 7.2. Phụ thuộc bắc cầu và tính tương thích

Một SDK quét mã có thể phụ thuộc thêm thư viện xử lý ảnh, logging và networking. Khi thêm một package, dự án có thể nhận **nhiều sản phẩm hoặc phiên bản phụ thuộc**. Kiểm tra:

- Hỗ trợ iOS minimum deployment target.
- Yêu cầu phiên bản Swift compiler/Xcode phù hợp.
- Xung đột phiên bản với các package đã có.
- Quyền và dữ liệu được xử lý; logging mặc định có thể ghi gì.
- Khả năng chạy offline, tài nguyên được đóng gói và kích thước app.
- License, nguồn tải tin cậy, lịch sử bảo trì, khả năng thay thế.

Một wrapper đẹp nhưng phụ thuộc vào SDK binary không còn được cập nhật vẫn mang cùng rủi ro tương thích iOS về lâu dài.

## 8. API availability: biên dịch được chưa chắc chạy được trên iOS cũ

Một framework Apple có thể đã tồn tại từ nhiều phiên bản iOS, nhưng **một API cụ thể trong framework** chỉ được thêm ở phiên bản sau. Vì vậy không thể chỉ hỏi “Foundation có sẵn chưa?”; phải kiểm tra version bắt đầu hỗ trợ đối với **từng phương thức/kiểu cần dùng**.

Ví dụ dùng một chức năng mới theo điều kiện phiên bản:

```swift
import Foundation

func describeCalendarFeature() -> String {
    if #available(iOS 17.0, *) {
        return "Có thể xem xét API được giới thiệu ở iOS 17."
    } else {
        return "Dùng phương án tương thích với iOS cũ hơn."
    }
}
```

Đoạn này chỉ minh họa cú pháp `#available`, không gọi một API mới cụ thể. Với một API thật chỉ có từ iOS 17, đặt lời gọi đó **trong nhánh có kiểm tra availability**, hoặc sử dụng annotation `@available` cho phần triển khai. Đối với những API chỉ hỗ trợ một loại thiết bị/capability, còn cần kiểm tra điều kiện **thực tế trên thiết bị** và quyền của người dùng.

### 8.1. Deployment target và phiên bản compiler

| Khái niệm | Ý nghĩa | Sai lầm phổ biến |
|---|---|---|
| **iOS deployment target** | Phiên bản iOS tối thiểu mà target khai báo hỗ trợ | Tăng target để hết lỗi build mà không xét người dùng còn ở iOS cũ |
| **Base SDK/SDK trong Xcode** | Bộ khai báo API và công cụ build dùng để biên dịch | Tưởng compile SDK mới nghĩa là API mới chạy trên mọi iOS |
| **Swift language/toolchain version** | Khả năng cú pháp, concurrency, compiler và compatibility | Nhầm phiên bản Swift với phiên bản hệ điều hành |
| **API availability** | Một API cụ thể có ở OS/platform nào | Chỉ import framework rồi gọi không kiểm tra |
| **Runtime device capability** | Thiết bị có camera, BLE, phần cứng, quyền và tài nguyên không | Test chỉ trên simulator rồi khẳng định tương thích |

Việc chọn SDK/framework nào phải phù hợp **ma trận thiết bị thực tế** của sản phẩm. Nếu phải hỗ trợ iOS cũ hơn tính năng Apple mới, cân nhắc fallback hoặc thay đổi yêu cầu, không chỉ tăng deployment target để biên dịch cho xong.

### 8.2. Những API không thích hợp cho mọi loại target

App chính, widget extension, Share extension, notification extension và framework dùng chung có thể chịu giới hạn API hoặc vòng đời khác nhau. Một API có thể **không khả dụng trong app extension**, dù nó có trên iOS. Khi biên dịch target extension, cần xem annotation `applicationExtensionUnavailable`/quy tắc platform tương ứng; không coi một framework được import là được phép dùng mọi API bên trong.

## 9. Quyền truy cập, quyền riêng tư và bảo mật

Thư viện bên ngoài không được miễn các hạn chế của iOS. Nếu SDK gọi camera, microphone, vị trí hoặc truy cập ảnh, trách nhiệm cấu hình, giải thích cho người dùng và bảo vệ dữ liệu vẫn nằm ở **ứng dụng được phân phối** cùng nhà phát triển.

### 9.1. Phân biệt bốn lớp điều kiện

| Lớp điều kiện | Ví dụ | Ai kiểm soát? |
|---|---|---|
| **Có API** | `AVCaptureDevice` tồn tại trong framework | Apple và version SDK/OS |
| **App được cấu hình để yêu cầu tính năng** | Usage description, capability, entitlement khi cần | Nhà phát triển/Apple signing |
| **Người dùng/hệ thống cho phép ở runtime** | Camera: đã cấp, từ chối, hạn chế | Người dùng và iOS |
| **Thành phần vận hành đúng** | Camera không bị sử dụng bởi app khác, session còn hợp lệ | App, SDK tích hợp và hệ thống |

Không thể dùng một permission API chung rồi cho rằng đã đáp ứng mọi trường hợp. Một thư viện vị trí có thể yêu cầu quyền khác camera; notification cho người dùng có cách xin cấp quyền khác Keychain; background mode có giới hạn riêng.

### 9.2. Bảo mật SDK bên thứ ba

Trước khi tích hợp thư viện có quyền đọc ảnh, vị trí, token hoặc dữ liệu kiểm kê, cần xác định:

1. SDK thu thập và truyền những loại dữ liệu nào?
2. Dữ liệu có rời thiết bị không, đi tới domain nào, được lưu bao lâu?
3. Có thể tắt analytics/logging hoặc giới hạn trường dữ liệu không?
4. Token và thông tin xác thực được xử lý qua cơ chế nào?
5. License, chính sách quyền riêng tư, các yêu cầu khai báo SDK/privacy manifest và phân phối có được đáp ứng không?
6. SDK có được cập nhật bảo mật, công bố thay đổi và có đường liên hệ khi xảy ra sự cố không?

Các chính sách phân phối, SDK declaration và quyền riêng tư của Apple **có thể thay đổi**. Khi chuẩn bị phiên bản mới, kiểm tra yêu cầu hiện hành của Apple và nhà cung cấp; không coi việc build thành công hoặc có file `.xcframework` là bằng chứng đã đáp ứng mọi quy định.

### 9.3. Sandbox không biến SDK thành mã vô hại

Các thư viện được nhúng vào ứng dụng thường chạy trong **tiến trình và phạm vi quyền của ứng dụng**. Do đó, một thư viện độc hại hoặc lỗi có thể truy cập dữ liệu mà app đã cho phép và gây crash/chậm máy, chứ không tự có sandbox riêng cô lập như một ứng dụng độc lập.

Tránh đưa secret vào mã nguồn hoặc tài nguyên app với kỳ vọng bundle ID là bí mật. Với token có giá trị bảo mật, dùng cơ chế lưu trữ thích hợp như Keychain và chính sách truy cập phù hợp; ở server vẫn phải kiểm tra xác thực và phân quyền.

## 10. Vòng đời, dữ liệu ngoại tuyến và tác vụ nền

### 10.1. Không để vòng đời thư viện quyết định tính đúng đắn dữ liệu

Một SDK quét mã thường vận hành khi màn hình camera đang mở. Nếu người dùng đóng màn hình hoặc app chuyển nền, session có thể phải dừng. Nhưng **phiếu kiểm kê đã lưu** không được mất vì `UIViewController` đã được giải phóng.

Kiến trúc phù hợp:

```mermaid
sequenceDiagram
    actor U as Người dùng
    participant P as SwiftUI/UIKit
    participant S as Scanner Adapter
    participant A as AVFoundation hoặc Vendor SDK
    participant D as Use Case
    participant R as Repository
    participant DB as Local Database + Outbox
    participant B as Backend
    U->>P: Chọn Quét mã
    P->>S: Yêu cầu scan
    S->>A: Kiểm tra quyền, mở phiên quét
    A-->>S: Mã quét hoặc lỗi
    S-->>P: Kết quả chuẩn hóa
    P->>D: Lưu phiếu hợp lệ
    D->>R: saveLocally
    R->>DB: Transaction: phiếu + outbox
    DB-->>R: Commit thành công
    R-->>P: Đã lưu trên thiết bị
    Note over P,B: Sau đó, khi ứng dụng có cơ hội thực thi
    R->>B: Đồng bộ theo chính sách qua API
    B-->>R: Xác nhận / xung đột / lỗi
```

Sơ đồ **rút gọn** đường đồng bộ: trong sản phẩm, có thể có một sync service/worker riêng đọc outbox thông qua repository, thay vì `Repository` tự chạy công việc nền. Điều quan trọng là chức năng quét và `UIViewController` **không sở hữu duy nhất** việc gửi dữ liệu quan trọng.

### 10.2. API nền hệ thống không bảo đảm thời gian

Framework **BackgroundTasks** cho phép sử dụng các API như `BGTaskScheduler` khi loại công việc và cấu hình app phù hợp. iOS quyết định thời điểm chạy theo điều kiện hệ thống; application refresh, processing task và các loại background session có đặc điểm và giới hạn khác nhau. Cần tôn trọng thời gian hết hạn, điều kiện tài nguyên và trạng thái người dùng đã buộc dừng ứng dụng.

Ví dụ khái niệm:

```text
Người dùng lưu phiếu:
    transaction { save form; enqueue outbox(operationId) }
    UI: "Đã lưu trên thiết bị. Chờ đồng bộ."

Khi có cơ hội chạy trong foreground/background hợp lệ:
    read pending operations
    send with stable operationId
    if acknowledged: mark synced
    if temporary error: keep pending and reschedule as appropriate
    if conflict/auth failure: require defined recovery
```

Mã giả **không** có lời hứa “chắc chắn đồng bộ đúng sau 5 phút” khi app không mở; không có SDK bên ngoài hợp lệ nào có thể mặc nhiên bỏ qua hạn chế chạy nền của iOS. Nếu yêu cầu nghiệp vụ đòi hỏi thời gian chắc chắn, phải điều chỉnh thiết kế vận hành hoặc chọn một cơ chế đáp ứng được bằng chứng thực tế, thay vì gắn timer vào ViewController.

### 10.3. Offline-first cần thiết kế ở biên dữ liệu

Apple có API về dữ liệu và persistence, thư viện ngoài cũng có thể cung cấp ORM hoặc engine SQLite, nhưng tính đúng đắn của offline-first nằm ở:

- **Giao dịch cục bộ:** phiếu và outbox cùng được commit, hoặc cùng thất bại.
- **Mã thao tác ổn định:** gửi lại sau timeout không tạo bản ghi trùng nếu server hỗ trợ idempotency.
- **Phân loại lỗi:** không coi lỗi mất mạng là chưa lưu cục bộ, cũng không coi xung đột là timeout.
- **Migration:** schema thay đổi sau khi app phát hành phải giữ dữ liệu cũ.
- **Theo dõi trạng thái:** pending/synced/needs-attention được lưu bền vững và có thể đọc lại khi mở app.

Chọn Core Data, SwiftData, SQLite hoặc SDK dữ liệu khác **không tự đáp ứng tất cả các bảo đảm** trên. Cần kiểm thử giao dịch, xung đột, retry và process termination riêng.

## 11. Thiết kế adapter giúp thay SDK mà không thay toàn bộ ứng dụng

Giả sử nhóm đang dùng AVFoundation để quét mã, nhưng cân nhắc một SDK bên thứ ba hỗ trợ mã công nghiệp đặc thù. Nếu ViewModel import trực tiếp SDK và xử lý mã lỗi riêng của vendor, mỗi lần đổi SDK sẽ ảnh hưởng nhiều màn hình.

### 11.1. Hợp đồng của ứng dụng

```swift
enum ScannerOutcome {
    case scanned(code: String)
    case cancelled
    case permissionDenied
    case unavailable
    case failed
}

protocol BarcodeScanner {
    // Một lần gọi hoàn tất cho một phiên quét; adapter chịu trách nhiệm
    // điều phối callback, không phát nhiều kết quả sau khi hoàn tất.
    func scan(completion: @escaping (ScannerOutcome) -> Void)
}
```

Đây là **interface minh họa**. Một SDK phát mã liên tục có thể cần `AsyncSequence` hoặc mô hình stream thay vì callback chỉ hoàn tất một lần. Không được chuyển callback phát nhiều lần thành `withCheckedContinuation` rồi resume nhiều lần.

Các implementation:

- `AVFoundationBarcodeScanner`: dùng API hệ thống và delegate/capture session.
- `VendorBarcodeScannerAdapter`: dùng framework bên ngoài, map lỗi SDK, quản lý lifecycle.
- `FakeBarcodeScanner`: dùng trong unit test để phát `.scanned`, `.cancelled` hoặc `.permissionDenied`.

```mermaid
flowchart TD
    UI["Scanner Screen / ViewModel"] --> USE["Use Case: ScanStockCode"]
    USE --> PORT["BarcodeScanner (protocol)"]
    AV["AVFoundationScanner"] -. "implements" .-> PORT
    VENDOR["VendorScannerAdapter"] -. "implements" .-> PORT
    AV --> SYSTEM["Apple AVFoundation APIs"]
    VENDOR --> EXTERNAL["Vendor Scanner SDK"]
    USE --> RULES["Domain: kiểm tra mã"]
    RULES --> REPO["InventoryRepository"]
    REPO --> DB["Local DB / Outbox"]
```

Sơ đồ nhấn mạnh **chiều phụ thuộc mã nguồn**: use case chỉ yêu cầu một protocol có nghĩa nghiệp vụ, còn implementation phụ thuộc SDK. Nơi lắp ráp dependency injection chọn implementation cụ thể theo điều kiện và quyết định công nghệ.

### 11.2. Những việc adapter phải làm

| Biên trách nhiệm | Ví dụ |
|---|---|
| Map kiểu dữ liệu | `NSString`, vendor DTO hoặc `AVMetadataMachineReadableCodeObject` → `String` đã kiểm tra |
| Map lỗi | NSError/domain vendor → `permissionDenied`, `unavailable`, `failed` |
| Quản lý thread | Callback từ background queue → cập nhật state ở main actor phù hợp |
| Quản lý quyền | Xin camera theo API hệ thống và giải thích đúng thời điểm |
| Quản lý lifecycle | Dừng session khi đóng màn hình, tránh callback tới UI đã hủy |
| Quản lý bộ nhớ | Không tạo retain cycle giữa controller, delegate, closure và SDK |
| Vùng cấu hình | Đưa API key/cấu hình không bí mật qua DI; token nhạy cảm phải được bảo vệ |
| Thử nghiệm | Cung cấp fake và integration test dựa trên hợp đồng |

Không cần adapter cho **mọi lời gọi** `Date()` hoặc `UUID()`. Tạo ranh giới khi phụ thuộc có ảnh hưởng tới nghiệp vụ, cần thay thế trong test hoặc có hành vi riêng theo nền tảng.

## 12. So sánh iOS native và giải pháp đa nền tảng ở ranh giới SDK

Flutter, React Native hay cách chia sẻ logic Kotlin Multiplatform vẫn phải tôn trọng **API và giới hạn nền tảng**. Khi tính năng cần camera, BLE, vị trí nền hoặc SDK iOS không có bridge tương ứng, ứng dụng đa nền tảng có thể phải viết adapter/native module riêng.

| Hạng mục | iOS native Swift | Flutter / React Native | Chia sẻ domain, UI gốc |
|---|---|---|---|
| Gọi framework Apple | Swift gọi API iOS trực tiếp | Qua plugin/platform channel/native module nếu không có binding | Phần UI/native iOS gọi trực tiếp; logic chia sẻ dùng hợp đồng |
| Dùng SDK Objective-C có sẵn | Import module/bridge phù hợp, viết adapter Swift | Viết hoặc dùng plugin iOS bọc SDK rồi chuyển dữ liệu qua bridge | Adapter iOS bọc SDK, domain chia sẻ không biết Objective-C |
| Quyền và lifecycle | Theo SwiftUI/UIKit và API iOS | Framework + lớp native iOS vẫn chịu hạn chế OS | Vẫn phải quản lý host iOS |
| Đồng bộ ngoại tuyến | Database + outbox trong mô hình native | Database/outbox của stack đã chọn, kiểm chứng iOS thật | Có thể chia sẻ quy tắc, nhưng scheduler/native adapter riêng |
| Bảo trì | Quản lý Swift/iOS SDK và SDK ngoài | Thêm phụ thuộc vào plugin và tương thích bridge | Tái sử dụng domain nhưng tăng điểm tích hợp native/shared |

**Không kết luận framework đa nền tảng thiếu quyền hoặc kém hiệu năng chỉ từ cách gọi qua bridge.** Cần PoC trên thiết bị thật với cùng yêu cầu, phiên bản iOS và bộ SDK. Nếu một plugin không hỗ trợ callback hoặc lifecycle của SDK cũ, tính năng ấy có thể là lý do chọn native hoặc chủ động viết adapter iOS.

## 13. Quy trình lựa chọn và tích hợp framework/thư viện

### 13.1. Chọn từ yêu cầu, không bắt đầu bằng danh sách package phổ biến

Một quy trình có thể tái hiện:

1. **Viết yêu cầu:** loại dữ liệu, mức iOS thấp nhất, thiết bị mục tiêu, quyền người dùng, hiệu năng và phạm vi chạy nền.
2. **Tìm API Apple:** kiểm tra những framework và API hệ thống đáp ứng phần nào, bao gồm availability và các hạn chế.
3. **Xác định khoảng thiếu:** chuẩn mã không hỗ trợ, cần tích hợp vendor, thuật toán riêng hay khả năng bảo trì không đáp ứng?
4. **Lập danh sách ứng viên ngoài:** đánh giá API, deployment target, code/binary distribution, release cadence, nguồn gốc và license.
5. **Chạy PoC nhỏ:** thử đúng rủi ro cao như camera trên máy thật, timeout, chuyển nền, quyền từ chối và build release.
6. **Quyết định cách đóng gói:** SPM, framework/XCFramework, source; chọn linkage, signing và cách quản lý version.
7. **Thiết kế ranh giới:** adapter/protocol tách SDK khỏi domain/presentation, map lỗi và dữ liệu, xác định owner của callback.
8. **Gắn test và phát hành:** kiểm chứng API, UI, dữ liệu, permission, simulator/device và artifact cuối.
9. **Ghi nhận quyết định:** vì sao chọn, giới hạn, khi nào cần xem xét lại SDK hoặc chuyển sang giải pháp khác.

### 13.2. Ma trận quyết định minh họa

Ứng dụng kiểm kê cần đọc mã QR, Data Matrix và mã từ nhãn in mờ. Đội cân nhắc **phương án A dùng API Apple** và **phương án B dùng SDK vendor**. Bảng dưới là *tiêu chí khảo sát*, không khẳng định phương án nào đạt:

| Tiêu chí | Cần kiểm tra với A | Cần kiểm tra với B |
|---|---|---|
| Chuẩn mã cần đọc | API Apple hỗ trợ chính xác loại mã và tình huống nào? | Vendor có công bố/kiểm chứng hỗ trợ chuẩn mã đó không? |
| Độ chính xác/độ trễ | Đo với cùng nhãn in mờ, ánh sáng và thiết bị | Đo cùng tập dữ liệu, định nghĩa success/timeout giống nhau |
| Quyền camera/lifecycle | Session dừng/mở lại khi chuyển nền, từ chối quyền | SDK có delegate, teardown và fallback minh bạch không? |
| iOS tối thiểu | API có sẵn trên deployment target chưa? | SDK hỗ trợ cùng iOS mục tiêu không? |
| Build/phát hành | Framework Apple và cấu hình quyền cần gì? | Binary slice, signing, resource, license và policy cần gì? |
| Phụ thuộc/chi phí | Đội tự sở hữu code xử lý và test | Chi phí license, vendor lock-in, cập nhật, crash/debug |
| Dữ liệu và bảo mật | Có xử lý ảnh cục bộ theo thiết kế không? | SDK có gửi ảnh/mã tới dịch vụ ngoài không? |

Nếu một phương án **không hỗ trợ chuẩn mã bắt buộc**, đó là điều kiện chặn; điểm cao ở tốc độ tích hợp không bù được. Nếu cả hai đáp ứng, mới so sánh hiệu năng, độ ổn định, công bảo trì và chi phí lâu dài.

## 14. Build, chạy thử và phát hành với dependency

### 14.1. Kiểm tra đúng artifact, không chỉ xem mã nguồn

Trước khi đưa một SDK vào release cần xác minh:

| Cấp kiểm tra | Nội dung |
|---|---|
| **Biên dịch** | Import module đúng, minimum target phù hợp, API availability được xử lý |
| **Liên kết** | Không thiếu symbol, framework phụ thuộc, static/dynamic linkage đúng |
| **Đóng gói** | Resources, model ML, asset và dynamic frameworks có trong app khi cần |
| **Ký/phân phối** | Team, Bundle ID, entitlements, embedded frameworks và signing đúng |
| **Riêng tư** | Usage descriptions, capability, SDK declarations/privacy manifest theo yêu cầu hiện hành |
| **Runtime thiết bị** | Chạy trên iPhone thật, camera/quyền/lifecycle ổn định |
| **Mạng và dữ liệu** | Offline, timeout, retry và ID idempotent hoạt động đúng |
| **Vận hành** | Crash/log đủ chẩn đoán, không lộ dữ liệu nhạy cảm; có kế hoạch cập nhật SDK |

Khi dùng framework hệ thống Apple, thường không tự đóng gói thư viện hệ điều hành vào app. Khi dùng dynamic framework ngoài, xem hướng dẫn embed/sign và xác nhận bản phát hành thực tế. **Debug build trên Simulator chưa phải bằng chứng** SDK hoạt động với Release trên iPhone.

### 14.2. Các lỗi phổ biến

| Triệu chứng | Giả thuyết | Cách điều tra |
|---|---|---|
| `No such module 'VendorKit'` | Product chưa gắn target hoặc module name sai | Xem package product, target dependency, build settings |
| `Undefined symbols for architecture ...` | Thiếu implementation/link library hoặc sai architecture | Kiểm tra linking, binary slice, symbol và target |
| `Framework not found` | Framework search path, package build hoặc link config sai | Đối chiếu file sản phẩm và cấu hình Xcode |
| `Library not loaded` khi chạy | Dynamic framework không được embed/sign đúng | Kiểm tra nội dung app bundle và runtime loader |
| App crash khi truy cập camera | Thiếu usage description hoặc lỗi permission/lifecycle | Kiểm tra Info.plist, trạng thái quyền và log thiết bị |
| Chạy Simulator nhưng lỗi iPhone | SDK không có slice phù hợp hoặc thiếu capability trên thiết bị | Xem XCFramework variants, signing/entitlements |
| API mới không chạy trên iOS cũ | Availability/deployment target không phù hợp | Xem annotation và nhánh fallback |
| UI bị treo khi dùng scanner | Xử lý ảnh nặng trên main thread | Đo profiler, chuyển xử lý phù hợp ra ngoài UI thread |
| Retain cycle, camera không dừng | Delegate/closure/session còn giữ controller | Kiểm tra owner, teardown và memory graph |
| App extension build lỗi | Dùng API không cho extension hoặc SDK không hỗ trợ target | Xem API availability và cấu hình extension |
| SDK làm app lỗi sau nâng Xcode | Toolchain/SDK binary hoặc API thay đổi | Xác định phiên bản, xem changelog, thử nhánh nâng cấp |
| Trùng phiên bản phụ thuộc | Package graph có constraint không tương thích | Resolve dependency graph và lockfile một cách có kiểm soát |

Không xử lý `Library not loaded` bằng cách chuyển tất cả các thư viện sang “Embed & Sign”. Phải xác định thư viện cụ thể là static hay dynamic, có được hệ thống cung cấp không, và cách nhà cung cấp yêu cầu phân phối.

## 15. Kiểm thử theo từng ranh giới

### 15.1. Ma trận kiểm thử

| Cấp kiểm thử | Đầu vào | Điều cần xác minh |
|---|---|---|
| **Unit – domain** | Mã hợp lệ/không hợp lệ từ scanner giả | Quy tắc mã hàng và phiếu không phụ thuộc SDK |
| **Unit – adapter** | Fake callback thành công, hủy, không cấp quyền, lỗi | Mapper trả kết quả có nghĩa, không leak NSError hoặc vendor DTO |
| **Integration – API hệ thống** | iPhone/simulator và permission states | Swift gọi API thực, mapping trạng thái quyền chính xác |
| **Integration – vendor SDK** | Framework/XCFramework và thiết bị thực | Delegate, thread, lifecycle, package resources hoạt động |
| **Data integration** | DB thử, mất mạng, mất ACK sau server commit | Transaction phiếu+outbox, retry an toàn, không duplicate |
| **UI/accessibility** | Từ chối quyền, lỗi scanner, nhập mã thủ công | Người dùng hiểu tình trạng và vẫn tiếp tục được |
| **Release smoke** | Bản Release trên máy thật và kênh nội bộ | Không thiếu framework, signing, entitlement, resource |
| **Regression** | Nâng iOS/Xcode/package | API compatibility, lỗi runtime và dữ liệu cũ không hỏng |

### 15.2. Bộ ca có thể thực hiện

| Mã | Kịch bản | Kết quả mong đợi |
|---|---|---|
| SYS-01 | App xin quyền camera lần đầu trên iPhone thật | Hiện giải thích/quyền đúng ngữ cảnh và nhận trạng thái chính xác |
| SYS-02 | Người dùng từ chối, sau đó mở lại màn hình quét | Không ép xin lặp; nhập mã thủ công vẫn dùng được |
| SYS-03 | Camera được cấp quyền, quét mã trong điều kiện ánh sáng kém | Không crash, có số đo độ trễ/chất lượng để so sánh phương án |
| SYS-04 | Đang quét thì app chuyển nền và quay lại | Session được dừng/khôi phục theo hợp đồng, không mở camera trùng |
| SYS-05 | Hủy màn hình ngay trước callback SDK | Không cập nhật UI đã hủy, không lưu phiếu sai |
| SYS-06 | App offline, quét/nhập mã và lưu phiếu | Phiếu và outbox được commit cục bộ, UI báo chờ đồng bộ |
| SYS-07 | Server xử lý thành công nhưng phản hồi bị mất | Gửi lại cùng operation ID; không tạo phiếu trùng |
| SYS-08 | iOS hoãn tác vụ nền | Dữ liệu vẫn pending; UI không nói đã đồng bộ khi chưa xác nhận |
| SYS-09 | Build Release cho Simulator và iPhone | Module, slice, resources và signing đúng |
| SYS-10 | Nâng phiên bản thư viện trong nhánh thử nghiệm | Contract, test UI, offline và permission vẫn đạt |
| SYS-11 | Cài app với phiên bản iOS tối thiểu hỗ trợ | Không gọi API unavailable hoặc có fallback phù hợp |
| SYS-12 | SDK lỗi và trả nội dung chứa dữ liệu nhạy cảm | UI chỉ hiển thị thông điệp an toàn; logging không lưu token/ảnh |

**Không đánh đồng** simulator, device thật, app foreground, app background và app bị người dùng buộc dừng. Các tình huống có điều kiện và lịch chạy nền khác nhau; ghi rõ OS, model thiết bị, bản build và điều kiện thử khi báo kết quả.

## 16. Bài tập thực hành: chọn công nghệ cho ứng dụng kiểm kê iOS

### Đề bài

Nhóm phát triển ứng dụng kiểm kê trên **iOS**, hiện có các yêu cầu:

- UI viết SwiftUI, cho phép nhập mã thủ công.
- Quét mã QR bằng camera; cần kiểm thử thêm một chuẩn mã chuyên dụng trên nhãn in mờ.
- Lưu phiếu ngoại tuyến và thử đồng bộ khi được hệ thống cho phép.
- Cần thông báo nhắc việc; người dùng có thể từ chối cấp quyền.
- Có API backend riêng để xác nhận phiếu, có tình huống server đã nhận nhưng phản hồi bị mất.
- Một nhà cung cấp đề nghị dùng `VendorScannerKit.xcframework`; đội chưa biết SDK có đủ biến thể cho thiết bị và simulator hoặc yêu cầu iOS tối thiểu nào.

Hãy trả lời:

1. Phân biệt trong yêu cầu **API hệ thống**, **framework Apple**, **SDK bên thứ ba** và **REST API backend**; cho ít nhất hai ví dụ mỗi loại khi phù hợp.
2. Với tính năng quét, đề xuất một phương án chỉ dùng API Apple và một phương án thêm SDK vendor; xác định rõ điều nào cần PoC thay vì suy đoán.
3. Nếu thêm SDK qua Swift Package, cần kiểm tra **package, product, module, version và target** như thế nào?
4. Nêu những câu hỏi phải trả lời trước khi gắn XCFramework vào bản Release.
5. Thiết kế interface `BarcodeScanner` và luồng SwiftUI → adapter → use case → database/outbox.
6. Phân biệt công việc nào có thể diễn ra trong foreground và điều gì **không được bảo đảm** khi iOS trì hoãn tác vụ nền.
7. Đề xuất ít nhất hai unit test, hai integration test và bốn kịch bản thiết bị thật.
8. Nêu ít nhất năm nhóm thông tin cần kiểm tra trước khi phát hành lên App Store.

### Gợi ý tự đối chiếu

- **API hệ thống:** `AVCaptureDevice.requestAccess`, `AVCaptureSession`, `URLSession`, `UNUserNotificationCenter`; **framework Apple:** AVFoundation, Foundation, UserNotifications, BackgroundTasks; **SDK ngoài:** `VendorScannerKit`; **REST API:** endpoint xác nhận phiếu do backend định nghĩa.
- **PoC quét:** thử cùng tập mã nhãn in mờ, cùng iPhone, ánh sáng, thời gian và trạng thái quyền; một phương án dùng AVFoundation/Vision phù hợp, phương án kia dùng vendor. Nếu chuẩn mã bắt buộc không được hỗ trợ, phải điều chỉnh lựa chọn hoặc yêu cầu.
- **Package:** repository dùng gì, product nào liên kết app target, module nào import, version lock và transitive dependencies ra sao, liệu library thật có hỗ trợ iOS/toolchain mục tiêu.
- **XCFramework:** kiểm tra device/simulator slices, OS tối thiểu, module/header, binary static/dynamic, resource, signing, license, quyền riêng tư, API callback và độ bền nhà cung cấp.
- **Kiến trúc:** screen yêu cầu scan; adapter nhận lỗi/quyền và trả `.scanned`/`.cancelled`/`.permissionDenied`; domain kiểm tra mã; repository commit phiếu+outbox; dịch vụ sync độc lập màn hình.
- **Nền:** khi foreground có thể chủ động thử đồng bộ; khi nền, iOS lập lịch theo điều kiện và không bảo đảm đúng thời điểm. Không giữ phiếu quan trọng chỉ trong RAM hoặc callback của ViewController.
- **Kiểm thử:** unit test domain và error mapping; integration test SDK delegate, transaction/idempotency; thiết bị thật thử cấp/từ chối quyền, quét nhãn khó, chuyển nền, mất mạng/khởi động lại và build Release.
- **Phát hành:** API availability, Bundle ID/signing, permissions/entitlements, thư viện được đóng gói, privacy/data use, các khai báo SDK, version build và dữ liệu staging/production.

## 17. Checklist và kết luận

Trước khi dùng một thành phần iOS, hãy kiểm tra:

1. **Tôi đang cần một API, một framework hay một SDK tích hợp?** Nếu chỉ cần chức năng Apple đã cung cấp, chưa chắc phải thêm dependency ngoài.
2. **Ai sở hữu và cập nhật mã?** Framework hệ thống theo iOS/Xcode; thư viện ngoài theo phiên bản và vòng đời nhà cung cấp.
3. **API có trên iOS/thiết bị mục tiêu không?** Xem deployment target, availability, hardware, permission và loại target.
4. **Được phân phối ra sao?** Swift Package, source, static library, dynamic framework hoặc XCFramework; đúng linkage/embedding/signing.
5. **Nhận dữ liệu nhạy cảm nào?** Camera, vị trí, token và payload; kiểm tra quyền, thu thập, logging, bảo mật và chính sách phân phối.
6. **Vòng đời ai chịu trách nhiệm?** UI không giữ resource lâu dài, SDK callback có thể đến muộn; xử lý thread/cancellation đúng.
7. **Dữ liệu nghiệp vụ đã an toàn chưa?** Ghi bền vững, outbox, retry/idempotency và xung đột độc lập với màn hình.
8. **Có thể thay SDK không?** Interface domain và adapter giới hạn phạm vi thay đổi.
9. **Đã test artifact thực tế chưa?** Simulator, iPhone, cấu hình Release, phiên bản iOS tối thiểu và môi trường phát hành.

**Điểm cần nhớ:** **API** nói lên những thao tác có thể gọi; **framework/library** tổ chức và phân phối mã thực hiện; **SDK** tập hợp công cụ để phát triển hoặc tích hợp dịch vụ; **package manager** quản lý cách tải, giải phụ thuộc và liên kết. Trên iOS, `import` chỉ mở ra các khai báo ở mức biên dịch: khả năng chạy, quyền, vòng đời, chất lượng dữ liệu và tính tương thích phát hành vẫn phải được thiết kế và kiểm thử riêng. Hiểu rõ những ranh giới này giúp nhóm sử dụng đúng sức mạnh của nền tảng Apple, chỉ thêm SDK bên ngoài khi có giá trị, và giữ ứng dụng ổn định khi công nghệ thay đổi.
