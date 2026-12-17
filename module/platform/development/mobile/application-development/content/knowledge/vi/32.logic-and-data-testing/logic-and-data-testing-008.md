# Contract test cho API client và ánh xạ dữ liệu

Một ứng dụng Android hiển thị ghi chú từ API mà không lỗi trong tuần đầu, nhưng sau khi backend thêm trường `privacyLevel` hoặc đổi `updated_at` từ chuỗi ISO 8601 sang số epoch, bản cũ trên điện thoại đột ngột crash hoặc phân loại sai ghi chú. Hai bên vẫn có thể có “100% unit tests pass” vì mobile dùng mock tự viết và backend dùng unit test với dữ liệu khác. Đây là **lỗ hổng hợp đồng (contract gap)**: client và provider không cùng kiểm những giả định ở ranh giới giao tiếp.

Bài học **Contract test cho API client và ánh xạ dữ liệu** thuộc chương **Kiểm thử logic và dữ liệu** của dịch vụ **MOBILE_APPLICATION_DEVELOPMENT**: thiết kế, kiểm thử, phát hành ứng dụng di động Android/iOS bằng SDK gốc, xét vòng đời, quyền truy cập, offline storage, tác vụ nền và ranh giới đa nền tảng. Chủ đề tập trung vào hợp đồng giao thức HTTP/JSON, giải mã DTO, chuyển DTO thành domain model, và chứng minh backend vẫn cung cấp những gì các phiên bản app đã phát hành cần. Không có ghi chú bổ sung từ `SPECIAL_NOTE`.

Tình huống xuyên suốt là ứng dụng **FieldNotes** giả định: tài khoản `test-A` tải sổ tay `F-204` có ghi chú `NOTE-204`, lưu local và đồng bộ một thay đổi lên backend. Các mã, giá trị dữ liệu, thời gian và API paths bên dưới là **fixtures học tập tổng hợp**, không phải API đã được triển khai, dữ liệu người thật hoặc `PRACTICE_CONTEXT` được giao.

> **Nguyên tắc:** Contract test không phải “mock luôn trả đúng dữ liệu mà client mong”. Contract test phải kiểm **hai chiều của lời hứa**: client thực sự gửi/đọc đúng hợp đồng; provider thực sự đáp ứng những tương tác client đang phụ thuộc. Ánh xạ dữ liệu phải có quy tắc riêng cho trường thiếu, `null`, giá trị mới, ngày giờ, ID, phiên bản và lỗi.

## 1. Mục tiêu học tập

Sau bài, người học có thể:

1. Phân biệt unit test mapper, HTTP client contract/integration test, consumer-driven contract và provider verification.
2. Viết hợp đồng cho method, path, query, headers, authentication, status, content type, body, pagination và error response.
3. Chuyển từ JSON wire format qua **DTO → validated domain object → local entity/UI**, không cho DTO lan toàn bộ ứng dụng.
4. Nêu rõ quy tắc cho missing field, explicit `null`, empty string/list, wrong type, unknown key và unknown enum.
5. Xử lý các miền dữ liệu dễ sai như opaque ID, ISO 8601 timestamp/timezone, số tiền minor units, revision và nullable locations.
6. Viết Kotlin tests với `kotlinx.serialization`, test mapper, MockWebServer/OkHttp và assert outbound HTTP request.
7. Viết Swift `Codable`/`JSONDecoder` mapping tests, `URLSession` test bằng `URLProtocol` và XCTest.
8. Hiểu vì sao MockWebServer hay mock `URLProtocol` **không tự chứng minh backend thật**.
9. Dùng OpenAPI/JSON Schema hoặc Pact consumer contracts kết hợp **provider verification** trong CI để ngăn breaking changes.
10. Thiết kế fixtures positive, negative, schema evolution, pagination, 204/304, 401/403/409/429/500, malformed/partial bodies và offline/network errors.
11. Không retry bừa 4xx, không hiển thị sai nội dung account khác, không biến lỗi parse thành danh sách rỗng hợp lệ.
12. Kiểm hợp đồng khi Android/iOS được cập nhật lệch phiên bản và backend thay đổi trong thời gian app cũ còn được sử dụng.
13. Tách logical domain contract chung khỏi SDK-specific adapter và xét client chạy offline/bị kill giữa request.
14. Thiết kế test matrix, acceptance criteria, CI gates và runbook khi contract bị vỡ.
15. Áp dụng bài tập FieldNotes tự đối chiếu bằng fixtures và kết quả kỳ vọng cụ thể.

## 2. “Contract” ở đây là gì, và không phải gì?

Hợp đồng là tập **giả định có thể kiểm thử** giữa bên tiêu thụ (consumer — app Android/iOS) và bên cung cấp (provider — API backend). Nó rộng hơn hình dạng JSON.

| Khía cạnh | Client phụ thuộc vào | Ví dụ |
| --- | --- | --- |
| HTTP method/path | Đúng thao tác và đường dẫn | `GET /v1/notebooks/F-204/notes` |
| Query/cursor | Cách lọc và phân trang | `?limit=20&cursor=...` |
| Headers | Auth, Accept, Content-Type, cache | `Authorization: Bearer ...` |
| Status | Phân biệt success/errors/no content | `200`, `204`, `304`, `401`, `409` |
| Response body | Field names/types/required/nullability | `items` array, `nextCursor` nullable |
| Semantic meaning | Không chỉ type đúng | `updatedAt` UTC; `revision` tăng khi server commit |
| Errors | Stable machine-readable code/retry | `AUTH_EXPIRED`, `REVISION_CONFLICT` |
| Compatibility | Client cũ xử lý thêm field/enum | `privacyLevel` mới không crash |
| Security | Quyền truy cập theo account/tenant | Account B không đọc F-204 của A |
| Reliability | Timeout, cache, idempotency | POST retry không tạo hai note |
| Resource constraints | Response quá lớn/decompression | Không OOM khi items bất thường |

### 2.1. Contract test không thay thế tất cả tests

| Loại test | Câu hỏi nó trả lời | Không tự chứng minh |
| --- | --- | --- |
| **Mapper unit** | JSON fixture/DTO → domain đúng? | HTTP request đúng, provider thật |
| **Client HTTP test** | Client đã phát đúng method/path/header/body và parse response? | Backend thật có trả như mock |
| **Schema validation** | Response có tuân JSON Schema/OpenAPI declared? | Ý nghĩa nghiệp vụ và client thực sự dùng gì |
| **Consumer-driven contract** | Consumer phụ thuộc những interactions/fields nào? | Provider tương thích nếu chưa verify |
| **Provider verification** | Provider hiện tại đáp ứng consumer contracts không? | End-to-end deployment/auth/network/hardware |
| **E2E staging** | App và server thật phối hợp như mong đợi? | Mọi lỗi/phiên bản/offline case có thể tái lập |
| **Security tests** | Access controls, token scope, data isolation đúng? | Toàn bộ schema compatibility nếu không test riêng |

Viết hàng chục mock responses mà backend không bao giờ tạo ra là **unit/integration test với fake**, hữu ích nhưng không thể gọi đó là bằng chứng contract hai phía đã đúng.

### 2.2. Một hợp đồng có hai hướng

- **Request contract:** mobile phải gửi gì? Headers, URL encoding, body, nullable semantics, operation ID, revision precondition, auth.
- **Response contract:** backend cam kết trả gì? Status, media type, JSON fields, types, errors, pagination/cursor, timestamps, semantic invariants.

Nếu chỉ kiểm response JSON, app có thể đang gửi sai `If-Match`, bỏ `Authorization` hoặc escape query sai mà test vẫn xanh.

## 3. Bốn ranh giới dữ liệu trong ứng dụng di động

~~~mermaid
flowchart LR
    NET["HTTP wire / JSON"] --> DTO["Transport DTO"]
    DTO --> MAP["Validated mapper"]
    MAP --> DOM["Domain model"]
    DOM --> DB["Local database entity"]
    DB --> UI["ViewModel / UI state"]
    APP["User mutation"] --> CMD["Domain command + operationId"]
    CMD --> REQ["Request DTO"]
    REQ --> NET
~~~

**Không phải mỗi ranh giới đều là JSON serialization.** HTTP adapter xác nhận status/content type; decoder biến bytes thành DTO; mapper kiểm quy tắc và chuyển type; repository quyết định lưu/merge; UI trình bày mà không tự “sửa” dữ liệu sai.

### 3.1. DTO khác domain model như thế nào?

Một DTO có thể có:

~~~text
NoteDto:
  id: String
  notebook_id: String
  updated_at: String
  revision: Int64
  sync_state: String
  body: String
  location: optional object?
~~~

Domain model mong:

~~~text
Note:
  id: NoteId opaque
  notebookId: NotebookId opaque
  lastModifiedAt: Instant / Date
  serverRevision: PositiveLong
  syncState: Known or explicit Unknown
  body: NonBlankText? (if product contract requires)
  location: Optional<ValidatedGeoPoint>
~~~

DTO phản ánh **wire representation**, domain phản ánh **nghĩa và bất biến**. Dùng tên field/giá trị giả chỉ nhằm diễn giải: nếu product cho body rỗng, domain không được tự cấm; nếu API ghi timezone UTC nhưng gửi không offset, mapper phải reject/report chứ không đoán.

### 3.2. Cần test ít nhất ba transformation

1. **Decode:** JSON bytes → DTO, đúng kiểu/field.
2. **Map:** DTO → domain, đúng timestamps, enums, IDs, invariants.
3. **Encode request:** domain command → JSON request, đúng omission/null/revision/operation ID.

Có thể thêm domain → local entity và đọc lại sau process death, đặc biệt với offline-first: một client parse đúng nhưng mapper bỏ `revision` có thể sync lại sai sau app restart.

## 4. FieldNotes contract mẫu: GET danh sách ghi chú

Một request giả định:

~~~http
GET /v1/notebooks/F-204/notes?limit=20 HTTP/1.1
Host: api.fieldnotes.example
Accept: application/json
Authorization: Bearer TEST_ONLY_TOKEN
~~~

Response thành công:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json; charset=utf-8
ETag: "notes-F-204-r17"

{
  "items": [
    {
      "id": "NOTE-204",
      "notebook_id": "F-204",
      "body": "Kiểm tra khu vực A",
      "updated_at": "2026-12-15T09:30:00Z",
      "revision": 17,
      "sync_state": "SYNCED",
      "location": null
    }
  ],
  "next_cursor": null,
  "snapshot_revision": 17
}
~~~

**Chỉ là wire fixture có giá trị hợp lệ theo API giả định.** URL `api.fieldnotes.example` và `TEST_ONLY_TOKEN` là placeholders, không phải endpoint/credential thật. App không được log token thực; các test sử dụng synthetic accounts.

### 4.1. Hợp đồng dữ liệu được ghi lại thế nào?

| Đường JSON | Kiểu | Presence/nullability | Quy tắc domain |
| --- | --- | --- | --- |
| `items` | array | Required, non-null | Có thể rỗng hợp lệ khi server thực sự trả `[]` |
| `items[].id` | string | Required, non-null | Opaque; không trim leading zero nếu ID cho phép |
| `items[].notebook_id` | string | Required, non-null | Phải khớp notebook được yêu cầu |
| `items[].body` | string | Required, non-null | Có thể empty nếu business cho phép |
| `items[].updated_at` | RFC 3339-like string | Required, non-null | Parse UTC/offset thành instant |
| `items[].revision` | positive integer | Required, non-null | Server revision >= 1 trong ví dụ |
| `items[].sync_state` | string enum | Required, non-null | `SYNCED`/`PENDING`/unknown policy |
| `items[].location` | object/null | Optional; null được phép | `null` = không có tọa độ |
| `next_cursor` | string/null | Required; null được phép | `null` nghĩa hết trang |
| `snapshot_revision` | integer | Required, non-null | Snapshot version >= 0 |

**Lưu ý:** Trong chính API ví dụ này, `next_cursor` được định nghĩa **required but nullable**. Đừng dùng một DTO với default null để ngầm cho phép field biến mất mà không hề báo provider đã vi phạm contract. Nếu backend team chủ đích hỗ trợ omission, hãy thay contract và tests có chủ đích.

### 4.2. Câu chuyện lỗi

Backend đổi `updated_at` thành `updatedAt` nhưng mobile release cũ vẫn mong snake_case. Unit tests mobile dùng hardcoded fixture cũ vẫn pass; provider unit tests chỉ kiểm response theo DTO mới cũng pass. **Provider verification** với consumer contract cũ sẽ fail trước khi deploy — nếu pipeline kết nối đúng cả hai phía.

### 4.3. Các invariants ngoài schema

- `items[].notebook_id` không thể là notebook khác `F-204` trong response của request này.
- `revision` và `snapshot_revision` là revision đồng bộ, không phải counter tùy ý.
- Không trả ghi chú thuộc tài khoản khác trong danh sách; kiểm ở backend authorization tests, không chỉ schema.
- Thứ tự trả nếu product dựa vào sort phải được định nghĩa (ví dụ updatedAt desc + tie-breaker id).
- `next_cursor` phải là cursor opaque, không cho client suy ID hoặc tự build page index nếu contract không nói.
- Không tự coi 200 + empty string là `items=[]`; đó là malformed response.

## 5. Contract request ghi chú: mutation và concurrency

Khi user sửa NOTE-204 offline, client có thể tạo một operation ID bền qua retry; ví dụ backend hỗ trợ:

~~~http
PATCH /v1/notes/NOTE-204 HTTP/1.1
Authorization: Bearer TEST_ONLY_TOKEN
Content-Type: application/json
Accept: application/json
If-Match: "17"
Idempotency-Key: op-edit-204

{
  "body": "Kiểm tra khu vực A, bổ sung ảnh"
}
~~~

Response giả định:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "id": "NOTE-204",
  "notebook_id": "F-204",
  "body": "Kiểm tra khu vực A, bổ sung ảnh",
  "updated_at": "2026-12-15T09:31:00Z",
  "revision": 18,
  "sync_state": "SYNCED",
  "location": null
}
~~~

Đây là **thiết kế API tùy sản phẩm**, không phải `If-Match: "17"` hay `Idempotency-Key` được mọi server mặc định hỗ trợ. `If-Match` theo HTTP mang ngữ nghĩa **entity-tag precondition**; `"17"` ở đây là opaque ETag giả định của một resource. Nếu server phát ETag khác (hash/`W/`), client phải gửi **ETag nhận được**, không tự dựng `"17"` từ domain revision. Cần định nghĩa rõ response header ETag và cách map với serverRevision.

### 5.1. Những request contracts cần kiểm

| Điều cần assert | Tại sao |
| --- | --- |
| Method đúng `PATCH` | Tránh tạo note mới hoặc ghi đè toàn bộ bằng `PUT` sai |
| Path encode note ID đúng | Opaque ID có ký tự đặc biệt |
| Auth của đúng account | Không upload A dưới session B |
| `Content-Type`/`Accept` | Không nhận HTML error page như JSON success |
| `If-Match` đúng ETag đã lưu | Optimistic concurrency |
| `Idempotency-Key` ổn định qua retry | Lost ACK không tạo operation thứ hai |
| JSON chỉ chứa fields user đổi | PATCH omission semantics |
| Null khác missing | Xóa location khác giữ location |
| Response revision mới được persist | Tránh sync conflict sau process death |

### 5.2. Missing vs explicit null trong mutation

~~~json
{"body":"Nội dung mới"}
~~~

Nghĩa theo **contract giả định**: chỉ đổi `body`, giữ `location`.

~~~json
{"location":null}
~~~

Nghĩa theo contract giả định: **xóa location** (người dùng chủ động yêu cầu). Nhưng với RFC 7396 JSON Merge Patch hoặc JSON Patch RFC 6902, cách biểu diễn và Content-Type khác nhau; ở đây chỉ là quy tắc PATCH JSON riêng của FieldNotes. **Không tự áp missing/null semantics của GET vào PATCH** mà không có thỏa thuận.

## 6. Phiên bản hóa contract: client cũ vẫn tồn tại sau deploy

Một ứng dụng mobile đã được phát hành không thể ép 100% người dùng nâng cấp cùng lúc. Backend phiên bản mới phải biết nó đang phục vụ **nhiều consumer versions**.

~~~text
Release windows:
 Android 1.8 released Nov 01 -> expects updated_at: string
 iOS     1.9 released Nov 15 -> expects updated_at: string
 Backend 2.0 released Dec 15 -> wants updatedAt: string
 Users still run Android 1.8 and iOS 1.9 after Dec 15.
~~~

Một thay đổi field name/type của response có thể breaking dù server mới và app mới tự chạy được.

### 6.1. Thay đổi thường tương thích vs có thể gây vỡ

