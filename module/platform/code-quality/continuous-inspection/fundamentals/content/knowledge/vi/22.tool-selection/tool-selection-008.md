# Kiểm tra khả năng nhập báo cáo, quản lý ngoại lệ và xuất dữ liệu

Khi lựa chọn công cụ continuous inspection, nhóm thường chú ý trước tiên đến số lượng rule, khả năng phát hiện lỗi và dashboard. Tuy nhiên, một công cụ chỉ thực sự phù hợp khi có thể tham gia vào quy trình hiện tại: nhập được báo cáo từ build và test, quản lý ngoại lệ có kiểm soát, đồng thời xuất dữ liệu đủ đầy để CI, code review, dashboard và hệ thống quản lý công việc sử dụng.

Ba năng lực này cần được đánh giá cùng nhau. Khả năng nhập báo cáo quyết định công cụ có thể tiếp nhận bằng chứng từ scanner và test framework đang dùng hay không. Quản lý ngoại lệ quyết định cách xử lý finding chưa thể sửa, false positive hoặc rủi ro được chấp nhận. Khả năng xuất dữ liệu quyết định tổ chức có thể truy nguyên, tích hợp và chuyển đổi công cụ trong tương lai hay không.

Không nên chỉ dựa vào danh sách định dạng được quảng cáo. Cần kiểm tra bằng một proof of concept (PoC) trên report thật, finding có nhiều trạng thái, dữ liệu nhiều module và tình huống lỗi. Một công cụ có thể nhận file SARIF nhưng bỏ qua fingerprint; có thể cho phép suppress finding nhưng không lưu người phê duyệt; hoặc có API export nhưng thiếu phân trang, lịch sử và metadata commit. Những giới hạn này chỉ xuất hiện khi kiểm tra luồng end-to-end.

## 1. Ba năng lực cần đánh giá

| Năng lực | Câu hỏi chính | Kết quả mong muốn |
|---|---|---|
| Nhập báo cáo (report import) | Công cụ đọc được định dạng và ngữ nghĩa của báo cáo hiện có không? | Finding, vị trí, severity, metric và metadata được nhập đúng, không mất thông tin quan trọng |
| Quản lý ngoại lệ (exception management) | Công cụ có kiểm soát việc chấp nhận rủi ro hoặc bỏ qua finding không? | Ngoại lệ có lý do, phạm vi, owner, phê duyệt, thời hạn và lịch sử audit |
| Xuất dữ liệu (data export) | Có thể lấy dữ liệu ra để tích hợp, phân tích hoặc di chuyển không? | Dữ liệu đầy đủ, có schema ổn định, provenance, API hoặc định dạng chuẩn và hỗ trợ incremental export |

Ba năng lực không độc lập hoàn toàn. Ví dụ, finding được nhập từ SARIF cần giữ rule ID và fingerprint để quản lý trạng thái; exception áp dụng lên finding cần được đưa vào export; dữ liệu export cần cho biết finding nào đến từ scanner nào và report nào. Khi đánh giá, hãy kiểm tra cả đường đi dữ liệu từ lúc tạo đến lúc xuất.

## 2. Xác định nguồn báo cáo mà tổ chức đang có

Trước khi so sánh sản phẩm, lập danh sách nguồn dữ liệu hiện tại và mục đích sử dụng. Điều này giúp tránh chọn một công cụ chỉ tương thích với một scanner nhưng bỏ qua các nguồn quan trọng khác.

| Nguồn | Dữ liệu thường có | Định dạng hoặc giao diện thường gặp |
|---|---|---|
| Static analysis | Rule, finding, severity, location, fingerprint | SARIF, JSON/XML riêng của scanner, API |
| Lint/style tools | Rule violation, file, line, message | SARIF, Checkstyle XML, JSON hoặc text |
| Unit/integration test | Test case, pass/fail, duration, failure | JUnit XML, TestNG XML hoặc format riêng |
| Coverage | Line, branch, function, package/module counters | JaCoCo XML, LCOV, Cobertura XML |
| Dependency/security scan | Package, version, advisory, severity, reachability | SARIF, CycloneDX, SPDX, JSON riêng hoặc API |
| Build/CI | Commit, branch, job, artifact, status, duration | CI API, webhook, artifact metadata |
| Issue/work tracking | Owner, trạng thái, priority, due date, resolution | REST/GraphQL API, webhook, CSV |

Không phải mọi báo cáo đều cần được nhập vào cùng một nền tảng. Có thể để test execution ở CI provider, coverage ở code quality platform và SBOM ở security platform. Điều quan trọng là xác định hệ thống nào là nguồn dữ liệu chuẩn cho từng loại và cách liên kết các kết quả bằng repository, commit, branch, artifact digest hoặc inspection run ID.

### Tạo bản đồ dữ liệu trước khi đánh giá

Với mỗi nguồn, ghi nhận:

