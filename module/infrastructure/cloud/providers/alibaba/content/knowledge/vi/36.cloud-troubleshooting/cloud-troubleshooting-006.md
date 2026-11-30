# OSS trả lỗi chữ ký, thời hạn URL hoặc quyền truy cập: chẩn đoán và khắc phục

## 1. Bối cảnh và mục tiêu

Một ứng dụng Spring Boot có thể truy cập Alibaba Cloud Object Storage Service (OSS) thành công từ ECS nhưng lại gặp lỗi khi chạy trên ACK. Cũng một file ảnh, người dùng A tải được còn người dùng B nhận HTTP 403; URL vừa được tạo hoạt động trong vài phút rồi ngừng; hoặc upload trực tiếp từ browser thất bại dù backend đã cấp presigned URL. Các triệu chứng giống nhau ở mức HTTP, nhưng nguyên nhân có thể nằm ở **chữ ký, thời gian, credential STS, RAM policy, bucket policy, object ACL, CORS, endpoint hoặc CDN**.

Bài học này nằm trong chương **Khắc phục sự cố** của module `CLOUD_PROVIDERS_ALIBABA`, module thực hành vận hành Alibaba Cloud từ tài khoản và RAM, VPC, ECS, OSS, RDS tới container, serverless, giám sát, bảo mật và tối ưu chi phí. Trọng tâm là một quy trình điều tra **dựa trên bằng chứng** cho ba nhóm vấn đề:

1. **Chữ ký:** `SignatureDoesNotMatch` hoặc chữ ký V4 không hợp lệ.
2. **Thời hạn:** presigned URL hết hạn, đồng hồ lệch hoặc STS credential hết hiệu lực.
3. **Quyền:** `AccessDenied`, explicit deny, thiếu quyền `oss:GetObject`/`oss:PutObject`, giới hạn truy cập mạng hoặc chính sách bảo vệ public access.

Sau bài học, người học có thể:

- Đọc response XML của OSS, nhận biết `Code`, `Message`, `RequestId`, `HostId`, `EC` và chi tiết quyền khi có.
- Phân biệt **xác thực danh tính**, **kiểm tra chữ ký**, **kiểm tra thời gian**, **ủy quyền thao tác** và **CORS ở browser**.
- Phân tích các tham số `x-oss-*` trên signed URL V4 và quy tắc hết hạn thực tế.
- Khắc phục các lỗi thường gặp về HTTP method, signed headers, URI encoding, endpoint/region, STS token và proxy/CDN.
- Đọc RAM/Bucket Policy để tìm thiếu Allow hoặc explicit Deny, không cấp toàn quyền chỉ để hết lỗi.
- Tạo và kiểm thử presigned URL an toàn bằng OSS SDK cho Java/Spring Boot, có log/trace nhưng không làm lộ URL hoặc secret.
- Xây runbook cho tình huống lỗi production, thực hành tái hiện trong bucket lab và xác minh hồi phục.

**Tình huống xuyên suốt:** dịch vụ `order-api` chạy trên ACK, phát URL tải hóa đơn từ bucket OSS private. Ở môi trường staging mọi thứ hoạt động; sau khi chuyển production, một số người dùng gặp 403. Nhóm phải xác định URL sai chữ ký, đã hết hạn hay bị chính sách quyền chặn, không thay bucket sang `public-read` để “sửa nhanh”.

> **Nguyên tắc an toàn:** presigned URL là một **bearer capability**: bất kỳ ai có URL hợp lệ có thể thực hiện hành động được ký trong khoảng thời gian còn hiệu lực, trong giới hạn các chính sách hiện hành. Không chia sẻ URL hoàn chỉnh, query chứa chữ ký/token, AccessKey hoặc response có dữ liệu khách hàng trong ticket công khai.

## 2. Request tới OSS được kiểm tra qua những lớp nào?

```mermaid
flowchart TD
    U[Client / Browser / Backend] --> D[DNS, TLS, endpoint, region]
    D --> R[OSS nhận HTTP request]
    R --> M{Phương thức xác thực?}
    M -->|Authorization header| H[Kiểm tra chữ ký header]
    M -->|Presigned URL| Q[Kiểm tra chữ ký query]
    M -->|Anonymous| A[Đánh giá public access]
    H --> T[Time / credential / token validity]
    Q --> T
    T --> P[RAM, STS session, bucket policy, ACL, conditions]
    A --> P
    P --> O{Được phép operation?}
    O -->|Có| S[GetObject, PutObject, HeadObject...]
    O -->|Không| E[4xx + OSS error XML]
    H -. mismatch .-> E
    Q -. mismatch .-> E
    T -. hết hạn/lệch giờ .-> E
```

Sơ đồ là **mô hình phân tích**, không khẳng định OSS luôn thực hiện từng bước tuần tự theo thứ tự này; hệ thống có thể kiểm tra các điều kiện song song hoặc trả lỗi sớm. Điểm quan trọng là phải tìm **lớp đầu tiên không thỏa điều kiện**, không suy diễn chỉ từ status code.

### 2.1. Năm lớp thường bị nhầm lẫn

| Lớp | Câu hỏi | Dấu hiệu |
| --- | --- | --- |
| **Địa chỉ đích** | Bucket/key/region/endpoint/Host có đúng không? | `NoSuchBucket`, redirect, `SignatureDoesNotMatch`, TLS/DNS |
| **Danh tính và chữ ký** | Có đúng credential, thuật toán, method, header và canonical request không? | `SignatureDoesNotMatch`, `InvalidAccessKeyId` |
| **Thời gian** | Request date, URL expiry và STS token còn hiệu lực không? | `RequestTimeTooSkewed`, lỗi expiry/token |
| **Ủy quyền** | Principal có `Allow`, có `Deny`/condition nào chặn không? | `AccessDenied` và diagnostic detail |
| **Browser/gateway** | CORS, redirect, proxy hoặc CDN có thay request hay che lỗi gốc không? | Browser CORS error, CDN 403, Host/query bị sửa |

**HTTP 403 không phải là tên nguyên nhân.** Nhiều lỗi chữ ký, URL hết hạn và permission đều có thể trả 403. Phải đọc response body/XML hoặc SDK exception để xác định đúng `Code`.

## 3. Đọc lỗi OSS đúng cách

Phản hồi điển hình khi OSS từ chối một request có dạng XML. Ví dụ minh họa (không phải response thật):

```xml
<?xml version="1.0" encoding="UTF-8"?>
<Error>
  <Code>SignatureDoesNotMatch</Code>
  <Message>The request signature does not match.</Message>
  <RequestId>EXAMPLE-REQUEST-ID</RequestId>
  <HostId>examplebucket.oss-ap-southeast-1.aliyuncs.com</HostId>
  <EC>0002-00000040</EC>
</Error>
```

Những trường cần ghi vào nhật ký sự cố:

| Trường | Vai trò | Quy tắc lưu |
| --- | --- | --- |
| HTTP status | Cho biết nhóm lỗi cấp HTTP | Không coi 403 là nguyên nhân đầy đủ |
| `Code` | Tên lỗi OSS, ví dụ `SignatureDoesNotMatch` | Luôn lưu đúng nguyên văn |
| `Message` | Thông tin bổ sung cho lỗi | Có thể chứa dữ liệu kỹ thuật cần review |
| `RequestId` | ID phục vụ tra cứu log và yêu cầu hỗ trợ | Giữ nguyên, cùng UTC timestamp và region |
| `HostId` | Endpoint OSS thực tế xử lý request | Giữ để phân biệt region/domain |
| `EC` | Mã lỗi chi tiết (nếu trả về) | Dùng tìm tài liệu xử lý đúng trường hợp |
| `AccessDeniedDetail` | Principal/action/policy/deny explanation (khi có) | Chỉ chia sẻ nội bộ theo quyền, redaction |
| `StringToSign` / `SignatureProvided` | Một số thông tin debug chữ ký ở trường hợp cụ thể | Không đưa lên public log/ticket; không suy ra secret |

Trong response HTTP có thể có `x-oss-request-id` để đối chiếu. Nếu truy cập qua CDN, phân biệt ID ở CDN và ID ở OSS origin; một HTTP 403 có thể được CDN trả từ cache mà **không có request mới tới OSS**.

### 3.1. Ví dụ ánh xạ triệu chứng

| HTTP/Code | Ý nghĩa thường gặp | Hướng điều tra đầu tiên |
| --- | --- | --- |
| `403 SignatureDoesNotMatch` | Chữ ký client khác chữ ký OSS tính | Method, signed headers, key/encoding, credential, endpoint |
| `403 RequestTimeTooSkewed` | Timestamp request lệch quá giới hạn cho phép | Clock/NTP/UTC của signer và client |
| V4 expiry, `EC 0002-00000236` | Request đến sau `x-oss-date + x-oss-expires` | Timestamp, TTL, cache URL, STS expiry |
| V4 not yet valid, `EC 0002-00000235` | Request đến quá sớm so với sign date | Clock signer chạy nhanh, lệch giờ |
| `403 AccessDenied` | Principal hoặc anonymous request bị từ chối | RAM, bucket policy, ACL, conditions, Block Public Access |
| `InvalidAccessKeyId` | AK ID không hợp lệ/không nhận diện | Nguồn credential và tài khoản đúng |
| STS token error/expired | Token thiếu, trộn sai bộ hoặc quá hạn | STS session, role, SDK refresh |
| `NoSuchKey` | Key/version không tồn tại hoặc URL trỏ sai | Object key, case, versionId, prefix |
| CORS `AccessForbidden`/browser blocked | CORS preflight/rule không khớp | Origin, OPTIONS, allowed methods/headers |
| `400 Bad Request` | Request format/body/header không hợp lệ | Cấu trúc HTTP, operation, SDK |

Tên `Code`/`EC` thực tế có thể khác tùy API, signature V1/V4, cách gọi qua proxy và thời điểm cập nhật sản phẩm. **Phải ưu tiên response trả về**, không ép mọi HTTP 403 thành cùng một lỗi.

