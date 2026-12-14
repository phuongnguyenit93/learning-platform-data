# Phân biệt không phát hiện vấn đề với công cụ không chạy thành công

Một báo cáo security scan có `0 findings` không tự động có nghĩa là pipeline đã kiểm tra thành công và không phát hiện rủi ro. Con số đó có thể xuất hiện khi scanner thực sự hoàn tất trên toàn bộ phạm vi được yêu cầu, nhưng cũng có thể xuất hiện khi không có file nào được nhận diện, target bị bỏ qua, dữ liệu vulnerability không tải được, scanner chỉ chạy một phần, report không được tạo hoặc bước kiểm tra đã bị cấu hình để bỏ qua lỗi.

Pipeline cần phân biệt rõ **kết quả đánh giá bảo mật** với **trạng thái thực thi công cụ**. “Không phát hiện finding” là kết quả của một lần quét đã chạy trong phạm vi và điều kiện xác định. “Công cụ không chạy thành công” là trạng thái không đủ bằng chứng để kết luận. Khi scanner timeout, lỗi xác thực, không tải được database, không parse được đầu vào hoặc không xuất report, trạng thái phải là `ERROR`, `UNKNOWN` hay `PARTIAL` theo quy ước của hệ thống; không được chuyển thành `PASS` chỉ vì số finding bằng không.

Với `DEVSECOPS_PIPELINE_SECURITY`, mỗi security gate cần xác minh scanner thực sự chạy, đúng phiên bản, đúng target, đủ coverage, có dữ liệu phù hợp và tạo được kết quả có thể kiểm tra. Sau đó policy engine mới đánh giá findings để quyết định cho phép, cảnh báo hay chặn pipeline. Một kết quả scan không có finding chỉ có ý nghĩa trong giới hạn những gì công cụ đã kiểm tra.

## 1. Hai câu hỏi độc lập: công cụ có chạy đủ không và có phát hiện gì không

Khi đọc kết quả scanner, cần trả lời theo thứ tự:

1. **Execution:** scanner đã được gọi và kết thúc theo cách hợp lệ chưa?
2. **Coverage:** scanner có nhận đúng target, đọc được các định dạng cần thiết và kiểm tra đủ phạm vi không?
3. **Freshness:** rule set, vulnerability database, advisory feed hoặc policy data có đáp ứng yêu cầu thời điểm không?
4. **Evidence:** report có được tạo, parse, lưu và liên kết với đúng commit/artifact/resource không?
5. **Findings:** trong phạm vi đã kiểm tra, scanner phát hiện vấn đề nào?
6. **Decision:** theo policy, kết quả đó cho phép tiếp tục, cần review hay phải chặn?

Không nên gộp các câu hỏi trên thành một boolean `scan_passed`. Nếu scanner hoàn tất và trả về danh sách rỗng, ta có thể nói “không có finding được công cụ báo cáo trong phạm vi đã quét”. Nếu scanner không thể xác nhận phạm vi hoặc report, kết quả là chưa đủ bằng chứng, dù giao diện có hiển thị số `0`.

| Trạng thái thực thi | Kết quả finding | Cách diễn giải |
|---|---:|---|
| Hoàn tất, coverage đạt | 0 | Không phát hiện finding trong phạm vi đã quét |
| Hoàn tất, coverage đạt | Lớn hơn 0 | Có finding; cần áp dụng severity và policy |
| Hoàn tất một phần | 0 hoặc lớn hơn 0 | Chỉ có kết quả cho phần đã quét; phạm vi còn lại chưa được đánh giá |
| Lỗi/timeout/cancel | 0 hoặc không có report | Không có kết luận bảo mật hợp lệ |
| Bị bỏ qua/không có target | 0 hoặc không có report | Kiểm tra chưa diễn ra; không được coi là pass |
| Report không đọc được hoặc sai định dạng | Không xác định | Không thể xác minh kết quả scanner |

## 2. “Zero findings” có ý nghĩa trong một phạm vi cụ thể

Scanner không thể đánh giá mọi rủi ro của một hệ thống. SAST chỉ phân tích những ngôn ngữ, file và đường đi mà công cụ hỗ trợ; SCA chỉ nhận diện dependency mà nó phát hiện được; container scanner chỉ kiểm tra nội dung và metadata mà parser có thể đọc; IaC scanner chỉ đánh giá resource type và rule có trong phiên bản hiện tại.

Vì vậy, kết quả đúng nên được diễn đạt như sau:

> Scan SCA hoàn tất trên lockfile được nhận diện tại commit `...`, dùng scanner và advisory database phiên bản `...`; không phát hiện finding vượt phạm vi rule đã bật.

Không nên diễn đạt thành “repository không có dependency dễ bị tổn thương” nếu scanner không nhận diện mọi hệ sinh thái, không đọc được một số manifest hoặc không có dữ liệu advisory cập nhật.

Các giới hạn thường gặp:

- Scanner không hỗ trợ ngôn ngữ, package manager, IaC provider hoặc image format đang dùng.
- File bị loại khỏi scan do glob, ignore file, path filter hoặc cấu hình exclude.
- Repository con, submodule, generated source hoặc dependency vendored không được đưa vào phạm vi.
- Image layer, binary, archive hoặc file nén không được giải nén/parse.
- Scanner chạy trên tag hoặc artifact khác với digest thực tế phát hành.
- Một số rule bị tắt, severity bị lọc hoặc finding bị suppress.
- Advisory feed thiếu dữ liệu, cũ hoặc không truy cập được.

Một lần scan không finding chỉ đáng tin khi pipeline lưu lại target, phạm vi, cấu hình, phiên bản công cụ, dữ liệu và các giới hạn đã biết.

## 3. Mô hình trạng thái chuẩn cho scanner

Các công cụ có cách đặt exit code và status khác nhau. Pipeline nên chuẩn hóa chúng thành một mô hình nội bộ rõ ràng, đồng thời giữ lại raw exit code và thông tin gốc để điều tra.

