# Xóa dữ liệu tài khoản có kiểm tra cả tệp, cache và lệnh chờ

Một ứng dụng Android dùng **Kotlin và Jetpack Compose** có thể lưu ghi chú bằng **Room**, ghi những thay đổi chưa có mạng vào **outbox**, lưu ảnh đính kèm thành tệp, giữ cache ảnh hoặc HTTP response và dùng **WorkManager** gửi các lệnh chờ lên server. Khi người dùng chọn **“Xóa dữ liệu tài khoản A khỏi thiết bị”**, thao tác chỉ xóa bảng `notes` là chưa đủ: ảnh A có thể vẫn nằm trong thư mục cache, outbox A có thể còn được Worker gửi, và các tùy chọn riêng A vẫn tồn tại.

Nguy cơ còn lớn hơn nếu thiết bị chứa hai tài khoản. Một câu `DELETE FROM notes` không lọc account có thể xóa cả dữ liệu **B**. Một WorkRequest A đã được hủy cũng không bảo đảm request gửi trước đó **chưa được server xử lý**. Xóa một thư mục bằng đường dẫn ghép trực tiếp từ tên tài khoản chưa được kiểm tra có thể xóa nhầm dữ liệu bên ngoài phạm vi A.

Bài **“Xóa dữ liệu tài khoản có kiểm tra cả tệp, cache và lệnh chờ”** thuộc chương **Bảo vệ dữ liệu** của lộ trình **ANDROID_APPLICATION_DEVELOPMENT**. Chúng ta thiết kế một quy trình xóa dữ liệu **có chủ đích, giới hạn theo tài khoản, có thể tiếp tục khi app bị dừng và kiểm chứng kết quả**, trên nền **Room, WorkManager, Kotlin coroutines, ViewModel/StateFlow và Jetpack Compose**.

> **Ba ranh giới phải giữ:** (1) Xóa **tài khoản A** không xóa dữ liệu **B**. (2) Xóa **dữ liệu cục bộ** không đồng nghĩa xóa **dữ liệu trên server hoặc bản sao lưu**. (3) Hủy công việc nền không đồng nghĩa **hủy tác động đã xảy ra từ xa**. Với những lệnh chưa đồng bộ, phải xác định rõ người dùng đang yêu cầu **giữ để đồng bộ, xuất dữ liệu hay cố ý loại bỏ thay đổi local** trước khi xóa.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **chuyển tài khoản**, **đăng xuất**, **xóa dữ liệu cục bộ**, **gỡ tài khoản khỏi thiết bị**, **yêu cầu xóa dữ liệu trên máy chủ**.
2. Lập danh mục những nơi dữ liệu A có thể tồn tại: Room, outbox, DataStore/SharedPreferences, tệp nội bộ, tệp cache, image/HTTP cache, token/Keystore, WorkManager, bản sao lưu và tệp do người dùng xuất.
3. Xác định khóa và thư mục sở hữu dữ liệu của A mà không dựa vào tên hiển thị hoặc đường dẫn do người dùng cung cấp.
4. Ngăn lệnh ghi mới cho A khi A đang ở trạng thái **DELETING**, đồng thời hiểu giới hạn của việc dừng một HTTP request đã bắt đầu.
5. Đánh giá lệnh chờ **PENDING/IN_FLIGHT/UNCERTAIN** và giải thích tác động của lựa chọn hủy bỏ dữ liệu chưa đồng bộ.
6. Thiết kế **kế hoạch xóa bền vững** có trạng thái, có thể chạy lại an toàn sau process death.
7. Xóa dữ liệu Room đúng `accountId` trong transaction, bảo vệ B và các quan hệ foreign key.
8. Xóa tệp theo **một thư mục riêng cho account**, từ khóa thư mục nội bộ hợp lệ; không follow symlink hoặc xóa thư mục gốc.
9. Xóa cài đặt riêng account qua API DataStore và vô hiệu hóa credential/token tương ứng.
10. Xử lý cache dùng chung và xác định khi nào phải evict toàn bộ cache hoặc cần phân vùng lại trước khi có thể xóa A.
11. Đặt đúng thứ tự giữa **cổng chặn A → ngừng hoạt động mới → dọn file/cache/DB → xác minh → hoàn tất**.
12. Không đánh dấu xóa xong nếu một bước thất bại, không suy từ UI hoặc WorkInfo rằng mọi dữ liệu đã biến mất.
13. Viết test Room in-memory/file-backed, test file system boundary, test A/B isolation và tình huống Worker A đang chạy.
14. Phân biệt **đã xóa dữ liệu ứng dụng quản lý trên thiết bị** với yêu cầu xóa khỏi backup, thiết bị khác và server.

## 2. Tình huống xuyên suốt: thiết bị có A và B

Ứng dụng **Notes Offline** có hai tài khoản đã đăng nhập trên cùng thiết bị.

| Loại dữ liệu | Tài khoản A | Tài khoản B |
| --- | --- | --- |
| Room `local_notes` | `N01: “Kotlin”`, `N02: “Room”` | `N01: “Compose”` |
| Room `sync_outbox` | `a-m-101 UPDATE N01`; `a-m-102 DELETE N02` | `b-m-201 UPDATE N01` |
| Tệp đính kèm nội bộ | `a-photo-1.jpg`, `a-voice-2.m4a` | `b-photo-1.jpg` |
| Tùy chọn | `theme=A-dark`, `fontScale=A-large` | `theme=B-light` |
| Cache | Ảnh thumbnail của A và HTTP response của A | Thumbnail của B |
| Công việc nền | `notes-sync-A` có thể đang chạy | `notes-sync-B` có thể đang chạy |
| Credential | Token/quyền truy cập của A | Token/quyền truy cập của B |

Người dùng đang ở màn tài khoản B và chọn **“Gỡ dữ liệu tài khoản A khỏi thiết bị này”**. Theo giả định của bài tập chính:

- Đây là yêu cầu **xóa dữ liệu local A**, **không phải** xóa tài khoản A ở server.
- UI đã hiển thị lời cảnh báo về **hai mutation của A chưa ACK**, người dùng chọn **“Loại bỏ thay đổi chưa đồng bộ trên thiết bị”** và xác nhận rõ hậu quả.
- A không còn được phép bắt đầu sync mới sau thời điểm yêu cầu xóa được ghi nhận.
- B phải tiếp tục hoạt động bình thường, với note, cache, token và WorkManager của B còn nguyên.
- Có thể có một request A đã được gửi **trước** thời điểm bắt đầu xóa; hệ thống không giả định request đó đã bị rollback khi cancel work.

**Không tự suy ra sự đồng ý loại bỏ outbox từ một thao tác đăng xuất đơn thuần.** Chính sách và việc xác nhận là dữ kiện **riêng của tình huống này**, không phải hành vi mặc định cho mọi ứng dụng.

### 2.1. Trạng thái mong muốn cuối cùng

```text
Trước:
  Room A: 2 notes + 2 mutations
  Files A: 2 files
  Prefs A: 2 keys
  Cached media A: thumbnails
  Work A: có thể pending/running
  Room B, Files B, Prefs B, Work B: còn nguyên

Sau khi hoàn tất xóa local A:
  A được chặn khỏi nguồn dữ liệu local/UI
  Không còn row A trong các bảng thuộc phạm vi xóa
  Không còn file A trong private directory đã quản lý
  Account-scoped preferences/credential A đã được dọn
  Cache A có chính sách eviction rõ
  Không còn job A được phép bắt đầu upload mới
  Các bản ghi B không đổi

Ngoài phạm vi xác nhận:
  Dữ liệu A trên server (nếu có)
  Những request A đã tới server trước lệnh xóa
  Cloud backup/thiết bị khác/tệp người dùng xuất
```

### 2.2. Khi nào không được tiếp tục tự động?

Nếu chưa có xác nhận việc loại bỏ thay đổi offline, hoặc người dùng chỉ chọn **“Đăng xuất A”**, hệ thống không nên tự xóa `a-m-101` và `a-m-102`. Có thể giữ dữ liệu pending theo chính sách bảo mật cho lần đăng nhập sau, hoặc đề nghị xuất dữ liệu, đồng bộ trước khi gỡ, hay xác nhận từ bỏ thay đổi.

Nếu có chính sách pháp lý/bảo mật yêu cầu dọn ngay, sản phẩm cần nêu rõ yêu cầu, giới hạn và điều gì xảy ra với mutation đã được server xử lý. Bài này không tự đặt một quy tắc pháp lý áp dụng cho mọi ứng dụng.

## 3. Phân biệt năm hành động dễ bị đánh đồng

| Hành động | Phiên UI | Room/tệp local | Outbox chưa ACK | Server |
| --- | --- | --- | --- | --- |
| **Chuyển A → B** | UI chuyển B | Giữ A/B theo chính sách | Thường giữ A | Không ngầm xóa |
| **Đăng xuất A** | Khóa A/loại credential A | Có thể giữ, khóa hoặc dọn tùy chính sách | Cần quyết định riêng | Có thể revoke session, không tự xóa account |
| **Xóa cache A** | Không nhất thiết đổi phiên | Xóa **cache tái tạo được**, tránh xóa bản nháp | **Không** xóa outbox | Không ngầm xóa |
| **Xóa dữ liệu A khỏi thiết bị** | Chặn truy cập A | Xóa các vùng local do app quản lý | Có thể xóa **sau khi xác nhận** | Không ngầm xóa |
| **Yêu cầu xóa tài khoản/dữ liệu A trên server** | Theo quy trình xác thực | Phụ thuộc quy trình | Cần thứ tự/đối soát | Phải gọi và xác nhận bằng quy trình server riêng |

### 3.1. “Xóa dữ liệu” phải có scope rõ

Câu “Xóa tài khoản” trong UI không đủ cụ thể. Người dùng có thể hiểu đó là:

- Gỡ đăng nhập trên **thiết bị này**;
- Xóa cache để tiết kiệm dung lượng;
- Bỏ tài khoản khỏi danh sách tài khoản có thể chuyển;
- Xóa **vĩnh viễn** tài khoản trên hệ thống cung cấp dịch vụ.

Những hành động này có hậu quả khác nhau. Nút xác nhận nên nói rõ **xóa ở đâu** và **điều gì không bị xóa**.

### 3.2. Xóa local không thể thu hồi request đã commit

Ví dụ A có mutation DELETE trên server đã gửi, nhưng WorkManager chưa kịp lưu ACK. Sau đó người dùng chọn gỡ dữ liệu A. Cho dù toàn bộ outbox local bị xóa theo lựa chọn có xác nhận, server có thể đã xóa note. Khi A đăng nhập trên thiết bị khác, trạng thái server có thể phản ánh lệnh cũ.

Hãy tách:
- **Mục tiêu xóa dữ liệu trên thiết bị**: dọn dữ liệu local nằm trong quyền kiểm soát của app.
- **Kết quả thao tác đã gửi**: chỉ server/đối soát có thể xác minh.
- **Yêu cầu xóa phía server**: một quy trình được xác thực và theo dõi riêng.

## 4. Kiểm kê tất cả nơi dữ liệu tài khoản có thể nằm

Trước khi viết một hàm `deleteAccountData()`, lập **data inventory** theo đường đi của dữ liệu.

| Kho/nguồn | Ví dụ dữ liệu A | Hướng xử lý |
| --- | --- | --- |
| Room notes | Nội dung, revision, flag dirty, tombstone | Xóa row A, kiểm tra B |
| Room outbox | Mutation, payload, idempotency key | Giải quyết lựa chọn pending; xóa có chủ đích |
| Room metadata | Remote keys, feed membership, sync cursor | Xóa đúng account/feed |
| Room search index/FTS | Nội dung đã index để tìm kiếm | Đồng bộ với xóa, kiểm tra orphan |
| DataStore | Cài đặt tên người dùng, chọn bố cục, thông tin non-secret | Xóa key account bằng `edit` |
| SharedPreferences | Khóa legacy của A | Xóa đúng key/phạm vi, kiểm tra migration |
| Internal files | Ảnh, âm thanh, draft export, ảnh preview | Xóa trong private directory của A |
| Cache files | Thumbnail, preview, transcode, temp download | Evict theo account hoặc toàn cache nếu an toàn |
| HTTP cache | GET response có thể chứa dữ liệu A | Phân vùng/eviction theo account hoặc clear toàn bộ |
| Image cache | Coil/Glide/custom disk & memory cache | Scoped eviction; clear memory khi cần |
| Keystore/credential store | Khóa hoặc token gắn tài khoản A | Vô hiệu hóa và xóa đúng alias/entry |
| WorkManager | Unique work, input metadata, progress/output data | Ngăn việc mới; cancel/cleanup theo account; không giả định DB WorkManager sạch tức thì |
| Notification/deep links | Thông báo có tiêu đề ghi chú A | Hủy notification của A, vô hiệu hóa action cũ |
| Clipboard/share/export | Văn bản đã chia sẻ hoặc bản xuất file | Ngoài quyền kiểm soát đầy đủ của app; nêu giới hạn |
| Android Auto Backup/Device transfer | Bản sao dữ liệu ứng dụng | Thiết kế data extraction rules; không hứa đã xóa bản sao cũ |
| Backend/CDN/thiết bị khác | Tài nguyên A từ xa | Quy trình riêng; local purge không tác động tự động |

### 4.1. Tệp cache không phải luôn vô hại

Một thumbnail có thể chứa nội dung ghi chú nhạy cảm dù người dùng tưởng “cache chỉ là dữ liệu tạm”. HTTP cache có thể giữ nội dung API nếu cache policy cho phép. Tùy chọn rõ là **không cache response nhạy cảm trên đĩa**, hoặc phân vùng/lập chỉ mục theo account để có thể evict đúng phạm vi.

### 4.2. Tệp do ứng dụng tạo khác với tệp người dùng giữ

Một tệp nằm trong `context.filesDir` hoặc `context.cacheDir` là vùng dữ liệu app quản lý. Một ảnh được người dùng chọn từ hệ thống qua Photo Picker/SAF có thể **không thuộc quyền xóa của app**; xóa bản sao nội bộ của A không có nghĩa xóa ảnh gốc khỏi thiết bị. Một tệp A từng chia sẻ qua FileProvider hoặc xuất qua SAF cũng có thể tồn tại trong ứng dụng khác hay thư mục do người dùng chọn.

Đừng tự quét và xóa file ngoài phạm vi chỉ vì tên gần giống tài khoản A.

## 5. Mô hình đe dọa và các bất biến bảo vệ

