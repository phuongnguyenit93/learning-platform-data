# Cổng vượt qua do bước bị bỏ qua hoặc lỗi bị nuốt

## 1. Nhận diện sự cố: pipeline xanh nhưng kiểm tra chưa hoàn tất

Một pipeline continuous inspection có thể hiển thị trạng thái xanh dù một bước quan trọng chưa chạy, đã thất bại nhưng lỗi không được truyền lên, hoặc kết quả phân tích chưa được xác nhận. Đây là false pass: hệ thống báo đạt trong khi chưa có đủ bằng chứng để kết luận chất lượng mã đạt yêu cầu.

Ví dụ thường gặp:

- Job phân tích bị skip do điều kiện nhánh hoặc biến môi trường không đúng.
- Scanner trả lỗi nhưng script dùng `|| true` để pipeline tiếp tục.
- Lệnh tạo coverage report thất bại, nhưng bước upload không kiểm tra file.
- Quality gate được submit bất đồng bộ; pipeline kết thúc trước khi đọc trạng thái cuối.
- API trả lỗi hoặc timeout nhưng wrapper mặc định coi trạng thái chưa biết là pass.
- Job test có `continue-on-error`, sau đó bước tổng hợp chỉ kiểm tra job đã kết thúc.
- Một exception bị catch rồi bỏ qua, khiến chương trình trả exit code 0.
- Branch protection yêu cầu nhầm check name hoặc check từ workflow khác.

Điểm chung là trạng thái thành công không còn phản ánh kết quả thực của các kiểm tra bắt buộc. Cần điều tra đường đi của trạng thái từ command, script, job, scanner, quality gate đến PR check; chỉ nhìn màu xanh trên giao diện là chưa đủ.

## 2. Phân biệt passed, failed, skipped và unknown

| Trạng thái | Ý nghĩa | Cách diễn giải |
|---|---|---|
| Passed | Bước bắt buộc đã chạy và đạt điều kiện | Có bằng chứng hoàn tất |
| Failed | Bước đã chạy và phát hiện lỗi hoặc không đạt gate | Không được merge theo policy |
| Skipped | Bước không chạy do điều kiện hoặc dependency | Chỉ hợp lệ nếu bước thực sự không áp dụng |
| Cancelled | Bước bị hủy trước khi có kết quả | Chưa có bằng chứng hoàn tất |
| Pending | Đang chờ thực thi hoặc kết quả bất đồng bộ | Chưa được coi là pass |
| Timed out | Hết thời gian chờ mà chưa có kết quả | Chưa xác minh được |
| Error/Unknown | Không đọc được hoặc không phân loại được kết quả | Trạng thái không xác định |
| Not applicable | Bước không áp dụng theo policy đã định nghĩa | Phải có lý do và điều kiện rõ |

Không được gộp Skipped, Cancelled, Pending hoặc Unknown thành Passed. Một job có exit code 0 chỉ chứng minh process kết thúc với mã thành công theo quy ước của process đó; nó không chứng minh mọi kiểm tra dự kiến đều đã chạy.

Nên dùng trạng thái tổng hợp rõ ràng:

- PASS: tất cả required checks có kết quả đạt.
- FAIL: ít nhất một required check không đạt.
- INCOMPLETE: thiếu kết quả bắt buộc hoặc có bước bị skip ngoài policy.
- ERROR: không thể xác minh do lỗi hạ tầng hoặc tích hợp.

Nếu nền tảng chỉ hỗ trợ pass/fail, hãy ánh xạ Pending/Unknown/Skipped không hợp lệ thành trạng thái chặn hoặc trạng thái chờ theo policy; không tự chuyển thành pass.

## 3. Xác định fail-open và fail-closed

**Fail-open** là tiếp tục cho phép thao tác khi kiểm tra gặp lỗi hoặc không có kết quả. **Fail-closed** là từ chối quyết định nhạy cảm cho tới khi có đủ bằng chứng hợp lệ.

Trong quality gate, fail-open có thể xuất hiện khi scanner không truy cập được server nhưng job vẫn xanh; API không trả kết quả gate và wrapper mặc định true; artifact bị thiếu nhưng pipeline bỏ qua import; hoặc required job bị skip mà bước tổng hợp không phát hiện.

Fail-closed phù hợp với các kiểm tra bắt buộc trước merge hoặc release: nếu không thể xác minh, không được coi là đạt. Tuy nhiên, fail-closed không có nghĩa mọi job tùy chọn đều phải chặn mọi pipeline. Một job chỉ áp dụng cho nhánh release có thể được đánh dấu Not applicable trên pull request thường. Điều kiện không áp dụng phải được xác định trước, kiểm tra được và có audit.

| Loại kiểm tra | Chính sách thường phù hợp |
|---|---|
| Required PR quality gate | Fail-closed |
| Security check bắt buộc | Fail-closed |
| Coverage report bắt buộc | Fail-closed nếu thiếu hoặc sai |
| Dashboard trend tùy chọn | Có thể fail-open nhưng phải báo lỗi |
| Job chỉ chạy cho release tag | Not applicable trên nhánh khác theo điều kiện rõ |
| Telemetry không tham gia merge decision | Có thể tiếp tục, nhưng phải ghi nhận lỗi |

