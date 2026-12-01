# Kiểm thử tích hợp adapter với môi trường nhà cung cấp có giới hạn

Trong module DEVOPS_INTERNAL_DEVELOPER_PLATFORM, Internal Developer Platform (IDP) kết nối với source control, CI/CD, cloud provider, Kubernetes, container registry, secret manager, DNS và hệ thống quan sát thông qua các adapter. Adapter chuyển đổi capability nội bộ thành API, event và resource operation của nhà cung cấp. Một adapter có thể chạy đúng trong unit test nhưng vẫn thất bại khi gặp quota, quyền IAM, eventual consistency, giới hạn sandbox hoặc khác biệt giữa môi trường thử nghiệm và production.

Kiểm thử tích hợp adapter với môi trường nhà cung cấp có giới hạn cần tạo đủ bằng chứng về hành vi thực tế trong khi kiểm soát số lượng tài khoản, tài nguyên, request, quyền và chi phí. Sandbox của provider có thể không hỗ trợ mọi API, không có dữ liệu giống production, giới hạn số resource hoặc không gửi webhook ra ngoài. Một số nhà cung cấp không có sandbox riêng; khi đó cần kết hợp contract test, emulator, fake server, tài khoản test được cô lập và một số kiểm tra live có phạm vi hẹp.

Mục tiêu là biết adapter xử lý đúng contract, authentication, mapping, retry, idempotency, trạng thái bất đồng bộ và cleanup trong các điều kiện được phép thử. Kết quả test phải nói rõ phần nào đã được kiểm tra với provider thật, phần nào chạy trên emulator hoặc mock, và giới hạn nào chưa được xác minh.

## Vì sao môi trường provider thường bị giới hạn?

Môi trường thử nghiệm của nhà cung cấp thường được thiết kế để giảm rủi ro và chi phí, không phải để mô phỏng toàn bộ production. Các giới hạn thường gặp:

| Loại giới hạn | Ví dụ | Ảnh hưởng đến kiểm thử |
| --- | --- | --- |
| Account/tenant | Chỉ có một hoặc vài test account | Khó kiểm tra song song nhiều tenant |
| Region/zone | Chỉ bật một region hoặc một zone | Không kiểm tra được mọi topology |
| Product/API coverage | Một số API hoặc feature không có trong sandbox | Không thể kiểm thử end-to-end mọi capability |
| Quota | Giới hạn số VM, database, repository hoặc webhook | Test phải lập lịch và dọn resource |
| Rate limit | Hạn mức request theo phút hoặc ngày | Retry/load test có thể làm cạn quota |
| Permission | Test role không có quyền quản trị hoặc một số action bị cấm | Cần phân biệt lỗi adapter với giới hạn policy |
| Data | Dữ liệu giả lập, ít record hoặc không có edge case | Không đại diện đầy đủ cho dữ liệu production |
| Async behavior | Webhook không phát hoặc trạng thái cập nhật chậm | Cần polling và test event giả lập |
| Network | Callback URL, outbound connection hoặc private endpoint bị hạn chế | Không kiểm tra được toàn bộ đường đi |
| Cost/lifecycle | Resource có phí hoặc tồn tại lâu | Cần TTL, budget và cleanup tự động |
| Environment drift | Sandbox API version khác production | Contract test phải ghi nhận phiên bản |

Không nên xem một test pass trong sandbox là bằng chứng rằng mọi hành vi production đều đúng. Sandbox có thể bỏ qua billing, scale, failover, policy hoặc network path thật. Ngược lại, một lỗi do sandbox thiếu capability cũng không tự động chứng minh adapter sai. Test report cần phân biệt rõ.

## Xác định mục tiêu kiểm thử

Trước khi chọn công cụ, hãy xác định các hành vi quan trọng của adapter:

- Nhận input theo contract nội bộ và validate đúng.
- Ánh xạ capability nội bộ sang API/provider resource chính xác.
- Dùng identity và permission scope được cấp.
- Xử lý response, pagination, error code và version của provider.
- Chịu được timeout, retry, rate limit và duplicate request.
- Theo dõi operation bất đồng bộ đến trạng thái terminal.
- Xác minh webhook/event và không tin payload chưa xác thực.
- Ghi audit/telemetry đủ để truy vết nhưng không lộ secret.
- Không tạo resource trùng khi request được gửi lại.
- Cleanup đúng resource do test tạo và không ảnh hưởng resource khác.
- Báo trạng thái rõ ràng khi provider hoặc sandbox không sẵn sàng.

Mỗi test case nên gắn với một capability và một rủi ro. Ví dụ, adapter provision database cần test create, describe, wait-ready, timeout, duplicate, permission denied và cleanup. Không chỉ kiểm tra HTTP status 200; phải xác minh resource ID, ownership tag, trạng thái cuối và side effect.

## Phân tầng kiểm thử

Không phải mọi thay đổi đều cần gọi provider thật. Dùng nhiều tầng giúp test nhanh ở phần lớn vòng lặp và dành tài nguyên sandbox cho các hành vi cần xác minh thực tế.