## 4. Chữ ký V4 trên OSS là gì?

Alibaba Cloud khuyến nghị dùng **OSS Signature Version 4 (V4)** và OSS SDK để ký request. Chữ ký giúp OSS xác định request do bên có credential hợp lệ tạo, gắn với các trường HTTP được ký; nhưng **chữ ký hợp lệ không tự cấp quyền** đối với bucket/object.

### 4.1. Hai cách đưa chữ ký vào request

1. **Authorization header:** backend/ECS/ACK SDK ký request ngay khi gửi, phù hợp giao tiếp server-to-server. Chữ ký V4 có scope `date/region/oss/aliyun_v4_request`.
2. **Presigned URL:** backend cấp URL có `x-oss-*` query để browser/ứng dụng thứ ba GET/PUT trực tiếp trong thời gian ngắn; client nhận URL **không cần** biết AccessKey secret.

**Không dùng URL ký cho GET rồi gửi HEAD**: HTTP method là một thành phần của canonical request. Một lệnh `curl -I` dùng HEAD có thể trả `SignatureDoesNotMatch` dù cùng URL hoạt động với GET.

### 4.2. Canonical request và nguyên nhân mismatch

Trong V4, signature phụ thuộc vào biểu diễn chuẩn của các phần request:

```text
CanonicalRequest =
  HTTP Method + "\n" +
  Canonical URI + "\n" +
  Canonical Query String + "\n" +
  Canonical Headers + "\n" +
  Additional Signed Headers + "\n" +
  Hashed Payload
```

Đây là mô hình rút gọn dựa trên tài liệu chữ ký V4. Cách canonicalize, sort, encode, payload hash và các header bắt buộc phải theo chính xác **phiên bản signature/SDK**. Nếu tự viết signer, một khác biệt ở method, query, host, byte UTF-8, whitespace, capitalization của header hoặc ký tự URL có thể khiến OSS tính signature khác.

**Ví dụ:** backend ký `PUT /invoices/2026-11/report%20A.pdf` với `Content-Type: application/pdf`, nhưng browser upload bằng `POST multipart/form-data` tới cùng URL. Chữ ký PUT không xác thực được request POST đó; cách xử lý là sửa **phương thức upload**, không nới RAM permission.

### 4.3. Signature V1 và V4 không dùng chung các tham số

| Đặc điểm | V1 (legacy) | V4 (khuyến nghị) |
| --- | --- | --- |
| Dấu hiệu URL | `OSSAccessKeyId`, `Expires`, `Signature` | `x-oss-signature-version=OSS4-HMAC-SHA256` và `x-oss-*` |
| Mốc hết hạn | `Expires` theo Unix timestamp | `x-oss-date` cộng `x-oss-expires` giây |
| Phạm vi ký | Theo chuẩn canonicalization V1 | Scope có date + region + `oss` + `aliyun_v4_request` |
| Hướng khắc phục | Xem đúng tài liệu V1 nếu hệ thống cũ | Ưu tiên nâng SDK và dùng V4 |

Đừng nhìn URL V4 rồi tìm `Expires`; cũng đừng lấy `x-oss-expires` làm Unix timestamp. Khi di chuyển sang SDK mới, phải ghi rõ ký V4 và kiểm thử URL được client cũ sử dụng.

## 5. Đọc presigned URL V4 và tính thời hạn

Một URL minh họa, signature/token được thay bằng giá trị giả:

```text
https://examplebucket.oss-cn-hangzhou.aliyuncs.com/invoices/sample.pdf
?x-oss-signature-version=OSS4-HMAC-SHA256
&x-oss-credential=AKID_REDACTED%2F20261129%2Fcn-hangzhou%2Foss%2Faliyun_v4_request
&x-oss-date=20261129T100000Z
&x-oss-expires=600
&x-oss-additional-headers=host
&x-oss-signature=SIGNATURE_REDACTED
```

Phần xuống dòng chỉ để đọc, không phải URL thực có thể dùng ngay. Với V4:

| Tham số | Vai trò |
| --- | --- |
| `x-oss-signature-version` | Thuật toán, thông thường `OSS4-HMAC-SHA256` |
| `x-oss-credential` | AK ID và scope ngày/region/dịch vụ, không chứa AK secret |
| `x-oss-date` | UTC time dùng ký, dạng `yyyyMMdd'T'HHmmss'Z'` |
| `x-oss-expires` | Thời hạn URL tính bằng **giây**, từ `x-oss-date` |
| `x-oss-signature` | Chữ ký được tính; **không được chỉnh sửa** |
| `x-oss-additional-headers` | Những header được đưa thêm vào phép ký; có thể gồm `host` |
| `x-oss-security-token` | Cần có khi tạo URL bằng STS temporary credentials |

Với URL mẫu:

```text
Signed at:       2026-11-29 10:00:00 UTC
x-oss-expires:   600 seconds
URL expiry:      2026-11-29 10:10:00 UTC
```

Theo tài liệu OSS V4 cập nhật tháng 9/2026:

- Với AccessKey pair, `x-oss-expires` trong khoảng **1–604.800 giây (7 ngày)**.
- Với STS temporary credentials, tối đa **43.200 giây (12 giờ)** trong giới hạn URL; **token có thể hết hạn sớm hơn**.
- Khoảng hợp lệ về mốc thời gian cơ bản: `x-oss-date - 15 phút ≤ thời điểm nhận request ≤ x-oss-date + x-oss-expires`.
- Nếu thời điểm nhận request quá sớm hoặc quá muộn, OSS có thể trả mã lỗi thời gian V4 tương ứng.

### 5.1. Thời hạn hiệu dụng của URL ký bằng STS

Với URL ký bằng STS, quyền dùng URL còn bị giới hạn bởi expiration của **STS session**. Mô hình thực tế:

```text
effective_expiry = min(
  x_oss_date + x_oss_expires,
  STS_credential_expiry
)
```

Ví dụ:

| Mốc | Giá trị |
| --- | --- |
| 09:00 UTC | Signer nhận STS credential, hết hạn 09:20 |
| 09:10 UTC | Signer cấp URL V4 `expires=3600` (60 phút) |
| 09:20 UTC | STS credential hết hạn |
| 10:10 UTC | Hết hạn theo thời gian khai báo trên URL |

Mặc dù URL mang TTL một giờ, **nó có thể ngừng hoạt động từ 09:20 UTC** vì credential đã hết hạn. Khi retry, backend nên lấy/refresh credential hợp lệ và tạo URL mới; không “gia hạn” bằng cách sửa `x-oss-expires` trên URL cũ.

### 5.2. URL vừa tạo đã hết hạn?

Các tình huống:

- Server signer có đồng hồ chạy chậm/nhanh, dùng local timezone sai khi tự tính giờ.
- Cấp URL ngay trước khi credential STS hết hạn.
- API/browser/CDN cache lại một URL có TTL ngắn rồi gửi cho người dùng sau nhiều phút.
- Frontend nhận URL từ database/queue trước đó và dùng lại cho lần tải sau.
- URL được tạo cho region/host/path này nhưng bị redirect/rewrite tới host/path khác.
- Phần query bị URL decoder/encoder thay đổi khi lưu trong JSON, HTML hoặc truyền qua proxy.

**Không sửa timestamp/query thủ công.** Tạo signed URL mới bằng SDK, sử dụng TTL ngắn hợp lý với thời gian thực mà client cần và giới hạn phù hợp với STS. Nếu request có thể được đưa vào queue lâu, hãy ký **gần thời điểm sử dụng**, không ký sẵn một URL có thể cũ trước khi worker chạy.

## 6. Quy trình điều tra 403 trong 10 bước

```mermaid
flowchart TD
    A[Client nhận lỗi 4xx] --> B[Đọc OSS Code, EC, RequestId, HostId]
    B --> C{Lỗi nào?}
    C -->|SignatureDoesNotMatch| D[Kiểm method, signed headers, path, query, host, region]
    C -->|Expired/TimeSkew| E[Đối chiếu UTC, x-oss-date, TTL, STS expiration]
    C -->|AccessDenied| F[Kiểm principal, action, resource, policy/ACL/conditions]
    C -->|CORS/browser| G[Kiểm preflight OPTIONS, Origin, allowed headers]
    D --> H[Tạo URL mới bằng SDK, request nguyên vẹn]
    E --> H
    F --> I[Chỉnh policy tối thiểu có review]
    G --> J[Chỉnh CORS chính xác và retest]
    H --> K[GET/PUT test trong bucket lab]
    I --> K
    J --> K
    K --> L{Thành công và policy đúng?}
    L -->|Không| B
    L -->|Có| M[Xác nhận SLO, log, thông báo và đóng incident]
```

Trình tự chi tiết:

1. **Ghi scope:** ai bị lỗi, môi trường, OSS bucket/key (ẩn dữ liệu nhạy cảm), region, thời điểm UTC, operation và ảnh hưởng nghiệp vụ.
2. **Xác định nơi trả lỗi:** browser, CDN, WAF/proxy, API backend hay OSS origin; tìm response XML gốc nếu có.
3. **Lưu bằng chứng tối thiểu:** status, `Code`, `EC`, `RequestId`, `HostId`, method, endpoint, user agent, app version và correlation ID. Không copy URL chứa signature.
4. **Kiểm tra địa chỉ:** bucket nằm region nào, endpoint `oss-<region>.aliyuncs.com` hay `-internal`, host có bị CNAME/proxy rewrite không.
5. **Kiểm tra danh tính:** signer dùng RAM user/role nào, AK/STS có đúng account và được refresh không.
6. **Kiểm tra chữ ký và thời gian:** V1/V4, method, signed headers, encoding, `x-oss-date`/`Expires`, khoảng hết hạn STS.
7. **Kiểm tra quyền:** policy action/resource, bucket policy, ACL, explicit Deny, source IP/VPC conditions, Block Public Access.
8. **Thử trên object lab:** cùng method, endpoint, headers với một URL mới, không nới quyền production chỉ để chẩn đoán.
9. **Khắc phục có kiểm soát:** sửa một yếu tố tại một thời điểm, có owner/change ID và rollback; không xóa mọi policy.
10. **Xác nhận hồi phục:** GET/PUT, browser flow, tenant isolation, latency/error rate, audit và khả năng tự làm mới token.

