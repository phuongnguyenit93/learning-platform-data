# Bảo đảm đăng xuất xóa đúng dữ liệu cục bộ và công việc đang chờ

Người dùng A đang dùng ứng dụng Nhật ký công việc trên một máy tính bảng dùng chung. Trong lúc không có mạng, A sửa công việc và thêm ảnh; ứng dụng ghi bản nháp vào database và tạo một yêu cầu đồng bộ đang chờ. A nhấn **Đăng xuất**, rồi người dùng B đăng nhập. Nếu ứng dụng chỉ xóa access token và chuyển về màn hình login, những bản ghi, ảnh, thông báo, bộ nhớ đệm và công việc nền của A vẫn có thể tồn tại. Tệ hơn, một tác vụ upload tạo từ phiên A có thể thức dậy khi B đã đăng nhập, dùng nhầm credential của B hoặc ghi kết quả vào giao diện của B.

Bài thuộc chương **Danh tính và phiên** của mô-đun **MOBILE_APPLICATION_DEVELOPMENT**, bao quát thiết kế, kiểm thử và phát hành ứng dụng Android/iOS, làm việc với SDK gốc, vòng đời, quyền truy cập, lưu trữ ngoại tuyến, tác vụ nền và cân nhắc giải pháp đa nền tảng. Trọng tâm là **thiết kế ranh giới sở hữu dữ liệu và công việc bất đồng bộ**, để một phiên đã kết thúc không còn quyền sử dụng tài nguyên của phiên ấy.

**Nguyên tắc trung tâm:** đăng xuất là một **quá trình chuyển trạng thái có rào chắn phiên (session fence), dọn dữ liệu đúng phạm vi và vô hiệu hóa công việc đang chờ**; không đơn giản là xóa một Boolean `isLoggedIn`. Quy trình phải chịu được hủy task đến muộn, process death giữa cleanup, mất mạng và đăng nhập lại nhanh, đồng thời không xóa nhầm tài khoản khác.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **đăng xuất trên thiết bị**, **chuyển tài khoản**, **gỡ tài khoản đã lưu**, **thu hồi phiên từ server** và **xóa tài khoản dịch vụ**.
2. Lập danh mục **credential, database, cache, file, ảnh, nháp, cookie, thông báo, pending work** cần dọn theo phạm vi sở hữu.
3. Thiết kế `accountScope`/`sessionGeneration` và một **durable logout fence** để ngăn tác vụ cũ ngay cả khi lệnh cancel đến muộn.
4. Xử lý bản sửa offline chưa đồng bộ minh bạch, không tự xóa dữ liệu khi người dùng chưa biết hậu quả và không bí mật giữ dữ liệu sau khi đã hứa xóa.
5. Dùng Android `WorkManager`, coroutines và storage theo account; dùng iOS `Task`, `BGTaskScheduler`, background `URLSession` và Keychain theo ranh giới phiên.
6. Giải thích vì sao **cancel request không đồng nghĩa server rollback**, và xóa database/file không có nghĩa xóa vật lý khỏi mọi backup.
7. Kiểm thử race logout–refresh token–upload–account switch, process death, force-stop/force-quit, bản build release và khôi phục dữ liệu.

## 2. Tình huống xuyên suốt và chính sách được chốt trước

Ứng dụng **Nhật ký công việc** hỗ trợ hai tài khoản thử **A** và **B**, lưu dữ liệu offline, upload ảnh bằng công việc nền và đăng nhập qua auth provider có access/refresh token. Dữ liệu bài:

| Mã | Chủ sở hữu | Nội dung | Trạng thái lúc A nhấn Đăng xuất |
|---|---|---|---|
| `CV-A101` | A | Báo cáo hiện trường | Đã commit local, chưa gửi server |
| `CV-A102` | A | Ảnh kiểm tra thiết bị | File ảnh local và upload pending |
| `CV-B201` | B | Lịch bàn giao | Bản cache offline riêng của B |

**Chính sách của bài học** (một đặc tả minh họa, không phải hành vi mặc định của mọi app):

- **Đăng xuất A:** vô hiệu hóa phiên A ngay trên thiết bị; xóa credential A, nội dung riêng tư local của A, file, bản nháp, hàng đợi A và dấu vết UI của A; **không xóa dữ liệu B**.
- **Dữ liệu chưa đồng bộ:** trước xác nhận đăng xuất, app cảnh báo rõ số bản sửa/ảnh chưa gửi. Người dùng chọn **Quay lại để đồng bộ/xuất dữ liệu nếu được phép** hoặc **Tiếp tục đăng xuất và xóa dữ liệu A trên thiết bị**. Không hứa upload xong khi offline.
- **Server:** local logout không xóa công việc A đã ghi ở server. Nếu có endpoint revoke token/session, thực hiện theo hợp đồng; khi offline không được giả vờ đã thu hồi phiên từ xa.
- **B:** nếu chính sách cho giữ cache B trên máy dùng chung, phải cô lập cache B khỏi A; không dùng token B để gửi outbox A.
- **Xóa tài khoản dịch vụ:** không tự chạy khi user chỉ nhấn Logout; đây là quy trình riêng, có xác nhận và policy khác.

Nếu sản phẩm muốn **giữ dữ liệu offline được mã hóa để A đăng nhập lại**, phải định nghĩa một chế độ khác với lời hứa “xóa dữ liệu A khỏi thiết bị”, giải thích cho user và kiểm thử khả năng cách ly. Không lén giữ bản nháp ngay cả khi UI đã báo “Đã xóa”.

### 2.1. Kết quả đúng của ví dụ A → B

1. A thấy cảnh báo CV-A101 và CV-A102 chưa sync, quyết định tiếp tục.
2. Ứng dụng ghi trạng thái **A không còn ACTIVE** trước khi bắt đầu dọn.
3. Scheduler được yêu cầu hủy công việc A; worker/callback còn sống kiểm tra và từ chối lease A cũ.
4. Dữ liệu/credential A được dọn theo manifest đã định và có cách tiếp tục nếu app crash giữa chừng.
5. UI trở về guest/login, không còn màn hình, notification preview hoặc ảnh riêng tư của A.
6. B đăng nhập và chỉ thấy dữ liệu B, kể cả callback A đến muộn hoặc app được hệ điều hành khởi động lại.
7. Nếu một request A **đã tới backend trước logout**, app không thể coi việc cancel là đã hoàn tác giao dịch; cần xử lý theo hợp đồng server.

## 3. “Đăng xuất” không phải một thao tác duy nhất

| Hành động | Phạm vi | Ví dụ | Điều không được suy ra |
|---|---|---|---|
| **Local sign-out** | App trên thiết bị | Xóa credential và state A local | Không chắc thu hồi được token server khi offline |
| **Session revocation** | Session/token ở auth provider | Gọi endpoint revoke | Không tự xóa file, Room và work local |
| **Sign out all devices** | Nhiều phiên do backend quản lý | Thu hồi các session trong tài khoản | Không thể hoàn toàn thực hiện bằng lệnh local-only |
| **Switch account** | Danh tính đang hoạt động | A → B | Không cho worker A dùng token B |
| **Remove saved account** | Account đã lưu trên máy | Gỡ A khỏi danh sách login | Chính sách có thể khác sign-out tạm |
| **Delete service account** | Dữ liệu tài khoản trên backend | Đóng tài khoản A | Không được thực hiện ngầm bởi Logout |
| **Clear app data / uninstall** | Cơ chế OS | Người dùng xóa dữ liệu app | Không tương đương logout và mọi backup/cloud copy |

### 3.1. Những credential phải được nhận diện đúng

- **Access token:** thường có hạn sử dụng và có thể đang được đính kèm vào request đã khởi tạo.
- **Refresh token:** có thể phát hành access token mới; cần lưu an toàn và xử lý revocation/rotation đúng provider.
- **Session cookie/SSO state:** có thể nằm trong browser, WebView, cookie jar hoặc SDK riêng; xóa một preference không có nghĩa đã xóa cookie ở mọi nơi.
- **Account ID:** định danh người dùng, **không** phải bằng chứng một session còn được phép truy cập.
- **Local encryption key:** nếu key còn mở được nội dung riêng tư sau logout thì chính sách xóa/không thể truy cập có thể chưa được đáp ứng.

Với OAuth/OIDC, local sign-out, token revocation và đăng xuất khỏi identity provider **có thể là các flow khác nhau**. Không tùy ý xóa cookie hệ thống của ứng dụng khác hoặc tuyên bố đã đăng xuất trên mọi thiết bị khi không có xác nhận từ backend.

## 4. Kiểm kê dữ liệu theo nguồn và owner

Trước khi viết code xóa, xác định **dữ liệu nằm ở đâu, thuộc ai và ai có thể ghi lại sau logout**.

| Tài nguyên | Owner/định danh sở hữu | Khi logout A | Nếu bỏ sót |
|---|---|---|---|
| Access/refresh token, cookie app-owned | Auth repository, A/session | Invalidate/xóa đúng credential A | Worker A còn quyền gửi API |
| Công việc trong local DB | `accountScope` và generation | Xóa row A theo policy | B thấy dữ liệu A |
| Draft chưa gửi | Draft store A | Cảnh báo trước, xóa sau xác nhận | Mất dữ liệu không báo hoặc rò sau logout |
| Pending sync/outbox | A, revision, operation ID | Hủy xử lý và dọn pending A | Worker gửi với token B |
| File ảnh/đính kèm | Manifest file A | Dọn file nguồn/temp riêng của A | Ảnh riêng tư còn trên thiết bị |
| Image/memory/disk cache | Namespace account hoặc global | Evict entry nhạy cảm A | Thumbnail A xuất hiện trên UI B |
| HTTP cache | Host + identity/credential policy | Không tái dùng response A cho B | Body API A lộ cho B |
| Search history/recent items | A | Xóa mục của A | Lộ tên công việc trong gợi ý |
| Notification/widget/shortcut | A hoặc app-wide | Gỡ/đổi nội dung A khi cần | Lộ tiêu đề trên lock screen |
| WorkManager work/input/tag | Scope + session generation | Cancel đúng work A và kiểm tra fence | Work A chạy sau process death |
| iOS BG task/URLSession transfer | Scope + transfer mapping | Cancel đúng request/transfer A | Callback A tới khi B login |
| ViewModel/StateFlow/SwiftUI state | UI owner của A | Reset state, navigation, snapshots | Back về màn hình A |
| Clipboard/share sheet/external files | Có thể ngoài sandbox app | Hạn chế sao chép, không hứa xóa bên ngoài | Cam kết xóa quá phạm vi |
| Telemetry/crash report/backups | Hệ thống/đối tác | Retention và bảo vệ dữ liệu theo policy riêng | Xóa local không xóa bản đã gửi |
| Dữ liệu B | Scope B | **Không động tới** | Xóa nhầm tài khoản khác |

**Bẫy:** nếu database chung chứa cả A và B, `deleteDatabase()` sẽ phá dữ liệu B. Phải scope row/file, hoặc thiết kế database riêng mỗi account. Nếu database chỉ chứa A và policy cho phép xóa toàn bộ, xóa file DB có thể phù hợp sau khi đóng mọi connection/writer; vẫn cần dọn cache, file ảnh, WorkManager và credential ở các nơi khác.

### 4.1. Một dòng DELETE chưa giải quyết mọi dữ liệu

Cache ảnh có RAM, disk và temporary file; cookie có WebView/app-local và browser session; Room row có thể chỉ chứa đường dẫn file. Vì vậy cần bảng kiểm kê gồm **nguồn tạo**, **định danh scope**, **cách xóa** và **cách kiểm chứng sau xóa**. Không kết luận đã xóa hết chỉ vì câu truy vấn `SELECT COUNT(*) FROM tasks` bằng 0.

