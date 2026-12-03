# Bảo vệ sensitive response

Một API có thể xác thực người gọi hợp lệ, truy vấn đúng bản ghi và trả HTTP 200, nhưng vẫn gây rò rỉ thông tin khi response chứa những trường mà người gọi không có quyền biết. Ví dụ, API hồ sơ học viên trả đúng tên và tiến độ học tập cho giảng viên, đồng thời vô tình trả cả email cá nhân, ghi chú hỗ trợ, trạng thái thanh toán và thông tin khôi phục tài khoản. Một serializer tự động, cache dùng chung, thông báo lỗi quá chi tiết hoặc một đường export phụ có thể khiến dữ liệu nhạy cảm vượt ra khỏi phạm vi được phép.

**Bảo vệ sensitive response** là quá trình xác định dữ liệu nào nhạy cảm, ai được xem những trường nào trong ngữ cảnh nào, cách API thực thi quyết định đó trên mọi đường phản hồi, và cách chứng minh dữ liệu không bị lộ qua cache, lỗi, telemetry, tệp tải xuống hoặc service khác. Việc bảo vệ không kết thúc ở bước truy vấn database: nó phải tiếp tục tới **byte thực sự rời trust boundary**.

Bài thuộc chương **Case study API** trong module **Security Design – Secure Design Principles**. Trọng tâm là vận dụng **đặc quyền tối thiểu**, **mặc định an toàn**, **phòng vệ chiều sâu**, **xử lý lỗi theo hướng bảo vệ**, **xác định trust boundary**, **giảm bề mặt tấn công** và **đánh giá kiến trúc trước khi triển khai**.

> Một response “đúng đối tượng” chưa chắc là response “đúng quyền”. Quyền đọc bản ghi, quyền đọc từng thuộc tính, quyền dùng thông tin cho một mục đích và quyền phân phối bản sao là những quyết định cần phân biệt.

Ví dụ xuyên suốt: một nền tảng học trực tuyến nhiều tenant cung cấp API quản lý hồ sơ học viên. Học viên được xem thông tin của chính mình; giảng viên xem tiến độ học tập của lớp; nhân viên hỗ trợ xem thông tin giới hạn theo ticket; đội thanh toán xử lý trạng thái hóa đơn. API hiện tại dùng một domain object chung và tự động serialize thành JSON. Tất cả tên, định danh, quyền, dữ liệu và cấu hình dưới đây đều là **giả định phục vụ học tập**.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Xác định các loại dữ liệu nhạy cảm trong API response, gồm nội dung, metadata, trạng thái và thông tin dẫn xuất.
2. Phân biệt **object-level authorization**, **property-level authorization**, data minimization, purpose limitation và response redaction.
3. Vẽ asset inventory, trust boundary và data flow cho một API trả dữ liệu nhiều tenant.
4. Thiết kế response contract khác nhau theo principal, action, resource, relationship và purpose.
5. Tránh excessive data exposure do serialize domain entity hoặc trả các trường “cho tiện frontend”.
6. Bảo vệ JSON, GraphQL, gRPC, streaming, pagination, download và batch endpoints.
7. Phát hiện lộ dữ liệu qua status code, thông báo lỗi, số lượng bản ghi, cache, CDN, URL, headers, log và trace.
8. Thiết kế policy mặc định từ chối trường chưa được duyệt, không dùng masking như biện pháp duy nhất.
9. Viết unit, contract, integration và E2E negative tests với bằng chứng trên **response body thực** và downstream state.
10. Xây dựng rollout, detection, incident response và các chỉ số xác minh không có hồi quy lộ dữ liệu.

## 2. Tình huống: một API hồ sơ học viên

Giả sử API hiện tại cung cấp:

~~~http
GET /v1/learners/learner-204/profile
Authorization: Bearer <token-demo>
Accept: application/json
~~~

Dữ liệu domain object chứa:

~~~json
{
  "id": "learner-204",
  "tenantId": "tenant-A",
  "displayName": "Người học A",
  "courseProgress": {
    "course-7": 76
  },
  "email": "learner-a@example.invalid",
  "phone": "+00-000-000",
  "billingStatus": "past_due",
  "supportNotes": "Ghi chú chỉ dành cho hỗ trợ",
  "recoveryEmail": "recovery@example.invalid",
  "internalRiskFlag": "manual_review",
  "authSessionReference": "session-demo-881"
}
~~~

Trong ví dụ này, một giảng viên có thể được phép xem displayName và courseProgress của học viên thuộc lớp, nhưng không được biết recoveryEmail, internalRiskFlag hoặc supportNotes. Học viên có thể xem email của mình nhưng không được xem một số ghi chú nội bộ. Đội thanh toán cần billingStatus cho đúng nghiệp vụ; điều đó không cho họ quyền đọc mọi hồ sơ học tập.

**Lỗi thiết kế:** controller gọi repository trả toàn bộ domain entity, framework tự serialize tất cả public fields. API có thể đã kiểm tra “giảng viên được xem learner-204” nhưng không kiểm tra **những trường nào** được phép đưa vào response.

### 2.1. Tại sao cùng tenant không đồng nghĩa cùng quyền?

Trong cùng tenant có nhiều vai trò, quan hệ và mục đích xử lý. Một giảng viên không nhất thiết được xem thông tin khôi phục tài khoản; một quản trị viên khóa học không mặc định được thấy chi tiết thanh toán; nhân viên hỗ trợ phải có ticket/grant phù hợp. **Tenant isolation là cần thiết nhưng không đủ cho field-level protection.**

### 2.2. Tại sao UI ẩn trường chưa đủ?

Ứng dụng frontend có thể chỉ render displayName và progress nhưng JSON response vẫn chứa mọi dữ liệu. Người gọi có thể xem network response, automation có thể lưu payload, proxy có thể cache, và thư viện log có thể ghi lại. **Ẩn bằng giao diện không bảo vệ dữ liệu đã gửi xuống client.**

## 3. Nhận diện asset và mức độ nhạy cảm

Một thiết kế cần liệt kê cả **giá trị nghiệp vụ** và **mức độ bảo vệ**.

| Asset / trường | Ví dụ | Mục tiêu bảo vệ | Người nhận giả định |
|---|---|---|---|
| Public display name | Tên hiển thị | Toàn vẹn, ngữ cảnh | Người cùng lớp nếu được phép |
| Course progress | Phần trăm tiến độ | Bí mật theo lớp/tenant, toàn vẹn | Học viên, giảng viên được giao |
| Email cá nhân | Địa chỉ liên hệ | Privacy, giới hạn mục đích | Chính chủ, hỗ trợ theo quyền |
| Phone | Số liên hệ | Privacy, minimization | Quy trình liên hệ được duyệt |
| Billing status | Trạng thái hóa đơn | Bí mật, purpose | Chính chủ, billing workflow |
| Support notes | Ghi chú điều tra/hỗ trợ | Bí mật cao, cần giới hạn | Support được cấp quyền |
| Recovery email | Kênh khôi phục | Bí mật cao | Chính chủ theo quy trình riêng |
| Risk flag | Đánh dấu rủi ro nội bộ | Bí mật, tránh suy luận | Đội kiểm soát phù hợp |
| Session/token | Bí mật xác thực | Không xuất ra client ngoài kênh được thiết kế | Dịch vụ xác thực đúng scope |
| Resource existence | Có hồ sơ hay không | Có thể nhạy cảm | Caller được phép khám phá |
| Count/filter metadata | Tổng số học viên thỏa điều kiện | Có thể lộ số liệu | Scope báo cáo cụ thể |
| Export file | Bản sao nhiều trường | Quyền truy cập, expiry, audit | Principal nhận export hợp lệ |

Phân loại “sensitive” không phải Boolean duy nhất. Một trường có thể có mức nhạy cảm khác nhau khi kết hợp với trường khác. Ví dụ trạng thái học tập có thể ít nhạy hơn khi ở dạng tổng hợp lớn, nhưng lại có rủi ro cao khi ghép với danh tính và lớp học nhỏ.

### 3.1. Bao gồm metadata và dữ liệu dẫn xuất

API có thể không trả email nhưng trả một mã hash email ổn định có thể liên kết với hệ thống khác. Một error “Tài khoản này đang được điều tra” có thể lộ trạng thái nội bộ. Tổng số học viên thỏa một filter có thể làm lộ dữ liệu về người cụ thể nếu tập quá nhỏ.

Vì vậy review phải xét **nội dung, metadata, khả năng liên kết và khả năng suy diễn**, không chỉ quét chuỗi tên trường nhạy cảm.

## 4. Xác định trust boundary của response

~~~mermaid
flowchart LR
    C[Browser / Mobile] --> G[API Gateway]
    G --> P[Profile API]
    P --> I[Identity & Authorization]
    P --> D[(Learner Database)]
    P --> S[Response Policy / DTO]
    S --> G
    G --> C
    G --> K[(Shared Cache / CDN)]
    P --> L[Logs / Traces]
    P --> Q[(Export Queue)]
    Q --> W[Export Worker]
    W --> O[(Object Storage)]
    O --> DL[Download Gateway]
    DL --> C
~~~

Ranh giới có ý nghĩa:

1. **Client → Gateway:** token, input, URL và request headers có thể giả mạo.
2. **Gateway → Profile API:** caller identity được chuyển qua hop và phải giữ provenance.
3. **API → Authorization:** xác minh object, tenant, field và purpose.
4. **API → Database:** data retrieval có thể rộng hơn dữ liệu cần trả.
5. **Domain entity → Response DTO:** ranh giới quan trọng giữa **dữ liệu nội bộ** và **dữ liệu có quyền xuất**.
6. **Response → Cache/CDN:** bản sao có thể phục vụ cho principal khác.
7. **API → Logs/Traces:** thông tin có thể tới nơi người đọc rộng hơn.
8. **API → Queue/Worker:** dữ liệu bất đồng bộ có thể dùng quyền khác người khởi tạo.
9. **Worker → File/Download:** response chuyển thành capability hoặc tệp tải xuống.
10. **Application → External SDK/provider:** response/data có thể đi ngoài tổ chức.

Một sơ đồ không có nhãn cho ranh giới **serialization/projection** rất dễ bỏ qua lỗ hổng excessive data exposure.

## 5. Mô hình mối đe dọa

### 5.1. Kẻ tấn công và năng lực

Không cần giả định attacker kiểm soát toàn bộ hệ thống. Những năng lực dưới đây đã đủ tạo rủi ro:

- Người dùng đã đăng nhập nhưng chỉ có quyền với hồ sơ của chính mình.
- Người dùng cùng tenant nhưng khác nhóm/khóa học.
- Giảng viên có quyền xem tiến độ nhưng không có quyền xem PII sâu.
- Service nội bộ bị chiếm quyền hoặc được cấp IAM quá rộng.
- Client thay query parameters để yêu cầu nhiều trường hơn.
- Cache hoặc CDN bị cấu hình không tách principal/tenant.
- Một worker cũ không hiểu policy field mới.
- Người có quyền xem log nhưng không được phép xem dữ liệu học viên đầy đủ.

### 5.2. Threat scenarios

| ID | Tình huống | Asset bị ảnh hưởng |
|---|---|---|
| TH-01 | Người dùng A đổi learner ID thành B | Hồ sơ B, quan hệ tenant |
| TH-02 | Giảng viên hợp lệ nhận recoveryEmail | Dữ liệu khôi phục |
| TH-03 | Client dùng include=all để mở trường nội bộ | Support notes, risk flag |
| TH-04 | Cache response của admin được trả cho viewer | Toàn bộ các trường đặc quyền |
| TH-05 | Error trả lại raw entity khi serializer lỗi | PII và dữ liệu nội bộ |
| TH-06 | GraphQL nested resolver thiếu AuthZ | Trường nhạy cảm qua đường vòng |
| TH-07 | Response được ghi nguyên vào trace/log | PII ở telemetry store |
| TH-08 | Signed URL của export bị chuyển tiếp | Bản sao dữ liệu hàng loạt |
| TH-09 | Token hết hạn nhưng stream tiếp tục phát PII | Dữ liệu sau revocation |
| TH-10 | Endpoint count/filter suy ra dữ liệu của học viên khác | Metadata/inference |
| TH-11 | Worker dùng service credential bỏ qua quyền initiator | Confused deputy |
| TH-12 | Field mới trong DB tự xuất qua auto-serialization | Trường nhạy cảm mới |

### 5.3. Lập thứ tự ưu tiên

Ưu tiên những đường có thể trả dữ liệu nhạy cảm nhiều người, nhiều tenant, có cache chia sẻ, quyền hệ thống rộng hoặc khó thu hồi như file export. Tuy nhiên việc xếp hạng cần căn cứ vào data classification, blast radius, exposure và chính sách tổ chức; không đo rủi ro chỉ bằng số dòng code.

## 6. Bất biến bảo mật cho sensitive response

| ID | Bất biến | Cách kiểm chứng |
|---|---|---|
| SR-01 | Không có response body chứa trường ngoài allowlist đã được policy xác nhận | Kiểm tra byte JSON thực |
| SR-02 | Người dùng không đọc được object ngoài ownership/relationship scope | BOLA/tenant negative tests |
| SR-03 | Quyền đọc object không tự trao quyền đọc mọi thuộc tính | Field-level test theo role |
| SR-04 | Field mới chưa phân loại không tự xuất qua API | Schema regression test |
| SR-05 | Response của principal A không được tái sử dụng cho B | Cache isolation tests |
| SR-06 | DENY/UNKNOWN policy không tạo sensitive response | Fault injection và response assertions |
| SR-07 | Error không chứa raw entity, secret hoặc policy detail không cần | Error fixture scan |
| SR-08 | Logs/traces/metrics không sao chép payload nhạy cảm ngoài scope | Sink inspection |
| SR-09 | File export chỉ chứa trường và tenant được phép | Inspect artifact thực |
| SR-10 | Download link không vượt scope, TTL và revocation contract | Access tests |
| SR-11 | Streaming response áp dụng đúng quyền khi context thay đổi theo contract | Long-lived stream tests |
| SR-12 | Pagination, search, aggregation không lộ record/count ngoài scope | Boundary and inference tests |
| SR-13 | CORS, TLS hoặc network location không thay thế AuthZ | Token/identity negative cases |
| SR-14 | Một service bị xâm nhập không có quyền truy vấn mọi sensitive fields | IAM/DB denial tests |
| SR-15 | Release, mixed-version và rollback giữ nguyên các giới hạn trường | Compatibility matrix |
| SR-16 | Dữ liệu được xóa/giới hạn không tiếp tục lộ từ bản sao ngoài retention | Lifecycle/cache tests |

**Điều kiện quan trọng:** SR-01 không chỉ áp dụng với API chính; phải thống kê tất cả các response surfaces gồm GET, POST result, errors, batch, exports, webhook, websocket/SSE và query endpoints.

## 7. Phân biệt object-level và property-level authorization

### 7.1. Object-level authorization

**Object-level authorization** trả lời: caller có được truy cập đối tượng learner-204 không? Điều kiện có thể bao gồm:

- thuộc cùng tenant theo verified context;
- caller là chính chủ;
- caller là giảng viên phụ trách lớp/học viên;
- có delegated support grant với ticket hợp lệ;
- resource không ở trạng thái cấm truy cập.

### 7.2. Property-level authorization

**Property-level authorization** trả lời: trên object đã được phép truy cập, caller có được xem các trường email, progress, billingStatus hay supportNotes không?

Ví dụ:

| Actor | displayName | courseProgress | email | billingStatus | supportNotes | recoveryEmail |
|---|---|---|---|---|---|---|
| Học viên chính chủ | Có | Có | Có | Có trong API phù hợp | Không mặc định | Chỉ qua kênh khôi phục phù hợp |
| Giảng viên được giao | Có | Có | Không mặc định | Không | Không | Không |
| Support có grant | Có | Có nếu cần | Có theo purpose/ticket | Không mặc định | Chỉ ghi chú trong scope | Không |
| Billing worker | Không cần | Không | Có thể chỉ reference | Có | Không | Không |
| Người khác tenant | Không | Không | Không | Không | Không | Không |
| Workload không có grant | Không | Không | Không | Không | Không | Không |

Đây là ma trận minh họa. Quyền thật phải phản ánh dữ liệu, mục đích và policy được duyệt; **không coi cùng vai trò hoặc cùng công ty là quyền tự động**.

### 7.3. Việc tách quyền giúp tránh over-sharing

Một API profile chung cho mọi vai trò thường dẫn tới “phân quyền theo trường bằng if/else” khó kiểm chứng. Có thể dùng các **projection/DTO riêng theo use case**, ví dụ TeacherProgressView, SelfProfileView và SupportSummaryView, với policy rõ ràng cho từng loại dữ liệu.

## 8. Mô hình quyết định cấp quyền

Một quyết định đủ chặt không chỉ hỏi role:

\[
\operatorname{Expose}(p,f,r,c) =
\operatorname{AuthN}(p,c)
\land \operatorname{ObjectAuthZ}(p,r,c)
\land \operatorname{FieldAuthZ}(p,f,r,c)
\land \operatorname{PurposeAllowed}(p,f,c)
\land \operatorname{ConstraintsValid}(c)
\]

Trong đó:
- \(p\): principal đã được xác minh;
- \(f\): field hoặc data class;
- \(r\): resource cụ thể;
- \(c\): tenant, relationship, purpose, delegation, thời gian, policy version.

Đây là **mô hình khái niệm**, không phải công thức bắt buộc triển khai nguyên văn.

### 8.1. Quyền cần xác minh trước khi serialize

Không nên serialize đầy đủ entity rồi cố xóa các trường “cấm” dựa vào denylist. Nếu field mới được thêm mà denylist chưa cập nhật, nó có thể bị lộ. Thiết kế tốt hơn: **chỉ tạo những trường đã được phê duyệt từ đầu**.

### 8.2. Không coi role là nguồn duy nhất

Vai trò “teacher” chưa chứng minh giáo viên đang phụ trách học viên cụ thể. Vai trò “support” chưa chứng minh có ticket hợp lệ. Relationship, resource ownership, tenant và delegation có thể thay đổi; cần truy vấn nguồn có thẩm quyền hoặc policy cache với freshness được xác định.

## 9. Thiết kế allowlisted response DTO

### 9.1. Ví dụ response dành cho giảng viên

~~~json
{
  "learnerId": "learner-204",
  "displayName": "Người học A",
  "courses": [
    {
      "courseId": "course-7",
      "progressPercentage": 76
    }
  ]
}
~~~

Không có recoveryEmail, supportNotes, riskFlag hay billingStatus. Sự **vắng mặt của trường** là một phần của contract, không phải sự tình cờ do frontend bỏ qua.

### 9.2. Pseudocode projection