## 7. SignatureDoesNotMatch: kiểm tra từng thành phần

### 7.1. AccessKey không đúng hoặc credential bị trộn

Nếu signer chọn nhầm AccessKey ID/secret, OSS không tạo được chữ ký khớp. Với STS, ba thành phần **AccessKey ID, AccessKey Secret, SecurityToken** phải đến từ **cùng một phiên**. Trộn AccessKey từ environment với token từ một role khác có thể khiến request thất bại.

Đặc biệt trên ECS/ACK:

- Container có biến môi trường `OSS_ACCESS_KEY_ID` cũ có thể được SDK ưu tiên thay cho RRSA/instance role theo provider chain.
- Hai pods khác revision có thể sử dụng các credential provider khác nhau.
- Container image chứa credential cũ là lỗi bảo mật nghiêm trọng, không nên khắc phục bằng cách hardcode credential mới.
- Cần kiểm tra credential source bằng metadata an toàn, không log `AccessKeySecret` hoặc STS token.

**Hành động:** xác nhận identity qua RAM/RRSA/STS session và đường provider thực tế; loại bỏ cấu hình credential tĩnh không cần thiết, dùng SDK credential provider được hỗ trợ và thử lại trên object test.

### 7.2. Sai region, endpoint hoặc Host

V4 đưa **region** vào scope ký. Nếu bucket ở `ap-southeast-1` mà code ký với region `cn-hangzhou`, request có thể thất bại. Tương tự, gửi tới hostname khác sau khi ký có thể làm khác canonical request, nhất là khi `host` được ký.

Ví dụ đúng về cấu trúc:

```text
Bucket region:  ap-southeast-1
Public host:    examplebucket.oss-ap-southeast-1.aliyuncs.com
Internal host:  examplebucket.oss-ap-southeast-1-internal.aliyuncs.com
V4 sign region: ap-southeast-1
```

Không hoán đổi public/internal URL đã ký bằng cách thay hostname trong chuỗi. Nếu cần dùng endpoint khác, **tạo lại chữ ký cho endpoint sẽ dùng** theo SDK/algorithm; cân nhắc chính sách network và khả năng client truy cập endpoint. Client Internet thường không dùng được internal endpoint dành cho cloud resources cùng region.

### 7.3. HTTP method khác với method đã ký

| Method được ký | Request thực | Kết quả cần mong đợi |
| --- | --- | --- |
| `GET` | `GET` | Có thể thành công nếu còn hạn và đủ quyền |
| `GET` | `HEAD` | Có thể không khớp signature |
| `PUT` | `PUT` | Có thể thành công nếu headers/body rules khớp |
| `PUT` | `POST multipart/form-data` | Không phải cùng operation, thường thất bại |
| `DELETE` | `GET` | Không phải quyền/method tương ứng |

Một lỗi debug phổ biến là chạy `curl -I "<signed-GET-url>"` để “kiểm tra header”. `-I` gửi HEAD, làm thay method. Muốn thử một GET signed URL, **dùng GET**, có thể bỏ output ra file an toàn; không dùng HEAD làm phép thử chữ ký GET.

### 7.4. Header đã ký khác header request

Với upload URL ký cho PUT, nếu signer đưa `Content-Type`, `Content-MD5` hoặc các `x-oss-*` headers vào chữ ký, client phải gửi đúng những giá trị được yêu cầu. Các trường hợp dễ lỗi:

- Backend ký `Content-Type: application/pdf`, browser gửi `application/octet-stream`.
- SDK ký một `x-oss-meta-*` header, proxy loại bỏ hoặc đổi nội dung.
- Header `Host` bị CDN/reverse proxy thay đổi.
- Trình duyệt gửi thêm header làm preflight CORS thất bại; lỗi này **khác** chữ ký không khớp nếu header thêm không nằm trong signed set.
- Middleware thêm query parameter xử lý ảnh `x-oss-process` hoặc versionId sau khi URL đã ký mà không tạo lại chữ ký.

**Không thêm/chỉnh header đã ký để “thử” trên production.** So request được signer dùng và request thực tế gửi đi. Với SDK thế hệ mới, API presign có thể trả cả **method, URL, signed headers**; phải chuyển đủ thông tin đó tới client theo hợp đồng upload.

### 7.5. URI encoding, key có dấu và ký tự đặc biệt

Các object keys này khác nhau:

```text
reports/2026/Q4 final.pdf
reports/2026/Q4+final.pdf
reports/2026/Q4%20final.pdf
reports/2026/q4 final.pdf
```

`+` có thể bị URL parser coi là space trong **query string** nếu xử lý như form encoding; dấu `%` nếu bị encode hai lần thành `%25` sẽ thay bytes. Key là case-sensitive; nhiều hệ thống tự normalize dấu `/`, Unicode hoặc path segments.

Quy tắc:

1. Lưu object key gốc dưới dạng một chuỗi **logic** trong ứng dụng, để OSS SDK thực hiện ký/encode.
2. Không gọi `URLDecoder.decode` hoặc `URLEncoder.encode` lên **toàn bộ signed URL** rồi dùng lại.
3. Không nối bằng tay `?download=...` hay `&x-oss-process=...` vào URL đã ký.
4. Khi truyền URL trong JSON, HTML, QR hoặc email, đảm bảo phần `&`/`%` không bị HTML entity conversion hoặc double-encoding.
5. Với các key có Unicode, space, `+`, `%`, `#`, `?`, viết test case có round-trip qua client/proxy/CDN.
6. Nếu client copy URL qua phần mềm chat, email hoặc link shortener, kiểm tra dịch vụ có làm mất query hay đổi thứ tự/giá trị không.

Mặc dù canonicalization có quy tắc sort query, **đừng dựa vào việc tự reorder/rewrite URL sau ký**. Giữ nguyên URL do SDK trả về để loại bỏ một lớp lỗi.

### 7.6. Conditional signing theo IP/VPC và proxy

Một số cơ chế ký hoặc chính sách truy cập giới hạn theo source IP, CIDR hay VPC. Nếu user đổi mạng di động, request đi qua NAT/CDN hoặc địa chỉ IP quan sát ở OSS khác dự kiến, yêu cầu có thể bị từ chối.

Cần phân biệt:

- **Điều kiện nằm trong signature** theo API sử dụng: có thể dẫn tới `SignatureDoesNotMatch`.
- **Điều kiện nằm trong RAM/bucket policy**: có thể dẫn tới `AccessDenied`.
- **Referrer/anti-hotlink, CORS, WAF/CDN access policy**: biểu hiện và điểm chặn khác nhau.

Không vô hiệu hóa whitelist toàn bucket để sửa một client. Tìm chính xác **địa chỉ nguồn nhìn từ OSS** và quy tắc đã ký/cấp quyền, sau đó cập nhật ít nhất có thể.

## 8. URL hết hạn và RequestTimeTooSkewed

### 8.1. Đối chiếu UTC thay vì nhìn đồng hồ local

Khi tự thiết kế signer, cần thống nhất:

```text
Signer time (UTC):    2026-11-29T10:00:00Z
URL TTL (seconds):    600
Expected end (UTC):  2026-11-29T10:10:00Z
Client request (UTC):2026-11-29T10:11:00Z
Result:               expired
```

Một máy ở Việt Nam có thể hiển thị 17:00 theo UTC+7 cho cùng mốc 10:00Z; **khác timezone không phải sai đồng hồ**. Sai xảy ra khi lập trình coi giờ địa phương như UTC hoặc clock thực tế chạy lệch. OSS tài liệu mô tả `RequestTimeTooSkewed` khi chênh lệch thời gian lớn hơn khoảng **15 phút**.

Kiểm tra thời gian hệ điều hành theo cách chỉ đọc:

```bash
# Linux host hoặc bên trong container nếu có utility.
date -u +"%Y-%m-%dT%H:%M:%SZ"
date -R
timedatectl status
```

Không phải image container nào cũng có `timedatectl`; container chia sẻ đồng hồ kernel của node, nên điều tra clock synchronization **ở node/host thực** thay vì chỉ đổi timezone trong pod. Với ECS Linux, dùng NTP/chrony theo chính sách tổ chức; không tự ý chỉnh thời gian production khi chưa review tác động tới certificate, database hoặc logging.

### 8.2. Phân biệt ba tình huống thời gian

| Trường hợp | Đặc điểm | Hành động |
| --- | --- | --- |
| URL expiry | `now > x-oss-date + expires` | Tạo URL mới bằng credential còn hạn |
| URL “chưa có hiệu lực” | `now` sớm hơn `x-oss-date` quá allowance | Sửa clock của signer/thiết lập UTC |
| `RequestTimeTooSkewed` | Date header/request time lệch OSS server quá lớn | Đồng bộ NTP và xác minh request time |

Nếu chỉ một pod phát URL sai còn những pod khác đúng, so node clock, SDK version, source credential và cùng mốc `x-oss-date` theo revision. Nếu toàn bộ người dùng bị lỗi sau 20 phút, nghi ngờ **STS session TTL** hoặc **cache signed URL** trước khi thay RAM policy.

### 8.3. Presigned URL cache sai cách

Không cache URL đã ký trong CDN/browser/application database như một tài nguyên bất biến lâu dài. Hai mức cache khác nhau:

- **Cache nội dung file public**: phù hợp với CDN theo Cache-Control và chính sách truy cập.
- **Cache bearer URL có chữ ký**: chỉ hợp lệ tới deadline và có rủi ro chia sẻ capability giữa người dùng.

