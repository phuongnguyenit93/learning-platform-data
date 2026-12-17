# Kiểm tra tạo, tìm và mở lại ghi chú khi tắt mạng hoàn toàn

Một ứng dụng sổ tay Android có thể hoạt động bình thường khi có Wi‑Fi hoặc dữ liệu di động, nhưng điều đó **chưa chứng minh ứng dụng có thể sử dụng ngoại tuyến**. Tình huống quan trọng hơn là người dùng đi vào nơi không có sóng, mở ứng dụng, **tạo một ghi chú**, **tìm lại nó**, đóng ứng dụng và **mở lại đúng nội dung** mà không cần kết nối máy chủ.

Bài này thuộc chương **Sổ tay ngoại tuyến** của lộ trình **ANDROID_APPLICATION_DEVELOPMENT**: xây dựng ứng dụng Android bằng **Kotlin và Jetpack Compose**, tổ chức trạng thái bằng ViewModel/Flow, lưu dữ liệu bằng Room, đồng bộ khi mất mạng và chạy tác vụ nền với WorkManager, kiểm thử trên thiết bị, đo hiệu năng và phát hành qua Google Play. Trọng tâm ở đây là **kiểm chứng ba hành vi tạo → tìm → mở lại khi toàn bộ đường truy cập Internet đã bị tắt**, chứ không phải chỉ kiểm tra một thông báo “Offline”.

> **Hợp đồng học tập:** Ứng dụng sổ tay mẫu lưu ghi chú vào Room trước, trả kết quả cho UI sau khi thao tác ghi cục bộ thành công và đánh dấu `pendingSync = true` cho bản chưa được máy chủ xác nhận. Đồng bộ server là công việc riêng. Các tên tài khoản, ID, nội dung, phiên bản ứng dụng và mã test trong bài chỉ là **dữ liệu thực hành**, không phải hệ thống sản xuất đang chạy.

## 1. Mục tiêu học tập

Sau khi học xong, bạn có thể:

1. Phân biệt **ngoại tuyến thực sự** với mạng chậm, API server bị lỗi hoặc UI chỉ giả lập trạng thái offline.
2. Thiết lập thiết bị/emulator không có đường truy cập Internet, bao gồm **Wi‑Fi, dữ liệu di động và các kết nối khác** có thể còn hoạt động.
3. Kiểm chứng rằng màn hình chính mở được mà không chờ network request hoàn tất.
4. Tạo ghi chú, lưu vào Room và chỉ báo thành công **sau khi thao tác lưu cục bộ hoàn tất**.
5. Xây DAO truy vấn và tìm kiếm ghi chú theo `ownerId`, `title` và `body` mà không gọi máy chủ.
6. Dùng `Flow`, ViewModel và Compose để hiển thị kết quả tìm kiếm theo trạng thái dữ liệu Room.
7. Chuyển từ danh sách sang chi tiết bằng **ID ghi chú ổn định**, không phụ thuộc vị trí danh sách hoặc object đang nằm trong RAM.
8. Mở lại ghi chú sau Back, xoay màn hình, đóng/mở ứng dụng và tạo lại tiến trình.
9. Phân biệt `remember`, `rememberSaveable`, ViewModel và **Room** theo khả năng bảo toàn dữ liệu.
10. Xây ma trận kiểm thử gồm thành công, thất bại, không có kết quả, Unicode, nhiều ghi chú trùng tên và dữ liệu chưa đồng bộ.
11. Đánh giá hành vi của WorkManager khi mạng tắt và lúc mạng trở lại mà không làm mất dữ liệu.
12. Phân biệt **đã lưu trên thiết bị**, **đang chờ đồng bộ**, **đồng bộ thất bại** và **đã đồng bộ**.
13. Viết unit test repository, instrumented test Room và kịch bản nghiệm thu thủ công trên thiết bị thật.
14. Chẩn đoán các lỗi thường gặp như lưu chỉ trong ViewModel, tìm kiếm phụ thuộc API, nhầm ID hoặc tự xóa database khi ngoại tuyến.
15. Xác định giới hạn của bài: vượt qua kịch bản này **chưa tự động chứng minh** mọi chức năng khác của ứng dụng đều offline-first.

## 2. Phải kiểm chứng điều gì?

Ba hành vi cốt lõi tạo thành một chuỗi kiểm thử:

```mermaid
flowchart TD
    A["Tắt mọi đường Internet"] --> B["Mở màn hình sổ tay"]
    B --> C["Tạo ghi chú A"]
    C --> D{"Room ghi thành công?"}
    D -- Không --> E["Hiển thị lỗi lưu; không báo thành công"]
    D -- Có --> F["Hiển thị Đã lưu trên thiết bị"]
    F --> G["Tìm theo từ khóa trong title/body"]
    G --> H{"Truy vấn Room trả đúng ID?"}
    H -- Không --> I["Kiểm tra DAO/query/owner"]
    H -- Có --> J["Mở chi tiết bằng noteId"]
    J --> K["Đóng/mở lại ứng dụng khi vẫn offline"]
    K --> L["Tìm và mở lại ghi chú A"]
    L --> M{"ID, title, body còn nguyên?"}
    M -- Có --> N["PASS: luồng offline create/search/reopen"]
    M -- Không --> O["FAIL: dữ liệu chưa bền vững hoặc truy vấn sai"]
```

**Điều kiện quan trọng:** Toàn bộ các bước từ tắt mạng tới mở lại phải diễn ra **khi Internet vẫn không truy cập được**. Nếu bật mạng trong lúc tìm hoặc mở lại, test không còn chứng minh tính độc lập với mạng của luồng này.

### 2.1. Phân biệt bốn nhóm trạng thái

| Trạng thái | Ví dụ | Có đủ để kết luận offline-first? |
| --- | --- | --- |
| UI hiện chữ “Ngoại tuyến” | Ứng dụng quan sát connectivity. | **Không**: có thể tạo ghi chú vẫn phải POST lên server. |
| API trả lỗi 503 | Server lỗi, thiết bị vẫn có Internet. | **Không**: chỉ kiểm tra ứng phó với server error. |
| Tắt Wi‑Fi nhưng dữ liệu di động còn mở | Máy chuyển sang 4G/5G. | **Không**: vẫn có mạng. |
| Mọi đường Internet bị ngắt, tạo/tìm/mở lại đều dùng Room | Dữ liệu còn sau khởi động lại. | **Có bằng chứng mạnh cho luồng được kiểm tra**. |

Khái niệm **offline-first** trong Android ưu tiên nguồn dữ liệu cục bộ cho các thao tác cốt lõi. Việc đọc dữ liệu phải thực hiện được không có mạng; với ứng dụng ghi chú mà người dùng cần tạo offline, **thao tác ghi phải được lưu cục bộ trước** và đồng bộ sau theo chính sách riêng.

## 3. Phạm vi và giả định của bài thử

Để test có kết quả tái lập, quy định rõ:

- Người dùng đã có **hồ sơ cục bộ hoặc phiên đăng nhập được phép dùng offline** trước khi tắt mạng. Nếu sản phẩm yêu cầu xác thực online mỗi lần mở app, phải có thiết kế giữ phiên/quyền hợp lệ thay vì giả định login mới hoạt động khi không mạng.
- Mọi ghi chú bài thử thuộc `ownerId = "user-test-a"`.
- Ứng dụng lưu ghi chú bằng Room trong vùng dữ liệu riêng của ứng dụng.
- Khi tạo ghi chú, client sinh **ID duy nhất và ổn định** mà không cần gọi server xin ID.
- Tìm kiếm theo tiêu đề và nội dung là **truy vấn cục bộ**, không gửi API.
- Người dùng bấm **Lưu** để commit bản ghi; không giả định mọi ký tự chưa bấm Lưu đã được auto-save.
- Khi Room commit thành công, UI có thể nói **“Đã lưu trên thiết bị”**, nhưng không được nói **“Đã đồng bộ”**.
- WorkManager có thể được lên lịch đồng bộ, nhưng công việc cần mạng không được làm mất hoặc khóa ghi chú trong thời gian offline.
- Không bật tự động xóa dữ liệu, `fallbackToDestructiveMigration` hoặc lệnh `pm clear` trên thiết bị đang chứa ghi chú người dùng.

### 3.1. Ba cấp kiểm thử cần phân biệt

| Cấp | Điều được chứng minh | Điều chưa được chứng minh |
| --- | --- | --- |
| **Unit test** | Validation, tìm kiếm/mapping, callback repository, thông báo trạng thái. | Hành vi thật khi mất mạng và lưu file Room trên thiết bị. |
| **Instrumented test** | Room DAO, độ bền dữ liệu sau đóng/mở database, UI trên Android. | Mọi giao diện mạng thực của thiết bị đã tắt nếu test không kiểm soát network. |
| **E2E thủ công trên thiết bị** | Toàn luồng người dùng khi Wi‑Fi/dữ liệu di động tắt, app được khởi động lại. | Chưa chắc các tình huống hàng triệu bản ghi, server conflict và multi-device sync. |

Một bài **PASS** cần chỉ rõ nó thuộc cấp nào, dùng dữ liệu gì và xác minh mạng bằng cách nào.

## 4. Kiến trúc ngoại tuyến: Room là nguồn sự thật

Luồng khuyến nghị cho sổ tay:

```mermaid
flowchart TB
    UI["Compose: Danh sách / Tìm kiếm / Chi tiết"] --> VM["ViewModel + StateFlow"]
    VM --> REPO["NotesRepository"]
    REPO --> DAO["Room NotesDao"]
    DAO <--> DB[("notes.db trên thiết bị")]
    REPO --> SCHED["SyncScheduler"]
    SCHED --> WM["WorkManager — yêu cầu có mạng"]
    WM --> API["Retrofit / OkHttp"]
    API --> SERVER[("Máy chủ")]
    SERVER --> API
    WM --> REPO
    DB -->|"Flow/Invalidation"| DAO
```

Điều cốt lõi là **UI không đọc danh sách ghi chú trực tiếp từ Retrofit** trong khi Room chỉ là một bản backup tùy ý. Nếu dùng offline-first, repository cung cấp dữ liệu hiển thị từ Room, còn network cập nhật/hợp nhất vào Room khi điều kiện cho phép.

### 4.1. Tạo mới khi không có mạng

```text
Người dùng bấm Lưu
   → ViewModel kiểm tra tiêu đề
   → Repository tạo UUID trên thiết bị
   → Room INSERT và chờ commit
   → Repository trả ID đã lưu
   → UI báo “Đã lưu trên thiết bị”
   → Công việc đồng bộ được ghi nhận/lên lịch
   → Khi có mạng và server xác nhận, cập nhật trạng thái đồng bộ
```

Đường **Lưu cục bộ** không được phụ thuộc vào HTTP request đang chờ, DNS, TLS hoặc token refresh online.

### 4.2. Tìm kiếm khi không có mạng

```text
Người dùng nhập từ khóa
   → ViewModel cập nhật query
   → Repository chuyển query thành mẫu LIKE an toàn
   → Room DAO trả Flow<List<NoteEntity>>
   → ViewModel đổi Entity thành Note
   → Compose hiển thị các dòng khớp
```

Không gọi API tìm kiếm trong nhánh này. Nếu có chức năng tìm kiếm cloud nâng cao, hãy tách riêng và nêu rõ không sử dụng được offline; đừng để nó chặn việc tìm ghi chú đã lưu local.

### 4.3. Mở lại sau khi tiến trình bị hủy

```text
Người dùng chọn item có id = "local-123"
   → Navigation truyền "local-123" tới màn hình chi tiết
   → ViewModel chi tiết dùng repository.observeById("local-123")
   → Room đọc lại từ file database
   → UI hiển thị title/body

Ứng dụng bị đóng rồi khởi động lại
   → ViewModel/composition mới
   → Navigation hoặc tìm kiếm nhận lại noteId
   → Room vẫn chứa dữ liệu đã commit
   → Hiển thị đúng ghi chú
```

**Không truyền object ghi chú lớn qua Navigation và xem đó là bản lưu bền vững.** Truyền ID, truy vấn lại từ Room; nếu bản ghi đã bị xóa thì hiển thị trạng thái phù hợp.

## 5. Chuẩn bị dữ liệu kiểm thử có thể đối chiếu

Để phân biệt ghi chú vừa tạo với dữ liệu đã tồn tại, dùng một fixture rõ ràng.

### 5.1. Dữ liệu đề xuất

| Mã kiểm tra | Tiêu đề | Nội dung | Mục đích |
| --- | --- | --- | --- |
| **N-A** | `Nhật ký mất mạng 01` | `Tạo và lưu khi tắt Wi‑Fi cùng dữ liệu di động. Mã kiểm tra: LANTERN-71.` | Tạo offline, tìm theo tiêu đề và nội dung. |
| **N-B** | `Danh sách kiểm thử 02` | `Cần mở lại sau khi đóng ứng dụng. Mã kiểm tra: MAPLE-42.` | Mở lại bằng ID. |
| **N-C** | `Nhật ký mất mạng 03` | `Ghi chú có cùng tiền tố nhưng nội dung khác.` | Phân biệt nhiều kết quả. |
| **N-D** | `Tiêu đề Unicode: Đà Lạt 🌿` | `Thử tiếng Việt có dấu và emoji.` | Không mất Unicode khi ghi/đọc. |

**N-A..N-D là các ca riêng.** Không tự động đếm cả bốn là bốn ghi chú “đã tạo trong một test” nếu bạn chỉ đang thực hiện N-A. Mỗi ca nên ghi trạng thái trước/sau hoặc dùng môi trường test độc lập.

### 5.2. Kỳ vọng cơ bản với N-A

- Sau khi bấm Lưu, có một record trong Room với tiêu đề và nội dung đúng.
- ID do ứng dụng sinh ra được giữ ổn định; không tạo ID mới mỗi lần màn hình render.
- `pendingSync = true` khi chưa có xác nhận từ server.
- Tìm `"Nhật ký mất mạng 01"` trả N-A.
- Tìm `"LANTERN-71"` trong nội dung cũng trả N-A.
- Tìm `"KHÔNG_CÓ_NOTE_999"` trả danh sách trống hợp lệ; không phải lỗi mạng.
- Sau khi đóng/mở lại app vẫn không có Internet, N-A còn với **cùng ID, title và body**.