- Công cụ tạo báo cáo và phiên bản.
- Định dạng, schema version và vị trí artifact.
- Tần suất tạo báo cáo và kích thước điển hình/lớn nhất.
- Metadata định danh repository, commit, branch, module và run.
- Ai cần đọc hoặc xử lý dữ liệu.
- Dữ liệu nào phải lưu lâu dài và thời gian lưu.
- Hệ thống nào sẽ nhận dữ liệu sau khi nhập hoặc export.

Bản đồ này giúp xác định các trường bắt buộc của PoC. Ví dụ, nếu PR annotation là yêu cầu quan trọng, việc nhập được SARIF mà không ánh xạ đúng source URI và commit vẫn là chưa đạt.

## 3. Đánh giá khả năng nhập báo cáo

### Kiểm tra định dạng và schema

Đừng chỉ hỏi nhà cung cấp “có hỗ trợ SARIF không?”. Hãy kiểm tra chính xác phiên bản và phần dữ liệu được hỗ trợ:

- SARIF 2.1.0 hay phiên bản khác?
- Có đọc `tool.driver`, rule metadata, result, message, level và location không?
- Có giữ `partialFingerprints`, `baselineState`, `relatedLocations` và `codeFlows` không?
- Có hỗ trợ `fixes`, `suppressions` hoặc custom properties không?
- Có nhận nhiều `runs` hoặc nhiều file từ các scanner khác nhau không?
- Có hỗ trợ JaCoCo XML, LCOV, Cobertura, JUnit XML hoặc format hiện có của tổ chức không?
- Có giới hạn kích thước file, số result, số run hoặc thời gian xử lý không?

Một số consumer chỉ nhập một tập con của SARIF. Điều đó có thể vẫn phù hợp nếu phần bị bỏ qua không ảnh hưởng yêu cầu; nhưng phải biết rõ trường nào bị mất và tác động của nó. Ví dụ, nếu fingerprint bị bỏ, finding có thể bị tạo mới hoặc nhân đôi sau mỗi lần phân tích.

### Kiểm tra ngữ nghĩa, không chỉ khả năng parse

Một report có thể được parse thành công nhưng dữ liệu được hiểu sai. PoC nên xác minh:

- Rule ID và tên tool có được giữ nguyên không?
- Severity được ánh xạ như thế nào? Có giữ được mức gốc không?
- Source path và line region có trỏ đúng file/commit không?
- Finding có được phân loại new/unchanged/updated/absent theo baseline không?
- Fingerprint có giúp nhận diện cùng một finding qua nhiều lần chạy không?
- Finding từ nhiều scanner có bị gộp nhầm hoặc đếm trùng không?
- Report rỗng, thiếu trường hoặc scanner error được biểu diễn ra sao?
- Có phân biệt “không có finding” với “không nhập được report” không?

Nếu report bị thiếu hoặc import thất bại, trạng thái phải thể hiện `Error`, `Unknown` hoặc `Not evaluated` theo policy. Không được diễn giải một report không được đọc thành kết quả sạch.

### Mapping và chuẩn hóa dữ liệu

Các scanner có thể dùng hệ severity, rule ID và trạng thái khác nhau. Công cụ cần có cơ chế mapping có thể cấu hình và truy nguyên:

| Dữ liệu nguồn | Câu hỏi khi mapping |
|---|---|
| Rule ID | Có giữ ID gốc không? Nếu đổi, có bảng ánh xạ không? |
| Severity | Ánh xạ sang thang nội bộ thế nào và có lưu giá trị gốc không? |
| Location | Path tương đối được tính từ repository root hay module root? |
| Fingerprint | Có giữ fingerprint của scanner hay tạo fingerprint mới? |
| Baseline | Dùng commit, branch, date hay snapshot nào để xác định issue mới? |
| Status | Finding fixed/accepted/false positive được đồng bộ theo quy tắc nào? |
| Ownership | Có thể ánh xạ module/path sang team hoặc code owner không? |

Không nên chuẩn hóa đến mức làm mất dữ liệu gốc. Giữ cả giá trị nguồn và giá trị đã mapping giúp điều tra khi policy thay đổi hoặc di chuyển nền tảng.

## 4. Kiểm tra import trong môi trường thực tế

Một PoC import tốt nên dùng report đại diện, không chỉ một file nhỏ do nhà cung cấp chuẩn bị. Tập dữ liệu nên bao gồm:

- Finding có line location và finding chỉ có file location.
- Nhiều rule, severity và tool version.
- Finding trùng giữa hai scanner và finding có fingerprint ổn định.
- Finding mới, finding cũ không đổi, finding đã biến mất và finding được cập nhật.
- Source file có khoảng trắng hoặc ký tự Unicode trong đường dẫn nếu repository có sử dụng.
- Report nhiều module hoặc nhiều `runs`.
- Report lớn gần với kích thước thực tế.
- Report lỗi schema, file rỗng hoặc bị cắt giữa chừng.

Sau import, đối chiếu số lượng và một tập finding mẫu với report gốc. Đừng chỉ so sánh tổng số; cần mở một số finding để xác minh rule, severity, path, line, message, fingerprint và commit.

### Các kết quả import cần ghi nhận

