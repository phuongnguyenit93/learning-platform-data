# Quản lý lỗi mới, lỗi tồn đọng và lỗi tái xuất hiện

## Mục tiêu học tập

Sau bài học này, bạn có thể:

- Phân biệt **lỗi mới (new)**, **lỗi tồn đọng (backlog/existing)**, **lỗi tái xuất hiện (reintroduced/reopened)** và **cảnh báo vừa được quan sát lại** trong quy trình DevSecOps.
- Giải thích vai trò của **baseline, fingerprint, phạm vi quét, revision, môi trường, bộ quy tắc và bằng chứng runtime** khi xác định vòng đời một finding.
- Thiết kế mô hình trạng thái giúp phân biệt **cảnh báo của scanner**, **lỗ hổng đã được xác minh**, **bản sửa đã triển khai** và **kết quả kiểm tra hồi quy**.
- Liên kết kết quả **Semgrep/CodeQL (SAST)** và **OWASP ZAP (DAST)** mà không đếm trùng, đóng nhầm false positive hoặc nhầm finding không còn được quan sát với finding đã sửa.
- Tổ chức backlog theo **mức ảnh hưởng, khả năng tiếp cận, tài sản, chủ xử lý, SLA, thời gian tồn đọng và ngoại lệ có thời hạn**, tránh ưu tiên chỉ bằng nhãn severity từ công cụ.
- Thiết kế các release gate, báo cáo tồn đọng, chỉ số tốc độ xử lý, tỷ lệ tái xuất hiện và ca kiểm thử hồi quy trong **CI/CD**.
- Phân tích ví dụ, thực hiện bài tập phân loại và đề xuất cách giải quyết các tình huống nhiều nhánh, rule thay đổi hoặc môi trường quét không đầy đủ.

## 1. Bối cảnh: một finding có thể xuất hiện nhiều lần nhưng không phải là nhiều lỗ hổng

Trong module **DEVSECOPS_SAST_DAST**, **SAST** sử dụng các công cụ như Semgrep và CodeQL để phát hiện vị trí mã/luồng dữ liệu có nguy cơ, còn **DAST** sử dụng công cụ như OWASP ZAP để quan sát những hành vi bảo mật của ứng dụng đang chạy. Sau khi có kết quả, nhóm phải quyết định **vấn đề nào mới phát sinh, vấn đề nào còn chưa sửa, vấn đề nào thực sự đã tái xuất hiện**.

Ví dụ trong một dịch vụ quản lý tài liệu:

~~~text
Ngày 01: CodeQL phát hiện đường user input → SQL sink.
Ngày 02: Semgrep đánh dấu cùng vị trí tạo truy vấn.
Ngày 03: Bản sửa được merge vào nhánh main.
Ngày 04: CodeQL trên main không còn finding.
Ngày 05: ZAP ở staging thấy response có dấu hiệu lỗi tương tự.
Ngày 06: Một nhánh release cũ vẫn còn đoạn mã chưa sửa.
Ngày 07: Một PR mới đưa lại mẫu code nguy hiểm vào main.
~~~

Không được kết luận đơn giản:

- “Hai công cụ cùng báo nghĩa là hai lỗ hổng” — có thể là **hai bằng chứng cho một vấn đề**, cũng có thể là hai root cause khác nhau.
- “Ngày 04 không thấy finding nghĩa là đã sửa” — có thể scanner bị lỗi, thay query, scan sai scope hoặc bản sửa chưa được xác minh.
- “Ngày 05 lại thấy alert nghĩa là mã đã bị tái đưa vào” — DAST có thể đang kiểm thử **bản build cũ**, môi trường khác, cache hoặc lỗi ở gateway.
- “Ngày 06 là lỗi mới” — nếu vấn đề đã được biết trên nhánh release, đó có thể là **tồn đọng trên nhánh**, chưa chắc là issue mới của cả sản phẩm.
- “Ngày 07 chỉ là backlog cũ” — nếu vấn đề từng được xác minh đã sửa trên main rồi được đưa trở lại bởi một thay đổi, đây là **regression/reintroduced finding** cần cảnh báo mạnh.

**Điểm cốt lõi:** Tình trạng mới, tồn đọng hay tái xuất hiện phải luôn được trả lời **so với một baseline xác định**, trong **một phạm vi kỹ thuật xác định**, với **danh tính finding ổn định** và **chất lượng bằng chứng đủ tin cậy**.

### 1.1. Phân biệt cảnh báo, finding, issue và bản quan sát

| Khái niệm | Định nghĩa vận hành | Ví dụ |
|---|---|---|
| Source alert | Một kết quả riêng do scanner phát ra | Semgrep rule A tại Service.java:42 |
| Observation | Lần quan sát alert trong một run cụ thể | Alert A ở commit c1, cấu hình scan s1 |
| Finding candidate | Giả thuyết cần xác minh về vấn đề bảo mật | Nghi ngờ truy vấn SQL dùng input không tin cậy |
| Confirmed issue | Vấn đề đã có bằng chứng phù hợp với policy | Người dùng test có thể làm thay đổi truy vấn ngoài ý muốn |
| Correlation group | Các alert/evidence được xem là liên quan | Semgrep + CodeQL cùng sink, ZAP cùng endpoint |
| Remediation task | Công việc sửa và xác minh ở một/một số phiên bản | Thay nối chuỗi bằng parameter binding |
| Baseline | Mốc kết quả/phạm vi dùng so sánh | Scan main ở commit c1 với rule pack r3 |
| Backlog item | Issue chưa được xử lý đến trạng thái chấp nhận theo quy trình | CONFIRMED đang chờ fix, có owner và SLA |

Một **alert** không tự tương đương một **vulnerability**. Một issue có thể xuất hiện trong nhiều scan, nhiều nhánh hoặc nhiều môi trường. Dashboard tốt cần giữ **số alert nguồn** và **số issue đã liên kết** riêng, không cộng bừa chúng.

### 1.2. Các cách dùng “mới” cần tách

Một kết quả có thể là:

1. **New-to-tool:** lần đầu công cụ này báo, dù lỗi đã được một công cụ khác biết.
2. **New-to-branch:** lần đầu xuất hiện trong một nhánh, nhưng đã có ở nhánh khác.
3. **New-to-project:** chưa từng ghi nhận theo hệ thống theo dõi hiện tại.
4. **New-to-rule-version:** mới vì rule pack cập nhật hoặc scanner đổi mô hình.
5. **New-to-coverage:** khu vực trước đó chưa được quét nay được đưa vào.
6. **Newly introduced:** bằng chứng cho thấy thay đổi mã/cấu hình gần đây đã tạo ra lỗi.
7. **Reintroduced:** lỗi từng được sửa/xác minh trên một dòng phát triển nhưng nay được đưa lại vào phạm vi đó.

Không gộp cả bảy thành nhãn NEW duy nhất trên dashboard mà không có diễn giải. Khi chưa đủ bằng chứng một lỗi thực sự vừa được đưa vào, dùng **FIRST_OBSERVED** thay cho **NEWLY_INTRODUCED**.

## 2. Định nghĩa ba nhóm chính

### 2.1. Lỗi mới

Một finding là **mới so với baseline** khi nó được quan sát trong scan hiện tại nhưng **không có bản ghi khớp đáng tin** trong baseline tương thích theo phạm vi đã chọn.

Điều này **chưa chắc** chứng minh lỗi được tạo trong thay đổi vừa merge. Nó có thể do:

- Dòng code mới chứa mẫu nguy hiểm.
- Rule mới hoặc mô hình phân tích mới phát hiện lỗi đã tồn tại.
- Phạm vi quét mở rộng sang thư mục/ngôn ngữ trước đó bị bỏ qua.
- SAST tìm ra đường dữ liệu mà phiên bản cũ chưa nhận biết.
- DAST lần đầu có đúng role/tenant/session để gọi endpoint.
- Gateway vừa expose một route đã có từ trước.

Vì vậy báo cáo nên có ít nhất **firstSeenAt, firstSeenRevision, baselineReference, detectionCause** và trạng thái xác minh nguyên nhân khi có thể.

### 2.2. Lỗi tồn đọng

Một finding thuộc **backlog** khi nó vẫn là vấn đề cần theo dõi/xử lý sau lần triage trước và chưa đạt điều kiện đóng theo chính sách. Backlog không chỉ gồm issue “cũ và chưa sửa”; nó có thể gồm:

- **CONFIRMED_OPEN:** lỗi được xác minh, đang chờ khắc phục.
- **IN_PROGRESS:** có owner/PR sửa nhưng chưa đạt tiêu chí xác minh.
- **PENDING_DEPENDENCY:** cần nhà cung cấp, hạ tầng hoặc thay đổi hệ thống khác.
- **BLOCKED_VALIDATION:** chưa kiểm tra hồi quy do môi trường/scope.
- **ACCEPTED_RISK:** lỗi được chấp nhận có hạn và cần xem lại đúng thời điểm, không phải đã biến mất.
- **REOPENED:** issue từng đóng nhưng nay cần mở lại, vẫn nằm trong hàng đợi xử lý.

Một issue xuất hiện lặp lại trong 12 lần scan **không nhất thiết là 12 issue backlog**. Nó có thể là một issue với 12 observations, trừ khi bằng chứng cho thấy các lỗi độc lập.

### 2.3. Lỗi tái xuất hiện

**Reintroduced/regressed** là trường hợp một vấn đề đã được **xác nhận sửa hoặc được kiểm chứng không còn ảnh hưởng trong phạm vi mục tiêu**, nhưng sau đó có bằng chứng vấn đề tương đương xuất hiện trở lại do thay đổi, rollback, cấu hình hoặc một đường triển khai mới.

Điều kiện cần trước khi khẳng định “tái xuất hiện”:

1. Có một **issue identity** hoặc cùng root cause được đối chiếu có căn cứ.
2. Có mốc **FIXED_VERIFIED** hoặc bằng chứng đóng tương đương, với commit/deployment và phạm vi.
3. Có **observation mới hợp lệ** trong một phạm vi so sánh phù hợp.
4. Đã loại trừ việc scan đầu không chạy đủ, rule đổi, branch sai hoặc deploy vẫn dùng build cũ.
5. Có bằng chứng **vấn đề thực sự quay lại**, không chỉ một thông báo có từ khóa giống nhau.

Một finding bị gắn FALSE_POSITIVE rồi xuất hiện ở lần scan sau **không đương nhiên là reintroduced**; có thể suppression chưa được áp hoặc giả định false positive cần đánh giá lại. Một issue đã đóng với trạng thái NOT_OBSERVED (không thấy vì scan thiếu phạm vi) cũng không tạo tiền đề chắc cho nhãn REINTRODUCED.

### 2.4. Bảng phân biệt nhanh

| Tình huống | Nhãn quan sát khuyến nghị | Nhãn issue cần xem |
|---|---|---|
| Finding lần đầu xuất hiện trong scan tương thích | FIRST_OBSERVED | NEW_CANDIDATE |
| Finding cũ xuất hiện lại trong scan kế tiếp, chưa sửa | OBSERVED_AGAIN | BACKLOG_OPEN |
| Finding không thấy do đổi rule/exclude path | OUT_OF_COVERAGE | Chưa được đóng |
| Finding biến mất sau commit sửa nhưng chưa test | NOT_OBSERVED | FIX_PENDING_VERIFICATION |
| Finding đã sửa và test hồi quy đạt | ABSENT_WITH_EVIDENCE | FIXED_VERIFIED |
| Finding từng FIXED_VERIFIED, xuất hiện sau rollback | REINTRODUCED_CANDIDATE | REOPEN_PENDING_REVIEW |
| Đã xác minh rollback tái đưa đúng lỗi | REINTRODUCED_CONFIRMED | REOPENED |
| Scan mới phát hiện một lỗi cũ do rule update | FIRST_SEEN_BY_RULE | EXISTING_DEBT_OR_NEW_CANDIDATE |
| Lỗi có cùng CWE nhưng khác object/endpoint | DISTINCT_CANDIDATE | Cần issue khác hoặc correlation |