### 5.3. Lưu dấu vết test nhưng không lộ dữ liệu

Trong môi trường QA, có thể ghi:

```text
Case: OFF-01
Device/Android: [ghi]
App build/schema: [ghi]
Network: Airplane ON, Wi-Fi OFF, Cellular OFF
Note ID: [ID được ứng dụng trả về, ví dụ test]
Expected title: Nhật ký mất mạng 01
Save result: Local commit success
Reopen result: [PASS/FAIL]
Sync status: Pending
```

Không đưa ghi chú cá nhân thực, token đăng nhập hoặc dữ liệu nhạy cảm vào log/ảnh màn hình của báo cáo test.

## 6. Tắt mạng hoàn toàn đúng cách

**Chỉ bật chế độ máy bay chưa đủ trong mọi trường hợp.** Một số thiết bị cho phép người dùng bật lại Wi‑Fi khi vẫn ở chế độ máy bay; kết nối Ethernet, VPN trên đường mạng còn hoạt động hoặc các khả năng kết nối khác cũng cần được xem xét trong môi trường test cụ thể.

### 6.1. Quy trình trên thiết bị thật

1. Lưu tài liệu/fixture test và đảm bảo phiên người dùng hợp lệ trước khi ngắt mạng.
2. Mở **Quick Settings** hoặc Settings của Android.
3. Bật **Airplane mode**.
4. Kiểm tra và **tắt Wi‑Fi**; đừng giả định airplane mode đã tắt nó vĩnh viễn.
5. Kiểm tra **Mobile data** đã tắt/không có kết nối dữ liệu.
6. Nếu thiết bị có Ethernet, USB tethering hoặc kết nối mạng khác, loại bỏ đường truy cập Internet tương ứng.
7. Xác nhận không có kết nối Internet đang hoạt động bằng một phép kiểm tra không chứa dữ liệu người dùng.
8. **Không bật lại mạng** cho tới khi hoàn tất kiểm tra tạo, tìm và mở lại.

Bluetooth tự nó không nhất thiết là đường Internet, nhưng nếu thiết bị đang chia sẻ mạng qua Bluetooth tethering thì cũng cần ngắt nó. Mục tiêu là **không còn đường Internet**, không phải chỉ một icon airplane xuất hiện.

### 6.2. Quy trình với emulator

Trên emulator, có thể sử dụng Quick Settings của hệ điều hành ảo để tắt Wi‑Fi/dữ liệu di động. Nếu dùng ADB trên môi trường test được phép:

```bash
adb shell svc wifi disable
adb shell svc data disable
```

Lệnh này là **gợi ý dành cho một số thiết bị/emulator**; hiệu lực và quyền thực thi khác nhau theo Android version và chính sách thiết bị. Không xem kết quả lệnh thành công là bằng chứng duy nhất mọi đường mạng đã mất. Xác minh lại qua UI/cấu hình mạng.

Không cần chỉnh trực tiếp `settings put global airplane_mode_on` hoặc gửi broadcast đặc quyền bằng script để chứng minh offline; các cách này có giới hạn quyền và dễ khác nhau giữa thiết bị.

### 6.3. Xác minh mạng đã thực sự ngắt

Có thể kiểm tra bằng:

- Giao diện Settings hiển thị không có kết nối Internet khả dụng.
- Một yêu cầu HTTPS kiểm tra tới **endpoint thử nghiệm không chứa dữ liệu riêng tư**, với timeout ngắn và kết quả thất bại.
- Theo dõi rằng ứng dụng **không thể hoàn tất** request đến backend thử nghiệm trong điều kiện này, đồng thời các thao tác Room vẫn thành công.

**Không phụ thuộc một mình vào `ConnectivityManager` hoặc cờ “connected”.** Một transport có thể tồn tại nhưng không truy cập được API, và một trạng thái connectivity không bảo đảm mọi yêu cầu thành công. Ngược lại, nếu chỉ tắt API backend nhưng Internet vẫn hoạt động, đó là **server-outage test** chứ không phải thử tắt mạng hoàn toàn.

### 6.4. Các thử nghiệm mạng khác nhau

| Kịch bản | Wi‑Fi | Mobile data | Internet | Ý nghĩa |
| --- | --- | --- | --- | --- |
| **OFF-FULL** | Tắt | Tắt | Không | Bài test chính. |
| OFF-WIFI | Tắt | Bật và dùng được | Có thể có | Kiểm tra chuyển transport, **không** phải offline hoàn toàn. |
| OFF-SERVER | Bật | Bất kỳ | Có, nhưng API lỗi | Kiểm tra backend timeout/HTTP error. |
| OFF-PORTAL | Bật | Bất kỳ | Có captive portal/chưa xác thực | Kiểm tra mạng không đáng tin. |
| OFF-RESTORE | Bật lại | Có thể bật | Khôi phục | Kiểm tra đồng bộ, **sau** luồng OFF-FULL. |

Không được dùng kết quả OFF-SERVER để báo PASS cho OFF-FULL.

## 7. Room Entity: ID ổn định và trạng thái chờ đồng bộ

Để tạo/tìm/mở lại ghi chú offline, mô hình cục bộ cần đủ dữ liệu:

```kotlin
import androidx.room.Entity
import androidx.room.Index
import androidx.room.PrimaryKey

@Entity(
    tableName = "notes",
    indices = [
        Index(
            value = [
                "ownerId",
                "updatedAtEpochMillis",
                "id"
            ],
            name = "idx_notes_owner_updated"
        )
    ]
)
data class NoteEntity(
    @PrimaryKey val id: String,
    val ownerId: String,
    val title: String,
    val body: String,
    val updatedAtEpochMillis: Long,
    val pendingSync: Boolean
)
```

**Các quy tắc:**

- `id`: client sinh offline, ví dụ UUID. Không lấy `noteList.size + 1` làm ID, vì có thể trùng khi xóa ghi chú hoặc sau reload.
- `ownerId`: phân vùng theo tài khoản/hồ sơ cục bộ; không được trộn ghi chú của người dùng khác.
- `title` và `body`: lưu **nội dung đầy đủ** để tìm/mở khi không có mạng.
- `updatedAtEpochMillis`: thời gian số nguyên dùng cho sắp thứ tự; không phải bằng chứng đồng bộ.
- `pendingSync`: phản ánh có thay đổi cục bộ chưa được server xác nhận.
- Index ví dụ giúp nhóm/lọc theo owner; tối ưu tìm kiếm theo từ khóa có thể cần FTS khi dữ liệu lớn.

**Lưu ý migration:** Ví dụ Entity dành cho **một database test mới**. Nếu ứng dụng thật đã phát hành schema cũ, thay đổi cột/index đòi hỏi tăng version và migration bảo toàn dữ liệu; không giữ nguyên version rồi dùng destructive fallback.

## 8. DAO: ghi, tìm và mở lại đều là thao tác cục bộ

Một DAO tối thiểu:

```kotlin
import androidx.room.Dao
import androidx.room.Insert
import androidx.room.OnConflictStrategy
import androidx.room.Query
import kotlinx.coroutines.flow.Flow

@Dao
interface NotesDao {
    @Insert(onConflict = OnConflictStrategy.ABORT)
    suspend fun insert(note: NoteEntity)

    @Query(
        """
        SELECT * FROM notes
        WHERE ownerId = :ownerId
        ORDER BY updatedAtEpochMillis DESC, id DESC
        """
    )
    fun observeAll(ownerId: String): Flow<List<NoteEntity>>

    @Query(
        """
        SELECT * FROM notes
        WHERE ownerId = :ownerId
          AND (
            title LIKE :pattern ESCAPE '\'
            OR body LIKE :pattern ESCAPE '\'
          )
        ORDER BY updatedAtEpochMillis DESC, id DESC
        """
    )
    fun observeMatching(
        ownerId: String,
        pattern: String
    ): Flow<List<NoteEntity>>

    @Query(
        """
        SELECT * FROM notes
        WHERE ownerId = :ownerId
          AND id = :id
        LIMIT 1
        """
    )
    fun observeById(
        ownerId: String,
        id: String
    ): Flow<NoteEntity?>

    @Query(
        """
        SELECT * FROM notes
        WHERE ownerId = :ownerId
          AND id = :id
        LIMIT 1
        """
    )
    suspend fun findByIdOnce(
        ownerId: String,
        id: String
    ): NoteEntity?
}
```

### 8.1. Tại sao dùng `OnConflictStrategy.ABORT` khi tạo mới?

Trong ví dụ, tạo ghi chú mới phải sinh **ID mới duy nhất**. Nếu ID trùng, nên phát hiện lỗi thay vì âm thầm ghi đè nội dung ghi chú cũ.

- `ABORT`: phát hiện xung đột khóa chính, thao tác không nên báo lưu thành công giả.
- `REPLACE`: có thể thay thế bản ghi trùng ID; không nên dùng bừa bãi cho hành động “Tạo mới”.
- `@Upsert` phù hợp tình huống cập nhật/đồng bộ có chủ đích, nhưng **tạo mới và cập nhật** là hai nghiệp vụ khác nhau.

### 8.2. Vì sao trả `Flow`?

Room theo dõi thay đổi dữ liệu liên quan. Khi lệnh insert được commit, `Flow<List<NoteEntity>>` có thể phát danh sách mới. ViewModel/Compose hiển thị dữ liệu từ database; không cần thêm ghi chú vào một list RAM thứ hai rồi chờ server làm mới.

**Không đọc Room trực tiếp trong thân `@Composable` mỗi lần recomposition.** Dùng repository → ViewModel → Flow/StateFlow.

### 8.3. Tìm kiếm với `LIKE` và ký tự đặc biệt

Khi người dùng nhập ký tự `%` hoặc `_`, SQLite `LIKE` thường hiểu đó là wildcard:

- `%`: khớp 0 hoặc nhiều ký tự.
- `_`: khớp đúng một ký tự.
- `\`: có thể dùng làm escape nếu SQL khai báo `ESCAPE '\'`.

Nếu muốn **tìm đúng chuỗi người dùng nhập**, cần escape các ký tự có ý nghĩa trong mẫu. Hàm thuần Kotlin:

```kotlin
fun escapeLikeLiteral(input: String): String =
    buildString {
        input.forEach { c ->
            if (c == '\\' || c == '%' || c == '_') {
                append('\\')
            }
            append(c)
        }
    }

fun toContainsPattern(rawQuery: String): String =
    "%" + escapeLikeLiteral(rawQuery.trim()) + "%"
```

Ví dụ:

| Người dùng nhập | Pattern truyền DAO | Ý nghĩa |
| --- | --- | --- |
| `Nhật ký` | `%Nhật ký%` | Tìm từ khóa trong title/body. |
| `100%` | `%100\%%` (một ký tự backslash trong pattern) | Tìm dấu `%` **theo nghĩa ký tự**, không wildcard. |
| `a_b` | `%a\_b%` (một ký tự backslash trong pattern) | Tìm ký tự gạch dưới thật. |
| Chuỗi rỗng | Không gọi search; dùng `observeAll`. | Trả danh sách theo owner. |

Dòng pattern `%100\%%` trong bảng là **pattern SQLite với đúng một ký tự escape `\` trước dấu phần trăm**, không phải Kotlin string literal cần nhân đôi dấu gạch chéo. Code `escapeLikeLiteral` ở trên cũng sinh một ký tự `\` trước dấu `%` trong pattern SQL.

**Giới hạn Unicode:** SQLite `LIKE` mặc định không bảo đảm so sánh không phân biệt hoa/thường và dấu đầy đủ cho tiếng Việt. Kịch bản chính sử dụng **chuỗi đúng dấu và kiểu chữ**. Nếu sản phẩm yêu cầu tìm không dấu hoặc so khớp theo locale, cần thiết kế chuẩn hóa/FTS phù hợp và test riêng; không khẳng định `LIKE` đơn giản đã xử lý mọi thứ.

### 8.4. Tìm kiếm không có kết quả không phải lỗi mạng

Nếu Room trả `emptyList()` cho từ khóa `KHÔNG_CÓ_NOTE_999`, UI cần hiển thị:

> “Không có ghi chú khớp từ khóa.”

Không hiển thị “Mất mạng” chỉ vì danh sách rỗng. Lỗi Room/query là trạng thái riêng, còn một truy vấn hợp lệ có 0 kết quả là kết quả bình thường.

## 9. Tạo Room Database và repository độc lập network

Khai báo database:

```kotlin
import androidx.room.Database
import androidx.room.RoomDatabase

@Database(
    entities = [NoteEntity::class],
    version = 1,
    exportSchema = true
)
abstract class NotebookDatabase : RoomDatabase() {
    abstract fun notesDao(): NotesDao
}
```

**`version = 1` ở đây là ví dụ ứng dụng test mới từ đầu.** Không sao chép version này vào dự án đang có Room database ở version cao hơn.

Khởi tạo ở container/DI của ứng dụng:

```kotlin
import android.content.Context
import androidx.room.Room

fun buildNotebookDatabase(
    applicationContext: Context
): NotebookDatabase =
    Room.databaseBuilder(
        applicationContext.applicationContext,
        NotebookDatabase::class.java,
        "offline-notebook.db"
    ).build()
```

Đặt một instance phù hợp trong app container, không tạo database trong `onClick` hoặc mỗi lần Compose recompose. **Không dùng `allowMainThreadQueries()`** chỉ để làm ví dụ offline “dễ chạy”; suspend DAO/Flow đã phù hợp với bất đồng bộ.

### 9.1. Domain model không phụ thuộc Room

```kotlin
data class Note(
    val id: String,
    val ownerId: String,
    val title: String,
    val body: String,
    val updatedAtEpochMillis: Long,
    val pendingSync: Boolean
)

fun NoteEntity.toDomain(): Note =
    Note(
        id = id,
        ownerId = ownerId,
        title = title,
        body = body,
        updatedAtEpochMillis = updatedAtEpochMillis,
        pendingSync = pendingSync
    )
```

### 9.2. Repository local-first

```kotlin
import java.util.UUID
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.map

