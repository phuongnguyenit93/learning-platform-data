# Hiểu tác động của sao lưu, khôi phục và gỡ ứng dụng

> **Chương:** Lưu trữ cục bộ  
> **Phạm vi:** Hiểu vòng đời dữ liệu ứng dụng di động khi sao lưu, chuyển thiết bị, khôi phục, cập nhật, đăng xuất, xóa dữ liệu và gỡ/cài đặt lại ứng dụng trên Android/iOS. Bài kết nối thiết kế storage với SDK gốc, quản lý khóa, quyền truy cập, đồng bộ ngoại tuyến, thử nghiệm trên thiết bị và lựa chọn giải pháp đa nền tảng.

Người dùng có thể nghĩ rằng “đã lưu trên điện thoại” nghĩa là biên bản sẽ còn nguyên sau khi chuyển sang điện thoại mới, hoặc “xóa ứng dụng” nghĩa là mọi thông tin cá nhân biến mất. **Cả hai kết luận đều không đúng trong mọi trường hợp.** Dữ liệu có thể nằm ở nhiều vùng lưu trữ với chính sách sao lưu, xóa, chuyển thiết bị và truy cập khác nhau. Một số bản sao do hệ điều hành quản lý; một số tệp đã xuất ra vùng dùng chung; một số dữ liệu đã được đồng bộ lên máy chủ; và một số bí mật được ràng buộc bằng khóa chỉ tồn tại trên thiết bị cũ.

Chẳng hạn, **FieldNotes** là ứng dụng giả định cho kỹ thuật viên chụp ảnh, viết biên bản kiểm định, lưu nháp ngoại tuyến và đồng bộ khi có mạng. Một nháp có thể gồm bản ghi SQLite/Room hoặc SwiftData/Core Data, hai tệp ảnh, một hàng đợi upload và các thông tin quyền truy cập. Khi thiết bị được sao lưu rồi khôi phục, tình huống nguy hiểm là **database chứa bản ghi được phục hồi nhưng ảnh hoặc khóa giải mã không được phục hồi**, hoặc **hàng đợi cũ chạy lại dưới phiên đăng nhập mới**. Khi ứng dụng bị gỡ, **tệp trong vùng riêng của app có thể mất**, nhưng bản xuất ở thư mục chia sẻ hoặc dữ liệu đã đồng bộ trên backend vẫn còn.

Do đó, không nên hỏi duy nhất “file này có được backup không?”. Cần hỏi đầy đủ:

1. **Dữ liệu gốc ở đâu và ai sở hữu?**
2. **Bản sao nào có thể được tạo, bởi hệ điều hành, người dùng hoặc dịch vụ?**
3. **Khóa giải mã, token và quyền truy cập có di chuyển cùng dữ liệu không?**
4. **Khi khôi phục một phần, app có thể phát hiện và phục hồi đúng không?**
5. **Khi logout hoặc uninstall, điều gì còn tồn tại ở những nơi khác?**
6. **Có bằng chứng thử nghiệm trên các đường khôi phục thực tế, thay vì suy luận từ API?**

Bài viết dưới đây tập trung vào thiết kế và kiểm thử các ranh giới này, không hướng dẫn trích xuất dữ liệu riêng tư của người dùng hoặc vượt cơ chế bảo vệ hệ điều hành.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt **sao lưu (backup), khôi phục (restore), đồng bộ (sync), chuyển thiết bị (migration/transfer), lưu bền vững (persistence), xuất tệp (export)** và **gỡ ứng dụng (uninstall)**.
- Phân loại dữ liệu theo vùng lưu: **app-private files, database, preferences, cache, credentials/keys, shared media, tài liệu do người dùng chọn, server/cloud**.
- Hiểu **Android Auto Backup, device-to-device transfer, backup rules, Keystore và lưu trữ theo scope** mà không đồng nhất “đã được backup” với “có thể đọc sau restore”.
- Hiểu **iOS/iPadOS backup qua iCloud hoặc máy tính, Keychain, Data Protection, iCloud Drive, App Group và vùng Documents/Application Support/Caches/tmp**.
- Thiết kế **cơ chế khôi phục an toàn** khi thiếu tệp/khóa, session đã hết hạn, phiên bản schema thay đổi, outbox bị phát lại hoặc người dùng đổi tài khoản.
- Phân biệt điều gì **được xóa khi uninstall** với bản sao ở vùng chia sẻ, backup, backend hoặc dịch vụ bên thứ ba.
- Xây **ma trận kiểm thử theo nền tảng, loại backup, OS, account, thiết bị và trạng thái mạng**, với kết quả PASS/FAIL/NOT RUN trung thực.
- Giải thích chính sách lưu/xóa/phục hồi dữ liệu cho người dùng bằng ngôn ngữ rõ ràng mà không hứa điều hệ điều hành hoặc backend chưa bảo đảm.

## 1. Từ điển những thao tác dễ bị nhầm lẫn

### 1.1. Sáu khái niệm khác nhau

| Thuật ngữ | Hành vi điển hình | Không nên suy diễn |
| --- | --- | --- |
| **Lưu cục bộ (persist)** | Ghi dữ liệu vào file, SQLite, DataStore, Core Data… | Tệp chắc chắn sống sau uninstall hoặc đổi máy. |
| **Backup** | Tạo bản sao phục vụ khôi phục theo chính sách OS, app hoặc doanh nghiệp. | Mọi file đều được sao, backup ngay lập tức hay mã hóa khóa cùng cách. |
| **Restore** | Đưa dữ liệu từ bản sao trở lại một môi trường. | Nội dung, quyền, khóa và session vẫn hợp lệ nguyên trạng. |
| **Sync** | Trao đổi trạng thái với server/thiết bị khác qua giao thức ứng dụng. | Server đã xác nhận chỉ vì local file được backup. |
| **Device transfer/migration** | Chuyển thiết bị/app data qua cơ chế OS hoặc quy trình sản phẩm. | Giống hoàn toàn cloud backup hoặc dùng cùng bộ quy tắc. |
| **Export/share** | Tạo tài liệu/ảnh ở vị trí do người dùng hoặc ứng dụng ngoài kiểm soát. | Tệp export sẽ biến mất khi xóa app nguồn. |
| **Uninstall** | Gỡ gói ứng dụng và phần dữ liệu app-scoped theo hành vi OS. | Thu hồi mọi token trên server, xóa cloud backup, ảnh share hoặc tài liệu đã xuất. |

**Sync không thay thế backup.** Một bản nháp chưa đồng bộ có thể chưa tồn tại trên server; một dịch vụ đồng bộ có thể sao chép cả thao tác xóa hoặc lỗi dữ liệu. **Backup cũng không thay thế transaction**: ảnh chụp lưu trữ không nhất thiết bảo toàn logic liên kết của nhiều tệp nếu ứng dụng không có quy trình nhất quán.

### 1.2. Các câu hỏi phải đặt tại ranh giới

~~~mermaid
flowchart TD
    DATA["Một dữ liệu đang tồn tại"] --> WHERE{"Nó ở đâu?"}
    WHERE --> APP["App-private DB / files"]
    WHERE --> CACHE["Cache / temporary"]
    WHERE --> SHARED["Shared media / user documents"]
    WHERE --> REMOTE["Server / cloud account"]
    APP --> RULES["Backup policy + restore rules"]
    CACHE --> EVICT["Có thể bị dọn độc lập"]
    SHARED --> OWNER["Chủ sở hữu bên ngoài app"]
    REMOTE --> API["Retention, account và deletion API"]
    RULES --> KEY{"Có cần khóa/credential?"}
    KEY -->|Có| COMP["Khôi phục khóa và quyền có được hỗ trợ?"]
    KEY -->|Không| SCHEMA["Schema/files/owner còn hợp lệ?"]
    COMP --> SCHEMA
    SCHEMA --> TEST["Thử restore và reconciliation"]
~~~

Không thể quyết định chính sách backup chỉ dựa vào extension **.db** hay **.jpg**. Cùng một ảnh có thể xuất hiện trong thư mục riêng của app, MediaStore/Photos Library, bản xuất PDF và server CDN — mỗi bản sao có **chủ sở hữu và vòng đời** khác nhau.

### 1.3. Ba trục độc lập

Một dữ liệu có thể:

1. **Bền trong cùng cài đặt**: tồn tại khi app bị kill và mở lại.
2. **Được chọn để backup/transfer**: có bản sao theo chính sách nền tảng.
3. **Còn khả năng sử dụng sau restore**: khóa giải mã, ID, session, schema và tham chiếu tệp đều hợp lệ.

Ví dụ một database mã hóa có thể **được sao lưu thành công** nhưng **không giải mã được trên máy mới** vì khóa Android Keystore ràng buộc với máy cũ. Đây không phải lỗi mất file backup; đó là **lỗi thiết kế portability giữa dữ liệu và khóa**.

### 1.4. Trách nhiệm của ứng dụng và hệ điều hành

Hệ điều hành quyết định các cơ chế backup, điều kiện thực thi, hạn mức, quản lý vùng lưu và các tùy chọn của người dùng/doanh nghiệp. Ứng dụng chịu trách nhiệm **gắn dữ liệu đúng vùng, cấu hình rule, lưu trữ bảo vệ, khai báo tài liệu phục hồi, migration, xử lý partial restore và quyền truy cập**.

Không nên hứa “mọi máy sẽ khôi phục trong 30 giây” hay “gỡ app là không còn dữ liệu nào” nếu không kiểm soát toàn bộ đường đời của dữ liệu. Nhiều tính năng phụ thuộc **phiên bản OS, target SDK, thiết bị, nhà cung cấp, cấu hình backup, dung lượng, mạng, tài khoản và policy MDM**.

## 2. Lập bản đồ dữ liệu trước khi đặt quy tắc sao lưu

### 2.1. Data inventory của ứng dụng FieldNotes

| Dữ liệu | Nguồn sự thật dự kiến | Nhu cầu restore | Rủi ro nếu xử lý sai |
| --- | --- | --- | --- |
| Biên bản đã **SYNCED** | Backend + local cache nhất quán. | Có thể tải lại sau auth. | Hiển thị bản cũ hoặc lấy cache của người khác. |
| Biên bản **chưa sync** | Database local và file đính kèm. | Quan trọng nếu người dùng kỳ vọng giữ việc offline. | Mất công việc; khôi phục row nhưng thiếu ảnh. |
| Ảnh gốc người dùng chụp | App-private hoặc shared library tùy quy trình. | Phụ thuộc việc ảnh đã upload hay chưa. | Thiếu file hoặc sao lưu dữ liệu nhạy cảm ngoài dự kiến. |
| Thumbnail/ảnh cache | Có thể tạo lại từ ảnh gốc/server. | Thường không cần. | Backup phình to; leak cache sau switch. |
| Offline outbox | Durable repository trong cài đặt hiện tại. | Phải được thiết kế có chủ ý khi chuyển máy. | Upload trùng/sai account nếu restore job cũ. |
| Access/refresh token | Auth/secure storage và backend session. | Thường cần xác thực lại tùy policy. | Khôi phục credential không hợp lệ hoặc lộ phiên. |
| Encryption key của dữ liệu nhạy cảm | Keystore/Keychain/key hierarchy theo threat model. | Phụ thuộc chiến lược key portability. | Có ciphertext nhưng không đọc được. |
| Cấu hình UI không nhạy cảm | Preferences/State restoration. | Có thể khôi phục. | Cấu hình sai version, trở về màn hình chưa được phép. |
| File PDF người dùng xuất | Thư mục/tài liệu thuộc người dùng. | Bên ngoài vòng đời app. | Tưởng đã xóa trong app nhưng bản xuất vẫn còn. |
| Log/crash/analytics | Nền tảng chẩn đoán và nhà cung cấp. | Không cần đưa trở lại app. | Dữ liệu nhạy cảm nằm trong backup/vendor. |

**Phân loại theo mục đích, không theo tiện lợi.** Ví dụ hàng đợi outbox chứa thông tin nghiệp vụ và có thể cần bền qua process death, nhưng **không thể tùy tiện cho backup sang máy mới rồi chạy dưới phiên người dùng khác**. Ngược lại, không backup bất cứ gì có thể khiến bản nháp ngoại tuyến quan trọng mất khi đổi máy.

### 2.2. Quy tắc thiết kế cho từng nhóm

- **Server-authoritative data:** khôi phục bằng tải lại sau xác thực và phân quyền, trừ khi cần tối ưu offline cache có kiểm soát.
- **Local-only valuable data:** cần chiến lược backup/export/sync minh bạch; nếu không có, phải cảnh báo nguy cơ mất khi uninstall/đổi thiết bị.
- **Cache có thể tạo lại:** thường đặt ở thư mục cache không backup, có kế hoạch recreate.
- **Credential:** quản lý trong secure storage; không lưu plaintext chỉ để dễ backup. Khôi phục phiên phải kiểm tra backend.
- **Key và ciphertext:** thiết kế đồng thời, không để backup copy một nửa mà không có đường recovery.
- **Tệp chia sẻ:** sử dụng quyền truy cập và API nền tảng; không coi chúng là app-private hay sẽ bị gỡ theo app.
- **Telemetry:** không sao lưu dữ liệu không cần thiết, có TTL/retention và policy bảo mật riêng.

### 2.3. “Có thể tạo lại” cần được chứng minh

Một thumbnail tạo lại từ ảnh đã upload có thể không cần backup. Nhưng nếu ảnh gốc **chỉ có trong app-private files và chưa đồng bộ**, thumbnail có thể là dấu vết duy nhất người dùng còn thấy khi ảnh gốc bị mất. Đừng phân loại một tệp là cache **chỉ dựa vào tên thư mục**; hãy xác định:

1. Có nguồn gốc khác còn tồn tại không?
2. Có thể tái tạo đúng phiên bản/nội dung với quyền hiện tại không?
3. Việc tải lại có cần mạng hoặc trả phí/tốn dữ liệu đáng kể không?
4. Có dữ liệu nhạy cảm nào không nên xuất hiện trong backup không?

## 3. Android: vùng lưu trữ và tác động của uninstall

### 3.1. Bản đồ Android

| Vùng | Ví dụ API/đường logic | Khi app bị gỡ | Liên quan backup/transfer |
| --- | --- | --- | --- |
| **Internal app-specific files** | filesDir, databases, DataStore/preferences. | Thông thường dữ liệu app bị gỡ cùng package/user profile. | Có thể thuộc phạm vi backup theo rule và điều kiện OS. |
| **Internal cache** | cacheDir. | Bị xóa khi gỡ; có thể bị OS dọn sớm. | Không nên dựa vào cache cho backup. |
| **External app-specific files** | getExternalFilesDir(...). | Thường bị gỡ theo app; phụ thuộc storage/media và thiết bị. | Không mặc định giống internal backup; kiểm tra rule/API cụ thể. |
| **External app-specific cache** | externalCacheDir. | Dữ liệu tạm, không bền. | Không dùng như kho backup. |
| **Shared media** | MediaStore Pictures/Movies/Downloads thích hợp. | Có thể tồn tại độc lập với app theo chủ sở hữu/quy tắc xóa. | Phụ thuộc cơ chế sao lưu ảnh/tệp của người dùng, không Auto Backup app data đơn giản. |
| **Tài liệu do user chọn** | Storage Access Framework/DocumentProvider URI. | Tài liệu thuộc provider/người dùng; không tự biến mất vì app bị gỡ. | Quyền URI có thể thay đổi, không giả định còn sau restore. |
| **Android Keystore** | KeyStore-managed key. | Khóa app-scoped có thể bị loại bỏ khi gỡ và không được chuyển bằng backup bình thường. | Không coi key hardware-bound là portable. |
| **Backend/cloud của sản phẩm** | API, object storage. | Không tự xóa khi uninstall. | Độc lập với OS backup; phụ thuộc account và retention. |

**Lưu ý giới hạn:** Android có nhiều user profiles, work profiles, OEM behavior và các tùy chọn quản lý thiết bị. “Thường” phản ánh hành vi phổ biến, không thay thế kiểm thử cho target SDK, storage API và thiết bị hỗ trợ thực.

### 3.2. Internal files và database

Trên Android, **Room** dựa trên SQLite; ứng dụng cũng có thể dùng **DataStore** cho dữ liệu nhỏ và các file nội bộ cho ảnh/biên bản. Đây là các đường app-scoped: hệ thống bảo vệ khỏi các app thông thường khác theo sandbox và tự động quản lý khi gỡ app.

Ví dụ:

~~~kotlin
val reportsDir = File(context.filesDir, "reports")
val thumbnailsDir = File(context.cacheDir, "thumbnails")
~~~

