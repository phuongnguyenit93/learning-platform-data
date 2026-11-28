# Phát hiện thay đổi gây mất tương thích trước khi phát hành

> **Chương:** Kiểm thử hợp đồng và đánh giá chất lượng thiết kế  
> **Học phần:** `INTEGRATION_API_FUNDAMENTALS`

## Mục tiêu học tập

Một nền tảng học tập cung cấp API để tra cứu chứng chỉ và tiếp nhận yêu cầu cấp chứng chỉ. Nhóm phát triển muốn đổi trường `certificateId` thành `id`, thêm trạng thái `REVOKED`, chuẩn hóa timestamp và chuyển thao tác cấp chứng chỉ từ đồng bộ sang bất đồng bộ. Họ cập nhật schema, chạy unit test và thấy hệ thống “xanh”. Tuy nhiên, một đối tác vẫn giải mã response theo cấu trúc cũ, một SDK dùng `switch` không xử lý trạng thái mới và một batch job chỉ chạy cuối tháng chưa được kiểm thử.

**Một bản phát hành mới hoạt động đúng theo code mới không đồng nghĩa nó tương thích với những consumer đang tồn tại.** Mục tiêu của kiểm thử hợp đồng là phát hiện trước các thay đổi khiến request từng hợp lệ trở thành không hợp lệ, response không còn đọc được, hoặc một workflow tiếp tục chạy nhưng cho kết quả nghiệp vụ sai.

Bài này thuộc `INTEGRATION_API_FUNDAMENTALS`: học thiết kế API như **hợp đồng giao tiếp giữa các hệ thống**, từ request–response, dữ liệu và HTTP đến lỗi, phiên bản, bảo mật, độ tin cậy, hiệu năng và khả năng tương thích. Vì vậy, “breaking change” phải được hiểu rộng hơn **diff của JSON schema**.

Sau bài học, bạn có thể:

1. Xác định **baseline hợp đồng** đúng cho một bản phát hành đang được consumer sử dụng.
2. Phân biệt **thay đổi tương thích**, **có điều kiện**, **breaking** và **chưa đủ bằng chứng**.
3. Đánh giá thay đổi ở **hai chiều**: request mà provider chấp nhận và response/hành vi mà consumer mong đợi.
4. Phát hiện rủi ro trong **path, method, status, content type, field, enum, nullable, defaults, lỗi, authentication, authorization, pagination, idempotency và tính nhất quán**.
5. Kết hợp **OpenAPI diff**, provider contract tests, consumer-driven contract tests và end-to-end tests.
6. Thiết kế **release gate trong CI/CD**, xử lý ngoại lệ có trách nhiệm và chuẩn bị migration/rollback.
7. Sử dụng một **ma trận kiểm thử** và các Given–When–Then để ngăn regression trước khi công bố API mới.
8. Giải thích giới hạn của kiểm thử tự động: một phép so schema thành công không chứng minh mọi consumer sẽ tiếp tục hoạt động.

**Quy ước:** mọi URL `example.test`, dữ liệu chứng chỉ, token, ID, kết quả thử và số liệu trong ví dụ đều **giả định**; không phải tài nguyên hệ thống thật.

## 1. Breaking change là gì từ góc nhìn người tích hợp?

Một thay đổi là **gây mất tương thích** khi nó làm một consumer đã dùng phiên bản/hành vi được hỗ trợ **không thể tiếp tục thực hiện một use case hợp lệ** theo kỳ vọng trước đó, nếu consumer chưa kịp sửa.

Ví dụ:
- Một GET cũ yêu cầu `/v1/certificates/{id}` nay trả `404` vì route bị xóa.
- Response đổi `certificateId` sang `id` khiến client cũ không lấy được định danh.
- Server bắt buộc `templateId` dù trước đây POST cho phép bỏ trường đó.
- Client nhận `202 Accepted` thay `201 Created` và nhầm “đã xếp hàng” với “đã cấp xong”.
- Hệ thống chuyển đơn vị từ giây sang mili-giây nhưng giữ cùng field kiểu number; parser vẫn chạy, dữ liệu lại sai.
- Server thay cách sắp xếp mặc định, làm client bỏ sót hoặc xử lý trùng chứng chỉ.
- Quyền cấp chứng chỉ thay đổi; client từng có quyền nay nhận `403`.

**Breaking change phụ thuộc đối tượng được bảo đảm:** một client dùng SDK nghiêm ngặt có thể gãy khi có enum mới, trong khi một client khác đã xử lý `UNKNOWN` vẫn hoạt động. Vì thế phải kết hợp **hợp đồng công bố**, **hành vi thực tế** và **mức độ chịu thay đổi của consumer**.

### 1.1. Phát hành thành công có nhiều chiều

| Kiểm tra | Câu hỏi | Chưa đủ nếu chỉ... |
| --- | --- | --- |
| **Syntax/schema** | Request/response còn đúng định dạng không? | Validate JSON thành công. |
| **Behavior/semantics** | Ý nghĩa thao tác có như trước không? | Field giữ nguyên tên/kiểu. |
| **Protocol** | Status, headers, media type, caching đúng không? | HTTP 2xx. |
| **Security** | Identity, scope, tenant/object isolation được giữ không? | Token còn hợp lệ. |
| **Reliability** | Retry, idempotency, timeout, async outcome còn đúng không? | Unit test handler pass. |
| **Consumer compatibility** | SDK/đối tác hiện có vẫn thực hiện use case không? | Provider tests pass. |
| **Operations** | Rollout, rollback, telemetry và migration có khả thi không? | Deploy thành công. |

Một API có thể tương thích về schema nhưng **không tương thích về hành vi** hoặc phá ràng buộc bảo mật.

## 2. Phân biệt “thay đổi” với “thay đổi được bảo đảm”

Một provider có thể sửa lỗi không được tài liệu hóa, thêm tối ưu cache hoặc thay đổi kiến trúc nội bộ mà **không** cần major API version. Nhưng nếu người dùng phụ thuộc vào hành vi cũ đã được công bố hoặc được duy trì như một cam kết, tác động có thể vẫn đáng kể.

Hãy lập danh sách:
1. Điều gì được mô tả trong OpenAPI/reference docs?
2. Điều gì được công bố trong changelog/SLA/compatibility policy?
3. SDK chính thức đang sinh request và parse response ra sao?
4. Các consumer đã đăng ký đang dùng route/field/behavior nào?
5. Có deprecation notice hay ngày sunset đã được thông báo chưa?
6. Những lỗi bảo mật cần khắc phục có làm thay đổi quyền hiện có không?

Không được lấy “OpenAPI chưa ghi trường đó” làm lý do bỏ qua ảnh hưởng của một behavior mà SDK chính thức đã phụ thuộc trong nhiều phiên bản.

## 3. Tìm đúng baseline trước khi chạy diff

Một lỗi thường gặp là so `main` với một nhánh feature, trong khi production đang chạy một release khác. Kết quả có thể bỏ sót thay đổi đã tồn tại trên main nhưng **chưa được phát hành**.

Baseline nên là **hợp đồng đang được hỗ trợ và đã phát hành** cho đúng consumer group/version, không nhất thiết là file gần nhất trong repository.

| Nguồn baseline | Khi thích hợp | Rủi ro |
| --- | --- | --- |
| OpenAPI được phát hành cùng release đang chạy | So phiên bản kế tiếp của cùng contract. | File có thể không khớp runtime nếu drift. |
| Contract từ deployment production đã được xác minh | Khi cần xác định behavior thật đang được dùng. | Có thể thiếu semantic docs. |
| Contract registry đã version/pin | Nhiều consumer/provider phối hợp. | Registry cần governance và provenance. |
| Consumer-driven contracts đang được công bố | Đánh giá kỳ vọng client cụ thể. | Không bao phủ consumer không đăng ký. |
| SDK chính thức cho phiên bản đang hỗ trợ | Phát hiện breaking đối với generated clients. | Không đại diện mọi client tự viết. |

### 3.1. Cần pin thêm những gì?

Một phép so có thể tái lập nên ghi:
- `old_contract_id` và `candidate_contract_id`;
- Hash/commit/build version của spec và server;
- API version/route scope;
- Định dạng OpenAPI (ví dụ 3.1) và quy tắc resolve `$ref`;
- Environment và feature flags nếu hợp đồng khác nhau;
- Version của diff tool/rule set;
- Consumer group hoặc supported SDK range.

**Không âm thầm đổi baseline** chỉ để kết quả diff trông ít lỗi hơn.

## 4. Tư duy hai chiều: input và output có bất đối xứng

Hãy nghĩ tới tập request cũ mà provider từng chấp nhận là \(R_{\mathrm{old}}\), tập request phiên bản mới chấp nhận là \(R_{\mathrm{new}}\).

Để duy trì tương thích ở phía nhận request của **cùng một endpoint/contract**, ta thường mong:

\[
R_{\mathrm{old}} \subseteq R_{\mathrm{new}}
\]

Nghĩa là **request cũ hợp lệ vẫn hợp lệ**. Từ đó:
- Bắt buộc thêm một field request → **thu hẹp** tập request hợp lệ → có nguy cơ breaking.
- Nới maximum độ dài hoặc làm field request không còn bắt buộc → **mở rộng** tập request → thường ít rủi ro hơn.
- Thu hẹp enum đầu vào → client từng gửi một giá trị hợp lệ có thể bị từ chối.

Còn với output, consumer cũ thường kỳ vọng một tập response/hành vi đã công bố. Phiên bản mới cần **trả những kết quả mà consumer cũ xử lý được**, đồng thời giữ ngữ nghĩa và bảo đảm các field cũ.

### 4.1. Bảng chỉ hướng kiểm tra