Backend có thể cache metadata object/key và tạo URL ngắn hạn **khi client yêu cầu**, thay vì cache URL trong nhiều ngày. Nếu dùng caching để giảm tải signer, thời gian cache phải nhỏ hơn đáng kể thời hạn hiệu dụng và phải xét revocation, tenant permission, nguồn STS và clock skew.

### 8.4. “Tăng expires lên 7 ngày” có giải quyết được không?

Không nhất thiết. Nếu presigned URL ký bằng STS chỉ còn 12 phút, tăng `expires` từ 600 lên 604.800 vừa có thể **vượt giới hạn loại credential** vừa không kéo dài quyền STS. Kể cả với AccessKey dài hạn, URL 7 ngày tăng nguy cơ lộ và khó thu hồi.

**Khuyến nghị thực hành:** phát URL có TTL ngắn theo tác vụ (ví dụ 5–15 phút cho upload/download thông thường), cấp URL mới khi cần, xác thực user ở backend trước khi ký. Với file tải lâu, phải thiết kế resume/retry và ký lại request kế tiếp khi cần, không chia sẻ quyền truy cập lâu dài.

## 9. AccessDenied: chữ ký có thể đúng nhưng quyền vẫn sai

Sau khi OSS xác thực được request, quyền thao tác được đánh giá từ nhiều cơ chế như **RAM policy, STS role/session policy, bucket policy, bucket/object ACL, conditions và Block Public Access**. Một signer có thể sinh URL thành công ở phía ứng dụng mà **chưa gọi OSS để kiểm tra quyền**; đến lúc client GET/PUT, OSS mới từ chối.

### 9.1. Xác định operation và resource cần quyền

| Tác vụ | API thường tương ứng | Action RAM cần đánh giá | Resource ví dụ |
| --- | --- | --- | --- |
| Tải một file | GetObject | `oss:GetObject` | `acs:oss:*:*:examplebucket/invoices/*` |
| Upload file | PutObject | `oss:PutObject` | `acs:oss:*:*:examplebucket/uploads/*` |
| Xóa file | DeleteObject | `oss:DeleteObject` | Đúng object/prefix |
| Liệt kê prefix | ListObjects/ListObjectsV2 | `oss:ListObjects` hoặc action API tương ứng | Bucket-level ARN, conditions prefix |
| Đọc thông tin bucket | GetBucketInfo/Stat | Action bucket cụ thể | `acs:oss:*:*:examplebucket` |
| Thao tác ACL/policy | PutObjectAcl/PutBucketPolicy | Action quản trị riêng | Chỉ cấp cho role quản trị |

Tùy version và API, **ListBucket/ListObjects** dùng quyền và resource scope khác GetObject. Có quyền tải `invoices/a.pdf` không mặc nhiên cho phép liệt kê toàn bộ tên object trong bucket.

### 9.2. Ví dụ policy chỉ cho đọc một prefix

Một RAM policy minh họa để cấp role đọc các hóa đơn trong bucket lab:

```json
{
  "Version": "1",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": [
        "oss:GetObject"
      ],
      "Resource": [
        "acs:oss:*:*:examplebucket/invoices/*"
      ]
    }
  ]
}
```

Đây chỉ là **policy ví dụ**, không tự tạo role hoặc bucket. Một role có policy này có thể GetObject trong prefix nhưng không nhất thiết ListObjects, upload, xóa hoặc đọc ngoài prefix. Với cross-account, bucket policy/trust/role và các điều kiện bổ sung có thể cần thiết.

**Không cấp `oss:*` trên `acs:oss:*:*:*` cho ứng dụng production** chỉ để kiểm tra lỗi. Một policy có thể Allow action nhưng vẫn bị một **explicit Deny** trong policy khác chặn.

### 9.3. Explicit Deny được ưu tiên

Theo tài liệu RAM Policy OSS hiện hành, khi có Deny khớp yêu cầu, Deny được ưu tiên so với Allow. Những nơi phải kiểm tra:

1. RAM user/role policies và group policies theo danh tính đang dùng.
2. STS session policy nếu sử dụng token tạm.
3. Bucket Policy, bao gồm cross-account, IP, VPC, TLS/HTTPS hoặc prefix conditions.
4. Service Control Policy (SCP) ở cấp tổ chức nếu được bật.
5. Bucket/object ACL và Block Public Access đối với anonymous/public access.
6. Chính sách KMS key hoặc dịch vụ phụ thuộc nếu object mã hóa và operation cần giải mã.

Một số OSS error có `AccessDeniedDetail`:

```xml
<AccessDeniedDetail>
  <PolicyType>AccountLevelIdentityBasedPolicy</PolicyType>
  <NoPermissionType>ExplicitDeny</NoPermissionType>
  <AuthAction>oss:GetObject</AuthAction>
  <EncodedDiagnosticMessage>REDACTED</EncodedDiagnosticMessage>
</AccessDeniedDetail>
```

Đây là mẫu hình, không phải field luôn có. `PolicyType`/`NoPermissionType` và `AuthAction` có thể giúp xác định **lớp đang chặn**, thay vì sửa ngẫu nhiên bucket ACL. Nếu được cung cấp `EncodedDiagnosticMessage`, chỉ người có quyền phù hợp (ví dụ quyền giải mã chẩn đoán RAM theo tài liệu) nên sử dụng trong công cụ troubleshoot chính thức; không đăng nó công khai.

### 9.4. Bucket/object ACL và Block Public Access

ACL `private` không cấm một signed URL hợp lệ của identity **được cấp quyền**; nó chủ yếu ngăn anonymous access không được cấp quyền. Vấn đề thường xảy ra khi ứng dụng gọi một object bằng URL **không có chữ ký** mà kỳ vọng public-read.

Alibaba Cloud có tính năng **Block Public Access** ở cấp account, bucket và access point. Khi bật, các quyền public từ ACL/bucket policy không được áp dụng theo phạm vi và độ ưu tiên của cấu hình. Vì vậy một object có ACL `public-read` vẫn có thể từ chối anonymous GET.

**Cách sửa an toàn:** nếu file hóa đơn là private, giữ Block Public Access và bucket ACL private; backend xác thực user rồi cấp presigned GET URL trong TTL ngắn với role được phép. Không vô hiệu hóa Block Public Access trên toàn account chỉ để một URL tĩnh hoạt động.

### 9.5. Điều kiện Source IP, Referer và đường mạng

Bucket policy có thể giới hạn `SourceIp`/`SourceVpc` hoặc các điều kiện khác. URL tạo trên ECS trong VPC được phép nhưng người dùng Internet có IP không khớp có thể nhận AccessDenied. Với source IP sau NAT hoặc CDN, phải xác minh địa chỉ **thực tế OSS đánh giá** theo cách truy cập.

**Hotlink protection (Referer whitelist)** là cơ chế riêng: browser có thể có `Referer`, CLI/curl có thể không; cấu hình deny empty Referer hoặc whitelist sai gây kết quả khác nhau. Không dựa vào Referer làm cơ chế authorization cho dữ liệu nhạy cảm, vì client không phải browser có thể tự đặt header này.

### 9.6. Object chưa tồn tại hay không được đọc?

`NoSuchKey` thường chỉ object key không có; `AccessDenied` nghĩa là policy có thể ngăn đọc, và một số kịch bản có thể giới hạn khả năng dò tên object. Khi debug:

- Kiểm tra exact bucket/key/version bằng **danh tính quản trị được phép**.
- Không công khai bucket list hoặc nới ListObjects chỉ để phân biệt một lỗi.
- Kiểm tra case, prefix, dấu `/` đầu chuỗi, unicode normalization, versioned object và delete markers nếu dùng OSS versioning.
- Nếu dùng CDN, bảo đảm origin path và rewrite rules đang trỏ đúng object.

## 10. STS, RAM roles và RRSA trên ACK

Với Spring Boot chạy ACK, nên dùng **RAM role/STS** thay AccessKey dài hạn. Nếu cluster hỗ trợ **RAM Roles for Service Accounts (RRSA)**, service account có thể nhận credential tạm qua OIDC federation, dùng riêng quyền cho `order-api`.

```mermaid
sequenceDiagram
    participant API as order-api Pod
    participant STS as RAM/STS
    participant OSS as OSS
    participant B as Browser
    API->>STS: Credential provider lấy credential tạm
    STS-->>API: AK ID + AK Secret + SecurityToken + Expiration
    API->>API: Xác thực user, tạo presigned URL V4
    API-->>B: URL GET/PUT ngắn hạn
    B->>OSS: HTTP request đúng method + URL
    OSS->>OSS: Verify signature, token và policies
    OSS-->>B: File hoặc XML error
```

Nếu URL ký bằng STS:

- Phải có `x-oss-security-token` trên URL theo signature V4.
- Token, AccessKey ID và AccessKey Secret phải cùng một STS session.
- Policy của RAM role và session policy phải cho phép operation trên object.
- Thời hạn URL hiệu dụng không vượt thời hạn STS session.
- Khi token hết hạn, **chỉ tạo URL mới với credential mới**; không sửa query của URL cũ.

### 10.1. Các lỗi cấu hình thường gặp trên ACK

| Lỗi | Biểu hiện | Cách khắc phục |
| --- | --- | --- |
| Pod không được liên kết đúng ServiceAccount | Không lấy được STS hoặc identity khác mong đợi | Kiểm tra SA/annotation/trust RRSA của cluster |
| OIDC provider/subject/audience không khớp | STS AssumeRoleWithOIDC bị từ chối | Kiểm tra RAM role trust và token audience |
| SDK giữ credential tạm quá lâu | Lỗi chỉ xuất hiện sau một khoảng uptime | Dùng auto-refresh credentials provider |
| Environment chứa AccessKey tĩnh cũ | Một số pod ký bằng tài khoản khác | Xóa credential tĩnh và kiểm tra provider chain |
| Role thiếu `oss:GetObject` hoặc `oss:PutObject` | Presigned URL sinh được nhưng client 403 | Cấp quyền đúng bucket/prefix/operation |
| STS sắp hết hạn lúc sign | URL 10 phút nhưng lỗi sau 1 phút | Refresh trước khi ký và giới hạn TTL hiệu dụng |
| Pod đổi endpoint internal sang public | Host/signing scope/route sai | Ký đúng host, region và network path |
| Chưa cấp quyền KMS key | OSS request tới object mã hóa bị từ chối | Kiểm tra chính sách KMS, không mở bucket public |