## 4. Vẽ lại luồng trạng thái từ command tới merge decision

Khi pipeline báo pass sai, hãy lần theo từng tầng:

~~~mermaid
flowchart TD
    A[Source commit] --> B[CI trigger và điều kiện job]
    B --> C[Shell/script command]
    C --> D[Scanner hoặc test process]
    D --> E[Report/artifact]
    E --> F[Server analysis và quality gate]
    F --> G[CI status mapping]
    G --> H[Required check / branch protection]
    H --> I[Merge decision]
    C --> J[Exit code]
    D --> K[Task status]
    E --> L[Artifact validation]
    F --> M[Gate status]
    J --> G
    K --> G
    L --> G
    M --> G
~~~

Mỗi tầng có thể làm mất thông tin: trigger/job condition có thể skip job; shell có thể che exit code; scanner có thể submit thành công nhưng analysis thất bại sau đó; report có thể không được tạo hoặc không được import; API integration có thể map trạng thái lạ thành success; branch protection có thể không yêu cầu đúng check.

Một cuộc điều tra hiệu quả xác định tầng đầu tiên làm sai lệch trạng thái và tìm nguyên nhân gốc ở đó.

## 5. Kiểm tra job bị skip do điều kiện

Job có thể bị skip có chủ ý hoặc ngoài dự kiến. Các nguyên nhân thường gặp:

- Điều kiện branch/tag không khớp.
- Biến môi trường hoặc input parameter thiếu.
- Path filter không nhận diện file thay đổi.
- Job phụ thuộc vào job trước có trạng thái không được thỏa mãn.
- Workflow dùng điều kiện always, success, failure hoặc điều kiện tùy biến không đúng.
- Một job được khai báo optional nhưng lại được dùng làm bằng chứng bắt buộc.

Với mỗi required check, ghi rõ:

1. Trigger nào phải chạy check?
2. Branch, event và path nào thuộc phạm vi?
3. Điều kiện skip hợp lệ là gì?
4. Ai quyết định Not applicable?
5. Khi dependency bị skip hoặc failed thì job tổng hợp làm gì?
6. Có log giải thích vì sao job không chạy không?

Ví dụ: dependency scan chỉ cần chạy khi dependency manifest thay đổi. Nếu PR không thay manifest, job có thể Not applicable. Nhưng nếu path filter bị lỗi và bỏ qua thay đổi ở file lock, job không được xem là Not applicable.

Nếu một check không chạy, pipeline chưa thu được bằng chứng từ check đó. Chỉ được bỏ qua khi policy xác nhận check không áp dụng cho commit hiện tại. Phải phân biệt skip do policy với skip do lỗi điều kiện hoặc lỗi hệ thống.

## 6. Kiểm tra dependency giữa các job

Một job tổng hợp có thể chỉ kiểm tra các job đã hoàn tất mà quên kiểm tra job nào lẽ ra phải tồn tại.

Ví dụ, pipeline có build, unit tests, static analysis, coverage import và quality gate. Nếu static analysis bị skip, quality gate vẫn có thể chạy với danh sách kết quả thiếu. Một biểu thức kiểu “mọi job đã chạy đều thành công” không đủ; cần kiểm tra “mọi job bắt buộc đều đã có trạng thái hợp lệ”.

Tạo expected-check manifest hoặc danh sách required checks theo event/branch. Job tổng hợp so sánh expected set với actual set:

~~~text
expected = checks_required_for(event, branch, changed_scope)
actual   = checks_reported_by_pipeline

missing = expected - actual

if missing is not empty:
    result = INCOMPLETE
else if any required check is FAILED:
    result = FAIL
else if any required check is PENDING or UNKNOWN:
    result = INCOMPLETE
else if all required checks are PASSED or policy-approved N/A:
    result = PASS
~~~

Đây là logic khái niệm. Cấu hình thực tế cần lấy trạng thái từ CI provider và quality platform bằng API hoặc dependency semantics được hỗ trợ.

## 7. Exit code là hợp đồng giữa command và pipeline

Phần lớn CI runner dựa vào exit code để biết command thành công hay thất bại. Nếu script che hoặc thay đổi exit code, job có thể báo sai.

Quy ước phổ biến: 0 là thành công; khác 0 là thất bại hoặc gặp điều kiện lỗi. Tuy nhiên, script wrapper có thể trả 0 dù lệnh con đã trả mã lỗi. Cần kiểm tra cả exit code của command gốc và exit code cuối của wrapper.

Ví dụ lỗi:

~~~bash
scanner-cli analyze
echo "Analysis submitted"
exit 0
~~~

Nếu scanner-cli thất bại nhưng script vẫn chạy tới exit 0, CI thấy job thành công. Script phải dừng hoặc truyền mã lỗi:

~~~bash
scanner-cli analyze
status=$?
if [ "$status" -ne 0 ]; then
  echo "Scanner failed with exit code $status"
  exit "$status"
