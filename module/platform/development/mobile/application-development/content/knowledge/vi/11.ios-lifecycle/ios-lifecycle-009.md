# Xử lý dữ liệu được bảo vệ khi thiết bị khóa

## Mục tiêu học tập

Sau khi hoàn thành bài học, người học có thể:

1. Phân biệt **iOS Data Protection**, **File Protection**, **Keychain accessibility**, trạng thái khóa thiết bị và trạng thái vòng đời của ứng dụng/scene.
2. Giải thích sự khác biệt giữa **Before First Unlock (BFU)** và **After First Unlock (AFU)** sau khi iPhone/iPad khởi động lại.
3. Chọn mức bảo vệ thích hợp cho **biên bản, ảnh, cache, database, outbox và token**, dựa trên phân loại dữ liệu thay vì chọn một cấu hình cho mọi file.
4. Sử dụng **UIApplication.isProtectedDataAvailable**, sự kiện protected data và xử lý lỗi I/O để tạm hoãn hoặc khôi phục công việc mà không làm mất dữ liệu.
5. Đọc/ghi file và Keychain bằng Swift với cách xử lý lỗi, trạng thái thiết bị, thay đổi tài khoản và khả năng phục hồi rõ ràng.
6. Thiết kế công việc nền bằng BackgroundTasks/URLSession mà không hứa đọc được dữ liệu lúc máy khóa hoặc hoàn thành đúng giờ.
7. Lập ma trận kiểm thử trên **thiết bị thật**, bao gồm khóa/mở, reboot, passcode, process death, offline, đồng bộ và migration.

**Bối cảnh module:** Khi phát triển và phát hành ứng dụng di động trên Android/iOS, không thể chỉ tập trung vào màn hình và API mạng. iOS có cơ chế bảo vệ dữ liệu lưu trên thiết bị phụ thuộc trạng thái khóa. Một bản nháp có thể đã được lưu thành công nhưng không đọc được trong thời gian máy khóa. Một token có thể còn tồn tại trong Keychain nhưng ứng dụng không thể sử dụng lúc đó. Kiến trúc cần phản ánh chính xác điều kiện bảo mật, tính bền vững và trạng thái nghiệp vụ, đặc biệt nếu ứng dụng hỗ trợ ngoại tuyến và tác vụ nền.

## 1. Vì sao khóa thiết bị ảnh hưởng đến ứng dụng?

Xét ứng dụng **FieldReports** cho nhân viên kiểm tra công trình:

- Người dùng nhập biên bản và thêm ảnh.
- Ứng dụng ghi dữ liệu local, sau đó chờ mạng để đồng bộ.
- Người dùng khóa iPhone và để thiết bị trong túi.
- iOS có thể cho phép công việc nền thực hiện ở một thời điểm thích hợp.
- Khi người dùng mở lại ứng dụng, dữ liệu đã lưu phải còn, không được hiển thị trạng thái đồng bộ giả.

Ba hiện tượng có thể xuất hiện:

1. **File được bảo vệ ở mức Complete** có thể không được mở/đọc/ghi khi thiết bị đang khóa.
2. **Token Keychain với mức WhenUnlocked** có thể không truy xuất được dù file metadata của hàng đợi vẫn đọc được.
3. **Worker nền** có thể không được hệ điều hành cấp thời gian thực thi; ngay cả khi được chạy, các dependency dữ liệu có thể chưa khả dụng.

Một thiết kế đúng **không** xem “không đọc được lúc khóa” là “file đã bị xóa”. Nó giữ trạng thái chờ, thử lại khi điều kiện phù hợp và chỉ báo thành công khi có bằng chứng từ lưu trữ hoặc backend.

### 1.1. Những khái niệm không được đồng nhất

| Khái niệm | Nội dung | Không đồng nghĩa với |
| --- | --- | --- |
| Khóa màn hình | Thiết bị chuyển sang trạng thái cần mở khóa | App đã bị chấm dứt hoặc logout |
| Data Protection | Cơ chế bảo vệ dữ liệu ở trạng thái lưu trữ | Xác thực tài khoản trên server |
| File Protection class | Điều kiện truy cập của file theo bảo vệ của iOS | Khả năng xem tài liệu dựa trên quyền nghiệp vụ |
| Keychain accessibility | Điều kiện một mục Keychain có thể truy xuất | Mức File Protection của tất cả file |
| Face ID/Touch ID/user presence | Cơ chế xác thực người dùng cho một hành động/bí mật | Chỉ cần Data Protection là đủ phân quyền |
| Scene phase | Scene active, inactive hay background | Mọi protected file đã được mở khóa hay chưa |
| BGTask/URLSession background | Công việc được OS quản lý trong nền | Lời bảo đảm OS chạy đúng giờ hoặc dữ liệu luôn truy cập được |

**Quy tắc:** Data Protection là một tầng bảo vệ; ứng dụng vẫn cần xác thực, phân quyền, bảo vệ dữ liệu khi truyền mạng, quản lý phiên, xóa dữ liệu khi đăng xuất và bảo vệ bản sao cache/log.

## 2. Trạng thái BFU và AFU sau khi thiết bị khởi động lại

Một khác biệt quan trọng là **lần mở khóa đầu tiên sau reboot**.

```mermaid
flowchart TD
    R["iPhone/iPad vừa khởi động lại"] --> BFU["BFU: chưa mở khóa lần đầu"]
    BFU -->|Mở khóa| U["Unlocked: thiết bị được mở khóa"]
    U -->|Khóa màn hình| AFU["AFU locked: đã mở khóa ít nhất một lần"]
    AFU -->|Mở khóa| U
    AFU -->|Khởi động lại| R
    U -->|Khởi động lại| R
```

**BFU (Before First Unlock):** Thiết bị đã boot nhưng người dùng chưa mở khóa sau lần boot đó. Dữ liệu thuộc các lớp cần lần mở khóa đầu không thể được ứng dụng sử dụng như khi đã unlock.

**AFU (After First Unlock):** Sau lần mở khóa đầu, một số lớp file/Keychain cho phép tiếp tục truy cập ngay cả khi người dùng khóa màn hình lại. Khả năng này chỉ kéo dài cho đến lần reboot tiếp theo, theo quy tắc của lớp bảo vệ.

**Không suy luận quá mức:**

- File lớp **Complete** vẫn bị hạn chế khi thiết bị khóa, kể cả khi đã từng mở khóa.
- Keychain **WhenUnlocked** không tự chuyển thành AfterFirstUnlock chỉ vì user đã unlock một lần.
- Thiết bị không có passcode có thể có ngữ nghĩa trạng thái khác; không dùng kết quả trên máy thử không có passcode để chứng minh bảo vệ trên máy có passcode.
- Việc dữ liệu có khả năng truy cập không bảo đảm hệ thống **đang cho app chạy**.

### 2.1. Ma trận điều kiện cơ bản

| Tình huống | Câu hỏi cần kiểm chứng |
| --- | --- |
| Thiết bị đang mở khóa | File/key theo chính sách có truy cập được không? |
| Khóa lại sau lần mở khóa đầu | Những file/key AFU còn đọc được không? |
| Reboot, chưa mở khóa | Có dependency nào phải đợi first unlock không? |
| Reboot, mở khóa rồi khóa lại | Tác vụ có dùng đúng lớp bảo vệ và quyền không? |
| App ở nền nhưng điện thoại chưa khóa | Có nhầm scene background với protected data unavailable không? |
| App bị hệ thống kết thúc rồi khởi chạy lại | Metadata/outbox có bền vững và đủ để phục hồi không? |