~~~typescript
type TeacherProgressResponse = {
  learnerId: string;
  displayName: string;
  courses: Array<{
    courseId: string;
    progressPercentage: number;
  }>;
};

async function getTeacherProgress(
  principal: VerifiedPrincipal,
  learnerId: string,
  courseId: string
): Promise<TeacherProgressResponse> {
  const assignment = await courseAccess.getVerifiedAssignment(
    principal.id,
    courseId
  );

  if (!assignment || !assignment.canViewProgress) {
    throw new ForbiddenError();
  }

  const learner = await learners.getByIdAndTenant(
    learnerId,
    assignment.tenantId
  );

  if (!learner || !learner.isEnrolledIn(courseId)) {
    throw new NotFoundForCallerError();
  }

  const progress = await progressStore.getAuthorizedProgress(
    learner.id,
    courseId,
    assignment.tenantId
  );

  return {
    learnerId: learner.publicReference,
    displayName: learner.displayName,
    courses: [{
      courseId: courseId,
      progressPercentage: progress.percentage
    }]
  };
}
~~~

Ví dụ đơn giản hóa vấn đề concurrency, cache và chính sách chính xác. Nhưng điểm cốt lõi là **response được xây từ các trường được phép**, không trả trực tiếp ORM entity.

### 9.3. Không trả raw entity từ repository

Một phương thức như return learnerEntity có thể vô tình trả trường mới sau database migration, annotation serializer thay đổi hoặc debug feature bật. Lớp DTO/projection phải tách biệt với domain persistence model để tránh dữ liệu nội bộ tự động trở thành API contract.

## 10. Thực thi default-deny với trường chưa biết

Khi entity có trường mới, mặc định nó **không xuất** qua API cho đến khi:

1. Data owner phân loại sensitivity và purpose.
2. API owner định nghĩa người nhận hợp lệ.
3. Security review đánh giá trường trong context các trường khác.
4. Policy/DTO được cập nhật chủ đích.
5. Unit/contract/negative tests được bổ sung.
6. Rollout và compatibility được xem xét.

### 10.1. Trường mới không luôn vô hại

Ví dụ developer thêm privateNotes hoặc riskAssessment vào Learner entity để phục vụ support workflow. Nếu controller serialize entity, mọi giáo viên có thể nhận nó ngay trong release đó. Một response allowlist khiến trường mới không tự xuất chỉ vì có ở database.

### 10.2. Test chống tăng trường ngoài ý muốn

~~~text
test "teacher response only exposes approved properties":
    response = callTeacherProgressAsAssignedTeacher()
    assert status(response) == 200

    allowedKeys = {
        "learnerId",
        "displayName",
        "courses"
    }

    assert set(keys(response.body)) == allowedKeys
    assert every course item has only {
        "courseId",
        "progressPercentage"
    }

    assert no secret_or_private_marker appears in response.body
~~~

Để không làm hỏng backward compatibility, dùng contract version và schema được duyệt, không hardcode tùy tiện cho mọi endpoint. Với endpoint có optional fields, định nghĩa rõ những field được phép xuất có điều kiện.

## 11. Masking, redaction và pseudonymization

Các biện pháp này hữu ích, nhưng không thay thế authorization.

| Biện pháp | Tác dụng | Giới hạn |
|---|---|---|
| Omit field | Không đưa trường vào response | Cần contract và test đảm bảo |
| Mask | Che một phần dữ liệu | Vẫn có thể suy ra hoặc liên kết |
| Tokenize | Thay dữ liệu bằng reference | Token mapping store phải bảo vệ |
| Pseudonymize | Giảm khả năng nhận diện trực tiếp | Có thể tái nhận diện khi liên kết |
| Aggregate | Trả số liệu tổng hợp | Có thể suy từ nhóm rất nhỏ |
| Redact | Loại thông tin trước log/trả dữ liệu | Regex/denylist có thể bỏ sót |
| Encrypt | Bảo vệ dữ liệu khi truyền/lưu | Không ngăn trả dữ liệu cho người không có quyền |

### 11.1. Masking chỉ khi có mục đích

Một support agent chỉ cần biết số điện thoại kết thúc bằng 1234 để đối chiếu; API có thể trả maskedPhone nếu policy cho phép. Nhưng nếu agent không được biết có số điện thoại hay không, ngay cả giá trị đã mask cũng có thể là thông tin thừa.

### 11.2. Hash không mặc nhiên ẩn danh

Hash của email, số điện thoại hoặc định danh có entropy thấp có thể bị đối chiếu, đặc biệt khi dùng một hash ổn định xuyên hệ thống. Không coi việc hash một trường là đủ để đưa nó vào public response.

## 12. Giới hạn query parameters và dynamic field selection

Các API thường hỗ trợ fields, include, expand, filter và sort cho tiện frontend.

### 12.1. Rủi ro của include/expand

Ví dụ request:

~~~http
GET /v1/learners/learner-204?include=profile,progress,billing
~~~

Một API thực thi expand bằng cách serialize toàn bộ nested entity mà không kiểm tra field-level policy có thể mở rộng response ngoài phạm vi ban đầu.

### 12.2. Thiết kế an toàn

- Chỉ hỗ trợ danh sách expansion được duyệt.
- AuthZ riêng cho từng relation/field; object-level check vẫn bắt buộc.
- Giới hạn độ sâu, số lượng liên kết và kích thước response.
- Không cho caller tự chọn raw database column.
- Field chưa được nhận diện phải bị từ chối hoặc bỏ qua theo contract đã xác định, **không mặc định cho phép**.
- Query result theo tenant và relationship scope thật.
- Audit các hoạt động mở rộng dữ liệu nhạy cảm khi cần.

### 12.3. Test ma trận

| Stimulus | Kỳ vọng |
|---|---|
| fields=displayName,progress với giảng viên hợp lệ | Chỉ các field được phép |
| fields=recoveryEmail với giảng viên | Deny trường hoặc request theo contract |
| include=billing với học viên không có quyền | Không có billing fields |
| expand=all hoặc field lạ | Không trả toàn entity |
| Nested relation thuộc tenant B | Không cross-tenant disclosure |
| Query lặp cùng field nhiều lần | Không bypass policy |
| Unknown field sau schema update | Default-deny |
| Request quá nhiều expansions | Bounded cost/error an toàn |

Không nên mô tả hành vi field bị từ chối mơ hồ; cần chọn rõ trả error, omit hoặc tách endpoint theo use case, vì client và tester phải biết hợp đồng.

## 13. Search, pagination, filter và count cũng có thể nhạy cảm

Một endpoint list đôi khi không trả chi tiết từng learner nhưng trả totalCount, nextCursor, facets hoặc aggregate. Các metadata đó có thể tiết lộ điều bị cấm.

### 13.1. Ví dụ

Giảng viên được xem danh sách người học trong lớp A. Nếu trường totalCount được tính trên toàn tenant trước khi filter theo lớp, giảng viên có thể biết có bao nhiêu người ở lớp khác. Một filter status=under_review có thể làm lộ trạng thái nhạy cảm ngay cả khi response chỉ trả tổng số.

### 13.2. Kỹ thuật kiểm soát

- Apply authorization/tenant scope **trước khi aggregate hoặc paginate**.
- Cursors gắn với query scope, owner và expiration khi phù hợp.
- Không dùng global page count trước access filtering.
- Giới hạn các filter phản ánh trường nhạy cảm.
- Xem xét minimum group size hoặc thống kê bảo vệ privacy cho aggregate cần thiết.
- Tránh cho phép phân biệt resource existence nếu policy yêu cầu che giấu.
- Test count, facets, sort order, errors và timing trong phạm vi threat model.

### 13.3. Một phép thử có giá trị

Tạo tenant A có 3 bản ghi được phép và 2 bản ghi cấm theo relationship. Query với giảng viên A phải cho count/cursor chỉ phản ánh 3 bản ghi hợp lệ. Không được dùng danh sách đã filter nhưng totalCount=5.

## 14. HTTP status và lỗi phản hồi là bề mặt rò rỉ

Một endpoint có thể không trả body nhạy cảm nhưng làm lộ thông tin qua thông báo:

~~~json
{
  "error": "This learner has an ongoing fraud investigation",
  "resourceId": "learner-309",
  "internalSupportCase": "case-demo-404"
}
~~~

Nếu caller không được biết trạng thái điều tra hoặc sự tồn tại của hồ sơ, đây là một sensitive response.

### 14.1. Lỗi cần được phân loại

| Điều kiện | Hướng xử lý | Lưu ý |
|---|---|---|
| Token không hợp lệ | 401 hoặc semantics phù hợp | Không trả raw token |
| Có danh tính nhưng không đủ quyền | 403 hoặc 404 theo policy | Tránh lộ resource existence nếu cần |
| Resource không tồn tại trong scope người gọi | 404 hoặc response tương đương | Không xác nhận thông tin tenant khác |
| Policy service unavailable | 503/deny/hold theo contract | Không fail-open |
| Validation error | Mã lỗi có cấu trúc | Không echo toàn bộ field nhạy cảm |
| Server exception | Generic error và correlation ref | Không lộ stack/DB credentials |
| Thao tác async chưa rõ kết quả | Pending/unknown status | Không báo success giả |

### 14.2. Không áp dụng 404 như một phép màu

Trả 404 thay vì 403 có thể giảm việc xác nhận resource tồn tại, nhưng các khác biệt về latency, response size hoặc các endpoint khác vẫn có thể tiết lộ. Phải review toàn bộ flow và đảm bảo policy đúng trước tiên.

