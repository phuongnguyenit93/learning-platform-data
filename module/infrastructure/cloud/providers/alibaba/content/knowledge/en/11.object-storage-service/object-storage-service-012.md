# Retention, WORM và bảo vệ dữ liệu khỏi sửa xóa

Trong một hệ thống sử dụng **Alibaba Cloud Object Storage Service (OSS)**, việc lưu thành công một object chưa đồng nghĩa dữ liệu sẽ được giữ nguyên trong suốt thời hạn pháp lý hoặc nghiệp vụ. Một chương trình lỗi có thể ghi đè tệp, người vận hành vô tình xóa nhầm dữ liệu, quy tắc lifecycle có thể hết hạn quá sớm, hoặc một tài khoản bị chiếm quyền có thể gọi API xóa toàn bộ object. Với **hợp đồng, báo cáo tài chính, hồ sơ điện tử, chứng từ, nhật ký kiểm toán và bản backup cần chống can thiệp**, ứng dụng cần chính sách giữ dữ liệu (*retention*) và cơ chế bất biến (*immutability*) có hiệu lực mạnh hơn quyền IAM thông thường.

Alibaba Cloud OSS hỗ trợ **Write Once, Read Many (WORM)**: object được ghi và có thể đọc, nhưng **phiên bản dữ liệu đang được bảo vệ không được sửa hoặc xóa trong thời hạn đã định**, ngay cả bởi chủ bucket khi chính sách compliance đã có hiệu lực. Trong thực tế cần phối hợp thêm **versioning, lifecycle, RAM/bucket policy, mã hóa, audit, backup và giám sát chi phí**. Những cơ chế này giải quyết các loại rủi ro khác nhau; không có một nút bật duy nhất giúp chống mọi hình thức mất dữ liệu.

Bài thuộc chương **Object Storage Service** của module **CLOUD_PROVIDERS_ALIBABA**. Người học triển khai và vận hành ứng dụng Alibaba Cloud từ tài khoản và phân quyền, VPC/ECS, OSS/cơ sở dữ liệu đến container, serverless, sự kiện, giám sát và tối ưu chi phí. Tình huống xuyên suốt là doanh nghiệp lưu **hợp đồng và chứng từ giao dịch** trong OSS, phải bảo vệ bản đã chốt trong **365 ngày**, vẫn cho phép tiếp nhận tài liệu mới, đồng thời có khả năng phục hồi trường hợp một API tạo *delete marker* làm tệp tạm thời không hiển thị.

> **Cảnh báo vận hành:** bật/khóa WORM có thể tạo ra ràng buộc **không thể đảo ngược** và phí lưu trữ kéo dài cho đến khi hết retention. Các thao tác thay đổi WORM trong bài chỉ được mô tả nhằm đào tạo; không thực thi trên bucket thật nếu chưa được chủ dữ liệu, pháp chế/compliance và người duyệt ngân sách phê chuẩn. Ví dụ bucket, key và phiên bản đều là dữ liệu giả lập.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **retention period**, **WORM**, **versioning**, **lifecycle expiration**, **replication** và **backup** theo hiệu quả bảo vệ dữ liệu.
2. Giải thích chính xác **BucketWorm** (bảo vệ ở mức bucket) và **ObjectWorm** (giữ riêng từng object/version), kể cả điều kiện dùng **ObjectWorm theo lời mời**.
3. Mô tả vòng đời BucketWorm **InProgress → Locked**, cửa sổ 24 giờ và giới hạn **chỉ tăng, không được giảm** thời hạn sau khi khóa.
4. Phân tích tương tác WORM với versioning, ghi cùng object key, delete marker, version ID và lifecycle.
5. Thiết kế quyền RAM/bucket, ghi nhận thao tác qua **ActionTrail**, kiểm tra khả năng restore và bảo vệ bucket không công khai.
6. Lập kế hoạch giữ tài liệu, ngân sách các bản version, chuyển storage class và đánh giá ảnh hưởng của việc không được xóa dữ liệu sớm.
7. Điều tra các lỗi `409 FileImmutable`, `403 AccessDenied`, `404 Not Found` và tình huống object chưa thể xóa khi đã hết kế hoạch nghiệp vụ.
8. Hoàn thành bài thực hành **đọc và phân tích chính sách** mà không khóa hoặc xóa bất kỳ dữ liệu thật nào.

## 2. Năm loại rủi ro cần phân biệt

| Rủi ro | Hậu quả | Kiểm soát chính |
|---|---|---|
| Người dùng vô tình ghi đè hợp đồng | Mất nội dung đã ký | Versioning, WORM cho phiên bản đã chốt |
| Operator/API xóa tệp hoặc phiên bản | Không thể khôi phục bằng GET thông thường | WORM, versioning và backup |
| Tài khoản bị chiếm quyền gọi DeleteObject | Có thể phá lịch sử hoặc làm object tạm ẩn | WORM chống xóa phiên bản đang bảo vệ, IAM và audit; kiểm tra delete marker |
| Ứng dụng ghi nội dung **sai ngay lần đầu** | Dữ liệu bị khóa nhưng không đúng | Kiểm duyệt trước khi chốt, lưu manifest/hash, nghiệp vụ sửa sai bằng phiên bản bổ sung |
| Hỏng cấu hình, region mất khả dụng hoặc mất quyền đọc | Không truy cập được dù dữ liệu còn | Backup/DR, replicated copy, network và quy trình phục hồi độc lập |

**WORM là biện pháp bảo vệ tính bất biến của dữ liệu đã lưu, không phải công cụ xác nhận dữ liệu đầu vào là đúng.** Một hợp đồng sai ngày ký vẫn có thể được lưu bất biến trong 365 ngày. Phải thiết kế **workflow phê duyệt**, kiểm tra hash, xác nhận phiên bản và chính sách bổ sung/chỉnh chính có dấu vết.

## 3. Khái niệm: retention, immutable object và Object Lock

**Retention period** là khoảng thời gian một object/version phải được giữ trước khi được phép xóa hoặc sửa theo quy tắc WORM. **WORM (Write Once, Read Many)** cho phép ghi dữ liệu rồi đọc lại nhiều lần, nhưng ngăn sửa/xóa nội dung được bảo vệ trước khi kết thúc retention.

Trong OSS có hai cách triển khai khác nhau:

- **Bucket-level retention policy (BucketWorm):** đặt một khoảng thời gian theo **ngày** áp dụng đồng đều cho các object trong bucket. Chế độ khóa bucket WORM tạo chính sách bất biến cho dữ liệu thuộc phạm vi đó.
- **Object-level retention policy (ObjectWorm):** bật tính năng ở bucket có versioning, sau đó đặt **chế độ và ngày giữ đến (retain-until date)** cho từng phiên bản object; các object mới có thể thừa hưởng policy mặc định. Theo hướng dẫn ngày **21/09/2026**, tính năng này **chỉ mở theo lời mời**.

Không dùng tên “Object Lock” chung chung để suy đoán OSS hỗ trợ mọi cơ chế của nhà cung cấp cloud khác. Đặc biệt, **ObjectWorm OSS hiện chỉ hỗ trợ `COMPLIANCE`**, không mặc định có **GOVERNANCE mode hoặc legal hold** giống các hệ thống khác.

### WORM bảo vệ đối tượng nào?

Phạm vi bảo vệ phải được hiểu ở **object version** thay vì chỉ theo tên đường dẫn hiển thị:

- Với bucket **không bật versioning**, ghi đè/xóa object đang được bảo vệ bị chặn.
- Với bucket **có versioning**, một object có thể có nhiều version. WORM bảo vệ **nội dung từng version** chưa hết thời hạn; thao tác upload cùng key có thể tạo **version mới** mà không sửa version cũ.
- **Delete marker** là một trạng thái đặc biệt của versioning, **không được WORM bảo vệ**. Một delete marker có thể khiến GET theo key trả `404` dù các version dữ liệu cũ vẫn còn nguyên và không được xóa vĩnh viễn.

Do vậy câu “WORM chặn mọi lời gọi DeleteObject” là **quá rộng** trong trường hợp versioning bật. Điều chắc chắn cần kiểm chứng là **các phiên bản dữ liệu đang trong thời gian bảo vệ không thể bị xóa vĩnh viễn hoặc sửa nội dung**.

