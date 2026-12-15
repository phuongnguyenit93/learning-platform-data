# Phân biệt build status, báo cáo và chú thích theo dòng

## 1. Mục tiêu bài học

Trong Bitbucket Cloud, một pull request (PR) có thể hiển thị **build thành công**, một **Code Insights report** báo còn lỗ hổng bảo mật và nhiều **annotation** ngay cạnh các dòng mã. Ba loại thông tin này bổ sung cho nhau nhưng không có cùng ý nghĩa và cũng không được kiểm soát bởi cùng một cơ chế.

Bài thuộc chương **Code Insights** trong module cộng tác phát triển trên Bitbucket Cloud. Mục tiêu của bài:

- Phân biệt **commit/build status**, **Code Insights report** và **annotation theo tệp/dòng**.
- Xác định đối tượng mà mỗi thông tin gắn vào: **commit**, **report của commit** hay **vị trí trong mã**.
- Đọc đúng mục **Builds**, **Reports**, **Files changed** và kết quả Bitbucket Pipelines trong PR.
- Hiểu sự khác nhau giữa **kết quả phân tích** và **điều kiện bắt buộc để merge**.
- Nhận diện tình huống CI xanh nhưng scan báo lỗi, report không có annotation, annotation không xuất hiện trên diff.
- Biết cách tích hợp dữ liệu từ công cụ test, lint, kiểm tra độ phủ và security scanner thông qua Bitbucket Cloud REST API.
- Thiết kế quy trình review có kiểm chứng và không làm lộ secrets khi công bố báo cáo.

> **Phạm vi:** Bài dùng **Bitbucket Cloud**. Hành vi của Bitbucket Data Center hoặc ứng dụng của bên thứ ba có thể khác. Các workspace, repository, đường dẫn, commit ID và JSON trong ví dụ chỉ để học; không gọi API ghi dữ liệu lên repository thật nếu chưa được ủy quyền.

## 2. Bức tranh tổng thể trong quy trình PR

Giả sử nhóm phát triển repository private `nhom-san-pham/api-service`. Branch `feature/login` tạo commit `a1b2c3d` và mở PR vào `main`. Bitbucket Pipelines chạy unit test; một công cụ khác quét lỗ hổng và đo độ phủ mã nguồn.

```text
Commit a1b2c3d ở source branch feature/login
           |
           +--> Bitbucket Pipelines / external CI
           |         |
           |         +--> BUILD STATUS
           |               SUCCESSFUL / FAILED / đang chạy
           |               Khóa status + liên kết đến build
           |
           +--> Công cụ phân tích chất lượng mã
                     |
                     +--> CODE INSIGHTS REPORT
                     |     Security scan: FAILED
                     |     3 phát hiện HIGH, coverage 74%
                     |
                     +--> ANNOTATIONS thuộc report
                           src/auth/token.ts, dòng 42:
                           "Không kiểm tra thời hạn token"
                                  |
                                  v
                             PR Files changed
                             (khi có ngữ cảnh diff)
```

Đây là **ba cách công bố thông tin** về cùng một lần thay đổi:

1. **Build status:** Một job/build gắn **trạng thái thực thi** với commit.
2. **Report:** Một công cụ đưa **kết luận tổng hợp** và các chỉ số kiểm tra của commit vào Bitbucket.
3. **Annotation:** Một **phát hiện cụ thể**, có thể ghim vào đường dẫn tệp và số dòng, và phải thuộc về **một report**.

Code Insights là tên trải nghiệm đưa kết quả phân tích vào quá trình code review; tài liệu Atlassian nhắc đến báo cáo, annotation, metrics và build status trong cùng hệ sinh thái. Nhưng **API commit statuses** và **API reports/annotations** là **những nhóm endpoint khác nhau**. Đừng gộp chúng thành một trạng thái duy nhất.

## 3. Bảng phân biệt ba khái niệm cốt lõi

| Tiêu chí | Build status | Code Insights report | Code Insights annotation |
| --- | --- | --- | --- |
| Câu hỏi trả lời | Job/build của commit đã chạy thế nào? | Công cụ phân tích kết luận gì về commit? | Vấn đề cụ thể nào nằm ở đâu? |
| Gắn với | **Commit** (có thể kèm `refname`) | **Commit + report ID** | **Commit + report ID + annotation ID** |
| Ví dụ | `unit-tests = SUCCESSFUL` | `Dependency scan = FAILED`, 4 lỗ hổng | `src/deps.ts:18` — dependency dễ tổn thương |
| Trường điển hình | `key`, `state`, `name`, `url`, `description` | `title`, `details`, `report_type`, `result`, `data` | `annotation_type`, `summary`, `path`, `line`, `severity`, `result` |
| API Bitbucket | Commit statuses | Reports | Report annotations |
| Vị trí xem | Builds trong PR, commit hoặc Pipelines | Reports trong PR hoặc liên kết Reports ở Pipeline | Trên diff/tệp và danh sách annotation của report |
| Cần vị trí dòng? | Không | Không | **Không bắt buộc**, nhưng có thể thêm `path` và `line` để ghim đúng dòng |
| Mặc nhiên chặn merge? | **Không** nếu không có merge check bắt buộc tương ứng | **Không** chỉ vì `result=FAILED` | **Không** chỉ vì có severity cao |
| Nguồn sinh thường gặp | Bitbucket Pipelines, Jenkins, hệ CI khác | Security scanner, coverage, lint, test analyzer | Những finding cụ thể trong report |

