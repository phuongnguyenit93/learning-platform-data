# Thiết kế liên lạc giữa ứng dụng chính với extension

Một ứng dụng iOS có thể cung cấp chức năng ở những nơi khác ngoài màn hình chính: nhận dữ liệu từ **Share Sheet**, hiển thị thông tin trên **Widget**, xử lý nội dung thông báo đến, thực hiện một tác vụ nhanh qua **App Intents** hoặc cung cấp bàn phím tùy chỉnh. Những khả năng đó thường được đóng gói thành **app extension**. Điều dễ nhầm là extension không phải một màn hình con hay một object chạy bên trong tiến trình của ứng dụng chính. Extension có vòng đời, phạm vi quyền và hạn mức tài nguyên riêng; nhiều lúc nó được khởi chạy khi ứng dụng chính đang tắt.

Ví dụ, nhân viên bảo trì nhìn thấy hướng dẫn trên Safari và chọn **Chia sẻ → Lưu vào ứng dụng Phiếu hiện trường**. Share extension nhận liên kết, hiển thị xác nhận đã lưu và kết thúc. Ứng dụng chính cần đọc lại được dữ liệu đó khi người dùng mở app, kể cả nếu thiết bị mất mạng trong lúc chia sẻ. Gọi trực tiếp một hàm trong ViewModel của ứng dụng chính từ extension không giải quyết được yêu cầu này: hai thành phần không có chung bộ nhớ hay bảo đảm chạy đồng thời.

Bài thuộc chương **Nền tảng iOS** của module **MOBILE_APPLICATION_DEVELOPMENT**, tập trung vào thiết kế, kiểm thử và phát hành Android/iOS bằng SDK gốc; trong đó có vòng đời ứng dụng, quyền truy cập, lưu trữ ngoại tuyến, tác vụ nền và lựa chọn đa nền tảng. Trọng tâm của bài là thiết kế **hợp đồng dữ liệu và kênh trao đổi** giữa ứng dụng chính với extension iOS sao cho an toàn, có thể khôi phục và kiểm thử được.

> **Phạm vi:** API extension, entitlement và những extension point được iOS cho phép khác nhau theo loại extension và phiên bản hệ điều hành. Các ví dụ bên dưới là cấu trúc học tập; trước khi tích hợp sản phẩm cần xác minh capability, entitlement, deployment target và chính sách extension point theo SDK/Xcode thực tế.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích ranh giới tiến trình và vòng đời của **containing app**, **extension** và **host app**.
2. Chọn kênh trao đổi phù hợp cho dữ liệu nhỏ, tệp lớn, thông tin đăng nhập, yêu cầu hành động và cập nhật widget.
3. Cấu hình **App Groups** đúng cho nhiều target, sử dụng **shared container** và **UserDefaults(suiteName:)** mà không nhầm với kho dữ liệu riêng của từng tiến trình.
4. Thiết kế một luồng **Share Extension → shared inbox → ứng dụng chính** với bản ghi có ID, phiên bản schema, ghi bền vững, nhập dữ liệu idempotent và xử lý lỗi.
5. Phân biệt **NSExtensionContext/NSItemProvider**, **Keychain access groups**, **WidgetKit**, URL/deep link và các tín hiệu thay đổi dữ liệu.
6. Đánh giá race condition, quyền riêng tư, vòng đời bị kết thúc, dữ liệu ngoài ý muốn và các giới hạn của tác vụ nền.
7. Viết ma trận kiểm thử để xác minh hệ thống hoạt động khi ứng dụng chính không chạy và khi extension bị kết thúc bất ngờ.

## 2. Ba thành phần: containing app, host app và extension

Một extension được đóng gói cùng ứng dụng phân phối, nhưng có thể được hệ thống đưa vào một ngữ cảnh khác để thực hiện công việc cụ thể.

| Thành phần | Vai trò | Ví dụ |
|---|---|---|
| **Containing app** | Ứng dụng chính chứa extension trong gói phát hành, cung cấp UI và chức năng đầy đủ | Ứng dụng Phiếu hiện trường |
| **App extension** | Thành phần có extension point riêng, được khởi chạy để làm một nhiệm vụ giới hạn | Share extension nhận ảnh và URL |
| **Host app** | Ứng dụng/bối cảnh kích hoạt và cung cấp dữ liệu đầu vào cho extension theo extension point | Safari/Photos hoặc bối cảnh hệ thống mở Share Sheet |

Cần đặc biệt phân biệt **host app** với **containing app**. Khi một người chia sẻ từ Safari vào Share Extension của ứng dụng Phiếu hiện trường, **Safari là host** theo ngữ cảnh chia sẻ; ứng dụng Phiếu hiện trường là **containing app**. Không thể mặc nhiên giả định app Phiếu hiện trường cũng đang chạy.

### 2.1. Không dùng chung tiến trình, vùng nhớ hay vòng đời

Những giả định sai thường gặp:

- “Extension có thể gọi trực tiếp singleton của main app” — sai về ranh giới tiến trình. Hai bên có thể dùng chung **mã nguồn/framework** nhưng không có cùng instance trong bộ nhớ.
- “Nếu extension nhận dữ liệu thì containing app sẽ được mở ngay” — không có bảo đảm như vậy; khả năng mở app còn tùy extension point và tương tác được cho phép.
- “Khi main app đóng, extension cũng không chạy được” — sai; nhiều extension được hệ thống/host khởi chạy độc lập.
- “Đang viết một tệp trong extension thì có thể chờ vô hạn” — sai; extension có giới hạn thời gian, bộ nhớ và bị hệ thống thu hồi.
- “Ứng dụng chính luôn nhận được event khi extension thay đổi dữ liệu” — không thể dựa vào một thông báo thời gian thực như cơ chế bảo đảm.

Extension có container, sandbox và quyền của riêng mình. Để chia sẻ dữ liệu với containing app, cần dùng các cơ chế iOS cho phép, thiết kế giao thức trao đổi và xử lý trường hợp hai tiến trình không có mặt cùng lúc.

### 2.2. Một số loại extension có mục đích khác nhau

| Loại | Công việc chính | Trao đổi dữ liệu thường gặp |
|---|---|---|
| **Share Extension** | Nhận văn bản, URL, ảnh hoặc tài liệu qua Share Sheet | Dữ liệu qua NSExtensionContext/NSItemProvider; lưu vào App Group nếu cần main app xử lý sau |
| **Action Extension** | Cung cấp thao tác giới hạn trên nội dung do host truyền | Đầu vào/đầu ra qua extension context, có thể dùng kho chung cho công việc tiếp nối |
| **Widget Extension** | Cung cấp timeline/UI tóm tắt ngoài app | Đọc snapshot nhẹ trong App Group hoặc nguồn dữ liệu phù hợp; WidgetKit quản lý thời điểm cập nhật |
| **Notification Service Extension** | Có cơ hội chỉnh sửa nội dung thông báo remote đủ điều kiện trước khi hiển thị | Đầu vào là notification request; thông tin chung có thể ghi App Group theo nhu cầu, nhưng không được phụ thuộc main app |
| **Notification Content Extension** | Hiển thị giao diện nội dung thông báo theo loại cho phép | Dựa trên notification và dữ liệu đã có, theo lifecycle của extension |
| **Custom Keyboard Extension** | Cung cấp bàn phím tùy chỉnh theo chính sách iOS | Có giới hạn đặc thù về quyền và truy cập; không nên giả định có thể truy cập dữ liệu nhạy cảm như app chính |
| **App Intents-related extension** | Thực hiện tác vụ được hệ thống cung cấp qua App Intents ở bối cảnh cho phép | Hợp đồng intent/result; khi cần chia sẻ state có thể dùng App Group theo thiết kế |

