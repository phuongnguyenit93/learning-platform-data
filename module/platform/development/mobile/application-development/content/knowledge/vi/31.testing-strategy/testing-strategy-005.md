# Thiết kế dữ liệu kiểm thử có thể khởi tạo và dọn dẹp

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích vì sao **test data lifecycle** (khởi tạo, sử dụng, xác minh, dọn dẹp) quyết định độ tin cậy của kiểm thử ứng dụng di động trên Android và iOS.
2. Phân biệt **fixture bất biến, dữ liệu do factory/builder tạo, dữ liệu mô phỏng bằng fake, bản ghi thật trong test backend** và dữ liệu hệ thống dùng chung chỉ đọc.
3. Thiết kế tập dữ liệu **nhỏ, có ý nghĩa nghiệp vụ, lặp lại được**, với ID, thời gian, quan hệ, ownership, quyền truy cập và các trường hợp biên rõ ràng.
4. Dùng **namespace theo test run/worker/test case** để cô lập người dùng, tenant, đơn hàng, tệp đính kèm, notification, outbox và các tài nguyên backend trong kiểm thử song song.
5. Viết các phương thức **seed và teardown idempotent** với cơ chế tracking ownership, reverse-dependency deletion, TTL dự phòng và audit khi dọn dẹp không thành công.
6. Phân biệt **rollback transaction, xóa DB tạm, reset singleton/cache, xóa sandbox theo API** và lý do một cách dọn dẹp không áp dụng được cho mọi tầng kiểm thử.
7. Tạo fixture Android bằng Kotlin/JUnit, Room database in-memory, repository fake, coroutine test scheduler và Android instrumentation phù hợp.
8. Tạo fixture iOS bằng Swift/XCTest, SwiftData hoặc Core Data in-memory, dependency injection và môi trường tạm riêng cho từng ca.
9. Thiết kế **test-only backend seed API** có xác thực, giới hạn môi trường, idempotency key, tài nguyên được gắn nhãn và API cleanup không thể chạm dữ liệu production.
10. Kiểm thử **offline-first**, bao gồm trạng thái cache, outbox đang chờ, xung đột revision, upload tệp, mất mạng, callback đến muộn và trạng thái sau khi đồng bộ.
11. Dùng **thời gian cố định/điều khiển được**, random seed ổn định, timezone/locale rõ ràng; tránh `Thread.sleep` và dữ liệu phụ thuộc ngày hiện tại.
12. Xây ma trận test data cho kiểm thử hợp lệ/không hợp lệ/biên, bảo mật nhiều tài khoản, màn hình thích ứng, quyền thiết bị, migration và recovery khi process chết.
13. Phát hiện dữ liệu kiểm thử **bị sót, trộn với dữ liệu thật, rò thông tin cá nhân, va chạm giữa CI workers hoặc làm nhiễu các lần test tiếp theo**.
14. Đặt tiêu chí nghiệm thu có bằng chứng: **trước test trạng thái biết trước, sau test không còn tài nguyên thuộc namespace, lần chạy lại cùng seed cho kết quả tương đương**.

Bài thuộc chương **Chiến lược kiểm thử** của module **MOBILE_APPLICATION_DEVELOPMENT**: thiết kế, kiểm thử và phát hành ứng dụng trên Android/iOS với SDK gốc, vòng đời, quyền truy cập, lưu trữ ngoại tuyến và tác vụ nền; đồng thời đánh giá cách chọn giải pháp đa nền tảng. Trong các bài kiểm thử, thành công không chỉ là “assertion màu xanh”, mà còn là **môi trường trở về trạng thái kiểm soát được** sau thành công, thất bại, timeout, kill process hoặc chạy song song.

**Quy tắc nền tảng:** *Mỗi test phải sở hữu dữ liệu nó tạo, biết cách dựng lại trạng thái trước khi chạy, và không gây tác dụng phụ không thể dọn lên dữ liệu của test khác.* Nếu một test phụ thuộc ngầm vào bản ghi mà test trước đã để lại, hoặc chỉ pass khi chạy theo một thứ tự nhất định, test đó chưa độc lập.

## 1. Tình huống xuyên suốt: ứng dụng giao nhận có offline cache

Giả sử đội phát triển ứng dụng **FieldOps Mobile** dùng Android (Kotlin, Room, WorkManager) và iOS (SwiftUI, SwiftData/Core Data tùy deployment target). Backend cung cấp REST API để quản lý **phiếu giao nhận**; khi mất mạng, thao tác đổi trạng thái được ghi vào **outbox** trên thiết bị và gửi lại khi có kết nối.

Một ca kiểm thử cần chứng minh: nhân viên được phân công đổi phiếu từ `ASSIGNED` sang `DELIVERED` khi ngoại tuyến; UI cập nhật cục bộ, outbox chứa đúng một operation; khi mạng phục hồi, backend nhận operation idempotent, bản ghi chuyển sang `DELIVERED` và outbox được dọn.

### 1.1. Dữ kiện mẫu của tình huống

| Thành phần | Dữ kiện test độc lập | Điều phải giữ |
| --- | --- | --- |
| Tenant sở hữu | `TENANT-EAST` | Không thấy dữ liệu của tenant khác. |
| Người thực hiện | `DRIVER-A` thuộc TENANT-EAST | Chỉ thao tác phiếu được phân công. |
| Người không có quyền | `DRIVER-B` thuộc `TENANT-WEST` | Không đọc/sửa phiếu TENANT-EAST. |
| Phiếu giao | `JOB-1001`, revision 7, trạng thái `ASSIGNED` | Trạng thái chuẩn do backend xác định. |
| Phiếu biên | `JOB-1002`, trạng thái `CANCELLED` | Không thể giao phiếu đã hủy. |
| Thao tác offline | `OP-DELIVER-1001` | Operation ID ổn định, không duplicate. |
| Đồng hồ giả | `2026-12-10T09:00:00Z` | Kiểm expiry/ordering lặp lại được. |
| Mạng tại bước 1 | `OFFLINE` | Không gửi request thật. |
| Mạng tại bước 2 | `ONLINE` | Server xác minh owner và nhận operation. |

Các ID trong bảng là **dữ liệu minh họa cho một ca chạy đơn lẻ**. Khi nhiều CI workers cùng chạy trên backend chia sẻ, cần gắn prefix theo run để ID/username không va nhau (mục 4). Không tái sử dụng `JOB-1001` cứng trên môi trường test chung.

### 1.2. Quan hệ dữ liệu phải được seed theo thứ tự

~~~mermaid
flowchart TD
    A["Test run / namespace"] --> B["Tenant EAST"]
    A --> C["Tenant WEST"]
    B --> D["User DRIVER-A"]
    C --> E["User DRIVER-B"]
    D --> F["Job JOB-1001 ASSIGNED rev 7"]
    D --> G["Job JOB-1002 CANCELLED"]
    F --> H["Local cache row"]
    F --> I["Offline outbox operation"]
    F --> J["Optional attachment fixture"]
    A --> K["Clock/Network/Test dispatcher"]
~~~

Những thành phần test sở hữu nên có cách thu hồi: các user/tenant/server jobs được backend dọn theo namespace; local DB/outbox/file được app/test harness dọn; fake clock/network được **reset ở test teardown**, không tồn tại tới test tiếp theo.

### 1.3. Tiêu chí PASS của ca mẫu

1. Trước test: account A/B, hai phiếu và revision được seed đúng; **outbox chưa có thao tác**.
2. Khi offline: UI hiện trạng thái đang chờ đồng bộ; DB có đúng một operation `OP-DELIVER-1001`; backend chưa chuyển trạng thái.
3. Khi online: backend nhận operation, xác minh tenant/permission và chuyển phiếu `JOB-1001` tới revision 8 (theo giả định contract), còn `JOB-1002` vẫn `CANCELLED`.
4. Retry cùng operation ID: backend không nhân đôi side effect.
5. Sau teardown: **không còn local database/file, không còn tài nguyên backend thuộc test namespace**; những tài nguyên chung không thuộc test không bị đụng tới.

Đây là ví dụ **xuyên suốt** để minh họa kỹ thuật. Ở bài tập độc lập cuối bài, các ID và kỳ vọng được định nghĩa riêng; không trộn fixture giữa hai tình huống.

## 2. Vì sao dữ liệu kiểm thử có thể tái tạo là một phần của chiến lược chất lượng?

### 2.1. Một test có thể pass nhưng suite vẫn không tin cậy

Các lỗi thường thấy:

- Test A tạo tài khoản test, không xóa; test B vô tình đăng nhập bằng tài khoản đó và pass dù setup của B thiếu.
- Test C xóa toàn bộ bảng `orders` trên backend staging, khiến test D của nhóm khác mất dữ liệu.
- Lần chạy đầu offline outbox chưa có gì; lần chạy lại vẫn giữ operation cũ nên assertion “một thao tác” thành **hai**.
- Dùng ngày hiện tại để seed đơn hạn giao, đến nửa đêm hoặc khi CI đổi múi giờ thì test đổi kết quả.
- Test UI tạo ảnh, permission, notification rồi không reset, khiến lần chạy sau hiển thị dialog/badge khác.
- Retry một ca thất bại nhưng dùng một ID cố định, gặp `409 Conflict` vì fixture của lần trước chưa được dọn.

**Tính lặp lại được** đòi hỏi cả hai phía: biết trạng thái **trước khi chạy** và có phương án thu hồi mọi hiệu ứng **sau khi chạy**.

### 2.2. Những cấp độ dữ liệu khác nhau cần cách quản khác nhau

| Tầng kiểm thử | Dữ liệu chính | Setup phù hợp | Cleanup phù hợp |
| --- | --- | --- | --- |
| Unit thuần | DTO, value objects, state reducer | Factory/builder thuần, fake clock | Không có external effect; reset fake |
| Repository integration | Bảng Room/SQLite, SwiftData/Core Data | DB in-memory hoặc file riêng | Đóng DB/context; hủy file nếu có |
| API integration | User/tenant/records trên test backend | API seed hoặc DB fixture có transaction | Namespace cleanup, TTL và audit |
| UI/instrumentation | User session, local cache, permission, navigation | Launch args, dependency injection, app reset | Logout/reset app container và local fixtures |
| End-to-end với store/thiết bị | Purchases sandbox, push token, camera permission | Tài khoản & môi trường test được phép | Cleanup những gì provider hỗ trợ; reset theo run |
| Load/concurrency | Nhiều account/records | Generator + namespaces per worker | Batch cleanup theo owner, không xóa chung |

**Một câu lệnh `DELETE FROM...` không thể thay toàn bộ teardown:** database transaction không đảo ngược email đã gửi, file đã upload, notification OS đã hiển thị hay external provider charge. Mỗi side effect cần cơ chế dọn hoặc dữ liệu sandbox đủ cách ly.

### 2.3. Bốn phẩm chất bắt buộc

| Phẩm chất | Câu hỏi thực dụng | Cách chứng minh |
| --- | --- | --- |
| **Deterministic** | Cùng input/seed có tạo kết quả dự đoán được không? | Re-run với fake clock/seed ổn định |
| **Isolated** | Một ca có ảnh hưởng ca khác không? | Chạy đảo thứ tự, parallel workers |
| **Recoverable** | Kill giữa seed/test/cleanup có dọn được không? | Idempotent cleanup, TTL janitor |
| **Observable** | Có biết tài nguyên nào bị sót và vì sao không? | Registry, resource tags, logs giảm dữ liệu |

Nên thêm yêu cầu **representative**: dữ liệu phản ánh những quy tắc nghiệp vụ thật (quyền, foreign keys, version, trạng thái), thay vì quá đơn giản đến mức test không phát hiện được lỗi.

## 3. Phân loại dữ liệu kiểm thử và thiết kế các trường hợp biên

### 3.1. Fixture tĩnh, factory, builder và fake khác nhau

| Kỹ thuật | Ví dụ | Điểm mạnh | Rủi ro |
| --- | --- | --- | --- |
| **Immutable fixture** | JSON order đúng version contract | Dễ review và snapshot | Dễ lỗi thời khi schema thay đổi |
| **Factory** | `makeJob(status=ASSIGNED)` | Giá trị mặc định hợp lệ, nhanh tạo ca | Giá trị mặc định có thể che trường quan trọng |
| **Builder** | `aJob().forTenant(...).withRevision(...).build()` | Chỉ rõ khác biệt từng ca | Builder quá linh hoạt tạo state bất hợp lệ |
| **Fake repository** | In-memory orders map | Kiểm domain không cần server | Có thể không phản ánh SQL constraints/transactions |
| **Stub API response** | 200/403/409/503 kèm body | Chủ động tạo đường lỗi | Không chứng minh API thật hoạt động |
| **Seeded test server data** | Test API tạo tenant/users/orders | Kiểm integration thật | Cần isolation, auth và dọn dẹp |
| **Snapshot/golden file** | Render/accessibility output | Dễ phát hiện thay đổi | Diff nhiễu nếu timestamp/random không cố định |

Không dùng **fake** để tuyên bố database migration hoặc network retry end-to-end đã được kiểm; mỗi kiểu dữ liệu có mục đích riêng.

### 3.2. Ma trận dữ liệu cho một phiếu giao nhận

| Biến | Happy path | Boundary/negative path |
| --- | --- | --- |
| ID | ID hợp lệ, duy nhất trong namespace | Trống, quá dài, không thuộc tenant |
| Revision | 7 → 8 đúng thứ tự | Revision cũ hơn, duplicate, gap cần refetch |
| Status | ASSIGNED → DELIVERED | CANCELLED → DELIVERED bị từ chối |
| Assignee | DRIVER-A có quyền | DRIVER-B khác tenant nhận 403 |
| Time | 09:00 UTC cố định | Qua nửa đêm, DST/timezone khác, expiry boundary |
| Network | 200 OK | Timeout, 401, 403, 409, 429, 503, response đến muộn |
| Attachment | Ảnh nhỏ hợp lệ | Sai MIME, tệp lớn, metadata riêng tư |
| Outbox | Một operation ID | Retry 3 lần vẫn chỉ một business effect |
| Local database | Sạch trước test | DB cũ còn data, schema migration, process death |
| Session | Login A | Logout A/login B trong khi callback cũ về |

Dữ liệu kiểm thử cần **đủ đa dạng để phát hiện lỗi**, nhưng không “random mọi thứ” rồi không thể tái hiện thất bại.

### 3.3. Synthetic data và dữ liệu cá nhân

Không sao chép database production có tên, số điện thoại, vị trí GPS, token đăng nhập, giấy tờ hay ảnh khách hàng vào bộ fixture công khai. Nếu trường hợp nghiệp vụ buộc phải dùng dataset gần thực:

1. Có phê duyệt privacy/data governance riêng.
2. Minimize và tạo dữ liệu **synthetic** hoặc khử định danh theo quy trình có kiểm soát.
3. Dùng email domain dành cho test, không vô tình gửi SMS/email thật.
4. Không dùng access token thật, store receipts, push token hoặc khóa bí mật trong repository.
5. Có retention/TTL và xóa artefacts log/screenshot theo policy.

**Tên giả chưa chắc làm dữ liệu an toàn** nếu gắn với số điện thoại hoặc tài khoản thật. Mọi fixture có khả năng gửi notification hoặc gọi thanh toán phải dùng môi trường sandbox/fake được kiểm soát.

### 3.4. Bộ dữ liệu tối thiểu vẫn phải có quan hệ đúng

Ví dụ order có foreign key tới tenant và user, app dùng business rule “mỗi phiếu chỉ thuộc một tenant”. Factory phải tạo tenant và user **trước** order, rồi kiểm owner. Nếu tất cả test đều dùng cùng tenant mặc định, bạn sẽ khó phát hiện lỗi **đọc nhầm dữ liệu đa tenant**.

## 4. Namespace và danh tính dữ liệu: cách tránh va chạm trong CI

### 4.1. Mã tài nguyên có provenance

Trên backend dùng chung, mỗi tài nguyên cần biết ai tạo:

~~~text
testRunId   = "ci-20261215-build1842"
workerId    = "android-3"
testCaseId  = "offline-delivery-01"
namespace   = "ci-20261215-build1842_android-3_offline-delivery-01"
resourceTag = "TEST_ONLY"

tenantSlug = namespace + "_east"
userAlias  = namespace + "_driver_a"
jobKey     = namespace + "_job_1001"
operationId = namespace + "_deliver_1001"
~~~

**Ví dụ ID trên là minh họa.** Production-quality test harness nên cấp `runId` độc nhất bằng CI run identity cộng random/nonce thích hợp; phần suffix của cùng một ca phải **deterministic trong run** để retries dùng lại idempotency key. Không đưa raw namespace dài vào trường DB có giới hạn mà chưa kiểm length/encoding.

### 4.2. Hai mức tính ổn định khác nhau

- **Giữa các runs:** cần namespace mới, để một run lỗi chưa cleanup không va vào run sau.
- **Trong cùng một run/test retry:** cần resource keys và operation IDs **ổn định**, để retry seed/claim không tạo gấp đôi dữ liệu.

Không chọn toàn bộ IDs cố định như `TEST_USER` trên môi trường staging nhiều nhóm dùng, cũng không tạo UUID mới **mỗi lần retry của cùng thao tác** rồi hy vọng backend nhận đó là idempotent.

### 4.3. Registry lưu những gì để cleanup?

~~~text
TestResourceRegistry:
  runId
  workerId
  testCaseId
  namespace
  environment = "TEST"
  createdResources:
    - { type: "tenant", id: "..." }
    - { type: "user", id: "..." }
    - { type: "job", id: "..." }
    - { type: "attachment", id: "..." }
    - { type: "upload", id: "..." }
  expiresAtUtc
  cleanupStatus
  cleanupAttempts
~~~

Registry không được dùng để thu gom **mọi tài nguyên có tên giống chuỗi "test"**. Backend cleanup phải xác minh ownership bằng metadata/server-created namespace và môi trường, không xóa theo wildcard chưa có ràng buộc.

### 4.4. Thứ tự cleanup ngược với dependency

Nếu thứ tự seed là **tenant → user → job → attachment/outbox**, dọn thường cần:

~~~mermaid
flowchart LR
    A["Cancel pending workers / hooks"] --> B["Delete attachments / uploads"]
    B --> C["Delete outbox/events and jobs"]
    C --> D["Delete test users / sessions"]
    D --> E["Delete test tenant"]
    E --> F["Verify no owned resources remain"]
~~~

Với DB có cascading deletes, vẫn phải **kiểm nội dung cascade và external resources**; xóa tenant có thể dẫn tới audit/notification event hoặc tệp bên ngoài tồn tại. Một cleanup tốt theo namespace cần biết hậu quả để không vô tình xóa data của test khác.

## 5. Vòng đời một ca kiểm thử có thể phục hồi sau lỗi

### 5.1. Arrange → Act → Assert → Cleanup chưa đủ nếu thiếu trạng thái kiểm chứng

Đề xuất chuỗi:

~~~text
1. Acquire unique test namespace, test-only credentials and environment.
2. Preflight: prove this is TEST environment, no prior owned resources.
3. Seed dependencies and register every created resource.
4. Assert fixture invariants (counts, FK, status, revision, account scope).
5. Configure fake clock, network, OS permissions and DI overrides.
6. Act: perform the scenario.
7. Assert both UI AND durable effects (DB/server/outbox).
8. In finally/teardown: stop pending workers and close handles.
9. Cleanup only resources owned by namespace, with retry/bounds.
10. Post-verify absence or register failed cleanup for janitor.
~~~

Nếu khởi tạo lỗi ở bước 3, **vẫn cần cleanup những tài nguyên đã kịp tạo**, dù test assertion chưa chạy.

### 5.2. Sơ đồ trạng thái fixture

~~~mermaid
stateDiagram-v2
    [*] --> ALLOCATED
    ALLOCATED --> SEEDING
    SEEDING --> READY: all invariants verified
    SEEDING --> CLEANUP_PENDING: setup failure
    READY --> RUNNING
    RUNNING --> CLEANUP_PENDING: pass, failure, timeout
    CLEANUP_PENDING --> CLEAN: owned resources removed
    CLEANUP_PENDING --> CLEANUP_RETRY: external cleanup failed
    CLEANUP_RETRY --> CLEAN: janitor reconciles
    CLEAN --> [*]
~~~

Không giả mọi tiến trình sẽ có cơ hội chạy `finally`. Nếu CI worker bị kill hoặc máy mất điện, cleanup trong process có thể không xảy ra; cần **TTL server-side + janitor** và registry để phát hiện.

### 5.3. Cleanup idempotent

Một hàm cleanup tốt:

- Chấp nhận chạy hai hoặc nhiều lần, kết quả cuối vẫn “không còn resource của test”.
- Coi `404 Not Found` trên **resource đã xác nhận thuộc namespace** là “đã dọn” chứ không phải lỗi nghiêm trọng.
- Không coi mọi `403` hoặc `500` là thành công; báo cleanup failure.
- Không tạo thêm side effect khi retry.
- Không xóa broad prefix nếu resource ownership chưa được xác minh.
- Có timeout/retry/backoff giới hạn và ghi lỗi cho janitor.

Ví dụ:

~~~text
DELETE /test-resources/{namespace}
-> 204: cleanup completed
-> 404: namespace already gone, idempotent success
-> 409: active test/lease still owns resources; retry policy
-> 403: wrong role/environment; fail and alert
-> 503: retry within limit, then janitor
~~~

Đây là **API test-only do tổ chức tự thiết kế**, không phải endpoint tiêu chuẩn của Android/iOS; môi trường production không được triển khai endpoint cho phép xóa tài nguyên theo namespace theo cách này.

### 5.4. Khác nhau giữa test thất bại và cleanup thất bại

Một test có thể:

| Kết quả assertion | Kết quả cleanup | Tình trạng cuối |
| --- | --- | --- |
| PASS | PASS | Ca đạt và không rò resource. |
| FAIL | PASS | Ca fail đúng; môi trường sạch cho lần sau. |
| PASS | FAIL | **Không thể coi pipeline xanh hoàn toàn**; có leak cần xử lý. |
| FAIL | FAIL | Có cả lỗi chức năng và leak; ghi riêng để không che nguyên nhân. |
| Test process chết | Cleanup chưa chạy | TTL/janitor phải phát hiện và thu hồi sau đó. |

Không nên để exception cleanup **che** assertion error gốc. Ghi cả hai; trong CI có thể đánh dấu job thất bại do leak, đồng thời giữ stack trace lỗi nghiệp vụ.

## 6. Factory và builder: tạo dữ liệu hợp lệ theo mặc định

### 6.1. Một factory nên giấu sự lặp lại, không giấu quy tắc nghiệp vụ

Nếu mọi test tự viết JSON phiếu giao với 25 trường, khi API đổi schema sẽ rất tốn công sửa. Một factory giúp tạo bản ghi hợp lệ theo **defaults đã công bố**, còn test chỉ ghi những thuộc tính quan trọng đối với trường hợp đó.

~~~kotlin
import java.time.Instant

enum class JobStatus {
    ASSIGNED, IN_PROGRESS, DELIVERED, CANCELLED
}

data class JobFixture(
    val id: String,
    val tenantId: String,
    val assigneeId: String,
    val status: JobStatus,
    val revision: Long,
    val updatedAt: Instant
)

class JobFixtureFactory(
    private val namespace: String,
    private val baseTime: Instant =
        Instant.parse("2026-12-10T09:00:00Z")
) {
    init {
        require(namespace.matches(Regex("[a-zA-Z0-9_-]{1,64}")))
    }

    fun assigned(
        suffix: String = "1001",
        tenantId: String = namespace + "_east",
        assigneeId: String = namespace + "_driver_a",
        revision: Long = 7
    ): JobFixture {
        require(suffix.matches(Regex("[a-zA-Z0-9_-]{1,32}")))
        require(revision >= 0)
        return JobFixture(
            id = namespace + "_job_" + suffix,
            tenantId = tenantId,
            assigneeId = assigneeId,
            status = JobStatus.ASSIGNED,
            revision = revision,
            updatedAt = baseTime
        )
    }
}
~~~

Ví dụ:

~~~kotlin
val factory = JobFixtureFactory("run1842_worker3_case1")
val assigned = factory.assigned()
val other = factory.assigned(suffix = "1002")
    .copy(status = JobStatus.CANCELLED)

check(assigned.id != other.id)
check(assigned.revision == 7L)
check(other.status == JobStatus.CANCELLED)
~~~

**Giới hạn:** factory chỉ tạo **object trong RAM**. Nó không tự insert Room hay tạo job trên server; cần một seeder ở tầng tương ứng. Nếu business rule cấm trạng thái không hợp lệ, hãy dùng builder chuyên biệt hoặc validate trước khi persist, không cho `copy()` phá invariant rồi lẳng lặng coi object là production-valid.

### 6.2. Random dữ liệu không có nghĩa kết quả được phép không ổn định

Khi cần nhiều tên, số lượng hoặc payload khác nhau, dùng **random seed được ghi rõ**:

~~~kotlin
import kotlin.random.Random

class StableDataGenerator(seed: Int) {
    private val rng = Random(seed)

    fun nextPackageWeightGrams(): Int =
        rng.nextInt(from = 100, until = 5_001)
}

fun sampleWeights(): List<Int> =
    StableDataGenerator(seed = 314159).let {
        listOf(
            it.nextPackageWeightGrams(),
            it.nextPackageWeightGrams(),
            it.nextPackageWeightGrams()
        )
    }
~~~

Trong báo cáo failure, ghi **seed**, test case ID, generator version và inputs đã giảm PII. Khi retry trong cùng phiên bản code, dùng đúng seed để tái hiện. Với test ngẫu nhiên đặc tính (property-based), tạo nhiều seeds có kiểm soát và lưu **failing seed** để replay.

### 6.3. Dữ liệu sai phải được tạo có chủ ý

Một factory tạo record hợp lệ là mặc định; với negative tests, nên dùng tên rõ:

~~~text
aJobWithUnknownTenant()
aCancelledJobWithDeliveryAttempt()
anExpiredSession()
aJobWithStaleRevision()
anAttachmentTooLarge()
aMalformedServerResponse()
~~~

Không chọn random một trường rồi đôi khi có lỗi, đôi khi không: kết quả trở nên khó đoán và không làm rõ **hợp đồng nào** đang được test.

### 6.4. Builder có thể làm lộ nguyên nhân test

Ví dụ một test cần kiểm revision conflict:

~~~text
given:
  job(id=runX_job1001, revision=8, status=DELIVERED) on server
  same job(id=runX_job1001, revision=7, status=ASSIGNED) in local DB

when:
  offline operation based on revision 7 is uploaded

then:
  backend returns 409 REVISION_CONFLICT
  app does not overwrite revision 8
  outbox marks CONFLICT instead of infinite retry
~~~

Khi fixture nói rõ **server revision 8 khác local revision 7**, test có thể đọc hiểu độc lập; không cần chạy test trước để “tình cờ” tăng revision trên backend.

## 7. Kotlin/JUnit: fixture per-test và cleanup bằng finally

### 7.1. Không cần backend thật cho domain unit test

Một fake có thể mô phỏng repository và theo dõi tác dụng phụ:

~~~kotlin
interface JobStore {
    suspend fun getJob(id: String): JobFixture?
    suspend fun upsertJob(job: JobFixture)
    suspend fun clear()
}

class FakeJobStore : JobStore {
    private val jobs = linkedMapOf<String, JobFixture>()

    override suspend fun getJob(id: String): JobFixture? =
        jobs[id]

    override suspend fun upsertJob(job: JobFixture) {
        jobs[job.id] = job
    }

    override suspend fun clear() {
        jobs.clear()
    }

    fun size(): Int = jobs.size
}
~~~

~~~kotlin
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test

class JobStoreFixtureTest {
    @Test
    fun eachRunOwnsItsDataAndCleansUp() = runTest {
        val store = FakeJobStore()
        val job = JobFixtureFactory("unit_case_1").assigned()

        try {
            assertEquals(0, store.size())
            store.upsertJob(job)
            assertEquals(job, store.getJob(job.id))
        } finally {
            store.clear()
        }

        assertEquals(0, store.size())
        assertNull(store.getJob(job.id))
    }
}
~~~

Test minh họa **in-memory isolation**. Nếu `assertEquals` thất bại trong `try`, `finally` vẫn dọn store, nhưng assertion sau `finally` có thể không chạy. Với external resources, nên có **harness** riêng ghi cleanup status rồi post-verify, không giả đoạn assert sau try luôn được thực hiện.

### 7.2. Dùng JUnit setup/teardown hay try/finally?

| Cơ chế | Khi phù hợp | Rủi ro cần kiểm |
| --- | --- | --- |
| `@Before/@After` | Fixture phổ biến cho mỗi test, DB local | Setup fail giữa chừng; teardown phải chịu được partial init |
| `try/finally` | Resource tạo bên trong coroutine/test body | Process bị kill thì finally không chạy |
| JUnit Rule/Extension | Quản nhiều resource và collect cleanup errors | Lifecycle order giữa rules/extensions |
| External janitor | Server/shared environment, CI crash | Phải biết ownership và TTL; tránh xóa test vẫn chạy |

Phương pháp tốt nhất thường là **kết hợp**, không chọn một phương pháp duy nhất cho mọi tài nguyên.

### 7.3. Các fixture cần có close/cleanup tự mô tả