Một mô hình tham khảo:

| Trạng thái chuẩn hóa | Ý nghĩa | Có được xem là scan hoàn tất? | Quyết định mặc định cho gate bắt buộc |
|---|---|---:|---|
| `COMPLETED_NO_FINDINGS` | Công cụ hoàn tất, coverage đạt, report hợp lệ, không có finding được báo cáo | Có | Có thể pass nếu các điều kiện policy khác đạt |
| `COMPLETED_WITH_FINDINGS` | Công cụ hoàn tất và có một hoặc nhiều finding | Có | Đánh giá severity, policy và ngoại lệ |
| `PARTIAL` | Chỉ một phần target/file/resource được kiểm tra | Không đầy đủ | Giữ hoặc chặn cho đến khi xử lý phần thiếu |
| `FAILED` | Công cụ kết thúc với lỗi thực thi hoặc lỗi hệ thống | Không | Fail closed theo policy |
| `TIMED_OUT` | Quá thời gian cho phép | Không | Fail closed hoặc retry có giới hạn; không pass |
| `CANCELLED` | Bị hủy trước khi hoàn tất | Không | Không có kết luận; xử lý như chưa hoàn tất |
| `SKIPPED` | Điều kiện workflow khiến bước không chạy | Không | Không được coi là pass nếu bước bắt buộc |
| `NO_TARGETS` | Không tìm thấy target phù hợp để quét | Không | Kiểm tra phạm vi; không tự coi là zero findings |
| `INVALID_REPORT` | Report thiếu, rỗng bất thường, sai schema hoặc không parse được | Không | Không có bằng chứng hợp lệ |
| `UNKNOWN` | Không đủ thông tin để phân loại kết quả | Không | Giữ trạng thái và yêu cầu điều tra |

Đây là các trạng thái nội bộ gợi ý, không phải enum chung của mọi scanner. Wrapper cần ánh xạ từ exit code, log, report và metadata của từng công cụ theo tài liệu phiên bản đang dùng. Không ánh xạ mọi exit code khác `0` thành lỗi thực thi: một số scanner dùng exit code riêng để báo finding vượt ngưỡng dù quá trình scan đã hoàn tất.

## 4. Phân biệt exit code báo finding với exit code báo lỗi

Nhiều scanner cho phép cấu hình exit code khi có finding. Ví dụ, công cụ có thể trả về `1` khi phát hiện vulnerability vượt severity đã đặt, nhưng vẫn tạo report đầy đủ và kết thúc scan bình thường. Ở chế độ khác, `1` có thể chỉ một lỗi tổng quát. Ý nghĩa phụ thuộc công cụ, phiên bản và tham số.

Do đó:

- Đọc tài liệu của đúng phiên bản scanner và cấu hình đang chạy.
- Ghi raw exit code, command, phiên bản và các option quan trọng.
- Phân biệt `scan completed with findings` với `scanner execution failed`.
- Parse report và metadata để xác định finding; không chỉ dựa vào exit code.
- Nếu report không hợp lệ hoặc không thể xác định trạng thái, trả `UNKNOWN`/`FAILED`.
- Không đổi mọi exit code thành `0` bằng `|| true` rồi báo gate pass.

Ví dụ, một wrapper có thể hiểu exit code `1` là “có finding” đối với một cấu hình đã được xác minh của tool A, nhưng phải hiểu `1` là lỗi đối với tool B. Bảng ánh xạ phải thuộc cấu hình của adapter tương ứng, không được dùng chung một quy tắc suy đoán cho tất cả công cụ.

## 5. Vì sao report rỗng không đủ để chứng minh scan thành công

Một report JSON có `results: []` hoặc SARIF có mảng `results` rỗng có thể là kết quả hợp lệ của một lần scan không finding. Nhưng mảng rỗng cũng có thể xuất hiện vì scanner không có target, tất cả file bị exclude, parser không nhận dạng được nội dung hoặc report được tạo từ một bước không thực thi scan.

Để xác nhận report rỗng là kết quả hợp lệ, cần kiểm tra cùng lúc:

- Process scanner đã thực thi và kết thúc theo trạng thái được tài liệu xác định.
- Report thuộc đúng run ID, commit, image digest hoặc resource snapshot.
- Report có metadata về tool/version và thời gian.
- Target count và file/resource count phù hợp với dự kiến.
- Không có parser error, skipped target hoặc unsupported format ngoài giới hạn cho phép.
- Advisory database/rule set được tải và có phiên bản/timestamp hợp lệ nếu loại scan cần dữ liệu đó.
- Report parse thành công theo schema và được lưu như artifact của run.

Không nên tự tạo một report “thành công, 0 findings” khi scanner không tạo được output. Nếu wrapper tạo summary, summary phải ghi rõ nguồn dữ liệu, raw status và trạng thái xác minh report.

## 6. Các nguyên nhân tạo ra số finding bằng không giả tạo

Số finding bằng không có thể là dấu hiệu đúng, nhưng cũng có thể do lỗi cấu hình hoặc thiếu dữ liệu. Các tình huống cần kiểm tra:

| Nguyên nhân | Biểu hiện | Cách xác minh |
|---|---|---|
| Không có target | Scanner báo 0 file/resource hoặc không có input | So sánh target count với inventory dự kiến |
| Sai working directory | Lệnh chạy ở thư mục không chứa source/manifest | Ghi working directory và kiểm tra path đầu vào |
| Glob không khớp | Pattern tìm file trả về danh sách rỗng | Ghi số file được chọn và test pattern |
| Ignore quá rộng | File quan trọng bị loại khỏi scan | Lưu ignore config, review diff và số file exclude |
| Parser không hỗ trợ | Có cảnh báo unsupported/parse error | Kiểm tra log, parser coverage và loại file |
| Database không tải được | Scanner dùng dữ liệu cũ hoặc không có advisory | Ghi database version, timestamp và lỗi update |
| Authentication lỗi | Registry/API trả 401/403 nhưng wrapper bỏ qua | Kiểm tra kết nối, quyền và log xác thực |
| Timeout | Scan bị dừng trước khi hoàn tất | Kiểm tra duration, timeout event và process status |
| Scan bị skip | Điều kiện workflow không chạy job | Kiểm tra job state và điều kiện `if`/rules |
| Report bị mất | Output path sai hoặc upload artifact thất bại | Kiểm tra file tồn tại, size, schema và upload status |
| Filter quá chặt | Chỉ hiển thị finding theo severity cao hoặc category hẹp | Lưu toàn bộ kết quả thô và cấu hình filter |
| Suppression rộng | Finding bị loại bởi baseline/ignore file | Review suppression, owner, phạm vi và expiry |

Một số scanner có thể tiếp tục với database cache cũ khi update service không khả dụng. Đây có thể là hành vi vận hành có chủ đích, nhưng gate cần biết dữ liệu cũ đến mức nào và policy có cho phép hay không. Không ghi `database_updated=true` chỉ vì bước update đã được gọi.

## 7. Kiểm tra coverage và số lượng target

Coverage không chỉ là tổng số file. Tùy scanner, coverage có thể được đo bằng file, package, dependency, resource, image layer, binary, endpoint hoặc rule đã chạy. Cần xác định đơn vị đo và kỳ vọng cho từng loại scan.

Ví dụ:

- SAST: số file source được phân tích, ngôn ngữ nhận diện, file bị exclude và parser error.
- SCA: số manifest/lockfile được nhận diện, số dependency trực tiếp/bắc cầu và hệ sinh thái được hỗ trợ.
- IaC: số template/resource type được phân tích, module chưa resolve và resource bị bỏ qua.
- Container: image digest, số layer, package database được nhận diện và file không parse được.
- Secret scan: số file/blob/commit được quét, phạm vi lịch sử Git và ignore pattern.
- DAST: base URL, endpoint/crawl count, authentication state và request bị giới hạn.

Không nên đặt một ngưỡng coverage chung cho mọi công cụ. Đặt baseline theo repository và loại scan, sau đó phát hiện thay đổi bất thường. Nếu một repository thường có 1.200 file source được SAST quét nhưng run mới chỉ nhận 3 file, kết quả không finding cần được giữ lại để điều tra thay vì pass.

## 8. Kiểm tra freshness của dữ liệu và rule set

Một scan có thể chạy hoàn tất nhưng dùng dữ liệu không còn phù hợp. SCA phụ thuộc advisory feed; image scanner có thể cần vulnerability database; IaC scanner dùng rule bundle; DAST phụ thuộc cấu hình test và target. `Execution=success` không đồng nghĩa `data=fresh`.

Metadata cần lưu:

- Scanner name và version.
- Rule bundle/database/feed version hoặc revision.
- Thời điểm cập nhật dữ liệu gần nhất.
- Thời điểm scan bắt đầu và kết thúc.
- Trạng thái update: success, cached, stale, unavailable hoặc not applicable.
- Policy version và severity threshold.
- Cấu hình source/target được dùng.

Policy có thể cho phép dùng cache trong một khoảng thời gian khi feed service gián đoạn, nhưng cần ngưỡng freshness rõ. Nếu dữ liệu vượt ngưỡng, trạng thái scan có thể là `COMPLETED` về thực thi nhưng `UNKNOWN` hoặc `STALE` về quyết định bảo mật. Giữ hai trường riêng giúp không làm sai lịch sử execution.

## 9. Phân biệt không có finding với không có dữ liệu để đánh giá

Một scanner có thể không tìm thấy dependency vì repository không có manifest được hỗ trợ, hoặc vì manifest không được nhận diện. Hai tình huống này không giống nhau.

Ví dụ:

- Repository được xác nhận chỉ chứa tài liệu và không có package/build artifact: có thể kết luận “không áp dụng” cho một số loại scan, nếu inventory xác nhận.
- Repository chứa `package-lock.json` nhưng SCA không parse được phiên bản lockfile: không thể kết luận không có vulnerability.
- Image không có package database: scanner có thể không nhận diện OS package; vẫn cần xem xét binary, language package và giới hạn parser.
- IaC scanner không hỗ trợ provider mới: các resource đó chưa được đánh giá.

Trạng thái `NOT_APPLICABLE` chỉ nên dùng khi policy xác nhận loại kiểm tra không áp dụng cho target, có bằng chứng inventory và lý do rõ. `NO_TARGETS` không tự động tương đương `NOT_APPLICABLE`; nó có thể là lỗi path hoặc selector.

## 10. Xử lý timeout, cancel và hết tài nguyên

Timeout thường xảy ra khi repository lớn, DAST crawl quá rộng, scanner thiếu tài nguyên hoặc service phụ thuộc phản hồi chậm. Khi process bị dừng trước khi hoàn tất, kết quả có thể chỉ chứa finding của phần đã quét.

Quy trình:

1. Ghi thời gian bắt đầu, timeout limit, thời gian thực tế và nguyên nhân dừng nếu biết.
2. Giữ report một phần nhưng đánh dấu `PARTIAL` hoặc `TIMED_OUT`.
3. Không dùng số finding hiện có làm kết luận cho toàn bộ target.
4. Retry có giới hạn khi lỗi có tính tạm thời; tránh vòng lặp vô hạn.
5. Điều chỉnh resource/time budget dựa trên dữ liệu đo được, không chỉ tăng timeout tùy tiện.
6. Chia scan theo module hoặc target khi có thể, rồi tổng hợp coverage.
7. Nếu vẫn không hoàn tất, chuyển finding vận hành cho owner và giữ gate theo policy.