## 3. Các lớp File Protection trong Foundation

Foundation cung cấp **FileProtectionType** và các thuộc tính file tương ứng. Các lớp thường gặp:

| Class | Khả năng truy cập khi thiết bị khóa | Ý nghĩa lựa chọn |
| --- | --- | --- |
| **.complete** | Không thể đọc/ghi file khi lớp khóa không khả dụng, thường là lúc thiết bị khóa | Phù hợp với dữ liệu nhạy cảm chỉ cần sử dụng khi mở khóa |
| **.completeUnlessOpen** | File đã mở hợp lệ có thể tiếp tục được sử dụng; file đã đóng không thể tùy ý mở lại lúc khóa | Chỉ chọn khi hiểu vòng đời file handle và tác vụ liên quan |
| **.completeUntilFirstUserAuthentication** | Sau lần mở khóa đầu tiên có thể tiếp tục truy cập khi khóa lại | Cân nhắc cho dữ liệu có nhu cầu nền hợp lệ |
| **.none** | Không áp lớp bảo vệ file đặc biệt thuộc cơ chế này | Không nên dùng cho dữ liệu nhạy cảm chỉ để thuận tiện |

Mặc định của file mới có thể phụ thuộc **container, entitlement, thư viện tạo file và cấu hình ứng dụng**. Đừng suy đoán dựa trên một thói quen của dự án khác: kiểm tra thuộc tính thực tế khi cần.

### 3.1. Complete: lựa chọn cho file nhạy cảm

Nếu một biên bản chứa tên khách hàng, vị trí công trình, hình ảnh nội bộ hoặc dữ liệu cá nhân, chính sách có thể yêu cầu file chỉ truy cập khi thiết bị mở khóa.

Khi bị khóa:

- Đọc hoặc ghi mới có thể thất bại;
- File **không vì thế mà bị xóa**;
- Ứng dụng phải giữ trạng thái chờ, không tạo file trống ghi đè;
- Nếu đang mở database/file, cần xử lý handle theo khuyến nghị của Apple và thư viện.

Điều cần bảo đảm cho người dùng là **dữ liệu đã commit vẫn tồn tại**, không phải “ứng dụng đọc được mọi lúc”.

### 3.2. Complete Unless Open: hiểu điều kiện handle

Apple mô tả class này cho phép file đã mở lúc còn được phép **tiếp tục được truy cập khi thiết bị khóa**. Nếu file đã đóng, việc mở lại bị hạn chế cho đến khi mở khóa.

Ví dụ một luồng ghi kéo dài có thể dùng lớp này theo lý do cụ thể. Nhưng:

- Process bị OS kết thúc thì file handle cũng không còn;
- Không được xem một handle còn mở là cơ chế lưu dữ liệu bền vững;
- Việc giữ file mở trong thời gian dài có chi phí về tài nguyên và bảo mật;
- Có thể cần chuyển về class hạn chế hơn khi tác vụ hoàn thành.

### 3.3. Complete Until First User Authentication

Sau first unlock, file thuộc lớp này có thể tiếp tục truy cập ngay cả khi thiết bị khóa lại. Đây là cơ chế hữu ích với một số công việc nền, nhưng làm phạm vi truy cập rộng hơn so với Complete.

Nếu policy yêu cầu **biên bản nhạy cảm chỉ được đọc khi thiết bị mở**, không được tự chuyển sang lớp AFU để sửa một lỗi worker đọc file. Cần trình bày phương án hoãn hoặc đề xuất quyết định kiến trúc được phê duyệt.

### 3.4. None không có nghĩa file “luôn là plaintext”

Tên **none** ở đây có nghĩa không dùng lớp File Protection đặc biệt. Không nên suy từ đó rằng mọi tầng mã hóa hệ thống đều không tồn tại; cũng không được xem đây là biện pháp bảo mật chấp nhận được cho mọi dữ liệu. Hãy phân loại dữ liệu và đánh giá rủi ro trước khi chọn.

## 4. Keychain accessibility là cơ chế khác

Keychain dùng để lưu những bí mật nhỏ: token, credential, key hoặc thông tin cần bảo vệ theo đặc tính bảo mật iOS. Thuộc tính **kSecAttrAccessible** đặt điều kiện truy cập theo khóa thiết bị và khả năng chuyển sang thiết bị mới.

| Accessibility | Khi nào truy xuất được? | Ghi chú |
| --- | --- | --- |
| **kSecAttrAccessibleWhenUnlocked** | Khi thiết bị đang mở khóa | Thích hợp nhiều bí mật dùng trong foreground |
| **kSecAttrAccessibleWhenUnlockedThisDeviceOnly** | Khi mở khóa, gắn với thiết bị hiện tại | Không di trú sang thiết bị mới qua restore |
| **kSecAttrAccessibleAfterFirstUnlock** | Sau lần mở khóa đầu sau reboot, kể cả khi khóa lại | Có thể hữu ích cho công việc nền đã được phê duyệt |
| **kSecAttrAccessibleAfterFirstUnlockThisDeviceOnly** | Như trên, nhưng không di trú sang máy mới | Cần kế hoạch đăng nhập/cấp lại khi chuyển máy |
| **kSecAttrAccessibleWhenPasscodeSetThisDeviceOnly** | Chỉ khi thiết bị mở khóa và có passcode | Item bị xóa nếu người dùng gỡ passcode |
| **Các class Always cũ** | Mức khả dụng rộng hơn | Không khuyến nghị cho thiết kế mới; kiểm tra deprecation |

**ThisDeviceOnly** có mục tiêu bảo mật nhưng cũng ảnh hưởng **khả năng khôi phục**. Không nên lưu một khóa duy nhất để giải mã toàn bộ dữ liệu quan trọng ở class không di trú mà không có giải pháp phục hồi khi thiết bị mất/hỏng hoặc user chuyển máy.

### 4.1. Khi nào dùng passcode và xác thực sinh trắc?

Mức **WhenUnlocked** không tự đồng nghĩa “phải quét Face ID cho mọi lần đọc”. Có ít nhất hai chiều:

1. **Accessibility:** item có thể được truy xuất ở trạng thái khóa nào?
2. **User presence/access control:** thao tác có yêu cầu xác thực người dùng hay không, ví dụ thông qua SecAccessControl và LocalAuthentication.

Các tác vụ yêu cầu Face ID/Touch ID có thể không phù hợp để chạy tự động ở nền. Nếu muốn xác thực người dùng ở điểm nhạy cảm (ví dụ phê duyệt giao dịch), thiết kế nó thành một **hành động có tương tác**, không mong worker nền tự cung cấp sự hiện diện của người dùng.

### 4.2. File và Keychain phải cùng đáp ứng một luồng

Giả sử worker muốn upload báo cáo:

```text
Outbox metadata
       ↓
File báo cáo / ảnh
       ↓
Token trong Keychain
       ↓
HTTP request
       ↓
Xác nhận từ backend
```

Nếu outbox ở lớp AFU và token cũng AfterFirstUnlock nhưng **payload ở Complete**, worker vẫn **không đọc được payload khi khóa**. Ngược lại, file đọc được nhưng token WhenUnlocked có thể khiến worker chưa thể ký yêu cầu.

**Điểm quyết định:** Lập bảng đầy đủ các dependency, không chỉ đặt protection class riêng lẻ.

