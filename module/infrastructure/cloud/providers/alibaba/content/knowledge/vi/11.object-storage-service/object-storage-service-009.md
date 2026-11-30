# Versioning và khôi phục object bị ghi đè hoặc xóa trong Alibaba Cloud OSS

## 1. Bối cảnh và mục tiêu

Hệ thống Orders lưu hóa đơn PDF, ảnh sản phẩm và file báo cáo vào **Alibaba Cloud Object Storage Service (OSS)**. Một lỗi deploy khiến service tải lên file có cùng object key nhưng nội dung sai; trong một sự cố khác, nhân viên vô tình xóa bản báo cáo đang sử dụng. Nếu bucket không có cơ chế giữ lịch sử, thao tác ghi đè hoặc xóa có thể làm mất bản dữ liệu cần khôi phục.

**OSS Versioning** cho phép giữ nhiều phiên bản của một object trong cùng bucket. Khi được bật đúng thời điểm, dịch vụ cấp **VersionId** cho các lần ghi và dùng **delete marker** cho lệnh xóa không chỉ định phiên bản. Nhờ đó, người quản trị có thể tìm bản trước, tải về để xác minh, sau đó khôi phục nội dung cần thiết.

Trong chương **Object Storage Service** của module **CLOUD_PROVIDERS_ALIBABA**, bài này giải thích từ mô hình dữ liệu đến thao tác thực hành, đồng thời kết nối kiến thức VPC, ECS, RAM, OSS, database, bảo mật, khôi phục sự cố, quan sát và kiểm soát chi phí.

Sau bài học, người học có thể:

1. Phân biệt `Disabled`, `Enabled` và `Suspended` của bucket versioning.
2. Giải thích `VersionId`, current/noncurrent version, delete marker và hành vi GET/PUT/DELETE.
3. Khôi phục object bị ghi đè bằng **copy phiên bản lịch sử thành current version mới**.
4. Khôi phục object bị xóa bằng chọn phiên bản cũ hoặc xử lý delete marker có kiểm soát.
5. Sử dụng OSS Console và `ossutil` để bật versioning, kiểm tra lịch sử, tải và khôi phục một phiên bản.
6. Thiết kế quyền RAM tối thiểu để chặn xóa phiên bản vĩnh viễn không được phép.
7. Kết hợp versioning với lifecycle, backup, replication, monitoring và retention để cân bằng khả năng khôi phục với chi phí.
8. Viết runbook có bước chuẩn bị, xác minh, rollback và kiểm thử mất dữ liệu trong **bucket lab**.

**Nguyên tắc quan trọng:** Versioning không đồng nghĩa backup bất biến. Người có quyền xóa version cụ thể hoặc chính sách lifecycle xóa noncurrent version vẫn có thể khiến dữ liệu không thể khôi phục.

## 2. Cách OSS quản lý bucket, object key và phiên bản

Trong object storage, **bucket** là không gian tên chứa object; **object key** là định danh logic, ví dụ `invoices/2026/order-1001.pdf`. Thư mục trong giao diện thường được biểu diễn qua prefix có ký tự `/`, không phải filesystem POSIX như NAS.

Khi versioning bật, một key có thể có nhiều bản dữ liệu:

```text
Bucket: orders-invoices-prod (ví dụ)
Object key: invoices/2026/order-1001.pdf

2026-11-29 09:00  PUT PDF v1  -> VersionId=A
2026-11-29 10:30  PUT PDF v2  -> VersionId=B (current)

Object key                         VersionId    Trạng thái
invoices/2026/order-1001.pdf       B            Current
invoices/2026/order-1001.pdf       A            Noncurrent
```

Các giá trị `A`, `B` chỉ minh họa; VersionId thật do OSS sinh ra, thường là chuỗi dài. Không suy luận thứ tự phiên bản bằng cách so sánh chuỗi VersionId. Hãy dùng danh sách phiên bản, thời gian sửa đổi, metadata và cờ `IsLatest`.

| Thuật ngữ | Giải thích | Hệ quả |
| --- | --- | --- |
| Bucket versioning | Thiết lập **ở cấp bucket** | Ảnh hưởng tất cả object phù hợp trong bucket, không chỉ một thư mục |
| Object key | Đường dẫn logic của object trong bucket | Nhiều version cùng một key |
| VersionId | Định danh một phiên bản cụ thể | Dùng để tải/copy/xóa có mục tiêu |
| Current version | Phiên bản mới nhất về mặt logic | GET không kèm VersionId thường truy cập bản này |
| Noncurrent version | Phiên bản lịch sử không còn là current | Vẫn lưu và thường vẫn phát sinh phí lưu trữ |
| Delete marker | Phiên bản đặc biệt biểu thị object đã bị xóa | Nếu đang là current, GET không có VersionId trả 404 |
| Null version | Phiên bản có VersionId `null`, thường liên quan bucket chưa bật hoặc đang suspended | Có thể bị thay thế khi bucket suspended |

**Versioning lưu object data và các thuộc tính liên quan tới từng version**, nhưng không phải hệ thống quản lý phiên bản phần mềm: các bản object không có cơ chế merge, branch hay giải quyết xung đột nghiệp vụ như Git. Ứng dụng vẫn phải tự quản lý khóa nghiệp vụ, ai ghi file, nội dung nào hợp lệ và bản nào nên được công bố.

## 3. Ba trạng thái versioning của bucket

| Trạng thái | Khi PUT cùng một key | Khi DELETE không chỉ định VersionId | Khả năng khôi phục |
| --- | --- | --- | --- |
| **Disabled** (mặc định chưa bật) | Ghi đè nội dung hiện có | Xóa object khỏi bucket | Không có lịch sử version mới do OSS versioning cung cấp |
| **Enabled** | Sinh một VersionId mới, bản cũ trở thành noncurrent | Sinh delete marker; các bản dữ liệu trước vẫn còn | Có thể đọc/copy bản trước nếu chưa bị xóa vĩnh viễn |
| **Suspended** | Sinh/thay phiên bản có VersionId `null`; giữ lại các bản cũ có ID riêng | Tạo/thay delete marker `null` theo quy tắc dịch vụ | Bản lịch sử có ID riêng vẫn còn, nhưng lịch sử mới không được bảo vệ đầy đủ |

### 3.1. Disabled

Bucket mới mặc định **chưa bật versioning** trừ khi người tạo chọn bật. Nếu đã ghi đè một object ở thời điểm versioning còn Disabled, sau này mới bật versioning **không làm xuất hiện lại nội dung cũ**. Phải tìm backup, replica hoặc bản sao khác nếu có.

### 3.2. Enabled

Sau khi bật, OSS gán VersionId duy nhất cho mỗi object mới được ghi vào bucket. Ghi thêm dữ liệu với cùng key tạo bản mới; bản trước được giữ lại. DELETE không kèm VersionId không xóa các bản lịch sử mà thêm delete marker. Có thể bật ngay lúc tạo bucket hoặc bật ở bucket đã tồn tại.

