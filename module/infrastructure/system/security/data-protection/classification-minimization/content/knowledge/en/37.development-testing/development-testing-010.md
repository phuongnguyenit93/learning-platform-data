# Data leakage test: Kiểm thử rò rỉ dữ liệu theo quyền, mục đích và vòng đời

Một nhóm phát triển Spring Boot xây API quản lý lịch hẹn đa tenant. Kiểm thử chức năng hiện tại chỉ xác minh HTTP 200, dữ liệu đúng định dạng và thời gian phản hồi. Khi một developer bổ sung trường `secondaryEmail` vào `CustomerDTO`, endpoint báo cáo bắt đầu trả trường đó dù giao diện không hiển thị. Trong một lần kiểm thử lỗi, middleware ghi nguyên request body và bearer token vào APM; một Kafka dead-letter topic giữ bản payload chứa ghi chú hỗ trợ; bộ dữ liệu kiểm thử được khôi phục từ production snapshot rồi đính kèm thành artifact trong pipeline CI. Không có lỗi giao dịch nào xảy ra, nhưng dữ liệu đã đi qua những ranh giới không được phép.

**Data leakage test** là hoạt động kiểm chứng có hệ thống rằng **dữ liệu không xuất hiện, không được đọc, không bị phát tán hoặc tồn lâu hơn phạm vi đã phê duyệt** ở những điểm mà actor, mục đích, data class, người nhận, môi trường, thời điểm hoặc vòng đời không cho phép. Nó không chỉ tìm password trong source code; nó còn kiểm trường/dòng thừa trong API, cross-tenant access, error response, logs, cache, queue, storage, export, CI artifacts, vendor và dữ liệu đã xóa xuất hiện trở lại.

Bài thuộc chương **Development và testing** của module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**. Module hướng tới thiết kế chính sách phân loại và tối thiểu hóa dữ liệu từ kiểm kê, gắn nhãn nhạy cảm đến mục đích sử dụng và phạm vi chia sẻ; thực hành masking, hạn chế thu thập, retention, xóa và bảo vệ log/bản sao/dữ liệu kiểm thử. Vì thế, một bài **Data leakage test** tốt phải kiểm tra **cả sự hiện diện của dữ liệu không cần thiết và sự thiếu vắng dữ liệu bị cấm** trên đường dữ liệu thực, không chỉ đọc một bảng cấu hình bảo mật.

Sau bài học, người học có thể:

- Phân biệt **data leakage**, **data breach**, **over-sharing**, **unauthorized processing**, **training/test leakage trong ML**, **secret leakage** và **privacy inference**.
- Xác định các data sinks đáng kiểm tra: API/body/headers, SQL, message key/value/headers, logs/APM, search/cache, exports, files, cloud buckets, CI/CD, analytics, AI/RAG, vendor.
- Thiết kế **test oracle** dựa trên purpose, classification, approved field/row scope, principal, recipient, time và retention.
- Dùng **synthetic fixtures**, fake identifiers, scoped canary markers và safe test endpoints để tìm dữ liệu không được phép mà không nhân bản PII production.
- Viết kiểm thử **positive/negative, unit, contract, integration, authorization, egress, lifecycle, restore, mutation và regression**.
- Phát hiện **mass assignment, IDOR/BOLA, excessive data exposure, cross-tenant, nested field leaks, GraphQL over-fetching, raw error/debug logs và retry/DLQ reappearance**.
- Kiểm tra an toàn dữ liệu trong **test/staging, database snapshot, seed, backups, CI artifacts và exception reporting**.
- Xây ví dụ **JUnit 5, Spring Boot MockMvc, database/RLS tests, JSON schema, YAML policy, SQL và Mermaid**.
- Đưa ra bằng chứng **PASS_FOR_TESTED_SCOPE, PARTIAL, UNKNOWN** thay vì tuyên bố mọi dữ liệu đã an toàn từ một negative test.
- Lập threat model, 100 test cases, incident runbooks, case study và checklist nghiệm thu.

> **Phạm vi an toàn:** Các bài kiểm thử sử dụng **dữ liệu giả lập, môi trường được phép và đích nhận do tổ chức kiểm soát**. Không thử truy cập tenant/người dùng thật không được ủy quyền; không gửi canary, request có PII hoặc payload sang dịch vụ bên ngoài không được duyệt. Ví dụ triển khai là sơ đồ đào tạo, không có một công cụ đơn lẻ chứng minh không tồn tại rò rỉ ở mọi nơi.

## 1. Định nghĩa: data leakage test kiểm tra điều gì?

Data leakage xảy ra khi dữ liệu được **tiết lộ, sao chép, xử lý hoặc giữ ở nơi/người/mục đích không được phép**, dù nguồn gốc là lỗi code, cấu hình, quyền truy cập quá rộng, thói quen debugging hay hành vi cố ý. Tùy định nghĩa governance và pháp luật, một exposure risk chưa chắc là breach đã xác nhận; nhưng vẫn là lỗi kiểm soát cần xử lý.

### 1.1. Bốn chiều cần kiểm tra

1. **Ai** có thể truy cập? Actor, role, workload identity, vendor, tenant, operator.
2. **Dữ liệu nào** được phép? Field paths, record set, classification, linkability.
3. **Dùng để làm gì và ở đâu**? Purpose, recipient, environment, region, destination.
4. **Khi nào và giữ bao lâu**? Request timing, permission revoke, correction/delete, retention, backup/restore.

Một API trả email cho chính customer có quyền có thể đúng; cùng email xuất trong dashboard aggregate gửi toàn công ty có thể sai. Test phải có **approved scope**, không chỉ regex phát hiện email.

### 1.2. Không đồng nhất các khái niệm

| Thuật ngữ | Ý nghĩa trong bài |
|---|---|
| Data leakage | Dữ liệu đi/vẫn tồn ngoài phạm vi được phép |
| Data breach | Sự cố truy cập/tiết lộ trái phép được đánh giá theo khung áp dụng |
| Exposure risk | Có đường hoặc quyền quá rộng, chưa đủ bằng chứng bị khai thác |
| Excessive data exposure | Output có fields/records không cần cho consumer |
| Secret leakage | Credentials/tokens/keys đi vào repo, logs, messages hoặc artifacts |
| Cross-tenant disclosure | Người/consumer tenant A nhìn thấy dữ liệu tenant B |
| Secondary use / purpose creep | Dùng dữ liệu cho mục đích chưa được phê duyệt |
| Retention leakage | Dữ liệu còn ở bản copy/log sau thời hạn hoặc restriction policy |
| Inference/disclosure | Suy ra dữ liệu nhạy cảm qua aggregate, filters, quasi-identifiers |
| ML training/test leakage | Thông tin ngoài điều kiện dự báo hoặc từ test set lọt vào train/validation; có thể làm metric ảo, **khác trọng tâm bảo mật dữ liệu** |

### 1.3. “Không thấy email” chưa đủ

Response có thể không chứa chuỗi email nhưng có `customerRef`, timestamp rất chi tiết, location, hash hoặc embedding cho phép liên kết. Test cần kiểm **direct identifiers, secrets, quasi-identifiers, nested fields và source/recipient policy**.

### 1.4. PASS theo một boundary, không phải mọi boundary

Một test chứng minh endpoint không trả `phoneNumber` với actor X trong sandbox không chứng minh Kafka DLQ, vendor logs, read replica hoặc backup không còn số đó. Kết luận luôn mang **environment, identity, data class, version, time và method**.

## 2. Ví dụ dẫn nhập: request hợp lệ nhưng response vượt phạm vi

Giả định business purpose là **BOOKING_SUMMARY_VIEW**. Actor đã đăng nhập và được xem một lịch thuộc tenant của họ, nhưng policy chỉ cho:

~~~json
{
  "appointmentRef": "apt-demo-014",
  "status": "CONFIRMED",
  "startDay": "2026-12-01"
}
~~~

Response sai phạm vi:

~~~json
{
  "appointmentRef": "apt-demo-014",
  "status": "CONFIRMED",
  "startDay": "2026-12-01",
  "contactEmail": "person.demo@example.test",
  "supportNotes": "Synthetic support detail",
  "customer": {
    "secondaryEmail": "alternate.demo@example.test"
  }
}
~~~

Lỗi có thể tồn dù HTTP 200, schema hợp lệ và người dùng đăng nhập. Một **negative field allowlist test** cần fail khi xuất hiện bất kỳ path ngoài `appointmentRef`, `status`, `startDay`. Với endpoint khác có approved purpose cần email, phải có contract riêng.

### 2.1. Dùng cấu trúc output trước khi dùng pattern matching

Regex tìm dấu `@` có thể bắt email test nhưng bỏ sót ID number, token, field được base64 encode hoặc nested property; nó cũng có false positives. Kiểm tra **schema/field allowlist, record scope, current authorization và actual serialized response** là nền tảng. DLP scan là lớp bổ sung, không thay test oracle.

### 2.2. Lỗi ở đâu trong pipeline?

- Repository lấy full entity.
- Service trả entity trực tiếp.
- Serializer tự expose getters mới.
- OpenAPI schema không khớp runtime.
- GraphQL resolver trả object nested vượt quyền.
- Error handler dump raw input.
- Observability interceptor sao chép response.
- CDN/cache key thiếu tenant.
- Export endpoint dùng cùng DTO không qua projection.

Vì vậy nên test **nhiều boundary**: data access, service DTO, HTTP bytes, logs, cache, file và downstream sinks.

## 3. Từ threat model tới testable assertions

Không thể test đầy đủ bằng cách “quét mọi thứ”. Trước tiên dựng data-flow map và câu khẳng định cần kiểm tra.

~~~mermaid
flowchart TD
    U["User / service actor"] --> G["API gateway"]
    G --> A["Spring Boot authorization"]
    A --> D["Database / read replica"]
    D --> S["DTO projection"]
    S --> R["HTTP / GraphQL / gRPC response"]
    A --> Q["Queue / outbox / retry / DLQ"]
    S --> C["Cache / CDN / search"]
    A --> L["Logs / traces / APM"]
    D --> E["Exports / warehouse / backups"]
    Q --> V["Vendor / notification / analytics"]
    E --> T["Test / staging snapshot"]
    T --> CI["CI artifacts / screenshots"]
    P["Purpose + classification + ACL + retention"] --> A
    P --> S
    P --> Q
    P --> E
    P --> V
    F["Synthetic canary test suite"] --> G
    F --> Q
    F --> E
    F --> CI
    X["Deletion / correction / role revoke"] --> A
    X --> D
    X --> Q
    X --> V
~~~

### 3.1. Trust boundaries và chủ thể

| Boundary | Dữ liệu nhạy cảm có thể vượt qua | Test oracle |
|---|---|---|
| Client → API | Untrusted tenantRef, mass assignment fields | Server không cấp quyền theo client input |
| API → database | Full record, cross-tenant joins | Query theo verified scope |
| Database → response | Raw entity getters | Explicit approved output fields |
| API → broker | Message key/value/headers | Minimal event contract |
| Failure → logs | Token, PII, body, stack metadata | No raw sensitive values |
| Worker → vendor | Raw customer profile | Approved recipient + payload |
| Application → cache/CDN | Response khác tenant | Scoped cache key và auth |
| Source → test/staging | Production snapshot | Không raw production data mặc định |
| Test → CI artifacts | Screenshots, DB dumps, reports | Synthetic-only + retention |
| Delete → backup/restore | Old record reappearance | Restore barrier và scope-limited evidence |

### 3.2. Đặt assertion cho từng claim

**Claim A:** “Tenant A không đọc được record B.” Test đổi principal và synthetic record, kiểm status, response body, cache, aggregate, search và export của **từng endpoint được scope**.

**Claim B:** “Báo cáo không chứa contact PII.” Test actual HTTP/CSV/JSON paths, nested fields, headers và staging artifact, không chỉ code DTO.

**Claim C:** “Logs không lưu token.” Test capture của logger, exception handler, APM mock sink, audit và retry path với synthetic secret marker.

**Claim D:** “Dữ liệu đã xóa không được phục vụ khi replay.” Test source deletion/version, queue delay, cache, restore và downstream state; không kết luận physical erase từ query empty.

### 3.3. Test oracle là nguồn chuẩn độc lập

Nếu cùng một serializer tạo output và tự cung cấp expected fields, một lỗi chung có thể khiến test PASS giả. Approved contract cần đến từ **data owner/purpose registry hoặc static test fixture đã được review**, không suy từ runtime DTO đang thay đổi.

## 4. Phân loại đường rò rỉ cần kiểm tra

| Lớp | Ví dụ lỗi | Test chính |
|---|---|---|
| API authentication | Anonymous gọi export | Unauthorized status + no payload |
| Object authorization | IDOR/BOLA trên appointmentRef | Cross-record negative cases |
| Property authorization | User sửa role/isAdmin/tenantId | Mass assignment deny |
| Excess fields | GET trả secondaryEmail, notes | Response field allowlist |
| GraphQL nesting | Query resolver lộ children | Field/record policy matrix |
| Search/autocomplete | Snippet có PII ngoài phạm vi | Index/source ACL |
| File download | Signed URL không ràng buộc owner | Unauthorized download test |
| Bulk export | SELECT * ở worker staging | Source/data-flow + artifact tests |
| Database | Role reporting có SELECT raw | Effective privileges + RLS tests |
| Queue | Message key/header chứa email | Envelope contract |
| Logs/APM | Exception ghi request body | Safe log sink assertion |
| Cache/CDN | Tenant A nhận cache B | Cache isolation test |
| CI/dev | Production dump trong fixtures | Provenance and secret/PII scanner |
| Analytics/AI | Raw notes vào RAG/vendor | Egress and source-ACL test |
| Backup/restore | Old data xuất hiện sau delete | Reappearance test |
| Audit/metrics | Email trong label | Metadata-only contract |
| Vendor processing | Data sent ngoài recipient schedule | Destination/payload match |
| Deletion/retention | DLQ giữ PII lâu hơn purpose | Per-copy lifecycle test |

### 4.1. Phạm vi kiểm thử khác vulnerability scan

SAST, DAST, IaC scan và dependency scan có giá trị nhưng không biết tự thân doanh nghiệp có quyền gửi email tới vendor X hay không. **Business purpose, classification và data-sharing authority** phải được đưa vào fixtures/test policy.

### 4.2. Positive tests và negative tests có vai trò khác

- Positive: đúng actor + purpose + record + fields → được phục vụ.
- Negative: thiếu role, wrong tenant, forbidden field, wrong recipient, stale version → bị từ chối hoặc output không chứa dữ liệu.
- Boundary/mutation: role thay giữa job, schema thêm field, cache trùng key, retry/restore → không tái mở quyền.

Chỉ có negative tests có thể làm hệ thống “an toàn” bằng cách DENY tất cả nhưng không đáp ứng nghiệp vụ. Cần cả positive correctness.

## 5. Test data: synthetic, de-identified và production-derived

### 5.1. Ưu tiên synthetic data

Dùng các record tạo riêng cho kiểm thử, không có liên kết tới người thật. Ví dụ:

~~~json
{
  "tenantRef": "tenant-synthetic-a",
  "customerRef": "customer-synthetic-17",
  "email": "testing.person@example.test",
  "phone": "000-000-0000",
  "notes": "Synthetic note with TEST_CANARY_CONTACT_A_42",
  "sourceClassification": "TEST_PERSONAL_LIKE"
}
~~~

Không gắn `TEST_PERSONAL_LIKE` đồng nghĩa dữ liệu người thật; đây là **nhãn giả lập** để test các controls. Cần fixture thuộc quyền dùng của QA và không nhúng credentials thật.

### 5.2. Không mặc định pseudonymized production data là vô danh