| Thay đổi | Ở request provider **nhận** | Ở response provider **trả** |
| --- | --- | --- |
| Trường optional → required | **Breaking** cho request cũ không có trường. | Thường là cam kết mạnh hơn, nhưng cần kiểm behavior/consumer. |
| Trường required → optional | Thường mở rộng input hợp lệ. | **Breaking** nếu client cũ dựa vào trường luôn có. |
| Cho phép `null` khi trước đây không | Thường nới input nếu semantics nhất quán. | **Breaking** nếu client cũ không xử lý null. |
| Không còn cho phép `null` | **Breaking** cho client từng gửi null hợp lệ. | Thường giảm trạng thái output, nhưng vẫn kiểm semantics. |
| Mở rộng enum | Thường server nhận thêm giá trị, nếu behavior phù hợp. | **Có thể breaking** với client xử lý enum exhaustive. |
| Thu hẹp enum | **Breaking** nếu bỏ giá trị request hợp lệ. | Có thể tương thích ở schema, nhưng mất behavior đã có. |
| Đổi field type | Có thể breaking. | Có thể breaking. |
| Thêm field tùy chọn | Thường mở rộng request, nếu parser cho phép. | Có điều kiện: client có thể từ chối unknown properties. |
| Xóa field | Có thể thay đổi validation/semantics. | Thường breaking nếu consumer đọc field. |

**Bảng là heuristic**, không phải định lý đầy đủ. Nó chưa xét protocol, defaults, validation, unknown-field policy, authorization và semantic changes. Kiểm thử thực tế phải dựa trên **các contract cụ thể và các consumer được hỗ trợ**.

## 5. Ví dụ xuyên suốt: API chứng chỉ v1 đang hoạt động

Giả sử một tổ chức hỗ trợ những thao tác:
- `GET /v1/certificates/{certificateId}`;
- `GET /v1/certificates?limit=...&cursor=...`;
- `POST /v1/certificate-requests`;
- `GET /v1/certificate-requests/{operationId}`.

Response GET cũ:

```http
GET /v1/certificates/cert_demo_8245 HTTP/1.1
Host: sandbox.api.example.test
Authorization: Bearer TOKEN_REDACTED
Accept: application/json
```

```http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "cert-demo-repr-7"
X-Request-Id: req_demo_201

{
  "certificateId": "cert_demo_8245",
  "status": "ISSUED",
  "issuedAt": "2026-11-27T08:00:00Z",
  "downloadUrl": null
}
```

Hợp đồng giả định:
- `certificateId` và `status` là bắt buộc.
- `status` thuộc `DRAFT`, `ISSUED`.
- `issuedAt` có thể `null` khi chưa phát hành.
- `downloadUrl` có thể `null` nếu tài nguyên chưa tải được.
- GET trả `200` với JSON nếu được phép đọc; lỗi 401/403/404 theo policy.
- POST request cấp chứng chỉ yêu cầu `completionAttemptId`, còn `templateId` là tùy chọn với default được công bố.
- POST cấp operation theo cách bất đồng bộ và trả `202 Accepted`.

Ví dụ này dùng xuyên suốt để nhận diện thay đổi thật sự ảnh hưởng một consumer đã tồn tại.

## 6. Trước/sau: một thay đổi trông nhỏ nhưng phá nhiều tầng

Một candidate release đề xuất response:

```json
{
  "id": "cert_demo_8245",
  "status": "REVOKED",
  "issuedAt": 1795766400000,
  "verificationUrl": "https://sandbox.api.example.test/v1/verify/cert_demo_8245"
}
```

So với response cũ:
1. `certificateId` được **đổi tên** thành `id`.
2. `status` có giá trị mới `REVOKED`.
3. `issuedAt` từ **ISO 8601 string/null** thành **epoch milliseconds number**.
4. `downloadUrl` bị **xóa**.
5. `verificationUrl` là một field mới.

**Mọi response đều là JSON hợp lệ**, nhưng client cũ có thể:
- Không tìm thấy `certificateId`;
- Crash vì `REVOKED` chưa được xử lý;
- Parse epoch milliseconds như ISO string và tính sai thời gian;
- Hỏng giao diện download;
- Từ chối response có unknown field nếu dùng strict schema.

Một diff chỉ đếm số field thêm/xóa không đủ kết luận rủi ro. Phải hiểu **mức độ sử dụng và ngữ nghĩa**.

### 6.1. Tách thay đổi hợp lệ khỏi việc thay đổi contract tại chỗ

Nếu yêu cầu nghiệp vụ thật sự cần mô hình mới, có thể:
- Giữ response v1 theo contract cũ trong thời gian hỗ trợ;
- Công bố representation **v2** riêng;
- Cung cấp migration guide/SDK;
- Thêm compatibility adapter;
- Dùng canary v2 theo client opt-in.

Không mặc định sửa response `/v1` thành v2 mà không có chiến lược chuyển tiếp.

## 7. So sánh OpenAPI 3.1 cho response cũ và mới

Một đoạn **đặc tả v1 rút gọn**:

```yaml
openapi: 3.1.0
info:
  title: Certificate API - Baseline
  version: 1.0.0
paths:
  /v1/certificates/{certificateId}:
    get:
      parameters:
        - name: certificateId
          in: path
          required: true
          schema: {type: string}
      responses:
        "200":
          description: Certificate detail
          content:
            application/json:
              schema:
                type: object
                required: [certificateId, status, issuedAt]
                properties:
                  certificateId: {type: string}
                  status:
                    type: string
                    enum: [DRAFT, ISSUED]
                  issuedAt:
                    type: [string, "null"]
                    format: date-time
                  downloadUrl:
                    type: [string, "null"]
                    format: uri
        "401": {description: Invalid credential}
        "403": {description: Insufficient permission}
        "404": {description: Not found}
```

Đoạn **candidate sai tương thích** nếu thay cùng route mà không version:

```yaml
openapi: 3.1.0
info:
  title: Certificate API - Candidate
  version: 1.1.0
paths:
  /v1/certificates/{certificateId}:
    get:
      parameters:
        - name: certificateId
          in: path
          required: true
          schema: {type: string}
      responses:
        "200":
          description: Certificate detail
          content:
            application/json:
              schema:
                type: object
                required: [id, status, issuedAt]
                properties:
                  id: {type: string}
                  status:
                    type: string
                    enum: [DRAFT, ISSUED, REVOKED]
                  issuedAt: {type: integer, format: int64}
                  verificationUrl: {type: string, format: uri}
        "401": {description: Invalid credential}
        "403": {description: Insufficient permission}
        "404": {description: Not found}
```

`info.version` mô tả **phiên bản tài liệu OpenAPI**, không tự quyết định client có đang gọi API `/v1` hay không. Cùng path `/v1/...` với shape thay đổi có thể phá consumer dù tài liệu ghi `1.1.0`. Hai bản ở trên chỉ minh họa diff, chưa phải OpenAPI đầy đủ cho production.

### 7.1. Một ví dụ migration tốt hơn

Giữ `/v1/certificates/{id}` tương thích theo cam kết; công bố `/v2/certificates/{id}` với `id`, trạng thái và timestamp mới. Có thể dùng cùng canonical certificate ID và storage, khác **contract adapter**. Việc có hai URL **không có nghĩa tạo hai resource nghiệp vụ**.

## 8. Công cụ diff tĩnh nhìn thấy gì và bỏ sót gì?

Một **OpenAPI diff tool** có thể so sánh schema cũ và mới, phát hiện:
- Route/method bị xóa/đổi;
- Required request property mới;
- Path/query/header parameter bị sửa/xóa;
- Kiểu, format, nullable, enum, schema constraints;
- Media type response bị xóa;
- Status code response thay đổi;
- Security requirements;
- Sự thay đổi của `requestBody` và response body;
- Thay đổi của `components`/`$ref` theo quy tắc công cụ.

Nhưng tool có thể **không hiểu**:
- `issuedAt` chuyển từ múi giờ địa phương sang UTC khi vẫn là string;
- `amount` đổi từ đồng sang xu mà vẫn là number;
- `limit` default thay đổi khi docs/runtime không cập nhật;
- Query trước đây ổn định theo ID, nay sort ngẫu nhiên;
- `200` vẫn xuất hiện nhưng dữ liệu chỉ được ghi sau queue processing;
- Auth policy sâu hơn scope định nghĩa trong spec;
- Cache dùng sai tenant;
- Retry giờ tạo hai chứng chỉ;
- Event/webhook giao hàng lặp hoặc sai thứ tự;
- Từ `201` chuyển `202` nhưng code vẫn parse body chung mà không kiểm terminal state.

**Diff tĩnh là bộ lọc sớm**, không phải chứng nhận hoàn chỉnh về tương thích.

## 9. Phân loại kết quả diff: không chỉ PASS hoặc FAIL

Một đội có thể dùng bốn nhóm:

| Nhóm | Ý nghĩa | Quyết định gợi ý |
| --- | --- | --- |
| **Compatible** | Theo contract và policy đã chứng minh không phá consumer được hỗ trợ. | Tiếp tục kiểm thử thường lệ. |
| **Potentially breaking** | Có thể phá tùy consumer, parser, version, runtime. | Cần review ảnh hưởng và consumer tests. |
| **Breaking** | Đã vi phạm cam kết của phiên bản đang hỗ trợ. | Chặn release cùng contract hoặc yêu cầu migration/exception được phê duyệt. |
| **Unverified/unknown** | Không đủ chứng cứ về semantics/consumer. | Chưa đánh dấu an toàn; điều tra, bổ sung test. |

### 9.1. Ví dụ báo cáo diff có ngữ cảnh

```json
{
  "baseline": "certificate-api-v1-deployed",
  "candidate": "certificate-api-v1-next",
  "findings": [
    {
      "rule": "response-required-property-removed",
      "path": "/v1/certificates/{certificateId}",
      "operation": "GET",
      "property": "certificateId",
      "severity": "BREAKING"
    },
    {
      "rule": "response-enum-expanded",
      "property": "status",
      "from": ["DRAFT", "ISSUED"],
      "to": ["DRAFT", "ISSUED", "REVOKED"],
      "severity": "POTENTIALLY_BREAKING"
    },
    {
      "rule": "response-type-changed",
      "property": "issuedAt",
      "from": "string-or-null",
      "to": "integer",
      "severity": "BREAKING"
    }
  ]
}
```

Cấu trúc và rule names ở đây **minh họa**, không phải định dạng đầu ra của một công cụ cụ thể. CI nên ghi **rule set version** để kết quả có thể tái lập.

## 10. Thay đổi endpoint, method và status code

Một route đổi từ `/v1/certificates` thành `/v1/issued-certificates` có thể phá:
- URL được hardcode;
- SDK method;
- Gateway routing;
- Webhook callback/hypermedia links;
- Firewall/WAF policies;
- Monitoring và alert.