Các loại trên chỉ để định vị; mỗi extension point có yêu cầu về API, cấu hình, memory và quyền riêng. Không nên lấy cách khởi chạy hoặc giao diện của Share Extension áp nguyên xi sang Widget hoặc Notification Service Extension.

## 3. Chọn kênh trao đổi theo loại dữ liệu và độ tin cậy

Không tồn tại một “API gửi message sang app chính” chung cho mọi loại extension iOS. Thiết kế đúng bắt đầu từ **bản chất dữ liệu** và **kết quả nghiệp vụ**.

| Cơ chế | Thích hợp với | Hạn chế và lưu ý |
|---|---|---|
| **NSExtensionContext + NSItemProvider** | Nhận/trả dữ liệu qua hợp đồng với host của extension | Chủ yếu phục vụ quan hệ host ↔ extension, **không phải** kênh RPC chung tới containing app |
| **App Group shared container** | Tệp, cơ sở dữ liệu/snapshot, outbox/inbox giữa app và extension cùng nhóm | Tự bảo đảm giao thức ghi/đọc, đồng bộ, schema, file protection và dọn dẹp |
| **UserDefaults(suiteName:) của App Group** | Cài đặt nhỏ, cờ trạng thái, số đếm hoặc snapshot đơn giản | Không phải hàng đợi thông điệp giao dịch, không có transaction xuyên key và không bảo đảm thông báo ngay |
| **Shared Keychain access group** | Một số credential/token mà các target thực sự cần truy cập | Quyền riêng với Keychain entitlement; không mặc định được cấp chỉ vì có App Group |
| **WidgetKit timeline/reload request** | Cập nhật giao diện widget khi có state mới | Hệ thống quyết định lịch thực hiện, có thể trì hoãn/throttle; không phải callback thời gian thực |
| **URL scheme / Universal Link** | Điều hướng mở ứng dụng theo luồng tương tác được hệ thống cho phép | Chịu hạn chế extension point, chính sách mở URL và trạng thái đăng nhập; không là cách đảm bảo đánh thức app trong nền |
| **Server / push / đồng bộ mạng** | Dữ liệu cần chia sẻ giữa thiết bị hoặc cần xử lý phía server | Mạng có thể không sẵn, cần xác thực, retry, idempotency và tuân thủ quyền riêng tư |
| **Darwin notification / tín hiệu hệ thống thích hợp** | *Gợi ý* cho tiến trình đang hoạt động biết có thể có thay đổi | Tín hiệu không mang payload nghiệp vụ và không bền vững; tiến trình bị treo/tắt có thể bỏ lỡ |

Một nguyên tắc quan trọng: **dữ liệu và tín hiệu là hai thứ khác nhau**. Với dữ liệu cần giữ lại, hãy ghi bền vững trước; nếu gửi tín hiệu, chỉ xem đó là cơ hội kiểm tra lại dữ liệu. Khi app mở hoặc active trở lại, nó phải tự quét trạng thái tồn đọng ngay cả khi chưa từng nhận tín hiệu.

## 4. Thiết kế hợp đồng dữ liệu trước khi viết mã

Trước khi chọn App Group hoặc WidgetKit, hãy trả lời:

1. **Ai tạo dữ liệu?** Extension, main app hay host?
2. **Ai là bên xử lý cuối cùng?** Main app, extension, server hay hệ thống?
3. **Dữ liệu lớn cỡ nào?** Cờ đơn giản, văn bản ngắn, ảnh hoặc tệp hàng trăm MB?
4. **Có cần giữ qua crash/tắt app?** Nếu có, trao đổi bằng biến trong RAM không đáp ứng.
5. **Có thể có hai tiến trình cùng ghi không?** Nếu có, phải thiết kế đồng bộ và chiến lược xử lý xung đột.
6. **Phải xử lý một lần hay có thể thử lại?** Với import, cần cơ chế **idempotency** vì không thể dễ dàng bảo đảm exactly-once khi nhiều tiến trình có thể chết.
7. **Schema có thay đổi giữa phiên bản không?** App và extension thường được đóng gói cùng bản phát hành, nhưng dữ liệu lưu lại từ bản cũ có thể tồn tại khi nâng cấp.
8. **Ai được phép đọc dữ liệu?** Xét quyền truy cập, dữ liệu nhạy cảm, thiết bị khóa và việc đăng xuất.

Một hợp đồng chia sẻ có thể chứa:

~~~text
schemaVersion     : phiên bản định dạng bản ghi
id                : định danh ổn định của yêu cầu
createdAt         : thời điểm tạo
source            : loại nguồn, ví dụ shareExtension
kind              : text / url / imageReference
payload           : dữ liệu nhỏ hoặc đường tham chiếu tệp an toàn
processingState   : pending / imported / needsAttention
~~~

Không nên dùng một string duy nhất tên **message** để vừa biểu diễn nội dung, vừa đánh dấu đã xử lý, vừa xác định thành công. Phân biệt **trạng thái truyền dữ liệu sang kho chung** với **trạng thái xử lý nghiệp vụ**.

### 4.1. Luồng mẫu: Share Extension nhập ghi chú vào main app

~~~mermaid
sequenceDiagram
    participant U as Người dùng
    participant H as Host (Safari)
    participant X as Share Extension
    participant G as App Group shared container
    participant A as Ứng dụng chính
    participant D as Kho dữ liệu nghiệp vụ
    U->>H: Chọn Chia sẻ
    H->>X: NSExtensionContext + item provider
    X->>X: Xác thực kiểu, độ dài và nội dung
    X->>G: Ghi file inbox theo ID (atomic)
    G-->>X: Ghi thành công
    X-->>H: Complete request / kết thúc
    Note over A,G: App có thể chưa được khởi chạy
    U->>A: Mở ứng dụng vào lúc khác
    A->>G: Quét inbox
    G-->>A: Các bản ghi pending
    A->>D: Import idempotent và commit
    D-->>A: Thành công
    A->>G: Dọn bản ghi đã xử lý
    A-->>U: Hiển thị ghi chú mới
~~~

**Điểm bảo đảm quan trọng:** extension chỉ được báo **“Đã lưu để nhập vào ứng dụng”** sau khi ghi bền vững thành công, không nên hiển thị **“Đã đồng bộ lên server”** nếu chưa có xác nhận. Main app có thể đến sau để xử lý dữ liệu.

## 5. App Groups: chia sẻ vùng lưu trữ giữa các target

**App Groups** là capability/entitlement cho phép các target đủ điều kiện của cùng nhóm truy cập vùng dữ liệu chung, thay vì chỉ container riêng của từng app/extension.

### 5.1. Cấu hình ở Xcode

Với dự án có target **FieldNotesApp** và **FieldNotesShareExtension**, các bước khái quát:

1. Bật **Signing & Capabilities → App Groups** cho **target ứng dụng chính**.
2. Bật **App Groups** cho **target extension** tương ứng.
3. Cấu hình **cùng một App Group identifier**, ví dụ **group.com.example.fieldnotes**, với tài khoản/team và provisioning profile tương thích.
4. Kiểm tra entitlement được ký vào từng target cuối cùng; app và extension phải có quyền phù hợp.
5. Thử trên build thật (đặc biệt bản ký phân phối) vì entitlement không chỉ là chuỗi ghi trong source.

