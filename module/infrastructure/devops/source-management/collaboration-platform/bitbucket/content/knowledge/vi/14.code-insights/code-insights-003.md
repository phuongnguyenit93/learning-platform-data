# Đọc kết quả kiểm thử, độ bao phủ và phân tích chất lượng trong Bitbucket Code Insights

Khi mở một pull request (PR) trên **Bitbucket Cloud**, bạn có thể thấy build thành công nhưng vẫn còn lỗi kiểm thử, tỷ lệ bao phủ thấp hoặc cảnh báo bảo mật từ công cụ phân tích mã. Để quyết định một thay đổi đã sẵn sàng cho code review và merge hay chưa, người đọc cần biết **kết quả đến từ đâu, được tính cho commit nào, chỉ số có ý nghĩa gì và phải kiểm tra thêm điều gì**.

**Code Insights** là khả năng hiển thị các **reports, annotations và metrics** trong ngữ cảnh commit/PR của Bitbucket Cloud. Các công cụ kiểm thử, đo coverage, phân tích tĩnh và quét bảo mật có thể gửi dữ liệu vào đó thông qua ứng dụng tích hợp hoặc REST API. Bitbucket Pipelines cũng có giao diện test reporting và build status riêng. **Ba nơi hiển thị này có thể hỗ trợ lẫn nhau nhưng không nên đánh đồng.**

Bài thuộc chương **Code Insights** của mô-đun **COLLABORATION_BITBUCKET**. Kết quả kiểm thử và chất lượng hỗ trợ nhóm cộng tác qua workspace, repository Git, branch, PR, code review, merge checks, Pipelines, runner, webhook và hoạt động phát hành. Bài tập trung vào **đọc, đối chiếu và ra quyết định dựa trên bằng chứng**, không hướng dẫn triển khai một hệ thống phân tích cụ thể vào production.

> **Phạm vi:** Bitbucket **Cloud**, không mặc định tương đương Bitbucket Data Center. Hình thức tab, các tính năng Tests đang phát triển, gói dịch vụ và tích hợp có thể khác theo workspace. Tất cả tên repository, kết quả và số liệu là **dữ liệu minh họa**, không phải một lần chạy CI thật.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **Code Insights report**, **annotation**, **metric**, **Pipelines build status** và **Pipelines Tests**.
2. Tìm và đọc report trên PR hoặc pipeline, xác định **commit SHA** và công cụ tạo báo cáo.
3. Giải thích kết quả kiểm thử: số test pass/fail/skip, stack trace, thời gian chạy và giới hạn của các con số.
4. Diễn giải **line coverage**, **branch coverage**, thay đổi coverage và phạm vi đo trước khi dùng ngưỡng chất lượng.
5. Đọc phát hiện phân tích chất lượng/bảo mật theo **loại vấn đề, độ nghiêm trọng, vị trí, bằng chứng và trạng thái xử lý**.
6. Phân biệt **report PASSED/FAILED/PENDING** với **build success/failure** và với **merge checks**.
7. Xử lý trường hợp report biến mất, dữ liệu cũ, annotation không hiện hoặc chỉ số có vẻ mâu thuẫn.
8. Lập kết luận review có căn cứ, không coi một phần trăm hoặc biểu tượng màu là bằng chứng duy nhất về chất lượng.

## 2. Code Insights nằm ở đâu trong quy trình pull request?

Code Insights cung cấp một **lớp trình bày kết quả** từ các công cụ phân tích; bản thân việc mở PR không tự tạo ra kết quả coverage hay security scan. Để có báo cáo, repository cần công cụ/tích hợp tạo dữ liệu và gửi về Bitbucket theo cách được hỗ trợ.

```mermaid
flowchart TD
    A["Developer push commit lên source branch"] --> B["Bitbucket Pipelines / CI bên ngoài"]
    B --> C["Chạy test và xuất kết quả"]
    B --> D["Đo coverage"]
    B --> E["Static analysis / dependency / security scan"]
    C --> F["Pipelines Tests / build logs"]
    C --> G["Tích hợp gửi Code Insights report"]
    D --> G
    E --> G
    G --> H["Reports, metrics, annotations theo commit"]
    H --> I["Reviewer đọc trong pull request"]
    F --> I
    I --> J["Review + kiểm tra chính sách merge"]
```

| Nguồn/khái niệm | Trả lời câu hỏi gì? | Điều **không** tự chứng minh |
| --- | --- | --- |
| **Build status / Pipeline result** | Job/step CI thành công, thất bại hay đang chạy? | Không bảo đảm mọi test đều chạy; script có thể bỏ qua lỗi hoặc chỉ chạy một tập test. |
| **Pipelines Tests** | Test nào đã chạy, test nào fail, lỗi/stack trace là gì khi có dữ liệu XML phù hợp? | Không tự tạo Code Insights report trên mọi commit. |
| **Code Insights report** | Công cụ báo kết quả tổng quan gì cho một commit? | Không tự chứng minh nội dung report đúng hoặc công cụ đã quét hết mã. |
| **Code Insights metric** | Giá trị đo như coverage %, số findings, thời gian kiểm thử. | Không có ý nghĩa nếu thiếu định nghĩa mẫu số, phạm vi và ngưỡng. |
| **Code Insights annotation** | Phát hiện cụ thể nằm ở tệp/dòng nào hoặc là vấn đề tổng thể gì? | Không tương đương bình luận/tác vụ code review do con người xác nhận. |
| **Merge checks** | Điều kiện nào được đề xuất hoặc bắt buộc đạt trước merge? | Không mặc nhiên sử dụng tất cả Code Insights reports làm điều kiện chặn. |

