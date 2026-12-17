# Quản lý tệp trong sandbox và vòng đời tệp tạm

Một ứng dụng di động thường tạo ra nhiều tệp hơn những gì người dùng nhìn thấy: ảnh vừa chụp, bản PDF vừa tải, file đính kèm đang chờ upload, hình thu nhỏ (thumbnail), ảnh đã giải mã để hiển thị, dữ liệu được chia sẻ sang ứng dụng khác và file trung gian khi import. Nếu mọi thứ đều được ghi vào thư mục `cache` rồi dùng làm nguồn dữ liệu lâu dài, hệ điều hành có thể dọn tệp ngay lúc ứng dụng cần gửi báo cáo. Ngược lại, nếu mọi file tạm đều được giữ mãi trong vùng lưu bền vững, thiết bị sẽ dần hết dung lượng, rò ảnh riêng tư và khiến thao tác đăng xuất không thực sự dọn sạch dữ liệu.

Bài thuộc chương **Lưu trữ cục bộ** của mô-đun **MOBILE_APPLICATION_DEVELOPMENT**: thiết kế, kiểm thử và phát hành ứng dụng Android/iOS; sử dụng SDK gốc, vòng đời ứng dụng, quyền truy cập, lưu trữ ngoại tuyến, tác vụ nền và cân nhắc giải pháp đa nền tảng. Trọng tâm là **phân loại tệp theo độ bền, định nghĩa owner, lưu theo sandbox an toàn và kiểm soát toàn bộ vòng đời của file tạm** — từ lúc được tạo, đang dùng, được giữ lại, đến khi đủ điều kiện xóa.

**Nguyên tắc:** **dữ liệu người dùng đã được ứng dụng nhận trách nhiệm bảo quản không được phụ thuộc vào cache/tệp tạm có thể bị xóa bất cứ lúc nào**. Chỉ xóa file sau khi đã chứng minh không còn operation, UI, upload hay bản ghi cần nó; một lệnh hủy task hoặc trả HTTP 200 riêng lẻ chưa đủ chứng minh file có thể dọn.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt vùng **app-private persistent**, **cache**, **temporary**, **user-visible/shared documents**, và dữ liệu ngoài sandbox do content provider/file provider quản lý.
2. Chọn đúng vị trí lưu trên Android: `filesDir`, `noBackupFilesDir`, `cacheDir`, `getExternalFilesDir`, `externalCacheDir`, MediaStore và Storage Access Framework (SAF).
3. Chọn đúng vị trí lưu trên iOS: `Documents`, `Application Support`, `Caches`, `temporaryDirectory`, App Groups và tài liệu từ Files/document provider.
4. Thiết kế vòng đời `IMPORTING → STAGED → VALIDATED → COMMITTED → PENDING_UPLOAD → SYNCED/RETAINED → ELIGIBLE_FOR_CLEANUP → DELETED` với owner, file ID và chính sách retention cụ thể.
5. Copy file từ `content://` trên Android hoặc security-scoped URL trên iOS **không giả định có đường dẫn tệp thật** và không giữ mở quyền quá lâu.
6. Viết tệp theo cách hạn chế dữ liệu nửa chừng; hiểu giới hạn của atomic rename và transaction database khi hai hệ thống lưu trữ không có chung transaction.
7. Áp dụng TTL, quota, lease và cleanup idempotent để tránh xóa file đang được sử dụng hoặc file offline chưa upload.
8. Xác minh cách chia sẻ tệp tạm qua `FileProvider`/share sheet, xử lý logout/account switching, backup và dữ liệu nhạy cảm.
9. Tạo ma trận kiểm thử file lifecycle trên trình giả lập và **thiết bị thật** với trường hợp process death, storage pressure, mất mạng và quyền bị thu hồi.

## 2. Tình huống xuyên suốt: Nhật ký công việc ngoại tuyến

Ứng dụng **Nhật ký công việc** cho nhân viên hiện trường tạo ghi chú và chụp ảnh thiết bị. Người dùng A có thể làm việc khi không có mạng; ảnh phải còn trong thiết bị tới khi server xác nhận đã lưu theo hợp đồng. Sau đó app có thể giữ lại ảnh gốc để xem offline hoặc xóa bản sao không còn cần, tùy chính sách do sản phẩm quyết định.

| Tệp/đối tượng | Nguồn | Owner | Mục đích |
|---|---|---|---|
| `img-A101-original` | Ảnh người dùng chọn từ Files/Photos | Tài khoản A, công việc CV-A101 | Bản đính kèm gốc cần lưu và đồng bộ |
| `imp-A101-42.part` | Bản sao đang copy từ provider | Phiên import cụ thể | File trung gian, chưa được xác thực |
| `thumb-A101-360.webp` | Ảnh thumbnail tạo từ bản gốc | Cache của A | Hiển thị nhanh, tái tạo được |
| `upload-A101-7` | Pending operation của revision 7 | Tài khoản A | Tham chiếu file cần upload |
| `img-B201-original` | Ảnh đã lưu local của B | Tài khoản B | Không được xóa khi A đăng xuất |

### 2.1. Hợp đồng nghiệp vụ của ví dụ

- Người dùng chọn ảnh và nhấn **Lưu công việc**. Ứng dụng chỉ báo **“Đã lưu trên thiết bị”** sau khi ảnh đã được đưa vào vùng lưu bền vững theo chính sách và metadata/operation liên quan đã được commit.
- Trong lúc nhập hoặc copy, file `.part` là **tạm** và có thể bị loại nếu import thất bại/chưa được người dùng xác nhận. Không đưa `.part` vào bản ghi như một ảnh đã lưu thành công.
- Khi server chưa ACK operation, bản gốc đang chờ upload **không đủ điều kiện xóa vì TTL của cache**.
- Thumbnail có thể được lưu ở cache; khi mất thumbnail, ứng dụng tạo lại từ bản gốc nếu còn quyền đọc.
- Ảnh nguồn do người dùng chọn từ app khác **không được mặc định xóa trên thiết bị của họ** khi xóa bản sao trong sandbox.
- Khi tài khoản A đăng xuất theo chính sách xóa dữ liệu local của A, cleanup chỉ xóa file/operation thuộc A và không xóa tài nguyên B.
- Không đưa ảnh, tên khách hàng hoặc token thật vào log kiểm thử; dùng fixture tổng hợp.

Các ID, kích thước và giới hạn dùng trong bài là **dữ liệu minh họa**, không phải yêu cầu mặc định của Android hoặc iOS. Mọi con số khi triển khai thật cần dựa vào UX, ngân sách dung lượng, privacy policy, backend upload contract và thiết bị mục tiêu.

## 3. Hiểu đúng khái niệm sandbox

**Sandbox** là ranh giới truy cập tài nguyên của ứng dụng do hệ điều hành quản lý. Android và iOS đều có vùng lưu riêng cho app, nhưng khác nhau về cơ chế cấp quyền, backup, app extension và chia sẻ dữ liệu.

Sandbox giúp giảm việc ứng dụng khác đọc/ghi tùy tiện vào dữ liệu riêng tư. Tuy nhiên sandbox **không đồng nghĩa**:

- Mọi dữ liệu trong sandbox đều được mã hóa bằng một khóa riêng cho từng tài khoản.
- Hệ điều hành không bao giờ xóa cache hoặc tệp tạm.
- File xóa khỏi thư mục nghĩa là mọi byte đã biến mất khỏi flash/backup.
- Content URI/document URL từ ngoài sandbox luôn truy cập được sau khi đóng app.
- Một file được lưu trong sandbox sẽ tự còn sau uninstall/clear app data.
- Tất cả vùng lưu như app-specific external storage đều có cùng mức bảo vệ, hành vi backup và điều kiện khả dụng trên mọi Android version.
- Tên file/path nhận từ API, deep link hay người dùng có thể ghép trực tiếp vào thư mục an toàn.

### 3.1. Bốn câu hỏi trước khi ghi file

1. **Có thể tái tạo không?** Thumbnail hoặc response cache có thể tái tạo; ảnh chụp chưa upload có thể là bản duy nhất.
2. **Cần tồn tại bao lâu?** Qua một màn hình, một phiên, process death, nhiều ngày offline, hay cho đến khi user tự xóa?
3. **Ai sở hữu?** Tài khoản A, tài khoản B, toàn app, một import session, một background transfer hay một app extension?
4. **Ai có thể sử dụng sau này?** UI, database, WorkManager, background URLSession, share sheet, document provider hay backup/restore?

Không quyết định chỉ dựa trên đuôi `.jpg`/`.pdf` hoặc tên biến `temporaryFile`. Mục đích và cam kết bảo quản mới xác định nên dùng thư mục nào.

## 4. Ma trận nơi lưu: persistent, cache và tạm

| Nhóm dữ liệu | Đặc điểm | Ví dụ ứng dụng | Chính sách xóa |
|---|---|---|---|
| **Persistent app-private** | App quản lý bền vững trong sandbox; cần cân nhắc backup | Ảnh chưa upload, bản nháp đã cam kết lưu | Chỉ xóa theo user/retention/ACK và policy |
| **Persistent nhưng không backup** | App quản lý bền vững, loại khỏi backup theo API phù hợp | File có thể lấy lại nhưng phải giữ qua process death trên thiết bị hiện tại | Xóa theo policy và xử lý khi app data mất |
| **Cache** | Có thể bị hệ thống hoặc app xóa khi cần | Thumbnail, response đã có nguồn tái tạo | Phải chịu cache miss; eviction an toàn |
| **Temporary/staging** | File dùng trong một thao tác chuyển đổi/import/export | `.part`, PDF render tạm, staging upload | Xóa sau thao tác hoặc cleanup thất bại/restart |
| **User-visible document** | Người dùng sở hữu hoặc app xuất tài liệu, có thể ngoài sandbox | PDF lưu qua Files/MediaStore/SAF | Không xóa không có quyền/ý định của user |
| **Shared app-group/file-provider** | Chia sẻ có ranh giới và quyền riêng | Widget/extension, file gửi qua URI | Phải có owner, thời hạn grant và cleanup riêng |

### 4.1. Câu hỏi: cache có được dùng cho “ảnh offline” không?

**Chỉ khi mất ảnh cache không làm mất dữ liệu cần bảo quản.** Nếu server đã lưu bản gốc và người dùng có thể tải lại khi có mạng, cache có thể là một lựa chọn cho ảnh hiển thị. Nếu ảnh vừa chụp là bản duy nhất và **chưa gửi server**, dùng cache làm nguồn duy nhất là rủi ro mất dữ liệu. Tệp đã được đưa vào hàng đợi sync cần ở một kho bền vững đủ lâu cho đến khi quá trình upload được xác nhận hoặc người dùng đồng ý xóa.

## 5. Android: các thư mục và cơ chế lưu tệp

Android cung cấp nhiều vùng lưu. Không được lấy mọi file path bằng phép nối chuỗi thủ công từ tên gốc do người dùng cung cấp.

| API/vùng | Loại | Khi dùng | Chú ý |
|---|---|---|---|
| `context.filesDir` | Internal app-private persistent | File công việc, ảnh chưa upload, dữ liệu app có trách nhiệm giữ | Có thể thuộc phạm vi backup mặc định tùy cấu hình; dọn theo account |
| `context.noBackupFilesDir` | Internal app-private persistent, không nằm trong Auto Backup thông thường | File app quản lý cần còn trên thiết bị nhưng không khôi phục qua backup | **Không** có nghĩa chỉ tồn tại tạm hoặc tự mã hóa |
| `context.cacheDir` | Internal cache | Thumbnail và dữ liệu tái tạo được | Hệ điều hành có thể thu hồi; không dựa vào tồn tại |
| `context.externalCacheDir` | App-specific external cache | Cache lớn khi phù hợp thiết bị | Có thể không sẵn sàng; không dùng cho duy nhất bản gốc |
| `context.getExternalFilesDir(type)` | App-specific external persistent | Media/file app quản lý với dung lượng phù hợp | Có thể phụ thuộc volume; chính sách truy cập thay đổi theo OS |
| `MediaStore` | Shared media collection | Ảnh/video/audio người dùng muốn xuất hiện trong thư viện chung | Dùng content URI, không coi media chung là file private của app |
| `Storage Access Framework (SAF)` | Document do provider/user cấp | Import/export tài liệu từ Files, cloud drive, USB | Content URI, permission/grant và provider có thể thay đổi |
| `FileProvider` | Chia sẻ app-private file qua content URI | Gửi PDF/ảnh tạm cho app khác | Cấp quyền URI có phạm vi, không share raw `file://` |