Khi xét credential cho container, chú ý **image-pull credential ACR** khác credential pod dùng để gọi OSS. Việc pod kéo được image từ ACR không chứng minh service account có quyền đọc bucket OSS.

## 11. Trình duyệt báo CORS: không đánh đồng với AccessDenied

Browser có cùng-origin policy. JavaScript trên `https://shop.example.com` gọi `https://examplebucket.oss-ap-southeast-1.aliyuncs.com` là cross-origin. OSS cần trả CORS headers phù hợp cho browser đọc response; CORS **không thay thế RAM/bucket authorization**.

### 11.1. Browser flow có hai loại request

| Trường hợp | Browser gửi gì? | CORS cần kiểm tra |
| --- | --- | --- |
| GET đơn giản | GET với `Origin` | Origin, allowed method, response headers |
| PUT signed upload | Preflight `OPTIONS`, sau đó `PUT` | Allowed origins, methods, request headers |
| POST có custom header | Preflight rồi POST | Allowed methods/headers, cách ký POST form |
| API gọi từ server-side Java | Không bị browser same-origin policy | OSS auth/policy vẫn áp dụng |

Ví dụ preflight bằng curl **trên bucket test** (không cần presigned PUT URL):

```bash
curl -sS -i -X OPTIONS \
  'https://examplebucket.oss-cn-hangzhou.aliyuncs.com/lab/upload.txt' \
  -H 'Origin: https://shop.example.com' \
  -H 'Access-Control-Request-Method: PUT' \
  -H 'Access-Control-Request-Headers: content-type,x-oss-meta-origin'
```

Kiểm tra response có `Access-Control-Allow-Origin` khớp origin, `Access-Control-Allow-Methods` gồm PUT và `Access-Control-Allow-Headers` phù hợp. Nếu preflight bị 403 `AccessForbidden`, **request PUT thực có thể chưa hề được gửi**; lúc này sửa signature PUT không giải quyết được CORS.

**Không đặt CORS `Origin: *` với mọi method/header cho bucket chứa dữ liệu nhạy cảm để chữa lỗi production.** Chỉ khai báo origins, methods và headers cần thiết; vẫn phải có authorization đúng. Dùng `Vary: Origin` khi có nhiều origins và CDN/proxy caching theo tài liệu.

### 11.2. CDN có thể che CORS thực tế

Nếu response đi qua CDN, kiểm tra CDN có tự gắn CORS header hay pass-through từ OSS. CDN cache response thiếu `Access-Control-Allow-Origin` có thể làm browser fail dù OSS đã sửa rule; cần kiểm tra cache key/invalidations và cấu hình `Vary` phù hợp.

Phân biệt:

- **OSS trả 403 trong Network tab:** đọc XML body để xem signature/policy.
- **Preflight OPTIONS trả 403:** xem OSS CORS rules, origin/method/headers.
- **OSS trả 200 nhưng browser chặn response:** thường là thiếu/không khớp CORS headers hoặc policy của browser, không phải OSS từ chối GET ở lớp authorization.
- **CDN trả 403:** xem error code và source của CDN trước khi quy trách nhiệm OSS.

## 12. Upload bằng signed PUT URL: các lỗi đặc thù

### 12.1. PUT không phải multipart/form-data

Presigned PUT URL dành cho **HTTP PUT trực tiếp nội dung object**, không phải browser form upload có `FormData` mặc định. Với form-based POST upload, OSS có cơ chế **POST policy/signature** riêng. Không thay HTTP method sau khi ký để tận dụng một URL.

### 12.2. Hợp đồng ký và upload phải thống nhất

Ví dụ hợp đồng API backend cấp upload URL:

```json
{
  "method": "PUT",
  "url": "<PRESIGNED_URL_REDACTED>",
  "headers": {
    "Content-Type": "application/pdf"
  },
  "expiresAtUtc": "2026-11-29T10:10:00Z",
  "objectKey": "uploads/tenant-123/example.pdf"
}
```

JSON là mô hình giao tiếp ví dụ, không phải response chuẩn bắt buộc của OSS. Backend cần xác thực người dùng/tenant, chỉ cấp objectKey do server kiểm soát và ký đúng method/headers. Nếu Content-Type đã được ký, frontend phải gửi đúng; nếu chưa được ký, vẫn cần tuân thủ hợp đồng/validation của hệ thống.

Một ví dụ frontend đơn giản:

```javascript
// API signer trả response chứa method, url và headers đã được phê duyệt.
const signed = await fetch("/api/uploads/presign", {
  method: "POST",
  credentials: "include",
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify({ fileName: "example.pdf", size: file.size })
}).then(r => {
  if (!r.ok) throw new Error("Cannot get upload authorization");
  return r.json();
});

const response = await fetch(signed.url, {
  method: signed.method,
  headers: signed.headers,
  body: file
});

if (!response.ok) {
  throw new Error("OSS upload failed: " + response.status);
}
```

Đoạn code giả định biến `file` đã là một `File` hợp lệ và backend signer có kiểm tra auth/quota/file type. **Không in `signed.url` hoặc gửi nó vào analytics**. Nếu upload lớn, cần cân nhắc multipart upload chính thức của OSS thay vì một PUT presigned URL duy nhất và các giới hạn body/timeout của client.

### 12.3. Content-Type, Content-MD5, metadata và checksum

Nếu request ký với `Content-MD5` hoặc metadata headers, client phải gửi giá trị đúng theo signature. Đồng thời, `Content-MD5` không phải là chữ ký OSS; nó giúp kiểm tra integrity nội dung theo quy tắc API. Với upload từ browser, custom `x-oss-*` headers có thể kích hoạt CORS preflight.

Đừng bỏ kiểm tra file size/type/checksum ở backend chỉ vì PUT được ký; presigned URL là quyền sử dụng operation, không tự bảo đảm file an toàn hay hợp lệ. Sau upload có thể cần server-side verification, antivirus/content scanning và object ACL/metadata policy.

## 13. Custom domain, CDN và nguồn phát 403

### 13.1. URL mặc định OSS khác URL CDN

Một hệ thống thường có hai luồng:

```mermaid
flowchart LR
    B[Browser] -->|GET signed OSS URL| OSS[OSS bucket private]
    B -->|GET CDN domain| CDN[CDN Edge]
    CDN -->|Origin fetch| OSS
    API[Spring Boot signer] -->|Generate V4 signed URL| B
```

**Presigned OSS URL** và **CDN URL authentication** là hai cơ chế khác nhau. Một URL được ký cho OSS default hostname có thể không hoạt động khi chỉ thay domain thành CDN CNAME. Nếu CDN được cấu hình URL auth của chính nó, tham số ký, lifetime và quá trình xác thực phải theo tài liệu CDN tương ứng.

### 13.2. Các tình huống gây lỗi

| Tình huống | Triệu chứng | Cách phân tích |
| --- | --- | --- |
| CDN rewrite `Host` hoặc query | OSS origin `SignatureDoesNotMatch` | Bắt request đến origin, kiểm signed host/query và CDN origin settings |
| CDN cache 403 của URL cũ | User vẫn lỗi dù backend đã cấp URL mới | Cache key/TTL/invalidation và response source |
| OSS private origin nhưng CDN không có quyền | CDN 403 ở cache miss | Kiểm origin authorization/OSS bucket policy theo kiến trúc |
| CDN signed URL hết hạn | Lỗi ở edge, OSS không có request mới | Kiểm CDN auth expiry riêng |
| HTTP → HTTPS redirect đổi hostname | Host/path khác với chữ ký | Tạo URL ký trực tiếp với HTTPS endpoint mục tiêu |
| Image processing `x-oss-process` được thêm sau ký | Sai canonical query | Sign kèm processing query ngay từ đầu |

**Không biến OSS bucket thành public chỉ để CDN hết lỗi** khi dữ liệu private. Thiết kế quyền CDN-origin theo khả năng chính thức của sản phẩm và tính chất public/private của file.

### 13.3. CNAME và ký Host

V4 có `x-oss-additional-headers`; trong những trường hợp có `host` trong signed set, đổi domain sau khi tạo URL có thể làm thay dữ liệu ký. Ngay cả khi header Host không được thêm, URL rewrite vẫn có thể đổi resource addressing/canonical URI. Cách ổn định là **ký cho endpoint/cơ chế domain thực sự sử dụng**, rồi thử qua đường network thật; không thao tác string replace trên URL đã ký.

## 14. Spring Boot: tạo presigned URL bằng OSS Java SDK V4

Để tránh tự viết HMAC/canonical request, ưu tiên OSS SDK. Ví dụ dưới dùng kiểu API trong **Alibaba Cloud OSS SDK for Java 3.x** được tài liệu OSS hướng dẫn, không phải API của mọi thế hệ Java SDK; kiểm tra version dependency và class imports của dự án.

### 14.1. Ví dụ Java cơ bản