### Phân biệt “có dữ liệu” và “đủ dữ liệu”

Một PR có thể có report **Coverage: 85%** nhưng thiếu báo cáo security scan, hoặc có một build xanh nhưng không xuất JUnit XML. Vì vậy, trước khi xem là “đạt”, hãy xác định **những kiểm tra nào được yêu cầu đối với loại thay đổi này** và **dữ liệu nào thực sự đã được xuất bản**.

## 3. Ba thành phần của Code Insights

### 3.1. Report — bản tóm tắt kết quả gắn với commit

Một **report** có thể chứa:

- **Title và reporter:** ví dụ `Unit tests`, `Coverage`, `Static analysis`, tên công cụ/nhà cung cấp.
- **Report type:** theo REST API gồm `TEST`, `COVERAGE`, `BUG` hoặc `SECURITY`.
- **Result:** `PASSED`, `FAILED` hoặc `PENDING` nếu nguồn gửi kết quả này.
- **Details và link:** mô tả ngắn, liên kết tới báo cáo chi tiết của công cụ bên ngoài.
- **Data/metrics:** các giá trị có tên và định dạng cụ thể, chẳng hạn percentage, number hoặc duration.
- **Thời điểm cập nhật và commit liên quan:** xác định kết quả còn phù hợp với mã mới nhất không.

Report được liên kết với **một commit**; cùng một PR có thể được cập nhật thêm commit, nên điều quan trọng là xem kết quả đang phản ánh **commit HEAD của source branch** hay một commit cũ.

### 3.2. Metric — con số phải được giải thích

Ví dụ các giá trị có thể được gửi kèm report:

| Metric ví dụ | Định dạng khi dùng Reports API | Cách đọc đúng |
| --- | --- | --- |
| `Line coverage` = 82.5 | `PERCENTAGE` | 82,5% dòng được tính là cover trong phạm vi mà công cụ đã đo. |
| `Tests passed` = 218 | `NUMBER` | Có 218 lần kiểm thử được ghi nhận đạt trong report này. |
| `Tests failed` = 2 | `NUMBER` | Có hai kiểm thử báo lỗi; cần xem tên và lỗi chi tiết. |
| `Duration` = 43000 | `DURATION` | 43.000 mili giây, tức khoảng 43 giây; không phải 43.000 giây. |
| `Quality gate` = false | `BOOLEAN` | Kết quả điều kiện do công cụ định nghĩa là “No”; không tự cho biết nguyên nhân. |
| `Open findings` = 5 | `NUMBER` | Số phát hiện theo phạm vi/bộ lọc của công cụ; cần biết có tính baseline và ngoại lệ không. |

Trong Reports API, metric kiểu `PERCENTAGE` nhận giá trị từ **0 đến 100**, ví dụ `82.5`, **không phải `0.825`**. Một giá trị không ghi đơn vị sẽ dễ bị hiểu sai; nên ưu tiên report thể hiện rõ loại, đơn vị và phạm vi.

### 3.3. Annotation — phát hiện cụ thể để điều tra

**Annotation** là một phát hiện gắn với report, có thể trỏ đến **đường dẫn tệp và dòng mã** nhưng không bắt buộc. Ví dụ:

```text
Report: Static analysis
Annotation type: BUG
Severity: HIGH
Path: src/orders/total.ts
Line: 42
Summary: Possible null dereference
Result: FAILED
```

Các loại annotation trong API bao gồm `VULNERABILITY`, `CODE_SMELL` và `BUG`; mức độ nghiêm trọng gồm `CRITICAL`, `HIGH`, `MEDIUM`, `LOW`. Trạng thái annotation có thể là `PASSED`, `FAILED`, `IGNORED` hoặc `SKIPPED`. Tùy nhà cung cấp, một số trường không được cung cấp hoặc cách diễn giải được quyết định bởi công cụ gốc.

**Quan trọng:** Annotation “HIGH” phản ánh mức phân loại do công cụ gửi lên; đó là **tín hiệu cần xem xét**, không phải chứng cứ một lỗ hổng chắc chắn khai thác được. Annotation có thể có false positive hoặc xuất hiện ở mã cũ; reviewer phải đối chiếu bối cảnh.

## 4. Tìm và mở báo cáo trên Bitbucket Cloud

### 4.1. Từ pull request

1. Mở workspace → repository → **Pull requests**, chọn đúng PR.
2. Kiểm tra **source branch**, **destination branch** và commit mới nhất của source.
3. Tìm mục **Reports** ở thanh điều hướng bên trái của PR, hoặc xem thẻ/tổng hợp report ở thanh bên phải tùy bố cục.
4. Mở từng report để đọc **reporter, result, metrics, details, links** và thời điểm/commit liên quan.
5. Chuyển sang **Files changed / diff** để xem annotation được đặt vào tệp/dòng mã, nếu có.
6. Nếu một report dẫn ra công cụ ngoài, mở đường dẫn chỉ khi đúng nhà cung cấp nội bộ và bạn có quyền; đối chiếu thêm phạm vi của lần chạy.

Khi có report, các annotation được hỗ trợ có thể hiển thị **trên từng dòng hoặc tệp trong diff**. Muốn xem danh sách tổng hợp, chọn thẻ báo cáo ở sidebar. Nếu không thấy annotation trong diff, kiểm tra bộ lọc/thiết lập hiển thị (ví dụ mục **Settings → Show → Annotations**), trạng thái ẩn và liệu đường dẫn/dòng còn tồn tại trong diff hiện tại.

### 4.2. Từ Bitbucket Pipelines

