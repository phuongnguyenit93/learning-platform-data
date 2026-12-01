# Phản hồi kết quả kiểm thử và chất lượng ngay tại merge request

Merge request (MR) là nơi người viết thay đổi và reviewer cùng đánh giá mã trước khi hợp nhất. Nếu kết quả kiểm thử chỉ nằm trong log của runner, reviewer phải tự mở nhiều job và tìm từng file để hiểu thay đổi có an toàn hay không. GitLab có thể đưa trạng thái pipeline, kết quả JUnit, coverage, Code Quality và phát hiện bảo mật vào giao diện merge request thông qua report artifacts và các job CI phù hợp.

Bài học thuộc chương **Merge request pipeline** của module **DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI**. Module hướng dẫn thiết kế pipeline GitLab CI/CD bằng `.gitlab-ci.yml`, từ job, stage, rule và runner đến build, kiểm thử, đóng gói và triển khai. Người học cũng cần biết quản lý artifact, cache, secrets, merge request và môi trường phát hành để tự động hóa quy trình giao phần mềm an toàn. Bài học này tập trung vào cách đưa kết quả kiểm thử và chất lượng tới đúng MR, giúp contributor và reviewer nhận biết vấn đề ngay trong quá trình review.

## Mục tiêu

Sau bài học, bạn có thể:

- Giải thích các vị trí GitLab hiển thị phản hồi từ pipeline trong merge request.
- Xuất JUnit test report và đọc test summary trong MR.
- Đưa coverage percentage và coverage report vào MR để xem thay đổi theo dòng.
- Công bố Code Quality và security reports đúng định dạng.
- Phân biệt report dùng để hiển thị với job/policy thực sự chặn merge.
- Bảo đảm report thuộc đúng commit và đúng pipeline của MR.
- Thiết kế phản hồi ngắn gọn, có thể hành động và không làm lộ dữ liệu nhạy cảm.

## 1. Kết quả pipeline xuất hiện ở đâu trong merge request?

Khi MR pipeline chạy, GitLab liên kết pipeline với merge request tương ứng. Tùy loại report, phiên bản GitLab, cấu hình project và gói dịch vụ, thông tin có thể xuất hiện ở các khu vực khác nhau:

| Vị trí | Thông tin thường thấy | Người review dùng để làm gì |
| --- | --- | --- |
| Pipeline/status widget | Pipeline đang chạy, thành công hay thất bại; liên kết tới pipeline | Biết thay đổi đã qua các job bắt buộc hay chưa |
| Test summary | Tổng số test, test thất bại, lỗi và test bị bỏ qua từ JUnit | Xác định test nào cần điều tra |
| Coverage widget | Tỷ lệ coverage được trích xuất từ job log và thay đổi so với dữ liệu tham chiếu khi có | Nhận biết coverage tăng/giảm |
| Coverage diff annotations | Dòng mã được bao phủ hoặc chưa được bao phủ trong diff khi report hợp lệ | Tìm vùng code mới chưa có test |
| Code Quality widget | Phát hiện chất lượng mới hoặc thay đổi trong MR | Đánh giá code smell, độ phức tạp hoặc quy tắc lint |
| Security widget/report | Lỗ hổng mới, mức độ nghiêm trọng và thông tin finding từ analyzer được hỗ trợ | Đánh giá rủi ro bảo mật trước khi merge |
| Job/artifact links | Log, report gốc, file build và bằng chứng chẩn đoán | Xem chi tiết khi widget không đủ thông tin |

Không phải mọi project đều hiển thị tất cả widget. GitLab chỉ có thể trình bày dữ liệu khi pipeline tạo report đúng định dạng, job upload thành công và tính năng tương ứng được hỗ trợ/bật trên instance. Vì vậy, cần xác minh trên chính phiên bản GitLab của tổ chức.

## 2. Điều kiện để report gắn với đúng MR

Report chỉ hữu ích nếu GitLab có thể xác định nó thuộc pipeline và commit nào. Trước hết, project cần tạo merge request pipeline cho MR. Một job nên được chọn rõ ràng theo nguồn pipeline:

```yaml
mr_tests:
  stage: test
  script:
    - ./ci/run-tests.sh
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
```

`CI_PIPELINE_SOURCE == "merge_request_event"` xác định pipeline được tạo trong ngữ cảnh merge request. Cần có rule kích hoạt MR pipeline trong cấu hình gốc `.gitlab-ci.yml`; các job khác có thể được tổ chức trong file include.

Các nguyên tắc để report đúng ngữ cảnh:

- Chạy kiểm tra trên commit mà MR đang đề xuất hoặc merge result tương ứng, không dùng report cũ từ branch khác.
- Dùng `CI_MERGE_REQUEST_IID` để nhận diện MR trong phạm vi project và `CI_COMMIT_SHA` để nhận diện commit được job kiểm tra.
- Nếu dùng merged results pipeline hoặc merge train, hiểu rằng `CI_COMMIT_SHA` có thể đại diện cho commit hợp nhất tạm thời.
- Không lấy report từ cache làm kết quả kiểm thử hiện tại; report phải được tạo bởi job trong pipeline cần đánh giá.
- Khi contributor cập nhật source branch, chạy lại pipeline để reviewer xem kết quả của commit mới nhất.

Pipeline xanh của một commit cũ không chứng minh commit mới đã được kiểm tra. Hãy xem SHA/commit của pipeline trong MR trước khi dựa vào kết quả.

## 3. Hiển thị kết quả unit test bằng JUnit report

GitLab có thể phân tích JUnit XML để trình bày test summary và chi tiết test case. Hầu hết framework đều có plugin hoặc reporter để xuất JUnit XML.

Ví dụ với Python và `pytest`:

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
  allow_failure: false
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
```

Giải thích:

- `pytest --junitxml` tạo file XML chứa test suite và test case.
- `artifacts:reports:junit` yêu cầu GitLab phân tích file để hiển thị kết quả kiểm thử.
- `artifacts:paths` lưu file XML trong artifact archive để tải xuống khi cần.
- `when: always` giúp lưu artifact thông thường trong `paths` cả khi job thất bại, nếu runner hoàn tất bước upload.
- Report artifact được GitLab xử lý riêng và được thu thập bất kể trạng thái job, miễn là file đã được tạo và runner thực hiện được bước upload.

Nếu test thất bại, job thường trả exit code khác 0 và pipeline hiển thị thất bại. JUnit report giúp reviewer xem test case cụ thể thay vì chỉ thấy trạng thái đỏ.

### Định dạng JUnit cần hợp lệ

Một JUnit report tối giản có thể như sau:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<testsuites>
  <testsuite name="unit" tests="2" failures="1" errors="0" skipped="0">
    <testcase classname="cart" name="adds_item" time="0.01" />
    <testcase classname="cart" name="rejects_invalid_quantity" time="0.02">
      <failure message="Expected validation error">Invalid quantity was accepted</failure>
    </testcase>
  </testsuite>
</testsuites>
```

Các framework có thể tạo biến thể JUnit XML. Hãy dùng reporter được GitLab hỗ trợ, kiểm tra XML có thể parse và bảo đảm đường dẫn khớp với `artifacts:reports:junit`. Nếu file không được tạo khi test runner crash quá sớm, GitLab không thể hiển thị test summary.

### Đọc test feedback trong MR

Khi report được xử lý, reviewer có thể xem tổng số test và danh sách test thất bại trong khu vực test report của MR/pipeline. Một test failure hữu ích nên chỉ ra:

- Tên test suite và test case.
- Thông báo assertion hoặc exception.
- Vị trí code hoặc log cần xem tiếp.
- Liên kết tới job để mở stack trace đầy đủ.

Tránh ghi token, dữ liệu người dùng thật hoặc nội dung nhạy cảm vào assertion message. JUnit report có thể được hiển thị cho những người có quyền xem MR.

## 4. Đưa coverage percentage vào MR