fi
~~~

Có thể bật chế độ kiểm soát lỗi của shell, nhưng vẫn phải hiểu các ngoại lệ của shell và pipeline; không nên chỉ thêm một dòng cấu hình rồi giả định mọi lỗi đều được bắt.

## 8. Bash: lỗi trong pipeline và command list

Trong Bash, một số cấu trúc có thể làm mất exit code mong muốn.

### 8.1. Pipeline chỉ trả trạng thái của command cuối nếu không cấu hình pipefail

Ví dụ:

~~~bash
scanner-cli analyze | tee scanner.log
~~~

Theo mặc định, trạng thái pipeline thường phản ánh command cuối là tee. Nếu scanner thất bại nhưng tee ghi log thành công, pipeline có thể trả 0.

Dùng pipefail để pipeline trả lỗi nếu một command trong pipeline thất bại:

~~~bash
set -o pipefail
scanner-cli analyze | tee scanner.log
~~~

Có thể dùng set -e cùng pipefail, nhưng set -e có các trường hợp ngoại lệ theo vị trí command trong if, while, &&, ||, function và subshell. Hãy kiểm tra exit code rõ ràng ở những đoạn quan trọng.

### 8.2. `|| true` che lỗi

Ví dụ:

~~~bash
scanner-cli analyze || true
~~~

Cấu trúc này cố ý chuyển lỗi thành thành công. Chỉ dùng khi lỗi thật sự không ảnh hưởng quyết định và có xử lý rõ ràng, chẳng hạn một bước thu thập thông tin tùy chọn. Không dùng cho required analysis, test hoặc quality gate.

Nếu cần cho phép lỗi tạm thời, hãy ghi nhận kết quả riêng và để job tổng hợp áp dụng policy; không xóa dấu vết bằng cách ép exit code thành 0.

### 8.3. Command chạy nền

Nếu script khởi chạy scanner bằng ký hiệu ampersand rồi kết thúc mà không wait, job có thể kết thúc trước khi scanner hoàn thành.

~~~bash
scanner-cli analyze &
echo "Done"
~~~

Job phải giữ process handle, chờ hoàn tất và kiểm tra exit code của process. Với analysis bất đồng bộ phía server, còn cần đợi task/gate result sau khi process submit kết thúc.

## 9. PowerShell: phân biệt lỗi cmdlet và native process

Trên Windows runner, script có thể dùng PowerShell. Hai trạng thái thường bị nhầm:

- `$?` phản ánh trạng thái thành công của câu lệnh PowerShell gần nhất.
- `$LASTEXITCODE` lưu exit code của native executable gần nhất.

Ví dụ, sau khi gọi scanner CLI, cần đọc LASTEXITCODE ngay trước khi chạy một native command khác:

~~~powershell
& .\scanner-cli.exe analyze
$scannerExitCode = $LASTEXITCODE

if ($scannerExitCode -ne 0) {
    throw "Scanner failed with exit code $scannerExitCode"
}
~~~

`$ErrorActionPreference = 'Stop'` giúp một số lỗi non-terminating của cmdlet trở thành terminating error, nhưng không thay thế việc kiểm tra exit code của native process.

Không nên kiểm tra trạng thái PowerShell sau một lệnh Write-Host hoặc Write-Output rồi kết luận scanner đã thành công; lệnh hiển thị log có thể thành công dù process trước đó thất bại.

## 10. Exception bị nuốt trong script hoặc ứng dụng

Lỗi có thể bị che ở tầng ứng dụng trước khi tới CI.

Ví dụ Java:

~~~java
try {
    runQualityAnalysis();
} catch (Exception ex) {
    logger.warn("Analysis failed", ex);
    // Không truyền lỗi lên caller
}
return 0;
~~~

Nếu caller nhận kết quả thành công, pipeline có thể pass dù analysis thất bại. Cần truyền exception lên tầng điều phối hoặc trả kết quả lỗi rõ ràng:

~~~java
try {
    runQualityAnalysis();
} catch (Exception ex) {
    logger.error("Required analysis failed", ex);
    throw new IllegalStateException("Required analysis failed", ex);
}
~~~

Với bước tùy chọn, có thể xử lý exception nhưng phải trả trạng thái NOT_APPLICABLE hoặc WARNING theo hợp đồng; không được giả dạng thành PASSED.

### 10.1. Promise/future và callback

Trong JavaScript/TypeScript, một promise bị reject có thể không được await hoặc bị catch rồi bỏ qua. Nếu pipeline chỉ đợi bước khởi chạy mà không đợi promise kết thúc, lỗi có thể không ảnh hưởng exit status.

~~~javascript
await runScanner()
  .catch(error => {
    logger.error(error);
    // Lỗi bị nuốt nếu không throw tiếp hoặc trả trạng thái failure
  });
~~~

Nếu là required check, hãy throw tiếp hoặc trả object trạng thái mà caller bắt buộc phải kiểm tra. Không để callback log lỗi rồi trả success.

## 11. continue-on-error và allow-failure