1. Mở **Pipelines** của repository và chọn lần chạy liên quan đến PR/commit.
2. Kiểm tra từng step, log, thời gian thực thi và trạng thái success/failed/stopped.
3. Nếu lần chạy có Code Insights reports, mở liên kết **`# reports`** trong giao diện chi tiết pipeline khi được hiển thị.
4. Nếu repository bật tính năng **Tests** và xuất đúng dạng kết quả kiểm thử, xem phần test results/Tests để đọc test failures và lịch sử chạy theo phạm vi chức năng được hỗ trợ.

**Không nhầm:** Danh sách test lỗi ở Pipelines và Code Insights reports là **hai đường hiển thị khác nhau**. Atlassian nêu rõ việc Pipelines tự nhận diện JUnit/Surefire test results **không tự biến mọi bản tóm tắt test thành Code Insights report gắn với commit**. Để xuất bản kiểu report đó cần tích hợp hoặc dùng Reports API.

### 4.3. Khi không thấy mục Reports

Không thấy Reports **không đồng nghĩa “không có lỗi”**. Có thể repository chưa thiết lập pipe/tích hợp, pipeline chưa xuất report, job chưa chạy, nguồn dữ liệu chưa gắn với commit đang xem, tài khoản thiếu quyền xem báo cáo bên ngoài hoặc dữ liệu cập nhật chậm. Trước tiên kiểm tra cấu hình/reporting và Pipeline của chính commit đó.

## 5. Đọc kết quả kiểm thử: cần xem gì ngoài màu xanh/đỏ?

Giả sử báo cáo trên PR cho biết:

```text
Test summary — commit f2a90bc (minh họa)
Total:    223
Passed:   218
Failed:     2
Skipped:    3
Duration:  43 s
Report:  FAILED
```

### Các bước đọc kết quả

1. **Xác nhận commit:** `f2a90bc` có phải HEAD của source PR mới nhất không?
2. **Đọc tổng số và loại kết quả:** 218 pass, 2 fail, 3 skipped. Không gọi là “223 test pass” khi thực tế chỉ 218 pass.
3. **Mở danh sách failed tests:** tên suite/test, assertion, stack trace, đầu vào và môi trường.
4. **Xem skipped tests:** bị skip có chủ đích, do thiếu môi trường hay bị quarantine? Test quan trọng bị skip có thể làm suy giảm độ tin cậy.
5. **Kiểm tra job của test:** bước kiểm thử có được chạy và có được tính vào trạng thái build không?
6. **Đối chiếu rerun:** lỗi chỉ xuất hiện một lần có thể là **flaky** nhưng không được bỏ qua nếu chưa có bằng chứng.

Không nên lấy `218 / 223 = 97,76%` rồi kết luận “test đạt 97,76% nên có thể merge”. **Tỷ lệ test pass** phụ thuộc số test và cách tính skipped, không phản ánh tỷ lệ trường hợp nghiệp vụ đã bao phủ. Chỉ cần một test lỗi liên quan thanh toán/phân quyền là đã có lý do rõ ràng để dừng merge.

### Nguyên nhân test fail thường gặp

| Triệu chứng | Khả năng | Cách kiểm tra |
| --- | --- | --- |
| Assertion sai trên dữ liệu xác định | Logic mã, kỳ vọng test hoặc hợp đồng API thay đổi. | Đọc diff và assertion, chạy lại case nhỏ, đối chiếu yêu cầu. |
| Test timeout thất thường | Race condition, dependency chậm, môi trường tài nguyên yếu. | Xem thời gian và lịch sử nhiều lần chạy; không tự bỏ qua. |
| Test lỗi “connection refused” | DB/service phụ trợ không chạy hoặc cấu hình CI sai. | Kiểm tra service container, endpoint và log đã che secret. |
| Test không tìm thấy trong báo cáo | Không sinh JUnit XML, sai đường dẫn hoặc không được thu thập. | Kiểm tra định dạng và vị trí file kết quả trong Pipeline. |
| Pipeline xanh dù console có test fail | Script nuốt exit code, chạy test ở chế độ bỏ qua lỗi, step không bắt buộc. | Đọc YAML pipeline và lệnh thực tế; sửa cách báo exit status. |
| Test flaky bị quarantine | Công cụ kiểm thử đã loại khỏi tập chạy theo quy định. | Ghi nhận rủi ro chưa được kiểm chứng, mở công việc sửa flaky. |

### JUnit XML và giao diện Tests trong Pipelines

Bitbucket Pipelines có thể phát hiện báo cáo **JUnit/Maven Surefire XML** từ một số vị trí được hỗ trợ. Một ví dụ dùng **pytest**:

```bash
# Chỉ áp dụng khi project đã cài pytest và CI có thể ghi tệp kết quả
pytest --junitxml=test-results/junit.xml
```

Lệnh sinh file XML theo định dạng test report; việc Bitbucket phát hiện được còn phụ thuộc **đường dẫn, cấu hình Pipeline và tính năng Tests** ở workspace. Theo tài liệu Atlassian hiện hành, **Tests** là tính năng đang trong giai đoạn beta trên các gói Pipelines đủ điều kiện, có thể có màn hình xem lịch sử test, phát hiện flaky và quarantine. Không mặc định mọi repository đều có đầy đủ các nút này.

Muốn hiển thị tóm tắt kiểm thử **trong Code Insights report của PR**, cần một bước tích hợp xuất bản report tương ứng, không chỉ tạo file JUnit XML. <https://support.atlassian.com/bitbucket-cloud/kb/convert-bitbucket-pipeline-test-reports-into-pull-requests-code-insight-reports/>