| Kết quả | Ý nghĩa |
|---|---|
| Imported exactly | Các trường cần thiết được nhập và hiển thị đúng |
| Imported with loss | Import thành công nhưng một số trường bị bỏ hoặc mapping không đầy đủ |
| Rejected | File/schema/version không được hỗ trợ hoặc dữ liệu không hợp lệ |
| Partially imported | Một phần report được nhập, phần còn lại bị lỗi hoặc giới hạn |
| Accepted but unmapped | File được nhận nhưng path, commit hoặc finding không liên kết đúng |

Các trạng thái `Imported with loss`, `Partially imported` và `Accepted but unmapped` cần được thể hiện rõ. Không coi chúng tương đương import đầy đủ.

## 5. Quản lý ngoại lệ: phân biệt suppression, false positive và accepted risk

Trong thực tế, không phải finding nào cũng được sửa ngay. Có thể có finding không áp dụng, detector nhận diện sai, thay đổi chưa thể thực hiện hoặc rủi ro được chấp nhận tạm thời. Công cụ cần hỗ trợ các quyết định này mà vẫn giữ lịch sử và trách nhiệm.

Các khái niệm nên được phân biệt:

| Quyết định | Ý nghĩa | Bằng chứng cần có |
|---|---|---|
| False positive | Finding không phản ánh vi phạm trong ngữ cảnh cụ thể | Giải thích rule không áp dụng, code path hoặc điều kiện liên quan |
| Accepted risk | Vấn đề có thật nhưng tổ chức quyết định chấp nhận rủi ro | Risk rationale, impact, mitigation và người phê duyệt |
| Won't fix | Quyết định không sửa do trade-off hoặc phạm vi đã review | Lý do, owner và đánh giá tác động |
| Suppression | Cơ chế kỹ thuật bỏ qua finding theo phạm vi cụ thể | Rule/finding identity, scope, rationale và thời hạn nếu cần |
| Deferred / backlog | Vấn đề được xác nhận nhưng sửa sau | Owner, priority, target date hoặc điều kiện xem lại |
| Fixed | Đã sửa và được phân tích lại xác nhận | Commit, inspection run mới và kết quả không còn finding |

`False positive` không có nghĩa là “khó sửa” hoặc “không có thời gian”. Nếu vấn đề có thật nhưng chưa xử lý, dùng deferred hoặc accepted risk theo quy trình. Suppression là cách thực thi bỏ qua trong công cụ; nó không tự chứng minh quyết định đó được phê duyệt.

## 6. Vòng đời exception cần có kiểm soát

Một quy trình exception có thể gồm:

1. **Yêu cầu:** người phát hiện tạo yêu cầu cho một finding cụ thể hoặc một phạm vi rule hẹp.
2. **Phân loại:** chọn false positive, accepted risk, won't fix hoặc defer; không dùng một nhãn chung cho mọi trường hợp.
3. **Giải trình:** cung cấp rationale, bằng chứng, tác động và biện pháp giảm thiểu.
4. **Phê duyệt:** đúng người có thẩm quyền review theo severity, domain và mức rủi ro.
5. **Áp dụng:** suppression/exception được gắn vào finding hoặc phạm vi được phép.
6. **Theo dõi:** exception có trạng thái, ngày hết hạn hoặc ngày xem lại.
7. **Gia hạn hoặc đóng:** đánh giá lại bằng chứng; khi sửa xong, chạy lại scanner để xác nhận fixed.

```mermaid
flowchart TD
    A[Finding được xác nhận] --> B[Yêu cầu xử lý ngoại lệ]
    B --> C[Phân loại và cung cấp bằng chứng]
    C --> D[Review bởi owner có thẩm quyền]
    D --> E{Quyết định}
    E -- Từ chối --> F[Giữ finding mở và xử lý theo policy]
    E -- Chấp thuận --> G[Ghi exception/suppression có phạm vi]
    G --> H[Theo dõi expiry và risk]
    H --> I{Đến hạn hoặc có thay đổi?}
    I -- Chưa --> H
    I -- Có --> J[Review lại / sửa finding]
    J --> K[Phân tích lại và đóng exception khi phù hợp]
```

Không phải mọi exception đều cần một workflow phức tạp. Tuy nhiên, với finding nghiêm trọng hoặc liên quan bảo mật, cần có phê duyệt và audit trail rõ. Công cụ nên cho phép policy khác nhau theo loại finding và mức rủi ro.

## 7. Những trường dữ liệu exception nên có

Một bản ghi exception hữu ích nên có tối thiểu:

- Exception ID duy nhất.
- Finding ID hoặc rule ID cùng scope cụ thể.
- Repository, project, branch/module hoặc file path được áp dụng.
- Commit hoặc baseline liên quan khi cần.
- Loại quyết định: false positive, accepted risk, won't fix, deferred hoặc suppression.
- Lý do và bằng chứng.
- Risk owner, người yêu cầu, người phê duyệt.
- Biện pháp giảm thiểu và công việc tiếp theo.
- Ngày tạo, ngày phê duyệt, ngày hết hạn/ngày xem lại.
- Trạng thái: pending, approved, rejected, expired, revoked hoặc closed.
- Lịch sử thay đổi và audit event.

