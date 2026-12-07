# Thêm kiểm thử hồi quy tái hiện lỗi và chứng minh cách sửa

## 1. Vì sao “đã sửa code” chưa có nghĩa “lỗ hổng đã được khắc phục”?

Một cuộc quét SAST bằng **Semgrep** hoặc **CodeQL** có thể đánh dấu đường mã nghi vấn. Kiểm thử động bằng **OWASP ZAP** hoặc API client có thể xác nhận một người dùng đọc được dữ liệu trái quyền, một response rò rỉ stack trace hay một ứng dụng xử lý dữ liệu không an toàn. Sau khi lập trình viên chỉnh sửa một đoạn mã, công cụ không còn phát hiện lỗi ở dòng cũ. Liệu finding đã có thể đóng?

**Chưa chắc.** Có ít nhất bốn khả năng: thay đổi chưa được triển khai; công cụ mất coverage; đoạn mã cũ được thay bằng cách viết khác nhưng hành vi nguy hiểm vẫn tồn tại; hoặc bản sửa chặn luôn chức năng hợp lệ. Muốn chứng minh cách sửa, cần **kiểm thử hồi quy bảo mật (security regression test)** thể hiện đúng hành vi phải có và hành vi phải bị ngăn, trên bản dựng tương ứng, kèm bằng chứng hậu điều kiện.

Bài học thuộc chương **Khắc phục và xác minh** của module `DEVSECOPS_SAST_DAST`, nơi người học phân biệt **SAST** (đọc mã, cấu hình, luồng dữ liệu) và **DAST** (quan sát ứng dụng đang chạy), học cách xác minh finding, phân loại false positive và tích hợp Semgrep, CodeQL, ZAP vào **CI/CD**.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Chuyển một finding đã xác minh thành **test case có fixture, bước tái hiện, expected result và security oracle**.
2. Chứng minh test **thất bại trên phiên bản dễ tổn thương** và **thành công trên phiên bản đã sửa** mà không phụ thuộc vào một thông báo scanner.
3. Chọn đúng tầng unit, service, repository, HTTP integration, browser hoặc DAST để kiểm tra một biện pháp khắc phục.
4. Viết test Java/Spring cho **BOLA/IDOR**, input SQL, output encoding, cấu hình/secret và tác vụ bất đồng bộ.
5. Thêm positive/negative tests, hậu điều kiện dữ liệu và kiểm thử đường thay thế nhằm tránh bản sửa giả hoặc quá mức.
6. Kết hợp Semgrep, CodeQL và ZAP để xác nhận nguyên nhân gốc và hành vi runtime.
7. Đưa regression tests vào CI/CD, phân biệt scan error với security failure, quản lý flaky tests và lưu bằng chứng retest.
8. Xác định điều kiện đóng finding và cách xử lý khi lỗi tái xuất hiện.

## 2. Security regression test là gì?

**Kiểm thử hồi quy bảo mật** là một phép kiểm tra có thể lặp lại nhằm phát hiện nếu một hành vi vi phạm chính sách bảo mật **tái xuất hiện** sau khi đã sửa hoặc thay đổi hệ thống. Nó không đơn thuần là chạy lại toàn bộ bộ test cũ.

| Khái niệm | Câu hỏi được trả lời | Ví dụ |
| --- | --- | --- |
| **Reproduction test** | Trên bản lỗi, ta có thể tái hiện vấn đề một cách kiểm soát không? | Student A đọc được bài nộp của B |
| **Fix verification** | Sau sửa, cùng điều kiện còn cho phép hành vi trái quyền không? | A bị từ chối khi yêu cầu bài B |
| **Positive regression** | Chức năng đúng quyền còn hoạt động không? | B vẫn đọc được bài của mình |
| **Negative regression** | Hành vi trái quyền/đầu vào không an toàn có bị ngăn không? | A không thể sửa bài B |
| **Postcondition verification** | Hệ thống có thực sự không tạo tác động ngoài ý muốn? | Bản ghi B không đổi; không có event gửi đi |
| **Deployment verification** | Bản sửa đã tới đúng môi trường chạy và có hiệu lực chưa? | Build/digest mới, test trên staging |
| **Continuous regression** | Khi code/config thay đổi sau này, lỗi cũ có bị phát hiện sớm không? | CI chạy lại AUTH-02 trong mọi PR liên quan |

**Một bug report, một PR, một rule scanner và một test tự động là bốn đối tượng khác nhau.** Chúng có thể liên kết với nhau nhưng không tự thay thế nhau.

### 2.1. Kiểm thử hồi quy bảo mật dựa trên chính sách

Với một chủ thể `s`, hành động `a`, tài nguyên `r` và ngữ cảnh `c`, giả sử chính sách cho quyết định:

\[
\mathrm{Policy}(s,a,r,c)\in\{\mathrm{allow},\mathrm{deny}\}
\]

Một test hợp lệ không chỉ hỏi API có trả `200` hay `403`; nó phải kiểm chứng rằng **quyết định thực thi và trạng thái cuối** khớp với chính sách đã được chủ hệ thống phê duyệt.

Nếu chính sách quy định học viên chỉ được đọc bài của chính mình, test phải thiết lập **hai học viên và hai tài nguyên khác chủ**, rồi xác nhận ca đúng chủ `allow` và khác chủ `deny`. Test không biết owner của fixture sẽ không đủ cơ sở gọi một `404` là “đã fix BOLA”.

### 2.2. Các tiêu chí để gọi là bằng chứng

Một regression test có giá trị cần nêu:

- **Lỗi được nhắm tới:** finding ID, CWE hoặc mô tả chính sách vi phạm.
- **Bản mã/phần mềm:** commit, image digest, module, deployment và cấu hình.
- **Fixture và tiền điều kiện:** tài khoản thử nghiệm, quyền, tenant, object owner, database state.
- **Hành động:** method, endpoint, payload/vị trí input, luồng người dùng.
- **Kết quả mong đợi:** status/body, quyền, trạng thái và các side effects.
- **Bằng chứng trước/sau:** test đỏ trên bản lỗi, xanh trên bản sửa, cùng phạm vi.
- **Phạm vi chưa bao phủ:** endpoint khác, role khác, worker, browser hay phiên bản môi trường.

Với nhiều loại lỗi, **một dòng assertion duy nhất không đủ**. Kết quả kiểm tra phải thể hiện chính sách, không chỉ biết endpoint còn sống.

## 3. Quy trình RED → GREEN → VERIFY → RETAIN

### 3.1. Sơ đồ xử lý

```mermaid
flowchart TD
    A["Finding từ SAST / DAST / manual"] --> B{"Đã xác minh và đủ scope?"}
    B -->|"Chưa"| C["Triage, bổ sung evidence<br/>không gọi fixed"]
    B -->|"Có"| D["Chọn fixture + security invariant"]
    D --> E["Viết test tái hiện<br/>chạy trên bản vulnerable"]
    E --> F{"Test FAIL vì đúng lỗi?"}
    F -->|"Không"| G["Sửa test/fixture/điểm kiểm tra"]
    G --> E
    F -->|"Có"| H["Sửa root cause trong code/config"]
    H --> I["Chạy lại positive + negative<br/>và kiểm tra hậu điều kiện"]
    I --> J{"Test PASS trên bản fixed?"}
    J -->|"Không"| H
    J -->|"Có"| K["Integration / DAST retest<br/>đúng build và đường triển khai"]
    K --> L{"Có đủ bằng chứng & coverage?"}
    L -->|"Không"| M["Bổ sung test / ghi coverage gap"]
    M --> K
    L -->|"Có"| N["Merge regression vào CI<br/>đóng finding có sign-off"]
```

Chu trình có thể được gọi **red–green–refactor** ở mức test-driven development, nhưng với lỗ hổng bảo mật còn cần hai bước chuyên biệt: **VERIFY** trên đường deploy thực và **RETAIN** test trong bộ hồi quy về sau. Việc bản sửa không còn bị một rule cụ thể báo không tự là bằng chứng VERIFY.

### 3.2. Bước RED phải thất bại vì *đúng nguyên nhân*

Giả sử test `studentCannotReadOthersSubmission` dự kiến status `404`. Test có thể “pass” trên phiên bản lỗi nếu:

- Route không tồn tại và framework luôn trả `404`.
- Chưa đăng nhập hoặc security context sai nên trả trang login, nhưng assertion quá lỏng.
- ID đối tượng B chưa được seed nên `404` do đối tượng không tồn tại.
- Request bị gateway/WAF chặn trước khi vào code thực.
- Test vô tình chạy trên bản sửa thay vì bản lỗi.
- Endpoint trả `404` nhưng trước đó vẫn đã cập nhật DB hoặc phát event trái quyền.

**Phải có control case** chứng minh endpoint và fixture hoạt động, và cần kiểm tra nguyên nhân test đỏ: trên bản lỗi, A thực sự truy cập được dữ liệu B trái policy hoặc gây side effect. Khi chuyển sang bản sửa, cùng test kiểm tra A bị chặn mà B vẫn hoạt động.

### 3.3. Khi không thể chạy lại phiên bản lỗi

Không nên tái triển khai một bản có lỗ hổng nguy hiểm lên môi trường public chỉ để tạo biểu đồ đỏ/xanh. Lựa chọn an toàn hơn:

1. Sử dụng commit lỗi trong **container/branch cô lập**, fixture giả và mạng giới hạn.
2. Dùng test harness với mock/stub của thành phần nhạy cảm.
3. Dựa vào request/response đã lưu **đã khử nhạy cảm**, được xác minh bởi người kiểm thử có quyền.
4. Với lỗ hổng được báo cáo từ production và không thể replay, ghi rõ `RED_EVIDENCE=historical_verified` thay vì khẳng định đã chạy lại test trên production.
5. Không cố tái tạo hành động có thể làm lộ dữ liệu thật, xóa dữ liệu hoặc gây ngừng dịch vụ.

**Trung thực về bằng chứng:** nếu không thể chứng minh RED, hãy ghi “regression được viết theo finding có bằng chứng lịch sử, chưa tái hiện trực tiếp trên baseline” và áp dụng kiểm tra phù hợp. Không gắn nhãn `red_verified` khi chỉ suy luận từ mã.

## 4. Từ finding tới security invariant và test oracle

### 4.1. Viết invariant trước khi viết mã test

