# Tạo mã định danh cho test run và gắn với toàn bộ artifact

Một đợt kiểm thử thường tạo ra nhiều loại bằng chứng: kết quả từng test case, báo cáo JUnit hoặc HTML, log của runner, ảnh chụp màn hình, video, trace mạng, dữ liệu đo hiệu năng và thông tin môi trường. Khi một test thất bại, nhóm cần truy ngược các bằng chứng này về đúng lần chạy, đúng build và đúng cấu hình đã tạo ra chúng. Nếu mỗi công cụ lưu file theo cách riêng, không có mã định danh chung, việc tìm nguyên nhân có thể mất nhiều thời gian và dễ ghép nhầm bằng chứng từ các lần chạy khác nhau.

**Test Run ID** cung cấp một khóa liên kết xuyên suốt cho một lần thực thi kiểm thử. Mã này được tạo trước khi chạy test, truyền đến các job và công cụ liên quan, ghi vào kết quả và metadata của artifact, rồi dùng để tổ chức lưu trữ, truy vấn và truy vết. Mỗi artifact cần có một mối liên hệ rõ ràng với Test Run ID, cùng thông tin chi tiết hơn khi artifact chỉ thuộc một suite, worker, test case hoặc attempt cụ thể.

## 1. Test Run ID là gì?

Test Run ID là mã định danh duy nhất cho một lần điều phối thực thi kiểm thử. Một test run có thể gồm nhiều suite, job, shard, worker và test case. Các thành phần đó cùng chia sẻ Test Run ID để cho biết chúng thuộc cùng một chiến dịch thực thi.

Ví dụ, pipeline chạy regression trên ba môi trường. Mỗi môi trường có một job riêng, nhưng tất cả job được khởi tạo từ cùng một yêu cầu kiểm thử. Chúng dùng chung Test Run ID và có Execution ID riêng để phân biệt từng lần thực thi.

Mã định danh cần đáp ứng các đặc tính:

- **Duy nhất:** không trùng với một test run khác trong phạm vi hệ thống lưu trữ.
- **Ổn định:** không thay đổi trong suốt vòng đời của lần chạy, kể cả khi có nhiều job hoặc retry.
- **Không phụ thuộc tên file:** có thể dùng để tìm artifact dù file được đổi tên hoặc lưu ở hệ thống khác.
- **Có thể truyền đi:** runner, test framework, hệ thống báo cáo và kho artifact đều có thể nhận và ghi mã này.
- **Không chứa bí mật:** không mã hóa token, mật khẩu, dữ liệu cá nhân hoặc thông tin nhạy cảm vào ID.
- **Có thể truy vấn:** được lưu thành trường riêng trong metadata, kết quả test, log và bản ghi defect liên quan.

Không nên dùng thời gian chạy đơn lẻ, tên branch hoặc tên job làm Test Run ID. Nhiều lần chạy có thể bắt đầu cùng thời điểm, cùng branch hoặc cùng tên job. Các giá trị đó hữu ích làm metadata, nhưng không bảo đảm duy nhất.

## 2. Phân biệt các loại ID trong chu kỳ kiểm thử

Một hệ thống kiểm thử có thể có nhiều ID. Mỗi loại cần một trách nhiệm riêng để không nhầm lần chạy tổng thể với lần chạy một job hoặc một test case.

| ID | Phạm vi | Ví dụ mục đích |
|---|---|---|
| Test Run ID | Một lần điều phối chiến dịch kiểm thử | Liên kết toàn bộ suite, kết quả và artifact của lần chạy |
| Pipeline Run ID | Một lần thực thi pipeline CI/CD | Truy về workflow hoặc build đã khởi chạy kiểm thử |
| Build ID | Một lần tạo build phần mềm | Xác định mã nguồn và artifact được kiểm tra |
| Execution ID | Một job, suite, shard hoặc worker cụ thể trong test run | Phân biệt các nhánh thực thi song song |
| Attempt ID | Một lần thử chạy của một execution hoặc test case | Theo dõi retry mà không ghi đè kết quả trước đó |
| Test Case ID | Định danh ổn định của kịch bản kiểm thử | Theo dõi cùng một test qua nhiều lần chạy |
| Result ID | Một bản ghi kết quả thực thi cụ thể | Định danh kết quả của một test case trong một attempt |
| Artifact ID | Một file hoặc đối tượng bằng chứng cụ thể | Truy xuất báo cáo, log, ảnh chụp hoặc trace |
| Trace ID | Một chuỗi hoạt động được liên kết trong hệ thống quan sát | Theo dõi request qua nhiều dịch vụ trong một luồng kiểm thử |