Group ID ở ví dụ chỉ minh họa, không phải identifier đã được đăng ký. Một target thiếu entitlement, dùng sai group hoặc ký sai cấu hình có thể không truy cập được vùng chung.

### 5.2. Lấy đường dẫn container chung

~~~swift
import Foundation

enum GroupStorageError: Error {
    case containerUnavailable
}

enum GroupStorage {
    static let groupID = "group.com.example.fieldnotes"

    static func rootURL() throws -> URL {
        guard let url = FileManager.default.containerURL(
            forSecurityApplicationGroupIdentifier: groupID
        ) else {
            throw GroupStorageError.containerUnavailable
        }

        return url
    }
}
~~~

Hàm **containerURL(forSecurityApplicationGroupIdentifier:)** trả về đường dẫn đến vùng chia sẻ khi target được quyền truy cập. Đừng tự ghép đường dẫn sandbox dựa trên thư mục Documents của app chính: sandbox path có thể thay đổi giữa lần cài/bản build, và extension không tự có quyền truy cập vào container riêng của containing app.

### 5.3. App Group không tự làm dữ liệu nhất quán

Có shared container không có nghĩa:

- Hai tiến trình dùng chung một đối tượng Swift trong bộ nhớ.
- Mọi thao tác ghi/đọc file được tuần tự hóa tự động theo ý muốn nghiệp vụ.
- Cập nhật một tệp làm main app chạy ngay.
- Một transaction trải qua nhiều file được commit cùng lúc.
- App tự động nhận thông báo thay đổi mọi key trong UserDefaults.
- Mọi loại extension đều được truy cập mọi dữ liệu trong mọi hoàn cảnh.

**App Group giải quyết quyền truy cập chung; protocol xử lý dữ liệu và concurrency là trách nhiệm của ứng dụng.**

## 6. Shared UserDefaults: trạng thái nhỏ, không phải hộp thư giao dịch

Dùng suite của App Group khi cần chia sẻ một vài cài đặt hoặc snapshot nhỏ:

~~~swift
import Foundation

enum SharedPreferences {
    static let groupID = "group.com.example.fieldnotes"
    static let pendingCountKey = "pendingDraftCount"

    static func writePendingCount(_ count: Int) {
        let defaults = UserDefaults(suiteName: groupID)
        defaults?.set(max(0, count), forKey: pendingCountKey)
    }

    static func readPendingCount() -> Int {
        let defaults = UserDefaults(suiteName: groupID)
        return defaults?.integer(forKey: pendingCountKey) ?? 0
    }
}
~~~

Ví dụ sử dụng:

- Ứng dụng chính ghi số phiếu đang chờ đồng bộ.
- Widget đọc số lượng để hiển thị tóm tắt.
- Khi app cập nhật số lượng, có thể đề nghị WidgetKit tải lại timeline theo chính sách cho phép.

Nhưng có ba giới hạn cần nhớ:

1. **Nhiều key không tạo thành một transaction.** Nếu viết pendingCount rồi mới viết lastSyncAt, extension có thể nhìn thấy trạng thái chưa đồng bộ của hai giá trị.
2. **Không dùng một cờ Boolean làm inbox duy nhất** để gửi nhiều yêu cầu từ Share Extension. Hai lần chia sẻ gần nhau có thể ghi đè và mất sự kiện.
3. **Không xem UserDefaults là dữ liệu nhạy cảm được bảo vệ như Keychain.** Chỉ lưu thông tin phù hợp với chính sách dữ liệu, không đặt token hoặc bí mật dài hạn tại đây chỉ vì nó dễ truy cập.

Với nhiều giá trị cần nhất quán, một snapshot mã hóa thành một bản ghi có version có thể dễ quản lý hơn; với công việc có yêu cầu mất dữ liệu bằng không, dùng một cấu trúc lưu trữ bền vững và giao thức nhập có xác nhận.

### 6.1. Dùng snapshot thay vì ghi nhiều key không nhất quán

Ví dụ ý tưởng:

~~~text
WidgetSnapshot {
  schemaVersion: 1
  pendingCount: 8
  lastUpdatedAt: 2026-01-01T10:00:00Z
}
~~~

Nếu snapshot được lưu bằng một file JSON nhỏ và thay thế nguyên tử, widget không nhìn thấy nửa đầu/nửa sau của nội dung file. Tuy nhiên, **atomic replacement không biến nhiều thao tác nghiệp vụ thành transaction** và phải có quy tắc xử lý khi file không tồn tại hoặc hỏng.

## 7. Hàng đợi file trong App Group: giao tiếp bền vững, có thể thử lại

Khi Share Extension nhận một văn bản và main app cần xử lý lúc người dùng mở sau đó, mô hình **inbox mỗi yêu cầu một file** dễ kiểm soát hơn một file duy nhất liên tục bị ghi đè.

### 7.1. Hợp đồng bản ghi dùng chung

Đoạn Swift dưới đây có thể được đưa vào **mã nguồn chia sẻ cho cả hai target** hoặc một framework/package dùng chung và được cấu hình an toàn cho extension:

~~~swift
import Foundation

struct IncomingNote: Codable, Identifiable {
    let id: UUID
    let schemaVersion: Int
    let text: String
    let createdAt: Date
}
~~~

Đây là mô hình **dữ liệu** dùng chung, không phải một object dùng chung tiến trình. Khi main app và extension liên kết cùng file Swift, mỗi tiến trình vẫn giải mã ra object của riêng mình.

### 7.2. Viết file từ extension

~~~swift
import Foundation

enum SharedInbox {
    static let groupID = "group.com.example.fieldnotes"

    static func inboxURL() throws -> URL {
        guard let root = FileManager.default.containerURL(
            forSecurityApplicationGroupIdentifier: groupID
        ) else {
            throw GroupStorageError.containerUnavailable
        }

        let inbox = root.appendingPathComponent(
            "inbox",
            isDirectory: true
        )

        try FileManager.default.createDirectory(
            at: inbox,
            withIntermediateDirectories: true
        )
        return inbox
    }

    static func enqueue(text: String) throws -> UUID {
        let note = IncomingNote(
            id: UUID(),
            schemaVersion: 1,
            text: text,
            createdAt: Date()
        )

        let destination = try inboxURL()
            .appendingPathComponent(note.id.uuidString)
            .appendingPathExtension("json")

        let data = try JSONEncoder().encode(note)
        try data.write(to: destination, options: .atomic)
        return note.id
    }

    static func pendingFiles() throws -> [URL] {
        let contents = try FileManager.default.contentsOfDirectory(
            at: inboxURL(),
            includingPropertiesForKeys: nil
        )
        return contents.filter { $0.pathExtension == "json" }
    }
}
~~~

Ví dụ này giả định **GroupStorageError** và **IncomingNote** nằm trong mã chia sẻ như ở trên, hai target đã được cấp entitlement đúng và văn bản đã được kiểm tra trước khi gọi **enqueue**. Nó chỉ mô tả **một yêu cầu bằng một file UUID**, không phải toàn bộ implementation production.

**Vì sao dùng UUID cho từng file?** Hai lần chia sẻ gần nhau không cùng ghi đè một tên file, giảm khả năng mất sự kiện khi extension và main app hoạt động song song.

**Vì sao dùng ghi atomic?** Với một tệp, tùy cơ chế tệp và lỗi ghi, tùy chọn này giúp tránh để người đọc thấy một file JSON nửa chừng được ghi. Tuy nhiên, nó **không** là khóa liên tiến trình, không bảo đảm xử lý đúng khi hai bên cùng sửa một file, và không tạo transaction cùng lúc với database.