| Tầng | Mục tiêu | Môi trường | Chi phí/tốc độ tương đối |
| --- | --- | --- | --- |
| Unit test | Mapping, validation, retry decision, state transition | Local, không gọi network | Rẻ và nhanh |
| Contract/schema test | Request/response/event phù hợp contract đã định | Schema, fixture, provider spec | Rẻ và nhanh |
| Adapter component test | HTTP client, auth injection, serialization, error mapping | Fake server hoặc stub có kiểm soát | Thấp |
| Emulator test | Hành vi API/resource gần provider | Emulator/local container | Trung bình |
| Provider sandbox integration | Xác minh API thật, permission, lifecycle và response | Sandbox hoặc test account | Cao hơn, quota giới hạn |
| Cross-adapter workflow | Xác minh nhiều integration phối hợp | Dedicated integration environment | Cao |
| Production verification | Kiểm tra hẹp sau release bằng hành động an toàn | Production có kiểm soát | Rất cao, chỉ theo policy |

Unit và contract test nên chiếm phần lớn số lượng test. Provider sandbox test tập trung vào những hành vi mà mock/emulator không thể xác minh: authentication thực, API mapping, permission, resource lifecycle và semantics của provider. Production verification chỉ dùng khi được phê duyệt, có blast radius nhỏ và không tạo side effect nguy hiểm.

### Unit test

Kiểm tra logic thuần không phụ thuộc network:

- Chuyển resource profile thành provider request.
- Tạo tên resource hợp lệ.
- Map provider status sang trạng thái IDP.
- Phân loại lỗi retryable và non-retryable.
- Tính backoff và giới hạn retry.
- Kiểm tra idempotency key.
- Xác định resource có thuộc ownership của IDP hay không.
- Tạo policy decision và error code.

Unit test nên dùng clock, random source và HTTP transport được inject để kết quả ổn định. Không để test phụ thuộc thời gian thực hoặc trạng thái ngoài tiến trình.

### Contract test

Contract test kiểm tra adapter tuân thủ interface nội bộ và schema của provider. Ví dụ:

- Field bắt buộc và kiểu dữ liệu.
- Enum status và unknown value.
- Header authentication và content type.
- Pagination cursor và next-page link.
- Error response khi 400, 401, 403, 404, 409, 429 và 5xx.
- API version, deprecated field và optional field.
- Webhook event type và signature metadata.

Contract test không chứng minh provider đang vận hành đúng, nhưng phát hiện sớm adapter sử dụng sai contract hoặc thay đổi schema chưa được cập nhật.

### Adapter component test

Component test chạy adapter thật nhưng thay provider bằng fake HTTP server hoặc stub có hành vi định trước. Có thể kiểm tra:

- Adapter gọi đúng method, path, header và body.
- Secret được truyền qua đúng cơ chế và không xuất hiện trong log.
- Timeout và connection reset được xử lý đúng.
- Response body lỗi hoặc không hợp lệ không làm crash worker.
- Retry không lặp mutation ngoài ý muốn.
- Client đóng response body và quản lý connection đúng.

Fake server nên có kịch bản rõ ràng, không chỉ trả một response 200 cho mọi request. Có thể mô phỏng 429 kèm Retry-After, 503, response chậm, JSON lỗi, cursor hết hạn hoặc duplicate callback.

## Chọn mock, fake, emulator hay provider sandbox

Các cách thay thế provider có mức độ tin cậy khác nhau:

| Cách tiếp cận | Kiểm tra tốt điều gì? | Không chứng minh được điều gì? |
| --- | --- | --- |
| Mock | Nhánh logic và lời gọi dự kiến | HTTP behavior, provider semantics hoặc permission thật |
| Fake server | Request/response, timeout, retry, serialization | Provider API thực sự chấp nhận request |
| Recorded fixture | Mapping theo response đã ghi nhận | Hành vi mới, dynamic state hoặc semantics chưa có trong fixture |
| Emulator | Một phần API/resource behavior cục bộ | Toàn bộ khác biệt, quota và production control plane |
| Provider sandbox | API thật trong phạm vi sandbox | Các tính năng bị giới hạn hoặc production scale |
| Dedicated test account | API, IAM, quota và resource lifecycle gần thực tế | Toàn bộ production data/traffic hoặc mọi region |
| Production safe check | Một số đường đi thực tế với quyền hẹp | Hành vi destructive hoặc tình huống không được phép tạo ra |

Mock phù hợp với logic nhỏ; fake server phù hợp với HTTP behavior; emulator phù hợp khi có độ tương đồng đã biết; sandbox/test account dùng cho xác minh thực tế. Không nên gọi mock test là integration test với provider thật.

### Khi provider không có sandbox

Một số provider chỉ cung cấp API production hoặc test mode cho một phần chức năng. Khi đó:

1. Dùng contract test từ schema/spec và fixture đã được kiểm chứng.
2. Dùng fake server để kiểm tra protocol, timeout, retry và error mapping.
3. Dùng emulator nếu provider hoặc cộng đồng có emulator phù hợp, ghi rõ giới hạn.
4. Tạo dedicated test account/project có quota thấp, dữ liệu giả và policy hẹp nếu provider cho phép.
5. Giới hạn live test vào thao tác an toàn, resource nhỏ, chi phí thấp và cleanup tự động.
6. Đánh dấu capability chưa được live-verified thay vì suy luận rằng test mock đã bao phủ.