## 6. Đọc tỷ lệ bao phủ (code coverage) đúng cách

**Coverage** đo phần mã được công cụ ghi nhận đã đi qua khi chạy bộ kiểm thử; nó **không đo trực tiếp** tính đúng đắn của hành vi. Một nhánh được thực thi vẫn có thể chứa assertion thiếu hoặc test không kiểm tra kết quả.

### Phân biệt các loại coverage

| Chỉ số | Ý nghĩa khái quát | Điều cần thận trọng |
| --- | --- | --- |
| **Line coverage** | Tỷ lệ dòng có thể thực thi đã được chạy qua trong phạm vi đo. | Không cho biết mọi giá trị đầu vào hoặc mọi điều kiện đã được kiểm chứng. |
| **Branch coverage** | Mức độ các nhánh quyết định điều kiện đã được thực thi. | Có thể thấp hơn line coverage; cách định nghĩa nhánh khác theo công cụ/ngôn ngữ. |
| **Function / method coverage** | Tỷ lệ hàm/phương thức được gọi ít nhất một lần. | Hàm đã được gọi không bảo đảm mọi trường hợp của hàm đã được thử. |
| **Overall coverage** | Tỷ lệ đo trên toàn phần mã mà công cụ tính vào báo cáo. | Bị ảnh hưởng bởi file excluded, mã tạo tự động và phạm vi module. |
| **Changed-code / diff coverage** | Mức độ các dòng thay đổi được kiểm thử, nếu công cụ có tính năng này. | Phải chắc report thực sự đo changed lines; không suy từ overall coverage. |

### Ví dụ tính line coverage

Giả sử công cụ ghi nhận **820 dòng có thể thực thi**, trong đó **664 dòng** được chạy qua:

\[
\text{Line coverage}=\frac{664}{820}\times100\%\approx80{,}98\%.
\]

Với một PR thêm 20 dòng có thể thực thi mà test chỉ chạy qua 8 dòng:

\[
\text{Changed-line coverage}=\frac{8}{20}\times100\%=40\%.
\]

Hai giá trị **80,98% tổng thể** và **40% trên dòng thay đổi** có thể cùng đúng mà không mâu thuẫn. Chúng có **mẫu số khác nhau**. Báo cáo Code Insights có thể hiển thị một hoặc nhiều metric này tùy công cụ xuất dữ liệu; Bitbucket không tự suy ra changed-line coverage từ một metric tổng thể.

### Cần hỏi 6 câu trước khi dùng một con số coverage

1. **Công cụ nào tạo ra con số?** JaCoCo, Istanbul/nyc, coverage.py, gcov, SonarCloud hoặc công cụ khác?
2. **Đo commit nào?** Commit mới nhất của PR hay build trước khi thêm sửa lỗi?
3. **Phạm vi nào?** Toàn monorepo, chỉ một package, một module, hay changed code?
4. **Mẫu số nào?** Line, branch hay function; file nào được include/exclude?
5. **Bộ test nào đã chạy?** Unit, integration, E2E; có skipped/quarantined tests không?
6. **Ngưỡng của nhóm là gì?** Ngưỡng overall, changed-code hoặc yêu cầu kiểm thử những luồng quan trọng?

### Cách so sánh với baseline

Giả sử báo cáo ghi `Overall coverage = 81%`, trong khi nhánh nền trước đó là `84%`. Chênh lệch là **-3 điểm phần trăm**, không phải “giảm 3% số test”. Tác động thực tế còn tùy số lượng dòng mới, mã xóa, phạm vi exclude và test suite đã chạy. Một PR xóa nhiều dòng không kiểm thử có thể làm coverage tăng dù không có test mới.

**Đề xuất cách đọc:** xem coverage như **chỉ báo để đặt câu hỏi**. Với thay đổi xác thực, phân quyền, xử lý tiền hoặc dữ liệu, yêu cầu test kiểm chứng các trường hợp rủi ro quan trọng có thể hữu ích hơn việc đạt một ngưỡng phần trăm đẹp.

## 7. Đọc kết quả phân tích chất lượng và bảo mật

Nguồn Code Insights có thể đến từ **static analysis**, lint, dependency scanner, secret scanner, SAST, kiểm tra licence hoặc các rule nội bộ. Một report ở trạng thái `FAILED` có thể do công cụ áp dụng quality gate riêng — hãy đọc **details** và **link tới nguồn gốc** trước khi kết luận.

### Các yếu tố cần đọc ở một finding

| Thuộc tính | Cần xác minh |
| --- | --- |
| **Rule / loại phát hiện** | Đây là bug, code smell, vulnerability, dependency advisory hay chính sách nội bộ? |
| **Severity** | Critical/High/Medium/Low theo nhà cung cấp; có phù hợp môi trường và khả năng khai thác không? |
| **Path và line** | Phát hiện nằm ở tệp/dòng nào, có thuộc mã mới sửa không? |
| **Summary / details** | Công cụ nêu hành vi và bằng chứng cụ thể hay chỉ có nhãn chung? |
| **Result / trạng thái** | Failed, ignored, skipped hay finding đã được đánh dấu chấp nhận? Có lý do và người phê duyệt không? |
| **Baseline / new issues** | Phát hiện mới từ PR hay tồn đọng từ trước? |
| **Nguồn kiểm tra** | Rule set, phiên bản scanner, dữ liệu lỗ hổng và thời điểm chạy. |
| **Hành động dự kiến** | Cần sửa, thêm test, xác minh false positive hoặc mở issue theo policy? |

### Ví dụ: annotation BUG tại một dòng