**Ghi nhớ:** `SUCCESSFUL` của build status không tương đương `PASSED` của report, và một annotation `severity=CRITICAL` không tự đồng nghĩa CI failed.

## 4. Build status — kết quả chạy job theo commit

### 4.1. Các giá trị trạng thái và cách đọc

Một commit có thể có **nhiều status**: unit test, integration test, lint, kiểm tra Docker image hoặc build release. Mỗi status thường có một **`key`** riêng để phân biệt job.

| Thông tin | Ý nghĩa |
| --- | --- |
| `key` | Định danh status/job, ví dụ `ci-unit-tests`. Dùng lại key có thể cập nhật/ghi đè status của commit. |
| `state` | Trạng thái job, chẳng hạn `INPROGRESS`, `SUCCESSFUL`, `FAILED` hoặc `STOPPED` (theo cơ chế gửi status). |
| `name` | Tên dễ đọc của job, ví dụ “Unit tests”. |
| `description` | Tóm tắt kết quả, ví dụ “145/145 tests passed”. |
| `url` | Đường dẫn mở log/build trong CI được tích hợp. |
| `refname` | Tên nhánh liên quan, quan trọng khi gắn status với PR trong luồng tích hợp tùy chỉnh. |

Với PR chứa nhiều commit, xem **trạng thái build của commit mới nhất** bên cạnh lịch sử build của các commit cũ. Một commit trước từng xanh không chứng minh commit mới được kiểm thử đầy đủ.

### 4.2. Xem build status trên giao diện

1. Mở PR trong repository được phép đọc.
2. Trong **Commits**, xem cột **Builds** của từng commit.
3. Xem **Builds panel** ở thanh bên phải để biết kết quả các job đang gắn với PR; mở liên kết để đến build/run gốc.
4. Vào **Pipelines** của repository để xem lịch sử run, từng step, log và nguyên nhân thất bại khi Bitbucket Pipelines được sử dụng.
5. Đối chiếu **commit hash** giữa source branch hiện tại của PR và build đã chạy.

Bitbucket có thể hiển thị tổng hợp: tất cả build pass; không có build fail và có build đang chạy; hoặc ít nhất một build fail. Khi các job khác nhau có trạng thái khác nhau, mở từng job thay vì nhìn một biểu tượng tổng hợp rồi kết luận.

### 4.3. Ví dụ dữ liệu build status

```json
{
  "key": "ci-unit-tests",
  "state": "SUCCESSFUL",
  "name": "Unit tests",
  "description": "145 tests passed",
  "url": "https://ci.example.invalid/builds/123",
  "refname": "feature/login"
}
```

Đây là **payload minh họa** cho Commit Status API, không phải một Code Insights report. Nếu dùng hệ CI bên ngoài, công cụ cần gửi status tới **đúng commit** và `refname` đúng source branch khi gắn với PR. Nếu status bị gắn vào commit hoặc branch khác, PR có thể không hiển thị kết quả mong đợi.

### 4.4. Commit Status REST API

Endpoint đọc các trạng thái của một commit:

```text
GET https://api.bitbucket.org/2.0/repositories/{workspace}/{repo_slug}/commit/{commit}/statuses
```

Endpoint gửi trạng thái build:

```text
POST https://api.bitbucket.org/2.0/repositories/{workspace}/{repo_slug}/commit/{commit}/statuses/build
PUT  https://api.bitbucket.org/2.0/repositories/{workspace}/{repo_slug}/commit/{commit}/statuses/build/{key}
```

Các endpoint này **không** tạo report/annotation trong Code Insights. Khi tích hợp, phải dùng hình thức xác thực và scope được REST API yêu cầu, với quyền truy cập repository phù hợp. Không ghi token trực tiếp vào URL, commit hay log CI.

## 5. Code Insights report — kết luận và số liệu tổng hợp

### 5.1. Một report chứa gì?

**Report** là một đối tượng liên kết với **commit**: định danh, tiêu đề, mô tả, loại báo cáo, kết quả và những dữ liệu mở rộng. Ví dụ một dependency scanner có thể đăng:

- `title`: “Dependency security scan”.
- `report_type`: `SECURITY`.
- `result`: `FAILED`.
- `details`: “3 packages require updates”.
- `data`: các chỉ số như số phát hiện, thời lượng scan hoặc đường dẫn báo cáo đầy đủ.

Các loại `report_type` được API hỗ trợ gồm `SECURITY`, `COVERAGE`, `TEST` và `BUG`; `result` có thể là `PASSED`, `FAILED` hoặc `PENDING`. Những giá trị này mô tả **kết quả công cụ phân tích**, không phải trạng thái thực thi CI.