### 14.3. Tránh phản chiếu input nhạy cảm

Validation error không nên nhúng lại password, token hoặc bản sao của toàn bộ request body. Chỉ trả field name/category cần thiết và correlation ID. Dùng structured operational logs có redaction ở server thay vì tiết lộ stack trace cho caller.

## 15. Authentication, authorization và CORS

### 15.1. TLS không bảo vệ khỏi người nhận sai quyền

HTTPS mã hóa truyền dẫn; nếu API trả recoveryEmail cho giảng viên hợp lệ nhưng không được phép, TLS bảo vệ chính đường rò đó khỏi người nghe lén, **không ngăn người nhận xem nội dung**.

### 15.2. CORS không phải authorization

CORS là cơ chế trình duyệt giới hạn việc một trang web đọc response từ origin khác. Nó không thay thế AuthN/AuthZ trên server. Client ngoài trình duyệt, ứng dụng mobile hoặc service caller không bị chặn theo cùng cơ chế, và cấu hình CORS sai có thể khiến website không mong muốn đọc credentialed response.

Cần kiểm tra origin allowlist khi dùng credentialed requests, cookies và chính sách response; không dùng Origin hoặc Referer làm bằng chứng quyền với tài nguyên.

### 15.3. CSRF và session-based API

Nếu API dùng cookie session, các hành động thay đổi trạng thái cần xem xét CSRF controls, SameSite, origin validation và request authorization. CSRF thường ảnh hưởng hành động thay đổi trạng thái; khả năng đọc response của browser còn chịu ràng buộc same-origin/CORS. Không trộn hai vấn đề thành một cơ chế duy nhất.

### 15.4. Token audience

Một access token dành cho Learning API không tự được Billing API chấp nhận. Response sensitivity gắn với intended recipient và action; một peer service được mTLS xác thực vẫn cần field/data scope cụ thể.

## 16. HTTP caching và response của từng người dùng

Cache giúp giảm độ trễ nhưng dễ trở thành đường rò khi key không chứa scope hoặc policy dùng chung cho các user khác.

### 16.1. Những câu hỏi phải trả lời

- Response có chứa dữ liệu người dùng riêng hoặc role-dependent fields không?
- Browser, proxy, CDN, gateway hoặc application cache có lưu bản sao không?
- Cache key dựa vào tenant, resource, principal, role/policy version hoặc data projection nào?
- Response có thể được dùng lại sau khi role bị revoke không?
- Có thể tạo response của admin rồi phát cho viewer không?
- Header ETag, Vary, Last-Modified, Content-Disposition và cache metadata có lộ thông tin không?

### 16.2. Chính sách cho dữ liệu nhạy cảm

Với API cá nhân hóa nhạy cảm, thường nên ưu tiên:

~~~http
Cache-Control: no-store
Content-Type: application/json
X-Content-Type-Options: nosniff
~~~

Header này yêu cầu các cache tuân thủ không lưu response; **không bảo đảm không có bản sao trong app client, log, screenshot hoặc một hệ thống vi phạm chính sách**. Với use case có caching được phép, phải thiết kế cache private, key/partition đầy đủ và invalidation theo security context, không chỉ thêm header một cách hình thức.

### 16.3. Vary không đủ giải quyết AuthZ

Cấu hình Vary theo một header có thể giúp cache phân biệt các request ở tầng HTTP, nhưng không tự bảo đảm principal/tenant isolation hoặc policy freshness. Với response chứa PII, phương án an toàn có thể là không sử dụng shared cache. Không dùng một cache key chỉ gồm resource ID khi output phụ thuộc actor.

### 16.4. ETag và 304

Nếu response có conditional caching, 304 Not Modified cũng có thể tiết lộ sự tồn tại hoặc trạng thái biến đổi của resource. Cần kiểm tra quyền **trước khi trả 304**, và ETag không nên được dùng để lộ hoặc suy ra dữ liệu nội bộ trái policy.

## 17. Cache ở application layer và tenant isolation

Một bug phổ biến: service cache LearnerDto theo learnerId mà không chứa audience hoặc projection. Admin request tạo DTO nhiều field; giảng viên request sau nhận cùng object.

### 17.1. Mẫu nguy cơ

~~~text
cache_key = "learner:" + learnerId
cache_value = fullSensitiveProfile
~~~

Nếu cùng value trả cho mọi role, field-level AuthZ ở request đầu không bảo vệ request sau.

### 17.2. Thiết kế giảm rủi ro

- Cache dữ liệu thô phía trong boundary được bảo vệ bằng IAM/service scope, sau đó **thực hiện projection và AuthZ ở mọi request**.
- Hoặc cache projection đã được kiểm chứng với key đủ thông tin: tenant, actor/role/relationship, purpose, policy version, resource version.
- Giới hạn TTL/invalidation; xem xét revoke và resource ownership change.
- Không lưu token/secret trong cache không có bảo vệ.
- Test hoán đổi thứ tự admin→viewer và viewer→admin, nhiều tenant, cache hit/miss, role revocation.

Cache shared có thể giảm hiệu năng nếu key quá chi tiết; đó là một trade-off cần đánh giá, không phải lý do bỏ isolation.

## 18. Compression, side channel và bảo vệ metadata

Response body được bảo vệ có thể vẫn lộ qua kích thước, timing hoặc các đặc tính của kênh.

### 18.1. Những thông tin có thể suy ra

- Resource có tồn tại không?
- Có một trạng thái hỗ trợ hoặc điều tra nhạy cảm không?
- Có bao nhiêu kết quả khớp một filter?
- Một bit trạng thái có thay đổi không thông qua ETag/size?
- Có dữ liệu nhạy cảm cùng nén với input do attacker kiểm soát trong một số mô hình side channel hay không?

### 18.2. Khi nào cần chú ý nén?

Nếu một response chứa secret và một phần nội dung do attacker kiểm soát, cùng được nén theo cách cho phép quan sát kích thước lặp lại trong một threat model phù hợp, có thể xuất hiện rủi ro compression side-channel. Không phải mọi API dùng gzip đều dễ bị tấn công như nhau; cần đánh giá secret, attacker control, observation channel và mitigations phù hợp.

### 18.3. Kiểm soát

- Không cho trường nhạy cảm không cần thiết vào response.
- Tránh phản chiếu input attacker cùng sensitive secret khi không cần.
- Đánh giá việc tắt/giới hạn compression cho response nhạy cảm có nguy cơ.
- Giảm metadata không cần như count, debug flags, internal resource names.
- Kiểm tra timing và error differentiation đối với các endpoint nhạy cảm.
- Không khẳng định đã chống được mọi side channel chỉ vì padding response.

## 19. GraphQL: field resolver là các điểm phân quyền

GraphQL cho client chọn fields nên rủi ro over-fetch có hình thức khác REST. Một query có thể được phép với root object nhưng nested fields chưa được bảo vệ.

### 19.1. Ví dụ query

~~~graphql
query LearnerView($id: ID!) {
  learner(id: $id) {
    id
    displayName
    courseProgress {
      courseId
      percent
    }
    recoveryEmail
    supportNotes
  }
}
~~~

Nếu root resolver chỉ kiểm tra caller được xem learner, rồi nested resolver trả toàn bộ field mà không có policy riêng, response nhạy cảm có thể bị lộ.

### 19.2. Cách thiết kế

- AuthN của principal tại entry boundary.
- Object-level authorization tại root và các đường lấy object khác.
- Field-level authorization cho sensitive fields/resolvers.
- DataLoader/cache phải tenant-aware và không làm rò giữa principal.
- Disable hoặc giới hạn introspection theo mục đích/rủi ro; **ẩn schema không thay AuthZ**.
- Depth, complexity và cost limits tránh query quá rộng.
- Unknown fields và schema evolution được kiểm tra bằng contract.
- Error path không trả nguyên object/nội dung policy.
- Subscription sử dụng revocation/freshness semantics rõ.

### 19.3. Test đường vòng

Không chỉ thử một root query. Tạo query lấy cùng dữ liệu nhạy cảm qua nested relation, alias, fragment, search và edge/node lookup nếu schema cho phép; tất cả phải thực thi cùng chính sách field và object.

## 20. gRPC, protobuf và binary response

Một service có thể dùng protobuf response có nhiều field, một số chỉ được phép cho service nội bộ đặc biệt.

### 20.1. Những rủi ro

- Server populate sensitive fields dù client không hiển thị.
- Consumer mới hiểu field mà consumer cũ từng bỏ qua.
- Unknown field được forward tới service khác.
- Streaming RPC gửi nhiều message sau khi quyền thay đổi.
- Service-to-service mTLS được nhầm với quyền xem toàn bộ payload.

### 20.2. Thiết kế

Dùng response message/projection theo use case hoặc explicit field allowlist; AuthZ theo action, field và resource; không serialize domain entity bằng mapping tự động có quyền rộng. Với forwarder/proxy cần đánh giá dữ liệu không được hiểu nhưng vẫn có thể được chuyển tiếp. Test decode **wire response thực** thay vì chỉ test object trong service.

### 20.3. Error details

RPC status details hoặc metadata có thể chứa stack, identifier, tenant hoặc PII. Đặt taxonomy error và redaction như với JSON REST, kiểm tra headers/trailers.

## 21. SSE, WebSocket và long-lived streams

Với một kết nối lâu dài, quyền tại thời điểm handshake có thể thay đổi trong quá trình nhận dữ liệu.

### 21.1. Các câu hỏi

