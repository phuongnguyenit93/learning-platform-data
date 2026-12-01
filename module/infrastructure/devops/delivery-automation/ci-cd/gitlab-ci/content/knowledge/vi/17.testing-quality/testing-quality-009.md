# Kiểm tra điều kiện chất lượng trước khi xuất bản hoặc triển khai

Pipeline CI/CD cần có một điểm quyết định rõ ràng trước khi tạo bản phát hành hoặc triển khai ứng dụng. Tại điểm này, nhóm xác nhận các kiểm tra bắt buộc đã đạt: test thành công, coverage đáp ứng ngưỡng, phân tích mã không vượt mức lỗi cho phép và không còn lỗ hổng bảo mật nghiêm trọng chưa được xử lý. Các điều kiện đó thường được gọi là **quality gates** (cổng chất lượng).

Bài học thuộc chương **Kiểm thử và chất lượng** của module **DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI**. Module hướng dẫn thiết kế pipeline GitLab CI/CD bằng `.gitlab-ci.yml`, từ job, stage, rule và runner đến build, kiểm thử, đóng gói và triển khai. Người học cũng cần biết quản lý artifact, cache, secrets, merge request và môi trường phát hành để tự động hóa quy trình giao phần mềm an toàn. Bài học này tập trung vào cách định nghĩa, thực thi và kiểm chứng các điều kiện chất lượng trước khi xuất bản hoặc triển khai.

## Mục tiêu

Sau bài học, bạn có thể:

- Giải thích vai trò của quality gate và phân biệt nó với việc chỉ tạo báo cáo.
- Chọn điều kiện kiểm tra phù hợp với rủi ro của ứng dụng.
- Dùng exit code, `allow_failure`, `rules`, `needs` và stage để chặn luồng phát hành.
- Thiết lập ngưỡng coverage và điều kiện bảo mật/chất lượng có thể kiểm tra tự động.
- Bảo đảm job bắt buộc không bị bỏ qua ngoài ý muốn.
- Kết hợp pipeline thành công với merge checks, protected branch và protected environment.
- Điều tra trường hợp pipeline xanh nhưng điều kiện chất lượng thực tế chưa được đáp ứng.

## 1. Quality gate là gì?

Quality gate là tập hợp điều kiện phải đạt trước khi pipeline được phép đi tiếp tới một hành động quan trọng, chẳng hạn đóng gói release, publish package hoặc deploy. Mỗi điều kiện phải có cách đánh giá rõ ràng và kết quả máy có thể kiểm tra.

Ví dụ một dự án có thể quy định:

| Điều kiện | Cách đo | Hành động khi không đạt |
| --- | --- | --- |
| Unit/integration tests | Test runner trả exit code khác 0 hoặc có test thất bại | Dừng pipeline |
| Coverage | Tổng coverage không thấp hơn 85% | Dừng pipeline |
| Static analysis | Không có lỗi mới ở mức blocker/critical | Dừng pipeline hoặc yêu cầu xử lý ngoại lệ đã duyệt |
| Security scan | Không có lỗ hổng critical chưa được chấp nhận | Chặn publish/deploy |
| Build/package validation | Gói tạo được, metadata và checksum hợp lệ | Không phát hành gói |
| License/dependency policy | Dependency đáp ứng danh sách license và phiên bản cho phép | Dừng pipeline hoặc yêu cầu phê duyệt |

Ngưỡng cụ thể phải dựa trên kiến trúc, mức độ rủi ro và khả năng kiểm thử của sản phẩm. Không nên sao chép một con số coverage hoặc severity threshold từ dự án khác mà chưa hiểu tác động.

## 2. Báo cáo không tự động trở thành quality gate

GitLab có thể hiển thị JUnit, coverage, Code Quality và security reports trong pipeline hoặc merge request. Tuy nhiên, **có report không đồng nghĩa điều kiện chất lượng đã được thực thi**.

Ví dụ:

- `coverage:` trong `.gitlab-ci.yml` trích xuất phần trăm coverage từ job log để hiển thị. Nó không tự đặt ngưỡng tối thiểu.
- `artifacts:reports:coverage_report` cho GitLab đọc file Cobertura hoặc JaCoCo để hiển thị coverage theo dòng. Nó không tự làm job thất bại khi coverage dưới 85%.
- `artifacts:reports:junit` giúp hiển thị test case. Job thường thất bại do test runner trả exit code khác 0, không phải chỉ vì GitLab nhận được XML.
- `artifacts:reports:codequality` hiển thị phát hiện chất lượng. Cần thêm kiểm tra ngưỡng hoặc policy để quyết định finding nào làm pipeline thất bại.
- Security report ghi nhận finding. Việc finding có chặn pipeline hay không phụ thuộc analyzer, cấu hình job, vulnerability policy hoặc cơ chế enforcement đang dùng.

Muốn tạo gate, công cụ hoặc script phải đưa ra kết quả rõ ràng: exit code 0 khi đạt, exit code khác 0 khi vi phạm điều kiện bắt buộc. Job gate cần được cấu hình để lỗi làm pipeline thất bại.

## 3. Chọn điều kiện chất lượng có thể kiểm chứng

Một quality gate tốt cần trả lời bốn câu hỏi:

1. **Đo điều gì?** Ví dụ test pass, coverage line, số lỗ hổng critical hoặc số lỗi mới.
2. **Ngưỡng là bao nhiêu?** Dùng con số hoặc quy tắc rõ ràng, có định nghĩa phạm vi đo.
3. **Nguồn dữ liệu nào?** Test report, coverage XML, scanner report hoặc kết quả build.
4. **Không đạt thì sao?** Job thất bại, pipeline dừng, hoặc cần một ngoại lệ có người duyệt và thời hạn.

Ví dụ chính sách ban đầu:

| Nhóm | Điều kiện ví dụ | Phạm vi áp dụng |
| --- | --- | --- |
| Test | Tất cả test bắt buộc phải pass | Merge request và nhánh phát hành |
| Coverage | Coverage tổng tối thiểu 85%; không giảm quá mức đã thống nhất | Code có thể đo coverage |
| Static analysis | Không có lỗi mới ở mức blocker | Merge request |
| Security | Không có finding critical chưa được xử lý/ngoại lệ | Trước publish hoặc deploy |
| Package | Artifact có thể xác minh, đúng version và commit | Release pipeline |

Coverage tổng có thể che khuất module quan trọng chưa được kiểm thử. Với hệ thống rủi ro cao, nên bổ sung yêu cầu theo module, branch coverage hoặc test cho luồng nghiệp vụ trọng yếu. Cần ghi rõ file được loại khỏi coverage, ví dụ generated code, để các lần chạy dùng cùng cách tính.

## 4. Dùng trạng thái job để chặn pipeline

Trong GitLab, job bắt buộc phải thất bại khi điều kiện chất lượng không đạt. `allow_failure: false` làm rõ rằng lỗi job không được xem là cảnh báo có thể bỏ qua.

```yaml
unit_tests:
  stage: test
  script:
    - ./ci/run-tests.sh
    - ./ci/export-coverage-report.sh coverage.xml
  artifacts:
    paths:
      - coverage.xml
    expire_in: 1 week
  allow_failure: false

security_gate:
  stage: quality
  script:
    - ./ci/check-security-policy.sh
  allow_failure: false
```

`allow_failure` mặc định thường là `false` cho job thông thường, nhưng nên khai báo tường minh ở các job quyết định phát hành. Nếu đặt `allow_failure: true`, job có thể thất bại mà pipeline vẫn được coi là thành công; đây không phù hợp với điều kiện bắt buộc.

`when: manual` cần chú ý thêm: manual job khai báo trực tiếp ở cấp job thường có `allow_failure: true` mặc định, trong khi manual job được tạo qua `rules` có mặc định khác. Nếu một bước phê duyệt thủ công phải chặn pipeline cho đến khi được chạy, hãy đặt `allow_failure: false` rõ ràng và kiểm tra trạng thái pipeline thực tế.

Không biến một gate bắt buộc thành `when: manual` với `allow_failure: true`, vì pipeline có thể xanh dù người vận hành chưa thực hiện kiểm tra.

## 5. Đặt ngưỡng coverage thực sự

Thuộc tính `coverage` dùng regex để đọc phần trăm từ log, còn `coverage_report` giúp GitLab hiển thị dữ liệu theo dòng. Muốn ngưỡng coverage làm pipeline thất bại, hãy cấu hình test/coverage tool hoặc một script kiểm tra trả exit code khác 0 khi dưới ngưỡng.