**reportsDir** và **thumbnailsDir** trong ví dụ là các đường logic, không có nghĩa mọi tệp trong reportsDir luôn được Auto Backup. Quyết định backup phụ thuộc cấu hình, điều kiện OS và các loại tệp được phép. **thumbnailsDir** là nơi thích hợp cho dữ liệu có thể tạo lại; không lưu duy nhất ảnh quan trọng vào cacheDir.

### 3.3. Vùng dùng chung và tài liệu do người dùng quản lý

Nếu FieldNotes xuất PDF sang **Downloads** hoặc lưu ảnh qua **MediaStore**, tệp có thể được quản lý như nội dung người dùng, không phải một file nằm hoàn toàn trong sandbox của app. Khi uninstall, người dùng có thể vẫn sở hữu bản PDF hoặc ảnh đó. Tương tự, nếu mở tài liệu bằng **ACTION_OPEN_DOCUMENT/SAF**, app đang có quyền truy cập một **URI** do provider cung cấp; dữ liệu thuộc provider.

Không nên:

- Tự xóa mọi ảnh có cùng tên trong Shared Media khi người dùng nhấn “Xóa dữ liệu ứng dụng”.
- Giả định quyền URI được cấp qua một lần chọn tệp sẽ hoạt động trên điện thoại mới.
- Lưu absolute filesystem path của MediaStore item làm danh tính lâu dài.
- Đưa URI signed/download/file path chứa thông tin người dùng vào Logcat để debug restore.

Nên lưu **document identity/URI + provenance/owner theo quy trình**, kiểm tra quyền trước khi truy cập và có đường **chọn lại tệp/relink** khi URI không còn hợp lệ.

### 3.4. “Xóa dữ liệu” và “Gỡ ứng dụng” không phải một thao tác

Trên Android, người dùng có thể **Clear storage/app data**, **Clear cache**, **Uninstall**, hoặc thiết bị có thể **archiving/offloading** app theo cơ chế được hỗ trợ. Các thao tác này có thể giữ/xóa tập dữ liệu khác nhau:

- **Clear cache:** chỉ hướng tới cache; không được coi là đã xóa nháp/credential.
- **Clear storage/data:** đưa nhiều dữ liệu app về trạng thái ban đầu, ảnh hưởng session/draft và việc khôi phục. Chưa chắc xóa bản sao remote/shared.
- **Uninstall:** thường gỡ app và dữ liệu riêng liên quan; không làm server xóa tài khoản.
- **Archive/offload:** cơ chế cụ thể có thể giữ dữ liệu app để khôi phục khi cài lại, không nên mô tả như uninstall đầy đủ.

**Kiểm thử từng đường riêng** trên phiên bản OS và thiết bị mục tiêu, đặc biệt nếu sản phẩm báo cho người dùng rằng nháp sẽ được giữ hay bị xóa.

## 4. Android Auto Backup: phạm vi, điều kiện và giới hạn

### 4.1. Auto Backup hoạt động ở lớp nào?

**Android Auto Backup** là cơ chế hệ thống có thể sao lưu dữ liệu ứng dụng đủ điều kiện để khôi phục, ví dụ khi cài lại ứng dụng hoặc thiết lập thiết bị khác, theo điều kiện OS, thiết bị, tài khoản và cấu hình ứng dụng. Tùy phiên bản nền tảng và hình thức truyền, dữ liệu có thể đi qua **cloud backup** hoặc **device-to-device transfer**.

Các điểm cần nhớ:

1. **Không phải lệnh sao lưu đồng bộ do màn hình tự gọi mỗi khi người dùng nhấn Lưu.** Việc app ghi thành công không bảo đảm backup mới đã tồn tại ngay.
2. **Không phải mọi file app-private đều được đưa vào**: vùng cache/no-backup, cấu hình include/exclude, giới hạn dung lượng và trạng thái thiết bị tác động đến tập dữ liệu.
3. **Backup không đồng nghĩa với sync thời gian thực**: các thay đổi sau điểm backup có thể chưa được phản ánh.
4. **Hệ điều hành quyết định khi nào và có thực hiện không** theo điều kiện, phiên bản, thiết lập và dịch vụ hỗ trợ.
5. **Backup dữ liệu không tự sao lưu các khóa mật mã ràng buộc thiết bị**.
6. **Restore không xác nhận quyền server**: token/tenant/role có thể thay đổi kể từ khi backup.

Vì vậy, sản phẩm không được ghi “Bạn có thể gỡ ứng dụng, mọi biên bản chắc chắn sẽ khôi phục” chỉ vì đã bật Auto Backup.

### 4.2. Android 12+ phân biệt cloud backup và device transfer

Khi thiết kế cho Android hiện đại, cần kiểm tra **android:dataExtractionRules** (cấu hình backup/transfer trên các phiên bản áp dụng, đặc biệt khi target Android 12/API 31 trở lên) và **android:fullBackupContent** cho phạm vi phiên bản cũ được hỗ trợ. Hai đường có thể có chính sách khác nhau:

| Trường hợp | Ví dụ mong muốn | Nguy cơ nếu chỉ test một đường |
| --- | --- | --- |
| **Cloud backup** | Không backup token và ciphertext chỉ giải mã được trên máy cũ. | Restore cloud gây lỗi không đọc được DB. |
| **Device-to-device transfer** | Chuyển các draft đủ điều kiện theo quy tắc đã thiết kế. | Tệp nhạy cảm được chuyển ngoài ý muốn nếu rule không áp dụng đúng. |
| **Tệp không thuộc backup** | Cache ảnh, dữ liệu tải lại được, secret chỉ dùng cục bộ. | Tệp biến mất nhưng DB vẫn trỏ tới đường cũ. |
| **Backup của profile/thiết bị managed** | Tuân thủ MDM/doanh nghiệp. | Giả định dữ liệu công ty luôn được chuyển hoặc không bao giờ được chuyển. |

**Chú ý:** thuộc tính **android:allowBackup** và khả năng hạn chế device-to-device transfer có sắc thái theo **phiên bản Android, target SDK, OEM và cấu hình doanh nghiệp**. Đừng chỉ đặt **allowBackup=false** rồi khẳng định mọi hình thức chuyển dữ liệu đều không thể xảy ra. Hãy đối chiếu tài liệu Android cho phiên bản hỗ trợ, thiết kế **data-extraction-rules** cụ thể và kiểm thử cloud/D2D độc lập.

### 4.3. Một cấu hình minh họa

Manifest (giả định target/thiết lập hỗ trợ Android 12+):

~~~xml
<application
    android:allowBackup="true"
    android:dataExtractionRules="@xml/data_extraction_rules"
    android:fullBackupContent="@xml/backup_rules">
    <!-- Các thành phần ứng dụng -->
</application>
~~~

Ví dụ cấu trúc **res/xml/data_extraction_rules.xml**:

~~~xml
<?xml version="1.0" encoding="utf-8"?>
<data-extraction-rules>
    <cloud-backup>
        <include domain="file" path="recoverable_drafts/" />
        <exclude domain="file" path="session_cache/" />
        <exclude domain="sharedpref" path="auth_state.xml" />
    </cloud-backup>
    <device-transfer>
        <include domain="file" path="recoverable_drafts/" />
        <exclude domain="file" path="session_cache/" />
        <exclude domain="sharedpref" path="auth_state.xml" />
    </device-transfer>
</data-extraction-rules>
~~~