Đây là **tập nhãn đề xuất cho hệ thống quản trị**, không phải enum bắt buộc của SARIF, Semgrep, CodeQL hay ZAP. Nhãn cụ thể có thể khác theo công cụ; hãy giữ đúng ý nghĩa và ánh xạ có tài liệu.

## 3. Hai trục trạng thái: vòng đời issue và tình trạng một lần quét

### 3.1. Không dùng một field status cho mọi mục đích

Tối thiểu cần tách:

**Issue lifecycle**

~~~text
NEW_CANDIDATE -> NEEDS_REVIEW -> CONFIRMED_OPEN
                                |-> FALSE_POSITIVE (có bằng chứng)
                                |-> ACCEPTED_RISK (phê duyệt có hạn)
CONFIRMED_OPEN -> IN_PROGRESS -> FIX_PENDING_VERIFICATION
FIX_PENDING_VERIFICATION -> FIXED_VERIFIED
FIXED_VERIFIED -> REOPEN_PENDING_REVIEW -> REOPENED (nếu xác nhận)
~~~

**Scan/observation health**

~~~text
RUN_COMPLETED / RUN_PARTIAL / RUN_FAILED
IN_SCOPE / OUT_OF_SCOPE
OBSERVED / NOT_OBSERVED / UNDETERMINED
IDENTITY_MATCH_CONFIDENT / MATCH_AMBIGUOUS
~~~

Một issue có thể **CONFIRMED_OPEN** trong khi scan hôm nay **RUN_FAILED**, nên không có observation mới. Nếu dashboard dùng duy nhất một field “not found = fixed”, backlog sẽ bị thu nhỏ giả.

### 3.2. Sơ đồ vòng đời với nhánh tái xuất hiện

~~~mermaid
flowchart TD
    A[Source alert trong một scan] --> B{Có issue khớp đáng tin?}
    B -->|Không| C[NEW_CANDIDATE / FIRST_OBSERVED]
    B -->|Có| D{Issue trước đó ở trạng thái gì?}
    D -->|OPEN / IN_PROGRESS| E[OBSERVED_AGAIN / BACKLOG]
    D -->|FIXED_VERIFIED| F[REOPEN_PENDING_REVIEW]
    D -->|FALSE_POSITIVE| G[REVIEW_PRIOR_DECISION]
    D -->|ACCEPTED_RISK| H[RECHECK_SCOPE_AND_EXPIRY]
    C --> I[Triage theo policy và tác động]
    F --> J{Đã xác minh hồi quy?}
    J -->|Có| K[REOPENED / REINTRODUCED]
    J -->|Chưa| L[INCONCLUSIVE, giữ bằng chứng]
    I --> M[Fix / exception / track]
    E --> M
    K --> M
~~~

Không có nút “đóng” chỉ vì file SARIF/JSON của một lần quét không chứa kết quả. Để đóng issue, cần **bản sửa và phép kiểm tra phù hợp** hoặc một quyết định khác có căn cứ theo policy (ví dụ giả thuyết rule đã được chứng minh là false positive).

### 3.3. Các thời điểm cần theo dõi

| Timestamp | Ý nghĩa | Không nên nhầm |
|---|---|---|
| firstObservedAt | Lần đầu có alert trong kho kết quả | Ngày lỗi thực sự được tạo |
| lastObservedAt | Lần mới nhất scanner thấy alert | Ngày gần nhất lỗi thực sự bị khai thác |
| confirmedAt | Ngày reviewer xác nhận issue theo policy | Ngày đầu scanner phát hiện |
| dueAt | Hạn xử lý dựa trên chính sách | Bảo đảm lỗi sẽ được sửa |
| fixMergedAt | Ngày bản sửa vào một nhánh | Ngày sản xuất đã chạy bản sửa |
| fixDeployedAt | Ngày bản build chứa sửa được triển khai | Ngày test hồi quy đã đạt |
| fixedVerifiedAt | Ngày bằng chứng xác minh đủ theo phạm vi | Không tự là mọi environment đều an toàn |
| reopenedAt | Ngày issue được mở lại do bằng chứng mới | Không tự bằng ngày code hồi quy được commit |
| riskAcceptedUntil | Hạn hiệu lực của exception | Thời điểm tự động xóa issue |

Các giá trị có thể rỗng nếu chưa biết. **Không tự ước đoán ngày tạo lỗi** từ firstSeenAt; một rule mới có thể phát hiện code tồn tại nhiều năm.

## 4. Baseline đúng là điều kiện để nói “mới”

### 4.1. Một baseline phải mô tả được

~~~yaml
# Manifest baseline minh họa, không phải schema của Semgrep/CodeQL/ZAP.
baseline_id: "BASE-main-c100"
repository: "example/reports-api"
branch: "main"
commit: "c100-example"
analysis:
  tool: "CodeQL"
  cli_version: "<PINNED_VERSION>"
  query_pack: "security-queries-r4"
  language: "java"
  included_paths: ["src/main/java"]
  excluded_paths: ["generated"]
  status: "COMPLETED"
  database_build: "COMPLETE"
observed_at: "2026-11-10T08:00:00Z"
results_reference: "restricted-artifact://baseline-codeql-c100"
~~~

Đây là dữ liệu giả để minh họa. Một lần so sánh baseline hợp lệ không chỉ dựa vào tên file. Cần biết **commit, nhánh, rule pack, scope, model, loại công cụ, tình trạng scan**.

### 4.2. So sánh trong trường hợp đồng nhất

~~~text
BASELINE:  main c100, CodeQL Java, query pack r4,
           quét src/main/java, build đầy đủ

CURRENT:   main c105, CodeQL Java, query pack r4,
           quét src/main/java, build đầy đủ
~~~

Nếu một finding trước đó không xuất hiện và các yếu tố khác được giữ ổn định, có thể phân loại **NOT_OBSERVED** và điều tra commit c101–c105 để xem có thay đổi sửa lỗi. Muốn chuyển sang FIXED_VERIFIED còn cần test thích hợp, kiểm tra khác đường gọi và bản deployment liên quan nếu policy yêu cầu.

### 4.3. So sánh thiếu đồng nhất

~~~text
BASELINE:  CodeQL Java, query pack r3, chỉ src/service
CURRENT:   CodeQL Java, query pack r5, cả src/service và src/controller
~~~

Một alert mới trong controller có thể chỉ là **mới được quan sát**. Không gắn nhãn “PR vừa tạo ra lỗi” nếu code đã tồn tại từ trước. Tương tự một query bị loại ở r5 có thể khiến issue biến mất, nhưng đó không phải bằng chứng sửa lỗi.

### 4.4. Chọn mốc baseline theo mục tiêu

| Mục tiêu | Baseline có ý nghĩa | Cảnh báo |
|---|---|---|
| Review pull request | Merge base hoặc nhánh mục tiêu phù hợp với cùng scanner/rules | PR có thể được rebase, target đổi sau khi scan |
| Theo dõi main hằng ngày | Lần scan hoàn tất trước đó hoặc baseline release chuẩn | Phân biệt thay đổi ruleset/coverage |
| Theo dõi release branch | Baseline riêng của nhánh release | Main đã sửa không bảo đảm release đã backport |
| Theo dõi production DAST | Bản deploy trước đó và cùng test actor/scope | Staging có thể khác routing/config/phiên |
| Báo cáo nợ bảo mật | Snapshot backlog đã review tại thời điểm cố định | Không trộn candidate với confirmed |
| Kiểm tra hồi quy sau fix | Commit/bản deploy được đánh dấu FIXED_VERIFIED | Cần xác minh runtime và môi trường phù hợp |

Không nên đối chiếu DAST production với SARIF SAST của main như thể chúng là cùng baseline. Có thể **liên kết** bằng commit/build ID, nhưng nguồn chứng cứ và phạm vi vẫn khác nhau.

## 5. Danh tính finding: cùng vấn đề hay vấn đề khác?

### 5.1. Khóa định danh cho SAST

Với cảnh báo từ Semgrep/CodeQL, một identity candidate có thể dùng:

~~~text
repository
+ normalized tool/rule identity
+ stable code location / fingerprint
+ source-to-sink identity nếu quy tắc có dataflow
+ chương trình/phạm vi liên quan
~~~

**Không** dùng duy nhất file + line: thêm vài dòng đầu file sẽ làm dòng thay đổi, và cùng một dòng có thể chứa hai lỗi khác nhau. **Không** dùng severity hay thời điểm scan làm khóa issue: severity có thể đổi mà root cause không đổi.

Fingerprint của công cụ (ví dụ từ SARIF) chỉ có ý nghĩa theo thuật toán và điều kiện của producer. Khi đổi tool version, rule ID, đổi tên file hoặc refactor, matcher có thể cần review thủ công. Không tự coi fingerprint giống nhau là bằng chứng toàn bộ flow và impact giống nhau.

### 5.2. Khóa định danh cho DAST

Một ứng viên DAST cần ít nhất:

~~~text
application/service + environment + deployment revision
+ origin/host và route template
+ HTTP method hoặc protocol action
+ vulnerability class / source alert rule
+ principal role và test scope khi ảnh hưởng quyết định
+ object/tenant boundary khi test authorization
~~~

Ví dụ GET /api/reports/{id} trả dữ liệu trái quyền cho MEMBER_B là finding khác bối cảnh với POST /api/reports/{id}/approve do MEMBER_B thực hiện trái quyền. Cùng URL hoặc cùng CWE không chứng minh hai hành động là một lỗi.

Đối với một lỗi cấu hình header áp tại gateway, nhiều URL có thể cùng root cause; giữ từng observation nhưng **correlate** để sửa một chỗ. Không xóa những URL bị ảnh hưởng trước khi đánh giá mức bao phủ của bản sửa.

### 5.3. Tách deduplication và correlation

| Hoạt động | Mục đích | Ví dụ |
|---|---|---|
| Deduplicate observations | Loại việc đếm lặp cùng một quan sát do scan/retry trùng | Cùng Semgrep rule, cùng commit/config, cùng code identity ở 2 jobs |
| Correlate source alerts | Liên kết nguồn phát hiện một root cause hoặc đường khai thác | CodeQL flow và Semgrep pattern cùng SQL sink |
| Merge remediation tasks | Gom công việc sửa chung khi đã chứng minh chung nguyên nhân | Ba HTTP response thiếu header do một cấu hình ingress |
| Keep distinct issues | Giữ lỗi độc lập dù cùng loại CWE hoặc endpoint | Một BOLA đọc dữ liệu và một BFLA xóa dữ liệu |

**Một issue có thể có nhiều source alerts; một root cause có thể ảnh hưởng nhiều tài sản.** Dashboard nên trình bày riêng số alerts, số confirmed issues, số remediation tasks và số asset bị ảnh hưởng.

### 5.4. Những điều phải kiểm tra trước khi merge/reopen

