# Quy định xử lý khi scanner lỗi, timeout hoặc không thể kết nối

## Mục tiêu bài học

Một pipeline có thể hiện màu xanh dù thực tế **không có phép quét bảo mật nào hoàn tất**: runner hết thời gian, rule bị lỗi cú pháp, CodeQL không xây dựng được database, ZAP chỉ nhìn thấy màn hình đăng nhập, hoặc mạng tới staging không hoạt động. Nếu hệ thống diễn giải **“không có cảnh báo”** từ các tình huống này thành **“không có lỗ hổng”**, cổng chất lượng (quality gate) đã đánh đồng **thiếu bằng chứng** với **bằng chứng đạt yêu cầu**.

Ở chiều ngược lại, chặn toàn bộ công việc vì một sự cố dịch vụ quét tạm thời cũng có thể tạo áp lực tắt scanner hoặc cấp ngoại lệ vô hạn. Một chính sách tốt cần phân biệt **kết quả bảo mật**, **tình trạng thực thi**, **độ phủ** và **quyết định phát hành**, có cơ chế retry có giới hạn, phân quyền ngoại lệ và lộ trình khôi phục có thể kiểm toán.

Bài này thuộc chương **Cổng chất lượng** của module **DEVSECOPS_SAST_DAST**. Module hướng tới việc phân biệt SAST với DAST, đọc và xác minh findings, xử lý false positive và đưa Semgrep, CodeQL, OWASP ZAP vào CI/CD. Bài tập trung cụ thể vào câu hỏi: **khi scanner lỗi, quá thời gian hoặc không thể kết nối thì pipeline phải làm gì để vẫn phản ánh đúng rủi ro?**

Sau bài này, bạn có thể:

- Phân biệt **cảnh báo lỗ hổng đã được phát hiện** với **lỗi kỹ thuật scanner** và **kiểm thử không đủ độ phủ**.
- Thiết kế trạng thái **completed / partial / failed / timed-out / unreachable / auth-incomplete / not-scheduled** cùng ý nghĩa rõ ràng.
- Định nghĩa **fail-closed, fail-open có điều kiện, manual review và break-glass** phù hợp PR, release và quét định kỳ.
- Chẩn đoán lỗi Semgrep, CodeQL, ZAP từ tín hiệu runner, network, authentication, build và báo cáo.
- Áp dụng timeout nhiều lớp, retry có giới hạn, backoff và điều kiện dừng khi DAST có thể gây tác động.
- Thiết kế **quality gate** dựa trên tool status, findings, coverage, policy và evidence thay vì chỉ mã thoát lệnh.
- Lập báo cáo scan có revision, tool/ruleset, số operation/file, phạm vi chưa quét, owner và lịch retest.
- Viết runbook, test chính sách lỗi và tích hợp cơ chế kiểm soát vào CI/CD.

## 1. Nguyên tắc nền tảng: không thể “đạt” bằng một phép quét chưa chạy

Một kiểm tra bảo mật có hai câu hỏi độc lập:

1. **Phép quét đã thực hiện đầy đủ phần bắt buộc chưa?** Đây là *execution/completeness status*.
2. **Trong phần được kiểm tra, có vấn đề nào không đạt chính sách không?** Đây là *security/policy assessment*.

Nếu câu hỏi thứ nhất chưa được trả lời là **có**, câu hỏi thứ hai **không thể** được đánh dấu đạt chỉ vì danh sách findings rỗng.

| Kịch bản | Trạng thái thực thi | Kết quả bảo mật có thể kết luận |
| --- | --- | --- |
| Quét đủ, không có cảnh báo theo bộ rule đã chạy | Completed | Không tìm thấy finding **trong phạm vi/rule đã quét** |
| Quét đủ, có cảnh báo đã xác minh | Completed | Cần áp chính sách theo tác động thực |
| Rule parser lỗi, scanner bỏ qua nhiều file | Partial hoặc failed | **Không đủ căn cứ** kết luận các file đó an toàn |
| CodeQL build/extractor lỗi, không tạo được dữ liệu phân tích | Failed/incomplete | Không có phân tích SAST hợp lệ cho phạm vi lỗi |
| ZAP không đăng nhập, chỉ nhận HTTP 401/302 login | Incomplete auth | Không có bằng chứng kiểm thử API đã bảo vệ |
| ZAP hết thời gian khi mới chạy một nửa operation | Timed out/partial | Chỉ có kết quả cho phần đã thực hiện, phần còn lại chưa đánh giá |
| Staging tạm thời không kết nối được | Unreachable | Không có kết luận DAST cho lần thử đó |
| Quét sâu chưa đến lịch, không bắt buộc trên PR này | Not scheduled by policy | Không ghi là đã quét; áp gate theo nghĩa vụ đã định |

**“0 findings” chỉ là một giá trị đếm, không phải trạng thái bảo mật.** Nếu không có file kết quả, không có credential, không có operations hợp lệ hoặc job bị hủy, hệ thống phải nói rõ.

### Ba trục trạng thái riêng biệt

~~~mermaid
flowchart TD
    A["Một lần kiểm tra SAST / DAST"] --> B["Execution: hoàn tất, lỗi, timeout, mất kết nối..."]
    A --> C["Coverage: file/rule/route/role đã thực sự kiểm tra"]
    A --> D["Findings: mới, đã có, xác minh, còn chưa rõ"]
    B --> E["Policy evaluator"]
    C --> E
    D --> E
    E --> F["Gate decision: pass / block / manual-review / not-evaluated"]
~~~

Một lần scan có thể **thành công về mặt thực thi** nhưng không đạt security gate vì có lỗi nghiêm trọng. Ngược lại, một lệnh CLI trả **exit 0** vẫn có thể để lại phần phạm vi chưa đánh giá. Cần kiểm tra cả ba trục, không dựa vào một đèn xanh từ CI.

## 2. Định nghĩa trạng thái kỹ thuật thống nhất

Các công cụ có cách đặt tên status, exit code và alert khác nhau. Tổ chức nên tạo **mô hình trạng thái nội bộ**, nhưng không giả định Semgrep, CodeQL hoặc ZAP hiểu trực tiếp các giá trị bên dưới.

| Trạng thái nội bộ | Định nghĩa | Có thể coi là quét hoàn tất? |
| --- | --- | --- |
| **NOT_SCHEDULED_BY_POLICY** | Phép kiểm tra không nằm trong nghĩa vụ của event hiện tại | Không; có thể hợp lệ cho gate của event này |
| **QUEUED / RUNNING** | Đang chờ hoặc chạy | Chưa |
| **COMPLETED_NO_FINDINGS** | Chạy hết phần bắt buộc, không báo finding | Có, **chỉ trong scope ấy** |
| **COMPLETED_WITH_FINDINGS** | Chạy hết phần bắt buộc, có finding | Có, nhưng security gate cần triage |
| **PARTIAL_RESULTS** | Có bằng chứng từ một phần nhưng thiếu operation/file/rule bắt buộc | Không đủ cho full gate |
| **FAILED_TOOL** | Scanner crash, cấu hình rule lỗi, không tạo kết quả tin cậy | Không |
| **FAILED_BUILD_OR_EXTRACT** | Build/CodeQL database extraction/parse lỗi | Không cho phần ảnh hưởng |
| **TIMED_OUT** | Vượt budget; chưa đủ chứng cứ hoàn tất | Không, trừ khi đã xác nhận đầy đủ phần bắt buộc trước timeout |
| **UNREACHABLE** | DNS/TLS/proxy/network/staging làm không kết nối được | Không |
| **INCOMPLETE_AUTH** | Token/session/role không đúng hoặc login thất bại | Không cho authenticated scope |
| **INCOMPLETE_SCOPE** | Không chạm được file, ngôn ngữ, endpoint, method hoặc role yêu cầu | Không |
| **CANCELLED** | Bị user/orchestrator hủy | Không, nếu chưa có xác minh completeness |
| **STOPPED_FOR_SAFETY** | Dừng vì vượt scope/tải/side effect bất thường | Không; cần đánh giá trước retry |