| Thay đổi provider | Có an toàn không? | Bằng chứng cần |
| --- | --- | --- |
| Thêm JSON field mới | **Có điều kiện:** client ignore unknown keys | Decode cả Android/iOS cũ |
| Thêm enum value | **Có điều kiện:** client unknown fallback | Test state UI/security |
| Omit field optional đã định nghĩa | Thường hợp lệ | Client default/null policy |
| Omit field required | **Breaking** | Provider verification fail |
| Thay non-null thành null | **Breaking** nếu client yêu cầu value | Negative contract test |
| `revision` number → string | **Breaking** | Type mismatch |
| `updated_at` ISO → epoch millis | **Breaking** | Time semantics |
| Trả status 204 thay 200+body | **Breaking** nếu client luôn decode body | HTTP status matrix |
| Thay sort order | Có thể breaking dù schema y hệt | Semantic consumer test |
| Bắt buộc header mới ở request | **Breaking** với client cũ | Provider request compatibility |
| Đổi `cursor` format nhưng client coi opaque | Có thể tương thích | Pagination integration |
| 401 → 403 | Có thể ảnh hưởng reauth UX | Error contract |
| 429 thay 503 | Có thể đổi retry strategy | Error/retry tests |

### 6.2. Expand → migrate → contract

1. Provider **mở rộng** để hỗ trợ field mới song song với field cũ khi cần.
2. Mobile releases mới hiểu field mới; provider contracts của các client còn đang active tiếp tục được verify.
3. Đo **consumer adoption** và thời hạn hỗ trợ theo sản phẩm.
4. Chỉ khi không còn client cần field cũ và có kế hoạch deprecation, mới **contract** (xóa) field cũ.
5. Nếu không thể giữ cả hai, công bố API version/path/media type riêng và policy migration rõ.

**Không giả định “thêm field luôn backward compatible”.** Kotlinx Serialization mặc định `ignoreUnknownKeys=false`; nếu app dùng config mặc định, một field mới có thể làm decode thất bại. Swift `Codable` tổng hợp thường bỏ qua JSON keys không có trong `CodingKeys`, nhưng custom decoding có thể strict. Cần test đúng decoder mà bản phát hành dùng.

## 7. OpenAPI, JSON Schema và consumer-driven contracts

Có ít nhất ba cách ghi hợp đồng:

| Cách | Mạnh ở | Điểm yếu |
| --- | --- | --- |
| **OpenAPI** | API surface, paths, schemas, status codes, docs/codegen | Không tự đảm bảo mapper semantics và provider implementation nếu không verify |
| **JSON Schema** | Field presence/type/constraints/conditional validity | Không mô tả đầy đủ HTTP/auth/business flow |
| **Pact consumer-driven** | Những interactions client **thật sự dùng**, verify với provider | Cần setup provider states, publish/verify CI và quản trị contracts |

**OpenAPI và Pact bổ sung nhau**; chọn theo quy mô team, số clients và mức hỗ trợ build pipeline. OpenAPI 3.1 hỗ trợ alignment với JSON Schema; đến thời điểm viết, OpenAPI Specification còn có phiên bản 3.2.x, nhưng **tooling support của dự án** mới quyết định version phù hợp, không nâng phiên bản chỉ vì số lớn nhất.