## 5. Threat model và các bất biến bắt buộc

### 5.1. Những gì cần bảo vệ

- **Bí mật:** không hiển thị/đọc được nội dung A sau logout, đặc biệt trên thiết bị dùng chung.
- **Toàn vẹn:** task cũ A không được sửa dữ liệu B hoặc đánh dấu synced nhầm revision.
- **Khả dụng:** B không bị cản bởi worker A retry vô hạn; cleanup bị gián đoạn có thể tiếp tục.
- **Minh bạch:** A biết nháp chưa sync sẽ bị xóa; app không báo server đã nhận khi chưa có ACK.
- **Đúng phạm vi:** cleanup A không xóa B hoặc dữ liệu app-wide không liên quan.

### 5.2. Bất biến cần được kiểm thử

| Mã | Bất biến |
|---|---|
| **INV-01** | Sau khi logout A được xác nhận và durable fence đã ghi, các thao tác **mới** của lease A cũ không được phép bắt đầu theo state app. |
| **INV-02** | Request A đã tới server **trước** fence có thể vẫn tạo hiệu ứng; cancel không phải rollback. |
| **INV-03** | Callback/ACK của A không ghi vào UI, credential, cache hoặc revision của B. |
| **INV-04** | Khi cleanup A hoàn tất, dữ liệu local thuộc phạm vi A đã bị xóa/không truy cập theo chính sách. |
| **INV-05** | Dữ liệu B giữ nguyên khi chỉ logout A, kể cả dùng chung database. |
| **INV-06** | Worker A không được dùng token B, kể cả sau process death và restart. |
| **INV-07** | Nếu app crash giữa cleanup, lần mở tiếp phát hiện tombstone và tiếp tục trước khi dùng namespace có thể xung đột. |
| **INV-08** | Offline logout không được tuyên bố remote token revocation đã thành công nếu server chưa xác nhận. |
| **INV-09** | File cleanup chỉ xóa path do namespace A đã kiểm soát, không tin path từ deep link/input. |
| **INV-10** | WorkManager/BGTask COMPLETED không phải bằng chứng mọi dữ liệu đã sync hoặc đã xóa. |

**Giới hạn của INV-01:** client có thể ngăn bắt đầu thao tác mới trong vùng nó kiểm soát, nhưng không thể ngăn server commit một request **đã gửi từ trước**. Server-side token revocation, authorization và idempotency là ranh giới bổ sung, có độ trễ và semantics riêng.

## 6. Rào phiên: account scope và session generation

Mỗi thao tác bất đồng bộ mang **lease có kiểu**:

```text
Tài khoản: A
Storage scope (opaque): scope-A      [thực tế dùng ID ngẫu nhiên]
Session generation: 7
Lease: (scope-A, 7)

Logout:
  SessionFence(scope-A, 7) -> SIGNING_OUT
  Ghi durable fence trước khi dọn file/worker
  Request hoặc callback lease (scope-A, 7) -> stale

Login mới cùng A:
  Lease mới (scope-A-new, 1) HOẶC (scope-A, 8)
  Cleanup gen7 không được xóa dữ liệu gen8.
```

`scopeKey` nên là ID nội bộ opaque, không dùng email/phone number trong WorkManager tag, URLSession identifier hoặc log. `generation` cần tăng/không tái sử dụng, hoặc dùng session ID ngẫu nhiên với namespace mới. Có thể chọn **chặn re-login tới khi cleanup cũ hoàn tất** thay vì version hóa tất cả tài nguyên; lựa chọn phải rõ.

### 6.1. Fence phải bền vững

**Không đủ:**

```kotlin
// PHẢN VÍ DỤ: chỉ sống trong bộ nhớ tiến trình.
var isLoggedIn = false
// Worker có thể được hệ thống chạy lại sau process death.
```

**Cần có:**

1. Session record durable với `ACTIVE / SIGNING_OUT / CLEANUP_PENDING / CLEARED` và generation.
2. Khi user xác nhận, ghi **không còn ACTIVE** qua transaction hoặc cơ chế đồng bộ phù hợp **trước** khi xóa các tài nguyên khác.
3. Worker/network operation mang lease lúc tạo; kiểm tra lease khi bắt đầu, trước thao tác nhạy cảm, sau kết quả và trước local commit.
4. Dữ liệu phân vùng theo scope/generation; cleanup của gen cũ **không** xóa phiên mới.
5. Cleanup journal/tombstone tồn tại tới khi xác minh hoàn tất và có thể chạy lại idempotent sau crash.

Không có một transaction duy nhất đồng thời trên **Room + filesystem + Keychain/Keystore + backend**. Phương án thực tế là state machine có bước an toàn đầu tiên (fence), cleanup theo phạm vi và khả năng retry khi app mở lại. Với sản phẩm nhạy cảm, **mã hóa theo khóa riêng từng scope** có thể hỗ trợ thu hồi quyền đọc; vẫn phải quản lý bản sao, backups và tệp tạm.

### 6.2. Sơ đồ hai pha

```mermaid
flowchart TD
    ASK["A nhấn Đăng xuất"] --> UNSENT{"Còn nháp/file chưa đồng bộ?"}
    UNSENT -->|Có| WARN["Giải thích hậu quả và lựa chọn"]
    WARN -->|Quay lại| STOP["Giữ phiên; chưa bắt đầu logout"]
    WARN -->|Xác nhận| FENCE["Persist SIGNING_OUT"]
    UNSENT -->|Không| FENCE
    FENCE --> LOCK["Ẩn UI, chặn request mới A"]
    LOCK --> CANCEL["Yêu cầu cancel task/work/transfer A"]
    CANCEL --> REVOKE["Best-effort remote revoke nếu có thể"]
    REVOKE --> WIPE["Xóa token, rows, files, cache, notification A"]
    WIPE --> VERIFY{"Xác minh dọn đúng scope?"}
    VERIFY -->|Chưa| JOURNAL["Giữ tombstone, tiếp tục khi app mở"]
    JOURNAL --> WIPE
    VERIFY -->|Có| DONE["Đánh dấu CLEARED; guest/login"]
```

Không bắt UI chờ một cleanup file dài mà chưa có kiến trúc; nhưng **đừng để nội dung A xuất hiện lại** trong lúc dọn. Nếu cleanup lỗi, giữ journal và báo/tiếp tục, không tự đánh dấu `CLEARED`. Remote revoke có thể thất bại khi offline; local logout vẫn phải khóa dữ liệu.

### 6.3. Hợp đồng theo trạng thái

| Trạng thái | Request dùng token A | Hiển thị dữ liệu A | Work A |
|---|---|---|---|
| `ACTIVE` | Theo session và authorization | Có quyền theo account | Có thể hoạt động theo lease |
| `SIGNING_OUT` | Chỉ flow revoke được thiết kế riêng và hữu hạn; không request nghiệp vụ mới | **Không** | Yêu cầu cancel, worker từ chối lease |
| `CLEANUP_PENDING` | Không | Không | Không có quyền chạy nghiệp vụ; cleanup có thể tiếp tục |
| `CLEARED` | Credential A không còn ở local | Dữ liệu A đã dọn theo policy | Không còn tác vụ A có quyền tiếp tục |

**Tính đúng thứ tự:** chặn thao tác mới **trước** khi dọn xong. Trong vài giây cleanup, token refresh callback hay nút Save cũ có thể vẫn đến.

## 7. Race condition: cancel không đủ

### 7.1. Server ACK đến muộn

```text
T1  Phiên A/gen7 gửi PUT CV-A101 (operation op-A101-r3).
T2  A logout -> fence gen7 không ACTIVE.
T3  App yêu cầu cancel network.
T4  Server đã nhận/commit trước khi kết nối bị ngắt.
T5  B login gen1.
T6  Callback cũ của A nhận ACK.

Sai: callback ghi "synced" vào singleton hoặc danh sách B.
Đúng: callback kiểm tra gen7 stale -> không đụng UI/local B;
      server effect được reconcile theo hợp đồng riêng.
```

**Kiểm tra lease trước và sau request** là cần thiết, nhưng có race giữa lần kiểm tra cuối và packet đến server. Server vẫn phải xác thực/ủy quyền, có idempotency và hỗ trợ revocation thích hợp. Không hứa cancel làm rollback server.

### 7.2. Refresh token cạnh tranh với logout

```text
T1  Request A gặp 401, auth manager bắt đầu refresh.
T2  A logout -> durable fence SIGNING_OUT.
T3  Auth callback trả access/refresh token mới.

Sai: lưu token mới rồi set loggedIn=true.
Đúng: kiểm tra lease/generation dưới session store;
      callback stale bị hủy, không ghi token/không mở lại route.
```

Kiểm tra generation và ghi token nên được thực hiện **trong cùng vùng đồng bộ hóa** do session store/actor/Mutex quản lý. Boolean trong UI không thể chống một refresh callback đã bay qua mạng.

### 7.3. Login lại nhanh cùng A

Nếu A logout gen7, rồi đăng nhập lại gen8 trước khi xóa hết file gen7, một lệnh `deleteAllDataForAccount(A)` chạy đến muộn có thể xóa dữ liệu gen8. Chọn một trong hai chính sách:

- **Chặn dùng namespace A cho tới khi cleanup gen7 hoàn tất**, hoặc
- **Namespace dữ liệu theo generation/session** để cleanup chỉ áp dụng gen7.

Tương tự, worker gen7 không được mark synced hay cập nhật authorization của gen8 chỉ vì `userId` bằng nhau. Gắn request với lease, không gắn với tên tài khoản đơn thuần.

## 8. Android: phân vùng dữ liệu Room và file theo account

Với database chung cho nhiều tài khoản, **mọi bảng chứa nội dung riêng tư** cần khóa scope. Database riêng từng account có thể giúp cleanup, nhưng vẫn phải quản lý ảnh, cache, thông báo, WorkManager và credential ở các nơi khác.

### 8.1. Schema và câu xóa có phạm vi

```kotlin
import androidx.room.Dao
import androidx.room.Entity
import androidx.room.PrimaryKey
import androidx.room.Query

@Entity(tableName = "task_records")
data class TaskRecordEntity(
    @PrimaryKey val recordKey: String,
    val scopeKey: String,
    val generation: Long,
    val taskId: String,
    val title: String,
    val revision: Long
)

@Entity(tableName = "pending_operations")
data class PendingOperationEntity(
    @PrimaryKey val operationId: String,
    val scopeKey: String,
    val generation: Long,
    val taskId: String,
    val revision: Long,
    val state: String,
    val attachmentRef: String?
)

@Dao
interface AccountDataDao {
    @Query(
        "SELECT * FROM pending_operations " +
        "WHERE scopeKey = :scope AND generation = :generation " +
        "AND state = 'pending'"
    )
    suspend fun pending(
        scope: String,
        generation: Long
    ): List<PendingOperationEntity>

    @Query(
        "DELETE FROM pending_operations " +
        "WHERE scopeKey = :scope AND generation = :generation"
    )
    suspend fun deletePending(scope: String, generation: Long)

    @Query(
        "DELETE FROM task_records " +
        "WHERE scopeKey = :scope AND generation = :generation"
    )
    suspend fun deleteTasks(scope: String, generation: Long)
}
```

**Những lưu ý:**

