# Giữ tương thích API máy chủ với nhiều phiên bản ứng dụng đang tồn tại

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích vì sao một backend phải phục vụ **nhiều phiên bản Android/iOS đang cài** dù store đã phát hành bản mới.
2. Phân biệt **backward compatibility**, **forward compatibility**, **wire-format compatibility**, **behavioral compatibility**, **data compatibility** và **security compatibility**.
3. Thiết kế **hợp đồng API theo khả năng (capability) và dữ liệu**, không chỉ dựa vào versionName hoặc một header do client tự khai.
4. Nhận diện thay đổi **an toàn có điều kiện** và thay đổi **breaking** trong JSON/OpenAPI, HTTP status, auth, pagination, sorting, enums, timestamps, media và errors.
5. Lập **compatibility matrix** gồm Android/iOS versions, backend releases, API contracts, schema, auth, local database và khả năng đồng bộ offline.
6. Thiết kế quy trình **expand → migrate/dual-read/dual-write có kiểm soát → contract** cho backend schema/API mà không làm hỏng client cũ.
7. Tách **server deployment**, **app-store rollout** và **ngày client thực sự nâng cấp**; hiểu việc phát hành thành công không có nghĩa mọi thiết bị đã cập nhật.
8. Duy trì **idempotency**, reconciliation và owner/tenant isolation cho yêu cầu cũ có thể retry sau nhiều ngày offline.
9. Thực hiện cơ chế **version negotiation, capability discovery, feature flags, compatibility adapters** một cách bảo thủ và có thể quan sát.
10. Phân loại và thiết kế tương thích cho errors bằng status HTTP và error codes ổn định; không dùng văn bản message làm hợp đồng.
11. Viết ví dụ Kotlin/Swift chịu được unknown fields/enum cases và null/missing theo **schema đã thương lượng**, không che lỗi dữ liệu quan trọng.
12. Quản lý **auth token, device registration, push/deep link, upload/download và media formats** khi server/client khác thế hệ.
13. Đặt **chính sách hỗ trợ, cảnh báo cập nhật, tối thiểu phiên bản** theo tiêu chí có thể đo và có ngoại lệ bảo mật minh bạch.
14. Lập kế hoạch **contract tests, consumer-driven tests, device/offline E2E, canary và rollback** trước khi loại một API field cũ.
15. Phân biệt ứng dụng **không tương thích kỹ thuật** với ứng dụng **không còn được phép truy cập vì rủi ro bảo mật**, và cung cấp UX phù hợp.

**Ngữ cảnh:** Chương **Bảo trì và nâng cấp** của mô-đun **MOBILE_APPLICATION_DEVELOPMENT** — thiết kế, kiểm thử và phát hành Android/iOS native, SDK, vòng đời, quyền truy cập, offline storage, background jobs và cân nhắc đa nền tảng. Chủ đề trực tiếp là **giữ tương thích API máy chủ với nhiều phiên bản ứng dụng đang tồn tại**. Không có ghi chú học thuật bổ sung từ SPECIAL_NOTE.

**Tình huống xuyên suốt — FieldReports:** Ứng dụng Android/iOS cho phép An (**A, tenant X**) tạo báo cáo **R-104**, đính kèm **3 ảnh synthetic** tổng **12 MiB**, lưu bản nháp offline rồi upload bằng logical operation **P-104**. Bình (**B, tenant Y**) không có quyền đọc hoặc gửi R-104. Backend phát triển từ API cũ sang API mới trong khi app cũ vẫn hoạt động trên thiết bị, có thể đang offline nhiều ngày. Các version, số liệu, mã báo cáo và lịch trong bài là **dữ kiện giả định**, dùng cho học tập, không mô tả hệ thống production có thật.

**Bất biến quan trọng:** Không mất R-104 đã lưu bền; không chuyển P-104 sang user khác; timeout/ACK thất lạc không tạo double business effect; backend tự kiểm principal/tenant/resource ACL; client không báo SERVER_CONFIRMED chỉ vì network request đã gửi; app cũ được xử lý bằng chính sách rõ thay vì lỗi parser mơ hồ.

## 1. Vấn đề thực tế: backend triển khai một lần, ứng dụng cập nhật nhiều tốc độ

Backend do đội vận hành kiểm soát, thường có thể deploy trong vài phút. Ứng dụng đã cài trên thiết bị **không thể được backend thay thế đồng loạt theo cách tương tự**:

- Người dùng có thể tắt auto-update, hạn chế mạng, ít mở store hoặc dùng thiết bị lâu không trực tuyến.
- Hệ điều hành/thiết bị có thể không hỗ trợ bản app mới do min OS hoặc dependency mới.
- Google Play rollout, App Store phased release, TestFlight hoặc phân phối doanh nghiệp có lịch khác nhau.
- Thiết bị công việc có MDM/enterprise approvals trước khi cài bản mới.
- App background/offline có thể giữ **request cũ và dữ liệu chưa sync**; nó chỉ gửi sau khi backend đã đổi nhiều lần.
- Một lỗi production có thể khiến đội tạm dừng rollout, nhưng người dùng đã nhận update không tự quay về version trước.

Vì vậy đội backend phải thiết kế **khoảng thời gian cùng tồn tại** giữa client versions, không giả định phiên bản trong store là phiên bản duy nhất đang gọi API.

### 1.1. Tại sao compile pass vẫn chưa đủ?

Một API mới có thể compile và tất cả tests của app mới pass, nhưng app cũ hiểu trường JSON cũ, dựa vào status code cũ hoặc không biết enum value mới. Các lỗi có thể chỉ xuất hiện khi user cũ mở app sau nhiều tuần, khi worker xử lý outbox offline hay khi refresh token hết hạn.

**Bài toán đúng không phải “API mới chạy được với app mới?” mà là “các user journeys còn được hỗ trợ có chạy đúng trên toàn bộ tổ hợp client/backend hợp lệ không?”**

## 2. Từ điển thuật ngữ và bốn hướng tương thích

| Khái niệm | Cách hiểu | Ví dụ |
| --- | --- | --- |
| **Backward compatibility** | Phiên bản mới của service vẫn xử lý đúng các client/request cũ | Backend B2 còn nhận request upload B1 |
| **Forward compatibility** | Client cũ chịu được phần thay đổi tương lai trong dữ liệu/phản hồi đã dự liệu | Client bỏ qua JSON field bổ sung |
| **Wire compatibility** | Định dạng, kiểu và cú pháp truyền qua mạng được hiểu đúng | JSON object giữ các required keys/types |
| **Behavioral compatibility** | Hành vi nghiệp vụ và ý nghĩa dữ liệu/status không đổi bất ngờ | HTTP 200 vẫn có nghĩa report lưu thành công theo contract |
| **Data compatibility** | Storage/schema/migrations vẫn có thể đọc/ghi dữ liệu do version cũ tạo | Outbox P-104 từ app cũ sync được |
| **Auth/security compatibility** | Token, quyền, policy và data isolation đúng trên mọi client được hỗ trợ | User B không dùng v1 API để vượt ACL |
| **Source compatibility** | Cùng source code compile với API/library mới | Thường thuộc SDK development, không đủ cho remote REST |
| **Operational compatibility** | Monitoring, retries, rate limit và deployment không phá client cũ | Server đổi timeout không gây retry storms |

Các nhãn backward/forward đôi khi được dùng theo hướng khác nhau tùy người nói **consumer hay provider**. Trong bài, luôn nêu cụ thể **backend B2 phục vụ client C1**, hoặc **client C1 đọc response từ backend B2**, thay vì chỉ viết “có backward compatibility”.

### 2.1. Một trường hợp vừa “mở rộng” vừa có thể breaking

Backend thêm trường **uploadState** vào JSON response thường được coi là additive, nhưng với một client có decoder **từ chối mọi unknown keys**, đó là breaking. Ngược lại, client bỏ qua unknown keys vẫn có thể bị lỗi về hành vi nếu trạng thái mới gây chuyển UI state sai. **Chỉ gắn nhãn an toàn sau khi thử với consumer thực tế.**

## 3. Phân biệt ba version trong một request

Ứng dụng có nhiều số phiên bản:

1. **Version người dùng nhìn thấy:** Android versionName/iOS CFBundleShortVersionString, dùng để truyền thông release.
2. **Build identifier:** Android versionCode/iOS CFBundleVersion, giúp store/build quản lý cập nhật và chẩn đoán.
3. **API contract/capabilities:** Tập request, response, enum, auth, data formats mà binary **thực sự** hỗ trợ.

Backend còn có **service deployment version**, **DB schema revision**, **feature flag/cohort** và **minimum-supported-client policy**. Không thể dùng một số versionName như bằng chứng đầy đủ về capability hoặc danh tính người dùng.

| Thuộc tính | Dùng để | Không được suy ra |
| --- | --- | --- |
| Android versionCode | Store upgrade ordering và analytics | App đang hỗ trợ format nào nếu các flavor khác nhau |
| iOS build number | Build identity và diagnostic | Quyền truy cập API |
| App semver/marketing version | Release notes/user support | Server đã có feature hay chưa |
| API major | Compatibility grouping nếu đã định nghĩa contract | Từng field/capability nhỏ đều giống nhau |
| Capability set | Feature negotiation của một app build | Principal đã được authorization |
| Server deployment ID | Incident triage/canary | Client đã update |

### 3.1. Không dùng version string làm bằng chứng bảo mật

Một header như **X-App-Version: 5.6.0** do client gửi có thể bị giả. Dùng nó để **điều chỉnh shape response trong một negotiation contract** có thể phù hợp; không dùng nó để bỏ qua auth, cấp role admin hoặc cho phép B/Y đọc R-104. Identity/authentication/authorization luôn độc lập với app version string.

## 4. Sơ đồ hệ thống nhiều phiên bản

~~~mermaid
flowchart LR
    C1["Android 5.6 — old client"] --> GW["API gateway / compatibility layer"]
    C2["Android 5.8 — current client"] --> GW
    C3["iOS 3.4 — old client"] --> GW
    C4["iOS 3.6 — current client"] --> GW
    OFF["Offline outbox P-104 (created weeks ago)"] --> C1
    GW --> AUTH["AuthN / per-resource AuthZ"]
    AUTH --> V1["Legacy-compatible endpoints/DTOs"]
    AUTH --> V2["Current endpoints/DTOs"]
    V1 --> CORE["Shared domain invariants"]
    V2 --> CORE
    CORE --> DB[("Versioned DB schema and idempotency ledger")]
    CORE --> OBJ[("Object storage / attachments")]
    CORE --> EVENT["Push / async event processing"]
~~~

**Mục tiêu:** Có thể dùng endpoint versioned, nội dung có khả năng thương lượng hoặc adapters, nhưng **tất cả đường đọc/ghi phải đi qua cùng các kiểm soát domain, auth và data integrity**. Legacy adapter không được trở thành đường tắt bỏ qua owner/tenant ACL.

### 4.1. Ranh giới bắt buộc

- Thiết bị/client → backend là trust boundary; client version không đáng tin như credential.
- API adapter → domain core: dữ liệu phải được validate lại, tránh legacy endpoint bypass.
- Domain core → DB/object store: tenant/resource access policy.
- App foreground → persisted outbox/background worker: operation có owner/tenant và schema revision.
- Server deployment → app store versions: hai lịch vận hành khác nhau, không thể chỉ deploy cùng lúc là xong.

## 5. Compatibility matrix giả định

Tạo matrix theo **capabilities thực tế**, không chỉ thời gian release.

| Client | Trạng thái giả định | API contract | Image upload | Offline outbox | Policy |
| --- | --- | --- | --- | --- | --- |
| Android **5.6** | Cũ nhưng vẫn được hỗ trợ | v1 JSON | Single multipart | P-104 schema 1 | Support |
| Android **5.7** | Đang chuyển | v1 + optional fields | Single/chunked thử nghiệm | Schema 1/2 | Support |
| Android **5.8** | Hiện tại | v2 capability | Chunked/resumable | Schema 2 | Preferred |
| iOS **3.4** | Cũ nhưng vẫn được hỗ trợ | v1 JSON | Single multipart | Schema 1 | Support |
| iOS **3.5** | Đang chuyển | v1 + negotiation | Single/chunked | Schema 1/2 | Support |
| iOS **3.6** | Hiện tại | v2 capability | Chunked/resumable | Schema 2 | Preferred |

Bảng trên là **fixture của bài**; version Android và iOS không cần bằng nhau vì binary capabilities có thể khác. Backend B2 phải **tiếp nhận các request cũ vẫn trong cửa sổ hỗ trợ** và phản hồi ở format client đã thương lượng.

### 5.1. Matrix theo backend deployment

| Backend | Android 5.6 | Android 5.7 | Android 5.8 | iOS 3.4 | iOS 3.5 | iOS 3.6 |
| --- | --- | --- | --- | --- | --- | --- |
| B1 | PASS | PASS | Chỉ nếu v1 fallback | PASS | PASS | Chỉ nếu v1 fallback |
| B2 expand | PASS | PASS | PASS | PASS | PASS | PASS |
| B3 migration | PASS (đang theo dõi) | PASS | PASS | PASS (đang theo dõi) | PASS | PASS |
| B4 contract | Chỉ nếu hết support & có UX policy | Theo data evidence | PASS | Chỉ nếu hết support & có UX policy | Theo evidence | PASS |

**PASS** là **đích thiết kế giả định**, không phải test đã chạy. B4 không được triển khai chỉ vì “bản mới đã có trên store”: trước đó phải có chính sách ngừng hỗ trợ, khảo sát phiên bản còn hoạt động, đã xử lý pending work và chuẩn bị fallback/security exception.

## 6. Hợp đồng API gồm những gì?

Một contract đủ để bảo trì mobile không chỉ là OpenAPI schema. Nó còn gồm:

| Phần | Ví dụ rủi ro nếu thay đổi |
| --- | --- |
| URL/method | Đổi POST /reports thành PUT /report gây 404 cho app cũ |
| Headers/auth | Bắt header mới nhưng app offline cũ không gửi |
| Request JSON | Thêm required field mà old app không biết |
| Response JSON | Đổi string thành object hoặc optional thành null |
| Enumerations | Thêm trạng thái mới mà old app switch exhaustive |
| HTTP status | 202 Accepted bị old app coi như confirmed |
| Error codes | Dựa vào message localized thay code ổn định |
| Pagination/filtering | Đổi default page size/order làm mất/nhân items |
| Dates/numbers | Đổi epoch ms sang seconds; amount minor units sang major units |
| Binary/media | Chuyển base64 sang multipart/chunked bắt buộc |
| Idempotency/retries | Đổi idempotency key scope khiến double business effects |
| Auth/token policy | Client không refresh/reauth kịp phiên bản mới |
| Cache/ETag | Version cũ dùng stale content và ghi đè report |
| Push/deep links | Payload chỉ chứa schema mới, click cũ không route được |
| Rate limits/timeout | Retry storm hoặc background job chết |
| Data retention | Old app yêu cầu media ID đã được xóa sớm |
| Semantics/side effects | Đổi một flag mặc định dẫn đến hành động mới nguy hiểm |

### 6.1. Contract phải nêu cả “không làm gì”

Nếu server trả thêm trường **approvalStatus** hoặc **moderationRequired**, client cũ không biết phải hiện nút X/Y ra sao. Backend không được tự suy rằng client cũ sẽ bỏ qua field mới mà vẫn hành xử đúng. Hãy xác định **default semantic** an toàn và server-side enforcement khi action có hậu quả bảo mật.

## 7. Thay đổi JSON: bảng additive hay breaking có điều kiện

