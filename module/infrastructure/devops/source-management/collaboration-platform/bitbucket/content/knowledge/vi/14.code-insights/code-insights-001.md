# Vai trò của Code Insights trong quyết định rà soát mã trên Bitbucket Cloud

> **Chương:** Code Insights  
> **Module:** `COLLABORATION_BITBUCKET` — học cộng tác phát triển trên Bitbucket qua workspace, repository Git, phân quyền, nhánh, pull request (PR), code review, merge checks, Bitbucket Pipelines, webhook, runner và bảo mật.  
> **Phạm vi:** **Bitbucket Cloud**. Bài tập trung vào cách reviewer sử dụng **Code Insights** để đánh giá thay đổi mã và quyết định **approve, request changes hoặc tiếp tục điều tra**, không coi báo cáo tự động là người thay thế quyết định review. Tên repository, số liệu và kết quả phân tích trong ví dụ đều giả định.

Một pull request sửa phần tính tiền đã qua unit test và người viết khẳng định “chỉ đổi ba dòng”. Reviewer mở PR lại thấy báo cáo quét bảo mật có một phát hiện mức **HIGH** tại tệp đang sửa và báo cáo coverage cho thấy những nhánh xử lý lỗi mới chưa được kiểm thử. Nếu chỉ xem commit diff hoặc chỉ nhìn trạng thái build xanh, reviewer có thể bỏ sót rủi ro. Nhưng nếu vội xem mọi cảnh báo tự động là lỗi chắc chắn, nhóm có thể chặn những sửa đổi hợp lệ vì false positive.

**Code Insights** được tạo ra để đưa **kết quả phân tích kỹ thuật có cấu trúc** đến gần diff và cuộc thảo luận pull request: báo cáo chất lượng, kiểm thử, coverage, bảo mật, thông tin artifact và các phát hiện gắn với file/dòng. Giá trị lớn nhất của nó là cung cấp **bằng chứng có thể kiểm tra và đối thoại**, giúp reviewer đưa ra quyết định hợp lý hơn.

## 1. Mục tiêu học tập

Sau khi học, bạn có thể:

1. Giải thích Code Insights hỗ trợ hoạt động **code review** của nhóm bằng cách nào, và vì sao nó không phải công cụ tự thay reviewer.
2. Phân biệt **report**, **annotation**, **metric**, **build status** và **merge check** trong Bitbucket Cloud.
3. Xác định nguồn, commit SHA, trạng thái `PASSED`/`FAILED`/`PENDING` và độ tin cậy của một báo cáo.
4. Xem báo cáo và annotation trong **pull request**, **diff view** và trang **Pipelines**.
5. Đánh giá kết quả security scanning, static analysis, test và coverage theo mức độ rủi ro, phạm vi thay đổi và khả năng tác động.
6. Phân biệt dữ liệu phân tích mang tính **tư vấn** với chính sách **thực thi chặn merge** bằng các cơ chế riêng.
7. Đề xuất phản hồi review có căn cứ; xử lý false positive, findings cũ, kết quả thiếu hoặc report gắn nhầm commit.
8. Mô tả cơ chế tích hợp Code Insights bằng Bitbucket Pipelines, công cụ bên ngoài và Reports REST API.
9. Hoàn thành checklist quyết định **Approve / Request changes / Chờ thêm bằng chứng** cho một PR mẫu.

**Điều kiện thực hành:** Có tài khoản Bitbucket Cloud được phép xem một repository và ít nhất một PR hoặc pipeline. Muốn xuất hiện báo cáo Code Insights cần có một **pipe/integration** hoặc dịch vụ tạo report qua API. Một repository mới chưa cấu hình integration có thể không có mục report nào để xem; việc thiếu report cần được xác minh thay vì suy đoán đã đạt kiểm thử.

## 2. Code Insights ở đâu trong vòng đời PR?

Một quy trình rà soát mã chuẩn gồm nhiều lớp bằng chứng:

```text
Developer tạo commit trên feature branch
                   │
                   ▼
       Push commit vào Bitbucket
                   │
                   ├────────► Bitbucket Pipelines / CI ngoài
                   │                    │
                   │             Chạy test, lint, scanner
                   │                    │
                   │            ┌───────┴────────────┐
                   │            ▼                    ▼
                   │       Build status         Code Insights
                   │       Success/Fail       Reports/Annotations
                   │            │                    │
                   └────────────┴────────────────────┘
                                     │
                                     ▼
                         PR: diff + review + checks
                                     │
                                     ▼
                         Reviewer đọc bằng chứng
                                     │
                 ┌───────────────────┼───────────────────┐
                 ▼                   ▼                   ▼
              Approve          Request changes      Điều tra thêm
                                     │
                                     ▼
                           Code/CI được sửa và chạy lại
                                     │
                                     ▼
                          Merge theo quyền và chính sách
```

**Code Insights nằm ở đoạn “đọc bằng chứng”, không phải ở đoạn “tự quyết định merge”.** Công cụ phân tích cung cấp tín hiệu để con người đánh giá; branch permissions và merge checks quyết định ai được merge và điều kiện kỹ thuật nào được thực thi.

### 2.1. Giá trị đối với từng vai trò

| Vai trò | Câu hỏi cần trả lời | Code Insights giúp gì? |
| --- | --- | --- |
| **PR author** | Sửa gì trước khi yêu cầu review? | Thấy finding, đường dẫn file, mức severity và metric cần cải thiện |
| **Reviewer** | Thay đổi có an toàn, đủ test và duy trì chất lượng không? | Đọc báo cáo tổng quan rồi đối chiếu annotation với diff |
| **Maintainer** | Có nên chấp nhận rủi ro còn lại? | So sánh ảnh hưởng, findings cũ/mới, rủi ro và bằng chứng khắc phục |
| **Security reviewer** | Có lỗ hổng mới hoặc secret bị lộ không? | Sử dụng cảnh báo scanner như chỉ dấu để điều tra chuyên sâu |
| **QA** | Có đủ bằng chứng test cho nhánh lỗi và hồi quy? | So sánh kết quả test, coverage, link tới lần chạy |
| **Release manager** | Có đủ bằng chứng để tiếp tục quy trình phát hành? | Nhìn sự nhất quán của report, build status và policy hiện hành |

Tùy loại scanner, report có thể chỉ là tóm tắt và liên kết đến trang chi tiết của nhà cung cấp. Reviewer cần biết **ai tạo kết quả, bằng phiên bản công cụ nào và dựa trên commit nào**.

## 3. Ba đối tượng cốt lõi: report, annotation và metric

### 3.1. Report — báo cáo tổng quan cho commit

Một **Code Insights report** là kết quả phân tích được gắn với **một commit Git xác định**. Nó có thể chứa tiêu đề, chi tiết, loại báo cáo, đơn vị tạo, trạng thái, liên kết nguồn và các chỉ số.

Ví dụ giả định:

```text
Repository: commerce-team/payment-api
Commit SHA: abcdef1234...
Reporter: SecurityScanner-CI
Report: Dependency vulnerability scan
Type: SECURITY
Result: FAILED
Details: Found one HIGH-severity finding in the changed dependency
Link: https://security.example.test/runs/271
```