Một số CI provider cho phép job thất bại nhưng workflow vẫn tiếp tục. Tính năng này hữu ích cho check thử nghiệm hoặc advisory, nhưng nguy hiểm nếu được dùng cho required gate.

Hãy phân loại:

- Advisory check: có thể không chặn merge, nhưng trạng thái và lỗi phải hiển thị.
- Required check: lỗi phải làm gate fail.
- Experimental check: kết quả chỉ phục vụ thử nghiệm, không được tính là bằng chứng đạt.
- Optional check: chỉ chạy trong điều kiện xác định và có trạng thái Not applicable khi không cần.

Không dùng allow-failure cho required security/quality checks. Nếu cần tiếp tục để thu thập thêm report sau khi một job fail, job tổng hợp vẫn phải nhận và giữ trạng thái fail của job đó.

## 12. Điều kiện always không có nghĩa là thành công

Một số workflow dùng điều kiện chạy bước dọn dẹp hoặc tổng hợp ngay cả khi bước trước thất bại. Đây là hành vi hữu ích, nhưng điều kiện “luôn chạy” không tự xác nhận các bước trước đã pass.

Ví dụ logic:

~~~text
run cleanup even if earlier step failed
run summary even if earlier step failed
~~~

Summary job phải đọc trạng thái thực của required jobs. Không được chỉ kiểm tra summary command có chạy thành công hay không.

Tương tự, một job có điều kiện luôn chạy có thể chạy sau cancellation hoặc failure; cần kiểm tra trạng thái đầu vào trước khi phát hành kết luận cuối.

## 13. Scanner submit thành công chưa có nghĩa analysis pass

Nhiều scanner gửi dữ liệu lên server và nhận task ID. Lệnh submit có thể trả exit code 0 trong khi server còn đang phân tích.

Một chuỗi trạng thái có thể là:

1. Scanner bắt đầu và thu thập dữ liệu.
2. Scanner upload report.
3. Server nhận task và trả task ID.
4. Server xử lý analysis.
5. Quality gate được tính.
6. Integration đọc trạng thái gate.
7. CI check được cập nhật.

Nếu pipeline dừng ở bước 3 và coi submit thành công là quality gate pass, đây là false pass.

Cần đợi task hoàn tất và lấy trạng thái gate cuối. Phân biệt submit failed, submit accepted/pending, analysis completed, analysis failed, quality gate passed, quality gate failed và gate status unavailable. Chỉ Quality gate passed mới là bằng chứng pass cho required quality gate.

## 14. Polling, timeout và lỗi API

Khi chờ kết quả bất đồng bộ, polling phải xử lý trạng thái rõ ràng.

Một vòng chờ an toàn cần:

- Lưu task ID và commit SHA.
- Poll đúng task của lần chạy hiện tại.
- Dùng backoff hoặc khoảng chờ hợp lý.
- Có timeout tổng.
- Phân biệt trạng thái đang xử lý với lỗi API.
- Kiểm tra schema/field trả về.
- Không mặc định giá trị null hoặc status lạ là pass.
- Khi hết timeout, trả Pending/Unknown hoặc fail theo policy.

Pseudo-code:

~~~text
task = submit_analysis(input)

if submit failed:
    return ERROR

deadline = now + allowed_wait

while now < deadline:
    response = get_task(task.id)

    if response is invalid:
        return ERROR

    if response.status == "PENDING":
        wait_with_backoff()
        continue

    if response.status == "FAILED":
        return FAIL

    if response.status == "COMPLETED":
        gate = get_quality_gate(task.id)

        if gate.status == "PASSED":
            return PASS
        if gate.status == "FAILED":
            return FAIL
        return INCOMPLETE

return INCOMPLETE
~~~

Không viết logic kiểu “nếu không phải FAILED thì PASS”. Chỉ trạng thái pass rõ ràng mới được pass.

## 15. Kiểm tra artifact thiếu, cũ hoặc không khớp

Một bước có thể bị bỏ qua mà không gây lỗi process nếu script không xác minh input/output.

Ví dụ: test report không được tạo nhưng upload step vẫn kết thúc thành công; coverage file không tồn tại và scanner bỏ qua property; job scan tải artifact từ run trước; report rỗng hoặc thiếu module nhưng parser không báo lỗi; binary và source thuộc hai commit khác nhau; artifact download thất bại nhưng script dùng file cache cũ.

Với mỗi artifact bắt buộc, kiểm tra:

1. Producer job đã chạy và pass.
2. Artifact thuộc run ID và commit SHA hiện tại.
3. File tồn tại và kích thước hợp lý.
4. Digest khớp manifest đáng tin cậy nếu có.
5. Format parse được.
6. Scope/module expected đầy đủ.
7. Timestamp và provenance phù hợp.
8. Consumer thực sự đọc artifact vừa tải, không phải file cũ trong workspace.

Nếu artifact không tồn tại, không được diễn giải thành “không có finding” hoặc “coverage không áp dụng” nếu policy không nói vậy.

## 16. Status mapping giữa scanner, CI và pull request