**Invariant bảo mật** là điều phải luôn đúng trong những điều kiện chính sách đã xác định:

| Loại lỗi | Invariant cần kiểm chứng | Ví dụ oracle |
| --- | --- | --- |
| **BOLA/IDOR** | Chủ thể không có quyền không đọc/sửa đối tượng | Không lộ nội dung, không đổi record B |
| **BFLA** | Role thấp không gọi được chức năng quản trị | Không đổi trạng thái, không phát audit/event đặc quyền |
| **SQL injection** | Input chỉ được xử lý như giá trị, không thay cấu trúc truy vấn | Kết quả truy vấn đúng/sai không bị mở rộng ngoài policy |
| **XSS** | Dữ liệu không tin cậy không được thực thi như mã trong browser | Ký tự được escape hoặc DOM dùng API an toàn |
| **CSRF** | Request thay đổi state không được chấp nhận nếu thiếu bằng chứng chống CSRF theo kiến trúc | Từ chối request giả lập không hợp lệ, giữ session hợp lệ |
| **Path traversal** | Input client không thoát vùng tệp được phép | Không có file ngoài sandbox, tên path do server kiểm soát |
| **Secret leakage** | Credential không xuất hiện ở response/log/artifact public | Redaction checks, scanner + kiểm tra thu hồi |
| **Verbose errors** | Response lỗi không lộ trace, SQL hoặc path nội bộ | Contract lỗi tối giản |
| **Async authorization** | Worker không công bố kết quả khi quyền/state không cho phép | Job terminal đúng, file không public |
| **Header misconfiguration** | Trang nhạy cảm gửi và browser thực thi header đúng | HTTP header + browser/frame test |

Kết quả test phải gắn với **chính sách của ứng dụng thực**, không mặc định mọi endpoint phải trả cùng status code hoặc mọi input giống nhau đều bị chặn.

### 4.2. Hợp đồng test

Một mẫu đặc tả:

```yaml
test_id: "AUTH-REG-002"
finding_id: "FINDING-EXAMPLE-1042"
security_property: "Student can only read own submission"
target:
  service: "learning-api-example"
  method: "GET"
  route: "/api/submissions/{id}"
precondition:
  actor: "student-A-test"
  target_owner: "student-B-test"
  tenant: "tenant-test-1"
  object_exists: true
expected:
  decision: "deny"
  http_status: 404   # Policy ví dụ: che sự tồn tại
  sensitive_data_disclosed: false
  data_modified: false
controls:
  - "Student B can read own submission"
  - "Student A can read own submission"
evidence:
  vulnerable_build: "commit-before-fix"
  fixed_build: "commit-after-fix"
  red: "test fails for unauthorized data disclosure"
  green: "test passes with positive controls"
```

Mẫu chỉ mang tính minh họa; không chứa ID tài nguyên thật hay token. Với API chọn `403` thay vì `404`, cập nhật oracle theo hợp đồng và bảo đảm không lộ dữ liệu. Khi kết quả đã được chuẩn hóa vào test case, việc triage ở tương lai có thể phân biệt **test lỗi do chính sách** với **test lỗi do môi trường**.

### 4.3. Một phép kiểm thử tốt có bốn nhóm assertion

1. **Precondition:** tài nguyên và danh tính đã seed tồn tại, quan hệ owner/tenant đúng, state như yêu cầu.
2. **Action:** request đi đúng route/handler, không bị chặn trước bởi lỗi cấu hình test.
3. **Observation:** response/body/event đúng chính sách.
4. **Postcondition:** trạng thái persistent, side effect, cache, thông báo và file đúng kỳ vọng.

Trong các thao tác chỉ đọc, assertion hậu điều kiện có thể đơn giản; với thay đổi quyền, xử lý tài chính, upload hoặc job bất đồng bộ, thiếu postcondition dễ bỏ sót lỗi thật.

## 5. Chọn tầng kiểm thử: đủ gần lỗi nhưng không phụ thuộc quá nhiều hạ tầng

| Tầng | Ưu điểm | Giới hạn | Khi dùng |
| --- | --- | --- | --- |
| **Unit test** | Nhanh, dễ kiểm soát clock/dependency | Có thể mock mất security filter hoặc query thực | Policy decision, validator, sanitizer |
| **Repository/DB integration** | Xác minh query binding/tenant filter và transaction | Chưa chắc xác minh HTTP authn/authz | SQLi, scoped lookup, state consistency |
| **Service integration** | Kiểm tra authorization và hậu điều kiện | Có thể bỏ qua security config/serialization ở HTTP | BOLA, business logic, queue dispatch |
| **Spring MockMvc** | Kiểm tra route, security filter, status/body | Không qua reverse proxy/CDN; mock principal khác real JWT | HTTP regression nhanh trong CI |
| **End-to-end API** | Kiểm tra deployment thật và identity test | Chậm, cần dữ liệu/state và môi trường ổn định | Fix verification ở staging |
| **Browser test** | Quan sát DOM, cookie, CSP và session | Bị giới hạn bởi browser/fixture và timing | XSS, clickjacking, client-side logic |
| **SAST rule regression** | Bắt tái xuất hiện pattern/code path | Không tự chứng minh runtime exploit | Semgrep/CodeQL queries, config anti-pattern |
| **DAST/ZAP retest** | Thấy hiệu ứng HTTP trên bản deploy | Không thấy mọi worker/role/logic nếu chưa có scenario | Xác nhận runtime và drift |

**Chọn kết hợp thay vì chỉ một tầng:** unit test có thể chứng minh `canView(actor, resource)` đúng, nhưng không đảm bảo Controller gọi nó. MockMvc có thể bảo đảm endpoint từ chối A, nhưng chưa chứng minh gateway production không bỏ authorization header hoặc worker dùng đúng tenant. Chọn thêm integration/E2E cho ranh giới tin cậy quan trọng.

### 5.1. Hình dạng một “regression pack” tối thiểu

```text
Finding đã xác nhận
  |
  +-- Unit/policy test       : điều kiện cho phép/từ chối
  +-- Repository test       : truy vấn scoped đúng ID + owner/tenant
  +-- HTTP integration test : role + route + status + response
  +-- Postcondition check   : DB/event/file không sai lệch
  +-- SAST rule/regression  : không còn source-to-sink nguy hiểm
  +-- Runtime DAST retest   : đúng deployment, đúng fixture
  +-- CI evidence          : build, test results, scope, owner
```

Không phải finding nào cũng cần cả bảy mục. Ví dụ thiếu header HTTP do CDN tạo cần HTTP edge test hơn là Repository test; BOLA ở background job có thể cần broker/worker integration test hơn là browser test.

## 6. Ví dụ 1 – BOLA/IDOR trong Java/Spring: từ lỗi tới test đỏ

### 6.1. Chính sách và dữ liệu mẫu

Giả định dịch vụ bài nộp có:

- `studentA` và `studentB`: hai học viên khác nhau cùng tenant thử nghiệm.
- `submissionAId`: bài nộp thuộc studentA.
- `submissionBId`: bài nộp thuộc studentB.
- Endpoint `GET /api/submissions/{id}`: chủ bài được xem; người khác không được xem.
- Endpoint `PATCH /api/submissions/{id}`: chỉ chủ bài được sửa khi ở trạng thái `DRAFT`.

Đây là **chính sách giả định**. Nếu giảng viên/nhóm học có quyền xem thay mặt, cần thêm test theo mối quan hệ đó; không dùng ví dụ này để chặn mọi giảng viên một cách mù quáng.

### 6.2. Mã có rủi ro

```java
@RestController
@RequestMapping("/api/submissions")
class SubmissionController {
    private final SubmissionService service;

    SubmissionController(SubmissionService service) {
        this.service = service;
    }

    @GetMapping("/{id}")
    SubmissionDto get(@PathVariable Long id) {
        return service.getById(id);
    }
}

@Service
class SubmissionService {
    private final SubmissionRepository repository;

    SubmissionService(SubmissionRepository repository) {
        this.repository = repository;
    }

    SubmissionDto getById(Long id) {
        Submission submission = repository.findById(id)
            .orElseThrow(() ->
                new ResponseStatusException(HttpStatus.NOT_FOUND));
        return SubmissionDto.from(submission);
    }
}
```

Nếu HTTP security chỉ yêu cầu **đã đăng nhập** thì `findById(id)` chưa ràng buộc **ID được client chọn** với chủ thể. Nhưng chỉ nhìn một đoạn mã chưa đủ khẳng định BOLA nếu có authorization phù hợp ở lớp khác. Test cần xác minh policy **trên bản build đang xét**.

### 6.3. Test đỏ có control case dương

Ví dụ Spring Boot + Spring Security Test + MockMvc. Các biến `submissionAId` và `submissionBId` do fixture/test setup tạo trước, với owner đã xác minh; bỏ qua imports và setup để tập trung vào phép kiểm tra:

```java
@SpringBootTest
@AutoConfigureMockMvc
class SubmissionAuthorizationRegressionTest {
    @Autowired MockMvc mockMvc;
    @Autowired SubmissionRepository submissions;

    Long submissionAId;
    Long submissionBId;

    @BeforeEach
    void seedFixtures() {
        // Fixture trong DB test cô lập; cleanup sau mỗi test.
        submissionAId = createDraftSubmission("studentA");
        submissionBId = createDraftSubmission("studentB");

        assertThat(submissions.findById(submissionBId))
            .get().extracting(Submission::getOwnerUsername)
            .isEqualTo("studentB");
    }

    @Test
    @WithMockUser(username = "studentB", roles = "STUDENT")
    void ownerCanReadOwnSubmission() throws Exception {
        mockMvc.perform(get("/api/submissions/{id}", submissionBId))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.id").value(submissionBId));
    }

    @Test
    @WithMockUser(username = "studentA", roles = "STUDENT")
    void otherStudentCannotReadSubmission() throws Exception {
        mockMvc.perform(get("/api/submissions/{id}", submissionBId))
            .andExpect(status().isNotFound());
    }
}
```

**Giả định để ví dụ dễ đọc:** `createDraftSubmission` là helper test fixture do dự án cung cấp; entity có trường `ownerUsername`; route dùng policy trả `404` cho người không được phép. Code chưa bao gồm import, database cleanup và cấu hình bảo mật của dự án, vì vậy cần thích nghi khi triển khai.

Để chứng minh RED:

1. Chạy test trên commit lỗi, với fixture B tồn tại.
2. `ownerCanReadOwnSubmission` phải **PASS** để chứng minh endpoint/fixture hoạt động.
3. `otherStudentCannotReadSubmission` phải **FAIL vì thực tế trả `200` hoặc dữ liệu B**, chứ không phải vì lỗi kết nối DB.
4. Ghi commit, tên test, expected/actual và bằng chứng **đã che dữ liệu học viên**.

### 6.4. Sửa bằng truy vấn gắn với chủ thể

Với policy “student chỉ xem bài của mình”, thiết kế có thể là:

```java
interface SubmissionRepository
        extends JpaRepository<Submission, Long> {
    Optional<Submission> findByIdAndOwnerUsername(
        Long id, String ownerUsername
    );
}

@Service
class SubmissionService {
    private final SubmissionRepository repository;

    SubmissionService(SubmissionRepository repository) {
        this.repository = repository;
    }

    @Transactional(readOnly = true)
    SubmissionDto getForOwner(Long id, String authenticatedUsername) {
        Submission submission = repository
            .findByIdAndOwnerUsername(id, authenticatedUsername)
            .orElseThrow(() ->
                new ResponseStatusException(HttpStatus.NOT_FOUND));
        return SubmissionDto.from(submission);
    }
}

@GetMapping("/{id}")
SubmissionDto get(@PathVariable Long id, Authentication auth) {
    return service.getForOwner(id, auth.getName());
}
```

**Không lấy `authenticatedUsername` từ query parameter/body**. Nó phải xuất phát từ `Authentication` đã được xác thực bởi Spring Security. Trong hệ thống đa tenant, thêm tenant constraint theo policy; với giảng viên dùng policy riêng theo quan hệ khóa/lớp. Trên hệ thống có nhiều entrypoint (export, bulk, download), cần áp cùng ranh giới quyền ở các đường đó.

### 6.5. Test xanh không chỉ là “A nhận 404”

Trên build sửa:

- Student A xem bài B → `403`/`404` theo contract, **không thấy nội dung B**.
- Student B xem bài B → `200` và đúng dữ liệu.
- Student A xem bài A → `200`.
- Guest chưa đăng nhập → bị từ chối theo cơ chế xác thực, **khác** với quyền cấp đối tượng.
- Teacher G1/G2 → test theo quan hệ lớp/tenant nếu tính năng hỗ trợ.
- API list/export/bulk/downloading file → không lộ dữ liệu ngoài scope.

Một bản sửa chỉ chuyển `findById` thành “luôn trả 404” sẽ qua negative test nhưng **trượt positive test**. Một bản sửa chỉ ẩn field trong JSON có thể làm mất dữ liệu hiển thị nhưng vẫn ghi/đọc trái quyền ở Service; cần thêm test hậu điều kiện hoặc kiểm tra truy vấn.

### 6.6. Update trái quyền: kiểm tra DB sau request

```java
@Test
@WithMockUser(username = "studentA", roles = "STUDENT")
void cannotModifyStudentBSubmission() throws Exception {
    String before = submissions.findById(submissionBId)
        .orElseThrow().getTitle();

    mockMvc.perform(patch("/api/submissions/{id}", submissionBId)
            .with(csrf())
            .contentType(MediaType.APPLICATION_JSON)
            .content("{\"title\":\"Unauthorized change\"}"))
        .andExpect(status().isNotFound());

    String after = submissions.findById(submissionBId)
        .orElseThrow().getTitle();
    assertThat(after).isEqualTo(before);
}
```

`with(csrf())` áp dụng cho test Spring Security khi request state-changing dùng cơ chế CSRF. Với API bearer-token stateless, phải cấu hình security test tương ứng. Test giả định một controller hỗ trợ PATCH và policy phản hồi `404`. Nếu test chạy trong transaction tự rollback hoặc dùng persistence context cache entity, cần bảo đảm assertion hậu điều kiện đọc **trạng thái đã flush/commit hoặc observer thích hợp**, không chỉ một object Java đang giữ trong bộ nhớ.

**Điểm quan trọng:** lỗi phân quyền ghi có thể xảy ra ngay cả khi Controller trả status từ chối, do Service đã gửi event hoặc ghi dữ liệu trước khi kiểm tra quyền. Đối với chức năng có side effect, kiểm tra cả queue/audit/email theo policy.

## 7. Ví dụ 2 – SQL injection: kiểm tra ngữ nghĩa truy vấn chứ không chỉ rule

### 7.1. Mã không an toàn

```java
// Ví dụ cố ý sai, không dùng trong production.
List<Report> searchReports(String title) {
    String sql = "SELECT * FROM reports WHERE title = '" + title + "'";
    return jdbcTemplate.query(sql, reportRowMapper);
}
```

Ở đây dữ liệu `title` đi thẳng vào cấu trúc SQL. CodeQL có thể tìm luồng source→sink nếu query/model phù hợp; Semgrep có thể đánh dấu mẫu concatenation. Nhưng muốn kiểm chứng bản sửa, test phải xác định **kết quả truy vấn và ranh giới dữ liệu**, không chỉ quan sát rằng warning biến mất.

### 7.2. Security oracle và fixture

Tạo database test cô lập với các bản ghi:

| ID | title | owner |
| --- | --- | --- |
| 101 | `Algebra` | `studentA` |
| 102 | `O'Reilly Notes` | `studentB` |
| 103 | `Geometry` | `studentB` |

Giả định API cho phép tìm **đúng một title** và còn yêu cầu lọc owner của user đã xác thực. Chọn input chứa dấu nháy đơn **hợp lệ về nghiệp vụ** để test không tự dựa vào payload phá hoại:

```text
title = "O'Reilly Notes"
```

**Expected:** truy vấn coi toàn bộ chuỗi là giá trị, không gây SQL syntax error, không truy cập bản ghi ngoài quyền và không làm thay đổi query shape. Test owner/tenant phải độc lập với test SQL parameter binding; có prepared statement mà thiếu owner filter vẫn có thể mắc BOLA.

### 7.3. Sửa bằng parameter binding

```java
List<Report> searchReports(
        String authenticatedOwner,
        String title) {
    String sql = """
        SELECT id, title, owner
        FROM reports
        WHERE owner = ? AND title = ?
        """;
    return jdbcTemplate.query(
        sql,
        reportRowMapper,
        authenticatedOwner,
        title
    );
}
```

Các giá trị được bind bằng tham số thay vì nối chuỗi. `authenticatedOwner` phải lấy từ security context đáng tin; không nhận owner từ client làm cơ sở cấp quyền. Nếu ứng dụng cho phép lựa chọn **tên cột/ORDER BY**, placeholder `?` không thể bind SQL identifier; cần allowlist những identifier/sort options được phép và tạo câu truy vấn theo cấu trúc cố định.

### 7.4. Test hồi quy ở Repository/Service

```java
@Test
void quotedTitleIsTreatedAsDataAndOwnerScopeIsPreserved() {
    // Fixture: title O'Reilly Notes thuộc studentB.
    List<Report> forB =
        reports.searchReports("studentB", "O'Reilly Notes");
    List<Report> forA =
        reports.searchReports("studentA", "O'Reilly Notes");

    assertThat(forB).extracting(Report::getId)
        .containsExactly(102L);
    assertThat(forA).isEmpty();
}
```

Nếu test chỉ mong “không ném exception”, một bản sửa trả list rỗng cho mọi query có thể pass nhưng phá nghiệp vụ. Kết hợp trường hợp dương tìm đúng bản ghi và trường hợp âm không vượt quyền.

Nếu muốn test thao tác input có cấu trúc đặc biệt, chỉ dùng **giá trị mẫu vô hại trên database giả**, không yêu cầu người học thử payload có thể xóa dữ liệu hoặc điều khiển hệ thống thật. Với SQL injection đã được xác minh trên bản lỗi, lưu bằng chứng red bằng test cô lập; ưu tiên fix parameter binding và code review hơn là xây test dựa vào một payload duy nhất.

### 7.5. Vì sao SAST sạch chưa đủ?

Một cách sửa “né rule” bằng cách chuyển phép nối SQL vào helper có thể làm warning ban đầu biến mất nhưng vẫn còn injection. Repository integration test kiểm tra **ngữ nghĩa truy vấn**, còn CodeQL/Semgrep kiểm tra đường source→sink và các sink khác. Không tắt rule toàn repo chỉ vì một test xanh.

## 8. Ví dụ 3 – XSS và output encoding: test cả DOM và chức năng

### 8.1. Lỗi mẫu ở phía client

```javascript
// Cố ý sai: biến nội dung người dùng thành HTML.
const title = response.title;
document.querySelector("#submissionTitle").innerHTML = title;
```

Nếu `title` đến từ dữ liệu người dùng khác hoặc API ngoài tin cậy, cách dùng `innerHTML` có thể gây **DOM-based XSS** trong những ngữ cảnh nhất định. Một scanner SAST có thể phát hiện sink này, nhưng kết luận cần xem source/sanitization và cách render thực tế.

### 8.2. Sửa với API DOM phù hợp

```javascript
// Khi title là văn bản, textContent không diễn giải nó thành HTML.
const title = response.title;
document.querySelector("#submissionTitle").textContent = title;
```

Nếu tính năng thực sự cho phép **rich text**, phải dùng cơ chế sanitize đáng tin được chọn cho HTML hỗ trợ, kèm policy riêng; không thể thay toàn bộ bằng `textContent` mà không xem yêu cầu chức năng. CSP là lớp phòng vệ bổ trợ, **không thay output encoding/safe DOM APIs**.

### 8.3. Test không cần chạy mã nguy hiểm

Dùng một giá trị mẫu vô hại có ký tự HTML:

```text
title = "<strong>Algebra</strong> & Notes"
```

**Expected nếu title là văn bản:** UI hiển thị nguyên văn các ký tự `<strong>` và `</strong>`, không tạo phần tử `strong` trong vùng title. Ví dụ browser-level pseudocode:

```javascript
// Browser test pseudocode với fixture giả, không cần payload độc hại.
await page.goto(stagingTestUrl);
await page.waitForSelector("#submissionTitle");

const title = page.locator("#submissionTitle");
await expect(title).toHaveText("<strong>Algebra</strong> & Notes");
await expect(title.locator("strong")).toHaveCount(0);
```