| Thay đổi | Khả năng tương thích | Điều kiện kiểm chứng |
| --- | --- | --- |
| Thêm **optional response field** | Thường additive | Decoder old bỏ unknown keys; side effect không đổi |
| Thêm **optional request field** | Thường additive | Server có default tương đương old behavior |
| Thêm **required request field** | Breaking | Old clients không gửi được, phải default/adapter/new endpoint |
| Xóa/đổi tên response field | Breaking | Old client vẫn cần field cũ |
| Đổi type string → object/number | Breaking | Decoder và semantic đều thay |
| Cho phép null ở trường trước non-null | Có thể breaking | Old non-null decoder/UI cần migrate |
| Đổi null → field absent | Có thể breaking | Parser/logic phân biệt absent vs null |
| Thêm enum value | Có thể breaking | Old clients có unknown fallback đúng |
| Đổi ý nghĩa enum value cũ | Breaking về semantic | Dù JSON decoder vẫn pass |
| Đổi default sorting/pagination | Có thể breaking | Client có assumptions về ordering và cursor |
| Thêm required response object branch | Có thể breaking | Old parser/exhaustive union biết xử lý unknown? |
| Bỏ một giá trị hợp lệ của field request | Breaking đối với old clients | Server phải còn adapter/legacy validity |
| Đổi error body | Có thể breaking | Old client dựa vào machine code/mime |
| Đổi timestamp timezone/units | Breaking | Parsing và phép tính thời gian khác |
| Đổi decimal semantics | Breaking nghiêm trọng | Amount, precision, rounding cần contract |

**Nguyên tắc:** “Thêm field luôn an toàn” và “giữ JSON parse được là tương thích” đều sai. Phải test consumer cụ thể, đặc biệt **mobile binary đã phân phối** và outbox được lưu nhiều ngày.

### 7.1. Ví dụ response v1

~~~json
{
  "id": "R-104",
  "revision": 7,
  "status": "DRAFT",
  "ownerTenant": "X",
  "attachments": [
    {"id": "IMG-1", "sizeBytes": 4194304}
  ]
}
~~~

### 7.2. Response v2 mở rộng

~~~json
{
  "id": "R-104",
  "revision": 7,
  "status": "DRAFT",
  "ownerTenant": "X",
  "attachments": [
    {"id": "IMG-1", "sizeBytes": 4194304}
  ],
  "syncState": "REMOTE_PENDING",
  "capabilities": ["chunkedUpload"],
  "serverTime": "2026-12-15T00:00:00Z"
}
~~~

Trường thêm có thể được bỏ qua bởi client cũ **nếu** parser cho phép và server vẫn hiểu `status` cũ đúng như trước. Giá trị **REMOTE_PENDING** phải không làm old client báo SERVER_CONFIRMED giả; giữ legacy `status` không biến tính đúng đắn thành ảo tưởng.

## 8. Thay đổi request: đừng bắt buộc client cũ có dữ liệu mới

Giả sử API v2 muốn có `clientTimezone` và `sourceDeviceInfo`. Nếu app v1 không có các field ấy, server nên:

- Định nghĩa chúng là optional với default semantic hợp lý, **hoặc**
- Dùng endpoint/contract v2 riêng cho client có khả năng, **hoặc**
- Từ chối v1 theo policy sau khi đã thông báo/ngừng hỗ trợ có quản trị.

Không tạo default **“tenant=prod”** hay **“user=admin”** khi field security-critical bị thiếu. Những thông tin về principal/tenant/ACL phải do backend xác minh từ identity, không cho client cũ gửi/giả bằng một fallback string.

### 8.1. Hai kiểu request với cùng nghiệp vụ

~~~json
{
  "operationId": "P-104",
  "reportId": "R-104",
  "revision": 7,
  "attachmentIds": ["IMG-1", "IMG-2", "IMG-3"]
}
~~~

~~~json
{
  "operationId": "P-104",
  "reportId": "R-104",
  "revision": 7,
  "attachmentIds": ["IMG-1", "IMG-2", "IMG-3"],
  "requestCapabilities": ["chunkedUpload", "ackReconciliation"],
  "schemaRevision": 2
}
~~~

Backend B2 có thể phục vụ cả hai, nhưng **không được suy rằng request v1 không có `schemaRevision` nghĩa là request thuộc tenant nào đó**. Khi thiếu version, chọn legacy adapter mặc định **có kiểm soát và được test**, không bypass security.

## 9. Enums, state machine và “unknown” trên app cũ

Một lỗi hay gặp: Backend thêm trạng thái **PAUSED_BY_POLICY**, app cũ chỉ có `DRAFT`, `PENDING`, `CONFIRMED` và decoder enum throws exception. Nếu người dùng không mở app nhiều tuần, app có thể crash ngay màn danh sách.

Các lựa chọn thiết kế:

1. Đưa ra **stable machine-readable state families** và capability-specific detailed states.
2. Dùng unknown fallback trong decoder client khi **không gây false success**.
3. Giữ các trạng thái cũ với semantic ổn định cho response v1.
4. Server không gửi một giá trị mới vào một closed enum mà v1 đã cam kết.
5. Khi unknown state liên quan security/billing/ownership, **fail closed** thay vì coi CONFIRMED.

### 9.1. Enum fallback không được nuốt lỗi nghiệp vụ

~~~text
Server returns: PAUSED_BY_POLICY
Old client cannot render it:
  Bad: map unknown => CONFIRMED
  Better: map unknown => PENDING_OR_UNAVAILABLE
  Best for v1 compatibility: server maps to legacy PENDING
         while retaining canonical state internally
~~~

Đây không phải lý do dùng unknown fallback cho **mọi** field. Với permission, payment, destructive action, chưa hiểu semantic có thể đòi dừng và yêu cầu app update.

## 10. HTTP status, headers và error contracts

HTTP status codes có ý nghĩa theo RFC 9110. Một số lỗi client-server thường gặp:

| Status | Ý nghĩa/điều kiện | Lưu ý phiên bản cũ |
| --- | --- | --- |
| **200 OK** | Request thành công với representation | Đừng đổi body format mà old parser vỡ |
| **201 Created** | Resource đã tạo | Cần giữ Location/ID contract |
| **202 Accepted** | Request được chấp nhận xử lý, **chưa chắc hoàn tất** | Không coi là server-confirmed |
| **204 No Content** | Thành công, không có body | Old client mong JSON phải biết contract |
| **304 Not Modified** | Conditional GET theo cache validator | Client có cache hợp lệ mới diễn giải |
| **400 Bad Request** | Yêu cầu không hợp lệ theo contract | Machine error code để QA biết cause |
| **401 Unauthorized** | Thiếu/chưa hợp lệ auth credentials | Reauth/refresh theo policy |
| **403 Forbidden** | Authenticated nhưng không được phép | Không retry thay tenant |
| **404 Not Found** | Resource không thấy; có thể được dùng để che existence theo policy | Không suy xóa local draft ngay |
| **409 Conflict** | Revision/state conflict | Không ghi đè offline content |
| **410 Gone** | Resource cố ý không còn theo semantic | Cần định nghĩa recovery UX |
| **412 Precondition Failed** | ETag/If-Match không thỏa | Trigger merge/conflict flow |
| **422 Unprocessable Content** | Payload semantically invalid | Client cũ cần fallback rõ |
| **426 Upgrade Required** | Ý nghĩa liên quan nâng cấp protocol | **Không dùng bừa** làm thông báo “hãy update app” |
| **429 Too Many Requests** | Rate limited | Retry-After/backoff theo contract |
| **500/502/503** | Server/gateway tạm lỗi | Idempotent retries, không duplicate side effects |

**Điểm quan trọng:** HTTP 426 được RFC định nghĩa trong ngữ cảnh **nâng cấp protocol**, không phải mã mặc định dành riêng cho chính sách yêu cầu cập nhật ứng dụng. Nếu muốn thể hiện **APP_VERSION_UNSUPPORTED**, nên dùng **contract error code ổn định** cùng status được nhóm thống nhất, tài liệu hóa response và test old client; không giả tồn tại “chuẩn HTTP must update app” chung cho mọi API.

### 10.1. Problem Details hiện hành

**RFC 9457** định nghĩa `application/problem+json` và **thay thế RFC 7807**. Có thể dùng `type`, `title`, `status`, `detail`, `instance` cùng extension members theo contract. Với old clients chưa hiểu, backend cần duy trì legacy error envelope hoặc negotiate schema.

~~~json
{
  "type": "https://errors.example.invalid/app-version-unsupported",
  "title": "App version no longer supported",
  "status": 403,
  "detail": "An update is required before sensitive operations.",
  "code": "APP_VERSION_UNSUPPORTED",
  "minimumSupportedBuild": 580,
  "supportUrl": "https://help.example.invalid/update"
}
~~~

**Chỉ là ví dụ:** Chọn 403 ở đây là **policy giả định**, không khẳng định HTTP 403 luôn là chuẩn tốt nhất cho version retirement; có thể thiết kế status khác với compatibility/error requirements rõ. Tránh dựa vào English `title`/`detail` để điều khiển logic hoặc đặt **real signed tokens** vào error payload. URL và build number ví dụ không phải giá trị release thật.

### 10.2. Response error phải giữ nguyên identity

Nếu app cũ gặp 401 phải refresh theo scheme đã triển khai, không được tự động chuyển API host sang prod hoặc xoá outbox. Một 409 revision conflict không được coi là “request thành công”. Khi server mất ACK sau commit, network timeout không chứng minh server chưa làm; cần reconciliation.

## 11. Thiết kế response DTO theo khả năng chịu thay đổi của client

Đối với một mobile binary đã phát hành, việc **đổi response shape** không thể được khắc phục nhanh bằng sửa source code trên máy developer. API cần biết decoder của client cũ chấp nhận những trường hợp nào.

### 11.1. Ba nhóm trường nên đánh dấu trong contract

- **Stable identity:** reportId, owner/tenant derivation, operationId, revision; không đổi semantic.
- **Required-for-business:** Các field client bắt buộc hiểu để giữ đúng nghiệp vụ. Khi không hiểu phải fail safely.
- **Optional-for-display:** Tooltip, server hints, display-only metadata; có default hoặc ignored behavior hợp lệ.

Ví dụ backend B2 thêm `syncHint` chỉ dùng hiện một dòng text; có thể optional. Nhưng thêm `requiresSupervisorApproval=true` **không an toàn** nếu client cũ vẫn có quyền bấm Approve và backend tin client. Server phải enforce approval policy ở điểm thực hiện action dù old app chưa thể render UI mới.

### 11.2. OpenAPI mô tả hợp đồng chứ không bảo đảm hành vi

~~~yaml
openapi: 3.0.3
info:
  title: FieldReports API (illustrative)
  version: 1.0.0
paths:
  /reports/{reportId}:
    get:
      parameters:
        - in: path
          name: reportId
          required: true
          schema: {type: string}
      responses:
        "200":
          description: A report visible to current principal
          content:
            application/json:
              schema:
                $ref: "#/components/schemas/ReportV1"
components:
  schemas:
    ReportV1:
      type: object
      required: [id, revision, status]
      properties:
        id: {type: string}
        revision: {type: integer, format: int64}
        status:
          type: string
          enum: [DRAFT, PENDING, CONFIRMED]
        syncHint:
          type: string
          description: Optional display hint; old clients may ignore
~~~

**Đây là ví dụ OpenAPI rút gọn.** OpenAPI schema mô tả payload, nhưng không mô tả hết server authorization, eventual consistency, idempotency, timing, side effects hoặc cách một bản client cụ thể diễn giải dữ liệu. Contract diff tool phát hiện nhiều breaking schema changes; cần bổ sung consumer test có **behavior oracle**.

## 12. Android Kotlin: bộ giải mã chấp nhận unknown field có kiểm soát

Kotlinx Serialization có tùy chọn `ignoreUnknownKeys` trên JSON decoder. Cần **quyết định rõ** có bật cho DTO nào, không trông cậy default thư viện. Định nghĩa default cho optional fields để dữ liệu v1 vẫn parse được.

~~~kotlin
import kotlinx.serialization.Serializable
import kotlinx.serialization.json.Json

@Serializable
data class ReportWireDto(
    val id: String,
    val revision: Long,
    val status: String,
    val syncHint: String? = null,
    val serverTime: String? = null
)

val compatibleJson = Json {
    ignoreUnknownKeys = true
}

fun decodeReportResponse(body: String): ReportWireDto {
    return compatibleJson.decodeFromString<ReportWireDto>(body)
}
~~~

**Điểm chính:** Unknown keys bị bỏ qua, nhưng `id`, `revision`, `status` vẫn cần có/đúng type; null không được tự coi là valid đối với non-null required field. `String status` thay vì closed enum giúp tạo **domain mapping với unknown fallback** rõ. Code cần dependency Kotlinx Serialization/plugin tương thích; không tự mặc định mọi HTTP/network parser trong project đều dùng `Json` này.

### 12.1. Domain mapping không đánh đồng unknown với confirmed

~~~kotlin
sealed interface ReportSyncState {
    data object Draft : ReportSyncState
    data object Pending : ReportSyncState
    data object Confirmed : ReportSyncState
    data class Unsupported(val raw: String) : ReportSyncState
}

fun mapSyncState(raw: String): ReportSyncState = when (raw) {
    "DRAFT" -> ReportSyncState.Draft
    "PENDING" -> ReportSyncState.Pending
    "CONFIRMED" -> ReportSyncState.Confirmed
    else -> ReportSyncState.Unsupported(raw)
}
~~~

**data object** cần phiên bản Kotlin hỗ trợ; thay bằng `object` ở toolchain cũ. Domain/UI với `Unsupported` có thể hiện **“Không thể xác định, cần đồng bộ/kiểm phiên bản”** và không tự thay bằng Confirmed. Chỉ xử lý nó là Pending khi product contract cho phép; trạng thái liên quan entitlement/bảo mật không nên được suy đoán.

### 12.2. Missing, null và empty có thể khác nhau

~~~json
{"id":"R-104","revision":7,"status":"DRAFT"}
~~~

~~~json
{"id":"R-104","revision":7,"status":"DRAFT","syncHint":null}
~~~

~~~json
{"id":"R-104","revision":7,"status":"DRAFT","syncHint":""}
~~~

Với field hiển thị, ba trường hợp có thể đều được map tới “không có hint”. Nhưng với **field điều khiển quyền hoặc TTL**, phân biệt absent/null/false/0/empty có thể là logic bắt buộc. Backend và client phải thống nhất schema; không dùng toàn cục “thấy null thì tự điền giá trị cao nhất” vì dễ tạo security bug.

## 13. Swift Codable: forward-tolerant decoder nhưng bảo thủ về semantic

Với Swift `Codable` synthesis, các key không được khai báo trong struct **thường được bỏ qua** khi decode object; một key bắt buộc bị thiếu hoặc type sai vẫn throw. Đừng suy rằng vì Swift Codable bỏ unknown keys thì mọi thay đổi API là an toàn.

~~~swift
import Foundation

struct ReportWireDTO: Decodable {
    let id: String
    let revision: Int64
    let status: String
    let syncHint: String?
    let serverTime: String?
}

enum ReportSyncState: Equatable {
    case draft
    case pending
    case confirmed
    case unsupported(String)

    init(wireValue: String) {
        switch wireValue {
        case "DRAFT": self = .draft
        case "PENDING": self = .pending
        case "CONFIRMED": self = .confirmed
        default: self = .unsupported(wireValue)
        }
    }
}

func decodeReport(_ data: Data) throws -> (ReportWireDTO, ReportSyncState) {
    let dto = try JSONDecoder().decode(ReportWireDTO.self, from: data)
    return (dto, ReportSyncState(wireValue: dto.status))
}
~~~

Swift `Decodable` synthesized implementation cho optional properties thường xử lý missing/null bằng `decodeIfPresent`; các custom Decodable implementations có thể khác. Đừng trộn `Date` và arbitrary timestamp strings nếu backend không có timestamp contract. Với các unknown status, UX có thể dùng **non-destructive read-only mode** trong khi app đề xuất cập nhật.