## 5. Phân loại dữ liệu để chọn lớp bảo vệ

Ví dụ một bảng phân tích ban đầu cho FieldReports:

| Loại dữ liệu | Có chứa dữ liệu nhạy cảm? | Có thật sự cần đọc lúc khóa? | Định hướng thiết kế |
| --- | --- | --- | --- |
| Nội dung biên bản | Có | Thường không | File/database Complete theo chính sách |
| Ảnh hiện trường | Có thể có người/vị trí/tài sản | Chỉ nếu upload nền được phép | Complete hoặc giải pháp staging được phê duyệt |
| ID lệnh outbox | Tùy cách tạo ID và liên hệ nghiệp vụ | Có thể cần | Đánh giá riêng; không để ID tiết lộ dữ liệu ngoài ý muốn |
| Token truy cập API | Có | Tùy luồng nền | Keychain với accessibility thấp nhất vẫn đáp ứng nhu cầu |
| Khóa giải mã dữ liệu tổ chức | Rất nhạy cảm | Có thể không | Keychain/Secure Enclave và access control phù hợp |
| Cấu hình màu giao diện | Ít nhạy cảm | Có thể | Kho tùy chọn bình thường |
| Cache thumbnail, PDF tạm | Có nếu nguồn nhạy cảm | Không mặc định | Bảo vệ không thấp hơn mức cần thiết của nguồn |
| Log ứng dụng | Có thể vô tình chứa secret | Không nên | Lọc dữ liệu, tránh ghi nội dung cá nhân |

**Một quyết định tốt** ghi rõ: loại dữ liệu, owner/account, điều kiện truy cập, thời gian lưu, khả năng sao lưu/di trú, rủi ro và người phê duyệt. Không có một lựa chọn class duy nhất đúng cho tất cả sản phẩm.

### 5.1. Sáu câu hỏi cần trả lời trước khi cho đọc dữ liệu lúc khóa

1. Mục đích nghiệp vụ nào thực sự đòi đọc dữ liệu khi user không mở máy?
2. Tác vụ đó có chắc được iOS cho chạy trong điều kiện mong muốn không?
3. Những file, Keychain item và khóa liên quan có cùng điều kiện khả dụng không?
4. Có thể thay bằng **trì hoãn đến unlock** mà vẫn đáp ứng trải nghiệm không?
5. Nếu user A đăng xuất, dữ liệu và token của A có bị gửi dưới phiên B không?
6. Có chính sách về dữ liệu cá nhân, backup, thay đổi passcode hoặc thiết bị bị mất không?

Nếu cần giảm độ bảo vệ để đáp ứng SLA, đây là **quyết định bảo mật/kiến trúc**, không phải một chỉnh sửa công cụ nhỏ.

## 6. Swift: ghi file với mức bảo vệ cụ thể

Foundation hỗ trợ thiết lập File Protection trong lúc ghi dữ liệu. Ví dụ ghi một bản nháp JSON vào Application Support:

```swift
import Foundation

struct ProtectedReportFileStore {
    private let manager = FileManager.default

    private var folderURL: URL {
        manager.urls(
            for: .applicationSupportDirectory,
            in: .userDomainMask
        )[0].appendingPathComponent("Reports", isDirectory: true)
    }

    func save(reportID: UUID, payload: Data) throws -> URL {
        let folder = folderURL
        try manager.createDirectory(
            at: folder,
            withIntermediateDirectories: true,
            attributes: [
                .protectionKey: FileProtectionType.complete
            ]
        )

        let url = folder
            .appendingPathComponent(reportID.uuidString)
            .appendingPathExtension("json")

        try payload.write(
            to: url,
            options: [.atomic, .completeFileProtection]
        )
        return url
    }

    func load(reportID: UUID) throws -> Data {
        let url = folderURL
            .appendingPathComponent(reportID.uuidString)
            .appendingPathExtension("json")
        return try Data(contentsOf: url)
    }
}
```

**Lưu ý:**

- **.completeFileProtection** yêu cầu lớp bảo vệ Complete cho file.
- **.atomic** ghi qua file tạm rồi thay file đích theo API Foundation; nó **không** tạo transaction nguyên tử cho nhiều file cộng database.
- Nếu gọi load lúc thiết bị khóa, có thể nhận lỗi đọc. Caller phải xử lý **không khả dụng tạm thời**, không ghi đè file bằng dữ liệu rỗng.
- Với file lớn, không nên dùng Data(contentsOf:) để đưa toàn bộ bytes vào RAM; dùng API streaming/file handle phù hợp với kích thước và loại tác vụ.
- Ví dụ chưa có serializer, mô hình phiên, transaction/report outbox, quota hoặc kiểm tra nội dung JSON. Đó là trách nhiệm của repository/use case.

### 6.1. Kiểm tra protection class thực tế

```swift
import Foundation

func readProtectionClass(of url: URL) throws -> FileProtectionType? {
    let attributes = try FileManager.default.attributesOfItem(
        atPath: url.path
    )
    return attributes[.protectionKey] as? FileProtectionType
}
```

Thuộc tính bảo vệ phải được kiểm tra trên file thực tế khi cần, đặc biệt nếu file được tạo bởi thư viện/SDK khác hoặc trong một thư mục chia sẻ. Không giả định chỉ vì parent folder đặt một class mà tất cả file phụ đều có class mong muốn.

### 6.2. Thay đổi class của file đã tồn tại

```swift
import Foundation

func applyCompleteProtection(to url: URL) throws {
    try FileManager.default.setAttributes(
        [.protectionKey: FileProtectionType.complete],
        ofItemAtPath: url.path
    )
}
```

**Đừng coi lệnh trên là toàn bộ migration bảo mật.** File temp, bản backup, WAL, thumbnail hoặc các bản copy cũ vẫn có thể chứa dữ liệu ở lớp bảo vệ trước đây. Khi đổi protection class, cần kiểm kê toàn bộ dữ liệu và tổ chức thay đổi an toàn khi file không đang bị sử dụng trái hợp đồng.

## 7. Swift: thêm và đọc token Keychain

Một ví dụ chỉ minh họa API **SecItemAdd** với lớp **WhenUnlockedThisDeviceOnly**:

```swift
import Foundation
import Security

enum CredentialError: Error {
    case keychain(OSStatus)
}

struct CredentialStore {
    private let service = "org.example.fieldreports.auth"

    func addToken(_ token: Data, account: String) throws {
        let request: [String: Any] = [
            kSecClass as String: kSecClassGenericPassword,
            kSecAttrService as String: service,
            kSecAttrAccount as String: account,
            kSecAttrAccessible as String:
                kSecAttrAccessibleWhenUnlockedThisDeviceOnly,
            kSecValueData as String: token
        ]

        let status = SecItemAdd(request as CFDictionary, nil)
        guard status == errSecSuccess else {
            throw CredentialError.keychain(status)
        }
    }
}
```

**Đây chỉ là API thêm mới**. Production phải xử lý trường hợp item đã tồn tại (ví dụ **errSecDuplicateItem**), cập nhật bằng SecItemUpdate, xóa khi đăng xuất và dùng access group/entitlement đúng theo cấu hình.

### 7.1. Đọc và phân loại trạng thái Keychain

