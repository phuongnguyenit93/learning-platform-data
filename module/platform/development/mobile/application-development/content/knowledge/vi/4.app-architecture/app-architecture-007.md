# Thiết kế ranh giới giữa mã độc lập nền tảng với mã native

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt **mã độc lập nền tảng**, **mã dùng chung thực sự** và **mã phụ thuộc Android/iOS SDK**.
- Phân chia quy tắc nghiệp vụ, điều phối ứng dụng, giao diện, lưu trữ ngoại tuyến, quyền truy cập và tác vụ nền theo trách nhiệm.
- Thiết kế **port/adapter** với hợp đồng rõ ràng để lớp nghiệp vụ không bị ràng buộc bởi API native.
- Xử lý các khác biệt thực tế về vòng đời ứng dụng, camera, bảo mật, lưu trữ, đồng bộ và công việc nền trên Android/iOS.
- Kiểm thử hợp đồng và đưa ra lựa chọn phù hợp cho dự án native hoặc đa nền tảng.

## 1. Ranh giới kiến trúc giải quyết vấn đề gì?

Trong phạm vi **MOBILE_APPLICATION_DEVELOPMENT**, ứng dụng phải được thiết kế, kiểm thử và phát hành trên Android và iOS. Một phần yêu cầu có ý nghĩa giống nhau trên cả hai hệ điều hành: “phiếu kiểm tra cần mã thiết bị”, “không tạo trùng phiếu khi gửi lại”, “dữ liệu đã lưu không mất khi mạng gián đoạn”. Những phần khác phụ thuộc vào SDK: xin quyền camera, gọi bộ chọn ảnh, lưu tệp vào sandbox, nhận sự kiện vòng đời, dùng cơ chế bảo vệ bí mật hoặc yêu cầu hệ điều hành chạy tác vụ nền.

**Mã độc lập nền tảng** mô tả hành vi bằng những khái niệm không cần Android SDK hoặc iOS SDK. **Mã native/phụ thuộc nền tảng** tương tác với API hay chính sách riêng của một hệ điều hành. Một ranh giới tốt giúp thay đổi cách chụp ảnh hoặc cơ chế lưu dữ liệu mà không phải sửa quy tắc nghiệp vụ về ảnh và phiếu kiểm tra.

| Nhu cầu sản phẩm | Mã có thể độc lập nền tảng | Mã phụ thuộc nền tảng |
| --- | --- | --- |
| Kiểm tra phiếu hợp lệ | Bắt buộc mã thiết bị, giới hạn số ảnh, trạng thái hoàn tất | Hiển thị lỗi bằng Compose, SwiftUI hoặc giao diện khác |
| Chụp ảnh bằng camera | Quy định khi nào cần ảnh, liên kết ảnh với phiếu | SDK camera, luồng xin quyền, bộ chọn ảnh, URI/URL |
| Làm việc ngoại tuyến | Trạng thái bản nháp, chính sách đồng bộ, quy tắc gửi lại | Driver database, hệ thống tệp, điều kiện chạy nền |
| Đăng nhập | Quy tắc phiên, yêu cầu đăng nhập lại | Keychain, Keystore, giao diện xác thực thiết bị khi dùng |
| Hiển thị thông báo | Quy tắc gửi nội dung thông báo | API thông báo, quyền, token đẩy, APNs/FCM |
| Gắn vị trí địa lý | Quy tắc khi nào cần vị trí và độ chính xác | Android location API, Core Location, quyền vị trí |

Điểm dễ nhầm: **độc lập nền tảng không tự động có nghĩa cùng một mã nguồn chạy trên cả hai nền tảng**. Hai ứng dụng native có thể thực hiện cùng quy tắc bằng Kotlin và Swift, với hợp đồng nghiệp vụ giống nhau nhưng mã nguồn khác nhau. Chia sẻ thực sự cần cơ chế như Kotlin Multiplatform, phần mã Dart chung của Flutter hoặc JavaScript/TypeScript chung trong React Native.

Mục tiêu của kiến trúc là **tách trách nhiệm có ý nghĩa**, chứ không nhất thiết đạt tỷ lệ dùng chung mã cao nhất.

## 2. Hướng phụ thuộc: lớp nghiệp vụ không cần biết hệ điều hành

Một mô hình phù hợp là tổ chức theo domain, application, presentation và adapters:

~~~mermaid
flowchart TB
    UI["Presentation / UI<br/>Compose, SwiftUI hoặc framework chung"] --> APP["Application / Use cases<br/>Điều phối công việc"]
    APP --> DOMAIN["Domain<br/>Mô hình và quy tắc nghiệp vụ"]
    APP --> PORT["Ports / Interfaces<br/>Khả năng lõi yêu cầu"]
    AND["Android adapters<br/>Camera, Room, WorkManager, Keystore"] -.->|"triển khai"| PORT
    IOS["iOS adapters<br/>Camera, database, BGTaskScheduler, Keychain"] -.->|"triển khai"| PORT
    FAKE["Fake adapters trong unit test"] -.->|"triển khai"| PORT
    AND --> ASDK["Android SDK"]
    IOS --> ISDK["iOS SDK"]
~~~

Sơ đồ thể hiện **phụ thuộc ở cấp mã nguồn**: lớp ứng dụng gọi interface; adapter phụ thuộc interface để thực hiện trên nền tảng cụ thể. Khi chạy, một ứng dụng sẽ ghép adapter phù hợp với môi trường của nó, không gọi cả hai hệ điều hành cùng lúc.