class NotesRepository(
    private val dao: NotesDao,
    private val nowMillis: () -> Long =
        System::currentTimeMillis,
    private val newId: () -> String =
        { UUID.randomUUID().toString() }
) {
    suspend fun create(
        ownerId: String,
        title: String,
        body: String
    ): String {
        require(ownerId.isNotBlank()) {
            "Thiếu hồ sơ ghi chú"
        }

        val normalizedTitle = title.trim()
        require(normalizedTitle.isNotEmpty()) {
            "Tiêu đề không được trống"
        }

        val id = newId()
        dao.insert(
            NoteEntity(
                id = id,
                ownerId = ownerId,
                title = normalizedTitle,
                body = body,
                updatedAtEpochMillis = nowMillis(),
                pendingSync = true
            )
        )

        // Chỉ trả sau khi thao tác insert hoàn tất.
        return id
    }

    fun observeSearch(
        ownerId: String,
        query: String
    ): Flow<List<Note>> {
        val source =
            if (query.isBlank()) {
                dao.observeAll(ownerId)
            } else {
                dao.observeMatching(
                    ownerId = ownerId,
                    pattern = toContainsPattern(query)
                )
            }

        return source.map { entities ->
            entities.map(NoteEntity::toDomain)
        }
    }

    fun observeNote(
        ownerId: String,
        noteId: String
    ): Flow<Note?> =
        dao.observeById(ownerId, noteId)
            .map { it?.toDomain() }

    suspend fun findNote(
        ownerId: String,
        noteId: String
    ): Note? =
        dao.findByIdOnce(ownerId, noteId)
            ?.toDomain()
}
```

Đây là ví dụ chức năng **tạo/tìm/đọc ngoại tuyến**. Nó chưa triển khai đường cập nhật/xóa hoặc hàng đợi sync; mục 16 sẽ giải thích cách thêm đồng bộ mà không ảnh hưởng cam kết lưu cục bộ.

### 9.3. Ba điểm kiểm thử quan trọng

1. `newId()` và `nowMillis()` được inject để unit test có thể cố định ID và thời gian, tránh test dựa vào đồng hồ thật hoặc UUID ngẫu nhiên.
2. `create()` trả ID **sau khi Room insert hoàn tất**. Nếu database hết dung lượng, bị lỗi schema hoặc insert trùng ID, lời gọi phải báo lỗi; UI không được hiển thị lưu thành công.
3. `observeSearch()` chỉ gọi DAO. Không có `Retrofit`/`OkHttp` hay network request trong đường tìm kiếm, nên có thể chạy offline.

### 9.4. Nếu ứng dụng có cả local và cloud repository

Không tạo một repository khác trả kết quả cloud trực tiếp cho UI rồi chỉ fallback sang Room sau timeout dài. Với yêu cầu của bài, **UI đọc Room**; cloud sync cập nhật Room ở một luồng riêng khi mạng sẵn có và conflict policy cho phép.

## 10. ViewModel tạo ghi chú: chỉ báo lưu sau commit

Màn hình tạo cần biết nội dung đang nhập, thao tác đang lưu và kết quả lưu cục bộ. Phân biệt state:

```kotlin
sealed interface SaveResult {
    data object Idle : SaveResult
    data object Saving : SaveResult
    data class SavedLocally(val id: String) : SaveResult
    data class Failed(val reason: String) : SaveResult
}

data class EditorUiState(
    val title: String = "",
    val body: String = "",
    val save: SaveResult = SaveResult.Idle
)
```

### 10.1. ViewModel mẫu

```kotlin
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch

class CreateNoteViewModel(
    private val repository: NotesRepository,
    private val ownerId: String
) : ViewModel() {
    private val _uiState =
        MutableStateFlow(EditorUiState())

    val uiState: StateFlow<EditorUiState> =
        _uiState.asStateFlow()

    fun onTitleChange(value: String) {
        _uiState.update { current ->
            if (current.save is SaveResult.Saving ||
                current.save is SaveResult.SavedLocally
            ) current
            else current.copy(
                title = value,
                save = SaveResult.Idle
            )
        }
    }

    fun onBodyChange(value: String) {
        _uiState.update { current ->
            if (current.save is SaveResult.Saving ||
                current.save is SaveResult.SavedLocally
            ) current
            else current.copy(
                body = value,
                save = SaveResult.Idle
            )
        }
    }

    fun save() {
        val snapshot = _uiState.value

        if (snapshot.save is SaveResult.Saving ||
            snapshot.save is SaveResult.SavedLocally
        ) return

        if (snapshot.title.isBlank()) {
            _uiState.update {
                it.copy(
                    save = SaveResult.Failed(
                        "Vui lòng nhập tiêu đề"
                    )
                )
            }
            return
        }

        _uiState.update {
            it.copy(save = SaveResult.Saving)
        }

        viewModelScope.launch {
            try {
                val savedId = repository.create(
                    ownerId = ownerId,
                    title = snapshot.title,
                    body = snapshot.body
                )

                _uiState.update {
                    it.copy(
                        save = SaveResult.SavedLocally(savedId)
                    )
                }
            } catch (cancel: CancellationException) {
                throw cancel
            } catch (error: Exception) {
                _uiState.update {
                    it.copy(
                        save = SaveResult.Failed(
                            "Không thể lưu trên thiết bị"
                        )
                    )
                }
            }
        }
    }
}
```

**Hành vi cần kiểm tra:**

- Nếu tiêu đề toàn khoảng trắng, báo lỗi và **không ghi**.
- Khi đang ghi, nút Lưu không cho bấm lại để tránh tạo hai ghi chú ngoài ý muốn.
- Nếu Room insert lỗi, UI hiện **lỗi lưu**, không báo “Đã lưu”.
- Sau khi repository trả ID, state là `SavedLocally(id)` — **không phải `Synced`**.
- `CancellationException` được ném lại, tránh biến một lần hủy coroutine thành lỗi lưu.
- Việc lưu xảy ra trong `viewModelScope`. Nếu sản phẩm cần bảo đảm bản nháp ngay cả khi người dùng thoát trước khi bấm Lưu hoặc khi coroutine chưa commit, cần cơ chế **draft autosave**/transaction bổ sung; ví dụ này chỉ đảm bảo sau khi commit.

### 10.2. Tại sao không dùng `remember` làm nơi lưu duy nhất?

`remember { mutableStateOf(...) }` chỉ thuộc Composition đang sống. Nó phù hợp cho trạng thái UI tạm nhưng **không phải cơ sở dữ liệu**.

`rememberSaveable` có thể phục hồi state nhỏ nhờ saved state trong điều kiện phù hợp, nhưng không thay thế lưu ghi chú lớn/dài hạn và không bảo đảm qua mọi kiểu process death hoặc clear data.

**Chỉ khi Room insert đã hoàn tất**, bài mới coi ghi chú được lưu bền vững để kiểm tra mở lại.

## 11. Compose Editor hiển thị lỗi và trạng thái lưu cục bộ

Composable trình bày:

```kotlin
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.Button
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp

@Composable
fun CreateNoteContent(
    state: EditorUiState,
    onTitleChange: (String) -> Unit,
    onBodyChange: (String) -> Unit,
    onSave: () -> Unit,
    onOpenSaved: (String) -> Unit
) {
    val busy = state.save is SaveResult.Saving
    val saved = state.save as? SaveResult.SavedLocally

    Column(
        modifier = Modifier.padding(16.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp)
    ) {
        Text(
            text = "Tạo ghi chú ngoại tuyến",
            style = MaterialTheme.typography.headlineSmall
        )

        OutlinedTextField(
            value = state.title,
            onValueChange = onTitleChange,
            label = { Text("Tiêu đề") },
            enabled = !busy && saved == null,
            modifier = Modifier.fillMaxWidth()
        )

        OutlinedTextField(
            value = state.body,
            onValueChange = onBodyChange,
            label = { Text("Nội dung") },
            minLines = 4,
            enabled = !busy && saved == null,
            modifier = Modifier.fillMaxWidth()
        )

        when (val status = state.save) {
            SaveResult.Idle -> Unit

            SaveResult.Saving ->
                Text("Đang lưu trên thiết bị…")

            is SaveResult.Failed ->
                Text(
                    text = status.reason,
                    color = MaterialTheme.colorScheme.error
                )

            is SaveResult.SavedLocally ->
                Text(
                    "Đã lưu trên thiết bị. " +
                    "Ghi chú đang chờ đồng bộ."
                )
        }

        Button(
            onClick = onSave,
            enabled = !busy && saved == null
        ) {
            Text("Lưu ghi chú")
        }

        if (saved != null) {
            Button(
                onClick = { onOpenSaved(saved.id) }
            ) {
                Text("Mở ghi chú đã lưu")
            }
        }
    }
}
```

Ở phần route:

```kotlin
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.lifecycle.compose.collectAsStateWithLifecycle

@Composable
fun CreateNoteRoute(
    viewModel: CreateNoteViewModel,
    onOpenNote: (String) -> Unit
) {
    val state by viewModel.uiState
        .collectAsStateWithLifecycle()

    CreateNoteContent(
        state = state,
        onTitleChange = viewModel::onTitleChange,
        onBodyChange = viewModel::onBodyChange,
        onSave = viewModel::save,
        onOpenSaved = onOpenNote
    )
}
```

**Lưu ý tích hợp:** `CreateNoteViewModel` có constructor chứa repository/ownerId nên project cần ViewModel factory hoặc dependency injection hợp lệ. Không tạo ViewModel mới ngay trong thân composable mỗi lần recomposition.

### 11.1. Điều gì sẽ được nhìn thấy khi tắt mạng?

Nếu Room vẫn ghi bình thường, nhấn Lưu:

```text
Đang lưu trên thiết bị…
    ↓
Đã lưu trên thiết bị. Ghi chú đang chờ đồng bộ.
[ Mở ghi chú đã lưu ]
```

Không được hiển thị:

```text
Đã đồng bộ với máy chủ.
```

trong khi ứng dụng chưa từng nhận xác nhận thành công từ server.

### 11.2. Không cần popup lỗi mạng trong mỗi lần lưu Room

Trong bài, tạo ghi chú là thao tác cục bộ. Nếu UI hiện “Không có Internet, không thể lưu”, đó là dấu hiệu luồng ghi vẫn đang **phụ thuộc HTTP** hoặc validate kết nối trước khi cho phép ghi.

Việc hiển thị trạng thái “Ngoại tuyến — ghi chú sẽ đồng bộ sau” là hợp lý, nhưng **không chặn nút Lưu chỉ vì thiếu Wi‑Fi**.

## 12. ViewModel danh sách và tìm kiếm offline

Mô hình UI có ba trường hợp:

- Đang quan sát dữ liệu ban đầu.
- Đã có danh sách (có thể rỗng).
- Lỗi đọc database.

```kotlin
sealed interface NoteSearchUiState {
    data object Loading : NoteSearchUiState
    data class Ready(
        val notes: List<Note>
    ) : NoteSearchUiState
    data object Error : NoteSearchUiState
}
```

### 12.1. Kết hợp query với Flow của Room

```kotlin
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.FlowPreview
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.SharingStarted
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.catch
import kotlinx.coroutines.flow.debounce
import kotlinx.coroutines.flow.distinctUntilChanged
import kotlinx.coroutines.flow.flatMapLatest
import kotlinx.coroutines.flow.map
import kotlinx.coroutines.flow.onStart
import kotlinx.coroutines.flow.stateIn

@OptIn(FlowPreview::class, ExperimentalCoroutinesApi::class)
class NotesListViewModel(
    private val repository: NotesRepository,
    private val ownerId: String
) : ViewModel() {
    private val query = MutableStateFlow("")

    val searchText: StateFlow<String> = query

    val uiState: StateFlow<NoteSearchUiState> =
        query
            .debounce(200)
            .distinctUntilChanged()
            .flatMapLatest { value ->
                val result: Flow<NoteSearchUiState> =
                    repository.observeSearch(ownerId, value)
                        .map { notes ->
                            NoteSearchUiState.Ready(notes)
                                as NoteSearchUiState
                        }
                        .onStart {
                            emit(NoteSearchUiState.Loading)
                        }
                        .catch {
                            emit(NoteSearchUiState.Error)
                        }

                result
            }
            .stateIn(
                viewModelScope,
                SharingStarted.WhileSubscribed(5_000),
                NoteSearchUiState.Loading
            )

    fun onSearchTextChange(value: String) {
        query.value = value
    }
}
```

Trong ví dụ, `debounce(200)` (mili giây) giảm truy vấn theo từng ký tự. Nó không phải điều kiện để offline hoạt động; ngay cả không debounce, Room vẫn có thể tìm kiếm cục bộ. `flatMapLatest` ngừng thu thập query cũ khi người dùng thay từ khóa, tránh hiện kết quả của tìm kiếm trước.

**Giới hạn:** `catch` ánh xạ lỗi đọc thành UI Error; ứng dụng thật có thể phân loại SQLite I/O, corruption, tài khoản không hợp lệ và xử lý/telemetry riêng. Việc có `emptyList()` hợp lệ phải khác Error.

### 12.2. Vì sao tìm kiếm này offline được?

Đường thực thi:

```text
SearchText change
 → MutableStateFlow query
 → Repository.observeSearch
 → DAO.observeMatching / observeAll
 → SQLite notes.db
 → Flow phát kết quả
 → Compose render
```

Không có bước “POST search” hoặc “GET notes” tới server. Kết quả đến từ các ghi chú đã lưu trên thiết bị.

Nếu ứng dụng có nhiều tài khoản, truyền `ownerId` đúng của hồ sơ đang mở; không lấy kết quả từ owner khác chỉ vì hai ghi chú có cùng từ khóa.

## 13. Compose Search/List dùng state của Room

```kotlin
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp

@Composable
fun NotesSearchContent(
    query: String,
    uiState: NoteSearchUiState,
    onQueryChange: (String) -> Unit,
    onOpenNote: (String) -> Unit
) {
    Column(
        modifier = Modifier.padding(16.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp)
    ) {
        OutlinedTextField(
            value = query,
            onValueChange = onQueryChange,
            label = { Text("Tìm ghi chú trên thiết bị") },
            modifier = Modifier.fillMaxWidth()
        )

        when (uiState) {
            NoteSearchUiState.Loading -> {
                CircularProgressIndicator()
                Text("Đang đọc ghi chú đã lưu…")
            }

            NoteSearchUiState.Error -> {
                Text("Không thể đọc dữ liệu cục bộ.")
            }

            is NoteSearchUiState.Ready -> {
                if (uiState.notes.isEmpty()) {
                    Text(
                        if (query.isBlank()) {
                            "Chưa có ghi chú trên thiết bị."
                        } else {
                            "Không có ghi chú khớp từ khóa."
                        }
                    )
                } else {
                    LazyColumn {
                        items(
                            items = uiState.notes,
                            key = { it.id }
                        ) { note ->
                            TextButton(
                                onClick = {
                                    onOpenNote(note.id)
                                }
                            ) {
                                Column {
                                    Text(note.title)
                                    if (note.pendingSync) {
                                        Text(
                                            "Đã lưu cục bộ — " +
                                            "đang chờ đồng bộ"
                                        )
                                    }
                                }
                            }
                        }
                    }
                }
            }
        }
    }
}
```

Route:

```kotlin
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.lifecycle.compose.collectAsStateWithLifecycle

@Composable
fun NotesListRoute(
    viewModel: NotesListViewModel,
    onOpenNote: (String) -> Unit
) {
    val query by viewModel.searchText
        .collectAsStateWithLifecycle()

    val uiState by viewModel.uiState
        .collectAsStateWithLifecycle()

    NotesSearchContent(
        query = query,
        uiState = uiState,
        onQueryChange = viewModel::onSearchTextChange,
        onOpenNote = onOpenNote
    )
}
```

**Lưu ý về tính nhất quán ngắn hạn:** `query` trong TextField cập nhật ngay, còn `uiState` có thể đến từ query trước trong khoảng debounce. Nếu muốn nhãn Empty/Loading chính xác cho từng truy vấn, gắn `query` vào `Ready` hoặc hủy/đánh dấu kết quả cũ lúc bắt đầu tìm mới. Đây là chi tiết UX, không nên nhầm với bằng chứng rằng SQLite tìm sai.

### 13.1. Vì sao `key = { it.id }` quan trọng?

Mỗi ghi chú có ID ổn định. Khi một ghi chú mới xuất hiện đầu danh sách, các dòng bên dưới đổi vị trí nhưng Compose vẫn nhận biết identity của từng item. Tuy nhiên, **key không thay thế `ORDER BY` trong SQL**; thứ tự hiển thị phải được DAO cung cấp rõ ràng.

### 13.2. Giới hạn với danh sách lớn

`Flow<List<Note>>` phù hợp ví dụ và dữ liệu nhỏ/vừa. Khi có hàng chục nghìn ghi chú, cần cân nhắc **Room PagingSource + Paging 3** để không tải toàn bộ dữ liệu cùng lúc. Dù dùng Paging, **tìm kiếm cục bộ** vẫn phải truy vấn Room thay vì bắt buộc truy cập API.

### 13.3. Không dùng kết nối mạng làm điều kiện hiển thị local

Một cách thiết kế sai:

```kotlin
// Anti-pattern minh họa, không triển khai:
if (isConnectedToInternet) {
    NotesListContent(notesFromRoom)
} else {
    Text("Không thể xem ghi chú khi ngoại tuyến")
}
```

Điều kiện này che mất dữ liệu Room dù có sẵn. Nếu người dùng đang offline, ứng dụng vẫn nên render ghi chú local và chỉ thông báo những khả năng phụ thuộc mạng không sử dụng được.

## 14. Mở lại đúng ghi chú qua ID và Room

Khi chạm một dòng, callback gửi **note.id** tới bộ điều hướng. Màn hình chi tiết không nhận bản sao object trong RAM làm nguồn sự thật.

### 14.1. Trạng thái chi tiết

```kotlin
sealed interface NoteDetailUiState {
    data object Loading : NoteDetailUiState
    data class Found(
        val note: Note
    ) : NoteDetailUiState
    data object Missing : NoteDetailUiState
    data object Error : NoteDetailUiState
}
```

### 14.2. ViewModel chi tiết truy vấn Room

```kotlin
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.flow.SharingStarted
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.catch
import kotlinx.coroutines.flow.map
import kotlinx.coroutines.flow.onStart
import kotlinx.coroutines.flow.stateIn

class NoteDetailViewModel(
    repository: NotesRepository,
    ownerId: String,
    noteId: String
) : ViewModel() {
    val uiState: StateFlow<NoteDetailUiState> =
        repository.observeNote(ownerId, noteId)
            .map { note ->
                if (note == null) {
                    NoteDetailUiState.Missing
                } else {
                    NoteDetailUiState.Found(note)
                }
            }
            .onStart {
                emit(NoteDetailUiState.Loading)
            }
            .catch {
                emit(NoteDetailUiState.Error)
            }
            .stateIn(
                viewModelScope,
                SharingStarted.WhileSubscribed(5_000),
                NoteDetailUiState.Loading
            )
}
```

**Tích hợp thực:** ViewModel được cấp `ownerId` và `noteId` bằng factory/DI hoặc `SavedStateHandle` từ Nav arguments. `SavedStateHandle` có thể giữ ID nhỏ để tạo lại màn hình khi tiến trình bị hủy, nhưng **nội dung ghi chú phải được truy vấn từ Room**. Không cần bỏ cả body dài vào navigation arguments hoặc saved instance state.

### 14.3. Compose chi tiết

```kotlin
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.collectAsStateWithLifecycle

@Composable
fun NoteDetailRoute(
    viewModel: NoteDetailViewModel
) {
    val state by viewModel.uiState
        .collectAsStateWithLifecycle()

    Column(Modifier.padding(16.dp)) {
        when (state) {
            NoteDetailUiState.Loading -> {
                CircularProgressIndicator()
                Text("Đang mở ghi chú đã lưu…")
            }

            NoteDetailUiState.Missing -> {
                Text("Ghi chú không tồn tại trong sổ tay này.")
            }

            NoteDetailUiState.Error -> {
                Text("Không thể đọc ghi chú trên thiết bị.")
            }

            is NoteDetailUiState.Found -> {
                Text(state.note.title)
                Text(state.note.body)
                if (state.note.pendingSync) {
                    Text("Đã lưu trên thiết bị; chờ đồng bộ.")
                }
            }
        }
    }
}
```

### 14.4. Back, reopen và process death

Ba trường hợp cần phân biệt:

1. **Back từ chi tiết về danh sách**: cùng tiến trình, Room Flow vẫn cập nhật; sau đó có thể mở lại theo ID.
2. **Đóng/mở ứng dụng**: ViewModel/Compose có thể bị tạo mới; Room lưu trên đĩa vẫn là nguồn dữ liệu.
3. **Tiến trình bị hệ điều hành hủy rồi app khởi động lại**: trạng thái RAM biến mất; dữ liệu đã commit vào Room vẫn phải đọc lại được.

Một test chỉ nhấn Back rồi vào chi tiết **không chứng minh dữ liệu tồn tại qua process death**. Phải thử đóng/mở hoặc dùng công cụ test tạo lại tiến trình phù hợp.

**Không dùng việc xóa dữ liệu ứng dụng như `adb shell pm clear` để kiểm tra “reopen”**: lệnh đó xóa database theo thiết kế, vì vậy không thể mong ghi chú còn.


## 15. Kiểm thử “mở lại” ở nhiều cấp vòng đời

Một kiểm thử tốt không chỉ tạo rồi đọc lại trong cùng ViewModel. Cần phân biệt bốn cấp:

| Cấp | Thao tác | Có thể mất gì? | Điều gì phải còn? |
| --- | --- | --- | --- |
| **R1 — Điều hướng** | Mở chi tiết → Back → mở lại. | State của màn hình bị dispose/recreate. | Note đã lưu trong Room, cùng ID và nội dung. |
| **R2 — Cấu hình** | Xoay màn hình, resize cửa sổ. | Activity/composition có thể được tạo lại. | Note Room và trạng thái điều hướng hợp lệ. |
| **R3 — Tiến trình** | Đóng app, yêu cầu hệ thống kết thúc tiến trình hoặc test force-stop, rồi mở app. | RAM, ViewModel, kết nối trong tiến trình. | Note đã commit trong database trên đĩa. |
| **R4 — Khởi động thiết bị** | Khởi động lại máy thử nghiệm, xác nhận vẫn offline, mở app. | Tiến trình và nhiều trạng thái tạm. | Note Room và các trường đã commit. |

**Đừng nhầm hai yêu cầu:**

- “Mở lại ghi chú” trong bài là **vào lại đúng ghi chú đã tạo** sau khi app được mở lại; có thể dùng danh sách/tìm kiếm để chọn đúng ID.
- “Khôi phục đúng màn hình chi tiết sau process death” là một yêu cầu điều hướng bổ sung. Nó cần saved state/back stack hoặc deep link phù hợp. Không nên đánh FAIL khả năng lưu dữ liệu chỉ vì app về màn hình danh sách thay vì tự quay lại trang chi tiết, trừ khi sản phẩm có yêu cầu khôi phục đích đó.

### 15.1. Kiểm tra R1 — Back và mở lại

1. Khi offline, tạo N-A và bấm Lưu.
2. Nhấn **Mở ghi chú đã lưu**.
3. Xác nhận title và body.
4. Bấm Back tới danh sách.
5. Tìm `LANTERN-71` và chọn kết quả N-A.
6. Xác nhận **cùng ID**, title, body, `pendingSync = true`.

**Kỳ vọng:** Không tạo một bản ghi mới khi chỉ mở chi tiết. `read/open` không được tự gửi yêu cầu POST hoặc đổi timestamp “đã sửa”.

### 15.2. Kiểm tra R2 — Xoay và thay kích thước

- Mở N-A, xoay portrait ↔ landscape.
- Nếu thiết bị hỗ trợ, chuyển split-screen hoặc thu nhỏ cửa sổ.
- Kiểm tra nội dung không bị mất, không nhảy sang ghi chú khác.
- Kiểm tra keyboard/insets nếu màn hình chi tiết có khả năng chỉnh sửa.
- Sau khi tạo ViewModel/composition mới, Room vẫn trả đúng noteId.

**Không dùng `remember` của màn hình chi tiết để giữ bản sao duy nhất của ghi chú.** Khi View được tạo lại, cần thu thập từ Room theo ID.

### 15.3. Kiểm tra R3 — Đóng và mở app

Quy trình QA:

1. Ghi lại ID ghi chú đã lưu.
2. Đảm bảo app vẫn offline.
3. Đưa app ra nền; sau đó dùng công cụ QA phù hợp để kết thúc tiến trình hoặc **force-stop app trong môi trường test**.
4. Mở lại ứng dụng bằng launcher.
5. Xác minh mạng vẫn tắt (một số thao tác môi trường test có thể thay đổi kết nối).
6. Vào danh sách/tìm theo ID hoặc từ khóa.
7. Mở ghi chú và so sánh trường dữ liệu.

ADB tùy chọn trên emulator/thiết bị QA:

```bash
# Thay package giả định bằng applicationId thật của bản QA.
adb shell am force-stop com.example.notebook

# Mở lại ứng dụng bằng launcher intent, nếu package phù hợp.
adb shell monkey -p com.example.notebook 1
```

`com.example.notebook` là **placeholder package**, không phải app được cài sẵn. Không chạy trên thiết bị người dùng khi chưa có quyền và dữ liệu đã được sao lưu theo chính sách.

**Lưu ý:** Force-stop có thể ảnh hưởng lịch chạy các công việc nền và cách hệ thống cấp phép lại lịch khi app mở. Test này dùng để xác minh **Room persistence sau khi tiến trình kết thúc**, không dùng nó để kết luận WorkManager sẽ tự chạy trong khi app vẫn đang bị force-stop.

### 15.4. Kiểm tra R4 — Khởi động lại máy

Khi khởi động lại emulator/thiết bị:

- Xác nhận lại chế độ máy bay, Wi‑Fi và dữ liệu di động; một số thiết bị có thể giữ hoặc thay đổi các thiết lập kết nối.
- **Không xóa app data**.
- Mở ứng dụng, tìm N-A và N-B bằng từ khóa.
- Xác nhận nội dung và trạng thái pending.
- Nếu sản phẩm mã hóa database/khóa lưu trữ, kiểm tra hành vi trước/sau lần mở khóa thiết bị đầu tiên theo chính sách.

Không lấy việc khởi động lại máy làm bước bắt buộc trong mọi unit test; đây là ca nghiệm thu bổ sung của thiết bị/QA.

## 16. WorkManager: chờ mạng mà không chặn tạo và tìm ghi chú

Trong ứng dụng ngoại tuyến, “đã lưu trên thiết bị” và “đã đồng bộ trên server” là hai mốc **khác nhau**.

```mermaid
flowchart TD
    A["User Save"] --> B["Room transaction: note pendingSync=true"]
    B --> C["UI: Đã lưu trên thiết bị"]
    B --> D["Lên lịch đồng bộ"]
    D --> E{"Điều kiện mạng đạt?"}
    E -- Không --> F["Work chờ; Room note vẫn tồn tại"]
    E -- Có --> G["Worker đọc note pending"]
    G --> H["Gửi request idempotent tới server"]
    H --> I{"Server xác nhận và revision còn khớp?"}
    I -- Có --> J["Room pendingSync=false"]
    I -- Không --> K["Giữ pending; retry / conflict handling"]
```

### 16.1. Chỉ lên lịch công việc cần mạng khi điều kiện phù hợp

Ví dụ tạo work request:

```kotlin
import androidx.work.Constraints
import androidx.work.ExistingWorkPolicy
import androidx.work.NetworkType
import androidx.work.OneTimeWorkRequestBuilder
import androidx.work.WorkManager
import androidx.work.BackoffPolicy
import java.util.concurrent.TimeUnit