- `recordKey`/`operationId` phải duy nhất theo schema, kể cả giữa tài khoản; nếu cần chọn khóa ghép hoặc ID toàn cục.
- Các lệnh DELETE lọc **cả scope lẫn generation**, không xóa tất cả row hoặc chọn theo `taskId` đơn thuần.
- Dọn nhiều bảng nên trong **Room transaction**. Xóa file ảnh ngoài database vẫn là bước riêng có thể thất bại, không nằm trong transaction SQL.
- `pending()` chỉ phục vụ worker; cleanup phải dọn **mọi** operation A, gồm pending, in-flight, retryable và blocked.
- Dữ liệu legacy chưa có `scopeKey` phải được migration/đối chiếu quyền sở hữu an toàn. Không tự gán row cũ cho tài khoản vừa login.
- Nếu còn writer của A, sau khi xóa DB một callback cũ có thể ghi lại. **Fence phải chặn writer trước cleanup**.

### 8.2. File store theo namespace

```text
App-private files/
  scopes/
    <opaque-scope-A>/
      generation-7/
        attachments/<opaque-file-ID>.jpg
        drafts/<opaque-draft-ID>.json
    <opaque-scope-B>/
      generation-2/
        attachments/<opaque-file-ID>.jpg
```

Khi cleanup: lấy namespace từ session store đã xác minh; bảo đảm path nằm dưới app-private root; không ghép raw email/deep link/URI; xử lý path traversal/symlink và chỉ xóa thư mục của lease A. **Đừng xóa row trước khi mất dấu mọi file reference**: lưu file manifest hoặc cleanup journal độc lập. Dọn thumbnail/cache và chặn decoder/writer cũ tái tạo ảnh từ dữ liệu A.

File đã chia sẻ tới app khác, gallery, cloud drive hoặc clipboard có thể **ngoài quyền xóa của ứng dụng**. Không hứa logout thu hồi mọi bản sao bên ngoài sandbox.

## 9. Android: WorkManager gắn với lease của phiên

`WorkManager` lưu request có thể chạy lại theo điều kiện OS. Nếu WorkRequest A được enqueue trước logout, việc đóng Activity không làm nó tự biến mất. Dùng **scope + generation** để hủy đúng request và để worker biết request cũ.

### 9.1. Tag, tên work và InputData không chứa bí mật

```kotlin
import android.content.Context
import androidx.work.Constraints
import androidx.work.ExistingWorkPolicy
import androidx.work.NetworkType
import androidx.work.OneTimeWorkRequestBuilder
import androidx.work.WorkManager
import androidx.work.workDataOf

data class SessionLease(
    val scopeKey: String,    // Opaque ID, KHÔNG phải email.
    val generation: Long
)

fun syncTag(lease: SessionLease) =
    "sync:" + lease.scopeKey + ":g" + lease.generation

fun scheduleSync(context: Context, lease: SessionLease) {
    val request = OneTimeWorkRequestBuilder<AccountSyncWorker>()
        .setInputData(
            workDataOf(
                "scopeKey" to lease.scopeKey,
                "generation" to lease.generation
            )
        )
        .addTag(syncTag(lease))
        .setConstraints(
            Constraints.Builder()
                .setRequiredNetworkType(NetworkType.CONNECTED)
                .build()
        )
        .build()

    WorkManager.getInstance(context).enqueueUniqueWork(
        syncTag(lease),
        ExistingWorkPolicy.KEEP,
        request
    )
}

fun requestCancelSync(context: Context, lease: SessionLease) {
    WorkManager.getInstance(context)
        .cancelAllWorkByTag(syncTag(lease))
}
```

**Giới hạn:** `scopeKey` là mã opaque không nhạy cảm; WorkManager metadata/InputData không phải nơi cất token, cookie, file ảnh hoặc nội dung công việc. `ExistingWorkPolicy.KEEP` giúp giảm một số request trùng, **không tự bảo đảm pending item mới xuất hiện ngay khi worker kết thúc sẽ được gửi**; cần cơ chế quét outbox/schedule lại.

`cancelAllWorkByTag` phát lệnh hủy và trả một `Operation`; **không bảo đảm mạng/DB dừng tại thời điểm hàm trả về**. Khi chỉ logout A, không dùng `cancelAllWork()` vì có thể hủy cả tác vụ B/app-wide. Không tự xóa WorkManager database nội bộ.

### 9.2. Worker kiểm tra fence trước và sau network

```kotlin
import android.content.Context
import androidx.work.CoroutineWorker
import androidx.work.WorkerParameters
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.ensureActive
import java.io.IOException
import kotlin.coroutines.coroutineContext

interface DurableSessionFence {
    suspend fun isActive(lease: SessionLease): Boolean
}

interface ScopedAuthStore {
    suspend fun credentialFor(lease: SessionLease): String?
}

interface ScopedOutbox {
    suspend fun pendingBatch(lease: SessionLease):
        List<PendingOperationEntity>

    suspend fun upload(
        op: PendingOperationEntity,
        credential: String
    ): UploadOutcome

    suspend fun markSyncedIfCurrent(
        lease: SessionLease,
        operationId: String,
        revision: Long
    )
}

enum class UploadOutcome {
    ACCEPTED, RETRYABLE, REQUIRES_ACTION
}

interface AccountServices {
    val fence: DurableSessionFence
    val auth: ScopedAuthStore
    val outbox: ScopedOutbox
}

class AccountSyncWorker(
    context: Context,
    params: WorkerParameters
) : CoroutineWorker(context, params) {
    override suspend fun doWork(): Result {
        val scope = inputData.getString("scopeKey")
            ?: return Result.failure()
        val generation = inputData.getLong("generation", -1L)
        if (generation < 0) return Result.failure()
        val lease = SessionLease(scope, generation)

        // Service locator minh họa; production có thể dùng WorkerFactory/DI.
        val services = applicationContext as AccountServices
        if (!services.fence.isActive(lease)) return Result.success()

        return try {
            for (op in services.outbox.pendingBatch(lease)) {
                coroutineContext.ensureActive()
                if (!services.fence.isActive(lease)) return Result.success()
                val credential = services.auth.credentialFor(lease)
                    ?: return Result.success()

                when (services.outbox.upload(op, credential)) {
                    UploadOutcome.ACCEPTED -> {
                        if (!services.fence.isActive(lease)) {
                            return Result.success()
                        }
                        services.outbox.markSyncedIfCurrent(
                            lease, op.operationId, op.revision
                        )
                    }
                    UploadOutcome.RETRYABLE -> return Result.retry()
                    UploadOutcome.REQUIRES_ACTION -> return Result.failure()
                }
            }
            Result.success()
        } catch (cancelled: CancellationException) {
            throw cancelled
        } catch (network: IOException) {
            if (services.fence.isActive(lease)) {
                Result.retry()
            } else {
                Result.success()
            }
        }
    }
}
```

Đây là **khung thuật toán**, chưa có HTTP/Room thật hoặc DI. `markSyncedIfCurrent` phải dùng transaction có điều kiện **lease + operationId + revision** ở DB, không chỉ dựa vào Boolean đọc trước request. `upload` cần gửi idempotency key ổn định được backend kiểm tra; `Result.success()` của WorkManager không phải ACK từng item. Worker phải xử lý account switch, 401/403, conflict và race reschedule trong triển khai thực.

Không bắt `Exception` rồi nuốt `CancellationException` để tự trả `retry()`. Dù worker kiểm tra fence hai lần, **request đã đi tới server trước logout có thể vẫn được commit**; hệ thống cần revocation/authorization/idempotency phía server. Lệnh cancel chỉ làm giảm cơ hội task tiếp tục, không phải ranh giới bảo mật duy nhất.

### 9.3. Phân biệt WorkInfo và trạng thái nghiệp vụ

| WorkInfo | Outbox của A | UX |
|---|---|---|
| ENQUEUED, chưa có mạng | Pending, A còn ACTIVE | “Đã lưu trên thiết bị; chờ đồng bộ” |
| RUNNING | Operation đang gửi | “Đang đồng bộ”, nếu UI còn thuộc A |
| CANCELLED sau logout | Dữ liệu A đang được cleanup | Không gửi tiếp, không tự kết luận server đã rollback |
| SUCCEEDED | Một batch đã xong; vẫn có thể còn mục pending | Phải kiểm tra ACK/revision từng operation |
| FAILED | Cần xử lý lỗi | Không báo synced |

## 10. Android: LogoutCoordinator có journal và cleanup idempotent

Không có API OS “xóa tất cả tài nguyên của A, giữ nguyên B” cho mọi SDK. Cần một **use case điều phối** gọi các adapter sở hữu dữ liệu đã được kiểm kê.

### 10.1. Định nghĩa hợp đồng các adapter

```kotlin
interface LogoutJournal {
    // Persist SIGNING_OUT trong transaction/serialization của session store.
    suspend fun beginIfCurrent(lease: SessionLease): Boolean
    // Chỉ khi mọi bước cleanup bắt buộc được xác minh.
    suspend fun markCleared(lease: SessionLease)
}

interface ScopedCredentialCleaner {
    suspend fun removeFor(lease: SessionLease)
}

interface ScopedLocalCleaner {
    suspend fun deleteOwnedDbRows(lease: SessionLease)
    suspend fun deleteOwnedFiles(lease: SessionLease)
    suspend fun evictCaches(lease: SessionLease)
    suspend fun clearOwnedNotifications(lease: SessionLease)
}

interface RemoteRevoker {
    suspend fun tryRevokeCurrentSession(lease: SessionLease): Boolean
}
```

Xóa hai lần cùng resource đã vắng nên là trường hợp idempotent. Nếu khóa file bị dùng hoặc storage báo lỗi, giữ tombstone và kiểm tra lại sau, **không ghi CLEARED giả**. Mỗi adapter phải nhận lease cụ thể, không xóa “tất cả user”.

### 10.2. Use case minh họa

```kotlin
import android.content.Context
import kotlinx.coroutines.withTimeoutOrNull
import java.io.IOException

data class LogoutOutcome(
    val clearedLocally: Boolean,
    val revokedRemotely: Boolean
)

class LogoutUseCase(
    private val context: Context,
    private val journal: LogoutJournal,
    private val credentials: ScopedCredentialCleaner,
    private val cleaner: ScopedLocalCleaner,
    private val revoker: RemoteRevoker
) {
    suspend fun logoutAfterConfirmation(lease: SessionLease): LogoutOutcome {
        // 1. Fence durable là bước chặn quyền quan trọng nhất.
        if (!journal.beginIfCurrent(lease)) {
            return LogoutOutcome(clearedLocally = false, revokedRemotely = false)
        }

        // 2. Yêu cầu hủy; worker vẫn phải kiểm tra fence.
        requestCancelSync(context, lease)

        // 3. Best effort remote revoke, không chờ vô hạn khi offline.
        val remoteRevoked = try {
            withTimeoutOrNull(2_000L) {
                revoker.tryRevokeCurrentSession(lease)
            } == true
        } catch (_: IOException) {
            false
        }
        // remoteRevoked cần được phản ánh riêng trong policy/trạng thái.

        // 4. Nếu app crash, journal giữ trạng thái chưa CLEARED.
        credentials.removeFor(lease)
        cleaner.deleteOwnedDbRows(lease)
        cleaner.deleteOwnedFiles(lease)
        cleaner.evictCaches(lease)
        cleaner.clearOwnedNotifications(lease)

        // 5. Chỉ đánh dấu hoàn tất khi tất cả bước bắt buộc thành công.
        journal.markCleared(lease)
        return LogoutOutcome(clearedLocally = true, revokedRemotely = remoteRevoked)
    }
}
```

**Đây là mã minh họa, chưa phải implementation production hoàn chỉnh.** Cần lưu **tiến độ từng bước** vào cleanup journal hoặc cơ chế idempotent tương đương; runner có thể tiếp tục khi app mở lại, vì crash/cancellation có thể xảy ra giữa các câu lệnh. `LogoutOutcome` phân biệt **local cleanup** với **remote revocation**; nếu trả `clearedLocally = false` khi lease không còn ACTIVE, caller phải đọc trạng thái journal để phân biệt đang dọn, đã dọn hoặc lease không hợp lệ, chứ không tự suy đây là lỗi chưa đăng xuất. Server revoke có thể không khả dụng khi offline, nhưng local fence và dọn dữ liệu vẫn phải được tiến hành theo chính sách.

