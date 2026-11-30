# Event notification và xử lý object theo sự kiện trên Alibaba Cloud OSS

Trong module **CLOUD_PROVIDERS_ALIBABA**, người học xây dựng và vận hành ứng dụng trên Alibaba Cloud bằng tài khoản, RAM, VPC, ECS, OSS, cơ sở dữ liệu, container, serverless và tích hợp sự kiện. Một quy trình upload file thực tế không dừng ở việc lưu thành công một object: hệ thống còn phải **xác minh định dạng, kiểm tra an toàn, tạo thumbnail, chuyển mã video, trích metadata, cập nhật trạng thái ứng dụng và phát thông báo**. Làm mọi việc ngay trong HTTP request upload khiến thời gian phản hồi dài, dễ timeout và khó mở rộng.

**OSS event notification** giúp ứng dụng phản ứng khi một thao tác trên object xảy ra. Thay vì liên tục quét cả bucket để hỏi “có file mới chưa?”, ta cấu hình loại sự kiện, phạm vi object key và đích nhận. Sự kiện được chuyển đến **Simple Message Queue (SMQ, trước đây là MNS)**, **Function Compute** hoặc **EventBridge** theo cơ chế tích hợp được hỗ trợ. Worker/serverless function nhận sự kiện, kiểm tra object và thực hiện công việc bất đồng bộ.

> **Nguyên tắc trung tâm:** event là **tín hiệu một thao tác OSS đã xảy ra**, không tự bảo đảm nội dung file an toàn, không tự cấp quyền đọc object và không phải cơ chế giao dịch exactly-once. Hệ thống cần **lọc đúng event hoàn tất upload, idempotency, retry, kiểm tra trạng thái hiện tại và bảo vệ dữ liệu**.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **event producer**, **event notification rule**, **consumer**, **queue**, **trigger**, **retry** và **dead-letter queue (DLQ)**.
2. Chọn đúng các sự kiện **ObjectCreated**, **ObjectRemoved**, **ObjectModified**, **ObjectDownloaded** và **ObjectReplication** theo nghiệp vụ.
3. Giải thích vì sao `ObjectCreated:*` có thể kích hoạt xử lý nhiều lần trong một lần multipart upload; khi nào dùng `PutObject`, `PostObject` và `CompleteMultipartUpload`.
4. Cấu hình **OSS → SMQ queue** hoặc **OSS → Function Compute**, so sánh native OSS trigger và EventBridge-based OSS trigger.
5. Sử dụng **prefix/suffix** để lọc object và ngăn vòng lặp xử lý khi function ghi file đầu ra vào OSS.
6. Đọc **OSS event payload** hoặc **EventBridge CloudEvents**, nhận biết bucket, key, thời gian, event type và request ID.
7. Thiết kế quy trình xử lý upload **at-least-once + idempotent** bằng job key, checkpoint, retry, DLQ và trạng thái trong database.
8. Thực hành tạo thumbnail/metadata với Function Compute, theo dõi log và kiểm thử upload thường, multipart, overwrite, lỗi, sự kiện trùng.
9. Kiểm soát quyền RAM, private bucket, chi phí request/function/queue và khả năng quan sát end-to-end.

## 2. Vì sao cần xử lý object theo sự kiện?

### 2.1. So sánh xử lý đồng bộ và bất đồng bộ

**Cách đồng bộ:** browser upload video tới backend; backend nhận toàn bộ bytes, phân tích codec, trích thumbnail, scan nội dung, ghi database rồi mới trả response. Với video lớn, thời gian thực thi có thể dài, request thất bại phải lặp lại, hệ thống API dễ bị cạn CPU hoặc connection.

**Cách theo sự kiện:** backend chỉ xác thực quyền và cấp URL/STS upload, browser tải trực tiếp lên OSS, OSS phát sự kiện khi thao tác phù hợp thành công, worker xử lý ở nền. Browser nhận **upload completed** sớm, sau đó theo dõi `PROCESSING → READY` trong API ứng dụng.

~~~mermaid
sequenceDiagram
  participant U as Browser
  participant API as Backend ứng dụng
  participant OSS as OSS private bucket
  participant Q as SMQ queue
  participant W as Worker/Function
  participant DB as Database
  U->>API: Xin quyền upload
  API->>DB: Tạo asset PENDING + object key dự kiến
  API-->>U: Signed upload URL hoặc STS ngắn hạn
  U->>OSS: Upload object
  OSS-->>U: Thành công
  OSS-->>Q: Event ObjectCreated phù hợp
  Q->>W: Giao notification
  W->>OSS: Đọc/kiểm tra object
  W->>OSS: Ghi variant hoặc artifact
  W->>DB: Chuyển READY / FAILED idempotent
  W-->>Q: ACK/delete message sau commit
  U->>API: GET /assets/{id}/status
  API-->>U: READY + URL đọc được cấp quyền
~~~

**Hai mốc hoàn tất khác nhau:** OSS trả **upload thành công** nghĩa là object đã được ghi theo thao tác API, **không** có nghĩa antivirus, thumbnail hoặc kiểm duyệt đã hoàn thành. Frontend nên thể hiện rõ hai trạng thái.

### 2.2. Event không phải nội dung object

Notification thường mang **bucket, object key, event type, timestamp, size, ETag, Region, request ID**, không chứa toàn bộ ảnh/video. Consumer phải dùng SDK/API **GetObject/HeadObject** với danh tính được cấp quyền để tải hoặc đọc metadata khi cần.

Đừng ghi AccessKey vào event để “worker tiện đọc file”. Event có thể đi qua queue và log; credential phải do **RAM role/STS** cung cấp. Nếu worker xử lý thông tin cá nhân, cả queue, log và artifact đều phải tuân thủ chính sách lưu trữ và quyền truy cập tương ứng.

### 2.3. Những tình huống phổ biến

| Tình huống | Event đầu vào thường chọn | Công việc tiếp theo |
| --- | --- | --- |
| Người dùng upload avatar | `ObjectCreated:PutObject` hoặc `PostObject` | Kiểm tra định dạng, tạo thumbnail/WebP, ghi database |
| Upload video lớn bằng multipart | `ObjectCreated:CompleteMultipartUpload` | Kiểm tra file hoàn chỉnh, chuyển mã, tạo manifest |
| Copy object sang prefix công khai | `ObjectCreated:CopyObject` | Làm mới index, đo metadata, kiểm tra chính sách |
| Xóa object | `ObjectRemoved:DeleteObject` / `DeleteObjects` theo hỗ trợ | Cập nhật index, ghi audit, xử lý tombstone |
| Thay metadata | `ObjectModified:UpdateObjectMeta` | Cập nhật thông tin tìm kiếm/cache |
| Chuyển storage class theo lifecycle | `ObjectModified:ChangeStorageClass` | Kiểm tra quy tắc truy xuất và chi phí |
| Nhân bản bucket | `ObjectReplication:ObjectCreated` hoặc tương ứng | Đồng bộ metadata ở đích nếu cần |
| Restore Cold Archive/Deep Cold Archive | `ObjectRestore:FinishRestore` | Khởi chạy bước xử lý sau restore |
| Theo dõi lượt tải | `ObjectDownloaded:GetObject` nếu cần và được hỗ trợ | Audit/analytics; phải thiết kế chi phí vì tần suất lớn |

Tên cụ thể và sự hỗ trợ tùy **cơ chế notification, trigger, Region và phiên bản sản phẩm**. Không mặc định rằng mọi event trong bảng đều xuất hiện ở mọi đích nhận.

## 3. Event taxonomy: thao tác nào tạo sự kiện?

### 3.1. Các sự kiện ObjectCreated quan trọng nhất

| Event | Khi nào xảy ra? | Có nên bắt đầu xử lý **toàn bộ object mới**? |
| --- | --- | --- |
| `ObjectCreated:PutObject` | Upload bằng API PutObject thành công | **Có**, nếu ứng dụng sử dụng PutObject |
| `ObjectCreated:PostObject` | Upload thành công qua form POST | **Có**, nếu dùng PostObject |
| `ObjectCreated:CopyObject` | Copy một object | Tùy nghiệp vụ; có thể cần xử lý object được copy |
| `ObjectCreated:AppendObject` | Ghi thêm vào appendable object | Cẩn thận: mỗi lần append không chắc là file đã hoàn tất |
| `ObjectCreated:InitiateMultipartUpload` | **Khởi tạo** multipart upload | **Không**: chưa có object hoàn chỉnh |
| `ObjectCreated:UploadPart` | Upload một part | **Không**: part chưa ghép thành object |
| `ObjectCreated:UploadPartCopy` | Copy một part | **Không**: chưa ghép hoàn chỉnh |
| `ObjectCreated:CompleteMultipartUpload` | Kết thúc multipart, ghép parts thành object | **Có**, đây là điểm hoàn tất của multipart upload |
| `ObjectCreated:PutSymlink` | Tạo symlink object | Không mặc định: cần giải quyết đích symlink và chính sách |
| `ObjectCreated:*` | Toàn bộ nhóm ObjectCreated, cả các bước multipart | **Không nên** dùng bừa bãi cho xử lý “một file hoàn chỉnh = một job” |