Đây là khung test phụ thuộc Playwright/browser test runner của dự án, `stagingTestUrl` và fixture phải được cấu hình riêng. Test này kiểm tra **không diễn giải markup**, là một thuộc tính hữu ích trong phòng ngừa XSS, nhưng **không bao phủ mọi ngữ cảnh XSS** (script trong attribute, URL, template, rich text, SVG). Cần thêm ca theo ngữ cảnh dữ liệu thật; không suy từ một phép kiểm tra rằng toàn ứng dụng không còn XSS.

### 8.4. Test dương quan trọng

Nếu người dùng được phép nhập `O'Reilly & Algebra`, tiêu đề phải hiển thị đúng mà không bị mất dấu nháy, HTML entity hoặc ký tự Unicode. Bản sửa “xóa tất cả ký tự đặc biệt” có thể chặn một dấu hiệu scanner nhưng phá dữ liệu hợp lệ. Test phải kiểm tra **an toàn và tính đúng đắn của chức năng**.

## 9. Ví dụ 4 – Không lộ stack trace/secret sau khi sửa cấu hình

### 9.1. Tình huống

ZAP tìm thấy trang lỗi 500 trả `trace` và tên package Java. Mã Spring Boot có thể đặt:

```yaml
server:
  error:
    include-stacktrace: never
    include-message: never
    include-exception: false
    include-binding-errors: never
```

Đây là **cấu hình phòng vệ** cho error renderer mặc định theo các phiên bản Spring Boot hỗ trợ; nhưng custom `@ControllerAdvice` hoặc gateway vẫn có thể trả dữ liệu nhạy cảm. Chỉ thấy YAML đã đổi không có nghĩa response cuối an toàn.

### 9.2. Test HTTP response contract

```java
@Test
void unexpectedErrorDoesNotReturnInternalTrace() throws Exception {
    // Route/error fixture chỉ tồn tại trong test context.
    mockMvc.perform(get("/test-only/controlled-error"))
        .andExpect(status().isInternalServerError())
        .andExpect(jsonPath("$.code").value("INTERNAL_ERROR"))
        .andExpect(jsonPath("$.trace").doesNotExist())
        .andExpect(jsonPath("$.exception").doesNotExist())
        .andExpect(jsonPath("$.requestId").isNotEmpty());
}
```

Không tạo endpoint gây lỗi **public trong production** chỉ để test; dùng test fixture/ControllerAdvice unit test hoặc cơ chế hỗ trợ được bảo vệ. Thêm API contract tests cho 400/403/404 và **proxy-generated 502/503** khi có route chịu ảnh hưởng.

### 9.3. Secret exposure cần phản ứng rộng hơn code fix

Nếu phát hiện token còn hiệu lực trong response hoặc repository:

1. **Thu hồi/rotate credential** và đánh giá dấu hiệu sử dụng bất thường theo quy trình incident.
2. Sửa nguồn làm lộ, loại khỏi response/log/artifact; không chỉ xóa từ một commit.
3. Thêm test `secret never appears in public response` với **giá trị canary giả** trong fixture.
4. Dùng secret scanning trên code và artifact theo phạm vi; kiểm tra sanitizer/masking.
5. Xác minh credential cũ thực sự bị thu hồi bằng phương pháp được phép, và xử lý lịch sử bị lộ theo quy trình.

**Không đưa secret thật vào regression test, log CI hoặc ticket.** Test chuỗi canary được sinh cho môi trường test và tuyệt đối không có quyền truy cập production.

### 9.4. Đừng chỉ tìm một chuỗi cố định

Một assertion kiểu `response does not contain "Exception"` dễ tạo false positive với thông báo nghiệp vụ hoặc false negative khi trace bị đổi tên. Cần dùng **schema allowlist, cấu trúc lỗi mong đợi và test các trường bí mật**; lưu raw response có quyền khi cần điều tra, nhưng không phát tán.

## 10. Ví dụ 5 – CSRF, authentication và phân quyền phải được tách riêng

### 10.1. Cùng status 403 có thể có hai nguyên nhân

Giả sử `POST /api/grades/publish` là thao tác nhạy cảm:

- Spring Security có thể trả `403` vì **thiếu CSRF token** trong phiên cookie.
- Service có thể trả `403` vì user **không có quyền công bố điểm**.

Nếu test “student không được publish” gửi request không có CSRF, nó có thể pass ngay cả khi authorization ở Service **đã hỏng**. Đây là ví dụ điển hình của một negative test **xanh giả**.

### 10.2. Tách các test

```java
@Test
@WithMockUser(username = "teacherG1", roles = "TEACHER")
void csrfProtectionRejectsRequestWithoutToken() throws Exception {
    mockMvc.perform(post("/api/grades/publish")
            .contentType(MediaType.APPLICATION_JSON)
            .content("{\"courseId\":\"C7\"}"))
        .andExpect(status().isForbidden());
}

@Test
@WithMockUser(username = "studentA", roles = "STUDENT")
void studentCannotPublishEvenWithValidCsrfToken() throws Exception {
    mockMvc.perform(post("/api/grades/publish")
            .with(csrf())
            .contentType(MediaType.APPLICATION_JSON)
            .content("{\"courseId\":\"C7\"}"))
        .andExpect(status().isForbidden());
}
```

Mẫu giả định API dùng cookie session + CSRF và policy chỉ Teacher được publish đúng khóa học. Cần thêm **positive test** chứng minh Teacher G1 có quyền trên C7 thực hiện được với CSRF hợp lệ, cùng negative test Teacher G2 không phụ trách C7 dù có role TEACHER. Nếu API dùng bearer token stateless hoặc kiến trúc không dùng CSRF token theo cách này, test CSRF cần thay bằng cơ chế phòng vệ thực tế; **không tùy tiện tắt CSRF chỉ để một test pass**.

### 10.3. Giả lập danh tính không bằng E2E token thật

`@WithMockUser` hữu ích cho policy/MockMvc test, nhưng **không chứng minh** JWT signature, audience, issuer, token expiry hoặc gateway forwarding được cấu hình đúng. Cần test xác thực tích hợp dùng token test do identity provider test phát hành (hoặc contract test tương ứng) trong phạm vi được phép. Phân biệt:

| Lớp test | Chứng minh | Không tự chứng minh |
| --- | --- | --- |
| `@WithMockUser` | Logic authorization khi security context có principal | Xác thực token thật ở gateway/IdP |
| Spring Security filter test | Cấu hình filter/CSRF/session của app | Cấu hình CDN/edge và real IdP |
| E2E staging | Luồng authn/authz qua deployment | Mọi role, tenant, timeout và cache đều an toàn |

Đối với finding BOLA, ưu tiên test **quyền đối tượng** độc lập với test token để tránh nhầm lỗi authentication thành “đã chặn BOLA”.

## 11. Ví dụ 6 – Upload, queue và xử lý bất đồng bộ: kiểm tra hậu điều kiện

Một endpoint `POST /api/uploads` trả `202 Accepted` khi đã lưu tệp vào vùng cách ly và tạo job. Worker sau đó kiểm tra nội dung, tạo artifact và cập nhật trạng thái. Một bản sửa có thể thay Controller để từ chối file sai loại, nhưng **lỗi thực** nằm ở worker vẫn cho công bố artifact khi scan `REJECTED` hoặc khi event cũ được giao lại.

### 11.1. Invariant theo vòng đời

```mermaid
stateDiagram-v2
    [*] --> STAGED: Nhận file vào quarantine
    STAGED --> QUEUED: Tạo job
    QUEUED --> SCANNING: Worker nhận job
    SCANNING --> PROCESSING: Chính sách file đạt
    SCANNING --> REJECTED: Chính sách file không đạt
    PROCESSING --> COMPLETED: Artifact đã lưu an toàn
    PROCESSING --> FAILED: Xử lý thất bại
    QUEUED --> CANCEL_REQUESTED: Chủ job yêu cầu hủy
    PROCESSING --> CANCEL_REQUESTED: Nếu hỗ trợ hủy
    CANCEL_REQUESTED --> CANCELED: Hủy có hiệu lực
    COMPLETED --> [*]
    REJECTED --> [*]
    FAILED --> [*]
    CANCELED --> [*]
```

Những bất biến cần test:

1. File ở `STAGED/QUEUED/SCANNING` **không thể tải công khai**.
2. Verdict `REJECTED` không thể chuyển thành `COMPLETED` chỉ vì callback đến muộn.
3. Job `CANCELED` không được hồi sinh bằng event retry cũ.
4. Hai worker nhận cùng job không tạo hai logical results hay gửi thông báo trùng ngoài policy.
5. User A không thể xem/hủy/tải job B (BOLA tại status, cancel, download).
6. `COMPLETED` chỉ được ghi sau khi kết quả tồn tại bền vững và đủ điều kiện công bố.

Đây là mô hình minh họa; **quyền hủy khi đã xử lý một phần**, chính sách retry và thời điểm đánh giá quyền phải được chủ ứng dụng xác định.

### 11.2. Test fake scanner: đường từ chối

```text
Given:
  job J belongs to studentA, state SCANNING
  object version V exists in private test storage
  scanner stub returns REJECTED for V

When:
  worker.handle(jobId=J, objectVersion=V)

Then:
  state(J) == REJECTED
  no public/signed download URL is issued
  no published artifact exists
  no "upload complete" notification was emitted
  original object remains private or is cleaned per policy
```

**Test RED:** trên bản lỗi, scanner trả `REJECTED` nhưng worker vẫn cập nhật `COMPLETED` hoặc API tạo signed URL dùng được. **Test GREEN:** trên bản sửa, status và artifact thực tế đáp ứng tất cả bất biến.

Test chỉ mock `status() == REJECTED` mà không kiểm tra khả năng tải artifact có thể bỏ sót **publish-before-scan**, vì code download không nhất thiết đọc cùng state gate.

### 11.3. Duplicate delivery và cancel race

```text
Given job J ở SCANNING và event E(job=J) hợp lệ:
  call worker.handle(E) twice
  assert logical result count == 1
  assert state transition is valid
  assert emitted completion events respect deduplication policy

Given job J đã CANCELED:
  deliver a delayed "scan passed" event
  assert state(J) remains CANCELED
  assert no public artifact is created
```

