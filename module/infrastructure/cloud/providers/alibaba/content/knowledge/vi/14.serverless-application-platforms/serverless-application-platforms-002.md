# Trigger HTTP, OSS và lịch chạy cho Function Compute trên Alibaba Cloud

Trong một ứng dụng cloud, không phải mọi công việc đều cần máy chủ chạy liên tục. Một API có thể cần phản hồi **HTTP request**, file ảnh tải lên **Object Storage Service (OSS)** cần sinh thumbnail, còn báo cáo doanh thu chỉ phải chạy mỗi ngày lúc 02:00. **Alibaba Cloud Function Compute (FC) 3.0** hỗ trợ các **trigger** gọi hàm khi có HTTP request, sự kiện dịch vụ hoặc lịch định kỳ; hạ tầng thực thi được cấp theo mô hình serverless.

Bài nằm trong chương **Serverless và nền tảng ứng dụng**, mô-đun **CLOUD_PROVIDERS_ALIBABA**. Người học liên hệ FC với API Spring Boot, ECS, ACK, RAM, OSS, RDS, hàng đợi sự kiện, vận hành, bảo mật và kiểm soát chi phí. Trọng tâm là **chọn trigger đúng nghiệp vụ, hiểu payload, cấp quyền tối thiểu, chống xử lý lặp và đo được hành vi khi tăng tải**.

> **Phạm vi:** Function Compute 3.0 với HTTP, OSS và Time triggers theo tài liệu Alibaba Cloud công bố đến tháng 11/2026. Tên bucket/function, endpoint, token, giá và thời điểm trong ví dụ là giả định học tập. Cần kiểm tra region, runtime, version, quota và billing thực tế trước production.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Mô tả luồng **event source → trigger → function → downstream service** và phân biệt quyền invoke với execution role.
2. Tạo **HTTP trigger** với GET/POST, cơ chế xác thực thích hợp và hiểu request/response mapping của **FC 3.0 built-in runtime**.
3. So sánh **event function** với **web function/custom runtime** khi nhận HTTP.
4. Tạo **native OSS trigger** theo event type, prefix, suffix; parse OSSEvents, chặn vòng lặp tự kích hoạt khi ghi kết quả vào OSS.
5. Phân biệt **native OSS** với **EventBridge-based OSS trigger** về region, số rule, prefix/suffix và CloudEvents.
6. Thiết lập **Time trigger** theo interval/cron/CRON_TZ, chuyển đổi UTC và giờ Việt Nam.
7. Thiết kế **retry, idempotency, DLQ/failure destination, giới hạn concurrency, logs và alerts** phù hợp.
8. Thực hành ba trigger trên tài nguyên lab và lập kế hoạch đo chi phí vận hành.

## 2. Trigger là gì?

**Function** chứa code, runtime, memory/vCPU, timeout, execution role, VPC, logs và cấu hình concurrency. **Trigger** định nghĩa nguồn sự kiện và điều kiện để FC invoke function. Một function có thể dùng nhiều trigger nhưng handler phải nhận biết từng payload; production thường đơn giản hơn khi chia function theo trách nhiệm.

~~~mermaid
flowchart TD
  H["HTTP Client / Webhook"] --> HT["HTTP Trigger"]
  O["OSS ObjectCreated"] --> OT["Native OSS / EventBridge OSS"]
  S["Time schedule UTC / CRON_TZ"] --> TT["Time Trigger"]
  HT --> F["FC 3.0 runtime"]
  OT --> F
  TT --> F
  ROLE["Execution RAM Role"] -. "Temporary STS credentials" .-> F
  F --> DATA["OSS / RDS / MQ"]
  F --> LOG["SLS + CloudMonitor"]
~~~

Trigger **không phải process polling chạy mãi**. Dịch vụ nguồn hoặc scheduler gọi FC khi sự kiện phù hợp. Function instance có thể được tái sử dụng giữa các lần invoke, nhưng biến toàn cục hoặc filesystem tạm **không phải nơi lưu state bền vững**.

### 2.1 Các thực thể cần phân biệt

| Thực thể | Vai trò | Ví dụ |
| --- | --- | --- |
| Function | Code và runtime được invoke | orders-thumbnail |
| Trigger | Quy tắc kích hoạt | HTTP POST, OSS PutObject, cron |
| Trigger permission/role | Cho **event source** gọi function | AliyunOSSEventNotificationRole |
| Function execution role | Cho **code trong function** dùng tài nguyên cloud | Đọc prefix source/, ghi prefix processed/ |
| Function version/alias | Chọn version thực thi | alias prod |
| Synchronous invocation | Caller đợi kết quả | HTTP API |
| Asynchronous invocation | Yêu cầu được đưa vào cơ chế xử lý bất đồng bộ | Job xử lý file |
| Logs/metrics | Theo dõi invocation và lỗi | Request ID, SLS, CloudMonitor |

**Cấp quyền cho OSS được invoke function không tự cấp quyền đọc object cho code.** Execution role cần RAM policy riêng; tránh dùng Alibaba Cloud AccessKey dài hạn trong environment variables hoặc mã nguồn.

### 2.2 Đồng bộ và bất đồng bộ

| Tiêu chí | Sync | Async |
| --- | --- | --- |
| Phản hồi caller | Chờ function xong rồi nhận response | Chỉ xác nhận đã tiếp nhận, không phải kết quả nghiệp vụ |
| Khi handler lỗi | Không tự retry ở FC sync; caller quyết định retry | Retry theo cấu hình/lỗi; có thể dùng failure destination |
| Quan sát | HTTP status, request ID, response time | Async invocation metrics, task status, queue age, retries |
| Thích hợp | API kiểm tra và phản hồi nhanh | Transform ảnh, video, event processing |
| Nguy cơ | Client timeout và gọi lại gây trùng | At-least-once/duplicate processing nếu thiếu idempotency |

Tài liệu **Asynchronous invocation** cập nhật 29/10/2026 mô tả lỗi handler thường được retry tối đa **3 lần mặc định**, tùy cấu hình và loại lỗi; lỗi throttling có cơ chế backoff khác. **Không mặc định áp quy tắc này cho mọi native trigger hoặc mọi sự kiện**: cần xác minh invocation mode và error policy cụ thể.

## 3. Chọn trigger theo nghiệp vụ

| Nhu cầu | Trigger | Ràng buộc chủ yếu |
| --- | --- | --- |
| REST API / webhook | **HTTP** | Authentication, authorization, methods, latency |
| Nhận yêu cầu rồi trả task ID | **HTTP async** hoặc HTTP → MQ | Status 202 không chứng minh xử lý xong |
| Upload ảnh/video lên OSS | **OSS ObjectCreated** | Filter, output prefix, chống loop, idempotency |
| Sự kiện OSS nhiều region/nhiều quy tắc | **EventBridge OSS** | Event shape, cross-region routing, retry |
| Báo cáo mỗi ngày | **Time trigger cron** | Timezone, duplicate run, lịch và dữ liệu |
| Quét backlog mỗi 15 phút | **Time interval** | Overlap, deadline, partial progress |
| Nhiều bước/compensation | Kết hợp trigger với **MQ/CloudFlow** | Orchestration và business transactions |

~~~mermaid
flowchart LR
  C["Partner webhook"] --> H["HTTP Trigger"] --> API["FC webhook"] --> MQ["MQ"]
  U["Upload input/a.jpg"] --> OSS["OSS Trigger"] --> IMG["FC thumbnail"] --> OUT["OSS output/a-small.jpg"]
  T["02:00 mỗi ngày"] --> TIME["Time Trigger"] --> REP["FC reporting"] --> DB["RDS"]
~~~

Đừng nhét cả ba luồng vào một handler lớn chỉ vì FC cho phép gắn nhiều trigger. Mỗi luồng có **payload, xác thực, SLA và retry semantics khác nhau**.

## 4. Chuẩn bị Function Compute 3.0

### 4.1 Điều kiện và cấu hình ban đầu

1. Account có FC đã kích hoạt, chọn region, ví dụ **ap-southeast-1** (Singapore).
2. Tạo RAM role vận hành/CI có quyền FC cần thiết; tách role deploy khỏi **function execution role**.
3. Chọn runtime được hỗ trợ như Python built-in/event runtime, Node.js hoặc web/custom runtime.
4. Xác định **handler**, code package, memory/vCPU, timeout và concurrency; cần đo chứ không chọn tùy ý.
5. Nếu gọi RDS trong private VPC, cấu hình VPC/vSwitch/security group, DNS và network egress phù hợp.
6. Bật **Simple Log Service (SLS)** và CloudMonitor; chọn log retention, alerts, cost tags và ngân sách.
7. Tạo OSS bucket private hoặc các dịch vụ phụ trợ **chỉ nếu bài lab cần**, để tránh hóa đơn không mong muốn.