Một harness có thể expose:

~~~text
TestEnvironment {
  namespace
  clock
  fakeNetwork
  localDb
  backendFixtureClient
  createdServerResources

  suspend seed()
  suspend assertReady()
  suspend cleanupOwnedResources()
  suspend assertClean()
}
~~~

Nếu API cleanup trả failure, harness không được “nuốt” lỗi để suite trông xanh. Nó có thể ghi lại cleanup error riêng rồi giữ failure gốc của test thông qua cơ chế báo cáo có hỗ trợ suppressed exceptions hoặc test result attachments.

## 8. Android Room: DB in-memory cho DAO test, DB file cho migration test

### 8.1. Mẫu Room instrumented test đầy đủ phần trọng tâm

Trong Android instrumentation test source set (với Room, JUnit, AndroidX Test và coroutines được cấu hình đúng):

~~~kotlin
import androidx.room.Dao
import androidx.room.Database
import androidx.room.Entity
import androidx.room.Insert
import androidx.room.OnConflictStrategy
import androidx.room.PrimaryKey
import androidx.room.Query
import androidx.room.Room
import androidx.room.RoomDatabase
import androidx.test.core.app.ApplicationProvider
import androidx.test.ext.junit.runners.AndroidJUnit4
import kotlinx.coroutines.runBlocking
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Before
import org.junit.Test
import org.junit.runner.RunWith
import android.content.Context

@Entity(tableName = "jobs")
data class JobRow(
    @PrimaryKey val id: String,
    val tenantId: String,
    val status: String,
    val revision: Long
)

@Dao
interface JobDao {
    @Insert(onConflict = OnConflictStrategy.REPLACE)
    suspend fun upsert(row: JobRow)

    @Query("SELECT * FROM jobs WHERE tenantId = :tenantId ORDER BY id")
    suspend fun listByTenant(tenantId: String): List<JobRow>
}

@Database(entities = [JobRow::class], version = 1, exportSchema = false)
abstract class TestJobDb : RoomDatabase() {
    abstract fun jobs(): JobDao
}

@RunWith(AndroidJUnit4::class)
class JobDaoIsolationTest {
    private lateinit var db: TestJobDb

    @Before
    fun setUp() {
        val context = ApplicationProvider
            .getApplicationContext<Context>()
        db = Room.inMemoryDatabaseBuilder(
            context, TestJobDb::class.java
        ).build()
    }

    @After
    fun tearDown() {
        if (::db.isInitialized) db.close()
    }

    @Test
    fun tenantQueriesDoNotReturnOtherTenantJobs() = runBlocking {
        db.jobs().upsert(
            JobRow("job-1", "TENANT-EAST", "ASSIGNED", 7)
        )
        db.jobs().upsert(
            JobRow("job-2", "TENANT-WEST", "ASSIGNED", 7)
        )

        val east = db.jobs().listByTenant("TENANT-EAST")
        assertEquals(1, east.size)
        assertEquals("job-1", east.single().id)
    }
}
~~~

**Giới hạn quan trọng:** ví dụ dùng một DB **in-memory tạo mới trong mỗi `@Before`**, nên không có shared DB state giữa các tests trong class này. Tuy nhiên truy vấn lọc tenant **chưa chứng minh bảo mật authorization của backend**; DAO test chỉ chứng minh SQL lọc theo tham số. API/backend phải kiểm tenant từ authenticated session, không tin ID do client tự khai.

### 8.2. Vì sao không dùng DB in-memory để test migration?

DB in-memory không tồn tại qua process restart và thường không mang đúng snapshot schema cũ của sản phẩm. Nếu cần kiểm migration v3→v4:

1. Tạo **file-backed DB** ở thư mục test riêng theo run.
2. Dùng Room migration testing utilities hoặc schema snapshot theo version cũ.
3. Seed dữ liệu ở schema v3.
4. Mở lại bằng schema v4 và migration được khai báo.
5. Assert dữ liệu/trường/indices/invariants.
6. Đóng mọi connection, xóa DB file **và các sidecar như WAL/SHM** theo cơ chế Android/SQLite phù hợp.

Không tự xóa file DB trong lúc connection còn mở. Nếu app dùng Room/SQLCipher hoặc multi-process DB, cleanup cần bảo đảm không còn process khác giữ handle.

### 8.3. Transaction rollback không tự dọn upload/file

Một test có thể dùng transaction để rollback những thay đổi SQL, nhưng:

- File đính kèm nằm trên filesystem **không rollback** theo SQL.
- WorkManager job đã schedule **không rollback** khi SQLite transaction rollback.
- HTTP request đã gửi **không rollback** bằng transaction của DB điện thoại.
- Notification đã post tới OS **không rollback** theo Room.

Nếu muốn test chức năng tạo ghi chú + file + outbox, cần registry cho **nhiều storage surfaces**, không chỉ `db.clearAllTables()`.

## 9. Android: reset DataStore, WorkManager, permissions và app state

### 9.1. Vùng trạng thái thường bị quên

| Trạng thái | Ví dụ | Cách cô lập |
| --- | --- | --- |
| Room/SQLite | Cache phiếu, revision, outbox | DB in-memory/file riêng; close/delete |
| Preferences/DataStore | Feature flags, selected account | Inject test store/namespace; reset sau test |
| File cache | Ảnh bằng chứng giao | Thư mục temp per case, cleanup after close |
| WorkManager | Upload/sync background | Test executor/driver, cancel test-owned work |
| Notifications | Local notification ID/group | Cancel notifications thuộc test, reset channel state khi cần |
| Permissions | Camera/location/notification prompts | Test theo trạng thái OS; reset qua automation phù hợp |
| Authentication | Access token, account A/B | Fake auth hoặc sandbox account, logout/reset |
| Singletons/DI | Repository, HTTP client, clock | Fresh graph hoặc scoped override, teardown |

Không coi gọi `clearAllTables()` là đủ để một **instrumentation UI test** về trạng thái “first launch” được tái hiện. Permission và dữ liệu OS có thể tồn tại ngoài DB app.

### 9.2. WorkManager test: không dùng worker production chạy tự do

Trong unit/integration, nên:

1. Inject `SyncScheduler` hoặc WorkerFactory để test có thể điều khiển task.
2. Dùng **WorkManager testing support**/test driver phù hợp version khi cần test thật logic Worker.
3. Tránh background worker vô hạn đang chạy cùng lúc với cleanup DB.
4. Sau test cancel work thuộc namespace/tag, đợi trạng thái hợp lệ trước khi hủy storage.
5. Không cancel mọi WorkManager task của một app/process dùng chung nếu có test khác chạy song song.

Nếu WorkManager test thực thi nhiều lần do retry, seed outbox và backend cần idempotent. **Một lần chạy lại Worker không được tạo thêm operation ID mới cho cùng thao tác nghiệp vụ đã tồn tại**.

### 9.3. Tránh sửa permission state toàn thiết bị ở mọi ca

Quyền camera, vị trí, notification có thể được Android OS lưu giữa các lần chạy. Thay vì để mỗi test tự mở dialog xin quyền rồi phụ thuộc test trước:

- Dùng test runner/orchestration để thiết lập permission state có kiểm soát.
- Nếu cần kiểm chính dialog runtime permission, chạy ca riêng trên profile/app data đủ sạch.
- Không giả việc “reset database” reset `POST_NOTIFICATIONS` trên Android 13+.
- Với emulators dùng chung, cần quản lý thứ tự hoặc cấp thiết bị riêng cho tests có thay đổi global OS state.

### 9.4. Dữ liệu test không được bền qua reinstall trừ khi đang kiểm backup/restore

Nếu test kiểm “fresh install”, phải biết cơ chế Android Auto Backup/restore, DataStore, file và app group nếu có. Nếu test kiểm **restore**, hãy cố ý seed backup snapshot, nêu rõ bản nào được khôi phục. Đừng dùng một ca không rõ tên có lúc thấy database cũ, có lúc trống.

## 10. iOS: XCTest, SwiftData/Core Data in-memory và tệp tạm

### 10.1. XCTest + SwiftData memory-only cho iOS 17+

Ví dụ chỉ áp dụng khi dự án hỗ trợ SwiftData/iOS 17+:

~~~swift
import XCTest
import SwiftData
import Foundation

@Model
final class TestJob {
    @Attribute(.unique) var id: String
    var tenantID: String
    var status: String
    var revision: Int

    init(
        id: String,
        tenantID: String,
        status: String,
        revision: Int
    ) {
        self.id = id
        self.tenantID = tenantID
        self.status = status
        self.revision = revision
    }
}

final class SwiftDataFixtureTests: XCTestCase {
    @MainActor
    func testEachCaseCreatesOwnContainer() throws {
        let config = ModelConfiguration(isStoredInMemoryOnly: true)
        let container = try ModelContainer(
            for: TestJob.self,
            configurations: config
        )
        let context = container.mainContext

        context.insert(TestJob(
            id: "run-1-job-1",
            tenantID: "TENANT-EAST",
            status: "ASSIGNED",
            revision: 7
        ))
        try context.save()

        let rows = try context.fetch(FetchDescriptor<TestJob>())
        XCTAssertEqual(rows.count, 1)
        XCTAssertEqual(rows.first?.revision, 7)
    }
}
~~~

Mỗi test nên tạo **ModelContainer mới** và không giữ static container/shared `ModelContext` vô thời hạn. Actor isolation phải được tôn trọng; ví dụ đặt `@MainActor` trên phương thức test cần `mainContext`, không mặc định đặt trên toàn bộ `XCTestCase` trong mọi cấu hình Swift/XCTest. Container in-memory chỉ kiểm data flow/relationships của test, **không kiểm migration data file hiện hữu**.

### 10.2. Core Data khi hỗ trợ iOS cũ

Nếu app dùng Core Data, có thể tạo `NSPersistentContainer` test với **`NSInMemoryStoreType`**, chờ store load hoàn tất rồi tạo `NSManagedObjectContext` riêng. Với asynchronous persistent store loading:

- Không gọi `viewContext.insert/save` trước khi đã nhận completion load hợp lệ.
- Không dùng cùng `NSManagedObjectContext` qua những threads/queues trái confinement.
- Dùng `perform/performAndWait` đúng context.
- Đóng/deallocate container/context sau test, tránh giữ references bằng singleton.
- Để test migration, dùng **file store snapshot theo model version**, không thay bằng in-memory store.

### 10.3. Temporary directory riêng cho mỗi test

~~~swift
import Foundation
import XCTest

final class FileFixtureTests: XCTestCase {
    func testCreatesAndRemovesTemporaryAttachment() throws {
        let root = FileManager.default.temporaryDirectory
            .appendingPathComponent(
                "file-fixture-" + UUID().uuidString,
                isDirectory: true
            )
        try FileManager.default.createDirectory(
            at: root,
            withIntermediateDirectories: true
        )
        defer {
            try? FileManager.default.removeItem(at: root)
        }

        let attachment = root.appendingPathComponent("proof.txt")
        try Data("synthetic proof".utf8).write(to: attachment)
        XCTAssertTrue(
            FileManager.default.fileExists(
                atPath: attachment.path
            )
        )
    }
}
~~~

Với real CI, không nên nuốt mọi cleanup error bằng `try?` trong **harness chính**: ví dụ trên minh họa `defer`; production test harness cần thu kết quả xóa tệp, report leaks và có TTL cleanup khi test process bị kill. File dùng cho extension/App Group cũng cần namespace riêng; xóa app temporary directory **không xóa mọi tài nguyên của extension khác**.

### 10.4. UserDefaults, Keychain và app/scene lifecycle

- Với `UserDefaults`, ưu tiên suite name riêng per test, inject dependency và dọn domain thuộc suite đó.
- Với **Keychain**, dùng test-specific access group/account keys và dọn **đúng items đã tạo**; không blanket delete Keychain của app/test profile nếu có tài khoản khác.
- Với SwiftUI scene state, deep links và notification pending routes, phải có cách reset navigation/pending intents trước mỗi test.
- Với iOS network tests, inject HTTP transport hoặc dùng **`URLProtocol` stubs** khi phù hợp; không để test unit vô tình gọi production endpoint.
- iOS simulator và thiết bị thật khác nhau về permission, push/background, keychain persistence và OS policy. Chọn đúng tầng test.

### 10.5. Kiểm thiết bị trong trạng thái sạch

Đối với UI screenshot/snapshot tests, seed:

~~~text
locale = "vi_VN"
timeZone = "Asia/Ho_Chi_Minh"
clock = fixed 2026-12-10T09:00:00Z
network = FAKE_ONLINE
account = DRIVER-A test user
theme = light
fontScale = known
notificationCount = 0
onboardingCompleted = true
~~~

Các giá trị này không nói rằng UI production phải luôn dùng giờ hay theme này. Chúng là **fixture đã kiểm soát** để snapshot không diff chỉ do ngày/locale/appearance vô tình thay đổi.

## 11. Backend test-only seed API: an toàn, có thể chạy lại và có thể dọn

### 11.1. Vì sao test E2E cần API seeder thay vì ghi thẳng SQL?

Nếu một app có tenant, user, session, jobs, files, outbox và audit, việc mỗi UI test tự dùng SQL insert thẳng vào staging database dễ phá invariant, bỏ qua các side effects của domain và tạo chênh lệch schema. Một **test-only seeding service** có thể cung cấp fixture theo hợp đồng và trả về IDs đã tạo, sau đó cleanup chính những resources đó.

Seeder không nhất thiết phải đi qua tất cả endpoints production; test backend có thể có lối khởi tạo nhanh hơn. Tuy nhiên **các dữ kiện nghiệp vụ quan trọng vẫn phải được kiểm**: owner/tenant foreign keys, revision, trạng thái, permission, idempotency và cấu hình feature flags.

### 11.2. API contract minh họa

~~~http
POST /__test__/v1/fixtures
Authorization: Bearer <test-harness-credential>
Idempotency-Key: run1842-worker3-offline01-seed
Content-Type: application/json

{
  "runId": "run1842",
  "workerId": "worker3",
  "testCaseId": "offline01",
  "namespace": "run1842_worker3_offline01",
  "clockUtc": "2026-12-10T09:00:00Z",
  "scenario": "OFFLINE_DELIVERY",
  "ttlSeconds": 7200
}

201 Created
{
  "fixtureId": "fx-run1842-worker3-offline01",
  "namespace": "run1842_worker3_offline01",
  "tenantEastId": "tenant-test-109",
  "tenantWestId": "tenant-test-110",
  "driverAId": "user-test-220",
  "driverBId": "user-test-221",
  "jobAssignedId": "job-test-901",
  "jobCancelledId": "job-test-902",
  "revision": 7,
  "expiresAtUtc": "2026-12-10T11:00:00Z"
}
~~~