Không dùng tài khoản production chung của developer làm test account. Tài khoản test cần owner, ngân sách, quyền riêng, lịch cleanup và audit.

## Lập inventory và capability matrix của sandbox

Trước khi chạy test, ghi lại những gì môi trường provider thực sự hỗ trợ. Capability matrix giúp pipeline quyết định test nào có thể chạy và vì sao một test bị skip.

Ví dụ:

| Capability | Sandbox hỗ trợ? | Cách xác minh | Test thay thế |
| --- | --- | --- | --- |
| Create repository | Có | API create trên test organization | Provider sandbox |
| Configure branch protection | Có giới hạn | Kiểm tra policy được hỗ trợ | Contract + fake response |
| Create managed database | Không | API trả unsupported trong sandbox | Emulator + contract; live test được duyệt |
| Webhook callback | Có, nhưng callback public bị chặn | Poll delivery log | Fake callback receiver |
| Delete resource | Chỉ resource do test tạo | Ownership tag và provider ID | Unit test cho guard |
| Cross-region failover | Không | Feature không bật | Fault model/emulator |

Capability matrix nên có provider name, API version, account/project, region, permission, quota, test data, ngày xác minh và owner. Khi sandbox thay đổi, cập nhật matrix qua một health check hoặc preflight job.

Nếu một capability không được hỗ trợ, test phải được đánh dấu SKIPPED_UNSUPPORTED hoặc trạng thái tương đương kèm lý do. Không biến skip thành pass; cũng không coi skip là lỗi adapter nếu môi trường không có capability đó.

## Chuẩn bị tài khoản và credential kiểm thử

Tài khoản test phải tách biệt với production và có quyền tối thiểu:

- Một account/project/organization dành cho integration test.
- Identity riêng cho từng adapter hoặc test suite.
- Role chỉ cho phép resource type và action cần kiểm tra.
- Secret lưu trong secret manager hoặc CI protected variable.
- Credential ngắn hạn nếu provider hỗ trợ federation hoặc STS.
- Quota/budget và cảnh báo chi phí.
- Audit log và owner chịu trách nhiệm.
- Rotation và revocation khi test runner hoặc credential bị lộ.

Không nhúng access key, refresh token, kubeconfig hoặc private key vào source, fixture, test report hay command line. Không chia sẻ credential giữa test suite không liên quan nếu có thể tạo identity riêng. Nếu test cần kiểm tra permission denied, dùng identity cố ý thiếu quyền trong sandbox, không thay đổi quyền production.

### Preflight trước khi test

Trước khi gọi provider:

1. Kiểm tra provider endpoint và API version.
2. Xác minh account/project/region đúng môi trường test.
3. Kiểm tra identity và audience.
4. Kiểm tra quyền cần thiết bằng read-only probe.
5. Đọc quota hoặc số resource còn lại nếu API hỗ trợ.
6. Xác minh test namespace/prefix/tag.
7. Kiểm tra budget và concurrency limit.
8. Xác nhận cleanup worker hoạt động.
9. Kiểm tra webhook endpoint hoặc polling fallback.
10. Ghi environment fingerprint vào test run.

Nếu preflight thất bại do sandbox unavailable, quota cạn hoặc credential hết hạn, dừng trước khi tạo resource. Báo trạng thái môi trường riêng với test assertion failure.

## Cô lập tài nguyên và dữ liệu kiểm thử

Test tích hợp thường tạo resource thật. Nếu nhiều test cùng dùng một project hoặc organization, chúng có thể xung đột tên, ghi đè cấu hình hoặc xóa nhầm resource.

Mỗi test run nên có:

- Run ID duy nhất.
- Resource name prefix có thể nhận diện.
- Tag/label như managedBy, testRunId, owner và expiresAt.
- Namespace hoặc project scope riêng khi khả thi.
- Idempotency key riêng cho mỗi operation.
- Giới hạn số resource và thời gian tồn tại.
- Record ánh xạ test case đến provider resource ID.

Ví dụ tag:

~~~yaml
metadata:
  labels:
    managedBy: idp-integration-tests
    testRunId: run-20261201-0415
    testCase: database-create-ready
    owner: platform-test
    expiresAt: "2026-12-01T06:15:00Z"
~~~

Không dựa riêng vào tên resource để quyết định cleanup. Trước khi xóa, kiểm tra provider ID nằm trong registry của test run, tag ownership khớp và resource không bị chuyển owner. Cleanup phải từ chối resource không chứng minh được quyền sở hữu.

### Ephemeral resource và TTL

Ưu tiên resource dùng tạm có thời hạn:

- Tạo trước khi test.
- Gắn TTL/expiry tag.
- Lưu provider ID ngay khi tạo thành công.
- Dọn khi test kết thúc dù pass hay fail.
- Chạy sweeper định kỳ để tìm resource hết hạn còn sót.
- Ghi kết quả cleanup và cảnh báo nếu thất bại.

TTL tag chỉ là metadata nếu provider không tự xóa resource theo TTL. Cần cleanup controller thực sự đọc tag và xóa theo policy. Với database hoặc storage có dữ liệu, xác định retention và bảo toàn bằng chứng test trước khi cleanup.