Các ID này có quan hệ với nhau nhưng không thay thế nhau. Ví dụ, Build ID cho biết phần mềm nào được tạo; Test Run ID cho biết lần nào đã kiểm tra phần mềm đó; Artifact ID chỉ ra một bằng chứng cụ thể; Trace ID hỗ trợ theo dõi một request trong ứng dụng. Không nên dùng Trace ID làm Test Run ID vì một test run có thể tạo ra hàng nghìn trace.

Một cấu trúc quan hệ thường gặp:

```mermaid
flowchart TD
    R[Test Run ID] --> E1[Execution ID: UI suite]
    R --> E2[Execution ID: API suite]
    R --> E3[Execution ID: JVM suite]
    E1 --> A1[Attempt ID]
    E2 --> A2[Attempt ID]
    E3 --> A3[Attempt ID]
    A1 --> T1[Test Case Results]
    A2 --> T2[Test Case Results]
    A3 --> T3[Test Case Results]
    R --> M[Run Manifest]
    M --> F[Artifact IDs and locations]
```

Sơ đồ mô tả một test run có nhiều execution. Mỗi execution có thể có nhiều attempt; mỗi attempt chứa nhiều kết quả test và artifact. Trong một số công cụ, quan hệ có thể được lưu trực tiếp trong database hoặc chỉ mục artifact thay vì tạo đúng các đối tượng như sơ đồ.

## 3. Chọn cách tạo Test Run ID

Test Run ID nên được tạo ở tầng điều phối cao nhất, trước khi khởi chạy các suite hoặc job con. Các job con nhận lại cùng ID từ orchestrator; không tự tạo một Test Run ID mới cho từng test case hoặc từng worker.

### 3.1. Dùng UUID

UUID ngẫu nhiên là lựa chọn đơn giản, dễ triển khai và ít phụ thuộc nền tảng. Ví dụ:

```python
from uuid import uuid4

test_run_id = f"tr-{uuid4()}"
print(test_run_id)
```

Giá trị sinh ra có dạng `tr-xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx`. Xác suất trùng của UUID ngẫu nhiên đủ thấp cho hầu hết hệ thống test; nếu hệ thống có yêu cầu định danh nghiêm ngặt, vẫn nên đặt unique constraint ở kho lưu trữ và xử lý xung đột khi tạo bản ghi.

### 3.2. Dùng ULID hoặc UUID có thứ tự thời gian

ULID hoặc UUID phiên bản có tính sắp xếp theo thời gian có thể thuận tiện khi truy vấn và phân vùng dữ liệu theo thời điểm. Dù dùng loại nào, cần dùng thư viện triển khai chuẩn, không tự ghép timestamp và số ngẫu nhiên theo cách thiếu kiểm soát.

### 3.3. Kết hợp tiền tố dễ đọc và phần duy nhất

Có thể thêm tiền tố như `tr-` hoặc tên miền nghiệp vụ ngắn để người vận hành nhận biết đây là mã của test run. Tiền tố chỉ hỗ trợ đọc; phần duy nhất mới đảm bảo không trùng. Tránh nhúng email, tên người dùng, tên khách hàng hoặc branch có thể chứa thông tin nhạy cảm.

### 3.4. Không dùng timestamp làm ID duy nhất

Timestamp giúp sắp xếp và xác định thời điểm, nhưng hai pipeline có thể bắt đầu trong cùng một giây hoặc millisecond. Đồng hồ giữa các máy cũng có thể lệch. Hãy lưu `created_at` riêng ở định dạng UTC và dùng một ID có đặc tính duy nhất cho khóa liên kết.

## 4. Xác định ranh giới của một test run và cách xử lý retry

Trước khi triển khai, nhóm cần thống nhất thế nào là một test run. Quy ước rõ ràng giúp các hệ thống báo cáo không gộp nhầm các lần chạy và không làm mất lịch sử retry.

Một quy ước thực tế có thể là:

- Một lần orchestrator khởi chạy chiến dịch kiểm thử tạo một Test Run ID mới.
- Các suite, job, shard và worker được khởi chạy trong chiến dịch đó dùng chung Test Run ID.
- Mỗi job hoặc suite có Execution ID riêng.
- Mỗi lần retry tạo Attempt ID mới, nhưng giữ liên kết đến Test Run ID và Execution ID ban đầu.
- Nếu người dùng khởi chạy lại toàn bộ chiến dịch, tạo Test Run ID mới và có thể ghi `parent_run_id` trỏ đến lần chạy trước.

Ví dụ: `TR-A` chạy ba suite. Suite API thất bại ở attempt đầu do runner mất kết nối. Khi retry riêng suite API, lần retry vẫn thuộc `TR-A`, có Execution ID của suite API và Attempt ID mới. Nếu người vận hành chọn chạy lại toàn bộ regression sau khi có build mới, chiến dịch đó tạo `TR-B`; có thể ghi `parent_run_id: TR-A` để biểu diễn quan hệ giữa hai chiến dịch.

Không ghi đè artifact hoặc kết quả của attempt cũ khi retry. Lần chạy cũ là bằng chứng về điều đã xảy ra; lần chạy mới là bằng chứng của lần thử tiếp theo. Nếu công cụ CI tự tạo một pipeline attempt ID, lưu nó như metadata và ánh xạ vào quy ước Test Run ID của hệ thống kiểm thử.

## 5. Tạo ID và truyền qua toàn bộ luồng thực thi

Orchestrator nên tạo Test Run ID một lần rồi truyền nó đến tất cả thành phần tham gia. Cách truyền có thể là biến môi trường, tham số dòng lệnh, metadata của job, context object hoặc header trong request kiểm thử.

Một số tên trường phổ biến:

| Trường | Vai trò |
|---|---|
| `TEST_RUN_ID` | ID chung của toàn chiến dịch thực thi |
| `TEST_EXECUTION_ID` | ID của suite, job, shard hoặc worker |
| `TEST_ATTEMPT_ID` | ID của lần thử hiện tại |
| `TEST_CASE_ID` | ID ổn định của test case đang chạy |
| `PIPELINE_RUN_ID` | ID workflow CI/CD khởi chạy chiến dịch |
| `BUILD_ID` | ID build đang được kiểm tra |

Ví dụ đoạn mã tạo ID ở orchestrator và truyền cho tiến trình con:

```python
import os
import subprocess
from uuid import uuid4

test_run_id = f"tr-{uuid4()}"
child_env = os.environ.copy()
child_env["TEST_RUN_ID"] = test_run_id

subprocess.run(
    ["pytest", "tests/"],
    env=child_env,
    check=False,
)
```

Trong ví dụ này, tiến trình test nhận cùng `TEST_RUN_ID` qua môi trường. Với nhiều job trên nhiều máy, orchestrator cần lưu ID trong metadata pipeline và truyền cùng giá trị đến từng job. Không tạo ID độc lập trong từng job nếu chúng thuộc cùng một test run.

### 5.1. Truyền ID đến test framework

Test framework có thể đọc biến môi trường hoặc nhận fixture/context. Mỗi kết quả test nên ghi Test Run ID, Execution ID, Attempt ID và Test Case ID. Nếu framework hỗ trợ hook bắt đầu/kết thúc test, dùng hook để gắn metadata nhất quán thay vì yêu cầu từng test tự ghi thủ công.

### 5.2. Truyền ID qua request đến ứng dụng

Với API hoặc hệ thống phân tán, có thể truyền Test Run ID trong header hoặc trường metadata được hệ thống chấp nhận, ví dụ `X-Test-Run-ID`. Chỉ dùng header nội bộ đã được thống nhất; không ghi đè header chuẩn hoặc truyền ID vào endpoint production không được thiết kế để nhận metadata kiểm thử.

Nếu request được theo dõi bằng distributed tracing, giữ Trace ID và Test Run ID thành hai trường riêng. Trace ID theo dõi một request hoặc chuỗi hoạt động; Test Run ID gom nhiều request, test case và artifact trong cùng một lần chạy. Không dùng Test Run ID làm Trace ID nếu hệ thống tracing yêu cầu định dạng và vòng đời khác.

### 5.3. Gắn ID vào log có cấu trúc

Log nên có các trường định danh riêng để truy vấn:

```json
{
  "timestamp": "2026-12-11T10:15:30.125Z",
  "level": "ERROR",
  "message": "Checkout assertion failed",
  "test_run_id": "tr-6d5f9f72-9b8e-4e3a-92f0-2d1b3f9a8c10",
  "execution_id": "exec-api-01",
  "attempt_id": "attempt-02",
  "test_case_id": "TC-CHECKOUT-014",
  "build_id": "build-1842",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736"
}
```

Ví dụ trên minh họa các trường cần thiết. Log có thể được xuất ra JSON, structured event hoặc định dạng khác, miễn là các ID có thể truy vấn độc lập và không bị nối thành một chuỗi khó phân tích.

## 6. Tạo manifest để liên kết artifact

Manifest là bản ghi chỉ mục mô tả artifact thuộc một test run. Mỗi artifact nên có ID hoặc tham chiếu duy nhất, loại, vị trí lưu, thời điểm tạo, execution/attempt liên quan và checksum nếu cần xác minh tính toàn vẹn.

Những loại artifact thường gặp:

- Kết quả test: JUnit XML, JSON report, test management export hoặc kết quả từng test case.
- Báo cáo tổng hợp: HTML report, summary, coverage report hoặc quality gate result.
- Log: test runner, application, browser console, JVM, container và dịch vụ phụ thuộc.
- Bằng chứng giao diện: screenshot, video, file tải về hoặc ảnh chụp trạng thái lỗi.
- Dữ liệu chẩn đoán: network trace, HAR, distributed trace, thread dump, heap dump hoặc core dump khi phù hợp.
- Kết quả phi chức năng: performance metrics, benchmark, resource profile và security scan report.
- Metadata môi trường: browser/OS/JDK version, runner image digest, cấu hình đã resolve, seed/fixture version và trạng thái dịch vụ.

Không phải mọi loại artifact đều cần được tạo trong mọi lần chạy. Manifest phải thể hiện những gì thực sự được tạo, cùng trạng thái thiếu hoặc không áp dụng nếu chính sách yêu cầu. Không tạo một đường dẫn giả chỉ để làm đầy danh sách artifact.

Ví dụ manifest JSON:

```json
{
  "schema_version": "1.0",
  "test_run_id": "tr-6d5f9f72-9b8e-4e3a-92f0-2d1b3f9a8c10",
  "parent_run_id": null,
  "created_at": "2026-12-11T10:00:00Z",
  "finished_at": "2026-12-11T10:18:42Z",
  "status": "COMPLETED_WITH_FAILURES",
  "source": {
    "pipeline_run_id": "ci-92841",
    "build_id": "build-1842",
    "commit": "7f3c2a1",
    "artifact_digest": "sha256:<digest>"
  },
  "environment": {
    "profile": "staging",
    "browser": "Chromium <resolved-version>",
    "os_image": "<runner-image-digest>",
    "jdk_runtime": "<resolved-jdk-version>"
  },
  "artifacts": [
    {
      "artifact_id": "art-junit-api",
      "type": "junit-report",
      "uri": "<artifact-store>/tr-6d5f9f72-9b8e-4e3a-92f0-2d1b3f9a8c10/api/junit.xml",
      "execution_id": "exec-api-01",
      "attempt_id": "attempt-01",
      "sha256": "<checksum>"
    },
    {
      "artifact_id": "art-checkout-shot",
      "type": "screenshot",
      "uri": "<artifact-store>/tr-6d5f9f72-9b8e-4e3a-92f0-2d1b3f9a8c10/api/screenshots/checkout-failure.png",
      "execution_id": "exec-api-01",
      "attempt_id": "attempt-01",
      "test_case_id": "TC-CHECKOUT-014",
      "sha256": "<checksum>"
    }
  ]
}
```

Các giá trị trong ví dụ chỉ minh họa cấu trúc. `uri` cần trỏ đến vị trí thực tế trong artifact store; checksum phải được tính từ nội dung file đã lưu. `finished_at` có thể chưa có trong manifest đang chạy và chỉ được điền khi kết thúc.

### 6.1. Vì sao cần checksum?

Tên file và đường dẫn cho biết vị trí, nhưng không xác nhận nội dung có bị thay đổi hay hỏng trong quá trình truyền tải. SHA-256 có thể dùng để xác minh file nhận được khớp với file đã tạo. Checksum không thay thế chữ ký số hoặc cơ chế kiểm soát quyền truy cập, nhưng giúp phát hiện sai lệch nội dung và hỗ trợ đối chiếu artifact.