### 5.1. Internal files và no-backup không phải cache

`filesDir` và `noBackupFilesDir` là vùng **persistent trong app-private storage**, thường còn qua process death và khởi động lại, trừ khi app/user/OS có hành động xóa dữ liệu liên quan. `noBackupFilesDir` có chính sách loại trừ backup trong phạm vi API hỗ trợ; nó không có hợp đồng “tự động xóa khi app không dùng”. Nếu tệp cần giữ đúng một tuần, **app phải tự quản lý retention**.

Sao lưu Android phụ thuộc phiên bản, target SDK, cấu hình backup/data extraction rules và thiết bị/tài khoản. Không nói “filesDir chắc chắn luôn backup” hoặc “cứ ở internal là không bao giờ rò”. Những dữ liệu riêng tư nên được phân loại và xem xét mã hóa, backup exclusion, chính sách xóa và quản lý khóa.

### 5.2. App-specific external storage và quyền

`getExternalFilesDir` cho app-specific files trên bộ nhớ ngoài theo khái niệm Android. Với các phiên bản Android hiện đại, app thông thường **không cần yêu cầu quyền lưu trữ rộng** chỉ để quản lý app-specific external directory của chính mình, nhưng cần kiểm tra khả dụng volume và API/OS hỗ trợ.

**Không giả định external storage luôn có**, hoặc mọi thiết bị có SD card vật lý, hoặc app-specific external storage có cùng bảo vệ với internal storage. Khi file là tài sản nhạy cảm/duy nhất, xem xét internal storage hoặc một thiết kế quản lý bảo mật/độ bền riêng.

### 5.3. Đừng suy đường dẫn thật từ `content://`

SAF, MediaStore, Photos/cloud provider có thể trả `Uri` kiểu `content://`. Một `Uri` là **tham chiếu tài nguyên qua ContentResolver**, không phải file path để chạy `File(uri.path!!)`. File có thể nằm ở cloud, trong provider riêng hoặc cần được tải theo stream; `DISPLAY_NAME` và `SIZE` do provider cung cấp chỉ là metadata, cần được xem như **không đáng tin cho bảo mật**.

Để giữ file offline độc lập với provider, ứng dụng thường cần **copy stream sang vùng app-private phù hợp** và sau đó commit. Nếu sản phẩm thật muốn giữ tham chiếu thay vì copy, cần lưu URI permission có thể duy trì theo hợp đồng SAF và thiết kế cho trường hợp quyền bị thu hồi hoặc provider xóa/move tài liệu.

## 6. iOS: Documents, Application Support, Caches và tmp

iOS cung cấp các vị trí phổ biến qua `FileManager`. Đây là phân loại theo mục đích, không phải đường dẫn cố định để hardcode.

| Vị trí | Mục đích | Ví dụ | Backup/retention |
|---|---|---|---|
| `Documents` | Tài liệu/ngữ liệu người dùng quản lý và muốn giữ | Bản báo cáo đã xuất, file do người dùng tạo | Thường thuộc dữ liệu cần bảo quản/backup theo policy |
| `Application Support` | Dữ liệu bền vững app quản lý, không phải tài liệu user duyệt trực tiếp | Ảnh chưa sync, database support files | Thường được giữ/backup nếu không có exclusion |
| `Caches` | Dữ liệu có thể tái tạo | Thumbnail, response cache | Có thể bị hệ điều hành dọn, không backup theo chính sách thông thường |
| `temporaryDirectory` (`tmp`) | File làm việc ngắn hạn | Import staging, export PDF tạm | Có thể được hệ thống xóa khi app không chạy; **không có lịch xóa đảm bảo** |
| **App Group container** | Dữ liệu chia sẻ giữa app và extension có entitlement | Widget hoặc share extension | Không tự cấp quyền cho app khác; cần scope/cleanup và backup policy |
| **Document provider/security-scoped URL** | Tài liệu ngoài sandbox mà user chọn | File từ iCloud Drive, Files, provider khác | Quyền truy cập có vòng đời, có thể bị thu hồi; không coi là URL local vĩnh viễn |

### 6.1. Không dùng `tmp` để giữ ảnh chưa upload

`FileManager.default.temporaryDirectory` là nơi tiện để dựng file tạm, nhưng hệ thống có thể thu hồi nội dung sau khi app không chạy. Nếu quá trình đồng bộ phải tiếp tục qua nhiều ngày offline hoặc process death, **đưa bản cần giữ vào Application Support/Documents phù hợp trước khi báo “Đã lưu trên thiết bị”**. Background transfer có thể cần file nguồn thực sự nằm ở nơi tồn tại đủ lâu.

### 6.2. Tạo thư mục app-managed với FileManager

```swift
import Foundation

struct AppStoragePaths {
    let appSupport: URL
    let cache: URL
    let temporary: URL

    static func resolve(fileManager: FileManager = .default) throws
        -> AppStoragePaths {
        let support = try fileManager.url(
            for: .applicationSupportDirectory,
            in: .userDomainMask,
            appropriateFor: nil,
            create: true
        )
        let caches = try fileManager.url(
            for: .cachesDirectory,
            in: .userDomainMask,
            appropriateFor: nil,
            create: true
        )
        return AppStoragePaths(
            appSupport: support,
            cache: caches,
            temporary: fileManager.temporaryDirectory
        )
    }
}
```

Hàm này chỉ xác định đường dẫn; **chưa tạo namespace A/B** và chưa gắn file protection/backup policy. Ở iOS, không hardcode `/var/mobile/Containers/...` vì sandbox path có thể thay đổi sau cài đặt/restore. Lưu **ID tương đối và owner** trong database, từ đó dựng URL trên thiết bị hiện hành.

## 7. File lifecycle: định nghĩa trạng thái trước khi viết code

### 7.1. Mô hình nguồn – staging – commit – cleanup

```mermaid
flowchart TD
    PICK["Người dùng chọn ảnh / chụp ảnh"] --> STAGE["IMPORTING: stream vào .part"]
    STAGE -->|Lỗi/hủy| DISCARD["Xóa .part, giữ dữ liệu cũ"]
    STAGE -->|Copy đủ| CHECK["VALIDATED: size, type, quyền, checksum nếu cần"]
    CHECK -->|Sai| DISCARD
    CHECK -->|Đúng| PROMOTE["Promote sang persistent store"]
    PROMOTE --> META["DB commit: attachment + pending operation"]
    META -->|Thành công| SAVED["COMMITTED: đã lưu trên thiết bị"]
    META -->|Lỗi| REPAIR["Journal/reconcile file mồ côi"]
    SAVED --> QUEUE["PENDING_UPLOAD: giữ bản gốc"]
    QUEUE -->|Server ACK đúng operation| RETAIN{"Còn cần xem offline?"}
    RETAIN -->|Có| KEEP["RETAINED: giữ tới retention/user action"]
    RETAIN -->|Không| CLEAN["ELIGIBLE_FOR_CLEANUP"]
    KEEP -->|User xóa/retention hết| CLEAN
    CLEAN --> VERIFY["Kiểm tra owner + active leases + refs"]
    VERIFY -->|Đủ điều kiện| REMOVE["DELETED / kiểm tra hậu xóa"]
    VERIFY -->|Đang dùng| KEEP
```

Sơ đồ là **hợp đồng logic**, không có nghĩa filesystem và database cùng hỗ trợ một transaction duy nhất. Để tránh mất ảnh khi app chết giữa promote và commit, cần một **file manifest/cleanup journal** hoặc quy trình reconcile có thể chạy lại.

### 7.2. Bộ trạng thái tối thiểu

| Trạng thái | Ý nghĩa | Có được xóa tự động? |
|---|---|---|
| `IMPORTING` | Đang copy stream; file chưa hoàn chỉnh | Có thể cleanup khi bị hủy/chắc chắn owner không còn dùng |
| `STAGED` | Đã copy đủ nhưng chưa commit | Có thể dọn nếu thất bại/hết hạn và không có lease |
| `VALIDATED` | Đã qua kiểm tra đầu vào | Chưa được coi là dữ liệu người dùng đã lưu |
| `COMMITTED` | File bền vững và metadata/record đã được xác nhận | **Không** theo TTL cache |
| `PENDING_UPLOAD` | Chưa có backend ACK cho revision | **Không**, trừ khi user quyết định xóa |
| `UPLOADING` | Worker/transfer đang dùng nguồn | **Không** chỉ vì quá hạn age |
| `SYNCED_RETAINED` | Có ACK nhưng sản phẩm vẫn giữ offline | Chỉ theo retention/user action |
| `ELIGIBLE_FOR_CLEANUP` | Đã hết tham chiếu và không có công việc còn cần | Có thể cleanup có điều kiện |
| `DELETING` | Đang xóa; crash có thể xảy ra | Retry idempotent |
| `DELETED` | Tệp không còn truy cập qua đường app quản lý | **Không** đồng nghĩa xóa mọi bản sao cloud/backup |

Thay vì chỉ một cờ `isTemporary`, sử dụng **owner, purpose, state, createdAt, lastUsedAt, activeLease, retentionPolicy, pendingOperationId** hoặc dữ kiện tương đương để đưa ra quyết định xóa.

## 8. Đặt tên, đường dẫn và metadata an toàn

### 8.1. Không dùng tên người dùng làm file path

Ví dụ một tệp từ provider có `DISPLAY_NAME = "../../reports/private.jpg"`, hoặc một backend trả tên file trùng nhau. Nếu ghép thẳng tên đó vào thư mục app, có thể tạo path traversal, ghi đè file hoặc làm tên file khác nhau giữa Unicode normalization.

**Giải pháp gợi ý:**

- Sinh ID opaque (UUID hoặc ID ngẫu nhiên) cho tên file trong sandbox: `attachment-<uuid>.bin`.
- Lưu **tên hiển thị** riêng sau kiểm tra/escape phù hợp UI, không dùng nó làm khóa filesystem.
- Chọn extension sau khi kiểm tra format/contract; **không tin extension hoặc MIME provider** như bằng chứng file an toàn.
- Phân vùng thư mục theo `accountScope`, rồi theo loại dữ liệu. File manager phải dựng path từ trusted root + trusted ID.
- Không dùng path nhận từ deep link/JSON để làm lệnh xóa mà không kiểm tra canonical path, symlink, root và owner. Trên nền tảng có cách mở file an toàn hơn như file-descriptor relative operations, cần cân nhắc nếu threat model có untrusted filesystem mutations.
- Database lưu **relative object ID**, owner và metadata; không lưu full sandbox absolute path như dữ liệu bền vững qua mọi lần cài/restore.

### 8.2. Metadata và cleanup journal

Ví dụ bảng logic:

| Field | Mục đích | Ví dụ |
|---|---|---|
| `fileId` | ID không lặp | `f-0007` |
| `accountScope` | Owner | `scope-A` |
| `storageClass` | `persistent` / `cache` / `staging` | `persistent` |
| `relativePath` | Path bên dưới root quản lý, không phải URL từ provider | `attachments/f-0007.jpg` |
| `sizeBytes` | Size thực tế sau copy | `12582912` |
| `contentHash` | Kiểm tra integrity/dedupe theo policy | SHA-256 nếu cần |
| `state` | Committed, PendingUpload, Eligible... | `PENDING_UPLOAD` |
| `createdAt`, `lastUsedAt` | Tính retention/cleanup | Thời gian UTC |
| `activeLeaseId` | Operation/file reader đang giữ | `upload-op-12` |
| `pendingOperationId` | Liên kết queue upload | `op-A101-r7` |
| `cleanupMarker` | Công việc dọn dang dở | `DELETING` |

**Không lưu secret trong tên file**; tuyệt đối không đặt signed upload URL, access token, tên khách hàng hoặc đường dẫn riêng tư vào log theo cách dễ truy cập. Nếu có hash/dedupe, cần hiểu tác động quyền riêng tư (nội dung giống nhau có hash giống nhau) và phân vùng dedupe theo account khi cần.