Ta không chỉ cần “không còn row A”, mà còn phải bảo vệ **bí mật của A** và **tính toàn vẹn của B**.

1. **I1 — Scope:** Mọi hàng dữ liệu và file được xóa phải thuộc account A được chọn.
2. **I2 — Không suy ID từ tên hiển thị:** Không dùng email/tên người dùng chưa chuẩn hóa làm đường dẫn xóa.
3. **I3 — Không mất outbox vô ý:** Chỉ loại bỏ lệnh chưa ACK sau khi người dùng/policy xác nhận phạm vi hủy bỏ.
4. **I4 — Chặn tạo mới:** Sau khi A được đánh dấu `DELETING`, không enqueue mutation A mới hay bắt đầu upload A mới.
5. **I5 — In-flight không được suy rollback:** Request A bắt đầu trước lúc xóa có thể đã commit server.
6. **I6 — Phân chia UI:** Trong lúc xóa A, UI không hiển thị A và không chuyển dữ liệu A sang B.
7. **I7 — File boundary:** Không theo symlink, không xóa đường dẫn ngoài private directory có kiểm soát, không xóa root chung.
8. **I8 — Cần có kế hoạch bền vững:** Quá trình xóa nhiều kho có thể bị ngắt; cần biết tiếp tục từ đâu.
9. **I9 — Từng bước có thể chạy lại:** File đã xóa hoặc row không tồn tại được xem là trường hợp idempotent hợp lệ; lỗi I/O khác phải được báo.
10. **I10 — Không tuyên bố xóa chắc chắn 100%:** Backup, bản sao từ xa, WAL/file system và cache ngoài app có giới hạn kiểm chứng.
11. **I11 — Không dọn nhầm credential B:** Chỉ xóa token/alias/key của A.
12. **I12 — Xác minh và kết quả:** Chỉ đánh dấu hoàn tất sau khi các bước thuộc phạm vi app được kiểm tra; có trạng thái lỗi khi còn tồn dư.
13. **I13 — Xóa đúng generation:** Nếu ID A được dùng lại cho một phiên đăng nhập/tập dữ liệu mới, không được để một cleanup cũ xóa data mới.
14. **I14 — Authorization:** Yêu cầu xóa phải được xác minh quyền kiểm soát dữ liệu tài khoản, không lấy accountId từ deep link tùy ý rồi cho xóa dữ liệu account khác.

## 6. Sơ đồ quy trình xóa có xác nhận và phục hồi

```mermaid
flowchart TD
    A[Người dùng yêu cầu gỡ dữ liệu A] --> B[Kiểm tra quyền + phạm vi + pending mutations]
    B --> C{Có pending chưa ACK?}
    C -- Có --> D[Giải thích: đồng bộ / xuất / giữ / từ bỏ]
    D --> E{Đã xác nhận từ bỏ nếu xóa?}
    E -- Chưa --> STOP[Không xóa dữ liệu pending]
    C -- Không --> F[Persist deletion plan + gate A]
    E -- Có --> F
    F --> G[Khóa UI A và ngăn enqueue/request mới]
    G --> H[Cancel/suspend work A và quản lý in-flight]
    H --> I[Xóa file và cache đúng scope A]
    I --> J[Xóa prefs/credential A theo policy]
    J --> K[Room transaction xóa row A]
    K --> L[Xác minh các vùng dữ liệu do app quản lý]
    L --> M{Đã đạt?}
    M -- Chưa --> ERR[Giữ plan FAILED/RETRYABLE; tiếp tục sau]
    M -- Có --> DONE[Mark COMPLETED; thông báo phạm vi thật]
```

Sơ đồ mô tả **thứ tự logic**, không có transaction duy nhất giữa Room, file system, DataStore, cache library và server. Giữa các bước có thể xảy ra mất điện, process death hoặc lỗi I/O. Vì vậy mỗi bước cần **idempotent** và có khả năng tiếp tục.

### 6.1. Vì sao phải có “gate A” trước khi xóa?

Nếu xóa `local_notes` của A rồi một Worker A vẫn chạy và ghi lại cache hoặc queue, kết quả kiểm tra có thể bị sai. Hoặc editor A đang mở phát sự kiện Save ngay sau cleanup, tạo một mutation mới trong Room.

Cần một **cờ trạng thái account trong nguồn bền vững** và mọi đường ghi/sync đều kiểm tra nó ở ranh giới thích hợp. Không dựa duy nhất vào việc đóng màn Compose hay hủy WorkManager.

### 6.2. Tại sao không dùng transaction Room bao trùm xóa file?

`RoomDatabase.withTransaction` chỉ bảo đảm những thao tác SQL trong Room. Nó **không rollback** việc xóa file hay gọi API. Giữ transaction mở trong lúc xóa hàng nghìn file có thể giữ khóa DB lâu và gây chậm ứng dụng.

Hãy dùng **deletion plan/saga** bền vững: ghi trạng thái trước, làm từng bước, lưu kết quả, kiểm tra và retry có kiểm soát.

## 7. Khóa tài khoản và định danh thư mục an toàn

Giả sử account có tên hiển thị `"A / Nguyễn"` hoặc email có ký tự `@`, dấu chấm, dấu slash. Không dùng chuỗi đó ghép trực tiếp vào `File(...).deleteRecursively()`.

### 7.1. Ba loại ID khác nhau

| ID | Ví dụ | Dùng cho |
| --- | --- | --- |
| `accountId` | `acct-7f...` | Khóa logic trong DB và quyền server |
| `accountStorageKey` | `acct_1a2b...` | Tên một thư mục **app tự sinh**, nằm dưới private root |
| `displayName` | “Nguyễn A” | Chỉ hiển thị UI |

`accountStorageKey` nên được cấp khi lần đầu tạo kho local, tồn tại trong registry đáng tin và **không lấy từ tham số màn hình**. Khóa này có thể ngẫu nhiên 128 bit, biểu diễn thành một chuỗi được kiểm tra bằng whitelist.

### 7.2. Cấu trúc file nội bộ theo account

```text
context.filesDir/
  account-data/
    acct_11111111111111111111111111111111/
      attachments/
        photo-1.jpg
        voice-2.m4a
      drafts/
        draft-2026.json
    acct_22222222222222222222222222222222/
      attachments/
        photo-b.jpg

context.cacheDir/
  account-cache/
    acct_11111111111111111111111111111111/
      previews/
    acct_22222222222222222222222222222222/
      previews/
```

Root `account-data` và `account-cache` thuộc app; mỗi child là một storage key đã xác minh. **Xóa account A không được xóa cả root** vì B cũng nằm dưới đó.

### 7.3. Đừng phụ thuộc vào prefix “A-” của tên tệp

Một chiến lược như:

```kotlin
// PHẢN VÍ DỤ.
filesDir.listFiles()
    ?.filter { it.name.startsWith("A") }
    ?.forEach { it.deleteRecursively() }
```

có thể bỏ sót file A, xóa nhầm tên file thuộc B, hoặc phá thư mục chung. Tốt hơn là **phân vùng ngay khi tạo**, lưu registry chính xác và chỉ xóa child đã được xác minh.

## 8. Room schema tối thiểu cho kế hoạch xóa

Ta tạo **schema minh họa** để các bước xóa có thể tồn tại sau khi app bị dừng. Trong ứng dụng thật, cần thêm những bảng như feed membership, remote keys, FTS, note attachments và user preferences theo data inventory đã lập.

### 8.1. Local notes và outbox

```kotlin
import androidx.room.Entity
import androidx.room.PrimaryKey

@Entity(
    tableName = "local_notes",
    primaryKeys = ["accountId", "noteId"]
)
data class LocalNoteEntity(
    val accountId: String,
    val noteId: String,
    val title: String,
    val body: String,
    val dirty: Boolean,
    val deletedLocally: Boolean
)

@Entity(
    tableName = "note_outbox",
    primaryKeys = [
        "accountId",
        "noteId",
        "sequence"
    ]
)
data class OutboxEntity(
    val accountId: String,
    val noteId: String,
    val sequence: Long,
    val mutationId: String,
    val kind: String,
    val payloadJson: String,
    val state: String
)
```

Trường `state` có thể là `PENDING`, `IN_FLIGHT`, `NEEDS_AUTH`, `UNCERTAIN`... Dù mutation chưa ACK, nó có thể chứa payload nhạy cảm, nên thuộc phạm vi kiểm kê và lựa chọn của người dùng.

### 8.2. Registry thư mục của account

```kotlin
@Entity(tableName = "account_storage")
data class AccountStorageEntity(
    @PrimaryKey val accountId: String,
    val directoryKey: String
)
```

`directoryKey` được app cấp khi tạo local storage, không suy từ email/account display name. Khi bắt đầu delete, **sao chép khóa thư mục này vào deletion plan**, để sau khi row registry bị xóa ta vẫn biết file nào cần dọn nếu app bị dừng.

### 8.3. Deletion plan bền vững

```kotlin
@Entity(tableName = "account_deletion_plans")
data class AccountDeletionPlanEntity(
    @PrimaryKey val accountId: String,
    val directoryKey: String,
    val operationId: String,
    val stage: String,
    val pendingDiscardConfirmed: Boolean,
    val requestedAtMillis: Long,
    val lastError: String? = null
)
```

Ví dụ các `stage`:

| Stage | Ý nghĩa |
| --- | --- |
| `MARKED` | Đã xác thực yêu cầu và ghi cổng chặn A |
| `WORK_PAUSED` | Đã yêu cầu dừng/khóa những công việc mới của A |
| `FILES_CLEARED` | Đã xử lý file và cache theo danh mục |
| `PREFERENCES_CLEARED` | Đã dọn cài đặt/credential đã chọn |
| `ROOM_CLEARED` | Các row dữ liệu nghiệp vụ A đã xóa trong Room |
| `VERIFYING` | Đang kiểm tra các vùng thuộc phạm vi app |
| `COMPLETED` | Kiểm tra hoàn tất trong phạm vi được định nghĩa |
| `FAILED_RETRYABLE` | Có lỗi cần retry; account vẫn bị khóa |
| `BLOCKED_REVIEW` | Cần can thiệp/quyết định người dùng |

**Trong production, không nên chỉ dùng một stage string mà không ghi từng bước và phiên bản kế hoạch.** Một operation có thể cần trạng thái chi tiết cho image cache, external file grants, Keystore, backup exclusions, retry count và các bước versioned. Mã sau tập trung thể hiện ý tưởng tối thiểu.

### 8.4. Database

```kotlin
import androidx.room.Database
import androidx.room.RoomDatabase

@Database(
    entities = [
        LocalNoteEntity::class,
        OutboxEntity::class,
        AccountStorageEntity::class,
        AccountDeletionPlanEntity::class
    ],
    version = 1,
    exportSchema = true
)
abstract class NotesDatabase : RoomDatabase() {
    abstract fun notesDao(): NotesDao
    abstract fun outboxDao(): OutboxDao
    abstract fun accountStorageDao(): AccountStorageDao
    abstract fun deletionDao(): AccountDeletionDao
}
```

`version = 1` chỉ dành cho một DB **mới** để học. Dự án đã phát hành phải có migration, nhất là khi đang chứa dữ liệu offline/outbox chưa đồng bộ. **Không** dùng destructive migration để làm mất dữ liệu người dùng chỉ vì thay schema.

## 9. DAO: điều kiện SQL phải chứa accountId

### 9.1. DAO cho notes

```kotlin
import androidx.room.Dao
import androidx.room.Query
import androidx.room.Upsert
import kotlinx.coroutines.flow.Flow

@Dao
interface NotesDao {
    @Upsert
    suspend fun upsert(row: LocalNoteEntity)

    @Query(
        "SELECT COUNT(*) FROM local_notes " +
        "WHERE accountId = :accountId"
    )
    suspend fun countForAccount(accountId: String): Int

    @Query(
        "DELETE FROM local_notes " +
        "WHERE accountId = :accountId"
    )
    suspend fun deleteForAccount(accountId: String): Int

    @Query(
        "SELECT * FROM local_notes " +
        "WHERE accountId = :accountId"
    )
    fun observeForAccount(
        accountId: String
    ): Flow<List<LocalNoteEntity>>
}
```

### 9.2. DAO cho outbox

```kotlin
@Dao
interface OutboxDao {
    @Query(
        "SELECT COUNT(*) FROM note_outbox " +
        "WHERE accountId = :accountId"
    )
    suspend fun countForAccount(accountId: String): Int

    @Query(
        "SELECT * FROM note_outbox " +
        "WHERE accountId = :accountId " +
        "ORDER BY noteId, sequence"
    )
    suspend fun listForAccount(
        accountId: String
    ): List<OutboxEntity>

    @Query(
        "DELETE FROM note_outbox " +
        "WHERE accountId = :accountId"
    )
    suspend fun deleteForAccount(accountId: String): Int
}
```

### 9.3. DAO cho registry và deletion plan

```kotlin
@Dao
interface AccountStorageDao {
    @Query(
        "SELECT * FROM account_storage " +
        "WHERE accountId = :accountId LIMIT 1"
    )
    suspend fun find(
        accountId: String
    ): AccountStorageEntity?

    @Query(
        "DELETE FROM account_storage " +
        "WHERE accountId = :accountId"
    )
    suspend fun deleteForAccount(accountId: String): Int
}

@Dao
interface AccountDeletionDao {
    @Upsert
    suspend fun upsert(plan: AccountDeletionPlanEntity)

    @Query(
        "SELECT * FROM account_deletion_plans " +
        "WHERE accountId = :accountId LIMIT 1"
    )
    suspend fun find(
        accountId: String
    ): AccountDeletionPlanEntity?

    @Query(
        "SELECT COUNT(*) FROM account_deletion_plans " +
        "WHERE accountId = :accountId " +
        "AND stage != 'COMPLETED'"
    )
    suspend fun activeDeletionCount(
        accountId: String
    ): Int

    @Query(
        "SELECT * FROM account_deletion_plans " +
        "WHERE stage != 'COMPLETED'"
    )
    suspend fun unfinishedPlans():
        List<AccountDeletionPlanEntity>
}
```

### 9.4. Phản ví dụ nguy hiểm: thiếu WHERE

```sql
-- SAI nếu đang xóa riêng A:
DELETE FROM local_notes;

-- SAI: A và B có thể cùng noteId.
DELETE FROM note_outbox
WHERE noteId = 'N01';

-- ĐÚNG theo scope:
DELETE FROM note_outbox
WHERE accountId = :accountId;
```