```text
Static analysis — FAILED
Type:     BUG
Severity: HIGH
File:     src/orders/total.ts
Line:     42
Summary:  Possible null dereference
```

Quy trình reviewer:

1. Mở đoạn code liên quan và xác định đầu vào nào có thể là `null`.
2. Tìm validation/contract từ lớp gọi để biết nhánh lỗi có thể đến được không.
3. Nếu nguy cơ thật, comment trong PR, yêu cầu sửa và thêm test tái hiện.
4. Nếu false positive, ghi rõ **bằng chứng, rule và lý do** theo chính sách; không xóa report hoặc tắt scanner chỉ để “xanh”.
5. Sau commit sửa đổi, xem scanner đã chạy lại trên **HEAD mới** và finding đã được xử lý hay chưa.

Với lỗ hổng bảo mật nghiêm trọng, không công khai secret, payload nhạy cảm hoặc thông tin có thể làm tăng rủi ro trên PR không phù hợp. Chuyển sang kênh bảo mật được tổ chức phê duyệt khi cần.

### “Code smell” không đồng nghĩa lỗi production

Một đề xuất giảm độ phức tạp hoặc đổi tên biến có thể cải thiện khả năng bảo trì, nhưng mức ưu tiên khác với **lỗi phân quyền cho phép truy cập trái phép**. Nhóm nên phân loại **blocking** và **non-blocking** bằng policy rõ ràng thay vì coi mọi annotation có trọng số như nhau.

## 8. Tình huống xuyên suốt: PR có coverage 81% nhưng vẫn chưa nên merge

**Bối cảnh giả định:** PR `#86` sửa kiểm tra đơn hàng trong `acme-dev/orders-api`, source `feature/validate-order`, destination `main`. HEAD của source là `f2a90bc`. Các kết quả mới nhất được ghi nhận:

| Nguồn | Kết quả minh họa | Diễn giải |
| --- | --- | --- |
| Pipelines Build & Test | **FAILED** | Step unit test có hai test thất bại. |
| Pipelines Tests | 218 pass, 2 fail, 3 skipped | Cần đọc chi tiết hai test lỗi; 3 test skipped cũng phải được giải thích. |
| Code Insights — Coverage | Overall line coverage **81%**, changed-line coverage **40%** | Chỉ số tổng thể có vẻ ổn nhưng dòng mới chưa được kiểm thử đầy đủ. |
| Code Insights — Static analysis | **FAILED**, 1 annotation BUG/HIGH | Công cụ báo nguy cơ dereference null ở `src/orders/total.ts:42`. |
| Code review | 1 approval, 1 task chưa hoàn thành | Việc review còn dở dang theo quy trình nhóm. |

### Đường đi quyết định của reviewer

1. **Đúng dữ liệu chưa?** Đối chiếu hash `f2a90bc` ở PR với commit của pipeline và reports. Nếu khác hash, chưa nên đưa ra kết luận từ report cũ.
2. **Test nào fail?** Nếu liên quan `quantity <= 0` hoặc `null`, tập trung vào rủi ro của thay đổi; nếu lỗi hạ tầng, cần xử lý/re-run và có bằng chứng.
3. **Coverage 40% trên changed lines nghĩa là gì?** Xem dòng nào chưa chạy và trường hợp thiếu test; không dùng overall 81% để bỏ qua.
4. **BUG/HIGH có đúng không?** Đối chiếu code, dữ liệu đầu vào và test; yêu cầu sửa hoặc quyết định false positive có chứng cứ.
5. **PR đã sẵn sàng chưa?** Khi build, quality gate, task và approvals chưa đạt, reviewer nên yêu cầu thay đổi; người có quyền merge cũng phải theo policy.
6. **Sau khi sửa:** tác giả push commit mới `a7c42ee`; reviewer kiểm tra lại **Pipelines và Reports cho `a7c42ee`**, không tiếp tục dùng report của `f2a90bc`.

Một nhận xét PR rõ ràng:

> Trên commit `f2a90bc`, hai unit test về đơn hàng đang fail, changed-line coverage theo công cụ Coverage là 40%, và phân tích tĩnh báo BUG/HIGH ở `total.ts:42`. Nhờ xử lý hai test, kiểm tra case `null`, bổ sung test cho nhánh lỗi và gửi lại kết quả trên commit mới. Mình sẽ review lại sau khi có report tương ứng.

Đây là **kết luận gắn với bằng chứng và commit cụ thể**, không công kích tác giả và không dùng một chỉ số đơn lẻ để quyết định.

## 9. Đọc một report qua REST API để hiểu dữ liệu hiển thị

Bitbucket Cloud lưu Code Insights reports theo đường dẫn REST API gắn với **repository và commit**:

```text
GET /2.0/repositories/{workspace}/{repo_slug}/commit/{commit}/reports
GET /2.0/repositories/{workspace}/{repo_slug}/commit/{commit}/reports/{reportId}
GET /2.0/repositories/{workspace}/{repo_slug}/commit/{commit}/reports/{reportId}/annotations
```

Các endpoint này minh họa cách tra cứu/reporting cho tài khoản được cấp quyền. Không cần gọi API để hoàn thành bài đọc report trên giao diện. Nếu dùng API token, chỉ dùng token có **phạm vi tối thiểu phù hợp với thao tác và quyền repository**, lưu trong credential/secret manager; không dán token vào URL, README, PR hay log.

### Ví dụ một report minh họa

