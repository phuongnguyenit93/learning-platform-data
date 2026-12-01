# Phân biệt công cụ chạy được với báo cáo được GitLab hiển thị trực tiếp

Trong pipeline GitLab CI/CD, một công cụ có thể chạy thành công, in kết quả ra job log hoặc tạo file trên Runner. Những kết quả đó chưa tự động xuất hiện trong giao diện Merge Request, Pipeline hoặc Security dashboard. Để GitLab đọc và hiển thị kết quả, job phải tạo đúng định dạng báo cáo mà GitLab hỗ trợ và khai báo file đó bằng `artifacts:reports`.

Trong module `DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI`, người học thiết kế pipeline bằng `.gitlab-ci.yml` từ job, stage, rule và Runner đến build, kiểm thử, đóng gói và triển khai; đồng thời quản lý artifact, cache, secrets, merge request và môi trường phát hành. Ở phần kiểm tra chuỗi cung ứng, cần phân biệt công cụ đã thực hiện phân tích với dữ liệu có cấu trúc mà GitLab có thể tiếp nhận và trình bày để nhóm review.

Sự khác biệt này rất quan trọng khi xây dựng pipeline kiểm thử, kiểm tra chất lượng mã nguồn và kiểm tra chuỗi cung ứng. Công cụ chịu trách nhiệm phân tích mã nguồn hoặc dependency; GitLab chịu trách nhiệm nhận file báo cáo theo hợp đồng đã định, phân tích dữ liệu và đưa kết quả vào các màn hình phù hợp. Nếu chỉ chạy công cụ mà không tích hợp báo cáo, nhóm vẫn có thể xem log hoặc tải file thủ công, nhưng không có trải nghiệm báo cáo trực tiếp trong GitLab.

## 1. Ba kết quả độc lập của một job

Khi một công cụ chạy trong job, cần phân biệt ba kết quả:

| Kết quả | Điều cần xác nhận | Ví dụ |
| --- | --- | --- |
| Công cụ được thực thi | Lệnh đã chạy và trả exit code | `./gradlew test` hoặc `ruff check .` |
| File báo cáo được tạo | Công cụ đã xuất dữ liệu ra đúng file | `build/test-results/test/TEST-*.xml` |
| GitLab đã nhận và hiển thị báo cáo | Job khai báo report type đúng, file đúng định dạng và GitLab xử lý được | `artifacts:reports:junit` |

Một job có thể chạy công cụ thành công nhưng không tạo file báo cáo. Job cũng có thể tạo file JSON hoặc XML nhưng GitLab không hiểu vì sai schema hoặc sai loại report. Ngược lại, GitLab có thể tải được file artifact nhưng không hiển thị dữ liệu trong Merge Request nếu file chỉ được khai báo bằng `artifacts:paths`.

Do đó, khi tích hợp một công cụ mới, hãy kiểm tra lần lượt:

1. Lệnh chạy có thực thi đúng công cụ và đúng phạm vi không?
2. Công cụ có tạo file kết quả ở đúng đường dẫn không?
3. Định dạng file có tương thích với report type GitLab hỗ trợ không?
4. Job có khai báo đúng `artifacts:reports:<report_type>` không?
5. GitLab có xử lý được report và hiển thị ở đúng giao diện không?

## 2. Job log, artifact thông thường và report artifact

Ba cách lưu kết quả này có mục đích khác nhau:

| Cách lưu | Nội dung | GitLab dùng như thế nào? |
| --- | --- | --- |
| Job log | Dòng lệnh, stdout, stderr và thông báo công cụ | Hiển thị trong trang chi tiết job; không tự chuyển thành report |
| `artifacts:paths` | File hoặc thư mục được lưu để tải xuống và dùng ở job khác | Cho phép duyệt/tải artifact; GitLab không tự suy ra schema report từ file |
| `artifacts:reports` | File báo cáo thuộc một loại được GitLab hỗ trợ | GitLab phân tích file và có thể đưa dữ liệu vào MR, Pipeline hoặc Security dashboard |

Ví dụ, lệnh `pytest -q` có thể in `3 failed, 20 passed` vào log. Nếu không tạo JUnit XML và không khai báo `artifacts:reports:junit`, GitLab không có dữ liệu có cấu trúc để hiển thị danh sách test trong Test summary.