Các IDs trong response là giả định để minh họa. Backend thực phải **trả các ID thật vừa tạo** và client test dùng response, không tự đoán IDs. Ngay cả khi dùng `201 Created` lúc seed lần đầu, retry cùng idempotency key phải trả **cùng logical fixture**, có thể `200 OK` hoặc mã theo contract đã định; không nhân đôi tenant/jobs.

### 11.3. Cleanup API không nhận wildcard nguy hiểm

~~~http
DELETE /__test__/v1/fixtures/fx-run1842-worker3-offline01
Authorization: Bearer <test-harness-credential>
X-Test-Run: run1842

204 No Content
~~~

Yêu cầu server:

- Endpoint chỉ triển khai/bật ở **test environment tách biệt**, không có đường vô tình bật trên production.
- Credentials có scope **test:seed/test:cleanup**, không dùng token người dùng cuối.
- Backend kiểm `fixtureId` thuộc đúng `runId/namespace` và caller được phép.
- Cleanup chỉ xóa resources có **server-issued ownership metadata** gắn fixture đó.
- Không nhận `DELETE /users/*`, `DELETE WHERE email LIKE '%test%'`, hoặc lựa chọn “xóa mọi tenant”.
- Có **rate limits, TTL upper bounds, audit, IP/network restrictions** nếu cần.
- Không đưa khóa credentials vào ứng dụng phát hành hoặc public repo.

### 11.4. Đường cleanup ưu tiên API, có janitor dự phòng

~~~mermaid
sequenceDiagram
    participant CI as Test runner
    participant SEED as Test Fixture API
    participant DB as Test Backend / Registry
    participant J as TTL Janitor
    CI->>SEED: POST fixture with idempotency key
    SEED->>DB: Create/track owned resources
    DB-->>CI: fixtureId and IDs
    CI->>CI: Run assertions
    alt Runner still alive
        CI->>SEED: DELETE fixtureId
        SEED->>DB: Cleanup only owned resources
        SEED-->>CI: 204
    else Runner crashed
        J->>DB: Find expired, inactive fixtures
        J->>DB: Cleanup owned resources with audit
    end
~~~

Janitor không nên chỉ nhìn “TTL đã hết” rồi xóa một fixture **đang còn test chạy**. Có thể dùng lease/heartbeat của test run với giới hạn tối đa và trạng thái CI; đảm bảo không kéo dài vô hạn nếu runner chết.

### 11.5. Dọn tài nguyên bất đồng bộ

Một test có thể đã tạo:

~~~text
backend database rows
object storage attachments
upload processing queue
notification outbox
scheduled email/FCM mock messages
analytics sandbox events
temporary signed URLs
~~~

Xóa DB rows trước khi upload job đang chạy xong có thể khiến worker xử lý tiếp và **tái tạo row** sau cleanup. Quy trình cần **quiesce**: hủy/đánh dấu namespace bị cleanup, chặn tạo resource mới, xử lý worker đang chạy, dọn external objects rồi post-verify. Đừng coi DELETE API trả `204` là bằng chứng mọi object storage side effect đã biến mất nếu contract của API chỉ xếp lịch asynchronous cleanup; lúc đó cần trạng thái **CLEANING → CLEAN** hoặc một endpoint kiểm tra.

### 11.6. SQL transaction cho seed nhiều bản ghi

Ví dụ pseudocode PostgreSQL:

~~~sql
BEGIN;

INSERT INTO test_fixture_registry
    (fixture_id, namespace, state, expires_at)
VALUES
    (:fixtureId, :namespace, 'SEEDING', :expiresAt)
ON CONFLICT (fixture_id) DO NOTHING;

-- Trong application transaction/lock:
-- xác minh cùng fixtureId đã seed chưa; nếu có, trả cùng IDs.
-- tạo tenant -> user -> job với FK/unique constraints.
-- ghi registry->resource mapping cho từng row.
-- chuyển state sang READY sau khi invariant đúng.

COMMIT;
~~~

Pseudocode trên không phải một transaction hoàn chỉnh: cần implement khóa/concurrency/isolation, validate idempotency key **gắn với cùng payload fingerprint**; nếu cùng key nhưng payload khác phải trả conflict, không lẳng lặng dùng bản cũ. Nếu file/object storage được tạo ngoài DB transaction, dùng staged objects + outbox/saga và cleanup compensating actions.

## 12. Idempotent seed và cleanup dưới retry, timeout và worker crash

### 12.1. Sự cố “server đã seed nhưng response mất”

~~~text
T1: Test runner POST seed namespace N
T2: Backend tạo tenant, users và jobs, COMMIT READY
T3: HTTP response bị mất do network timeout
T4: Runner retry cùng idempotency key và payload
Correct:
  Backend nhận ra fixture N đã READY
  trả đúng các resource IDs đã tạo
  không insert tenant/users/jobs lần hai
~~~

Nếu runner tạo namespace mới tại bước T4, cleanup có thể bỏ sót fixture của T1. Vì thế **namespace cố định trong một test attempt cần retry**, còn CI run mới có namespace khác.

### 12.2. Nếu setup chỉ tạo được một nửa

Ví dụ tenant đã được tạo nhưng upload attachment thất bại. Seeder nên:

- Ghi trạng thái `SEEDING` và resources đã tạo.
- Nếu có thể, dùng DB transaction để rollback SQL records.
- Với side effects ngoài DB, lưu compensating cleanup cho file/queue.
- Trả lỗi có correlation ID, không trả `READY` cho fixture thiếu phụ thuộc.
- Cho retry/resume hoặc abort rồi cleanup idempotent.

Không để test tiếp tục vì “phần order đã seed được rồi” nếu fixture contract cần cả attachment. Ca đó chưa có **known initial state**.

### 12.3. Nếu cleanup bị ngắt

~~~text
Cleanup attempt #1:
  stops upload worker (OK)
  deletes attachments (OK)
  runner killed before deleting jobs/users

Cleanup attempt #2 / Janitor:
  stop worker again (idempotent OK)
  delete missing attachments -> already absent, OK
  delete remaining jobs/users/tenant
  verify registry has no resources
  mark CLEAN
~~~

Khi xóa resources, HTTP `404` có thể là success **chỉ khi đúng resource thuộc namespace**. Nếu fixtureId lạ/không thuộc runner, 404 không đủ chứng minh dữ liệu của test cần cleanup đã biến mất.

### 12.4. Tránh race “cleanup và seed chạy song song”

Nếu hai retries cùng namespace cùng lúc:

1. Backend cần unique `fixtureId/namespace` và lock hoặc serializable operation phù hợp.
2. `seed` trên fixture đang `CLEANING` phải reject/conflict hoặc có state transition rõ.
3. `cleanup` không xóa registry trước khi resources bên dưới được xử lý.
4. Janitor phải kiểm run ownership và trạng thái active lease trước khi dọn.
5. Runner phải chặn test tiếp tục dùng IDs sau khi cleanup bắt đầu.

Một lỗi thường gặp: runner timeout tạo cleanup, nhưng retry job chạy cùng namespace đã seed thêm order mới; cuối cùng post-verify trở thành không ổn định.

### 12.5. Dọn sau CI bị hủy thủ công

Không thể trông chờ mọi nền tảng CI gọi teardown khi người dùng bấm **Cancel pipeline**. Cần một bước post-run cleanup khi nền tảng hỗ trợ, kết hợp **server-side TTL janitor** hoạt động độc lập. Hệ thống phải có cách liệt kê và báo cáo namespace stale, nhưng việc xóa phải luôn bị giới hạn vào **test-owned resources**.

## 13. Test thời gian, ngẫu nhiên và lịch hệ thống

### 13.1. Inject Clock thay vì dùng thời gian thật

Kotlin:

~~~kotlin
import java.time.Clock
import java.time.Instant
import java.time.ZoneOffset

class JobDeadlinePolicy(
    private val clock: Clock
) {
    fun isLate(deadline: Instant): Boolean =
        !Instant.now(clock).isBefore(deadline)
}

fun deterministicDeadlineExample() {
    val clock = Clock.fixed(
        Instant.parse("2026-12-10T09:00:00Z"),
        ZoneOffset.UTC
    )
    val policy = JobDeadlinePolicy(clock)

    check(!policy.isLate(
        Instant.parse("2026-12-10T09:00:01Z")
    ))
    check(policy.isLate(
        Instant.parse("2026-12-10T09:00:00Z")
    ))
}
~~~

**Ranh giới được xác định:** deadline bằng chính xác `now` thì là late theo policy minh họa. Trong dự án thật, unit test cần cả `t-1 ms, t, t+1 ms` và đồng hồ sử dụng **UTC instant**, không dùng chuỗi ngày tháng không timezone.

### 13.2. Swift: Time provider có thể thay trong test

~~~swift
import Foundation

protocol NowProviding {
    func now() -> Date
}

struct SystemNow: NowProviding {
    func now() -> Date { Date() }
}

struct FixedNow: NowProviding {
    let instant: Date
    func now() -> Date { instant }
}

struct DeadlinePolicy {
    let clock: any NowProviding

    func isLate(_ deadline: Date) -> Bool {
        clock.now() >= deadline
    }
}

let fixedDate = ISO8601DateFormatter()
    .date(from: "2026-12-10T09:00:00Z")!
let policy = DeadlinePolicy(clock: FixedNow(instant: fixedDate))
assert(policy.isLate(fixedDate))
~~~

Trong XCTest thật, tránh force-unwrap nếu fixture string được tạo động, và đảm bảo test fixture parser được dùng trong setup đáng tin. Chức năng kiểm expiry không nên phụ thuộc timezone display của màn hình.

### 13.3. Coroutine và asynchronous callback không dùng sleep tùy tiện

Đối với Kotlin coroutines, `runTest`, `TestScope` và test dispatcher cho phép điều khiển virtual time. Nếu code ứng dụng vẫn dùng `Dispatchers.IO` trực tiếp hoặc WorkManager system scheduler, `advanceUntilIdle()` trên test dispatcher **không thể điều khiển tất cả tác vụ đó**; cần dependency injection các dispatchers/schedulers.

~~~kotlin
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch
import kotlinx.coroutines.test.runTest
import kotlinx.coroutines.test.advanceTimeBy
import org.junit.Assert.assertEquals
import org.junit.Test

class RetryDelayTest {
    @Test
    fun delayIsDrivenByTestScheduler() = runTest {
        var attempts = 0
        val task = backgroundScope.launch {
            attempts++
            delay(2_000)
            attempts++
        }

        testScheduler.runCurrent()
        assertEquals(1, attempts)
        advanceTimeBy(2_000)
        testScheduler.runCurrent()
        assertEquals(2, attempts)
        task.cancel()
    }
}
~~~

Để snippet trên biên dịch theo cấu hình coroutines của dự án, thêm import `kotlinx.coroutines.launch`; tránh vòng retry vô hạn được `advanceUntilIdle` kích hoạt không giới hạn. Với network real, dùng fake transport để test trạng thái/ordering, rồi có integration test riêng kiểm thời gian thật ở biên.

### 13.4. Đồng hồ giả không đồng nghĩa mọi OS scheduler giả được

- **Unit domain:** inject clock, kiểm deadline chính xác.
- **Repository integration:** kiểm timestamps, ordering, DB migrations với fixed time.
- **UI:** inject time provider, snapshot ổn định theo locale.
- **BG scheduling/notification:** cần test framework/sandbox/platform device, vì WorkManager/BGTaskScheduler/APNs/FCM do OS quản; fake clock của domain không bắt OS chạy task ngay.

Không hứa dùng `Clock.fixed()` có thể khiến hệ thống gửi notification nền thật đúng mốc test. Tách **logic quyết định** và **điều kiện được OS cấp cơ hội thực thi**.

### 13.5. Locale, timezone và daylight saving time

Với API dùng timestamps, seed bằng **UTC instants**; khi test hiển thị ngày địa phương, đặt timezone/locale xác định, bao gồm các trường hợp:

- `Asia/Ho_Chi_Minh` không có đổi giờ theo mùa hiện nay; kiểm formatting Việt ngữ.
- `America/New_York` có daylight saving transitions; kiểm giờ bị lặp/bỏ qua.
- Locale dùng dấu phẩy/chấm làm dấu thập phân khác nhau; kiểm input số tiền/số lượng.
- Thiết bị đổi timezone không được làm đổi instant hạn giao của backend.

Không dùng một khái niệm `LocalDateTime` thiếu timezone làm định danh duy nhất cho deadline trong test đồng bộ toàn cầu.

## 14. Thiết kế test offline-first: cache, outbox, revision và reconnect

### 14.1. Seed phải nêu cả server state và local state

Với cùng phiếu `JOB-1001`, có thể seed hai bản:

| Nơi | ID | Revision | Status | Ý nghĩa |
| --- | --- | --- | --- | --- |
| Backend test | JOB-1001 | 7 | ASSIGNED | Sự thật server trước action |
| Room/SwiftData local | JOB-1001 | 7 | ASSIGNED | Cache khởi đầu |
| Local outbox | (trống) | — | — | Chưa có operation |
| Network adapter | — | — | OFFLINE | Không gửi request thật |

**Chỉ seed backend và bỏ quên cache** sẽ khiến test mất thời gian không cần thiết để đồng bộ, hoặc vô tình pass bằng dữ liệu còn sót từ lần chạy trước.

### 14.2. Khi user thay đổi trạng thái ngoại tuyến

~~~mermaid
sequenceDiagram
    participant U as UI
    participant DB as Local DB
    participant O as Outbox
    participant N as Network fake
    participant B as Test backend
    U->>DB: Set JOB-1001 locally DELIVERED
    DB->>O: Insert OP-DELIVER-1001 atomically
    U-->>U: Show pending synchronization
    O->>N: Attempt request
    N-->>O: OFFLINE
    Note over O: Keep durable operation, no duplicate IDs
    N->>N: Switch ONLINE
    O->>B: POST operation idempotently
    B->>B: Verify tenant and expected revision
    B-->>O: Accepted, new revision 8
    O->>DB: Apply canonical state and remove/ACK outbox
    DB-->>U: Show synced DELIVERED
~~~

Trong thực tế, cần transaction của local DB để **không lưu trạng thái hiển thị đã giao nhưng quên tạo operation**. Khi backend trả ACK rồi app crash trước khi xóa outbox, retry cùng operation ID phải được backend idempotent.

### 14.3. Seed cho race: server mới hơn local

Một ca **khác** với happy path:

~~~text
Backend JOB-1001: revision 8, status DELIVERED
Local   JOB-1001: revision 7, status ASSIGNED
Outbox operation: mark delivered based on revision 7

Expected:
  backend responds conflict or canonical current state
  client does not overwrite revision 8 with revision 7
  operation moves to terminal/resolution state per policy
~~~

Không dùng cùng một backend namespace của happy-path test khi đã chuyển phiếu sang revision 8; tạo fixture độc lập và reset time/network.