### 5.2. Dữ liệu trong report

Các phần tử trong `data` cho phép hiển thị metric:

| `data.type` | Loại giá trị | Ví dụ |
| --- | --- | --- |
| `BOOLEAN` | Boolean true/false | `Safe to merge? = false` |
| `NUMBER` | Số | `High findings = 3` |
| `PERCENTAGE` | Số từ 0 đến 100 | `Coverage = 74.2` |
| `TEXT` | Chuỗi | `Scanner version = 4.2` |
| `LINK` | Object gồm `text` và `href` | Mở dashboard của scanner |
| `DURATION` | Thời lượng tính bằng **mili-giây** | `14000` = 14 giây |
| `DATE` | Unix timestamp tính bằng **mili-giây** | Mốc thời điểm scan |

Theo tài liệu REST API, payload report yêu cầu `title`, `details` và `report_type`; phần `data` cho phép tối đa **10 mục**. Không nhầm kiểu `DURATION` (mili-giây) với các ví dụ cũ có cách ghi “Duration (seconds)” gây hiểu sai đơn vị.

### 5.3. Ví dụ JSON report

```json
{
  "title": "Dependency security scan",
  "details": "Phát hiện 3 thư viện cần cập nhật trong phiên bản này.",
  "report_type": "SECURITY",
  "reporter": "example-security-scanner",
  "result": "FAILED",
  "link": "https://scanner.example.invalid/reports/123",
  "data": [
    {
      "title": "High findings",
      "type": "NUMBER",
      "value": 3
    },
    {
      "title": "Safe to merge?",
      "type": "BOOLEAN",
      "value": false
    },
    {
      "title": "Scan duration",
      "type": "DURATION",
      "value": 14000
    }
  ]
}
```

Ví dụ trên là **một report**, không ghi dòng tệp nào chứa lỗi. Người review muốn xem chi tiết theo dòng phải mở report hoặc nhận thêm annotation liên kết với report đó.

### 5.4. Đường dẫn xem và REST API

Trong PR, vào **Reports** từ thanh điều hướng trái hoặc xem card **Reports** ở thanh bên phải. Với Pipeline có report tích hợp, có thể mở pipeline run rồi chọn liên kết **# reports** ở phần chi tiết kết quả.

Các endpoint minh họa:

```text
GET https://api.bitbucket.org/2.0/repositories/{workspace}/{repo_slug}/commit/{commit}/reports
GET https://api.bitbucket.org/2.0/repositories/{workspace}/{repo_slug}/commit/{commit}/reports/{reportId}
PUT https://api.bitbucket.org/2.0/repositories/{workspace}/{repo_slug}/commit/{commit}/reports/{reportId}
```

`PUT` tạo mới hoặc cập nhật report theo một `reportId` **duy nhất trên commit**. Nên dùng tiền tố riêng theo hệ thống tạo report, chẳng hạn `securityscan-main`, để tránh ghi đè dữ liệu của công cụ khác. Các bản báo cáo được gắn với **một commit cụ thể**, không tự động dịch chuyển sang commit mới sau khi source branch có thêm thay đổi.

Nếu chưa cấu hình **pipe hoặc integration** đăng report, trang Reports có thể không có dữ liệu dù Pipelines đã chạy. **Tự động phát hiện kết quả test trong giao diện Pipelines** không có nghĩa Bitbucket sẽ tự chuyển tất cả test XML thành Code Insights report gắn commit.

## 6. Annotation — phát hiện tại tệp hoặc dòng mã

### 6.1. Quan hệ bắt buộc với report

**Annotation** là một finding thuộc về một report cụ thể. Ví dụ report `securityscan-main` phát hiện tại `src/auth/token.ts` dòng 42 có nguy cơ không kiểm tra thời hạn token.

Một annotation chứa:

- `external_id`: định danh riêng cho finding, hữu ích để cập nhật thay vì tạo trùng.
- `annotation_type`: `VULNERABILITY`, `CODE_SMELL` hoặc `BUG`.
- `summary`: mô tả ngắn gọn, có thể hành động.
- `details`: thông tin thêm hoặc hướng dẫn sửa.
- `path`: đường dẫn tệp tương đối so với gốc repository.
- `line`: số dòng được gắn nhãn trên phiên bản mã của **commit tương ứng**.
- `severity`: `CRITICAL`, `HIGH`, `MEDIUM` hoặc `LOW`.
- `result`: trạng thái finding, có thể là `PASSED`, `FAILED`, `IGNORED` hoặc `SKIPPED`.
- `link`: liên kết đến phân tích chi tiết trong công cụ gốc.

Hai trường bắt buộc theo hướng dẫn Code Insights là **`annotation_type`** và **`summary`**. `path` và `line` **không bắt buộc**: vì thế công cụ có thể ghi nhận finding ở cấp báo cáo hoặc tệp mà không ghim vào một dòng cụ thể.

### 6.2. Ví dụ JSON annotation