```json
{
  "title": "Coverage report",
  "report_type": "COVERAGE",
  "reporter": "Example CI integration",
  "result": "FAILED",
  "details": "Changed-line coverage is below the team's threshold.",
  "data": [
    {
      "title": "Overall line coverage",
      "type": "PERCENTAGE",
      "value": 81.0
    },
    {
      "title": "Changed-line coverage",
      "type": "PERCENTAGE",
      "value": 40.0
    },
    {
      "title": "Quality gate passed?",
      "type": "BOOLEAN",
      "value": false
    }
  ]
}
```

**Cách đọc:** Report do **Example CI integration** tạo, loại `COVERAGE`, được công cụ đánh dấu `FAILED` vì ngưỡng changed-line coverage do **nhóm đặt**. Hai metric phần trăm có phạm vi khác nhau. Bitbucket chỉ **hiển thị dữ liệu mà công cụ cung cấp**, không tự quy định ngưỡng `40%` có đạt hay không.

### Ví dụ annotation minh họa gắn với report phân tích tĩnh

```json
{
  "annotation_type": "BUG",
  "result": "FAILED",
  "severity": "HIGH",
  "path": "src/orders/total.ts",
  "line": 42,
  "summary": "Possible null dereference",
  "details": "The input may be null on this path."
}
```

Annotation có thể gắn tệp/dòng hoặc chỉ là phát hiện tổng thể. Nó không tự tạo PR comment, reviewer task hoặc Jira issue. Nếu cần theo dõi việc sửa, người review có thể mở task/issue bằng quy trình nhóm.

Theo tài liệu Reports API, `report_type` có các giá trị `SECURITY`, `COVERAGE`, `TEST`, `BUG`; `result` của report có thể là `PASSED`, `FAILED`, `PENDING`. Các chỉ số trong `data` có giới hạn số phần tử; annotation có giới hạn riêng. Ví dụ JSON trên minh họa **nội dung báo cáo**, không phải dữ liệu đang tồn tại trên máy hay yêu cầu gửi API.

## 10. Báo cáo được tạo như thế nào và vì sao có thể vắng mặt?

Mô hình tích hợp phổ biến:

```text
1. Git push commit X lên Bitbucket
2. Pipeline / CI nhận commit X
3. Test runner tạo JUnit XML và trả exit code phù hợp
4. Coverage tool tính % và xuất báo cáo riêng
5. Static analyzer tạo findings/rule violations
6. Integration/pipe gửi reports + annotations cho commit X
7. Reviewer thấy Code Insights của commit X trong PR
```

Ví dụ một lệnh **tạo kết quả local** với dự án Python có cài pytest và pytest-cov:

```bash
# Ví dụ minh họa: không chạy nếu project không dùng pytest / pytest-cov
pytest --junitxml=test-results/junit.xml \
  --cov=src --cov-report=xml:coverage.xml --cov-report=term
```

Lệnh trên **không tự gửi** `coverage.xml` đến Bitbucket Code Insights. CI cần cơ chế thu thập và **tích hợp xuất report/annotation** riêng, chẳng hạn pipe được hỗ trợ hoặc ứng dụng dùng Reports API. Nếu report không xuất hiện, hãy phân biệt **lỗi tạo dữ liệu** với **lỗi gửi dữ liệu**.

### Checklist cho người kiểm tra tích hợp (không cần quyền Admin để đọc)

1. Pipeline đã chạy đúng **commit** và đúng nhánh PR chưa?
2. Test runner có sinh file hợp lệ và kết thúc với exit code đúng không?
3. Coverage tool có sinh report sau khi test chạy không?
4. Tích hợp đã publish report và annotations lên **đúng workspace/repo/commit** chưa?
5. Có log lỗi API `401`, `403`, `404`, `400` hoặc timeout không?
6. Người xem có quyền Read repository và, nếu cần, quyền xem trang báo cáo ngoài không?
7. Report là kết quả mới nhất hay tồn tại từ build trước?

Tích hợp Code Insights có thể sử dụng REST API từ bên ngoài hoặc phương thức được Atlassian hỗ trợ trong Pipelines. **Không** trích xuất credential cá nhân đưa vào script chung; sử dụng cơ chế xác thực/secret được tổ chức phê duyệt.

## 11. Mối quan hệ với approvals và merge checks

**Code Insights report `PASSED` không đồng nghĩa PR đã được Approve hoặc được phép merge.** Ngược lại, một báo cáo `FAILED` không tự động chứng minh Bitbucket sẽ khóa nút Merge nếu repository chưa có cơ chế kiểm soát phù hợp.

Các lớp điều kiện cần phân biệt:

| Lớp kiểm soát | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Branch permissions** | Ai được push trực tiếp hoặc merge PR vào nhánh đích? | Chỉ `release-managers` được merge vào `main`. |
| **Review / approvals** | Reviewer đã đọc và chấp thuận thay đổi chưa? | Hai approval hợp lệ. |
| **PR tasks / changes requested** | Còn yêu cầu sửa bắt buộc chưa xử lý không? | Một task về kiểm tra `null` đang mở. |
| **Build-status merge checks** | Có đủ build thành công và không còn build cản trở theo policy không? | Pipeline chạy unit tests phải pass. |
| **Code Insights reports** | Công cụ phân tích gửi kết quả gì? | Coverage 81%, 1 BUG/HIGH. |
| **Custom quality gate / merge check** | Tổ chức đã kết nối kết quả công cụ vào điều kiện chặn merge chưa? | Chính sách nội bộ yêu cầu không có High vulnerability mới. |

Đừng suy ra **mọi Code Insights report FAILED đều là merge check bắt buộc**. Merge checks tiêu chuẩn trong Bitbucket Cloud có thể dựa trên build status, approvals, tasks... Một tổ chức muốn chặn merge theo ngưỡng coverage hoặc một loại finding phải kiểm tra **tích hợp, khả năng custom merge checks và gói dịch vụ** phù hợp.