Có thể phát sinh **nhiều trạng thái đồng thời**, ví dụ ZAP vừa có findings trên public routes, vừa **INCOMPLETE_AUTH** với private routes. Khi ấy cần lưu **observations của phần đã chạy**, cùng **status tổng hợp PARTIAL_RESULTS + reason=INCOMPLETE_AUTH**, không xóa findings cũng không tự coi toàn run complete.

### Trạng thái kết luận khác trạng thái kỹ thuật

- **TRUE_POSITIVE:** một finding vi phạm chính sách và đã được xác minh.
- **FALSE_POSITIVE:** tool báo nhưng điều kiện nguy hiểm không tồn tại trong ngữ cảnh đã kiểm chứng.
- **NEEDS_INFORMATION:** thiếu dữ liệu để xác nhận/bác bỏ finding.
- **RISK_ACCEPTED:** rủi ro thật được chủ có quyền phê duyệt chấp nhận có giới hạn.

Đừng dùng **FALSE_POSITIVE** để dán nhãn cho **scanner không kết nối được**, vì không có finding đã được kiểm tra; đây là sự cố thực thi/độ phủ.

## 3. Phân loại nguyên nhân scanner lỗi

Tìm đúng nguyên nhân trước khi retry; một lỗi credential cần sửa quyền, không phải cứ chạy lại mười lần.

| Nhóm | Tín hiệu | Nguyên nhân có thể | Phản ứng đầu tiên |
| --- | --- | --- | --- |
| Tool/rule config | Unknown option, YAML parse error, rule invalid | Ruleset không phù hợp phiên bản, lỗi cấu hình | Dừng và sửa config; không thử lại y nguyên |
| Build/extraction | Compilation failed, extractor skipped files | Build thiếu dependency, build mode sai | Sửa build/extractor, kiểm tra coverage |
| Runner/resources | OOM, disk full, process killed | Runner thiếu CPU/RAM/disk, dữ liệu quá lớn | Thu log, điều chỉnh budget/scope |
| Timeout | Per-step/job deadline exceeded | Scan quá rộng, target chậm, deadlock | Ghi completeness, xem budget và kỹ thuật phân vùng |
| DNS/network | Name resolution failure, no route, connection refused | DNS, firewall, egress, host xuống | Health/network preflight; không tự mở quyền rộng |
| TLS/proxy | Certificate invalid, proxy auth failed | Trust chain sai, proxy config hoặc chứng chỉ hết hạn | Xác minh cert/proxy, **không tắt TLS validation** |
| Target HTTP | 401, 403, 404, 429, 5xx | Auth sai, sai route, rate limit, ứng dụng lỗi | Phân loại theo context, không suy từ status đơn lẻ |
| Session/role | Redirect login, token hết hạn, role thiếu | DAST auth script/session policy sai | Sửa credential fixture và xác minh principal |
| Scan safety | Request ngoài scope, side effect, quá tải | Redirect/crawler/active policy không đúng | Dừng, báo owner và điều tra an toàn |
| Report ingestion | JSON/SARIF lỗi hoặc artifact thiếu | Scanner chưa flush, bước publish lỗi, schema đổi | Không coi “report trống” là clean; lưu raw log |

### Các tín hiệu không nên suy diễn vội

**HTTP 403** có thể là kiểm soát quyền đúng *đối với một principal cụ thể*, hoặc là dấu hiệu scanner đang dùng nhầm token. **HTTP 404** có thể do route không tồn tại, rewrite khác hoặc resource ẩn theo policy. **HTTP 429** có thể báo hệ thống đang bảo vệ khỏi quá tải; không nên tăng tốc độ quét để “vượt qua” cơ chế ấy. **HTTP 5xx** có thể do lỗi môi trường, chưa tự chứng minh vulnerability.

Mỗi tình huống phải so với **kỳ vọng của test plan**: principal nào, operation nào, kết quả nào được chấp nhận, cần side effect nào được kiểm tra.

## 4. Đọc lỗi của Semgrep đúng cách

Semgrep có thể trả:

- Findings khớp rule trên các file đã phân tích.
- Errors/warnings do rule không hợp lệ, parse source lỗi, unsupported language, file bỏ qua, limits...
- Exit status của tiến trình thay đổi theo cách chạy, options và phiên bản.

**Không hard-code “exit 0 = bảo mật tốt, exit 1 = lỗi scanner”**. Với một số chế độ, công cụ có thể trả mã khác 0 vì **findings vi phạm policy**, trong khi scan thực thi thành công; mã khác 0 cũng có thể là lỗi kỹ thuật. Phải đọc **định dạng report thực** cùng log/chế độ chạy của phiên bản đang pin.

### Ví dụ khung kết quả cần phân biệt

~~~json
{
  "tool": "Semgrep",
  "source_revision": "example-commit-a",
  "profile": "pr-fast-v2",
  "results": [
    {
      "check_id": "demo.javascript.raw-html",
      "path": "src/ui/message.js",
      "start": { "line": 18, "col": 3 },
      "extra": { "message": "Review HTML parsing sink" }
    }
  ],
  "errors": [
    {
      "type": "parse_error",
      "path": "src/api/new-feature.ts",
      "message": "Illustrative parse failure"
    }
  ]
}
~~~

**Đây là bản tổng hợp minh họa**, không phải schema JSON chính thức của Semgrep (đặc biệt trường tool/source_revision/profile được thêm để dễ học). Kết quả có một alert ở message.js **không xóa đi lỗi parse ở new-feature.ts**. Gate cần ghi:

- **Finding có thật theo rule** ở tệp đã scan, cần triage.
- **Coverage gap** ở tệp parse lỗi, chưa thể kết luận.
- Rule/profile version, tệp bắt buộc và công cụ/runner status.

### Quy trình khi Semgrep lỗi

1. Xác nhận **tool version** và profile/ruleset đã được ghim đúng.
2. Tách **rule validation error** khỏi **source parse error** và findings.
3. Xác định file/ngôn ngữ nào bắt buộc nhưng không được phân tích.
4. Nếu rule config lỗi, sửa cấu hình; đừng chạy lại y nguyên để lấp pipeline.
5. Nếu file không được hỗ trợ, cần thay ruleset hoặc bổ sung scanner/test phù hợp; ghi coverage gap.
6. Khi chạy lại, so scope/ruleset và revision để tránh báo “fixed” do rule bị vô hiệu hóa.

## 5. CodeQL: lỗi build/database khác với không có alert

CodeQL cần dữ liệu phân tích được tạo từ source/build theo ngôn ngữ và chế độ được hỗ trợ. Một run có thể hỏng ở:

- Khởi tạo/phát hiện ngôn ngữ.
- Trích xuất source hoặc build mode không phù hợp.
- Phụ thuộc/môi trường build chưa đầy đủ.
- Tạo database không thành công.
- Truy vấn lỗi, quá thời gian, cạn tài nguyên.
- Tạo/xuất SARIF hoặc upload kết quả lên code scanning service lỗi.

### Không có SARIF không có nghĩa “0 findings”

Nếu CodeQL không tạo được database cho Java service, việc pipeline còn một artifact SARIF trống hoặc không có artifact **không chứng minh Java service an toàn**. Cần xác minh:

1. Ngôn ngữ và module bắt buộc có được trích xuất không?
2. Build có thực sự thành công (hoặc build mode được lựa chọn phù hợp)?
3. Query suite đã chạy đủ chưa, có query timeout hay skipped không?
4. Kết quả được ghi ra tệp nào, định dạng đúng không?
5. Upload SARIF có thành công và gắn với **đúng commit** không?

**Lỗi publish riêng** không nhất thiết chứng minh phân tích CodeQL thất bại: có thể engine đã quét hoàn tất nhưng report không lên dashboard. Tuy nhiên, nếu gate yêu cầu **báo cáo lưu trữ thành công để audit**, thiếu artifact vẫn làm điều kiện đó chưa đạt. Cần **tách analysis status khỏi report-delivery status**.

