# Tạo pipeline xử lý tệp bằng OSS, EventBridge và Function Compute

> **Chương:** Dự án thực hành tổng hợp  
> **Module:** CLOUD_PROVIDERS_ALIBABA  
> **Mục tiêu:** Xây dựng một pipeline hướng sự kiện trên Alibaba Cloud: khi tệp CSV được tải lên Object Storage Service (OSS), EventBridge lọc và chuyển sự kiện tới Function Compute (FC); function kiểm tra, xử lý và ghi kết quả trở lại OSS. Dự án tích hợp phân quyền RAM, tính nhất quán, retry/DLQ, giám sát, bảo mật, CI/CD và kiểm soát chi phí.
>
> **Phạm vi thực hành:** Chỉ dùng bucket, tài khoản và dữ liệu **lab** được cấp quyền. Các tên miền, ARN, bucket, function, account và region trong tài liệu là ví dụ; thay bằng thông tin thực tế từ console khi triển khai. Không upload dữ liệu khách hàng, mật khẩu hoặc tệp độc hại để thử nghiệm.

## 1. Bài toán thực tế và sản phẩm đầu ra

Một hệ thống bán hàng có ứng dụng Java/Spring Boot nhận hàng trăm tệp CSV theo ngày: báo cáo đơn hàng từ cửa hàng, tệp tổng hợp doanh thu hoặc bảng phân loại sản phẩm. Nếu API phải đợi kiểm tra và tính tổng toàn bộ tệp ngay trong request upload, thời gian phản hồi tăng; khi upload nhiều tệp cùng lúc, server có nguy cơ quá tải.

Thay vì để ứng dụng Java kiểm tra bucket liên tục, ta muốn:

1. Người dùng hợp lệ tải tệp lên vùng **incoming/** của OSS.
2. OSS phát sinh sự kiện khi object đã được tạo thành công.
3. **EventBridge** tiếp nhận, lọc các sự kiện upload CSV đúng bucket/prefix.
4. **Function Compute** được kích hoạt theo sự kiện; không cần duy trì ECS chạy 24/7.
5. Function kiểm tra dữ liệu, tổng hợp số bản ghi và số tiền theo category.
6. Kết quả được ghi thành JSON ở **processed/**.
7. Nếu xử lý thất bại, logs/metrics và cơ chế retry/DLQ cung cấp đường điều tra, khôi phục.
8. Người vận hành có thể xem kết quả, thời gian xử lý, lỗi, chi phí và trạng thái bài lab.

Đây là **capstone** nên yêu cầu không dừng ở “upload thì function chạy”. Học viên phải chứng minh pipeline hoạt động đúng, chịu được sự kiện gửi lại, không bị vòng lặp tự kích hoạt và có quy trình xử lý lỗi.

### 1.1. Tiêu chí thành công

| Kết quả | Cách xác minh |
|---|---|
| Upload CSV hợp lệ vào incoming/ | Một CloudEvent được ghi nhận bởi EventBridge/FC |
| Bộ lọc đúng | File ngoài prefix hoặc ngoài loại sự kiện không tạo kết quả |
| Function xử lý chính xác | JSON tổng hợp có row count và totals đúng |
| Không lặp vô hạn | Object ở processed/ không kích hoạt lại cùng rule |
| Xử lý sự kiện lặp | Kết quả cuối giống nhau, không nhân đôi tác động nghiệp vụ |
| Tệp lỗi được kiểm soát | Có log, trạng thái failure và đường xử lý lại/DLQ |
| Phân quyền tối thiểu | FC chỉ có quyền đọc input và ghi output cần thiết |
| Sự cố được quan sát | Có request ID, event ID, source key, latency, lỗi |
| Chi phí có thể giải thích | Theo dõi OSS requests/storage, EventBridge, FC và logs |
| Có phương án dọn lab | Hủy rule/trigger, xóa dữ liệu lab đúng quy trình |

## 2. Kiến trúc tham chiếu

~~~mermaid
flowchart LR
    USER["Uploader / Spring Boot API"] -->|"PUT qua SDK hoặc signed URL"| IN[("OSS bucket: incoming/")]
    IN -->|"ObjectCreated event"| EB["EventBridge default event bus"]
    EB -->|"Rule: bucket + incoming/ + .csv"| FC["Function Compute event function"]
    FC -->|"GetObject"| IN
    FC -->|"PutObject JSON"| OUT[("OSS bucket: processed/")]
    FC -->|"Execution logs"| SLS["Simple Log Service"]
    EB -. "Delivery failure" .-> DLQ["DLQ / retry path"]
    FC -. "Invocation / execution errors" .-> ALERT["Monitoring + alert"]
    OUT --> READ["Spring Boot / dashboard đọc kết quả"]
~~~

**Luồng dữ liệu** và **luồng sự kiện** là hai đường riêng:

- OSS giữ **nội dung tệp**. EventBridge không chuyển toàn bộ bytes của CSV cho function.
- EventBridge chuyển **metadata của sự kiện** như bucket, object key, event type, thời gian và event ID.
- Function dùng **OSS SDK** để tải nội dung tệp khi xử lý và lưu artifact kết quả.

Không đặt toàn bộ nội dung tệp vào một event để tiết kiệm bước GetObject: event bus không được thiết kế làm kho file, có giới hạn kích thước payload và cơ chế xử lý khác object storage.

### 2.1. Tên tài nguyên trong ví dụ

| Thành phần | Tên mô tả | Vai trò |
|---|---|---|
| Alibaba Cloud region | Singapore, nếu các tính năng cần dùng hỗ trợ | Tập trung tài nguyên lab |
| OSS bucket | capstone-file-lab-unique | Chứa input/output |
| Input prefix | incoming/ | Chỉ object CSV được phép kích hoạt |
| Output prefix | processed/v1/ | Kết quả JSON theo bản nội dung |
| Function | csv-summary-handler | Xử lý một hoặc nhiều CloudEvents |
| EventBridge rule/trigger | oss-csv-upload-event | Chỉ khớp upload .csv vào input |
| FC execution role | role-fc-oss-csv-lab | Đọc/ghi đúng phạm vi OSS |
| SLS log project | capstone-file-logs | Logs, điều tra và thống kê |
| DLQ | queue dành cho events lỗi | Điều tra và replay theo quy trình |

Bucket name phải **duy nhất** theo quy tắc OSS, không được dùng nguyên tên mẫu nếu đã tồn tại. Các dịch vụ có thể khác nhau về khả năng hỗ trợ theo region và edition; hãy xác nhận trong console trước khi tạo.

### 2.2. Cùng bucket hay tách hai bucket?

**Lab đơn giản:** một bucket, tách prefix incoming/ và processed/.

**Production cân nhắc:** hai buckets riêng để cô lập quyền, lifecycle và blast radius. Khi dùng cùng bucket, bắt buộc lọc input prefix; nếu rule nghe toàn bộ ObjectCreated thì mỗi PutObject ở processed/ lại kích hoạt function và có thể dẫn tới **infinite event loop** cùng chi phí tăng.

## 3. Kiến thức nền: OSS, EventBridge và Function Compute

### 3.1. Object Storage Service (OSS)

OSS là dịch vụ object storage. Một object có:

- Bucket, object key, size và metadata.
- ETag (không được mặc định coi luôn là MD5 của toàn tệp, nhất là multipart/encryption).
- Optional version ID nếu bật versioning.
- Access policy, encryption và storage class.

Ví dụ:

~~~text
oss://capstone-file-lab-unique/incoming/batch-2026-11-29.csv
oss://capstone-file-lab-unique/processed/v1/ab12.../cd34....json
~~~

Phân biệt **object key** với đường dẫn filesystem. OSS là namespace key phẳng có quy ước dấu gạch chéo làm prefix; không phải mọi prefix đều là thư mục thật.

### 3.2. EventBridge

EventBridge hoạt động như event hub: nhận sự kiện từ **Alibaba Cloud service event sources** và chọn **event rules** để gửi đến một hoặc nhiều targets. OSS hỗ trợ event types tạo, xóa, sao chép và các sự kiện khác; cần chọn đúng event type và điều kiện lọc.

Không mặc định mọi region đều phát sự kiện OSS tới EventBridge giống nhau. Tài liệu OSS events của EventBridge có danh sách region hỗ trợ; phải kiểm tra ở thời điểm triển khai.

Tài liệu: [OSS events trên EventBridge](https://www.alibabacloud.com/help/en/eventbridge/user-guide/oss-events).

### 3.3. Function Compute

Function Compute chạy handler theo event, tự quản lý runtime/scaling và tính phí theo tài nguyên/thời gian sử dụng với các thành phần tính phí tương ứng. Event function khác HTTP function: input là **payload sự kiện**, không phải HTTP request của người tải tệp.

FC execution role được dùng để truy cập OSS/Cloud services qua temporary credentials. **Không nhúng AccessKey của account vào code hoặc Docker image.**

Tài liệu: [Create an event-triggered function](https://www.alibabacloud.com/help/en/functioncompute/creating-an-event-function), [Python handlers](https://www.alibabacloud.com/help/en/functioncompute/event-handlers-1-1).

## 4. Native OSS trigger hay EventBridge-based OSS trigger?

Function Compute có hai cách thông dụng để xử lý sự kiện OSS.

| Lựa chọn | Hành vi | Khi nên dùng |
|---|---|---|
| Native OSS trigger | Tích hợp trực tiếp theo định dạng event OSS riêng | Use case đơn giản, ít điều kiện |
| **EventBridge-based OSS trigger** | OSS → EventBridge → FC, dùng CloudEvents, lọc prefix/suffix linh hoạt | Bài capstone và hệ thống cần event governance |
| Rule tạo trực tiếp ở EventBridge | Chọn service event source, pattern và FC target | Khi muốn quản lý routing tập trung qua EventBridge |

**Bài này chọn EventBridge-based OSS trigger**, không chọn native trigger. Điều này quan trọng vì **event payload khác nhau**: EventBridge có CloudEvents envelope chứa trường **source**, **type**, **id**, **time**, **data**; native OSS trigger có cấu trúc OSSEvents khác.

Theo tài liệu FC cập nhật 2026, EventBridge-based OSS trigger cho phép nhiều prefix/suffix và có giới hạn khác native trigger; sau khi tạo có thể mất khoảng 30 giây để trigger có hiệu lực. Không cần tự viết trình polling bucket. [Configure EventBridge OSS trigger](https://www.alibabacloud.com/help/en/functioncompute/configure-an-eventbridge-based-oss-trigger).

### 4.1. Tránh tạo hai đường trigger trùng nhau

Nếu vừa cấu hình một EventBridge OSS trigger trên FC Console, vừa tạo thêm rule tương đương trên EventBridge Console, **một upload có thể dẫn đến hai invocations độc lập**. Phải chọn một cách quản lý chính và kiểm danh sách rules/targets trước khi phát thử.

## 5. Thiết kế hợp đồng đầu vào và đầu ra

### 5.1. Contract CSV

Một file hợp lệ:

~~~csv
record_id,category,amount
r001,books,10.50
r002,books,2.25
r003,stationery,3.00
~~~

Quy tắc lab:

- Encoding UTF-8, có thể có UTF-8 BOM.
- Header bắt buộc: **record_id**, **category**, **amount**.
- record_id duy nhất trong một file, không chứa PII.
- category chỉ gồm chữ Latin, số, dấu gạch ngang hoặc gạch dưới, tối đa 32 ký tự.
- amount là số thập phân không âm, tối đa hai chữ số sau dấu phẩy thập phân và có hạn mức.
- File tối đa **2 MiB** và **10.000 dòng dữ liệu** trong demo.
- Không chấp nhận tệp rỗng hoặc chỉ chứa header, nếu contract yêu cầu dữ liệu.
- Tên file phải nằm trong **incoming/** và kết thúc bằng **.csv**.

**Đừng tin riêng phần mở rộng file** để đánh giá an toàn. Function phải kiểm schema/encoding/nội dung và giới hạn kích thước.

### 5.2. Contract JSON đầu ra

Một kết quả mong muốn:

~~~json
{
  "schemaVersion": "v1",
  "sourceBucket": "capstone-file-lab-unique",
  "sourceKey": "incoming/batch-2026-11-29.csv",
  "sourceSha256": "sha256-of-content",
  "rowCount": 3,
  "totalAmount": "15.75",
  "byCategory": {
    "books": {
      "rowCount": 2,
      "totalAmount": "12.75"
    },
    "stationery": {
      "rowCount": 1,
      "totalAmount": "3.00"
    }
  }
}
~~~

**sourceSha256 là placeholder mô tả**; code mẫu bên dưới tạo giá trị hash 64 ký tự thật từ bytes đã tải. Để tiền dưới dạng chuỗi Decimal tránh sai số float. Không ghi raw rows, tên khách hàng hay secrets vào output.

### 5.3. Version của pipeline

Khi cập nhật logic xử lý, đổi **schemaVersion/pipelineVersion** như v1 → v2 và ghi output vào prefix tương ứng. Điều đó giúp:

- Reprocess dữ liệu theo logic mới mà không ghi đè output cũ.
- So sánh kết quả giữa các phiên bản.
- Rollback function version/alias mà không làm mất artifact.
- Xác định dependency của downstream consumer.

Không cho phép function mới âm thầm thay đổi schema của cùng output key mà consumer chưa được nâng cấp.

## 6. Luồng sự kiện OSS cần lắng nghe

Trong demo, chọn các sự kiện object đã hoàn tất:

| Event type | Khi phát sinh | Có nên xử lý? |
|---|---|---|
| oss:ObjectCreated:PutObject | Upload một object qua PutObject | Có |
| oss:ObjectCreated:PostObject | Upload qua HTML form | Có nếu ứng dụng dùng phương thức này |
| oss:ObjectCreated:CompleteMultipartUpload | Hoàn tất multipart upload | Có |
| oss:ObjectCreated:CopyObject | Copy object thành object mới | Chỉ nếu nghiệp vụ cần |
| oss:ObjectCreated:InitiateMultipartUpload | Bắt đầu multipart, chưa hoàn tất object | **Không** |
| oss:ObjectCreated:UploadPart | Một part được upload | **Không** |
| oss:ObjectRemoved:DeleteObject | Xóa object | **Không** trong pipeline tạo summary |
| oss:ObjectRestore:FinishRestore | Restore một object lạnh | Không phải upload mới |

Trong lab chọn **PutObject** và **CompleteMultipartUpload**; thêm PostObject nếu luồng upload thật cần. Bộ lọc EventBridge cần đồng thời kiểm:

- Source **acs.oss**.
- Bucket đúng.
- Object prefix **incoming/**.
- Object suffix **.csv**.
- Event types được duyệt.

**Không dùng chỉ filter .csv** nếu processed/ cũng có file CSV: kết quả do function tạo ra có thể tự kích hoạt lại.

## 7. CloudEvents: đọc đúng thông tin, không đoán payload

Một EventBridge-based OSS trigger có thể đẩy CloudEvents như sau (giản lược các trường để dễ đọc):

~~~json
{
  "specversion": "1.0",
  "id": "event-demo-001",
  "source": "acs.oss",
  "type": "oss:ObjectCreated:PutObject",
  "time": "2026-11-29T07:00:00Z",
  "data": {
    "region": "ap-southeast-1",
    "eventName": "ObjectCreated:PutObject",
    "oss": {
      "bucket": {
        "name": "capstone-file-lab-unique"
      },
      "object": {
        "key": "incoming/batch-2026-11-29.csv",
        "size": 72
      }
    }
  }
}
~~~

Các trường thêm như **aliyunaccountid**, **subject**, **eTag**, **responseElements** có thể hiện diện tùy loại event. **Đây là payload mô phỏng**; thay bucket/region/object bằng dữ liệu thật khi dùng Test Function.

### 7.1. Những field dùng trong handler

| Field | Ý nghĩa |
|---|---|
| source | Loại nguồn event, ví dụ acs.oss |
| type | OSS event type chuẩn hóa |
| id | Event ID để tracing, không đủ làm business dedup key |
| time | Thời điểm sự kiện |
| data.region | Region của OSS event |
| data.oss.bucket.name | Bucket nguồn |
| data.oss.object.key | Object key |
| data.oss.object.size | Kích thước được báo trong event |
| data.oss.object.eTag | ETag nếu được cung cấp |

**Không tin event là toàn bộ nguồn dữ liệu sự thật.** File có thể bị xóa/ghi đè sau event. Handler phải kiểm bucket/prefix/size, đọc lại metadata bằng OSS API và thiết kế cho stale event.

### 7.2. Object và ObjectList

Tùy EventBridge target delivery settings, event có thể được giao là **một object** hoặc **mảng object**. Bài chọn **CloudEvents / Object / Complete Event** để dễ kiểm thử; code vẫn chấp nhận mảng để không thất bại khi cấu hình đổi.

Nếu dùng **event transformation** để chỉ gửi một phần thông tin, schema đầu vào sẽ khác. Phải cập nhật contract và test trước deploy, không chỉ sửa rule UI rồi kỳ vọng handler tự hiểu.

## 8. Trước khi tạo tài nguyên: preflight kỹ thuật

### 8.1. Xác nhận region và quyền

Kiểm:

1. OSS, EventBridge và Function Compute hoạt động ở region muốn dùng.
2. OSS event source có hỗ trợ region theo tài liệu EventBridge hiện hành.
3. Bucket và Function Compute target nằm ở region/quan hệ vùng được tính năng hỗ trợ.
4. Tài khoản có quyền tạo bucket, function, trigger/rule, RAM role và log project.
5. Có hạn mức concurrency, storage, vCPU/memory và ngân sách lab.
6. Có thể tạo execution role và event-source authorization theo hướng dẫn.
7. Function có đường mạng tới OSS endpoint nội bộ nếu chọn private/internal access.
8. Có chính sách cấm public bucket và ngăn log nội dung nhạy cảm.
9. Đã có owner và thời điểm dọn dẹp sau capstone.

### 8.2. Bảng tài nguyên

| Resource | Mục đích | Chi phí có thể phát sinh |
|---|---|---|
| OSS bucket | Lưu file gốc và summary | Storage, PUT/GET/HEAD, transfer |
| EventBridge rule/trigger | Lọc và route event | Event processing/delivery theo giá hiện hành |
| FC function | Compute xử lý CSV | Invocations, CPU/memory/duration, disk |
| RAM role/policy | Quyền truy cập | Chi phí trực tiếp thường không phải trọng tâm |
| SLS | Logs/traces | Ingest, storage, query và retention |
| DLQ (nếu bật) | Giữ event lỗi | Queue/retention/operations |
| Monitoring/alert | Phát hiện lỗi | Metric/notification theo gói |

**Không đưa giá cố định** vì region, edition và thời điểm có thể khác. Dùng Alibaba Cloud Billing và pricing calculator để ước lượng.

## 9. Tạo OSS bucket và key prefixes

### 9.1. Cấu hình bucket

Trên OSS Console của tài khoản lab:

1. Chọn region đã xác minh.
2. Tạo bucket với tên duy nhất.
3. Đặt **ACL private**, không dùng public-read/public-read-write.
4. Chọn redundancy theo yêu cầu lab và chi phí.
5. Bật server-side encryption nếu yêu cầu chính sách.
6. Chỉ cho phép uploader được duyệt PUT vào prefix incoming/.
7. Không cấp quyền xóa/tạo policy cho function.
8. Kiểm tra lifecycle và versioning trước khi bật rule xóa.

Không cần tạo thư mục vật lý. Các prefix incoming/ và processed/ được hình thành từ object key.

### 9.2. Quy ước key an toàn

~~~text
incoming/<batch-id>/<unique-upload-id>.csv
processed/v1/<key-hash>/<content-hash>.json
invalid/<batch-id>/<object-id>.json      (chỉ khi mở rộng)
archive/<year>/<batch-id>.csv             (chỉ khi có retention policy)
~~~

Trong thực tế, tránh sử dụng raw filename do khách cung cấp làm key không kiểm soát vì có nguy cơ overwrite, lộ PII, ký tự bất thường hoặc khó đối soát.

### 9.3. Một input, một generation

Nếu client upload đè cùng một key, một event cũ có thể đến sau event mới. Capstone dùng **input key bất biến** (UUID/batch ID) và so sánh ETag khi có; không cho phép overwrite cùng key trong luồng chuẩn.

Nếu nghiệp vụ cần versioning, hãy dùng **version ID** của OSS khi được hỗ trợ trong event/API và xác minh đọc đúng generation. Không coi key đơn lẻ là định danh đủ khi dữ liệu có thể thay đổi.

## 10. Phân quyền RAM theo nguyên tắc tối thiểu

Đường quyền được tách làm hai:

1. **Event source → Function Compute:** EventBridge/trigger có quyền invoke function theo quan hệ tin cậy của dịch vụ.
2. **Function Compute → OSS:** execution role có quyền đọc incoming/ và ghi processed/.

**Hai quyền này không phải một.** Cho EventBridge invoke function không tự cấp cho function quyền đọc bucket; và cho function quyền đọc OSS không tự khiến EventBridge gửi đúng sự kiện.

### 10.1. Quyền FC cần

| Thao tác | Scope |
|---|---|
| Read/Head source object | Bucket lab / incoming/* |
| Put summary JSON | Bucket lab / processed/v1/* |
| Read output metadata (nếu kiểm duplicate) | Bucket lab / processed/v1/* |
| Publish logs qua tích hợp SLS | Theo log integration/role được cấu hình |
| Không cần DeleteObject | Không cấp |
| Không cần PutBucketPolicy/PutBucketLifecycle | Không cấp |
| Không cần oss:* toàn account | Không cấp |

Một policy RAM **phác thảo**:

~~~json
{
  "Version": "1",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": ["oss:GetObject"],
      "Resource": ["acs:oss:*:*:capstone-file-lab-unique/incoming/*"]
    },
    {
      "Effect": "Allow",
      "Action": ["oss:PutObject", "oss:GetObject"],
      "Resource": ["acs:oss:*:*:capstone-file-lab-unique/processed/v1/*"]
    }
  ]
}
~~~

**Cần rà soát theo tài liệu RAM/OSS và tài khoản thật trước khi dùng.** Tên action cho các API HEAD/metadata, wildcard ARN, access của source event và resource scope có thể cần quyền bổ sung theo tích hợp. Sửa dựa trên AccessDenied logs và kiểm tra permission simulation; không giải quyết bằng AdministratorAccess.

### 10.2. Function runtime credentials

Với **Python 3.12 Function Compute**, tài liệu chính thức cho biết context.credentials không còn được expose như các runtime Python cũ; dùng temporary STS credentials được cung cấp qua các biến môi trường runtime:

~~~text
ALIBABA_CLOUD_ACCESS_KEY_ID
ALIBABA_CLOUD_ACCESS_KEY_SECRET
ALIBABA_CLOUD_SECURITY_TOKEN
~~~

**Không tự tạo hoặc nhập static AccessKey vào các biến này.** Gán đúng function execution role để Function Compute cung cấp thông tin xác thực tạm thời theo runtime.

Với Python 3.10 cũ, tài liệu còn hướng dẫn **context.credentials**. Hai cách không nên trộn bừa giữa runtime versions. [Python handlers](https://www.alibabacloud.com/help/en/functioncompute/event-handlers-1-1).

## 11. Thiết lập Function Compute

### 11.1. Tham số cơ bản

Vào Function Compute Console → Functions → Create Function:

| Trường | Ví dụ lab | Ghi chú |
|---|---|---|
| Function name | csv-summary-handler | Một function, trách nhiệm rõ |
| Function type | Event Function | Không dùng HTTP trigger cho workflow này |
| Runtime | Python 3.12 (nếu region hỗ trợ) | Code mẫu dùng runtime này |
| Handler | index.handler | File index.py, hàm handler |
| Memory | 512 MB | Điều chỉnh theo workload đo được |
| Timeout | 60 giây | File demo tối đa 2 MiB |
| Concurrency | Giới hạn phù hợp | Không để burst làm cạn quota/OSS |
| Execution role | role-fc-oss-csv-lab | Quyền OSS tối thiểu |
| Logs | SLS log project/Logstore đã cấu hình | Redact PII/secrets |
| Environment | INPUT_BUCKET, OUTPUT_BUCKET, OSS_REGION | Không chứa static credentials |

Nếu dùng OSS internal endpoint, phải kiểm FC networking và endpoint đúng region. Tài liệu khuyến nghị internal OSS endpoint khi function và bucket cùng region để tránh Internet egress không cần thiết.

### 11.2. Vì sao dùng Python cho capstone?

Module học có nhiều phần về Java/Spring Boot; ở capstone này **Spring Boot đóng vai trò uploader/consumer**, còn FC handler Python được chọn cho đoạn minh họa gọn và kiểm thử CSV dễ. Có thể viết FC handler bằng Java nếu tổ chức yêu cầu thống nhất ngôn ngữ, nhưng phải dùng đúng runtime/handler signature, SDK và dependency packaging cho Java.

### 11.3. Các biến môi trường

~~~text
INPUT_BUCKET=capstone-file-lab-unique
OUTPUT_BUCKET=capstone-file-lab-unique
OSS_REGION=ap-southeast-1
MAX_INPUT_BYTES=2097152
MAX_ROWS=10000
~~~

Bucket trong ví dụ đầu vào/đầu ra là một bucket; khi tách, chỉ thay OUTPUT_BUCKET và IAM/output policies. Region phải hợp lệ cho OSS endpoint và FC deployment. Không lưu dữ liệu nhạy cảm ở environment variables không cần thiết.

## 12. Code handler mẫu: đọc và tổng hợp CSV

Code dưới đây minh họa một pipeline đầy đủ với các lựa chọn an toàn:

- Chỉ xử lý CloudEvents của OSS và event types được cho phép.
- Kiểm bucket, key, prefix, suffix và giới hạn kích thước.
- HEAD object trước khi GET để kiểm size và ETag.
- GET với If-Match để tránh đọc một nội dung đã thay đổi giữa hai thao tác.
- Phân tích UTF-8 CSV bằng Decimal, kiểm row count và record ID.
- Tạo output key và JSON **deterministic** theo input key + SHA-256 nội dung + pipeline version.
- Ghi kết quả vào processed/v1/, không vào incoming/.
- Log metadata vừa đủ; không in file content hoặc temporary credentials.
- Cho phép event object hoặc list (theo delivery format).
- Ném lỗi khi không thể xử lý để trigger/FC có thể ghi nhận failure theo cấu hình retry.

**Giới hạn:** ví dụ xử lý file nhỏ trong bộ nhớ (2 MiB), không phải kiến trúc streaming cho file nhiều GB. Trước production cần bổ sung chống overwrite/race nâng cao, phân loại lỗi vĩnh viễn, audit/quarantine và thử runtime/SDK thật.

### 12.1. File index.py

~~~python
import csv
import hashlib
import io
import json
import os
import re
from decimal import Decimal, InvalidOperation

import oss2

PIPELINE_VERSION = "v1"
INPUT_BUCKET = os.environ["INPUT_BUCKET"]
OUTPUT_BUCKET = os.environ["OUTPUT_BUCKET"]
REGION = os.environ["OSS_REGION"]
MAX_BYTES = int(os.getenv("MAX_INPUT_BYTES", "2097152"))
MAX_ROWS = int(os.getenv("MAX_ROWS", "10000"))

EVENT_TYPES = {
    "oss:ObjectCreated:PutObject",
    "oss:ObjectCreated:CompleteMultipartUpload",
}

REQUIRED_COLUMNS = {"record_id", "category", "amount"}
CATEGORY_RE = re.compile(r"^[A-Za-z0-9_-]{1,32}$")
RECORD_RE = re.compile(r"^[A-Za-z0-9_-]{1,64}$")


def auth_from_execution_role():
    # Python 3.12 FC runtime: temporary credentials, not static keys.
    return oss2.StsAuth(
        os.environ["ALIBABA_CLOUD_ACCESS_KEY_ID"],
        os.environ["ALIBABA_CLOUD_ACCESS_KEY_SECRET"],
        os.environ["ALIBABA_CLOUD_SECURITY_TOKEN"],
    )


def oss_bucket(auth, bucket_name):
    # Bucket and function are in an OSS-supported matching region.
    endpoint = "https://oss-" + REGION + "-internal.aliyuncs.com"
    return oss2.Bucket(auth, endpoint, bucket_name)


def parse_csv(payload):
    try:
        text = payload.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise ValueError("invalid UTF-8 CSV") from exc

    reader = csv.DictReader(io.StringIO(text, newline=""))
    if not reader.fieldnames:
        raise ValueError("CSV header is missing")

    fields = set(reader.fieldnames)
    if not REQUIRED_COLUMNS.issubset(fields):
        raise ValueError("missing required CSV columns")

    totals = {}
    counts = {}
    seen_ids = set()
    rows = 0
    total_amount = Decimal("0.00")

    for row in reader:
        rows += 1
        if rows > MAX_ROWS:
            raise ValueError("too many rows")

        rec_id = (row.get("record_id") or "").strip()
        category = (row.get("category") or "").strip()
        raw_amount = (row.get("amount") or "").strip()

        if not RECORD_RE.fullmatch(rec_id):
            raise ValueError("invalid record_id")
        if rec_id in seen_ids:
            raise ValueError("duplicate record_id")
        seen_ids.add(rec_id)

        if not CATEGORY_RE.fullmatch(category):
            raise ValueError("invalid category")

        try:
            amount = Decimal(raw_amount)
        except InvalidOperation as exc:
            raise ValueError("invalid decimal amount") from exc

        if not amount.is_finite():
            raise ValueError("non-finite amount")
        if amount < 0 or amount > Decimal("100000000"):
            raise ValueError("amount out of range")
        if amount != amount.quantize(Decimal("0.01")):
            raise ValueError("amount has more than two decimals")

        totals[category] = totals.get(category, Decimal("0")) + amount
        counts[category] = counts.get(category, 0) + 1
        total_amount += amount

    if rows == 0:
        raise ValueError("CSV contains no records")

    return {
        "rowCount": rows,
        "totalAmount": format(total_amount, ".2f"),
        "byCategory": {
            name: {
                "rowCount": counts[name],
                "totalAmount": format(totals[name], ".2f"),
            }
            for name in sorted(totals)
        },
    }


def process_one(event, auth):
    if event.get("source") != "acs.oss":
        return {"status": "ignored", "reason": "unexpected source"}

    if event.get("type") not in EVENT_TYPES:
        return {"status": "ignored", "reason": "unexpected type"}

    data = event.get("data") or {}
    oss_data = data.get("oss") or {}
    bucket_name = (oss_data.get("bucket") or {}).get("name")
    object_data = oss_data.get("object") or {}
    key = object_data.get("key")

    if bucket_name != INPUT_BUCKET:
        raise ValueError("event came from an unapproved bucket")
    if data.get("region") != REGION:
        raise ValueError("unexpected OSS region")
    if not isinstance(key, str):
        raise ValueError("missing object key")

    if not key.startswith("incoming/") or not key.endswith(".csv"):
        return {"status": "ignored", "reason": "outside input filter"}

    if len(key) > 1024:
        raise ValueError("object key too long")

    source = oss_bucket(auth, INPUT_BUCKET)
    head = source.head_object(key)

    if head.content_length > MAX_BYTES:
        raise ValueError("input exceeds size limit")

    # Ignore events for a key that has subsequently changed.
    expected_etag = object_data.get("eTag")
    current_etag = head.etag.strip('"')
    if expected_etag and expected_etag.strip('"') != current_etag:
        return {"status": "ignored", "reason": "stale event"}

    # Conditional GET fails if object changed since HEAD.
    raw = source.get_object(
        key, headers={"If-Match": head.etag}
    ).read()

    if len(raw) > MAX_BYTES:
        raise ValueError("input exceeds size limit during GET")

    summary = parse_csv(raw)
    content_sha = hashlib.sha256(raw).hexdigest()
    key_sha = hashlib.sha256(key.encode("utf-8")).hexdigest()

    output_key = (
        "processed/" + PIPELINE_VERSION + "/"
        + key_sha + "/" + content_sha + ".json"
    )
    result = {
        "schemaVersion": PIPELINE_VERSION,
        "sourceBucket": INPUT_BUCKET,
        "sourceKey": key,
        "sourceSha256": content_sha,
        **summary,
    }
    serialized = json.dumps(
        result, sort_keys=True, ensure_ascii=False,
        separators=(",", ":")
    ).encode("utf-8")

    destination = oss_bucket(auth, OUTPUT_BUCKET)
    # Same logical result for duplicate delivery; see race discussion.
    destination.put_object(
        output_key,
        serialized,
        headers={"Content-Type": "application/json"},
    )

    print(json.dumps({
        "eventId": event.get("id"),
        "sourceKeyHash": key_sha[:16],
        "outputKey": output_key,
        "rows": summary["rowCount"],
        "status": "processed",
    }))
    return {"status": "processed", "outputKey": output_key}


def handler(event, context):
    # Python 3 FC handlers receive bytes for the event parameter.
    payload = json.loads(event)
    events = payload if isinstance(payload, list) else [payload]
    if len(events) > 100:
        raise ValueError("event batch too large")

    auth = auth_from_execution_role()
    responses = []
    for item in events:
        if not isinstance(item, dict):
            raise ValueError("invalid CloudEvent")
        responses.append(process_one(item, auth))
    return responses
~~~

### 12.2. Những điểm cần xem trước khi dùng trong production

- **Runtime:** code lấy temporary credentials từ environment của **Python 3.12**. Với Python 3.10 phải điều chỉnh theo context.credentials/tài liệu đúng version.
- **Dependency:** cần đóng gói **oss2** cùng code hoặc dùng dependency layer tương thích, không giả định runtime cài sẵn mọi version.
- **Memory:** mẫu đọc toàn bộ input vào RAM; đã giới hạn 2 MiB cho lab.
- **If-Match:** giảm nguy cơ đọc nhầm generation khi key bị overwrite; **không thay thế** thiết kế immutable input key hoặc version-specific read trong pipeline production.
- **ETag:** là opaque identifier, không dùng thay cho SHA-256 nội dung.
- **Duplicates:** hai invocations đồng thời có thể cùng PUT một output key; vì payload deterministic nên trạng thái cuối giống nhau. Không có nghĩa **exactly-once execution** hoặc **exactly-once billing**.
- **Error handling:** input CSV không hợp lệ gây failure; nếu retry được bật, event có thể bị thử lại rồi tới DLQ. Production nên phân loại lỗi vĩnh viễn để quarantine có kiểm soát.
- **Security:** code chưa có antivirus, MIME sniffing, parser sandbox hay policy kiểm dữ liệu khách hàng; không dùng để xử lý upload công khai không tin cậy trước khi có các lớp bảo vệ.
- **Concurrency:** kết quả không có atomic compare-and-swap cho output. Nếu sau này có nhiều writers hoặc side effects ngoài OSS, cần dedup store/conditional write/transaction có kiểm chứng.

## 13. Đóng gói dependency cho FC

### 13.1. requirements.txt minh họa

~~~text
oss2
~~~

Trong một dự án thật phải **pin version phù hợp** của oss2 và kiểm CVEs/compatibility với Python runtime. Bài học dùng tên package để dễ minh họa, không có chủ ý chọn bản mới nhất tại mọi thời điểm.

### 13.2. Packaging minh họa

~~~bash
# Lệnh chỉ minh họa, thực hiện trong workspace lab cục bộ,
# không chạy trên cluster/tài khoản production.
mkdir -p package
python -m pip install -r requirements.txt -t package
cp index.py package/
cd package
zip -r ../csv-summary-fc.zip .
~~~

**Lưu ý Windows:** cp/zip là lệnh shell kiểu Unix; nếu đang dùng PowerShell, dùng công cụ nén tương đương hoặc upload folder/ZIP qua FC Console. Có thể build bằng pipeline CI thay vì máy cá nhân.

Dùng cơ chế **Upload ZIP/Folder** của FC runtime tương ứng và đặt Handler **index.handler**. Nếu dùng build architecture có native wheels thì phải bảo đảm tương thích môi trường Linux runtime. Với oss2 thuần Python và dependency đi kèm, vẫn cần kiểm packaging/SSL/SDK thực tế.

### 13.3. Xác nhận deploy

Kiểm trên FC console:

- Runtime và handler name đúng.
- Dependency oss2 import thành công.
- Execution role được gán.
- INPUT_BUCKET/OUTPUT_BUCKET/OSS_REGION đúng.
- Chức năng log tới SLS đã bật và có quyền.
- Memory/timeout không thấp hơn nhu cầu demo.
- Chưa có trigger trùng tạo double invocations.

## 14. Cấu hình EventBridge-based OSS trigger

Trên Function Compute Console, chọn **csv-summary-handler** → **Triggers** → Create Trigger → **Object Storage Service (OSS)** thuộc nhóm cloud product events/EventBridge-based.

Thiết lập:

| Trường | Giá trị minh họa |
|---|---|
| Trigger name | oss-csv-upload-event |
| Bucket | capstone-file-lab-unique |
| Object Prefix | incoming/ |
| Object Suffix | .csv |
| Event Types | PutObject; CompleteMultipartUpload |
| Push Format | **CloudEvents**, không phải RawData |
| Event transformation | Complete Event, không cắt mất metadata |
| Target | csv-summary-handler |
| Version/Alias | Version/alias lab được duyệt |
| Invocation mode | Xác định sync hoặc async theo yêu cầu |
| Retry/DLQ | Bật/đặt ngưỡng theo hướng dẫn tương ứng |

Không gõ object prefix bắt đầu bằng **/**. Prefix/suffix là chuỗi khớp, không phải glob hoặc regular expression: ví dụ **incoming/** khác **/incoming/**.

Tài liệu cho biết EventBridge-based OSS trigger có thể mất khoảng **30 giây** sau khi tạo mới phát event đến function. Vì vậy không test kết luận lỗi ngay trong vài mili giây sau khi nhấn Create. [Configure an EventBridge OSS trigger](https://www.alibabacloud.com/help/en/functioncompute/configure-an-eventbridge-based-oss-trigger).

### 14.1. Pattern tự sinh

FC Console có thể tự tạo EventBridge rule/pattern từ bucket, event type, prefix và suffix đã chọn. **Ưu tiên kiểm tra rule do console sinh**, không tự sửa raw JSON pattern nếu chưa hiểu biểu thức.

Một pattern minh họa cấp cao:

~~~json
{
  "source": ["acs.oss"],
  "type": [
    "oss:ObjectCreated:PutObject",
    "oss:ObjectCreated:CompleteMultipartUpload"
  ]
}
~~~

**Đây không phải toàn bộ rule an toàn để triển khai.** Nó chưa lọc bucket/prefix/suffix. Phải giữ các điều kiện tương ứng trong rule/trigger config, nếu không một event OSS khác có thể kích hoạt function ngoài dự tính.

### 14.2. Chỉ dùng một nơi quản lý

Nếu dùng FC Console tạo EventBridge OSS trigger, đối chiếu rule sinh ra trên EventBridge Console. Nếu dùng IaC/ROS/Terraform về sau, quyết định **source of truth** và tránh người vận hành chỉnh trực tiếp ở cả hai nơi.

## 15. Kiểm thử handler trước khi kết nối OSS thật

### 15.1. Test parse_csv ở mức unit

Một đoạn test minh họa:

~~~python
from index import parse_csv

valid = (
    "record_id,category,amount\n"
    "r001,books,10.50\n"
    "r002,books,2.25\n"
    "r003,stationery,3.00\n"
).encode("utf-8")

result = parse_csv(valid)
assert result["rowCount"] == 3
assert result["totalAmount"] == "15.75"
assert result["byCategory"]["books"]["totalAmount"] == "12.75"
assert result["byCategory"]["stationery"]["rowCount"] == 1
~~~

Lệnh test dùng import module nên cần dependency oss2 cài trong môi trường local. Worker không chạy mã trong quá trình biên soạn bài; người học chạy trên lab của mình.

### 15.2. Test âm tính

| Input | Kỳ vọng |
|---|---|
| CSV không có cột amount | Validation error |
| Một record_id lặp | Validation error |
| amount = abc | Validation error |
| amount = NaN / Infinity | Validation error |
| amount âm | Validation error theo contract lab |
| Số có quá 2 chữ số thập phân | Validation error |
| File lớn hơn 2 MiB | Rejected trước khi tải toàn bộ |
| Tệp không UTF-8 | Validation error |
| Event sai bucket | Rejected |
| Event không thuộc incoming/ | Ignored |
| Event sai source/type | Ignored |

**Không thử file độc hại/PII/secret thật** để minh họa parser; dùng dữ liệu giả an toàn.

### 15.3. Test với CloudEvent mẫu

Trên Function Compute Console → Test Function → Configure Test Parameters, nhập CloudEvent mô phỏng ở phần 7, sửa region/bucket/key để trỏ tới **object lab đã tồn tại**. Nếu object chưa có, handler sẽ thất bại tại HeadObject, đó không phải lỗi EventBridge.

## 16. Kiểm thử end-to-end bằng upload tệp OSS

### 16.1. Upload thử

Tạo CSV hợp lệ **như phần 5** và tải lên:

~~~text
Bucket: capstone-file-lab-unique
Object key: incoming/test-batch-001.csv
Content-Type: text/csv
~~~

Có thể dùng OSS Console, OSS SDK hoặc signed URL có scope và thời hạn ngắn. Với app Spring Boot, nên để backend cấp STS/signed URL hợp lệ sau khi xác thực, thay vì chuyển permanent AccessKey cho browser.

### 16.2. Đường đi mong đợi

~~~mermaid
sequenceDiagram
    participant U as Client/Spring Boot
    participant O as OSS
    participant E as EventBridge
    participant F as Function Compute
    participant L as SLS
    U->>O: PUT incoming/test-batch-001.csv
    O-->>U: Upload thành công
    O->>E: ObjectCreated event
    E->>E: Match bucket, prefix, suffix, type
    E->>F: Invoke với CloudEvents metadata
    F->>O: HEAD + conditional GET input
    O-->>F: CSV bytes
    F->>F: Validate và aggregate
    F->>O: PUT processed/v1/...json
    F->>L: Structured log
    F-->>E: Handler result
    U->>O: GET processed result khi sẵn sàng
~~~

### 16.3. Bằng chứng tối thiểu

- OSS Console: tệp incoming/ tồn tại với đúng size, metadata.
- EventBridge: rule enabled, event matching và delivery thành công hoặc trace tương ứng.
- FC: invocation log có event ID và output key.
- OSS: JSON output tồn tại ở processed/v1/.
- Nội dung JSON có rowCount=3, totalAmount=15.75, book 12.75, stationery 3.00.
- Không có event-loop hoặc invocation tăng không giới hạn.
- Chi phí/usage không vượt ngưỡng lab.

Đừng coi việc PutObject trả HTTP 200 là bằng chứng function đã xử lý xong. **Upload thường chỉ xác nhận object đã lưu**, còn downstream là xử lý bất đồng bộ theo event.

## 17. Idempotency: nền tảng không đảm bảo exactly-once cho nghiệp vụ

Sự kiện có thể được gửi lại do retry, timeout hoặc quá trình replay. Đội phát triển cần thiết kế xử lý lặp để kết quả không bị nhân đôi.

### 17.1. Vì sao event ID chưa đủ?

EventBridge CloudEvent có field **id**, nhưng một object có thể có nhiều event hợp lệ, hoặc người vận hành replay với event ID khác. Nếu downstream tính một khoản tiền mỗi lần nhận event, việc dựa vào event ID đơn lẻ có thể gây trùng.

Định danh xử lý nên gắn với:

\[
(\mathrm{bucket},\ \mathrm{objectKey},\ \mathrm{generation/contentHash},\ \mathrm{processorVersion})
\]

Với ví dụ, key output deterministic dùng:

- SHA-256 của object key.
- SHA-256 của bytes nội dung.
- Prefix processor version.

Cùng nội dung, cùng key và cùng version dẫn đến **cùng output key**.

### 17.2. Giới hạn của mẫu code

Hai invocations đồng thời vẫn có thể cùng:

1. HEAD và GET input.
2. Tính kết quả.
3. PUT cùng output key.

Vì serialized JSON giống nhau, **trạng thái cuối** giống nhau, nhưng tốn thêm compute/OSS requests. Nếu pipeline về sau gửi email, ghi database hoặc trừ tiền, **ghi đè deterministic JSON không đủ**. Cần ledger/idempotency store có conditional write hoặc transaction, ví dụ một bảng trạng thái xử lý với unique key và atomic claim, cùng chiến lược retry.

### 17.3. Object bị overwrite sau event

Nếu event cũ đến khi key đã được ghi đè, xử lý key hiện tại có thể tạo nhầm summary. Code so sánh ETag khi event có và dùng If-Match khi GET. Nhưng ETag không thay version ID và không bao phủ mọi race/process generation.

Khuyến nghị production: **immutable input key**, bật versioning khi có yêu cầu và dùng version-specific retrieval khi hỗ trợ. Chỉ xóa/expire input sau khi đã có chính sách replay/retention hợp lệ.

## 18. Chống vòng lặp trigger

Đây là một trong những lỗi nguy hiểm nhất của event-driven pipeline.

### 18.1. Anti-pattern

~~~mermaid
flowchart LR
    IN["PUT bất kỳ object trong bucket"] --> FC["Function"]
    FC --> OUT["PUT kết quả vào cùng bucket"]
    OUT --> IN
~~~

Nếu rule nghe tất cả ObjectCreated và output cũng tạo object, mỗi lần chạy lại sinh event mới. Đây là **feedback loop**, có thể làm tăng số invocations và hóa đơn ngoài dự kiến.

### 18.2. Những lớp ngăn chặn

1. Rule chỉ lắng nghe **incoming/** và suffix **.csv**.
2. Function **tự kiểm lại** bucket/prefix/suffix/type.
3. Output ghi vào **processed/v1/**, không thuộc input prefix.
4. Nếu có thể, tách input/output buckets và IAM permissions.
5. Đặt **concurrency cap** và budget alerts như guardrails bổ sung.
6. Giám sát invocation rate, output/object count và tỷ lệ event match.
7. Bảo đảm retry/DLQ không replay vô hạn cùng lỗi.

**Không dùng chỉ một if trong code** thay cho event filter. Filter ở EventBridge giảm invocations không cần thiết; guard trong code phòng sai cấu hình/routing.

## 19. Retry, dead-letter queue và phân loại lỗi

### 19.1. Hai tầng có thể retry

Cần phân biệt:

- **EventBridge delivery retry:** EventBridge không giao được event cho target hoặc lỗi được coi là delivery failure theo invocation method.
- **Function Compute async invocation retry:** sau khi FC nhận event, execution có thể thất bại và được FC retry theo cấu hình async task.

Với **synchronous invocation**, phản hồi lỗi có thể khiến EventBridge xem là không giao thành công theo chính sách. Với **asynchronous invocation**, EventBridge có thể nhận acknowledgement nhanh còn function xử lý thất bại sau đó; cần quan sát **cả hai tầng**, không coi EventBridge delivery success là business processing success.

Tài liệu EventBridge có [retry và dead-letter queue](https://www.alibabacloud.com/help/en/eventbridge/user-guide/retry-and-dead-letter). Tài liệu FC có [asynchronous invocation](https://www.alibabacloud.com/help/en/functioncompute/async-invocation-overview).

### 19.2. Lỗi tạm thời và lỗi vĩnh viễn

| Lỗi | Phân loại ban đầu | Cách xử lý |
|---|---|---|
| OSS trả 5xx hoặc timeout | Transient | Backoff retry có giới hạn |
| FC hết thời gian do quá tải | Có thể transient | Giảm concurrency, tối ưu/mở rộng |
| OSS HeadObject 404 | Có thể object bị xóa/stale | Kiểm age/version, quarantine hoặc skip |
| Sai role/AccessDenied | Configuration/permanent tới khi sửa | Fix IAM, không retry vô hạn |
| CSV thiếu cột | Permanent bad input | Quarantine/record failure, không lặp mãi |
| CSV quá lớn | Permanent theo contract hiện tại | Từ chối và hướng dẫn upload đúng |
| Invalid UTF-8 | Permanent | Ghi lỗi không chứa nội dung nhạy cảm |
| Event sai bucket/region | Untrusted/misrouted | Reject/alert, điều tra rule |
| Tạm mất network tới OSS | Transient | Retry và giám sát |
| Output bị policy từ chối | Configuration | Fix quyền/policy, replay có kiểm soát |

Trong capstone, code mẫu ném ValueError cho input invalid. Nếu bật retry, các invalid events có thể bị lặp lại cho tới khi hết lần và đi DLQ. Production nên bổ sung **failure classification**: lỗi input vĩnh viễn có thể ghi một **quarantine record** có owner và trả success; lỗi tạm thời mới throw để retry. Không đưa raw nội dung PII vào DLQ không cần thiết.

### 19.3. DLQ không phải backup tệp

DLQ chứa **event metadata**, không nhất thiết chứa toàn bộ bytes của object; nếu input đã bị xóa, replay event không thể khôi phục file. Giữ input theo retention hợp lệ hoặc có backup/versioning trước khi xóa.

Khi replay DLQ:

1. Xác minh event source, bucket/key và quyền.
2. Kiểm input object/generation còn tồn tại.
3. Phân loại lỗi, sửa root cause.
4. Đặt rate limit cho reprocessing.
5. Ghi correlation ID/replay attempt.
6. Kiểm output deterministic, không duplicate side effects.
7. Ghi nhận event đã được xử lý hoặc còn lỗi.

## 20. Event ordering và consistency

Đừng giả định EventBridge luôn gửi các events cùng bucket **đúng thứ tự tuyệt đối** mà không có tài liệu bảo đảm và cấu hình hỗ trợ. Hai sự kiện tạo/ghi đè cùng key có thể được quan sát lệch thứ tự hoặc một event tới muộn.

Cách thiết kế:

- Một upload gắn **unique immutable key**.
- Chỉ xử lý object đã hoàn tất; không nghe InitiateMultipartUpload/UploadPart.
- Không dùng thứ tự event để quyết định “file cuối cùng”.
- Khi cần trạng thái tổng hợp theo batch, dùng DB/ledger có idempotency và version rules.
- Metadata sự kiện là chỉ dẫn tới dữ liệu; HEAD/GET có điều kiện để xác nhận dữ liệu hiện tại.
- Downstream consumer đọc JSON output theo **schemaVersion** và **sourceSha256**, không suy đoán từ timestamp.

Nếu mục tiêu thay vì summary file là cập nhật đơn hàng thực, cần thiết kế transaction, concurrency control và reconciliation riêng; capstone hiện tại cố ý giới hạn side effect ở OSS output.

## 21. Kỹ thuật cho file lớn và burst traffic

Ví dụ đọc 2 MiB vào bộ nhớ phù hợp demo; với file hàng GB hoặc hàng trăm nghìn uploads/giây, cần thiết kế khác.

### 21.1. Streaming và chia việc

- Dùng OSS range GET/streaming parser khi có format phù hợp.
- Giới hạn số dòng và kích thước từng record, không chỉ kích thước toàn file.
- Chia input theo chunks/partitions trước khi xử lý nếu thuật toán cho phép.
- Dùng producer/consumer queue hoặc batch processing cho khối lượng lớn.
- Cân nhắc các dịch vụ dữ liệu chuyên dụng khi cần ETL, SQL phân tán hoặc video/image processing nặng.
- Giữ trạng thái tiến trình ở storage bền vững; local FC disk là tạm thời.

### 21.2. Concurrency và quotas

Nếu một upload tạo một invocation, 10.000 uploads đồng thời có thể tạo burst lớn. Đừng chỉ tăng FC concurrency vô hạn:

- OSS request rate/bandwidth có thể bị throttling.
- RAM/KMS và network access có giới hạn.
- Downstream database không chịu được 10.000 kết nối.
- Logs và Function Compute charges tăng nhanh.
- Retry amplification khiến lỗi tạm thành storm.

Có thể dùng **reserved concurrency**, event filtering, batching/queue và backpressure theo khả năng sản phẩm. Test ở staging và tăng tải dần trong guardrail.

### 21.3. Độ trễ end-to-end

\[
T_{\mathrm{total}} =
T_{\mathrm{event\ publish}}
+
T_{\mathrm{routing}}
+
T_{\mathrm{queue}}
+
T_{\mathrm{FC\ startup}}
+
T_{\mathrm{OSS\ read}}
+
T_{\mathrm{process}}
+
T_{\mathrm{OSS\ write}}
\]

Sự kiện có thể bị delay ở bus; **không dùng một timeout HTTP upload để kết luận pipeline đã hoàn thành**. Tài liệu OSS events lưu ý một số events trên default event bus có thể bị trễ, cần theo dõi Event Tracing. Đặt SLO xử lý tệp có phân phối p95/p99 và thước đo tuổi sự kiện.

## 22. Observability: log, metric, trace

### 22.1. Structured log an toàn

Một bản log mong muốn:

~~~json
{
  "level": "INFO",
  "service": "csv-summary-handler",
  "eventId": "event-demo-001",
  "requestId": "fc-request-id",
  "sourceKeyHash": "abc123...",
  "schemaVersion": "v1",
  "status": "processed",
  "rowCount": 3,
  "durationMs": 250,
  "outputKey": "processed/v1/...json"
}
~~~

**Không in toàn bộ CSV**, dữ liệu tài chính nhạy cảm, AccessKey/STS token, bucket policy hoặc mọi environment variables. Nếu object key có thể chứa PII, log hash hoặc mã nội bộ thay vì raw key.

### 22.2. Chỉ số nên theo dõi

| Metric | Câu hỏi |
|---|---|
| OSS upload count | Có bao nhiêu input đã được tạo? |
| EventBridge matched/delivered/failed | Events có vào đúng rule và tới FC? |
| FC invocation count | Có trigger loop hoặc thiếu invocation? |
| FC error count/rate | Hàm thất bại nhiều không? |
| FC duration p50/p95/p99 | Tốc độ xử lý khi tải tăng? |
| FC throttle/concurrency | Có bị giới hạn tài nguyên? |
| Input object age chưa xử lý | Pipeline backlog có tăng? |
| DLQ depth/oldest message age | Lỗi tồn đọng bao lâu? |
| Processed output count | Có đúng số input hợp lệ đã xử lý? |
| OSS 4xx/5xx | Lỗi quyền, object không tồn tại hoặc network? |
| SLS ingestion/error | Logs có đầy đủ và đúng retention? |
| Cost per processed file | Pipeline có vượt ngân sách? |

Không coi missing metrics là zero errors. Khi telemetry mất, trạng thái phải là **UNKNOWN/NO DATA**, cần external synthetic tests.

### 22.3. Alert gợi ý

- FC error ratio vượt ngưỡng trong cửa sổ 5–15 phút.
- DLQ có message mới hoặc oldest message age vượt ngưỡng.
- Upload count tăng nhưng output count không tăng tương ứng theo lag cho phép.
- Invocation rate vượt kỳ vọng (nghi trigger loop).
- Function duration sát timeout.
- OSS AccessDenied hoặc KMS failures tăng.
- Cost anomaly hoặc số lượng output tăng đột biến.

Đặt ngưỡng theo baseline và lượng dữ liệu thật; ví dụ lab ít traffic không nên tạo page mỗi lần không có invocation.

## 23. Security: bảo vệ toàn bộ đường upload

### 23.1. Threat model

| Nguy cơ | Kiểm soát |
|---|---|
| Người lạ upload dữ liệu | OSS bucket private, signed URL/STS ngắn hạn, authenticated API |
| Kẻ xấu upload file rất lớn | Upload-size policy, FC size guard, quotas, lifecycle |
| Tệp giả CSV/invalid encoding | Schema/content validation, parser limits |
| Upload trùng hoặc overwrite | Immutable keys, idempotency và versioning |
| Function bị cấp quyền quá rộng | RAM role Get incoming, Put processed, không Delete |
| Secret lộ trong logs | Structured logs đã redact, SLS access control |
| Object output bị truy cập công khai | Private bucket và scoped read permissions |
| Replay làm tăng chi phí | Retry cap, DLQ, dedup, budget alerts |
| Malicious file exploit parser | Runtime patching, dependency scan, sandbox, content scanning |
| OSS event giả/route sai | Validate source/type/bucket/region/key, IAM trigger permissions |
| Mã hóa làm function mất quyền | KMS role/decrypt access theo policy |
| Data residency | Chọn region và đường sao chép hợp pháp |

### 23.2. Signed URL không thay phân quyền

Spring Boot có thể cấp presigned URL để client PUT trực tiếp lên OSS, nhưng backend phải kiểm:

- Người dùng có quyền upload không?
- URL chỉ cho một key được tạo sẵn hay cho phép sửa key?
- Thời hạn ngắn, content length/type phù hợp, chống overwrite.
- Có giới hạn số lần upload và quota theo tenant?
- Sau upload, quyền đọc processed result có kiểm theo tenant không?
- Có chống truy cập chéo qua object key đoán được không?

Không cho browser permanent AccessKey của RAM user, đặc biệt không dùng root credentials.

### 23.3. Quarantine và retention

Với dữ liệu nhạy cảm hoặc input không tin cậy, tách **quarantine/** với quyền chặt. Không tự động xóa input ngay sau khi có processed/ nếu chưa có retention/replay policy được phê duyệt.

Đối với tệp chứa malware, cần quy trình kiểm tra an toàn của security team; capstone không cung cấp malware scanning production.

## 24. Cost model và guardrails

### 24.1. Các hạng mục chính

\[
C_{\mathrm{pipeline}} =
C_{\mathrm{OSS\ storage}} +
C_{\mathrm{OSS\ operations}} +
C_{\mathrm{EventBridge}} +
C_{\mathrm{FC\ compute}} +
C_{\mathrm{logs}} +
C_{\mathrm{network}}
\]

Nếu mở DLQ hoặc queue trung gian, thêm chi phí tương ứng. Nếu dùng RDS/Tablestore cho dedup ledger, tính riêng storage và requests.

### 24.2. Mô hình giả định

Giả sử:

- 100.000 file/tháng.
- 500 KiB/file đầu vào.
- Mỗi file tạo 1 event, 1 invocation, 1 GET, 1 HEAD và 1 PUT output.
- Không có retry/duplicate trong mô hình lý tưởng.
- Output trung bình 1 KiB/file.
- Function mất 200 ms mỗi invocation.

Khi đó:

- Input storage mới khoảng **47,7 GiB/tháng** trước lifecycle/versioning.
- Output khoảng **0,095 GiB/tháng**.
- FC tổng compute wall-time khoảng **20.000 giây/tháng**; phí phụ thuộc memory/vCPU/concurrency model.
- OSS operations tối thiểu khoảng **300.000 HEAD/GET/PUT requests**, chưa tính upload requests, EventBridge và query.
- EventBridge được dùng ít nhất cho **100.000 events** phù hợp filter, nhưng billable event count theo pricing model cần xác minh.

**Các số trên là mô hình minh họa, không phải hóa đơn hay báo giá Alibaba Cloud.** Cần điền unit prices của region/edition rồi so với billing thực.

### 24.3. Guardrails

- Function concurrency cap.
- Memory/timeout tối ưu theo p95/p99.
- Bucket prefix filter tránh loop.
- Upload size limit và object count/quota.
- SLS retention/sampling đúng mục đích.
- OSS lifecycle theo data owner; không xóa input đang cần replay.
- DLQ retention đủ xử lý nhưng không giữ vô hạn.
- Budget alert và cost anomaly alert.
- Dọn resource lab khi kết thúc.

Nếu phát hiện invocation rate tăng gấp nhiều lần kỳ vọng, **tạm disable trigger/rule theo runbook có quyền** và kiểm output prefix trước khi tiếp tục. Đừng vội xóa bucket hoặc function khi chưa lưu bằng chứng.

## 25. Tích hợp với ứng dụng Java/Spring Boot

Capstone lấy event-driven serverless làm trọng tâm; ứng dụng Java có thể đóng vai trò giao diện upload và tra kết quả.

### 25.1. Upload flow đề xuất

~~~mermaid
sequenceDiagram
    participant B as Browser
    participant API as Spring Boot API
    participant OSS as OSS
    participant EB as EventBridge
    participant FC as Function Compute
    B->>API: POST /uploads/request (auth + metadata)
    API-->>B: Short-lived signed PUT URL + immutable key
    B->>OSS: PUT incoming/...csv
    OSS-->>B: Upload accepted
    OSS->>EB: ObjectCreated
    EB->>FC: CloudEvent
    FC->>OSS: HEAD/GET + PUT processed JSON
    B->>API: GET /uploads/{id}/status
    API->>OSS: Check processed key/ledger
    API-->>B: PENDING / PROCESSED / FAILED
~~~

### 25.2. Vì sao status endpoint cần ledger?

Handler lưu deterministic output key có hash nội dung, nhưng Spring Boot ban đầu có thể chỉ biết upload ID/key, chưa biết SHA-256 của bytes. Để tra status hiệu quả, production nên có:

- Một metadata record **uploadId → key/status/outputKey** ở database/Tablestore.
- Một event/function cập nhật trạng thái bằng conditional write.
- Endpoint chỉ trả kết quả cho user/tenant được phép.
- Trạng thái rõ: PENDING, PROCESSING, SUCCEEDED, INVALID, FAILED.
- Timeout/expired status và reprocessing semantics.

Capstone có thể kiểm output qua OSS Console thay cho API status; việc triển khai ledger là phần nâng cao.

### 25.3. Không để API chờ đồng bộ

API upload trả về **202 Accepted** hoặc kết quả tương đương khi object đã được nhận nhưng chưa xử lý xong, kèm uploadId và status URL. Chỉ trả “processed successfully” khi đã có bằng chứng function hoàn thành và kết quả được kiểm tra.

## 26. CI/CD, IaC và vận hành phiên bản

### 26.1. Source of truth

Đặt trong Git:

~~~text
capstone-file-pipeline/
  README.md
  function/
    index.py
    requirements.txt
    tests/
  infrastructure/
    templates-or-terraform/
  scripts/
    create-test-fixture.sh
  docs/
    architecture.md
    runbook.md
    cost-estimate.md
~~~

Đây là **cấu trúc dự án minh họa** để học viên tự tạo, không yêu cầu worker sinh những file này trong repository của khóa học.

### 26.2. Pipeline release

1. Lint và unit test parse_csv.
2. Security/dependency scan cho oss2/runtime.
3. Build ZIP artifact reproducible.
4. Deploy FC version mới với role và env từ IaC.
5. Test function bằng CloudEvent fixture và object lab.
6. Promote version/alias sau khi smoke tests PASS.
7. Confirm trigger target version/alias và retry/DLQ settings.
8. Monitor errors/latency, rollback alias khi lỗi.

### 26.3. Rollback cần xét output schema

Khi chuyển v1 → v2, schema output có thể đổi. Rollback function không tự xóa output v2, và reprocess events có thể tạo output mới. Lập chính sách schemaVersion/consumer compatibility và không xóa artifacts phục vụ audit ngoài retention.

## 27. Troubleshooting theo dấu hiệu

| Triệu chứng | Nguyên nhân có thể | Kiểm tra |
|---|---|---|
| Upload OSS thành công nhưng không có FC logs | Rule/trigger disabled, region không hỗ trợ, event type sai | EventBridge Event Tracing, FC triggers |
| EventBridge có event nhưng không deliver | Target role/permission/region/target version sai | Rule target/delivery error |
| Upload xong ngay mà không thấy trigger | Trigger chưa active hoặc event delay | Chờ theo tài liệu, kiểm trace |
| Output tự sinh vô hạn | Rule nghe cả processed/ | Prefix filter + code guard, tạm disable |
| FC lỗi import oss2 | Dependency thiếu hoặc package sai | Build ZIP/layer/runtime |
| FC AccessDenied khi đọc input | Execution role scope sai, KMS policy | RAM/OSS audit, validate region |
| FC 404 input | Key sai, object bị xóa/overwrite | CloudEvent key, HEAD/versions |
| FC lỗi UTF-8/CSV | Invalid input | Parser log, quarantine |
| FC timeout | File quá lớn, IO chậm, concurrency | Size/time metrics, memory |
| JSON sai tổng tiền | Dùng float/locale, duplicate row | Decimal tests, schema |
| FC nhận event nhiều lần | Retry/replay hoặc rules trùng | Event ID, outputKey, rule list |
| Output bị ghi đè ngoài ý muốn | Dùng output name thiếu hash/generation | Deterministic key + immutable input |
| SLS không có log | Log project/role/config/region sai | FC logging integration |
| DLQ đầy | Lỗi lặp, chưa có owner xử lý | Retry logs, replay runbook |
| CSV .CSV không trigger | Suffix filter .csv có phân biệt chữ hoa | Chuẩn hóa naming contract |
| Upload bằng multipart không trigger | Chọn event Initiate/UploadPart thay vì Complete | Event types và logs |
| Target FC chạy nhưng EventBridge báo delivered | Async invoke đã nhận, execution sau đó thất bại | Kiểm FC async task/metrics |
| Processed JSON được public | Bucket ACL/authorization sai | Kiểm OSS policy và signed download |
| Chi phí bất thường | Loop, retries, quá nhiều logs, multipart parts | Billing/EventBridge/FC/OSS metrics |

Khi xử lý incident: **quan sát → phân loại → xác minh nguyên nhân → thay đổi tối thiểu → thử lại bằng event thật → kiểm business result**.

## 28. Bài lab có hướng dẫn từng bước

### Pha A — Khởi tạo

1. Chọn region hỗ trợ đủ OSS, EventBridge, FC theo console/tài liệu.
2. Tạo private bucket lab.
3. Chọn naming convention incoming/ và processed/v1/.
4. Tạo RAM execution role với quyền tối thiểu.
5. Tạo Function Compute Python 3.12 Event Function.
6. Gắn log SLS và environment variables.
7. Deploy index.py và package oss2.
8. Test handler parser bằng dữ liệu CSV hợp lệ.

**Điều kiện qua pha:** Function được deploy, import SDK thành công, không có static keys, IAM review PASS.

### Pha B — Nối sự kiện

1. Tạo **EventBridge-based OSS trigger**, không phải native OSS trigger.
2. Chọn bucket lab, prefix incoming/, suffix .csv.
3. Chọn PutObject và CompleteMultipartUpload.
4. Chọn CloudEvents + Complete Event, object format tương thích handler.
5. Kiểm target FC và version/alias.
6. Kiểm event rule sinh ra, không có rule trùng.
7. Cấu hình retry/DLQ trong khả năng giao diện sản phẩm.
8. Kiểm trigger enabled và đã qua thời gian activation.

**Điều kiện qua pha:** Rule filter đúng và không có đường trigger output → input.

### Pha C — Happy path

1. Upload CSV 3 dòng như phần 5.
2. Ghi thời gian upload và object key.
3. Kiểm EventBridge matched event và FC invocation.
4. Xác minh JSON ở processed/v1/.
5. Kiểm rowCount=3, totalAmount=15.75, books=12.75, stationery=3.00.
6. Ghi latency từ upload đến output sẵn sàng.
7. Kiểm không sinh invocation lặp do output.
8. Lưu log metadata đã redact và screenshot evidence.

**Điều kiện qua pha:** Output chính xác, không có lỗi security hoặc loop.

### Pha D — Negative tests

| Test case | Cách thử an toàn | Kỳ vọng |
|---|---|---|
| Tệp .txt | Upload incoming/demo.txt | Rule không kích hoạt |
| Tệp .csv ở output prefix | Upload processed/demo.csv | Không kích hoạt |
| Wrong bucket | Upload bucket test khác được phép | Không kích hoạt |
| CSV thiếu amount | Upload incoming/invalid.csv | Function validation fail, retry/DLQ theo config |
| Duplicate row ID | File test lặp ID | Không tạo kết quả sai |
| Oversized file | File giả lớn hơn 2 MiB trong lab | Bị từ chối bởi code |
| Duplicate event | Test Function cùng CloudEvent 2 lần | Cùng output key, không double business effect |
| Multipart complete | Upload mẫu qua multipart SDK đã cho phép | Trigger đúng CompleteMultipartUpload |
| Network/permission error | Môi trường lab chuyên biệt, không đổi production role | Error được ghi và alert |
| Backlog | Burst có rate limit/guardrail | Không mất events, không vượt quota |

Không cố tình làm hỏng RAM role/registry của tài khoản chung để thử negative test. Với lỗi network/permission, có thể dùng mock hoặc lab isolate.

### Pha E — Resilience

1. Tái gửi cùng CloudEvent và so sánh output.
2. Quan sát total invocations và số lần PUT bị lặp.
3. Thử một CSV invalid và kiểm trạng thái retry/DLQ.
4. Sửa lỗi hoặc sửa file bằng **key mới** rồi reprocess.
5. Kiểm output schemaVersion và sourceSha256.
6. Giả lập burst 50–100 file theo budget lab, quan sát p95 duration.
7. Bảo đảm concurrency/timeout nằm trong guardrails.
8. Báo cáo race/idempotency gaps và phương án hoàn thiện.

### Pha F — Cost và cleanup

1. Xem usage/billing theo OSS, EventBridge, FC, SLS/DLQ.
2. Ước lượng cost per valid processed file.
3. Xác định TTL của input, output và logs theo policy.
4. Export evidence không chứa data nhạy cảm.
5. Disable trigger/rule trước khi dọn nếu cần tránh invocations mới.
6. Dọn **chỉ** tài nguyên lab do nhóm tạo, sau khi owner xác nhận.
7. Xác minh không còn tính phí resource lab không cần thiết.

## 29. Mẫu acceptance report

~~~yaml
capstone:
  title: OSS-EventBridge-FC file pipeline
  service: CLOUD_PROVIDERS_ALIBABA
  environment: lab
  region: ap-southeast-1
  inputPrefix: incoming/
  outputPrefix: processed/v1/
  pipelineVersion: v1
  targets:
    maxInputMiB: 2
    maxRows: 10000
    preventTriggerLoop: true
    noStaticAccessKeys: true
    eventIdempotency: final-state-deterministic
    invalidEventsTracked: true
  validation:
    validCsvSummary: PENDING
    prefixSuffixFilter: PENDING
    retryAndDlq: PENDING
    duplicateDelivery: PENDING
    ramLeastPrivilege: PENDING
    monitoring: PENDING
    costReview: PENDING
  measured:
    uploads: null
    successfulOutputs: null
    failedEvents: null
    p95ProcessingMs: null
    averageCostPerFile: null
  notes: "Mẫu đề bài, không phải kết quả chạy cloud thực tế"
  owner: capstone-team
  decision: NOT_YET_VERIFIED
~~~

Chỉ chuyển decision sang PASS khi các phép thử đã được thực hiện và có bằng chứng. **Không gán số giả** cho measured để tạo cảm giác đã triển khai.

## 30. Rubric chấm capstone

| Tiêu chí | Trọng số | Đạt điểm tối đa khi |
|---|---:|---|
| Kiến trúc và event flow | 15% | Giải thích đúng OSS EventBridge FC, serving/data path và anti-loop |
| Cấu hình OSS + EventBridge | 15% | Filter bucket/prefix/suffix/type chính xác, tránh duplicate rules |
| Function và xử lý dữ liệu | 20% | Parser/Decimal/schema/size guard đúng, output deterministic |
| Bảo mật RAM/OSS | 15% | Không static keys, private bucket, scoped execution role |
| Idempotency, retry, DLQ | 15% | Test trùng và lỗi, có phân biệt lỗi vĩnh viễn/tạm |
| Quan sát và xử lý sự cố | 10% | Event tracing, FC logs, SLI và runbook |
| Chi phí và vận hành | 5% | Cost drivers, budget, concurrency, retention |
| Báo cáo/bằng chứng | 5% | Mô tả test thật, gaps, điều kiện PASS/FAIL rõ |

**Tổng: 100%.** Có thể chấm mức hoàn thành cơ bản khi pipeline chạy đúng, nhưng để đạt mức tốt phải có bảo mật, khả năng replay và chứng cứ độ tin cậy. Những lỗi nghiêm trọng như public bucket không cần thiết, static root AccessKey hoặc trigger loop không kiểm soát là lỗi blocker dù code parser cho ra số đúng.

## 31. Câu hỏi tự kiểm tra

1. EventBridge truyền toàn bộ file CSV hay chỉ metadata sự kiện?
2. Vì sao phải tạo prefix incoming/ và processed/ riêng?
3. Native OSS trigger khác EventBridge-based OSS trigger ở đâu?
4. CloudEvents có những field nào giúp trace?
5. Tại sao không nghe InitiateMultipartUpload khi chỉ muốn xử lý file hoàn chỉnh?
6. Khi dùng multipart upload, event type hoàn tất là gì?
7. Vì sao bật trigger không đảm bảo event tới FC ngay cùng mili giây?
8. Nếu FC ghi output vào cùng bucket, cơ chế nào ngăn vòng lặp?
9. Tại sao event ID chưa đủ làm idempotency key nghiệp vụ?
10. ETag có luôn bằng MD5 của toàn object không?
11. Khi một object key bị overwrite giữa HEAD và GET, cơ chế If-Match giúp gì?
12. Nếu một event cũ đến sau overwrite, còn có rủi ro nào?
13. Vì sao immutable input key là một nguyên tắc quan trọng?
14. Python 3.12 FC lấy temporary STS credentials ở đâu theo tài liệu?
15. Quyền EventBridge invoke khác quyền function đọc OSS như thế nào?
16. Vì sao không cấp oss:* cho function?
17. Tại sao Decimal tốt hơn float khi tổng hợp tiền?
18. Giới hạn 2 MiB trong code mẫu giải quyết rủi ro gì, chưa giải quyết rủi ro gì?
19. Nếu function async được acknowledge nhưng execution thất bại, phải kiểm log/queue nào?
20. DLQ có tự chứa toàn bộ nội dung CSV để restore không?
21. Vì sao retry mãi một CSV thiếu cột là vô ích?
22. Một file hợp lệ xử lý hai lần có thể gây ra loại chi phí nào?
23. Nếu cần gửi email từ output, cần bổ sung gì để tránh email trùng?
24. Vì sao không ghi raw CSV vào SLS logs?
25. Nếu output count giảm nhưng OSS upload count vẫn tăng, phải xem những lớp nào?
26. Lưu một triệu object nhỏ có thể gây vấn đề chi phí gì?
27. Spring Boot nên trả kết quả upload ra sao nếu pipeline còn chạy bất đồng bộ?
28. Vì sao cần version schema khi nâng cấp logic xử lý?
29. Khi nào nên dùng queue trung gian hoặc hệ thống ETL thay cho FC đọc toàn file?
30. Những bằng chứng tối thiểu nào chứng minh capstone đã hoàn thành?

## 32. Mở rộng dự án sau khi hoàn thành

### 32.1. Tách thành hai Functions

- Function 1: metadata validation, antivirus/safe content scan theo công cụ phê duyệt.
- Function 2: aggregate/transform, ghi output.
- Dùng EventBridge rules hoặc queue để phối hợp và tránh pipeline quá tải.

### 32.2. Lưu trạng thái vào database

Thêm Tablestore/RDS metadata:

~~~text
upload_id
tenant_id
object_key
object_generation
processor_version
status
result_object_key
attempt_count
created_at
updated_at
~~~

Thiết kế atomic claim/conditional update để không duplicate side effects. Đây là một bài toán khác với chỉ lưu JSON deterministic.

### 32.3. Chuyển đổi ảnh hoặc PDF

Thay CSV parser bằng chuyển ảnh thumbnail, trích metadata PDF hoặc virus scan, nhưng phải quản lý memory/timeouts, phần mềm xử lý file độc hại và sandbox. Không chạy thư viện xử lý file không tin cậy với quyền rộng.

### 32.4. GitOps/ROS/Terraform

Quản lý OSS bucket, RAM role, FC function, EventBridge rule, SLS và alerts bằng IaC. Chọn rõ nguồn quản lý trigger để không tạo duplicate rule khi triển khai lại.

### 32.5. Batch replay

Dùng inventory object + job queue thay vì bắn hàng triệu Test Function invocations đồng thời. Cần checkpoint, rate limiting, manifest xử lý và dedup state.

## 33. Checklist bàn giao vận hành

| Nhóm | Bằng chứng cần có |
|---|---|
| Architecture | Sơ đồ OSS → EventBridge → FC → OSS |
| Region | Đã kiểm đúng hỗ trợ OSS EventBridge, FC |
| Bucket | Private, naming/retention, input/output prefix |
| Event rules | Đúng type/prefix/suffix, không duplicate |
| Function | Handler/runtime/dependencies/env đúng |
| RAM | Execution role chỉ có scoped Get/Put |
| Temporary credentials | Không có static AccessKey |
| Input validation | Schema, bytes, rows, money, key |
| Idempotency | Duplicate/stale event test |
| Anti-loop | processed/ không kích hoạt rule |
| Retry/DLQ | Lỗi được phát hiện và có đường reprocess |
| Observability | Event tracing, FC logs, alerts |
| Cost | Storage/operations/compute/logs và budget |
| CI/CD | Test, release version/alias, rollback |
| Security | No PII/secrets in logs/output công khai |
| Operations | Runbook, owner, RTO/SLO xử lý |
| Evidence | Báo cáo đo thực tế và video/screenshots đã redact |
| Cleanup | Kế hoạch dọn tài nguyên lab an toàn |

## 34. Kết luận

Capstone **“Tạo pipeline xử lý tệp bằng OSS, EventBridge và Function Compute”** kết nối ba thành phần chủ đạo của một kiến trúc event-driven trên Alibaba Cloud:

- **OSS** làm kho lưu trữ tệp và nguồn sự kiện.
- **EventBridge** định tuyến theo event pattern, đưa các upload phù hợp tới target.
- **Function Compute** thực hiện xử lý theo nhu cầu và tạo artifact có thể truy xuất.

Một pipeline đạt chất lượng không chỉ có output JSON đúng. Nó còn phải **lọc sự kiện đúng, tránh vòng lặp, bảo vệ credentials/dữ liệu, chịu được duplicate/retry, có cách xử lý lỗi, quan sát được latency và kiểm soát chi phí**.

Sau khi thực hành, học viên phải có kiến trúc, source handler, rule/trigger configuration, test cases, kết quả thật, runbook và cost report. Những yêu cầu này tạo nền tảng để mở rộng sang xử lý ảnh, tài liệu, ETL batch hoặc tích hợp ứng dụng Spring Boot theo kiến trúc serverless an toàn.

## Tài liệu tham khảo

1. [Alibaba Cloud EventBridge — OSS events](https://www.alibabacloud.com/help/en/eventbridge/user-guide/oss-events): loại event, schema và danh sách region hỗ trợ.
2. [Alibaba Cloud Function Compute — Configure EventBridge-based OSS trigger](https://www.alibabacloud.com/help/en/functioncompute/configure-an-eventbridge-based-oss-trigger): filter prefix/suffix, CloudEvents, chống vòng lặp.
3. [Alibaba Cloud Function Compute — Overview of cloud product event triggers](https://www.alibabacloud.com/help/en/functioncompute/cloud-product-event-triggers-overview): cloud event triggers và EventBridge.
4. [Alibaba Cloud EventBridge — Event targets overview](https://www.alibabacloud.com/help/en/eventbridge/user-guide/event-target-overview): Function Compute và các targets khác.
5. [Alibaba Cloud EventBridge — Manage event rules](https://www.alibabacloud.com/help/en/eventbridge/user-guide/manage-event-rules): tạo filter/routing rules.
6. [Alibaba Cloud EventBridge — Route events to Function Compute](https://www.alibabacloud.com/help/en/eventbridge/user-guide/route-events-to-function-compute): Object/ObjectList, sync/async invocation và transformation.
7. [Alibaba Cloud EventBridge — Retry policies and dead-letter queues](https://www.alibabacloud.com/help/en/eventbridge/user-guide/retry-and-dead-letter): delivery retry và DLQ.
8. [Alibaba Cloud Function Compute — Create an event-triggered function](https://www.alibabacloud.com/help/en/functioncompute/creating-an-event-function): runtime, role, config.
9. [Alibaba Cloud Function Compute — Python handlers](https://www.alibabacloud.com/help/en/functioncompute/event-handlers-1-1): handler signature và Python 3.12 temporary credentials.
10. [Alibaba Cloud Function Compute — Context](https://www.alibabacloud.com/help/en/functioncompute/contexts): request ID, runtime differences.
11. [Alibaba Cloud Function Compute — Process OSS upload events](https://www.alibabacloud.com/help/en/functioncompute/use-event-functions-to-handle-oss-file-upload-events): end-to-end sample.
12. [Alibaba Cloud Function Compute — Grant event source permissions](https://www.alibabacloud.com/help/en/functioncompute/grant-an-event-source-permissions-to-access-function-compute-1): invocation authorization.
13. [Alibaba Cloud Function Compute — Async invocation overview](https://www.alibabacloud.com/help/en/functioncompute/async-invocation-overview): retry/result/async execution considerations.
14. [Alibaba Cloud OSS — API reference](https://www.alibabacloud.com/help/en/oss/developer-reference/api-overview): object lifecycle, GetObject, PutObject và HEAD.
15. [Alibaba Cloud OSS — Regions and endpoints](https://www.alibabacloud.com/help/en/oss/user-guide/regions-and-endpoints): endpoint nội bộ theo region.
16. [Alibaba Cloud RAM — Overview](https://www.alibabacloud.com/help/en/ram/product-overview/what-is-ram): scoped roles/policies và principle of least privilege.
17. [Alibaba Cloud Simple Log Service](https://www.alibabacloud.com/help/en/sls/): lưu và phân tích logs.
18. [CloudEvents Specification](https://github.com/cloudevents/spec): khái niệm source/type/id/data và event envelope.