### 14.4. Fake network phải giữ thứ tự lỗi có chủ đích

Ví dụ một script:

~~~text
GET /jobs/1001 -> 200 rev7 ASSIGNED
POST /jobs/1001/actions -> TIMEOUT after backend COMMIT
POST /jobs/1001/actions (same operationId) -> 200 ALREADY_APPLIED rev8
GET /jobs/1001 -> 200 rev8 DELIVERED
~~~

Nếu fake chỉ trả `503` mà không mô phỏng **backend đã commit trước khi response mất**, sẽ bỏ sót lỗi nhân đôi side effect sau retry.

### 14.5. Test clean phải chờ outstanding async work được cô lập

Trước khi xóa local DB/backend namespace:

- Chặn scheduler nhận thêm operation mới.
- Cancel worker thuộc test hoặc đợi kiểm soát trạng thái queue.
- Đảm bảo network fake không còn callback muộn có thể ghi lại DB.
- Sau đó đóng DB, xóa files và dọn backend resources.
- Post-verify registry không còn resources được seed.

Một late callback từ test A có thể tới sau khi test B đã tạo DB singleton mới; nếu callback không mang `testRunId/accountId` và cancellation scope, nó có thể ghi nhầm vào fixture B.

### 14.6. Tác vụ nền có thể không chạy khi app bị kill

Android WorkManager và iOS BGTaskScheduler có chính sách của OS; app không thể yêu cầu chúng luôn chạy ngay. Test **domain retry/outbox logic** bằng scheduler giả, rồi kiểm **platform lifecycle** trên device/emulator phù hợp. Không dùng E2E kiểm “app killed” mà không ghi rõ **OS-killed, user force-stop/force-quit, swipe-away, process death, device reboot** vì các trường hợp khác semantics.

## 15. Chạy song song, retry và CI: giới hạn phạm vi tài nguyên

### 15.1. Ba loại tài nguyên không thể chia sẻ tùy tiện

| Tài nguyên | Có thể dùng chung? | Cách kiểm soát |
| --- | --- | --- |
| File fixture bất biến | Có, nếu chỉ đọc và không sửa | Checksum/version, không write tại chỗ |
| Test database in-memory | Thường tạo riêng mỗi test | Context/container per-test |
| Backend namespace | Không chia cùng writable entities | Run/worker/test scoped IDs |
| Emulator/simulator OS permission state | Thường khó parallel cùng thiết bị | Một test runner sở hữu device/profile |
| Push/billing sandbox account | Chia sẻ sẽ tạo race/side effect | Pool test accounts phân bổ độc quyền |
| Global feature flag trên staging | Dễ ảnh hưởng toàn suite | Test-specific override hoặc isolated environment |
| Clock/network singleton | Không dùng global mutable giữa tests parallel | DI graph per-test, fake scoped |
| Logging/artefact folder | Không dùng cùng tên file output | Artifact path theo run/worker/case |

Không chỉ **dùng UUID mới cho order** mà bỏ qua việc hai tests cùng dùng một `selectedAccount` trong singleton, cùng một user sandbox hoặc cùng thiết bị có quyền notification bị thay đổi.

### 15.2. Namespace cần chứa lần chạy, worker và case

~~~text
CI run #1842
  Android shard 1:
    namespace = r1842_android1_offline01
  Android shard 2:
    namespace = r1842_android2_offline01
  iOS shard 1:
    namespace = r1842_ios1_offline01
  API worker 1:
    namespace = r1842_api1_offline01
~~~

**Không dùng ID shard duy nhất**: shard 1 tuần sau vẫn có tên `android1`; nếu run cũ leak resource, sẽ va vào run mới. `runId` phải đủ độc nhất. Nếu cùng test retries trong một CI run cần tách attempts, định nghĩa rõ khi nào giữ namespace để retry idempotent và khi nào tạo namespace mới để tránh đụng dữ liệu đã cleanup.

### 15.3. Parallel test phải chứng minh không nhìn thấy dữ liệu của nhau

Tạo hai fixtures:

~~~text
Run A:
  tenant A, user A, job A
Run B:
  tenant B, user B, job B

Assertions:
  GET /jobs with auth A -> only job A
  GET /jobs with auth B -> only job B
  DELETE fixture A -> job B still exists
  DELETE fixture A again -> idempotent, job B unchanged
  DELETE fixture B -> all test-owned resources gone
~~~

Đây vừa là kiểm thử fixture isolation vừa là security regression cho **tenant boundary**. Nếu backend cleanup sai `tenantId`, cả hệ thống kiểm thử có thể xóa nhầm dữ liệu của người dùng staging khác.

### 15.4. Kotlin: giữ lỗi gốc khi cleanup cũng thất bại

Một helper domain/test harness:

~~~kotlin
data class RemoteFixture(
    val id: String,
    val namespace: String
)

interface FixtureApi {
    suspend fun seed(namespace: String): RemoteFixture
    suspend fun cleanup(fixture: RemoteFixture)
}

suspend fun <T> withRemoteFixture(
    api: FixtureApi,
    namespace: String,
    block: suspend (RemoteFixture) -> T
): T {
    val fixture = api.seed(namespace)
    var originalFailure: Throwable? = null

    try {
        return block(fixture)
    } catch (failure: Throwable) {
        originalFailure = failure
        throw failure
    } finally {
        val cleanupError = runCatching {
            api.cleanup(fixture)
        }.exceptionOrNull()

        if (cleanupError != null) {
            if (originalFailure != null) {
                originalFailure.addSuppressed(cleanupError)
            } else {
                throw cleanupError
            }
        }
    }
}
~~~

**Giới hạn:** ví dụ chỉ dọn khi `api.seed()` đã trả fixture thành công; nếu seed tạo một nửa rồi timeout trước response, backend vẫn cần **registry/idempotency/TTL janitor**. Nếu coroutine đã bị cancel, `cleanup` có thể cần chạy trong **bounded `NonCancellable` context** tùy framework; tránh dọn vô hạn/hang CI. Test harness production nên ghi cả cleanup status vào CI, không chỉ ném exception.

### 15.5. Khác biệt between rerun failed test và rerun entire pipeline

- Retry **cùng operation** sau mất HTTP ACK: phải dùng **same idempotency key** để không nhân đôi.
- Retry **test case từ đầu** sau khi setup cũ đã cleanup: có thể dùng **namespace/attempt mới**, dựa trên strategy của harness.
- Retry **CI pipeline** sau kill: nên có **run ID mới**, janitor xử lý run cũ.
- **Không** để retry vô hạn trên backend khi cleanup trả 403/409; cần có cảnh báo và giới hạn.

Nếu tools tự retry một test mà test harness tạo namespace mới trước khi cleanup namespace cũ, cần có registry ở cấp **run** để janitor biết cả hai attempts.

## 16. An toàn, quyền riêng tư và chống hỏng dữ liệu từ test harness

### 16.1. Test-only endpoint phải fail closed

Một seed/cleanup endpoint có quyền tạo và xóa users/tenants có mức rủi ro cao. Hãy bảo vệ tối thiểu bằng:

1. **Deploy isolation:** chỉ có trên sandbox/test/staging được tách, không có trên production.
2. **Network/auth isolation:** role test harness riêng, secret manager và quyền giới hạn.
3. **Environment guard:** kiểm project/database ID, cờ `allowTestFixtures` từ config an toàn, không dựa duy nhất vào `Host` header client.
4. **Ownership:** mỗi resource lưu `fixtureId/runId` do server cấp.
5. **Deletion scope:** cleanup theo exact fixture ID, không wildcard, không xóa dữ liệu không thuộc namespace.
6. **Audit:** ai tạo/xóa, lúc nào, số resources, kết quả và lý do thất bại.
7. **Retention:** TTL/janitor có giới hạn và kiểm không dọn fixture đang chạy.

Trong production build của ứng dụng di động **không đưa credentials seeder hoặc admin role** vào binary, dù được obfuscate. Store secrets trong app có thể bị trích xuất.

### 16.2. Không dùng production PII “đã xóa tên” tùy tiện

Một production snapshot thay tên nhưng còn:

- Email, số điện thoại hoặc địa chỉ thật.
- Tọa độ GPS và thời điểm giao nhận.
- Định danh tài khoản, thiết bị, đơn hàng.
- File ảnh với EXIF metadata.
- API keys, JWT, purchase receipts, notification tokens.

vẫn có thể chứa dữ liệu nhạy cảm. Ưu tiên **synthetic generation** hoặc dataset được phép dùng theo quy trình governance; không tự trộn vào test repo/CI logs.

### 16.3. Tác động ngoài dự kiến khi seed giống người dùng thật

Các trường dữ liệu test phải được “vô hại” khi đi qua downstream systems:

| Đường tác dụng phụ | Biện pháp |
| --- | --- |
| Email/SMS | Sandbox provider, fake sink, domain test, không gửi đến số thật |
| FCM/APNs | Device token test hoặc mock gateway, không gửi tới khách |
| Thanh toán | Store sandbox/license testers, không tạo đơn tính tiền thật |
| Định vị/bản đồ | Synthetic coordinates theo policy, không dùng địa chỉ nhà |
| File upload/AI OCR | File giả nhỏ không chứa PII, quota/retention riêng |
| Analytics | Namespace/test label để loại khỏi product KPIs |
| Audit/compliance log | Giữ provenance và TTL, tránh raw credentials |

Ngay cả một app chỉ tạo 1000 orders giả cũng có thể kích hoạt email/notification **nếu test backend dùng chung notification pipeline production**; isolation cần thực hiện ở **tầng side-effect adapters**, không chỉ đặt `isTest=true` trong tên order.

### 16.4. Không hardcode password/token test vào fixtures công khai

Nếu test cần login:

- Dùng fake authentication service cho unit/integration.
- Với E2E thật, cấp test identities/short-lived credentials từ secret manager hoặc test identity service.
- Không commit refresh tokens hoặc cookies.
- Không log raw Authorization headers hay purchase tokens.
- Khi cleanup, revoke test sessions và các quyền của account đã tạo.

Test credentials có thể có quyền **rộng hơn người dùng thông thường** để tạo fixture; điều đó không cho phép test dùng chúng để xác thực business permissions. Khi kiểm 403, phải dùng account B role thật trong sandbox, không gọi API bằng admin rồi tự giả response.

### 16.5. Cleanup không được tẩy bằng chứng thất bại cần giữ

Đội QA cần log, screenshot hoặc snapshot để debug failure. Có thể lưu **artifact đã được giảm PII** theo run, trong retention hợp lý, sau khi backend fixtures đã cleanup. Không vì muốn dọn sạch mà xóa toàn bộ báo cáo lỗi ngay; đồng thời không giữ mã xác nhận, địa chỉ khách hoặc raw authentication tokens trong screenshot/log.

### 16.6. Hợp đồng quyền sở hữu fixture phải audit được

Ví dụ mỗi resource ghi:

~~~text
ownerType = TEST_FIXTURE
ownerId = fx-run1842-worker3-offline01
environment = STAGING_ISOLATED
createdBy = fixture-service
createdAtUtc = ...
retentionUntilUtc = ...
~~~

Không trộn các tag này với ownership nghiệp vụ; một test account vẫn phải có **tenant authorization** bình thường. Test fixture owner chỉ xác định **ai được phép dọn resource**, không cấp quyền đọc business data cho mọi user trong namespace.

## 17. Ma trận 64 ca kiểm thử dữ liệu và cleanup

Ma trận dưới đây chia thành nhiều tầng. Mỗi ca cần ghi **fixture ID/namespace, seed version, app/backend build, OS, clock/locale, số resources trước/sau và cleanup result**; không chỉ ghi screenshot UI.