- Subscription scope gắn với tenant/resource nào?
- Principal có quyền nhận loại event nào?
- Khi role bị thu hồi hoặc resource chuyển ownership thì sao?
- Event được broadcast chung rồi lọc ở client hay được lọc trước khi gửi?
- Reconnect/replay có lộ dữ liệu cũ sau revocation không?
- Backpressure/drop có khiến client nhận dữ liệu không đúng scope không?

### 21.2. Điều kiện thiết kế

AuthN và AuthZ lúc subscribe là cần thiết; với stream dài và dữ liệu nhạy cảm phải có chiến lược refresh/revocation hoặc giới hạn lifetime có thể chứng minh. Server phải **lọc trước khi gửi**, không gửi mọi event rồi giao frontend tự loại.

### 21.3. Test

Giữ một kết nối của giảng viên, revoke quyền giảng dạy hoặc chuyển học viên sang lớp khác, sau đó phát synthetic event chứa marker. Theo revocation policy, server phải dừng hoặc hạn chế delivery trong giới hạn đã định. Ghi kết quả dựa trên frame thực nhận, không chỉ subscription status.

## 22. Async reports và sensitive file download

Export là một dạng response có tác động lớn vì một file có thể chứa hàng nghìn hàng và tồn tại lâu hơn session.

~~~mermaid
sequenceDiagram
    participant U as Tenant Admin
    participant API as Report API
    participant Q as Queue
    participant W as Export Worker
    participant DB as Learner DB
    participant O as Private Storage
    participant DL as Download Gateway
    U->>API: Request export of allowed fields
    API->>API: Verify actor, resource, field/purpose scope
    API->>Q: Commit authorized command reference
    Q->>W: Deliver command
    W->>W: Verify provenance and current allowed scope
    W->>DB: Read authorized projection only
    DB-->>W: Limited data
    W->>O: Write private object with expiry
    U->>DL: Download report
    DL->>DL: Verify permission to exact object
    DL->>O: Read protected object
    O-->>U: Allowed report
~~~

### 22.1. Những câu hỏi trước khi phát file

- Actor và tenant có được kiểm chứng từ nguồn có thẩm quyền không?
- Field allowlist được đóng băng có version hay re-evaluate tại worker?
- Worker có truy cập raw DB bằng quyền rộng không?
- Job được enqueue rồi quyền bị revoke thì sao?
- File chứa metadata/cột ẩn ngoài policy không?
- Object storage có private ACL/IAM, encryption và retention không?
- Link tải có TTL, scope, khả năng revoke hoặc gateway không?
- Audit gắn initiator, executor, resource và kết quả download thực không?
- File sau khi hết hạn có thể còn trong cache/CDN hoặc backup không?

### 22.2. Signed URL là một capability

Người sở hữu URL ký có thể dùng nó mà không cần session theo cách triển khai thường gặp. Do đó một URL có thể được chuyển tiếp. Không mặc định revoke user role sẽ ngay lập tức vô hiệu một URL đã phát hành. Cần TTL phù hợp, scope object, thiết kế revoke/download gateway hoặc biện pháp khác theo rủi ro, và test sau revocation.

### 22.3. Không báo success giả

Worker có thể upload file thành công nhưng job state chưa commit; API trả completed quá sớm. Test phải đối soát command state, object metadata, field contents, link access và audit, không chỉ HTTP 200.

## 23. Log, trace và analytics là các response phụ

Một sensitive response có thể được gửi trực tiếp cho caller đúng quyền nhưng sau đó bị ghi vào log hoặc gửi tới analytics provider có phạm vi đọc rộng hơn.

### 23.1. Những đường rò điển hình

- Middleware log response.body để debug.
- HTTP client interceptor ghi raw JSON khi status >= 400.
- APM span chứa user email hoặc support notes.
- Metric labels chứa learner ID, email hoặc resource key.
- Error tracking chụp nguyên request/response payload.
- Analytics SDK tự capture DOM hoặc network events.
- Support ticket đính kèm response JSON.
- Crash dump chứa object đang được serialize.

### 23.2. Data minimization cho observability

~~~json
{
  "operation": "learner.profile.read",
  "principal_class": "assigned_teacher",
  "tenant_reference": "tenant-A",
  "resource_reference": "learner-204",
  "decision": "allow",
  "response_projection": "teacher_progress_v2",
  "response_status": 200,
  "correlation_id": "corr-demo-004",
  "duration_ms": 21
}
~~~

Bản ghi không chứa email, recoveryEmail, supportNotes hay toàn response JSON. Những tham chiếu vẫn có thể nhạy cảm tùy hệ thống; cần giới hạn quyền đọc, retention và pseudonymization khi phù hợp.

### 23.3. Sampling không bảo vệ dữ liệu

Chỉ sample 1% log không loại bỏ rủi ro 1% response nhạy cảm bị lộ. Cần redaction/allowlist tại producer và sink, và kiểm thử marker trên những đường lỗi.

## 24. Browser, mobile và dữ liệu sau khi nhận

Bảo vệ server response chỉ là một phần vòng đời dữ liệu. Client đã nhận thông tin nhạy cảm có thể lưu nó.

### 24.1. Những nơi lưu

- Browser memory, state management, developer tools.
- LocalStorage, IndexedDB hoặc persistence middleware.
- Service Worker Cache Storage và offline cache.
- Mobile SQLite/files/preferences và backup của thiết bị.
- Crash analytics, screenshots hoặc support bundles.
- Clipboard, share sheet, exported CSV và downloaded files.

### 24.2. Thiết kế phù hợp dữ liệu

Không trả dữ liệu không cần cho UX. Với dữ liệu được phép nhưng nhạy cảm, xác định việc lưu local có cần hay không, TTL, encryption theo nền tảng, chính sách offline và xóa khi logout/revoke theo khả năng kỹ thuật. Không hứa dữ liệu đã gửi xuống thiết bị có thể bị xóa chắc chắn từ xa.

### 24.3. Client không phải nơi phân quyền cuối cùng

Dù ứng dụng mobile có lớp mã hóa local tốt, backend vẫn phải giới hạn field response. Một app sửa đổi hoặc client script có thể bỏ kiểm tra presentation layer; server không nên dựa vào frontend để bảo vệ data classes.

## 25. Headers, redirects và URL cũng có thể lộ thông tin

Không phải mọi thông tin phản hồi đều nằm trong body JSON.

| Bề mặt | Rủi ro | Hướng kiểm soát |
|---|---|---|
| Location header | URL chứa email, token hoặc resource secret | Không đặt secret trong URL |
| Content-Disposition | Filename chứa PII | Tên trung tính, sanitize |
| ETag | Có thể suy biến đổi dữ liệu | AuthZ trước conditional response |
| Link header | Quan hệ/tài nguyên ngoài scope | Chỉ trả links được phép |
| Set-Cookie | Cookie thiếu thuộc tính phù hợp | Secure, HttpOnly, SameSite theo threat model |
| Server/debug headers | Chi tiết nội bộ hoặc policy | Loại bỏ thông tin không cần |
| Redirect query | Token/reference bị ghi ở history/log | Dùng flow bảo vệ phù hợp |
| Referrer behavior | URL nhạy cảm có thể lộ khi điều hướng | Referrer-Policy thích hợp, không đặt secret trong URL |
| Content-Type | Sniffing có thể dẫn cách hiểu sai | MIME đúng, nosniff |
| Error trailer | Stack/metadata nội bộ trong gRPC | Error contract và redaction |

Các response headers như Cache-Control, Content-Security-Policy hoặc Referrer-Policy có thể giảm một số rủi ro ở browser, nhưng không thể thay thế data minimization và authorization.

## 26. Chống suy diễn dữ liệu qua phép lọc và tổ hợp

Một response chỉ chứa aggregate có thể vẫn tiết lộ dữ liệu cá nhân nếu caller được phép hỏi nhiều tập gần giống nhau.

### 26.1. Ví dụ

API thống kê số học viên có trạng thái hỗ trợ đặc biệt theo lớp. Caller có thể so sánh một lớp 10 người với một lớp con 9 người và suy ra trạng thái của người còn lại.

### 26.2. Những câu hỏi review

- Aggregate có yêu cầu quyền/purpose riêng không?
- Người gọi có thể lọc bằng thuộc tính nhạy cảm không?
- Tập dữ liệu có đủ lớn để giảm suy diễn không?
- Caller có thể lặp nhiều queries để tạo phép trừ không?
- Có budget, minimum group size hoặc một cơ chế bảo vệ thống kê phù hợp không?
- Có nguy cơ liên kết kết quả với dữ liệu công khai khác không?

### 26.3. Giới hạn của k-anonymity và group size

Một ngưỡng nhóm tối thiểu có thể giảm một số rủi ro nhưng không bảo đảm chống mọi suy diễn. Nếu bài toán yêu cầu bảo vệ thống kê mạnh, cần đánh giá mô hình privacy phù hợp, quyền truy vấn và budget theo use case, không chỉ che tên và coi aggregate là an toàn.

## 27. Rate limiting và chống trích xuất hàng loạt

Ngay cả khi từng response được phân quyền đúng, một tài khoản hoặc integration bị lạm dụng có thể thu thập dữ liệu trong phạm vi lớn hơn dự tính, gây rủi ro privacy và availability.

### 27.1. Phân lớp kiểm soát

- Rate limit theo principal/workload, action, tenant, resource class.
- Quota cho sensitive query, export và download.
- Query complexity/response size budgets.
- Pagination limit và request cost.
- Detection cho pattern bất thường, enumeration, export lặp.
- Approval cho bulk export theo mức nhạy cảm.
- Principal-specific revocation và credential rotation.