GitLab có thể trích xuất tỷ lệ coverage từ job log bằng thuộc tính `coverage`. Giá trị này thường được hiển thị trong pipeline và merge request; GitLab có thể so sánh với coverage của target branch khi có dữ liệu tham chiếu phù hợp.

Ví dụ với `pytest-cov`:

```yaml
python_tests:
  stage: test
  image: python:3.12
  script:
    - pip install pytest pytest-cov
    - pytest --cov=src --cov-report=term --cov-report=xml:coverage.xml
  coverage: '/TOTAL\s+\d+\s+\d+\s+(\d+(?:\.\d+)?%)/'
  artifacts:
    paths:
      - coverage.xml
    expire_in: 1 week
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
```

`coverage` là regex trích xuất phần trăm từ output. Regex trong ví dụ cần được kiểm tra với output thực tế của phiên bản `pytest-cov` đang dùng; nếu dòng tổng có định dạng khác, cần điều chỉnh regex.

Coverage percentage giúp reviewer nhận ra thay đổi có ảnh hưởng tới độ bao phủ hay không. Tuy nhiên, con số tổng không cho biết test đã kiểm tra assertion có ý nghĩa chưa. Một dự án có coverage 95% vẫn có thể thiếu test cho luồng nghiệp vụ quan trọng.

## 5. Hiển thị coverage theo dòng trong diff

Để GitLab đánh dấu dòng mới được bao phủ hoặc chưa được bao phủ trong diff, cần xuất coverage report có cấu trúc và khai báo `artifacts:reports:coverage_report`. GitLab hỗ trợ các định dạng như Cobertura và JaCoCo.

Ví dụ:

```yaml
coverage_report:
  stage: test
  image: python:3.12
  script:
    - pip install pytest pytest-cov
    - mkdir -p reports
    - pytest --cov=src --cov-report=xml:reports/coverage.xml
  artifacts:
    reports:
      coverage_report:
        coverage_format: cobertura
        path: reports/coverage.xml
    paths:
      - reports/coverage.xml
    expire_in: 1 week
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
```

Thư mục `reports/` cần được tạo trước khi công cụ ghi file nếu công cụ không tự tạo thư mục. XML phải đúng schema Cobertura; chỉ đổi phần mở rộng thành `.xml` không làm report hợp lệ.

Với Java, có thể dùng JaCoCo XML:

```yaml
java_coverage:
  stage: test
  image: maven:3.9-eclipse-temurin-21
  script:
    - mvn -B -ntp test jacoco:report
  artifacts:
    reports:
      coverage_report:
        coverage_format: jacoco
        path: target/site/jacoco/jacoco.xml
    paths:
      - target/site/jacoco/jacoco.xml
    expire_in: 1 week
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
```

Đường dẫn JaCoCo phụ thuộc cấu hình Maven và module. Với multi-module build, cần xác định report nào chứa coverage mong muốn và cập nhật `path`.

### Phân biệt hai loại coverage

| Cấu hình | GitLab nhận dữ liệu gì? | Phản hồi trong MR |
| --- | --- | --- |
| `coverage` | Một tỷ lệ được trích xuất từ log | Coverage percentage và thay đổi khi có dữ liệu so sánh |
| `coverage_report` | File Cobertura/JaCoCo chứa dữ liệu theo file/dòng | Coverage annotations trên diff khi report được xử lý |

Hai cơ chế bổ sung cho nhau. `coverage_report` không tự cung cấp tỷ lệ percentage cho widget nếu job không có cấu hình `coverage` tương ứng.

## 6. Đưa Code Quality findings vào MR

Code Quality report có thể giúp reviewer nhìn thấy các phát hiện về chất lượng mã như code smell, độ phức tạp, vấn đề maintainability hoặc quy tắc lint. GitLab nhận báo cáo theo định dạng JSON tương thích Code Climate qua `artifacts:reports:codequality`.

Ví dụ:

```yaml
code_quality:
  stage: quality
  image: alpine:3.21
  script:
    - ./ci/run-code-quality.sh --format codeclimate --output gl-code-quality-report.json
    - test -s gl-code-quality-report.json
  artifacts:
    reports:
      codequality: gl-code-quality-report.json
    paths:
      - gl-code-quality-report.json
    expire_in: 1 week
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
```