Một số vấn đề khác:

| Thay đổi | Rủi ro |
| --- | --- |
| Xóa GET cũ | Client nhận 404/405 và không tra được tài nguyên. |
| Đổi POST sang PUT | Khác semantics tạo/cập nhật, idempotency và request body. |
| Đổi `200` sang `204` | Client chờ JSON body sẽ lỗi. |
| Đổi `201` sang `202` | “Đã tạo” khác “đã tiếp nhận”; client phải theo dõi operation. |
| Đổi `404` sang `403` | Có thể tiết lộ sự tồn tại resource hoặc phá xử lý lỗi cũ. |
| Xóa `Location` khi trả `201`/`202` có liên kết | Client không tìm được resource/operation. |
| Đổi response `Content-Type` | Parser hoặc content negotiation thất bại. |
| Xóa `ETag` và behavior `If-Match` | Client mất optimistic concurrency hoặc gặp overwrite. |

**Số HTTP giống nhau chưa chắc behavior giống nhau.** Một `200` mới có thể trả dữ liệu tạm, sai timezone hoặc không đảm bảo read-after-write như trước.

## 11. Field, type, nullable và required trong request

Giả sử POST cũ:

```http
POST /v1/certificate-requests HTTP/1.1
Content-Type: application/json
Idempotency-Key: demo-key-8245

{
  "completionAttemptId": "cmp_demo_8245"
}
```

Candidate mới thêm yêu cầu:

```yaml
requestBody:
  required: true
  content:
    application/json:
      schema:
        type: object
        required: [completionAttemptId, templateId]
        properties:
          completionAttemptId:
            type: string
          templateId:
            type: string
```

Nếu `templateId` **trước đây tùy chọn**, client cũ không truyền trường này sẽ bị `400`/`422` → breaking change ở request validation.

### 11.1. Các thay đổi input dễ bỏ qua

- Tăng `minLength` hoặc giảm `maxLength`.
- Thu hẹp khoảng `minimum`/`maximum`.
- Loại bỏ một enum value request hợp lệ.
- `nullable` từ được phép thành không.
- Bắt buộc mới một header như `If-Match`, `Api-Version`.
- Đổi format ID từ chuỗi opaque sang UUID-only.
- Siết content type từ `application/json` sang vendor media type.
- Đổi default khi bỏ qua query/body property.
- Đổi interpretation của `null`, empty string hoặc field bị bỏ qua.
- Bắt buộc idempotency key trong khi client cũ chưa gửi.
- Giới hạn page size thấp hơn, làm request `limit=100` từng hợp lệ nay lỗi.

Không kết luận một validation rule “đúng hơn” là tương thích; có thể nó cần thiết về an toàn nhưng vẫn làm consumer cũ ngừng hoạt động.

## 12. Những thay đổi output làm client cũ hỏng

Với response cũ, consumer có thể kỳ vọng:

```ts
type CertificateV1 = {
  certificateId: string;
  status: "DRAFT" | "ISSUED";
  issuedAt: string | null;
  downloadUrl?: string | null;
};

function renderCertificate(c: CertificateV1): string {
  switch (c.status) {
    case "DRAFT":
      return "Chưa được cấp";
    case "ISSUED":
      return "Đã được cấp";
    default:
      // Client này không biết trạng thái mới.
      throw new Error("UNSUPPORTED_CERTIFICATE_STATUS");
  }
}
```

Nếu provider bắt đầu trả `REVOKED`:
- JSON vẫn hợp lệ đối với candidate schema;
- Client cũ vẫn chạy ở trạng thái khác;
- Nhưng case mới **throw** trong workflow thật.

### 12.1. Các thay đổi nguy hiểm

- Xóa/đổi tên response property cần thiết.
- Một property từng `required` thành `optional`.
- Response thêm `null` ở field từng non-null.
- Response type string → integer, object → array.
- Enum thêm giá trị mới vào trường client xử lý exhaustive.
- Number precision/range tăng vượt giới hạn client runtime.
- Date-time vẫn string nhưng timezone, precision hoặc parsing semantics thay đổi.
- Thêm property nhưng client strict decoder từ chối unknown fields.
- Đổi array order/default sort.
- Đổi link, pagination cursor shape hoặc resource ID semantics.
- Thay media type/charset/encoding không phù hợp.

### 12.2. Thêm optional field có thật sự an toàn?

Với client tolerant-reader bỏ qua unknown response fields, thêm `verificationUrl` thường tương thích. Với client dùng schema `additionalProperties: false` hoặc deserializer strict, field mới có thể gây lỗi. **Đừng cho rằng mọi consumer bỏ qua field lạ.** Thử bằng SDK chính thức và hợp đồng của consumer có liên quan.

### 12.3. Không sửa lỗi bằng cách bỏ schema validation

Cho parser chấp nhận mọi object JSON có thể giảm lỗi tức thì nhưng đánh mất contract checking. Hướng phù hợp là **thiết kế khả năng tiến hóa có chủ đích**, chẳng hạn định nghĩa extension points, unknown enum fallback khi phù hợp và versioning khi thay đổi thực sự breaking.

## 13. Thay đổi ngữ nghĩa: diff schema có thể hoàn toàn im lặng

Xét cùng JSON:

```json
{
  "duration": 90,
  "progress": 1
}
```

Nếu `duration` trước đây tính **giây** nay tính **mili-giây**, hoặc `progress=1` từ “100%” thành “1%”, mọi field vẫn đúng tên/kiểu. Nhưng UI và nghiệp vụ có thể sai rất nặng.

Những thay đổi ngữ nghĩa cần review:
- Đơn vị đo, tiền tệ, quy tắc làm tròn;
- Timezone, calendar boundary, timestamp precision;
- “Không có” là `null`, missing hay empty?
- `status=SUCCESS` là accepted hay completed?
- Sắp xếp, tính ổn định của cursor và snapshot;
- Tính duy nhất resource ID;
- Default filter và visibility scope;
- Search eventual consistency và read-your-writes;
- Field vốn là immutable nay mutable;
- Khi nào có side effect và một lệnh có thể tạo mấy đối tượng;
- Quy tắc authorization hoặc data retention.

**Semantic compatibility** cần bảng use cases, ví dụ dữ liệu, acceptance tests và xác nhận owner nghiệp vụ. Công cụ schema diff không thể đoán ý nghĩa “90” ngoài tài liệu.

## 14. Kiểm thay đổi ở headers, media type và cache

Header là một phần của contract:
- `Authorization` và các token requirements;
- `Content-Type`/`Accept`;
- `ETag`, `If-Match`, `If-None-Match`;
- `Cache-Control`/`Vary`;
- `Retry-After`;
- `Location`;
- Correlation/request ID;
- Header version hoặc idempotency key của API.

### 14.1. `Accept` và `Content-Type` không thể tráo nhau

Client gửi `Accept: application/json` để chọn response format. Request `Content-Type: application/json` nói body client **đang gửi** là JSON.

Nếu provider đổi POST input từ JSON sang Protobuf-only → client cũ có thể nhận `415 Unsupported Media Type`. Nếu provider bỏ JSON response và chỉ trả media type khác → client có thể gặp `406 Not Acceptable` hoặc parse failure tùy negotiation.

### 14.2. `Vary` và cache key có thể gây lỗi không thấy trong spec diff

Nếu response cùng URI khác nhau theo `Api-Version` hoặc `Accept`, cache phải phân biệt biến thể. Thay cách chọn version mà quên `Vary`/cache key có thể trả **response v1 cho client v2**.

Cũng vậy, response cá nhân/tenant-specific không được cache public thiếu phạm vi quyền. **Kiểm thử tương thích phải giữ security/correctness**, không chỉ schema.

### 14.3. ETag khác API version

`ETag: "cert-demo-repr-7"` định danh phiên bản **selected representation** phục vụ conditional requests, không phải API contract v7. Nếu đổi representation ở v2, cần bảo đảm validator phù hợp và `If-Match` không bị dùng như version selector.

## 15. Lỗi và tính tin cậy là một phần của hợp đồng

Một client có thể xử lý `429` bằng backoff, `401` bằng token renewal, `409` bằng đối soát, `412` bằng đọc lại ETag. Nếu candidate đổi error mapping hoặc body shape, consumer có thể retry nhầm, lặp side effect hoặc không thể hỗ trợ người dùng.

Ví dụ lỗi theo `application/problem+json`:

```http
HTTP/1.1 429 Too Many Requests
Content-Type: application/problem+json
Retry-After: 5
X-Request-Id: req_demo_rate_1

{
  "type": "https://sandbox.api.example.test/problems/rate-limited",
  "title": "Rate limit exceeded",
  "status": 429,
  "code": "RATE_LIMITED",
  "requestId": "req_demo_rate_1"
}
```

Nếu candidate thay `429` bằng `500` và bỏ `Retry-After`, client cũ có thể dùng chiến lược retry khác và tạo retry storm.

### 15.1. Một bộ câu hỏi khi lỗi thay đổi

- Có status code cũ bị xóa không?
- Error body còn trường `code`, `requestId` như đã hứa không?
- Có trường mới nhạy cảm bị lộ qua `detail` không?
- Retryability có thay đổi không?
- Thời gian chờ `Retry-After` còn hợp lệ không?
- Khi timeout/`504` sau POST, outcome có còn đối soát được không?
- `401`/`403`/`404` có còn chính sách che tồn tại resource đúng không?
- Provider có gửi `202` chỉ khi đã **tiếp nhận công việc bền vững** theo contract không?

## 16. Authentication và authorization: tương thích không được đánh đổi bảo mật

Thay đổi security có thể làm client đang hoạt động không gọi được:
- Scope `courses:read` đổi thành `courses:view` mà không có migration.
- Bắt buộc mTLS hoặc header mới.
- Token issuer/audience change.
- Token lifetime bị rút rất ngắn.
- Object-level authorization siết lại.
- API v1 còn đường bypass permission khi v2 đã sửa.