Không có transaction duy nhất bao trùm Room, filesystem, Android Keystore và backend. Khi dọn dữ liệu gồm các thao tác lâu, không trông chờ `finally`, `onStop` hay `onDestroy` luôn chạy. Nếu `beginIfCurrent` thành công nhưng phần xóa chưa kết thúc, màn hình cũ đã phải bị ẩn/khóa; lần mở sau tiếp tục cleanup trước khi cho dùng namespace có thể xung đột.

### 10.3. Cần lập kế hoạch phục hồi theo loại dữ liệu

| Bước | Atomic với Room? | Cách phục hồi |
|---|---|---|
| Fence + cleanup journal trong cùng DB | Có nếu chung transaction/store | Đọc journal sau restart |
| Xóa rows A trong một Room DB | Có thể dùng Room transaction | Xóa theo scope, idempotent |
| Xóa file A trên filesystem | **Không** nằm trong SQL transaction | File manifest + retry |
| Xóa token/khóa lưu an toàn | API của storage riêng | Kiểm tra lỗi, không để key A mở dữ liệu |
| Hủy WorkManager | Scheduler riêng, bất đồng bộ | Worker kiểm tra fence; theo dõi khi cần |
| Remote token revocation | Network/backend | Best effort, status riêng, không nói đã revoke nếu chưa ACK |

## 11. Android: xóa credential, cache, notification và UI

### 11.1. Credential storage và khóa mã hóa

Android Keystore có thể giữ khóa mật mã do OS quản lý. Token thường được lưu qua một credential repository dùng cơ chế bảo vệ phù hợp với phiên bản Android và thư viện của dự án. **Không đặt access/refresh token** trong WorkManager InputData, Intent extras, deep link, log, analytics hoặc preferences không được bảo vệ.

Trước khi xóa cần biết:

- Token A và B được lưu bằng **khóa riêng** hay chung một khóa?
- Khi xóa token A, có xóa nhầm B không?
- Có một refresh callback đang chờ có thể **ghi token A trở lại** sau khi delete không?
- Có cookie app-local trong WebView, OkHttp CookieJar hoặc auth SDK khác phải dọn theo phạm vi không?
- Key có được backup/restore không, và dữ liệu phụ thuộc key có sống sót trong backup rồi không mở được sau restore không?

**Không xóa key mã hóa dùng chung** cho dữ liệu B chỉ vì A logout. Nếu thiết kế một key riêng mỗi tài khoản/phiên, việc xóa key có thể làm các ciphertext thuộc A không còn đọc được **trong phạm vi giả định không còn bản sao key**, nhưng vẫn phải dọn file/cache và đánh giá bản sao, backup, dữ liệu đã giải mã trong RAM.

### 11.2. UI và navigation phải quên A

- Xóa state thuộc A khỏi `ViewModel`, Compose state, navigation back stack, search history và selection; đưa root về guest/login.
- Ngừng collector và image loading tasks còn tham chiếu A; nếu `Flow`/callback cũ phát kết quả, phải kiểm tra session generation.
- Xóa/đổi local notification, badge, app widget và shortcut chứa tiêu đề/ảnh A theo API và policy; đừng xóa notification của B không liên quan.
- Không hiển thị thumbnail A trong lúc đang tải tài khoản B vì cache key thiếu account scope.
- Với recent-app snapshot và màn hình khóa, cân nhắc cơ chế che dữ liệu nhạy cảm đúng phiên bản Android và nhu cầu sản phẩm; **xóa ViewModel không đồng nghĩa snapshot OS đã biến mất ngay**.
- Không đợi `Activity.onDestroy()` mới dọn: callback cuối không được đảm bảo khi process bị hệ thống thu hồi.

Một màn hình login đã hiện lên **chưa phải bằng chứng** local data, cookie, token, file và work đều đã được xóa. Test cần đọc trạng thái các thành phần liên quan theo phạm vi môi trường test.

### 11.3. Khác biệt giữa cancel và logout khi offline

Nếu A logout lúc WorkManager còn chờ mạng, không cần bật mạng hoặc **ép gửi hết** trước khi cho người dùng đăng xuất. Theo policy của bài, sau khi A được cảnh báo và xác nhận, local data A bị xóa. Nếu backend đã nhận một phần request từ trước, việc khôi phục/đối soát phải diễn ra sau này qua server **khi có account hợp lệ**, không dựa vào outbox A đã bị xóa.

Xoay màn hình không phải logout. Background app cũng không phải logout. Process bị OS kill khác user force-stop. Sử dụng đúng trạng thái session và **không dọn A chỉ vì một Activity/Fragment bị destroy**.

## 12. iOS: Swift concurrency và session coordinator

Swift `Task`, `Task.detached`, SwiftUI `.task(id:)` và background transfer có các owner khác nhau. Hủy một `Task` của View thường chỉ dừng tác vụ UI; nó không hủy mọi URLSession transfer đã đăng ký hoặc BG task được iOS giao.

### 12.1. Actor trong bộ nhớ không thay durable fence

Ví dụ actor quản lý **các Task UI** của một phiên:

```swift
import Foundation

struct SessionLease: Hashable, Sendable {
    let scopeKey: String    // Opaque namespace
    let generation: Int64
}

actor ForegroundTaskRegistry {
    private var activeTasks: [UUID: Task<Void, Never>] = [:]

    func register(
        id: UUID,
        task: Task<Void, Never>
    ) {
        activeTasks[id] = task
    }

    func finish(id: UUID) {
        activeTasks.removeValue(forKey: id)
    }

    func cancelAll() {
        let tasks = Array(activeTasks.values)
        activeTasks.removeAll()
        for task in tasks {
            task.cancel()
        }
    }
}
```

**Giới hạn cực kỳ quan trọng:** actor này chỉ giữ `Task` **trong RAM**, không tự sống qua process death, không biết worker của hệ điều hành và không có ranh giới theo nhiều account trong code demo. Trong app thực, cần registry theo lease, và **persistent SessionFenceStore** (Core Data/SQLite hoặc kho state phù hợp) để callback/background transfer kiểm tra `ACTIVE/generation` trước khi ghi lại dữ liệu.

**Cancellation trong Swift là hợp tác.** `Task.cancel()` không thể đảm bảo I/O đã phát tới backend bị hủy trước commit, cũng không xóa credentials/file. Logic cập nhật UI trong `@MainActor` vẫn phải so lease trước khi đặt state mới.

### 12.2. Keychain: xóa chính xác account/service

Trên iOS, Keychain thường là nơi lưu credentials/secret qua API được hệ điều hành bảo vệ. Khi xóa credential, dùng **query theo class + service + account**, không gọi một hàm xóa tất cả keychain items của app nếu B còn cần tài nguyên khác.

```swift
import Foundation
import Security

enum CredentialCleanupError: Error {
    case keychainStatus(OSStatus)
}

func removeKeychainCredential(
    service: String,
    accountKey: String
) throws {
    let query: [String: Any] = [
        kSecClass as String: kSecClassGenericPassword,
        kSecAttrService as String: service,
        kSecAttrAccount as String: accountKey
    ]

    let result = SecItemDelete(query as CFDictionary)
    guard result == errSecSuccess || result == errSecItemNotFound else {
        throw CredentialCleanupError.keychainStatus(result)
    }
}
```

**Lưu ý trước khi áp dụng:**

- `accountKey` trong ví dụ là định danh **Keychain item** đã được app quản lý, không phải địa chỉ email tự lấy từ input; phải thống nhất với cách ghi.
- Nếu có nhiều item (access token, refresh token, khóa file), nhiều `kSecAttrService`, access group hoặc `kSecAttrSynchronizable` khác nhau, cần **inventory và xóa đúng từng phạm vi**.
- `errSecItemNotFound` có thể coi như bước xóa idempotent thành công; lỗi khác không được nuốt rồi báo logout hoàn tất.
- Một số Keychain item có thể **tồn tại qua uninstall/reinstall hoặc đồng bộ tùy cấu hình**, nên không dùng việc uninstall app như một bằng chứng chắc chắn credentials đã biến mất. Cần chính sách fresh-install/reset đúng sản phẩm và kiểm thử trên thiết bị.
- Nếu B dùng chung encryption key, không xóa khóa chung. Nếu data A yêu cầu thu hồi quyền đọc, xem xét mã hóa theo scope/key riêng được quản lý phù hợp.

### 12.3. UserDefaults, file, Core Data, SwiftData

`UserDefaults` thích hợp cho cấu hình không nhạy cảm, **không phải kho token**. Xóa các key nhạy cảm/nhận diện A theo namespace; đừng gọi xóa toàn bộ domain nếu còn lưu dữ liệu app-wide/B. Nếu dùng `Core Data`, `SwiftData` hoặc SQLite:

1. Gắn record với accountScope/generation và đặt predicate xóa theo scope.
2. Đảm bảo các context/actor/writer cũ của A không tiếp tục save sau logout.
3. Dọn file attachment, thumbnail và temporary export thuộc A; xác minh sandbox path.
4. Kiểm tra WAL, snapshot, database backup và file protection policy. **Xóa row không đồng nghĩa mọi byte cũ biến mất ngay khỏi flash**.
5. Khi logout A giữa lúc B đang mở scene khác, phải quyết định chính sách đa cửa sổ và phân vùng state; không xóa UI của B chỉ vì một scene của A đăng xuất.

Với dữ liệu đặc biệt nhạy cảm, chọn file protection/encryption key và backup exclusions phù hợp. File protection có thể ảnh hưởng tới việc truy cập dữ liệu khi thiết bị khóa; cân nhắc tác vụ nền với security policy chứ không hạ bảo vệ chỉ để một BGTask chạy được.

## 13. iOS: BGTaskScheduler và background URLSession khi logout

### 13.1. Hai đối tượng khác nhau

- `BGTaskScheduler` quản lý **yêu cầu cấp cơ hội thực thi trong nền**. Hủy request chưa được giao **không đồng nghĩa hủy mã đang chạy**, và scheduler không phải database lưu pending operations.
- Background `URLSession` có cơ chế transfer do hệ thống quản lý ngoài process. Một upload từ file có thể còn callback/kết quả **sau khi app chuyển nền hoặc được OS khởi động lại** trong điều kiện hỗ trợ.
- `URLSession.shared.data(for:)` thông thường không có hợp đồng background transfer giống một background session.
- App phải liên kết cả scheduled work lẫn URLSession task với **lease và operation ID lưu bền vững**.

Nếu app đang logout A, lệnh hủy scheduler không đủ: **handler** khi được cấp lượt phải kiểm tra durable fence trước khi gửi. Delegate callback phải kiểm tra scope/generation trước khi cập nhật database hoặc UI.

### 13.2. Hủy pending BGTaskRequest đúng identifier

```swift
import BackgroundTasks

func cancelAccountRefreshRequest(identifier: String) {
    // Identifier phải là request do app đã đăng ký cho scope phù hợp.
    BGTaskScheduler.shared.cancel(
        taskRequestWithIdentifier: identifier
    )
}
```

API này hủy **pending task request** có identifier tương ứng, không thay thế việc quản lý task đã được hệ thống giao và đang thực thi. Trong thiết kế đa tài khoản, nếu BGTask identifier là **chung cho toàn app** (do yêu cầu cấu hình Info.plist/capability), không thể tùy tiện dùng một identifier riêng chưa đăng ký cho từng account. Khi đó **giữ một BGTask handler chung**, nhưng đọc queue đã scope và từ chối lease A bị vô hiệu hóa; không hủy request chung nếu B còn cần nó.