### 7.3. Nhập dữ liệu ở app chính theo cách idempotent

Luồng nhập gợi ý (giả mã):

~~~text
Khi app khởi động hoặc trở lại foreground:
  lấy danh sách file trong shared inbox

  với mỗi file:
    thử đọc + giải mã thành IncomingNote
    kiểm tra schemaVersion, ID, kích thước và dữ liệu
    trong transaction ở database của ứng dụng:
      nếu ID chưa được import:
        thêm ghi chú với sourceID = ID
      nếu ID đã tồn tại:
        không thêm trùng
      commit
    chỉ sau khi commit thành công:
      xóa file inbox tương ứng

  nếu giải mã hoặc import lỗi:
    giữ file để retry hoặc chuyển sang khu vực quarantine
    ghi log an toàn, không chứa nội dung nhạy cảm
~~~

Một idempotency key ổn định (ở đây là **IncomingNote.id**) được lưu cùng bản ghi nhập để ngăn tạo trùng. Nếu app **commit xong nhưng bị kết thúc trước khi xóa file**, lần mở tiếp theo gặp lại file cũ; thao tác import theo ID phải không tạo thêm ghi chú trùng. Đây là mô hình **at-least-once delivery + idempotent processing**, không cần giả định exactly-once trên nhiều tiến trình.

### 7.4. Những trường hợp thực tế phải xử lý thêm

- **Ghi file thất bại:** hết dung lượng, entitlement sai, thiết bị bị khóa với file protection không phù hợp.
- **Hai yêu cầu đến gần nhau:** tên UUID riêng, kiểm tra thứ tự chỉ khi nghiệp vụ thực sự yêu cầu thứ tự.
- **File chưa xuất hiện trong lần quét đầu:** app phải quét lại ở mốc lifecycle/notification thích hợp.
- **File hỏng hoặc schema không hỗ trợ:** không để một file lỗi chặn tất cả file khác; lưu lại để chẩn đoán hoặc quarantine.
- **Có nhiều tiến trình cùng nhập:** tránh cả app và một extension khác cùng xóa/nhập một file; dùng một bên sở hữu import, idempotency và cơ chế điều phối phù hợp.
- **Ảnh và video lớn:** không dùng JSON chứa base64 nhiều MB; lưu tệp payload riêng trong container chung và bản ghi metadata tham chiếu tới tệp ấy.
- **Không xóa dữ liệu người dùng sau khi chuyển vào server chưa xác nhận:** phân biệt việc import vào database cục bộ với đồng bộ mạng tiếp theo.

## 8. Đồng bộ khi có nhiều tiến trình: race condition và tính nhất quán

### 8.1. Một file chung có thể bị ghi đè thế nào?

Giả sử main app và extension đều ghi file **status.json**:

~~~text
Thời điểm  App chính                       Extension
---------  ------------------------------  ---------------------------
T1         Đọc pendingCount = 4
T2                                         Đọc pendingCount = 4
T3         Tăng thành 5 rồi ghi
T4                                         Tăng thành 5 rồi ghi
Kết quả    pendingCount = 5, nhưng đã có hai sự kiện mới
~~~

Dù từng lượt ghi file đều atomic, kết quả vẫn mất cập nhật. Đây là lỗi **read-modify-write race**, không thể sửa chỉ bằng write(options: .atomic).

### 8.2. Chiến lược giảm xung đột

1. **Một chủ sở hữu ghi chính:** cho main app là nơi chuyển dữ liệu vào database nghiệp vụ; extension chỉ thêm item vào inbox.
2. **Immutable messages:** mỗi yêu cầu là một file riêng; không cùng sửa một bản ghi.
3. **Idempotent import:** dedupe theo ID khi nhập và sau crash.
4. **Snapshot đọc:** nếu Widget chỉ đọc số lượng, main app xuất snapshot thay vì widget và app cùng cập nhật counters.
5. **Ghi phối hợp khi cần:** với nhiều tiến trình thao tác lên cùng file, đánh giá **NSFileCoordinator/NSFilePresenter** hoặc cơ chế khóa/transaction thực sự phù hợp; không tự chế khóa file bằng biến trong một process.
6. **Database có nhiều tiến trình:** xác định công nghệ, chế độ locking/transaction, journal/WAL, lifecycle và hướng dẫn tương thích; Core Data/SQLite/SwiftData không tự loại bỏ mọi race khi nhiều tiến trình dùng cùng store.
7. **Schema version và migration:** không xoá file cũ chỉ vì bản app mới chưa giải mã được.

Một actor trong Swift giúp tuần tự truy cập **trong ranh giới actor/process tương ứng**, không tạo khóa dùng chung giữa app và extension. Một Combine publisher/NotificationCenter.default ở tiến trình A cũng không tự thông báo cho tiến trình B.

### 8.3. Khi nào cần NSFileCoordinator?

Nếu ứng dụng và extension cùng đọc/ghi một tệp (đặc biệt tài liệu hoặc tệp do document-based workflow quản lý), cơ chế phối hợp truy cập file có thể giúp các tiến trình tránh sửa/đọc cùng lúc theo cách không tương thích. Nhưng nó **không tự quyết định ai thắng khi nội dung xung đột**; vẫn cần hợp đồng nghiệp vụ.

Với mô hình inbox “mỗi yêu cầu một file mới + import một chiều”, thiết kế theo single-writer per message và atomic file replacement giúp giảm nhiều trường hợp cạnh tranh. Nếu thực tế có nhiều bên sửa/xóa một file, phải bổ sung phương án đồng bộ thích hợp, không dựa vào ví dụ tối giản trên.

## 9. Lấy nội dung từ host: NSExtensionContext và NSItemProvider

App Group phục vụ việc trao đổi với containing app. Còn dữ liệu **host đưa vào extension** đi qua giao thức khác.

### 9.1. Share Extension nhận dữ liệu như thế nào?

Trong ngữ cảnh Share Extension:

- **NSExtensionContext** đại diện cho context của phiên extension và cung cấp **inputItems**.
- Mỗi **NSExtensionItem** có thể chứa một hoặc nhiều **NSItemProvider**.
- **NSItemProvider** cung cấp dữ liệu theo kiểu được biểu diễn bằng identifier phù hợp với hệ thống **Uniform Type Identifiers (UTType)**.
- Dữ liệu có thể được tải **bất đồng bộ**; kết quả có thể là văn bản, URL, ảnh hoặc URL tệp tạm tùy representation và API.
- Khi đã xử lý hoặc lưu an toàn, extension dùng cơ chế hoàn tất/huỷ request theo hợp đồng với host.

Sơ đồ luồng:

~~~text
Safari / Photos / Files (host)
         |
         | NSExtensionContext.inputItems
         v
NSExtensionItem -> NSItemProvider
         |
         | load item / file representation theo UTType
         v
Extension kiểm tra kiểu + kích thước + nội dung
         |
         v
Copy vào App Group (nếu cần xử lý sau)
         |
         v
completeRequest theo quy tắc extension
~~~

**Tuyệt đối không giữ đường dẫn tệp tạm do item provider cung cấp** làm reference lâu dài nếu API chỉ bảo đảm tệp có hiệu lực trong callback hoặc phiên extension. Nếu cần dữ liệu sau khi extension kết thúc, hãy **copy dữ liệu vào shared container** trước khi thông báo đã nhận; bảo vệ việc copy và xử lý lỗi đầy đủ.