Tương tự, một scanner có thể in cảnh báo dependency vào stdout hoặc tạo `scan.json`. File JSON đó chỉ trở thành Dependency Scanning report nếu nó đúng định dạng mà GitLab yêu cầu và được khai báo bằng report type tương ứng. Đuôi `.json` tự nó không làm file trở thành report của GitLab.

## 3. artifacts:reports là hợp đồng tích hợp

`artifacts:reports` cho GitLab biết file nào cần được phân tích và theo schema nào. Ví dụ:

~~~yaml
unit-tests:
  stage: test
  script:
    - ./gradlew test
  artifacts:
    reports:
      junit: build/test-results/test/TEST-*.xml
~~~

Trong cấu hình này:

- `junit` là loại báo cáo GitLab hiểu.
- Đường dẫn trỏ đến file JUnit XML do công cụ test tạo ra.
- GitLab Runner tải file báo cáo lên như job artifact.
- GitLab phân tích XML để hiển thị kết quả test trong giao diện phù hợp.

Nếu file được tạo ở một đường dẫn khác, report path không khớp và GitLab không có dữ liệu để xử lý. Job log thường có cảnh báo `no matching files`. Nếu file có đúng tên nhưng sai schema, GitLab có thể báo lỗi parse hoặc không hiển thị kết quả mong đợi.

Không phải mọi định dạng do công cụ xuất ra đều được GitLab hỗ trợ. Khi công cụ chỉ có định dạng riêng, hãy tìm formatter/plugin có thể xuất định dạng tương thích, hoặc chuyển đổi dữ liệu sang schema report được hỗ trợ. Không đổi tên file hoặc đổi đuôi file rồi giả định nội dung đã tương thích.

## 4. Một số report type thường gặp

GitLab hỗ trợ nhiều loại report. Mỗi loại có schema, mục đích và vị trí hiển thị riêng:

| Report type | Dữ liệu nhận | Nơi có thể xem |
| --- | --- | --- |
| `junit` | Kết quả unit/integration test dạng JUnit XML | Test summary của Merge Request và tab Tests của pipeline |
| `codequality` | Vấn đề maintainability theo định dạng Code Quality JSON | Báo cáo Code Quality trong Merge Request và các màn hình liên quan theo tier |
| `coverage_report` | Coverage XML theo Cobertura hoặc JaCoCo | Chú thích dòng trong diff của Merge Request |
| `sast` | Phát hiện từ Static Application Security Testing | Báo cáo quét bảo mật, Security tab và dashboard theo tính năng/tier |
| `dependency_scanning` | Lỗ hổng trong dependency | Báo cáo bảo mật và vulnerability views |
| `container_scanning` | Lỗ hổng trong container image | Merge Request widget, Security tab và dashboard theo tier |
| `secret_detection` | Secret được phát hiện trong repository | Báo cáo bảo mật theo tính năng/tier |
| `dast` / `api_fuzzing` | Phát hiện từ kiểm thử ứng dụng đang chạy hoặc fuzz API | Báo cáo bảo mật theo tính năng/tier |
| `cyclonedx` | Software Bill of Materials (SBOM) | Dữ liệu thành phần/dependency trong các tính năng GitLab hỗ trợ |
| `dotenv` | Biến môi trường dạng key-value | Truyền biến được tạo ra cho job downstream |
| `terraform` | Thông tin Terraform plan | Báo cáo plan trong Merge Request khi đáp ứng điều kiện |
| `metrics` | Metrics cần so sánh/hiển thị theo report format | Màn hình metrics liên quan |
| `annotations` | Liên kết và annotation phụ trợ cho job | Trang chi tiết job |

Bảng này là nhóm ví dụ phổ biến, không phải danh sách đầy đủ. Một số report type và màn hình yêu cầu GitLab tier, phiên bản hoặc cấu hình cụ thể. Hãy kiểm tra tài liệu đúng phiên bản GitLab đang vận hành trước khi thiết kế release gate.

## 5. JUnit: đưa kết quả test vào Merge Request và Pipeline

JUnit XML là định dạng phổ biến để tích hợp kết quả test. Nhiều framework không xuất JUnit mặc định nhưng có plugin hoặc reporter để tạo file XML tương thích.

Ví dụ với Gradle:

~~~yaml
unit-tests:
  stage: test
  image: eclipse-temurin:17-jdk
  script:
    - ./gradlew --no-daemon test
  artifacts:
    when: always
    expire_in: 1 week
    paths:
      - build/test-results/test/
    reports:
      junit: build/test-results/test/TEST-*.xml
~~~