## 4. Bản đồ phối hợp các lớp bảo vệ

~~~mermaid
flowchart TB
    APP["Ứng dụng ECS / ACK / Function Compute"] -->|"PUT / GET qua TLS + STS"| OSS["OSS bucket private"]
    IAM["RAM + bucket policy"] -. "Quyền API" .-> OSS
    OSS --> VER["Versioning: giữ lịch sử version"]
    OSS --> WORM["BucketWorm HOẶC ObjectWorm"]
    OSS --> LIFE["Lifecycle: chuyển tier, expire sau thời hạn cho phép"]
    OSS --> AUDIT["ActionTrail management & data events"]
    OSS --> BACK["Backup/replication sang phạm vi quản trị độc lập"]
    VER --> RESTORE["Phục hồi từ version ID"]
    WORM -. "Chặn sửa/xóa dữ liệu được bảo vệ" .-> VER
    LIFE -. "Không xóa version còn trong retention" .-> WORM
~~~

| Cơ chế | Chống ghi đè | Chống xóa vĩnh viễn | Phục hồi nội dung cũ | Bị giới hạn bởi |
|---|---|---|---|---|
| **RAM/bucket policy** | Hạn chế thao tác theo quyền | Hạn chế thao tác theo quyền | Không giữ version tự động | Quyền quản trị policy có thể bị thay đổi |
| **Versioning** | Giữ bản cũ khi upload key trùng | Không ngăn người có quyền xóa **version ID** | Có, nếu version còn | Lifecycle, DeleteObjectVersion và quyền phù hợp |
| **BucketWorm Locked** | Bảo vệ bản đang trong retention | Có, cho dữ liệu version được bảo vệ | Nếu kết hợp versioning | Scope bucket và thời hạn đã khóa |
| **ObjectWorm COMPLIANCE** | Bảo vệ từng version được gắn retention | Có, trong thời gian retain-until | Kết hợp versioning | Tính năng invitation-only và chính sách đã đặt |
| **Lifecycle** | Không | Có thể tự xóa khi đến ngày | Không tự backup | Phải không xung đột retention |
| **Replication** | Tạo bản sao theo cấu hình | Phụ thuộc policy ở đích | Phụ thuộc versioning/retention đích | Lỗi đồng bộ hoặc xóa cũng có thể lan truyền |
| **Backup độc lập** | Giữ bản tại thời điểm backup | Theo retention/immutability riêng | Có, khi đã sao lưu và thử restore | RPO, RTO, retention và quyền tách biệt |

**Nguyên tắc:** dùng **versioning** để có lịch sử phiên bản; dùng **WORM** nếu phải **ngăn xóa/sửa phiên bản trước thời hạn**; dùng **backup/replication độc lập** để xử lý thảm họa và mất quyền truy cập; dùng **IAM/Audit** để ngăn sai sót từ đầu và điều tra tác nhân.

## 5. BucketWorm: phạm vi bucket và thời hạn theo ngày

### 5.1. Điều kiện trước khi bật

Đối với BucketWorm theo hướng dẫn OSS cập nhật **08/10/2026**:

- Có một OSS bucket phù hợp; **BucketWorm và ObjectWorm loại trừ lẫn nhau** trên cùng bucket.
- Không bật BucketWorm cùng **OSS-HDFS** trên một bucket.
- Trạng thái versioning phải đáp ứng yêu cầu sản phẩm. Hướng dẫn hiện hành nêu trạng thái **Enabled hoặc Disabled** khi cấu hình; tránh bắt đầu ở `Suspended` và xác minh trên Console.
- Người thực thi có quyền tạo WORM tương ứng và được phê duyệt về thời hạn.
- Có thống kê object hiện tại, chủ sở hữu, vòng đời dữ liệu, quy tắc lifecycle và khả năng trả phí giữ dữ liệu.

**Điểm cập nhật cần chú ý:** một số trang SDK/CLI cũ năm 2026 còn mô tả BucketWorm không dùng cùng versioning. **Hướng dẫn BucketWorm ngày 08/10/2026 đã mô tả rõ khả năng kết hợp hai tính năng** và giới hạn khi chuyển trạng thái versioning. Ưu tiên xác nhận thông số hiện hành của **bucket/region/API đang dùng**, không copy nguyên các tiền đề từ một trang SDK cũ.

### 5.2. Trạng thái InProgress và Locked

~~~mermaid
stateDiagram-v2
    [*] --> InProgress: Tạo policy (ví dụ 365 ngày)
    InProgress --> Locked: Lock trong 24 giờ
    InProgress --> Expired: Hết 24 giờ không lock
    InProgress --> Cancelled: Hủy khi chưa lock, nếu có quyền
    Locked --> Locked: Chỉ tăng retention
    Expired --> [*]
    Cancelled --> [*]
~~~

**InProgress** là giai đoạn sau khi tạo chính sách, kéo dài **24 giờ**. Dữ liệu được bảo vệ trong thời gian này, nhưng chủ bucket/người được ủy quyền vẫn có thể **hủy policy nếu chưa khóa**. Nếu không khóa trước khi hết 24 giờ, policy trở nên không còn hiệu lực.

**Locked** là trạng thái sau thao tác khóa thành công. Không thể **hủy policy hoặc rút ngắn thời hạn**; chỉ có thể **gia hạn**. Khi thử sửa hoặc xóa dữ liệu đang được bảo vệ, OSS có thể trả **`409 FileImmutable`**.

**Điều kiện quan trọng:** “đã bấm Create Policy” khác “đã Lock thành công”. Với yêu cầu compliance, phải xác minh **trạng thái Locked** từ Console hoặc API và lưu chứng cứ audit.

### 5.3. Retention kéo dài bao lâu?

BucketWorm đặt **Retention Period** theo ngày, trong phạm vi **1–25.550 ngày** theo tài liệu hiện hành. Mỗi object được giữ theo thời hạn đó kể từ thời điểm sửa đổi cuối (*last modified time*) dùng trong mô hình policy của dịch vụ.

Ví dụ đặt 30 ngày, một object được upload ngày T và không bị thay đổi nội dung sẽ có thời hạn giữ khoảng **T + 30 ngày**. Nếu object đã được tạo **trước khi bật WORM**, cần kiểm tra thời điểm đã upload/sửa đổi; **không mặc định mọi object cũ được cộng thêm 30 ngày kể từ lúc bật WORM**.

Hãy dùng timestamp từ OSS và kết quả truy vấn WORM để đánh giá một trường hợp thực. Không tự tính chính xác đến giây bằng **múi giờ địa phương** khi sản phẩm đang dùng timestamp chuẩn UTC và ngày retention.

### 5.4. Hành vi sau khi khóa

| Thao tác | Với object chưa hết retention |
|---|---|
| `GetObject` hoặc đọc object | Được phép nếu IAM/bucket policy cho phép |
| `PutObject` với key mới | Được phép theo policy và quota |
| Ghi đè object đang được bảo vệ khi **versioning Disabled** | Bị chặn |
| Upload cùng key khi **versioning Enabled** | Có thể tạo version mới, không sửa version cũ |
| Xóa **vĩnh viễn** version còn được bảo vệ | Bị chặn |
| `DeleteObject` không chỉ định version ID khi versioning Enabled | Có thể tạo **delete marker**, làm key tạm ẩn |
| Xóa toàn bộ bucket có version chưa hết hạn | Không được phép |
| Rút ngắn retention hoặc hủy Locked policy | Không được phép |
| **Gia hạn** retention | Được phép theo quyền và điều kiện sản phẩm |
| Lifecycle transition sang storage class khác | Có thể thực hiện theo điều kiện, vẫn giữ immutability |
| Lifecycle expiration cố xóa version đang được bảo vệ | Không được xóa trước khi hết retention |

Chỉ xem `409 FileImmutable` là bằng chứng về một **hành động bị chặn**, không phải bằng chứng rằng toàn bộ cơ chế backup/DR đã hoạt động. Mọi test ghi/xóa thực tế cần cô lập trong **bucket lab** có phê duyệt.

## 6. ObjectWorm: chính sách riêng từng object/version

