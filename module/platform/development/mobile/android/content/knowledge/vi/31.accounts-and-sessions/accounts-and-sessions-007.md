# Chọn giữ, tạm dừng hoặc xóa dữ liệu khi đăng xuất

Một người dùng ghi chú trên điện thoại khi không có Internet. Ứng dụng sổ tay dùng **Room** để lưu bản nháp và **WorkManager** để đồng bộ lên máy chủ sau này. Khi người dùng bấm **Đăng xuất**, ứng dụng phải quyết định nên **giữ dữ liệu cục bộ**, **tạm dừng việc sử dụng và đồng bộ**, hay **xóa dữ liệu thuộc tài khoản đó khỏi thiết bị**.

Đây không chỉ là thao tác điều hướng về màn hình đăng nhập. Nếu xóa toàn bộ database, một bản nháp chưa đồng bộ có thể mất không khôi phục được. Nếu giữ database nhưng để worker chạy với token của tài khoản khác, ghi chú có thể bị gửi sai người. Nếu giữ dữ liệu mà không khóa quyền truy cập, người dùng tiếp theo trên thiết bị dùng chung có thể đọc được nội dung riêng tư.

Bài thuộc chương **Phiên và tài khoản** của lộ trình **ANDROID_APPLICATION_DEVELOPMENT**: xây dựng Android bằng **Kotlin và Jetpack Compose**, tổ chức UI với ViewModel và luồng dữ liệu, lưu trữ Room, đồng bộ ngoại tuyến qua WorkManager, kiểm thử trên thiết bị, đo hiệu năng và chuẩn bị phát hành Google Play. Trọng tâm của bài là **thiết kế, lựa chọn và kiểm chứng chính sách dữ liệu lúc đăng xuất**, không phải triển khai một SDK đăng nhập cụ thể.

> **Nguyên tắc xuyên suốt:** **Đăng xuất**, **xóa dữ liệu trên thiết bị**, **xóa tài khoản trên máy chủ** và **tạm dừng đồng bộ** là bốn hành động khác nhau. Không được tự coi một hành động đã thực hiện các hành động còn lại. Những ID, số lượng và trạng thái dưới đây là **dữ liệu thực hành giả định**, không phải kết quả chạy trên hệ thống thật.

## 1. Kết quả học tập

Sau bài này, bạn có thể:

1. Phân biệt dữ liệu phiên, bản ghi Room, bản nháp, hàng đợi đồng bộ, tệp đính kèm, cache và dữ liệu trên server.
2. Giải thích vì sao xóa token **không đồng nghĩa** đã xóa dữ liệu người dùng khỏi thiết bị.
3. Giải thích vì sao `WorkManager.cancelAllWorkByTag` **không đủ** để bảo đảm request mạng đã gửi được thu hồi.
4. Tách hai trục chính sách: **giữ/xóa dữ liệu** và **cho phép/tạm dừng truy cập–đồng bộ**.
5. Xác định khi nào nên giữ dữ liệu cục bộ có khóa, tạm dừng hàng đợi pending, hoặc xóa dữ liệu thuộc một tài khoản.
6. Đếm những ghi chú chưa đồng bộ trước khi cho người dùng chọn hành động có thể làm mất dữ liệu.
7. Thiết kế thông báo cảnh báo rõ ràng trước khi xóa bản nháp không có bản sao trên server.
8. Dùng `accountId` ổn định để cô lập dữ liệu người dùng A và B trong Room.
9. Tạo ranh giới giữa **trạng thái session** và **trạng thái đồng bộ** của từng ghi chú.
10. Chặn thao tác ghi, đọc và đồng bộ của tài khoản cũ ngay khi phiên bắt đầu kết thúc.
11. Xử lý thứ tự logout khi WorkManager đã enqueue hoặc đang chạy.
12. Dùng **session generation/epoch** để phát hiện worker cũ và response mạng đến muộn.
13. Xác định lúc nào hủy WorkRequest, giữ pending trong Room và lúc nào có thể enqueue lại sau đăng nhập.
14. Phân biệt khóa dữ liệu cục bộ và mã hóa dữ liệu lưu trên đĩa; không giả định Room tự mã hóa.
15. Xử lý trường hợp offline, token hết hạn, tài khoản chuyển đổi, đăng xuất từ xa và dữ liệu trên nhiều thiết bị.
16. Xây quy trình xóa riêng dữ liệu của tài khoản đã chọn, không xóa nhầm dữ liệu của tài khoản khác.
17. Nhận biết giới hạn của thao tác xóa trên flash storage, bản sao lưu và dữ liệu ngoài sandbox.
18. Viết state machine, policy thuần Kotlin, Room DAO và lớp điều phối logout với lỗi được báo đúng.
19. Thiết kế Jetpack Compose dialog cho lựa chọn giữ/tạm dừng/xóa và xác nhận phá hủy.
20. Tạo ma trận kiểm thử với hai tài khoản, ghi chú đã sync/chưa sync, network offline và worker đang chạy.
21. Phân biệt những gì unit test, Room instrumented test và E2E thiết bị thực có thể chứng minh.
22. Nêu bằng chứng phải có trước khi tuyên bố logout thành công hoặc dữ liệu đã xóa an toàn.

## 2. Tình huống thực hành: hai tài khoản trên một điện thoại

Giả sử thiết bị dùng chung có hai tài khoản thử nghiệm:

| Tài khoản | Ghi chú | Dữ liệu ở Room | Server đã xác nhận? |
| --- | --- | --- | --- |
| **A – user-a** | `a-note-01`: “Kế hoạch tuần” | Có | Có. |
| **A – user-a** | `a-note-02`: “Bản nháp khi đi tàu” | Có | **Chưa**; `pendingSync=true`. |
| **A – user-a** | `a-note-03`: “Đính kèm ngoại tuyến” | Có, có tệp trong app storage | **Chưa**. |
| **B – user-b** | `b-note-01`: “Sổ tay riêng B” | Có | Có. |

Tại thời điểm bắt đầu:

- Tài khoản A đang đăng nhập.
- Tài khoản B đã từng được dùng trên thiết bị này nhưng **không phải phiên đang hoạt động**.
- WorkManager đã có một công việc đồng bộ cho A, và nó có thể đang **ENQUEUED** hoặc **RUNNING**.
- A đang không có mạng hoặc mạng chập chờn.
- Server không chứa `a-note-02` hoặc `a-note-03` theo giả định bài.
- Tệp đính kèm của A là một tệp thực trong vùng lưu trữ của ứng dụng, không chỉ là đường dẫn trong database.

### 2.1. Ba hành động được yêu cầu phân tích

**Trường hợp G – Giữ dữ liệu:** Đăng xuất A, giữ dữ liệu A trong Room/tệp cục bộ theo chính sách; khóa quyền truy cập khi chưa xác thực. B không được xem A. Khi A đăng nhập lại, có thể phục hồi bản nháp.

**Trường hợp P – Tạm dừng:** Dừng quyền truy cập/sync của A, giữ lại các thao tác `pendingSync` để có thể tiếp tục **sau khi A được xác thực lại**. Không âm thầm gửi bằng token của B.

**Trường hợp X – Xóa dữ liệu cục bộ:** Đăng xuất A và xóa **dữ liệu cục bộ thuộc A**, sau bước cảnh báo/xác nhận và theo chính sách sản phẩm. Dữ liệu của B phải được giữ nguyên. Các bản chưa có trên server của A có thể mất vĩnh viễn.

**Quan trọng:** G và P **không nhất thiết loại trừ nhau**. Trong một chính sách an toàn, “giữ dữ liệu của A” thường **đi kèm** “tạm dừng truy cập và đồng bộ của A cho đến khi được xác thực lại”. Bài sẽ dùng hai trục để tránh mô hình hóa sai thành ba enum bao trùm mọi thứ.

## 3. Bốn khái niệm khác nhau khi người dùng bấm Đăng xuất

| Khái niệm | Tác động | Có tự xóa ghi chú Room? |
| --- | --- | --- |
| **Đăng xuất phiên hiện tại** | Ngừng cho ứng dụng sử dụng phiên xác thực đã chọn; điều hướng theo chính sách. | **Không**. |
| **Giữ hoặc xóa dữ liệu cục bộ** | Retention của Room, file, cache/outbox theo một account. | **Có thể**, nếu chọn xóa. |
| **Tạm dừng đồng bộ** | Chặn lịch và worker của tài khoản không còn được phép hoạt động. | **Không**. |
| **Xóa tài khoản trên máy chủ** | Yêu cầu backend thực hiện thủ tục xóa account/data theo quyền và pháp lý. | **Không tự động**; cần quy trình riêng. |

Khi người dùng chỉ nói “Đăng xuất”, tuyệt đối không suy ra họ đồng ý **xóa những bản nháp chưa đồng bộ**. Ngược lại, một ứng dụng trên thiết bị kiosk/doanh nghiệp có chính sách xóa dữ liệu ngay khi logout có thể buộc phải thực hiện xóa; trong trường hợp đó cần giải thích hậu quả và có quy trình quản trị rõ, không tuyên bố mọi người dùng đều có quyền chọn.

### 3.1. “Giữ” cũng không có nghĩa “cho xem tự do”

Nếu giữ Room trên thiết bị dùng chung nhưng màn hình danh sách tiếp tục hiển thị ghi chú A khi B đăng nhập, đó là lỗ hổng cô lập dữ liệu.

Một chính sách giữ phù hợp thường phải làm đồng thời:

1. Không còn phiên A được cấp quyền trong UI.
2. Tầng repository không cho đọc/ghi A nếu phiên hiện tại không cho phép.
3. Worker của A không thể dùng token B hoặc chạy upload khi chưa được phép.
4. Dữ liệu A còn trong thiết bị nhưng **không hiển thị** cho phiên B.
5. Khi A xác thực lại hợp lệ, tầng dữ liệu cho phép truy cập/khôi phục đúng phạm vi.

**Chỉ ẩn nút/menu trong Compose không phải cơ chế bảo vệ dữ liệu.** Ranh giới quyền truy cập phải được xác minh ở session/repository và ở server.

### 3.2. “Tạm dừng” không phải “đã đồng bộ”

Một ghi chú `pendingSync=true` vẫn đang chờ. Tạm dừng WorkManager không được đổi nó thành `pendingSync=false`. Nếu server chưa nhận, không có cơ sở để thông báo “Đã đồng bộ”.

## 4. Hai trục chính sách: retention và quyền hoạt động

Mô hình hóa hai trục thay vì nhồi mọi hành vi vào một biến:

```kotlin
enum class LocalRetention {
    KEEP_ENCRYPTED,
    DELETE_ACCOUNT_LOCAL
}

enum class SignedOutAccess {
    LOCK_UNTIL_REAUTH,
    ALLOW_EXPLICIT_LOCAL_UNLOCK
}

enum class SyncPermission {
    PAUSED,
    ALLOWED_AFTER_AUTH
}

data class LogoutPolicy(
    val retention: LocalRetention,
    val access: SignedOutAccess,
    val syncPermission: SyncPermission
)
```

**Điều kiện của bài:** Một phiên **đã đăng xuất** không được tiếp tục đồng bộ tài khoản cũ chỉ vì mạng trở lại. Do đó `syncPermission=PAUSED` cho trạng thái signed-out; `ALLOWED_AFTER_AUTH` mô tả trạng thái mới **sau khi xác thực thành công**, không được dùng để bỏ qua đăng nhập.

### 4.1. Ba phương án UX khả thi

| Tên hiển thị | Retention | Truy cập sau logout | Đồng bộ khi logout | Khi nào phù hợp? |
| --- | --- | --- | --- | --- |
| **Giữ ghi chú trên thiết bị** | Giữ bản local | Khóa cho đến khi A xác thực lại; hoặc local unlock **riêng** nếu sản phẩm có cơ chế này. | Tạm dừng. | Người dùng có dữ liệu offline quý giá, muốn đăng nhập lại sau. |
| **Tạm dừng và giữ bản nháp** | Giữ note và outbox pending | Khóa cho đến khi A đăng nhập lại. | Tạm dừng và khôi phục lịch có kiểm soát sau reauth. | Đang chuyển tài khoản hoặc logout tạm thời. |
| **Xóa dữ liệu A trên thiết bị** | Xóa theo account | Không còn local A. | Dừng/hủy công việc A. | Thiết bị công cộng, yêu cầu riêng tư/chính sách bắt buộc; đã hiểu hậu quả pending. |

Hai dòng đầu có thể cùng kết quả **giữ + khóa + pause** ở tầng kỹ thuật. Sự khác biệt chủ yếu ở cách người dùng hiểu dữ liệu nào được ưu tiên giữ và lịch phục hồi. **Không tạo hai nhánh code khác nhau chỉ để cùng thực hiện một hành động nhưng báo trạng thái mâu thuẫn.**

### 4.2. Trường hợp nào nên mặc định?

Đối với sổ tay ngoại tuyến có bản nháp chưa lên server, một mặc định có thể bảo vệ dữ liệu là **giữ cục bộ, khóa quyền truy cập, tạm dừng đồng bộ**. Tuy vậy, nếu chính sách tổ chức bắt buộc không giữ dữ liệu sau logout thì mặc định phải tuân thủ chính sách đó và có bước giải thích/biện pháp xử lý bản nháp trước đó.

Không thể chọn một chính sách duy nhất cho mọi sản phẩm: phải xét **thiết bị cá nhân hay dùng chung, mức nhạy cảm dữ liệu, khả năng mã hóa, quy định retention, đồng bộ và quyền của người dùng**.

## 5. Phân loại dữ liệu cần xử lý khi đăng xuất

Không thể thiết kế logout chỉ bằng `authToken = null` nếu app có dữ liệu ở nhiều nơi.

| Nơi lưu | Ví dụ | Giữ thì làm gì? | Xóa thì làm gì? |
| --- | --- | --- | --- |
| **Session/credential store** | Access token, refresh token, session ID | Thường vẫn phải kết thúc/thu hồi credential của phiên logout; không giữ quyền đăng nhập âm thầm. | Xóa/thu hồi credential trong phạm vi cho phép. |
| **Room notes** | Title, body, ID, ownerId | Khóa truy cập, giữ record và pending. | Xóa đúng account sau xác nhận/kiểm tra điều kiện. |
| **Room outbox** | Event tạo/sửa/xóa cần sync | Tạm dừng; giữ transaction lịch sử. | Xóa account-scoped outbox theo policy; cảnh báo mất thay đổi chưa gửi. |
| **WorkManager DB** | WorkRequest, tag, input/output Data | Cancel/pause work không hợp lệ; có thể enqueue lại sau reauth. | Cancel và không enqueue work account cũ nữa. |
| **File trong app storage** | Ảnh, audio, attachments | Khóa truy cập/đảm bảo encryption. | Xóa file của account; xử lý tham chiếu và lỗi file. |
| **Cache ảnh/disk** | Thumbnail, bản xem trước | Không để cache của A hiển thị cho B. | Invalidate/remove đúng phạm vi; tuân thủ API thư viện. |
| **DataStore/preferences** | ID tài khoản, bộ lọc, pending UI, theme | Tách per-account và session; theme chung có thể giữ. | Xóa key thuộc A, tránh xóa cài đặt toàn app. |
| **Android Backup** | Bản sao DB/prefs/file | Đánh giá việc backup có phù hợp với chính sách không. | Xử lý chính sách sao lưu/khôi phục; xóa local không tự xóa backup. |
| **Server** | Ghi chú đã đồng bộ | Thường còn sau logout. | **Không xóa** trừ khi có luồng xóa server riêng được ủy quyền. |