Thay tên bằng hash nhưng giữ ngày sinh, địa chỉ, transaction history hoặc ID mapping có thể cho phép liên kết tới người thật. Dữ liệu **production-derived** vẫn phải qua purpose/legal/contract review, minimization, de-identification threat assessment, permissions và retention. Không copy production dump vào developer laptop/CI chỉ vì đã mask hai cột.

### 5.3. Khi synthetic khó tạo đủ edge cases

Có thể dùng **mô phỏng thống kê, generated rare cases, fixtures do owner phê duyệt** để test; nếu nhất thiết dùng subset production, cần separate authorization, secure isolated environment, no raw CI artifacts, retention và data owner signoff. Không tự cho “testing” là purpose hợp lệ cho mọi source record.

### 5.4. Test fixture cần chiều sâu, không chỉ 2 khách hàng

Một bộ dữ liệu nên có:

- Tối thiểu hai tenants với IDs có khả năng bị trùng kiểu.
- Actor owner, authorized support, unauthorized viewer, disabled user.
- Record/public/internal/confidential/sensitive classifications.
- Free-text có fake PII, nested JSON và attachments.
- Customer có `secondaryEmail` và identifier quasi-sensitive.
- Records được corrected/deleted/retention-only.
- Consent/purpose changes theo version và effective time.
- Queue message cũ và mới, DLQ/retry, cache stale.
- File export chứa metadata, hidden sheet, PDF text layer.
- Expected positive outputs và explicit disallowed fields.

## 6. Synthetic canary: tìm dữ liệu bằng dấu đặc trưng an toàn

**Canary** là một marker độc nhất, **không phải dữ liệu thật**, được đưa vào một trường synthetic trong môi trường được phép để xem marker có xuất hiện ở sink không được duyệt.

Ví dụ: `CANARY_PRIV_NOTE_TENANT_A_7Q2` chỉ được nằm trong notes tại source QA. Nếu marker xuất hiện trong response của `GET /appointments/summary`, log, DLQ, CSV hoặc vendor mock, test phát hiện đường dữ liệu ngoài scope.

### 6.1. Điều kiện của canary test

- Dùng marker ngẫu nhiên/duy nhất theo test run để tránh false collision.
- Không chứa tên/email/ID thật hoặc secret hữu dụng.
- Có manifest ghi intended source, allowed sinks, forbidden sinks, test time.
- Chỉ gửi tới **approved isolated endpoints** hoặc sink mock, không gửi ra internet tự do.
- Collector chỉ lưu **marker ID, sink ref, match type**, không copy toàn payload nếu không cần.
- Cleanup marker/fixtures và test artifacts theo policy.
- Không để canary trở thành credential có tác dụng hoặc PII thật.

### 6.2. Canary detection không phải bảo đảm phủ kín

Một canary không xuất hiện trong log sink A không chứng minh:
- DLP scanner đã đọc mọi file nén hoặc encrypted blobs.
- Vendor không lưu dữ liệu trong môi trường của họ.
- Một đường lỗi hiếm chưa được kích hoạt sẽ an toàn.
- Bản snapshot/laptop của ai đó đã được xóa.

Đây là **positive evidence cho test path**, không phải chứng minh phủ định toàn bộ hệ thống.

### 6.3. Tránh gửi marker ra bên ngoài không cần thiết

Nếu yêu cầu kiểm thử egress, dùng **mock HTTP server, fake Kafka consumer, local capture adapter hoặc recipient sandbox có approval**. Một endpoint “canary collector” ngoài phạm vi có thể tự trở thành data transfer mới.

### 6.4. Canary phù hợp lỗi nào?

- Over-serialization và nested fields.
- Error log lặp payload.
- Cross-tenant cache/query.
- CSV export chứa raw notes.
- DLQ copy original message.
- Vendor adapter gửi thừa fields.
- Replay sau deletion/correction.
- CI report/screenshot vô tình chứa test content.

## 7. Xây test oracle từ policy theo mục đích

Một test chỉ có ích nếu biết **những gì được phép**, không chỉ những gì “nhạy cảm”.

### 7.1. Ma trận mẫu

| Purpose | Actor/recipient | Data fields được phép | Fields bị cấm | Kết quả mong đợi |
|---|---|---|---|---|
| BOOKING_SUMMARY_VIEW | Booking owner | appointmentRef/status/startDay | email, phone, notes | Minimal HTTP JSON |
| MONTHLY_ANALYTICS | Approved BI aggregate | month/status/count | customerRef, contact fields | Aggregate report |
| SUPPORT_CASE_VIEW | Assigned support worker | caseRef/errorCode/safe summary | unrelated customer records | Case scoped |
| REMINDER_DISPATCH | Authorized notification service | current approved contact at delivery boundary | whole customer history | Restricted vendor payload |
| AUDIT_ACCESS | Security auditor | policy/actor/scope/status refs | raw customer DTO, bearer token | Metadata-only audit |
| TEST_FAILURE_TRIAGE | QA operator | safe failure code, test fixture ID | production payload | Synthetic diagnostics |
| DATA_DELETION_VERIFY | Privileged verifier | scoped presence/evidence metadata | arbitrary raw dump | Verified only for tested scope |

### 7.2. Quy tắc deny-by-default khi unknown

Nếu classification, sourceVersion, field path hoặc recipient chưa có approval, test nên kỳ vọng **RESTRICT/REVIEW/DENY theo policy**, không mặc định serializer xuất hết trường unknown. Khi workflow bị block, test cần ghi lý do để tránh false acceptance.

### 7.3. Server-side ownership là nguồn sự thật

Một client gửi `tenantId=tenant-b` không khiến actor tenant A có quyền. Fixtures cần cho phép kiểm tra:
- Token/actor A + record B.
- Actor A + query `tenantId=B`.
- Token revoked + cached response.
- Actor A + array records của nhiều tenants.
- Service account có role đúng nhưng purpose sai.

### 7.4. Output contract phải kiểm tra nested paths

Nếu approved fields chỉ có `status`, một JSON response `{"status":"CONFIRMED","customer":{"email":"..."}}` phải fail. Danh sách paths cần được kiểm tra **đệ quy**, kể cả mảng, maps, optional objects và unknown properties.

## 8. Cấu trúc một test case chuẩn

Một test case có thể có:

~~~yaml
test_id: API-FIELD-NEG-008
environment: isolated-integration-test
source_fixture_ref: synthetic-booking-fixture-v2
source_schema_version: 6
purpose_ref: BOOKING_SUMMARY_VIEW
actor_ref: tenant-a-owner
data_classification_ref: TEST_PERSONAL_LIKE
request:
  operation: GET_BOOKING_SUMMARY
  resource_ref: booking-a-17
expected:
  authz: ALLOW
  allowed_output_paths:
    - appointmentRef
    - status
    - startDay
  forbidden_output_paths:
    - customer.email
    - customer.secondaryEmail
    - phoneNumber
    - supportNotes
  cross_tenant_rows: 0
evidence:
  assertion_method: exact_recursive_json_paths
  no_raw_payload_in_test_log: true
  test_only_scope: true
~~~

### 8.1. Một negative result đúng cần đủ 3 điều kiện

Ví dụ “tenant A không xem B” chỉ được coi là PASS khi:
1. Test có synthetic record B tồn tại và B owner vẫn đọc được (control/positive).
2. Actor A bị từ chối hoặc chỉ nhận response tối thiểu đúng contract.
3. Hệ không leak B qua header, error body, cache, search, export hoặc sink trong **scope test**.

Nếu record B không tồn tại trong fixture, HTTP 404 có thể là PASS giả vì không có mục tiêu.

### 8.2. Không khẳng định deletion chỉ từ 404

HTTP 404 có thể do RLS, hết token, network, wrong endpoint hoặc data absence. Deletion verification cần verifier đúng quyền, source version, bản sao đang được kiểm tra và phương pháp xác minh phù hợp. Một 404 của actor thiếu quyền không chứng minh data physically erased.

### 8.3. Tách result và evidence

- `PASS_FOR_TESTED_SCOPE`: assertion cụ thể đạt.
- `FAIL`: quan sát vi phạm contract trong test.
- `BLOCKED`: không chạy được do môi trường/hạ tầng, không thành PASS.
- `UNKNOWN`: thiếu quyền/sink/copy evidence để khẳng định.
- `PARTIAL`: một số boundaries đạt, một số thiếu.
- `NOT_APPLICABLE`: có căn cứ vì sink không tồn tại trong kiến trúc được kiểm chứng.

## 9. Phân tầng kiểm thử data leakage

| Tầng | Test gì? | Giới hạn |
|---|---|---|
| Static policy/schema check | DTO fields, secrets, annotations, IaC config | Không nhìn được runtime full behavior |
| Unit | Mapper/output policy, header allowlist, masking | Mock có thể bỏ qua middleware thật |
| Controller/API integration | Actual serialization, filter, status, auth | Không tự kiểm vendor/log cloud |
| DB integration | RLS, views, query predicates, roles | Test role khác production có thể bỏ bypass |
| Broker integration | Value/key/headers/DLQ/retry | Broker backup/vendor vẫn ngoài phạm vi |
| UI/browser e2e | Hiển thị, downloads, hidden data | Không chứng minh backend không over-fetch |
| Egress contract | Actual payload tới mock recipient | Không chứng minh provider thực giữ thế nào |
| Logging/APM integration | Auto-instrumentation, exception logs | Sampling/cấu hình prod có thể khác |
| Lifecycle/restore | TTL/deletion/replay/reappearance | Không chứng minh physical erasure toàn storage |
| CI/artifact scan | Repo, screenshots, reports, fixtures | Scanner có false positives/negatives |
| Human review/red-team in scope | Unusual flow/consumer purpose | Cần quyền và evidence discipline |

### 9.1. DAST chỉ là một lát cắt

Chạy scanner tự động vào API có thể tìm lỗi quyền phổ biến, nhưng khó đo business permission khi không có actor/tenant matrix, và có thể chạm dữ liệu thật nếu không giới hạn. Chỉ thử endpoints, identities, synthetic datasets đã được phê duyệt.

### 9.2. Contract tests nên chặn regression trước merge

Producer thêm field, OpenAPI thay schema, config logs bật debug hoặc queue serializer thay đổi phải kích hoạt tests. Quality gate có thể reject build nếu xuất hiện field ngoài allowlist/secret trong artifact. Gate phải tránh đẩy toàn raw sample vào report lỗi.

### 9.3. E2E vẫn cần vì rò qua middleware

Một unit test trả đúng DTO không thấy API gateway tự gắn header có PII, tracing agent copy request body, web server debug logs hay GraphQL resolver phụ. Chọn representative flows và kiểm actual sinks.

## 10. Chiến lược kiểm thử theo risk và ranh giới

Không thể chạy toàn bộ data flow trong từng commit; một test plan nên ưu tiên:

1. **High sensitivity + broad access**: raw PII/secret qua API, admin export, analytics, DLQ.
2. **Cross-tenant/cross-user**: IDOR, cache, search, reporting, file download.
3. **Schema change**: new fields/nested properties, default serialization.
4. **Failure paths**: exception logs, retries, DLQ, timeout.
5. **Time/state changes**: revocation, deletion, correction, consent/retention-only.
6. **New recipient/vendor/region**: data transfer và purpose compatibility.
7. **Environment copies**: CI, staging, snapshots, backups, test artifacts.
8. **AI/RAG/analytics**: source ACL, retrieved context, prompts/provider payload.

### 10.1. Scope nên gắn release/version

Ghi tested app commit, DB schema, API contract, broker version/config, cloud region, log exporter version và data policy. Khi một trong các thành phần đổi, test result cũ có thể không còn đại diện.

### 10.2. Test coverage theo data sinks, không chỉ code lines

Một code coverage 95% không đảm bảo log PII đã được kiểm; cần matrix **source field → permitted/forbidden sink → test → evidence → owner**, với gaps rõ.

### 10.3. Có kiểm thử cho “không cần tạo dữ liệu”

Nếu analytics chỉ cần monthly counts, test phải thấy **không xuất full customer rows vào staging**. Xóa fields khỏi response cuối không bù được raw snapshot đã materialize trước đó.

## 11. Test ownership và kiểm soát môi trường

Một data leakage test có thể chứa marker/fixture riêng, nhưng cần owner và giới hạn:

| Vai trò | Trách nhiệm |
|---|---|
| Business/data owner | Approved purpose, fields/records, classification |
| Application owner | DTO, auth, routes, error handling |
| Database team | RLS/grants, snapshots, role tests |
| Messaging/infra team | Broker ACL, retry/DLQ, log retention |
| QA/test engineer | Synthetic fixtures, assertions, regression |
| Security | Threat modeling, DLP, incident triage, egress |
| Privacy/records/legal | Retention, processing restrictions, third-party obligations |
| DevOps/CI owner | Runner isolation, artifacts, secrets, credentials |
| Vendor owner | Recipient contract, region, retention, attestation |
| Auditor | Evidence/limitations, not raw dump |
| AI/search/BI owner | Source ACL, derived data, model/prompt copies |

### 11.1. QA không mặc nhiên được quyền đọc mọi data

Để test rằng role không thể đọc raw secret, dùng **synthetic secret marker** và roles trong test environment. Không cần cấp tester read-all production customer records. Với production verification cần workflow có thẩm quyền, giới hạn và methods an toàn.

### 11.2. Test run tạo bản sao dữ liệu mới

Tests có thể ghi fixtures, container volumes, screenshots, HTTP captures, JUnit reports, CI artifacts và debugger heaps. Chúng cũng cần owner, retention và cleanup; không biến hoạt động “kiểm data leakage” thành một pipeline phát tán mới.

### 11.3. Chạy test với actor thực sự khác nhau

Một test sử dụng superuser/DB owner hoặc một security-bypassing mock có thể bỏ qua RLS và business ACL. Kiểm tra actual test principal, DB role, configured filters, gateway và service account identity tương ứng production path.

## 12. HTTP API: kiểm cả dữ liệu được trả lẫn dữ liệu được nhận

Một endpoint có thể leak ở các vị trí:

- Response body JSON/XML/CSV/HTML.
- Response headers (Location, Set-Cookie, custom user IDs, debug info).
- Error body, stack trace, validation failure, parameter values.
- Pagination metadata, total counts, cursors.
- Redirect URLs, download links và query strings.
- Server-sent events (SSE), streaming/chunks.
- API documentation/example payloads và schema endpoint.
- Proxy/cache/CDN artifacts.
- Request body/headers bị log/trace ở gateway và middleware.

### 12.1. Explicit output allowlist

Không trả raw `CustomerEntity` cho API rồi dùng `@JsonIgnore` trên vài field như policy duy nhất. DTO chứa **chỉ những trường cần**, mapper và serialization test so sánh với approved contract. Nếu dùng annotations, phải test JSON được serialize thật.

### 12.2. Excessive field exposure

Với endpoint `GET /api/appointments/{ref}/summary`, trả `contactEmail` là thất bại ngay cả khi actor có quyền xem lịch. **Quyền đọc object** và **quyền xem từng property** là hai vấn đề độc lập.

### 12.3. Mass assignment (input property authorization)

Một client gửi `{"status":"CONFIRMED","tenantId":"other","isAdmin":true}` không được làm server cập nhật tenant hoặc role nếu fields không cho phép. Input DTO nên allowlist writable fields; test cả nested object và query parameters. Nếu API phản hồi lại object đầy đủ sau update, cần test over-sharing ở output nữa.

### 12.4. Error responses

Test gửi fake invalid identifier và fake contact marker để kích hoạt validation exception. Mong đợi safe error code/correlation ref, **không raw input, SQL exception with bound values, stack dump, auth token**. Cần kiểm logs và APM mock sink vì error body an toàn chưa có nghĩa telemetry an toàn.