```java
import com.aliyun.oss.ClientBuilderConfiguration;
import com.aliyun.oss.HttpMethod;
import com.aliyun.oss.OSS;
import com.aliyun.oss.OSSClientBuilder;
import com.aliyun.oss.common.auth.CredentialsProviderFactory;
import com.aliyun.oss.common.auth.EnvironmentVariableCredentialsProvider;
import com.aliyun.oss.common.comm.SignVersion;
import com.aliyun.oss.model.GeneratePresignedUrlRequest;

import java.net.URL;
import java.time.Duration;
import java.util.Date;

public final class OssSignedUrlExample {
    public static void main(String[] args) {
        String region = "ap-southeast-1";
        String endpoint = "https://oss-ap-southeast-1.aliyuncs.com";
        String bucket = "examplebucket";
        String key = "invoices/lab/test.pdf";

        // Demo: provider đọc OSS_ACCESS_KEY_ID / OSS_ACCESS_KEY_SECRET.
        // Trong ACK production, dùng credential provider hỗ trợ RAM role/RRSA.
        EnvironmentVariableCredentialsProvider provider =
            CredentialsProviderFactory.newEnvironmentVariableCredentialsProvider();

        ClientBuilderConfiguration config = new ClientBuilderConfiguration();
        config.setSignatureVersion(SignVersion.V4);

        OSS client = OSSClientBuilder.create()
            .endpoint(endpoint)
            .credentialsProvider(provider)
            .clientConfiguration(config)
            .region(region)
            .build();

        try {
            GeneratePresignedUrlRequest req =
                new GeneratePresignedUrlRequest(bucket, key, HttpMethod.GET);
            req.setExpiration(new Date(
                System.currentTimeMillis() + Duration.ofMinutes(10).toMillis()));

            URL url = client.generatePresignedUrl(req);
            // Chỉ trả URL cho người dùng đã được xác thực/ủy quyền.
            // Không ghi URL đầy đủ vào application logs hoặc traces.
            System.out.println("Signed GET URL generated (redacted)");
        } finally {
            client.shutdown();
        }
    }
}
```

**Giới hạn ví dụ:** để chạy cần dependency OSS SDK for Java phiên bản tương thích. Provider môi trường được tài liệu mô tả cho AK pair và có thể cần cấu hình khác để dùng STS hoặc RRSA; **không** tự trộn `OSS_ACCESS_KEY_ID`, `OSS_ACCESS_KEY_SECRET` với token tạm chưa được provider hỗ trợ. Trên ACK production, cấu hình SDK với credential provider tự refresh đúng cơ chế RAM/OIDC và kiểm thử giả lập hết hạn STS.

### 14.2. Cấp URL từ backend phải kiểm tra quyền user

Controller/service Spring Boot cần:

1. Xác thực user/token và kiểm tra user có quyền tới **invoice ID** cụ thể.
2. Tra cứu objectKey đã lưu trong database theo tenant; không cho client gửi objectKey tự do để ký bất cứ file nào.
3. Chọn method `GET` hoặc `PUT` đúng nghiệp vụ; dùng bucket/prefix private.
4. Chọn TTL ngắn hơn time remaining của credential tạm và nhu cầu thực tế của người dùng.
5. Tạo URL bằng SDK; chỉ trả cho client qua HTTPS, tránh cache response chứa URL.
6. Ghi audit event chỉ với `tenantId`/`invoiceId`/`objectKeyHash`, requested method, expiry time, signer identity reference và correlation ID; không ghi full query.

Nếu sử dụng API upload, cần kiểm file type/size, tổ chức object key theo tenant, chống overwrite tùy nghiệp vụ và quét nội dung sau upload. Backend chỉ được phép cấp URL theo action đã kiểm tra.

### 14.3. Log SDK exception không lộ credential

Đối với `OSSException` của Java SDK, những trường có ích:

```java
try {
    // Gọi ossClient.getObject(...) hoặc operation phù hợp.
} catch (com.aliyun.oss.OSSException ex) {
    // Bằng chứng có thể lưu sau khi áp dụng chính sách redaction:
    System.err.println("OSS code=" + ex.getErrorCode());
    System.err.println("OSS requestId=" + ex.getRequestId());
    System.err.println("OSS hostId=" + ex.getHostId());
    System.err.println("OSS status=" + ex.getStatusCode());
    // Không in AccessKey secret, token, toàn bộ signed URL hoặc object data.
    throw ex;
}
```

Trong production, dùng structured logger với trace ID và lọc PII/object key. Nếu message SDK có thể chứa URL, query hoặc thông tin nhạy cảm, không log nguyên văn `ex.getMessage()`; kiểm tra nội dung trước khi xuất ra SLS/ARMS. Tránh bật DEBUG HTTP wire logs kéo dài cho yêu cầu có chữ ký.

## 15. Lệnh kiểm tra an toàn: không làm sai method

### 15.1. Dùng URL mẫu của bucket lab

Thử trên **object test không nhạy cảm**, không chia sẻ query:

```bash
# Nhập signed GET URL qua kênh an toàn; không ghi nó trong script/Git.
# -s: không echo khi gõ, -r: giữ nguyên dấu backslash.
read -r -s -p "Paste signed GET URL (lab only): " SIGNED_URL
printf '\n'

# Gửi GET thật, không dùng -I vì -I là HEAD.
# --globoff: tránh curl hiểu [] và {} trong URL như pattern glob.
# --path-as-is: tránh chuẩn hóa path ngoài ý muốn khi debug.
curl --globoff --path-as-is -sS \
  -D ./oss-lab-headers.txt \
  -o ./oss-lab-body.bin \
  -- "$SIGNED_URL"

unset SIGNED_URL
```

Chỉ lưu `oss-lab-body.bin` và header file trong thư mục lab **được bảo vệ quyền**. Nếu response 403, body có thể là XML lỗi; nếu thành công, body là **file thật** (có thể nhạy cảm) nên không làm như trên với hóa đơn production. Không bật `curl -v` mặc định khi URL chứa token vì verbose output có thể in full request URL.

**Cảnh báo:** đối với signed PUT URL, dùng request PUT đúng method và bytes/headers đã ký; thử GET URL sẽ cho kết quả không tương ứng. Đối với presigned PUT, client có thể cần gửi thêm các signed headers được API signer trả về.

### 15.2. Đối chiếu URL mà không tiết lộ signature

Có thể ghi **metadata đã redacted**:

```text
oss_error_code:       SignatureDoesNotMatch
http_method:          GET
sign_version:         V4
bucket:               examplebucket
region:               ap-southeast-1
endpoint_type:        public OSS
object_key_hash:      sha256:REDACTED
signed_at_utc:        2026-11-29T10:00:00Z
expires_seconds:      600
token_expiry_utc:     2026-11-29T10:05:00Z
request_time_utc:     2026-11-29T10:06:00Z
request_id:           EXAMPLE-REQUEST-ID
app_version:          order-api:v2
```

Từ metadata này đã có thể thấy URL **hết hiệu lực vì STS lúc 10:05**, dù URL `x-oss-expires` kết thúc 10:10. Không cần in token hay signature.

### 15.3. Kiểm tra server clock và endpoint

```bash
date -u +"%Y-%m-%dT%H:%M:%SZ"

# Chỉ kiểm tra DNS/TLS/khả năng nhận response từ endpoint công khai;
# request không ký có thể trả 403 nhưng vẫn chứng minh OSS reachable.
curl -sS -o /dev/null -w 'http=%{http_code}\n' \
  'https://examplebucket.oss-cn-hangzhou.aliyuncs.com/'
```

Một HTTP 403 khi truy cập anonymous bucket root **không tự chứng minh credential sai**; nó có thể chỉ cho biết bucket private. Không dùng `ping` để kết luận OSS API hoạt động: ICMP khác HTTPS. Với AK/RAM, test một API có quyền rõ ràng trên object lab bằng chính provider đang dùng.

## 16. Troubleshooting matrix theo triệu chứng

| Triệu chứng | Nguyên nhân có thể | Kiểm tra cần làm | Không nên làm |
| --- | --- | --- | --- |
| Vừa copy URL vào browser đã `SignatureDoesNotMatch` | URL bị decode/encode, sai method, host/query bị đổi | So URL gốc và request thực, object key/signed headers | Tăng quyền bucket |
| GET ký thành công qua curl nhưng `curl -I` thất bại | HEAD khác GET | Thử đúng GET | Cho rằng OSS không ổn định |
| PUT browser 403 nhưng GET object được | Signer chỉ có GetObject; Content-Type hoặc method PUT sai | Check action `oss:PutObject`, signed headers, CORS | Bật public-write |
| URL hoạt động 10 phút rồi 403 | TTL URL hoặc STS token hết hạn | So `x-oss-date`/`expires` và STS expiry | Sửa query `x-oss-expires` thủ công |
| URL TTL 60 phút nhưng lỗi sau 15 phút | STS session gần hết hạn hoặc URL cache | Xem credential session expiry, tuổi URL khi nhận | Tăng TTL tới 7 ngày |
| Chỉ một pod ACK phát URL sai | Credential source, node clock, SDK version khác | So revision, node, provider chain, sign scope | Restart mọi pod không chẩn đoán |
| `RequestTimeTooSkewed` | Đồng hồ lệch > khoảng 15 phút | UTC time/NTP và request date | Sửa timezone tùy tiện trên production |
| OSS SDK 403 nhưng RAM policy có Allow | Bucket policy/SCP Deny hoặc resource condition | AccessDeniedDetail, policy evaluation | Thêm `oss:*` toàn account |
| Bucket private, anonymous URL 403 | Không có chữ ký và không được public | Cấp presigned URL sau auth | Bật public-read cho hóa đơn |
| Public-read vẫn 403 | Block Public Access, bucket policy, anti-leech | Account/bucket public block, policy, referer | Tắt mọi bảo vệ public access |
| Browser lỗi CORS, curl GET 200 | Browser Origin/preflight/headers không match | Network tab OPTIONS, CORS rules/CDN | Thêm signature vào mọi request |
| Chỉ qua CDN lỗi, direct OSS OK | Origin Host/query rewrite, CDN auth/cache | CDN logs, origin response, cache status | Public hóa OSS bucket |
| Key có dấu `+`/space bị lỗi | URL encoding/path normalization | Byte-level comparison, test special keys | Tự replace `+`/`%` |
| Cross-account chỉ một bucket lỗi | Trust, RAM role, bucket policy hoặc SCP | Caller account, exact action/resource, explicit deny | Dùng root AK |
| Object mã hóa đọc bị lỗi | Thiếu quyền giải mã KMS theo cấu hình | OSS error detail, KMS policy/key state | Xóa mã hóa |
| Upload thành công nhưng app không thấy file | Sai key/prefix/bucket/version hoặc async workflow | Check response, actual object key, DB metadata | Đổi bucket ACL vô cớ |