**Ví dụ:** upload một video qua multipart với 1 lần `InitiateMultipartUpload`, 3 lần `UploadPart` và 1 lần `CompleteMultipartUpload` có thể phát **năm event** trong nhóm `ObjectCreated:*`. Nếu function lắng nghe wildcard và cố xử lý như năm file riêng biệt, kết quả là nhiều lần tải file, race condition và chi phí thừa. Với pipeline chỉ nhận file đã hoàn tất, nên chọn ba loại tương ứng **PutObject + PostObject + CompleteMultipartUpload**, và bổ sung `CopyObject` khi nghiệp vụ cần. Việc chọn đúng event **giảm các lần kích hoạt do nhiều bước upload**, nhưng **không thay thế idempotency** để chịu được việc thông báo lặp hoặc retry.

### 3.2. Xóa và phiên bản object

Xóa trên OSS có nhiều ngữ nghĩa:

- **DeleteObject**: xóa theo key hoặc version theo cách gọi API.
- **DeleteObjects**: xóa nhiều object.
- **Bucket bật versioning**: xóa key **không chỉ định version ID** thường tạo **delete marker**, không giống xóa vĩnh viễn dữ liệu một phiên bản cụ thể. Loại thông báo có thể khác hoặc **không phát ObjectRemoved:DeleteObject** trong trường hợp tạo delete marker theo tài liệu Function Compute.
- **Lifecycle/replication**: những thay đổi do dịch vụ tự thực hiện có thể tạo event thuộc nhóm khác; cần chọn event tương ứng và xác thực rằng chúng được hỗ trợ ở đích nhận.

Nếu nhận event xóa mà lập tức xóa record DB, có thể gây mất thông tin khi chỉ là delete marker hoặc khi có một object version mới được upload cùng key. Thiết kế **tombstone/version-aware reconciliation** trước khi ghi thay đổi không đảo ngược.

### 3.3. Lọc event ở đúng nguồn

Chọn sự kiện theo **phương pháp upload thực tế** chứ không chỉ theo đuôi file. Ví dụ app mobile dùng PUT thì chỉ nghe PostObject sẽ không có notification; công cụ upload bằng multipart có thể chỉ tạo event hoàn tất là `CompleteMultipartUpload`. Trước khi chốt rule, hãy thử **đúng SDK/công cụ upload mà ứng dụng sẽ dùng**.

## 4. Ba cách tích hợp OSS events

### 4.1. OSS Event Notification → SMQ queue hoặc HTTP endpoint

Với cơ chế thông báo OSS qua **SMQ (Simple Message Queue, trước đây là MNS)**:

~~~mermaid
flowchart LR
  OSS["OSS bucket: uploads/"] --> RULE["Event Notification Rule"]
  RULE --> SMQ["SMQ event/topic + subscription"]
  SMQ --> Q["SMQ queue hoặc HTTP endpoint"]
  Q --> W["Worker trên ECS/ACK/Function"]
  W --> DB["DB trạng thái"]
  W --> DEST["OSS processed/"]
  DLQ["DLQ/failed-job store"] -.-> W
~~~

Bạn chọn **Event Type**, phạm vi object theo **Prefix/Suffix** và **Endpoint**. SMQ chuyển notification đến hàng đợi hoặc HTTP endpoint theo rule/subscription. Consumer có thể là một worker lâu dài trên ECS/ACK hoặc function được kích hoạt ở lớp tích hợp khác.

**Ưu điểm:** queue đệm tải, worker chủ động kiểm soát concurrency, retry và tiến độ; phù hợp xử lý lâu hoặc cần bảo đảm job có thể chạy lại. **Chi phí:** có phí SMQ và tài nguyên worker, cần quản trị queue/topic/subscription, timeout, số lần retry và DLQ.

Theo tài liệu OSS Event Notification cập nhật 23/09/2026, notification có thể không gửi thành công đến SMQ; OSS có cơ chế phản hồi `x-oss-event-status` (Base64) để kiểm tra tình trạng gửi sự kiện khi API hỗ trợ. **Không xem upload success tự động là bằng chứng consumer đã nhận được notification.**

### 4.2. OSS native trigger → Function Compute

Với **native OSS trigger** trong Function Compute:

- Tạo một function xử lý event.
- Chọn loại trigger **OSS**, bucket nguồn, event type, object prefix/suffix và vai trò dịch vụ cần thiết.
- Function được gọi khi event phù hợp xảy ra.
- Function và bucket phải ở **cùng Region**; **native trigger tối đa 10/bucket** theo tài liệu hiện hành.
- Một native trigger hỗ trợ **một prefix và một suffix**; không hỗ trợ **regular expression** hoặc wildcard trong chuỗi prefix/suffix.
- Các cấu hình native cùng bucket có **vùng khớp sự kiện trùng lấn** có thể bị từ chối nhằm tránh cùng một event gọi nhiều trigger native. Muốn nhiều workflow cùng nhận một event, cân nhắc EventBridge.

~~~mermaid
flowchart LR
  U["Upload source/photo.jpg"] --> OSS["OSS bucket"]
  OSS -->|"Native OSS trigger: source/ + .jpg"| FC["Function Compute"]
  FC -->|"GetObject → resize"| OBJ["OSS processed/photo.webp"]
  FC -->|"Ghi trạng thái"| DB["RDS / metadata"]
  OBJ -.->|"Output không khớp prefix source/"| OSS
~~~

**Ưu điểm:** không cần quản lý máy chủ worker cố định, dễ tạo pipeline xử lý nhẹ. **Giới hạn:** concurrency/timeout/function memory và quota cần đo; job quá dài hoặc cần replay/điều phối nhiều bước có thể phù hợp hơn với queue và workflow engine.

### 4.3. EventBridge-based OSS trigger → Function Compute hoặc downstream

**EventBridge-based OSS trigger** phù hợp khi cần nhiều prefix/suffix, routing linh hoạt, nhiều consumer hoặc xử lý khác Region theo tính năng hỗ trợ.

Theo tài liệu Function Compute cập nhật 15/04/2026:

- Hỗ trợ **nhiều** giá trị prefix và suffix trên một trigger, nhưng không dùng **regex/fuzzy matching** cho prefix/suffix.
- Cho phép nhiều EventBridge triggers có cùng điều kiện mà không bắt buộc semantic uniqueness như native.
- Có thể mở rộng khi vượt hạn mức **10 native OSS triggers/bucket**; EventBridge-based OSS triggers có quota riêng (trang tài liệu hiện hành nêu tối đa **50**).
- Trigger EventBridge có thể cần khoảng **30 giây** sau khi tạo trước khi bắt đầu hoạt động.
- Có tùy chọn **Sync Invocation** hoặc **Async Invocation** và **Push Format** như **CloudEvents/RawData**; payload khác native OSS trigger.
- Có khả năng routing cross-region trong các phương án được hỗ trợ, cần thiết kế quyền, phí và data residency.

| Tiêu chí | OSS → SMQ | Native OSS → FC | EventBridge-based OSS → FC |
| --- | --- | --- | --- |
| Đích nhận | Queue/HTTP theo subscription | Function Compute | Function qua EventBridge, routing linh hoạt |
| Buffer/worker scaling | Queue đệm, worker kiểm soát | FC scale theo invocation/quota | EventBridge + FC theo thiết lập sync/async |
| Multiple consumers | Tạo nhiều subscriptions/routing theo cấu hình | Hạn chế vùng event trùng lấn | Dễ fan-out hơn qua rules/targets |
| Prefix/suffix | Rule theo nguồn, kiểm tra match rules | Một prefix và một suffix | Nhiều prefix/suffix, không regex |
| Region | Kiểm tra vùng OSS/SMQ hỗ trợ | Bucket và function **cùng Region** | Có phương án liên Region theo hỗ trợ |
| Payload | OSS event notification, có encoding tại SMQ | OSS event JSON `events[]` | CloudEvents hoặc RawData |
| Khi chọn | Batch lâu, retry/DLQ, throughput biến động | Chuyển đổi file nhẹ, pipeline đơn giản | Nhiều route, đa consumer, điều kiện phức tạp hơn |