Có thể có ba lớp status khác nhau: trạng thái task của scanner, trạng thái quality gate và trạng thái check/status của CI provider.

Một integration lỗi có thể map PENDING, ERROR hoặc UNKNOWN thành success. Cũng có thể publish status cho commit cũ trong khi PR hiện tại đã có commit mới.

Hãy kiểm tra:

- Check gắn với đúng repository, PR và head SHA.
- Context/name của check trùng với required check được branch protection yêu cầu.
- Check được cập nhật sau khi analysis hoàn tất.
- Gate failure được chuyển thành check failure.
- API error hoặc permission error không bị map thành success.
- Trạng thái stale từ run trước không được dùng cho commit hiện tại.
- Check trùng tên từ workflow không đáng tin không thể thỏa required condition.

Đừng chỉ xem trạng thái PR. Mở chi tiết check để kiểm tra run ID, commit SHA, job URL, task ID và thời gian cập nhật.

## 17. Branch protection và required checks

Branch protection chỉ có thể bảo vệ đúng những check mà nó yêu cầu. Cấu hình sai có thể khiến pipeline chính chạy nhưng merge vẫn được phép dựa trên một check khác.

Kiểm tra tên/context check bắt buộc; check có được yêu cầu cho mọi branch/PR cần bảo vệ; workflow khác có publish cùng check name; check có bị bỏ qua do path filter/event condition; quyền bypass branch protection; rule cho merge queue; và required check có được đánh giá lại khi head SHA thay đổi.

Nếu check không được tạo, branch protection có thể hiển thị trạng thái thiếu hoặc hành xử khác tùy provider/config. Cần thử nghiệm chính sách với tình huống job skipped, failed, pending và không có check.

## 18. Retry không được biến lỗi thành pass

Retry phù hợp với lỗi transient như network timeout hoặc registry tạm thời unavailable. Nhưng retry phải có giới hạn và giữ lịch sử lần thất bại.

- Chỉ retry lỗi được phân loại transient.
- Không retry vô hạn.
- Ghi attempt number và lỗi từng lần.
- Sau số lần tối đa, trả fail/incomplete.
- Không bỏ qua kết quả cuối chỉ vì một lần retry thành công nếu output không được xác minh.
- Không dùng artifact của attempt khác nếu commit/input khác.
- Đảm bảo retry không tạo side effect hoặc submit analysis trùng gây nhầm lẫn.

Nếu lần đầu submit analysis thành công nhưng polling lỗi, hãy truy vấn task ID cũ trước khi submit lại. Submit lặp có thể tạo nhiều analysis và khiến CI đọc nhầm task.

## 19. Timeout và cancellation

Timeout là trạng thái không có kết quả trong ngân sách thời gian; nó không đồng nghĩa pass hay fail của quality gate. Có thể do runner bị treo, server quá tải, API chậm hoặc scanner mất kết nối.

Cần ghi nhận timeout ở command, upload, server processing hay gate polling; task ID có được server tiếp nhận không; process có bị kill không; artifact đã được tạo và lưu chưa; có thể tiếp tục poll task cũ không; PR check nên pending hay fail theo policy.

Cancellation cũng cần được phân biệt. Người dùng hủy một pipeline không chứng minh check đã đạt. Nếu cancellation xảy ra ở required check, merge decision cần coi kết quả là incomplete.

## 20. Quy trình điều tra sự cố false pass

Khi phát hiện PR đã merge hoặc release đã phát hành dù một required check chưa chạy/đã lỗi, thực hiện theo thứ tự:

1. Ghi nhận PR, commit SHA, pipeline run, release và thời điểm.
2. Xác định check nào được policy yêu cầu tại thời điểm đó.
3. So sánh expected checks với jobs thực tế.
4. Xác định job bị skipped, cancelled, failed, pending hay không được tạo.
5. Kiểm tra exit code command gốc và wrapper.
6. Đọc log để tìm exception, warning, retry và API response.
7. Kiểm tra report/artifact, run ID, commit SHA và digest.
8. Kiểm tra task status và quality gate cuối ở server.
9. Kiểm tra status mapping và branch protection.
10. Xác định tầng đầu tiên làm mất trạng thái lỗi.
11. Đánh giá PR/release khác có thể bị ảnh hưởng.
12. Áp dụng containment và lưu evidence trước khi sửa.

Không chỉ sửa workflow rồi đóng incident. Cần xác định liệu false pass đã xảy ra với commit hoặc release nào khác trong cùng khoảng thời gian.

## 21. Thu thập bằng chứng và giữ nguyên dấu vết

Bằng chứng hữu ích gồm CI workflow/job logs đầy đủ; exit code của process và wrapper; job condition và lý do skip; environment variables liên quan đã loại bỏ secret; scanner task ID, analysis ID và gate response; commit SHA, PR ID, run ID; artifact manifest, digest và producer identity; check status event và timestamp; branch protection configuration snapshot; retry/timeout/cancellation history.

Không sửa log gốc hoặc xóa run thất bại. Nếu cần tái chạy, tạo run mới và giữ liên kết với run ban đầu. Không đưa token, secret hoặc dữ liệu production nhạy cảm vào ticket điều tra.

