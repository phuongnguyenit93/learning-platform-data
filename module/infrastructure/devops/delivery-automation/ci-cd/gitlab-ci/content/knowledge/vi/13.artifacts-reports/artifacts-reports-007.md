# Báo cáo độ bao phủ, chất lượng và dạng báo cáo được hỗ trợ

Pipeline CI/CD không chỉ tạo ra gói build. Các job kiểm thử, phân tích mã nguồn và quét bảo mật còn tạo báo cáo giúp nhóm đánh giá chất lượng phần mềm trước khi merge hoặc phát hành. GitLab nhận diện các báo cáo này qua `artifacts:reports`, sau đó hiển thị dữ liệu trong giao diện pipeline, merge request hoặc khu vực tính năng tương ứng.

Bài học thuộc chương **Artifact và báo cáo** của module **DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI**. Module hướng dẫn thiết kế pipeline GitLab CI/CD bằng `.gitlab-ci.yml`, từ job, stage, rule và runner đến build, kiểm thử, đóng gói và triển khai. Người học cũng cần biết quản lý artifact, cache, secrets, merge request và môi trường phát hành để tự động hóa quy trình giao phần mềm an toàn. Bài học này tập trung vào báo cáo độ bao phủ, chất lượng và những định dạng báo cáo GitLab có thể xử lý.

## Mục tiêu

Sau bài học, bạn có thể:

- Phân biệt số liệu coverage trong log với coverage report dùng để hiển thị chi tiết theo dòng.
- Xuất và khai báo báo cáo JUnit, coverage và Code Quality.
- Nhận biết các nhóm báo cáo bảo mật và dữ liệu có cấu trúc được GitLab hỗ trợ.
- Chọn đúng định dạng, đường dẫn và khóa `artifacts:reports` cho từng công cụ.
- Kết hợp báo cáo với artifact thông thường để vừa hiển thị dữ liệu vừa tải file gốc.
- Đọc kết quả trong pipeline/merge request và xử lý trường hợp report không xuất hiện.

## 1. Vì sao cần báo cáo có cấu trúc?

Log của job thường chứa văn bản tự do. Con người có thể đọc log, nhưng GitLab khó trích xuất ổn định các test case, tỷ lệ coverage hoặc phát hiện chất lượng từ một đoạn văn bản bất kỳ. Báo cáo có cấu trúc cung cấp dữ liệu theo định dạng mà GitLab nhận diện được.

Ví dụ, một job kiểm thử có thể tạo ba loại đầu ra:

| Đầu ra | Nội dung | Cách dùng |
| --- | --- | --- |
| Job log | Lệnh đã chạy, thông báo và lỗi | Điều tra chi tiết quá trình thực thi |
| JUnit report | Test suite, test case, thời lượng và failure | Hiển thị kết quả kiểm thử trong GitLab |
| Coverage report | Phần trăm và vị trí dòng mã được thực thi | Hiển thị mức bao phủ và thay đổi coverage theo dòng khi được hỗ trợ |

Một job có thể vừa khai báo `artifacts:reports` để GitLab phân tích dữ liệu, vừa khai báo `artifacts:paths` để lưu file báo cáo trong archive cho người có quyền tải xuống. Hai mục đích này bổ sung cho nhau.

## 2. Coverage có hai cách tích hợp chính

Trong GitLab CI/CD, cần phân biệt:

- `coverage`: biểu thức chính quy trích xuất tỷ lệ coverage từ output của job log. GitLab dùng giá trị này để hiển thị tỷ lệ coverage của job/pipeline và theo dõi thay đổi qua các pipeline.
- `artifacts:reports:coverage_report`: khai báo file báo cáo có cấu trúc, cho phép GitLab phân tích dữ liệu coverage theo file và dòng mã để hiển thị thông tin chi tiết trong diff khi tính năng hỗ trợ.

Hai cách này không thay thế nhau. `coverage` đọc một con số từ log; `coverage_report` đọc file XML theo định dạng được hỗ trợ.

### Xuất coverage report dạng Cobertura

Ví dụ với Python và `pytest-cov`:

```yaml
python_coverage:
  stage: test
  image: python:3.12
  script:
    - pip install pytest pytest-cov
    - pytest --cov=src --cov-report=term --cov-report=xml:coverage.xml
  coverage: '/TOTAL\s+\d+\s+\d+\s+(\d+(?:\.\d+)?%)/'
  artifacts:
    reports:
      coverage_report:
        coverage_format: cobertura
        path: coverage.xml
    paths:
      - coverage.xml
    expire_in: 1 week
```