Không gọi `cancelAllTaskRequests()` khi chỉ logout A nếu các nhiệm vụ app-wide/B vẫn cần cơ hội thực thi.

### 13.3. Background URLSession: hủy task đúng account

Một background session có thể có identifier ổn định để iOS quản lý transfer và khôi phục callback. Nếu app dùng session riêng cho mỗi scope, identifier phải đáp ứng điều kiện nền tảng và được tái dựng khi cần; nếu dùng session chung, phải có **mapping persisted giữa task identifier, operation ID và lease**.

Ví dụ hủy **những task được trả về cho một session đã biết thuộc A**:

```swift
import Foundation

func cancelTransfersInOwnedSession(
    _ session: URLSession
) async {
    await withCheckedContinuation { continuation in
        session.getAllTasks { tasks in
            tasks.forEach { $0.cancel() }
            continuation.resume()
        }
    }
}
```

**Chỉ dùng hàm này nếu session thực sự chỉ chứa transfer thuộc A.** Nếu session chung cho A/B, phải lọc task qua mapping riêng và **chỉ hủy các task A**, không cancel cả session. Không dựa vào `taskDescription` hoặc URL để xác minh bảo mật nếu dữ liệu gốc không được quản lý đúng; dùng mapping/metadata bền vững.

Khi iOS gọi lại delegate sau cancel hoặc re-launch, mã xử lý phải:

1. Tra `operationId → lease` từ local store **còn có quyền truy cập**.
2. Kiểm tra `lease` ACTIVE hay đã SIGNING_OUT/CLEARED.
3. Nếu stale, không ghi vào local data B, không phục hồi token A, không điều hướng tới UI A.
4. Không ghi **upload thành công** chỉ vì `resume()` hoặc delegate đã gọi; phải theo API/ACK thật.
5. Cleanup file nguồn/temporary files theo namespace và policy, không xóa nhầm nguồn của transfer B.

**Giới hạn OS:** user force-quit khác với system termination; không hứa transfer sẽ tiếp tục mọi tình huống. Đồng thời, cancel upload không bảo đảm request chưa từng đến server; phần đã được backend chấp nhận phải được xử lý ở server.

### 13.4. Keychain và background session có vòng đời khác nhau

Một transfer đã tạo khi token A còn hợp lệ có thể được hệ thống thực hiện mà app không kịp thay request header sau logout. Vì thế chỉ dựa vào việc xóa Keychain local **không đủ** để bảo đảm server không nhận một request đã có Authorization header từ trước. Cần:

- Rút ngắn hiệu lực hoặc thu hồi server session/token theo threat model và khả năng auth provider.
- Kiểm tra quyền server ở từng thao tác, không nhận diện người dùng bằng URL/filename.
- Hủy đúng transfer và có chiến lược server-side cleanup/reconcile với partial upload.
- Dùng operation ID/idempotency để xử lý response mất ACK.
- Hạn chế token/presigned URL dài hạn trong request nền; nếu tính năng cần transfer lâu, thiết kế credential/expiry/renewal riêng có kiểm soát.

## 14. Cleanup sau crash và “xóa an toàn” phải được hiểu đúng

### 14.1. Chốt thời điểm logout

Một ứng dụng có thể chọn xem logout **có hiệu lực đối với UI và request mới** ngay khi durable fence ghi thành công, còn quá trình xóa vật lý file có thể tiếp tục. Khi đó cần phân biệt các trạng thái:

| Trạng thái | Tính an toàn đã đạt | Việc còn lại |
|---|---|---|
| `ACTIVE` | Phiên đang hoạt động | Không cleanup |
| `SIGNING_OUT` | Chặn request mới của A, khóa UI A | Cancel và xóa các tài nguyên |
| `CLEANUP_PENDING` | Không cho đọc dữ liệu A bằng app UI | Tiếp tục file/cache/credential cleanup |
| `CLEARED` | Đã xác minh policy xóa local của A | Quay về trạng thái khách và xử lý telemetry an toàn |
| `REMOTE_REVOKE_UNCONFIRMED` (thuộc tính riêng) | Local session đã khóa/xóa | Server revocation chưa ACK; không quảng cáo sign-out toàn thiết bị |

Một flag `loggedOut=true` **không thể biểu diễn** sự khác biệt giữa đã chặn session và đã dọn xong hết. Trạng thái “remote revoke chưa xác nhận” **không nên ngăn người dùng rời app offline**, nhưng phải được diễn đạt đúng nếu UI từng hứa “đăng xuất khỏi mọi thiết bị”.

### 14.2. Khôi phục sau process death

```mermaid
flowchart TD
    BOOT["App mở lại sau process death"] --> JOURNAL{"Có cleanup tombstone?"}
    JOURNAL -->|Không| GATE["Đánh giá session/route hiện hành"]
    JOURNAL -->|Có| HIDE["Không hiển thị dữ liệu scope bị khóa"]
    HIDE --> LOAD["Đọc lease + bước cleanup còn thiếu"]
    LOAD --> CANCEL["Hủy tác vụ stale phù hợp"]
    CANCEL --> DELETE["Xóa phần còn lại theo scope/generation"]
    DELETE --> VERIFY{"Đã đạt policy cleanup?"}
    VERIFY -->|Chưa| ERROR["Giữ tombstone, retry khi được phép"]
    ERROR --> LOAD
    VERIFY -->|Có| CLEAR["Đánh dấu CLEARED"]
    CLEAR --> GATE
```

Đừng đặt **chỉ** trong `onDestroy()`/`applicationWillTerminate` để chốt logout: hệ điều hành không bảo đảm những callback cuối chạy khi process bị thu hồi. Journal phải được persist **trước** cleanup, và cleanup phải **idempotent**; nếu file đã xóa thì bước xóa lần hai không được tự tạo file khác hoặc crash vĩnh viễn.

### 14.3. “Xóa row/file” không có nghĩa đã xóa vật lý mọi dấu vết

- **SQLite/Room/Core Data/SwiftData:** record có thể còn trong journal/WAL, page chưa ghi đè, snapshot, filesystem hoặc backup tùy engine và chính sách.
- **Flash storage:** cơ chế wear leveling/copy-on-write khiến ghi đè byte cũ không thể được cam kết chỉ bằng API xóa thông thường.
- **Android Auto Backup / iOS backup/iCloud:** có thể tồn tại bản sao trước logout; cần exclusions, retention và policy restore phù hợp ngay từ thiết kế.
- **Keychain:** một số item có khả năng còn sau uninstall/reinstall hoặc iCloud sync tùy thuộc cách ghi; xóa tệp app không thay cho dọn Keychain.
- **Logs/analytics/crash:** nội dung đã gửi tới hệ thống khác có vòng đời lưu trữ riêng; không thể dọn chỉ bằng xóa local DB.

Nếu cần **thu hồi quyền đọc mạnh** với dữ liệu nhạy cảm, cân nhắc mã hóa theo key riêng cho từng scope và tiêu hủy key trong cơ chế bảo vệ được phê duyệt, song chỉ có thể nói “crypto-erasure” trong **threat model cụ thể** khi không còn các bản sao key/plaintext khác. Không quảng cáo “xóa vĩnh viễn mọi dữ liệu” khi chưa kiểm chứng cả backup và bản sao ngoài phạm vi.

### 14.4. Backup và restore phải theo policy

| Trường hợp | Kiểm tra |
|---|---|
| Backup trước khi A logout, restore sau logout | Dữ liệu A có thể tái xuất hiện không? Cần account fence/session revalidation và backup policy |
| Database được restore nhưng key mã hóa không | App có xử lý an toàn dữ liệu không đọc được thay vì crash/leak không? |
| B còn cache khi xóa A | Backup/restore có giữ phân vùng B mà không phục hồi A không? |
| App reinstall với Keychain item cũ | Có kiểm tra fresh-install state và xóa credential app-specific theo policy không? |
| OS lưu snapshot/widget/notification | Có lộ tiêu đề A trên UI hệ thống sau sign-out không? |

Không sửa backup policy bằng cách **tắt toàn bộ backup một cách máy móc** nếu sản phẩm cần khả năng khôi phục hợp lệ của người dùng. Chọn theo dữ liệu, encryption/key lifecycle, nghĩa vụ sản phẩm và quy trình kiểm thử.

## 15. Trải nghiệm đăng xuất khi còn thay đổi chưa đồng bộ

### 15.1. Hỏi đúng lúc và mô tả đúng hậu quả

Theo chính sách bài học, khi A có CV-A101/CV-A102 chưa gửi, hiển thị **một dialog xác nhận có dữ kiện**, không âm thầm xóa:

> **Có 2 mục chưa đồng bộ.** Dữ liệu đã lưu trên thiết bị nhưng chưa được máy chủ xác nhận. Nếu tiếp tục đăng xuất và xóa dữ liệu của A trên thiết bị này, bản sửa và ảnh chưa gửi có thể không còn để khôi phục trên máy. Bạn có thể quay lại đồng bộ khi có mạng hoặc tiếp tục xóa dữ liệu cục bộ.
>
> **Quay lại** / **Đăng xuất và xóa dữ liệu trên thiết bị**

Đoạn này là **mẫu giao diện**, phải tùy chỉnh nếu sản phẩm có chính sách giữ bản nháp có mã hóa khác. Không dùng copy mập mờ như “Đã lưu, an toàn tuyệt đối” khi trạng thái thực là pending local. Nếu user cần xuất bản nháp, chỉ cung cấp đường xuất **được phép, bảo vệ dữ liệu** và thông báo rằng bản xuất nằm ngoài phạm vi dọn của app.

**Không ép người dùng bật mạng và đồng bộ trước khi được đăng xuất.** Khi thiết bị chia sẻ hoặc có nguy cơ bị người khác truy cập, họ phải có đường chấm dứt phiên trên máy ngay; phần mất dữ liệu phải được cảnh báo theo đúng policy.

### 15.2. Khi user chọn Quay lại hoặc Cancel

- Không ghi fence `SIGNING_OUT` và không xóa token/queue.
- Giữ bản nháp và thao tác hiện có; nếu đang offline, trạng thái `pending` không tự chuyển thành `synced`.
- Đóng dialog đưa focus về nút đã mở dialog hoặc ngữ cảnh hợp lý, hỗ trợ TalkBack/VoiceOver và keyboard.
- Nếu người dùng đã nhấn nút Logout hai lần, chỉ có **một flow xác nhận** và không chạy hai cleanup đồng thời.

### 15.3. Khi user xác nhận tiếp tục

- Ghi fence bền vững; UI phải không thể mở lại màn hình A bằng Back hoặc deep link đã restore.
- Có trạng thái “Đang dọn dữ liệu của tài khoản này...” nếu cleanup chưa xong. Nếu app được phép đưa về login ngay, giữ việc dọn nội bộ có kiểm soát và chặn dữ liệu A trong khi chờ.
- Nếu cleanup thất bại, không báo “Đã xóa toàn bộ” một cách sai; hiển thị thông điệp hỗ trợ và tiếp tục xử lý theo runbook.
- Không hiển thị credential/token trong snackbar, error message hoặc crash report.
- Nếu mạng không có, có thể nói “Đã đăng xuất trên thiết bị”; **không nói “Đã đăng xuất khỏi tất cả thiết bị”** nếu server chưa xác nhận.

### 15.4. Notification, push, widget và thông tin ngoài màn hình

Logout không kết thúc ở NavController/NavigationStack:

| Vùng | Cần xử lý |
|---|---|
| Local notification đã đặt lịch | Xác định ID thuộc A; hủy các notification A chưa tới và gỡ nội dung A đã hiển thị khi API cho phép |
| Push token/đăng ký trên server | Gỡ liên kết **account A ↔ device token** theo server API; không vô hiệu hóa token toàn app nếu B cần push |
| Push đến muộn sau logout | Filter theo account/session policy; không hiển thị payload A trên lock screen của B |
| Widget/shortcut/recent items | Bỏ dữ liệu A; tránh hiển thị cached preview cũ |
| Ảnh đã đưa cho OS picker/share sheet | Không bảo đảm có quyền thu hồi bản sao trong app khác; hạn chế chia sẻ không cần thiết |
| App switcher snapshot | Cân nhắc che nội dung nhạy cảm theo UX/OS; kiểm tra thiết bị thật |

Khi backend offline, thao tác gỡ account-device subscription trên server có thể chưa được xác nhận. **Client vẫn phải lọc và chặn hiển thị dữ liệu A**, nhưng cũng phải thiết kế vòng đời push registration phía server để không tiếp tục gửi dữ liệu không cần thiết.

## 16. Thu hồi phiên ở server và giới hạn bảo đảm

**Tách hai hợp đồng:**

1. **Local sign-out completed:** app đã vô hiệu hóa quyền dùng phiên A trên thiết bị, dọn dữ liệu theo policy và xác minh những bước bắt buộc.
2. **Remote session revoked:** auth server đã xác nhận vô hiệu hóa token/session thuộc A theo giao thức thực tế.

Hai hợp đồng có thể đạt ở thời điểm khác nhau. Nếu offline, local logout phải **thực hiện được**, còn remote revocation có thể chưa được xác nhận. Không nên giữ refresh token của A trong queue chạy nền không hạn định chỉ để “sẽ revoke sau” mà không có chính sách bảo mật chuyên biệt.

### 16.1. Lưu ý token còn hiệu lực

- Một **access token** tự chứa có thể vẫn được backend chấp nhận tới khi hết hạn nếu hệ thống không tra cứu revocation mỗi lần hoặc không có cơ chế thu hồi tức thời. Xóa token trên thiết bị **không làm các bản sao token đã lọt ra ngoài tự hết hiệu lực**.
- **Refresh token** thường là nguồn cấp phiên mới, nên cần gọi cơ chế revoke/rotation đúng provider nếu có. Nhưng không được phát hành một refresh token mới cho session đã logout vì callback đến muộn.
- Nếu sản phẩm yêu cầu “đăng xuất mọi thiết bị”, phải có thiết kế ở backend (ví dụ session version/revocation list hoặc khóa phiên) và trạng thái ACK; mobile không thể tuyên bố hoàn tất chỉ qua một lệnh local.
- Nếu người dùng đổi mật khẩu hoặc admin thu hồi quyền, client vẫn phải phản ứng với kết quả 401/403, nhưng **không tự dùng credential của user B để “chữa” lỗi của operation A**.
- Mỗi request nghiệp vụ phải được backend xác thực và phân quyền; TLS an toàn chưa có nghĩa token hoặc quyền truy cập hợp lệ.

### 16.2. Vấn đề request đã được server nhận

Tình huống:

```text
1. A gửi operation op-A101-r3 bằng token hợp lệ.
2. Server bắt đầu/đã hoàn tất transaction.
3. A logout và app cancel request.
4. App xóa outbox A theo chính sách đã xác nhận.
5. Server gửi ACK nhưng app không còn nhận/không được phép ghi.
```

Không thể kết luận transaction đã bị đảo ngược. Với upload ảnh, server có thể có file tạm/partial upload. Cần thiết kế **server-side orphan cleanup, expiry, idempotency và reconciliation**. Nếu A đăng nhập lại và được phép kiểm tra dữ liệu server, app có thể lấy trạng thái mới từ backend; không tự tin rằng bản nháp đã xóa local còn tồn tại để gửi lại.

### 16.3. Logout không phải xóa tài khoản

Một thao tác “Xóa tài khoản” có thể cần chính sách thời gian lưu trữ, yêu cầu pháp lý, xác minh chủ tài khoản và xử lý dữ liệu trên server; đó là **workflow khác**. Không ghép nó vào Logout chỉ vì cả hai đều làm người dùng rời màn hình có dữ liệu.

## 17. Kiểm thử theo tầng: chứng minh logic, không chỉ nhìn màn hình login

### 17.1. Unit test không phụ thuộc OS scheduler

Những luật nên test độc lập:

- Fence từ `ACTIVE` → `SIGNING_OUT` làm lease cũ bị từ chối, kể cả callback tới muộn.
- Token refresh response gen7 không ghi đè credential gen8.
- Cleanup A chỉ xóa row/file A; B còn nguyên.
- Callback ACK op-A101-r3 không thể mark synced của task/revision B.
- Delete hai lần là idempotent.
- Khi có nháp A chưa sync và user bấm Quay lại, **không** ghi fence hoặc xóa dữ liệu.
- Remote revocation fail/offline không làm app tuyên bố “tất cả thiết bị đã đăng xuất”.
- Cleanup generation cũ không xóa dữ liệu generation mới cùng account.

### 17.2. Mã mẫu JUnit cho nhận diện lease cũ

Test đơn vị minh họa một **state machine thuần logic**, không chứng minh persistence thật:

```kotlin
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

private class FakeLeaseGate(
    private var current: SessionLease?
) {
    fun isActive(lease: SessionLease): Boolean = current == lease

    fun signOut(lease: SessionLease) {
        if (current == lease) current = null
    }
}

class SessionLeaseGateTest {
    @Test
    fun callbackFromOldGenerationIsRejected() {
        val oldLease = SessionLease("opaque-A", 7L)
        val newLease = SessionLease("opaque-A", 8L)
        val gate = FakeLeaseGate(oldLease)

        assertTrue(gate.isActive(oldLease))
        gate.signOut(oldLease)
        assertFalse(gate.isActive(oldLease))
        assertFalse(gate.isActive(newLease))
    }

    @Test
    fun signOutOfAIsNotSignOutOfB() {
        val accountB = SessionLease("opaque-B", 2L)
        val gate = FakeLeaseGate(accountB)

        gate.signOut(SessionLease("opaque-A", 7L))
        assertTrue(gate.isActive(accountB))
    }
}
```

**Giới hạn:** fake chỉ giữ một lease trong RAM. Nó không kiểm chứng Room transaction, process death, Keychain, networking hay WorkManager. Bài thực tế cần integration test với **fence được persist** và nhiều operation đồng thời; đặc biệt `signOutOfAIsNotSignOutOfB` chỉ kiểm tra logic chọn lease, **không** chứng minh file/row B đã được giữ.

### 17.3. Mã mẫu XCTest cho callback stale

```swift
import XCTest

actor FakeSessionGate {
    private var active: SessionLease?

    init(active: SessionLease?) {
        self.active = active
    }

    func canApplyResult(for lease: SessionLease) -> Bool {
        active == lease
    }

    func signOut(_ lease: SessionLease) {
        if active == lease {
            active = nil
        }
    }
}

final class SessionGateTests: XCTestCase {
    func testOldSessionCannotApplyCallbackAfterLogout() async {
        let a = SessionLease(scopeKey: "opaque-A", generation: 7)
        let gate = FakeSessionGate(active: a)

        let before = await gate.canApplyResult(for: a)
        XCTAssertTrue(before)

        await gate.signOut(a)
        let after = await gate.canApplyResult(for: a)
        XCTAssertFalse(after)
    }
}
```

Test dùng actor giả, nên mới chứng minh **quy tắc callback trong một process**. Muốn test iOS background transfer đến sau relaunch cần test trên môi trường có background session thật, persisted mapping và Keychain/storage thực, rồi ghi rõ API/OS/version. Không đánh dấu PASS cho `BGTaskScheduler` chỉ vì một unit test trả true.

### 17.4. Integration với database, credential và scheduler

Trên Android:

1. Seed A/gen7, B/gen2, hai file A và một file B; xác nhận SQL owner keys.
2. Enqueue WorkManager A, mô phỏng scheduler giữ work A đang chờ và worker có network request đến muộn.
3. Logout A sau xác nhận; kiểm tra fence persisted, WorkManager cancellation được yêu cầu, token/row/file A theo policy.
4. Tạo request B và kiểm tra token B chỉ dùng cho B.
5. Kiểm tra callback cũ A không ghi lại DB A/B hoặc UI hiện hành.

Trên iOS:

1. Seed Keychain service/items cho A và B với test account IDs; không dùng token thật.
2. Dùng store Core Data/SQLite cùng file manifest của A/B.
3. Khởi tạo background URLSession **với dữ liệu kiểm thử** và ánh xạ task–lease.
4. Hủy A trong khi transfer/callback đang chờ; đảm bảo B không bị hủy do dùng chung session nhầm.
5. Mô phỏng hoặc thực thi relaunch, kiểm tra cleanup journal và callback stale.

Unit/integration tests dùng fake scheduler chỉ chứng minh **lệnh cancel/schedule được gọi**, không chứng minh OS đã ngừng chạy một transfer thật. Cần device testing ở mức phù hợp.

### 17.5. Device test và giới hạn mô phỏng

- **Android:** test rotation, background, system process death, force-stop, WorkManager constraints và bản release (không chỉ emulator debug).
- **iOS:** test iPhone/iPad thực với Keychain, background URLSession, system termination vs user force-quit, lock/unlock và restore nếu có môi trường.
- **Cả hai:** thử app đang offline, server nhận request nhưng client mất ACK, user đổi tài khoản nhanh, tài khoản B có sẵn cached content, backup/reinstall theo policy.
- **Không tự kỳ vọng** background worker có SLA hoặc force-stop/force-quit cho phép tự hoạt động lại như khi system kill.
- Ghi PASS chỉ khi có evidence. Không tuyên bố “đã xóa sạch mọi byte” chỉ từ việc một file không còn xuất hiện trong file listing; mô tả rõ phạm vi xóa và threat model.

## 18. Ma trận kiểm thử logout, dữ liệu cục bộ và pending work

Quy ước `PASS` khi **đã chạy và có bằng chứng**, `FAIL` khi kết quả sai, `BLOCKED` khi không có điều kiện/thiết bị, `N/A` khi không áp dụng và có lý do. Các ca sau **chưa được thực thi**; đây là kịch bản cho người học.