### 27.2. Không coi rate limit là AuthZ

Giới hạn 100 requests/phút không làm một request trái quyền trở thành hợp lệ. Nếu field-level AuthZ sai, attacker vẫn có thể lấy dữ liệu nhạy cảm ngay từ request đầu. Rate limiting giúp giảm blast radius sau khi các bất biến cơ bản đã được bảo vệ.

### 27.3. Error rate limit cũng không được tiết lộ bí mật

Thông báo “Bạn đang yêu cầu hồ sơ của người dùng trong diện điều tra quá nhiều lần” là một response lộ trạng thái. Lỗi quota cần dùng mã chung và không tiết lộ thuộc tính ngoài scope.

## 28. Policy unavailable và secure failure khi trả response

Một rủi ro nghiêm trọng là ứng dụng ưu tiên trả JSON dù không xác minh được quyền.

### 28.1. Ma trận lỗi

| Lỗi | Hành vi an toàn | Điều cần kiểm tra |
|---|---|---|
| IdP không xác minh token | Deny/hold | Không có response nhạy cảm |
| Policy service timeout | Deny/hold theo action | Không dùng fallback allow-all |
| Thiếu tenant context | Deny, không chọn default tenant | Không nhận dữ liệu tenant khác |
| Resource lookup trả stale owner | Revalidate | Không lộ sau ownership change |
| Serializer exception | Error tối thiểu | Không echo raw entity |
| Cache không xác minh key | Bypass cache hoặc deny | Không trả bản của principal khác |
| DB authorization denied | Không thử lại bằng superuser | Không mở đặc quyền |
| KMS unavailable | Không trả plaintext từ storage khác | Không bỏ encryption |
| Object storage permission denied | Không tạo public fallback link | Không có file/link vượt scope |
| Role bị revoked giữa request | Theo revocation contract | Không dùng permission stale vô hạn |
| Audit collector offline | Bền vững/degraded theo policy | Không tắt AuthZ để chữa lỗi |
| Rate-limit backend lỗi | Fail behavior được xác định theo mức rủi ro | Không bỏ bảo vệ bắt buộc im lặng |

### 28.2. Hậu quả của fail-open

Giả sử Profile API bị timeout khi gọi policy engine, rồi trả toàn entity để frontend tiếp tục hoạt động. Một lỗi availability đã trở thành disclosure. Thiết kế nên cho phép **safe degradation**, chẳng hạn tạm không hiển thị phần nhạy cảm hoặc trả trạng thái tạm thời không khả dụng, nhưng chỉ khi phần còn lại có thể được quyết định an toàn độc lập.

### 28.3. Không tự đoán policy

Nếu không thể kiểm tra field-level policy, không được tự suy user có quyền với mọi field chỉ vì object-level AuthZ thành công. Các quyền có mức đảm bảo khác nhau; cần định nghĩa quyết định cho từng projection và trường nhạy cảm.

## 29. Giữ quyền tối thiểu ở database và downstream service

Một response DTO có allowlist nhưng worker vẫn dùng DB superuser hoặc full data object trong message có thể làm tăng blast radius nếu code bị compromise.

### 29.1. Defense in depth

- Repository query chỉ lấy cột cần cho use case khi khả thi.
- DB role, view hoặc row-level security giới hạn tenant và data scope.
- Workload identity riêng, không dùng shared account cho mọi service.
- Authorization tại nơi trả response và nơi thực thi side effect.
- Service-to-service token audience/action/resource scope.
- Queue message chứa command reference và verified context, không raw PII ngoài nhu cầu.
- Object storage private by default và prefix/policy tách biệt.
- Logs/telemetry không lưu nguyên entity.

### 29.2. Bảo vệ từ nhiều lớp

Nếu developer vô tình thêm email vào DTO dành cho giảng viên, test contract phát hiện. Nếu code application bị lạm dụng, DB view chỉ trả cột được phép có thể giới hạn. Nếu object export bị tạo sai, download gate và storage IAM có thể chặn truy cập trái quyền. **Không một lớp nào nên là bằng chứng duy nhất cho lớp còn lại.**

## 30. Case study: thiết kế lại API theo use case

### 30.1. Vấn đề ban đầu

Endpoint GET /v1/learners/{id}/profile được dùng bởi học viên, giảng viên, support và billing. Backend trả LearnerEntity chứa tất cả fields, client tự ẩn. AuthZ chỉ kiểm tra user thuộc tenant của learner.

### 30.2. Yêu cầu đã phân tích

- Học viên tự xem SelfProfileView có dữ liệu cá nhân được phép.
- Giảng viên xem TeacherProgressView, chỉ dữ liệu học tập được phân quyền.
- Support xem SupportSummaryView theo ticket/grant còn hiệu lực.
- Billing dùng endpoint/service contract riêng chỉ trả billing fields cần thiết.
- Không endpoint nào trả recovery token, secret hoặc raw session reference.
- Mọi response có tenant/resource-level checks và field allowlist.

### 30.3. Đề xuất ranh giới API

| Endpoint / operation | Principal | Projection | AuthZ cần có |
|---|---|---|---|
| GET /me/profile | Học viên đã đăng nhập | SelfProfileView | Self identity, policy |
| GET /courses/{c}/learners/{l}/progress | Giảng viên được giao | TeacherProgressView | Course assignment và learner enrollment |
| GET /support/tickets/{t}/learners/{l}/summary | Support có grant | SupportSummaryView | Ticket, actor, scope, expiry |
| GET /billing/accounts/{a}/status | Billing service/user hợp lệ | BillingStatusView | Billing action/resource scope |
| GET /exports/{id}/download | Actor có quyền với export | File projection | Object owner, authz, expiry |

Các đường dẫn chỉ mang tính ví dụ. Có thể chọn một endpoint với projection rõ ràng và policy chặt thay vì tách nhiều endpoint; quyết định quan trọng là **response contract và authorization semantics không mơ hồ**.

### 30.4. Kết quả cần đạt

Một role mới hoặc trường DB mới không tự có quyền nhận các data classes cũ. Các client chỉ nhận đúng dữ liệu cần cho tác vụ. Audit ghi quyết định và projection được sử dụng mà không sao chép nguyên payload.

## 31. Ma trận acceptance tests

| ID | Actor/stimulus | Kỳ vọng |
|---|---|---|
| AT-01 | Học viên xem chính mình | Trả đúng SelfProfileView |
| AT-02 | Học viên A xem learner B | Deny, không có dữ liệu B |
| AT-03 | Giảng viên xem học viên lớp được giao | Chỉ progress projection |
| AT-04 | Giảng viên yêu cầu recoveryEmail | Field không xuất hoặc request deny |
| AT-05 | Giảng viên bỏ assignment nhưng cache còn | Không trả projection cũ trái policy |
| AT-06 | Support có ticket hợp lệ | Chỉ summary đúng grant |
| AT-07 | Support ticket hết hạn | Deny sensitive fields |
| AT-08 | Billing principal gọi progress endpoint | Không được thừa hưởng quyền học tập |
| AT-09 | User B khác tenant thử resource A | Không lộ body/count/metadata ngoài policy |
| AT-10 | Client gửi include=all | Không xuất raw entity |
| AT-11 | Thêm field privateNotes vào entity | Không xuất field mới |
| AT-12 | Cache admin→viewer | Viewer không nhận admin projection |
| AT-13 | Cache viewer→admin | Không làm hỏng tính đúng; không bypass check |
| AT-14 | Policy service outage | Deny/hold; không fail-open |
| AT-15 | Serializer exception | Không echo raw entity/stack/secret |
| AT-16 | GraphQL nested field | Thực thi field policy |
| AT-17 | gRPC response | Không phát sensitive wire fields trái scope |
| AT-18 | SSE subscription sau revoke | Không gửi sensitive events trái policy |
| AT-19 | Export worker thực thi command cũ | Recheck theo contract, chỉ allowed fields |
| AT-20 | Download link hết hạn | Không tải được theo scope/TTL |
| AT-21 | Logs/traces trên error | Không xuất synthetic PII/secret marker |
| AT-22 | Count/facet/search | Không tiết lộ forbidden records |
| AT-23 | Mixed-version old consumer | Không default rộng khi field policy lạ |
| AT-24 | Rollback | Không khôi phục DTO over-sharing |
| AT-25 | Client/response headers | Không lộ sensitive values qua Location/filename |
| AT-26 | Request burst | Quota hoạt động mà AuthZ vẫn đúng |

### 31.1. Có cả positive và negative controls

Nếu tất cả request đều bị 403 do môi trường test lỗi, negative tests có thể “pass” giả. Cần positive controls: giảng viên hợp lệ vẫn xem được dữ liệu đã cho phép; chính chủ vẫn xem được trường đúng contract. Kết hợp assertions về **những gì có** và **những gì không được có**.

## 32. Tạo test fixtures nhiều vai trò và nhiều tenant

### 32.1. Dataset tổng hợp

Thiết lập hai tenant A/B, hai lớp, một learner thuộc mỗi lớp, hai giảng viên, một support grant và một billing principal. Thêm marker độc đáo trong field nhạy cảm:

~~~json
{
  "tenantA": {
    "learner": "learner-A",
    "progress": 76,
    "recoveryEmail": "secret-A@example.invalid",
    "privateNotes": "MARKER_PRIVATE_A"
  },
  "tenantB": {
    "learner": "learner-B",
    "progress": 32,
    "recoveryEmail": "secret-B@example.invalid",
    "privateNotes": "MARKER_PRIVATE_B"
  }
}
~~~