## 22. Tái hiện lỗi bằng fault injection

Sau khi xác định giả thuyết, tái hiện trong branch hoặc môi trường thử nghiệm.

Có thể chủ động tạo các tình huống:

- Scanner command trả exit code khác 0.
- Report file bị xóa trước bước import.
- API trả 500, 401 hoặc response không có field status.
- Analysis trả Pending lâu hơn timeout.
- Gate trả Failed.
- Job required bị skip.
- Artifact digest không khớp.
- Script phát sinh exception.
- Một lệnh trong pipeline thất bại nhưng lệnh cuối thành công.
- PR head SHA thay đổi trong khi analysis cũ chưa hoàn tất.

Kết quả mong đợi phải được định nghĩa trước: pipeline không được pass nếu required evidence thiếu hoặc lỗi. Với check Not applicable hợp lệ, hệ thống phải ghi lý do và policy predicate.

Fault injection nên chạy trong môi trường thử nghiệm và dùng artifact/test data an toàn. Không cố tình làm hỏng pipeline production đang bảo vệ release thật.

## 23. Sửa lỗi: truyền trạng thái thất bại xuyên suốt

Một thiết kế đáng tin cậy giữ nguyên trạng thái từ command tới quyết định cuối.

- Command trả exit code đúng.
- Wrapper không nuốt exception.
- Job ghi trạng thái rõ ràng.
- Artifact producer báo lỗi nếu output thiếu.
- Consumer xác minh artifact và metadata.
- Scanner task được chờ đến trạng thái cuối.
- Quality gate chỉ pass khi server trả pass rõ ràng.
- Summary job kiểm tra đủ expected required checks.
- CI check gắn với đúng head SHA.
- Branch protection yêu cầu đúng check.

Tránh logic mặc định thành công khi response thiếu field hoặc không nhận diện status. Dùng enum/allowlist cho trạng thái hợp lệ; giá trị mới hoặc không biết phải thành Unknown và được xử lý theo policy.

## 24. Mẫu shell xử lý exit code rõ ràng

Ví dụ Bash:

~~~bash
set -o pipefail

if ! scanner-cli analyze 2>&1 | tee scanner.log; then
  echo "Required static analysis failed"
  exit 1
fi

if [ ! -s reports/coverage.xml ]; then
  echo "Required coverage report is missing or empty"
  exit 1
fi

scanner-cli wait-for-quality-gate
gate_exit=$?

if [ "$gate_exit" -ne 0 ]; then
  echo "Quality gate did not pass"
  exit "$gate_exit"
fi
~~~

Đây là ví dụ khái niệm. Cần xác nhận CLI trả exit code phù hợp cho cả analysis task và quality gate; một số công cụ yêu cầu lệnh/API riêng để đợi gate. Đường dẫn report và command phải thay theo dự án.

Ví dụ PowerShell:

~~~powershell
& .\scanner-cli.exe analyze
$analysisCode = $LASTEXITCODE

if ($analysisCode -ne 0) {
    throw "Analysis failed: exit code $analysisCode"
}

$report = "reports/coverage.xml"
if (-not (Test-Path -LiteralPath $report) -or
    (Get-Item -LiteralPath $report).Length -eq 0) {
    throw "Required coverage report is missing or empty"
}

& .\scanner-cli.exe wait-for-quality-gate
$gateCode = $LASTEXITCODE

if ($gateCode -ne 0) {
    throw "Quality gate failed or could not be verified: $gateCode"
}
~~~

Không dùng `$?` sau lệnh log để thay cho `$LASTEXITCODE` của executable. Kiểm tra exit code ngay sau mỗi native command.

## 25. Mẫu tổng hợp required checks

Một bước tổng hợp nên có expected set rõ ràng và không chỉ đếm số job thành công.

~~~json
{
  "requiredChecks": [
    "compile",
    "unit-tests",
    "static-analysis",
    "coverage-import",
    "quality-gate"
  ],
  "checks": {
    "compile": "PASSED",
    "unit-tests": "PASSED",
    "static-analysis": "PASSED",
    "coverage-import": "SKIPPED",
    "quality-gate": "PASSED"
  }
}
~~~

Trong ví dụ này, coverage-import là required nhưng bị skipped. Kết quả tổng hợp phải là INCOMPLETE hoặc FAIL theo policy, dù các job khác pass.

Nếu coverage không áp dụng cho một loại project, hãy xác định Not applicable bằng policy có kiểm tra được, chẳng hạn project không có source thuộc ngôn ngữ đó. Không cho phép job tự khai Not applicable chỉ vì không tìm thấy report.

## 26. Cải thiện logging và observability

Log cần giúp phân biệt lỗi command, lỗi integration và trạng thái hợp lệ.

Mỗi stage nên ghi stage/job name và required/optional; trigger, branch, event và commit SHA; start/end time, duration và attempt number; command/tool version; exit code của process gốc; task/analysis ID; artifact path, size, digest và producer run; gate status raw và mapped status; lý do skip hoặc Not applicable; error category và correlation ID.