**Điểm chính:** Report không phải một comment chung cho mọi commit hay nhãn trạng thái vĩnh viễn của PR. Kết quả gắn với **commit**; sau khi developer push commit mới, cần kiểm tra phân tích đã được chạy và xuất bản cho **SHA mới nhất** hay chưa.

### 3.2. Annotation — phát hiện chi tiết tại file hoặc dòng

**Annotation** là một finding thuộc về **một report**. Nó có thể trỏ tới đường dẫn file và số dòng hoặc tồn tại dưới dạng phát hiện không gắn được chính xác với một dòng.

Ví dụ:

```text
Report: Dependency vulnerability scan
Annotation type: VULNERABILITY
Severity: HIGH
File: src/payment/validate.ts
Line: 42
Summary: Untrusted value used without validating expected format
```

Khi annotation liên quan đến vùng mã đang review, reviewer có thể thấy nó ngay trên diff. Nhờ vậy cuộc thảo luận gắn với **thay đổi cụ thể**, thay vì phải tự tìm dòng lỗi trong log dài.

**Không phải annotation nào cũng hiện bên cạnh dòng.** Đường dẫn/số dòng có thể không còn khớp với diff được hiển thị, file có thể không nằm trong phần diff, hoặc giao diện có thể ẩn annotations. Khi đó cần mở **Reports** để xem danh sách tổng hợp và nguồn bên ngoài.

### 3.3. Metric — số liệu hỗ trợ nhận định

Các giá trị trong `data` của report cho phép công cụ đưa ra thông tin định lượng hoặc tóm tắt:

| Loại dữ liệu | Ví dụ | Cách hiểu đúng |
| --- | --- | --- |
| `NUMBER` | 3 vulnerabilities | Số lượng phát hiện; chưa nói mức độ nghiêm trọng |
| `PERCENTAGE` | 82.5 coverage | Tỷ lệ được công cụ đo, cần biết phạm vi và phương pháp |
| `BOOLEAN` | `Safe to merge? = false` | Kết luận riêng của công cụ, **không phải** trạng thái quyền merge của Bitbucket |
| `DURATION` | 14800 ms | Thời gian đo/chạy, không tự đánh giá chất lượng |
| `TEXT` | `Policy: warning` | Thông tin bổ sung, tùy đơn vị tích hợp |
| `LINK` | Link đến báo cáo chi tiết | Nơi người review kiểm chứng finding |
| `DATE` | Thời điểm scan | Đối chiếu độ mới của dữ liệu |

Các trường và cách hiển thị do Reports API quy định. Một metric chỉ đáng tin khi **định nghĩa đo lường, mẫu so sánh và commit được phân tích** rõ ràng. Coverage 90% trên toàn repository không tự chứng minh đoạn code mới đã có kiểm thử nhánh lỗi.

### 3.4. Report và annotation liên hệ như thế nào?

```text
Commit abcdef1234
  ├── Report: security/dependency-scan  [FAILED]
  │     ├── Annotation A: HIGH, package lock
  │     └── Annotation B: MEDIUM, input validation
  ├── Report: qa/unit-tests           [PASSED]
  │     └── Metrics: 452 tests, duration 48s
  └── Report: coverage/changed-code   [PASSED]
        └── Metrics: changed-line coverage 87%
```

Một commit có thể có **nhiều reports** từ các nhà cung cấp khác nhau. Mỗi report có ID riêng, và annotation phải nằm dưới report tương ứng. Không cộng gộp findings từ các nguồn có thể đếm trùng mà không xác định phạm vi.

## 4. Các loại report và trạng thái theo API Bitbucket Cloud

Trong Reports REST API hiện hành, `report_type` hỗ trợ:

| `report_type` | Ý nghĩa điển hình | Điều reviewer xem xét |
| --- | --- | --- |
| `SECURITY` | Vulnerability, dependency scan, security static analysis | Tính khai thác, mức độ, dữ liệu nhạy cảm, khả năng gây sự cố |
| `COVERAGE` | Độ bao phủ kiểm thử theo công cụ | Mã mới có nhánh chưa được kiểm thử không? |
| `TEST` | Unit/integration/regression tests | Test có chạy, kết quả, trường hợp bị skip, tính ổn định |
| `BUG` | Bug finder, static analysis, code-quality findings | Có lỗi logic, xử lý null, tài nguyên, concurrency hay không? |

Các giá trị `result` thông dụng do API xác định là:

| `result` | Ý nghĩa | Phản ứng review nên có |
| --- | --- | --- |
| `PASSED` | Công cụ đánh giá đạt điều kiện **của nó** | Kiểm tra điều kiện có phù hợp PR và SHA hiện tại |
| `FAILED` | Công cụ đánh giá chưa đạt | Đọc chi tiết và yêu cầu sửa hoặc xác minh false positive |
| `PENDING` | Chưa có kết luận hoàn tất | Chờ quá trình chạy/đối chiếu trạng thái trước khi approve |

**PASSED không bảo đảm mã đúng hoặc không có lỗ hổng.** Nó chỉ có nghĩa công cụ theo cấu hình đó kết luận pass. **FAILED không chắc là một lỗi thực tế:** có thể là policy threshold bị vượt, false positive hoặc scan hỏng. **PENDING không phải PASSED.**

### 4.1. Cách đánh giá severity

Một annotation có thể có `severity` gồm `CRITICAL`, `HIGH`, `MEDIUM`, `LOW`. Severity là đánh giá từ nguồn báo cáo; nó **không thể thay thế** đánh giá khả năng bị khai thác và mức độ ảnh hưởng trong ứng dụng thật.

Ví dụ:

| Finding | Severity công cụ | Mức xử lý có thể phù hợp |
| --- | --- | --- |
| Dữ liệu nhạy cảm bị in ra log tại API public | `CRITICAL`/`HIGH` | Dừng approval; điều tra và sửa trước khi merge |
| Dependency có CVE nhưng phần phụ thuộc không được dùng trong đường chạy này | `HIGH` | Kiểm chứng package/reachability, không gạt bỏ chỉ vì “không dùng” |
| Vòng lặp có thể ném lỗi null trên nhánh hiếm | `MEDIUM` | Yêu cầu test và sửa theo tác động |
| Quy ước đặt tên biến không theo style | `LOW` | Thảo luận tiêu chuẩn nhóm; cân nhắc sửa nhanh |
| Finding không còn tồn tại trong commit mới | `HIGH` ở commit cũ | Yêu cầu report cập nhật trên SHA mới trước khi kết luận |

**Không quyết định chỉ từ màu hoặc số severity.** Reviewer phải hiểu ngữ cảnh đường chạy, phạm vi truy cập và hệ quả kinh doanh.

## 5. Xem Code Insights trong pull request

### 5.1. Mở report tổng quan

Theo hướng dẫn Bitbucket Cloud:

1. Mở repository, chọn **Pull requests** và vào PR cần review.
2. Chọn mục **Reports** trong thanh điều hướng bên trái.
3. Bạn cũng có thể xem tóm tắt reports ở thanh bên phải của trang PR.
4. Mở từng report để xem **title, reporter, result, details, metrics và link** đến nguồn.
5. Ghi lại commit mà report được tạo trên đó và đối chiếu với commit mới nhất của source branch.
6. Quay lại tab diff/commits để xem phát hiện có liên quan đến code đang review không.