Điểm quan trọng: **nếu behavior cũ không an toàn, việc sửa có thể buộc phải ưu tiên bảo mật dù tạo breaking change**. Không được giữ lỗ hổng chỉ để “giữ tương thích”. Thay vào đó:
1. Ghi rõ tác động tới các client hợp lệ;
2. Phân biệt quyền chưa đúng hợp đồng với policy cần thiết;
3. Thiết kế migration/notification phù hợp mức khẩn cấp;
4. Kiểm mọi version còn hoạt động có cùng mức bảo vệ;
5. Theo dõi `401`/`403` theo version/consumer sau release.

Tính tương thích là mục tiêu thiết kế **dưới các ràng buộc an toàn**, không phải lý do bỏ authorization.

## 17. Tương thích của async task, webhook và event

Một API tích hợp không chỉ có request-response đồng bộ. Khi POST trả `202 Accepted`, hợp đồng còn bao gồm:
- Khi nào request thực sự được tiếp nhận bền vững;
- Operation URL/ID và quyền tra cứu;
- Trạng thái `PENDING`, `RUNNING`, `SUCCEEDED`, `FAILED`, `CANCELED`;
- Retry/polling interval, retention và expiration;
- Cấu trúc result/error và thời điểm có side effect;
- Webhook type, payload, signature, retry, delivery ordering;
- Idempotency và cách xử lý duplicate events.

### 17.1. Một thay đổi không thấy trong HTTP schema chính

Giả sử v1 luôn trả `202` với operation ID, worker sau đó phát hành chứng chỉ. Candidate vẫn trả đúng `202` và body cũ nhưng:
- Chỉ lưu job trong memory;
- Khi process restart, job biến mất;
- Client GET status nhận 404;
- Webhook có thể không được gửi.

**Contract wire format không thay đổi, nhưng độ tin cậy đã giảm và nghiệp vụ gãy.** Phải có tests theo vòng đời tác vụ, không chỉ validate JSON 202.

### 17.2. Webhook cũng là hợp đồng

Một consumer webhook có thể yêu cầu event `certificate.issued` với:
- `eventId` để deduplicate;
- `occurredAt` timezone rõ;
- `certificateId`;
- `tenantId` theo scope;
- Signature header và cách kiểm;
- At-least-once delivery có thể duplicate;
- Retry/backoff và acknowledgment semantics.

Nếu provider đổi `certificate.issued` thành `certificate.created` hoặc bỏ `eventId`, **consumer webhook** có thể gãy dù REST GET vẫn tương thích. Trong webhook, provider đóng vai **HTTP client/producer**, còn bên nhận là **consumer**; cần kiểm cả chiều giao tiếp và security.

## 18. Kiểm thử hợp đồng provider khác consumer-driven contract thế nào?

| Nhóm test | Ai thường sở hữu? | Xác nhận điều gì? | Giới hạn |
| --- | --- | --- | --- |
| **Schema/static diff** | Provider hoặc platform governance. | OpenAPI cũ/mới có khác biệt cấu trúc? | Không hiểu toàn bộ business semantics. |
| **Provider contract tests** | Đội API. | Runtime thực thi đúng spec cho nhiều trạng thái? | Có thể thiếu use case của consumer. |
| **Consumer-driven contracts (CDC)** | Consumer công bố kỳ vọng, provider xác minh. | Response/behavior mà consumer cụ thể đang phụ thuộc có còn được đáp ứng? | Consumer không xuất bản contract sẽ không được đại diện. |
| **SDK compatibility tests** | Đội SDK/partner integration. | Generated/handwritten client cũ parse/gọi được candidate? | Có thể chỉ phủ ngôn ngữ/SDK được test. |
| **Integration/E2E tests** | Nhiều đội. | Gateway, auth, DB, cache, queue và service thực phối hợp đúng? | Tốn thời gian/dữ liệu, không đại diện mọi traffic. |
| **Canary/observability** | Vận hành và release owners. | Có lỗi thực sau rollout trong phạm vi được chọn? | Phát hiện sau deploy, phải có cơ chế dừng/rollback. |

Không chọn **một** loại test rồi tuyên bố “không thể có breaking change”. Các lớp test bù đắp nhau.

### 18.1. Consumer-driven contract không phải provider unit test

Ví dụ consumer A nói: “Khi GET chứng chỉ được cấp, response phải có `certificateId` là string và `status=ISSUED`.” Consumer B nói: “Khi trạng thái REVOKED xuất hiện, tôi cần thông tin thu hồi hoặc một error path an toàn.” Provider cần xác minh candidate đáp ứng **tập kỳ vọng có đăng ký và được hỗ trợ**.

### 18.2. Provider có thể pass tests mà consumer vẫn fail

Nếu provider chỉ kiểm schema candidate và tạo mock phù hợp v2, mọi test có thể xanh. Nhưng SDK v1 vẫn gọi `certificateId`, hoặc mobile app không xử lý enum mới. Vì vậy cần **replay yêu cầu cũ và chạy consumer test với provider candidate**.

## 19. Chuyển kỳ vọng consumer thành test cụ thể

Một consumer không nên chỉ nói “cần API ổn định”. Nên có interaction cụ thể:

```gherkin
Feature: Consumer đọc chứng chỉ qua contract v1

  Scenario: Chứng chỉ đã cấp có định danh và thời gian
    Given một certificate ISSUED thuộc tenant A
    And consumer A có quyền certificates:read trong tenant A
    When consumer A GET /v1/certificates/{certificateId}
    Then HTTP status là 200
    And Content-Type là application/json
    And body.certificateId là string không rỗng
    And body.status là ISSUED
    And body.issuedAt là ISO 8601 string
```

Điều kiện như “chứng chỉ thuộc tenant A” phải được cung cấp bằng fixture/state setup có kiểm soát, không dùng ID ngẫu nhiên trong production.

### 19.1. Chỉ test shape không đủ

Consumer contract tốt cần các điểm **được consumer dựa vào thật**, chẳng hạn:
- Field nào bắt buộc;
- Enum/nullable/format;
- Status/error code cụ thể;
- Pagination/cursor;
- Trường hợp bị từ chối vì quyền;
- Conditional GET/ETag;
- Operation 202 và status terminal;
- Bảo đảm thời điểm dữ liệu visible.

### 19.2. Không phóng đại kết luận của CDC

Một CDC pass nghĩa là **những kỳ vọng đã được khai báo** được thỏa mãn trong môi trường/phiên bản được test. Nó không có nghĩa tất cả client tự viết đều an toàn. Cần inventory consumer, SDK range, traffic telemetry và chính sách hỗ trợ.

## 20. Provider contract test phải kiểm request hợp lệ cũ vẫn hoạt động

Một ví dụ pseudocode dùng Node.js và `assert`, không phải script sẵn chạy với domain giả:

```js
import assert from "node:assert/strict";

async function getCertificate(apiBase, token, id) {
  const response = await fetch(
    apiBase + "/v1/certificates/" + encodeURIComponent(id),
    {
      headers: {
        Authorization: "Bearer " + token,
        Accept: "application/json"
      }
    }
  );
  const body = await response.json();
  return { response, body };
}

// Fixture: certificate thuộc tenant test và caller có quyền.
// Dùng base URL/secret test được cấp, không dùng token production.
async function testV1ProviderContract(apiBase, token, certificateId) {
  const { response, body } = await getCertificate(
    apiBase, token, certificateId
  );

  assert.equal(response.status, 200);
  assert.match(
    response.headers.get("content-type") || "",
    /application\/json/
  );
  assert.equal(typeof body.certificateId, "string");
  assert.ok(["DRAFT", "ISSUED"].includes(body.status));
  assert.ok(
    body.issuedAt === null ||
    (typeof body.issuedAt === "string" && !Number.isNaN(Date.parse(body.issuedAt)))
  );
  assert.ok(!("id" in body) || typeof body.id === "string");
}
```

**Lưu ý:** kiểm timestamp bằng `Date.parse` ở đây chỉ minh họa khái niệm; nó không xác minh đầy đủ định dạng ISO 8601, timezone hay business semantics. Trong bộ test thật, dùng JSON Schema/OpenAPI validator đáng tin, fixture được quản lý, negative tests và precondition rõ.

### 20.1. Tại sao không dùng test v2 thay cho v1?

Nếu v1 còn được hỗ trợ, candidate phải pass **test v1** dù provider đã có v2. Test v2 chỉ chứng minh hợp đồng mới, không chứng minh client cũ còn hoạt động. Cần chạy test theo **mọi version đang được hỗ trợ**.

### 20.2. So sánh status và result chứ không chỉ JSON

Với một POST v1, test phải kiểm:
- Input trước đây hợp lệ vẫn được nhận;
- Status 201/202 đúng contract;
- Không tạo tác dụng phụ trùng;
- Khi timeout/retry, business operation có thể được đối soát;
- Nếu 202, có operation resource được đọc theo quyền và terminal outcome.

## 21. Ma trận kiểm thử thay đổi request

| Đầu vào cũ hợp lệ | Candidate thay đổi | Thử nghiệm trước release | Kết quả mong muốn |
| --- | --- | --- | --- |
| POST thiếu `templateId` | Thêm required. | Replay payload cũ. | Không bị từ chối nếu vẫn tuyên bố tương thích. |
| `limit=100` | Max giảm xuống 50. | GET với limit 100. | Có policy/migration; không âm thầm break. |
| Filter `status=DRAFT` | Xóa enum DRAFT. | GET với filter cũ. | Còn được xử lý hoặc version mới rõ ràng. |
| Field `issuedAt=null` trong update | Không nhận null. | PATCH payload cũ. | Không biến thành lỗi mới trái contract. |
| Header `If-Match` optional | Nay bắt buộc. | PATCH không có header. | Đánh giá breaking và security/concurrency policy. |
| Body `application/json` | Chỉ nhận vendor media type. | POST JSON cũ. | Không xuất hiện 415 ngoài migration đã công bố. |
| URI `/v1/certificates/{id}` | Route đổi. | GET URI cũ. | Route còn hoặc có migration/redirect phù hợp semantics. |
| Client dùng query param cũ | Param bị rename. | Gọi query cũ. | Không bỏ qua filter âm thầm dẫn tới dữ liệu sai. |
| `Idempotency-Key` theo contract cũ | TTL/scope đổi. | Retry cùng ý định. | Không tạo duplicate side effects trái contract. |
| Token `certificates:read` | Scope name đổi. | GET bằng client cũ có quyền. | Kế hoạch chuyển grants, không bypass bảo mật. |