### 5.1. Vì sao phải kiểm tra tệp đính kèm?

Nếu `a-note-03` có file ảnh trong `files/attachments/...`, xóa dòng Room nhưng không xóa file có thể để lại dữ liệu riêng tư. Ngược lại, xóa thư mục chung không kiểm tra ownership có thể xóa cả tệp của B.

Một thiết kế phù hợp dùng vùng lưu trữ **per-account** với ID thư mục an toàn, hoặc lưu metadata ownership rõ để chỉ xóa tệp do app sở hữu. Không lấy một path bất kỳ từ chuỗi người dùng nhập rồi xóa đệ quy.

### 5.2. Tại sao logout không thể tự thu hồi mọi bản sao server?

Dữ liệu đã upload có thể vẫn nằm trên server, thiết bị khác và backup. Một lệnh xóa file Room **không** xóa chúng. “Xóa tài khoản” phải là chức năng khác có xác thực, chính sách retention và kết quả từ server. Nếu thiết bị offline, không thể tuyên bố server đã nhận yêu cầu xóa.

## 6. Đếm các thay đổi chưa đồng bộ trước khi quyết định

Với dữ liệu ví dụ:

- A có `a-note-01` đã sync.
- A có `a-note-02` và `a-note-03` **pending**.
- B có `b-note-01` đã sync.

Thì:

```text
pending(A) = 2
pending(B) = 0
```

**Nếu chọn xóa local A trong lúc offline, hai bản A chưa có trên server có nguy cơ mất vĩnh viễn.** Một dialog chỉ ghi “Đăng xuất?” là không đủ.

### 6.1. DAO đếm pending theo tài khoản

```kotlin
import androidx.room.Dao
import androidx.room.Query

@Dao
interface NotesDao {
    @Query(
        """
        SELECT COUNT(*) FROM notes
        WHERE accountId = :accountId
          AND pendingSync = 1
        """
    )
    suspend fun countPendingNotes(
        accountId: String
    ): Int

    @Query(
        """
        SELECT COUNT(*) FROM sync_outbox
        WHERE accountId = :accountId
          AND completed = 0
        """
    )
    suspend fun countPendingOperations(
        accountId: String
    ): Int
}
```

**Chú ý:** Hai số đếm có thể chồng lấp. Một ghi chú pending có thể tạo nhiều outbox events, nên **không cộng `countPendingNotes + countPendingOperations` rồi nói đó là tổng số ghi chú chưa sync**. Trong ví dụ người dùng, dùng `countPendingNotes` để báo số ghi chú; outbox count là số thao tác phục vụ kỹ thuật.

### 6.2. Cần cảnh báo chính xác hơn khi có thay đổi chưa đồng bộ

Ví dụ nội dung dialog:

> “Có 2 ghi chú chưa đồng bộ của tài khoản A trên thiết bị này. Nếu xóa dữ liệu A ngay bây giờ, những thay đổi chưa được lưu trên máy chủ có thể mất vĩnh viễn. Bạn có thể giữ dữ liệu đã khóa để đăng nhập lại và đồng bộ sau.”

Nếu đây là thiết bị quản lý có policy bắt buộc xóa, UI nên thông báo trước khi logout và nêu cách xử lý được hỗ trợ, ví dụ kết nối để hoàn tất đồng bộ, xuất bản sao theo quyền cho phép hoặc hoãn logout trong phạm vi chính sách. Không hứa chắc “có thể khôi phục từ cloud” khi dữ liệu **chưa từng được upload**.

## 7. Đặc tả quyết định thuần Kotlin

Ta xây chính sách trước rồi mới tích hợp Android. Dữ liệu đầu vào:

```kotlin
enum class LogoutChoice {
    KEEP_LOCAL_LOCKED,
    PAUSE_AND_KEEP_PENDING,
    DELETE_LOCAL
}

data class LogoutFacts(
    val pendingNoteCount: Int,
    val pendingOutboxOperationCount: Int,
    val organizationRequiresPurge: Boolean,
    val localEncryptionAvailable: Boolean
)

sealed interface LogoutDecision {
    data object PauseAndLock : LogoutDecision
    data object KeepEncryptedAndLock : LogoutDecision
    data object NeedsDeletionConfirmation : LogoutDecision
    data class PolicyBlocked(val reason: String) :
        LogoutDecision
}
```

### 7.1. Hàm chọn hành động

```kotlin
fun decideLogout(
    choice: LogoutChoice,
    facts: LogoutFacts
): LogoutDecision {
    require(facts.pendingNoteCount >= 0)
    require(facts.pendingOutboxOperationCount >= 0)

    if (facts.organizationRequiresPurge &&
        choice != LogoutChoice.DELETE_LOCAL
    ) {
        return LogoutDecision.PolicyBlocked(
            "Thiết bị yêu cầu xóa dữ liệu account khi đăng xuất"
        )
    }

    return when (choice) {
        LogoutChoice.KEEP_LOCAL_LOCKED -> {
            if (!facts.localEncryptionAvailable) {
                LogoutDecision.PolicyBlocked(
                    "Không có cơ chế bảo vệ dữ liệu local " +
                        "theo chính sách"
                )
            } else {
                LogoutDecision.KeepEncryptedAndLock
            }
        }

        LogoutChoice.PAUSE_AND_KEEP_PENDING -> {
            if (!facts.localEncryptionAvailable) {
                LogoutDecision.PolicyBlocked(
                    "Không thể giữ bản nháp không được bảo vệ"
                )
            } else {
                LogoutDecision.PauseAndLock
            }
        }

        LogoutChoice.DELETE_LOCAL -> {
            // Phải xác nhận phá hủy trong một bước riêng.
            LogoutDecision.NeedsDeletionConfirmation
        }
    }
}
```

**Điều quan trọng:** Đây là **policy minh họa** cho một sản phẩm yêu cầu mã hóa dữ liệu khi giữ sau logout. Không có phương án “giữ rõ ràng trong database và hy vọng màn hình đã ẩn là đủ”. Nếu tổ chức dùng một threat model khác, sửa quy tắc và test của sản phẩm cho phù hợp.

### 7.2. Khi không có mã hóa phù hợp

`localEncryptionAvailable=false` không nhất thiết có nghĩa thiết bị không có khóa màn hình hoặc app không thể lưu dữ liệu. Nó có nghĩa **ứng dụng chưa có cơ chế bảo vệ dữ liệu retained đủ theo chính sách sản phẩm**. Khi đó không được tự biến KEEP thành “giữ không khóa” mà không thông báo. Cần yêu cầu giải pháp bảo vệ/kiểm tra policy hoặc phương án xóa có ý thức.

### 7.3. Vì sao DELETE vẫn cần xác nhận?

`decideLogout` chỉ trả `NeedsDeletionConfirmation`. Tầng UI/orchestrator phải:

1. Hiển thị phạm vi dữ liệu sắp xóa.
2. Hiển thị `pendingNoteCount` và nguy cơ mất dữ liệu offline.
3. Yêu cầu xác nhận rõ ràng; nếu tổ chức bắt buộc xóa, hiển thị chính sách.
4. **Đọc lại số pending và trạng thái session tại thời điểm commit quyết định** để tránh stale dialog.
5. Thực hiện xóa theo account với cơ chế chặn worker và xác minh hậu điều kiện.

Không gọi thẳng `dao.deleteAll()` chỉ vì radio button vừa chuyển sang “Xóa dữ liệu”.

## 8. Ma trận quyết định theo ngữ cảnh người dùng

| Ngữ cảnh | Có pending? | Quyền giữ data local | Lựa chọn phù hợp | Rủi ro cần giải thích |
| --- | --- | --- | --- | --- |
| Thiết bị cá nhân, A chỉ muốn đăng nhập lại sau | 2 | Có khóa/mã hóa | Giữ, khóa và pause sync. | Nếu mất khóa/không reauth được, dữ liệu retained có thể không mở lại được. |
| Thiết bị dùng chung, A đăng xuất để B sử dụng | 2 | Có policy per-account | Khóa A và pause; B chỉ thấy B. | Leak giữa tài khoản nếu filter/credential sai. |
| Kiosk có policy không giữ dữ liệu sau session | 0 | Không | Xóa local theo A. | Cần xóa cả cache/file/tokens và tránh ảnh hưởng B. |
| Kiosk có policy xóa nhưng A có 2 bản pending | 2 | Không | Cảnh báo; sync/export/hoãn nếu chính sách cho phép, hoặc xóa theo policy đã công bố. | Có thể mất dữ liệu chưa lên server. |
| Mất mạng, A muốn đăng xuất tạm | 2 | Có | Giữ + khóa + pause. | Không thể xác nhận server revocation ngay khi offline. |
| A cần xóa tất cả bản sao cloud | Bất kỳ | Không liên quan trực tiếp | Quy trình **xóa account/server riêng**. | Local delete không đủ để xóa server/backup. |
| Token A hết hạn nhưng note vẫn còn | 2 | Có | Khóa/trạng thái cần reauth, giữ pending. | Worker không được dùng token B. |
| A chuyển sang B ngay | 2 | Có | Đóng gate A, che dữ liệu A, mở B bằng scope riêng. | Async callback của A có thể đến sau khi đã vào B. |

Không dùng một cờ `isLoggedIn` duy nhất để tự động quyết định xóa/giữ/sync: chính sách cần biết **account nào, dữ liệu nào, trạng thái pending và yêu cầu bảo vệ**.

## 9. Cấu trúc Room cô lập theo account

Có hai cách phổ biến:

1. **Một file Room chung, mọi bảng chứa `accountId` và mọi query phải scoped.**
2. **Một file database riêng cho từng account**, với encryption key, cache/file và factory phân vùng phù hợp.

Bài dùng cách (1) để thấy rõ việc xóa đúng account, nhưng trong hệ thống nhiều người dùng dữ liệu nhạy cảm, tách DB hoặc tách khóa theo account có thể giảm nguy cơ cross-account access.

### 9.1. Entity ghi chú có khóa account + noteId

```kotlin
import androidx.room.Entity
import androidx.room.Index

@Entity(
    tableName = "notes",
    primaryKeys = ["accountId", "id"],
    indices = [
        Index(
            value = ["accountId", "updatedAtMillis"],
            name = "idx_notes_account_updated"
        ),
        Index(
            value = ["accountId", "pendingSync"],
            name = "idx_notes_account_pending"
        )
    ]
)
data class NoteEntity(
    val accountId: String,
    val id: String,
    val title: String,
    val body: String,
    val updatedAtMillis: Long,
    val localRevision: Long,
    val pendingSync: Boolean
)
```

Dùng khóa chính ghép `accountId, id` để một ID chỉ được xem là duy nhất **trong phạm vi account** theo hợp đồng ví dụ. Nếu backend cấp ID toàn cục thì khóa khác có thể phù hợp; dù vậy mọi truy vấn vẫn cần kiểm soát account để không lộ dữ liệu.

### 9.2. DAO truy cập có scope

```kotlin
import androidx.room.Dao
import androidx.room.Query
import kotlinx.coroutines.flow.Flow

@Dao
interface ScopedNotesDao {
    @Query(
        """
        SELECT * FROM notes
        WHERE accountId = :accountId
        ORDER BY updatedAtMillis DESC, id DESC
        """
    )
    fun observeNotes(
        accountId: String
    ): Flow<List<NoteEntity>>

    @Query(
        """
        SELECT * FROM notes
        WHERE accountId = :accountId
          AND id = :noteId
        LIMIT 1
        """
    )
    suspend fun findById(
        accountId: String,
        noteId: String
    ): NoteEntity?

    @Query(
        """
        SELECT COUNT(*) FROM notes
        WHERE accountId = :accountId
          AND pendingSync = 1
        """
    )
    suspend fun countPending(
        accountId: String
    ): Int

    @Query(
        """
        DELETE FROM notes
        WHERE accountId = :accountId
        """
    )
    suspend fun deleteAccountNotes(
        accountId: String
    ): Int
}
```

**Quan trọng:** Hàm `deleteAccountNotes` là **primitive phá hủy**. Nó không phải thứ UI được tự gọi khi bấm “Đăng xuất”; cần điều phối policy, pending confirmation, gate phiên, WorkManager, file attachments, outbox và kiểm tra kết quả. Nếu chỉ xóa notes mà quên bảng phụ thì còn rác dữ liệu.

### 9.3. Test account isolation

Với fixture A/B:

```text
A: a-note-01, a-note-02, a-note-03
B: b-note-01
```

Sau khi xóa **local A**, kết quả mong đợi:

```text
Query account=A → 0 note
Query account=B → b-note-01 vẫn nguyên vẹn
```

Nếu dùng `RoomDatabase.clearAllTables()` ở đây, B cũng mất. Với database dùng chung, **không gọi clearAllTables cho logout một account**.

### 9.4. Không chỉ kiểm tra owner ở phía UI

Một ViewModel list có thể vô tình giữ Flow cũ của A khi người dùng đổi sang B. Việc Text hiển thị “B” không tự khiến Flow A được hủy.

Ở repository/UI:

- Khi session đổi, dùng `flatMapLatest` hoặc tạo scope ViewModel mới cho account hiện tại.
- Không đặt `accountId` là hằng số toàn app không thay đổi.
- Không cache `Flow<List<Note>>` của A dưới một key không chứa account.
- Kiểm tra ở data access layer rằng session thực sự được phép đọc account đó.
- Ở server, xác thực quyền thực từ credential; filter SQL client không thay thế phân quyền backend.

## 10. Tách trạng thái phiên khỏi dữ liệu và đồng bộ

Một state machine minh họa:

```kotlin
sealed interface SessionState {
    data class SignedIn(
        val accountId: String,
        val generation: Long
    ) : SessionState

    data class SigningOut(
        val accountId: String,
        val generation: Long
    ) : SessionState

    data object SignedOut : SessionState
}
```

Mỗi lần đăng nhập/chuyển phiên có **generation tăng đơn điệu**, dùng để phát hiện callback/worker từ phiên trước.

```mermaid
stateDiagram-v2
    [*] --> SignedOut
    SignedOut --> SignedInA: Xác thực A thành công
    SignedInA --> SigningOutA: Bấm đăng xuất
    SigningOutA --> SignedOut: Đóng gate + xử lý dữ liệu
    SignedOut --> SignedInB: Xác thực B thành công
    SignedInB --> SigningOutB: Bấm đăng xuất
    SigningOutB --> SignedOut: Đóng gate + xử lý dữ liệu
```

Đây là sơ đồ **trạng thái UI/ứng dụng**. Một phiên logout có thể có các bước cleanup chạy sau khi UI không còn cho truy cập A. Không được giữ trang A hiển thị tới khi tất cả file bị xóa nếu hệ thống đã thu hồi quyền truy cập.

### 10.1. Một cờ `syncPaused` phải bền vững

Không chỉ giữ:

```kotlin
var isSyncPaused = false
```