Nếu trang **Reports** trống, xác định có thật sự có integration nào **publish Code Insights report** hay không. Không diễn giải “không có báo cáo” là “không có lỗi”.

### 5.2. Xem annotation tại diff

Khi có báo cáo kèm annotations, Bitbucket Cloud có thể hiển thị chú thích bên cạnh **file/dòng** đang xem trong diff.

Quy trình:

1. Mở **Diff** hoặc vùng hiển thị thay đổi của PR.
2. Tìm biểu tượng/chú thích của Code Insights trên dòng hoặc file liên quan.
3. Mở annotation, đọc `summary`, `details`, `severity`, đường dẫn và liên kết công cụ gốc (nếu có).
4. Kiểm tra annotation đang nói về **dòng mới** hay finding cũ tồn tại trước thay đổi.
5. Đối chiếu mã nguồn, test và báo cáo đầy đủ trước khi bình luận.
6. Nếu cần, đặt comment PR tại đoạn mã tương ứng và ghi hướng xử lý cụ thể.

Giao diện có thể cho bật/tắt annotations qua **Settings** góc trên bên phải của PR → tùy chọn **Annotations** trong nhóm Show. Tắt hiển thị chỉ làm **ẩn giao diện**, không xóa report hay giải quyết finding.

### 5.3. Không nhầm “ẩn annotation” với “waive rủi ro”

| Thao tác | Tác dụng | Không có tác dụng |
| --- | --- | --- |
| Bỏ chọn **Annotations** trong PR Settings | Giảm chú thích trên diff | Không sửa hoặc thu hồi finding |
| Ẩn annotations của một PR | Thay đổi cách hiển thị trong PR đó | Không biến report `FAILED` thành `PASSED` |
| Sửa code và push commit mới | Tạo phiên bản code mới để quét lại | Không tự phát hành report mới nếu integration chưa chạy |
| Dùng công cụ bên ngoài đánh dấu false positive theo quy trình | Có thể thay đổi đánh giá finding của lần quét mới | Không tự thay đổi review approval hoặc quyền merge |
| Comment rằng finding đã xử lý | Truyền đạt ngữ cảnh cho reviewer | Không có bằng chứng scanner đã chạy lại nếu report còn cũ |

### 5.4. Xem report trong Pipelines

Nếu một pipeline/pipe đã tạo Code Insights report:

1. Mở **Pipelines** tại repository.
2. Chọn một pipeline run tương ứng commit.
3. Chọn liên kết dạng **`# reports`** ở phần cuối vùng chi tiết pipeline để mở các report liên quan.
4. Đối chiếu commit SHA, job, trạng thái scan, thời gian và link báo cáo.

Một pipeline run có thể hiển thị **test results** theo cơ chế riêng mà **không tự xuất bản test summary thành Code Insights report gắn commit**. Cần có integration hoặc bước gọi Reports API thích hợp để kết quả đó trở thành Code Insights report cho PR.

## 6. Độ mới của bằng chứng: report phải thuộc đúng commit

### 6.1. Vì sao commit SHA quan trọng?

Code Insights reports được lưu theo endpoint có **commit hash**. Giả sử:

```text
PR #42: feature/payment-timeout → main

Commit S1: abc111    (vulnerability scan PASSED)
Commit S2: def222    (developer mới push thay đổi)
Source HEAD: def222
```

Báo cáo `PASSED` của `abc111` **không chứng minh** mã ở `def222` đã được quét. Khi source thay đổi, reviewer cần xác định scan mới thực sự chạy và đăng report trên `def222`.

**Nguyên tắc vận hành:** chỉ xem một report là bằng chứng về **phiên bản PR đang đề nghị merge** nếu commit, cấu hình scan và phạm vi dữ liệu được kiểm tra tương ứng. Đừng dùng screenshot báo cáo xanh từ trước khi sửa code.

### 6.2. Cách đối chiếu bằng Git và giao diện

Trên repository local được phép đọc:

```bash
# Xác định commit HEAD của source branch local.
git status
git branch --show-current
git log -1 --format='%H %s'

# Cập nhật remote-tracking refs trước khi đối chiếu.
git fetch origin

# Lấy SHA source đang có trên origin.
git rev-parse origin/feature/payment-timeout
```

Đối chiếu SHA này với **Commits** của PR và commit được dùng tạo report. Với PR đến từ **fork**, `origin` có thể trỏ fork hoặc parent tùy cách clone: xác nhận remote bằng `git remote -v` và dùng đúng remote của **source repository**.

### 6.3. Report cũ, report thiếu và report mới

| Tình trạng | Bằng chứng có thể kết luận | Điều còn thiếu |
| --- | --- | --- |
| `PASSED` trên source HEAD hiện tại, scan phạm vi phù hợp | Công cụ đã đánh giá phiên bản hiện tại đạt điều kiện của nó | Review logic và rủi ro ngoài phạm vi scanner |
| `FAILED` trên HEAD hiện tại | Có vấn đề hoặc policy không đạt theo công cụ | Triage, xác minh finding, phương án khắc phục |
| `PENDING` trên HEAD | Chưa xong | Chờ kết quả hoàn chỉnh hoặc xử lý timeout |
| Chỉ có report của commit cũ | Đã từng quét một phiên bản trước | Scan mới cho HEAD hiện tại |
| Không có report dù policy yêu cầu | Thiếu tích hợp, lỗi job, credential hoặc không chạy | Điều tra pipeline/integration và nguồn dữ liệu |
| Report trên HEAD nhưng link chi tiết không mở được | Có bản tóm tắt nhưng khó kiểm tra chi tiết | Kiểm tra quyền link, thời hạn lưu bằng chứng hoặc cấu hình tool |

Một report **không phải bằng chứng bất biến ngoài ngữ cảnh**. Công cụ có thể thay policy hoặc dữ liệu CVE; cùng commit cũng có thể được quét lại và có kết quả khác theo thời gian.

### 6.4. Khi PR đổi nhánh đích

Nếu PR đổi destination `develop` → `release/2.1`, source SHA có thể không đổi nhưng **ngữ cảnh tích hợp đã đổi**. Code Insights trên source commit không tự chứng minh code tương thích với dependency hoặc cấu hình của nhánh release.

Sau retarget, cần:

- Đọc lại diff theo nhánh đích mới.
- Chạy/đọc kiểm thử thích hợp với môi trường release.
- Kiểm tra các merge checks áp dụng cho destination mới.
- Nếu scanner phụ thuộc nền branch hoặc diff, yêu cầu report mới đúng bối cảnh.

## 7. Code Insights khác build status và merge checks như thế nào?

### 7.1. Ba câu hỏi khác nhau