Khi có foreign key/trigger/cascade ở schema thật, phải kiểm tra cascade đó **không vượt account**. Nếu bảng child chỉ có noteId và FK không mang accountId, xóa một parent A:N01 có thể tác động sai tới row B:N01. Thiết kế khóa ghép phải xuyên suốt những bảng liên quan.

## 10. Bắt đầu xóa: kiểm tra outbox và ghi cổng chặn bền vững

### 10.1. Không cho UI tự xóa khi chưa biết số lệnh chờ

Trước khi xác nhận xóa, repository phải đếm outbox A và hiển thị **lựa chọn có hậu quả**. Nếu `pendingCount > 0`:

- **Đồng bộ trước rồi xóa**: cần mạng và credential A; đợi server ACK có ý nghĩa.
- **Xuất bản nháp rồi xóa**: phải xử lý nơi lưu bản xuất, quyền truy cập và thông báo rằng bản xuất không nằm trong phạm vi xóa local.
- **Giữ dữ liệu chưa đồng bộ để đăng nhập lại**: không xóa ngay outbox, có thể tạm khóa A.
- **Loại bỏ thay đổi chưa đồng bộ**: chỉ sau xác nhận rõ rằng các bản sửa chưa gửi có thể mất; request đã gửi vẫn có thể có side effect server.

Mã bên dưới giả định **người dùng đã chọn loại bỏ pending** nếu còn; không tự mở một hộp thoại thay người dùng.

### 10.2. Repository ghi deletion plan bằng transaction

```kotlin
import androidx.room.withTransaction
import java.util.UUID

data class DeletionRequest(
    val accountId: String,
    val userConfirmedPendingDiscard: Boolean
)

class AccountDeletionRepository(
    private val database: NotesDatabase,
    private val nowMillis: () -> Long =
        { System.currentTimeMillis() },
    private val newOperationId: () -> String =
        { UUID.randomUUID().toString() }
) {
    suspend fun beginLocalDeletion(
        request: DeletionRequest
    ): String {
        require(request.accountId.isNotBlank())

        return database.withTransaction {
            val existing = database.deletionDao()
                .find(request.accountId)

            if (existing != null &&
                existing.stage != "COMPLETED"
            ) {
                // Resume cùng operation, không tự tạo
                // một deletion plan cạnh tranh.
                return@withTransaction existing.operationId
            }

            val storage = database.accountStorageDao()
                .find(request.accountId)
                ?: error("Không có registry account")

            val pending = database.outboxDao()
                .countForAccount(request.accountId)

            check(
                pending == 0 ||
                request.userConfirmedPendingDiscard
            ) {
                "Còn lệnh chưa ACK; cần xử lý trước"
            }

            val operationId = newOperationId()

            database.deletionDao().upsert(
                AccountDeletionPlanEntity(
                    accountId = request.accountId,
                    directoryKey = storage.directoryKey,
                    operationId = operationId,
                    stage = "MARKED",
                    pendingDiscardConfirmed =
                        request.userConfirmedPendingDiscard,
                    requestedAtMillis = nowMillis()
                )
            )

            operationId
        }
    }
}
```

**Giới hạn bảo mật:** Đoạn ví dụ minh họa **transaction và logic pending**, chưa thay thế xác thực quyền người yêu cầu. Trong app thật, AccountDeletionRepository phải nhận yêu cầu từ một flow đã xác minh quyền kiểm soát account A; không tin accountId do một deep link hoặc caller chưa được xác thực cung cấp. Cần gắn **account generation/storage key** để cleanup cũ không xóa nhầm phiên dữ liệu mới.

### 10.3. Cổng chặn phải được kiểm tra ở mọi đường ghi

Trước khi enqueue note mới hoặc bắt đầu một upload A mới, trong **cùng ranh giới transaction/gate phù hợp**:

```kotlin
suspend fun ensureAccountWritable(
    deletionDao: AccountDeletionDao,
    accountId: String
) {
    check(
        deletionDao.activeDeletionCount(accountId) == 0
    ) {
        "Tài khoản đang được xóa tại thiết bị"
    }
}
```

`ensureAccountWritable` là helper. Đối với thao tác sửa note:

```kotlin
database.withTransaction {
    ensureAccountWritable(
        database.deletionDao(), accountId
    )
    // Cập nhật local note + enqueue mutation
    // trong cùng transaction.
}
```

Điều này giúp gate `MARKED` và enqueue mutation tuần tự theo Room transaction. **Đừng kiểm tra `activeDeletionCount` một lần ở đầu ViewModel rồi giữ Boolean trong RAM**: một Worker/Repository khác có thể thay trạng thái ngay sau đó.

Đối với HTTP request, việc đọc gate trong Room trước network **không** tạo một transaction xuyên server; cần giao thức bắt đầu request theo account/epoch và chính sách xử lý in-flight (phần 12).

## 11. Khi xóa dữ liệu, không được vô tình nhận thêm account A mới

Giả sử A bị xóa local, nhưng người dùng đăng nhập lại A rất nhanh trong khi deletion plan cũ chưa hoàn tất.

Nếu app dùng cùng `accountId=A` và cùng `directoryKey`, một lần cleanup đang chạy có thể xóa **dữ liệu mới vừa tải**. Vì vậy:

- Chặn đăng nhập sử dụng local store A cho tới khi plan cũ hoàn tất hoặc được giải quyết.
- Có thể dùng một **local account incarnation ID / storage generation** cho lần thiết lập dữ liệu mới.
- Gắn operation với đúng `directoryKey`/generation, không dùng một đường dẫn mặc định tạo lại giữa chừng.
- Một deletion task cũ trước khi xóa cần xác minh vẫn sở hữu đúng generation.
- Không tự xóa plan `COMPLETED` rồi tái sử dụng directory key cũ nếu còn công việc cleanup từ generation trước.

Đây là một race quan trọng trong thiết bị có nhiều tài khoản, nhất là khi đăng nhập lại sau network timeout.

## 12. Ngăn WorkManager A ghi hoặc gửi dữ liệu sau khi xóa bắt đầu

### 12.1. Unique work có phạm vi account

Ví dụ tên work theo account:

```kotlin
fun workNameForAccount(
    accountId: String
): String = "notes-sync-" + accountId
```

Nếu accountId nhạy cảm (email), không dùng nguyên email trong tên work hoặc log. Có thể dùng **khóa nội bộ không định danh trực tiếp** để định tuyến. WorkManager `InputData` cũng không nên chứa access token, nội dung note hay payload bí mật.

### 12.2. Đặt gate trước khi cancel

Thứ tự đúng:

1. Persist `MARKED` trong Room.
2. Các Repository/Worker mới kiểm tra gate nên **không bắt đầu** thao tác A mới.
3. Yêu cầu cancel/suspend unique work của A.
4. Chờ hoặc xác minh WorkManager đã xử lý yêu cầu **trong giới hạn hợp lý**; không tin rằng đây là bằng chứng server rollback.
5. Đối soát in-flight theo chính sách nếu cần trước khi xóa outbox.
6. Dọn dữ liệu local A sau khi quiesce ở mức ứng dụng.

**Không làm ngược:** cancel rồi mới viết gate, vì một đường scheduler khác có thể enqueue công việc A mới trong khoảng trống.

### 12.3. Một abstraction thay vì gọi API hủy rải rác

```kotlin
interface AccountWorkController {
    suspend fun stopNewAccountWorkAndCancel(
        accountId: String
    )
}
```

Implementation dùng WorkManager với unique names/tags scoped theo account và theo dõi kết quả bất đồng bộ của thao tác cancel. `WorkManager.cancelUniqueWork(...)` là yêu cầu đến scheduler; tùy phiên bản API, cần await `Operation`/future đúng cách. **Không** xem việc gọi method xong lập tức là mọi request server đã hoàn tất hoặc mọi WorkInfo đã biến mất.

### 12.4. Khi Work A đã gửi request trước gate

```mermaid
sequenceDiagram
    participant U as Người dùng
    participant W as Worker A
    participant S as Server
    participant DB as Room
    W->>DB: Claim A:m-101, state IN_FLIGHT
    W->>S: UPDATE A:N01
    U->>DB: Ghi plan A stage MARKED
    U->>W: Yêu cầu cancel
    S->>S: Có thể đã commit UPDATE
    S--xW: ACK có thể mất/đến muộn
    Note over DB: Không thể suy server rollback từ cancel
```

Khi đã xác nhận bỏ dữ liệu local A, ứng dụng có thể hoàn tất xóa local mà **không cam kết** các mutation gửi trước đó không tác động server. Nếu nghiệp vụ yêu cầu chính xác server state, cần đối soát với server trước hoặc sử dụng một quy trình xóa tài khoản phía server riêng. Không trì hoãn vô hạn xóa dữ liệu local chỉ vì server không phản hồi nếu điều đó trái yêu cầu riêng tư đã được xác nhận.

### 12.5. Work của B vẫn chạy

Không dùng `workManager.cancelAllWork()` để xử lý một account A trên thiết bị nhiều tài khoản; nó có thể hủy công việc B và tác vụ khác của ứng dụng. Dùng unique name/tag account-scoped đáng tin và kiểm tra rằng chỉ các WorkRequests của A bị ảnh hưởng.

## 13. Xóa dữ liệu Room trong một transaction có kiểm tra

### 13.1. Xóa theo thứ tự phụ thuộc

Một schema có foreign keys có thể cần xóa child trước parent. Với schema ví dụ:

```kotlin
data class RoomDeletionCounts(
    val outboxRemoved: Int,
    val notesRemoved: Int,
    val storageRegistryRemoved: Int
)

suspend fun purgeAccountRows(
    database: NotesDatabase,
    accountId: String
): RoomDeletionCounts =
    database.withTransaction {
        val plan = database.deletionDao()
            .find(accountId)
            ?: error("Chưa có deletion plan")

        check(
            plan.stage != "COMPLETED"
        )

        val outboxCount = database.outboxDao()
            .deleteForAccount(accountId)

        val noteCount = database.notesDao()
            .deleteForAccount(accountId)

        val registryCount =
            database.accountStorageDao()
                .deleteForAccount(accountId)

        // Giữ deletion plan để verify/resume,
        // không xóa row plan ở đây.
        RoomDeletionCounts(
            outboxRemoved = outboxCount,
            notesRemoved = noteCount,
            storageRegistryRemoved = registryCount
        )
    }
```

Đoạn này là **xóa các bảng đã định nghĩa ở schema ví dụ**, không là lời khẳng định đủ cho mọi dự án. Trong app thật, phải xóa cả feed membership, remote keys, FTS, attachments metadata, download jobs và những bảng chứa accountId khác trong data inventory. Kiểm tra foreign key/cascade có đúng phạm vi; không dùng một `DELETE FROM ...` chung không điều kiện.

### 13.2. Transaction đúng phạm vi nào?

Nếu xóa outbox rồi notes trong **một transaction**, một lỗi SQL có thể rollback cả hai. Nhưng nếu trước transaction đã xóa file A, SQL rollback **không phục hồi file**. Đó là lý do deletion plan tồn tại ngoài transaction và các bước có thể retry.

### 13.3. SQLite delete không bằng xóa vật lý mọi byte

Xóa row làm dữ liệu không còn truy cập qua query thường, nhưng trên thiết bị có thể còn **bản sao byte trong các vùng DB chưa tái sử dụng, WAL/journal, backup hoặc ảnh chụp storage**. Không tuyên bố `DELETE WHERE accountId=A` bảo đảm **forensic secure erase**.

Để yêu cầu cao về xóa vật lý, cần thiết kế ngay từ đầu: phân vùng database/tệp theo account, mã hóa với key account-scoped, quản lý backup/khóa và quy trình phá hủy key theo threat model. `VACUUM` hoặc `PRAGMA secure_delete` có giới hạn theo cơ chế database, phiên bản và WAL; không coi một câu lệnh đơn lẻ là bằng chứng mọi bản sao đã biến mất.

## 14. Tệp nội bộ: xóa đúng một account directory, không xóa root

Với các file do app quản lý, tạo đường dẫn từ `directoryKey` đã lưu trong registry/deletion plan và kiểm tra kỹ.

### 14.1. Hàm xóa directory có giới hạn đường dẫn

Ví dụ sau dùng `java.nio.file` và cần Android API level phù hợp (các API NIO được hỗ trợ từ **API 26** trở lên). Nếu `minSdk` thấp hơn, dùng giải pháp tương đương có kiểm soát, không copy nguyên mã mà bỏ kiểm tra bảo vệ.

```kotlin
import java.io.File
import java.io.IOException
import java.nio.file.FileVisitResult
import java.nio.file.Files
import java.nio.file.LinkOption
import java.nio.file.Path
import java.nio.file.SimpleFileVisitor
import java.nio.file.attribute.BasicFileAttributes

private val ACCOUNT_FOLDER_REGEX =
    Regex("acct_[a-f0-9]{32}")

fun accountChildPath(
    root: File,
    directoryKey: String
): Path {
    require(
        ACCOUNT_FOLDER_REGEX.matches(directoryKey)
    ) {
        "Khóa thư mục không hợp lệ"
    }

    val rootPath = root.canonicalFile
        .toPath()
        .normalize()

    val child = rootPath
        .resolve(directoryKey)
        .normalize()

    check(child.parent == rootPath) {
        "Không được xóa ngoài account root"
    }

    return child
}

@Throws(IOException::class)
fun deleteAccountDirectory(
    root: File,
    directoryKey: String
) {
    val target = accountChildPath(
        root,
        directoryKey
    )

    if (!Files.exists(
            target,
            LinkOption.NOFOLLOW_LINKS
        )
    ) {
        // Đã xóa ở lượt trước cũng là kết quả
        // idempotent hợp lệ.
        return
    }

    // Không follow symbolic links theo mặc định.
    // Nếu target là symlink, delete link, không
    // đi vào nơi nó trỏ tới.
    Files.walkFileTree(
        target,
        object : SimpleFileVisitor<Path>() {
            override fun visitFile(
                file: Path,
                attrs: BasicFileAttributes
            ): FileVisitResult {
                Files.delete(file)
                return FileVisitResult.CONTINUE
            }

            override fun postVisitDirectory(
                dir: Path,
                exc: IOException?
            ): FileVisitResult {
                if (exc != null) throw exc
                Files.delete(dir)
                return FileVisitResult.CONTINUE
            }
        }
    )
}
```

**Bất biến quan trọng:** `directoryKey` được cấp bởi app và khớp pattern chặt; path của child nằm trực tiếp dưới root đã canonicalize; `walkFileTree` không dùng `FOLLOW_LINKS`; lỗi xóa được ném ra để caller giữ trạng thái chưa hoàn tất. Không viết `runCatching { ... }.getOrDefault(true)` rồi che mất lỗi I/O.