### Tránh xung đột khi chạy song song

Có thể cô lập theo account, project, namespace, resource prefix hoặc lock theo capability. Nếu provider chỉ có một sandbox dùng chung và quota thấp, giới hạn concurrency hoặc serialize các test tạo resource đắt tiền. Không dùng một global lock cho toàn bộ suite nếu chỉ một vài resource type cần khóa.

Test nên cleanup đúng resource do nó tạo. Không xóa toàn bộ resource có tên gần giống hoặc toàn bộ namespace chỉ vì test run thất bại.

## Dữ liệu kiểm thử và fixture

Fixture cần đủ để kiểm tra cả happy path và edge case:

- Resource đã tồn tại.
- Resource chưa sẵn sàng.
- Resource ở trạng thái deleting hoặc failed.
- Response có field optional bị thiếu.
- Unknown enum/status.
- Pagination có nhiều trang và cursor lặp.
- Quota exceeded.
- Permission denied.
- Rate limit kèm Retry-After.
- Timeout sau khi provider đã tạo resource.
- Webhook duplicate, trễ hoặc sai thứ tự.
- Provider trả request ID và error reference.

Không dùng fixture chứa credential thật, dữ liệu khách hàng hoặc private key. Recorded response cần được sanitize và lưu kèm provider/API version, thời điểm ghi, capability và nguồn. Khi contract thay đổi, review fixture thay vì cập nhật hàng loạt để làm test pass.

## Kiểm thử contract và mapping

Adapter thường chuyển mô hình nội bộ sang mô hình provider. Lỗi mapping có thể tạo resource sai kích thước, region, network, permission hoặc lifecycle.

Nên kiểm tra:

- Field bắt buộc, default và optional.
- Enum nội bộ được map sang provider enum.
- Unit conversion và giới hạn numeric.
- Resource naming và normalization.
- Region/zone và availability constraint.
- Tag/label ownership.
- Network/security profile.
- Pagination và sorting.
- API version và deprecated field.
- Response mapping ngược về model IDP.
- Unknown field và unknown status.

Ví dụ: IDP nhận profile standard-postgres với storage 100 GiB và region region-a. Adapter cần map đúng engine version, storage unit, subnet group và encryption setting của provider. Unit test kiểm tra mapping; contract test xác minh schema; sandbox test tạo resource nhỏ rồi đọc lại cấu hình để so sánh.

### Kiểm tra round-trip

Khi tạo resource, không chỉ xác minh response create. Gọi API describe/get sau đó để kiểm tra provider đã lưu cấu hình như mong muốn. Một số provider chấp nhận request nhưng chuẩn hóa giá trị, áp default hoặc áp policy khác. Round-trip giúp phát hiện khác biệt giữa request và actual state.

Không yêu cầu mọi field phải giống byte-for-byte nếu provider có normalization hợp lệ. So sánh semantic fields đã định nghĩa trong contract.

## Kiểm thử authentication và authorization

Adapter cần kiểm tra:

- Credential hợp lệ được chấp nhận.
- Credential hết hạn được xử lý và refresh/exchange đúng.
- Audience hoặc issuer sai bị từ chối.
- Identity không có action cần thiết nhận lỗi 403 hoặc tương đương.
- Resource ngoài scope không thể đọc, sửa hoặc xóa.
- Token không bị gửi sang host khác do redirect.
- Secret không xuất hiện trong log, exception hoặc test artifact.
- Rotation credential không làm adapter dùng mã cũ vô thời hạn.

Không coi HTTP 401 và 403 là cùng một lỗi. 401 thường liên quan authentication; 403 thường cho biết principal đã xác thực nhưng không được phép. Mapping cụ thể phụ thuộc provider contract.

Test permission cần dùng identity có scope riêng. Không sửa role production để tạo tình huống deny. Với multi-tenant adapter, thêm test chéo tenant để bảo đảm service A không thể truy cập resource của service B chỉ bằng cách thay ID trong request.

## Kiểm thử quota, rate limit và concurrency

Sandbox có quota nhỏ nên test cần chủ động kiểm tra hạn mức:

- Đọc quota trước khi tạo resource.
- Không tạo số lượng resource lớn chỉ để test scale.
- Kiểm tra 429 hoặc lỗi quota bằng fake server nếu không thể chủ động cạn quota thật.
- Tôn trọng Retry-After.
- Dùng exponential backoff có jitter.
- Giới hạn số request song song.
- Đảm bảo retry không tạo resource trùng.
- Kiểm tra fairness giữa test suite và tránh một suite chiếm hết quota.
- Ghi request volume và quota usage theo run.

Không cố tình tạo load lớn lên sandbox dùng chung. Load test, stress test và chaos test cần môi trường được cấp riêng và giới hạn rõ. Với provider thật, ưu tiên kiểm thử logic rate-limit bằng fake response, sau đó dùng một số request sandbox có kiểm soát để xác minh header/error contract.

## Kiểm thử timeout, retry và idempotency

Một lỗi phổ biến xảy ra khi request tạo resource đã đến provider nhưng response bị mất. Adapter thấy timeout và retry; provider tạo resource thứ hai nếu không có idempotency hoặc cơ chế tra cứu.