```swift
import Foundation
import Security

enum TokenRead {
    case available(Data)
    case interactionNotAllowed
    case notFound
    case other(OSStatus)
}

func readToken(service: String, account: String) -> TokenRead {
    let request: [String: Any] = [
        kSecClass as String: kSecClassGenericPassword,
        kSecAttrService as String: service,
        kSecAttrAccount as String: account,
        kSecReturnData as String: true,
        kSecMatchLimit as String: kSecMatchLimitOne
    ]

    var item: CFTypeRef?
    let status = SecItemCopyMatching(
        request as CFDictionary,
        &item
    )

    switch status {
    case errSecSuccess:
        if let bytes = item as? Data {
            return .available(bytes)
        }
        return .other(errSecDecode)

    case errSecInteractionNotAllowed:
        return .interactionNotAllowed

    case errSecItemNotFound:
        return .notFound

    default:
        return .other(status)
    }
}
```

Ở các ngữ cảnh phù hợp, **errSecInteractionNotAllowed** có thể xuất hiện khi không thể tương tác hoặc khi accessibility yêu cầu trạng thái chưa có. Nhưng **không** gộp mọi OSStatus khác thành “thiết bị khóa”. Phải phân biệt item không tồn tại, entitlement, user presence, lỗi SDK và trạng thái session.

**Không xóa token chỉ vì một lần đọc bị chặn tạm thời.** Nếu item thuộc **WhenPasscodeSetThisDeviceOnly** thực sự bị xóa vì người dùng gỡ passcode, giải pháp là một luồng **đăng nhập/cấp lại bí mật** theo chính sách, không phải thử đọc vô hạn.

### 7.2. ThisDeviceOnly ảnh hưởng khôi phục

- Item với **ThisDeviceOnly** không di trú sang máy mới qua restore theo hợp đồng Apple.
- Nếu token có thể được cấp lại, người dùng có thể đăng nhập lại trên máy mới.
- Nếu một private key không có bản backup là cách duy nhất giải mã dữ liệu quan trọng, chọn ThisDeviceOnly có thể gây mất khả năng giải mã sau khi đổi máy.
- Chính sách về backup/restore, iCloud Keychain, device-bound credentials và quyền tổ chức phải được xác định rõ.

## 8. UIApplication và các sự kiện protected data

UIKit cung cấp những tín hiệu liên quan trực tiếp:

- **UIApplication.shared.isProtectedDataAvailable** — cho biết trạng thái khả dụng của protected data theo điều kiện hệ thống.
- **UIApplication.protectedDataWillBecomeUnavailableNotification** — hệ thống phát khi protected data sắp trở nên không khả dụng; cần chuẩn bị nhả tham chiếu tới file được bảo vệ.
- **UIApplication.protectedDataDidBecomeAvailableNotification** — hệ thống phát khi protected file trở lại khả dụng.

**Không dùng một Bool để thay thế tất cả I/O errors.** File class khác nhau và Keychain accessibility khác nhau; trạng thái cũng có thể đổi từ lúc check đến lúc đọc thực tế.

### 8.1. Hành vi ứng dụng cần có

```mermaid
stateDiagram-v2
    [*] --> Check
    Check --> Ready: Điều kiện dữ liệu cho phép
    Check --> Deferred: Chưa thể đọc
    Ready --> Deferred: WillBecomeUnavailable hoặc I/O lỗi do khóa
    Deferred --> Ready: DidBecomeAvailable và kiểm tra lại
    Ready --> [*]: Công việc hoàn thành
    Deferred --> [*]: Giữ trạng thái chờ bền vững
```

**Khi sắp khóa:**

1. Ngừng mở thêm file nhạy cảm khi điều kiện không còn phù hợp.
2. Giải phóng file handle/các tham chiếu tới file được bảo vệ theo yêu cầu API.
3. Ngừng/hủy công việc có thể bị lỗi khi khóa, bảo đảm không báo thành công sai.
4. Không xóa dữ liệu đang chờ.
5. Chỉ lưu metadata vào nơi còn được phép ghi; không tự nhân bản payload sang vùng kém bảo vệ.

**Khi có thể mở lại:**

1. Kiểm tra trạng thái thực tế.
2. Mở lại database/file theo cách thư viện hỗ trợ.
3. Xác minh account/session hiện tại.
4. Tải lại trạng thái từ repository.
5. Tiếp tục công việc chờ nếu hệ điều hành cấp điều kiện và policy cho phép.

### 8.2. Ví dụ quan sát bằng NotificationCenter

```swift
import Foundation
import UIKit

@MainActor
final class ProtectedDataMonitor {
    private let center: NotificationCenter
    private var observers: [NSObjectProtocol] = []

    private(set) var isAvailable: Bool

    init(center: NotificationCenter = .default) {
        self.center = center
        isAvailable = UIApplication.shared.isProtectedDataAvailable

        let willLock = center.addObserver(
            forName:
                UIApplication.protectedDataWillBecomeUnavailableNotification,
            object: nil,
            queue: .main
        ) { [weak self] _ in
            Task { @MainActor [weak self] in
                self?.refresh()
            }
        }

        let didUnlock = center.addObserver(
            forName:
                UIApplication.protectedDataDidBecomeAvailableNotification,
            object: nil,
            queue: .main
        ) { [weak self] _ in
            Task { @MainActor [weak self] in
                self?.refresh()
            }
        }

        observers = [willLock, didUnlock]
    }

    func refresh() {
        isAvailable = UIApplication.shared.isProtectedDataAvailable
        // Đưa dữ liệu mới tới repository/UI.
    }

    func stopObserving() {
        for observer in observers {
            center.removeObserver(observer)
        }
        observers.removeAll()
    }
}
```

Ví dụ minh họa việc đọc lại **trạng thái hiện tại**, không gán Bool theo tên event vốn có thể đã trở nên cũ lúc callback thực thi. Trong ứng dụng thật, chủ sở hữu phải gọi **stopObserving** hoặc có giải pháp cleanup tương đương; strict Swift Concurrency cần đối chiếu actor isolation với SDK đang dùng.

**Quan trọng về thời điểm:** Apple yêu cầu nhả tham chiếu file protected khi nhận WillBecomeUnavailable. Nếu công việc cần hoàn tất thao tác đóng file **trước khi khóa**, cần tổ chức đường xử lý kịp thời trong lifecycle/service sở hữu file, không chỉ tạo Task bất đồng bộ để chạy lúc nào cũng được. Ví dụ trên **chỉ cập nhật trạng thái giám sát**, không đủ làm implementation quản lý file handle.

### 8.3. Không phụ thuộc chỉ vào observer

Nếu ứng dụng suspended hoặc chưa khởi chạy khi thiết bị khóa/mở, observer Swift không có bảo đảm nhận từng notification. Do đó:

- Kiểm tra availability khi app/scene trở lại;
- Kiểm tra ngay trước công việc nền và các điểm I/O;
- Bắt và phân loại lỗi thực tế từ FileManager, Data hoặc Keychain;
- Khôi phục từ dữ liệu bền vững, không từ một event có thể đã bị bỏ lỡ.

## 9. SwiftUI scenePhase không phải trạng thái protected data

SwiftUI có **scenePhase** mô tả scene ở active, inactive hoặc background. Những trạng thái này **không tương đương** trạng thái File Protection:

- App có thể ở background nhưng người dùng chưa khóa điện thoại.
- Scene inactive có thể do UI hệ thống hoặc cuộc gọi, không phải do file đã bị khóa.
- App active không chứng minh Keychain item yêu cầu **userPresence** đã được phép truy cập.
- Trên iPad có thể có nhiều scene, nhưng Data Protection còn gắn với cơ chế bảo vệ dữ liệu của thiết bị.