**ObjectWorm** là tính năng triển khai **object-level retention** được công bố trong năm 2026. Theo hướng dẫn OSS **21/09/2026**, tính năng **invitation-only**: nếu account không nhìn thấy trong Console hoặc API từ chối, cần liên hệ hỗ trợ để xác nhận eligibility.

### 6.1. Điều kiện không thể bỏ qua

- Bucket phải **bật versioning** trước khi bật ObjectWorm.
- **Không có BucketWorm** trên cùng bucket.
- Khi bật ObjectWorm, tính năng này **không thể vô hiệu hóa**; trạng thái versioning cũng không thể bị tắt theo quy định.
- Chế độ hiện được hỗ trợ là **`COMPLIANCE`**.
- Ngày giữ được thiết lập là **`RetainUntilDate`** của object version, theo **ISO 8601 UTC** khi gọi API.
- ObjectWorm cho phép cấu hình **default retention policy** áp cho object **mới**, nhưng có lựa chọn **Not Set** (không tự bảo vệ object mới).

**Cảnh báo:** nếu bật tính năng ObjectWorm nhưng để **Not Set** và không đặt retention riêng cho object, **không có nghĩa mọi object đều đang bất biến**. Cần kiểm tra policy thực sự gắn vào từng version.

### 6.2. Default retention và override

Ví dụ một bucket cần giữ tài liệu giao dịch mặc định 365 ngày, nhưng hợp đồng pháp lý riêng phải giữ 7 năm:

| Object | Quy tắc | Ý nghĩa |
|---|---|---|
| `invoices/2026/INV-001.pdf` | Default COMPLIANCE 365 ngày | Được bảo vệ theo policy của object mới |
| `contracts/2026/CT-001.pdf` | Retain-until riêng 7 năm | Policy riêng của version được ưu tiên |
| `tmp/import-staging.txt` | Nếu default là Not Set và chưa đặt riêng | Có thể **không được** WORM bảo vệ |
| Version cũ đã tồn tại trước lúc bật ObjectWorm | Phải cấu hình riêng nếu cần | Default mới không hồi tố lên mọi version |

Khi **`RetainUntilDate`** đã có hiệu lực, trong COMPLIANCE chỉ được **kéo dài** thời hạn, không rút ngắn. Điều này bảo vệ các tài liệu quan trọng nhưng cũng là lý do không bật policy hàng chục năm khi chưa hoàn tất thẩm định nhu cầu.

### 6.3. So sánh BucketWorm và ObjectWorm

| Đặc điểm | BucketWorm | ObjectWorm |
|---|---|---|
| Phạm vi | Toàn bộ object trong bucket | Từng object version; có thể có default cho object mới |
| Thời hạn | Số ngày tương đối với object timestamp | `RetainUntilDate` tuyệt đối, chính xác đến giây |
| Versioning | Có thể Disabled hoặc Enabled theo hướng dẫn mới | **Phải Enabled** |
| Bật cùng cơ chế còn lại | Không | Không |
| Khả dụng | Theo hỗ trợ BucketWorm OSS | **Invitation-only** tại thời điểm tài liệu 09/2026 |
| Chế độ | Chính sách WORM compliance ở bucket | Chỉ `COMPLIANCE` hiện được hỗ trợ |
| Lock/quy trình | Tạo InProgress, **Lock trong 24 giờ** | Bật tính năng irreversible; đặt policy ở bucket default/object |
| Phù hợp | Kho hồ sơ có cùng retention | Hồ sơ nhiều loại cần hạn giữ khác nhau |

**Nếu ObjectWorm chưa được cấp:** không tự tạo một bucket có retention bằng nhau cho tất cả tài liệu nếu thời hạn pháp lý khác nhau. Có thể chia **nhiều bucket BucketWorm theo phân loại và retention**, hoặc thực hiện thiết kế chờ tính năng chính thức. Không giả mạo tính năng bằng IAM deny rồi quảng cáo là WORM compliance.

### 6.4. XML/API mẫu để hiểu chính sách object

Ví dụ mẫu **phần thân cấu hình**, **không thực thi** trong buổi học:

~~~xml
<Retention>
  <Mode>COMPLIANCE</Mode>
  <RetainUntilDate>2028-12-31T00:00:00.000Z</RetainUntilDate>
</Retention>
~~~

Đối với API `PutObjectRetention`, cần bucket có ObjectWorm và quyền `oss:PutObjectRetention`. Nếu đặt retention cho **version cụ thể**, cần truyền đúng **version ID**; bỏ version ID thường áp cho version hiện hành.

**Không dùng XML này trong production trước khi kiểm tra pháp lý**. Mốc 2028-12-31 ở đây là dữ liệu minh họa, không phải thời hạn được đề xuất cho doanh nghiệp.

### 6.5. Các hành vi cần biết

- Khi ObjectWorm bật, **new object** sẽ nhận default retention nếu default được cấu hình.
- Một **object-specific retention** ưu tiên hơn default; trong COMPLIANCE, không được rút ngắn ngày kết thúc đã có.
- **Delete marker không được bảo vệ**; nó vẫn có thể được tạo/xóa nhưng không xóa được version dữ liệu chưa hết hạn.
- Multipart upload **parts** không được ObjectWorm bảo vệ; chỉ object version được cam kết mới là đối tượng retention.
- Theo tài liệu hiện hành, **Append Object không hỗ trợ trên bucket có default object-level retention**; cũng có hạn chế thay object ACL của version đang giữ.
- **Replication không tự chép cấu hình ObjectWorm** sang đích. Bucket đích phải có retention phù hợp được cấu hình **độc lập**.

## 7. Versioning: lịch sử phiên bản khác bất biến

### 7.1. Ba trạng thái versioning

| Trạng thái | Ghi cùng object key | Xóa không kèm version ID |
|---|---|---|
| **Disabled** | Thay object cũ (nếu không có WORM chặn) | Xóa nội dung, không có lịch sử tự động |
| **Enabled** | Tạo **version ID mới**, giữ version trước | Tạo **delete marker**, giữ các bản cũ |
| **Suspended** | Semantics phiên bản `null` khác Enabled; có thể thay version `null` | Có thể tạo marker `null` và ảnh hưởng bản `null` |

Với versioning Enabled, versioning bảo vệ các lần ghi đè vô ý; nhưng một người có `oss:DeleteObjectVersion` và không gặp WORM restriction **có thể xóa vĩnh viễn một version cụ thể**. Vì thế versioning đơn thuần chưa đủ cho hồ sơ phải giữ bất biến theo nghĩa compliance.

### 7.2. Dòng thời gian upload và delete marker

~~~mermaid
sequenceDiagram
  participant A as Client A
  participant OSS as OSS có Versioning + WORM
  participant B as Client B
  A->>OSS: PUT contracts/C-101.pdf (nội dung A)
  OSS-->>A: Version v1, retained
  A->>OSS: PUT cùng key (nội dung B)
  OSS-->>A: Version v2 mới, v1 vẫn retained
  B->>OSS: DELETE key không có versionId
  OSS-->>B: Delete marker v3
  B->>OSS: GET key không có versionId
  OSS-->>B: 404 do v3 là marker
  B->>OSS: GET key với versionId=v1
  OSS-->>B: Nội dung A nếu được cấp quyền
~~~

Sơ đồ dùng version ID ngắn v1/v2/v3 cho dễ đọc; OSS version ID thực tế khác.

**Đây là tình huống quan trọng khi phòng ransomware:** WORM có thể giữ nguyên **v1/v2**, nhưng `DELETE` thông thường tạo marker khiến ứng dụng xem như file đã mất. Do đó vận hành cần quy trình **ListObjectVersions → xác định version hợp lệ → copy version đã chọn thành bản mới hoặc xử lý marker theo quyền/chính sách**.

Không tự xóa delete marker trong mọi trường hợp: đôi khi đó là **yêu cầu xóa logic có chủ ý**. Trước khi khôi phục cần có phiếu phê duyệt, nguồn gốc và audit.

### 7.3. Phục hồi version như thế nào?

