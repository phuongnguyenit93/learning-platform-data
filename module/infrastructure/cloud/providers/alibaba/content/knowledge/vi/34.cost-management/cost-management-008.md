# Tối ưu OSS lifecycle, snapshot và dữ liệu lưu lâu dài

> **Chương:** Quản lý chi phí  
> **Module:** CLOUD_PROVIDERS_ALIBABA  
> **Bối cảnh:** Vận hành ứng dụng trên Alibaba Cloud từ RAM, VPC, ECS, OSS và cơ sở dữ liệu tới ACK, serverless, observability và tích hợp sự kiện. Bài học tập trung vào cách giảm chi phí lưu trữ nhưng vẫn bảo đảm dữ liệu có thể phục hồi, đáp ứng thời hạn lưu giữ và yêu cầu bảo mật.
>
> **Ví dụ xuyên suốt:** Nền tảng Java/Spring Boot bán hàng có hóa đơn PDF trên OSS, log và export báo cáo, ảnh sản phẩm, dữ liệu trên cloud disks của ECS, snapshot từ các workload và bản sao lưu RDS. Đội vận hành phải giữ dữ liệu đúng thời hạn, phục hồi được khi cần và tránh chi phí tăng âm thầm.

## 1. Bài toán: lưu rẻ hơn chưa chắc tổng chi phí thấp hơn

Một bucket OSS chứa 40 TB hóa đơn, ảnh và log. Người quản trị nhận thấy Archive có đơn giá lưu trữ thấp hơn Standard nên chuyển toàn bộ object sang Archive. Sau thay đổi, API tải hóa đơn bắt đầu chậm hoặc cần restore; một số object nhỏ bị tính dung lượng tối thiểu; đội hỗ trợ thường xuyên truy xuất dữ liệu cũ khiến phí retrieval tăng. Nếu object bị xóa hoặc chuyển class quá sớm, khoản phí cho **thời gian lưu tối thiểu chưa đủ** còn làm tổng hóa đơn cao hơn.

Cùng lúc, hệ thống ECS có snapshot tự động giữ vĩnh viễn, các snapshot thủ công sau bảo trì không được dọn và Cloud Backup đang tạo thêm backup cho các đĩa tương tự. Chi phí tồn đọng lớn dù nhiều bản copy đã không còn cần thiết.

Bài học đặt câu hỏi đúng:

- Dữ liệu nào **thường xuyên được truy cập**, dữ liệu nào **lạnh**?
- Dữ liệu cần lưu **bao lâu**, được xóa khi nào và ai có quyền quyết định?
- Người dùng cần khôi phục trong **bao lâu**? RTO/RPO có phù hợp lớp lưu trữ lạnh?
- Chi phí gồm **storage, request, retrieval, replication, restore, minimum-duration, snapshot, network và nhân công** nào?
- Có object versions, delete markers, multipart parts hoặc snapshots “mồ côi” không?
- Làm thế nào giảm chi phí mà vẫn giữ khả năng khôi phục và bằng chứng tuân thủ?

**Mục tiêu không phải giảm giá lưu một GB bằng mọi giá; mục tiêu là tối ưu tổng chi phí vòng đời dữ liệu trong giới hạn RTO/RPO, bảo mật và retention đã được phê duyệt.**

### 1.1. Kết quả học tập

Sau bài, người học có thể:

1. Phân loại dữ liệu theo tần suất đọc, thời gian lưu, khả năng tái tạo và yêu cầu khôi phục.
2. Phân biệt các lớp OSS Standard, Infrequent Access (IA), Archive, Cold Archive và Deep Cold Archive.
3. Thiết kế lifecycle theo prefix/tag và thời điểm sửa đổi/truy cập; hiểu xử lý current version, noncurrent version và multipart upload.
4. Tính chi phí theo dung lượng thực/tính phí, thời hạn tối thiểu, request, retrieval và phí phát sinh khi restore.
5. Kiểm soát snapshot ECS, tự động hóa retention và tránh trùng chi phí với Cloud Backup.
6. Phân biệt snapshot cloud disk, backup RDS, OSS object versioning và DR replication.
7. Xây bảng lifecycle/retention có owner, tiêu chí xóa, quyền, bằng chứng và kế hoạch rollback.
8. Thiết lập đo lường chi phí và diễn tập restore trước khi áp dụng policy rộng.
9. Áp dụng từng bước trên môi trường lab, xác minh kết quả và giám sát drift.

## 2. Bắt đầu từ phân loại dữ liệu, không bắt đầu từ storage class

### 2.1. Bốn câu hỏi cho mỗi tập dữ liệu

Trước khi chọn class, xác định:

1. **Access pattern:** bao lâu có người đọc, kích thước mỗi lần đọc, có tăng đột biến cuối tháng/kiểm toán không?
2. **Retention:** cần giữ bao lâu; có yêu cầu xóa, legal hold hoặc bảo toàn hồ sơ không?
3. **Recovery objective:** khi cần đọc lại, phải có trong vài mili giây, vài phút, vài giờ hay vài ngày?
4. **Source of truth:** mất dữ liệu có thể tái tạo hoàn chỉnh từ nguồn khác không, hay là tài sản không thể thay thế?

| Dataset | Mức truy cập | Thời gian lưu mẫu | Yêu cầu truy xuất | Gợi ý khởi đầu |
|---|---|---|---|---|
| Ảnh sản phẩm hiện hành | Liên tục | Trong thời gian sản phẩm bán | Gần thời gian thực | Standard + CDN/cache |
| Hóa đơn 0–90 ngày | Nhiều yêu cầu hỗ trợ khách hàng | Theo chính sách hóa đơn | Ngay khi khách yêu cầu | Standard hoặc IA sau đo lường |
| Hóa đơn cũ đã đóng kỳ | Hiếm đọc | Theo quy định áp dụng | Có thể chấp nhận chờ | IA/Archive, tùy RTO |
| Log truy cập để troubleshooting | Đọc mạnh vài ngày đầu | 30–90 ngày theo policy | Phân tích nhanh lúc xảy ra lỗi | SLS retention hoặc OSS Standard/IA |
| Audit records | Ít đọc, nhưng phải tra cứu khi điều tra | Theo hợp đồng/chính sách | Deadline có thể nghiêm ngặt | Archive/Cold với test retrieval |
| Video/raw import cũ | Rất hiếm | Vài năm nếu hợp lệ | Chấp nhận nhiều giờ | Cold/Deep Cold |
| Export báo cáo có thể tái tạo | Rất ít | 7–30 ngày | Không thiết yếu | TTL/expiration thay vì archive dài |
| Ảnh cache/thumbnail | Phụ thuộc | Đến khi có bản mới | Có thể tái tạo | TTL ngắn và regenerate |
| ECS build disk snapshot | Chỉ khi rollback | 7–30 ngày | Phục hồi khi lỗi release | Snapshot policy theo risk |
| Snapshot DR hàng tháng | Rất ít | Quý/năm theo BIA | Có thể chịu thời gian khôi phục | Archive snapshot theo điều kiện |

**Các khoảng thời gian trong bảng là ví dụ thiết kế, không phải quy định bắt buộc.** Thời gian lưu hồ sơ tài chính, dữ liệu cá nhân, audit và thông tin khách hàng phải được data owner/compliance xác nhận theo loại dữ liệu và nơi xử lý.

### 2.2. Tách hot, warm, cold và disposable

- **Hot:** phục vụ user request thường xuyên; latency và tính sẵn sàng ưu tiên hàng đầu.
- **Warm:** vẫn có thể cần truy xuất nhanh, nhưng rất ít lần.
- **Cold:** lưu dài hạn, đọc theo sự kiện và chấp nhận thủ tục restore.
- **Disposable/rebuildable:** có nguồn gốc khác để tái tạo với chi phí được đo; có thể xóa theo TTL.

Đừng chuyển log điều tra sự cố hoặc hóa đơn đang được khách tải mỗi ngày xuống Deep Cold chỉ vì giá GB thấp. Chi phí xử lý yêu cầu hỗ trợ và thời gian chờ có thể lớn hơn khoản tiết kiệm.

## 3. Mô hình tổng chi phí lưu trữ

Đối với một dataset trên OSS, tổng chi phí trong cửa sổ thời gian \(T\) có thể xấp xỉ:

\[
C_{\mathrm{total}} =
C_{\mathrm{capacity}} +
C_{\mathrm{requests}} +
C_{\mathrm{retrieval}} +
C_{\mathrm{restore}} +
C_{\mathrm{transfer}} +
C_{\mathrm{replication}} +
C_{\mathrm{minimum\ duration}} +
C_{\mathrm{operations}}
\]

Các nhóm:

| Nhóm phí | Khi phát sinh | Bẫy thường gặp |
|---|---|---|
| Capacity | GB/tháng theo class, region, redundancy và thời gian | Nhìn kích thước logic mà quên minimum billed size |
| Requests | PUT, GET, LIST, lifecycle transition/expiration tùy operation/region | Hàng triệu object nhỏ, lifecycle tạo nhiều request |
| Retrieval | Đọc IA/Archive/Cold theo cơ chế dịch vụ | Truy xuất bất ngờ tăng sau chuyển class |
| Restore | Khôi phục Archive/Cold/Deep Cold; temporary copy và priority | RTO ngắn đòi restore nhanh, có thể đắt |
| Outbound transfer | Egress Internet/cross-region/CDN theo tuyến và tính năng | Tưởng phí lưu thấp đồng nghĩa download rẻ |
| Cross-region replication | Sao chép sang region khác, lưu bản sao, traffic | Tăng chi phí và có replication lag |
| Minimum duration | Xóa/chuyển class sớm hơn thời gian tối thiểu | IA 30 ngày, Archive 60, Cold 180 |
| Operations | Kỹ thuật, audit, thử restore, sự cố, vận hành | Lớp lạnh làm tăng toil hoặc mất thời gian hỗ trợ |

Các **đơn giá thay đổi theo region, redundancy LRS/ZRS, gói mua trước và thời điểm**. Sử dụng trang Pricing và billing details của tài khoản thật; không copy một đơn giá trên Internet thành giá cố định trong khóa học.