### 3.3. Suspended

**Suspend không đồng nghĩa tắt hẳn versioning và cũng không xóa lịch sử.** Các phiên bản đã có ID riêng được giữ lại theo chính sách hiện hành. Tuy nhiên, upload mới có thể dùng `null` version và ghi đè `null` version cũ; xóa mới có thể tạo `null` delete marker. Vì vậy sau khi suspend, bạn có thể mất khả năng hoàn tác **những lần ghi đè tiếp theo của null version**.

**Quy tắc một chiều:** sau khi bucket đã từng Enabled, không thể quay về trạng thái chưa từng bật (Disabled/Unversioned). Có thể chuyển giữa Enabled và Suspended. Cần xem xét vòng đời bucket, chi phí và ứng dụng trước khi bật.

### 3.4. Trường hợp object có trước khi bật

Object tồn tại trước lúc bật versioning có thể là **null version**. Bật versioning không làm mất object/ACL hiện có. Những lần PUT sau sẽ sinh VersionId mới; null version trước đó có thể trở thành noncurrent. Khi kiểm tra lịch sử, đừng nhầm `VersionId=null` với lỗi API hoặc object không tồn tại.

## 4. Dòng thời gian: ghi đè và xóa ảnh hưởng dữ liệu thế nào?

```mermaid
flowchart TD
    A["PUT hóa đơn đúng → Version A"] --> B["PUT nhầm hóa đơn → Version B, current"]
    B --> C["DELETE không kèm VersionId → Delete marker M, current"]
    C --> D{"Cần phục hồi cách nào?"}
    D --> E["Copy Version A → Version C mới, current"]
    D --> F["Xóa đúng delete marker M → Version B lại hiện"]
    E --> G["GET mặc định trả bản A vừa được copy"]
    F --> H["GET mặc định trả bản B trước khi xóa"]
```

Ví dụ cụ thể:

| Thời điểm | Thao tác | Current | Các version dữ liệu còn lại | GET key không có VersionId |
| --- | --- | --- | --- | --- |
| T1 | PUT nội dung đúng | A | A | Nội dung A |
| T2 | PUT nhầm nội dung sai | B | B, A | Nội dung B |
| T3 | DELETE không chỉ định VersionId | Delete marker M | B, A | 404 Not Found |
| T4a | Copy A thành bản mới | C (nội dung A) | C, B, A; marker M trở thành lịch sử | Nội dung A |
| T4b (nhánh khác từ T3) | Xóa đích danh marker M | B | B, A | Nội dung B |

Nhánh T4a và T4b là **hai phương án độc lập**, không làm đồng thời khi chưa cân nhắc kết quả mong muốn. Nếu B là bản ghi đè sai, việc chỉ xóa marker M sẽ đưa B trở lại, **không phải A**. Khi phục hồi sau chuỗi sự cố phức tạp, phải xác định đúng VersionId của nội dung sạch.

### 4.1. GET có và không có VersionId

- `GET bucket/key` lấy current version khi current là một object dữ liệu.
- Nếu current là **delete marker**, GET không có VersionId thường trả `404 Not Found`.
- `GET bucket/key?versionId=A` truy cập bản A nếu còn tồn tại và quyền cho phép, ngay cả khi current là delete marker.
- Xóa vĩnh viễn A bằng VersionId làm A không còn sẵn để GET/restore từ OSS Versioning.

Với ứng dụng dùng object URL công khai, CDN hoặc cache HTTP, khôi phục object current không bảo đảm mọi client thấy nội dung mới ngay lập tức: còn phải xem cache CDN/browser, cache headers và invalidation theo kiến trúc.

## 5. Bật versioning bằng OSS Console

### 5.1. Tạo bucket mới

1. Đăng nhập **Alibaba Cloud OSS Console** và chọn đúng Region.
2. Chọn **Buckets → Create Bucket**.
3. Cấu hình tên bucket, storage class, ACL (thường chọn **Private**), encryption và các kiểm soát bảo mật cần thiết.
4. Bật công tắc **Versioning** ngay lúc tạo bucket.
5. Xác nhận các thiết lập, tạo bucket rồi kiểm tra trạng thái Enabled.

### 5.2. Bật trên bucket hiện có

Theo OSS Console hiện hành:

1. Vào **Buckets**, chọn đúng bucket đang sử dụng.
2. Chọn **Content Security → Versioning** (tên menu có thể thay đổi theo phiên bản giao diện).
3. Chọn **Enable Now**, xác nhận.
4. Kiểm tra trạng thái Versioning đã là Enabled.
5. Từ **Object Management → Objects**, chọn **Show** ở mục **Previous Versions** để xem lịch sử.

**Quy trình change management:** trước khi bật Production, ghi người phê duyệt, tác động ứng dụng, bucket owner, lifecycle hiện có, ước tính storage tăng và yêu cầu restore. Versioning không miễn phí lưu lịch sử; bucket có rất nhiều lần cập nhật có thể tăng dữ liệu lưu trữ nhanh.

## 6. Bật và kiểm tra bằng ossutil

Alibaba Cloud cung cấp **ossutil**, công cụ CLI dành cho OSS. Các ví dụ sau dùng cú pháp `ossutil` có trong tài liệu mới; cần cài đúng phiên bản, cấu hình endpoint/Region và dùng RAM Role/STS hoặc cơ chế cấp credential được phê duyệt. **Không đưa AccessKey dài hạn vào source code hoặc chụp màn hình bài thực hành**.

Giả sử bucket lab là `orders-versioning-lab-example` (tên minh họa, phải thay bằng bucket riêng của bạn).

```bash
# Kiểm tra trạng thái versioning của bucket lab.
ossutil bucket-versioning --method get oss://orders-versioning-lab-example

# BẬT versioning: thao tác thay đổi cấu hình bucket, chỉ chạy khi được phép.
ossutil bucket-versioning --method put oss://orders-versioning-lab-example enabled

# Đọc lại trạng thái; mong đợi Enabled.
ossutil bucket-versioning --method get oss://orders-versioning-lab-example
```

Nếu nhận lỗi `AccessDenied`, xem quyền `oss:PutBucketVersioning` cho thay đổi và `oss:GetBucketVersioning` cho đọc; xác minh chính xác bucket owner, Region, endpoint và RAM policy. Lỗi có thể đến từ bucket policy hoặc cơ chế kiểm soát tổ chức bổ sung.

Lệnh chuyển sang Suspended (chỉ minh họa, **không dùng để chữa sự cố xóa object**):

```bash
ossutil bucket-versioning --method put oss://orders-versioning-lab-example suspended
```

Việc suspend không tạo lại các bản đã xóa vĩnh viễn và có thể làm yếu khả năng khôi phục cho lần ghi tiếp theo. Thực hành nên để Enabled trong khi kiểm thử.

## 7. Xem lịch sử VersionId và delete marker