| Cơ chế | Câu hỏi | Dữ liệu | Quyết định trực tiếp? |
| --- | --- | --- | --- |
| **Code Insights** | Scanner nhìn thấy điều gì trong mã? | Report, metric, annotations theo commit | Cung cấp bằng chứng cho review; **không tự là quyền merge** |
| **Build status** | Một job CI/build của commit hoàn thành như thế nào? | Trạng thái build/test trên commit | Có thể được merge checks kiểm tra |
| **Merge checks** | PR đã thỏa các quy tắc merge của destination chưa? | Approval, task, số build, behind và check khác | Có thể cảnh báo hoặc **chặn** tùy cấu hình/gói |
| **Branch permissions** | Ai được push hoặc thực hiện merge vào nhánh? | Quyền user/group/nhánh | Kiểm soát thao tác |
| **Code review của con người** | Mã có đáp ứng yêu cầu, an toàn và dễ bảo trì không? | Diff, kiểm thử, bối cảnh hệ thống và các report | Reviewer approve/request changes |

**Ranh giới quan trọng:** Đặt `result: "FAILED"` trong Code Insights report **không đồng nghĩa** Bitbucket Cloud tự bật một “required security scan” chặn merge. Nếu tổ chức muốn tự động thực thi chính sách, cần thiết kế tín hiệu và **merge check riêng** có khả năng chặn.

### 7.2. Muốn fail của scanner chặn merge thì làm thế nào?

Một thiết kế có thể dùng:

1. Scanner chạy trên commit mới, xuất **Code Insights report** để reviewer nhìn rõ finding.
2. Job CI đồng thời đặt **build status FAILED** nếu vượt threshold chặn.
3. Repository/project cấu hình **merge check yêu cầu successful builds** trên commit mới nhất.
4. Với **Bitbucket Cloud Premium**, bật chế độ **Prevent a merge with unresolved merge checks** nếu cần đảm bảo chặn thay vì chỉ cảnh báo.
5. Dùng **branch restrictions** để giới hạn push trực tiếp vào nhánh đích, tránh bỏ qua đường PR.

Đây chỉ là ví dụ một chuỗi triển khai. Ngoài ra có thể dùng **Forge custom merge checks** cho chính sách nghiệp vụ khác, nhưng cần triển khai, bật Required và kiểm thử độc lập.

**Không sao chép hướng dẫn “Code Insights merge check” của Bitbucket Data Center rồi giả định trang cấu hình tương ứng tồn tại trong Cloud.** Hai sản phẩm dùng API và cơ chế plugin khác nhau; tài liệu bài học này chỉ áp dụng Cloud.

### 7.3. Cảnh báo so với chặn bắt buộc

Trong Bitbucket Cloud, một số merge checks chỉ hiển thị **cảnh báo** trên gói không có Premium. Bitbucket Premium có tùy chọn chặn merge khi merge checks chưa đạt; cần kiểm tra chính sách và giao diện thực tế.

Ngay cả khi PR merge checks được enforce, nếu còn đường **direct push** hợp lệ vào `main`, một commit có thể đến nhánh đích mà **không đi qua PR review**. Đó là lý do thiết kế tốt phải kết hợp review, CI, merge checks, quyền người dùng và branch restrictions.

## 8. Quy trình đọc Code Insights để quyết định review

Thay vì đọc kết quả theo kiểu “xanh = approve, đỏ = reject”, reviewer nên theo một trình tự rõ ràng.

### Bước 1 — Xác định đúng thay đổi

- PR có source/destination đúng không?
- Có bao nhiêu commit và file thay đổi?
- Phạm vi có đúng mô tả và issue liên quan không?
- Đây là thay đổi production, hotfix, migration hay tài liệu?

Một PR rất nhỏ nhưng liên quan cơ chế xác thực vẫn cần mức review cao.

### Bước 2 — Xác minh bằng chứng có liên quan

- Có report Code Insights không?
- Report thuộc **source HEAD** nào, tạo bởi công cụ nào?
- Có phải chỉ có report của commit cũ?
- Có integration hoặc scanner nào **được kỳ vọng** mà chưa thấy?
- Link báo cáo chi tiết có truy cập được không?

**Không có report ≠ PASS.** Nếu dự án yêu cầu scan bảo mật nhưng report không xuất hiện, đó là vấn đề cần giải quyết.

### Bước 3 — Đọc trạng thái tổng quan và metrics

Chú ý những thay đổi có ý nghĩa:

- `SECURITY FAILED` vì một HIGH vulnerability mới.
- `TEST PASSED` nhưng test bị skip hoặc flake.
- `COVERAGE PASSED` dù thay đổi mới không có test cho nhánh lỗi.
- `BUG FAILED` vì vấn đề có thể gây null dereference.

Không đặt một ngưỡng coverage duy nhất cho mọi dự án mà không có ngữ cảnh.

### Bước 4 — Đi đến annotation và mã nguồn

1. Mở annotation ở file/dòng tương ứng.
2. Đọc đoạn code xung quanh và lịch sử thay đổi cần thiết.
3. Kiểm tra taint/data flow, điều kiện đầu vào, exception hoặc cạnh biên.
4. Xác định finding **mới gây ra bởi PR** hay đã tồn tại từ trước.
5. Nếu scanner có false positive, yêu cầu bằng chứng chứng minh lý do.
6. Đặt nhận xét PR cụ thể gắn với hành động cần làm.

Một finding ở file không nằm trong diff cũng có thể quan trọng về bảo mật, nhưng cần phân biệt nó với vấn đề được PR này đưa vào.

### Bước 5 — Đánh giá rủi ro còn lại

Sử dụng **mức ảnh hưởng × khả năng xảy ra**, tính chất dữ liệu và biện pháp kiểm soát đang có.

Ví dụ:

| Finding | Xử lý gợi ý |
| --- | --- |
| SQL injection trong đường gọi mới của API public | Request changes; cần sửa và scan/test lại |
| Secret thật xuất hiện trong commit | Dừng xử lý bình thường; báo đội security, thu hồi secret và điều tra |
| HIGH CVE chỉ ở tool build không phát hành cùng ứng dụng | Xác minh dependency path, exposure và policy; không bỏ qua tự động |
| 1 warning format code không gây rủi ro | Sửa theo tiêu chuẩn nhóm hoặc ghi nhận ngoại lệ |
| Coverage giảm nhẹ vì xóa đoạn mã không cần test | Đọc delta thực và quyết định theo tiêu chí có căn cứ |
| Scanner timeout, report PENDING mãi | Chưa có bằng chứng pass; kiểm tra CI và thử lại |

### Bước 6 — Trả phản hồi review minh bạch

Review comment nên có **bằng chứng, ảnh hưởng và yêu cầu sửa**, ví dụ:

> `src/payment/validate.ts:42` — Code Insights báo `HIGH` về đầu vào chưa kiểm tra. Với API này dữ liệu đến từ request bên ngoài, có thể khiến xử lý sai định dạng. Hãy bổ sung validation và test với payload không hợp lệ, rồi cập nhật report trên commit mới.

Nếu cần xác nhận false positive, một comment hợp lý có thể là:

> Scanner báo `HIGH` do trường `reference` chưa được escape. Trong đường chạy này giá trị đã được xử lý bởi hàm an toàn ở tầng trước. Hãy liên kết test hoặc tài liệu chứng minh, sau đó cập nhật trạng thái finding theo quy trình security.

Không để các chữ “PASS” hoặc “FALSE POSITIVE” không giải thích trong PR; người đến review sau cần hiểu quyết định.

## 9. Ma trận ra quyết định cho reviewer

