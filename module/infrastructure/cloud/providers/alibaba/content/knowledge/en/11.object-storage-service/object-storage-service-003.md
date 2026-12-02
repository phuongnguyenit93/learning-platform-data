# Storage class và lựa chọn theo tần suất truy cập

## 1. Đặt vấn đề: dữ liệu nào cần truy cập ngay, dữ liệu nào có thể chờ?

Một hệ thống thương mại điện tử có thể lưu **ảnh sản phẩm** được tải hàng triệu lần mỗi ngày, **hóa đơn điện tử** có thể được khách hàng tải lại vài lần mỗi năm, **log vận hành** chỉ dùng khi điều tra sự cố, và **bản sao lưu lịch sử** phải giữ nhiều năm nhưng hầu như không bao giờ được đọc. Nếu tất cả các loại dữ liệu đều sử dụng cùng một mức lưu trữ, hệ thống có thể tốn chi phí không cần thiết; nếu chuyển toàn bộ sang mức rẻ nhất, ứng dụng có nguy cơ không đọc được dữ liệu khi người dùng cần.

**Object Storage Service (OSS)** của Alibaba Cloud cung cấp nhiều **storage class** nhằm cân bằng giữa giá lưu trữ, tần suất truy cập, độ trễ đọc và chi phí lấy dữ liệu. Lớp lưu trữ không chỉ là một nhãn của file: thay đổi nó có thể ảnh hưởng đến cách đọc, cách khôi phục và hóa đơn.

Trong module **CLOUD_PROVIDERS_ALIBABA**, người học tìm hiểu cách xây dựng và vận hành ứng dụng trên Alibaba Cloud, từ tài khoản, RAM, VPC, ECS, OSS và cơ sở dữ liệu đến container, serverless, tích hợp sự kiện, an toàn, khả năng mở rộng, giám sát và chi phí. Bài thuộc chương **Object Storage Service** này tập trung vào chủ đề **Storage class và lựa chọn theo tần suất truy cập**, với bài toán thực hành Spring Boot, ảnh sản phẩm, backup và log.

Sau bài học, người học có thể:

- Phân biệt **Standard, Infrequent Access (IA), Archive, Cold Archive và Deep Cold Archive**.
- Xác định class phù hợp từ **tần suất truy cập, độ trễ truy xuất cho phép, thời gian lưu dự kiến, kích thước object và redundancy**.
- Giải thích **64 KB minimum billable size**, **minimum storage duration**, early-deletion charge, data retrieval và temporary restored replica.
- Phân biệt **Archive RestoreObject** với **Archive Direct Read**; biết khi nào ứng dụng cần workflow restore bất đồng bộ.
- Thiết kế **lifecycle rules** dựa trên last-modified hoặc last-access, kiểm soát prefix/tag/object-size và thứ tự chuyển tier.
- Đọc metadata/storage class, lập bảng TCO, áp dụng RAM least privilege, giám sát hóa đơn và thiết kế chính sách phục hồi dữ liệu.

> **Phạm vi:** Alibaba Cloud công bố năm storage class nêu trên trong tài liệu OSS tháng 9/2026. Khả năng hỗ trợ ZRS/LRS, thao tác chuyển class, restore priority, hạn mức, giá và API có thể phụ thuộc region và thời điểm. Tài liệu này dùng để ra quyết định và thực hành có kiểm soát; trước production cần kiểm tra giá/giới hạn tại region thật.

## 2. Storage class nằm ở đâu trong OSS?

Một **bucket** thuộc một region và có cấu hình redundancy, phân quyền, lifecycle, versioning và storage class mặc định. Bên trong bucket có **object** với tên khóa (object key), nội dung và metadata; mỗi object có storage class theo cách nó được tạo hoặc chuyển đổi.

```mermaid
flowchart TB
    CLIENT["Web/mobile và Spring Boot"]
    EDGE["CDN hoặc API service"]
    BUCKET["OSS bucket: commerce-data"]
    STD["Standard: assets/hot/"]
    IA["IA: invoices/recent/"]
    ARC["Archive: logs/history/"]
    COLD["Cold Archive: backups/"]
    DEEP["Deep Cold Archive: retention/"]
    CLIENT --> EDGE --> BUCKET
    BUCKET --> STD
    BUCKET --> IA
    BUCKET --> ARC
    BUCKET --> COLD
    BUCKET --> DEEP
```

Sơ đồ nhóm theo **prefix để diễn giải**, không hàm ý prefix tự động quyết định class. Cần đặt class khi upload, dùng `CopyObject` để chuyển thủ công, hoặc cấu hình **lifecycle rule** để OSS chuyển object vào class phù hợp. Một bucket có thể chứa nhiều class cùng lúc.

**Cloud disk, NAS và OSS là ba loại storage khác nhau:**

| Đặc tính | Cloud disk EBS | File Storage NAS | OSS |
|---|---|---|---|
Giao diện | Block device/file system của ECS | File system mạng | Object API theo bucket/key |
Truy cập | OS read/write block | Mount và thao tác file | HTTP/SDK/ossutil |
Đơn vị vận hành | Disk, partition, filesystem | File/share/mount | Bucket, object, version, metadata |
Chuyển dữ liệu nóng/lạnh | Thường phải thiết kế disk/backup khác | Tùy loại NAS/tiering | Storage class + lifecycle rules |
Ví dụ | Data disk của DB tự vận hành | Nhiều ECS dùng chung thư mục | Ảnh, log, tài liệu, backup, media |

Storage class OSS chủ yếu quyết định **cách lưu và lấy object**, không thay thế database index, khóa giao dịch hay filesystem POSIX. Ứng dụng cần cập nhật một phần của file liên tục theo byte offset thường không nên xem OSS như một block disk thông thường.

## 3. Năm storage class trên Alibaba Cloud OSS

| Storage class | Mẫu truy cập phù hợp | Đọc dữ liệu | Thời gian lưu tối thiểu | Dung lượng tính phí tối thiểu/object |
|---|---|---|---|---|
**Standard** | Truy cập thường xuyên, cần phản hồi ngay | Real-time | Không có | Kích thước thực |
**Infrequent Access (IA)** | Thỉnh thoảng đọc, vẫn cần truy cập ngay | Real-time, có thể có retrieval fee | **30 ngày** | **64 KB** |
**Archive** | Hiếm đọc, có thể chờ khôi phục hoặc mua direct read | Restore khoảng **1 phút**; direct read nếu bucket bật tính năng | **60 ngày** | **64 KB** |
**Cold Archive** | Rất hiếm đọc, chấp nhận chờ theo giờ | Phải restore, khoảng **1–12 giờ** tùy ưu tiên | **180 ngày** | **64 KB** |
**Deep Cold Archive** | Lưu rất lâu, rất hiếm đọc, chấp nhận chờ dài | Phải restore, khoảng **12 hoặc 48 giờ** | **180 ngày** | **64 KB** |

Các mốc đọc là **ước lượng theo tài liệu**, không phải SLA độ trễ cho mọi object và mọi thời điểm. Các class lạnh có thể rẻ hơn trên **giá lưu trữ/GB-tháng** nhưng phát sinh **phí retrieval/request**, và restore Cold/Deep Cold còn có chi phí temporary replica. Một object nhỏ 1 KB ở IA/Archive/Cold/Deep Cold vẫn tính phần dung lượng tối thiểu tương đương **64 KB**.

### 3.1. Standard — dữ liệu nóng

Standard là class mặc định khi upload nếu không chỉ định class khác. Đây là lựa chọn cho ảnh/logo, CSS/JS, tài liệu đang được truy cập nhiều, sản phẩm media mới xuất bản, dữ liệu có tần suất đọc chưa rõ hoặc bất kỳ workload nào yêu cầu real-time mà không muốn điều phối restore.

- Không có thời gian lưu trữ tối thiểu như IA/Archive.
- Tính dung lượng theo kích thước thực của object.
- Hỗ trợ **LRS hoặc ZRS** ở region phù hợp.
- Lưu trữ có thể đắt hơn lớp lạnh, nhưng tránh retrieval charge đặc thù của những class lạnh.

Không nên chuyển dữ liệu đang phục vụ giao diện khách hàng sang Archive chỉ vì hiện tại cache CDN có HIT cao: khi cache bị miss, purge hoặc deploy, origin vẫn cần trả ảnh/tệp kịp thời.

### 3.2. Infrequent Access (IA) — ít đọc nhưng cần ngay

IA phù hợp dữ liệu ít được lấy lại nhưng khi cần thì phải trả về ngay: backup gần đây, tài liệu kế toán có thể truy cập theo yêu cầu, ảnh cũ ít được xem hoặc hồ sơ lưu giữ cần truy xuất không phải qua restore job.

- **Real-time access**, nhưng **đọc dữ liệu có phí retrieval** bên cạnh phí request/traffic thông thường.
- **Minimum storage duration 30 ngày**: xóa hoặc chuyển class quá sớm vẫn có khoản phí cho thời gian còn thiếu.
- **Minimum billable size 64 KB/object**: hàng triệu object rất nhỏ có thể khiến dung lượng tính phí lớn hơn dữ liệu thực nhiều lần.
- Hỗ trợ **LRS và ZRS** khi region có khả năng tương ứng.

IA không phải phương án tốt chỉ vì “ít truy cập” nếu object chỉ sống 2–7 ngày hoặc được đọc đi đọc lại trong đợt cao điểm. Khi dữ liệu được truy cập nhiều lần, phí retrieval có thể làm tổng chi phí cao hơn Standard.

### 3.3. Archive — dữ liệu lưu lâu, có lựa chọn đọc trực tiếp

Archive dùng cho media cũ, bản ghi tài chính, tài liệu pháp lý, ảnh nghiên cứu hoặc log dài hạn không thường xuyên tra cứu. Class này có:

- **Minimum storage duration 60 ngày**, **64 KB/object**.
- Mặc định đọc qua **restore** để tạo bản tạm thời có thể truy cập; thời gian phục hồi thường khoảng **1 phút**.
- **Archive Direct Read** cho phép truy cập object Archive chưa restore theo thời gian thực **nếu tính năng được bật cho bucket**; cách này có phí retrieval theo chính sách riêng.
- Hỗ trợ **LRS và ZRS** ở nơi triển khai phù hợp.

Không đánh đồng “Archive có thể direct read” với “Archive lúc nào cũng giống Standard”. Chức năng direct read phải bật và có giới hạn/biểu phí khác; với lưu lượng đọc tăng, Standard hoặc IA có thể kinh tế hơn.

### 3.4. Cold Archive — dữ liệu lạnh có RTO theo giờ

Cold Archive phù hợp bản sao lưu dài hạn, video gốc ít dùng, hồ sơ tuân thủ hoặc dữ liệu phục vụ khôi phục định kỳ hiếm hoi.

- **Minimum storage duration 180 ngày**, **64 KB/object**.
- **Không hỗ trợ Archive Direct Read**: phải gọi restore trước khi tải/đọc dữ liệu.
- Có các mức ưu tiên restore: **Expedited** thường trong 1 giờ, **Standard** khoảng 2–5 giờ, **Bulk** khoảng 5–12 giờ.
- Có **phí yêu cầu restore, phí retrieval theo dung lượng và phí temporary restored replica** theo biểu phí.
- Class này theo tài liệu hỗ trợ **LRS**, không được suy ra có ZRS chỉ vì Standard trong cùng bucket dùng ZRS.

Nếu API cần phản hồi trong 200 ms, Cold Archive không phù hợp làm nguồn dữ liệu duy nhất. Thiết kế phải có tầng dữ liệu nóng hoặc workflow request-then-restore được chấp nhận.

### 3.5. Deep Cold Archive — dữ liệu cực lạnh

Deep Cold Archive dùng cho dữ liệu cần giữ rất lâu và hiếm hoặc gần như không bao giờ truy xuất: tài liệu pháp lý ít thay đổi, historical research data, dữ liệu lưu trữ tuân thủ hoặc bản sao lưu cấp cuối.

- **Minimum storage duration 180 ngày**, **64 KB/object**.
- Phải restore trước khi đọc; ưu tiên **Expedited** thường khoảng 12 giờ hoặc **Standard** khoảng 48 giờ.
- Có phí retrieval request, retrieval capacity và temporary replica; cần xét hạn mức/khối lượng restore ở region.
- **LRS** theo mô tả sản phẩm tại thời điểm đối chiếu.

Deep Cold Archive **không phù hợp** làm bucket mặc định cho tệp mới mà ứng dụng thường đọc. Chỉ chọn khi yêu cầu khôi phục cho phép chờ đến vài ngày và chi phí truy xuất đã được đưa vào mô hình TCO.

## 4. Trục nóng → lạnh và quyết định đầu tiên

```mermaid
flowchart LR
    HOT["Standard<br/>Real-time, đọc thường xuyên"]
    WARM["IA<br/>Real-time, ít đọc"]
    ARCH["Archive<br/>Restore ~1 phút hoặc direct read"]
    COLD["Cold Archive<br/>Restore theo giờ"]
    DEEP["Deep Cold Archive<br/>Restore 12/48 giờ"]
    HOT -->|"Dữ liệu bớt truy cập"| WARM
    WARM -->|"Lưu dài hơn"| ARCH
    ARCH -->|"Hiếm truy xuất"| COLD
    COLD -->|"Cực hiếm truy xuất"| DEEP
```

Sơ đồ biểu diễn **phương án thiết kế thông thường**; không có nghĩa mọi chuyển đổi giữa các class hoặc redundancy mode đều được hỗ trợ trong mọi region. Lifecycle có các đường chuyển được phép theo LRS/ZRS và điều kiện tối thiểu; việc chuyển ngược từ lạnh về nóng có thể phải dùng `CopyObject`, restore hoặc cách khác theo tài liệu.

### 4.1. Sáu câu hỏi quyết định

1. **Tần suất đọc:** object được GET bao nhiêu lần mỗi tuần/tháng/quý? Một object ít đọc không đại diện cho tổng bucket.
2. **Mức độ khẩn cấp:** dữ liệu cần trả ngay hay chờ 1 phút, 5 giờ hoặc 48 giờ vẫn chấp nhận?
3. **Tuổi thọ dự kiến:** object tồn tại vài ngày, vài tháng hay nhiều năm? Có thể bị delete/overwrite trước thời gian lưu tối thiểu không?
4. **Kích thước và số lượng:** có hàng triệu file nhỏ dưới 64 KB không?
5. **Yêu cầu chịu lỗi:** cần LRS hay ZRS, cần phục hồi khi mất một zone, có nhu cầu cross-region DR không?
6. **Tổng chi phí:** storage + operations + retrieval + restore + temporary replica + traffic + lifecycle + backup/monitoring bằng bao nhiêu?

Một quy tắc mở đầu hợp lý là **Standard khi chưa chắc access pattern**; đo thực tế rồi chuyển bằng lifecycle, thay vì khóa ngay dữ liệu mới vào lớp phục hồi chậm.

## 5. Tần suất truy cập không phải tiêu chí duy nhất

| Nhóm object | Tần suất thực tế | RTO đọc tối đa | Thời gian giữ | Class ứng viên |
|---|---|---|---|---|
Ảnh sản phẩm đang bán | Nhiều lần/ngày | Vài chục–vài trăm ms ở đường ứng dụng | Còn sản phẩm | Standard + CDN |
Ảnh sản phẩm đã ngừng bán | Có thể vài lần/tháng | Vẫn phải có ngay khi khách mở trang cũ | Nhiều tháng | Standard hoặc IA sau khi đo phí |
PDF hóa đơn năm trước | Ít đọc | Có thể cần tải ngay khi khách yêu cầu | Theo chính sách kế toán | IA nếu ít đọc và object đủ lớn |
Log tháng trước | Một vài lần khi điều tra | Có thể chờ phút | 6–12 tháng | IA hoặc Archive |
Backup cũ dùng khi diễn tập DR | Rất hiếm | RTO tính bằng giờ | 1–3 năm | Archive/Cold Archive theo RTO |
Tài liệu tuân thủ lâu dài | Gần như không bao giờ | Chờ 48 giờ được chấp nhận | Nhiều năm | Deep Cold Archive, kiểm soát retention |
Tệp tạm của job import | Được tạo và xóa sau 1 ngày | Real-time khi job chạy | 24 giờ | Standard, lifecycle expiration |
10 triệu JSON nhỏ 2 KB | Ít đọc | Tùy use case | Nhiều tháng | Cân nhắc Standard hoặc đóng gói logic trước khi chuyển IA |

Tần suất là **theo object**, không chỉ tổng GET trên bucket: trong một bucket ảnh, 1% ảnh có thể chiếm 90% lượt đọc. Do đó rule theo **prefix/tag/last-access** hoặc cách phân loại riêng thường tốt hơn áp một chính sách “mọi ảnh sau 30 ngày thành Cold Archive”.

### 5.1. Phân biệt access latency và application latency

Standard/IA có thể phục vụ object theo thời gian thực, nhưng thời gian phản hồi end-to-end còn phụ thuộc region, endpoint, TLS, mạng người dùng, kích thước object và CDN. Archive/Cold/Deep Cold có thêm **giai đoạn chuẩn bị dữ liệu** khi chưa restored. Giá thấp của lớp lạnh không làm truy vấn database hoặc HTTP của Spring Boot nhanh hơn.

### 5.2. Durability, availability và redundancy

**Durability** là xác suất dữ liệu không bị mất, **availability** là khả năng đọc/ghi khi cần; chúng không đồng nghĩa. OSS có:

- **LRS (Locally Redundant Storage):** nhiều bản sao trong cùng zone; hỏng cả zone có thể khiến dữ liệu tạm thời không thể truy cập.
- **ZRS (Zone Redundant Storage):** lưu dữ liệu qua nhiều zone trong một region, theo kiểu dual-zone hoặc multi-zone được sản phẩm hỗ trợ; nâng khả năng chống lỗi một zone.
- **Standard, IA, Archive** có hỗ trợ ZRS/LRS theo region và điều kiện tương ứng.
- **Cold Archive, Deep Cold Archive** được tài liệu công bố với LRS. Chuyển từ Archive ZRS xuống Cold Archive có thể làm thay đổi mức redundancy; phải duyệt rủi ro trước khi đặt lifecycle.

ZRS **không phải backup xuyên region** hoặc bảo vệ tuyệt đối trước xóa nhầm, sửa nội dung sai hay account compromise. Nhiều lớp storage class còn cần versioning, Object Lock/WORM, backup độc lập và quyền RAM chặt khi dữ liệu có giá trị.

## 6. Cấu hình storage class: bucket mặc định và class của object

Khi tạo bucket trong OSS console, có lựa chọn **storage class mặc định** (thường là Standard) và redundancy type. Class mặc định của bucket được cấu hình lúc tạo, **không thể trực tiếp đổi default bucket storage class sau đó** theo tài liệu tạo bucket cập nhật năm 2026. Tuy nhiên, object bên trong vẫn có thể thuộc class khác nhờ:

- Khi upload, truyền header `x-oss-storage-class` tương ứng nếu API/method hỗ trợ.
- Chuyển class cho object bằng **`CopyObject`** với tham số storage class hợp lệ và điều kiện nguồn đích.
- Cấu hình **lifecycle rule** để OSS chuyển class tự động sau một thời gian hoặc theo last-access.

Ví dụ cấu trúc đối tượng:

```text
Bucket: commerce-objects-prod
  public/images/new/product-42.webp         -> Standard
  private/invoices/2026/order-10021.pdf      -> IA
  logs/access/2026/08/01/part-001.gz         -> Archive
  backups/monthly/2025-12.tar.gz             -> Cold Archive
  retention/2018/contracts/year-2018.tar     -> Deep Cold Archive
```

Đây là ví dụ **phân loại theo mục đích**, không phải lời khuyên tất cả ảnh cũ hay hóa đơn cần ở đúng class trên. Class gắn vào **object**, không tự động sinh ra từ tên folder; một prefix có thể chứa object khác class.