Ví dụ với Python và `pytest-cov`:

```yaml
unit_tests:
  stage: test
  image: python:3.12
  script:
    - pip install pytest pytest-cov
    - pytest --cov=src --cov-report=term --cov-report=xml:coverage.xml
    - coverage report --fail-under=85
  coverage: '/TOTAL\s+\d+\s+\d+\s+(\d+(?:\.\d+)?%)/'
  artifacts:
    when: always
    reports:
      coverage_report:
        coverage_format: cobertura
        path: coverage.xml
    paths:
      - coverage.xml
    expire_in: 1 week
  allow_failure: false
```

Trong ví dụ, `coverage report --fail-under=85` làm lệnh thất bại nếu tổng coverage thấp hơn 85%. Regex `coverage` chỉ giúp GitLab trích xuất phần trăm từ log. File XML được khai báo để GitLab hiển thị coverage theo dòng. Nếu project dùng công cụ khác, thay lệnh kiểm tra bằng tính năng threshold tương ứng hoặc script đọc report và trả exit code đúng.

Khi đặt ngưỡng, cần xác định:

- Đo line coverage, branch coverage hay một metric khác.
- Đo toàn repository hay chỉ phần code mới/thay đổi.
- Các thư mục generated code, migration hoặc adapter có được loại trừ không.
- Ngưỡng có phù hợp với baseline hiện tại và kế hoạch nâng chất lượng không.

Không chỉ đặt regex và cho rằng coverage gate đã hoạt động. Hãy thử một lần chạy dưới ngưỡng để xác nhận job thật sự thất bại.

## 6. Gate cho Code Quality và static analysis

Static analysis có thể phát hiện lỗi tiềm ẩn, code smell, độ phức tạp hoặc vi phạm quy ước. Tool thường tạo report và trả exit code tùy cấu hình. Nếu mục tiêu là chỉ chặn lỗi mới hoặc lỗi mức blocker, cần cấu hình analyzer hoặc wrapper script so sánh kết quả với policy đã thống nhất.

Ví dụ:

```yaml
code_quality_gate:
  stage: quality
  script:
    - ./ci/run-code-quality.sh
    - ./ci/enforce-code-quality-policy.sh --fail-on blocker
  artifacts:
    when: always
    reports:
      codequality: gl-code-quality-report.json
    paths:
      - gl-code-quality-report.json
    expire_in: 1 week
  allow_failure: false
```

Hai script là wrapper do repository quản lý. `run-code-quality.sh` cần tạo report đúng schema; `enforce-code-quality-policy.sh` cần đọc kết quả và trả mã lỗi khi phát hiện vi phạm. Tên file và tham số `--fail-on` trong ví dụ là giao diện của script nội bộ, không phải cú pháp chung được mọi scanner cung cấp.

Đối với codebase đã có nhiều finding, có thể dùng baseline để không chặn toàn bộ thay đổi ngay lập tức. Khi đó, gate nên chặn finding mới hoặc finding cũ bị làm nghiêm trọng hơn, đồng thời có kế hoạch giảm dần baseline. Baseline cần được quản lý và review; nếu tự động cập nhật mà không kiểm soát, nhóm có thể vô tình chấp nhận thêm lỗi.

## 7. Gate cho bảo mật và dependency

Security gate thường đánh giá SAST, secret detection, dependency scanning, container scanning hoặc DAST. Mỗi công cụ có schema, severity và điều kiện chạy khác nhau.

Một policy ví dụ:

| Mức độ | Quyết định ví dụ |
| --- | --- |
| Critical | Chặn phát hành cho đến khi sửa hoặc có ngoại lệ được phê duyệt |
| High | Chặn production; có thể cho phép môi trường thử nghiệm theo policy |
| Medium | Tạo issue và yêu cầu xử lý theo SLA |
| Low/Info | Theo dõi, không nhất thiết chặn pipeline |

Ngưỡng phải xét exploitability, exposure, loại ứng dụng, dữ liệu xử lý và khả năng giảm thiểu. Một finding có thể là false positive, nhưng không nên xóa hoặc bỏ qua tùy tiện. Ngoại lệ cần có lý do, người chịu trách nhiệm, phạm vi và ngày hết hạn.

Ví dụ job security gate:

```yaml
security_scan:
  stage: quality
  script:
    - ./ci/run-security-scans.sh
    - ./ci/enforce-vulnerability-policy.sh --block-critical
  artifacts:
    when: always
    paths:
      - reports/security/
    expire_in: 1 week
  allow_failure: false
```

Các lệnh trên là wrapper của project. Script quét phải tạo report cần thiết và policy checker phải trả exit code khác 0 nếu có finding thuộc diện chặn. Nếu dùng GitLab security analyzer/template, hãy xác nhận cách analyzer xử lý vulnerability và dùng vulnerability management/policy enforcement tương ứng. Chỉ khai báo `artifacts:reports:sast` hoặc lưu JSON không tự bảo đảm critical finding sẽ làm pipeline thất bại.

Không cấp production secrets cho job quét mã không tin cậy nếu scanner không thực sự cần chúng. Runner của security job cũng cần được cô lập và có quyền mạng phù hợp.

## 8. Tạo một quality gate tổng hợp bằng `needs`

Một pipeline có thể chạy các kiểm tra độc lập song song, sau đó có một job tổng hợp chỉ chạy khi tất cả điều kiện bắt buộc đã đạt. `needs` mô tả dependency giữa job và có thể cho pipeline chạy theo DAG thay vì phải chờ toàn bộ stage trước.

Ví dụ cấu trúc:

```yaml
stages:
  - test
  - quality
  - gate
  - package
  - deploy

unit_tests:
  stage: test
  script:
    - ./ci/run-tests.sh
    - ./ci/export-coverage-report.sh coverage.xml
  artifacts:
    paths:
      - coverage.xml
    expire_in: 1 week
  allow_failure: false

coverage_gate:
  stage: quality
  needs:
    - job: unit_tests
      artifacts: true
  script:
    - ./ci/check-coverage-threshold.sh coverage.xml 85
  allow_failure: false

code_quality_gate:
  stage: quality
  script:
    - ./ci/run-code-quality.sh
    - ./ci/enforce-code-quality-policy.sh
  allow_failure: false

security_gate:
  stage: quality
  script:
    - ./ci/run-security-scans.sh
    - ./ci/enforce-security-policy.sh
  allow_failure: false

quality_gate:
  stage: gate
  needs:
    - job: unit_tests
      artifacts: false
    - job: coverage_gate
      artifacts: false
    - job: code_quality_gate
      artifacts: false
    - job: security_gate
      artifacts: false
  script:
    - echo "All required quality checks passed"
  allow_failure: false

package_release:
  stage: package
  needs:
    - job: quality_gate
      artifacts: false
  script:
    - ./ci/package-release.sh
  artifacts:
    paths:
      - dist/
    expire_in: 2 weeks

deploy_production:
  stage: deploy
  needs:
    - job: package_release
      artifacts: true
  environment:
    name: production
  script:
    - ./ci/deploy-production.sh dist/
  rules:
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
      when: manual
      allow_failure: false
```

Luồng xử lý:

1. `unit_tests` chạy test và tạo coverage file mà `coverage_gate` cần.
2. `coverage_gate`, `code_quality_gate` và `security_gate` chạy ở stage quality; chúng có thể thực thi song song nếu không có dependency khác.
3. `quality_gate` chỉ chạy khi tất cả job được liệt kê trong `needs` hoàn tất thành công.
4. `package_release` chỉ bắt đầu sau khi `quality_gate` thành công.
5. `deploy_production` nhận artifact từ job package và chỉ được tạo cho default branch theo rule trong ví dụ; đây là manual deployment có tính blocking.

Các script trong ví dụ là giao diện do repository cung cấp. `unit_tests` cần lưu `coverage.xml` bằng artifact; các script policy phải trả exit code khác 0 khi vi phạm. Nếu một job bắt buộc thất bại hoặc bị skip ngoài ý muốn, các job phụ thuộc sẽ không hoàn thành theo luồng thành công và package/deploy bị chặn.

`needs:artifacts: false` có nghĩa job cần chờ dependency nhưng không cần tải artifact từ nó. Với job cần file, bật `artifacts: true` và bảo đảm job nguồn đã khai báo `artifacts:paths` hoặc report phù hợp.

## 9. Cẩn trọng với `rules`, job bị skip và dependency tùy chọn