### Ví dụ

~~~text
CodeQL build       : FAILED
CodeQL queries     : NOT_RUN
SARIF generated    : false
Code scanning UI   : no new alerts
Conclusion         : INCOMPLETE_SAST (không phải PASS)
Next action        : sửa build/extractor, chạy lại trên cùng revision
~~~

Ngược lại:

~~~text
CodeQL build       : COMPLETED
CodeQL queries     : COMPLETED
SARIF generated    : true
Upload to UI       : FAILED
Conclusion         : ANALYSIS_COMPLETED / REPORT_PUBLISH_FAILED
Gate               : theo chính sách audit; vẫn cần lưu kết quả an toàn
~~~

Đây là hai kịch bản minh họa, không phải output native của CLI.

## 6. ZAP: không thể kết nối, không xác thực và quét không hết

Với **DAST**, một kết quả “0 alerts” còn phụ thuộc scanner có **tới đúng ứng dụng** và **đúng principal/operation** hay không. Những lỗi thường gặp:

| Tình huống | Bằng chứng | Trạng thái gợi ý |
| --- | --- | --- |
| DNS không phân giải được hostname staging | Resolver/connect errors | UNREACHABLE |
| TCP refused/TLS failure | Connection/certificate error | UNREACHABLE hoặc FAILED_ENV |
| Chỉ nhận trang đăng nhập | 302, 401, 200 login HTML thay JSON được mong đợi | INCOMPLETE_AUTH |
| Token bị revoke/role thiếu | 401/403 trong luồng dự kiến phải đọc được | INCOMPLETE_AUTH |
| API spec import thành công nhưng không gọi được route | Operation inventory không được thực thi | INCOMPLETE_SCOPE |
| ZAP active scan mới chạy một phần rồi timeout | Progress/target coverage thiếu | TIMED_OUT + PARTIAL_RESULTS |
| Các request thử gây tăng 5xx/latency | Safety thresholds bị chạm | STOPPED_FOR_SAFETY |
| ZAP history có cả public và private routes nhưng private bị login redirect | Coverage private không hợp lệ | PARTIAL_RESULTS + INCOMPLETE_AUTH |

### Passive scan, crawler và active scan phải tách rõ

- **Passive scan** phân tích message đã được thu thập, thường không chủ động phát payload tấn công.
- **Spider, AJAX spider, browser/API exploration** có thể gửi HTTP requests, vì thế vẫn cần phạm vi và request budget.
- **Active scan** gửi thêm request để thử phát hiện lỗ hổng; phải được phê duyệt đối với endpoint ghi dữ liệu hoặc có tác động.

Một lần **passive processing completed** không chứng minh toàn bộ API đã được crawled. Một lần **spider completed** không chứng minh role tests hoặc active checks đều đã chạy. Report cần ghi trạng thái từng giai đoạn và các route/roles thực sự được quan sát.

### Preflight tối thiểu trước DAST

1. Xác minh **đúng scheme, host, port, environment, deployment revision**.
2. Kiểm tra health endpoint ít tác động; không dùng response 200 bất kỳ làm bằng chứng app đúng.
3. Đăng nhập với tài khoản test và xác minh principal/role qua endpoint kiểm tra phù hợp.
4. Kiểm tra một operation mẫu thuộc authenticated scope nhận đúng loại response và dữ liệu tổng hợp.
5. Xác nhận API inventory, host allowlist, redirect policy và scan budget.
6. Kiểm tra staging không trong migration/load test và có cách reset fixture.
7. Nếu preflight thất bại, đánh dấu **NOT_STARTED_DUE_TO_PRECHECK** hoặc trạng thái lỗi tương ứng, **không khởi chạy active scan**.

**Không tự tắt TLS certificate validation** hoặc cấp token production để “sửa” lỗi kết nối. Sửa CA/trust chain, proxy, DNS hoặc staging đúng cách.

## 7. Timeout: ba lớp deadline cần phân biệt

Timeout không phải một giá trị duy nhất:

| Lớp | Ví dụ | Ý nghĩa khi hết hạn |
| --- | --- | --- |
| **Network operation** | Connect, DNS, TLS, response read | Một request hoặc một thao tác không hoàn thành |
| **Scanner task** | Semgrep query, CodeQL analysis, ZAP spider/active phase | Một giai đoạn có thể chưa quét đủ scope |
| **CI job/workflow** | Tổng budget runner, container, deploy + scan | Orchestrator có thể cắt ngang mọi bước và cleanup |

### Đặt timeout theo thứ bậc

~~~text
Per-connection budget  <  per-test / per-request budget
Per-test budget        <  scanner phase budget
Scanner phases         <  CI job budget
CI job budget          <  workflow / environment budget
~~~

Các dấu so sánh chỉ minh họa **nguyên tắc phân tầng và dự trữ cho cleanup/report**; trong hệ thống thực, phần nào chạy song song hoặc có retry có thể tạo quan hệ khác. Quan trọng là **job không kết thúc trước khi có cơ hội ghi failure manifest và cleanup** khi môi trường cho phép.

### Một phép tính ngân sách minh họa

Giả sử deep DAST được phê duyệt trong **90 phút**:

| Thành phần | Ngân sách |
| --- | ---: |
| Deploy và kiểm tra health/auth | 10 phút |
| Crawl + thu thập traffic | 20 phút |
| Active checks được phép | 40 phút |
| Thu thập evidence và báo cáo | 10 phút |
| Cleanup và buffer | 10 phút |
| **Tổng** | **90 phút** |

Nếu crawl mất 35 phút, **không tự lấy bớt 15 phút cleanup để chạy active**. Có thể dừng trước, ghi incomplete coverage và thay đổi lịch/ngân sách sau khi đánh giá. Đây là ví dụ **policy design**, không phải thời gian khuyến nghị mặc định của ZAP.

### Khi timeout xảy ra

1. Ghi rõ **giai đoạn**, thời điểm, số file/query/operation đã xử lý.
2. Xác nhận liệu **phần bắt buộc** đã thực sự hoàn tất trước deadline hay chưa.
3. Giữ findings đã quan sát và report partial **có nhãn**.
4. Dừng/phối hợp hủy child processes và request đang chạy; kiểm tra liệu chúng có tiếp tục sau khi CI job kết thúc không.
5. Cleanup fixtures, state/queue theo quyền đã cho; giữ evidence tối thiểu.
6. Không báo PASS cho phần chưa quét; tạo ticket/alert để rerun hoặc phân vùng phù hợp.

## 8. Khi nào retry, khi nào không được retry tự động?

**Retry chỉ phù hợp với lỗi tạm thời và thao tác có thể lặp an toàn**. Không nên tự retry toàn bộ DAST active scan hoặc thao tác có side effect mà không biết request trước đã hoàn tất chưa.

| Tình huống | Retry tự động? | Lý do |
| --- | --- | --- |
| Lỗi mạng chập chờn ở preflight GET health, không có side effect | Có thể, giới hạn | Transient network issue |
| Registry/runner tạm unavailable trước khi scan bắt đầu | Có thể theo policy | Chưa phát request thử hay thay dữ liệu |
| Parse rule Semgrep sai cú pháp | **Không** | Retry y nguyên không sửa cấu hình |
| CodeQL thiếu build dependency cố định | **Không** trước khi sửa | Lỗi xác định, cần điều chỉnh môi trường |
| ZAP không có token/role hợp lệ | **Không** trước khi sửa auth | Lặp lại 401/403 không tăng coverage |
| HTTP 429 từ staging | Dừng/giảm tải, theo owner | Không được tăng tốc để vượt rate limit |
| Scanner đã gửi POST tạo job nhưng mất response | **Không tự retry** | Side effect có thể đã xảy ra |
| Phát hiện redirect ngoài allowlist | **Không** | Vi phạm phạm vi/safety |
| DAST active timeout khi đang chạy nhiều operation | Chỉ sau review/reset | Có thể có tác động dở dang |
| TLS certificate không hợp lệ | **Không** với cùng cấu hình | Phải sửa trust chain; không bỏ kiểm tra |