Dưới đây là **ma trận khuyến nghị cho đào tạo**, không phải chính sách mặc định của Bitbucket:

| Code Insights | CI/build status | Kiểm tra thủ công | Quyết định sơ bộ |
| --- | --- | --- | --- |
| Report hiện tại PASSED, không có finding quan trọng | Build xanh trên HEAD | Diff đúng, yêu cầu và test hợp lệ | Có thể **Approve** |
| Report FAILED vì HIGH trong mã mới | Dù build xanh | Chưa có chứng cứ giảm thiểu | **Request changes** |
| Report FAILED nhưng có bằng chứng false positive | Build xanh | Reviewer/security chấp nhận lý do theo policy | Cân nhắc **Approve kèm ghi nhận ngoại lệ** |
| Report PENDING | Build đang chạy | Chưa đủ dữ liệu | **Chờ kết quả** |
| Report chỉ thuộc commit cũ | Build xanh trên HEAD | Scan của HEAD mới chưa có | **Yêu cầu cập nhật evidence** |
| Không có Code Insights report | Build xanh | Policy yêu cầu scanner | **Chưa đủ bằng chứng**, điều tra integration |
| Report PASSED | Build failed | Chưa thể xác nhận chạy đúng | Không approve chỉ vì report xanh |
| Report FAILED vì lỗi tool/rate limit | Build không xác định | Chưa có kết quả phân tích hợp lệ | **Điều tra và chạy lại**, không gán lỗi code khi chưa biết |

**Tổng kết:** Quyết định review phải kết hợp **chất lượng tín hiệu**, bối cảnh mã, CI, quyền merge và chính sách của nhóm. Người có trách nhiệm cuối cùng cần lưu được lý do chấp nhận rủi ro.

## 10. Ba tình huống quan trọng khi đọc báo cáo

### 10.1. Báo cáo bảo mật: một finding HIGH tại code mới

PR sửa `src/payment/validate.ts` để thêm validation. Scanner phát hiện input chưa được giới hạn kích thước, severity HIGH.

Quy trình reviewer:

1. Mở report `SECURITY` và xác nhận SHA hiện tại.
2. Xem annotation ở file/dòng mới thay đổi.
3. Đối chiếu API endpoint, nguồn input và hậu quả nếu không kiểm tra.
4. Đề nghị xử lý kích thước/định dạng ở lớp phù hợp.
5. Yêu cầu test cho input cực lớn và bất thường.
6. Sau push commit mới, xem lại kết quả scanner và test trên SHA mới.
7. Chỉ approve khi rủi ro được giải quyết hoặc đã có ngoại lệ có căn cứ.

**Không được** lấy việc một dependency scanner chạy xanh thay cho chứng minh rằng validation đầu vào trong logic ứng dụng đã an toàn.

### 10.2. Coverage giảm từ 91% xuống 88%

Con số này có thể đáng chú ý, nhưng vẫn cần hỏi:

- 91% và 88% là **line**, **branch**, **statement** hay phạm vi khác?
- Cả hai lần đo có cùng tập file và cách loại bỏ generated code không?
- Các dòng thêm mới có được test không?
- Có phải đổi cấu hình test làm coverage thay đổi?
- Những nhánh lỗi quan trọng có thiếu kiểm thử hay chỉ là code hiếm ít rủi ro?

Một reviewer tốt có thể yêu cầu **test cho nhánh timeout mới** ngay cả khi coverage toàn repo vẫn trên threshold. Ngược lại, giảm phần trăm do xóa code/đổi mẫu số không tự tạo thành lỗi cần chặn.

### 10.3. Scanner báo lỗi nhưng build xanh

Đây là tình huống hoàn toàn có thể xảy ra vì:

- Build chỉ kiểm tra compile/unit test, không coi security scan là bước bắt buộc.
- Scanner xuất report `FAILED` nhưng job CI vẫn thoát mã `0`.
- Job scanner bị cấu hình chạy riêng và không cập nhật build status.
- Report được tạo ở commit khác với build vừa pass.

Cách xử lý: xem định nghĩa pipeline, status của **job phù hợp**, commit SHA và policy merge. Nếu chính sách yêu cầu scan phải pass trước merge, cần cấu hình CI/check để điều kiện được thực thi; bản thân report đỏ không đủ chứng minh rằng Bitbucket đã chặn merge.

## 11. Tạo báo cáo từ Pipelines hoặc công cụ ngoài

Code Insights không nhất thiết tự chạy scanner. Thường một **producer** chịu trách nhiệm phân tích và gửi kết quả.

### 11.1. Các nguồn phát báo cáo

| Nguồn | Luồng điển hình | Rủi ro tích hợp |
| --- | --- | --- |
| **Bitbucket Pipelines pipe** | Chạy analyzer, gửi report/annotations tới Bitbucket | Thiếu quyền hoặc job không chạy ở PR/fork |
| **Script trong Pipelines** | Chạy test/scan, chuyển kết quả sang định dạng Reports API | Pipeline báo xanh nhưng script publish report lỗi |
| **CI ngoài** | Jenkins/GitLab CI/khác dùng REST API và credential đã phê duyệt | Gắn sai commit hash, token thiếu scope |
| **Marketplace integration** | Nhà cung cấp công cụ tự publish Code Insights | Version/thời gian chạy/phạm vi dữ liệu phụ thuộc nhà cung cấp |
| **Công cụ phát triển nội bộ** | Service nhận webhook/queue và publish sau khi phân tích | Retry tạo báo cáo trùng, rate limit, link không còn truy cập |

Không nên đưa thông tin đăng nhập của một developer vào CI chung. Với CI ngoài, dùng tài khoản/token hoặc cơ chế kết nối được tổ chức phê duyệt, giới hạn phạm vi repository và vòng đời credential.

### 11.2. Pipeline chạy test không đồng nghĩa đã xuất Code Insights

Ví dụ pipeline tối giản:

```yaml
image: node:22

pipelines:
  pull-requests:
    '**':
      - step:
          name: Run tests and lint
          script:
            - npm ci
            - npm test
            - npm run lint
```

Pipeline trên có thể tạo **build status** và test output, nhưng **không mặc nhiên tạo** Code Insights report `TEST` hoặc annotations. Muốn có report, cần thêm pipe/integration hoặc bước chuyển kết quả rồi gửi Reports API.

Bitbucket Cloud còn có cơ chế phát hiện kết quả JUnit/Maven Surefire từ Pipelines. Các kết quả test hiển thị trong UI **không tự đồng bộ thành Code Insights report gắn commit** nếu không có integration tương ứng.

### 11.3. Rủi ro với PR từ fork

Bitbucket Cloud có những giới hạn trigger đối với `pull-requests` pipelines từ fork; không nên giả định mọi PR fork đều được chạy đúng như PR giữa hai nhánh cùng repo. Với mã đến từ nguồn chưa tin cậy, không cấp secret hoặc quyền ghi repository quá rộng để “cho scanner chạy được”.

Trong thiết kế bảo mật, đánh giá:

- CI có chạy được với PR/fork này không?
- Bí mật của CI có thể lộ qua code mà contributor sửa không?
- Scanner đang quét source commit nào?
- Kết quả có publish được về đúng repository/commit để reviewer xem không?
- Khi không chạy, policy của nhóm coi đó là **PENDING/unknown** hay ngoại lệ?

## 12. Reports REST API: hiểu dữ liệu mà reviewer đang đọc

Bitbucket Cloud có API quản lý Code Insights reports/annotations theo **repository và commit**.

### 12.1. Những endpoint chính

```text
GET /2.0/repositories/{workspace}/{repo_slug}/commit/{commit}/reports

GET /2.0/repositories/{workspace}/{repo_slug}/commit/{commit}/reports/{reportId}

PUT /2.0/repositories/{workspace}/{repo_slug}/commit/{commit}/reports/{reportId}

GET /2.0/repositories/{workspace}/{repo_slug}/commit/{commit}/reports/{reportId}/annotations

POST /2.0/repositories/{workspace}/{repo_slug}/commit/{commit}/reports/{reportId}/annotations
```

`PUT` tạo hoặc cập nhật một report theo ID. Các endpoint khác hỗ trợ lấy, xóa report và tạo/cập nhật/xóa annotations. Khi integration publish lại kết quả cho cùng commit/report ID, nó có thể cập nhật report hiện có thay vì tạo một mục trùng không cần thiết.

### 12.2. Ví dụ report JSON minh họa

```json
{
  "title": "Payment security scan",
  "details": "One new high-severity vulnerability requires review.",
  "report_type": "SECURITY",
  "reporter": "platform-security-ci",
  "link": "https://security.example.test/runs/271",
  "result": "FAILED",
  "data": [
    {
      "title": "High severity findings",
      "type": "NUMBER",
      "value": 1
    },
    {
      "title": "Safe to merge?",
      "type": "BOOLEAN",
      "value": false
    }
  ]
}
```

Ví dụ này có thể được gửi tới:

```text
PUT https://api.bitbucket.org/2.0/repositories/commerce-team/payment-api/commit/{commit_sha}/reports/platform-security-271
Content-Type: application/json
Authorization: <approved credential supplied securely>
```

Địa chỉ và dữ liệu chỉ minh họa. Không ghi token thực vào Markdown, code, URL hoặc log. **Trường `Safe to merge?` ở trên là metric do công cụ tự khai báo; Bitbucket không tự coi giá trị boolean đó là quyết định quyền merge.**

### 12.3. Ví dụ annotation JSON

```json
{
  "annotation_type": "VULNERABILITY",
  "summary": "Input size is not validated before processing.",
  "severity": "HIGH",
  "path": "src/payment/validate.ts",
  "line": 42,
  "result": "FAILED"
}
```

Endpoint ví dụ:

```text
PUT /2.0/repositories/commerce-team/payment-api/commit/{commit_sha}/reports/platform-security-271/annotations/high-input-size-001
```

Report phải có trước khi annotation được gắn dưới nó. Cần chọn đường dẫn và số dòng theo kết quả scan của commit; nếu file/dòng không khớp với phần diff PR thì annotation có thể không xuất hiện đúng vị trí reviewer kỳ vọng.

### 12.4. Các giới hạn cần biết

Theo tài liệu REST API Bitbucket Cloud:

- Report có **ID duy nhất trong phạm vi commit**; nên dùng prefix theo tên integration để tránh đụng ID giữa các công cụ.
- Phần `data` chứa các chỉ số theo kiểu có định dạng; tài liệu hướng dẫn Code Insights nêu tối đa **10 phần tử**.
- Một report có thể chứa tối đa **1.000 annotations**.
- API bulk annotations cho phép tối đa **100 annotations trong mỗi POST**; phải chia lô nếu số lượng nhiều.
- `report_type` hỗ trợ `SECURITY`, `COVERAGE`, `TEST`, `BUG`.
- `result` báo cáo hỗ trợ `PASSED`, `FAILED`, `PENDING`.
- Annotation có thể có `annotation_type` như `VULNERABILITY`, `CODE_SMELL`, `BUG` và severity tương ứng.

Các giới hạn trên là hợp đồng API hiện hành; trước khi triển khai integration thật, cần kiểm tra schema, HTTP status và quyền theo tài liệu mới nhất.

### 12.5. Xác thực và quyền API

Dùng cơ chế xác thực được hỗ trợ bởi Bitbucket Cloud REST API và credential đủ quyền repository. Theo REST reference, các thao tác Code Insights liên quan scopes `repository` cho một số kiểu OAuth/Connect và `read:repository:bitbucket` cho API token/Forge trong các endpoint được tài liệu liệt kê.

Trong Bitbucket Pipelines, tài liệu hỗ trợ mô tả một **proxy xác thực** dành cho Reports API. Nếu dùng cơ chế này, phải tuân theo URL và môi trường runner/pipe hiện hành; không tự copy token giữa container hoặc để lộ biến môi trường. Với CI ngoài, kiểm tra cách cấp quyền và vòng đời token riêng.

**Bài này không thực hiện ghi report thật.** Những ví dụ API giải thích nguồn hình thành bằng chứng để reviewer có thể đánh giá độ tin cậy; việc triển khai publisher cần được kiểm thử và ủy quyền riêng.

## 13. Đánh giá độ tin cậy của công cụ và false positive

### 13.1. Một report có thể sai hoặc chưa đủ

Phân tích tự động có thể gặp:

- **False positive:** công cụ báo một lỗ hổng không tồn tại trong bối cảnh sử dụng thực.
- **False negative:** công cụ không nhận ra lỗ hổng, dù báo PASSED.
- **Stale result:** report gắn với commit hoặc cấu hình cũ.
- **Incomplete scan:** chỉ quét một module, bỏ qua nhánh lỗi hoặc bị timeout.
- **Misconfigured threshold:** chuẩn đo quá chặt hoặc quá lỏng.
- **Duplicate findings:** nhiều scanner cùng phát hiện một vấn đề.
- **Dependency drift:** dữ liệu CVE hoặc dependency thay đổi sau khi quét.
- **Permission gap:** integration không đọc được toàn bộ repository hoặc không publish được report.

Khi reviewer gặp report bất ngờ, cần mở nguồn, xem phạm vi và nhật ký công cụ ở nơi được phép. Không tự bỏ qua vì “scanner hay báo nhầm”.

### 13.2. Cơ chế chấp nhận ngoại lệ

Một finding được xác minh là false positive hoặc đã có biện pháp giảm thiểu có thể được xử lý theo quy trình nội bộ:

1. Ghi identifier của finding và commit SHA.
2. Giải thích tại sao không áp dụng, có bằng chứng test/code review.
3. Người có thẩm quyền phê duyệt, nhất là với HIGH/CRITICAL.
4. Đặt thời hạn xem lại nếu ngoại lệ chỉ tạm thời.
5. Cập nhật trạng thái tại công cụ nguồn nếu tích hợp hỗ trợ, rồi xuất bản lại report.
6. Giữ lịch sử thảo luận trong PR/ticket để lần review sau hiểu quyết định.

**Không** sửa JSON report thành `PASSED` chỉ để vượt qua policy nếu scanner thật vẫn báo lỗi và chưa có quyết định ngoại lệ được phê duyệt.