Không ghi secret, access token hoặc thông tin nhạy cảm. Nếu log có thể được chia sẻ với contributor bên ngoài, giới hạn đường dẫn tuyệt đối và dữ liệu môi trường.

Dashboard nên cảnh báo khi required job bị skip, khi không có gate result, khi tỷ lệ Unknown tăng hoặc khi check status không cập nhật theo thời gian dự kiến.

## 27. Ngăn tái diễn bằng regression tests cho pipeline

Sau khi sửa, thêm kiểm tra tự động để lỗi không quay lại.

- Required job bị skip thì summary không pass.
- Required command trả exit code khác 0 thì job fail.
- Shell pipeline có command đầu fail nhưng command cuối pass vẫn phải fail.
- Exception trong wrapper được truyền lên.
- Report thiếu/rỗng/sai commit bị từ chối.
- Scanner task Pending không được map thành pass.
- Gate Failed và API Unknown không được map thành pass.
- Check cũ của commit trước không thỏa PR head hiện tại.
- Optional check Not applicable hợp lệ không chặn pipeline.
- Required check bị Cancelled/Timed out tạo trạng thái incomplete/fail.

Có thể dùng mock API, test script và pipeline sandbox. Test không chỉ kiểm tra workflow YAML có đúng cú pháp; cần kiểm tra hành vi status mapping khi có lỗi thực tế.

## 28. Quản trị ngoại lệ và override

Đôi khi nhóm cần tiếp tục pipeline trong khi một hệ thống phụ trợ bị gián đoạn. Override chỉ được dùng khi policy cho phép và phải minh bạch.

Một exception record cần required check bị ảnh hưởng; lý do và bằng chứng sự cố; risk owner và approver; phạm vi commit/release được phép; biện pháp giảm thiểu thay thế; thời hạn hết hiệu lực; việc cần làm để khôi phục check; audit record và quyết định cuối.

Không biến override thành continue-on-error vĩnh viễn. Không dùng một ngoại lệ cho toàn repository nếu rủi ro chỉ liên quan tới một project hoặc release. Khi hết hạn, pipeline phải trở về policy bình thường.

## 29. Chỉ số theo dõi độ tin cậy của pipeline

| Chỉ số | Ý nghĩa |
|---|---|
| Required-check skip rate | Tỷ lệ required check bị skip |
| Unknown/pending rate | Tỷ lệ không có trạng thái cuối hợp lệ |
| False-pass incidents | Số lần pipeline báo pass khi required evidence thiếu/fail |
| Exit-code mismatch | Số lần process lỗi nhưng wrapper/job báo success |
| Artifact validation failure | Tỷ lệ artifact thiếu, sai digest hoặc sai commit |
| Gate polling timeout | Tỷ lệ không lấy được gate result trong ngân sách |
| Override rate | Tần suất dùng ngoại lệ |
| Stale-check rate | Check không thuộc head SHA hiện tại |
| Mean time to detect | Thời gian phát hiện false pass |
| Mean time to contain | Thời gian ngăn thêm merge/release bị ảnh hưởng |

Không tối ưu bằng cách chỉ giảm số lần job fail. Mục tiêu là giảm trạng thái không xác định và false pass, đồng thời giữ tỷ lệ false block ở mức có thể quản lý.

## 30. Ví dụ điều tra: scanner lỗi nhưng PR vẫn xanh

Giả sử PR thay đổi code Java. Scanner CLI upload analysis nhưng server trả lỗi xác thực khi đọc quality gate. Script ghi log cảnh báo rồi kết thúc với exit code 0. PR check được publish là success.

Điều tra:

1. Ghi nhận PR head SHA và run ID.
2. Mở job log, xác nhận scanner submit và gate retrieval là hai bước riêng.
3. Kiểm tra task ID; task chưa có gate result hợp lệ.
4. Xem response API: lỗi xác thực, không phải trạng thái Passed.
5. Tìm wrapper: exception bị catch để log nhưng không throw tiếp.
6. Kiểm tra branch protection: required check chỉ dựa trên wrapper job.
7. Xác định các PR khác dùng cùng wrapper trong khoảng thời gian ảnh hưởng.
8. Tạm chặn merge hoặc yêu cầu re-run analysis cho các commit còn liên quan.
9. Sửa wrapper để Unknown/API error trả trạng thái chặn.
10. Thêm test mock cho 401, timeout, Pending và gate Failed.
11. Triển khai, xác minh một PR pass thật và một PR lỗi giả lập đều được phân loại đúng.
12. Ghi lại incident, affected commits và bằng chứng xác minh.

Nguyên nhân gốc ở đây không phải scanner rule. Đó là lỗi status handling ở integration giữa scanner server và CI.