Gradle tạo JUnit XML trong `build/test-results/test/`. Đường dẫn glob `TEST-*.xml` cho phép GitLab nhận nhiều file test suite trong cùng job. `artifacts:paths` giúp người dùng duyệt và tải file XML từ job; `artifacts:reports:junit` mới là khai báo để GitLab phân tích kết quả test.

JUnit report không quyết định trạng thái thành công/thất bại của job. Nếu test fail, lệnh test phải trả exit code khác 0 để job thất bại. Report cung cấp chi tiết test nào pass, fail, error hoặc skipped; script vẫn chịu trách nhiệm quyết định exit code.

GitLab có thể hiển thị JUnit ở:

- Test summary panel của Merge Request, khi pipeline phù hợp với MR.
- Tab Tests trong trang chi tiết pipeline.
- Chi tiết test thất bại, gồm tên test, file, thời gian và thông báo lỗi nếu XML có các trường tương ứng.

Một số lưu ý về JUnit:

- File phải là JUnit XML hợp lệ và có phần mở rộng `.xml`.
- Mỗi file phải nhỏ hơn 30 MB; tổng dung lượng JUnit files trong một job phải dưới 100 MB theo giới hạn mặc định được tài liệu GitLab công bố.
- Tên test trùng có thể khiến một số kết quả bị bỏ qua khi GitLab tổng hợp.
- Đường dẫn khai báo phải trỏ đến file, không chỉ thư mục.
- XML sai cấu trúc hoặc thiếu dữ liệu mà GitLab cần có thể gây lỗi parse hoặc kết quả hiển thị không đầy đủ.

## 6. Code Quality: công cụ lint cần xuất đúng JSON

Nhiều công cụ lint có thể chạy bình thường nhưng chỉ in thông báo văn bản. Để GitLab hiển thị Code Quality findings, công cụ phải xuất file JSON theo định dạng Code Quality mà GitLab chấp nhận và job phải khai báo `artifacts:reports:codequality`.

Ví dụ dùng Ruff với output format dành cho GitLab:

~~~yaml
code-quality:
  stage: test
  image: registry.example.com/ci/ruff@sha256:<pinned-image-digest>
  script:
    - ruff check --output-format=gitlab . > gl-code-quality-report.json
  artifacts:
    when: always
    expire_in: 1 week
    paths:
      - gl-code-quality-report.json
    reports:
      codequality: gl-code-quality-report.json
~~~

Image minh họa cần chứa phiên bản Ruff đã được pin và kiểm soát. Công cụ có thể cần formatter hoặc adapter nếu định dạng mặc định không tương thích.

Code Quality report là một JSON array. Mỗi finding cần các trường cơ bản như:

- `description`: mô tả vấn đề.
- `check_name`: tên rule hoặc kiểm tra.
- `fingerprint`: định danh ổn định để nhận diện finding giữa các lần chạy.
- `location.path`: đường dẫn tương đối trong repository, không thêm tiền tố `./`.
- `location.lines.begin` hoặc vị trí dòng tương đương.
- `severity`: mức độ như `info`, `minor`, `major`, `critical` hoặc `blocker`.

Ví dụ một finding tối giản:

~~~json
[
  {
    "description": "Biến được gán nhưng không được sử dụng.",
    "check_name": "unused-variable",
    "fingerprint": "7815696ecbf1c96e6894b779456d330e",
    "severity": "minor",
    "location": {
      "path": "src/app.py",
      "lines": {
        "begin": 42
      }
    }
  }
]
~~~

Nếu công cụ chỉ xuất một dòng text như `src/app.py:42 unused variable`, GitLab không thể tự suy ra toàn bộ các trường trên nếu không có formatter hoặc bước chuyển đổi. Hãy kiểm tra file JSON thực tế và fingerprint trước khi kết luận tích hợp đã hoàn tất.

## 7. Coverage percentage và coverage visualization là hai cơ chế khác nhau

GitLab có hai cách nhận dữ liệu coverage với đầu ra khác nhau:

| Cơ chế | Cấu hình | Kết quả |
| --- | --- | --- |
| Coverage percentage | Keyword `coverage` với regular expression khớp job log | Phần trăm coverage trong Merge Request, pipeline/job list và analytics phù hợp |
| Coverage visualization | `artifacts:reports:coverage_report` với Cobertura hoặc JaCoCo XML | Chú thích từng dòng changed file trong diff của Merge Request |

Ví dụ khai báo line coverage report:

~~~yaml
test-with-coverage:
  stage: test
  script:
    - ./gradlew --no-daemon test jacocoTestReport
  artifacts:
    reports:
      coverage_report:
        coverage_format: jacoco
        path: build/reports/jacoco/test/jacocoTestReport.xml
~~~

Cấu hình trên tạo line annotations nếu file JaCoCo XML hợp lệ và đường dẫn khớp. Nó không tự hiển thị phần trăm coverage trong MR widget. Để có phần trăm, thêm keyword `coverage` với regex khớp chính xác dòng output mà công cụ test in ra.

Ví dụ nếu công cụ in `Total coverage: 87%`:

~~~yaml
coverage: '/Total coverage: ([0-9]+)%/'
~~~

Regex phải được thử với output thật của công cụ. Không sao chép regex ví dụ nếu công cụ in một định dạng khác. Coverage annotations chỉ xuất hiện trên các file có thay đổi trong MR diff; file không đổi không được tô màu dù report có chứa dữ liệu của file đó.

## 8. Security report: scanner cần tạo schema GitLab hỗ trợ

Các scanner như SAST, dependency scanning, container scanning, secret detection, DAST và API fuzzing có thể chạy và in finding vào log. Muốn GitLab xử lý finding trong các màn hình bảo mật, job phải tạo report theo schema tương ứng và khai báo đúng loại report.

Ví dụ cấu trúc khai báo SAST:

~~~yaml
sast-scan:
  stage: test
  script:
    - ./ci/run-sast-scanner.sh --output gl-sast-report.json
  artifacts:
    reports:
      sast: gl-sast-report.json
    paths:
      - gl-sast-report.json
    expire_in: 1 week
~~~

Lệnh scanner trong ví dụ là minh họa. Scanner phải được cấu hình để tạo GitLab-compatible SAST report JSON; file JSON tùy ý hoặc output mặc định của một công cụ không tự động tương thích. Khi có thể, dùng analyzer/template/component được GitLab hỗ trợ hoặc adapter chính thức cho công cụ đang sử dụng.

Các loại report bảo mật có thể gồm:

- `sast`: phân tích mã nguồn tĩnh.
- `dependency_scanning`: phân tích thư viện và dependency.
- `container_scanning`: phân tích image/container.
- `secret_detection`: tìm secret bị commit vào repository.
- `dast`: kiểm tra ứng dụng đang chạy.
- `api_fuzzing` và `coverage_fuzzing`: kết quả fuzzing theo loại được GitLab hỗ trợ.
- `sarif`: kết quả theo định dạng SARIF trong các luồng tích hợp được hỗ trợ.

GitLab có thể đưa kết quả vào Merge Request security report, Pipeline Security tab, Vulnerability report hoặc Security dashboard tùy report type, GitLab tier và cấu hình dự án. Không phải mọi report type đều có cùng giao diện.

Một chi tiết vận hành quan trọng: report artifact của nhóm security được upload kể cả khi job thất bại, nhưng GitLab chỉ ingest findings khi job tạo report kết thúc thành công. Job thất bại, kể cả khi đặt `allow_failure: true`, không làm findings được ingest. Vì vậy, cần phân biệt lỗi scanner không chạy được với chính sách exit code khi phát hiện finding. Không thêm `|| true` hoặc `allow_failure: true` một cách máy móc rồi cho rằng GitLab vẫn sẽ nhập báo cáo.

## 9. Report artifact luôn được upload, còn file tải xuống cần paths

Các file khai báo trong `artifacts:reports` được upload bất kể job thành công hay thất bại. Thuộc tính `artifacts:when` không thay đổi quy tắc này. Điều đó hữu ích khi test fail nhưng vẫn cần xem danh sách test lỗi.

Nếu muốn người dùng duyệt hoặc tải file report từ trang job, thêm cùng file vào `artifacts:paths`. Ví dụ:

~~~yaml
artifacts:
  when: always
  expire_in: 1 week
  paths:
    - reports/
  reports:
    junit: reports/junit.xml
~~~

`artifacts:paths` là phần lưu artifact thông thường. Với `when: always`, file path được upload khi job thất bại theo điều kiện upload thông thường; vẫn có giới hạn khi job timeout hoặc Runner không thể hoàn tất upload. `artifacts:reports` được xử lý theo quy tắc upload riêng và không cần `when: always` để được upload khi job thất bại.