Không dùng `timeout ... || true` hoặc hủy job rồi phát report rỗng. Nếu cần cho phép pipeline phát triển tiếp tục trong lúc scanner đang được khắc phục, hãy thể hiện trạng thái degraded/unknown và không cho promotion production vượt qua gate bắt buộc.

## 11. Xử lý lỗi xác thực, network và dịch vụ phụ thuộc

Scanner có thể cần token để đọc private registry, quyền truy cập cloud API, advisory service hoặc endpoint DAST. Nếu credential sai hoặc quyền thiếu, công cụ có thể quét được một phần dữ liệu public rồi bỏ qua phần private.

Kiểm tra:

- HTTP/API status và lỗi authentication/authorization.
- Registry/repository có truy cập được bằng đúng identity của job không.
- Token có đúng scope và còn hạn không.
- DNS, proxy, TLS certificate và network egress có hoạt động không.
- Scanner có fallback sang public source hoặc cache cũ không.
- Có target nào bị skip sau lỗi truy cập không.

Không ghi token hoặc secret vào log khi debug. Ghi identity, scope, endpoint và mã lỗi đã loại bỏ dữ liệu nhạy cảm. Nếu scanner chỉ đọc được một số registry/project, report phải phản ánh phạm vi thiếu.

## 12. Report phải có metadata đủ để kiểm chứng

Report nên được xem là bằng chứng của một lần scan. Nếu report chỉ có danh sách finding mà không có target, tool version hoặc execution status, người review khó biết nó có đáng tin hay không.

Metadata tối thiểu nên gồm:

- Run ID/job ID và trạng thái execution.
- Scanner name, version và command/config profile.
- Repository, commit, branch/ref hoặc artifact/resource digest.
- Target count, scanned count, skipped count và unsupported count nếu tool cung cấp.
- Thời gian bắt đầu/kết thúc và timeout/cancel indicator.
- Rule/database/feed version và freshness.
- Raw exit code và adapter mapping version.
- Report path, checksum, schema/version và parse status.
- Finding count theo severity/category.
- Suppression/exclusion summary và policy version.

Không phải scanner nào cũng xuất tất cả trường. Wrapper có thể bổ sung metadata từ CI job và inventory, nhưng không được tự suy ra rằng scanner đã kiểm tra target chỉ vì target được truyền vào command. Cần phân biệt `requested_targets` với `scanned_targets`.

## 13. Mẫu kết quả chuẩn hóa

Một wrapper nội bộ có thể tạo summary dạng JSON để policy engine xử lý nhất quán. Ví dụ dưới đây minh họa kết quả hoàn tất không có finding:

```json
{
  "schema_version": "1.0",
  "run_id": "ci-8421-job-sca",
  "tool": {
    "name": "example-sca",
    "version": "4.8.2"
  },
  "execution": {
    "status": "COMPLETED",
    "raw_exit_code": 0,
    "started_at": "2026-12-14T10:00:00Z",
    "finished_at": "2026-12-14T10:01:32Z"
  },
  "scope": {
    "repository": "team/service-api",
    "commit": "<commit-sha>",
    "requested_targets": 3,
    "scanned_targets": 3,
    "skipped_targets": 0,
    "unsupported_targets": 0
  },
  "data": {
    "database_version": "2026-12-14T08:00Z",
    "freshness": "CURRENT"
  },
  "report": {
    "path": "reports/sca.json",
    "parse_status": "VALID",
    "findings_total": 0
  },
  "decision": {
    "status": "COMPLETED_NO_FINDINGS",
    "policy_version": "sca-policy-12"
  }
}
```

Các giá trị run ID, commit và timestamp chỉ là dữ liệu minh họa. Schema nội bộ cần định nghĩa trường bắt buộc, kiểu dữ liệu, quy tắc timestamp và cách biểu diễn `null`. Không cho phép một job tự tạo summary rồi tự khẳng định `scanned_targets=3`; adapter phải đối chiếu metadata scanner hoặc log đáng tin cậy.

Ví dụ trạng thái lỗi:

```json
{
  "execution": {
    "status": "FAILED",
    "raw_exit_code": 2
  },
  "scope": {
    "requested_targets": 3,
    "scanned_targets": 0,
    "skipped_targets": 3
  },
  "report": {
    "parse_status": "MISSING",
    "findings_total": null
  },
  "decision": {
    "status": "UNKNOWN",
    "reason": "scanner could not access required registry"
  }
}
```

Khi không có report, `findings_total` nên là `null` hoặc trạng thái không xác định, không phải `0`. Số 0 có nghĩa report hợp lệ đã được đọc và không có finding trong phạm vi đó.

## 14. Tách trạng thái scanner khỏi quyết định policy

Scanner cung cấp quan sát; policy engine đưa ra quyết định. Một lần scan có thể `COMPLETED_WITH_FINDINGS`, nhưng policy vẫn cho phép tiếp tục nếu finding ở mức thấp và có ngoại lệ hợp lệ. Ngược lại, scan `COMPLETED_NO_FINDINGS` vẫn có thể không đủ điều kiện pass nếu coverage thấp, dữ liệu stale hoặc policy bắt buộc một scanner khác chưa chạy.

Mô hình hai tầng:

| Execution/evidence state | Policy decision | Ý nghĩa |
|---|---|---|
| Completed, zero findings, coverage/freshness đạt | `ALLOW` | Không có finding theo scan và policy chấp nhận bằng chứng |
| Completed, findings | `DENY` | Finding vi phạm ngưỡng hoặc policy |
| Completed, findings | `ALLOW_WITH_EXCEPTION` | Ngoại lệ có phạm vi và thời hạn hợp lệ |
| Completed, zero findings nhưng coverage thiếu | `HOLD` | Chưa đủ phạm vi để kết luận |
| Failed/timeout/no report | `HOLD` hoặc `DENY` | Không có kết quả đáng tin |
| Skipped nhưng scan là bắt buộc | `DENY` | Gate bắt buộc chưa được thực hiện |
| Not applicable đã được policy xác nhận | `ALLOW` hoặc `NOT_REQUIRED` | Scan không áp dụng và có bằng chứng hỗ trợ |