- **Domain:** thực thể, giá trị, bất biến và quy tắc nghiệp vụ. Ví dụ một phiếu chỉ được hoàn tất sau khi nhập đủ hạng mục.
- **Application/use case:** phối hợp nhiều bước và xử lý trường hợp thành công/thất bại. Ví dụ chụp ảnh, lưu tham chiếu ảnh, đánh dấu phiếu đang chờ đồng bộ.
- **Port:** hợp đồng nói lớp ứng dụng *cần gì*. Ví dụ cần một ảnh được nhập vào kho cục bộ, cần ghi bản nháp, cần yêu cầu thử đồng bộ.
- **Adapter:** hiện thực port qua SDK hay cơ sở hạ tầng. Ví dụ Android CameraX, iOS AVFoundation, Room, SQLite hoặc hệ thống tệp.
- **Presentation:** nhận thao tác người dùng, điều khiển màn hình, cập nhật trạng thái, phản hồi quyền bị từ chối và theo dõi vòng đời UI.
- **Composition root:** nơi tạo đối tượng và ghép use case với adapter tương ứng, có thể là điểm khởi tạo ứng dụng hoặc cấu hình dependency injection.

**Quy tắc phụ thuộc:** domain không import Android Context, Activity, Uri, WorkManager hoặc các lớp iOS như UIViewController, UIImage. Thay vào đó, code phía ngoài chuyển từ kiểu SDK sang kiểu dữ liệu ổn định của ứng dụng.

Không phải mọi thư viện dùng trong lõi đều sai: một thư viện toán học, xử lý chuỗi hoặc serialization đa nền tảng có thể phù hợp nếu khả năng tương thích đã được xác nhận. Vấn đề là **rò rỉ chi tiết hệ điều hành** vào quy tắc nghiệp vụ.

## 3. Phân loại thành phần trước khi viết interface

Để đặt ranh giới, hãy hỏi:

1. Nếu chuyển từ Android sang iOS, **ý nghĩa nghiệp vụ** có thay đổi không?
2. Thành phần cần quyền, đối tượng hoặc callback từ SDK không?
3. Thành phần phải sống theo màn hình, ứng dụng hay một công việc bền vững sau khi màn hình đóng?
4. Có thể kiểm thử hành vi bằng dữ liệu và fake adapter, không cần thiết bị thật không?

| Thành phần | Vị trí thường phù hợp | Lý do |
| --- | --- | --- |
| Giới hạn tối đa ba ảnh/phiếu | Domain | Quy tắc không phụ thuộc thiết bị |
| Hoàn tất phiếu và thêm vào hàng đợi | Application | Điều phối nhiều kho dữ liệu và dịch vụ |
| Trạng thái Draft, Pending, Synced, Conflict | Domain/application tùy ý nghĩa | Biểu diễn trạng thái dữ liệu và nghiệp vụ |
| Loading, điều hướng, snackbar | Presentation | Phản hồi gắn với màn hình |
| Xin quyền và khởi chạy camera | Presentation/native adapter | Cần API và vòng đời UI hợp lệ |
| Truy vấn phiếu từ kho cục bộ | Repository port + storage adapter | Lõi cần dữ liệu, driver DB là chi tiết |
| Phân loại lỗi có thể thử lại | Application | Chính sách nghiệp vụ và điều phối |
| Đăng ký callback tác vụ nền | Native adapter | Android và iOS có cơ chế khác nhau |
| Lưu khóa và token an toàn | Security port + native adapter | Phụ thuộc Keychain, Android Keystore và cơ chế liên quan |
| Ánh xạ đường dẫn/URI ảnh sang ID nội bộ | File/camera adapter | Quyền truy cập tệp có tính nền tảng |

Không ép mọi thành phần vào đúng hai hộp “common” và “native”. Domain, application và UI vẫn cần phân tách vì có trách nhiệm khác nhau ngay cả khi tất cả nằm trong cùng một module Kotlin hoặc Dart.

## 4. Thiết kế port theo ý định, không theo tên lớp SDK

Một interface không tốt sẽ mô phỏng trực tiếp hình dạng API của hệ điều hành:

~~~text
interface DeviceService {
  getAndroidContext()
  getIosViewController()
  getNativeCameraManager()
  invokePlatformMethod(methodName, args)
}
~~~

Lớp sử dụng interface này vẫn phải hiểu Android, iOS và kiểu tham số mơ hồ. Unit test cũng không thể xác định chính xác kết quả nghiệp vụ.

Một tập hợp port tốt hơn:

~~~text
CaptureEvidencePort.captureAndImport()
DraftRepository.attachEvidence(draftId, evidenceId)
SyncOutbox.enqueue(operation)
SyncTrigger.requestAttempt()
SecureSecretStore.readAccessToken()
~~~

Mỗi port cần làm rõ **hợp đồng** ở sáu phương diện:

- **Input:** dữ liệu có ý nghĩa với nghiệp vụ; không truyền Context, UIViewController, Activity hoặc raw file URI qua domain.
- **Output:** kết quả thành công cam kết điều gì, đặc biệt đã ghi bền vững hay mới nằm trong bộ nhớ.
- **Lỗi dự kiến:** người dùng hủy, từ chối quyền, thiết bị không hỗ trợ, thiếu dung lượng, hết phiên, lỗi mạng hoặc xung đột.
- **Thời gian:** có thể bất đồng bộ, timeout hoặc bị ngắt; hủy có ý nghĩa gì.
- **Quyền sở hữu:** ai quản lý và xóa dữ liệu tạm, tệp ảnh, hàng đợi và định danh công việc.
- **Bảo mật:** ai có quyền truy cập, dữ liệu nào tuyệt đối không được ghi log.

Ví dụ đặt tên **requestAttempt** chính xác hơn **syncImmediately** nếu nền tảng chỉ có thể nhận yêu cầu lập lịch và tự quyết định thời điểm chạy.

### 4.1. Mẫu hợp đồng dùng kiểu dữ liệu độc lập SDK

Ví dụ sau dùng Kotlin theo hướng có thể đặt trong phần common của Kotlin Multiplatform. Mục đích minh họa là cho thấy cách use case dựa vào port, không phải cung cấp một module ứng dụng hoàn chỉnh:

~~~kotlin
data class EvidenceRef(
    val id: String,             // ID nội bộ bền vững
    val mimeType: String,
    val sizeBytes: Long
)