Các quota khác nhau giữa **OSS Event Notification rules**, **native FC triggers** và **EventBridge triggers**; đừng lấy một giá trị của cơ chế này áp cho cơ chế khác. Kiểm tra quota/Region trong Console trước khi triển khai.

## 5. Định dạng payload: OSS notification và EventBridge CloudEvents

### 5.1. Một thông báo native OSS gồm gì?

OSS event notification dùng cấu trúc JSON có **mảng `events`**. Ví dụ dưới đây là payload **đã giải mã, rút gọn**, mang thông tin minh họa, không phải event có thật:

~~~json
{
  "events": [
    {
      "eventName": "ObjectCreated:CompleteMultipartUpload",
      "eventSource": "acs:oss",
      "eventTime": "2026-11-29T04:00:00.000Z",
      "eventVersion": "1.0",
      "oss": {
        "bucket": {
          "name": "learning-uploads-example",
          "arn": "acs:oss:ap-southeast-1:1234567890123456:learning-uploads-example",
          "ownerIdentity": "1234567890123456"
        },
        "object": {
          "key": "source/course-17/video-01.mp4",
          "size": 10485760,
          "eTag": "EXAMPLE-ETAG"
        },
        "ossSchemaVersion": "1.0",
        "ruleId": "example-rule-id"
      },
      "region": "ap-southeast-1",
      "requestParameters": {
        "sourceIPAddress": "192.0.2.15"
      },
      "responseElements": {
        "requestId": "EXAMPLE-REQUEST-ID"
      },
      "userIdentity": {
        "principalId": "example-principal"
      }
    }
  ]
}
~~~

**Cách hiểu từng trường:**

| Trường | Ý nghĩa | Dùng trong xử lý |
| --- | --- | --- |
| `events[]` | Một notification có thể chứa nhiều bản ghi | Xử lý **từng event**, không mặc định chỉ có `events[0]` |
| `eventName` | Loại thao tác, ví dụ `ObjectCreated:PutObject` | Lọc các thao tác mà pipeline hỗ trợ |
| `eventSource` | Nguồn sự kiện OSS `acs:oss` | Kiểm tra loại nguồn dữ liệu |
| `eventTime` | Thời gian xảy ra theo ISO 8601/UTC | Tracing, điều tra thứ tự, không dùng làm khóa duy nhất |
| `oss.bucket.name` | Bucket nguồn | Xác định đúng tài nguyên và quyền |
| `oss.object.key` | Object key | Đường dẫn logic cần xử lý, không phải local filesystem path |
| `oss.object.size` | Kích thước object | Kiểm tra giới hạn workload trước khi download |
| `oss.object.eTag` | ETag của object tại thao tác | Tín hiệu đối chiếu, **không luôn là MD5** |
| `oss.ruleId` | Rule đã phát thông báo | Truy vết rule/pipeline |
| `region` | Region của bucket | Tạo client OSS đúng endpoint/Region |
| `responseElements.requestId` | ID request OSS | Điều tra lỗi, correlation, không mặc định là event ID duy nhất |

Payload thực tế có thể còn trường `deltaSize`, `objectMeta`, `position`, `readFrom`, `readTo`, `xVars` và thông tin identity tùy thao tác. **Không bắt buộc mọi trường tùy chọn phải xuất hiện**. Consumer phải validate những trường cần thiết và bỏ qua trường mới chưa dùng một cách có kiểm soát.

### 5.2. Khi nhận qua SMQ, cần hiểu tầng mã hóa

Tài liệu OSS Event Notification mô tả notification payload ở **dạng JSON được Base64 encode**. Ngoài ra bản thân SMQ envelope còn có thông tin queue/topic và delivery. Tùy **SDK/đích push**, consumer có thể nhận:

1. Một SMQ message có trường chứa **Base64-encoded JSON** → giải mã Base64 rồi parse JSON.
2. Một chuỗi JSON đã được thư viện SMQ giải mã → parse trực tiếp.
3. Một callback HTTP có envelope riêng → trước hết xác thực/parse envelope và trích body đúng tài liệu.

**Không decode Base64 hai lần theo cảm tính.** Trong bước kiểm thử, log **chỉ metadata an toàn** của envelope và kiểm tra dữ liệu thực tế theo định dạng API/SDK đã chọn. Không in toàn bộ message nếu chứa tên file hoặc metadata nhạy cảm.

### 5.3. EventBridge: CloudEvents khác native JSON

Một EventBridge-based OSS trigger có thể dùng **CloudEvents**. Khái niệm ví dụ (các giá trị minh họa):

~~~json
{
  "specversion": "1.0",
  "source": "acs.oss",
  "type": "oss:ObjectCreated:PutObject",
  "subject": "acs:oss:ap-southeast-1:1234567890123456:learning-uploads-example/source/photo.jpg",
  "id": "example-event-id",
  "time": "2026-11-29T04:00:00.000Z",
  "datacontenttype": "application/json",
  "data": {
    "eventName": "ObjectCreated:PutObject",
    "eventSource": "acs:oss",
    "oss": {
      "bucket": { "name": "learning-uploads-example" },
      "object": { "key": "source/photo.jpg", "size": 12345 }
    },
    "region": "ap-southeast-1"
  }
}
~~~

**Điểm khác biệt:** CloudEvents đặt **`source`, `type`, `id`, `subject`** ở envelope, còn thông tin OSS thường nằm trong **`data`**. Một **native trigger** nhận kiểu `{"events": [...]}`. Với EventBridge **RawData**, cấu trúc đầu vào lại khác. Trước khi viết handler, phải chọn chính xác **Push Format** và dùng event mẫu từ sản phẩm/Region tương ứng.

Không dùng cùng một parser cho mọi trigger mà không có bước nhận dạng payload; tránh lỗi `KeyError: events` hoặc xử lý nhầm `data` thành danh sách. **Các event ví dụ nhằm minh họa schema, không phải contract bất biến**; có thể có extension fields, tên trường và nested structure khác nhau theo sự kiện/phiên bản.

### 5.4. Event payload không phải sự thật cuối cùng

Event `ObjectCreated:PutObject` mô tả hành động đã xảy ra ở thời điểm `T1`. Nếu một uploader khác **ghi đè cùng key** vào `T2` trước khi worker chạy ở `T3`, lệnh `GetObject(bucket, key)` có thể đọc **nội dung mới**, không phải nội dung của event cũ.

Để tránh xử lý sai version:

- Ưu tiên **object key bất biến**, ví dụ `source/asset-123/upload-uuid/original.jpg`.
- Nếu bucket bật **versioning**, dùng **version ID** tương ứng khi nó được cung cấp và quyền/API cho phép; nếu event không chứa version ID đáng tin, đối soát DB/generation trước khi xử lý.
- Dùng `HeadObject` để kiểm tra object hiện tồn tại, size/ETag/version khi phù hợp, nhưng **ETag không thay thế checksum nội dung được ứng dụng xác minh**.
- Tránh suy ra thứ tự cập nhật chỉ từ `eventTime` hoặc thời điểm message đến.
- Consumer xử lý delete/overwrite cần mô hình **generation**, tombstone hoặc trạng thái mong đợi, không thực thi lệnh hủy theo mọi event cũ.

## 6. Prefix/suffix filtering và chống vòng lặp trigger

### 6.1. Prefix và suffix là so khớp chuỗi

Một quy ước key:

~~~text
source/
  avatars/user-001/a.jpg
  avatars/user-002/b.png
  videos/course-17/intro.mp4
processed/
  avatars/user-001/a-160.webp
  avatars/user-002/b-160.webp
  videos/course-17/intro-thumbnail.jpg
quarantine/
  suspicious-file-id
~~~

Cấu hình trigger cho avatar:

| Trường | Giá trị ví dụ | Ý nghĩa |
| --- | --- | --- |
| Bucket | `learning-uploads-example` | Bucket đầu vào |
| **Object Prefix** | `source/avatars/` | Chỉ các key bắt đầu bằng chuỗi này |
| **Object Suffix** | `.jpg` | Chỉ các key kết thúc bằng `.jpg` |
| Event Type | `ObjectCreated:PutObject` hoặc thêm `PostObject`/`CompleteMultipartUpload` nếu dùng | Chỉ lúc upload phù hợp hoàn tất |
| Output Key | `processed/avatars/.../a-160.webp` | Nằm ngoài vùng lọc |