Theo tài liệu Atlassian, một số merge checks trên các gói không có cơ chế cưỡng chế có thể chỉ **hiển thị cảnh báo**; tính năng bắt buộc chặn merge với các merge checks chưa đạt phụ thuộc cấu hình/gói như **Premium**. Reviewers và release managers cần xác nhận chính sách thực tế, không nói “đã có ngưỡng nên chắc chắn không thể merge”.

### Hướng quyết định an toàn

- **Build đỏ hoặc test quan trọng fail:** yêu cầu điều tra và kiểm chứng trên commit mới.
- **Coverage thấp:** hiểu phạm vi, changed-code coverage và test thiếu trước khi kết luận.
- **Vulnerability High/Critical:** xác minh tính hợp lệ, mức ảnh hưởng và kênh xử lý phù hợp.
- **Report chưa có hoặc stale:** thiếu bằng chứng, không suy ra pass.
- **Mọi report pass:** vẫn review diff, yêu cầu nghiệp vụ, quyền truy cập, task, approvals và merge checks.

## 12. Xử lý các lỗi đọc báo cáo thường gặp

| Triệu chứng | Nguyên nhân thường gặp | Cách chẩn đoán |
| --- | --- | --- |
| PR không có **Reports** | Chưa thiết lập Code Insights integration/pipe; không có report cho commit đang xem. | Xem cấu hình CI, bước publish và log/tích hợp. |
| Build xanh nhưng Code Insights không có test report | JUnit XML chỉ được hiển thị ở Pipelines Tests; chưa được chuyển thành Code Insights. | Phân biệt hai tính năng và xem bước upload report. |
| Có coverage report nhưng thiếu phần trăm | Công cụ gửi report thiếu metric/không đúng định dạng. | Xem chi tiết nguồn và dữ liệu `PERCENTAGE` trong report/API. |
| Coverage cao nhưng changed-code thấp | Mẫu số khác nhau hoặc bộ test chỉ bao phủ mã cũ. | So sánh scope overall/changed line, file exclude và baseline. |
| Annotation không hiện ngay trong diff | Người xem ẩn annotations, path/line không khớp diff, comment bị lọc. | Mở Reports, kiểm tra tùy chọn Show/Annotations và đường dẫn từ nguồn. |
| Báo cáo vẫn của commit cũ sau push mới | Publisher gắn report vào commit cũ; CI chưa chạy hoặc chưa publish cho HEAD. | Đối chiếu SHA nguồn PR và commit trong CI/API report. |
| Scanner báo High nhưng code có xử lý ngoại lệ | Có thể false positive, rule thiếu ngữ cảnh hoặc đường gọi khác. | Đọc source, data flow, test; ghi bằng chứng nếu chấp nhận ngoại lệ. |
| Test summary thiếu một phần test | JUnit XML sinh sai chỗ/không đủ, step không chạy, test bị skip/quarantine. | Xem test runner, log, file XML và config Paths. |
| Kết quả ngoài công cụ pass nhưng Bitbucket FAILED | Report khác commit, quality gate khác hoặc đồng bộ chưa xong. | So sánh SHA, timestamp, rule profile và log publisher. |
| Người dùng không mở được link report ngoài | Tool ngoài có phân quyền riêng hoặc link cũ. | Xin quyền đúng vai trò; không đưa mã/secret sang trang khác để “xem cho được”. |

### Thứ tự khắc phục nhanh

1. **Đúng repository và PR?** Kiểm tra workspace/repository, source/destination.
2. **Đúng commit?** Ghi SHA HEAD, SHA pipeline và SHA report.
3. **Đúng công cụ?** Tests của Pipelines khác report Code Insights.
4. **Có dữ liệu đầu ra chưa?** Test XML/coverage/static findings.
5. **Có bước publish chưa?** Xem log tạo report/annotation.
6. **Có quyền và định dạng đúng chưa?** Kiểm tra scopes, path và metric format.
7. **Kết quả có cần tái chạy không?** Sau khi thay code, nhìn vào kết quả của HEAD mới.

## 13. Checklist trước khi reviewer chấp nhận kết quả

- [ ] Tôi đang xem **đúng repository, PR, source branch và destination branch**.
- [ ] Tôi đã ghi nhận SHA HEAD của source và xác minh reports/Pipelines tương ứng SHA đó.
- [ ] Những kiểm tra bắt buộc cho loại thay đổi này đã chạy, không chỉ có một build bất kỳ.
- [ ] Tất cả test failures đã được hiểu; skipped/quarantined tests quan trọng được giải thích.
- [ ] Coverage được đọc đúng loại và mẫu số; nếu có, đã so sánh với changed-code coverage và baseline.
- [ ] Mỗi BUG/VULNERABILITY nghiêm trọng đã được xem ở code, không quyết định chỉ bằng nhãn High/Low.
- [ ] False positive/exemption có lời giải thích, phạm vi và người phê duyệt phù hợp.
- [ ] Report thiếu hoặc stale không bị xem nhầm là pass.
- [ ] PR comments/tasks và các yêu cầu review được giải quyết độc lập với tool findings.
- [ ] Đã kiểm tra trạng thái Pipelines, approvers, branch permissions và **merge checks thực sự được cưỡng chế**.
- [ ] Không có token, credential, dữ liệu khách hàng hoặc log nhạy cảm trong báo cáo/chụp màn hình chia sẻ.
- [ ] Quyết định review nêu rõ **bằng chứng, commit, rủi ro còn lại và hành động tiếp theo**.

## 14. Bài thực hành