### 14.2. Sử dụng với hai root tách biệt

```kotlin
import android.content.Context
import java.io.File

fun clearOwnedFilesForAccount(
    context: Context,
    directoryKey: String
) {
    val permanentRoot = File(
        context.filesDir,
        "account-data"
    )
    val cacheRoot = File(
        context.cacheDir,
        "account-cache"
    )

    deleteAccountDirectory(
        permanentRoot,
        directoryKey
    )
    deleteAccountDirectory(
        cacheRoot,
        directoryKey
    )
}
```

Cẩn trọng: `Files.walkFileTree` không bảo đảm có thể chống mọi cuộc đua do một process khác cố ý thay đổi thư mục đồng thời. Ứng dụng phải **chặn các writer của A trước**, và với hệ thống có nhiều process cần gate liên process/ownership phù hợp. Đây là bài thực hành về đường dẫn an toàn trong **vùng ứng dụng kiểm soát**, không phải primitive xóa file an toàn trước một attacker có quyền ghi thư mục root.

### 14.3. Không dùng deleteRecursively() rồi bỏ qua kết quả

`File.deleteRecursively()` trả Boolean, có thể có file chưa xóa. Nếu sử dụng nó, phải kiểm tra return và tồn dư, không ghi “DONE” dựa trên việc method đã được gọi. API NIO ở trên ném lỗi cụ thể và cho phép retry; vẫn cần xác minh sau xóa.

### 14.4. Cache chưa được phân vùng theo account

Nếu cache ảnh/HTTP được dùng chung và không có chỉ mục owner:

- Có thể **clear toàn bộ cache app** sau khi đánh giá tác động đối với B, vì cache là dữ liệu tái tạo được; phải tránh xóa dữ liệu quan trọng bị gắn nhãn cache sai.
- Hoặc cải tiến kiến trúc cache để key/path chứa **scope account**, phục vụ việc xóa chính xác trong tương lai.
- Không tuyên bố chỉ xóa `account-cache/A` là xong nếu một thư viện image loader còn cache cùng hình A trong thư mục toàn cục.
- Với HTTP responses nhạy cảm, nên kiểm tra cache-control và auth policy để giảm lưu disk ngoài ý muốn.

Bắt buộc xác định **instance cache và đường dẫn thực tế** theo phiên bản thư viện được sử dụng; không tự xóa bất kỳ thư mục cache mà mình không biết thuộc ai.


## 15. DataStore và SharedPreferences: xóa đúng cài đặt của A

DataStore có thể lưu theme, cỡ chữ, cách sắp xếp ghi chú hoặc những tùy chọn app. Nếu tất cả tài khoản dùng một Preferences DataStore chung, **đừng xóa cả tệp DataStore** khi chỉ muốn xóa A. Điều đó có thể làm mất cả cấu hình B và gây race với DataStore instance đang hoạt động.

### 15.1. Đặt namespace theo khóa account ổn định

Ví dụ các key trong **một DataStore của ứng dụng**:

```text
account.acct_111...111.theme      = "dark"
account.acct_111...111.fontScale  = 1.3
account.acct_222...222.theme      = "light"
account.acct_222...222.fontScale  = 1.0
app.onboardingCompleted           = true
```

`directoryKey` ở đây là một khóa nội bộ độc lập, không phải email/tên hiển thị. Ứng dụng phải có registry mapping để biết key nào thuộc A trước khi xóa registry.

### 15.2. Xóa key bằng DataStore API

```kotlin
import androidx.datastore.core.DataStore
import androidx.datastore.preferences.core.Preferences
import androidx.datastore.preferences.core.edit
import androidx.datastore.preferences.core.floatPreferencesKey
import androidx.datastore.preferences.core.stringPreferencesKey

class AccountPreferencesCleaner(
    private val store: DataStore<Preferences>
) {
    suspend fun clearAccount(
        directoryKey: String
    ) {
        require(
            Regex("acct_[a-f0-9]{32}")
                .matches(directoryKey)
        )

        val prefix = "account." + directoryKey + "."

        val themeKey = stringPreferencesKey(
            prefix + "theme"
        )
        val fontScaleKey = floatPreferencesKey(
            prefix + "fontScale"
        )

        store.edit { preferences ->
            preferences.remove(themeKey)
            preferences.remove(fontScaleKey)
        }
    }
}
```

**Tính đầy đủ phụ thuộc data inventory:** Đoạn code mới dọn **hai key đã định nghĩa**. Nếu ứng dụng còn sorting, selected workspace, onboarding hint hoặc các key legacy theo account, cần thêm chúng vào registry/cleanup. Không tuyên bố “mọi cài đặt A đã xóa” khi chỉ liệt kê hai key để demo.

### 15.3. Vì sao không xóa file DataStore khi instance đang sống?

Preferences DataStore giả định cách quản lý instance/scope nhất quán cho một file. Nếu tự xóa file underlying trong lúc các collector/`edit` đang hoạt động, có thể gặp lỗi I/O hoặc state xuất hiện lại ngoài dự kiến.

- Với **DataStore chung**: dùng `edit { ... }` xóa key scoped A.
- Với **DataStore riêng từng account**: phải ngừng các owner/collector, quản lý lifecycle của factory/scope và file deletion theo cách thư viện hỗ trợ; không tạo hai DataStore active cho cùng file.
- Với **Proto DataStore**: cập nhật message để bỏ subtree account, hoặc có chiến lược file riêng có lifecycle rõ.
- Với **SharedPreferences legacy**: dùng API preference editor xóa các key A đã kiểm kê; xác minh migration không tái đưa chúng vào DataStore.

**DataStore mặc định không phải kho mã hóa bí mật.** Không dùng nó làm nơi lưu raw token nhạy cảm chỉ vì việc xóa key có vẻ tiện.

## 16. Credential và Android Keystore: xóa đúng quyền của A

### 16.1. Hủy quyền tạo request mới trước

Khi deletion plan đã `MARKED`, đường xác thực/transport phải từ chối phát request mới của A theo policy. Việc xóa access token khỏi kho local là một phần của xóa, nhưng không đủ nếu một worker đã lấy token A vào RAM và request đã gửi.

Giao diện nên đủ rõ:

```kotlin
interface AccountCredentialManager {
    suspend fun disableNewRequests(
        accountId: String
    )

    suspend fun removeLocalCredentials(
        accountId: String
    )

    suspend fun hasLocalCredentials(
        accountId: String
    ): Boolean
}
```

Một provider phục vụ nhiều account phải map đúng `accountId → credential`. Không dùng:

```kotlin
// PHẢN VÍ DỤ:
authStore.clearCurrentToken()
// Khi UI là B, lệnh này có thể xóa token B
// thay vì token A đang được gỡ.
```

### 16.2. Keystore alias có phạm vi

Nếu ứng dụng dùng một khóa mã hóa riêng cho account A, alias phải có mapping đáng tin tới A, khác alias B. Khi xóa account A, chỉ xóa khóa A, không gọi một hàm “clear all keys” làm B mất khả năng đọc dữ liệu.

**Không tự suy rằng xóa một Keystore alias đã xóa mọi bản sao plaintext/backup.** Cryptographic erasure có ý nghĩa khi tất cả những bản sao cần bảo vệ thật sự được mã hóa bằng khóa tương ứng, không có khóa sao lưu ngoài ý muốn và threat model chấp nhận cơ chế đó.

### 16.3. Thứ tự xóa token và xóa file

Một chiến lược:

1. Persist deletion gate A.
2. Chặn request mới, cancel/suspend work A.
3. Dọn dữ liệu có thể xóa trực tiếp và kiểm tra.
4. Dọn credential/khóa A theo policy.
5. Xác minh không còn credential local A.

Nếu một số file A cần **giải mã để xác minh danh mục trước khi xóa**, đừng xóa khóa trước khi bước đó hoàn tất; nếu chỉ xóa file mã hóa theo đường dẫn an toàn, có thể xóa file mà không giải mã. Thứ tự phải được chọn theo data format, khả năng phục hồi sau lỗi và yêu cầu privacy.

### 16.4. Revoke server session là một hành động khác

`removeLocalCredentials(A)` xóa credential ở thiết bị; nếu backend hỗ trợ revoke session, muốn vô hiệu hóa token ở server phải dùng **API đã xác thực** phù hợp. Không thể gọi revoke sau khi đã mất mọi credential cần để xác thực mà không có phương án khác, trừ khi server có quy trình riêng. Và revoke session **không đồng nghĩa xóa ghi chú hoặc tài khoản server**.

## 17. HTTP cache, image cache, thumbnail và dữ liệu dùng chung

### 17.1. Cache thuộc ai?

Một image loader hoặc HTTP client có thể dùng một cache toàn ứng dụng:

```text
cache/
  images/
    opaque-hash-001
    opaque-hash-002
    opaque-hash-003
```

Tên file là hash từ URL hoặc key của thư viện, **không thể đoán chắc file nào là ảnh A** nếu không có mapping. Không quét tên hash tùy tiện hoặc xóa một nhóm “trông giống A”.

### 17.2. Ba chiến lược hợp lệ

| Kiến trúc | Xóa A | Hạn chế |
| --- | --- | --- |
| Cache phân vùng theo account | Evict partition của A | Phải có đường đặt partition/key rõ |
| Cache chung nhưng có index owner | Xóa các entry A từ index đáng tin | Index cần nhất quán, không sót entry |
| Cache chung không có phân vùng/index | Xóa toàn bộ **cache tái tạo được** | Có thể làm cache B bị evict, tốn tải lại |

**Không được xóa dữ liệu người dùng chỉ vì tên thư mục chứa chữ “cache”.** Một số ứng dụng đặt bản nháp/chưa upload trong thư mục cache do thiết kế kém; cần kiểm kê và phân loại chúng là dữ liệu quan trọng trước khi dọn.

### 17.3. Cache trong RAM cũng cần xử lý

Giả sử ảnh A đang nằm trong memory cache khi user chuyển sang B. Xóa file A trên disk không tự xoá bitmap đã giữ trong RAM. Có thể cần:

- Hủy các request ảnh của A;
- Vô hiệu hóa UI image state của A;
- Clear memory cache theo account nếu thư viện hỗ trợ;
- Nếu chỉ có global clear, đánh giá ảnh hưởng tới B và dùng đúng API thư viện;
- Không truyền lại ảnh A vào UI B khi Flow cũ phát giá trị muộn.

Để xóa cache với Coil/Glide/OkHttp, **kiểm tra API và phiên bản thực tế** của dependency trong dự án. Bài học không giả định một lệnh gọi chung hoạt động giống nhau ở mọi version.

### 17.4. Cache key phải chứa phạm vi bảo mật

Nếu hai account tải cùng URL `/notes/N01/image` nhưng server trả ảnh khác nhau theo bearer token, cache key chỉ dựa trên URL có thể làm **A và B dùng nhầm cache**. Cache key cần phản ánh account/resource scope hoặc backend dùng URL riêng an toàn, theo cấu hình thư viện.

Đây không chỉ là câu chuyện “khi xóa cache”; nó là bài toán **cách ly dữ liệu ngay khi cache được tạo**.

## 18. Những nơi khó xóa hơn private files

### 18.1. Shared storage, MediaStore và SAF

Một tệp người dùng chọn thông qua Android Photo Picker/Storage Access Framework có thể là tệp **bên ngoài dữ liệu sở hữu bởi ứng dụng**. Bạn có thể xóa **bản sao nội bộ** đã import cho A. Để xóa tệp gốc trong MediaStore hoặc document provider, phải tuân quyền truy cập và ý định người dùng; không tự xóa file gốc chỉ vì đã liên kết nó với note A.

Với persisted URI permissions, có thể cần thu hồi permission mà app đang giữ sau khi không còn sử dụng. **Thu hồi quyền URI không xóa tệp của người dùng.**

### 18.2. Tệp đã xuất và chia sẻ

Nếu người dùng xuất note A thành `notes-A.zip` sang thư mục Downloads qua SAF, tệp đó có thể nằm ngoài private app storage. Khi “xóa dữ liệu A khỏi ứng dụng”, app không được tự tuyên bố bản xuất đã biến mất. Có thể thông báo người dùng cần quản lý bản sao xuất riêng.

Tương tự, một ảnh A đã gửi tới ứng dụng chat hoặc nằm trong clipboard hệ điều hành có thể còn bản sao mà app không kiểm soát.

### 18.3. Notifications, widgets và shortcuts

Tiêu đề ghi chú A có thể còn hiển thị trong notification hoặc app widget. Dữ liệu local purge cần đánh giá:

- Hủy notification gắn A theo tag/ID đáng tin;
- Cập nhật widget không còn tham chiếu A;
- Vô hiệu hóa deep link/shortcut đến note A;
- Đảm bảo nội dung từ `PendingIntent` cũ không mở lại A sau khi quyền truy cập đã bị thu hồi.

`NotificationManager.cancelAll()` có thể gây ảnh hưởng tới B; khi có thể, định danh notification theo account.

### 18.4. Search index, analytics và crash logs

Một phần nội dung note có thể được đưa vào FTS index, telemetry, debug log hoặc crash report. Cần:

- Không log nội dung nhạy cảm ngay từ đầu;
- Bao gồm FTS/local search metadata trong cleanup;
- Xem chính sách retention/redaction của analytics/crash provider;
- Không hứa có thể xóa từng sự kiện đã gửi đến bên thứ ba nếu công cụ không hỗ trợ;
- Tách **xóa local** khỏi **yêu cầu xóa dữ liệu từ provider từ xa**.

## 19. Backup, device transfer, SQLite WAL và giới hạn xác minh

### 19.1. Android Auto Backup không tự biến mất khi xóa một row

Nếu dữ liệu A từng nằm trong bản sao lưu hệ thống, một local purge không chứng minh **bản sao cũ đã biến mất khỏi backup**. Android có cơ chế cấu hình backup/data extraction khác nhau theo API level, ví dụ `android:allowBackup` và `dataExtractionRules` ở phiên bản phù hợp.

Cần quyết định trước:
- Những database/file/credentials nào được phép backup?
- Những vùng outbox/cached private content nào bị loại trừ?
- Restore sau khi đã xóa local A có thể đưa dữ liệu A cũ trở lại không?
- Có cơ chế kiểm tra **deletion tombstone**/account generation sau restore để ngăn phục hồi trái ý định?
- Có chính sách bảo vệ và retention cho cloud backup không?