Khi versioning bật, OSS Console có chế độ xem **Previous Versions**; một số phiên bản là dữ liệu thật, một số là delete marker. Cần nhìn đầy đủ danh sách, không chỉ object current.

### 7.1. Xem danh sách trong Console

1. Mở **OSS → Buckets → bucket cần kiểm tra**.
2. Chọn **Object Management → Objects**.
3. Chọn **Show** bên cạnh **Previous Versions**.
4. Tìm đúng object key, đọc VersionId, Last Modified, IsLatest, Size, Storage Class và Delete Marker.
5. Trước khi restore, **tải riêng version cần dùng và kiểm tra nội dung**. Đừng chỉ dựa vào timestamp: một version mới hơn vẫn có thể sai.

### 7.2. Liệt kê bằng ossutil/OpenAPI

```bash
# Liệt kê toàn bộ versions/delete markers trong bucket lab.
ossutil api list-object-versions --bucket orders-versioning-lab-example

# Chỉ kiểm tra prefix liên quan hóa đơn.
ossutil api list-object-versions \
  --bucket orders-versioning-lab-example \
  --prefix invoices/2026/order-1001.pdf \
  --output-format json
```

API `ListObjectVersions` có danh sách **`Versions`** và **`DeleteMarkers`**. Mỗi mục chứa `VersionId`, thông tin key, thời điểm và `IsLatest`. Khi `IsTruncated=true`, kết quả **chưa đầy đủ**: phải đọc các trang tiếp theo bằng `NextKeyMarker` và `NextVersionIdMarker`; không kết luận “phiên bản cũ đã mất” chỉ từ trang đầu.

Ví dụ kết quả **giả lập, rút gọn**:

```json
{
  "IsTruncated": false,
  "Versions": [
    {
      "Key": "invoices/2026/order-1001.pdf",
      "VersionId": "B",
      "IsLatest": false,
      "Size": 12530
    },
    {
      "Key": "invoices/2026/order-1001.pdf",
      "VersionId": "A",
      "IsLatest": false,
      "Size": 12480
    }
  ],
  "DeleteMarkers": [
    {
      "Key": "invoices/2026/order-1001.pdf",
      "VersionId": "M",
      "IsLatest": true
    }
  ]
}
```

**Lưu ý:** Các VersionId A/B/M là nhãn minh họa, không phải VersionId hợp lệ để gọi API. Object có thể có metadata và version cũ khác, vì vậy cần xác minh dựa trên kết quả thật.

## 8. Khôi phục object bị ghi đè

### 8.1. Kịch bản

Đúng 09:00, `reports/daily-2026-11-29.csv` chứa dữ liệu đã duyệt (VersionId A). Đến 10:00, một pipeline lỗi upload file rỗng lên cùng key (VersionId B). Người dùng GET không có VersionId sẽ nhận B; dữ liệu A chỉ còn trong lịch sử.

**Cách khôi phục ưu tiên:** tìm A, xem/tải A để đối chiếu, **copy A lên chính object key**. Khi versioning Enabled, thao tác này tạo **VersionId C mới** làm current; các bản A và B vẫn còn cho kiểm toán, miễn không bị lifecycle/xóa vĩnh viễn.

```text
Trước: [B current (sai)] → [A noncurrent (đúng)]
Copy A to same key
Sau:  [C current (nội dung đúng)] → [B noncurrent] → [A noncurrent]
```

Tại sao không xóa B để A tự trở lại? Xóa một version có thể là thao tác **vĩnh viễn**; nếu xóa nhầm A, không có cách undo bằng versioning. Copy giúp bảo toàn lịch sử tốt hơn và dễ audit.

### 8.2. Khôi phục bằng OSS Console

1. Xác nhận bucket ở trạng thái Enabled hoặc có bản lịch sử còn truy cập được.
2. Vào **Objects**, bật hiển thị **Previous Versions**.
3. Chọn đúng key, mở version A đã kiểm tra nội dung.
4. Chọn **Restore** ở phiên bản A; xác nhận tác động tới current version.
5. Kiểm tra sau thao tác: GET mặc định trả nội dung đúng; trong lịch sử có bản mới được tạo theo chế độ dịch vụ.
6. Lưu VersionId trước/sau, người thực hiện, kết quả checksum/đối soát nghiệp vụ và request ID cho nhật ký sự cố.

Tài liệu OSS mô tả Restore qua Console như việc khôi phục một bản lịch sử thành bản hiện tại. Đây **khác** thao tác “Restore” dùng để chuẩn bị đọc object thuộc **Archive/Cold Archive/Deep Cold Archive**: Archive Restore thay đổi khả năng truy xuất storage class, không tự chọn phiên bản lịch sử làm current.

### 8.3. Khôi phục bằng `ossutil revert`

Trong phiên bản `ossutil` mới, lệnh `revert` hỗ trợ chọn VersionId hoặc thời điểm phù hợp:

```bash
# Chỉ dùng với object lab sau khi đã xác minh VersionId mong muốn.
# Khôi phục version cũ bằng VersionId thực tế (thay PLACEHOLDER).
ossutil revert \
  oss://orders-versioning-lab-example/reports/daily-2026-11-29.csv \
  ACTUAL_VERSION_ID

# Khôi phục về phiên bản trước gần nhất theo cú pháp ossutil.
ossutil revert \
  oss://orders-versioning-lab-example/reports/daily-2026-11-29.csv \
  HEAD~0
```

`HEAD~0` phù hợp thao tác quay về bản gần trước nhất **theo quy tắc `revert`**, nhưng không chắc là bản nội dung đúng khi có nhiều lần ghi sai hoặc nhiều marker. Trong sự cố thật, ưu tiên chọn **VersionId đã được xác minh** thay vì khôi phục theo vị trí tương đối. Lệnh `revert` có thể dùng cách xóa marker hiện hành hoặc copy bản cũ tùy trạng thái; trước thao tác phải hiểu ảnh hưởng chính xác bằng tài liệu phiên bản đang sử dụng.

### 8.4. Khôi phục qua API/SDK

Quy trình có thể triển khai trong một công cụ nội bộ:

1. `ListObjectVersions` với key cần phục hồi, xử lý pagination.
2. `GetObject` với `versionId=A` hoặc đọc metadata và tải bản A để xác minh.
3. `CopyObject` từ **đúng key và versionId=A** đến cùng bucket/key.
4. Kiểm tra `x-oss-version-id` của bản copy mới và nội dung current.
5. Ghi nhật ký audit gồm key, source VersionId, result VersionId, checksum và người phê duyệt.

Ví dụ **pseudocode**, không phải SDK chạy trực tiếp:

```text
restoreOverwritten(bucket, key, trustedVersionId):
    verifyOperatorApproval(bucket, key, trustedVersionId)
    old = getObject(bucket, key, versionId=trustedVersionId)
    verifyBusinessContentAndMetadata(old)
    result = copyObject(
        sourceBucket=bucket,
        sourceKey=key,
        sourceVersionId=trustedVersionId,
        destinationBucket=bucket,
        destinationKey=key
    )
    verifyCurrentObject(bucket, key, expectedContent=old)
    audit(sourceVersion=trustedVersionId, newVersion=result.versionId)
```