```json
{
  "external_id": "securityscan-a1b2c3d-001",
  "annotation_type": "VULNERABILITY",
  "summary": "Thiếu kiểm tra hạn sử dụng của access token",
  "details": "Kiểm tra exp trước khi chấp nhận token và thêm test hết hạn.",
  "severity": "HIGH",
  "result": "FAILED",
  "path": "src/auth/token.ts",
  "line": 42,
  "link": "https://scanner.example.invalid/findings/001"
}
```

JSON này **không phải bình luận code review do con người viết**. Nó là dữ liệu finding từ công cụ, được Bitbucket hiển thị khi có report, commit và đường dẫn tương ứng. Reviewer vẫn có thể tạo **inline comment/task** để yêu cầu tác giả xử lý: một annotation không tự tạo task hoặc tự đặt trạng thái **Changes requested**.

### 6.3. Vị trí hiển thị và các giới hạn

- Trong PR, mở **Files changed** và xem các nhãn annotation trên diff, có thể ở **dòng** hoặc **tệp**.
- Ở sidebar/report, mở card Report để xem tổng hợp các annotations mà công cụ đã đăng.
- Trong **PR Settings → Show → Annotations**, có thể bật/tắt hiển thị chú thích; hoặc dùng **More options → Hide annotations** nếu giao diện hỗ trợ.
- Khi công cụ gán `path`/`line` của một commit cũ, file bị đổi tên hoặc dòng không nằm trong diff hiện tại, annotation có thể không hiển thị tại dòng người xem mong đợi. Kiểm tra commit ID và đường dẫn trước.

Giới hạn theo tài liệu REST API: tối đa **1.000 annotations cho một report**; endpoint POST bulk cho phép tối đa **100 annotation trong mỗi request**. Mỗi finding cần `external_id` duy nhất trong phạm vi phù hợp để tránh dữ liệu chồng lên nhau.

### 6.4. Annotation không phải đoạn code mới

Ví dụ reviewer thấy dấu cảnh báo trên dòng `return verify(token)`. Cảnh báo đó nói rằng **công cụ đã xác định vấn đề tiềm năng** tại vị trí này trong phiên bản được quét, nhưng không chứng minh lỗi được **PR hiện tại** tạo ra. Nó có thể đã tồn tại trước khi branch được tách. Cần xem:

1. Dòng đó thuộc bản source commit nào?
2. Nó có nằm trong thay đổi mới của PR không, hay là vấn đề có sẵn?
3. Kết quả có phải false positive không?
4. Có test hoặc bằng chứng chứng minh tác động thực tế?

Không nên approve/decline chỉ dựa vào con số severity mà bỏ qua phạm vi, kết quả kiểm chứng và yêu cầu nghiệp vụ.

## 7. Khi nào report và build status mâu thuẫn?

Một PR có thể đồng thời:

- `unit-tests = SUCCESSFUL`.
- `integration-tests = SUCCESSFUL`.
- Report `Dependency security scan = FAILED`.
- Hai annotation `HIGH` trong tệp cấu hình dependency.

Điều này **không mâu thuẫn về dữ liệu**: unit/integration test đã chạy thành công, còn scanner tìm thấy vấn đề mà các test đó không kiểm tra.

| Tình huống | Cách hiểu đúng | Hành động đề xuất |
| --- | --- | --- |
| CI xanh, report security `FAILED` | Các build/job được công bố là thành công; scanner có findings | Đọc report, annotations; xác nhận mức độ rủi ro và lên kế hoạch sửa. |
| CI `FAILED`, report coverage `PASSED` | Kiểm tra coverage đạt ngưỡng nhưng job khác thất bại | Mở CI logs và xử lý job lỗi; không dùng coverage pass để phủ nhận build fail. |
| Report `FAILED` nhưng không có annotation | Có report tổng hợp nhưng không có finding theo dòng, hoặc scanner không gửi chúng | Đọc `details`, `data`, link tới scanner; kiểm tra tích hợp. |
| Có annotation `CRITICAL` nhưng build status xanh | Finding không tự thay build status | Kiểm tra chính sách bảo mật; nếu cần chặn merge phải có cơ chế kiểm soát tương ứng. |
| Không có report, Builds có dữ liệu | Có CI chạy nhưng chưa đăng Code Insights report | Kiểm tra pipe/integration hoặc REST Reports API. |
| Report trên commit cũ, PR đã push commit mới | Report gắn với commit cũ | Cho scanner chạy lại và đăng dữ liệu vào **latest source commit**. |
| Annotated path/dòng không hiển thị | Sai `path/line`, commit khác hoặc annotation đang ẩn | Đối chiếu commit và đường dẫn tệp, bật Annotations và mở report. |

**Quy tắc quan trọng:** Chỉ vì report `FAILED` không tự suy ra merge bị chặn. **Merge checks** là cơ chế riêng; điều kiện build thông thường xét **trạng thái build** của commit theo cấu hình. Nếu tổ chức muốn cưỡng chế kết quả security/coverage report, cần chọn một trong các phương án chính thức, chẳng hạn để pipeline **fail khi vượt ngưỡng** và công bố build status phù hợp, hoặc dùng **custom merge checks** được hỗ trợ theo gói/tích hợp. Không hứa rằng chỉ bật Code Insights là đủ để chặn merge.