Không coi việc sửa quy tắc backup ở phiên bản hiện tại là bằng chứng một bản sao cũ đã bị xóa từ nhà cung cấp backup.

### 19.2. WAL/journal và forensic erasure

SQLite có thể ghi vào WAL hoặc vùng trang tái sử dụng. Sau `DELETE WHERE accountId=A`, câu SQL `SELECT` không còn trả row A, nhưng một forensic analysis trên byte storage có thể có câu chuyện khác.

Một sản phẩm có yêu cầu xóa dữ liệu nhạy cảm cao nên đánh giá **mã hóa theo account**, deletion key, per-account store, chính sách database checkpoint/vacuum và thiết bị/backup. Không xây cam kết “xóa không thể khôi phục” chỉ từ việc gọi Room DAO.

### 19.3. Key destruction không giải quyết mọi bản sao

Xóa một khóa mã hóa riêng có thể làm file ciphertext không giải mã được nếu không còn bản sao khóa. Nhưng:
- Ảnh preview không mã hóa còn trong cache sẽ không bị ảnh hưởng;
- Text đã log hoặc gửi server vẫn tồn tại ngoài file đó;
- Một file đã giải mã tạm thời có thể vẫn nằm trong temp directory;
- Các bản backup plaintext có thể còn.

Vì vậy **xóa khóa là một lớp**, không thay thế kiểm kê và dọn những vùng khác.

## 20. Orchestrator: xóa nhiều kho theo từng checkpoint

### 20.1. Vì sao cần “deletion journal”?

Giả sử app xóa được file A nhưng bị kill trước khi xóa Room A. Sau restart, nếu chỉ nhìn vào file đã biến mất rồi báo xong thì sai. Nếu quá trình xóa chạy lại theo plan:

- Xóa file A lần hai: không có file, **idempotent**.
- Xóa Room A: các hàng A còn, xử lý.
- Xóa DataStore key: nếu đã xóa trước, gọi lại vẫn thành công.
- Đối soát kết quả cuối: chỉ đánh dấu COMPLETED khi các vùng thuộc scope đạt.

### 20.2. Method cập nhật checkpoint có kiểm tra operation

Thêm vào `AccountDeletionDao`:

```kotlin
@Query(
    """
    UPDATE account_deletion_plans
    SET stage = :nextStage,
        lastError = NULL
    WHERE accountId = :accountId
      AND operationId = :operationId
      AND stage = :expectedStage
    """
)
suspend fun advance(
    accountId: String,
    operationId: String,
    expectedStage: String,
    nextStage: String
): Int

@Query(
    """
    UPDATE account_deletion_plans
    SET lastError = :safeError
    WHERE accountId = :accountId
      AND operationId = :operationId
    """
)
suspend fun recordError(
    accountId: String,
    operationId: String,
    safeError: String
): Int
```

`operationId` ngăn một deletion job cũ cập nhật plan mới có cùng accountId. Khi sửa tên stage, phải migration trạng thái bền vững hoặc có kế hoạch tương thích để tiếp tục sau upgrade.

### 20.3. Interface cho các vùng xóa

```kotlin
interface AccountDeletionSteps {

    // Gate đã được ghi trước khi gọi method này.
    suspend fun pauseAndCancelWork(accountId: String)

    suspend fun clearOwnedFilesAndCaches(
        accountId: String,
        directoryKey: String
    )

    suspend fun clearSettingsAndCredentials(
        accountId: String,
        directoryKey: String
    )

    suspend fun verifyOwnedResiduals(
        accountId: String,
        directoryKey: String
    ): DeletionVerification
}

data class DeletionVerification(
    val passed: Boolean,
    val remainingNotes: Int,
    val remainingOutbox: Int,
    val remainingFiles: Int,
    val preferencesPresent: Boolean,
    val credentialPresent: Boolean,
    val cacheCleaned: Boolean,
    val details: String
)
```

`clearOwnedFilesAndCaches` không được coi hoàn tất nếu image/HTTP cache thuộc scope còn chưa được kiểm tra. Nếu một thư viện không cho xóa cache A chính xác, bước này phải nêu phương án global eviction hoặc báo **không thể xác minh đầy đủ** theo phạm vi đã công bố.

### 20.4. Lưu trạng thái trước và sau mỗi bước

```kotlin
class AccountDeletionOrchestrator(
    private val db: NotesDatabase,
    private val steps: AccountDeletionSteps
) {

    suspend fun resume(
        accountId: String,
        operationId: String
    ) {
        repeat(12) {
            val plan = db.deletionDao().find(
                accountId
            ) ?: error("Không có deletion plan")

            check(plan.operationId == operationId) {
                "Deletion operation đã bị thay thế"
            }

            when (plan.stage) {
                "MARKED" -> {
                    steps.pauseAndCancelWork(accountId)
                    checkpoint(
                        plan, "WORK_PAUSED"
                    )
                }

                "WORK_PAUSED" -> {
                    steps.clearOwnedFilesAndCaches(
                        accountId,
                        plan.directoryKey
                    )
                    checkpoint(
                        plan, "FILES_CLEARED"
                    )
                }

                "FILES_CLEARED" -> {
                    steps.clearSettingsAndCredentials(
                        accountId,
                        plan.directoryKey
                    )
                    checkpoint(
                        plan, "PREFERENCES_CLEARED"
                    )
                }

                "PREFERENCES_CLEARED" -> {
                    purgeAccountRows(
                        db,
                        accountId
                    )
                    checkpoint(
                        plan, "ROOM_CLEARED"
                    )
                }

                "ROOM_CLEARED" -> {
                    checkpoint(
                        plan, "VERIFYING"
                    )
                }

                "VERIFYING" -> {
                    val result =
                        steps.verifyOwnedResiduals(
                            accountId,
                            plan.directoryKey
                        )

                    check(result.passed) {
                        "Còn dữ liệu trong phạm vi xóa"
                    }
                    checkpoint(
                        plan, "COMPLETED"
                    )
                }

                "COMPLETED" -> return

                else -> error(
                    "Stage chưa được hỗ trợ: " +
                        plan.stage
                )
            }
        }

        error(
            "Quy trình chưa hoàn thành trong " +
                "ngân sách bước hiện tại"
        )
    }

    private suspend fun checkpoint(
        plan: AccountDeletionPlanEntity,
        nextStage: String
    ) {
        val changed = db.deletionDao().advance(
            accountId = plan.accountId,
            operationId = plan.operationId,
            expectedStage = plan.stage,
            nextStage = nextStage
        )
        check(changed == 1) {
            "Stage đã thay đổi ngoài dự kiến"
        }
    }
}
```

**Đây là khung điều phối dễ kiểm thử, không phải một transaction đa tài nguyên.** Với WorkManager thực tế, `resume` có thể bị cancel. Một lớp gọi bên ngoài cần bắt lỗi nghiệp vụ/I/O phù hợp, ghi `lastError` **đã loại thông tin nhạy cảm**, lên lịch retry có điều kiện và **không** xóa deletion plan hoặc đổi thành COMPLETED khi lỗi. Không bắt rồi nuốt `CancellationException`. `repeat(12)` chỉ là ngân sách chống vòng lặp, không phải backoff hay một hẹn giờ.

### 20.5. Một điểm tinh tế: xóa Room trước hay xóa file trước?

Không có một thứ tự **duy nhất đúng** cho mọi schema. Ở ví dụ này:

1. Plan giữ `directoryKey`.
2. File/cache được xóa khi account đã bị gate.
3. Preference/credential được xóa.
4. Room rows bị xóa, plan vẫn còn.
5. Verify rồi mark complete.

Nếu DB của bạn là **nguồn duy nhất liệt kê từng file**, hãy lưu **danh mục file cần xóa vào deletion plan** hoặc thu thập nó an toàn trước khi xóa bảng metadata. Nếu từng attachment được chia sẻ giữa A/B, không được xóa physical file chỉ vì một row A tham chiếu nó; cần reference accounting hoặc phân vùng riêng.

### 20.6. Lỗi ở bước nào thì làm gì?

| Lỗi | Cách xử lý |
| --- | --- |
| File A đã bị xóa ở lần trước | Chấp nhận idempotent, tiếp tục |
| File A không xóa được vì permission/I/O | Giữ plan, ghi lỗi, retry sau khi điều kiện phù hợp |
| DataStore edit lỗi | Không đánh dấu preferences cleared |
| WorkManager cancel mất kết nối scheduler/không xác minh được | Giữ gate và plan; kiểm tra/retry an toàn |
| Room transaction xóa thất bại | Rollback Room, plan vẫn chờ; file đã xóa không được khôi phục |
| Image cache không có API scoped eviction | Chọn global eviction có kiểm soát hoặc báo residual |
| Credential A đã bị xóa | Step idempotent có thể xem là hoàn tất |
| Verify còn 1 outbox A | Không mark COMPLETED, tìm writer/SQL bị thiếu |
| App bị kill giữa các bước | Khôi phục từ deletion plan, chạy lại bước chưa checkpoint |
| Đăng nhập lại A quá sớm | Chặn tạo generation mới khi old plan chưa hoàn tất |

## 21. Kiểm chứng kết quả: không chỉ đọc một biến isDeleted

### 21.1. Các điều kiện kiểm tra quan trọng

Đối với account A:

- Room `notesDao.countForAccount(A) == 0`.
- Room `outboxDao.countForAccount(A) == 0`.
- Các bảng remote keys, feed membership, search index, attachment metadata khác trong thực tế cũng không còn row A.
- Private account directory A không còn.
- Account cache directory A không còn.
- Các cache library scoped A đã được evict hoặc dùng phương án global rõ ràng.
- DataStore/SharedPreferences key A không còn.
- Credential/token A bị xóa hoặc vô hiệu hóa local.
- Không có Worker/scheduler path nào được phép tiếp tục **bắt đầu** request A mới.
- Notification/widget/deep link cũ không hiển thị dữ liệu A.
- B vẫn có data/credential/worker như trước, trừ cache dùng chung bị evict có chủ đích.

### 21.2. Phân biệt thành công trong phạm vi và không thể kiểm chứng

Một kết quả nên nói rõ:

```text
Local deletion A:
  roomRowsCleared       = true
  privateFilesCleared   = true
  preferencesCleared    = true
  localCredentialGone   = true
  scopedCacheEvicted    = true
  workNewRequestsBlocked= true
  verificationPassed    = true

Không được xác nhận chỉ bằng thao tác local:
  serverDataErased
  allRemoteRequestsRolledBack
  cloudBackupCopiesErased
  externalExportsErased
  forensicBytesUnrecoverable
```

Trong báo cáo cho người dùng, tránh câu tuyệt đối **“Đã xóa mọi dữ liệu A ở mọi nơi”** khi thao tác chỉ kiểm soát dữ liệu trong ứng dụng trên thiết bị.

### 21.3. Tại sao giữ deletion plan sau COMPLETED?

Một tombstone/record `COMPLETED` có thể giúp:

- Ngăn bản backup cũ hoặc worker trễ “hồi sinh” store A ngay sau xóa;
- Phát hiện yêu cầu cũ lặp lại và trả kết quả idempotent;
- Cung cấp audit **không chứa dữ liệu riêng tư** về phạm vi/xuất kết quả;
- Bảo đảm một operation cũ không xóa thế hệ dữ liệu mới.

Tuy nhiên, deletion plan cũng là metadata về một tài khoản; phải có **retention tối thiểu**, ẩn/giảm account identifiers và chính sách dọn metadata phù hợp. Không lưu raw payload/notes trong journal để “điều tra” sau khi người dùng yêu cầu xóa.

## 22. ViewModel và StateFlow: hiển thị tiến trình xóa trung thực

Không nên dùng một `Boolean isDeleted` duy nhất. Có thể có trạng thái **đang chờ xác nhận pending**, **đang dọn**, **không thể hoàn thành** và **hoàn tất trong phạm vi local**.

### 22.1. UI state

```kotlin
sealed interface LocalDeletionUiState {
    data object Loading : LocalDeletionUiState

    data class Review(
        val accountId: String,
        val pendingMutationCount: Int,
        val attachmentCount: Int
    ) : LocalDeletionUiState

    data class Running(
        val accountId: String,
        val stage: String
    ) : LocalDeletionUiState

    data class NeedsAttention(
        val accountId: String,
        val safeReason: String
    ) : LocalDeletionUiState

    data class Completed(
        val accountId: String,
        val summary: String
    ) : LocalDeletionUiState
}
```

### 22.2. Repository interface

```kotlin
import kotlinx.coroutines.flow.Flow

interface LocalAccountDeletionUseCase {
    fun observeState(
        accountId: String
    ): Flow<LocalDeletionUiState>

    suspend fun requestDeletion(
        accountId: String,
        confirmDiscardPending: Boolean
    )
}
```

Implementation phải đọc **Room plan và dữ liệu thuộc account**, kết hợp dữ liệu kiểm kê file/cache từ tầng phù hợp. `requestDeletion` là hành động có hậu quả và phải kiểm tra quyền người dùng; không tin accountId do view bất kỳ gởi vào mà không xác thực.

### 22.3. ViewModel

```kotlin
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.flow.SharingStarted
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.stateIn
import kotlinx.coroutines.launch

class AccountDeletionViewModel(
    private val accountId: String,
    private val useCase: LocalAccountDeletionUseCase
) : ViewModel() {

    val uiState: StateFlow<LocalDeletionUiState> =
        useCase.observeState(accountId)
            .stateIn(
                scope = viewModelScope,
                started = SharingStarted.WhileSubscribed(
                    5_000
                ),
                initialValue = LocalDeletionUiState.Loading
            )

    fun confirmDelete(
        discardPending: Boolean
    ) {
        viewModelScope.launch {
            useCase.requestDeletion(
                accountId = accountId,
                confirmDiscardPending =
                    discardPending
            )
        }
    }
}
```

**Lưu ý:** User có thể đóng màn trong lúc xóa, nhưng quy trình không được phụ thuộc vào việc ViewModel còn sống. UseCase phải **persist plan** và giao việc cho cơ chế bền vững (ví dụ WorkManager/cơ chế phục hồi) sau khi xác nhận. Một `viewModelScope.launch` gọi trực tiếp file deletion dài mà không có plan/recovery là chưa đủ.

## 23. Jetpack Compose: hộp thoại xác nhận đúng hậu quả

### 23.1. Hộp thoại phân biệt outbox chưa ACK