| Mã | Điều kiện / thao tác | Kết quả mong đợi | Lớp kiểm thử |
|---|---|---|---|
| **SES-01** | A đang ACTIVE, không có pending, nhấn Logout | Ghi fence, dọn A, chuyển guest/login | UI + repository |
| **SES-02** | A có CV-A101 chưa sync, nhấn Logout | Hiện cảnh báo và hai lựa chọn rõ | UX/UI |
| **SES-03** | Ở cảnh báo, A chọn Quay lại | Không ghi fence, không xóa nháp/queue | UI/unit |
| **SES-04** | A xác nhận xóa CV-A101 chưa sync | Dọn local A theo policy; không nói đã sync | Repository |
| **SES-05** | A có ảnh CV-A102 đang pending | File A được quản lý và dọn đúng sau xác nhận | File/integration |
| **SES-06** | Thiết bị có cache CV-B201 | Logout A không xóa dữ liệu B | Multi-account DB |
| **SES-07** | Image loader lưu thumbnail A và B | Cache A bị evict, B không hiển thị thumbnail A | UI/cache |
| **SES-08** | Search history/recent items A | Không xuất hiện ở giao diện B/guest | UI/privacy |
| **SES-09** | Token A và B nằm trong credential storage riêng | Xóa credential A, credential B giữ đúng | Keystore/Keychain |
| **SES-10** | Refresh token A trả về sau durable fence | Không ghi token mới, không tự login A lại | Auth concurrency |
| **SES-11** | Callback load profile A đến sau login B | Không update tên/ảnh trong UI B | UI concurrency |
| **SES-12** | Worker A đang ENQUEUED, mạng offline | Logout yêu cầu cancel work A; journal đúng | WorkManager |
| **SES-13** | Worker A RUNNING khi A logout | Worker kiểm tra fence và không khởi tạo request mới của A | WorkManager/device |
| **SES-14** | Work A bị CANCELLED, work B/app-wide vẫn tồn tại | Không hủy nhầm B hoặc work chung | Scheduler scope |
| **SES-15** | Backend đã commit A trước cancel, ACK đến sau | Không ghi ACK vào B; xử lý server effect riêng | Backend/race |
| **SES-16** | A logout rồi A login gen mới ngay | Cleanup gen cũ không xóa dữ liệu gen mới | Generation race |
| **SES-17** | Xóa DB A fail giữa transaction | Có rollback/trạng thái lỗi phù hợp; không báo xóa hoàn tất | Repository |
| **SES-18** | App crash sau fence, trước xóa token | Khởi động lại vẫn khóa A và tiếp tục cleanup | Process death |
| **SES-19** | App crash sau xóa DB, trước xóa file | Journal tìm được file còn lại và xóa đúng | Recovery/file |
| **SES-20** | Cleanup được gọi hai lần cho cùng lease | Idempotent, không phá dữ liệu B | Unit/integration |
| **SES-21** | App logout offline, revoke server không thực hiện được | Local logout đúng; không tuyên bố remote revoked | Auth/network |
| **SES-22** | Remote revocation ACK trước cleanup | Token local A vẫn được xóa; dữ liệu A dọn đúng | Auth integration |
| **SES-23** | Remote revoke fail, app có mạng chập chờn | Không giữ UI A sống vô hạn; báo remote status đúng | Offline UX |
| **SES-24** | User logout khi có notification nhạy cảm A | Notification/widget preview A không còn theo policy | Android/iOS device |
| **SES-25** | Push A đến sau login B | Không hiển thị payload A cho B | Push integration |
| **SES-26** | iOS background URLSession upload A đang chạy | Chỉ cancel transfer A, B không bị hủy | iPhone/background |
| **SES-27** | iOS delegate callback A đến sau relaunch | Kiểm tra lease, không hồi sinh credential A/ghi B | Background integration |
| **SES-28** | iOS BGTaskRequest dùng identifier chung toàn app | Không cancel nhầm BG work hợp lệ B; handler lọc account | BGTaskScheduler |
| **SES-29** | iOS Keychain có items A, B và app-wide | Chỉ xóa đúng service/account A, không xóa nhầm B | Device Keychain |
| **SES-30** | Android force-stop khi cleanup chưa xong | Không giả định cleanup tự chạy ngay; khi mở lại journal tiếp tục | Android device |
| **SES-31** | iOS user force-quit giữa transfer | Không hứa transfer như system termination; local state an toàn | iPhone device |
| **SES-32** | Backup cũ restore sau logout | Không cho session cũ tự hoạt động; áp dụng backup policy | Restore/security |
| **SES-33** | Reinstall iOS với Keychain item cũ nếu OS giữ | App xử lý fresh-install credential theo policy, không auto-login lạ | iPhone/reinstall |
| **SES-34** | Xóa row A nhưng còn file temp/thumbnail | Phát hiện cleanup chưa đủ; không đánh dấu CLEARED | Storage audit |
| **SES-35** | Mở Back/deep link tới màn hình A sau logout | Chỉ đến login/safe route; không render dữ liệu A | Navigation/security |
| **SES-36** | Shared-device A → B liên tục rồi logout B | Mỗi account cô lập; không có data/work cross-contamination | E2E Android/iOS |
| **SES-37** | Account B có credential hợp lệ, worker A stale | Worker A không được dùng token B để gửi request | Critical security |
| **SES-38** | App log logout và lỗi cleanup | Không có token, ảnh, đường dẫn nhạy cảm, PII | Log review |
| **SES-39** | User nhấn Logout hai lần/callback đôi | Một state transition, không tạo hai cleanup xung đột | Concurrency |
| **SES-40** | Local logout hoàn tất, server vẫn giữ dữ liệu đã sync A | Không hiểu nhầm logout là xóa tài khoản/server data | Contract/API |

### 18.1. Chọn ca ưu tiên theo rủi ro

Nếu chỉ có thời gian cho một vòng đầu, nên thử **SES-02/03/04, SES-06, SES-09/10, SES-12/13, SES-15/16, SES-18/19, SES-21, SES-26/27, SES-29, SES-35/37** theo nền tảng được triển khai. Đây là những ranh giới có nguy cơ mất nháp, lộ dữ liệu giữa tài khoản hoặc làm sống lại session cũ.

Với `SES-30/31/32/33`, cần thiết bị/thí nghiệm thật và quyền thao tác OS phù hợp. Nếu không có môi trường, ghi `BLOCKED`, không tự đánh dấu PASS chỉ vì giả lập cho kết quả mong muốn.

### 18.2. Mẫu biên bản kiểm thử multi-account

```text
Case: SES-37
App/version/build: [giá trị thật; Debug hoặc Release]
Nền tảng: Android / iOS, OS version, model
Mạng: Offline lúc enqueue -> Online sau B login
Account test: A và B (mã giả, không ghi email/secret)
Lease A: opaque-A, generation 7
Lease B: opaque-B, generation 2
Pending: op-A101-r3, scope A
Steps:
  1. A tạo CV-A101 local và enqueue pending operation.
  2. A xác nhận Logout và kiểm tra durable fence.
  3. B đăng nhập; mở ứng dụng trong điều kiện có mạng.
  4. Quan sát worker cũ A khi hệ thống xử lý queue/callback.
  5. Đối chiếu DB, work state và log server test.
Expected: không gửi op A bằng credential B; không hiển thị A ở B;
          dữ liệu B nguyên vẹn; cleanup A đúng policy.
Actual: [điền kết quả quan sát]
Result: PASS / FAIL / BLOCKED / N/A
Evidence: [test backend request IDs, state DB đã làm sạch,
           WorkInfo/BG task mappings, ảnh UI không chứa PII]
```

Không ghi token, cookie, private key, nội dung ảnh thật hoặc báo cáo công việc nhạy cảm vào bằng chứng. Nếu cần quan sát request server, log **account test ID + operation ID đã giảm nhạy cảm**, không log Authorization header.

## 19. Những lỗi thường gặp và cách truy nguyên

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| Logout xong vẫn Back về chi tiết A | Chỉ đổi màn hình login, back stack/state A còn | Reset navigation root và state theo lease |
| A logout nhưng vẫn thấy ảnh A dưới user B | Image cache key thiếu account, loader request đến muộn | Namespace cache, hủy loader, kiểm tra fence trước render |
| WorkManager tiếp tục gửi sau logout | Chỉ hủy coroutine UI, WorkRequest vẫn còn | Cancel đúng tag + fence trong worker |
| Hủy work rồi server vẫn có bản ghi A | Request đã tới server trước cancel | Server idempotency/revocation/reconciliation, không giả định rollback |
| A logout, B login, request cũ lấy token B | HTTP interceptor lấy “current token” mà không kiểm tra operation owner | Credential lookup theo lease, không gửi nếu mismatch |
| Access token A xuất hiện lại | Refresh callback đến muộn và ghi store | Generation check và serial hóa mutation credential |
| Logout A xóa cả dữ liệu B | Xóa DB/Preferences/file root chung hoặc cancelAllWork | Phân vùng scope và delete đúng lease |
| A login lại nhanh rồi mất dữ liệu mới | Cleanup gen cũ xóa theo account ID không xét generation | Namespace mới hoặc chặn re-login đến khi cleanup cũ xong |
| App crash khi xóa ảnh rồi “đã hoàn tất” | Không có journal/manifest, đánh dấu CLEARED sớm | Durable cleanup steps, resume idempotent |
| Còn ảnh dù task row đã bị xóa | Xóa metadata trước, mất file reference | File manifest/namespace độc lập |
| Không đăng xuất được khi offline | Gắn local logout vào remote revoke như điều kiện bắt buộc | Fence và dọn local trước; remote status riêng |
| Báo “Đã đăng xuất mọi thiết bị” nhưng server chưa ACK | Nhầm local sign-out với global revocation | Hiển thị đúng phạm vi, chờ server xác nhận nếu có |
| Xóa Keychain A nhưng B không login được | Query quá rộng hoặc xóa key chung | Query theo service/account, kiểm tra owner/key |
| iOS BGTask vẫn callback A | Hủy chỉ pending request, running/background transfer khác lifecycle | Handler kiểm tra durable fence và transfer mapping |
| Logout chỉ xóa access token, vẫn refresh được | Refresh token/cookie/SDK SSO còn | Inventory credential/cookie đúng provider |
| Restore backup làm dữ liệu cũ xuất hiện | Backup cũ chứa cache hoặc session state | Thiết kế backup policy và session revalidation |
| Không còn row nhưng dữ liệu vẫn trong log | Log payload/PII đã tạo trước logout | Hạn chế log từ đầu và retention policy riêng |
| Dọn hoàn tất nhưng UI đứng mãi ở spinner | Cleanup error không có state/recovery | Journal + trạng thái lỗi + đường tiếp tục an toàn |
| Một request logout chạy hai lần | Hai click/callback khác owner cùng dọn | Single-flight coordinator, transition idempotent |
| Worker RUNNING bị hủy nhưng vẫn retry lỗi 401 | Catch cancellation sai hoặc phân loại lỗi sai | Không nuốt CancellationException, 401/403 xử lý theo auth |

### 19.1. Quy trình debug một lỗi logout thật

1. **Chốt kịch bản:** A/B, generation, thao tác logout, mạng, thiết bị, build, account cache, số pending.
2. **Đọc session journal đã làm sạch:** có chuyển ACTIVE → SIGNING_OUT trước khi bắt đầu xóa không?
3. **Kiểm tra scope filter:** row, file và WorkRequest/tag có đúng A/gen đã xác nhận?
4. **Kiểm tra producer cũ:** auth refresh, HTTP interceptor, worker, delegate hoặc UI collector nào có thể ghi lại dữ liệu sau khi xóa?
5. **Đối chiếu server:** operationId và thời điểm backend ACK, token/session bị revoke khi nào; không lấy callback cancel làm bằng chứng rollback.
6. **Xác minh B:** dữ liệu B vẫn nguyên, không nhận kết quả A và không mất credential.
7. **Thử gián đoạn:** kill process ở các checkpoint, mở lại và xác minh journal cleanup tiếp tục.
8. **Lập regression test:** biến bug thành ca test lặp được với fake clock, scheduler và backend fixture.

Không cần dump database production hoặc log nguyên Authorization header để tìm một race. Ưu tiên account scope opaque, operation ID, trạng thái và revision từ môi trường test.

## 20. Quy trình triển khai trong dự án Android/iOS thật

**Bước 1 — Chốt ngữ nghĩa Logout:** định nghĩa rõ những gì xóa trên thiết bị, những gì chỉ ẩn/khóa, xử lý nháp chưa đồng bộ và việc remote revoke có/không được bảo đảm khi offline.

**Bước 2 — Lập asset inventory:** database, DataStore/UserDefaults, Keychain/Keystore, files, image/http caches, auth SDK/cookie, notification/widget, outbox, WorkManager, BGTaskScheduler, URLSession, logs và backups.