Khi OSS bucket bật versioning, mỗi version có thể có tuổi và class riêng. Ghi đè object key bằng một version mới không đồng nghĩa các noncurrent versions tự biến mất hoặc không tiếp tục tính phí.

## 7. Lỗi kinh tế lớn nhất: object nhỏ và thời gian tối thiểu

### 7.1. Tối thiểu 64 KB/object

Với IA, Archive, Cold Archive và Deep Cold Archive, dung lượng tính phí tối thiểu là **64 KB mỗi object**. Với Standard, tính theo kích thước thực.

Ví dụ một triệu tệp JSON nhỏ, mỗi tệp **4 KiB**:

```text
Tổng dữ liệu thực:
  1.000.000 × 4 KiB = 3,815 GiB (xấp xỉ)

Dung lượng tính phí tối thiểu của các class IA/cold:
  1.000.000 × 64 KiB = 61,035 GiB (xấp xỉ)

Tỷ lệ phình: 64 / 4 = 16 lần
```

Một class có giá/GB-tháng thấp hơn Standard vẫn có thể đắt hơn đối với nhóm object nhỏ như trên. Cần tính cả số lượng request khi tạo, tải, chuyển và xóa object.

**Có thể đóng gói file nhỏ?** Với dữ liệu như log cũ hoặc JSON lịch sử thường chỉ khôi phục cả lô, đóng gói thành Parquet/JSONL/compressed tar có thể giảm số object và chi phí. Nhưng phải giữ manifest, index, checksum và quyền truy cập; nếu nghiệp vụ cần đọc ngẫu nhiên từng phần tử với độ trễ thấp, đóng gói một file lớn có thể tăng chi phí đọc/khôi phục.

### 7.2. Thời gian lưu tối thiểu và phí chuyển/xóa sớm

| Class | Minimum storage duration | Tình huống dễ bị tính phí |
|---|---|---|
Standard | Không có | Không có early-deletion charge theo class |
IA | 30 ngày | Đổi class hoặc xóa sau 5 ngày |
Archive | 60 ngày | Xóa/chuyển sau 20 ngày |
Cold Archive | 180 ngày | Di chuyển sang lớp khác sau 90 ngày |
Deep Cold Archive | 180 ngày | Xóa sau 30 ngày vì test nhầm |

Ví dụ: một object 1 GiB được chuyển vào IA rồi xóa sau **10 ngày**. Ngoài phí đã phát sinh 10 ngày, hệ thống còn tính phần còn thiếu để đáp ứng **30 ngày** tối thiểu, theo quy tắc sản phẩm. Việc xóa object **không đồng nghĩa** ngừng mọi nghĩa vụ tính phí cho thời gian lưu tối thiểu.

Đây là lý do không nên thiết lập lifecycle theo cảm tính, chẳng hạn Standard ngày 10 → IA ngày 20 → Archive ngày 25: IA mới tồn tại khoảng 5 ngày đã bị chuyển tiếp, dễ phát sinh khoản phí cho 25 ngày chưa đáp ứng minimum duration.

## 8. Lựa chọn class cho từng đối tượng: ma trận thiết kế

| Yêu cầu | Ưu tiên chính | Mẫu lựa chọn | Điều cần đo |
|---|---|---|---|
Tải ảnh sản phẩm với CDN | Read real-time và giảm origin latency | Standard | CDN HIT/MISS, OSS GET, egress |
PDF hợp đồng còn được tra cứu | Real-time retrieval dù đọc ít | IA sau thời gian ổn định | Số lần GET/tháng, retrieval GB |
Log gần đây để quan sát | Search/incident response ngay | Standard hoặc IA | Thời gian điều tra và khả năng query |
Log quá hạn truy vấn thường xuyên | Có thể chờ ~1 phút | Archive | Nhu cầu restore/batch retrieval |
Backup định kỳ hiếm khi restore | RTO theo giờ | Cold Archive | Restore time, bandwidth và phí |
Lưu trữ compliance lâu năm | Chờ 12–48 giờ | Deep Cold Archive | Retention, WORM, kiểm thử restore |
Tệp trung gian job kéo dài 24 giờ | Phải đọc ngay và xóa sớm | Standard | Lifetime, số request |
Hàng triệu object dưới 64 KB | Tránh minimum-billable inflation | Standard hoặc đóng gói trước tiering | Object-size histogram |
User download lịch sử không dự đoán | Cần sẵn sàng nhanh | IA hoặc Standard, lifecycle last-access | Số GET/GB và freshness của access log |

Không đưa giá/GB-month cố định vào ma trận vì thay đổi theo region, redundancy, ngày và hợp đồng. Đối với dữ liệu quan trọng, **bảo mật và RTO** phải được kiểm tra trước khi tối ưu giá lưu trữ.

## 9. Mô hình chi phí: không chỉ có giá lưu trữ/GB-tháng

Các nhóm chi phí cần đưa vào quyết định gồm:

| Khoản phí | Điều gì kích hoạt? | Vì sao ảnh hưởng lựa chọn tier? |
|---|---|---|
**Storage capacity** | Số GB được lưu theo class, thời gian, LRS/ZRS | Lớp lạnh thường có đơn giá lưu trữ thấp hơn |
**Minimum billable size** | Object IA/Archive/Cold/Deep nhỏ hơn 64 KB | Hàng triệu object nhỏ tạo dung lượng tính phí lớn |
**Minimum storage duration** | Xóa hoặc chuyển class trước mốc 30/60/180 ngày | Có thể bị tính khoản dung lượng cho thời gian còn thiếu |
**PUT/COPY/GET/LIST request** | Upload, download, list, metadata và các thao tác API | Mỗi lớp có giá request khác nhau |
**Data retrieval** | Đọc IA, restore Archive/Cold/Deep hoặc Archive Direct Read | Đọc nhiều có thể làm lớp lạnh đắt hơn Standard |
**Restore request** | Gửi yêu cầu restore dữ liệu đã đóng băng | Đặc biệt quan trọng với số object nhiều |
**Temporary restored replica** | Bản tạm được tạo khi restore Cold/Deep Cold | Bị tính song song với bản lưu ở class lạnh |
**Network egress** | Truyền ra Internet hoặc các đường mạng bị tính phí | Phí tải dữ liệu không biến mất khi đổi storage class |
**Lifecycle transition/deletion** | Rule tự chuyển/xóa object | Có thể tính request phí ngay cả khi rule không có phí cấu hình |
**CDN/processing/replication/log** | Cache, xử lý ảnh, cross-region, access log, CRR | Cần tính TCO của toàn bộ kiến trúc |

### 9.1. Công thức khái niệm

Với một nhóm object cùng class trong một khoảng thời gian:

```text
Total cost
  ≈ Billable storage GB × Storage rate × Time
   + Request count × Request price
   + Retrieved GB × Retrieval price
   + Restore request/retrieval charges (nếu có)
   + Temporary replica storage (nếu có)
   + Early-deletion/minimum-duration charges (nếu có)
   + Internet/network transfer
   + Extra services (CDN, processing, cross-region replication, logs)

Billable storage size:
  Standard: kích thước object thực
  IA, Archive, Cold Archive, Deep Cold Archive:
    max(kích thước object, 64 KB) cho từng object
```

**Không lấy giá giả định làm đơn giá thật.** Một bài toán học tập có thể giả sử Standard là 0,020 USD/GB-tháng, IA là 0,010 USD/GB-tháng và phí retrieval IA là 0,010 USD/GB đọc. Với 100 GB dữ liệu và một lần đọc toàn bộ/tháng:

```text
Ví dụ số giả định — KHÔNG phải giá Alibaba Cloud:
  Standard storage: 100 × 0,020 = 2,00 USD/tháng
  IA storage:       100 × 0,010 = 1,00 USD/tháng
  IA retrieval:     100 × 0,010 = 1,00 USD cho một lần đọc hết
  IA tổng:          2,00 USD (chưa tính requests/network)

  Nếu đọc toàn bộ hai lần:
    IA = 1,00 + 2 × 1,00 = 3,00 USD
    Standard = 2,00 USD
```

Bài toán cho thấy **điểm hòa vốn phụ thuộc số GB được lấy thực**, chứ không chỉ tổng số lần GET. Đọc 1% của object khác với tải lại toàn bộ; với Archive Direct Read còn cần xem cách dịch vụ tính dung lượng theo **Range** tại lúc yêu cầu được thiết lập.

### 9.2. Dùng dữ liệu thực để tìm điểm hòa vốn

1. Lấy số GB lưu trung bình, **phân bố kích thước object** và độ tuổi của dữ liệu.
2. Phân nhóm theo prefix, owner và use case; tìm GET/GET-range, số byte thực sự được trả.
3. Ghi các yêu cầu RTO, truy xuất khẩn, SLO khách hàng và số lần diễn tập DR.
4. Lấy bảng giá **cùng region, cùng redundancy, cùng kỳ billing** và các request/retrieval tiers.
5. Tính chi phí dự kiến theo từng class, cả trường hợp bình thường và một sự kiện đọc hàng loạt.
6. Trừ/đối chiếu lợi ích với chi phí chuyển tier, temporary replica, request, backup, replication và giám sát.
7. Chọn class, triển khai thử, theo dõi hóa đơn thực tế và sửa giả định khi tải khác dự kiến.

### 9.3. Điều gì xảy ra khi phục hồi 100 TB dữ liệu rất lạnh?

Một sự kiện DR có thể bất ngờ đọc khối lượng Cold/Deep Cold rất lớn. Chi phí không chỉ là phí restore theo GB: còn có quota/phân bổ tốc độ restore, chờ đợi 1–48 giờ, dữ liệu tạm thời, egress, ECS để xử lý và thời gian vận hành. Nếu RTO chỉ 2 giờ, **Deep Cold Archive không thể là bản duy nhất của dữ liệu cần dùng ngay**; cần lớp nóng/backup thứ hai hoặc thiết kế DR khác.