trong ViewModel. Khi process chết rồi WorkManager khởi tạo lại sau đó, biến RAM biến mất. Cần lưu trạng thái permission/generation mà Worker có thể kiểm tra lại từ kho bền vững (ví dụ Room account gate) trước khi làm việc.

### 10.2. Account gate nằm ở data layer

Ví dụ bảng điều khiển per-account:

```kotlin
import androidx.room.Entity
import androidx.room.PrimaryKey

@Entity(tableName = "account_gate")
data class AccountGateEntity(
    @PrimaryKey val accountId: String,
    val generation: Long,
    val syncAllowed: Boolean,
    val accessAllowed: Boolean
)
```

Khi logout:

```text
A: syncAllowed = false
   accessAllowed = false
   generation = generation + 1
```

Khi A đăng nhập lại hợp lệ:

```text
A: generation tăng tiếp
   accessAllowed = true
   syncAllowed = true (chỉ nếu policy/auth cho phép)
```

**Không xem các boolean này là lớp bảo mật duy nhất.** Ứng dụng cần bảo vệ credential/keys, kiểm soát dữ liệu lưu trữ, khóa UI và xác thực phía server. Gate giúp các thành phần async phối hợp đúng phiên và không dùng kết quả cũ.

## 11. Thứ tự logout: khóa trước, dọn dẹp sau

Một trình tự có thể kiểm thử được:

```mermaid
flowchart TD
    A["User chọn logout policy"] --> B{"Có bản chưa sync và chọn xóa?"}
    B -- Có --> C["Hiển thị cảnh báo + xác nhận phá hủy"]
    B -- Không --> D["Bắt đầu logout"]
    C --> D
    D --> E["Khóa UI/repository của account A"]
    E --> F["Room: đóng gate A, tăng generation"]
    F --> G["Hủy/suspend WorkManager tag A"]
    G --> H["Kết thúc/loại credential phiên A"]
    H --> I{"Chọn DELETE_LOCAL?"}
    I -- Không --> J["Giữ Room/outbox/attachments bảo vệ"]
    I -- Có --> K["Xóa local A theo phạm vi, xác minh"]
    J --> L["SignedOut hoặc chọn B"]
    K --> L
```

**Điểm then chốt:** Gate dữ liệu bền vững và session UI phải được vô hiệu hóa **trước** khi worker cũ có cơ hội dùng credential mới hoặc render dữ liệu cũ. Không có một transaction duy nhất bảo đảm nguyên tử giữa Room, WorkManager, Android Keystore, DataStore và mạng; dùng quy trình nhiều bước có thứ tự, chặn truy cập, khả năng retry cleanup và hậu điều kiện rõ.

### 11.1. Giai đoạn A — Lựa chọn chính sách

Đọc trạng thái pending và tổ chức policy. Nếu chọn DELETE, yêu cầu xác nhận rõ. Nếu số pending thay đổi trước khi commit, kiểm tra lại; không đưa ra cảnh báo “0 ghi chú pending” dựa trên bản đếm vài phút trước.

### 11.2. Giai đoạn B — Vô hiệu hóa quyền truy cập trước

- Ngăn thao tác UI mới cho A.
- Vô hiệu hóa API đọc/ghi A ở repository, không chỉ che màn hình.
- Ghi account gate `accessAllowed=false`, `syncAllowed=false` và tăng generation.
- Cập nhật session holder bền vững/bộ nhớ để không còn phiên A active.
- Nếu B được đăng nhập tiếp, mở B bằng generation/session riêng.

**Cảnh báo race:** Chỉ chuyển `SessionState.SignedOut` trong ViewModel mà không ghi gate bền vững sẽ không đủ nếu một Worker chạy trong tiến trình khác/thời điểm khác.

### 11.3. Giai đoạn C — Dừng công việc A

- Cancel work có tag riêng của A, không cancel tất cả work của ứng dụng.
- Worker đang chạy phải tôn trọng cancellation.
- Worker phải đọc account gate và xác thực lại owner trước khi gửi.
- Có thể chờ `Operation.result` của yêu cầu cancel trong luồng nền phù hợp, nhưng nó **không chứng minh** request HTTP trước đó chưa tới server.

### 11.4. Giai đoạn D — Xử lý credential

- Thu hồi credential phía server nếu online và API hỗ trợ; nếu offline, không tuyên bố server đã revoke.
- Xóa/khóa credential local theo chính sách, không đưa token vào WorkManager Data.
- Nếu ứng dụng có multi-account login, phân biệt credential của A và B; không làm ảnh hưởng B nếu chỉ logout A.
- Đừng nhầm một lỗi revoke API với lý do giữ quyền truy cập local của A vô thời hạn; có thể kết thúc phiên local trước và báo trạng thái revoke server riêng theo policy.

### 11.5. Giai đoạn E — Giữ hay xóa dữ liệu

Với **KEEP/PAUSE**:

- Giữ bản nháp/outbox/attachments A.
- Khóa hoặc mã hóa theo policy.
- Không thực hiện upload A khi signed out.
- Khi A reauth, kiểm tra đúng account/keys, mở gate mới và phục hồi work từ pending/outbox.

Với **DELETE_LOCAL**:

- Xóa notes/outbox/attachments/cache **của A**.
- Giữ B.
- Kiểm tra đường dẫn file đúng account và xử lý lỗi xóa từng file.
- Xóa/khóa key thích hợp nếu kiến trúc mã hóa per-account.
- Ghi kết quả thực: **đã xóa dữ liệu cục bộ**, không phát biểu đã xóa account/cloud.

### 11.6. Khi cleanup một phần thất bại

Nếu UI đã chặn A nhưng xóa file attachment thất bại, **không mở lại quyền đọc A** chỉ để hoàn tất cleanup. Duy trì trạng thái **logout đã khóa truy cập, cleanup chưa hoàn tất**, cho phép retry an toàn bằng công việc nội bộ phù hợp và theo chính sách dữ liệu của sản phẩm.

Không báo “Đã xóa mọi dữ liệu A” nếu vẫn còn tệp chưa xử lý. Nếu yêu cầu compliance buộc xóa đầy đủ, cần xử lý lỗi rõ ràng và theo dõi trạng thái cleanup.

## 12. WorkManager: cancellation là cần thiết nhưng không đủ

Một WorkRequest có thể đang:

- `ENQUEUED`: chờ network.
- `RUNNING`: đã bắt đầu network request.
- `BLOCKED`: chờ prerequisite.
- `SUCCEEDED`, `FAILED` hoặc `CANCELLED`.

Khi logout A, ta có thể hủy các công việc sync của A theo tag riêng.

### 12.1. Tag đồng bộ theo account

```kotlin
import androidx.work.OneTimeWorkRequestBuilder
import androidx.work.WorkManager

fun syncTag(accountId: String): String =
    "notes-sync-account:" + accountId

fun enqueueAccountSync(
    manager: WorkManager,
    accountId: String
) {
    val work = OneTimeWorkRequestBuilder<NotesSyncWorker>()
        .addTag(syncTag(accountId))
        .build()

    manager.enqueue(work)
}

fun requestCancelAccountSync(
    manager: WorkManager,
    accountId: String
) = manager.cancelAllWorkByTag(syncTag(accountId))
```

**`NotesSyncWorker` là class giả định** của ứng dụng, không được định nghĩa ở đoạn code này. Mẫu dùng tag để dễ nhận diện và cancel, nhưng bản phát hành thật phải kết hợp **unique work**/outbox, constraints mạng, phân vùng account và DI phù hợp. Không dùng email/token/body note làm tag; `accountId` nên là ID kỹ thuật không chứa thông tin cá nhân nhạy cảm.

### 12.2. Một hạn chế quan trọng của cancel

Hãy xét:

```text
t0   Worker A gửi PUT /notes/a-note-02
t1   Người dùng bấm Đăng xuất A
t2   App gọi cancelAllWorkByTag(A)
t3   Request t0 có thể đã tới máy chủ và được xử lý
t4   Callback response đến muộn hoặc bị hủy
```

Cancel WorkManager chỉ tác động **việc điều phối/cancellation của app**, không hứa server rollback request đã tới. Vì vậy cần:

1. API idempotent và kiểm tra quyền token/server.
2. Worker không được dùng credential của B để gửi dữ liệu A.
3. Kiểm tra generation và revision trước khi ghi kết quả về Room.
4. Không đánh dấu pending=false chỉ vì callback từ work cũ trả 200 sau logout.
5. Khi A reauth, thực hiện reconciliation theo server và pending local, không tự giả định request cũ chắc chắn thành công hay chắc chắn thất bại.

### 12.3. Không hủy tất cả work của app để logout A

`WorkManager.cancelAllWork()` có thể dừng cả công việc không liên quan như đồng bộ B, tải dữ liệu công khai hoặc maintenance. Với multi-account, chỉ hủy đúng tag/unique work của A theo policy. Nếu dùng unique work chứa accountId, cần có naming rõ và test việc chuyển A→B.

### 12.4. “Pause” không phải một trạng thái WorkManager mặc định

WorkManager không có API “pause work và tự resume chính xác vào byte đã upload dở” cho mọi Worker. Tạm dừng là **chính sách ứng dụng**: đóng sync gate, cancel/không enqueue work không còn hợp lệ, giữ pending/outbox trong Room, rồi tạo công việc mới khi đủ điều kiện.

Với upload file lớn, phải có protocol resume/chunk riêng nếu muốn tiếp tục từ vị trí đã gửi; không được suy ra WorkManager tự hỗ trợ điều đó.

## 13. Worker chống chạy nhầm account sau logout

Worker phải lấy account scope từ input kỹ thuật và xác nhận quyền sử dụng phiên **tại thời điểm chạy**. Không dùng “token đang hoạt động của app” mà bỏ qua account của WorkRequest.

### 13.1. Kiểu dữ liệu gate và repository

```kotlin
data class SyncGateSnapshot(
    val accountId: String,
    val generation: Long,
    val syncAllowed: Boolean
)

interface AccountAccess {
    suspend fun getGate(
        accountId: String
    ): SyncGateSnapshot?

    suspend fun findAuthorizedCredential(
        accountId: String,
        generation: Long
    ): String?
}
```

`findAuthorizedCredential` là abstraction. Trong app thật nó đọc credential từ một store bảo vệ phù hợp, xác minh credential thuộc **đúng account và generation**, và có thể trả null khi tài khoản logout. **Không log giá trị credential hoặc đưa nó vào WorkManager Data.**

### 13.2. Worker kiểm tra gate trước khi gọi mạng

```kotlin
import android.content.Context
import androidx.work.CoroutineWorker
import androidx.work.WorkerParameters
import kotlinx.coroutines.CancellationException
import java.io.IOException

class ScopedNotesSyncWorker(
    appContext: Context,
    params: WorkerParameters,
    private val accountAccess: AccountAccess,
    private val upload: suspend (
        String,
        String
    ) -> Unit
) : CoroutineWorker(appContext, params) {

    override suspend fun doWork(): Result {
        val accountId =
            inputData.getString("account_id")
                ?: return Result.failure()

        val gate = accountAccess.getGate(accountId)
            ?: return Result.success()

        if (!gate.syncAllowed) {
            // Pause là chính sách, note vẫn pending.
            return Result.success()
        }

        val credential =
            accountAccess.findAuthorizedCredential(
                accountId,
                gate.generation
            ) ?: return Result.success()

        return try {
            upload(accountId, credential)
            // Đoạn mẫu KHÔNG tự đánh dấu note synced.
            // Implementation thật kiểm tra gate/revision và
            // server ACK trước khi ghi Room.
            Result.success()
        } catch (cancel: CancellationException) {
            throw cancel
        } catch (e: IOException) {
            Result.retry()
        }
    }
}
```

**Đoạn code này là skeleton để học kiểm tra gate**, không phải Worker production hoàn chỉnh: constructor có dependency riêng cần `WorkerFactory`/DI; `upload` phải dùng đúng endpoint/owner, kiểm tra session ở thời điểm có thể, và phần ghi synced phải có điều kiện. Một request in-flight vẫn có thể đến server sau logout; server credential revocation và client-side post-ACK guard là tầng phòng vệ bổ sung.

### 13.3. Lưu ý race giữa kiểm tra gate và gửi mạng

Mặc dù worker thấy `syncAllowed=true` ở t0, người dùng có thể logout ở t1 **trước khi network request bắt đầu**. Đây là một lỗi time-of-check/time-of-use nếu code giả định gate không đổi.

Cách giảm rủi ro:

- Quản lý account/session generation tại data layer bền vững.
- Giới hạn vùng cạnh tranh bằng cơ chế phối hợp thực thi và cancellation.
- Kiểm tra gate càng sát trước khi gửi càng tốt.
- Không tái sử dụng bearer token của account khác.
- Xác minh gate/generation **ngay trước khi cập nhật Room sau server ACK**.
- Dùng server-side revoke/short-lived access token theo chính sách.
- Với yêu cầu bảo mật rất nghiêm ngặt, phải thiết kế giao thức backend để ngăn các request cũ không còn hợp lệ; client không thể tự hoàn tác side effect đã được server chấp nhận.

**Không tuyên bố có thể tuyệt đối ngăn mọi request cũ bằng một lệnh cancel**; đó là giới hạn mạng thực tế.

## 14. Kiểm tra generation trong thao tác ghi kết quả

Giả sử Worker A được tạo khi `generation=12`. Trong lúc upload, logout tăng gate A lên **13** và tắt sync. Nếu response tới muộn, Room không được nhận lệnh “đã đồng bộ” từ phiên 12.

### 14.1. DAO cập nhật có điều kiện

```kotlin
import androidx.room.Dao
import androidx.room.Query

@Dao
interface SyncAcknowledgementDao {

    @Query(
        """
        UPDATE notes
        SET pendingSync = 0
        WHERE accountId = :accountId
          AND id = :noteId
          AND localRevision = :sentRevision
          AND pendingSync = 1
          AND EXISTS (
              SELECT 1 FROM account_gate
              WHERE account_gate.accountId = :accountId
                AND account_gate.generation =
                    :expectedGeneration
                AND account_gate.syncAllowed = 1
          )
        """
    )
    suspend fun markSyncedIfAuthorized(
        accountId: String,
        noteId: String,
        sentRevision: Long,
        expectedGeneration: Long
    ): Int
}
```

Trả về:

- **1**: bản ghi đúng owner/note/revision, gate vẫn cho sync ở generation đó; có thể đánh dấu local đã ACK.
- **0**: ít nhất một điều kiện không khớp — account đã logout, note đã được sửa, note đã bị xóa hoặc đã sync trước. Phải phân loại bằng đọc dữ liệu hiện tại, **không tự báo “sửa thành công”**.

### 14.2. Vì sao thêm `localRevision`?

Nếu A sửa `a-note-02` từ revision 4 lên revision 5 trong lúc worker đang gửi revision 4, một ACK cho revision 4 **không được xóa pending của revision 5**.

Kiểm tra cả **account generation** và **note revision**:

```text
Worker A generation=12, note revision=4
                   │
                   ▼
Logout A → generation=13, syncAllowed=false
Người dùng sửa trước khi logout? note revision=5
                   │
                   ▼
Server ACK revision 4 đến muộn
  → UPDATE WHERE generation=12 AND revision=4
  → affected rows = 0
  → note revision=5 giữ pending
```

Hai số có mục đích khác nhau:

- `generation` bảo vệ **quyền của phiên**.
- `localRevision` bảo vệ **phiên bản nội dung ghi chú**.

### 14.3. Điều không tự giải quyết

Dù Room không bị đánh dấu synced, server **có thể đã nhận** revision cũ. Khi A đăng nhập lại, cần đối chiếu trạng thái server và note local để quyết định upload lại, lấy revision mới hoặc giải quyết conflict. Không coi dữ liệu local và server luôn đồng nhất sau một logout có upload đang chạy.

## 15. Mã hóa, khóa dữ liệu và giới hạn xóa thực tế

Nếu ứng dụng tuyên bố “giữ ghi chú trên thiết bị nhưng khóa sau logout”, phải có cơ chế bảo vệ phù hợp threat model. **Room không tự mã hóa nội dung SQLite** chỉ vì ứng dụng dùng `@Database`.

### 15.1. Những lớp bảo vệ khác nhau

| Cơ chế | Bảo vệ điều gì? | Không tự bảo vệ điều gì? |
| --- | --- | --- |
| Android app sandbox | Giới hạn ứng dụng khác truy cập vùng dữ liệu riêng. | Không đủ nếu app tự hiển thị dữ liệu A cho B. |
| Khóa màn hình/Android file-based encryption | Bảo vệ ở cấp thiết bị theo điều kiện hệ điều hành. | Không tự phân quyền giữa hai tài khoản trong cùng app. |
| Android Keystore | Quản lý khóa mật mã trong hệ thống/thiết bị phù hợp. | Không tự biến mọi database Room thành file mã hóa. |
| Mã hóa per-account ở tầng dữ liệu/DB | Có thể giúp bảo vệ nội dung giữ sau logout. | Cần quản lý khóa, backup, rotate/recovery đúng; không tự xử lý server sync. |
| Account gate + repository checks | Chặn đường đọc/ghi trong logic app. | Không thay thế encryption/key lifecycle và server authorization. |

### 15.2. “Xóa key” không phải phép màu

Nếu dùng mã hóa tách khóa theo account và key được quản lý đúng, làm mất khả năng truy cập khóa có thể là một phần của **cryptographic erasure** theo threat model. Nhưng:

- Phải chắc chắn không còn bản sao key đang được lưu ở nơi khác.
- Backup/snapshot, bản copy dữ liệu và tệp đính kèm có thể dùng khóa khác.
- Xóa khóa trước khi đã xử lý các yêu cầu dữ liệu có thể khiến những bản pending không thể khôi phục.
- Không được hứa “không thể phục hồi tuyệt đối” với mọi công nghệ lưu trữ, forensic hoặc bản sao ngoài thiết bị.

### 15.3. Android Backup và khôi phục

Nếu app cho phép backup dữ liệu:

- Cần biết Room DB, DataStore, tệp ghi chú và cache có được đưa vào backup không.
- Chính sách giữ/xóa local phải xem xét những bản backup đã tồn tại.
- Không giả định xóa local sẽ xóa bản sao lưu cloud.
- Nếu thiết bị mới khôi phục dữ liệu, ứng dụng phải kiểm tra account/key và không tự hiển thị A khi B đang đăng nhập.
- Với dữ liệu nhạy cảm, thiết kế backup exclusions và key recovery phù hợp; đừng lưu khóa mã hóa trong cùng backup với ciphertext mà không có biện pháp bảo vệ.

### 15.4. Xóa file flash không bảo đảm forensic erase

Xóa record SQLite/file có thể làm nội dung không còn truy cập qua app, nhưng không thể hứa mọi byte từng ghi trên flash đã bị ghi đè vật lý. Với yêu cầu xóa nghiêm ngặt, dùng thiết kế encryption/key lifecycle và policy có kiểm chứng.

**Không ghi “xóa vĩnh viễn mọi nơi” nếu thao tác chỉ là `DELETE FROM notes WHERE accountId = :id`.**


## 16. Quy trình xóa account A mà vẫn giữ account B

Giả sử chọn DELETE_LOCAL A sau cảnh báo. Cần xử lý:

1. Đóng gate A, ẩn dữ liệu A khỏi UI.
2. Hủy/suspend sync work A.
3. Kết thúc credential A theo chính sách.
4. Xác nhận nguy cơ của pending A.
5. Xóa record `notes` và `sync_outbox` của A theo transaction Room phù hợp.
6. Xóa file đính kèm/cache có ownership A và các chỉ mục metadata tương ứng.
7. Xử lý khóa mã hóa A và dữ liệu phụ trợ theo policy.
8. Kiểm tra A không còn dữ liệu local cần xóa, B vẫn nguyên.
9. Ghi kết quả cleanup thành công/chưa hoàn tất một cách an toàn.

### 16.1. Room transaction cho bảng thuộc A

```kotlin
import androidx.room.Dao
import androidx.room.Query
import androidx.room.Transaction

@Dao
interface AccountCleanupDao {

    @Query(
        """
        DELETE FROM sync_outbox
        WHERE accountId = :accountId
        """
    )
    suspend fun deleteOutbox(accountId: String)

    @Query(
        """
        DELETE FROM notes
        WHERE accountId = :accountId
        """
    )
    suspend fun deleteNotes(accountId: String)

    @Transaction
    suspend fun deleteAccountRows(
        accountId: String
    ) {
        deleteOutbox(accountId)
        deleteNotes(accountId)
    }
}
```

**Giả định:** bảng `sync_outbox` có `accountId`, các bảng liên quan khác đã được xử lý, và trigger/foreign key của schema phù hợp. Nếu có nhiều bảng, thêm chúng vào transaction hoặc sử dụng các ràng buộc/ON DELETE CASCADE có kiểm tra theo account.

**Không xóa note trước mà bỏ sót outbox có FK ngược, attachment metadata hoặc search index.** Trình tự và cascade phụ thuộc schema thật.

### 16.2. Transaction Room không bao gồm file và WorkManager

`@Transaction` đảm bảo các lệnh SQL trên database liên quan hoạt động theo giao dịch, nhưng **không thể** đưa lệnh xóa file, KeyStore hoặc WorkManager cancel vào cùng transaction SQLite.

Một cleanup bền vững có thể lưu **trạng thái kế hoạch xóa** hoặc tombstone account, rồi tiếp tục idempotently khi app khởi động lại nếu process chết giữa chừng. Không bao giờ vì lỗi xóa một file mà quay lại mở quyền truy cập A theo mặc định.

### 16.3. Hậu điều kiện cần assert

```text
count(notes where accountId=A) = 0
count(sync_outbox where accountId=A) = 0
attachments/cache thuộc A = đã xử lý theo policy
credential A = không còn hiệu lực local
WorkManager A = không còn work được phép upload
count(notes where accountId=B) = 1
B / b-note-01 = dữ liệu gốc không đổi
```

Nếu mới thỏa hai dòng đầu thì chỉ được nói **đã xóa các record Room A**, không được nói toàn bộ dữ liệu local A đã bị xóa.

## 17. Điều phối đăng xuất bằng một lớp riêng

Một Composable không nên trực tiếp gọi `deleteAccountNotes`, `cancelAllWorkByTag` và `removeToken` theo các thứ tự khác nhau. Hãy gom quy trình vào lớp **LogoutCoordinator** ở tầng ứng dụng, với policy và collaborator rõ ràng.

### 17.1. Hợp đồng đầu vào và kết quả

```kotlin
enum class LogoutMode {
    KEEP_LOCKED,
    DELETE_LOCAL
}

data class ConfirmedLogout(
    val accountId: String,
    val mode: LogoutMode,

    // Số pending mà người dùng đã được thông báo.
    val acknowledgedPendingNotes: Int,

    // Chỉ true sau bước xác nhận xóa riêng.
    val confirmedLocalDeletion: Boolean
)

sealed interface LogoutOutcome {
    data object KeptAndLocked : LogoutOutcome
    data object LocalDataRemoved : LogoutOutcome

    data class NeedsFreshConfirmation(
        val currentPendingNotes: Int
    ) : LogoutOutcome

    data class PartialCleanup(
        val reasonCode: String
    ) : LogoutOutcome

    data object WrongAccount : LogoutOutcome
}
```

Định nghĩa interface cho từng phạm vi thao tác:

```kotlin
interface LogoutSessionStore {
    suspend fun activeAccountId(): String?
    suspend fun detachLocalSession(accountId: String)
}

interface LogoutGateStore {
    // Đóng quyền ngay trong Room, tăng session generation.
    suspend fun sealAccount(accountId: String)
}

interface LogoutPendingReader {
    suspend fun countPendingNotes(accountId: String): Int
}

interface LogoutWorkController {
    // Dừng/yêu cầu hủy work của đúng account.
    suspend fun stopAccountWork(accountId: String)
}

interface LogoutCredentialStore {
    suspend fun removeAccountCredentials(accountId: String)
}

interface LogoutLocalPurger {
    // Phải xóa notes, outbox, attachments, cache...
    // và trả về khi các bước thuộc hợp đồng hoàn tất.
    suspend fun purgeAccount(accountId: String)
}
```

Những interface này **không tự có implementation** từ Android SDK. Ứng dụng cung cấp adapter Room, WorkManager, credential storage và file storage cụ thể. Tách chúng cho phép unit test orchestration mà không xóa dữ liệu người dùng.

### 17.2. Ví dụ lớp điều phối

```kotlin
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock

class LogoutCoordinator(
    private val sessions: LogoutSessionStore,
    private val gates: LogoutGateStore,
    private val pending: LogoutPendingReader,
    private val work: LogoutWorkController,
    private val credentials: LogoutCredentialStore,
    private val local: LogoutLocalPurger
) {
    private val mutex = Mutex()

    suspend fun logout(
        command: ConfirmedLogout
    ): LogoutOutcome = mutex.withLock {
        if (sessions.activeAccountId() != command.accountId) {
            return@withLock LogoutOutcome.WrongAccount
        }

        // Đóng quyền bền vững trước các side effect khác.
        gates.sealAccount(command.accountId)

        val nowPending =
            pending.countPendingNotes(command.accountId)

        if (command.mode == LogoutMode.DELETE_LOCAL &&
            (!command.confirmedLocalDeletion ||
             nowPending != command.acknowledgedPendingNotes)
        ) {
            // Gate vẫn đóng; UI chỉ có thể xác nhận lại
            // hoặc chọn giữ. Không tự mở lại quyền.
            return@withLock LogoutOutcome
                .NeedsFreshConfirmation(nowPending)
        }

        // UI/data layer không còn phiên cũ hoạt động.
        sessions.detachLocalSession(command.accountId)

        try {
            work.stopAccountWork(command.accountId)
            credentials.removeAccountCredentials(
                command.accountId
            )

            when (command.mode) {
                LogoutMode.KEEP_LOCKED ->
                    LogoutOutcome.KeptAndLocked

                LogoutMode.DELETE_LOCAL -> {
                    local.purgeAccount(command.accountId)
                    LogoutOutcome.LocalDataRemoved
                }
            }
        } catch (cancel: CancellationException) {
            throw cancel
        } catch (error: Exception) {
            // Không khôi phục access mặc định sau lỗi cleanup.
            LogoutOutcome.PartialCleanup(
                reasonCode = "LOGOUT_CLEANUP_INCOMPLETE"
            )
        }
    }
}
```

**Giới hạn minh bạch:** Đây là kiến trúc ví dụ trong một tiến trình. `Mutex` chỉ tuần tự hóa các lời gọi qua **cùng instance** coordinator; nó không thay thế transaction Room, cơ chế lock liên tiến trình hoặc sự phân xử với worker đã gửi HTTP. Với app thật, account gate bền vững, quyền truy cập trong repository, cleanup idempotent và policy phục hồi là những phần **bắt buộc** để tránh race.

### 17.3. Lưu ý về trình tự và lỗi

- Nếu `gates.sealAccount` lỗi, không thể báo “A đã bị khóa an toàn”; phải xử lý tại tầng gọi và ngăn UI tiếp tục truy cập dữ liệu nhạy cảm.
- Nếu số pending thay đổi so với dialog, trả `NeedsFreshConfirmation` và **giữ gate đã đóng**. UI phải giải thích trạng thái “Đang chờ xác nhận lại” chứ không tiếp tục hiển thị dữ liệu A.
- Nếu `work.stopAccountWork` lỗi, bước sau có thể chưa thực hiện. `PartialCleanup` là trạng thái trung thực; phải có retry/reconciliation.
- Trong một hệ thống bảo mật hơn, việc kết thúc local credential có thể được thực hiện ngay trước hoặc phối hợp với yêu cầu cancel. Dù theo thứ tự nào, **đóng gate và chặn phiên trước** mới là điểm chặn async.
- Không dùng tên `purgeAccount` cho một hàm thực tế chỉ xóa một bảng Room.
- Khi cleanup kéo dài, không làm trên main/UI thread; đây là suspend orchestration, còn adapters dùng dispatcher/IO phù hợp.
- Một ứng dụng có yêu cầu logout ngay cả khi người dùng từ chối xóa có thể chọn **giữ + khóa** (nếu được policy cho phép), thay vì âm thầm xóa.

### 17.4. Tại sao lỗi cleanup không được mở lại phiên?

Giả sử:

```text
A được khóa
  → Work A đã bị cancel
  → Token A đã bị xóa
  → Xóa file đính kèm A lỗi vì I/O
```

Tự mở lại A để “người dùng thấy mọi thứ bình thường” là quyết định nguy hiểm. Trạng thái đúng là **A không được phép truy cập, cleanup chưa hoàn tất**; app có thể thử lại các bước idempotent hoặc yêu cầu hỗ trợ, đồng thời bảo vệ phần dữ liệu còn trên đĩa.

## 18. Giao diện Compose: lựa chọn và cảnh báo mất dữ liệu

UX nên nói rõ hậu quả:

- **Giữ dữ liệu trên thiết bị:** dữ liệu sẽ bị khóa; có thể mở sau khi tài khoản được xác thực lại theo chính sách.
- **Tạm dừng đồng bộ:** các bản nháp chưa gửi vẫn ở Room; không có upload nào được phép khi tài khoản đã logout.
- **Xóa dữ liệu khỏi thiết bị:** chỉ áp dụng cho tài khoản này; có thể mất vĩnh viễn những bản chưa có trên server.

Nếu giữ và tạm dừng là cùng một nhánh kỹ thuật, nên gộp trong một lựa chọn **“Giữ và khóa dữ liệu; tạm dừng đồng bộ”** để không tạo hai nút gần như trùng nghĩa.

### 18.1. Dialog lựa chọn lưu giữ hay xóa