**Bối cảnh giả định:** Bạn là reviewer của PR `#86` trong Bitbucket Cloud. PR sửa validation cho dịch vụ đơn hàng. Dữ liệu duy nhất hiện có như sau (đều là số liệu mô phỏng):

```text
PR source HEAD: a7c42ee
Pipeline for commit f2a90bc: PASSED, 220 tests passed, 0 failed
Coverage report for commit f2a90bc: 87% overall

Pipeline for commit a7c42ee: FAILED
Tests for a7c42ee: 218 passed, 2 failed, 3 skipped
Code Insights coverage for a7c42ee:
  overall line coverage = 81%
  changed-line coverage = 40%
Static analysis for a7c42ee:
  1 BUG/HIGH at src/orders/total.ts:42
PR review: 1 approval, 1 unresolved task
```

### Phần A — Đọc và phân loại kết quả

1. Commit nào là nguồn bằng chứng **hiện tại** cho PR? Vì sao không dùng kết quả pass của commit cũ?
2. Trong test results, số test **pass**, **fail** và **skipped** là bao nhiêu? Có thể kết luận “toàn bộ test đạt” không?
3. Coverage 81% và 40% có mâu thuẫn không? Nêu rõ hai mẫu số có thể khác nhau.
4. BUG/HIGH nên được xử lý thế nào trước khi đồng ý merge?
5. Việc còn 1 approval và 1 task chưa xong liên quan gì đến Code Insights report?

### Phần B — Viết phản hồi review

Viết một bình luận 5–8 câu gồm: SHA đang xem; hai test lỗi; coverage overall và changed-line; vị trí annotation; yêu cầu tác giả cung cấp commit sửa/test; điều kiện review lại. Không quy lỗi cho tác giả chỉ vì công cụ báo `FAILED`.

### Phần C — Chẩn đoán dữ liệu biến mất

Sau khi tác giả push một commit mới `c9e01bd`, PR không còn hiện coverage report. Hãy đưa ra ít nhất **ba giả thuyết có thể kiểm chứng**: CI chưa chạy, integration chưa publish cho SHA mới, report gắn commit cũ, nguồn tạo coverage thất bại, credential/reporting bị lỗi hoặc quyền hiển thị. Không viết “coverage = 0%” khi thực tế chỉ là **chưa có report**.

### Câu hỏi tự kiểm tra

1. `TEST`, `COVERAGE`, `BUG`, `SECURITY` là những loại gì trong Reports API?
2. `result: PASSED` của một report có phải approval của reviewer không?
3. Tại sao build xanh nhưng kết quả test vẫn cần đọc?
4. Độ bao phủ cao có chứng minh không có lỗi nghiệp vụ hay bảo mật không?
5. Cần đối chiếu thông tin nào khi report cũ vẫn xuất hiện sau một lần push?
6. Annotation của công cụ khác task PR do reviewer tạo ở điểm nào?
7. `DURATION: 43000` trong Reports API tương ứng khoảng bao nhiêu giây?
8. Không có Code Insights report có phải là “phân tích chất lượng đã đạt” không?

**Gợi ý:** (1) Các loại report; (2) không; (3) build có thể chỉ chạy một phần test hoặc che mất lỗi; (4) không; (5) SHA HEAD, SHA build/report và thời điểm cập nhật; (6) annotation là finding tự động, task là đầu việc theo dõi trong review; (7) 43 giây; (8) không, trước hết phải xác nhận có tích hợp và kết quả xuất bản.

## 15. Tài liệu tham khảo chính thức

- [Atlassian — Code insights](https://support.atlassian.com/bitbucket-cloud/docs/code-insights/): reports, annotations, hiển thị trên PR/diff/Pipelines và cách gửi kết quả.
- [Atlassian Developer — Bitbucket Cloud Reports REST API](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-reports/): loại report, result, metric, annotation và API theo commit.
- [Atlassian — Get started with tests in Pipelines](https://support.atlassian.com/bitbucket-cloud/docs/test-reporting-in-pipelines/): JUnit XML, danh sách test lỗi và các điều kiện hỗ trợ Tests trong Pipelines.
- [Atlassian — Convert pipeline test reports into Code Insights reports](https://support.atlassian.com/bitbucket-cloud/kb/convert-bitbucket-pipeline-test-reports-into-pull-requests-code-insight-reports/): phân biệt test results tự động và việc xuất report lên commit/PR.
- [Atlassian — Suggest or require checks before a merge](https://support.atlassian.com/bitbucket-cloud/docs/suggest-or-require-checks-before-a-merge/): build checks, approvals, tasks và điều kiện cưỡng chế.
- [Atlassian — Set up and use custom merge checks](https://support.atlassian.com/bitbucket-cloud/docs/set-up-and-use-custom-merge-checks/): đưa kiểm tra tùy chỉnh vào quy trình merge khi tính năng được hỗ trợ.

## Tổng kết

Để đọc **Code Insights** hiệu quả, hãy bắt đầu từ **đúng commit** rồi xem report của từng công cụ: **test đã chạy và fail ở đâu, coverage đo những dòng nào, annotation chỉ ra rủi ro gì, chất lượng có đạt ngưỡng đã định không**. Đối chiếu với Bitbucket Pipelines Tests, log CI và diff để tránh hiểu nhầm dữ liệu chưa được xuất bản là kết quả pass. Cuối cùng, kết hợp bằng chứng phân tích với **code review, approvals, tasks, branch permissions và merge checks**; một con số đẹp hoặc trạng thái xanh không thay thế việc hiểu thay đổi và xác nhận rủi ro trước khi phát hành.