Prefix **không bắt đầu bằng dấu `/`**. Đây không phải đường dẫn hệ điều hành: `source/avatars/` là chuỗi đầu của **object key**, không phải thư mục có inode. Suffix cũng là chuỗi; `.jpg` **không** thay cho regex như `.*\.(jpg|jpeg)$`. Với nhiều đuôi `.jpg`, `.jpeg`, `.png`, cần nhiều trigger/rule hoặc EventBridge nhiều suffix theo giới hạn hỗ trợ.

**Ví dụ:** prefix `ab` khớp cả `ab/file.jpg` và `abc.jpg`, không khớp `a/b.jpg`. Vì vậy nên dùng `source/avatars/` có dấu `/` cuối khi muốn ranh giới logic rõ ràng.

### 6.2. Trigger loop gây hậu quả gì?

Nếu rule bắt mọi `ObjectCreated:*` trên toàn bucket, function nhận `source/a.jpg` rồi ghi `processed/a.webp`. Thao tác ghi output cũng tạo `ObjectCreated:PutObject`, function tiếp tục xử lý output, tạo `processed/processed/a.webp`... dẫn đến:

- **Vòng lặp đệ quy** tạo object mới và tiêu tốn invocation/function time.
- **Phí OSS PUT/GET, lưu trữ, SMQ/EventBridge** tăng mạnh.
- Có thể tạo hàng đợi/backlog và làm cạn quota concurrency.
- Khó xóa các artifact vì mỗi lần thao tác lại có thể kích hoạt event khác.

**Giải pháp:** dùng prefix nguồn hẹp và output prefix **không thể khớp**. Nếu cần nhiều bước, định nghĩa rõ:

~~~text
source/      -> validation / thumbnail creation
validated/   -> transcoding, nếu đây là stage tiếp theo
processed/   -> kết quả cuối, KHÔNG có trigger xử lý lại
errors/      -> artifact lỗi / dead-letter materialization, tránh trigger
~~~

Nếu phải ghi vào cùng prefix vì nghiệp vụ đặc biệt, dùng **marker metadata/state** và bộ lọc bổ sung bên trong consumer, nhưng không chỉ dựa vào kiểm tra trong code để phòng toàn bộ chi phí do trigger loop.

### 6.3. Native trigger có quy tắc chống trùng cấu hình

Với **native OSS triggers**, Alibaba Cloud có kiểm tra những tổ hợp **event type + prefix + suffix** trùng nhau hoặc giao nhau về phạm vi match. Một trigger lắng nghe `oss:ObjectCreated:*` có thể xung đột với trigger cụ thể `oss:ObjectCreated:PutObject` nếu phạm vi object trùng.

Muốn cùng một upload kích hoạt **hai xử lý độc lập** như tạo thumbnail và gửi event audit, tránh cố tạo hai native triggers chồng nhau; cân nhắc:

- Một native trigger **điều phối** rồi đưa hai công việc vào queue riêng; hoặc
- EventBridge-based OSS trigger/rule hỗ trợ fan-out; hoặc
- Thiết kế pipeline thành các **stage prefix** riêng.

Điểm cần nhớ: **native OSS trigger tối đa 10/bucket và một prefix/suffix**, còn EventBridge-based OSS trigger hỗ trợ nhiều prefix/suffix với hạn mức khác. Nếu vượt, **không** tạo hàng chục triggers cùng match cả bucket rồi phụ thuộc vào xử lý ở code.

## 7. Xử lý tin cậy: at-least-once, idempotency, retry và DLQ

### 7.1. Vì sao đúng event vẫn có thể bị xử lý lặp?

Ngay cả khi bạn chỉ nghe `CompleteMultipartUpload`, một hệ thống bất đồng bộ vẫn có thể có:

- Notification bị **gửi lặp** hoặc consumer nhận lại do retry.
- Worker xử lý thành công nhưng **chết trước khi ACK** queue.
- Hàm timeout, nền tảng gọi lại theo async retry policy.
- Hai message khác nhau cùng tham chiếu một object key do **overwrite/copy**.
- Một event cũ tới **sau** event mới khi message bị trì hoãn hoặc không bảo đảm thứ tự.

Vì vậy cần thiết kế **at-least-once delivery + idempotent processing**, không trông chờ exactly-once ở cấp toàn pipeline.

### 7.2. Mã định danh job không được chỉ dựa vào object key

Một đơn vị xử lý logic có thể được định danh bằng:

~~~text
operation = "image-thumbnail-v2"
bucket = "learning-uploads-example"
objectKey = "source/avatars/user-001/upload-uuid-456/a.jpg"
generation = "upload-uuid-456"  # do backend tạo, bất biến
processingKey = operation + ":" + bucket + ":" + objectKey + ":" + generation
~~~

Nếu dùng **bucket + key** mà key thường xuyên bị overwrite, event mới sẽ bị xem như trùng và bỏ mất công việc. Nếu chỉ dùng `requestId`, việc tạo event trùng hoặc gọi lại không nhất thiết map đúng một job nghiệp vụ. Hãy xác định **object identity/version** phù hợp với cơ chế upload và đặt khóa idempotency theo **tác vụ cần làm**.

### 7.3. State machine cho object pipeline

~~~mermaid
stateDiagram-v2
  [*] --> Pending: Backend cấp upload token/key
  Pending --> Uploaded: Upload hoàn tất / nhận event
  Uploaded --> Validating: Worker lấy quyền xử lý
  Validating --> Rejected: Sai định dạng / scan fail
  Validating --> Processing: File hợp lệ
  Processing --> Ready: Artifact + metadata commit thành công
  Processing --> Retryable: Lỗi tạm thời / timeout
  Retryable --> Processing: Retry có giới hạn + lease
  Retryable --> Failed: Hết retry budget
  Rejected --> [*]
  Failed --> DLQ: Chuyển kiểm tra thủ công
  Ready --> [*]
~~~

Một record metadata ví dụ:

| Trường | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| `assetId` | `asset-123` | Định danh file trong ứng dụng |
| `bucket` | `learning-uploads-example` | Bucket thực tế |
| `objectKey` | `source/avatars/.../a.jpg` | Key gốc bất biến |
| `sourceGeneration` | `upload-uuid-456` | Phân biệt các lần upload/overwrite |
| `state` | `PROCESSING` | Trạng thái hiện tại |
| `attempt` | `3` | Số lần thử |
| `workerLeaseUntil` | Timestamp | Hết hạn nếu worker chết |
| `outputKey` | `processed/avatars/.../a-160.webp` | Đích đã xử lý |
| `lastError` | `OSS_THROTTLED` | Lỗi xử lý gần nhất (không ghi secrets) |

### 7.4. Quy tắc commit và ACK

Với SMQ queue hoặc consumer tự quản:

1. Receive message và xác minh schema/source/bucket/key.
2. Đọc job record, kiểm tra event có thuộc upload/generation đang mong đợi.
3. **Claim lease** bằng conditional update, không xử lý đồng thời một asset trên nhiều worker nếu có thể.
4. Thực hiện scan/transform với **output key versioned** hoặc key theo job/attempt; không công khai file chưa kiểm chứng.
5. Upload output và xác nhận từ OSS; ghi metadata output, checksum và trạng thái `READY` bằng giao dịch/idempotent CAS.
6. Chỉ sau khi commit durable thành công mới **DeleteMessage/ACK** queue.
7. Nếu thao tác giữa chừng lỗi tạm thời, **không ACK như thành công**; để queue retry sau visibility timeout hoặc requeue an toàn.
8. Nếu lỗi vĩnh viễn hoặc hết retry budget, ghi `FAILED/REJECTED` và gửi DLQ/manual review; sau đó xử lý ACK theo chính sách để tránh retry vô tận.

**Race condition:** object đã xử lý xong và ghi DB `READY` nhưng worker chết trước ACK. Message sẽ quay lại; consumer mới thấy processingKey đã hoàn tất và **ACK ngay mà không tạo output lần hai**.

### 7.5. Retryable và non-retryable