`run-code-quality.sh` là script minh họa của repository. Công cụ phải tạo JSON đúng schema mà GitLab hỗ trợ; tên file không quyết định định dạng nội dung.

Một finding có thể chứa mô tả, tên kiểm tra, fingerprint ổn định, mức độ và vị trí file/dòng. GitLab có thể dùng fingerprint để đối chiếu finding giữa source và target, từ đó giúp reviewer tập trung vào vấn đề mới phát sinh trong MR.

Ví dụ một finding:

```json
[
  {
    "description": "Avoid duplicated validation logic",
    "check_name": "duplication",
    "fingerprint": "checkout-validation-duplicate-42",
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

`location.path` cần tương ứng với file trong repository. Fingerprint nên ổn định cho cùng một finding qua các lần chạy; nếu fingerprint thay đổi liên tục, GitLab khó phân biệt finding mới với finding đã tồn tại.

### Phản hồi finding có thể hành động

Một finding tốt nên cho reviewer biết:

- Vấn đề gì đang xảy ra và vì sao cần quan tâm.
- File/dòng nào bị ảnh hưởng.
- Mức độ hoặc ưu tiên xử lý.
- Cách khắc phục hoặc liên kết tài liệu liên quan.

Tránh tạo hàng trăm finding trùng lặp hoặc quá chung chung. Hãy cấu hình analyzer để tập trung vào vấn đề có ý nghĩa, quản lý baseline cho code cũ và phân biệt finding mới với finding đã tồn tại.

## 7. Đưa security findings vào MR

Security scanning có thể tạo báo cáo SAST, secret detection, dependency scanning, container scanning, DAST hoặc loại kiểm tra khác được GitLab hỗ trợ. Khi report đúng định dạng được upload, GitLab có thể hiển thị các lỗ hổng mới và thông tin liên quan trong MR security widget/report.

Ví dụ minh họa một job dùng công cụ scan tạo SAST report theo định dạng GitLab yêu cầu:

```yaml
sast_review:
  stage: security
  script:
    - ./ci/run-sast.sh --output gl-sast-report.json
    - test -s gl-sast-report.json
  artifacts:
    when: always
    reports:
      sast: gl-sast-report.json
    paths:
      - gl-sast-report.json
    expire_in: 1 week
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
```

Lệnh `run-sast.sh` chỉ là wrapper minh họa. Scanner phải tạo schema tương thích với loại report mà GitLab nhận; không thể dùng một JSON tùy ý rồi khai báo `sast` để GitLab hiểu được.

GitLab có thể so sánh finding trong MR với kết quả của target branch để làm nổi bật lỗ hổng mới. Kết quả hiển thị phụ thuộc loại analyzer, report, pipeline tham chiếu và tính năng được hỗ trợ/bật. Nếu không có baseline phù hợp, MR có thể chỉ hiển thị finding mà không phân loại đầy đủ mới/cũ.

### Review finding có trách nhiệm

Khi thấy security finding, reviewer cần xem:

- Severity và mức độ khai thác thực tế.
- Dependency, file hoặc thành phần bị ảnh hưởng.
- Finding có xuất hiện trong code path được sử dụng hay không.
- Bản vá hoặc phiên bản dependency khắc phục.
- Ngoại lệ đã được chấp nhận có đúng phạm vi và còn hiệu lực không.

Không coi việc widget không có finding là bằng chứng tuyệt đối rằng ứng dụng an toàn. Analyzer có thể chưa chạy, report có thể không hợp lệ hoặc loại rủi ro đó không nằm trong phạm vi scan.

## 8. Kết hợp nhiều report trong một MR pipeline

Một pipeline có thể tạo JUnit, coverage, Code Quality và security report từ các job khác nhau. Ví dụ tổng hợp:

```yaml
stages:
  - test
  - quality
  - security

unit_tests:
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
      - reports/
    expire_in: 1 week
  allow_failure: false
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'