### 6.2. Một artifact có thể liên quan đến nhiều test

Một video hoặc log của cả suite có thể chứa bằng chứng cho nhiều test case. Khi đó, artifact liên kết với Test Run ID và Execution ID; có thể thêm danh sách Test Case ID hoặc timestamp range nếu công cụ hỗ trợ. Với screenshot chỉ thuộc một test, ghi thêm Test Case ID và Attempt ID. Không cần nhân bản file nếu một artifact dùng chung có thể được tham chiếu an toàn từ nhiều kết quả.

## 7. Tổ chức đường dẫn và tên artifact

Đường dẫn lưu trữ nên cho phép tìm toàn bộ artifact của một test run mà không cần dựa vào tên file riêng lẻ. Một cấu trúc tham khảo:

```text
test-runs/
  tr-6d5f9f72-9b8e-4e3a-92f0-2d1b3f9a8c10/
    manifest.json
    metadata/
      environment.json
      matrix.json
      configuration-redacted.json
    executions/
      exec-ui-01/
        attempt-01/
          junit.xml
          runner.log
          screenshots/
          videos/
      exec-api-01/
        attempt-01/
          junit.xml
          application.log
          traces/
    summary/
      report.html
      results.json
```

Thư mục và tên file ở đây chỉ là ví dụ. Nếu dùng object storage hoặc hệ thống quản lý test, có thể không có cấu trúc thư mục vật lý như trên. Điều quan trọng là mỗi artifact có một tham chiếu ổn định và có thể tìm ngược bằng Test Run ID.

Không đưa toàn bộ metadata vào tên file. Tên file nên ngắn và dễ đọc; các thuộc tính như browser, JDK, test case, attempt và checksum nên nằm trong manifest hoặc metadata riêng. Tránh ký tự đặc biệt, khoảng trắng không cần thiết và thông tin cá nhân trong object key.

## 8. Liên kết kết quả test, defect và hệ thống quản lý bằng chứng

Test Run ID có giá trị khi được dùng nhất quán ở mọi nơi cần truy vết. Một test result nên liên kết đến:

- Test Run ID và Execution ID.
- Attempt ID và Test Case ID.
- Build ID, commit và artifact digest.
- Matrix ID/revision hoặc cấu hình môi trường đã resolve.
- Kết quả, thời điểm bắt đầu/kết thúc và trạng thái.
- Artifact liên quan như report, log, screenshot hoặc trace.
- Defect ID hoặc incident ID nếu phát hiện vấn đề.

Khi mở defect, lưu Test Run ID, Test Case ID, build, môi trường và đường dẫn đến bằng chứng. Khi defect được sửa, test chạy lại trên build mới cần tạo test run mới hoặc theo quy ước rerun của nhóm, sau đó liên kết kết quả xác nhận với defect ban đầu. Nhờ vậy, người xem có thể so sánh lần phát hiện, lần sửa và lần xác minh.

Nếu dùng test management system, nên lưu Test Run ID thành trường có thể lọc và tìm kiếm. Nếu dùng CI report, thêm ID vào properties hoặc metadata của từng testcase. Nếu artifact được lưu ở nhiều hệ thống, manifest đóng vai trò chỉ mục trung tâm chứa các URI hoặc ID tham chiếu.

## 9. Quản lý vòng đời và trạng thái của test run

Test Run ID được tạo trước khi thực thi và tồn tại cho đến khi dữ liệu được lưu trữ hoặc hết thời hạn lưu giữ. Trạng thái test run nên phản ánh trạng thái điều phối, không chỉ kết quả pass/fail của test.

Một vòng đời đơn giản:

1. **Created:** tạo bản ghi run, ID và metadata ban đầu.
2. **Prepared:** xác minh build, môi trường, cấu hình và test suite đã sẵn sàng.
3. **Running:** các execution và test case đang thực thi, artifact được tạo dần.
4. **Finalizing:** thu thập kết quả từ các job, tính checksum, tạo manifest và kiểm tra tính đầy đủ.
5. **Completed:** đã hoàn tất việc thực thi và lưu artifact theo quy ước.
6. **Completed with failures:** đã hoàn tất thực thi nhưng có test fail hoặc quality gate không đạt.
7. **Blocked/Aborted:** không thể tiếp tục hoặc bị hủy; manifest vẫn cần ghi lý do và bằng chứng đã thu được.