### 3.1. Tổng chi phí công nghệ khác chi phí kinh doanh

RTO không đạt có thể gây mất doanh thu. Một archive tiết kiệm 30 USD/tháng nhưng khiến nhân viên mất hai ngày để xuất dữ liệu khi kiểm toán có thể là quyết định tồi. Bảng tối ưu phải chứa cả latency và service-level requirements, không chỉ giá storage.

## 4. So sánh các lớp lưu trữ OSS

Alibaba Cloud Object Storage Service (OSS) có các lớp chính:

| Storage class | Truy cập | Thời gian lưu tối thiểu để tránh phí thiếu thời hạn | Dung lượng tính phí tối thiểu/object | Gợi ý sử dụng |
|---|---|---:|---:|---|
| Standard | Trực tiếp, phù hợp hot data | Không có mức tối thiểu | Theo kích thước thực theo bảng giá | Ảnh, tệp hiện hành, request thường xuyên |
| Infrequent Access (IA) | Trực tiếp, có phí retrieval | 30 ngày | 64 KB | Dữ liệu ít đọc nhưng cần online |
| Archive | Restore hoặc đường truy cập trực tiếp theo tính năng/chi phí | 60 ngày | 64 KB | Hồ sơ dài hạn thỉnh thoảng dùng |
| Cold Archive | Phải restore trước khi đọc | 180 ngày | 64 KB | Dữ liệu rất hiếm truy cập |
| Deep Cold Archive | Phải restore, thời gian có thể rất dài | 180 ngày | 64 KB | Kho lưu siêu lạnh theo chính sách nhiều năm |