### 9.2. Hợp đồng dữ liệu từ ngoài ứng dụng là dữ liệu không tin cậy

Ngay cả khi được gọi từ một ứng dụng host hợp lệ, dữ liệu share vẫn do nguồn bên ngoài kiểm soát. Thiết kế cần:

- Chỉ chấp nhận các **UTType** mà sản phẩm thực sự hỗ trợ.
- Đặt giới hạn kích thước và số lượng item; với file lớn dùng streaming/copy thay vì nạp toàn bộ vào RAM.
- Kiểm tra lại nội dung thực tế; đuôi tên file không đủ chứng minh MIME/UTType hoặc nội dung hợp lệ.
- Không tin tưởng URL được chia sẻ như nguồn an toàn để tải hoặc thực thi nội dung.
- Không dùng đường dẫn do host cung cấp để ghi tệp tùy ý trong app.
- Tránh log hoặc hiển thị dữ liệu nhạy cảm từ nội dung chia sẻ khi chưa có cơ sở quyền riêng tư.

Ví dụ nếu ứng dụng chỉ nhận URL và text, Share Extension nên từ chối hoặc giải thích khi host chỉ cung cấp một file không thuộc kiểu đã khai báo. Cần tránh silently drop: người dùng cần biết liệu nội dung đã được nhận an toàn hay không.

### 9.3. Hoàn tất request đúng thời điểm

Đối với quy trình yêu cầu lưu bền vững:

1. Nhận item và hoàn thành thao tác tải dữ liệu hợp lệ.
2. Kiểm tra nội dung và giới hạn.
3. Ghi dữ liệu cần giữ vào shared container.
4. Xác nhận kết quả ghi thành công.
5. Sau đó mới hiển thị thông báo phù hợp và **completeRequest**.

Nếu bước 3 thất bại, extension không nên báo “Đã nhập vào ứng dụng”. Có thể cho người dùng thử lại hoặc thông báo lỗi theo UI/extension point; đừng chỉ complete rồi hy vọng main app có thể tìm được dữ liệu chưa từng được ghi.

## 10. WidgetKit: chia sẻ snapshot và yêu cầu cập nhật

Một Widget thường hiển thị thông tin nhỏ như “8 phiếu đang chờ đồng bộ”. Nó không nên phụ thuộc vào việc main app đang chạy hoặc mở sẵn database nghiệp vụ chưa thiết kế cho truy cập từ nhiều tiến trình.

### 10.1. Mô hình một chiều phù hợp

~~~mermaid
flowchart LR
    A["Ứng dụng chính"] --> B["Cập nhật database nghiệp vụ"]
    B --> C["Xuất snapshot nhỏ vào App Group"]
    C --> D["Widget extension đọc snapshot"]
    A --> E["Yêu cầu reload timeline"]
    E --> F["WidgetKit quyết định thời điểm cập nhật"]
    F --> D
~~~

Widget có thể đọc snapshot từ **UserDefaults(suiteName:)** hoặc tệp nhỏ trong App Group, đồng thời có trạng thái fallback khi chưa có dữ liệu, chưa đăng nhập hoặc snapshot quá cũ.

Ví dụ main app cập nhật số lượng đang chờ:

~~~swift
import WidgetKit
import Foundation

func publishPendingCount(_ count: Int) {
    let shared = UserDefaults(
        suiteName: "group.com.example.fieldnotes"
    )

    shared?.set(max(0, count), forKey: "pendingDraftCount")

    // Tên kind phải khớp với cấu hình widget trong dự án.
    WidgetCenter.shared.reloadTimelines(ofKind: "PendingNotesWidget")
}
~~~

**reloadTimelines** là một yêu cầu cập nhật, không phải lời hứa widget sẽ render ngay lúc dòng lệnh chạy. WidgetKit lập lịch, giới hạn tần suất và cân đối tài nguyên. Tính chính xác nghiệp vụ quan trọng không nên phụ thuộc vào một widget cập nhật theo từng giây.

### 10.2. Khả năng tương tác của widget không tương đương mở main app

Một số loại widget/phiên bản iOS có thể cung cấp tương tác qua App Intents và cơ chế hệ thống liên quan. Khi một hành động được thực hiện trong extension/bối cảnh hệ thống, app chính **không mặc nhiên đang chạy**. Nếu hành động cần ghi thay đổi, thiết kế hợp đồng data và quyền phù hợp; những tác vụ phức tạp có thể cần điều hướng để người dùng hoàn tất trong ứng dụng chính qua cơ chế hệ thống cho phép.

Giải pháp tốt thường dùng **snapshot có timestamp**: người dùng hiểu dữ liệu widget là thông tin gần nhất mà hệ thống đã cho phép cập nhật, không nhầm với một kênh giao dịch real-time.

## 11. Notification Service/Content Extension và dữ liệu dùng chung

**Notification Service Extension** có thể được hệ thống gọi với những push notification đáp ứng điều kiện thích hợp để sửa hoặc tải thêm nội dung trước khi hiển thị; cơ chế này bị giới hạn thời gian và tài nguyên. Nó không phải worker vô hạn và không được mặc định coi containing app đã mở.

Ví dụ nhu cầu:

- Một thông báo có ID phiếu mới cần gắn thumbnail.
- Extension muốn lưu một metadata nhỏ để main app có thể tham chiếu sau.
- Main app khi người dùng mở sẽ lấy dữ liệu authoritative từ server hoặc bộ nhớ đã được kiểm soát.

Thiết kế cần:

1. Không tin payload push là dữ liệu hoàn chỉnh hoặc luôn hợp lệ.
2. Không chứa token nhạy cảm trong payload nếu không cần.
3. Sử dụng dữ liệu đã có hoặc tải thêm trong thời gian thực thi cho phép; có đường fallback nếu timeout.
4. Không xây workflow đòi main app phải xử lý ngay trong lúc service extension còn chạy.
5. Nếu ghi App Group, dùng hợp đồng và kiểm tra tương tự các extension khác; giữ lượng dữ liệu nhỏ và phù hợp quyền riêng tư.
6. Phân biệt **Notification Content Extension** (trình bày UI thông báo) với **Notification Service Extension** (có cơ hội chỉnh sửa nội dung thông báo trước khi giao).

Một push đến không bảo đảm extension luôn chạy thành công trong mọi điều kiện mạng, quyền và chính sách hệ thống. Do đó, **không dùng nó làm kênh bảo đảm duy nhất cho dữ liệu không được phép mất**.

## 12. Keychain access groups: khi cần chia sẻ credential

**Keychain** là cơ chế lưu thông tin nhạy cảm; **Keychain access group** là quyền riêng cho phạm vi credential mà nhiều target được phép chia sẻ. Nó không đồng nhất với App Group.

| Câu hỏi | App Groups | Keychain access groups |
|---|---|---|
| Dữ liệu chính | File, UserDefaults, cơ sở dữ liệu/snapshot theo thiết kế | Credential, token hoặc bí mật nhỏ |
| Cấu hình | App Groups capability/entitlement | Keychain Sharing entitlement/access group phù hợp |
| Phương thức truy cập | FileManager.containerURL, UserDefaults(suiteName:) | Security framework / Keychain query |
| Tác động của việc có quyền | Có thể truy cập shared container | Có thể truy cập item thuộc Keychain group nếu entitlement/điều kiện cho phép |
| Một bên có tự cấp bên kia? | **Không** | **Không** |