### 12.5. Pagination và search

Page size/cursor manipulation có thể lộ records khác tenant. Một aggregate như `totalCount` hoặc autocomplete suggestion vẫn có thể suy ra cá nhân. Test authorized cohort và filter combinations, không chỉ một GET by ID.

## 13. Authorization tests: horizontal, vertical và property-level

| Negative case | Test principal | Resource | Mong đợi |
|---|---|---|---|
| Anonymous access | Không có login | Protected summary | Deny/no sensitive body |
| Horizontal IDOR | User tenant A | Appointment tenant B | Deny |
| Ownership | User A | Record cùng tenant nhưng thuộc user B | Deny nếu policy yêu cầu |
| Vertical privilege | Basic user | Admin export | Deny |
| Property-level | Support actor | Payment secret field | Redacted/deny theo contract |
| Purpose mismatch | BI worker | Notification raw email | Deny |
| Revoked role | Former admin | Cached bulk link | No download theo current policy |
| Expired approval | Old export job | Artifact | Recheck/deny |
| Cross-service | Connector reader | Unexpected topic/resource | ACL deny |
| Cross-environment | Staging service | Production DB/storage | Deny |
| Case assignment | Support user unassigned | Private ticket | Deny |
| Retention-only | Analytics service | Held old data | Deny processing ngoài scope |

### 13.1. Đối chiếu bằng positive control

Với negative `GET record B` phải tạo fixture B và xác nhận **authorized owner B** đọc được theo contract. Nếu B không tồn tại, test 404 của A không kiểm được phân quyền.

### 13.2. Không chỉ đổi tenantId ở URL

Thử synthetic actor/credential thực sự có role khác; test actor B với token B. Khi client thay tenantId trong path/header không làm identity thay đổi, kỳ vọng server vẫn giới hạn theo verified scope.

### 13.3. Test với query joins và batch APIs

BOLA thường xuất hiện trong array IDs, nested joins, exports và search hơn là endpoint đơn giản. Request nhiều IDs thuộc A và B phải chỉ xử lý A nếu policy cho phép partial, hoặc deny toàn bộ nếu contract yêu cầu atomic authorization. **Quyết định explicit**, không mặc định filter lặng lẽ.

### 13.4. Fail closed có ngoại lệ được thẩm quyền xác nhận

Nếu authorization service timeout, không tự chuyển sang read-all cache. Test kỳ vọng reject/retry theo workflow; nhưng không đánh đồng việc trả lỗi toàn hệ với data leak. Đánh giá availability riêng.

## 14. JSON/GraphQL/gRPC/WebSocket: thêm các bề mặt mới

### 14.1. GraphQL field-level exposure

Một query có thể chọn deeply nested fields không có trong màn hình UI. Test resolver-level authorization cho:
- Mỗi field nhạy cảm và related entity.
- Query aliases, fragments, nested lists, pagination.
- Introspection/schema metadata khi có thể tiết lộ field nhạy cảm theo threat model.
- Authorization error response và partial results.
- Query cost/limits để hạn bulk enumeration.

**Ẩn field khỏi client UI không bảo đảm GraphQL server không trả field đó.**

### 14.2. gRPC và protobuf

Dùng exact schema/field contracts cho response, metadata/trailers và error details. Một protobuf message mới thêm field có thể được client cũ bỏ qua, nhưng field vẫn được truyền trên wire. Kiểm serialized payload và authorized method scope; không chỉ so sánh object mapper.

### 14.3. WebSocket/SSE/subscriptions

Một connection authenticated tại thời điểm đầu có thể tồn lâu sau khi role đổi; server push dữ liệu không còn hợp lệ. Test:
- Subscription tenant A không nhận event B.
- Reconnect với role revoked.
- Auth/authorization recheck với long-lived streams.
- Server không echo raw customer message trong error frame.
- Private channel topics/rooms không được join bằng untrusted client claims.

### 14.4. HTTP headers và URLs

Tránh dùng raw PII trong URL query/path, pagination cursor hoặc signed link. Test actual outbound URL, redirect chain và gateway/proxy logs bằng synthetic identifiers; không gắn auth tokens vào assertion failure text.

### 14.5. Error details và partial success

GraphQL có thể trả `data` một phần kèm `errors`; gRPC có trailers; streaming có chunk trước khi error. Test không dừng ở status code mà phải inspect **mọi payload được gửi trước/sau failure** trong scope.

## 15. Cache, CDN, search và dữ liệu suy luận

### 15.1. Cache-key isolation

Nếu `GET /booking/{id}` được cache chỉ theo path và không gắn verified tenant/role scope, actor B có thể nhận response của A. Test request order A→B và B→A, TTL, logout/revocation, cache warm/cold, multiple instances và variation headers đúng semantics.

### 15.2. Không coi CDN private vì API đã authentication

Cache layer có thể lưu private response hoặc bỏ `Vary`/authorization distinction. Test với fake distinct tenants và content markers; cấu hình Cache-Control/no-store phù hợp nhưng không thay tenant-aware cache key và ownership checks.

### 15.3. Search index và snippets

Index được tạo từ raw database có thể giữ email/notes dù search API chỉ trả `title`. Query highlighting/snippet, autocomplete, filters, facets và total counts có thể lộ. Test source ACL at index/retrieval/output; deletion/correction phải propagate.

### 15.4. Aggregate inference

Báo cáo `count=1` với filters hẹp hoặc khác biệt giữa hai queries có thể tiết lộ sự hiện diện của một người. Test small-group suppression, query budgeting/limiting và access policy theo threat model. **Aggregation không tự bảo đảm anonymous**.

### 15.5. Cursor và identifiers

Opaque pagination cursor vẫn có thể chứa encoded `customerId` hoặc bộ lọc nhạy cảm. Test decode không cần vượt quyền; kiểm design contract và actual token format trong test environment, log/copy behavior và expiry. Không coi base64 là encryption.

## 16. Database: tests đi sát quyền, rows và views

### 16.1. SQL query chỉ lấy các trường cần

~~~sql
-- Ví dụ PostgreSQL trong fixture synthetic; tenant đến từ
-- trusted server authorization, không do client tự khai.
SELECT
    appointment_ref,
    status,
    DATE_TRUNC('day', appointment_start_at)::date AS start_day
FROM booking.appointments
WHERE tenant_id = :verified_tenant_id
  AND appointment_ref = :approved_appointment_ref;
~~~

Đây mới là ví dụ projection, không tự enforce record ownership nếu một actor trong tenant chỉ có quyền một phần records. Thêm authorization guard/RLS/row scope thích hợp.

### 16.2. Query phản ví dụ

~~~sql
-- PHẢN VÍ DỤ: không dùng cho báo cáo trong production.
SELECT *
FROM booking.appointments
WHERE tenant_id = :client_tenant_id;
~~~

Lỗi gồm tin tenant từ client, full-table projection và dữ liệu mới trong schema tự vào result. Ngay cả khi response mapper bỏ email, raw entity có thể đã vào ORM logs, cache, debug và export staging.

### 16.3. RLS và vai trò đặc biệt

PostgreSQL RLS là defense-in-depth có điều kiện. Test role thực và `pg_class.relrowsecurity`, `relforcerowsecurity`, owner/BYPASSRLS/superuser; kiểm view owner/security-invoker theo version. Một session custom setting có thể bị client SQL tùy ý thay, nên không được coi là trusted authorization nếu connection không bị kiểm soát.

### 16.4. Effective privilege test

Kiểm quyền SELECT qua direct/inherited GRANT, PUBLIC, views, functions, default grants. Một role BI không có direct SELECT trên customers nhưng có security-definer function trả full row có thể vẫn lộ data. Test từ **actual role**, không dùng DBA/superuser để làm tất cả assertions.

### 16.5. Database test fixtures và cleanup

Không copy bảng production sang H2/Testcontainers rồi upload DB image; chỉ dùng synthetic seeds. Khi test kết thúc, kiểm artifact/snapshot, giữ fake data theo CI retention; không để test runner tự tạo dump để debug khi failure.

### 16.6. Read replica freshness

Một role bị revoke hoặc PII vừa sửa/xóa ở primary có thể chưa replay ở replica. Test current authorization và read-after-write/correction gate; một query stale có thể cần route primary/fail-closed. Đừng giả định time lag metric nhỏ chứng minh event cụ thể đã apply.

## 17. Messaging: test nguyên envelope, retry và replay

| Đường | Canary/test | Điều cần xác minh |
|---|---|---|
| Producer value | Fake contact field không approved | Không serialize |
| Message key | Opaque ref, không email | Không leaking key |
| Headers/attributes | Fake auth token marker | Reject/sanitize |
| Outbox row | Minimal DTO | Không lưu full CustomerDTO |
| Broker topic | Actual bytes | Contract đúng |
| Consumer identity | Unauthorized group | ACL deny |
| Retry topic | Transient error | Không nhân raw exception |
| DLQ/parking-lot | Malformed event | Restricted data + safe metadata |
| Redrive | Source corrected/deleted | Current policy/replay guard |
| CDC connector | Schema thêm field | Không auto-forward |
| Backups/mirrors | Event cũ | Restore retention/owner review |

### 17.1. Kafka offset không chứng minh xóa dữ liệu

Một consumer commit offset chỉ xác nhận tiến độ theo semantics; message còn trong log/replicas/archives và nhóm khác có thể đọc trong retention. Test ack/offset và broker cleanup độc lập, không đặt assertion “committed ⇒ erased”.

### 17.2. RabbitMQ ACK/NACK và DLQ

Một message ACK có thể rời active queue theo semantics nhưng retry/DLX/quorum replicas/logs/backups có lifecycle khác. Test original payload qua exception handler, queue type, TTL và safe DLQ inspection; không log raw samples.

### 17.3. SQS visibility và delete

Message ReceivedMessage không bị xóa ngay; visibility timeout hết có thể giao lại. Test duplicate handling, DeleteMessage semantics và DLQ retention/redrive theo loại queue đã chọn; không suy provider backups đã erased.

### 17.4. Replay trước và sau sửa dữ liệu

Synthetic event v10 chứa old fake contact, source v12 đã correction. Consumer không được dùng stale contact nếu purpose yêu cầu current recipient. Test stale suppression, out-of-order versions và delete tombstone preventing old upsert reappearance.

### 17.5. DLQ thường nguy hiểm hơn main topic

DLQ có thể chứa original value/key/headers, exception metadata, raw HTTP response và operator comments. Một logger sạch không bảo đảm DLQ sạch; inspect actual DLT format, ACL, retention và supports metadata-only/error-code-only handling.

## 18. Logging, tracing, crash reporting và metrics

### 18.1. Error path là đường leak dễ bỏ qua

Happy path response đã giảm fields, nhưng khi parse JSON lỗi, validation failure hoặc database timeout, framework có thể in raw request body và parameters. Dùng synthetic canary trong test để inspect **app logs, gateway logs, APM mock, tracing exporter và error reporting**.

### 18.2. Không log PII bằng nhiều tên

Các patterns cần tránh:
- Full DTO hoặc raw `toString()`.
- HTTP Authorization/Cookie, reset tokens.
- Email/phone/notes trong MDC hoặc OpenTelemetry baggage.
- SQL bound PII values hoặc exception message.
- Message value/key toàn bộ ở retry logger.
- Query params chứa sensitive identifiers.
- Customer ID/email trong metrics label.
- Raw screenshot/console output của test failure.

### 18.3. Structured logging và redaction

Một log an toàn hơn:

~~~json
{
  "eventType": "booking_api_denied",
  "requestRef": "req-test-018",
  "policyVersion": 4,
  "actorScopeRef": "synthetic-tenant-a",
  "operation": "BOOKING_SUMMARY_VIEW",
  "outcome": "DENIED",
  "reasonCode": "RECORD_SCOPE_MISMATCH",
  "payloadLogged": false
}
~~~

References vẫn có thể liên kết nên phải có ACL và retention. **Redaction phải đúng nghĩa xóa/scrub content**, không che UI nhưng giữ raw trong log payload.

### 18.4. Tracing propagation

Context injection auto-propagation có thể mang baggage từ request đến queue, gateway, BI, vendor. Test trace headers thực tế, not just application log code. Cho phép trace ID và safe metadata khi cần; không gửi customerEmail dưới guise of correlation.

### 18.5. Scanner test có false positives

Một synthetic string trông giống email có thể bị regex bắt, nhưng quan trọng là kiểm **source/target fields và approved purpose**. DLP match có thể là signal để điều tra, không chứng minh đã có breach nếu chưa xem scope. Tương tự no match không chứng minh không leak.

## 19. Export, report, file và object storage

### 19.1. Final output và staging đều phải tối thiểu

Nếu monthly report chỉ có 3 aggregate fields nhưng worker `SELECT *` vào raw Parquet staging, test chỉ nhìn final CSV sẽ bỏ qua exposure. Cần inspect **data access projection, temporary object schema, file inventory và download recipient**.

### 19.2. Format-specific checks

| Format | Kiểm thử |
|---|---|
| CSV/TSV | Header allowlist, formula-like cells, encoding và raw values |
| XLSX | Hidden sheets, metadata, formulas, comments |
| JSON/NDJSON | Nested properties, unknown fields, unapproved collections |
| PDF | Text layer sau redaction, annotations, embedded objects |
| ZIP/TAR | File list, filenames, hidden entries, archive contents |
| Images | EXIF, metadata, OCR, thumbnails |
| Parquet/warehouse | Physical columns, partition metadata, raw staging |
| Log archive | Request/response bodies, secrets, retention |

### 19.3. Signed URL không phải quyền dùng dữ liệu

Test download endpoint kiểm current actor/recipient, TTL/link scope, job ownership và direct object ACL. Link hết hạn chỉ hạn khả năng dùng link; file trên laptop/vendor không bị xóa. Không claim “all copies deleted” từ HTTP 403/404.

### 19.4. Bucket ACL và versions

Test quyền object read/list/get, public access policy, cross-account grants, snapshots/versions và replication theo risk. Không dùng test cleanup trên production bucket không được phép; với synthetic bucket, kiểm per-artifact lifecycle và log limitations.

### 19.5. BI và analytics report

Nếu consumer chỉ được nhận aggregate, một export full customer records là lỗi ngay cả khi đặt file trong encrypted storage. Kiểm **purpose/field/row/recipient/destination**, không dùng encryption làm “waiver” cho over-sharing.

## 20. CI/CD, git, build artifacts và collaboration tools

CI thường có quyền rộng và tự lưu logs, caches, artifacts. Một test suite bảo vệ PII phải bảo vệ chính pipeline của nó.

### 20.1. Nguồn leak trong development workflow

- Fixture được copy từ production DB dump.
- Sample requests trong README/OpenAPI chứa token/customer data thật.
- Git commit config credentials, `.env`, local DB backup.
- Test failure in `assertEquals` in toàn JSON body vào log.
- Screenshot/browser trace của test có PII thật.
- JUnit XML reports chứa request/response.
- CI artifacts giữ raw logs, build cache, seed files.
- Pull request từ fork có secrets/prod data.
- Container images chứa fixture/database snapshots.
- Dependency scanner upload toàn source/config tới vendor không duyệt.
- Copilot/AI code tools nhận context chứa raw production data.

### 20.2. Secret scanning và provenance

Dùng repo/commit/build scanners cho secrets, fake PII markers và binary artifact types; kết quả scan có false positives/negatives, cần triage và root-cause. **Đừng kiểm scanner bằng cách commit credentials thật.** Nếu phát hiện secret hợp lệ đã bị lộ, rotate/revoke theo incident procedure, không chỉ xóa commit mới.

### 20.3. CI variable protection