## 17. Case study: presigned GET cho hóa đơn lỗi sau migration ACK

### 17.1. Tình huống

Ứng dụng `order-api` từ ECS chuyển sang ACK. ECS trước đây ký URL bằng RAM user AccessKey dài hạn (không phải thiết kế khuyến nghị); ACK dùng RRSA nhận STS credentials thời hạn ngắn. API cấp URL tải hóa đơn với `x-oss-expires=3600`; sau chuyển môi trường, URL thường lỗi khoảng 10 phút sau khi tạo.

### 17.2. Timeline giả định

| UTC | Sự kiện | Bằng chứng |
| --- | --- | --- |
| 10:00 | Pod nhận STS credentials, expiration 10:20 | STS provider metadata đã redacted |
| 10:10 | Backend cấp signed GET URL TTL 3600 | `x-oss-date` và `x-oss-expires` |
| 10:13 | Browser GET thành công | OSS 200, RequestId |
| 10:21 | Browser dùng lại URL bị 403 | OSS `Code` về token/expiry |
| 10:23 | Ops xác nhận URL chưa tới 11:10 nhưng STS đã hết lúc 10:20 | Đối chiếu hai deadlines |
| 10:30 | Fix signer refresh credential và giới hạn TTL hiệu dụng | Change PR, test với token sắp hết hạn |
| 10:38 | Browser nhận URL mới và GET thành công | OSS 200, application metric |

**Chẩn đoán:** code không quan tâm thời hạn STS, trả cho browser URL có TTL dài hơn session còn lại. Không cần mở thêm RAM permission; chính sách truy cập vốn đúng.

**Khắc phục:** dùng credential provider tự refresh, yêu cầu có đủ thời hạn sống trước khi ký, giới hạn thời gian URL cấp cho user theo deadline có biên an toàn; không lưu signed URL lâu trong cache/API response. Test gần mốc hết hạn và sau khi Pod chạy lâu.

**Phòng tái diễn:** alert tỷ lệ OSS 403 theo `Code`/revision, unit test tính TTL, integration test với STS gần hết hạn, hướng dẫn không ghi URL/token vào SLS.

### 17.3. Biến thể: URL fail ngay với SignatureDoesNotMatch

Sau khi sửa TTL, frontend gắn tham số `download=1` vào URL để điều chỉnh filename. Vì query thay đổi sau khi ký, request mới không còn tương ứng với canonical query gốc. Cách sửa là **đưa response-content-disposition hoặc tham số OSS được hỗ trợ vào request trước khi ký** bằng SDK, không nối query tùy ý ở client.

### 17.4. Biến thể: AccessDenied dù signature hợp lệ

Backend role được cấp:

```text
Allow oss:GetObject on examplebucket/public/*
```

nhưng hóa đơn nằm ở `examplebucket/invoices/*`. Request ký có thể tạo ra URL hợp lệ về mặt mật mã nhưng OSS từ chối vì role không có quyền với key đích. Sửa policy theo **prefix hóa đơn được phép**, kiểm tra tenant authorization ở API signer và tránh cấp ListObjects/Write/Delete không cần thiết.

## 18. Bài thực hành: phân biệt 4 nguyên nhân 403

**Mục tiêu:** sử dụng bucket OSS private trong tài khoản/region lab có quyền, tạo file không chứa dữ liệu cá nhân, triển khai signer Java/Spring Boot hoặc công cụ SDK tương đương; chứng minh học viên biết xác định nguyên nhân từ response thay vì thử thay policy ngẫu nhiên.

### 18.1. Chuẩn bị

1. Chọn bucket test private và object `lab/hello.txt` hoặc `lab/demo.pdf`; bật logging/monitoring theo quyền và ngân sách.
2. Tạo RAM role có `oss:GetObject` cho đúng prefix; không dùng root AccessKey.
3. Cấu hình signer V4 với endpoint/region đúng, method `GET`, TTL 300 giây.
4. Chạy với test browser hoặc curl, ghi `RequestId` và `Code`. Không chia sẻ URL đầy đủ trong báo cáo.
5. Tạo thêm role hoặc policy lab không có quyền PutObject để thử 403 một cách an toàn.

### 18.2. Bốn kịch bản

| Kịch bản | Thao tác lab | Kỳ vọng | Bằng chứng cần lưu |
| --- | --- | --- | --- |
| **A — URL hợp lệ** | GET đúng URL, method và thời hạn | HTTP 200, file đúng | Status, request ID, checksum mẫu |
| **B — Chữ ký sai** | Trên bản sao URL lab thay một ký tự path/query (không dùng file thật) | Lỗi signature hoặc key khác tùy cách thay | Error Code/EC, before/after đã redacted |
| **C — URL hết hạn** | Tạo URL TTL rất ngắn, đợi tới sau expiry và GET | Lỗi thời gian/expiry | x-oss-date, expires, UTC request time |
| **D — Quyền bị từ chối** | Sign GET với identity không có `oss:GetObject` cho prefix test | `AccessDenied` | Principal/role, action, policy, error detail |

**Tùy chọn E — CORS:** trang `https://lab.example.com` PUT một object lab, cấu hình Origin không khớp; quan sát `OPTIONS` bị chặn, sau đó chỉnh CORS rules chỉ cho origin đúng và thử lại. Không mở `Origin: *` trong production.

### 18.3. Kịch bản STS thời hạn ngắn

Nếu có môi trường cung cấp STS hợp lệ:

1. Nhận session token thời hạn theo policy lab, ghi `expirationUtc` (không ghi token).
2. Sinh signed GET URL với `expires` dài hơn **thời gian còn lại của session** nhưng vẫn trong giới hạn V4/STS.
3. GET trước khi session hết hạn rồi thử lại sau khi hết hạn.
4. Xác minh lỗi và thiết kế signer để cấp URL mới theo session mới.

Không cố xin STS privilege mới nếu tổ chức không cho phép. Có thể làm **unit test giả lập thời gian** thay vì chờ session thật.

### 18.4. Thiết kế unit tests cho signer

| Test | Input | Expected |
| --- | --- | --- |
| Expiry trong giới hạn | TTL 300s, STS còn 900s | URL TTL 300s |
| STS sắp hết | TTL 900s, STS còn 120s, margin 30s | URL <= 90s hoặc refresh session |
| STS đã hết | STS expiration trước now | Không phát URL; refresh/error |
| User sai tenant | User A yêu cầu invoice B | HTTP 403 ở **API signer**, không trả URL |
| Method mismatch | Sign GET, thử HEAD | Test nhận biết chữ ký khác method |
| Special characters | Key có space/`+`/unicode | SDK round-trip đúng object |
| Signed header mismatch | PUT signed Content-Type PDF, client gửi text/plain | Detect mismatch và hướng sửa |
| Host rewrite | Sign OSS host, client đổi host | Test fail có kiểm soát, không string replace |

### 18.5. Mẫu báo cáo nghiệm thu

```text
SERVICE_NAME:           CLOUD_PROVIDERS_ALIBABA
Lesson:                 OSS signature, signed URL expiration and access
Environment/region:     <lab, không chứa secret>
Bucket classification:  private / lab only
Signature version:      V4
SDK version:            <version>
Endpoint type:          public / internal / custom domain
Credential source:      RAM role / STS / RRSA (chỉ reference)
Operation:              GET / PUT / HEAD
Object key reference:   <redacted hoặc hash>
URL issued at UTC:      <time>
URL TTL seconds:        <time>
STS expiry UTC:         <time hoặc N/A>
HTTP status + OSS Code: <value>
EC/RequestId/HostId:    <redacted theo policy>
Principal/action/policy:<scope, không có secret>
Diagnosis:              <signature / time / permission / CORS>
Fix:                    <code/policy change>
Validation:             <success, failure cases, SLO>
Security review:        <least privilege, no URL leak>
Outcome:                PASS / PARTIAL / FAIL
```

**Tiêu chí đạt:** phân biệt được lỗi chữ ký/thời hạn/quyền qua `Code` và metadata; tự chứng minh thời hạn hiệu dụng STS; xử lý URL từ SDK nguyên vẹn; sửa policy nhỏ nhất cần thiết; browser CORS được phân loại riêng; không log hoặc công khai URL/secret.

## 19. Vận hành, cảnh báo và bảo mật

### 19.1. Metric/alert cần theo dõi

| Tín hiệu | Mục đích | Nguồn |
| --- | --- | --- |
| OSS 4xx theo `Code` | Phân biệt signature/expired/access | SLS access logs, application structured logs |
| Tỷ lệ presign cấp URL lỗi | Tìm lỗi signer trước khi client gửi | Spring Boot metrics |
| Signed URL tuổi tại thời điểm dùng | Tìm cache URL cũ | Client telemetry không chứa URL |
| STS credential remaining lifetime | Tìm session sát expiry | Signer metric, không log token |
| Lỗi riêng theo app revision/node | Tìm pod sai clock/provider | ARMS/SLS + ACK labels |
| CDN 403 vs OSS origin 403 | Phân biệt edge/origin | CDN/OSS logs |
| CORS OPTIONS failures | Phân biệt browser policy | Browser Network + OSS logs |
| AccessDenied theo action/prefix | Phát hiện policy drift hoặc hành vi bất thường | OSS/RAM audit, SLS, ActionTrail nơi hỗ trợ |

Khi dựng dashboard, tránh đưa `full_url`, `signature`, `security_token` hoặc `object_key` có dữ liệu cá nhân làm metric labels: vừa tăng cardinality, vừa gây rò rỉ. Dùng `error_code`, `operation`, `region`, `bucket_classification` và `service_version` với cardinality có kiểm soát.