### 4.2 Event function và web function

| Kiểu chạy | Cách nhận HTTP | Thích hợp |
| --- | --- | --- |
| FC 3.0 **built-in event runtime** | HTTP request được ánh xạ thành JSON **event** rồi chuyển tới handler | API nhỏ, webhook handler, thao tác xử lý event |
| **Custom runtime/web function** | Chạy web server nhận request theo hợp đồng runtime FC | Flask/FastAPI/Express/Spring Boot hoặc framework tùy biến |
| **Custom container** | Chạy web server/process trong container theo cấu hình FC | Image tự xây, dependency native hoặc runtime riêng |

**Không dùng code handler event để thay thẳng cho web server của custom runtime.** HTTP trigger của built-in runtime **FC 3.0 có mapping khác FC 2.0**, trong khi custom runtime/custom container dùng giao thức web tương ứng.

### 4.3 Tạo function và trigger từ console

Vào **Function Compute → Functions → Create Function**, chọn runtime, code/handler và cấu hình tài nguyên, execution role, networking, logs. Deploy function rồi mở **Function Details → Trigger → Create Trigger**. Mỗi trigger cần được chọn **version hoặc alias** đã kiểm thử thay vì tùy tiện trỏ tới LATEST ở production. Theo tài liệu quản lý triggers cập nhật 09/2026, một function hỗ trợ **tối đa 10 triggers**, nhưng các giới hạn riêng theo nguồn cũng có thể áp dụng.

## 5. HTTP Trigger: gọi function bằng HTTP(S)

HTTP trigger cung cấp **function URL** để nhận GET/POST/PUT/DELETE hoặc phương thức được bật. Đây là cách phù hợp khi ứng dụng cần response đồng bộ, hoặc muốn đẩy request vào xử lý bất đồng bộ rồi trả về task ID.

### 5.1 Thiết lập HTTP Trigger

Trên **Function Details → Trigger → Create Trigger → HTTP Trigger**:

| Trường | Khuyến nghị | Ý nghĩa |
| --- | --- | --- |
| Name | orders-http | Phân biệt trigger trong audit |
| Version / Alias | prod đã kiểm thử | Tránh vô tình đưa LATEST chưa QA ra public |
| Request Methods | GET và POST nếu đủ | Không mở mọi method khi không cần |
| Authentication | Signature / JWT / Bearer | Ngăn caller không hợp lệ |
| Disable Internet URL | Bật nếu không dùng public default endpoint | **Không tự chặn custom domain** |
| Domain/TLS | HTTPS và custom domain được quản trị | Ổn định hostname, vận hành browser/API |

**No Authentication** nghĩa là bất kỳ ai truy cập endpoint đều có thể invoke nếu mạng cho phép. Với API xử lý hóa đơn/đơn hàng, phải xác thực trigger hoặc tại gateway/function và kiểm tra **business authorization**, rate limits, payload limits.

Theo tài liệu 09/2026, **Disable Internet URL** ngăn truy cập public default URL nhưng **custom domain access không bị vô hiệu hóa tự động**. FC có thể xoay VIP, nên không hardcode địa chỉ IP.

### 5.2 Các phương thức xác thực

| Cơ chế | Phù hợp | Điều phải kiểm tra |
| --- | --- | --- |
| **Signature Authentication** | Backend dùng Alibaba Cloud SDK/STS | Thời gian ký, headers, bảo vệ secret |
| **JWT Authentication** | Client/identity provider phát JWT | Issuer, audience, expiry, signature, scopes |
| **Bearer Authentication** | Caller có token được cấp | TTL, rotation, lưu token an toàn |
| **No Authentication** | Endpoint public thực sự | Tự kiểm tra auth nghiệp vụ/WAF/rate limiting |

Với chữ ký, ưu tiên **STS credentials tạm** thay AccessKey dài hạn. JWT/Bearer xác thực caller nhưng **không thay phép kiểm tra người dùng có được xem một đơn hàng cụ thể hay không**.

### 5.3 HTTP event của FC 3.0 built-in runtime

Một POST được chuyển thành payload JSON (lược giản):

~~~json
{
  "version": "v1",
  "rawPath": "/orders/validate",
  "body": "{\"orderId\":\"o-123\"}",
  "isBase64Encoded": false,
  "headers": {
    "Content-Type": "application/json"
  },
  "queryParameters": {},
  "requestContext": {
    "requestId": "demo-request-id",
    "http": {
      "method": "POST",
      "path": "/orders/validate"
    }
  }
}
~~~

Đây là **subset minh họa**. Field **rawPath** có thể URL-encoded; **requestContext.http.path** là path đã được giải mã; body nhị phân có thể được Base64 hóa với **isBase64Encoded=true**. Không giả định body luôn là JSON hợp lệ hoặc headers luôn đủ.

### 5.4 Python handler built-in event function

~~~python
# index.py — cấu hình handler=index.handler cho FC built-in runtime
import base64
import json
import logging

logger = logging.getLogger(__name__)

def http_response(status, payload):
    return {
        "statusCode": status,
        "headers": {"Content-Type": "application/json; charset=utf-8"},
        "isBase64Encoded": False,
        "body": json.dumps(payload, ensure_ascii=False)
    }

def handler(event, context):
    try:
        req = json.loads(event) if isinstance(event, (str, bytes)) else event
        http = req.get("requestContext", {}).get("http", {})
        method = http.get("method")
        path = http.get("path")

        if method == "GET" and path == "/health":
            return http_response(200, {"ok": True})
        if method != "POST" or path != "/orders/validate":
            return http_response(404, {"error": "not_found"})

        raw = req.get("body") or ""
        if req.get("isBase64Encoded"):
            raw = base64.b64decode(raw).decode("utf-8")
        data = json.loads(raw)
        order_id = data.get("orderId")
        if not isinstance(order_id, str) or not order_id.startswith("o-"):
            return http_response(400, {"error": "invalid_order_id"})

        # Minh họa format thôi: production phải kiểm tra danh tính caller,
        # quyền xem/chỉnh orderId, idempotency và validate schema chi tiết.
        logger.info("request_validated")
        return http_response(200, {"accepted": True, "orderId": order_id})
    except (ValueError, TypeError, KeyError):
        return http_response(400, {"error": "invalid_request"})
~~~

Đoạn trên **không phải API đặt hàng production hoàn chỉnh**. Cần auth/authz, schema validation, request size limit, chống replay, phương án database transaction và che PII trong logs. Handler trả **statusCode, headers, body** để FC map sang HTTP response; lỗi uncaught qua function URL có thể trả **502**, nên sử dụng **X-Fc-Request-Id** để truy log.

### 5.5 HTTP đồng bộ và bất đồng bộ

HTTP trigger mặc định **sync**. Nếu function hỗ trợ async invocation, gửi header **X-Fc-Invocation-Type: Async**:

~~~bash
# Chỉ gọi URL của function lab đã được phép truy cập.
# Thay FUNCTION_URL bằng endpoint thật; các lệnh chưa có auth headers.
curl -i -X POST "<FUNCTION_URL>/orders/validate" \
  -H "Content-Type: application/json" \
  -d '{"orderId":"o-123"}'

curl -i -X POST "<FUNCTION_URL>/orders/validate" \
  -H "X-Fc-Invocation-Type: Async" \
  -H "Content-Type: application/json" \
  -d '{"orderId":"o-123"}'
~~~

Với async, HTTP **202** chỉ báo **nhận yêu cầu vào xử lý bất đồng bộ**, **không chứng minh tác vụ thành công**; phải theo dõi async task/result destination, error metrics và business task ID. Nếu trigger yêu cầu JWT/Bearer/Signature, thêm credentials hợp lệ theo cơ chế đó, không dùng các lệnh mẫu để bỏ qua auth. Synchronous handler lỗi không được FC tự retry; client phải chọn chính sách retry và idempotency phù hợp.

### 5.6 Một số lưu ý HTTP riêng của FC

- **Content-Disposition** trên default function URL có thể khiến browser tải response như file; dùng custom domain nếu cần render web content.
- CORS chỉ kiểm soát cross-origin browser behavior, không tự xác thực caller.
- Headers bắt đầu bằng **X-Fc-** và một số headers hệ thống được FC quản lý, không nên override.
- Không có bảo đảm cold start = 0; đo **p95/p99**, đặc biệt với JVM/Spring Boot hoặc image lớn.
- Với webhook đến từ hệ thống đối tác, cần verify chữ ký/nonce/timestamp theo giao thức đối tác và **ghi idempotency key trước khi side effect**.