### 21.1. Cần phân biệt “request lỗi hợp lệ” với “request thành công”

Trong negative tests, một request **được thiết kế phải 403** mà candidate trả 403 vẫn **pass test**. Không tính mọi 4xx là test failure; dựa vào **expected outcome**. Ngược lại, một request hợp lệ bị 403 ngoài dự kiến là breaking/security regression cần điều tra.

## 22. Ma trận kiểm thử thay đổi response

| Kỳ vọng consumer cũ | Candidate thay đổi | Test cần có |
| --- | --- | --- |
| `certificateId` luôn có | Rename thành `id` | Validate required field/SDK decode. |
| `status` chỉ DRAFT, ISSUED | Thêm REVOKED | Test exhaustive switch/unknown value path. |
| `issuedAt` string/null | Đổi number | Validate type/format + business meaning. |
| `downloadUrl` có thể null | Xóa field | Test client hiển thị download/placeholder. |
| 200 kèm JSON | 204 no body | Test parser và status handling. |
| JSON schema content type | Trả vendor media type | Test Accept/Content-Type handling. |
| GET collection sắp theo `issuedAt DESC` | Đổi default sort | Test stable ordering/pagination. |
| `nextCursor` opaque | Dùng cursor chưa URL-safe | Test link/query encoding, cursor continuity. |
| `ETag` và 304 | Bỏ validator | Test conditional GET/cache correctness. |
| Error `code=RATE_LIMITED` | Đổi code/body | Test retry/backoff mapping. |
| 202 kèm operation ID | Bỏ status URL | Test workflow đến terminal completion. |
| Dữ liệu thuộc tenant A | Cache trả tenant B | Security E2E test chặn phát hành. |

### 22.1. Kiểm response thật, không chỉ mock

Mock có thể theo candidate schema hoàn hảo, trong khi server thực bị:
- Serializer omits null field;
- Gateway sửa content type;
- Cache trả representation cũ;
- DB mapper dùng field cũ;
- Auth middleware bị đổi;
- Worker trả operation không tồn tại;
- Error handler không tuân `application/problem+json`.

Vì thế chạy runtime contract test trong môi trường được phép, với dữ liệu tổng hợp tương đương production.

## 23. Các tiêu chí đánh giá breaking change theo mức độ

Một ma trận đánh giá có thể dựa trên:

| Tiêu chí | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Contract guarantee** | Có vi phạm điều đã công bố? | Xóa required field. |
| **Consumer reach** | Bao nhiêu client đang dùng? | SDK v1 đã phát hành trên mobile. |
| **Business severity** | Sai gì nếu lỗi? | Cấp trùng chứng chỉ, sai tiền, lộ dữ liệu. |
| **Detectability** | Lỗi thấy ngay hay âm thầm? | Parse error vs sai timezone. |
| **Recoverability** | Client có cách xử lý tạm? | Upgrade SDK hay cần migrate dữ liệu. |
| **Security/privacy** | Có vượt quyền/lộ dữ liệu không? | Cache key thiếu tenant. |
| **Version scope** | Ảnh hưởng v1 hay chỉ v2 opt-in? | Đổi path v1 tại chỗ. |
| **Operational evidence** | Có telemetry/contract tests đủ không? | Batch cuối tháng chưa chạy. |

### 23.1. Phân biệt severity với loại tương thích

Một thay đổi đã được chứng minh breaking nhưng ít consumer sử dụng vẫn là **breaking**. Tác động ít chỉ làm thay đổi **mức ưu tiên và kế hoạch migration**, không biến nó thành compatible.

### 23.2. Phát hiện sai lệch âm thầm là ưu tiên cao

“Ứng dụng crash vì field thiếu” thường dễ thấy hơn “ứng dụng parse được nhưng hiểu giá trị sai”. Các trường hợp thời gian, tiền, đơn vị, quyền và thứ tự cần **business assertions** cụ thể.

## 24. Release pipeline: từ spec diff tới quyết định phát hành

Một pipeline điển hình:

```mermaid
flowchart TD
    A[Pull Request / Change Proposal] --> B[Chọn deployed baseline đúng version]
    B --> C[Lint và validate OpenAPI candidate]
    C --> D[Static diff + policy classification]
    D --> E{Có breaking/unknown?}
    E -->|Có| F[Review chủ sở hữu contract + consumer impact]
    E -->|Không| G[Provider contract tests]
    F --> H{Version/migration/approved exception?}
    H -->|Không| X[Block merge/release]
    H -->|Có| G
    G --> I[Consumer-driven + SDK compatibility]
    I --> J[Integration tests: gateway auth DB cache]
    J --> K[Security + async + reliability checks]
    K --> L{Mọi gates đạt?}
    L -->|Không| X
    L -->|Có| M[Canary / controlled rollout]
    M --> N[Monitor metrics, stop/rollback criteria]
    N --> O[Release + changelog + migration docs]
```

Không nhất thiết mọi tổ chức có đầy đủ công cụ ngay từ đầu. Nhưng **đổi API công khai mà không có baseline, diff, test và phê duyệt ảnh hưởng** là rủi ro cần giảm dần.

### 24.1. Kiểm ngay ở pull request

Khi PR sửa OpenAPI:
- Validate YAML/JSON và resolve `$ref`.
- Lint conventions: operation IDs, error schemas, security schemes, examples.
- Diff so với deployed baseline.
- Annotate các findings vào PR.
- Yêu cầu tác giả giải thích **ý nghĩa nghiệp vụ** của thay đổi.
- Gắn reviewer từ provider, SDK/consumer owners hoặc security khi thích hợp.

**Đừng để kiểm tra breaking đầu tiên diễn ra sau khi đã phát hành release candidate tới production.**

## 25. Pseudocode cổng kiểm tra CI

Đây là **mẫu YAML pipeline giả định**. Tên script, file và công cụ cần được tổ chức hiện thực; không phải cấu hình dùng trực tiếp và bài này **không chạy lệnh**.

```yaml
name: api-contract-compatibility
on:
  pull_request:
    paths:
      - "api/openapi.yaml"
      - "api/contract-tests/**"

jobs:
  compatibility:
    runs-on: isolated-test-runner
    steps:
      - name: Checkout candidate
        run: checkout-candidate-code

      - name: Fetch released baseline
        run: fetch-pinned-contract-baseline

      - name: Validate OpenAPI
        run: validate-openapi-candidate

      - name: Static compatibility diff
        run: generate-api-diff-report

      - name: Evaluate release policy
        run: evaluate-breaking-change-policy

      - name: Test provider contract
        run: provider-contract-tests-in-isolated-env

      - name: Verify consumer contracts
        run: verify-supported-consumer-contracts

      - name: Test security and operational semantics
        run: integration-security-reliability-tests

      - name: Publish redacted report
        run: publish-contract-evidence
```

`runs-on: isolated-test-runner` là **nhãn runner minh họa**. Các giá trị `run` cũng chỉ là tên bước giả, không phải lệnh có thể copy chạy. Mục tiêu ở đây là cho thấy **thứ tự và trách nhiệm**.

### 25.1. Những bằng chứng CI nên xuất ra

```json
{
  "contractId": "certificate-api/v1",
  "baseline": "deployed-release-1.18.0",
  "candidate": "candidate-build-1.19.0",
  "openApiValidation": "PASS",
  "schemaDiff": {
    "breaking": 2,
    "potentiallyBreaking": 1,
    "compatible": 4
  },
  "providerTests": "PASS",
  "consumerTests": "FAIL",
  "securityTests": "PASS",
  "releaseGate": "BLOCKED",
  "reason": "v1 required response field certificateId removed"
}
```

Các con số **minh họa**, không phải kết quả test thật. Nếu provider test PASS nhưng consumer test FAIL, **release gate vẫn phải chặn** theo policy.

## 26. Khi nào cho phép ngoại lệ đối với breaking change?

Có trường hợp breaking change không thể tránh:
- Sửa lỗ hổng nghiêm trọng;
- Chấm dứt behavior không an toàn;
- Đáp ứng yêu cầu tuân thủ;
- Loại bỏ phiên bản đã hoàn thành deprecation/sunset;
- Consumer đã ký migration plan và xác minh sẵn sàng.

Nhưng “tool báo breaking song code mới chạy được” **không phải lý do ngoại lệ đủ mạnh**.

Một exception record nên có:
1. Rule và diff finding cụ thể;
2. Version/operations bị ảnh hưởng;
3. Consumer inventory và mức sử dụng;
4. Phân tích security/business risk;
5. Migration/deprecation plan hoặc lý do khẩn cấp;
6. Người phê duyệt có trách nhiệm;
7. Ngày hết hạn exception;
8. Evidence từ CDC/E2E;
9. Cách giám sát/rollback;
10. Quyết định cuối với liên kết issue/change request.

### 26.1. Không whitelist cả lớp thay đổi

Nếu công cụ báo “xóa required field” nhưng team whitelist toàn bộ rule vì một lần false positive, các lần xóa field thật trong tương lai sẽ bị bỏ qua. Ngoại lệ nên **nhỏ nhất có thể**, gắn operation/property/version cụ thể và có hạn.

## 27. Test data và environment có thể làm sai kết luận

Một contract test chỉ dùng `cert_demo_1` trong tenant nhỏ có thể bỏ sót:
- Tenant lớn có nhiều resource;
- Certificate vừa được thu hồi;
- Certificate chưa phát hành và `issuedAt=null`;
- Batch có cả resource có/không có quyền;
- Pagination nhiều trang;
- Token sắp hết hạn;
- Cache stale;
- Concurrent PATCH/If-Match;
- POST retry sau timeout;
- Operation job chưa hoàn thành hoặc FAILED.

### 27.1. Bộ fixture tối thiểu theo nghiệp vụ

| Fixture | Mục đích |
| --- | --- |
| `cert_draft` | Field nullable, DRAFT behavior. |
| `cert_issued` | Có timestamp và link download. |
| `cert_revoked` | Enum/semantic mới, client fallback. |
| `cert_deleted` | 404/410 theo contract và privacy. |
| Tenant A/B tách biệt | Object/tenant permission. |
| Token expired/wrong audience | Authentication 401. |
| Token valid thiếu scope | Authorization 403. |
| Collection với nhiều trang | Cursor, filter và sort. |
| Một POST đã accepted, response mất | Idempotency/outcome reconciliation. |
| Worker job lỗi và retry | Async terminal status và error schema. |