## 8. Cách review PR có đủ cả ba lớp thông tin

### 8.1. Quy trình dành cho reviewer

1. Mở đúng PR; xác nhận **source/destination repository**, source branch và **latest commit hash**.
2. Xem **Builds** (hoặc **Commits → Builds**) và mở các job `FAILED`/`INPROGRESS`. Không chỉ nhìn một biểu tượng tổng hợp.
3. Mở **Reports**; đọc `report_type`, `result`, `details`, các metric và liên kết dashboard.
4. Trong **Files changed**, bật **Annotations** và xem những finding liên quan vùng mã được thay đổi.
5. Với finding nghiêm trọng, mở **View entire file**, kiểm tra bối cảnh, test, nguồn dữ liệu và phân quyền.
6. Nếu có lỗi thực sự, để lại **inline comment** hoặc tạo **PR task** với bước tái hiện/cách kiểm thử.
7. Đối chiếu **merge checklist**, approvals và branch restrictions trên branch đích.
8. Khi tác giả push commit mới, kiểm tra **build status/report mới của commit mới**; các kết quả cũ không thay thế vòng quét lại.

### 8.2. Ma trận đánh giá mức độ ưu tiên

| Loại tín hiệu | Mức quan tâm | Câu hỏi kiểm chứng |
| --- | --- | --- |
| Build fail | Cao | Step nào fail, có liên quan code PR hay vấn đề hạ tầng? |
| Report bảo mật `FAILED` | Rất cao | Vùng mã có được người dùng không tin cậy truy cập không, có false positive? |
| Annotation `CRITICAL` | Rất cao | Finding liên quan trực tiếp đến mã mới hay mã cũ? |
| Coverage giảm mạnh | Trung bình–cao | Đã có test cho luồng quan trọng và trường hợp lỗi chưa? |
| Code smell mức LOW | Tùy bối cảnh | Có ảnh hưởng maintainability hoặc che dấu bug không? |
| Report `PENDING` | Cần theo dõi | Công cụ đã chạy xong trên commit mới nhất chưa? |

Không dùng số lượng annotation để so chất lượng code giữa hai repository khác cấu hình scanner. Ngưỡng, quy tắc, số dòng quét và phạm vi khác nhau có thể làm số finding không so sánh trực tiếp được.

## 9. Tích hợp Bitbucket Pipelines và công cụ bên ngoài

### 9.1. Các luồng dữ liệu khác nhau

```text
bitbucket-pipelines.yml
        |
        +--> job unit tests
        |       +--> trạng thái pipeline / commit build status
        |
        +--> job dependency scan
                +--> tool xuất kết quả quét
                +--> upload report lên Code Insights Reports API
                +--> upload findings lên Annotations API
                +--> tùy policy: job exit code khác 0 nếu vượt ngưỡng

External CI (Jenkins/GitHub Actions khác môi trường)
        +--> đăng commit build status qua Commit Status API
        +--> tùy integration: đăng report/annotation riêng
```

Bitbucket Pipelines có thể phát hiện một số test XML (như JUnit/Surefire) và hiển thị kết quả trong giao diện Pipelines, nhưng **không mặc nhiên biến mọi test result thành Code Insights report của commit**. Nếu muốn report ở PR, cần dùng pipe/integration phù hợp hoặc chủ động gọi Reports API theo hướng dẫn nhà cung cấp. Tránh suy luận rằng cứ có `bitbucket-pipelines.yml` là có report.

### 9.2. Thiết kế report ID và annotation ID

Chọn `reportId` cố định cho từng công cụ trong một commit, chẳng hạn:

```text
reportId:     example-security-scan
annotationId: example-security-scan-001
commit:       a1b2c3d
```

API Reports cho phép **PUT** cùng endpoint để cập nhật report của commit. Vì thế:

- Dùng tiền tố tên hệ thống tránh collision với báo cáo từ ứng dụng khác.
- Không lấy **branch name** thay cho **commit hash** ở endpoint báo cáo.
- Không trộn annotation của nhiều commit trong cùng một lần upload.
- Nếu scan chạy lại trên commit đã có report, xem lại quy tắc cập nhật/xóa annotations cũ để tránh finding “ma”.
- Nếu PR có commit mới, cần scan lại và xuất bản report cho commit đó.

### 9.3. Mẫu endpoint API cho report và annotation

Lưu ý các lệnh `PUT/POST` dưới đây **thay đổi dữ liệu trên Bitbucket**. Chỉ đưa vào CI được ủy quyền và dùng token/identity phù hợp; không thử trên repo sản xuất chỉ để học.