## 9. Android: nhập tài liệu từ ContentResolver vào staging

Khi người dùng chọn ảnh qua Photo Picker, SAF hoặc một content provider khác, bạn có thể nhận `content://...`. Không dùng `File(uri.path)`; đọc qua `ContentResolver.openInputStream` hoặc API cấp file descriptor khi phù hợp.

### 9.1. Hàm copy giới hạn byte và dọn khi thất bại

Ví dụ thực thi trong một coroutine trên dispatcher I/O, copy tối đa **20 MiB** vào thư mục **cache staging**. Tệp chưa được coi là committed; nếu app muốn bảo đảm tồn tại qua process death **sau khi người dùng đã lưu**, bước tiếp theo phải đưa file vào persistent store.

```kotlin
import android.content.Context
import android.net.Uri
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.currentCoroutineContext
import kotlinx.coroutines.ensureActive
import kotlinx.coroutines.withContext
import java.io.File
import java.io.FileNotFoundException
import java.io.FileOutputStream
import java.io.IOException

private const val MAX_IMPORT_BYTES = 20L * 1024 * 1024

suspend fun copyUriToStaging(
    context: Context,
    source: Uri
): File = withContext(Dispatchers.IO) {
    val stagingDir = File(context.cacheDir, "imports")
    if (!stagingDir.isDirectory && !stagingDir.mkdirs()) {
        throw IOException("Không tạo được vùng staging")
    }
    val staged = File.createTempFile("incoming-", ".part", stagingDir)

    try {
        val input = context.contentResolver.openInputStream(source)
            ?: throw FileNotFoundException("Không đọc được nguồn")

        input.use { stream ->
            FileOutputStream(staged).use { output ->
                val buffer = ByteArray(64 * 1024)
                var copied = 0L
                while (true) {
                    currentCoroutineContext().ensureActive()
                    val count = stream.read(buffer)
                    if (count < 0) break
                    if (count == 0) continue
                    copied += count
                    if (copied > MAX_IMPORT_BYTES) {
                        throw IOException("Tệp vượt giới hạn nhập")
                    }
                    output.write(buffer, 0, count)
                }
            }
        }
        currentCoroutineContext().ensureActive()
        staged
    } catch (failure: Throwable) {
        // Cancellation, lỗi I/O, hết dung lượng: xóa file chưa hoàn chỉnh.
        staged.delete()
        throw failure
    }
}
```

**Điều ví dụ thực sự bảo đảm:**

- Tên tệp staging do app sinh, không dựa trên `DISPLAY_NAME` của nhà cung cấp.
- Có giới hạn size **trong quá trình đọc**, không chỉ tin cột `SIZE` có thể rỗng/sai.
- Input/output stream được đóng khi thoát `use`; khi exception/cancellation xảy ra, có nỗ lực xóa file một phần.
- Vòng đọc kiểm tra coroutine cancellation; bản thân một số provider `read()` blocking **không lập tức ngắt** chỉ vì Task bị cancel.
- File trả về vẫn là `.part` trong cache. Caller phải xác minh định dạng, checksum/pixel limits nếu cần, rồi commit/persist **trước khi báo lưu thành công**.

**Điều ví dụ chưa làm:** không xác thực ảnh bằng decoder an toàn, không đo quota tổng của app, không ghi journal, không kiểm chứng quyền đọc còn tồn tại, không triển khai atomic promotion hoặc DB transaction. Trong production, cần thêm xử lý provider trả stream bất thường (ví dụ lặp lại nhiều lần `read() == 0`), I/O timeout nếu stack hỗ trợ, download từ cloud provider, giới hạn decompression và mã lỗi hướng người dùng.

### 9.2. Quyền đọc URI không tồn tại mãi

- Với `ACTION_OPEN_DOCUMENT`/Activity Result API tương ứng, một số URI có **persistable URI grant**. Nếu app thực sự cần truy cập tài liệu về sau, có thể dùng `takePersistableUriPermission` với flag được cấp theo contract, rồi quản lý và `releasePersistableUriPermission` khi không cần.
- Với `ACTION_GET_CONTENT`, Photo Picker hoặc URI do một SDK khác đưa tới, **không mặc định có persistable grant**. API có thể trả `SecurityException` nếu cố giữ quyền không được cấp.
- Nếu sản phẩm cần bảo đảm ảnh có sẵn offline dù nguồn đã bị move/xóa/revoke hoặc provider không còn accessible, cách an toàn thường là **copy dữ liệu vào app-private store** đúng lúc còn quyền.
- Không lưu `content://` như một absolute filesystem path. Đối với URI cần giữ, lưu URI string và loại grant một cách có kiểm soát, kiểm tra lại quyền khi sử dụng.

### 9.3. Loại bỏ file staging đúng thời điểm

Ví dụ:

```kotlin
val staged = copyUriToStaging(context, selectedUri)
try {
    // Cần validate và promote sang persistent store.
    // Đừng coi staged.path là đường dẫn bền vững cho WorkManager.
    validateAndCommit(staged)  // API thuộc ứng dụng, phải tự triển khai.
} finally {
    // Chỉ xóa bản staging. validateAndCommit phải tự tạo bản
    // persistent hoàn chỉnh trước khi trả thành công.
    staged.delete()
}
```

`validateAndCommit` ở trên là **pseudocode ứng dụng**, không phải API của Android SDK. Nếu implementation chỉ di chuyển chính file staging sang nơi khác, `staged.delete()` sau đó thường là no-op vì đường cũ không còn, nhưng cần có hợp đồng rõ. Không viết code chỉ copy một path string vào Room rồi xóa file duy nhất trong `finally`.

## 10. Android: ghi atomically và commit metadata đúng thứ tự

### 10.1. File nhỏ: `AtomicFile`

Android cung cấp `android.util.AtomicFile` để hỗ trợ ghi thay thế file một cách an toàn hơn trước việc ghi dở. Thích hợp cho **metadata nhỏ**, không thay thế một thiết kế storage/database có transaction.

```kotlin
import android.content.Context
import android.util.AtomicFile
import java.io.File
import java.io.FileOutputStream
import java.io.IOException
import java.util.UUID

fun writeMetadataAtomically(
    context: Context,
    id: UUID,
    payload: ByteArray
) {
    val directory = File(context.filesDir, "metadata")
    if (!directory.isDirectory && !directory.mkdirs()) {
        throw IOException("Không tạo được metadata folder")
    }
    val target = AtomicFile(File(directory, id.toString() + ".json"))
    var stream: FileOutputStream? = null

    try {
        val output = target.startWrite()
        stream = output
        output.write(payload)
        target.finishWrite(output)
        stream = null
    } catch (failure: Throwable) {
        stream?.let { target.failWrite(it) }
        throw failure
    }
}
```

Chú ý:

- `AtomicFile` giúp xử lý thay thế một file, **không** cùng transaction với Room hoặc backend.
- Parent directory phải tồn tại; file ID phải do app kiểm soát. Không lưu token/plaintext nhạy cảm vào metadata nếu policy yêu cầu bảo vệ riêng.
- File thay thế atomically không có nghĩa **mọi lỗi phần cứng/power failure đã được loại bỏ**, và không tự đồng bộ snapshot database.
- Với tệp lớn nhiều trăm MiB, không nên tự gom toàn bộ nội dung vào một `ByteArray` trên main thread để gọi hàm này.

### 10.2. File lớn: staging và promote có kiểm tra

Đối với ảnh/video:

1. Tạo tệp staging cùng **filesystem/volume** với đích nếu cần rename có tính nguyên tử.
2. Stream dữ liệu với giới hạn byte, kiểm tra response và flush/close output đúng cách.
3. Xác minh file (size, magic/decoder, checksum nếu contract yêu cầu), rồi promote bằng API file move/rename có hợp đồng cụ thể. Nếu dùng `renameTo`, **kiểm tra giá trị trả về**; API/môi trường có thể không bảo đảm atomic khi khác volume.
4. Ghi attachment metadata và pending operation vào database trong một transaction.
5. Sau commit, UI mới được báo local saved. Nếu crash giữa promote và DB commit, cần phát hiện/cleanup file mồ côi hoặc resume qua journal.

Không gọi `File.renameTo` rồi mặc định thành công; không để file có tên đích nhưng nội dung mới ghi một nửa nếu app đang có reader. Với Android API hỗ trợ `java.nio.file.Files.move` và `ATOMIC_MOVE`, cần xử lý trường hợp filesystem không hỗ trợ atomic move; **không được im lặng fallback sang copy không an toàn rồi vẫn báo đã commit**.

### 10.3. Room transaction chỉ áp dụng cho DB

Ví dụ sử dụng DAO:

```kotlin
import androidx.room.Dao
import androidx.room.Insert
import androidx.room.Transaction

data class AttachmentMetadata(
    val fileId: String,
    val accountScope: String,
    val relativePath: String,
    val sizeBytes: Long
)

// Hai entity cụ thể cần được định nghĩa bằng @Entity trong dự án.
// Ví dụ DAO dưới chỉ minh họa ranh giới transaction.
@Dao
interface AttachmentWriteDao {
    @Insert
    suspend fun insertAttachment(record: AttachmentEntity)

    @Insert
    suspend fun insertPendingUpload(record: PendingUploadEntity)

    @Transaction
    suspend fun commitAttachmentAndOutbox(
        attachment: AttachmentEntity,
        operation: PendingUploadEntity
    ) {
        insertAttachment(attachment)
        insertPendingUpload(operation)
    }
}
```

`AttachmentEntity` và `PendingUploadEntity` là **types thuộc ứng dụng chưa được định nghĩa trong đoạn trích**, phải tạo `@Entity` và khóa tương ứng. Cách viết `@Transaction` trên hàm DAO có thân minh họa transaction nhiều thao tác. Nó chỉ bảo đảm **hai INSERT trong cùng database transaction**; không bao gồm thao tác filesystem vừa hoàn tất. Thiết kế production cần journal/reconcile file orphan.

### 10.4. Bốn cửa sổ lỗi cần có kế hoạch

| Thời điểm crash | Có thể còn | Cách phục hồi |
|---|---|---|
| Đang ghi `.part` | File chưa hoàn chỉnh | Cleanup stale staging nếu không có active lease |
| Đã ghi đủ staging, chưa promote | File đã copy đủ nhưng chưa được commit | Reconcile journal, user có thể thử lại |
| Đã promote persistent, chưa commit DB | Orphan file không có row | Scan manifest/namespace, xác minh rồi dọn hoặc tiếp tục commit |
| DB đã commit, chưa enqueue WorkManager | File + pending operation vẫn tồn tại | Scan outbox và schedule lại khi app mở/điều kiện phù hợp |

Hãy thiết kế **mỗi bước có thể lặp lại** bằng opaque file ID/operation ID ổn định. Đừng xóa file gốc vì “đã enqueue worker”; WorkManager chỉ lập lịch, không phải server ACK.

## 11. iOS: import từ Files và security-scoped URL

Trong SwiftUI, `fileImporter` hoặc UIKit `UIDocumentPickerViewController` có thể trao một URL từ document provider. Nếu URL nằm ngoài sandbox và được cấp security-scoped access, ứng dụng phải mở/đóng phạm vi truy cập đúng thời gian thực tế sử dụng.

### 11.1. Sao chép file được chọn vào staging

```swift
import Foundation

enum ImportFailure: Error {
    case noAccess
}

func copyExternalDocumentToStaging(
    external: URL,
    stagingDirectory: URL
) throws -> URL {
    let accessed = external.startAccessingSecurityScopedResource()
    guard accessed else {
        // Đường import giả định URL từ provider ngoài sandbox
        // yêu cầu security-scoped access.
        throw ImportFailure.noAccess
    }
    defer { external.stopAccessingSecurityScopedResource() }

    let fm = FileManager.default
    try fm.createDirectory(
        at: stagingDirectory,
        withIntermediateDirectories: true
    )

    let target = stagingDirectory
        .appendingPathComponent("incoming-" + UUID().uuidString)
        .appendingPathExtension("part")
    do {
        try fm.copyItem(at: external, to: target)
        return target
    } catch {
        try? fm.removeItem(at: target)
        throw error
    }
}
```