```kotlin
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.Checkbox
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue

@Composable
fun ConfirmLocalDeletionDialog(
    pendingCount: Int,
    onDismiss: () -> Unit,
    onConfirm: (discardPending: Boolean) -> Unit
) {
    var discardPending by rememberSaveable {
        mutableStateOf(false)
    }

    AlertDialog(
        onDismissRequest = onDismiss,
        title = {
            Text("Xóa dữ liệu tài khoản khỏi thiết bị?")
        },
        text = {
            Column {
                Text(
                    "Thao tác này xóa dữ liệu cục bộ " +
                        "do ứng dụng quản lý; không " +
                        "xóa dữ liệu trên server."
                )

                if (pendingCount > 0) {
                    Text(
                        "Có " + pendingCount +
                            " thay đổi chưa xác nhận " +
                            "từ server."
                    )
                    Row {
                        Checkbox(
                            checked = discardPending,
                            onCheckedChange = {
                                discardPending = it
                            }
                        )
                        Text(
                            "Tôi hiểu có thể mất " +
                                "thay đổi chưa đồng bộ."
                        )
                    }
                }
            }
        },
        confirmButton = {
            TextButton(
                enabled = pendingCount == 0 ||
                    discardPending,
                onClick = {
                    onConfirm(discardPending)
                }
            ) {
                Text("Xóa dữ liệu trên thiết bị")
            }
        },
        dismissButton = {
            TextButton(onClick = onDismiss) {
                Text("Giữ dữ liệu")
            }
        }
    )
}
```

Hộp thoại này minh họa **nhận xác nhận rõ**. Trong sản phẩm thật cần thêm lựa chọn “Đồng bộ trước”, “Xuất bản sao” hoặc “Giữ để đăng nhập lại” nếu phù hợp, dùng string resources, kiểm tra Accessibility/TalkBack, vùng nhấn và diễn giải chính xác loại dữ liệu bị mất. Đừng gọi `deleteAccountData` ngay khi Composable được render.

### 23.2. Màn Running và NeedsAttention

UI có thể hiển thị các checkpoint:

```text
Đang dừng tác vụ của tài khoản...
Đang dọn tệp và cache...
Đang dọn tùy chọn/credential...
Đang xóa dữ liệu Room...
Đang xác minh...
```

Nếu bước xóa file bị lỗi I/O, đừng chuyển thẳng sang trạng thái “Đã xóa thành công”. Hiển thị lý do đã biên tập an toàn và thao tác **Thử tiếp tục**, nhưng bảo đảm process death có đường phục hồi độc lập UI.

### 23.3. Guard khi chuyển A → B

Nếu UI chính của ứng dụng đã chuyển sang B, các giá trị `StateFlow` cũ của A có thể tồn tại trong bộ nhớ vài frame. Trước khi render note, image thumbnail hoặc danh sách từ Room, cần đối chiếu `content.accountId` với `activeSession.accountId`.

Người dùng không được thấy lại nội dung A trong màn B chỉ vì tài khoản A đang ở bước “FILES_CLEARED” nhưng ViewModel cũ vẫn cache một list.

## 24. Không để deletion job của A chạy như một WorkRequest bình thường của A

Một lưu ý quan trọng: **tác vụ xóa local** và **tác vụ sync outbox** là hai loại công việc khác nhau.

### 24.1. Phân tách work names

```text
notes-sync-A         -> gửi outbox A, bị gate khi DELETING
notes-delete-local-A -> cleanup local A, được phép chạy khi DELETING

notes-sync-B         -> gửi outbox B, bình thường
notes-delete-local-B -> không có (nếu B chưa yêu cầu)
```

Nếu code quản lý WorkManager hủy **mọi work có tag account-A**, nó có thể hủy cả deletion job A do chính mình tạo. Hãy phân biệt loại work/unique name và không dùng một `cancelAllWork()` toàn cục.

### 24.2. Deletion worker phải idempotent

Một `CoroutineWorker` xóa dữ liệu local có thể:

- Nhận `operationId` và account route tối thiểu;
- Tìm plan `MARKED`/chưa hoàn tất trong Room;
- Gọi `AccountDeletionOrchestrator.resume(...)`;
- Đảm bảo gate A còn hiệu lực;
- Trả retry cho lỗi có thể phục hồi, giữ plan cho lần sau;
- Không mở lại quyền sync A chỉ vì deletion worker thất bại.

Nhưng nếu Room DB chứa plan cũng bị xóa nguyên file ở một bước, deletion worker có thể mất journal. Với kiến trúc **DB chung nhiều account** như bài này, chỉ xóa row A, giữ plan trong DB chung. Với **mỗi account một DB riêng**, journal phải nằm ở một kho bền vững bên ngoài DB sắp bị xóa, ví dụ một control database của app.

### 24.3. WorkManager không cam kết chạy ngay

Nếu ứng dụng muốn xóa dữ liệu khi người dùng đang xem UI, có thể bắt đầu cleanup được điều phối ngay với coroutine quản lý đúng lifecycle, đồng thời persist plan và có Worker để recover sau khi app bị dừng. Nhưng việc hiển thị một spinner chưa chứng minh thao tác xóa đã hoàn tất; UI phải quan sát trạng thái plan.

Nếu cleanup là công việc nền bền vững, WorkManager phù hợp theo chính sách hệ thống, nhưng vẫn có constraints, thời gian chạy và khả năng stop. Không tự cam kết thời điểm hoàn tất cụ thể khi phụ thuộc scheduling/thiết bị.


## 25. Kiểm thử Room: xóa A nhưng giữ nguyên B

Không nên chỉ test bằng `MutableList` vì điều đó không kiểm tra SQL, composite keys và transaction thật. Dùng **Room in-memory** trong Android instrumentation tests để xác nhận điều kiện `WHERE accountId`.

### 25.1. Bổ sung các method tạo fixture

Trong đúng interface `OutboxDao` ở phần 9, thêm:

```kotlin
@Insert
suspend fun insert(row: OutboxEntity)
```

Trong đúng interface `AccountStorageDao`, thêm:

```kotlin
@Upsert
suspend fun upsert(row: AccountStorageEntity)
```

Hai method này phục vụ cả việc tạo dữ liệu account và test. Đặt vào đúng DAO đã khai báo, **không tạo interface trùng tên**.

### 25.2. Database in-memory và fixture A/B

```kotlin
import android.content.Context
import androidx.room.Room
import androidx.test.core.app.ApplicationProvider
import androidx.test.ext.junit.runners.AndroidJUnit4
import kotlinx.coroutines.test.runTest
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test
import org.junit.runner.RunWith

@RunWith(AndroidJUnit4::class)
class AccountDeletionRoomTest {

    private lateinit var db: NotesDatabase

    private val keyA =
        "acct_11111111111111111111111111111111"
    private val keyB =
        "acct_22222222222222222222222222222222"

    @Before
    fun setUp() {
        val context =
            ApplicationProvider.getApplicationContext<Context>()

        db = Room.inMemoryDatabaseBuilder(
            context,
            NotesDatabase::class.java
        ).build()
    }

    @After
    fun tearDown() {
        db.close()
    }

    private suspend fun seedAccount(
        accountId: String,
        directoryKey: String
    ) {
        db.accountStorageDao().upsert(
            AccountStorageEntity(
                accountId,
                directoryKey
            )
        )

        db.notesDao().upsert(
            LocalNoteEntity(
                accountId = accountId,
                noteId = "N01",
                title = "Ghi chú " + accountId,
                body = "Nội dung " + accountId,
                dirty = true,
                deletedLocally = false
            )
        )

        db.outboxDao().insert(
            OutboxEntity(
                accountId = accountId,
                noteId = "N01",
                sequence = 1L,
                mutationId = accountId + "-m1",
                kind = "UPDATE",
                payloadJson = "{}",
                state = "PENDING"
            )
        )
    }

    // Thêm các @Test bên dưới vào class này.
}
```

### 25.3. Test xóa row A có scope

```kotlin
@Test
fun purgeAccountARowsDoesNotDeleteB() = runTest {
    seedAccount("A", keyA)
    seedAccount("B", keyB)

    db.deletionDao().upsert(
        AccountDeletionPlanEntity(
            accountId = "A",
            directoryKey = keyA,
            operationId = "delete-A-1",
            stage = "MARKED",
            pendingDiscardConfirmed = true,
            requestedAtMillis = 1_000L
        )
    )

    val removed = purgeAccountRows(db, "A")

    assertEquals(1, removed.notesRemoved)
    assertEquals(1, removed.outboxRemoved)
    assertEquals(1, removed.storageRegistryRemoved)

    assertEquals(
        0, db.notesDao().countForAccount("A")
    )
    assertEquals(
        0, db.outboxDao().countForAccount("A")
    )

    assertEquals(
        1, db.notesDao().countForAccount("B")
    )
    assertEquals(
        1, db.outboxDao().countForAccount("B")
    )

    assertNotNull(
        db.accountStorageDao().find("B")
    )

    // Plan A còn để verification/recovery.
    assertNotNull(
        db.deletionDao().find("A")
    )
}
```

Nếu câu `DELETE` bỏ điều kiện account hoặc một trigger vô tình cascade sang B, test trên có thể phát hiện.

### 25.4. Test không tự hủy pending khi thiếu xác nhận

```kotlin
@Test
fun pendingMutationNeedsExplicitDiscardChoice() =
    runTest {
        seedAccount("A", keyA)

        val repository = AccountDeletionRepository(
            db,
            nowMillis = { 1_000L },
            newOperationId = { "delete-A-1" }
        )

        var rejected = false
        try {
            repository.beginLocalDeletion(
                DeletionRequest(
                    accountId = "A",
                    userConfirmedPendingDiscard = false
                )
            )
        } catch (expected: IllegalStateException) {
            rejected = true
        }

        assertTrue(rejected)
        assertNull(db.deletionDao().find("A"))

        assertEquals(
            1, db.outboxDao().countForAccount("A")
        )
        assertEquals(
            1, db.notesDao().countForAccount("A")
        )
    }
```

**Quan trọng:** Đây là rule trong bài học; một sản phẩm có chính sách xóa bắt buộc khác cần thay UX/quyền tương ứng, không dùng test này để kết luận mọi tình huống pháp lý đều phải trì hoãn xóa.

## 26. Kiểm thử giới hạn file và cache

### 26.1. Test thư mục A được xóa, B còn nguyên

Một instrumentation test chạy trên Android **API 26+**:

```kotlin
import android.content.Context
import androidx.test.core.app.ApplicationProvider
import java.io.File
import java.util.UUID
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

@Test
fun deleteOnlyAccountDirectory() {
    val context =
        ApplicationProvider.getApplicationContext<Context>()

    val testRoot = File(
        context.cacheDir,
        "account-delete-test-" +
            UUID.randomUUID().toString()
    )

    val keyA =
        "acct_11111111111111111111111111111111"
    val keyB =
        "acct_22222222222222222222222222222222"

    val dirA = File(testRoot, keyA)
    val dirB = File(testRoot, keyB)

    try {
        assertTrue(dirA.mkdirs())
        assertTrue(dirB.mkdirs())

        File(dirA, "image-a.jpg").writeText(
            "demo A"
        )
        File(dirB, "image-b.jpg").writeText(
            "demo B"
        )

        deleteAccountDirectory(testRoot, keyA)

        assertFalse(dirA.exists())
        assertTrue(
            File(dirB, "image-b.jpg").exists()
        )
    } finally {
        // Chỉ xóa root độc lập được chính test tạo.
        testRoot.deleteRecursively()
    }
}
```

`testRoot.deleteRecursively()` ở `finally` chỉ là teardown của test, với **root test ngẫu nhiên do test tạo**. Không sao chép dòng này để xóa `context.filesDir` hoặc `context.cacheDir` chung trong sản phẩm.

### 26.2. Test đường dẫn không hợp lệ

```kotlin
@Test
fun rejectsUntrustedFolderKey() {
    val context =
        ApplicationProvider.getApplicationContext<Context>()

    val root = File(
        context.cacheDir,
        "account-cache"
    )

    val badKeys = listOf(
        "../outside",
        "..",
        "/",
        "A/N01",
        "acct_123",
        ""
    )

    for (bad in badKeys) {
        var rejected = false
        try {
            accountChildPath(root, bad)
        } catch (expected: IllegalArgumentException) {
            rejected = true
        }

        assertTrue(
            "Expected rejection of invalid key",
            rejected
        )
    }
}
```

Test này kiểm tra whitelist `acct_[a-f0-9]{32}`. Trong sản phẩm có nhiều process hoặc dữ liệu file không đáng tin, cần test thêm symlink và đường dẫn bị thay giữa lúc cleanup; `Files.walkFileTree` không follow links theo mặc định, nhưng **không** hứa an toàn trước một process có đặc quyền thay đổi root đồng thời.

### 26.3. Test file xóa rồi thì chạy lại vẫn ổn

```kotlin
@Test
fun deletingAlreadyAbsentAccountDirectoryIsIdempotent() {
    val context =
        ApplicationProvider.getApplicationContext<Context>()

    val root = File(
        context.cacheDir,
        "nonexistent-account-data-test"
    )

    val key =
        "acct_33333333333333333333333333333333"

    deleteAccountDirectory(root, key)
    deleteAccountDirectory(root, key)

    assertFalse(
        File(root, key).exists()
    )
}
```

Đây là tính chất cần cho recovery: app có thể bị kill sau khi file đã bị xóa nhưng trước khi lưu checkpoint FILES_CLEARED; lượt sau xóa lại phải an toàn.

## 27. Kiểm thử crash recovery và idempotent checkpoints

Một bài toán cần test là **xóa file thành công nhưng lỗi trước khi xóa Room**, rồi app tiếp tục đúng từ checkpoint đã lưu.

### 27.1. Fake các bước xóa để điều khiển lỗi

```kotlin
class FakeDeletionSteps(
    private val db: NotesDatabase
) : AccountDeletionSteps {

    var pauseCalls = 0
    var fileCalls = 0
    var settingsCalls = 0
    var failFilesOnce = false

    var filesCleared = false
    var settingsCleared = false

    override suspend fun pauseAndCancelWork(
        accountId: String
    ) {
        // Ghi nhận rằng MARKED đã có trước khi
        // yêu cầu dừng/cancel WorkManager.
        check(
            db.deletionDao()
                .activeDeletionCount(accountId) == 1
        )
        pauseCalls++
    }

    override suspend fun clearOwnedFilesAndCaches(
        accountId: String,
        directoryKey: String
    ) {
        fileCalls++
        if (failFilesOnce) {
            failFilesOnce = false
            throw java.io.IOException(
                "Giả lập lỗi file"
            )
        }
        filesCleared = true
    }

    override suspend fun clearSettingsAndCredentials(
        accountId: String,
        directoryKey: String
    ) {
        settingsCalls++
        settingsCleared = true
    }

    override suspend fun verifyOwnedResiduals(
        accountId: String,
        directoryKey: String
    ): DeletionVerification {
        val notes = db.notesDao()
            .countForAccount(accountId)
        val commands = db.outboxDao()
            .countForAccount(accountId)

        return DeletionVerification(
            passed = filesCleared &&
                settingsCleared &&
                notes == 0 &&
                commands == 0,
            remainingNotes = notes,
            remainingOutbox = commands,
            remainingFiles =
                if (filesCleared) 0 else 1,
            preferencesPresent = !settingsCleared,
            credentialPresent = !settingsCleared,
            cacheCleaned = filesCleared,
            details = "Fake verification"
        )
    }
}
```