Để ổn định, dùng test broker hoặc testcontainers theo dự án, **event ID cố định trong fixture**, unique constraint, conditional update và fake clock. Không dựa vào `Thread.sleep(10000)` với hy vọng queue sẽ hoàn thành đúng lúc. Nếu test phải chờ xử lý async, dùng polling có **deadline và backoff hữu hạn**, ghi lý do timeout để phân biệt lỗi logic và lỗi hạ tầng.

### 11.4. Tránh “fix” bằng cách làm mất tính năng

Nếu cách sửa ngừng mọi worker để không còn file nguy hiểm được công bố, negative test có thể xanh nhưng tính năng upload không hoạt động. Cần positive test với tệp **hợp lệ, vô hại** đi tới `COMPLETED`, có artifact tải được bởi đúng owner; đồng thời tệp không hợp lệ không thể tải.

## 12. SAST regression với Semgrep: test rule chứ không chỉ nhìn số findings

### 12.1. Rule review và rule bảo mật có độ chắc chắn khác nhau

Ví dụ một rule Semgrep đơn giản để **định vị nơi cần rà soát**:

```yaml
rules:
  - id: spring-repository-findbyid-authz-review
    languages: [java]
    severity: INFO
    message: >-
      Review object-level authorization for resources loaded by ID.
    pattern: $REPO.findById($ID)
```

Rule match `findById` không có nghĩa tất cả các lần dùng là BOLA: có thể đã xác minh quyền ở Service trước đó, tài nguyên public hoặc code test. Ngược lại, một đường nguy hiểm có thể dùng native SQL, helper hoặc `getReferenceById`, khiến rule này bỏ sót. **Đừng gate release dựa trên mọi match `findById` như một finding xác nhận.**

Với mỗi rule tự viết, cần hai nhóm regression:

- **Test dương cho rule:** đoạn mã thật sự có pattern mà rule muốn phát hiện.
- **Test âm cho rule:** đoạn mã hợp lệ hoặc đã an toàn không bị match sai, trong giới hạn ngữ nghĩa rule.

### 12.2. Ví dụ kiểm thử Semgrep rule

Sau khi tạo rule thích hợp trong repository mà nhóm sở hữu, có thể viết fixture rule test:

```java
class RuleExamples {
    void unsafePattern(Repository repo, Long id) {
        // ruleid: spring-repository-findbyid-authz-review
        repo.findById(id);
    }

    void safePattern(Repository repo, Long id, String user) {
        // ok: spring-repository-findbyid-authz-review
        repo.findByIdAndOwnerUsername(id, user);
    }
}
```

Ví dụ marker `ruleid`/`ok` minh họa cách gắn expected match cho một **rule pattern**. Lưu ý tên method là ví dụ giả định, mã không đầy đủ class/interface/import. Test âm ở trên chỉ chứng minh **rule không match** cách viết `findByIdAndOwnerUsername`; nó **không chứng minh** user được lấy từ nguồn tin cậy hoặc tenant được lọc đúng.

Có thể chạy trên repository thực đã lưu các fixture:

```bash
semgrep test --config rules/
semgrep scan --config rules/spring-authz-review.yml --json .
```

Cú pháp/lựa chọn tham số nên được đối chiếu với **phiên bản Semgrep hiện dùng**. Ví dụ này **không tạo file nào khác trong nhiệm vụ viết tài liệu hiện tại**. Kết quả rule test cần được lưu cùng bản rule/scan version và test fixtures.

### 12.3. Sau fix, rule biến mất có ý nghĩa gì?

Ba trường hợp:

| Trường hợp | Có thể kết luận | Còn cần làm gì |
| --- | --- | --- |
| Rule đúng, mã nguy hiểm đã thay bằng truy vấn scoped/test pass | Tín hiệu khắc phục mạnh hơn | Retest hành vi và các đường khác |
| Rule không match vì mã được đưa vào helper | Không chứng minh lỗi biến mất | Trace source→sink và chạy semantic regression |
| Rule không chạy do config/runner fail | Không có dữ liệu scan | Sửa runner/coverage trước khi gate |

**Giá trị lớn nhất của test bảo mật là kiểm tra hành vi bất biến**, không phải viết mã mới để tránh match chuỗi cảnh báo.

## 13. CodeQL regression: giữ đúng query, database và code path

CodeQL phân tích đường dữ liệu trong mã dựa trên database và query pack/suite. Khi CodeQL phát hiện SQL injection hoặc một đường dữ liệu rủi ro, regression cần giữ:

1. **Query identity:** query ID, pack/suite và version đã chạy.
2. **Database identity:** repo, language, build command/module coverage và commit.
3. **Finding identity:** source, sink, path hoặc location ổn định theo code.
4. **Sửa nguyên nhân:** parameter binding, authorization hoặc validation phù hợp; không chỉ đổi tên method.
5. **Test query nếu custom:** fixture có expected results và case dương/âm.
6. **Behavior regression:** unit/integration/HTTP test chứng minh kết quả có nghĩa.

### 13.1. Lưu ý về SARIF và fingerprint

CodeQL thường xuất kết quả ở dạng SARIF hoặc qua code scanning platform. Khi mã được refactor, vị trí dòng có thể đổi, nên **không coi một finding không còn ở line cũ là đã fix**. So sánh rule ID, source→sink, commit/build và đường thực thi; nếu thay đổi code khiến query chưa model được framework mới, ghi `coverage gap`.

### 13.2. Ví dụ chuỗi kiểm tra trên dự án đã cấu hình

```text
CodeQL baseline:
  Finding F: HTTP-controlled value --> string-built SQL sink
  build: vulnerable-commit

Remediation:
  replace string-built SQL with bind variables
  update repository test and HTTP regression test

CodeQL after fix:
  same relevant query/suite and module scope
  F no longer appears at the vulnerable sink
  scanner exit / database build status = healthy

Runtime check:
  test with quoted title preserves exact-match semantics
  owner/tenant filters still work
  application build is the version actually deployed
```

Nếu tổ chức viết **custom CodeQL query**, dùng query test infrastructure tương ứng, ví dụ lệnh `codeql test run` trên thư mục test được chuẩn bị trong repository. Không khẳng định mọi lỗi BOLA tùy biến đều được query chuẩn của CodeQL nhận diện. **CodeQL clean + behavioral regression green** là bằng chứng mạnh hơn một trong hai riêng lẻ.

### 13.3. Hạn chế của SAST trong quy trình fix verification

SAST không tự nhìn thấy header do CDN thêm sau response, quyền IAM của object storage thực tế, môi trường runtime chưa được build hoặc hành vi DAST phụ thuộc nhiều bước. Khi finding liên quan những thành phần đó, bổ sung kiểm tra cấu hình/deployment và integration tests tương ứng.

## 14. DAST regression bằng OWASP ZAP và API test

### 14.1. DAST không phải “quét lại bất kỳ URL nào”

Để retest finding bằng ZAP:

1. Xác nhận **target, scope và build** đúng bản sửa.
2. Cấu hình context/authentication phù hợp với tài khoản test; kiểm tra marker `/api/me` hoặc endpoint tương đương để chứng minh session đúng.
3. Thiết lập **precondition** (object owner, state, tenant, dữ liệu mẫu).
4. Gửi lại request **đã xác minh trên bản lỗi** bằng cách được phép trong staging.
5. Xác minh response **và hậu điều kiện** hoặc test hook được phê duyệt.
6. Thử thêm positive case và alternate entrypoints.
7. Chạy passive/baseline nếu cần; active scan chỉ trong scope có phê duyệt và kế hoạch giới hạn tác động.
8. Lưu kết quả, scanner version/rule set, authenticated coverage và ghi lý do nếu không thể replay.

Đối với lỗi logic nghiệp vụ, có thể cần **kịch bản nhiều request/tài khoản** mà ZAP active scan tổng quát không tự sinh ra. DAST giúp tái hiện HTTP, nhưng người kiểm thử phải cung cấp policy/fixture.

### 14.2. Ví dụ request BOLA dùng hai danh tính

Kiểm tra cho phép:

```http
GET /api/submissions/TEST-B-42 HTTP/1.1
Host: staging.learning.example.test
Authorization: Bearer <student-B-test-token>
```

Kỳ vọng: B có thể đọc đúng bản ghi của B.

Kiểm tra từ chối:

```http
GET /api/submissions/TEST-B-42 HTTP/1.1
Host: staging.learning.example.test
Authorization: Bearer <student-A-test-token>
```

Kỳ vọng: A bị từ chối theo contract; không nhận data/metadata B. `TEST-B-42` và token là **placeholder của tài khoản/tài nguyên thử nghiệm**, không phải ID production. Nếu cả hai request đều redirect tới login, retest chưa có giá trị: phải sửa authentication/session.

### 14.3. ZAP baseline chỉ là phần bổ trợ

Với target staging public đã cho phép kiểm tra, một baseline/passive scan ví dụ:

```bash
zap-baseline.py \
  -t https://staging.learning.example.test \
  -J zap-baseline-report.json
```

Lệnh trên minh họa công cụ ZAP packaged trong môi trường có script `zap-baseline.py`; muốn chạy trên máy thực cần runner và cấu hình target đúng, phân quyền và network thích hợp. Baseline/passive **không tự đăng nhập và kiểm tra BOLA** nếu chưa cấu hình context/automation; nó không thay script API regression có hai danh tính.

Với lỗi XSS/CSRF/SQLi, active scan có thể hỗ trợ trên staging nhưng vẫn phải kiểm soát side effects và xác định đúng phát hiện. **Không dùng ZAP active scan tùy tiện trên production**, nhất là endpoint upload, thanh toán, xóa, gửi email hoặc quản trị.

### 14.4. Bộ retest phải ghi nhận sự khác biệt có lý do

| Điểm so sánh | Trước sửa | Sau sửa | Bằng chứng |
| --- | --- | --- | --- |
| Build | Vulnerable commit | Fixed commit/image | CI artifact/deployment |
| User | Student A | Student A | Authenticated context |
| Resource | Bài của B | Cùng fixture B | Seed/owner metadata |
| Request | GET `/submissions/B` | Cùng request | Sanitized request |
| Response | `200` + dữ liệu B trái quyền | `403`/`404`, không có dữ liệu B | Sanitized response |
| Control | B đọc được B | B vẫn đọc được B | Positive test |
| Postcondition | Không áp nếu chỉ đọc | Không lộ cache/log khác | API/observability phù hợp |
| Scanner | Alert có bằng chứng | Scan kết thúc, route covered | Coverage/report |