| Loại lỗi | Ví dụ | Hành vi nên làm |
| --- | --- | --- |
| Tạm thời | OSS 5xx, network timeout, service throttling, FC temporary failure | Retry **exponential backoff + jitter**, có max attempts |
| Tạm thời nhưng cần giới hạn | DB lock, queue lease timeout, rate-limit | Retry có điều phối và metrics; tránh storm |
| Thiếu quyền | OSS 403 AccessDenied do policy sai | Báo lỗi cấu hình, sửa RAM; retry liên tục không tự giải quyết |
| Không tồn tại | `NoSuchKey` sau delete/overwrite | Đối soát generation và current state trước khi retry |
| Dữ liệu không hợp lệ | MIME/magic bytes sai, file quá lớn hoặc ảnh nén độc hại | `REJECTED`, không retry vô hạn |
| Code/contract lỗi | Schema event không hỗ trợ, exception deterministic | DLQ/alert, sửa handler rồi replay |
| Output đã có | Idempotency key `READY` | Bỏ qua xử lý lại, ACK an toàn |

**Không dùng DLQ như một bản sao lưu đầy đủ.** Nó chỉ giữ message/sự kiện thất bại theo retention. Input/output bền vững vẫn cần OSS và metadata DB. Thiết kế công cụ **replay có kiểm soát** từ DLQ hoặc bằng cách quét/đối soát object sau khi sửa lỗi.

## 8. Thiết kế thứ tự và cơ chế đối soát

### 8.1. Event đến trễ hoặc out-of-order

Giả sử cùng key `source/report.pdf`:

~~~text
T1: PutObject version/generation A
T2: PutObject version/generation B
T3: Consumer nhận event B trước
T4: Consumer mới nhận event A
~~~

Nếu consumer xử lý event A bằng GetObject theo key mặc định tại T4, nó có thể lấy **B**. Nếu ghi `READY(A)` đè lên `READY(B)` thì metadata sai.

Khuyến nghị:

- Chọn **immutable object key** cho mỗi upload, tạo bản mới thay vì overwrite cùng key.
- Nếu cần overwrite, sử dụng **bucket versioning** và lưu version ID/generation đáng tin.
- DB dùng **optimistic concurrency** hoặc generation-based compare-and-set; event cũ không thay state mới.
- Tại thời điểm xử lý, đối chiếu **HeadObject** và metadata ứng dụng. Nếu current object không còn khớp, đánh dấu event **stale** và bỏ qua/đối soát.
- Không dùng `eventTime` làm nguồn duy nhất xác định “event nào mới hơn”, vì clock, retry, delivery order và hoạt động nội bộ khác nhau.

### 8.2. Event notification không phải cơ chế backfill

Khi tạo notification rule, đừng mặc định OSS phát event cho **toàn bộ object đã tồn tại từ trước**. Để xử lý dữ liệu lịch sử:

1. Dùng **ListObjectsV2**, **OSS Inventory** hoặc công cụ quét có phân trang theo prefix.
2. Đối chiếu database với bucket/key/version, tạo backfill jobs riêng theo quota.
3. Không coi việc quét “list không còn thấy file” là bằng chứng file đã xóa ngay; xem versioning, delete marker và quyền.
4. Trong quá trình chạy song song backfill và live events, sử dụng **cùng khóa idempotency** để tránh xử lý hai lần.
5. Ghi watermark, số object đã duyệt, lỗi và retries; đừng chỉ dựa vào số lượng notification đã nhận.

### 8.3. Kiểm tra mất sự kiện bằng reconciliation định kỳ

Đường OSS → SMQ/EventBridge/Function không nên là nguồn sự thật duy nhất của dữ liệu nghiệp vụ. Đặt tác vụ đối soát ví dụ mỗi giờ hoặc theo SLO:

~~~text
for asset in database where state in (PENDING, UPLOADED, PROCESSING):
    head = OSS.HeadObject(asset.bucket, asset.objectKey)
    if head exists and durable processing record missing:
        enqueue_job_if_absent(asset.id, asset.generation)
    elif upload expired and object missing:
        mark_failed_or_expired(asset.id)
~~~

Đây là **mã giả**, không phải API chạy trực tiếp. Có thể kết hợp OSS Inventory cho khối lượng lớn để giảm chi phí `LIST`. Bằng cách này, khi một thông báo bị mất, hệ thống vẫn phát hiện object có tồn tại mà chưa được xử lý.

## 9. Thực hành A: OSS native trigger gọi Function Compute

Mục tiêu: upload ảnh vào bucket **private**, tạo notification cho Function Compute và ghi thumbnail sang prefix khác mà **không tạo trigger loop**.

### 9.1. Môi trường và quyền

| Thành phần | Giá trị mẫu |
| --- | --- |
| Region | `ap-southeast-1` (nếu tài khoản hỗ trợ) |
| Bucket | `learning-event-lab-2026-a7f3` (tên phải duy nhất) |
| ACL | Private; bật Block Public Access |
| Input key | `source/avatars/lab-user-001/a.jpg` |
| Output key | `processed/avatars/lab-user-001/a-160.webp` |
| Function | `oss-thumbnail-event-lab` |
| Native trigger | Event `PutObject, PostObject, CompleteMultipartUpload`; prefix `source/avatars/`; suffix `.jpg` |
| Service role | `AliyunOSSEventNotificationRole` |
| Execution role | OSS GetObject nguồn, PutObject đích, ghi log được phép |

**Native trigger đòi hỏi bucket và function cùng Region.** Bài lab không sử dụng ảnh cá nhân thật, không cấp full OSS admin và không đổi bucket thành public-read để code function tải được object.

### 9.2. Bước 1 — Chuẩn bị bucket/source

1. Trong OSS Console, tạo bucket thử mới tại Region phù hợp; xác nhận **Private**.
2. Chọn quy ước **`source/avatars/`** cho input và **`processed/avatars/`** cho output. Đây là prefix của object key; không cần tạo folder Linux.
3. Chuẩn bị JPG test hợp lệ và không nhạy cảm.
4. Cấp signed upload URL/STS từ backend với key do server sinh nếu muốn thử client trực tiếp.

### 9.3. Bước 2 — Tạo Function Compute

Trong **Function Compute Console → Functions**, tạo function dùng runtime hỗ trợ Python 3/Node.js. Khởi đầu với handler chỉ **parse và log số event**, chưa chạy xử lý ảnh. Sau đó bổ sung:

1. Đọc source từ OSS với **execution role**.
2. Kiểm tra signature/MIME thực, kích thước byte/pixel và metadata.
3. Tạo thumbnail WebP 160 × 160 bằng thư viện hoặc OSS Image Processing.
4. Ghi output vào `processed/avatars/...` và cập nhật metadata `READY` bằng idempotent commit.
5. Ghi metric thời gian xử lý và lỗi; không log dữ liệu cá nhân, AccessKey hoặc presigned URL.

**Vai trò dịch vụ kích hoạt** `AliyunOSSEventNotificationRole` khác với **execution role** có quyền đọc/ghi object. Phân quyền chúng riêng theo least privilege.

### 9.4. Bước 3 — Tạo native OSS trigger

1. Trong function chọn **Trigger → Create Trigger → OSS**.
2. Chọn đúng bucket cùng Region.
3. Chọn **Object Prefix = `source/avatars/`** (không có dấu `/` ở đầu) và **Suffix = `.jpg`**.
4. Chọn sự kiện `oss:ObjectCreated:PutObject`, `oss:ObjectCreated:PostObject`, `oss:ObjectCreated:CompleteMultipartUpload` theo phương thức upload thật.
5. Ủy quyền vai trò `AliyunOSSEventNotificationRole` khi Console yêu cầu.
6. Lưu rule, kiểm tra trạng thái trigger và log invocation.

Nếu đã có native trigger match trùng/overlap cùng event, Console có thể từ chối vì semantic uniqueness. Khi muốn hai workflow cùng nhận một sự kiện, dùng EventBridge fan-out hoặc một function dispatch tới nhiều queue.

### 9.5. Bước 4 — Upload và kiểm thử

~~~text
1. Upload source/avatars/lab-user-001/a.jpg bằng PutObject.
2. Xác nhận OSS trả upload thành công.
3. Mở Function Compute invocation logs.
4. Xác minh eventName, oss.bucket.name và oss.object.key đúng.
5. Ghi thumbnail vào processed/avatars/... rồi xác nhận không trigger lại.
6. Thử upload multipart và xác nhận chọn CompleteMultipartUpload,
   không xử lý InitiateMultipartUpload hoặc UploadPart.
7. Gửi event giả lập trùng trong Function Test; output/DB không được trùng.
~~~