### 27.2. Test failure rồi resume

```kotlin
@Test
fun recoveryContinuesAfterFileError() = runTest {
    seedAccount(
        "A",
        "acct_11111111111111111111111111111111"
    )

    val repo = AccountDeletionRepository(
        db,
        nowMillis = { 1_000L },
        newOperationId = { "delete-A-1" }
    )
    val operation = repo.beginLocalDeletion(
        DeletionRequest(
            accountId = "A",
            userConfirmedPendingDiscard = true
        )
    )

    val steps = FakeDeletionSteps(db).apply {
        failFilesOnce = true
    }

    val orchestrator =
        AccountDeletionOrchestrator(db, steps)

    var failed = false
    try {
        orchestrator.resume("A", operation)
    } catch (expected: java.io.IOException) {
        failed = true
    }

    assertTrue(failed)
    assertEquals(
        "WORK_PAUSED",
        db.deletionDao().find("A")?.stage
    )

    // App được đánh thức lại sau khi I/O phục hồi.
    orchestrator.resume("A", operation)

    assertEquals(
        "COMPLETED",
        db.deletionDao().find("A")?.stage
    )
    assertEquals(
        0, db.notesDao().countForAccount("A")
    )
    assertEquals(
        0, db.outboxDao().countForAccount("A")
    )
    assertEquals(1, steps.pauseCalls)
    assertEquals(2, steps.fileCalls)
    assertEquals(1, steps.settingsCalls)
}
```

Test này chứng minh state machine **có thể chạy lại sau lỗi** với các fake steps. Nó **chưa** chứng minh file thật, cache thật, credential thật hoặc WorkManager cancel đã được xử lý đúng; chúng cần integration tests với implementations thật.

### 27.3. File-backed Room test cho process recreation

Room in-memory chỉ kiểm tra transaction trong một phiên test. Để chứng minh deletion plan vẫn tồn tại qua việc đóng và mở lại DB:

1. Tạo một **database file test độc lập**.
2. Enqueue dữ liệu A và ghi plan `MARKED`.
3. Đóng Room instance.
4. Tạo Room instance mới trỏ tới **cùng file**.
5. Xác nhận plan, `operationId`, `directoryKey` còn nguyên.
6. Tiếp tục `resume(...)` và xác minh B không đổi.
7. Dọn database test file và các sidecars theo test isolation.

Với app đa process, cần kiểm thử coordination liên process riêng; một `Mutex` trong process không bảo vệ worker ở process khác.

## 28. Kiểm thử lệnh chờ và tác vụ đã IN_FLIGHT

### 28.1. PENDING chưa từng gửi

Nếu A có `a-m-101` PENDING và người dùng **xác nhận từ bỏ thay đổi chưa sync**:

- Gate A được persist trước;
- Worker A không được claim/gửi mới;
- Xóa row outbox A trong bước Room cleanup;
- UI cần nói rằng các sửa đổi có thể không được đưa lên server;
- B không bị ảnh hưởng.

Nếu người dùng **chưa xác nhận từ bỏ**, không đi vào bước xóa pending như quy trình chính.

### 28.2. IN_FLIGHT đã gửi trước gate

Giả sử A có `a-m-102` IN_FLIGHT, request UPDATE đã được server nhận, rồi người dùng yêu cầu xóa A local. Kể cả khi `cancelUniqueWork(A)` thành công ở client, kết quả server có thể:

- Chưa nhận request;
- Đã nhận nhưng chưa commit;
- Đã commit mà ACK thất lạc;
- Đã commit và ACK về sau.

**Không thể suy kết quả từ việc app đã xóa file/Room.** Nếu sản phẩm cần biết server có xử lý thay đổi hay không, phải đối soát server trước/quanh quy trình; nếu sản phẩm cho phép từ bỏ theo xác nhận, phải nêu rằng local purge không đảo ngược side effect đã xảy ra.

### 28.3. UNCERTAIN không tự biến thành ACK

Một row `UNCERTAIN` nghĩa client chưa có bằng chứng đáng tin về kết quả. Nó không được tự tính là “đã sync” hoặc “chắc chắn chưa sync”. Nếu mục tiêu là **giữ dữ liệu để sync sau**, cần tiếp tục giữ mutation; nếu mục tiêu là **xóa local theo yêu cầu có xác nhận**, việc loại bỏ local record là quyết định có hậu quả, không phải xác nhận từ server.

### 28.4. Test WorkManager cancellation theo phạm vi

Một integration test nên:

- Seed work `notes-sync-A` và `notes-sync-B`.
- Persist plan `MARKED` cho A.
- Gọi logic pause/cancel A.
- Xác nhận work A bị ngăn bắt đầu thêm request mới theo gate.
- Xác nhận work B còn được phép hoạt động.
- Giả lập HTTP A đã gửi trước cancel và đảm bảo hệ thống không báo “remote rolled back”.
- Xác nhận deletion worker A **không** bị cancel bởi lệnh hủy sync work A.

Đừng chỉ assert `WorkInfo.State.CANCELLED` rồi coi đồng bộ server đã được đảo ngược.

## 29. Ma trận nghiệm thu theo phạm vi dữ liệu

| Mã | Tình huống | Kết quả mong đợi |
| --- | --- | --- |
| DP01 | User chỉ chuyển A → B | Không xóa outbox A tự động |
| DP02 | User chỉ logout A | Làm theo logout policy, không suy đã xóa server |
| DP03 | A có pending, không xác nhận discard | Không xóa outbox A |
| DP04 | A có pending, xác nhận discard | Tạo plan rồi xóa theo scope |
| DP05 | A và B cùng noteId N01 | Xóa A không xóa B |
| DP06 | Room notes A/B | A=0 row sau purge, B giữ nguyên |
| DP07 | Room outbox A/B | A=0 row sau purge, B giữ nguyên |
| DP08 | Remote keys/feed/FTS có account scope | Không còn orphan A |
| DP09 | A có 2 file, B có 1 file | Xóa 2 file A; B file còn |
| DP10 | directoryKey chứa ../ | Từ chối trước khi xóa |
| DP11 | Symlink trong thư mục A | Không follow ra ngoài |
| DP12 | File A đã xóa ở lượt trước | Retry không lỗi do “file không tồn tại” |
| DP13 | File permission/I/O lỗi | Giữ plan chưa completed |
| DP14 | DataStore A/B cùng file | Xóa key A, giữ key B |
| DP15 | SharedPreferences legacy | Không còn key account A |
| DP16 | Token/Keystore alias A/B | Chỉ token/alias A bị dọn |
| DP17 | Cache ảnh A dùng chung | Scoped/global eviction đúng policy, không lộ A |
| DP18 | Cache trong RAM còn bitmap A | UI B không hiển thị A, cache memory được xử lý |
| DP19 | Notification/widget A | Không còn preview A trong UI hệ thống |
| DP20 | Work sync A đang chạy | Chặn request A mới, hiểu in-flight remote |
| DP21 | Work sync B đang chạy | Không hủy nhầm B |
| DP22 | Deletion work A | Không bị hủy cùng sync A |
| DP23 | App crash sau xóa file trước xóa Room | Resume từ journal, không mất dấu |
| DP24 | App crash sau xóa Room trước verify | Resume, verify rồi mới COMPLETE |
| DP25 | A đăng nhập lại trước cleanup xong | Bị gate/generation bảo vệ |
| DP26 | DB query A=0 nhưng file A còn | Không báo COMPLETED |
| DP27 | Tất cả local managed stores đạt | Báo local completion đúng phạm vi |
| DP28 | Server còn dữ liệu A | Không tuyên bố server đã bị xóa |
| DP29 | Backup cũ chứa A | Có chính sách restore/backup, không hứa đã xóa backup |
| DP30 | SQLite WAL vẫn có byte cũ | Không quảng bá forensic secure erase |
| DP31 | Editor A callback sau gate | Không enqueue local mutation A mới |
| DP32 | Fake deletion operation cũ chạy sau new generation | Không xóa nhầm dữ liệu generation mới |
| DP33 | WorkManager retry bị hạn chế/Doze | Plan vẫn bền vững, không phụ thuộc UI |
| DP34 | Test thiết bị font lớn/TalkBack | Màn xác nhận dễ hiểu, thao tác có thể hủy trước khi bắt đầu |

**Đạt** không chỉ là “UI không còn ghi chú A”. Một bài kiểm tra tốt phải xác minh **row, file, cache, prefs, credential, work gate và B isolation**; đồng thời nêu những nơi không nằm trong phạm vi local.

## 30. Bài thực hành: xóa dữ liệu A có cache, tệp và hai lệnh chờ

### 30.1. Dữ kiện chung

Ứng dụng Notes Offline có hai tài khoản A và B. Trạng thái trước yêu cầu:

| Kho | Tài khoản A | Tài khoản B |
| --- | --- | --- |
| `local_notes` | N01 “Kotlin”, N02 “Room” | N01 “Compose” |
| `note_outbox` | a-m-101 UPDATE N01 PENDING; a-m-102 DELETE N02 PENDING | b-m-201 UPDATE N01 PENDING |
| Private attachments | a-photo-1.jpg, a-voice-2.m4a | b-photo-1.jpg |
| Account cache | 1 thumbnail A | 1 thumbnail B |
| DataStore | A.theme=dark; A.fontScale=1.3 | B.theme=light |
| Credentials | token-A | token-B |
| WorkManager | notes-sync-A | notes-sync-B |

Giả định:

- A và B có **directoryKey khác nhau**, đều hợp lệ theo pattern `acct_[a-f0-9]{32}`.
- Một database Room chung lưu A/B và deletion plan.
- Tất cả file ví dụ thuộc **private app storage** và cache riêng theo account; không có file được chia sẻ giữa A/B.
- Có thể có bản sao trên server/backup, **ngoài phạm vi local** của tác vụ xóa.
- Server xác thực từng tài khoản đúng quyền.
- Các tình huống **A, B, C, D là độc lập**, không cộng dồn kết quả giữa chúng.

### 30.2. Tình huống A — xác nhận loại bỏ pending rồi xóa local

1. Người dùng chọn “Xóa dữ liệu A khỏi thiết bị”.
2. Ứng dụng đếm thấy **2 mutation của A chưa ACK** và hiển thị cảnh báo.
3. Người dùng xác nhận **loại bỏ thay đổi chưa đồng bộ**; app ghi plan A `MARKED`.
4. Gate A chặn enqueue/HTTP mới, WorkManager sync A bị pause/cancel theo policy.
5. App xóa 2 private files A, 1 thumbnail A, key DataStore A và token A.
6. Room transaction xóa `local_notes` A, `note_outbox` A và registry A, **giữ deletion plan**.
7. Verifier kiểm tra dữ liệu A thuộc scope bằng 0 và B còn nguyên.
8. Plan A được đánh dấu `COMPLETED`.

### 30.3. Tình huống B — chưa xác nhận bỏ thay đổi offline

Bắt đầu lại từ dữ kiện 30.1:

1. Người dùng chỉ chọn “Đăng xuất A”.
2. Ứng dụng thấy 2 mutation A chưa ACK.
3. Không có xác nhận xóa bỏ pending và không có yêu cầu xóa local đã được xác thực.

### 30.4. Tình huống C — crash giữa xóa tệp và Room

Bắt đầu lại từ dữ kiện 30.1; người dùng đã xác nhận loại bỏ pending:

1. Deletion plan A đã `MARKED`.
2. Worker đã dừng/khóa tác vụ sync A; checkpoint `WORK_PAUSED`.
3. Hai file A và một cache thumbnail A đã xóa thành công.
4. App bị kill **trước khi ghi checkpoint FILES_CLEARED**.
5. App khởi động lại và khôi phục operationId cùng directoryKey A từ plan.
6. Deletion worker chạy lại bước xóa file rồi tiếp tục DataStore/Room/verify.

### 30.5. Tình huống D — request A đã gửi trước khi xóa

Bắt đầu lại từ dữ kiện 30.1, nhưng trước khi user xác nhận xóa:

1. WorkManager A đã gửi `a-m-101 UPDATE` tới server.
2. Client chưa nhận ACK, row đang IN_FLIGHT.
3. User xác nhận xóa dữ liệu A local và chấp nhận giới hạn đối với request đã gửi.
4. App ghi gate A và yêu cầu hủy Worker A.
5. Client không biết server đã commit hay chưa.

### 30.6. Câu hỏi

1. Tại sao không đủ để chỉ xóa `local_notes` A?
2. Ở tình huống A, cần đếm và cảnh báo những mutation nào trước khi xóa?
3. Vì sao phải persist `MARKED` trước khi cancel WorkManager?
4. Ở tình huống A, sau khi hoàn tất, số row notes/outbox A và B tương ứng là bao nhiêu?
5. File nào bị xóa và file nào phải còn?
6. Nếu cả A/B cùng dùng một Preferences DataStore, có được xóa toàn bộ file DataStore để xóa A không?
7. Khi xóa token A, có được xóa token B vì B đang foreground không?
8. Work `notes-sync-B` có được hủy khi xóa A không?
9. Có được ghi `COMPLETED` nếu Row A=0 nhưng thumbnail A vẫn nằm trong shared image cache chưa được xử lý không?
10. Ở tình huống B, việc chỉ logout A có đồng nghĩa được xóa 2 mutation A không?
11. Ở tình huống C, lần resume nên xử lý thế nào khi file A đã không tồn tại?
12. Vì sao deletion plan phải giữ `directoryKey` ngay cả sau khi xóa registry của A?
13. Ở tình huống D, WorkManager A bị cancel có chứng minh server chưa thực hiện UPDATE không?
14. Nếu người dùng yêu cầu **xóa account A trên server**, cần làm gì khác so với xóa local?
15. Nếu thư mục A chứa symbolic link tới thư mục B, hàm xóa phải bảo đảm điều gì?
16. Nếu B có cùng `noteId=N01`, SQL xóa A tối thiểu phải chứa điều kiện nào?
17. Liệt kê tối thiểu tám phép kiểm thử tự động cho Room, file, cache, WorkManager, UI và recovery.
18. Kể ba nơi mà app **không thể kết luận đã xóa** chỉ từ kết quả local.
19. Vì sao `RoomDatabase.withTransaction` không đủ để biến toàn bộ quy trình xóa thành nguyên tử?
20. Nếu A đăng nhập lại ngay sau khi xóa bắt đầu, cần rào chắn gì để dữ liệu A mới không bị cleanup cũ xóa?