### 13.1. Custom enum RawRepresentable có thể gây crash parse

Một enum `enum Status: String, Codable { case draft = "DRAFT"; ... }` nếu gặp "ARCHIVED" mới có thể decode fail. Lớp domain phải định nghĩa fallback hoặc server dùng versioned DTO. Bất kỳ unknown value nào có ảnh hưởng thanh toán, xóa dữ liệu hay quyền truy cập cần được chặn và xác minh phía backend.

### 13.2. API error type nên ổn định

~~~swift
import Foundation

struct ServerErrorDTO: Decodable {
    let code: String
    let message: String?
    let retryAfterSeconds: Int?
}

enum ClientAction {
    case retryLater
    case signInAgain
    case resolveConflict
    case requiresUpgrade
    case showSafeError
}

func action(for code: String) -> ClientAction {
    switch code {
    case "TRANSIENT_UNAVAILABLE": return .retryLater
    case "SESSION_EXPIRED": return .signInAgain
    case "REVISION_CONFLICT": return .resolveConflict
    case "APP_VERSION_UNSUPPORTED": return .requiresUpgrade
    default: return .showSafeError
    }
}
~~~

**Mã chỉ minh họa** một legacy error envelope, không tự nhận parse được RFC 9457 Problem Details. Với client cũ đang dùng `code`, backend có thể giữ error shape v1 hoặc adapter v1 chuyển từ Problem Details v2 sang code tương ứng. Không parse localized `message` để quyết định retry hoặc force upgrade.

## 14. Capability negotiation: khi nào cần version, khi nào cần feature?

Phân loại nhu cầu:

| Nhu cầu | Cơ chế có thể phù hợp | Tradeoff |
| --- | --- | --- |
| Một thay đổi lớn không thể tương thích | `/v2/...` endpoint hoặc media type versioning | Phải duy trì legacy v1 |
| Cần bật chunked upload cho một số clients | Feature/capability discovery | Kiểm từng operation, không chỉ app version |
| Muốn thêm một optional field | Additive response + compatibility tests | Decoder old vẫn có thể strict |
| Sử dụng optional paging cursor | Response capability `cursorPagination` | Có thể cần adapter cho offset v1 |
| Server chuẩn hóa machine error codes | Legacy adapter hoặc negotiated response | Phải giữ old error handling |
| Khóa một API nguy hiểm | Server-side security policy | Có thể buộc old clients read-only/upgrade |

### 14.1. Protocol negotiation, không tin header như credential

~~~http
GET /api/reports/R-104 HTTP/1.1
Host: api.example.invalid
Authorization: Bearer <REDACTED>
Accept: application/vnd.fieldreports.report-v1+json
X-Client-Capabilities: sync-v1,multipart-v1
~~~

**Ví dụ HTTP mang tính minh họa.** Đặc tả media type `application/vnd.fieldreports.report-v1+json` ở đây là format **do tổ chức giả định thiết kế**, không phải type có đăng ký chung. Client-advertised capabilities có thể hỗ trợ lựa chọn response nhưng **có thể bị giả**, không cấp quyền. Backend phải validate auth, tenant, resource ACL và constraints của mọi adapter.

### 14.2. Server discovery có bảo mật

~~~json
{
  "apiContract": "v2",
  "supportedUploadProtocols": ["multipart-v1", "chunked-v2"],
  "deprecations": [
    {
      "feature": "legacy-report-upload",
      "state": "SUPPORTED_WITH_WARNING"
    }
  ],
  "minimumRecommendedBuild": {
    "android": 580,
    "ios": 360
  }
}
~~~

Discovery response phải được lấy từ endpoint bảo vệ TLS với schema/limits hợp lý, có cache expiry, và xử lý **offline fallback**. Build numbers là fixture giả định; không so Android versionCode trực tiếp với iOS CFBundleVersion nếu policies khác. Discovery không thay server quyền đọc/ghi. Không dùng remote config để đột ngột gửi data schema chưa được consumer hỗ trợ.

## 15. Có versioned URL hay không?

Không có câu trả lời chung. Các chiến lược phổ biến:

1. **URI path version**: `/v1/reports`, `/v2/reports`; dễ quan sát, rõ contracts, nhưng có thể nhân endpoint/adapter.
2. **Media type version**: Header Accept/Content-Type có version; giữ resource URI, nhưng caching/documentation khó hơn.
3. **Header version**: `X-API-Version`; đơn giản, nhưng custom conventions và CDN/cache cần `Vary` phù hợp.
4. **Date-based compatibility**: Client opt-in theo API version date có contract; hữu ích ở một số platforms, phải có policy.
5. **Capability negotiation**: Chọn feature nhỏ mà không tạo major mới; phức tạp khi nhiều tổ hợp.
6. **Additive unversioned API**: Giữ API chung và bảo vệ schema evolution; cần kỷ luật rất cao và consumer tests.

**Chọn một mô hình nhất quán**, tài liệu hóa fallback, cache behavior, deprecation và operational cost. Không biến `v1` thành một hệ thống backend tách rời bỏ quên lỗ hổng bảo mật.

### 15.1. `Vary` và shared caches

Nếu response phụ thuộc Accept hoặc custom version header, reverse proxy/CDN cache phải phân biệt variants đúng cách (ví dụ HTTP `Vary`), đồng thời tôn trọng cache-control/authenticated responses. Nếu không, một response v2 có thể bị cache rồi đưa cho v1 client. Với resource có dữ liệu cá nhân, không cho shared cache trộn tenant/user; kiểm Cache-Control, ETag và authorization.

## 16. Backend adapter: dịch DTO cũ, dùng cùng domain logic

Một kiến trúc phù hợp:

~~~mermaid
flowchart TD
    C1["Old mobile client /v1"] --> OLD["v1 request parser and validator"]
    C2["New mobile client /v2"] --> NEW["v2 parser and validator"]
    OLD --> MAP1["Legacy adapter to canonical command"]
    NEW --> MAP2["V2 adapter to canonical command"]
    MAP1 --> SEC["Verified principal + authorization"]
    MAP2 --> SEC
    SEC --> DOM["One domain command handler and idempotency ledger"]
    DOM --> DATA[("Database and object storage")]
    DOM --> RESP["Canonical result"]
    RESP --> LEGRESP["v1 response mapper"]
    RESP --> V2RESP["v2 response mapper"]
    LEGRESP --> C1
    V2RESP --> C2
~~~

### 16.1. Pseudocode của server chung

~~~text
function handleReportWrite(httpRequest):
    principal = authenticate(httpRequest.credentials)
    contract = negotiateSupportedContract(httpRequest)
    rawDto = parseAndBoundInput(contract, httpRequest.body)

    command = adapter(contract).toCanonicalCommand(rawDto)
    authorize(principal, command.tenant, command.reportId, "WRITE")

    canonicalOperationId = command.operationId
    result = idempotentTransaction(
        principalScope = principal.accountAndTenant,
        operationId = canonicalOperationId,
        commandDigest = hashCanonicalCommand(command)
    ) {
        validateRevisionAndBusinessPolicy(command)
        applyWriteAndEmitEventOnce(command)
    }

    return adapter(contract).toResponse(result)
~~~

**Pseudocode**, không phải framework cụ thể. Cần xử lý atomic transaction, concurrency/retries, idempotency storage retention, audit, service errors và resource-level ACL trong thiết kế thật. Không được chỉ check auth trong v2 adapter: mọi version route tới cùng authoritative policy.

### 16.2. Cẩn thận canonicalization

V1 có thể gọi field **status** là `"DONE"` trong khi domain canonical dùng **CONFIRMED**. Mapper phải giữ đúng semantic: `"DONE"` của v1 có thật sự nghĩa backend đã commit, hay chỉ là local upload hoàn tất? Nếu hai ý nghĩa khác nhau, không thể đổi tên như một phép dịch văn bản. Phải mô hình hóa state machine thực.

## 17. Schema evolution: expand–migrate–contract

Bước backend phổ biến:

1. **Expand:** Thêm column/table/index/field mới theo dạng tương thích; cho code cũ vẫn chạy.
2. **Bridge:** New backend đọc cả old/new schema hoặc viết cả hai **theo chính sách rõ**, tránh trạng thái đôi mâu thuẫn.
3. **Migrate/backfill:** Chuyển dữ liệu cũ theo batches idempotent, kiểm checksum, ownership, performance.
4. **Dual-run verification:** So results và metrics, phát hiện khác biệt, không tự xóa field.
5. **New-write primary:** Khi đủ coverage, viết schema mới là nguồn canonical, legacy view vẫn có nếu client cũ còn gọi.
6. **Contract:** Chỉ xóa field/endpoint cũ sau khi hỗ trợ phiên bản cũ đã kết thúc và **không còn pending data hoặc fallback needs**.
7. **Cleanup:** Gỡ adapters, feature flags và monitoring cũ theo release plan.

~~~mermaid
flowchart LR
    OLD["Legacy schema / v1 contract"] --> EXP["EXPAND: add new schema, keep old read/write"]
    EXP --> MIG["MIGRATE: backfill, dual read, compare"]
    MIG --> SAFE{"Old clients/outboxes still supported?"}
    SAFE -- Yes --> BRIDGE["Keep adapter and observe"]
    BRIDGE --> SAFE
    SAFE -- No, proven --> CON["CONTRACT: remove deprecated resources"]
    CON --> MON["Post-removal monitoring"]
~~~

### 17.1. Zero-downtime migration không có nghĩa zero-risk

Thêm index trên bảng lớn, backfill hàng triệu rows hoặc dual-write có thể gây lock/lag. Lập migration kế hoạch gồm performance/latency budget, batch size, idempotent restart, error handling, rollback/roll-forward và audit. Nếu old writes có thể đến trong lúc backfill, cần **change capture hoặc transactional merging** để không bỏ sót.

### 17.2. Bảo toàn owner/tenant

Migrate báo cáo R-104 phải giữ owner A/X và ACL. Không tạo default `tenantId="public"` cho các rows thiếu field; đó là vi phạm isolation. Với security-critical columns, có thể backfill từ authenticated source/verified relationship hoặc đưa vào quarantine/manual remediation.

## 18. Một thay đổi DB cụ thể: tách status thành state và reason

**Legacy DB:** `reports.status` có `"DRAFT"`, `"UPLOADING"`, `"DONE"`. **New DB:** `reports.sync_phase` và `reports.sync_reason` để phân biệt suspended/offline/policy. Không xóa `status` ngay.

### 18.1. Thiết kế mapping có chủ đích

| New canonical | Legacy status | Client v1 nên hiểu |
| --- | --- | --- |
| LOCAL_DRAFT | DRAFT | Draft stored locally |
| REMOTE_IN_PROGRESS | UPLOADING | Pending, chưa confirmed |
| REMOTE_PENDING_POLICY | UPLOADING | Pending, không confirmed |
| REMOTE_CONFIRMED | DONE | Backend đã commit |
| REMOTE_UNKNOWN | UPLOADING | Chờ đối soát |
| PERMISSION_REVOKED | Không map sang DONE | Read-only/update required hoặc v1 error an toàn |

Điều kiện **`DONE` chỉ khi canonical server confirmation** rất quan trọng; nếu old app dùng DONE theo nghĩa khác, cần contract adjust riêng và tests. Không để new server gửi `DONE` khi chỉ enqueued.

### 18.2. Giữ backward-compatible read trong quá trình chuyển

~~~sql
-- Illustrative migration only; actual syntax/locks vary by DB engine.
ALTER TABLE reports ADD COLUMN sync_phase VARCHAR(40);
ALTER TABLE reports ADD COLUMN sync_reason VARCHAR(80);

-- A controlled background migration fills canonical fields.
-- The v1 DTO continues exposing a documented legacy status.
-- Do not DROP status during overlap or while old service code uses it.
~~~

Đây không phải migration đã chạy; cần kiểm DB engine, transactions, migration version, indexes và write availability. Khi đổi DB schema phải đảm bảo server versions **B1/B2 cùng chạy được trong rolling deploy** nếu có cửa sổ overlap; không chỉ xem mobile versions.

## 19. Race conditions trong rolling deploy backend

Trong Kubernetes/VM/cloud rollouts, có thể có cả backend B1 và B2 đang nhận traffic cùng lúc. Nếu B2 bắt đầu ghi field/format B1 không đọc được, client cũ có thể bị lỗi ngẫu nhiên dù API gateway vẫn routing đúng.

**Checklist cho rolling deploy:**

- DB expand trước khi app server version mới cần column.
- B1 vẫn xử lý records do B2 tạo hoặc được route đến tập dữ liệu phù hợp.
- Tránh schema rollback nếu old rows/new writes đã biến đổi không thể đảo.
- Kafka/event consumers old/new có event version compatibility.
- Background jobs/drain queues giữ idempotency và owner.
- Khi canary B2 fail, rollback B1 vẫn đọc data và contract đang tồn tại.
- Không đưa new required header vào một nửa pod khiến request old chập chờn.
- Cache invalidation/cursor/state tracking có version để tránh parse chéo.

### 19.1. Compatibility không chỉ giữa app và server

Cần xét **App-old ↔ Gateway-new ↔ Server-old/new ↔ Database-new ↔ Worker-old/new ↔ Event schema**. Một migration database có thể đồng thời ảnh hưởng app mới và cũ nếu old worker đọc event JSON không hiểu field. Lập matrix theo **các component cùng tồn tại thực tế**, không nhân mọi tổ hợp lý thuyết vô hạn.

## 20. Deprecation thông minh: đã cảnh báo chưa phải được xóa

Một roadmap ngừng v1 cần có:

1. **Deprecate:** Công bố field/endpoint sẽ ngừng, nêu alternative và thời hạn chính sách.
2. **Instrument:** Đo traffic theo API contract, app release, cohort, device/OS và pending offline work — dữ liệu đã phân loại/redacted.
3. **Educate:** App hiển thị soft update prompt/Help Center; không gây block nhầm khi offline.
4. **Migrate:** Đưa app mới lên store; enterprise distribution/MDM có kế hoạch riêng.
5. **Observe:** Kiểm tỷ lệ active old clients và retry từ outbox, không chỉ request count.
6. **Protect:** Chặn security risk cấp thiết ở server ngay khi cần, có graceful error/recovery.
7. **Stop support:** Chỉ theo policy được phê duyệt, có đường đi rõ cho phiên bản cũ.
8. **Remove:** Gỡ legacy adapter/DB field sau khi chứng minh không còn phụ thuộc và đã qua retention/recovery window.

### 20.1. HTTP Deprecation và Sunset headers

IETF đã chuẩn hóa **Deprecation response header** (RFC 9745) và **Sunset header** (RFC 8594) có thể hỗ trợ thông báo vòng đời của resource/API khi phù hợp. Chúng là **tín hiệu**, không tự buộc app update và không thay UX/policy. Client cũ chưa đọc header vẫn phải có chiến lược. Kiểm đúng syntax theo RFC nếu triển khai; tránh tự invent date format hoặc cho rằng mọi cache/tool tự hiểu.

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Deprecation: @1800000000
Sunset: Wed, 31 Dec 2027 23:59:59 GMT
Link: <https://docs.example.invalid/api-migration>; rel="deprecation"
~~~

**Các giá trị là minh họa**, không phải lịch retirement thật. `Deprecation` timestamp ở dạng Structured Field Date theo RFC 9745; `Sunset` date theo HTTP-date ở RFC 8594. Tránh ghép timestamp/date không cùng mốc sự kiện trong production. Nếu cần lịch cụ thể, một nguồn config được duyệt phải sinh cả hai giá trị nhất quán.