**Bước 3 — Thiết kế namespace:** mọi bản ghi, ảnh, operation và transfer có owner `accountScope` và generation; session ID opaque thay email/phone. Định nghĩa cách dùng lại namespace khi cùng account login lại.

**Bước 4 — Xây durable fence:** session store dùng transaction/serialization để chặn callback/token refresh/request mới và lưu cleanup journal trước mọi thao tác destructive.

**Bước 5 — Cảnh báo dữ liệu chưa sync:** trước khi fence, cho user chọn Quay lại hoặc xác nhận xóa local; UI có nhãn và điều hướng accessibility/keyboard rõ.

**Bước 6 — Hủy tác vụ đúng scope:** Android cancel đúng WorkManager tag/owner coroutine/foreground service; iOS cancel đúng Task, BG request nếu thuộc scope và background URLSession transfer, nhưng **luôn cần handler kiểm tra fence**.

**Bước 7 — Dọn dữ liệu idempotent:** token, cookie app-owned, rows, drafts, files, thumbnail, cache, notification và state UI. Bảo vệ dữ liệu B, không tin path từ input.

**Bước 8 — Xử lý server:** revocation best-effort theo provider, phân biệt offline/ACK; nếu cần sign-out all devices, có workflow backend riêng.

**Bước 9 — Khôi phục sau crash:** khi app mở, đọc cleanup journal, khóa namespace bị logout và tiếp tục bước còn thiếu trước khi dùng lại.

**Bước 10 — Kiểm thử và phát hành:** unit/integration test cho race, instrumented test Room/WorkManager, iOS Keychain/background URLSession, thiết bị thật, backup/reinstall theo policy. Không tuyên bố “xóa hoàn toàn” vượt phạm vi bằng chứng.

### Bảng review trách nhiệm

| Thành phần | Owner | Điều kiện đạt |
|---|---|---|
| User consent với pending data | UI/use case | Hậu quả rõ, user có thể cancel |
| Session fence | Auth/session coordinator | Durable, atomic transition, generation |
| Credential | Secure credential repository | Xóa chính xác A; callback cũ không hồi sinh token |
| Local database | Repository/migration | Transaction và filter scope/generation |
| File/draft/cache | Account-owned cleaner | Có manifest, dọn idempotent, không ảnh hưởng B |
| Android worker | WorkManager + repository | Work tag scoped, kiểm tra fence trước/sau API |
| iOS background work | BG/transfer coordinator | Mapping task–lease, xử lý callback stale |
| Server | Auth + domain API | Authorization, revocation semantics, idempotency |
| UI navigation | NavController/NavigationStack owner | Không render A sau logout, không lộ B |
| Backup/telemetry | Security/ops policy | Không hứa xóa vượt phạm vi sở hữu |

## 21. Bài thực hành: A đăng xuất trong lúc B chuẩn bị dùng thiết bị

### Đề bài

Một ứng dụng Nhật ký công việc chạy Android và iOS có các dữ kiện **riêng cho bài này**:

- **A/gen7** có CV-A101 revision 3 đã commit local, pending `op-A101-r3`, và CV-A102 có ảnh dung lượng ví dụ **6 MiB** ở thư mục riêng của A, đang chờ upload.
- **B/gen2** có CV-B201 và một ảnh trong cache thuộc B, cần tiếp tục tồn tại sau khi A logout.
- Token A và B nằm trong credential store có định danh riêng; auth provider thử có endpoint revoke nhưng **không có mạng** khi A bắt đầu logout.
- WorkManager A đang ENQUEUED trên Android; iOS có một background URLSession upload từ file A đang chờ hệ thống.
- Sau khi A xác nhận logout, B đăng nhập trong lúc mạng trở lại. Một callback cũ của A có thể đến muộn.
- Quy tắc: khi A xác nhận, xóa local A sau cảnh báo; **không xóa B**, không gửi A bằng token B, không khẳng định server đã revoke/đã sync khi chưa có ACK.

Đây là **dữ liệu tổng hợp**, không dùng tài khoản, ảnh hoặc token production. Không có yêu cầu đồng bộ xong trong một khoảng thời gian cố định vì background scheduling chịu OS policy.

### Nhiệm vụ

1. Vẽ sơ đồ `ACTIVE → SIGNING_OUT → CLEANUP_PENDING → CLEARED`, thêm nhánh process death và remote revoke offline.
2. Lập asset inventory cho dữ liệu A, B, credential, DB, file ảnh, image cache, notification và pending work; ghi owner và cách xóa/không xóa.
3. Thiết kế dialog trước logout khi có hai mục chưa sync, gồm **Quay lại** và **Đăng xuất và xóa dữ liệu trên thiết bị**; mô tả nếu người dùng offline và nếu cần accessibility.
4. Tạo `SessionLease(scopeKey, generation)`, durable fence và cleanup journal; định nghĩa cách ngăn callback refresh token gen7 ghi vào phiên mới.
5. Xây DAO/repository chỉ xóa A/gen7, giữ nguyên CV-B201 và cache B; file ảnh A dọn bằng manifest được xác thực, không dùng raw path.
6. Trên Android, enqueue một WorkRequest có tag A/gen7, hủy đúng tag khi logout và để Worker **kiểm tra fence trước/sau mạng**.
7. Trên iOS, mô tả Keychain `SecItemDelete` theo service/account, cách hủy pending BGTask/URLSession task thuộc A và cách delegate xử lý callback sau relaunch.
8. Giả lập app crash **sau khi fence ghi thành công nhưng trước khi xóa ảnh**, mở lại và xác minh cleanup tiếp tục; B không bị ảnh hưởng.
9. Giả lập server đã commit op-A101-r3 trước logout rồi ACK đến muộn. Phân biệt server effect với local cleanup; không cập nhật dữ liệu B.
10. Tạo test cho tình huống B đăng nhập và HTTP interceptor cũ của A cố lấy credential mới; request phải bị từ chối nếu scope mismatch.
11. Thử dữ liệu backup/reinstall theo khả năng môi trường hoặc ghi `BLOCKED` có lý do; không giả định Keychain/backup bị xóa chắc chắn.
12. Thực hiện hoặc lập kế hoạch có trạng thái rõ ít nhất các ca `SES-02`, `SES-03`, `SES-06`, `SES-09`, `SES-10`, `SES-13`, `SES-15`, `SES-16`, `SES-18`, `SES-19`, `SES-21`, `SES-26`, `SES-27`, `SES-35` và `SES-37`.
13. Nộp báo cáo có build, OS, thiết bị, account scope và generation (dữ liệu giả), WorkInfo/transfer state, expected/actual, cleanup journal và server operation ID.

### Tự đối chiếu kết quả

| Tình huống | Kết quả phải đúng |
|---|---|
| A có pending, bấm Quay lại | Không fence, không xóa dữ liệu A |
| A xác nhận xóa khi offline | Local session bị khóa; không chờ network vô hạn |
| WorkManager A bị cancel | Chưa tự kết luận request đã rollback trên server |
| Callback A đến sau B login | Không sửa UI/credential/cache B |
| A/gen7 và A/gen8 cùng tồn tại tạm | Cleanup gen7 không xóa gen8 |
| B đã có CV-B201 | Dữ liệu B không mất vì lệnh dọn A |
| File ảnh A bị xóa sau row DB | Có manifest/journal đủ để tiếp tục hoặc chứng minh đã xóa |
| iOS BG task dùng identifier chung | Không hủy nhầm việc hợp lệ của B; handler lọc lease |
| Remote revoke fail vì offline | Không nói “đã thu hồi mọi phiên” khi chưa có ACK |
| Server commit trước cancel | Có thể đã có effect; xử lý theo backend policy |
| Cleanup dở dang rồi app crash | Lần mở sau phát hiện journal và dọn tiếp |
| App đã hoàn tất local cleanup | Không còn quyền đọc dữ liệu A qua app theo policy đã chọn |

### Checklist trước khi nộp

- [ ] Phân biệt logout local, remote revocation, account switching và delete account.
- [ ] Có cảnh báo cụ thể với nháp/ảnh chưa sync; Quay lại không tự xóa dữ liệu.
- [ ] Có durable fence và generation để chặn callback/token refresh cũ.
- [ ] Xóa đúng scope A/gen, giữ B và dữ liệu app-wide được phép giữ.
- [ ] WorkManager/Swift Task/BGTask/URLSession không được coi là một thứ có thể hủy bằng một lệnh chung.
- [ ] Mọi worker và callback kiểm tra lease trước/sau thao tác; backend có idempotency/authorization.
- [ ] Dữ liệu, file, Keychain/Keystore, cache, notification và trạng thái UI đều có owner.
- [ ] Cleanup journal idempotent và có đường khôi phục sau process death.
- [ ] Không báo remote revoked/synced khi chưa có server ACK.
- [ ] Test system termination khác force-stop/force-quit; không suy kết quả OS từ fake scheduler.
- [ ] Xem xét backup, reinstall, Keychain, WAL và giới hạn xóa vật lý.
- [ ] PASS/FAIL/BLOCKED/N/A có bằng chứng thật, không chứa token/ảnh/PII.

### Câu hỏi tự kiểm tra

1. Vì sao xóa `accessToken` rồi đưa UI về Login vẫn chưa đủ để logout an toàn?
2. Tại sao `cancelAllWorkByTag` không bảo đảm server chưa nhận một operation?
3. Nếu A và B dùng chung database, câu xóa nào giúp không phá dữ liệu B?
4. Vì sao session generation quan trọng khi A logout rồi A login lại ngay?
5. Tại sao một callback refresh token có thể “hồi sinh” phiên A sau logout nếu thiếu fence?
6. Android WorkManager InputData có nên chứa refresh token hoặc nội dung ảnh không?
7. Nếu iOS dùng một BGTask identifier chung toàn app, vì sao không cancel request đó khi chỉ logout A một cách mù quáng?
8. Nếu background URLSession upload của A đã gửi request trước logout, liệu xóa Keychain local có chắc chắn hủy hiệu ứng trên server không?
9. Khi offline, app có thể nói “Đã đăng xuất trên thiết bị” trong điều kiện nào, và vì sao không tự nói “Đã đăng xuất khỏi tất cả thiết bị”?
10. Vì sao phải kiểm kê cả cache ảnh, notification, widget và snapshot chứ không chỉ các bảng Room?
11. Vì sao xóa row/file không đủ để khẳng định mọi byte cũ đã bị xóa vật lý khỏi flash hoặc backup?
12. Khi app crash sau fence, trạng thái nào phải được lưu để lần mở sau biết còn phải dọn gì?
13. Nếu cleanup A làm mất CV-B201, đó là lỗi gì về phạm vi/ownership?
14. Nếu có 2 mục chưa sync, tại sao cần một quyết định UX rõ trước khi xóa local?
15. Tại sao “Xóa tài khoản trên backend” phải tách khỏi “Đăng xuất”?

**Kết luận:** đăng xuất đáng tin cậy trên Android/iOS là **đóng quyền sử dụng một phiên, dọn dữ liệu đúng owner và ngăn tác vụ cũ tác động tới phiên mới**. Hãy cảnh báo rõ bản nháp chưa đồng bộ, ghi durable session fence trước, hủy công việc theo account scope, kiểm tra lease trong mọi callback, xóa credential/DB/file/cache/notification có kiểm soát, và giữ cleanup journal để tiếp tục sau crash. Đồng thời phân biệt local logout với revocation từ xa và không hứa xóa vật lý mọi bản sao khi không có căn cứ. Mục tiêu không chỉ là quay về màn hình login, mà là **A không còn truy cập được dữ liệu A trên thiết bị theo chính sách, B không bị ảnh hưởng và không một work item cũ của A được phép dùng danh tính của B**.