## 10. Archive Direct Read và cơ chế restore phải được phân biệt

**Archive Direct Read** là tính năng ở cấp bucket cho phép đọc các object ở class **Archive** chưa khôi phục, không cần gọi `RestoreObject` trước. Đặc điểm quan trọng:

- Chỉ áp dụng **Archive**, không áp dụng **Cold Archive/Deep Cold Archive**.
- Cần bật cấu hình **Real-time Access of Archive Objects** cho bucket theo sản phẩm.
- Có **phí Archive Direct Read retrieval capacity** riêng, thường cao hơn lối restore-then-read cho một lần đọc dữ liệu lớn.
- Tài liệu cho phép các thao tác như `GetObject`, `CopyObject` và một số hình thức xử lý ảnh khi tính năng bật.
- Giá trị `archive_direct_read_size` trong OSS access log có thể giúp theo dõi dung lượng truy cập theo direct read.

Ví dụ: khách hàng tải lại một video cũ thuộc Archive mà trang web cần đáp ứng ngay. Có thể đánh giá Archive Direct Read, nhưng nếu nhiều lượt tải liên tục, chi phí retrieval có thể vượt lợi ích từ đơn giá storage thấp. Cách khác là copy/promote nội dung về Standard hoặc đặt bản phục vụ public ở tier nóng, giữ bản lưu trữ ở Archive.

### 10.1. Đọc theo Range cũng có tác động hóa đơn

Theo tài liệu Archive Direct Read, dung lượng tính phí được xác định theo byte range yêu cầu ở thời điểm kết nối HTTP được thiết lập. Client chủ động ngắt kết nối sớm **không nhất thiết giảm** lượng được tính phí cho range đó. Ví dụ yêu cầu 100 MB nhưng chỉ dùng 1 KB không biến hóa đơn retrieval thành 1 KB. Với xử lý ảnh, dung lượng được tính có thể dựa trên object ảnh gốc chứ không chỉ ảnh output nhỏ.

Do đó phải đo request patterns, Range, cách player media hoạt động và response được cache tại CDN trước khi dùng Archive Direct Read cho người dùng cuối.

## 11. RestoreObject: trạng thái, thời gian chờ và phí

Với các object đóng băng, **restore không chuyển storage class**. Nó tạo **bản sao có thể đọc trong một khoảng thời gian**, rồi bản sao hết hạn và object quay về trạng thái chưa restore.

```mermaid
stateDiagram-v2
    [*] --> Frozen
    Frozen --> Restoring: RestoreObject
    Restoring --> Restored: Bản sao tạm đã sẵn sàng
    Restored --> Frozen: Hết thời hạn bản sao
    Frozen --> [*]: Object bị xóa theo chính sách
```

| Class | Restore priority | Thời gian thường gặp | Thời gian bản tạm có thể đọc |
|---|---|---|---|
Archive | Mặc định | Khoảng 1 phút | **1–7 ngày** |
Cold Archive | Expedited | Trong khoảng 1 giờ | **1–365 ngày** |
Cold Archive | Standard | Khoảng 2–5 giờ | **1–365 ngày** |
Cold Archive | Bulk | Khoảng 5–12 giờ | **1–365 ngày** |
Deep Cold Archive | Expedited | Khoảng 12 giờ | **1–365 ngày** |
Deep Cold Archive | Standard | Khoảng 48 giờ | **1–365 ngày** |

### 11.1. Giao thức bất đồng bộ

1. Đọc metadata của object để biết **storage class** và trạng thái restore.
2. Nếu dữ liệu đang frozen, yêu cầu `RestoreObject` với thời gian duy trì bản tạm và priority phù hợp.
3. Lần đầu có thể nhận **HTTP 202 Accepted**: nghĩa là đã nhận yêu cầu, **không có nghĩa object đã đọc được ngay**.
4. Trong thời gian restoring, kiểm tra trạng thái định kỳ với backoff; yêu cầu trùng cùng priority có thể nhận **409 Conflict**, cần xử lý như trạng thái nghiệp vụ thay vì tạo vô hạn job.
5. Khi restored, đọc object bằng `GetObject` theo permission hợp lệ.
6. Khi bản sao tạm hết hạn, object lại frozen; một lượt đọc mới có thể cần restore lại.

```mermaid
sequenceDiagram
    autonumber
    participant U as Người dùng
    participant API as Spring Boot API
    participant OSS as Alibaba Cloud OSS
    participant JOB as Worker kiểm tra restore
    U->>API: GET /documents/old-42
    API->>OSS: HEAD/GetObjectMetadata
    OSS-->>API: Cold Archive, chưa restored
    API->>OSS: RestoreObject (priority, days)
    OSS-->>API: 202 Accepted
    API-->>U: 202 + trạng thái PENDING và URL kiểm tra
    JOB->>OSS: Poll restore status theo backoff
    OSS-->>JOB: Restoring
    JOB->>OSS: Poll lần tiếp
    OSS-->>JOB: Restored
    U->>API: GET /documents/old-42 (sau khi sẵn sàng)
    API->>OSS: GetObject
    OSS-->>API: Content
    API-->>U: Download hoặc signed URL có kiểm soát
```

Sơ đồ là thiết kế ứng dụng; `/documents/old-42` là route ví dụ, không phải OSS API. Nếu triển khai workflow thực tế, cần queue/job idempotent, timeout, khả năng resume, bảo mật quyền đọc, audit và thông báo người dùng.

### 11.2. Thời gian restore không phải là thời gian download

Một object Cold Archive được restored sau 3 giờ vẫn phải **truyền dữ liệu** từ OSS tới nơi xử lý. Với file 100 GB, đường truyền từ OSS, băng thông mạng, chi phí egress và tốc độ ứng dụng tiếp tục quyết định tổng thời gian “người dùng nhận được file”. Khi lập **RTO**, cộng cả restore queue + data transfer + verify checksum + khởi chạy hệ thống.

### 11.3. Phí temporary replica

Với **Cold Archive/Deep Cold Archive**, bản sao restored thường bị tính **phí dung lượng tạm thời** song song với bản gốc trong lớp lạnh. Đặt replica validity 365 ngày cho một lượt đọc duy nhất có thể lãng phí đáng kể. Chọn thời gian phù hợp, ví dụ 1–3 ngày cho lần tải một lần hoặc dài hơn nếu người dùng cần nhiều lượt đọc trong cùng chiến dịch.

Ngược lại, đặt hiệu lực quá ngắn khiến object bị frozen rồi phải restore lại nhiều lần, tạo độ trễ và phí bổ sung. Cần chọn thời gian theo kiểu truy xuất dự đoán được.

## 12. Lifecycle rules: chuyển lớp theo tuổi object

**Lifecycle** cho phép chuyển object sang class lạnh hoặc xóa object tự động theo rule. Các bộ phận chính của rule:

| Thành phần | Chức năng | Ví dụ |
|---|---|---|
**Filter** | Chọn object theo prefix, tag hoặc kích thước | `logs/app/`, tag `retention=long`, size ≥ 64 KB |
**Clock** | Mốc last-modified hoặc last-access | Sau 30 ngày kể từ sửa lần cuối |
**Transition** | Chuyển object sang class khác | Standard → IA |
**Expiration** | Xóa sau thời gian lưu được cho phép | Xóa log test sau 30 ngày |
**AbortMultipartUpload** | Thu hồi part upload chưa hoàn tất | Dọn part rác sau 7 ngày |
**Status** | Enable/disable rule | Dừng trong quá trình thay đổi |

**Prefix là chuỗi bắt đầu object key**, không phải đường dẫn thư mục thật. Lifecycle theo tài liệu không hỗ trợ wildcard, suffix match hay regex. Prefix `logs/` không đồng nghĩa `*.log`, và prefix `prod` có thể match cả `production/...` lẫn `products/...` nếu đặt tên thiếu rõ ràng.

### 12.1. Ví dụ chuyển tầng hợp lệ theo minimum duration

Một tập backup đã nén lớn, không cần phục vụ real-time, với kế hoạch **giữ 900 ngày** (giả định đã được nghiệp vụ duyệt):

| Tuổi tính từ last-modified | Action | Thời gian tối thiểu ở class trước có thỏa? |
|---|---|---|
Ngày 0 | Upload Standard | Bắt đầu |
Ngày 30 | Chuyển IA | Standard không có minimum duration |
Ngày 120 | Chuyển Archive | IA đã ở 90 ngày ≥ 30 |
Ngày 240 | Chuyển Cold Archive | Archive đã ở 120 ngày ≥ 60 |
Ngày 450 | Chuyển Deep Cold Archive | Cold Archive đã ở 210 ngày ≥ 180 |
Ngày 900 | Xóa **chỉ nếu retention cho phép** | Deep Cold Archive đã ở 450 ngày ≥ 180 |

```mermaid
flowchart LR
    S["Day 0: Standard"]
    IA["Day 30: IA"]
    A["Day 120: Archive"]
    C["Day 240: Cold Archive"]
    D["Day 450: Deep Cold"]
    X["Day 900: Expiration nếu được phép"]
    S --> IA --> A --> C --> D --> X
```

**Đây là timeline mô hình**, không phải mã YAML của Alibaba Cloud có thể nhập trực tiếp. Trước khi áp dụng, phải kiểm tra đường chuyển được hỗ trợ cho redundancy type/region của bucket, mốc tính tuổi object, quy tắc xử lý versions và tính khả thi của restore theo RTO. Nếu pháp luật yêu cầu giữ dữ liệu 5 năm, **không** đặt rule xóa ở ngày 900.

### 12.2. Vòng thực thi là bất đồng bộ

OSS thường tải rule mới trong vòng **24 giờ**; sau đó job lifecycle chạy theo lịch hàng ngày, thường sau **00:00 UTC (08:00 UTC+8)**. Thời điểm object chuyển class không phải transaction đồng bộ ngay khi đồng hồ chạm đúng ngày. Với bucket cực lớn hoặc nhiều version, quá trình có thể kéo dài; không dùng lifecycle như bộ lập lịch cần chính xác tới giây.