Tên trạng thái thực tế có thể khác theo công cụ. Cần tách trạng thái điều phối (run status) khỏi kết quả chất lượng (test outcome). Một test run có thể hoàn tất về mặt kỹ thuật nhưng có nhiều test fail. Một test run bị blocked có thể chưa có đủ kết quả để đánh giá chất lượng.

### 9.1. Không để artifact mồ côi

Artifact mồ côi là file hoặc đối tượng được tạo nhưng không có liên kết đến Test Run ID hoặc manifest. Chúng khó truy tìm, dễ bị xóa nhầm và có thể gây lãng phí dung lượng. Pipeline nên kiểm tra rằng:

- Mọi artifact được tải lên đều có Test Run ID.
- Mọi artifact trong manifest có URI hoặc ID tồn tại.
- Mỗi URI có metadata khớp với run, execution và attempt tương ứng.
- Report tổng hợp chỉ tham chiếu kết quả thuộc đúng run.
- Artifact không được ghi đè bởi retry hoặc một test run khác.

Nếu một job bị hủy trước khi tải artifact, ghi nhận việc thiếu artifact nếu nó ảnh hưởng đến tiêu chí hoàn tất. Có thể dùng bước `always` hoặc cơ chế tương đương của CI để thu thập log cuối cùng, nhưng cần tránh ghi trạng thái hoàn tất khi việc finalize chưa thành công.

## 10. Bảo mật, quyền truy cập và thời hạn lưu trữ

Artifact kiểm thử có thể chứa dữ liệu nhạy cảm: token trong header, email, dữ liệu khách hàng, thông tin phiên, nội dung request/response hoặc ảnh chụp giao diện. Việc gắn Test Run ID giúp tìm bằng chứng nhanh hơn nhưng không tự động làm bằng chứng an toàn.

Áp dụng các nguyên tắc sau:

- Dùng dữ liệu giả lập hoặc đã ẩn danh trong môi trường kiểm thử.
- Che token, mật khẩu, cookie, private key và thông tin xác thực trước khi lưu log hoặc report.
- Không đưa bí mật vào Test Run ID, tên file, object key hoặc metadata công khai.
- Giới hạn quyền đọc artifact theo vai trò và nhu cầu công việc.
- Dùng truyền tải và lưu trữ có mã hóa theo chính sách tổ chức.
- Đặt thời hạn lưu giữ phù hợp với mục tiêu kiểm thử, yêu cầu kiểm toán và dung lượng.
- Ghi lại lịch sử truy cập hoặc tải xuống nếu hệ thống bằng chứng yêu cầu.
- Khi hết thời hạn, xóa hoặc ẩn danh artifact theo quy trình đã được phê duyệt; giữ lại metadata tối thiểu nếu cần truy vết.

Các file như HAR, video, heap dump hoặc core dump có thể chứa dữ liệu nhiều hơn dự kiến. Chỉ thu thập khi cần cho điều tra và lưu trong vùng có quyền truy cập phù hợp.

## 11. Ví dụ luồng tạo và liên kết artifact hoàn chỉnh

Giả sử một pipeline khởi chạy regression suite gồm UI, API và backend Java. Một luồng triển khai có thể thực hiện như sau:

1. Orchestrator tạo Test Run ID và bản ghi `Created`, đồng thời ghi Pipeline Run ID, Build ID, commit và Matrix revision.
2. Orchestrator truyền Test Run ID đến ba job. Mỗi job tạo Execution ID riêng và Attempt ID đầu tiên.
3. Các job xác minh browser/OS, JDK, profile và artifact digest thực tế. Metadata môi trường được ghi vào manifest hoặc file môi trường riêng.
4. Test framework ghi Test Run ID, Execution ID, Attempt ID và Test Case ID vào kết quả từng test.
5. Runner lưu JUnit report, log, screenshot, video hoặc trace theo đúng execution và attempt. Các file được upload vào artifact store với URI ổn định.
6. Khi một test fail, report ghi Result ID, Test Case ID, log và screenshot liên quan. Defect tạo ra tham chiếu đến Test Run ID và các artifact này.
7. Nếu một job retry, giữ Test Run ID, tạo Attempt ID mới và lưu artifact ở nhánh attempt mới.
8. Khi tất cả job kết thúc, bước finalize thu thập kết quả, xác minh artifact, tính checksum và tạo manifest cuối cùng.
9. Orchestrator cập nhật trạng thái run, kết quả tổng hợp và liên kết manifest vào hệ thống quản lý test.