| Case | Đầu vào | Kỳ vọng |
| --- | --- | --- |
| JPG hợp lệ | `source/avatars/a.jpg` | Function nhận event hợp lệ |
| Sai prefix | `processed/avatars/a.jpg` | Không kích hoạt rule nguồn |
| Sai suffix | `source/avatars/a.png` | Không match `.jpg` |
| Multipart | `source/avatars/b.jpg` | Xử lý sau CompleteMultipartUpload |
| Trùng event | Gửi cùng payload hai lần | Không commit/output trùng |
| File .jpg giả | Bytes không phải JPEG | `REJECTED`, không public |
| Lỗi OSS tạm thời | GetObject 5xx | Retry có giới hạn/alert |
| Event stale | Object đã có generation mới | Không ghi đè dữ liệu của generation mới |

Kết thúc lab bằng cách xóa trigger riêng, kiểm tra các invocation đã dừng, thu dọn function, object/bucket test và logs theo quyền; không xóa tài nguyên dùng chung.

## 10. Thực hành B: OSS Event Notification → SMQ queue → worker

Với video vài GB, CPU processing dài hoặc cần điều khiển retry, **SMQ queue** giúp tách upload burst khỏi số worker đang chạy.

~~~mermaid
sequenceDiagram
  participant OSS as OSS Bucket
  participant EN as OSS Event Notification
  participant Q as SMQ Queue
  participant W as ECS/ACK Worker
  participant DB as RDS
  participant OUT as OSS Output
  OSS->>EN: CompleteMultipartUpload
  EN->>Q: Event qua topic/subscription
  W->>Q: ReceiveMessage
  Q-->>W: Notification body
  W->>DB: Claim processingKey
  W->>OSS: Get source object
  W->>OUT: Put transformed object
  W->>DB: Commit READY idempotent
  W->>Q: DeleteMessage sau commit
  Note over Q,W: Nếu chết trước ACK, message có thể redeliver
~~~

### 10.1. Tạo queue

Trong **SMQ Console → Queue Model → Queues → Create Queue**:

- Chọn Region hỗ trợ, tạo `asset-video-queue-lab`.
- Chọn **visibility timeout**, retention và retry/DLQ policy theo thời gian xử lý.
- Với job dài, dùng lease extension hoặc xử lý theo segment để không mất ownership.
- Giới hạn RAM permission worker chỉ nhận/delete queue cần thiết; role provisioning riêng quản lý queue/topic.
- Đặt metric **backlog count**, **oldest message age**, retry và DLQ.

### 10.2. Tạo OSS notification rule

Trong **OSS Console → Buckets → [bucket] → Data Processing → Event Notification**:

1. **Create Rule**, đặt tên `notify-video-upload`.
2. Chọn event `CompleteMultipartUpload` (và PutObject/PostObject nếu thật sự dùng).
3. Chọn prefix **`source/videos/`**, suffix **`.mp4`**.
4. Chọn **Endpoint = Queue**, nhập tên queue đã tạo.
5. Hoàn tất ủy quyền, kiểm tra SMQ **topic/subscription** trỏ tới queue.
6. Thử upload một object mới khi rule đã hoạt động.

Tài liệu OSS cập nhật **07/05/2026** lưu ý rule có thể cần **khoảng 10 phút** để phát huy hiệu lực. Đừng vừa lưu xong đã kết luận hỏng nếu không thấy message ngay. Một số luồng tạo topic tự động nhưng **cần subscription** tới queue; kiểm tra đủ cả hai trong SMQ Console.

### 10.3. Receive, xử lý và ACK

~~~text
ReceiveMessage
 -> Extract SMQ envelope/body
 -> Decode Base64 nếu định dạng cụ thể yêu cầu
 -> Parse JSON events[]
 -> Validate bucket/key/eventName/generation
 -> Claim processing lease (CAS)
 -> HeadObject/GetObject + validation/transform
 -> PutObject processed result + verify
 -> Commit READY/FAILED trong database
 -> DeleteMessage/ACK SAU khi commit durable
~~~

Nếu tạm lỗi, không ACK thành công, cho retry có **exponential backoff + jitter**. Nếu file sai định dạng/malware hoặc không thể phục hồi, ghi `REJECTED` hay DLQ theo policy. Không loop vô hạn trên cùng một bad message.

### 10.4. Kiểm thử redelivery

1. Upload `source/videos/lesson-01.mp4` bằng multipart.
2. Receive message và kiểm tra bucket/key/type.
3. Cho worker xử lý và commit output.
4. **Cố ý không ACK trong lab**, đợi visibility timeout để message được giao lại.
5. Worker mới thấy processingKey đã `READY` và ACK mà **không xử lý lại**.
6. Giả lập crash giữa PutObject output và DB commit: worker mới đối soát output và hoàn tất.
7. Ghi số retry, duplicate ratio, backlog age và recovery time.

Sau lab, xóa OSS notification rule và **rà soát topic/subscription** còn lại. Theo tài liệu Alibaba Cloud, xóa rule **không tự xóa topic** đã được tạo. Thu dọn queue/function/log đúng quyền và kiểm tra phí tồn đọng.

## 11. Mã Python: parse native OSS event an toàn

Ví dụ dùng **Python standard library** để parse **native OSS trigger JSON**. Nó **chỉ lọc và thống kê event**, không tự gọi OSS SDK hay database. Có thể dùng làm nền cho unit test Function Compute.

~~~python
import json
from typing import Any, Union

ALLOWED_EVENTS = {
    "ObjectCreated:PutObject",
    "ObjectCreated:PostObject",
    "ObjectCreated:CompleteMultipartUpload",
}
ALLOWED_BUCKET = "learning-uploads-example"
ALLOWED_PREFIX = "source/avatars/"
ALLOWED_SUFFIX = ".jpg"


def parse_native_event(raw: Union[bytes, str]) -> list[dict[str, Any]]:
    if isinstance(raw, bytes):
        raw = raw.decode("utf-8")
    message = json.loads(raw)
    records = message.get("events")
    if not isinstance(records, list):
        raise ValueError("Expected native OSS events[]")

    selected = []
    for item in records:
        if not isinstance(item, dict):
            raise ValueError("Invalid event item")
        oss = item.get("oss") or {}
        bucket = (oss.get("bucket") or {}).get("name")
        object_key = (oss.get("object") or {}).get("key")
        name = item.get("eventName")
        if not isinstance(bucket, str) or not isinstance(object_key, str):
            raise ValueError("Missing bucket/key")
        if bucket != ALLOWED_BUCKET or name not in ALLOWED_EVENTS:
            continue
        if not (object_key.startswith(ALLOWED_PREFIX)
                and object_key.endswith(ALLOWED_SUFFIX)):
            continue
        selected.append({
            "bucket": bucket,
            "key": object_key,
            "event": name,
            "request_id": (item.get("responseElements") or {}).get("requestId"),
        })
    return selected


def handler(event, context):
    """Function Compute native trigger; chỉ trả metadata đã lọc."""
    raw = event.decode("utf-8") if isinstance(event, bytes) else event
    records = json.loads(raw)["events"]
    selected = parse_native_event(raw)
    # Production: cần verify generation, claim lease, OSS SDK, CAS commit.
    return json.dumps({
        "accepted_count": len(selected),
        "ignored_count": len(records) - len(selected),
    })
~~~

Với event mẫu chứa một `ObjectCreated:PutObject` của bucket `learning-uploads-example`, key `source/avatars/a.jpg`, kết quả là:

~~~json
{
  "accepted_count": 1,
  "ignored_count": 0
}
~~~

**Không** dùng trực tiếp code này với SMQ Base64 hoặc EventBridge CloudEvents; phải có lớp chuyển envelope trước:

~~~text
OSS native FC      -> parseJson(event).events
OSS via SMQ         -> parseEnvelope(message), decode payload khi cần, events[]
EventBridge         -> parseCloudEvent(message), xử lý data/type/source
~~~

Khi tích hợp, kiểm tra bằng **payload thật đã nhận trong lab**. Không nhận một HTTP POST không xác thực có nội dung `eventSource=acs:oss` rồi dùng quyền OSS của server để xử lý, vì attacker có thể **giả mạo JSON**.

## 12. Bảo mật, giới hạn và chi phí vận hành

### 12.1. Quyền truy cập tối thiểu theo từng chặng

| Thành phần | Quyền cần | Điều cần tránh |
| --- | --- | --- |
| Browser upload | Signed PUT/POST hoặc STS hạn ngắn, giới hạn key | Không đưa AccessKey dài hạn hoặc public-read-write |
| OSS notification service | Service role gửi event đến đích được phép | Không cấp admin toàn tài khoản |
| Function **execution role** | `GetObject` trên `source/`, `PutObject` trên `processed/` và ghi log | Không cấp `oss:*` trên toàn bộ bucket |
| SMQ consumer | Receive/Delete message trong queue đã chọn | Không cấp quyền sửa/xóa mọi queue/topic |
| Job state writer | Sửa asset/job hợp lệ theo compare-and-set | Không ghi `READY` cho tenant/job tùy ý |
| Operator | Đọc metric/log và chỉnh trigger khi được duyệt | Không dùng root key hoặc log presigned URL |