Test cần mô phỏng:

1. Provider nhận request và tạo resource.
2. Response bị timeout hoặc connection reset.
3. Adapter retry cùng idempotency key hoặc tra cứu operation.
4. Provider chỉ có một resource logic.
5. Adapter trả cùng operation/resource reference.

Với provider không hỗ trợ idempotency key, adapter có thể dùng client token nếu API có hỗ trợ, hoặc lưu operation mapping và query theo request tag trước khi retry. Không giả định mọi API create đều idempotent.

Các nhóm lỗi nên được phân loại:

| Lỗi | Hành vi thường phù hợp |
| --- | --- |
| Validation 400 | Không retry; trả lỗi input cụ thể |
| Authentication 401 | Làm mới/exchange credential theo policy, sau đó thử lại có giới hạn |
| Authorization 403 | Không retry liên tục; báo thiếu quyền |
| Not found 404 | Xác minh resource/endpoint; không retry mù |
| Conflict 409 | Query trạng thái hiện tại hoặc xử lý idempotency |
| Rate limit 429 | Tôn trọng Retry-After và backoff |
| Provider 5xx | Retry có giới hạn nếu operation an toàn |
| Timeout/connection reset | Không biết mutation đã xảy ra hay chưa; tra cứu trước khi tạo lại |
| Quota exceeded | Không retry cho đến khi quota được giải phóng hoặc điều chỉnh |

## Kiểm thử operation bất đồng bộ

Provisioning, build và deployment thường không hoàn tất trong một HTTP request. Adapter cần quản lý operation state:

~~~mermaid
stateDiagram-v2
    [*] --> ACCEPTED
    ACCEPTED --> RUNNING
    RUNNING --> WAITING
    WAITING --> RUNNING
    RUNNING --> VERIFYING
    VERIFYING --> SUCCEEDED
    VERIFYING --> FAILED
    RUNNING --> FAILED
    ACCEPTED --> CANCELLED
    RUNNING --> TIMED_OUT
    FAILED --> [*]
    SUCCEEDED --> [*]
    CANCELLED --> [*]
    TIMED_OUT --> [*]
~~~

Test cần xác minh:

- Provider trả operation ID và adapter lưu mapping.
- Polling không vượt rate limit.
- Status chưa biết không làm parser crash.
- Terminal state không bị ghi đè bởi response cũ.
- Timeout không đồng nghĩa provider chưa tạo resource.
- Cancel chỉ được báo thành công khi provider xác nhận hoặc trạng thái đã được kiểm tra.
- Sau khi operation thành công, adapter đọc lại resource để xác minh.
- Khi provider mất kết nối, trạng thái IDP thể hiện UNKNOWN hoặc WAITING phù hợp, không khẳng định thành công.

Nếu provider hỗ trợ webhook, test receiver riêng với signature, duplicate và out-of-order event. Nếu sandbox không gửi callback, dùng fake webhook để kiểm tra consumer và polling thật để xác minh provider state.

## Kiểm thử webhook và event callback

Webhook là input không tin cậy cho đến khi xác thực. Test nên bao gồm:

- Signature đúng và sai.
- Timestamp quá cũ hoặc ngoài replay window.
- Event ID đã nhận.
- Payload thiếu field hoặc sai schema.
- Body bị thay đổi sau khi ký.
- Event đến trước/sau không đúng thứ tự.
- Provider retry khi receiver trả 5xx.
- Receiver lưu durable event rồi mới trả 2xx.
- Consumer lỗi sau khi event đã được lưu.
- Key rotation với giai đoạn chấp nhận key cũ và mới.

Nếu sandbox không hỗ trợ callback public, có thể kiểm tra webhook receiver bằng signed fixture và fake producer. Báo cáo phải ghi rõ receiver logic đã được test nhưng đường callback từ provider thật chưa được xác minh.

## Kiểm thử eventual consistency và trạng thái thực tế

Provider có thể trả success trước khi resource xuất hiện trong list/get API. Một số field cập nhật chậm hơn field khác. Test cần chờ có điều kiện thay vì sleep cố định:

- Poll describe/get theo deadline.
- Dùng backoff có jitter.
- Kiểm tra trạng thái terminal hoặc điều kiện semantic.
- Phân biệt PENDING, PROVISIONING, AVAILABLE, DELETING và FAILED.
- Xử lý list API có độ trễ so với describe API.
- Xác minh resource cuối cùng bằng nguồn có thẩm quyền.
- Không báo READY chỉ dựa vào response create.

Một helper wait-until nên nhận deadline, predicate và retry policy. Khi hết thời gian, test report cần có operation ID, provider request ID, trạng thái cuối và thời gian đã chờ.

## Kiểm thử cleanup và tính an toàn của test

Cleanup cũng là một phần của adapter behavior. Test phải kiểm tra:

- Chỉ xóa resource có provider ID nằm trong test registry.
- Ownership tag/run ID khớp.
- Không xóa resource dùng chung hoặc do người khác tạo.
- Cleanup chạy cả khi assertion thất bại.
- Cleanup có retry và báo lỗi riêng.
- Resource không xóa được được đưa vào sweeper.
- Test không coi cleanup failure là pass.
- Không ghi secret hoặc dữ liệu nhạy cảm vào cleanup log.