sealed interface CaptureResult {
    data class Captured(val evidence: EvidenceRef) : CaptureResult
    data object Cancelled : CaptureResult
    data class Denied(val canAskAgain: Boolean) : CaptureResult
    data object NotAvailable : CaptureResult
    data object NoStorage : CaptureResult
}

interface CaptureEvidencePort {
    // Chỉ trả Captured sau khi ảnh đã được nhập vào kho tệp bền vững.
    suspend fun captureAndImport(): CaptureResult
}

interface DraftRepository {
    suspend fun attachEvidence(draftId: String, evidenceId: String)
}

sealed interface AddEvidenceResult {
    data class Attached(val evidenceId: String) : AddEvidenceResult
    data object Cancelled : AddEvidenceResult
    data class NeedsPermission(val canAskAgain: Boolean) : AddEvidenceResult
    data object CameraUnavailable : AddEvidenceResult
    data object InsufficientStorage : AddEvidenceResult
}

class AddEvidenceWorkflow(
    private val capture: CaptureEvidencePort,
    private val drafts: DraftRepository
) {
    suspend fun run(draftId: String): AddEvidenceResult {
        return when (val result = capture.captureAndImport()) {
            is CaptureResult.Captured -> {
                drafts.attachEvidence(draftId, result.evidence.id)
                AddEvidenceResult.Attached(result.evidence.id)
            }
            CaptureResult.Cancelled -> AddEvidenceResult.Cancelled
            is CaptureResult.Denied ->
                AddEvidenceResult.NeedsPermission(result.canAskAgain)
            CaptureResult.NotAvailable -> AddEvidenceResult.CameraUnavailable
            CaptureResult.NoStorage -> AddEvidenceResult.InsufficientStorage
        }
    }
}
~~~

Với kiểu trả về này, application không phải phân tích exception, Uri hay UIImage để biết người dùng đã hủy hay chưa. Android, iOS và fake test triển khai cùng ý nghĩa hợp đồng.

**Giới hạn ví dụ:** đoạn mã chưa kiểm tra số ảnh tối đa, chưa xử lý thất bại khi ghi database và chưa dọn ảnh mồ côi nếu đã nhập ảnh nhưng gắn với phiếu thất bại. Trong triển khai thực, cần quy trình dọn tệp hoặc giao dịch/điều phối bù phù hợp; coroutine cancellation phải được giữ đúng ngữ nghĩa, không gộp vào lỗi “mất mạng”.

Hợp đồng **không truyền raw đường dẫn file** vì URI/URL có thể mang quyền tạm và thời gian sống khác nhau. Adapter import ảnh thành tài nguyên cục bộ do ứng dụng quản lý trước khi trả ID ổn định.

### 4.2. Lỗi là một phần của thiết kế kiến trúc

| Kết quả | Ý nghĩa nghiệp vụ | Phản hồi phù hợp |
| --- | --- | --- |
| Người dùng hủy chọn ảnh | Không có ý định thêm ảnh | Trở về biểu mẫu, không báo lỗi nghiêm trọng |
| Quyền camera bị từ chối | Không thể truy cập camera | Giải thích hoặc cung cấp phương án khác |
| Thiết bị không có camera | Tính năng không khả dụng | Vô hiệu hóa tính năng hoặc cho chọn ảnh |
| Hết dung lượng | Ảnh chưa được lưu bền vững | Thông báo rõ, không báo thêm ảnh thành công |
| Lỗi mạng tạm thời | Chưa biết máy chủ có nhận yêu cầu chưa | Giữ thao tác chờ, thử lại an toàn |
| Phiên đăng nhập hết hạn | Cần xác thực | Mở luồng đăng nhập, bảo toàn dữ liệu chờ |
| Xung đột phiên bản | Bản ghi có sửa đổi từ nơi khác | Yêu cầu hợp nhất hoặc giải quyết |
| Bản ghi không hợp lệ | Vi phạm quy tắc máy chủ | Nêu trường cần sửa, không thử lại vô hạn |

Không nên trả một Boolean chung cho toàn bộ các tình huống. Cũng không nên dùng exception để thể hiện hành động bình thường như người dùng chủ động hủy picker.

## 5. Ghép adapter tại composition root

Lõi ứng dụng không tự tạo camera hoặc biết đang chạy trên thiết bị nào. Cấu hình tại điểm khởi tạo có thể tương tự:

~~~text
Android:
  CaptureEvidencePort -> AndroidCameraAdapter
  DraftRepository     -> RoomDraftRepository
  SyncTrigger         -> AndroidWorkScheduler
  SecretStore         -> AndroidSecureStorage

iOS:
  CaptureEvidencePort -> IOSCameraAdapter
  DraftRepository     -> IOSLocalDatabaseRepository
  SyncTrigger         -> IOSBackgroundScheduler
  SecretStore         -> IOSKeychainStorage

Unit tests:
  CaptureEvidencePort -> FakeCamera
  DraftRepository     -> InMemoryDraftRepository
  SyncTrigger         -> RecordingScheduler
  SecretStore         -> FakeSecretStore
~~~

Các tên lớp chỉ mang tính minh họa. Native đôi có thể giữ hai cách ghép riêng, Flutter dùng adapter/plugin cho Dart, React Native dùng native module cho TypeScript/JavaScript, KMP có thể dùng Kotlin common và adapter cho từng target.

Tránh viết nhánh kiểm tra hệ điều hành lặp đi lặp lại trong từng use case. Nếu một nghiệp vụ thực sự chỉ có trên một nền tảng, thể hiện nó qua một **capability** hoặc use case phù hợp thay vì cố che giấu sự khác biệt.

## 6. Vòng đời: ranh giới nào thuộc màn hình, ranh giới nào thuộc công việc?

Hệ điều hành có thể tạo lại giao diện, tạm dừng ứng dụng hoặc kết thúc tiến trình để thu hồi tài nguyên. Android có vòng đời Activity/Fragment và tiến trình; iOS có vòng đời app/scene. Trình tự callback và điều kiện chạy khác nhau.

Nên tách:

- **Trạng thái UI ngắn hạn:** vị trí cuộn, ô đang chọn, animation; presentation quản lý và khôi phục khi cần.
- **Bản nháp cần giữ:** ghi bền vững vào database/tệp khi đạt các mốc phù hợp, không chỉ giữ trong bộ nhớ của màn hình.
- **Công việc đồng bộ:** ghi thành hàng đợi bền vững; có cơ chế thử thực hiện khi ứng dụng đang mở hoặc hệ điều hành cho phép.
- **Tín hiệu vòng đời:** adapter chuyển một sự kiện nền tảng thành cơ hội xử lý ở application, ví dụ ứng dụng trở lại foreground.

Không dựa vào một callback “ứng dụng đóng” để lưu toàn bộ dữ liệu: callback có thể không chạy trong tình huống tiến trình bị hệ điều hành kết thúc.

Không phải dự án nào cũng cần một **LifecyclePort** toàn cục. Nếu domain không có việc gì liên quan đến onPause/scenePhase thì không đưa các khái niệm ấy vào. Khi use case chỉ cần biết “ứng dụng đã hoạt động trở lại”, adapter có thể truyền một tín hiệu mang ý nghĩa đó mà không đưa Activity/UIScene vào lõi.

Sự khác biệt về **phạm vi sống** đặc biệt quan trọng: đóng màn hình chọn ảnh có thể hủy tác vụ camera, nhưng đóng màn hình phiếu không được xóa yêu cầu gửi đã ghi vào hàng đợi.

## 7. Camera và quyền: adapter phải sở hữu tích hợp SDK

Một adapter thu nhận ảnh có thể chịu các trách nhiệm:

1. Kiểm tra khả năng camera và chế độ thu nhận ảnh.
2. Xác định có cần xin quyền không; nếu cần, gọi API đúng ngữ cảnh UI, xử lý từ chối và thu hồi.
3. Khởi chạy camera hoặc bộ chọn ảnh trong vòng đời phù hợp.
4. Xử lý người dùng hủy, lỗi thiết bị hoặc gián đoạn ứng dụng.
5. Lưu tệp vào nơi ứng dụng có thể truy cập bền vững, kiểm tra dung lượng và định dạng.
6. Trả **ID tài nguyên nội bộ** cho application; quản lý quyền tệp và dọn tài nguyên tạm.

| Thành phần | Android | iOS |
| --- | --- | --- |
| Camera/ảnh | Camera API, CameraX, intent hoặc Photo Picker tùy yêu cầu | AVFoundation, Photos picker hoặc API tương ứng |
| Quyền | Quyền runtime theo API và phiên bản; bộ chọn ảnh hệ thống có cơ chế cấp quyền hạn hẹp hơn trong một số luồng | Mô tả mục đích và quyền theo API; bộ chọn ảnh có luồng chọn dữ liệu giới hạn |
| Tham chiếu ảnh | Uri có thể kèm quyền truy cập theo thời gian/phạm vi | URL, tài nguyên tạm hoặc dữ liệu do picker cung cấp |
| Vùng lưu | Kho riêng ứng dụng và cơ chế lưu trữ Android phù hợp | Sandbox và cơ chế tệp iOS |
| Kết quả cho core | EvidenceRef có ID ổn định | EvidenceRef có ID ổn định |

Không yêu cầu quyền toàn bộ thư viện chỉ vì cần cho người dùng chọn một vài ảnh: phải xét API picker thực tế. Tương tự, đừng cho rằng URI/URL trả từ picker luôn có hiệu lực vĩnh viễn. Adapter cần nhập và quản lý dữ liệu theo hợp đồng đã thiết kế.

## 8. Lưu trữ ngoại tuyến: phân biệt dữ liệu cục bộ và xác nhận máy chủ

Trong ứng dụng offline-first, nguồn dữ liệu cục bộ giúp người dùng tiếp tục nhập khi mất mạng. Tuy nhiên, **“đã lưu trên thiết bị” không có nghĩa “đã được máy chủ ghi nhận”**.

Một mô hình trạng thái hữu ích:

~~~text
Editing
  -> LocalSaved
  -> PendingSync
  -> Syncing
  -> Synced           (sau xác nhận máy chủ)
  -> NeedsAuth        (cần đăng nhập lại)
  -> Conflict         (phiên bản trên server khác)
  -> Rejected         (lỗi nghiệp vụ cần sửa)
~~~

Các nhánh có thể quay lại PendingSync tùy loại lỗi. Cấu trúc cụ thể tùy yêu cầu sản phẩm, nhưng mỗi trạng thái phải có ý nghĩa rõ ở application và presentation.

### 8.1. Repository port với nhiều adapter

Ứng dụng có thể định nghĩa một **DraftRepository** để đọc/ghi bản nháp, trong khi Android dùng Room/SQLite và iOS dùng một cơ chế database phù hợp. Cách sử dụng thư viện hoặc database dùng chung cũng có thể được chọn nếu hỗ trợ đầy đủ các nền tảng mục tiêu.

Ứng dụng cần làm rõ:

- Ghi thành công có nghĩa dữ liệu đã được commit bền vững hay chưa?
- Có thể lưu bản nháp và thao tác outbox trong cùng giao dịch không?
- Nếu ghi tệp ảnh thành công nhưng cập nhật database lỗi, cơ chế dọn ảnh mồ côi ra sao?
- Khi nâng cấp schema, bản cài từ phiên bản cũ có đọc được dữ liệu ngoại tuyến chưa đồng bộ không?
- Khi đăng xuất hoặc đổi tài khoản, dữ liệu chờ gửi được xử lý theo chính sách nào?

### 8.2. Transactional outbox cho đồng bộ đáng tin

Nếu ứng dụng lưu phiếu xong rồi mới thêm yêu cầu đồng bộ vào một bước khác, tiến trình có thể bị dừng giữa hai bước. Phiếu còn nhưng không có lịch gửi. Với dữ liệu database phù hợp, dùng **transactional outbox**:

1. Tạo ID thao tác ổn định cho ý định thay đổi.
2. Trong **cùng một giao dịch cục bộ**, ghi bản nháp và bản ghi outbox.
3. Commit; chỉ lúc này thông báo “Đã lưu trên thiết bị”.
4. Điều phối viên đọc outbox khi có điều kiện, gửi yêu cầu kèm ID thao tác.
5. Nhận kết quả; chỉ cập nhật Synced sau khi máy chủ xác nhận theo hợp đồng.

~~~mermaid
sequenceDiagram
    actor U as Người dùng
    participant APP as Use case
    participant DB as Local DB + Outbox
    participant SCH as Native scheduler
    participant API as Backend
    U->>APP: Hoàn tất tại hiện trường
    APP->>DB: Ghi phiếu và outbox trong một giao dịch
    DB-->>APP: Commit thành công
    APP-->>U: Đã lưu trên thiết bị
    APP->>SCH: Yêu cầu thử đồng bộ
    Note over SCH: Hệ điều hành quyết định cơ hội chạy
    SCH->>DB: Đọc thao tác chờ
    SCH->>API: Gửi với ID thao tác cố định
    API-->>SCH: Xác nhận hoặc lỗi
    SCH->>DB: Cập nhật trạng thái theo kết quả
    DB-->>APP: Dữ liệu đã thay đổi
    APP-->>U: Cập nhật trạng thái hiển thị
~~~

**Gửi lại an toàn:** timeout không chứng minh máy chủ chưa nhận. Cùng một ý định tạo phiếu cần giữ một ID qua các lần thử; máy chủ phải xử lý yêu cầu trùng một cách idempotent. Không dùng ID mới cho mỗi lần bấm “Thử lại”.

Tệp ảnh và metadata database có thể nằm ở hai hệ thống lưu khác nhau, nên một transaction SQL thường không bảo đảm nguyên tử cho toàn bộ thao tác với tệp. Cần một quy trình ghi tệp tạm, ghi tham chiếu bền vững và dọn tệp mồ côi.

## 9. Tác vụ nền: port nên nói “yêu cầu thử”, không nói “chạy ngay”

Ứng dụng có thể quyết định **khi nào cần đồng bộ**, nhưng Android/iOS quyết định nhiều điều kiện **có thể chạy nền vào lúc nào**. Vì vậy, nên tách:

- **SyncCoordinator ở application:** chọn tác vụ, phân loại lỗi, thực hiện retry theo chính sách, xử lý xung đột.
- **SyncOutbox ở lớp lưu trữ:** giữ công việc và kết quả bền vững.
- **SyncTrigger ở native adapter:** đăng ký một cơ hội xử lý phù hợp với quy định hệ điều hành.

Ví dụ hợp đồng:

~~~kotlin
interface SyncTrigger {
    // Đăng ký yêu cầu thử; không cam kết đã chạy hoặc đã gửi thành công.
    suspend fun requestAttempt(): ScheduleResult
}

sealed interface ScheduleResult {
    data object Accepted : ScheduleResult
    data class Unavailable(val reason: String) : ScheduleResult
}
~~~

**Accepted** chỉ có nghĩa adapter nhận yêu cầu. **Synced** phải được ghi lại ở một luồng khác sau khi máy chủ xác nhận, không xuất hiện chỉ vì WorkManager hoặc scheduler iOS đã chấp nhận lịch.

Trên **Android**, WorkManager phù hợp cho nhiều công việc bền vững có thể trì hoãn và có ràng buộc như trạng thái mạng; một số loại công việc chuyên biệt cần cơ chế khác và phải tuân thủ chính sách phiên bản Android.

Trên **iOS**, BackgroundTasks/BGTaskScheduler dành cho những công việc được hệ thống cho phép và quyết định thời điểm chạy. Với một số loại truyền tệp kéo dài, có thể cân nhắc cơ chế URLSession background theo yêu cầu thực tế. Không có phép ánh xạ một-một bảo đảm mọi worker Android có cùng hành vi trên iOS.

Khi người dùng đang mở ứng dụng, có thể thực hiện một lần gửi trực tiếp nếu điều kiện cho phép. Khi ở nền, UI nên hiển thị “Chờ đồng bộ” hoặc “Sẽ thử lại khi điều kiện thiết bị cho phép”; không hứa “sẽ gửi sau đúng 30 giây” nếu hệ thống không có bảo đảm đó.

## 10. Bảo mật: chính sách ở lõi, cơ chế bảo vệ ở native

| Nhu cầu | Phần có thể độc lập nền tảng | Adapter thực tế |
| --- | --- | --- |
| Đăng nhập lại | Quy tắc phiên hết hạn, điều kiện cho phép thực hiện | Giao diện và API xác thực theo nền tảng |
| Lưu token | Khi nào đọc/ghi/xóa bí mật | Keychain trên iOS; giải pháp sử dụng Android Keystore và kho bảo mật phù hợp |
| Phân quyền nghiệp vụ | Ai có thể sửa hoặc phê duyệt phiếu | UI và các API hệ thống liên quan khi cần |
| Mã hóa dữ liệu nhạy cảm | Loại dữ liệu cần bảo vệ, vòng đời của khóa | Thư viện mã hóa và dịch vụ bảo vệ khóa của nền tảng |
| Đăng xuất | Quy tắc xử lý bản nháp chưa đồng bộ và phiên đăng nhập | Xóa theo kho dữ liệu, tệp và kho bí mật thực tế |

Android Keystore là cơ chế bảo vệ/ quản lý khóa mật mã; nó **không phải kho lưu token với API tương đương hoàn toàn iOS Keychain**. Một interface SecureSecretStore có thể cung cấp các thao tác read/write/delete, nhưng adapter phải lựa chọn cách cất dữ liệu đúng đặc tính hệ điều hành.

Không lưu token, mật khẩu, ảnh riêng tư hay thông tin nhạy cảm trong log nhằm “debug tiện hơn”. Khi app hỗ trợ nhiều tài khoản, cần tách dữ liệu địa phương và xác định rõ số phận của phiếu chưa đồng bộ khi chuyển tài khoản.