Ví dụ chỉ báo trạng thái khi scene hoạt động trở lại:

```swift
import SwiftUI
import UIKit

struct ProtectedDataStatusView: View {
    @Environment(\.scenePhase) private var scenePhase
    @State private var protectedDataAvailable = false

    var body: some View {
        VStack {
            Text(
                protectedDataAvailable
                ? "Có thể kiểm tra dữ liệu được bảo vệ"
                : "Một số dữ liệu chưa khả dụng"
            )
        }
        .task {
            protectedDataAvailable =
                UIApplication.shared.isProtectedDataAvailable
        }
        .onChange(of: scenePhase) { _, phase in
            if phase == .active {
                protectedDataAvailable =
                    UIApplication.shared.isProtectedDataAvailable
            }
        }
    }
}
```

Đây là **UI minh họa** dùng overload onChange phù hợp với các bản SwiftUI hỗ trợ nó; nếu deployment target thấp hơn cần chọn API tương thích. Trong sản phẩm thật, không nên chỉ dùng Bool để kết luận mỗi file/Keychain item đọc được. UI nên quan sát repository có các trạng thái **available, deferred, needs re-auth, storage failure**.

## 10. Database, WAL, cache và tệp tạm

Ứng dụng thường có **nhiều bản sao** dữ liệu:

- SQLite/Core Data/SwiftData database chính;
- SQLite **WAL** và shared-memory/journal khi thư viện sử dụng;
- Ảnh gốc, ảnh đã xử lý, thumbnail;
- Cache của mạng, PDF export, thư mục tạm;
- File staging cho upload nền;
- Dữ liệu trong app group khi có extension;
- Backup và các file sinh ra trong quá trình migration.

**Chỉ bảo vệ file database chính chưa chứng minh tất cả dữ liệu nhạy cảm đều được bảo vệ.**

### 10.1. Checklist dành cho database

1. Kiểm tra file nào thư viện thật sự tạo.
2. Đánh giá protection class cho file chính và các file phụ.
3. Đọc hợp đồng đóng/mở database khi protected data sắp bị khóa.
4. Nếu không đọc được vì khóa, **không tạo database mới rỗng** đè dữ liệu cũ.
5. Khi được phép mở lại, kiểm tra schema, account và trạng thái migration.
6. Kiểm thử trường hợp đang transaction lúc user khóa.
7. Không phát sự kiện “data cleared” chỉ vì một truy vấn tạm thời không mở được file.

Cách quản lý file handle và store khác nhau giữa Core Data, SwiftData, SQLite trực tiếp hoặc database plugin. Cần tuân theo tài liệu của thư viện đó.

### 10.2. Tách metadata và payload có điều kiện

Một kiến trúc có thể tách:

```text
Protected payload:
  report text, ảnh, PDF, dữ liệu định danh
  → mức Complete nếu policy yêu cầu

Job metadata:
  requestId, trạng thái PENDING, loại operation
  → mức khác chỉ nếu metadata không nhạy cảm
     và được policy cho phép

Keychain:
  token/khóa
  → accessibility theo nhu cầu xác thực/nền
```

**Tách metadata không làm file Complete đọc được khi khóa.** Nếu job phải gửi cả payload, cần đợi unlock hoặc thiết kế khác được phê duyệt. Đừng chuyển payload nhạy cảm sang file không bảo vệ rồi coi đó là cache.

## 11. BackgroundTasks và background URLSession

iOS quyết định thời điểm công việc nền được phép chạy. Tính khả dụng của file/Keychain là **điều kiện bổ sung** chứ không phải một hệ quả của việc worker đã được gọi.

| Công việc | Dependency | Nếu không khả dụng |
| --- | --- | --- |
| Đồng bộ báo cáo nhạy cảm | Database/file và token | Giữ PENDING, hoãn đến khi được phép |
| Gửi metadata ít nhạy cảm | Metadata và token tương ứng | Chỉ thực thi khi các dependency hợp lệ |
| Background upload ảnh | File upload bền vững, quyền, token | Hoãn hoặc dùng cơ chế staging đã được bảo mật phê duyệt |
| Giải mã khóa yêu cầu user presence | Keychain/LocalAuthentication | Không ép nền “tự xác thực” |
| Xóa dữ liệu khi đổi tài khoản | File, Keychain, database của A | Cô lập ngay; nếu một file chưa xóa được, theo dõi cleanup an toàn |
| Lưu trạng thái UI | State nhỏ | Không cần hạ file protection của payload |

### 11.1. Luồng quyết định cho worker

```mermaid
flowchart TD
    W["OS cấp thời gian cho worker"] --> C{"File, token, session<br/>và quyền có sẵn?"}
    C -- "Không" --> D["Giữ outbox PENDING<br/>ghi lý do DEFERRED"]
    D --> Q["Hoàn tất task theo contract<br/>thử lại khi có điều kiện"]
    C -- "Có" --> S["Gửi bằng requestId ổn định"]
    S --> A{"Backend đã xác nhận?"}
    A -- "Chưa/không rõ" --> R["Retry an toàn, không tạo ID mới"]
    A -- "Có" --> Y["Cập nhật SYNCED<br/>sau khi lưu kết quả"]
```

Không dùng một vòng lặp ngủ liên tục **chờ người dùng mở khóa** trong background task. Việc đó tiêu tốn tài nguyên, dễ hết thời gian được cấp và không tạo bảo đảm hệ điều hành sẽ duy trì tiến trình.

### 11.2. Background URLSession và file

Apple hỗ trợ background URLSession cho các tác vụ mạng nhất định tiếp tục khi app bị suspend. Với **upload nền cần duy trì ngoài tiến trình**, tài liệu nêu đường **upload from file**; upload tạo từ Data hoặc stream không có cùng bảo đảm khi app đã thoát tiến trình.

Cần đọc kỹ:

- File nguồn phải tồn tại và được phép truy cập theo kiểu transfer.
- Dữ liệu file phải được bảo vệ tương xứng; không hạ class chỉ để tránh lỗi.
- Background transfer có thể được OS trì hoãn hoặc app được khởi chạy lại theo điều kiện.
- Cần dùng session identifier và callback/delegate đúng hướng dẫn để nối lại các tác vụ được OS quản lý.
- Khi callback đến, repository vẫn có thể đang chờ protected data mở lại để cập nhật local state.
- Việc OS đã nhận job **không** đồng nghĩa backend đã xác nhận giao dịch nghiệp vụ.

### 11.3. Chọn trì hoãn thay vì nới quyền

Nếu báo cáo thật sự chứa dữ liệu nhạy cảm và không bắt buộc gửi trước khi user mở khóa, **DEFERRED_UNTIL_UNLOCK** thường là trạng thái nghiệp vụ hợp lý. Khi có quy định SLA chặt, nhóm Product, Backend và Security phải cân nhắc việc đó có khả thi trên iOS và chính sách bảo vệ dữ liệu có cho phép không.

## 12. Phân loại lỗi và giữ trạng thái dữ liệu đúng