```kotlin
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.RadioButton
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp

@Composable
fun LogoutOptionsDialog(
    pendingNoteCount: Int,
    mustPurge: Boolean,
    onContinue: (LogoutMode) -> Unit,
    onDismiss: () -> Unit
) {
    var selected by rememberSaveable {
        mutableStateOf(
            if (mustPurge) {
                LogoutMode.DELETE_LOCAL.name
            } else {
                LogoutMode.KEEP_LOCKED.name
            }
        )
    }

    AlertDialog(
        onDismissRequest = onDismiss,
        title = { Text("Đăng xuất tài khoản") },
        text = {
            Column {
                Text(
                    "Có $pendingNoteCount ghi chú chưa đồng bộ."
                )
                Row {
                    RadioButton(
                        selected = selected ==
                            LogoutMode.KEEP_LOCKED.name,
                        enabled = !mustPurge,
                        onClick = {
                            selected =
                                LogoutMode.KEEP_LOCKED.name
                        }
                    )
                    Text(
                        "Giữ và khóa dữ liệu; " +
                            "tạm dừng đồng bộ"
                    )
                }
                Row {
                    RadioButton(
                        selected = selected ==
                            LogoutMode.DELETE_LOCAL.name,
                        onClick = {
                            selected =
                                LogoutMode.DELETE_LOCAL.name
                        }
                    )
                    Text(
                        "Xóa dữ liệu tài khoản " +
                            "khỏi thiết bị này"
                    )
                }
                if (mustPurge) {
                    Text(
                        "Chính sách thiết bị yêu cầu " +
                            "xóa dữ liệu khi đăng xuất."
                    )
                }
            }
        },
        confirmButton = {
            TextButton(
                onClick = {
                    onContinue(
                        LogoutMode.valueOf(selected)
                    )
                }
            ) {
                Text("Tiếp tục")
            }
        },
        dismissButton = {
            TextButton(onClick = onDismiss) {
                Text("Quay lại")
            }
        }
    )
}
```

**Đoạn này chỉ thu thập lựa chọn.** Nếu `onContinue(DELETE_LOCAL)`, tầng route phải mở **bước xác nhận phá hủy riêng** và chỉ gửi `confirmedLocalDeletion=true` sau khi người dùng xác nhận rõ. Không truyền `DELETE_LOCAL` trực tiếp tới DAO.

**Khả năng truy cập:** Trong bản sản phẩm, làm cả hàng chữ và radio có ngữ nghĩa chọn được, kiểm tra TalkBack focus/touch target, dùng `stringResource` thay cho string hard-coded, và tránh đọc dư nhiều lần thông điệp pending.

### 18.2. Bước xác nhận phá hủy riêng

```kotlin
@Composable
fun ConfirmLocalDeletionDialog(
    accountLabel: String,
    pendingNoteCount: Int,
    onConfirmDeletion: () -> Unit,
    onBack: () -> Unit
) {
    AlertDialog(
        onDismissRequest = onBack,
        title = {
            Text("Xóa dữ liệu khỏi thiết bị?")
        },
        text = {
            Text(
                "Bạn sắp xóa dữ liệu cục bộ của " +
                    "$accountLabel. Có $pendingNoteCount " +
                    "ghi chú chưa đồng bộ có thể mất " +
                    "không khôi phục được. " +
                    "Thao tác này không xóa dữ liệu " +
                    "đã có trên máy chủ."
            )
        },
        confirmButton = {
            TextButton(onClick = onConfirmDeletion) {
                Text("Xóa dữ liệu cục bộ")
            }
        },
        dismissButton = {
            TextButton(onClick = onBack) {
                Text("Giữ dữ liệu")
            }
        }
    )
}
```

`accountLabel` là nhãn để người dùng nhận ra **đúng tài khoản** đang bị tác động. Không dùng nhãn UI làm khóa database; gửi **opaque accountId** riêng cho coordinator. Với môi trường có thao tác phá hủy nghiêm ngặt, cân nhắc thêm phương thức xác nhận lại theo chính sách, nhưng không ghi mật khẩu/token vào log hoặc lưu trong state không bảo vệ.

### 18.3. Trạng thái UI trong khi cleanup

```kotlin
sealed interface LogoutUiState {
    data object Idle : LogoutUiState
    data object Preparing : LogoutUiState
    data class Confirming(
        val pendingNotes: Int
    ) : LogoutUiState
    data object Locking : LogoutUiState
    data object Cleaning : LogoutUiState
    data object SignedOut : LogoutUiState
    data class CleanupIncomplete(
        val errorCode: String
    ) : LogoutUiState
}
```

Không chỉ dùng một boolean `isLoading` cho tất cả. Người dùng cần hiểu:

- Đang kiểm tra những thay đổi chưa đồng bộ.
- Đang khóa dữ liệu tài khoản.
- Đang xóa dữ liệu cục bộ theo lựa chọn.
- Đăng xuất xong, dữ liệu được giữ hoặc đã xóa.
- Một phần cleanup thất bại; quyền truy cập đã khóa.

Nếu tác vụ dọn dẹp kéo dài, không để Activity A còn hiển thị nội dung note nhạy cảm dưới một dialog spinner.

## 19. ViewModel và điều hướng khi logout

Ví dụ ViewModel không trực tiếp biết WorkManager/Room:

```kotlin
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.launch

class LogoutViewModel(
    private val coordinator: LogoutCoordinator
) : ViewModel() {

    private val _state =
        MutableStateFlow<LogoutUiState>(
            LogoutUiState.Idle
        )

    val state: StateFlow<LogoutUiState> =
        _state.asStateFlow()

    fun confirm(
        command: ConfirmedLogout
    ) {
        if (_state.value is LogoutUiState.Cleaning ||
            _state.value is LogoutUiState.Locking
        ) return

        _state.value = LogoutUiState.Locking

        viewModelScope.launch {
            try {
                when (
                    val result = coordinator.logout(command)
                ) {
                    LogoutOutcome.KeptAndLocked,
                    LogoutOutcome.LocalDataRemoved -> {
                        _state.value = LogoutUiState.SignedOut
                    }

                    is LogoutOutcome.NeedsFreshConfirmation -> {
                        _state.value =
                            LogoutUiState.Confirming(
                                result.currentPendingNotes
                            )
                    }

                    is LogoutOutcome.PartialCleanup -> {
                        _state.value =
                            LogoutUiState.CleanupIncomplete(
                                result.reasonCode
                            )
                    }

                    LogoutOutcome.WrongAccount -> {
                        _state.value =
                            LogoutUiState.CleanupIncomplete(
                                "ACCOUNT_CHANGED"
                            )
                    }
                }
            } catch (cancel: CancellationException) {
                throw cancel
            } catch (e: Exception) {
                _state.value =
                    LogoutUiState.CleanupIncomplete(
                        "LOGOUT_NOT_COMPLETED"
                    )
            }
        }
    }
}
```

**Giới hạn:** Đây là ví dụ điều phối một hành động đã được xác nhận; phần chuẩn bị thông tin pending/dialog và việc giữ UI khóa khi `NeedsFreshConfirmation` cần được triển khai ở route/session controller. `LogoutViewModel` không nên là nơi duy nhất quản lý security gate nếu hệ thống cần khôi phục qua process death.

### 19.1. Khi logout thành công, xử lý back stack

Sau khi logout:

- Điều hướng tới màn hình chọn tài khoản/đăng nhập.
- Loại các route chi tiết A ra khỏi back stack theo policy (ví dụ `popUpTo` phù hợp NavController).
- Không để nút Back quay lại màn hình note A.
- Xóa hoặc phân vùng các cache UI thuộc A.
- Khi đăng nhập B, dựng danh sách/chi tiết theo account B.

**Pop back stack không tự xóa dữ liệu hoặc khóa repository.** Nó là lớp UI cần thiết nhưng không đủ.

### 19.2. Sau khi account thay đổi

Một `Flow<List<NoteEntity>>` của A có thể còn được collect nếu ViewModel cũ sống lâu hơn mong đợi. Tầng session/repository nên hủy những nguồn không còn được cấp quyền và chuyển sang Flow của B khi B đăng nhập.

Ví dụ ý tưởng:

```kotlin
val notesForActiveAccount =
    sessionState.flatMapLatest { session ->
        when (session) {
            is SessionState.SignedIn ->
                repository.observeNotesAuthorized(
                    session.accountId,
                    session.generation
                )

            else -> flowOf(emptyList())
        }
    }
```

Đoạn trên là **mã khái niệm**; `repository.observeNotesAuthorized` phải thực sự kiểm tra gate/session và trả nguồn được phép. `flatMapLatest` hủy collector cũ trong cùng Flow, không đảm bảo một callback mạng/work đã gửi xong bị thu hồi; vẫn cần generation check ở data layer.

### 19.3. Không gửi note body qua navigation

Màn hình chi tiết truyền `noteId` và account scope đã xác minh. Không đưa title/body nhạy cảm vào route URL/deep link, vì đường dẫn có thể xuất hiện trong log hoặc state. Khi A logout, route A nếu còn mở phải trả lỗi “không được phép truy cập” và không render từ state cũ.

## 20. Khi A đăng nhập lại: phục hồi an toàn dữ liệu được giữ

Chính sách giữ/tạm dừng chỉ hữu ích nếu ứng dụng có đường phục hồi.

### 20.1. Quy trình đăng nhập lại

```mermaid
flowchart TD
    A["A đã SignedOut; dữ liệu retained & locked"] --> B["A xác thực lại"]
    B --> C{"Đúng accountId và policy?"}
    C -- Không --> D["Không giải khóa dữ liệu A"]
    C -- Có --> E["Mở key/gate A bằng generation mới"]
    E --> F["Đọc notes + pending outbox của A"]
    F --> G["Hiển thị ghi chú cục bộ theo quyền"]
    G --> H["Lập lịch WorkManager A với credential A"]
    H --> I["Đồng bộ có idempotency & conflict policy"]
```

**Không tự động tiếp tục upload A chỉ vì điện thoại có Wi‑Fi** sau khi A đã logout. Điều kiện cần là có **phiên A mới hợp lệ** và policy cho phép đồng bộ.

### 20.2. Ngăn worker cũ sau reauth

Giả sử:

```text
A generation 12: worker cũ bắt đầu
A logout: generation 13, gate đóng
A reauth: generation 14, gate mở
Worker generation 12 đến muộn
```

Nếu worker kiểm tra chỉ `syncAllowed=true`, nó có thể nhầm rằng request từ generation 12 được phép vì A đã đăng nhập lại. Cần kiểm tra **cả generation**: worker 12 **không** được ghi kết quả vào state generation 14.

### 20.3. Outbox và idempotency

Một bản nháp A có thể đã gửi request trước logout nhưng không nhận ACK. Sau reauth, WorkManager có thể gửi lại.

- Dùng ID ổn định/idempotency key để backend không tạo note trùng.
- Giữ revision và trạng thái pending trong Room.
- Nếu server nhận revision cũ, cần merge/reconciliation trước khi xóa pending.
- Nếu backend báo conflict, không tự chọn “server thắng” rồi xóa dữ liệu chưa đồng bộ.

**Không dùng trạng thái WorkInfo cũ làm nguồn duy nhất** để quyết định bản nháp nào đã được server xác nhận.

## 21. Khi đang ngoại tuyến: logout không thể hứa server revocation

Một ứng dụng có thể đăng xuất cục bộ khi không có Internet:

```text
Trên thiết bị:
- Đóng gate / ẩn dữ liệu A.
- Xóa credential local theo policy.
- Hủy work sync A.
- Giữ hoặc xóa dữ liệu cục bộ A theo lựa chọn.

Trên server:
- Không có kết nối để xác nhận revoke token phiên A.
- Server-side session có thể còn hiệu lực tới lúc hết hạn
  hoặc tới khi backend nhận yêu cầu thu hồi hợp lệ.
```

### 21.1. Cần nói gì với người dùng?

Ví dụ:

> “Bạn đã đăng xuất khỏi thiết bị này. Không thể xác nhận việc thu hồi phiên trên máy chủ vì hiện không có Internet.”

Không báo “Đã đăng xuất khỏi mọi thiết bị” nếu chỉ có hành động local. Nếu có chức năng **Đăng xuất khỏi tất cả thiết bị**, nó đòi hỏi server xác nhận theo backend contract.

### 21.2. Nếu phải revoke server thì sao?

Ứng dụng cần một chính sách rõ:

- Có thể yêu cầu kết nối mạng trước khi hoàn thành một loại logout đặc biệt.
- Hoặc thực hiện local logout trước và dùng cơ chế server/session expiration phù hợp, có hướng xử lý revoke deferred **không lưu lại credential nhạy cảm trái policy**.
- Không lưu refresh token trong WorkManager `Data` để “để dành revoke sau”.
- Không hứa một request revoke được xử lý khi app đã xóa credential và offline, trừ khi kiến trúc có cơ chế xác thực an toàn hợp lệ.

### 21.3. Nút logout khi offline vẫn cần phản hồi

Không giữ spinner bất tận vì API logout không truy cập được. Với ứng dụng có chính sách local logout, phải phân tách **khóa phiên tại thiết bị** và **kết quả liên lạc server**, biểu diễn chúng thành hai trạng thái.

## 22. Chuyển tài khoản A → B trên cùng thiết bị

Một ca phổ biến nhưng dễ sai:

```text
A đang xem ghi chú A.
A bấm logout, chọn KEEP_LOCKED.
B đăng nhập.
B mở danh sách ghi chú.
```

**Kỳ vọng:**

- B chỉ thấy `b-note-01`, không thấy `a-note-01..03`.
- Search theo từ khóa của A không trả dữ liệu A.
- B không mở được note A dù biết ID.
- Token B không được dùng để upload outbox A.
- WorkManager B có thể hoạt động bình thường theo quyền B.
- A vẫn còn pending trong Room nhưng bị khóa theo policy.
- Khi A đăng nhập lại, pending A còn nguyên và có thể sync bằng credential A.

### 22.1. Cơ chế bảo vệ nhiều tầng

| Tầng | Điều cần kiểm tra |
| --- | --- |
| Navigation | Back không quay lại màn hình A sau switch. |
| ViewModel | State/collector cũ của A không tiếp tục render dữ liệu. |
| Repository | Mọi truy vấn xác minh account/session gate. |
| Room | Query có `accountId`; xóa theo scope. |
| WorkManager | Work được tag/scope theo account, old generation bị bỏ. |
| Credential | B chỉ dùng credential B. |
| API | Backend kiểm tra owner và quyền. |
| Cache/attachments | B không đọc được tệp/cache A còn giữ. |

Nếu một tầng sai, có thể xảy ra leak dù các tầng khác đúng. **Không đánh giá multi-account safety chỉ bằng ảnh chụp màn hình danh sách B.**

### 22.2. Không dùng `accountId` từ intent/deep link làm quyền

Một deep link có thể cung cấp `accountId=A` và `noteId=a-note-02`. Dù biết ID, người đang đăng nhập B **không** có quyền mở A. Ứng dụng phải so khớp session đang được xác thực; server cũng phải thực thi quyền tương ứng.

## 23. Test thuần Kotlin cho các lựa chọn policy

Hàm `decideLogout` ở mục 7 có thể kiểm thử JVM mà không cần Android.

