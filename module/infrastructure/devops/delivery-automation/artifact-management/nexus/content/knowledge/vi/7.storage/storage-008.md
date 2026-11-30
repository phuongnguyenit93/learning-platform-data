# Kiểm tra ràng buộc khi thay đổi hoặc di chuyển blob store trong Nexus Repository

## 1. Vì sao thay đổi blob store cần một quy trình riêng?

Trong **Sonatype Nexus Repository**, một blob store lưu dữ liệu nhị phân của artifact và một phần metadata đi kèm; repository tham chiếu đến blob store để truy xuất nội dung. Khi quản trị kho Maven, npm, Docker hoặc Raw, người vận hành thường cần tăng dung lượng, tách release khỏi snapshot, thay ổ đĩa hoặc chuyển dữ liệu từ filesystem sang dịch vụ object storage.

Những thay đổi này không tương đương với sửa một trường cấu hình thông thường. Nếu đổi tham chiếu sang một blob store trống trong khi dữ liệu cũ vẫn ở nơi khác, artifact có thể trả HTTP 404 hoặc gặp lỗi đọc. Nếu sao chép hoặc xóa thủ công các file bên trong thư mục blob, **metadata/database và dữ liệu nhị phân có thể trở nên không nhất quán**. Cùng một blob store còn có thể phục vụ nhiều repository, khiến một thao tác sai ảnh hưởng đồng thời tới Maven build, npm install và Docker pull.

**Mục tiêu bài học:**

1. Phân biệt **chuyển một repository sang blob store khác**, **đổi vị trí lưu trữ của cả blob store**, **điều chỉnh blob store group** và **di chuyển cả Nexus instance**.
2. Kiểm tra các điều kiện về **phiên bản, edition/giấy phép, database, loại repository, loại blob store, dung lượng và quyền hạ tầng** trước khi thao tác.
3. Xác định các task được Nexus hỗ trợ và những task không nên chạy đồng thời.
4. Chuẩn bị backup/rollback, theo dõi quá trình copy và kiểm chứng tính toàn vẹn artifact sau di chuyển.
5. Biết khi nào cần dừng thay đổi để dùng quy trình chuyên biệt hoặc liên hệ bộ phận hỗ trợ.

**Giới hạn:** Đây là bài thực hành lập kế hoạch và kiểm chứng điều kiện đối với **Nexus Repository 3**, không yêu cầu tự ý di chuyển dữ liệu trên máy chủ đang vận hành. Tính năng phụ thuộc release, loại database, edition (Community/Pro/Enterprise), hạ tầng self-hosted/Cloud và chính sách của tổ chức.

## 2. Hiểu đúng quan hệ repository – blob store – database

```mermaid
flowchart TD
    CI["Maven / npm / Docker client"] --> G["Repository group (đường đọc)"]
    G --> H["Hosted repository"]
    G --> P["Proxy repository"]
    H --> BS1["blob-store-a (file)"]
    P --> BS1
    H -. "metadata / ánh xạ" .-> DB["Nexus database"]
    P -. "metadata / ánh xạ" .-> DB
    BS2["blob-store-b (file / object)"] --- N["Đích di chuyển dự kiến"]
    N -. "tác vụ migration được hỗ trợ" .-> BS1
```

Một repository có thể sử dụng **một blob store cụ thể hoặc một blob store group** nếu phiên bản/edition hỗ trợ. Nhiều repository có thể chia sẻ cùng một blob store. Blob store group lại là một thực thể quản lý storage: nó không đồng nghĩa với **group repository**, vốn tổng hợp các hosted/proxy repository để phục vụ client.

| Thành phần | Vai trò | Hệ quả khi di chuyển |
|---|---|---|
| **Repository** | Định nghĩa format, type, URL, quyền và storage được chọn | Khi di chuyển *một repo*, phải giữ được toàn bộ nội dung mà repo đó tham chiếu |
| **Asset/component** | Gói và file logic xuất hiện với client | Cần tải lại đúng version và so checksum/digest |
| **Blob store** | Lưu blob của nội dung và metadata liên quan | Có thể được nhiều repo dùng chung; không được tự đổi tên/xóa file vật lý |
| **Database** | Quản lý cấu hình và các quan hệ metadata | Khi phục hồi phải nhất quán với thời điểm dữ liệu blob |
| **Blob store group** | Chọn thành viên lưu blob theo fill policy | Thay thành viên cần cơ chế migration, không đơn giản gỡ storage vật lý |
| **Group repository** | Gom kết quả đọc từ nhiều repo | Move group repo không tự chuyển dữ liệu của các member |

Khi lưu artifact, Nexus tạo tên blob/nội dung lưu trữ nội bộ không nhất thiết giống đường dẫn tải về như `/repository/maven-releases/com/acme/app/1.0/app-1.0.jar`. **Đừng dùng `cp`, `mv`, `rsync --delete` hay công cụ quản lý bucket để thay đổi các blob đang được Nexus sử dụng** như một cách “chuyển repository” tự phát. Những công cụ này chỉ phù hợp trong **quy trình di trú toàn bộ blob store đã được tài liệu Sonatype mô tả**, khi có điều kiện nhất quán và cập nhật cấu hình tương ứng.