Kết quả là từ một Test Run ID, người điều tra có thể đi đến từng execution, test case, attempt, defect và artifact mà không phải đoán tên file hoặc thời điểm tạo.

## 12. Sai sót thường gặp và cách phòng tránh

| Sai sót | Hệ quả | Cách phòng tránh |
|---|---|---|
| Tạo ID riêng trong từng job thuộc cùng chiến dịch | Không thể gom các kết quả thành một test run | Tạo ID ở orchestrator và truyền cho mọi job con |
| Dùng timestamp hoặc branch làm ID duy nhất | Có thể trùng hoặc không phân biệt được các lần chạy | Dùng UUID/ULID và lưu timestamp/branch thành metadata |
| Dùng lại Test Run ID cho lần chạy toàn bộ mới | Gộp nhầm bằng chứng và kết quả của hai chiến dịch | Tạo run ID mới, liên kết bằng `parent_run_id` khi cần |
| Ghi đè report khi retry | Mất bằng chứng của attempt cũ | Tạo Attempt ID mới và lưu artifact riêng |
| Chỉ gắn ID vào tên thư mục | Kết quả trong report hoặc log không thể truy vấn độc lập | Ghi ID thành trường metadata trong result, log và manifest |
| Không có manifest trung tâm | Khó biết artifact nào tồn tại hoặc thiếu | Tạo manifest và xác minh URI/checksum khi finalize |
| Để artifact không có Test Run ID | Bằng chứng mồ côi, khó truy vết | Yêu cầu metadata ID khi upload artifact |
| Trộn Trace ID với Test Run ID | Không thể phân biệt một request với cả chiến dịch | Lưu hai ID riêng và truyền đúng mục đích |
| Lưu log chứa bí mật hoặc dữ liệu cá nhân | Tăng nguy cơ lộ thông tin qua kho artifact | Redact dữ liệu và giới hạn quyền truy cập |
| Không kiểm tra artifact sau khi upload | Manifest có thể trỏ đến file thiếu hoặc hỏng | Kiểm tra tồn tại, checksum và metadata trước khi hoàn tất |

## 13. Checklist triển khai Test Run ID

- [ ] Đã định nghĩa rõ ranh giới của một test run.
- [ ] Đã chọn cơ chế tạo ID duy nhất và ổn định.
- [ ] ID được tạo một lần ở orchestrator trước khi khởi chạy job.
- [ ] Mọi suite, job, shard và worker thuộc cùng run nhận cùng Test Run ID.
- [ ] Execution ID và Attempt ID được quản lý riêng.
- [ ] Retry giữ liên kết run/execution nhưng tạo attempt mới.
- [ ] Lần chạy toàn bộ mới tạo Test Run ID mới và liên kết parent nếu cần.
- [ ] Kết quả từng test ghi Test Run ID, Test Case ID và attempt liên quan.
- [ ] Log và request metadata có thể truy vấn theo Test Run ID.
- [ ] Artifact có Artifact ID hoặc tham chiếu ổn định, URI và metadata liên kết.
- [ ] Manifest ghi build, commit, môi trường, cấu hình và danh sách artifact.
- [ ] Checksum được xác minh khi chính sách yêu cầu tính toàn vẹn.
- [ ] Bằng chứng được liên kết với defect và hệ thống quản lý test.
- [ ] Pipeline kiểm tra artifact mồ côi, thiếu file và metadata không khớp.
- [ ] Log và artifact đã được làm sạch bí mật, phân quyền và đặt thời hạn lưu trữ.

Test Run ID chỉ thực sự hữu ích khi được tạo nhất quán và đi theo toàn bộ vòng đời thực thi. Khi kết quả, log, cấu hình, môi trường và artifact đều mang cùng khóa liên kết, nhóm có thể tái lập lần chạy, điều tra lỗi nhanh hơn, so sánh các attempt và chứng minh rõ build nào đã được kiểm tra bằng bằng chứng nào.