Khi dùng cả `paths` và `reports`, GitLab có thể lưu cùng file trong cả hai dạng artifact. Chỉ thêm `paths` khi thực sự cần người dùng tải file thô hoặc một job khác cần lấy file đó. Đặt `expire_in` theo nhu cầu tra cứu, thời hạn review và chính sách lưu trữ của dự án.

## 10. Không phải report type nào cũng là báo cáo Merge Request

Một số report được GitLab dùng để hiển thị finding; một số report dùng để truyền dữ liệu hoặc liên kết cho job khác. Ví dụ:

- `dotenv` truyền các biến do job tạo ra cho job downstream. Nó không phải báo cáo test.
- `cyclonedx` lưu SBOM theo định dạng CycloneDX để GitLab dùng trong các tính năng quản lý dependency/component được hỗ trợ.
- `annotations` có thể đính kèm external link vào trang job; nó không phải Code Quality hoặc Security finding.
- `terraform` có thể hiển thị thông tin plan trong Merge Request nếu cấu hình và định dạng đáp ứng yêu cầu.
- `metrics`, `browser_performance` và `load_performance` phục vụ các luồng metrics/performance report riêng.

Không nên suy luận rằng cứ khai báo `artifacts:reports` là GitLab sẽ tạo một widget trong mọi Merge Request. Cần xem tài liệu của report type cụ thể để biết màn hình, tier, điều kiện pipeline và giới hạn được hỗ trợ.

## 11. Pipeline mẫu: test report, coverage và Code Quality

Ví dụ sau kết hợp ba loại dữ liệu. Các công cụ cần tạo file ở đúng đường dẫn như khai báo:

~~~yaml
stages:
  - test
  - quality

unit-tests:
  stage: test
  image: eclipse-temurin:17-jdk
  script:
    - ./gradlew --no-daemon test jacocoTestReport
  artifacts:
    when: always
    expire_in: 1 week
    paths:
      - build/test-results/test/
      - build/reports/jacoco/test/jacocoTestReport.xml
    reports:
      junit: build/test-results/test/TEST-*.xml
      coverage_report:
        coverage_format: jacoco
        path: build/reports/jacoco/test/jacocoTestReport.xml

code-quality:
  stage: quality
  image: registry.example.com/ci/ruff@sha256:<pinned-image-digest>
  script:
    - ruff check --output-format=gitlab . > gl-code-quality-report.json
  artifacts:
    when: always
    expire_in: 1 week
    paths:
      - gl-code-quality-report.json
    reports:
      codequality: gl-code-quality-report.json
~~~

Trong ví dụ:

- Job `unit-tests` phải thất bại nếu Gradle test task thất bại; JUnit report vẫn có thể được upload để xem chi tiết test.
- `coverage_report` tạo line annotations cho changed files khi report JaCoCo hợp lệ.
- `code-quality` dùng formatter GitLab của Ruff để tạo JSON tương thích.
- `artifacts:paths` giúp tải file XML/JSON từ job; `artifacts:reports` cho GitLab biết cách phân tích.
- Placeholder image digest phải được thay bằng digest thật đã được xác minh và image cần có phiên bản Ruff phù hợp.

Đây là mẫu cấu hình minh họa. Hãy xác nhận đường dẫn output của Gradle, plugin JaCoCo, version Ruff và report format trong repository thực tế trước khi sử dụng.

## 12. Vì sao công cụ chạy được nhưng GitLab không hiển thị báo cáo?

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| Job xanh nhưng không có report | Công cụ chỉ in log hoặc không tạo file report | Kiểm tra command, stdout/stderr và file output |
| Có file trong workspace nhưng GitLab không có report | Thiếu `artifacts:reports` hoặc khai báo sai report type | Kiểm tra job YAML và report type |
| Log có `no matching files` | Đường dẫn sai, file chưa được tạo hoặc working directory khác | So sánh đường dẫn tương đối từ project directory với file thật |
| Artifact tải được nhưng MR không có widget | Chỉ khai báo `artifacts:paths`, sai schema hoặc report type không có widget đó | Kiểm tra `artifacts:reports` và tài liệu report type |
| JUnit report trống | XML không hợp lệ, không có testcase được parse hoặc file hết hạn | Mở XML, kiểm tra phần tử và thời hạn artifact |
| Code Quality report không hiện | JSON sai schema, fingerprint không ổn định hoặc path không đúng | Kiểm tra required fields, JSON array và `location.path` |
| Coverage percentage không xuất hiện | Regex không khớp output hoặc job không thành công | So sánh regex với log thật; kiểm tra exit code |
| Coverage diff không có annotation | Sai Cobertura/JaCoCo format hoặc path không khớp file trong repository | Kiểm tra `coverage_format`, XML và relative paths |
| Security report có artifact nhưng không có findings | Job scanner thất bại nên findings không được ingest, hoặc report schema sai | Kiểm tra exit code, scanner log và schema |
| Report không còn xem được | Artifact đã hết hạn hoặc bị giới hạn quyền truy cập | Kiểm tra `expire_in`, `artifacts:access` và retention policy |
| Kết quả xuất hiện ở pipeline nhưng không ở MR | Pipeline không phải pipeline được MR dùng để so sánh hoặc tính năng/tier không hỗ trợ | Kiểm tra pipeline source, branch và report type |