```text
# 1. Tạo hoặc cập nhật report cho một commit
PUT /2.0/repositories/{workspace}/{repo_slug}/commit/{commit}/reports/{reportId}

# 2. Tạo hoặc cập nhật một annotation cho report
PUT /2.0/repositories/{workspace}/{repo_slug}/commit/{commit}/reports/{reportId}/annotations/{annotationId}

# 3. Upload nhiều annotations (tối đa 100 mỗi request)
POST /2.0/repositories/{workspace}/{repo_slug}/commit/{commit}/reports/{reportId}/annotations

# 4. Truy vấn chỉ đọc, an toàn khi có quyền và scope
GET /2.0/repositories/{workspace}/{repo_slug}/commit/{commit}/reports
GET /2.0/repositories/{workspace}/{repo_slug}/commit/{commit}/reports/{reportId}/annotations
```

Các endpoint trên sử dụng host `https://api.bitbucket.org`. Với các thao tác đọc, có thể thử qua API explorer hoặc client của công ty đã được xác thực. Tạo/cập nhật cần **quyền truy cập repository và cơ chế xác thực/scopes phù hợp theo API hiện hành**; không giả định một token chỉ có quyền đọc cho phép ghi trong mọi trường hợp.

### 9.4. Xác thực và bảo mật

Atlassian mô tả một **proxy nội bộ** trong Pipelines tại `localhost:29418` có thể bổ sung header xác thực cho Reports API; pipe chạy trong container có địa chỉ proxy tương ứng theo tài liệu. Đó là giải pháp dành cho **ngữ cảnh Pipeline** được Bitbucket hỗ trợ, không phải endpoint công cộng có thể truy cập từ máy cá nhân.

Với hệ thống CI ngoài Bitbucket:

- Dùng xác thực và scope ít quyền nhất, lưu token trong secret store/secured variables.
- Không hardcode token vào `bitbucket-pipelines.yml`, commit, URL hay log.
- Chỉ xuất bản link/report khi reviewer có thể truy cập dữ liệu hợp pháp; tránh lộ dữ liệu khách hàng hoặc chi tiết khai thác lỗ hổng.
- Sử dụng HTTPS khi giao tiếp với API từ bên ngoài.
- Không cấp runner hoặc webhook quyền mở rộng chỉ để lấy report; kiểm tra ranh giới giữa mã PR không tin cậy và secrets.

## 10. Merge checks và Code Insights: đâu là điều kiện cưỡng chế?

Bitbucket cho phép cấu hình **merge checks** như số approvals, build thành công trên commit mới nhất, không có build fail/đang chạy và không còn PR tasks. **Branch permissions** kiểm soát ai có quyền merge. Những quy tắc này khác với kết quả `PASSED/FAILED` của Code Insights report.

| Cơ chế | Có thể chặn merge trong cấu hình phù hợp? | Điều kiện |
| --- | --- | --- |
| Branch permissions — Merge access via pull requests | Có | Người thao tác không thuộc nhóm được merge. |
| Merge check yêu cầu build thành công | Có, khi enforcement hỗ trợ và được bật | Trạng thái build trên **commit mới nhất** không đáp ứng. |
| Code Insights report `result=FAILED` | **Không tự động** | Muốn chặn dựa trên kết quả phân tích phải tích hợp logic vào CI hoặc custom check phù hợp. |
| Annotation `severity=CRITICAL` | **Không tự động** | Reviewer phải đánh giá; cần chính sách bổ sung để cưỡng chế. |
| PR task chưa giải quyết | Có thể nếu merge check tương ứng bắt buộc | Task vẫn mở. |
| CI job fail do scanner trả exit code khác 0 | Có thể thông qua build check | Cần công bố status đúng commit và bật enforcement phù hợp. |

Trong Bitbucket Cloud, cấu hình merge check **chỉ khuyến nghị** có thể hiển thị cảnh báo mà người có quyền merge vẫn tiếp tục. Với gói hỗ trợ như **Premium**, tùy chọn **Prevent a merge with unresolved merge checks** có thể cưỡng chế những check chưa đạt. Trước khi tuyên bố một policy “bắt buộc”, hãy kiểm tra **gói hiện tại, thiết lập enforce, nhánh đích, trạng thái commit mới nhất** và kết quả thử nghiệm.

**Ví dụ:** Scanner tạo report `SECURITY / FAILED`, nhưng Pipelines vẫn trả `SUCCESSFUL` do script chỉ log lỗi rồi kết thúc với exit code 0. Merge check “1 successful build” có thể đạt, mặc dù report bảo mật thất bại. Muốn pipeline fail theo ngưỡng, script phải kiểm tra kết quả scanner và trả exit code lỗi đúng quy trình; không chỉ đổi chữ `result` trong Code Insights report.

## 11. Xử lý sự cố thường gặp