1. Xác minh đúng **bucket, object key, version ID và trạng thái WORM**.
2. Liệt kê **historical versions** và **delete markers** trong OSS Console.
3. Chọn phiên bản có nội dung đúng dựa trên metadata, hash/manifest và người phê duyệt.
4. Ưu tiên **copy version cũ thành version hiện hành** nếu business case cho phép; cách này giữ lại lịch sử thay vì xóa một version.
5. Với delete marker, chỉ xóa marker nếu đã đánh giá tác động và có quyền phù hợp; **DeleteObjectVersion là hành động phá hủy**.
6. Xác minh GET theo key/version, quyền ứng dụng và ghi lại change ticket.

**Lưu ý:** khôi phục một version bằng copy sẽ tạo **một phiên bản mới**, phiên bản này có thể được WORM bảo vệ theo policy hiện hành, kéo theo thêm dung lượng lưu trữ.

## 8. Lifecycle, WORM và bản lưu trữ lạnh

**OSS Lifecycle** có thể chuyển object sang lớp lưu trữ chi phí thấp hoặc xóa object/previous versions theo thời hạn. Khi kết hợp WORM, phải tách:

- **Transition:** đổi storage class, vẫn phải bảo toàn tính bất biến của dữ liệu.
- **Expiration/delete:** xóa dữ liệu, **không được phá WORM retention** của phiên bản còn được bảo vệ.

### 8.1. Ví dụ kế hoạch retention 365 ngày

Một nhóm lưu hóa đơn 365 ngày và thường chỉ truy cập trong 30 ngày đầu:

| Giai đoạn | Policy dự kiến | Kiểm tra |
|---|---|---|
| Ngày 0 | Upload object, xác nhận hash/metadata | Có version ID, đúng owner và classification |
| Ngày 0–30 | OSS Standard, WORM đang bảo vệ | Không xóa/ghi đè protected version |
| Ngày 31–365 | Chuyển class ít truy cập theo lifecycle | Tier hỗ trợ, retrieval phí/thời gian hợp lệ |
| Sau ngày 365 | Hết retention **của từng version**, chưa chắc tự xóa | Có policy expiration riêng, không có legal/business hold khác |
| Sau phê duyệt hủy | Lifecycle hoặc xóa theo quy trình | Audit, version list và chính sách tuân thủ |

**Retention expiry ≠ automatic deletion.** Hết thời gian WORM chỉ có nghĩa phiên bản **có thể trở lại được phép** xóa theo policy/quyền; muốn tự động xóa cần lifecycle rule phù hợp và không còn ràng buộc nào khác.

### 8.2. Versioning gây tăng dung lượng

Giả sử một bản hợp đồng 8 MiB được upload 12 lần vào cùng key trong một tháng. Với versioning Enabled và giữ cả các version, OSS có thể lưu khoảng **12 × 8 MiB = 96 MiB**, chưa tính metadata/tính phí làm tròn theo class. WORM bảo vệ mọi phiên bản trong thời hạn nên lifecycle không thể dọn những version đó sớm.

Với **1 triệu hợp đồng**, lỗi API ghi đè nhiều lần có thể khiến GB-month tăng mạnh. Giải pháp là:

- Dùng **immutable key** gắn contract ID + revision/version nghiệp vụ, giảm ghi vô nghĩa.
- Chỉ lưu **phiên bản được duyệt** trong bucket WORM; staging/raw đặt tại bucket có chính sách khác.
- Với ObjectWorm, phân biệt default retention và retention riêng khi sử dụng.
- Thiết lập lifecycle **transition** đúng tier; không cố dùng expiration để vượt qua WORM.
- Theo dõi **current và noncurrent versions** cùng delete marker/multipart parts.

### 8.3. Archive và restoration

Một tệp chuyển sang Archive/Cold Archive có thể cần **restore** trước khi đọc ngay, tùy class và cơ chế. Nếu kiểm toán yêu cầu xuất hợp đồng trong **5 phút**, không thể chọn class có thời gian khôi phục lâu chỉ vì phí GB-month thấp.

**WORM không bảo đảm RTO đọc dữ liệu**, chỉ bảo vệ tính bất biến. Luôn đối chiếu storage class, thời gian restore, retrieval fee, minimum storage duration và nhu cầu nghiệp vụ.

## 9. Thiết kế kiến trúc: staging, duyệt, chốt lưu trữ

Để tránh khóa nhầm tài liệu sai, nên tách **working data** khỏi **compliance archive**:

~~~mermaid
flowchart LR
  U["Client/ERP"] --> ST["OSS staging bucket: private"]
  ST --> V["Kiểm tra malware, schema, hash, nghiệp vụ"]
  V --> AP{"Duyệt tài liệu?"}
  AP -->|"Không"| RE["Báo lỗi/chỉnh sửa ở staging"]
  AP -->|"Có"| CP["Copy/PUT immutable key sang OSS archive"]
  CP --> W["Archive bucket: versioning + WORM"]
  W --> READ["Audit / download được ủy quyền"]
  W -. "Event/action" .-> A["ActionTrail/SLS"]
  W -. "Backup copy theo retention độc lập" .-> DR["DR / secondary archive"]
~~~

### Các lớp kiểm soát trong pipeline

1. **Staging bucket:** private, tạm giữ upload; malware scan/validation/metadata check; không áp retention dài hạn lên file chưa duyệt.
2. **Application approval:** nhận business ID, người ký, thời gian, hash, trạng thái phê duyệt và audit event.
3. **Copy/PUT final:** ghi một key bất biến như `contracts/2026/C-101/rev-0001.pdf`, lưu version ID/ETag và manifest kiểm chứng.
4. **WORM archive bucket:** đã được thiết kế retention đúng và khóa theo quy trình; chỉ tài khoản/role được phép ghi file đã duyệt.
5. **Read-only consumer:** RAM role chỉ `GetObject`/List theo phạm vi, không có quyền xóa/đổi policy.
6. **Backup/secondary copy:** thiết lập retention/permission độc lập ở đích và kiểm tra khả năng đọc sau restore.
7. **Audit:** lưu request ID, version ID, policy state, actor, kết quả phê duyệt; kiểm chứng định kỳ.

**Không dựa vào ETag như một hash nội dung phổ quát** nếu object được multipart upload hoặc có mã hóa/cơ chế upload đặc biệt. Khi cần chứng minh tính toàn vẹn, quản lý **SHA-256 do ứng dụng tính và lưu trong manifest riêng có bảo vệ**; khi kiểm tra, tải/đọc theo version và đối chiếu hash.

## 10. Quy trình thiết lập BucketWorm trên Console

Đây là **runbook mô tả**, không phải thao tác được thực hiện trong bài. Trước khi làm thật phải duyệt thời hạn, đối tượng lưu và chi phí.

### Bước A — Tiền kiểm

Ghi:

| Trường | Giá trị cần xác nhận |
|---|---|
| Account/Region | Chủ sở hữu, region OSS và data residency |
| Bucket | Bucket dùng riêng cho hồ sơ cần retention đồng nhất |
| OSS-HDFS | Không bật nếu BucketWorm |
| Versioning | Disabled hoặc Enabled phù hợp thiết kế; không để trạng thái mâu thuẫn |
| WORM type | BucketWorm, không bật ObjectWorm cùng bucket |
| Retention | Ví dụ **365 ngày** đã được pháp chế duyệt |
| Dữ liệu cũ | Inventory, object count, last modified, version list |
| Lifecycle | Transition và expiration không vi phạm WORM |
| Budget | Đủ khả năng lưu ít nhất thời gian retention, gồm versions |
| IAM roles | Người tạo, người khóa, người đọc, auditor tách biệt |
| Test plan | Không dùng production bucket để chạy thử khóa lần đầu |

### Bước B — Create policy

Trong **OSS Console → Buckets → bucket → Content Security → Bucket-level Retention Policy → Create Policy**, nhập số ngày phù hợp. Policy bắt đầu ở **InProgress** và bảo vệ dữ liệu trong thời gian 24 giờ trước khi khóa.

Ghi **WormId**, thời điểm UTC và tài khoản người khởi tạo. Kiểm tra nội dung và thời hạn bằng **read-only query**.

### Bước C — Hai người xác nhận trước khi khóa

Tối thiểu một người vận hành và một người chịu trách nhiệm dữ liệu/compliance kiểm tra:

- Đúng **bucket ID/account/region** và phân loại dữ liệu.
- **Retention không quá dài** hoặc quá ngắn so với yêu cầu.
- Các job có hành vi cập nhật/xóa object sẽ không bị hỏng sau Lock.
- Chính sách lifecycle, versioning, replication, quyền RAM và backup không mâu thuẫn.
- Khoản chi phí dài hạn được phê duyệt.

### Bước D — Lock trong 24 giờ

Sau phê duyệt, thực hiện thao tác **Lock** trên policy đúng. **Đây là bước không thể đảo ngược**: không thể giảm thời hạn hoặc hủy policy Locked.

Ghi lại bằng chứng **state=Locked** và retention days. Đừng nhầm việc có thể **Extend** với việc có thể “Edit tự do”.

### Bước E — Giám sát sau khóa

Xác minh upload mới/read vẫn hoạt động theo quyền, đồng thời kiểm tra hành vi ghi đè/xóa trên **dataset lab được phê duyệt riêng**. Theo dõi `409 FileImmutable`, các job lỗi bất thường, phiên bản bị tạo mới, delete markers, dung lượng noncurrent và phí lưu trữ.

## 11. API, ossutil và quyền cần dùng

### 11.1. Quyền WORM và nguyên tắc tối thiểu

| Hành động | RAM action liên quan | Rủi ro |
|---|---|---|
| Tạo BucketWorm | `oss:InitiateBucketWorm` | Có thể tác động toàn bucket |
| Lock BucketWorm | `oss:CompleteBucketWorm` | **Không thể hủy/rút ngắn** |
| Kéo dài BucketWorm | `oss:ExtendBucketWorm` | Tăng nghĩa vụ lưu trữ và chi phí |
| Truy vấn BucketWorm | `oss:GetBucketWorm` | Read-only |
| Hủy InProgress khi còn điều kiện | `oss:AbortBucketWorm` | Chỉ khi chưa Lock/đúng thời hạn |
| Bật ObjectWorm | `oss:PutBucketObjectWormConfiguration` | **Không thể tắt tính năng** |
| Đặt Object retention | `oss:PutObjectRetention` | Không được rút ngắn COMPLIANCE |
| Đọc/xóa object | `oss:GetObject`, `oss:DeleteObject`, `oss:DeleteObjectVersion` | Phải tách quyền theo vai trò |

**Tách người có quyền `CompleteBucketWorm` khỏi ứng dụng upload hàng ngày.** Đặc biệt, không cấp cho mọi worker ECS/ACK quyền tạo/hủy/gia hạn policy hay xóa version. Hệ thống máy chỉ nên có quyền ghi **prefix đã được phê duyệt** hoặc chỉ đọc, bằng RAM role + STS thay cho AccessKey lâu dài.

### 11.2. Truy vấn read-only với ossutil 2.x

Ví dụ minh họa dành cho **bucket lab đã có** và tài khoản có quyền đọc WORM. Các lệnh chỉ truy vấn, không làm thay đổi dữ liệu:

~~~bash
# Thay tên bucket bằng giá trị thật của lab đã cấp; không dùng khóa trong lệnh.
ossutil api get-bucket-worm \
  --bucket compliance-archive-example \
  --output-format json

# Xem trạng thái versioning của bucket.
ossutil api get-bucket-versioning \
  --bucket compliance-archive-example \
  --output-format json

# Xem danh sách version (đọc-only) với phạm vi prefix đã cấp quyền.
ossutil api list-object-versions \
  --bucket compliance-archive-example \
  --prefix contracts/2026/ \
  --max-keys 100
~~~

Nếu CLI trả mã lỗi do thiếu quyền hoặc bucket chưa có policy, cần đọc **error code và RequestId**. `GetBucketWorm` không trả Locked khi policy chưa được tạo. Cấu trúc CLI khác nhau giữa **ossutil 1.x và 2.x**; bài này chọn **ossutil 2.x** và nên kiểm tra `ossutil api ... --help` theo version cài đặt.

### 11.3. API tạo/khóa để đọc hiểu, không chạy

Theo tài liệu OSS, BucketWorm có các API **`InitiateBucketWorm` → `CompleteBucketWorm` → `GetBucketWorm`**, và sau Lock có **`ExtendBucketWorm`**. Các tên API/CLI dưới đây chỉ để người học phân loại:

~~~text
CHỈ ĐỌC HIỂU - KHÔNG THỰC THI TRONG BÀI LAB

InitiateBucketWorm: tạo retention policy (InProgress)
CompleteBucketWorm: chuyển thành Locked, không thể hoàn tác
GetBucketWorm: đọc trạng thái và retention
ExtendBucketWorm: chỉ tăng retention khi đã Locked
AbortBucketWorm: chỉ hủy khi chưa Locked và đủ điều kiện

PutBucketObjectWormConfiguration: bật ObjectWorm (irreversible)
PutObjectRetention: đặt COMPLIANCE RetainUntilDate cho version
~~~

Khi viết automation production, cần hai bước approval tách biệt, ghi policy ID và log kết quả, **không thực thi Complete/PutBucketObjectWormConfiguration như side effect của một script triển khai thông thường**.

## 12. RAM và bucket policy: vì sao không thay WORM?

**RAM policies và OSS bucket policies** có thể ngăn một role gọi `DeleteObject` hoặc `PutObject`. Đó là **access control**, không phải cam kết bất biến độc lập quyền quản trị. Người có quyền thay policy có thể nới quy tắc, còn WORM compliance vẫn chặn xóa protected version trong thời hạn.

### 12.1. Ví dụ logic Deny cho ứng dụng đọc tài liệu

~~~json
{
  "Version": "1",
  "Statement": [
    {
      "Effect": "Deny",
      "Action": [
        "oss:DeleteObject",
        "oss:DeleteObjectVersion"
      ],
      "Resource": [
        "acs:oss:*:*:compliance-archive-example/*"
      ]
    }
  ]
}
~~~

Đây là **ví dụ RAM policy** có tác dụng **phủ định quyền xóa** trong phạm vi object của bucket được nêu. Nó không tự cấp quyền GET; ứng dụng vẫn cần `Allow` thích hợp từ các policy khác và không phải mọi role đều được gắn policy này.

**Đừng gọi mẫu Deny là WORM.** Nếu policy quản trị được gỡ/sửa, quyền API thay đổi. Hãy áp least privilege đồng thời bật WORM theo yêu cầu lưu trữ bất biến.

### 12.2. Bucket private, TLS, SSE và KMS

- Đặt **bucket private** mặc định cho hồ sơ nhạy cảm.
- Dùng **HTTPS** cho OSS SDK/API; hạn chế public endpoint theo mạng và chính sách.
- Mã hóa **server-side encryption** (SSE-OSS/SSE-KMS khi phù hợp) và quản trị KMS key.
- Bảo vệ **quyền decrypt/read** riêng với quyền retention; WORM không bảo đảm key mã hóa luôn truy cập được.
- Với application hợp đồng, kiểm soát user authorization và ký URL thời hạn ngắn nếu cần tải tệp.
- Hạn chế cross-account và signed URL không cần thiết; tránh in link/token ra log.

**Rủi ro “không đọc được nhưng không bị xóa”:** nếu KMS key bị vô hiệu hóa hoặc quyền giải mã bị mất, object WORM vẫn còn nhưng ứng dụng không truy xuất được. Cần thiết kế key management và recovery độc lập với retention.

## 13. ActionTrail, SLS và bằng chứng kiểm toán

### 13.1. Hai loại sự kiện

**ActionTrail** ghi nhận thao tác quản trị Alibaba Cloud (**management events**) như thay đổi bucket/policy khi loại API được hỗ trợ. **Data events** theo dõi thao tác trên dữ liệu OSS như PutObject, GetObject, CopyObject, DeleteObject và ListObjectVersions theo danh mục hỗ trợ.

**Điểm rất quan trọng:** ActionTrail mặc định cho phép tra cứu **management events trong 90 ngày**, còn **OSS data events không được thu thập sẵn**. Nếu cần chứng minh ai sửa/xóa object, tổ chức phải **tạo trail bật data events và gửi về Simple Log Service (SLS) hoặc OSS** theo hướng dẫn, và dự toán phí lưu/truy vấn.

### 13.2. Audit trail cũng cần được bảo vệ

Không lưu audit log trong một bucket mà ứng dụng nghiệp vụ có quyền xóa hoặc ghi đè. Mô hình đề xuất:

~~~mermaid
flowchart LR
  APP["ECS/ACK workload"] --> OSS["Bucket tài liệu WORM"]
  OSS -. "OSS data events" .-> AT["ActionTrail trail"]
  ADM["Operator quản trị policy"] -. "Management events" .-> AT
  AT --> SLS["SLS Logstore có quyền đọc hạn chế"]
  AT --> AR["Bucket audit archive với retention phù hợp"]
  SLS --> ALERT["Cảnh báo thay đổi policy, delete attempts"]
~~~

Với ObjectWorm, tài liệu hiện hành cảnh báo không tùy tiện đưa **log shipping** vào bucket mặc định retention dài, vì log file đã khóa có thể **không thể tự dọn**, làm tăng phí. Khi lưu log bảo toàn lâu dài, nên thiết kế **bucket riêng, retention được phê duyệt và lifecycle** thay vì bật retention trên mọi log pipeline.

### 13.3. Bằng chứng tối thiểu cho một hồ sơ

| Bằng chứng | Mục đích |
|---|---|
| Bucket, account, region | Xác định nguồn dữ liệu |
| Object key + version ID | Chứng minh phiên bản được giữ cụ thể |
| SHA-256 ứng dụng/manifest | Kiểm tra nội dung không bị thay |
| Retention type/state/period hoặc retain-until | Chứng minh policy áp dụng |
| Upload/approval timestamps UTC | Căn cứ tính thời gian lưu |
| Principal và RequestId | Truy vết thao tác |
| ActionTrail management/data event | Ai đã gọi API và khi nào |
| Restore/verification report | Chứng minh dữ liệu đọc/khôi phục được |

Việc có một screenshot “Locked” là cần thiết nhưng **chưa đủ** nếu tổ chức chưa chứng minh các object quan trọng thực sự nằm trong bucket và thuộc thời hạn bảo vệ.

## 14. Replication, DR và độ bền dữ liệu

### 14.1. Sao chép không tự mang theo chính sách WORM

Với **cross-region replication (CRR)** hoặc same-region replication (SRR), quyền và cách xử lý version thay đổi theo cấu hình. Hướng dẫn OSS 2026 nhấn mạnh:

- Bucket nguồn và bucket đích quản lý **WORM policy độc lập**.
- Đối với **ObjectWorm**, replication **không sao chép các thiết lập ObjectWorm** sang bucket đích. Đích phải cấu hình retention riêng.
- Với BucketWorm + versioning, các version được truyền theo cơ chế replication, nhưng đích có chính sách của riêng mình; **xóa version nguồn không được đồng bộ như xóa ở đích** nếu đích còn retention bảo vệ.
- Replication có độ trễ/điều kiện, không tự là **backup khôi phục tại một mốc thời gian**.

Một thiết kế có bucket đích **không WORM** có thể làm mất kỳ vọng tuân thủ, dù dữ liệu đã được truyền sang region thứ hai.

### 14.2. Khi nào cần backup riêng?

WORM bảo vệ khỏi **xóa/sửa protected version**, nhưng vẫn cần:

- Sao lưu sang **account/region khác** nếu mục tiêu DR đòi hỏi.
- Tách khóa KMS, quyền quản trị, quyền đọc và network.
- Kiểm thử restore theo **RTO/RPO**.
- Lưu **manifest/version ID** trong hệ thống có kiểm soát.
- Đánh giá việc **delete marker** làm object không còn hiển thị dù version cũ vẫn còn.
- Giữ khả năng khôi phục khi chương trình nguồn upload tệp đã lỗi/corrupt.

**Durability cao không đồng nghĩa backup đủ.** Sự cố quy trình, lỗi application, ransomware và xóa nhầm có thể không được giải quyết chỉ bằng replication.

## 15. Chi phí retention: càng nhiều phiên bản, càng nhiều phí

### 15.1. Thành phần phải tính

| Nhóm phí | Điều phát sinh |
|---|---|
| **OSS Storage (GB-month)** | Current versions và **noncurrent versions** đều chiếm dung lượng |
| **WORM retention** | Ngăn xóa sớm, khiến storage tiếp tục được duy trì và tính phí |
| **Storage class** | Standard/IA/Archive/Cold Archive khác giá, minimum duration và retrieval |
| **Requests** | PUT/GET/LIST, ListObjectVersions, CopyObject, restore, lifecycle-related requests theo quy định |
| **Data transfer** | Egress Internet, cross-region traffic hoặc đường đi liên quan |
| **Replication** | Replicated storage, requests và traffic tương ứng |
| **Audit/backup** | ActionTrail delivery, SLS ingest/storage/index, OSS log archive, Cloud Backup |
| **Security** | KMS operations/keys, encryption và dịch vụ liên quan |

**Không ghi “WORM miễn phí” rồi suy ra không phát sinh tiền.** Dù phí chính sách riêng có thể tùy bảng giá, việc không thể xóa object trước hạn chắc chắn có thể giữ **GB-month và chi phí các bản version** lâu hơn dự kiến. Đối chiếu chính sách tính phí cập nhật cho account/region.

### 15.2. Ví dụ ước lượng 365 ngày

Giả định:

- Mỗi tháng **100 GiB** tài liệu mới.
- Mỗi tài liệu chỉ ghi một lần.
- Retention **365 ngày**.
- Không có dữ liệu cũ và không đổi class; không tính replication/backup.

Sau 12 tháng, kho có khoảng **1.200 GiB** dữ liệu được lưu (xấp xỉ, không tính lịch ngày cụ thể). Trong thời gian này, chi phí tính theo **dung lượng tích lũy mỗi tháng**, không chỉ **100 GiB** đầu vào mỗi tháng.

| Cuối tháng | Dung lượng ước tính vẫn lưu |
|---|---:|
| 1 | 100 GiB |
| 3 | 300 GiB |
| 6 | 600 GiB |
| 9 | 900 GiB |
| 12 | 1.200 GiB |

Nếu chương trình lỗi ghi cùng một tài liệu **ba version** thay vì một, footprint thực tế có thể tăng đáng kể. Khi gắn WORM vào các version, không được kỳ vọng lifecycle xóa bản dư trước thời hạn.

### 15.3. Công thức TCO

\[
C_{\mathrm{total}} \approx
\sum_t \left(G_{\mathrm{stored},t}\times P_{\mathrm{storage},t}\right)
+ C_{\mathrm{requests}}
+ C_{\mathrm{retrieval}}
+ C_{\mathrm{transfer}}
+ C_{\mathrm{replication}}
+ C_{\mathrm{audit}}
+ C_{\mathrm{backup}}
\]

Trong đó `G_stored,t` gồm các object versions còn lưu tại thời điểm `t`, và `P_storage,t` lấy theo **class, region và kỳ billing**. Không dùng một đơn giá cố định cho mọi class hay account.

### 15.4. Giảm phí mà vẫn tuân thủ

- **Phân loại hồ sơ trước upload**: không đẩy file tạm/đang sửa vào bucket WORM dài hạn.
- **Immutable key theo revision**: hạn chế ghi trùng object không cần thiết.
- **Lifecycle transition** cho object ít đọc, nhưng vẫn giữ retention.
- **Chọn retention theo luật và hợp đồng**: không tự “cho chắc 20 năm” khi nghiệp vụ chỉ cần vài năm.
- **Theo dõi version inventory** và chi phí noncurrent.
- **Báo trước khi chạm ngân sách**, đặc biệt các batch ingest và hệ thống log tăng bất ngờ.
- **Không dùng DeleteObjectVersion để tiết kiệm** khi phiên bản thuộc nghĩa vụ retention; thao tác sẽ bị chặn và còn là vi phạm quy trình.

## 16. Điều tra các lỗi thường gặp