code_quality:
  stage: quality
  script:
    - ./ci/run-code-quality.sh --format codeclimate --output gl-code-quality-report.json
  artifacts:
    reports:
      codequality: gl-code-quality-report.json
    paths:
      - gl-code-quality-report.json
    expire_in: 1 week
  allow_failure: false
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'

security_scan:
  stage: security
  script:
    - ./ci/run-security-scans.sh
  artifacts:
    when: always
    paths:
      - reports/security/
    expire_in: 1 week
  allow_failure: false
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
```

Ví dụ giả định script và công cụ trong repository đã được cấu hình để tạo đúng report. Với security scan, cần khai báo `artifacts:reports` cụ thể như `sast`, `dependency_scanning` hoặc `secret_detection` khi file tương ứng đúng schema. Lưu file bằng `paths` đơn thuần chỉ tạo artifact tải xuống, không tự tạo security widget.

## 9. Report hiển thị và điều kiện chặn merge là hai việc khác nhau

Report giúp reviewer thấy kết quả. Để bảo đảm merge chỉ xảy ra khi các kiểm tra bắt buộc đạt, cần cấu hình job và project merge checks.

Ví dụ một job kiểm tra policy có thể trả exit code khác 0 khi coverage thấp hơn ngưỡng hoặc xuất hiện finding bị chặn:

```yaml
quality_gate:
  stage: quality
  script:
    - ./ci/enforce-quality-policy.sh
  allow_failure: false
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
```

`allow_failure: false` bảo đảm lỗi job làm pipeline thất bại. Bản thân việc khai báo report không tạo ra ngưỡng chất lượng; công cụ hoặc policy script phải đánh giá dữ liệu và trả exit code phù hợp.

Để kết quả pipeline ảnh hưởng tới khả năng merge, project cần bật thiết lập yêu cầu pipeline thành công trước khi merge và cấu hình approval/protected branch phù hợp. Nếu project cho phép bỏ qua pipeline hoặc merge khi job bắt buộc chưa hoàn tất, report trong MR không đủ để bảo vệ quy trình.

| Mục đích | Cơ chế |
| --- | --- |
| Hiển thị test thất bại | `artifacts:reports:junit` |
| Hiển thị coverage | `coverage` và/hoặc `coverage_report` |
| Hiển thị Code Quality | `artifacts:reports:codequality` |
| Hiển thị security findings | Security report tương ứng và analyzer được hỗ trợ |
| Chặn pipeline khi vi phạm | Job/policy trả exit code khác 0, `allow_failure: false` |
| Chặn merge khi pipeline chưa đạt | Project merge checks, protected branch và approval rules phù hợp |

## 10. Phản hồi theo đúng commit và tránh kết quả lỗi thời

Khi contributor push commit mới lên source branch, kết quả pipeline cũ vẫn có thể tồn tại trong lịch sử MR. Reviewer cần xác định report mới nhất có thuộc commit hiện tại hay không.

Nên hiển thị hoặc ghi nhận trong log các metadata không nhạy cảm:

```yaml
mr_context:
  stage: prepare
  script:
    - echo "MR IID: $CI_MERGE_REQUEST_IID"
    - echo "Commit: $CI_COMMIT_SHA"
    - echo "Source branch: $CI_MERGE_REQUEST_SOURCE_BRANCH_NAME"
    - echo "Target branch: $CI_MERGE_REQUEST_TARGET_BRANCH_NAME"
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
```

Không dump toàn bộ environment bằng `env` hoặc `printenv`; job có thể nhận CI/CD variables chứa token và secrets.

Với detached MR pipeline, `CI_COMMIT_SHA` thường là source commit. Với merged results pipeline, nó có thể là merge commit tạm thời. Khi review kết quả, hãy xem loại pipeline và SHA đang được kiểm tra. Nếu target branch thay đổi sau khi pipeline chạy, có thể cần chạy lại merged results pipeline hoặc merge train để kiểm tra kết hợp mới.

Không dùng report từ cache hoặc artifact của pipeline trước để đại diện cho commit mới. Report phải được tạo lại từ đúng source/merge result cần đánh giá.

## 11. Thiết kế phản hồi dễ đọc cho contributor và reviewer

Một report tốt giúp người đọc quyết định hành động tiếp theo mà không phải đoán. Hãy tổ chức feedback theo nguyên tắc:

- **Nêu kết quả trước:** job pass/fail, số test thất bại, coverage hiện tại và finding mới.
- **Chỉ rõ vị trí:** file, dòng, test case hoặc dependency bị ảnh hưởng.
- **Đưa liên kết tới bằng chứng:** job log, artifact, report hoặc tài liệu khắc phục.
- **Phân biệt mức độ:** lỗi chặn merge, cảnh báo cần xử lý và thông tin tham khảo.
- **Giữ ổn định:** dùng tên job dễ hiểu, report schema nhất quán và fingerprint finding ổn định.
- **Tránh nhiễu:** không gửi lặp cùng một finding mỗi lần pipeline chạy nếu nó không thay đổi.
- **Bảo vệ dữ liệu:** không đưa secret, token, dữ liệu cá nhân hoặc payload production vào report.

Ví dụ cách diễn giải kết quả trong nhóm:

| Kết quả | Thông điệp có ích |
| --- | --- |
| 2 test thất bại | Nêu tên test, assertion và liên kết job để xem stack trace |
| Coverage giảm 3 điểm phần trăm | Nêu tỷ lệ trước/sau và các dòng mới chưa được bao phủ |
| 1 Code Quality finding mới | Nêu file/dòng, mức độ, mô tả và cách sửa gợi ý |
| 1 security finding mức High | Nêu dependency/file, phiên bản bị ảnh hưởng, bản vá và policy quyết định chặn hay yêu cầu ngoại lệ |

Không dùng tiêu đề MR hoặc comment thủ công làm nguồn dữ liệu duy nhất cho trạng thái chất lượng. Report artifact và trạng thái job cần là nguồn có thể truy vết theo pipeline/commit.

## 12. Khi cần tích hợp trạng thái từ hệ thống bên ngoài

Một số tổ chức chạy kiểm tra trong hệ thống bên ngoài GitLab, ví dụ hệ thống kiểm thử phần cứng, dịch vụ phân tích chất lượng hoặc nền tảng bảo mật. Có thể đưa trạng thái về GitLab thông qua commit status hoặc external status checks nếu instance và quy trình hỗ trợ.

Khi tích hợp, cần:

1. Gắn kết quả với đúng commit SHA của MR pipeline.
2. Dùng trạng thái có ý nghĩa rõ ràng như pending, success hoặc failed.
3. Xác thực nguồn gửi trạng thái và giới hạn token/API scope.
4. Tránh cho phép hệ thống bên ngoài ghi đè trạng thái của commit khác.
5. Định nghĩa cách xử lý timeout hoặc dịch vụ không phản hồi.
6. Cấu hình merge check tương ứng nếu trạng thái ngoài phải chặn merge.

Một trạng thái xanh từ hệ thống ngoài không tự chứng minh report chi tiết đã được gắn vào MR. Nếu reviewer cần test cases hoặc coverage annotations, hệ thống cần xuất định dạng report GitLab hỗ trợ hoặc cung cấp liên kết bằng chứng có kiểm soát truy cập.

## 13. Bảo vệ nội dung report và artifact

Report và artifact có thể được hiển thị cho thành viên project hoặc người có quyền xem MR. Hãy xem chúng như dữ liệu cần quản lý:

- Không ghi token, mật khẩu, private key hoặc nội dung biến môi trường vào JUnit, Code Quality hay security report.
- Không đưa dữ liệu production hoặc thông tin cá nhân không cần thiết vào test failure message.
- Giới hạn `artifacts:paths` vào file cần lưu; không upload cả workspace một cách tùy tiện.
- Đặt `expire_in` theo thời gian điều tra và yêu cầu lưu trữ.
- Kiểm soát quyền tải artifact và xem pipeline/job theo chính sách project.
- Không cấp secrets production cho job MR chỉ để tạo report.
- Nếu nghi ngờ secret đã lộ, thu hồi credential tại hệ thống đích; xóa report không làm token cũ mất hiệu lực.

Với MR từ fork, xem mã nguồn và report do pipeline tạo là chưa tin cậy cho tới khi được kiểm tra. Không để job phát hành sử dụng artifact từ MR fork như một đầu vào đáng tin cậy nếu chưa có quy trình xác minh.

## 14. Xử lý khi kết quả không xuất hiện trong MR

| Triệu chứng | Nguyên nhân có thể có | Cách xử lý |
| --- | --- | --- |
| MR chỉ hiển thị trạng thái pipeline, không có test summary | Job không tạo JUnit XML, sai path hoặc report không hợp lệ | Kiểm tra file, schema và `artifacts:reports:junit` |
| Test thất bại nhưng không thấy chi tiết | Runner bị hủy trước khi tạo report hoặc XML không được upload | Kiểm tra log cuối job và artifact upload |
| Không có coverage percentage | Regex `coverage` không khớp output | Kiểm tra dòng coverage thực tế và điều chỉnh regex |
| Có percentage nhưng không có coverage diff | Thiếu `coverage_report`, sai format/path hoặc XML không hợp lệ | Khai báo Cobertura/JaCoCo đúng định dạng |
| Code Quality widget không có finding | JSON sai schema, path sai hoặc tool không tạo report | Kiểm tra Code Climate JSON và fingerprint/location |
| Security report không xuất hiện | Chỉ lưu file bằng `paths`, thiếu report type hoặc analyzer không chạy | Khai báo `artifacts:reports` tương ứng và kiểm tra scanner log |
| MR hiển thị kết quả của commit cũ | Contributor đã push commit mới nhưng pipeline mới chưa hoàn tất | Kiểm tra SHA và chạy pipeline cho commit mới nhất |
| Widget không có trên instance | Tính năng, phiên bản hoặc gói dịch vụ không hỗ trợ/bật | Xác minh cấu hình và tài liệu GitLab instance |
| Pipeline xanh dù có finding | Report chỉ hiển thị, chưa có policy gate hoặc job cho phép failure | Thêm policy check, exit code và `allow_failure: false` |

Quy trình chẩn đoán:

1. Mở pipeline được liên kết với MR và xác nhận commit SHA.
2. Mở job tạo report, đọc log lệnh và trạng thái upload artifact.
3. Xác minh file report tồn tại trong workspace trước khi job kết thúc.
4. Kiểm tra XML/JSON theo schema và đường dẫn trong YAML.
5. Xác nhận report type được khai báo dưới `artifacts:reports`.
6. Kiểm tra quyền xem MR/artifact và khả năng hỗ trợ của GitLab instance.
7. Nếu cần chặn merge, kiểm tra thêm exit code, `allow_failure` và merge checks.

## 15. Checklist hoàn thành

- [ ] Biết trạng thái pipeline và các report có thể hiển thị trong merge request.
- [ ] Tạo JUnit XML và khai báo `artifacts:reports:junit`.
- [ ] Đưa coverage percentage vào MR bằng `coverage` regex.
- [ ] Tạo Cobertura/JaCoCo report cho coverage annotations.
- [ ] Đưa Code Quality findings vào MR bằng report đúng schema.
- [ ] Khai báo security report tương ứng với analyzer đang dùng.
- [ ] Phân biệt report hiển thị với policy gate chặn pipeline/merge.
- [ ] Xác nhận report gắn với đúng MR pipeline và commit SHA.
- [ ] Thiết kế feedback có thể hành động, ít nhiễu và không lộ secrets.
- [ ] Biết chẩn đoán report không xuất hiện hoặc kết quả bị lỗi thời.

Khi report được tạo đúng định dạng và gắn với đúng commit, merge request trở thành nơi tập trung phản hồi kiểm thử và chất lượng. Contributor có thể sửa vấn đề sớm, còn reviewer có bằng chứng cụ thể để quyết định thay đổi đã sẵn sàng hợp nhất hay chưa.