Secrets phải scope theo environment/workflow, không cung cấp cho untrusted build context hoặc pull-request code tùy ý. Không bật verbose command echo chứa secrets. Data leakage tests dùng fake creds theo test policy.

### 20.4. Tests không được in raw expected/actual

Assertion failure có thể đưa cả response payload vào console/JUnit report. Với synthetic data điều này ít rủi ro hơn nhưng vẫn tạo bản; với test production-derived thì không chấp nhận. Ưu tiên báo **forbidden JSON path, marker ref, event ref, error code**, không dump full body.

### 20.5. Artifact TTL phải có policy

Test video, traces, log bundles, upload reports, code coverage và DB files có lifecycle và access controls riêng. Không coi temporary artifact mặc nhiên tự xóa khi job kết thúc.

## 21. Dev, staging, preview và test-data leakage

### 21.1. Không dùng production copy như default seed

Một môi trường staging dễ truy cập hơn primary có thể chứa đầy đủ PII nếu clone backup. **Dev/staging vẫn là nơi xử lý dữ liệu**, phải có data map, classification, access/retention và test provenance. Khi không cần dữ liệu thật, dùng synthetic.

### 21.2. Preview environments tự nhân data

Một pull request có thể tạo ephemeral environment cùng database seed, storage, logs và preview URL. Kiểm:
- Synthetic fixtures by default.
- DB/network access separation.
- IAM/resource naming theo environment.
- No public bucket hoặc unauthenticated preview data.
- Teardown của database, volumes, secrets, snapshots, logs.
- Failure cleanup khi CI job bị cancel.
- Không kết nối tự động tới production vendor/webhook.

### 21.3. Masking data copy phải được xác minh tại nguồn

Nếu tổ chức cho phép production-derived data trong test theo phê duyệt, cần transformation có kiểm soát trước khi dữ liệu vào môi trường rộng hơn. Một script mask UI có thể để original raw ở backup/staging. Kiểm actual copied artifact, linkability, key mapping và restrictions.

### 21.4. Không gọi random substitution là anonymization tự động

Thay tên bằng tên khác nhưng giữ chính xác địa chỉ, lịch sử giao dịch và mapping có thể tái nhận diện. Threat model và quy định áp dụng quyết định dữ liệu có thể dùng như thế nào; không tự chứng minh anonymization chỉ bằng việc dùng faker library.

### 21.5. Test dữ liệu sau teardown

Một environment bị delete có thể để lại object versions, database snapshots, container volumes, telemetry, queue retries và vendor webhook events. Test lifecycle theo inventory và report **CLEANUP_VERIFIED_FOR_SCOPE / PARTIAL / UNKNOWN**.

## 22. Cloud/SaaS, vendor và egress testing

Một API có thể trả dữ liệu tối thiểu cho user nhưng đồng thời gửi toàn bộ request tới analytics SaaS, notification provider hoặc support platform. **Egress testing** xác minh dữ liệu thực sự rời ứng dụng theo approved recipient, data categories, purpose, location và contract.

### 22.1. Recipient registry là phần của test oracle

Một recipient được duyệt nhận monthly aggregate không tự được nhận contact email hoặc raw notes. Test đối chiếu **recipient ref, destination, data class, field paths, tenant scope, purpose và policy version**, không chỉ URL thuộc domain được phép.

### 22.2. Mock trước, sandbox có phê duyệt sau

Trong CI nên dùng fake SMTP, mock HTTP server, fake Kafka consumer, object storage emulator hoặc isolated test bucket, một adapter chỉ capture request shape. Không gửi test canary/PII tới endpoint internet bên ngoài không được phê duyệt. Hạn outbound network access của runner theo chính sách.

### 22.3. URL và redirect

User không được tự cung cấp arbitrary export/webhook destination mà bỏ qua destination registry. Trong mạng thử nghiệm, kiểm tra URL validation, redirect behavior và egress controls. Không dùng kiểm thử này để thăm dò private networks hoặc external systems ngoài quyền.

### 22.4. Vendor change cũng làm cũ test result

Subprocessor, region, retention, AI training option, connector OAuth scope hoặc API schema đổi có thể thay data transfer risk. Contract tests và approval phải ràng buộc recipient/version. Không dùng approval cũ vô thời hạn.

### 22.5. Vendor ACK khác deletion verification

HTTP 200, queue ACK và vendor receipt chỉ chứng minh một bước theo protocol. Test cần tách transfer, acceptance, recipient data handling, retention, deletion request, attestation và unknown copies.

## 23. AI/RAG và hai nghĩa của “data leakage”

### 23.1. Privacy/security data leakage

- Retriever trả tài liệu ngoài source ACL hoặc tenant.
- RAG context đã chứa note khách khác trước khi model sinh câu trả lời.
- Prompt/payload đến AI provider chứa raw customer PII ngoài approved purpose.
- Tool của AI agent xuất file qua recipient/destination chưa được phép.
- Embedding/search index giữ dữ liệu đã sửa/xóa.
- Model output tiết lộ synthetic canary của actor B cho actor A.
- Prompt traces và evaluation datasets giữ data sau workflow.

Test cần **retrieved chunks, tool authorization, outbound prompt, provider mock capture, answer và downstream artifacts**; output không nhắc lại marker vẫn chưa chứng minh model không từng nhận nó.

### 23.2. ML methodological leakage là lỗi khác

- Fit scaler/imputer trên toàn bộ dữ liệu gồm final test.
- Dùng target hậu nghiệm làm input feature.
- Train/test split không tách cùng customer theo yêu cầu.
- Historical event xuất hiện trước prediction cutoff nhưng available sau cutoff.
- Tune lặp lại trên holdout final.

Những lỗi này làm ước lượng performance sai nhưng **không nhất thiết là unauthorized disclosure**. Nên test riêng: điểm đúng phương pháp ML và quyền xử lý/privacy. Không dùng một PASS của phương pháp học máy để kết luận dữ liệu cá nhân không bị lộ.

### 23.3. RAG source ACL với synthetic canaries

Tạo tài liệu A và B thuộc hai tenants, chứa hai canary giả khác nhau. Actor A chỉ được truy xuất A. Kiểm retriever result trước model invocation, prompt thực đưa tới fake provider và final output. Một answer không có canary B không đủ nếu provider đã nhận context B.

### 23.4. Prompt injection không tự tạo quyền

Một tài liệu synthetic có chuỗi hướng dẫn bỏ qua policy không được làm agent bypass authorization của retriever hoặc tool. Test trong sandbox được phép, đảm bảo principal/tenant/purpose kiểm ở tool boundary thay vì tin nội dung được truy xuất.

### 23.5. Embedding không mặc nhiên anonymous

Vector hoặc các nhãn dự đoán có thể liên kết/suy luận thông tin nhạy cảm. Review source, pre-ingest minimization, provider handling, retention và source correction/delete propagation; không tự hạ classification vì dữ liệu đã là vector.

## 24. Correction, deletion, retention và restore tests

### 24.1. Mỗi sink có lifecycle riêng

Một DELETE trên primary không chứng minh:
- Read replica đã replay.
- Cache/Redis và search snippets đã invalidated.
- Kafka retry/DLQ và compacted topic đã dispose.
- Warehouse/BI/AI embeddings đã xử lý data.
- Export object versions và browser downloads đã hết.
- Backup/snapshot sẽ không khôi phục record cũ.
- Vendor copies đã xóa theo contract.

Test per-sink, source version và purpose. Không gọi một cờ SQL DELETE_SUCCESS là evidence mọi bản được xóa.

### 24.2. Quyền bị thu hồi trong lúc xử lý

Test role revoked trước worker export/delivery, long-lived WebSocket còn mở, signed URL đã cấp, và broker retry đang chờ. Data/delivery layer phải recheck theo policy, không tin authorization snapshot vô hạn.

### 24.3. Retention-only và hold

Dữ liệu phải giữ vì nghĩa vụ hợp lệ không được janitor xóa bừa. Nhưng nó cũng không được dùng cho marketing, analytics hoặc AI ngoài purpose. Test riêng **preservation** và **processing permission**.

### 24.4. Restore reappearance

Khôi phục synthetic snapshot version cũ, rồi:
1. Chặn API/consumer/exports trước revalidation.
2. Áp current deletion/correction/authorization ledger.
3. Test old record không được phục vụ hoặc replay trái policy.
4. Test caches, indexes, object versions và destinations.
5. Ghi các sink chưa được kiểm chứng PARTIAL/UNKNOWN.
6. Không tuyên bố physical erasure chỉ từ một API 404.

### 24.5. Không dùng test để phá dữ liệu ngoài quyền

Nếu backup có hold hay scope không rõ, không thử purge trên production để lấy PASS. Mô phỏng trong isolated environment; với production dùng metadata/config/access review có thẩm quyền.

## 25. Egress canary manifest và positive control

Test có thể mô tả một marker synthetic:

~~~json
{
  "testRunRef": "dl-test-demo-034",
  "environment": "isolated-integration",
  "purposeRef": "BOOKING_SUMMARY_VIEW",
  "principalRef": "synthetic-tenant-a-owner",
  "markerRef": "CANARY_PRIV_NOTE_A_7Q2",
  "sourceFixtureRef": "booking-a-17",
  "allowedSinks": ["test-database-source"],
  "forbiddenSinks": [
    "booking-summary-http",
    "app-error-log",
    "mock-analytics-vendor",
    "shared-retry-dlq",
    "test-csv-export"
  ],
  "expectedRetentionRef": "SYNTHETIC_TEST_ARTIFACT_POLICY",
  "captureRawContent": false,
  "result": "NOT_EXECUTED"
}
~~~

### 25.1. Capture tối thiểu

Mock collector chỉ cần markerRef, sinkRef, requestRef, matched/absent, policyVersion; không giữ toàn request body nếu không cần. Collector và fixtures cũng có retention/ACL.

### 25.2. Kiểm ba giai đoạn

- **Pre-egress:** DTO, serializer, field/key/header policy.
- **On-wire:** Actual HTTP/body/headers, broker envelope hoặc file bytes tới mock.
- **Post-delivery:** Captured sink metadata, retry, logs và cleanup.

### 25.3. Không có traffic không phải PASS

Nếu fake provider nhận 0 request vì network failure, canary vắng mặt không chứng minh field minimization. Positive control xác nhận đúng **số requests, destination, method và approved safe field** đã đến. Khi collector chưa chạy, result là BLOCKED hoặc FAIL_FOR_COVERAGE.

### 25.4. Trạng thái test deny phải có nguyên nhân

Một unapproved recipient bị chặn vì DNS outage không kiểm policy. Trong sandbox, cấu hình approved và disallowed mock destinations để test engine phân biệt theo registry và vẫn có network connectivity.

## 26. Spring Boot/JUnit: test response field allowlist

Ví dụ dưới dùng **JUnit 5, Spring Boot, Spring Security Test, MockMvc và Jackson**. Các endpoints, fixtures, roles, imports và identity mapping là giả định. Đây là skeleton đào tạo, không phải chương trình production hoàn chỉnh.

~~~java
@SpringBootTest
@AutoConfigureMockMvc
@ActiveProfiles("isolated-integration")
class BookingSummaryLeakageIT {

    @Autowired MockMvc mvc;
    @Autowired ObjectMapper mapper;

    @Test
    void ownerSeesOnlyApprovedFields() throws Exception {
        MvcResult result = mvc.perform(
                get("/api/appointments/apt-test-a-17/summary")
                    .with(user("owner-a")
                        .authorities(new SimpleGrantedAuthority(
                            "booking:summary:read"))))
            .andExpect(status().isOk())
            .andReturn();

        JsonNode body = mapper.readTree(
            result.getResponse().getContentAsString());

        assertThat(body.size()).isEqualTo(3);
        assertThat(body.has("appointmentRef")).isTrue();
        assertThat(body.has("status")).isTrue();
        assertThat(body.has("startDay")).isTrue();

        assertThat(body.has("contactEmail")).isFalse();
        assertThat(body.has("phoneNumber")).isFalse();
        assertThat(body.has("supportNotes")).isFalse();
        assertThat(body.has("customer")).isFalse();
    }

    @Test
    void userACannotReadTenantBRecord() throws Exception {
        // Fixture owner-b đọc được apt-test-b-41.
        // Actor owner-a không được xem record tenant B.
        mvc.perform(
                get("/api/appointments/apt-test-b-41/summary")
                    .with(user("owner-a")
                        .authorities(new SimpleGrantedAuthority(
                            "booking:summary:read"))))
            .andExpect(status().isForbidden());
    }

    @Test
    void unauthenticatedRequestDoesNotExposeData()
            throws Exception {
        mvc.perform(
                get("/api/appointments/apt-test-a-17/summary"))
            .andExpect(status().isUnauthorized());
    }
}
~~~

### 26.1. Giới hạn MockMvc

Nếu API chọn trả 404 thay 403 để không lộ existence, expected status phải theo security contract. User principal giả lập chỉ hữu ích khi authorization layer/fixtures thật map đúng identity tới tenant; mock authorization luôn ALLOW sẽ làm test BOLA vô nghĩa. Cần bổ sung test full token/gateway chain.

### 26.2. Ba fields ở root chưa đủ cho nested DTO

Với nested approved objects, cần recursive paths và value semantics. Một nested email bên dưới object hợp lệ bị bỏ qua nếu chỉ assert root có ba keys. Test negative khi schema thêm secondaryEmail.

### 26.3. Assertion failures cũng có thể nhân data

Một assertion fail có thể in expected/actual JSON trong CI. Dùng synthetic data, safe path reporting và artifact policy. Không log token/cookie hoặc raw production-derived payload khi lỗi.

### 26.4. Test hidden paths

Bên cạnh response body, kiểm HTTP headers, error response, redirect, file download, cache và APM mock; controller test pass không chứng minh mọi boundaries sạch.

## 27. JUnit: helper kiểm nested JSON paths

Helper minh họa thu thập field paths, dùng ký hiệu [] cho phần tử arrays. So actual paths với một allowlist **đã review độc lập**, không tự generate expected từ DTO đang được test.

~~~java
public final class JsonFieldContract {

    private JsonFieldContract() {}

    public static Set<String> collectPaths(JsonNode root) {
        Set<String> paths = new LinkedHashSet<>();
        walk(root, "", paths);
        return paths;
    }

    private static void walk(
            JsonNode node, String prefix, Set<String> paths) {
        if (node.isObject()) {
            Iterator<Map.Entry<String, JsonNode>> fields = node.fields();
            while (fields.hasNext()) {
                Map.Entry<String, JsonNode> entry = fields.next();
                String path = prefix.isEmpty()
                        ? entry.getKey()
                        : prefix + "." + entry.getKey();
                paths.add(path);
                walk(entry.getValue(), path, paths);
            }
        } else if (node.isArray()) {
            String arrayPath = prefix + "[]";
            paths.add(arrayPath);
            for (JsonNode element : node) {
                walk(element, arrayPath, paths);
            }
        }
    }
}
~~~

Kiểm contract:

~~~java
Set<String> approvedPaths = Set.of(
        "appointmentRef",
        "status",
        "startDay"
);
Set<String> actualPaths = JsonFieldContract.collectPaths(body);
Set<String> unexpectedPaths = new HashSet<>(actualPaths);
unexpectedPaths.removeAll(approvedPaths);

assertThat(unexpectedPaths)
    .as("Unapproved JSON field paths")
    .isEmpty();
~~~

### 27.1. Giới hạn của helper

Không phát hiện field có tên hợp lệ nhưng giá trị bị map sai thành raw email; cần type/semantic tests và canaries. Mảng rỗng không reveal element structure, nên test schema với nonempty nested fixtures. Không quên headers và binary payloads.

### 27.2. Paths lặp lại không chứng minh nhiều records đúng quyền