Ví dụ cấu trúc khái niệm:

```yaml
exception:
  id: EX-1042
  finding_key: "PAYMENT-API:JAVA-ERR-004:PaymentReader.java:84"
  decision: accepted_risk
  scope:
    repository: payment-api
    branch: main
    rule_id: JAVA-ERR-004
  rationale: "Provider legacy chưa hỗ trợ timeout mới; thay đổi sẽ triển khai trong đợt nâng cấp kế tiếp."
  mitigation: "Giám sát lỗi provider và giới hạn retry ở gateway."
  requested_by: payment-team
  approved_by: service-risk-owner
  created_at: "2026-12-01"
  review_by: "2027-01-15"
  status: approved
```

Đây là ví dụ dữ liệu, không phải schema chuẩn. Không ghi secret hoặc dữ liệu khách hàng vào rationale. Tên người phê duyệt cần ánh xạ tới danh tính thật trong hệ thống xác thực/audit, không chỉ là chuỗi tự nhập.

## 8. Đánh giá mức độ chi tiết và phạm vi exception

Một công cụ tốt cho phép giới hạn ngoại lệ nhỏ nhất có thể. Các lựa chọn thường gặp:

- Một finding cụ thể.
- Một rule tại một file hoặc một module.
- Một phạm vi path có pattern rõ ràng.
- Một project hoặc repository.
- Một profile/rule set ở phạm vi tổ chức.

Ngoại lệ càng rộng, rủi ro che finding mới càng cao. Ví dụ, tắt một rule trên toàn repository chỉ vì một finding false positive ở một generated file sẽ làm mất khả năng phát hiện những vi phạm khác. Ưu tiên exception theo finding hoặc file cụ thể; chỉ mở rộng phạm vi khi có bằng chứng và phê duyệt tương ứng.

Kiểm tra công cụ có hỗ trợ:

- Giới hạn exception theo branch, project, module, file hoặc finding.
- Áp dụng exception cho finding hiện tại mà không tự động miễn trừ finding mới cùng rule.
- Đặt ngày hết hạn hoặc nhắc review.
- Xem danh sách exception sắp hết hạn và đã quá hạn.
- Thu hồi exception và khôi phục finding vào Quality Gate.
- Ngăn user không đủ quyền tự phê duyệt exception của chính mình khi chính sách yêu cầu separation of duties.

## 9. Audit trail và phân quyền

Exception làm thay đổi cách hệ thống đánh giá finding, nên mọi thay đổi phải truy nguyên được. Công cụ cần lưu:

- Ai tạo yêu cầu và thời điểm nào.
- Ai phê duyệt/từ chối và dựa trên lý do nào.
- Giá trị trước/sau khi chỉnh scope, severity hoặc expiry.
- Exception đã được áp dụng vào finding/branch nào.
- Khi nào exception hết hạn, được gia hạn, thu hồi hoặc đóng.
- Các lần export/import có mang theo trạng thái exception hay không.

Phân quyền nên tách các vai trò như requester, reviewer/approver, administrator và auditor khi quy mô tổ chức yêu cầu. Administrator có thể quản lý cấu hình nhưng không nhất thiết có quyền phê duyệt mọi rủi ro nghiệp vụ. Với finding bảo mật nghiêm trọng, người có trách nhiệm chấp nhận rủi ro nên thuộc security hoặc service ownership phù hợp.

Kiểm tra xem audit log có thể export, có chống sửa/xóa trái phép theo khả năng nền tảng và có thời hạn lưu phù hợp yêu cầu tổ chức không. Một trạng thái `approved` không có danh tính, thời gian và lịch sử không đủ để audit.

## 10. Khả năng xuất dữ liệu: không bị khóa trong dashboard

Xuất dữ liệu giúp tổ chức xây dashboard riêng, phân tích xu hướng, gửi dữ liệu sang issue tracker, lưu hồ sơ audit hoặc chuyển đổi nền tảng. Cần kiểm tra nhiều đường xuất:

- Export file thủ công theo project, branch, time range hoặc filter.
- API để lấy findings, rules, metrics, exceptions và analysis runs.
- Webhook hoặc event stream khi finding/exception thay đổi.
- Scheduled export hoặc incremental sync.
- Bulk export để di chuyển toàn bộ dữ liệu.
- Export raw data và export đã chuẩn hóa.

Một tính năng CSV đơn giản có thể hữu ích cho người dùng, nhưng không đủ cho tích hợp máy nếu thiếu ID ổn định, schema version, phân trang và metadata. Ngược lại, API tốt cần có tài liệu, giới hạn sử dụng và cơ chế xác thực phù hợp.

### Những trường cần có trong export finding