Quyền API và metadata cần thiết phụ thuộc SDK, encryption/KMS, size, storage class và chính sách bucket. Không copy version thuộc cold storage chưa sẵn đọc hoặc source bị cấm mà mặc định thao tác sẽ thành công.

## 9. Khôi phục object bị xóa

### 9.1. Xóa không kèm VersionId: tạo delete marker

Ví dụ một nhân viên thực hiện `DELETE invoices/2026/order-1001.pdf` trong bucket Enabled. OSS tạo **delete marker M** thành current version. File dường như biến mất trong danh sách current và GET trả `404`, nhưng A/B vẫn có thể nằm trong lịch sử.

Hai phương án:

| Phương án | Tác động | Nên dùng khi |
| --- | --- | --- |
| **Copy bản dữ liệu được xác minh** thành current version mới | Tạo bản mới C, không cần xóa marker M | Muốn phục hồi an toàn, có lịch sử audit, hoặc bản mới nhất trước xóa không đúng |
| **Xóa đích danh delete marker M** | M bị xóa vĩnh viễn; version dữ liệu gần nhất bên dưới trở thành current | Chỉ khi đã xác minh version hiện ra là nội dung mong muốn và có quyền phù hợp |

**Xóa marker và xóa object version là hai thao tác có cùng kiểu chỉ định VersionId nhưng hậu quả khác nhau.** Chọn nhầm VersionId của dữ liệu có thể xóa mất bản cần khôi phục. Trước khi xóa marker, phải xác nhận nó thực sự là `DeleteMarker=true` và `IsLatest=true`.

### 9.2. Khôi phục qua Console

Vào **Object Management → Objects → Show Previous Versions**, chọn version dữ liệu cần giữ và bấm **Restore**. Không chọn chức năng **Permanently Delete** chỉ vì muốn “bỏ trạng thái đã xóa”. Nếu chọn cách xóa marker, chọn đúng hàng **delete marker**, kiểm tra VersionId, ghi nhật ký và hiểu đây là thao tác không có undo cho chính marker.

### 9.3. Khôi phục bằng ossutil

```bash
# Chỉ object lab. Sau khi biết current là delete marker và bản ngay dưới là bản sạch:
ossutil revert \
  oss://orders-versioning-lab-example/invoices/2026/order-1001.pdf \
  HEAD~0

# Hoặc restore đích danh bản dữ liệu A đã kiểm chứng:
ossutil revert \
  oss://orders-versioning-lab-example/invoices/2026/order-1001.pdf \
  ACTUAL_VERSION_ID
```

Với `HEAD~0`, nếu current là delete marker, tài liệu `revert` mô tả có thể xóa marker để làm bản dữ liệu trước hiện lại. Đây là **một thay đổi ở lịch sử**, không giống cách copy bảo toàn mọi version. Với dữ liệu quan trọng, cân nhắc Console Restore hoặc CopyObject bằng source VersionId đã phê duyệt.

### 9.4. Không phải 404 nào cũng do delete marker

Trước khi khôi phục, phân biệt:

- Key gõ sai hoặc tiền tố khác (`invoices/a.pdf` và `Invoices/a.pdf` là hai key).
- Bucket/Region/endpoint không đúng.
- Không có quyền `GetObject` hoặc bucket policy chặn; lỗi có thể xuất hiện như 403.
- Current version là delete marker (404), nhưng historical version tồn tại.
- Object trước đó đã bị xóa **vĩnh viễn** hoặc chưa từng tồn tại trong bucket.
- CDN/browser cache vẫn giữ 404 dù OSS origin đã phục hồi.

Vì vậy cần đối chiếu `ListObjectVersions`, đúng bucket/key và nguồn request thật trước khi kết luận không thể khôi phục.

## 10. Cảnh báo: xóa phiên bản vĩnh viễn và tác động của Suspended

### 10.1. DELETE có VersionId

Trong bucket Enabled/Suspended, lệnh xóa **chỉ định VersionId** có thể xóa vĩnh viễn đúng version đó. Nếu xóa bản duy nhất còn chứa dữ liệu hợp lệ, Versioning không cung cấp phép thuật để tái tạo nội dung đã mất.

| Lệnh logic | Hành vi trong bucket Enabled |
| --- | --- |
| `DELETE /key` | Sinh delete marker mới, thường vẫn khôi phục được bản cũ |
| `DELETE /key?versionId=M` với M là delete marker | Xóa marker M; bản trước có thể hiện lại |
| `DELETE /key?versionId=A` với A là dữ liệu | Xóa **vĩnh viễn** dữ liệu phiên bản A |
| Lifecycle `NoncurrentVersionExpiration` | Xóa **vĩnh viễn** các version cũ khi đến hạn |

**Nguyên tắc vận hành:** account/role ứng dụng thường chỉ cần quyền PUT/GET và đôi khi DeleteObject không chỉ định version; không tự cấp `oss:DeleteObjectVersion` hoặc quyền sửa lifecycle cho mọi worker.

### 10.2. Trạng thái Suspended có null version

Khi Suspended, PUT mới có thể tạo một phiên bản `null` và thay thế `null` version trước. DELETE không kèm VersionId có thể tạo `null` delete marker, thay `null` marker/version theo quy tắc dịch vụ. Các historical versions có ID riêng vẫn tồn tại, nhưng dữ liệu bị ghi đè trong giai đoạn suspended với cùng `null` version có thể không còn lịch sử phục hồi.

**Không dùng Suspended như biện pháp tiết kiệm chi phí duy nhất** mà không hiểu rủi ro. Nếu cần giảm phí, trước tiên phân loại retention, data growth và lifecycle của noncurrent versions, sau đó quyết định chính sách có cân bằng với mục tiêu RPO không.

### 10.3. Versioning không tự bảo vệ khỏi mọi cuộc tấn công

Một người dùng hoặc mã độc có quyền xóa vĩnh viễn version, chỉnh lifecycle hoặc xóa toàn bộ bucket vẫn có thể phá hủy lịch sử. Để chống ransomware và thao tác đặc quyền sai, cần phân quyền tách biệt, audit, chính sách backup độc lập và, khi yêu cầu tuân thủ, đánh giá các tính năng WORM/retention phù hợp của OSS theo điều kiện sử dụng.

## 11. Versioning kết hợp lifecycle để kiểm soát dung lượng

Versioning hữu ích nhưng làm tăng số bản dữ liệu tồn tại. Ví dụ một file 100 MiB được upload lại mỗi ngày 30 ngày có thể tạo xấp xỉ **3.000 MiB dữ liệu phiên bản**, trước khi tính compression, storage class, dữ liệu khác hoặc chính sách xóa. Chi phí versioning **tự thân** không có phí bật; phí nằm ở storage của từng version, requests, retrieval và network.