### 30.7. Đáp án tự đối chiếu

<details>
<summary>Lời giải chi tiết cho bốn tình huống</summary>

**1.** Vì dữ liệu A còn trong outbox, file đính kèm, cache, DataStore, credential, WorkManager metadata và có thể những bảng khác như feed remote keys/FTS. Xóa mỗi notes không dọn hết scope.

**2.** `a-m-101 UPDATE N01` và `a-m-102 DELETE N02` là hai mutation A chưa ACK. Phải giải thích có thể mất thay đổi chưa được server xác nhận và chỉ tiếp tục nhánh discard sau xác nhận.

**3.** `MARKED` là gate bền vững. Nếu cancel Worker trước khi gate có hiệu lực, một đường scheduling khác có thể tạo thêm work A hoặc enqueue mutation mới. Gate phải được kiểm tra trong các ranh giới repository/worker phù hợp.

**4.** Sau A: `notes(A)=0`, `outbox(A)=0`; `notes(B)=1`, `outbox(B)=1`. Deletion plan A vẫn có thể được giữ ở stage COMPLETED như một tombstone tối thiểu.

**5.** Xóa `a-photo-1.jpg`, `a-voice-2.m4a` và thumbnail A. Giữ `b-photo-1.jpg` và thumbnail B theo giả định cache phân vùng riêng. Không xóa parent `account-data`/`account-cache` chứa B.

**6.** Không. Xóa các key có namespace A bằng `DataStore.edit`; xóa cả DataStore chung sẽ làm mất B và cấu hình app chung.

**7.** Không. Credential cần xóa là credential **thuộc A**, không phải `currentForegroundToken()`. Token B vẫn được giữ nếu sản phẩm không yêu cầu khác.

**8.** Không. Đang xóa A thì chỉ ngăn/hủy sync work A. Work B có thể tiếp tục. Không dùng `cancelAllWork()`.

**9.** Không. Cache A còn trong scope, nên không được xác nhận hoàn tất nếu chưa evict cache đúng policy hoặc có kết quả/giới hạn được trình bày rõ cho user.

**10.** Không. Logout và từ bỏ thay đổi chưa đồng bộ là hai quyết định khác nhau. Với tình huống B, giữ dữ liệu A theo logout policy phù hợp thay vì tự discard.

**11.** Xóa lại phải **idempotent**: file đã vắng mặt là kết quả hợp lệ, tiếp tục bước khác. Không coi crash là lý do tự khôi phục file A từ backup.

**12.** Vì registry A có thể đã bị xóa trong Room transaction, nhưng file cleanup/verify có thể cần chạy lại. Plan vẫn phải biết chính xác thư mục thuộc operation A và generation của nó.

**13.** Không. Server có thể đã nhận/commit request trước khi cancellation tới client. Xóa local không hoàn tác remote side effect.

**14.** Cần luồng xóa dữ liệu **phía server** được xác thực, kiểm tra quyền, theo dõi kết quả/ACK, xử lý thiết bị khác, backup/retention theo chính sách và thông báo tách biệt. Không thể suy từ `Room DELETE`.

**15.** Không được follow symbolic link vào B hoặc đường dẫn ngoài root. Chỉ xóa thư mục A và link (nếu có) theo cách không truy cập đích mà symlink trỏ tới.

**16.** Mọi query phải scoped `WHERE accountId = 'A'`; với row cụ thể, khóa `(accountId,noteId)` và với outbox là `(accountId,noteId,sequence)`.

**17.** Ví dụ: pending cần xác nhận; Room xóa A giữ B; outbox A giữ khi logout; file A xóa B còn; từ chối path traversal; symlink không được follow; DataStore key A xóa B còn; credential A xóa token B còn; cancel work A không cancel B; crash/resume checkpoint; UI không render A dưới B; verify còn cache A phải fail; server in-flight không bị coi rollback.

**18.** Dữ liệu A trên server, cloud backup cũ, tệp người dùng đã xuất/đã chia sẻ. Ngoài ra có thể còn log bên thứ ba, thiết bị khác hoặc byte cũ trong DB/WAL theo threat model.

**19.** Room transaction chỉ bao phủ Room, không rollback xóa file, DataStore update, Android Keystore hay HTTP server. Cần deletion plan/checkpoint/retry cho quy trình đa tài nguyên.

**20.** Chặn dùng lại local storage generation A cho tới khi old plan hoàn tất; gắn operationId/directoryKey/incarnation với cleanup và kiểm tra trước mỗi bước; không để cleanup cũ xóa dữ liệu generation mới.

</details>

## 31. Các sai lầm dễ gây mất dữ liệu hoặc lộ dữ liệu

| Sai lầm | Hậu quả | Cách ngăn |
| --- | --- | --- |
| “Xóa tài khoản” nhưng không nói local hay server | Người dùng hiểu sai hậu quả | Tách hành động và nội dung xác nhận |
| Tự xóa pending outbox khi logout | Mất thay đổi offline | Xin xác nhận hoặc có chính sách rõ |
| Xóa `notes` nhưng quên `outbox` | Worker có thể gửi lệnh sau khi xóa | Lập data inventory và gate |
| Xóa toàn bảng Room không có `WHERE` | Mất cả dữ liệu B | Composite keys, query scoped |
| Xóa cả `filesDir` hoặc `cacheDir` | Mất dữ liệu account khác | Chỉ child directory đã xác minh |
| Dùng email làm tên đường dẫn xóa | Rủi ro path/ID không nhất quán | Storage key nội bộ whitelist |
| Follow symlink hoặc xóa root | Có thể xóa file ngoài account | Kiểm soát path và không follow links |
| Bỏ qua kết quả xóa file | Báo hoàn tất khi file còn | Throw/report lỗi và verify |
| Xóa DataStore file dùng chung | Mất cấu hình B | Xóa key namespace A qua edit |
| Tự xóa token foreground | Có thể xóa token B | Credential scoped A |
| Xóa mọi Keystore alias | B mất dữ liệu mã hóa | Key alias riêng account |
| Chỉ xóa disk cache, quên memory cache | UI còn hiển thị ảnh A | Dọn cache state và guard UI |
| HTTP/image cache dùng key URL chung | A/B có thể dùng nhầm response | Cache key có scope bảo mật |
| Hủy mọi WorkManager jobs | Dừng cả B và deletion worker | Unique names/tags scoped |
| Coi cancel là rollback server | Hiểu sai trạng thái dữ liệu từ xa | In-flight/reconciliation policy |
| Đánh dấu COMPLETED ngay sau Room DELETE | Bỏ sót file/cache/prefs | Verify toàn bộ phạm vi local |
| Không có deletion plan bền vững | Crash giữa chừng không biết tiếp | Persist stage + operationId |
| Xóa deletion plan trước khi xong | Mất khả năng resume | Giữ journal ngoài vùng sẽ xóa |
| Reuse directoryKey khi A login lại | Cleanup cũ xóa dữ liệu mới | Storage generation/incarnation |
| Dùng `VACUUM` rồi cam kết secure erase | Không giải quyết backup/bản sao | Threat model + mã hóa/retention |
| Không kiểm kê FTS/remote keys | Vẫn còn metadata A | Data inventory đầy đủ |
| Xóa file SAF gốc mà user không yêu cầu | Mất tài liệu ngoài app | Chỉ dọn bản sao do app sở hữu |
| Log payload/credential trong deletion audit | Tạo thêm bản sao dữ liệu nhạy cảm | Chỉ log mã trạng thái tối thiểu |
| Không test B khi xóa A | Không phát hiện cross-account leak/loss | Fixture A/B cùng noteId |
| Test in-memory rồi khẳng định crash-safe | Chưa chứng minh persistence | File-backed reopen và WorkManager tests |
| Nói “mọi dữ liệu đã bị xóa” | Cam kết vượt phạm vi kiểm chứng | Báo kết quả theo scope chính xác |

## 32. Checklist triển khai và nghiệm thu

- [ ] Đã phân biệt switch, logout, local purge và server-side account deletion.
- [ ] UI mô tả chính xác phạm vi xóa và hậu quả đối với thay đổi chưa sync.
- [ ] Đã kiểm kê Room, outbox, files, cache, prefs, credential, work, backup và external exports.
- [ ] Mọi dữ liệu nghiệp vụ có accountId hoặc ownership mapping đáng tin.
- [ ] Dữ liệu A và B có composite keys đúng, không dùng noteId đơn độc.
- [ ] Các attachments và cache có chiến lược xóa theo owner rõ.
- [ ] Còn pending/IN_FLIGHT/UNCERTAIN thì có lựa chọn/policy phù hợp; không discard vô ý.
- [ ] Yêu cầu xóa được xác thực quyền, không tin accountId tùy ý.
- [ ] Đã persist deletion plan/operationId trước cleanup.
- [ ] Có gate bền vững chặn enqueue/upload mới cho account đang xóa.
- [ ] Cấm editor cũ của A ghi sau khi A được đánh dấu DELETING.
- [ ] Sync Worker A không được tiếp tục tạo request mới ngoài policy.
- [ ] Hủy work A không hủy nhầm work B và deletion worker A.
- [ ] In-flight request A không bị coi đã rollback khi cancel.
- [ ] DirectoryKey do app sinh, hợp lệ whitelist và thuộc account đúng.
- [ ] Không xóa root chung, không follow symlinks, không tin filename prefix.
- [ ] Xóa file đã vắng mặt là idempotent; lỗi I/O khác phải được ghi nhận.
- [ ] DataStore xóa key scoped; không tự xóa file đang có active instance.
- [ ] SharedPreferences legacy/migration không tái tạo key A.
- [ ] Token/Keystore alias của A được dọn theo policy; B giữ nguyên.
- [ ] HTTP/image cache scoped hoặc clear global có chủ đích và được kiểm chứng.
- [ ] Có xử lý memory cache/thumbnail/notification/widget/deep link của A.
- [ ] Room xóa mọi bảng A thuộc inventory, không chỉ notes/outbox mẫu.
- [ ] Transaction Room phù hợp với FK/FTS, không gọi file/network bên trong.
- [ ] Deletion journal sống ngoài kho sẽ bị xóa và có checkpoint/retry.
- [ ] Process death ở bất kỳ bước nào có thể resume an toàn.
- [ ] Không mở generation local mới của A khi operation cũ chưa hoàn tất.
- [ ] Verify cả counts, paths, prefs, credentials, cache và work gate.
- [ ] Nếu verify fail, không đánh dấu COMPLETED; có đường xử lý lỗi.
- [ ] Không cam kết local purge xóa dữ liệu server/backup/thiết bị khác.
- [ ] Chính sách Android Backup/data extraction/restore được rà soát.
- [ ] Có threat model cho SQLite WAL, plaintext temp files và cryptographic erase.
- [ ] UI ViewModel/Compose không hiển thị A khi account B active.
- [ ] Test Room in-memory A/B isolation, test file paths, test DataStore key scope.
- [ ] Test file-backed Room process recreation và replay deletion plan.
- [ ] Test WorkManager cancel, in-flight request, auth, account switch và UI.
- [ ] Kiểm tra trên thiết bị thật, offline/online, font lớn và TalkBack trước phát hành qua Google Play.

## 33. Tài liệu tham khảo chính thức

- [Android Developers — App-specific storage](https://developer.android.com/training/data-storage/app-specific): files, cache, internal/external app-specific directories.
- [Android Developers — Storage Access Framework](https://developer.android.com/guide/topics/providers/document-provider): tài liệu do người dùng chọn và quyền URI.
- [Android Developers — DataStore](https://developer.android.com/topic/libraries/architecture/datastore): lưu preference, API `edit` và instance management.
- [Android Developers — Room](https://developer.android.com/training/data-storage/room): SQLite entity, DAO và Flow.
- [Android Developers — Room transactions](https://developer.android.com/training/data-storage/room/transactions): atomicity của các thay đổi Room.
- [Android Developers — Test Room database](https://developer.android.com/training/data-storage/room/testing-db): kiểm thử bằng Room in-memory và instrumentation.
- [Android Developers — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager): công việc bền vững và cancellation.
- [Android Developers — Define WorkRequests](https://developer.android.com/develop/background-work/background-tasks/persistent/getting-started/define-work): unique work, retry, constraints.
- [Android Developers — Security: Cryptography](https://developer.android.com/privacy-and-security/cryptography): cân nhắc mã hóa và quản lý khóa.
- [Android Developers — Android Keystore System](https://developer.android.com/privacy-and-security/keystore): khóa trong Android Keystore.
- [Android Developers — Back up user data](https://developer.android.com/identity/data/backup): backup và data extraction rules.
- [Android Developers — Photo Picker](https://developer.android.com/training/data-storage/shared/photopicker): media do người dùng chọn.
- [Android Developers — Offline-first data layer](https://developer.android.com/topic/architecture/data-layer/offline-first): source of truth local, outbox và sync.
- [Android Developers — ViewModel](https://developer.android.com/topic/libraries/architecture/viewmodel): quản lý UI state.
- [Android Developers — State and Jetpack Compose](https://developer.android.com/develop/ui/compose/state): hiển thị theo state và lifecycle.
- [SQLite — Write-Ahead Logging](https://www.sqlite.org/wal.html): WAL và giới hạn khi đánh giá xóa byte vật lý.

**Ghi nhớ:** Xóa dữ liệu tài khoản A **không phải** chỉ `DELETE FROM local_notes WHERE accountId=A`. Cần kiểm tra outbox chưa ACK, chặn WorkManager/Repository tạo tác vụ A mới, xóa **tệp A trong private directory an toàn**, evict cache, dọn DataStore/credential A, xóa các hàng Room có scope, rồi xác minh tất cả trước khi báo hoàn tất. Dùng **deletion plan bền vững** để tiếp tục khi process death; giữ **B nguyên vẹn** và đừng nhầm xóa dữ liệu trên thiết bị với xóa server, backup hay thu hồi side effect đã gửi.