| Triệu chứng | Cơ chế cần kiểm tra | Bước tiếp theo |
|---|---|---|
| `409 FileImmutable` khi xóa/ghi đè | WORM đang bảo vệ version | Kiểm tra GetBucketWorm/Object retention, timestamp, version ID |
| `403 AccessDenied` khi đọc | RAM/bucket policy, ACL, KMS decrypt, signed URL | Đọc RequestId, principal, policy và key status |
| GET theo key trả `404` nhưng Console còn previous versions | Có **delete marker** đang là current | ListObjectVersions, xác minh version ID và phê duyệt restore |
| Không thấy mục ObjectWorm | Invitation-only, region/account support hoặc quyền | Kiểm tra eligibility và tài liệu 09/2026 |
| Không cấu hình được BucketWorm | OSS-HDFS, loại policy khác, trạng thái versioning, thiếu quyền | Kiểm tra prerequisites, không tự tắt policy đang dùng |
| Policy vẫn InProgress sau vài giờ | Chưa có bước Lock | Kiểm tra cửa sổ 24 giờ và phê duyệt trước Lock |
| Policy hết 24 giờ mà chưa Lock | InProgress hết hiệu lực | Không suy ra dữ liệu đã WORM lâu dài; cần quy trình mới |
| Không hủy được policy Locked | **Bất biến theo thiết kế** | Không thử workaround; chờ hạn và lập kế hoạch vận hành |
| Lifecycle không xóa file đã hết lịch nội bộ | Object version chưa hết WORM, lifecycle không áp dụng hoặc version khác | Kiểm tra từng version và lifecycle criteria |
| Có nhiều phí noncurrent | Versioning giữ các bản cũ, WORM ngăn xóa sớm | Xem inventory, thiết kế overwrite và tier |
| CRR xong nhưng đích không WORM | Retention không tự copy | Cấu hình/test đích độc lập, audit |
| Tài liệu có hash không khớp từ lần đầu | Bản được upload đã sai, không phải WORM tự sửa dữ liệu | Quản lý bản điều chỉnh/version mới có dấu vết |

### Runbook khi một hợp đồng “biến mất”

1. Xác nhận **bucket/region/key**, ứng dụng và thời gian lỗi.
2. Kiểm tra GET trả `403` hay `404`; không gộp hai tình huống.
3. Kiểm tra **versioning state, current version, delete marker và previous versions**.
4. Kiểm tra trạng thái BucketWorm/ObjectWorm, retention của phiên bản, last modified.
5. Truy vấn ActionTrail management/data event (nếu data trail đã bật) cho thời điểm tương ứng.
6. So sánh **hash/manifest** với bản cần phục hồi.
7. Lập phương án restore **không xóa phiên bản đã được bảo vệ**, có phê duyệt.
8. Sau restore, ghi audit và kiểm tra tất cả client đọc đúng version.

## 17. Thực hành tổng hợp an toàn: chọn policy và xác minh bằng chứng

**Mục tiêu:** mô tả một kho hồ sơ không thể sửa/xóa sớm mà vẫn có quy trình đọc, phục hồi và kiểm toán. Bài lab có thể hoàn thành **mà không tạo hoặc khóa bucket thực tế**.

### Phần A — Phân loại ba nhóm tài liệu

| Nhóm | Dữ liệu | Yêu cầu giữ | Tính thay đổi |
|---|---|---|---|
| Hóa đơn đã chốt | `invoices/yyyy/mm/id.pdf` | 365 ngày (giả định) | Không chỉnh bản gốc |
| Hợp đồng đã ký | `contracts/yyyy/id/rev.pdf` | 7 năm (giả định) | Điều chỉnh bằng revision mới |
| Tệp đang làm việc | `staging/uploads/tmp-id.pdf` | 7 ngày | Có thể sửa và xóa sớm |

**Yêu cầu:** chọn mô hình bucket. Một phương án phù hợp là **bucket staging riêng**, **bucket BucketWorm 365 ngày riêng**, **bucket BucketWorm 7 năm riêng**. Nếu account đã có ObjectWorm invitation-only, cân nhắc **một bucket versioning + retention riêng từng object/version**.

Giải thích tại sao không được chọn một bucket BucketWorm 7 năm cho cả file tạm nếu chưa được compliance và finance duyệt.

### Phần B — Hoàn thành policy matrix

| Hạng mục | Bucket hóa đơn | Bucket hợp đồng | Staging |
|---|---|---|---|
| Retention/WORM type | … | … | … |
| Versioning | … | … | … |
| Mức khóa | … | … | … |
| Role upload | … | … | … |
| Role được đọc | … | … | … |
| Quyền xóa trước hạn | … | … | … |
| Lifecycle transition | … | … | … |
| Backup/CRR | … | … | … |
| RTO/RPO | … | … | … |
| Giá/storage footprint | … | … | … |

### Phần C — Phân tích bản ghi mô phỏng

Giả sử bucket `compliance-archive-example` có versioning Enabled và BucketWorm Locked:

~~~json
{
  "bucket": "compliance-archive-example",
  "worm": {
    "type": "BucketWorm",
    "state": "Locked",
    "retentionPeriodInDays": 365
  },
  "objectKey": "invoices/2026/11/INV-101.pdf",
  "versions": [
    {
      "versionId": "v1-demo",
      "contentSha256": "hash-v1-demo",
      "protected": true,
      "isCurrent": false
    },
    {
      "versionId": "v2-demo",
      "contentSha256": "hash-v2-demo",
      "protected": true,
      "isCurrent": false
    },
    {
      "versionId": "v3-delete-marker-demo",
      "isDeleteMarker": true,
      "isCurrent": true
    }
  ]
}
~~~

Đây **không phải định dạng response OSS API**, chỉ là mô hình dữ liệu cho bài tập. Trả lời:

1. Vì sao GET không kèm version ID có thể trả `404`?
2. Dữ liệu của version v1/v2 có bị xóa vật lý không?
3. Có thể GET riêng v1 nếu role được phép không?
4. `DeleteObjectVersion` nhằm v1 có được phép trong thời hạn không?
5. Có nên xóa delete marker ngay mà chưa có phiếu phục hồi?
6. Nếu v2 chứa tài liệu sai, WORM có tự sửa nó không?
7. Sau khi copy v1 thành bản mới, storage footprint và thời hạn retention có thể thay đổi ra sao?

### Phần D — Đọc cấu hình thực (nếu có bucket lab được phép)

Chỉ dùng **OSS Console hoặc read-only OSS API** để:

1. Xem versioning status.
2. Xem **WORM type và state** cùng thời hạn.
3. List object versions của một prefix test.
4. Kiểm tra thông tin đối tượng/metadata và quyền GET.
5. Kiểm tra lifecycle rules và storage classes.
6. Xem ActionTrail trail có bật OSS data events chưa, đi tới SLS/OSS nào.
7. Kiểm tra Billing/OSS usage và tổng dung lượng noncurrent.

**Không nhấn Lock, không bật ObjectWorm, không gọi DeleteObject/Abort/Extend trong phần thực hành đọc-only**. Nếu không có bucket được phép, thực hiện hoàn toàn bằng JSON mô phỏng.

### Phần E — Dự toán một năm

Giả sử lưu **100 GiB/tháng**, retention 365 ngày, có ba bản mỗi object do lỗi ứng dụng. Hãy tính:

- Tổng dung lượng gần cuối tháng thứ 12 nếu không có bản bị xóa.
- Dung lượng nếu sửa ứng dụng chỉ ghi bản final một lần.
- Tỷ lệ dung lượng tăng.
- Các chi phí khác ngoài GB-month.
- Vì sao không thể dùng lifecycle để xóa hai version “dư” đang trong retention.

**Gợi ý:** với mỗi bản logic 100 GiB/tháng và ba version, sau 12 tháng có khoảng **3.600 GiB**, so với khoảng **1.200 GiB** khi mỗi object chỉ có một version.

### Phần F — Mẫu bằng chứng bàn giao

~~~text
Module: CLOUD_PROVIDERS_ALIBABA
Lesson: Retention, WORM và bảo vệ dữ liệu khỏi sửa xóa
Account / Region / Bucket:
Data classification / business owner:
WORM type: BucketWorm or ObjectWorm
WORM state (if BucketWorm): InProgress / Locked
Versioning status: Disabled / Enabled / Suspended
Retention period or RetainUntilDate:
Object key and version ID:
Approval reference for retention:
Read-only API result / timestamp UTC:
Lifecycle transition & expiration policy:
Backup / CRR and destination retention:
ActionTrail data events enabled: Yes / No
Proof of restore/readability:
Storage + noncurrent cost estimate:
Operator, auditor, reviewer:
Risks and remediation:
~~~