Trong ví dụ:

- `pytest --cov-report=term` in bảng coverage ra log để `coverage` có thể trích xuất tỷ lệ tổng.
- `pytest --cov-report=xml:coverage.xml` tạo file XML theo định dạng Cobertura mà GitLab hỗ trợ cho coverage report.
- `coverage_format: cobertura` khai báo định dạng file.
- `path` chỉ tới file được tạo trong workspace của job.
- `paths` lưu thêm file XML trong artifact archive để tải xuống nếu cần.

Biểu thức `coverage` phải khớp với output thực tế của phiên bản công cụ đang dùng. Hãy chạy lệnh trong môi trường tương ứng và kiểm tra dòng tổng coverage trước khi chọn regex. Nếu log không có dòng khớp, GitLab không trích xuất được giá trị coverage dù file XML vẫn có thể được xử lý.

### Coverage report dạng JaCoCo

Với dự án Java dùng Maven và JaCoCo, job có thể xuất file XML rồi khai báo `jacoco`:

```yaml
java_coverage:
  stage: test
  image: maven:3.9-eclipse-temurin-21
  script:
    - mvn test jacoco:report
  artifacts:
    reports:
      coverage_report:
        coverage_format: jacoco
        path: target/site/jacoco/jacoco.xml
    paths:
      - target/site/jacoco/jacoco.xml
    expire_in: 1 week
```

Đường dẫn giả định theo cấu hình Maven/JaCoCo thông dụng. Nếu project đổi `build directory`, tên module hoặc vị trí report, cần cập nhật `path` tương ứng. Với multi-module project, hãy xác định report XML nào chứa dữ liệu cần hiển thị và kiểm tra đường dẫn trên runner.

### Chọn coverage metric phù hợp

Coverage có thể được tính theo dòng, câu lệnh, nhánh hoặc hàm. Một tỷ lệ tổng cao không đảm bảo các luồng quan trọng đều được kiểm thử. Ví dụ, line coverage 90% vẫn có thể bỏ qua nhánh xử lý lỗi thanh toán hoặc điều kiện phân quyền.

Hãy thống nhất metric trong nhóm, xem xét branch coverage cho logic có nhiều nhánh và đọc phần thay đổi coverage theo diff. Không nên đặt mục tiêu coverage chỉ để tăng con số; cần đánh giá chất lượng assertion và các trường hợp biên của test.

## 3. Báo cáo kiểm thử JUnit

JUnit là định dạng XML phổ biến để biểu diễn test suite và test case. Nhiều framework có thể xuất JUnit XML trực tiếp hoặc thông qua plugin. GitLab đọc file này khi khai báo `artifacts:reports:junit`.

Ví dụ:

```yaml
unit_tests:
  stage: test
  image: python:3.12
  script:
    - pip install pytest
    - mkdir -p reports
    - pytest --junitxml=reports/junit.xml
  artifacts:
    when: always
    reports:
      junit: reports/junit.xml
    paths:
      - reports/junit.xml
    expire_in: 1 week
```

`reports:junit` cho phép GitLab hiển thị số test thành công, thất bại, bị bỏ qua và thông tin lỗi trong giao diện hỗ trợ. `when: always` ở ví dụ điều khiển artifact thông thường trong `paths`; GitLab xử lý report artifact riêng và cố gắng thu thập report kể cả khi job thất bại, miễn là file đã được tạo và runner hoàn tất bước upload.

Một report JUnit tối thiểu có thể trông như sau:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<testsuites>
  <testsuite name="unit" tests="2" failures="1" errors="0" skipped="0">
    <testcase classname="calculator" name="adds_numbers" time="0.01" />
    <testcase classname="calculator" name="rejects_invalid_input" time="0.02">
      <failure message="Expected TypeError">Unexpected value was accepted</failure>
    </testcase>
  </testsuite>