Đặt rule expiration cần chú ý: **xóa có độ ưu tiên cao hơn transition** nếu nhiều rule cùng match. Ví dụ cả “ngày 365 chuyển IA” và “ngày 365 xóa” cùng đúng thì object có thể bị **xóa**. Đây là lỗi cấu hình có thể gây mất dữ liệu, không chỉ mất hiệu quả chi phí.

### 12.3. Thay đổi lifecycle qua API có thể ghi đè mọi rule

Theo tài liệu, thao tác `PutBucketLifecycle` từ SDK/API/ossutil **ghi đè toàn bộ cấu hình lifecycle hiện có**. Nếu muốn thêm một rule, trước tiên phải lấy toàn bộ rules hiện có, hợp nhất cấu hình mới, review rồi gửi toàn bộ lại. Không coi đây là API append một rule.

Quy trình thay đổi:

1. Query và lưu bản cấu hình hiện có dưới hệ thống IaC/version control được kiểm soát.
2. Kiểm tra prefix/tag/object-size filter, thứ tự ưu tiên, delete rule, minimum duration.
3. Review tác động tới current/noncurrent versions, Object Lock, retention và archive restore.
4. Apply trên bucket test, quan sát kết quả sau chu kỳ xử lý lifecycle.
5. Đưa lên production bằng change request; kiểm tra lại full rule set và hóa đơn.

Không tự sửa rule trong production chỉ để tiết kiệm vài phần trăm nếu chưa có **restore test** cho dữ liệu đích.

## 13. Last-modified vs last-access: chọn đúng đồng hồ

| Đặc điểm | Last-modified time | Last-access time |
|---|---|---|
Logic | Tuổi kể từ khi object được ghi/sửa | Bao lâu không được truy cập |
Đặc điểm dữ liệu phù hợp | Log, backup, báo cáo có vòng đời dễ dự đoán | Hình ảnh/tài liệu có độ phổ biến thất thường |
Cần access tracking | Không | Có |
Tự động chuyển IA về Standard sau truy cập | Không qua rule dạng này | Có tùy lựa chọn và điều kiện sản phẩm |
Expiration rule | Hỗ trợ | **Không** theo tài liệu lifecycle access-based |
Khả năng đi class lạnh sâu | Theo transition LRS/ZRS phù hợp | Có thêm điều kiện/quyền khi chuyển từ Standard/IA tới Archive/Cold/Deep |
Nguy cơ | Object cũ nhưng vẫn được xem thường xuyên bị chuyển lạnh | Tracker không chính xác tức thì; phí và rule phụ thuộc access |

**Last-modified:** hữu ích cho log “sau 30 ngày ít dùng, sau 180 ngày chỉ lưu để audit”, nhưng không phù hợp ảnh sản phẩm cũ bỗng nổi tiếng. Đừng để cách đặt tên file khiến “mọi object cũ” bị chuyển sâu bất kể traffic.

**Last-access:** cần bật tracking; OSS khởi tạo last-access của các object theo thời điểm kích hoạt tracking và thường cập nhật **bất đồng bộ trong 24 giờ**. Nếu cùng một object được truy cập nhiều lần trong ngày, hệ thống có thể ghi nhận lượt truy cập đầu trong chu kỳ, không phải mọi GET. Không dùng last-access này làm nhật ký chứng minh mỗi lần ai đọc dữ liệu.

Tài liệu cho phép khi last-access rule chuyển **Standard → IA**, có thể chọn tự đưa IA về Standard khi object được đọc lại. Nhưng không đồng nghĩa Archive/Cold/Deep sẽ tự trở lại Standard ngay khi người dùng GET; các tier đó cần restore hoặc chuyển class theo quy trình khác. Với chuyển last-access từ Standard/IA sang Archive/Cold/Deep, có tình huống cần **yêu cầu quyền qua support ticket** trước khi bật.

### 13.1. “Intelligent tiering” là một chính sách lifecycle, không phải mặc định class thứ sáu

Trong tài liệu hiện hành, OSS mô tả **Intelligent Tiering** thông qua **last-access-based lifecycle rules**. Đây không phải lý do để tự thêm “Intelligent” vào danh sách năm class Standard, IA, Archive, Cold Archive, Deep Cold Archive. Cần phân biệt **tính năng theo dõi/chuyển class** với **storage class của mỗi object**.

Nếu không có dữ liệu access đầy đủ, hãy bắt đầu với prefix rõ ràng và age-based rule đơn giản. Chỉ dùng last-access khi đã xác minh cách track, chi phí, promotion và tương tác với versioning.

## 14. Quyền, encryption, compliance và chống xóa nhầm

Đưa dữ liệu xuống tier lạnh không tự làm nó an toàn hơn. Bảo vệ OSS cần giữ **RAM policy, bucket policy, encryption, versioning, retention và audit** nhất quán.

| Lớp kiểm soát | Vai trò | Tác động tới storage class |
|---|---|---|
RAM least privilege | Giới hạn ai có quyền đọc, ghi, đổi class, restore và xóa | Tách quyền vận hành lifecycle khỏi quyền đọc dữ liệu |
Bucket policy/ACL | Kiểm soát truy cập object và bucket | Object IA/Archive vẫn có thể bị lộ nếu policy sai |
Encryption | SSE-OSS/SSE-KMS theo tính năng và yêu cầu | Mã hóa không thay thế quyền bucket/KMS |
Versioning | Giữ version trước khi overwrite/delete | Các version cũ vẫn chiếm dung lượng và có lifecycle riêng |
Object Lock / WORM | Giữ dữ liệu không bị sửa/xóa trong thời hạn bắt buộc | Không cho lifecycle expiration vượt quyền retention |
Access logs/ActionTrail | Quan sát request dữ liệu và thay đổi cấu hình | Phát hiện read/purge/copy/restore bất thường |
Cross-region replication/backup | Bản sao ở region khác nếu cần DR | Đọc/ghi, class/redundancy và chi phí bản sao phải được thiết kế riêng |

**Durability không phải backup:** một bucket ZRS có thể chống lỗi zone nhưng không tự khôi phục mọi object bị xóa bởi người có quyền hoặc thay đổi sai lifecycle. Với hóa đơn/tuân thủ, xác định yêu cầu lưu tối thiểu theo pháp lý trước khi cho phép `DeleteObject` hoặc expiration.

### 14.1. IAM cho workflow restore

Một worker chỉ phục hồi file đã được khách hàng ủy quyền cần những quyền tương ứng (ví dụ `oss:GetObject`, `oss:RestoreObject` và metadata permission liên quan) trên **prefix cụ thể**, không nên có `oss:*` toàn bucket. API/listing hoặc batch restore có thể cần `oss:ListObjects` với phạm vi phù hợp. Quyền đổi lifecycle của bucket là quyền quản trị riêng, nên tách khỏi role của ứng dụng.

Đặc biệt, request có quyền restore không đồng nghĩa có quyền xem mọi dữ liệu chứa trong object. Tầng ứng dụng vẫn phải kiểm tra **user nào được phép tải hóa đơn nào**, không dựa chỉ vào việc có signed URL hoặc biết object key.

### 14.2. Quyền và vòng đời khi object đã đóng băng

Một object Cold/Deep Cold bị frozen vẫn có metadata và có thể bị xóa nếu policy cho phép; việc “không đọc được ngay” **không bảo vệ object khỏi thao tác xóa**. Với dữ liệu pháp lý, dùng cơ chế WORM/retention được sản phẩm hỗ trợ, tách quyền ghi và quyền thay đổi retention, audit mọi lần điều chỉnh.

## 15. Quy trình triển khai trên OSS console theo phạm vi an toàn

Đây là **hướng dẫn thao tác theo thứ tự phụ thuộc**; tên menu và quota có thể thay đổi. Trước khi dùng production, kiểm tra account, region, bucket và quyền RAM cụ thể. Không dùng bucket chứa dữ liệu khách hàng thật làm môi trường thử chuyển tier hoặc xóa object.

### Bước 1 — Kiểm kê dữ liệu

Lập catalog các nhóm object gồm:

- Tên bucket/region và prefix/tag ứng dụng.
- Owner, loại dữ liệu, quyền truy cập, thời gian cần lưu và yêu cầu WORM.
- Số lượng object, kích thước trung vị/p95, tỷ lệ object nhỏ hơn **64 KB**.
- Dung lượng lưu, số lần đọc và byte tải/tháng, peak theo mùa.
- RTO truy xuất và nhu cầu restore hàng loạt trong sự cố.
- Yêu cầu LRS/ZRS, cross-region replication, backup và ngân sách.

Ví dụ đừng gom chung ảnh mới, avatar hiện tại, file log và backup vào một rule chỉ vì cùng bucket. Nếu có thể, chuẩn hóa prefix theo data domain ngay từ đầu để scope lifecycle và quyền IAM rõ ràng.

### Bước 2 — Tạo bucket test và chọn redundancy

Trong OSS console, chọn đúng region, tên bucket hợp lệ, **private ACL theo mặc định khi phù hợp**, storage class bucket mặc định và LRS/ZRS theo khả năng hỗ trợ. Bật encryption, versioning hoặc Object Lock/WORM nếu bài toán yêu cầu. Không suy ra bucket dùng ZRS thì object Cold Archive tự chuyển thành ZRS.

Khi test, nên chọn **Standard bucket** cho dữ liệu mới, sau đó upload object test theo prefix:

```text
demo/hot/image-v1.webp
demo/warm/invoice-0001.pdf
demo/archive/log-2026-10.gz
demo/cold/backup-2026-06.tar.gz
demo/deep/retention-2024.tar.gz
```

Mỗi file mẫu phải là dữ liệu giả, không chứa thông tin khách hàng hay secret. Ghi lại class, kích thước, last-modified, checksum và nguồn tải của từng object.

### Bước 3 — Thiết lập lifecycle với phạm vi hẹp

Trên OSS console, vào bucket → **Data Management → Lifecycle → Create Rule** theo giao diện hiện hành. Chọn **prefix cụ thể**, không chọn toàn bucket nếu chỉ thử một nhóm.