**Tiêu chí hoàn thành:** người học phân biệt đúng WORM/Versioning/Lifecycle, biết không được rút ngắn policy Locked, giải thích được delete marker, trình bày phương án restore không phá dữ liệu và đưa ra ngân sách theo số phiên bản.

## 18. Mười hai ngộ nhận nguy hiểm

| Ngộ nhận | Cách hiểu đúng |
|---|---|
| “Versioning tự bảo vệ mọi bản cũ khỏi admin.” | Người có quyền xóa version có thể xóa vĩnh viễn nếu không có WORM chặn. |
| “Bật BucketWorm rồi quên Lock vẫn đủ compliance.” | InProgress hết hiệu lực nếu không Lock trong 24 giờ. |
| “Retention Locked có thể sửa ngắn lại nếu hết nhu cầu.” | Không thể rút ngắn/hủy Locked policy. |
| “WORM luôn từ chối mọi DeleteObject.” | Có versioning thì DeleteObject không version ID có thể tạo marker. |
| “Có delete marker tức bản PDF đã mất vĩnh viễn.” | Historical versions vẫn có thể còn và được WORM bảo vệ. |
| “BucketWorm và ObjectWorm có thể bật đồng thời để tăng an toàn.” | Hai chế độ loại trừ nhau. |
| “ObjectWorm dùng được trên mọi account và region.” | Tại thời điểm tài liệu 09/2026, tính năng chỉ theo lời mời. |
| “ObjectWorm hỗ trợ Governance và Legal Hold như mọi cloud.” | OSS hiện chỉ công bố COMPLIANCE; không suy diễn API khác. |
| “Bật ObjectWorm với Not Set vẫn tự khóa object mới.” | Not Set nghĩa là không có default retention bảo vệ. |
| “Lifecycle hết hạn là xóa được dữ liệu WORM.” | Expiration không được xóa version chưa hết retention. |
| “Replication tự chép cả WORM settings.” | Retention ở đích phải thiết kế riêng. |
| “Dữ liệu bất biến chắc chắn luôn truy cập được.” | KMS key, policy, mạng, class Archive và DR vẫn ảnh hưởng khả dụng. |

## 19. Câu hỏi tự đánh giá

1. WORM khác versioning ở yêu cầu nào liên quan đến **xóa vĩnh viễn một version**?
2. Policy BucketWorm ở trạng thái InProgress sau 25 giờ mà chưa Lock có thể được coi là bảo vệ compliance dài hạn không?
3. Vì sao thao tác Lock cần hai lớp phê duyệt và inventory object trước khi thực hiện?
4. Nếu tổ chức giữ dữ liệu 365 ngày, expiration policy sau 90 ngày có làm WORM bị vô hiệu không?
5. Với versioning Enabled, điều gì xảy ra khi client gọi DeleteObject **không có version ID**?
6. Tại sao `404 Not Found` không đủ để kết luận WORM đã thất bại?
7. ObjectWorm có thể áp dụng khi bucket đang có BucketWorm không? Vì sao?
8. Default policy của ObjectWorm có tự áp cho dữ liệu đã upload trước khi bật không?
9. Nếu hồ sơ có nhu cầu lưu 1 năm, 3 năm và 7 năm, nên tách nhiều bucket theo thời hạn với BucketWorm hay dùng ObjectWorm thế nào?
10. Vì sao RAM policy cấm DeleteObject không thay thế được cam kết WORM?
11. Nếu file sai được upload rồi Lock, cần giải quyết theo quy trình nghiệp vụ thế nào?
12. Nếu CRR chuyển dữ liệu sang region B, tại sao phải kiểm tra policy retention ở bucket B?
13. Vì sao object ở Cold Archive có thể bất biến nhưng vẫn không đạt RTO 5 phút?
14. Khi phát hiện API tạo ba version cho mỗi hợp đồng, hãy ước lượng tác động GB-month sau một năm.
15. ActionTrail có tự ghi mọi OSS PutObject/DeleteObject không, hay cần bật data events?
16. Khi báo cáo kiểm toán, chỉ ảnh chụp trang BucketWorm Locked đã đủ chưa? Bạn cần thêm metadata/version/hash/audit gì?

## 20. Tài liệu Alibaba Cloud chính thức

Các tài liệu dưới đây được đối chiếu theo nội dung công bố trong **năm 2026**. Tài liệu SDK/CLI ở các thời điểm có thể có tiền đề cũ; với thao tác không thể đảo ngược, cần xác minh thông số của **Console, API, region, account và phiên bản đang dùng** trước khi triển khai.

1. [OSS — Bucket-level retention policy (BucketWorm)](https://www.alibabacloud.com/help/en/oss/user-guide/oss-retention-policies): trạng thái InProgress/Locked, 24 giờ, 1–25.550 ngày, versioning và delete marker; cập nhật 08/10/2026.
2. [OSS — Object-level retention policy (ObjectWorm)](https://www.alibabacloud.com/help/en/oss/user-guide/object-level-retention-policy-object-worm): tính năng invitation-only, COMPLIANCE, versioning, default và override; cập nhật 21/09/2026.
3. [OSS — Enable ObjectWorm using ossutil](https://www.alibabacloud.com/help/en/oss/developer-reference/put-bucket-object-worm-configuration-ossutil): XML/JSON policy, điều kiện không thể tắt và API.
4. [OSS — PutObjectRetention](https://www.alibabacloud.com/help/en/oss/developer-reference/putobjectretention): chọn version ID và retain-until.
5. [OSS — InitiateBucketWorm](https://www.alibabacloud.com/help/en/oss/developer-reference/initiate-bucket-worm): bước tạo policy.
6. [OSS — CompleteBucketWorm](https://www.alibabacloud.com/help/en/oss/developer-reference/complete-bucket-worm): bước Lock, quyền và 24 giờ.
7. [OSS — GetBucketWorm](https://www.alibabacloud.com/help/en/oss/developer-reference/get-bucket-worm): truy vấn trạng thái policy bằng ossutil.
8. [OSS — ExtendBucketWorm](https://www.alibabacloud.com/help/en/oss/developer-reference/extend-bucket-worm): chỉ kéo dài policy Locked.
9. [OSS — Versioning](https://www.alibabacloud.com/help/en/oss/user-guide/overview-78): Disabled/Enabled/Suspended, bản lịch sử và phí.
10. [OSS — Manage versioned objects](https://www.alibabacloud.com/help/en/oss/user-guide/manage-objects-in-a-versioning-enabled-bucket): ListObjectVersions, marker và restore.
11. [OSS — Delete marker](https://www.alibabacloud.com/help/en/oss/user-guide/delete-marker): version hiện tại là marker và GET 404.
12. [OSS — Lifecycle management](https://www.alibabacloud.com/help/en/oss/user-guide/overview-54/): transition/expiration, noncurrent và multipart parts.
13. [OSS — Bucket Policy](https://www.alibabacloud.com/help/en/oss/user-guide/oss-bucket-policy): Deny/Allow, resource-based access.
14. [ActionTrail — OSS data events](https://www.alibabacloud.com/help/en/actiontrail/product-overview/object-storage-oss-data-events): PutObject/GetObject/DeleteObject và truy vết data plane.
15. [ActionTrail — What is ActionTrail](https://www.alibabacloud.com/help/en/actiontrail/product-overview/what-is-actiontrail): management events, data events và 90 ngày mặc định.
16. [Alibaba Cloud CLI — Manage OSS resources](https://www.alibabacloud.com/help/en/cli/use-alibaba-cloud-cli-to-manage-oss-data): phân biệt ossutil 1.x/2.x, lệnh API.

**Tổng kết:** bảo vệ hồ sơ trong OSS không chỉ là một retention number. Cần xác định **giá trị pháp lý, phiên bản dữ liệu, loại WORM được hỗ trợ, trạng thái Lock, thời hạn từng version, quyền upload/read, delete markers, lifecycle hợp lệ, backup/replication, audit và ngân sách**. Khi chưa có phê duyệt cho thao tác không thể đảo ngược, hãy dừng ở bước **thiết kế và truy vấn read-only**, vì một WORM policy khóa sai có thể vừa làm gián đoạn ứng dụng vừa giữ dữ liệu và chi phí lâu hơn dự kiến.