Quality gate chỉ có tác dụng nếu nó được tạo trong pipeline cần bảo vệ. Một job có thể bị loại khỏi pipeline bởi `rules`, `only/except` cũ hoặc điều kiện workflow. Nếu `security_gate` chỉ chạy trên branch nhưng pipeline tag release không tạo job này, tag pipeline có thể không được kiểm tra bảo mật.

Các nguyên tắc:

- Xác định rõ gate phải chạy trên merge request, default branch, release tag, schedule hay pipeline downstream.
- Đồng bộ điều kiện `rules` giữa các job bắt buộc để chúng cùng xuất hiện trong pipeline phù hợp.
- Tránh rule rộng kiểu bỏ qua mọi pipeline không phải push nếu release được tạo bằng tag hoặc API.
- Không dùng `needs:optional` cho một gate bắt buộc nếu việc thiếu job có thể cho phép package/deploy tiếp tục.
- Nếu một kiểm tra chỉ áp dụng cho một loại thay đổi, cần định nghĩa rõ điều kiện bỏ qua và bảo đảm các pipeline phát hành vẫn chạy kiểm tra cần thiết.

Ví dụ, một security scan chỉ chạy trên merge request nhưng không chạy ở tag release có thể để lọt thay đổi nếu release pipeline không có gate tương đương. Hãy xác định pipeline source mà tổ chức sử dụng rồi kiểm thử từng đường đi.

## 10. Merge request checks và điều kiện merge

Pipeline xanh là một tín hiệu, nhưng để ngăn merge khi pipeline chưa đạt, project cần bật các thiết lập merge check phù hợp. Tùy phiên bản và giao diện GitLab, có thể yêu cầu pipeline thành công trước khi merge, yêu cầu approvals hoặc dùng merge trains.

Nên kết hợp:

- Protected branch cho nhánh mặc định/release.
- Quyền merge giới hạn theo vai trò.
- Pipeline thành công là điều kiện bắt buộc trước merge.
- Approval rules cho thay đổi nhạy cảm như `.gitlab-ci.yml`, dependency policy hoặc deployment config.
- Merge request pipeline chạy trên đúng commit và có các job quality gate cần thiết.

Nếu project cho phép merge khi pipeline pending hoặc bỏ qua pipeline, quality gate trong YAML không thể bảo đảm mọi thay đổi đều đã được kiểm tra. Hãy rà soát cài đặt project/group và quyền người dùng.

## 11. Bảo vệ bước publish và deploy

Quality gate cần nối với hành động phát hành thực tế. Nếu package hoặc deploy không phụ thuộc vào gate, pipeline vẫn có thể phát hành dù một job chất lượng thất bại.

Với GitLab CI/CD, có thể kết hợp:

- `needs` để package/deploy chỉ nhận artifact từ job cần thiết và chờ quality gate.
- Protected branch/tag để giới hạn nguồn mã được phát hành.
- Protected environments để giới hạn ai có thể deploy tới production.
- Deployment approvals nếu quy trình yêu cầu người có thẩm quyền duyệt.
- Protected CI/CD variables và runner chuyên dụng để giới hạn secrets.
- Artifact gắn với commit/version đã qua gate, không build lại một nội dung khác sau khi kiểm tra.

Manual deployment job nên được cấu hình rõ `allow_failure: false` nếu pipeline phải chờ người vận hành. Nếu manual job chỉ mang tính tùy chọn, trạng thái pipeline có thể được coi là thành công trước khi job được chạy; điều này cần phù hợp với quy trình release.

## 12. Quản lý ngoại lệ mà không vô hiệu hóa gate

Trong thực tế có thể xuất hiện finding chưa thể sửa ngay, test flaky hoặc scanner có false positive. Cần quy trình ngoại lệ có kiểm soát:

1. Ghi rõ finding/test nào được miễn, lý do và bằng chứng.
2. Chỉ định người chịu trách nhiệm chấp nhận rủi ro.
3. Đặt phạm vi hẹp: một finding, một project hoặc một release cụ thể.
4. Đặt ngày hết hạn và điều kiện xem xét lại.
5. Theo dõi ngoại lệ trong issue/policy repository để có lịch sử review.
6. Không dùng `allow_failure: true` toàn cục để bỏ qua mọi lỗi scanner.