1. Có đúng **cùng repository/ứng dụng/tenant phạm vi** không?
2. Có đúng **rule semantics** hay chỉ trùng tên CWE?
3. Với SAST, source, sink và sanitizer có cùng không?
4. Với DAST, actor, endpoint, method, object và policy có tương đương không?
5. Có evidence cùng root cause hay chỉ một chuỗi message giống nhau?
6. Vấn đề có được **sửa và xác minh** trên nhánh/môi trường đang xét trước lần xuất hiện lại không?
7. Rule pack, config và scan coverage có thay đổi không?
8. Nếu merge, mọi bằng chứng và owner có được giữ và truy xuất được không?

Khi còn thiếu dữ kiện, ghi **NEEDS_CORRELATION_REVIEW** hoặc **REOPEN_PENDING_REVIEW**, không tự chuyển thành confirmed regression.

## 6. Tình huống SAST: mới do code, mới do rule, hay lỗi tái xuất hiện?

### 6.1. Ví dụ mã Java/Spring có nguy cơ SQL injection

Trong một ứng dụng báo cáo dùng JDBC:

~~~java
@Repository
class ReportSearchRepository {
    private final JdbcTemplate jdbc;

    List<Report> search(String searchTerm) {
        // CỐ Ý KHÔNG AN TOÀN để minh họa finding.
        String sql = "SELECT * FROM reports WHERE title LIKE '%"
                   + searchTerm + "%'";
        return jdbc.query(sql, reportMapper);
    }
}
~~~

Đây chỉ là **code fixture**, không dùng cho ứng dụng thật. Nếu searchTerm có thể đến từ request chưa được kiểm soát và được ghép vào SQL, đây là ứng viên SQL injection. Tuy nhiên finding từ SAST vẫn cần kiểm tra **nguồn dữ liệu, cách gọi, đường đi, khả năng truy cập, sanitizer và query execution** trước khi đánh giá đã xác nhận.

Một bản sửa minh họa:

~~~java
@Repository
class ReportSearchRepository {
    private final JdbcTemplate jdbc;

    List<Report> search(String searchTerm) {
        String sql = "SELECT * FROM reports WHERE title LIKE ?";
        String pattern = "%" + searchTerm + "%";
        return jdbc.query(sql, reportMapper, pattern);
    }
}
~~~

**Giới hạn:** Parameter binding bảo vệ việc giá trị được diễn giải như cú pháp SQL, nhưng wildcard **%** và **_** trong LIKE vẫn có ý nghĩa về **ngữ nghĩa tìm kiếm**; nếu yêu cầu tìm chuỗi literal, cần escape wildcard theo dialect. Trong hệ thống thật còn cần kiểm tra tenant scope và quyền truy cập báo cáo. Không lấy việc query đã parameterize làm bằng chứng mọi vấn đề bảo mật truy vấn đều được giải quyết.

### 6.2. Dòng thời gian mẫu

| Ngày/mốc giả định | Source/công cụ | Quan sát | Phân loại hợp lý |
|---|---|---|---|
| c100 | CodeQL r1 trên main | Báo luồng ghép SQL ở ReportSearchRepository | FIRST_OBSERVED; triage |
| c101 | Semgrep r1 trên main | Báo cùng sink, khác rule | Correlate; không cộng hai confirmed issues |
| c102 | Main chưa sửa | CodeQL báo lại cùng luồng | BACKLOG_OPEN, OBSERVED_AGAIN |
| c103 | PR đổi sang parameter binding | CodeQL không báo | FIX_PENDING_VERIFICATION |
| c104 | Merge, test tích hợp và quét đầy đủ đạt | Không còn finding; kiểm tra dương/âm | FIXED_VERIFIED trên main c104 |
| c105 | Một PR mới ghép SQL trực tiếp lại | Cùng đường lỗi có bằng chứng | REINTRODUCED_CANDIDATE |
| c106 | Review xác minh code đã hồi quy | Reproduction bằng fixture trong lab | REOPENED / REINTRODUCED_CONFIRMED |

**Điều kiện thời gian:** Mốc c100–c106 chỉ có ý nghĩa nếu thứ tự commit và kết quả scan đều được đối chiếu đúng branch và rule set. Một PR sửa nhưng chưa merge không thể tự đóng finding trên main; một commit merge chưa được deploy không tự chứng minh production đã hết rủi ro.

### 6.3. Một rule pack mới báo thêm finding

Giả sử c104 đã parameterize searchTerm nhưng CodeQL r2 thêm query phát hiện dữ liệu nhạy cảm đi vào log tại một vị trí khác:

~~~text
Code c104 không đổi.
Query pack r1: không có finding về logging.
Query pack r2: cảnh báo thông tin nhạy cảm trong log.
~~~

Finding logging là **FIRST_OBSERVED_BY_RULE**. Không có đủ bằng chứng code mới tạo lỗi giữa r1 và r2. Có thể là **technical debt mới được phát hiện**. Cần xác minh lại theo policy logging, code path và mức độ nhạy cảm.

Để xác định thời điểm lỗi được đưa vào code, có thể dùng lịch sử commit/code review trong phạm vi được phép; không tự gán ngày phát hiện bằng ngày tạo lỗi.

### 6.4. Fingerprint thay sau refactor

~~~text
Trước refactor:
  src/main/java/example/ReportSearchRepository.java:31

Sau refactor:
  src/main/java/example/repository/ReportSearchRepository.java:57
~~~

Nếu fingerprint dựa trên path+line, scanner có thể phát ra ID mới. Trước khi coi là NEW, cần xem root cause và flow có thực sự thay đổi không. Nếu cùng code nguy hiểm được **di chuyển** mà chưa sửa, đó là **backlog tiếp tục tồn tại**, không phải một issue mới bị tạo ra do refactor (trừ khi phạm vi ảnh hưởng đã mở rộng rõ).

Một cách đáng tin là lưu các thuộc tính identity và **lịch sử liên kết** để reviewer có thể xác nhận issue đã được di chuyển. Không tự khẳng định mọi file rename đều giữ nguyên issue: logic có thể đã thay đổi.

### 6.5. Mất finding do build/quét không đầy đủ

Ví dụ CodeQL database tạo được nhưng module chứa ReportSearchRepository không nằm trong build được phân tích, hoặc Semgrep bị exclude src/main/java. Scan có thể kết thúc kỹ thuật thành công và trả 0 result, nhưng **coverage thiếu**.

Trường hợp này:

- Scan health nên là PARTIAL hoặc FAILED_COVERAGE tùy policy.
- Issue từng CONFIRMED_OPEN **không được tự đóng**.
- Đánh dấu observation **UNDETERMINED/OUT_OF_COVERAGE**.
- Sửa pipeline và quét lại với phạm vi hợp lệ.
- Không tính số issue “đã khắc phục” từ kết quả quét thiếu.

### 6.6. Triển khai nhiều nhánh và backport

Một ứng dụng có main, release/1.x và release/2.x. Lỗi được sửa trên main nhưng release/1.x vẫn chứa code cũ:

~~~text
main          : FIXED_VERIFIED ở c120
release/1.x   : CONFIRMED_OPEN, chưa backport
release/2.x   : FIX_PENDING_VERIFICATION
production A  : đang chạy release/1.x
staging B     : đang chạy main c120
~~~

Không nên đóng issue toàn sản phẩm chỉ vì main xanh. Theo dõi **affected versions/branches/environments**:

| Phạm vi | Trạng thái | Hành động |
|---|---|---|
| Main | FIXED_VERIFIED | Giữ bằng chứng sửa |
| Release 1.x | OPEN_BACKPORT_REQUIRED | Backport hoặc biện pháp bù |
| Release 2.x | PENDING_VALIDATION | Test/quét lại đúng nhánh |
| Production A | AFFECTED_BY_OLD_BUILD | Owner quyết định lịch triển khai/hạn xử lý |
| Staging B | FIXED_VERIFIED_IN_STAGING | Không suy tương đương production |

Nếu một nhánh mới được tạo từ release/1.x còn lỗi, nó có thể thừa hưởng **backlog cũ**, không phải reintroduced trên nhánh đó. Nếu nhánh main đã sạch bị merge lại code lỗi từ một nhánh khác, khi xác minh mới có cơ sở phân loại **reintroduced trên main**.

## 7. Tình huống DAST: lỗi tái xuất hiện hay ứng dụng chưa được cập nhật?

### 7.1. Ví dụ BOLA ở API báo cáo

Trong lab, user MEMBER_A của tenant T1 có quyền đọc RPT-A; user MEMBER_B cùng tenant nhưng không có quyền chia sẻ với RPT-A:

~~~http
GET /api/reports/RPT-A HTTP/1.1
Host: app-staging.example.test
Authorization: Bearer <REDACTED_MEMBER_B_TEST_TOKEN>
Accept: application/json
~~~

Response trái policy trong fixture:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{"id":"RPT-A","owner":"member-a","tenant":"T1","title":"Synthetic report"}
~~~

Chỉ có thể mở issue **BOLA đã xác nhận trong lab** khi biết:

- RPT-A thuộc MEMBER_A và B **không có quyền chia sẻ**.
- GET /api/me hoặc nguồn đáng tin chứng minh principal trong request là B.
- Response là dữ liệu từ API đích chứ không chỉ SPA shell/login HTML.
- Cache/gateway/session lẫn tài khoản đã được loại trừ đủ theo mục tiêu xác minh.
- Host và bản deploy nằm trong phạm vi có quyền kiểm thử.

Không tự dùng tài khoản thật hay thay ID tài liệu khách hàng để chứng minh lỗi.

### 7.2. Vòng đời DAST mẫu

| Mốc | Điều xảy ra | Kết luận đúng |
|---|---|---|
| D1 | ZAP thấy B đọc được fixture A trong staging build b10 | CONFIRMED trong b10/staging |
| D2 | Dev sửa query owner/tenant ở commit c20 | FIX_IN_PROGRESS, chưa chắc staging đã deploy |
| D3 | Integration test ở build b11 từ c20 đạt; staging b11 không tái hiện | FIXED_VERIFIED cho b11/staging theo scope |
| D4 | Production còn chạy b10 | Production vẫn bị ảnh hưởng nếu đường đi tương ứng |
| D5 | Staging bị rollback từ b11 về b10, finding xuất hiện lại | Reobserved ở build cũ; rollback exposure |
| D6 | Build b12 có thay đổi làm mất owner check, test hồi quy thất bại | Reintroduced regression ở dòng phát triển mới nếu xác minh |

**D5 và D6 không hoàn toàn giống nhau.** D5 là **tái phơi lộ do rollback** của một bản từng có lỗi; D6 là **lỗi bị đưa lại vào code/config mới**. Cả hai đều cần xử lý ưu tiên theo tác động, nhưng root cause, owner và biện pháp khắc phục khác nhau.

### 7.3. DAST âm tính không đủ để đóng backlog

Giả sử ZAP không còn báo BOLA vì:

- Scanner dùng token MEMBER_A thay vì MEMBER_B.
- RPT-A fixture đã bị xóa.
- Tenant/role mapping bị đổi ở môi trường test.
- API trả 429/503 hoặc WAF chặn mọi request.
- Route bị 404 do sai host/base path.
- Job ZAP không có ca so sánh quyền object, chỉ chạy spider/active scan thông thường.

Khi đó kết quả **NOT_REPRODUCED** có thể chưa đủ; cần ghi **BLOCKED_AUTH/BLOCKED_ENV/INCONCLUSIVE** và yêu cầu test có fixture đối chứng. Không coi một cuộc scan tự động sạch alert là “quyền object đã an toàn”.

### 7.4. Tái xuất hiện trên cấu hình thay vì code

Một DAST alert “thiếu security header” từng được sửa ở ingress. Sau một lần cập nhật Helm/chart hoặc đổi CDN, header lại biến mất trên một nhóm route:

~~~text
Application code không thay đổi.
Ingress policy ở deployment d1: header có mặt.
Ingress policy ở deployment d2: header bị thiếu.
~~~

Nếu chính sách yêu cầu header đó và phép thử kiểm chứng đúng response/tầng xử lý, đây có thể là **configuration regression**. Không đi tìm commit Java gây lỗi chỉ vì dashboard code scanning hiển thị alert.

Với loại lỗi này, identity nên bao gồm **service, origin/route class, header policy và thành phần chịu trách nhiệm**, liên kết nhiều observation nếu cùng gateway rule. Cần giữ danh sách route bị ảnh hưởng để kiểm chứng bản sửa bao phủ đủ.

## 8. Quy trình triage khi scanner báo “new”

### 8.1. Mười bước có thể kiểm toán

1. **Kiểm tra run health:** scanner hoàn tất không, có lỗi nạp rule hoặc build thiếu module không?
2. **Đối chiếu phạm vi:** repo, branch, commit, đường dẫn/quy tắc, host, deployment, tài khoản test, method.
3. **Kiểm tra identity:** fingerprint, rule semantics, code flow/endpoint; có trùng issue đã biết không?
4. **Tách lý do mới:** code change, rule update, mở rộng scope, thay identity, lỗi cũ chưa ghi nhận.
5. **Ghi bằng chứng gốc:** SARIF/JSON, request/response đã che secret, tool/rule version.
6. **Đọc luồng và policy:** source–sink với SAST; actor/action/object với DAST; kiểm tra ranh giới quyền.
7. **Xác minh an toàn:** dùng unit/integration fixture hoặc DAST trong môi trường và dữ liệu được phép.
8. **Đánh giá rủi ro:** impact, exposure, reachability, compensating controls và mức tin cậy.
9. **Gán owner và hành động:** sửa, điều tra thêm, chấp nhận rủi ro có phê duyệt hoặc đóng false positive có bằng chứng.
10. **Tạo regression test và mốc theo dõi:** commit, deploy, retest, due date, scan tiếp theo.

### 8.2. Decision tree cho trạng thái mới/tồn đọng/tái xuất hiện

~~~mermaid
flowchart TD
    A[Nhận source alert mới của scanner] --> B{Scan và scope đáng tin?}
    B -->|Không| C[BLOCKED / RUN_INVALID, sửa khả năng quan sát]
    B -->|Có| D{Có identity khớp issue trước?}
    D -->|Không| E{Có thay rule/scope/identity?}
    E -->|Có| F[FIRST_OBSERVED, điều tra detection cause]
    E -->|Không| G[NEW_CANDIDATE, xác minh nguồn gốc]
    D -->|Có| H{Issue ở trạng thái nào?}
    H -->|OPEN / IN_PROGRESS| I[BACKLOG, ghi observation mới]
    H -->|FIXED_VERIFIED| J[REOPEN_PENDING_REVIEW]
    H -->|FALSE_POSITIVE| K[RECHECK_PRIOR_EVIDENCE]
    H -->|ACCEPTED_RISK| L[CHECK_SCOPE_AND_EXPIRY]
    J --> M{Có bằng chứng lỗ hổng quay lại?}
    M -->|Có| N[REINTRODUCED_CONFIRMED / REOPENED]
    M -->|Chưa| O[INCONCLUSIVE]
~~~

**Không được tự tạo trạng thái FIXED_VERIFIED chỉ từ việc source alert vắng mặt.** Phải có bằng chứng code/config đã sửa theo policy, test tương ứng và/hoặc bản deploy phù hợp.

### 8.3. Những kết quả triage không được coi là PASS

| Kết quả | Ý nghĩa | Hành động |
|---|---|---|
| NEW_CANDIDATE | Lần đầu thấy trong phạm vi | Phân công review |
| NEEDS_REVIEW | Cần bổ sung ngữ cảnh hoặc bằng chứng | Đặt hạn triage |
| INCONCLUSIVE | Đã kiểm tra nhưng chưa quyết định được | Lưu giả định và blocker |
| BLOCKED_SCOPE | Không có quyền thử đường gọi/action | Báo scope owner, không tự mở rộng |
| BLOCKED_AUTH | Không xác minh được principal/test session | Sửa test harness |
| RUN_PARTIAL | Scanner chưa bao phủ phần cần kiểm tra | Sửa pipeline, không đóng issue |
| ACCEPTED_RISK | Có phê duyệt chấp nhận theo thời hạn | Theo dõi expiry và kiểm soát bù |
| FALSE_POSITIVE | Có bằng chứng phủ định giả thuyết finding | Giữ lý do, reviewer, rule version |

Một finding **FALSE_POSITIVE** vẫn có thể cần review lại nếu rule/model thay đổi hoặc code path không còn khớp các giả định cũ. Nhưng không tự biến mọi false positive lặp lại thành lỗi tái xuất hiện.

## 9. Ưu tiên backlog: không chỉ severity và ngày tạo

### 9.1. Các chiều đánh giá

| Yếu tố | Câu hỏi | Ví dụ |
|---|---|---|
| Impact | Nếu khai thác, ảnh hưởng bí mật/toàn vẹn/sẵn sàng thế nào? | Lộ thông tin tenant hoặc thay đổi quyền |
| Exposure | Ai có thể tiếp cận đường tấn công? | ANON internet so với mạng ops giới hạn |
| Exploitability/reachability | Input có thực sự tới sink/action không? | Taint flow, guard, feature flag |
| Asset criticality | Hệ thống/tài sản quan trọng đến mức nào? | Dịch vụ thanh toán so với demo |
| Data sensitivity | Loại dữ liệu chịu ảnh hưởng là gì? | PII, token, báo cáo giả |
| Breadth | Một route, nhiều tenant hoặc cả gateway? | Header policy ở ingress ảnh hưởng nhiều API |
| Confidence | Bằng chứng xác minh đến đâu? | Confirmed DAST so với rule cú pháp |
| Age/SLA | Issue đã tồn tại bao lâu, có quá hạn không? | Đã mở quá hạn xử lý |
| Recurrence | Đã từng được sửa rồi quay lại không? | Regression sau refactor |
| Compensating controls | Có biện pháp bù hiệu quả được kiểm chứng không? | Chặn ingress hoặc phân quyền service |
| Fix complexity | Mức khó sửa và rủi ro triển khai? | Query binding so với thay đổi kiến trúc |

Không tự đồng nhất **severity của scanner** với **priority của backlog**. Finding high severity có thể chưa reachable trong bản deploy; một finding medium nhưng là bypass auth trên API phổ biến có thể cần ưu tiên cao sau xác minh.

### 9.2. Mô hình ưu tiên có giải thích

~~~text
Priority = policy(
  validated impact,
  exposure/reachability,
  asset/data criticality,
  confidence,
  age/SLA,
  recurrence,
  verified compensating controls
)
~~~

Không có một công thức điểm số phổ quát đúng cho mọi tổ chức. CVSS, EPSS, threat modeling, business impact và exploit intelligence có thể hỗ trợ khi phù hợp, nhưng cần hiểu nguồn dữ liệu, phiên bản và giới hạn. Ví dụ một score khai thác theo thống kê không tự là xác suất chính xác một đoạn mã riêng sẽ bị khai thác vào ngày mai.

### 9.3. Ma trận ưu tiên minh họa

| Issue | Bằng chứng | Phạm vi | Ưu tiên minh họa | Giải thích |
|---|---|---|---|---|
| AUTHZ-01 | BOLA đã xác nhận bằng fixture trên API internet | Nhiều tenant | P1 | Rò dữ liệu trái quyền, tác động rõ |
| SQLI-02 | SAST flow nghi injection, endpoint cần auth và chưa test | Một endpoint staging | PENDING_TRIAGE | Chưa biết reachability/tác động thực |
| HDR-03 | Header policy bị thiếu trên route public | Ingress nhiều dịch vụ | P2/P3 tùy policy | Ảnh hưởng rộng nhưng cần biết header và threat model |
| LOG-04 | Tool phát hiện logging dữ liệu đã che đúng | Code path nội bộ | FALSE_POSITIVE theo giả thuyết nguồn | Có chứng cứ không lộ dữ liệu nhạy cảm |
| AUTHZ-05 | Regression BOLA sau rollback production | API private | P1 | Lỗi quay lại ở bản được sử dụng, cần kiểm soát ngay |

P1/P2/P3 chỉ là **nhãn ví dụ của một chính sách nội bộ**; SLA cụ thể do tổ chức quy định. Không gán tất cả lỗi reintroduced thành critical mà không đánh giá impact và scope, nhưng nên có **escalation và root-cause review** cho regression vì quy trình phòng ngừa đã thất bại.

### 9.4. SLA và tuổi backlog

**Age** nên được định nghĩa rõ:

~~~text
Observation age  = current time - firstObservedAt
Confirmed age    = current time - confirmedAt
Overdue duration = max(0, current time - dueAt)
Reopened age     = current time - reopenedAt
~~~

Không dùng tuổi observation làm bằng chứng chắc chắn lỗi đã tồn tại từ ngày đó hay trước đó. Nếu một issue được xác nhận từ nhiều tháng trước nhưng scanner vừa đổi fingerprint, **firstObservedAt của observation mới** không được reset tuổi xử lý issue.

Ví dụ policy nội bộ có thể yêu cầu:

- Issue đã xác nhận mức ưu tiên P1: escalation sớm và hạn sửa do cơ chế khẩn cấp quyết định.
- Issue P2: owner và due date rõ ràng; review định kỳ.
- Issue P3: xếp backlog với kế hoạch theo sprint hoặc release.
- Finding còn NEEDS_REVIEW: **SLA triage riêng**, không dùng chung SLA fix khi chưa đủ bằng chứng.
- Accepted risk: có approver, compensating controls và **expiry**; hết hạn phải review lại.

Không đưa vào giáo trình một thời hạn bắt buộc toàn ngành kiểu “P1 phải sửa 24 giờ” khi chưa có policy cụ thể. Mỗi doanh nghiệp cần gắn SLA với nguồn lực, hệ thống, quy định và mức rủi ro thực.

### 9.5. Cách phân loại backlog hữu ích

| Bucket | Dùng để | Tín hiệu hành động |
|---|---|---|
| New and untriaged | Vừa thấy lần đầu | Cần phân công và xác minh |
| Confirmed open | Đã xác nhận nhưng chưa sửa | Cần fix plan/owner |
| Fix in progress | Có PR/chủ xử lý | Theo dõi tiến độ/test |
| Pending deploy | Fix merge nhưng chưa có ở environment ảnh hưởng | Theo dõi release |
| Pending verification | Đã deploy hoặc scanner không còn thấy, chờ test đủ | Không đóng sớm |
| Overdue | Quá hạn theo priority/SLA | Escalation |
| Recurring/reopened | Tái xuất hiện đã có bằng chứng | Root-cause review và test chống hồi quy |
| Accepted with expiry | Có chấp nhận rủi ro tạm thời | Nhắc review khi hết hạn |
| Blocked | Thiếu scope/test env/dependency | Gỡ blocker, không bỏ khỏi dashboard |

**Backlog hữu ích là backlog có hành động**: mỗi bucket phải chỉ ra ai chịu trách nhiệm và điều gì làm nó chuyển trạng thái.

## 10. Cách đóng lỗi và mở lại với bằng chứng

### 10.1. Tại sao “không còn alert” chưa phải điều kiện đóng?

Một kết quả vắng mặt có ít nhất bốn khả năng:

1. **FIX_CANDIDATE:** code/config có thay đổi làm scanner không còn báo.
2. **SCAN_COVERAGE_GAP:** module, route, user hoặc rule bị bỏ qua.
3. **IDENTITY_CHANGE:** vị trí/rule/fingerprint đổi nhưng lỗi vẫn còn.
4. **ENVIRONMENT_MISMATCH:** quét nhánh hoặc bản deploy không chứa code được theo dõi.

Một issue nên chuyển **FIX_PENDING_VERIFICATION** khi bản sửa được chuẩn bị/merge và có thể bắt đầu test. Chỉ khi đủ điều kiện theo policy mới chuyển **FIXED_VERIFIED**. Cần ghi rõ **phạm vi đã xác minh**, ví dụ main tại commit c104, staging build b11, hoặc production release r5.

### 10.2. Tiêu chí đóng cho SAST

Với lỗi SQL injection:

- Bản sửa xóa hoặc kiểm soát đúng đường dữ liệu nguy hiểm.
- Reviewer kiểm tra **sink, source, sanitizer và quyền truy cập**.
- Scan với rule/query pack đủ phạm vi trên commit chứa bản sửa.
- Unit/integration test có fixture kiểm tra hành vi an toàn và chức năng không bị hỏng.
- Trạng thái build/database và rule coverage được xác nhận.
- Nếu issue ảnh hưởng một release branch khác, bản sửa/backport ở đó phải có trạng thái riêng.

**Không tự chạy payload gây tác động vào database thật.** Dùng integration test có database cô lập và dữ liệu tổng hợp.

### 10.3. Tiêu chí đóng cho DAST

Với lỗi BOLA:

- Fixture có hai account và đối tượng có owner/tenant rõ ràng.
- Ca dương: chủ sở hữu hợp lệ vẫn đọc được dữ liệu giả.
- Ca âm: actor trái quyền không đọc/sửa được đối tượng.
- Đúng session/role, host, HTTP method, bản deploy và cache path.
- Có kiểm tra response body hoặc trạng thái đối tượng thực tế.
- Nếu có nhiều route/method hoặc nhiều tenant bị ảnh hưởng, test phạm vi đại diện được phê duyệt phải bao phủ chúng.
- Regression test được gắn vào pipeline hoặc kế hoạch kiểm thử release.

Một response 403 có thể do CSRF/WAF ở ngoài logic object authorization; cần kiểm tra nó phản ánh **đúng nguyên nhân từ chối** khi mục tiêu là chứng minh fix BOLA.

### 10.4. Quy trình mở lại lỗi cũ

~~~text
1. Một alert mới được đối chiếu với issue FIXED_VERIFIED.
2. Ghi observation, bản deploy/commit, rule/scope và dấu vết.
3. Chuyển REOPEN_PENDING_REVIEW, không tự CONFIRMED.
4. So lại fix commit và branch/deployment đang kiểm thử.
5. Xác minh bằng fixture hoặc review code và chính sách tương ứng.
6. Nếu vấn đề thực sự trở lại: REOPENED/REINTRODUCED_CONFIRMED.
7. Đánh giá lại impact, owner, SLA, kiểm soát bù và release gate.
8. Điều tra nguyên nhân regression; bổ sung test/ngăn ngừa tái diễn.
~~~

Lỗi mở lại có thể cần **một incident mới** nếu tác động thực tế khác hoặc phạm vi rộng hơn, nhưng vẫn nên liên kết issue tiền nhiệm để giữ lịch sử. Không xóa history hoặc reset thời gian xử lý chỉ để dashboard gọn hơn.

### 10.5. Root cause analysis cho regression

Ngoài sửa lại code, nên trả lời:

- Vì sao code/config cũ được đưa trở lại (cherry-pick, rollback, merge conflict, copy-paste)?
- Unit/integration test chống lỗi này có tồn tại và có chạy trên PR không?
- Rule có bị tắt hoặc bị exclude sau khi sửa?
- DAST có chạy đúng account/role/fixture và environment không?
- Bản sửa có đi hết các nhánh hỗ trợ và vùng deployment không?
- Có thiếu owner/approval để kiểm soát thay đổi tại gateway, service mesh hoặc CI?
- Dữ liệu fixture có bị xóa khiến ca test không kiểm được quyền?

**Regression tốt nhất được phòng bằng một test có bằng chứng đã từng FAIL khi lỗi tồn tại và PASS khi fix**, kết hợp review code/config và release policy. Nếu chỉ thêm một rule SAST quá rộng mà liên tục false positive, người phát triển dễ tắt rule; nên tối ưu chất lượng rule và bổ sung integration test đúng mục tiêu.

## 11. Tích hợp quản lý vòng đời finding vào CI/CD

### 11.1. Tách pipeline health, finding ingest và security gate

~~~mermaid
flowchart TD
    A[Pull request hoặc release build] --> B[Pin tool/rule + ghi commit/scope]
    B --> C[Semgrep/CodeQL và API/DAST test được cấp phép]
    C --> D{Scan hoàn tất và coverage hợp lệ?}
    D -->|Không| E[FAIL_SCAN / BLOCKED, không kết luận an toàn]
    D -->|Có| F[Ingest raw + SARIF/native với provenance]
    F --> G[Identity matching + baseline comparison]
    G --> H[New / Backlog / Reopen Pending / Ambiguous]
    H --> I[Triage và risk prioritization]
    I --> J{Release policy}
    J -->|Bypass đã xác nhận vượt ngưỡng| K[Fail security gate]
    J -->|Cần review/ngoại lệ| L[Hold hoặc phê duyệt có hạn]
    J -->|Đạt theo phạm vi| M[Proceed + lưu bằng chứng]
    K --> N[Fix + test hồi quy + scan lại]
    L --> N
~~~

**Scan health gate** hỏi: tool có thực sự phân tích đủ và xuất kết quả có thể kiểm chứng không? **Security gate** hỏi: với các finding đã có bằng chứng và chính sách rủi ro hiện hành, release có được phép tiếp tục không?

Hai gate không thay thế nhau. Một scanner chạy lỗi mà trả output trống không nên tạo tín hiệu “0 finding = PASS”. Một issue đã CONFIRMED_OPEN cũng không tự bị bỏ qua chỉ vì scan PR mới không quan sát được trong phần code thay đổi.

### 11.2. Quy tắc PR mới khác quy tắc backlog

Nhiều nhóm áp dụng định hướng:

- **Không tạo thêm nợ mới:** những issue mới được xác nhận do PR đưa vào và vượt ngưỡng policy phải được sửa hoặc qua quy trình ngoại lệ trước khi merge.
- **Backlog có kế hoạch:** issue tồn từ trước được gán owner, ưu tiên, hạn sửa, kiểm soát bù và theo dõi tuổi; không vì tồn đọng mà mãi bị bỏ qua.
- **Ngăn lỗi tái xuất hiện:** reintroduced đã xác minh thường phải được xử lý trước khi merge/deploy, đồng thời xem vì sao regression test không ngăn được.
- **Tách first-observed từ rule update:** không tự chặn mọi PR vì bộ rule mới phát hiện hàng loạt nợ có từ trước; đưa chúng vào triage/backlog theo rủi ro.
- **Không bỏ qua issue nghiêm trọng trong backlog:** nếu đã xác nhận một rủi ro rất cao vượt ngưỡng phát hành, chính sách có thể buộc chặn release, không miễn trừ chỉ vì nó không mới.

Đây là **mô hình governance minh họa**. Quyết định gate thực tế phải theo policy của tổ chức và quyền owner/approver, không được cố định chỉ bằng một con số severity chưa kiểm chứng.

### 11.3. Manifest kiểm tra thay đổi giữa hai run

~~~yaml
# Manifest nội bộ minh họa; KHÔNG phải schema chạy trực tiếp của CI.
service: reports-api
repository: example/reports-api
pipeline:
  kind: pull-request
  source_commit: "c150-example"
  target_baseline: "BASE-main-c140"
scan_requirements:
  sast:
    tools: [Semgrep, CodeQL]
    expected_languages: [java]
    require_completed_run: true
    require_scope_comparison: true
  dast:
    environment: staging
    deployment_revision: "b150-from-c150"
    require_test_identity: true
    allowed_methods: [GET, HEAD, OPTIONS]
policy:
  block_confirmed_new_above_priority: P1
  hold_confirmed_reintroduced_above_priority: P1
  backlog_requires_owner: true
  existing_accepted_risk_requires_valid_expiry: true
  invalid_scan_is_not_pass: true
report:
  retain_source_provenance: true
  show_ambiguous_matches: true
  redact_credentials: true
~~~

Manifest trên chỉ mô tả **mục tiêu kiểm tra**. Trường allowed_methods không cấp quyền dùng POST/PATCH/DELETE để thử tác động trên staging; nếu test cần chúng, phải có integration job cô lập theo scope riêng. Phần policy cụ thể phải được triển khai bằng công cụ/trình điều phối phù hợp.

### 11.4. Trạng thái SARIF và identity của nền tảng nhận

Khi dùng **SARIF 2.1.0** từ Semgrep hoặc CodeQL, có thể nhận các trường như result.ruleId, locations, fingerprints/partialFingerprints và baselineState khi exporter hỗ trợ. Chúng giúp consumer theo dõi alert theo thời gian, nhưng:

- Không bảo đảm fingerprint ổn định qua mọi tool version hoặc file rename.
- Không bảo đảm tiêu chí **new/unchanged/absent** của producer trùng với trạng thái issue trong backlog nội bộ.
- Không mang đầy đủ trạng thái release branch, production deployment, risk acceptance và owner theo cùng một chuẩn.
- Không tự chứa đủ thông tin xác minh false positive hay DAST object-level policy.

Vì vậy, nên giữ một **lớp canonical issue/triage** có lịch sử và relation tới source alerts, thay vì coi số alert “new” trong giao diện code scanning là số lỗi bảo mật mới được tạo trong PR.

### 11.5. DAST smoke và kiểm thử hồi quy có phạm vi

Với **OWASP ZAP**, không được giả định active scan tìm được mọi lỗ hổng logic hoặc phân quyền. Khi một bug được sửa, hãy bổ sung **ca test cụ thể**:

~~~text
Given: fixture RPT-A thuộc MEMBER_A, không chia sẻ cho MEMBER_B
When: MEMBER_A GET /api/reports/RPT-A
Then: dữ liệu giả của A được trả đúng

When: MEMBER_B GET /api/reports/RPT-A
Then: không trả dữ liệu riêng của A
And: identity kiểm thử thực sự là MEMBER_B
And: response không phải SPA shell hoặc trang login
~~~

Nếu sửa lỗi có tác dụng phụ (duyệt/xóa), dùng integration fixture với rollback và assert trạng thái cuối; không active-scan dữ liệu production. ZAP có thể bổ sung HTTP observation, nhưng không tự hiểu toàn bộ **role/object/tenant policy**.

### 11.6. Bảo vệ dữ liệu trong pipeline

Kết quả có thể chứa code snippet, source path, request URL, token/cookie, log hay dữ liệu giả. Hãy:

- Che credentials trước khi xuất artifact và không in raw Authorization/Cookie vào CI log.
- Lưu SARIF và báo cáo ZAP gốc trong kho có quyền/retention phù hợp.
- Liên kết finding bằng ID, không đính kèm payload chứa dữ liệu thật vào ticket công khai.
- Gắn commit, scan config, environment và identity test rõ ràng.
- Nếu phát hiện secret/dữ liệu riêng thật, dừng thu thập và theo quy trình ứng phó, không lặp request để tăng bằng chứng.

## 12. Mô hình dữ liệu quản lý issue và observation

### 12.1. Một issue canonical, nhiều observations