### Backoff có giới hạn

~~~text
Policy minh họa cho health preflight idempotent:
  max_attempts = 3
  attempt_1 = ngay lập tức
  attempt_2 = sau một khoảng ngắn có jitter
  attempt_3 = sau khoảng dài hơn có jitter
  on_exhausted = UNREACHABLE + alert + gate evaluation
~~~

Số lần và khoảng chờ là **mẫu thiết kế**, không phải mặc định mọi scanner. Dùng exponential backoff + jitter cho lỗi tạm thời nhưng có **deadline chung**, không kéo dài vô hạn. Nếu có server hint như Retry-After, chỉ áp dụng khi phù hợp giới hạn và chính sách.

**Đừng retry “để qua gate”.** Retry có mục tiêu xử lý transient faults, không phải thử ngẫu nhiên cho tới khi tool báo 0 findings.

## 9. Chính sách quality gate theo mức độ bắt buộc

Một gate không nên được lập trình thành:

~~~text
if scanner_error:
    pass
~~~

cũng không nên bị thu hẹp thành:

~~~text
if scanner_error:
    stop_all_business_forever
~~~

Thay vào đó, đặt **mức bắt buộc** cho từng phép kiểm tra theo event, dữ liệu, bề mặt phơi lộ, độ nhạy và thời điểm release.

| Bối cảnh | Chính sách mẫu khi scan bắt buộc lỗi | Hành động |
| --- | --- | --- |
| PR thường, SAST rule critical bắt buộc | **Block hoặc required review** | Sửa tool, chạy lại hoặc áp ngoại lệ có hạn |
| PR low-risk, deep DAST không thuộc scope PR | **Not scheduled by policy** | Không chạy DAST, không báo DAST PASS; vẫn có cron/deep |
| PR thay authz/secret/query builder, SAST incomplete | **Block** | Không chứng minh được check trọng yếu |
| Release chứa dữ liệu nhạy cảm, authenticated DAST mất kết nối | **Block release hoặc manual risk approval có thẩm quyền** | Khôi phục staging và rerun |
| Deep scan hàng đêm bị timeout, release chưa đến | **Alert + remediation ticket** | Không cản mọi PR không liên quan nếu policy cho phép, nhưng không coi deep scan complete |
| Critical hotfix, scanner dịch vụ ngoài đang outage | **Break-glass có điều kiện** | Alternative controls, owner, expiry, retest bắt buộc |
| Scan bị STOPPED_FOR_SAFETY | **Stop và điều tra** | Không cấp phép retry cho tới khi an toàn |

**Fail-closed** có nghĩa thiếu kiểm tra **bắt buộc** thì không tự phát hành/merge. **Fail-open có điều kiện** không được đồng nghĩa bỏ qua vô hạn: phải có quyết định rõ ràng, biện pháp bù trừ, người phê duyệt, hạn và lịch chạy bù. Tùy quy định nội bộ, những thay đổi đặc biệt quan trọng có thể **không cho phép ngoại lệ**.

### Tách security verdict và gate decision

~~~mermaid
flowchart TD
    A["Event PR / release / scheduled"] --> B["Xác định checks bắt buộc theo policy"]
    B --> C["Kiểm tra execution và coverage từng check"]
    C --> D{"Mọi check bắt buộc hoàn tất đủ coverage?"}
    D -->|Không| E["BLOCK / MANUAL_REVIEW theo risk + policy"]
    D -->|Có| F["Đánh giá findings, triage, exceptions"]
    F --> G{"Có confirmed issue vượt ngưỡng?"}
    G -->|Có| H["BLOCK hoặc approved exception"]
    G -->|Không| I["PASS phạm vi event"]
    E --> J["Khôi phục / rerun / alternative controls"]
~~~

Một finding mới **NEEDS_INFORMATION** có thể dẫn đến yêu cầu review, không tự động coi true positive. Nhưng nếu scanner **không thực hiện được**, không thể gán findings=0 và chuyển thẳng tới nhánh PASS.

## 10. Ví dụ policy minh họa dưới dạng YAML nội bộ

~~~yaml
security_gate_policy:
  version: "example-policy-v1"

  events:
    pull_request:
      required:
        - check: "semgrep-fast"
          required_coverage: "affected-modules"
        - check: "security-unit-tests"
          required_coverage: "impacted-contracts"
      optional:
        - "zap-deep"
      on_required_incomplete: "block-or-approved-review"

    release_candidate:
      required:
        - check: "semgrep-fast"
          required_coverage: "release-affected-modules"
        - check: "codeql-full"
          required_coverage: "required-languages"
        - check: "zap-authenticated"
          required_coverage: "approved-critical-operations-and-roles"
      on_required_incomplete: "block"

    scheduled_deep:
      required:
        - check: "codeql-full"
          required_coverage: "required-languages"
        - check: "zap-approved-scope"
          required_coverage: "approved-inventory"
      on_required_incomplete: "alert-and-ticket"

  exceptions:
    enabled: true
    require:
      - "authorized-approver"
      - "documented-risk"
      - "compensating-check"
      - "expiry"
      - "mandatory-retest"
~~~

Đây là **schema policy khái niệm do đội tự triển khai**, không phải file cấu hình được GitHub Actions, Semgrep, CodeQL hay ZAP tự hiểu. Các mục **required_coverage** cũng cần định nghĩa bằng inventory và kiểm tra thực tế, không thể chỉ gắn một chuỗi rồi tin rằng scanner đã đạt.

### Không đánh đồng “skip hợp lệ” với “bỏ quên”

- **NOT_SCHEDULED_BY_POLICY:** sự kiện hiện tại không bắt buộc check ấy, được ghi trong policy có phiên bản.
- **SKIPPED_DUE_TO_CONDITION:** check đáng lẽ được chạy nhưng điều kiện môi trường không đạt; cần ghi incomplete nếu không có alternative control.
- **SKIPPED_BY_UNKNOWN_REASON:** lỗi orchestration hoặc cấu hình, không được coi là PASS.

Ví dụ PR chỉ chạy Semgrep fast theo chiến lược được duyệt thì **CodeQL scheduled** có thể hiện not-scheduled, nhưng khi release policy đòi CodeQL, việc skip nó trở thành **incomplete required check**.

## 11. Workflow GitHub Actions: đảm bảo gate không bị “nuốt lỗi”

Ví dụ một workflow PR có bước scan và bước **đánh giá kết quả riêng**. Các script trong thư mục **ci/security** chỉ là **hợp đồng tích hợp giả định do dự án phải xây dựng**, không phải lệnh có sẵn của GitHub Actions hay scanner.

~~~yaml
name: sast-quality-gate

on:
  pull_request:
  workflow_dispatch:

permissions:
  contents: read

jobs:
  sast-gate:
    runs-on: ubuntu-latest
    timeout-minutes: 25
    steps:
      - uses: actions/checkout@v4

      - name: Preflight and select required profile
        run: ./ci/security/preflight-sast.sh

      - name: Run SAST and write execution manifest
        id: scanner
        continue-on-error: true
        run: ./ci/security/run-sast-with-manifest.sh

      - name: Evaluate technical status, coverage and findings
        if: always()
        run: ./ci/security/evaluate-gate.sh
~~~

### Vì sao phải cẩn thận với continue-on-error?