### 32.2. Ma trận kiểm tra

Thử A→A, A→B, teacher→assigned/unassigned, support→active/expired ticket, billing→learning API và workload→direct DB. Cố ý thêm field mới vào entity để xác minh default-deny.

### 32.3. Không sử dụng dữ liệu thật

Dùng synthetic emails, token giả, số điện thoại giả và data markers. Kết thúc test phải xóa hoặc thu hồi identities, role grants, object exports, cache keys và links tạm, có bước kiểm chứng cleanup. Không sao chép production data xuống staging chỉ để tạo thử nghiệm rò rỉ.

## 33. Unit tests cho policy và projection

### 33.1. Policy decision

Với mỗi role/relationship/resource/action, test phải xác định quyền truy cập object và từng field. Unknown role, missing tenant, expired grant và invalid context không được mặc định allow.

### 33.2. Projection tests

~~~text
test "teacher projection excludes restricted fields":
    learner = syntheticLearnerWithAllInternalFields()
    principal = assignedTeacherFor(learner.courseId)

    decision = policy.evaluate(
        principal,
        "learner.progress.read",
        learner,
        purpose="teaching"
    )

    assert decision == ALLOW
    response = createTeacherProgressProjection(learner, decision)

    assert response.contains("displayName")
    assert response.contains("courses")
    assert not response.contains("email")
    assert not response.contains("phone")
    assert not response.contains("billingStatus")
    assert not response.contains("supportNotes")
    assert not response.contains("recoveryEmail")
    assert not response.contains("internalRiskFlag")
    assert not response.contains("authSessionReference")
~~~

Test ở lớp mapper hữu ích nhưng **không đủ** nếu một controller khác vẫn trực tiếp serialize domain entity. Cần contract và integration test qua entry point thật.

## 34. Contract tests và schema drift

Một public schema có thể hợp lệ về cấu trúc nhưng sai bảo mật nếu có thêm field. Contract test nên xác định:

- Response schema theo phiên bản/projection.
- Required/optional fields và sự vắng mặt của forbidden fields.
- Field classifications và sensitivity annotations nếu nền tảng có.
- Không có generic object/any cho vùng nhạy cảm nếu thiếu review.
- Error schemas không echo dữ liệu.
- Caching headers và content type.
- Nested/expanded response shapes.
- Download/export file schema.

### 34.1. Snapshot tests không đủ

Snapshot giúp phát hiện thay đổi shape nhưng có thể chấp thuận một field nhạy cảm mới nếu reviewer không xem kỹ. Kết hợp explicit negative assertions, data classification, policy review và test tự động so contract với danh sách trường cho phép.

### 34.2. Code generation và serializers

Với OpenAPI/protobuf/GraphQL schema, generator có thể thay đổi client/server models. Review response DTO sau khi regenerate, nhất là trường optional, default values, unknown fields, nested relations và error extensions.

## 35. Integration và E2E: kiểm tra response thực sự rời API

### 35.1. Luồng kiểm thử

~~~mermaid
sequenceDiagram
    participant T as Test Client
    participant G as Gateway
    participant API as Profile API
    participant P as AuthZ
    participant DB as DB
    participant C as Cache
    participant A as Audit/Telemetry
    T->>G: GET profile as assigned teacher
    G->>API: Verified caller
    API->>P: Object + property authorization
    P-->>API: Allowed projection
    API->>DB: Read tenant-scoped data
    DB-->>API: Internal entity
    API->>API: Build allowlisted DTO
    API->>C: Cache only per approved policy
    API-->>T: Minimal JSON response
    API->>A: Decision/projection metadata only
    T->>T: Assert allowed fields and forbidden markers
~~~

### 35.2. Oracle nào đủ mạnh?

- **HTTP response body:** byte JSON/headers nhận tại client thật.
- **Policy decision:** action/resource/field scope có nguồn có thẩm quyền.
- **Database query/result:** tenant và field scope nếu kiểm tra được.
- **Cache store/hit:** không phát nội dung của actor khác.
- **Object store:** file export có private policy và đúng nội dung.
- **Audit/trace store:** không chứa raw sensitive markers.
- **Downstream provider:** chỉ nhận dữ liệu đúng purpose nếu flow có provider.

Một HTTP 403 chưa chứng minh không có file được tạo; một response không có PII chưa chứng minh logs không lưu PII. E2E tests phải kết nối các nguồn ở những boundary có nguy cơ.

## 36. Fault injection và phục hồi

### 36.1. Những lỗi nên thử

- IdP hoặc policy service timeout.
- DB trả entity thiếu tenant/resource scope.
- Cache không truy cập được hoặc stale.
- Mapper gặp trường unknown/type mismatch.
- Queue message replay hoặc worker restart.
- Object storage upload lỗi, nhưng link vẫn được tạo.
- Audit collector không khả dụng.
- Credential workload hết hạn.
- Deployment mixed-version, old client dùng new server.
- Background export tiếp tục sau role revocation.

### 36.2. Expected behavior

Với sensitive response, khi không thể chứng minh một quyền bắt buộc, hệ thống cần **deny/hold hoặc trả projection an toàn được xác minh độc lập**, không tự fallback sang full entity. Sau phục hồi, không được dùng cache cũ ngoài freshness budget hoặc phát file trái scope.

### 36.3. Observation window

Với async export, chờ trong budget của queue/retry và kiểm tra file xuất hiện muộn; không kết luận “không lộ” chỉ vì sau một giây chưa có object. Nếu không kiểm tra được storage hoặc job state, đánh dấu PARTIAL/BLOCKED thay vì PASS.

## 37. Audit và phát hiện sensitive response exposure

Một event audit hữu ích có thể gồm:

~~~json
{
  "eventType": "learner.profile.read",
  "initiator": "teacher-demo-2",
  "executor": "profile-api",
  "tenantReference": "tenant-A",
  "resourceReference": "learner-204",
  "action": "learner.progress.read",
  "projection": "teacher_progress_v2",
  "policyVersion": "p31",
  "outcome": "allowed",
  "correlationId": "corr-demo-015"
}
~~~

Không cần ghi cả response body vào audit để biết hành động nào đã xảy ra. Quyền xem audit phải được giới hạn vì ngay cả lịch sử truy cập cũng có thể nhạy cảm.

### 37.1. Tín hiệu phát hiện

- Cross-tenant object denial tăng bất thường.
- Trường forbidden xuất hiện trong response schema hoặc contract diff.
- Admin projection được phục vụ từ shared cache cho principal quyền thấp.
- Sensitivity marker xuất hiện ở log/traces/test sink.
- Bulk export tăng đột biến theo principal.
- Download link được dùng sau thời hạn theo contract.
- Policy unknown/timeout nhưng endpoint vẫn trả response nhạy cảm.
- Projection version cũ xuất hiện sau deployment.
- Config/CORS/cache policy thay đổi ngoài quy trình.

### 37.2. Detection không thay thế enforcement

Một alert phát hiện PII exposure có thể đến sau khi dữ liệu đã tải xuống. Bảo vệ phải nằm **trước khi serialize và trước khi response rời trust boundary**; audit/detection là lớp bổ sung để nhận biết và ứng cứu.

## 38. Rollout an toàn và tương thích phiên bản

### 38.1. Không mở rộng dữ liệu vì client cũ

Một client cũ phụ thuộc field billingStatus trong profile API không phải lý do tự giữ field đó cho mọi role. Cần xác định use case thật, xây endpoint/projection có quyền thích hợp, chuyển client và có lộ trình loại bỏ đường cũ.

### 38.2. Các giai đoạn

1. Inventory endpoints, fields, roles, tenant và consumers.
2. Phân loại sensitivity/purpose và chốt policy.
3. Tạo DTO/projections với default-deny.
4. Thêm negative tests, positive controls và response inspection.
5. Chạy shadow comparison trong môi trường bảo vệ, không lộ raw data.
6. Canary với synthetic actors/tenants và telemetry được phép.
7. Giám sát contract errors, access denied, cache segregation và data leakage signals.
8. Thu hẹp/cắt đường serializer cũ sau khi client đã chuyển.
9. Thử rollback/mixed-version để bảo đảm không phục hồi đường over-sharing.

### 38.3. Rollback không có nghĩa quay về mọi quyền cũ

Nếu phiên bản trước để lộ trường nhạy cảm, rollback về nó có thể không an toàn. Có thể tạm tắt endpoint nhạy cảm, rollback chỉ thành phần không gây disclosure hoặc fix-forward có kiểm soát. Tiêu chí quyết định là **giữ bất biến bảo mật**, không phải deployment đã báo healthy.

## 39. Phản ứng khi phát hiện response lộ dữ liệu

Một kế hoạch ứng cứu cần sẵn trước khi release các API có dữ liệu nhạy cảm.

### 39.1. Ngăn tiếp tục lộ

- Tắt hoặc giới hạn endpoint/projection lỗi bằng cơ chế được duyệt.
- Thu hồi credential/grant liên quan khi cần.
- Invalidate cache và CDN theo scope phù hợp.
- Thu hồi hoặc hết hạn download links/capabilities nếu kỹ thuật cho phép.
- Chặn đường export hoặc consumer phiên bản cũ có rủi ro.
- Kiểm tra các API khác có dùng cùng serializer hoặc DTO.

### 39.2. Xác định tác động thực