fun scheduleNotebookSync(
    workManager: WorkManager,
    profileKey: String
) {
    val constraints = Constraints.Builder()
        .setRequiredNetworkType(NetworkType.CONNECTED)
        .build()

    val request =
        OneTimeWorkRequestBuilder<NotebookSyncWorker>()
            .setConstraints(constraints)
            .setBackoffCriteria(
                BackoffPolicy.EXPONENTIAL,
                30,
                TimeUnit.SECONDS
            )
            .build()

    workManager.enqueueUniqueWork(
        "notes-sync-" + profileKey,
        ExistingWorkPolicy.KEEP,
        request
    )
}
```

**Điều kiện triển khai:** `NotebookSyncWorker` là `CoroutineWorker` hoặc `Worker` **do ứng dụng phải viết riêng**, phụ thuộc repository/auth/backend. Đoạn trên chỉ minh họa **lên lịch**; không tự thực hiện đồng bộ hay tạo worker hoàn chỉnh.

`NetworkType.CONNECTED` là điều kiện kết nối hệ thống, **không bảo đảm API server có thể truy cập được**. Worker vẫn phải xử lý `IOException`, HTTP lỗi, 401/403, conflict, rate limit và trả `Result.retry()`/`failure()` theo chính sách rõ.

### 16.2. WorkManager không được làm mất kết quả đã lưu local

Kịch bản bắt buộc:

1. Người dùng đang offline tạo N-A, Room lưu thành công.
2. Công việc sync được lên lịch, nhưng **không có mạng** để thực hiện.
3. Người dùng tìm và mở lại N-A, không bị chặn.
4. Đóng/mở app: N-A vẫn còn; `pendingSync = true`.
5. Chỉ **sau khi bài OFF-FULL hoàn thành**, bật lại mạng để test sync riêng.
6. Khi server xác nhận đúng bản ghi/revision, repository mới chuyển `pendingSync = false`.

Không xóa ghi chú sau `Result.retry()` hoặc khi server timeout. Một yêu cầu POST có thể đã được xử lý trên server nhưng response bị mất, nên cần **idempotency key hoặc ID ổn định phía client/server** để tránh tạo trùng khi retry.

### 16.3. Tác vụ đồng bộ có thể được lên lịch lại

WorkManager phù hợp với persistent work; nó có thể retry và được hệ thống lên lịch lại tùy điều kiện. Nhưng **không hứa đồng bộ sẽ chạy đúng thời điểm** ngay khi người dùng bật lại Wi‑Fi. Android có Doze, hạn chế pin, lịch chạy công việc và phiên đăng nhập; ứng dụng cần biểu diễn trạng thái pending trung thực.

**Lưu ý về force-stop:** Khi ứng dụng bị force-stop, lịch chạy nền có thể bị tạm ngừng cho đến khi người dùng mở lại hoặc hệ thống cho phép; không dùng một hành vi bị chặn do force-stop để báo bug của Room persistence.

### 16.4. Tránh mất công việc nếu lên lịch thất bại

Một ứng dụng quan trọng có thể cần **transactional outbox**:

- Cùng một transaction Room, lưu ghi chú và bản ghi “thao tác chờ đồng bộ”.
- Nếu enqueue WorkManager bị gián đoạn vì tiến trình chết, app/worker lần sau có thể quét outbox và lên lịch lại.
- Khi server xác nhận, đánh dấu/loại thao tác trong transaction thích hợp.

**Đừng xem việc gọi `enqueue()` ngay sau `dao.insert()` là giao dịch nguyên tử với Room.** Một lần crash giữa hai bước có thể để lại ghi chú mà chưa có work request. Ghi chú vẫn phải xem/tìm/mở được; cơ chế outbox và quét lại giúp tránh bỏ sót sync.

### 16.5. Không dùng timestamp đơn thuần làm server revision

Nếu thiết bị chỉnh giờ hoặc hai lần sửa xảy ra gần nhau, `updatedAtEpochMillis` có thể trùng hoặc lệch thời gian server. Với đồng bộ đáng tin, nên xem xét `localRevision` tăng tuần tự, server revision/ETag và ràng buộc transaction khi đánh dấu pending thành synced.

Đó là bài toán đồng bộ hai chiều, **không thay đổi yêu cầu kiểm chứng Room persistence offline**.

## 17. Quy trình E2E chính: OFF-CORE

Đây là kịch bản đầy đủ nhất. Thực hiện trên **emulator hoặc thiết bị QA đã chuẩn bị**, không xóa dữ liệu người dùng thật.

### 17.1. Chuẩn bị

1. Cài bản ứng dụng cần kiểm thử, ghi versionCode và Room schema version.
2. Sử dụng hồ sơ test `user-test-a` với quyền sử dụng offline phù hợp.
3. Bảo đảm dữ liệu test được tách biệt khỏi dữ liệu cá nhân.
4. Nếu app có cloud, đăng nhập/test session **trước khi ngắt mạng**.
5. Kiểm tra màn hình danh sách có thể mở bình thường.
6. Ghi nhận trạng thái hiện tại và số lượng note; không cần giả định database rỗng nếu bạn chỉ so sánh bản ghi theo ID/từ khóa.
7. Xác nhận không có công việc bảo trì nào sắp xóa dữ liệu test theo policy của app.

### 17.2. Bước A — Ngắt mạng

1. Bật Airplane mode.
2. Tắt Wi‑Fi.
3. Tắt dữ liệu di động; kiểm tra các đường Internet khác.
4. Dùng một phép kiểm tra độc lập phù hợp để xác nhận backend test **không thể truy cập**.
5. Ghi **OFFLINE CONFIRMED** trong biên bản QA.

**Chưa bật lại mạng ở bước sau.**

### 17.3. Bước B — Tạo ghi chú N-A

1. Mở danh sách sổ tay.
2. Bấm **Tạo ghi chú**.
3. Nhập tiêu đề: `Nhật ký mất mạng 01`.
4. Nhập body: `Tạo và lưu khi tắt Wi‑Fi cùng dữ liệu di động. Mã kiểm tra: LANTERN-71.`
5. Bấm **Lưu ghi chú** đúng một lần.
6. Chờ UI báo **Đã lưu trên thiết bị**; nếu báo lỗi, ghi FAIL.
7. Ghi ID của bản ghi (thông qua test UI, data inspection hoặc các phép đo trong môi trường QA).
8. Xác nhận trạng thái chờ đồng bộ; **không** đòi server trả thành công.

**PASS bước B** khi Room thực sự có bản ghi với ID và nội dung đúng, không chỉ khi Snackbar hiện thông báo.

### 17.4. Bước C — Tìm lại ngay khi offline

1. Quay về danh sách.
2. Nhập `Nhật ký mất mạng 01` vào ô tìm kiếm.
3. Xác nhận N-A xuất hiện.
4. Xóa query; nhập `LANTERN-71`.
5. Xác nhận **cùng ID** xuất hiện.
6. Nhập `KHÔNG_CÓ_NOTE_999`.
7. Xác nhận màn hình thông báo **Không có ghi chú khớp từ khóa**, không báo lỗi mạng.
8. Xóa query và xác nhận danh sách local trở lại.

**PASS bước C** khi truy vấn chỉ dùng dữ liệu cục bộ, kết quả đúng và không cần bật mạng.

### 17.5. Bước D — Mở chi tiết, đóng app, mở lại

1. Tìm lại N-A bằng `LANTERN-71`.
2. Chạm item.
3. So sánh ID, title, body và trạng thái pending.
4. Đưa app ra nền, kết thúc tiến trình/force-stop trong môi trường QA nếu được phép.
5. Giữ nguyên tình trạng offline, mở lại app.
6. Vào danh sách và tìm `LANTERN-71`.
7. Mở N-A qua ID từ kết quả.
8. So sánh **chính xác** title/body/ID; không chỉ so chữ “mở thành công”.

**PASS bước D** khi N-A tồn tại qua lần khởi động mới của app, với cùng nội dung đã commit.

### 17.6. Bước E — Tổng kết mà vẫn chưa bật mạng

Lập biên bản:

```text
OFF-CORE
- Mạng: OFFLINE CONFIRMED suốt bài.
- Create: PASS/FAIL.
- Search title: PASS/FAIL.
- Search body token: PASS/FAIL.
- Search no-match: PASS/FAIL.
- Open detail by ID: PASS/FAIL.
- App process restart: PASS/FAIL.
- Reopen same note: PASS/FAIL.
- Sync status while offline: PENDING/OTHER.
- Unexpected HTTP dependency: YES/NO.
- Overall: PASS nếu mọi bước bắt buộc PASS.
```

Chỉ sau khi báo cáo OFF-CORE hoàn tất, bạn mới bật lại mạng để kiểm tra đồng bộ trong kịch bản riêng.

## 18. Ma trận kiểm thử mở rộng

| Mã | Tiền điều kiện | Thao tác khi offline | Kết quả mong đợi |
| --- | --- | --- | --- |
| **OFF-01** | Không có Internet. | Mở app/danh sách. | UI local dùng được, không chờ API vô hạn. |
| **OFF-02** | Không có Internet. | Tạo N-A và Lưu. | Room commit; hiện “Đã lưu trên thiết bị”. |
| **OFF-03** | N-A đã lưu. | Tìm đúng tiêu đề. | Có N-A đúng ID. |
| **OFF-04** | N-A đã lưu. | Tìm `LANTERN-71` trong body. | Có N-A đúng ID. |
| **OFF-05** | N-A đã lưu. | Tìm token không tồn tại. | Empty result đúng, không lỗi mạng. |
| **OFF-06** | N-A đã lưu. | Mở chi tiết bằng ID. | Title/body đúng. |
| **OFF-07** | N-A đã lưu. | Back rồi mở lại. | Cùng bản ghi, không nhân đôi. |
| **OFF-08** | N-A đã lưu. | Xoay màn hình. | Không mất dữ liệu đã commit. |
| **OFF-09** | N-A đã lưu. | Kết thúc tiến trình rồi mở app. | Cùng ID/title/body trong Room. |
| **OFF-10** | N-A đã lưu. | Khởi động lại máy; giữ offline. | Ghi chú vẫn còn khi mở. |
| **OFF-11** | N-A đã lưu. | Quan sát sync status. | Pending, không tự báo synced. |
| **OFF-12** | Không có Internet. | Tạo N-B, bấm Lưu. | Có ID khác N-A, đều tồn tại. |
| **OFF-13** | N-A và N-C đã tạo. | Tìm `Nhật ký mất mạng`. | Hai kết quả phân biệt đúng ID. |
| **OFF-14** | Không có Internet. | Tạo N-D Unicode. | Đọc lại đúng dấu/emoji. |
| **OFF-15** | Có title trống. | Bấm Lưu. | Validation lỗi, không insert. |
| **OFF-16** | Có note cũ. | Mở detail bằng ID không tồn tại. | Hiện Missing, không crash. |
| **OFF-17** | Có notes thuộc owner khác. | Tìm từ khóa chung. | Chỉ trả notes của owner hiện tại. |
| **OFF-18** | N-A đã lưu. | Thử tìm literal `100%` hoặc `a_b` khi có fixture tương ứng. | Không coi wildcard là tùy ý. |
| **OFF-19** | Thao tác ghi cục bộ thất bại có kiểm soát. | Bấm Lưu. | Không báo “Đã lưu”, hiển thị lỗi. |
| **OFF-20** | Vừa sửa nội dung nhưng **chưa bấm Lưu**. | Kết thúc tiến trình. | Theo chính sách draft; không giả định đã commit. |
| **OFF-21** | Có Room cache, remote API lỗi. | Mở danh sách. | Dữ liệu local vẫn xem được. |
| **OFF-22** | Có sync request chờ mạng. | Giữ toàn bộ mạng tắt. | Không chặn Create/Search/Open; pending giữ nguyên. |
| **ON-23** | OFF-CORE hoàn thành. | Bật mạng, chạy kịch bản sync riêng. | Chỉ đánh dấu synced sau server ack đúng. |
| **ON-24** | Sync đã thành công. | Offline lần nữa và mở N-A. | Room vẫn giữ nội dung. |

**Chỉ OFF-01..OFF-22 là nhóm kiểm tra ngoại tuyến.** ON-23/24 là phần theo dõi **sau bài**, không bật mạng giữa các bước OFF-CORE.

### 18.1. Cách hiểu PASS/FAIL đúng

- **OFF-02 PASS** khi Room có bản ghi N-A và UI không báo lỗi cục bộ; không đòi server tạo một record ngay lúc offline.
- **OFF-05 PASS** khi không có kết quả và UI hiển thị thông báo hợp lý; “không tìm thấy” khác “không thể truy vấn”.
- **OFF-09 PASS** khi tiến trình mới đọc lại dữ liệu từ Room; không tính UI giữ RAM làm bằng chứng.
- **OFF-11 PASS** khi trạng thái pending chính xác; nếu UI báo “Đã đồng bộ” không có server acknowledgement là FAIL.
- **OFF-20** phải được đánh giá theo chính sách draft đã công bố. Bài không yêu cầu autosave khi chưa bấm Lưu.
- **ON-23** có thể chưa thực hiện trong bài test tắt mạng; ghi **NOT RUN** thay vì giả lập PASS.

### 18.2. Độc lập dữ liệu test

Nếu chạy OFF-01…OFF-22 riêng lẻ, tạo/cấp dữ liệu phù hợp cho từng ca. Không dùng một test “mở lại N-A” khi N-A chưa được seed/tạo trong test đó rồi báo lỗi migration.

Hai cách hợp lệ:

- **Chuỗi E2E:** OFF-01 → OFF-02 → OFF-03… với precondition được giữ rõ.
- **Test độc lập:** mỗi test tạo DB/fixture riêng, không phụ thuộc thứ tự chạy của các test khác.

Không đếm cùng một note nhiều lần thành các bản ghi mới chỉ vì mở chi tiết hoặc tìm lại nó.

## 19. Instrumented test Room: lưu rồi đọc sau khi mở lại database

Test database mới trong RAM có ích, nhưng để chứng minh **bền vững trên đĩa**, phải tạo database có tên file thật, đóng kết nối và mở lại.

### 19.1. Ví dụ test file Room trên Android

```kotlin
import android.content.Context
import androidx.room.Room
import androidx.test.core.app.ApplicationProvider
import androidx.test.ext.junit.runners.AndroidJUnit4
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertTrue
import org.junit.Test
import org.junit.runner.RunWith

@RunWith(AndroidJUnit4::class)
class OfflineNotebookPersistenceTest {