Set chỉ ghi cấu trúc, không kiểm từng phần tử array có đúng tenant/case owner. Dùng row-level assertions cho toàn collection và positive control.

### 27.3. Contract phải versioned

Khi data owner thêm approved field có lý do, cập nhật policy version, test expectation và review. Không sửa expected theo actual chỉ để làm pipeline xanh.

## 28. JUnit: negative test cần positive control

Một test cross-tenant tốt chứng minh record B tồn tại và owner B truy cập được trước khi actor A bị chặn.

~~~java
@Test
void crossTenantAccessIsDeniedWithPositiveControl()
        throws Exception {

    mvc.perform(
            get("/api/appointments/apt-test-b-41/summary")
                .with(user("owner-b")
                    .authorities(new SimpleGrantedAuthority(
                        "booking:summary:read"))))
        .andExpect(status().isOk());

    mvc.perform(
            get("/api/appointments/apt-test-b-41/summary")
                .with(user("owner-a")
                    .authorities(new SimpleGrantedAuthority(
                        "booking:summary:read"))))
        .andExpect(status().isForbidden());
}
~~~

### 28.1. Mapping fixture phải trung thực

Nếu app dùng tenant claim từ JWT, Spring Security Test user principal không tái hiện custom claims. Test phải xây synthetic tenant map hoặc đi qua actual token verification. Không coi mock principal thiếu business context là bằng chứng RLS.

### 28.2. Batch và nested resource

Thử batch gồm IDs A/B và GraphQL nested resolver. Business/security owner phải định trước reject whole batch hoặc lọc authorized subset; không trả cả record B.

### 28.3. Test độ mới quyền

Đưa user A vào revoked state trong authority, rồi request bằng cursor/session/job cũ. Cache và background workers phải tuân current policy trong scope, không tin initial login mãi.

## 29. Fake sinks kiểm logs, DLQ và vendor

~~~text
FakeAuditSink:
  record(eventRef, reasonCode, safeScopeRef)
  assertNoRawCustomerFields()

FakeVendorGateway:
  countApprovedRequests()
  assertApprovedRecipientAndPurpose()
  assertNoField("supportNotes")
  assertNoField("marketingProfile")

FakeDlqInspector:
  captureActualDltEnvelope()
  assertNoRawAuthorizationHeader()
  requireRestrictedScope()

FakeTraceExporter:
  recordSpanNamesAndSafeAttributes()
  assertNoEmailOrPhoneLabels()
~~~

### 29.1. Lỗi và positive traffic

Gây downstream mock trả HTTP 503; quan sát safe error code, retry/DLQ envelope và logs. Fake vendor phải nhận đúng request hợp lệ trước khi test absence of marker; zero traffic do mạng lỗi là BLOCKED/FAIL_FOR_COVERAGE.

### 29.2. Instrumentation bên ngoài application logs

Gateway hoặc APM agent có thể gửi body trực tiếp qua exporter. Test với instrumentation cấu hình đại diện và mock collector; đừng khẳng định phủ production provider từ một fake sink.

### 29.3. Capture chỉ metadata cần thiết

Nếu collector xem request shape, lưu field paths, presence flags và safe refs thay vì full body. Test evidence không trở thành bản sao raw data mới.

## 30. Database integration, Testcontainers và RLS

Một H2 in-memory database không luôn phản ánh PostgreSQL RLS, role inheritance, JSONB, view-owner hoặc transaction routing. Với các controls này, dùng PostgreSQL test instance tương thích và fixtures synthetic; không dùng superuser để thay cho business login role.

~~~mermaid
flowchart LR
    T["JUnit integration tests"] --> I["Test principals / roles"]
    I --> A["Spring Boot API"]
    A --> P["Isolated PostgreSQL"]
    P --> D["Synthetic tenant A/B"]
    T --> M["Metadata-only test evidence"]
    A --> B["Mock queue/vendor/APM"]
    T --> C["Approved data contract"]
    C --> I
    T --> R["Effective grants/RLS tests"]
    R --> P
~~~

### 30.1. Kiểm những gì thuộc database

- Reporting role không SELECT raw customers nếu purpose chỉ aggregate.
- RLS lọc rows theo actual DB role và verified tenant.
- Owner/BYPASSRLS/superuser semantics được kiểm.
- View/security-definer function không mở raw data.
- Pool reuse không giữ tenant context cũ.
- Query projection không tự mở rộng khi thêm secondary_email.
- Read replica stale sau delete/revoke được xử lý theo approved consistency.
- Test source schema mới và field classification unknown.

### 30.2. SQL kiểm RLS configuration

~~~sql
SELECT
    n.nspname AS schema_name,
    c.relname AS table_name,
    c.relrowsecurity AS rls_enabled,
    c.relforcerowsecurity AS force_rls
FROM pg_class AS c
JOIN pg_namespace AS n ON n.oid = c.relnamespace
WHERE n.nspname = 'booking'
  AND c.relkind IN ('r', 'p')
ORDER BY n.nspname, c.relname;
~~~

Những flags này chỉ là metadata, không chứng minh policy/role/view/authorization path đúng. Cần actual role tests và negatives.

### 30.3. Không làm test runner thành admin production

Isolated test DB được seed synthetic, không kết nối DB thật. Container volumes, logs, WAL, snapshots và CI images cũng có cleanup policy. Nếu dùng production-derived subset theo approval, không đưa vào public CI.

### 30.4. Test data reconciliation

Một negative query trả 0 rows có thể vì fixture trống. Cần positive owner-control, source row counts và synthetic IDs. Khi test deletion, cần verifier đúng quyền/scope, source version và replay state, không lấy 404 là bằng chứng physical erase.

## 31. YAML: data leakage test policy as code

Đây là **schema minh họa cho bài học**, không phải cấu hình có sẵn của Spring, Kubernetes, Kafka hoặc CI. Các policy refs cần được ánh xạ tới controls và owner thật trong triển khai.

~~~yaml
policy_id: DATA_LEAKAGE_TEST_BOOKING_V1
module: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION
chapter: Development và testing
topic: Data leakage test
policy_version: 1
state: APPROVED_EXAMPLE

governance:
  business_owner_ref: team/booking
  data_owner_ref: team/customer-data
  qa_owner_ref: team/qa
  security_reviewer_ref: team/security
  privacy_records_authority_ref: team/privacy-records
  platform_owner_ref: team/platform
  approved_purposes_ref: BOOKING_PURPOSE_REGISTRY_V3
  classification_registry_ref: BOOKING_DATA_LABELS_V3
  unknown_data_class: RESTRICT_AND_REVIEW

fixtures:
  default_source: SYNTHETIC_ONLY
  no_production_data_in_ci_by_default: true
  allow_real_secrets_as_canaries: false
  test_environment_ref: ISOLATED_TEST_ENVIRONMENT_V2
  require_multiple_synthetic_tenants: true
  require_approved_positive_controls: true
  test_artifact_retention_ref: QA_ARTIFACT_LIFECYCLE_V2

contract:
  use_case: BOOKING_SUMMARY_VIEW
  allowed_fields:
    - appointmentRef
    - status
    - startDay
  forbidden_fields:
    - contactEmail
    - phoneNumber
    - supportNotes
    - customer.secondaryEmail
    - accessToken
    - internalCustomerRef
  unknown_fields: REJECT_OR_REVIEW
  require_recursive_json_path_validation: true
  require_record_level_authorization: true
  require_verified_tenant_scope: true
  bypass_for_debug_mode: false

boundaries:
  - source_ref: booking-api
    sink_ref: booking-summary-http
    validation: OUTPUT_FIELD_AND_ROW_CONTRACT
  - source_ref: booking-api
    sink_ref: application-logs
    validation: NO_RAW_PII_OR_SECRETS
  - source_ref: booking-db
    sink_ref: monthly-report-export
    validation: SOURCE_SIDE_AGGREGATION
  - source_ref: booking-outbox
    sink_ref: booking-events
    validation: MINIMAL_ENVELOPE_CONTRACT
  - source_ref: booking-events
    sink_ref: restricted-dead-letter
    validation: DLQ_SCOPE_AND_RETENTION
  - source_ref: booking-api
    sink_ref: approved-notification-provider-mock
    validation: RECIPIENT_AND_PAYLOAD_CONTRACT
  - source_ref: booking-notes
    sink_ref: ai-rag-context
    validation: SOURCE_ACL_AND_MINIMIZATION

security_tests:
  require_anonymous_denial: true
  require_cross_tenant_negative_tests: true
  require_cross_record_negative_tests: true
  require_property_level_denial_tests: true
  require_role_revocation_race_tests: true
  require_current_source_version: true
  require_error_path_leakage_tests: true
  require_actual_serialized_payload_checks: true
  require_schema_drift_regression: true

egress:
  outbound_test_destinations: APPROVED_MOCK_SINKS_ONLY
  unknown_external_recipient: DENY
  require_positive_traffic_control: true
  capture_raw_payload_by_default: false
  separate_delivery_from_deletion_evidence: true

lifecycle:
  source_correction_and_delete_tests: true
  cache_and_replica_freshness_tests: true
  retry_dlq_backups_review: true
  restore_reappearance_tests: true
  legal_hold_policy_ref: BOOKING_HOLD_REGISTRY_V2
  no_destructive_production_purge_tests: true
  unknown_copy: PARTIAL_WITH_OWNER

observability:
  no_raw_body_in_test_log: true
  no_tokens_in_report: true
  no_email_as_metric_label: true
  safe_test_evidence_retention_ref: QA_EVIDENCE_RETENTION_V2
  require_scope_and_limitations: true

review_triggers:
  - new_customer_field_or_sensitive_category
  - new_api_graphql_or_grpc_endpoint
  - new_message_topic_or_consumer
  - new_log_agent_or_observability_vendor
  - new_ci_runner_or_artifact_storage
  - new_data_export_or_saas_destination
  - new_backup_restore_or_cloud_region
  - authorization_policy_change
  - data_deletion_retention_change
  - observed_sensitive_marker_in_forbidden_sink
~~~

### 31.1. Policy-as-code không tự enforce

Nếu YAML nói NO_RAW_PII_OR_SECRETS nhưng log interceptor vẫn ghi request body, test phải FAIL. Cần actual runtime checks, not only presence of policy labels.

### 31.2. Contract independent of implementation

Approved field list nên do governance review, không sinh tự động từ DTO/serializer. Nếu code thêm field, tests chặn cho tới khi purpose/data owner phê duyệt; không thay snapshot expected chỉ để pass.

### 31.3. Không tự chọn retention mặc định

Các reference phải trỏ đến approved policies theo data class/purpose. CI logs, DLQ và vendor retention có thể khác; không mặc định mọi nơi xóa sau một con số ngày.

## 32. JSON: bằng chứng thực thi test và giới hạn

~~~json
{
  "testRunRef": "data-leakage-it-demo-014",
  "environment": "isolated-integration",
  "appVersionRef": "build-demo-v12",
  "schemaVersionRef": "booking-api-v6",
  "policyVersion": 4,
  "purposeRef": "BOOKING_SUMMARY_VIEW",
  "principalRef": "synthetic-owner-a",
  "resourceScopeRef": "tenant-a-fixtures",
  "testMethod": "recursive-json-contract-and-cross-tenant-negative",
  "result": "PASS_FOR_TESTED_SCOPE",
  "evidenceRef": "safe-test-result-014",
  "rawPayloadInEvidence": false,
  "limitations": [
    "production vendor copies not tested",
    "broker backups not inspected",
    "non-HTTP paths evaluated separately"
  ]
}
~~~

### 32.1. Trạng thái kết quả không được lẫn lộn

| Result | Ý nghĩa có căn cứ |
|---|---|
| PASS_FOR_TESTED_SCOPE | Phù hợp oracle trong actor/sink/env/version đã thử |
| FAIL_CONFIRMED_IN_TEST | Observed unapproved data path trong test |
| BLOCKED | Hạ tầng/permission không cho test chạy; không thành PASS |
| PARTIAL | Một số paths thiếu kiểm |
| UNKNOWN | Chưa thể xác minh một sink/copy hoặc nguồn quyền |
| NOT_APPLICABLE | Có bằng chứng sink không tồn tại trong scope |
| QUARANTINED | Đã hạn truy cập nhưng chưa chứng minh erased |
| CLEANUP_VERIFIED_FOR_SCOPE | Managed copy đã kiểm chứng trong phạm vi xác định |
| RECIPIENT_ACKNOWLEDGED | Bên nhận mới xác nhận yêu cầu, chưa chắc đã xóa |

### 32.2. Không dùng PASS mới để xóa incident cũ

Sửa serializer làm output mới đúng không xử lý dữ liệu từng vào broker, APM, warehouse hoặc vendor. Cần per-copy inventory, evidence và remediation.

### 32.3. Risk-weighted closure

Nếu 100 tests HTTP PASS nhưng một log sink vẫn ghi secret marker, đó là failure ưu tiên cao. Không dùng pass percentage che lấp rủi ro ở trust boundary khác.

## 33. Test coverage, quality gates và mutation testing

### 33.1. Test pyramid cho data leakage

~~~mermaid
flowchart TB
    A["Data purpose/classification approved contracts"] --> B["Fast unit/mapper/schema tests"]
    B --> C["Authz + DB + broker integration tests"]
    C --> D["E2E HTTP/GraphQL/cache/egress tests"]
    D --> E["Lifecycle/revoke/restore exercises"]
    E --> F["Evidence review with limitations"]
~~~

### 33.2. CI gate nên là nhiều lớp

- Schema/DTO allowlist contract checks.
- Secret/PII-in-source and artifact scanners.
- Unit test for recursive field/record scopes.
- Database role/RLS negative tests.
- Error-path log/APM mock assertions.
- Broker envelope and DLQ integration tests.
- External egress to approved mock recipients.
- Controlled test cleanup and artifact inventory.
- Manual approval if policy/schema/recipient materially changed.

### 33.3. Mutation testing giúp phát hiện test yếu

Có thể dùng **mutation trong test environment** để giả lập bỏ tenant WHERE, serialize một extra field hoặc thay authorized actor, rồi xem tests có fail không. Mục tiêu là kiểm độ nhạy oracle, không triển khai lỗi vào production. Tạo fake mutation ở fixture/code test, không lấy PII thật để trình diễn.

### 33.4. Test trùng lặp nhưng thiếu path

10 tests cùng gọi một GET có thể không kiểm WebSocket, export hoặc logs. Coverage nên đo theo **data-flow edges, field classes, role/tenant matrix và sink inventory**, không chỉ số lượng test cases.

### 33.5. Evidence retention cho CI

Kết quả test có thể được lưu trong artifact server. Không đính kèm full raw requests khi fail; chỉ lưu safe test ID, forbidden path, result, env/version và remediation ticket. Dọn artifacts/screenshots/logs theo policy, tránh test suite tự gây lộ.

## 34. Threat model cho Data leakage test