**Phạm vi của ví dụ:**

- Hàm giả định một **URL ngoài sandbox được cấp security-scoped grant**. Với URL app-owned hoặc provider không yêu cầu/không cấp kiểu scope này, kết quả `startAccessing...` có thể khác; phải phân biệt contract nguồn, không dùng hàm như một “validator URL chung”.
- `FileManager.copyItem` có thể cần phối hợp với document provider/`NSFileCoordinator` trong các tình huống file ngoài sandbox/iCloud; file lớn/remote có thể chậm hoặc thất bại. Không chạy I/O blocking nặng trong `View.body` hoặc main thread.
- Đích `.part` là **staging**, chưa phải committed data. Cần giới hạn size và loại file trước/sau copy, validate nội dung và promote theo contract.
- `defer` đóng security-scoped access ngay khi copy xong hoặc lỗi. Đừng giữ scope suốt đời ứng dụng chỉ vì file đã từng được chọn.
- Nếu người dùng chỉ cho phép xem một lần hoặc file bị xóa trên provider, không được hứa URL ngoài sandbox sẽ luôn đọc được trong background task. Cần bản sao persistent của app nếu nghiệp vụ offline yêu cầu.

### 11.2. Mã hóa và file protection

iOS có các mức file protection dựa trên trạng thái khóa thiết bị. Một file nhạy cảm có thể dùng protection phù hợp với threat model; nhưng nếu đặt mức chỉ đọc khi thiết bị mở khóa, background transfer hoặc task cần truy cập khi máy khóa **có thể thất bại**. Không hạ protection toàn bộ dữ liệu chỉ để “worker chạy”, mà cần thiết kế theo chính sách OS, loại dữ liệu, Keychain và thời điểm background access.

## 12. iOS: ghi dữ liệu nhỏ atomically và quản lý file dài hạn

### 12.1. Viết file metadata có chính sách

```swift
import Foundation

struct StoredAttachmentInfo: Codable {
    let fileId: String
    let relativePath: String
    let sizeBytes: Int64
    let accountScope: String
}

func writeAttachmentMetadata(
    _ info: StoredAttachmentInfo,
    to directory: URL
) throws {
    let fm = FileManager.default
    try fm.createDirectory(
        at: directory,
        withIntermediateDirectories: true
    )

    let target = directory
        .appendingPathComponent(info.fileId)
        .appendingPathExtension("json")
    let data = try JSONEncoder().encode(info)
    try data.write(to: target, options: .atomic)
}
```

**Lưu ý:** trong sản phẩm thật, `fileId` phải do app phát hành và **không được chứa slash/path traversal**. Ở ví dụ này không nên chuyển một giá trị do user nhập tự do vào `fileId`. `Data.write(options: .atomic)` giúp giảm nguy cơ thay file một nửa bằng cách sử dụng file tạm/thao tác thay thế của Foundation, nhưng **không** tạo transaction chung với Core Data/SwiftData/SQLite hay bảo đảm byte được đồng bộ tới phần cứng trong mọi kịch bản mất điện.

Với ảnh lớn, nên dùng file-based streaming/copy và staging, tránh `Data(contentsOf:)` rồi giữ nhiều bản `Data` toàn bộ ảnh trong RAM chỉ để di chuyển file. Sau khi commit DB và file, UI mới nói đã lưu.

### 12.2. Backup exclusion khi file thật sự có thể tạo lại

Nếu tệp ở `Application Support` có thể tải lại hoặc không nên được backup, có thể đánh dấu **exclude from backup** theo chính sách:

```swift
import Foundation

func excludeFromBackup(_ fileURL: URL) throws {
    var url = fileURL
    var values = URLResourceValues()
    values.isExcludedFromBackup = true
    try url.setResourceValues(values)
}
```

Không dùng hàm này cho **bản duy nhất của ảnh người dùng vừa chụp** mà chưa có chiến lược bảo vệ/khôi phục khác. App Support thường chứa cả dữ liệu cần backup và dữ liệu app quản lý có thể tái tạo; chọn policy theo nội dung. `Caches` và `tmp` có chính sách OS khác biệt và không cần được coi như vùng lưu backup durable.

### 12.3. Tệp dùng chung với extension

Widget/share extension có thể dùng App Group container khi được cấp entitlement phù hợp. Đó không phải “mọi ứng dụng đều đọc được”. Khi extension và app cùng ghi, phải có **quy tắc phối hợp file/database**, tránh hai writer ghi một tệp cùng lúc hoặc một bên xóa trong khi bên kia đang đọc.

Khi logout account A, dọn đúng dữ liệu A trong app group; không xóa dữ liệu B hoặc file app-wide chỉ vì cả hai ở chung một group container.

## 13. Cleanup tệp tạm: TTL, quota và active lease

Cleanup chỉ đúng khi bạn biết **file không còn được sử dụng**. Một file đã tạo 3 ngày trước có thể vẫn đang được Worker upload khi hệ thống vừa cấp lượt, trong khi một `.part` mới tạo 5 phút trước nhưng import đã thất bại có thể dọn ngay. **Tuổi file chỉ là một tín hiệu**, không phải quyền được xóa.

### 13.1. Quy tắc đủ điều kiện dọn

Đặt `eligible(file)` đúng khi **đồng thời**:

1. File thuộc namespace/owner mà cleanup được phép quản lý.
2. File thuộc lớp `cache`/`staging` hoặc một file persistent đã được user/retention/ACK đánh dấu **có thể xóa**.
3. Không còn **active lease** từ reader, writer, decoder, background upload hay share session theo mô hình app.
4. Không còn bản ghi `pending_operation`/revision/backend ACK/backup policy yêu cầu giữ file.
5. Điều kiện thời gian/quota/retention cụ thể đã đạt; loại cleanup được người dùng hoặc chính sách cho phép.
6. Lệnh dọn đã được thực hiện **có khả năng retry**, không đụng dữ liệu ngoài thư mục quản lý.

Với file **staging thuần** chưa từng được coi là dữ liệu đã lưu, có thể dùng TTL làm chính sách thu gom sau khi xác minh không có writer. Với file **pending upload**, ngay cả `lastModified` cũ một tháng cũng không tự biến nó thành file tạm có thể xóa.

### 13.2. TTL không phải bảo đảm hệ điều hành tự dọn

Ví dụ team chọn TTL staging **24 giờ** cho import bỏ dở và thumbnail cache TTL **7 ngày**. Các con số là **quy định minh họa của sản phẩm**; Android và iOS không bắt buộc xóa đúng các mốc đó.

**Các rủi ro của TTL đơn giản:**

- Đồng hồ người dùng đổi, `lastModified` có thể không phản ánh thời điểm import thực.
- Process có thể crash sau khi bắt đầu copy, nên memory-only lease không còn; phải phân biệt file cũ của worker đã chết với file của process/extension đang chạy.
- App đang background hoặc iOS không được chạy BGTask → cleanup **chưa được thực thi**, không phải dữ liệu hỏng.
- Cleanup có thể đến trễ; không dựa vào lịch xóa chính xác để hoàn thành cam kết bảo mật với người dùng.
- Dọn một directory trong khi actor khác đang tạo file mới dễ gây race; cần mutex/serial queue/persisted coordination phù hợp.

### 13.3. Android: dọn staging theo tuổi có kiểm tra

Ví dụ **chỉ** xử lý các file `incoming-*.part` trong thư mục `cacheDir/imports` mà app tự quản lý. Danh sách `leasedNames` do một coordinator cung cấp; production cần đảm bảo danh sách này phản ánh tất cả writer/extension/worker, không chỉ một biến trong màn hình.

```kotlin
import android.content.Context
import java.io.File

fun deleteStaleImportParts(
    context: Context,
    nowMillis: Long,
    leasedNames: Set<String>
): Int {
    val dir = File(context.cacheDir, "imports")
    if (!dir.isDirectory) return 0
    val ttlMillis = 24L * 60 * 60 * 1000
    var deleted = 0

    for (candidate in dir.listFiles().orEmpty()) {
        val name = candidate.name
        if (!candidate.isFile ||
            !name.startsWith("incoming-") ||
            !name.endsWith(".part") ||
            name in leasedNames
        ) continue

        val modified = candidate.lastModified()
        if (modified <= 0L || nowMillis < modified) continue
        if (nowMillis - modified < ttlMillis) continue
        if (candidate.delete()) deleted++
    }
    return deleted
}
```

**Lưu ý an toàn:** code trên chỉ dành cho disposable staging và **không tự bảo vệ khỏi race** nếu writer bắt đầu sử dụng file sau khi danh sách lease đã được chụp. Trong ứng dụng thật, serialization lock/lease registry hoặc journal phối hợp cùng hoạt động mở file phải bảo đảm **không xóa đang dùng**. Kiểm tra symlink/path nếu threat model cho phép tài nguyên có thể bị thao tác ngoài app; tránh dùng heuristic tên file để dọn dữ liệu không thuộc quyền sở hữu.

Không dùng hàm này để xóa `filesDir/attachments` hoặc ảnh chờ upload. Thời gian hệ thống có thể nhảy về quá khứ/tương lai; dấu thời gian trong metadata/journal nên được đối chiếu với trạng thái job và policy, không quyết định destructive cleanup chỉ từ đồng hồ.

### 13.4. iOS: cleanup staging có nguồn gốc rõ

```swift
import Foundation

func deleteStaleStagingFiles(
    in directory: URL,
    cutoffDate: Date,
    leasedNames: Set<String>
) throws -> Int {
    let fm = FileManager.default
    guard fm.fileExists(atPath: directory.path) else { return 0 }

    let files = try fm.contentsOfDirectory(
        at: directory,
        includingPropertiesForKeys: [
            .isRegularFileKey,
            .contentModificationDateKey
        ],
        options: [.skipsHiddenFiles]
    )

    var deleted = 0
    for file in files {
        guard file.pathExtension == "part",
              file.lastPathComponent.hasPrefix("incoming-"),
              !leasedNames.contains(file.lastPathComponent)
        else { continue }

        let properties = try file.resourceValues(forKeys: [
            .isRegularFileKey,
            .contentModificationDateKey
        ])
        guard properties.isRegularFile == true,
              let modified = properties.contentModificationDate,
              modified < cutoffDate
        else { continue }

        try fm.removeItem(at: file)
        deleted += 1
    }
    return deleted
}
```

Hàm này chỉ phù hợp với thư mục **staging do app độc quyền quản lý**. Ví dụ copy ở mục 11 đã sử dụng prefix `incoming-` cộng UUID và đuôi `.part`, nhất quán với điều kiện lọc của cleaner; **không tự xóa mọi `.part` không rõ nguồn**. Production cũng cần serial queue/actor/file coordination để bảo vệ writer đang mở.

Nếu một file xóa thất bại, hàm ném lỗi; caller phải ghi lại cleanup cần retry, không báo đã xóa hết. Với `tmp` iOS, OS có thể đã xóa file trước khi app chạy; nếu file vắng, cleanup idempotent nên xử lý phù hợp.

## 14. Quota và storage pressure: tính ngân sách theo đơn vị đúng

Một hạn mức lưu trữ app nên có:

- **Budget** tổng cho nhóm file cần quản lý, phân biệt quota logic với dung lượng thật còn trống.
- **Reserve** để DB, journal, thumbnails và app có thể tiếp tục ghi file sau một số lỗi.
- **Ưu tiên eviction:** file cache tái tạo được trước, staging stale tiếp theo, **không lấy ảnh nguồn pending upload làm nạn nhân mặc định**.
- **Dự phòng:** trường hợp tải về/ghi file lớn hơn dự báo, OS báo không đủ dung lượng hoặc người dùng không có quyền.
- **Quan sát:** used bytes theo class/account, count pending, orphan count, age percentile, last cleanup result.

### 14.1. Bài toán số liệu

Giả sử sản phẩm đặt budget cho nhóm ảnh offline là **160 MiB**, yêu cầu reserve **24 MiB**, đang có **71 MiB** dữ liệu cần giữ và mỗi ảnh mới dự kiến **12 MiB**.

\[
\text{Dung lượng còn cho ảnh mới} = 160 - 24 - 71 = 65\ \text{MiB}
\]