## 13. Quy trình kiểm tra tích hợp report

Khi đưa một công cụ vào pipeline, hãy thực hiện các bước sau:

1. Chạy công cụ trong môi trường CI với input đại diện.
2. Xác nhận exit code và quyết định rõ khi nào job phải fail.
3. Xác nhận file report được tạo kể cả khi có finding hoặc test failure theo yêu cầu.
4. Kiểm tra file có định dạng/schema tương thích report type.
5. Khai báo `artifacts:reports` và đường dẫn tương đối chính xác.
6. Thêm `artifacts:paths` nếu cần tải file thô hoặc dùng ở job khác.
7. Đặt `expire_in` và quyền truy cập artifact theo chính sách.
8. Chạy pipeline trên branch/MR phù hợp để xác nhận report xuất hiện trong đúng giao diện.
9. Tạo một trường hợp có finding/failure để kiểm tra cả nội dung report lẫn trạng thái job.
10. Lưu lại version công cụ, formatter và report schema để lần cập nhật sau có thể tái kiểm tra.

Với security report, cần kiểm tra thêm điều kiện ingest của GitLab: job tạo report phải kết thúc thành công để findings được nhập. Với JUnit, cần bảo đảm script trả non-zero khi test fail vì report không tự làm job thất bại.

## 14. Thực hành

Tạo một job test cho ứng dụng Java bằng Gradle. Chạy unit test, tạo JUnit XML và khai báo `artifacts:reports:junit`. Mở trang pipeline và Merge Request để xem Test summary. Cố ý tạo một test fail; xác nhận job thất bại nhưng JUnit report vẫn có thể xem được. Sau đó đổi sai report path để quan sát cảnh báo `no matching files` và sửa lại.

Bổ sung JaCoCo XML. Khai báo `coverage_report` và kiểm tra line annotations trong diff của Merge Request. Tách riêng phần coverage percentage bằng keyword `coverage` và regex khớp output thật. Xác nhận hai loại coverage hiển thị dữ liệu khác nhau.

Thêm một công cụ lint có hỗ trợ GitLab Code Quality output. Tạo JSON report và khai báo `artifacts:reports:codequality`. Kiểm tra một finding xuất hiện trong báo cáo. Thử đổi `location.path` thành đường dẫn sai hoặc bỏ `fingerprint` để quan sát lỗi/khác biệt khi GitLab xử lý report.

Cuối cùng, dùng scanner lab tạo một security report theo schema GitLab hỗ trợ. Kiểm tra artifact, job status và nơi hiển thị findings. Thử một job scanner thất bại và xác nhận việc upload artifact không đồng nghĩa findings được ingest. Ghi lại report type, định dạng, đường dẫn, exit code và giao diện GitLab tương ứng cho từng công cụ.

## Tài liệu tham khảo

- [GitLab Docs: CI/CD artifacts reports types](https://docs.gitlab.com/ci/yaml/artifacts_reports/)
- [GitLab Docs: Unit test reports](https://docs.gitlab.com/ci/testing/unit_test_reports/)
- [GitLab Docs: Unit test report examples](https://docs.gitlab.com/ci/testing/unit_test_report_examples/)
- [GitLab Docs: Code Quality](https://docs.gitlab.com/ci/testing/code_quality/)
- [GitLab Docs: Code coverage](https://docs.gitlab.com/ci/testing/code_coverage/)
- [GitLab Docs: Coverage visualization](https://docs.gitlab.com/ci/testing/code_coverage/coverage_visualization/)
- [GitLab Docs: CI/CD YAML syntax reference](https://docs.gitlab.com/ci/yaml/)