    @Test
    fun saveThenReopenDatabaseKeepsSameNote() = runTest {
        val context =
            ApplicationProvider.getApplicationContext<Context>()

        // Tên chỉ dành cho database test tổng hợp này.
        val testDbName = "offline-reopen-instrumented.db"
        context.deleteDatabase(testDbName)

        val db1 = Room.databaseBuilder(
            context,
            NotebookDatabase::class.java,
            testDbName
        ).build()

        val savedId: String = try {
            val repository = NotesRepository(
                dao = db1.notesDao(),
                nowMillis = { 800L },
                newId = { "test-offline-id-01" }
            )

            val id = repository.create(
                ownerId = "user-test-a",
                title = "Nhật ký mất mạng 01",
                body = "Mã kiểm tra: LANTERN-71."
            )

            val saved = repository.findNote(
                "user-test-a",
                id
            )
            assertNotNull(saved)
            assertEquals(
                "Nhật ký mất mạng 01",
                saved?.title
            )
            id
        } finally {
            db1.close()
        }

        // Tạo instance Room mới từ cùng file trên đĩa.
        val db2 = Room.databaseBuilder(
            context,
            NotebookDatabase::class.java,
            testDbName
        ).build()

        try {
            val repository = NotesRepository(db2.notesDao())
            val reopened = repository.findNote(
                "user-test-a",
                savedId
            )

            assertNotNull(reopened)
            assertEquals(
                "test-offline-id-01",
                reopened?.id
            )
            assertEquals(
                "Nhật ký mất mạng 01",
                reopened?.title
            )
            assertEquals(
                "Mã kiểm tra: LANTERN-71.",
                reopened?.body
            )
            assertTrue(reopened?.pendingSync == true)
        } finally {
            db2.close()
            // Chỉ xóa database thử nghiệm, KHÔNG phải dữ liệu app thật.
            context.deleteDatabase(testDbName)
        }
    }
}
```

**Điều test xác nhận:** Sau khi instance Room thứ nhất được đóng và instance mới được tạo, ghi chú đã commit vẫn tồn tại trong **cùng file SQLite**.

**Điều test chưa xác nhận:** Mọi giao diện mạng của emulator đều tắt, Activity đã bị kill/relaunch hoặc chức năng tìm kiếm Compose đã hoạt động. Cần kết hợp với kịch bản E2E trên thiết bị để kết luận trọn vẹn.

### 19.2. Vì sao phải dùng DB thật thay vì `inMemoryDatabaseBuilder`?

`Room.inMemoryDatabaseBuilder` dùng database tồn tại trong RAM của kết nối/tiến trình; nó rất phù hợp để kiểm tra DAO mà không lo tác động file, nhưng không chứng minh **lưu bền vững qua đóng/mở file**.

Với test reopen, dùng `Room.databaseBuilder` và testDbName riêng. Không thay tên thật `"offline-notebook.db"` của ứng dụng sản xuất rồi xóa nhầm dữ liệu.

### 19.3. Có cần Internet cho test này không?

Không. DAO, repository `create` và `findNote` trong ví dụ chỉ thao tác Room. Bạn có thể chạy test khi thiết bị offline. Tuy nhiên, bản thân việc code không gọi HTTP **không tự chứng minh môi trường test đã ngắt Internet**; hai điều cần được xác minh riêng khi báo cáo E2E.

### 19.4. Kiểm tra đọc đúng owner

Trong bài test bổ sung:

```kotlin
val wrongOwner = repository.findNote(
    ownerId = "user-test-b",
    noteId = "test-offline-id-01"
)

assertEquals(null, wrongOwner)
```

Đoạn này được chạy trong một test có repository đã tạo và dữ liệu test tồn tại. Nó giúp xác nhận truy vấn có `ownerId`, không vô tình cho profile khác mở một ghi chú chỉ vì biết ID.

## 20. Instrumented test tìm kiếm bằng Room Flow

Sau khi tạo hai ghi chú, kiểm tra query theo title/body và empty result. Ví dụ:

```kotlin
import kotlinx.coroutines.flow.first
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue

// Chạy bên trong runTest và một test fixture có NotesRepository.
val titleMatches = repository.observeSearch(
    ownerId = "user-test-a",
    query = "Nhật ký"
).first()

val bodyMatches = repository.observeSearch(
    ownerId = "user-test-a",
    query = "LANTERN-71"
).first()

val noMatches = repository.observeSearch(
    ownerId = "user-test-a",
    query = "KHÔNG_CÓ_NOTE_999"
).first()

assertTrue(titleMatches.any { it.title.contains("Nhật ký") })
assertTrue(bodyMatches.any { it.body.contains("LANTERN-71") })
assertEquals(emptyList<Note>(), noMatches)
```

Đoạn là **phần thân minh họa của một test đã seed dữ liệu**, không phải file độc lập. Với Room in-memory test, bạn có thể dùng fixture mỗi ca. Với test persistence, có thể query trên database mở lại như mục 19.

### 20.1. Test ký tự wildcard

Seed một note:

```kotlin
repository.create(
    ownerId = "user-test-a",
    title = "Bản tiến độ 100%",
    body = "Mã nội bộ: a_b"
)
```

Sau đó:

```kotlin
val percent = repository.observeSearch(
    ownerId = "user-test-a",
    query = "100%"
).first()

val underscore = repository.observeSearch(
    ownerId = "user-test-a",
    query = "a_b"
).first()
```

Kiểm tra rằng dấu `%` và `_` là ký tự cần tìm, không bị dùng như wildcard. Với dữ liệu thử có title tương tự như `1000` hoặc `axb`, kết quả **không nên bị khớp giả** do pattern chưa escape.

### 20.2. Test Unicode có điều kiện rõ

Seed `N-D` rồi tìm đúng chuỗi `"Đà Lạt"` và kiểm tra body có emoji `🌿`. Đừng dùng một test từ khóa `"da lat"` không dấu rồi mong SQLite `LIKE` mặc định khớp `"Đà Lạt"`; đó là chức năng chuẩn hóa/ngôn ngữ chưa được triển khai trong bài.

### 20.3. Test trường hợp lỗi DAO

Thay vì cố làm hỏng database thật, dùng fake repository/DAO collaborator ném ngoại lệ có chủ đích trong unit test. Kiểm tra UI chuyển sang trạng thái **“Không thể đọc dữ liệu cục bộ”**, không tự đánh đồng mọi lỗi với kết quả tìm kiếm rỗng.

## 21. Test Compose: hiển thị trạng thái lưu và kết quả tìm kiếm

Composable tách khỏi ViewModel giúp kiểm thử hành vi UI mà không cần bật/tắt mạng.

### 21.1. Test thông báo đã lưu cục bộ

```kotlin
import androidx.compose.material3.MaterialTheme
import androidx.compose.ui.test.assertExists
import androidx.compose.ui.test.junit4.createComposeRule
import androidx.compose.ui.test.onNodeWithText
import androidx.compose.ui.test.performClick
import org.junit.Assert.assertEquals
import org.junit.Rule
import org.junit.Test

class CreateNoteContentTest {
    @get:Rule
    val composeRule = createComposeRule()

    @Test
    fun savedLocallyShowsOpenButton() {
        var openedId: String? = null

        composeRule.setContent {
            MaterialTheme {
                CreateNoteContent(
                    state = EditorUiState(
                        title = "Nhật ký mất mạng 01",
                        body = "LANTERN-71",
                        save = SaveResult.SavedLocally(
                            "test-offline-id-01"
                        )
                    ),
                    onTitleChange = {},
                    onBodyChange = {},
                    onSave = {},
                    onOpenSaved = { openedId = it }
                )
            }
        }

        composeRule.onNodeWithText(
            "Đã lưu trên thiết bị. " +
            "Ghi chú đang chờ đồng bộ."
        ).assertExists()

        composeRule.onNodeWithText(
            "Mở ghi chú đã lưu"
        ).performClick()

        composeRule.runOnIdle {
            assertEquals(
                "test-offline-id-01",
                openedId
            )
        }
    }
}
```

Test xác nhận **render + callback**. Nó không tự chứng minh Room đã commit, vì `EditorUiState` được tạo bằng tay. Ghép với test repository/Room và E2E offline.

### 21.2. Test trạng thái không có kết quả

```kotlin
composeRule.setContent {
    NotesSearchContent(
        query = "KHÔNG_CÓ_NOTE_999",
        uiState = NoteSearchUiState.Ready(
            notes = emptyList()
        ),
        onQueryChange = {},
        onOpenNote = {}
    )
}

composeRule.onNodeWithText(
    "Không có ghi chú khớp từ khóa."
).assertExists()
```

Đây là **một @Test khác** hoặc test fixture riêng với `composeRule` đã khai báo. Không liên tục gọi `setContent` trong cùng một test không được thiết kế để reset composition.

### 21.3. Test nút Lưu không được nhấn hai lần khi đang lưu

```kotlin
composeRule.setContent {
    CreateNoteContent(
        state = EditorUiState(
            title = "Ghi chú thử",
            save = SaveResult.Saving
        ),
        onTitleChange = {},
        onBodyChange = {},
        onSave = {},
        onOpenSaved = {}
    )
}
```

Kiểm tra nút **Lưu ghi chú** bị vô hiệu trong trạng thái Saving. Với unit test ViewModel, fake repository có thể tạm dừng `create` và kiểm tra rằng hai lần `save()` liên tiếp không phát hai lệnh insert.

### 21.4. Preview và UI test không thay thế persistence test

Một @Preview có thể hiển thị đúng “Đã lưu trên thiết bị” ngay cả khi app không hề có Room. Vì vậy **không lấy ảnh Preview làm bằng chứng ghi chú có thể mở lại khi tắt mạng**.

## 22. Kiểm tra kết quả qua dữ liệu cục bộ

Để xác minh UI không báo lưu thành công giả, có thể kiểm tra trạng thái Room trong môi trường QA qua DAO test hoặc Android Studio Database Inspector khi công cụ hỗ trợ phiên bản database/thiết bị tương ứng.

Một record hợp lệ sau khi tạo N-A có dạng khái niệm:

```text
id                     = <ID duy nhất được tạo offline>
ownerId                = user-test-a
title                  = Nhật ký mất mạng 01
body                   = Tạo và lưu khi tắt Wi‑Fi ...
updatedAtEpochMillis   = <thời gian ghi hợp lệ>
pendingSync            = 1
```

### 22.1. Điều phải so sánh

| Trường | Sau khi lưu | Sau khi mở lại | Kỳ vọng |
| --- | --- | --- | --- |
| `id` | Giá trị A | Giá trị A | **Không đổi**. |
| `ownerId` | `user-test-a` | `user-test-a` | **Không đổi**. |
| `title` | `Nhật ký mất mạng 01` | Giá trị tương ứng | **Không mất dấu/không rỗng**. |
| `body` | Chứa `LANTERN-71` | Vẫn chứa token | **Không bị cắt mất**. |
| `updatedAtEpochMillis` | Có giá trị | Có giá trị tương ứng | Không đổi chỉ vì thao tác đọc. |
| `pendingSync` | true | true khi vẫn offline | Không tự trở thành synced. |

### 22.2. Không kết luận “đã lưu” chỉ vì có item trong RAM

Một ViewModel có thể cập nhật:

```kotlin
// Anti-pattern: chỉ thêm vào list RAM, không ghi Room.
_uiNotes.value = _uiNotes.value + newNote
```

Khi app chạy, danh sách có vẻ đúng và tìm kiếm trên list RAM vẫn thấy ghi chú. Nhưng sau force-stop, nội dung có thể biến mất.

**Bằng chứng quan trọng là Room file vẫn có record sau một lần mở database/tiến trình mới**, không phải chỉ là Text hiện trên màn hình trước khi đóng ứng dụng.

### 22.3. Ghi chú rỗng và validation

Nếu sản phẩm cho phép ghi chú có body rỗng, test phải giữ body `""` đúng. Nếu không cho title rỗng, test phải từ chối title toàn khoảng trắng.

Đừng tự thay mọi trường null/lỗi bằng chuỗi rỗng để app “không crash”, vì cách đó có thể che dữ liệu bị thiếu hoặc lỗi migration.

## 23. Các tình huống thường làm bài offline thất bại

### 23.1. Tạo ghi chú nhưng luôn chờ POST lên server

Luồng sai:

```text
Bấm Lưu
   → Retrofit POST /notes
   → Nếu 200/201 thì Room insert
   → Không mạng: không bao giờ có bản lưu cục bộ
```

Với yêu cầu **tạo ngoại tuyến**, phải đổi thành:

```text
Bấm Lưu
   → Room insert ngay
   → UI báo lưu cục bộ
   → Hàng đợi/Worker đồng bộ sau
```

Một thao tác yêu cầu xác thực cloud vẫn có thể thất bại khi đăng nhập chưa sẵn sàng; đó là yêu cầu riêng của tài khoản, không phải lý do để chặn chức năng ghi chú local mà sản phẩm đã cam kết hỗ trợ.

### 23.2. Tìm kiếm chỉ qua API

Luồng sai:

```text
Nhập từ khóa
 → GET /search?q=...
 → timeout khi không có mạng
 → danh sách trống
```

Giải pháp:

- Truy vấn Room theo owner và từ khóa.
- Dùng Flow/Paging để quan sát data local.
- Nếu sản phẩm có tìm kiếm toàn cloud, hiển thị đó là tính năng riêng khi online.
- Không đồng nhất API search lỗi với “Không có ghi chú cục bộ”.

### 23.3. Mở chi tiết chỉ từ cache object của màn hình danh sách

```kotlin
// Anti-pattern:
val note = notesInMemory[selectedIndex]
```

Sau restart, list RAM và index có thể thay đổi, khiến mở sai note hoặc crash. Thay bằng:

```text
onOpenNote(note.id)
 → detail ViewModel.observeNote(ownerId, noteId)
 → Room
```

### 23.4. Tạo ID phụ thuộc server

Nếu API server mới sinh ID và client không có ID trước khi online, một ghi chú offline có thể không được định danh ổn định. Với app cần tạo offline, cân nhắc:

- Client UUID làm ID ổn định xuyên suốt local và sync nếu contract server hỗ trợ.
- Hoặc local ID cùng bảng ánh xạ sang server ID khi đồng bộ.
- Không sửa tất cả đường điều hướng một cách tùy tiện khi server cấp ID mới.

### 23.5. Màn hình bắt buộc có token online mới cho mở ghi chú

Một app có thể cần bảo vệ dữ liệu người dùng, nhưng nếu đã tuyên bố hỗ trợ offline, chính sách phiên phải cho phép truy cập **hồ sơ cục bộ được phép** khi mất mạng, trong giới hạn bảo mật đã định.

Không nên tắt mọi kiểm tra quyền chỉ để bài test PASS; hãy chuẩn bị phiên hợp lệ trước khi offline và bảo đảm không lộ dữ liệu của profile khác.

### 23.6. “Đã lưu” được báo trước khi insert xong

Sai:

```text
Bấm Lưu
 → Hiển thị "Đã lưu"
 → Launch coroutine ghi Room
 → Storage full/constraint fail → mất dữ liệu