\[
\text{Ảnh tối đa theo dự toán} =
\left\lfloor \frac{65}{12} \right\rfloor = 5\ \text{ảnh}
\]

Sau 5 ảnh, dư \(65 - 5 \times 12 = 5\ \text{MiB}\) trong ngân sách khả dụng theo giả định. **Không** được cộng thêm 71 MiB ảnh hiện có vào cache có thể xóa nếu chúng là bản gốc pending upload.

Quy đổi: \(1\ \text{MiB} = 1\,048\,576\ \text{byte}\), nên \(12\ \text{MiB} = 12\,582\,912\ \text{byte}\). Cần dùng **đúng đơn vị**, không trộn MB thập phân và MiB nhị phân khi tính capacity.

### 14.2. Size file trên đĩa khác footprint giải mã

Ảnh độ phân giải 4.000 × 3.000 pixel ở dạng bitmap RGBA 4 byte/pixel cần xấp xỉ:

\[
4\,000 \times 3\,000 \times 4
= 48\,000\,000\ \text{byte}
\approx 45{,}8\ \text{MiB}
\]

Ảnh JPEG chỉ **12 MiB trên đĩa** vẫn có thể tốn gần **46 MiB RAM** hoặc nhiều hơn khi giải mã và tạo bản sao. Cleanup file cache giúp giảm disk usage, **không tự giải phóng mọi UIImage/Bitmap đang giữ trong RAM**. Cần NSCache, Android image loader có giới hạn, downsampling và lifetime của bitmap phù hợp; tránh decode ảnh gốc để vẽ thumbnail nhỏ.

### 14.3. Không tin snapshot free space là một cam kết

Hệ điều hành có thể thay đổi dung lượng trống giữa lúc app kiểm tra và lúc thực sự ghi; app khác có thể dùng thêm dung lượng hoặc OS evict cache. Trên Android, `StorageManager` và thống kê storage có API tùy phiên bản; trên iOS có resource volume capacity keys và hệ thống quản lý dung lượng. Các số này dùng **làm tín hiệu UX/quota**, không thay thế xử lý `IOException`/Foundation file error trong lúc ghi.

Khi phát sinh `ENOSPC`/không đủ dung lượng:

1. Đóng stream, xóa file staging chưa hoàn chỉnh nếu không cần phục hồi.
2. Giữ bản ghi bền vững đã commit trước đó; không xóa tùy tiện ảnh pending.
3. Thông báo “Không đủ dung lượng để lưu ảnh” và đề xuất giải phóng cache/tệp không còn cần.
4. Nếu người dùng chưa commit, **đừng báo “Đã lưu trên thiết bị”**.
5. Nếu một bước ghi DB/journal sau file thành công thất bại, dùng reconcile/orphan cleanup để không rò file.

## 15. Tệp đang được dùng: reference count, lease và cancellation

Một file có thể đồng thời được:

- Màn hình chi tiết đọc để hiển thị.
- Image decoder đọc để tạo thumbnail.
- Background worker mở để upload.
- UIActivityViewController/Android share intent đưa cho ứng dụng khác.
- Một tiến trình extension hoặc widget đang đọc.
- Cleaner xét đã “quá hạn” và muốn xóa.

Nếu mọi thành phần chỉ tự kiểm tra `File.exists()` rồi dùng, có race giữa kiểm tra và mở. **Cần ownership/lease coordination theo state máy**:

| Thao tác | Trước khi mở file | Trong khi dùng | Sau khi xong |
|---|---|---|---|
| Preview | Kiểm tra scope + file state | Giữ reader lease/owner sống | Đóng stream, giải phóng lease |
| Upload | Đọc pending operation, kiểm tra file đã commit | Giữ upload lease; không để cleanup xóa nguồn | Chỉ xét retention sau server ACK |
| Share | File có nội dung hoàn chỉnh + được phép chia sẻ | Giữ bản export đủ lâu cho receiver | Chờ policy/expiry và thu hồi grant khi phù hợp |
| Cleanup | Kiểm tra không có lease/reference/operation cần file | Đánh dấu DELETING để chặn lease mới | Xóa file, cập nhật journal/metadata |

### 15.1. Vì sao `onDestroy`/`deinit` không đủ?

Lifecycle callback có thể được gọi khi UI chuyển trạng thái, nhưng không bảo đảm app sẽ nhận một callback cuối khi process bị hệ điều hành thu hồi. Một worker có thể bị dừng trước khi chạy `finally`; một file tạm có thể vẫn nằm trên đĩa sau crash.

Vì vậy:

- Dùng `use`/`defer`/structured concurrency để đóng **tài nguyên hiện tại** đúng lúc.
- Ghi **file state và cleanup intent bền vững** khi công việc có thể sống lâu hơn màn hình.
- Khi app mở lại hoặc worker được cấp lượt, chạy **reconcile stale staging/unfinished cleanup**.
- Không xóa nguồn upload trong `onStop()` chỉ vì Activity không còn hiển thị.
- Task cancellation là **yêu cầu**, không bảo đảm tệp đã được đóng hoàn toàn tại thời điểm callback trả về.

### 15.2. Lease có hạn và ranh giới process death

Nếu dùng lease TTL để phục hồi sau process death, phải phân biệt:

1. Lease **trong RAM** chỉ bảo vệ các tác vụ trong tiến trình đang sống.
2. Lease **bền vững** có owner/session/operation ID và trạng thái heartbeat/expiry là công cụ hỗ trợ recovery, nhưng expiry không chứng minh mọi transfer do OS quản lý đã dừng.
3. Background URLSession trên iOS có thể tiếp tục ngoài process; phải tra transfer/session mapping thực tế, không chỉ tin `lastHeartbeat` cũ.
4. Với Android, WorkManager có thể khôi phục và mở lại file theo pending operation; file source phải còn cho tới khi contract cho phép dọn.

**Đặc biệt:** một file được đánh dấu `pending_upload` **không thể tự trở thành disposable chỉ vì worker chưa heartbeat sau 24 giờ**. Nếu phải loại bỏ theo retention bất chấp trạng thái pending, cần policy nghiệp vụ và thông báo rõ nguy cơ mất dữ liệu.

## 16. Sharing: cấp quyền tạm thay vì mở cả sandbox

### 16.1. Android FileProvider

Không gửi raw `file://` tới app khác. Dùng `androidx.core.content.FileProvider` để cấp một **content URI** cho một file nằm trong tập đường dẫn được khai báo.

Fragment `AndroidManifest.xml`:

```xml
<provider
    android:name="androidx.core.content.FileProvider"
    android:authorities="${applicationId}.fileprovider"
    android:exported="false"
    android:grantUriPermissions="true">
    <meta-data
        android:name="android.support.FILE_PROVIDER_PATHS"
        android:resource="@xml/file_paths" />
</provider>
```

File `res/xml/file_paths.xml` chỉ cho phép thư mục export cụ thể:

```xml
<?xml version="1.0" encoding="utf-8"?>
<paths xmlns:android="http://schemas.android.com/apk/res/android">
    <cache-path name="report_exports" path="exports/" />
</paths>
```

`cache-path` là thư mục cache thuộc ứng dụng. Không dùng `root-path path="/"` hoặc khai báo thư mục rộng quá nhu cầu; một FileProvider phải có **phạm vi tài nguyên tối thiểu**.

Ví dụ share từ `Activity` sau khi đã tạo file PDF hoàn chỉnh trong `cacheDir/exports`:

```kotlin
import android.app.Activity
import android.content.ClipData
import android.content.Intent
import androidx.core.content.FileProvider
import java.io.File

fun shareExportedPdf(activity: Activity, pdf: File) {
    // Caller phải bảo đảm pdf là tệp đã validate và thuộc
    // thư mục cacheDir/exports mà file_paths cho phép.
    val uri = FileProvider.getUriForFile(
        activity,
        activity.packageName + ".fileprovider",
        pdf
    )

    val send = Intent(Intent.ACTION_SEND).apply {
        type = "application/pdf"
        putExtra(Intent.EXTRA_STREAM, uri)
        clipData = ClipData.newUri(
            activity.contentResolver, "Báo cáo", uri
        )
        addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)
    }
    activity.startActivity(
        Intent.createChooser(send, "Chia sẻ báo cáo")
    )
}
```

**Quan trọng:** file export phải còn tồn tại **đủ lâu để app nhận đọc được**; không xóa ngay sau `startActivity()`. Chỉ cấp read permission cho nội dung cần chia sẻ, thu hồi grant theo cơ chế phù hợp khi kết thúc và có policy cleanup. **Không thể ép receiver xóa bản sao sau khi đã đọc**, nên không hứa rằng cleanup sandbox xóa mọi dữ liệu đã chia sẻ.

Đoạn manifest trên dùng cú pháp placeholder Gradle `${applicationId}` được Android build tools xử lý trong manifest, **không phải lệnh shell**. Nếu ứng dụng đã có FileProvider hoặc dùng authority khác, cần thống nhất và không đăng ký trùng.

### 16.2. iOS Share Sheet và bản export tạm

Trên iOS, app có thể chia sẻ file qua `UIActivityViewController` hoặc ShareLink/đường tích hợp phù hợp. Tệp xuất ra phải hoàn chỉnh và được quyền chia sẻ trước khi mở sheet. Một ứng dụng nhận có thể giữ bản sao riêng; **xóa file trong `tmp` sau khi share chỉ dọn bản sao do app sở hữu**, không xóa bản đã được gửi ra ngoài.

Đối với tài liệu có yêu cầu người dùng sở hữu lâu dài, dùng cơ chế export/document picker phù hợp thay vì chỉ lưu một URL ở `temporaryDirectory` rồi giả định user sẽ tìm thấy trong Files sau này.

### 16.3. MediaStore và thư viện ảnh chung

Nếu Android app cần xuất ảnh ra thư viện media chung, dùng MediaStore theo API/OS phù hợp (và cơ chế `IS_PENDING` khi áp dụng để tránh item dở dang hiển thị). Một media item đã được publish vào collection của người dùng **khác** với bản sao app-private pending sync:

- Xóa thumbnail trong cache của app **không** được xóa ảnh shared media.
- Xóa tài khoản A khỏi app **không** được mặc định xóa ảnh mà người dùng đã lưu vào thư viện chung nếu policy/permission không cho phép.
- URI permission, quyền chỉnh sửa/xóa media và hành vi OS thay đổi theo Android version; không dùng `MANAGE_EXTERNAL_STORAGE` như cách mặc định cho tác vụ ảnh của ứng dụng.
- Nếu upload cần giữ ảnh nguyên bản, copy nguồn được cấp quyền sang app-private persistent store khi người dùng xác nhận; không coi URI media ngoài app luôn đọc được sau này.

## 17. Background upload và file nguồn không thể thiếu

Một attachment chưa upload không phải cache. Khi app sử dụng WorkManager trên Android hoặc background URLSession trên iOS, file nguồn phải có **vòng đời độc lập với màn hình**.

### 17.1. Android WorkManager và file source

Luồng gợi ý:

1. User chọn/chụp ảnh và app có quyền đọc nguồn.
2. Copy/validate ảnh vào app-private persistent directory, sinh `fileId` và `relativePath`.
3. Trong local transaction, ghi attachment + pending operation có `operationId`/revision.
4. Chỉ sau đó enqueue WorkManager với **operation ID**, không đưa file bytes, signed upload URL hoặc access token vào `InputData`.
5. Worker đọc pending/metadata từ DB, xác minh quyền sở hữu và mở file persistent.
6. Khi network fail, worker retry theo hợp đồng nhưng **không xóa file**.
7. Khi server ACK đúng operation/revision, cập nhật local; nếu policy không cần giữ offline và không có reader/upload khác, file có thể trở thành eligible for cleanup.

**Đừng gọi `cacheDir.deleteRecursively()` trong `onStop()`** nếu upload còn đọc từ cache đó. Nếu nguồn upload cần sống lâu, nó đáng ra không nên là file cache.

### 17.2. iOS background URLSession và file-based upload

Đối với một upload cần thực hiện khi app không hoạt động, iOS background `URLSession` sử dụng cấu hình background và file-based upload task:

```swift
import Foundation

func scheduleFileUpload(
    session: URLSession,
    destination: URL,
    persistentFile: URL,
    operationId: String
) -> URLSessionUploadTask {
    var request = URLRequest(url: destination)
    request.httpMethod = "POST"
    // Auth và idempotency key theo backend contract; không
    // nhét secret vào log/URL query không được bảo vệ.

    let task = session.uploadTask(with: request, fromFile: persistentFile)
    task.taskDescription = operationId // ID không nhạy cảm cho debug;
    // mapping taskIdentifier -> operationId/lease vẫn phải persisted.
    task.resume()
    return task
}
```

**Giới hạn minh họa:** code giả định `session` đã được tạo bằng `URLSessionConfiguration.background(withIdentifier:)` khi nhu cầu là background transfer, và delegate/completion handler được cấu hình đúng. `taskDescription` **không phải nguồn chân lý hoặc credential**; app phải lưu mapping bền vững, xác minh callback và account scope khi được đánh thức.

Không xóa ảnh gốc ngay sau `resume()`: background system có thể sao chép/đọc dữ liệu theo cơ chế riêng nhưng bản gốc còn cần cho **retry, người dùng xem offline và đối soát khi mất ACK**. Không hứa rằng user force-quit cho phép transfer tự tiếp tục như system termination. Chọn storage protection/khả năng truy cập khi thiết bị khóa phù hợp và kiểm thử trên iPhone thật.

### 17.3. Khi backend đã nhận nhưng client mất ACK

```text
T0  App đã commit file f-7 + pending op-7.
T1  Worker mở file persistent và gửi op-7.
T2  Backend lưu thành công, nhưng mạng đứt trước ACK.
T3  App không biết backend đã nhận.
T4  Cleaner KHÔNG xóa file vì op-7 còn pending.
T5  Khi điều kiện cho phép, worker gửi lại op-7 có idempotency key.
T6  Server xác nhận op-7; DB cập nhật đúng revision.
T7  Khi không còn active lease/retention, file mới eligible.
```

Hệ điều hành và scheduler **không bảo đảm exactly-once execution**. Server cần idempotency key và transaction phù hợp để cùng operation ID không tạo hai bản ghi. Nếu không có cơ chế này, app không thể xác định từ một timeout rằng có thể xóa file hoặc gửi lại mà chắc chắn không tạo side effect trùng.

## 18. Đăng xuất, đổi tài khoản và dọn dữ liệu theo phạm vi

Trong ứng dụng có A/B, file phải có owner. Với chính sách **xóa dữ liệu A trên thiết bị khi A đăng xuất**:

1. Cảnh báo A trước nếu còn ảnh/nháp chưa đồng bộ. User được chọn quay lại thay vì xóa.
2. Khi A xác nhận, persist **session fence SIGNING_OUT** để worker/callback A không khởi động thao tác mới.
3. Cancel work/transfer A đúng scope, **không** cancel toàn app nếu B còn có công việc.
4. Dọn row, file, staging, thumbnail, share export và credential A theo manifest; không xóa dữ liệu B.
5. Nếu cleanup bị ngắt, lần mở app sau đọc journal và tiếp tục; không dùng dữ liệu A bị khóa.
6. Server effect đã xảy ra **trước** logout không tự bị đảo ngược; xử lý quyền/revocation/idempotency tại backend.

Không ghép đường dẫn file từ email/số điện thoại. Dùng `accountScope` opaque và generation để tránh một cleanup A cũ chạy đến muộn rồi xóa dữ liệu A mới tạo sau lần đăng nhập lại.

**Dọn đúng ownership cũng áp dụng với temporary exports:** nếu share sheet của A vẫn đang dùng một file export, cleanup phải xử lý lease/tình huống receiver chưa đọc xong theo chính sách. Không nói “đã xóa mọi bản sao” khi người nhận đã lưu vào app khác.

## 19. Dữ liệu nhạy cảm, mã hóa và backup

### 19.1. Sandbox không thay cho mô hình bảo vệ dữ liệu

Một file app-private thường được cô lập khỏi ứng dụng khác theo cơ chế OS, nhưng còn các rủi ro:

- Thiết bị bị compromise/root/jailbreak hoặc backup không phù hợp.
- File plaintext còn trong temp, crash dump, thumbnail hoặc logs.
- Nội dung đã giải mã còn trong bộ nhớ/caches khi user đổi tài khoản.
- Key/token bị lưu cùng file hoặc đường dẫn tiết lộ danh tính.
- Extension có quyền app group nhưng không tách tài khoản.
- File share/export đã ra ngoài sandbox.

Nếu cần bảo vệ dữ liệu cao, xem xét Android Keystore/iOS Keychain, khóa mã hóa theo scope, File Protection, quyền truy cập thiết bị khóa, chính sách backup và retention. **Không tự sáng tạo mã hóa file**, và không gọi một file “đã an toàn” chỉ vì có đuôi `.enc`.

### 19.2. Backup không phải “bản sao cache”

| Vấn đề | Hướng xử lý |
|---|---|
| Ảnh chưa sync là bản duy nhất | Xem xét backup/khôi phục hoặc bảo vệ khác theo yêu cầu; không đặt cache |
| Thumbnail có thể tái tạo | Có thể exclude khỏi backup/đặt cache |
| Bản ghi DB tham chiếu file được backup khác chính sách | Restore có thể tạo broken reference; cần reconcile và policy đồng nhất |
| File mã hóa được restore nhưng key không restore | App phải xử lý dữ liệu không đọc được, không crash hoặc hiện rác |
| Backup cũ restore sau logout | Không để session cũ tự có quyền truy cập; áp dụng session validation và cleanup policy |
| File temp chứa dữ liệu cá nhân | Không để tồn tại không giới hạn; có privacy retention và cleanup |

Android Auto Backup/data extraction và iOS backup/iCloud có chính sách khác nhau theo OS/cấu hình. `noBackupFilesDir` hay `isExcludedFromBackup` chỉ giải quyết **một phần** chính sách; một file từng được chia sẻ/upload/ghi log có thể tồn tại ở nơi khác.

### 19.3. “Xóa file” có mức bảo đảm nào?

Lệnh xóa thông thường làm **mất đường dẫn truy cập** tới file trong namespace của app theo hệ thống file. Nó **không chứng minh** mọi byte đã được ghi đè khỏi flash do wear leveling, snapshot, journal, backup hoặc cloud.

Với threat model yêu cầu thu hồi quyền đọc mạnh hơn, có thể thiết kế **mã hóa theo khóa độc lập từng scope** rồi tiêu hủy khóa khi hết retention, nhưng chỉ gọi đó là crypto-erasure trong điều kiện đã kiểm soát bản sao plaintext/key và backup. Không hứa “xóa vĩnh viễn mọi ảnh” chỉ nhờ `delete()` hoặc `removeItem()`.

## 20. Quan sát, khôi phục và lỗi thường gặp

### 20.1. Nên quan sát gì?

| Tín hiệu | Mục đích | Lưu ý riêng tư |
|---|---|---|
| Số file `STAGED`, `PENDING_UPLOAD`, `ORPHAN` | Phát hiện cleanup thiếu hoặc sync bị kẹt | Không log tên file người dùng |
| Bytes theo storage class | Theo quota và storage pressure | Có thể log số tổng hợp theo scope opaque |
| Số thao tác cleanup pass/fail | Theo dõi rò file qua các bản phát hành | Ghi loại lỗi, không dump path nhạy cảm |
| Thời gian từ import đến commit | Phát hiện I/O chậm hoặc provider cloud | Không ghi nội dung tài liệu |
| Pending operation và last ACK revision | Xác định file có đủ điều kiện dọn | Operation ID phải được bảo vệ trong telemetry |
| Active lease/transfer ID | Tránh delete khi đang dùng | Không dùng token hoặc signed URL làm identifier |
| Storage error class/OS version | Chẩn đoán thiếu dung lượng/permission | Không log exception chứa raw URI có secret |

Định nghĩa trạng thái lỗi như `FILE_NOT_FOUND`, `SOURCE_PERMISSION_REVOKED`, `NO_SPACE`, `FILE_IN_USE`, `INVALID_CONTENT`, `DB_COMMIT_FAILED` và `CLEANUP_PENDING` riêng với network error.

### 20.2. Checklist chẩn đoán nhanh

| Triệu chứng | Nguyên nhân thường gặp | Hướng xử lý |
|---|---|---|
| Ảnh mới lưu biến mất khi app đóng | Bản duy nhất ở `cacheDir`/`tmp` | Promote persistent trước khi báo Saved |
| File thấy trên emulator nhưng không thấy trên máy thật | Hardcode path, volume/trust/permission khác | Dùng API lấy thư mục/URI; test thiết bị |
| URI từ Files không đọc được sau reboot | Permission không persistable hoặc đã bị thu hồi | Copy nội dung vào sandbox, hoặc quản lý grant đúng SAF |
| App crash khi chọn ảnh từ cloud provider | Giả định `Uri.path` là path local hoặc `SIZE` luôn có | Dùng stream/FD, giới hạn size và xử lý lỗi |
| Ảnh bị hỏng sau network timeout | Ghi thẳng vào đích và coi file dở là hoàn chỉnh | Staging + validate + atomic replace/promotion |
| DB có metadata nhưng file không tồn tại | File ở cache bị OS xóa hoặc crash/copy không bền | Reconcile state, storage class, ghi/commit đúng thứ tự |
| Disk đầy dù đã upload xong | Không có retention/cleanup theo ACK | Dọn file eligible, giữ bản offline theo policy |
| Cleaner xóa ảnh đang upload | TTL không kiểm tra active lease/pending | Lease và state machine, không chỉ mtime |
| Chỉ dọn staging khi Activity destroy | Process death không gọi callback cuối | Journal và cleanup ở startup/worker |
| Xóa app temp khiến share sheet báo lỗi | Xóa ngay sau `startActivity`/present sheet | Giữ export tới khi nhận kết thúc phù hợp + TTL an toàn |
| Logout A làm mất ảnh B | Xóa thư mục/cache root chung | Namespace per account/generation |
| Reinstall app không mở được ảnh | DB được backup nhưng key/file không được restore | Backup policy và key lifecycle đồng bộ |
| iOS BG upload lỗi khi màn hình khóa | File protection/quyền đọc nguồn không phù hợp | Test trên iPhone, chọn policy đúng threat model |
| Android FileProvider lộ quá nhiều file | `root-path` rộng hoặc grant không giới hạn | Chỉ map thư mục export, read permission ngắn hạn |
| Thumbnail cache tăng vô hạn | Không quota/TTL và decode gốc quá lớn | Disk LRU/quota, downsampling, monitor |
| File mới bị ghi đè do trùng tên | Dùng tên gốc provider làm ID | Opaque ID và unique namespace |
| Dọn xong nhưng file còn trong backup/cloud | Xóa local không xóa bản sao khác | Phạm vi xóa và retention policy trung thực |
| File nằm trên external volume không sẵn | Khả dụng của volume thay đổi | Xử lý gracefully, không coi file null là đã xóa |
| Crash sau file promote trước DB commit | Orphan không có metadata | Journal/scan reconciliation và idempotent cleanup |
| Worker báo SUCCEEDED nhưng ảnh chưa có ACK | Nhầm scheduler status với backend | Dựa vào operation/revision/ACK |

### 20.3. Quy trình khôi phục khi app mở lại

```mermaid
flowchart TD
    START["App được mở lại"] --> JOURNAL["Đọc manifest + cleanup journal"]
    JOURNAL --> STALE["Quét staging app-owned đã bỏ dở"]
    STALE --> LEASE{"Còn active lease/operation?"}
    LEASE -->|Có| KEEP["Không xóa, khôi phục owner nếu cần"]
    LEASE -->|Không| CLEAN["Dọn tệp disposable quá hạn"]
    CLEAN --> ORPHAN["Đối chiếu file persistent và DB records"]
    KEEP --> ORPHAN
    ORPHAN --> RESOLVE["Resolve orphan/missing file theo policy"]
    RESOLVE --> OUTBOX["Scan pending upload/đăng ký schedule lại"]
    OUTBOX --> UI["Hiển thị local state có căn cứ"]
```