Ví dụ cấu hình mô tả dành cho **backup dài hạn**:

```yaml
# Desired state để review thiết kế.
# KHÔNG phải định dạng trực tiếp của Alibaba Cloud PutBucketLifecycle API.
rule_name: backup-long-retention-example
enabled: true
filter:
  prefix: "demo/backups/"
  minimum_object_size: "64KB"
clock: last-modified
transitions:
  - at_age_days: 30
    to_class: InfrequentAccess
  - at_age_days: 120
    to_class: Archive
  - at_age_days: 240
    to_class: ColdArchive
  - at_age_days: 450
    to_class: DeepColdArchive
expiration:
  at_age_days: 900
  only_if_retention_policy_allows: true
```

Chính sách này cố ý dùng thời gian giữa các tier vượt mức tối thiểu. **Không copy YAML trên vào console/API**; cần cấu hình theo biểu mẫu hoặc schema API thực tế. Với dữ liệu bắt buộc giữ nhiều năm, bỏ expiration hoặc đặt đủ thời hạn hợp pháp; prefix `demo/backups/` là ví dụ và có thể chưa tồn tại nếu chưa upload.

### Bước 4 — Kiểm tra kế hoạch thực thi

Trước khi bật:

1. Kiểm tra object nào match prefix/tag/size; có object production nằm ngoài ý muốn không?
2. Xem các rule khác có cùng match và có action **Delete** ưu tiên cao hơn không.
3. Kiểm tra mọi khoảng thời gian IA ≥ 30, Archive ≥ 60, Cold/Deep ≥ 180 ngày trước khi chuyển/xóa.
4. Kiểm tra khả năng đổi LRS/ZRS, RTO khi object sang tier lạnh và yêu cầu WORM.
5. Đối chiếu với versioning và các noncurrent versions; bảo đảm lifecycle không làm mất version cần phục hồi.
6. Ước tính fees: transition requests, storage size floor, retrieval, temporary replica và deletion phí sớm.

### Bước 5 — Kiểm thử trước khi mở rộng

Vì lifecycle thực thi theo ngày, không yêu cầu ngay lập tức sau Save. Dùng dữ liệu có tuổi phù hợp hoặc kiểm tra sau chu kỳ được dịch vụ chạy, đọc metadata/storage class của object và billing metrics. Không sửa timestamp giả để “ép” rule ở production nếu hành vi chưa được sản phẩm hỗ trợ.

### Bước 6 — Vận hành định kỳ

Theo dõi số object/GB theo class, tỷ lệ restore, chi phí truy xuất, bản sao temporary, lỗi lifecycle và mức độ phù hợp với access patterns mới. Đặt owner rõ ràng cho rule và phải có quy trình approval khi đổi từ IA/Archive sang Cold/Deep.

## 16. Ví dụ ossutil để kiểm tra và phục hồi object

Alibaba Cloud cung cấp **ossutil** để xem metadata và gọi các OSS API. Các lệnh dưới đây dùng **bucket/object giả định**, cần cấu hình quyền truy cập bằng phương thức credential được phê duyệt; không chèn AccessKey dài hạn vào lịch sử terminal.

### 16.1. Lệnh chỉ đọc thông tin

```bash
# Xem class bucket / metadata object qua ossutil.
ossutil stat oss://example-bucket
ossutil stat oss://example-bucket/demo/hot/image-v1.webp

# Xem lifecycle rules đang áp dụng (cần quyền oss:GetBucketLifecycle).
ossutil api get-bucket-lifecycle --bucket example-bucket

# Kiểm tra Archive Direct Read trên bucket.
ossutil api get-bucket-archive-direct-read --bucket example-bucket
```

Kết quả metadata của object thường thể hiện header `X-Oss-Storage-Class` hoặc trường storage class tương đương. Nếu object được versioning, kiểm tra đúng `version ID`; nhìn class của current version không đủ mô tả mọi version cũ.

Nếu CLI báo AccessDenied, xác minh **RAM quyền đọc metadata/bucket policy**; không vội gắn quyền quản trị toàn account.

### 16.2. Lệnh restore có khả năng phát sinh phí

Chỉ thực hiện trên object đã được phê duyệt và có quyền `oss:RestoreObject`:

```bash
# Ví dụ: phục hồi một object Cold Archive trong lab.
# Lệnh tạo tác vụ và có thể phát sinh phí retrieval/request/temporary replica.
# --tier Standard là mức ưu tiên restore, KHÔNG phải chuyển storage class sang Standard.
ossutil restore oss://example-bucket/demo/cold/backup-2026-06.tar.gz \
  --days 3 \
  --tier Standard

# Kiểm tra trạng thái object sau khi restore.
ossutil stat oss://example-bucket/demo/cold/backup-2026-06.tar.gz
```

**Phải xác minh version ossutil và cú pháp phù hợp trước khi chạy.** Lệnh `restore` không thay đổi class vĩnh viễn; `--days 3` xác định thời gian giữ bản tạm có thể đọc khi restoration hoàn tất. Khi làm batch hàng nghìn object, cần kiểm soát số task song song, quota theo region và ngân sách, không mở restore hàng loạt chỉ để “test nhanh”.

### 16.3. Phân biệt restore và copy đổi class

| Thao tác | Kết quả | Ảnh hưởng |
|---|---|---|
`RestoreObject` | Bản tạm đọc được, class gốc giữ nguyên | Restore latency, retrieval fee, temporary storage theo class |
`CopyObject` với class đích | Một object/bản dữ liệu với storage class mới theo điều kiện sản phẩm | Request/đọc/ghi và phí chuyển class; có thể cần restore nguồn lạnh |
Lifecycle transition | OSS tự đổi class khi rule đúng | Chạy theo lịch, request/billing và minimum duration |
Delete object | Xóa object/version theo chính sách | Mất dữ liệu nếu không có versioning/backup; có thể còn minimum duration charges |

Không coi việc `CopyObject` tạo class mới là “mở khóa tạm” giống restore. Nó có thể tác động metadata, ETag, encryption/ACL, versioning hoặc quyền tùy cách copy. Xác minh kết quả bằng metadata, checksum và bài test đọc sau chuyển.

## 17. Spring Boot: phối hợp tải object nóng và yêu cầu restore lạnh

Giả sử ứng dụng thương mại điện tử lưu:

- `products/public/`: ảnh sản phẩm ở Standard, phục vụ qua OSS/CDN.
- `invoices/customer/`: hóa đơn theo user, truy cập ít nhưng phải kiểm tra quyền nghiêm ngặt.
- `reports/history/`: báo cáo lịch sử có thể Archive.
- `backups/`: bản sao phục hồi theo giờ hoặc ngày; không phục vụ trực tiếp cho khách hàng.

### 17.1. Không tạo signed URL trước khi kiểm tra authorization

Một thiết kế API nên đi qua các bước:

1. Client gửi document ID, **không** tự quyết định OSS object key tuyệt đối.
2. Backend xác thực người dùng và kiểm tra quyền với document ID trong database.
3. Backend tìm bucket/key từ bản ghi nội bộ đáng tin cậy.
4. Backend hỏi metadata/storage class và trạng thái restore khi cần.
5. Nếu object hot/IA/restored: trả dữ liệu hoặc signed URL ngắn hạn đúng prefix/permission.
6. Nếu frozen: tạo job restore, trả `202 Accepted` cùng trạng thái, không giả vờ file có thể tải ngay.
7. Sau khi restore xong, client được phép yêu cầu lại; backend kiểm tra authorization **lần nữa** trước khi cấp đường tải.

```mermaid
flowchart TD
    REQ["GET /api/documents/{id}/download"]
    AUTH{"Đã đăng nhập và sở hữu tài liệu?"}
    META["Đọc OSS object metadata"]
    READY{"Object đọc được ngay?"}
    URL["Cấp signed URL ngắn hạn / stream"]
    RESTORE["Tạo restore job idempotent"]
    PEND["Trả 202 PENDING + polling URL"]
    DENY["Trả 403/404 theo chính sách"]
    REQ --> AUTH
    AUTH -- "Không" --> DENY
    AUTH -- "Có" --> META --> READY
    READY -- "Có" --> URL
    READY -- "Chưa" --> RESTORE --> PEND
```

### 17.2. Ví dụ pseudocode Java

Pseudocode dưới đây là **thiết kế nghiệp vụ**, không phải một file Java có thể biên dịch trực tiếp. Tên phương thức phải thay bằng API thực của OSS SDK/version đang dùng:

```java
// PSEUDOCODE — không phải chương trình chạy trực tiếp.
DownloadResult requestDownload(String userId, String documentId) {
    Document doc = repository.findById(documentId);
    authorization.requireReadableBy(doc, userId);

    // bucket/key phải lấy từ record tin cậy, không lấy nguyên từ client.
    ObjectMeta meta = ossClient.headObject(doc.bucket(), doc.key());

    if (meta.canReadImmediately()) {
        return DownloadResult.ready(
            signedUrlService.createShortLivedGetUrl(doc));
    }

    // Chỉ một restore job active cho mỗi object/version/priority khi phù hợp.
    RestoreJob job = restoreJobs.getOrStartIdempotently(
        doc.bucket(), doc.key(), doc.versionId());

    // Worker riêng gọi OSS RestoreObject và theo dõi completion.
    return DownloadResult.pending(job.id(), "RESTORING");
}
```

Trong Spring Boot production, có thể thiết kế `POST /api/documents/{id}/restore` tách `GET /download` để tránh một GET ngầm tạo job tốn phí. Với API quản trị, route phải có authentication, audit, rate limiting và quota restore. Ngăn người dùng không đủ quyền tạo nhiều restore request tới object dữ liệu nhạy cảm hoặc gây chi phí lớn.

### 17.3. Quy trình retry và thông báo