| ID | Tình huống | Kết quả mong đợi | Tầng |
| --- | --- | --- | --- |
| DATA-01 | Factory dựng job mặc định. | Có owner/tenant/revision/status hợp lệ và stable time. | Unit |
| DATA-02 | Factory tạo hai IDs trong một namespace. | IDs khác, không va unique key. | Unit |
| DATA-03 | Cùng seeded generator chạy 2 lần. | Cùng dữ liệu theo version/seed; log seed. | Unit |
| DATA-04 | Random không có seed trong snapshot test. | Code review/test phát hiện không deterministic. | Unit/UI |
| DATA-05 | Test case dùng frozen UTC clock. | Deadline boundary ổn định mỗi lần chạy. | Unit |
| DATA-06 | Timezone đổi giữa hai runs. | UTC instant giữ nguyên; formatting được test riêng. | Unit/UI |
| DATA-07 | Status CANCELLED được dùng cho path giao. | Business action bị từ chối, không tự chuyển DELIVERED. | Domain |
| DATA-08 | Revision stale v7 gặp server v8. | Conflict/reconciliation, không overwrite v8. | Domain/API |
| DATA-09 | User B khác tenant đọc job A. | Backend 403/404 theo contract, không rò entity. | Security |
| DATA-10 | Fixture chứa actual PII/production token. | Validation/privacy review reject. | Security |
| DATA-11 | Fake repository per-test khởi tạo rỗng. | Không thấy data của test trước. | Unit |
| DATA-12 | JUnit test assertion fail giữa chừng. | Finally/teardown cố dọn, giữ lỗi gốc. | Unit |
| DATA-13 | Cleanup cũng fail sau assertion failure. | Báo cả hai lỗi, không che failure đầu. | Harness |
| DATA-14 | Room in-memory new DB per test. | Row test A không tồn tại ở B. | Android |
| DATA-15 | Room file DB mở qua restart. | Dữ liệu bền theo expected; cleanup đúng files. | Android |
| DATA-16 | Migration schema cũ sang mới. | Snapshot vN được chuyển, FK/data đúng; không dùng DB empty. | Android |
| DATA-17 | WorkManager có job đang chạy khi teardown. | Stop/cancel test-owned job trước DB cleanup. | Android |
| DATA-18 | Test thay notification permission. | Runner reset/isolates OS state; test sau không kế thừa ngẫu nhiên. | Android |
| DATA-19 | DataStore account A còn sau logout/B login. | Test reset/session partition, không render data A. | Android |
| DATA-20 | Android split-screen test đổi focus. | Test có setup focus rõ; không dựa global app state. | Android |
| DATA-21 | SwiftData in-memory ModelContainer per test. | Không có model từ test trước. | iOS |
| DATA-22 | Core Data in-memory store load async. | Chờ store ready trước fetch/save. | iOS |
| DATA-23 | iOS file test dùng unique temporary directory. | Chỉ xóa file thuộc test, không xóa file khác. | iOS |
| DATA-24 | iOS Keychain item từ test trước. | Cleanup đúng key/access group, không xóa tài khoản thật. | iOS |
| DATA-25 | SwiftUI scene state/route được restore. | Màn hình bắt đầu từ state đã chỉ định, không route cũ. | iOS |
| DATA-26 | Backend POST seed lần đầu. | Tạo đúng fixture, trả IDs và registry. | Backend |
| DATA-27 | POST seed response mất sau COMMIT. | Retry cùng key trả cùng resource IDs, không double insert. | Backend |
| DATA-28 | POST seed cùng idempotency key nhưng payload khác. | 409 conflict, không dùng lại lặng lẽ. | Backend |
| DATA-29 | Seed fail sau tạo tenant, trước tạo job. | Rollback/partial cleanup, không trả READY. | Backend |
| DATA-30 | Seed thiếu user relation/FK. | Fixture invariant check fail trước Act. | Backend |
| DATA-31 | Cleanup exact fixture ID thành công. | Không còn owned resources, không xóa test khác. | Backend |
| DATA-32 | Cleanup cùng fixture ID lần hai. | Idempotent (204/404 theo contract). | Backend |
| DATA-33 | Cleanup fixture ID của worker khác. | 403/authorization deny, resource giữ nguyên. | Security |
| DATA-34 | Cleanup endpoint vô tình ở production. | Deployment guard chặn/không tồn tại endpoint. | Security |
| DATA-35 | Cleanup xóa tenant có dependent job. | Xóa đúng reverse dependency, no orphan. | Backend |
| DATA-36 | Tệp object storage còn sau xóa DB. | Post-verify phát hiện leak và janitor dọn. | Backend |
| DATA-37 | Upload queue tạo lại file sau cleanup. | Quiesce/stop worker trước delete; không resurrect. | Backend |
| DATA-38 | CI process kill trước teardown. | TTL janitor thu hồi namespace sau guard. | CI |
| DATA-39 | Janitor và test vẫn active. | Không dọn fixture còn lease/heartbeat hợp lệ. | CI |
| DATA-40 | Hai workers cùng seed namespace khác. | Không thấy/xóa dữ liệu của nhau. | Parallel |
| DATA-41 | Hai requests seed đồng thời cùng namespace. | Unique lock/idempotency, một fixture. | Concurrency |
| DATA-42 | Retry test case dùng operation ID khác vô tình. | Regression test bắt duplicate side effect. | Domain |
| DATA-43 | Server nhận operation rồi HTTP ACK mất. | Retry same ID một lần hiệu quả, outbox eventually clears. | Offline |
| DATA-44 | App offline tạo hai outbox operations từ double tap. | Dedup/UX policy có contract rõ, không nhân đôi giao. | Offline |
| DATA-45 | App kill trước khi local transaction COMMIT. | Không có trạng thái “delivered nhưng không có outbox”. | Offline/DB |
| DATA-46 | App kill sau local COMMIT. | Reload DB có operation bền, retry được. | Offline/DB |
| DATA-47 | Network fake trả 503 rồi 200. | Retry có lịch xác định, không `sleep` ngẫu nhiên. | Network |
| DATA-48 | Callback response của test A đến trong test B. | Scoped cancel/run ID chặn ghi nhầm DB. | Concurrency |
| DATA-49 | Outbox data còn sau cleanup server. | Local cleanup phát hiện, không leak sang test sau. | Mobile |
| DATA-50 | Screenshot test locale/time khác. | Fixed locale/clock cho golden fixture. | UI |
| DATA-51 | Theme/font scaling thay đổi có chủ ý. | Tách snapshot variants, không baseline nhiễu. | UI |
| DATA-52 | File fixture ảnh có EXIF GPS thật. | Sanitization/privacy gate reject. | Privacy |
| DATA-53 | Test email/SMS notification adapter không sandbox. | Preflight chặn gửi tới người thật. | Security |
| DATA-54 | Billing test dùng production purchase token. | Chặn, chỉ store sandbox/test account. | Security |
| DATA-55 | Cleanup 503 một lần rồi 204. | Bounded retry, audit số attempts. | Backend |
| DATA-56 | Cleanup 403 liên tục. | Báo FAILED cleanup, không retry vô hạn/không giả success. | Backend |
| DATA-57 | Fixture TTL hết khi test still active. | Lease/heartbeat guard tránh janitor xóa nhầm. | CI |
| DATA-58 | Run CI cũ leak namespace. | New run IDs không va, janitor xử lý run cũ. | CI |
| DATA-59 | Cùng fixture chạy lần 2 sau cleanup. | Tạo từ trạng thái trống, kết quả tương đương. | Integration |
| DATA-60 | Test suite chạy đảo thứ tự. | Không phụ thuộc dữ liệu từ test khác. | Suite |
| DATA-61 | Test suite chạy song song nhiều shards. | Không flake do tenant/IDs/DB singleton conflicts. | CI |
| DATA-62 | Endpoint cleanup trả 204 nhưng có orphan attachment. | Post-verify thất bại; pipeline báo leak. | Backend |
| DATA-63 | User đóng app giữa upload, chạy lại cùng test fixture. | Recovery đúng, cleanup cả local và server. | E2E |
| DATA-64 | Build release-like Android/iOS trên thiết bị. | Fixture data không lọt production, test credentials không đóng gói, privacy/cleanup pass. | Release |

### 17.1. Test nào bắt buộc trên file DB thật?

Các ca **migration, process-death durability, WAL/SHM, encryption/backup** không thể được coi là đã kiểm nếu chỉ chạy với một fake `MutableMap` hoặc DB memory-only. Dùng file-backed test database và đóng/reopen đúng lifecycle. Với iOS Core Data/SwiftData có migration versioning, dùng snapshot model/file tương ứng.

### 17.2. Test nào không nên dùng server staging thật?

Kiểm các phép parse, format, state reducer, dedupe và clock có thể chạy với fake/local fixtures. Dùng test backend thật cho **authorization, foreign keys, API schema, giao dịch nguyên tử, unique constraints, idempotency và cleanup isolation**. Tránh biến 1000 unit tests thành 1000 calls tới staging, làm suite chậm và gây nhiễu.

### 17.3. Độ bao phủ phải gắn với rủi ro

Một ứng dụng quản lý tài liệu offline cần ưu tiên **outbox replay, tài khoản đổi, file metadata, DB migration và process death**. Một ứng dụng thương mại có IAP cần thêm store sandbox/entitlement cleanup. Một ứng dụng camera cần quản file lớn/permission và không để ảnh khách thật lọt fixture. Không chọn test data matrix chỉ theo số lượng dòng; chọn theo rủi ro gây mất dữ liệu hoặc vi phạm quyền.

## 18. Tình huống tích hợp: tạo, xử lý và dọn dữ liệu cho giao hàng ngoại tuyến

### 18.1. Hợp đồng một bài test end-to-end

Quay lại **FieldOps Mobile** với một trường hợp duy nhất. Đây là fixture test đã được định nghĩa trong bài, không đại diện production users:

| Thành phần | Giá trị trong một run | Nguyên tắc |
| --- | --- | --- |
| `runId` | `ci1842` | Run ID chỉ để minh họa; CI tạo giá trị độc nhất thật. |
| `workerId` | `android3` | Gắn vào namespace để cô lập shard. |
| `testCaseId` | `offlineDelivery01` | Mỗi ca có namespace riêng. |
| Namespace | `ci1842_android3_offlineDelivery01` | Ownership của mọi resource seed. |
| Tenant A | `TENANT-EAST` (server trả ID riêng) | DRIVER-A có quyền. |
| Tenant B | `TENANT-WEST` | DRIVER-B không được đọc JOB-1001. |
| Job A | `JOB-1001`, ASSIGNED, revision 7 | Backend canonical trước action. |
| Job B | `JOB-1002`, CANCELLED, revision 3 | Không bị action của JOB-1001 thay đổi. |
| Operation | `OP-DELIVER-1001` | Stable ID trong retry. |
| Đồng hồ | `2026-12-10T09:00:00Z` | Fake clock, UTC. |
| Mạng bước 1 | OFFLINE | Chỉ ghi local DB/outbox. |
| Mạng bước 2 | ONLINE | Gửi operation tới backend test. |
| Điều kiện hoàn tất | Backend JOB-1001 revision 8, DELIVERED | Idempotent, đúng tenant. |

**Lưu ý về IDs:** label `JOB-1001` ở đây là **tên logic trong fixture**, không phải primary key đoán trước của backend. Seeder trả IDs được gắn run namespace; test phải dùng IDs thực từ seed response để không va khi parallel.

### 18.2. Dựng trạng thái ban đầu

~~~mermaid
sequenceDiagram
    participant T as Test Runner
    participant F as Test Fixture API
    participant B as Backend Test DB
    participant D as Device Local DB
    participant N as Network Adapter
    T->>F: POST seed fixture namespace N
    F->>B: Create tenant users jobs and registry
    F-->>T: fixtureId, actual IDs
    T->>B: Assert JOB-1001 rev7 ASSIGNED
    T->>D: Reset; seed cache JOB-1001 rev7
    T->>D: Assert outbox empty
    T->>N: Set OFFLINE
    T->>T: Freeze clock at 09:00 UTC
    Note over T: Fixture READY only after invariants pass
~~~

Đến đây ca mới được phép hành động. Nếu backend trả dữ liệu sai revision hoặc local outbox không trống, **fixture setup FAIL**, không tiếp tục “xem app có tự sửa không” vì lúc đó kết quả không còn đo trường hợp mong muốn.

### 18.3. Offline action và trạng thái sau đó

Người dùng DRIVER-A mở phiếu, nhấn **Đã giao hàng** khi không có mạng. Kỳ vọng:

~~~text
Local jobs:
  JOB-1001 status=DELIVERED_LOCAL_PENDING
  JOB-1002 status=CANCELLED

Local outbox:
  one row:
    operationId=OP-DELIVER-1001 (namespaced)
    entityId=JOB-1001 (actual server ID)
    expectedServerRevision=7
    type=MARK_DELIVERED
    state=PENDING

Backend:
  JOB-1001 status=ASSIGNED revision=7
  JOB-1002 status=CANCELLED revision=3
~~~

Việc lưu local job và tạo outbox phải **atomic trong cùng local transaction**. Nếu test giả process crash sau khi local job đã đổi nhưng trước khi outbox persist, cần rollback hoặc một cơ chế recovery rõ, không thể để UI luôn báo đã giao nhưng không có thao tác chờ gửi.

### 18.4. Kịch bản “server commit, response mất”

Khi chuyển `ONLINE`, fake network nhận request và trả về **timeout sau khi backend đã commit**:

~~~text
Request #1:
  POST /jobs/{actualId}/actions
  operationId=OP-DELIVER-1001
  backend commits JOB-1001 DELIVERED revision 8
  response dropped

Client:
  keeps same outbox operation
  schedules bounded retry

Request #2:
  same operationId and payload
  backend responds ALREADY_APPLIED with canonical revision 8

Client:
  marks outbox ACKED/removes row
  updates local cache to revision 8
~~~

Kết quả **không** phải backend revision 9 hoặc hai events “delivered”. Nếu request #2 dùng operation ID mới, đó là lỗi idempotency của client; nếu server xử lý cùng ID hai lần, đó là lỗi backend.

### 18.5. Cleanup không được chạy quá sớm

Trước teardown:

1. Cancel/đợi các công việc còn pending thuộc namespace.
2. Ngừng fake network callbacks và đóng test DI graph.
3. Assert local outbox đã đạt trạng thái mong đợi.
4. Đóng Room/SwiftData/Core Data context, file streams.
5. Xóa local DB/files/user session thuộc test.
6. Gọi backend cleanup theo `fixtureId`.
7. Xác minh số tài nguyên thuộc fixture = 0 và JOB/tenant của worker khác không thay đổi.

Nếu test assertion fail ở bước 3, **vẫn chạy cleanup** theo harness và ghi nhận lỗi gốc.

### 18.6. Timeline kiểm thử

| Mốc giả | Sự kiện | Trạng thái local | Trạng thái server |
| --- | --- | --- | --- |
| **09:00:00** | Seed fixture hoàn tất. | JOB-1001 ASSIGNED rev 7; outbox 0 | ASSIGNED rev 7 |
| **09:00:10** | DRIVER-A thao tác khi offline. | DELIVERED_LOCAL_PENDING; outbox 1 | ASSIGNED rev 7 |
| **09:00:20** | Chuyển mạng ONLINE. | Operation PENDING | ASSIGNED rev 7 |
| **09:00:21** | Server COMMIT rồi drop response. | Operation vẫn pending | DELIVERED rev 8 |
| **09:00:30** | Client retry cùng operation ID. | Nhận ALREADY_APPLIED, outbox 0 | DELIVERED rev 8 |
| **09:00:40** | Assert và cleanup. | Đóng/xóa test DB/files | Xóa resources của fixture |
| **09:00:45** | Post-verify. | Không còn test-owned state | 0 test-owned records |

Các thời điểm là **virtual/scenario time**, không phải SLA WorkManager, iOS BGTaskScheduler hay hệ thống mạng thật. Test control scheduler phải phát event theo script, không dùng `Thread.sleep(10000)` để mong backend đã làm xong.

### 18.7. 16 tiêu chí nghiệm thu

| ID | Tiêu chí | Bằng chứng |
| --- | --- | --- |
| SEED-01 | Test dùng namespace có run/worker/case. | Fixture registry và ID prefix/owner metadata. |
| SEED-02 | Seeder chạy hai lần cùng key không nhân bản. | Cùng fixtureId/resource IDs, counts không tăng. |
| SEED-03 | Tạo đúng hai tenant, hai users, hai jobs theo contract. | Server fixture invariants trước Act. |
| SEED-04 | USER B không đọc/sửa job A. | Server auth test trả deny. |
| SEED-05 | Room/SwiftData test store trước test sạch. | Outbox count=0, local state đã biết. |
| SEED-06 | Đồng hồ và network fake được thiết lập. | Trạng thái OFFLINE, UTC 09:00. |
| SEED-07 | Offline action lưu job và outbox atomically. | Local transaction/recovery assertions. |
| SEED-08 | Khi offline server chưa đổi trạng thái. | Backend JOB-1001 ASSIGNED rev 7. |
| SEED-09 | Hai taps/retry không tạo nhiều operation IDs ngoài policy. | Local outbox kiểm định. |
| SEED-10 | Server COMMIT thành công trước khi HTTP response mất. | Backend JOB-1001 DELIVERED rev 8. |
| SEED-11 | Client retry cùng operation ID, server idempotent. | Không có revision 9 hoặc side effect trùng. |
| SEED-12 | Local cache nhận canonical state và outbox được ACK. | DB revision 8, outbox count=0. |
| SEED-13 | JOB-1002 CANCELLED không bị ảnh hưởng. | Backend/local invariant sau action. |
| SEED-14 | Assertion fail giữa chừng vẫn kích hoạt cleanup path. | Fault injection + cleanup log. |
| SEED-15 | Cleanup chỉ xóa namespace của ca. | Post-verify 0 owned resources, worker khác còn nguyên. |
| SEED-16 | Rerun/đảo thứ tự/parallel độc lập. | Re-run và concurrent CI không leak/chạm data khác. |