**Đừng cố dọn mọi thứ mỗi lần vẽ một màn hình**. Reconcile có thể tốn I/O, cần giới hạn batch/độ ưu tiên và phân công owner phù hợp; với file đã committed phải ưu tiên bảo toàn dữ liệu. Đối với iOS, nền tảng có thể không cấp BGTaskScheduler thường xuyên, do đó cần có đường reconcile khi user mở app mà không hứa chạy chính xác mỗi ngày.

## 21. Kiểm thử cleanup bằng policy thuần logic

Trước khi thao tác thật với filesystem, hãy trích điều kiện `eligibleForCleanup` thành hàm có thể unit test. Logic loại này giúp phát hiện sai lầm nghiêm trọng nhất: **dọn nhầm file đang được dùng hoặc chưa upload**.

### 21.1. Kotlin: các quy tắc không cần mở tệp

```kotlin
enum class FileStorageClass {
    STAGING, CACHE, PERSISTENT
}

data class FileCleanupFacts(
    val storageClass: FileStorageClass,
    val hasActiveLease: Boolean,
    val pendingUpload: Boolean,
    val isCommittedSource: Boolean,
    val approvedForRemoval: Boolean,
    val expired: Boolean
)

fun eligibleForCleanup(facts: FileCleanupFacts): Boolean {
    if (facts.hasActiveLease || facts.pendingUpload) return false
    if (facts.isCommittedSource && !facts.approvedForRemoval) {
        return false
    }
    return when (facts.storageClass) {
        FileStorageClass.STAGING,
        FileStorageClass.CACHE -> facts.expired
        FileStorageClass.PERSISTENT -> facts.approvedForRemoval
    }
}
```

Hàm này chỉ phản ánh **điều kiện nghiệp vụ**, **không chứng minh** file path/owner hợp lệ, không ngăn race sau khi đọc trạng thái và không tự xóa tệp. Production cần transaction/lease coordination để **đánh dấu DELETING và chặn reader mới**, sau đó mới gọi filesystem API.

```kotlin
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class FileCleanupPolicyTest {
    private fun candidate(
        kind: FileStorageClass,
        lease: Boolean = false,
        pending: Boolean = false,
        committed: Boolean = false,
        approved: Boolean = false,
        expired: Boolean = true
    ) = FileCleanupFacts(
        storageClass = kind,
        hasActiveLease = lease,
        pendingUpload = pending,
        isCommittedSource = committed,
        approvedForRemoval = approved,
        expired = expired
    )

    @Test
    fun staleDisposableStagingMayBeDeleted() {
        assertTrue(eligibleForCleanup(candidate(FileStorageClass.STAGING)))
    }

    @Test
    fun pendingUploadMustNotBeDeletedEvenIfOld() {
        assertFalse(
            eligibleForCleanup(
                candidate(
                    FileStorageClass.PERSISTENT,
                    pending = true,
                    committed = true
                )
            )
        )
    }

    @Test
    fun readerLeaseBlocksDeletion() {
        assertFalse(
            eligibleForCleanup(
                candidate(FileStorageClass.CACHE, lease = true)
            )
        )
    }

    @Test
    fun approvedPersistentFileCanBeDeletedWithoutReferences() {
        assertTrue(
            eligibleForCleanup(
                candidate(
                    FileStorageClass.PERSISTENT,
                    committed = true,
                    approved = true
                )
            )
        )
    }
}
```

Những unit tests này **chưa được thực thi trong bài viết**. Chúng kiểm tra quyết định Boolean, không kiểm tra Android `cacheDir` bị OS dọn, crash giữa rename, SQLite rollback, filesystem permission hay Worker đang sử dụng file. Các trường hợp đó cần integration/device tests.

### 21.2. Swift: cùng semantics cho iOS

```swift
import Foundation

enum LocalFileClass {
    case staging, cache, persistent
}

struct DeletionFacts {
    let kind: LocalFileClass
    let activeLease: Bool
    let pendingUpload: Bool
    let committedSource: Bool
    let approved: Bool
    let expired: Bool
}

func eligibleForCleanup(_ item: DeletionFacts) -> Bool {
    guard !item.activeLease, !item.pendingUpload else { return false }
    if item.committedSource && !item.approved { return false }

    switch item.kind {
    case .staging, .cache:
        return item.expired
    case .persistent:
        return item.approved
    }
}
```

```swift
import XCTest

final class FileRetentionTests: XCTestCase {
    func testPendingOriginalIsNotDisposable() {
        let item = DeletionFacts(
            kind: .persistent,
            activeLease: false,
            pendingUpload: true,
            committedSource: true,
            approved: false,
            expired: true
        )
        XCTAssertFalse(eligibleForCleanup(item))
    }

    func testOldCacheWithoutLeaseMayBeRemoved() {
        let item = DeletionFacts(
            kind: .cache,
            activeLease: false,
            pendingUpload: false,
            committedSource: false,
            approved: false,
            expired: true
        )
        XCTAssertTrue(eligibleForCleanup(item))
    }
}
```

Để bảo đảm hai nền tảng có cùng chính sách, chia sẻ **bộ fixture các trạng thái và expected** chứ không chỉ sao chép đoạn code. Các chi tiết API cho thư mục, backup, permission và scheduling vẫn phải là implementation riêng của Android/iOS.

## 22. Ma trận kiểm thử sandbox và file lifecycle

**Các ca sau là kế hoạch kiểm thử, chưa phải kết quả đã chạy.** Đánh dấu `PASS` khi có bằng chứng thực nghiệm đúng expected; `FAIL` khi đã chạy nhưng sai; `BLOCKED` khi thiếu môi trường/thiết bị; `N/A` nếu không áp dụng và đã giải thích. Không tự suy rằng file không còn từ một màn hình thumbnail rỗng.

| Mã | Điều kiện / thao tác | Expected | Lớp kiểm thử |
|---|---|---|---|
| **FLS-01** | Tạo file ngắn hạn trong cache/staging Android | Có file đúng sandbox, không ghi vào shared media | Android integration |
| **FLS-02** | Tạo file bền vững trong `filesDir` | File còn sau mở/đóng màn hình và process restart thông thường | Android device |
| **FLS-03** | Ghi file trong `noBackupFilesDir` | File vẫn persistent, được loại khỏi backup theo policy phù hợp | Android backup test |
| **FLS-04** | Dùng `getExternalFilesDir` khi volume không sẵn | App báo lỗi/đổi chiến lược an toàn, không crash | Android device |
| **FLS-05** | SAF trả `content://` với tên file bình thường | App đọc stream, không suy raw path | Android integration |
| **FLS-06** | Provider trả tên `../private.jpg` | Tên không được dùng làm path; app sinh opaque ID | Security/unit |
| **FLS-07** | Provider trả không có `SIZE` hoặc size sai | Copy áp byte limit thực tế, không tin metadata | Fake provider |
| **FLS-08** | Input stream lỗi giữa lúc copy | `.part` được dọn/báo lỗi, chưa commit | Android integration |
| **FLS-09** | Copy bị cancel giữa chừng | Không để lộ file nửa chừng như file đã lưu | Coroutine test |
| **FLS-10** | Nguồn image quá 20 MiB theo contract | Từ chối có lý do, giới hạn bộ nhớ/storage | Android import |
| **FLS-11** | Tên gốc trùng hai lần | Hai file ID riêng, không ghi đè | Android/iOS unit |
| **FLS-12** | URI permission bị thu hồi sau khi chọn | App xử lý lỗi có nghĩa, không crash/ghi dữ liệu rác | Android device |
| **FLS-13** | ACTION_OPEN_DOCUMENT có persistable grant hợp lệ | Grant được quản lý đúng nếu cần dùng lâu dài | Android SAF device |
| **FLS-14** | Photo Picker/URI không có persistable grant | Không giả định có thể gọi `takePersistableUriPermission` luôn thành công | Android device |
| **FLS-15** | iOS `fileImporter` trả security-scoped URL | Scope được mở/đóng đúng, copy vào sandbox | iOS integration |
| **FLS-16** | iCloud/document provider không cho đọc hoặc file di chuyển | Không báo đã lưu, có lỗi/retry hoặc lựa chọn lại | iPhone device |
| **FLS-17** | File tạm iOS bị OS dọn sau khi app không chạy | App không mất bản gốc đã commit; xử lý cache miss | iOS lifecycle |
| **FLS-18** | Ghi metadata bằng `AtomicFile`/`Data.write(.atomic)` rồi ngắt giữa lần ghi thử | Không lấy bản nửa chừng làm dữ liệu hợp lệ | Controlled fault injection |
| **FLS-19** | Crash khi đang có `.part` | Cleanup staging stale sau restart khi không lease | Recovery |
| **FLS-20** | Crash sau promote trước DB transaction | Orphan được phát hiện/reconcile; không lộ file sai owner | Recovery |
| **FLS-21** | Crash sau DB commit trước enqueue work | Outbox còn, có đường schedule lại | Repository integration |
| **FLS-22** | DB transaction thất bại | Không báo “Đã lưu trên thiết bị”; file orphan được xử lý | DB/file integration |
| **FLS-23** | Thumbnail cache bị xóa | UI tái tạo khi có nguồn, không crash | Cache test |
| **FLS-24** | Cleaner được gọi khi `activeLease=true` | Không xóa file đang dùng | Unit/concurrency |
| **FLS-25** | File staging quá TTL 24 giờ và không lease | Đủ điều kiện cleanup theo policy ví dụ | Unit/storage |
| **FLS-26** | File staging mới hoặc clock lùi | Không xóa chỉ vì timestamp bất thường | Time-boundary |
| **FLS-27** | File pending upload 30 ngày nhưng chưa ACK | Không bị dọn bởi TTL cache | Critical data-retention |
| **FLS-28** | Upload đã ACK, retention còn cần offline | Giữ file theo policy, không chỉ dựa vào ACK | Repository |
| **FLS-29** | Upload đã ACK, retention hết, không lease | Đánh dấu eligible, cleanup idempotent | Repository/file |
| **FLS-30** | Cleanup bị chạy hai lần sau crash | Không lỗi vĩnh viễn, không xóa file khác | Recovery |
| **FLS-31** | App đạt quota, cần giải phóng dung lượng | Dọn cache/expired staging trước, không xóa pending source | Quota integration |
| **FLS-32** | Thiết bị hết dung lượng khi đang ghi | Đóng stream, không báo Saved giả, giữ dữ liệu cũ | Android/iOS device |
| **FLS-33** | Decode ảnh gốc 4.000×3.000 cho thumbnail | Downsample/caching đúng; không để footprint tăng vô hạn | Performance/device |
| **FLS-34** | Chia sẻ PDF qua Android FileProvider | Receiver chỉ có read permission cần thiết; file còn đủ lâu | Android share test |
| **FLS-35** | FileProvider map thư mục quá rộng | Kiểm tra cấu hình, không phát hành quyền ngoài export | Security config review |
| **FLS-36** | iOS share sheet vẫn đang đọc file export | App không xóa ngay khi sheet mở; cleanup đúng thời điểm | iPhone share test |
| **FLS-37** | Publish ảnh vào MediaStore | Shared item được xử lý theo quyền/policy riêng, không nhầm app cache | Android scoped storage |
| **FLS-38** | Android WorkManager đang upload file persistent | Nguồn không bị xóa trước ACK, dù UI đóng | Android background |
| **FLS-39** | iOS background URLSession đang upload | File source/mapping còn; callback sau relaunch đúng operation | iPhone background |
| **FLS-40** | App offline lâu rồi bật mạng, server mất ACK | Retry cùng operation ID; file chưa xóa cho tới khi reconcile | E2E backend |
| **FLS-41** | A logout khi B có cache/file riêng | Xóa A theo scope/generation, không đụng B | Multi-account |
| **FLS-42** | Restore backup có DB nhưng thiếu file/key | Không crash hoặc đọc sai dữ liệu; có repair/recovery policy | Restore/security |

### 22.1. Ma trận thiết bị và lớp kiểm chứng

