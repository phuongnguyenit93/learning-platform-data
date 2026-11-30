# Replication giữa bucket và giữa region trên Alibaba Cloud OSS

## Mục tiêu học tập

Sau bài học này, người học có thể:

1. Giải thích **data replication** của **Object Storage Service (OSS)**, phân biệt **Same-Region Replication (SRR)** và **Cross-Region Replication (CRR)** với cơ chế dư thừa nội bộ của một bucket.
2. Chọn mô hình bucket nguồn, bucket đích, account, Region, object prefix và chính sách nhân bản cho bài toán chia sẻ dữ liệu, tuân thủ và disaster recovery (DR).
3. Hiểu tính **bất đồng bộ**, eventual consistency giữa hai bucket, replication lag, RPO/RTO và vì sao replication không tự bảo đảm active-active hay zero-data-loss.
4. Cấu hình lịch sử object, phiên bản (versioning), delete marker, permanent delete và lifecycle theo yêu cầu **đồng bộ chính xác** hoặc **bảo vệ khỏi xóa nhầm**.
5. Xác định đối tượng/metadata được sao chép và những cấu hình **không** được sao chép, đặc biệt bucket policy, CORS, website hosting, storage class và replication chain.
6. Thiết kế RAM role, cross-account bucket policy, SSE-KMS, quyền tối thiểu, logging, khả năng khôi phục và ngân sách replication.
7. Thực hiện lab SRR/CRR, xác minh dữ liệu ở hai Region, đo lag, mô phỏng failover ở mức thiết kế và viết runbook failback an toàn.

## 1. Vì sao cần replication khi OSS vốn có độ bền cao?

Trong module **CLOUD_PROVIDERS_ALIBABA**, một ứng dụng Spring Boot chạy trên ECS/ACK có thể nhận ảnh, tài liệu hoặc hóa đơn, ghi object vào OSS; frontend lấy file qua CDN; dữ liệu nghiệp vụ nằm trong ApsaraDB RDS. OSS cung cấp hạ tầng lưu trữ object được thiết kế để có độ bền cao, nhưng yêu cầu nghiệp vụ còn có thể gồm **dữ liệu phải tồn tại ở Region thứ hai**, nhiều môi trường cần bản sao tách biệt, hoặc ứng dụng phải phục vụ được khi Region chính không khả dụng.

**Replication của OSS** tự động sao chép các thay đổi object từ **source bucket** sang **destination bucket** theo quy tắc đã cấu hình. Hai khái niệm quan trọng:

- **Same-Region Replication (SRR):** hai bucket nằm **cùng Alibaba Cloud Region**, có thể cùng hoặc khác Alibaba Cloud account.
- **Cross-Region Replication (CRR):** hai bucket nằm ở **hai Region khác nhau**, cũng có thể cùng hoặc khác account.

Theo tài liệu OSS cập nhật năm 2026, replication là **asynchronous, near real-time**: không phải transaction ghi đồng thời có sự xác nhận ở cả hai bucket. Khi PUT vào nguồn thành công, object có thể **chưa hiện diện ngay** tại bucket đích. Thời gian sao chép tùy số lượng object, kích thước, network, cấu hình và tải, có thể từ phút đến giờ khi backlog lớn.

~~~mermaid
flowchart TB
    USER["Client / Spring Boot API"] --> PUT["PUT object vào OSS bucket nguồn"]
    PUT --> SRC["oss-shop-primary: Region A"]
    SRC --> QUEUE["OSS replication async"]
    QUEUE --> SRR["oss-shop-archive: Region A (SRR)"]
    QUEUE --> CRR["oss-shop-dr: Region B (CRR)"]
    CRR --> APP2["Ứng dụng DR tại Region B"]
    DB["RDS backup / data replication riêng"] -. "Không tự được sao chép bởi OSS" .-> APP2
~~~

Sơ đồ thể hiện hai **replication rules độc lập từ bucket nguồn** (A→B, A→C), không phải chuỗi B→C. Việc sao chép một object lên OSS thứ hai **không tự tạo bản sao database**, mạng, ALB, API hay DNS. Đây là **một thành phần** của chiến lược DR, không phải toàn bộ chiến lược.

### 1.1. Ba tầng bảo vệ khác nhau

| Cơ chế | Mục tiêu | Không bảo đảm |
| --- | --- | --- |
| **Dư thừa trong OSS bucket** | Chống một số lỗi hạ tầng lưu trữ theo loại redundancy của bucket | Bản sao địa lý ở Region khác; khôi phục mọi thao tác xóa nhầm |
| **SRR** | Nhân bản object sang bucket khác trong cùng Region | Chịu được sự cố mất cả Region |
| **CRR** | Nhân bản object sang bucket ở Region khác | Zero RPO, tự chuyển traffic hoặc khôi phục toàn bộ ứng dụng |
| **Versioning** | Giữ các phiên bản trước, tạo delete marker khi xóa không chỉ rõ version | Không bảo vệ bản cũ nếu có quyền permanent delete và không có retention |
| **Backup độc lập / WORM** | Giữ điểm phục hồi trước lỗi logic hoặc xóa ác ý | Tự cập nhật tức thì như replication |

Một bucket OSS có chế độ **multi-AZ redundancy** theo loại storage/Region khác với việc tạo **SRR sang một bucket thứ hai**. Không gộp khái niệm đa AZ của bucket với SRR hoặc CRR.

### 1.2. Các yêu cầu cần hỏi trước khi bật

1. **Tại sao nhân bản?** Dữ liệu đồng nhất ở hai môi trường, compliance nội vùng, DR liên vùng hay phân tích gần người dùng?
2. **Chấp nhận mất bao nhiêu dữ liệu khi sự cố?** RPO tính bằng giây/phút/giờ?
3. **Cần phục vụ lại nhanh cỡ nào?** RTO tính cả ứng dụng, danh tính, database, DNS và cache?
4. **Có cần bảo vệ khỏi xóa nhầm/ransomware?** Nếu có, có replicate delete không, có versioning/retention/backup độc lập không?
5. **Dữ liệu nào thực sự cần nhân bản?** Tất cả bucket hay chỉ prefix như invoices/, documents/?
6. **Region đích có được phép lưu dữ liệu đó không?** Ràng buộc residency, pháp lý, KMS và quyền truy cập.
7. **Chi phí tối đa?** Storage hai Region, PUT requests, CRR transfer, KMS, RTC, transfer acceleration, log và test DR.

## 2. SRR và CRR: so sánh đầy đủ

| Tiêu chí | **SRR** | **CRR** |
| --- | --- | --- |
| Vị trí bucket | Hai bucket **cùng Region** | Hai bucket **khác Region** |
| Cùng/khác account | Đều có thể | Đều có thể |
| Độ nhất quán giữa bucket | Eventual, bất đồng bộ | Eventual, bất đồng bộ |
| Historical data | Có tùy chọn replicate object có trước rule | Có tùy chọn tương tự |
| Object filter | All/prefix; tag filter theo điều kiện | All/prefix; tag filter theo điều kiện |
| Versioning | Hai bucket phải cùng trạng thái | Hai bucket phải cùng trạng thái |
| Delete synchronization | Chọn theo mode/versioning | Chọn theo mode/versioning |
| Bảo vệ trước lỗi mất Region | **Không** vì cùng Region | **Có bản sao ở Region thứ hai** nếu đã replicate thành công |
| Traffic replication | **Không thu phí SRR traffic** theo tài liệu | **Có phí CRR traffic** |
| Request đích | PUT requests được tính phí theo quy định | Replication requests được tính phí |
| RTC cam kết replication time | Không dùng RTC của CRR | Có trên **các cặp Region được hỗ trợ** |
| Chọn khi | Compliance nội vùng, phân tách account/env, phục vụ cùng vùng | DR, geo-replica, dữ liệu đa Region |

**SRR không phải DR liên vùng.** Nếu ứng dụng bắt buộc tiếp tục chạy khi cả Region A bị gián đoạn, cần CRR hoặc thiết kế lưu trữ liên vùng phù hợp.

### 2.1. Một số kiến trúc điển hình

**Mô hình 1 – Sao chép phục vụ báo cáo trong cùng Region:**