Để extension truy cập một credential thực sự cần cho tác vụ, dự án phải đánh giá tối thiểu quyền, đặt access group đúng trong entitlement của từng target, quản lý thuộc tính accessibility của Keychain item và xử lý trường hợp thiết bị đang khóa.

Không nên chia sẻ toàn bộ token chỉ vì tiện. Ví dụ Widget hiển thị số phiếu đã có trong snapshot App Group thường **không cần** nhận refresh token của tài khoản. Một extension nhận text từ Share Sheet có thể lưu cục bộ và để main app đồng bộ sau, giảm nhu cầu cấp network token cho extension.

### 12.1. Bảo mật khi thiết bị khóa và khi người dùng đăng xuất

Thiết kế nên xác định:

- Dữ liệu cần đọc khi máy khóa hay chỉ sau khi người dùng mở khóa?
- Với file trong App Group, chọn thuộc tính **file protection** phù hợp và xử lý trường hợp không truy cập được.
- Với Keychain, chọn accessibility class thích hợp theo nhu cầu thực tế, tránh làm yếu bảo vệ chỉ để giảm lỗi.
- Khi đăng xuất, chia sẻ data của tài khoản trước có còn trong widget hoặc inbox không? Cần chính sách xóa, ẩn hoặc tách theo account.
- Khi đổi tài khoản hoặc dùng chung thiết bị, cần tránh extension hiển thị nội dung của người trước.
- Dữ liệu nào được backup theo chính sách ứng dụng và hệ điều hành? Phải cân nhắc vòng đời dữ liệu và quyền riêng tư.

App Group là kho chia sẻ **giữa các thành phần được quyền trong một thiết bị**, không phải phương pháp đồng bộ tự động giữa điện thoại và iPad của người dùng.

## 13. Có nên mở ứng dụng chính từ extension?

Đôi khi người dùng muốn chuyển từ Share Extension sang màn hình biên tập đầy đủ của containing app. Đây là **điều hướng**, không phải kênh giao dịch thay thế việc lưu dữ liệu.

Những điểm cần nhớ:

- Khả năng mở URL/app và API được phép **khác nhau theo extension point**.
- **NSExtensionContext** có các API liên quan tới mở URL trong những ngữ cảnh được hỗ trợ, nhưng không thể áp một cách vô điều kiện cho mọi Share/Widget/Notification Extension.
- Việc mở được hay không phụ thuộc hệ điều hành, host, tương tác và chính sách ứng dụng; không nên dùng workaround gọi API chỉ dành cho containing app.
- Universal Link hoặc custom URL scheme cần kiểm tra URL đầu vào, xác thực trạng thái tài khoản và xử lý deep link an toàn.
- Không dựa vào khả năng mở app để cứu dữ liệu: **ghi bền vững vào App Group trước** nếu dữ liệu phải tồn tại dù mở app thất bại.
- Nếu sản phẩm cần người dùng thao tác thêm trong app chính, hãy báo rõ điều đó và thiết kế đường quay lại/phục hồi thay vì hứa xử lý hoàn tất ở background.

### 13.1. Ví dụ sử dụng ID thay vì nhét payload vào URL

Nên:

~~~text
1. Share Extension nhận URL và ghi yêu cầu với ID = 123 vào App Group.
2. Nếu extension point và flow cho phép, đề nghị mở app với deep link:
   fieldnotes://incoming?id=123
3. Main app kiểm tra ID, tải record từ shared inbox và nhập idempotent.
4. Nếu app không được mở, record 123 vẫn ở inbox để xử lý lúc khác.
~~~

Không nên đưa toàn bộ ảnh, nội dung dài hoặc token nhạy cảm vào query parameters của URL. Deep link chỉ là **chỉ dẫn điều hướng**, còn dữ liệu authoritative nằm trong kho có kiểm soát. URL chứa ID cũng cần kiểm tra định dạng và quyền; không tự động tin rằng ID do một nguồn hợp lệ tạo.

## 14. Extension-safe APIs, dependency và cấu trúc dự án

### 14.1. Dùng chung mã khác với dùng chung bộ nhớ

Một dự án iOS có thể tổ chức:

~~~text
FieldNotes/
  FieldNotesApp/
    AppEntry.swift
    Screens/
    Data/
  FieldNotesShareExtension/
    ShareViewController.swift
    ShareImporter.swift
  FieldNotesWidgetExtension/
    WidgetEntry.swift
    WidgetTimelineProvider.swift
  SharedContracts/
    IncomingNote.swift
    GroupStorage.swift
    SharedInbox.swift
    WidgetSnapshot.swift
  Configuration/
    Entitlements/
~~~