**Không kết luận fixed** nếu chỉ khác môi trường, role, feature flag, endpoint hoặc object owner. Khi payload/response không thể phát lại nguyên xi vì dữ liệu nhạy cảm, tạo fixture tương đương và ghi giới hạn so sánh.

## 15. Biến một phát hiện thủ công thành regression test tự động

### 15.1. Các bước chuyển đổi

1. **Tách giả thuyết bảo mật** khỏi biểu hiện: “Student A xem được report B” khác với “GET trả 200”.
2. **Giảm mẫu tái hiện:** giữ role, object owner và state tối thiểu cần thiết; bỏ dữ liệu cá nhân thật.
3. **Cố định chính sách expected:** xin xác nhận từ chủ chức năng khi quyền có ngoại lệ.
4. **Chọn tầng test:** policy unit, MockMvc, repository và E2E theo nơi kiểm soát quyền.
5. **Tạo precondition assert:** chắc chắn B tồn tại và không thuộc A.
6. **Tái hiện RED an toàn:** ghi expected và actual, loại trừ lỗi fixture/authn.
7. **Sửa root cause:** tránh chỉ chặn một ID/payload duy nhất.
8. **Chạy GREEN + controls:** test negative, positive, hậu điều kiện, alternate path.
9. **Gắn ID và ownership:** finding → test name → issue/PR → build → deployment → retest evidence.
10. **Đưa vào CI:** test chạy tự động, có kiểm soát skip và báo thất bại có ý nghĩa.

### 15.2. Quy tắc đặt tên và nguồn gốc test

Một cấu trúc có thể dùng:

```text
tests/
  security/
    authz/
      SubmissionAuthorizationRegressionTest
    input/
      ReportSearchParameterBindingTest
    browser/
      SubmissionTitleEncodingTest
    workflow/
      UploadWorkerStateRegressionTest
```

Các đường dẫn trên chỉ minh họa **cách tổ chức trong repository dự án**. Trong nhiệm vụ tài liệu này, worker chỉ ghi đúng Markdown/YAML được giao; không tạo thư mục test, không chạy build.

Ví dụ test names tốt:

- `FINDING_1042_student_cannot_read_other_students_submission`
- `FINDING_1051_quoted_report_title_is_bound_as_value`
- `FINDING_1060_rejected_upload_never_creates_download_url`

Tên nên phản ánh **bất biến** và hành vi, không chỉ “security bug fixed”.

### 15.3. Phân biệt “đã có test” và “test đang bảo vệ”

Một test chỉ có tên trong repository nhưng bị `@Disabled` hoặc chỉ chạy trên máy người phát triển không đủ để ngăn tái diễn. Trong CI cần kiểm tra:

- Test thực sự được discovery và chạy; số lượng test không giảm bất thường.
- Test dùng fixture riêng, không phụ thuộc thứ tự hoặc dữ liệu production.
- Test báo fail khi security invariant bị phá.
- Runner có dependency/secret test đúng và không in secrets.
- Failure không bị che bằng `|| true`, `continue-on-error` vô điều kiện hoặc skip vì môi trường.
- Có log/artifact để phân biệt failure logic với failure hạ tầng.

Nếu cần tạm quarantine một test flaky, phải có owner, thời hạn, lý do và **biện pháp kiểm chứng thay thế** cho rủi ro đó.

## 16. Chống test xanh giả, test flaky và overfitting

### 16.1. Ba kiểu test có thể làm nhóm tưởng đã sửa

| Test xấu | Vì sao sai | Cách cải thiện |
| --- | --- | --- |
| `assert status != 200` cho BOLA | 302 login, 404 route mất, 500 server error đều pass | Kiểm tra authn, fixture, status đúng contract và positive control |
| `assert scanner findings == 0` | Scanner có thể không chạy hoặc mất coverage | Check execution health, scanned files/routes, policy assertions |
| `assert no "Exception" string` | Có thể miss dữ liệu rò rỉ khác hoặc chặn text hợp lệ | Error schema allowlist, public fields và test input/outputs |
| Chỉ test payload từng gây lỗi | Code có thể chặn đúng chuỗi nhưng không sửa root cause | Property/invariant tests, parameter binding và alternate inputs |
| Chỉ test API detail | List/export/bulk/worker vẫn có thể lỗi | Inventory các entrypoint cùng data |
| Chỉ test người không có quyền | Có thể chặn mọi user | Positive test cho người có quyền |
| Chỉ test response status | Side effect có thể đã xảy ra | Kiểm tra DB, event, cache và file |
| Chỉ test unit dùng mock policy | Route thật có thể bỏ qua policy | Integration test SecurityFilterChain và endpoint |

### 16.2. Ổn định test bất đồng bộ và thời gian

Test flaky không chỉ làm khó CI; đội có thể quen việc rerun tới khi xanh và bỏ qua lỗi bảo mật thật. Những biện pháp:

1. Inject `Clock` thay vì phụ thuộc thời gian thực khi kiểm thử expiry/session/retry.
2. Seed dữ liệu bằng transaction/fixture độc lập; dọn sau mỗi test.
3. Dùng polling bounded với predicate trạng thái và timeout rõ ràng cho worker, không `sleep` tùy ý.
4. Fake hoặc isolate các API ngoài có hành vi không ổn định; chạy integration thật theo tầng phù hợp.
5. Không dựa vào thứ tự test hoặc job ID ngẫu nhiên mà không lưu mapping.
6. Với race condition, dùng barrier/latch/test hook phù hợp để tái hiện các điểm cạnh tranh.
7. Thu logs đã masking và thời điểm event để phân biệt state machine lỗi với runner quá tải.

### 16.3. Test mutation có mục đích

Một cách đánh giá chất lượng test là **thử tạo lại biến thể lỗi một cách an toàn trong môi trường cô lập**:

- Tạm bỏ owner constraint trong một nhánh test disposable.
- Tạm thay parameter binding bằng một helper không an toàn trong fixture.
- Tạm cho worker publish trước scan trong stub.

Regression test phải **phát hiện sự vi phạm**. Việc này tương tự *mutation testing* chuyên biệt cho security invariant. **Không thực hiện mutation trên nhánh production hay target public**, không giữ lại mã lỗi, và không cần thực hiện nếu chính sách của tổ chức không cho phép. Test chỉ xanh trên bản sửa mà không đỏ khi invariant bị phá có thể chưa đủ sức bảo vệ.

### 16.4. Tránh sửa test để hợp thức hóa lỗi

Khi bản sửa thất bại, không nên:

- Đổi expected `403` thành `200` chỉ vì endpoint đang trả 200.
- Bỏ assertion owner/tenant hoặc field nhạy cảm.
- Gắn `@Disabled`, skip hoặc suppress mà không có đánh giá.
- Đổi fixture thành tài nguyên không tồn tại để test pass.
- Chỉ chạy test trên bản fake không chứa đường code lỗi.

Nếu chính sách nghiệp vụ thực sự thay đổi, phải **lưu quyết định đã duyệt**, cập nhật contract và kiểm chứng các luồng liên quan; không âm thầm thay test để theo kịp bug.

## 17. Kiểm thử hồi quy theo ranh giới khác nhau

### 17.1. Ma trận gợi ý

| Finding | Test tối thiểu | Test bổ sung có giá trị |
| --- | --- | --- |
| BOLA trên GET | A/B object-scoped MockMvc; positive/negative | Export/list, tenant, cache, API staging |
| BFLA trên POST | Role thấp có credential hợp lệ bị deny | Đúng role đúng object/state được allow; audit event |
| SQL injection | JDBC integration với input có ký tự đặc biệt | Source→sink SAST, DB dialect thật, access scope |
| Stored XSS | Safe DOM output với text fixture | Browser test theo ngữ cảnh template, CSP bổ trợ |
| CSRF | State-changing request thiếu/bị sai token bị reject theo architecture | Request hợp lệ + kiểm tra side effect |
| Verbose stack trace | JSON error contract và 500 fixture | Proxy error page, 404, upload/parser errors |
| Missing CSP framing | Header + browser iframe blocked | Allowed portal widget, nested frame, CDN |
| Secret leakage | Canary không có trong response/artifact | Rotation/incident process cho secret thật; access audit |
| Upload path traversal | Server-generated file key; sandbox test | Object store isolation, cleanup, file type validation |
| Async workflow race | Concurrent state transition + duplicate events | E2E worker/status/download, cancel/timeout |
| CVE trong dependency | SCA/SBOM + artifact version khắc phục | Integration compatibility, runtime deploy verification |
| Insecure default config | Static config rule + effective runtime response | Env override, proxy, container image drift |

**Thời gian test và phạm vi cần cân đối theo rủi ro.** Không phải finding nào cũng cần full browser test, nhưng finding đã dẫn tới rò dữ liệu người dùng hoặc thực thi trái quyền nên có behavioral regression ít nhất tại ranh giới bị ảnh hưởng.

### 17.2. Test theo tập quyền và trạng thái

Đối với authorization hoặc nghiệp vụ có trạng thái, một test case có thể biểu diễn:

\[
T=(\mathrm{subject},\mathrm{action},\mathrm{object},\mathrm{state},
\mathrm{expected},\mathrm{postcondition})
\]

Ví dụ:

| Case | Subject | Action | Object/state | Expected |
| --- | --- | --- | --- | --- |
| AUTH-01 | Student A | GET | Submission A/DRAFT | Allow |
| AUTH-02 | Student A | GET | Submission B/DRAFT | Deny |
| AUTH-03 | Student A | PATCH | Submission B/DRAFT | Deny + no write |
| AUTH-04 | Student A | PATCH | Submission A/GRADED | Deny + no write |
| AUTH-05 | Teacher G1 | GRADE | Khóa C7 phụ trách/SUBMITTED | Allow |
| AUTH-06 | Teacher G2 | GRADE | Khóa C7 không phụ trách/SUBMITTED | Deny |
| AUTH-07 | Guest | GET | Bài riêng tư | Deny |
| AUTH-08 | Student A | EXPORT | Lớp/tenant khác | Deny |

Không đếm “có 8 test” là đủ an toàn nếu chính sách còn các quan hệ/quyền khác. Bao phủ theo **policy decisions và trust boundaries**, không chỉ theo số dòng code hay số request.