## 31. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách khắc phục |
|---|---|---|
| Coi skipped là passed | Check chưa chạy nhưng PR xanh | Expected-check manifest và Not applicable policy |
| Dùng `|| true` cho required scan | Che exit code | Truyền lỗi lên caller |
| Chỉ kiểm tra job đã kết thúc | Không biết job pass hay fail | Kiểm tra conclusion/status cụ thể |
| Pipeline shell không có pipefail | Lỗi command trước bị tee che | Bật pipefail và kiểm tra exit code |
| Chỉ kiểm tra `$?` sau lệnh log trong PowerShell | Mất exit code native process | Lưu `$LASTEXITCODE` ngay |
| Catch exception rồi tiếp tục | Lỗi không tới CI | Throw tiếp hoặc trả failure state |
| continue-on-error cho required check | Workflow vẫn xanh khi kiểm tra lỗi | Chỉ dùng cho advisory |
| Submit analysis xong coi là pass | Server chưa tính gate | Poll task và gate cuối |
| API Unknown được map thành success | Không có bằng chứng vẫn pass | Fail-closed với trạng thái không biết |
| Thiếu report nhưng scanner bỏ qua | Coverage/analysis không đầy đủ | Validate artifact trước import |
| Dùng artifact từ run trước | Evidence sai commit | Gắn run ID, SHA và digest |
| Required check sai tên/context | Branch protection không bảo vệ đúng | Kiểm tra check identity và head SHA |
| Retry vô hạn hoặc submit trùng | Tốn tài nguyên, đọc nhầm task | Retry có giới hạn và giữ task ID |
| Chỉ sửa workflow, không thêm regression test | Lỗi có thể tái diễn | Test fault injection và status mapping |

## 32. Checklist chẩn đoán và phòng ngừa false pass

### Điều kiện và trạng thái job

- [ ] Danh sách required checks được xác định theo event/branch/scope.
- [ ] Mọi required check đều có trạng thái cuối hợp lệ.
- [ ] Skipped chỉ được chấp nhận khi policy xác nhận Not applicable.
- [ ] Pending, Cancelled, Timed out và Unknown không bị coi là pass.
- [ ] Dependency giữa các job xử lý đúng skipped/failed.

### Command và script

- [ ] Exit code của command gốc được giữ nguyên.
- [ ] Shell pipeline xử lý đúng lỗi từ mọi command.
- [ ] Không dùng `|| true` cho required check.
- [ ] PowerShell kiểm tra `$LASTEXITCODE` ngay sau native command.
- [ ] Exception không bị catch rồi nuốt.
- [ ] Process nền được wait và kiểm tra kết quả.

### Scanner, report và gate

- [ ] Submit analysis được phân biệt với analysis completed.
- [ ] Task ID gắn với đúng commit và run.
- [ ] Pipeline đợi quality gate cuối.
- [ ] API error/unknown/missing field không được map thành pass.
- [ ] Required report tồn tại, parse được và thuộc đúng commit.
- [ ] Artifact digest/provenance được xác minh khi policy yêu cầu.

### PR protection và kiểm chứng

- [ ] Branch protection yêu cầu đúng check context.
- [ ] Check được publish cho đúng PR head SHA.
- [ ] Stale check không thỏa điều kiện merge.
- [ ] Có fault-injection tests cho skip, exit code, API error và timeout.
- [ ] Có log/audit đủ để truy nguyên.
- [ ] Override có owner, lý do, thời hạn và audit.

## 33. Nguyên tắc vận hành lâu dài

Một quality gate đáng tin cậy phải phản ánh bằng chứng đã thu thập, không chỉ trạng thái process kết thúc. Hãy giữ riêng các trạng thái Passed, Failed, Skipped, Not applicable, Pending, Cancelled, Timed out và Unknown; định nghĩa rõ required checks theo loại event và phạm vi thay đổi.

Khi điều tra false pass, lần theo trạng thái từ điều kiện job, command exit code, exception handling, artifact, scanner task, quality gate tới branch protection. Sửa tầng đầu tiên làm mất thông tin, sau đó thêm fault-injection test để chứng minh lỗi đã được ngăn. Theo dõi skip rate, Unknown, stale checks và false-pass incidents để phát hiện drift trong vận hành.

Fail-closed cho quyết định merge/release cần thiết khi thiếu bằng chứng bắt buộc. Những bước tùy chọn vẫn có thể được bỏ qua theo policy rõ ràng, có lý do và audit. Cách phân biệt này giữ pipeline vừa linh hoạt vừa không báo đạt sai.

## 34. Kết luận

Cổng vượt qua do bước bị bỏ qua hoặc lỗi bị nuốt là sự cố về tính toàn vẹn của trạng thái kiểm tra. Một job xanh không đủ chứng minh quality gate đạt; cần xác nhận mọi required check đã chạy, artifact đúng commit, scanner task hoàn tất và quality gate trả trạng thái Passed rõ ràng.

Hãy kiểm soát điều kiện skip, dependency giữa job, exit code shell, exception handling, continue-on-error, polling bất đồng bộ và status mapping. Khi thiếu report, API lỗi, task pending hoặc trạng thái unknown, không được tự suy diễn thành pass. Kết hợp log có thể truy nguyên, fault-injection tests, branch protection đúng check và quy trình override có audit để ngăn false pass tái diễn.