- **continue-on-error: true** làm workflow có thể đi tiếp khi bước scanner không thành công; sử dụng nó **chỉ để thu thập bằng chứng và chạy gate đánh giá cuối**.
- **evaluate-gate.sh** phải **trả mã lỗi** khi manifest thiếu, scanner bị incomplete, có vấn đề vượt policy hoặc vi phạm điều kiện khác. Nếu script gate luôn trả exit 0, pipeline đã vô hiệu hóa bảo vệ.
- Nếu **preflight thất bại**, gate vẫn được gọi bằng **if: always()** trong trường hợp runner còn sống; nó phải nhận ra rằng scan chưa thực hiện.
- Nếu **toàn job bị timeout/cancel**, không thể bảo đảm các bước always và cleanup vẫn chạy. Job terminal failure cần được branch protection/orchestrator ghi nhận; hệ thống giám sát phải phát hiện **manifest không có**.
- Workflow chỉ có **permissions: contents: read**; nếu hệ thống cần upload SARIF hoặc issue comment, nên cấp quyền ghi **theo job cần thiết**, không nâng quyền toàn pipeline mặc định.

**Cảnh báo:** ví dụ dùng actions/checkout@v4 cho dễ đọc. Pipeline production cần cân nhắc **pin actions, scanner container và dependencies theo SHA/digest đã kiểm tra**, bảo vệ workflow changes và không chạy code PR không tin cậy bằng tài khoản/secrets đặc quyền.

### “always” không phải phép bảo đảm tuyệt đối

Orchestrator có thể bị cắt do timeout, runner crash hoặc hủy thủ công. Vì vậy **sự tồn tại của một status manifest hoàn chỉnh** phải được xác nhận ở tầng gate/branch protection. Nếu output bắt buộc **không xuất hiện**, trạng thái nên là **MISSING_RESULT** hoặc failure/incomplete, không thay bằng file JSON chứa mảng findings rỗng.

## 12. Hợp đồng dữ liệu giữa scanner và quality gate

Tách **adapter scanner** khỏi **policy evaluator**. Adapter chịu trách nhiệm chuyển kết quả native của Semgrep/CodeQL/ZAP thành trạng thái chuẩn hóa, kèm nguồn bằng chứng; evaluator chịu trách nhiệm ra quyết định theo chính sách.

### 12.1. Mẫu manifest

~~~yaml
security_check:
  schema_version: "example-v1"
  run_id: "ci-demo-2026-052"
  tool: "CodeQL"
  tool_version: "pinned-version-example"
  profile: "release-java"
  source_revision: "example-commit-sha"

  execution:
    status: "FAILED_BUILD_OR_EXTRACT"
    phase: "database-create"
    started: true
    completed: false
    exit_code: 42
    retry_count: 0
    error_class: "build-dependency-missing"

  scope:
    expected_languages: ["java"]
    completed_languages: []
    required_modules: ["billing-service"]
    completed_modules: []
    required_queries_complete: false

  findings:
    parsing_complete: false
    count: null
    verified_high_risk_count: null

  artifacts:
    raw_log_ref: "restricted://ci-demo-052/codeql-log"
    sarif_ref: null
    ingestion_status: "not-started"

  policy:
    required_for_event: true
    gate_decision: "BLOCK"
    reason: "Required analysis did not complete"
    owner: "appsec-ci"
    next_action: "Repair build environment and rerun"
~~~

Đây là **schema nội bộ minh họa**, không phải định dạng native của CodeQL. Trường **exit_code: 42** chỉ là giá trị ví dụ để minh họa khả năng lưu mã thoát, **không phải định nghĩa mã lỗi của CodeQL**. Với run không phân tích được, nên đặt **findings.count: null**, không điền 0: con số 0 có thể bị hiểu nhầm là scanner đã quét và không tìm ra alert.

### 12.2. Các trường không nên thiếu

| Field | Vì sao quan trọng |
| --- | --- |
| run ID / event / timestamp | Phân biệt lần quét, bảo đảm trace/audit |
| tool + version + profile | Giải thích khác biệt rule/engine |
| source revision / deployment | Không ghép SAST từ commit A với ZAP bản B |
| expected scope | Định nghĩa phép quét **phải bao phủ gì** |
| completed scope | Xác định phần thực sự đã quét |
| phase + exit/error class | Chọn xử lý lỗi đúng |
| report parsing/delivery | Phân biệt scan thành công với artifact ingestion lỗi |
| findings / triage status | Không gộp “có alert” với “tool hỏng” |
| required-for-event + policy version | Biết kiểm tra có bắt buộc cho gate này không |
| decision + owner + next action | Có người xử lý và có trách nhiệm |

**Manifest là bằng chứng về việc pipeline tự báo cáo**, không tự xác nhận tính trung thực. Nên đối chiếu với **runner outcome, nguồn report gốc, timestamps, file sizes và inventory**. Để tránh dùng kết quả cũ, buộc manifest gắn đúng **run ID/commit/deployment** của lần đang đánh giá.

## 13. Thuật toán ra quyết định quality gate

Một evaluator nên được thiết kế với thứ tự rõ ràng:

1. Xác định **event và policy version**, tạo danh sách required checks.
2. Kiểm tra **mỗi required check có kết quả của đúng run/revision** không.
3. Kiểm tra **execution status** có ở trạng thái hoàn tất đủ điều kiện không.
4. Kiểm tra **scope/coverage bắt buộc**, tình trạng parse/extractor, auth/session và rule completion.
5. Xác nhận report hợp lệ và không có lỗi integrity/ingestion theo yêu cầu.
6. Đánh giá findings theo **verdict, mức rủi ro đã triage, exception còn hiệu lực**.
7. Trả **PASS/BLOCK/MANUAL_REVIEW/NOT_EVALUATED** với reason codes có thể kiểm toán.

### Pseudocode JavaScript minh họa

~~~javascript
const COMPLETE = new Set([
  "COMPLETED_NO_FINDINGS",
  "COMPLETED_WITH_FINDINGS"
]);

function evaluateSecurityGate(policy, observedChecks) {
  for (const required of policy.requiredChecks) {
    const result = observedChecks[required.id];

    if (!result || result.runId !== policy.runId) {
      return { decision: "BLOCK", reason: "MISSING_OR_STALE_RESULT" };
    }
    if (!COMPLETE.has(result.executionStatus)) {
      return { decision: "BLOCK", reason: "REQUIRED_SCAN_INCOMPLETE" };
    }
    if (!result.requiredCoverageMet) {
      return { decision: "BLOCK", reason: "REQUIRED_COVERAGE_MISSING" };
    }
    if (!result.reportValid) {
      return { decision: "BLOCK", reason: "RESULT_INTEGRITY_FAILURE" };
    }
  }

  if (policy.confirmedBlockingIssues.length > 0) {
    return { decision: "BLOCK", reason: "VERIFIED_RISK_OVER_THRESHOLD" };
  }
  if (policy.criticalFindingsNeedingReview.length > 0) {
    return { decision: "MANUAL_REVIEW", reason: "SECURITY_TRIAGE_REQUIRED" };
  }
  return { decision: "PASS", reason: "REQUIRED_CHECKS_SATISFIED" };
}
~~~

Đây là **mô hình rút gọn để giải thích quyết định**, không phải thư viện production. Một triển khai thật cần xác minh **policy authenticity, tool-result schema, expected scope, exception approval, artifact integrity, access control và những trạng thái terminal khác**. Trạng thái MANUAL_REVIEW **không tự cho phép merge** nếu branch protection yêu cầu check PASS; phải có bước phê duyệt theo policy.

### Vì sao không được chỉ đếm alerts?

~~~javascript
// KHÔNG AN TOÀN: missing report cũng có thể được hiểu là không có alert.
const alerts = result?.findings || [];
if (alerts.length === 0) {
  allowRelease();
}
~~~

Nếu result không tồn tại do scanner crash, đoạn này vẫn tạo mảng rỗng và cho phát hành. Cần kiểm tra **result tồn tại, run ID đúng, scan complete, coverage đủ, report valid** trước khi dùng findings.

## 14. Kiểm thử quality gate như kiểm thử phần mềm

Chính sách gate phải được test bằng cách **giả lập kết quả scanner**, không cần cố ý làm hỏng production hoặc chạy active scan nguy hiểm.

### Unit test với các tình huống bắt buộc