Dữ liệu test nên là **synthetic/anonymized được phép sử dụng**; không đưa PII thật hoặc secret production vào CI.

### 27.2. Mock và environment thực trả lời hai câu hỏi khác nhau

Mock xác minh consumer có thể dùng **hợp đồng mong đợi**. Provider integration test xác minh **server thực** tạo ra hợp đồng đó. Cần cả hai khi khả thi; mock xanh mà server thật sai không đảm bảo compatibility.

## 28. Cô lập tenant và security regression phải chặn release

Một thay đổi có thể **mở rộng** tập response về schema nhưng **mở rộng sai dữ liệu được phép thấy**. Ví dụ:
- Cache key chỉ gồm `/v1/certificates?limit=20`, không phân biệt tenant;
- Endpoint v1 không gọi authorization middleware sau refactor;
- Projection mới trả field nội bộ;
- Bulk endpoint bỏ kiểm quyền từng item;
- Gateway v2 enforce scope nhưng v1 vẫn bypass;
- Header `X-Tenant-Id` được tin từ client.

### 28.1. Negative security contract

```gherkin
Given tenant A có certificate A
And tenant B có certificate B
When client A gọi GET certificate B bằng ID đã biết
Then API không trả dữ liệu tenant B
And status/error không tiết lộ thông tin trái visibility policy
And hành vi giống nhau ở mọi version vẫn được hỗ trợ
```

Nếu test phát hiện response 200 chứa dữ liệu tenant B, đó **không phải một compatibility warning có thể bỏ qua** để phát hành nhanh; phải chặn và sửa vấn đề quyền.

## 29. Thứ tự triển khai: tránh lỗi “đã release schema nhưng chưa release adapter”

Ngay cả khi v2 được thiết kế đúng, rollout có thể gãy vì các thành phần không nâng cùng lúc:
- Gateway route tới deployment cũ;
- DB schema chưa mở rộng nhưng handler mới đã đọc field;
- Worker queue còn event cũ;
- Cache giữ representation cũ;
- SDK v2 dùng token scope chưa được cấp;
- Một replica mới trả v2 trong khi phần còn lại trả v1.

### 29.1. Mô hình expand–migrate–contract

Một chu kỳ an toàn cho thay đổi storage/event:
1. **Expand:** thêm khả năng đọc cả old/new schema/fields; không bỏ field cũ ngay.
2. **Deploy compatibility logic:** adapter v1/v2, xử lý versioned messages/old rows.
3. **Migrate/backfill có kiểm soát:** đối soát dữ liệu, không phá backward behavior.
4. **Rollout consumer mới:** canary, giám sát.
5. **Contract:** loại bỏ phần cũ sau khi hết hỗ trợ và có bằng chứng không còn consumer.

Cách này không bảo đảm zero downtime cho mọi thay đổi, nhưng giảm nguy cơ client và server nâng lệch nhịp.

### 29.2. Rollback code không tự rollback dữ liệu

Nếu v2 ghi state mới mà v1 không hiểu, rollback binary về v1 có thể gây lỗi. Release plan phải nói rõ **khả năng đọc dữ liệu mới của phiên bản cũ**, forward/backward data migration và phương án xử lý các side effects đã phát sinh. Với POST thanh toán/cấp chứng chỉ, không thể đơn giản “undo” bằng deploy.

## 30. Canary và telemetry sau các cổng kiểm thử

Không phải mọi lỗi được phát hiện trước khi deploy. Rollout có kiểm soát có thể giảm phạm vi ảnh hưởng:
- Canary chỉ cho client đã opt-in v2;
- Không tự đẩy client v1 sang v2;
- Theo dõi status/errors, p95/p99, goodput, latency, validation failures;
- Theo dõi version đã **resolved** tại gateway/service, không chỉ raw path;
- Quan sát cache hit, authorization denials, rate limits;
- Theo dõi job acceptance và terminal completion riêng;
- Có ngưỡng dừng/rollback và chủ sở hữu quyết định.

### 30.1. Tránh shadow/mirror POST thật

Có thể so response GET một cách giới hạn khi bảo đảm quyền, privacy và không có side effect. Không mirror POST cấp chứng chỉ/thanh toán sang candidate chỉ để so output nếu nó có thể tạo **nghiệp vụ trùng**. Dùng synthetic data, dry-run có contract hoặc isolated test environment.

### 30.2. Một bộ guardrails minh họa

| Chỉ số | Quy tắc rollout ví dụ | Lưu ý |
| --- | --- | --- |
| Breaking contract findings | 0 không được phê duyệt | Không thay bằng tổng test pass. |
| Consumer verification | Các consumer được hỗ trợ phải pass hoặc có kế hoạch đã duyệt | Cần inventory version. |
| Unauthorized data exposure | 0 trường hợp được chấp nhận | Chặn khẩn cấp. |
| Error rate | Không tăng quá budget đã phê duyệt | Tính theo route/version. |
| p95/p99 latency | Không vượt performance budget của candidate | Cùng workload đại diện. |
| New enum/shape decode errors | Không tăng ở client cũ | Dựa vào telemetry hợp lệ. |
| Duplicate side effects | 0 trường hợp sai ý định | Kiểm POST/retry/async. |
| Job backlog/completion | Không vi phạm SLO được công bố | 202 nhanh không thay completion. |

Số ngưỡng phải do tổ chức đặt theo SLO/risk, không lấy bảng này làm **chuẩn tuyệt đối**.

## 31. Case study: phát hiện breaking change của Certificate API

**Bối cảnh:** Nền tảng học tập có ba loại consumer:
- Mobile app đã phát hành và khó nâng cấp đồng loạt;
- Partner LMS chạy batch đồng bộ cuối ngày/tháng;
- Portal web do provider kiểm soát.

API v1:
- `GET /v1/certificates/{certificateId}` trả `certificateId`, `status` thuộc DRAFT/ISSUED, `issuedAt` string hoặc null.
- `GET /v1/certificates` phân trang bằng cursor, sắp mặc định `issuedAt DESC` kèm tie-breaker ổn định.
- `POST /v1/certificate-requests` nhận `completionAttemptId` và `templateId` optional.
- `202 Accepted` trả `operationId` và status URL.
- Mỗi operation có idempotency key và scope theo tenant.
- GET detail yêu cầu scope `certificates:read` và object permission.

Đội phát triển chuẩn bị release candidate với:
1. Đổi `certificateId` → `id` trong v1.
2. Thêm trạng thái `REVOKED`.
3. `issuedAt` từ ISO string sang epoch milliseconds.
4. Bắt buộc `templateId` trong POST.
5. `GET collection` đổi default sort từ `issuedAt DESC` sang `updatedAt DESC`.
6. Bỏ `Retry-After` khỏi 429.
7. Thêm `verificationUrl` optional cho GET detail.
8. Giảm database query bằng cache response theo URL nhưng **quên tenant**.
9. Tạo job 202 bằng queue in-memory thay vì durable queue.
10. Thêm `GET /v2/certificates/{id}` hỗ trợ representation mới.

### 31.1. Phân tích bằng bảng tác động

| # | Thay đổi | Phân loại sơ bộ | Vì sao? | Bằng chứng cần |
| ---: | --- | --- | --- | --- |
| 1 | Rename `certificateId` trong v1 | **Breaking** | Client đọc required field cũ. | OpenAPI diff, SDK v1, CDC. |
| 2 | Enum thêm REVOKED | **Potentially breaking** | Consumer exhaustive switch có thể crash. | SDK decode và semantic cases. |
| 3 | Timestamp đổi sang number | **Breaking** | Type và ý nghĩa thời gian khác. | Diff, data parsing/business tests. |
| 4 | Request `templateId` required | **Breaking** | Payload cũ hợp lệ nay lỗi. | Replay POST cũ, provider tests. |
| 5 | Default sort đổi | **Potentially breaking** | Cursor/consumer consistency có thể sai. | E2E multi-page tests. |
| 6 | Bỏ `Retry-After` | **Potentially breaking** | Client có thể dựa vào hướng backoff. | Error contract/consumer retry tests. |
| 7 | Thêm optional output field | **Conditionally compatible** | Client tolerant có thể bỏ qua; strict parser có thể lỗi. | CDC/SDK tests. |
| 8 | Cache không phân biệt tenant | **Security regression: BLOCK** | Rò dữ liệu xuyên tenant. | E2E cache isolation test. |
| 9 | Queue không durable | **Reliability regression: BLOCK** | Accepted jobs có thể biến mất khi restart. | Restart/recovery tests. |
| 10 | Thêm v2 riêng | **Thường compatible cho v1** | Miễn là v1 không đổi và v2 opt-in. | Contract v1+v2, routing, auth, telemetry. |

Không dùng một số điểm tổng hợp để “bù” lỗi rò dữ liệu bằng các thay đổi tương thích khác.

### 31.2. Những gì OpenAPI diff có thể tìm

- Mục 1, 3, 4 nếu spec được cập nhật chính xác.
- Mục 2 và 7 có thể được đánh dấu theo tool policy.
- Mục 6 có thể tìm thấy nếu `Retry-After` được khai báo trong OpenAPI.
- Mục 10 là path mới, thường không breaking.

Nhưng các mục **5, 8 và 9** có thể không bị phát hiện nếu chỉ có schema mà không có tests về sort, authorization/cache và durability.

### 31.3. Quyết định release

Không nên phát hành candidate như một thay đổi âm thầm trong v1:
- Giữ `certificateId` và timestamp representation cũ trong v1.
- Xử lý trạng thái REVOKED của v1 theo behavior đã công bố hoặc đưa vào version mới nếu không biểu diễn an toàn.
- Không bắt buộc `templateId` cho request v1 đã hợp lệ.
- Giữ default sort v1 hoặc hỗ trợ explicit sort cùng migration.
- Bảo toàn 429/error contract và retry guidance.
- Sửa cache key/partition cùng authorization.
- Chỉ trả 202 khi job được tiếp nhận bền vững theo contract.
- Công bố v2 cho thay đổi thực sự breaking, có SDK và migration docs.
- Chạy lại toàn bộ checks trước canary v2.