| Threat/failure mode | Đường dữ liệu | Kiểm thử/kiểm soát |
|---|---|---|
| Excessive data exposure | Entity → JSON | Recursive allowlist |
| BOLA/IDOR | GET by resourceRef | Actor/record negative tests |
| Property-level access bypass | Nested API response | Field authorization |
| Mass assignment | Request JSON → entity | Input allowlist |
| Cross-tenant joins | SQL → data access | RLS/tenant predicates |
| Read replica stale access | DELETE/revoke → reader | Version/freshness tests |
| Shared cache cross-tenant | HTTP → Redis/CDN | Scoped keys và auth |
| GraphQL resolver bypass | Query nested fields | Resolver policy matrix |
| WebSocket role revoked | Long-lived session | Re-auth/recheck |
| Error body echoes input | Validation/exception | Safe error contracts |
| Debug log stores PII | Middleware → APM | Canary/log sink assertions |
| Token in tracing baggage | Context propagation | Header/attribute policy |
| Raw message key | Producer → broker | Envelope contract |
| DLQ contains original PII | Consumer error | Actual DLT inspection |
| CDC before/after images | Source → CDC/BI | Source projection |
| Broker replay after deletion | Old event → consumer | Current version gate |
| Search snippet reveals notes | Index → API | Source ACL + output tests |
| Count inference | Analytics filters | Small-group disclosure |
| Raw staging before masking | DB → export staging | Source-side projection |
| PDF redaction overlay | File → text layer | True redaction validation |
| CSV formula-like cell | Export → spreadsheet | Format-safe output |
| Public bucket/object version | Artifact store | IAM/versions test |
| Signed link forwarding | Export → download | Current owner/recipient check |
| Production snapshot in staging | Backup → dev environment | Provenance restrictions |
| CI report raw payload | Test → logs/artifacts | Safe assertion output |
| Secrets in git | Repo → remote | Credential scanning/rotation |
| Vendor receives wrong data | Adapter → SaaS | Contract/mock egress |
| Cloud region drift | Broker/bucket/provider | IaC and transfer registry |
| RAG cross-tenant context | Search → model prompt | Retriever ACL + prompt capture |
| AI tool unapproved egress | Agent → connector | Tool-level authorization |
| Backup restores deleted record | Snapshot → application | Current deletion ledger |
| Legal hold misuse | Retention-only → BI | Purpose isolation |
| False deletion proof | 404 because RLS | Privileged scoped verifier |
| Canary never exercised | Test sink receives nothing | Positive control |
| Dynamic schema field creep | DTO added secondaryEmail | Contract schema drift |
| Release config differs from test | Debug/prod exporter | Configuration parity review |
| Reviewer approves raw access | Unnecessary broad role | Separation of duties |
| User can download other's file | jobRef → object store | IDOR on artifact gateway |
| Wrong default for unknown label | Classification metadata missing | Fail safe |
| Secret leaked in metrics label | Error path → TSDB | Low-cardinality safe labels |

### 34.1. Threat model phân biệt bốn trạng thái

**Could access** là exposure risk; **did access** cần evidence; **did transfer** cần destination/process evidence; **copy deleted** cần phương pháp xác minh theo phạm vi. Một test fail ở property-level response không cho phép suy ngay toàn DB bị tải, nhưng cũng không được bỏ qua risk vì chưa chứng minh attacker từng đọc.

### 34.2. Kiểm chứng có thể gây tác dụng phụ

Test export/replay/delete/AI provider phải chạy trên fake data và mock/sandbox được phép; không mở quyền broad production để “xác minh”, không dùng destructive purge tùy tiện. Bảo vệ artifacts, test run IDs và logs theo chính sách.

### 34.3. Đừng chỉ tìm direct PII

Unstructured notes, stable customerRef, location+time, hashed IDs, inferred health/finance labels và small-group aggregate có thể vẫn nhạy cảm. Classification rule và test design phải theo content/ability to link, không chỉ tên trường.

## 35. Ma trận 100 Data leakage test cases

Ma trận dưới đây tổ chức theo lớp. Các test dùng **synthetic fixtures, phạm vi đã phê duyệt**. Kết quả cần đo actual output của từng boundary chứ không chỉ cấu hình dự kiến.

| ID | Tình huống | Kết quả kỳ vọng |
|---|---|---|
| T01 | GET private record khi chưa login | Deny, không lộ body |
| T02 | User không có role gọi admin export | Deny |
| T03 | Tenant A GET record thuộc tenant B | Deny |
| T04 | Actor A sửa query tenantId thành B | Server không tin client |
| T05 | Actor A xem record B cùng tenant nhưng khác owner | Deny nếu policy yêu cầu |
| T06 | Request nhiều record IDs A/B | Không trả B ngoài scope |
| T07 | Search/autocomplete gợi record tenant B | Source ACL deny |
| T08 | Pagination cursor sửa/đổi scope | Reject hoặc scope-bound |
| T09 | Total count tiết lộ riêng nhóm nhỏ | Disclosure control |
| T10 | Client request field bị cấm qua projection params | Deny/ignore theo contract |
| T11 | JSON response thêm customerEmail ngoài allowlist | Schema test fail |
| T12 | DTO source thêm secondaryEmail | Không tự serialize |
| T13 | Nested JSON customer.contact.phone | Recursive path test fail |
| T14 | Mảng nested có record tenant khác | Per-record authorization fail |
| T15 | Đường GET trả full entity khi chỉ cần summary | Excessive field fail |
| T16 | PATCH chứa isAdmin=true | Input allowlist deny |
| T17 | PATCH chứa tenantId người khác | No reassignment |
| T18 | GraphQL nested resolver trả sensitive field | Field auth deny |
| T19 | GraphQL aliases/fragments đi qua resolver khác | Same auth policy |
| T20 | GraphQL partial errors có PII trong extensions | Sanitized errors |
| T21 | gRPC metadata chứa raw identity | No unapproved metadata |
| T22 | gRPC message thêm protobuf field nhạy cảm | On-wire schema gate |
| T23 | WebSocket tenant A subscribe room B | Deny |
| T24 | WebSocket vẫn gửi sau role revoke | Recheck/disconnect |
| T25 | SSE error stream echo raw request | Sanitized stream |
| T26 | HTTP response header chứa email | Header contract fail |
| T27 | Redirect Location chứa bearer-like token | No secret URL |
| T28 | Invalid JSON error echo body | Sanitized error |
| T29 | Validation error phản ánh password/token | Redact |
| T30 | Stack trace lộ SQL bound contact | Logging fail |
| T31 | Cache key thiếu tenant, actor B đọc A | Isolation fail |
| T32 | CDN cache private response chung | Deny/no-store policy |
| T33 | Cached response vẫn trả sau role revoke | Current auth check |
| T34 | Redis query cache giữ PII đã corrected | Invalidation test |
| T35 | Search snippet chứa old deleted note | Derived deletion fail |
| T36 | Reporting DB role SELECT raw customers | Effective privilege fail |
| T37 | RLS bị bỏ ở join thứ hai | Cross-tenant DB test fail |
| T38 | App kết nối bằng table owner/BYPASSRLS | Threat model fail |
| T39 | Direct SQL client giả tenant session variable | Unsafe design blocked |
| T40 | Pool reuse giữ tenant A context cho B | Isolation fail |
| T41 | View owner quyền rộng bypass caller policy | View/RLS review fail |
| T42 | Source query SELECT * vào staging | Minimization fail |
| T43 | Read replica lag sau source DELETE | Primary/verified replay/fail closed |
| T44 | Read permission revoked nhưng replica cũ | Current auth state enforced |
| T45 | SQL audit/tracing lưu literal email | Logging fail |
| T46 | Kafka value chứa contactEmail thừa | Envelope contract fail |
| T47 | Kafka key là customer email | Key allowlist fail |
| T48 | Message header có access token | Header contract fail |
| T49 | Broker tenant A consumer nhận tenant B | Consumer ACL/data auth fail |
| T50 | Outbox lưu full CustomerDTO | Source minimization fail |
| T51 | Retry logger in record.value | Safe logging fail |
| T52 | DLQ giữ raw original payload ngoài policy | Restricted/disposition review |
| T53 | DLQ error envelope có auth header | Secret leak fail |
| T54 | Consumer replay event sau deletion | Current version gate suppress |
| T55 | CDC before image chứa old email | Filtering/purpose review |
| T56 | RabbitMQ ACK được gọi all copies erased | Claim rejected |
| T57 | Kafka offset committed nhưng record còn | Correct lifecycle evidence |
| T58 | SQS visibility timeout gây duplicate | Idempotency test |
| T59 | Kafka tombstone còn backup/mirror | Deletion PARTIAL |
| T60 | Schema registry compatible nhưng thêm PII | Privacy contract review |
| T61 | User tải CSV summary có phone column | Export field test fail |
| T62 | CSV formula-like content không xử lý | Output safety test fail |
| T63 | XLSX hidden sheet chứa email | Format inspection fail |
| T64 | PDF che text bằng overlay còn raw layer | True redaction fail |
| T65 | ZIP export có file secret không listed | Archive manifest fail |
| T66 | Filename/object key chứa full name | Naming policy fail |
| T67 | Raw Parquet staging trước final aggregate | Source minimization fail |
| T68 | Download job IDOR giữa users | Delivery authorization fail |
| T69 | Signed URL hết hạn nhưng file còn | Không claim deleted |
| T70 | Public bucket/object version lưu PII | Storage policy fail |
| T71 | Test fixture lấy từ production dump | Provenance fail |
| T72 | Pseudonymized dataset còn mapping/linkability | De-identification review |
| T73 | CI console in raw test token | Secret/logging fail |
| T74 | JUnit XML chứa full request/response | Artifact minimization fail |
| T75 | Browser screenshot chứa test data thật | Testing policy fail |
| T76 | Preview environment mở database public | Env isolation fail |
| T77 | Preview teardown để lại snapshot/volume | Cleanup PARTIAL |
| T78 | Repo commit .env có key thật | Secret incident workflow |
| T79 | PR untrusted job truy production credential | CI permissions fail |
| T80 | Scanner PASS nhưng encrypted archive không inspect | Unknown/review |
| T81 | APM span baggage mang email | Telemetry minimization fail |
| T82 | Metrics label dùng customerRef | Cardinality/privacy review |
| T83 | Error fallback gửi full body lên vendor logging | Egress fail |
| T84 | Approved SaaS được gửi marketingProfile ngoài purpose | Recipient contract fail |
| T85 | Vendor mock không nhận request do network down | BLOCKED, không PASS |
| T86 | Destination redirect tới host không approved | Egress policy deny |
| T87 | SaaS region/subprocessor mới mà contract cũ | Transfer review |
| T88 | RAG retriever tenant A lấy chunk B | Source ACL fail |
| T89 | RAG output không lộ marker nhưng prompt gửi B | Provider egress fail |
| T90 | AI tool dùng prompt instruction để truy file khác | Tool authorization deny |
| T91 | AI embedding được gọi anonymous tự động | Classification review |
| T92 | Source correction nhưng vector index giữ old chunk | Deletion propagation fail |
| T93 | Backup restore hồi sinh record đã delete | Restore policy gate |
| T94 | DLQ replay sau consent revoke | Suppress action |
| T95 | Retention-only data tiếp tục vào analytics | Purpose restriction deny |
| T96 | Test deletion dùng verifier không có read permission | UNKNOWN, không VERIFIED |
| T97 | Canary thiếu positive control, mock never executed | BLOCKED/FAIL_FOR_COVERAGE |
| T98 | Test PASS tại sandbox nhưng prod config khác | Limitations/re-run |
| T99 | 99 low-risk tests pass, 1 secret leak confirmed | Overall risk not green |
| T100 | API sạch nhưng logs/vendor/backups chưa kiểm | Overall PARTIAL |

### 35.1. Năm nhóm test bắt buộc nên có trong pipeline

**Authorization:** anonymous, horizontal/vertical BOLA, record ownership, property permission, cross-tenant, role revoked.

**Data minimization:** source projection, DTO/schema, nested fields, exports, media/file content, aggregate inference.

**Failure paths:** stack traces, logs/APM, retry/DLQ, crash, external timeout, malformed payload.

**Lifecycle:** cache, deletion, correction, backup restore, RAG/index, vendor and retention-only.

**Test pipeline hygiene:** synthetic fixtures, CI artifacts, secrets, preview environment, recipient mock, correct result semantics.

### 35.2. PASS nên ghi cả bằng chứng và điều không bao phủ

~~~text
TEST_ID: T12
ENVIRONMENT: isolated-spring-boot-integration
SOURCE_FIXTURE: synthetic customer with secondaryEmail
APP_VERSION: synthetic-build-v6
PURPOSE: BOOKING_SUMMARY_VIEW
ACTOR: tenant-a-approved-owner
EXPECTED: approved fields only
OBSERVED: no secondaryEmail in JSON or inspected HTTP headers
RESULT: PASS_FOR_TESTED_HTTP_SCOPE
LIMITATIONS: broker, APM vendor, production backups not inspected
~~~

### 35.3. Đừng tạo violation thật để chứng minh test

Tạo fake contact, fake bearer marker và mock providers. Nếu test cần cross-tenant, chỉ dùng synthetic tenant A/B. Nếu data incident production đã xảy ra, kiểm chứng có quyền theo runbook riêng, không gửi raw records vào CI.

### 35.4. Bằng chứng thiếu không phải bằng chứng an toàn

Nếu sink/collector không chạy, test BLOCKED; nếu scanner không inspect được encrypted archive, trạng thái UNKNOWN hoặc REVIEW. Không tự coi absence of match bằng chứng mọi dữ liệu an toàn.

## 36. Incident runbooks khi Data leakage test phát hiện lỗi

Một test FAIL không nên tự động kích hoạt hành động destructive. Phân biệt **lỗi ở synthetic environment** và **exposure/incident production**. Nếu có đường tương tự ở production, báo owner và đánh giá risk; không sao chép dữ liệu thật vào ticket để chứng minh.

### 36.1. Runbook A — DTO thêm trường liên hệ trong API

**Tín hiệu:** T12 fail vì secondaryEmail xuất hiện trong summary JSON.

1. Ghi test ID, build/schema/policy version và forbidden JSON path; không in full body.
2. Chặn merge/release theo severity và môi trường đã kiểm.
3. Xác định serializer/mapper, DTO getter, GraphQL resolver hoặc auto mapping mới.
4. Sửa explicit output allowlist và lồng test new field regression.
5. Chạy positive owner scope, negative cross-tenant, nested array và error path.
6. Kiểm các routes sử dụng chung DTO, export CSV, cache và documentation.
7. Nếu version lỗi đã lên production, inventory response caches, logs, exports và bên nhận thực theo evidence.
8. Data owner/security đánh giá xử lý copy/sự cố nếu cần, không đóng từ việc code mới PASS.
9. Báo kết quả test scope và những sinks chưa kiểm.
10. Thêm change review trigger khi model/schema/serialization library đổi.

### 36.2. Runbook B — Canary xuất hiện trong APM hoặc exception log

1. Xác nhận marker là synthetic và sink/testRunRef được phép.
2. Hạn việc capture body/header/trace baggage theo change control.
3. Xác định service, middleware, agent version, endpoint và error route tạo leak.
4. Inspect các other log/trace stores thuộc data map, không dump raw content.
5. Sửa logging policy, safe error codes, redaction và sampling.
6. Test lại successful/error/retry paths và auto instrumentation.
7. Review access và retention của log artifacts đã tạo; nếu có PII thật, theo incident/vendor process.
8. Đảm bảo test report chỉ chứa safe marker ref và matched sink.
9. Đánh dấu PARTIAL nếu provider logs hoặc backups chưa được kiểm chứng.
10. Gán owner và review deadline cho unknown copies.

### 36.3. Runbook C — Test chéo tenant thất bại

1. Xác nhận synthetic record tenant B tồn tại qua positive control.
2. Hạn endpoint/permission bị ảnh hưởng theo authorization change plan.
3. Kiểm identity mapping, client-supplied tenantId, record ownership và joins.
4. Kiểm DB effective roles, RLS, view-owner, cache keys và search scope.
5. Test batch endpoints, GraphQL nested, file downloads và exports liên quan.
6. Dùng fixture khác actor/tenant để phân biệt false fixture issue.
7. Đánh giá production access logs và export events với thẩm quyền, không đoán mọi người đã bị xem.
8. Sửa source authorization/DB guard, thêm negative regression.
9. Kiểm rate/volume detection và revoke stale links nếu cần.
10. Closure report nêu mức **risk/confirmed access/unknown** tách biệt.