| Tình huống | Không nên làm | Hành vi nên thiết kế |
| --- | --- | --- |
| File Complete không đọc được lúc khóa | Xóa file, tạo file rỗng | Giữ dữ liệu; hoãn và thử lại khi được phép |
| Keychain WhenUnlocked không đọc được | Đăng xuất ngay | Phân loại OSStatus; xác định bị khóa hay lỗi khác |
| Keychain item thật sự mất | Retry vô hạn | Yêu cầu xác thực/cấp lại theo chính sách |
| Database không mở được | Coi database hỏng rồi tạo mới | Kiểm tra nguyên nhân, protected state, quyền và file |
| Thiết bị hết dung lượng khi lưu | Báo SavedLocally | Không báo đã lưu; giữ nội dung form nếu có thể |
| Network timeout sau khi server ghi | Tạo yêu cầu khác với requestId mới | Retry cùng idempotency key theo hợp đồng |
| Worker chưa được OS chạy | Báo SYNCED | Giữ PENDING, không suy luận từ thời gian |
| User A đổi sang B | Gửi outbox A bằng token B | Cô lập dữ liệu theo phiên và xác minh trước thao tác |
| Thiết bị mất passcode và key bị xóa | Tự lưu lại token ở vùng không bảo vệ | Yêu cầu khôi phục điều kiện và cấp lại bí mật |

### 12.1. Kiểu kết quả khái niệm

```text
ProtectedReadOutcome
    Available(data)
    DeferredUntilUnlock
    RequiresReauthentication
    NotFound
    StorageFailure(code)

ReportSaveOutcome
    SavedLocally(reportId)
    ValidationFailed(reason)
    TemporarilyUnavailable
    StorageFailure(code)

SyncState
    PENDING
    DEFERRED_LOCKED
    WAITING_FOR_AUTH
    SYNCING
    SYNCED
    CONFLICT
```

Kết quả có cấu trúc cho phép UI phân biệt:

- **“Dữ liệu được bảo vệ. Hãy mở khóa để tiếp tục.”**
- **“Cần đăng nhập lại.”**
- **“Chưa lưu được trên thiết bị.”**
- **“Đã lưu trên thiết bị, đang chờ đồng bộ.”**

Không hiển thị nguyên chuỗi lỗi kỹ thuật/Keychain chứa thông tin nhạy cảm. Ghi log phân loại và mã lỗi an toàn.

### 12.2. Tránh lỗi kiểm tra trước khi sử dụng

```text
if protectedDataAvailable {
    readSensitiveFile()
}
```

Giữa lúc kiểm tra và lệnh đọc, thiết bị có thể chuyển trạng thái khóa. Đây là rủi ro **time-of-check/time-of-use**. Vì vậy luôn **catch lỗi I/O của thao tác thật**, dù đã kiểm tra availability để tối ưu UX.

Một lỗi khác: cùng lúc file đang bị khóa, ứng dụng lại mở lệnh migration; nếu không mở được DB thì tạo file mới. Điều này có thể làm ghi đè state hoặc khiến UI tưởng dữ liệu đã biến mất. Migration chỉ được thực hiện khi store đủ điều kiện và cần kế hoạch rollback.

## 13. Bảo vệ giao diện, bản sao và nhiều tài khoản

Data Protection cho file không bảo vệ toàn bộ trải nghiệm:

- iOS có thể tạo **ảnh xem trước của app** khi chuyển sang app switcher; cần che nội dung nhạy cảm theo chính sách.
- Notification banner không nên chứa dữ liệu khách hàng không cần thiết.
- Screenshot, export file, share sheet và clipboard có thể làm tăng bề mặt dữ liệu.
- Cache/thumbnail phải được đánh giá cùng độ nhạy cảm với dữ liệu gốc.
- Log, analytics và crash reports không được chứa token, nội dung báo cáo hoặc ảnh.
- Khi user A đăng xuất, data và token của A phải được cô lập khỏi phiên B ngay cả khi file chưa thể xóa do protected state.

Nếu file không khả dụng khi khóa nên không xóa được lúc logout, ứng dụng cần **lưu yêu cầu cleanup có tính bền vững**, không tiếp tục cấp quyền cho tài khoản khác hoặc bỏ quên tệp vô thời hạn.

## 14. Case study: báo cáo ngoại tuyến khi người dùng khóa máy

Giả sử một nhân viên lưu **R-101** khi máy đang mở khóa. Báo cáo có nội dung nhạy cảm và ảnh, server chưa xác nhận.

### 14.1. Trình tự lý tưởng

```mermaid
sequenceDiagram
    actor U as Người dùng
    participant UI as Màn hình
    participant Repo as Repository
    participant File as Protected files
    participant DB as Local DB và outbox
    participant Worker as Sync coordinator
    participant Server as Backend

    U->>UI: Nhấn Lưu R-101
    UI->>Repo: save(report)
    Repo->>File: Ghi nội dung/ảnh theo protection
    Repo->>DB: Lưu metadata và lệnh outbox
    Note over Repo,DB: Phải có recovery nếu nhiều file không cùng transaction
    DB-->>Repo: Commit bền vững
    Repo-->>UI: SavedLocally
    UI-->>U: Đã lưu trên thiết bị, chờ đồng bộ

    U->>UI: Khóa màn hình
    Worker->>File: Thử đọc file Complete
    File-->>Worker: Chưa thể truy cập khi khóa
    Worker->>DB: Giữ PENDING/DEFERRED
    Note over UI,File: Người dùng mở khóa
    Worker->>File: Đọc lại khi được phép
    File-->>Worker: Dữ liệu có thể đọc
    Worker->>Server: Gửi cùng requestId
    Server-->>Worker: Xác nhận hợp lệ
    Worker->>DB: Ghi SYNCED
```

**Giới hạn:** Ghi nhiều file cộng một transaction database **không tự trở thành nguyên tử**. Implementation cần có quy trình staging/commit/reconciliation để nếu app bị kết thúc giữa chừng thì có thể khôi phục, xác định chưa lưu hoàn chỉnh và không báo thành công sai.

### 14.2. Bảng trạng thái nghiệp vụ

| State | Điều đã được xác nhận |
| --- | --- |
| **EDITING** | Input chưa được commit local |
| **SAVING** | Đang xử lý ghi dữ liệu |
| **SAVED_LOCALLY** | Phần dữ liệu bắt buộc đã được ghi bền vững |
| **PENDING_SYNC** | Server chưa xác nhận |
| **DEFERRED_LOCKED** | Một dependency file/key bị hạn chế bởi lock state |
| **WAITING_FOR_AUTH** | Thiếu xác thực hợp lệ |
| **SYNCED** | Server đã xác nhận và kết quả đã được ghi nhận |
| **CONFLICT** | Cần giải quyết thay đổi song song |
| **STORAGE_FAILURE** | Lưu local thất bại |

**DEFERRED_LOCKED không phải DATA_LOST.** Khi mở khóa, repo đọc lại file và trạng thái outbox, không tự tạo một bản ghi khác vì trước đó không mở được file.

## 15. Kiểm thử trên thiết bị thật

Simulator có ích cho kiểm thử logic, nhưng các trường hợp passcode, BFU/AFU và Data Protection cần **xác minh bằng thiết bị iOS thật** cùng cấu hình cụ thể.

### 15.1. Ma trận kiểm thử