Có thể dùng teardown/finally để gọi cleanup, nhưng không chỉ dựa vào process exit. Runner có thể bị terminate hoặc network mất. Sweeper bên ngoài cần tìm resource hết TTL dựa trên tag đã xác minh và xóa theo allowlist. Nếu provider có soft-delete hoặc retention, test cần kiểm tra semantics đó.

## Kiểm thử failure mode mà không gây hại sandbox

Không nên cố tình làm hỏng provider hoặc cạn quota trong môi trường dùng chung. Dùng fake server, fault injection trong adapter transport hoặc emulator để mô phỏng:

- DNS failure và connection refused.
- TLS handshake error.
- Timeout trước và sau khi gửi request.
- Response body malformed hoặc truncated.
- 429, 500, 502, 503 và Retry-After.
- Credential expired giữa workflow.
- Webhook duplicate hoặc out-of-order.
- Provider API chậm hoặc list API stale.
- Broker/queue unavailable.
- Cleanup API lỗi.

Với sandbox thật, chỉ thử failure có phạm vi và tác động được chấp nhận, chẳng hạn dùng identity test không có quyền để kiểm tra 403. Không chủ động xóa resource chung, revoke credential của team khác hoặc tạo request flood.

## Kiểm thử bảo mật và dữ liệu

Integration test phải kiểm tra cả dữ liệu được gửi và dữ liệu được ghi lại:

- Không có secret trong source, fixture, console, trace hoặc report.
- Credential có audience và scope đúng.
- Adapter không theo redirect đến host không được phép khi gửi Authorization header.
- TLS certificate được xác minh.
- Webhook signature và replay protection hoạt động.
- Resource scope không vượt tenant/project.
- Error message không tiết lộ token, endpoint nội bộ hoặc response body nhạy cảm.
- Test data không chứa dữ liệu khách hàng thật.
- Artifact và log có retention phù hợp.
- Test runner chỉ có quyền cần thiết và không chia sẻ credential quá rộng.

Nếu scanner phát hiện secret trong test output, dừng pipeline, revoke/rotate credential nếu có khả năng đã bị lộ và xử lý artifact theo incident procedure. Không chỉ xóa dòng log rồi tiếp tục.

## CI pipeline cho adapter integration

Pipeline nên chia tầng để test nhanh chạy ở mọi pull request và test provider thật chạy theo lịch hoặc khi có thay đổi liên quan.

~~~mermaid
flowchart TD
    A[Pull request] --> B[Lint and unit tests]
    B --> C[Schema and contract tests]
    C --> D[Adapter component tests with fake server]
    D --> E[Security and secret scan]
    E --> F{Provider sandbox required?}
    F -->|No| G[Publish test report]
    F -->|Yes| H[Sandbox preflight and quota check]
    H --> I[Provision isolated test resources]
    I --> J[Run provider integration tests]
    J --> K[Verify actual state]
    K --> L[Cleanup and verify cleanup]
    L --> G
    J -->|Failure| M[Capture sanitized diagnostics]
    M --> L
~~~

Một cấu hình test plan minh họa:

~~~yaml
apiVersion: platform.example/v1
kind: AdapterTestPlan
metadata:
  name: cloud-database-adapter
spec:
  provider:
    name: cloud-test
    environment: sandbox
    apiVersion: v3
  limits:
    maxConcurrentRuns: 2
    maxResourcesPerRun: 3
    maxRequestsPerMinute: 30
    maxRunDuration: 20m
  isolation:
    resourcePrefix: idp-it
    requiredTags:
      managedBy: idp-integration-tests
      testRunId: from-run-context
    ttl: 2h
  suites:
    - unit
    - contract
    - component
    - provider-smoke
  cleanup:
    alwaysRun: true
    verifyDeleted: true
  reporting:
    includeProviderRequestId: true
    redactSecrets: true
~~~

Đây là cấu hình minh họa. Pipeline cần tách PASSED, FAILED, SKIPPED_UNSUPPORTED, BLOCKED_ENVIRONMENT và CLEANUP_FAILED. Không gộp tất cả thành một trạng thái xanh hoặc đỏ duy nhất vì chúng đòi hỏi hành động khác nhau.

### Khi nào chạy provider test?

- Mỗi pull request: unit, contract, fake server, security scan.
- Khi thay adapter mapping hoặc API client: provider smoke test có phạm vi nhỏ.
- Theo lịch: integration suite đầy đủ trong sandbox.
- Trước release lớn: cross-adapter workflow trong dedicated environment.
- Sau khi provider thay API/version hoặc sandbox capability: compatibility verification.

Nếu quota thấp, có thể chạy smoke suite tuần tự và dùng fixture cho các nhánh lỗi hiếm. Pipeline cần lưu environment fingerprint để biết test pass với provider API version và permission set nào.

## Ví dụ end-to-end: cloud database adapter

Giả sử IDP có capability tạo database theo profile. Sandbox chỉ cho phép tối đa ba database test, một region và không hỗ trợ failover. Test plan cần xác minh những gì có thể thực hiện thật và chuyển các trường hợp còn lại sang fake server hoặc contract test.