| Triệu chứng | Nguyên nhân khả dĩ | Hướng kiểm tra |
| --- | --- | --- |
| PR có Builds nhưng **Reports trống** | Chưa cài pipe/integration hoặc không gọi Reports API | Kiểm tra bước đăng report, `reportId`, commit hash và response API. |
| Report xuất hiện nhưng không có annotation | Tool chỉ tạo report, findings chưa upload hoặc không có finding | Kiểm tra annotation endpoint, JSON và dữ liệu nguồn. |
| Có annotation trong report nhưng không thấy trên diff | Annotations bị ẩn, sai path/line, commit cũ hoặc dòng không có trong diff | Bật Annotations, đối chiếu full file, commit mới nhất và đường dẫn. |
| Build xanh nhưng report `FAILED` | CI và scanner đánh giá **hai điều khác nhau** | Đọc log CI và report; kiểm tra ngưỡng scanner/exit code. |
| PR thiếu build status dù CI bên ngoài đã chạy | Status đăng sai commit hoặc `refname` không đúng source branch | Kiểm tra commit ID, key, nhánh, API response và quyền token. |
| `GET` báo 401/403 | Token không hợp lệ, thiếu scope hoặc không có quyền repo | Xác minh cách xác thực/scopes theo API, không chèn token vào log. |
| `GET` trả 404 cho report | Commit/repo/report ID sai hoặc không truy cập được | Kiểm tra đúng repository slug, hash, id; kiểm tra quyền repo private. |
| `PUT` report lỗi 400 | JSON thiếu trường bắt buộc hoặc giá trị type/result không hợp lệ | Kiểm tra `title/details/report_type` và kiểu dữ liệu mỗi metric. |
| `POST` annotations lỗi do số lượng | Upload vượt 100 findings/đợt hoặc ID trùng/JSON không hợp lệ | Chia batch tối đa 100, bảo đảm `external_id` riêng và trường `annotation_type/summary`. |
| Cảnh báo annotation sai dòng | `path` không tương ứng với revision hoặc file đã đổi tên | Gắn report đúng commit, cập nhật path và line theo revision. |
| Report kết quả mới vẫn hiển thị số liệu cũ | Chạy lại scan trên commit khác hoặc ghi sai `reportId` | Đối chiếu hash trong API URL, timestamp report và branch source. |
| Merge vẫn thực hiện dù report `FAILED` | Report không tự sinh merge check, hoặc build check chưa enforce | Kiểm tra chính sách scanner/CI, merge checks và enforcement của workspace. |

**Thứ tự xử lý nên dùng:** (1) đúng repo và commit? → (2) công cụ có thực sự gửi status/report/annotations? → (3) API có phản hồi thành công? → (4) report/annotation có tồn tại qua GET? → (5) giao diện có đang ẩn annotations? → (6) merge checks đã cấu hình và enforce chưa?

## 12. Bài thực hành: đọc ba lớp tín hiệu

### Tình huống

PR `#36` của repository `nhom-san-pham/api-service` đề xuất merge `feature/login` vào `main`. Commit mới nhất là `a1b2c3d`. Hệ thống công bố:

```text
COMMIT BUILD STATUSES
  ci-unit-tests         SUCCESSFUL
  ci-integration        SUCCESSFUL

CODE INSIGHTS REPORTS
  Security scan         FAILED
  Code coverage         PASSED (74%)

ANNOTATIONS của Security scan
  HIGH   src/auth/token.ts:42  Không kiểm tra exp trước khi chấp nhận token
  LOW    src/auth/log.ts:18    Log có thể in quá nhiều dữ liệu
```

Bạn được giao review trước khi PR vào nhánh bảo vệ `main`.

### Bài tập A — Xác định loại dữ liệu

Điền bảng:

| Thông tin | Thuộc loại nào? | Gắn vào đối tượng nào? |
| --- | --- | --- |
| `ci-unit-tests SUCCESSFUL` | ... | ... |
| `Security scan FAILED` | ... | ... |
| `src/auth/token.ts:42 HIGH` | ... | ... |
| `Coverage 74%` | ... | ... |

**Đáp án:** Dòng thứ nhất là **build status gắn commit**. Dòng hai là **report với result FAILED**, gắn commit/report ID. Dòng ba là **annotation thuộc Security report**, có path/line và severity. Dòng bốn là **metric trong Coverage report**, không phải trạng thái build nếu không được đăng riêng dưới dạng commit status.

### Bài tập B — Đọc PR như reviewer

1. Xác minh source branch và commit `a1b2c3d` có đúng bản đang review không.
2. Mở Builds, xem unit/integration tests đã chạy trên commit mới nhất chưa.
3. Mở Reports, đọc Security report và Coverage report; kiểm tra tiêu chí đánh giá của scanner.
4. Bật Annotations trên **Files changed**, mở `token.ts` dòng 42 và `log.ts` dòng 18 (hoặc xem report nếu dòng không ở diff).
5. Đọc đầy đủ hàm kiểm tra token và test tương ứng; tìm bằng chứng về khả năng chấp nhận token hết hạn.
6. Với phát hiện thật, tạo comment/task có đường dẫn, rủi ro, cách tái hiện và yêu cầu test hoặc sửa logic.
7. Kiểm tra chính sách merge: build check có bắt buộc không, scanner có làm CI fail không, và đã bật enforcement chưa.
8. Sau khi tác giả push commit mới, yêu cầu scan/test lại **trên commit mới nhất** trước khi approve.

### Bài tập C — Đề xuất chính sách

Nhóm muốn “PR không merge nếu scanner báo lỗ hổng HIGH trở lên”. Hãy đề xuất cơ chế:

- Định nghĩa ngưỡng scanner và loại false positive được chấp nhận.
- Job CI kiểm tra số findings theo ngưỡng, trả **exit code fail** khi ngưỡng không đạt.
- Công bố **build status đúng commit** để build merge check nhìn thấy.
- Gửi **Code Insights report/annotation** giúp reviewer xem chi tiết tại dòng mã.
- Cấu hình **merge check bắt buộc** trên branch đích trong gói hỗ trợ; kiểm tra permission và enforcement bằng PR thử nghiệm.

Đáp án quan trọng: **Không chỉ gắn `result=FAILED` vào report rồi cho rằng Bitbucket tự chặn merge.** Report là bằng chứng review; policy cần cơ chế thực thi riêng.

### Biên bản review đề xuất

```text
Workspace / repository: [đúng repository]
PR / destination branch: [PR ID] / [branch]
Latest source commit: [hash]
Build statuses: [key, state, commit, URL nếu được phép]
Code Insights reports: [ID, report_type, result, timestamp]
Annotations trọng yếu: [path, line, severity, summary]
Đã đối chiếu: [test, diff, scanner dashboard]
Merge checks: [các điều kiện đang enforce]
Kết luận: [Đạt / Cần sửa / Chưa đủ bằng chứng]
Việc cần làm: [task/reviewer/điều kiện để kiểm tra lại]
```

Không đưa token, log chứa secret hoặc dữ liệu khách hàng vào biên bản.

## 13. Câu hỏi tự kiểm tra

1. `SUCCESSFUL` của commit status có đồng nghĩa `PASSED` của Code Insights report không?
2. Vì sao report có thể tồn tại mà không có annotation?
3. Một annotation có bắt buộc `path` và `line` không?
4. Có thể tạo bao nhiêu annotations cho một report và tối đa bao nhiêu mỗi POST bulk?
5. Tại sao phải gắn report vào **commit hash** thay vì chỉ gắn tên nhánh?
6. Nếu Bitbucket Pipelines có test XML, Code Insights report có tự xuất hiện không?
7. Khi annotation không hiện trên Files changed, bạn nên kiểm tra những gì?
8. Vì sao report `FAILED` không mặc nhiên chặn PR merge?
9. Nếu job security scan thất bại nhưng script trả exit code 0, merge check chỉ theo build status có phát hiện rủi ro không?
10. Bạn sẽ làm gì khi PR đã có commit mới sau lần security scan trước?

## 14. Checklist hoàn thành

- [ ] Tôi phân biệt được **build status**, **Code Insights report** và **annotation**.
- [ ] Tôi biết ba nhóm endpoint Commit statuses, Reports và Report annotations.
- [ ] Tôi đọc được `key/state` của build và `report_type/result/data` của report.
- [ ] Tôi hiểu annotation có thể gắn path/line nhưng không bắt buộc.
- [ ] Tôi biết mở Builds, Reports, Files changed và bật/tắt Annotations trên PR.
- [ ] Tôi biết report có thể hiển thị metric và annotations; build status không chứa các findings theo dòng.
- [ ] Tôi biết tình huống CI xanh nhưng report lỗi và cách điều tra riêng từng tín hiệu.
- [ ] Tôi nhớ giới hạn 1.000 annotations/report và 100 annotations/mỗi POST bulk.
- [ ] Tôi biết commit mới cần build/scan mới và phải đối chiếu latest source commit.
- [ ] Tôi hiểu kết quả Code Insights không tự tạo merge check bắt buộc.
- [ ] Tôi biết cách đưa scanner vào CI và enforcement đúng chính sách, không cấp quyền dư thừa.
- [ ] Tôi không xuất bản secrets, đường dẫn nội bộ nhạy cảm hoặc dữ liệu khách hàng trong báo cáo.

Code Insights phát huy giá trị khi nhóm **tách rõ trạng thái thực thi CI, kết luận phân tích và vị trí phát hiện**. Nhờ vậy reviewer có thể đọc tín hiệu đúng ngữ cảnh, tạo công việc sửa lỗi có bằng chứng và phối hợp branch permissions, merge checks, Bitbucket Pipelines, webhook/runner một cách an toàn trước khi phát hành.

## Tài liệu tham khảo chính thức

- [Code Insights — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/code-insights/)
- [Bitbucket Cloud REST API: Commit statuses — Atlassian Developer](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-commit-statuses/)
- [Bitbucket Cloud REST API: Reports and annotations — Atlassian Developer](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-reports/)
- [Check build status in a pull request — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/check-build-status-in-a-pull-request/)
- [Review code in a pull request — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/review-code-in-a-pull-request/)
- [Convert Pipelines test reports into PR Code Insights reports — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/kb/convert-bitbucket-pipeline-test-reports-into-pull-requests-code-insight-reports/)
- [Integrate your build system with Bitbucket Cloud — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/integrate-your-build-system-with-bitbucket-cloud/)
- [Suggest or require checks before a merge — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/suggest-or-require-checks-before-a-merge/)