</testsuites>
```

Định dạng JUnit có một số biến thể giữa framework. Hãy dùng reporter được GitLab hỗ trợ, đảm bảo XML hợp lệ và đường dẫn report tồn tại. Nếu test runner dừng trước khi tạo XML, GitLab không thể hiển thị các test case dù job có khai báo `reports:junit`.

## 4. Báo cáo chất lượng mã (Code Quality)

Code Quality report chứa các phát hiện về chất lượng mã, chẳng hạn độ phức tạp, code smell, đoạn mã trùng lặp hoặc quy tắc lint. GitLab nhận báo cáo theo định dạng JSON tương thích Code Climate khi khai báo `artifacts:reports:codequality`.

Ví dụ cấu hình:

```yaml
code_quality:
  stage: test
  image: alpine:3.21
  script:
    - ./scripts/run-code-quality.sh --format codeclimate --output gl-code-quality-report.json
    - test -s gl-code-quality-report.json
  artifacts:
    reports:
      codequality: gl-code-quality-report.json
    paths:
      - gl-code-quality-report.json
    expire_in: 1 week
```

Script `run-code-quality.sh` là ví dụ minh họa; cần thay bằng công cụ thực tế có khả năng xuất JSON theo định dạng GitLab hỗ trợ. Chỉ đặt tên file là `gl-code-quality-report.json` không làm cho nội dung trở thành report hợp lệ.

Một phát hiện đơn giản theo định dạng Code Climate có dạng:

```json
[
  {
    "description": "Avoid duplicated validation logic",
    "check_name": "duplication",
    "fingerprint": "a8f4f2d3-example-stable-fingerprint",
    "severity": "minor",
    "location": {
      "path": "src/checkout.py",
      "lines": {
        "begin": 42
      }
    }
  }
]
```

Các trường như `description`, `check_name`, `fingerprint`, `severity` và `location` giúp GitLab xác định phát hiện và vị trí trong repository. `fingerprint` cần ổn định cho cùng một vấn đề qua các lần chạy để hệ thống có thể đối chiếu phát hiện giữa các pipeline. Dùng severity theo tập giá trị được định dạng hỗ trợ, thường gồm `info`, `minor`, `major`, `critical` và `blocker`.

Code Quality report có thể được dùng để so sánh phát hiện mới và đã tồn tại trong merge request. Hãy đảm bảo đường dẫn trong `location.path` tương đối từ thư mục gốc repository và trỏ tới file có trong commit đang kiểm tra.

## 5. Các nhóm báo cáo khác GitLab có thể nhận

Ngoài JUnit, coverage và Code Quality, `artifacts:reports` còn hỗ trợ các nhóm dữ liệu có cấu trúc khác. Tên khóa và định dạng cụ thể phải khớp với schema mà GitLab quy định.

| Nhóm report | Khóa thường gặp | Mục đích |
| --- | --- | --- |
| Security scanning | `sast`, `secret_detection`, `dependency_scanning`, `container_scanning`, `dast`, `api_fuzzing`, `coverage_fuzzing` | Hiển thị phát hiện bảo mật từ công cụ quét mã, secrets, dependency, container hoặc kiểm thử động |
| Performance | `browser_performance`, `load_performance` | Lưu kết quả đo hiệu năng trình duyệt hoặc tải hệ thống |
| Metrics | `metrics` | Đưa số liệu tùy chỉnh vào pipeline để theo dõi |
| Terraform | `terraform` | Báo cáo thay đổi plan của Terraform theo định dạng GitLab hỗ trợ |
| Requirements | `requirements` | Liên kết kết quả thực thi với yêu cầu được quản lý trong GitLab |
| Annotations | `annotations` | Thêm annotation và liên kết bổ sung vào job |
| Dotenv | `dotenv` | Chuyển các biến không nhạy cảm từ job tạo report tới job nhận artifact |

Khả năng hiển thị, điều kiện sử dụng và mức license có thể khác nhau theo phiên bản GitLab, gói dịch vụ và cấu hình instance. Trước khi tích hợp một report cụ thể, hãy xác nhận khóa `artifacts:reports` và định dạng đầu vào mà phiên bản GitLab của tổ chức hỗ trợ.

### Ví dụ khai báo nhiều loại report

Một job có thể tạo nhiều report nếu công cụ và định dạng tương ứng có sẵn:

```yaml
quality_and_security:
  stage: test
  script:
    - ./scripts/run-quality.sh --output gl-code-quality-report.json
    - ./scripts/run-secret-scan.sh --output gl-secret-detection-report.json
  artifacts:
    reports:
      codequality: gl-code-quality-report.json
      secret_detection: gl-secret-detection-report.json
    paths:
      - gl-code-quality-report.json
      - gl-secret-detection-report.json
    expire_in: 1 week