Tham khảo [OSS storage classes](https://www.alibabacloud.com/help/en/oss/user-guide/overview-53) và [Storage fees](https://www.alibabacloud.com/help/en/oss/storage-fees).

**Lưu ý kỹ thuật:**

- Minimum duration là **ràng buộc tính phí**, không phải luôn là cơ chế cấm xóa dữ liệu. Xóa trước có thể vẫn thành công nhưng phải trả phần thời gian còn lại.
- Các lớp lạnh có thể cần **restore** hoặc trả phí đọc realtime; kiểm tra khả năng cụ thể và lựa chọn ưu tiên retrieval.
- Không phải mọi lớp đều hỗ trợ mọi cấu hình ZRS/region/feature; phải kiểm tra tài liệu của region và bucket đích.
- Lifecycle transitions thường được thực hiện bất đồng bộ; tạo rule không đồng nghĩa object đổi class tức thời.
- Object nhỏ hơn **64 KB** ở IA/Archive/Cold/Deep Cold vẫn có thể bị tính **64 KB mỗi object**, khiến giải pháp archive file nhỏ rất tốn.

### 4.1. Ví dụ bẫy một triệu object nhỏ

Một triệu tệp log trung bình **4 KiB/tệp**:

\[
S_{\mathrm{actual}} = 1{,}000{,}000 \times 4\,KiB
\approx 3{,}81\,GiB
\]

Nếu chuyển sang lớp có minimum billable size 64 KiB:

\[
S_{\mathrm{billed}} = 1{,}000{,}000 \times 64\,KiB
\approx 61{,}04\,GiB
\]

Dung lượng tính phí có thể gấp **16 lần** dung lượng thực; chưa tính một triệu lần lifecycle transition và request/retrieval. Cách tối ưu là **gộp/batch log** thành object lớn hơn (ví dụ Parquet/JSONL nén có index), hoặc giữ trong hệ thống log chuyên dụng với chính sách retention phù hợp.

**Không gộp dữ liệu làm mất khả năng tìm kiếm hoặc xóa theo yêu cầu.** Phải tính tác động truy xuất/xóa từng bản ghi, bảo mật và chi phí giải nén.

### 4.2. Điều kiện chọn lớp lạnh

Chọn IA/Archive/Cold khi:

1. Object đủ lớn để không bị nhân chi phí minimum size.
2. Dự kiến tồn tại lâu hơn minimum duration sau mỗi lần transition.
3. Truy cập thực tế thấp và có thể dự báo.
4. RTO của dữ liệu cho phép latency/restore thủ công hoặc tự động.
5. Không có yêu cầu đọc nóng đột xuất vượt tần suất dự kiến.
6. Bucket, region và redundancy hỗ trợ lớp đó.
7. Chi phí request, retrieval, temporary restore và operations đều được đưa vào dự toán.

## 5. Lifecycle rule của OSS hoạt động thế nào?

**Lifecycle** là chính sách định kỳ chuyển storage class, xóa object, xử lý object versions hoặc dọn các multipart uploads chưa hoàn tất. Các thành phần:

- **Filter:** prefix, object tags và một số điều kiện kích thước được hỗ trợ.
- **Time condition:** số ngày kể từ last modified, ngày cụ thể, hoặc last access nếu dùng rule phù hợp.
- **Action:** Transition, Expiration, NoncurrentVersionTransition, NoncurrentVersionExpiration, AbortIncompleteMultipartUpload.
- **Status:** Enabled hoặc Disabled.

~~~mermaid
flowchart LR
    UP["Upload Standard"] --> AGE["Object đủ tuổi theo rule"]
    AGE --> IA["Infrequent Access"]
    IA --> ARC["Archive"]
    ARC --> EXP{"Đạt retention deadline?"}
    EXP -- "Không" --> KEEP["Tiếp tục giữ"]
    EXP -- "Có, được phép xóa" --> DELETE["Expire object"]
~~~

Các rule **không phải job realtime theo từng object**: OSS tải cấu hình rule và chạy xử lý định kỳ; có độ trễ. Theo tài liệu, rule mới cần thời gian để có hiệu lực, thường tối đa khoảng một ngày và xử lý theo lịch nền. Khi đo thành công, chờ chu kỳ và kiểm tra trạng thái vật lý sau thực thi.

### 5.1. Đừng dùng wildcard hoặc regex trong Prefix

Prefix là chuỗi bắt đầu key, ví dụ **invoices/2024/**. Nó không hỗ trợ pattern như **invoices/*.pdf** hoặc regex. Nếu viết prefix **logs** thay vì **logs/**, có thể khớp thêm **logs-old/** ngoài ý muốn.

Phân vùng key hợp lý:

~~~text
invoices/current/<invoice-id>.pdf
invoices/closed/2024/<invoice-id>.pdf
reports/temporary/<report-id>.csv
exports/customer-request/<request-id>.zip
logs/application/yyyy/mm/dd/<batch-id>.jsonl.gz
audit/immutable/yyyy/mm/dd/<batch-id>.parquet
media/products/active/<product-id>.webp
media/products/retired/<product-id>.webp
~~~

Những đường dẫn mang dấu ngoặc nhọn ở đây chỉ là **mẫu tên object**, không phải giá trị copy trực tiếp vào lệnh.

### 5.2. Tag và metadata

Object tags có thể biểu thị policy như:

~~~text
data-class=internal
retention-policy=90d
lifecycle=logs-cold
owner=platform
environment=prod
~~~

Nhưng **không tin hoàn toàn vào tag do ứng dụng có quyền tự gắn** nếu tag quyết định xóa dữ liệu. Cần kiểm soát quyền PutObjectTagging, rà soát các object thiếu tag và xem điều kiện prefix/tag/size theo semantics rule đang dùng.

### 5.3. Last modified so với last access

- **Last modified:** phù hợp dữ liệu có vòng đời theo ngày tạo/sửa; dễ dự đoán.
- **Last access:** phù hợp tập object thật sự lạnh theo lượt đọc, nhưng cần bật access tracking và kiểm tra cách dịch vụ tính “access”.

Không mặc định các thao tác LIST, HEAD hoặc truy vấn metadata được tính là truy cập trong quy tắc. Tài liệu lifecycle last-access của OSS có điều kiện riêng; hãy kiểm tra GetObject, tracking activation, phí và compatibility trước khi dùng.

## 6. Xây policy từ ma trận dữ liệu

| Prefix/dataset | Hot window | Warm/cold action | Expiration | Rủi ro cần kiểm tra |
|---|---:|---|---|---|
| reports/temporary/ | 7 ngày | Không cần archive | Xóa sau 14 ngày | Không chứa report pháp lý |
| logs/application/ | 30 ngày | IA sau 30, Archive sau 120 | Xóa sau 365 ngày nếu policy cho phép | Incident cần log nhanh; SLS cũng có retention riêng |
| invoices/closed/ | 90 ngày | IA sau 90, Archive sau 270 | Theo nghĩa vụ pháp lý, không tự chọn 365 ngày | Khách hàng vẫn tải hóa đơn cũ |
| media/products/retired/ | 60 ngày | IA hoặc Archive theo lượt đọc | Theo business owner | Có thể được dùng lại |
| audit/immutable/ | Theo kỳ audit | Cold/Deep Cold sau đánh giá | Chỉ xóa khi hết nghĩa vụ và không có legal hold | Integrity, retention lock |
| exports/customer-request/ | 1–3 ngày | Không chuyển lớp lạnh | Xóa sau 7 ngày | Người dùng cần tải trước TTL |

Đây là **kịch bản minh họa để thảo luận**, không phải các mức retention được khuyến nghị chung. Với dữ liệu chứa PII hoặc hồ sơ pháp lý, data owner và compliance phải phê duyệt thời hạn và quyền xóa.

### 6.1. Giữ rule đơn giản trước

Không cần một rule cho mỗi object. Nhóm theo:

- Ý nghĩa dữ liệu và mức nhạy cảm.
- Tần suất đọc tương đồng.
- Retention giống nhau.
- Cùng owner và quy trình phê duyệt.
- Cùng nhu cầu restore / SLA.

Quá nhiều rules có thể gây chồng lấn, khó review và không rõ rule nào thắng. Kiểm tra sự trùng prefix/tag và hành vi cùng action của nhiều rules.

## 7. Ví dụ XML lifecycle OSS có thể triển khai trong lab

Đoạn XML sau minh họa **một rule quản lý log đã được chấp thuận hết hạn**, không áp dụng cho hóa đơn/audit nhạy cảm. Phải thay bucket và rà soát retention trước khi thực thi.

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<LifecycleConfiguration>
  <Rule>
    <ID>lab-logs-cost-policy</ID>
    <Prefix>logs/application/</Prefix>
    <Status>Enabled</Status>
    <Transition>
      <Days>30</Days>
      <StorageClass>IA</StorageClass>
    </Transition>
    <Transition>
      <Days>120</Days>
      <StorageClass>Archive</StorageClass>
    </Transition>
    <Expiration>
      <Days>365</Days>
    </Expiration>
    <AbortMultipartUpload>
      <Days>7</Days>
    </AbortMultipartUpload>
  </Rule>
</LifecycleConfiguration>
~~~

**Cách đọc:**

1. Chỉ object có key bắt đầu bằng **logs/application/** mới thuộc rule.
2. Khi đạt 30 ngày từ lần sửa cuối theo rule, object chuyển sang IA.
3. Khi đạt 120 ngày, chuyển sang Archive.
4. Khi đạt 365 ngày, Expiration được áp dụng.
5. Multipart upload chưa hoàn tất, đúng prefix và đủ tuổi theo điều kiện, bị hủy sau 7 ngày.

Lộ trình 30 → 120 → 365 ngày có đủ thời gian để IA và Archive vượt mức lưu tối thiểu trong kịch bản thông thường. Khi chuyển qua Cold/Deep Cold phải xem lại cách tính thời gian lưu sau transition.

**Quan trọng:** Nếu bucket bật versioning, expiration của current version có thể chỉ tạo **delete marker**, để lại noncurrent versions vẫn bị tính phí. Cần thêm rule quản lý noncurrent versions được phê duyệt; xem phần sau.

### 7.1. Xem trước và triển khai có kiểm soát

Với **ossutil** phiên bản hỗ trợ API subcommands, cú pháp cấu hình tham khảo:

~~~bash
# Chỉ đọc chính sách đang có trên bucket lab
ossutil api get-bucket-lifecycle --bucket your-lab-bucket

# Sau review và backup chính sách hiện tại,
# lệnh ghi dưới đây sẽ THAY THẾ cấu hình lifecycle hiện có:
ossutil api put-bucket-lifecycle \
  --bucket your-lab-bucket \
  --lifecycle-configuration file://lifecycle-configuration.xml
~~~

**Không chạy lệnh PUT trên bucket production theo ví dụ.** API **PutBucketLifecycle ghi đè toàn bộ lifecycle configuration**, không tự append một rule. Trước thay đổi cần gọi GetBucketLifecycle, giữ tất cả rules hiện có trong file mới, review diff, phê duyệt, sau đó đọc lại policy đã áp dụng.

Nếu CLI hoặc SDK của bạn có syntax khác, đối chiếu **tài liệu đúng phiên bản ossutil**. Không chạy thử destructive policy trên bucket có dữ liệu thật.

### 7.2. Kế hoạch rollout lifecycle an toàn

1. Chọn prefix riêng trong bucket lab có object giả.
2. Xuất policy hiện tại để có phương án rollback cấu hình.
3. Kiểm tra tuổi/kích thước/class và lượng object sẽ bị ảnh hưởng.
4. Tính phí tối thiểu và request dự kiến.
5. Áp rule và chờ một hoặc nhiều chu kỳ background.
6. Đo object storage class, phí, retrieval và khả năng phục hồi.
7. Mở rộng dần sang prefix staging, rồi production sau approval.
8. Giữ evidence: rule revision, thời gian, người duyệt và kết quả trước/sau.

**Rollback lifecycle rule không đảo ngược tự động những object đã bị xóa hoặc đã chuyển lớp lạnh.** Vì thế cần pilot, versioning/backup phù hợp và thời gian chờ an toàn trước khi bật expiration.

## 8. Versioning: kho chi phí bị che bởi các phiên bản cũ

OSS versioning giúp phục hồi object bị ghi đè hoặc xóa nhầm, nhưng mỗi noncurrent version còn tồn tại có thể tiếp tục bị tính storage.

### 8.1. Hiểu current, noncurrent và delete marker

Giả sử object **invoices/a.pdf** có:

~~~text
v1: upload ngày 01 (5 MB)
v2: overwrite ngày 10 (5 MB)
v3: overwrite ngày 20 (5 MB)
v4: delete marker ngày 25 (không phải bản dữ liệu)
~~~

Sau khi xóa logic, object có thể “không xuất hiện” trong truy vấn mặc định nhưng **v1, v2, v3 vẫn còn**. Nếu policy chỉ quản lý current versions, dung lượng cũ có thể tăng liên tục.

- Expiration của **current version** trong bucket versioning có thể thêm delete marker và chuyển current cũ thành noncurrent.
- **NoncurrentVersionTransition** chuyển class của bản cũ.
- **NoncurrentVersionExpiration** xóa vĩnh viễn bản cũ sau khoảng thời gian đã định.
- Xóa một **delete marker** không giống xóa tất cả các object versions.

[Tài liệu OSS manage object versions](https://www.alibabacloud.com/help/en/oss/user-guide/configure-lifecycle-rules-to-manage-object-versions).

### 8.2. Ví dụ rule noncurrent versions

Đây là mẫu riêng cho prefix **lab/versions/**, chỉ dùng nếu đã chứng minh bản cũ không còn cần sau 90 ngày:

~~~xml
<LifecycleConfiguration>
  <Rule>
    <ID>lab-noncurrent-expire</ID>
    <Prefix>lab/versions/</Prefix>
    <Status>Enabled</Status>
    <NoncurrentVersionExpiration>
      <NoncurrentDays>90</NoncurrentDays>
    </NoncurrentVersionExpiration>
  </Rule>
</LifecycleConfiguration>
~~~

Đây là **một cấu hình đầy đủ riêng**, không được dùng để ghi đè toàn bộ rules của bucket khác. Nếu muốn thêm vào XML ở phần 7, phải gộp cả hai **Rule** dưới một LifecycleConfiguration.

### 8.3. Giới hạn an toàn

Không áp rule xóa noncurrent 90 ngày cho dữ liệu cần giữ phiên bản nhiều năm. Với bucket chứa dữ liệu đang bị điều tra hoặc legal hold, hỏi security/compliance trước khi xóa. Một khi previous version đã hết hạn và bị xóa vĩnh viễn, không thể “undo” bằng cách tắt rule.

### 8.4. Khi versioning đã từng bị suspend

Bucket versioning suspended có semantics khác versioning enabled, bao gồm **null version ID** và delete markers. Kiểm tra trạng thái và toàn bộ version inventory trước khi đặt rule; đừng giả định phiên bản cũ sẽ biến mất ngay khi chỉnh trạng thái versioning.

## 9. Unfinished multipart uploads: rò rỉ dung lượng vô hình

Multipart upload tạo các parts, nhưng nếu client lỗi trước **CompleteMultipartUpload**, phần dữ liệu tải lên chưa hoàn tất có thể vẫn chiếm storage.

Nguyên nhân phổ biến:

- Upload file lớn từ client bị mất mạng.
- Worker bị crash giữa quá trình upload.
- Java retry sai, tạo nhiều upload IDs mà không hoàn tất.
- CI/CD artifact upload thất bại và không cleanup.

**AbortIncompleteMultipartUpload** hoặc **AbortMultipartUpload** trong lifecycle giúp dọn parts quá hạn. Với log/batch uploads, có thể chọn 7 ngày nếu toàn bộ job hợp lệ không bao giờ kéo dài đến 7 ngày.

~~~xml
<LifecycleConfiguration>
  <Rule>
    <ID>lab-abort-unused-parts</ID>
    <Prefix>tmp/uploads/</Prefix>
    <Status>Enabled</Status>
    <AbortMultipartUpload>
      <Days>7</Days>
    </AbortMultipartUpload>
  </Rule>
</LifecycleConfiguration>
~~~

Đừng xóa parts quá sớm nếu có các upload job hợp lệ chạy nhiều ngày. Đo số lượng/size incomplete multipart trước và sau rule, giữ logs cho các upload failures để phân biệt dữ liệu rác với tiến trình bị kẹt.

## 10. Minimum storage duration: bài toán phí xóa hoặc chuyển sớm

OSS tính phí thiếu thời hạn với:

- IA: **30 ngày**.
- Archive: **60 ngày**.
- Cold Archive và Deep Cold Archive: **180 ngày**.

Theo tài liệu OSS về chuyển lớp:

- Khi lifecycle chuyển **Standard → IA** hoặc **Standard/IA → Archive**, cách tính tối thiểu của IA/Archive liên quan đến **last modified time** của object, không đơn giản luôn bắt đầu lại từ thời điểm transition.
- Khi chuyển sang **Cold Archive/Deep Cold Archive**, thời gian tối thiểu có thể **bắt đầu tính lại** theo semantics chuyển class.
- Chuyển class thủ công qua CopyObject có thể làm **thời gian tối thiểu được tính lại**.

Chi tiết nên đối chiếu [Convert object storage classes](https://www.alibabacloud.com/help/en/oss/user-guide/convert-storage-classes) trước khi tối ưu nhiều bước.

### 10.1. Kịch bản xóa sớm

Một object 100 GB được chuyển sang Deep Cold Archive rồi bị xóa sau **20 ngày** dù minimum là **180 ngày**.

Về đơn giản, chi phí lưu có thể tính tương đương đủ 180 ngày, bao gồm phần còn lại 160 ngày sau khi xóa, chưa tính request/transition. Không được lấy “chỉ trả tiền cho 20 ngày” làm dự toán.

### 10.2. Rule chuyển nhiều lần liên tiếp có thể đắt

Một thiết kế kém:

~~~text
Ngày 1: Standard
Ngày 10: IA
Ngày 20: Archive
Ngày 25: Cold Archive
Ngày 40: Delete
~~~

Tùy semantics, những lần chuyển/xóa sớm có thể gây **phí thiếu thời hạn ở nhiều class**, cộng thêm requests. Thiết kế tốt phải căn cứ thời gian sống tổng thể và điều kiện min-duration của từng lần chuyển.

### 10.3. Break-even với phí retrieval

Giả sử một dataset 1.024 GB có đơn giá **giả định**:

- Standard: **0,020 USD/GB-tháng**.
- IA: **0,012 USD/GB-tháng**.
- Retrieval IA: **0,010 USD/GB được đọc**.

Nếu không có đọc lại:

\[
C_{\mathrm{Standard}}=1024\times0{,}020=20{,}48\ USD/tháng
\]

\[
C_{\mathrm{IA}}=1024\times0{,}012=12{,}288\ USD/tháng
\]

Tiết kiệm lý thuyết **8,192 USD/tháng**, trước request và phí khác.

Nếu mỗi tháng đọc lại toàn bộ 1.024 GB một lần, retrieval cost giả định **10,24 USD**; tổng IA xấp xỉ **22,528 USD**, cao hơn Standard.

**Mọi đơn giá trên là giả định để luyện tập, không phải bảng giá Alibaba Cloud.** Region, redundancy, object size, transfer, requests và loại truy xuất quyết định số thật.

### 10.4. Ngưỡng tỷ lệ đọc lại

Với phí retrieval giả định \(p_r\), phần dữ liệu đọc mỗi tháng là \(f\):

\[
C_{\mathrm{IA}}\approx S(p_{\mathrm{IA}}+f p_r)+C_{\mathrm{request}}
\]

Nếu bỏ qua request, IA rẻ hơn Standard khi:

\[
f < \frac{p_{\mathrm{Standard}}-p_{\mathrm{IA}}}{p_r}
\]

Trong ví dụ trên, ngưỡng \(f < 0{,}8\), nghĩa là **dưới 80% dung lượng được đọc lại mỗi tháng** mới rẻ hơn theo mô hình rất đơn giản đó. Đây không phải tiêu chí thật cho mọi sản phẩm; object có thể được đọc nhiều lần, phí request, bandwidth và restore tăng.

## 11. Data retrieval và RTO: Cold chưa chắc phù hợp

### 11.1. Yêu cầu phục hồi theo hành trình

| Dataset | RTO/khả năng truy cập | Lựa chọn cần đánh giá |
|---|---|---|
| Hóa đơn khách đang cần | Vài giây | Standard/IA nếu đáp ứng latency và cost |
| Hóa đơn 5 năm để kiểm toán | Có thể chờ thời gian quy định | Archive/Cold nếu quy trình restore đã thử |
| Backup cho hệ thống yêu cầu RTO 30 phút | Phải sẵn sàng gần ngay | Standard/backup tier phục hồi nhanh |
| Video gốc không xem thường xuyên | Có thể chờ nhiều giờ/ngày | Cold/Deep Cold |
| Audit log phục vụ IR ngay lúc sự cố | Nhanh trong thời hạn incident | Retention hot tối thiểu trước khi archive |

### 11.2. Chi phí retrieval không chỉ là tiền

Cold Archive/Deep Cold Archive cần **restore trước khi tải**; các mức ưu tiên restore khác nhau có thể có thời gian và đơn giá khác nhau. Cần:

1. Ghi rõ restore priority được dùng.
2. Thử restore object thật trong lab.
3. Đo thời gian từ request đến data readable.
4. Tính temporary restored-copy storage (nếu áp dụng).
5. Tính retrieval request và capacity fees.
6. Xác minh application xử lý trạng thái “đang khôi phục” thay vì trả lỗi vĩnh viễn.
7. Quy định ai được authorize restore hàng loạt để tránh hóa đơn đột biến.

**Không dùng Deep Cold cho dữ liệu cần phục hồi trong vài phút** nếu tốc độ truy xuất thực không thể đáp ứng.

## 12. Mô hình lifecycle phù hợp dữ liệu lưu lâu dài

### 12.1. Chiến lược ba pha

~~~mermaid
flowchart TD
    A["Giai đoạn nóng: thường truy cập"] --> B["Giai đoạn ấm: ít truy cập"]
    B --> C["Giai đoạn lạnh: lưu theo chính sách"]
    C --> D{"Đã đến thời hạn xóa hợp lệ?"}
    D -- "Chưa / legal hold" --> E["Tiếp tục giữ + audit"]
    D -- "Đủ điều kiện" --> F["Phê duyệt xóa / expiration"]
~~~

Thiết kế theo nhu cầu:

- Giai đoạn nóng phải phục vụ truy vấn người dùng.
- Giai đoạn ấm phải chịu được chi phí retrieval hợp lý.
- Giai đoạn lạnh phải đáp ứng khả năng restore và compliance.
- Hết vòng đời mới được xóa, không tự cho rằng “lưu càng lâu càng an toàn”.

### 12.2. Không dùng một rule cho mọi bucket

Các bucket có thể có:

- Các chính sách sở hữu khác nhau.
- Tính năng versioning/retention khác nhau.
- Chế độ encryption và key lifecycle khác nhau.
- LRS/ZRS và region khác nhau.
- Hạn chế dữ liệu cư trú ở địa lý cụ thể.
- Đường truy cập trực tiếp hoặc qua CDN khác nhau.

Một rule bucket-wide xóa sau 365 ngày là nguy hiểm nếu trong cùng bucket có hóa đơn phải giữ nhiều năm. Nên tách namespace/prefix/bucket theo retention policy đã thống nhất và dùng quyền để ngăn việc gắn sai policy.

### 12.3. Chú ý OSS-HDFS và dataset đặc biệt

Với bucket có OSS-HDFS enabled, không chuyển storage class của các object thuộc directory quản trị như **.dlsdata/** theo cách làm hỏng khả năng truy cập OSS-HDFS. Cần theo đúng hướng dẫn OSS-HDFS cho lifecycle. [Convert object storage classes](https://www.alibabacloud.com/help/en/oss/user-guide/convert-storage-classes).

## 13. Snapshot ECS: không giống object trong OSS

**ECS snapshots** bảo vệ dữ liệu trên **cloud disks** tại một thời điểm. Đây là cơ chế khác với OSS lifecycle; không dùng OSS object lifecycle để xóa snapshot ECS.

### 13.1. Snapshot giúp giải quyết tình huống nào?

- Trước upgrade/patch hoặc thao tác rủi ro trên ECS.
- Backup đĩa định kỳ theo RPO.
- Khôi phục disk về mốc cũ nếu ứng dụng bị lỗi.
- Tạo disk hoặc custom image cho mục đích phục hồi/triển khai.
- DR cross-region qua chức năng replication có hỗ trợ.

**ECS không tự tạo backup định kỳ chỉ vì instance tồn tại.** Phải cấu hình automatic snapshot policy hoặc dịch vụ backup phù hợp. [Snapshot overview](https://www.alibabacloud.com/help/en/ecs/user-guide/snapshot-overview).

### 13.2. Snapshot size và billing

Snapshot ECS thường là **incremental theo data blocks** sau snapshot đầu tiên, nên không tính đơn giản số snapshot nhân dung lượng toàn bộ disk.

Tổng phí phụ thuộc:

\[
C_{\mathrm{snapshot}} =
S_{\mathrm{standard}}\times p_{\mathrm{standard}}\times t
+
S_{\mathrm{archive}}\times p_{\mathrm{archive}}\times t
+
C_{\mathrm{replication}}
+
C_{\mathrm{operations}}
\]

Cần dùng **snapshot size được ghi nhận trong console**, không lấy luôn kích thước provisioned 1 TB của disk làm dung lượng được lưu trong từng snapshot.

Ví dụ: disk 500 GB có 80 GB block chứa dữ liệu và mỗi ngày thay đổi 5 GB. 30 snapshots **không nhất thiết là 30 × 500 GB**. Dữ liệu thực được snapshot quản lý theo block/chains, xóa một snapshot không đồng nghĩa giải phóng toàn bộ dung lượng của snapshot đó nếu blocks vẫn được snapshot khác tham chiếu.

[Tài liệu ECS snapshot billing](https://www.alibabacloud.com/help/en/ecs/snapshots-1) và [Optimize snapshot costs](https://www.alibabacloud.com/help/en/ecs/user-guide/reduce-snapshot-fees).

## 14. Standard snapshot và Archive snapshot

Alibaba Cloud ECS có **Standard snapshots** và **Archive snapshots** với chính sách/phí khác nhau.

- Standard snapshot: thường dùng cho điểm khôi phục gần hiện tại và các thao tác thường xuyên.
- Archive snapshot: giảm phí lưu cho snapshot cũ, có **mức lưu tối thiểu 60 ngày** và quy trình/giới hạn phục hồi riêng.
- Việc chuyển snapshot sang archive có điều kiện về thời gian giữ ở standard tier; theo tài liệu hiện hành, cần giữ **ít nhất 14 ngày** trước khi archive.
- Snapshot archive có giới hạn tính năng, chẳng hạn **không hỗ trợ snapshot replication trực tiếp như standard snapshot** trong tài liệu mô tả.

### 14.1. Chính sách gợi ý theo nhóm (minh họa)

| Nhóm dữ liệu ECS | Tần suất tạo điểm | Thời gian Standard | Archive/retention |
|---|---|---|---|
| App stateless có IaC | Trước thay đổi quan trọng | Ngắn | Có thể không cần archive nếu tái tạo được |
| File trên data disk quan trọng | Theo RPO đã phê duyệt | Giữ đủ cho restore nhanh | Snapshot cũ archive nếu phù hợp RTO |
| App server dev | Hàng tuần hoặc theo release | 7–14 ngày tùy chính sách | Thường xóa thay vì giữ nhiều tháng |
| DR/compliance snapshot | Theo BIA và audit | Ít nhất theo điều kiện archive | Giữ archive có owner, expiry và test restore |

**Đây không phải lịch mặc định của Alibaba Cloud.** Lịch thật phải đo RPO, tốc độ thay đổi disk, chi phí và thời gian restore.

### 14.2. Bẫy archive snapshot

- Xóa trước 60 ngày có thể bị tính phần thời hạn còn thiếu.
- Archive snapshot không phục vụ mọi tác vụ clone/restore giống Standard trong cùng thời gian.
- Cross-region replication của Standard snapshot có phí traffic và storage tại region đích.
- Không nên archive snapshot là **điểm phục hồi duy nhất** nếu RTO rất ngắn.
- Backup encryption/KMS key và quyền restore vẫn phải hoạt động.

## 15. Automatic Snapshot Policy (ASP): tạo đúng, giữ đúng, xóa đúng

Automatic snapshot policy ECS cho phép:

1. Lập lịch theo ngày/giờ.
2. Áp dụng cho disk hoặc nhóm instance phù hợp.
3. Định nghĩa thời hạn giữ snapshot.
4. Tự xóa snapshots hết hạn theo policy.
5. Có lựa chọn cross-region replication trong tính năng hỗ trợ.
6. Gắn tags/owner phục vụ theo dõi.

### 15.1. Một policy mẫu ở dạng thiết kế

~~~yaml
policyName: app-data-disk-standard
environment: production
scope:
  diskTags:
    backup-tier: high
schedule:
  daysOfWeek: [MON, TUE, WED, THU, FRI, SAT, SUN]
  time: "02:00"
retention:
  standardDays: 30
replication:
  enabled: false
owner: platform-team
costCenter: ecommerce
recoveryTestCadence: quarterly
~~~

**Đây là YAML mô tả yêu cầu, không phải schema ROS hay API CreateAutoSnapshotPolicy.** Khi cấu hình thật phải chọn các trường và cú pháp do ECS console/API hỗ trợ; một lịch mỗi ngày có thể không đủ RPO cho DB cần bảo vệ dữ liệu trong 5 phút.

### 15.2. Những điều cần kiểm tra

- Disk nào đang được associate với policy?
- Disk được thêm vào instance sau đó có tự được áp policy theo tag không?
- Retention áp cho snapshots mới hay các snapshots đã có?
- Có manual snapshots đang được giữ vĩnh viễn không?
- Khi release disk có tùy chọn **xóa automatic snapshots cùng disk** không và hậu quả là gì?
- Snapshot quota có thể làm xóa snapshot cũ tự động không?
- Có monitoring creation failures và latest successful recovery point không?

**Lưu ý:** sửa retention của automatic snapshot policy có thể chỉ áp cho snapshots được tạo **sau thay đổi**, không retroactively rút hạn các snapshot hiện có. Phải kiểm tra danh sách thực tế sau khi thay policy. [Modify automatic snapshot policy](https://www.alibabacloud.com/help/en/ecs/user-guide/modify-an-automatic-snapshot-policy).

### 15.3. Xóa policy không đồng nghĩa xóa snapshot cũ

Theo tài liệu ECS, khi xóa automatic snapshot policy, những snapshots đã tồn tại **không tự bị xóa** cùng policy. Cần audit snapshot list và retention thực tế, tránh tạo nguồn phí dài hạn do hiểu nhầm. [Delete automatic snapshot policy](https://www.alibabacloud.com/help/en/ecs/user-guide/delete-an-automatic-snapshot-policy).

## 16. Cloud Backup ECS: lợi ích và rủi ro trùng phí

Alibaba Cloud **Cloud Backup** có chức năng sao lưu ECS instance dựa trên ECS snapshot service. Khi dùng:

- Có thể tạo backup points và khôi phục toàn instance hoặc disk theo chế độ được hỗ trợ.
- **Cloud Backup software usage fee** và **ECS snapshot storage fee** là hai khoản khác nhau.
- Nếu bật cross-region replication, có thêm snapshot storage tại region đích và traffic.
- Cloud Backup ECS instance backup **không bảo vệ local disks** bằng cơ chế snapshot instance; dữ liệu local cần phương án file/database backup khác.
- Nếu bật archive backup points, cần xét **minimum standard retention 14 ngày** và **archive min 60 ngày** theo tính năng hiện hành.
- Retention của Cloud Backup points được quản lý bởi backup policy; không tùy tiện xóa snapshot thô trong ECS console khi đang thuộc quản lý Cloud Backup.

[Tài liệu Cloud Backup — Back up ECS instances](https://www.alibabacloud.com/help/en/cloud-backup/user-guide/back-up-ecs-instances).

### 16.1. Đừng chồng hai lịch snapshot không cần thiết

Nếu Cloud Backup đang tạo snapshots cho disk, và ECS automatic snapshot policy cũng tạo snapshots cùng disk, có thể sinh ảnh hưởng lịch chụp, quản lý chồng chéo hoặc chi phí khó giải thích. Alibaba Cloud cảnh báo nên tránh chạy đồng thời **Cloud Backup ECS instance backup và native ECS snapshot policy trên cùng disk** nếu không có thiết kế rõ.

Chọn một chủ sở hữu của chính sách cho mỗi phạm vi:

| Phạm vi | Cơ chế được chọn | Ai quản lý retention |
|---|---|---|
| ECS app disks | Native ASP | Platform |
| ECS instance có nhu cầu clone/restore | Cloud Backup | Backup owner |
| RDS managed database | RDS backup/PITR | DBA |
| OSS hóa đơn | OSS lifecycle/versioning | Data owner + Platform |
| Secrets/KMS metadata | Secret/key recovery procedure | Security |

Không suy ra backup toàn instance sẽ bao gồm cả RDS external, NAS mount, OSS bucket hoặc dữ liệu nằm trên local disk.

## 17. RDS backup và snapshot: chi phí phải quản lý riêng

**ApsaraDB RDS** có data backups, log backups và phương án Point-in-Time Recovery (PITR) tùy engine/edition. Cơ chế và cách tính phí **khác ECS snapshot**.

Khi tối ưu chi phí RDS:

1. Xem dung lượng backup dữ liệu và log, phần miễn phí/bao gồm nếu gói hiện tại có, phần vượt và giá theo engine/region.
2. Kiểm tra backup retention có phù hợp recovery window và khả năng phát hiện lỗi trễ không.
3. Xem log backup cần giữ để PITR; nếu giảm retention sẽ ảnh hưởng recovery point.
4. Xác minh backup có còn sau khi release instance; một số engine/disk type có chính sách **giữ backup của instance đã release** và có thể tiếp tục thu phí.
5. Đo thời gian restore và data consistency trước khi chốt cắt giảm.
6. Đánh giá cross-region backup hoặc bản sao DR có phí bổ sung.

### 17.1. Không tự xóa backup chỉ vì tháng này ít restore

Một lỗi dữ liệu logic có thể được phát hiện sau 10 ngày, trong khi RPO vẫn chỉ 5 phút. Giữ backup 2 ngày làm mất khả năng quay về điểm sạch 10 ngày trước, dù RPO gần đây tốt.

**Retention** liên quan khoảng lịch sử cần truy hồi; **RPO** liên quan mức mất dữ liệu tối đa khi khôi phục; chúng không phải một thông số.

### 17.2. RDS sau khi release

Theo tài liệu RDS MySQL cho một số cloud disk instances, backup sau release có thể được giữ theo policy và phát sinh phí sau giai đoạn miễn phí nếu áp dụng. Cần kiểm tra chính sách trước decommissioning và xem lại bill sau release. [RDS backup retention after release](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/configure-backup-retention-policies-for-released-instances).

Không tắt backup retention hoặc xóa point-in-time history chỉ để chốt project trước khi có phê duyệt của data owner và kế hoạch khôi phục.

## 18. Long-term retention, compliance và legal hold

Dữ liệu dài hạn thường có những ràng buộc mâu thuẫn:

- Doanh nghiệp muốn giảm chi phí.
- Pháp lý có thể bắt buộc lưu đủ thời hạn.
- Privacy có thể yêu cầu xóa khi hết mục đích.
- Security cần backup để chống xóa nhầm/ransomware.
- Auditor cần bằng chứng dữ liệu không bị sửa tùy tiện.
- Customer support cần truy xuất trong SLA.

### 18.1. Retention policy không phải lifetime tùy ý

Một mẫu:

~~~yaml
dataset: invoices-issued
dataOwner: finance
dataClassification: confidential
jurisdiction: determined-by-legal-team
retentionDuration: requires-legal-approval
accessSlo: requires-business-approval
storageLifecycle:
  hotWindow: proposed-90-days
  archiveAfter: proposed-270-days
deletion:
  requires: legal-hold-check-and-owner-approval
immutability:
  requirement: review-by-security-and-compliance
backupRecovery:
  rpo: business-defined
  rto: business-defined
policyVersion: draft-01
~~~

Các giá trị là placeholder của quy trình quyết định, **không phải policy có thể chạy**.

### 18.2. Legal hold và WORM

Nếu tổ chức cần bảo toàn hồ sơ, phải đánh giá **Object Lock/WORM/retention** theo tính năng OSS và pháp luật áp dụng. Điều đó có thể ngăn xóa/chỉnh sửa, kể cả khi lifecycle rule yêu cầu expiration.

Không dựa vào một ngày “delete after 365” mà bỏ qua legal hold. Ngược lại, giữ vô thời hạn dữ liệu cá nhân không có căn cứ cũng tăng chi phí và rủi ro.

### 18.3. Quyền xóa và chia tách trách nhiệm

- Application role: đọc/ghi theo chức năng, không được tự thay lifecycle bucket.
- Lifecycle admin: cấu hình rule sau approval, không mặc định có quyền xem dữ liệu nhạy cảm.
- Data owner: quyết định retention và xóa theo yêu cầu.
- Security/compliance: review legal hold, deletion controls và audit.
- Finance/FinOps: quan sát chi phí và đề xuất, không tự quyết xóa dữ liệu.

Một thao tác tiết kiệm chi phí gây mất dữ liệu pháp lý có thể gây thiệt hại lớn hơn toàn bộ hóa đơn storage.

## 19. Bảo vệ dữ liệu dài hạn khỏi lỗi xóa và lộ secrets

### 19.1. Backup không thay security

- Bucket private và RAM policies theo least privilege.
- KMS/SSE khi yêu cầu, quyền decrypt và key lifecycle.
- TLS và network constraints cho truy cập dữ liệu.
- Audit các thay đổi lifecycle, bucket policy, versioning, encryption.
- Object/version immutability khi phù hợp.
- DR backup ở trust boundary khác khi rủi ro ransomware yêu cầu.
- Không lưu secrets/credentials/PII không cần thiết vào logs/bucket archive công khai.

### 19.2. Versioning và cross-region replication không thay backup độc lập

Versioning giữ versions; CRR sao chép sang region khác. Nhưng thao tác xóa, lỗi quyền và replication có thể ảnh hưởng nhiều bản sao tùy cấu hình. Khi cần chống lỗi logic, hãy kết hợp:

- Retention/version history hợp lệ.
- Quản trị quyền DeleteObject/PutBucketLifecycle.
- Kho backup độc lập hơn về quyền và thời hạn.
- Test phục hồi object phiên bản cũ.
- Kịch bản khi KMS key/identity bị vô hiệu hóa.

### 19.3. Cold storage phải phục hồi được

Không đủ để nhìn thấy class **DeepColdArchive**. Cần thử restore:

1. Người dùng được ủy quyền yêu cầu restore.
2. Theo dõi trạng thái và thời gian hoàn thành.
3. Đọc object thật, kiểm checksum hoặc business invariant.
4. Đánh giá phí retrieval/temporary copy.
5. Kiểm tra quyền với KMS key, bucket policy và app.
6. Ghi RTO thực tế và kết luận có phù hợp SLA không.

## 20. FinOps: inventory, allocation và budget monitoring

### 20.1. Danh mục tối thiểu

| Trường | Lý do |
|---|---|
| Account/region | Giá và quyền quản lý khác nhau |
| Service/resource | OSS bucket, snapshot, RDS backup, Cloud Backup |
| Dataset/prefix | Ánh xạ chi phí đến owner và vòng đời |
| Storage class/redundancy | Đơn giá và khả năng DR |
| Object count/avg size | Phát hiện minimum 64 KB và request phí |
| Actual vs billed size | Khoảng chênh đáng ngờ |
| Current/noncurrent versions | Chi phí versioning bị ẩn |
| Incomplete multipart parts | Dung lượng upload chưa kết thúc |
| Last modified/last accessed | Chọn policy chuyển class |
| Snapshot count/retention | Xác định vĩnh viễn hoặc hết hạn |
| Recovery objective | Đảm bảo tối ưu không phá RTO/RPO |
| Owner/cost center | Ai được phép thay policy |
| Last restore test | Có bằng chứng data recoverability |
| Policy/status | Có rule nào bị disable, drift hay không |
| Legal hold/expiry | Quyết định xóa hợp lệ |

### 20.2. Phân bổ chi phí theo dataset

OSS được tính phí theo bucket và billable items; prefix không nhất thiết là đơn vị trực tiếp trên hóa đơn. Để phân bổ:

1. Gắn tags ở mức bucket/resource theo hỗ trợ.
2. Sử dụng quy ước prefix và inventory object metadata.
3. Xuất billing data/Bill Analysis theo tài khoản/region/resource/billable item được hỗ trợ.
4. Phân bổ dung lượng logic và request theo log/metrics có độ tin cậy.
5. Ghi rõ ước lượng nếu không có granular usage trực tiếp.
6. So sánh Actual cost với budget theo team/ứng dụng.

**Không gán chi phí ảo cho một prefix nếu không có dữ liệu đo**. Với shared bucket, cần quy tắc allocation được finance thống nhất.

### 20.3. KPI theo dõi

- Storage cost per TB-month theo class.
- Percentage cold-eligible bytes còn ở Standard.
- Retrieval cost / capacity savings.
- Number and total size of noncurrent versions.
- Incomplete multipart bytes.
- Average object size vs minimum billable size.
- Snapshot age histogram và snapshot storage growth.
- Archive snapshot share và early deletion charges.
- Retention compliance coverage.
- Last successful restore test và achieved RTO.
- Cost per business unit (ví dụ per 1.000 invoices) với denominator rõ.
- Lifecycle request fees và spikes sau rollout.

Đặt ngân sách và anomaly alerts theo tháng/ngày tùy mức biến động. Chi phí request hoặc retrieval có thể tăng đột biến dù storage GB giảm.

## 21. Mô hình dự toán ba chiến lược OSS

Giả sử 10 TB dữ liệu (lấy **10.000 GB** để đơn giản số học), tồn tại một tháng, kích thước object lớn nên không bị min-size, không thay đổi dữ liệu trong tháng. Đơn giá **GIẢ ĐỊNH**:

| Class | Đơn giá giả định USD/GB-tháng |
|---|---:|
| Standard | 0,020 |
| IA | 0,012 |
| Archive | 0,006 |

Kết quả storage-only:

| Chiến lược | Tỷ lệ dữ liệu | Chi phí storage giả định |
|---|---|---:|
| A: toàn Standard | 100% Standard | 200 USD/tháng |
| B: 30% Standard, 70% IA | 3.000 GB Standard, 7.000 GB IA | 144 USD/tháng |
| C: 20% Standard, 30% IA, 50% Archive | 2.000 GB Standard, 3.000 GB IA, 5.000 GB Archive | 106 USD/tháng |

**Phép tính:** C = 2.000×0,020 + 3.000×0,012 + 5.000×0,006 = **106 USD**.

Nhưng chiến lược C chỉ thực sự hợp lý nếu:

- 5.000 GB Archive đủ thời hạn lưu, không có xóa sớm.
- Lượt truy cập Archive không tạo retrieval/restore cost lớn.
- RTO của dữ liệu Archive không ngắn.
- Transition/requests và replication cost được tính.
- Dữ liệu lưu trong class tương ứng thực sự đủ điều kiện.
- Security/compliance chấp thuận.

**Không dùng bảng giả định làm báo giá dịch vụ.** Phải điền giá của account/region, billing unit và giảm giá resource plan hợp lệ.

### 21.1. Thêm chi phí truy xuất vào mô hình

Nếu Archive có phí truy xuất và 20% dữ liệu được đọc trong tháng, tiết kiệm storage-only có thể bị ăn mòn. Hãy làm sensitivity analysis theo ba mức:

- **Low retrieval:** 0,1% dung lượng/tháng.
- **Expected retrieval:** theo lịch sử 30–90 ngày.
- **Peak retrieval:** 100% khi kiểm toán/DR.

Với mỗi mức tính **retrieval GB, số request, priority, temporary restored copy, network egress, latency**. Với sự kiện kiểm toán, có thể dự toán theo một lần nhiều năm chứ không chỉ trung bình tháng.

### 21.2. Payback period

Một migration lớn có thể tốn request/restore/data transfer và chi phí nhân lực. Đặt:

\[
\mathrm{PaybackMonths} =
\frac{\mathrm{OneTimeTransitionCost}}
{\mathrm{MonthlyNetSavings}}
\]

Chỉ dùng khi MonthlyNetSavings dương và mô hình đã tính các chi phí còn lại. Nếu dữ liệu dự kiến bị xóa trước payback, không nên chuyển class.

## 22. Case study: ứng dụng bán hàng trên Alibaba Cloud

Giả sử hệ thống Spring Boot dùng:

- 2 TB ảnh sản phẩm đang bán, tải thường xuyên.
- 8 TB hóa đơn lịch sử; 2 TB mới, 6 TB cũ.
- 3 TB log trong OSS, có nhiều object nhỏ.
- 1 TB exports khách hàng có TTL ngắn.
- 60 ECS disk snapshots qua nhiều project.
- Cloud Backup cho ECS workloads quan trọng.
- RDS data/log backups theo recovery policy.

### 22.1. Phát hiện

1. Toàn bộ OSS ở Standard, kể cả hóa đơn đã đóng kỳ.
2. Log được upload 1–10 KB/object, chuẩn bị chuyển IA toàn bộ.
3. Bucket bật versioning nhưng không quản lý noncurrent versions.
4. Incomplete multipart uploads tích lũy sau retry lỗi.
5. Automatic snapshots ở một project giữ vĩnh viễn.
6. Cloud Backup và native snapshot policy có phạm vi chồng nhau.
7. Chưa ai thử restore hóa đơn sau khi chuyển Archive.
8. Billing không phân bổ được theo team, region và storage class.

### 22.2. Đề xuất có điều kiện

| Vấn đề | Hành động đề xuất | Tiền đề bắt buộc |
|---|---|---|
| Hóa đơn cũ | Phân loại theo tuổi và hành trình, thử IA/Archive | Legal retention, RTO và data owner |
| Log nhỏ | Gộp object theo batch/nén hợp lý | Giữ khả năng tìm kiếm, kiểm soát xóa |
| Noncurrent versions | Policy riêng theo tuổi phiên bản | Đã kiểm tra legal hold và rollback |
| Multipart parts | Abort incomplete upload sau tuổi hợp lý | Không ảnh hưởng active long-running uploads |
| Snapshot giữ vĩnh viễn | Inventory, owner, retention và archive hoặc xóa có kiểm soát | Restore test, dependencies, quyền |
| Backup chồng nhau | Một cơ chế owner cho mỗi disk | RPO/RTO và phương án rollback |
| Chưa test Archive | Restore drill trên object giả rồi mẫu thực được phép | Không ảnh hưởng dữ liệu thật |
| Không thấy chi phí | Tạo dashboard cost allocation | Billing data được phép truy cập |

### 22.3. Không làm trong một lần thay đổi

Tách thành các đợt:

1. **Observe:** đo usage/cost/retention, chưa thay đổi.
2. **Pilot:** chọn prefix lab và snapshots không quan trọng, được phê duyệt.
3. **Validate:** kiểm request bill, storage class, restore test, lifecycle lag.
4. **Canary:** áp lên một phần dữ liệu production có owner duyệt.
5. **Scale:** triển khai rộng có cảnh báo và rollback cho cấu hình.
6. **Maintain:** kiểm drift, bills, expired assets và audit định kỳ.

## 23. Quy trình thực thi FinOps an toàn từng bước

### Bước 1 — Xác định mục tiêu

Ví dụ: giảm 20% chi phí lưu trữ dữ liệu lạnh trong 90 ngày nhưng:

- Không vi phạm retention.
- Không làm chậm hành trình tải hóa đơn hiện hành.
- Không tăng RTO vượt ngưỡng.
- Không mất bản sao recovery duy nhất.
- Không mở rộng quyền hoặc public access.
- Không vượt ngân sách phí retrieval.

### Bước 2 — Xuất inventory

Dùng console/API của các dịch vụ được cấp quyền để thu: OSS bucket/class/version count, multipart bytes, ECS snapshots/storage tiers, Cloud Backup points và RDS backups. Gắn region, owner, age, size, retention, restore test.

### Bước 3 — Lập ma trận cost × risk

Mỗi dataset có các cột: current class, proposed class, latest access, average object size, count, retention, RTO, RPO, legal hold, monthly storage cost, requests/retrieval, one-time migration cost, expected savings, owner.

### Bước 4 — Xác minh policy

Rà soát toàn bộ lifecycle rules đang tồn tại; **Get trước Put** để tránh ghi đè policy. Kiểm tra prefix, tags, versioning, multipart, min-duration, service availability.

### Bước 5 — Dry-run theo inventory

Nếu chưa có tính năng dry-run trực tiếp được hỗ trợ, hãy **mô phỏng bằng danh sách object/metadata**, không gọi API xóa/chuyển class. Tính số object, bytes, object size distribution, expected age transitions và các ngoại lệ.

### Bước 6 — Pilot trên dữ liệu lab

Tạo object giả có hành vi tương đương. Bật policy hẹp và kiểm sau chu kỳ lifecycle. Với snapshot, tạo backup/test restore riêng, không lấy điểm recovery production duy nhất.

### Bước 7 — Đo tổng chi phí

Sau pilot, so sánh **actual cost** theo billable items, không chỉ storage GB. Theo dõi request/retrieval/spikes/early-deletion.

### Bước 8 — Kiểm thử khả năng phục hồi

Khôi phục một object Archive/Cold được phép; thử restore ECS snapshot hoặc Cloud Backup point vào môi trường cô lập. Đo thời gian và kiểm checksum/business invariant.

### Bước 9 — Phê duyệt production

Data owner/compliance chấp thuận retention; security review KMS/RAM/immutability; platform xác nhận restore; finance xác nhận savings net và budget.

### Bước 10 — Theo dõi liên tục

Mở anomaly alerts cho cost growth, versioning growth, incomplete multipart, restore failures, retention drift, snapshot age và backup coverage. Đánh giá lại khi dữ liệu tăng hoặc access pattern đổi.

## 24. Bài thực hành: tối ưu chi phí bucket lab và snapshot lab

**Phạm vi:** chỉ bucket OSS và ECS disk thử nghiệm được cấp quyền, dữ liệu giả. **Không chạy expiration/deletion trên production.**

### 24.1. Bài A — Phân loại dữ liệu

Tạo bảng:

~~~text
Dataset                     Size       Avg object   Reads/month   Retention
logs/application/           300 GB     8 KB         nhiều 7 ngày  90 ngày
reports/temporary/           50 GB    2 MB         ít           14 ngày
invoices/closed/            800 GB  400 KB         rất ít       theo luật
audit/                      200 GB   10 MB         theo đợt     theo policy
~~~

Hãy xác định dataset nào nên expiration, dataset nào có thể chuyển class và dataset nào cần ưu tiên giữ hot.

### 24.2. Bài B — Kiểm tra minimum size

Với 1.000.000 object 4 KiB chuyển IA, tính actual và billed size. **Đáp án:** xấp xỉ **3,81 GiB** actual và **61,04 GiB** billed, chênh **16 lần**.

Giải thích vì sao gộp object có thể tiết kiệm hơn chuyển class, nhưng phải kiểm soát truy vấn và xóa từng dữ liệu.

### 24.3. Bài C — Lập policy proposal

Đề xuất:

- reports/temporary/: xóa sau 14 ngày nếu owner cho phép.
- logs/application/: chuyển IA ngày 30, Archive ngày 120, xóa ngày 365 nếu policy hợp lệ.
- invoices/closed/: giữ theo pháp lý, không tự xóa.
- incomplete multipart under tmp/uploads/: abort sau 7 ngày nếu job hợp lệ ngắn hơn.

Lưu đề xuất dưới dạng bảng review, **không áp lên bucket thật trước khi được phê duyệt**.

### 24.4. Bài D — Triển khai policy lab

Nếu được phép, tạo bucket lab với một số object test và áp XML lifecycle ở phần 7/9. Đọc lại GetBucketLifecycle và chụp metadata đã lọc. Vì lifecycle theo tuổi object, không giả lập bằng việc đổi thời gian hệ thống; có thể theo dõi trong một chu kỳ hoặc dùng object có metadata phù hợp theo công cụ test được cấp.

Không dựa vào kết quả ngay sau khi PUT để kết luận lifecycle đã thực thi.

### 24.5. Bài E — Snapshot inventory

Lập bảng mỗi snapshot:

~~~text
snapshot-id | region | source-disk | created-at | size | tier
policy-owner | retention | dependencies | last-restore-test
~~~

Phát hiện snapshots không owner, giữ vĩnh viễn ngoài kế hoạch, chưa test, hoặc trùng Cloud Backup. **Không xóa** các snapshot có thể còn được image/disk/backup point tham chiếu.

### 24.6. Bài F — Dự toán

Điền đơn giá OSS/ECS thật hoặc một bộ giá **giả định có nhãn**. Tính:

1. Chi phí ước lượng trước tối ưu.
2. Chi phí sau theo storage tiers.
3. Phí transition/requests.
4. Phí retrieval ở ba mức nhu cầu.
5. Early-deletion fee nếu rule không đủ ngày.
6. Snapshot archive và Cloud Backup cost.
7. Net monthly savings và payback.
8. Chênh RTO và compliance impact.

### 24.7. Bài G — Test restore

- Thử đọc object Archive/Cold được phép và đo thời gian tới khi dữ liệu khả dụng.
- Thử restore snapshot lab vào disk/instance cô lập theo tính năng hỗ trợ.
- Kiểm checksum/file content, quyền và KMS encryption.
- Ghi kết quả PASS/FAIL/UNKNOWN.
- Dọn tài nguyên restore tạm thời để tránh chi phí kéo dài.

### 24.8. Mẫu báo cáo

~~~yaml
assessmentId: FINOPS-STORAGE-LAB-001
service: CLOUD_PROVIDERS_ALIBABA
environment: lab
scope:
  - oss-lab-bucket
  - ecs-lab-disk-snapshots
proposal:
  currentMonthlyCostUsd: 200.00
  projectedMonthlyCostUsd: 140.00
  projectedNetSavingsUsd: 60.00
  priceBasis: hypothetical-training-rates
guardrails:
  approvedRetention: PENDING
  recoveryTest: PENDING
  minDurationChecked: true
  objectVersionsReviewed: true
  legalHoldReviewed: false
findings:
  - dataset: logs/application/
    issue: many-small-objects
    action: aggregate-before-cold-transition
  - dataset: ecs-snapshots
    issue: unknown-owner-retention
    action: inventory-and-approve-before-delete
decision: NEEDS_REVIEW
notes: "Chỉ là báo cáo minh họa, không phải kết quả cloud thật."
~~~

### Tiêu chí nghiệm thu

- Có phân loại dữ liệu và chủ sở hữu.
- Tính đầy đủ phí storage, request, retrieval, restore, min-duration.
- Phát hiện bẫy object nhỏ, versioning và multipart.
- Có policy lifecycle đủ cụ thể và không áp sai prefix.
- Biết PutBucketLifecycle ghi đè toàn bộ rules, có backup config cũ.
- Có phân biệt ECS snapshots, Cloud Backup và RDS backup.
- Snapshot archive/retention không làm mất recovery point duy nhất.
- Restore được thử trong lab và ghi RTO/cost.
- Có kế hoạch theo dõi chi phí, bất thường và compliance.
- Không thao tác phá hủy dữ liệu production.

## 25. Troubleshooting: tại sao chi phí không giảm?

| Triệu chứng | Nguyên nhân có thể | Cách xác minh |
|---|---|---|
| Tạo lifecycle rule nhưng object chưa chuyển | Rule chưa load, chưa đến chu kỳ chạy | Kiểm tra thời gian, status, age, prefix |
| Object không thuộc rule | Prefix sai, tags sai, object size/filter không khớp | Xem key và metadata thực |
| Storage GB giảm nhưng bill tăng | Retrieval, requests, early-deletion, replication | Xem itemized bill |
| IA/Archive tốn hơn dự kiến | Quá nhiều objects dưới 64 KB | So actual vs billed size |
| Log OSS không biến mất | Không có expiration/lifecycle hoặc versioning giữ bản cũ | Xem current/noncurrent versions |
| Expiration không giải phóng storage | Delete marker đã được tạo, previous versions còn | NoncurrentVersionExpiration với approval |
| Incomplete parts vẫn tăng | Upload failures hoặc chưa có abort policy | Xem multipart uploads |
| Archive lấy dữ liệu quá chậm | Chọn class/priority không phù hợp RTO | Restore drill và SLA |
| Snapshot count giảm nhưng size ít đổi | Incremental blocks vẫn được snapshot khác tham chiếu | Xem snapshot charged size |
| Đã xóa policy mà snapshot vẫn có phí | Existing snapshots không tự xóa cùng policy | Xem retention từng snapshot |
| Cloud Backup tốn nhiều | Software usage + ECS snapshot storage, có replication | Phân tách billable items |
| Giảm retention nhưng snapshot cũ giữ lâu | Thay policy chỉ áp snapshots mới | Audit existing snapshot expiry |
| Snapshot archive phát sinh phí xóa sớm | Chưa đủ 60 ngày | Kiểm tra tuổi archive |
| RDS đã release vẫn có backup phí | Retain-after-release policy | Kiểm RDS retained backups |
| Chuyển class Cold rồi xóa sớm | Bắt đầu lại min-duration 180 ngày | Kiểm transition history |
| Một prefix vô tình bị xóa | Rule prefix rộng/chồng lấn | Restore/quarantine, rà soát thay đổi và legal scope |
| Ảnh sản phẩm tải chậm sau archive | Hot data bị class lạnh | Sửa phân loại và khôi phục class phù hợp |

**Không chữa lỗi hóa đơn bằng cách vô hiệu bảo mật hoặc tự xóa hàng loạt.** Nếu billing tăng đột biến, khoanh vùng dataset và chọn biện pháp an toàn để ngăn phát sinh thêm, rồi xử lý theo change management.

## 26. Checklist trước khi đưa lifecycle/retention vào production

| Nhóm kiểm soát | Câu hỏi | Bằng chứng |
|---|---|---|
| Scope | Đúng account, region, bucket, prefix, storage tier? | Inventory và review |
| Owner | Ai có quyền quyết định lưu/chuyển/xóa? | Data ownership |
| Legal | Retention, deletion, legal hold đã được phê duyệt? | Compliance approval |
| Security | RAM/KMS và bucket policy đúng? | Config snapshot |
| Access | Dữ liệu còn được đọc trong deadline của người dùng? | Access analysis + test |
| Storage economics | Min 64 KB, 30/60/180 ngày đã tính? | Pricing worksheet |
| Operations | Transition/retrieval/restore/egress đã tính? | Cost model |
| Versions | Noncurrent versions và delete markers có kế hoạch? | Version inventory |
| Multipart | Incomplete uploads có TTL phù hợp? | Parts report |
| Rule change | Đã backup GetBucketLifecycle trước PUT? | Rule revision |
| RTO/RPO | Cold storage/snapshot archive có đáp ứng? | Restore drill |
| Snapshot | Native ASP vs Cloud Backup không chồng vô ích? | Backup ownership map |
| RDS | Backup/log retention giữ đúng PITR window? | DBA approval |
| Monitoring | Có anomaly alert và measured savings? | Dashboard + billing |
| Rollback | Biết rollback rule không tự undo object đã xóa? | Runbook |
| Cost center | Dữ liệu có owner/budget? | Cost allocation report |
| Governance | Có phê duyệt, ticket, evidence và lần review sau? | Change record |

## 27. Câu hỏi tự kiểm tra

1. Vì sao tối ưu chỉ theo giá GB-tháng có thể làm tổng hóa đơn cao hơn?
2. Standard, IA, Archive, Cold Archive và Deep Cold Archive khác nhau về thời gian truy cập thế nào?
3. Thời gian lưu tối thiểu tương ứng của IA, Archive và Deep Cold là bao nhiêu?
4. Một triệu object 4 KiB chuyển IA bị tính dung lượng tối thiểu khoảng bao nhiêu?
5. Tại sao transition/delete trước minimum duration có thể không tiết kiệm tiền?
6. Khi chuyển sang Cold Archive, cách tính minimum duration có thể thay đổi thế nào?
7. Lifecycle dựa trên last modified khác last access ở đâu?
8. Prefix logs/ khác prefix logs thế nào khi có objects logs-old/...?
9. Vì sao PutBucketLifecycle có thể xóa các rules đã tạo trước đó?
10. Với bucket bật versioning, expiration current version có luôn xóa mọi bytes không?
11. NoncurrentVersionExpiration khác xóa delete marker thế nào?
12. Multipart uploads chưa hoàn tất gây chi phí vì sao?
13. Tại sao RTO phải được xét trước khi đưa dữ liệu vào Deep Cold?
14. Snapshot ECS có luôn tính phí bằng kích thước toàn bộ disk nhân số snapshot không?
15. Standard snapshot và Archive snapshot khác gì? Min archive bao lâu?
16. Vì sao thay retention của automatic snapshot policy chưa chắc giảm chi phí snapshot cũ ngay?
17. Xóa automatic snapshot policy có tự xóa tất cả snapshots hiện có không?
18. Cloud Backup ECS instance backup có thể phát sinh những nhóm phí nào?
19. Vì sao không nên lập hai lịch backup chồng cho cùng disk mà không có design?
20. ECS instance backup có tự bảo vệ local disk không?
21. RDS backups có dùng cùng lifecycle rule với OSS objects không?
22. Dữ liệu có legal hold có nên bị xóa theo expiration mặc định không?
23. Vì sao có thể cần lưu object versions và backup ở trust boundary khác?
24. Những metrics nào giúp đo tiết kiệm **net** sau lifecycle change?
25. Nếu phí retrieval tăng mạnh sau tối ưu, cần kiểm tra gì trước khi thay policy?

## 28. Kết luận

**OSS lifecycle, ECS snapshots và retention dữ liệu lâu dài là ba công cụ khác nhau**, dù đều ảnh hưởng tới hóa đơn cloud.

- OSS lifecycle quyết định **khi nào object chuyển lớp hoặc hết hạn**, phải tính storage class, min-size, min-duration, retrieval, request và versions.
- ECS snapshot policy quyết định **khi nào chụp disk và giữ bao lâu**, có chi phí incremental storage và tier archive riêng.
- Cloud Backup/RDS backup quản lý **điểm khôi phục và dữ liệu hệ thống**, phải bảo vệ RPO/RTO, quyền và khả năng restore.
- Long-term retention là quyết định **nghiệp vụ/pháp lý/bảo mật**, không phải tùy chọn tối ưu tiền đơn thuần.
- FinOps chỉ có ý nghĩa khi đo **net savings**, khả năng truy xuất, chi phí phục hồi và tác động người dùng sau khi áp policy.

Thực hành tốt nhất là **inventory → phân loại → tính đủ chi phí → pilot → kiểm thử restore → phê duyệt → rollout giới hạn → theo dõi**. Những thao tác xóa vĩnh viễn không có rollback chỉ nên xảy ra sau khi đã chứng minh dữ liệu hết nghĩa vụ lưu giữ và không còn cần cho phục hồi.

## Tài liệu tham khảo

1. [Alibaba Cloud OSS — Lifecycle overview](https://www.alibabacloud.com/help/en/oss/user-guide/overview-54/): cơ chế, thời điểm chạy và các loại rule.
2. [Alibaba Cloud OSS — Storage classes](https://www.alibabacloud.com/help/en/oss/user-guide/overview-53): Standard, IA, Archive, Cold và Deep Cold.
3. [Alibaba Cloud OSS — Storage fees](https://www.alibabacloud.com/help/en/oss/storage-fees): minimum size, duration và billable items.
4. [Alibaba Cloud OSS — Billing overview](https://www.alibabacloud.com/help/en/oss/billing-overview): requests, egress, storage và value-added services.
5. [Alibaba Cloud OSS — Convert object storage classes](https://www.alibabacloud.com/help/en/oss/user-guide/convert-storage-classes): minimum duration và cách tính sau transition.
6. [Alibaba Cloud OSS — Lifecycle based on last modified](https://www.alibabacloud.com/help/en/oss/user-guide/lifecycle-rules-based-on-the-last-modified-time): prefix, tags, transitions và expiry.
7. [Alibaba Cloud OSS — Lifecycle based on last access](https://www.alibabacloud.com/help/en/oss/user-guide/lifecycle-rules-based-on-the-last-access-time): yêu cầu bật tracking và semantics.
8. [Alibaba Cloud OSS — PutBucketLifecycle](https://www.alibabacloud.com/help/en/oss/developer-reference/putbucketlifecycle): XML schema và overwrite semantics.
9. [Alibaba Cloud OSS — ossutil put-bucket-lifecycle](https://www.alibabacloud.com/help/en/oss/developer-reference/put-bucket-lifecycle): CLI version và file input.
10. [Alibaba Cloud OSS — Lifecycle and object versions](https://www.alibabacloud.com/help/en/oss/user-guide/configure-lifecycle-rules-to-manage-object-versions): noncurrent và delete marker.
11. [Alibaba Cloud OSS — Lifecycle fees](https://www.alibabacloud.com/help/en/oss/user-guide/fees-related-to-lifecycle-rules): operation, region và phí xóa/chuyển.
12. [Alibaba Cloud OSS — Deep Cold best practices](https://www.alibabacloud.com/help/en/oss/user-guide/deep-cold-archive-storage-usage-best-practices): min-duration và chi phí bất ngờ.
13. [Alibaba Cloud ECS — Snapshots overview](https://www.alibabacloud.com/help/en/ecs/user-guide/snapshot-overview/): điểm khôi phục cloud disks.
14. [Alibaba Cloud ECS — Snapshot billing](https://www.alibabacloud.com/help/en/ecs/snapshots-1): archive, retention, replication và billing.
15. [Alibaba Cloud ECS — Optimize snapshot costs](https://www.alibabacloud.com/help/en/ecs/user-guide/reduce-snapshot-fees): kích thước incremental và chính sách tối ưu.
16. [Alibaba Cloud ECS — Automatic snapshot policy](https://www.alibabacloud.com/help/en/ecs/user-guide/automatically-create-snapshots/): lịch và retention.
17. [Alibaba Cloud ECS — Modify snapshot policy](https://www.alibabacloud.com/help/en/ecs/user-guide/modify-an-automatic-snapshot-policy): hiệu lực của retention mới.
18. [Alibaba Cloud ECS — Delete snapshot policy](https://www.alibabacloud.com/help/en/ecs/user-guide/delete-an-automatic-snapshot-policy): snapshots còn tồn tại sau xóa policy.
19. [Alibaba Cloud Cloud Backup — Back up ECS instances](https://www.alibabacloud.com/help/en/cloud-backup/user-guide/back-up-ecs-instances): snapshot storage và software fees, giới hạn local disks.
20. [Alibaba Cloud RDS — Retained backups after instance release](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/configure-backup-retention-policies-for-released-instances): policy và phí backup sau release.