- Finding ID hoặc fingerprint ổn định.
- Rule ID, rule name, tool/analyzer và version.
- Severity gốc và severity đã mapping nếu có.
- Message, file path, line/region và module.
- Repository, branch, commit SHA và inspection run ID.
- Baseline state và issue lifecycle state.
- Owner, status, resolution và timestamps.
- Exception/suppression liên quan và thời hạn.
- Link đến report gốc và remediation guidance.

### Những trường cần có trong export metric

- Metric key/name, value và unit.
- Scope: project, module, branch hoặc new code.
- Commit/baseline và analysis run.
- Thời điểm đo.
- Scanner/profile/gate version.
- Định nghĩa hoặc metadata cần thiết để diễn giải mẫu số.

Không xuất một con số `coverage=82` mà thiếu thông tin đó là 82% line hay branch, trên mã mới hay toàn dự án, ở commit nào và report nào.

## 11. Đánh giá API và khả năng đồng bộ dữ liệu

Khi kiểm tra API, cần xem cả hợp đồng kỹ thuật và khả năng vận hành:

| Tiêu chí | Câu hỏi cần kiểm tra |
|---|---|
| Authentication | API key, OAuth, service account hay token? Có quyền tối thiểu không? |
| Authorization | Có scope theo project, repository, finding hoặc admin action không? |
| Pagination | Có cursor/page token, total count và giới hạn page size không? |
| Filtering | Lọc theo project, branch, status, severity, rule, time range được không? |
| Sorting | Có sort ổn định để đồng bộ tăng dần không? |
| Incremental sync | Có `updatedSince`, cursor hoặc event ID không? |
| Rate limit | Có quota, response khi vượt ngưỡng và retry guidance không? |
| Consistency | API có eventual consistency sau import hoặc analysis không? |
| Idempotency | Có thể retry export/import mà không tạo bản ghi trùng không? |
| Error handling | Error code, request ID và thông tin chẩn đoán có rõ không? |
| Versioning | API có version, deprecation policy và thời gian chuyển đổi không? |
| Audit | API có cho truy vấn exception và audit event không? |

Với dữ liệu lớn, ưu tiên pagination bằng cursor hoặc cơ chế export job bất đồng bộ. API trả về toàn bộ findings trong một request có thể timeout hoặc vượt giới hạn bộ nhớ khi repository lớn.

### Đồng bộ tăng dần cần có cơ chế chống mất dữ liệu

Một tích hợp `updatedSince` đơn giản có thể bỏ sót bản ghi nếu timestamp trùng nhau, độ trễ đồng bộ hoặc job bị gián đoạn. Thiết kế đồng bộ cần:

1. Lưu cursor hoặc watermark cuối cùng đã xử lý thành công.
2. Dùng khoảng overlap nhỏ hoặc cursor bất biến để xử lý timestamp trùng.
3. Upsert theo ID ổn định thay vì tạo mới mỗi lần.
4. Xác nhận số lượng/trạng thái sau mỗi batch.
5. Chỉ tiến watermark sau khi ghi dữ liệu đích thành công.
6. Có cơ chế retry và dead-letter/error log cho bản ghi lỗi.
7. Chạy reconciliation định kỳ để phát hiện lệch giữa nguồn và đích.

Không nên chỉ dựa vào webhook vì sự kiện có thể bị gửi trùng, đến sai thứ tự hoặc mất trong thời gian hệ thống đích gián đoạn. Webhook tốt nhất nên kết hợp API để lấy lại trạng thái chuẩn.

## 12. Kiểm tra tính di động và khả năng chuyển đổi công cụ

Một nền tảng có thể có API phong phú nhưng export chỉ chứa một phần dữ liệu hoặc dùng ID nội bộ không thể ánh xạ. Điều đó tạo rủi ro lock-in khi tổ chức đổi scanner hoặc chuyển sang hệ thống khác.

Kiểm tra:

- Có thể export toàn bộ findings hiện tại và lịch sử không?
- Có giữ rule ID, fingerprint, trạng thái, comments và exception không?
- Có xuất metric theo từng lần phân tích hay chỉ giá trị mới nhất?
- Có lấy được baseline, profile, gate và cấu hình không?
- Có schema tài liệu hóa và version không?
- Có thể import lại dữ liệu vào hệ thống khác hoặc giữ raw artifact độc lập không?
- Có giới hạn export theo gói dịch vụ hoặc thời gian lưu không?
- Có thể truy xuất audit log sau khi tài khoản hoặc subscription kết thúc không?

Không nhất thiết phải chuyển toàn bộ workflow sang một nền tảng khác. Nhưng tổ chức nên giữ được report gốc và metadata quan trọng ở nơi có thể truy cập, để lịch sử finding và quyết định exception không biến mất khi thay nhà cung cấp.

## 13. Bảo mật dữ liệu khi nhập và xuất

Report và API có thể chứa source path, code snippet, tên module, finding bảo mật, package nội bộ, exception rationale và thông tin người phê duyệt. Cần đánh giá:

- Dữ liệu được lưu ở đâu và vùng lưu trữ nào?
- Mã nguồn/report có được gửi ra ngoài tổ chức không?
- Ai có quyền xem finding bảo mật và exception?
- API token có thể giới hạn theo project và quyền read-only không?
- Dữ liệu được mã hóa khi truyền và khi lưu không?
- Có audit log cho truy cập, export và thay đổi exception không?
- Có retention/deletion policy phù hợp không?
- Có thể loại bỏ secret hoặc dữ liệu nhạy cảm khỏi report trước upload không?
- Có kiểm soát export hàng loạt để giảm rủi ro rò rỉ không?

Tách quyền đọc finding khỏi quyền sửa policy hoặc phê duyệt exception. Tài khoản tích hợp nên dùng service identity riêng, cấp quyền tối thiểu và lưu secret trong secret manager của CI.

## 14. Xây dựng PoC có tiêu chí đạt rõ ràng

Một PoC nên kiểm tra luồng công việc thực tế, không chỉ trình diễn dashboard. Chọn một repository đại diện có nhiều ngôn ngữ/module hoặc ít nhất có đủ các loại báo cáo cần tích hợp.

### Bộ tình huống kiểm thử import

1. Nhập SARIF hợp lệ với nhiều rule, severity và location.
2. Nhập report có fingerprint và baseline state.
3. Nhập report có nhiều `runs` hoặc nhiều scanner.
4. Nhập JaCoCo XML hoặc LCOV và đối chiếu coverage với nguồn.
5. Nhập JUnit XML và kiểm tra test failure/duration.
6. Nhập report sai schema, file rỗng và report lớn.
7. Chạy hai lần trên cùng commit để kiểm tra duplicate handling.
8. Chạy trên commit mới để kiểm tra new/unchanged/absent state.

### Bộ tình huống kiểm thử exception

1. Request false positive có rationale và bằng chứng.
2. Request accepted risk cần approver.
3. Từ chối exception và xác nhận finding vẫn mở.
4. Exception theo finding cụ thể, không miễn trừ cả rule.
5. Exception hết hạn và finding quay lại Quality Gate.
6. Thu hồi exception đã được phê duyệt.
7. User không có quyền thử phê duyệt hoặc sửa exception.
8. Export audit history và xác minh danh tính/thời điểm.

### Bộ tình huống kiểm thử export

1. Export findings theo project, branch, severity và status.
2. Export toàn bộ findings cùng rule, fingerprint, location và timestamps.
3. Export metrics theo module, new code và commit.
4. Export exceptions, suppressions và audit events.
5. Đồng bộ incremental qua nhiều page và retry.
6. Thay đổi status trong lúc export để kiểm tra consistency.
7. Tải bulk export và kiểm tra tính đầy đủ.
8. Thử API với token read-only và token thiếu quyền.

### Mẫu tiêu chí chấp nhận PoC

| Hạng mục | Điều kiện đạt gợi ý |
|---|---|
| Import SARIF | Rule, finding, path, line và fingerprint được giữ/ánh xạ đúng theo yêu cầu |
| Import coverage/test | Metric và test state khớp report nguồn trong phạm vi kiểm tra |
| Import error handling | Report lỗi hoặc thiếu dữ liệu được đánh dấu rõ, không tạo trạng thái sạch giả |
| Exception workflow | Có scope, rationale, requester, approver, expiry/review và audit trail |
| Exception enforcement | Hết hạn/thu hồi làm finding trở lại policy đúng cách |
| Export findings | Có ID ổn định, rule, location, severity, status, commit và run metadata |
| Export metrics | Có scope, unit, baseline, timestamp và định nghĩa metric |
| API operation | Có auth, pagination, filtering, retry guidance và versioning |
| Portability | Có thể lấy raw reports và dữ liệu lịch sử cần thiết để chuyển đổi |
| Security | Phân quyền, audit, encryption và retention đáp ứng yêu cầu tổ chức |

Đặt trước các điều kiện bắt buộc và điều kiện có thể chấp nhận thiếu. Không thay đổi tiêu chí giữa PoC chỉ để một sản phẩm đạt. Nếu có giới hạn, ghi rõ workaround, chi phí duy trì và rủi ro.

## 15. Ma trận so sánh và chấm điểm công cụ

Có thể dùng ma trận có trọng số để tổ chức thảo luận, nhưng điểm số không thay thế kiểm chứng kỹ thuật. Trọng số nên phản ánh nhu cầu thực tế.

Ví dụ bộ tiêu chí:

| Nhóm | Tiêu chí | Câu hỏi trọng tâm |
|---|---|---|
| Report import | Format coverage | Có hỗ trợ đúng report và schema version hiện tại không? |
| Report import | Semantic fidelity | Có giữ rule, location, fingerprint, severity và baseline state không? |
| Report import | Scale | Có xử lý report lớn, nhiều module và nhiều scanner không? |
| Exception | Scope | Có giới hạn ngoại lệ theo finding/file/module/project không? |
| Exception | Governance | Có requester/approver, expiry, revoke và audit trail không? |
| Export | Completeness | Có export findings, metrics, exceptions, rules và history không? |
| Export | API quality | Có pagination, filtering, incremental sync, rate limits và versioning không? |
| Portability | Data ownership | Có lấy được raw data và lịch sử để chuyển đổi không? |
| Security | Access control | Có RBAC, service identity, audit và retention không? |
| Operations | Reliability | Import/export có ổn định, quan sát được và có retry không? |