```

Đúng:

```text
Bấm Lưu
 → Saving
 → await repository.create() / Room insert
 → Success/Failure
 → UI phản ánh kết quả thực
```

### 23.7. Đọc lại làm thay đổi ghi chú

Nếu mỗi lần mở detail app cập nhật `updatedAtEpochMillis` như một lần chỉnh sửa, ghi chú có thể nhảy vị trí đầu danh sách, WorkManager hiểu nhầm có thay đổi mới và trạng thái pending bị bật lại.

**Đọc là đọc.** Chỉ cập nhật “last edited” khi thực sự có sửa đổi theo chính sách.

## 24. Khả năng truy cập và trải nghiệm khi offline

Một màn hình ngoại tuyến tốt không chỉ là luồng lưu đúng. Người dùng cần biết điều gì đang xảy ra.

### 24.1. Trạng thái có thể hiểu ngay

| Trạng thái | Thông báo nên có |
| --- | --- |
| Đang lưu Room | “Đang lưu trên thiết bị…” |
| Commit xong, chưa sync | “Đã lưu trên thiết bị. Đang chờ đồng bộ.” |
| Lỗi ghi local | “Không thể lưu trên thiết bị. Hãy thử lại.” |
| Không có note | “Chưa có ghi chú trên thiết bị.” |
| Không có kết quả tìm | “Không có ghi chú khớp từ khóa.” |
| Đọc Room lỗi | “Không thể đọc dữ liệu cục bộ.” |
| Offline có cache | “Bạn có thể xem và sửa ghi chú đã lưu trên thiết bị.” |
| Đồng bộ hoàn tất có xác nhận | “Đã đồng bộ.” |

**Không dùng cùng một câu “Không có mạng” cho mọi lỗi**, vì lỗi SQL, validation và storage full không phải lỗi kết nối.

### 24.2. TalkBack và keyboard

- `OutlinedTextField` có label rõ: **Tiêu đề**, **Nội dung**, **Tìm ghi chú trên thiết bị**.
- Nút **Lưu** và **Mở ghi chú đã lưu** có tên hành động rõ ràng.
- Trạng thái saving/saved/error cần có chữ, không chỉ thay màu.
- Khi danh sách có nhiều item cùng title, có thể bổ sung thông tin khác biệt dễ đọc (thời gian sửa/một đoạn preview), không dùng duy nhất số thứ tự trong list.
- Người dùng phải chạm/điều hướng được tới ghi chú với TalkBack và bàn phím.
- Tìm kiếm không nên làm mất focus hoặc tự reset query khi Room Flow phát dữ liệu mới.

### 24.3. Kiểm tra trạng thái với live region có kiểm soát

Khi thật cần thông báo một thay đổi trạng thái, có thể dùng semantics:

```kotlin
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.semantics.LiveRegionMode
import androidx.compose.ui.semantics.liveRegion
import androidx.compose.ui.semantics.semantics

@Composable
fun SaveStatusAnnouncement(
    message: String
) {
    Text(
        text = message,
        modifier = Modifier.semantics {
            liveRegion = LiveRegionMode.Polite
        }
    )
}
```

Chỉ phát lời thông báo khi trạng thái có ý nghĩa thực sự thay đổi. Không dùng live region trên một đồng hồ hoặc spinner cập nhật liên tục, tránh làm TalkBack thông báo quá nhiều.

### 24.4. Bàn phím và màn hình nhỏ

Khi offline tạo ghi chú có body nhiều dòng, keyboard không được che nút Lưu khiến người dùng không thể commit. Hãy thử portrait/landscape, cỡ chữ lớn và khả năng cuộn; dùng `imePadding` hoặc hệ thống insets phù hợp **một lần đúng cấp** để tránh double padding.

## 25. Kiểm thử hiệu năng và tính ổn định

Bài OFF-CORE chứng minh tính đúng chức năng. Nếu app có hàng nghìn ghi chú, cần thêm đánh giá hiệu năng.

### 25.1. Những gì nên đo

| Chỉ số | Ý nghĩa |
| --- | --- |
| Thời gian từ bấm Lưu tới Room commit | Phản hồi thao tác local, không phụ thuộc mạng. |
| Thời gian từ nhập query tới kết quả | Chất lượng tìm kiếm offline. |
| Thời gian mở chi tiết theo noteId | Có thể bị ảnh hưởng index/query/cold start. |
| Thời gian cold start khi offline | Màn hình có bị chờ API/login bất tận không? |
| Số lần phát lại Room Flow khi gõ | Có cần debounce/FTS/Paging không? |
| Dung lượng DB và số bản ghi | Tác động tới query/index. |
| Mức sử dụng pin/I/O khi offline | Có vòng retry network vô hạn không? |
| Số công việc pending WorkManager | Có enqueue lặp không cần thiết không? |

Không đưa ra con số “mở trong X ms” nếu chưa đo trên thiết bị thật. `Room` không tự bảo đảm truy vấn luôn nhanh với mọi dataset; chỉ mục, FTS, Paging và việc tối ưu UI vẫn quan trọng.

### 25.2. Kiểm tra không có vòng retry mạng liên tục

Khi thiết bị offline nhiều phút:

- UI vẫn phản hồi cho Create/Search/Open.
- Không tạo vô số HTTP requests hoặc work requests mới khi Compose recompose.
- Không spam Snackbar “Mất mạng” mỗi giây.
- Không xóa bản nháp local sau lỗi đồng bộ.
- `pendingSync` vẫn phản ánh chính sách.
- Có thể sử dụng các màn hình ghi chú trong khi sync chờ.

### 25.3. Khi số ghi chú lớn

Với hàng chục nghìn ghi chú, tìm kiếm `LIKE '%...%'` có thể chậm. Cân nhắc:

- Room FTS cho tìm kiếm trong nội dung lớn.
- Index cho lọc theo owner và sắp xếp.
- Paging 3 để tránh tải hết list.
- Debounce/`distinctUntilChanged` trong ViewModel.
- Kiểm tra Unicode và search semantics theo ngôn ngữ sản phẩm.

**Đừng dùng việc bật mạng để “tối ưu” một truy vấn Room chậm** nếu sản phẩm vẫn yêu cầu chức năng đó hoạt động offline.

## 26. Bảng chẩn đoán lỗi thường gặp

| Hiện tượng | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| Đã bật airplane mode nhưng app vẫn gọi mạng thành công. | Wi‑Fi được bật lại, Ethernet/tethering hoặc đường Internet khác còn hoạt động. | Kiểm tra tất cả transport, xác minh offline độc lập. |
| Tắt Wi‑Fi mà ghi chú vẫn đồng bộ lên server. | Mobile data vẫn hoạt động. | Tắt dữ liệu di động; không coi là OFF-FULL. |
| Nút Lưu bị disable khi không có mạng. | Luồng ghi gắn điều kiện connectivity. | Để Room commit độc lập mạng. |
| Nhấn Lưu hiện spinner rất lâu. | App chờ Retrofit trước khi insert. | Local-first: insert Room rồi sync sau. |
| UI báo “Đã lưu” nhưng sau restart mất note. | Chỉ giữ RAM/`remember` hoặc báo trước commit. | Kiểm tra Room insert, file DB, lỗi lưu. |
| Tìm thấy note trước restart nhưng không thấy sau. | Search dùng list RAM hoặc DB in-memory. | Query Room file bền vững. |
| Search offline luôn báo “Mất mạng”. | Tìm kiếm gọi backend API. | Chuyển sang DAO/local Flow cho dữ liệu lưu cục bộ. |
| Search `100%` trả quá nhiều note. | Ký tự `%` bị coi là wildcard. | Escape pattern và `ESCAPE '\'`. |
| Search tiếng Việt không dấu không khớp. | SQLite LIKE không tự loại dấu/locale-aware. | Định nghĩa normalization/FTS; test theo yêu cầu. |
| Tìm theo body không ra. | DAO chỉ WHERE title hoặc dùng dữ liệu chưa commit. | Bao gồm body trong query, xác minh Room. |
| Mở note trùng tiêu đề bị nhầm bản. | Điều hướng bằng title/list index. | Truyền ID ổn định, tìm theo owner+id. |
| Mở lại chi tiết crash sau process death. | Giữ object từ RAM/Bundle không còn. | Điều hướng ID, query Room. |
| Đọc note làm nó đổi vị trí đầu danh sách. | Mở chi tiết cũng cập nhật timestamp. | Không đánh dấu sửa khi chỉ đọc. |
| Có note trong Room nhưng UI không hiện. | Query sai owner/filter, dữ liệu archived hoặc session đổi. | So sánh trực tiếp DAO và filter. |
| Người dùng A thấy note người dùng B. | Thiếu owner scope hoặc cache đổi tài khoản sai. | Filter owner, tách session, kiểm tra quyền backend. |
| Nút Lưu tạo hai note giống nhau. | Submit lặp hoặc mỗi recomposition sinh ID mới. | Chặn double submit; tạo ID trong repository mỗi thao tác. |
| Body bị cắt sau reopen. | Chỉ lưu preview hoặc áp giới hạn độ dài sai. | Lưu full body và assert exact string. |
| Emoji/Unicode biến mất. | Chuyển đổi dữ liệu không đúng hoặc UI dùng nguồn rút gọn. | Test UTF-8/SQLite TEXT và mapping đầy đủ. |
| UI báo “Đã đồng bộ” khi offline. | Lẫn Room commit với server ACK. | `pendingSync=true` cho bản chưa có xác nhận. |
| WorkManager cố chạy mạng và chặn UI. | Đồng bộ đặt trên critical path tạo/tìm/mở. | Tách nền, network constraint, retry policy. |
| Force-stop làm sync không chạy ngay. | Chính sách Android với package bị force-stop. | Phân biệt lifecycle WorkManager với Room persistence. |
| Mất dữ liệu sau update app. | Migration thiếu/sai hoặc destructive fallback. | Migration test từ mọi schema được hỗ trợ. |
| Mất dữ liệu sau `pm clear`. | Xóa app data là thao tác phá dữ liệu theo thiết kế. | Không dùng cho test reopen; chỉ reset DB test. |
| App mở offline nhưng login screen chặn tất cả. | Chưa có chính sách phiên cục bộ hợp lệ. | Thiết kế auth/offline access phù hợp sản phẩm. |
| Database đầy gây lỗi lưu. | Thiếu dung lượng hoặc I/O error. | Báo lỗi lưu, giữ nội dung soạn, không báo success. |
| Test Room in-memory PASS nhưng E2E FAIL. | Test chưa kiểm tra file trên đĩa/network/Activity lifecycle. | Bổ sung test file DB và thiết bị tắt mạng thật. |

### 26.1. Quy trình điều tra theo thứ tự

Nếu OFF-CORE thất bại:

1. Có thực sự tắt **mọi đường Internet** không?
2. Hồ sơ/tài khoản test có quyền dùng local data offline không?
3. Ứng dụng đang dùng file Room thật hay database in-memory?
4. `create()` có chờ `dao.insert()` hoàn tất không?
5. Có validation hoặc lỗi SQLite/đầy bộ nhớ làm insert thất bại không?
6. UI báo đã lưu dựa trên kết quả Room hay dựa trên bấm nút?
7. ID ghi chú được sinh ở đâu, có ổn định không?
8. DAO tìm kiếm có đọc bảng đúng và filter owner không?
9. Có escape `%`/`_` theo hợp đồng tìm literal không?
10. Flow của Room có được collect theo lifecycle không?
11. Màn hình chi tiết truy vấn bằng ID hay từ list RAM?
12. Khi reopen, Room có dùng cùng file database không?
13. Có lệnh xóa DB, migration destructive hoặc logout cleanup chạy ngoài ý muốn không?
14. Khi backend thất bại, repository có chặn/ghi đè local data không?
15. WorkManager/worker có đang đổi pending/ID khi chưa có server confirmation không?
16. Kịch bản này là **mạng tắt**, **server down**, **process death** hay **app data cleared**? Đừng gộp các nguyên nhân.

## 27. Bài thực hành: nghiệm thu tạo → tìm → mở lại hoàn toàn offline

**Đề bài:** Trên thiết bị/emulator Android có ứng dụng sổ tay Kotlin/Compose, tài khoản thử `user-test-a`, thực hiện kiểm thử từ lúc ngắt mọi đường Internet đến lúc đóng và mở lại ứng dụng. Bài không yêu cầu triển khai backend; đồng bộ chỉ được kiểm tra **sau** khi hoàn thành chuỗi offline.

### 27.1. Dữ liệu đầu vào

**Ca chính OFF-CORE:** Tạo đúng một note:

```text
Title: Nhật ký mất mạng 01
Body: Tạo và lưu khi tắt Wi-Fi cùng dữ liệu di động.
      Mã kiểm tra: LANTERN-71.
Owner: user-test-a
Expected pendingSync: true
Expected ID: được app sinh offline, ghi nhận giá trị thực
```

**Ca phụ độc lập:** Nếu muốn kiểm tra Unicode, tạo N-D `Tiêu đề Unicode: Đà Lạt 🌿`. Nếu muốn kiểm tra note trùng tiền tố, tạo N-C `Nhật ký mất mạng 03`. Không gộp N-C/N-D vào kết quả đếm của OFF-CORE khi chưa tạo trong cùng fixture.

### 27.2. Các bước bắt buộc