## 21. Offline outbox: một request có thể đến muộn nhiều phiên bản

FieldReports lưu P-104 khi Android 5.6/iOS 3.4 còn ở API v1. Khi người dùng trở lại sau nhiều ngày, backend có thể đã triển khai B3. Không được giả request đang đến **được tạo bởi binary mới nhất** hoặc trạng thái app in-memory còn nguyên.

~~~mermaid
sequenceDiagram
    participant OLD as Old mobile app C1
    participant DB as Durable local outbox
    participant GATE as API compatibility gateway
    participant CORE as Canonical domain & idempotency
    participant S as Backend DB

    OLD->>DB: Save R-104, P-104, owner A/X, schema 1
    Note over OLD,DB: Offline for many days
    GATE-->>GATE: Server B1 to B2 to B3 deployed
    OLD->>DB: Recover P-104 after restart
    DB-->>OLD: Old schema 1 command and attachment refs
    OLD->>GATE: POST legacy v1 P-104
    GATE->>CORE: Validate/map old command, verify A/X
    CORE->>S: Atomic idempotent commit by P-104
    S-->>CORE: Canonical status
    CORE-->>OLD: Legacy-compatible response/ACK
    OLD->>DB: Mark confirmed only on canonical evidence
~~~

### 21.1. Bộ metadata nên có trong outbox

| Field | Tại sao cần | Lưu ý |
| --- | --- | --- |
| operationId=P-104 | Giữ logical identity qua retries/process death | Không tạo ID mới vì timeout |
| operationSchemaRevision=1 | Biết cách parse local persisted command | Phân biệt với backend API major |
| reportId=R-104 | Target resource | Server vẫn phải kiểm ACL |
| ownerAccount=A, ownerTenant=X | Tránh dùng token B/Y | Khóa/ẩn theo account |
| attachment manifest | Khả năng re-read file sau process death | Lưu file durable/checksum |
| localRevision=7 | Conflict/optimistic concurrency | Chú ý revision server riêng |
| retryCount/nextAttemptAt | Backoff và queue behavior | Không dùng client clock làm auth |
| lastRemoteOutcome | PENDING/UNKNOWN/CONFIRMED | Không báo SYNCED giả |
| appBuildAtCreation | Debug/compatibility evidence | Không dùng để cấp quyền |
| environment | Dev/staging/prod scope | Không chuyển cross-env endpoint |

Khi migrate local outbox schema, cần test **đọc data sinh bởi app cũ** chứ không chỉ tạo mới bằng version hiện tại. Mỗi operation có owner/tenant bất biến, append-only events hoặc transaction semantics đủ để recovery; không giảm dữ liệu thành một JSON blob không thể đọc khi app update.

### 21.2. Old client và new client có thể ghi cùng server

Một báo cáo có thể được sửa bởi C1 rồi C2 trên hai thiết bị hoặc bởi worker retry sau khi C2 đã commit. Server cần **revision/ETag/concurrency policy**, không chỉ xử lý last-write-wins dựa timestamp client. Old app không hiểu fields mới không được gửi PATCH/PUT toàn bộ representation cũ rồi vô tình xóa fields mới.

## 22. PUT, PATCH và partial update: xóa dữ liệu ngoài ý muốn

Một thay đổi API thường bị bỏ qua: app cũ gửi toàn bộ report DTO lên server bằng PUT, chỉ chứa fields nó biết. Backend mới có **reviewPolicy** hoặc **redactionStatus**. Nếu PUT được hiểu replace toàn bộ object và server xóa fields không gửi, client cũ có thể làm mất policy mới.

### 22.1. Ba chiến lược bảo vệ

1. **Narrow command endpoints:** Ví dụ `PATCH /reports/R-104/title` hoặc action command với explicit write set.
2. **Typed partial updates:** JSON Merge Patch/JSON Patch khi contract, authorization và concurrency đã được thiết kế; chú ý **null có nghĩa xóa** trong Merge Patch.
3. **Schema-aware server merge:** Legacy adapter chỉ apply các fields mà v1 được phép sửa, preserve server-only/new fields; chạy trong transaction có revision check.

~~~text
BAD:
  server = deserializeOldFullReport()
  database.replaceEntireReport(server)

SAFE:
  principal = authenticate()
  authorize WRITE_TITLE for R-104
  verify If-Match report revision
  apply only approved title change
  keep reviewPolicy and serverOwnership unchanged
~~~

**Không nói rằng PATCH tự động an toàn hơn PUT**: semantics phụ thuộc content type, optimistic concurrency và server implementation. Cả PUT/PATCH có thể gây lost update nếu thiếu ETag/revision checks.

### 22.2. Test hai thiết bị

- C2 thêm reviewPolicy mới và commit revision 8.
- C1 đang offline với revision 7 rồi sửa title.
- C1 reconnect: backend trả 412/409 theo contract, **không xóa reviewPolicy**.
- Client hiển thị conflict/merge flow hoặc pending theo UX; không báo server-confirmed cho attempt thất bại.
- Cần test cùng tenant và cả cross-tenant B/Y để tránh legacy adapter bỏ ACL.

## 23. Idempotency: tương thích là giữ một lần tác động nghiệp vụ

P-104 có thể được gửi từ app v1, app v2 hoặc worker retry sau khi response mất. Backend phải có **idempotency ledger** hoặc equivalent mechanism, scope theo authenticated principal/tenant/operation ID và command semantics.

### 23.1. Không nhầm operation ID với attempt ID

~~~text
Logical operation: P-104
Attempt #1: C1 sends under API v1, backend commits, ACK lost
Attempt #2: C1 retries same P-104
Attempt #3: C2 resumes after local app upgrade, still same P-104

Expected:
  Exactly one canonical report effect.
  Later attempts return/locate the same result.
~~~

Không tạo new operation ID mỗi khi `IOException`, timeout, HTTP 503 hoặc process death. Nếu command payload bị thay đổi nhưng ID giữ nguyên, backend cần **detect mismatch** và trả conflict theo contract, không âm thầm chạy một lệnh khác dưới cùng key.

### 23.2. Retention của idempotency records

Không có một TTL chung áp dụng mọi app. Nếu client có thể offline 45 ngày nhưng backend xóa ledger sau 24 giờ, một retry trễ có thể tạo duplicate effect. Lựa chọn gồm:

- Giữ idempotency record đủ dài theo **max offline retry window + business recovery policy**;
- Dùng **business-unique constraint/immutable operation ID** tồn tại cùng resource nếu cần exactly-once logical effect;
- Sau TTL, yêu cầu reconciliation theo resource/operation canonical ID trước khi retry;
- Có de-duplication và audit cho attachments, event subscriptions, payment-like actions;
- Kiểm state transitions và concurrency khi nhiều requests đến cùng lúc.

**Không cam kết “exactly once network delivery”** khi mạng có retries/loss. Mục tiêu là **one logical business effect** với request retry an toàn; side effects bên ngoài transaction (email, push, object store) cần outbox/event idempotency riêng.

## 24. Authentication và security policy qua nhiều đời app

Server không thể giữ một auth mechanism yếu mãi chỉ vì app cũ cần. Nhưng thay policy đột ngột có thể chặn hàng loạt thiết bị offline chưa nâng cấp.

### 24.1. Các thay đổi dễ phá app cũ

- Thay issuer/audience/JWKS URL mà client refresh-token flow cũ không biết.
- Giảm TTL access token nhưng app cũ không refresh trước background upload.
- Đổi redirect URI/App Links/Universal Links, package signing SHA hoặc bundle association.
- Bắt proof-of-possession/device attestation trong một API nhưng old app chưa tích hợp.
- Bỏ token scope cũ trong khi API adapter vẫn cần nó.
- Nâng TLS protocol/cipher requirements làm old OS không thể kết nối.
- Chuyển token field từ response body sang Set-Cookie khi native SDK cũ không dùng cookie jar.
- Khóa một API v1 vì authorization bug và làm offline operation tồn đọng.

### 24.2. Nguyên tắc xử lý

1. Server **kiểm token và resource ACL** như nhau ở v1/v2; không nới quyền để “giữ client cũ”.
2. Nếu nâng cấp auth được lên kế hoạch, deploy support mới trước, sau đó phát hành mobile, đo migration, cuối cùng gỡ flow cũ.
3. Nếu có **critical exploitable weakness**, security có thể yêu cầu chặn client/endpoint cũ sớm hơn SLA; phải có UX thông báo, recovery và incident governance.
4. Không chấp nhận một header **X-App-Version** do client tự khai như credential để bỏ auth.
5. Để người dùng offline biết cần reauth, giữ durable draft/outbox an toàn; không xóa dữ liệu chỉ vì 401.
6. Access token hết hạn không phải quyền xóa report. Token B/Y không được dùng cho operation A/X.

### 24.3. Biểu đồ auth compatibility

~~~mermaid
flowchart TD
    REQ["Legacy or new client request"] --> TLS{"Supported TLS/session requirements?"}
    TLS -- No --> UX["Safe unsupported/recovery path"]
    TLS -- Yes --> AUTH["Verify token issuer/audience/session"]
    AUTH --> POLICY["Check current resource ACL and security policy"]
    POLICY --> DEC{"Authorized?"}
    DEC -- No --> DENY["Deny with supported error contract"]
    DEC -- Yes --> CAP["Apply version/capability adapter"]
    CAP --> ACT["Execute guarded domain operation"]
~~~

**Thứ tự nghiệp vụ/validation có thể khác** theo framework, nhưng không được có đường v1 bypass các bước bảo mật cần thiết.

## 25. Upload media: protocol cũ và mới cùng tồn tại

Một app cũ có thể upload 12 MiB trong một multipart POST; app mới hỗ trợ chunks, resume token và integrity checks. Chuyển server sang **chunk-only** ngay có thể làm app cũ không gửi được báo cáo.

| Tính năng | Legacy multipart-v1 | Chunked-v2 |
| --- | --- | --- |
| Request | One multipart upload | Initiate/session, chunks, finalize |
| Resumability | Retry full request hoặc staging | Resume missing parts |
| Integrity | Server validates bytes/type/hash | Per-chunk + final manifest/checksum |
| Cancellation | HTTP cancel; canonical status lookup | Cancel session/finalize policy |
| Idempotency | Stable P-104 on logical submission | P-104 + upload session/part IDs |
| Owner/ACL | Backend user/tenant/resource checks | Giống v1, không nới |
| Timeout | REMOTE_UNKNOWN/reconciliation | Per-chunk retry + final canonical ACK |
| Support | Trong cửa sổ C1 còn active | Khi client advertises capability |

### 25.1. Adapter nên dịch semantics, không chỉ bytes

Khi backend tiếp nhận multipart-v1, có thể nội bộ tạo upload session/chunks nhưng client cũ chỉ thấy **v1 response đã cam kết**. Backend cần theo dõi attachment file state, atomic completion và one logical report effect; không trả 200 khi chỉ mới nhận temporary chunk mà chưa commit theo v1 contract.

### 25.2. Kiểm media decoder/OS

Old Android/iOS có thể không hỗ trợ codec mới (HEIC/AVIF, video profile) trong điều kiện nào đó. Nếu server trả media URL format mới, client cũ cần **compatible representation**, thumbnail fallback hoặc thông báo phù hợp. `Accept` image types/capabilities có thể giúp thương lượng; không auto-convert làm mất metadata quan trọng nếu business yêu cầu fidelity.

## 26. Pagination, sorting, time và numerical semantics

Thay đổi **tưởng chừng không breaking** có thể khiến app cũ không tải đúng data.

### 26.1. Pagination

Offset vs cursor: Nếu v1 sử dụng `page=3&size=20`, v2 chỉ nhận `nextCursor`, phải giữ adapter hoặc opt-in; không bỏ params cũ. Cursor v2 có thể chứa version/filters/order và được ký nếu có integrity requirement, nhưng **không thay resource AuthZ**.

### 26.2. Ordering

Một server thay default sort từ `createdAt DESC` sang `updatedAt DESC` có thể khiến old app dùng offset pagination thấy record trùng/bị bỏ sót. Khóa default sorting, định nghĩa tie-breaker ổn định như `(createdAt, id)` hoặc dùng cursor semantics được thương lượng. Test insert concurrent records giữa page requests.

### 26.3. Date/time

Định dạng RFC 3339/ISO-8601 có timezone và `Z` khác epoch seconds/milliseconds. Một con số `1700000000` có thể được hiểu là seconds hoặc ms, chênh nhiều thập kỷ. Chọn rõ units, timezone, fractional precision, leap seconds assumptions và domain semantics (timestamp vs local calendar date). Không thay đổi `dueDate` từ local date sang UTC instant không có migration.

### 26.4. Số tiền, đơn vị và chính xác

Nếu app có IAP/financial actions, amount phải có currency/unit/minor units hoặc decimal semantics rõ; chuyển cents sang dollars là breaking có rủi ro thật. Cẩn thận số lớn vượt IEEE 754 safe integer trên JavaScript consumers; JSON number có giới hạn nếu app/backend dùng nhiều runtime. Nếu chuyển Int32 → Int64, kiểm parser và DB migrations của old clients.

## 27. Push payload và deep links qua nhiều bản phát hành

Server có thể phát push mà app v1 chỉ xử lý một payload key, hoặc app mới đã chuyển deep link route. Người dùng có thể tap notification sau khi một phiên bản đã update/rollback theo OS policies.

### 27.1. Payload tương thích

~~~json
{
  "eventType": "REPORT_UPDATED",
  "reportId": "R-104",
  "eventId": "evt-test-17",
  "dataSchemaVersion": 1,
  "optional": {
    "displayHint": "Report needs attention"
  }
}
~~~

- Push chỉ nên chứa **hint/resource ID**, không full report text, token, file URLs hoặc precise GPS.
- Với old app không hiểu optional nested fields, backend có thể giữ payload v1 đơn giản hoặc route theo known capability/app identity.
- Push token có thể rotate; gửi đúng Android package/iOS bundle/APNs topic và account/tenant binding.
- Notification tap luôn phải xác minh **current session/resource ACL**, kể cả link có domain association hợp lệ.
- Deep link route cũ có thể redirect/navigate sang flow mới, nhưng không chuyển user sang tenant/host khác.
- Nếu server gỡ endpoint v1, một push cũ đang lưu trong notification center có thể mở vào app cũ; cần graceful update/unauthorized UX.

### 27.2. App Links/Universal Links và versioning

Android App Links/iOS Universal Links xác minh quan hệ app↔domain, **không tự xác minh resource ownership**. Không đổi toàn bộ associated domain chỉ để upgrade API nếu có users old; giữ route redirects có giới hạn và backend allowlists/ownership tests.

## 28. Feature flags, server-driven UI và capability mismatch

Feature flags có thể giúp backend rollout một tính năng cho clients hỗ trợ, nhưng cần tách:

- **Client capability**: Binary biết render/function gì.
- **Feature eligibility**: Account/tenant có quyền sử dụng không.
- **Server availability**: Backend endpoint/contract đã triển khai chưa.
- **Business authorization**: User được tác động lên resource này không.
- **Rollout cohort**: Nhóm thử canary/experiment được chọn.

Một flag không được dùng để bỏ qua authorization. Khi client không hỗ trợ `chunked-v2`, flag new upload engine nên default false hoặc backend trả capability fallback. Nếu server tắt feature trong khi outbox chứa command dựa vào feature ấy, cần **deferred/cancel/translate** policy, không âm thầm drop.

### 28.1. Matrix capability ngắn

| Client | `report-v1` | `chunked-v2` | `approval-v2` |
| --- | --- | --- | --- |
| Android 5.6 | Có | Không | Không |
| Android 5.8 | Có | Có | Có |
| iOS 3.4 | Có | Không | Không |
| iOS 3.6 | Có | Có | Có |