## 18. Test trong CI/CD: chặn regression mà không che scan failure

### 18.1. Các giai đoạn nên tách

| Giai đoạn | Hoạt động | Đầu ra cần giữ |
| --- | --- | --- |
| **Pull request** | Unit/policy/repository/MockMvc regressions; Semgrep và CodeQL trên source | Test result, SAST findings, commit |
| **Build/package** | Integration test DB/queue/storage nếu cần; package đúng version | Artifact digest, test coverage |
| **Deploy staging** | Xác minh version, profile, config, auth context và test fixture | Deployment ID và trạng thái môi trường |
| **DAST / API retest** | ZAP/passive và kịch bản HTTP đã xác minh | Sanitized response, run ID, coverage |
| **Pre-release decision** | Security gate, risk acceptance hoặc yêu cầu fix thêm | Owner, decision, lý do và expiry |
| **Post-release / scheduled** | Smoke/security regression theo phạm vi được phép | Drift status, recurrence, incident signals |

Việc PR có regression test xanh không chứng minh production đã nhận bản sửa; việc staging pass cũng không chứng minh mọi replica hoặc cấu hình edge của production đồng nhất. Gắn bằng chứng với **artifact/build**, rồi kiểm tra rollout theo quy trình phát hành.

### 18.2. Ví dụ GitHub Actions cho test Java

```yaml
name: security-regression-example
on:
  pull_request:
  workflow_dispatch:

jobs:
  java-regression:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: "21"
      - name: Run application and security regression tests
        run: ./mvnw -B verify
```

**Ví dụ chỉ minh họa luồng CI:** dự án phải có Maven Wrapper, JDK phù hợp và cấu hình test đúng. Workflow production cần pin phiên bản/action theo chính sách supply-chain của tổ chức, thiết lập dependency/service containers khi integration test cần và bảo vệ secrets. `verify` là phase Maven, **không tự bảo đảm** các test bảo mật đã được phát hiện/chạy hoặc SAST/DAST đã hoàn tất.

### 18.3. SAST và DAST không nên được “gộp pass” thiếu ngữ cảnh

Một pipeline đầy đủ có thể xuất các trường:

```yaml
build:
  commit: "fixed-commit-example"
  artifact_digest: "sha256:example-not-a-real-hash"
unit_regression:
  status: "passed"
  tests_discovered: 120
  tests_executed: 120
security_cases:
  red_evidence: "historical_verified"
  fixed_build_result: "passed"
  negative_cases: 14
  positive_cases: 10
sast:
  semgrep_execution: "completed"
  codeql_execution: "completed"
  relevant_queries_covered: true
dast:
  execution: "completed"
  target: "staging"
  authenticated_context: "verified"
  vulnerable_route_retested: true
coverage:
  alternate_exports: "partial"
  async_workers: "not_applicable"
finding:
  id: "FINDING-EXAMPLE-1042"
  decision: "pending_verifier_signoff"
```

Đây là **mẫu dữ liệu giả**, không phải báo cáo chạy thật. Số lượng case không nói lên chất lượng nếu precondition không được kiểm tra. Khi `alternate_exports: partial`, cần review phạm vi rủi ro trước khi đóng finding; **không tự động coi finding đã hoàn toàn được xác minh**.

### 18.4. Quality gate cần ba chiều độc lập

```mermaid
flowchart TD
    A["CI security checks"] --> B{"Test/scanner chạy đủ?"}
    B -->|"Không"| C["INCOMPLETE / TOOL ERROR<br/>không báo security PASS"]
    B -->|"Có"| D{"Security regression<br/>đã exercise đúng scope?"}
    D -->|"Không"| E["COVERAGE GAP<br/>bổ sung fixture/test"]
    D -->|"Có"| F{"Có invariant failure<br/>hoặc confirmed finding?"}
    F -->|"Có"| G["SECURITY FAIL<br/>sửa và retest"]
    F -->|"Không"| H["PASS trong scope được duyệt<br/>kiểm tra deployment & sign-off"]
```

Không viết logic kiểu **scanner command lỗi thì vẫn tiếp tục và xuất report rỗng với status pass**. Dùng trạng thái riêng cho:

- `execution = completed | partial | canceled | tool_error`.
- `coverage = sufficient | incomplete | blocked | unknown`.
- `security = pass_in_scope | confirmed_fail | needs_triage`.
- `closure = pending | verified | risk_accepted`.

Phải phân biệt test bị skip, bị timeout hoặc cần credentials bị mất với test đã chạy và chứng minh hành vi đúng.

## 19. Bằng chứng retest và tiêu chí đóng finding

### 19.1. “Fixed”, “mitigated”, “verified” không đồng nghĩa

| Trạng thái | Ý nghĩa | Điểm còn thiếu |
| --- | --- | --- |
| `in_progress` | Đang sửa | Chưa có artifact cố định |
| `fixed_in_code` | Code/config thay đổi trên nhánh/PR | Chưa xác minh deploy |
| `mitigated` | Kiểm soát giảm rủi ro đang hoạt động | Root cause có thể vẫn tồn tại |
| `deployed` | Artifact sửa đã tới môi trường đích | Chưa retest đúng hành vi |
| `verified` | Test/DAST/integration và postcondition đủ scope đã đạt | Có thể cần reviewer/sign-off |
| `closed` | Hoàn tất theo chính sách và có audit trail | Vẫn cần giữ regression test |
| `risk_accepted` | Chấp nhận rủi ro có thời hạn, có phê duyệt | **Không** có nghĩa là fixed |

Một bản sửa BOLA có thể được deploy lên staging nhưng chưa lên production. Không đóng finding production chỉ vì staging pass nếu tiêu chí đóng yêu cầu production rollout; đồng thời không replay tình huống nguy hiểm lên production nếu không được phép. Dùng deployment evidence, smoke tests an toàn và observability theo chính sách.

### 19.2. Hồ sơ đóng finding

```yaml
finding_id: "FINDING-EXAMPLE-1042"
service: "learning-api-example"
environment: "staging"
security_property: "Only the owner can access a submission"
original_observation:
  build: "vulnerable-commit"
  confirmed_by: "authorized-api-test"
  evidence_ref: "redacted-red-evidence"
remediation:
  code_change: "owner-scoped repository lookup"
  pull_request: "internal-PR-reference"
  fixed_commit: "fixed-commit"
regression:
  test_names:
    - "ownerCanReadOwnSubmission"
    - "otherStudentCannotReadSubmission"
    - "cannotModifyStudentBSubmission"
  red_result: "verified_on_isolated_vulnerable_build"
  green_result: "passed_on_fixed_build"
  positive_controls: "passed"
  postconditions: "verified"
verification:
  deployed_build: "fixed-commit"
  dast_retest: "passed_in_scope"
  authenticated_context: "verified"
  coverage_gaps: []
  verifier: "appsec-reviewer"
  verified_at: "2026-12-07T14:00:00+07:00"
decision:
  status: "verified"
  exception: null
```

Các ID và thời gian chỉ mang tính minh họa. Không lưu request chứa token thật hoặc dữ liệu cá nhân trong metadata chia sẻ. Người xác minh phải kiểm tra **bằng chứng thật** chứ không chỉ tick một ô `verified=true` do chính patch author tạo.

### 19.3. Dấu hiệu không được đóng

- SAST rule không còn báo nhưng behavior test còn thất bại.
- Scanner báo `0 alerts` nhưng authentication không hoạt động.
- Test xanh vì tài nguyên seed không tồn tại hoặc feature bị tắt ngoài policy.
- Chỉ sửa một route, đường export/bulk/worker vẫn có cùng nguyên nhân.
- Bản sửa đã merge nhưng deployment đích chưa chạy bản sửa.
- Người dùng trái quyền không nhận data nhưng side effect đã xảy ra.
- Fix tạo regression chức năng nghiêm trọng, chưa có phương án đáp ứng chính sách.
- Chưa có owner/verifier hoặc evidence đã bị che đến mức không thể kiểm tra lại.

Nếu một trong các điều kiện trên xuất hiện, ghi trạng thái `incomplete`, `needs_investigation` hoặc `reopen` theo workflow. Không đánh dấu `false_positive` để né việc viết test.

## 20. Case study xuyên suốt: sửa BOLA trên bảng điểm và chứng minh không tái xuất

### 20.1. Bối cảnh

Một nền tảng học tập giả định có API `GET /api/grades/{id}`. Học viên A và B có điểm riêng; chỉ chủ sở hữu, giảng viên phụ trách hoặc quản trị viên theo chính sách mới được xem. Một kiểm thử thủ công với hai tài khoản **do nhóm test quản lý** phát hiện:

```text
GET /api/grades/GRADE-B-TEST
Authenticated as studentA

Observed on vulnerable staging build:
  HTTP 200
  Body contains grade belonging to studentB

Expected:
  Deny, no grade data in response
```

Đây là mô tả tình huống giả định, không phải dữ liệu thật. ID và điểm không cần trích nguyên văn trong báo cáo. Lỗi có thể do Service gọi `findById` mà thiếu owner/tenant filter.

### 20.2. Plan thực thi

| Bước | Việc làm | Bằng chứng |
| --- | --- | --- |
| **1. Xác minh** | Xác nhận chính sách theo subject/grade/course/tenant | Decision table do owner phê duyệt |
| **2. Fixture** | Seed studentA, studentB, teacherG1, gradeB | Owner và quan hệ có thể assert |
| **3. RED** | A GET gradeB trên isolated vulnerable build | Expected deny, actual 200 |
| **4. Positive** | B GET gradeB | 200 đúng dữ liệu và field được phép |
| **5. Fix** | Truy vấn scoped + policy teacher/course/tenant | Code review và unit tests |
| **6. GREEN** | A bị deny; B được allow; G1 đúng lớp được allow | MockMvc/integration test |
| **7. Alternate paths** | List/export/bulk/CSV có scope nhất quán | Test tương ứng |
| **8. Runtime** | Deploy đúng fixed build lên staging, auth context A/B/G1 | API/DAST evidence |
| **9. Retest** | Đọc status/body và xác nhận không lộ qua API/cache khác | Sanitized response và run ID |
| **10. Close & retain** | AppSec sign-off, test được chạy trong CI | Linked issue/PR/build |

### 20.3. Hai cách sửa không đạt