Ví dụ này chỉ mô tả **cấu trúc chính sách**: folder **recoverable_drafts/** phải thực sự chứa dữ liệu **được phép và có thể sử dụng sau restore**; không phải toàn bộ offline draft nào cũng nên backup. Các tên file/path ở đây là giả định. Trong ứng dụng thật, cần xác định **database và file ảnh liên quan** có được backup như một đơn vị logic không; một cấu hình chỉ include thư mục draft mà bỏ DB metadata có thể không khôi phục đúng.

Với phiên bản Android cũ, có thể dùng file rule cho **android:fullBackupContent**, ví dụ minh họa:

~~~xml
<?xml version="1.0" encoding="utf-8"?>
<full-backup-content>
    <exclude domain="sharedpref" path="auth_state.xml" />
    <exclude domain="file" path="session_cache/" />
</full-backup-content>
~~~

**Không sao chép nguyên rule mẫu vào production** rồi nghĩ đã bao phủ Room databases, WorkManager DB, ảnh, DataStore hoặc secret store. Các **domain hợp lệ, cú pháp, cách include/exclude và cách merge rule theo OS** phải được kiểm tra với tài liệu phiên bản đang dùng. Nếu muốn loại toàn bộ một nhóm dữ liệu, hãy kiểm tra những tệp thật thuộc đúng domain, có file phụ/WAL hoặc tên khác hay không.

### 4.4. noBackupFilesDir

Android cung cấp **Context.noBackupFilesDir** cho những file mà ứng dụng không muốn hệ thống Auto Backup sao lưu theo cơ chế hỗ trợ. Ví dụ lưu một trạng thái chỉ có ý nghĩa trong **một cài đặt**:

~~~kotlin
data class InstallationMarker(
    val installEpoch: String
)

fun installationMarkerFile(context: Context): File =
    File(context.noBackupFilesDir, "install_marker.json")
~~~

**Không suy rằng noBackupFilesDir có thể bảo vệ một secret plaintext khỏi app bị khai thác hoặc thiết bị đã bị xâm nhập.** Nó là quyết định phạm vi backup, không phải mã hóa. Nếu cần bảo vệ token/khóa, dùng hệ thống quản lý secret phù hợp và thiết kế chống sao lưu không mong muốn.

Một **installation marker** do app tự tạo có thể giúp nhận biết database restore từ một cài đặt khác, nhưng không phải bằng chứng mật mã tuyệt đối về danh tính thiết bị. Đừng sử dụng một UUID install marker như cơ chế xác thực hay authorization.

### 4.5. Quy tắc bao gồm file và hạn mức

Không nên lưu tất cả ảnh gốc dung lượng lớn vào vùng được Auto Backup rồi kỳ vọng hệ điều hành sẽ sao lưu không giới hạn. Cần:

- Xác định **giới hạn dung lượng** và chính sách backup hiện hành theo dịch vụ/OS.
- Tách ảnh đã **upload thành công** (có thể tải lại) khỏi ảnh **chưa upload** (có thể là dữ liệu duy nhất).
- Cân nhắc **sao lưu ứng dụng riêng/đồng bộ được xác nhận** khi dữ liệu local-only vượt khả năng backup OS.
- Không dùng backup OS như **hàng đợi đồng bộ**; backup có thể diễn ra không đúng thời điểm nghiệp vụ.
- Có xử lý **khôi phục thiếu file** thay vì crash/đánh dấu đã sync.

Mốc dung lượng, lịch chạy và điều kiện thiết bị có thể thay đổi theo nền tảng; các giá trị trong tài liệu kỹ thuật cũ phải được xác minh trước khi dùng làm cam kết sản phẩm.

### 4.6. Auto Backup không phải chỉ số “đã sao lưu”

Một giao diện kiểu “Bản nháp an toàn trên cloud” phải dựa vào **xác nhận của một cơ chế sao lưu/đồng bộ do ứng dụng có thể kiểm chứng**, không chỉ vì manifest cho phép Auto Backup. Ứng dụng có thể không biết OS đã sao lưu đến mốc nào hoặc tài khoản backup hiện có hoạt động hay không.

Với FieldNotes, nếu người dùng chuẩn bị đổi máy, cách diễn đạt phù hợp hơn:

> “Các biên bản đã được máy chủ xác nhận đồng bộ có thể tải lại sau khi đăng nhập. Bản nháp chưa đồng bộ chỉ có trên thiết bị này, trừ khi bạn đã dùng quy trình sao lưu hoặc chuyển dữ liệu được hỗ trợ và kiểm tra thành công.”

Thông điệp thực tế phải dựa trên năng lực sản phẩm đã triển khai, không coi đoạn trên là lời hứa chung cho mọi ứng dụng.

## 5. Android Keystore, dữ liệu mã hóa và lỗi khôi phục

### 5.1. Vì sao file còn nhưng dữ liệu không giải mã được?

Android Keystore có thể quản lý khóa ràng buộc với thiết bị/môi trường bảo mật. Ứng dụng có thể dùng khóa đó để mã hóa database, token hoặc file. Khi backup chuyển **ciphertext** sang thiết bị mới nhưng khóa không chuyển theo:

~~~mermaid
flowchart LR
    A["Thiết bị A: DB mã hóa"] --> BACKUP["Backup gồm ciphertext"]
    KA["Keystore A: khóa không portable"] -. "Không chuyển như file bình thường" .-> NEW
    BACKUP --> NEW["Thiết bị B: restore ciphertext"]
    NEW --> Q{"Có khóa hợp lệ?"}
    Q -->|Không| FAIL["Không giải mã được"]
    Q -->|Có qua recovery được thiết kế| OK["Mở dữ liệu theo quyền mới"]
~~~

**Không khắc phục** bằng cách lưu khóa giải mã plaintext cạnh file DB để “backup luôn khóa”. Cách đó phá vỡ mục tiêu bảo vệ dữ liệu. Phải thiết kế **recovery/key wrapping hợp lệ, backend re-download hoặc buộc login lại**, tùy tính nhạy cảm.

### 5.2. Các phương án khôi phục có đánh đổi

| Phương án | Phù hợp khi | Đổi lại |
| --- | --- | --- |
| **Không backup dữ liệu phụ thuộc khóa thiết bị** | Có bản chuẩn trên backend hoặc dữ liệu không cần chuyển. | Nháp local-only có thể mất khi đổi máy. |
| **Sync dữ liệu nghiệp vụ đã xác thực** | Có server giữ dữ liệu và quyền. | Cần mạng, quản trị retention, idempotency và dữ liệu chưa sync. |
| **Backup có khóa phục hồi được thiết kế** | Có yêu cầu khôi phục offline quan trọng và mô hình mật mã phù hợp. | Phức tạp hơn: recovery credentials, key wrapping, UX, threat model. |
| **Export mã hóa do người dùng quản lý** | Sản phẩm có yêu cầu xuất/di chuyển thủ công. | Phải quản lý passphrase/key, rủi ro quên khóa, rủi ro bản xuất ngoài app. |
| **Giữ dữ liệu chỉ trên thiết bị** | Thông tin nhạy cảm hoặc chính sách không cho transfer. | Cần thông báo rõ khi uninstall/đổi máy. |

**Không có lựa chọn “an toàn nhất cho mọi ứng dụng”.** Một hệ thống kiểm định có thể ưu tiên không mất báo cáo chưa gửi; ứng dụng danh tính có thể ưu tiên không mang token/khóa giữa thiết bị; doanh nghiệp còn có policy MDM và lưu giữ dữ liệu riêng.

### 5.3. Khôi phục token không đồng nghĩa khôi phục phiên

Sau khi restore, token cũ có thể:

- Đã **hết hạn** hoặc bị thu hồi ở server.
- Gắn với **thiết bị/session** không còn hợp lệ.
- Không giải mã được vì khóa Keystore cũ mất.
- Thuộc **account A** trong khi người dùng đang chọn B.
- Đã bị thay thế bởi một refresh token mới theo cơ chế rotation.

Vì vậy bootstrap sau restore nên chuyển sang **Restoring/ReauthRequired**, chỉ vào Active khi auth layer đã xác minh theo hợp đồng. Không dùng một cột **isLoggedIn=true** được backup làm nguồn sự thật của quyền truy cập.

### 5.4. Mẫu xử lý lỗi đọc protected storage

~~~kotlin
sealed interface ProtectedDataOpenResult {
    data class Opened(val bytes: ByteArray) : ProtectedDataOpenResult
    data object Missing : ProtectedDataOpenResult
    data object KeyUnavailable : ProtectedDataOpenResult
    data object CorruptOrIncompatible : ProtectedDataOpenResult
}

suspend fun openLocalDraft(
    storage: ProtectedDraftStorage,
    localId: String
): ProtectedDataOpenResult =
    try {
        storage.read(localId)
    } catch (error: KeyUnavailableException) {
        ProtectedDataOpenResult.KeyUnavailable
    } catch (error: DataIntegrityException) {
        ProtectedDataOpenResult.CorruptOrIncompatible
    }
~~~

**ProtectedDraftStorage, KeyUnavailableException và DataIntegrityException là giao diện/loại lỗi minh họa**, không phải các lớp hệ thống có sẵn. Production cần phân biệt **khóa tạm không khả dụng** (ví dụ thiết bị chưa mở khóa, quyền biometric chưa được cấp), **khóa mất vĩnh viễn**, **ciphertext hỏng**, **schema migration lỗi** và **thiếu file**. Không catch mọi exception rồi tự xóa toàn bộ database.

Nếu cần phục hồi dữ liệu chưa sync, ưu tiên **quarantine trạng thái lỗi và hỗ trợ recovery có kiểm soát**. Một app tự xóa mọi tệp khi gặp BadPadding/AEADBadTag hoặc auth failure có thể làm mất cơ hội phục hồi dữ liệu quan trọng.

### 5.5. Không dùng “thử giải mã” làm quyền truy cập

Mở được database bằng một khóa cũ không có nghĩa account đó còn quyền đọc nội dung sau khi backend đã revoke. **Khả năng giải mã local** và **authorization server** là hai lớp khác nhau. Nếu sản phẩm cho phép offline access, cần policy/lease rõ; không thể cam kết thu hồi tức thời một bản dữ liệu đã đưa tới máy đang offline.

## 6. Android Room, SQLite, DataStore và tệp đính kèm khi backup

### 6.1. Database là tập dữ liệu có cấu trúc, không chỉ một file

**Room** quản lý SQLite; SQLite có thể dùng **write-ahead logging (WAL)** và file phụ. Nếu ứng dụng cố sao chép trực tiếp một file **.db** đang mở rồi bỏ qua trạng thái WAL/transaction, bản sao có thể thiếu dữ liệu đã commit hoặc không nhất quán.

Đối với một **backup ứng dụng tự triển khai** (không phải Auto Backup OS), cần dùng phương pháp **database backup/snapshot nhất quán** theo SQLite/Room và quy tắc đóng/đồng bộ thích hợp; không ngẫu nhiên copy file database trong lúc có writer. Với Auto Backup OS, phải tuân thủ cơ chế và hướng dẫn nền tảng thay vì tự can thiệp vào quá trình hệ thống.

### 6.2. Transaction DB không bao phủ file ảnh

Ví dụ repository:

~~~text
Database:
  report(local-R101, revision=7, photo=P-01, P-02)
  outbox(E-7, owner=A/T1, status=QUEUED)

App files:
  reports/local-R101/P-01.jpg
  reports/local-R101/P-02.jpg
~~~

Nếu bản backup chỉ lấy DB mà không có file ảnh, row vẫn tồn tại nhưng ảnh không mở được. Nếu chỉ có ảnh mà DB không phục hồi, ảnh trở thành **orphan files**. Cần có:

1. **Manifest/index** của report và attachments (ID, version, content hash/size nếu cần).
2. Quy trình commit tệp tạm và metadata DB theo trạng thái rõ ràng.
3. **Consistency check** khi restore: DB row → file exists → checksum/type/quyền hợp lệ.
4. Cơ chế **reconcile**: tải lại ảnh đã SYNCED, thử phục hồi ảnh chưa SYNCED từ backup nếu có, hoặc đánh dấu **ATTACHMENT_MISSING**.
5. **Cleanup có điều kiện** cho tệp mồ côi, không xóa trước khi biết đó là ảnh duy nhất.

**Không báo “Đã khôi phục đầy đủ” nếu chỉ mở được database**. Đối với bản nháp có ảnh bắt buộc, tính đầy đủ phải được định nghĩa theo business invariant.

### 6.3. DataStore và preferences

DataStore là một cơ chế lưu dữ liệu cấu hình; trong backup có thể có dữ liệu thuộc các file tương ứng nếu được phép theo rule. Nhưng **một preference activeTenantId hoặc isLoggedIn** đã backup có thể không còn hợp lệ sau khi user đổi account hay backend revoke quyền.

Phân loại:

- **Theme, text size, một số tùy chọn UI:** thường có thể khôi phục nếu phiên bản schema còn tương thích.
- **Recently opened report ID:** có thể restore dưới dạng **navigation intent**, nhưng phải xác minh account/tenant/resource trước khi hiện nội dung.
- **Refresh token/session**: cần protected storage và policy đặc biệt, không mặc định backup.
- **Last sync status/offset:** phải kiểm tra với server/repository sau restore; không tự đánh dấu SYNCED dựa vào flag cũ.

### 6.4. WorkManager và các hàng đợi hệ thống

WorkManager duy trì trạng thái công việc trong một cơ sở dữ liệu/hệ thống scheduling của ứng dụng, nhưng **không được hiểu là một bản backup có thể chuyển các job đang chạy nguyên trạng sang điện thoại khác**. Công việc nền ràng buộc vào môi trường OS, lịch, constraint và tiến trình; sau restore phải có bước **reconcile/schedule lại từ outbox nghiệp vụ**.

Một thiết kế tốt tách:

~~~text
Durable business outbox (application-owned source of truth)
        |
        v
WorkManager scheduling (execution mechanism)
        |
        v
Server request (idempotency key + ACK)
~~~

**Không dùng worker ID hoặc JobScheduler state làm bằng chứng server đã commit.** Worker bị dừng có thể cần retry; khi restore, có thể phát lại một request đã tới server trước đó, nên cần idempotency/revision check.

### 6.5. Tách database schema version và backup format version

Room có migration theo schema version. Nhưng migration DB **không tự sửa các file ảnh, URI, token hoặc nội dung được mã hóa bằng khóa không còn**. Một dữ liệu khôi phục từ bản app cũ có thể cần:

1. Xác định version của database và backup/application data format.
2. Chạy schema migration phù hợp trong điều kiện có dữ liệu thực tế.
3. Kiểm tra file references và root path mới.
4. Rebind account/tenant và quyền, không cho phép “đường dẫn hợp lệ” vượt authorization.
5. Đối chiếu outbox/sync state với server trước khi chạy worker.

**Không tự động dùng destructive migration cho dữ liệu nháp chưa đồng bộ** chỉ vì thiếu migration; thao tác này có thể xóa dữ liệu duy nhất của người dùng.

## 7. iOS/iPadOS: sandbox, iCloud Backup và bản sao ngoài ứng dụng

### 7.1. Vùng lưu trữ trên iOS

| Vùng/dịch vụ | Dùng cho | Backup/khôi phục và uninstall |
| --- | --- | --- |
| **Documents** trong app container | Tài liệu người dùng hoặc dữ liệu cần giữ; một số app cho phép chia sẻ qua Files. | Có thể thuộc backup theo điều kiện; thường bị gỡ cùng app container khi uninstall. |
| **Library/Application Support** | Dữ liệu hỗ trợ bền vững như database, cấu hình/asset cần giữ. | Có thể thuộc backup; cần kiểm soát tệp nhạy cảm và không thể tạo lại. |
| **Library/Caches** | Nội dung có thể tải/tạo lại. | Không dựa vào backup; có thể bị OS dọn. |
| **tmp / temporaryDirectory** | Tệp tạm và trung gian xử lý. | Có thể bị xóa khi hệ thống quyết định; không phù hợp dữ liệu duy nhất. |
| **Keychain** | Credential và bí mật với các accessibility/access control attributes. | Không giống file app container; behavior khác theo thuộc tính và môi trường. |
| **iCloud Drive / Files provider** | Tài liệu do người dùng/provider quản lý. | Có thể còn sau uninstall, phụ thuộc vị trí/owner/tài khoản. |
| **Photos Library** | Ảnh do người dùng cấp quyền hoặc app lưu vào thư viện. | Có vòng đời riêng với ứng dụng; không tự xóa khi gỡ app. |
| **App Group shared container** | Chia sẻ dữ liệu giữa app và extension có entitlement. | Vòng đời/backup/phân quyền phụ thuộc group, các thành phần cài đặt và policy. |
| **Backend sản phẩm** | Tài khoản, báo cáo, ảnh đã upload. | Không bị xóa chỉ vì người dùng gỡ app trên thiết bị. |

**Đặc biệt:** đường dẫn sandbox tuyệt đối có thể khác sau reinstall/restore. Không lưu raw absolute path rồi giả định container root không đổi; lưu relative path dưới root được xác định lại khi chạy và có cơ chế resolve/migration.

### 7.2. iCloud Backup khác iCloud Drive

Hai sản phẩm/cơ chế dễ bị đánh đồng:

- **iCloud Backup:** tạo bản sao dữ liệu thiết bị/app đủ điều kiện để khôi phục theo quy trình Apple hỗ trợ; người dùng có thể bật/tắt hoặc cấu hình theo khả năng của OS.
- **iCloud Drive:** dịch vụ tệp/tài liệu được đồng bộ giữa các thiết bị và có thể được người dùng quản lý trong Files, theo quy tắc cloud document khác.

Nếu FieldNotes lưu ảnh vào **app sandbox Documents**, điều đó không có nghĩa ảnh tự xuất hiện trong **iCloud Drive** như một tài liệu người dùng nhìn thấy. Ngược lại, nếu người dùng xuất PDF vào một provider iCloud Drive, tệp có thể có **vòng đời ngoài app** và không bị xóa chỉ vì gỡ FieldNotes.

### 7.3. iCloud Backup và backup qua máy tính

Trên thiết bị Apple, người dùng có thể khôi phục từ **iCloud backup** hoặc **backup bằng Finder/Apple Devices/iTunes** theo nền tảng và hệ điều hành hỗ trợ. Những hình thức này không nên bị coi là giống hệt:

- Điều kiện thiết bị/tài khoản và quyền truy cập bản sao có thể khác.
- Các tùy chọn **encrypted computer backup** ảnh hưởng tới tập dữ liệu bảo vệ, đặc biệt một số thông tin nhạy cảm.
- Các **Keychain items** có hành vi di chuyển khác nhau dựa trên accessibility class, thuộc tính **ThisDeviceOnly** và mô hình backup/restore.
- **Thiết bị được quản lý** có thể bị hạn chế backup qua MDM.
- Restore từ backup không tự phục hồi quyền server hoặc phiên đăng nhập đã bị thu hồi.

**Đừng ghi “iCloud Backup luôn bao gồm Keychain” hoặc “Keychain không bao giờ chuyển máy”.** Đó là hai khẳng định quá mức. Khi cần thiết kế cụ thể, phải phân biệt loại item, thuộc tính accessibility, phương thức backup, thiết bị đích và tài liệu Apple hiện hành.

### 7.4. Tệp cần backup và tệp có thể tái tạo

Apple cung cấp cơ chế đánh dấu **NSURLIsExcludedFromBackupKey** qua resource values cho các tệp/directory không nên được sao lưu theo chính sách hệ thống. Ví dụ:

~~~swift
import Foundation

func markExcludedFromBackup(_ url: URL) throws {
    var fileURL = url
    var values = URLResourceValues()
    values.isExcludedFromBackup = true
    try fileURL.setResourceValues(values)
}

let cacheRoot = FileManager.default.urls(
    for: .cachesDirectory,
    in: .userDomainMask
).first!
~~~

**Ví dụ API minh họa**; production nên xử lý optional/error, không dùng force unwrap bừa bãi. Thuộc tính **isExcludedFromBackup** hữu ích cho dữ liệu có thể tải/tạo lại, không biến thư mục thành vùng lưu bí mật được mã hóa. **Không chỉ dựa vào tên folder**: cần kiểm tra app đặt dữ liệu vào đâu, backups có tồn tại và OS có áp dụng resource property như mong đợi hay không.

Nếu FieldNotes giữ ảnh chưa gửi trong **Application Support**, phải cân nhắc **có sao lưu có chủ đích hay buộc đồng bộ/export trước khi đổi máy**. Nếu đặt chúng trong Caches và hệ điều hành dọn, người dùng có thể mất ảnh ngay cả khi chưa uninstall.

### 7.5. Data Protection và khả năng đọc tệp khi thiết bị khóa

iOS có **Data Protection** và các file protection classes kiểm soát khả năng truy cập dữ liệu khi thiết bị bị khóa/đã mở khóa, tùy cấu hình và thiết bị. Một file được backup/restore không bảo đảm luôn đọc được trong mọi thời điểm:

- Background upload có thể cần tệp trong lúc máy đang khóa.
- Mở khóa sau khi khởi động lại có thể thay đổi khả năng truy cập.
- Một protected file có thể tạm thời **không thể mở** chứ không phải đã bị xóa/hỏng.
- Một Keychain item có accessibility **WhenUnlocked** khác với **AfterFirstUnlock** về khả năng dùng khi nền.

Lựa chọn mức bảo vệ cần dựa trên dữ liệu và nghiệp vụ. **Không hạ mức file protection chỉ để một worker chạy được** nếu trái threat model; có thể chuyển sang scheduler/đường làm việc phù hợp khi người dùng mở khóa.

### 7.6. Không nhầm iCloud sync và dữ liệu doanh nghiệp

Nếu ứng dụng chứa biên bản khách hàng hoặc dữ liệu doanh nghiệp nhạy cảm, trước khi cho backup/sync sang dịch vụ cloud do người dùng kiểm soát, cần kiểm tra **chính sách tổ chức, MDM, yêu cầu pháp lý và loại dữ liệu**. Một bản sao ở iCloud Drive của người dùng khác với bản lưu tại backend doanh nghiệp có quyền, audit và retention riêng.

Không phải ứng dụng nào cũng được phép dùng iCloud sync cho mọi ảnh/cơ sở dữ liệu. Khi không có cơ sở rõ, không tự bật đồng bộ bản nháp nhạy cảm ra cloud chỉ để giảm nguy cơ mất dữ liệu.

## 8. iOS Keychain: thuộc tính thiết bị và hệ quả khi gỡ/cài lại

### 8.1. Keychain không có cùng vòng đời với file sandbox

Keychain lưu credential như generic password, token hoặc khóa theo **accessibility/access group** và điều kiện quản lý của hệ thống. Khi app bị gỡ, file trong app container thường bị xóa; **Keychain item không nên được coi là tự động xóa đúng cùng lúc trong mọi trường hợp**. Trên một số môi trường, item có thể vẫn tồn tại và được app cùng access group truy cập sau khi cài lại; ở môi trường khác, item có thể không còn hoặc không đọc được.

Hệ quả quan trọng:

1. **Reinstall có thể phát hiện secret cũ** nếu thiết kế không chủ động kiểm tra vòng đời cài đặt.
2. **Không thể hứa khôi phục phiên** chỉ vì có một Keychain item; backend có thể revoke hoặc session hết hạn.
3. **Không thể bảo đảm xóa token khỏi mọi bản sao server/backup** chỉ bằng việc uninstall.
4. Nếu sản phẩm có yêu cầu **fresh install = signed out**, cần thiết kế cơ chế nhận biết/đánh dấu cài đặt mới phù hợp và xác minh server; đừng chỉ dựa vào hành vi có vẻ ổn trên một thiết bị thử.

### 8.2. Keychain accessibility và ThisDeviceOnly

Các thuộc tính như:

- **kSecAttrAccessibleWhenUnlocked** — nhằm hạn chế truy cập khi thiết bị khóa theo chính sách.
- **kSecAttrAccessibleAfterFirstUnlock** — có thể phù hợp những tác vụ nền cần truy cập sau lần mở khóa đầu tiên, với đánh đổi về bảo vệ.
- **...ThisDeviceOnly** — các biến thể hạn chế việc di chuyển item sang thiết bị khác theo cơ chế backup/restore hỗ trợ.
- **kSecAttrAccessControl** — có thể gắn yêu cầu user presence/biometrics theo threat model.

**ThisDeviceOnly không có nghĩa mọi dạng backup/restore đều hành xử giống nhau**; cần kiểm tra đúng thuộc tính, phương thức di chuyển và yêu cầu sản phẩm. Nếu một app cần khôi phục credential sang máy mới, phải thiết kế lại quy trình xác thực thay vì tự đưa token plaintext vào Documents.

### 8.3. Ví dụ Keychain item không portable

~~~swift
import Foundation
import Security

func storeLocalDeviceSecret(
    service: String,
    account: String,
    data: Data
) throws {
    let query: [String: Any] = [
        kSecClass as String: kSecClassGenericPassword,
        kSecAttrService as String: service,
        kSecAttrAccount as String: account
    ]

    // Ví dụ đơn giản: xóa item khớp key cũ rồi thêm lại.
    let removed = SecItemDelete(query as CFDictionary)
    guard removed == errSecSuccess ||
          removed == errSecItemNotFound else {
        throw NSError(
            domain: NSOSStatusErrorDomain,
            code: Int(removed)
        )
    }

    var attributes = query
    attributes[kSecValueData as String] = data
    attributes[kSecAttrAccessible as String] =
        kSecAttrAccessibleWhenUnlockedThisDeviceOnly

    let status = SecItemAdd(attributes as CFDictionary, nil)
    guard status == errSecSuccess else {
        throw NSError(
            domain: NSOSStatusErrorDomain,
            code: Int(status)
        )
    }
}
~~~

**Mã minh họa Keychain API**: thao tác xóa rồi thêm **không nguyên tử**; có thể mất item cũ nếu add mới thất bại. Production nên dùng update/rotation được thiết kế, cùng error handling, accessibility, access group và account scope phù hợp. Dữ liệu **data** phải là secret do hệ thống auth/key management kiểm soát, không được ghi ra log.

Nếu một Keychain item được tạo **ThisDeviceOnly**, ứng dụng không nên trông đợi nó được dùng thành công trên điện thoại mới sau restore. Đây có thể là **mong muốn bảo mật**, nhưng nếu còn file ciphertext bị backup sang máy mới thì phải có đường khôi phục an toàn hoặc loại trừ ciphertext đó khỏi backup.

### 8.4. Dấu hiệu cài đặt mới và “keychain item cũ”

Một mẫu thiết kế có thể dùng **installation marker không nhạy cảm trong app container**, tách khỏi Keychain. Khi một app thực sự được cài mới với container sạch nhưng vẫn gặp item Keychain cũ, auth coordinator có thể yêu cầu xác thực mới hoặc xử lý item theo chính sách. Tuy nhiên:

- Marker có thể được khôi phục từ backup nếu nằm trong vùng được sao lưu.
- Offload/restore hoặc migration có thể giữ dữ liệu khác với uninstall.
- App Group, extension hoặc nhiều app cùng access group có thể dùng chung Keychain items.
- Không thể lấy marker làm bằng chứng bảo mật tuyệt đối rằng một thiết bị chưa từng được dùng.

**Không xóa tất cả Keychain items chỉ vì một marker thiếu** nếu nhiều ứng dụng/extension dùng chung access group. Cần scope xóa chính xác và quy trình phiên đã xác minh, có test trên các kịch bản thực.

### 8.5. Keychain và backend session sau restore

Một trình tự phục hồi hợp lý:

~~~text
Launch -> RESTORING
    -> đọc Keychain item trong scope hiện tại
    -> nếu tạm không đọc được: khóa UI/đợi điều kiện thích hợp
    -> nếu thiếu: yêu cầu đăng nhập (hoặc offline policy phù hợp)
    -> nếu có: kiểm tra expiry/session/refresh theo backend contract
    -> xác minh account/tenant và quyền
    -> mở local data thuộc đúng owner
~~~

**Không dùng Keychain presence = user authenticated.** Điều này đặc biệt nguy hiểm khi người dùng bán/chuyển thiết bị, thay tài khoản hoặc admin thu hồi quyền.

## 9. iOS Core Data/SwiftData/SQLite và tính nhất quán khi khôi phục

### 9.1. Database có thể mở nhưng dữ liệu nghiệp vụ chưa hợp lệ

Sau restore, một Core Data/SwiftData store có thể vẫn tồn tại trên disk, nhưng các thông tin sau có thể đã sai:

- User/tenant hiện hành khác với lúc tạo bản sao.
- Object IDs/URI references hoặc file paths không thể resolve.
- Tệp ảnh/attachment nằm ngoài store đã biến mất.
- Migration model không chạy được từ phiên bản cũ.
- Quyền server đối với một biên bản đã bị thu hồi.
- Một hàng đợi sync cũ đã được xử lý trên thiết bị cũ nhưng local snapshot chưa biết.

**Đọc được bản ghi không có nghĩa được phép hiển thị hoặc gửi lại.** Repository phải kiểm tra đúng account/tenant, migration, file integrity và sync protocol.

### 9.2. Core Data và store-associated files

Core Data dựa trên persistent store có thể đi kèm SQLite database và các file hỗ trợ tùy cấu hình. Không tự động copy ngẫu nhiên một file **.sqlite** lúc store đang được sử dụng rồi tuyên bố tạo được backup nhất quán. Với export/backup do app tự quản lý, dùng **API persistent store migration/backup/snapshot được hỗ trợ** theo mô hình store và phiên bản framework.

Khi restore store:

1. Kiểm tra **model/schema version** và migration plan.
2. Phân vùng account/tenant trước khi query UI.
3. Kiểm tra external binary storage/attachment directories.
4. Reconcile sync tokens/metadata với backend.
5. Chỉ chuyển app sang **READY** sau khi các bất biến tối thiểu đạt hoặc có chế độ **DEGRADED/RECOVERY_REQUIRED** được xử lý rõ.

### 9.3. SwiftData và ModelContext

SwiftData dùng các model/context với quy tắc persistence/concurrency riêng. Một model object được restore chưa chắc an toàn để truyền qua mọi task/actor hay tồn tại như identity cùng lúc giữa các context. Nên:

- Gắn **business ID ổn định và tenant/account owner**, không dựa vào địa chỉ object memory.
- Tách **snapshot Sendable/DTO** khi dữ liệu đi qua actor/async boundary.
- Thực thi migration theo công cụ/framework của phiên bản dự án.
- Đặt background reconciliation trong repository/model actor thích hợp.

Không cho một iOS background URLSession callback ghi vào view/controller đã bị hủy chỉ vì store đã được restore. Worker phải cập nhật repository/outbox, UI hiện tại observe snapshot phù hợp.

### 9.4. Relative path và file coordination

Một tệp ảnh nằm trong:

~~~text
<app container>/Library/Application Support/Reports/R-101/P-01.jpg
~~~

Sau restore, **app container root có thể khác**. Thay vì lưu nguyên absolute path, lưu:

~~~text
relativePath = Reports/R-101/P-01.jpg
ownerScope = account-A/tenant-T1
contentVersion = 7
~~~

Khi mở, resolve dưới container root hiện tại, **kiểm tra path traversal/chuẩn hóa path**, đối chiếu quyền và file integrity. Với Files/iCloud provider URL, cần xử lý **security-scoped access, bookmark resolution, stale bookmark và việc người dùng di chuyển/xóa tài liệu** theo API; một absolute path trong sandbox không giải quyết các trường hợp provider.

### 9.5. Tệp ở iCloud Drive và quyền ngoài app

Nếu người dùng xuất R-101 dưới dạng PDF vào iCloud Drive, bản PDF đó có thể tiếp tục tồn tại sau khi gỡ app. Khi admin thu hồi quyền trong FieldNotes, ứng dụng **không thể tự đảm bảo xóa hết các bản đã được người dùng đưa ra ngoài**. Tương tự, khi user chọn lại tài liệu qua document picker, app vẫn cần xác minh nó có phù hợp để nhập vào report hiện tại hay không.

Không sử dụng tài liệu do người dùng xuất như một backup nội bộ **bí mật không ai khác đọc được** nếu quyền chia sẻ Files/iCloud Drive không được thiết kế theo mục đích.

## 10. Gỡ ứng dụng, xóa dữ liệu và xóa tài khoản: ba ranh giới khác nhau

### 10.1. Một bảng giúp tránh hứa sai với người dùng

| Thao tác | Dữ liệu app-private | Tệp xuất/MediaStore/Photos/iCloud Drive | Server/backend | Bản backup đã tạo |
| --- | --- | --- | --- | --- |
| **Uninstall/Delete App** | Thường bị xóa theo app container (trừ các cơ chế offload/archive/managed khác). | Có thể còn vì thuộc người dùng/provider. | Không tự xóa. | Không nhất thiết biến mất ngay; phụ thuộc dịch vụ và retention. |
| **Clear app data** (Android) | Xóa nhiều dữ liệu app-scoped, reset app theo OS. | Không mặc nhiên xóa mọi bản tệp dùng chung. | Không tự xóa. | Không chứng minh các bản backup đã bị xóa. |
| **Offload App** (iOS) | Cơ chế có thể giữ documents/data trong khi gỡ phần app, theo hành vi OS. | Vẫn thuộc owner tương ứng. | Không tự xóa. | Không được suy ra tự động. |
| **Logout** | Ứng dụng cần xóa/khóa credential và local data theo policy. | Tệp từng xuất có thể còn. | Account thường vẫn tồn tại. | Backup và vendor telemetry có thể còn. |
| **Xóa tài khoản qua sản phẩm** | Có thể cần xóa/khóa cache/token trên thiết bị. | Bản xuất ngoài app có thể không kiểm soát được. | Xử lý yêu cầu xóa/retention theo hợp đồng và luật áp dụng. | Cần xem chính sách backup/khôi phục, không hứa xóa ngay mọi bản sao. |
| **Factory reset/đổi thiết bị** | Phụ thuộc backup/transfer. | Cloud/shared provider có vòng đời riêng. | Dữ liệu đã sync còn theo policy. | Có thể dùng để restore nếu còn bản hợp lệ. |

**Từ “xóa” phải gắn phạm vi.** “Xóa khỏi thiết bị”, “gỡ ứng dụng”, “xóa bản sao server”, “xóa tài khoản” và “xóa khỏi backup/vendor” là những cam kết khác nhau. Tài liệu UX/điều khoản phải diễn đạt theo đúng hành động sản phẩm thực sự thực hiện.

### 10.2. Android uninstall khác archive và dữ liệu của người dùng

Một người dùng có thể gỡ FieldNotes, sau đó cài lại:

1. **App-private DB** ban đầu có thể không còn.
2. OS hoặc dịch vụ backup có thể khôi phục một phần dữ liệu đã được sao lưu trước đó, nếu đủ điều kiện.
3. **Ảnh/PDF đã xuất ra Shared Media/SAF** vẫn có thể nằm ở nơi khác.
4. **Server report** đã được xác nhận đồng bộ vẫn tồn tại nếu retention/account policy cho phép.
5. **Auth session** từ backup/cũ không chắc còn hợp lệ; phải xác minh lại.

Nếu dùng **Android App Archiving** ở phiên bản hỗ trợ, trải nghiệm tái cài có thể giữ dữ liệu app thay vì reset giống uninstall truyền thống; không dùng một thao tác archive để kiểm tra điều kiện uninstall sạch.

### 10.3. iOS Delete App khác Offload App

Trên iOS, **Offload App** thường nhằm giải phóng phần ứng dụng nhưng giữ documents/data để dùng lại khi tải ứng dụng; **Delete App** xóa ứng dụng và dữ liệu app container liên quan theo hành vi OS. Cả hai không đồng nghĩa “xóa mọi bản sao ở iCloud Drive, Photos, Keychain, backend”.

Nếu FieldNotes hiển thị một thông điệp cảnh báo khi gỡ app, không thể giả định ứng dụng sẽ **được chạy một callback tại thời điểm uninstall** để tải lên bản nháp cuối hoặc revoke token. Hệ điều hành không cung cấp một hook đáng tin “sắp bị uninstall, hãy sync 100 MB ảnh trước” cho app.

### 10.4. Không có “onUninstall callback” đáng tin để dọn server

Không nên:

~~~text
When user uninstalls app:
    automatically call server.deleteAccount()
    upload all pending drafts()
    revoke all sessions()
~~~

Đây không phải cơ chế bảo đảm thực thi khi app bị gỡ. Muốn người dùng chủ động xóa dữ liệu hoặc account, cần **luồng trong app/backend** có xác nhận, auth, audit/retention và xử lý lỗi mạng. Session có thể cần timeout/revocation theo chính sách ở server ngay cả khi app không gửi logout.

Nếu muốn người dùng bảo vệ dữ liệu trước khi đổi máy, hãy cung cấp **trạng thái đồng bộ rõ ràng và thao tác xuất/backup có kiểm chứng**, chứ không dựa vào sự kiện uninstall.

### 10.5. Xóa dữ liệu theo yêu cầu và quyền của các bản sao

Một yêu cầu xóa tài khoản có thể ảnh hưởng:

- Bảng dữ liệu nghiệp vụ, ảnh và file trên backend.
- Index/search cache, CDN, queues và logs/analytics của nhà cung cấp.
- Dữ liệu cục bộ trên các thiết bị còn đăng nhập.
- Bản backup nằm trong kỳ lưu trữ theo chính sách.
- Tài liệu đã được user chia sẻ hoặc xuất ra bên ngoài phạm vi app.

Cần mô tả **tập dữ liệu, hạn xử lý, ngoại lệ lưu giữ bắt buộc và các bản sao không do app kiểm soát** theo quy định hiện hành và hợp đồng sản phẩm. **Không hứa “xóa vĩnh viễn khỏi mọi ổ đĩa trong một giây”** nếu backup retention hoặc bên nhận tệp còn dữ liệu.

### 10.6. Flash storage và “secure erase”

Do wear leveling, snapshots, cơ chế mã hóa phần cứng và cách hệ thống quản lý block storage, việc ghi đè tệp bằng số 0 vài lần **không bảo đảm xóa vật lý mọi bản sao**. Với dữ liệu mã hóa, **crypto-erasure** (hủy khóa giải mã thích hợp) có thể là một thành phần bảo vệ, nhưng vẫn phụ thuộc thiết kế key hierarchy, backup và threat model.

Nếu sản phẩm cần mức bảo đảm xóa đặc biệt, phải có kiến trúc/đánh giá bảo mật đúng, không tự thêm hàm “overwrite then delete” vào app và tuyên bố đã xóa an toàn.

## 11. Thiết kế quy trình khôi phục an toàn

### 11.1. Khôi phục không chỉ là “đã đọc được file”

Khi app phát hiện dữ liệu lưu trữ hiện có sau cài đặt/restore, trình tự có thể là:

~~~mermaid
flowchart TD
    START["App startup / data restored"] --> OPEN["Mở app data ở chế độ bảo vệ"]
    OPEN --> FORMAT{"Format/schema hợp lệ?"}
    FORMAT -->|Không| RECOVERY["RECOVERY_REQUIRED / migration có kiểm soát"]
    FORMAT -->|Có| KEY{"Khóa giải mã sẵn sàng?"}
    KEY -->|Không/tạm thời| LOCKED["LOCKED / WAIT_FOR_UNLOCK"]
    KEY -->|Mất vĩnh viễn| KEYFAIL["KEY_RECOVERY_REQUIRED"]
    KEY -->|Có| SCOPE["Kiểm tra owner/account/tenant"]
    SCOPE --> SESSION{"Session/authorization hợp lệ?"}
    SESSION -->|Không| REAUTH["REAUTH_REQUIRED / offline policy"]
    SESSION -->|Có| FILES["Kiểm tra ảnh/attachments và DB"]
    FILES --> VALID{"Dữ liệu nhất quán?"}
    VALID -->|Không| RECON["Reconcile hoặc báo thiếu dữ liệu"]
    VALID -->|Có| OUTBOX["Reconcile outbox với server"]
    RECON --> OUTBOX
    OUTBOX --> READY["READY hoặc DEGRADED với trạng thái rõ"]
~~~

**Thứ tự có thể khác tùy kiến trúc**, nhưng không được bỏ qua các kiểm tra quan trọng. Một cơ sở dữ liệu do user A tạo nên không tự được hiển thị cho B chỉ vì cả hai dùng cùng điện thoại sau restore.

### 11.2. Phát hiện ba kiểu trạng thái quan trọng

| Tình trạng | Cách ứng dụng cần phản ứng |
| --- | --- |
| **Không có data** | Tạo kho mới hoặc tải lại từ backend sau xác thực; không báo restore thành công. |
| **Data tồn tại và hợp lệ** | Xác minh phiên/quyền, mở dữ liệu đúng scope, đối soát version. |
| **Data không thể đọc hoặc thiếu thành phần** | Không crash hoặc xóa mù; hiển thị RecoveryRequired/Degraded, ghi error category an toàn. |

Nếu người dùng có report R-101 với ảnh P-01 chưa được sync, và restore chỉ có row report mà không có P-01, trạng thái hợp lý có thể là:

~~~text
R-101: Restored metadata
P-01: MISSING_LOCAL_ATTACHMENT
Sync: BLOCKED_PENDING_RECOVERY
User notice: Một ảnh chưa được khôi phục. Không thể xác nhận hoàn tất.
~~~

**Không tự đánh dấu R-101 = SYNCED** để UI “xanh” hoặc xóa row ảnh thiếu rồi giả vờ nội dung ban đầu vốn không có ảnh.

### 11.3. Restore manifest và kiểm tra toàn vẹn

Một manifest khái niệm có thể chứa:

~~~json
{
  "formatVersion": 3,
  "ownerScope": "account-A/tenant-T1",
  "reports": [
    {
      "localId": "local-R101",
      "revision": 7,
      "attachmentIds": ["P-01", "P-02"],
      "syncState": "QUEUED"
    }
  ]
}
~~~

**Đây là metadata giả**; đối với dữ liệu nhạy cảm, manifest cũng phải được bảo vệ phù hợp và không để raw accountId hoặc báo cáo khách hàng trong log. Nó giúp **biết cần kiểm tra gì**, không tự xác nhận rằng nội dung chưa bị sửa. Nếu cần integrity, dùng **content hash/MAC/signature theo threat model** và bảo vệ khóa xác minh thích hợp.

### 11.4. Integrity khác authentication

Hash của một file có thể phát hiện file không khớp snapshot đã lưu, nhưng nếu kẻ tấn công có thể sửa cả file lẫn hash thì hash đơn thuần **không chứng minh nguồn gốc**. Với mô hình đe dọa cao hơn, cần MAC/chữ ký và quản lý khóa đúng. Dù file integrity đúng, **backend permission** vẫn phải kiểm tra khi mở dữ liệu tài khoản bảo vệ.

### 11.5. “Restore hoàn tất” cần một định nghĩa đo được

Ví dụ sản phẩm có thể định nghĩa:

~~~text
RestoreResult:
  storageOpened: true
  schemaMigrated: true
  sessionVerified: true
  ownerScopeVerified: true
  recordsRestored: 42
  requiredAttachmentsAvailable: 41/42
  pendingSyncEventsReconciled: 3/4
  overallStatus: PARTIAL_RECOVERY
~~~

Khi một ảnh bắt buộc thiếu, **overallStatus không phải COMPLETE** theo tiêu chí này. Không hiển thị chính xác ID/tên report/ảnh của A trên màn hình của B để giải thích lỗi; thông báo và diagnostic event phải theo quyền.

### 11.6. Không “khôi phục” bằng cách overwrite server tùy tiện

Nếu app mở một database từ backup ba ngày trước và thấy report R-101 ở revision 3, trong khi server đã có revision 5, việc upload revision 3 như bản mới có thể **ghi đè mất revision 5**. Repository cần:

1. Nhận diện **bản local/backup có thể stale**.
2. So server revision/ETag hoặc đồng bộ event history.
3. Dùng **optimistic concurrency** khi ghi.
4. Giữ bản local có ý nghĩa như một draft/conflict cần merge, thay vì auto overwrite.
5. Không giả định timestamp thiết bị là nguồn xác định bản mới hơn trong mọi tình huống.

### 11.7. Khôi phục giữa hai phiên tài khoản

Sau restore, có thể còn cache A/T1, nhưng auth coordinator yêu cầu người dùng đăng nhập B/T2. Ứng dụng phải **khóa dữ liệu A**, không đổi owner của cache để hiển thị B. Nếu hỗ trợ nhiều tài khoản, có thể giữ các phân vùng được mã hóa riêng và chỉ mở khi account tương ứng được xác minh theo chính sách.

**Đổi account không phải migration ownership của biên bản.** Nếu sản phẩm có chức năng chuyển report từ A sang B, đó là nghiệp vụ chuyển quyền được backend cho phép, không được thực hiện bằng cách sửa cột accountId trong restored database.

## 12. Outbox và đồng bộ ngoại tuyến sau restore

### 12.1. Vấn đề “bản backup cũ, server đã mới”

Giả sử:

~~~text
t0: R-101 revision 7, E-7=QUEUED; backup chứa E-7.
t1: Thiết bị cũ gửi E-7; server commit revision 7.
t2: Thiết bị cũ nhận ACK, xóa/đánh dấu E-7 đã xong.
t3: Người dùng chuyển máy; restore từ backup ở t0.
t4: Thiết bị mới nhìn thấy E-7=QUEUED lần nữa.
~~~

Nếu app gửi lại E-7 với **requestId mới** mà server không có idempotency, có thể tạo **hiệu ứng trùng**. Nếu app thấy E-7 rồi xóa ngay mà không kiểm tra server, cũng có thể làm mất một thao tác chưa từng được gửi.

Thiết kế an toàn: outbox event có **idempotency key ổn định, owner account/tenant, revision**, server xử lý idempotent và có **API xác nhận trạng thái** trong phạm vi được xác thực. Khi restore, worker phải **reconcile với server** trước hoặc trong retry theo hợp đồng.

### 12.2. Ba danh tính khác nhau

| Định danh | Vai trò | Có thay đổi sau restore không? |
| --- | --- | --- |
| **localReportId** | Định danh report trong repository. | Cần giữ nhất quán hoặc có bảng mapping đã kiểm soát. |
| **idempotency key** | Nhận diện cùng một ý định ghi từ nhiều attempt. | **Không tạo mới khi retry cùng ý định**, kể cả sau restore. |
| **network attempt ID** | Dùng chẩn đoán một lần thử mạng. | Có thể khác ở mỗi attempt; không dùng làm business idempotency. |

Không đưa email hoặc thông tin người dùng vào các ID logging; có thể dùng ID ngẫu nhiên không mang PII, map vào DB có quyền bảo vệ.

### 12.3. Một state machine cho outbox sau restore

~~~mermaid
stateDiagram-v2
    [*] --> RestoredPending
    RestoredPending --> AuthRequired: Chưa có session đúng owner
    RestoredPending --> Reconciling: Session và policy hợp lệ
    Reconciling --> Acked: Server xác nhận event đã xử lý
    Reconciling --> Conflict: Server version mới hoặc quyền đổi
    Reconciling --> Queued: Event chưa xử lý, vẫn hợp lệ
    Queued --> InFlight: Scheduler được phép thực hiện
    InFlight --> Acked: ACK đúng revision
    InFlight --> RetryWait: Timeout/transient failure
    InFlight --> AuthRequired: Session không hợp lệ
    InFlight --> AccessRevoked: 403 / quyền bị thu hồi
    RetryWait --> Reconciling: Retry/revalidate
~~~

**WorkManager/BGTaskScheduler không phải nguồn sự thật** của state này; chúng chỉ tạo cơ hội thực thi. Dữ liệu nghiệp vụ phải được commit và đối chiếu trong repository.

### 12.4. Worker có thể khởi động sau khi tài khoản đã đổi

Nếu outbox E-7 thuộc A/T1 được restore nhưng người dùng đăng nhập B/T2:

- **Không dùng access token B để gửi E-7**.
- Đặt event **AUTH_REQUIRED** hoặc khóa trong partition A theo policy.
- Không hiển thị thumbnail/ghi chú A trong màn hình B.
- Khi A đăng nhập lại, revalidate quyền của A với R-101 trước khi gửi.
- Nếu A đã bị thu hồi quyền, xử lý bản nháp theo chính sách (không retry 403 vô hạn).

### 12.5. Từ server ACK tới trạng thái local

Một ACK của revision 7 không chứng minh revision 8 đã đồng bộ nếu người dùng đã sửa thêm sau khi backup. Mẫu conditional update:

~~~sql
UPDATE reports
SET sync_state = 'SYNCED', synced_revision = :ack_revision
WHERE local_id = :local_id
  AND revision = :ack_revision
  AND account_id = :account_id
  AND tenant_id = :tenant_id;
~~~

Đây là **mẫu SQL khái niệm**, cần điều chỉnh schema/transaction thực, điều kiện outbox event và optimistic locking. Nếu số row cập nhật là **0**, không được tự coi là thành công; có thể record đã đổi revision/account hoặc không tồn tại.

### 12.6. Khôi phục server khi local đã mất hết

Nếu user gỡ app và local backup không có, nhưng server đã nhận các report SYNCED:

1. User đăng nhập và backend xác nhận quyền.
2. Repository tải danh sách report theo account/tenant được phép.
3. Ảnh/download theo quyền riêng, cache lại có kiểm soát.
4. Dữ liệu local-only chưa từng sync **không thể tự tạo lại** nếu không tồn tại một bản backup/export hợp lệ.
5. UI không được thông báo “khôi phục đầy đủ mọi biên bản” nếu vẫn có nháp ngoài server đã mất.

**Phân biệt server data recovery và OS backup restoration** khi mô tả trải nghiệm cho người dùng; hai đường có bảo đảm và giới hạn riêng.

## 13. Chọn chiến lược backup/restore theo yêu cầu sản phẩm

### 13.1. Đừng chọn dựa trên “bật Auto Backup cho tiện”

Trước khi chọn kỹ thuật, cần trả lời:

1. **Recovery objective:** người dùng cần phục hồi những gì, sau sự kiện nào (hỏng máy, mất máy, reinstall, đổi máy)?
2. **Recovery point objective (RPO):** có thể chấp nhận mất bao nhiêu thay đổi gần nhất?
3. **Recovery time objective (RTO):** cần dùng lại trong thời gian nào sau khi đăng nhập/restore?
4. **Data sensitivity:** dữ liệu có được chuyển qua cloud backup cá nhân hoặc backup máy tính không?
5. **Key portability:** phải giữ bí mật gắn thiết bị hay cần phục hồi trên thiết bị mới?
6. **Offline requirements:** có thể giữ bản nháp nhiều ngày không có mạng không?
7. **Ownership:** dữ liệu thuộc người dùng, doanh nghiệp hay một tenant có retention riêng?
8. **Verification:** ứng dụng có thể xác nhận thành công của giải pháp đã chọn hay không?

**RPO/RTO là mục tiêu sản phẩm**, không tự xuất hiện khi gọi API backup. Nếu OS backup chỉ chạy khi điều kiện phù hợp, không thể cam kết RPO 0 cho nháp local-only mà không có cơ chế đồng bộ/backup được quản lý thêm.

### 13.2. Ma trận lựa chọn

| Phương án | Lợi thế | Hạn chế cần nêu |
| --- | --- | --- |
| **OS backup/restore mặc định** | Tận dụng quy trình OS, ít code nghiệp vụ riêng. | Không điều khiển điểm backup, có giới hạn và khác biệt OS; key/session portability. |
| **Backend sync làm nguồn dữ liệu chính** | Dễ tải lại trên máy mới sau auth, có version/audit. | Phụ thuộc mạng, server, quyền và khả năng xử lý offline drafts. |
| **App-managed encrypted backup** | Chủ động chọn dữ liệu và định dạng; có thể phục hồi dữ liệu local-only. | Tăng công sức key management, migration, integrity, privacy và UX. |
| **Export thủ công qua Files/SAF** | Người dùng chủ động sở hữu bản xuất, có thể dùng không phụ thuộc server. | Dễ bỏ quên, có thể lộ dữ liệu hoặc mất mật khẩu giải mã; không tự động. |
| **Không cho backup một số dữ liệu** | Bảo vệ thông tin gắn thiết bị, giảm phạm vi dữ liệu. | Có thể mất bản nháp, phải có cảnh báo/đường thay thế. |
| **Kết hợp phân tầng** | Dữ liệu đã sync tải lại; draft chưa sync có chiến lược riêng; secret không transfer. | Cần reconciliation và kiểm thử nhiều tình huống phức tạp. |

Với FieldNotes, một phương án **có thể** là: biên bản đã đồng bộ dùng backend làm nguồn chuẩn; tệp ảnh chưa upload được bảo vệ như dữ liệu giá trị cao; cache/thumbnails không backup; credential phải reauthenticate khi cần; các bản xuất PDF thuộc tài liệu người dùng. Đó chỉ là **ví dụ thiết kế**, không phải giải pháp mặc định cho mọi tổ chức.

### 13.3. Quyết định ở cấp bản ghi, không chỉ thư mục

Một thư mục **reports/** có thể chứa cả:

- R-101 đã SYNCED và tải lại được.
- R-102 chưa SYNCED và là bản duy nhất.
- Attachment tạm đang chụp.
- JSON debug không nên backup.

Nếu quyết định backup chỉ bằng include/exclude cả thư mục, có thể **đánh đồng dữ liệu có rủi ro mất khác nhau**. Một thiết kế tốt đặt **dữ liệu có chính sách khác nhau vào các location/schema rõ ràng** hoặc dùng app-managed backup manifest để chọn đúng bản ghi.

Không xóa ảnh local chưa sync chỉ để tiết kiệm dung lượng backup nếu chưa xác nhận server nhận ảnh hoặc có bản dự phòng hợp lệ.

### 13.4. Mã hóa và khôi phục phải cùng một thiết kế

Sơ đồ key hierarchy có thể là:

~~~text
User/Organization recovery credential hoặc backend-managed recovery flow
            |
            v
Encrypted/wrapped data key (chỉ theo chính sách được phép)
            |
            v
Ciphertext backup / dữ liệu offline

Device-local protection:
Android Keystore hoặc iOS Keychain/Data Protection
            |
            v
Khả năng mở data key ở đúng thiết bị / đúng phiên
~~~

Không đưa recovery key plaintext vào backup cạnh ciphertext. Nếu dùng passphrase của người dùng, cần chính sách entropy, chống brute-force, KDF/parameter maintenance và UX khi quên passphrase. Nếu dùng server-assisted recovery, backend trở thành một phần của threat model và quyền cấp key.

### 13.5. Khả năng tương thích ngược của backup

Một bản backup có thể được tạo bằng app version 1.0, rồi khôi phục vào 2.3:

- SQLite/Core Data schema có thể đã thay đổi.
- JSON/protobuf format có trường mới hoặc cũ.
- Tệp ảnh có thể dùng encoding hoặc thư mục khác.
- Key wrapping algorithm/version có thể thay đổi.
- Account/tenant model có thể đã được bổ sung sau bản backup.

Hãy lưu **formatVersion**, có migration plan, và test **restore từ một số phiên bản được hỗ trợ**. Không hứa có thể đọc mọi bản backup tồn tại từ trước khi ứng dụng ra đời; phải công bố **compatibility window** phù hợp.

### 13.6. Khôi phục từ một bản backup bị chỉnh sửa

Không mặc định backup app-managed do người dùng chọn là đáng tin: người dùng hoặc phần mềm khác có thể sửa **manifest, path, schema version, file size hoặc nội dung tệp**. Khi import:

- Giới hạn số file, dung lượng và độ sâu thư mục.
- Chống path traversal, file name conflicts, zip bombs và dữ liệu không mong đợi.
- Kiểm tra format/size/hash/integrity và schema.
- Không thực thi code/config từ bản backup như một script tin cậy.
- Không cho một manifest tự khai “account=B” biến dữ liệu A thành được phép với B.
- Chỉ giải mã/đưa vào repository theo security model và quyền đã xác minh.

**Backup import là ranh giới nhập dữ liệu ngoài**, cần kiểm thử lỗi và validate tương tự file upload/JSON API.

## 14. Quyền riêng tư và vòng đời bản sao

### 14.1. Backup có thể chứa dữ liệu chưa từng gửi lên backend

Đây là điểm quan trọng của ứng dụng offline-first. Người dùng có thể từ chối upload ảnh tới máy chủ cho đến khi bấm Đồng bộ, nhưng **OS backup có thể tạo một bản sao của dữ liệu app-private đủ điều kiện trước đó**. Vì vậy, “không lưu trên server FieldNotes” không đồng nghĩa “không có bản sao cloud/device nào”.

Nếu app lưu dữ liệu nhạy cảm, cần đánh giá **OS backup eligibility, lựa chọn người dùng, tổ chức quản lý, mã hóa và đường transfer**. Thông báo quyền riêng tư phải khớp với hành vi thực tế; không dùng câu chung “mọi dữ liệu chỉ ở trên điện thoại” khi app đã cho phép cloud backup những file chứa ảnh.

### 14.2. Ai có thể xem bản backup?

Các quyền truy cập khác nhau:

| Bản sao | Những bên có thể liên quan | Câu hỏi quản trị |
| --- | --- | --- |
| **OS cloud backup** | Người dùng, nền tảng cung cấp và cơ chế quản lý tài khoản/thiết bị. | Dữ liệu nào đủ điều kiện, có mã hóa/khóa/giới hạn sao lưu thế nào? |
| **Encrypted computer backup** | Người giữ bản backup và mật khẩu/khóa phù hợp. | Đã chọn mã hóa? File có thể được copy/share ra đâu? |
| **iCloud Drive/SAF export** | Người dùng và provider/ứng dụng được cấp quyền. | Quyền chia sẻ, retention và khả năng thu hồi bản xuất? |
| **Backend sản phẩm** | Dịch vụ/nhân sự theo RBAC/audit. | Retention, deletion, tenant isolation và authorization? |
| **Crash/diagnostic log** | Nhà cung cấp telemetry và đội hỗ trợ. | Có raw token/ảnh/PII không, có TTL và quyền truy cập không? |

Không nên đánh giá sao lưu chỉ theo khía cạnh **“có phục hồi được không?”**; cần hỏi thêm **“ai có thể giữ và đọc bản sao?”**.

### 14.3. Dữ liệu doanh nghiệp và MDM

Thiết bị trong môi trường doanh nghiệp có thể được quản lý theo work profile, managed apps, managed open-in, backup restrictions và remote wipe policy:

- Một chính sách có thể cấm đưa tài liệu doanh nghiệp vào backup cloud cá nhân.
- Một tài khoản/tenant có thể yêu cầu dữ liệu offline phải được mã hóa và hết hạn sau một khoảng thời gian.
- Ứng dụng có thể cần **remote wipe/lock** khi user mất quyền hoặc mất thiết bị.
- Bản sao đã xuất ra ngoài container/app hoặc nằm trên máy đang offline có thể không chịu tác động tức thì.

**Không tự suy rằng một MDM policy đã bảo vệ mọi dữ liệu**; phải test trên thiết bị/profiles thực tế được quản lý.

### 14.4. Xóa tài khoản không luôn xóa tức thì mọi backup

Vì backup có thời hạn giữ, bản sao có thể còn cho tới kỳ hết hạn/rotation/erasure theo chính sách. Sản phẩm cần có **quy trình deletion** cho live data, cache, vendor và backup, cùng ngoại lệ retention cần thiết. Mức bảo đảm phụ thuộc yêu cầu pháp lý/khu vực và hợp đồng dịch vụ; bài học không áp đặt một thời hạn pháp lý cố định.

Tránh mô tả “xóa khỏi mọi bản backup của thế giới” nếu người dùng đã xuất file ra hệ thống bên ngoài hoặc có một bản sao do họ tự sở hữu.

### 14.5. Backup chứa secret là rủi ro quyền truy cập

Các giá trị như **refresh token, password, private key, access token, signed URL, recovery phrase** không nên nằm trong file backup app-managed ở dạng plaintext. Kể cả một bản backup được mã hóa ở cấp hệ điều hành, ứng dụng vẫn cần thiết kế:

- Phân biệt secret **device-bound** và secret **portable** theo purpose.
- Cân nhắc token rotation/revocation khi chuyển thiết bị.
- Không dùng backup file như cách “đăng nhập tự động mọi nơi” nếu backend không cho phép.
- Không log mật khẩu giải mã backup hoặc recovery key trong crash/analytics.
- Xử lý Keychain/Keystore item có thể không phục hồi theo đúng chính sách.

### 14.6. Giao diện phải nói rõ sự khác nhau giữa “đã lưu” và “đã bảo vệ”

Gợi ý mô hình trạng thái trong FieldNotes:

| Trạng thái | Ý nghĩa người dùng |
| --- | --- |
| **Đã lưu trên thiết bị** | Đã commit local; có thể mất nếu thiết bị hỏng/gỡ app mà không có bản sao khác. |
| **Đang chờ đồng bộ** | Chưa có xác nhận từ server. |
| **Đã đồng bộ** | Backend đã ACK đúng revision và attachment bắt buộc theo contract. |
| **Đã xuất bản sao** | Người dùng đã tạo tệp export ở vị trí do họ chọn; phải tự bảo vệ tệp/khóa. |
| **Khôi phục một phần** | Có dữ liệu được đọc lại nhưng còn tệp/khóa/permission cần xử lý. |
| **Cần xác thực lại** | Session cũ không thể được dùng sau restore; không đồng nghĩa DB bị mất. |

Không tạo một cờ chung **isSaved=true** cho cả local commit, cloud backup, server sync và export. Điều này khiến UI dễ đưa ra lời hứa sai cho người chuẩn bị đổi máy.

## 15. Kiểm thử Android: backup, chuyển máy, gỡ app và khôi phục

### 15.1. Vì sao unit test không đủ?

Một unit test có thể chứng minh rule parser, recovery state machine hoặc DAO xử lý dữ liệu thiếu đúng, nhưng **không chứng minh** Android OS thực sự đưa những file nào vào backup trên thiết bị cụ thể. Cần kiểm tra ít nhất:

- **Cấu hình manifest/rules trong build thật** (đặc biệt release variant).
- **Cloud backup** theo điều kiện thiết bị/tài khoản hỗ trợ.
- **Device-to-device transfer** theo đường và phiên bản OS đích.
- **App uninstall/reinstall** với/không có bản backup phù hợp.
- **Restore sang thiết bị khác** với khóa Keystore không portable.
- **OS process death**, không nhầm với uninstall hoặc clear data.

Với các ca không thể chạy do thiếu tài khoản/thiết bị/MDM, ghi **NOT RUN** chứ không suy luận từ việc XML hợp lệ.

### 15.2. Tạo fixture có cả dữ liệu giá trị cao và cache

Ví dụ dữ liệu thử:

~~~text
Account: A / tenant T1 (tài khoản giả)
Report: R-101 revision=7, status=QUEUED
Photo P-01: app-private file, chưa sync
Photo P-02: đã sync, có thể tải lại
Thumbnail: cacheDir, có thể tạo lại
Token: chuỗi test, được lưu bằng protected store
Keystore key: device-local (theo thiết kế test)
Outbox E-7: requestId ổn định, chưa ACK
Export PDF: shared Downloads, do user chọn
Installation marker: noBackupFilesDir
~~~

Ghi rõ **file nào phải còn**, **file nào được phép mất**, **secret nào không được chuyển**, và **user/session nào có quyền đọc** sau restore. Không dùng ảnh, token hoặc account thật.

### 15.3. Các loại kiểm thử Android riêng biệt

| Kịch bản | Cách tổ chức kiểm thử | Điều cần quan sát |
| --- | --- | --- |
| **Backup rules unit/config review** | Kiểm tra resources/manifest sau build. | Correct target SDK, include/exclude domains, variants; không có secret file ngoài policy. |
| **Cloud backup/restore** | Sử dụng thiết bị/emulator và tài khoản test đủ điều kiện, theo tài liệu Android cho phiên bản. | Dữ liệu được khôi phục thực, file nào còn/mất, tính đầy đủ. |
| **Device-to-device transfer** | Chuyển từ máy test A sang máy test B theo tính năng được hỗ trợ. | Keystore không portable, file ảnh, DB và account scope. |
| **Uninstall/reinstall không restore** | Gỡ app trong điều kiện test có kiểm soát rồi cài lại sạch. | App-private dữ liệu cũ không tự hiện; shared exports/server còn theo owner. |
| **Reinstall có restore** | Chọn đường restore hỗ trợ, quan sát quá trình. | Không mở token stale; migration/reconciliation hoạt động. |
| **Clear app storage/cache** | Thao tác Settings tương ứng trên máy test. | Khác biệt cache, DB, token và dữ liệu shared. |
| **Process death** | Kết thúc process theo test harness rồi cold start. | Không mất dữ liệu đã commit; worker/restore state hợp lệ. |
| **Profile/managed policy** | Device/work profile test theo yêu cầu. | Rule/backup restrictions/remote wipe đúng policy. |

**Không dùng mỗi thao tác kill process để thử backup**; process death vẫn có thể giữ nguyên database/app files. Cũng không dùng “Clear cache” để kết luận uninstall đã xóa nháp.

### 15.4. Đọc manifest và tài liệu Android đúng phiên bản

Một checklist kỹ thuật:

1. App có **minSdk/targetSdk** nào? Có chạy Android 11 và Android 12+ không?
2. File **fullBackupContent** và **dataExtractionRules** nào thực sự được đóng gói trong build?
3. Rules có **cloud-backup** và **device-transfer** theo ý định không?
4. Có folder **noBackupFilesDir** cho dữ liệu không được chuyển không?
5. Phân vùng Room/DataStore/WorkManager/ảnh/file cache có được xét đầy đủ không?
6. **android:allowBackup** đang có giá trị nào và hành vi tương ứng trên đường D2D hỗ trợ là gì?
7. Device/OEM/MDM có giới hạn hoặc cơ chế riêng làm thay đổi hành vi không?
8. Có kiểm thử trên một **restore path thực** hay mới kiểm tra compile?

**Không thay thế kiểm thử bằng suy luận rằng XML được parse tức là backup đúng.** Hệ điều hành có thể không chạy backup trong thời điểm thử hoặc dữ liệu vượt hạn mức.

### 15.5. Trường hợp SQLite/Room đang có writer

Khi backup do app tự triển khai, tạo tình huống:

~~~text
T0: INSERT R-101 + outbox E-7 trong transaction.
T1: Một upload/ảnh đang ghi tệp P-01.
T2: Backup được yêu cầu.
T3: Transaction commit hoặc rollback.
T4: Restore ở thiết bị test khác.
~~~

Điều cần kiểm tra: snapshot có **một trạng thái nhất quán theo contract**, không chứa report metadata trỏ tới ảnh chưa được commit hoặc tệp ảnh thiếu mà UI báo đầy đủ. Nếu thao tác không thể đạt atomic snapshot giữa DB và filesystem, cần **manifest/staging/recovery protocol**, không nói “backup thành công” chỉ vì copy lệnh không báo lỗi.

### 15.6. Keystore migration test

Thử một database/file mã hóa bằng khóa **chỉ tồn tại ở máy A**, restore ciphertext lên máy B. Kỳ vọng:

- App nhận diện **KeyUnavailable/RecoveryRequired**.
- Không tự tạo khóa mới rồi đọc ciphertext cũ như dữ liệu trống và xóa file.
- Không lộ plaintext vào log để “gỡ lỗi”.
- Nếu có recovery key/backup khác theo policy, mở qua cơ chế được phê duyệt và kiểm chứng integrity.
- Nếu không có cơ chế recovery, thông báo rõ dữ liệu đó **không thể khôi phục** và phân biệt với report đã sync có thể tải lại.

### 15.7. Test shared media và URI grants

Lưu PDF vào **Downloads** hoặc ảnh vào **MediaStore** rồi uninstall/reinstall; kiểm tra tệp qua Files/ứng dụng quản lý thích hợp. Với SAF document, test **URI permission còn hoặc mất sau reinstall/restore**, và app có đường xin chọn lại tài liệu. Tránh xóa tệp của người dùng khi cleanup vì nhầm shared media với private cache.

## 16. Kiểm thử iOS: iCloud/computer backup, Keychain và Offload/Delete

### 16.1. Xác định con đường sao lưu trước khi chạy

Các bài thử không thể thay thế nhau:

| Con đường | Điều cần thiết lập | Điều cần ghi vào test report |
| --- | --- | --- |
| **iCloud Backup** | Tài khoản/thiết bị test hỗ trợ backup/restore; dữ liệu giả. | OS, device, backup state/mốc thời gian, tệp/key sau restore. |
| **Computer backup (encrypted)** | Máy thử, lựa chọn backup đã mã hóa và credential test. | Có encrypted backup hay không; thuộc tính Keychain liên quan. |
| **Computer backup (không encrypted)** | Nếu môi trường hỗ trợ và chính sách cho phép. | Giới hạn dữ liệu được đưa vào; không gộp kết quả với bản encrypted. |
| **Offload App** | Thiết bị iOS hỗ trợ, tiến hành offload rồi cài lại. | Docs/Data/container và session behavior sau install. |
| **Delete App rồi reinstall** | Xóa app thực sự, không chỉ offload. | Private files, Keychain items theo thuộc tính, cloud documents, backend. |
| **Backup restore sang thiết bị khác** | Thiết bị B và quy trình hỗ trợ. | Keychain ThisDeviceOnly, container path và tài khoản. |
| **Device lock/background** | Khóa máy khi background task/file access. | File protection/Keychain accessibility và error category. |

**Không dùng một iOS Simulator relaunch để kết luận Keychain/cross-device restore đúng**. Một số tình huống cần thiết bị thật và quy trình backup/restore có kiểm soát.

### 16.2. Dữ liệu thử iOS

~~~text
App Support:
  Core Data/SwiftData/SQLite: R-101, revision=7, QUEUED
  Reports/R-101/P-01.heic: ảnh chưa sync
Caches:
  thumbnails/R-101-preview.jpg: có thể tạo lại
Documents:
  export-draft.pdf: chỉ giữ nếu nằm đúng policy
Keychain:
  device-bound test secret (ThisDeviceOnly)
  session metadata/token giả theo policy
iCloud Drive:
  một bản PDF do user thử tự lưu
Outbox:
  E-7, owner=A/T1, idempotency key ổn định
~~~

Sau mỗi đường restore, cần kiểm tra: DB có mở không, image P-01 còn không, Keychain có đọc được không, session được backend chấp nhận không, bản PDF trong iCloud Drive có còn do người dùng quản lý không, và E-7 có bị gửi trùng không.

### 16.3. Test Keychain sau reinstall

Trên môi trường test:

1. Cài FieldNotes, tạo Keychain item thử với thuộc tính được chọn.
2. Đóng app, uninstall bằng **Delete App**.
3. Reinstall đúng bundle/team/access-group theo kịch bản.
4. Kiểm tra Keychain item có **tồn tại, đọc được hay bị từ chối**; ghi OS/device/method.
5. Dù item còn, xác minh auth coordinator **không tự Active** nếu backend đã revoke session.
6. Thử thêm item **ThisDeviceOnly** khi chuyển sang thiết bị khác; kết quả phải khớp chính sách không portability.

**Kết quả một thiết bị không thành quy luật cho mọi iOS version/backup mode.** Nếu sản phẩm bắt buộc signed-out sau reinstall, thiết kế logic explicit để đạt yêu cầu trong phạm vi bảo đảm nền tảng.

### 16.4. Test protected files lúc máy khóa

Khi ứng dụng cần upload ảnh qua background URLSession:

1. Tạo file với **protection class** mong muốn.
2. Bắt đầu hoặc lập lịch transfer hợp lệ bằng dữ liệu test.
3. Khóa thiết bị, để nền tảng quản lý tiến trình theo quy tắc.
4. Quan sát khi tệp **tạm không đọc được** hoặc transfer chưa được cho chạy.
5. Khi mở khóa, app tiếp tục xử lý theo policy mà không báo file bị xóa.
6. Không làm giảm Data Protection trong release chỉ để test luôn PASS.

Nếu OS hoặc môi trường không hỗ trợ giả lập đầy đủ, ghi NOT RUN thay vì tuyên bố đã thử.

### 16.5. Test Core Data/SwiftData migration sau restore

Tạo data bằng **bản app cũ được hỗ trợ**, backup/restore và khởi động bản mới:

- Migration phải đọc được report và owner scope.
- External attachment P-01 tồn tại hoặc được đánh dấu thiếu có kiểm soát.
- Không tự chạy destructive reset khiến mất draft.
- Xác minh key và session state; không cho xem dữ liệu trước authorization.
- Đối chiếu server revision để tránh ghi đè bản mới hơn.

Một test chỉ khởi tạo **empty store** trên bản mới không chứng minh migration được dữ liệu thực từ backup cũ.

### 16.6. Test Offload và Delete khác nhau

Trên thiết bị thử hỗ trợ:

~~~text
Test A: Offload App -> Reinstall -> observe app data persistence
Test B: Delete App -> Reinstall clean -> observe app data/Keychain
Test C: Delete App -> Restore backup -> observe data selected by backup
~~~

Nếu sản phẩm triển khai nhiều scene/widget/extension, kiểm tra các shared containers và state riêng tương ứng. **Không gọi Offload = Delete App** trong bug report.

### 16.7. iCloud Drive và Photos Library

Tạo một PDF được user lưu qua document picker và một ảnh được lưu vào Photos Library bằng API phù hợp; sau uninstall kiểm tra bản tệp/ảnh **vẫn do user/provider quản lý** theo hành vi của môi trường thử. Nếu app không còn quyền/URI bookmark sau reinstall, người dùng có thể phải cấp quyền hoặc chọn lại.

**Không tự động xóa ảnh trong Photos Library chỉ vì app xóa báo cáo local.** Cần nghiệp vụ/consent riêng cho thao tác ảnh thuộc người dùng.

## 17. Ma trận kiểm thử tổng hợp

Các ca dưới đây là **thiết kế kiểm thử** chứ không phải kết quả đã chạy. Mỗi ca cần có precondition rõ, dữ liệu thử, thiết bị/OS, thao tác, kết quả mong đợi theo chính sách sản phẩm và bằng chứng thực tế. Với các tính năng backup phụ thuộc nền tảng, **NOT RUN** là kết quả trung thực khi chưa có môi trường thích hợp.

### 17.1. Android backup và uninstall

| Mã | Điều kiện/kịch bản | Tiêu chí đạt |
| --- | --- | --- |
| **B01** | Backup rule có include/exclude theo manifest Android 12+. | Build chứa rule dự định, không đưa token/cache ngoài policy. |
| **B02** | Restore cloud backup có R-101 và P-01. | App xác định đầy đủ/thiếu thành phần, không báo “complete” sai. |
| **B03** | Chuyển thiết bị D2D sang máy mới. | Data policy được tôn trọng, không giả định khóa Keystore portable. |
| **B04** | Android Keystore A mã hóa dữ liệu, ciphertext restore sang B. | Lỗi key được nhận diện, không xóa mù hoặc lộ secret. |
| **B05** | Shared Preferences/DataStore có activeTenantId cũ. | Restore không tự cấp quyền; xác minh session/tenant trước UI. |
| **B06** | Thumbnail ở cacheDir bị hệ thống dọn. | Có thể tạo lại, biên bản chưa sync không mất ảnh gốc vì cache. |
| **B07** | Android uninstall/reinstall sạch, không có restore. | App-private data không hiện trái kỳ vọng; backend/shared export theo owner còn riêng. |
| **B08** | Android uninstall/reinstall với restore đủ điều kiện. | Có kiểm tra migration, session, DB/files/outbox và quyền. |
| **B09** | Android Clear cache. | Xóa cache không làm mất draft cần giữ; có khả năng recreate. |
| **B10** | Android Clear storage/data. | Không báo dữ liệu local-only vẫn chắc chắn còn; remote/shared không bị xóa ngoài ý định. |
| **B11** | Android app archiving ở môi trường hỗ trợ. | Không nhầm việc khôi phục app archive với reinstall sạch. |
| **B12** | Room DB có WAL/writer lúc app-managed backup. | Snapshot nhất quán theo protocol; không lệch DB/ảnh. |
| **B13** | SAF URI được cấp trên máy A nhưng restore sang B. | Truy cập lỗi được xử lý, có đường relink/reselect. |
| **B14** | Tài liệu PDF ở Downloads/MediaStore trước uninstall. | App không giả định PDF tự bị xóa hoặc tự xóa tệp người dùng. |
| **B15** | Android work profile/MDM hạn chế backup. | Hành vi tuân thủ policy, thông báo khả năng phục hồi đúng. |

### 17.2. iOS Backup, Keychain và file lifecycle

| Mã | Điều kiện/kịch bản | Tiêu chí đạt |
| --- | --- | --- |
| **B16** | iCloud Backup restore vào thiết bị thử. | Data/attachments và auth state theo thuộc tính và policy thực tế. |
| **B17** | Computer encrypted backup restore. | Ghi kết quả riêng, không suy từ cloud backup. |
| **B18** | Computer unencrypted backup (khi được phép). | Khác biệt dữ liệu/Keychain được đo và mô tả trung thực. |
| **B19** | Keychain ThisDeviceOnly rồi restore sang máy khác. | Không trông đợi secret portable; có recovery/reauth phù hợp. |
| **B20** | iOS Delete App, reinstall cùng bundle/access group. | Keychain item được kiểm tra thực; không tự coi item còn là active session. |
| **B21** | iOS Offload App rồi cài lại. | Dữ liệu được giữ/xóa theo cơ chế offload, tách với Delete App. |
| **B22** | App restore khi device locked, file protection hạn chế. | Không nhầm temporarily inaccessible với file bị mất/corrupt. |
| **B23** | Core Data/SwiftData store từ bản app cũ. | Migration hợp lệ; không dùng destructive reset trái nghiệp vụ. |
| **B24** | Absolute sandbox path cũ được lưu trong DB. | Resolver dùng root mới/relative path hoặc thông báo relink an toàn. |
| **B25** | PDF đã xuất tới iCloud Drive. | Không giả định tệp biến mất khi gỡ app; quyền sử dụng file đúng scope. |
| **B26** | Ảnh trong Photos Library và cache app. | Thư viện người dùng tách khỏi cache, không xóa ảnh ngoài ý định. |
| **B27** | Background URLSession callback sau restore/account switch. | ACK gắn đúng event, account và revision; không cập nhật UI sai. |
| **B28** | iOS nhiều scene + App Group shared container. | Dữ liệu/phiên của các scene/extensions không vượt ranh giới owner. |

### 17.3. Đồng bộ, quyền và dữ liệu nhạy cảm

| Mã | Điều kiện/kịch bản | Tiêu chí đạt |
| --- | --- | --- |
| **B29** | Backup E-7=QUEUED, server đã ACK E-7 ở máy cũ. | Restore revalidate, retry cùng idempotency key, không tạo hiệu ứng trùng. |
| **B30** | Bản backup revision 7, server đã có revision 8. | Không tự ghi đè; xử lý conflict theo hợp đồng. |
| **B31** | Backup có row R-101 nhưng thiếu P-01 chưa sync. | PARTIAL_RECOVERY; không báo đủ ảnh/synced. |
| **B32** | A/T1 backup local, B/T2 đăng nhập sau restore. | Không hiển thị/đồng bộ dữ liệu A dưới B. |
| **B33** | Session/token đã bị revoke sau khi backup. | Khôi phục buộc reauth/permissions check; không tự Active. |
| **B34** | User A mất quyền xem R-101 khi máy offline. | Hành vi offline lease rõ, server chặn sau revalidation. |
| **B35** | Token/secret được đưa vào file backup thử giả. | Kiểm tra allowlist/rules, không rò token thực; test canary giả. |
| **B36** | User xóa account nhưng bản backup còn trong retention. | Xử lý theo deletion policy, không hứa xóa mọi bản sao tức thì. |
| **B37** | Người dùng reinstall rồi khôi phục tài khoản khác. | App không tự gán dữ liệu cũ sang account mới. |
| **B38** | Backup import chứa path traversal/oversized files. | Validate/limit/quarantine trước khi ghi vào sandbox. |
| **B39** | App gặp lỗi giải mã/thiếu khóa sau restore. | Không tự động xóa nháp; có phân loại lỗi và recovery UX. |
| **B40** | User export PDF ra Files rồi uninstall app. | Bản xuất ở provider còn theo owner; UI/tài liệu giải thích ranh giới xóa. |

### 17.4. Tách mức chứng minh

| Loại bằng chứng | Có thể kết luận | Chưa thể kết luận |
| --- | --- | --- |
| **Unit test RecoveryCoordinator** | Logic trạng thái khi Missing/KeyUnavailable/Partial. | OS thực sự backup file đúng hay không. |
| **Manifest/XML review** | Cấu hình mong muốn được khai báo/đóng gói. | Cloud/D2D thực thi đúng mọi máy. |
| **Android device restore test** | Tập dữ liệu quan sát được ở OS/build/thiết bị đó. | Mọi OEM, phiên bản Android hoặc policy MDM. |
| **iOS Keychain device test** | Item behavior trong điều kiện/accessibility được thử. | Mọi backup mode/Apple ID/device. |
| **Backend idempotency integration** | Server không tạo hai hiệu ứng cho cùng key trong test. | Khả năng restore app file/Keychain đúng trên thiết bị thật. |
| **Cross-account UI test** | Không hiện dữ liệu sai trên UI được thử. | API/server và các file export đã có quyền đúng. |
| **Backup vendor/retention review** | Chính sách đã xác định ở dịch vụ cụ thể. | Mọi bản sao do người dùng tạo ngoài phạm vi ứng dụng. |

**PASS không có nghĩa “mọi dữ liệu toàn hệ thống an toàn tuyệt đối”**. Nó phải gắn với **môi trường, thao tác và những bất biến đã đo**.

### 17.5. Mẫu báo cáo test

~~~text
Test ID: B29
Platform: Android 14 / iOS 17 (ví dụ, ghi bản thực tế đã thử)
App build: FieldNotes-test-1.8
Accounts: A/T1 trên máy cũ; session được xác minh trên máy mới
Fixture:
  R-101 revision=7, E-7=QUEUED trong backup t0
  Server đã commit E-7 và ACK tại t1
Restore:
  t2: phục hồi bản backup ở t0 trên máy mới
  t3: đối chiếu E-7 với server
Expected:
  server_effect_count=1
  event status=ACKED sau xác nhận hợp lệ
  không dùng access token của account khác
Actual: ...
Evidence: sanitized client logs, DB snapshot, server audit/idempotency
Status: PASS / FAIL / NOT RUN
~~~

OS/build trong ví dụ **không phải khẳng định đã chạy test**. Khi ghi báo cáo thực, thay bằng dữ liệu môi trường thật và chỉ đánh dấu PASS khi có evidence. Không đưa raw Keychain item, token, ảnh người dùng hoặc file backup chưa được làm sạch vào báo cáo.

## 18. Bài thực hành tích hợp: chuyển máy FieldNotes mà không mất nháp

### 18.1. Bối cảnh và dữ kiện giả

Một kỹ thuật viên dùng FieldNotes trên điện thoại Android D1, chuẩn bị chuyển sang thiết bị Android D2 hoặc iPhone D3. Bài tập yêu cầu **thiết kế và kiểm thử**, không giả định dữ liệu Android app backup có thể được iOS khôi phục trực tiếp.

| Thành phần | Giá trị giả định |
| --- | --- |
| **Account** | A, tenant T1. |
| **Report chưa đồng bộ** | R-101, localId local-R101, revision 7. |
| **Ảnh chưa upload** | P-01, app-private storage. |
| **Ảnh đã upload** | P-02, có server copy và local thumbnail cache. |
| **Offline outbox** | E-7, owner A/T1, idempotencyKey K7, status QUEUED. |
| **Credential** | Access/refresh token giả, bảo vệ theo thiết bị. |
| **Encryption** | Data key ràng buộc Android Keystore D1 (giả định). |
| **Server** | Đã nhận các report SYNCED trước đó, nhưng **chưa nhận E-7 tại t0**. |
| **Backup snapshot** | Chụp tại t0; các sự kiện sau có thể khiến bản backup stale. |
| **Thiết bị đích** | D2 Android hoặc D3 iOS; OS/build do người học ghi. |

**Những dữ kiện này là ví dụ học tập, không phải Practice Context riêng từ Prime.** Không tự giả rằng iCloud/Android Auto Backup có thể chuyển DB/Keychain xuyên OS. Nếu cần chuyển Android→iOS, thiết kế **backend sync hoặc export/import định dạng độc lập nền tảng** với bảo mật, migration và authorization.

### 18.2. Nhiệm vụ A — Lập data inventory và policy

Phân loại từng loại dữ liệu:

1. **Bản duy nhất chưa đồng bộ**: R-101/P-01/E-7.
2. **Bản có server copy**: P-02 và các report SYNCED.
3. **Cache có thể tạo lại**: thumbnail P-02.
4. **Credential/key**: không tự sao chép cùng database; cần quyết định reauth/key recovery.
5. **Bản xuất người dùng**: PDF/ảnh ở shared media nếu có.

Đặt **RPO/RTO** giả định theo yêu cầu sản phẩm, phương án backup/sync tương ứng và **thông điệp UX** trước khi chuyển máy. Nếu yêu cầu sản phẩm không nêu SLA, ghi **chưa được quyết định**, không tự chọn “không mất bất cứ dữ liệu nào” như bảo đảm miễn phí.

### 18.3. Nhiệm vụ B — Sơ đồ đường đi của dữ liệu

Vẽ:

~~~mermaid
flowchart TD
    A["D1 Android app: Room + ảnh + outbox"] --> CLOUD["Android backup / device transfer nếu đủ điều kiện"]
    A --> SERVER["FieldNotes backend: SYNCED + ACK"]
    A --> EXPORT["Encrypted export format theo policy"]
    CLOUD --> D2["D2 Android: restore + migrate + reauth + reconcile"]
    SERVER --> D2
    SERVER --> D3["D3 iOS: sign-in + re-download"]
    EXPORT --> IMPORT["Import được bảo vệ và kiểm chứng"]
    IMPORT --> D2
    IMPORT --> D3
~~~

Ghi rõ **Android backup không phải bộ chuyển dữ liệu chung cho iOS**, và KeyStore D1 không đi theo file ciphertext như khóa thông thường. Đừng vẽ một mũi tên “copy encrypted DB → đọc được ngay trên D3” nếu chưa có giao thức portable/key recovery hợp lệ.

### 18.4. Nhiệm vụ C — Thiết kế restore checklist của app

Implement/đặc tả một RecoveryCoordinator với những kiểm tra:

~~~text
Step 1: Kiểm tra storage/backup format và schema version.
Step 2: Kiểm tra khóa/credential theo thiết kế nền tảng.
Step 3: Xác minh account A/T1 và quyền đối với R-101.
Step 4: Kiểm tra DB row local-R101 và file P-01.
Step 5: Tải P-02 từ server nếu local cache thiếu.
Step 6: Đối chiếu E-7 với server và quyết định retry/ACK.
Step 7: Chỉ báo COMPLETE khi mọi thành phần bắt buộc hợp lệ.
~~~

Với mỗi bước, nêu failure category, UX, khả năng retry và **dữ liệu nào tuyệt đối không được tự xóa** khi lỗi. Không tạo một bool “restoreSuccess” chỉ vì load Room trả về một danh sách không rỗng.

### 18.5. Nhiệm vụ D — Ba kịch bản độc lập

**D1. Backup cũ nhưng server đã xử lý event**

~~~text
t0: backup chứa E-7=QUEUED.
t1: D1 sync E-7; server commit, ACK v7.
t2: D2 restore bản ở t0.
t3: D2 kiểm tra server và dùng lại K7 khi cần.
Expected: không tạo hiệu ứng server thứ hai.
~~~

**D2. Restore có database nhưng thiếu P-01**

~~~text
t0: backup lấy report metadata.
t1: P-01 không nằm trong bản restore/không giải mã được.
t2: D2 mở R-101.
Expected: PARTIAL_RECOVERY/MISSING_ATTACHMENT;
          không báo SYNCED hoặc xóa row để che lỗi.
~~~

**D3. Người dùng gỡ app trước khi sync và không có backup**

~~~text
t0: R-101/P-01 chỉ tồn tại app-private trên D1.
t1: user uninstall sạch, không có bản copy khác.
t2: cài lại và đăng nhập A.
Expected: chỉ tải được nội dung đã có trên server;
          không hứa phục hồi R-101/P-01 từ nơi không tồn tại.
~~~

**Không cộng dồn D1/D2/D3 như cùng một lịch sử**: chúng dùng precondition riêng và phải reset fixture. Nếu so sánh Android→iOS, thêm phương án server sync hoặc export định dạng portable có bảo vệ.

### 18.6. Nhiệm vụ E — Kiểm thử khóa và phiên

1. Mã hóa R-101 bằng key D1 theo threat model giả.
2. Restore ciphertext lên D2 nhưng không có key D1.
3. Kiểm tra app phát **KEY_RECOVERY_REQUIRED** thay vì xóa nháp.
4. Nếu có recovery được thiết kế, thử thành công/sai passphrase/khóa bị revoke.
5. Reauth account A/T1 với server; không coi restored token cũ là hợp lệ.
6. Thử chuyển active account sang B/T2 rồi đọc R-101, assert bị chặn.

Kết quả PASS đòi hỏi **phân biệt lỗi khóa và lỗi quyền**. Có file mà không có key là lỗi recoverability; có key nhưng user B không có quyền là lỗi authorization nếu app mở cho B.

### 18.7. Nhiệm vụ F — Kiểm thử gỡ app và bản xuất

Trước khi uninstall:

- Xuất một PDF thử ra **Downloads/SAF** (Android) hoặc **Files/iCloud Drive** (iOS).
- Lưu một ảnh thử vào **MediaStore/Photos Library**, nếu quyền và API phù hợp.
- Tạo nháp app-private và thumbnail cache.
- Có một report đã SYNCED trên backend.

Sau uninstall/reinstall, kiểm tra riêng **app-private, shared export, media library, cloud document, Keychain/Keystore và server**. Ghi rõ thao tác là **Delete App, Offload, uninstall, clear storage hay restore backup**; không trộn các đường.

### 18.8. Nhiệm vụ G — Nộp test evidence

Chọn ít nhất **mười ca** B01–B40, bắt buộc có:

- Android cloud/D2D hoặc giải thích NOT RUN vì thiếu môi trường.
- Keystore key không portable và đường recovery.
- Android uninstall sạch và shared PDF.
- iOS Delete so với Offload hoặc giải thích NOT RUN.
- iOS Keychain ThisDeviceOnly/restore.
- DB/file ảnh khôi phục không đồng bộ.
- Outbox cũ gửi lại sau server ACK.
- Account A/T1 restore dưới B/T2.
- Server revision mới hơn backup.
- Xóa app nhưng remote data vẫn tồn tại theo policy.

Mỗi ca báo:

~~~text
ID:
Platform, device, OS, app build, backup method:
Precondition (file locations, owner, revision, session):
Action / order of events:
Expected:
Actual:
Evidence (sanitized logs + storage + backend state):
Status: PASS | FAIL | NOT RUN
Remaining risk:
~~~

**Không gửi dữ liệu khách hàng thật, plaintext key/token hoặc bản backup chưa được làm sạch** để nộp bài. Nếu test bị chặn bởi quyền hệ thống hoặc thiếu thiết bị, ghi NOT RUN và nêu tác động đến kết luận.

### 18.9. Câu hỏi tự kiểm tra

1. Vì sao một file SQLite có mặt sau restore **không** chứng minh báo cáo đầy đủ?
2. Vì sao một Keychain/Keystore key không portable lại có thể là **tính năng bảo mật mong muốn** nhưng đồng thời gây lỗi usability?
3. Vì sao Android backup policy và iOS iCloud Backup không thể được dùng như “hợp đồng chuyển dữ liệu Android sang iOS”?
4. Vì sao gỡ app không thể tự thu hồi mọi server sessions?
5. Nếu backup chứa outbox cũ, điều gì ngăn retry tạo hai báo cáo?
6. Vì sao một PDF xuất qua Files/SAF có thể còn sau khi app nguồn bị xóa?
7. Nếu người dùng đang offline khi admin revoke quyền, app có thể biết chắc revoke ngay lập tức không?
8. Một màn hình nói “Đã lưu trên thiết bị” có nghĩa “đã sao lưu cloud” hoặc “đã sync server” không?

**Lời giải đúng phải chỉ ra phạm vi và điều kiện**, không trả lời mọi câu hỏi bằng “có” hoặc “không” tuyệt đối.

## 19. Sai lầm thường gặp và checklist trước phát hành

### 19.1. Những hiểu lầm cần sửa

| Nhận định sai hoặc thiếu điều kiện | Cách hiểu chính xác hơn |
| --- | --- |
| **“Đã lưu vào Room/Core Data thì sẽ còn sau uninstall.”** | Dữ liệu app-private thường gắn vòng đời cài đặt; backup/restore mới là đường phục hồi riêng. |
| **“Android allowBackup=true bảo đảm mọi file được backup.”** | Còn phụ thuộc rule, loại file, hạn mức, OS, người dùng và điều kiện thực thi. |
| **“allowBackup=false chắc chắn chặn mọi D2D trên mọi OEM.”** | Cần kiểm tra target/OS/device-transfer policy và thử trên thiết bị hỗ trợ. |
| **“Có database sau restore nghĩa là ảnh và token cũng còn.”** | DB/files/secret/key có thể có chính sách khác nhau; cần consistency check. |
| **“Ciphertext được backup nên sẽ giải mã ở máy mới.”** | Khóa Keystore/Keychain ThisDeviceOnly có thể không portable. |
| **“Lưu trong iOS Documents tự xuất hiện ở iCloud Drive.”** | App container backup và iCloud Drive document sync là hai cơ chế khác. |
| **“iOS Keychain luôn bị xóa khi gỡ app.”** | Không được dựa vào giả định này; behavior có thể khác theo cấu hình/môi trường. |
| **“iOS Keychain luôn được restore sang thiết bị khác.”** | ThisDeviceOnly/accessibility và loại backup ảnh hưởng. |
| **“Offload App và Delete App như nhau.”** | Offload có mục đích giữ documents/data; Delete App có vòng đời khác. |
| **“Xóa ứng dụng là xóa tài khoản trên server.”** | Backend không tự bị xóa và không có uninstall callback bảo đảm. |
| **“Ảnh đã export vào Photos/Downloads sẽ bị xóa theo app.”** | Tệp ngoài sandbox có owner/vòng đời độc lập. |
| **“Có backup của outbox thì Worker cứ chạy lại mọi event.”** | Cần reconcile/idempotency, owner scope và xác nhận server. |
| **“Backup mới hơn theo đồng hồ thiết bị chắc chắn là dữ liệu mới nhất.”** | Server revision, clock skew và nhiều thiết bị có thể khác; cần conflict policy. |
| **“Không đọc được Keychain lúc máy khóa nghĩa là token đã mất.”** | Có thể chỉ tạm không khả dụng theo accessibility/Data Protection. |
| **“Xóa cache giúp thu hồi hoàn toàn dữ liệu đã chia sẻ.”** | Các bản xuất/backup/backend và ảnh chụp có thể còn ngoài app. |
| **“Test unit PASS chứng minh cloud backup hoạt động.”** | Phải thử đường OS thực và quan sát nội dung khôi phục. |

### 19.2. Checklist data inventory và cấu hình

- [ ] Mỗi nhóm dữ liệu có **nguồn sự thật, owner account/tenant, vị trí, mức nhạy cảm và nhu cầu khôi phục**.
- [ ] Tách **local-only draft, đã SYNCED, cache tạo lại, credential, key và user exports**.
- [ ] Có quyết định rõ về **RPO/RTO**, những phần có thể mất và trải nghiệm thông báo.
- [ ] Android manifest/rules **cloud-backup và device-transfer** đúng các phiên bản hỗ trợ.
- [ ] Đã xét **noBackupFilesDir, Room/SQLite, DataStore, ảnh, WorkManager và file shared**.
- [ ] Không sao lưu plaintext credential hoặc khóa ràng buộc thiết bị trái threat model.
- [ ] iOS dữ liệu đặt đúng **Documents/Application Support/Caches/tmp**, với exclusion policy thích hợp.
- [ ] Keychain accessibility/ThisDeviceOnly, Data Protection và background access được chọn có chủ ý.
- [ ] App Group/widgets/extensions/SAF/MediaStore/iCloud Drive/Photos được ghi nhận nếu sản phẩm dùng.
- [ ] Chế độ backup của thiết bị doanh nghiệp/work profile/MDM được đánh giá riêng.

### 19.3. Checklist restore và migration

- [ ] Restore kiểm tra **formatVersion/schema migration** trước khi mở dữ liệu nghiệp vụ.
- [ ] Phát hiện **khóa thiếu, tạm không đọc được, ciphertext hỏng** và xử lý khác nhau.
- [ ] Không tự xóa DB/ảnh vì một lỗi decrypt chưa được phân loại.
- [ ] Kiểm tra DB row và attachments đúng version/hash theo hợp đồng.
- [ ] Chỉ báo **COMPLETE** khi mọi phần bắt buộc đã khôi phục; còn thiếu thì **PARTIAL/RECOVERY_REQUIRED**.
- [ ] Kiểm tra account/tenant/server permission trước khi hiển thị nội dung đã restore.
- [ ] Deep link/navigation/last selected report được coi là **intent**, không phải quyền truy cập.
- [ ] Sync/replay outbox giữ **idempotency key**, kiểm tra ACK và server revision.
- [ ] Không ghi đè bản server mới hơn từ một snapshot backup cũ.
- [ ] Đường dẫn được resolve dưới container/provider mới, không dựa absolute path cũ.
- [ ] App-managed backup import validate path, file size, schema và integrity trước khi ghi.

### 19.4. Checklist uninstall, logout và quyền riêng tư

- [ ] Tài liệu UX phân biệt **clear cache, clear app data, uninstall/Delete App, Offload, logout và delete account**.
- [ ] Không tuyên bố app có uninstall hook sẽ đồng bộ mọi nháp hoặc xóa server.
- [ ] Bản xuất ở **Downloads/SAF/Files/iCloud Drive/Photos** có vòng đời riêng và được giải thích.
- [ ] Dữ liệu backend đã sync vẫn được xử lý theo retention/account policy.
- [ ] Session/token được revoke/reauth theo backend; không chỉ xóa cờ isLoggedIn.
- [ ] Dữ liệu offline doanh nghiệp có lease/MDM/threat model rõ khi thiết bị không có mạng.
- [ ] Logs, support bundles và crash reports không chứa plaintext secret, ảnh hoặc bản backup nhạy cảm.
- [ ] Delete account có quy trình riêng cho live data, backup/vendor retention và các ngoại lệ cần thiết.
- [ ] Không hứa secure erase vật lý mọi bit chỉ vì đã unlink/overwrite một file.

### 19.5. Checklist thử nghiệm và bàn giao

- [ ] Đã chạy **Android cloud restore** khi có môi trường phù hợp; nếu không, ghi NOT RUN.
- [ ] Đã chạy **Android D2D transfer** riêng với cloud backup ở môi trường hỗ trợ.
- [ ] Đã thử KeyStore/ciphertext không portable và recovery policy.
- [ ] Đã thử Android clear cache, clear data, uninstall và archive khi áp dụng.
- [ ] Đã thử iOS iCloud/computer encrypted/unencrypted backup theo phạm vi hỗ trợ và chính sách.
- [ ] Đã thử iOS Offload vs Delete, Keychain reinstall/ThisDeviceOnly.
- [ ] Đã thử Core Data/SwiftData/Room migration từ bản app cũ và file ảnh liên quan.
- [ ] Đã thử ảnh/tài liệu shared sống sau app uninstall theo owner.
- [ ] Đã thử backup cũ chứa outbox/server ACK và backup revision stale.
- [ ] Đã thử restore khi B đăng nhập, A bị thu hồi quyền hoặc session hết hạn.
- [ ] Đã ghi chính xác **thiết bị, OS, app build, backup method, thời điểm snapshot và bằng chứng**.
- [ ] Không ghi PASS cho test chưa chạy hoặc suy từ một platform sang platform khác.

### 19.6. Bảng quyết định ngắn cho đội phát triển

| Câu hỏi | Nếu “Có” | Nếu “Không” |
| --- | --- | --- |
| Dữ liệu có thể tải lại từ server sau auth? | Có thể xem là cache và loại khỏi backup nếu phù hợp. | Cần cơ chế lưu/backup/export có kiểm chứng hoặc cảnh báo mất. |
| Dữ liệu cần key gắn thiết bị? | Loại khỏi backup không dùng được hoặc thiết kế key recovery. | Kiểm tra schema/path/owner và integrity. |
| Dữ liệu chưa sync có giá trị cao? | Outbox + bảo vệ attachment + recovery strategy. | Có thể tái tạo/dọn nếu đúng policy. |
| Dữ liệu nằm ở vùng chia sẻ? | Tôn trọng owner/provider, không giả định uninstall xóa. | Áp chính sách app container/backup tương ứng. |
| Restore có đổi account/tenant? | Reauth, phân vùng cache/DB và kiểm tra quyền trước UI. | Vẫn cần xác minh session và stale permission. |
| Tình huống là cloud/D2D/Offload/Delete? | Test đúng hành vi riêng theo OS. | Không gộp thành một kết luận “restore PASS”. |

## 20. Tài liệu tham khảo và tổng kết

Thông tin backup/restore, device transfer, Keystore, Keychain và storage lifecycle **phụ thuộc phiên bản OS, target SDK, OEM, entitlement và quản trị thiết bị**. Khi triển khai, đối chiếu tài liệu chính thức cho phiên bản dự án đang dùng, và thực hiện thử nghiệm trên những đường restore thực sự hỗ trợ.

### 20.1. Android

- [Android Developers – Back up user data](https://developer.android.com/identity/data/backup) — tổng quan và điều kiện sao lưu/khôi phục dữ liệu ứng dụng.
- [Android Developers – Include and exclude files for backup](https://developer.android.com/identity/data/autobackup#IncludeExcludeFiles) — cấu hình phạm vi backup, các phiên bản API và rules.
- [Android Developers – Back up and restore key-value data](https://developer.android.com/identity/data/keyvaluebackup) — một cơ chế backup khác với file-based Auto Backup.
- [Android Developers – App-specific storage](https://developer.android.com/training/data-storage/app-specific) — internal/external app-scoped files và cache.
- [Android Developers – Shared storage](https://developer.android.com/training/data-storage/shared) — MediaStore, tài liệu dùng chung và ownership.
- [Android Developers – Storage Access Framework](https://developer.android.com/guide/topics/providers/document-provider) — URI/document providers và quyền truy cập.
- [Android Developers – Android Keystore system](https://developer.android.com/privacy-and-security/keystore) — bảo vệ khóa và các giới hạn nền tảng.
- [Android Developers – Room persistence library](https://developer.android.com/training/data-storage/room) — database schema, DAO và migration.
- [Android Developers – DataStore](https://developer.android.com/topic/libraries/architecture/datastore) — preferences/proto storage và dữ liệu phù hợp.
- [Android Developers – WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager) — thực thi nền và bền vững trong vòng đời app, không thay thế business outbox.
- [Android Developers – Security best practices](https://developer.android.com/privacy-and-security/security-best-practices) — lưu dữ liệu và giới hạn trust boundaries.

### 20.2. Apple

- [Apple Developer – File System Programming Guide](https://developer.apple.com/library/archive/documentation/FileManagement/Conceptual/FileSystemProgrammingGuide/) — sandbox directories, backup exclusions và dữ liệu lưu trữ.
- [Apple Developer – URLResourceValues.isExcludedFromBackup](https://developer.apple.com/documentation/foundation/urlresourcevalues/isexcludedfrombackup) — đánh dấu dữ liệu không nên nằm trong backup.
- [Apple Developer – Keychain Services](https://developer.apple.com/documentation/security/keychain-services) — credential storage, accessibility và access groups.
- [Apple Developer – Protecting data with Data Protection](https://developer.apple.com/documentation/security/protecting-data-with-data-protection) — bảo vệ file ở trạng thái thiết bị khác nhau.
- [Apple Developer – Core Data](https://developer.apple.com/documentation/coredata) — persistent stores, migration và data models.
- [Apple Developer – SwiftData](https://developer.apple.com/documentation/swiftdata) — model/context, migration và lưu dữ liệu.
- [Apple Developer – iCloud](https://developer.apple.com/icloud/) — các dịch vụ iCloud; phân biệt app data backup với iCloud Drive/document sync.
- [Apple Developer – BackgroundTasks](https://developer.apple.com/documentation/backgroundtasks) — giới hạn cơ hội công việc nền khi đồng bộ.
- [Apple Support – Back up and restore iPhone](https://support.apple.com/guide/iphone/back-up-iphone-iph3ecf67d29/ios) — các phương thức backup/restore do người dùng thực hiện.
- [Apple Support – Offload or delete apps](https://support.apple.com/guide/iphone/remove-apps-iph248b543ca/ios) — phân biệt các lựa chọn gỡ và giữ dữ liệu trên thiết bị.

### 20.3. Hướng dẫn về dữ liệu và bảo mật

- [OWASP – MASVS](https://mas.owasp.org/MASVS/) — yêu cầu bảo mật lưu trữ, xác thực và quyền truy cập ứng dụng mobile.
- [OWASP – MASTG](https://mas.owasp.org/MASTG/) — kỹ thuật kiểm tra storage, backup, secret handling và nền tảng mobile.
- [OWASP – Cryptographic Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cryptographic_Storage_Cheat_Sheet.html) — key management và bảo vệ dữ liệu mã hóa.
- [OWASP – Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html) — phiên xác thực, expiry và revocation.
- [SQLite – Online Backup API](https://www.sqlite.org/backup.html) — backup snapshot database đang sử dụng theo cơ chế hỗ trợ.
- [SQLite – Write-Ahead Logging](https://www.sqlite.org/wal.html) — WAL và lý do không sao chép cơ sở dữ liệu tùy tiện.

### 20.4. Câu hỏi kiểm tra hiểu biết trước khi kết thúc

1. **Nếu D1 bị mất và R-101 chưa từng sync**, những bản sao nào có thể phục hồi và bạn có bằng chứng bản sao đã tồn tại không?
2. **Nếu tệp DB restore thành công nhưng Keystore key không có**, ứng dụng phải hiển thị/giữ dữ liệu thế nào?
3. **Nếu iOS Keychain item còn sau reinstall nhưng backend đã revoke**, auth state nào là đúng?
4. **Nếu E-7 được xử lý trên máy cũ rồi xuất hiện lại trong backup cũ**, cơ chế nào ngăn upload trùng?
5. **Nếu người dùng xuất PDF sang iCloud Drive/Downloads**, uninstall có xóa được bản xuất đó không?
6. **Nếu ứng dụng có backup rules đúng nhưng chưa thử D2D**, bạn có được đánh dấu D2D PASS không?
7. **Nếu người dùng B đăng nhập sau restore cache của A**, kiểm tra nào bảo vệ quyền và dữ liệu chéo tài khoản?
8. **Nếu sản phẩm cần RPO gần bằng 0 cho nháp ngoại tuyến**, liệu backup OS chạy theo điều kiện có đáp ứng được không, hay cần cơ chế bổ sung?

**Kết luận:** Sao lưu, khôi phục và gỡ ứng dụng là các **sự kiện thay đổi phạm vi tồn tại của dữ liệu**, không phải chỉ là hành động copy hoặc delete một thư mục. Android có Auto Backup, device-to-device transfer, app-specific/shared storage và Keystore với những giới hạn riêng; iOS có iCloud/computer backup, Files/iCloud Drive, Data Protection và Keychain với vòng đời khác app container. Trên cả hai nền tảng, **một bản backup chỉ hữu ích khi dữ liệu, khóa, file đính kèm, migration, quyền truy cập và outbox còn nhất quán**. Thiết kế rõ nguồn sự thật, phân loại dữ liệu có thể tái tạo, kiểm chứng restore trong môi trường thật và tách biệt uninstall khỏi xóa tài khoản sẽ giúp ứng dụng bảo vệ bản nháp quan trọng mà không hứa sai về khả năng khôi phục hoặc phạm vi xóa dữ liệu.