Với flaky test, có thể chạy lại có giới hạn để phân biệt lỗi hạ tầng với lỗi sản phẩm. Nhưng retry không nên biến test thất bại thành pass một cách âm thầm; cần lưu lịch sử retry và có owner xử lý test không ổn định.

## 13. Kiểm thử chính quality gate

Một quality gate chưa được thử trong tình huống thất bại có thể chỉ là cấu hình trang trí. Hãy kiểm tra cả trường hợp đạt và không đạt.

| Kịch bản | Kết quả mong đợi |
| --- | --- |
| Tất cả test pass, coverage đạt, không có finding bị chặn | `quality_gate` thành công; package/deploy đủ điều kiện |
| Một unit test thất bại | Pipeline thất bại; gate/package/deploy không chạy theo đường thành công |
| Coverage dưới ngưỡng | `coverage_gate` thất bại; không package/deploy |
| Scanner phát hiện lỗ hổng thuộc mức chặn | `security_gate` thất bại; report vẫn được lưu nếu có thể |
| Script tạo report sai định dạng | Job kiểm tra report phát hiện lỗi hoặc report không được GitLab phân tích; không kết luận pass chỉ từ file tồn tại |
| Gate job bị loại khỏi pipeline do rules | Kiểm tra cấu hình để bảo đảm pipeline release không thể đi tiếp khi gate bắt buộc vắng mặt |
| Manual deployment chưa được duyệt | Pipeline chờ nếu job được cấu hình blocking; không tự coi bước deploy đã hoàn tất |

Có thể thử nghiệm trên branch sandbox bằng cách tạm hạ coverage, tạo một test thất bại có chủ đích hoặc dùng fixture scanner có finding đã biết. Sau khi xác minh, khôi phục code/config và xác nhận pipeline bình thường chạy đạt. Không đưa lỗ hổng hoặc secret thật vào repository chỉ để thử gate.

## 14. Theo dõi và cải tiến quality gate

Gate cần đủ nghiêm để bảo vệ sản phẩm nhưng không nên tạo quá nhiều cảnh báo sai khiến nhóm tìm cách bỏ qua.

Theo dõi các chỉ số:

- Tỷ lệ pipeline bị chặn theo từng loại gate.
- Thời gian từ khi mở merge request tới khi tất cả gate hoàn tất.
- Tỷ lệ flaky test và số lần retry.
- Số finding mới, số finding được chấp nhận ngoại lệ và thời gian tồn tại của ngoại lệ.
- Coverage theo module/đường đi quan trọng, không chỉ một con số tổng.
- Số lần release phải rollback hoặc hotfix do lỗi lọt qua gate.

Khi gate quá chậm, có thể chạy các kiểm tra độc lập song song bằng `needs`, dùng cache dependency đúng cách hoặc chỉ chạy kiểm tra nặng theo điều kiện đã xác định. Không loại bỏ gate quan trọng chỉ để giảm thời gian pipeline.

Khi gate quá nhiều false positive, hãy điều chỉnh rule, baseline và công cụ theo quy trình review; giữ nguyên nguyên tắc rằng mọi ngoại lệ phải có owner và thời hạn.

## 15. Checklist hoàn thành

- [ ] Phân biệt report hiển thị với điều kiện thực sự làm job/pipeline thất bại.
- [ ] Xác định test, coverage, code quality và security threshold cần thiết.
- [ ] Dùng exit code và `allow_failure: false` cho các job bắt buộc.
- [ ] Kiểm tra coverage bằng công cụ hoặc script có ngưỡng thực thi.
- [ ] Bảo đảm scanner policy trả kết quả thất bại khi có finding bị chặn.
- [ ] Dùng `needs` để package/deploy phụ thuộc vào quality gate.
- [ ] Kiểm tra `rules` để gate không bị bỏ qua trong MR, branch hoặc tag release.
- [ ] Cấu hình merge checks, protected branches và protected environments phù hợp.
- [ ] Quản lý ngoại lệ có lý do, owner và thời hạn.
- [ ] Thử cả trường hợp pass và fail trước khi dùng gate cho release thật.

Khi mỗi điều kiện chất lượng có cách đo, ngưỡng và hành động khi vi phạm rõ ràng, pipeline có thể tự động dừng trước khi xuất bản hoặc triển khai một phiên bản chưa đáp ứng yêu cầu của nhóm.