### 11.1. Current-version expiration khác noncurrent expiration

| Lifecycle action | Trong bucket Enabled | Rủi ro |
| --- | --- | --- |
| `Expiration` của current version | Thường tạo delete marker, bản dữ liệu trước thành noncurrent | URL hiện tại trả 404 dù dữ liệu vẫn còn |
| `NoncurrentVersionExpiration` | Xóa vĩnh viễn bản lịch sử đến hạn | Không thể restore các bản bị xóa |
| Chuyển storage class của version | Di chuyển sang lớp lưu trữ chi phí thấp hơn theo chính sách | Retrieval latency/fee, thao tác phục hồi có thể cần chuẩn bị dữ liệu |
| Expired delete marker cleanup | Dọn marker đủ điều kiện theo quy tắc dịch vụ | Phải hiểu hành vi khi còn nhiều phiên bản dữ liệu |
| Abort incomplete multipart uploads | Dọn các part upload chưa hoàn tất | Tiết kiệm chi phí nhưng không phải khôi phục object |

### 11.2. Ví dụ chính sách lưu phiên bản theo mục đích

| Dữ liệu | Mục tiêu giữ lịch sử minh họa | Lưu ý |
| --- | --- | --- |
| `invoices/` | Giữ lâu theo yêu cầu kế toán/pháp lý, có backup độc lập | Kiểm tra retention và rủi ro xóa vĩnh viễn |
| `reports/daily/` | Giữ noncurrent 90 ngày nếu nghiệp vụ cho phép | Sau 90 ngày có thể mất khả năng khôi phục bản cũ |
| `tmp/` | Giữ ngắn, cleanup sớm | Không lưu dữ liệu duy nhất cần phục hồi tại đây |
| `build-artifacts/` | Giữ một số phiên bản phát hành và checksum | Xem nhu cầu rollback/audit |

Đây chỉ là **đề xuất thiết kế**, không phải lifecycle rule được bật mặc định. Không áp chính sách 90 ngày cho hóa đơn chỉ vì báo cáo tạm cũng sử dụng 90 ngày. Người sở hữu dữ liệu phải phê duyệt retention, tính bất biến và rủi ro phục hồi.

### 11.3. Cạm bẫy phổ biến

Lifecycle hiện có trước khi bật versioning có thể tiếp tục tác động đến object. Khi bật versioning trên bucket Production, cần rà **mọi rule**: expiry current, expiry noncurrent, transitions, marker cleanup, incomplete multipart. Một rule noncurrent quá ngắn có thể xóa đúng bản cần cho rollback sau khi hệ thống lỗi.

**Không xem delete marker là “thùng rác” có bảo đảm giữ 30 ngày**. OSS versioning không có recycle bin mặc định; thời gian tồn tại của dữ liệu lịch sử phụ thuộc thao tác xóa có version và chính sách lifecycle đang áp dụng.

## 12. Backup, replication, ZRS và Versioning có vai trò khác nhau

| Cơ chế | Bảo vệ được gì? | Không tự bảo vệ được gì? |
| --- | --- | --- |
| OSS Versioning | Lịch sử từng object key khi ghi đè/xóa thông thường | Xóa version vĩnh viễn, lỗi app nhiều bước, mất tài khoản quản trị |
| OSS LRS/ZRS | Mức dư thừa hạ tầng lưu trữ theo storage class/Region hỗ trợ | Lỗi logic ghi nội dung sai hay xóa do người dùng |
| Cross-region replication (CRR) | Sao chép dữ liệu giữa các bucket/Region theo cấu hình | Không mặc định là bản backup bất biến độc lập; còn quy tắc đồng bộ xóa/version |
| Backup độc lập | Bản khôi phục tách khỏi đường thao tác chính, có lịch và retention | Cần kiểm thử restore; có thể trễ so với dữ liệu mới nhất |
| WORM/retention | Ngăn sửa/xóa trong thời hạn được bảo vệ theo chế độ hỗ trợ | Không thay validation nội dung trước khi ghi hoặc backup toàn hệ thống |
| Ứng dụng có audit/version nghiệp vụ | Giải thích bản nội dung nào là đúng và ai duyệt | Không thay storage durability/backup |

**RPO/RTO** cần được định nghĩa rõ. Versioning có thể hỗ trợ khôi phục vài object trong thời gian ngắn, nhưng nếu người dùng xóa hàng triệu file, việc xác định đúng phiên bản, copy phục hồi, cập nhật metadata và invalidate CDN có thể kéo dài; phải diễn tập tình huống quy mô lớn.

Với bucket dữ liệu quan trọng, cân nhắc thêm một bản backup được quản lý bằng **tài khoản hoặc quyền riêng** và chính sách lưu giữ không cho ứng dụng Production chỉnh sửa. Bản sao CRR không tự trở thành backup khi quyền xóa của tài khoản nguồn cũng có thể tác động đến dữ liệu đích theo chính sách đồng bộ.

## 13. RAM Policy: tách quyền ghi/xóa thông thường và xóa version

### 13.1. Các quyền có thể cần

| Tác vụ | Quyền liên quan | Nguyên tắc |
| --- | --- | --- |
| Xem trạng thái bucket versioning | `oss:GetBucketVersioning` | Read-only cho auditor/operator |
| Bật/tạm dừng versioning | `oss:PutBucketVersioning` | Chỉ Platform/Security được phê duyệt |
| Xem danh sách các phiên bản | `oss:ListObjectVersions` | Dành cho restore operator |
| Đọc bản hiện hành | `oss:GetObject` | Theo bucket/key/prefix cần thiết |
| Đọc bản lịch sử | `oss:GetObjectVersion` theo API/policy tương ứng | Chỉ cho đối tượng cần truy xuất lịch sử |
| Ghi/copy bản phục hồi | `oss:PutObject` và quyền đọc source version | Có kiểm tra dữ liệu và audit |
| Xóa object thông thường | `oss:DeleteObject` | Chỉ khi nghiệp vụ cần |
| Xóa một version cụ thể | `oss:DeleteObjectVersion` | Hạn chế nghiêm ngặt, có phê duyệt |
| Đổi lifecycle | Quyền OSS lifecycle tương ứng | Tách khỏi vai trò ứng dụng |

Tên action chính xác phụ thuộc thao tác OSS API/SDK và ngữ cảnh; khi viết chính sách thật, kiểm tra bảng quyền RAM của API tương ứng và bucket policy đang áp dụng. Một thao tác như `ossutil revert` có thể cần phối hợp các quyền đọc/version/copy/delete theo phương thức thực hiện.

### 13.2. Mô hình quyền đề xuất