### 13.3. Ưu tiên độ mới và tính tái lập

Một báo cáo đáng tin nên có:

| Thành phần | Giá trị cần giữ |
| --- | --- |
| Commit | SHA chính xác |
| Công cụ | Tên và version của scanner |
| Cấu hình | Policy/threshold hoặc version rules |
| Thời điểm | Thời gian chạy/quét |
| Phạm vi | File/module/branch và loại dữ liệu |
| Kết quả | Passed/Failed/Pending và findings quan trọng |
| Truy vết | Link job, report nguồn và ticket liên quan |
| Quyết định | Reviewer, người phê duyệt ngoại lệ, lý do |

Đây là danh mục **đề xuất quản trị**, không phải mọi trường đều bắt buộc trong payload của Reports API.

## 14. Khi nào báo cáo thiếu, không hiện hoặc kết quả mâu thuẫn?

| Hiện tượng | Nguyên nhân có thể | Kiểm tra | Hành động |
| --- | --- | --- | --- |
| PR không có tab report hoặc danh sách trống | Chưa bật integration hoặc chưa publish report | Pipeline configuration, marketplace tool, report API | Cấu hình producer hoặc xác định đây là trạng thái không áp dụng |
| Pipeline thành công nhưng không có Code Insights report | Job chỉ chạy test, không gọi Reports API | Log bước xuất bản, # reports | Thêm integration/publisher phù hợp |
| Report PASSED nhưng commit vừa được push | Báo cáo thuộc SHA cũ | HEAD mới và commit trong report | Chạy lại scanner cho SHA mới |
| Annotation không hiện cạnh dòng | UI đang ẩn hoặc vị trí không tương ứng diff | Show Annotations, Reports | Mở report, xem path/line |
| Report FAILED nhưng không có finding cụ thể | Policy threshold, lỗi công cụ hoặc aggregate result | Details, link nguồn, logs | Điều tra trước khi request changes |
| Nhiều reports đưa ra kết quả khác nhau | Scanner khác phạm vi hoặc quy tắc | Version, config, type | Phân loại nguồn, không gộp kết quả tùy tiện |
| Report SECURITY PASSED nhưng dependency report FAIL | Các công cụ có tập kiểm tra khác nhau | Reporter và phạm vi quét | Xem từng finding, không lấy pass này phủ định fail kia |
| PR merge được dù Code Insights FAILED | Chưa có enforced gate liên kết với kết quả | Build statuses, merge checks, quyền push | Thiết kế cơ chế chặn riêng nếu cần |
| Reviewer bị quá nhiều annotation | Nhiều finding trùng hoặc severity chưa phân tầng | Report aggregation, diff | Ưu tiên theo độ nghiêm trọng và delta |
| Link nguồn báo cáo không mở được | Quyền SSO, URL hết hạn hoặc hệ thống ngoài lỗi | Người sở hữu integration, audit | Cấp quyền xem phù hợp hoặc lưu bằng chứng |
| Report PENDING mãi | CI không chạy, dead job, API chưa cập nhật | Pipeline run, job logs, webhook | Khắc phục/rerun, không coi pending là pass |
| Report trỏ file bị đổi tên | Scan trên ref cũ hoặc path sai | Đối chiếu SHA/path | Publish lại đúng commit và đường dẫn |
| CI từ fork không có report | Trigger/security policy của fork | Source repository, pipeline trigger | Tạo quy trình scan an toàn dành cho fork |
| Merge checks xanh nhưng còn HIGH finding | Security policy chưa gắn với gate hoặc false negative ở CI | Reporter, build policies, rule source | Đánh giá lại policy và finding; không approve máy móc |

## 15. Tình huống xuyên suốt: PR Payment API có tín hiệu trái chiều

### 15.1. Bối cảnh

Nhóm `commerce-team` đang review PR #42:

```text
Repository: commerce-team/payment-api
Source: feature/payment-timeout
Destination: main
HEAD: def222 (mã giả định)

Changes:
- src/payment/validate.ts
- tests/payment/validate.spec.ts
- package-lock.json

Code Insights:
- Security scan: FAILED, 1 HIGH finding
- Unit tests: PASSED, 452 tests
- Coverage: PASSED, 87% changed-line coverage

Build status:
- CI main test: SUCCESSFUL
```

Một reviewer chỉ nhìn build xanh có thể approve. Nhưng `FAILED` ở security scan là tín hiệu độc lập cần đọc.

### 15.2. Quy trình xem xét

1. **Xác nhận commit:** ba reports và build status có thật sự thuộc `def222` không?
2. **Xem phát hiện:** annotation HIGH có trỏ dòng trong `src/payment/validate.ts` vừa sửa hay một dependency được cập nhật?
3. **Phân tích tác động:** liệu input do người dùng kiểm soát, có tạo ra đường khai thác hoặc leak dữ liệu thanh toán?
4. **Đánh giá test:** 452 unit tests và 87% coverage có bao phủ tình huống bị cảnh báo không?
5. **Yêu cầu hành động:** developer bổ sung validation/test hoặc cung cấp bằng chứng false positive theo chính sách.
6. **Cập nhật nguồn:** developer push commit mới `ghi333`, CI và scanner chạy lại, publish reports trên `ghi333`.
7. **Review lại:** xác nhận finding đã giải quyết, không có lỗi mới, PR tasks được xử lý và merge checks đạt.
8. **Quyết định:** chỉ approve khi đã đủ bằng chứng về rủi ro còn lại, không dựa vào một nút xanh.

### 15.3. Ví dụ nhận xét reviewer

> Code Insights báo một HIGH finding trong đường xử lý input mới. Vì thao tác thanh toán nhận dữ liệu từ API public, tôi đề nghị xác minh đường dữ liệu và bổ sung validation/test biên. Vui lòng chạy lại security scan trên source HEAD mới, liên kết report cập nhật trước khi yêu cầu approve.

### 15.4. Kết quả mong đợi

- Không còn dựa vào report của commit cũ.
- Finding thực tế được sửa hoặc có ngoại lệ hợp lệ, có bằng chứng.
- Code/CI được kiểm thử trên commit hiện tại.
- Reviewer đọc diff và rủi ro, không ủy thác toàn bộ quyết định cho scanner.
- Nếu policy bắt buộc security gate, hệ thống kiểm tra merge đã được cấu hình để enforce; không chỉ có report đỏ.

## 16. Checklist dành cho người review và người vận hành

### 16.1. Trước khi đọc báo cáo

- [ ] PR có source/destination và phạm vi thay đổi đúng.
- [ ] Đã biết commit HEAD mới nhất của source.
- [ ] Đã xác định những phân tích nào **bắt buộc** theo chính sách nhóm.
- [ ] Reports có xuất hiện, đầy đủ loại được kỳ vọng.
- [ ] Link tới công cụ nguồn hoạt động và người review được phép xem.

### 16.2. Khi phân tích kết quả