1. Preflight kiểm tra account sandbox, region, quota, identity và cleanup worker.
2. Test tạo run ID và resource name duy nhất.
3. Adapter nhận yêu cầu tạo database với profile nhỏ, encryption bật và subnet test.
4. Provider trả operation ID; adapter lưu mapping và bắt đầu poll với backoff.
5. Test chờ database đạt AVAILABLE bằng describe API.
6. Adapter đọc lại cấu hình để xác minh engine, storage, encryption và tag.
7. Test gửi lại cùng idempotency key và xác minh không tạo database thứ hai.
8. Test kiểm tra identity read-only không thể xóa database.
9. Cleanup xóa database theo provider ID và ownership tag.
10. Test xác minh resource không còn tồn tại; nếu cleanup thất bại, báo riêng và sweeper tiếp tục xử lý.
11. Test report ghi provider/API version, request ID, quota usage, duration và phần capability bị skip.

~~~mermaid
sequenceDiagram
    participant T as Test Runner
    participant A as IDP Adapter
    participant P as Provider Sandbox
    participant R as Test Resource Registry
    T->>T: Preflight account, quota and identity
    T->>A: Create database with run ID
    A->>P: Create request + idempotency key
    P-->>A: Operation ID
    A-->>T: Accepted
    A->>P: Poll describe with backoff
    P-->>A: AVAILABLE + resource ID
    A->>R: Record owned resource
    A-->>T: Sanitized result
    T->>A: Retry same idempotency key
    A->>P: Resolve existing operation
    P-->>A: Same resource
    T->>A: Cleanup owned resource
    A->>P: Delete resource
    P-->>A: Deleted
    T->>P: Verify resource absent
~~~

Sandbox test xác minh API thật trong region và profile được hỗ trợ. Nó không chứng minh failover hoạt động vì capability đó không có trong sandbox. Failover cần test riêng ở môi trường được cấp hoặc được đánh dấu chưa live-verified.

## Báo cáo kết quả và phân biệt trạng thái

Test report nên cho biết bằng chứng nào đã thu được:

| Trạng thái | Ý nghĩa | Hành động |
| --- | --- | --- |
| PASSED | Assertion đã chạy và đạt | Có thể dùng làm bằng chứng cho phạm vi test |
| FAILED | Assertion chạy và không đạt | Điều tra adapter hoặc provider |
| SKIPPED_UNSUPPORTED | Sandbox không có capability | Ghi giới hạn và dùng tầng test khác |
| BLOCKED_ENVIRONMENT | Credential, quota, endpoint hoặc sandbox không sẵn sàng | Sửa môi trường rồi chạy lại |
| NOT_RUN | Test không được lên lịch hoặc không thuộc suite | Không suy ra kết quả |
| CLEANUP_FAILED | Resource test chưa được dọn thành công | Cảnh báo owner và sweeper |
| FLAKY | Kết quả không ổn định qua các lần chạy | Tìm race, timing hoặc dependency |

Không tính SKIPPED_UNSUPPORTED hoặc BLOCKED_ENVIRONMENT là pass. Dashboard cần hiển thị coverage theo capability và tầng test. Một adapter có 100% unit test pass nhưng không có provider integration test vẫn còn rủi ro chưa được xác minh ở provider boundary.

## Chỉ số chất lượng kiểm thử

Đội platform có thể theo dõi:

| Chỉ số | Ý nghĩa |
| --- | --- |
| Provider contract coverage | Tỷ lệ API/operation quan trọng có contract test |
| Live integration coverage | Tỷ lệ capability đã được kiểm tra với provider thật |
| Sandbox availability | Tỷ lệ lần preflight sandbox thành công |
| Test pass rate by layer | Tỷ lệ pass theo unit, contract, component và provider |
| Unsupported capability count | Số capability không thể thử trong sandbox |
| Environment-blocked rate | Tỷ lệ test bị chặn bởi credential, quota hoặc endpoint |
| Flaky test rate | Tỷ lệ test không ổn định |
| Duplicate resource rate | Số resource trùng do retry/test concurrency |
| Cleanup success rate | Tỷ lệ resource test được dọn đúng |
| Orphan resource count | Số resource test còn tồn tại quá TTL |
| Provider request volume | Request test theo provider và suite |
| Quota consumption | Tỷ lệ quota test sử dụng |
| Mean test duration | Thời gian chạy theo tầng và capability |
| Secret leakage findings | Số lần phát hiện secret trong test output/artifact |

Không tối ưu chỉ theo pass rate. Pass rate cao có thể do suite không chạy provider thật hoặc bỏ qua các test khó. Kết hợp coverage, unsupported count, cleanup và environment-blocked rate để đánh giá độ tin cậy của bằng chứng.

## Các lỗi thiết kế thường gặp