- Trả `202 Accepted` khi restore đang chạy, kèm job ID và trạng thái để client polling.
- Không polling OSS với tần suất mỗi 50 ms; dùng exponential backoff hoặc queue event được hỗ trợ.
- Xử lý các trạng thái `FROZEN`, `RESTORING`, `READY`, `FAILED`, `EXPIRED`, và idempotency khi client bấm tải liên tục.
- Thông báo người dùng về thời gian **ước lượng** và điều kiện chịu phí; không cam kết một giờ cứng cho Cold/Deep Cold.
- Giới hạn số lần thử, giám sát retry và cung cấp đường liên hệ khi dữ liệu cần phục hồi khẩn.

### 17.4. Tích hợp RAM role và tránh secret cố định

Spring Boot trên ECS nên dùng **instance RAM role** và SDK Credentials tool (hoặc cơ chế workload identity phù hợp ở ACK/SAE) để ký yêu cầu OSS. Không nhúng AccessKey vào source code, Java properties hoặc file user-data. Tách role của app chỉ đọc object khỏi role quản trị lifecycle và role phục hồi backup; ghi audit mọi yêu cầu restore và copy class.

## 18. Quan sát tần suất truy cập và chi phí thực tế

Nếu thiếu telemetry, việc chọn class chỉ là phỏng đoán. Thu thập từ OSS metrics, access logging/SLS, billing và ứng dụng theo **prefix/object family** thay vì chỉ tổng bucket.

| Tín hiệu | Nguồn/quan sát | Quyết định hỗ trợ |
|---|---|---|
Storage bytes per class | OSS/Billing/CloudMonitor khi có metric | Theo dõi dịch chuyển dữ liệu nóng/lạnh |
Object count và size histogram | Inventory/batch reporting | Phát hiện chi phí minimum 64 KB/object |
GET count và retrieved bytes | OSS access log/SLS hoặc metrics | Xác định Standard vs IA break-even |
Archive Direct Read bytes | `archive_direct_read_size` trong access log khi bật | Tìm direct read phí cao |
Restore requests và restore priority | OSS API/job logs, ứng dụng | Chi phí, p95 thời gian chờ, quota |
Temporary replica capacity | Billing của Cold/Deep Cold restore | Tìm bản tạm giữ quá lâu |
Lifecycle transitions, rule changes | OSS lifecycle, ActionTrail theo hỗ trợ | Phát hiện rule không chạy hoặc bị ghi đè |
Early deletion charges | Billing item chi tiết | Tìm rule chuyển/xóa trước minimum duration |
Network egress | OSS network/billing/CDN | Phân biệt retrieval fee và truyền dữ liệu |
Versioning/noncurrent capacity | Inventory/version list/billing | Dọn versions theo retention hợp lệ |
Incomplete multipart parts | OSS bucket/multipart reports | Dọn storage rác bằng lifecycle |
Errors/403/404 và restore failures | OSS logs + ứng dụng | Phân biệt quyền, class frozen và object không tồn tại |

### 18.1. Cảnh báo gợi ý

- **Phí retrieval vượt ngân sách** cho prefix IA hoặc Archive Direct Read: kiểm tra liệu dữ liệu đã nóng trở lại.
- **Nhiều restore object Cold/Deep trong một ngày**: có thể là job sai, sự cố hoặc data access pattern đã đổi.
- **Early-deletion fee tăng**: lifecycle chưa đáp ứng minimum duration hoặc dữ liệu bị xóa sớm.
- **Object count tăng nhanh hơn storage bytes**: khả năng có quá nhiều object nhỏ.
- **Dữ liệu đã chuyển sang tier lạnh nhưng hệ thống vẫn cần ngay**: phải đánh giá RTO, đưa bản hot về hoặc sửa rule.
- **Lifecycle rule bị thay đổi ngoài change window**: đối chiếu IAM và lịch sử IaC.
- **Khôi phục DR thử nghiệm không đạt RTO**: nâng tier phục hồi hoặc bổ sung replication/hot backup.

Không đưa tên tài liệu nhạy cảm, signed URL, AccessKey, token hoặc dữ liệu khách hàng vào alert payload hoặc log tổng hợp. Với thống kê chi phí, dùng bucket/prefix alias và nhóm nghiệp vụ được phép.

## 19. Case study: thiết kế OSS cho nền tảng học tập và bán hàng

### 19.1. Dữ liệu và yêu cầu

Một doanh nghiệp có các nhóm:

| Data domain | Dung lượng giả định | Hành vi | RTO yêu cầu |
|---|---|---|---|
Ảnh/video preview sản phẩm | 3 TB | Hàng trăm nghìn GET/ngày | Ngay |
Hóa đơn PDF của 12 tháng gần đây | 500 GB | Ít GET nhưng khách có thể yêu cầu bất kỳ lúc nào | Ngay |
Log cũ theo tháng | 10 TB | Chủ yếu phục vụ audit/điều tra | Vài phút đến vài giờ |
Backup DB hằng tháng | 6 TB | Phục hồi thử mỗi quý; khi sự cố cần càng sớm càng tốt | Dưới 6 giờ |
Media gốc cần lưu 7 năm | 40 TB | Rất ít truy xuất, theo quy trình có kế hoạch | 48–72 giờ |
Tệp import tạm | 100 GB/tháng | Tạo/xóa trong 1–3 ngày | Ngay khi còn job |

### 19.2. Phân tầng khởi đầu

- **Ảnh/video preview:** Standard, đặt CDN ở phía client để giảm truy vấn origin. Không chuyển tier lạnh theo tuổi file nếu sản phẩm cũ vẫn có thể bán chạy.
- **Hóa đơn:** có thể IA nếu kích thước và tần suất phù hợp, nhưng vẫn real-time. Phân quyền theo từng khách hàng, không dùng public ACL chỉ để tăng tốc.
- **Log:** Standard trong giai đoạn điều tra nóng, chuyển IA/Archive theo last-modified khi có lịch giữ và RTO rõ. Không chuyển log bảo mật đang cần SIEM tra cứu tức thời sang tier frozen.
- **Backup:** chọn Archive hoặc Cold Archive **sau** khi diễn tập restore và đo tổng thời gian tải/khởi chạy. Nếu bắt buộc dưới 6 giờ với sự cố diện rộng, Cold Archive standard restore 2–5 giờ **có thể chưa đủ headroom**; cân nhắc bản nóng bổ sung.
- **Media gốc 7 năm:** ứng viên Deep Cold Archive; bảo vệ WORM/retention, xác nhận restore 12–48 giờ theo workflow và LRS risk.
- **Tệp import tạm:** Standard, auto-expire khi nghiệp vụ cho phép; không dùng IA/Cold vì lifetime quá ngắn.

### 19.3. Một phép kiểm tra trước khi chọn IA cho hóa đơn

Hóa đơn thường là file nhỏ. Nếu 500 GB được tạo từ hàng triệu PDF kích thước rất nhỏ, minimum billable 64 KB có thể khiến IA kém hiệu quả. Trước quyết định, phải lấy **object count và size histogram**. Đồng thời, khách truy cập hóa đơn cần ngay nên Archive chưa bật Direct Read hoặc Cold/Deep là rủi ro trải nghiệm.

### 19.4. Kiểm tra RTO của backup

Một bản backup 2 TB Cold Archive ở priority Standard có thể tốn vài giờ restore, rồi còn phải tải dữ liệu tới compute, kiểm tra checksum, import DB và replay log. Nếu **RTO tổng** yêu cầu 4 giờ, chỉ nhìn con số “restore trong 2–5 giờ” đã cho thấy rủi ro không đạt. Giải pháp cần thêm backup nóng/replica hoặc chọn storage class có restore ngắn hơn; đừng coi việc hạ priority là miễn phí hiệu năng.

## 20. Bài thực hành: lifecycle và truy xuất dữ liệu lịch sử

### 20.1. Mục tiêu

Trong **account test**, tạo dữ liệu giả với Standard/IA/Archive và mô phỏng quyết định Cold/Deep Cold. Đọc metadata, so sánh tính phí tối thiểu, thiết kế lifecycle, thử một RestoreObject hợp lệ và xác minh rằng Spring Boot phải xử lý bất đồng bộ khi object bị frozen.

### 20.2. Điều kiện và giới hạn

- Dùng bucket test với **dữ liệu không nhạy cảm**, không chạm bucket production.
- Có RAM role/user được cấp đúng quyền quản lý object test, lifecycle test, restore test; không gắn quyền admin toàn account.
- Đặt budget và cảnh báo; hiểu rằng **đưa file vào IA/Archive rồi xóa sau vài phút vẫn có thể bị tính minimum duration**.
- Trước khi tạo object Cold/Deep Cold, cân nhắc chi phí và thời gian restore; có thể chỉ mô phỏng bằng bảng thay vì phát sinh phí thật.
- Đọc hạn mức/ràng buộc region và phiên bản ossutil/SDK.

### 20.3. Các bước

1. Tạo bucket test (Standard), chọn LRS/ZRS có chủ đích, gắn tag owner/environment.
2. Upload file giả kích thước **4 KiB, 100 KiB, 10 MiB**, theo các prefix test.
3. Dùng `ossutil stat` để ghi `X-Oss-Storage-Class`, `Content-Length`, last-modified và ID/version nếu có.
4. Tính dung lượng tính phí khi chuyển 1 triệu file 4 KiB sang IA so với Standard.
5. Xây bảng class selection từ tần suất GET giả định: 1 lần/ngày, 1 lần/tháng, 1 lần/quý, gần như không bao giờ.
6. Thiết kế rule last-modified với các mốc 30/120/240/450/900 ngày; giải thích tại sao từng khoảng thỏa minimum duration.
7. Trên bucket test, cấu hình rule với **prefix rất hẹp** hoặc review ở trạng thái disabled; đối chiếu toàn bộ rule set trước khi save.
8. Tạo object Archive test theo cách được phép, gọi restore, quan sát trạng thái từ frozen → restoring → restored; thử đọc sau khi sẵn sàng.
9. Kiểm tra Archive Direct Read ở bucket và **không bật** nếu bài tập chưa có mục tiêu/chi phí được duyệt.
10. Mô phỏng endpoint Spring Boot trả `202 PENDING` cho object chưa restored và `200/redirect signed URL` sau khi sẵn sàng và qua auth.
11. Truy vấn chi phí/usage theo class, vẽ bảng tổng storage + request + retrieval + temporary replica giả định.
12. Dọn đúng tài nguyên lab, kiểm tra remaining storage duration charges và multipart parts; lưu kết quả bài tập.