~~~javascript
test("missing required scan blocks release", () => {
  const policy = {
    runId: "run-test-001",
    requiredChecks: [{ id: "sast" }],
    confirmedBlockingIssues: [],
    criticalFindingsNeedingReview: []
  };

  expect(evaluateSecurityGate(policy, {})).toEqual({
    decision: "BLOCK",
    reason: "MISSING_OR_STALE_RESULT"
  });
});

test("timeout cannot be mistaken for clean scan", () => {
  const policy = {
    runId: "run-test-001",
    requiredChecks: [{ id: "sast" }],
    confirmedBlockingIssues: [],
    criticalFindingsNeedingReview: []
  };
  const checks = {
    sast: {
      runId: "run-test-001",
      executionStatus: "TIMED_OUT",
      requiredCoverageMet: false,
      reportValid: true
    }
  };

  expect(evaluateSecurityGate(policy, checks).decision).toBe("BLOCK");
});
~~~

Các test là ví dụ Jest; trong hệ thống thật nên có fixtures đại diện nhiều trạng thái và nhánh chính sách. Đặc biệt kiểm tra:

| Test case | Expected decision |
| --- | --- |
| Required scanner không chạy, không có artifact | BLOCK/MANUAL_REVIEW theo policy; tuyệt đối không PASS |
| Required scanner báo TIMED_OUT | Không PASS; bảo lưu partial results |
| CodeQL query không chạy vì DB lỗi | Không PASS |
| Semgrep báo file parse error thuộc scope bắt buộc | Không PASS |
| ZAP chỉ tới login page, thiếu authenticated coverage | Không PASS cho authenticated gate |
| Scanner complete, no findings và coverage đạt | Có thể PASS |
| Scanner complete, có verified blocking issue | BLOCK |
| Scanner complete, finding critical chưa xác minh | MANUAL_REVIEW hoặc BLOCK theo policy |
| Quét sâu không bắt buộc ở PR theo policy đã duyệt | Ghi NOT_SCHEDULED_BY_POLICY; gate dựa vào checks thực sự bắt buộc |
| Report thuộc commit cũ | MISSING_OR_STALE_RESULT; không dùng kết quả cũ |
| Artifact upload lỗi nhưng analysis complete | Quyết định theo yêu cầu audit/report, không tự nói scan thất bại |

### Chaos test có giới hạn

Trong môi trường test, có thể mô phỏng:

- HTTP mock trả 503 hoặc mất kết nối trước khi quét.
- Token test hết hạn hoặc quyền role bị rút.
- Parser nhận kết quả JSON không hợp lệ.
- Process giả lập chạy quá deadline rồi bị hủy có kiểm soát.
- Report manifest thiếu trường bắt buộc.
- Ruleset giả có cú pháp sai, không ảnh hưởng pipeline sản xuất.

**Không dùng thử nghiệm phá hủy staging thật** hoặc phát request sai phạm vi chỉ để chứng minh gate sẽ lỗi. Kiểm tra ở mức unit/integration với mock là đủ cho phần lớn logic orchestration.

## 15. Quy trình xử lý sự cố scanner từng bước

~~~mermaid
flowchart TD
    A["Scan lỗi / timeout / unreachable"] --> B["Đánh dấu trạng thái non-pass và bảo lưu evidence"]
    B --> C["Phân loại tool, build, auth, network, timeout hay safety"]
    C --> D{"Lỗi transient và retry an toàn?"}
    D -->|Có| E["Retry giới hạn + backoff + deadline"]
    D -->|Không| F["Sửa config/credential/coverage hoặc điều tra"]
    E --> G{"Run hoàn tất đầy đủ?"}
    G -->|Không| F
    G -->|Có| H["Evaluate findings và policy gate"]
    F --> I["Owner + ticket + alternative control/approval"]
    I --> J["Rerun trên đúng revision/target"]
    J --> H
    H --> K["Ghi verdict, artifact, coverage và next action"]
~~~

### Bước 1 — Chặn suy diễn kết quả sạch

Ngay khi một phép quét bắt buộc thất bại, ghi **technical status** và giữ finding đã quan sát nhưng đánh dấu **coverage incomplete**. Không đặt count = 0 khi scanner chưa trả kết quả hợp lệ.

### Bước 2 — Thu log có chọn lọc và xác định bề mặt

Ghi loại công cụ, phase, exit code, timestamp, CI run, revision, target, error class và phạm vi đã chạy. **Không xuất Authorization, Cookie, password, access token, private key hoặc dữ liệu khách hàng** vào ticket. Nếu HTTP logs chứa bí mật, lưu trong kho được kiểm soát và redact trước khi phổ biến.

### Bước 3 — Xác nhận hạ tầng/môi trường

Đối với SAST: tool/ruleset version, workspace, build dependencies, memory/disk, parser/extractor. Đối với DAST: DNS/TLS/proxy, host/scheme/port, deploy revision, health, auth role, API inventory, rate/safety budget.

### Bước 4 — Chọn biện pháp khắc phục

- **Cấu hình sai rõ ràng:** sửa và chạy lại.
- **Mất mạng tạm thời:** retry có giới hạn nếu thao tác idempotent.
- **Timeout do phạm vi lớn:** phân vùng job hoặc tối ưu build/query nhưng **giữ coverage bắt buộc**.
- **Auth expired:** cập nhật fixture/token đúng quyền, xác nhận principal.
- **Active DAST gây tác động hoặc vượt scope:** dừng và điều tra trước khi thử lại.

### Bước 5 — Áp policy gate và thông báo

Nếu kiểm tra bắt buộc cho release chưa đạt, **BLOCK hoặc MANUAL_REVIEW có phê duyệt**. Với deep scan định kỳ lỗi mà chưa phải release, có thể tạo **incident/task** với owner và hạn khắc phục, không cần chặn mọi PR không liên quan nếu policy cho phép.

### Bước 6 — Rerun, đối chiếu và đóng

Chạy lại trên **đúng source revision/deploy** hoặc ghi rõ khác biệt; xác minh scope/role, báo cáo và findings. Đóng sự cố scanner khi có bằng chứng scan đã hoàn tất hoặc có quyết định thay thế được phê duyệt, **không đóng vì một alert dashboard biến mất**.

## 16. Phân vai xử lý sự cố và thời hạn phản hồi

| Nhóm | Trách nhiệm |
| --- | --- |
| Developer / repo owner | Sửa source parser/build, kiểm tra code và test hồi quy |
| AppSec / security engineer | Quản lý rule/profile, triage findings, quyết định yêu cầu coverage |
| Platform / CI owner | Runner, network, secrets injection, report artifact và lịch jobs |
| Staging / service owner | Đúng deployment, health/auth, fixture, quotas và an toàn DAST |
| Release manager / risk owner | Quyết định phát hành/ngoại lệ theo quyền được phân công |

Một **RACI hoặc owner map** nên định nghĩa trước: ai nhận alert, ai sửa, ai có quyền phê duyệt ngoại lệ và ai kiểm tra chạy bù. Tránh ticket nằm trong trạng thái “scanner flaky” mà không có chủ sở hữu cụ thể.

### Ví dụ các mức thời gian do đội tự quy định

| Nhóm sự cố | Thời hạn minh họa | Ưu tiên |
| --- | --- | --- |
| Required scan lỗi trên release candidate gần phát hành | Xử lý trước release | Cao |
| Quét PR quan trọng bị block do scanner hỏng | Trong chu kỳ review PR | Cao |
| Deep scan định kỳ thất bại một đêm | Triage vào ca làm việc kế tiếp | Phù hợp lịch vận hành |
| Lỗi báo cáo không ảnh hưởng phân tích nhưng vi phạm audit | Theo SLA compliance nội bộ | Tùy yêu cầu lưu bằng chứng |

Đây là **SLA minh họa**, không phải tiêu chuẩn bắt buộc. Với hệ thống có yêu cầu pháp lý, thời hạn, quyền ngoại lệ và cơ chế phát hành phải theo chính sách tổ chức đã phê duyệt.