Nếu tổ chức thực sự gỡ report-v1, matrix thay đổi và phải chứng minh policy retirement. **Tập capability là mô tả phần mềm**, không là quyền user.

## 29. Telemetry để biết khi nào có thể gỡ legacy

Cần đo có người dùng cũ **thực sự còn hoạt động hoặc vẫn có pending operations** không, thay vì nhìn số downloads của version mới.

| Metric | Công dụng | Giới hạn |
| --- | --- | --- |
| API requests theo contract | Biết v1/v2 traffic thực | Một device retry nhiều lần làm lệch |
| Distinct active installations/builds | Ước lượng phổ phiên bản | Privacy/identifier policy; offline users không hiện |
| Last seen per platform/OS | Chọn thời gian hỗ trợ | Không chứng minh không còn device offline |
| Auth refresh capability failures | Tìm old versions không login được | Có thể do outages |
| Old error parse/unsupported state rate | Phát hiện behavioral break | Client quá cũ có thể không gửi telemetry |
| Idempotency/retry ledger | Theo dõi old P-104 pending/unknown | Không bao quát local-only outbox chưa gửi |
| Upgrade prompt impressions/outcomes | Đánh giá UX/rollout | Không tự chứng minh đã update |
| Client release vs backend deployment | Tìm tương quan regression | App version header có thể bị giả |
| 4xx/5xx theo adapter | Phát hiện old adapter lỗi | Cần tách auth 401 và server 5xx |
| Crash/ANR by client version | Parser/DB migration regression | Bị giới hạn opt-in/SDK support |

### 29.1. Tính tỷ lệ phải có mẫu số

“v1 chiếm 1% requests” khác “v1 có 1% active devices” và khác “v1 còn 1% reports chưa upload”. Một app cũ offline chưa tạo requests **không xuất hiện trong traffic dashboard**; không suy số 0 request là an toàn xóa v1. Định nghĩa cohort/window và uncertainty, bảo vệ privacy.

### 29.2. Telemetry dùng cho vận hành, không là credential

Ghi `platform`, `appBuild`, `apiContract`, `adapterVersion`, `serverDeployment`, `operationStatus`, `errorCode`, `traceId` được redacted/limited. Tránh log access tokens, report body, images/GPS. Có thể kiểm `appVersion` theo build fingerprint/attestation làm tín hiệu bổ sung, nhưng server **không cấp quyền chỉ từ telemetry**.

## 30. Phased rollout backend và app stores có lịch độc lập

### 30.1. Backend deployment

B2 có thể rollout canary theo request/tenant/cohort trong server-controlled environment. Các pod B1/B2 có thể tồn tại đồng thời; schema phải compatible. Định nghĩa rollback/circuit-breaker và metrics cho **mỗi client cohort**.

### 30.2. Android Google Play

Play staged rollouts phân phối phiên bản mới dần tới người dùng đủ điều kiện. Android **Play In-App Updates** có luồng flexible/immediate tùy use case và phạm vi hỗ trợ. API update **không chứng minh** mọi người dùng đã cập nhật, nhất là thiết bị offline, enterprise installs hoặc app không được Play phân phối.

### 30.3. Apple App Store

Apple phased release cho **automatic updates** có lịch từng phần **7 ngày** theo tài liệu App Store Connect; người dùng vẫn có thể **tải bản mới thủ công bất kỳ lúc nào**. Trong phased release, backend phải phục vụ client cũ; pause rollout không cài lại binary cũ cho những người đã nhận. App Store review, thiết bị không tương thích hoặc auto-update tắt có thể kéo dài lifetime của client cũ ngoài 7 ngày.

### 30.4. Điều không được giả định

- Rollout store 100% không chứng minh 100% installed base đã update.
- Một backend deploy thành công không có nghĩa mọi client SDK mới đã vào production.
- Dừng rollout mới không đảm bảo rollback thiết bị đã cài.
- Kill switch UI có thể không chạy trên old/offline client.
- “Mọi app mới nhất” không thể được xác nhận từ một log request thiếu cohort evidence.

### 30.5. Deployment decision table

| Điều kiện | Hành động |
| --- | --- |
| Backend B2 + old C1 tests pass | Có thể canary B2 với monitoring |
| Old C1 parser crash khi nhận enum mới | Giữ legacy mapping, block rollout |
| DB B2 writes phá B1 rolling deploy | Block migration/rollback path |
| New feature chưa có trong old C1 | Capability gate, old behavior preserved |
| Security-critical API v1 vuln | Có thể chặn theo security policy ngay và hỗ trợ recovery UX |
| Store rollout chưa tới nhiều users | Giữ support window và telemetry |
| Legacy traffic gần 0 nhưng offline queue unknown | Không auto-delete; đánh giá retention và risk |
| B2 regression chỉ xảy ra iOS C3 | Pause backend canary/route guard, không chỉ yêu cầu người dùng update |

## 31. Security và privacy: không duy trì lỗ hổng chỉ để giữ API cũ

**Compatibility không được ưu tiên tuyệt đối hơn bảo mật.** Nếu endpoint v1 cho user B/Y đọc R-104 thuộc A/X, không được giữ endpoint thiếu ACL chỉ vì Android 5.6 chưa update. Backend phải vá AuthZ ở **mọi contract versions** hoặc tạm chặn thao tác nguy hiểm có kiểm soát.

### 31.1. Ba loại compatibility exception

| Loại | Ví dụ | Policy nên áp dụng |
| --- | --- | --- |
| Pure UI/API shape | Client cũ chỉ biết trường `displayName` | Adapter, bổ sung mapping, test |
| Business logic mismatch | Client cũ nghĩ 202 là đã confirmed | Server giữ v1 ACK semantics hoặc return error/reconciliation |
| Critical security breach | V1 upload API bỏ tenant ACL | Block/fix ngay, security review và recovery UX |

**Không tạo đường auth yếu riêng cho v1** chỉ để “tránh ảnh hưởng user cũ”. Tất cả clients phải tuân chính sách hiện hành theo thời điểm request. Nếu app quá cũ không thể đạt TLS/credential/attestation/security policy bắt buộc, có thể cần **read-only mode** hoặc **mandatory update** với thông báo minh bạch, nhưng đừng âm thầm làm mất draft offline.

### 31.2. Thông báo nâng cấp và khả năng tiếp cận

- Giải thích thao tác nào bị giới hạn và vì sao, không chỉ hiển thị “Error”.
- Nếu app còn bản nháp offline, hiển thị và bảo vệ dữ liệu local trong phạm vi có thể.
- Đưa người dùng đến đúng store listing hoặc kênh enterprise/MDM hỗ trợ thiết bị.
- Không yêu cầu cài bản mới **không chạy được trên OS hiện có** mà không có phương án hỗ trợ/trích xuất dữ liệu.
- Accessibility/localization: thông báo đọc được bởi screen readers, hỗ trợ offline và không block UI bằng popup lặp vô hạn.
- Nếu có nguy cơ credential compromise, revoke/reauth theo security policy và hiển thị trạng thái an toàn.
- Mọi link upgrade phải dùng validated store host/package/bundle identity, không từ network URL tùy ý không xác minh.

### 31.3. Authorization trên mọi adapter

~~~text
Legacy v1 GET /reports/R-104
  principal = verifyToken()
  authorize principal+tenant+READ permission on R-104
  only then serialize ReportV1

New v2 GET /reports/R-104
  principal = verifyToken()
  authorize same resource policy
  only then serialize ReportV2
~~~

Không gắn quyền vào “endpoint mới” rồi bỏ endpoint cũ ngoài audit. Khi login A logout/B login, worker A không được lấy token B. Server v1 và v2 đều phải từ chối B/Y resource R-104, kể cả thumbnail/signed media URL, bulk export, search và status lookup.

## 32. Contract testing: cả provider lẫn consumer thực

Một OpenAPI diff PASS không chứng minh Kotlin enum parser old chịu được "ARCHIVED", và một Swift unit test PASS không chứng minh backend B3 trả đúng trạng thái sau lost ACK. Cần **consumer tests** chạy với app SDK/binary code từ versions còn hỗ trợ và **provider tests** chạy trên server implementation mới.

### 32.1. Phân lớp kiểm thử

| Tầng | Kiểm gì | Evidence |
| --- | --- | --- |
| Schema lint/OpenAPI diff | Required/optional/type/enum/route changes | Diff report và waiver có owner |
| Provider contract | Response v1/v2 còn đúng với fixtures | Server CI tests |
| Consumer-driven contract | Old consumer assumptions với new provider | Pact hoặc công cụ tương đương, versioned contract results |
| Kotlin/Swift codec | Missing/null/unknown enum, Int64/timestamps | JUnit/XCTest fixtures |
| Backend integration | Per-resource AuthZ/idempotency/ETag | API tests với A/X và B/Y |
| Local migration | DB/outbox tạo bởi C1 đọc trong C2 | Upgrade/downgrade (khi supported) tests |
| Device E2E | App old binary nhận B2 push/deep link/API | Physical device/simulator tùy feature |
| Background reliability | Process death, offline wait, lost ACK | Server ledger + local outbox |
| Canary monitor | Error/crash/sync success by cohort | Redacted dashboards |
| Security regression | Legacy API và new API cùng enforce auth | Negative access tests |

### 32.2. Contract fixtures có version

~~~text
fixtures/
  clients/
    android-5.6/
      report-response-v1.json
      upload-request-schema1.json
      error-envelope-v1.json
    ios-3.4/
      report-response-v1.json
      unknown-status.json
    android-5.8/
      report-response-v2.json
      upload-request-schema2.json
  server/
    b1/
    b2/
    b3/
~~~

**Đây chỉ là cấu trúc minh họa trong bài**, không tạo thêm files trong repository. Mỗi fixture phải có schema/revision/expected behavior và không chứa PII thật. Không copy APK/IPA từ production users để làm test nếu không có phép.

### 32.3. Boundary tests không thể thiếu

- Request v1 không gửi field mới nhưng backend vẫn tính đúng tenant/resource.
- Response v2 có optional field, client v1 không crash/hiển thị sai.
- Unknown enum không map thành CONFIRMED/APPROVED.
- HTTP 202 của flow async không được old client hiểu là business commit nếu contract cũ khác.
- P-104 retry sau ACK mất vẫn one effect.
- 409/412 bảo toàn server fields khi old client PUT toàn bộ DTO cũ.
- 401/403/unsupported-version đưa vào UX đúng, giữ local data.
- v1 adapter không trở thành bypass auth hay quotas.
- Push payload/links dùng bản cũ sau account switch không lộ R-104.
- B1/B2 cùng chạy trong rollout DB expand không làm lỗi ngẫu nhiên.

## 33. Release gates và checklist đánh giá trước khi xóa v1

Một đội có thể thống nhất các **ví dụ gate nội bộ** (không phải SLA Google/Apple):

1. Client versions còn **SUPPORTED** phải đạt regression suite quan trọng trên backend candidate.
2. Tất cả high-risk endpoints v1/v2 có server-side resource authorization và data-leak negative tests.
3. Không có schema/table migration khiến rollback backend trong khoảng canary **không đọc được data mới**, trừ khi roll-forward-only plan được duyệt.
4. Tỷ lệ P-104 **confirmed operations / attempted logical operations** không giảm dưới budget đã đặt, phân tích theo client cohort.
5. Không tăng crash/error code parsing từ app cũ so với baseline đáng kể.
6. Không tăng duplicate business effects, data loss, cross-tenant leak, false confirmation.
7. Có evidence về **active old installations/traffic/pending queue retention**, không tự lấy store download % làm bằng chứng ngừng support.
8. Có cảnh báo update/Read-only/Help với local draft recovery.
9. Có rollback/stop rollout và feature kill switches đã test.
10. Có owner phê duyệt, thời hạn deprecation, incident plan và monitoring sau cutover.

### 33.1. Dừng hỗ trợ là quyết định có chi phí

| Câu hỏi | Điều cần thu |
| --- | --- |
| Có bao nhiêu old clients còn active? | Distinct active cohort/window/privacy-limited estimates |
| Có old devices offline? | Không biết chính xác; ước lượng theo policy và last-seen data |
| Local draft/outbox tồn đọng? | Server ledger, client telemetry và worst-case offline window |
| Old OS không chạy update? | Device distribution/min OS support, customer support plan |
| Client old có security risk? | Severity/exploitability và compensating controls |
| Alternative cho người dùng? | Store update/enterprise rollout/export/support |
| Ai chấp nhận rủi ro? | Product/security/operations owner có quyền |
| Gỡ v1 có reversible không? | Adapter/DB rollback plan, artifact provenance |
| Push links cũ còn có thể tap? | Notification retention/route redirect policy |
| Support deadline được thông báo chưa? | Docs, customer comms, deprecation timeline |

**Đừng cho một con số định lượng giả định như “dưới 1% requests là xóa API” thành quy tắc chung.** Low traffic không suy không còn bản nháp offline hoặc không còn đối tượng bị tổn thương. Ranh giới security đôi khi buộc nghỉ sớm hơn kế hoạch, nhưng cần ghi rõ tradeoff.

### 33.2. Quyết định chuẩn hóa

~~~text
function canRetireLegacyApi(snapshot):
    if snapshot.hasCriticalSecurityRegression:
        return BLOCK_AND_REMEDIATE
    if snapshot.hasSupportedOldClients:
        return KEEP_LEGACY
    if snapshot.hasUnresolvedOfflineRecoveryRisk:
        return KEEP_COMPAT_OR_OFFER_RECOVERY
    if snapshot.missingContractTestsOrRollbackPlan:
        return INSUFFICIENT_EVIDENCE
    if snapshot.deprecationWindowNotCompleted:
        return DEFER
    return APPROVE_CONTROLLED_RETIREMENT
~~~

Pseudocode không tự động hóa business governance; dữ liệu phải có traceability, owner và được rà soát. Nếu v1 hiện đang **critical insecure**, đây có thể là tình huống security emergency cần khóa có kiểm soát thay vì chờ mọi điều kiện của retirement bình thường.

## 34. Postmortem giả định: backend B3 phá Android 5.6

### 34.1. Timeline và hiện tượng

- **Ngày 0:** Android 5.8 và iOS 3.6 đã phát hành, nhưng Android 5.6/iOS 3.4 vẫn có users.
- **Ngày 4:** Backend B2 thêm trạng thái `PAUSED_BY_POLICY` và trả HTTP 202 cho upload async.
- **Ngày 5:** Backend B3 xóa mapper legacy `UPLOADING` và bắt buộc field `schemaRevision`.
- **Ngày 7:** Người dùng Android 5.6 online trở lại; request P-104 schema 1 không có `schemaRevision`, server trả 422; app retry nhiều lần và có thể xóa local outbox vì hiểu sai lỗi.
- **Ngày 8:** Telemetry phát hiện old cohort có tăng `unknown_status`, parser failures, pending operations kéo dài.

**Đây là kịch bản giả định**, không phải sự cố thực tế. Việc local outbox bị xóa là một **rủi ro cần kiểm** chứ không mặc nhiên khẳng định đã xảy ra.

### 34.2. Bằng chứng cần thu

| Evidence | Vì sao |
| --- | --- |
| Old APK/IPA version/binary hash | Xác minh parser/client thật sự |
| Backend B2/B3 deployment IDs | Tìm điểm thay đổi |
| v1 request fixtures và response/error snapshots | Xem breaking schema |
| HTTP status/headers/adapter mapping | 202/422 có đúng legacy contract? |
| Canonical P-104 ledger | Biết server đã commit hay chưa |
| Local outbox migration/retention | Xác định draft có bị mất không |
| Owner/tenant A/X và B/Y negative tests | Bảo đảm không sửa qua bypass |
| Crash/unknown-enum metrics theo cohort | Phân biệt parser bug với auth/network |
| Repro trên device old/OS supported | Validate root cause |
| B3→B2 rollback read-compat test | Rollback có an toàn không |