- **Application writer:** ghi file và đọc file đúng prefix; không có quyền cấu hình versioning/lifecycle hoặc xóa version lịch sử.
- **Restore operator:** xem danh sách version, tải bản cũ, copy thành current; thao tác xóa marker riêng cần quyền được cấp theo sự cố.
- **Security auditor:** xem sự kiện, log và versioning configuration, không tự sửa dữ liệu.
- **Storage administrator:** thay đổi versioning/lifecycle, nhưng theo quy trình phê duyệt và audit.
- **Backup operator:** dùng tài khoản/quyền tách biệt để giữ bản backup ngoài phạm vi quyền ứng dụng.

Đặt bucket ACL **Private**, áp dụng nguyên tắc least privilege với **RAM Roles/STS** thay vì lưu AccessKey trong ECS image hoặc container. Kiểm soát người có thể thay đổi bucket policy và KMS key, vì quyền decrypt cũng ảnh hưởng khả năng phục hồi object mã hóa.

### 13.3. Nhật ký và cảnh báo

Ghi lại các thao tác `PutBucketVersioning`, `PutObject`, `DeleteObject`, `DeleteObjectVersion`, `PutBucketLifecycle` theo khả năng của ActionTrail/OSS logging/SLS, đồng thời ghi source principal, request ID, bucket/key/version, thời gian, kết quả. Với sự cố lớn, cảnh báo khi đột ngột xuất hiện nhiều delete marker, nhiều lần thay policy hoặc tăng noncurrent storage bất thường.

Đừng để log quan trọng chỉ nằm trong bucket có cùng quyền xóa với ứng dụng bị lỗi; cần lưu log ở nơi có retention và quyền độc lập.

## 14. Khôi phục đúng về mặt nghiệp vụ, không chỉ đúng bytes

Khôi phục nội dung object chưa chắc khôi phục được ứng dụng:

- **RDS metadata:** database có thể lưu object key, ETag, checksum, MIME type và trạng thái phát hành. Khi khôi phục file phải xác minh bản ghi DB còn trỏ đúng file.
- **Object metadata:** `Content-Type`, `Cache-Control`, tags và encryption có thể ảnh hưởng cách client nhận nội dung; xem việc CopyObject có bảo toàn hay thay metadata theo tham số request.
- **Checksum:** không mặc định ETag là MD5 của toàn object, đặc biệt với multipart upload hoặc những cơ chế encryption. Dùng checksum đáng tin cậy của ứng dụng/OSS khi hỗ trợ.
- **Cache:** CDN/browser có thể cache bản sai hoặc 404; cần kiểm tra invalidation/TTL theo kiến trúc.
- **Quyền truy cập:** phiên bản được khôi phục vẫn cần ACL/bucket policy đúng; không đổi sang public-read để “chữa” lỗi 403.
- **Sự kiện:** ObjectCreated/Deleted event hoặc trigger serverless có thể được phát sinh khi copy/restore theo khả năng dịch vụ; tránh tự tạo vòng lặp xử lý file.

**Ví dụ Orders:** Nếu invoice PDF bị ghi đè, đội hỗ trợ cần xác nhận đúng `orderId`, version nghiệp vụ, chữ ký/tổng tiền và kết quả tải của khách. Một PDF bất kỳ được chọn chỉ vì “có timestamp gần nhất” có thể dẫn đến sai hóa đơn.

## 15. Runbook xử lý sự cố ghi đè/xóa

### Giai đoạn A — Nhận diện và khoanh vùng

1. Ghi bucket, Region, object key/prefix và thời điểm bắt đầu sự cố.
2. Xác định triệu chứng: nội dung sai, 404, 403 hay file chưa xuất hiện.
3. Nếu đang có pipeline lỗi, **dừng nguồn ghi/xóa sai** hoặc thu hồi quyền tác nhân gây sự cố theo quy trình incident; tránh đối tượng tiếp tục ghi đè ngay sau restore.
4. Kiểm tra bucket versioning status và lifecycle, không tự thay đổi cấu hình khi chưa ghi nhận hiện trạng.
5. Chỉ định người xử lý, người duyệt và phạm vi tác động; backup danh sách VersionId trước khi thực hiện.

### Giai đoạn B — Tìm bản dữ liệu đúng

1. Liệt kê `Versions` và `DeleteMarkers` cho key/prefix, xử lý pagination.
2. Tải riêng một số version ứng viên, đối chiếu checksum/nội dung với hệ thống nghiệp vụ.
3. Kiểm tra phiên bản có bị archive/cold storage hoặc quyền KMS hạn chế không.
4. Chốt **VersionId cần khôi phục**, không dùng giả định “bản mới thứ hai luôn đúng”.

### Giai đoạn C — Phục hồi

1. Ưu tiên **Console Restore/CopyObject bản sạch thành current mới** cho một object.
2. Nếu chỉ có delete marker và bản dưới là bản sạch, có thể xóa **đúng marker** theo phê duyệt, nhưng sao lưu danh sách VersionId và hiểu rủi ro.
3. Khôi phục nhiều object theo batch cần dry-run trên danh sách key, giới hạn prefix, quota và rate để tránh phục hồi nhầm phạm vi.
4. Lưu source VersionId và new VersionId hoặc marker được xóa vào incident log.

### Giai đoạn D — Kiểm chứng

1. GET key không VersionId và kiểm tra nội dung/metadata đúng.
2. GET có VersionId cũ vẫn truy cập được nếu chọn phương án copy bảo toàn lịch sử.
3. Xác minh RDS metadata, API Orders, CDN và tải file qua đường đi của người dùng.
4. Kiểm tra access log, cảnh báo, chi phí dữ liệu phục hồi và phần phiên bản còn tồn tại.

### Giai đoạn E — Ngăn tái diễn

Rà nguyên nhân gốc: pipeline nào ghi nhầm, role nào có quyền DeleteObjectVersion, lifecycle retention có quá ngắn, có thiếu backup hoặc alert hay không. Sửa theo thay đổi có phê duyệt; diễn tập lại trên bucket lab và cập nhật runbook.

## 16. Các lỗi và hiểu nhầm thường gặp