| Lớp | Cần chứng minh | Không đủ để chứng minh |
|---|---|---|
| Unit | Quy tắc TTL, owner, quota và trạng thái eligibility | OS thực sự xóa cache vào đúng lúc |
| Integration | Stream read, DB transaction, orphan recovery, FileProvider permissions trong môi trường kiểm thử | Hành vi khi máy bị khóa hoặc volume không sẵn |
| Android emulator | Scoped URI, cache/filesDir, camera/provider giả, lifecycle cơ bản | Toàn bộ khác biệt OEM/thiết bị thật |
| Android thiết bị thật | Permission, external volume, background work, disk pressure, backup policy | iOS behavior |
| iOS Simulator | Swift FileManager, picker flow, test state, logic cleanup | iCloud/provider/Keychain/OS background đầy đủ |
| iPhone/iPad thật | Document providers, file protection, Share Sheet, background URLSession, restore policy | Tự bảo đảm scheduler chạy vào giờ cố định |
| Backend test | Idempotency/ACK của upload, source retention theo revision | Độ bền local nếu chưa kiểm tra DB/file thật |

**Không tự tạo stress test làm hết dung lượng thiết bị cá nhân ngoài sự đồng ý và phương án phục hồi.** Dùng fixture có giới hạn, môi trường lab/test device, và báo cáo rõ file được tạo ở đâu, cleanup sau test ra sao.

### 22.2. Mẫu biên bản kiểm thử

```text
Case: FLS-38
App ID/build/version: [giá trị thực]
Nền tảng: Android API [x], targetSdk [y]
Thiết bị: [model hoặc emulator profile]
File: attachment fixture f-0007, 12 MiB, accountScope scope-A
Storage class: internal app-private persistent
Operation: op-A101-r7, state pending_upload
Preconditions: mất mạng; DB transaction đã commit
Steps:
  1. Lưu ảnh, xác nhận file/DB record/operation ID.
  2. Enqueue WorkManager; chuyển app vào background.
  3. Chạy cleanup theo policy, ghi nhận trạng thái lease/file.
  4. Khôi phục mạng, chờ cơ hội OS hoặc dùng test driver hợp lệ.
  5. Đối chiếu backend ACK và tồn tại file trước/sau ACK.
Expected: file nguồn còn trước ACK, không bị TTL cache dọn;
          chỉ eligible sau khi đạt retention + không còn lease.
Actual: [điền quan sát và checksum/metadata đã làm sạch]
Result: PASS / FAIL / BLOCKED / N/A
Evidence: [DB state, file manifest, WorkInfo, server test log,
           hình ảnh không chứa PII]
```

Một test chỉ thấy WorkManager `SUCCEEDED` mà chưa đối chiếu server ACK hoặc trạng thái từng operation thì chưa đủ để kết luận `FLS-38` đạt. Không ghi raw ảnh, signed URL hoặc token vào report.

## 23. Bài thực hành tổng hợp: nhập, giữ offline, upload rồi cleanup

### 23.1. Dữ kiện và yêu cầu

Ứng dụng Nhật ký công việc có hai tài khoản A và B. Trên cùng thiết bị:

- A chọn ảnh `img-A101-original` dung lượng **12 MiB** từ document provider. Ứng dụng tạo `.part` khi import và cần lưu bản gốc để gửi lên server khi có mạng.
- A có thêm `img-A102-original` dung lượng **12 MiB** đang `PENDING_UPLOAD` từ hôm trước.
- B có `img-B201-original` dung lượng **8 MiB**, đã commit vào namespace B và còn cần xem offline.
- Thumbnail của từng ảnh có thể tái tạo từ bản gốc còn sẵn.
- Budget cho nhóm ảnh offline theo bài là **160 MiB**, reserve **24 MiB**, các dữ liệu khác đã chiếm **71 MiB** trong cùng ngân sách; mỗi ảnh 12 MiB.
- Có một staging file `incoming-old.part` không còn lease, đã quá TTL 24 giờ; một staging file mới đang được reader sử dụng.
- Worker upload của A có thể thức dậy sau process death. Backend test hỗ trợ `operationId` và idempotency; không có SLA đồng bộ tức thời.

Các con số trong bài là độc lập theo đúng giả định: budget/reserve/đã dùng là tình huống capacity hoạch định; không **cộng lại** 12 MiB của A/B vào 71 MiB nếu chưa biết 71 MiB đã bao gồm những file nào. Khi kiểm thử quota, cần ghi rõ danh sách file đã tính vào `usedBytes` để tránh đếm đôi.

**Nhiệm vụ:**

1. Vẽ sơ đồ từ document provider → staging → validation → persistent store → DB/outbox → OS scheduling → server ACK → eligible cleanup.
2. Trên Android, chọn đúng `filesDir`/`noBackupFilesDir`/`cacheDir` cho ba loại: ảnh nguồn chưa upload, staging file và thumbnail. Nêu lý do backup.
3. Trên iOS, chọn `Application Support`/`Caches`/`temporaryDirectory` phù hợp; mô tả trường hợp background transfer cần file tồn tại qua process death.
4. Định nghĩa accountScope, generation, fileId và relativePath để A không đụng B; tránh path được tạo từ `DISPLAY_NAME`/filename user.
5. Viết code hoặc pseudocode stream copy từ Android `content://`, có giới hạn 20 MiB và cleanup khi lỗi; xử lý khi source là cloud provider.
6. Viết hoặc mô tả import iOS từ security-scoped URL, gọi `startAccessing...`/`stopAccessing...` đúng lúc và file coordination khi cần.
7. Chọn cơ chế ghi file/metadata an toàn, lập bảng **bốn cửa sổ crash** và cách recover.
8. Lập journal có owner/state/activeLease/createdAt/retention/pendingOperationId.
9. Tính capacity: với 160 MiB budget, 24 MiB reserve và 71 MiB đã dùng, tối đa bao nhiêu ảnh 12 MiB theo giả định? Giải thích vì sao số liệu không bằng free disk space.
10. Dựng test xóa file staging quá TTL nhưng không xóa file đang có lease hoặc ảnh pending đã cũ.
11. Giả lập server ACK bị mất sau upload; chứng minh file A vẫn còn tới khi reconcile và retry cùng operation ID.
12. Giả lập A logout, B còn dữ liệu; dọn A đúng scope, không xóa B hoặc ảnh đã publish ra thư viện chung.
13. Tạo bản export PDF qua FileProvider/Share Sheet; bảo đảm file còn đủ lâu để receiver đọc, sau đó mới cleanup theo policy.
14. Thực thi hoặc lập kế hoạch rõ ít nhất các ca `FLS-05`, `FLS-06`, `FLS-08`, `FLS-12`, `FLS-16`, `FLS-19`, `FLS-20`, `FLS-21`, `FLS-24`, `FLS-27`, `FLS-29`, `FLS-31`, `FLS-34`, `FLS-38`, `FLS-39`, `FLS-41` và `FLS-42`.
15. Nộp báo cáo expected/actual có OS/thiết bị/build, storage class, file size/hash fixture, owner, trạng thái DB và backend ACK, không chứa bí mật/PII.

### 23.2. Gợi ý tự đối chiếu

| Câu hỏi | Kết quả mong đợi |
|---|---|
| Ảnh nguồn 12 MiB chưa ACK | Persistent store, không phải chỉ cache |
| Staging `.part` đã bỏ dở | Có thể dọn khi không còn lease và đủ điều kiện |
| Thumbnail có nguồn | Cache, tạo lại nếu bị xóa |
| Android `content://` | Đọc qua ContentResolver, không suy filesystem path |
| iOS URL từ Files | Dùng security-scoped access/provider coordination theo contract |
| Capacity theo ví dụ | \(\lfloor(160-24-71)/12\rfloor = 5\) ảnh |
| Crash sau promote trước DB commit | File orphan được journal/reconcile |
| Crash sau DB commit trước enqueue | Outbox tồn tại và được schedule lại |
| Worker đang upload | Không dọn nguồn chỉ vì `mtime` cũ |
| Server ACK chưa tới | Không báo synced/không xóa pending source |
| A logout theo policy xóa local | Xóa A, không xóa B hoặc bản sao đã chia sẻ bên ngoài |
| Share sheet được mở | Không xóa export ngay khi UI mở share |
| File không còn trên filesystem | Chỉ chứng minh không còn qua path đó; không cam kết xóa bản sao backup/cloud |

### 23.3. Checklist nộp bài

- [ ] Mọi file có class (persistent/cache/staging), owner, ID và retention rõ.
- [ ] Không dùng `Uri.path`/tên gốc provider làm trusted path.
- [ ] Bản duy nhất của ảnh chưa upload được commit persistent trước khi báo Saved.
- [ ] Stream copy có giới hạn byte, hỗ trợ lỗi giữa chừng và không giữ file nửa chừng.
- [ ] Có cơ chế atomic write/promotion phù hợp và journal đối soát file–DB.
- [ ] Không xóa file đang có active lease/worker/transfer hoặc pending ACK.
- [ ] Quota/TTL tính đúng MiB, không đếm đôi và không dùng age làm tín hiệu duy nhất.
- [ ] Có chính sách backup/file protection/encryption phù hợp dữ liệu.
- [ ] FileProvider/Share Sheet không mở rộng quyền ngoài nhu cầu và không xóa export quá sớm.
- [ ] Cleanup account A không xóa dữ liệu B hoặc file ngoài sandbox không có quyền.
- [ ] Có test Android/iOS thực cho URI permission, process death, background upload và restore khi áp dụng.
- [ ] Báo cáo PASS/FAIL/BLOCKED/N/A trung thực, không chứa ảnh cá nhân, token, signed URL.

## 24. Câu hỏi tự kiểm tra

1. Vì sao `context.cacheDir` và `FileManager.temporaryDirectory` không thích hợp làm bản duy nhất của ảnh chờ upload?
2. Khác biệt giữa `filesDir`, `noBackupFilesDir` và `cacheDir` trên Android là gì?
3. Khác biệt giữa `Documents`, `Application Support`, `Caches` và `tmp` trên iOS?
4. Vì sao `content://` không được biến thành `File(uri.path!!)` một cách máy móc?
5. Khi nào nên giữ persistable URI permission, và vì sao không phải URI nào cũng cho phép?
6. Với security-scoped URL, vì sao phải đóng phạm vi truy cập sau khi copy?
7. File có extension `.jpg` hoặc MIME `image/jpeg` có phải luôn là ảnh hợp lệ, an toàn để decode không?
8. Atomic write cho metadata có đồng nghĩa với transaction atomic giữa file và Room/Core Data không?
9. Tại sao crash sau promote nhưng trước DB commit có thể tạo orphan file?
10. Vì sao `lastModified` quá 30 ngày chưa đủ cho phép xóa một file đang `PENDING_UPLOAD`?
11. Khi một file được chia sẻ qua FileProvider, vì sao không xóa ngay sau `startActivity()`?
12. Vì sao không hứa xóa bản sao file đã được người nhận share lưu ở app khác?
13. Dung lượng file JPEG 12 MiB có nói chính xác bộ nhớ RAM khi decode ảnh 4.000×3.000 không?
14. Vì sao WorkManager/BGTask được enqueue hoặc báo hoàn tất không đủ để xóa file nguồn?
15. Nếu A logout và B có ảnh offline trong cùng app, điều kiện nào ngăn cleanup xóa nhầm B?
16. Nếu file được xóa khỏi thư mục app, điều đó có chứng minh đã xóa vật lý khỏi backup/flash không?
17. Khi iOS restore database nhưng thiếu encryption key, app cần phản ứng ra sao?
18. Tại sao file đã commit cần được ưu tiên giữ khi app báo hết dung lượng, thay vì xóa tất cả cache và persistent files không phân biệt?

**Kết luận:** quản lý file trên Android và iOS là quản lý **quyền sở hữu, độ bền, trạng thái đang dùng và quyền được xóa**. Sandbox giúp phân vùng dữ liệu, nhưng không tự giải quyết backup, retention, quyền URI hoặc race giữa file và database. Hãy lưu ảnh nguồn chưa đồng bộ ở nơi bền vững, dùng staging và atomic write đúng giới hạn, quản lý active lease và cleanup journal, chỉ dọn tệp đã đủ điều kiện, cấp quyền chia sẻ tạm thời có phạm vi, và kiểm chứng sau process death trên thiết bị thật. Một vòng đời tệp đúng phải đồng thời đạt **không mất dữ liệu đã cam kết, không rò dữ liệu qua file/cache, và không giữ file tạm vô hạn**.