## 11. Ranh giới bất đồng bộ và dữ liệu lớn

SDK native có thể dùng callback, delegate hoặc các API bất đồng bộ; framework chung có thể dùng coroutine, promise hoặc stream. Adapter cần chuyển đổi kết quả một cách nhất quán và giữ đúng các ràng buộc:

- **Luồng UI:** picker, dialog xin quyền và thay đổi giao diện được gọi trên luồng/actor tương ứng của nền tảng.
- **I/O:** truy vấn DB, sao chép ảnh, nén tệp, gọi mạng không được khóa giao diện.
- **Cancellation:** hủy thao tác trên màn hình khác với việc hệ điều hành ngắt công việc đồng bộ; không được xem mọi hủy là lỗi mạng.
- **Timeout:** mất phản hồi không đồng nghĩa server chưa xử lý; phải kiểm tra hoặc retry an toàn.
- **Backpressure:** hàng trăm ảnh chờ gửi không được cùng lúc chiếm toàn bộ bộ nhớ hoặc băng thông.
- **Quan sát:** log theo mã tác vụ và trạng thái, không đưa dữ liệu bí mật vào báo cáo lỗi.

Khi dùng bridge hoặc platform channel, tránh chuyển toàn bộ byte ảnh lớn qua nhiều tầng nếu có thể truyền **ID hoặc tham chiếu tệp được adapter quản lý**. Cũng cần xử lý việc callback trở về sau khi màn hình hoặc đối tượng gọi đã bị hủy.

## 12. Không che giấu khác biệt Android và iOS

Ranh giới kiến trúc **không đồng nghĩa hai hệ điều hành có khả năng giống nhau**. Hãy thiết kế hợp đồng khả năng (*capability*) khi chức năng phụ thuộc thiết bị, quyền hoặc phiên bản:

~~~text
CapabilitySnapshot
  cameraHardware: available | unavailable
  cameraPermission: granted | denied | notDetermined
  locationPermission: none | foreground | background
  backgroundSync: bestEffort | unavailable
~~~

Đây là mô hình khái niệm, không phải enum có thể sao chép nguyên vẹn cho mọi SDK. Trong triển khai thật, **có phần cứng**, **được cấp quyền** và **đang thực thi được** là ba điều khác nhau. Ứng dụng có thể hỗ trợ chọn ảnh có sẵn nếu không có camera; có thể cho nhập vị trí thủ công nếu người dùng không cấp quyền vị trí; và luôn phải lưu công việc chờ nếu không có cơ hội chạy nền ngay.

Nếu nghiệp vụ thật sự khác nhau trên từng nền tảng, dùng chính sách hoặc use case riêng phù hợp. Ép mọi thứ vào interface giả vờ giống nhau thường tạo ra bug khó hiểu.

## 13. Native, Flutter, React Native, Kotlin Multiplatform: đặt ranh giới ở đâu?

| Lựa chọn | Lõi dùng chung có thể nằm ở đâu? | Phía native và rủi ro cần kiểm chứng |
| --- | --- | --- |
| Android và iOS native riêng | Hai bộ mã nghiệp vụ theo cùng đặc tả/hợp đồng, hoặc chia sẻ giao thức backend | Tránh lệch quy tắc giữa Kotlin và Swift; kiểm thử hai ứng dụng |
| Kotlin Multiplatform | Kotlin common cho domain, use case, model và port | Adapter theo Android/iOS, tương tác Kotlin–Swift, threading và đóng gói |
| Flutter | Dart cho domain/application và interface; plugin/channel cho SDK | Chất lượng plugin, quyền, vòng đời, kết quả cầu nối và bản build hai nền tảng |
| React Native | JavaScript/TypeScript cho use case và interface; native module cho SDK | Khả năng tương thích module, hiệu năng cầu nối, xử lý file lớn và SDK |

Sự khác nhau giữa công nghệ ảnh hưởng tới **nơi lưu code**, nhưng nguyên tắc trách nhiệm vẫn giữ: logic nghiệp vụ không cần trực tiếp gọi SDK, còn tương tác thiết bị phải được thực hiện và kiểm thử ở nền tảng tương ứng.

Ví dụ, ứng dụng có 90% UI chung vẫn có thể tốn nhiều công sức bảo trì nếu 10% còn lại gồm BLE, định vị nền, camera chuyên dụng và mã hóa dữ liệu. Phải đánh giá chi phí adapter, test, năng lực đội và khả năng cập nhật SDK, không chỉ phần trăm số dòng mã dùng chung.

## 14. Tổ chức mã và thay đổi hợp đồng

Một cấu trúc trách nhiệm mang tính minh họa:

~~~text
mobile-app/
  shared/
    domain/
      inspection/
      validation/
    application/
      usecases/
      ports/
      sync/
    contracts/
      models/
      errors/
  android/
    presentation/
    adapters/
      camera/
      persistence/
      scheduler/
      security/
    composition/
  ios/
    presentation/
    adapters/
      camera/
      persistence/
      scheduler/
      security/
    composition/
  tests/
    common/
    android/
    ios/
~~~

Sơ đồ này **không phải cấu trúc source set bắt buộc** của Gradle, Xcode, Flutter hoặc React Native. Khi triển khai cần tuân theo công cụ build hiện hành và chỉ chia module khi mang lại lợi ích thực.

Các quy tắc giữ ranh giới rõ:

1. Không import API Android/iOS trong domain hoặc những phần được cam kết độc lập nền tảng.
2. Port được xác định bởi **nhu cầu của phần sử dụng**; adapter phụ thuộc vào port để triển khai.
3. Chỉ composition root biết đang sử dụng adapter cụ thể nào.
4. Không truyền đối tượng màn hình, URI/URL tạm, callback native hay exception của SDK vào mô hình nghiệp vụ.
5. Ghi tài liệu ngắn về ý nghĩa kết quả, điều kiện lỗi, quyền sở hữu tệp và mức độ đảm bảo thời gian của từng port quan trọng.
6. Kiểm tra tác động lên cả Android/iOS và fake tests khi thay đổi một hợp đồng chung.