```kotlin
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class LogoutDecisionTest {

    private fun facts(
        pending: Int = 2,
        purge: Boolean = false,
        encrypted: Boolean = true
    ) = LogoutFacts(
        pendingNoteCount = pending,
        pendingOutboxOperationCount = pending,
        organizationRequiresPurge = purge,
        localEncryptionAvailable = encrypted
    )

    @Test
    fun keepWhenEncryptedReturnsKeepAndLock() {
        assertEquals(
            LogoutDecision.KeepEncryptedAndLock,
            decideLogout(
                LogoutChoice.KEEP_LOCAL_LOCKED,
                facts()
            )
        )
    }

    @Test
    fun pauseKeepsPendingAndLocksAccess() {
        assertEquals(
            LogoutDecision.PauseAndLock,
            decideLogout(
                LogoutChoice.PAUSE_AND_KEEP_PENDING,
                facts(pending = 2)
            )
        )
    }

    @Test
    fun deleteAlwaysNeedsExplicitConfirmation() {
        assertEquals(
            LogoutDecision.NeedsDeletionConfirmation,
            decideLogout(
                LogoutChoice.DELETE_LOCAL,
                facts(pending = 0)
            )
        )
    }

    @Test
    fun forcedPurgeRejectsKeepMode() {
        val decision = decideLogout(
            LogoutChoice.KEEP_LOCAL_LOCKED,
            facts(purge = true)
        )
        assertTrue(
            decision is LogoutDecision.PolicyBlocked
        )
    }

    @Test
    fun keepBlockedWithoutRequiredEncryption() {
        val decision = decideLogout(
            LogoutChoice.KEEP_LOCAL_LOCKED,
            facts(encrypted = false)
        )
        assertTrue(
            decision is LogoutDecision.PolicyBlocked
        )
    }
}
```

### 23.1. Điều test này chứng minh

- Policy giữ/tạm dừng có điều kiện phù hợp.
- Xóa luôn cần một bước xác nhận.
- Chính sách bắt buộc xóa không cho chọn giữ.
- Nếu bảo vệ local không đáp ứng policy, không tự giữ rõ ràng.

**Điều chưa chứng minh:** WorkManager đã bị hủy, Room thật đã xóa, token đã được xử lý hoặc không có dữ liệu A bị lộ khi B đăng nhập. Cần những tầng test ở các mục tiếp theo.

### 23.2. Bổ sung test với pending bằng 0

Một ứng dụng nên có case với `pendingNoteCount=0`:

- Vẫn xác nhận thao tác phá hủy theo thiết kế (vì note synced vẫn sẽ bị xóa khỏi thiết bị).
- Không nói sai rằng có ghi chú chưa sync.
- Phân biệt dữ liệu đã sync có thể tải lại sau này (nếu server vẫn còn) với dữ liệu chưa sync không có bản sao.

**Zero pending không có nghĩa zero local data.** Xóa local có thể xóa 100 note đã sync và cả cache/attachments.

## 24. Kiểm thử Room per-account bằng dữ liệu cố định

Để kiểm tra xóa A không ảnh hưởng B, tạo fixture với hai account.

### 24.1. Các bản ghi trong bài test

```kotlin
val a1 = NoteEntity(
    accountId = "user-a",
    id = "a-note-01",
    title = "Kế hoạch tuần",
    body = "Đã đồng bộ.",
    updatedAtMillis = 100L,
    localRevision = 1L,
    pendingSync = false
)

val a2 = NoteEntity(
    accountId = "user-a",
    id = "a-note-02",
    title = "Bản nháp khi đi tàu",
    body = "Chưa có trên server.",
    updatedAtMillis = 200L,
    localRevision = 3L,
    pendingSync = true
)

val a3 = NoteEntity(
    accountId = "user-a",
    id = "a-note-03",
    title = "Đính kèm ngoại tuyến",
    body = "Chưa có trên server.",
    updatedAtMillis = 300L,
    localRevision = 2L,
    pendingSync = true
)

val b1 = NoteEntity(
    accountId = "user-b",
    id = "b-note-01",
    title = "Sổ tay riêng B",
    body = "Không thuộc A.",
    updatedAtMillis = 400L,
    localRevision = 1L,
    pendingSync = false
)
```

### 24.2. Schema test tối thiểu cho outbox

```kotlin
import androidx.room.Entity

@Entity(
    tableName = "sync_outbox",
    primaryKeys = ["accountId", "operationId"]
)
data class SyncOutboxEntity(
    val accountId: String,
    val operationId: String,
    val completed: Boolean
)
```

Bài đã có `NoteEntity`, `AccountGateEntity`, `ScopedNotesDao` và `AccountCleanupDao` ở các mục trước. Trong một dự án thực, những khai báo này thường đặt trong các file khác nhau, với migrations/index và foreign keys đúng schema.

### 24.3. DAO setup fixture

```kotlin
import androidx.room.Dao
import androidx.room.Insert

@Dao
interface LogoutFixtureDao {
    @Insert
    suspend fun addNotes(vararg notes: NoteEntity)

    @Insert
    suspend fun addOutbox(
        vararg operations: SyncOutboxEntity
    )
}
```

Database test:

```kotlin
import androidx.room.Database
import androidx.room.RoomDatabase

@Database(
    entities = [
        NoteEntity::class,
        AccountGateEntity::class,
        SyncOutboxEntity::class
    ],
    version = 1,
    exportSchema = false
)
abstract class LogoutTestDatabase : RoomDatabase() {
    abstract fun scopedNotes(): ScopedNotesDao
    abstract fun cleanup(): AccountCleanupDao
    abstract fun fixtures(): LogoutFixtureDao
}
```

**Đây là database test mới độc lập.** Không thay database production hiện có thành `version=1` hoặc `exportSchema=false`; ứng dụng đã phát hành cần giữ schema export và migrations để bảo toàn dữ liệu.

### 24.4. Instrumented test xóa đúng account

```kotlin
import android.content.Context
import androidx.room.Room
import androidx.test.core.app.ApplicationProvider
import androidx.test.ext.junit.runners.AndroidJUnit4
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.runBlocking
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test
import org.junit.runner.RunWith

@RunWith(AndroidJUnit4::class)
class AccountLocalCleanupTest {

    @Test
    fun deleteA_keepsBAndRemovesAOutbox() = runBlocking {
        val context =
            ApplicationProvider.getApplicationContext<Context>()

        val db = Room.inMemoryDatabaseBuilder(
            context,
            LogoutTestDatabase::class.java
        ).build()

        try {
            db.fixtures().addNotes(a1, a2, a3, b1)
            db.fixtures().addOutbox(
                SyncOutboxEntity(
                    accountId = "user-a",
                    operationId = "op-a-01",
                    completed = false
                ),
                SyncOutboxEntity(
                    accountId = "user-b",
                    operationId = "op-b-01",
                    completed = true
                )
            )

            assertEquals(
                2,
                db.scopedNotes().countPending("user-a")
            )
            assertEquals(
                0,
                db.scopedNotes().countPending("user-b")
            )

            db.cleanup().deleteAccountRows("user-a")

            assertEquals(
                0,
                db.scopedNotes().observeNotes("user-a")
                    .first().size
            )

            val remainingB =
                db.scopedNotes().observeNotes("user-b")
                    .first()
            assertEquals(1, remainingB.size)
            assertEquals("b-note-01", remainingB[0].id)
            assertEquals(
                "Sổ tay riêng B",
                remainingB[0].title
            )
            assertNull(
                db.scopedNotes().findById(
                    "user-a",
                    "a-note-02"
                )
            )
        } finally {
            db.close()
        }
    }
}
```

**Giới hạn quan trọng của code ví dụ:** Các fixture `a1, a2, a3, b1` ở trên phải được đưa vào phạm vi class test dưới dạng properties hoặc tạo trong hàm trước khi chạy. Test này cũng cần thêm assert `sync_outbox` để chứng minh xóa A outbox và giữ B outbox; hiện nó xác minh trực tiếp **notes**, không nên tuyên bố nó đã kiểm tra outbox chỉ dựa trên tên hàm.

### 24.5. Mở rộng test ra file thật và attachments

Room in-memory test không chứng minh dữ liệu/cleanup qua process restart. Với bài cần kiểm chứng retention:

- Dùng `Room.databaseBuilder` với **tên file riêng cho test**.
- Seed A/B và giữ lại file ở lần mở đầu.
- Đóng instance, tạo instance mới.
- Với KEEP: A vẫn còn nhưng **bị gate/session từ chối đọc**, B vẫn còn.
- Với DELETE: A đã xóa phải không xuất hiện trở lại sau reopen.
- Tạo attachment fixture tổng hợp cho A/B và kiểm tra file A xóa, B giữ.
- **Không** dùng `context.deleteDatabase("notes.db")` trên dữ liệu thật của người dùng.

### 24.6. Kiểm tra outbox bằng DAO query

Thêm vào test DAO:

```kotlin
@Query(
    """
    SELECT COUNT(*) FROM sync_outbox
    WHERE accountId = :accountId
    """
)
suspend fun countOutbox(accountId: String): Int
```

Sau `deleteAccountRows("user-a")`, assert:

```kotlin
assertEquals(0, db.fixtures().countOutbox("user-a"))
assertEquals(1, db.fixtures().countOutbox("user-b"))
```

Đây là **đoạn mở rộng cần đặt trong `LogoutFixtureDao`**, không phải một hàm Kotlin tự đứng ở top-level với `@Query`. Mẫu test có thể bổ sung vào code trước nếu muốn báo cáo đủ cover outbox.

## 25. Kiểm thử race: worker cũ và response đến muộn

Đây là phần quan trọng nhất để chứng minh logout không làm sync nhầm.

### 25.1. Tình huống có thời gian minh họa

```text
t0: A signed-in, gate A = generation 12, syncAllowed=true
t1: Worker A đọc note a-note-02 revision 4
t2: Worker A bắt đầu PUT với credential A
t3: Người dùng bấm logout A, KEEP_LOCKED
t4: Gate A → generation 13, syncAllowed=false
t5: Cancel Worker A được yêu cầu
t6: B đăng nhập, credential hiện hành thuộc B
t7: Response của request A đến muộn
```

**Hai kỳ vọng độc lập:**

1. Worker cũ không được dùng token B hoặc hiển thị dữ liệu A trong UI B.
2. Response A thế hệ 12 không được ghi `pendingSync=false` vào Room khi gate đã generation 13.

### 25.2. Một helper thuần Kotlin để test permission

```kotlin
data class WorkerIdentity(
    val accountId: String,
    val generation: Long
)

fun mayFinalizeSync(
    worker: WorkerIdentity,
    gate: SyncGateSnapshot,
    noteAccountId: String
): Boolean =
    worker.accountId == noteAccountId &&
        worker.accountId == gate.accountId &&
        worker.generation == gate.generation &&
        gate.syncAllowed
```

Unit test:

```kotlin
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class AccountGateTest {

    @Test
    fun sameAccountAndGenerationCanFinalize() {
        assertTrue(
            mayFinalizeSync(
                worker = WorkerIdentity("user-a", 12L),
                gate = SyncGateSnapshot(
                    "user-a", 12L, true
                ),
                noteAccountId = "user-a"
            )
        )
    }

    @Test
    fun logoutInvalidatesOldWorker() {
        assertFalse(
            mayFinalizeSync(
                worker = WorkerIdentity("user-a", 12L),
                gate = SyncGateSnapshot(
                    "user-a", 13L, false
                ),
                noteAccountId = "user-a"
            )
        )
    }

    @Test
    fun reauthDoesNotReviveOldGeneration() {
        assertFalse(
            mayFinalizeSync(
                worker = WorkerIdentity("user-a", 12L),
                gate = SyncGateSnapshot(
                    "user-a", 14L, true
                ),
                noteAccountId = "user-a"
            )
        )
    }

    @Test
    fun workerAIsNotAuthorizedForNoteB() {
        assertFalse(
            mayFinalizeSync(
                worker = WorkerIdentity("user-a", 12L),
                gate = SyncGateSnapshot(
                    "user-a", 12L, true
                ),
                noteAccountId = "user-b"
            )
        )
    }
}
```

**Phân biệt test helper và bảo mật thật:** Hàm `mayFinalizeSync` chỉ là một policy thuần Kotlin. Khi implement, cần biến nó thành **ràng buộc ở transaction/SQL** giống `markSyncedIfAuthorized` mục 14, để không có cửa sổ race giữa “kiểm tra if” và “ghi database”.

### 25.3. Kiểm thử WorkManager ở tầng integration

Dùng `work-testing` và `TestDriver` hoặc instrumented test với WorkerFactory kiểm soát IO:

1. Enqueue work A với tag A, đảm bảo có account-specific input.
2. Cho Worker bắt đầu network fake nhưng **chưa trả kết quả**.
3. Logout A; gate tăng generation và tắt sync.
4. Hủy work tag A.
5. Cho fake network trả ACK muộn hoặc ném cancellation.
6. Xác minh không có lệnh ghi synced từ generation cũ.
7. Đăng nhập B; xác minh không có request với A note + B token.
8. Kiểm tra note pending A vẫn tồn tại nếu chọn KEEP.

**Không dùng `Thread.sleep` cố định để “đợi đúng race”**; dùng fake/gate/latch có kiểm soát để đưa test vào các điểm thời gian xác định.

### 25.4. Cancel không bảo đảm exactly-once ở server

Nếu server đã nhận request A trước logout, network response tới sau thì không có cách client-only đơn giản để “rút lại” side effect. API cần idempotency, authorization và revision/merge policy. Test tích hợp không được coi mọi request đã cancel là chắc chắn chưa xử lý phía server.

## 26. Ma trận kiểm thử đăng xuất nhiều tài khoản

Các ca dưới đây dùng fixture A có **2 note pending**, B có **0 note pending**, trừ khi đầu vào nói khác. Đây là những ca **độc lập**, không cộng dồn số note giữa các ca.