Không dùng `PASS` cho mọi trường hợp policy cho phép tiếp tục. Nếu finding được chấp nhận theo ngoại lệ, lưu rõ `ALLOW_WITH_EXCEPTION`; điều này giúp audit không hiểu nhầm rằng scanner không tìm thấy vấn đề.

## 15. Đặt gate trong CI/CD và xử lý `continue-on-error`

Một số nền tảng CI cho phép job thất bại nhưng pipeline vẫn tiếp tục, hoặc cho phép đánh dấu step là optional. Cơ chế này hữu ích cho scan thử nghiệm, nhưng nguy hiểm nếu được dùng cho gate bắt buộc mà không có trạng thái phụ.

Quy tắc:

- Xác định scan nào là bắt buộc cho merge, publication và deployment.
- Không đặt `allow_failure`, `continue-on-error` hoặc tương đương cho gate bắt buộc nếu không có cơ chế giữ trạng thái `UNKNOWN` và chặn release sau đó.
- Nếu scan không bắt buộc trong pull request, không được tái sử dụng kết quả “skipped” như bằng chứng cho production.
- Job downstream phải kiểm tra execution status và report artifact, không chỉ kiểm tra pipeline có màu xanh.
- Kết quả gate phải được phát hành bởi thành phần được tin cậy, không dựa vào biến do job không tin cậy ghi.
- Retry chỉ áp dụng lỗi tạm thời, có giới hạn và giữ lịch sử lần thử.

Ví dụ YAML giả định:

```yaml
security_scan:
  script:
    - run_scanner --report reports/scan.json
    - normalize_scan_result reports/scan.json > reports/scan-summary.json
  artifacts:
    when: always
    paths:
      - reports/scan.json
      - reports/scan-summary.json

release_gate:
  needs: [security_scan]
  script:
    - verify_scan_execution_and_coverage reports/scan-summary.json
    - evaluate_security_policy reports/scan-summary.json
    - publish_by_digest
```

Đây là pseudocode; tên field và hành vi artifact phụ thuộc CI provider. `when: always` chỉ giúp thu thập report khi job kết thúc; nó không biến lỗi scan thành pass. Release gate phải kiểm tra status bên trong report và chặn nếu report thiếu hoặc không hợp lệ.

## 16. Xử lý exit code bằng adapter có hiểu biết về công cụ

Một adapter tốt có nhiệm vụ chuyển kết quả riêng của scanner sang schema chuẩn. Adapter cần biết version, command options và exit-code contract. Không nên viết một shell wrapper chung kiểu “exit 0 là pass, khác 0 là error” cho mọi scanner, cũng không nên bỏ qua exit code để pipeline không đỏ.

Logic khái quát:

```text
result = execute(scanner_command)
raw_code = result.exit_code
report = locate_report(expected_path)

if result.timed_out:
    execution_status = TIMED_OUT
elif result.cancelled:
    execution_status = CANCELLED
elif not report.exists:
    execution_status = FAILED
elif not parse_with_expected_schema(report):
    execution_status = INVALID_REPORT
elif adapter_maps_code_to_completed_with_findings(raw_code, tool_version, config):
    execution_status = COMPLETED
elif adapter_maps_code_to_completed_no_findings(raw_code, tool_version, config):
    execution_status = COMPLETED
else:
    execution_status = FAILED

if execution_status == COMPLETED:
    verify_scope_and_coverage(report, scanner_logs, expected_inventory)
    findings = parse_findings(report)
    decision = evaluate_policy(findings, coverage, freshness)
else:
    decision = HOLD_OR_DENY
```

Hàm ánh xạ exit code cần được triển khai riêng theo scanner và version. Nếu công cụ trả exit code “finding threshold exceeded” nhưng report hợp lệ, execution có thể hoàn tất trong khi policy decision là deny. Nếu exit code báo parser hoặc authentication error, không được hiểu thành completed.

## 17. Phân biệt scan thất bại với scan phát hiện lỗi bảo mật

Hai loại lỗi có cách xử lý khác nhau:

- **Security finding:** scanner hoàn tất và phát hiện vấn đề trong target. Cần triage, sửa hoặc xử lý ngoại lệ.
- **Execution failure:** scanner không thể đánh giá target đầy đủ. Cần sửa môi trường/tool/config và chạy lại.

Ví dụ:

| Tình huống | Loại | Hướng xử lý |
|---|---|---|
| SCA tìm thấy dependency có CVE vượt ngưỡng | Security finding | Chặn theo policy, nâng cấp hoặc ngoại lệ có kiểm soát |
| SCA không tải được advisory database | Execution/data failure | Giữ gate, khôi phục dữ liệu hoặc retry có giới hạn |
| IaC scan phát hiện storage public | Security finding | Sửa policy/resource và quét lại |
| IaC parser không đọc được module | Coverage/execution failure | Hỗ trợ module, bổ sung parser hoặc đánh giá thủ công có kiểm soát |
| Container scan không truy cập được private registry | Execution/access failure | Sửa credential/network, không kết luận zero findings |
| DAST tìm thấy endpoint có lỗi xác thực | Security finding | Điều tra và khắc phục |
| DAST không đăng nhập được target | Execution/coverage failure | Sửa test identity hoặc cấu hình target rồi chạy lại |

Không mở ticket vulnerability cho mọi lỗi scanner, nhưng cũng không đóng gate bằng cách gắn nhãn “false positive”. Tạo loại incident/operational finding riêng để có owner và thời hạn xử lý.

## 18. Retry an toàn và tránh che giấu lỗi

Retry có ích khi scanner gặp lỗi tạm thời như registry timeout hoặc dịch vụ advisory gián đoạn. Tuy nhiên, retry có thể che giấu lỗi cấu hình nếu wrapper chỉ giữ kết quả cuối cùng và bỏ lịch sử lần đầu.