| Hiện tượng | Nguyên nhân cần kiểm tra | Hướng xử lý |
| --- | --- | --- |
| Không thấy file khi liệt kê current | Current là delete marker | Bật Previous Versions, xem DeleteMarkers |
| 404 sau khi restore | CDN cache 404, chọn sai bucket/key, current vẫn là marker | Truy vấn OSS origin, kiểm tra lịch sử và cache |
| Không có version cũ | Versioning trước đó Disabled, bucket Suspended tạo null overwrite, hoặc lifecycle/xóa version | Kiểm tra thời điểm bật/suspend, lịch sử backup |
| `AccessDenied` khi liệt kê version | Thiếu `oss:ListObjectVersions`, bucket policy hoặc điều kiện RAM | Kiểm tra role/STS và policy |
| Download current được, download version cũ bị từ chối | Thiếu quyền đọc version cụ thể/KMS | Đối chiếu quyền GetObjectVersion, KMS |
| `revert HEAD~0` đưa ra bản vẫn sai | Bản liền trước không phải bản nghiệp vụ đúng | Chọn VersionId đã kiểm chứng |
| Xóa marker xong vẫn thấy nội dung sai | Version dưới marker là bản bị ghi đè sai | Copy bản lịch sử đúng thành current |
| Không thể khôi phục sau thao tác DeleteObjectVersion | Version dữ liệu bị xóa vĩnh viễn | Xem backup/replica độc lập nếu có |
| Lịch sử phình dung lượng | Nhiều PUT/CopyObject, lifecycle thiếu noncurrent expiration | Đo storage theo version, retention có phê duyệt |
| S3/OSS SDK GET với versionId không ra object | Đường dẫn key/encoding, credential hoặc VersionId sai | Kiểm tra chính xác request, key case và response |
| Restore bản Archive/Cold Archive lỗi | Object version ở storage class cần chuẩn bị truy xuất | Kiểm tra storage-class restore workflow và phí |
| API khác vẫn thấy file sai | Cache ứng dụng, CDN, DB metadata hoặc async processing | Kiểm tra dữ liệu đầu-cuối, purge cache có kiểm soát |
| Bucket dùng OSS-HDFS và versioning | Hai tính năng không nên bật đồng thời | Theo hướng dẫn Alibaba Cloud, xử lý trạng thái và cleanup an toàn |

**Cẩn trọng với lệnh dạng `rm -r --all-versions`:** thao tác xóa recursive trên toàn prefix/bucket có thể loại bỏ cả current, historical versions và markers. Không đưa lệnh xóa hàng loạt vào script phục hồi chỉ để “dọn cho sạch”.

## 17. Bài thực hành: ghi đè, xóa, và khôi phục một object

### 17.1. Chuẩn bị môi trường

Sử dụng **một bucket OSS lab hoàn toàn riêng biệt**, không chứa dữ liệu thật, với tên và Region do người học chọn. Ghi lại ngân sách, người có quyền sử dụng, bucket ACL Private, lifecycle (nếu có) và phương án dọn tài nguyên. Không thử xóa version trong bucket Production.

Giả sử:

```text
Lab bucket: orders-versioning-lab-example
Object key: reports/lab-001/report.csv
Nội dung A: orderId,amount / o-1,100
Nội dung B: orderId,amount / o-1,999 (sai)
Mục tiêu: khôi phục nội dung A sau ghi đè B và sau DELETE
```

### 17.2. Thực hành từng bước

1. **Đọc trạng thái bucket:** dùng Console hoặc `ossutil bucket-versioning --method get`.
2. **Bật versioning:** chọn Enabled; ghi thời điểm và quyền người thực hiện.
3. **Upload A:** tạo `report-a.csv` ở máy lab, upload đến `reports/lab-001/report.csv`.
4. **Ghi đè B:** upload `report-b.csv` đến **cùng key**; ghi hai VersionId từ Console/ListObjectVersions.
5. **Quan sát:** GET không VersionId trả B, GET với VersionId A trả A.
6. **Khôi phục A:** dùng Console Restore hoặc `ossutil revert` với VersionId A; xác nhận có current version mới chứa A.
7. **Xóa không kèm VersionId:** xóa duy nhất key lab này; xác minh GET mặc định trả 404 và xuất hiện delete marker.
8. **Khôi phục sau xóa:** chọn phiên bản dữ liệu sạch bằng Console Restore; hoặc nếu thực hành marker, chỉ xóa **đúng marker hiện hành** sau khi kiểm tra nội dung bản dưới.
9. **Kiểm tra chi phí/lifecycle:** đo số version và storage, thử cấu hình retention ở **lab** theo quy trình có phê duyệt (không xóa bản đang cần).
10. **Kết thúc:** xuất log kiểm thử, giữ hoặc xóa bucket lab theo chính sách; khi dọn bucket versioned, kiểm tra còn current/noncurrent versions và markers trước khi kết luận đã hết phí.

Ví dụ thao tác bằng ossutil, dùng file có sẵn trong thư mục thực hành:

```bash
# Trước khi chạy: đã tạo hai file local report-a.csv và report-b.csv.
# Bucket ở đây là placeholder. KHÔNG dùng bucket Production.
ossutil bucket-versioning --method get oss://orders-versioning-lab-example

# Khi đã được cấp phép và bucket chỉ là lab:
ossutil bucket-versioning --method put oss://orders-versioning-lab-example enabled

# Upload hai lần cùng object key, tạo lịch sử.
ossutil cp ./report-a.csv oss://orders-versioning-lab-example/reports/lab-001/report.csv
ossutil cp ./report-b.csv oss://orders-versioning-lab-example/reports/lab-001/report.csv

# Liệt kê các version của object.
ossutil api list-object-versions \
  --bucket orders-versioning-lab-example \
  --prefix reports/lab-001/report.csv

# Tải phiên bản A để kiểm tra, thay ACTUAL_VERSION_ID_A bằng ID thật.
ossutil cp \
  oss://orders-versioning-lab-example/reports/lab-001/report.csv \
  ./recovered-a.csv \
  --version-id ACTUAL_VERSION_ID_A

# Khôi phục A thành current theo VersionId cụ thể:
ossutil revert \
  oss://orders-versioning-lab-example/reports/lab-001/report.csv \
  ACTUAL_VERSION_ID_A

# KIỂM TRA lại thay vì xóa hàng loạt:
ossutil api list-object-versions \
  --bucket orders-versioning-lab-example \
  --prefix reports/lab-001/report.csv
```

Phần DELETE để tạo delete marker **thực hiện ở Console trong bucket lab**, chọn một object key duy nhất và không chọn Permanent Delete. Nếu dùng CLI, phải phân biệt chính xác lệnh xóa key mặc định với lệnh xóa phiên bản và không dùng cờ recursive/all-versions.

### 17.3. Ma trận kiểm thử

| Test | Kịch bản | Điều kiện đạt |
| --- | --- | --- |
| T01 | Bucket sau khi bật | Versioning Enabled, có bằng chứng trạng thái |
| T02 | Upload nội dung A | GET current trả A, có VersionId A |
| T03 | Upload B cùng key | GET current trả B, A còn ở lịch sử |
| T04 | GET kèm VersionId A | Trả A nguyên vẹn, quyền đúng |
| T05 | Copy/Restore A thành current | GET mặc định trả A, có phiên bản phục hồi mới |
| T06 | DELETE không kèm VersionId | Current trở thành delete marker, GET mặc định 404 |
| T07 | GET phiên bản cũ sau DELETE | Vẫn tải được bản dữ liệu nếu còn và được cấp quyền |
| T08 | Khôi phục sau delete marker | GET current trả nội dung sạch |
| T09 | Role ứng dụng thử DeleteObjectVersion | Bị từ chối theo policy |
| T10 | Kiểm tra billing/lifecycle | Thống kê current và noncurrent storage; retention được mô tả |
| T11 | Lỗi CDN hoặc DB metadata giả lập | Xác định phân biệt OSS đã đúng và cache/DB chưa cập nhật |