**Bucket private vẫn dùng được trong pipeline:** worker và Function Compute truy cập bằng **RAM role/STS**, không cần chuyển bucket thành public. Nếu notification đẩy tới **HTTP endpoint**, phải kiểm tra **xác thực nguồn, chữ ký theo cơ chế SMQ, TLS và chống replay**; không chỉ kiểm tra một chuỗi `eventSource=acs:oss` mà client bất kỳ có thể tự gửi.

### 12.2. Xử lý object không đáng tin cậy

Notification báo file mới **không chứng minh file an toàn**. Trước khi tạo public artifact:

1. Dùng `HeadObject`/`GetObject` xác minh size và đối chiếu generation.
2. Kiểm tra **magic bytes** và codec thực, không chỉ suffix `.jpg`, `.pdf` hoặc MIME do client khai báo.
3. Giới hạn byte, pixel, số frame, thời gian decode và archive depth để tránh tiêu hao RAM/CPU.
4. Scan malware/kiểm duyệt theo yêu cầu, dùng prefix/bucket **quarantine** cho tệp cần cách ly.
5. Xóa metadata nhạy cảm (ví dụ GPS EXIF) trước khi phát thumbnail công khai.
6. Kiểm tra owner/tenant ở database; object key có thể do người dùng kiểm soát nên không tự đáng tin.
7. Chỉ publish URL sau khi trạng thái xử lý được commit thành `READY`. Không cho người dùng truy cập file chưa scan.

### 12.3. Thành phần chi phí

\[
C_{\text{pipeline}} \approx
C_{\text{OSS storage}}
+ C_{\text{OSS requests/egress}}
+ C_{\text{SMQ/EventBridge}}
+ C_{\text{Function Compute/ECS/ACK}}
+ C_{\text{logs}}
+ C_{\text{retries}}.
\]

Ví dụ **giả định** có 10.000 file multipart/ngày; mỗi file tạo một event hoàn tất và bốn event trung gian. Nếu dùng `ObjectCreated:*`, function có thể bị gọi **50.000 lần/ngày** thay vì khoảng 10.000 lần (trước retry), tăng chi phí và nguy cơ truy cập object chưa hoàn tất. Đây là **mô hình minh họa**, không phải benchmark hoặc giá niêm yết Alibaba Cloud.

Kiểm soát phí bằng cách chọn event hoàn tất, lọc prefix/suffix, đặt max concurrency và retry budget, dùng queue cho tải tăng đột ngột, lifecycle cho dữ liệu tạm, SLS log retention và budget alerts. Rà soát **topic/subscription còn lại sau khi xóa notification rule**.

### 12.4. Backpressure và scale

Khi trong một phút có nhiều nghìn object, một function cho từng event có thể đụng quota Function Compute, OSS QPS hoặc DB connection pool. Khi đó:

- SMQ giữ backlog; theo dõi **oldest message age** và queue depth.
- Worker scale theo throughput thực, có **max concurrency/capacity** để bảo vệ OSS và DB.
- Dùng **segment jobs** cho video và workload dài, checkpoint lên storage bền vững.
- Áp dụng exponential backoff + jitter, không retry đồng loạt trên cùng dịch vụ đang lỗi.
- Tách stage **scan → transform → publish**, mỗi stage có trạng thái và policy riêng.
- Đo **time-to-READY p95/p99**, không chỉ số function invocation.
- Nếu cần cross-region routing, xác minh Region, quyền, chi phí lưu lượng và chính sách lưu dữ liệu.

## 13. Giám sát, xử lý lỗi và runbook

### 13.1. Dashboard vận hành

| Lớp | Chỉ số quan sát | Cần phát hiện |
| --- | --- | --- |
| OSS | PutObject/CompleteMultipartUpload, số lỗi API, `x-oss-event-status` khi được trả | Upload thành công nhưng gửi notification thất bại |
| Notification rules | Rule enabled, match counts, last matched event | Sai event/prefix/suffix hoặc rule chưa có hiệu lực |
| SMQ | Queue size, oldest age, receive/retry count, DLQ | Backlog, message đến nhưng xử lý không xong |
| Function Compute | Invocations, errors, duration, throttles, concurrency | Trigger loop, timeout, code lỗi |
| Pipeline | `PENDING/PROCESSING/READY/REJECTED/FAILED`, p95 time-to-READY | Công việc kẹt hoặc tài liệu chưa sẵn sàng |
| Output OSS | Output count, size/checksum, 403/5xx, retention | Output hỏng, sai quyền hoặc thất lạc |
| Security | RAM role changes, bucket ACL/policy, alert malware | Rò rỉ hoặc lạm quyền |
| Cost | OSS GET/PUT, FC duration, SMQ/EventBridge messages, SLS bytes | Chi phí bất thường |
| Reconciliation | Missing jobs, stale events, replay success | Bỏ sót event hoặc nhận sai thứ tự |

**Event delivered ≠ job completed.** Đếm số event/notification là metric hạ tầng, còn trạng thái `READY` và kiểm tra output là metric nghiệp vụ. Kết hợp cả hai trong dashboard theo asset ID/correlation ID.

### 13.2. Troubleshooting theo triệu chứng

| Triệu chứng | Khả năng nguyên nhân | Cách xử lý |
| --- | --- | --- |
| Upload thành công nhưng native FC không chạy | Bucket/function khác Region, trigger chưa bật, role thiếu quyền | Kiểm tra Region, role và trigger state |
| Multipart không kích hoạt | Chỉ chọn PutObject | Chọn `CompleteMultipartUpload` |
| Một upload làm function chạy nhiều lần | Dùng `ObjectCreated:*` gồm Initiate/UploadPart/Complete | Chọn event hoàn tất, thêm idempotency |
| Output gây invocation liên tục | Output nằm trong prefix nguồn | Viết `processed/` hoặc bucket đích khác |
| Tạo native trigger bị conflict | Event/prefix/suffix overlap rule cũ | Dùng EventBridge/fan-out hoặc thay thiết kế |
| EventBridge mới tạo chưa chạy | Chưa active; có thể trễ khoảng 30 giây | Đợi trigger active, kiểm tra rule/target |
| SMQ chưa có message ngay | Rule có thể cần khoảng 10 phút; thiếu topic/subscription | Kiểm tra activation, queue/topic/subscription |
| Parser báo `KeyError: events` | Input là CloudEvents `data` hoặc SMQ Base64 | Chọn adapter theo Push Format |
| Worker đọc `NoSuchKey` | Object xóa/overwrite, event stale hoặc sai key | HeadObject, generation check, đối soát |
| FC GetObject bị 403 | Execution role/bucket/KMS policy không cho | Cấp đúng quyền, không mở public |
| FC PutObject output 403 | Thiếu quyền ghi `processed/` | Sửa least-privilege policy |
| Delete event không phát như mong đợi | Versioning delete marker hoặc khác event type | Kiểm tra version ID và sự kiện hỗ trợ |
| Job READY bị chạy lại | ACK trễ, duplicate event, thiếu processingKey | Conditional commit/READY check |
| OSS output có nhưng DB vẫn PENDING | Worker chết giữa PutObject và DB commit | Reconcile artifact, commit idempotent |
| Queue backlog tăng | Worker thiếu, throttling, DB pool nghẽn | Theo dõi oldest age, scale có giới hạn |
| Chi phí tăng mạnh | Trigger loop, multipart wildcard, retry storm | Dừng/cô lập rule lỗi, sửa filter |
| Key bị decode sai | URL encoding/SDK xử lý khác nhau | Đối chiếu object key thật, tránh double decode |
| Có object nhưng không có job | Notification delivery failure hoặc rule sai | Reconciliation theo DB + OSS Inventory |
| Pipeline lỗi vùng | Native OSS FC khác Region, sản phẩm chưa hỗ trợ | Dùng cùng Region hoặc EventBridge hợp lệ |

### 13.3. Runbook khi pipeline ngừng xử lý