Thiết kế retry:

- Chỉ retry các lỗi được xác định là tạm thời.
- Giới hạn số lần và thời gian tổng.
- Lưu trạng thái, exit code, thời gian và lỗi của từng attempt.
- Không thay đổi target, severity hoặc policy giữa các attempt mà không ghi nhận.
- Không coi một lần retry thành công là bằng chứng cho target khác hoặc commit khác.
- Nếu tất cả lần thử thất bại, trạng thái cuối là `FAILED`/`UNKNOWN`, không phải zero findings.
- Nếu lần đầu tạo report một phần, không trộn report các attempt thành một kết quả hoàn tất trừ khi adapter có quy tắc hợp nhất rõ.

Ví dụ: lần đầu scan image digest `D1` timeout, lần hai pipeline resolve tag mutable thành digest `D2` rồi scan thành công. Không được gắn kết quả `D2` vào release record của `D1`. Mỗi attempt phải giữ digest target riêng.

## 19. Scan một phần và tổng hợp nhiều scanner

Một pipeline có thể chạy SAST, SCA, secret scan, IaC scan, image scan và DAST. Một số scanner hoàn tất, số khác lỗi. Không nên lấy số finding của scanner thành công rồi báo toàn bộ security scan pass.

Tổng hợp cần lưu trạng thái từng scanner:

| Scanner | Execution | Coverage | Findings | Gate |
|---|---|---|---:|---|
| SAST | Completed | Đạt | 0 | Allow candidate |
| SCA | Completed | Đạt | 2 | Deny theo severity policy |
| Secret scan | Completed | Đạt | 0 | Allow candidate |
| IaC scan | Partial | Thiếu module | 0 | Hold |
| Image scan | Failed | Không xác định | null | Hold |

Kết quả tổng hợp phải thể hiện `DENY` nếu có finding chặn; `HOLD/UNKNOWN` nếu thiếu một kiểm tra bắt buộc; chỉ `ALLOW` khi tất cả gate bắt buộc hoàn tất, coverage/freshness đạt và policy không còn finding chặn. Một scanner optional bị skip có thể được ghi `NOT_REQUIRED` theo policy, nhưng phải giữ trạng thái riêng.

Không cộng finding từ các report không cùng target hoặc digest. Ví dụ, SCA report của commit mới và image scan của image từ commit cũ không tạo thành một bộ bằng chứng cho cùng release.

## 20. Kiểm tra report artifact và tính toàn vẹn của bằng chứng

Report scanner là đầu vào cho policy engine; nếu report bị thay, thiếu hoặc ghép nhầm, quyết định gate có thể sai. Cần bảo vệ report theo cách tương tự artifact khác.

Biện pháp:

- Tạo report trong job scanner và lưu bằng cơ chế artifact của CI có quyền truy cập giới hạn.
- Gắn report với run ID, commit, target digest/resource và tool version.
- Tính digest report hoặc ký/attest report khi mức assurance yêu cầu.
- Không để job untrusted sửa report sau khi scanner kết thúc.
- Parse theo schema/version được hỗ trợ; từ chối file bị cắt cụt hoặc sai cấu trúc.
- Lưu raw output/log có kiểm soát để hỗ trợ điều tra, đồng thời lọc secret.
- Release controller lấy report từ artifact store/control plane tin cậy, không lấy summary do workspace release job tự tạo.

Một report có chữ ký vẫn có thể chứa kết quả sai nếu scanner bị cấu hình sai hoặc bị xâm nhập. Chữ ký bảo vệ tính toàn vẹn và nguồn phát hành report; cần bảo vệ scanner, policy và dữ liệu đầu vào riêng.

## 21. Suppression và baseline có thể làm zero findings sai lệch

Suppression được dùng để loại finding đã xác minh là false positive hoặc được chấp nhận theo ngoại lệ. Nếu suppression quá rộng hoặc không có thời hạn, report có thể hiển thị zero findings dù vấn đề vẫn tồn tại.

Quản lý suppression:

- Ghi finding/rule ID, resource/path, lý do và người phê duyệt.
- Giới hạn phạm vi theo repository, file, image digest hoặc resource cụ thể.
- Đặt thời hạn và owner chịu trách nhiệm rà soát.
- Không dùng wildcard toàn repository nếu chỉ một finding cần miễn.
- Lưu cả raw finding trước suppression và kết quả sau suppression.
- Audit mọi thay đổi suppression và baseline.
- Kiểm tra suppression có còn phù hợp khi code/resource/digest thay đổi.

Report nên phân biệt `findings_raw`, `findings_suppressed` và `findings_effective`. Nếu giao diện chỉ hiển thị effective count bằng 0, reviewer vẫn cần biết có finding nào đã bị miễn và vì sao.

## 22. Phân biệt “không áp dụng” với “không chạy”

Một số loại scan có thể không cần cho một repository hoặc artifact. Ví dụ, một repository chỉ chứa tài liệu có thể không cần image scan; một artifact không triển khai vào Kubernetes không cần kiểm tra Pod manifest. Tuy nhiên, quyết định `NOT_APPLICABLE` phải có căn cứ.

Yêu cầu cho `NOT_APPLICABLE`:

- Có inventory hoặc metadata chứng minh target không thuộc loại cần scan.
- Có policy định nghĩa điều kiện không áp dụng.
- Có owner hoặc adapter xác nhận quyết định.
- Ghi lý do, policy version và thời điểm.
- Khi repository/artifact thay đổi loại hoặc thêm target, đánh giá lại.

`SKIPPED` chỉ nói rằng job không chạy. Nó không phải `NOT_APPLICABLE`. Một job bị skip do điều kiện branch, lỗi dependency hoặc cấu hình workflow sai vẫn là scan chưa được thực hiện. Không dùng `if: false` hoặc path filter làm cho gate bắt buộc biến mất mà không có policy thay thế.