1. Ghi thiết bị, Android version, app build và DB schema version.
2. Xác nhận phiên offline có quyền xem dữ liệu local.
3. Ngắt toàn bộ đường Internet, kiểm tra Wi‑Fi, mobile và transport khác.
4. Xác minh backend thử nghiệm không truy cập được; không gửi token/nội dung cá nhân.
5. Mở danh sách ghi chú.
6. Tạo note theo dữ liệu OFF-CORE.
7. Nhấn Lưu, ghi nhận thông báo **Đã lưu trên thiết bị**.
8. Xác nhận Room có record và `pendingSync=true`.
9. Tìm `Nhật ký mất mạng 01`; mở kết quả.
10. Kiểm tra nội dung và ghi lại ID.
11. Quay lại, tìm `LANTERN-71`, xác nhận cùng ID.
12. Tìm `KHÔNG_CÓ_NOTE_999`, xác nhận no-results state.
13. Không bật mạng, kết thúc tiến trình app một cách có kiểm soát.
14. Mở lại app, tìm `LANTERN-71`.
15. Mở lại **cùng ghi chú**, so sánh ID, title, body và trạng thái pending.
16. Ghi PASS/FAIL từng bước và kết luận; giữ trạng thái mạng tắt tới cuối.
17. **Sau đó** nếu bài thực hành mở rộng yêu cầu, bật mạng và kiểm tra đồng bộ riêng.

### 27.3. Biên bản nghiệm thu

| Mã | Điều phải thấy | Quan sát | PASS/FAIL/NOT RUN |
| --- | --- | --- | --- |
| C01 | Mọi đường Internet tắt. | [Điền] | [Điền] |
| C02 | App vẫn mở được danh sách local. | [Điền] | [Điền] |
| C03 | Tạo N-A và commit Room. | [Điền] | [Điền] |
| C04 | UI báo “Đã lưu trên thiết bị”. | [Điền] | [Điền] |
| C05 | Không có thông báo “Đã đồng bộ” sai. | [Điền] | [Điền] |
| C06 | Tìm tiêu đề trả N-A. | [Điền] | [Điền] |
| C07 | Tìm `LANTERN-71` trả cùng N-A. | [Điền] | [Điền] |
| C08 | Tìm từ không có kết quả hiển thị empty đúng. | [Điền] | [Điền] |
| C09 | Mở chi tiết đúng ID, title, body. | [Điền] | [Điền] |
| C10 | App được mở lại khi vẫn offline. | [Điền] | [Điền] |
| C11 | Cùng ID/title/body sau reopen. | [Điền] | [Điền] |
| C12 | `pendingSync=true` sau reopen. | [Điền] | [Điền] |
| C13 | WorkManager không chặn create/search/open. | [Điền] | [Điền] |
| C14 | Không có dữ liệu test bị xóa hoặc nhân đôi. | [Điền] | [Điền] |
| C15 | TalkBack/keyboard dùng được nếu test phạm vi này. | [Điền] | [Điền] |

**Không điền PASS giả định** nếu chỉ mới viết code hoặc chưa chạy trên emulator/thiết bị. Ghi `NOT RUN` cho bài test chưa thực hiện và nêu rõ lý do.

### 27.4. Tiêu chí PASS toàn luồng

- Điều kiện **OFF-FULL** được xác nhận và duy trì xuyên suốt.
- Ghi chú **được Room commit** khi không có mạng.
- UI thông báo **đã lưu cục bộ**, chưa có server ack nên vẫn pending.
- Tìm kiếm bằng title/body trả đúng bản ghi theo owner.
- No-result được hiển thị như một kết quả hợp lệ, không phải lỗi mạng.
- Mở detail bằng ID, không lấy object chỉ nằm trong RAM.
- Sau kết thúc tiến trình và khởi động lại app, nội dung đã lưu còn nguyên.
- Không ghi chú nào bị nhân đôi chỉ do tìm/mở lại.
- Không cần bật lại mạng để bất kỳ bước bắt buộc nào đạt PASS.

**Không thể kết luận PASS** nếu một bước bắt buộc chỉ hoạt động sau khi bật lại mạng hoặc nếu không có bằng chứng dữ liệu đã commit.

### 27.5. Đầu ra học viên cần nộp

Một báo cáo ngắn gồm:

- Ảnh chụp/cấu hình xác minh thiết bị offline, không chứa dữ liệu riêng tư.
- Mã hoặc sơ đồ đường `Compose → ViewModel → Repository → Room`.
- Entity và DAO tạo/tìm/mở lại.
- Biên bản kịch bản OFF-CORE.
- ID và dữ liệu test đã đối chiếu trước/sau restart.
- Trạng thái `pendingSync` trong suốt bài.
- Ít nhất một test Room dùng file trên đĩa và một test tìm kiếm cục bộ.
- Phân loại rõ test thực hiện, chưa thực hiện, lỗi và các giới hạn.

Không cần nộp token, tên người dùng thật, database cá nhân hoặc log có nội dung nhạy cảm.

## 28. Câu hỏi tự kiểm tra

1. Vì sao chỉ bật Airplane mode chưa đủ để khẳng định một thiết bị không còn Internet?
2. Tắt Wi‑Fi nhưng dữ liệu di động còn bật có phải test OFF-FULL không?
3. Vì sao API server trả 503 không chứng minh điện thoại đã offline?
4. Để tạo ghi chú khi không có mạng, thao tác nào phải thành công trước khi UI báo đã lưu?
5. Vì sao một ghi chú chỉ tồn tại trong ViewModel/`remember` chưa đủ?
6. `rememberSaveable` có thay thế Room cho nội dung dài và lưu bền vững không?
7. Lợi ích của việc client sinh UUID ngay khi tạo note là gì?
8. Vì sao cần phân biệt hành động tạo mới và upsert?
9. Trong repository mẫu, vì sao `create()` trả ID sau `dao.insert()`?
10. Có nên đặt Room databaseBuilder trong một composable không?
11. Khi người dùng nhập từ khóa, search offline nên đọc nguồn nào?
12. Khi `observeSearch` trả danh sách rỗng, có phải lỗi mạng không?
13. `LIKE` với `%` và `_` có điều gì đặc biệt?
14. Vì sao `LIKE` mặc định chưa đủ để tìm tiếng Việt không dấu?
15. Tại sao cần điều kiện `ownerId` trong query mở chi tiết?
16. Vì sao điều hướng bằng list index không ổn định?
17. Khi mở lại ứng dụng, nội dung phải được khôi phục từ đâu?
18. Đóng/mở app có đồng nghĩa app data bị xóa không?
19. `adb shell pm clear` có thích hợp làm bước kiểm tra dữ liệu tồn tại sau reopen không?
20. `pendingSync = true` cho biết điều gì?
21. Room insert thành công có đồng nghĩa server đã nhận note không?
22. WorkManager với `NetworkType.CONNECTED` có bảo đảm server truy cập được không?
23. Khi app bị force-stop, có thể dùng việc worker chưa chạy để kết luận Room lưu sai không?
24. Vì sao đồng bộ POST cần idempotency khi retry?
25. Nếu enqueue WorkManager thất bại sau Room commit, cần cơ chế nào để không bỏ sót sync quan trọng?
26. Test Room in-memory có chứng minh dữ liệu vẫn còn sau process death không?
27. Vì sao cần test Room file DB đóng rồi mở lại?
28. Một Compose UI test có thể hiển thị “Đã lưu” mà database chưa tồn tại không?
29. Nếu người dùng tìm không thấy note sau restart nhưng query Room có bản ghi, cần kiểm tra gì?
30. Vì sao offline test cần giữ mạng tắt tới bước cuối thay vì bật lại lúc tìm kiếm?
31. Khi storage full và insert lỗi, UI có được báo “Đã lưu” không?
32. Làm thế nào phân biệt “đã lưu cục bộ”, “chờ đồng bộ” và “đã đồng bộ”?
33. Vì sao không nên tự làm mới timestamp chỉ khi mở chi tiết?
34. Khi có hai ghi chú trùng tiêu đề, cần so sánh thuộc tính nào để biết mở đúng?
35. Nếu sản phẩm có 100.000 ghi chú, điều gì cần thay đổi so với `Flow<List<Note>>` trong ví dụ?
36. Có cần Room migration khi ứng dụng đã phát hành và muốn thêm cột `pendingSync` không?
37. WorkManager có thể tự xử lý xung đột hai thiết bị nếu không có quy tắc nghiệp vụ không?
38. Vì sao OFF-CORE PASS không đồng nghĩa mọi tính năng trong app đều hoạt động ngoại tuyến?

### 28.1. Gợi ý tự đối chiếu

1. Thiết bị có thể bật lại Wi‑Fi hoặc dùng các đường kết nối khác.
2. Không; vẫn có thể có Internet qua mobile data.
3. Server lỗi khác với việc thiết bị mất Internet.
4. Room insert/transaction commit cục bộ.
5. State RAM mất khi composition/tiến trình bị hủy.
6. Không; saved state không phải database bền vững.
7. Có ID ổn định ngay khi offline, hỗ trợ điều hướng và đồng bộ.
8. Create mới cần phát hiện trùng ID; upsert có chính sách cập nhật riêng.
9. Đảm bảo chỉ báo success sau khi lệnh ghi hoàn tất.
10. Không; khởi tạo qua app container/DI, dùng chung.
11. Room DAO qua repository/Flow.
12. Không; empty result là kết quả hợp lệ.
13. Chúng là wildcard, cần escape khi muốn tìm literal.
14. Không tự chuẩn hóa dấu/locale cho mọi ngôn ngữ.
15. Tách dữ liệu theo hồ sơ, tránh đọc sai owner.
16. Index thay đổi khi sort/insert/delete/restart.
17. Room file cục bộ, truy vấn bằng ID.
18. Không; app data vẫn còn khi app bị đóng/tiến trình kết thúc thông thường.
19. Không; nó xóa dữ liệu ứng dụng.
20. Thay đổi cục bộ còn chờ xác nhận đồng bộ.
21. Không; đó chỉ là lưu trên thiết bị.
22. Không; vẫn phải xử lý DNS/timeout/API error.
23. Không; force-stop có quy tắc lịch nền riêng, không phải phép thử mất dữ liệu Room.
24. Tránh tạo bản ghi trùng khi server đã xử lý nhưng response bị mất.
25. Transactional outbox hoặc quét lại thay đổi pending trong DB.
26. Không; database in-memory không đại diện file tồn tại sau đóng/mở.
27. Xác nhận ghi chú đã commit thực sự nằm trên đĩa.
28. Có; UI test tĩnh dùng fake state không chứng minh Room.
29. Owner/filter/query, navigation và logic ViewModel.
30. Để chứng minh đường Create/Search/Reopen không phụ thuộc mạng.
31. Không; phải báo lỗi và bảo vệ nội dung người dùng vừa nhập.
32. Đặt trạng thái riêng, chỉ đổi sang synced khi server xác nhận.
33. Đọc không phải thao tác sửa; timestamp mới làm item nhảy và sync sai.
34. ID ổn định, cùng owner và body dữ liệu đối chiếu.
35. Paging 3, index/FTS, tránh tải toàn bộ vào RAM.
36. Có; tăng version, migration bảo toàn dữ liệu và test các đường nâng cấp.
37. Không; cần conflict policy, revision và idempotency.
38. Bài chỉ kiểm chứng luồng cốt lõi với fixture và điều kiện đã nêu.

## 29. Ghi nhớ

- **Kiểm thử ngoại tuyến phải tắt toàn bộ đường Internet**, không chỉ có icon Airplane mode hoặc một API trả lỗi.
- **Tạo → tìm → mở lại** là chuỗi có bằng chứng: Room commit, local query và reopen cùng ID/nội dung sau khi app được khởi động lại.
- **Room là nguồn dữ liệu chính** cho ghi chú offline-first; Compose hiển thị qua ViewModel/Flow.
- **Lưu thành công cục bộ khác đồng bộ thành công**. Khi chưa có server confirmation, giữ `pendingSync = true` và hiển thị đúng trạng thái.
- **Tìm kiếm offline phải dùng DAO/SQLite**; một kết quả trống không phải lỗi mạng.
- **Truyền noteId ổn định** qua navigation, rồi đọc lại từ Room; đừng phụ thuộc object hoặc vị trí list trong RAM.
- **Nhấn Lưu phải đợi Room commit** trước khi báo “Đã lưu trên thiết bị”. Nếu I/O lỗi thì phải báo lỗi.
- **App/process restart không xóa Room**, nhưng `pm clear`/uninstall hoặc destructive migration có thể xóa dữ liệu.
- **WorkManager chỉ điều phối sync**, không được chặn tạo/tìm/mở note offline. Retry cần idempotency và chính sách conflict.
- **Test Room file thực và E2E tắt mạng bổ trợ nhau**: unit test/Preview hoặc in-memory DB một mình chưa đủ.
- Với dữ liệu lớn, dùng **index, FTS, Paging 3 và đo hiệu năng** theo nhu cầu thực.
- Giữ bảo mật cho tài khoản và dữ liệu ghi chú, kể cả khi không có mạng; không nới lỏng quyền chỉ để test PASS.
- **Báo cáo đúng trạng thái PASS/FAIL/NOT RUN**, không tuyên bố đã chạy các phép đo chưa thực hiện.

### Tài liệu tham khảo chính thức

- [Android Developers — Build an offline-first app](https://developer.android.com/topic/architecture/data-layer/offline-first).
- [Android Developers — Data layer và source of truth](https://developer.android.com/topic/architecture/data-layer).
- [Android Developers — Room database](https://developer.android.com/training/data-storage/room).
- [Android Developers — Define Room entities](https://developer.android.com/training/data-storage/room/defining-data).
- [Android Developers — Access Room data via DAO](https://developer.android.com/training/data-storage/room/accessing-data).
- [Android Developers — Test and debug Room](https://developer.android.com/training/data-storage/room/testing-db).
- [Android Developers — ViewModel](https://developer.android.com/topic/libraries/architecture/viewmodel).
- [Android Developers — State in Compose](https://developer.android.com/develop/ui/compose/state).
- [Android Developers — Navigation with Compose](https://developer.android.com/develop/ui/compose/navigation).
- [Android Developers — WorkManager overview](https://developer.android.com/topic/libraries/architecture/workmanager).
- [Android Developers — WorkManager constraints](https://developer.android.com/develop/background-work/background-tasks/persistent/getting-started/define-work).
- [Android Developers — Android testing overview](https://developer.android.com/training/testing).
- [Android Developers — Paging 3](https://developer.android.com/topic/libraries/architecture/paging/v3-overview).
- [SQLite — LIKE operator](https://www.sqlite.org/lang_expr.html#like).
- [SQLite — FTS5](https://www.sqlite.org/fts5.html).