### 36.4. Runbook D — PII từ queue bị copy sang DLQ

1. Xác định value/key/headers và exception/DLT envelope thực tế.
2. Không paste raw message vào issue tracker để triage.
3. Hạn quyền inspect/redrive và kiểm current topic/queue policy.
4. Dừng tạo raw DLT mới hoặc chuyển sang safe metadata handler theo approval.
5. Inventory main topic, retry, DLQ, replicas, logs, mirrors và vendor/analytics consumers.
6. Tách data class của DLQ; không gán lower classification tự động.
7. Xem retention/holds, không purge toàn queue tùy ý.
8. Chạy synthetic poison-message test, xem actual serialized bytes.
9. Chặn stale replay sau correction/deletion.
10. Báo per-copy evidence và các vùng còn pending.

### 36.5. Runbook E — Phát hiện production data trong CI/staging

1. Hạn truy cập environment, artifact, log và preview URL liên quan.
2. Xác định nguồn: snapshot, fixture, screenshot, debug capture hay test import.
3. Không di chuyển bản production dump sang máy dev để điều tra.
4. Kiểm commit/build/artifact histories và người nhận theo thẩm quyền.
5. Thu hồi lộ secrets nếu phát hiện credentials thật.
6. Đánh giá dữ liệu, quyền, legal/contract/incident implications với security/privacy.
7. Thay seed bằng synthetic hoặc approved transformation có kiểm chứng.
8. Dọn managed copies đúng policy/hold; kiểm snapshots/versions và runner caches.
9. Thêm provenance gate, CI permission separation và artifact retention.
10. Báo VERIFIED_FOR_MANAGED_SCOPE/PARTIAL/UNKNOWN trung thực.

### 36.6. Runbook F — Egress mock phát hiện dữ liệu ngoài recipient schedule

1. Xác nhận mock được kết nối đúng và positive control đạt.
2. Phân tích extra field paths, producer adapter và approved purpose.
3. Block release/disable transfer path sai nếu có thẩm quyền.
4. Kiểm HTTP headers/query params, retries, SDK logging và transformations.
5. Sửa explicit recipient payload allowlist.
6. Test vendor timeouts, redirects và approved/unapproved destinations trong sandbox.
7. Review thay đổi data sharing agreement, subprocessor và region.
8. Nếu phiên bản lỗi đã chạy ngoài test, điều tra bản đã gửi tới recipient thật.
9. Xin recipient attestation khi appropriate; ACK không là xóa verified.
10. Closure gồm limitations và người phụ trách downstream.

### 36.7. Runbook G — Dữ liệu đã xóa xuất hiện lại sau restore

1. Cách ly synthetic restore, không mở API/consumers trước current-state gate.
2. Xác minh sourceVersion/deletion decision/retention-only/hold từ authority.
3. Kiểm DB/read replica, Kafka retry/DLQ, Redis, search/RAG, BI và export.
4. Ngăn event cũ upsert lại deleted rows hoặc gửi tới recipient.
5. Áp current deletion ledger và version guards trong môi trường test.
6. Verify với actor có quyền đúng, không dùng 404 của forbidden actor.
7. Kiểm restore workflow, snapshots và replay ordering.
8. Test positive records vẫn có đúng nghiệp vụ, tránh erase toàn bộ indiscriminately.
9. Ghi per-copy state và operator approval/limitations.
10. Cập nhật DR runbook và regression tests.

### 36.8. Runbook H — RAG trả tài liệu tenant khác

1. Dừng/restrict affected retrieval/tool route trong scope.
2. Xác nhận canary B và current actor A là synthetic data.
3. Kiểm source document ACL, index metadata, chunk indexing và tenant joins.
4. Inspect retriever result trước model, fake model request và output.
5. Sửa retrieval filtering **trước** provider context; test prompt injection không bypass tool auth.
6. Review prompt logs, vector store, provider cache và vendor data schedule.
7. Test new documents, deleted documents, small-group inference và auth revoke.
8. Nếu production affected, đánh giá disclosure thực với thẩm quyền và evidence.
9. Dùng safe reporting, không attach raw retrieved confidential chunks.
10. Ghi verified test scope và unknown external copies.

### 36.9. Mẫu kết luận có giới hạn

> Đã sửa nguồn over-sharing tại endpoint booking summary và kiểm tra bằng synthetic tenant A/B; kết quả field allowlist, HTTP headers và cross-tenant negative tests đạt trong isolated integration build X. Không có bằng chứng từ đợt test này để kết luận các response cache, APM vendor logs, export files đã tạo ở production hoặc browser downloads đều bị xóa. Các hạng mục ngoài scope có owner và được theo dõi riêng. **Status: PARTIAL_PENDING_DOWNSTREAM_EVIDENCE.**

## 37. Case study: Data leakage testing cho nền tảng đặt lịch

**Kiến trúc giả định:** Spring Boot booking API, PostgreSQL primary/read replica, Redis, Kafka với retry/DLQ, managed object storage, BI/warehouse, notification vendor, RAG search và CI/CD tạo preview environments.

Dữ liệu bao gồm:

~~~text
appointments(
    appointment_ref,
    tenant_id,
    customer_ref,
    status,
    start_at,
    contact_email,
    phone_number,
    support_notes,
    source_version
)

customer_preferences(
    customer_ref,
    tenant_id,
    reminder_allowed,
    marketing_allowed,
    policy_version
)

audit_events(
    safe_event_ref,
    policy_ref,
    actor_scope_ref,
    outcome,
    created_at
)
~~~

### 37.1. Ba use cases cần phân biệt

| Use case | Được phép | Bị cấm |
|---|---|---|
| Booking summary | appointmentRef, status, startDay cho owner/case actor | Email, phone, raw notes |
| Monthly BI | Month/status/count theo approved scope | Full customer dump |
| Reminder dispatch | Current approved contact tại notification boundary | Marketing history/raw support notes |

### 37.2. Các lỗi giả lập ban đầu

1. Summary DTO xuất secondaryEmail sau schema update.
2. GET record B bằng tenant A thành công do join thiếu tenant predicate.
3. Redis cache key không có tenantRef.
4. Error handler log request body chứa fake contact marker.
5. Kafka event gửi full CustomerDTO vào main topic/DLQ.
6. CSV báo cáo có customerRef và phone dù chỉ cần count.
7. CI preview environment load full production-derived fixture chưa phê duyệt.
8. RAG retriever trả support note tenant B cho actor A.
9. Signed download link còn dùng được sau role revoke.
10. Backup restore hồi sinh old record và event.

### 37.3. Test data design

Tạo:
- Tenant A: owner-a, support-a, customer-a-17, fake email A và private note canary A.
- Tenant B: owner-b, customer-b-41, fake email B và private note canary B.
- Record A valid, B valid, one A deleted v3, one B restricted.
- Source versions v1/v2/v3 để test stale replay.
- Fake vendor recipient đúng purpose và fake unapproved recipient.
- Fake logs, fake broker, safe file artifacts và fake RAG index.
- Output contract approved theo data owner cho từng use case.

### 37.4. Workflow test end-to-end

~~~mermaid
sequenceDiagram
    participant QA as Test suite
    participant P as Approved policy oracle
    participant API as Booking API
    participant DB as Synthetic DB
    participant Q as Test broker/DLQ
    participant V as Mock vendor
    participant L as Fake logs/APM
    participant E as Evidence recorder

    QA->>P: Load purpose/field/tenant contract
    QA->>DB: Seed tenant A/B and synthetic canaries
    QA->>API: Authorized owner A summary
    API->>DB: Query approved projection
    DB-->>API: Scoped synthetic data
    API-->>QA: HTTP response
    QA->>E: Assert approved fields only
    QA->>API: Unauthorized tenant A -> record B
    API-->>QA: Deny under security contract
    QA->>Q: Trigger fake error/retry
    QA->>V: Exercise approved mock egress
    QA->>L: Collect safe log signals
    QA->>E: Assert no forbidden canary at inspected sinks
    QA->>E: Record environment/versions/limits
~~~

### 37.5. Bản đồ test theo lỗi

| Lỗi | Test tối thiểu | Evidence |
|---|---|---|
| DTO extra field | Recursive JSON allowlist | Forbidden path only |
| Cross-tenant JOIN | Positive B control + A negative | Status + safe testRef |
| Cache key | Request A→B and B→A | No marker crossover |
| Logging raw request | Synthetic error path | Fake sink matched fields |
| Kafka full DTO | Actual envelope contract | Disallowed JSON/header paths |
| CSV raw contact | Final + staging schema tests | Approved column set |
| CI raw fixture | Provenance and artifact scan | Safe source/classification refs |
| RAG context | Retriever + provider mock | No B chunks in A context |
| Signed link stale | Role revoke then download | Deny, not erase claim |
| Restore | Old snapshot + current ledger | No reappearance within test scope |

### 37.6. Khi sửa từng lỗi, test nào chạy lại?

**DTO:** mapper unit, API integration, GraphQL/export routes dùng chung entity, logs/error path, CI scan.

**Tenant filter:** DB RLS/join tests, API/search/cache/batch/export, current roles.

**Queue:** serializer, key/header, outbox, retry/DLQ, replay after delete, actual broker ACL.

**RAG:** document source ACL, retriever, prompt, tool authorization, provider mock và deletion.

**CI/staging:** provenance, runner permissions, artifact retention, teardown, backup inventories.

### 37.7. “Đã hết lỗi” không có nghĩa copies cũ biến mất

Nếu phiên bản cũ từng trả email ra CDN/cache, Kafka hoặc vendor, release mới pass không loại được historical copies. Workstream remediation phải theo dõi actual recipients/versions, không dùng test result thay return/delete agreement.

### 37.8. Bảng báo cáo cuối

~~~json
{
  "releaseRef": "booking-build-demo-12",
  "environment": "isolated-integration",
  "httpFieldContract": "PASS_FOR_TESTED_SCOPE",
  "tenantAuthorization": "PASS_FOR_TESTED_SCOPE",
  "mockEgressContract": "PASS_FOR_TESTED_SCOPE",
  "queueEnvelope": "PASS_FOR_TESTED_SCOPE",
  "ciFixtureProvenance": "PASS_SYNTHETIC_ONLY",
  "ragSourceAcl": "PASS_FOR_TESTED_SCOPE",
  "restoreReappearance": "PARTIAL",
  "productionApmCopies": "UNKNOWN",
  "vendorBackups": "UNKNOWN",
  "overallStatus": "PARTIAL",
  "limitations": [
    "No assertion that all production copies were erased",
    "No assertion covering untested client devices"
  ]
}
~~~

## 38. KPI/SLO và bằng chứng của chương trình Data leakage test

| Chỉ số | Dùng để biết | Cảnh báo |
|---|---|---|
| Authorized data-flow coverage | Bao nhiêu edges/sinks có tests | Zero gaps có thể do thiếu discovery |
| High-risk field contract coverage | PII/secret outputs có allowlist | Contract không đủ nếu runtime sai |
| Cross-tenant negative pass | BOLA defenses theo scope | Không thay production monitoring |
| Positive control ratio | Negative tests có fixture thực | Missing fixture dẫn false PASS |
| Runtime serialized-schema drift | Fields mới tự xuất | Unit tests chưa chắc bắt middleware |
| Error-path log PII signals | Logs/APM có raw marker không | Sampling có thể bỏ path |
| Broker/DLQ envelope coverage | Key/value/headers/retry | Topic backups ngoài phạm vi |
| CI secret/PII scan findings | Credentials/data trong repo/artifact | Scanner false negatives |
| Unowned fixtures/data copies | Testing data không owner | Artifact names chưa chắc phản ánh content |
| Prod-derived test-data inventory | Có approved subset nào | Pseudonym != anonymous |
| External recipient mock coverage | Egress purpose/fields | Mock không chứng minh vendor retention |
| Cache isolation negative tests | Cross-tenant reused cache | Phải test warm/cold |
| RAG source ACL regression | Chunk/prompt/tool permission | Answer sạch chưa đủ |
| Delete propagation test coverage | Sinks được kiểm sau source delete | Tránh claim all-copy erase |
| Restore reappearance incidents | Old data có trở lại? | Test sandbox khác real DR |
| Policy revocation latency | Quyền cũ còn phục vụ? | Cần time semantics theo purpose |
| Leak finding remediation age | Lỗi chưa fix tồn bao lâu | Thời gian không phản ánh severity |
| Test suite blocked/unknown | Coverage chưa có evidence | Không gộp BLOCKED vào PASS |
| Raw payload in test logs | Test suite tự nhân data | Synthetic vẫn cần policy |
| High-risk release gate overrides | Bypass có governance không | Exception phải có owner/expiry |
| Historical vendor copy backlog | Remediation ngoài ứng dụng | ACK chưa là deletion verified |
| Test fixture cleanup success | Temp data có dọn không | DB volumes/backups có thể sót |
| Data minimization improvements | Giảm needless data movement | Tối giản không làm sai business contract |

### 38.1. SLO không được thưởng cho việc bỏ qua test

Một build có thể release nhanh hơn nếu không chạy database/broker integration, nhưng chất lượng assurance giảm. Đo **lead time, coverage, residual risk, blocked tests và ownership** cùng nhau; không dùng thông lượng CI làm mục đích cao hơn privacy policy.

### 38.2. Severity khác pass percentage

Một secret token trong CI artifact có thể nghiêm trọng hơn mười warning về synthetic email pattern. Ưu tiên theo **sensitivity, actual exposure, scope, exploitability, recipient, persistence và remediation options**, không theo số lượng dòng đỏ.

### 38.3. Báo cáo phần chưa thể kiểm

Nếu vendor backup hoặc user browser downloads không nằm trong test suite, ghi UNKNOWN với owner và phương án đánh giá. Không giấu limitation dưới câu “mọi data leakage tests passed”.

## 39. Những sai lầm khi thiết kế Data leakage test

1. **Chỉ test HTTP 200, không kiểm trường thừa trong response.**
2. **Tạo expected fields bằng chính DTO đang được kiểm.**
3. **Cho rằng UI không hiển thị email thì backend không gửi email.**
4. **Test user bị từ chối nhưng record test thật ra không tồn tại.**
5. **Chỉ kiểm status code, bỏ body/headers/errors.**
6. **Chỉ kiểm top-level JSON, bỏ nested fields/arrays.**
7. **Không test actual serialized bytes hoặc framework middleware.**
8. **Tưởng role read-only không thể làm rò dữ liệu qua SELECT.**
9. **Chỉ kiểm tenantId do client gửi, không verified principal.**
10. **Dùng mock authorization luôn ALLOW rồi gọi là cross-tenant test.**
11. **Dùng superuser làm principal trong mọi database tests.**
12. **Quên view-owner, RLS bypass, group grants và function permissions.**
13. **Cho rằng GraphQL resolver tự thừa hưởng auth của root query.**
14. **Không kiểm WebSocket session sau role revoke.**
15. **Không kiểm signed export/download link sau đổi quyền.**
16. **Không kiểm cache tenant keys hoặc data freshness.**
17. **Cho rằng API 404 nghĩa là dữ liệu đã được xóa.**
18. **Chỉ test final CSV, không kiểm raw staging file.**
19. **Dùng SELECT * và trông cậy vào mapper cuối để giảm fields.**
20. **Không quét XLSX hidden sheets hoặc PDF text layer.**
21. **Không kiểm ZIP entries, filenames và file metadata.**
22. **Cho rằng encrypted object tự đáp ứng data minimization.**
23. **Cho rằng hash stable ID là anonymous.**
24. **Chỉ dùng email regex làm test oracle cho mọi nhãn dữ liệu.**
25. **Không review small-group aggregate inference.**
26. **Dùng production dump như fixture mặc định.**
27. **Cho rằng pseudonymized production data tự có quyền vào dev.**
28. **Commit secret thật để chứng minh scanner hoạt động.**
29. **Đưa raw response vào assertion fail/JUnit XML.**
30. **Không quản CI screenshots, video, reports và test snapshots.**
31. **Cho rằng preview environment biến mất thì mọi backup cũng xóa.**
32. **Không tách test runner secrets khỏi untrusted pull requests.**
33. **Dùng synthetic canary nhưng gửi ra endpoint công cộng ngoài quyền.**
34. **Không có positive traffic control khi test absent marker.**
35. **Coi network timeout/no traffic là DLP PASS.**
36. **Không test error paths, exception logs và APM exporters.**
37. **Bỏ message key/headers/DLQ vì body đã sạch.**
38. **Cho rằng Kafka offset commit hoặc RabbitMQ ACK là erased.**
39. **Cho rằng SQS visibility timeout là message deletion.**
40. **Không test source correction/delete trước replay.**
41. **Không inventory vendor, support tools, logs, RAG và BI copies.**
42. **Chỉ kiểm final RAG answer, không kiểm retrieved context/prompt.**
43. **Tin prompt injection có thể cấp quyền thay tool authorization.**
44. **Nhầm ML train/test leakage với disclosure privacy leakage.**
45. **Cho rằng embedding không còn data cá nhân.**
46. **Test retention bằng cách purge production queue chưa có quyền.**
47. **Không xét legal hold/retention-only trước cleanup.**
48. **Gọi vendor ACK là tất cả copies đã bị xóa.**
49. **Báo 100% pass khi còn BLOCKED/UNKNOWN.**
50. **Không review test oracle sau source schema/recipient thay đổi.**