### 18.8. Nếu backend cleanup báo thành công nhưng còn tệp?

Giả sử `DELETE fixture` trả 204 nhưng còn một attachment trong object storage. **Bài test cleanup phải FAIL** nếu contract quy định “dọn sạch tất cả resources”. Tách:

- `CLEANUP_REQUESTED`: backend đã nhận lệnh.
- `CLEANING`: đang chờ xóa async.
- `CLEAN`: post-verify thực sự không còn owned resources.

Nếu API chỉ hứa enqueue cleanup, client test phải poll status **có timeout**/retry hoặc để janitor xử lý và ghi leak. Không đặt `CLEAN` ngay khi lệnh HTTP được nhận.

## 19. Bài tập thực hành độc lập: kiểm thử ứng dụng sổ tay hiện trường

### 19.1. Dữ kiện đề bài

Thiết kế **test data lifecycle** cho ứng dụng **InspectionLog** chạy trên Android/iOS, lưu biên bản kiểm tra thiết bị ngoại tuyến. Bài tập này **độc lập** với FieldOps ở mục 18, không dùng chung bất kỳ job/user/revision nào.

| Thuộc tính | Giá trị của bài tập |
| --- | --- |
| Run | `ci-run-905` (giả định một lần chạy) |
| Worker | `ios-shard-2` |
| Test case | `offline-inspection-003` |
| Namespace | `ci-run-905_ios-shard-2_offline-inspection-003` |
| Tenant hợp lệ | `PLANT-NORTH` |
| Tenant không có quyền | `PLANT-SOUTH` |
| Account A | `INSPECTOR-A` thuộc PLANT-NORTH |
| Account B | `INSPECTOR-B` thuộc PLANT-SOUTH |
| Inspection chính | `CHK-330`, revision 4, trạng thái DRAFT |
| Inspection biên | `CHK-331`, revision 2, trạng thái LOCKED |
| File giả | `photo-330.jpg`, synthetic 50 KiB, không có EXIF GPS |
| Outbox operation | `OP-SUBMIT-330` |
| Đồng hồ | `2026-12-12T14:00:00Z` |
| Mạng ban đầu | OFFLINE |
| Kết quả mong đợi sau sync | CHK-330 SUBMITTED revision 5, CHK-331 vẫn LOCKED |

Backend staging của bài tập có API seed/cleanup test-only với xác thực. Khi gửi operation lần đầu, server **COMMIT submission thành công rồi làm mất HTTP response**, buộc client retry với **cùng operation ID**. Có hai CI workers chạy song song; worker khác dùng namespace hoàn toàn riêng. **Không có dữ liệu người dùng thật**.

### 19.2. Yêu cầu thực hiện

1. Tạo bảng phân loại fixture: tenant/users/inspections/file/outbox/session/network/clock, chỉ ra **chủ sở hữu** và **cách dọn** từng loại.
2. Viết `InspectionFactory` có defaults hợp lệ cho CHK-330, builder cho CHK-331 LOCKED và test case revision stale.
3. Thiết kế `runId+workerId+testCaseId` namespace; nêu cách phân biệt run mới và retry cùng run.
4. Viết schema `TestResourceRegistry`, gồm created resources, state, TTL, cleanup status và attempts.
5. Thiết kế API `POST /__test__/fixtures` có idempotency và response IDs do server trả; kiểm cùng key + payload khác.
6. Thiết kế `DELETE /__test__/fixtures/{fixtureId}` có quyền **chỉ dọn resource của namespace**, cùng TTL janitor dự phòng.
7. Mô tả thứ tự seed tenant → users → inspection → attachment, rồi local DB/outbox/network fake.
8. Viết setup assertions cho trạng thái **DRAFT rev 4**, **LOCKED rev 2**, local outbox **0**, ảnh giả có bytes/MIME đúng.
9. Viết Kotlin/Swift domain test tạo `OP-SUBMIT-330` khi offline và assert chưa có request tới backend.
10. Tạo script fake network: first POST **commits on server but times out**, second same operation ID trả **ALREADY_APPLIED rev 5**.
11. Định nghĩa cách app lưu local operation và inspection state **atomically**, phục hồi sau process death.
12. Thiết kế test cho account B cố đọc CHK-330, backend trả authorization deny.
13. Chỉ ra hai thời điểm teardown có thể race với upload worker, đề xuất quiesce/cancel.
14. Viết pseudocode cleanup tệp và DB local, cleanup backend theo fixtureId rồi post-verify.
15. Xử lý lỗi seed partial: tenant/user đã tồn tại nhưng upload photo thất bại. Không cho test Act khi fixture chưa READY.
16. Mô tả rủi ro nếu job CI bị kill ngay sau khi backend đã COMMIT fixture nhưng trước khi gửi fixtureId về test runner.
17. Xây matrix ít nhất **20 test cases**, bắt buộc có: idempotent seed, cleanup 2 lần, tenant isolation, response lost, process death, photo leak, stale revision, fixed clock, timezone, parallel run.
18. Nêu cách đo leak rate và cleanup p95 latency mà **không log dữ liệu cá nhân, access tokens hoặc raw file bytes**.
19. Thử chạy **đảo thứ tự** và **parallel**; ghi acceptance criteria cho không chạm fixture worker khác.
20. Viết ADR ngắn: lựa chọn **in-memory database** cho domain/DAO tests, **file-backed database** cho migration/process-death tests và **test-only backend fixture API** cho API/E2E.

### 19.3. Bảng diễn biến để tự giải

| Mốc giả UTC | Sự kiện | Yêu cầu suy luận |
| --- | --- | --- |
| **14:00:00** | Seed CHK-330 rev 4 DRAFT, CHK-331 rev 2 LOCKED. | Kiểm invariant nào trước Act? |
| **14:00:10** | INSPECTOR-A nhấn Submit khi OFFLINE. | Local DB/outbox có gì? Server đã đổi chưa? |
| **14:00:20** | Network ONLINE, server COMMIT CHK-330 rev 5, drop response. | Local có thể nghĩ request thất bại dù backend đã commit? |
| **14:00:30** | Client retry cùng OP-SUBMIT-330. | Expected business side effect count? |
| **14:00:40** | Một upload worker đang đọc photo-330.jpg. | Có được xóa file ngay không? |
| **14:01:00** | Cleanup, sau đó post-verify. | Những tài nguyên nào phải biến mất? |

### 19.4. Gợi ý tự đối chiếu

- **Trước Act:** backend CHK-330 DRAFT rev 4, CHK-331 LOCKED rev 2; local cache đúng bản đã seed; outbox trống; token/account A có quyền; B không có quyền; file synthetic đúng 50 KiB và không có metadata nhạy cảm.
- **14:00:10:** local inspection có trạng thái `SUBMITTED_LOCAL_PENDING`, outbox đúng một operation; backend CHK-330 vẫn DRAFT rev 4 vì OFFLINE.
- **14:00:20:** server đã COMMIT CHK-330 SUBMITTED rev 5 dù HTTP response không tới. Client phải giữ operation, không tuyên bố server chắc chắn chưa thay đổi.
- **14:00:30:** retry **cùng operation ID** trả ALREADY_APPLIED; backend revision vẫn **5**, side effect count bằng 1, local outbox được ACK/dọn.
- **14:00:40:** phải stop/đợi worker đang giữ file trước khi dọn; xóa sớm gây lỗi read hoặc worker tái tạo tệp/metadata sau cleanup.
- **14:01:00:** không còn inspection/user/tenant/attachment/test sessions thuộc namespace; worker khác vẫn nguyên; local DB/files/cache và pending tasks thuộc test đã dọn.
- **Chạy song song:** hai workers không dùng cùng `fixtureId`, DB singleton, sandbox account hoặc permission-mutating device profile; namespace run+worker+case riêng.
- **Janitor:** nếu CI chết trước API cleanup, server registry và TTL/heartbeat cho phép dọn sau, không xóa resources không thuộc fixture.

### 19.5. Câu hỏi tự kiểm tra

1. Vì sao chạy test A trước B và chạy B trước A phải cho cùng kết quả hợp lệ?
2. Test fixture tĩnh, object factory và seeded backend data khác nhau ở đâu?
3. Vì sao global `@BeforeAll` tạo account chung dễ gây flakiness khi suite chạy song song?
4. Một `runId` được thiết kế thế nào để tránh va giữa pipeline hôm nay và hôm sau?
5. Khi retry seed sau HTTP timeout, vì sao phải giữ same idempotency key?
6. Nếu cùng idempotency key nhưng payload khác, backend nên phản hồi thế nào?
7. Cleanup 204 có chứng minh mọi object storage file đã bị xóa chưa?
8. Khi test process bị kill, `finally` có chắc được chạy không?
9. Vì sao cần TTL janitor và ownership registry?
10. Vì sao Room/SwiftData in-memory không đủ kiểm migration/process death?
11. Vì sao phải dọn WorkManager/background worker trước khi xóa DB?
12. Khi account A logout/B login, những storage surfaces nào phải reset/isolate?
13. Có nên dùng địa chỉ, ảnh hoặc access token khách hàng thật để fixture “giống production” hơn không?
14. Một `TestCoroutineScheduler` có điều khiển được Android OS scheduling mọi lúc không?
15. Vì sao fake network cần mô phỏng **server commit rồi response mất**, thay vì chỉ trả timeout?
16. Nếu cleanup gặp 403, có được coi là already clean không?
17. Nếu assertion fail và cleanup cũng fail, nên ghi hai lỗi như thế nào?
18. Vì sao test API authorization cần một **user thật trong sandbox** chứ không dùng token admin fixture?
19. Những metadata nào giúp post-verify xác nhận không còn resource của test?
20. Nên đặt tiêu chí PASS nào cho một suite có assertion xanh nhưng bị leak một file attachment?

## 20. Quan sát, cảnh báo và đo chất lượng cleanup

### 20.1. Đừng chỉ đo tỉ lệ assertions PASS

Một test-data platform nên giám sát:

| Chỉ số | Cách tính/đọc | Nguy cơ khi bỏ qua |
| --- | --- | --- |
| **Seed success rate** | Fixture READY / requests seed hợp lệ | Tests fail do setup, không phải logic app |
| **Idempotency conflict rate** | Same key + khác payload hoặc duplicate không mong muốn | Harness sinh ID sai hoặc retry hỏng |
| **Cleanup success rate** | CLEAN / fixtures đã đến giai đoạn cleanup | Leak tích lũy qua CI runs |
| **Remaining owned resources** | Số backend/file/queue items còn theo fixture | “204 rồi” nhưng vẫn còn orphan |
| **Cleanup latency p50/p95** | Thời gian từ cleanup requested đến post-verified CLEAN | Workers/attachment delete chậm |
| **Janitor recovery rate** | Leaked/stale fixtures do janitor dọn thành công | CI kill khiến tài nguyên tồn tại mãi |
| **Flaky rerun delta** | PASS/FAIL đổi theo seed/order trong cùng code | Dữ liệu phụ thuộc ngầm |
| **Parallel isolation violations** | Cross-namespace read/delete detected | Rủi ro dữ liệu lẫn giữa users/tests |
| **Fixture setup duration** | Thời gian tạo các dependencies | Bottleneck CI |
| **Synthetic data policy violations** | Raw PII/credential xuất hiện trong fixtures/artifacts | Rủi ro riêng tư và compliance |

Các metrics cần được thu **trên run/fixture metadata**, không lưu raw customer names, token, HTTP body hoặc file bytes. Khi cần điều tra, có thể lưu **opaque correlation IDs** được backend map trong môi trường quyền hạn chế.

### 20.2. Phân biệt cleanup attempt và verified CLEAN

~~~text
cleanup_requested_at = 09:00:40Z
cleanup_api_returned_at = 09:00:42Z
cleanup_async_finished_at = 09:00:44Z
post_verification_at = 09:00:45Z

API accepted latency = 2 seconds
verified cleanup latency = 5 seconds
~~~

Nếu product cleanup chạy async, **đừng đo latency chỉ đến lúc HTTP trả 202 Accepted** rồi công bố tài nguyên đã sạch. Tính latency đến lúc **post-verify absence** theo contract và ghi status khác nhau nếu cleanup chưa xong.

### 20.3. Điều kiện để pipeline được tính GREEN

Một pipeline chất lượng cần:

1. Chạy test assertions và ghi lỗi gốc.
2. Dọn fixture local và server theo namespace.
3. Post-verify ít nhất **những tài nguyên quan trọng** thuộc fixture không còn.
4. Không có **leak cấp nghiêm trọng** (PII, credential, production resource) hoặc isolation violation.
5. Nếu cleanup async, có trạng thái theo dõi chắc chắn và chính sách gate riêng; không đánh dấu CLEAN khi chưa chứng minh.
6. Test order/shard/retry không làm thay đổi kết quả logic ngoài những giới hạn đã công bố.

Không nhất thiết block mọi pipeline vì một artifact debug đã được lưu có retention hợp lệ; cần phân biệt **test artifacts được phép lưu** với **rò resources từ fixture**. Nhưng một test tạo dữ liệu backend không dọn được phải được báo rõ, không giấu trong “all tests passed”.

### 20.4. Post-verification query phải dùng ownership

Ví dụ SQL/pseudocode:

~~~sql
SELECT resource_type, COUNT(*) AS remaining
FROM test_fixture_resources
WHERE fixture_id = :fixtureId
  AND state NOT IN ('DELETED', 'EXPIRED')
GROUP BY resource_type;
~~~

Truy vấn registry chỉ là **một bằng chứng**. Nếu deletion job đã ghi `DELETED` nhưng object storage vẫn còn blob, cần kiểm external storage theo key đã biết hoặc có cleanup service báo **fully reconciled**. Không quét toàn bộ object bucket theo wildcard mơ hồ.

### 20.5. Lưu bằng chứng để tái tạo lỗi

Một failure record đủ hữu ích:

~~~json
{
  "runId": "ci1842",
  "workerId": "android3",
  "testCaseId": "offlineDelivery01",
  "fixtureVersion": 4,
  "randomSeed": 314159,
  "fakeClockUtc": "2026-12-10T09:00:00Z",
  "networkScript": "COMMIT_THEN_DROP_ACK",
  "androidApiLevel": 35,
  "assertionStatus": "FAIL",
  "cleanupStatus": "CLEAN",
  "remainingOwnedResources": 0,
  "errorCode": "OUTBOX_NOT_ACKED",
  "traceId": "opaque-test-trace"
}
~~~