## 6. OSS Trigger: chạy function khi object thay đổi

**OSS trigger** dùng các sự kiện từ bucket để gọi FC. Ví dụ khi client upload ảnh vào **source/**, một function kiểm tra đầu vào, tạo thumbnail và lưu ảnh mới vào **processed/**. Với dữ liệu riêng tư, bucket vẫn có thể để **private và Block Public Access ON**, không cần mở quyền anonymous.

~~~mermaid
sequenceDiagram
  actor User
  participant OSS as Private OSS bucket
  participant TR as OSS native trigger
  participant FC as FC thumbnail function
  participant DB as Metadata store
  User->>OSS: Signed PutObject source/a.jpg
  OSS->>TR: ObjectCreated:PutObject nếu rule khớp
  TR->>FC: Invoke với OSSEvents
  FC->>OSS: GetObject source/a.jpg (execution role)
  FC->>FC: Validate và resize
  FC->>OSS: PutObject processed/a-thumb.jpg
  FC->>DB: Atomic mark processed
  Note over OSS,TR: processed/ không khớp filter source/
~~~

### 6.1 Các loại sự kiện OSS thường gặp

| Event | Khi nào phát sinh | Ghi chú |
| --- | --- | --- |
| **oss:ObjectCreated:PutObject** | Upload bằng PutObject | Phù hợp SDK upload object thông thường |
| **oss:ObjectCreated:PostObject** | Upload bằng HTML form | Cần nếu browser dùng form POST |
| **oss:ObjectCreated:CompleteMultipartUpload** | Ghép xong các phần tải file lớn | Chỉ xử lý khi object hoàn chỉnh |
| **oss:ObjectCreated:CopyObject** | Sao chép object | Có thể kích hoạt khi pipeline copy file |
| **oss:ObjectRemoved:DeleteObject** | Xóa object | Xóa/chỉnh metadata hoặc index tương ứng |
| **oss:ObjectCreated:*** | Nhóm thao tác tạo object | Bao phủ rộng, cần phân biệt semantics từng API |

Đừng chỉ lắng nghe **PutObject** nếu SDK dùng **multipart upload**; nhiều file lớn chỉ tạo sự kiện cuối khi gọi **CompleteMultipartUpload**. Ngược lại, không coi sự kiện **UploadPart** là báo hiệu object đã sẵn sàng xử lý.

### 6.2 Cấu hình native OSS trigger trên console

1. Tạo một **event function** có handler như index.handler ở **ap-southeast-1**.
2. Tạo OSS bucket lab private **cùng region**, ví dụ orders-media-lab (tên chỉ minh họa, phải thay bằng tên bucket có thật).
3. Vào **Function Details → Trigger → Create Trigger → OSS**.
4. Chọn bucket, event **oss:ObjectCreated:PutObject**; thêm **CompleteMultipartUpload** nếu nhu cầu có multipart.
5. Đặt **Object Prefix: source/** và **Object Suffix: .jpg**; không bắt đầu prefix bằng **/** và không dùng regex.
6. Chọn function version/alias phù hợp, kích hoạt trigger; cấp quyền event source invoke function theo role được tài liệu hướng dẫn, ví dụ **AliyunOSSEventNotificationRole**.
7. Gắn **function execution role** chỉ có quyền **oss:GetObject** ở source/* và **oss:PutObject** ở processed/*.
8. Dùng simulated event để kiểm tra parser, sau đó upload file thử thật để xác minh end-to-end.

**Giới hạn quan trọng:** native OSS trigger yêu cầu bucket và function **cùng region**; tối đa **10 native triggers cho mỗi bucket** theo tài liệu 2026. Mỗi native trigger hỗ trợ **một prefix và một suffix**, không có regex. Nếu tạo rule trùng hoặc chồng lấn **event type + prefix + suffix** với một native trigger có trước, việc tạo rule mới có thể bị từ chối.

### 6.3 Chống loop khi function tự ghi output

~~~text
Sai:
  OSS upload source/a.jpg
    → function ghi source/a-small.jpg
    → function lại nhận source/a-small.jpg
    → function ghi source/a-small-small.jpg
    → ... liên tục, vừa lỗi nghiệp vụ vừa tăng chi phí.

Đúng:
  Trigger filter: source/ + .jpg
  Input:  source/a.jpg
  Output: processed/a-small.jpg
  Output không nằm trong trigger filter.
~~~

Nên dùng **hai bucket tách biệt** khi dữ liệu đầu ra có yêu cầu bảo mật/retention khác input, hoặc tách **prefix không giao nhau**. Trong code, vẫn phải **kiểm tra lại bucket/key** và chặn tên file bất thường. Giới hạn concurrency, budget alerts, object size và rate limit để một vòng lặp hoặc event burst không gây hóa đơn ngoài dự kiến.

### 6.4 Native OSSEvents: payload và handler

Event native có root **events** là mảng, mỗi record có **eventName, eventTime, region, oss.bucket.name, oss.object.key** và các field khác:

~~~json
{
  "events": [
    {
      "eventName": "ObjectCreated:PutObject",
      "eventSource": "acs:oss",
      "eventTime": "2026-11-29T02:00:00.000Z",
      "region": "ap-southeast-1",
      "oss": {
        "bucket": {"name": "orders-media-lab"},
        "object": {
          "key": "source/a.jpg",
          "size": 15360,
          "eTag": "example-only"
        }
      }
    }
  ]
}
~~~

Đây là **payload rút gọn để học**, không phải toàn bộ cấu trúc JSON được OSS phát hành. Một invocation có thể chứa nhiều records; code cần lặp qua từng record và có chiến lược lỗi từng phần.

~~~python
# index.py — parser OSS native, CHƯA thực sự download/resize/upload
import json
import logging

log = logging.getLogger(__name__)
ALLOWED_BUCKET = "orders-media-lab"
SOURCE_PREFIX = "source/"

def handler(event, context):
    payload = json.loads(event) if isinstance(event, (str, bytes)) else event
    records = payload.get("events")
    if not isinstance(records, list) or not records:
        raise ValueError("Missing native OSS events array")

    accepted = 0
    for rec in records:
        oss = rec.get("oss") or {}
        bucket = (oss.get("bucket") or {}).get("name")
        key = (oss.get("object") or {}).get("key")
        event_name = rec.get("eventName")

        if bucket != ALLOWED_BUCKET:
            raise ValueError("Unexpected bucket")
        if not isinstance(key, str) or not key.startswith(SOURCE_PREFIX):
            log.warning("Skipping object outside source prefix")
            continue
        if not key.lower().endswith((".jpg", ".jpeg")):
            continue
        if event_name not in ("ObjectCreated:PutObject",
                              "ObjectCreated:CompleteMultipartUpload"):
            continue

        # Production: normalize/decode key per OSS event specification,
        # use function role STS to read object, validate file and size,
        # claim idempotency atomically, write output under processed/,
        # commit success; raise on recoverable errors for retry.
        log.info("eligible event in permitted bucket")
        accepted += 1

    return {"acceptedRecords": accepted}
~~~

Code trên chỉ giúp phân biệt **event structure và filtering**. Chưa có kiểm tra file độc hại, chưa thực hiện OSS SDK/credentials, chưa có atomic idempotency claim, chưa xử lý đầy đủ lỗi partial batch. Production cần xử lý URL-encoded key theo event spec và **không coi eTag luôn là hash MD5 hoặc khóa nghiệp vụ duy nhất**.

### 6.5 Idempotency cho xử lý object

Một event có thể tới lại khi retry hoặc được gửi từ nhiều nguồn. Nên tạo **idempotency key** dựa trên danh tính object được xử lý, ví dụ:

~~~text
jobKey = hash(bucketName, objectKey, versionId hoặc định danh nội dung ổn định, operation)

Business state:
  UNSEEN → PROCESSING → SUCCEEDED
             |
             └── timeout/recoverable failure → retryable
~~~

- Dùng **unique constraint/conditional write/atomic claim** trong database để chỉ một worker sở hữu job.
- Cần giải pháp cho claim bị kẹt nếu worker crash: lease/expiry, ownership token và retry có giới hạn.
- Nếu output đã ghi OSS nhưng DB chưa commit, retry phải **kiểm tra output hiện có** hoặc tạo output bằng tên deterministic và operation idempotent.
- Đừng dùng một biến global của function instance làm lock: FC có thể chạy nhiều instances độc lập.
- Nếu input object có thể bị ghi đè trên cùng key, dùng versioning/định danh version thật để tránh event cũ xử lý nhầm nội dung mới.

## 7. Native OSS so với EventBridge-based OSS trigger

**EventBridge** hỗ trợ định tuyến OSS events trước khi gọi FC. So với native trigger, đường này mở rộng cách lọc và khả năng cross-region, nhưng có thêm các thành phần cấu hình, billing và failure semantics.

| Tiêu chí | Native OSS trigger | EventBridge OSS trigger |
| --- | --- | --- |
| Region | **Bucket và function cùng region** | Có thể triển khai định tuyến cross-region theo EventBridge |
| Prefix/suffix | Một giá trị mỗi loại | **Nhiều prefix/suffix** |
| Regular expressions | Không | Không |
| Số trigger | Tối đa **10 native/bucket** | Có thể vượt giới hạn native; còn quota riêng của EventBridge |
| Rule overlap | Tổ hợp event + prefix + suffix trùng/overlap bị kiểm tra | Có thể có nhiều event rules cùng match, cần kiểm soát duplicate |
| Payload | **OSSEvents** root events | **CloudEvents** hoặc **RawData** được chọn |
| Invocation mode | Theo cấu hình native tích hợp | Hỗ trợ sync/async tại phần cấu hình EventBridge trigger |
| Retry/DLQ | Theo cơ chế invoke và event source | Có advanced trigger settings và EventBridge policies |
| Phí | OSS requests + FC + logs/network | Có thể thêm EventBridge usage và các đích/queues liên quan |

### 7.1 Cấu hình EventBridge-based OSS

1. Kích hoạt **EventBridge** và cho phép các role/service-linked permissions được yêu cầu.
2. Vào **FC → Functions → Function Details → Trigger → Create Trigger** rồi chọn trigger OSS theo đường **EventBridge-based**.
3. Chọn bucket, **một hoặc nhiều** prefixes/suffixes, OSS event types.
4. Chọn **CloudEvents hoặc RawData** push format phù hợp với parser của handler.
5. Chọn sync/async và cấu hình retry/dead-letter/failure route theo khả năng của trigger.
6. Test bằng event mẫu và event OSS thật, kiểm tra logs và event bus metrics.

**CloudEvents không giống OSSEvents native.** Nếu chuyển function từ native sang EventBridge mà không sửa handler, lỗi parse root events là tình huống thường gặp. EventBridge trigger có thể cần một khoảng thời gian ngắn sau tạo mới bắt đầu nhận event (tài liệu nêu khoảng 30 giây); đừng dùng khoảng trễ này làm SLA.

### 7.2 Ví dụ CloudEvents (rút gọn)

~~~json
{
  "specversion": "1.0",
  "id": "demo-event-id",
  "source": "acs.oss",
  "type": "oss:ObjectCreated:PutObject",
  "time": "2026-11-29T02:00:00Z",
  "data": {
    "eventSource": "acs:oss",
    "eventName": "ObjectCreated:PutObject",
    "oss": {
      "bucket": {"name": "orders-media-lab"},
      "object": {"key": "source/a.jpg"}
    }
  }
}
~~~

EventBridge có thêm metadata như **subject, aliyunaccountid, region** tùy cấu hình; **RawData** bỏ lớp CloudEvents metadata theo chế độ chọn. Handler production phải đọc **schema thực tế từ Test Function** của chính trigger đang dùng, validate **source/type/bucket** và bảo vệ khỏi duplicate.

### 7.3 Một event cần kích hoạt nhiều công việc?

Nếu cùng một ObjectCreated phải đồng thời tạo thumbnail, scan virus và lập search index:

- Có thể dùng **EventBridge rules** để fan-out tới các function khác nhau.
- Hoặc có một function nhận event và phát message tới MQ để các consumers độc lập xử lý.
- Tách trách nhiệm, quyền và retry: lỗi thumbnail không nhất thiết khiến scan virus bị chạy lại.
- Không tạo nhiều native OSS triggers trùng rule rồi dựa vào thứ tự xử lý không được cam kết.

## 8. Time Trigger: chạy function định kỳ

**Time trigger** gọi function tại một thời điểm hoặc theo chu kỳ, không cần HTTP client hay OSS upload. Các trường hợp điển hình: tổng hợp báo cáo mỗi đêm, dọn dữ liệu hết hạn, kiểm tra trạng thái hợp đồng, cập nhật cache, gửi thông báo định kỳ.

### 8.1 Ba kiểu lịch

| Kiểu | Ví dụ | Khi dùng |
| --- | --- | --- |
| **Interval** | Mỗi 15 phút | Poll backlog nhỏ/đồng bộ dữ liệu theo nhịp |
| **Select Custom Time** | Mỗi ngày 02:00 theo múi giờ chọn | Lịch nghiệp vụ dễ kiểm tra trên UI |
| **Custom Cron** | Cron 6 trường của FC và timezone | Lịch nhiều điều kiện/giờ chính xác |

**Cron của FC không nhất thiết giống cron 5 trường trên Linux**. Tài liệu FC dùng **sáu thành phần**, ví dụ **0 0 4 * * *** để chạy lúc 04:00 UTC mỗi ngày:

~~~text
0    0    4    *    *    *
giây phút giờ  ngày tháng thứ

# 02:00 giờ Việt Nam (UTC+7) = 19:00 UTC ngày trước.
0 0 19 * * *

# Minh họa có timezone định danh, nếu region hỗ trợ cú pháp CRON_TZ:
CRON_TZ=Asia/Ho_Chi_Minh 0 0 2 * * *

# Mỗi 15 phút có thể chọn Interval=15 minutes trong console,
# hoặc cú pháp @every 15m nếu API/trigger mode đang dùng hỗ trợ.
~~~

**Mốc giờ Việt Nam:** 02:00 ngày 30/11 tại TP.HCM tương ứng **19:00 UTC ngày 29/11**. Vì cron UTC chạy theo ngày UTC, phải kiểm tra lịch qua **lần chạy thật** hoặc công cụ kiểm tra cron, nhất là các biểu thức ngày đầu tháng/cuối tháng.

Theo tài liệu **Time triggers** cập nhật 19/03/2026, cron chạy theo **UTC mặc định**, còn **CRON_TZ** cho phép chọn múi giờ khi cấu hình tương ứng được hỗ trợ. Với múi giờ có **DST**, một thời điểm local có thể lặp hoặc bị bỏ qua khi chuyển giờ; cần chọn lịch tránh khoảng giao mùa. **Asia/Ho_Chi_Minh** hiện không dùng DST, nhưng vẫn nên lưu triggerTime UTC để kiểm toán.

### 8.2 Cấu hình Time Trigger trong Console

1. Chọn **Functions → function báo cáo → Trigger → Create Trigger → Time Trigger**.
2. Đặt name **daily-report**, chọn version/alias đã kiểm thử.
3. Chọn **Interval, Custom Time** hoặc **Custom Settings/Cron Expression**.
4. Thiết lập timezone rõ ràng; với báo cáo 02:00 giờ Việt Nam, tránh vô tình đặt 02:00 UTC thành **09:00 giờ Việt Nam**.
5. Chọn **Trigger Message** ngắn, ví dụ tên công việc hoặc khoảng kỳ báo cáo. Giới hạn payload theo docs là **128 KB**; không đưa passwords/AccessKeys.
6. Tạo trigger, xem **next execution** nếu UI hiển thị, chạy Test Function với sample event và theo dõi lần chạy thực tế.

### 8.3 Timer event format

Time trigger truyền JSON có các trường **triggerTime, triggerName, payload**:

~~~json
{
  "triggerTime": "2026-11-29T19:00:00Z",
  "triggerName": "daily-report",
  "payload": "{\"job\":\"orders-daily-report\",\"version\":\"v1\"}"
}
~~~

**payload là string do người tạo trigger nhập**, có thể chứa một chuỗi JSON-serialized. Nếu dùng JSON bên trong payload, parse thêm lần nữa; đừng giả định payload luôn là object. TriggerTime là thời điểm được scheduler phát, **không tự bằng business_date** khi cần tổng hợp theo múi giờ.

### 8.4 Python handler kiểm tra lịch (lab)

~~~python
# index.py — Event Function Python built-in
import json
import logging
from datetime import datetime, timezone

log = logging.getLogger(__name__)

def handler(event, context):
    evt = json.loads(event) if isinstance(event, (str, bytes)) else event
    trigger_name = evt.get("triggerName")
    trigger_time = evt.get("triggerTime")
    raw_payload = evt.get("payload", "")
    if trigger_name != "daily-report":
        raise ValueError("Unexpected timer trigger")
    if not isinstance(trigger_time, str):
        raise ValueError("Missing triggerTime")

    params = json.loads(raw_payload) if raw_payload else {}
    if params.get("job") != "orders-daily-report":
        raise ValueError("Unexpected job type")

    # Production: xác định business_date theo Asia/Ho_Chi_Minh,
    # atomic claim (job_name, business_date), chạy truy vấn read-only,
    # ghi báo cáo OSS và commit trạng thái thành công.
    log.info("daily report scheduled at %s", trigger_time)
    return {"accepted": True, "triggerTime": trigger_time}
~~~

Đoạn code chỉ parse/validate, **chưa tổng hợp dữ liệu RDS**; phải có role, connection/timeouts, retry/idempotency và business_date calculation. Nếu timer dùng trigger message không phải JSON, sửa parser cho đúng. Không log toàn bộ payload nếu nó chứa dữ liệu nhạy cảm.

### 8.5 Overlapping runs: một cron không bảo đảm chạy độc quyền

Ví dụ job chạy **20 phút** nhưng trigger đặt mỗi **15 phút**; invocation thứ hai có thể bắt đầu khi job trước chưa hoàn tất. Giải pháp:

- Chọn interval lớn hơn thời gian xử lý tối đa nếu có thể.
- Dùng **distributed lock** trong RDS/Redis/Tablestore với lease, fencing token và kiểm tra hết hạn.
- Dùng **unique key theo job_name + business_date/time_window** để retry không tạo báo cáo trùng.
- Nếu workload quá dài, timer chỉ **enqueue công việc** vào MQ/CloudFlow hoặc async task, không giữ toàn bộ logic trong một invocation.
- Nếu job đã chạy trễ, phải có chiến lược **catch-up/backfill** chứ không mặc định scheduler sẽ bù đủ mọi kỳ.

~~~text
Trigger: mỗi 15 phút
Job A bắt đầu 01:00, kết thúc 01:20
Job B bắt đầu 01:15 → có 5 phút overlap

Không dùng biến global locked=True trong function:
FC có thể tạo nhiều runtime instances đồng thời.
Phải dùng một datastore/lock service có thao tác atomic.
~~~

## 9. Phân quyền và bảo mật xuyên suốt ba trigger

Serverless giảm trách nhiệm **quản trị OS và compute nền**, nhưng không giảm trách nhiệm **IAM, dữ liệu, network và xác thực ứng dụng**. Một function bị cấp OSS FullAccess rồi mở HTTP endpoint No Authentication là cấu hình rủi ro nghiêm trọng dù server nền được quản lý.

### 9.1 Hai hướng quyền độc lập

~~~mermaid
flowchart LR
    SOURCE["OSS / EventBridge / HTTP Caller / Scheduler"] --> INVOKE["Trigger invokes FC"]
    INVOKE --> FUNC["FC function"]
    FUNC --> DATA["OSS / RDS / SLS / MQ"]
    GRANT["Trigger permission / service role"] -. "Cho phép invoke" .-> INVOKE
    EXEC["Function execution role + STS"] -. "Cho phép API Get/Put" .-> DATA
~~~

| Đối tượng | Quyền cần có | Tránh |
| --- | --- | --- |
| OSS trigger/service role | Gọi function theo tích hợp được hỗ trợ | Quyền đọc/xóa toàn bộ bucket nếu chỉ invoke |
| Execution role xử lý ảnh | GetObject input prefix; PutObject output prefix | OSS FullAccess, RAM AdministratorAccess |
| Execution role báo cáo | Đọc dữ liệu cần thiết và PutObject đúng prefix | Quyền xóa cả database/bucket |
| HTTP backend caller | Invoke function + identity/auth hợp lệ | AccessKey root gắn vào client |
| CI/CD deployer | Deploy functions/triggers đúng dự án | Quản trị mọi cloud services |
| Người dùng cuối | Quyền nghiệp vụ qua API/STS/presigned URL | Bí mật của function role |

**Execution role** cấp STS credentials tạm qua context/SDK được hỗ trợ. Không hardcode AccessKey trong code package, image, logs, configuration hoặc Dockerfile.

### 9.2 Bảo vệ OSS và HTTP inbound

1. OSS bucket **private**, bật **Block Public Access** khi không cần public.
2. Function chỉ đọc **source/** và ghi **processed/**, không được thay bucket ACL.
3. Dùng HTTPS, authN ở HTTP trigger/gateway hoặc function, authZ theo **user/tenant/resource**.
4. Ngăn replay webhook với **timestamp + signature + nonce**, lưu idempotency key theo thời hạn hợp lý.
5. Rate limit/WAF cho public HTTP endpoint; giới hạn body và loại dữ liệu.
6. Không tin **CORS** là firewall hoặc authorization: non-browser clients không bị ràng buộc bởi CORS.
7. Khi dùng OSS event, kiểm tra lại **object existence, version, size, MIME** và content, không chỉ tin metadata trong event.
8. Mã hóa khi lưu/truyền theo yêu cầu, gắn backup/versioning và retention cho dữ liệu quan trọng.

### 9.3 Network dependencies

| Đích của function | Điều cần kiểm tra |
| --- | --- |
| RDS private endpoint | VPC/vSwitch/SG, route, DNS, DB auth, connection timeout |
| OSS internal endpoint | Đúng region, execution role, đường private nếu hỗ trợ |
| External webhook/API | Egress qua Internet/NAT theo FC/VPC mode, TLS, allowlists |
| SLS | Quyền ghi log, retention, không lộ secrets |
| MQ/EventBridge | Trigger/service role, queue/bus quotas và destination policies |

**Cold starts cùng hàng trăm instances** có thể tạo quá nhiều kết nối RDS. Giới hạn database connections, dùng proxy/queue/concurrency và kiểm thử tải đột biến. Không tạo connection hoặc pool không giới hạn ở mỗi invocation.

## 10. Retry, idempotency và xử lý lỗi

**Event được nhận không đồng nghĩa side effect chỉ xảy ra đúng một lần.** Với OSS/EventBridge/async, lời gọi có thể được gửi lại; với HTTP, client tự retry sau timeout. Handler phải thiết kế kết quả **idempotent** để không tạo thêm hóa đơn, tăng số dư hoặc ghi trùng object.

### 10.1 Các tình huống cần phòng thủ

| Trường hợp | Nguy cơ | Biện pháp |
| --- | --- | --- |
| HTTP client timeout sau khi function commit | Client gửi lại POST | Idempotency-Key + kết quả được lưu |
| OSS event retry/duplicate | Cùng ảnh xử lý hai lần | Unique key theo object/version |
| Async handler ném lỗi | FC retry nhiều lần | Bounded retries, backoff, failure destination |
| Quota concurrency bị vượt | Backlog và latency tăng | Concurrency limit, queue metrics, circuit breaker |
| Timer chạy lâu hơn interval | Hai invocation cùng business period | Distributed lease/lock + unique key |
| Output đã PutObject rồi DB commit thất bại | Retry ghi lặp | Output deterministic, conditional commit/reconciliation |

### 10.2 HTTP sync và idempotency key

**Synchronous invocation không được FC tự retry**. Caller nên retry 429/5xx với backoff + jitter và giới hạn số lần, nhưng tránh retry 400 khi input sai. Với POST tạo order/task:

~~~text
idempotency_key = tenant_id + ":" + caller_key

Atomic business state:
  IF key chưa tồn tại:
     INSERT key, status=PROCESSING
     thực hiện nghiệp vụ với transaction/outbox thích hợp
     UPDATE key, status=SUCCEEDED, result=...
  ELSE:
     RETURN kết quả/trạng thái đã lưu
~~~

Không chỉ SELECT rồi INSERT không đồng bộ: hai concurrent calls có thể cùng thấy key chưa có. Dùng unique constraint/conditional write và xử lý lock lease, TTL, lỗi giữa hai bước.

### 10.3 Asynchronous retry và failure destinations

Theo tài liệu **FC Asynchronous invocation** cập nhật **29/10/2026**:

- Lỗi handler thường có **3 retries mặc định**, có thể cấu hình phù hợp từng chế độ.
- Throttling do concurrency có cơ chế retry/backoff và thời hạn riêng.
- Có thể đặt **maximum message lifetime** để tránh chạy task quá cũ.
- **Success/failure destinations** có thể gửi kết quả/context tới FC, EventBridge hoặc MQ theo dịch vụ được hỗ trợ.
- **Task Mode** cho phép xem Enqueued, Running, Succeeded, Failed và trạng thái khác của async tasks.

Không gộp retry của **event source**, **EventBridge**, **FC async** và **business application** thành một số lần cố định. Ghi rõ các tầng retry trong runbook, thử lỗi có chủ đích trong lab.

### 10.4 Poison events, DLQ và replay

1. Phân biệt **permanent error** (schema sai, file độc hại, format không hỗ trợ) và **transient error** (OSS/RDS timeout).
2. Với permanent error, đưa vào quarantine/failure route thay vì lặp mãi.
3. Với transient error, retry có giới hạn, exponential backoff + jitter.
4. Sau khi quá ngưỡng, đẩy **failure destination/DLQ** theo cơ chế đã cấu hình; gửi alert và giữ context tối thiểu.
5. Cung cấp công cụ replay được kiểm soát, không tạo thêm tác dụng phụ khi xử lý lại.

~~~mermaid
flowchart TD
    E["Event / Async Request"] --> V{"Validate"}
    V -->|Permanent invalid| Q["Quarantine / audit"]
    V -->|Valid| C{"Atomic idempotency claim"}
    C -->|Already done| OK["Acknowledge without side effects"]
    C -->|New| WORK["Execute / write output"]
    WORK -->|Success| DONE["Commit + metrics"]
    WORK -->|Transient error| RETRY{"Retry budget left?"}
    RETRY -->|Yes| E
    RETRY -->|No| DLQ["Failure destination + alert"]
~~~

Sơ đồ là **logic ứng dụng đề xuất**, không phải mọi loại trigger đều có DLQ tự động. Phải cấu hình callback/failure destination hoặc EventBridge/MQ theo khả năng thực tế.

## 11. Logging, tracing và monitoring

| Lớp | Metrics và logs | Mục đích |
| --- | --- | --- |
| FC execution | Invocations, errors, duration p50/p95/p99 | Phát hiện lỗi/độ trễ |
| Compute | Memory/vCPU, cold start, concurrency | Sizing và quota |
| HTTP | 4xx/5xx, latency, request ID | Auth, validation, timeout |
| OSS | New objects, matched events, output counts, PUT/GET | Không bỏ sót event hoặc loop |
| Timer | Scheduled counts, actual start, last successful business period | Missed và overlapping runs |
| Async | Queue age, retry, failed/expired, task status | Reliability và backlog |
| Dependencies | RDS connections, OSS latency, MQ backlog | Tránh nhầm lỗi downstream là lỗi FC |
| Billing | CU, min/resident instances, SLS/NAT/OSS usage | Chi phí thật |

### 11.1 Log có cấu trúc

~~~json
{
  "timestamp": "2026-11-29T02:00:00Z",
  "function": "orders-thumbnail",
  "triggerType": "oss-native",
  "requestId": "example-fc-request-id",
  "eventId": "example-event-id",
  "result": "success",
  "durationMs": 381
}
~~~

Không log toàn bộ HTTP Authorization, STS tokens, presigned URLs, ảnh hay thông tin hóa đơn. Dùng **request ID** từ function URL/logs và **OSS event ID / EventBridge event ID** để nối một giao dịch qua nhiều bước.

### 11.2 Các cảnh báo cơ bản

- HTTP 5xx hoặc timeout vượt ngưỡng ở cửa sổ 5–10 phút.
- Có OSS PutObject thử nghiệm nhưng không thấy function invocation.
- Số invocations tăng gấp nhiều lần số source objects mới (nghi loop).
- Async failure destination tăng liên tục hoặc queue age vượt SLO.
- Timer đã qua giờ nhưng chưa có **last_successful_business_period**.
- RDS connection spike, OSS AccessDenied, SLS logging bị tắt.
- Phí compute/OSS/NAT vượt ngân sách hoặc tạo warm instances ngoài ý muốn.

**Function invocation thành công không tự đồng nghĩa giao dịch thành công**. Thêm application metrics/synthetic transaction và kiểm tra output RDS/OSS.

## 12. Mô hình chi phí

FC 3.0 tính theo **resource usage quy đổi thành Compute Unit (CU)**, invocation và chế độ cấu hình instance; có thể phát sinh phí instance idle khi bật minimum/resident capacity. Các sản phẩm OSS, EventBridge, RDS, NAT/EIP, SLS tính phí riêng. Không gán một đơn giá USD cố định cho mọi region.

| Trigger | FC charges | Phí liên quan |
| --- | --- | --- |
| HTTP | Invocation/resource usage, warm capacity nếu chọn | Gateway/WAF, NAT, RDS, logs |
| OSS native | Compute xử lý event/retries | OSS GET/PUT, storage, transfer, SLS |
| EventBridge OSS | FC usage | EventBridge routing, failure destination, OSS |
| Timer | Invocation mỗi kỳ và compute | RDS queries, OSS exports, logging |

### 12.1 Ví dụ định lượng giả định

~~~text
HTTP 100.000 requests/ngày × 30 = 3.000.000 invocations/tháng
OSS 20.000 ảnh/ngày × 30 = 600.000 events gốc/tháng
Nếu avg 1,2 lần xử lý mỗi OSS event do duplicate/retry:
  600.000 × 1,2 = 720.000 executions/tháng
Timer mỗi ngày 1 lần × 30 = 30 executions/tháng

Tổng executions/invocations minh họa ≈ 3.720.030 / tháng
~~~

Đây **không phải hóa đơn USD**. Phải cộng CPU/memory/duration, min instances nếu có, OSS GET/PUT, EventBridge, SLS, egress, RDS, NAT và phí thành phần khác. Invocations đã nhận và billable invocations có thể khác khi lỗi/rejection/throttling theo chính sách sản phẩm.

~~~text
TCO_month =
    FC_compute_CU_and_invocation_bill
  + Warm_or_resident_capacity_if_any
  + OSS_requests_storage_transfer
  + EventBridge_and_MQ_usage
  + RDS_NAT_network
  + SLS_monitoring_security
  + Operations_incident_cost
~~~

Không kết luận serverless luôn rẻ hơn ECS/ACK: với tải **24/7**, yêu cầu warm p99 và nhiều retries, compute + idle capacity có thể cao; với tải rất thưa, FC thường giúp giảm server idle. So sánh trên **cùng workload, SLO, region và thời gian quan sát**.

## 13. Bài thực hành: tạo ba trigger cho ba function

**Bối cảnh:** một ứng dụng orders-api tại Singapore cần API webhook, biến đổi ảnh upload lên OSS và tổng hợp báo cáo hằng ngày. Mỗi nghiệp vụ có **một function riêng** để dễ test, cấp quyền và đặt retry policy.

| Function lab | Trigger | Input | Output mong đợi |
| --- | --- | --- | --- |
| **orders-http-lab** | HTTP GET/POST | JSON giả lập | HTTP status 200/400/404 và log |
| **orders-oss-lab** | OSS ObjectCreated | source/test.jpg | Log hợp lệ; có thể ghi processed/ trong bài nâng cao |
| **orders-timer-lab** | Time interval/cron | triggerTime + payload | Log period được nhận, không ghi trùng |

### 13.1 Phần A — Chuẩn bị tài nguyên lab

1. Chọn account/region lab được ủy quyền; dùng resource group/tags **environment=lab**, **project=orders-fc**.
2. Tạo một bucket OSS **private + Block Public Access** và object test không chứa dữ liệu nhạy cảm.
3. Tạo execution roles riêng theo nhu cầu: HTTP không cần OSS nếu chỉ echo; OSS chỉ đọc source/ và ghi processed/ nếu tạo thumbnail; timer chỉ đọc nguồn báo cáo và ghi output.
4. Tạo ba functions Python built-in với handler entry point hợp lệ, cấu hình log/monitoring, timeout/memory.
5. Đặt budget alerts và retention ngắn cho logs lab. Không dùng AdministratorAccess cho runtime.

### 13.2 Phần B — HTTP trigger

1. Tạo **orders-http-lab** và deploy Python code mục 5.4.
2. Tạo HTTP trigger, chỉ cho GET và POST, chọn **Signature/JWT/Bearer** phù hợp. Nếu dùng **No Authentication** trong lab thì function không được chạm dữ liệu nhạy cảm và phải dọn ngay sau bài.
3. Test **GET /health**, **POST /orders/validate** với JSON hợp lệ và sai, method/path không hỗ trợ.
4. Đối chiếu HTTP status, headers, body, **X-Fc-Request-Id**, function logs và execution duration.
5. Thử **X-Fc-Invocation-Type: Async** nếu mode được hỗ trợ, xác nhận response 202 khác với task hoàn thành.
6. Thảo luận cách thêm idempotency key nếu POST thật sự ghi vào RDS hoặc phát MQ event.

### 13.3 Phần C — OSS trigger

1. Tạo **orders-oss-lab** và code parser mục 6.4.
2. Gắn native OSS trigger **PutObject** từ bucket cùng region, prefix **source/**, suffix **.jpg**.
3. Chạy **Test Function** với OSSEvents JSON, xác minh parser không chấp nhận bucket lạ và key ngoài source/.
4. Upload **source/test.jpg** bằng đường signed OSS SDK/Console; xác nhận invocation và log.
5. Upload **other/test.jpg**; xác nhận không có invocation tương ứng.
6. Nếu nguồn upload dùng multipart, cấu hình **CompleteMultipartUpload** rồi kiểm tra riêng event hoàn tất.
7. Ở bài nâng cao, ghi ảnh thumb vào **processed/** và xác nhận không có trigger loop.
8. Kiểm tra function role không có quyền **oss:DeleteBucket, oss:PutBucketAcl** hay policy public.

### 13.4 Phần D — Time trigger

1. Tạo **orders-timer-lab** và code mục 8.4.
2. Chọn **interval 5–15 phút** trong thời gian lab để quan sát; không đặt lịch quá ngắn làm bùng invocation.
3. Đặt Trigger Message là chuỗi JSON nhỏ như {"job":"orders-daily-report","version":"v1"}; không đặt mật khẩu hoặc AccessKey.
4. Xem **triggerTime, triggerName, payload** trong logs và đối chiếu với UTC.
5. Sau khi test, chỉnh thành lịch **02:00 theo Asia/Ho_Chi_Minh** hoặc **19:00 UTC của ngày trước**, xác minh lần nổ thực tế.
6. Dựng phương án distributed lock hoặc unique business_date trong database cho trường hợp hai lượt chạy chồng nhau.

### 13.5 Ma trận kiểm thử end-to-end

| Case | Hành động | Kết quả mong đợi |
| --- | --- | --- |
| H1 | HTTP POST JSON đúng | 200 và response struct hợp lệ |
| H2 | HTTP JSON lỗi | 400, không crash/mất dữ liệu |
| H3 | Anonymous request tới HTTP protected | Reject đúng auth method |
| H4 | HTTP async | 202 là đã nhận, không phải đã hoàn tất |
| O1 | OSS source/test.jpg | Có event và invocation |
| O2 | OSS other/test.jpg | Không khớp filter |
| O3 | Output processed/test-thumb.jpg | Không tự kích hoạt lại |
| O4 | Input object không tồn tại do xóa ngay sau event | Lỗi được phân loại, retry/quarantine theo thiết kế |
| O5 | Một event được gửi lại | Không tạo output/DB record trùng |
| T1 | Timer theo lịch | triggerTime và business period đúng |
| T2 | Hai lần timer overlap | Một business period không sinh báo cáo trùng |
| F1 | Simulate transient OSS/RDS timeout | Retry/backoff/failure destination như cấu hình |
| F2 | Tắt/tạo sai IAM policy trong lab có kiểm soát | AccessDenied rõ, không workaround bằng quyền admin |

**Test Function không tương đương test trigger thật.** Test Function kiểm tra parser/code, còn sự kiện thật mới chứng minh event source match, role, permission, region, network và hoạt động khi có tải.

### 13.6 Dọn dẹp lab và chi phí

Sau bài thực hành, **disable/delete triggers**, xóa functions lab theo quyền, dọn các OSS objects đã tạo và kiểm tra EventBridge rules, SLS logstores, NAT/EIP, minimum instances, RDS/MQ resources còn tồn tại. Không xóa bucket, log hoặc dữ liệu thuộc công việc thật. Dùng quy trình change review và kiểm tra hóa đơn sau cleanup.

## 14. Runbook khắc phục sự cố trigger

| Triệu chứng | Nguyên nhân thường gặp | Cách kiểm tra |
| --- | --- | --- |
| HTTP trả 401/403 | Chưa ký request, JWT/Bearer sai, URL bị chặn | Auth mode, signer, time drift, headers, Disable Internet URL |
| HTTP trả 502 | Handler crash, response mapping sai, init runtime lỗi | X-Fc-Request-Id, FC invocation logs, handler traceback |
| Browser tự tải response | Default function URL thêm attachment behavior | Dùng custom domain/headers được hỗ trợ, kiểm tra frontend |
| HTTP 202 nhưng job chưa chạy xong | Async invocation chỉ xác nhận nhận yêu cầu | Xem async tasks, status và failure destination |
| OSS upload không trigger | Event type không khớp PutObject/CompleteMultipartUpload, sai prefix/suffix | Xem OSS API thực tế, trigger config, logs |
| Native OSS trigger tạo không được | Khác region, quá 10 triggers/bucket hoặc filter overlap | Region, bucket rules, EventBridge option |
| OSS trigger bị lặp liên tục | Output ghi vào prefix/bucket cùng trigger | Disable trigger khẩn cấp, kiểm tra prefix và xử lý policy |
| OSS function nhận event nhưng 403 khi đọc ảnh | Trigger role cho invoke có nhưng execution role thiếu GetObject | RAM function role và object ARN/prefix, bucket policy |
| EventBridge OSS handler báo thiếu events | Code parser native áp cho CloudEvents/RawData | Kiểm tra Push Format, data/root schema |
| EventBridge trigger mới chưa hoạt động | Rule chưa active hoặc thiếu role/event bus | Trigger state, chờ kích hoạt, EventBridge delivery metrics |
| Timer chạy lệch 7 giờ | Cron ghi theo UTC nhưng hiểu là giờ Việt Nam | CRON_TZ, cron 6 trường, triggerTime |
| Timer báo cáo trùng | Scheduler overlap/duplicate invoke/retry | Unique business period, distributed lock, logs |
| Không có log | SLS chưa bật, sai role/logstore/retention | Function configuration, log service permissions |
| Thời gian xử lý tăng | Cold start, image lớn, OSS/RDS chậm, thiếu CPU | Duration, memory/CPU, init time, dependency metrics |
| Async task hết hạn | Queue backlog, concurrency quota hoặc timeout/policy | Async message lifetime, task state, CloudMonitor metrics |
| Bill tăng bất thường | Trigger loop, retry storm, idle min instances, OSS egress | Billing details, invocation counts, storage/network |

### 14.1 Quy trình chẩn đoán theo thứ tự

~~~text
Xác nhận: Account + Region + Function + Version/Alias + TriggerName
  ↓
Trigger tồn tại, enabled, event filter/method/timezone đúng?
  ↓
Event source thực tế phát event phù hợp?
  ↓
Invoke permission/service role hợp lệ?
  ↓
Execution role đủ quyền OSS/RDS/MQ?
  ↓
Runtime handler parse đúng loại payload?
  ↓
Function logs + X-Fc-Request-Id + error type + metrics?
  ↓
Downstream state và business idempotency?
  ↓
Retry/DLQ/failure destination + cost impact?
~~~

**Không sửa sự cố bằng cách mở bucket public, tắt HTTP authentication, cấp AdministratorAccess hoặc bỏ giới hạn concurrency**. Cần xác định đúng lớp lỗi trước khi thay cấu hình.

## 15. Mẫu thiết kế production theo trigger

### 15.1 HTTP: webhook nhận đơn hàng

**Mục tiêu:** đối tác gửi POST webhook, API phải xác minh chữ ký và tạo một record đơn hàng duy nhất, tránh nhận hai lần nếu caller timeout.

- HTTP trigger với **Signature/JWT/Bearer** theo giao thức; HTTPS custom domain nếu cần.
- Handler kiểm tra timestamp/nonce/request size/schema trước khi ghi.
- Ghi **idempotency key** vào RDS/Tablestore bằng thao tác atomic.
- Nếu xử lý dài, chỉ enqueue MQ/async task, trả **202 + task ID** cho caller.
- Downstream consumer cập nhật state và có failure route riêng.
- Giám sát HTTP error rate, p95 latency, task completion và số duplicate bị chặn.

### 15.2 OSS: ảnh đại diện người dùng

**Mục tiêu:** sau upload ảnh, tạo thumbnail nhưng không cho chức năng xử lý ảnh đọc hóa đơn hoặc object ngoài phạm vi.

- Bucket private; application tạo signed upload URL hoặc STS theo prefix **source/{tenant}/**.
- Native OSS trigger cho ObjectCreated, suffix ảnh, source prefix.
- Function execution role chỉ đọc source/ và ghi processed/.
- Validate object size/format, chống mã độc, idempotent output key.
- Dùng versioning hoặc immutable object key nếu input có thể thay đổi trong khi job đang chạy.
- Theo dõi failed events, quarantine và retry; không ghi output vào source/.

### 15.3 Time: báo cáo doanh thu mỗi ngày

**Mục tiêu:** mỗi ngày 02:00 theo giờ Việt Nam tạo một báo cáo cho ngày hôm trước, lưu OSS và đánh dấu đã xử lý.

- Time trigger theo timezone **Asia/Ho_Chi_Minh** hoặc chuyển UTC chính xác.
- Handler xác định **business_date = ngày trước tại timezone nghiệp vụ**, không lấy ngày UTC một cách mù quáng.
- Database có unique key theo **job_name + business_date**; dùng lease/lock khi job dài.
- Query dữ liệu trong transaction/snapshot isolation nếu cần consistency.
- Đặt timeout, pagination/checkpoint để tránh một invocation quá dài.
- Ghi kết quả OSS với key deterministic; lưu checksum/row counts và trạng thái hoàn thành.
- Có backfill procedure cho ngày bị bỏ sót và cảnh báo khi last_successful_date chậm hơn lịch.

## 16. Bài tập tự đánh giá

### Tình huống A — Chọn HTTP invocation

Một webhook từ đối tác tạo yêu cầu hoàn tiền. Đối tác sẽ retry nếu HTTP timeout, còn thao tác backend thực tế mất 45 giây.

1. Vì sao HTTP sync có thể khiến đối tác retry dù công việc đã hoàn tất?
2. Thiết kế **HTTP → async task/MQ → RDS** với task ID và callback/query status.
3. Đề xuất idempotency key, TTL và bước atomic claim.
4. Nêu cần dùng Signature/JWT/Bearer ở đâu và authorization ở đâu.
5. Khi HTTP trả 202, đối tác nên kiểm tra kết quả cuối bằng cách nào?

**Gợi ý:** 202 là accepted, không phải refunded; tránh tạo refund thứ hai bằng khóa nghiệp vụ và transaction.

### Tình huống B — Sự kiện OSS lặp vô hạn

Bucket có trigger cho mọi ObjectCreated. Function đọc **source/a.jpg**, tạo **source/a-small.jpg** rồi ghi lại cùng bucket.

1. Vẽ đồ thị vòng lặp invoke và giải thích tác động lên chi phí.
2. Sửa bằng **prefix source/** và **processed/** hoặc tách bucket.
3. Cần thêm kiểm tra nào ở handler ngay cả khi trigger filter đã đúng?
4. Nếu 1 event có thể được retry ba lần, làm sao tránh ba output/DB records?
5. Nếu muốn cùng event khởi chạy 3 bước scan, resize và indexing, nên dùng Native OSS hay EventBridge/MQ và vì sao?

**Gợi ý:** event filter giảm loop; idempotency datastore bảo vệ trước duplicate delivery; EventBridge/MQ hỗ trợ fan-out có kiểm soát.

### Tình huống C — Lịch 02:00 tại Việt Nam

Doanh nghiệp yêu cầu báo cáo lúc 02:00 mỗi ngày theo **Asia/Ho_Chi_Minh**.

1. Chuyển 02:00 giờ Việt Nam sang UTC cho lịch hàng ngày.
2. Giải thích tại sao cron **0 0 2 * * *** không tương ứng 02:00 Việt Nam nếu mặc định timezone UTC.
3. Nêu hai cách cấu hình (CRON_TZ và cron UTC) và cách xác minh.
4. Nếu job mất 90 phút nhưng trigger chạy mỗi giờ thì hậu quả nào xảy ra?
5. Đề xuất unique key và backfill process cho ngày bị trễ/mất.

**Gợi ý:** **02:00 UTC+7 = 19:00 UTC của ngày trước**; dùng cron 6 trường và kiểm tra triggerTime thực tế.

### Tình huống D — Billing và reliability

Một function xử lý 15.000 OSS events/ngày, duration 2 giây, mỗi lần retry tăng số lần chạy trung bình lên 1,1; một Time trigger chạy 1 lần/ngày.

1. Trong tháng 30 ngày có bao nhiêu **OSS events gốc**? Bao nhiêu **executions kỳ vọng** do retry?
2. Tính số lần Time trigger, chưa tính khi retry.
3. Giải thích vì sao executions không thể quy ra giá USD nếu chưa có CPU/memory/CU và các phí khác.
4. Đưa ra các cảnh báo với retry storm, output loops và concurrent function bursts.
5. Phân biệt lỗi handler, throttling quota, event mismatch và IAM AccessDenied trong runbook.

**Gợi ý:** OSS events gốc = **450.000**, executions trung bình = **495.000**, timer = **30**; chưa có cơ sở định giá bằng USD.

## 17. Checklist trước production

- [ ] Đã xác định đúng **HTTP, OSS native/EventBridge hoặc Time** theo nguồn nghiệp vụ.
- [ ] Có function **version/alias** được kiểm thử; không đẩy code thử trực tiếp vào traffic production ngoài quy trình.
- [ ] HTTP chỉ mở methods cần thiết, auth và business authorization đầy đủ.
- [ ] HTTP async trả task ID/status; client không nhầm 202 với thành công nghiệp vụ.
- [ ] OSS native bucket/function đúng region; filter event, prefix, suffix và số triggers không vượt quota.
- [ ] EventBridge parser đúng **CloudEvents/RawData**, không dùng parser native không tương thích.
- [ ] OSS input/output prefix không trùng; handler chống loop và dữ liệu xấu.
- [ ] Time cron/CRON_TZ đã kiểm chứng bằng **triggerTime** và timezone nghiệp vụ.
- [ ] Retry/backoff, idempotency, failure destination/DLQ, replay và timeout có thiết kế rõ.
- [ ] RAM trigger invoke role và function execution role được tách; không cấp quyền admin không cần.
- [ ] Bucket private, VPC, RDS, SLS và credentials có phạm vi tối thiểu.
- [ ] Có monitoring cho HTTP 5xx, function errors, queue age, trigger misses, duplicate/loop, last successful business period.
- [ ] Đã thử event thật, lỗi thật trong lab, rollback và quy trình cleanup.
- [ ] Đã tính FC compute/CU + OSS/EventBridge/RDS/NAT/SLS phí và có budget alarms.

## 18. Tài liệu Alibaba Cloud chính thức

Các nguồn tham khảo dưới đây đã được đối chiếu với tài liệu Alibaba Cloud công bố đến **11/2026**. Khi triển khai production, kiểm tra lại region, runtime, version và các giới hạn hiện tại.

- [Function Compute — Trigger Management](https://www.alibabacloud.com/help/en/functioncompute/manage-triggers) — trigger types, version/alias và quota.
- [Function Compute — Configure an HTTP trigger](https://www.alibabacloud.com/help/en/functioncompute/configure-an-http-trigger-for-a-function-and-invoke-the-function-by-using-http-requests) — methods, authentication và Disable Internet URL.
- [Function Compute — HTTP Trigger Overview](https://www.alibabacloud.com/help/en/functioncompute/http-triggers-overview) — function URL, async invocation, default domain, HTTP headers.
- [Function Compute — Invoke HTTP built-in function](https://www.alibabacloud.com/help/en/functioncompute/http-trigger-invoking-function-1) — request/response event format của FC 3.0.
- [Function Compute — Signature Authentication](https://www.alibabacloud.com/help/en/functioncompute/configure-signature-authentication-for-http-triggers) — ký request và xác thực.
- [Function Compute — OSS triggers and limitations](https://www.alibabacloud.com/help/en/functioncompute/overview-of-oss-trigger) — event types, cross-region, limits và tránh loop.
- [Function Compute — Configure a native OSS trigger](https://www.alibabacloud.com/help/en/functioncompute/configure-a-native-oss-trigger-1) — chọn event, prefix, suffix và trigger role.
- [Function Compute — Process OSS file uploads](https://www.alibabacloud.com/help/en/functioncompute/use-event-functions-to-handle-oss-file-upload-events) — native OSSEvents handler, event/context và STS function role.
- [Function Compute — EventBridge OSS trigger](https://www.alibabacloud.com/help/en/functioncompute/configure-an-eventbridge-based-oss-trigger) — CloudEvents/RawData, multi-prefix và async mode.
- [Function Compute — Time triggers](https://www.alibabacloud.com/help/en/functioncompute/time-triggers) — interval, cron 6 trường, timezone, payload.
- [Function Compute API — TimerTriggerConfig](https://www.alibabacloud.com/help/en/functioncompute/api-fc-2023-03-30-struct-timertriggerconfig) — cronExpression, enable, payload.
- [Function Compute — Asynchronous invocation](https://www.alibabacloud.com/help/en/functioncompute/fc-asynchronous-invocation) — retry, message lifetime, success/failure destinations.
- [Function Compute — Retry mechanism](https://www.alibabacloud.com/help/en/functioncompute/error-handling-1-2) — sync vs async error behavior.
- [Function Compute — Asynchronous tasks](https://www.alibabacloud.com/help/en/functioncompute/asynchronous-task) — task states và quản lý async execution.
- [Function Compute — Troubleshoot trigger failures](https://www.alibabacloud.com/help/en/functioncompute/what-to-do-if-a-trigger-cannot-trigger-function-execution) — source mismatch, IAM và payload.