- [ ] Mỗi report được đối chiếu với **commit SHA**.
- [ ] Các kết quả `FAILED`/`PENDING` được giải thích, không bị coi là pass.
- [ ] Các annotation quan trọng được đọc cùng diff và ngữ cảnh mã.
- [ ] Severity được đánh giá với khả năng khai thác và tác động thực tế.
- [ ] Coverage được hiểu theo loại đo, phạm vi và nhánh lỗi mới.
- [ ] Findings đã tồn tại trước PR được phân biệt với finding PR tạo ra.
- [ ] False positive/ngoại lệ có bằng chứng và người phê duyệt.
- [ ] Reviewer không chỉ dựa vào màu sắc hoặc tổng số cảnh báo.

### 16.3. Trước khi Approve hoặc Merge

- [ ] Đã đọc diff logic, test và tài liệu liên quan.
- [ ] Scan/build cần thiết có kết quả cho commit mới nhất.
- [ ] PR tasks và yêu cầu review đã được xử lý.
- [ ] Merge checks và branch permissions đúng theo destination branch.
- [ ] Nếu tổ chức yêu cầu chặn merge khi security scan fail, có cơ chế enforced gate thật sự.
- [ ] Đường direct push vào nhánh bảo vệ được giới hạn theo policy.
- [ ] Quyết định chấp nhận rủi ro còn lại được ghi rõ.

## 17. Bài thực hành và câu hỏi tự đánh giá

### Bài A — Đọc báo cáo trên PR có sẵn

Trong repository **thử nghiệm** mà bạn được phép xem:

1. Mở một PR đang có Code Insights report.
2. Xác định source HEAD, tên reporter, `report_type`, `result` và link nguồn.
3. Ghi tối đa ba metrics chính, kèm cách hiểu.
4. Xem một annotation thuộc file/dòng và đối chiếu diff.
5. Xác định finding mới hay có thể đã tồn tại từ trước.
6. Đề xuất một comment review có bằng chứng và hành động rõ ràng.

Nếu không có report, ghi `NOT AVAILABLE` và giải thích integration nào còn thiếu; **không tự dựng kết quả thật**.

### Bài B — Xử lý báo cáo cũ

Một PR có:

```text
Source HEAD: ccc333
Security report: PASSED on aaa111
Coverage report: PASSED on ccc333
Build status: SUCCESSFUL on ccc333
```

**Câu hỏi:** Có đủ căn cứ kết luận thay đổi mới đã được scan bảo mật không?

**Đáp án gợi ý:** Chưa. Security report thuộc `aaa111`, không chứng minh `ccc333` đã được quét. Cần chạy/công bố lại security report tương ứng HEAD, sau đó reviewer đọc finding trước khi approve.

### Bài C — Tư vấn hay enforce?

Nhóm muốn “không merge PR khi security report có HIGH finding”.

Hãy thiết kế luồng:

- Scanner tạo report và annotations cho commit.
- CI ánh xạ kết quả vi phạm policy sang build status failed hoặc cơ chế kiểm tra đáng tin cậy.
- Merge checks được thiết lập đúng cho destination branch.
- Chế độ enforcement được xác minh, gồm điều kiện gói Premium nếu áp dụng.
- Branch restrictions hạn chế bypass bằng direct push.
- Reviewer vẫn có trách nhiệm xử lý false positive và ngoại lệ hợp lệ.

Giải thích tại sao **chỉ gửi Code Insights report FAILED** chưa đủ để gọi là “tự động chặn merge”.

### Bài D — Phân biệt nguồn tín hiệu

| Tín hiệu | Nên hiểu là gì? |
| --- | --- |
| Code Insights `TEST PASSED` | Công cụ test báo đạt theo điều kiện của nó |
| Build status `SUCCESSFUL` | Job CI cho commit báo hoàn thành tốt |
| PR có 2 approvals | Có reviewer đã chấp nhận nội dung vào thời điểm đó |
| Merge check chưa đạt | Điều kiện merge theo rule chưa thỏa |
| Code Insights `SECURITY FAILED` | Có bằng chứng cần security triage |
| Không có Code Insights report | Chưa có report trong UI, không phải scan chắc chắn đạt |
| Annotation HIGH trên file đã sửa | Finding cần xem cùng diff và ngữ cảnh |
| Source commit vừa push mới | Phải đối chiếu lại kết quả scan trên SHA mới |

### Câu hỏi tự đánh giá

1. Code Insights phục vụ **quyết định nào** của reviewer?
2. Report và annotation khác nhau như thế nào?
3. Một report được gắn với PR chung hay commit xác định?
4. `PASSED`, `FAILED`, `PENDING` thể hiện điều gì?
5. Vì sao không có report không đồng nghĩa với không có lỗi?
6. Vì sao một annotation có thể không xuất hiện đúng vị trí trên diff?
7. Coverage 90% có đảm bảo các nhánh xử lý lỗi mới đã được test không?
8. Build xanh có chứng minh security scan đã pass không?
9. Report `FAILED` có tự động chặn merge trong Bitbucket Cloud không?
10. Muốn chặn merge theo scanner thì cần thêm cơ chế nào?
11. Người review nên xử lý false positive ra sao?
12. Khi push commit mới, cần xác minh gì về tính mới của report?
13. Một PR từ fork có thể gặp hạn chế nào khi chạy Pipelines?
14. Vì sao nguy hiểm khi dùng kết quả phân tích để thay thế hoàn toàn code review?
15. Những dữ liệu nào nên có trong bằng chứng chấp nhận ngoại lệ?

**Tiêu chí đạt:** Người học đọc đúng reports/annotations theo commit, biết phân tích severity và coverage, đưa ra quyết định review dựa trên bằng chứng, phân biệt Code Insights với CI/merge checks và phát hiện được các trường hợp report thiếu hoặc cũ.

## 18. Tài liệu tham khảo

Nguồn chính thức về **Bitbucket Cloud** (không nhầm với Code Insights plugin của Bitbucket Data Center):

- [Code insights — Bitbucket Cloud, Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/code-insights/)
- [Reports REST API — Bitbucket Cloud, Atlassian Developer](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-reports/)
- [Review code in a pull request — Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/review-code-in-a-pull-request/)
- [Check build status in a pull request — Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/check-build-status-in-a-pull-request/)
- [Suggest or require checks before a merge — Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/suggest-or-require-checks-before-a-merge/)
- [Pipeline start conditions — Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/pipeline-start-conditions/)
- [Convert Bitbucket Pipeline test reports into Code Insights — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/kb/convert-bitbucket-pipeline-test-reports-into-pull-requests-code-insight-reports/)
- [Set up and use custom merge checks — Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/set-up-and-use-custom-merge-checks/)
- [Variables and secrets in Pipelines — Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/variables-and-secrets/)
- [Branch restrictions and permissions — Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/use-branch-permissions/)
- [Git show — Git documentation](https://git-scm.com/docs/git-show)
- [Git rev-parse — Git documentation](https://git-scm.com/docs/git-rev-parse)

**Ghi nhớ:** Code Insights là **bằng chứng có cấu trúc** để người review nhìn thấy rủi ro và chất lượng ngay trong PR. Hãy luôn kiểm tra **nguồn báo cáo, commit SHA, severity, phạm vi phân tích và tính mới của dữ liệu**. Một report xanh không thay thế code review; một report đỏ không tự đồng nghĩa Bitbucket đã chặn merge. Quyết định tốt cần kết hợp **phân tích tự động, review con người, CI và chính sách merge được thực thi rõ ràng**.