~~~text
Region Singapore
  production-bucket /reports/*
       └── SRR ──> reporting-bucket /reports/*
                 (phân quyền nhóm analyst riêng)
~~~

**Mô hình 2 – DR liên vùng, một writer chính:**

~~~text
Region A: API chính → oss-orders-primary
                         │
                         └── CRR async → oss-orders-dr ← API DR Region B

Khi bình thường, API DR chỉ đọc hoặc standby.
Khi sự cố: đánh giá lag → quyết định cutover → chuyển ứng dụng/dữ liệu
~~~

**Mô hình 3 – Tách tài khoản để giảm rủi ro thao tác:**

~~~text
Account PROD: bucket nguồn  →  CRR hoặc SRR  → Account DR: bucket đích
RAM role nguồn                                      Bucket Policy đích
~~~

Sao chép khác account tạo một ranh giới IAM hữu ích, nhưng chỉ hiệu quả nếu credential, administrator, retention và quyền delete của đích thật sự được tách. Nếu source admin có quyền xóa bucket đích, không thể coi đây là bản sao độc lập chống phá hoại.

## 3. Cơ chế hoạt động và phạm vi đối tượng được sao chép

### 3.1. Luồng đồng bộ

~~~mermaid
sequenceDiagram
    participant App as App / SDK
    participant A as Source bucket A
    participant Rep as OSS replication worker
    participant B as Destination bucket B
    App->>A: PUT /media/p01.jpg
    A-->>App: Thành công tại A
    Note over App,B: Chưa bảo đảm B đã có object
    Rep->>A: Nhận thay đổi hợp lệ theo rule
    Rep->>B: Replicate object + metadata
    B-->>Rep: Đã nhận replica
    App->>B: HEAD /media/p01.jpg
    B-->>App: Object khi replication hoàn tất
~~~

Một PUT thành công ở nguồn **không chờ** đích xác nhận. Ứng dụng cần biết đây là tính nhất quán **giữa hai bucket**; đừng áp dụng giả định một HEAD ở đích ngay sau PUT sẽ luôn trả 200.

### 3.2. Dữ liệu được sao chép

Tài liệu OSS 2026 mô tả replication có thể sao chép:

- **Object content** khi tạo hoặc overwrite; **object name/key** được giữ nguyên.
- Metadata của object như user-defined metadata, thông tin liên quan và **object ACL**.
- **Object tags**, khi thỏa điều kiện replication rule và tính năng.
- Các phiên bản object trong môi trường **versioning enabled** tương ứng.
- Object được tạo bằng **multipart upload**, theo cách OSS xử lý parts và hoàn tất object.
- Object **SSE-OSS** và **SSE-KMS** khi cấu hình mã hóa/KMS, quyền khóa và loại encryption phù hợp.

Ví dụ:

~~~text
SOURCE:
  oss://oss-shop-primary/documents/2026/invoice-0007.pdf

DESTINATION:
  oss://oss-shop-dr/documents/2026/invoice-0007.pdf

Object key giữ nguyên: documents/2026/invoice-0007.pdf
~~~

**Không thể đặt tùy ý một prefix mới ở đích bằng replication rule**, ví dụ tự biến documents/ thành backup/documents/. Nếu yêu cầu đổi path, cần thiết kế pipeline/migration riêng sau sao chép.

### 3.3. Những thứ không được sao chép

| Không được replicate tự động | Tác động và xử lý |
| --- | --- |
| **Bucket Policy / RAM permissions** | Phải tạo chính sách bảo mật riêng tại bucket đích |
| **CORS** | Phải cấu hình ở đích nếu frontend truy cập trực tiếp |
| **Static website hosting** | Endpoint/website hosting cần cấu hình riêng |
| **Hotlink protection / Referer settings** | Đích không tự nhận rule chống hotlink |
| **Lifecycle rule** | Tạo lifecycle rule riêng tại đích theo mục tiêu giữ dữ liệu |
| **Bucket-level encryption/website settings** | Kiểm tra/cấu hình riêng; object encryption theo quy tắc riêng |
| **Storage class transitions** | Thay đổi storage class của nguồn không tự được đồng bộ |
| **x-oss-last-access-time** | Thuộc tính last-access không replicate |
| **Replica đã nhận từ rule khác** | Không được nhân tiếp qua chain replication |
| **RDS, ECS, ALB, DNS, VPC** | Phải có DR plan hoặc cơ chế backup/replication của từng dịch vụ |

Ví dụ **A→B** và **B→C** không làm object vốn nhân bản từ A đến B tiếp tục tự đến C. Nếu muốn có C, hãy cấu hình trực tiếp **A→C**.

### 3.4. Không ghi trực tiếp vào destination bucket khi replica đang đến

Nếu ứng dụng hoặc admin **PUT cùng object key trực tiếp vào đích** trong lúc replication từ nguồn, replica có thể ghi đè nội dung đích hoặc tạo version bổ sung. Điều này làm sai giả định **destination read replica**.

Khuyến nghị:

- **Một nguồn ghi chủ động (single writer)** cho tập key đang replicate.
- Quyền của ứng dụng thường ngày ở destination là **read-only**, trừ replication role.
- Khi DR thật sự được kích hoạt, thay đổi policy/role rõ ràng trước khi cho phép ghi ở Region B.
- Nếu cần nhiều writer độc lập, thiết kế phân vùng key, event ordering, conflict resolution hoặc cơ chế dữ liệu khác; OSS replication **không tự xử lý xung đột active-active**.

## 4. Điều kiện tiên quyết và các giới hạn cần kiểm tra

### 4.1. Bucket và versioning phải tương thích

- Source và destination là **hai bucket khác nhau**; không tự replicate bucket vào chính nó.
- **SRR:** hai bucket cùng Region; **CRR:** hai bucket khác Region.
- Account có thể giống hoặc khác, nhưng cross-account cần RAM role + destination bucket policy phù hợp.
- Cả hai bucket phải có **cùng trạng thái versioning**: **đều disabled/unversioned** hoặc **đều enabled**.
- **Versioning-suspended bucket không được hỗ trợ** khi tạo rule; không chuyển versioning state trong khi replication còn cấu hình.
- Không mặc định mọi storage class, Region pair, key type, appendable object hoặc đặc tính mới đều tương thích.

Với production, **chọn versioning trước khi cấu hình rule**. Khi một rule đang hoạt động, Alibaba Cloud có giới hạn không thể thay versioning của source/destination. Đặt sai phiên bản từ đầu có thể cần thay kế hoạch và tạo lại rule.

### 4.2. Rule, prefix và tag filter

Rule có thể replicate **toàn bộ bucket** hoặc chỉ key có **prefix** phù hợp, chẳng hạn:

~~~text
Prefix filter: invoices/
Replicate:
  invoices/2026/11/a.pdf
  invoices/2026/11/b.pdf

Không replicate:
  avatars/u001.png
  invoice-2026.txt
~~~

Prefix **không phải biểu thức glob**: không thêm dấu sao như invoices/* khi sản phẩm yêu cầu prefix invoices/. Trong một số console có thể chọn **object tags** với điều kiện match-all/match-any, nhưng các tùy chọn **replicate delete markers / permanent version deletions** có thể không dùng đồng thời tag filter. Điều này cần được quyết định trước khi tạo rule.

Một source bucket có thể replicate đến **nhiều destination buckets** và tài liệu hiện hành nêu tối đa **100 rule** mặc định mỗi bucket (có thể xin hỗ trợ tăng). Không nên dùng nhiều rule chồng nhau vô chủ đích vì tăng chi phí và khó phân tích consistency.

### 4.3. Rule là thay đổi quan trọng cần review

Tài liệu console OSS 2026 lưu ý **rule đã tạo không được tùy ý edit/delete** trong quy trình quản lý hiện hành; có thể **Disable Replication** để dừng đồng bộ về sau. Các API/tool có quyền riêng để quản lý rule, nhưng không nên giả định có thể chỉnh mọi thuộc tính trực tiếp sau triển khai. Hãy xác minh chính xác rule, destination, historical data, delete behavior, KMS và chi phí **trước khi bấm Enable**.

### 4.4. Các hạn chế object type và Region

Không replicate object **Cold Archive** hoặc **Deep Cold Archive**, kể cả đã restore, theo giới hạn OSS. Một số **appendable objects** không được replicate vào bucket với storage class Cold/Deep Cold Archive. Với CRR liên quan Region trong và ngoài Chinese mainland, tài liệu nêu cần **Transfer Acceleration**, và tính năng phát sinh phí.

Đừng chọn Region đích chỉ vì gần địa lý: kiểm tra luật lưu trữ dữ liệu, hỗ trợ replication, KMS, transfer acceleration và mức giá theo cặp Region.

## 5. Versioning, delete marker và lựa chọn có nhân bản thao tác xóa không

Đây là phần cần quyết định rõ nhất khi thiết kế **DR**. Replication giúp đưa dữ liệu đến bucket khác; nếu đồng bộ **mọi thao tác xóa**, việc xóa nhầm hoặc script lỗi ở nguồn cũng có thể tác động tới bản sao.

### 5.1. Khi versioning chưa bật

Với bucket **unversioned**, một object key thường biểu diễn một giá trị hiện tại; PUT cùng key có thể overwrite, DELETE loại bỏ object hiện có.

| Policy của rule | PUT mới | PUT ghi đè | DELETE ở nguồn |
| --- | --- | --- | --- |
| **Replicate additions and modifications** | Copy tới đích | Copy phiên bản mới | **Không** xóa ở đích |
| **Replicate additions, modifications and deletions** | Copy tới đích | Copy phiên bản mới | **Xóa** object tương ứng ở đích |

**Mục tiêu tạo dataset đồng nhất:** có thể chọn replicate delete, nhưng chấp nhận rủi ro xóa dây chuyền. **Mục tiêu DR chống xóa nhầm:** thường chọn **không replicate delete**, đồng thời có lifecycle/backup ở đích; khi đó hai bucket **cố ý không còn giống hệt nhau** sau khi nguồn xóa.

### 5.2. Khi bật versioning

Versioning tạo **nhiều phiên bản** cho một key. Ví dụ:

~~~text
oss://shop-primary/invoices/a.pdf
  version v1 -> bản ban đầu
  version v2 -> bản được chỉnh sửa (current)

DELETE invoices/a.pdf không chỉ rõ versionId:
  tạo Delete Marker (trở thành current)
  các version trước vẫn còn, trừ khi bị xóa vĩnh viễn

DELETE invoices/a.pdf?versionId=v1:
  xóa vĩnh viễn version v1 tại bucket nguồn
~~~

Lưu ý cách hiển thị version ID ở bucket đích và khả năng tương quan giữa các version phụ thuộc cơ chế replication; hãy đối chiếu bằng **ListObjectVersions** hoặc console thay vì tự suy ra version ID ở hai bucket luôn bằng nhau.

Trong cấu hình versioning-enabled, console có thể cho hai lựa chọn độc lập:

1. **Replicate delete markers:** khi DELETE không chỉ rõ version ID tạo delete marker ở nguồn, có tạo delete marker tương ứng ở đích không?
2. **Replicate permanent deletions of specific versions:** khi xóa vĩnh viễn một version cụ thể, có xóa version tương ứng ở đích không?

| Tình huống | Nếu replicate marker/version delete | Nếu tắt lựa chọn đó |
| --- | --- | --- |
| DELETE không có version ID | Destination nhận delete marker, GET key thông thường có thể trả 404 | Destination có thể tiếp tục trả object của mình |
| DELETE version ID cụ thể | Destination xóa vĩnh viễn version tương ứng | Version ở destination được giữ lại |
| PUT phiên bản mới | Replica của version mới được tạo | Vẫn được replicate nếu rule bao gồm PUT |

**Cẩn trọng với hành vi mặc định:** Tài liệu OSS về replication với versioning mô tả **delete marker có thể được replicate kể cả khi rule chỉ sao chép additions/modifications**; hướng dẫn console hiện hành cũng có lựa chọn **không replicate delete marker**. Vì vậy không suy từ tên policy tổng quát; hãy kiểm tra **hai checkbox delete marker và version-specific deletion** trên chính rule đang cấu hình và thử nghiệm với một key lab.

~~~mermaid
sequenceDiagram
    participant A as Source versioned bucket
    participant B as Destination versioned bucket
    A->>A: PUT report.pdf v1
    A-->>B: Replicate v1
    A->>A: PUT report.pdf v2
    A-->>B: Replicate v2
    A->>A: DELETE report.pdf (không versionId)
    alt Replicate delete marker
      A-->>B: Tạo delete marker tương ứng
      Note over B: GET report.pdf hiện có thể là 404
    else Không replicate marker
      Note over B: B giữ current data độc lập
    end
~~~

### 5.3. Delete marker không có nghĩa các version cũ mất ngay

Ở versioned bucket, GET không chỉ rõ version ID có thể trả 404 nếu version hiện hành là **delete marker**, nhưng các bản cũ vẫn có thể tồn tại. Để phục hồi:

- Liệt kê versions và delete markers.
- Xác định bản đúng về nội dung và thời điểm.
- Xóa marker hoặc tạo một current version mới theo quy trình được cho phép.
- Kiểm tra liệu thao tác phục hồi có tiếp tục replicate đến bucket còn lại không.

Đừng thực hiện permanent delete khi chưa hiểu retention. **Versioning không bảo vệ khỏi xóa phiên bản vĩnh viễn nếu principal có quyền đó**. Với dữ liệu quan trọng, tách người có quyền read/replicate với người có quyền xóa version; cân nhắc bucket đích khác account, retention/WORM và backup độc lập.

### 5.4. Lifecycle và replication là hai cơ chế khác nhau

**Lifecycle rules không được copy** từ bucket nguồn sang bucket đích. Tuy nhiên **kết quả xóa object do lifecycle tại nguồn** có thể được replicate theo delete policy. Ví dụ:

~~~text
Source lifecycle: xóa file sau 30 ngày
Replication: đồng bộ DELETE = Có
Destination: có thể mất file tương ứng sau khi nguồn xóa
~~~

Nếu mục tiêu là giữ dữ liệu dự phòng 90 ngày, không nên blindly copy lifecycle 30 ngày hoặc replicate xóa. Nếu dùng versioning và destination tự động xóa **noncurrent versions** quá nhanh, việc replica nhận delete marker có thể khiến bản cũ bị loại trước khi phát hiện lỗi nghiệp vụ.

**Bài toán ra quyết định:**

| Mục tiêu | Cấu hình tham khảo | Điều đánh đổi |
| --- | --- | --- |
| Giữ hai dataset gần giống nhau | Replicate PUT và delete theo policy | Xóa nhầm/logic lỗi có thể lan sang đích |
| DR chống xóa nhầm | Versioning và hạn chế replicate delete | Destination có thể còn object đã xóa có chủ ý ở nguồn |
| Audit/retention | Versioning + WORM/backup độc lập | Chi phí và hạn chế quyền sửa/xóa |
| Dữ liệu phải hết hạn đúng thời điểm | Lifecycle được thiết kế riêng từng bucket | Cần kiểm tra pháp lý, DR và consistency |

Không có một cấu hình delete policy “tốt nhất” cho mọi tình huống. Cần xác định yêu cầu **consistency** hay **recovery** ưu tiên hơn.

## 6. Sao chép dữ liệu lịch sử và tránh overwrite bucket đích

### 6.1. Historical replication

Khi tạo rule, OSS cho phép chọn:

- **Replicate Historical Data = Yes:** Sao chép các object đã tồn tại trước khi rule có hiệu lực, bên cạnh object mới/cập nhật sau đó.
- **Replicate Historical Data = No:** Chủ yếu sao chép object mới hoặc được thay đổi sau khi rule hiệu lực; object cũ không tự được backfill.

Không nên giả định lựa chọn mặc định giống nhau ở console, SDK hay phiên bản. Hãy xem giá trị **được lưu trong rule** trước khi enable.

Nếu source chứa **10 triệu object / 30 TB** và destination trống, historical scan/replication có thể mất nhiều giờ hoặc lâu hơn. Tài liệu FAQ lưu ý tiến độ historical đôi khi **đứng 0%** trong thời gian OSS còn quét rất nhiều object; cần kiểm tra lưu lượng/usage và permission thay vì kết luận ngay task thất bại.

### 6.2. Nguy cơ trùng key ở destination

Ví dụ:

~~~text
Source:      reports/2026/summary.csv = "Bản production"
Destination: reports/2026/summary.csv = "Bản QA cần giữ"
~~~

Replication có thể **overwrite** object ở destination với cùng key; nếu đích không bật versioning, dữ liệu ban đầu có thể không phục hồi được. Cách an toàn:

1. Tạo **destination bucket mới, rỗng** cho replication nếu có thể.
2. Bật versioning **cả hai bucket trước** khi tạo rule nếu workflow cần phục hồi version.
3. Sao lưu và kiểm kê key trên destination nếu bucket không rỗng.
4. Chọn prefix riêng cho dữ liệu cần replicate, tránh trùng path mà ứng dụng đích đang ghi.
5. Thử bằng prefix **lab-replication/** trước khi triển khai dữ liệu lớn.

### 6.3. Historical và incremental không phải hai transaction

Trong lúc sao chép object cũ, ứng dụng vẫn có thể PUT mới vào nguồn. OSS điều phối history scan và incremental replication, nhưng **thời gian hoàn tất tổng thể** vẫn chịu độ trễ và backlog. Để công bố “replication đã bắt kịp”, cần xem:

- Historical replication status/progress trong OSS console.
- **Latest replication time / replicated timestamp** và độ lệch so với thời điểm hiện tại.
- Kiểm tra một tập **representative objects** bằng HEAD/Get/ListVersions trên cả hai bucket.
- Tổng số key/byte/phiên bản, metadata, tag và checksum khi so sánh có ý nghĩa.
- Lỗi KMS/permission hoặc object type không được hỗ trợ.

Không chỉ dựa vào trạng thái Enabled để kết luận toàn bộ dữ liệu cũ đã có ở Region đích.

## 7. Replication mã hóa: SSE-OSS, SSE-KMS và quyền truy cập

### 7.1. Replication không bỏ qua chính sách bảo mật

Object lưu trong OSS có thể **unencrypted**, **SSE-OSS** hoặc **SSE-KMS**. Replica cần mã hóa theo cấu hình object, destination bucket và replication rule. Đặc biệt với SSE-KMS, bucket nguồn có thể dùng key **ở Region A**, còn bucket đích cần **key ở Region B** và quyền để OSS role sử dụng key theo chính sách.

| Tình huống | Điểm cần cấu hình |
| --- | --- |
| Object không mã hóa, bucket đích có encryption policy | Replica theo encryption configuration được hỗ trợ |
| SSE-OSS | Kiểm tra rule và encryption ở destination |
| SSE-KMS với CMK riêng | Chọn replicate KMS-encrypted objects, tạo/chọn key đích phù hợp |
| Cross-account SSE-KMS | RAM role nguồn, bucket policy đích và destination KMS key policy phải tương thích |
| Không bật replicate KMS objects | Object mã hóa KMS có thể **không** được replicate |

Không sao chép raw KMS key qua các Region thủ công. Sử dụng KMS key/ARN và permissions được OSS hỗ trợ; đối chiếu key state/rotation, decryption rights và khả năng khôi phục trong DR. Dữ liệu có mặt ở destination **vẫn không đọc được** nếu ứng dụng DR không có quyền dùng KMS key.

### 7.2. Same-account và cross-account role

Khi tạo replication rule, OSS **assume RAM role** được phép đọc từ nguồn và ghi sang đích. Hai trường hợp:

**Same account:**

~~~text
Account A:
  Source Bucket A -- RAM replication role --> Destination Bucket B
  Role policy: đúng source read + destination write
~~~

**Cross account:**

~~~text
Account A (source)
  RAM role for OSS replication
       │ source read
       ▼
  OSS replication service
       │ destination write (Bucket Policy cho phép role)
       ▼
Account B (destination)
  Bucket Policy + KMS Key Policy nếu có SSE-KMS
~~~

Theo tài liệu OSS về **cross-account CRR/SRR**, cần ba bước: (1) tài khoản nguồn tạo RAM role và cấp quyền đọc cần thiết; (2) tài khoản đích cấu hình Bucket Policy cho role đó được ghi; (3) quay lại nguồn tạo replication rule. Với KMS cần thêm destination key và chính sách khóa.

### 7.3. Quyền tối thiểu và tách biệt DR

- Người quản trị tạo rule cần quyền OSS như **oss:PutBucketReplication**, xem cấu hình/progress theo action tương ứng và quyền liệt kê RAM role khi cần.
- **Replication role** có quyền trên các bucket/object cụ thể, không cho quyền quản trị tài khoản không liên quan.
- **Application role ở Region B** ban đầu chỉ đọc replica; mở quyền ghi khi có quyết định failover.
- **Bucket policy và KMS key policy của đích** không tự replicate từ nguồn; phải cấu hình và kiểm thử riêng.
- Bật **ActionTrail** và log truy cập OSS theo yêu cầu để biết ai đổi rule/bucket policy và ai xóa dữ liệu.
- Tách quyền **disable replication / permanent delete / change lifecycle / KMS admin**, tránh một credential bị lộ kiểm soát cả hai bản sao.
- Không hardcode AccessKey trong ví dụ/lab; dùng RAM role, STS hoặc credential provider được hỗ trợ.

### 7.4. Retention và WORM có thể chặn thao tác replicate

**WORM (Write Once, Read Many)** bảo vệ object không bị overwrite/delete trong thời gian retention. Nếu destination đặt WORM, một số thay đổi (overwrite, deletion) từ nguồn có thể **không áp dụng được**, dù rule đang Enabled. Đây là hành vi bảo vệ dữ liệu, nhưng có thể khiến hai bucket không đồng nhất.

Thiết kế cần quyết định:

1. Bản sao đích muốn là **mirror cập nhật liên tục** hay **immutable recovery copy**?
2. Có áp WORM ở destination hay cần **backup độc lập** theo chu kỳ?
3. Retention có phù hợp với pháp lý và quyền xoá dữ liệu của người dùng không?
4. Khi replica bị chặn, vận hành phát hiện sự khác biệt và xử lý thế nào?

Không coi WORM là thay thế cho versioning hoặc sao lưu; đây là một lớp bảo vệ với điều kiện riêng. Trước khi bật locked retention policy, đánh giá khả năng **không thể rút ngắn thời hạn**.

## 8. Độ trễ replication, RPO/RTO và Replication Time Control (RTC)

### 8.1. Replication lag là gì?

~~~text
t0  = App PUT object thành công vào bucket nguồn
t1  = OSS bắt đầu/tiếp tục replica object
t2  = Object có thể đọc từ bucket đích

Lag quan sát = t2 - t0  (đo tại workload/lab)
~~~

Các nguồn độ trễ: scan backlog, số object nhỏ, object lớn, request rate, bandwidth limit, network latency, Region pair và KMS/permission errors. **Near real-time không đồng nghĩa luôn dưới một phút**; tài liệu OSS cho phép replication mất **vài phút đến vài giờ** trong một số tình huống.

### 8.2. RPO khác RTO

| Chỉ số | Câu hỏi | Ví dụ minh họa |
| --- | --- | --- |
| **RPO (Recovery Point Objective)** | Mức mất mát dữ liệu tối đa có thể chấp nhận? | 10 phút |
| **RTO (Recovery Time Objective)** | Thời gian tối đa để ứng dụng phục vụ lại? | 60 phút |
| **Measured replication lag** | Độ trễ sao chép quan sát thực tế? | 45 giây ở thời điểm đo |
| **Actual recovered point** | Sau DR, đã có dữ liệu đến mốc nào? | Snapshot/replica tại 14:20 UTC |

Ví dụ: Region A mất lúc **14:30 UTC**, replica mới nhất được xác nhận ở Region B là **14:24 UTC**. Có khoảng **6 phút thay đổi** có nguy cơ chưa có ở B; phải điều tra thực tế từng key quan trọng. **Lag đo được trước thảm họa không phải cam kết RPO tuyệt đối trong mọi tình huống.**

Nếu RPO yêu cầu **zero** cho một record tài chính quan trọng, async OSS replication **không đủ**. Cần thay đổi cách ghi giao dịch, mô hình đồng bộ/ack, database transaction hoặc dùng giải pháp khác có cam kết phù hợp.

### 8.3. RTC: giới hạn thời gian replication trên cặp Region được hỗ trợ

**Replication Time Control (RTC)** là tùy chọn của **CRR**, có phí và phạm vi Region pair hữu hạn. Theo tài liệu OSS cập nhật **10/10/2026**:

- Sau khi RTC có hiệu lực, **99,99% object được ghi mới** đạt thời gian replication **trong 10 phút** theo điều kiện và giới hạn dịch vụ.
- Với tác vụ không cần replicate historical data, RTC có hiệu lực trong khoảng **15 phút** sau bật.
- Với tác vụ có historical data, RTC có hiệu lực khoảng **1 giờ sau khi historical replication hoàn tất**.
- RTC có giới hạn **bandwidth/QPS**; không mặc định bảo đảm khi vượt quota.
- Tại thời điểm tài liệu, hỗ trợ giữa một số Region ở **Chinese mainland**, và giữa **US (Silicon Valley)** với **US (Virginia)**. **Không giả định Region Singapore, Frankfurt hoặc mọi cặp Region đều có RTC**.

Các số trên không phải SLA của **toàn bộ ứng dụng DR** và không thay RTO. Cần kiểm tra danh sách Region và giới hạn cập nhật trước khi cam kết RPO hoặc mua RTC.

### 8.4. Transfer Acceleration và replication performance

Transfer Acceleration có thể tăng tốc CRR giữa một số cặp Region, đặc biệt đi qua ranh giới Chinese mainland/outside mainland. Nó **tăng chi phí**, không tự biến replication thành synchronous. Nếu backlog kéo dài:

1. Xem replication progress, lịch sử lỗi, số object và kích thước.
2. Kiểm tra giới hạn bandwidth/QPS.
3. Kiểm tra có hàng triệu small objects với prefix tuần tự hoặc không.
4. Xem KMS, quyền role và object storage class.
5. Cân nhắc Transfer Acceleration, RTC nếu hỗ trợ, hoặc yêu cầu tăng hạn mức với Alibaba Cloud Support.

Không tăng tốc một cách mù quáng trước khi xác định nguyên nhân task bị chặn.

## 9. Thiết lập replication qua OSS console

Các tên menu dưới đây mô tả giao diện OSS hiện hành và có thể thay đổi. Nhiệm vụ trong bài dùng **bucket lab**; không tạo/cập nhật/xóa replication của production nếu chưa có phê duyệt change và ngân sách.

### 9.1. Bước 1 – Tạo hai bucket đúng mục tiêu

Ví dụ minh họa:

| Trường | Source | Destination |
| --- | --- | --- |
| Bucket | oss-shop-primary-lab | oss-shop-dr-lab |
| Region | Singapore | Japan (Tokyo) |
| OSS endpoint | Lấy endpoint của Singapore từ console | Lấy endpoint của Tokyo từ console |
| Versioning | Enabled | Enabled |
| Public access | Private | Private |
| Encryption | SSE-KMS hoặc SSE-OSS theo policy | Encryption tương thích, KMS key tại Region đích nếu cần |
| Lifecycle | Theo nguồn dữ liệu | Khác nguồn, được duyệt cho DR |
| App writer | Chỉ được ghi source | Không ghi khi chưa failover |

Tên bucket trên chỉ **minh họa** và phải là tên chưa bị dùng toàn cục khi tạo thật. Chọn cặp Region theo yêu cầu compliance và availability; **Singapore→Tokyo** là ví dụ CRR thông thường, không mặc định có **RTC**.

Với SRR, dùng **hai bucket ở cùng Region**. Nếu có dữ liệu lịch sử ở nguồn, quyết định ngay có muốn backfill và có thể overwrite destination không.

### 9.2. Bước 2 – Chuẩn bị danh tính và quyền

**Same-account replication:**

1. Trong RAM, chuẩn bị một **service role** mà OSS được phép assume.
2. Gắn policy chỉ gồm quyền source read và destination write/replication actions cần thiết.
3. Nếu source object SSE-KMS, kiểm tra KMS policy và destination encryption.
4. Người thao tác console cần quyền tạo và xem replication rule.

**Cross-account replication:**

1. Account nguồn tạo role cho OSS và quyền đọc bucket nguồn.
2. Account đích tạo **Bucket Policy** cho role nguồn được ghi replica.
3. Nếu dùng SSE-KMS, account đích tạo/chọn KMS key và cấp quyền cho role replication.
4. Account nguồn tạo replication rule với bucket/Region của account đích.

Không dùng **AliyunOSSFullAccess** cho mọi vai trò nếu một custom least-privilege policy đáp ứng được. Console có thể giới thiệu system role quyền rộng cho thao tác nhanh, nhưng production nên thu hẹp quyền.

### 9.3. Bước 3 – Tạo rule SRR hoặc CRR

Trong **OSS console → Buckets → source bucket → Data Management**:

- Chọn **SRR** khi hai bucket cùng Region, hoặc **CRR** khi khác Region.
- Chọn bucket đích, account và Region chính xác.
- Chọn replicate **all objects** hoặc **specified prefix** (ví dụ media/ và invoices/).
- Nếu cần, chọn **Object Tagging** filters; đọc kỹ giới hạn với delete markers.
- Chọn **Replicate Historical Data** hay chỉ incremental updates.
- Chọn policy DELETE phù hợp với **unversioned** hoặc **versioned** buckets.
- Với KMS, bật replicate KMS-encrypted objects và gán key/role tương ứng.
- Với CRR, chỉ bật **Transfer Acceleration/RTC** nếu đủ điều kiện và có chi phí được duyệt.
- Review summary, quy tắc và cảnh báo overwrite; sau đó xác nhận **Enable**.

**Điểm kiểm soát:** Rule có thể bắt đầu trong khoảng **3–5 phút** theo tài liệu, nhưng thời gian dữ liệu đến đích không có nghĩa luôn 3–5 phút. Xem **replication progress** và trạng thái object cụ thể.

### 9.4. Bước 4 – Không quên cấu hình bucket đích

Replication copy **object**, không clone một bucket hoàn chỉnh. Cần thiết lập riêng tại đích:

| Tài nguyên/cấu hình | Cần làm ở destination |
| --- | --- |
| Bucket Policy, RAM grants | Giữ private; chỉ ứng dụng DR và replication role được phép |
| Encryption & KMS | Tạo/chọn key phù hợp và kiểm tra đọc object |
| Lifecycle | Chọn retention phục vụ DR, tránh xóa version cũ quá sớm |
| Logging/alert | Theo dõi lỗi GET, replication và thay đổi bảo mật |
| CORS/hotlink/static website | Tạo riêng nếu ứng dụng DR cần tính năng đó |
| DNS/CDN/origin | Cấu hình endpoint ứng dụng khi failover, không dựa vào source |
| Tags / costcenter | Gắn metadata chi phí và owner độc lập |
| WORM/backup | Xem xét lớp bảo vệ khỏi xóa nhầm và ransomware |

### 9.5. Bước 5 – Xác minh dữ liệu thật

Sau khi Enable rule:

1. Tạo một file **replication-test/run-001.txt** với nội dung/ID duy nhất trên source.
2. Xác nhận PUT thành công ở source.
3. Theo dõi progress của rule và thử **HEAD** trên destination theo interval hợp lý.
4. Khi destination trả 200, đối chiếu key, size, metadata, checksum/CRC khi có và nội dung.
5. Thử key nằm **ngoài prefix**, mong đợi không xuất hiện ở destination.
6. Thử overwrite source, xác nhận destination nhận phiên bản mới khi replication hoàn tất.
7. Nếu bật versioning, thử **delete marker** trên **key lab riêng**, xem đúng policy đã chọn.
8. Nếu có KMS, dùng đúng role của ứng dụng DR để xác minh giải mã/GET.
9. Lưu evidence: rule ID, Region, object key, version ID, timestamps, lag và trạng thái.

Không test xóa bằng object production hoặc bucket chứa dữ liệu thật; WORM/retention có thể ngăn khôi phục các thay đổi như dự định.

## 10. Quan sát bằng ossutil, SDK và event notification

### 10.1. Các lệnh ossutil **chỉ đọc**

Alibaba Cloud OSS có **ossutil** để xem replication rules và progress. Ví dụ dưới đây theo cú pháp ossutil tài liệu **20/03/2026**; cần dùng phiên bản ossutil tương thích và credential có quyền đọc phù hợp.

~~~bash
# Xem các replication rule của source bucket:
ossutil replication --method get oss://oss-shop-primary-lab

# Xem replication progress của tất cả rule:
ossutil replication --method get --item progress oss://oss-shop-primary-lab

# Xem những Region có thể làm destination:
ossutil replication --method get --item location oss://oss-shop-primary-lab

# Nếu có rule ID, tra progress của một rule:
ossutil replication --method get --item progress oss://oss-shop-primary-lab RULE_ID
~~~

**Không dùng các lệnh replication --method put/delete trong bài lab chỉ để “xem” trạng thái**; chúng thay đổi hoặc xóa cấu hình rule. Tài liệu có các quyền tương ứng:

| Thao tác | Quyền RAM liên quan |
| --- | --- |
| Tạo replication rule | oss:PutBucketReplication |
| Xem rule | oss:GetBucketReplication |
| Xem progress | oss:GetBucketReplicationProgress |
| Xem Region có thể replicate | oss:GetBucketReplicationLocation |
| Xóa rule bằng API/CLI nếu hỗ trợ | oss:DeleteBucketReplication |

Trong output của **progress**:

- **HistoricalObject = 1.00** nghĩa là đã báo cáo 100% historical data theo tiêu chí task.
- **NewObject** là timestamp mốc incremental đã replicate, **không phải** chỉ số “destination luôn đang cập nhật tức thời”.
- **Status** của rule có thể cho biết đang chạy/tạm dừng, nhưng cần kiểm tra object và quyền thật.

Không cung cấp AccessKey qua tùy chọn lệnh sẽ xuất hiện trong terminal history. Sử dụng cơ chế credential provider, RAM role hoặc cấu hình CLI bảo mật theo chính sách.

### 10.2. So sánh bằng SDK: ý tưởng thuật toán xác minh

Một job kiểm toán có thể:

~~~text
for each objectKey in sampleKeys:
    source = HeadObject(sourceBucket, objectKey)
    dest   = HeadObject(destBucket, objectKey)

    if dest missing:
        report "not replicated yet / filtered / failed"
    else:
        compare size, metadata, versioning state
        compare server CRC or content hash when supported
        record source and destination timestamps

    if versioning enabled:
        compare expected versions and delete marker behavior
~~~

**Không nên chỉ so sánh ETag rồi khẳng định file giống nhau**, vì multipart upload và encryption có thể khiến ETag không đại diện MD5 nội dung theo mọi trường hợp. OSS FAQ cung cấp ví dụ ưu tiên **server CRC** hoặc Content-MD5 khi khả dụng, sau đó kiểm tra ETag; với dữ liệu quan trọng có thể tính hash nội dung bằng stream trên hai bucket.

Trong quá trình asynchronous replication, một vài key tạm thời chưa có ở destination là **expected lag**, không nhất thiết là lỗi. Job kiểm tra phải có **retry có backoff**, deadline và trạng thái kết quả phân biệt missing do filter, permission, KMS và backlog.

### 10.3. Event notifications về replica

OSS có thể phát event tới **Simple Message Queue (SMQ)** hoặc hệ thống tiêu thụ sự kiện được hỗ trợ cho những thay đổi:

~~~text
ObjectReplication:ObjectCreated
ObjectReplication:ObjectRemoved
ObjectReplication:ObjectModified
~~~

Sử dụng các event để:

- Bật xử lý ảnh/video tại destination **sau** khi replica được tạo.
- Ghi nhận thay đổi và đo thời gian từ nguồn tới đích.
- Cảnh báo hệ thống xử lý chỉ còn nhận source events nhưng destination không có events theo kỳ vọng.
- Tạo bảng theo dõi đối tượng chưa có ở Region DR.

Event không nhất thiết tạo **exactly-once business processing**; consumer nên **idempotent**, kiểm tra HEAD trước khi xử lý và có retry/DLQ phù hợp. Event replication là tín hiệu về object, không thay thế việc xác minh nội dung, checksum hoặc RPO.

### 10.4. Monitoring và cảnh báo có ý nghĩa

| Chỉ số | Cách đọc | Cảnh báo gợi ý |
| --- | --- | --- |
| **Rule Enabled/Disabled** | Replication có được phép chạy? | Bất kỳ thay đổi trái kế hoạch |
| **Historical progress** | Backfill đã hoàn tất chưa? | Không tiến triển ngoài kỳ vọng sau khi xác minh scan |
| **Latest replicated timestamp** | Mốc incremental đã sao chép | Lag vượt ngưỡng nghiệp vụ |
| **Replication events/errors** | Có replica thành công hay không | Event dừng hoặc lỗi tăng |
| **Source/dest object counts & bytes** | Dung lượng/key được sao chép | Chênh lệch sau khi backlog dự kiến hết |
| **SSE-KMS errors** | Replication role/CMK không hoạt động | AccessDenied/KeyDisabled |
| **Destination GET success** | API DR thực sự đọc được data? | Object có nhưng quyền/KMS lỗi |
| **CRR traffic/PUT requests** | Chi phí incremental | Spike bất thường |
| **Delete markers/versions** | Xóa từ nguồn có đang ảnh hưởng DR? | Xóa vượt mức, lifecycle sai |

Đặt ngưỡng dựa trên **RPO có thể chấp nhận**, không nhất thiết theo mặc định console. Luôn giữ **ActionTrail / OSS access logs** theo chính sách bảo mật; log có chi phí và thời hạn lưu trữ riêng.

## 11. Kế hoạch DR: failover và failback không tự xảy ra

### 11.1. Replication chỉ là tầng dữ liệu

Ví dụ ứng dụng upload hóa đơn:

~~~mermaid
flowchart LR
    CLIENT["Client"] --> DNS["Domain ứng dụng"]
    DNS --> ALBA["ALB + API tại Region A"]
    ALBA --> OSSA["OSS primary tại A"]
    ALBA --> RDSA["RDS primary tại A"]
    OSSA -. "CRR asynchronous" .-> OSSB["OSS replica tại B"]
    RDSA -. "Backup/DR riêng" .-> RDSB["RDS DR tại B"]
    DNS -. "Failover có điều kiện" .-> ALBB["ALB + API standby Region B"]
    ALBB --> OSSB
    ALBB --> RDSB
~~~

Nếu chỉ có CRR nhưng Region B **không có ứng dụng, database, IAM và kết nối**, vẫn phải mất thời gian dựng chúng. **RTO không bằng replication lag**. Đừng báo “DR đã xong” chỉ sau khi file có mặt trong OSS đích.

### 11.2. Runbook failover từng bước

**Trước sự cố:**

1. Tạo bucket/role/KMS và cấu hình DR Region B, giữ nguyên security posture.
2. Bật CRR và xác minh các object quan trọng được replicate.
3. Chuẩn bị API/ALB/VPC/RDS DR theo riêng từng dịch vụ.
4. Ghi rõ RPO/RTO, mức độ ưu tiên khách hàng, người có quyền kích hoạt DR.
5. Test API Region B **đọc object bằng đúng application role**.
6. Định nghĩa DNS TTL và cơ chế chuyển traffic; có lưu ý cache resolver/CDN.

**Khi nghi có sự cố Region A:**

1. Xác nhận sự cố thật, quyết định kích hoạt DR theo quy trình incident.
2. Ngừng/đóng băng writer tại Region A nếu còn có thể, tránh **split-brain** và dữ liệu mới xuất hiện không được nhân tới đích.
3. Đọc replication progress và **last replicated timestamp**; ước lượng mất dữ liệu, ưu tiên object giao dịch quan trọng.
4. Kiểm tra RDS/transaction state, OSS keys, KMS và các dịch vụ phụ thuộc ở B.
5. Nếu chấp nhận được tình trạng dữ liệu, mở quyền ghi cho ứng dụng B theo kế hoạch, chỉ định B là **single writer**.
6. Chuyển DNS/ALB/CDN hoặc config ứng dụng sang endpoint Region B, kiểm tra TLS, status code, download và upload.
7. Theo dõi lỗi, mức tải, tình trạng các object thiếu, log và thông báo người dùng theo runbook.

**Không cho A và B cùng ghi một key set** chỉ vì đặt hai rule A→B và B→A. OSS replication không có conflict resolution cho business transactions active-active; một object có thể bị overwrite hoặc hiện tại/phiên bản không theo thứ tự mà ứng dụng mong muốn.

### 11.3. Failback về Region A

Khi A phục hồi:

1. Không lập tức chuyển traffic về A vì **A có thể cũ hơn B** sau giai đoạn DR.
2. Kiểm kê toàn bộ object/versions được ghi tại B sau failover.
3. Lập kế hoạch **reverse synchronization hoặc migration** từ B về A, theo rules được hỗ trợ; không trông chờ A→B rule cũ tự đảo chiều.
4. Kiểm tra checksum, các object đã xóa hợp lệ, DB transaction và ACL/KMS ở A.
5. Tạm dừng writer B tại cutover point, chờ đồng bộ và xác minh dữ liệu đã nhất quán theo yêu cầu.
6. Chỉ sau khi test application ở A đạt mới chuyển DNS/traffic về A.
7. Khôi phục mô hình replication chính, xác nhận role/quyền và chi phí, cập nhật postmortem.

**Không bật hai chiều tùy tiện trên cùng key set rồi coi đó là giải pháp failback.** Replicas tạo bởi replication rule không được nhân tiếp như objects mới, còn các object ghi **trực tiếp** vào B sau failover cần quy trình xử lý riêng.

### 11.4. Các tình huống không cần chuyển toàn bộ Region

- Một prefix duy nhất bị xóa nhầm: lấy version/backup từ bucket đích theo quyền hợp lệ, **không cần failover cả ứng dụng**.
- Một object ở source bị lỗi: dùng phiên bản được xác minh ở đích để phục hồi về nguồn.
- Người dùng cần đọc ảnh ở nhiều Region: có thể phục vụ read-only replica từ destination phù hợp với CDN/endpoint, nhưng cần quản lý **lag** và phân quyền.
- Dữ liệu được sao chép để phân tích: workload analytics nên có timestamp high-water mark; tránh cho rằng dataset đã bắt kịp khi historical progress còn chạy.

## 12. Chi phí SRR/CRR và cách kiểm soát ngân sách

### 12.1. Các hạng mục tính phí

| Thành phần | SRR | CRR |
| --- | --- | --- |
| **Replica storage** | Có phí ở bucket đích | Có phí ở Region đích |
| **Replication data traffic** | **Miễn phí SRR traffic** theo tài liệu | **Có phí CRR traffic**, thường phía source chịu |
| **PUT/API requests ở destination** | Có thể bị tính request theo biểu phí OSS | Có phí request replication theo OSS |
| **SSE-KMS API/key** | Có thể phát sinh | Có thể phát sinh, nhất là cross-region/cross-account |
| **Transfer Acceleration** | Không phải tính năng cần thiết của SRR | Phí bổ sung nếu bật |
| **RTC** | Không áp dụng theo RTC CRR | Phí bổ sung nếu bật và được hỗ trợ |
| **Lưu nhiều versions** | Tăng storage | Tăng storage trên cả hai Region |
| **Log/audit/backup** | Chi phí tùy cấu hình | Chi phí tùy cấu hình |

Theo OSS 2026, replication **SRR** không thu riêng traffic giữa hai bucket nhưng **PUT requests ở đích** vẫn được tính. Với **CRR cross-account**, replication traffic được tính cho **chủ source bucket**; Transfer Acceleration và các dịch vụ bổ sung có quy tắc tính phí riêng. Không suy rằng “replication free” chỉ vì file đã ở trên cloud.

### 12.2. Bài toán ước lượng

Giả sử:

- Dữ liệu ban đầu cần sao chép: **5 TB**.
- Mỗi tháng có **500 GB** dữ liệu mới/changed (bao gồm overwrite).
- Object trung bình **5 MiB**; không tính các trường hợp rất nhiều file nhỏ.
- Giữ ít nhất một bản replica, chưa tính versioning noncurrent.

Trong tháng đầu nếu replicate historical:

\[
\text{Transferred data (approx.)} \approx 5\,\text{TB} + 500\,\text{GB}
\]

Số object được PUT qua replication (ước lượng nếu dữ liệu mới có kích thước trung bình 5 MiB):

\[
\text{Monthly replica PUT count} \approx
\frac{500\times 1024\,\text{MiB}}{5\,\text{MiB}} = 102{,}400
\]

Các công thức này là **mô hình ước lượng**, không phải đơn giá. Để tính tiền thực, nhân từng hạng mục với **giá OSS cập nhật theo Region pair, storage class, request tier, RTC và transfer acceleration**; đồng thời xét object bị overwrite nhiều lần, versioning, retry, retention, replication of deletes, KMS và lifecycle.

**Lưu ý:** Với một file lớn bị ghi lại toàn bộ mỗi giờ, tổng số **byte replicated** có thể lớn hơn nhiều dung lượng hiện tại của bucket. Vì vậy cần đo **thay đổi phát sinh**, không chỉ dung lượng lưu trữ.

### 12.3. Tối ưu chi phí mà không làm hỏng DR

1. Filter **prefix/tag** để chỉ replicate dữ liệu cần thiết, bảo đảm không loại bỏ nhầm object quan trọng.
2. Lựa chọn SRR hay CRR theo yêu cầu **Region loss** chứ không theo giá thấp nhất.
3. Không lưu vĩnh viễn tất cả historical versions nếu policy không cần; dùng lifecycle cẩn trọng.
4. Không bật RTC/Transfer Acceleration nếu RPO không cần và Region pair không hỗ trợ.
5. Với tệp tải xuống rất nhiều, dùng **CDN** ở tầng phục vụ chứ không tạo nhiều full replicas chỉ để giải bài toán cache.
6. Tag bucket theo **environment, owner, project, costcenter**, đặt budget/cảnh báo usage spikes và kiểm tra hóa đơn.
7. Với dữ liệu cá nhân, xem xét retention/lawful deletion trước khi đề xuất giữ mọi file ở nhiều Region mãi mãi.

## 13. Chẩn đoán lỗi replication và kiểm tra tính nhất quán

### 13.1. Bảng triệu chứng thường gặp

| Triệu chứng | Nguyên nhân phổ biến | Hướng xác minh |
| --- | --- | --- |
| Không tạo được replication rule | Thiếu RAM action, source/dest versioning khác nhau | oss:PutBucketReplication, bucket versioning, role trust |
| RAM user không thấy custom role | Thiếu quyền liệt kê RAM roles | ram:ListRoles và scope account |
| Rule Enabled nhưng destination trống | Prefix không khớp hoặc không chọn historical | Xem effective rule/filter, thử object mới đúng prefix |
| Source object được tạo bởi rule khác, không đi tiếp | Replication chain không được hỗ trợ | Kiểm tra provenance, tạo trực tiếp A→C |
| Lịch sử progress mãi 0% | OSS còn scan nhiều object hoặc role sai | Kiểm tra usage, log và quyền replication |
| Replication chỉ thất bại với file SSE-KMS | Thiếu replicate KMS flag/key permission | Source encryption, destination KMS key ARN/policy |
| PUT thành công ở A, HEAD ở B trả 404 ngay | Async replication lag | Retry/backoff, xem progress và RPO |
| File cũ không xuất hiện ở destination | Replicate Historical Data = No | Kiểm tra trạng thái rule và backfill plan |
| Object cùng key bị thay ở destination | Historical/incremental overwrite | Destination versioning và audit người ghi |
| Object DELETE ở A nhưng B không bị xóa | Policy không replicate delete | Kiểm tra unversioned/versioned policy |
| Object đã xóa nhưng vẫn có old versions | Versioning tạo delete marker | List versions/delete markers |
| Source xóa phiên bản nhưng destination giữ | Tắt replicate permanent delete | Đây có thể là hành vi DR mong muốn |
| Destination không xóa dù policy replicate | Retention/WORM đang bảo vệ | Kiểm tra WORM và thời gian retention |
| Bucket đích thiếu CORS hoặc bucket policy | Bucket-level settings không replicate | Cấu hình destination riêng |
| Storage class/lifecycle không giống nguồn | Không replicate storage class transition/lifecycle rule | Tạo lifecycle đích theo retention mục tiêu |
| CRR chậm bất thường | Bandwidth/QPS, object count, Region pair | Progress, backlog, metrics, support quota |
| 403 khi ứng dụng DR GET object | Destination policy, KMS hoặc endpoint sai | Application RAM role, KMS policy, encryption state |
| Không dùng được RTC | Cặp Region ngoài danh sách hoặc quota | Kiểm tra trang RTC và Region support |
| Chi phí tăng sau khi bật CRR | Replication traffic, destination storage/PUT, KMS/RTC | OSS bills, thay đổi object, transfer pricing |

### 13.2. Phân biệt “chưa đến”, “bị lọc” và “lỗi”

Khi object **reports/2026/nov.csv** chưa thấy ở destination, thực hiện theo thứ tự:

1. Xác nhận object **thật sự tồn tại ở source**, có đúng key, version và trạng thái encryption không.
2. Xem rule đang **Enabled** và target bucket/Region đã chọn đúng chưa.
3. So sánh key với **prefix/tag filters**, chú ý prefix không phải wildcard pattern.
4. Kiểm tra object đã tồn tại **trước hay sau thời điểm tạo rule** và historical replication có bật không.
5. Kiểm tra đây có phải **replica từ rule khác** không (không hỗ trợ chain).
6. Xem tiến độ historical và incremental, tránh kết luận quá sớm khi task đang chạy.
7. Kiểm tra RAM role permission, destination bucket policy và KMS key/permission.
8. Kiểm tra storage class được hỗ trợ, WORM/lifecycle và quota.
9. Chỉ sau khi đã có bằng chứng mới gửi ticket Alibaba Cloud Support với rule ID, bucket, Region, key và timestamps (không gửi secret).

Đối với lỗi **AccessDenied**, phải phân biệt **lỗi của replication role** khi ghi replica với **lỗi của application role** khi đọc replica. Chúng có permissions và policy khác nhau; thêm quyền cho sai identity sẽ không giải quyết vấn đề.

### 13.3. Không kiểm tra consistency bằng cách chỉ so tổng dung lượng

Hai bucket có cùng tổng byte vẫn có thể chứa **key khác nhau**. Một versioned bucket có dung lượng cao hơn vì noncurrent versions nhưng current content vẫn trùng. Một đích cố ý không replicate delete có thể chứa nhiều object hơn nguồn.

Nên có:

- **Key manifest:** danh sách key quan trọng kèm expected version, size và hash nếu có.
- **Cutoff timestamp:** chỉ so tập object mà replication progress cho thấy đã qua.
- **Checksum/CRC:** kiểm tra nội dung, không chỉ ETag.
- **Version/deletion policy:** giải thích vì sao số versions và delete markers khác.
- **Exception list:** key bị filter, unsupported class, permission issue, intentional DR retention.
- **Report và owner:** có người chịu trách nhiệm xử lý mismatch.

### 13.4. Checklist khi rule bị vô hiệu hóa

Theo OSS FAQ, **Disable Replication** sẽ dừng sao chép dữ liệu mới; **replica hiện hữu ở đích vẫn còn**. Khi kích hoạt lại hoặc thay đổi chiến lược phải xem tác động đến các object phát sinh trong khoảng pause, historical backfill và policy. Không tự suy rằng re-enable sẽ xử lý toàn bộ backlog theo mong muốn khi chưa đối chiếu tài liệu và test.

## 14. Bài thực hành: tạo SRR và CRR cho ảnh/hóa đơn

**Bối cảnh:** Nền tảng bán hàng lưu ảnh sản phẩm ở **media/** và hóa đơn PDF ở **invoices/** trong OSS. Ứng dụng Spring Boot ở Region chính ghi object; doanh nghiệp muốn có bản sao phục vụ báo cáo trong cùng Region và DR ở Region khác. Hóa đơn phải được giữ private, có versioning, và không bị xóa nhầm ở Region DR.

### 14.1. Yêu cầu kiến trúc

Thiết kế ba bucket:

| Bucket | Region/account | Vai trò | Quyền của ứng dụng |
| --- | --- | --- | --- |
| oss-commerce-primary-lab | Region A / Account PROD | Source, writer chính | Read + Write cho API |
| oss-commerce-reporting-lab | Region A / Account REPORT | SRR destination | Read theo vai trò analyst |
| oss-commerce-dr-lab | Region B / Account DR | CRR destination | Read-only trước failover |

Yêu cầu:

1. **SRR** chỉ replicate **media/** và một tập báo cáo được phê duyệt; nếu khác account, cấu hình source RAM role và destination bucket policy.
2. **CRR** replicate **invoices/** và **media/** theo yêu cầu DR.
3. Cả source/dest cho một rule phải có cùng trạng thái **Versioning Enabled**.
4. Đích DR không tự đồng bộ **permanent delete hoặc delete marker** nếu yêu cầu bảo vệ khỏi xóa nhầm và console/rule cho phép chọn.
5. SSE-KMS nếu được dùng phải có destination KMS key và quyền phù hợp.
6. Không được tạo chain **primary→reporting→DR**.

### 14.2. Nhiệm vụ A – Điền bảng cấu hình trước khi bấm Enable

| Trường | SRR | CRR |
| --- | --- | --- |
| Source bucket | commerce-primary-lab | commerce-primary-lab |
| Destination | commerce-reporting-lab | commerce-dr-lab |
| Region | Cùng Region A | Region B khác A |
| Account | Có thể khác account | Có thể khác account |
| Object filter | media/ | media/ và invoices/ |
| Historical data | Đánh giá nhu cầu báo cáo | Yes nếu DR cần cả object cũ |
| Versioning | Enabled hai phía | Enabled hai phía |
| Delete marker | Theo mục tiêu mirror | Không replicate cho DR nếu phù hợp |
| Permanent delete | Theo mục tiêu mirror | Không replicate cho DR |
| Encryption | Theo policy report | KMS key của Region đích nếu SSE-KMS |
| Observability | Progress + reporting use case | Progress + RPO/DR alert |

**Lưu ý:** Đây là bảng **thiết kế**, không phải lời khuyên bật replicate/delete cụ thể khi chưa có yêu cầu retention. Với dữ liệu hóa đơn có quy định pháp lý, người học phải kiểm tra quyền xóa và lưu trữ xuyên Region trước.

### 14.3. Nhiệm vụ B – Triển khai rule trong lab

Nếu có tài khoản và ngân sách lab đã được cho phép:

1. Tạo bucket nguồn và hai bucket đích với tên thực chưa tồn tại.
2. Chọn versioning **Enabled** cho cả ba.
3. Tạo ít nhất ba object ở nguồn **trước khi tạo rule**:

~~~text
media/product-a.jpg
invoices/invoice-lab-001.pdf
temporary/do-not-replicate.txt
~~~

4. Tạo role/policy replication theo same-account hoặc cross-account.
5. Bật SRR/CRR với prefix phù hợp và bật historical replication nếu cần.
6. Chờ progress; kiểm tra media/ ở bucket reporting và media/ + invoices/ ở DR.
7. Xác nhận temporary/ **không** xuất hiện ở destination.
8. Tạo object mới sau khi rule chạy rồi đo thời gian từ PUT nguồn đến HEAD thành công ở đích.
9. Ghi rule IDs và các lựa chọn delete/KMS ngay sau khi tạo.

Nếu không có lab thật, hãy trình bày **đường đi, policy và ma trận kết quả kỳ vọng**; không cần phát sinh phí hoặc tạo thay đổi ngoài môi trường được giao.

### 14.4. Nhiệm vụ C – Thử versioning và DELETE an toàn

Chỉ dùng key thuộc prefix **replication-test/** đã tách riêng:

1. PUT **replication-test/item.txt** với nội dung **v1**.
2. PUT lại cùng key với nội dung **v2**, kiểm tra versions.
3. DELETE không chỉ rõ version ID, xem source tạo delete marker.
4. Quan sát destination có marker tương ứng không theo rule.
5. Kiểm tra **ListObjectVersions** để biết v1/v2 còn hay đã xóa vĩnh viễn.
6. Không thử permanent delete với dữ liệu thực. Nếu cần trong lab, chỉ thao tác trên object giả đã có backup.

Ghi một bảng:

| Hành động | Source | Destination mirror | Destination DR bảo vệ delete |
| --- | --- | --- | --- |
| PUT v1 | Có version v1 | Sau lag có v1 | Sau lag có v1 |
| PUT v2 | v2 current | Sau lag v2 current | Sau lag v2 current |
| DELETE không version ID | Current là marker | Marker nếu rule chọn replicate | Không có marker nếu policy tắt |
| DELETE version v1 | Version v1 bị xóa nếu được phép | Có thể xóa nếu chọn permanent delete replication | Giữ v1 nếu không replicate |

Nếu kết quả thực khác dự kiến, **không thay đổi rule ngay**; thu thập screenshot/cấu hình và đối chiếu tài liệu/đặc tính rule.

### 14.5. Nhiệm vụ D – Đo replication lag và kiểm tra RPO

Tạo 10 object nhỏ có timestamp/ID riêng rồi theo dõi thời gian destination nhận được. Ví dụ bộ số liệu giả định:

| Object | Thời điểm PUT nguồn | Thời điểm thấy ở đích | Lag |
| --- | --- | --- | --- |
| img-001 | 10:00:00 UTC | 10:00:32 UTC | 32 giây |
| img-002 | 10:01:00 UTC | 10:01:48 UTC | 48 giây |
| img-003 | 10:02:00 UTC | 10:03:25 UTC | 85 giây |
| img-004 | 10:03:00 UTC | 10:03:41 UTC | 41 giây |

Đây là **số giả định minh họa**, không phải benchmark Alibaba Cloud. Vẽ đồ thị hoặc tính min/max/p95 lag khi đủ mẫu. Giải thích:

- Lag thay đổi theo tải; p95 từ 10 object **không** đủ để cam kết SLA production.
- Historical replication có thể chậm hơn incremental.
- Chỉ trên cặp Region được hỗ trợ và sau khi RTC hiệu lực mới có cam kết RTC tương ứng.
- Ngưỡng cảnh báo nên nhỏ hơn RPO mục tiêu để đội vận hành còn thời gian phản ứng.

### 14.6. Nhiệm vụ E – Mô phỏng failover ở mức runbook

Giả định Region A mất kết nối lúc **14:30 UTC**, replica confirmed đến **14:24 UTC**, RPO chấp nhận **10 phút**, RTO mục tiêu **60 phút**.

Trả lời:

1. Replica có chắc tất cả object đến 14:24 không? Cần kiểm chứng những object nào?
2. Dữ liệu ghi 14:25–14:30 có nguy cơ thế nào?
3. Cần chuẩn bị API, ALB, RDS, RAM/KMS, DNS và CDN ra sao tại Region B?
4. Khi nào cho B trở thành single writer?
5. Làm cách nào ngăn A và B cùng ghi sau khi A phục hồi?
6. Cần làm gì để failback mà không ghi đè những object mới ở B?

**Kỳ vọng:** Xác nhận mốc dữ liệu và phụ thuộc, phê duyệt failover, chuyển ứng dụng sang Region B, theo dõi dữ liệu thiếu, sau đó có kế hoạch đối soát/failback trước khi quay lại A.

### 14.7. Nhiệm vụ F – Ước tính chi phí và bảo mật

Tính các thành phần chi phí:

- Storage của bản sao ở Region A/B.
- PUT request và replication traffic tương ứng.
- KMS, RTC, Transfer Acceleration nếu bật.
- Log/monitoring/backup, versioning và object lifecycle.

Kiểm tra quyền:

- Application PROD chỉ ghi bucket nguồn.
- Destination DR private và ứng dụng standby chỉ đọc.
- Source role không có quyền quản trị các bucket không liên quan.
- Cross-account destination Bucket Policy chỉ cấp principal phù hợp.
- Audit log ghi nhận thay đổi replication rule, xóa object và thay quyền.

### Tiêu chí hoàn thành bài thực hành

Người học cần nộp sơ đồ ba bucket, lý do chọn SRR/CRR, ma trận rule và delete policy, bằng chứng/giải thích các key được và không được replicate, kết quả version/delete-marker test, báo cáo lag, runbook failover/failback, phân tích RPO/RTO và bảng chi phí/bảo mật. Mọi thao tác phải nằm trong **lab được phép**.

## 15. Các sai lầm thường gặp

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| Coi SRR là bản sao ngoài Region | Region mất thì cả hai bucket cùng bị ảnh hưởng | Dùng CRR nếu cần DR mất Region |
| Coi CRR là synchronous | Ứng dụng đọc ở B ngay sau PUT A thấy 404 | Thiết kế eventual consistency và lag |
| Coi replication là backup không thể xóa | Delete/lifecycle lan sang đích | Chọn delete policy, versioning, WORM/backup |
| Không bật historical nhưng kỳ vọng file cũ có ở B | Thiếu dataset lịch sử | Chọn backfill phù hợp |
| Replicate historical vào bucket đích đã có dữ liệu | Object trùng key bị overwrite | Dùng bucket rỗng hoặc versioning/backup |
| Dùng prefix như glob với dấu * | Rule lọc sai | Dùng prefix chuẩn, ví dụ invoices/ |
| Không đồng bộ versioning state | Rule không thể tạo | Cấu hình cả hai bucket giống nhau trước |
| Để hai app cùng PUT cùng key A/B | Conflicts và phiên bản không thể đoán | Chỉ một writer, failover có điều kiện |
| Tạo chain A→B→C | Replica từ A không tự đi tiếp C | Cấu hình trực tiếp A→C |
| Tưởng Bucket Policy/CORS tự được copy | DR 403 hoặc frontend lỗi | Cấu hình ở destination |
| Không cấp key/role KMS ở Region B | Có object nhưng không decrypt/replicate | Cấu hình role, key và key policy |
| Coi Latest replication time là RPO bảo đảm | Báo cáo recovery sai | Đo lag, xác minh object và kiểm tra SLA |
| Mặc định RTC hỗ trợ mọi Region | Không bật được hoặc tính sai chi phí | Kiểm tra Region pair/giới hạn RTC |
| Gọi replication free | Chi phí traffic, PUT, KMS, storage tăng | Tính theo billing SRR/CRR |
| Đặt lifecycle ngắn tại DR bucket | Old versions bị xóa trước khi phát hiện sự cố | Thiết kế retention theo recovery objective |
| Chỉ kiểm tra status Enabled | Role sai hoặc progress 0 vẫn bị bỏ sót | Kiểm tra source/dest object và events |
| Failback ngay khi Region A có mạng | Ghi đè dữ liệu mới được tạo ở Region B | Đối soát và reverse sync có kiểm soát |

## 16. Câu hỏi tự kiểm tra

**1. SRR và CRR khác nhau thế nào?**

SRR nhân bản giữa bucket **cùng Region**, CRR giữa bucket **khác Region**; cả hai bất đồng bộ và có thể triển khai cùng/khác account.

**2. CRR có bảo đảm đối tượng đã tồn tại ở Region B khi PUT Region A trả thành công không?**

Không. CRR asynchronous; phải chờ replication hoặc xác nhận bằng HEAD/Get ở đích.

**3. Tại sao cần versioning ở cả source và destination?**

Để giữ nhiều phiên bản, có thể phục hồi bản cũ và theo dõi delete markers. Replication yêu cầu hai bucket có cùng trạng thái versioning và không hỗ trợ trạng thái suspended khi tạo rule.

**4. Nếu source bucket unversioned và policy chỉ replicate PUT, xóa ở source có xóa đích không?**

Không, nếu rule đúng là chỉ replicate additions/updates, delete nguồn không được chuyển sang đích.

**5. Khi versioning bật, DELETE không có versionId khác gì DELETE có versionId?**

Không chỉ rõ ID tạo delete marker; có ID sẽ xóa vĩnh viễn version tương ứng nếu được phép.

**6. Vì sao không thể nói “Replicate additions only thì chắc chắn không có delete marker” với mọi rule?**

Hành vi marker và permanent deletion có cấu hình riêng theo console/protocol; phải kiểm tra checkbox, rule thực và thử trên key lab.

**7. Vì sao không nên chọn replicate permanent deletion nếu đích phục vụ DR chống xóa nhầm?**

Xóa version ở nguồn có thể xóa luôn phiên bản cần khôi phục ở đích.

**8. Tạo A→B và B→C có tự nhân object của A đến C không?**

Không. OSS không nhân tiếp object vốn là replica từ rule khác; cần A→C.

**9. Replication có copy Bucket Policy, CORS, lifecycle và website settings không?**

Không. Phải cấu hình riêng tại destination.

**10. Nếu object SSE-KMS không xuất hiện ở đích thì cần kiểm tra gì?**

Rule có cho replicate KMS-encrypted objects không, source/destination role, KMS key ở Region đích và key policy.

**11. RTC có bảo đảm mọi object trong mọi Region đều replicate dưới 10 phút?**

Không. RTC chỉ áp dụng với Region pairs được hỗ trợ, sau khi có hiệu lực và trong giới hạn; theo tài liệu bảo đảm **99,99% newly written objects** trong 10 phút, không phải 100%/mọi Region.

**12. RPO và RTO khác nhau thế nào?**

RPO là lượng dữ liệu có thể mất tính theo thời gian; RTO là thời gian để phục vụ lại ứng dụng. Replication lag không thay toàn bộ RTO.

**13. Khi historical replication báo 0% quá lâu, có chắc task hỏng không?**

Không. Progress có thể chưa cập nhật khi OSS quét khối lượng lớn; cũng có thể role sai. Kiểm tra usage, logs, permissions và thời gian.

**14. Vì sao việc failback phải đối soát dữ liệu?**

Region B có thể đã nhận nhiều object mới trong thời gian hoạt động DR, trong khi A cũ hơn; chuyển traffic về A ngay có nguy cơ mất hoặc ghi đè dữ liệu.

**15. Replication có thay thế bản backup độc lập không?**

Không. Các thay đổi xóa/sửa nhầm có thể được replicate; versioning, WORM, backup độc lập và test restore vẫn quan trọng.

## 17. Thuật ngữ

| Thuật ngữ | Ý nghĩa |
| --- | --- |
| **OSS** | Object Storage Service của Alibaba Cloud |
| **Object key** | Đường dẫn/tên logic duy nhất của object trong bucket |
| **Bucket** | Không gian chứa object thuộc một Region |
| **SRR** | Same-Region Replication, nhân bản giữa bucket cùng Region |
| **CRR** | Cross-Region Replication, nhân bản sang Region khác |
| **Source/Destination** | Bucket nguồn / bucket nhận replica |
| **Replication rule** | Quy tắc lọc, đích, policy, encryption và thao tác cần nhân |
| **Historical replication** | Sao chép object có từ trước khi tạo rule |
| **Incremental replication** | Nhân bản các thay đổi phát sinh mới |
| **Async/Eventual consistency** | Sao chép không đồng bộ, đích bắt kịp sau một độ trễ |
| **Replication lag** | Khoảng thời gian từ khi ghi nguồn đến khi có replica |
| **RPO** | Recovery Point Objective, mức mất dữ liệu chấp nhận |
| **RTO** | Recovery Time Objective, thời gian phục hồi dịch vụ |
| **Versioning** | Lưu nhiều phiên bản của một object key |
| **Delete marker** | Phiên bản đánh dấu object đã xóa ở bucket bật versioning |
| **Permanent deletion** | Xóa vĩnh viễn một version cụ thể |
| **Lifecycle** | Quy tắc chuyển storage class/xóa object hoặc version theo thời gian |
| **RTC** | Replication Time Control cho các CRR region pairs được hỗ trợ |
| **Transfer Acceleration** | Tính năng tăng tốc truyền dữ liệu theo điều kiện, có phí |
| **RAM role** | Danh tính cấp quyền mà OSS replication service có thể assume |
| **Bucket Policy** | Chính sách cho phép/từ chối truy cập bucket/object |
| **SSE-OSS/SSE-KMS** | Mã hóa phía server dùng khóa OSS/KMS |
| **WORM** | Write Once, Read Many, bảo vệ object khỏi sửa/xóa trong retention |
| **Cutover/Failover** | Chuyển workload sang môi trường DR |
| **Failback** | Chuyển từ DR về nguồn sau khi phục hồi |
| **Single writer / split-brain** | Một nơi ghi chính / nhiều nguồn ghi xung đột |
| **SMQ/Event notification** | Cơ chế nhận event thay đổi/replication object |

## Tài liệu tham khảo chính thức

Các nguồn sau thuộc **Alibaba Cloud Documentation Center**, được đối chiếu theo nội dung cập nhật năm **2026**. Quyền, tính năng, Region pair, giá và quota có thể thay đổi: khi áp dụng phải kiểm tra tài liệu và console ở đúng tài khoản/Region.

1. [OSS – Data replication overview: SRR và CRR](https://www.alibabacloud.com/help/en/oss/user-guide/data-replication-2/).
2. [OSS – Cross-region replication overview](https://www.alibabacloud.com/help/en/oss/user-guide/cross-region-replication-overview/).
3. [OSS – Same-region replication overview](https://www.alibabacloud.com/help/en/oss/user-guide/srr/).
4. [OSS – CRR within the same account](https://www.alibabacloud.com/help/en/oss/user-guide/cross-region-replication-with-the-same-account).
5. [OSS – Cross-account cross-region replication](https://www.alibabacloud.com/help/en/oss/user-guide/cross-account-cross-region-replication).
6. [OSS – Same-account same-region replication](https://www.alibabacloud.com/help/en/oss/user-guide/copy-with-same-account-and-same-region).
7. [OSS – Cross-account same-region replication](https://www.alibabacloud.com/help/en/oss/user-guide/copy-across-accounts-in-the-same-region).
8. [OSS – Replication behavior with versioning, lifecycle, encryption and retention](https://www.alibabacloud.com/help/en/oss/user-guide/crr-in-specific-scenarios).
9. [OSS – Data replication FAQ and troubleshooting](https://www.alibabacloud.com/help/en/oss/user-guide/data-replication-troubleshooting).
10. [OSS – Required RAM permissions for data replication](https://www.alibabacloud.com/help/en/oss/user-guide/introduction-to-data-replication-permissions).
11. [OSS – Replication Time Control (RTC)](https://www.alibabacloud.com/help/en/oss/user-guide/rtc).
12. [OSS – Manage replication with ossutil](https://www.alibabacloud.com/help/en/oss/developer-reference/replication-1).
13. [OSS – Event notifications and ObjectReplication events](https://www.alibabacloud.com/help/en/oss/user-guide/real-time-processing-file-changes-oss-event-notifications).
14. [OSS – Traffic fees, including CRR traffic](https://www.alibabacloud.com/help/en/oss/traffic-fees).
15. [OSS – Data protection: versioning, backup and WORM](https://www.alibabacloud.com/help/en/oss/user-guide/data-protection-overview).
16. [OSS – Overview, durability and availability](https://www.alibabacloud.com/help/en/oss/user-guide/oss-overview).

**Ghi nhớ:** **SRR/CRR giải quyết việc có bản sao object ở bucket khác**, không tự tạo một ứng dụng DR hoàn chỉnh. Hãy quyết định rõ **bucket/Region/account, prefix, versioning, historical objects, delete markers, KMS, RPO và chi phí** trước khi tạo rule. Giữ **single writer**, kiểm tra replication progress và object thực, bảo vệ bản sao trước xóa nhầm bằng chính sách thích hợp, rồi **diễn tập failover/failback** thay vì chỉ tin vào trạng thái Enabled.