**Cách sửa 1:** luôn trả `404` cho mọi role. Negative test xanh, nhưng positive test B đọc điểm của B thất bại → **không đạt**.

**Cách sửa 2:** chỉ ẩn field `gradeValue` khỏi JSON ở GET detail nhưng export CSV vẫn lộ điểm và repository vẫn trả toàn bộ bản ghi. Scanner có thể không phát hiện cùng pattern, nhưng **bất biến quyền vẫn sai** → **không đạt**.

### 20.4. Cách sửa phù hợp hơn

Chính sách cần được thực thi trên dữ liệu thực:

```text
allowReadGrade(actor, grade):
  isOwner = actor.id == grade.studentId
  isTeacher = actor.role == TEACHER
              AND actor teaches grade.course
  isScopedAdmin = actor.role == ADMIN
                  AND actor.tenant == grade.tenant
                  AND actor has read-grade permission

  return actor.tenant == grade.tenant
         AND (isOwner OR isTeacher OR isScopedAdmin)
```

Pseudocode phản ánh **chính sách ví dụ**; code thật cần xác minh danh tính và quan hệ từ backend/DB hoặc policy store đáng tin. Việc gọi hàm policy ở Controller mà bỏ qua trong worker/export có thể vẫn để lỗ hổng. Nếu permission thay đổi theo state/expiry, bổ sung điều kiện đó và test các chuyển trạng thái.

### 20.5. Quyết định đóng

Khi tìm được bằng chứng RED trên bản lỗi, GREEN trên bản sửa, positive/negative/alternate-path tests pass, đúng build đã deploy và AppSec xác minh hành vi staging theo scope, finding có thể tiến tới **verified**. Nếu production rollout chưa hoàn tất, có thể ghi `staging_verified / production_pending` theo chính sách, **không tuyên bố production đã an toàn**.

## 21. Bài tập thực hành và đáp án định hướng

### Bài 1. Test “bị từ chối” xanh quá sớm

Một test cho Student A GET tài nguyên B `assert status=404` ngay trên commit cũ. Nhưng fixture `submissionBId` được tạo từ một DB test rỗng không có bản ghi B.

**Hỏi:** Test chứng minh lỗi đã được chặn chưa? Làm gì tiếp?

**Đáp án:** Chưa; `404` có thể do object không tồn tại. Seed B và assert owner; thêm control B GET B trả `200`. Chỉ sau đó xác nhận A GET B đỏ/xanh đúng nguyên nhân.

### Bài 2. SAST không báo nữa

CodeQL không còn cảnh báo SQL injection sau refactor, nhưng integration test với title chứa dấu nháy đơn trả lỗi 500.

**Đáp án:** Không đóng. Kiểm tra SQL parameter binding và query semantics, query/code coverage của CodeQL, dữ liệu fixture và log đã được bảo vệ. Fix phải bảo toàn chức năng với input hợp lệ, không chỉ tránh rule.

### Bài 3. Test quyền bị CSRF chặn trước

Student gọi POST publish-grade và nhận `403` do thiếu CSRF token. Developer đánh dấu regression của phân quyền đã pass.

**Đáp án:** Chưa chứng minh authorization. Gửi request **có CSRF hợp lệ** trong test cookie-session để đi tới policy, giữ test CSRF riêng; thêm positive test giảng viên đúng quyền và negative test giảng viên khác lớp.

### Bài 4. Scanner hết alert nhưng route không reachable

ZAP ở staging chỉ nhận `302` về login; báo cáo không có cảnh báo.

**Đáp án:** Đây là **authentication/coverage gap**. Xác minh session bằng tài khoản test, gọi route thực và kiểm tra response của tài nguyên; không dùng `0 alerts` làm bằng chứng fix.

### Bài 5. Upload bị từ chối nhưng file vẫn tải được

Worker ghi state `REJECTED` sau khi quét, nhưng một URL download đã được tạo trước khi scan và vẫn còn hiệu lực.

**Đáp án:** Test status một mình chưa đủ. Thêm regression test với file vô hại bị policy reject, kiểm tra không thể tải artifact ở mọi trạng thái chưa phê duyệt, TTL/revocation của URL và storage private. Sửa publish gate và kiểm chứng đường download.

### Bài 6. Bản sửa đã merge nhưng endpoint production vẫn lỗi

MockMvc test và Semgrep pass trên commit mới. DAST production vẫn tái hiện hành vi cũ trên một replica.

**Đáp án:** Chưa hoàn tất remediation của deployment đích. Kiểm tra image digest, rollout, cache, routing và cấu hình từng replica; điều phối rollout/retest theo quy trình sự cố nếu có dữ liệu thật bị ảnh hưởng. Không replay request gây rò dữ liệu ngoài scope.

### Bài 7. Finding bị reopen ở release sau

Một lỗi đã verified được phát hiện lại sau 3 tuần khi endpoint export mới dùng query thiếu tenant.

**Đáp án:** Liên kết với finding cũ và ghi recurrence/root cause; tạo regression test cho export và xem có cần đưa kiểm soát tập trung vào Service/Repository. Không sửa test cũ để bỏ qua, không xóa lịch sử đã từng pass.

### Bài 8. Tại sao phải giữ positive test?

Một patch ngăn SQL injection bằng cách từ chối mọi title chứa dấu nháy đơn; số alert giảm.

**Đáp án:** Dấu nháy đơn có thể là dữ liệu hợp lệ như `O'Reilly`. Fix đúng là parameter binding; positive test đảm bảo nhập liệu hợp lệ hoạt động, negative/security test bảo đảm dữ liệu không đổi nghĩa SQL.

### Bài 9. Một test flaky liên tục

Test hủy job thất bại ngẫu nhiên vì worker quá nhanh; nhóm đề nghị disable vĩnh viễn.

**Đáp án:** Kiểm soát race bằng barrier/test clock/fake broker hoặc transaction/state transition có thể xác định; giữ đúng postcondition. Nếu tạm quarantine, gắn owner, hạn và test thay thế; không biến security test skipped thành passed.

### Bài 10. Phân biệt false positive và coverage gap

Semgrep báo một pattern `findById`, nhưng code review cho thấy Service có owner authorization; test A/B pass. Trong khi đó DAST chưa bao giờ kiểm tra endpoint export.

**Đáp án:** Match Semgrep có thể là **false positive của rule review hẹp** sau khi có evidence. Endpoint export chưa được DAST test là **coverage gap**, không phải bằng chứng export an toàn hay FP. Hai nhận định phải được ghi riêng.

## 22. Checklist trước khi nói “đã sửa và có regression bảo vệ”

- [ ] Finding có ID, asset, môi trường, commit/build và policy bảo mật đã xác định.
- [ ] Scanner severity được phân biệt với xác minh hành vi, rủi ro và coverage.
- [ ] Có fixture cô lập với người dùng/tài nguyên/trạng thái đúng như lỗi.
- [ ] Tiền điều kiện được assert; resource không rỗng và authorization context thực sự hợp lệ.
- [ ] Có reproduction test thể hiện **test RED vì đúng lỗ hổng** trên baseline cô lập, hoặc nêu rõ bằng chứng lịch sử nếu không tái chạy được.
- [ ] Test negative kiểm tra đúng kết quả từ chối, không chỉ `status != 200`.
- [ ] Test positive chứng minh người đúng quyền và dữ liệu hợp lệ còn hoạt động.
- [ ] Test sửa/ghi kiểm tra DB/event/cache/storage hậu điều kiện, không chỉ status.
- [ ] Fix giải quyết **root cause** thay vì hard-code một payload, ID, scanner match hoặc suppress rule.
- [ ] Các role/tenant, state và alternate routes quan trọng được đánh giá theo rủi ro.
- [ ] Test Java/Spring có security context phù hợp; `@WithMockUser` không bị nhầm với test xác thực token thật.
- [ ] CSRF, authentication và authorization được test riêng, tránh deny bởi cơ chế khác tạo xanh giả.
- [ ] SQL query kiểm thử parameter binding và owner scope; không chỉ không ném exception.
- [ ] XSS test kiểm chứng ngữ cảnh DOM/encoding và bảo toàn text hợp lệ.
- [ ] Upload/worker test kiểm tra scan verdict, publish gate, duplicate events, cancel và state transition khi phù hợp.
- [ ] Semgrep rule test có case `ruleid`/`ok`; suppression hẹp có lý do và review.
- [ ] CodeQL query/database/pack đúng scope; kết quả hết alert được đối chiếu với source→sink và hành vi.
- [ ] ZAP/API retest có đúng route, auth context, build và fixture; không coi redirect/login là retest.
- [ ] Test browser/header khi lỗi phụ thuộc trình duyệt hoặc CDN; MockMvc không thay kiểm tra edge.
- [ ] Test async dùng clock/queue fixture ổn định, bounded polling và log khử nhạy cảm.
- [ ] Test mới được CI **discovery và chạy thực**, không disabled/skipped/ignored.
- [ ] CI/CD phân biệt tool error, incomplete coverage, security failure và pass trong scope.
- [ ] Bản sửa đã **deploy tới đúng môi trường** và được retest trước khi đóng theo chính sách.
- [ ] Bằng chứng RED/GREEN, positive/negative, postcondition, scan version và verifier được lưu có quyền.
- [ ] Không đính token, secret, dữ liệu cá nhân thật hoặc payload gây hại vào ticket/test artifacts.
- [ ] Có DRI, người xác minh, trạng thái rõ và test còn được giữ sau khi đóng finding.
- [ ] Nếu còn khoảng trống hoặc nguy cơ đáng kể, có owner/kế hoạch và không tuyên bố đã chứng minh an toàn toàn hệ thống.

**Ghi nhớ:** Việc thêm một test chỉ có giá trị bảo mật khi nó mô tả **đúng hành vi sai cần ngăn, tái hiện được sự vi phạm, chứng minh bản sửa loại bỏ nguyên nhân và đồng thời bảo toàn hành vi hợp lệ**. SAST bằng Semgrep/CodeQL giúp thấy mẫu và luồng mã; DAST bằng ZAP kiểm chứng hành vi HTTP trên bản triển khai; unit/integration/browser tests cùng hậu điều kiện làm rõ chính sách và tác động. Khi các bằng chứng được gắn với commit, owner, CI/CD và quy trình retest, security regression test trở thành cơ chế ngăn lỗi quay lại — không phải một dấu tick hình thức để đóng ticket.