| Mã | Điều kiện ban đầu | Hành động | Kết quả cần kiểm tra |
| --- | --- | --- | --- |
| **LG-01** | A có pending=2, có cơ chế bảo vệ local. | Chọn KEEP. | A retained, locked; pending=2; sync A paused. |
| **LG-02** | A pending=2, offline. | Chọn PAUSE_AND_KEEP. | Không network upload; A pending không mất. |
| **LG-03** | A pending=2. | Chọn DELETE, chưa xác nhận. | Không xóa; UI cảnh báo 2 ghi chú. |
| **LG-04** | A pending=2, đã xác nhận. | Xóa A local. | Notes/outbox/files A xóa theo policy; B không đổi. |
| **LG-05** | A pending=0 nhưng có 1 note đã sync. | Chọn DELETE. | Vẫn cần xác nhận xóa local note, không gọi zero data. |
| **LG-06** | A có 2 pending, dialog báo 2. | Có thêm note pending thứ 3 trước commit. | Bắt xác nhận lại; không xóa theo số cũ. |
| **LG-07** | A đang xem detail. | Logout A KEEP. | UI không cho Back về detail A. |
| **LG-08** | A logout, B đăng nhập. | B tìm từ khóa của A. | Không thấy dữ liệu A. |
| **LG-09** | A logout, B đăng nhập. | B mở deep link note A. | Bị từ chối, không lộ body A. |
| **LG-10** | Work A ENQUEUED. | Logout A KEEP. | Work A không còn được phép upload; pending giữ. |
| **LG-11** | Work A RUNNING. | Logout A KEEP. | Cancel/gate; response cũ không cập nhật Room sai. |
| **LG-12** | Worker A generation=12. | Logout nâng gate=13. | Old worker không được finalize. |
| **LG-13** | A reauth gate=14. | Worker A generation=12 trả ACK muộn. | Không finalize vào generation mới. |
| **LG-14** | A logout, B active. | Worker A cố lấy credential. | Không nhận token B. |
| **LG-15** | A logout KEEP rồi reauth đúng A. | Mở notes A. | Pending A còn; sync có thể phục hồi đúng account. |
| **LG-16** | A logout KEEP, vẫn offline. | Bật Wi-Fi nhưng A chưa reauth. | Không tự sync A. |
| **LG-17** | A chọn DELETE. | Xóa riêng Room rows A. | B rows không mất. |
| **LG-18** | A có attachment, B có attachment. | Xóa local A. | File A xử lý; file B còn. |
| **LG-19** | Xóa notes A thành công, file A lỗi. | Logout DELETE. | Báo cleanup chưa hoàn tất; vẫn khóa A. |
| **LG-20** | A lưu local nhưng chưa upload. | Logout DELETE. | Cảnh báo nguy cơ mất dữ liệu chưa có cloud copy. |
| **LG-21** | A logout offline. | API revoke không truy cập. | Local logout rõ; không tuyên bố server revoke. |
| **LG-22** | B có WorkManager sync khác. | Logout A. | Không cancel B work. |
| **LG-23** | A pending 2, work A failed. | Logout KEEP. | Giữ pending/outbox để xử lý sau. |
| **LG-24** | A đã logout. | Nhấn logout lại do UI double tap. | Không xóa/cancel chéo account; idempotent policy. |
| **LG-25** | A và B đều có noteId `note-01` theo scope. | A logout, B truy vấn note-01. | Luôn chọn đúng account; không nhầm composite key. |
| **LG-26** | Process chết giữa cleanup. | Mở app lại. | Gate A vẫn đóng; cleanup được kiểm tra/phục hồi. |
| **LG-27** | Backup chứa data A. | Xóa local A. | Không tuyên bố backup đã xóa; policy rõ. |
| **LG-28** | Tài khoản A có policy bắt buộc purge. | Người dùng chọn KEEP. | Policy chặn, hiển thị lý do/phương án. |
| **LG-29** | Không có encryption đáp ứng yêu cầu. | Người dùng chọn KEEP. | Policy chặn hoặc đề xuất giải pháp, không giữ cleartext ngoài policy. |
| **LG-30** | A muốn xóa account cloud. | Chỉ bấm logout DELETE_LOCAL. | Không ghi “server account deleted”. |

### 26.1. Các mức độ kiểm thử

- **Unit test:** LG-03/05/06/12/13/28/29, pure policy và fake collaborator.
- **Room instrumented test:** LG-04/15/17/23/25/26, transaction, dữ liệu trước/sau reopen.
- **Compose UI test:** LG-03/07/20/28/29, dialog và back stack.
- **WorkManager integration test:** LG-10/11/14/16/22, queue/cancel/constraints.
- **E2E thiết bị và backend test:** LG-08/09/18/19/21/27/30, security, file và server outcomes.

Đây chỉ là gợi ý phân loại; một ca nhạy cảm nên được kiểm tra ở **nhiều tầng**. Không dùng unit test một hàm policy để tuyên bố đã xác minh toàn bộ logout nhiều tài khoản.

## 27. Kịch bản nghiệm thu trên điện thoại dùng chung

### 27.1. Chuẩn bị

1. Dùng một thiết bị/emulator QA, không dùng dữ liệu cá nhân thật.
2. Chuẩn bị tài khoản `user-a`, `user-b` với token/session test hợp lệ.
3. Tạo fixture `a-note-01..03` và `b-note-01` như mục 2.
4. Giả lập `a-note-02` và `a-note-03` chưa đồng bộ.
5. Kiểm tra `pending(A)=2`, `pending(B)=0`.
6. Kiểm tra mọi note và attachment thật sự thuộc account được ghi.
7. Đảm bảo tệp backup/môi trường test không dùng thông tin riêng tư.
8. Ghi version app, Room schema và WorkManager version.

### 27.2. Bài A — Giữ và tạm dừng

1. Đăng nhập A, mở danh sách notes A.
2. Ngắt kết nối Internet.
3. Tạo/sửa `a-note-02`, xác nhận lưu Room và pending.
4. Mở dialog đăng xuất A.
5. Xác nhận dialog báo đúng **2 ghi chú đang pending** của fixture (hoặc số đếm thực nếu test đã thêm dữ liệu).
6. Chọn **Giữ và khóa; tạm dừng đồng bộ**.
7. Quan sát A bị logout và data gate đóng.
8. Mở lại app khi vẫn offline, xác minh không thể đọc notes A nếu chưa reauth.
9. Đăng nhập B; xác minh chỉ thấy B.
10. Bật lại mạng; xác minh A **không** tự upload bằng credential B.
11. Đăng nhập lại A theo quy trình hợp lệ.
12. Xác minh A còn bản nháp, pending đúng; sync phục hồi có chủ đích khi được phép.

**PASS:** A retained không lộ cho B, pending không bị mất, không có upload sai account, và A có thể phục hồi theo policy.

### 27.3. Bài B — Xóa dữ liệu cục bộ A

**Chạy trên fixture độc lập**, không nối trực tiếp với Bài A nếu dữ liệu đã bị thay đổi:

1. Đăng nhập A, kiểm tra fixture A/B ban đầu.
2. Chọn **Xóa dữ liệu tài khoản A khỏi thiết bị**.
3. Xác nhận cảnh báo mất `a-note-02` và `a-note-03` vì chưa sync.
4. Xác nhận phá hủy rõ ràng.
5. Theo dõi gate A đóng, work A bị xử lý.
6. Xác minh Room notes/outbox A đã xóa.
7. Xác minh tệp đính kèm/cache A theo policy.
8. Xác minh credential A không còn dùng được trên thiết bị.
9. Đăng nhập B, xác minh `b-note-01` còn.
10. Đóng/mở app, xác minh A không tự xuất hiện lại từ cache/khôi phục local chưa được cấp quyền.
11. Không tuyên bố server xóa account; nếu muốn test deletion server, dùng bài riêng.

**PASS:** phạm vi xóa đúng A, không mất B, UI báo kết quả phù hợp và không để lại A ở những vị trí thuộc phạm vi cleanup được cam kết.

### 27.4. Bài C — Worker A đang chạy lúc logout

**Chạy với fake API có thể giữ response lại**:

1. Login A, gate generation=12.
2. Tạo note A pending revision=4.
3. Cho Worker A bắt đầu upload và dừng ở điểm chờ fake response.
4. Logout A theo KEEP, tăng gate lên 13, cancel work.
5. Login B và tạo note B.
6. Cho fake API của A trả 200 muộn.
7. Assert worker A không dùng token B và không đánh dấu A synced từ generation cũ.
8. Assert note A vẫn pending theo policy.
9. Reauth A, generation=14; bảo đảm old worker generation=12 không được finalize.
10. Chạy reconciliation/upload mới theo token A và revision hợp lệ.

**PASS:** callback cũ không làm rối quyền tài khoản hoặc trạng thái đồng bộ.

### 27.5. Biên bản thực hiện

| Mục | Mong đợi | Quan sát thực | PASS/FAIL/NOT RUN |
| --- | --- | --- | --- |
| Pending A trước logout | 2 | [Điền] | [Điền] |
| B không bị ảnh hưởng | 1 note giữ nguyên | [Điền] | [Điền] |
| KEEP: notes A còn trong DB | Có | [Điền] | [Điền] |
| KEEP: A không đọc được khi logout | Có khóa | [Điền] | [Điền] |
| PAUSE: sync A không chạy khi signed-out | Không upload A | [Điền] | [Điền] |
| DELETE: cảnh báo pending | Có | [Điền] | [Điền] |
| DELETE: xóa rows A | 0 còn | [Điền] | [Điền] |
| DELETE: attachments/cache A | Theo policy | [Điền] | [Điền] |
| DELETE: B còn nguyên | Có | [Điền] | [Điền] |
| Work A in-flight | Không dùng token B | [Điền] | [Điền] |
| ACK cũ generation | Không finalize sai | [Điền] | [Điền] |
| Reauth A | Dữ liệu retained mở đúng | [Điền] | [Điền] |
| Offline revoke | Không báo server revoke giả | [Điền] | [Điền] |
| Sau process restart | Gate/policy bền vững | [Điền] | [Điền] |

**Không điền PASS giả định** nếu mới có source code nhưng chưa thực thi ca tương ứng trên thiết bị/fixture.

## 28. Những lỗi triển khai thường gặp

| Triệu chứng | Nguyên nhân có thể | Hướng khắc phục |
| --- | --- | --- |
| Logout A xóa luôn ghi chú B. | Gọi `clearAllTables()` trên shared DB. | Delete theo account scope hoặc tách DB per account. |
| Logout xong vẫn đọc được A bằng Back. | Chỉ điều hướng về login, back stack cũ còn. | Pop back stack và chặn repository/session gate. |
| UI B vẫn hiện note A một thoáng. | ViewModel/Flow A còn emit, cache không account-scoped. | Cancel old collector, key theo account + generation, guard. |
| A đang offline, chọn xóa và mất bản nháp. | Không cảnh báo pending. | Đếm pending và yêu cầu xác nhận có ý thức. |
| UI báo “0 bản chưa sync” nhưng outbox còn. | Chỉ đếm một bảng hoặc số đếm stale. | Kiểm tra trạng thái/cảnh báo đúng phạm vi, recheck lúc commit. |
| Sau logout, Work A gửi note bằng token B. | Worker dùng global current token mà không xác minh owner. | Credential lookup theo account/generation. |
| Cancel WorkManager rồi dữ liệu vẫn lên server. | HTTP đã tới server trước cancel. | Idempotency, server auth/revoke, post-ACK guard. |
| Work A quay lại RUNNING sau restart. | Gate chỉ tồn tại trong RAM. | Lưu gate bền vững trong Room và kiểm tra ở worker. |
| A reauth nhưng old ACK vẫn được áp dụng. | Chỉ kiểm tra `syncAllowed=true`. | So khớp generation và revision. |
| B mở note A bằng cách đoán ID. | DAO không filter owner hoặc bỏ qua session. | Composite key + authorized repository + server permission. |
| Xóa note A nhưng ảnh A còn trong app storage. | Quên attachment files. | Cleanup metadata/file/cache theo owner. |
| Xóa token nhưng Room A vẫn được xem. | Đồng nhất token deletion với access control. | Session gate/UI lock/encryption. |
| A logout làm B mất token. | Credential store không per-account. | Tách credential theo account, test logout một account. |
| Bật mạng lại khiến work A tự chạy dù A logout. | Work chỉ chờ network, không có auth gate. | Đóng gate và cancel/suppress scheduler A. |
| KEEP bị lỗi vì thiết bị không hỗ trợ encryption theo policy. | Không kiểm tra khả năng bảo vệ dữ liệu. | Chặn policy, dùng giải pháp an toàn hoặc lộ trình xóa rõ. |
| A chưa sync nhưng được ghi “Đã đồng bộ”. | Đổi pending theo WorkInfo hoặc logout state. | Server ACK đúng revision mới cho phép synced. |
| Xóa local báo “Tài khoản đã xóa”. | Nhầm local purge với server account deletion. | Nhãn UX chính xác, luồng server riêng. |
| Offline logout báo “Đã đăng xuất mọi thiết bị”. | Không có xác nhận revoke server. | Phân biệt local signout và remote revocation. |
| Sau logout B không mở được data B. | Cancel all work/reset toàn bộ DB/cache. | Scope mọi hành động theo account. |
| Process chết giữa lúc xóa để lại file A. | Cleanup nhiều store không atomic. | Tombstone + idempotent cleanup/retry. |
| Xóa file bằng path người dùng nhập. | Không xác minh ownership và path traversal. | Storage API/phân vùng thư mục an toàn. |
| Client tuyên bố forensic delete khi chỉ SQL DELETE. | Không hiểu flash/backups. | Encryption key policy, scope/báo cáo đúng. |
| Work dữ liệu A vẫn có token trong inputData. | Nhét credential vào WorkManager Data. | Chỉ opaque ID, lookup token được bảo vệ. |
| Dialog chọn KEEP nhưng code vẫn clear DB. | UI label và policy branch không khớp. | Unit test mapping choice→outcome, integration test. |
| Dialog DELETE bị tap nhầm một lần. | Không có bước xác nhận phá hủy riêng. | Xác nhận thứ hai + cảnh báo pending. |
| Số pending đổi trong lúc dialog mở. | Không recheck trước khi purge. | Gate trước, đếm lại và yêu cầu xác nhận mới nếu đổi. |
| Sau logout app treo ở spinner. | Chờ revoke server khi offline. | Local signout riêng; server status riêng. |
| User A không thể phục hồi note đã giữ. | Xóa encryption key/metadata nhưng vẫn gọi KEEP. | Thiết kế key lifecycle/recovery trước khi hỗ trợ KEEP. |
| Work A bị FAILED nên note pending bị xóa. | Gộp work result với domain data. | Giữ pending, phục hồi/outbox sau reauth. |
| Mở dữ liệu A dưới một tài khoản khác. | Dùng ownerId từ deep link làm quyền. | Xác thực session, guard repository, server permission. |

### 28.1. Trình tự chẩn đoán khi logout sai

1. Tài khoản nào đang active trước logout?
2. Những bảng/file/cache nào chứa dữ liệu của tài khoản đó?
3. Có bao nhiêu ghi chú pending và thao tác outbox?
4. Có quyết định KEEP/PAUSE/DELETE nào đã được xác nhận không?
5. Chính sách tổ chức có bắt buộc purge hoặc encryption không?
6. Gate account đã đóng **trước** cancellation/credential switch chưa?
7. Generation tăng bền vững chưa?
8. WorkManager có tag/scope đúng account không?
9. Worker cũ có thể đang RUNNING/in-flight HTTP không?
10. Token nào được dùng, có phải token cùng account không?
11. Response mạng có thể tới sau logout không?
12. DAO finalize có kiểm tra generation/revision không?
13. Lớp repository có chặn người không được phép đọc note A không?
14. Nav back stack/cache UI còn tham chiếu A không?
15. DELETE có xóa đúng notes/outbox/files A không?
16. Dữ liệu B có được xác minh vẫn còn không?
17. Cleanup lỗi một phần có bị báo thành công toàn bộ không?
18. Khi reauth A, có phục hồi đúng pending và work không?
19. Khi offline, app có phân biệt local logout và server revoke không?
20. Báo cáo có nêu giới hạn backup/server và thao tác chưa kiểm thử không?

## 29. Bài thực hành: chọn chính sách đăng xuất theo bốn tình huống

**Bối cảnh:** Nhóm xây ứng dụng sổ tay Android dùng Kotlin/Compose, Room, ViewModel/Flow và WorkManager. Có hai tài khoản A và B trên một thiết bị, dữ liệu giống mục 2. Học viên phải chọn chính sách và thiết kế kiểm thử sao cho không mất bản nháp, không lộ dữ liệu chéo tài khoản và không báo logout/xóa vượt quá kết quả thực.

### 29.1. Dữ liệu cố định

| ID | Owner | Local | Pending sync | Server |
| --- | --- | --- | --- | --- |
| `a-note-01` | A | Có | false | Có. |
| `a-note-02` | A | Có | true | Chưa có. |
| `a-note-03` | A | Có attachment | true | Chưa có. |
| `b-note-01` | B | Có | false | Có. |

`pendingNotes(A) = 2` và `pendingNotes(B) = 0`. WorkManager có một request A đang chờ hoặc chạy, tùy từng ca. **Các tình huống độc lập**, không cộng dồn xóa/tạo giữa các ca.