```

Ví dụ giả định hai script tạo đúng schema mà GitLab yêu cầu. Trong môi trường thật, ưu tiên template hoặc analyzer được GitLab hỗ trợ nếu có; không tự tạo file giả để làm pipeline hiển thị trạng thái đạt.

## 6. Phân biệt `reports` và `paths`

Hai khai báo này có vai trò khác nhau:

| Khóa | Vai trò | Ví dụ |
| --- | --- | --- |
| `artifacts:reports` | Nói cho GitLab biết file là loại report nào để phân tích và hiển thị | `junit: reports/junit.xml` |
| `artifacts:paths` | Lưu file hoặc thư mục trong artifact archive để tải xuống hoặc bàn giao | `reports/` |

Ví dụ kết hợp:

```yaml
test:
  script:
    - ./scripts/test.sh --junit reports/junit.xml
  artifacts:
    reports:
      junit: reports/junit.xml
    paths:
      - reports/
```

GitLab phân tích `junit.xml` như JUnit report và đồng thời lưu thư mục `reports/` trong archive. Nếu chỉ khai báo `reports`, GitLab vẫn xử lý report theo cơ chế riêng; thêm `paths` khi người dùng cần tải file gốc hoặc job sau cần nhận file theo luồng artifact.

## 7. Đọc coverage và Code Quality trong merge request

Khi pipeline merge request tạo report hợp lệ, GitLab có thể trình bày thông tin liên quan trong giao diện merge request:

- Coverage report có thể cung cấp thông tin dòng được bao phủ hoặc không được bao phủ trong diff.
- Code Quality report có thể hiển thị phát hiện mới và phát hiện đã tồn tại để reviewer đánh giá tác động của thay đổi.
- JUnit report giúp xem test case thất bại và nguyên nhân trước khi merge.
- Security report có thể hiển thị lỗ hổng hoặc finding theo loại analyzer và tính năng GitLab được bật.

Report chỉ hữu ích khi được tạo từ đúng commit và đúng phạm vi thay đổi. Hãy bảo đảm job chạy trên commit merge request đang xét, file report được tạo sau khi kiểm tra hoàn tất và đường dẫn trong report khớp với cấu trúc repository.

Không nên coi việc không có finding là bằng chứng tuyệt đối rằng mã an toàn. Report có thể rỗng vì không có lỗi, nhưng cũng có thể rỗng do analyzer không chạy, cấu hình sai hoặc định dạng không được chấp nhận. Kiểm tra log của công cụ và trạng thái upload report trước khi kết luận.

## 8. Quy tắc bảo vệ dữ liệu trong report

Báo cáo có thể chứa tên file nội bộ, đoạn mã, dependency, URL, thông tin môi trường hoặc nội dung lỗi. Trước khi upload, hãy xem xét dữ liệu được tạo ra:

- Không đưa token, mật khẩu, private key hoặc biến môi trường nhạy cảm vào report.
- Không ghi payload người dùng, dữ liệu production hoặc thông tin cá nhân không cần thiết vào test output.
- Chỉ lưu những file cần thiết trong `artifacts:paths`.
- Đặt `expire_in` theo nhu cầu điều tra và lưu trữ.
- Kiểm tra quyền xem/tải artifact và report theo chính sách project.
- Với job từ mã không tin cậy, không cấp secrets chỉ để công cụ scan có thể truy cập tài nguyên nhạy cảm.

Report có thể được hiển thị rộng hơn dự kiến thông qua merge request hoặc pipeline. Hãy áp dụng nguyên tắc dữ liệu tối thiểu ngay từ công cụ tạo báo cáo.

## 9. Xử lý lỗi khi report không hiển thị

| Triệu chứng | Nguyên nhân có thể có | Cách xử lý |
| --- | --- | --- |
| Không có coverage percentage | Regex `coverage` không khớp output của công cụ | Xem log thực tế và điều chỉnh regex theo dòng tổng |
| Không có coverage theo dòng | Thiếu `coverage_report`, sai `coverage_format`, file không tồn tại hoặc XML không hợp lệ | Kiểm tra file Cobertura/JaCoCo, đường dẫn và log upload |
| JUnit report không xuất hiện | Test runner không tạo XML hoặc XML sai định dạng | Bật JUnit reporter và kiểm tra file trước khi job kết thúc |
| Code Quality không hiển thị finding | JSON không đúng schema, fingerprint không ổn định hoặc đường dẫn sai | Kiểm tra định dạng Code Climate và vị trí file trong repository |
| Report chỉ có trong log, không có giao diện | Chỉ in kết quả dạng text mà chưa khai báo report artifact | Xuất file theo định dạng được hỗ trợ và thêm `artifacts:reports` |
| Job thành công nhưng report rỗng | Công cụ không chạy đúng phạm vi hoặc không tạo phát hiện/test | Kiểm tra lệnh, cấu hình analyzer, file đầu vào và exit code |
| Artifact archive không có report file | Chỉ khai báo `reports` hoặc đường dẫn `paths` sai | Thêm `paths` nếu cần tải file gốc và kiểm tra đường dẫn |

Một quy trình chẩn đoán hiệu quả:

1. Xác nhận công cụ thực sự chạy và hoàn tất.
2. Kiểm tra file report được tạo tại đúng đường dẫn trong `$CI_PROJECT_DIR`.
3. Kiểm tra cú pháp và schema của XML/JSON bằng công cụ phù hợp.
4. Xác nhận khóa `artifacts:reports` và định dạng khớp loại report.
5. Đọc log upload artifact của runner.
6. Kiểm tra trang job, pipeline và merge request sau khi pipeline hoàn tất.

## 10. Ví dụ tổng hợp: kiểm thử, coverage và chất lượng mã

Ví dụ dưới đây chạy test Python, xuất JUnit, Cobertura coverage và Code Quality report:

```yaml
stages:
  - quality
  - test