### 34.3. Khắc phục và học được

1. Ngăn rollout B3 và bảo tồn dữ liệu, không chạy destructive cleanup.
2. Khôi phục legacy adapter hỗ trợ request schema 1, default/validate `schemaRevision` trong phạm vi v1; không default tenant.
3. Giữ response v1 `UPLOADING` cho canonical pending/unknown, không báo Confirmed.
4. Thêm Kotlin/Swift unknown-state fallback vào **bản app mới**, nhưng vẫn giữ backend compatibility cho app đã phát hành.
5. Bổ sung provider/consumer tests cho Android 5.6/iOS 3.4 trước mỗi Bx rollout.
6. Giám sát lại P-104 confirmed count, 422/409, duplicate attempts và local drafts.
7. Chỉ lên kế hoạch contract/drop khi có đủ dữ liệu về support window, offline clients và rollback.
8. Với security bug bắt buộc dừng v1, phát hành thông báo update/recovery và đánh giá các bản nháp chưa sync.

**Nguyên nhân gốc:** Backend được triển khai với giả định tất cả clients đã hiểu schema mới. Sửa đúng là **hợp đồng có version, tests của consumer cũ, migration theo nhiều giai đoạn, data invariants và release gates**, không chỉ tăng retry hoặc tăng timeout.

## 35. Checklist từng giai đoạn trước, trong và sau backend release

### 35.1. Trước khi deploy

- [ ] Liệt kê client/build versions còn hỗ trợ và capabilities tương ứng.
- [ ] Có matrix Android/iOS + backend + schema + background worker.
- [ ] Đánh giá OpenAPI/schema diff và semantic changes.
- [ ] Chạy provider tests cho legacy v1 request/response/error.
- [ ] Chạy old Kotlin/Swift codec tests với response mới.
- [ ] Kiểm permission/tenant/resource ACL ở mọi route.
- [ ] Verify old offline outbox payloads vẫn được server parse.
- [ ] Kiểm idempotency P-104/lost-ACK/ETag/concurrency.
- [ ] Schema expand trước code mới; rolling B1/B2 được test.
- [ ] Feature flags/capabilities không expose new states cho unsupported clients.
- [ ] Có deprecation docs/updated help và timing nếu cần.
- [ ] Có rollback/canary policy với owner.

### 35.2. Khi đang rollout

- [ ] Canary backend B2 theo traffic/cohort có control.
- [ ] Giám sát requests/response/error codes theo API contract.
- [ ] Giám sát client old parser/crashes và confirmed report outcomes.
- [ ] Không trộn per-attempt requests với per-logical-operation success.
- [ ] Không dùng one overall error rate che regression của client ít dùng.
- [ ] Không xóa legacy DB column trong cửa sổ rolling.
- [ ] Theo dõi duplicate/pending operations và push/deep link failures.
- [ ] Pausing backend rollout không ảnh hưởng durable outbox.
- [ ] Kiểm access logs đã redacted; không lộ tokens/media.

### 35.3. Sau deploy và trước contract phase

- [ ] Xác minh B1/B2 compatibility/canary rollback hoặc roll-forward plan.
- [ ] Đo old-client cohorts qua cửa sổ quan sát được phê duyệt.
- [ ] Xác minh deprecation notices tới supported channels.
- [ ] Kiểm users trên old OS không nâng cấp được.
- [ ] Lập quyền owner chấp nhận residual risks/offline data recovery.
- [ ] Không dùng store update percentage làm installed-version truth.
- [ ] Chỉ remove adapter sau tests chứng minh hết dependency.
- [ ] Thêm regression cases cho từng incident và code path cũ.
- [ ] Có plan restore support nếu v1 traffic bất ngờ quay lại.
- [ ] Định kỳ review tài liệu compatibility matrix/schemas và archive evidence.

## 36. Ma trận 100 ca kiểm thử tương thích — CMP001–CMP100

Các mã **CMP001–CMP100** dưới đây là **kế hoạch kiểm thử gợi ý, chưa phải kết quả thực thi**. Mọi ca dùng synthetic FieldReports fixtures, tài khoản **A/X** và **B/Y**, R-104 và P-104 trong staging/test được phép. Với mỗi case cần ghi client binary/build/OS, backend deployment, API contract, initial DB/outbox state, action, expected outcome, server-side evidence và kết quả PASS/FAIL/INCONCLUSIVE. Không chạy destructive thử nghiệm trên production data.

### 36.1. Version matrix, schema và response compatibility — CMP001–CMP020

| Mã | Tình huống | Kết quả cần chứng minh |
| --- | --- | --- |
| **CMP001** | Android 5.6 gọi B2 GET report v1 | Parse thành công, semantic v1 giữ nguyên |
| **CMP002** | iOS 3.4 gọi B2 GET report v1 | Parse thành công, render đúng |
| **CMP003** | Android 5.8 gọi B2 v2 endpoint | Nhận v2 format/capabilities đúng |
| **CMP004** | iOS 3.6 gọi B2 v2 endpoint | Nhận v2 format/capabilities đúng |
| **CMP005** | v1 response có optional field mới | Parser cũ không lỗi nếu đã cam kết ignore unknown |
| **CMP006** | v1 response bị xóa required id | Contract test fail |
| **CMP007** | v1 required revision đổi int thành object | Breaking change bị phát hiện |
| **CMP008** | v1 non-null status chuyển thành null | Consumer test fail/fallback có kiểm soát |
| **CMP009** | Optional field absent | Client dùng default đúng |
| **CMP010** | Optional field explicit null | Không làm crash/khác semantic ngoài contract |
| **CMP011** | Optional field empty string | Không tự coi là permission to edit |
| **CMP012** | Backend trả unknown enum value | Old client non-destructive fallback hoặc v1 mapping |
| **CMP013** | Unknown status bị map thành CONFIRMED | Test phải FAIL |
| **CMP014** | Existing enum value đổi business meaning | Behavioral contract test fail |
| **CMP015** | Backend bổ sung required request field | Old schema 1 vẫn được nhận qua adapter/contract |
| **CMP016** | Request schema field có extra unknown | Server validation policy rõ và an toàn |
| **CMP017** | API major v1/v2 mapping khác nhau | Đúng contract từ route/header |
| **CMP018** | X-App-Version bị sửa tùy ý | Không cấp quyền dựa version string |
| **CMP019** | V1 endpoint bị remove khi C1 vẫn supported | Release gate BLOCK |
| **CMP020** | OpenAPI diff PASS nhưng old consumer crash | Behavioral E2E gate FAIL |

### 36.2. Kotlin/Swift codecs, errors, pagination và cache — CMP021–CMP040

| Mã | Tình huống | Kết quả cần chứng minh |
| --- | --- | --- |
| **CMP021** | Kotlinx ignoreUnknownKeys nhận field mới | Decode không mất required fields |
| **CMP022** | Kotlin status string gặp UNKNOWN | Domain state Unsupported, không Confirmed |
| **CMP023** | Kotlin required field thiếu | Typed error, không silent success |
| **CMP024** | Kotlin Int64 revision vượt Int32 | Không overflow nếu wire schema Long |
| **CMP025** | Swift Codable nhận unknown JSON key | Decode bình thường khi keys bắt buộc hợp lệ |
| **CMP026** | Swift enum raw value chưa biết | Safe fallback/domain error |
| **CMP027** | Swift optional field missing/null | Behavior theo schema đã định |
| **CMP028** | Swift decoder nhận wrong type | Typed failure, user-safe error |
| **CMP029** | HTTP 202 async response từ B2 đến C1 | Không báo SERVER_CONFIRMED trước canonical ACK |
| **CMP030** | HTTP 204 với body absent | Old parser chỉ được nhận nếu contract cho phép |
| **CMP031** | HTTP 401 cho expired token | Refresh/reauth, không xóa draft |
| **CMP032** | HTTP 403 cho B/Y R-104 | Backend deny, no body leak |
| **CMP033** | HTTP 409 do revision conflict | Không ghi đè content server |
| **CMP034** | HTTP 412 do If-Match cũ | Client conflict/reconcile |
| **CMP035** | HTTP 429 + Retry-After | Retry/backoff đúng policy |
| **CMP036** | RFC 9457 Problem Details gửi tới legacy client | Legacy error mapper hoặc negotiated format |
| **CMP037** | Localized error message đổi | Logic vẫn dựa machine code |
| **CMP038** | Cursor pagination v2 trên v1 page=2 | Adapter hoặc explicit unsupported, không mất records |
| **CMP039** | Default sort đổi trong B2 | Contract/test catches changed ordering |
| **CMP040** | Vary/cache thiếu contract scope | Không gửi v2 response từ cache cho v1 |

### 36.3. Offline outbox, concurrency, migrations — CMP041–CMP060

| Mã | Tình huống | Kết quả cần chứng minh |
| --- | --- | --- |
| **CMP041** | C1 offline 14 ngày rồi gửi P-104 schema 1 | B3 vẫn tiếp nhận nếu C1 supported |
| **CMP042** | App C1 process chết trước upload | Outbox R-104/P-104 vẫn durable |
| **CMP043** | C1 tạo outbox, app update C2 rồi resume | Local schema migrated, same P-104 |
| **CMP044** | C1 chưa import đủ 3 ảnh nhưng UI báo Saved | Test FAIL, no false durable success |
| **CMP045** | Backend commit P-104 rồi ACK mất | Retry/reconcile cùng ID, one effect |
| **CMP046** | P-104 retry tạo P-105 | Integrity regression test FAIL |
| **CMP047** | Hai phiên bản app gửi cùng P-104 đồng thời | Atomic idempotency ledger one effect |
| **CMP048** | Same P-104 nhưng command digest thay đổi | Conflict, không execute command khác |
| **CMP049** | Ledger TTL ngắn hơn permitted offline window | Policy/correctness test fail |
| **CMP050** | Worker đọc owner A/X sau B/Y login | Không dùng B token |
| **CMP051** | Client C1 PUT toàn bộ old DTO sau C2 thêm field mới | Server preserve new field hoặc 409/412 |
| **CMP052** | Client C1 sửa stale revision 7, server revision 8 | Không lost update |
| **CMP053** | Backend B2 thêm nullable DB column | B1 rolling pods vẫn hoạt động |
| **CMP054** | B2 viết new enum B1 worker không hiểu | Bridge/compatibility test fail nếu không hỗ trợ |
| **CMP055** | Backfill chạy lại sau crash | Idempotent, no duplicated rows |
| **CMP056** | V1 read trong lúc schema dual-write | Không có divergence/lost data |
| **CMP057** | Old attachment multipart upload đến B3 | B3 adapter xử lý theo v1 semantics |
| **CMP058** | Chunked v2 finalization timeout | Canonical status đúng, no fake success |
| **CMP059** | Old codec không decode media mới | Compatible media representation/fallback |
| **CMP060** | DB contract phase khi old outbox chưa xử lý | Retirement gate BLOCK |

### 36.4. Auth, media, links, push, rollout — CMP061–CMP080

| Mã | Tình huống | Kết quả cần chứng minh |
| --- | --- | --- |
| **CMP061** | Backend B2 yêu cầu TLS mới trên old OS | Mô hình compat/security policy/UX rõ |
| **CMP062** | v1 API bỏ qua per-resource ACL | Security gate FAIL |
| **CMP063** | B/Y GET R-104 trên v1 | Denied giống v2 |
| **CMP064** | B/Y GET IMG-1 URL trên legacy endpoint | Denied, no signed URL |
| **CMP065** | v1 token audience từ IdP cũ không còn hợp lệ | Migrate/reauth policy, không bypass |
| **CMP066** | Client gửi fake X-App-Version=5.8 | Không có quyền mới |
| **CMP067** | A session revoked khi worker retry | Reauth/pending, no unauthorized send |
| **CMP068** | New server báo approval required cho old app | No unauthorized approval action |
| **CMP069** | New backend trả wrong owner report metadata | Client/backend tests reject/leak gate fail |
| **CMP070** | V1 push payload chứa event mới | Old receiver ignores safely/legacy response |
| **CMP071** | V1 push link sau app update | Route vẫn hợp lệ và authorization đúng |
| **CMP072** | Old app tap notification khi B login | Không render R-104 A/X |
| **CMP073** | Android App Links route đổi từ /r/ sang /reports/ | Legacy redirect/route support theo policy |
| **CMP074** | iOS Universal Link đến old binary | Nêu rõ fallback, không bypass auth |
| **CMP075** | C1 chỉ hỗ trợ JPEG nhưng server trả HEIC-only | Media compatibility test FAIL |
| **CMP076** | C1 upload multipart 12 MiB, B3 chunked nội bộ | V1 ACK semantics và integrity giữ |
| **CMP077** | Server 503 làm C1 retry storm | Rate-limit/backoff and budgets applied |
| **CMP078** | C1 request có content type cũ | Adapter nhận theo support policy |
| **CMP079** | App Store phased release ngày đầu | Old clients vẫn được phục vụ |
| **CMP080** | Play rollout paused khi B2 đã deploy | Backend không giả mọi device đã update |

### 36.5. Retirement, monitoring, incident, release gates — CMP081–CMP100

| Mã | Tình huống | Kết quả cần chứng minh |
| --- | --- | --- |
| **CMP081** | Dashboard v1 requests gần 0 | Không tự suy offline devices=0 |
| **CMP082** | v1 active clients ít nhưng high-impact users | Risk decision có owner/mitigation |
| **CMP083** | MinimumSupportedBuild tăng trước khi store có update | Gate fail/UX recovery |
| **CMP084** | App mới không hỗ trợ old OS | Có migration/support/export policy |
| **CMP085** | Soft update prompt khi app offline | Local content vẫn accessible theo policy |
| **CMP086** | Forced update không có route trên enterprise app | Support path rõ, không kẹt user |
| **CMP087** | 426 bị dùng làm version upgrade không có Upgrade header | Protocol contract test fail |
| **CMP088** | Deprecation/Sunset header format sai | RFC-aware header validation fail |
| **CMP089** | Sunset date trước Deprecation date | Schedule validation fail |
| **CMP090** | App không đọc deprecation header | UX/support communications riêng |
| **CMP091** | Canary B2 làm Android C1 unknown enum crash | Pause rollout/fix legacy mapping |
| **CMP092** | Backend B2 rollback B1 không đọc DB row mới | Rollback plan fail; roll-forward needed |
| **CMP093** | B3 gỡ v1 adapter trước support deadline | BLOCK normal retirement |
| **CMP094** | Critical security vulnerability chỉ có ở v1 | Security override, guarded denial/recovery |
| **CMP095** | Unknown status/error metrics tăng theo old cohort | Alert & triage theo version |
| **CMP096** | Crash rate cải thiện tổng thể nhưng C1 bị regress | Cohort-specific gate fails |
| **CMP097** | Contract test flaky: fail rồi rerun pass | Giữ history/triage; không auto green |
| **CMP098** | Required old device/test binary không sẵn | INCONCLUSIVE, không tuyên bố verified |
| **CMP099** | B/Y đọc được R-104 qua legacy v1 | **BLOCK** và incident triage |
| **CMP100** | Old/new contracts, auth, offline, rollout tests đủ | PASS theo policy, lưu evidence |

### 36.6. Mẫu report cho từng case

~~~text
Test ID: CMPxxx
Requirement/consumer assumption:
Client platform/build/OS/package:
Backend deployment Bx and DB schema:
Contract version/capabilities and relevant feature flags:
Fixture: A/X, R-104, 3 synthetic images 12 MiB, P-104
Preconditions: local outbox, auth, network, cache, rollout cohort
Request/response/status code and schema:
Expected user-visible state:
Observed server business effect and idempotency ledger:
Expected/observed tenant ACL:
Artifacts: redacted logs, encoded fixture, test report:
Result: PASS | PRODUCT_FAILURE | TEST_FAILURE |
        INFRA_FAILURE | INCONCLUSIVE | UNSUPPORTED | FLAKY