Nguồn: [OpenAPI Specification](https://spec.openapis.org/oas/), [Pact — How Pact works](https://docs.pact.io/getting_started/how_pact_works).

### 7.1. Contract fixture vs contract specification

Một JSON fixture `note-success.json` minh họa một trường hợp, không đủ cho tất cả optional/null/error cases. Schema diễn tả tập representations hợp lệ, và consumer tests diễn tả điều app kỳ vọng nhận. Nên có cả:

- Positive examples thực tế/synthetic.
- Negative mutations: missing required, null/wrong type, unknown enum.
- HTTP interaction expectations: method/path/headers/auth/status.
- Provider verification chạy với code service (stub dependencies khi cần).
- Semantic assertions sau mapper và persistence.

### 7.2. “Contract pass” không thay security

Provider có thể trả đúng fields nhưng vô tình trả `NOTE-204` của user A cho B. OpenAPI schema vẫn pass. Cần kiểm backend ownership/tenant scope, token audience/expiry, redaction và không rò dữ liệu qua error details. **Schema validity ≠ authorization correctness**.

## 8. Thiết kế test pyramid cụ thể cho một API

~~~mermaid
flowchart TB
    E2E["Few staging E2E + physical smoke"]
    PV["Provider verification / OpenAPI validation"]
    HTTP["Android/iOS HTTP adapter tests"]
    MAP["DTO + mapper + error classification unit tests"]
    MAP --> HTTP
    HTTP --> PV
    PV --> E2E
~~~

| Tầng | Ví dụ FieldNotes | Tần suất khuyến nghị |
| --- | --- | --- |
| Mapper unit | 30–50 JSON permutations cho NoteDto | Mỗi commit/PR |
| HTTP client | 10–20 requests/responses với mock server | Mỗi PR |
| Provider verification | Bộ contract từ Android/iOS consumers đang hỗ trợ | Khi mobile/backend đổi API, CI PR/merge |
| Staging integration | App/backend auth+DB/network thực | Nightly/RC |
| Release smoke | Older app build ↔ new backend/real device | Trước rollout |

Số test là **ví dụ phân bổ nội bộ**, không phải định mức bắt buộc. Quan trọng là **đưa cùng các giả định qua cả consumer lẫn provider**, không tạo hai bộ fixtures không liên quan.

### 8.1. Thế nào là một test tốt?

Một ca test nên có: `contractCaseId`, consumer version, endpoint/method, request setup, response status/media type, payload fixture, expected domain/error, provider state, môi trường, limitations và người duy trì. Nếu data là private, test synthetic fixture phải không chứa thông tin người dùng thực.

### 8.2. Không dùng flaky live staging làm toàn bộ contract suite

Nếu mọi contract test gọi API staging qua mạng công cộng, tests có thể fail vì deploy khác phiên bản, dữ liệu thay đổi, outage hoặc rate limit, khó khoanh vùng lỗi. Dùng deterministic provider verification với **provider process locally/CI và dependencies được kiểm soát**; thêm một số E2E staging để xác nhận các ranh giới thật.

## 9. Ma trận lỗi decoder: missing, null, wrong type và unknown

Một “happy path JSON” chỉ chứng minh một điểm trong không gian dữ liệu. Tạo các fixtures có cùng một thay đổi mỗi lần để test error classification chính xác.

| Biến thể của fixture GET | Quy tắc FieldNotes | Kỳ vọng |
| --- | --- | --- |
| `items=[]`, `next_cursor=null` | Danh sách rỗng hợp lệ | `Success(emptyList)` |
| Bỏ `items` | Required | Contract/decode error |
| `items=null` | Non-null required | Decode error |
| `items="[]"` | Wrong type | Decode error |
| Bỏ `items[].id` | Required | Decode error |
| `id=12` thay string | Wrong type | Decode error, không `"12"` ngầm |
| `id=""` | Business invalid | Mapper error, không persist |
| Bỏ `updated_at` | Required | Decode error |
| `updated_at="yesterday"` | Bad timestamp | Mapper error |
| `revision=-1` | Type hợp nhưng domain invalid | Mapper error |
| `revision="17"` | String thay number | Decode error |
| `sync_state="ARCHIVED"` | Unknown enum | Explicit unknown/fallback policy |
| Thêm `privacy_level` | Unknown field | Pass nếu client forward-compatible |
| `location=null` | Known absence | Map `null` location |
| Bỏ `location` | Optional trong GET | Map absence |
| `location.latitude=123` | Out-of-range | Mapper error/quarantine |
| Bỏ `next_cursor` | Required but nullable | Contract violation |
| `next_cursor=""` | Chuỗi cursor rỗng không được định nghĩa | Reject hoặc xử lý theo contract cụ thể |
| `snapshot_revision=-10` | Invalid revision | Mapper error |
| 200 body rỗng | Trái GET contract | Protocol error |
| 200 Content-Type text/html | Sai media type | Protocol error |
| 204 No Content | Endpoint này kỳ vọng body | Handle explicit alternative only if contract cho phép |
| 401 problem+json | Authentication issue | Không parse thành `NotePage` |
| 500 HTML error | Server error | Không crash decoder, không `emptyList` |

### 9.1. Null khác missing khi ghi

Trong `GET`, `location` null/missing có thể cùng nghĩa nếu contract ghi vậy. Trong `PATCH`, `location` missing là “giữ”, còn explicit `null` có thể là “xóa”. Test outbound serialization phải assert **presence** của key, không chỉ assert value sau decode: nếu encode bỏ null, lệnh xóa location có thể bị backend bỏ qua.

### 9.2. Unknown keys và unknown enum cần chính sách riêng

- **Unknown JSON key:** thường bỏ qua cho response công khai version tiến triển để tránh crash client cũ.
- **Unknown enum value:** không tự coi giá trị chưa biết là `SYNCED`, `PAID`, `AUTHORIZED` hay `PUBLIC`.
- **Unknown error code:** map thành lỗi tổng quát có thể quan sát, không tự retry mọi loại hoặc bỏ authentication.
- **Unknown JSON type của field bắt buộc:** báo contract violation, không “coerce” âm thầm thành một default làm sai nghiệp vụ.

Đây là khác biệt giữa **forward compatibility có kiểm soát** và “parser permissive đến mức nuốt lỗi”.

## 10. Kotlin: cấu hình JSON và DTO theo hợp đồng FieldNotes

Ví dụ dùng `kotlinx.serialization` trên Android/Kotlin JVM. Những snippets trong mục 10–13 tạo thành **sườn module test**; cần cấu hình Kotlin serialization compiler plugin, Kotlin/JVM/Android dependencies và Java API level phù hợp. Không có lệnh Gradle nào được chạy khi biên soạn bài.

~~~kotlin
import kotlinx.serialization.Required
import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable
import kotlinx.serialization.json.Json

val wireJson = Json {
    ignoreUnknownKeys = true
    isLenient = false
    coerceInputValues = false
    explicitNulls = true
    encodeDefaults = false
}

@Serializable
data class LocationDto(
    val latitude: Double,
    val longitude: Double
)

@Serializable
data class NoteDto(
    val id: String,
    @SerialName("notebook_id")
    val notebookId: String,
    val body: String,
    @SerialName("updated_at")
    val updatedAt: String,
    val revision: Long,
    @SerialName("sync_state")
    val syncState: String,
    val location: LocationDto? = null
)

@Serializable
data class NotePageDto(
    val items: List<NoteDto>,
    @Required
    @SerialName("next_cursor")
    val nextCursor: String? = null,
    @SerialName("snapshot_revision")
    val snapshotRevision: Long
)
~~~

### 10.1. Vì sao cố ý dùng `@Required` ở `next_cursor`?

Kotlin Serialization cho một property **có default value** được xem là optional trong input; `nextCursor:String?=null` đơn thuần sẽ cho phép JSON không có `next_cursor`. `@Required` khiến field này phải **xuất hiện** trong JSON, dù giá trị hợp lệ có thể là `null`. Điều đó khớp với contract FieldNotes ở mục 4. Nếu backend contract cho phép omission thì **bỏ `@Required` theo một thay đổi có chủ đích**.

### 10.2. Kiểm các cấu hình dễ bỏ sót

- `ignoreUnknownKeys=true`: cho phép thêm field lạ, nhưng không bỏ qua field bắt buộc mất đi.
- `coerceInputValues=false`: không biến `null` của non-null field thành default hoặc enum lạ thành default.
- `explicitNulls=true`: nullable field không có default sẽ phải được cung cấp khi decoding theo semantics thư viện; sự khác biệt này quan trọng với GET/PATCH.
- `encodeDefaults=false`: property có default có thể **không được encode**; đối với request bắt buộc gửi key, nên viết request DTO với required field/encoding policy riêng.
- `isLenient=false`: giữ tính chặt của JSON thay vì chấp nhận syntax không chuẩn.

Nguồn: [Kotlin Serialization — JSON configuration](https://kotlinlang.org/docs/serialization-json-configuration.html), [Kotlin Serialization — basic serialization](https://github.com/Kotlin/kotlinx.serialization/blob/master/docs/basic-serialization.md).

## 11. Kotlin: mapper tách business validation khỏi JSON decoder

Đừng để DTO string `updatedAt` xuất hiện trong toàn bộ UI. Domain model có các kiểu hợp lệ, bản thân mapper quyết định trả lỗi khi dữ liệu vi phạm.

~~~kotlin
import java.time.Instant

sealed interface SyncState {
    data object Synced : SyncState
    data object Pending : SyncState
    data class Unknown(val raw: String) : SyncState
}

data class GeoPoint(
    val latitude: Double,
    val longitude: Double
)

data class Note(
    val id: String,
    val notebookId: String,
    val body: String,
    val updatedAt: Instant,
    val revision: Long,
    val syncState: SyncState,
    val location: GeoPoint?
)

data class NotePage(
    val notes: List<Note>,
    val nextCursor: String?,
    val snapshotRevision: Long
)

class InvalidApiData(message: String) :
    IllegalArgumentException(message)

fun NoteDto.toDomain(expectedNotebookId: String): Note {
    if (id.isBlank()) throw InvalidApiData("blank id")
    if (notebookId != expectedNotebookId) {
        throw InvalidApiData("cross-notebook response")
    }
    if (revision <= 0) {
        throw InvalidApiData("non-positive revision")
    }

    val instant = try {
        Instant.parse(updatedAt)
    } catch (cause: Exception) {
        throw InvalidApiData("invalid updated_at")
    }

    val point = location?.let {
        if (!it.latitude.isFinite() ||
            !it.longitude.isFinite() ||
            it.latitude !in -90.0..90.0 ||
            it.longitude !in -180.0..180.0
        ) {
            throw InvalidApiData("invalid location")
        }
        GeoPoint(it.latitude, it.longitude)
    }

    val state = when (syncState) {
        "SYNCED" -> SyncState.Synced
        "PENDING" -> SyncState.Pending
        else -> SyncState.Unknown(syncState)
    }

    return Note(
        id = id,
        notebookId = notebookId,
        body = body,
        updatedAt = instant,
        revision = revision,
        syncState = state,
        location = point
    )
}

fun NotePageDto.toDomain(
    expectedNotebookId: String
): NotePage {
    if (snapshotRevision < 0) {
        throw InvalidApiData("invalid snapshot revision")
    }
    if (nextCursor == "") {
        throw InvalidApiData("empty cursor")
    }
    val notes = items.map {
        it.toDomain(expectedNotebookId)
    }
    if (notes.map { it.id }.toSet().size != notes.size) {
        throw InvalidApiData("duplicate note ids")
    }

    return NotePage(
        notes = notes,
        nextCursor = nextCursor,
        snapshotRevision = snapshotRevision
    )
}
~~~

**Giới hạn kỹ thuật:** `java.time.Instant` có trên Android API 26+, hoặc dùng core library desugaring trong dự án support API thấp hơn. Nếu server có format với timezone offset/fractional seconds, cần fixture cho format đã hợp đồng hóa; `Instant.parse` chấp nhận nhiều ISO-8601 instants nhưng **không tự hỗ trợ mọi chuỗi ngày tùy ý**. Không dùng timezone mặc định của thiết bị để đoán giờ server.

### 11.1. Không “chữa” dữ liệu sai bằng empty state

Code như `runCatching { parse() }.getOrDefault(emptyList())` có thể làm user thấy “Chưa có ghi chú” dù server vừa trả dữ liệu lỗi, hoặc **ghi emptyList đè DB local**. Hãy phân loại `DataContractFailure` và giữ data đã verify local theo offline policy, hiển thị “Không thể cập nhật lúc này”, log metadata đã redacted và mở telemetry cho drift.

### 11.2. Unknown SyncState và bảo mật

Một server thêm `LOCKED`/`REVOKED`/`CONFLICT`: map thành `Unknown(raw)` để client không crash, nhưng UI và repository **không được coi Unknown là Synced**. Nếu một field dùng để quyết định permission/access, unknown phải là **fail-closed** hoặc needs verification, không cấp quyền theo default “true”.

## 12. Kotlin/JUnit: fixture tests cho decoder và mapper

Ví dụ này chủ yếu chạy ở `src/test` trên JVM; cần `kotlin("plugin.serialization")` và dependency tương thích. Test dùng fixture inline để độc lập file ngoài bài.

~~~kotlin
import kotlinx.serialization.MissingFieldException
import kotlinx.serialization.SerializationException
import kotlinx.serialization.decodeFromString
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test
import kotlin.test.assertFailsWith

class NoteContractMapperTest {
    private val valid = """
        {
          "items": [{
            "id": "NOTE-204",
            "notebook_id": "F-204",
            "body": "Kiểm tra khu vực A",
            "updated_at": "2026-12-15T09:30:00Z",
            "revision": 17,
            "sync_state": "SYNCED",
            "location": null
          }],
          "next_cursor": null,
          "snapshot_revision": 17
        }
    """.trimIndent()

    @Test
    fun decodesAndMapsValidPage() {
        val dto = wireJson.decodeFromString<NotePageDto>(valid)
        val domain = dto.toDomain("F-204")

        assertEquals(1, domain.notes.size)
        assertEquals("NOTE-204", domain.notes[0].id)
        assertEquals(17L, domain.notes[0].revision)
        assertEquals(SyncState.Synced, domain.notes[0].syncState)
        assertEquals(null, domain.nextCursor)
    }

    @Test
    fun extraResponseFieldIsForwardCompatible() {
        val extended = valid.replace(
            """"revision": 17,""",
            """"revision": 17, "privacy_level": "PRIVATE","""
        )
        val dto = wireJson.decodeFromString<NotePageDto>(
            extended
        )
        assertEquals(17L, dto.items[0].revision)
    }

    @Test
    fun missingNextCursorIsContractFailure() {
        val missing = valid.replace(
            """"next_cursor": null,""",
            ""
        )
        assertFailsWith<MissingFieldException> {
            wireJson.decodeFromString<NotePageDto>(missing)
        }
    }

    @Test
    fun revisionTypeChangeIsNotSilentlyCoerced() {
        val bad = valid.replace(
            """"revision": 17,""",
            """"revision": "17","""
        )
        assertFailsWith<SerializationException> {
            wireJson.decodeFromString<NotePageDto>(bad)
        }
    }

    @Test
    fun negativeRevisionIsBusinessError() {
        val bad = valid.replace(
            """"revision": 17,""",
            """"revision": -1,"""
        )
        val dto = wireJson.decodeFromString<NotePageDto>(bad)
        assertFailsWith<InvalidApiData> {
            dto.toDomain("F-204")
        }
    }

    @Test
    fun unknownStateNeverMeansSynced() {
        val other = valid.replace(
            """"sync_state": "SYNCED"""",
            """"sync_state": "REVOKED""""
        )
        val mapped = wireJson.decodeFromString<NotePageDto>(
            other
        ).toDomain("F-204")
        assertTrue(mapped.notes[0].syncState is SyncState.Unknown)
    }
}
~~~

**Chú ý:** `replace` trong tests dùng JSON literal cụ thể và đủ ổn định **trong ví dụ này**, nhưng trong dự án thực nên có **fixture builder**/JSON tree mutation để không tạo test pass giả khi chuỗi thay thế không khớp. Nếu dùng `replace`, có thể assert `bad != valid` trước khi gọi decoder. Bài học vẫn cần provider verification để chứng minh backend gửi đúng JSON.

### 12.1. Bổ sung các trường hợp chưa có trong sáu tests

- `items` missing/null/string, `id` missing/number/blank, `updated_at` thiếu/không hợp lệ.
- `location` valid/absent/null/out-of-range; `Double.NaN` không phải JSON số hợp lệ.
- 200 response body trống, JSON syntax sai, payload quá lớn.
- Duplicate IDs trong một page, notebook ownership mismatch.
- Extra field trên nested object; `ignoreUnknownKeys` có tác dụng toàn cục trong `Json` config.
- Timestamp offset `+07:00`, fraction seconds và invalid timezone.
- `next_cursor=""` nếu contract không chấp nhận empty cursor.

## 13. Kotlin: outbound request DTO và PATCH omission/null

Nếu client phải phân biệt “không gửi field” và “gửi `null` để xóa”, một `String?=null` với `encodeDefaults=false` có thể không đủ. Tránh gửi toàn domain object lên server như request body; tạo **request-specific encoding**.

Ví dụ builder sinh JSON object tùy thao tác:

~~~kotlin
import kotlinx.serialization.json.JsonElement
import kotlinx.serialization.json.JsonNull
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.JsonPrimitive

fun patchBodyOnly(newBody: String): JsonObject =
    JsonObject(
        mapOf("body" to JsonPrimitive(newBody))
    )

fun patchClearLocation(): JsonObject =
    JsonObject(
        mapOf("location" to JsonNull)
    )

fun patchSetLocation(
    latitude: Double,
    longitude: Double
): JsonObject =
    JsonObject(
        mapOf(
            "location" to JsonObject(
                mapOf(
                    "latitude" to JsonPrimitive(latitude),
                    "longitude" to JsonPrimitive(longitude)
                )
            )
        )
    )
~~~

~~~kotlin
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class PatchEncodingTest {
    @Test
    fun omitLocationWhenOnlyBodyChanges() {
        val req = patchBodyOnly("Nội dung mới")
        assertFalse(req.containsKey("location"))
    }

    @Test
    fun explicitNullMeansClearLocation() {
        val req = patchClearLocation()
        assertTrue(req.containsKey("location"))
        assertEquals(JsonNull, req["location"])
    }
}
~~~

**Đây là custom PATCH semantics theo FieldNotes**, không phải tự động JSON Merge Patch/JSON Patch. Nếu sản phẩm dùng `application/merge-patch+json` hoặc `application/json-patch+json`, phải tuân đúng RFC và test `Content-Type` riêng. Đồng thời validate latitude/longitude và ownership trước khi tạo request.

## 14. Android HTTP contract: dùng MockWebServer kiểm request thật

Đối với client dựa trên OkHttp/Retrofit, **MockWebServer** tạo một HTTP server test trên localhost để kiểm:

- App đã gọi **đúng method/path/query**, và encode path/cursor đúng.
- `Accept` và `Authorization` gửi đúng (dùng fake token).
- Provider response giả được parse đúng status/media type/body.
- Không tự decode HTML của 500 thành `NotePage`.
- Khi response delay/socket disconnect, client trả đúng retryable error class.

**Version note:** OkHttp 4.x dùng `okhttp3.mockwebserver.MockWebServer` và `MockResponse().setBody(...)`; OkHttp 5.x tách module/package `mockwebserver3` và có API builder khác. Snippet dưới đây **pin theo style OkHttp 4.x** để tránh trộn API. Dự án dùng OkHttp 5 cần chuyển imports/dependencies/constructor theo version hiện tại. Nguồn: [OkHttp MockWebServer](https://github.com/square/okhttp#mockwebserver).

### 14.1. Một HTTP client đơn giản dễ kiểm

~~~kotlin
import okhttp3.HttpUrl
import okhttp3.OkHttpClient
import okhttp3.Request
import kotlinx.serialization.decodeFromString

class ContractHttpError(
    val httpStatus: Int,
    message: String
) : Exception(message)

class ContractProtocolError(message: String) :
    Exception(message)

class FieldNotesApiClient(
    private val http: OkHttpClient,
    private val baseUrl: HttpUrl,
    private val tokenProvider: () -> String
) {
    fun getNotes(
        notebookId: String,
        limit: Int = 20
    ): NotePage {
        require(limit in 1..100)

        val url = baseUrl.newBuilder()
            .addPathSegments("v1/notebooks")
            .addPathSegment(notebookId)
            .addPathSegment("notes")
            .addQueryParameter("limit", limit.toString())
            .build()

        val req = Request.Builder()
            .url(url)
            .header("Accept", "application/json")
            .header(
                "Authorization",
                "Bearer " + tokenProvider()
            )
            .get()
            .build()

        http.newCall(req).execute().use { response ->
            if (response.code != 200) {
                throw ContractHttpError(
                    response.code,
                    "GET notes failed"
                )
            }

            val contentType =
                response.header("Content-Type")
                    ?.substringBefore(";")
                    ?.trim()
            if (!contentType.equals(
                    "application/json",
                    ignoreCase = true
                )
            ) {
                throw ContractProtocolError(
                    "Unexpected content type"
                )
            }

            val bytes = response.body?.string()
                ?: throw ContractProtocolError(
                    "Missing body"
                )

            val dto = try {
                wireJson.decodeFromString<NotePageDto>(
                    bytes
                )
            } catch (e: Exception) {
                throw ContractProtocolError(
                    "Invalid notes JSON"
                )
            }
            return try {
                dto.toDomain(notebookId)
            } catch (e: InvalidApiData) {
                throw ContractProtocolError(
                    "Invalid notes fields"
                )
            }
        }
    }
}
~~~

Trong production, không thực hiện blocking `execute()` trên main thread; dùng suspending adapter/OkHttp async/Retrofit và cancellation đúng. Trong ví dụ ở đây, blocking client làm **host JVM test** ngắn, dễ minh họa. Response body có size cap/streaming, interceptors, TLS, auth retry, error decoding và cancellation cần thiết kế ở bản thật.

### 14.2. JUnit test kiểm request và response

~~~kotlin
import okhttp3.OkHttpClient
import okhttp3.mockwebserver.MockResponse
import okhttp3.mockwebserver.MockWebServer
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Before
import org.junit.Test
import kotlin.test.assertFailsWith

class FieldNotesHttpContractTest {
    private lateinit var server: MockWebServer

    @Before fun startServer() {
        server = MockWebServer()
        server.start()
    }

    @After fun stopServer() {
        server.shutdown()
    }

    @Test
    fun getNotesSendsCorrectRequestAndMapsResponse() {
        server.enqueue(
            MockResponse()
                .setResponseCode(200)
                .setHeader(
                    "Content-Type",
                    "application/json; charset=utf-8"
                )
                .setBody("""
                    {
                      "items": [{
                        "id": "NOTE-204",
                        "notebook_id": "F-204",
                        "body": "Kiểm tra khu vực A",
                        "updated_at": "2026-12-15T09:30:00Z",
                        "revision": 17,
                        "sync_state": "SYNCED",
                        "location": null
                      }],
                      "next_cursor": null,
                      "snapshot_revision": 17
                    }
                """.trimIndent())
        )

        val client = FieldNotesApiClient(
            http = OkHttpClient(),
            baseUrl = server.url("/"),
            tokenProvider = { "test-token" }
        )

        val result = client.getNotes("F-204")
        val sent = server.takeRequest()

        assertEquals("GET", sent.method)
        assertEquals(
            "/v1/notebooks/F-204/notes?limit=20",
            sent.path
        )
        assertEquals(
            "application/json",
            sent.getHeader("Accept")
        )
        assertEquals(
            "Bearer test-token",
            sent.getHeader("Authorization")
        )
        assertEquals("NOTE-204", result.notes[0].id)
        assertEquals(17L, result.notes[0].revision)
    }

    @Test
    fun doesNotDecodeHttp500AsNoteList() {
        server.enqueue(
            MockResponse()
                .setResponseCode(500)
                .setHeader("Content-Type", "text/html")
                .setBody("<p>Backend error</p>")
        )

        val client = FieldNotesApiClient(
            http = OkHttpClient(),
            baseUrl = server.url("/"),
            tokenProvider = { "test-token" }
        )
        assertFailsWith<ContractHttpError> {
            client.getNotes("F-204")
        }
    }
}
~~~

**Không nhầm bản chất:** test này chứng minh Android API client phát request và giải mã response **do test tự cung cấp**. Nó **chưa chứng minh** backend triển khai response như vậy. Bước provider verification ở mục sau mới nối hai phía.

### 14.3. Test error riêng

Với 401/403/409/429/5xx, production client nên ánh xạ thành những error categories khác nhau (`AuthExpired`, `PermissionDenied`, `RevisionConflict`, `RetryAfter`, `ServerUnavailable`). Snippet `FieldNotesApiClient` hiện gộp mọi non-200 vào `ContractHttpError` để giữ tập trung vào HTTP contract; đó là **điểm mở rộng bắt buộc** trước khi dùng trong sản phẩm. Test 204/304 cần đường điều khiển riêng, không cố decode body rỗng.

## 15. HTTP headers/status code cũng là contract

| Response | Ý nghĩa chung | Client behavior cần kiểm |
| --- | --- | --- |
| `200 application/json` | Có representation | Decode DTO rồi map |
| `201 Created` | Tạo resource | Đọc `Location`/body theo API contract |
| `202 Accepted` | Công việc đã nhận, có thể chưa hoàn tất | Không tự đánh trạng thái là SYNCED |
| `204 No Content` | Thành công không có body | **Không** gọi JSONDecoder trên body rỗng |
| `304 Not Modified` | Cache conditional GET | Dùng cached representation hợp lệ, không parse JSON |
| `400` | Request không hợp lệ | Show validation/error |
| `401` | Chưa xác thực/hết hạn | Refresh/reauth theo chính sách |
| `403` | Đã xác thực nhưng không đủ quyền (tùy API) | Không retry bằng account khác |
| `404` | Không tìm thấy/không được phép tiết lộ tồn tại | Safe not found |
| `409 Conflict` | Conflict theo API riêng | Merge/resolve, giữ local draft |
| `412 Precondition Failed` | `If-Match` không khớp | Re-fetch revision/resolve |
| `422 Unprocessable Content` | Validation semantic | Show relevant field error |
| `429 Too Many Requests` | Rate limit | Backoff/jitter/Retry-After nếu có |
| `500/502/503/504` | Server/gateway unavailable | Retry có giới hạn nếu operation safe |
| `3xx` | Redirect | Kiểm auth/token leak khi redirect cross-origin |

### 15.1. 204 và 304 không phải “empty list”

Một endpoint GET trả 304 nếu request có `If-None-Match` và cached resource còn đúng; client cần lấy **cache tương ứng account/notebook/ETag**, không tạo empty list rồi ghi đè local DB. 204 thành công nhưng không có JSON body, đặc biệt thường gặp với DELETE/mark-read; nếu API GET luôn hứa 200 JSON, 204 có thể là **contract violation** chứ không có nghĩa không còn note.

### 15.2. Retry-After và request idempotency

`Retry-After` có thể là số giây hoặc một HTTP date theo RFC, không mặc định luôn là milliseconds. HTTP GET thường an toàn retry ở mức side effect nhưng vẫn phải giới hạn retry/quota; PATCH/POST có thể cần `Idempotency-Key` backend hỗ trợ để retry khi ACK bị mất. Đừng tự đặt header rồi nghĩ backend tự chống duplicate.

### 15.3. Problem Details RFC 9457

Nếu API chọn `application/problem+json`, RFC 9457 đưa ra các field như `type`, `title`, `status`, `detail`, `instance`, có thể có extensions theo loại lỗi. Ví dụ giả định:

~~~http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json

{
  "type": "https://api.fieldnotes.example/problems/revision",
  "title": "Revision conflict",
  "status": 409,
  "detail": "Server revision is newer",
  "instance": "/requests/req-204",
  "code": "REVISION_CONFLICT",
  "server_revision": 19
}
~~~

`detail` là thông tin cho người dùng/công cụ nhưng không phải lúc nào cũng stable localization key. Client nên map **stable `type` hoặc app-defined `code`** và status; không so chuỗi `title`/`detail` rồi quyết định auth. Không trả PII/secrets/stack trace trong Problem Details.

Nguồn: [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457), [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110).

## 16. Date/time, ID, tiền và pagination là semantic contract

### 16.1. Date/time: cùng kiểu JSON string chưa đủ

~~~json
{"updated_at":"2026-12-15T09:30:00Z"}
~~~

~~~json
{"updated_at":"2026-12-15T16:30:00+07:00"}
~~~

Hai chuỗi biểu diễn **cùng instant**. Nếu mobile so bằng string lexical hoặc gán timezone địa phương, sort/sync có thể sai. Đồng thời `updated_at=1797327000` có thể là epoch seconds nhưng contract hiện yêu cầu string — **không tự đoán đơn vị**. Test exact instant, fractional precision, offsets, leap day và invalid dates.

### 16.2. ID opaque

- `"000204"` không được chuyển thành integer `204` nếu ID là chuỗi.
- Unicode/url-unsafe characters cần path-segment encode đúng, không tự nối string.
- Không dùng client-generated `UUID` mặc định làm server ID khi server thực sử dụng opaque strings.
- Không log note IDs đi kèm username/PII không cần thiết; limit/access phù hợp.

### 16.3. Tiền và số lớn

Nếu API trả `amount_minor=19900` và `currency="VND"`, cần kiểm currency/minor unit policy, không tự đoán 199,00 VND. Số tiền dùng integer minor units hoặc decimal string theo hợp đồng, **không dùng Float/Double nhị phân làm sổ cái chính xác**. Swift `Int64` và Kotlin `Long` có phạm vi; JSON number lớn có thể vượt JS safe integer ở clients trung gian, cần test mọi ngôn ngữ mà hợp đồng đi qua.

### 16.4. Pagination

Nếu page 1: `next_cursor="opaque-2"` và page 2: `next_cursor=null`, client phải:
- Gửi lại đúng cursor đã nhận, không tự tăng 2→3.
- Không nhầm `next_cursor=null` là backend lỗi.
- Kiểm duplicate item IDs giữa trang, thứ tự và revision behavior.
- Không tự xóa local records khi response partial/page 1 thiếu những notes trang sau.
- Chống vòng lặp cursor bất tận và giới hạn số pages/request body.
- Test server trả empty `items=[]` **nhưng cursor còn** nếu contract cho phép hoặc reject theo quy tắc.

## 17. Swift Codable: DTO và required-but-nullable khác nhau

Trên iOS, `JSONDecoder` decode các kiểu `Decodable/Codable`. Khi JSON key dùng snake_case, có thể dùng `keyDecodingStrategy=.convertFromSnakeCase` hoặc `CodingKeys` tường minh. Bài dùng **CodingKeys tường minh** để dễ kiểm từng field trong hợp đồng.

~~~swift
import Foundation

struct LocationDTO: Decodable {
    let latitude: Double
    let longitude: Double
}

struct NoteDTO: Decodable {
    let id: String
    let notebookId: String
    let body: String
    let updatedAt: String
    let revision: Int64
    let syncState: String
    let location: LocationDTO?

    enum CodingKeys: String, CodingKey {
        case id, body, revision, location
        case notebookId = "notebook_id"
        case updatedAt = "updated_at"
        case syncState = "sync_state"
    }
}

struct NotePageDTO: Decodable {
    let items: [NoteDTO]
    let nextCursor: String?
    let snapshotRevision: Int64

    enum CodingKeys: String, CodingKey {
        case items
        case nextCursor = "next_cursor"
        case snapshotRevision = "snapshot_revision"
    }

    init(from decoder: Decoder) throws {
        let c = try decoder.container(
            keyedBy: CodingKeys.self
        )
        items = try c.decode(
            [NoteDTO].self, forKey: .items
        )

        // decodeIfPresent alone treats missing and null
        // as the same nil; our contract REQUIRES the key.
        guard c.contains(.nextCursor) else {
            throw DecodingError.keyNotFound(
                .nextCursor,
                .init(
                    codingPath: c.codingPath,
                    debugDescription: "missing next_cursor"
                )
            )
        }
        nextCursor = try c.decodeIfPresent(
            String.self, forKey: .nextCursor
        )
        snapshotRevision = try c.decode(
            Int64.self, forKey: .snapshotRevision
        )
    }
}
~~~

### 17.1. `String?` không tự bảo đảm required-but-nullable

Swift synthesized `Decodable` với `String?` thường dùng `decodeIfPresent`: **field vắng mặt và explicit null đều trở thành nil**. Nếu contract có `next_cursor` *required but nullable*, code phải kiểm `contains` riêng như trên. Đây là vấn đề **wire presence semantics**, không phải null safety ngôn ngữ thuần túy.

### 17.2. Tránh vô tình đổi tên JSON khi dùng convertFromSnakeCase

`keyDecodingStrategy=.convertFromSnakeCase` tiện lợi, nhưng cần test những field có acronym/initialism đặc thù (`api_url`, `user_id`, `iOS_version`) và tránh vừa `CodingKeys` đã đổi tên vừa dùng strategy gây double mapping. Khi provider contract ổn định và số field hữu hạn, `CodingKeys` tường minh dễ audit hơn.

Nguồn: [Apple JSONDecoder](https://developer.apple.com/documentation/foundation/jsondecoder), [KeyDecodingStrategy](https://developer.apple.com/documentation/foundation/jsondecoder/keydecodingstrategy-swift.enum).

## 18. Swift mapper: Date, enum unknown, location và business validation

~~~swift
import Foundation

enum RemoteSyncState: Equatable {
    case synced
    case pending
    case unknown(String)
}

struct GeoPoint: Equatable {
    let latitude: Double
    let longitude: Double
}

struct DomainNote {
    let id: String
    let notebookId: String
    let body: String
    let updatedAt: Date
    let revision: Int64
    let syncState: RemoteSyncState
    let location: GeoPoint?
}

struct DomainNotePage {
    let notes: [DomainNote]
    let nextCursor: String?
    let snapshotRevision: Int64
}

enum MappingFailure: Error, Equatable {
    case blankID
    case wrongNotebook
    case invalidRevision
    case invalidTimestamp
    case invalidLocation
    case duplicateID
    case invalidCursor
}

func parseServerInstant(_ raw: String) -> Date? {
    let formatter = ISO8601DateFormatter()
    formatter.formatOptions = [
        .withInternetDateTime,
        .withFractionalSeconds
    ]
    if let value = formatter.date(from: raw) {
        return value
    }

    formatter.formatOptions = [.withInternetDateTime]
    return formatter.date(from: raw)
}

func mapNote(
    _ dto: NoteDTO,
    expectedNotebookId: String
) throws -> DomainNote {
    guard !dto.id.trimmingCharacters(
        in: .whitespacesAndNewlines
    ).isEmpty else {
        throw MappingFailure.blankID
    }
    guard dto.notebookId == expectedNotebookId else {
        throw MappingFailure.wrongNotebook
    }
    guard dto.revision > 0 else {
        throw MappingFailure.invalidRevision
    }
    guard let instant = parseServerInstant(
        dto.updatedAt
    ) else {
        throw MappingFailure.invalidTimestamp
    }

    let location: GeoPoint?
    if let loc = dto.location {
        guard loc.latitude.isFinite,
              loc.longitude.isFinite,
              (-90.0...90.0).contains(loc.latitude),
              (-180.0...180.0).contains(loc.longitude)
        else {
            throw MappingFailure.invalidLocation
        }
        location = GeoPoint(
            latitude: loc.latitude,
            longitude: loc.longitude
        )
    } else {
        location = nil
    }

    let state: RemoteSyncState
    switch dto.syncState {
    case "SYNCED":
        state = .synced
    case "PENDING":
        state = .pending
    default:
        state = .unknown(dto.syncState)
    }

    return DomainNote(
        id: dto.id,
        notebookId: dto.notebookId,
        body: dto.body,
        updatedAt: instant,
        revision: dto.revision,
        syncState: state,
        location: location
    )
}

func mapPage(
    _ dto: NotePageDTO,
    expectedNotebookId: String
) throws -> DomainNotePage {
    guard dto.snapshotRevision >= 0 else {
        throw MappingFailure.invalidRevision
    }
    guard dto.nextCursor != "" else {
        throw MappingFailure.invalidCursor
    }

    let notes = try dto.items.map {
        try mapNote(
            $0, expectedNotebookId: expectedNotebookId
        )
    }
    guard Set(notes.map(\.id)).count == notes.count
    else {
        throw MappingFailure.duplicateID
    }

    return DomainNotePage(
        notes: notes,
        nextCursor: dto.nextCursor,
        snapshotRevision: dto.snapshotRevision
    )
}
~~~

**Date semantics:** `ISO8601DateFormatter` có thể cần định dạng có/không fractional seconds; ví dụ hỗ trợ cả hai. Contract thực phải định nghĩa timezone, precision và tính tương thích trong phạm vi ISO/RFC. Nếu backend đổi sang epoch hoặc bỏ timezone, đây là **thay đổi contract**, không nên để app tự đoán locale của người dùng.

### 18.1. Khi parse lỗi, giữ thông tin và trạng thái tốt cũ

Domain mapper không nên trả `[]` hoặc `Note.default` nếu dữ liệu từ server thiếu trường quan trọng; đó là “giấu lỗi” làm người dùng mất niềm tin rằng note còn tồn tại. Repository có thể giữ bản local đã verify và đặt `lastSyncError=CONTRACT_VIOLATION` (không log body/token), rồi kiểm lại khi có bản client/backend tương thích.

## 19. Swift XCTest: cùng fixture, cùng bất biến với Kotlin

Một số ca có thể chạy bằng unit tests của test target ở Simulator/host phù hợp. Với các structs/functions mục 17–18, ví dụ:

~~~swift
import XCTest
import Foundation

final class NoteContractTests: XCTestCase {
    private let validJSON = """
    {
      "items": [{
        "id": "NOTE-204",
        "notebook_id": "F-204",
        "body": "Kiểm tra khu vực A",
        "updated_at": "2026-12-15T09:30:00Z",
        "revision": 17,
        "sync_state": "SYNCED",
        "location": null
      }],
      "next_cursor": null,
      "snapshot_revision": 17
    }
    """

    func testValidPageMapsCorrectly() throws {
        let raw = Data(validJSON.utf8)
        let dto = try JSONDecoder().decode(
            NotePageDTO.self, from: raw
        )
        let page = try mapPage(
            dto, expectedNotebookId: "F-204"
        )

        XCTAssertEqual(page.notes.count, 1)
        XCTAssertEqual(page.notes[0].id, "NOTE-204")
        XCTAssertEqual(page.notes[0].revision, 17)
        XCTAssertEqual(
            page.notes[0].syncState, .synced
        )
        XCTAssertNil(page.nextCursor)
    }

    func testMissingNextCursorIsRejected() throws {
        var object = try XCTUnwrap(
            JSONSerialization.jsonObject(
                with: Data(validJSON.utf8)
            ) as? [String: Any]
        )
        object.removeValue(forKey: "next_cursor")
        let modified = try JSONSerialization.data(
            withJSONObject: object
        )
        XCTAssertThrowsError(
            try JSONDecoder().decode(
                NotePageDTO.self,
                from: modified
            )
        )
    }

    func testUnknownSyncStateIsNotSynced() throws {
        let changed = validJSON.replacingOccurrences(
            of: #""sync_state": "SYNCED""#,
            with: #""sync_state": "REVOKED""#
        )
        XCTAssertNotEqual(changed, validJSON)
        let dto = try JSONDecoder().decode(
            NotePageDTO.self,
            from: Data(changed.utf8)
        )
        let page = try mapPage(
            dto, expectedNotebookId: "F-204"
        )
        XCTAssertEqual(
            page.notes[0].syncState,
            .unknown("REVOKED")
        )
    }

    func testWrongTypeFailsDecode() {
        let changed = validJSON.replacingOccurrences(
            of: #""revision": 17"#,
            with: #""revision": "17""#
        )
        XCTAssertNotEqual(changed, validJSON)
        XCTAssertThrowsError(
            try JSONDecoder().decode(
                NotePageDTO.self,
                from: Data(changed.utf8)
            )
        )
    }
}
~~~

**Chú ý về ví dụ:** Negative tests dùng JSONSerialization để xóa key required và Swift raw string literals cho thay giá trị có dấu nháy, tránh sai escape ký tự. Luôn assert dữ liệu sau mutation khác fixture gốc; nếu muốn độ chắc chắn cao hơn, dùng fixture JSON riêng hoặc một builder có kiểm tra shape. Không cần gọi API thật để tạo malformed JSON.

### 19.1. Test decoder missing/null bằng builder đáng tin cậy

~~~swift
func assertMissingRequiredNextCursorFails(
    _ validJSON: String
) throws {
    let data = Data(validJSON.utf8)
    var obj = try XCTUnwrap(
        JSONSerialization.jsonObject(with: data)
            as? [String: Any]
    )
    obj.removeValue(forKey: "next_cursor")
    let modified = try JSONSerialization.data(
        withJSONObject: obj
    )

    XCTAssertThrowsError(
        try JSONDecoder().decode(
            NotePageDTO.self,
            from: modified
        )
    )
}
~~~

Đối với JSON có nested fields, mutating `[String:Any]` có hạn chế type-safety nhưng test dễ rõ; cũng có thể dùng fixtures riêng. **Test content mới phải thực sự thay đổi**; nếu string-replace không khớp, không có bằng chứng về negative case.

## 20. iOS URLSession contract test bằng HTTP abstraction

Để kiểm method/path/headers/response và dễ dùng fake, tạo `HTTPTransport` protocol ở ranh giới mạng. Trong ứng dụng thật, `URLSession` là adapter; unit tests dùng fake deterministic. Đây là một lựa chọn khác với `URLProtocol`, không mâu thuẫn với nó.

~~~swift
import Foundation

protocol HTTPTransport {
    func send(
        _ request: URLRequest
    ) async throws -> (Data, HTTPURLResponse)
}

struct URLSessionTransport: HTTPTransport {
    let session: URLSession

    func send(
        _ request: URLRequest
    ) async throws -> (Data, HTTPURLResponse) {
        let (data, response) =
            try await session.data(for: request)

        guard let http = response as? HTTPURLResponse
        else {
            throw ClientProtocolError.notHTTP
        }
        return (data, http)
    }
}

enum ClientProtocolError: Error {
    case notHTTP
    case unexpectedStatus(Int)
    case wrongContentType
    case invalidResponse
}

struct FieldNotesSwiftClient {
    let transport: any HTTPTransport
    let baseURL: URL
    let sessionToken: String

    func getNotes(
        notebookID: String
    ) async throws -> DomainNotePage {
        let path = baseURL
            .appendingPathComponent("v1")
            .appendingPathComponent("notebooks")
            .appendingPathComponent(notebookID)
            .appendingPathComponent("notes")

        var components = URLComponents(
            url: path,
            resolvingAgainstBaseURL: false
        )
        components?.queryItems = [
            URLQueryItem(name: "limit", value: "20")
        ]

        guard let url = components?.url else {
            throw ClientProtocolError.invalidResponse
        }
        var request = URLRequest(url: url)
        request.httpMethod = "GET"
        request.setValue(
            "application/json",
            forHTTPHeaderField: "Accept"
        )
        request.setValue(
            "Bearer " + sessionToken,
            forHTTPHeaderField: "Authorization"
        )

        let (data, response) =
            try await transport.send(request)

        guard response.statusCode == 200 else {
            throw ClientProtocolError.unexpectedStatus(
                response.statusCode
            )
        }
        let mediaType = response.value(
            forHTTPHeaderField: "Content-Type"
        )?.split(separator: ";").first?
            .trimmingCharacters(in: .whitespaces)
            .lowercased()
        guard mediaType == "application/json" else {
            throw ClientProtocolError.wrongContentType
        }

        let dto = try JSONDecoder().decode(
            NotePageDTO.self, from: data
        )
        return try mapPage(
            dto,
            expectedNotebookId: notebookID
        )
    }
}
~~~

**Sườn học thuật:** còn thiếu cancellation/retry/auth refresh/error-body normalization/ETag/cache/size caps. `URL.appendingPathComponent` escape path components theo Foundation; đối với ID có ký tự phân tách đặc biệt cần test URL cụ thể và không tự nối raw string. `sessionToken` được giữ thành property để minh họa, production dùng **session provider** lấy credential scoped theo account và tránh token cũ sau logout.

### 20.1. XCTest với FakeTransport kiểm request outbound

~~~swift
import XCTest
import Foundation

struct FakeTransport: HTTPTransport {
    let stubData: Data
    let stubStatus: Int
    let onRequest: (URLRequest) -> Void

    func send(
        _ request: URLRequest
    ) async throws -> (Data, HTTPURLResponse) {
        onRequest(request)
        let response = HTTPURLResponse(
            url: request.url!,
            statusCode: stubStatus,
            httpVersion: "HTTP/1.1",
            headerFields: [
                "Content-Type": "application/json"
            ]
        )!
        return (stubData, response)
    }
}

final class FieldNotesSwiftHTTPTests: XCTestCase {
    func testRequestAndMapping() async throws {
        let fixture = """
        {
          "items": [{
            "id": "NOTE-204",
            "notebook_id": "F-204",
            "body": "Ghi chú",
            "updated_at": "2026-12-15T09:30:00Z",
            "revision": 17,
            "sync_state": "SYNCED"
          }],
          "next_cursor": null,
          "snapshot_revision": 17
        }
        """

        let fake = FakeTransport(
            stubData: Data(fixture.utf8),
            stubStatus: 200
        ) { request in
            XCTAssertEqual(
                request.httpMethod, "GET"
            )
            XCTAssertEqual(
                request.url?.path,
                "/v1/notebooks/F-204/notes"
            )
            XCTAssertEqual(
                URLComponents(
                    url: request.url!,
                    resolvingAgainstBaseURL: false
                )?.queryItems?.first?.value,
                "20"
            )
            XCTAssertEqual(
                request.value(
                    forHTTPHeaderField: "Accept"
                ),
                "application/json"
            )
            XCTAssertEqual(
                request.value(
                    forHTTPHeaderField: "Authorization"
                ),
                "Bearer test-token"
            )
        }

        let client = FieldNotesSwiftClient(
            transport: fake,
            baseURL: URL(
                string: "https://api.fieldnotes.example"
            )!,
            sessionToken: "test-token"
        )
        let result = try await client.getNotes(
            notebookID: "F-204"
        )
        XCTAssertEqual(result.notes.count, 1)
        XCTAssertEqual(
            result.notes[0].id, "NOTE-204"
        )
    }
}
~~~

**Test này không đi qua socket thật**; nó kiểm request builder và mapping. Để kiểm pipeline thực của Foundation HTTP, thêm `URLProtocol` custom protocol với session configuration trong mục tiếp theo.

## 21. URLProtocol: test URLSession behavior mà không gọi staging

`URLSessionConfiguration.protocolClasses` cho phép gắn custom `URLProtocol` subclass vào **foreground/ephemeral URLSession**, kiểm networking adapter mà không cần một backend thật. Dùng test-only URLProtocol để trả response, delay, lỗi transport và capture request.

~~~swift
import Foundation

final class StubURLProtocol: URLProtocol {
    // A minimal educational stub. Run serially and reset
    // between tests. For parallel tests, build an isolated,
    // synchronized per-test registry instead of static state.
    nonisolated(unsafe) static var handler:
        ((URLRequest) throws -> (HTTPURLResponse, Data))?

    override class func canInit(
        with request: URLRequest
    ) -> Bool {
        true
    }

    override class func canonicalRequest(
        for request: URLRequest
    ) -> URLRequest {
        request
    }

    override func startLoading() {
        guard let handler = Self.handler else {
            client?.urlProtocol(
                self,
                didFailWithError: URLError(
                    .resourceUnavailable
                )
            )
            return
        }

        do {
            let (response, data) = try handler(request)
            client?.urlProtocol(
                self,
                didReceive: response,
                cacheStoragePolicy: .notAllowed
            )
            client?.urlProtocol(
                self,
                didLoad: data
            )
            client?.urlProtocolDidFinishLoading(self)
        } catch {
            client?.urlProtocol(
                self, didFailWithError: error
            )
        }
    }

    override func stopLoading() {}
}
~~~

~~~swift
let configuration = URLSessionConfiguration.ephemeral
configuration.protocolClasses = [StubURLProtocol.self]

StubURLProtocol.handler = { request in
    let response = HTTPURLResponse(
        url: request.url!,
        statusCode: 500,
        httpVersion: "HTTP/1.1",
        headerFields: ["Content-Type": "text/html"]
    )!
    return (
        response,
        Data("<h1>Error</h1>".utf8)
    )
}

let session = URLSession(
    configuration: configuration
)
let transport = URLSessionTransport(session: session)
// Exercise FieldNotesSwiftClient with this transport,
// then reset StubURLProtocol.handler = nil in teardown.
~~~

**Các ràng buộc bắt buộc khi áp dụng:** static mutable `handler` trên là **test-only**; nếu suites chạy song song sẽ race/bleed giữa tests. Dùng registry có synchronization hoặc một fake transport instance riêng để có isolation. Apple lưu ý **không thể dùng custom URLProtocol subclasses cùng background sessions**; vì vậy background `URLSession` upload/download phải có integration/device tests riêng, không nói URLProtocol stub chứng minh background transfer. Chú ý policy ATS/TLS/redirect, URL cache và session configuration khi test trên runtime thật.

Nguồn: [Apple URLProtocol](https://developer.apple.com/documentation/foundation/urlprotocol), [URLSessionConfiguration.protocolClasses](https://developer.apple.com/documentation/foundation/urlsessionconfiguration/protocolclasses).

## 22. Hai cách mock iOS nên dùng cho việc gì?

| Kỹ thuật | Mạnh về | Giới hạn |
| --- | --- | --- |
| Fake `HTTPTransport` instance | Request builder, mapping, determinism, parallel tests | Không thực thi URLSession/network stack |
| Custom `URLProtocol` | URLSession request pipeline, headers, redirects/error injections trong URLSession hỗ trợ | Shared state nếu thiết kế kém; không dùng với background sessions |
| Local stub HTTP server | Real socket/TLS policies khi cấu hình | Cần process/network test infrastructure |
| Staging backend | Auth/provider implementation E2E | Nondeterministic, quota, deployments |
| Real physical device | OS session/background/cellular/Keychain behavior | Không thay fake faults và provider verification |

Một số framework mạng bên thứ ba (Alamofire, custom KMP bridge, SDK vendor) có adapters test riêng; contract semantics giữ nguyên: **capture outbound request và assert decoder/mapping**, rồi provider verification xác nhận phía bên kia.

## 23. Android ↔ iOS: chia sẻ điều gì, tách điều gì?

| Tầng | Có thể thống nhất | Cần test riêng |
| --- | --- | --- |
| API spec/consumer expectations | OpenAPI, JSON schema, HTTP contract | Kotlin/Swift JSON decoder behavior |
| Fixtures | Synthetic response/error/cursor cases | Platform-specific date parser |
| Domain semantics | Unknown sync state, revision, account scope | Domain model implementation |
| Error taxonomy | Unauthorized/forbidden/conflict/rate limit | Retrofit/OkHttp/URLSession adapters |
| Operation identity | Idempotency key, revision preconditions | Android work/Swift background transfer |
| Local persistence | No lost writes, consistent revision | Room/DataStore vs Core Data/SwiftData |
| CI provider verification | Contracts from Android/iOS release versions | Client build and test runners |
| Security policy | No cross-account data, minimal logs | Keystore/Keychain/OS permissions |
| Offline UX | Saved locally ≠ server synced | Lifecycle/scheduler/reconnect behavior |

Kotlin Multiplatform có thể chia sẻ một HTTP/domain layer giữa Android/iOS, nhưng **không vì thế loại bỏ** native lifecycle, permission, keychain/keystore, background URLSession hoặc UI integration tests. Flutter/React Native cũng cần kiểm plugin/native bridge và JSON behavior từng runtime.

### 23.1. “Một bộ fixtures” không có nghĩa hai clients đương nhiên giống nhau

Nếu Kotlinx Serialization bỏ unknown keys nhưng Swift custom decoder reject unexpected fields, cùng backend field mới có thể chỉ làm crash một nền tảng. Provider verification phải biết **consumer version và assumptions từng client**, hoặc có integration tests cả hai trên cùng fixtures, không báo “Android pass thì iOS chắc pass”.

## 24. OpenAPI contract: khai báo hợp đồng theo máy đọc được

Một fragment OpenAPI 3.1.x minh họa GET FieldNotes:

~~~yaml
openapi: 3.1.0
info:
  title: FieldNotes API contract (example)
  version: 1.0.0
paths:
  /v1/notebooks/{notebookId}/notes:
    get:
      operationId: getNotes
      parameters:
        - name: notebookId
          in: path
          required: true
          schema:
            type: string
        - name: limit
          in: query
          required: false
          schema:
            type: integer
            minimum: 1
            maximum: 100
            default: 20
      responses:
        "200":
          description: Note page
          content:
            application/json:
              schema:
                $ref: "#/components/schemas/NotePage"
        "401":
          description: Authentication required
        "403":
          description: Notebook not accessible
components:
  schemas:
    NotePage:
      type: object
      required:
        - items
        - next_cursor
        - snapshot_revision
      properties:
        items:
          type: array
          items:
            $ref: "#/components/schemas/Note"
        next_cursor:
          type: [string, "null"]
        snapshot_revision:
          type: integer
          minimum: 0
    Note:
      type: object
      required:
        - id
        - notebook_id
        - body
        - updated_at
        - revision
        - sync_state
      properties:
        id:
          type: string
          minLength: 1
        notebook_id:
          type: string
        body:
          type: string
        updated_at:
          type: string
          format: date-time
        revision:
          type: integer
          minimum: 1
        sync_state:
          type: string
        location:
          oneOf:
            - type: object
              required: [latitude, longitude]
              properties:
                latitude:
                  type: number
                  minimum: -90
                  maximum: 90
                longitude:
                  type: number
                  minimum: -180
                  maximum: 180
            - type: "null"
~~~

Lưu ý `sync_state` được khai báo string **chưa giới hạn enum** để cho phép forward-compatible unknown enum ở phía consumer; nếu contract muốn enum closed, ghi `enum` và lên kế hoạch phiên bản khi thêm giá trị. `format: date-time` có thể được schema tooling xem là annotation và không tự bảo đảm parser/khoảng UTC semantics; cần tests trên client/provider.

**Fragment không phải OpenAPI hoàn chỉnh production:** còn cần security schemes, status/error schemas, PATCH paths, ETag/If-Match, page ordering, JSON size limits và mô tả domain semantics. Với OpenAPI 3.0, biểu diễn nullable khác 3.1; **không copy `type:[string,"null"]` vào tool chỉ hỗ trợ 3.0 rồi hy vọng validation đúng**.

Nguồn: [OpenAPI Specification versions](https://spec.openapis.org/oas/), [OpenAPI 3.1](https://spec.openapis.org/oas/v3.1).

## 25. Consumer-driven contract với Pact: không dừng ở mock

Pact giúp consumer (Android, iOS hoặc một client khác) mô tả những **interactions cụ thể** mà nó cần từ provider. Consumer test tương tác với **mock server do Pact cung cấp** và tạo hợp đồng; provider verification chạy các interactions đó với **provider implementation**. Đây là khác biệt quan trọng so với một file JSON fixture do client tự viết.

~~~mermaid
flowchart LR
    AND["Android consumer tests"] --> PA["Android Pact artifact"]
    IOS["iOS consumer tests"] --> PI["iOS Pact artifact"]
    PA --> BROKER["Pact Broker / contract registry"]
    PI --> BROKER
    BROKER --> PV["Provider verification CI"]
    PV --> SVC["FieldNotes API (isolated test runtime)"]
    PV --> RES["Verification results by versions"]
    RES --> GATE["Compatibility / can-i-deploy gate"]
~~~

### 25.1. Consumer test gồm những gì?

Một interaction tiêu biểu:

~~~text
Consumer: fieldnotes-android 1.8
Provider: fieldnotes-api
Given:
  account test-A is authenticated
  notebook F-204 contains NOTE-204
Upon receiving:
  GET /v1/notebooks/F-204/notes?limit=20
  Accept: application/json
  Authorization header present (test credential)
Will respond:
  status=200
  Content-Type=application/json
  body.items is an array
  one item has id, notebook_id, body,
  updated_at, revision, sync_state
  next_cursor is present but nullable
  snapshot_revision is a nonnegative integer
~~~

Một consumer contract không nên cố định mọi trường chưa dùng: **quá khắt khe vào cả response** khiến provider thêm field là CI fail dù không ảnh hưởng client. Nhưng phải kiểm **những fields/headers có tác động đến business**, gồm owner/scope, ETag, revision, privacy-critical states. Matchers theo **type/regex/shape** có thể linh hoạt với dữ liệu synthetic provider tạo ra.

### 25.2. Hợp đồng tối thiểu minh họa (không dùng như Pact file hoàn chỉnh)

~~~json
{
  "consumer": {"name": "fieldnotes-android"},
  "provider": {"name": "fieldnotes-api"},
  "interaction_intent": {
    "provider_state": "A has NOTE-204 in F-204",
    "request": {
      "method": "GET",
      "path": "/v1/notebooks/F-204/notes",
      "query": {"limit": "20"}
    },
    "response": {
      "status": 200,
      "content_type": "application/json",
      "required_fields": [
        "items",
        "next_cursor",
        "snapshot_revision"
      ]
    }
  }
}
~~~

**Đây là JSON minh họa ý tưởng, không phải Pact specification JSON có thể nạp trực tiếp vào Pact Broker.** Khi triển khai, dùng Pact JVM/JS/Go/Rust/CLI hoặc tool hỗ trợ ngôn ngữ của dự án để phát contract artifact thật, thiết lập matchers và provider states theo Pact version đã pin.

### 25.3. Provider verification cần chạy với service thật

1. Consumer test ghi rõ request và expected response; phát contract.
2. Registry lưu contract gắn với **consumer name/version/branch**.
3. Provider CI tải contracts liên quan các phiên bản Android/iOS đang được hỗ trợ.
4. Provider được chạy **local/ephemeral CI**; DB/stores/đối tác external được seed hoặc stub có kiểm soát.
5. Provider state như “A có F-204” được dựng trước interaction, không phụ thuộc DB staging của một tester.
6. Pact verifier gửi đúng request và kiểm response thực của provider.
7. Verification result gắn với **provider version**. Gate deployment kiểm tính tương thích với consumers cần hỗ trợ.
8. Nếu fail do thiếu field/status khác, dừng deploy hoặc thay đổi có chiến lược compatible rollout.

Nguồn: [Pact — How Pact works](https://docs.pact.io/getting_started/how_pact_works), [Verifying Pacts](https://docs.pact.io/getting_started/verifying_pacts), [Provider verification](https://docs.pact.io/provider).

### 25.4. “Provider test pass” có thể bị giả an toàn thế nào?

Nếu mock/provider state setup **không chạy code serialization thực mà production dùng**, test vẫn có thể pass trong khi API route thật lỗi. Provider verification phải đi qua **routing/serialization/middleware quan trọng** của service, stub external dependencies theo policy, và kiểm một số E2E staging thật để bắt DB/schema/auth configuration drift. Không mock toàn bộ HTTP handler thành “trả file expected”.

### 25.5. Nhiều consumers nhiều phiên bản

Android 1.8 có thể đang dùng `updated_at`, iOS 1.9 đã chấp nhận field mới; provider 2.0 không thể chỉ verify latest Android 2.0. Pact Broker/version policy phải giữ contracts của các consumer releases còn trong support window. Việc “mobile app được phát hành” khác “server có thể deploy thay đổi bất kỳ lập tức”.

## 26. Provider state: seed data và authentication phải deterministic

“Given user A has note NOTE-204” là một **điều kiện test**, không phải dữ liệu production. Có vài cách thiết lập:

| Phương án | Ưu điểm | Rủi ro |
| --- | --- | --- |
| Test DB riêng, seed rows | Test serialization/queries thật | Migration/setup cost |
| In-memory repository adapter | Nhanh, kiểm HTTP/service layer | Không bắt DB query bug |
| Test fixtures qua provider state endpoint | Tích hợp Pact dễ | Endpoint phải test-only, có ACL |
| Mock external dependencies | Kiểm service independent | Chưa bắt lỗi external SDK |
| Staging deployment seeded | Tăng confidence E2E | Flaky, shared mutable state |

### 26.1. Seed không nên lấy “sẵn data trên máy tester”

Nếu test phụ thuộc `test-A` đã từng tạo NOTE-204 ở staging, một người xóa note sẽ làm contract fail dù server vẫn đúng. Provider state setup phải **tạo/reset đúng data**, ideally per test transaction/namespace. Test provider không được gọi API production để “đảm bảo có ghi chú”, gây PII/cost/risk.

### 26.2. Authentication là một phần hợp đồng có ngữ cảnh

- Consumer contract có thể kiểm **Authorization header có đúng scheme**, không hardcode real bearer token.
- Provider verification có thể cấp **test token hợp lệ theo test auth mode**, hoặc stub auth identity sau routing; không disable authorization vào production code.
- Phải kiểm 401 khi token thiếu/hết hạn và 403/404 khi B truy cập note A bằng integration/security tests riêng.
- Không giả `200` bằng cách bỏ middleware security khi ở CI; một contract test không có auth semantics sẽ tạo lỗ hổng confidence.

### 26.3. Scope của hợp đồng nên phù hợp tốc độ thay đổi

Nếu app chỉ cần `id`/`revision`/`next_cursor` để phân trang và lưu, match fields đó và semantics cần thiết, không pin timestamp thực/dòng mô tả không liên quan. Tuy nhiên **việc bỏ một field authorization/retention policy mà client đang dựa vào** sẽ gây tác động; không làm hợp đồng quá yếu chỉ để luôn xanh.

## 27. Contract trong quy trình phát hành mobile và backend

Một quy trình CI tương thích nhiều bản client:

~~~text
Mobile PR (Android and iOS):
  run DTO/mapper tests
  run HTTP client consumer tests
  publish contract from actual client expectations
  record consumer app version/build, branch, tag

Backend PR:
  run provider unit/integration tests
  start provider test runtime with deterministic states
  retrieve active consumer contracts
  verify every supported interaction
  publish provider verification results
  block breaking response/request changes

Pre-deploy provider:
  ask compatibility gate for target provider version
  compare against active mobile releases
  rollout with metrics for decode errors/HTTP failures

Mobile release candidate:
  run latest mobile version against compatible provider
  test older supported build during transition
  verify offline cache migration and failure UX

Post-deploy:
  monitor client-side mapping failures,
  unexpected statuses and contract drift
~~~

### 27.1. Có cần dùng cả OpenAPI và Pact?

- Team nhỏ, một mobile client, backend cùng repository: OpenAPI codegen/validation + shared golden fixtures + backend API integration có thể đủ khi có ownership rõ.
- Nhiều consumers deploy độc lập, server đổi thường xuyên: consumer-driven contracts và provider verification thường đem lại giá trị cao.
- Nếu backend dựa GraphQL/gRPC, dùng contracts/types/schema evolution và integration test phù hợp giao thức; **không áp nguyên HTTP/JSON rules** vào binary Protobuf/gRPC mà không xét wire compatibility.

**Không biến Pact/OpenAPI thành nghi lễ:** nếu generated contract không được verify trước deploy backend, chỉ publish artifact tạo ra cảm giác an toàn giả.

### 27.2. “can-i-deploy” không phải kiểm thử runtime mới

Một compatibility gate dùng dữ liệu các verification results giữa consumer/provider versions; nếu chưa verify đúng provider version hoặc thiếu matrix, nó không thể suy phép màu rằng deploy sẽ an toàn. Cần biết app releases nào còn support, version nào đang production và kết quả test nào áp vào chúng.

## 28. Golden fixtures và biến đổi kiểm thử có hệ thống

**Golden fixture** là JSON mẫu có kỳ vọng ổn định, được dùng qua unit/HTTP/provider tests khi thích hợp. Nhưng một fixture vẫn là **một điểm**: phải kiểm các biến thể data.

### 28.1. Tạo các nhóm fixtures thay vì sao chép JSON 50 lần

~~~text
fixtures/
  note_page_valid.json
  note_page_empty.json
  note_page_unknown_field.json
  note_page_unknown_sync_state.json
  note_page_missing_id.json
  note_page_missing_next_cursor.json
  note_page_null_items.json
  note_page_invalid_timestamp.json
  note_page_duplicate_ids.json
  note_page_cross_notebook.json
  note_page_revision_wrong_type.json
  note_page_location_out_of_bounds.json
  http_401_problem.json
  http_409_revision_conflict.json
  http_429_rate_limit.json
~~~

Đây là **sơ đồ file fixture khái niệm**, không yêu cầu tạo file phụ; nhiệm vụ worker này chỉ ghi đúng Markdown được giao.

### 28.2. Mutation phải kiểm điều kiện “đã đột biến thật”

~~~text
Given valid JSON fixture F,
  mutate path items[0].revision to JSON string "17"
  assert fixture M != F
  assert M has one deliberate mutation
  decode M using the production decoder config
  expect classified contract failure

Given valid fixture F,
  add unknown field privacy_level="PRIVATE"
  decode using shipped client config
  expect success if documented forward compatible
~~~

Không test failure bằng string replace mà không check replacement matched; nếu source fixture format đổi whitespace, test có thể âm thầm không còn kiểm negative case.

### 28.3. Property-based tests / fuzzing

Khi schema có nested objects/cursors/IDs, sinh nhiều variants có constraints:

- Required field removed/duplicated key; JSON parser behavior với duplicate object keys cần policy.
- Null vs missing, numeric boundary `Int64.MAX_VALUE`/overflow, negative revisions.
- UTF-8 multi-byte body/ID, escaped quotes, control characters, emojis.
- Length/budget: 10,000 notes, 5 MB text, very deep object, oversized array.
- Cursor loops và duplicate items across pages.
- Date round-trip với offsets, fractional seconds, DST transitions.
- Optional location và out-of-range lat/lon.

**Fuzzing không thay semantic oracle**: nếu test chỉ assert “no crash” thì một parser trả `[]` cho mọi input vẫn có thể pass. Cần assert error class và “không ghi đè dữ liệu tốt bằng dữ liệu sai”.

### 28.4. Snapshot test: dùng ở đâu?

Golden snapshot cho **serialization format** hữu ích khi request body cần ổn định; nhưng đừng pin cả server response có trường không được client dùng. Nếu server thêm field hợp lệ, snapshot full-object có thể fail không cần thiết; dùng schema/consumer matchers và targeted invariants.

## 29. Hợp đồng offline-first: lỗi parse không được xóa dữ liệu local

FieldNotes lưu ghi chú trong Room/SQLite hoặc SwiftData/Core Data cho offline mode. Dữ liệu từ server là **input chưa được xác minh về mặt domain**, không thể xóa local chỉ vì parse fail.

### 29.1. Quy trình áp một page vào cache

~~~text
1. Receive HTTP 200, verify content type/status.
2. Decode entire response into DTO.
3. Validate all required fields and domain invariants.
4. Validate account/notebook ownership and cursor chain.
5. Build domain notes + revisions + ordered page metadata.
6. Begin local database transaction.
7. Upsert by server IDs/revisions using merge policy.
8. Do not delete unseen notes from a partial page.
9. Commit; update sync checkpoint only after success.
10. Emit UI state from local DB; store lastSyncAt.
~~~

Nếu JSON malformed giữa trang, **không commit 3 notes đầu rồi mất 7 notes sau** trừ khi product có explicit per-item partial acceptance policy. Khi response chỉ là trang 1, không kết luận notes vắng mặt đã bị xóa; xóa cần tombstone/deletion feed hoặc full authoritative snapshot theo contract.

### 29.2. Test mạng có ACK mất

~~~text
t0 User edits NOTE-204 offline, operationId=OP-204.
t1 Client PATCH sent with If-Match and Idempotency-Key.
t2 Server commits revision 18.
t3 Network loses HTTP 200 ACK.
t4 App retries OP-204 after reconnect.
t5 Server recognizes same operation; returns original result.
t6 Client persists verified ACK and revision 18.
~~~

Contract tests cần assert **request ID ổn định, response revision/status**, cùng một local operation không bị nhân đôi. Nếu backend chưa hỗ trợ idempotency, không được retry mutation một cách vô điều kiện; cần read-after-write/operation status hoặc quy trình reconcile.

### 29.3. Stale account response race

~~~text
10:00 Account A requests GET /notes/F-204.
10:01 A logs out; B logs in.
10:02 HTTP response for A arrives.
Wrong: overwrite current B local note list with A page.
Correct: compare request's accountScope/sessionGeneration
         before commit, quarantine/discard A response.
~~~

Mapper unit test kiểm `notebook_id`, nhưng **không tự biết account hiện hành**. Repository/app service cần account-scoped validation và cancellation/commit guard. Đây là **business contract** của offline client, cần test ngoài HTTP wire schema.

## 30. Lỗi hợp đồng và bảo mật: không biến chúng thành false success

| Đầu vào/lỗi | Cách phản hồi an toàn | Không nên làm |
| --- | --- | --- |
| JSON thiếu field required | Contract failure, cache giữ data tốt | `emptyList` rồi overwrite DB |
| Unknown sync state | Mark unknown, conservative actions | Map thành SYNCED |
| Location out-of-range | Mapper error, không persist vị trí sai | Clamp silently rồi upload |
| HTTP 401 | Refresh single-flight/reauth scoped | Retry mọi request với account B |
| HTTP 403 | Denied, redacted UI | Hiển thị cached private data từ A |
| HTTP 409/412 | Conflict UX/merge policy | Ghi đè server version |
| HTTP 429/503 | Bounded retry/Retry-After | Busy loop |
| Error body HTML | Classify HTTP status | Parse thành NotePage |
| 200 body thiếu Content-Type | Protocol error theo contract | Giả JSON bất kể source |
| 304 nhưng cache không có | Re-fetch unconditional theo policy | Báo empty note list |
| 200 page duplicate IDs | Validate, quarantine | Last duplicate wins vô điều kiện |
| Pagination cursor cycle | Stop/report | Vòng lặp vô hạn |
| Unknown auth role/entitlement | Fail-closed | Grant default true |
| Remote image URL do API trả | Validate allowlist/request policy | Fetch arbitrary private IP |
| Redirect cross-origin | Kiểm token forwarding | Gửi Authorization mọi host |
| JWS/payment fields sai | Separate store verification | Coi JSON API là proof payment |
| Invalid UTF-8/oversized JSON | Bounded parse/network failure | OOM/app crash |

### 30.1. Đừng log raw response bodies khi có lỗi parse

Khi nhận `MappingFailure.invalidTimestamp`, log endpoint, app version, server contract version, JSON path/field name, error category, trace ID (redacted) và size bucket nếu cần. **Không** ghi note body, access token, email, GPS, signed URLs hoặc purchase tokens. Crash reporters thường thu thập stack/context tự động; kiểm data minimization và retention.

### 30.2. Không tin `isAuthorized=true` của response làm server authorization

Mobile có thể dùng response để điều khiển UI, nhưng mọi API truy cập thực phải kiểm auth/tenant server-side. Contract test có thể assert response không chứa note B; **security integration tests** còn phải gửi request trái quyền và xác nhận provider không tiết lộ dữ liệu dù client bypass UI.

## 31. Quan sát contract drift trong production

Một khi app mobile đã phát hành, không thể chạy lại hàng nghìn tests trên mọi thiết bị người dùng. Cần **telemetry nhận biết compatibility drift**:

| Metric | Ý nghĩa | Phạm vi an toàn |
| --- | --- | --- |
| `api_contract_decode_failures_total` | JSON/required type fail | Route + client version, no body |
| `api_mapper_invalid_fields_total` | Domain validation fail | Field/error category |
| `unexpected_http_status_total` | Provider trả status ngoài hợp đồng | Status + route |
| `unknown_enum_seen_total` | Provider thêm enum mới | Field + hashed/allowlisted code |
| `cache_fallback_activated_total` | Đã giữ local data do lỗi | Số lượng, không IDs cá nhân |
| `pending_sync_age_p95` | Hậu quả contract lỗi lên offline | Time bucket |
| `provider_verification_failures` | Backend CI contract fail | Consumer/provider versions |
| `schema_diff_breaking_count` | Dự báo breaking changes | CI events |
| `account_scope_reject_total` | Chặn response sai account | Không gửi email/PII |
| `http_429_retry_budget_exhausted` | Throttle chưa được xử lý | Route, client version |

### 31.1. Tách lỗi client và lỗi provider

Không thể chỉ nhìn một lỗi `DecodingError.keyNotFound` mà khẳng định backend sai: có thể mobile config sai, custom date formatter không phù hợp, caching proxy dùng response cũ hoặc server chạy version lệch. Triage theo **request correlation ID, client build, provider build, schema version, raw metadata đã an toàn, status/media type**, rồi tái hiện bằng synthetic fixture trước khi thay code.

### 31.2. Contract drift là release risk, không phải chỉ là log warning

Nếu 3% app Android 1.8 fail decode vì backend đã bỏ `updated_at`, cần rollback/dual-field response/feature flag theo khả năng; không đợi người dùng nâng cấp mới. Một CI “latest mobile only” thường bỏ sót những phiên bản cũ còn dùng. Xác định support window và monitor runtime distributions.

## 32. Case Study: một thay đổi backend làm hai app lệch nhau

### 32.1. Hệ thống và hợp đồng trước thay đổi

~~~text
App: FieldNotes
Account: test-A
Notebook: F-204
Note: NOTE-204
API: GET /v1/notebooks/F-204/notes?limit=20
Original serverRevision: 17
Original updated_at: 2026-12-15T09:30:00Z
Android consumer: v1.8, Kotlinx Serialization
iOS consumer: v1.9, Swift Codable
Offline: local note and outbox
Backend provider: v2.0 candidate
~~~

Đây là **fixture giả định cố định** để kiểm logic. Những ca A–I bên dưới là **những nhánh độc lập xuất phát từ cùng baseline**, không phải một lịch sử thay đổi liên tiếp. Không cộng dồn `revision`/status hoặc suy server đã xử lý các nhánh trước đó.

### 32.2. Baseline response và kết quả

~~~json
{
  "items": [
    {
      "id": "NOTE-204",
      "notebook_id": "F-204",
      "body": "Kiểm tra khu vực A",
      "updated_at": "2026-12-15T09:30:00Z",
      "revision": 17,
      "sync_state": "SYNCED",
      "location": null
    }
  ],
  "next_cursor": null,
  "snapshot_revision": 17
}
~~~

- Android `wireJson` decode được, mapper tạo `Note` với revision 17.
- iOS `NotePageDTO` decode được, mapper tạo domain note cùng instant.
- Provider verification kiểm status 200, đúng fields/types, required nullable `next_cursor`.
- Repo chỉ ghi dữ liệu đã validate vào cache của account `test-A`.
- UI có thể hiển thị NOTE-204, nhưng **không** suy một test 200 JSON là đã kiểm upload/camera/background work.

### 32.3. Nhánh A — Thêm field mới có tính additive

Backend v2.0 thêm vào từng note:

~~~json
{
  "privacy_level": "PRIVATE"
}
~~~

Khi vẫn giữ các fields baseline, Kotlin `ignoreUnknownKeys=true` và Swift synthesized `Decodable` chỉ đọc `CodingKeys` đã khai báo nên cả hai **có thể** parse được. Consumer contract nếu chỉ match fields cần dùng vẫn pass.

**Nhưng:** nếu `privacy_level` mang ý nghĩa security mới, app cũ không hiểu không được tự cấp quyền hoặc bỏ redaction. Backend phải có chính sách bảo mật không phụ thuộc app cũ tự hiểu flag mới. “Decoder không crash” không bằng “feature behavior hoàn toàn tương thích”.

### 32.4. Nhánh B — Bỏ `next_cursor` khi backend cho là null không cần gửi

~~~json
{
  "items": [],
  "snapshot_revision": 17
}
~~~

- Android `@Required nextCursor`: missing → decode error.
- iOS custom `init(from:)`: `contains(.nextCursor)` false → keyNotFound.
- Provider Pact/OpenAPI validation phải fail vì field required bị thiếu.
- Repository **không** biến lỗi này thành “sổ tay trống” rồi xóa local notes.
- Hướng sửa: backend giữ `"next_cursor":null` hoặc change contract có chiến lược; không sửa từng app cũ rồi hy vọng họ update tức thì.

### 32.5. Nhánh C — Đổi `revision` thành chuỗi

~~~json
{
  "revision": "17"
}
~~~

Nếu backend lỡ serialize bằng `toString()`, kiểu wire thay `integer` → `string`. Kotlinx Serialization/Swift Decodable dựa type chặt sẽ reject. Hướng sửa là restore JSON integer contract hoặc đổi API version có migration; **không nên bật ép kiểu chung để nuốt lỗi** vì sẽ che cả những data invalid khác.

### 32.6. Nhánh D — Thêm sync state mới

~~~json
{
  "sync_state": "LOCKED"
}
~~~

Kotlin/Swift mapper trả `Unknown("LOCKED")`; không coi unknown là Synced và không upload mutation của note khi thiếu authorization/verification. JSON parsing có thể pass nhưng business behavior vẫn cần **test fail-closed**. Nếu backend thêm `LOCKED` mà client cũ phải hiểu ngay để bảo vệ dữ liệu, provider rollout cần hỗ trợ backward compatibility/server enforcement.

### 32.7. Nhánh E — Timestamp đổi representation

~~~json
{
  "updated_at": 1797327000000
}
~~~

Đổi string có timezone thành JSON number epoch milliseconds làm decoder cũ lỗi. Ngay cả nếu provider tiếp tục trả string nhưng bỏ `Z`, client có thể hiểu local time khác nhau. Contract tests kiểm **exact instant** và ISO offset, không chỉ regex “trông giống ngày”.

### 32.8. Nhánh F — Local edit bị conflict revision

User offline sửa NOTE-204 theo revision 17. Server đã có revision 19 từ thiết bị khác, trả:

~~~http
HTTP/1.1 412 Precondition Failed
Content-Type: application/problem+json

{
  "type": "https://api.fieldnotes.example/problems/revision",
  "title": "Revision conflict",
  "status": 412,
  "code": "REVISION_CONFLICT",
  "server_revision": 19
}
~~~

- Client map thành `RevisionConflict(serverRevision=19)`.
- Giữ local draft chưa đồng bộ và operation ID trong outbox.
- UI có thể yêu cầu review/merge hoặc tự động merge theo policy.
- Không thay local revision thành 19 và đánh `SYNCED` trước khi có quyết định/ACK thật.
- Server phải giữ semantic của `If-Match`/status code đúng hợp đồng; nếu server dùng `409` thay `412` thì cả client và provider contracts phải thống nhất.

### 32.9. Nhánh G — HTTP success ACK bị mất

Server commit edit revision 18 nhưng HTTP 200 mất trên đường. Client retry **cùng `Idempotency-Key: OP-204`** khi backend contract hỗ trợ; backend trả kết quả idempotent cũ, không tạo revision 19 vô căn cứ.

Cần test ở hai phía:
- Client: operation ID bền, không tạo ID mới khi retry, response mapping đúng.
- Provider: idempotency ledger thực thi một logical mutation, replay trả response nhất quán.
- Repository: persist `ACKED` rồi mới bỏ pending item; nếu client bị kill giữa chừng, không mất operation.

### 32.10. Nhánh H — User đổi account khi response đang bay về

Response dành cho `test-A/F-204` tới sau khi `test-B` đăng nhập. HTTP payload có thể hợp lệ về schema, nhưng **không được ghi vào cache đang thuộc B**. Account-scoped transaction guard ở repository/server adapter cần được test, không dùng “UI đang hiển thị account B” làm ownership decision.

### 32.11. Nhánh I — Conditional GET trả 304

Client gửi `If-None-Match: "notes-F-204-r17"`, backend trả `304 Not Modified` và không có JSON body. Nếu local cache của đúng account F-204/ETag r17 tồn tại, dùng cache. Nếu cache đã bị xóa hoặc thuộc B, phải **fetch unconditional lại** hoặc state lỗi phù hợp, không trả empty list rồi xóa notes.

### 32.12. Bảng quyết định của case

| Nhánh | Decode JSON | Mapper/domain | Provider contract | Kết quả đúng |
| --- | --- | --- | --- | --- |
| Baseline | Pass | Pass | Pass | Note revision 17 |
| A thêm field | Pass theo decoder ví dụ | Pass có điều kiện security | Pass khi matcher phù hợp | Không crash, không lộ data |
| B bỏ next_cursor | Fail | Không chạy | Fail | Giữ cache, sửa provider |
| C revision string | Fail | Không chạy | Fail | Không ép kiểu âm thầm |
| D enum LOCKED | Pass | Unknown | Có thể pass về shape, cần semantic test | Fail-closed |
| E timestamp number | Fail | Không chạy | Fail | Reject/migrate explicit |
| F 412 conflict | Không decode NotePage | Error mapper | Pass nếu declared | Giữ draft, resolve conflict |
| G ACK lost | Không có response đầu | Idempotent retry | Cần backend integration | Một logical update |
| H account switch | JSON có thể pass | Guard ở repo | Bảo mật/semantic test | Không ghi dữ liệu A vào B |
| I HTTP 304 | Không có JSON body | Cache selection | Pass khi declared | Dùng đúng scoped cache |

## 33. Ma trận hồi quy 60 ca cho API client và mapping

Quy ước: **U** = mapper/domain unit, **H** = HTTP adapter test với fake server/transport, **V** = provider verification/OpenAPI validation, **I** = integration/security/offline end-to-end; một case có thể có nhiều tầng **bổ sung**.

| ID | Tình huống | Tầng | Expected |
| --- | --- | --- | --- |
| TC01 | Valid NOTE-204 response | U+H+V | DTO/domain đúng |
| TC02 | `items=[]` và cursor null | U+V | Empty success hợp lệ |
| TC03 | Thiếu `items` | U+V | Reject |
| TC04 | `items=null` | U+V | Reject |
| TC05 | `items="[]"` | U+V | Wrong type |
| TC06 | Thiếu `id` | U+V | Missing required |
| TC07 | `id=12` | U+V | Không ép string |
| TC08 | `id=""` | U | Invalid domain ID |
| TC09 | `id="000204"` | U | Giữ nguyên leading zeros |
| TC10 | Thiếu `notebook_id` | U+V | Reject |
| TC11 | Trả notebook khác F-204 | U+I | Reject/owner guard |
| TC12 | `updated_at` thiếu | U+V | Reject |
| TC13 | Timestamp UTC với Z | U | Parse instant chuẩn |
| TC14 | Timestamp +07:00 cùng instant | U | Cùng Date/Instant |
| TC15 | Timestamp không timezone | U+V | Reject nếu không theo contract |
| TC16 | Epoch millis thay ISO string | U+V | Breaking change |
| TC17 | `revision="17"` | U+V | Wrong type |
| TC18 | `revision=-1` | U | Domain validation fail |
| TC19 | `revision` vượt Int64 | U+V | No overflow/silent clamp |
| TC20 | Unknown JSON key mới | U+H+V | Forward compatibility nếu policy cho |
| TC21 | Unknown enum `LOCKED` | U+I | Unknown, fail-closed |
| TC22 | Location null | U | Domain nil đúng |
| TC23 | Location missing | U+V | Optional, pass |
| TC24 | Lat 123.0 | U | Reject invalid coordinate |
| TC25 | Missing `next_cursor` | U+V | Reject required nullable |
| TC26 | Explicit `next_cursor=null` | U+V | Pass/no next page |
| TC27 | Empty next cursor | U | Reject theo FieldNotes contract |
| TC28 | Duplicate note IDs một page | U | Reject/quarantine |
| TC29 | Cursor cycle nhiều trang | U+H | Stop with error, không endless loop |
| TC30 | Page 1 chưa có notes page 2 | U+I | Không xóa unseen local data |
| TC31 | HTTP GET correct path/query | H+V | Exact method/route/params |
| TC32 | ID chứa dấu % hoặc slash | H | Correct path segment encoding |
| TC33 | Missing Authorization header | H+V | Client sends auth, provider denies |
| TC34 | Account A token dùng cho B note | H+I | No cross-account write |
| TC35 | Accept/Content-Type đúng | H+V | Correct media negotiation |
| TC36 | 200 response text/html | H | Protocol error |
| TC37 | 200 empty body | H | Protocol error |
| TC38 | 204 No Content | H+V | No JSON decode, endpoint policy |
| TC39 | 304 + valid scoped ETag cache | H+I | Return cached resource |
| TC40 | 304 + missing/wrong-user cache | H+I | Unconditional re-fetch / safe error |
| TC41 | 401/auth expired | H+I | Single-flight refresh/reauth |
| TC42 | 403 forbidden | H+I | Deny/redact |
| TC43 | 409 app-specific conflict | H+V | Correct error taxonomy |
| TC44 | 412 If-Match mismatch | H+V | Keep local draft |
| TC45 | 422 validation error | H+V | Field error, no infinite retry |
| TC46 | 429 Retry-After numeric/date | H+V | Bounded backoff |
| TC47 | 500/503 malformed error HTML | H | Classified HTTP failure |
| TC48 | API timeout before body | H | Retry according to operation |
| TC49 | Server ACK lost after PATCH commit | H+I | Same idempotency key |
| TC50 | PATCH body-only omits location | U+H+V | No location mutation |
| TC51 | PATCH explicit null location | U+H+V | Clear request encoded |
| TC52 | If-Match ETag exact value | H+V | No locally fabricated ETag |
| TC53 | Out-of-order revisions | U+I | No older overwrite |
| TC54 | Provider renames field snake→camel | V | Breaking detected |
| TC55 | Provider adds optional field | U+V | Compatible where promised |
| TC56 | Provider removes required field | V | Deployment gate fail |
| TC57 | Android 1.8 vs provider v2.0 | V | Legacy contract compatible |
| TC58 | iOS 1.9 vs provider v2.0 | V | Legacy contract compatible |
| TC59 | Consumer contract matches provider mock only | V | Not sufficient until real verify |
| TC60 | JSON parse error during offline sync | U+I | Existing local note kept |

### 33.1. Ưu tiên rủi ro, không chỉ tỉ lệ case pass

Những ca **TC34, TC42, TC49, TC53, TC56 và TC60** có thể là release blockers vì liên quan quyền riêng tư, integrity hoặc mất dữ liệu. Một report 59/60 pass chưa đủ cho phép deploy nếu TC34 fail account isolation. Các lỗi schema minor mới (TC20/TC55) cũng có thể phải block nếu field mới thay semantic security.

### 33.2. Điều mỗi tầng chứng minh

- **U:** decode/map/encode đúng trên local fixtures, không chứng minh provider thật.
- **H:** HTTP request and response adapter dùng được với mock, chưa chứng minh provider production.
- **V:** provider hiện tại đáp ứng hợp đồng consumer phiên bản đã chọn, chưa thay E2E security/offline/device.
- **I:** end-to-end account/DB/transport behavior, nhưng không bao phủ mọi schema mutation nếu chỉ test happy path.

## 34. Anti-patterns hay gặp khi viết contract tests

| Anti-pattern | Hậu quả | Cách sửa |
| --- | --- | --- |
| Chỉ có snapshot JSON happy path | Bỏ thiếu/null/wrong-type cases | Test matrix positive/negative |
| Mobile mocks và backend tests dùng dữ liệu không liên quan | Hợp đồng thực drift | Shared spec/verified consumer contracts |
| Contract test chỉ assert HTTP 200 | Field missing/status semantic bị bỏ | Assert request+response+mapped domain |
| Contract test mock toàn provider | Không kiểm provider code thật | Provider verification ở server runtime |
| Pact artifact được publish nhưng không verify | Tưởng pipeline xanh là deploy an toàn | CI gate consumer/provider versions |
| Chỉ verify latest client | App cũ crash sau backend deploy | Active release version matrix |
| Pin mọi response fields bằng snapshot exact | Backend thêm field vô hại làm CI fail | Minimal consumer matchers |
| Match response quá lỏng, chỉ check `items` tồn tại | Không bắt required semantic fields | Specify used fields/invariants |
| Dùng DTO làm domain model trực tiếp | Field rename lan toàn app | Transport/mapper/domain separation |
| Mapper `getOrElse(emptyList())` khi parse lỗi | Xóa/ẩn ghi chú local | Explicit contract failure |
| Unknown enum map thành SYNCED/PAID | Cấp sai quyền | Explicit Unknown, fail-closed |
| Ignore all type errors bằng coercion | Che backend breaking change | Strict required types |
| Bỏ `@Required` cho nullable required field | Missing field im lặng thành null | Test presence semantics |
| Swift `decodeIfPresent` cho required-but-nullable | Missing và null bị gộp | Check `contains` |
| `updated_at` parse theo device timezone | Sai giờ/sort/conflict | ISO instant + timezone tests |
| ID convert thành Int | Mất leading zeros | Opaque string |
| Tiền dùng Double cho sổ cái | Rounding drift | Integer minor units/Decimal |
| Bỏ pagination cursor errors | Vòng lặp và duplicate data | Opaque cursor + cycle tests |
| HTTP 204/304 decode như JSON | Decode error hoặc mất cache | Status-specific path |
| HTTP 401 tự chuyển sang account khác retry | Rò dữ liệu | Scoped auth/session guard |
| 409/412 coi là 500 retry | Ghi đè conflict, traffic storm | Conflict reconciliation |
| 429 Retry-After xem như milliseconds | Retry sai thời gian | RFC seconds/date parse |
| PATCH không phân biệt omitted/null | Không xóa được location hoặc vô tình xóa | Request-specific DTO/JSON builder |
| Tự chế ETag từ revision | Conditional request sai | Persist server ETag |
| Mỗi retry mutation tạo operation ID mới | Duplicate remote operations | Durable idempotency key |
| Thêm field mới mặc định luôn an toàn | Client strict decoder crash | Test actual shipped config |
| JSON Schema pass coi là authorization pass | Data A lộ cho B | Server auth/tenant tests |
| Test sử dụng production token | Secrets/PII leak | Synthetic test credentials |
| Test HTTP với `URLProtocol` rồi bảo background upload verified | URLProtocol không dùng với background sessions | Device/background integration |
| Hardcode static URLProtocol handler chạy parallel | Cross-test leakage/flaky | Isolated transport/registry |
| UI test lần lượt click 100 bước để bắt type mismatch | Chậm và khó debug | Mapper/HTTP tests sớm |
| Mọi test gọi staging live | Flaky do shared mutable data | Deterministic provider states |
| Invalid JSON được persist một phần | Partial corrupted local DB | Validate entire page then transaction |
| Log full response body khi decode fail | Lộ note body/tokens | Redacted telemetry |
| Thấy 100% coverage nghĩ contract không thể vỡ | Mock assumptions chưa được provider kiểm | Provider verification + E2E smoke |

### 34.1. Test thường xanh giả vì fixture không đổi

Một test như `assertNotNull(client.getNotes())` với fake server trả object hardcoded có thể luôn xanh dù actual server đã đổi `items` thành `results`. Muốn phát hiện contract gap, provider CI phải replay hợp đồng **được tạo từ consumer behavior**, và consumer version cũ phải nằm trong phạm vi verify.

### 34.2. Tương thích về shape chưa chắc tương thích về business

`status="LOCKED"` là string hợp schema, nhưng nếu app cũ bỏ qua nó thì offline sync có thể vi phạm policy. Khi thêm giá trị mới cho trường ảnh hưởng quyền/dữ liệu, cần **semantic rollout plan**, không chỉ bật ignore unknown keys.

## 35. Bài tập thực hành A–Z

Trừ nơi ghi rõ, mỗi bài dùng hợp đồng FieldNotes ở mục 4–5 và fixtures ở mục 32. **Mỗi tình huống biến đổi là một nhánh độc lập từ baseline**; không cộng dồn `revision`, `HTTP status` hoặc cache từ bài trước. Hãy nêu **tầng kiểm thử, input/expected và lý do**.

### Bài A — Hợp đồng không chỉ là JSON

Client GET ghi chú, backend trả đúng body nhưng HTTP 200 thiếu `Content-Type` và client gửi nhầm account token. Hai lỗi thuộc những phần nào của hợp đồng? Mapper unit tests có bắt được không?

### Bài B — DTO vs domain

Vì sao không để SwiftUI/Compose dùng trực tiếp `NoteDto.updatedAt:String`, `revision:Long` và `syncState:String`? Nêu ba invariants mapper nên kiểm.

### Bài C — Required but nullable

Field `next_cursor` có `type:[string,null]` và nằm trong `required`. So sánh hai response: (1) `"next_cursor":null`, (2) không có `next_cursor`. Android `@Required` và Swift `contains` cho kết quả thế nào?

### Bài D — Kotlin unknown key

Kotlin `Json { ignoreUnknownKeys = false }` nhận thêm `privacy_level`. Dự đoán kết quả. Muốn hỗ trợ additive field cần thay gì và có rủi ro semantic nào?

### Bài E — Unknown enum

Backend trả `sync_state="LOCKED"` trong khi app chỉ biết SYNCED/PENDING. Có nên map LOCKED thành SYNCED để app “tương thích” không? Domain/UI cần trạng thái nào?

### Bài F — Wrong type

Trong một response, `revision` đổi `17` thành `"17"`. Đây là schema breaking hay chỉ giá trị khác? Tầng U và V phải phát hiện thế nào?

### Bài G — Offset time

So sánh hai `updated_at`: `2026-12-15T09:30:00Z` và `2026-12-15T16:30:00+07:00`. Có cùng instant không? Vì sao so sánh string không thích hợp?

### Bài H — Opaque ID

Backend trả note ID `"000204"`, dev đổi sang `Int` trước khi lưu. Hệ quả và test nên assert gì?

### Bài I — GeoPoint

Backend trả `latitude=123.0, longitude=106.0`; JSON types đều là number. Decoder/mapper nào phải fail, vì sao?

### Bài J — PATCH omission vs null

Hai request: `{"body":"A"}` và `{"location":null}`. Theo hợp đồng FieldNotes giả định, khác nhau thế nào? Kiểm encoder ra sao?

### Bài K — HTTP status 204

Client GET notes nhận 204 No Content. Có được gọi `JSONDecoder.decode(NotePageDTO.self, from: Data())` và nếu lỗi thì trả empty list không? Thiết kế path xử lý đúng.

### Bài L — HTTP 304

Client gửi If-None-Match và nhận 304; cache hợp lệ của test-A có dữ liệu NOTE-204. Nếu cache đã bị xóa hoặc thuộc test-B thì sao?

### Bài M — Error RFC 9457

API trả `application/problem+json` status 412, `code=REVISION_CONFLICT`. Client nên map sang domain error gì? Có nên parse body đó thành NotePage không?

### Bài N — 401 vs 403

Một client API bị 401 vì access token hết hạn, một trường hợp khác bị 403 vì không đủ quyền. Những hành vi nào khác nhau? Ngăn refresh storm ra sao?

### Bài O — Retry-After

Server trả 429 với `Retry-After: 60`. Đây là 60 milliseconds hay seconds? Client nên xử lý retry thế nào?

### Bài P — Idempotency-Key

User sửa NOTE-204; server commit revision 18 nhưng HTTP ACK mất. Lần retry dùng operation ID nào? Điều gì phải được provider verification/integration kiểm?

### Bài Q — Provider contract

Android unit tests và MockWebServer tests xanh, nhưng backend đổi field `updated_at` thành `updatedAt`. Vì sao mobile CI xanh không đủ? Mô tả provider verification.

### Bài R — OpenAPI 3.1

Viết một fragment schema mô tả `items` required array, `next_cursor` required nullable và `snapshot_revision` required integer không âm. Cần lưu ý gì nếu tool chỉ hỗ trợ OAS 3.0?

### Bài S — Consumer versions

Android 1.8 và iOS 1.9 còn đang được dùng; Android 2.0 đã hỗ trợ field mới. Provider 2.0 bỏ field cũ. Nên verify những contract versions nào? Vì sao “latest client only” rủi ro?

### Bài T — Provider state

Một Pact interaction dùng `Given account A has NOTE-204`. Nếu provider verification phụ thuộc staging DB chứa sẵn note, test có thể flaky ra sao? Thiết kế state setup deterministic.

### Bài U — Pagination

Page 1 có `next_cursor=opaque-2`; page 2 chứa lại NOTE-204 và trả `next_cursor=opaque-2`. Client cần kiểm hai bất biến nào?

### Bài V — Offline cache

Backend trả malformed JSON sau khi user đã lưu NOTE-204 local. Vì sao `catch { return emptyList() }` có thể gây mất dữ liệu? Kết quả repository/UI đúng?

### Bài W — Account switch

Request từ test-A đang chạy; trước khi response về, user đổi sang test-B. HTTP status=200 và JSON decode thành công. Có nên persist vào cache B không? Guard ở tầng nào?

### Bài X — iOS HTTP testing

So sánh fake `HTTPTransport` và custom `URLProtocol`. Cái nào kiểm networking stack Foundation nhiều hơn? Có dùng custom URLProtocol với background URLSession được không?

### Bài Y — Tính ma trận và báo cáo

Ma trận mục 33 có bao nhiêu ca? Nếu TC01–TC59 pass nhưng TC60 fail vì parser xóa local notes, có được report release ready không? Tính tỷ lệ pass theo số case, nhưng giải thích quyết định.

### Bài Z — Thiết kế tối thiểu chống contract drift

Team chỉ có một JSON fixture thành công, mock của mobile và backend unit tests riêng. Hãy đề xuất **năm việc ưu tiên cao nhất** trước khi deploy backend breaking change cho app đang phát hành.

## 36. Đáp án gợi ý tự đối chiếu

<details>
<summary>Mở lời giải A–Z và tiêu chí chấm</summary>

- **A:** Header/status/auth request đều thuộc wire protocol contract; mapper chỉ kiểm DTO→domain và không thấy token/content-type. HTTP adapter + backend auth integration và provider verification cần kiểm.
- **B:** DTO dùng type chưa chuẩn nghiệp vụ. Mapper nên kiểm ID nonblank/opaque, notebook ownership, revision >0, timestamp parse thành instant, geo range và unknown status fail-closed. Domain tránh chứa wire names/strings không validate.
- **C:** Có key với null là hợp lệ; missing vi phạm. Kotlin `@Required` dù property có default null vẫn yêu cầu presence; Swift custom `contains(.nextCursor)` tương tự.
- **D:** Default Kotlin Serialization strict unknown key nên có thể throw; `ignoreUnknownKeys=true` cho additive fields. Nhưng nếu field mới quyết định quyền riêng tư, bỏ qua không đủ để bảo đảm business compatibility.
- **E:** Không. Map `Unknown("LOCKED")` và không coi là SYNCED/authorized; UI báo trạng thái cần kiểm, backend enforce security.
- **F:** Breaking type change. U decoder reject kiểu sai; V provider validation/consumer contract fail, không ép string sang Long âm thầm.
- **G:** Cùng instant: 09:30 UTC = 16:30 GMT+7. Parse có timezone offset ra `Instant/Date`, so bằng epoch; không so lexical strings.
- **H:** Mất leading zeros khiến ID sai và request trả not found/nhầm record. Giữ opaque string, test round-trip `"000204"` không đổi.
- **I:** Decoder `Double` có thể thành công vì type đúng; mapper reject latitude nằm ngoài [-90,90], không persist.
- **J:** Body-only giữ location cũ; explicit null là lệnh xóa theo FieldNotes contract. Assert key **không tồn tại** vs **key tồn tại có JsonNull**, không chỉ object sau decode.
- **K:** Không. 204 không có body. Nếu GET contract bắt buộc 200 JSON thì đánh protocol violation, không trả empty list; nếu contract hỗ trợ 204, có state riêng.
- **L:** 304 dùng cached representation cùng account/resource/ETag; nếu không có cache hợp lệ, yêu cầu GET unconditional/safe error. Không coi 304 là notes rỗng.
- **M:** `RevisionConflict(serverRevision=...)`, giữ draft để merge/retry đúng policy. Không decode thành NotePage và không retry 412 như 503.
- **N:** 401 có thể refresh/reauth theo single-flight scoped session; 403 là denied, không chuyển sang token/account khác. Hai lỗi không nên blind retry.
- **O:** 60 **seconds**, không phải milliseconds. Respect delay và max budget/jitter, kiểm HTTP date form nếu gặp; không loop vô hạn.
- **P:** Retry **cùng OP-204/Idempotency-Key** lưu bền. Provider phải chứng minh same ID tạo tối đa một logical mutation, replay trả kết quả đúng; repository persist ACK/revision.
- **Q:** Mobile chỉ test với mock cũ, không chứng minh server hiện. Provider verification chạy consumer contract (bao gồm mobile 1.8) trên service code thật và fail nếu `updated_at` bị bỏ.
- **R:** `items: {type:array}`, `next_cursor: {type:[string,"null"]}` và `snapshot_revision: {type:integer, minimum:0}` đều nằm trong `required`. OAS 3.0 nullable syntax khác; cần tooling-compatible schema.
- **S:** Verify Android 1.8, Android 2.0 và iOS 1.9 nếu đều trong support/active window; ít nhất mọi consumers production được hỗ trợ. Latest-only bỏ sót app cũ không cập nhật đồng loạt.
- **T:** State setup phụ thuộc DB của tester có thể fail khi dữ liệu đổi. Dùng seed/reset test DB hoặc controlled provider-state endpoint/repository adapter, tạo đúng account/notebook/auth context cho từng interaction.
- **U:** Cursor không lặp vô hạn/cycle; item IDs không duplicate giữa trang theo merge/snapshot policy. Client giữ cursor opaque, có max page/request count và không xóa unseen local notes.
- **V:** Empty list giả thành “không có dữ liệu”, repository có thể xóa local cache. Trả typed contract error, giữ verified local state, pending retry/UI “Không thể cập nhật”.
- **W:** Không. Tầng repository/ingest có accountScope + generation check trước commit; client không chỉ dựa vào JSON đúng schema và session B hiện hành.
- **X:** Fake transport tốt để deterministic request/mapping; `URLProtocol` chạy qua URLSession pipeline nhiều hơn. Custom `URLProtocol` **không dùng với background URLSession**; cần integration/device tests riêng.
- **Y:** 60 cases, 59 pass/60 = **98,33%** (làm tròn hai chữ số). **Không release ready** vì TC60 làm mất dữ liệu; tỷ lệ pass không thay severity/release blocker.
- **Z:** (1) Ghi OpenAPI/schema+semantics và seed fixtures; (2) mobile DTO/mapper negative tests; (3) HTTP client request/status/error tests; (4) consumer contracts + provider verification cho client versions đang hỗ trợ; (5) CI compatibility gate, account/security/offline regression + drift telemetry.

</details>

### 36.1. Thang đánh giá bài thực hành

Một lời giải đạt cần nêu đủ:

1. Tầng test (unit/HTTP consumer/provider/E2E) và **vì sao tầng đó có bằng chứng**.
2. Fixture/response cụ thể, không chỉ nói “thử dữ liệu sai”.
3. Expected parse/mapper/error, đặc biệt **trạng thái local DB**.
4. Các biến thể missing/null/unknown và version compatibility.
5. Account/tenant isolation và cách kiểm provider hiện tại.
6. Một giới hạn còn chưa được kiểm; không tuyên bố “mock pass nghĩa backend pass”.

## 37. Checklist cho Android, iOS và backend trước khi release

**Hợp đồng và schema**

- [ ] Endpoint có method/path/query/headers/auth/status/media type được mô tả.
- [ ] Có OpenAPI/JSON Schema hoặc hợp đồng tương đương, kèm ví dụ thật đã làm sạch.
- [ ] Required/optional/nullable được ghi riêng, nhất là `next_cursor` required nullable.
- [ ] Date/time là instant với format/timezone/precision xác định.
- [ ] Opaque IDs không bị ép thành số/mất ký tự.
- [ ] Revision, ETag, If-Match, ordering và cursor có semantic contract.
- [ ] Money/currency nếu có dùng đơn vị/precision được quy định.
- [ ] Error status/Problem Details có stable type/code, không parse string title.
- [ ] PATCH missing/null semantics được ghi cụ thể, không mặc định suy theo GET.
- [ ] Có API compatibility/deprecation policy cho các app versions đang lưu hành.
- [ ] OpenAPI version/tooling đúng (3.0 vs 3.1/3.2) và validation được chạy.

**Mapper và decoder phía mobile**

- [ ] Android DTO dùng `@SerialName`/kotlinx serialization config thực của bản build.
- [ ] Android required nullable fields không bị mặc định hóa sai.
- [ ] Android `ignoreUnknownKeys` chỉ được bật theo compatibility policy.
- [ ] Không bật `coerceInputValues` để che required-field type violations.
- [ ] DTO → domain mapper kiểm ID/notebook/revision/timestamp/location.
- [ ] Unknown enum không map sang ACTIVE/SYNCED/PAID/AUTHORIZED.
- [ ] Swift `Codable` dùng `CodingKeys`/keyDecodingStrategy có test từng field.
- [ ] Swift `decodeIfPresent` không vô tình che missing required-but-nullable.
- [ ] Swift `JSONDecoder.DateDecodingStrategy`/formatter có timezone/fraction tests.
- [ ] Có unit tests cho empty/missing/null/wrong type/unknown/large payload.
- [ ] Request encoding có test omission vs explicit null.
- [ ] Repo không ghi DB partial khi decode một page lỗi.
- [ ] UI không biến contract failure thành “không có dữ liệu”.
- [ ] Account scope/operation IDs giữ nguyên qua retry và process death.

**HTTP client contract**

- [ ] Assert GET/PATCH method, path encoding, query, auth, Accept/Content-Type.
- [ ] Assert outgoing body và correct ETag/If-Match/Idempotency-Key.
- [ ] Có server fake/MockWebServer cho Android client HTTP behavior.
- [ ] Có fake HTTPTransport/URLProtocol cho iOS client HTTP behavior.
- [ ] Không dùng custom URLProtocol cho background sessions rồi coi đã test.
- [ ] Có test 200/201/202/204/304/401/403/409/412/422/429/5xx.
- [ ] 204/304 không bị parse thành empty list/default DTO.
- [ ] 401 refresh policy có single-flight/account scoping; 403 không retry mù.
- [ ] Retry-After numeric/date và retry budget có test.
- [ ] HTML/malformed body được classify theo HTTP status.
- [ ] Có timeout/socket disconnect/ACK lost tests.
- [ ] Không dùng real account token/PII trong fixtures hoặc HTTP test logs.
- [ ] HTTP test trên fake **không được báo như provider verified**.

**Provider verification**

- [ ] Consumer contracts được tạo từ assumptions thật của Android/iOS code.
- [ ] Provider verification chạy trên code path thực của service/middleware/serialization.
- [ ] Provider states có seed/reset deterministic, không phụ thuộc shared staging data.
- [ ] Auth/test token strategy không disable production access controls.
- [ ] Contracts gắn với consumer version, branch và provider version.
- [ ] Provider CI verify tất cả consumers còn trong support window.
- [ ] Có compatibility gate cho backend deployment.
- [ ] Thay schema breaking → fail provider gate hoặc có versioned transition plan.
- [ ] Matchers không quá strict về fields không dùng nhưng đủ strict về semantics.
- [ ] Có negative security tests ngoài schema match.
- [ ] Có OpenAPI schema validation/response integration khi dùng spec-first.
- [ ] Không publish Pact rồi bỏ qua provider verification result.

**Offline và security**

- [ ] Có test no local data loss khi response parse fail.
- [ ] Có test 409/412 conflict giữ local draft đúng revision.
- [ ] Có test 304 cached resource thuộc đúng account/notebook/ETag.
- [ ] Có test outgoing mutation ACK lost và stable operation ID.
- [ ] Có test concurrent logout/login A/B khi response đến trễ.
- [ ] Không có authorization được quyết định chỉ từ client UI/JSON.
- [ ] Có request/response size limits và input validation.
- [ ] Không lộ note body, location, tokens hay signed URLs trong logs.
- [ ] Có retention/ACL cho synthetic fixtures và CI artifacts.
- [ ] Có kiểm dữ liệu trong local DB sau retry/reboot/process death theo risk.

**Vận hành và báo cáo**

- [ ] Có regression matrix theo U/H/V/I.
- [ ] Có provider+mobile release versions trong test reports.
- [ ] Có telemetry decode fail/unknown enum/unexpected HTTP statuses.
- [ ] Có alert contract drift/active app version bị ảnh hưởng.
- [ ] Có rollback/dual-write/compatibility process khi backend đổi breaking field.
- [ ] Không lấy tổng test pass thay release blockers data/security.
- [ ] CI sample code được cấu hình dependency/version thật trước khi chạy.
- [ ] Có owner xử lý mỗi contract violation và SLA triage.
- [ ] Đã phân biệt “bài học đã viết” với “tests đã chạy trên sản phẩm”.

## 38. Tổng kết

- **Contract test không chỉ kiểm JSON shape**: request method/path/query/auth, status code, headers, body type, nullability và semantic domain đều là lời hứa giữa mobile app và backend.
- **DTO → mapper → domain** là ranh giới bảo vệ dữ liệu: không để string timestamp, enum lạ hoặc revision sai đi thẳng vào UI/DB.
- **Missing khác explicit null**, đặc biệt với PATCH. Kotlin `@Required` và Swift custom `contains` bảo vệ required-but-nullable fields.
- **Unknown field có thể chấp nhận**, nhưng unknown enum ảnh hưởng quyền/dữ liệu cần fail-closed; tính forward compatibility phải được test trên config decoder thật của app.
- **Kotlin/Android** có thể kiểm JSON/mapper với JUnit và HTTP request với OkHttp MockWebServer; **Swift/iOS** có thể kiểm Codable/mapper bằng XCTest và HTTP request bằng fake transport/custom URLProtocol.
- **HTTP mock pass không chứng minh provider thực.** OpenAPI/schema validation hoặc Pact consumer-driven contracts cần provider verification nối hai phía trước backend deployment.
- **Provider verification phải tính cả các app cũ còn được dùng**, vì mobile release không nâng cấp đồng loạt khi backend deploy.
- **204/304, 401/403, 409/412 và 429/5xx** có business semantics khác nhau; không decode mọi response như 200 JSON hoặc retry tất cả.
- **Offline data integrity là điều kiện bắt buộc:** JSON lỗi không được xóa local notes, stale response không được ghi sang account khác, lost ACK không được tạo mutation mới.
- **Date/time, cursor, ETag, opaque IDs, tiền và signed/request tokens** cần explicit contract/test, không sửa silently bằng type coercion.
- **Test nhiều tầng**: unit mapping, HTTP adapter, provider verification, staging/security/offline E2E — mỗi tầng chứng minh một phần riêng.
- **Release readiness dựa vào rủi ro và compatibility**, không dựa duy nhất số tests xanh hoặc snapshot fixtures giống nhau.

Với FieldNotes, một hợp đồng tốt là khi **Android và iOS cùng đọc, ánh xạ và cập nhật dữ liệu có thể kiểm chứng**, provider mới vẫn phục vụ app cũ một cách an toàn, và bất kỳ lỗi giao thức nào cũng được phát hiện trước khi biến thành **mất dữ liệu, hiển thị sai quyền hoặc đồng bộ nhầm tài khoản**.

## Tài liệu tham khảo chính thức

- OpenAPI Initiative — [OpenAPI Specification and versions](https://spec.openapis.org/oas/).
- OpenAPI Initiative — [OpenAPI 3.1 specification](https://spec.openapis.org/oas/v3.1).
- JSON Schema — [Specification and vocabulary](https://json-schema.org/specification).
- JSON Schema — [Understanding JSON Schema](https://json-schema.org/understanding-json-schema).
- Pact — [How Pact works](https://docs.pact.io/getting_started/how_pact_works).
- Pact — [Consumer-driven contracts](https://docs.pact.io/getting_started/intro).
- Pact — [Verifying Pacts](https://docs.pact.io/getting_started/verifying_pacts).
- Pact — [Provider verification](https://docs.pact.io/provider).
- Pact — [Consumer testing guides](https://docs.pact.io/getting_started/consumer_verification).
- Pact — [Pact Broker](https://docs.pact.io/pact_broker).
- Pact — [Can I Deploy?](https://docs.pact.io/pact_broker/can_i_deploy).
- Kotlin — [Serialization guide](https://kotlinlang.org/docs/serialization.html).
- Kotlin — [JSON configuration](https://kotlinlang.org/docs/serialization-json-configuration.html).
- Kotlin — [Basic serialization](https://github.com/Kotlin/kotlinx.serialization/blob/master/docs/basic-serialization.md).
- Kotlin — [JSON features](https://github.com/Kotlin/kotlinx.serialization/blob/master/docs/json.md).
- Kotlin — [@Required serialization](https://kotlinlang.org/docs/serialization-customization-options.html).
- Kotlin — [ignoreUnknownKeys](https://kotlinlang.org/api/kotlinx.serialization/kotlinx-serialization-json/kotlinx.serialization.json/-json-builder/ignore-unknown-keys.html).
- Kotlin — [explicitNulls](https://kotlinlang.org/api/kotlinx.serialization/kotlinx-serialization-json/kotlinx.serialization.json/-json-builder/explicit-nulls.html).
- Android Developers — [Data layer and repositories](https://developer.android.com/topic/architecture/data-layer).
- Android Developers — [Offline-first data layer](https://developer.android.com/topic/architecture/data-layer/offline-first).
- Android Developers — [Build local unit tests](https://developer.android.com/training/testing/local-tests).
- Android Developers — [Build instrumented tests](https://developer.android.com/training/testing/instrumented-tests).
- Android Developers — [Network security configuration](https://developer.android.com/privacy-and-security/security-config).
- OkHttp — [OkHttp and MockWebServer](https://github.com/square/okhttp#mockwebserver).
- OkHttp — [OkHttp README](https://github.com/square/okhttp).
- Square Retrofit — [Retrofit](https://square.github.io/retrofit/).
- Apple Developer — [Codable](https://developer.apple.com/documentation/swift/codable).
- Apple Developer — [Decodable](https://developer.apple.com/documentation/swift/decodable).
- Apple Developer — [JSONDecoder](https://developer.apple.com/documentation/foundation/jsondecoder).
- Apple Developer — [JSONDecoder.KeyDecodingStrategy](https://developer.apple.com/documentation/foundation/jsondecoder/keydecodingstrategy-swift.enum).
- Apple Developer — [JSONDecoder.DateDecodingStrategy](https://developer.apple.com/documentation/foundation/jsondecoder/datedecodingstrategy-swift.enum).
- Apple Developer — [DecodingError](https://developer.apple.com/documentation/swift/decodingerror).
- Apple Developer — [URLSession](https://developer.apple.com/documentation/foundation/urlsession).
- Apple Developer — [URLProtocol](https://developer.apple.com/documentation/foundation/urlprotocol).
- Apple Developer — [URLSessionConfiguration.protocolClasses](https://developer.apple.com/documentation/foundation/urlsessionconfiguration/protocolclasses).
- Apple Developer — [URLSession background sessions](https://developer.apple.com/documentation/foundation/urlsessionconfiguration/background%28withidentifier%3A%29).
- Apple Developer — [XCTest](https://developer.apple.com/documentation/xctest).
- Apple Developer — [Testing your apps in Xcode](https://developer.apple.com/documentation/xcode/testing-your-apps-in-xcode).
- Apple Developer — [File protection types](https://developer.apple.com/documentation/foundation/fileprotectiontype).
- IETF RFC Editor — [RFC 9110: HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110).
- IETF RFC Editor — [RFC 9457: Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457).
- IETF RFC Editor — [RFC 7396: JSON Merge Patch](https://www.rfc-editor.org/rfc/rfc7396).
- IETF RFC Editor — [RFC 6902: JSON Patch](https://www.rfc-editor.org/rfc/rfc6902).
- IETF RFC Editor — [RFC 3339: Date and Time on the Internet](https://www.rfc-editor.org/rfc/rfc3339).
- OWASP — [Mobile Application Security Verification Standard](https://mas.owasp.org/MASVS/).