Một thang điểm đơn giản:

- `0`: Không hỗ trợ.
- `1`: Có hỗ trợ một phần, cần workaround lớn.
- `2`: Hỗ trợ cơ bản, có giới hạn được chấp nhận.
- `3`: Đáp ứng đầy đủ nhu cầu hiện tại và đã được PoC xác minh.
- `N/A`: Không áp dụng; phải ghi lý do.

Điểm có trọng số có thể tính:

\[
\text{Score} = \frac{\sum_i w_i s_i}{\sum_i w_i}
\]

Trong đó `w_i` là trọng số của tiêu chí và `s_i` là điểm đã chấm. Chỉ tính trên tiêu chí áp dụng, nhưng không loại bỏ một tiêu chí bắt buộc chỉ vì sản phẩm không đáp ứng. Có thể đặt hard gate: ví dụ, không chọn công cụ nếu không thể export exception audit history hoặc không thể import report chính đang sử dụng, bất kể tổng điểm cao.

## 16. Ví dụ đánh giá hai phương án

Giả sử nhóm cân nhắc hai nền tảng:

- **Tool A:** dashboard và rule engine mạnh, import SARIF tốt, nhưng API export exception history chỉ có ở gói cao hơn.
- **Tool B:** import nhiều format và API export rộng, nhưng exception workflow thiếu expiry tự động và cần tích hợp hệ thống ticket để phê duyệt.

Không nên kết luận ngay Tool A hoặc B tốt hơn. Cần xác định yêu cầu bắt buộc:

| Nhu cầu | Tool A | Tool B | Câu hỏi quyết định |
|---|---|---|---|
| Import SARIF và giữ fingerprint | Đạt qua PoC | Đạt qua PoC | Cần thử trên report thực và finding di chuyển dòng |
| Import JaCoCo/LCOV | Đạt | Đạt | Đối chiếu metric và source mapping |
| Exception expiry | Có sẵn | Cần workflow bổ sung | Chi phí vận hành workflow ngoài là bao nhiêu? |
| Audit export | Phụ thuộc gói dịch vụ | API đầy đủ | Tổng chi phí và khả năng truy cập lịch sử? |
| Incremental API sync | Có giới hạn | Đầy đủ | Dữ liệu có thể đồng bộ tin cậy ở quy mô dự kiến không? |
| Portability | Export một phần theo gói | Export raw và normalized | Dữ liệu nào tổ chức cần sở hữu độc lập? |

Nếu audit export là yêu cầu bắt buộc, Tool A chỉ đạt khi gói dịch vụ và hợp đồng đáp ứng được. Nếu nhóm có nền tảng ticket workflow mạnh, Tool B có thể chấp nhận được sau khi tính chi phí tích hợp và owner duy trì. Quyết định cần kèm tổng chi phí, rủi ro và bằng chứng PoC.

## 17. Tích hợp import, exception và export vào CI/CD

Một kiến trúc khái niệm có thể tổ chức như sau:

```mermaid
flowchart TD
    A[CI scanners / tests] --> B[Raw reports: SARIF, JaCoCo, JUnit]
    B --> C[Schema và provenance validation]
    C --> D[Quality platform import]
    D --> E[Finding, metric và Quality Gate]
    E --> F[Developer review]
    F --> G{Cần exception?}
    G -- Không --> H[Sửa và chạy lại analysis]
    G -- Có --> I[Exception workflow]
    I --> J[Approval, scope, expiry và audit]
    J --> E
    E --> K[API / scheduled export]
    K --> L[Data warehouse / issue tracker / dashboard]
    L --> M[Reconciliation và audit]
```

Các nguyên tắc tích hợp:

- Lưu raw report trước hoặc song song với import để có thể truy nguyên.
- Gắn repository, commit, branch, run ID và tool version vào từng lần import.
- Không coi upload/import thành công là Quality Gate đạt; gate phải đánh giá policy riêng.
- Exception workflow không sửa report gốc; nó ghi quyết định bổ sung lên finding.
- Export nên có ID ổn định và cơ chế incremental sync.
- Reconciliation định kỳ so sánh số lượng và trạng thái giữa nguồn, nền tảng và hệ thống đích.
- Khi export lỗi, không tiến cursor/watermark cho đến khi batch được ghi thành công.

## 18. Các rủi ro thường gặp khi lựa chọn công cụ