## 17. Break-glass và kiểm soát bù trừ khi không thể quét

Có thể có tình huống phải phát hành hotfix bảo mật khẩn trong khi dịch vụ scan bên ngoài không hoạt động. Cách làm đúng không phải **lén bỏ job**, mà là **quy trình ngoại lệ khẩn**.

### Điều kiện tối thiểu cho break-glass

1. **Tại sao cần phát hành trước?** Ghi mức ảnh hưởng nếu trì hoãn so với rủi ro chưa quét.
2. **Ai có quyền phê duyệt?** Reviewer không nên tự phê duyệt thay đổi của chính mình nếu policy yêu cầu phân tách nhiệm vụ.
3. **Kiểm tra thay thế nào khả thi?** Code review hai người, unit/integration tests, scanner thứ hai không phụ thuộc cùng dịch vụ, kiểm tra config hoặc targeted manual review.
4. **Giới hạn phạm vi thay đổi:** chỉ hotfix cần thiết; không dùng ngoại lệ cho feature không liên quan.
5. **Hạn hết hiệu lực và yêu cầu chạy bù:** ghi thời hạn và owner, không để ngoại lệ vô thời hạn.
6. **Giám sát sau phát hành:** theo dõi health, error, audit và rollback plan phù hợp.
7. **Lưu audit trail:** người yêu cầu, người phê duyệt, lý do, controls, phạm vi, revision và ngày review.

### Những ngoại lệ không hợp lệ

- Ghi **PASS** cho scanner không chạy chỉ để vượt required check.
- Tắt branch protection hoặc xóa workflow rồi không ghi quyết định.
- Cấp production secrets cho PR không tin cậy để “scan cho nhanh”.
- Bỏ TLS validation hoặc network allowlist để DAST kết nối được.
- Cho ZAP active scan lên production mà chưa có phê duyệt và giới hạn an toàn.
- Chấp nhận ngoại lệ không owner, không expiry hoặc không có nhiệm vụ retest.

Với một số hệ thống hoặc loại vấn đề, **không được break-glass**; chính sách nội bộ có thể yêu cầu chờ scanner hồi phục. Bài này không mặc định mọi tổ chức cho phép ngoại lệ.

## 18. Bảo mật dữ liệu và nguồn tin cậy của kết quả scanner

Sự cố tool không chỉ là chuyện “làm CI đỏ”. Khi debug quá mức, đội có thể vô tình làm lộ bí mật:

- HTTP History của ZAP có thể chứa cookie, bearer token, dữ liệu nhạy cảm.
- Log CI có thể in environment variables, URL có chữ ký hoặc response PII.
- Artifact JSON/SARIF có thể chứa đoạn mã nguồn, path nội bộ hoặc tên tài khoản.
- Lỗi kết nối đôi khi khiến người vận hành bật **verbose logging** ở nơi người khác truy cập được.

### Kiểm soát cần áp dụng

| Vùng | Hành động |
| --- | --- |
| CI identity | Quyền tối thiểu cho runner và token, tách PR không tin cậy khỏi jobs có secrets |
| Tool supply chain | Ghim scanner/action/container version/digest được review |
| Reports | Redact credential/PII, RBAC, retention và mã hóa phù hợp |
| Cấu hình | Không để secrets trong command-line args dễ bị log |
| Network | Scope/egress chặt, không tắt TLS check để chữa lỗi |
| Integrity | Liên kết artifacts với run ID, source SHA, tool/ruleset version |
| Exception | Quy trình phê duyệt và sửa đổi baseline có audit |

Để điều tra một lỗi network, thường chỉ cần **HTTP status, request ID, hostname giả/được phép, thời điểm và exception class**; không cần sao chép nguyên token hoặc nội dung dữ liệu người dùng.

## 19. Theo dõi chất lượng gate và độ tin cậy scanner

Nếu scanner thường xuyên thất bại, developer có thể mất niềm tin và tìm cách bỏ qua. Đội cần đo **reliability** song song với **security effectiveness**.

| Chỉ số | Định nghĩa nên thống nhất |
| --- | --- |
| **Required-scan completion rate** | Số required scans hoàn tất đủ scope / tổng số required scans |
| **Timeout rate** | Số runs hết deadline / số runs trong cùng profile |
| **Unreachable/auth failure rate** | Số runs mất network hoặc auth / tổng số DAST runs |
| **Mean time to restore (MTTR)** | Thời gian từ phát hiện scanner failure tới lần scan hợp lệ tiếp theo |
| **False-positive rate** | Số alerts kết luận false positive / số alerts đã triage đủ |
| **Coverage gap age** | Số ngày module/operation bắt buộc chưa được quét đủ |
| **Manual override frequency** | Số lần override theo event và owner |
| **Retest completion rate** | Số issues đã retest hợp lệ / số issues cần retest trong kỳ |
| **p50/p95 scan duration** | Thời gian quét theo cùng profile/runner để đặt budget |

Đừng dùng tỷ lệ **“build xanh”** làm đại diện cho coverage nếu có nhiều optional checks bị bỏ qua. Một đường biểu đồ findings giảm có thể do ruleset thay đổi hoặc auth mất, không phản ánh chất lượng bảo mật tăng.

### Hành động cải thiện lâu dài

- Nếu timeout lặp lại: tối ưu build/database, chia phạm vi hợp lý, tăng resource theo dữ liệu đo.
- Nếu flaky auth: sửa fixture lifecycle, token refresh và readiness checks.
- Nếu rule parse errors: CI validation ruleset trước khi quét source.
- Nếu ZAP thường hit 429/5xx: giảm concurrency, tách môi trường quét và điều chỉnh ngân sách theo owner.
- Nếu report ingestion lỗi: lưu staging artifacts an toàn và retry chỉ bước publish idempotent, không quét lại active scan không cần.
- Nếu ngoại lệ tăng: xem lại chất lượng scanner và quy trình gate, không dần dần biến ngoại lệ thành chế độ mặc định.

## 20. Bài tập tình huống: bảy run, bảy quyết định khác nhau

Giả sử một dự án có policy:

- Trên **PR**: Semgrep fast và security unit tests là bắt buộc; CodeQL full theo lịch.
- Trên **release candidate**: Semgrep, CodeQL và DAST authenticated coverage cho critical APIs đều bắt buộc.
- Trên **scheduled deep**: thất bại phải tạo alert/ticket; không tự chặn mọi PR nếu chưa tới mốc release, trừ trường hợp policy khác.

Các kết quả giả định:

| ID | Event | Quan sát |
| --- | --- | --- |
| R-01 | PR | Semgrep chạy đủ, 0 findings, unit tests đạt |
| R-02 | PR | Semgrep báo 2 findings, một file JavaScript parse lỗi |
| R-03 | PR | CodeQL full không chạy vì không thuộc policy PR, Semgrep và tests đạt |
| R-04 | Release | CodeQL database build thất bại, SARIF không có |
| R-05 | Release | ZAP chỉ thấy login page, 0 alerts, auth role ADMIN chưa xác minh |
| R-06 | Scheduled deep | Staging trả 503 trong preflight, chưa active scan |
| R-07 | Release | Semgrep/CodeQL/ZAP hoàn tất đủ scope, nhưng có một issue vượt ngưỡng policy đã được xác minh |

### Câu hỏi

1. R-01 có thể PASS không, và nhận định bảo mật phải giới hạn thế nào?
2. R-02 có thể coi hai findings là toàn bộ kết quả SAST chưa?
3. R-03 có phải “CodeQL PASS” không?
4. R-04 có thể dùng dashboard “no new alerts” để cho release không?
5. R-05 có chứng minh APIs dành cho ADMIN đã được kiểm tra không?
6. R-06 có nên retry active scan ngay và đánh dấu không có lỗi không?
7. R-07 là scanner failure hay security gate failure?
8. Nếu đây là hotfix khẩn và release không chờ được, quy trình nào cần sử dụng?

### Đáp án tham khảo