Ví dụ một bản ghi **minh họa**, không phải schema SARIF/CodeQL/ZAP:

~~~yaml
issue_id: SEC-EXAMPLE-0042
title: "SQL query may include user-controlled input"
category: "injection"
scope:
  repository: "example/reports-api"
  service: "reports-api"
  affected_branches: [main, release-1.x]
owner: "team-reports"
priority: P2
lifecycle: CONFIRMED_OPEN
first_observed_at: "2026-11-10T08:00:00Z"
confirmed_at: "2026-11-11T09:00:00Z"
due_at: "2026-12-15T00:00:00Z"
last_observed_at: "2026-12-01T11:00:00Z"
current_assessment:
  impact: "Potential unauthorized query behavior"
  reachability: "Confirmed for synthetic input path"
  evidence_ref: "restricted-evidence://SEC-EXAMPLE-0042"
observations:
  - source_tool: CodeQL
    rule_id: "lab.java.sql-flow"
    revision: "c100-example"
    rule_pack: "r1"
    source_finding_ref: "restricted-scan://run100/result7"
    classification: FIRST_OBSERVED
  - source_tool: Semgrep
    rule_id: "lab.java.sql-string"
    revision: "c101-example"
    rule_pack: "r1"
    source_finding_ref: "restricted-scan://run101/result2"
    classification: CORRELATED_EVIDENCE
  - source_tool: CodeQL
    rule_id: "lab.java.sql-flow"
    revision: "c110-example"
    rule_pack: "r1"
    source_finding_ref: "restricted-scan://run110/result4"
    classification: OBSERVED_AGAIN
remediation:
  fix_commit: null
  fixed_verified_at: null
  accepted_risk_until: null
~~~

Tất cả ID, ngày và URI trên là **fixture**, không trỏ tới kho thực. Chúng minh họa lý do cần quản lý **một issue có nhiều observations**. Trong hệ thống thật, observations có thể cần được lưu thành bảng riêng, giữ immutable provenance và audit các thay đổi trạng thái.

### 12.2. Quy tắc cập nhật trạng thái có thể kiểm thử

~~~text
On new scan result:
  assert scan coverage and source context are sufficient
  resolve or review source alert identity
  if no matching issue:
      create NEW_CANDIDATE with detection cause = UNKNOWN
  else if issue is OPEN/IN_PROGRESS:
      append OBSERVED_AGAIN; preserve firstSeen/age
  else if issue is FIXED_VERIFIED:
      append observation; set REOPEN_PENDING_REVIEW
  else if issue is FALSE_POSITIVE or ACCEPTED_RISK:
      append observation; review decision, scope and expiry

On scan result absent:
  if run incomplete or scope changed:
      classify NOT_EVALUATED/OUT_OF_COVERAGE
  else:
      mark NOT_OBSERVED; do not auto-close

On verified remediation:
  record fix revision, deployment scope, tests and reviewer
  set FIXED_VERIFIED only for validated scopes
~~~

Đây là **pseudocode nghiệp vụ**, không phải bộ quy tắc chạy tự động nguyên trạng. Việc đối chiếu identity trong thực tế phải có bước xử lý **ambiguous match**; không để một fingerprint va chạm khiến hai lỗi khác nhau bị merge.

### 12.3. Những ràng buộc nên có trong hệ thống theo dõi

- Issue ID ổn định; source alert ID có thể khác theo tool/run.
- Không thay đổi firstObservedAt chỉ vì finding được thấy lại.
- Observation gắn **scan ID, revision, scope và rule version**; không mất lịch sử.
- Trạng thái REOPENED phải có **previous fixed evidence + new confirmed evidence**.
- Trạng thái FALSE_POSITIVE cần lý do, người review và phạm vi áp dụng.
- Accepted risk phải có expiry/approver và được review lại khi rủi ro/điều kiện đổi.
- Các nhánh/release còn ảnh hưởng được ghi riêng, không đóng hết theo main.
- Owner chuyển nhóm phải có lịch sử; backlog không được trôi vào bucket “unassigned”.
- Không lưu secret hoặc PII chỉ để xây fingerprint/issue identity.

## 13. Dashboard và số liệu theo dõi có ý nghĩa

### 13.1. Báo cáo tồn đọng theo snapshot

Ví dụ tại một mốc kiểm toán giả định:

| Bucket issue | Số issue | Mục tiêu hành động |
|---|---:|---|
| New untriaged | 12 | Reviewer xác minh và gán owner |
| Confirmed open | 18 | Fix theo priority/SLA |
| In progress | 9 | Theo dõi PR và dependency |
| Pending verification | 7 | Retest/scan đủ scope |
| Reopened confirmed | 3 | Escalation và RCA |
| Accepted risk còn hạn | 5 | Review expiry, kiểm soát bù |
| Blocked | 6 | Gỡ trở ngại quyền/môi trường |
| **Tổng nhóm đang theo dõi** | **60** | Mỗi issue thuộc đúng một bucket chính |

Đây là ảnh chụp **các issue**, không phải 60 source alerts. Nếu một issue được CodeQL và Semgrep báo nhiều lần, vẫn có một bản ghi canonical trong snapshot, kèm lịch sử observations.

Không tự cộng bucket **Reopened confirmed** vào **Confirmed open** lần nữa nếu hệ thống vốn đã coi reopened là một nhóm con của open. Mẫu bảng trên quy ước chúng là **các bucket loại trừ nhau**.

### 13.2. New issues, closed issues và backlog biến động

Một phương trình để đối chiếu:

~~~text
Closing backlog =
  Opening backlog
  + New issues entering backlog
  + Reopened issues returning to backlog
  - Issues validly closed
  - Issues removed after justified identity corrections
~~~

Ví dụ:

~~~text
Opening backlog:                  40
New confirmed issues:             +8
Reopened confirmed issues:        +3
Fixed verified/validly closed:    -7
Justified duplicate corrections:  -2
-------------------------------------
Closing backlog:                  42
~~~

Phương trình dùng cho **một hệ thống định nghĩa bucket nhất quán**. Nếu accepted risk vẫn thuộc backlog, đừng trừ chúng như đã sửa; nếu hệ thống tách accepted risk khỏi active backlog, phải thể hiện một dòng chuyển trạng thái và chỉ số đi kèm, không khiến số issue biến mất.

### 13.3. Tốc độ xử lý và chỉ số thời gian

| Chỉ số | Cách đo | Lưu ý |
|---|---|---|
| Time to triage | confirmed/reviewedAt - firstObservedAt | Cần phân biệt lần đầu thấy so với lần được assign |
| Time to remediate | fixedVerifiedAt - confirmedAt | Chỉ tính issue có mốc đủ dữ liệu |
| Backlog age | asOf - confirmedAt hoặc firstObservedAt | Ghi rõ chọn cách nào |
| Overdue count | Số issue open quá dueAt | Không gộp accepted risk đúng hạn với quá hạn |
| New confirmed rate | Số issue xác nhận mới mỗi kỳ | Có thể tăng do rule/scope mở rộng |
| Fix verification rate | Issue hoàn tất đủ fix evidence / issue đến bước verify | Không chỉ đếm PR merge |
| Reopen rate | Issue reopened / tập issue đã fixed theo cohort | Cần cùng cửa sổ theo dõi để tránh sai lệch |
| Scan coverage health | Run hợp lệ / tổng run kỳ vọng; file/rule coverage | Không lẫn với số lỗ hổng |
| Suppression expiry | Ngoại lệ hết hạn cần review | Không coi suppression là bản sửa |

**Lưu ý khi đo reopen rate:** Nếu chỉ theo dõi issue vừa sửa trong bảy ngày, một lỗi quay lại sau ba tháng sẽ bị bỏ qua; các issue sửa gần cuối kỳ cũng chưa có đủ thời gian để tái xuất hiện. Nên dùng **cohort thời điểm fixed** và cửa sổ theo dõi rõ, hoặc báo số reopen cùng hạn chế thống kê.

### 13.4. Phân tích mẫu giả định

Trong một tháng, nhóm ghi nhận:

~~~text
Source alerts từ các lần quét:     120
Sau dedup observation:              75
Sau correlate root cause:           51 issue candidates
Đã review:                          41 issues
Confirmed:                          24 issues
False positive:                     11 issues
Inconclusive:                        6 issues
Chưa review:                        10 issues
~~~

Tỷ lệ false positive **trong các issue đã review** là 11/41 ≈ **26,8%**. Tỷ lệ confirmed **trong tập đã review** là 24/41 ≈ **58,5%**. Không dùng 11/120 để kết luận false positive rate của rule vì 120 là **source alerts** có thể chứa duplicates, còn 11 là **issue canonical** sau review.

Các chỉ số khác nhau có **đơn vị và mẫu số khác nhau**. Dashboard cần ghi rõ “source alerts”, “observations”, “issue candidates”, “confirmed issues”, “fix tasks” để tránh báo cáo sai xu hướng.

### 13.5. Đọc xu hướng khi hệ thống quét được mở rộng

Nếu lần này scanner phân tích thêm một ngôn ngữ hoặc 30 endpoint mới, số finding FIRST_OBSERVED có thể tăng mạnh. Đây có thể là **tăng độ bao phủ phát hiện**, không nhất thiết là tốc độ tạo lỗi tăng.

Dashboard nên chú thích:

- Ngày nâng cấp tool/rule pack.
- Ngày thêm repo/ngôn ngữ hoặc đổi include/exclude.
- Thay đổi identity/fingerprint algorithm.
- Thay đổi account/tenant/permission trong DAST.
- Thay đổi scanner timeout và run failure rate.
- Migration backlog hoặc quyết định merge/split issue.

**Không đánh giá đội phát triển chỉ bằng số alert giảm**, vì một pipeline lỗi cũng có thể làm con số bằng không.

## 14. Vận hành backlog theo trách nhiệm và thời điểm

### 14.1. Nhịp làm việc đề xuất

| Thời điểm | Việc thực hiện | Kết quả cần có |
|---|---|---|
| Mỗi pull request | So finding mới và tái xuất hiện so với baseline hợp lệ | PR annotation, triage/gate |
| Sau khi nâng rule pack | Phân loại finding mới do rule/scope | Nợ mới được phát hiện, không quy lỗi nhầm PR |
| Sau triển khai staging | Đối chiếu build SHA, DAST và integration fixture | Trạng thái fix verified tại staging |
| Trước release | Rà issue tồn trong nhánh/bản deploy mục tiêu | Quyết định release/exception có owner |
| Hằng ngày với đội xử lý cảnh báo | Triage candidate mới, blocked và regression | Không để warning chưa ai nhận |
| Hằng tuần | Review backlog, overdue, dependency và expiry | Điều chỉnh ưu tiên/sprint |
| Hằng tháng/quý | Phân tích trend, root cause và chất lượng scanner | Cải thiện test và detection coverage |
| Khi phát hiện tái xuất hiện | Đánh giá khẩn tác động và đường hồi quy | Tạm kiểm soát ảnh hưởng, RCA, regression test |

Đây là **lịch minh họa**, không phải yêu cầu bắt buộc. Dịch vụ trọng yếu có thể cần cadence nhanh hơn; những thay đổi ít rủi ro có thể được xử lý theo sprint. Quan trọng là mỗi trạng thái có **owner, hành động tiếp theo và tiêu chí chuyển trạng thái**.

### 14.2. Phân chia trách nhiệm