## 32. Bài thực hành: thiết kế cổng ngăn breaking change

**Yêu cầu:** Bạn là reviewer của đội API. Một PR cập nhật OpenAPI và serializer cho chứng chỉ; pipeline đã chạy unit tests xanh. Hãy lập **bằng chứng đủ để quyết định phát hành**, không chỉ đưa ra cảm giác “có vẻ ổn”.

### 32.1. Nhiệm vụ

1. Chọn **deployed baseline** thay vì lấy file ngẫu nhiên trên main; ghi version/hash.
2. Liệt kê các consumer còn được hỗ trợ, SDK version và luồng nghiệp vụ họ dùng.
3. Dựng ma trận endpoint/method/schema/status/auth theo v1.
4. Chạy hoặc mô phỏng static diff cho **10 thay đổi** ở case study.
5. Đánh dấu **compatible / potentially breaking / breaking / unknown**; giải thích.
6. Xác định ba thay đổi có **business semantics** mà schema diff không phát hiện chắc chắn.
7. Viết provider contract test cho GET v1 khi certificate ISSUED, DRAFT và REVOKED.
8. Viết CDC cho một SDK cũ yêu cầu `certificateId` và timestamp ISO string.
9. Viết kiểm thử POST khi bỏ `templateId` theo v1 contract.
10. Viết kiểm thử yêu cầu GET collection hai trang với sort ổn định.
11. Xây fixture tenant A/B và kiểm cache hit không trả nhầm dữ liệu.
12. Kiểm job POST `202` vẫn tồn tại khi worker/process restart.
13. Kiểm POST retry cùng idempotency key không tạo tác vụ trùng.
14. Chứng minh 429 vẫn có error semantics và retry guidance cũ khi đã công bố.
15. Lập OpenAPI docs cho v2, mô tả breaking changes rõ theo field.
16. Đặt CI release gate và policy ngoại lệ có owner, expiry.
17. Thiết kế canary v2 cho consumer opt-in, tiêu chí dừng và rollback.
18. Chuẩn bị migration notes cho mobile/partner batch, không quên client dùng hiếm.
19. Nêu giới hạn của bộ test: consumer nào chưa đăng ký, feature flag nào chưa được phủ.
20. Kết luận **GO / NO-GO** dựa trên bằng chứng.

### 32.2. Một lời giải định hướng

- **NO-GO** cho candidate hiện tại vì xóa field v1, đổi timestamp v1, siết required POST, cache leak tenant và mất durability.
- Có thể **GO** cho bước phát triển v2 riêng sau khi v1 được giữ nguyên, các security/reliability regressions được sửa và checks pass.
- Dùng OpenAPI diff để phát hiện field/type/required; CDC/SDK tests cho enum và strict deserializer; E2E cho sort/cursor/tenant/cache/queue.
- Gắn release gate với *đúng baseline*, không cho đổi baseline để né findings.
- Một security issue như cross-tenant cache leak **không được exception** chỉ vì “v2 mới chưa có nhiều người dùng”.

### 32.3. Ví dụ phiếu quyết định

```yaml
release_decision:
  service: INTEGRATION_API_FUNDAMENTALS
  contract: certificate-api/v1
  baseline: pinned-deployed-v1
  candidate: example-candidate-release
  decision: NO_GO
  blockers:
    - removed_required_response_field
    - changed_response_timestamp_type
    - newly_required_request_field
    - cross_tenant_cache_exposure
    - non_durable_accepted_jobs
  required_actions:
    - preserve_v1_contract
    - publish_v2_contract_with_migration_guide
    - fix_authorization_aware_cache
    - restore_durable_job_acceptance
    - rerun_provider_consumer_and_e2e_tests
  waiver:
    approved: false
  notes:
    - All values are illustrative.
```

## 33. Tiêu chí chấp nhận Given–When–Then

### AC-01 — Baseline lấy từ contract đã phát hành

```gherkin
Given provider đang hỗ trợ certificate-api v1 tại production
When PR thay đổi một operation thuộc v1
Then compatibility diff so với baseline v1 đã phát hành và được pin
And không chỉ so với nhánh main chưa triển khai
```

### AC-02 — Không âm thầm xóa required response field

```gherkin
Given GET v1 đã công bố response bắt buộc có certificateId
When candidate bỏ certificateId và chỉ trả id
Then static diff hoặc contract test phát hiện breaking change
And release gate không đánh dấu candidate tương thích với v1
```

### AC-03 — Thêm request field bắt buộc bị nhận diện

```gherkin
Given POST v1 cho phép thiếu templateId
When candidate yêu cầu templateId
Then replay payload v1 hợp lệ phải phát hiện regression
And candidate bị chặn hoặc chuyển sang contract/version mới
```

### AC-04 — Thêm enum response được kiểm với client cũ

```gherkin
Given SDK v1 chỉ xử lý DRAFT và ISSUED
When server có thể trả REVOKED
Then consumer compatibility test đánh giá nhánh unknown enum
And không mặc nhiên coi mở rộng enum output luôn an toàn
```

### AC-05 — Nullability response không bị nới âm thầm

```gherkin
Given v1 cam kết field status không bao giờ null
When candidate có đường trả status null
Then schema/provider contract test phát hiện response ngoài cam kết
And không phát hành thành công chỉ vì JSON vẫn parse được
```

### AC-06 — Đổi kiểu timestamp được chặn

```gherkin
Given consumer v1 parse issuedAt như ISO 8601 string hoặc null
When candidate trả epoch integer trên cùng route
Then test phát hiện không tương thích type và semantics
And provider giữ format v1 hoặc cung cấp migration rõ
```

### AC-07 — Giữ ngữ nghĩa tiền/đơn vị

```gherkin
Given API trả amount bằng đơn vị được công bố
When code mới thay đơn vị nhưng giữ kiểu number
Then business-contract test xác minh đơn vị/rounding theo baseline
And không chỉ dựa vào schema diff
```

### AC-08 — Không coi status 202 là terminal success

```gherkin
Given v1 POST trước đây trả 201 khi đã cấp chứng chỉ
When candidate thay bằng 202 Accepted
Then behavior compatibility test đánh dấu thay đổi trong completion semantics
And client cũ không được buộc hiểu 202 như 201 không có migration
```

### AC-09 — Mã lỗi giữ retry guidance

```gherkin
Given consumer dựa vào 429 và Retry-After theo contract
When candidate thay đổi rate-limit error response
Then tests kiểm status, problem code và retry guidance được hỗ trợ
And không đánh dấu thành công chỉ vì response là 4xx
```

### AC-10 — Content negotiation không phá client

```gherkin
Given client v1 gửi Accept application/json
When candidate đổi response sang media type chỉ hỗ trợ v2
Then kiểm thử phát hiện 406 hoặc response format không mong đợi
And yêu cầu versioning/migration khi cần
```

### AC-11 — Không xóa field tùy tiện khỏi error contract

```gherkin
Given SDK cũ đọc code và requestId trong problem response
When candidate đổi error schema
Then provider/consumer tests vẫn xác minh các extension đã cam kết
And không làm mất khả năng hỗ trợ lỗi âm thầm
```

### AC-12 — Thứ tự collection không đổi ngoài policy

```gherkin
Given v1 công bố sort issuedAt DESC với tie-breaker ổn định
When candidate thay default sort
Then pagination test phát hiện thay đổi order hoặc duplicate/missing items
And yêu cầu contract decision trước release
```

### AC-13 — Cursor vẫn giữ filter/tenant context

```gherkin
Given client v1 đang đọc nhiều trang dưới tenant A
When candidate đổi mã hóa hoặc phạm vi cursor
Then end-to-end test xác minh pagination continuity
And cursor không truy cập được tài nguyên ngoài tenant A
```

### AC-14 — Authentication vẫn đúng luồng

```gherkin
Given client được hỗ trợ có token đúng issuer/audience/scope
When candidate thay xác thực hoặc validation
Then provider test xác nhận các yêu cầu hợp lệ còn hoạt động theo policy
And không bỏ credential validation để đạt tương thích
```

### AC-15 — Authorization không bị bypass qua version cũ

```gherkin
Given caller tenant A không có quyền xem certificate tenant B
When caller thử GET qua v1 và v2
Then mọi version được hỗ trợ đều từ chối hoặc ẩn resource theo policy
And không có version adapter nào trả dữ liệu ngoài quyền
```

### AC-16 — Cache phân biệt identity/tenant

```gherkin
Given cache đã chứa response của tenant A
When tenant B GET cùng path/query
Then API không trả body tenant A
And policy cache/invalidation phù hợp quyền và độ mới
```

### AC-17 — Provider tests dùng runtime thực

```gherkin
Given candidate OpenAPI và mock đều hợp lệ
When provider contract test gọi runtime candidate trong môi trường cô lập
Then response thực được xác minh về status, headers và schema
And kết quả mock pass không thay thế runtime verification
```

### AC-18 — Consumer-driven contract của SDK cũ

```gherkin
Given consumer đã công bố expectation cho certificateId và issuedAt
When provider candidate được build
Then CDC verification chạy trước release
And kết quả consumer failure được phản ánh trong release gate
```

### AC-19 — Không bỏ qua consumer chưa chạy thường xuyên

```gherkin
Given một đối tác chỉ dùng API vào cuối tháng
When đội sản phẩm dự định sunset v1
Then inventory và thời gian quan sát xét chu kỳ batch hiếm
And không lấy RPS v1 bằng 0 trong một ngày làm chứng cứ duy nhất
```

### AC-20 — 202 phải đi kèm durable admission

```gherkin
Given POST trả 202 với operationId
When worker hoặc process restart ngay sau response
Then job vẫn có thể được recovery/đối soát theo contract
And không mất tác vụ đã accepted trong queue volatile
```

### AC-21 — Retry không nhân đôi nghiệp vụ

```gherkin
Given POST với idempotency key K đã tạo operation O
And response bị mất
When client retry cùng ý định trong scope và TTL được hỗ trợ
Then provider trả hoặc liên kết đúng kết quả theo idempotency contract
And không tạo thêm chứng chỉ ngoài ý định
```

### AC-22 — Webhook event vẫn tương thích