1. **Chỉ kiểm tra file có upload được:** bỏ qua việc location, severity hoặc fingerprint bị mất.
2. **Chỉ thử report mẫu:** không phát hiện giới hạn với report lớn, multi-module hoặc dữ liệu lỗi.
3. **Exception không có expiry:** rủi ro tạm thời tồn tại vô hạn.
4. **Một người vừa yêu cầu vừa tự phê duyệt:** thiếu separation of duties khi chính sách cần kiểm soát.
5. **Suppression quá rộng:** một ngoại lệ che cả finding mới không liên quan.
6. **Export chỉ có CSV:** thiếu ID, schema, pagination hoặc lịch sử để đồng bộ tự động.
7. **API không có incremental sync:** phải tải toàn bộ dữ liệu và dễ timeout ở quy mô lớn.
8. **Không lưu raw report:** khó xác minh dữ liệu gốc khi mapping sai.
9. **Không giữ exception trong export:** dashboard ngoài hiển thị finding như chưa được xử lý hoặc mất audit context.
10. **Không version hóa schema:** tích hợp bị hỏng âm thầm sau khi nâng nền tảng.
11. **Không kiểm tra quyền API:** token tích hợp có quyền quản trị quá rộng.
12. **Bỏ qua chi phí gói dịch vụ:** API hoặc audit export quan trọng chỉ có ở tier cao hơn.
13. **Không thử đường thoát dữ liệu:** đến khi đổi công cụ mới phát hiện không lấy được lịch sử.

## 19. Checklist lựa chọn công cụ

### Report import

- [ ] Hỗ trợ đúng định dạng và schema version của scanner/test hiện tại.
- [ ] Giữ rule ID, tool version, severity, message, location và fingerprint.
- [ ] Ánh xạ path, commit, branch và baseline chính xác.
- [ ] Nhận diện được report mới/cũ, report lỗi và report thiếu dữ liệu.
- [ ] Xử lý multi-module, nhiều scanner và report lớn.
- [ ] Có log import và trạng thái lỗi có thể điều tra.
- [ ] Có thể giữ raw report hoặc tải lại report nguồn.

### Exception management

- [ ] Phân biệt false positive, accepted risk, won't fix, deferred và suppression.
- [ ] Giới hạn exception theo finding/file/module/project phù hợp.
- [ ] Có requester, approver, rationale, mitigation và expiry/review date.
- [ ] Có revoke, renew, expire và nhắc xem lại.
- [ ] Có phân quyền và audit trail đầy đủ.
- [ ] Exception được liên kết với finding và xuất được cùng dữ liệu lịch sử.

### Data export

- [ ] Có export findings, metrics, exceptions, rules và analysis history cần thiết.
- [ ] Có ID ổn định, schema version và metadata provenance.
- [ ] Có API pagination, filter, sort, incremental sync và rate limit rõ.
- [ ] Có bulk export để backup hoặc migration.
- [ ] Có webhook/event nếu cần, cùng API reconciliation.
- [ ] Có thể lấy raw data và dữ liệu sau normalization.
- [ ] Quyền export, retention và audit phù hợp chính sách bảo mật.

### PoC và vận hành

- [ ] PoC dùng repository và report đại diện.
- [ ] Có tiêu chí pass/fail và hard gates được thống nhất trước.
- [ ] Đã đo thời gian import/export, kích thước dữ liệu và độ ổn định.
- [ ] Đã kiểm tra retry, duplicate, partial failure và reconciliation.
- [ ] Đã xác định chi phí license, API tier và công sức tích hợp.
- [ ] Có owner vận hành và kế hoạch nâng version/schema.
- [ ] Có phương án backup và chuyển đổi dữ liệu khi thay công cụ.

## 20. Nguyên tắc thực hành

- Đánh giá import bằng tính đúng ngữ nghĩa, không chỉ khả năng nhận file.
- Dùng report thực tế, nhiều trạng thái và kích thước đại diện trong PoC.
- Giữ rule ID, fingerprint, location, severity gốc và provenance khi có thể.
- Phân biệt false positive, accepted risk, suppression, won't fix và deferred.
- Mọi exception cần scope, rationale, owner, approval và thời hạn xem lại phù hợp.
- Lưu audit trail và kiểm soát quyền yêu cầu/phê duyệt ngoại lệ.
- Kiểm tra API export cho tính đầy đủ, pagination, filtering, incremental sync và versioning.
- Xuất được finding, metric, exception và lịch sử cần thiết để tránh lock-in.
- Giữ raw reports và metadata để truy nguyên mapping hoặc chuyển đổi nền tảng.
- Đặt hard gate cho các yêu cầu không thể thỏa hiệp, thay vì chỉ dựa vào tổng điểm.
- Tính cả chi phí license, tích hợp, vận hành, lưu trữ và thoát dữ liệu.

Một công cụ continuous inspection phù hợp không chỉ phát hiện nhiều vấn đề mà còn phải trao đổi dữ liệu đáng tin cậy với hệ sinh thái CI/CD, hỗ trợ quyết định ngoại lệ có trách nhiệm và cho phép tổ chức lấy lại dữ liệu của mình. Kiểm chứng ba năng lực này bằng report thật, workflow exception và API export trong một PoC có tiêu chí rõ ràng giúp nhóm lựa chọn dựa trên khả năng vận hành lâu dài, thay vì chỉ dựa trên tính năng trình diễn.