### 19.2. Audit và vòng đời quyền

- Mỗi quyền OSS cần có owner, mục tiêu, bucket/prefix và cách thu hồi.
- API signer nên dùng RAM role/STS tạm, principal không có `oss:DeleteObject` nếu nghiệp vụ chỉ cần GET/PUT.
- Tách upload prefix `uploads/<tenant>/*`, dùng policy với điều kiện phù hợp, validate tenant ở backend.
- Đặt TTL URL đủ ngắn; không dùng dài hạn để thay share management.
- Nếu URL đã bị lộ, biện pháp thu hồi có thể gồm thay object key, thay quyền/policy hoặc credential theo chiến lược; không giả định có một API revoke từng URL riêng lẻ.
- Nếu AccessKey bị lộ, thu hồi/xoay theo incident response, rà soát logs/audit và credential đã ký.
- Không đổi ACL bucket sang `public-read` hoặc tắt Block Public Access chỉ để hỗ trợ debug.
- Đảm bảo SLS/CDN analytics/trace không lưu full request URI có token ở dạng đọc rộng quyền.

### 19.3. Runbook incident production

1. **Mở incident** khi tỷ lệ 403 hoặc lỗi tải hóa đơn vượt ngưỡng, ghi scope, mã lỗi, UTC và RequestId.
2. **Giữ bằng chứng**: response XML/log có redaction, đường deploy, signer version, principal reference, STS expiry.
3. **Khoanh vùng**: chỉ ACK revision mới hay toàn hệ thống, có CDN hoặc không, GET hay PUT, URL vừa tạo hay URL cũ.
4. **Mitigate an toàn**: nếu lỗi ở bản signer mới, rollback code/GitOps hoặc chuyển traffic về stable; vẫn giữ private policy.
5. **Fix căn nguyên**: correct method/headers/endpoint/TTL/clock hoặc policy prefix đúng; chạy test lab trước.
6. **Verify**: tạo URL mới, thử browser và SDK, rà soát tenant isolation, kiểm SLO và thời gian token refresh.
7. **Communicate**: cập nhật người dùng/kênh nội bộ theo severity, không công khai mã xác thực và URL.
8. **Postmortem**: tìm lý do test bỏ sót STS expiry, URL encoding, CDN rewrite, CORS hoặc explicit Deny; thêm automated regression tests.

## 20. Những sai lầm thường gặp

1. **Thấy HTTP 403 và mở toàn bucket public:** dễ lộ dữ liệu, thường không sửa lỗi chữ ký.
2. **Nhầm presigned GET URL với URL tĩnh public:** private object cần chữ ký/ủy quyền phù hợp.
3. **Dùng `curl -I` kiểm signed GET:** HEAD và GET khác method đã ký.
4. **Thêm query parameter sau khi ký:** làm thay canonical request.
5. **Tự encode/decode toàn URL:** dấu `+`, `%2F`, Unicode và `&` có thể thay đổi.
6. **Chỉ kiểm `x-oss-expires`, quên STS session expiry:** URL có thể hết hiệu lực sớm hơn.
7. **Nhầm UTC với giờ địa phương:** giờ hiển thị khác không nhất thiết clock lệch, nhưng tính timestamp sai sẽ gây lỗi.
8. **Ký host public rồi đổi sang internal/CDN:** request host/path không còn tương ứng khi đã ký.
9. **Không truyền signed headers cho browser upload:** Content-Type/MD5/metadata không khớp.
10. **Dùng FormData POST với URL ký PUT:** hai cơ chế upload khác nhau.
11. **Coi CORS là chính sách cấp quyền bucket:** CORS chỉ điều khiển browser cross-origin behavior.
12. **Coi RAM Allow là đủ:** bucket policy/SCP/STS session Deny hoặc điều kiện khác có thể chặn.
13. **Không biết nguồn credential SDK:** môi trường/role/RRSA khác nhau giữa pods.
14. **Đưa full presigned URL vào log SLS/ARMS:** làm lộ capability, đặc biệt khi log đọc rộng quyền.
15. **Bật public-read để CDN origin hoạt động:** cần thiết kế nguồn CDN và private access đúng sản phẩm.
16. **Không có RequestId/EC trong incident:** khó truy dấu và hỗ trợ từ nhà cung cấp.
17. **Không test token refresh qua thời gian:** chỉ test GET ngay sau khi deploy nên không thấy lỗi sau 20 phút.
18. **Tin signed URL tự giới hạn size/type/tenant:** cần validation ở signer và phía nhận, đúng method/prefix/header.

## 21. Câu hỏi tự kiểm tra

1. Vì sao chỉ nhìn HTTP 403 không xác định được nguyên nhân lỗi OSS?
2. Trường `RequestId`, `HostId` và `EC` hỗ trợ việc điều tra như thế nào?
3. Chữ ký V4 phụ thuộc những thành phần nào của HTTP request?
4. Điều gì xảy ra nếu frontend dùng HEAD để kiểm tra một signed GET URL?
5. `x-oss-date` và `x-oss-expires` khác `Expires` của V1 như thế nào?
6. Với `x-oss-date=10:00Z` và `x-oss-expires=600`, URL hết hạn lúc nào?
7. Nếu STS hết hạn 10:05 nhưng URL còn TTL tới 10:10 thì thời điểm nào khiến URL không còn dùng được?
8. Trên ACK, tại sao một pod ký URL thành công còn pod khác `SignatureDoesNotMatch`?
9. Vì sao sửa `host` hoặc `x-oss-process` sau khi ký có thể làm lỗi?
10. RAM role có Allow GetObject nhưng bucket policy Deny cùng prefix thì kết quả ra sao?
11. Khi Block Public Access bật, ACL public-read còn tác dụng với anonymous GET không?
12. Khác biệt giữa CORS preflight `OPTIONS` và actual signed `PUT` là gì?
13. Vì sao không nên dùng `Origin: *` để thay cho authorization?
14. Trong custom domain/CDN, vì sao không thể tùy tiện thay hostname của presigned OSS URL?
15. Làm sao chứng minh người dùng chỉ có quyền tải đúng hóa đơn của tenant mình?
16. Những dữ liệu nào cần redaction khi lưu OSS error vào SLS và báo cáo sự cố?
17. Nếu một URL hết hạn, có thể sửa `x-oss-expires` ngay trên link để dùng tiếp không? Tại sao?
18. Khi nào nên sửa code signer, khi nào nên sửa RAM policy và khi nào nên sửa CORS?

## 22. Tài liệu tham khảo chính thức

Các tài liệu dưới đây phản ánh cơ chế OSS theo thông tin công bố đến **tháng 11/2026**. Kiểm tra SDK version, region, loại endpoint và policy thực tế trước khi áp dụng:

- [OSS — V4 signatures in presigned URLs](https://www.alibabacloud.com/help/en/oss/developer-reference/add-signatures-to-urls): format `x-oss-*`, canonical query/headers và expiry.
- [OSS — Include a V4 signature in Authorization header](https://www.alibabacloud.com/help/en/oss/developer-reference/recommend-to-use-signature-version-4): scope region/date và header signing.
- [OSS — Troubleshoot SignatureDoesNotMatch](https://www.alibabacloud.com/help/en/oss/when-you-use-oss-api-or-oss-sdks-the-signaturedoesnotmatch-error-is-reported): credential, endpoint, SDK và signing mismatch.
- [OSS — Error 0002-00000602](https://www.alibabacloud.com/help/en/oss/user-guide/0002-00000602): mismatch do HTTP method, headers, query hoặc giới hạn IP khi ký.
- [OSS — Resolve RequestTimeTooSkewed](https://www.alibabacloud.com/help/en/oss/the-the-difference-between-the-request-time-and-the-current-time-is-too-large-error-message-is-returned): clock skew và UTC.
- [OSS — Error 0002-00000235](https://www.alibabacloud.com/help/en/oss/user-guide/0002-00000235): thời gian request sớm hơn hiệu lực URL.
- [OSS — Error 0002-00000236](https://www.alibabacloud.com/help/en/oss/user-guide/0002-00000236): signed URL đã hết hạn.
- [OSS — Use presigned URLs for uploads](https://www.alibabacloud.com/help/en/oss/user-guide/upload-files-using-presigned-urls): V4 Java example, PUT/POST và signed headers.
- [OSS — RAM Policy](https://www.alibabacloud.com/help/en/oss/user-guide/ram-policy/): principal, resource, explicit deny và policy diagnostics.
- [OSS — Access control mechanisms](https://www.alibabacloud.com/help/en/oss/how-to-control-access-permissions-on-oss): RAM, bucket policy, ACL, STS và referer.
- [OSS — Block Public Access](https://www.alibabacloud.com/help/en/oss/user-guide/block-public-access): quyền truy cập anonymous và cấp độ bảo vệ.
- [OSS — Configure CORS](https://www.alibabacloud.com/help/en/oss/user-guide/configure-cross-origin-resource-sharing/): origins, methods, headers và preflight.
- [OSS — HTTP 403 error codes](https://www.alibabacloud.com/help/en/oss/user-guide/http-403-error-code): định danh mã lỗi theo response.
- [ACK — Use RRSA for pod access](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/use-rrsa-to-authorize-pods-to-access-different-cloud-services): STS/OIDC identity trên ACK.

**Điểm cần ghi nhớ:** để sửa OSS 403, phải biết **OSS đang bác bỏ điều gì**: signature, thời hạn, identity hay policy. V4 presigned URL ràng buộc method/URI/query/headers, hết hiệu lực theo **URL deadline và cả STS deadline**, trong khi `AccessDenied` đòi hỏi kiểm action/resource/explicit deny. Dùng SDK V4, RAM role tạm với quyền tối thiểu, response `Code/EC/RequestId`, log đã redacted và các phép thử đúng method/endpoint sẽ giúp khắc phục lỗi chính xác mà không đánh đổi bảo mật dữ liệu.