Các số liệu là ví dụ schema, không phải kết quả test thật. **Không** ghi auth token, raw location, tên người dùng, dữ liệu ảnh hoặc private keys. Nếu cần app screenshot để debug, dùng tài khoản và dữ liệu synthetic, áp retention phù hợp.

### 20.6. Cách phát hiện flakiness do dữ liệu để lại

Một chuỗi thử nghiệm:

- **Run đơn lẻ:** 10 lần cùng seed/clock/namespace được reset.
- **Đảo thứ tự:** các tests A,B,C rồi C,B,A (mỗi test có fixture độc lập).
- **Song song:** hai CI shards với namespaces khác, cùng test logic.
- **Fault injection:** kill sau partial seed và sau DB COMMIT, xác minh janitor/retry.
- **Cleanup audit:** so sánh resource counts trước/sau từng test và cuối run.

Nếu chỉ lần chạy thứ hai fail, điều đầu tiên cần kiểm là **data leaked, pending workers, permissions/Keychain state, external caches** trước khi gắn nhãn “flaky timing”.

## 21. Quy trình triển khai chiến lược test data cho cả đội

### 21.1. Kiến trúc tối thiểu theo mức độ phức tạp

| Bối cảnh dự án | Gói giải pháp ban đầu | Khi nào nâng cấp |
| --- | --- | --- |
| App nhỏ, ít API | Factory + fake repositories + in-memory DB + per-test teardown | Khi có cross-process/offline sync hoặc API integration |
| App dùng Room/SwiftData/Core Data | DB factories, schema snapshot migration, clock/DI override | Khi tests bắt đầu ảnh hưởng file/worker/notification |
| App có backend nhiều tenant | Test-only seeder API + namespace + cleanup registry | Khi song song và có external side effects |
| Hệ thống mobile offline-first | Server/local double fixtures, outbox fault scripts, idempotent operations | Khi cần kiểm crash/network race thực |
| CI nhiều nền tảng/shards | Run/worker/case scoped registry, resource pool, janitor, leak metrics | Khi tester và pipeline cùng dùng staging |

Không nhất thiết đưa cả Testcontainers, remote device farm và một backend cleanup service phức tạp vào **mọi unit test**. Chọn công cụ đủ theo **tầng kiểm thử và rủi ro**, nhưng invariant “seed/cleanup ownership” vẫn giữ.

### 21.2. Chuyển một test phụ thuộc dữ liệu cũ thành test độc lập

Ví dụ test cũ:

~~~text
testViewOrder():
  open app
  login as hardcoded test@example.com
  open "last created order"
  assert status ASSIGNED
~~~

Vấn đề: “last created order” phụ thuộc những test khác hoặc người dùng staging. Cải tiến:

~~~text
testViewOrder():
  fixture = seedFixture(namespace=currentTest)
  try:
    login as fixture.driverA
    open fixture.jobAssignedId
    assert status ASSIGNED and revision 7
  finally:
    logout/reset app-local state
    cleanupFixture(fixture.id)
    verifyNoOwnedResources(fixture.id)
~~~

Nếu login test account có thể được cấp tạm bởi seeder, đừng ghi password hay auth token vào output; credential được lưu trong test harness secret store và rotate/revoke theo policy.

### 21.3. Thứ tự xây thư viện dữ liệu kiểm thử

1. **Định nghĩa domain contract:** entities, FK, status, version, owner/tenant, time.
2. **Factory thuần:** defaults hợp lệ, builder cho boundary/negative scenarios.
3. **Local test adapters:** Room/SwiftData/Core Data in-memory, temp files, fake clock/network.
4. **Fixture API server:** seed/cleanup có namespace, idempotency và environment isolation.
5. **Registry và TTL janitor:** chống leak khi kill process/CI cancellation.
6. **Scenario scripts:** offline→online, commit-then-drop-ACK, stale revision, retries.
7. **Parallel orchestration:** resource pools, worker IDs, device/profile ownership.
8. **Observability/QA:** cleanup post-verify, metrics và privacy review.

Không viết tất cả test trực tiếp gọi `DELETE FROM...` ở các schema tables rồi chỉ sau đó mới nghĩ đến quyền xóa. Cleanup API và ownership phải là một phần của **thiết kế fixture**, không phải bản vá cuối pipeline.

### 21.4. Definition of Done cho một test scenario

Một ca có thể được coi “ready for CI” khi:

- Có tên scenario, purpose, preconditions và expected result rõ.
- Dữ liệu được tạo từ fixture factory/API versioned, không phụ thuộc test khác.
- Dùng **IDs trả về từ seed**, không hardcode ID backend dùng chung.
- Có account/tenant authorization, time/network/locale config rõ.
- Có teardown cho DB/files/cache/workers và backend cleanup.
- Test fail/timeout không xóa dữ liệu của namespace khác.
- Cleanup idempotent và có TTL/janitor nếu external resources.
- Post-verify resource ownership và báo leak nếu xảy ra.
- Synthetic dữ liệu, không có production credentials.
- Test chạy lại cùng điều kiện và chạy parallel theo phạm vi được công bố.

### 21.5. Kiểm soát thay đổi fixture schema

Khi backend schema thêm một trường bắt buộc (ví dụ `deliveryZoneId`):

- Nâng **fixture schema version**.
- Factory tạo giá trị hợp lệ mới theo business contract.
- API seed validate version; không tự đoán giá trị khi chưa rõ.
- Cập nhật negative tests nơi trường vắng mặt là chủ đích.
- Cho test cũ fail với thông báo “fixture version unsupported” rõ, không tạo dữ liệu nửa hợp lệ.
- Migration tests phải dùng **snapshot version cũ**, không âm thầm update mọi golden file khiến mất coverage.

Một default quá thông minh có thể che regression: nếu production endpoint không còn chấp nhận thiếu deliveryZone, nhưng seeder luôn tự bổ sung deliveryZone, API contract test vẫn cần test **trường bị thiếu bị reject đúng**.

### 21.6. Phân quyền của runner, người vận hành và janitor

| Vai trò | Quyền tối thiểu |
| --- | --- |
| Unit test local | Không cần credential server. |
| API/E2E test runner | Tạo/xóa fixture thuộc run/namespace được cấp. |
| Test backend service | Tạo resources trong isolated project/database theo contract. |
| Janitor | Xóa expired **test-owned fixtures** có guard/lease/audit. |
| Human developer | Xem/redact logs, chạy cleanup có scope; không default super-admin production. |
| Production app | **Không biết** test-only seed/cleanup credentials/endpoints. |

Quyền seeder để tạo account/tenant trong test là một đặc quyền vận hành, không nên cấp cho ứng dụng release. Một dự án đa nền tảng Android/iOS có thể chia sẻ **domain fixture specification** nhưng vẫn cần platform-specific reset/permission/DB adapters.

## 22. Checklist tổng hợp và tài liệu tra cứu

### 22.1. Trước khi viết test

- [ ] Scenario nêu rõ **given/when/then**, tenant/account, status, revision và thời gian.
- [ ] Phân biệt đâu là data unit/fake, đâu là record DB thật và backend sandbox.
- [ ] Có fixture factory/builder dùng defaults hợp lệ, cho phép negative cases có chủ đích.
- [ ] Mọi ID có namespace không va giữa runs/workers, nhưng retries cùng operation giữ key ổn định.
- [ ] Dùng fixed UTC time, seeded random và locale/timezone rõ cho test/snapshot.
- [ ] Không dùng PII/ảnh/credentials/purchase tokens thật; có privacy check.
- [ ] Xác định những tác dụng phụ ngoài DB như file, notification, email, queue, analytics.
- [ ] Test preflight chứng minh đúng environment test, không thể seed production ngoài policy.

### 22.2. Android

- [ ] Room in-memory DB được tạo **per test**, close trong `@After/finally`.
- [ ] Migration/process-death tests dùng file-backed DB/version snapshots phù hợp.
- [ ] DataStore/Preferences/session/DI graph không rò state sang test khác.
- [ ] WorkManager test dùng test scheduler/driver hoặc fake, cleanup work theo tag/namespace.
- [ ] Camera/location/notification permissions được setup/reset theo OS và test runner.
- [ ] Đóng DB/file handles trước khi xóa; quản cả WAL/SHM/temporary files khi có.
- [ ] Test offline cache/outbox commit atomic, operation ID ổn định khi retry.
- [ ] Thử low-memory/process restart/force-stop với semantics riêng, không gộp tất cả thành “app killed”.
- [ ] Không đọc production token trong CI logs/Gradle test output.

### 22.3. iOS

- [ ] SwiftData `ModelContainer` memory-only per test khi iOS 17+ và đúng deployment target.
- [ ] Core Data `NSInMemoryStoreType` chờ store load xong, tuân actor/queue confinement.
- [ ] Migration tests dùng old persistent store snapshot thay vì in-memory only.
- [ ] XCTest `setUp/tearDown/defer` xử lý partial setup và cleanup errors.
- [ ] `UserDefaults` suite riêng và Keychain items đúng namespace/access group.
- [ ] File fixture trong unique temporary directory, cleanup chỉ xóa owned files.
- [ ] UI scene/navigation/permissions/locale/theme/font scale đã reset rõ.
- [ ] URLProtocol/network fake được reset; không để callback từ test cũ ảnh hưởng test mới.
- [ ] Trên simulator/thiết bị thật kiểm các khác biệt về iOS lifecycle, permissions và push/background.

### 22.4. Backend, namespace và cleanup

- [ ] Seed API test-only có auth, environment guard, idempotency key và payload fingerprint.
- [ ] Seeder lưu **fixtureId/runId/workerId/testCaseId**, owner metadata và danh sách resources.
- [ ] SQL unique/FK constraints, transaction và integrity checks áp dụng trên fixtures.
- [ ] Seed thất bại nửa chừng không trả READY; có rollback/compensation và retry.
- [ ] Cleanup API chỉ nhận exact fixture ID, xác minh owner; không wildcard hoặc global delete.
- [ ] Cleanup dừng/quiesce async jobs trước khi dọn attachment/DB records.
- [ ] Cleanup chạy lại an toàn; 404/403/503 được xử lý theo semantics cụ thể.
- [ ] Có **post-verification** cho DB/object storage/queue, không coi 202 Accepted là CLEAN.
- [ ] CI cancellation/worker crash vẫn có TTL janitor, lease/heartbeat, dead-letter và audit.
- [ ] Cleanup không xóa fixture còn active hoặc dữ liệu của worker khác.
- [ ] Production không triển khai hoặc không cho truy cập seed/cleanup API và không chứa test credentials.

### 22.5. Offline-first và kiểm soát bất đồng bộ

- [ ] Server và local cache có revision/status độc lập, được seed nhất quán.
- [ ] Outbox bắt đầu sạch trong happy path, có operation IDs ổn định.
- [ ] Test mất mạng/timeout/503/401/403/409 theo từng contract, không dùng sleep ngẫu nhiên.
- [ ] Có fault script **backend COMMIT rồi HTTP ACK mất**.
- [ ] Test concurrent/late responses không ghi đè revision mới bằng cũ.
- [ ] Job local và outbox được ghi atomically, sống qua process death khi cần.
- [ ] Có cách chặn pending callbacks khi teardown, không resurrect test resources.
- [ ] API server kiểm tenant/session thật, không dựa admin seeder credentials.
- [ ] External network, WorkManager/BGTaskScheduler/push không được giả luôn chạy đúng giờ.

### 22.6. CI và dấu hiệu hoàn tất

- [ ] Chạy một ca đơn lẻ hai lần với fixture reset cho kết quả tương đương.
- [ ] Đảo thứ tự tests không đổi kết quả mong đợi.
- [ ] Parallel workers không dùng chung mutable account/session/DB/OS permission state.
- [ ] Trong cùng run test retry dùng lại đúng idempotency key theo policy.
- [ ] Mỗi run có namespace mới để không va vào resources leaked từ run cũ.
- [ ] Assertion errors và cleanup errors được ghi riêng, không che nhau.
- [ ] Không còn tài nguyên test-owned sau cleanup; nếu chưa xong có trạng thái janitor theo dõi.
- [ ] Leak rate, cleanup p95 và seed failure được đo trên metadata đã giảm PII.
- [ ] Screenshot/log/trace artifacts có retention, không chứa token/PII thật.
- [ ] Test passes chỉ được công bố cùng trạng thái cleanup rõ, không nhầm “assert xanh” với “môi trường sạch”.

### 22.7. Tài liệu chính thức để kiểm theo phiên bản công cụ

Các chi tiết Room, WorkManager testing, SwiftData, XCTest và coroutine test scheduler có thể thay đổi theo SDK; khi triển khai, kiểm docs cho đúng **version của AndroidX/Kotlin/Swift/iOS target** và xác minh các snippet bằng build/test trong dự án riêng:

- [Android Developers — Test your app](https://developer.android.com/training/testing)
- [Android Developers — Test and debug your database](https://developer.android.com/training/data-storage/room/testing-db)
- [Android Developers — Room overview](https://developer.android.com/training/data-storage/room)
- [Android Developers — Test WorkManager](https://developer.android.com/develop/background-work/background-tasks/testing)
- [Android Developers — AndroidX Test](https://developer.android.com/training/testing/instrumented-tests)
- [Kotlinx Coroutines — kotlinx-coroutines-test](https://kotlinlang.org/api/kotlinx.coroutines/kotlinx-coroutines-test/)
- [Apple Developer — XCTest](https://developer.apple.com/documentation/xctest)
- [Apple Developer — SwiftData](https://developer.apple.com/documentation/swiftdata)
- [Apple Developer — Core Data](https://developer.apple.com/documentation/coredata)
- [Apple Developer — URLProtocol](https://developer.apple.com/documentation/foundation/urlprotocol)
- [Apple Developer — Testing and debugging](https://developer.apple.com/documentation/xcode/testing-and-debugging)

**Ghi nhớ:** Thiết kế dữ liệu kiểm thử đúng là thiết kế **một vòng đời sở hữu rõ ràng**, không phải viết vài lệnh INSERT/DELETE. Mỗi ca phải **tự seed trạng thái hợp lệ, cô lập bằng namespace, kiểm dữ liệu ở cả thiết bị và server, dọn các tác dụng phụ theo thứ tự, rồi post-verify kết quả CLEAN**. Với Android/iOS, Room/SwiftData/Keychain/DataStore/files/WorkManager/OS permissions là các bề mặt khác nhau cần phương án reset phù hợp; với backend chia sẻ phải có **idempotent fixture API, ownership registry, TTL janitor và bảo vệ tuyệt đối dữ liệu production**. Một bài test đáng tin là bài có thể **chạy riêng, chạy lại, chạy đảo thứ tự và chạy song song** mà không phụ thuộc dữ liệu do người khác để lại — kể cả khi một lần chạy trước đã thất bại hoặc bị kết thúc giữa chừng.