### 29.2. Bốn tình huống cần giải

**Tình huống S1 – Thiết bị cá nhân:** A offline, muốn đăng xuất tạm thời, tuần sau đăng nhập lại. Thiết bị và ứng dụng có cơ chế bảo vệ local đáp ứng chính sách. Nêu retention, sync, UI, data và test.

**Tình huống S2 – Chuyển sang B:** A chọn giữ rồi B đăng nhập ngay. Worker A từng được enqueue với generation 12; logout nâng gate lên 13. Nêu điều kiện chặn worker A, query của B và các kết quả cần assert.

**Tình huống S3 – Kiosk bắt buộc xóa:** A có hai ghi chú chưa sync nhưng chính sách thiết bị yêu cầu purge khi logout. Nêu cảnh báo/mất dữ liệu, những cách xử lý được phép nếu có, điều kiện xóa, phạm vi dữ liệu, phần server và cách bảo vệ B.

**Tình huống S4 – Callback mạng đến muộn:** Worker A gửi `a-note-02` revision 4, A logout, B login, server ACK trả sau đó. Nêu điều kiện SQL chặn markSynced, giới hạn cancel và kế hoạch hòa giải khi A reauth.

### 29.3. Câu hỏi bắt buộc

1. Trong S1, vì sao giữ và tạm dừng sync nên xảy ra đồng thời?
2. Trong S1, khi offline logout, có thể khẳng định server đã revoke phiên không?
3. Trong S2, tại sao chỉ che màn hình A chưa đủ?
4. Trong S2, nếu worker A generation=12 nhưng gate A generation=13 thì xử lý ACK thế nào?
5. Trong S3, vì sao cần đếm pending trước khi xóa?
6. Trong S3, xóa note A có xóa được file đính kèm không nếu không có cleanup file?
7. Trong S3, có nên xóa bảng của B trong cùng `clearAllTables` không?
8. Trong S3, tại sao không được ghi “Đã xóa tài khoản cloud”?
9. Trong S4, nếu cancel work ở t1 nhưng request đã đến server ở t0, side effect có thể xảy ra không?
10. Trong S4, khi A reauth generation 14, worker cũ 12 có được finalize không?
11. Nếu pending count đổi từ 2 lên 3 trước khi xóa, UI cần làm gì?
12. Nếu cleanup file lỗi, nên thông báo trạng thái nào?
13. Nếu `localEncryptionAvailable=false` mà policy bắt buộc giữ có mã hóa, có được fallback sang giữ plaintext không?
14. Nếu B biết noteId A từ deep link, có được truy vấn A không?
15. Sau logout, bản nháp pending còn nhưng WorkRequest đã bị cancel thì làm sao resume?
16. Cần test gì trên Room file database thật để chứng minh KEEP qua process death?
17. Cần test gì ở WorkManager để chứng minh account B không bị cancel theo A?
18. Khi backup còn bản sao A, thao tác xóa local có đồng nghĩa backup bị xóa không?
19. Có thể thực hiện xóa mọi nơi chỉ với lệnh SQLite `DELETE FROM notes` không?
20. Điểm nào cần lấy bằng chứng thực trên thiết bị thay vì giả lập unit test?

### 29.4. Phiếu báo cáo

| Tiêu chí | S1 | S2 | S3 | S4 |
| --- | --- | --- | --- | --- |
| Data retention đúng policy | [Điền] | [Điền] | [Điền] | [Điền] |
| Pending notes A đúng sau hành động | [Điền] | [Điền] | [Điền] | [Điền] |
| Account gate + generation | [Điền] | [Điền] | [Điền] | [Điền] |
| Sync A được xử lý an toàn | [Điền] | [Điền] | [Điền] | [Điền] |
| B không thấy dữ liệu A | [Điền] | [Điền] | [Điền] | [Điền] |
| Xử lý attachment/outbox | [Điền] | [Điền] | [Điền] | [Điền] |
| Offline/revocation được mô tả đúng | [Điền] | [Điền] | [Điền] | [Điền] |
| Bước xác nhận mất dữ liệu | [Điền] | [Điền] | [Điền] | [Điền] |
| Trạng thái dọn dẹp/khôi phục | [Điền] | [Điền] | [Điền] | [Điền] |
| Test đã chạy thực | [Điền] | [Điền] | [Điền] | [Điền] |

**Báo cáo trung thực:** Ghi `PASS` khi đã thực thi và quan sát đúng; `FAIL` nếu lỗi; `NOT RUN` nếu mới lập kế hoạch/chỉ viết source mà chưa chạy. Không công bố “đã xóa an toàn” chỉ dựa trên một test DAO.

### 29.5. Tiêu chí hoàn thành

- Chọn và giải thích rõ hai trục **retention** và **sync/access permission**.
- Có cảnh báo riêng cho dữ liệu chưa đồng bộ nếu DELETE.
- Không phá hủy dữ liệu A khi người dùng chỉ yêu cầu giữ/tạm dừng theo policy.
- Không làm mất/lộ dữ liệu B khi xử lý A.
- Account gate/generation là nguồn trạng thái bền vững, không chỉ biến RAM.
- Worker không dùng token tài khoản khác và ACK cũ không được mark synced sai.
- WorkManager cancellation được dùng có giới hạn, không hứa rollback server.
- Có kế hoạch phục hồi pending/outbox sau reauth.
- DELETE_LOCAL bao gồm scope database/file/cache/credentials và xác minh hậu điều kiện.
- Không đánh đồng logout local với revoke mọi phiên hoặc delete server account.
- Có unit test policy, Room isolation test, Compose dialog test và WorkManager race/E2E test phù hợp.
- Ghi rõ phần chưa kiểm chứng về encryption, backup, server deletion và các thiết bị thực.

## 30. Gợi ý tự đối chiếu bốn tình huống

### 30.1. S1 — Thiết bị cá nhân

**Chọn:** Giữ ghi chú A được bảo vệ, khóa truy cập sau logout, tạm dừng WorkManager sync A. `pendingNotes(A) = 2` được giữ; một phiên A mới hợp lệ phải mở gate generation mới và khôi phục outbox. Không hứa server revocation đã xong nếu offline.

### 30.2. S2 — Chuyển tài khoản

**Chọn:** Gate A chuyển từ generation 12 sang 13, hủy/suspend work A; B đăng nhập dùng credential và Room scope B. Worker 12 không finalize vì mismatch generation. B chỉ thấy `b-note-01`, không thấy notes A. Reauth A có thể mở generation 14.

### 30.3. S3 — Kiosk xóa dữ liệu

**Chọn:** Theo policy bắt buộc purge, cảnh báo A có **2 ghi chú chưa đồng bộ** có thể mất; cung cấp phương án đồng bộ/xuất/hoãn theo policy nếu được phép. Sau xác nhận và chặn account, xóa **dữ liệu A** trong Room/outbox/files/cache, credential A và xử lý khóa; B không bị ảnh hưởng. Không tuyên bố xóa server/cloud nếu chưa thực hiện qua backend.

### 30.4. S4 — ACK cũ đến muộn

**Chọn:** Worker old generation không được đánh dấu A synced khi gate đã tăng; SQL phải có accountId, noteId, localRevision và expectedGeneration/syncAllowed. Cancel có thể không hoàn tác request đã tới server. Khi A reauth, dùng reconciliation/idempotency để đồng bộ chính xác, không tự giả định request trước đã fail hoặc đã thành công.

## 31. Câu hỏi tự kiểm tra nhanh

1. “Đăng xuất” có bắt buộc xóa Room không?
2. Có thể giữ local data nhưng vẫn tạm dừng WorkManager không?
3. `pendingSync=true` phản ánh điều gì?
4. Xóa token có tự khóa mọi query Room không?
5. Vì sao phải phân vùng `accountId`?
6. Vì sao shared DB không nên gọi `clearAllTables` khi logout một account?
7. Khi nào nên đếm pending notes?
8. Có được cộng số pending notes với số outbox events để thông báo số ghi chú không?
9. Xóa dữ liệu A có đồng nghĩa account A đã bị xóa trên server không?
10. Một WorkManager request bị cancel có bảo đảm PUT đã gửi chưa tới server không?
11. `generation` và `localRevision` khác nhau thế nào?
12. Worker cũ generation 12 có được finalize khi A login lại ở generation 14 không?
13. Một `Mutex` trong LogoutCoordinator có tự bảo vệ được worker ở tiến trình khác không?
14. Vì sao khi offline không thể xác nhận revoke server?
15. Xóa dòng Room có tự xóa file đính kèm không?
16. Xóa key mã hóa có đồng nghĩa xóa mọi backup không?
17. Khi cleanup một phần thất bại, có nên tự mở quyền xem A không?
18. Nếu B có work riêng, logout A có nên gọi cancelAllWork không?
19. ViewModel B có thể vô tình hiển thị Flow A không?
20. Sau logout A KEEP, B biết deep link A có được xem không?
21. Trong UI, vì sao xóa dữ liệu pending cần xác nhận riêng?
22. Trong test, “0 note pending” có nghĩa “0 dữ liệu local” không?
23. Với dữ liệu đã sync, xóa local có đảm bảo tải lại được không?
24. Vì sao cần kiểm thử qua process death và database file thật?
25. Vì sao chỉ unit test policy không chứng minh cleanup bảo mật?
26. Tại sao backup/flash storage ảnh hưởng ý nghĩa “xóa vĩnh viễn”?
27. Nếu A reauth, sync work nào được dùng?
28. Nếu app không có bảo vệ local đạt policy, nên làm gì với lựa chọn KEEP?
29. Khi logout offline, UI nên nói gì về server-side session?
30. Phần nào trong bài là sơ đồ/mã ví dụ, chưa phải chứng cứ kiểm thử thực?

### 31.1. Đáp án ngắn

1. Không; retention là chính sách riêng.
2. Có; thường phải cùng xảy ra trong phiên signed-out.
3. Thay đổi local chưa có server ACK.
4. Không; cần gate/repository/UI lock và encryption phù hợp.
5. Không lộ hoặc xóa nhầm giữa A/B.
6. Xóa luôn B và các bảng dùng chung.
7. Trước cảnh báo và kiểm tra lại ở thời điểm quyết định phá hủy.
8. Không; một note có thể có nhiều outbox operations.
9. Không.
10. Không; server có thể đã xử lý.
11. Generation bảo vệ phiên; revision bảo vệ nội dung.
12. Không; phải khớp thế hệ.
13. Không; mutex chỉ hiệu lực trong instance/tiến trình.
14. Không có kết nối để nhận xác nhận backend.
15. Không nếu file nằm ngoài database và không được cleanup.
16. Không; cần quản lý bản sao/khóa theo threat model.
17. Không; giữ khóa, báo partial cleanup và phục hồi.
18. Không; chỉ cancel work đúng account A.
19. Có nếu cache/collector không scope theo account/session.
20. Không; phải có authorization.
21. Nguy cơ mất thay đổi không có trên server.
22. Không; note đã sync và attachments vẫn có thể nhiều.
23. Phụ thuộc server/session/retention; không hứa luôn có.
24. Để chứng minh retention/purge bền vững ngoài RAM.
25. Không kiểm tra WorkManager, file, credential hay server.
26. SQL DELETE không đồng nghĩa mọi bản sao/byte biến mất.
27. Work mới với account A/generation mới, dựa trên outbox/pending.
28. Chặn theo policy hoặc áp dụng giải pháp bảo vệ đúng.
29. Đã khóa phiên trên thiết bị; chưa xác nhận revoke mọi nơi.
30. Những code/test fixture chưa chạy trên dự án thật.

## 32. Ghi nhớ

- **Đăng xuất, giữ/xóa dữ liệu cục bộ, tạm dừng đồng bộ và xóa account server là các quyết định khác nhau.**
- **Giữ + khóa + tạm dừng** thường là một tổ hợp cần thiết cho sổ tay offline có bản nháp chưa sync; không xem ba từ là ba lựa chọn hoàn toàn độc lập.
- **Đếm và cảnh báo những thay đổi chưa đồng bộ** trước khi xóa; không tự hủy bản nháp quý giá mà người dùng chưa hiểu hậu quả.
- **Phân vùng Room/attachments/outbox theo account** và bảo vệ ở repository/session; ẩn UI đơn thuần không đủ.
- **Account gate bền vững và generation** ngăn Worker/callback cũ tiếp tục dùng quyền của phiên trước.
- **Cancel WorkManager không rollback HTTP đã tới server**. Cần idempotency, credential scope, revision và kiểm tra gate trước khi finalize.
- **Local logout offline không chứng minh server session đã bị revoke**; UI phải báo đúng phạm vi.
- **Xóa dữ liệu A phải giữ nguyên B** trên thiết bị nhiều tài khoản; không dùng clearAllTables trên shared DB.
- **Xóa Room không tự xóa attachment, cache, backup hay account cloud**. Theo dõi cleanup nhiều store và giới hạn của forensic erasure.
- **Mã hóa và quản lý khóa phải được thiết kế thực**. Room không tự mã hóa; giữ dữ liệu sau logout phải phù hợp chính sách bảo vệ.
- **Khi reauth**, khôi phục pending/outbox bằng account và generation mới, không hồi sinh worker cũ.
- **Kiểm thử nhiều tầng:** pure policy, Room SQL/transaction, Compose UI, WorkManager race và E2E trên thiết bị/đường mạng.
- **Không coi các đoạn mã mẫu là kết quả chạy thực tế**; báo cáo PASS/FAIL/NOT RUN với bằng chứng rõ.

### Tài liệu tham khảo chính thức

- [Android Developers — Offline-first data layer](https://developer.android.com/topic/architecture/data-layer/offline-first).
- [Android Developers — Data layer in app architecture](https://developer.android.com/topic/architecture/data-layer).
- [Android Developers — Room persistence library](https://developer.android.com/training/data-storage/room).
- [Android Developers — Room DAO](https://developer.android.com/training/data-storage/room/accessing-data).
- [Android Developers — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager).
- [Android Developers — Manage and cancel work](https://developer.android.com/develop/background-work/background-tasks/persistent/how-to/manage-work).
- [Android Developers — Define work and constraints](https://developer.android.com/develop/background-work/background-tasks/persistent/getting-started/define-work).
- [Android Developers — WorkManager testing](https://developer.android.com/develop/background-work/background-tasks/testing/persistent/integration-testing).
- [Android Developers — Saving UI state in Compose](https://developer.android.com/develop/ui/compose/state-saving).
- [Android Developers — Navigation with Compose](https://developer.android.com/develop/ui/compose/navigation).
- [Android Developers — DataStore](https://developer.android.com/topic/libraries/architecture/datastore).
- [Android Developers — Android Keystore system](https://developer.android.com/privacy-and-security/keystore).
- [Android Developers — Data backup overview](https://developer.android.com/identity/data/backup).
- [Android Developers — Android app sandbox](https://source.android.com/docs/security/app-sandbox).
- [Android Developers — App-specific storage](https://developer.android.com/training/data-storage/app-specific).
- [Android Developers — Test apps on Android](https://developer.android.com/training/testing).
- [Google Play — Account deletion and user data policy](https://support.google.com/googleplay/android-developer/answer/13327111).