code_quality:
  stage: quality
  image: python:3.12
  script:
    - ./scripts/run-code-quality.sh --format codeclimate --output gl-code-quality-report.json
    - test -s gl-code-quality-report.json
  artifacts:
    reports:
      codequality: gl-code-quality-report.json
    paths:
      - gl-code-quality-report.json
    expire_in: 1 week

python_tests:
  stage: test
  image: python:3.12
  script:
    - pip install pytest pytest-cov
    - mkdir -p reports
    - pytest --junitxml=reports/junit.xml --cov=src --cov-report=term --cov-report=xml:reports/coverage.xml
  coverage: '/TOTAL\s+\d+\s+\d+\s+(\d+(?:\.\d+)?%)/'
  artifacts:
    when: always
    reports:
      junit: reports/junit.xml
      coverage_report:
        coverage_format: cobertura
        path: reports/coverage.xml
    paths:
      - reports/junit.xml
      - reports/coverage.xml
    expire_in: 1 week
```

Các script và thư mục `src/` được giả định tồn tại trong repository. Nếu công cụ Code Quality khác được dùng, cần điều chỉnh lệnh để xuất đúng Code Climate JSON. Regex coverage phải được kiểm tra với output thực tế của `pytest-cov` và phiên bản đang cài. Khi job test thất bại sau khi tạo report, GitLab vẫn có thể nhận các report đã được tạo trong bước upload cuối; nếu job bị hủy hoặc file chưa tồn tại thì report tương ứng sẽ không có.

## Checklist hoàn thành

- [ ] Phân biệt `coverage` trích xuất phần trăm từ log với `coverage_report` đọc file chi tiết.
- [ ] Biết xuất Cobertura hoặc JaCoCo coverage report.
- [ ] Biết tạo và khai báo JUnit XML.
- [ ] Hiểu Code Quality report dùng định dạng JSON tương thích Code Climate.
- [ ] Nhận biết các nhóm security, performance, metrics, Terraform, requirements và dotenv reports.
- [ ] Phân biệt `artifacts:reports` với `artifacts:paths`.
- [ ] Biết kiểm tra file, schema, đường dẫn và log upload khi report không hiển thị.
- [ ] Không đưa secrets hoặc dữ liệu nhạy cảm vào báo cáo.

Khi tạo đúng định dạng và khai báo report rõ ràng, GitLab có thể biến kết quả test, coverage và phân tích chất lượng thành dữ liệu dễ xem xét trong pipeline và merge request, hỗ trợ nhóm đưa ra quyết định trước khi merge hoặc phát hành.