- **Chỉ dùng mock nhưng gọi là provider integration test:** không xác minh API, IAM hoặc resource lifecycle thật.
- **Tin sandbox giống production hoàn toàn:** bỏ qua feature, quota, network và consistency khác biệt.
- **Dùng chung tài khoản developer:** credential và resource test khó kiểm soát.
- **Không preflight quota:** test tạo resource thất bại giữa chừng hoặc làm cạn hạn mức suite khác.
- **Chạy quá nhiều test song song:** gây rate limit và tranh chấp resource.
- **Dùng tên resource cố định:** các run ghi đè hoặc xóa nhầm nhau.
- **Cleanup theo prefix đơn thuần:** có thể xóa resource không thuộc test run.
- **Không cleanup khi test fail:** để lại resource tính phí.
- **Retry mutation không idempotent:** tạo resource trùng.
- **Sleep cố định cho async operation:** test chậm và dễ flaky.
- **Chỉ kiểm tra response create:** không xác minh actual state.
- **Bỏ qua webhook duplicate/out-of-order:** trạng thái operation bị sai.
- **Không test permission boundary:** adapter có thể truy cập chéo tenant.
- **Ghi credential vào test output:** tạo rò rỉ qua CI artifact.
- **Đánh dấu unsupported là pass:** che khuất khoảng trống kiểm thử.
- **Không có owner cho orphan resource:** quota và chi phí tích lũy.

## Lộ trình triển khai

1. **Inventory adapter và provider:** liệt kê capability, API version, account, region, permission và owner.
2. **Xây capability matrix:** đánh dấu sandbox hỗ trợ, giới hạn và test thay thế.
3. **Chuẩn hóa test layers:** unit, contract, component, emulator, sandbox và live smoke.
4. **Tạo dedicated test identity:** quyền tối thiểu, credential ngắn hạn và audit.
5. **Thiết lập resource isolation:** run ID, tag, registry, TTL và sweeper.
6. **Xây fake server/fixture:** mô phỏng timeout, 429, 5xx, duplicate, malformed response và async state.
7. **Tạo provider smoke suite:** tập trung vào API mapping, auth, create/read/delete và round-trip.
8. **Kiểm soát quota/concurrency:** budget, rate limit, schedule và lock theo resource type.
9. **Bổ sung cleanup verification:** luôn chạy cleanup và theo dõi orphan.
10. **Tích hợp CI:** test nhanh trên pull request, provider test theo lịch hoặc thay đổi adapter.
11. **Báo cáo coverage và giới hạn:** phân biệt pass, fail, skip và environment blocked.
12. **Review định kỳ:** cập nhật API version, sandbox capability, permission và fixture.

Nên bắt đầu với một adapter có resource lifecycle rõ và chi phí thấp, ví dụ tạo repository hoặc namespace test. Sau khi có cơ chế identity, tagging, quota và cleanup đáng tin cậy, mở rộng sang cloud database, registry và certificate integration.

## Checklist trước khi chạy provider integration test

1. Test case có mục tiêu, capability và assertion rõ ràng không?
2. Đã xác định tầng test cần chạy và giới hạn của từng tầng chưa?
3. Provider sandbox/test account có đúng project, region và API version không?
4. Capability cần thử có được sandbox hỗ trợ không?
5. Identity test có quyền tối thiểu và credential được bảo vệ không?
6. Quota, budget, rate limit và concurrency đã được kiểm tra chưa?
7. Mỗi run có ID, resource prefix, tag ownership và TTL riêng không?
8. Resource registry lưu provider ID ngay sau khi tạo không?
9. Cleanup có chạy khi pass, fail, timeout và runner bị gián đoạn không?
10. Có sweeper cho orphan resource và quy trình xử lý cleanup failure không?
11. Fixture đã được sanitize và gắn API version/source chưa?
12. Test mapping có round-trip read để xác minh actual state không?
13. Timeout/retry có idempotency và tra cứu trước mutation lặp không?
14. Có test 401/403, 409, 429, 5xx và quota exceeded không?
15. Async operation có deadline, polling backoff và terminal-state handling không?
16. Webhook có signature, replay protection, deduplication và out-of-order test không?
17. Test có kiểm tra tenant isolation, permission boundary và secret leakage không?
18. Report phân biệt PASSED, FAILED, SKIPPED_UNSUPPORTED, BLOCKED_ENVIRONMENT và CLEANUP_FAILED không?
19. Có ghi provider request ID, environment fingerprint, quota usage và test version không?
20. Có owner xử lý orphan, quota exhaustion và sandbox outage không?

## Kết luận

Kiểm thử tích hợp adapter với môi trường nhà cung cấp có giới hạn cần phối hợp nhiều tầng kiểm thử và mô tả trung thực phạm vi bằng chứng. Unit, contract và fake-server test kiểm tra logic, schema, protocol và failure handling với chi phí thấp; emulator giúp thử một phần hành vi; provider sandbox hoặc dedicated test account xác minh API, permission và resource lifecycle thật trong phạm vi được hỗ trợ.

Độ tin cậy phụ thuộc vào preflight, identity riêng, quota control, resource isolation, idempotency, async verification và cleanup. Khi sandbox thiếu capability, ghi rõ phần chưa được xác minh và dùng tầng test phù hợp. Khi mọi test đều có owner, giới hạn tài nguyên, kết quả phân loại rõ và cleanup được kiểm tra, IDP có thể duy trì chất lượng adapter mà không làm cạn sandbox hoặc tạo rủi ro cho môi trường production.