```gherkin
Given consumer đang nhận certificate.issued có eventId
When provider thay đổi event type hoặc payload
Then webhook contract test kiểm tương thích và dedup assumptions
And không triển khai event breaking chỉ vì REST GET vẫn pass
```

### AC-23 — CI gate không bỏ unknown findings

```gherkin
Given static diff báo unknown hoặc potentially breaking
When PR được kiểm tra
Then reviewer đánh giá tác động và consumer evidence
And không tự động coi unknown là compatible
```

### AC-24 — Ngoại lệ có phạm vi và thời hạn

```gherkin
Given release cần ngoại lệ đối với một breaking change
When owner xin phê duyệt
Then exception chỉ ra version, operation, consumer impact, owner và expiry
And không blanket-disable toàn bộ rule class trong tương lai
```

### AC-25 — Cổng phát hành kiểm cả quyền và hiệu năng

```gherkin
Given provider tests pass nhưng security E2E phát hiện cross-tenant leak
When pipeline đánh giá release
Then kết quả release là BLOCKED
And không cho latency hoặc schema pass bù trừ lỗi an toàn
```

### AC-26 — Rollback phải tính cả dữ liệu mới

```gherkin
Given candidate ghi một business state mới mà code cũ chưa hiểu
When đội phát hành chuẩn bị rollback
Then kế hoạch kiểm khả năng đọc old/new state và dữ liệu đã commit
And không giả định rollback binary là rollback nghiệp vụ
```

### AC-27 — Canary v2 không ép client v1 đổi contract

```gherkin
Given v2 được canary cho nhóm consumer đã opt-in
When gateway chuyển một phần traffic v2
Then request v1 vẫn nhận đúng contract v1
And version resolution được ghi trong telemetry
```

### AC-28 — Báo cáo có bằng chứng tái lập

```gherkin
Given một release candidate đã chạy compatibility checks
When reviewer đọc kết quả
Then có pinned baseline, candidate build, diff tool/rules, tests và findings
And quyết định GO/NO_GO có owner và giới hạn đã biết
```

## 34. Những hiểu lầm thường gặp

| Hiểu lầm | Vì sao sai | Cách sửa |
| --- | --- | --- |
| “Unit test xanh nghĩa API không breaking.” | Unit test chỉ kiểm logic được viết. | Schema diff + CDC + E2E + business assertions. |
| “OpenAPI lint pass nghĩa tương thích.” | Lint kiểm spec hợp lệ, không so baseline. | Pin deployed baseline rồi diff. |
| “So với main là đủ.” | Main có thể không phải production. | So với contract đã phát hành. |
| “Một tool diff sẽ tìm mọi breaking change.” | Không hiểu ngữ nghĩa và runtime. | Review semantics và consumer tests. |
| “Thêm response field luôn không breaking.” | Strict parser có thể fail. | Kiểm policy unknown-field và SDK. |
| “Thêm enum response luôn an toàn.” | Exhaustive switch có thể crash. | CDC và fallback nếu hợp đồng cho phép. |
| “Thêm required response field là breaking.” | Thường tăng bảo đảm, nếu semantics không đổi. | Đánh giá theo chiều provider/consumer. |
| “Thêm required request field là bình thường.” | Payload cũ thành không hợp lệ. | Giữ optional hoặc version mới. |
| “Nullable không quan trọng.” | Consumer không xử lý null. | Test absent/null/empty riêng. |
| “Cùng JSON type nghĩa cùng nghiệp vụ.” | Unit/timezone/default có thể thay. | Semantic contract tests. |
| “Chỉ cần test HTTP 200.” | Lỗi/retry/auth cũng là contract. | Kiểm 401/403/404/409/412/429/5xx. |
| “202 là 201 nhưng nhanh hơn.” | Accepted khác completed. | Test lifecycle terminal state. |
| “ETag là API version.” | ETag là validator của representation. | Tách API version với concurrency. |
| “Đổi default sort không ảnh hưởng.” | Pagination/consumer có thể trùng hoặc sót. | Kiểm order, cursor, boundary. |
| “Tăng timeout sẽ sửa breaking latency.” | Che overload và tăng tài nguyên. | Đo bottleneck và giữ SLO. |
| “Provider contract pass là mọi client đều pass.” | Không biết expectation mọi client. | CDC và inventory consumer. |
| “CDC pass là an toàn tuyệt đối.” | Thiếu consumer không đăng ký và traffic hiếm. | Telemetry, SDK tests và migration. |
| “Cache nhanh hơn nghĩa thay đổi tốt.” | Có thể stale/leak tenant. | Security/correctness gates. |
| “Giữ v1 code là đủ bảo đảm v1.” | Gateway/DB/cache/shared service cũng đổi. | E2E theo version cũ. |
| “Rollback code trả dữ liệu về cũ.” | Side effects/storage đã đổi. | Expand-contract và data rollback plan. |
| “Có thể mirror POST để so v1/v2.” | Side effect trùng. | Dùng isolated/dry-run test. |
| “Đổi scope mới là việc nội bộ.” | Client đang có grants cũ có thể 403. | Security-aware migration. |
| “V1 còn lỗ hổng phải giữ để tương thích.” | Trái security/privacy. | Ưu tiên sửa và có phương án chuyển đổi. |
| “Sunset chỉ cần RPS v1 hôm nay bằng 0.” | Batch/offline client chưa gọi. | Kiểm vòng đời consumer đủ dài. |
| “Chỉ sửa text docs không cần test.” | Docs/schema/runtime có thể drift. | Contract examples + validation và review. |
| “Chỉ cần 1 cờ bỏ qua tất cả breaking.” | Vô hiệu hóa governance. | Scoped/expiring exceptions. |
| “Thêm v2 là tự không breaking.” | V1 có thể bị ảnh hưởng qua shared service. | Kiểm toàn bộ supported versions. |

## 35. Checklist đánh giá trước khi phát hành

- [ ] Có **deployed baseline** đúng version và đã pin hash/release.
- [ ] Có candidate spec OpenAPI đúng với code sẽ phát hành.
- [ ] Đã validate OpenAPI/YAML/JSON và resolve `$ref`.
- [ ] Có công cụ diff với phiên bản và rule set được ghi lại.
- [ ] Diff kiểm route/method/path/query/header, required, type, nullability, enums, constraints.
- [ ] Đã đánh giá thay đổi `Content-Type`/`Accept`/media type.
- [ ] Đã kiểm các status 2xx/4xx/5xx, error code, problem body, `Retry-After`.
- [ ] Đã kiểm `Location`/`ETag`/`If-Match`/cache headers/`Vary`.
- [ ] Đã rà soát default, sort, filter, pagination và cursor continuity.
- [ ] Đã rà soát unit, currency, timezone, precision và semantics không thể suy từ schema.
- [ ] Đã đánh giá authn, token audience/issuer/scope, tenant/object authorization.
- [ ] Mọi version đang hỗ trợ đều giữ nguyên giới hạn quyền và chính sách riêng tư.
- [ ] Có test cache key/partition, không leak tenant hoặc representation sai version.
- [ ] Có provider contract tests chạy trên runtime candidate chứ không chỉ mock.
- [ ] Có consumer-driven contracts cho các consumer quan trọng.
- [ ] Có SDK compatibility tests với phiên bản đã phát hành còn được hỗ trợ.
- [ ] Có replay những request cũ hợp lệ, gồm empty/null/default boundary.
- [ ] Có negative tests cho invalid input, wrong token, wrong tenant và missing scope.
- [ ] Có test status/response hợp lệ và lỗi đúng schema.
- [ ] Có test POST retry, idempotency, timeout và no duplicate side effects.
- [ ] Có test 202 accepted → operation exists → terminal result.
- [ ] Có test webhook/event schema, signature, duplicate delivery và version nếu API có webhook.
- [ ] Có test resource state chuyển đổi, read-after-write và concurrency/ETag theo contract.
- [ ] Có fixtures dữ liệu synthetic đại diện: DRAFT/ISSUED/REVOKED, tenant A/B, collection nhiều trang.
- [ ] Có compatibility adapter hoặc version mới khi cần breaking migration.
- [ ] Có migration guide/changelog với tác động từng field/operation, ví dụ trước/sau.
- [ ] Có danh sách consumer owner, SDK range và batch/offline clients.
- [ ] Không dựa duy nhất vào traffic gần đây để quyết định sunset.
- [ ] CI có release gate rõ: breaking chưa xử lý/unknown chưa xác minh không được coi PASS.
- [ ] Ngoại lệ nếu có được phê duyệt theo phạm vi, có owner/expiry/risk.
- [ ] Security/privacy violations không được đánh đổi lấy compatibility hoặc performance.
- [ ] Có kế hoạch expand–migrate–contract cho data schema/event migration.
- [ ] Có canary/rollback plan tính cả side effects và dữ liệu mới.
- [ ] Có telemetry theo API version, route, HTTP status, goodput, latency, auth errors và job completion.
- [ ] Đã kiểm khả năng tái lập: spec baseline/candidate, test data, config, tool version, kết quả.
- [ ] Có tiêu chí GO/NO-GO, owner và sự kiện cần chặn phát hành.
- [ ] Content QA/refactor chuyên môn sẽ thực hiện ở bước kiểm tra tiếp theo của quy trình, không tự xem WRITE thành chứng nhận academic QA.

**Ghi nhớ:** **phát hiện thay đổi gây mất tương thích trước khi phát hành** không thể chỉ dựa vào một phép so JSON hoặc OpenAPI. Cần chọn **baseline đã phát hành**, kiểm **hai chiều request/response**, xác minh **ngữ nghĩa HTTP và nghiệp vụ**, chạy **provider tests + consumer contracts + SDK/E2E**, kiểm bảo mật, cache, retry, async và dữ liệu, rồi đặt **cổng phát hành có chủ sở hữu**. Thay đổi thực sự breaking phải được giữ ngoài contract cũ, chuyển sang version/migration có kiểm soát hoặc có ngoại lệ được đánh giá trách nhiệm. Một release đáng tin phải **không phá consumer đang được hỗ trợ**, không lộ dữ liệu, không tạo side effect trùng và còn khả năng quan sát, phục hồi, tương thích khi hệ thống tiếp tục tiến hóa.