Các file trong **SharedContracts/** có thể được đưa vào nhiều target hoặc gói thành framework/Swift Package phù hợp. Khi triển khai phải kiểm tra target membership và linkage, tránh tạo duplicate hoặc kéo vào extension một thư viện chỉ hoạt động trong app chính.

### 14.2. Không sử dụng API không an toàn với extension

Một app extension chỉ được sử dụng các API iOS hỗ trợ trong bối cảnh extension. Những API dành riêng cho ứng dụng chính có thể không được phép, dù về mặt ngôn ngữ chúng có sẵn khi import framework.

Thực hành:

- Bật và tuân thủ **Require Only App-Extension-Safe API** / thiết lập build tương ứng (**APPLICATION_EXTENSION_API_ONLY**) cho các target hoặc framework phải an toàn với extension.
- Tránh dùng những API hoặc cơ chế khởi động/lifecycle chỉ dành cho main app bên trong mã extension.
- Đánh giá thư viện bên thứ ba trước khi liên kết: một package dùng trong app bình thường không có nghĩa nó phù hợp mọi extension point.
- Giữ dependency của extension nhỏ để giảm thời gian khởi động, kích thước và dùng RAM.
- Không kéo cả database, analytics, UI layer lớn của app vào Share Extension chỉ để dùng chung hai kiểu dữ liệu.
- Kiểm tra deployment target của từng target/framework và SDK Xcode phù hợp.

**Không giải quyết lỗi “unavailable for application extensions” bằng cách tắt kiểm tra an toàn rồi dùng API không được phép.** Cần thay bằng cơ chế iOS hỗ trợ hoặc điều chỉnh kiến trúc.

### 14.3. Sự khác biệt với Android

Android cũng hỗ trợ chia sẻ, widget và tác vụ nền nhưng cơ chế **ContentProvider, Intent, BroadcastReceiver, AppWidget/Glance, WorkManager** không tương đương trực tiếp với NSExtensionContext/App Groups. Trong Flutter/React Native, các extension iOS vẫn là target native có entitlement và vòng đời riêng; mã Dart/TypeScript dùng chung không tự tạo kênh giao tiếp an toàn đến Share Extension hoặc WidgetKit.

Khi quyết định đa nền tảng, đánh giá chi phí của phần native: tạo target extension, signing, App Groups, storage, API hạn chế, phiên bản iOS và ma trận test. Có thể chia sẻ hợp đồng dữ liệu nghiệp vụ ở mức thiết kế, nhưng triển khai IPC/permission theo đặc điểm từng OS.

## 15. Thiết kế lỗi và trạng thái người dùng

Một luồng chia sẻ tốt cần phân biệt nhiều trạng thái:

~~~text
CHƯA NHẬN       : Host chưa cung cấp hoặc tải item chưa xong.
ĐANG KIỂM TRA    : Kiểm tra UTType, kích thước, quyền và nội dung.
ĐANG LƯU         : Đang ghi dữ liệu vào shared container.
ĐÃ XẾP HÀNG      : Đã lưu bền vững để main app nhập sau.
ĐÃ NHẬP VÀO APP  : Main app đã commit dữ liệu nghiệp vụ cục bộ.
ĐÃ ĐỒNG BỘ       : Server đã xác nhận nếu hệ thống cần đồng bộ.
LỖI              : Item không hỗ trợ hoặc không thể lưu/nhập.
~~~

Extension thường chỉ có thể biết chắc đến **ĐÃ XẾP HÀNG**. Nó không nên giả định **ĐÃ NHẬP VÀO APP** hay **ĐÃ ĐỒNG BỘ** nếu main app chưa xử lý hoặc server chưa xác nhận.

| Điều kiện thất bại | Phản ứng mong đợi |
|---|---|
| Host cung cấp loại không hỗ trợ | Giải thích kiểu nội dung được phép; không báo lưu thành công |
| File quá lớn | Không tải cả file vào RAM; đưa ra giới hạn và cách xử lý phù hợp |
| App Group entitlement sai | Báo lỗi kỹ thuật có thể chẩn đoán; không âm thầm bỏ nội dung |
| Không còn dung lượng | Báo không thể lưu, cho phép người dùng xử lý sau; không complete với trạng thái thành công |
| Extension bị kết thúc trước khi ghi xong | Không có bản ghi nửa chừng được hiểu là hoàn chỉnh; người dùng có thể thử chia sẻ lại |
| Main app bị kết thúc sau khi import nhưng trước khi dọn inbox | Lần nhập kế tiếp theo ID không tạo trùng |
| Schema cũ không được hỗ trợ | Quarantine hoặc xử lý migration; không xóa dữ liệu ngoài ý muốn |
| Tài khoản đã đăng xuất/đổi tài khoản | Không tự gắn ghi chú vào tài khoản khác; theo chính sách xác thực và quyền |
| Thiết bị khóa hoặc file được bảo vệ | Xử lý lỗi truy cập, thử lại khi phù hợp; không giảm bảo vệ tùy tiện |

Những trạng thái này cần gắn với **bằng chứng**. Ví dụ, chỉ nhìn nhãn “Đã lưu” không chứng minh file đã tồn tại; test cần đọc lại file trong môi trường kiểm thử.

## 16. Kiểm thử giao tiếp app–extension

### 16.1. Ma trận kịch bản theo vòng đời

| Kịch bản | Điều kiện | Kết quả cần kiểm chứng |
|---|---|---|
| **Containing app chưa từng mở** | Cài mới, Share từ Safari | Extension làm việc trong phạm vi được phép, không đòi main app đang chạy; App Group có thể ghi khi cấu hình hợp lệ |
| **Main app không chạy** | Force-quit app, Share một URL | Dữ liệu được xếp hàng bền vững; mở app sau đó thấy dữ liệu được nhập |
| **Hai lần chia sẻ liên tiếp** | Hai URL/text gần như đồng thời | Hai ID riêng; không mất hoặc ghi đè yêu cầu |
| **Extension bị thu hồi giữa chừng** | Tạo áp lực bộ nhớ/thời gian trong test kiểm soát | Không import record chưa hoàn tất; retry hợp lý |
| **App bị kết thúc sau khi commit** | Import đã commit nhưng chưa xóa file | Mở lại không tạo bản ghi trùng |
| **Thiếu/sai App Group entitlement** | Bản build cấu hình test có lỗi cố ý | Không đọc/ghi được container; lỗi được xử lý và có log an toàn |
| **Thiết bị khóa** | File protection hoặc Keychain có điều kiện | Truy cập thành công/thất bại đúng chính sách bảo mật đã chọn |
| **Không có mạng** | Extension Share dữ liệu khi offline | Nếu thiết kế là inbox cục bộ thì vẫn lưu được; không báo gửi server |
| **Widget snapshot cũ** | App chưa cập nhật hoặc WidgetKit hoãn reload | Widget có fallback/timestamp; không hiển thị trạng thái gây hiểu nhầm |
| **Đổi tài khoản** | User A logout, user B login | Dữ liệu riêng tư của A không hiển thị/nhập vào tài khoản B ngoài chính sách |
| **Nâng phiên bản app** | Có file inbox schema cũ | Có migration/compatibility/quarantine; không xóa dữ liệu không rõ nguyên nhân |
| **Dữ liệu chia sẻ không tin cậy** | File lạ, text cực dài, URL bất thường | Từ chối/giới hạn an toàn; không crash hoặc đọc ngoài phạm vi cho phép |

Tùy mục tiêu hỗ trợ, cần thử trên iOS tối thiểu và các bản đang được sản phẩm hỗ trợ; khả năng chạy extension trong simulator có thể khác thiết bị thật đối với file provider, thông báo, Keychain, file protection và các điều kiện nền. Vì vậy, kiểm thử phần quan trọng nên có máy thật.

### 16.2. Phân tầng kiểm thử

**Unit tests:**

- JSON encode/decode **IncomingNote**, tính hợp lệ schemaVersion.
- Logic dedupe bằng ID.
- Xử lý file malformed, vượt kích thước hoặc trường thiếu.
- Mapping trạng thái **queued/imported/synced**.

**Integration tests:**

- App Group có thể truy cập từ cả hai target với entitlement đúng.
- Extension ghi file; app đọc, commit và dọn file.
- App crash sau commit; khởi động lại không duplicate.
- Migrate schema từ bản cũ sang bản mới.

**UI/thiết bị thật:**

- Mở Share Sheet từ Safari/Photos/Files theo các UTType đã hỗ trợ.
- Từ chối kiểu dữ liệu không hỗ trợ và xem thông báo lỗi.
- Chuyển sang app chính khi người dùng yêu cầu và extension point cho phép.
- Kiểm tra widget không hiển thị dữ liệu sai hoặc quá cũ gây hiểu lầm.
- Giới hạn bộ nhớ, thời gian, quyền riêng tư và trạng thái thiết bị khóa.

### 16.3. Kết quả test phải nói rõ bằng chứng

Ví dụ một báo cáo giả định:

~~~text
Test ID       : EXT-SHARE-01
Build         : 1.2.0-test
Platform      : iPhone, iOS version ghi theo thiết bị
Host          : Safari
Containing app: Chưa chạy
Input         : URL thử nghiệm không chứa dữ liệu cá nhân
Action        : Chia sẻ -> FieldNotes Share Extension
Expected      : Extension ghi một IncomingNote có UUID và schema 1
                Sau khi mở app, bản ghi được nhập đúng một lần
Observed      : [Chỉ điền sau khi chạy]
Evidence      : [Ảnh, log đã ẩn dữ liệu, file/database test]
~~~

Không tự ghi **PASS** nếu chưa thực sự kiểm thử. Một screenshot của Share Extension không thay thế đối chiếu App Group và database; kết quả emulator cũng không thể tự đại diện mọi thiết bị thật.

## 17. Bài tập thực hành: lưu link từ Share Sheet và hiển thị trên Widget

### 17.1. Bối cảnh

Dự án **FieldNotes** có các target:

- **FieldNotesApp:** ứng dụng chính, cho phép người dùng đăng nhập, nhập phiếu và đồng bộ dữ liệu khi có mạng.
- **FieldNotesShareExtension:** nhận text hoặc URL do người dùng chia sẻ từ Safari/ứng dụng khác.
- **FieldNotesWidgetExtension:** hiển thị số ghi chú chưa xử lý theo snapshot gần nhất.

Yêu cầu nghiệp vụ:

1. Người dùng có thể Share một URL **khi main app đang tắt**.
2. Extension báo thành công **chỉ sau khi lưu bền vững** vào App Group.
3. Main app nhập dữ liệu khi mở lại; không tạo bản ghi trùng nếu bị kết thúc giữa quá trình nhập.
4. Widget có thể hiển thị số lượng chờ xử lý mà không bắt buộc main app đang chạy.
5. Không hiển thị nội dung riêng tư khi đổi tài khoản; xử lý file lỗi và trường hợp dung lượng đầy.

Các giả định của bài tập: mỗi lần Share tạo một yêu cầu có **UUID** và schemaVersion = 1; dữ liệu text/URL nhỏ được lưu bằng JSON một yêu cầu một file; ảnh lớn nếu có nằm ở file riêng; main app sở hữu database nghiệp vụ. Đây là dữ kiện của bài tập minh họa, không phải dữ liệu dự án đang tồn tại.

### 17.2. Yêu cầu

1. Vẽ sơ đồ dữ liệu từ **host → Share Extension → App Group → main app → database** và nơi Widget đọc snapshot.
2. Chọn cơ chế trao đổi cho **URL được chia sẻ**, **số lượng đang chờ**, **token đăng nhập**; giải thích vì sao không đặt cả ba vào cùng một key UserDefaults.
3. Đặt các field tối thiểu của hợp đồng IncomingNote và quy tắc từ chối schema không hỗ trợ.
4. Giải thích tại sao thao tác **write(options: .atomic)** không thay thế idempotency hoặc transaction database.
5. Đề xuất thuật toán import an toàn nếu app có thể bị kết thúc **ngay sau khi commit nhưng trước khi xóa file**.
6. Nêu hành vi của UI khi extension không có quyền truy cập App Group hoặc thiết bị hết dung lượng.
7. Thiết kế **sáu test cases** gồm app không chạy, hai lần share gần nhau, widget reload bị hoãn, file malformed, đổi tài khoản và app crash khi import.
8. Giải thích vì sao không thể phụ thuộc vào deep link hoặc Darwin notification để bảo đảm chứa/nhập dữ liệu.

### 17.3. Gợi ý tự đối chiếu

**Kênh trao đổi hợp lý:**

| Dữ liệu | Cơ chế gợi ý | Lý do |
|---|---|---|
| URL/text được Share | NSItemProvider → file inbox App Group | Cần giữ khi app tắt; mỗi yêu cầu có ID để không ghi đè |
| Số lượng chờ hiển thị Widget | Snapshot nhỏ trong App Group, có timestamp | Widget đọc độc lập; nếu reload chậm vẫn có dữ liệu/fallback |
| Credential thực sự cần chia sẻ | Keychain access group với quyền tối thiểu | Không để bí mật trong file/UserDefaults chỉ vì tiện |

**Bảo toàn dữ liệu khi crash:**

~~~text
1. Extension nhận URL, kiểm tra UTType/độ dài.
2. Ghi file JSON riêng theo UUID vào inbox.
3. Chỉ báo xếp hàng thành công khi việc ghi hoàn tất.
4. Main app quét inbox khi mở/active.
5. Với từng file, validate schema và ID.
6. Transaction DB:
     nếu ID chưa có thì import
     nếu đã có thì không import lại
     commit
7. Sau commit mới xóa file inbox.
8. Nếu app chết ở bước 6 hoặc 7, lần sau retry;
   unique ID/idempotency ngăn tạo ghi chú trùng.
~~~

**Các kiểm thử trọng yếu** phải kiểm tra kết quả lưu thật và giới hạn vòng đời, không chỉ xác nhận toast thành công. Nếu extension hết dung lượng ở bước 2, không được báo xếp hàng thành công. Nếu WidgetKit hoãn reload, thông tin hiển thị phải chấp nhận được theo chính sách sản phẩm, không biến số đếm snapshot thành bằng chứng giao dịch đã đồng bộ.

**Bảo mật:** nếu user đổi từ tài khoản A sang B, main app cần chính sách tách, dọn hoặc chờ người dùng xác nhận khi import dữ liệu đã Share; Widget cần tránh hiển thị dữ liệu riêng của A cho B. Không đưa token đăng nhập, nội dung URL nhạy cảm hoặc file path private vào deep link.

## 18. Checklist triển khai và phát hành

### 18.1. Kiến trúc và quyền

- [ ] Đã xác định rõ host app, extension và containing app; không giả định cùng tiến trình/vòng đời.
- [ ] Mỗi extension có extension point, target và entitlement phù hợp.
- [ ] App Group được cấp đúng cho mọi target cần truy cập chung; signing/provisioning hợp lệ.
- [ ] Dữ liệu bí mật được quản lý bằng Keychain/chính sách quyền thích hợp, không nhầm Keychain group với App Group.
- [ ] Framework/code dùng chung chỉ dùng API an toàn với extension và được liên kết đúng target.
- [ ] Mọi dữ liệu từ host được kiểm tra kiểu, kích thước và độ tin cậy.

### 18.2. Hợp đồng và tính đúng đắn

- [ ] Mỗi yêu cầu cần bảo toàn có ID ổn định và schema version.
- [ ] Ghi bền vững hoàn tất trước khi báo thành công.
- [ ] Có phân biệt queued, imported và synced; không hứa server đã xác nhận khi chưa có kết quả.
- [ ] Import có idempotency, có transaction database và xử lý crash giữa commit/xóa inbox.
- [ ] Có quy tắc single-writer, phối hợp file hoặc DB concurrency khi nhiều tiến trình tương tác.
- [ ] File lỗi, schema cũ và dung lượng đầy được xử lý không làm mất dữ liệu âm thầm.
- [ ] Không phụ thuộc thông báo nhanh/deep link/Widget reload để bảo đảm delivery.

### 18.3. Trải nghiệm, vòng đời và bảo mật

- [ ] Luồng Share hoạt động khi app chính chưa chạy, không có mạng và không được mở tự động.
- [ ] Quyền riêng tư, file protection và trạng thái thiết bị khóa đã được cân nhắc.
- [ ] Đăng xuất/đổi tài khoản không làm lộ dữ liệu trong App Group/Widget.
- [ ] Widget hiển thị snapshot và fallback đúng, không đưa ra cam kết cập nhật thời gian thực.
- [ ] Kiểm thử trên thiết bị thật và các phiên bản iOS mà sản phẩm hỗ trợ.
- [ ] Có test bị kết thúc tiến trình, cạnh tranh ghi, import trùng và migration schema.
- [ ] Log/bằng chứng không chứa token hoặc nội dung nhạy cảm không cần thiết.

**Nguyên tắc cốt lõi:** ứng dụng iOS và extension liên lạc bằng **hợp đồng và cơ chế iOS cho phép**, không phải bằng lời gọi hàm xuyên tiến trình. **App Groups** giải quyết quyền truy cập dữ liệu chung, **NSExtensionContext/NSItemProvider** giải quyết quan hệ với host, **Keychain access groups** quản lý credential được chia sẻ có kiểm soát, còn **WidgetKit** điều phối cập nhật giao diện widget. Chất lượng hệ thống phụ thuộc vào thiết kế dữ liệu bền vững, idempotency, xử lý race condition, quyền riêng tư và kiểm thử khi mỗi tiến trình có thể tồn tại hoặc biến mất độc lập.