**Đầu ra:** sơ đồ phiên bản A/B/M/C, phiên bản ID thật, nhật ký các lệnh, file A/B kiểm thử, bảng kết quả T01–T11, runbook phục hồi, ma trận RAM và đánh giá chi phí. Nếu chỉ làm thiết kế, ghi rõ kết quả dự kiến; không mô tả thử nghiệm giả lập như đã chạy với OSS.

## 18. Kiểm soát chi phí và vận hành dài hạn

Chi phí không chỉ là dung lượng object current:

| Nhóm chi phí | Nguyên nhân | Biện pháp |
| --- | --- | --- |
| Storage current + noncurrent | Mỗi lần PUT/CopyObject giữ nhiều nội dung | Dự báo tốc độ version growth, retention theo prefix |
| Storage class | Historical version chuyển IA/Archive/Cold Archive | Tính phí truy xuất, minimum storage duration |
| Requests | Liệt kê, GET historical, CopyObject, xóa marker | Giám sát batch operations và API volume |
| Internet/replication traffic | Tải file về client hoặc sao chép qua Region | Dùng đúng endpoint, kiểm tra giá data transfer |
| Backup riêng | Lưu bản độc lập và kiểm thử restore | Lập budget theo RPO/RTO |
| Audit/monitoring | ActionTrail, OSS logging, SLS | Retention vừa đủ, hạn chế log nhạy cảm |
| Encryption/KMS | Khóa và API mã hóa theo hình thức sử dụng | Rà key lifecycle và quyền decrypt |

Ví dụ dự toán đơn giản: 10.000 file báo cáo, mỗi file trung bình 2 MiB, mỗi file thay đổi hai lần/tháng và mỗi lần upload lưu thêm một bản cùng kích thước. Sau một tháng, dung lượng nội dung lịch sử có thể tăng khoảng **39,1 GiB** (10.000 × 2 × 2 MiB), chưa tính current, nhiều tháng retention và overhead. Đây là số liệu ví dụ; phí thực phải dựa trên lớp lưu trữ, byte-hours, request/retrieval và biểu phí Region.

Đặt cảnh báo về tổng storage, noncurrent version count/bytes, thay đổi lifecycle và số lượng delete markers tăng bất thường. Định kỳ kiểm thử restore từ các version cũ **trước khi** chúng hết hạn lifecycle.

## 19. Checklist trước khi áp dụng Production

- [ ] Biết bucket nào, Region nào, object prefix nào cần bảo vệ và yêu cầu RPO/RTO.
- [ ] Đã phân biệt Versioning Enabled/Suspended/Disabled; không mong bản cũ tự xuất hiện sau khi bật muộn.
- [ ] Có versioning từ trước khi file quan trọng được tạo hoặc sửa, và có backup độc lập nếu cần.
- [ ] Ứng dụng không có quyền `oss:DeleteObjectVersion` trừ trường hợp được phê duyệt.
- [ ] Quyền sửa versioning/lifecycle được tách khỏi quyền ghi object và có audit.
- [ ] Có công cụ liệt kê `Versions`/`DeleteMarkers` và xử lý pagination.
- [ ] Có bước GET/tải bản lịch sử và kiểm chứng nội dung trước khi Restore.
- [ ] Ưu tiên copy historical version thành current mới; chỉ xóa marker đích danh khi đã xác minh.
- [ ] Hiểu sự khác nhau giữa xóa key thông thường và xóa một VersionId vĩnh viễn.
- [ ] Lifecycle không xóa noncurrent version trước hạn phục hồi cần thiết.
- [ ] Có phương án cho dữ liệu Archive/Cold Archive và quyền KMS khi restore.
- [ ] Đã kiểm thử tương tác với CDN, cache, RDS metadata và event/trigger.
- [ ] Đã lập backup/replication/retention phù hợp, không chỉ dựa vào Versioning.
- [ ] Có giám sát noncurrent storage, request, data transfer và cảnh báo tăng phí.
- [ ] Runbook incident có người phê duyệt, phạm vi, log, test và rollback.

## 20. Tài liệu Alibaba Cloud tham khảo

Các tài liệu chính thức sau được dùng để đối chiếu hành vi tính năng; khả năng UI/API, quyền và biểu phí có thể thay đổi theo Region, loại bucket và thời điểm.

- [Enable versioning for data restoration and version control](https://www.alibabacloud.com/help/en/oss/user-guide/overview-78/) — trạng thái, tác động ghi đè/xóa, kích hoạt và chi phí.
- [Manage objects in a versioning-enabled bucket](https://www.alibabacloud.com/help/en/oss/user-guide/manage-objects-in-a-versioning-enabled-bucket) — xem, tải, xóa và khôi phục từng version.
- [Delete marker](https://www.alibabacloud.com/help/en/oss/user-guide/delete-marker) — 404 khi current là marker và cách xử lý marker.
- [Manage objects in a versioning-suspended bucket](https://www.alibabacloud.com/help/en/oss/user-guide/manage-objects-in-a-versioning-suspended-bucket) — null version và các hạn chế khi suspend.
- [ossutil: bucket-versioning](https://www.alibabacloud.com/help/en/oss/developer-reference/bucket-versioning) — bật, suspend, query bucket state.
- [ossutil: list-object-versions](https://www.alibabacloud.com/help/en/oss/developer-reference/list-object-versions) — liệt kê Versions/DeleteMarkers và pagination.
- [ossutil: revert](https://www.alibabacloud.com/help/en/oss/developer-reference/revert-recovery-version) — chọn VersionId, HEAD~n, NOW~time.
- [ossutil: cp download object](https://www.alibabacloud.com/help/en/oss/developer-reference/cp-download-file) — tải một bản với `--version-id`.
- [CopyObject API](https://www.alibabacloud.com/help/en/oss/developer-reference/copyobject) — copy bản lịch sử thành current version mới.
- [Versioning with lifecycle rules](https://www.alibabacloud.com/help/en/oss/user-guide/configure-lifecycle-rules-to-manage-object-versions) — current/noncurrent expiry, marker cleanup, retention.
- [OSS lifecycle configuration elements](https://www.alibabacloud.com/help/en/oss/user-guide/configuration-elements) — NoncurrentVersionExpiration, Expiration và markers.

**Ghi chú an toàn:** Tên bucket, thời gian, content, VersionId A/B/C/M và lệnh của bài này chỉ để minh họa. Mọi thao tác tạo, xóa hoặc khôi phục phải chạy trên bucket lab hoặc trong đợt Production đã được phê duyệt, với bucket/key/VersionId được xác minh. Đánh dấu `status: WRITTEN` chỉ xác nhận bài Markdown đã được ghi đầy đủ theo quy trình STEP 4, không thay thế vòng Content QA chuyên môn hoặc diễn tập phục hồi thực tế.