| Vai trò | Trách nhiệm điển hình |
|---|---|
| Development team | Đọc code/flow, sửa lỗi, viết unit/integration regression test |
| Product/service owner | Xác định policy chức năng, impact dữ liệu và yêu cầu chấp nhận rủi ro |
| Security/DevSecOps | Review bằng chứng, severity/priority, chất lượng scanner, phương pháp test |
| Platform/SRE | Đối chiếu ingress, gateway, runtime build, deployment rollback, logs |
| Release manager | Dùng policy gate, giữ bằng chứng release và theo dõi ngoại lệ |
| Risk approver theo thẩm quyền | Phê duyệt accepted risk có lý do, phạm vi và expiry |

Không phải tổ chức nào cũng có đủ các vai trò tách biệt. Dù một người kiêm nhiều chức năng, cần minh bạch **ai đã xác nhận finding, ai đã sửa, ai đã kiểm tra lại và ai chấp nhận rủi ro**.

### 14.3. Một mẫu ticket backlog hữu ích

~~~yaml
# Ví dụ hồ sơ issue; không phải format của Jira hoặc GitHub Issues.
issue_id: "SEC-LAB-107"
title: "Object-level authorization missing on synthetic report API"
issue_class: "BOLA"
source_alerts: ["ZAP-LAB-A", "CodeQL-LAB-B"]
source_provenance: "restricted-report://scan-b24"
detected:
  first_observed: "2026-11-01T10:00:00Z"
  last_observed: "2026-11-12T09:00:00Z"
  baseline_id: "BASE-release-b20"
  detection_cause: "CODE_CHANGE_CONFIRMED"
scope:
  service: "reports-api"
  affected_builds: ["b22", "b23", "b24"]
  environment: "staging-lab"
  route: "GET /api/reports/{id}"
  test_actor: "MEMBER_B"
  test_object: "RPT-A owned by MEMBER_A"
status: CONFIRMED_OPEN
priority: P1
owner: "team-reports"
next_action: "Restore owner/tenant guard and add regression test"
due_at: "2026-12-10T00:00:00Z"
evidence_ref: "restricted-evidence://SEC-LAB-107"
fix:
  pull_request: null
  commit: null
  deployment: null
  verified_at: null
~~~

Đây là **fixture học thuật**, không phải lỗ hổng đang tồn tại. Dữ liệu của account test được giữ tối thiểu; không chép token/PII vào ticket, không dùng đường dẫn evidence public khi có response nhạy cảm.

### 14.4. Quy trình khi một lỗi bị báo tái xuất hiện

Để không biến việc reopen thành trao đổi cảm tính, nên có một mẫu báo cáo gồm:

1. **Fixed evidence trước đây:** fix commit/bản deploy, test từng FAIL trước fix và PASS sau fix, ngày xác minh.
2. **New observation:** scan ID, source tool, rule/flow, environment và bản deploy, identity match.
3. **Regression verification:** ca thử đã được phê duyệt, fixture, principal, response/side effect, lý do kết luận.
4. **Root cause:** code được đưa lại, config rollback, sai backport, pipeline thiếu rule hay nguyên nhân khác.
5. **Containment:** biện pháp hạn chế tạm thời nếu impact yêu cầu.
6. **Remediation:** owner, due date, test mở rộng, phạm vi branch/deployment cần backport.
7. **Release decision:** gate hoặc ngoại lệ đã được người có thẩm quyền phê duyệt.

Đối với finding không có đủ chứng cứ, ghi **REOPEN_PENDING_REVIEW** với các việc cần xác minh; không dùng nhãn “confirmed recurrence” để ép team xử lý dựa trên suy đoán.

## 15. Bài thực hành: phân loại kết quả của ba đợt quét

### Bối cảnh và phạm vi

Nhóm DevSecOps vận hành dịch vụ Java/Spring reports-api trong lab. SAST dùng Semgrep và CodeQL trên repository; DAST dùng OWASP ZAP và các ca test quyền GET với account giả MEMBER_A/MEMBER_B. Không có quyền gửi các action ghi/xóa ở môi trường dùng chung. Có ba mốc:

~~~text
Baseline B0: main c100, rule pack r1, scan Java đầy đủ
Run B1:     main c110, rule pack r1, scan Java đầy đủ
Run B2:     main c120, rule pack r2, scanner được mở rộng

Production đang chạy build b90 từ release/1.x.
Staging đang chạy build b120 từ main c120.
~~~

Các tên commit, build, ID đều **giả định**, không phải dữ liệu hệ thống thực.

### Dữ liệu finding

| ID | Mốc/nguồn | Quan sát | Lịch sử được cung cấp |
|---|---|---|---|
| A | B1 / CodeQL | SQL concatenation ở Repo.java:20 | B0 đã có cùng flow, chưa sửa |
| B | B1 / Semgrep | SQL concatenation ở Repo.java:20 | Cùng sink với A, khác rule |
| C | B1 / CodeQL | User data đi vào shell ở PreviewService.java:60 | B0 không có; diff c101–c110 thêm lệnh |
| D | B1 / Semgrep | Lỗi đường dẫn ở ReportService.java:80 | B0 có; đã FIXED_VERIFIED tại c105, c110 đưa mẫu cũ trở lại |
| E | B2 / CodeQL | Dữ liệu nhạy cảm được ghi log | Rule chỉ có ở r2; code logging không đổi từ c90 |
| F | B2 / Semgrep | Finding A không còn xuất hiện | Rule r2 không còn kiểm tra mẫu này |
| G | B2 / CodeQL | Repo.java đổi sang file repository/SearchRepo.java:35 | Flow của A vẫn tồn tại; chỉ refactor đổi vị trí |
| H | DAST staging b120 | MEMBER_B đọc được RPT-A của A | Test chứng minh B không có quyền chia sẻ |
| I | DAST production b90 | Alert tương tự H | Production chưa nhận bản sửa đã có trên main |
| J | DAST staging b120 | Một ca BOLA không nhận event | Fixture RPT-A đã bị xóa, ca dương cũng fail |
| K | B2 / CodeQL | Không còn cảnh báo về một service | Build analysis bị thiếu module chứa service |
| L | B2 / Semgrep | Rule gắn permitAll cho GET /public/catalog | Product owner xác nhận public endpoint và không lộ private data |

### Nhiệm vụ A — Phân loại mười hai quan sát

Với A–L, hãy chọn một hoặc nhiều nhãn:

~~~text
BACKLOG / CORRELATED_EVIDENCE / NEWLY_INTRODUCED_CANDIDATE
REINTRODUCED_CONFIRMED / FIRST_OBSERVED_BY_RULE
OUT_OF_COVERAGE / LOCATION_CHANGED / CONFIRMED_DAST
OLD_BUILD_STILL_AFFECTED / INCONCLUSIVE
NEEDS_REVIEW / FALSE_POSITIVE_AFTER_VALIDATION
~~~

Với mỗi hàng, viết một câu **bằng chứng quyết định** và ghi nơi cần kiểm tra nếu thiếu thông tin. Không tự gắn NEWLY_INTRODUCED cho mọi finding chưa có trong B0 nếu tool hoặc rule pack thay đổi.

### Nhiệm vụ B — Mở lại lỗi đã sửa

Tình huống D từng được FIXED_VERIFIED ở c105 và được đưa lại ở c110. Bạn sẽ:

- Xác minh những trường nào trước khi chuyển sang REOPENED?
- Gắn root-cause review cho ai?
- Phải thêm test nào vào CI để ngăn regression tương tự?
- Bản sửa trên main có làm production release/1.x an toàn ngay không?

Hãy mô tả điều kiện chuyển từ REOPEN_PENDING_REVIEW sang REINTRODUCED_CONFIRMED và điều kiện đóng lần nữa.

### Nhiệm vụ C — Đánh giá lỗi không còn xuất hiện

Với F và K, vì sao không thể đánh dấu FIXED_VERIFIED? Giải thích cách đưa kết quả vào dashboard mà không giảm số backlog sai.

### Nhiệm vụ D — Backport và DAST

Với H và I, hãy trình bày:

1. Cần đối chiếu bản build, route, actor, tenant và fixture như thế nào?
2. Nếu production chạy b90 vẫn còn lỗi, là issue cũ tồn trên bản chưa sửa hay regression do code mới?
3. Nếu staging b120 đã sửa nhưng production chưa deploy, trạng thái issue theo từng môi trường là gì?
4. Tại sao J không phải bằng chứng fix BOLA?

Không sử dụng user/object thật trong phép thử; chỉ đưa ra quy trình/fixture theo quyền được cấp.

### Nhiệm vụ E — Thiết kế release gate

Đưa ra chính sách cho bốn tình huống:

- Một issue BOLA mới đã xác nhận ở PR và vượt ngưỡng rủi ro.
- Một SQLi backlog cũ còn trên release branch.
- Một alert mới do rule pack r2 phát hiện nhưng chưa được triage.
- Một issue đã FIXED_VERIFIED tái xuất hiện có bằng chứng trên main.

Làm rõ **scan health gate** khác **security gate** ra sao và cách ngoại lệ có thời hạn được xử lý.

### Nhiệm vụ F — Tính dòng chảy backlog

Nhóm có **25 issue open** đầu kỳ. Trong kỳ có **6 issue mới được xác nhận**, **2 issue từng đóng nay được mở lại**, **5 issue đã FIXED_VERIFIED** và **1 cặp issue được merge sau khi review vì duplicate thật** (giảm một issue khỏi đếm). Giả sử không có chuyển bucket nào khác:

1. Backlog cuối kỳ là bao nhiêu?
2. Nếu scanner chạy lỗi khiến 4 finding cũ không xuất hiện, backlog có giảm thêm bốn không?
3. Nếu 2 trong 6 issue mới được tìm thấy nhờ rule pack mới, ta có thể gọi cả 6 là lỗi do code kỳ này tạo ra không?

### Nhiệm vụ G — Đọc số liệu triage đúng mẫu số

Một tháng có 60 source alerts. Sau dedup và correlation, nhóm có 32 issue candidates, trong đó 20 đã review:

| Trạng thái review | Số issue |
|---|---:|
| Confirmed | 11 |
| False positive | 5 |
| Inconclusive | 4 |
| Chưa review | 12 |

Tính tỷ lệ confirmed và false positive **trên tập đã review**. Có được kết luận tỷ lệ false positive của mọi source alerts bằng 5/60 không? Vì sao?

### Nhiệm vụ H — Thiết kế ticket tối thiểu

Viết một hồ sơ issue cho lỗi D với các trường:

~~~text
issueId, sourceTool, ruleId, repository, branch, revision,
baseline, previousFixedEvidence, observationEvidence,
status, priorityRationale, owner, dueAt,
affectedDeployments, regressionTest, fixCommit,
verificationStatus, artifactPrivacy
~~~

Làm rõ các trường chưa biết cần để null/unknown và ai có trách nhiệm bổ sung.

### Gợi ý đáp án

**A — Phân loại:**

- A: **BACKLOG** vì B0 đã ghi đúng flow và issue chưa sửa.
- B: **CORRELATED_EVIDENCE** với A nếu review xác nhận cùng sink; giữ bản ghi nguồn Semgrep.
- C: **NEWLY_INTRODUCED_CANDIDATE**, vì diff cho thấy code mới; cần triage source/reachability để xác nhận.
- D: **REINTRODUCED_CONFIRMED** nếu matching issue/fix evidence và c110 thực sự đưa code nguy hiểm trở lại; cần giữ bằng chứng dòng thời gian.
- E: **FIRST_OBSERVED_BY_RULE**, không quy lỗi cho một PR không sửa đoạn logging.
- F: **OUT_OF_COVERAGE** do rule bỏ mẫu; issue A chưa được coi đã sửa.
- G: **LOCATION_CHANGED/BACKLOG** nếu xác nhận cùng flow/identity, không tự tạo issue mới.
- H: **CONFIRMED_DAST** trong lab nếu role/fixture/cache đã được xác minh.
- I: **OLD_BUILD_STILL_AFFECTED** nếu đúng bản b90 và policy áp dụng; không suy là regression của main.
- J: **INCONCLUSIVE**, vì không có ca dương chứng minh fixture/event tồn tại.
- K: **OUT_OF_COVERAGE**, không đóng finding.
- L: Có thể **FALSE_POSITIVE_AFTER_VALIDATION** cho giả thuyết “public route sai quyền”; nhưng rule đơn thuần tìm permitAll có thể đã khớp đúng cú pháp, cần xem mục tiêu rule.