Owner and release gate:
~~~

**Quy tắc trung thực:** Không đánh PASS chỉ vì có test plan; một case cần actual observed evidence. Nếu không có binary Android 5.6 để chạy E2E, có thể dùng preserved SDK tests/fixtures làm bằng chứng **một phần**, nhưng phải ghi coverage gap cho real-client behavior. Nếu một request chỉ thành công vì test mock bỏ auth, không suy server production an toàn.

## 37. Bài tập thực hành: nâng backend mà Android/iOS cũ vẫn hoạt động

### 37.1. Đề bài và dữ kiện giả định

Bạn là mobile/backend engineer bảo trì **FieldReports**, có Android, iOS, REST/JSON API, local offline storage, upload media và worker nền. Backend hiện là **B1**; đội muốn triển khai **B2**, rồi **B3**, trong khi store còn nhiều phiên bản app.

**Phiên bản ứng dụng và khả năng (giả định):**

| Client | Contract | Upload | JSON decode | Offline storage |
| --- | --- | --- | --- | --- |
| Android 5.6 | v1 | multipart-v1 | Strict enum DRAFT/PENDING/CONFIRMED | Outbox schema 1 |
| Android 5.7 | v1 | multipart-v1 | Ignore unknown JSON keys, strict status enum | Outbox schema 1/2 |
| Android 5.8 | v2+v1 fallback | chunked-v2 | Unknown status fallback | Outbox schema 2 |
| iOS 3.4 | v1 | multipart-v1 | Swift Codable with strict known enum | Outbox schema 1 |
| iOS 3.5 | v1 | multipart-v1 | Unknown optional keys supported | Outbox schema 1/2 |
| iOS 3.6 | v2+v1 fallback | chunked-v2 | Unknown status fallback | Outbox schema 2 |

**Nghiệp vụ:** An **A/X** lưu R-104 và ba ảnh synthetic tổng **12 MiB**, tạo operation **P-104** trong outbox bằng Android 5.6. App offline **14 ngày**, backend được nâng từ B1→B2 rồi B3. Bình **B/Y** không có quyền xem R-104. Khi A trở lại, C1 phải gửi/đối soát P-104 mà **không mất draft, không duplicate effect và không lẫn token B**.

**Backend changes đề xuất:**

- B2 thêm optional `syncHint`, một enum status mới **PAUSED_BY_POLICY**, một field request mới **schemaRevision**, và tính năng chunked-v2.
- B2 có thể trả **HTTP 202** cho async upload, trong khi v1 trước đây chỉ báo `DONE` sau canonical commit.
- B3 dự định bỏ `status` legacy, bỏ multipart-v1 và bắt `schemaRevision=2` cho mọi request.
- Cần đổi DB `reports.status` thành `sync_phase`/`sync_reason` bằng expand/migrate/contract.
- Backend đã có idempotency ledger với P-104; ledger retention hiện **30 ngày** theo giả định.
- Nếu server đã commit P-104 nhưng ACK mất, C1 sẽ retry cùng P-104 khi có mạng.
- Có **10.000 active installations** quan sát trong kỳ giả định; **400 old clients** trong đó, và **640/8.000 API requests** tới v1. **Đây không phải bằng chứng về số offline devices**.

**Điều kiện chính sách giả định:** Old clients trên bảng trên vẫn được hỗ trợ cho tới khi có quyết định retirement riêng; không có lệnh xóa v1 được phê duyệt. Một sự cố critical security có thể áp đặt chặn khẩn cấp với recovery UX. Không dùng dữ liệu người dùng thật hay destructive production test.

### 37.2. Các phát biểu cần phản biện

~~~text
A. Store đã có Android 5.8 nên Android 5.6 không tồn tại.
B. App Store phased release hoàn tất sau 7 ngày nghĩa là mọi iPhone đã update.
C. Thêm enum value PAUSED_BY_POLICY chắc chắn additive.
D. Kotlin parser ignoreUnknownKeys cũng hiểu được mọi enum.
E. Swift Codable bỏ unknown keys nên semantic luôn tương thích.
F. HTTP 202 Accepted có nghĩa backend đã commit.
G. Client version header 5.8 đủ để cấp quyền admin.
H. Backend có /v2 nên /v1 có thể bỏ server AuthZ.
I. Thêm required schemaRevision=2 an toàn vì app mới gửi.
J. Client cũ PUT report cũ không thể xóa field mới.
K. Timeout chứng minh server chưa tạo report.
L. Retry cùng P-104 luôn an toàn dù command payload đổi khác.
M. Ledger 30 ngày nghĩa là mọi thiết bị offline đều được bảo vệ mãi.
N. v1 requests gần 0 thì có thể xóa v1 ngay.
O. Forced update có thể cài được trên mọi old OS.
P. HTTP 426 là chuẩn yêu cầu nâng version app.
Q. Chỉ kiểm OpenAPI diff là đủ, không cần chạy client cũ.
R. Rollback backend B3→B1 luôn an toàn khi DB đã đổi.
S. B/Y có token hợp lệ thì đọc được R-104 qua legacy v1.
T. Mọi field nullable/optional đều có thể mặc định bằng null.
~~~

### 37.3. Nhiệm vụ

1. Giải thích backward/forward/wire/behavioral/data/security compatibility theo **hướng client–server cụ thể**.
2. Vẽ DFD có C1/C2 clients, API gateway, v1/v2 adapters, auth, domain core, DB, media và idempotency ledger.
3. Lập compatibility matrix B1/B2/B3 × Android 5.6/5.7/5.8 × iOS 3.4/3.5/3.6.
4. Phân loại từng thay đổi B2/B3 là additive, breaking hoặc conditionally safe; nêu giả định.
5. Chỉ ra **ít nhất 12 lỗi** trong A–T và biện pháp tương ứng.
6. Thiết kế v1 response mapping cho canonical REMOTE_PENDING_POLICY và REMOTE_UNKNOWN, tuyệt đối không map thành CONFIRMED.
7. Viết Kotlin decoder với `ignoreUnknownKeys`, required fields và unknown enum fallback.
8. Viết Swift `Decodable` DTO và domain mapping an toàn cho status chưa biết.
9. Thiết kế legacy error envelope và RFC 9457 Problem Details v2, không parse theo localized message.
10. Giải thích vì sao 426 không là status chuẩn duy nhất cho app-version retirement; đề xuất machine-readable code/UX.
11. Thiết kế endpoint hoặc Accept/capabilities negotiation để old clients nhận v1 schema.
12. Viết server pseudocode ánh xạ request schema1/schema2 sang canonical command và cùng AuthZ/idempotency.
13. Lập kế hoạch DB **expand/migrate/contract** để B1/B2 cùng chạy trong rolling deploy.
14. Thiết kế test old Android C1 PUT revision 7 sau khi server revision 8 có field mới; chống lost update.
15. Thiết kế P-104 ledger key scope, command digest và TTL/reconciliation policy với 14 ngày offline, ledger 30 ngày.
16. Mô tả **lost ACK**: backend đã commit nhưng client chưa thấy ACK; test expected one business effect.
17. Giải thích vì sao outbox cần schema revision, owner, tenant, file manifest, environment và ID ổn định.
18. Lập test B/Y yêu cầu R-104 qua cả v1/v2, thumbnail, export và status lookup; không lộ nội dung.
19. Thiết kế fallback khi client cũ không hỗ trợ chunked-v2; không bật v2 chỉ vì backend đã deploy.
20. Phân biệt v1 offset pagination/v2 cursor, enum và timestamps khi response chuyển đổi.
21. Tính **tỷ lệ active old clients** và **tỷ lệ requests v1** từ bảng dữ liệu; giải thích vì sao hai mẫu số khác nhau.
22. Đề xuất soft update, read-only mode hoặc security-mandated update cho client old OS không hỗ trợ bản mới.
23. Chọn ít nhất **50 ca CMP001–CMP100**, ghi preconditions, expected assertions và evidence layers.
24. Viết timeline B1→B2→B3 có canary, metrics, stop/rollback và retirement decision.
25. Đề xuất release gate và postmortem khi B3 đã xóa v1 adapter khiến Android 5.6 không sync được.

### 37.4. Mẫu bài nộp

~~~text
A. Requirements and version policy
  Android 5.6/5.7/5.8; iOS 3.4/3.5/3.6
  Backend B1/B2/B3 and API contracts
  Support window/retirement/security override

B. Architecture and contract
  DFD and v1/v2 adapter mapping
  Request/response/error/HTTP semantics and ACL

C. Data and offline
  R-104, three synthetic images 12 MiB
  P-104 schema 1/2, owner A/X, device lifecycle
  Idempotency ledger, conflict handling, DB migration

D. Tests
  Selected CMPxxx, expected/actual and test evidence
  JSON codec, backend, device and rollout conditions

E. Observability
  Client cohorts, v1 traffic, crashes, 4xx/5xx
  Confirmed operations and data integrity

F. Decision
  PASS / BLOCK / INCONCLUSIVE
  Risk owner, rollback/recovery and communications
~~~

### 37.5. Phần tự đối chiếu — chỉ xem sau khi tự làm

**Số liệu:** 400/10.000 = **4% active observed installations** thuộc nhóm old; 640/8.000 = **8% observed API requests** thuộc v1. Không gộp hai mẫu số, không suy 4% mọi thiết bị trong toàn bộ installed base và không suy thiết bị không gửi request đã upgrade. Một client cũ retry nhiều lần làm request share cao hơn device share.

**Mốc offline và TTL:** 14 ngày nhỏ hơn 30 ngày, nên trong tình huống **cụ thể này** ledger P-104 **có thể vẫn còn** nếu key/record được tạo khi attempt đầu tiên và retention được tính đúng theo contract; không thể suy chỉ từ “app offline 14 ngày” vì P-104 có thể chưa từng gửi đến backend, hoặc record bắt đầu từ thời điểm khác. Nếu offline 45 ngày và ledger chỉ có TTL 30 ngày, cần canonical reconciliation/business unique ID hoặc một policy tránh duplicate trước retry.

**Schema B2:** `syncHint` optional là conditionally additive nếu parser v1 chịu được unknown keys. `PAUSED_BY_POLICY` là breaking với strict enum client cũ nếu server gửi thẳng. `schemaRevision` required là breaking cho v1. HTTP 202 không đồng nghĩa commit. Chunked-v2 không thể thay multipart-v1 khi clients cũ vẫn supported.

**B3:** Bỏ `status`, multipart-v1 và bắt schema2 là breaking. B3 chỉ có thể làm nếu giữ adapters/legacy contract hoặc đã retirement theo policy và có recovery. Schema DB expand phải trước code B2; B1/B2 mixed deployments phải có read/write compatibility; không DROP legacy status khi B1 còn cần.

**Security:** Version header là untrusted input; mọi endpoints v1/v2 phải kiểm principal/tenant/report ACL. User B/Y bị từ chối với R-104 dù nó biết ID hoặc dùng old API; không dùng auth exception để duy trì app cũ.

**Lost ACK:** Một logical operation P-104 có thể có nhiều attempts nhưng backend có **một canonical side effect**. Client chỉ báo SERVER_CONFIRMED khi có ACK/reconciliation. Command digest mismatch cùng ID phải tạo conflict, không xử lý như business operation mới âm thầm.

**Old app update:** Store rollout không bảo đảm mọi người đã update; Android Play In-App Updates và iOS App Store phased release là cơ chế/phân phối, không thay API support policy. Forced update của app không chạy trên old OS cần support/retention/export path phù hợp. Một deprecation header không tự khiến old app hiểu.

**Bằng chứng:** Old APK/IPA hoặc preserved consumer tests, fixture JSON, backend B2/B3 provider results, canonical ledger, negative AuthZ tests, canary telemetry theo cohort và data recovery. Nếu chưa chạy thật, ghi **PLANNED/INCONCLUSIVE** thay vì PASS.

## 38. Checklist giữ tương thích API khi nâng backend

Checklist này là **công cụ review**, không phải giấy chứng nhận. Mỗi mục cần owner, client/backend versions và evidence. Nếu một tiêu chí không áp dụng thì ghi lý do; nếu chưa thử được thì ghi **INCONCLUSIVE**, không tự đánh dấu PASS.

### 38.1. Chính sách support và inventory

- [ ] Có danh sách các Android/iOS app builds đang được hỗ trợ.
- [ ] VersionName/marketing version được phân biệt versionCode/CFBundleVersion.
- [ ] Có API contract version hoặc capabilities cho từng build.
- [ ] Có DB schema revision và outbox format revision.
- [ ] Có danh sách backend Bx versions cùng tồn tại khi rolling deploy.
- [ ] Có khách hàng enterprise/MDM và old OS cần support riêng.
- [ ] Không lấy store latest version làm toàn bộ installed base.
- [ ] Không lấy 100% phased rollout làm bằng chứng mọi user đã update.
- [ ] Có support/deprecation/retirement owner và timeline.
- [ ] Có trường hợp security emergency override với decision records.
- [ ] Có plan với thiết bị không đủ OS để cài bản mới.
- [ ] Có phương án hỗ trợ draft offline chưa đồng bộ.

### 38.2. API schema và HTTP semantics

- [ ] OpenAPI/JSON schema của v1/v2 được versioned và review.
- [ ] Request required/optional/null/default fields được mô tả rõ.
- [ ] Response required fields/types giữ như contract.
- [ ] Thêm enum value được kiểm với strict old client decoder.
- [ ] Unknown enum không được map thành CONFIRMED/APPROVED.
- [ ] Timestamp timezone/units và numeric precision ổn định.
- [ ] Server không yêu cầu schemaRevision mới ở old request nếu vẫn supported.
- [ ] HTTP 200/201/202/204 có meaning không phá app cũ.
- [ ] Lỗi 401/403/404/409/412/429/5xx được xử lý đúng.
- [ ] 426 không bị dùng sai semantics protocol upgrade.
- [ ] Machine-readable error code ổn định, không parse localized message.
- [ ] RFC 9457 Problem Details không phá legacy error parser.
- [ ] Response cache/Vary/ETag phân biệt contract/tenant đúng.
- [ ] Pagination offset/cursor/default sort không thay âm thầm.
- [ ] Image/media MIME/codec/upload protocol có fallback theo capabilities.
- [ ] Deep link/push payload cũ vẫn có route an toàn.
- [ ] Không có response chứa secrets hoặc unauthorized fields.

### 38.3. Kotlin/Swift client consumers

- [ ] Test Android 5.6/5.7/5.8 (hoặc các builds supported thực).
- [ ] Test iOS 3.4/3.5/3.6 (hoặc các builds supported thực).
- [ ] Kotlinx Serialization unknown-field policy được khai báo.
- [ ] Kotlin required field thiếu/type sai không báo thành công giả.
- [ ] Swift Codable optional fields missing/null được kiểm.
- [ ] Swift enum case mới không gây crash nếu server có thể gửi.
- [ ] Unknown statuses hiển thị pending/unsupported an toàn.
- [ ] Server response v1 được test bằng old binary/consumer contracts.
- [ ] Client mới được test fallback với B1 nếu có rollout overlap.
- [ ] Old app không xóa outbox khi gặp 401/403/422 không dự kiến.
- [ ] Không apply response A/X đến muộn lên session B/Y.
- [ ] Runtime capability negotiation không được dùng làm AuthZ proof.
- [ ] Không tự bật feature mới khi server chưa hỗ trợ.
- [ ] Offline default config vẫn dùng allowed API host/auth realm.