Tham khảo: [Storage Guide](https://help.sonatype.com/en/storage-guide.html), [Blob Stores](https://help.sonatype.com/en/blob-stores.html).

## 3. Xác định chính xác mình định thay đổi cái gì

Câu hỏi đầu tiên không phải “chạy lệnh copy nào?”, mà là **đơn vị cần di chuyển**:

| Yêu cầu vận hành | Loại thay đổi | Cơ chế cần xem xét |
|---|---|---|
| “Chỉ chuyển `maven-releases` khỏi blob store `default`, các repo khác giữ nguyên” | **Di chuyển nội dung của một repository** | `Admin - Change repository blob store` nếu edition/release/database đáp ứng |
| “Đưa toàn bộ blob store file từ ổ gần đầy sang ổ lớn hơn” | **Di chuyển cả blob store** | Blob store group và `Admin - Remove a member from a blob store group`, hoặc hướng dẫn relocation được hỗ trợ |
| “Một group blob store có ba thành viên, cần loại bỏ một ổ” | **Loại thành viên khỏi blob store group** | `Admin - Remove a member from a blob store group` để dồn dữ liệu trước khi gỡ thành viên |
| “Chuyển Nexus sang server mới, giữ toàn bộ repo và cấu hình” | **Di chuyển instance** | Quy trình chuyển application, data directory, database, blob stores và cấu hình liên quan |
| “Chuyển hàng terabyte từ file volume lên S3/Azure/GCS” | **Đổi loại backend lưu trữ** | Tính năng/tác vụ của edition hoặc cloud vendor migration theo hướng dẫn riêng |
| “Đổi quota cảnh báo” | **Chỉnh policy giám sát storage** | Sửa soft quota của blob store theo khả năng release |
| “Chỉ muốn các lần ghi mới sang ổ trống” | **Điều chỉnh chiến lược ghi** | Blob store group và fill policy nếu được hỗ trợ; nội dung cũ không tự di chuyển |

**Hai thao tác khác bản chất:**

- **Change repository blob store**: chuyển các blob liên quan đến một repository từ nguồn sang đích và thay đổi storage mà repository sử dụng.
- **Move/relocate blob store**: chuyển toàn bộ dữ liệu và cấu hình địa điểm của một blob store, có thể đồng thời phục vụ nhiều repository.

Đổi tên thư mục, đường dẫn filesystem hoặc bucket ngoài Nexus mà không làm theo phương án tương ứng có thể khiến tất cả repo phụ thuộc bị lỗi.

## 4. Ma trận ràng buộc bắt buộc kiểm tra trước khi bấm Run

### 4.1. Edition, phiên bản Nexus và database

Tác vụ **`Admin - Change repository blob store`** là khả năng dành cho **entitlement có giấy phép** của Sonatype. Không thể mặc định nó hiện diện trong mọi bản Community Edition. Theo tài liệu tính năng Sonatype, lịch sử hỗ trợ có các mốc đáng chú ý:

| Điều kiện | Ràng buộc hoặc thay đổi được Sonatype công bố | Kết luận vận hành |
|---|---|---|
| **Edition/giấy phép** | Task chuyển một repository chỉ có trên entitlement được cấp phép | Xác minh license và task có thực sự xuất hiện |
| **Database** | Task hỗ trợ **H2 và PostgreSQL**; không còn cho OrientDB từ NXRM3 3.45.0 | Xác định database trước, không dùng hướng dẫn task trên OrientDB |
| **3.45–3.58.0** | Tài liệu ghi task bị vô hiệu hóa trong khoảng này | Không suy đoán nút bị ẩn là do sai quyền |
| **Proxy repository** | Hỗ trợ trong task từ **3.61.0** | Với bản cũ hơn phải dùng phương án tương thích riêng |
| **Group repository** | Hỗ trợ từ **3.65.0**, **yêu cầu PostgreSQL** | Task chỉ chuyển metadata asset của chính group, không phải nội dung member |
| **Blob store group làm nguồn/đích** | Task Change repository blob store không chọn repository đang dùng **group blob store**, và đích cũng không được là group blob store | Dùng quy trình quản lý blob store group khác |
| **Release có lỗi đã biết** | Các bản **3.96.0–3.96.2** có bug task có thể xóa blob còn liên quan tới repository khác; được sửa ở **3.96.3** | Kiểm tra release notes/advisory, không chạy task trên bản bị ảnh hưởng |

Mốc trên phản ánh **lịch sử hỗ trợ**, không phải lời khẳng định mọi phiên bản mới đều giống hệt nhau. Đọc release notes của đúng phiên bản đang chạy và nâng lên bản có bản vá thích hợp trước khi xử lý dữ liệu sản xuất. Hướng dẫn hiện hành của Sonatype cũng nhấn mạnh các bản quá cũ từng có nguy cơ mất dữ liệu và khuyến nghị nâng cấp trước khi dùng task.

Nguồn: [Change Repository Blob Store](https://help.sonatype.com/en/change-repository-blob-store.html), [Nexus Repository 3.96.0–3.96.6 Release Notes](https://help.sonatype.com/en/sonatype-nexus-repository-3-96-0-release-notes.html).

### 4.2. Ràng buộc về loại blob store và hạ tầng

Trước khi tạo đích, đánh giá theo loại lưu trữ:

| Mục kiểm tra | File/blob volume | NFS hoặc shared storage | Object storage (S3/Azure/GCS) |
|---|---|---|---|
| Truy cập | Service user Nexus có quyền đọc/ghi thư mục | Mount ổn định trên node liên quan; cấu hình NFS được hỗ trợ | IAM/role, bucket/container, region, endpoint, quyền API |
| Hiệu năng | IOPS, throughput, độ trễ và dung lượng đĩa | Độ trễ, throughput mạng, tính sẵn sàng shared mount | Latency, request rate, băng thông, chi phí PUT/GET/transfer |
| Tính nhất quán | Không sửa blob đang được sử dụng ngoài Nexus | Tránh tình trạng node thấy các mount/permission khác nhau | Thực hiện theo loại object store và quy trình migration tương ứng |
| Backup/restore | Snapshot hoặc backup nhất quán | Khả năng khôi phục cả mount và database | Versioning/snapshot/backup theo nhà cung cấp và database |
| Di chuyển từ backend khác | Task hoặc quy trình relocation đúng phiên bản | Task/hướng dẫn high availability/shared storage | Cân nhắc native cloud vendor tools cho dữ liệu lớn |

Sonatype yêu cầu filesystem path của blob store phải được OS account chạy Nexus truy cập được; với NFS, tài liệu chỉ hỗ trợ **NFS v4 trở lên**. Đối với HA, các node phải truy cập được storage dùng chung theo kiến trúc được hỗ trợ. Object blob stores được khuyến nghị khi Nexus đang chạy trong cùng môi trường cloud, vì kết nối từ on-premises qua Internet có thể gây vấn đề hiệu năng và dữ liệu.

**Soft quota không phải hard limit.** Nó phát cảnh báo khi vượt ngưỡng, không đảm bảo dừng ghi an toàn. Trước khi chuyển dữ liệu, hãy xem dung lượng thực tế của filesystem hoặc quota object storage, không chỉ giá trị soft quota trong UI. Chỉ số sức khỏe blob store trong UI có thể chưa phản ánh sự cố mới xảy ra cho tới lần khởi động lại, nên phải kết hợp kiểm tra trực tiếp với hạ tầng.

Nguồn: [Blob Stores](https://help.sonatype.com/en/blob-stores.html), [Storage Planning](https://help.sonatype.com/en/storage-planning.html).

## 5. Preflight: tập hợp bằng chứng trước thay đổi

### 5.1. Lập bảng kiểm kê hiện trạng

Trước bất kỳ thao tác ghi, chuẩn bị bản ghi tối thiểu:

| Hạng mục | Cần ghi nhận | Vì sao quan trọng |
|---|---|---|
| Nexus | Edition/license, release cụ thể, self-hosted/Cloud, số node | Quyết định tính năng và cách vận hành |
| Database | PostgreSQL, H2 hoặc hệ thống cũ dùng OrientDB | Tương thích với task và backup |
| Source blob store | Tên, type, path/bucket, size, số blob, health, quota | Xác định nguồn đúng và dung lượng cần chuyển |
| Destination blob store | Tên, type, path/bucket, tài nguyên trống, quyền ghi, health | Xác nhận đích có sẵn và phù hợp |
| Repository phụ thuộc | Tên, format, type, blob store đang dùng, member của group repo | Hiểu ảnh hưởng gián tiếp tới client |
| Blob store group | Tên group, danh sách member và fill policy | Tránh chọn đích task không hỗ trợ hoặc loại nhầm thành viên |
| Scheduled tasks | Compact, reconcile, cleanup, remove-member và task move cũ | Tránh task xung đột |
| Consumer | Pipeline Maven/npm/Docker, endpoint, service account, mức traffic | Lập kế hoạch smoke test và theo dõi downtime |
| Backup | Thời điểm, vị trí, retention, phép thử restore | Quyết định khả năng khôi phục nếu dữ liệu sai |
| Rollback | Ai thực hiện, mức mất dữ liệu chấp nhận, cách khôi phục | Không ứng biến khi task thất bại |

Ví dụ kiểm kê:

```text
Nexus           : 3.x.y, self-hosted, license = (xác minh)
DB              : PostgreSQL
Repository      : maven-releases (hosted, maven2)
Source          : default (file, /nexus-data/blobs/default)
Destination     : release-ssd (file, /data/ssd/nexus-blobs)
Other consumers : npm-hosted, docker-hosted vẫn dùng default
Expected change : chỉ maven-releases chuyển blob store
Rollback        : theo task / backup nhất quán đã thử restore
```

### 5.2. Kiểm tra trong UI và API chỉ đọc

Trong giao diện, kiểm tra **Blob Stores**, **Repositories** và **Tasks** theo menu của phiên bản đang chạy. Đối với Nexus One UI, phần chính thường ở `Settings → Blob Stores` và `Settings → Tasks`; Classic UI có bố trí khác.

REST API Nexus 3 cung cấp các endpoint GET để kiểm kê tên blob store và repository. Ví dụ chỉ đọc:

```bash
NEXUS_BASE="https://nexus.example.com"

# Credential dùng dưới dạng secret/biến môi trường của hệ thống CI.
# Ví dụ giả định NEXUS_USER và NEXUS_TOKEN đã có sẵn.
curl --fail --silent --show-error \
  --user "$NEXUS_USER:$NEXUS_TOKEN" \
  "$NEXUS_BASE/service/rest/v1/blobstores"

curl --fail --silent --show-error \
  --user "$NEXUS_USER:$NEXUS_TOKEN" \
  "$NEXUS_BASE/service/rest/v1/repositories"
```

Đây là **endpoint API trên instance**, không phải URL nội dung `/repository/...`. API repository tổng quát có thể chỉ trả thông tin rút gọn và chỉ hiển thị repository tài khoản có quyền browse. Khi cần trường `storage.blobStoreName`, xem cấu hình repository theo **format và type** của instance hoặc endpoint `/service/rest/v1/repositorySettings` nếu release/quyền cho phép:

```http
GET /service/rest/v1/repositories/maven/hosted/maven-releases
GET /service/rest/v1/repositorySettings
```

Tên đường dẫn format là thông số của API (ví dụ Maven 2 thường là `maven` trong endpoint chi tiết), vì vậy tra Swagger của release đang dùng trước khi tự động hóa. Không giả định kết quả GET tổng quát liệt kê đầy đủ cấu hình hoặc mọi blob store nếu tài khoản thiếu quyền. Không ghi password/token vào lệnh mẫu, script commit hoặc log chia sẻ.

Nguồn: [Repositories API](https://help.sonatype.com/en/repositories-api.html), [Nexus Repository API Reference](https://help.sonatype.com/en/api-reference.html).

### 5.3. Ước lượng dung lượng, thời gian và chi phí

Chuyển dữ liệu không nhất thiết giải phóng ngay dung lượng nguồn. Trong giai đoạn copy, **cả nguồn và đích** có thể cần tồn tại đồng thời; ngoài artifact đang hoạt động còn có dữ liệu tạm, index và soft-deleted blobs.

Một ước lượng đơn giản:

```text
Destination usable free space
  >= live bytes dự kiến di chuyển
   + phần tăng trưởng mới trong cửa sổ thực hiện
   + dự phòng cho metadata/tác vụ và dao động thực tế

Total temporary footprint
  ≈ dữ liệu đang giữ ở source
   + bản sao dần xuất hiện ở destination
   + không gian cho backup và tác vụ khác
```

Không dùng công thức này làm cam kết dung lượng: số lượng blob, băng thông storage, database, backlog và policy ảnh hưởng kết quả. Cần đo cả tốc độ thao tác thực tế và giờ cao điểm của CI/CD. Test chuyển một repository nhỏ cùng loại backend trước khi lập lịch với repository lớn.

Trong dữ liệu benchmark Sonatype, cùng quy mô dữ liệu có thể có chênh lệch đáng kể giữa file→file, file→S3 và S3→S3; số liệu test **không phải SLA** cho môi trường cụ thể. [Nguồn: Change Repository Blob Store Task Performance Testing](https://help.sonatype.com/en/change-repository-blob-store-task-performance-testing.html).

### 5.4. Backup có thể phục hồi, không chỉ có file sao chép

**Điều kiện chấp nhận thay đổi:** có bản backup được tạo bằng phương thức được hỗ trợ cho phiên bản/database hiện tại, và đã **thử restore** trên môi trường kiểm thử.

- Backup phải bao gồm **database và blob stores nhất quán cùng thời điểm**; nếu copy blob trong lúc repository tiếp tục ghi, cần phương pháp backup/snapshot bảo đảm consistency.
- Ghi nhận cấu hình repository, blob stores, realm/role cần thiết, thông tin cấu hình ngoài Nexus (reverse proxy, DNS, credentials) và version ứng dụng.
- Xác minh có thể đọc được một mẫu Maven JAR/POM, npm package, Docker manifest/layer, Raw asset sau restore.
- Không xóa backup nguồn trước khi kết quả di chuyển được xác nhận và đáp ứng chính sách retention.
- Nếu hạ tầng có nhiều node, lập kế hoạch sao lưu/khôi phục nhất quán cho toàn cụm; không sử dụng cách copy file của máy độc lập một cách máy móc.

Tránh dùng phương pháp “dừng Nexus, copy từng blob rồi sửa bảng metadata bất kỳ” khi không nằm trong quy trình Sonatype hỗ trợ. Các hướng dẫn SQL/phục hồi nội bộ phụ thuộc database và release, có thể làm mất khả năng khôi phục nếu áp dụng sai.

## 6. Chọn quy trình theo phạm vi thay đổi

```mermaid
flowchart TD
    A["Yêu cầu thay đổi storage"] --> B{"Chuyển một repository<br/>hay toàn bộ blob store?"}
    B -->|"Một repository"| C{"Có license/task?<br/>DB và release hỗ trợ?"}
    C -->|"Có"| D{"Source/target là<br/>group blob store?"}
    D -->|"Không"| E["Dùng Admin - Change repository blob store"]
    D -->|"Có"| F["Dùng quy trình blob store group / phương án khác"]
    C -->|"Không"| F
    B -->|"Toàn bộ blob store"| G{"Blob store thuộc group?"}
    G -->|"Có"| H["Kiểm tra Admin - Remove a member<br/>from a blob store group"]
    G -->|"Không"| I["Xem hướng dẫn relocate / promote-to-group<br/>hoặc migration backend"]
    B -->|"Chuyển cả instance"| J["Di trú ứng dụng + DB + data dir<br/>+ blob stores có consistency"]
    E --> K["Backup, giám sát task, kiểm chứng, rollback"]
    F --> K
    H --> K
    I --> K
    J --> K
```

Trong sơ đồ, mỗi nhánh còn phải thỏa yêu cầu permission, nguồn/đích, dung lượng và phương pháp lưu trữ cụ thể. Nếu không đáp ứng một điều kiện bắt buộc, kết luận là **không thực hiện theo nhánh đó**; hãy chọn cơ chế được hỗ trợ thay thế sau khi xem tài liệu của bản đang dùng.

### 6.1. Chỉ đổi nơi lưu cho một repository

Khi cần tách `maven-releases` khỏi `default` nhưng `npm-hosted` và `docker-hosted` vẫn dùng `default`, nhánh thích hợp thường là task **`Admin - Change repository blob store`**.

Với task này, cần kiểm tra đặc biệt:

1. License của Nexus cho phép sử dụng tác vụ.
2. Database là **PostgreSQL/H2**, không phải OrientDB.
3. Repository format/type được release hỗ trợ; proxy từ 3.61.0, group repo từ 3.65.0 với PostgreSQL.
4. Repository **không đang dùng group blob store**; đích cũng **không phải group blob store**.
5. Source/target đều online, có quyền truy cập và dung lượng cần thiết.
6. Các task xung đột được tạm dừng hoặc sắp lịch tránh trùng.
7. Bản Nexus không mang lỗi nghiêm trọng đã được công bố cho task này.

Sau khi tác vụ bắt đầu, Nexus chuyển vị trí ghi mới sang đích và sao chép nội dung cũ theo từng lô; theo thiết kế, artifact vẫn được phục vụ trong khi di chuyển. Tuy nhiên, “không cần downtime theo thiết kế” **không có nghĩa bỏ qua giám sát, kiểm thử hoặc kế hoạch bảo vệ dữ liệu**, nhất là khi có workload CI liên tục.

### 6.2. Di chuyển toàn bộ blob store dùng chung

Nếu cả `maven-releases`, `npm-hosted` và `docker-hosted` cùng chia sẻ `default`, mà mục tiêu là đổi vị trí của **toàn bộ** blob store, chọn hướng quản lý ở cấp blob store. Theo tài liệu Sonatype, một quy trình là:

1. Sao lưu blob store nguồn và dữ liệu liên quan bằng phương pháp nhất quán.
2. Tạo **blob store mới** với path/storage đích phù hợp.
3. **Promote blob store nguồn thành blob store group** nếu edition và phiên bản cho phép; bước promote không có thao tác hoàn tác trực tiếp.
4. Chọn fill policy **`Write to First`** và thêm blob store mới làm thành viên theo thứ tự được hướng dẫn.
5. Chạy **`Admin - Remove a member from a blob store group`** để chuyển dữ liệu từ thành viên cũ sang các thành viên còn lại.
6. Chỉ khi task kết thúc và kiểm thử thành công mới xem xét giải phóng storage cũ.

Đây là cơ chế **di chuyển cấp blob store group**; nó khác với task **Change repository blob store**. Các bước trên không phù hợp nếu phiên bản/edition không hỗ trợ blob store group hoặc storage backend không tương thích với quy trình cụ thể. Đồng thời, việc promote thành group là thao tác cấu trúc khó đảo ngược, nên phải thử ở staging và ghi nhận kế hoạch khôi phục trước.

Nguồn: [Blob Stores – Move a Blob Store](https://help.sonatype.com/en/blob-stores.html).

### 6.3. Di chuyển cả instance hoặc đổi loại backend

Khi chuyển máy chủ, tài liệu Sonatype phân biệt **application directory**, **data directory**, **database** và **blob storage**. File blob store dùng path tương đối dưới data directory có thể được mang theo khi sao chép cả data directory phù hợp quy trình; blob store dùng **absolute path** ngoài data directory cần được lập danh sách riêng, cùng quyền truy cập mới. Với PostgreSQL, cần phương pháp backup/restore native và sửa kết nối database cho đích.

Việc **đổi filesystem path** của một blob store đã tạo không đồng nghĩa là sửa một ô text rồi di chuyển thư mục tùy ý. Tài liệu Blob Stores chung nói path không thể chỉnh trực tiếp sau khi tạo và hướng dẫn sử dụng new store/task. Một số hướng dẫn đặc thù, chẳng hạn **Migrating to Shared Blob Storage** cho Nexus Pro HA, mô tả quy trình thay path có điều kiện khi vị trí đích trống và instance được đặt vào read-only mode. Những quy trình này có **tiền đề riêng**; chỉ chọn khi kiến trúc/release thực tế khớp tài liệu.

Nếu chuyển lượng dữ liệu rất lớn sang object storage, Sonatype có hướng dẫn sử dụng **native cloud vendor migration tools** và đồng bộ cuối khi dừng ghi. Quy trình có thể đòi hỏi remap cấu hình storage sau copy; bước này rất nhạy cảm, phụ thuộc backend/database và phải đi theo hướng dẫn chính thức của đúng bản Nexus, thay vì tự sửa SQL suy đoán.

Nguồn: [Moving a Nexus Repository 3 Instance](https://support.sonatype.com/hc/en-us/articles/360010352014-Moving-a-Nexus-Repository-3-Instance-to-a-New-Location), [Migrating to Shared Blob Storage](https://help.sonatype.com/en/migrating-to-shared-blob-storage.html), [Blob Stores – Migrate Blobs to Cloud](https://help.sonatype.com/en/blob-stores.html).

## 7. Quy trình sử dụng task Change Repository Blob Store

Phần này dành cho **một môi trường đã vượt qua toàn bộ điều kiện ở mục 4–5**; thực hiện trước trên staging. Các bước là hướng dẫn vận hành qua UI, không phải lệnh tự động can thiệp production.

### 7.1. Giai đoạn chuẩn bị

Trước khi tạo task:

- Xác nhận **tên repository chính xác**, blob store nguồn, blob store đích và không có task move đang dở.
- Kiểm tra **dung lượng trống/khả năng ghi** tại đích bằng giám sát hạ tầng và Nexus.
- Chụp cấu hình repo, mapping group repo đang dùng nó, thông tin blob store, tình trạng backup/restore.
- Lưu bộ **artifact mẫu** để thử Maven, npm, Docker hoặc Raw với checksum/digest đã biết.
- Tạm tránh lịch chạy những task có xung đột, đặc biệt `Admin - Compact blob store`, `Repair - Reconcile component database from blob store` và `Admin - Remove a member from a blob store group`.
- Nếu muốn thu hồi dung lượng soft-deleted trước khi move, cân nhắc hoàn tất **compact nguồn trước** trong thời điểm riêng, có backup và theo chính sách dọn dẹp.

**Không tắt mọi cleanup/task trên toàn hệ thống vô thời hạn.** Ghi rõ lịch, chủ sở hữu và thời điểm khôi phục từng task để tránh hệ thống âm thầm ngừng bảo trì sau di chuyển.

### 7.2. Tạo và chạy task đúng đích

Theo UI hiện hành, thao tác điển hình:

1. Mở `Settings → Tasks` (Nexus One UI) hoặc `Settings → System → Tasks` (Classic UI).
2. Chọn **Create Task → Admin - Change repository blob store**.
3. Đặt tên task rõ ràng, chẳng hạn `move-maven-releases-to-release-ssd`.
4. Chọn đúng **Repository to Move** (ví dụ `maven-releases`).
5. Chọn đúng **Target/Destination Blob Store** (ví dụ `release-ssd`). Đích không được là group blob store.
6. Chọn lịch **Manual** hoặc **Once**; đây là thao tác **một lần**, không đặt lịch lặp theo ngày/giờ.
7. Lưu và chạy task theo cửa sổ thay đổi đã được phê duyệt trong quy trình vận hành của tổ chức.

Trước khi bấm Run, yêu cầu người thực hiện **đọc lại tên repository và blob store đích** trong form và đối chiếu phiếu thay đổi. Nếu tạo sai task, đừng khởi chạy rồi hy vọng sửa được sau.

### 7.3. Cơ chế khi đang chạy

Sonatype mô tả hành vi:

```mermaid
sequenceDiagram
    participant C as CI / Client
    participant R as Repository
    participant S as Source blob store
    participant T as Target blob store
    Note over R,T: Task bắt đầu, đổi đích ghi của repository
    C->>R: Publish component mới
    R->>T: Ghi blob mới
    Note over S,T: Batch copy dữ liệu cũ
    S-->>T: Chuyển blob cũ có kiểm soát
    C->>R: Download component cũ
    R-->>C: Trả nội dung theo mapping hiện hành
    Note over R,T: Hoàn tất task, xác nhận toàn vẹn
```

- Nội dung **mới** được ghi vào blob store đích.
- Nội dung **cũ** được chuyển dần theo lô và vẫn có thể truy cập theo thiết kế.
- Sau khi task bắt đầu, trường **Destination blob store** trong cấu hình task có thể hiển thị **rỗng**; đây là hành vi được tài liệu ghi nhận nhằm ngăn chuyển tiếp sang đích thứ ba. Không coi trường rỗng là bằng chứng đích bị mất.
- Có thể dừng và tiếp tục task theo cơ chế hỗ trợ; tránh chỉnh destination trong lúc task đang chạy.
- Trong thời gian task hoạt động, thao tác **delete/promote** với blob store nguồn/đích bị khóa nhằm tránh hỏng dữ liệu.
- Log task có thể chứa một số `WARN` trong khi copy; phải **đọc bối cảnh và kết quả tổng thể**, không kết luận thành công chỉ vì có WARN hoặc không có WARN.

Trong production, theo dõi đồng thời thành công của request client, số lỗi đọc artifact, số lượng blob và thông tin task. Nếu thấy checksum sai hoặc nhiều artifact `404` mới phát sinh, cần xử lý như một sự cố dữ liệu.

### 7.4. Tránh task xung đột

Sonatype liệt kê các task có thể xung đột với **Change repository blob store**:

| Task | Vì sao cần tránh trùng lịch |
|---|---|
| `Admin - Compact blob store` | Thu hồi blob đã xóa mềm trong lúc quá trình di chuyển cũng đang đụng dữ liệu |
| `Repair - Reconcile component database from blob store` | Quét/đối chiếu metadata và blob đang chuyển |
| `Admin - Remove a member from a blob store group` | Đồng thời thay vị trí blob và cấu trúc group |

Việc các task chạy đồng thời có thể khiến ít nhất một task lỗi hoặc bị chặn. Hãy lập danh sách scheduled tasks có sẵn trước, tạm thay lịch ở phạm vi liên quan, rồi **khôi phục lịch bảo trì sau khi migration được xác nhận**.

Nguồn: [Change Repository Blob Store](https://help.sonatype.com/en/change-repository-blob-store.html), [Tasks](https://help.sonatype.com/en/tasks.html).

## 8. Giám sát, nghiệm thu và thu hồi nguồn

### 8.1. Theo dõi khi chạy

| Nhóm chỉ số | Điều cần theo dõi | Dấu hiệu cần điều tra |
|---|---|---|
| Task | Status, thời gian chạy, tiến độ/log | Task thất bại, dừng bất thường, báo lỗi copy lặp lại |
| Source blob store | Readability, dung lượng, lỗi storage | Source không đọc được trước khi copy xong |
| Destination blob store | Dung lượng, write/read latency, quota, quyền OS/IAM | Hết chỗ, hết quyền ghi, timeout hoặc throttling |
| Database | Latency, lỗi truy vấn, saturation | Lỗi mapping metadata hoặc chậm bất thường |
| Nexus application | CPU, heap, thread pool, HTTP status | Tăng 5xx, 404 hoặc lỗi ghi mới |
| Consumer CI/CD | Resolve/install/push/pull theo repo và group phụ thuộc | Build lỗi hàng loạt hoặc sai checksum/digest |

**Không lấy một số đo đơn lẻ như “dung lượng đích tăng” làm dấu hiệu đã hoàn tất.** Task status, kiểm tra API/UI và tải lại artifact mẫu phải cùng cho thấy trạng thái nhất quán. Cần quan sát cả repository khác đang dùng chung source blob store để phát hiện tác động ngoài phạm vi dự kiến.

### 8.2. Kiểm chứng nội dung trước–sau

Chuẩn bị mẫu gồm:

- **Maven hosted:** JAR và POM của một release cũ, snapshot (nếu có), metadata version; thử resolve qua repository/group.
- **npm hosted:** package nội bộ với version đã phát hành; chạy `npm view` và `npm pack/install` từ endpoint Nexus.
- **Docker hosted:** image tag và **digest** đã biết; thử `docker pull`, so manifest digest, đăng nhập và push image thử riêng theo policy.
- **Raw hosted:** tệp có checksum SHA-256; GET và so với file chuẩn.
- **Proxy repo:** dependency đã có cache và dependency mới từ upstream để thử khả năng đọc cache và ghi cache mới.

Ví dụ kiểm chứng Raw asset qua chính URL repository (dùng biến tài khoản đọc đã được cấp từ môi trường):

```bash
ASSET_URL="https://nexus.example.com/repository/raw-internal/lab/hello.bin"

curl --fail --silent --show-error \
  --user "$NEXUS_USER:$NEXUS_TOKEN" \
  --output /tmp/hello-after-move.bin \
  --write-out 'http=%{http_code}\n' \
  "$ASSET_URL"

sha256sum /tmp/hello-after-move.bin
```

Lấy giá trị SHA-256 **trước khi di chuyển** để đối chiếu; không tự đặt sẵn hash mong đợi. Với Linux có file nguồn, dùng `sha256sum` hoặc `cmp`; Docker nên ưu tiên digest. Thêm phép thử HTTP upload/publish **một version mới** vào hosted để kiểm tra đường ghi tại đích, sau đó đọc lại nội dung đó. Nếu policy cấm redeploy, đừng dùng lại tọa độ bản phát hành cũ.

### 8.3. Điều kiện đóng thay đổi

Chỉ coi quá trình đạt nghiệm thu khi:

1. Task hoàn tất theo trạng thái/log và không còn lỗi di chuyển chưa giải quyết.
2. Repository hiện có tham chiếu đúng blob store đích dự kiến.
3. Các artifact đại diện có thể tải và đối chiếu checksum/digest; CI/CD dùng group repo liên quan vẫn chạy được.
4. Kiểm tra upload mới thành công ở hosted và đọc lại được.
5. Các repository khác dùng chung blob store nguồn vẫn bình thường.
6. Không còn task migration/repair xung đột hoạt động dở; lịch bảo trì được phục hồi có kiểm soát.
7. Backup và phương án khôi phục vẫn còn hiệu lực; giám sát dung lượng nguồn/đích đã được cập nhật.

**Không xóa blob store nguồn chỉ vì nó “có vẻ ít dữ liệu hơn”.** Chỉ xóa/gỡ khi không còn repository hoặc blob store group tham chiếu, mọi task hoàn tất và bạn đã chứng minh dữ liệu có thể truy cập đầy đủ từ storage đích. Sonatype không cho xóa một blob store còn đang được sử dụng trong cấu hình repository hoặc blob store group.

## 9. Khi task lỗi: dừng, đánh giá và rollback

### 9.1. Dấu hiệu phải dừng thay đổi

- Task đánh dấu Failed và log thể hiện copy/mapping lỗi chưa khắc phục.
- Destination hết chỗ, bucket không truy cập được hoặc quyền ghi bị từ chối.
- Nhiều artifact trước đó tải được nay trả 404/5xx, checksum sai, Docker manifest/layer không đọc được.
- Database hoặc nguồn storage mất kết nối trong khi migration vẫn đang hoạt động.
- Phát hiện đã chọn nhầm repository hoặc destination trong khi task chưa hoàn tất.

Ghi lại trạng thái và log trước khi làm thêm thay đổi. Không chạy một task mới sang **blob store thứ ba** để “né” lỗi của task đang dở.

### 9.2. Đảo hướng bằng task hoặc khôi phục backup

Tài liệu Sonatype nêu hai cách có kiểm soát để quay lại source đối với **Change repository blob store**:

1. **Dừng task trước**, rồi chỉnh cấu hình task để destination trở lại **blob store nguồn ban đầu**, chạy task theo hướng đảo.
2. Hoặc tạo một **task mới** hướng nội dung trở lại source, theo trạng thái/điều kiện mà tài liệu cho phép.

**Trường hợp task đã thất bại:** tài liệu nhấn mạnh đích hợp lệ duy nhất để quay lại là **source blob store ban đầu**; không được chọn đích thứ ba. Với lỗi dữ liệu nghiêm trọng, cần áp dụng **restore bản backup nhất quán database + blob stores** theo runbook, nhất là khi rollback bằng task không hoàn tất hoặc checksum đã sai.

Rollback không đồng nghĩa đổi một ô `blobStoreName` trong JSON cấu hình. Khi nội dung đã được copy một phần, một thao tác chỉ đổi tham chiếu có thể khiến một phần artifact không còn được tìm thấy. Việc phục hồi cần đưa cả ánh xạ metadata và các blob về trạng thái tương thích.

### 9.3. Những việc tuyệt đối không ứng biến

- Xóa file vật lý trong source/target để giải phóng dung lượng trước khi task hoàn tất.
- Tự đổi tên blob store trong database, copy chỉ phần `content` hoặc sửa các file `.properties` của blob.
- Chạy Compact/Reconcile/Remove Member đồng thời với migration để “thúc” hoàn thành.
- Đổi destination sang kho thứ ba khi task thất bại, vì cơ chế task không hỗ trợ.
- Tháo quyền truy cập source storage ngay sau khi thấy repository chuyển sang target.
- Dùng lệnh restore hoặc xóa object storage mà chưa khóa ghi/sao lưu dữ liệu tương ứng.

Nguồn: [Change Repository Blob Store – Rolling Back Changes](https://help.sonatype.com/en/change-repository-blob-store.html), [Storage Guide](https://help.sonatype.com/en/storage-guide.html).

## 10. Bài tập tình huống: cùng một blob store, nhiều quyết định

### 10.1. Tình huống A: tách Maven release sang SSD

**Hiện trạng:** `default` là file blob store phục vụ ba repository:

```text
default (file, HDD)
├── maven-releases  (hosted)
├── npm-hosted      (hosted)
└── docker-hosted   (hosted)

release-ssd (file, SSD, mới, còn trống)
```

**Yêu cầu:** Chỉ `maven-releases` cần tốc độ đọc tốt hơn; các repository khác giữ ở HDD.

**Phân tích:**

- Đơn vị di chuyển là **repository**, phù hợp với Change repository blob store nếu license/release/DB đáp ứng.
- Kiểm tra dung lượng, filesystem permissions của SSD và bản backup nhất quán.
- Vì nguồn dùng chung, lưu mẫu npm và Docker để xác nhận hai repo còn lại không mất artifact.
- Chạy task đúng tên repo và đích `release-ssd`, tách lịch compact/reconcile.
- Sau khi hoàn tất, tải lại Maven JAR/POM, deploy version thử, đối chiếu SHA-256 và thử npm/Docker tại source.

Nếu dùng Nexus Community Edition và task không có, **không được tự đổi `blobStoreName` rồi copy file**. Cần đánh giá phương án cấu trúc storage khác được edition/phiên bản hỗ trợ hoặc kế hoạch di trú có kiểm soát.

### 10.2. Tình huống B: mở rộng toàn bộ blob store file

**Hiện trạng:** các repository đều cùng dùng một blob store trên volume sắp hết dung lượng.

**Yêu cầu:** Đưa tất cả blob sang volume lớn hơn mà không thay cấu hình repository riêng lẻ.

**Phân tích:**

- Đơn vị di chuyển là **cả blob store**, không phải một repo.
- Nếu edition có blob store group, cân nhắc tạo store mới và dùng promote-to-group + remove-member task theo tài liệu. Xác định rằng promote không thể hoàn tác trực tiếp.
- Nếu cơ chế group không khả dụng, xem runbook relocation phù hợp release/kiến trúc, thường cần kiểm soát trạng thái ghi, vị trí dữ liệu và backup.
- Không chỉ tăng soft quota: ngưỡng này là cảnh báo, không bổ sung storage vật lý.

### 10.3. Tình huống C: chuyển Group Repository

**Hiện trạng:** `maven-public` là group repository bao gồm `maven-releases` và `maven-central`.

**Yêu cầu:** “Di chuyển `maven-public` sang một blob store khác để dời cả Maven release và Maven Central.”

**Phân tích:** Đây là cách diễn đạt sai mục tiêu. Theo Sonatype, task với **group repository** chỉ chuyển **metadata assets trực tiếp của group**; nó **không di chuyển dữ liệu của member repositories**. Nếu cần chuyển `maven-releases` và `maven-central`, phải đánh giá riêng từng repository, điều kiện của task và nơi lưu dữ liệu thật. Đồng thời, task group repository yêu cầu PostgreSQL; không nhầm với **group blob store**.

### 10.4. Tình huống D: chuyển từ file sang S3 trên instance on-premises

**Hiện trạng:** Nexus chạy trong data center, lưu Docker images ở local file volume.

**Yêu cầu:** “Dùng S3 vì sẽ hết chỗ ở máy chủ.”

**Phân tích:** Trước tiên cần xác định **Nexus có được đặt trong cùng môi trường cloud với object store hay không**, độ trễ mạng, tính năng backend và giới hạn edition. Tài liệu Sonatype lưu ý tránh dùng object blob store cloud cho production Nexus on-premises do vấn đề hiệu năng/độ tin cậy. Cân nhắc mở rộng file/shared storage phù hợp trước, hoặc di chuyển cả workload sang cloud bằng phương án có backup và kiểm thử throughput. Với dữ liệu terabyte, xem native vendor migration tooling thay vì mặc định task per-repository sẽ chạy nhanh.

### 10.5. Tình huống E: task không thấy trong danh sách

**Hiện trạng:** quản trị viên đọc tài liệu “Admin - Change repository blob store” nhưng không thấy task.

**Cách điều tra:** Kiểm tra license, database type, release của Nexus và UI. Task có thể không có vì entitlement; một số phiên bản cũ vô hiệu hóa task, OrientDB không được hỗ trợ, proxy/group có mốc hỗ trợ khác hosted. Không tạo Groovy script tự chỉnh database để thay thế một task bị ẩn.

## 11. Bảng xử lý sự cố và ràng buộc

| Dấu hiệu | Giải thích có thể xảy ra | Kiểm tra phù hợp |
|---|---|---|
| Không có task Change repository blob store | License, phiên bản hoặc DB không hỗ trợ | Kiểm tra entitlement, release notes, DB và loại repository |
| Source/target không xuất hiện trong danh sách chọn | Đang dùng group blob store hoặc không đáp ứng điều kiện task | Kiểm tra type của blob store và storage hiện tại |
| Không tạo/xóa được blob store | Store còn được dùng bởi repo/group hoặc đang bị task khóa | Xem tham chiếu và task status trước khi thao tác |
| Destination báo không đủ chỗ | Estimate bỏ qua copy song song, metadata hoặc growth | Xem dung lượng thực tế và giám sát storage |
| Lỗi permission trên file store | Service account không thể đọc/ghi hoặc mount không ổn | Kiểm tra quyền OS/mount trên tất cả node liên quan |
| 403/timeout với S3 | Sai IAM/bucket policy/region, network hoặc throttling | Kiểm tra storage cloud và log, không nới quyền bừa bãi |
| Task chạy lâu | Nhiều blob, latency/IOPS, DB hoặc bandwidth giới hạn | So với benchmark và metrics thật, không áp thời gian ước đoán cứng |
| Một số asset 404 trong lúc move | Storage/metadata mapping lỗi, quyền hoặc lỗi task | So checksum, log và dừng theo runbook nếu có mất dữ liệu |
| Group repo vẫn chứa dữ liệu cũ của thành viên | Task group repo không chuyển member repositories | Xem storage từng member và lập danh sách di chuyển riêng |
| Không xóa được source sau task | Còn repo/group tham chiếu, task chưa xong hoặc cleanup chưa hoàn tất | Kiểm tra đầy đủ tham chiếu; không xóa vật lý |
| Dung lượng source chưa giảm ngay | Copy chưa hoàn tất, soft delete/retention và compaction | Kiểm tra task, cleanup và lifecycle của backend |
| Cần rollback sau task fail | Chỉ được chọn source cũ làm đích theo hướng dẫn task | Dừng task và xem phương án đảo chiều/restore nhất quán |

**Chú ý bảo mật:** dữ liệu blob có thể chứa artifact độc quyền và thông tin nội bộ. Khi tạo bản copy, đảm bảo mã hóa, quyền truy cập, nơi lưu trữ và chính sách lưu giữ của tổ chức. Không để backup/snapshot của repo private trong một bucket công khai.

## 12. Checklist nghiệm thu dùng cho change request

Có thể dùng checklist này cho mỗi phiếu thay đổi storage:

### Trước thay đổi

- [ ] Xác định scope: một repository, cả blob store, thành viên group hay toàn instance.
- [ ] Ghi rõ Nexus version, edition/license, database, self-hosted/Cloud và số node.
- [ ] Tra release notes để loại trừ lỗi task đã biết, đặc biệt các bản bị ảnh hưởng ở 3.96.0–3.96.2.
- [ ] Kiểm tra khả năng của task tương ứng: hosted/proxy/group repo, group blob store, nguồn/đích.
- [ ] Liệt kê các repository và consumer chịu tác động trực tiếp/gián tiếp.
- [ ] Xác minh source/target health, quyền OS/IAM, dung lượng thực tế, quota và độ trễ.
- [ ] Có backup database + blob stores nhất quán; đã thử restore.
- [ ] Ghi bộ artifact mẫu và checksum/digest trước thay đổi.
- [ ] Lên lịch để tránh Compact/Reconcile/Remove Member chạy đồng thời.
- [ ] Có rollback plan và người phụ trách.

### Trong thay đổi

- [ ] Chỉ chạy task được Sonatype hỗ trợ với đúng repository/blob store đích.
- [ ] Theo dõi status/log, storage và hiệu năng database/Nexus.
- [ ] Thử tải một artifact cũ trong khi task chạy; kiểm tra build/CI quan trọng.
- [ ] Không đổi đích sang store thứ ba, không copy/xóa nội dung blob bằng tay.
- [ ] Nếu task lỗi hoặc artifact bất thường, dừng theo runbook và giữ log/bằng chứng.

### Sau thay đổi

- [ ] Task hoàn tất và cấu hình repository/blob store đúng mục tiêu.
- [ ] Download artifacts cũ và mới, kiểm tra checksum/digest.
- [ ] Maven/npm/Docker hoặc Raw smoke test đạt theo format sử dụng.
- [ ] Các repository khác cùng source vẫn truy cập được.
- [ ] Lịch scheduled tasks được khôi phục theo kế hoạch.
- [ ] Monitoring/backup/retention cập nhật theo đường dẫn/backend mới.
- [ ] Chỉ xem xét xóa nguồn sau khi hoàn tất đối chiếu, hết tham chiếu và qua thời gian lưu giữ an toàn.

## 13. Câu hỏi tự kiểm tra

**1.** Một blob store phục vụ 10 repository. Chỉ một hosted cần chuyển sang volume SSD. Nên ưu tiên thay đổi theo đơn vị nào?

**Gợi ý:** Chọn *repository* và xác minh điều kiện của Change repository blob store; kiểm thử các repository còn lại đang dùng nguồn chung.

**2.** Nexus Repository dùng PostgreSQL, edition hỗ trợ Pro, nhưng repository đích hiện tham chiếu tới *group blob store*. Có thể dùng task Change repository blob store để chuyển trực tiếp sang một group blob store khác không?

**Gợi ý:** Không theo các giới hạn task hiện tại; cần xem hướng thao tác ở cấp blob store group hoặc phương án hỗ trợ khác.

**3.** Vì sao một task Change repository blob store trên group repository không thể coi là đã chuyển các Maven hosted/proxy member?

**Gợi ý:** Task group repository chỉ xử lý metadata assets của group, không thay storage của member repositories.

**4.** Trong khi task đang chạy, trường Destination blob store đột nhiên hiển thị rỗng. Có chắc task đã lỗi?

**Gợi ý:** Không; đây là hành vi task được tài liệu ghi nhận. Phải xem trạng thái/log và kiểm tra nội dung.

**5.** Task đã thất bại sau khi copy được một phần dữ liệu. Có nên đổi đích sang blob store thứ ba để chạy tiếp?

**Gợi ý:** Không; hướng dẫn Sonatype chỉ cho chọn source blob store ban đầu khi xử lý task thất bại hoặc dùng phương án khôi phục dữ liệu nhất quán.

## 14. Những điều cần nhớ

- **Phạm vi di chuyển quyết định phương án:** repository, blob store, blob store group và cả instance là bốn bài toán khác nhau.
- **Database, phiên bản, entitlement và backend quyết định khả năng sử dụng task.** Một task có trong tài liệu không đồng nghĩa sẵn có trên mọi instance.
- **Change repository blob store** không nhận group blob store làm nguồn/đích; hỗ trợ proxy/group repository có điều kiện và mốc phiên bản cụ thể.
- **Không copy/xóa/chỉnh file blob tùy ý.** Metadata và binary phải nhất quán để Maven, npm, Docker và CI/CD tiếp tục hoạt động.
- **Backup có thể restore, kiểm thử checksum/digest và lịch task không xung đột** là điều kiện cần trước khi thay storage.
- **Trong lúc di chuyển, giữ cả nguồn và đích sẵn sàng; sau di chuyển, chỉ thu hồi nguồn khi đã hoàn tất nghiệm thu.**

### Nguồn tham khảo Sonatype

1. [Storage Guide](https://help.sonatype.com/en/storage-guide.html) — cấu trúc blob store, quan hệ repository và nguyên tắc dữ liệu.
2. [Blob Stores](https://help.sonatype.com/en/blob-stores.html) — loại storage, soft quota, group, quy trình move blob store.
3. [Change Repository Blob Store](https://help.sonatype.com/en/change-repository-blob-store.html) — điều kiện, task, giới hạn và rollback.
4. [Nexus Repository 3.96.0–3.96.6 Release Notes](https://help.sonatype.com/en/sonatype-nexus-repository-3-96-0-release-notes.html) — lỗi di chuyển blob đã được sửa từ 3.96.3.
5. [Change Repository Blob Store Task Performance Testing](https://help.sonatype.com/en/change-repository-blob-store-task-performance-testing.html) — benchmark có điều kiện.
6. [Storage Planning](https://help.sonatype.com/en/storage-planning.html) — chọn mô hình blob store cho hệ thống.
7. [Tasks](https://help.sonatype.com/en/tasks.html) — các task quản trị và chức năng tương ứng.
8. [Repositories API](https://help.sonatype.com/en/repositories-api.html) và [API Reference](https://help.sonatype.com/en/api-reference.html) — kiểm kê cấu hình.
9. [Moving a Nexus Repository 3 Instance to a New Location](https://support.sonatype.com/hc/en-us/articles/360010352014-Moving-a-Nexus-Repository-3-Instance-to-a-New-Location) — di chuyển toàn instance.
10. [Migrating to Shared Blob Storage](https://help.sonatype.com/en/migrating-to-shared-blob-storage.html) — quy trình riêng cho triển khai HA/Pro.