**Khi nâng cấp:** thêm một biến thể kết quả vào sealed interface có thể khiến cả hai adapter và use case cần sửa. Đổi định dạng lưu ngoại tuyến cần migration; thay schema API phải phối hợp với backend; thay cách lưu token có thể yêu cầu đăng nhập lại. Vì vậy, versioning hợp đồng và test hồi quy là trách nhiệm chung của các nhóm.

## 15. Kiểm thử phần dùng chung và phần native theo cùng hợp đồng

| Tầng kiểm thử | Điều cần xác nhận | Ví dụ |
| --- | --- | --- |
| Unit domain | Bất biến không bị vi phạm | Phiếu chưa nhập đủ hạng mục không được hoàn tất |
| Unit application | Cách điều phối và phản ứng với port | Camera bị từ chối quyền thì không gắn ảnh |
| Contract test adapter | Adapter giữ đúng ý nghĩa kết quả | Captured chỉ trả khi ảnh đã có bản lưu bền vững |
| Integration local database | Giao dịch, migration, hàng đợi | Phiếu và outbox cùng commit và khôi phục sau restart |
| Integration API | Timeout, retry, idempotency, xung đột | Mất phản hồi sau server commit không tạo hai phiếu |
| UI test | Phản hồi trạng thái đúng | Không hiện Đã đồng bộ khi chỉ mới lưu trên máy |
| Device test Android/iOS | SDK, quyền, lifecycle, nền và phần cứng | Thu hồi quyền, đổi mạng, kết thúc tiến trình |

Fake adapter giúp kiểm tra **lõi phản ứng thế nào với một kết quả**, nhưng không chứng minh camera thật hoạt động đúng trên thiết bị hoặc worker iOS được lập lịch đúng. Test giả và test thiết bị giải quyết hai câu hỏi khác nhau và đều cần thiết.

### 15.1. Kiểm thử use case của ví dụ Kotlin

Với AddEvidenceWorkflow, một FakeCamera có thể trả từng loại CaptureResult; FakeDraftRepository ghi nhận lời gọi:

- **Cancelled:** không gọi attachEvidence.
- **Denied:** trả NeedsPermission đúng thuộc tính canAskAgain; không thêm ảnh.
- **Captured:** truyền đúng evidence ID tới repository và trả Attached khi ghi thành công.
- **Repository lỗi:** không trả Attached; phải có cách xử lý ảnh đã nhập nhưng chưa gắn.

Những ca này không cần thiết bị thật. Phần adapter vẫn cần kiểm thử quyền, picker, đường dẫn, dung lượng và xử lý tiến trình bị gián đoạn trên cả hai nền tảng.

### 15.2. Ma trận gián đoạn cần thử trên thiết bị

| Tình huống | Kết quả mong đợi |
| --- | --- |
| Người dùng từ chối quyền camera | UI hiển thị lý do và hành động; domain không nhận ảnh giả |
| Ảnh lưu xong, gắn phiếu thất bại | Không báo hoàn tất; có phương án khôi phục/dọn tệp mồ côi |
| Ứng dụng bị kết thúc sau khi ghi bản nháp | Bản nháp và hàng đợi bền vững vẫn tồn tại |
| Máy chủ nhận yêu cầu nhưng client mất phản hồi | Retry với cùng ID; không có phiếu trùng |
| Có hai thiết bị sửa một phiếu | Phát hiện và xử lý xung đột theo quy tắc đã định |
| Không có cơ hội chạy nền | Outbox còn nguyên; UI không hứa đồng bộ ngay |
| Người dùng đăng xuất khi có phiếu chờ | Xử lý theo chính sách bảo mật, không xóa âm thầm |
| Thiết bị thiếu dung lượng | Adapter trả lỗi, không xác nhận dữ liệu đã lưu |

Kiểm tra kết quả **ở cả UI, kho cục bộ và máy chủ**, vì một trạng thái trong bộ nhớ ứng dụng không đủ chứng minh dữ liệu an toàn hoặc đồng bộ đã hoàn tất.

## 16. Những sai lầm thường gặp

**Cho domain nhận Context, Uri, UIImage hoặc UIViewController.** Điều này ràng buộc nghiệp vụ vào SDK, khó tạo fake và khó chuyển nền tảng.

**Một PlatformService chứa mọi thao tác.** Interface quá rộng khiến các thành phần không liên quan phụ thuộc nhau; chia theo trách nhiệm nghiệp vụ và khả năng thực tế.

**Mọi lời gọi chỉ trả true/false.** Người dùng hủy, thiếu quyền, hết dung lượng, hết phiên và xung đột cần phản hồi khác nhau.

**Xem Accepted của scheduler là Synced.** Lập lịch thành công chưa phải gửi thành công; chỉ server có thể xác nhận dữ liệu đã được nhận theo hợp đồng.

**Giữ dữ liệu quan trọng trong trạng thái màn hình.** Hệ điều hành có thể kết thúc tiến trình; cần lưu bền vững.

**Bọc mọi lỗi thành thông báo mất mạng.** Exception do bug, dữ liệu sai và lỗi quyền cần được phân loại thay vì thử lại vô hạn.

**Trừu tượng hóa mọi API dù không cần.** Một wrapper không đem lại giá trị thay thế, test hoặc làm rõ trách nhiệm có thể khiến dự án khó bảo trì hơn.

**Cố che khác biệt Android/iOS.** Quyền, nền, phần cứng và vòng đời có thể khác nhau; phải thể hiện hạn chế trong hợp đồng và UX.

## 17. Quy trình thiết kế ranh giới cho một tính năng mới

Với tính năng “kỹ thuật viên chụp ảnh và nộp phiếu khi có mạng”, có thể đi theo các bước:

1. **Viết yêu cầu quan sát được:** ảnh được lưu trước khi hiển thị đã thêm, phiếu giữ được khi offline và chỉ hiện đã đồng bộ sau xác nhận server.
2. **Xác định domain:** điều kiện phiếu hợp lệ, tối đa số ảnh, định dạng dữ liệu, quy tắc xung đột.
3. **Chia application use case:** thêm ảnh, lưu phiếu, đặt công việc vào outbox, thực hiện sync và xử lý kết quả.
4. **Định nghĩa port:** CaptureEvidencePort, DraftRepository, SyncOutbox, SyncTrigger và các port bảo mật cần thiết.
5. **Chọn mô hình trạng thái/lỗi:** diễn đạt rõ quyền, hủy, không hỗ trợ, lưu lỗi, chờ gửi, xác thực lại và xung đột.
6. **Triển khai adapter Android/iOS:** chọn SDK tương ứng, bảo đảm ý nghĩa hợp đồng và xử lý vòng đời.
7. **Ghép adapter đúng môi trường:** fake cho unit tests; adapter thật cho bản build thiết bị.
8. **Thử các ca rủi ro cao:** mạng ngắt giữa gửi, quyền bị thu hồi, gián đoạn ứng dụng, tệp lớn, lỗi database và lịch chạy nền bị trì hoãn.
9. **Ghi nhận chi phí bảo trì:** nếu một port liên tục buộc adapter có nhiều ngoại lệ, đánh giá lại vị trí ranh giới hoặc tách use case theo khả năng nền tảng.

### Tiêu chí nghiệm thu kiến trúc

Một thiết kế đạt yêu cầu khi:

- Domain và use case cốt lõi chạy unit test mà không cần khởi tạo Android/iOS SDK.
- Interface dùng kiểu nghiệp vụ rõ ràng, không rò rỉ đối tượng SDK.
- Adapter chịu trách nhiệm quyền, tệp, callback, scheduling và ánh xạ lỗi.
- UI phân biệt đã lưu cục bộ, chờ đồng bộ và đã có xác nhận server.
- Khi restart, thay mạng, bị thu hồi quyền hoặc ngắt nền, ứng dụng bảo toàn dữ liệu theo chính sách.
- Những khác biệt thực sự giữa Android/iOS được thể hiện, có kiểm thử trên thiết bị thật.
- Đội có tài liệu ngắn và người chịu trách nhiệm duy trì các adapter thiết yếu.

## 18. Bài tập thực hành

### Bài 1 — Phân loại trách nhiệm

Một ứng dụng cần (a) kiểm tra phiếu có ít nhất một ảnh; (b) yêu cầu quyền camera; (c) đánh dấu đã nộp sau xác nhận server; (d) lưu token; (e) thử gửi khi mạng trở lại; (f) mở màn hình so sánh hai phiên bản xung đột. Hãy chỉ ra phần nào thuộc domain, application, presentation và native adapter. Đặt tên port cần có và mô tả kết quả tối thiểu.

### Bài 2 — Sửa interface bị rò rỉ SDK

Cho hợp đồng chưa phù hợp:

~~~text
UploadInspection(
    androidContext,
    iosViewController,
    photoUri,
    inspectionJson
) -> Boolean
~~~

Hãy thay bằng các port có đầu vào/đầu ra độc lập nền tảng. Giải thích cách quản lý ID ảnh bền vững, hàng đợi gửi, phân loại lỗi và thời điểm xác nhận thành công.

### Bài 3 — Khôi phục khi mất phản hồi

Một phiếu được lưu offline; khi có mạng, máy chủ nhận yêu cầu nhưng phản hồi bị mất và hệ điều hành kết thúc tiến trình. Hãy vẽ luồng từ lúc lưu bản nháp tới lúc khởi động lại, nêu vai trò của outbox, ID thao tác, retry an toàn và mốc chuyển thành Synced.

### Bài 4 — So sánh hai nền tảng

Chọn hai trong các cách native đôi, Flutter, React Native hoặc KMP. Phác thảo nơi đặt CaptureEvidencePort và SyncTrigger, cách triển khai adapter, cùng phương pháp kiểm thử Android/iOS. Nêu ít nhất hai giới hạn hệ điều hành mà mã dùng chung không thể loại bỏ.

<details>
<summary>Gợi ý tự đối chiếu</summary>

1. (a) domain; (b) presentation/adapter; (c) application cùng remote adapter; (d) secret-store port và security adapter; (e) application và native scheduler; (f) application chuẩn bị dữ liệu so sánh, presentation hiển thị.
2. Tách InspectionRepository, EvidenceStorage, SyncOutbox và remote API adapter; lõi nhận InspectionId/EvidenceId thay vì URI hoặc lớp UI. Boolean không thể diễn tả sự khác nhau giữa PendingSync, Synced, NeedsAuthentication và Conflict.
3. Ghi phiếu và outbox trong cùng giao dịch, giữ nguyên ID thao tác qua restart và retry. Server xử lý yêu cầu lặp; chỉ khi có xác nhận phù hợp mới chuyển sang Synced.
4. Mỗi hướng có chỗ đặt interface khác nhau nhưng đều cần xử lý quyền, lifecycle, tệp, chạy nền và quy trình ký/phát hành riêng Android/iOS. Fake test chỉ kiểm tra lõi; device test kiểm tra adapter thật.

</details>

## Tổng kết

Ranh giới giữa mã độc lập nền tảng và mã native giúp giữ **quy tắc nghiệp vụ ổn định** trong khi vẫn sử dụng đúng Android/iOS SDK. Lõi mô tả **ứng dụng muốn làm gì và kết quả nào được đảm bảo**; adapter thực hiện yêu cầu qua các API và giới hạn thực tế của hệ điều hành. Thiết kế tốt cần hợp đồng có ý nghĩa, kết quả/lỗi rõ ràng, trạng thái dữ liệu bền vững, kiểm thử cả hai phía và khả năng thừa nhận những khác biệt không thể xóa bỏ giữa Android và iOS.