**B — Reopen:** Cần identity match, fix c105 đã được xác minh, code c110 thực sự tái tạo lỗi, scan/branch hợp lệ và regression test; issue phải có owner, RCA, ưu tiên và bằng chứng fix lại. Main đã sửa không đồng nghĩa release/1.x đã được backport/deploy.

**C — Vắng mặt:** F do rule thay đổi và K do build thiếu module; cả hai là thiếu coverage, không phải fix. Giữ issue open/pending verification, báo scan health failure hoặc changed scope.

**D — Runtime:** H và I phải được đánh giá theo host, role, object, commit/build và khả năng chia sẻ. Lỗi còn trên b90 là **tồn đọng ở bản cũ**, không tự là regression ở main. Staging/production có trạng thái riêng. J thiếu đối chứng nên không chứng minh fix.

**E — Gate:** Confirmed new/reintroduced vượt ngưỡng thường chặn theo policy; backlog trọng yếu có thể chặn release hoặc cần chấp nhận rủi ro đúng thẩm quyền; rule pack mới cần triage và phân loại nợ đã tồn tại. Scan không đầy đủ phải báo lỗi năng lực kiểm tra, không báo PASS_SECURITY.

**F — Dòng chảy:** **25 + 6 + 2 - 5 - 1 = 27 issue**. Bốn alert không quan sát do scan lỗi không làm giảm backlog. Hai issue mới thấy nhờ rule pack không chứng minh code được tạo trong kỳ.

**G — Mẫu số:** Confirmed = **11/20 = 55%**; false positive = **5/20 = 25%**, inconclusive = 4/20 = 20%. Không dùng 5/60 vì 60 là **source alerts**, còn 5 là canonical issues sau review và 12 issue chưa review.

**H — Ticket:** Cần previousFixedEvidence trước khi gọi reintroduced, new observation có bản scan/commit, affectedDeployments, owner và dueAt, fix/test/verification theo phạm vi. Không lưu token, cookie hay response chứa PII; trường chưa có bằng chứng giữ unknown.

### Tiêu chí đạt bài thực hành

- Không đồng nhất first-observed với lỗi vừa được tạo trong code.
- Không coi một scanner không tìm thấy lỗi là FIXED_VERIFIED nếu mất rule/module/fixture.
- Liên kết Semgrep và CodeQL theo bằng chứng, không đếm trùng hay xóa nguồn.
- Phân biệt lỗi còn ở build cũ với hồi quy trên build mới.
- Có quy trình reopen với previous fix proof và current proof.
- Xác định owner, SLA/priority, phương án kiểm soát bù và gate theo policy.
- Tính đúng dòng chảy issue backlog và tỷ lệ triage trên đúng mẫu số.
- Không thực hiện phép thử gây tác động ngoài scope hoặc lưu dữ liệu nhạy cảm.

## 16. Checklist quản lý lỗi mới, tồn đọng và tái xuất hiện

### Trước khi gọi một lỗi là mới

- [ ] Đã xác nhận scan đủ phạm vi, có tool/ruleset và exit status phù hợp.
- [ ] Đã ghi repo, branch, commit, deployment và môi trường rõ ràng.
- [ ] Baseline được chọn đúng mục tiêu so sánh và có scan health hợp lệ.
- [ ] Đã kiểm tra thay đổi rule, ngôn ngữ, include/exclude và phân tích database.
- [ ] Đã kiểm tra file rename, line shift, fingerprint/identity và observation trùng.
- [ ] Đã phân biệt **FIRST_OBSERVED** với **NEWLY_INTRODUCED**.
- [ ] Đã xác minh thông tin source-to-sink hoặc actor/action/object theo loại SAST/DAST.
- [ ] Nếu chưa đủ bằng chứng, finding vẫn là candidate/needs review, không xác nhận lỗi theo cảm tính.

### Khi điều hành backlog

- [ ] Mỗi issue có owner, trạng thái, priority rationale và hành động tiếp theo.
- [ ] Có due date/SLA theo chính sách và theo dõi quá hạn.
- [ ] False positive có bằng chứng đúng giả thuyết, người review và phạm vi.
- [ ] Accepted risk có người phê duyệt, lý do, biện pháp bù và expiry.
- [ ] Không reset tuổi issue khi scanner đổi fingerprint hoặc rule ID.
- [ ] Không tính một issue nhiều lần vì các scanner hoặc jobs lặp.
- [ ] Backlog ở mỗi release/branch/environment được ghi phù hợp.
- [ ] Những ca BLOCKED/INCONCLUSIVE có owner và kế hoạch gỡ blocker.
- [ ] Mọi suppression/ngoại lệ vẫn có thể được kiểm toán và review lại khi điều kiện thay đổi.

### Trước khi xác nhận bản sửa

- [ ] Có bản sửa ở đúng nhánh/commit và đường triển khai cần bảo vệ.
- [ ] Có đối chứng về lỗi trước sửa bằng fixture hoặc phân tích mã phù hợp.
- [ ] SAST được chạy với rule/scope đầy đủ nếu finding thuộc mã nguồn.
- [ ] DAST hoặc integration test dùng đúng host, role, tenant, object và data fixture.
- [ ] Có ca dương chứng minh chức năng hợp lệ vẫn hoạt động và ca âm chứng minh lỗi bị chặn.
- [ ] Kết quả vắng mặt do scanner lỗi không bị dùng làm bằng chứng sửa.
- [ ] Có test hồi quy và bằng chứng từ bản build/deploy được kiểm tra.
- [ ] Chỉ đặt FIXED_VERIFIED cho **phạm vi** đã được xác minh.

### Khi một finding xuất hiện lại

- [ ] Đã xem issue từng FIXED_VERIFIED hay chỉ NOT_OBSERVED.
- [ ] Có identity/root-cause match đáng tin và lịch sử evidence.
- [ ] Đã phân biệt rollback bản cũ với lỗi tái tạo trong code/config mới.
- [ ] Đã phân biệt code regression với rule update, scope expansion hoặc path rename.
- [ ] Có bước REOPEN_PENDING_REVIEW trước khi khẳng định confirmed recurrence.
- [ ] Khi xác nhận, đã đánh giá lại scope, impact, owner, SLA và release gate.
- [ ] Có root-cause analysis và thay đổi test/pipeline ngăn lỗi tái diễn.
- [ ] Backport và production deployment chưa sửa vẫn được theo dõi độc lập.

### Với công cụ, CI/CD và số liệu

- [ ] Semgrep/CodeQL được dùng để phân tích mã và giữ rule/location/flow nếu nguồn cung cấp.
- [ ] ZAP được dùng trong phạm vi được phép với principal/fixture chính xác.
- [ ] Không tự coi SARIF level, ZAP risk hoặc số alerts là severity/priority đã xác minh.
- [ ] Raw artifacts được che token/cookie/PII, có kiểm soát quyền và retention.
- [ ] Scan health gate được tách khỏi security policy gate.
- [ ] Dashboard tách số source alerts, observations, canonical issues và remediation tasks.
- [ ] Có ghi chú khi scanner/ruleset/scope thay đổi để giải thích biến động số liệu.
- [ ] Các chỉ số FP/confirmed/reopen dùng **mẫu số đúng** và thời gian quan sát nhất quán.
- [ ] Không bao giờ báo “0 alerts = an toàn” khi scan thiếu quyền, lỗi hoặc thiếu coverage.

## 17. Những nguyên tắc thực hành cần ghi nhớ

**Thứ nhất, xem finding là đối tượng có lịch sử, không phải một dòng tạm thời trong file scan.** Kết quả Semgrep, CodeQL hay ZAP chỉ là một lần quan sát. Hệ thống quản trị phải bảo toàn nguồn, identity, bối cảnh và quyết định qua các lần scan.

**Thứ hai, định nghĩa “mới” tương đối với baseline.** Khi rule pack, code coverage hoặc quyền DAST thay đổi, finding mới được nhìn thấy có thể là lỗi cũ được phát hiện muộn. Không đổ lỗi cho PR nếu không có bằng chứng PR đã tạo ra vấn đề.

**Thứ ba, đừng để backlog trở thành nơi cất cảnh báo vô thời hạn.** Mọi issue cần owner, priority dựa trên tác động, hạn xử lý, bằng chứng xác minh và kế hoạch sửa; issue được chấp nhận rủi ro phải có thời hạn và người chịu trách nhiệm.

**Thứ tư, chỉ đóng khi đủ điều kiện.** Một rule bị tắt, module không build được, test mất phiên hoặc endpoint trả 404 vì sai host không chứng minh lỗi đã biến mất. FIXED_VERIFIED phải gắn với bản sửa, phạm vi và test hợp lệ.

**Thứ năm, hồi quy cần một bằng chứng mạnh hơn sự giống nhau của tên alert.** Một lỗi từng sửa có thể bị đưa lại vào code, xuất hiện do rollback hoặc lộ vì cấu hình gateway thay đổi. Cần phân biệt nguyên nhân để sửa tận gốc và bổ sung phòng ngừa.

**Thứ sáu, đo hiệu quả bằng chất lượng xử lý và độ bao phủ, không chỉ bằng số alert.** Số finding giảm do pipeline bị hỏng là tín hiệu xấu, không phải thành tích. Số finding tăng sau khi scan thêm ngôn ngữ có thể chứng minh hệ thống nhìn thấy nợ bảo mật tốt hơn.

## Tổng kết

**Quản lý lỗi mới, lỗi tồn đọng và lỗi tái xuất hiện** đòi hỏi kết hợp ba lớp: **bằng chứng kỹ thuật của từng lần quan sát**, **lịch sử issue qua baseline/nhánh/deployment**, và **quyết định ưu tiên theo tác động cùng trách nhiệm xử lý**. Một finding mới thấy chưa chắc vừa được tạo; một finding còn thấy nhiều lần chưa chắc là nhiều lỗi; một finding biến mất khỏi báo cáo chưa chắc đã được sửa; và một alert quay lại sau khi từng đóng chưa chắc là regression nếu phạm vi, rule hoặc bản triển khai khác nhau.

Trong **DEVSECOPS_SAST_DAST**, Semgrep và CodeQL hỗ trợ nhận diện điểm nghi vấn trong mã, còn OWASP ZAP và integration test giúp đánh giá ứng dụng chạy với tài khoản/dữ liệu giả được cấp phép. Hãy giữ nguyên provenance của các nguồn, dùng identity/baseline có kiểm chứng, phân biệt **new, backlog, reopened, false positive, blocked và inconclusive**, xác minh bản sửa trước khi đóng và đặt release gate theo policy. Khi kết nối quy trình này với CI/CD, dashboard và regression tests, nhóm DevSecOps có thể giảm nợ bảo mật thực sự, ưu tiên vấn đề có tác động và ngăn lỗi đã sửa xuất hiện trở lại — thay vì chỉ làm giảm số lượng cảnh báo trong báo cáo.