## 23. Thiết kế dashboard không gây hiểu nhầm

Dashboard thường rút gọn kết quả thành màu xanh, đỏ hoặc số finding. Nếu chỉ hiển thị `0`, người dùng có thể hiểu rằng mọi thứ đã được quét và an toàn.

Dashboard nên thể hiện ít nhất:

- Execution status: completed, partial, failed, timed out, skipped.
- Finding status: zero, findings present hoặc unknown.
- Coverage: requested/scanned/skipped/unsupported target.
- Data freshness: current, stale, unavailable hoặc not applicable.
- Evidence status: report valid/missing/invalid.
- Policy decision: allow, deny, hold, allow with exception hoặc not required.
- Commit, artifact digest, resource/environment và run ID.
- Link đến report và log có kiểm soát truy cập.

Ví dụ cách hiển thị:

| Hiển thị | Ý nghĩa chính xác |
|---|---|
| `0 findings · scan complete · coverage 100%` | Không có finding trong phạm vi đã quét, các điều kiện thực thi/coverage đạt |
| `0 findings · partial scan · 2 targets skipped` | Có kết quả rỗng cho phần đã quét nhưng chưa đủ để pass |
| `findings: unknown · scanner timeout` | Không có kết luận về finding |
| `not required · policy reason recorded` | Scan được xác định không áp dụng theo policy |
| `3 findings · 1 blocking` | Scan hoàn tất, policy cần chặn do finding blocking |

Không tô xanh một job chỉ vì process wrapper kết thúc exit code `0` nếu report thiếu hoặc status scanner không hợp lệ. Màu xanh phải phản ánh policy decision cuối cùng và trạng thái bằng chứng.

## 24. Ví dụ xử lý kết quả scan trong pipeline

Pseudocode sau minh họa việc tách execution khỏi policy:

```text
scan_result = run_adapter(scanner, target, config)

if scan_result.execution_status != COMPLETED:
    record_operational_failure(scan_result)
    block_or_hold_required_gate()
else:
    assert scan_result.report_parse_status == VALID
    assert scan_result.target_identity == expected_target
    assert scan_result.coverage meets policy.minimum_coverage
    assert scan_result.data_freshness meets policy.freshness

    if scan_result.findings violate policy:
        record_security_findings(scan_result)
        deny_gate()
    else:
        record_no_findings_with_scope(scan_result)
        allow_candidate_if_all_other_gates_pass()
```

Đây là logic mô tả, không phải code thực thi. Điều kiện `COMPLETED` phải được xác định bằng adapter của scanner; coverage và freshness cần có đơn vị đo cùng ngưỡng cụ thể. Nếu một trường không có sẵn, trạng thái phải là unknown hoặc policy exception được ghi nhận, không tự mặc định là đạt.

## 25. Ví dụ shell: giữ exit code, report và trạng thái riêng

Một wrapper shell cần giữ exit code gốc và kiểm tra report trước khi chuyển kết quả. Đoạn sau chỉ là mẫu cấu trúc; phần ánh xạ exit code phải thay bằng logic đã kiểm chứng cho scanner đang dùng:

```sh
#!/bin/sh
set -u

report="reports/scan.json"
log="reports/scanner.log"
mkdir -p reports
rm -f "$report"

scanner --input . --format json --output "$report" >"$log" 2>&1
raw_exit=$?

if [ ! -s "$report" ]; then
  echo "scan status=FAILED reason=missing_or_empty_report exit=$raw_exit" >&2
  exit 2
fi

if ! validate_scanner_report "$report"; then
  echo "scan status=INVALID_REPORT exit=$raw_exit" >&2
  exit 2
fi

# Adapter-specific logic must classify raw_exit as completed-with-findings,
# completed-without-findings, or execution failure.
classify_scanner_result "$raw_exit" "$report" "$log"
```

Không dùng nguyên mẫu này nếu scanner có quy tắc exit code khác hoặc có thể tạo report rỗng hợp lệ. Hàm `validate_scanner_report` và `classify_scanner_result` phải được triển khai theo schema và tài liệu của công cụ cụ thể. Xóa report cũ trước khi chạy giúp tránh nhầm output từ lần chạy trước với output của run hiện tại.

## 26. Tránh dùng artifact report cũ

Một lỗi phổ biến là scanner thất bại nhưng pipeline vẫn upload report từ lần chạy trước còn sót trong workspace. Job downstream thấy file tồn tại và đánh giá nhầm là scan mới đã thành công.

Biện pháp:

- Dùng workspace mới hoặc xóa output path trước mỗi run.
- Đặt report trong thư mục gắn với run ID/attempt ID.
- Ghi timestamp và target identity trong metadata.
- Kiểm tra report được tạo sau thời điểm bắt đầu run hiện tại.
- Kiểm tra checksum, schema và số target.
- Không lấy report từ cache hoặc workspace job khác nếu không có producer identity và integrity evidence.
- Khi retry, giữ report theo attempt; chỉ chọn attempt hoàn tất hợp lệ theo policy.

Nếu CI provider tự quản lý artifact, xác nhận artifact reference thuộc đúng job attempt. Không dùng một tên artifact chung được ghi đè mà không lưu version hoặc run ID.

## 27. Kiểm soát thay đổi cấu hình scanner

Các option như `--severity`, `--ignore-unfixed`, `--skip-dirs`, `--exclude`, `--offline-scan`, `--timeout` và target selector có thể làm thay đổi phạm vi hoặc cách báo cáo. Nếu thay đổi chúng mà không review, zero findings có thể chỉ phản ánh filter mới.

Quản lý cấu hình:

- Lưu config scanner trong repository được bảo vệ hoặc policy service.
- Review mọi thay đổi filter, ignore, severity và target selection.
- Ghi cấu hình hiệu lực/hash của config vào report metadata.
- Không cho pull request không tin cậy thay đổi config gate cho chính pull request đó.
- So sánh coverage/finding count với baseline để phát hiện giảm bất thường.
- Tách config thử nghiệm khỏi config release/production.
- Version hóa adapter và mapping exit code.

Khi nâng cấp scanner, cần kiểm tra thay đổi schema report, parser behavior, exit code và rule coverage. Không giả định phiên bản mới có cùng semantics với phiên bản trước.

## 28. Ứng phó khi phát hiện pipeline báo zero findings sai

Nếu phát hiện scanner đã lỗi hoặc bỏ qua target nhưng pipeline vẫn báo pass, hãy coi đây là lỗi kiểm soát của quy trình. Phạm vi đánh giá phụ thuộc loại scan và artifact đã đi qua gate.

Các bước:

1. Dừng promotion/deployment tiếp theo qua gate bị ảnh hưởng.
2. Xác định run ID, commit, artifact digest, scanner/version, config và policy version.
3. Kiểm tra raw log, exit code, report, target count, parser error và database freshness.
4. Xác định khoảng thời gian và các release đã dùng kết quả pass sai.
5. Chạy lại scan đúng target/digest với cấu hình đã xác minh.
6. Đánh giá finding mới và quyết định quarantine, rebuild, patch hoặc deploy correction.
7. Sửa adapter, timeout, credential, selector, artifact handling hoặc gate logic.
8. Thêm regression test để mô phỏng lỗi và chứng minh gate từ chối trạng thái unknown.
9. Lưu incident record và thông báo cho owner theo quy trình nội bộ.

Nếu scan SCA bỏ qua private registry, cần đánh giá dependency có thể đã được kéo từ nguồn không kiểm soát. Nếu IaC scan không parse được module, cần xác định resource nào đã được apply. Nếu image scan dùng database cũ, đánh giá lại các digest đã publish trong khoảng thời gian đó.

## 29. Chỉ số vận hành để phát hiện chất lượng scan suy giảm

Theo dõi số finding là chưa đủ. Một scanner có thể báo ít finding hơn vì coverage giảm hoặc database lỗi. Các chỉ số hữu ích:

- Tỷ lệ scan bắt buộc hoàn tất thành công.
- Tỷ lệ run có report hợp lệ và được lưu.
- Tỷ lệ target được quét so với target được yêu cầu.
- Số target unsupported, skipped, parse error và timeout.
- Tuổi trung bình của vulnerability database/rule bundle.
- Tỷ lệ run có trạng thái unknown/error nhưng pipeline vẫn tiếp tục.
- Tỷ lệ report có target identity và commit/digest hợp lệ.
- Thay đổi bất thường về file/resource count hoặc finding count.
- Số lần retry và tỷ lệ thành công theo nguyên nhân.
- Thời gian xử lý lỗi scanner và thời gian khôi phục gate.

Đặt cảnh báo khi coverage giảm đột ngột, database vượt freshness limit hoặc tỷ lệ scan completed giảm. Không đặt mục tiêu “zero findings” như KPI duy nhất; điều đó có thể khuyến khích suppression hoặc thu hẹp phạm vi thay vì cải thiện bảo mật.

## 30. Checklist trước khi chấp nhận kết quả không có finding

Trước khi đánh dấu một scan là `COMPLETED_NO_FINDINGS`, hãy xác nhận:

- [ ] Scanner thực sự được thực thi trong run/attempt hiện tại.
- [ ] Process kết thúc theo trạng thái được tài liệu của đúng phiên bản định nghĩa là hoàn tất.
- [ ] Raw exit code được lưu và ánh xạ qua adapter của đúng công cụ.
- [ ] Report được tạo trong run hiện tại, tồn tại, parse được và đúng schema.
- [ ] Report gắn với đúng repository/commit, artifact digest hoặc resource snapshot.
- [ ] Số target được yêu cầu và số target được quét khớp với inventory/baseline.
- [ ] Không có target quan trọng bị skipped, unsupported hoặc parser error ngoài ngưỡng policy.
- [ ] Rule set, database/advisory feed và policy version được ghi lại và còn đủ mới.
- [ ] Severity/filter/ignore/suppression không làm mất finding ngoài ý muốn.
- [ ] Không có timeout, cancellation, authentication hoặc network error chưa xử lý.
- [ ] Không tái sử dụng report cũ hoặc report của attempt/commit/digest khác.
- [ ] Raw finding và suppressed finding được phân biệt.
- [ ] Decision policy được lưu riêng với execution status.
- [ ] Các scanner bắt buộc khác cũng hoàn tất; không suy rộng kết quả của một scanner cho toàn bộ pipeline.
- [ ] Gate downstream từ chối `FAILED`, `PARTIAL`, `SKIPPED`, `NO_TARGETS`, `INVALID_REPORT` và `UNKNOWN` khi kiểm tra là bắt buộc.

## 31. Nguyên tắc áp dụng

Chỉ nói “không phát hiện vấn đề” khi scanner đã hoàn tất, report hợp lệ, đúng target, coverage đạt và dữ liệu/rule set đáp ứng policy. Nếu công cụ timeout, lỗi xác thực, thiếu database, không parse được đầu vào, không có target hoặc report không hợp lệ, kết quả là chưa đủ bằng chứng; không được biến số finding bằng không thành trạng thái pass.

Giữ riêng execution status, coverage, freshness, findings và policy decision. Chuẩn hóa exit code theo từng scanner/version, bảo vệ report theo run ID và digest, lưu cả raw status lẫn trạng thái đã ánh xạ. Khi có scan một phần hoặc lỗi vận hành, giữ gate bắt buộc ở trạng thái hold/deny, retry có giới hạn và điều tra nguyên nhân. Cách làm này ngăn pipeline phát hành một artifact chỉ vì scanner đã im lặng hoặc không chạy được.