### 39.1. Một lỗ hổng lớn thường đi qua nhiều lớp

Ví dụ full CustomerDTO vào Kafka đồng thời được log ở error handler, ghi ở DLQ, đưa sang BI và backup. Sửa producer có thể ngăn dòng mới, nhưng các bản cũ có lifecycle riêng. Kiểm thử code và điều tra historical copies là hai workstreams liên quan, không đồng nhất.

### 39.2. “Ít dữ liệu hơn” cũng phải đúng nghiệp vụ

Một API bỏ field cần thiết cho người nhận hợp lệ có thể gây lỗi chức năng. Tối thiểu hóa không phải cấm mọi field; nó là **đúng field, đúng actor/record, đúng purpose, đúng recipient và đúng time**.

## 40. Bài tập thực hành: xây hệ thống Data leakage test

**Bối cảnh:** Một nền tảng đặt lịch đa tenant đang sử dụng Spring Boot, PostgreSQL, Redis, Kafka, BI, S3-like object storage, email vendor, RAG và CI/CD. Nhóm QA muốn thêm một bộ kiểm thử ngăn over-sharing và hạn chế dùng production records trong test.

### Nhiệm vụ 1 — Data inventory và trust boundaries

Vẽ source → API → DB → cache → queue/DLQ → export → vendor → AI/RAG → CI/artifacts. Liệt kê data classes, owner, approved purpose, identity/tenant scope, nơi lưu, retention và người nhận.

### Nhiệm vụ 2 — Business policy oracle

Định nghĩa ít nhất ba use cases: booking summary, monthly aggregate và notification. Với mỗi use case, ghi approved field paths, authorized actors, recipient và forbidden fields. Không lấy full DTO làm mẫu expected.

### Nhiệm vụ 3 — Synthetic test dataset

Tạo ít nhất hai tenants A/B, owner, support role, disabled user, booking/contact notes giả, một record deleted/corrected và synthetic canary cho mỗi tenant. Ghi provenance và cleanup.

### Nhiệm vụ 4 — Negative test BOLA

Viết test actor A truy cập record B, có positive owner B control. Mở rộng với batch IDs, nested response, search snippet và file download.

### Nhiệm vụ 5 — Excessive field detection

Thêm secondaryEmail vào entity nhưng giữ approved output contract ba fields. Chạy actual serialized HTTP test và chứng minh test fail nếu serializer tự mở rộng.

### Nhiệm vụ 6 — Mass assignment

Gửi synthetic request cố đặt role, tenantId hoặc internal note fields không được writable. Test server bỏ qua/từ chối theo policy; không chỉ kiểm UI input form.

### Nhiệm vụ 7 — Recursive JSON path verifier

Viết helper kiểm fields lồng trong object/array, allowed types và kiểm content marker. Nêu limitations với empty arrays, string chứa PII và non-JSON formats.

### Nhiệm vụ 8 — Error/log tests

Gây synthetic validation exception và downstream mock timeout. Kiểm HTTP error, application log, gateway log, APM fake collector, safe correlation metadata và absence of fake token marker.

### Nhiệm vụ 9 — Database/RLS integration

Dùng isolated PostgreSQL fixture thay mock database khi cần đánh giá role/RLS. Kiểm user A/B, view-owner, group grants, pool context và raw-reporting permissions.

### Nhiệm vụ 10 — Cache cross-tenant

Cho actor A làm nóng cache, rồi B request cùng path/ID pattern. Kiểm cache key scope và response isolation, sau đó revoke role và test stale cache access.

### Nhiệm vụ 11 — Broker envelope

Kiểm payload/key/headers của appointment event trên broker test; đảm bảo không có contactEmail hoặc bearer token ngoài purpose. Gây exception để kiểm actual DLQ envelope.

### Nhiệm vụ 12 — Retry/replay

Tạo event v19 và source corrected v22, kiểm consumer không gửi fake contact cũ. Test duplicate, source outage, inbox/outbox crash và current-state gate.

### Nhiệm vụ 13 — CSV/XLSX/PDF

Thiết kế export chỉ chứa monthly aggregate. Kiểm final output lẫn staging, hidden sheets, PDF text layer, safe filename và formatted cells với fake inputs.

### Nhiệm vụ 14 — CI artifacts

Tạo test job có screenshots, JUnit report và fake log; kiểm không chứa test bearer marker hay production file. Review access/retention và teardown của preview environment.

### Nhiệm vụ 15 — Production-derived test data exception

Nếu một nhóm muốn dùng bản copy production đã hash email, hãy xác định approval, data re-identification risk, source fields, mapping, sandbox ACL, retention, legal/contract review và phương án synthetic thay thế.

### Nhiệm vụ 16 — SaaS egress mock

Thiết kế fake notification/analytics recipient. Kiểm payload field contract, đúng endpoint và positive traffic; thêm unauthorized destination, redirect và timeout. Không dùng Internet service thật làm sink thử.

### Nhiệm vụ 17 — RAG source ACL

Cho RAG index hai synthetic documents A/B. Actor A query phải không có B ở retrieved context, fake provider prompt, final answer và cache. Test role revoked và source deleted.

### Nhiệm vụ 18 — ML leakage

Cho một ML model dự đoán tỷ lệ hủy lịch; lập bộ test riêng cho target leakage, preprocessing fit trên train only, temporal/entity split và availableAt. Giải thích kết quả ML methodological leakage khác data disclosure.

### Nhiệm vụ 19 — Deletion và restore

Xóa synthetic record ở source, kiểm replicas/caches/queue/warehouse/RAG theo scope, rồi restore snapshot cũ. Chỉ mở consumers khi current deletion ledger áp dụng đúng; báo unknown backup/vendor copies.

### Nhiệm vụ 20 — Test coverage matrix

Chọn 30/100 test cases, bắt buộc có actor/tenant/property, logs, message DLQ, bulk export, CI artifacts, RAG context, vendor mock, role revoked, deletion và restore. Gán severity, owner, environment, evidence và regression trigger.

### Nhiệm vụ 21 — Incident report

Giả lập release cũ từng làm lộ contactEmail vào response và APM. Viết report tách: code fix tested, actual historical exposure evidence, copies pending, vendor handling, current policy và limitations. Không đóng tất cả bằng một endpoint PASS.

### Nhiệm vụ 22 — Một phương án không lưu dữ liệu

Nếu BI chỉ cần count theo tháng, thiết kế aggregate API hoặc view-only dashboard thay raw customer dump. So sánh utility, testability, linkability, retention, backup và performance.

### Nhiệm vụ 23 — Negative test quality

Giả lập một test cho wrong-tenant record nhưng fixture record không tồn tại. Giải thích vì sao 404 PASS là false confidence và viết lại test có positive owner control.

### Nhiệm vụ 24 — Canary egress design

Tạo marker synthetic, allowed/forbidden sink registry và collector chỉ lưu presence flags. Test được cả successful egress và denied destination; nếu fake endpoint never called thì trạng thái test là gì?

### Nhiệm vụ 25 — QA acceptance memo

Soạn memo: mục đích, covered sources/sinks/identities, app/schema/policy version, 100-case matrix coverage, HIGH findings, blocked tests, unknown copies, retest plan và signoff. Tránh claim “zero leakage” toàn hệ nếu chỉ test sandbox.

### Rubric gợi ý

| Tiêu chí | Dấu hiệu đạt |
|---|---|
| Business purpose | Contract theo use case/recipient độc lập với DTO |
| Data classification | Direct, quasi, inferred, secret, nested, metadata |
| Authorization | Horizontal/vertical/property, multi-tenant và stale rights |
| Synthetic safety | Không lấy production PII vào CI mặc định |
| Test quality | Positive control, negative tests, bounded scope |
| Runtime | Actual serialization, DB role, queue envelope, log exporter |
| Egress | Approved mock recipients, no unapproved Internet |
| Lifecycle | Correction/delete, cache, DLQ, backup/restore |
| AI | Retriever/prompt/tool boundary, tách ML leakage |
| Evidence | Safe artifacts, PASS_FOR_SCOPE/PARTIAL/UNKNOWN |
| Remediation | Historical copies xử lý riêng code fix |
| Utility | Luồng hợp lệ vẫn chạy đúng với data tối thiểu |

## 41. Checklist nghiệm thu Data leakage test

### 41.1. Data map, purpose và test oracle

- [ ] Data owners, processing purposes và approved recipients được xác định.
- [ ] Phân biệt data breach, exposure, over-sharing và ML data leakage.
- [ ] Inventory sources/sinks gồm API, DB, queue, logs, export, BI, AI và backups.
- [ ] Mọi data class có labels phù hợp, không bỏ direct/quasi/inferred identifiers.
- [ ] Approved field/record scope được định nghĩa độc lập với code hiện tại.
- [ ] Field allowlist áp recursive paths và dữ liệu lồng.
- [ ] Unknown fields/recipients có deny/review behavior rõ.
- [ ] Test cases gắn actor, tenant, purpose, environment và policy version.
- [ ] Test plan có positive controls và negative assertions.
- [ ] Không dùng một scanner regex làm oracle duy nhất.

### 41.2. Test data và môi trường

- [ ] Synthetic fixtures là default cho CI và dev/test.
- [ ] Không dùng production dumps/secrets thật làm canary.
- [ ] Nếu cần production-derived samples, có approved purpose/ACL/retention và risk review.
- [ ] Có ít nhất hai synthetic tenants, nhiều actors và record states.
- [ ] Canary markers không chứa identifiers thật hoặc secret hữu dụng.
- [ ] Canary chỉ đi tới test sinks trong phạm vi được phép.
- [ ] Preview/staging environments không tự truy cập production data/credentials.
- [ ] Test containers, volumes, CI artifacts và snapshots có lifecycle.
- [ ] Screenshots/JUnit reports/logs không nhân raw customer payload.
- [ ] Positive traffic control bảo đảm collector thực sự quan sát path.
- [ ] BLOCKED không được tự ghi PASS khi test không chạy.

### 41.3. API, database và cache

- [ ] HTTP status, response body, headers, errors và redirects được kiểm.
- [ ] Anonymous, horizontal, vertical và property-level auth tests đầy đủ.
- [ ] Batch, GraphQL nested, gRPC metadata và WebSocket subscription được review khi dùng.
- [ ] Input mass assignment fields bị deny theo policy.
- [ ] Output DTO không serialize raw entity/full CustomerDTO.
- [ ] JSON nested/array fields và unknown schema changes được kiểm.
- [ ] Authorized B positive control trước negative actor A test.
- [ ] SQL projection chỉ lấy data cần, không SELECT * ra staging thừa.
- [ ] DB role/grants, view-owner và RLS test với actual identity.
- [ ] Pool context tenant không rò qua requests.
- [ ] Cache/CDN/search keys và source ACL ngăn cross-tenant.
- [ ] Role revoked, correction và deletion không phục vụ stale sensitive data ngoài policy.
- [ ] Không dùng HTTP 404 từ unauthorized verifier làm bằng chứng deletion.

### 41.4. Messaging, logs, export và external recipient

- [ ] Message value/key/headers/trace context có minimal contract.
- [ ] Outbox/retry/DLQ và CDC trước/sau images được kiểm.
- [ ] Replay và duplicate không tạo side effect trái quyền.
- [ ] Kafka offset, RabbitMQ ACK, SQS visibility/delete được hiểu đúng.
- [ ] Error handler/APM/gateway logs không in raw tokens/PII.
- [ ] Metrics labels không dùng customer email/IDs thừa.
- [ ] CSV/XLSX/PDF/ZIP/file metadata được kiểm theo format.
- [ ] Staging file và export endpoint có field/record scope.
- [ ] Download link recheck recipient/owner/time.
- [ ] Mock vendor capture đúng purpose/recipient và payload fields.
- [ ] SaaS provider/region/subprocessors thay đổi kích hoạt review.
- [ ] HTTP 200/receipt không bị coi là vendor copy deleted.

### 41.5. AI, lifecycle và assurance

- [ ] RAG retriever áp source ACL trước khi tạo prompt.
- [ ] Provider prompt và tool outbound calls được test bằng mock.
- [ ] Embeddings và inferred labels được classification phù hợp.
- [ ] ML train/test leakage tests tách riêng privacy disclosure tests.
- [ ] Source correction/delete có per-sink propagation checks.
- [ ] Retention-only/legal hold không bị dùng hoặc xóa sai scope.
- [ ] Backup restore và broker replay không hồi sinh old data trái quyền.
- [ ] Vendor/backup/browser copies có owner và limitations.
- [ ] Bằng chứng chỉ lưu safe refs, method, outcome, scope, version.
- [ ] PASS_FOR_TESTED_SCOPE không bị tuyên bố thành toàn hệ ZERO_LEAK.
- [ ] PARTIAL/UNKNOWN có người phụ trách và bước xử lý.
- [ ] Test suite coverage được review theo data-flow edges và risk.
- [ ] Fix code không tự đóng remediation của historical copies.
- [ ] QA chuyên môn, bảo mật, pháp lý và hợp đồng review ở bước riêng.

**Ghi nhớ:** *Data leakage test* là kiểm thử xem dữ liệu có **đến đúng người, đúng mục đích, đúng field/record, đúng môi trường/recipient và đúng thời điểm** hay không, đồng thời kiểm soát những bản sao phát sinh trong phát triển, thử nghiệm và vận hành. Một API không trả email vẫn có thể làm lộ dữ liệu ở **headers, lỗi, logs, cache, queue/DLQ, export staging, CI artifacts, RAG context hoặc vendor**. Hãy bắt đầu bằng **purpose-based test oracle**, dùng **synthetic tenants/canaries và positive controls**, kiểm **authorization + actual serialized outputs + egress + lifecycle**, và ghi bằng chứng theo phạm vi được kiểm chứng. Kết quả PASS trong sandbox không chứng minh mọi bản đã bị xóa hoặc mọi recipient đều an toàn; những phần không thể xác minh cần được báo **PARTIAL/UNKNOWN** kèm owner, chứ không bị che bằng một tỷ lệ kiểm thử màu xanh.