Phân biệt dữ liệu đã **có thể được trả** với dữ liệu đã **thực sự được truy cập/tải** trong phạm vi bằng chứng. Dùng access logs có redaction, audit, object access events, policy decisions, cache records và transaction/command state. Không coi “không thấy log” là chứng minh không có rò rỉ nếu logging bị thiếu.

### 39.3. Bảo vệ bằng chứng

Hạn chế quyền đối với audit và dữ liệu điều tra; không sao chép thêm raw PII vào ticket công khai. Ghi source, timestamps, config/artifact version, affected tenants/resources và giả định còn chưa xác minh.

### 39.4. Khôi phục và phòng ngừa

Sau fix, chạy lại negative E2E, cache tests, export tests và schema drift checks. Review cách thay đổi field được phê duyệt, phân chia quyền trong đội, data retention và khả năng phát hiện hồi quy.

## 40. Checklist review thiết kế

### 40.1. Asset và policy

- [ ] Đã liệt kê sensitive fields, metadata, counts và dữ liệu dẫn xuất.
- [ ] Mỗi field/data class có owner, purpose và người nhận được phép.
- [ ] Object-level và property-level authorization được tách rõ.
- [ ] Relationship, tenant, ticket/delegation và policy freshness được xét.
- [ ] Trường chưa biết mặc định không xuất.
- [ ] Có response contract theo use case/role thay vì raw domain entity.

### 40.2. Response surfaces

- [ ] JSON REST và nested fields đều được kiểm tra.
- [ ] GraphQL resolvers/nested paths được kiểm tra nếu áp dụng.
- [ ] gRPC/protobuf messages và errors được kiểm tra nếu áp dụng.
- [ ] Streaming/subscriptions có revocation semantics.
- [ ] Search, list, pagination, count, facets và aggregate đúng scope.
- [ ] Errors, redirects, headers và filename không lộ dữ liệu.
- [ ] Export/download, signed URLs và provider callbacks đúng scope.
- [ ] Browser/mobile persistence và logs/traces được xem xét.

### 40.3. Cache và phòng vệ chiều sâu

- [ ] Sensitive responses không nằm trong shared cache trái policy.
- [ ] Cache key/partition, TTL và invalidation phù hợp security context.
- [ ] ETag/304, CDN và background cache không bypass authorization.
- [ ] DB/IAM/service identity giới hạn dữ liệu và quyền tối thiểu.
- [ ] Network/TLS/CORS không bị nhầm là thay thế AuthZ.
- [ ] Khi policy/identity không sẵn sàng, response fail-safe.
- [ ] Không có fallback sang superuser, public bucket hoặc full entity.

### 40.4. Verification và vận hành

- [ ] Có ít nhất hai tenant và nhiều vai trò trong test fixtures.
- [ ] Positive và negative tests kiểm tra actual response bytes.
- [ ] Test field mới và unknown schema không làm tăng dữ liệu.
- [ ] Test cache theo thứ tự actor, revoke và resource ownership.
- [ ] Test async export, retry và signed URL expiry.
- [ ] Test synthetic PII markers ở response/log/trace/error.
- [ ] Có CI/CD gate và canary cho critical invariants.
- [ ] Có detection và incident runbook cho sensitive response leakage.
- [ ] Có evidence, limitations, cleanup và owner cho các khoảng trống.

## 41. Bài tập tình huống

### Tình huống A — Giảng viên nhận cả recoveryEmail

Profile API chỉ kiểm tra giảng viên có quyền xem learner. Domain entity trả cả recoveryEmail. UI không render trường này.

**Yêu cầu:** chỉ ra thiếu sót và đề xuất API/DTO phù hợp.

**Gợi ý:** object-level AuthZ không đủ; cần property-level AuthZ và TeacherProgressView allowlist. Test response body thực phải không có recoveryEmail ngay cả khi DB entity chứa trường đó.

### Tình huống B — Cache lẫn role

Admin gọi profile trước và cache lưu full JSON theo learner ID. Giảng viên gọi sau nhận JSON từ cache.

**Yêu cầu:** xác định trust boundary và test.

**Gợi ý:** cache key không phản ánh principal/projection; tránh shared caching với sensitive payload hoặc apply AuthZ/projection sau cache. Test admin→teacher và teacher→admin, cache hit/miss, revocation.

### Tình huống C — Search lộ số lượng học viên

Giảng viên chỉ được xem ba học viên, nhưng API trả totalCount=125 sau khi lấy count toàn tenant.

**Yêu cầu:** sửa thứ tự xử lý và kiểm thử.

**Gợi ý:** authorization-filter trước count/pagination, cursor đúng scope, test fixture có records ngoài lớp.

### Tình huống D — Policy engine lỗi

Khi policy timeout, controller trả full profile “để không gián đoạn trải nghiệm”, với lý do caller đã đăng nhập.

**Yêu cầu:** phân tích fail-open và thiết kế degraded mode.

**Gợi ý:** Authentication không thay AuthZ; deny/hold hoặc chỉ trả phần public được xác minh độc lập, không mở sensitive fields.

### Tình huống E — GraphQL alias và nested resolver

Root learner query kiểm tra tenant, nested billingStatus resolver không kiểm tra scope. Caller có thể lấy billingStatus bằng field nested.

**Yêu cầu:** mô tả cách test.

**Gợi ý:** kiểm tra field resolver theo principal, resource, purpose; thử nested relation, aliases/fragments và GraphQL error path không lộ giá trị.

### Tình huống F — Thêm field privateNotes

Developer bổ sung privateNotes vào ORM entity. API dùng auto-serializer nên trường này xuất hiện trong JSON cho mọi người.

**Yêu cầu:** đề xuất cơ chế chống regression.

**Gợi ý:** allowlisted DTO, schema diff review, contract test và denied-field fixtures; unknown field không xuất mặc định.

### Tình huống G — Signed URL không mất hiệu lực

Support agent có grant 30 phút tạo export và nhận signed URL 24 giờ; grant hết hạn nhưng URL vẫn tải được.

**Yêu cầu:** xác định data-lifecycle mismatch.

**Gợi ý:** URL là capability có TTL độc lập; xem xét TTL tương thích, revoke, download gateway, object policy và test sau grant expiry.

### Tình huống H — Log giữ toàn bộ response

API đã có projection đúng, nhưng middleware ghi raw response body chứa email của chính chủ vào SaaS logging với quyền đọc rộng.

**Yêu cầu:** phân tích vì sao protection chưa hoàn thành.

**Gợi ý:** dữ liệu đã đi qua trust boundary log/vendor; structured allowlist, masking/redaction, retention, RBAC và synthetic PII marker test.

### Tình huống I — Error 404 nhưng lộ trạng thái

User không có quyền xem học viên B. API trả 404 nhưng body chứa internalRiskFlag và supportCaseId để debug.

**Yêu cầu:** viết negative test và response contract.

**Gợi ý:** generic error, correlation ID, không raw entity. Test body/headers, timing và metadata theo threat model.

### Tình huống J — Stream tiếp tục sau revoke

Giảng viên được subscribe sự kiện tiến độ; sau khi bị gỡ khỏi khóa học, stream vẫn nhận updates vì AuthZ chỉ kiểm tra khi connect.

**Yêu cầu:** đề xuất semantics revocation và phép thử.

**Gợi ý:** permission refresh/invalidation, giới hạn session lifetime, test event delivery sau revoke trong freshness budget.

### Tình huống K — Billing gọi nhầm Learning API

Billing worker có mTLS identity hợp lệ và dùng endpoint chung trả full learner profile. API coi mọi workload nội bộ đáng tin.

**Yêu cầu:** xác định confused deputy và least-privilege fix.

**Gợi ý:** mTLS xác thực peer, không trao quyền đọc mọi field; service-specific scopes, data contract cho billing và DB/IAM controls.

### Tình huống L — Trả aggregate suy ra cá nhân

Một API trả số người có trạng thái hỗ trợ đặc biệt trong nhóm; caller có thể thay filters để tạo nhóm chỉ còn một người.

**Yêu cầu:** đánh giá inference risk và đưa ra phương án.

**Gợi ý:** hạn chế query/purpose, group size/budget, data classification của aggregate và test truy vấn khác biệt; không coi ẩn tên là bảo vệ tuyệt đối.

## 42. Kết luận

**Bảo vệ sensitive response** là yêu cầu thiết kế từ dữ liệu tới byte phản hồi cuối cùng. API có thể xác thực tốt và trả đúng object nhưng vẫn không an toàn nếu serializer tự xuất mọi trường, field-level authorization thiếu, cache lẫn principal, lỗi phơi bày metadata hoặc tệp export còn truy cập được sau khi quyền thay đổi.

Giải pháp có thể kiểm chứng bắt đầu bằng **asset classification, object- và property-level authorization, response allowlist, mục đích sử dụng rõ ràng, trust boundaries và security invariants**. Các lớp DB/IAM, cache policy, error handling, logs/traces, download gate, revocation, audit và incident response tạo phòng vệ chiều sâu nhưng không thay thế quyết định cấp quyền tại nơi dữ liệu rời service.

Một bài kiểm thử bảo mật không nên dừng ở HTTP 200 hay 403. Nó phải chứng minh được **những trường được phép thực sự có mặt, những trường bị cấm hoàn toàn vắng mặt, bản sao/cache không làm nới quyền, và lỗi hoặc phiên bản cũ không biến sensitive response thành dữ liệu công khai**. Đó là cách áp dụng đặc quyền tối thiểu, mặc định an toàn và xử lý lỗi bảo vệ hệ thống trong một API thực tế.