### 20.4. Mẫu bảng nộp bài

| Nhóm | Kết quả phải có |
|---|---|
Phân loại | Bảng 5 class và lý do lựa chọn |
Chi phí | So sánh Standard vs IA cho 1 triệu object nhỏ |
Minimum duration | Xác nhận 30/60/180 ngày và rule tránh phí sớm |
Restore | Trạng thái 202/READY và chi phí phát sinh có ghi nhận |
Lifecycle | Scope prefix/tag, đầy đủ rule set, thứ tự transition/delete |
RTO | Tính cả restore + transfer + verify + application startup |
Bảo mật | Role ít quyền, bucket private, không rò signed URL hoặc STS |
Quan sát | Các metric và alarm cần theo dõi trong production |

## 21. Các sai lầm phổ biến

| Nhận định sai | Cách hiểu đúng |
|---|---|
“Storage class chỉ ảnh hưởng đơn giá/GB.” | Nó còn ảnh hưởng retrieval, minimum duration, availability và thời gian restore. |
“Cold Archive đọc ngay như Standard.” | Cold/Deep Cold phải restore trước khi đọc. |
“Archive không bao giờ đọc trực tiếp được.” | Archive có Direct Read nếu tính năng bật và chấp nhận phí riêng. |
“Archive Direct Read dùng được cho Deep Cold.” | Chỉ áp dụng cho Archive, không cho Cold/Deep Cold. |
“IA là lý tưởng cho file tồn tại 3 ngày.” | IA có minimum duration 30 ngày, xóa/chuyển sớm vẫn chịu phí. |
“Mọi class tính đúng byte thực tế.” | IA/Archive/Cold/Deep có minimum 64 KB/object. |
“Một triệu JSON nhỏ chuyển sang IA chắc rẻ hơn.” | Minimum billable size có thể phình 16 lần hoặc hơn. |
“RestoreObject sẽ biến object thành Standard.” | Restore tạo **bản tạm**; storage class gốc không đổi. |
“HTTP 202 nghĩa là đã tải được object.” | 202 là nhận yêu cầu restore, job còn bất đồng bộ. |
“Replica tạm phục hồi Cold không có phí.” | Cold/Deep Cold có temporary replica storage fee theo thời gian giữ. |
“Giá thấp nhất luôn là Deep Cold.” | TCO có cả request, retrieval, restore, egress, RTO và khả năng phục hồi. |
“Lifecycle rule chạy ngay sau Save.” | Nạp và chạy bất đồng bộ theo lịch, thường cần thời gian. |
“Prefix hỗ trợ glob như `*.pdf`.” | Lifecycle filter không hỗ trợ wildcard/suffix/regex theo tài liệu. |
“PutBucketLifecycle chỉ thêm rule mới.” | Gọi API có thể ghi đè toàn bộ rule hiện có. |
“Nhiều rule cùng match thì chuyển class trước khi xóa.” | Delete có độ ưu tiên cao hơn transition khi cùng thời điểm. |
“Last-access update ngay lập tức sau mọi GET.” | Tracking được cập nhật bất đồng bộ, không phải log per-request. |
“Intelligent Tiering là class OSS thứ sáu.” | Tài liệu mô tả tiering thông qua lifecycle dựa trên last-access. |
“Archive ZRS chuyển sang Cold vẫn là ZRS.” | Cold/Deep hiện theo LRS; chuyển tier có thể đổi redundancy. |
“ZRS là backup và chống xóa nhầm.” | ZRS là redundancy trong region; cần versioning, retention và backup riêng. |
“Có object key là đủ quyền đọc hóa đơn.” | Ứng dụng phải xác thực/ủy quyền trước khi cấp signed URL. |
“Xóa object là hết mọi phí.” | Minimum-duration charge và lưu versions/snapshots có thể tiếp tục. |

## 22. Câu hỏi ôn tập

1. Nêu năm OSS storage class và kiểu truy cập phù hợp của từng loại.
2. Vì sao Standard thường là lựa chọn an toàn khi chưa biết access pattern của object mới?
3. IA có ưu điểm gì và tại sao vẫn có thể đắt hơn Standard nếu dữ liệu được đọc nhiều?
4. Dung lượng tính phí của một triệu object 4 KiB khi chuyển sang IA thay đổi thế nào?
5. Phân biệt yêu cầu giữ tối thiểu 30/60/180 ngày giữa IA, Archive, Cold và Deep Cold.
6. Archive Direct Read khác RestoreObject về độ trễ, chi phí và kết quả cuối cùng như thế nào?
7. Vì sao Cold Archive và Deep Cold Archive cần một API phục hồi bất đồng bộ trước khi tải?
8. Sau khi RestoreObject thành công, storage class của object có tự trở thành Standard không?
9. Một file cần khôi phục trong 2 giờ có nên là bản duy nhất ở Deep Cold Archive không? Vì sao?
10. Vì sao phải đo số byte đọc thực tế, không chỉ tổng số GET, khi dự báo retrieval fees?
11. Lifecycle rule match theo prefix/tag/object-size khác gì so với regex tên file?
12. Last-modified và last-access rule khác nhau về trigger, khả năng tự trở về Standard và tính cập nhật?
13. Nếu object IA được chuyển sang Archive chỉ sau 5 ngày trong IA, hệ quả billing là gì?
14. Vì sao xóa và chuyển class cùng mốc thời gian có thể khiến object bị xóa ngay?
15. Tại sao `PutBucketLifecycle` có thể gây mất rule cũ nếu không đọc toàn bộ config trước?
16. Khác biệt giữa LRS/ZRS là gì, và chuyển Archive ZRS sang Cold có rủi ro nào?
17. Vì sao dữ liệu compliance cần Object Lock/WORM hoặc backup độc lập dù đang ở tier lạnh?
18. Một API Spring Boot phục vụ hóa đơn archived nên xử lý trạng thái 202/restore/polling ra sao?
19. Khi chi phí OSS tăng, những dấu hiệu nào cho biết nguyên nhân là object quá nhỏ, retrieval hoặc temporary replica?
20. Hãy xây lifecycle cho dữ liệu giữ ba năm có đủ thời gian lưu tối thiểu và kế hoạch kiểm thử restore.

## 23. Tài liệu tham khảo chính thức

Các tài liệu Alibaba Cloud được đối chiếu cho bài học này, với mốc cập nhật chủ yếu trong **tháng 9–10/2026**:

- [OSS — Storage classes](https://www.alibabacloud.com/help/en/oss/user-guide/overview-53/)
- [OSS — Storage solution selection](https://www.alibabacloud.com/help/en/oss/user-guide/selection-guidance-selection-guidance)
- [OSS — Create a bucket](https://www.alibabacloud.com/help/en/oss/user-guide/create-a-bucket-4)
- [OSS — Billing overview](https://www.alibabacloud.com/help/en/oss/billing-overview)
- [OSS — Storage fees and minimum billable size](https://www.alibabacloud.com/help/en/oss/storage-fees)
- [OSS — Data processing and retrieval fees](https://www.alibabacloud.com/help/en/oss/data-processing-fees)
- [OSS — Temporary storage fees for restored Cold/Deep Cold objects](https://www.alibabacloud.com/help/en/oss/temporary-storage-fees)
- [OSS — Convert object storage classes](https://www.alibabacloud.com/help/en/oss/user-guide/convert-storage-classes)
- [OSS — Lifecycle overview](https://www.alibabacloud.com/help/en/oss/user-guide/overview-54/)
- [OSS — Lifecycle based on last-modified time](https://www.alibabacloud.com/help/en/oss/user-guide/lifecycle-rules-based-on-the-last-modified-time)
- [OSS — Lifecycle based on last-access time](https://www.alibabacloud.com/help/en/oss/user-guide/lifecycle-rules-based-on-the-last-access-time)
- [OSS — Archive Direct Read](https://www.alibabacloud.com/help/en/oss/user-guide/archive-direct-reading)
- [OSS — Restore objects](https://www.alibabacloud.com/help/en/oss/user-guide/restore-objects-for-access)
- [OSS — RestoreObject API](https://www.alibabacloud.com/help/en/oss/developer-reference/restoreobject)
- [OSS — ossutil stat](https://www.alibabacloud.com/help/en/oss/developer-reference/stat2)
- [OSS — ossutil get-bucket-lifecycle](https://www.alibabacloud.com/help/en/oss/developer-reference/get-bucket-lifecycle)
- [OSS — ossutil restore](https://www.alibabacloud.com/help/en/oss/developer-reference/restore-unfrozen-file)

**Giới hạn áp dụng:** Những con số như 30/60/180 ngày, 64 KB, khoảng thời gian restore và đường transition dựa trên tài liệu nêu trên; giá tiền tuyệt đối chỉ là ví dụ giả định. Các quy tắc lifecycle, hỗ trợ region, mức phí, redundancy, khả năng khôi phục và quota phải được kiểm tra lại trước khi triển khai production.

**Kết luận:** Lựa chọn storage class đúng phải bắt đầu từ **tần suất truy cập, thời hạn lưu, kích thước object và RTO khôi phục**, sau đó mới so đơn giá lưu trữ. Standard phù hợp dữ liệu nóng, IA phù hợp dữ liệu ít đọc nhưng cần ngay, còn Archive/Cold/Deep Cold giảm phí lưu khi doanh nghiệp chấp nhận workflow restore và chi phí retrieval. Lifecycle giúp tự động hóa, nhưng phải được thiết kế với quyền truy cập, minimum duration, versioning, khả năng chịu lỗi và thử nghiệm phục hồi để tiết kiệm mà không làm hỏng yêu cầu nghiệp vụ.