| Mã | Điều kiện | Bước thử | Kết quả mong đợi |
| --- | --- | --- | --- |
| **DP01** | Máy có passcode đang unlock | Ghi file Complete, xem thuộc tính và đọc | Lưu/đọc được, class đúng |
| **DP02** | File Complete đã đóng | Khóa rồi thử đọc trong tác vụ được OS cho phép | Không coi bị chặn tạm thời là xóa file |
| **DP03** | File AfterFirstUnlock, đã mở khóa đầu | Khóa rồi kiểm tra điều kiện truy cập | Hành vi đúng theo class |
| **DP04** | Reboot, chưa first unlock | Thử tình huống OS thực sự cho chạy | Không dùng dependency chưa khả dụng, giữ PENDING |
| **DP05** | Reboot và first unlock | Khởi động app/tiếp tục công việc | Dữ liệu được khôi phục, không duplicate |
| **DP06** | Keychain WhenUnlocked | Lock/unlock | Phân biệt lỗi truy cập và token đã bị xóa |
| **DP07** | Keychain AfterFirstUnlock | Reboot/BFU/AFU | Hành vi đúng theo accessibility |
| **DP08** | Item WhenPasscodeSetThisDeviceOnly | Gỡ passcode trong môi trường test | Item mất theo hợp đồng, app có re-auth |
| **DP09** | App bị OS kill khi ở nền | Mở lại sau khi có protected data | Local report và outbox vẫn còn |
| **DP10** | Đang ghi khi user khóa | Khóa ở nhiều thời điểm | Không báo đã lưu nếu chưa commit |
| **DP11** | SQLite WAL/cache/thumbnail | Đọc protection của các file thực tế | Không lộ dữ liệu nhạy cảm ở file phụ |
| **DP12** | Background URLSession | Khóa rồi để hệ thống quyết định transfer | Không hứa chạy chính xác; xử lý file quyền đúng |
| **DP13** | OS không cho chạy BGTask | Mở app sau một thời gian | Outbox PENDING vẫn còn |
| **DP14** | Account A → B | Worker A đang chờ | Không gửi báo cáo A dưới token B |
| **DP15** | Dung lượng gần đầy | Ghi báo cáo | Phân biệt lỗi storage với lỗi lock |
| **DP16** | Nâng app / migration schema | Update với dữ liệu cũ | Không tạo DB rỗng và không hạ protection |
| **DP17** | Thiết bị không có passcode | Kiểm tra hành vi thích hợp | Không dùng làm bằng chứng cho máy có passcode |

### 15.2. Kiểm tra race condition

- Thiết bị khóa **giữa** check isProtectedDataAvailable và Data(contentsOf:).
- WillBecomeUnavailable đến lúc database đang ghi.
- Worker lấy token của A, user chuyển sang B trước khi gửi request.
- BGTask kết thúc lúc file vẫn chưa thể mở lại.
- App bị suspend giữa khi ghi ảnh và ghi outbox.
- Lần thử đồng bộ trước đã được server xử lý nhưng response bị mất.

Cần xác định **nguồn chân lý**, ranh giới transaction/recovery, requestId ổn định và cách phân loại lỗi. Không thay một bài test khó bằng sleep cố định hoặc retry vô hạn.

### 15.3. Unit test logic với fake availability

```swift
protocol ProtectedDataProviding {
    var isAvailable: Bool { get }
}

struct FakeProtectedData: ProtectedDataProviding {
    var isAvailable: Bool
}

enum ReadGate: Equatable {
    case ready
    case deferredUntilUnlock
}

func readGate(
    from provider: ProtectedDataProviding
) -> ReadGate {
    provider.isAvailable ? .ready : .deferredUntilUnlock
}

let fake = FakeProtectedData(isAvailable: false)
assert(readGate(from: fake) == .deferredUntilUnlock)
```

Test này chứng minh **logic ứng dụng** khi nhận tín hiệu giả; nó **không chứng minh iOS đã đặt đúng File Protection hay Keychain accessibility**. Cần kết hợp integration/device tests để kiểm tra các thuộc tính và trạng thái thật.

## 16. Sai lầm thường gặp

**1. Không đọc được file là xóa file.** Khi máy khóa, file Complete có thể tạm không khả dụng; không tự xóa hoặc ghi file rỗng.

**2. Dùng scenePhase như cảm biến khóa.** Scene background không có nghĩa màn hình đã khóa; kiểm tra protected data và lỗi I/O đúng chỗ.

**3. Chọn AfterFirstUnlock cho mọi file.** Mức bảo vệ rộng hơn có thể vi phạm policy dữ liệu nhạy cảm.

**4. Lưu token ngoài Keychain vì “background dễ truy cập”.** Đây là vấn đề bảo mật, không phải tối ưu hợp lệ.

**5. Xem mọi OSStatus khác success như token hết hạn.** Cần phân biệt item bị chặn, không tồn tại, lỗi entitlement hoặc userPresence.

**6. Không có kế hoạch sau khi gỡ passcode.** Một số Keychain item phụ thuộc passcode bị xóa theo hợp đồng.

**7. Không tính khả năng chuyển máy với ThisDeviceOnly.** Có thể gây mất khả năng đọc dữ liệu nếu khóa duy nhất không khôi phục được.

**8. Chỉ bảo vệ database chính.** WAL, temp, thumbnail, file staging có thể chứa cùng dữ liệu nhạy cảm.

**9. Dựa vào file handle CompleteUnlessOpen để “giữ khóa mãi”.** Process death có thể làm handle biến mất.

**10. Chỉ nghe notification mà không kiểm tra trạng thái khi I/O.** App có thể bị suspended và không nhận mọi event.

**11. Chỉ check Bool rồi tin rằng read chắc thành công.** Có race giữa check và sử dụng.

**12. Busy-loop chờ unlock trong BGTask.** Không phù hợp giới hạn hệ thống; cần hoãn có state bền vững.

**13. Báo Synced khi mới enqueue worker.** Chỉ có xác nhận backend mới cho phép chuyển trạng thái cuối.

**14. Đăng xuất A khi file bị khóa rồi để B dùng cache/outbox A.** Cần cô lập ngay và cleanup an toàn khi khả dụng.

**15. Debug bằng cách log token hoặc nội dung biên bản.** Làm mất ý nghĩa của chính cơ chế bảo vệ dữ liệu.

## 17. Bài tập thực hành

### 17.1. Đề bài

Ứng dụng **FieldReports** trên iOS có yêu cầu:

- Người dùng lưu báo cáo ngoại tuyến gồm văn bản và ảnh nhạy cảm.
- Báo cáo đã lưu phải tồn tại khi iOS kết thúc app ở nền.
- Có token Keychain cho việc đồng bộ.
- iOS có thể cho một số công việc nền chạy khi thiết bị khóa.
- Khi mở khóa, người dùng cần xem lại bản nháp và trạng thái gửi.
- Khi đổi tài khoản hoặc chuyển sang iPhone mới, phải bảo vệ quyền dữ liệu.

Một đề xuất của lập trình viên:

```text
A. Đặt tất cả file ở lớp none cho dễ đồng bộ.
B. Nếu đọc file lỗi, tạo file rỗng mới.
C. Dùng scenePhase == .active để kết luận mọi token đều truy cập được.
D. Đánh dấu SYNCED ngay khi BGTask đã được enqueue.
E. Dùng ThisDeviceOnly cho khóa duy nhất nhưng không có cơ chế cấp lại.
```

**Nhiệm vụ:**

1. Chỉ ra ít nhất năm lỗi/rủi ro của đề xuất.
2. Lập bảng protection policy cho **nội dung báo cáo, ảnh, outbox metadata và token**, giải thích vì sao.
3. So sánh BFU, unlocked và AFU locked cho hai File Protection class và hai Keychain accessibility phù hợp bạn chọn.
4. Thiết kế trạng thái SavedLocally, PENDING, DEFERRED_LOCKED, WAITING_FOR_AUTH, SYNCED.
5. Viết giả mã cho worker phát hiện file Complete không đọc được khi khóa và xử lý retry.
6. Nêu các trường hợp cần xử lý khi user gỡ passcode hoặc restore sang máy mới.
7. Đề xuất ít nhất bảy ca kiểm thử thiết bị thật, bao gồm reboot, lock/unlock, Keychain, file, BGTask, account và DB migration.
8. Phân tích nguy cơ nếu một tệp staging chứa dữ liệu nhạy cảm nhưng có protection thấp hơn file gốc.