**1.** Có thể PASS **trong phạm vi PR policy**, nếu đúng commit/ruleset và coverage đạt. Không suy toàn bộ sản phẩm an toàn; deep scan vẫn theo lịch.

**2.** Chưa. Phải ghi findings của phần đã quét **và** coverage gap do parse error. Nếu file nằm trong required scope, gate phải block hoặc review theo policy.

**3.** Không. CodeQL là **NOT_SCHEDULED_BY_POLICY** trên PR này; PR có thể PASS dựa trên nghĩa vụ thực tế, nhưng không ghi CodeQL đã kiểm tra.

**4.** Không. Build/database thất bại làm CodeQL **INCOMPLETE_SAST**; không có SARIF/finding không phải kết quả sạch.

**5.** Không. ZAP **INCOMPLETE_AUTH**, cần sửa session/role fixture và kiểm thử lại critical operations.

**6.** Không tự động active scan. Preflight bị 503, cần xác định staging sẵn sàng và mức tải; **UNREACHABLE/FAILED_ENV**, alert và rerun có giới hạn sau khi điều kiện an toàn trở lại.

**7.** Là **security gate failure**: scanner đã hoàn tất và phát hiện issue được xác minh vượt policy. Không đặt nhãn tool failure để bỏ qua rủi ro.

**8.** Chỉ dùng **break-glass được chính sách cho phép**, có phê duyệt, risk/compensating controls, scope, hạn và retest; nếu policy không cho phép thì không được phát hành vượt gate.

### Bài thực hành mở rộng

Tạo bảng gate policy với các cột:

~~~text
Event | Required check | Expected scope | Execution result
Observed coverage | Findings verdict | Retry eligible?
Decision | Owner | Approval | Next action | Retest deadline
~~~

Sau đó thêm một trường hợp **runner bị hủy trước khi tạo manifest** và chứng minh evaluator trả **MISSING_RESULT**, không PASS.

## 21. Các sai lầm thường gặp

| Sai lầm | Hậu quả | Cách đúng |
| --- | --- | --- |
| Không có report → findings = [] | Pipeline xanh dù tool chết | Missing report = incomplete/failure |
| Dựa chỉ vào exit 0/1 | Nhầm findings và lỗi kỹ thuật | Đọc tool mode, report và execution metadata |
| Semgrep parse error nhưng báo clean | Bỏ sót file | Kiểm tra source/required coverage |
| CodeQL không tạo được database nhưng UI 0 alerts | Không có phân tích thực | Chặn required check, sửa extractor/build |
| ZAP chỉ vào login page nhưng “scan complete” | Lỗ hổng auth routes bị bỏ sót | Principal/auth preflight và operation coverage |
| Timeout được coi là scan “không có findings” | False assurance | TIMED_OUT + partial results + rerun |
| Retry mọi lỗi 5 lần | Mất thời gian/đổi dữ liệu | Retry transient, idempotent, có deadline |
| Retry POST khi response mất | Tạo side effect trùng | Kiểm tra trạng thái/fixture trước; review |
| Đổi URL staging sang HTTP để hết TLS lỗi | Giảm bảo mật | Sửa certificate/trust/proxy đúng |
| Tăng tốc sau HTTP 429 | Gây tải vượt ngưỡng | Stop/giảm tải, phối hợp owner |
| Tắt active scan trên production nhưng quên ghi skip | Nhầm scope | NOT_SCHEDULED_BY_POLICY minh bạch |
| continue-on-error không có gate cuối | Nuốt lỗi scanner | Gate evaluator quyết định bắt buộc |
| always step được coi chắc chắn chạy | Runner crash/timeout vẫn có thể bỏ | Required check + missing-manifest detection |
| Không ghim revision/artifact | Dùng báo cáo scan cũ | Bind run ID, commit, deploy digest |
| Coi false positive là tool error | Xử lý sai loại sự cố | Triage finding khác xử lý execution |
| Override vô thời hạn | Gate bị vô hiệu hóa lâu dài | Approver, expiry, compensating controls |
| In token để debug ZAP | Rò bí mật trong CI artifacts | Redact và RBAC/retention |
| Báo cáo chỉ số alerts mà không có coverage | Đo sai năng lực bảo vệ | Completion/coverage/error metrics |

## 22. Checklist vận hành quality gate

**Trạng thái và chính sách**

- [ ] Có các trạng thái hoàn tất, partial, failed, timeout, unreachable, incomplete auth/scope và not-scheduled.
- [ ] Tách execution, coverage, findings, gate decision và remediation.
- [ ] Xác định checks bắt buộc theo PR/release/scheduled/critical hotfix.
- [ ] Không cho required scan incomplete tự trở thành PASS.
- [ ] Không gắn findings=0 cho run không có dữ liệu đủ điều kiện.
- [ ] False positive và risk accepted có quy trình riêng, không gộp tool failure.

**Công cụ và môi trường**

- [ ] Semgrep: kiểm tra rule validation, source parse errors, scanner status, coverage.
- [ ] CodeQL: xác minh database/extraction, query completion, SARIF/report delivery.
- [ ] ZAP: xác minh staging host, đúng deploy, auth role, API operation và target scope.
- [ ] Timeout cho network, scanner phase và CI job có reserve cho report/cleanup.
- [ ] Retry có phân loại transient/idempotent, backoff, giới hạn và stop condition.
- [ ] Không tắt TLS validation, mở network vượt scope hay dùng production secrets để chữa scanner.

**CI/CD và báo cáo**

- [ ] Pipeline gắn tool/version/ruleset, source revision, deploy digest và run ID.
- [ ] Manifest đúng schema, có expected/completed scope và dấu hiệu failure/partial.
- [ ] Gate kiểm tra manifest tồn tại, đúng revision, integrity và coverage trước findings.
- [ ] continue-on-error nếu dùng phải có bước gate cuối quyết định đúng.
- [ ] Runner cancelled/timed-out hoặc missing artifact được hệ thống giám sát nhận diện.
- [ ] Có owner và cảnh báo khi scanner hoặc scheduled run không hoàn thành.
- [ ] Artifact đã che token/PII, có retention và quyền truy cập.
- [ ] PR không tin cậy không được thực thi với credential/permissions đặc quyền.

**Khắc phục và xác minh**

- [ ] Có log/phase/error class và next action, không chỉ nhãn “scanner flaky”.
- [ ] Retry chỉ khi an toàn; DAST active có fixture, request budget và cleanup.
- [ ] Có cơ chế rerun đúng commit/deploy/rule/role với bằng chứng scope đạt.
- [ ] Exception/break-glass có quyền phê duyệt, thời hạn và compensating controls.
- [ ] Sự cố scanner chỉ được đóng khi việc đánh giá đã được thực hiện hoặc có quyết định thay thế được duyệt.
- [ ] Theo dõi required completion, timeout/auth failure rate, MTTR và coverage gaps.

## Ghi nhớ

**Cổng chất lượng không được coi scanner thất bại là ứng dụng đã an toàn.** Semgrep có thể thiếu file vì parse/rule lỗi; CodeQL có thể chưa tạo được database hoặc chưa xuất SARIF; ZAP có thể không kết nối được, không đăng nhập hoặc quét dở. Trong mọi trường hợp, hãy tách **trạng thái thực thi**, **độ phủ**, **findings** và **quyết định gate**. Chỉ retry lỗi tạm thời khi an toàn, dừng khi vượt scope hoặc gây tải, sửa cấu hình theo nguyên nhân và chạy lại trên đúng revision. Với kiểm tra bắt buộc, giữ **BLOCK/MANUAL_REVIEW** cho tới khi đủ bằng chứng hoặc có ngoại lệ được duyệt; với kiểm tra theo lịch, tạo owner/alert và khôi phục độ phủ. Một CI/CD đáng tin cậy không chỉ phát hiện lỗ hổng bằng Semgrep, CodeQL và ZAP, mà còn **chứng minh được rằng chính phép kiểm tra đã thực sự diễn ra**.