### 38.4. Backend adapters và schema migration

- [ ] Legacy v1 và v2 cùng đi qua current server AuthN/AuthZ.
- [ ] Backend bảo vệ READ/WRITE/DELETE/EXPORT cho R-104.
- [ ] B/Y không thể đọc ảnh/metadata R-104 qua endpoint cũ.
- [ ] Adapter mapping hiểu semantic v1/v2, không chỉ đổi tên field.
- [ ] Không có default account/tenant/role đặc quyền khi input thiếu.
- [ ] Schema expand trước khi backend version mới cần column.
- [ ] Old service pods/workers vẫn đọc DB rows được sau expand.
- [ ] Dual-read/dual-write có consistency checks và authority rõ.
- [ ] Backfill có batch, idempotency, audit, failure recovery.
- [ ] Rollback B2→B1 được kiểm hoặc có roll-forward-only plan.
- [ ] Contract/drop legacy fields chỉ sau retirement evidence.
- [ ] Không có endpoint v1 thiếu rate limit, auth hoặc quotas.
- [ ] Media file/object store ACL giống nhau ở mọi adapters.
- [ ] Schema migration không tự xóa dữ liệu của old clients.

### 38.5. Offline data và concurrency

- [ ] R-104 local commit bền trước khi app báo LOCAL_SAVED.
- [ ] Ảnh synthetic được staging bền, checksum/refs đúng.
- [ ] Outbox P-104 lưu owner A/X, tenant X, env, schema revision.
- [ ] OperationId ổn định qua retries và process death.
- [ ] Backend idempotency key scoped principal/tenant/command.
- [ ] Same key nhưng khác command digest được xử lý conflict.
- [ ] Idempotency retention phù hợp offline/recovery window.
- [ ] Commit rồi lost ACK có canonical reconciliation.
- [ ] UI SERVER_CONFIRMED chỉ khi có server evidence.
- [ ] 409/412 và If-Match bảo vệ revision/new server fields.
- [ ] Old client PUT/PATCH không ghi đè policy mới vô ý.
- [ ] Worker không dùng credential B cho operation A.
- [ ] Retry không busy-loop hoặc gây duplicate business effects.
- [ ] Background scheduler trì hoãn không làm biến request thành incompatible.
- [ ] Local schema migration test bằng dữ liệu thực sự tạo bởi old app.
- [ ] No cross-environment drift khi client được cài/update lại.

### 38.6. Auth, privacy và update UX

- [ ] Token issuer/audience/expiry/refresh policies tương thích theo window.
- [ ] Old clients không bypass current security policy.
- [ ] Nâng TLS/cipher requirements có đánh giá old OS compatibility.
- [ ] Capability/app version headers không được tin để cấp quyền.
- [ ] Push/Universal Links/App Links không cấp quyền truy cập resource.
- [ ] Notifications gửi tới đúng bundle/package/account binding.
- [ ] Crash/analytics có version/contract data với privacy controls.
- [ ] Không log raw token, report body, ảnh hoặc precise GPS.
- [ ] Mandatory update nếu cần có message, help route và accessibility.
- [ ] Old OS không update được có support/export/recovery plan.
- [ ] Không buộc update chỉ do một unknown display-only field khi server có thể map.
- [ ] Critical security incident có đường server-side deny nhanh.
- [ ] Không xóa local draft khi app bị unsupported/version error.
- [ ] Không làm users hiểu “pending” thành “server đã lưu”.

### 38.7. CI contract tests, rollout và retirement

- [ ] Provider contract tests bao phủ requests/responses v1/v2.
- [ ] Consumer-driven tests từ old SDK/binary được lưu có provenance.
- [ ] Negative tests B/Y bị deny trên v1/v2 và media endpoints.
- [ ] E2E mobile device tests có offline/lost ACK/process death.
- [ ] Canaries được quan sát theo client cohort/OS/API contract.
- [ ] Không gộp per-request failures với per-operation confirmation.
- [ ] DB/event schema tương thích với B1/B2 workers cùng lúc.
- [ ] OpenAPI diff và semantic review cùng đạt.
- [ ] Test fixture có synthetic accounts, không lấy production PII.
- [ ] Những test unsupported/inconclusive có owner và lịch thực hiện.
- [ ] Flaky regression không được che bằng rerun PASS đơn lẻ.
- [ ] Rollback backend được test với data do B2 tạo.
- [ ] App store rollout không tự bị coi là replacement của toàn bộ old clients.
- [ ] Deprecation/Sunset announcements có ngày/tài liệu hợp lệ nếu dùng.
- [ ] Active old-device metrics có mẫu số rõ và uncertainty.
- [ ] Pending offline work và support windows được xem xét trước remove v1.
- [ ] Có soft/read-only/mandatory update path theo policy.
- [ ] Có plan nếu legacy traffic xuất hiện sau sunset.
- [ ] Có approvals từ backend/mobile/security/product theo rủi ro.
- [ ] Release BLOCK nếu cross-tenant leak, data loss, duplicate effects, false success.
- [ ] Không đánh dấu “tested in production” nếu chỉ mới viết bài/test plan.
- [ ] QA/refactor học thuật STEP 6 thuộc bước quy trình riêng do Prime điều phối.

## 39. Tài liệu tham khảo chính thức và nguồn thực hành

**Lưu ý:** Tài liệu API, SDK, store policies và test libraries có thể thay đổi theo version. Những đoạn Kotlin/Swift, backend pseudocode và HTTP trong bài **chưa được biên dịch/chạy trên app thật** ở bước soạn Markdown. Khi triển khai, kiểm đúng version SDK, thư viện serialization, OS và backend framework; bổ sung review chuyên môn/QA ở bước quy trình sau. Nguồn dưới đây được chọn để người học tra cứu các quy tắc gốc thay vì suy từ một checklist.

### 39.1. IETF HTTP, errors, versions và dữ liệu

1. [IETF RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110).
2. [IETF RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111).
3. [IETF RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457).
4. [IETF RFC 9745 — The Deprecation HTTP Response Header Field](https://www.rfc-editor.org/rfc/rfc9745).
5. [IETF RFC 8594 — The Sunset HTTP Header Field](https://www.rfc-editor.org/rfc/rfc8594).
6. [IETF RFC 8288 — Web Linking](https://www.rfc-editor.org/rfc/rfc8288).
7. [IETF RFC 6902 — JSON Patch](https://www.rfc-editor.org/rfc/rfc6902).
8. [IETF RFC 7396 — JSON Merge Patch](https://www.rfc-editor.org/rfc/rfc7396).
9. [IETF RFC 5789 — PATCH Method for HTTP](https://www.rfc-editor.org/rfc/rfc5789).
10. [IETF RFC 3339 — Date and Time on the Internet](https://www.rfc-editor.org/rfc/rfc3339).
11. [IETF RFC 7636 — OAuth 2.0 Proof Key for Code Exchange](https://www.rfc-editor.org/rfc/rfc7636).
12. [IETF RFC 8252 — OAuth 2.0 for Native Apps](https://www.rfc-editor.org/rfc/rfc8252).
13. [IETF RFC 7519 — JSON Web Token](https://www.rfc-editor.org/rfc/rfc7519).
14. [IETF RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750).
15. [IETF RFC 9207 — OAuth 2.0 Authorization Server Issuer Identification](https://www.rfc-editor.org/rfc/rfc9207).
16. [IETF RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112).

### 39.2. API schema, compatibility và dữ liệu giao tiếp

17. [OpenAPI Specification 3.0.3](https://spec.openapis.org/oas/v3.0.3).
18. [OpenAPI Specification 3.1.1](https://spec.openapis.org/oas/v3.1.1).
19. [Google API Improvement Proposals — Backwards Compatibility (AIP-180)](https://google.aip.dev/180).
20. [Protocol Buffers — Proto3 Language Guide](https://protobuf.dev/programming-guides/proto3/).
21. [Protocol Buffers — Dos and Don'ts](https://protobuf.dev/best-practices/dos-donts/).
22. [Kotlin — Serialization](https://kotlinlang.org/docs/serialization.html).
23. [Kotlinx Serialization — JsonBuilder.ignoreUnknownKeys](https://kotlinlang.org/api/kotlinx.serialization/kotlinx-serialization-json/kotlinx.serialization.json/-json-builder/ignore-unknown-keys.html).
24. [Kotlin — Exceptions](https://kotlinlang.org/docs/exceptions.html).
25. [Swift — JSONDecoder](https://developer.apple.com/documentation/foundation/jsondecoder).
26. [Swift — Decodable](https://developer.apple.com/documentation/swift/decodable).
27. [Swift — Codable](https://developer.apple.com/documentation/swift/codable).

### 39.3. Apple/iOS lifecycle, distribution và network APIs

28. [Apple — URLSession](https://developer.apple.com/documentation/foundation/urlsession).
29. [Apple — URLCache](https://developer.apple.com/documentation/foundation/urlcache).
30. [Apple — BackgroundTasks](https://developer.apple.com/documentation/backgroundtasks).
31. [Apple — BGProcessingTaskRequest](https://developer.apple.com/documentation/backgroundtasks/bgprocessingtaskrequest).
32. [Apple — Release a version update in phases](https://developer.apple.com/help/app-store-connect/update-your-app/release-a-version-update-in-phases).
33. [Apple — Distributing your app for beta testing and releases](https://developer.apple.com/documentation/xcode/distributing-your-app-for-beta-testing-and-releases).
34. [Apple — User Notifications](https://developer.apple.com/documentation/usernotifications).
35. [Apple — Supporting Universal Links in your app](https://developer.apple.com/documentation/xcode/supporting-universal-links-in-your-app).
36. [Apple — StoreKit](https://developer.apple.com/documentation/storekit).
37. [Apple — App Store Server API](https://developer.apple.com/documentation/appstoreserverapi).
38. [Apple — App Transport Security](https://developer.apple.com/documentation/bundleresources/information-property-list/nsapptransportsecurity).
39. [Apple — TestFlight](https://developer.apple.com/testflight/).
40. [Apple — File Protection](https://developer.apple.com/documentation/foundation/fileprotectiontype).

### 39.4. Android app updates, offline data, push và runtime

41. [Android Developers — In-app updates](https://developer.android.com/guide/playcore/in-app-updates).
42. [Android Developers — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager).
43. [Android Developers — Manage WorkManager work](https://developer.android.com/develop/background-work/background-tasks/persistent/how-to/manage-work).
44. [Android Developers — Migrate Room databases](https://developer.android.com/training/data-storage/room/migrating-db-versions).
45. [Android Developers — DataStore](https://developer.android.com/topic/libraries/architecture/datastore).
46. [Android Developers — Android vitals](https://developer.android.com/topic/performance/vitals).
47. [Android Developers — Android App Links](https://developer.android.com/training/app-links).
48. [Android Developers — Request runtime permissions](https://developer.android.com/training/permissions/requesting).
49. [Android Developers — Publish your app](https://developer.android.com/studio/publish).
50. [Android Developers — Notifications](https://developer.android.com/develop/ui/views/notifications).
51. [Firebase — Cloud Messaging](https://firebase.google.com/docs/cloud-messaging).
52. [Firebase — Crashlytics](https://firebase.google.com/docs/crashlytics).
53. [Firebase — Remote Config](https://firebase.google.com/docs/remote-config).

### 39.5. Security, tests, storage, CI

54. [OWASP — Mobile Application Security Verification Standard](https://mas.owasp.org/MASVS/).
55. [OWASP — API Security Project](https://owasp.org/www-project-api-security/).
56. [OWASP API Security — Broken Object Level Authorization](https://api-security.owasp.org/editions/2023/en/0xa1-broken-object-level-authorization/).
57. [Pact — Consumer-driven contract testing documentation](https://docs.pact.io/).
58. [SQLite — Atomic Commit in SQLite](https://www.sqlite.org/atomiccommit.html).
59. [PostgreSQL — ALTER TABLE](https://www.postgresql.org/docs/current/sql-altertable.html).
60. [GitHub Actions — Documentation](https://docs.github.com/en/actions).

## 40. Mười bốn bất biến để duy trì tương thích và kết luận

**I01 — App store mới nhất không có nghĩa mọi app đang cài đều mới.** Backend phải quản trị một cửa sổ nhiều client versions, cả offline/enterprise/old OS.

**I02 — Tương thích là đúng nghiệp vụ, không chỉ parse JSON.** Wire schema, status meaning, auth, side effects, pagination và media đều thuộc contract.

**I03 — Mô tả theo hai hướng consumer–provider.** Nêu rõ backend B2 có phục vụ Android C1 hay không; không chỉ dùng từ “backward compatible” chung chung.

**I04 — Không thay một required field khi client cũ chưa biết.** Additive fields chỉ an toàn khi old parser/semantics chấp nhận, cần test thực.

**I05 — Không gửi enum/action mà client cũ sẽ coi là success sai.** Unknown cần fallback bảo thủ hoặc server legacy mapping; không dùng CONFIRMED làm default.

**I06 — Client-version header không phải credential.** Server AuthN/AuthZ/tenant/object ACL luôn có quyền quyết định, kể cả legacy v1 routes.

**I07 — Offline operation có nguồn gốc bền.** P-104 phải giữ operation ID, owner/tenant, local schema revision, file refs và environment qua process death/app update.

**I08 — Network timeout không chứng minh server chưa commit.** Retry cùng logical ID và canonical reconciliation; một business effect, không fake SYNCED.

**I09 — Old writes không được xóa new fields.** Dùng narrow commands, optimistic concurrency và version-aware mapping khi PUT/PATCH/schema thay đổi.

**I10 — Backend và database cũng cùng tồn tại nhiều phiên bản.** Expand trước, migrate/verify rồi mới contract; rolling B1/B2 phải đọc/ghi tương thích.

**I11 — Security compatibility không có nghĩa giữ lỗ hổng.** Critical flaw có thể cần chặn sớm với UX/recovery và owner, không duy trì weak authorization để làm hài lòng client cũ.

**I12 — Deprecation không tự là removal.** Cần ngày, metrics có mẫu số đúng, policy support, communication và phương án cho offline/old OS.

**I13 — Canary và store rollout độc lập.** App Store phased release/Play rollout không tự thay toàn bộ client base, và rollback backend không tự rollback mobile binaries.

**I14 — Tests phải bao phủ client cũ thật.** OpenAPI diff, provider fixtures, Kotlin/Swift consumer tests, E2E offline, AuthZ, canary telemetry và idempotency cùng làm bằng chứng release.

**Kết luận:** Bảo trì API cho ứng dụng di động là quản lý một **hệ sinh thái client versions không được cập nhật đồng loạt**. Cách tiếp cận đáng tin là **hợp đồng được version/capability rõ, adapters dẫn về cùng domain chính, migration expand–contract, offline idempotency, security/AuthZ thống nhất và kiểm thử đa phiên bản**. Khi backend thay đổi, hãy tự hỏi: *Android 5.6 hoặc iOS 3.4 còn gửi request nào? Nếu offline 14 ngày, P-104 sẽ được hiểu ra sao? Nếu trả trạng thái mới, client cũ có báo thành công nhầm không? Nếu gặp token của B/Y, backend có bảo vệ R-104 không?*

Một release chỉ sẵn sàng khi những câu hỏi đó có câu trả lời qua **test evidence, monitoring và recovery policy**, không phải chỉ vì app mới và backend mới cùng pass trong CI. Khi muốn loại bỏ API cũ, phải chứng minh rõ **không còn phụ thuộc được hỗ trợ**, xử lý dữ liệu tồn đọng và có quyết định bảo mật/nghiệp vụ có trách nhiệm. Chưa chạy kiểm thử thật thì tài liệu này vẫn chỉ là **hướng dẫn thiết kế và kế hoạch xác minh**, không là chứng nhận tương thích production.