<details>
<summary>Gợi ý tự đối chiếu</summary>

**Sai sót:** A làm giảm bảo vệ mà chưa phân tích rủi ro; B có thể làm mất dữ liệu tạm bị khóa; C nhầm scene lifecycle với protected data/Keychain; D nhầm lập lịch với server acknowledgement; E không có khả năng khôi phục khóa sau khi chuyển máy.

**Policy minh họa:** File/ảnh nhạy cảm có thể dùng Complete và hoãn upload khi khóa. Outbox metadata có mức khác nếu thật sự không tiết lộ thông tin và policy cho phép. Token thường là Keychain WhenUnlocked hoặc AfterFirstUnlock tùy nhu cầu nền được phê duyệt. Không có một cấu hình chung cho mọi app.

**BFU/AFU:** File Complete và Keychain WhenUnlocked cần trạng thái mở khóa tương ứng; AfterFirstUnlock chỉ truy cập sau lần mở khóa đầu sau reboot, rồi có thể truy cập khi khóa lại. Khả dụng dữ liệu không đồng nghĩa OS sẽ cấp thời gian nền.

**Luồng:** Nhấn Lưu → commit local đủ dữ liệu → trả SavedLocally → outbox PENDING. Worker được OS gọi thì kiểm tra dependency; nếu bị khóa thì giữ DEFERRED/PENDING; sau khi unlock lại có thể tiếp tục. Chỉ báo SYNCED sau xác nhận server và cập nhật local.

**Passcode và chuyển máy:** Item WhenPasscodeSetThisDeviceOnly có thể bị xóa khi gỡ passcode; cần xác thực/cấp lại theo chính sách. Item ThisDeviceOnly không chuyển sang thiết bị mới; dữ liệu không thể giải mã nếu phụ thuộc vào khóa duy nhất không có phương án phục hồi.

**Thiết bị thật:** Có passcode, reboot BFU, AFU rồi khóa, mở khóa lại, file Complete, Keychain accessibility, process death, OS không cho worker chạy, account A/B, WAL/cache protection và migration dữ liệu.

</details>

## 18. Checklist triển khai

- [ ] Đã phân loại dữ liệu theo độ nhạy cảm và nhu cầu truy cập lúc khóa.
- [ ] Phân biệt **BFU, AFU locked và unlocked**.
- [ ] Biết khác biệt **FileProtectionType** và **kSecAttrAccessible**.
- [ ] Đã xác định policy cho token, khóa và file; không tự hạ bảo vệ vì muốn chạy nền.
- [ ] File nhạy cảm có class đúng **từ lúc tạo** và đã được kiểm tra thuộc tính thực tế.
- [ ] ThisDeviceOnly có kế hoạch khôi phục phù hợp khi user chuyển máy.
- [ ] WhenPasscodeSetThisDeviceOnly có xử lý khi passcode bị gỡ.
- [ ] App quan sát protected data nhưng **vẫn catch lỗi I/O tại điểm đọc/ghi**.
- [ ] Có xử lý nhả/mở lại file handle, database và subscription khi trạng thái đổi.
- [ ] Không xem scenePhase là trạng thái khóa dữ liệu.
- [ ] DB, WAL, journal, cache, thumbnail, export và staging được rà soát.
- [ ] Outbox bền vững, có trạng thái DEFERRED, không busy-loop chờ unlock.
- [ ] BackgroundTasks/URLSession được dùng đúng phạm vi và không hứa chạy đúng giờ.
- [ ] Chỉ báo SavedLocally sau ghi thành công và SYNCED sau backend xác nhận.
- [ ] Retry lệnh ghi có requestId/idempotency phù hợp.
- [ ] Đổi tài khoản không lộ cache, file hoặc token phiên cũ.
- [ ] Log/notification/pasteboard không rò nội dung riêng tư.
- [ ] Kiểm thử trên thiết bị thật có passcode, gồm reboot BFU/AFU và trạng thái khóa.
- [ ] Test lỗi storage, Keychain, process death, background, migration và chuyển tài khoản.

## Tài liệu tham khảo chính thức

1. [Apple Developer — FileProtectionType](https://developer.apple.com/documentation/foundation/fileprotectiontype).
2. [Apple Developer — Complete File Protection](https://developer.apple.com/documentation/foundation/fileprotectiontype/complete).
3. [Apple Developer — Complete Unless Open](https://developer.apple.com/documentation/foundation/fileprotectiontype/completeunlessopen).
4. [Apple Developer — Complete Until First User Authentication](https://developer.apple.com/documentation/foundation/fileprotectiontype/completeuntilfirstuserauthentication).
5. [Apple Developer — Data/NSData WritingOptions](https://developer.apple.com/documentation/foundation/nsdata/writingoptions).
6. [Apple Developer — Encrypting Your App's Files](https://developer.apple.com/documentation/uikit/encrypting-your-app-s-files).
7. [Apple Developer — UIApplication.isProtectedDataAvailable](https://developer.apple.com/documentation/uikit/uiapplication/isprotecteddataavailable).
8. [Apple Developer — protectedDataWillBecomeUnavailableNotification](https://developer.apple.com/documentation/uikit/uiapplication/protecteddatawillbecomeunavailablenotification).
9. [Apple Developer — protectedDataDidBecomeAvailableNotification](https://developer.apple.com/documentation/uikit/uiapplication/protecteddatadidbecomeavailablenotification).
10. [Apple Developer — Restricting keychain item accessibility](https://developer.apple.com/documentation/security/restricting-keychain-item-accessibility).
11. [Apple Developer — Keychain item attribute keys and values](https://developer.apple.com/documentation/security/item-attribute-keys-and-values).
12. [Apple Developer — WhenPasscodeSetThisDeviceOnly](https://developer.apple.com/documentation/security/ksecattraccessiblewhenpasscodesetthisdeviceonly).
13. [Apple Developer — AfterFirstUnlockThisDeviceOnly](https://developer.apple.com/documentation/security/ksecattraccessibleafterfirstunlockthisdeviceonly).
14. [Apple Developer — Accessing Keychain Items with Face ID or Touch ID](https://developer.apple.com/documentation/localauthentication/accessing-keychain-items-with-face-id-or-touch-id).
15. [Apple Developer — BackgroundTasks](https://developer.apple.com/documentation/backgroundtasks).
16. [Apple Developer — Downloading Files in the Background](https://developer.apple.com/documentation/foundation/downloading-files-in-the-background).
17. [Apple Developer — URLSessionConfiguration](https://developer.apple.com/documentation/foundation/urlsessionconfiguration).

**Ghi nhớ:** iPhone/iPad đang khóa có thể khiến **dữ liệu được bảo vệ tạm thời không khả dụng**, nhưng đó không phải bằng chứng dữ liệu đã mất. Muốn xử lý đúng, hãy chọn mức File Protection/Keychain theo rủi ro, xây trạng thái deferred có thể phục hồi, giữ outbox an toàn và chỉ báo thành công khi thao tác thực sự được xác nhận.