1. Xác định **bucket, key, operation thực tế, Region** và thời điểm upload.
2. Kiểm tra **rule/trigger** active, sự kiện được chọn và prefix/suffix.
3. Kiểm tra **delivery chain**: SMQ topic/subscription/queue hoặc EventBridge/FC target.
4. Xem payload thực với mức logging an toàn, xác minh Base64/CloudEvents/native schema.
5. Đối chiếu RAM, KMS, bucket ACL/policy và object hiện tại/version.
6. Xem worker logs, Function Compute errors, retries, DLQ và DB processing state.
7. Nếu cần replay, dùng **cùng idempotency key** và chỉ chọn object/generation đúng.
8. Kiểm tra lại số job `READY`, backlog, cost và bảo đảm không tạo output trùng.
9. Ghi sự cố vào postmortem: nguyên nhân, phát hiện, ảnh hưởng, phòng ngừa và cải tiến alert.

Không khắc phục lỗi permission bằng cách đặt bucket `public-read-write`. Không retry vô hạn nếu file độc hại hoặc schema hỏng.

## 14. Bài tập tình huống: ảnh, video và bài nộp

### Bối cảnh

Nền tảng đào tạo có 30.000 ảnh avatar/ngày, 2.000 video bài giảng/ngày và nhiều bài nộp PDF riêng tư. Ảnh thường upload qua PutObject/PostObject; video qua multipart. Sau upload, hệ thống cần scan file, tạo thumbnail/poster/transcode và cập nhật trạng thái trong RDS. Đội vận hành yêu cầu **không public file chưa scan, không gửi hai lần webhook hoàn thành và tìm lại job nếu event bị mất**.

### 14.1. Yêu cầu

1. Đề xuất bucket/prefix gồm `source/avatars/`, `source/videos/`, `source/submissions/`, `processed/` và `quarantine/`. Nêu rõ prefix nào có trigger.
2. Chọn sự kiện cho avatar PutObject/PostObject, video CompleteMultipartUpload; giải thích vì sao không chọn `ObjectCreated:*` cho toàn bộ.
3. Native trigger chỉ hỗ trợ một suffix: hãy xử lý cả JPG và PNG bằng các trigger phù hợp hoặc EventBridge multiple suffix.
4. Chọn Function Compute trực tiếp cho tác vụ nhẹ, SMQ + workers cho video dài; chỉ ra trade-off timeout, concurrency, retry và cost.
5. Vẽ luồng **upload → event → validation → transform → OSS output → DB READY → ACK**.
6. Thiết kế processingKey có **generation/version**, không chỉ bucket+key.
7. Giả lập event trùng, worker chết sau upload nhưng trước ACK, và event generation A đến sau B. Mô tả output/DB phải ở trạng thái nào.
8. Xây dựng RAM policy least privilege theo prefix và chức năng.
9. Nêu cách xử lý malware, file giả định dạng và lỗi OSS 5xx khác nhau.
10. Thiết kế reconciliation cho file bị kẹt `PENDING/PROCESSING` và backfill object lịch sử bằng Inventory/ListObjects.
11. Lập dashboard có p95 time-to-READY, oldest message age, error rate, retry count, DLQ và cost per processed object.
12. Mô tả cleanup an toàn cho notification rules, topic/subscription, queue, Function Compute, OSS và SLS.

### 14.2. Ma trận kết quả cần kiểm thử

| Test | Đầu vào | Kết quả mong đợi |
| --- | --- | --- |
| JPG hợp lệ | `source/avatars/a.jpg` | Thumbnail `READY` một lần logic |
| PNG | `source/avatars/b.png` | Trigger phù hợp suffix mới xử lý |
| Multipart | `source/videos/v.mp4` | Chỉ xử lý sau CompleteMultipartUpload |
| File giả | `.jpg` chứa bytes không hợp lệ | `REJECTED`, không public |
| Output được ghi | `processed/avatars/a.webp` | Không tạo trigger loop |
| Event được giao hai lần | Cùng asset/generation | Không duplicate output/webhook |
| Event sai thứ tự | A đến sau B | Không ghi đè generation B bằng A |
| Crash trước ACK | Output đã lưu hoặc chưa commit | Có retry và reconcile đúng |
| Queue tạm lỗi | Upload xong nhưng chưa tới consumer | Alert, backlog hoặc backfill giúp phát hiện |
| Object cũ | Đã tồn tại trước rule | Backfill riêng, không chờ event lịch sử |
| Thiếu quyền | Execution role không có PutObject | Lỗi có kiểm soát, sửa RAM, không public |
| Dọn lab | Xóa rule | Dọn topic/subscription còn lại theo quyền |

### 14.3. Câu hỏi tự kiểm tra

1. Event notification mang bytes đầy đủ của object hay metadata?
2. Vì sao wildcard `ObjectCreated:*` có thể kích hoạt nhiều lần với multipart?
3. Ba event phổ biến biểu thị hoàn tất của PutObject, form POST và multipart là gì?
4. Native OSS trigger có hỗ trợ bucket và function ở khác Region không?
5. Prefix nguồn và output khác nhau giải quyết rủi ro nào?
6. Có thể bỏ idempotency nếu chỉ nghe CompleteMultipartUpload không?
7. Native JSON `events[]` khác EventBridge CloudEvents như thế nào?
8. Vì sao khóa `bucket + key` không đủ khi có overwrite?
9. Worker chết sau commit nhưng trước ACK gây ra điều gì?
10. Object có sẵn trước khi tạo notification rule có tự được phát lại event không?
11. Bucket bật versioning và delete key có đồng nghĩa xóa hết object bytes không?
12. Có thể tin hoàn toàn `Content-Type` do uploader gửi không?
13. Service role của OSS trigger và execution role của function có cùng nhiệm vụ không?
14. Tăng vô hạn function concurrency có luôn giải quyết backlog không?
15. Xóa OSS notification rule có tự xóa SMQ topic không?

**Định hướng đáp án:** (1) metadata, không phải toàn bộ file; (2) cả Initiate/UploadPart/Complete được match; (3) PutObject/PostObject/CompleteMultipartUpload; (4) không; (5) ngăn trigger loop; (6) không, vẫn có retry/duplicate; (7) native có events, CloudEvents có source/type/data; (8) một key có thể thuộc nhiều generation; (9) message redeliver và cần skip duplicate; (10) không, cần backfill; (11) thường tạo delete marker; (12) không, cần kiểm tra magic bytes; (13) không; (14) không vì OSS/DB/queue có thể nghẽn; (15) không, phải rà soát topic/subscription.

## 15. Tổng kết và tài liệu chính thức

**OSS event notification** biến một thao tác trên object thành tín hiệu để bắt đầu quy trình bất đồng bộ. Native OSS trigger thích hợp cho Function Compute đơn giản; **SMQ queue** phù hợp job dài, retry và kiểm soát backlog; **EventBridge** cung cấp routing nhiều consumer và định dạng CloudEvents. Độ tin cậy thực tế phụ thuộc **chọn đúng event hoàn tất upload, lọc prefix/suffix, bảo vệ source/processed, idempotency, retry/DLQ và reconciliation**, không chỉ việc bật trigger.

### Tài liệu chính thức Alibaba Cloud

- [OSS — Event notifications for real-time object changes](https://www.alibabacloud.com/help/en/oss/user-guide/real-time-processing-file-changes-oss-event-notifications)
- [OSS — Configure OSS event notifications with SMQ](https://www.alibabacloud.com/help/en/oss/user-guide/tutorial-use-mns-to-send-notifications-for-oss-events)
- [SMQ — Create OSS event notification rules](https://www.alibabacloud.com/help/en/mns/user-guide/create-a-rule-to-generate-oss-event-notifications)
- [Function Compute — OSS triggers: events, limits and matching](https://www.alibabacloud.com/help/en/functioncompute/overview-of-oss-trigger)
- [Function Compute — Configure a native OSS trigger](https://www.alibabacloud.com/help/en/functioncompute/configure-a-native-oss-trigger-1)
- [Function Compute — Configure an EventBridge-based OSS trigger](https://www.alibabacloud.com/help/en/functioncompute/configure-an-eventbridge-based-oss-trigger)
- [Function Compute — Repeated invocation with multipart uploads](https://www.alibabacloud.com/help/en/functioncompute/what-to-do-if-a-function-is-triggered-multiple-times-upon-object-uploads)
- [Function Compute — Troubleshoot trigger failures](https://www.alibabacloud.com/help/en/functioncompute/what-to-do-if-a-trigger-cannot-trigger-function-execution)
- [Function Compute — Grant event source trigger permissions](https://www.alibabacloud.com/help/en/functioncompute/grant-an-event-source-permissions-to-access-function-compute-1)
- [EventBridge — OSS events and schema](https://www.alibabacloud.com/help/en/eventbridge/user-guide/oss-events)
