# Hoàn thiện tiêu chí nghiệm thu về chất lượng, bảo mật và khả năng vận hành

Một pipeline GitLab CI/CD chỉ được xem là sẵn sàng phát hành khi có bằng chứng rằng artifact đáp ứng yêu cầu chất lượng, không vi phạm chính sách bảo mật và có thể được triển khai, quan sát, phục hồi khi xảy ra sự cố. Pipeline màu xanh là một tín hiệu hữu ích, nhưng chưa đủ nếu test không bao phủ luồng quan trọng, scanner không tạo report, artifact không xác định được nguồn gốc hoặc đội vận hành chưa có cách rollback.

Bài thực hành này tổng hợp các thành phần của module `DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI`: `.gitlab-ci.yml`, job/stage/rules, runner, artifact/cache, variables/secrets, kiểm thử, đóng gói, release gate, protected environment, triển khai và observability. Mục tiêu là xây dựng một bộ tiêu chí nghiệm thu có thể đo, gắn với job cụ thể và lưu bằng chứng cho từng lần phát hành.

## 1. Bối cảnh thực hành

Giả sử nhóm phát triển một dịch vụ HTTP có API, worker xử lý hàng đợi và PostgreSQL. Mỗi thay đổi đi qua merge request; sau khi merge vào nhánh mặc định, nhóm tạo release tag và triển khai production qua GitLab CI/CD.

Pipeline cần chứng minh được các điều sau:

1. Cấu hình pipeline hợp lệ và tạo đúng job cho MR, branch và protected tag.
2. Source code vượt qua lint, unit test, integration test và kiểm tra chất lượng.
3. Dependency, container và source được kiểm tra bảo mật; không có secret bị lộ.
4. Artifact có version/digest, SBOM và thông tin provenance đủ để truy vết.
5. Chỉ artifact đã qua release gate mới được publish và deploy.
6. Production deploy có quyền hạn giới hạn, có phê duyệt và không chạy đồng thời ngoài kiểm soát.
7. Sau deploy, health check, smoke test và chỉ số vận hành đạt ngưỡng.
8. Khi một tiêu chí không đạt, pipeline dừng đúng chỗ và cung cấp thông tin để sửa hoặc rollback.

Luồng tổng quát:

```mermaid
flowchart TD
    A["Merge request"] --> B["Untrusted isolated runner: lint, tests, scans, build"]
    B --> C["MR acceptance gate"]
    C -->|"PASS"| D["Review and merge"]
    C -->|"BLOCK"| E["Report evidence and remediate"]
    D --> F["Protected branch/tag pipeline"]
    F --> G["Protected validation runner: tests, scans, build"]
    G --> H["Release acceptance gate"]
    H -->|"BLOCK"| I["Stop and remediate"]
    H -->|"PASS on tag"| J["Publish and sign artifact"]
    J --> K["Protected production deployment"]
    K --> L["Post-deploy smoke and SLO checks"]
    L -->|"Healthy"| M["Record release and monitor SLO"]
    L -->|"Unhealthy"| N["Rollback / traffic shift / incident response"]
```

## 2. Xác định tiêu chí nghiệm thu trước khi viết YAML

Tiêu chí nghiệm thu phải mô tả kết quả quan sát được, cách đo và hành động khi không đạt. Tránh các tiêu chí chung chung như “test tốt”, “bảo mật ổn” hoặc “deploy thành công”.

Một tiêu chí nên có đủ:

- **Mục tiêu**: điều kiện cần được bảo đảm.
- **Phép đo**: report, metric, lệnh hoặc trạng thái xác minh.
- **Ngưỡng**: giá trị pass/fail được thống nhất trước.
- **Phạm vi**: MR, protected branch, staging hay production.
- **Bằng chứng**: artifact/report/log/link có thể truy xuất.
- **Chủ sở hữu**: nhóm hoặc vai trò chịu trách nhiệm xử lý lỗi.
- **Hành động khi fail**: chặn pipeline, cảnh báo hay tạo ngoại lệ có phê duyệt.

Ví dụ ma trận tiêu chí ban đầu:

| Nhóm | Tiêu chí nghiệm thu | Bằng chứng | Khi không đạt |
|---|---|---|---|
| Cấu hình | CI Lint pass; không có job bắt buộc bị bỏ qua ngoài dự kiến. | Merged YAML, pipeline graph, CI Lint result. | Chặn pipeline. |
| Chất lượng | Lint và test bắt buộc pass; coverage đạt ngưỡng đã thống nhất. | JUnit, coverage report, lint log. | Chặn merge/release theo policy. |
| Độ tin cậy | Integration test và smoke test cho luồng nghiệp vụ chính pass. | Test report, health check. | Chặn promotion. |
| Bảo mật | Không có secret bị lộ; không có finding vượt ngưỡng; dependency/license phù hợp. | Secret scan, vulnerability/license reports. | Chặn release hoặc yêu cầu waiver hợp lệ. |
| Supply chain | SBOM, digest, provenance và chữ ký xác minh được. | SBOM, metadata, attestation/signature verification. | Chặn publish/deploy. |
| Artifact | Artifact bất biến, tải được và đúng commit/digest. | Checksum, image digest, artifact metadata. | Chặn promotion. |
| Triển khai | Chỉ protected ref và người có quyền mới deploy production. | Protected environment, deployment record. | Từ chối deploy. |
| Vận hành | Readiness, smoke test, error rate và latency đạt ngưỡng sau deploy. | Health endpoint, metrics, logs, traces. | Dừng rollout hoặc rollback. |
| Phục hồi | Có runbook, rollback target và người on-call. | Runbook, release history, diễn tập rollback. | Chưa nghiệm thu production. |

Các ngưỡng số phải được nhóm sản phẩm, QA, security và vận hành thống nhất theo mức độ rủi ro. Các giá trị ví dụ trong bài không phải tiêu chuẩn bắt buộc cho mọi dịch vụ.

## 3. Đặt ngưỡng chất lượng có thể đo

Chất lượng phần mềm nên được đánh giá từ nhiều loại kiểm tra. Coverage cao không bù cho test sai; lint pass không chứng minh logic nghiệp vụ đúng; unit test pass không chứng minh tích hợp với database hoặc queue hoạt động.

### Bộ kiểm tra tối thiểu

| Kiểm tra | Mục tiêu | Cách nghiệm thu gợi ý |
|---|---|---|
| YAML/CI Lint | Cấu hình GitLab hợp lệ. | Không có lỗi cấu trúc hoặc include không resolve. |
| Formatting/lint | Quy tắc code nhất quán. | Không có lỗi lint mức blocker. |
| Unit test | Kiểm tra logic từng thành phần. | Tất cả test bắt buộc pass. |
| Integration test | Kiểm tra API, database, queue và dependency. | Luồng chính pass trong môi trường kiểm thử cô lập. |
| Contract/API test | Giữ tương thích giữa service và consumer. | Contract được xác minh với phiên bản hỗ trợ. |
| Static analysis | Phát hiện lỗi và pattern nguy hiểm. | Không có issue vượt ngưỡng policy. |
| Coverage | Đánh giá mức test code. | Ví dụ: tổng coverage từ 80% trở lên và code mới từ 85% trở lên, nếu phù hợp baseline. |
| Performance test | Phát hiện regression. | Ví dụ: p95 không tăng quá 10% so với baseline dưới cùng workload. |

Coverage chỉ là tín hiệu. Nếu coverage tăng nhưng test chỉ kiểm tra đường code mà không xác minh kết quả, chất lượng không nhất thiết tốt hơn. Nên ưu tiên test cho nghiệp vụ quan trọng, lỗi đã từng xảy ra và ranh giới tích hợp.

### Flaky test và retry

Một test thất bại ngẫu nhiên không nên được che bằng retry vô hạn. Theo dõi tỷ lệ flaky, phân biệt lỗi môi trường với lỗi sản phẩm và đặt giới hạn retry rõ ràng. Nếu retry giúp job pass, report vẫn cần lưu attempt ban đầu để nhóm biết độ ổn định thực tế.

Ví dụ ngưỡng vận hành nội bộ có thể là flaky rate dưới 1% trong cửa sổ 30 ngày; test vượt ngưỡng cần owner và ticket khắc phục. Đặt ngưỡng dựa trên dữ liệu thực tế của repository.

## 4. Đặt tiêu chí bảo mật và chuỗi cung ứng

Release gate nên kiểm tra cả source, dependency, artifact và cấu hình triển khai.

| Lĩnh vực | Câu hỏi nghiệm thu | Bằng chứng cần lưu |
|---|---|---|
| Secret detection | Có token/private key/credential bị commit hoặc đóng gói không? | Secret scan report và trạng thái rotate nếu phát hiện. |
| SAST | Có lỗi bảo mật trong source vượt ngưỡng không? | SAST report, rule/severity và finding ID. |
| Dependency scan | Có package lỗi thời hoặc lỗ hổng nghiêm trọng không? | Dependency report, package/version/CVE. |
| Container scan | Image cuối có finding vượt ngưỡng không? | Image digest và container scan report. |
| License compliance | License dependency có phù hợp phân phối không? | License report và quyết định compliance. |
| SBOM | Có danh mục thành phần của artifact đúng digest không? | SBOM CycloneDX/SPDX và subject digest. |
| Provenance | Có thể xác định source, builder, pipeline và quy trình tạo artifact không? | Build metadata/attestation. |
| Signature | Artifact có được ký và chữ ký xác minh được không? | Signature, certificate/identity và verify report. |
| IaC/configuration | Deployment manifest có vi phạm guardrail không? | IaC scan/policy report. |

Chính sách ví dụ cho production:

- Không có secret còn hiệu lực trong source, image hoặc artifact.
- Không có Critical hoặc known-exploited vulnerability chưa xử lý.
- High vulnerability phải được sửa trong SLA hoặc có waiver đúng finding, artifact, môi trường, owner, approver và expiry.
- SBOM phải được tạo cho đúng artifact digest.
- Provenance và signature phải xác minh được theo trust root của tổ chức.
- License bị cấm phải chặn phát hành.
- Scanner lỗi, report thiếu hoặc policy engine không đưa ra kết luận phải fail closed.

Không dùng `allow_failure: true` cho security gate bắt buộc. Waiver không xóa finding; nó ghi nhận quyết định chấp nhận rủi ro trong phạm vi và thời hạn cụ thể. Với malware, credential bị lộ hoặc điều kiện pháp lý không thể miễn trừ, policy có thể cấm waiver hoàn toàn.

## 5. Đặt tiêu chí cho artifact và khả năng tái lập

Artifact phải được nhận diện chính xác xuyên suốt build, scan, publish và deploy. Dùng version bất biến hoặc digest thay cho tag mutable.

Ví dụ metadata tối thiểu:

```json
{
  "project": "platform/orders-api",
  "commit_sha": "abc123...",
  "pipeline_id": "81234",
  "job_id": "90127",
  "artifact": "registry.example.com/platform/orders-api",
  "digest": "sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
  "sbom": "reports/sbom.cdx.json",
  "built_at": "2026-12-01T10:00:00Z"
}
```

Ví dụ trên minh họa cấu trúc, không phải giá trị thật. Release gate cần xác minh digest trong scan report, SBOM, provenance, publish metadata và deploy manifest là cùng một digest. Nếu build lại tạo digest khác, phải đánh giá lại artifact mới.

Tiêu chí artifact nên bao gồm:

- Build từ commit đã xác định; không dùng workspace có file không được version control mà không kiểm tra.
- Dependency được pin bằng lockfile/version và lấy từ nguồn được tin cậy.
- Artifact có checksum hoặc image digest.
- SBOM/provenance được gắn với artifact subject.
- Artifact được lưu trong registry có quyền truy cập và retention phù hợp.
- Deploy dùng chính artifact đã qua gate, không build lại ngầm trong deploy job.
- Có thể truy xuất commit, pipeline, job và người thực hiện release.

## 6. Tiêu chí vận hành và khả năng phục hồi

Một release có thể pass test nhưng vẫn không sẵn sàng production nếu thiếu quan sát hoặc không có cách phục hồi. Cần nghiệm thu cả hành vi sau triển khai.

| Chủ đề | Tiêu chí nghiệm thu | Cách kiểm chứng |
|---|---|---|
| Health/readiness | Ứng dụng chỉ nhận traffic khi sẵn sàng. | Readiness endpoint/probe và smoke test. |
| Liveness | Process lỗi có thể được phát hiện và phục hồi phù hợp. | Probe behavior, restart count và logs. |
| Observability | Có log, metric và trace đủ để điều tra luồng chính. | Kiểm tra dashboard, correlation ID và trace mẫu. |
| SLO | Có mục tiêu availability/latency/error rate phù hợp. | Dashboard và alert rule. |
| Alerting | Sự cố ảnh hưởng người dùng được phát hiện và định tuyến đúng. | Test alert, on-call route và runbook link. |
| Capacity | CPU, memory, connection pool và queue có headroom. | Load test và runtime metrics. |
| Database | Migration tương thích với phiên bản cũ/mới trong rollout. | Migration rehearsal và rollback/forward-fix plan. |
| Backup/restore | Dữ liệu quan trọng có backup và restore đã thử. | Bằng chứng restore test gần nhất. |
| Rollback | Có release trước và thao tác phục hồi đã kiểm thử. | Staging rollback drill hoặc canary abort test. |
| Ownership | Có owner và người on-call sau deploy. | Service catalog/runbook/rotation. |

Ví dụ ngưỡng minh họa: sau deploy, error rate không vượt baseline quá 1 điểm phần trăm trong 10 phút; p95 latency không tăng quá 10%; không có crash loop hoặc queue lag tăng liên tục. Với dịch vụ có SLO khác, hãy dùng ngưỡng của dịch vụ đó và ghi rõ cửa sổ đo.

## 7. Xây dựng acceptance matrix gắn với pipeline job

Mỗi tiêu chí phải được ánh xạ vào một job hoặc bước kiểm tra có đầu ra xác định.

| Stage | Job | Kiểm tra | Output/evidence | Gate |
|---|---|---|---|---|
| validate | `ci_lint` | YAML, include, workflow và rules. | CI Lint result/merged YAML. | Bắt buộc. |
| test | `unit_tests` | Logic ứng dụng. | JUnit, coverage. | Bắt buộc. |
| test | `integration_tests` | Database, queue, API. | JUnit, integration logs. | Bắt buộc. |
| test | `performance_tests` | p95/p99, throughput và resource usage dưới workload xác định. | MR smoke report; full load-test report và baseline comparison. | MR smoke; full test trên protected branch/tag theo policy. |
| package | `build_artifact` | Build package/image và metadata. | Artifact, digest, build metadata. | Bắt buộc. |
| security | `security_scan` | SAST, dependency, secret, license, container và SBOM. | Scanner reports và SBOM. | Bắt buộc. |
| verify | `release_gate` | Tổng hợp mọi policy và evidence. | Decision report PASS/BLOCK/WAIVED. | Bắt buộc. |
| publish | `publish_release` | Publish/sign artifact đã qua gate. | Registry digest, signature. | Protected tag. |
| deploy | `deploy_production` | Triển khai đúng digest. | Deployment record. | Protected environment/manual approval. |
| post_deploy | `post_deploy_verify` | Health, smoke và runtime checks. | Smoke report, metrics snapshot. | Bắt buộc sau deploy. |

Nếu một kiểm tra chỉ được chạy trong pipeline release, đừng ghi rằng mọi MR đều được kiểm tra như vậy. Ghi rõ phạm vi: MR gate, protected branch gate hay production release gate.

## 8. Ví dụ `.gitlab-ci.yml` tổng hợp

Ví dụ sau minh họa cách nối các bước nghiệm thu. Các script `ci/*.sh` là script của repository; cần triển khai chúng để tạo report theo schema đã thống nhất. Runner tags và protected environments cũng phải được cấu hình tại GitLab.

```yaml
workflow:
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH && $CI_COMMIT_REF_PROTECTED == "true"'
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_TAG && $CI_COMMIT_REF_PROTECTED == "true"'
    - when: never

stages:
  - validate
  - test
  - package
  - security
  - verify
  - publish
  - deploy
  - post_deploy

default:
  interruptible: true
  retry:
    max: 1
    when:
      - runner_system_failure

.ci_lint_template:
  stage: validate
  image: registry.example.com/ci/ci-tools:1.4
  script:
    - mkdir -p reports/ci-lint
    - ./ci/validate-merged-config.sh
  artifacts:
    when: always
    paths: [reports/ci-lint/]
    expire_in: 14 days

ci_lint_mr:
  extends: .ci_lint_template
  tags: [untrusted-ephemeral]
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'

ci_lint_release:
  extends: .ci_lint_template
  tags: [protected-validation]
  rules:
    - if: '$CI_COMMIT_REF_PROTECTED == "true" && $CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
    - if: '$CI_COMMIT_TAG && $CI_COMMIT_REF_PROTECTED == "true"'
    - when: never

.unit_tests_template:
  stage: test
  image: registry.example.com/ci/node-test:22
  script:
    - mkdir -p reports/unit
    - ./ci/run-unit-tests.sh
  coverage: '/Lines\s*:\s*(\d+(?:\.\d+)?)%/'
  artifacts:
    when: always
    reports:
      junit: reports/unit/junit.xml
      coverage_report:
        coverage_format: cobertura
        path: reports/unit/coverage.xml
    paths: [reports/unit/]
    expire_in: 14 days

unit_tests_mr:
  extends: .unit_tests_template
  tags: [untrusted-ephemeral]
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'

unit_tests_release:
  extends: .unit_tests_template
  tags: [protected-validation]
  rules:
    - if: '$CI_COMMIT_REF_PROTECTED == "true" && $CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
    - if: '$CI_COMMIT_TAG && $CI_COMMIT_REF_PROTECTED == "true"'
    - when: never

.integration_tests_template:
  stage: test
  image: registry.example.com/ci/integration-test:3.2
  services:
    - name: postgres:16
      alias: db
  variables:
    POSTGRES_USER: test
    POSTGRES_PASSWORD: test
    POSTGRES_DB: app_test
    TEST_DATABASE_URL: "postgres://test:test@db:5432/app_test"
  script:
    - mkdir -p reports/integration
    - ./ci/run-integration-tests.sh
  artifacts:
    when: always
    reports:
      junit: reports/integration/junit.xml
    paths: [reports/integration/]
    expire_in: 14 days

integration_tests_mr:
  extends: .integration_tests_template
  tags: [untrusted-ephemeral]
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'

integration_tests_release:
  extends: .integration_tests_template
  tags: [protected-validation]
  rules:
    - if: '$CI_COMMIT_REF_PROTECTED == "true" && $CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
    - if: '$CI_COMMIT_TAG && $CI_COMMIT_REF_PROTECTED == "true"'
    - when: never

performance_tests_mr:
  stage: test
  image: registry.example.com/ci/performance-tools:1.8
  tags: [untrusted-ephemeral]
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
  script:
    - mkdir -p reports/performance
    - ./ci/run-performance-smoke.sh --profile ci-smoke
  artifacts:
    when: always
    paths: [reports/performance/]
    expire_in: 14 days

performance_tests_release:
  stage: test
  image: registry.example.com/ci/performance-tools:1.8
  tags: [protected-validation]
  rules:
    - if: '$CI_COMMIT_REF_PROTECTED == "true" && $CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
    - if: '$CI_COMMIT_TAG && $CI_COMMIT_REF_PROTECTED == "true"'
    - when: never
  script:
    - mkdir -p reports/performance
    - ./ci/run-performance-tests.sh --baseline config/performance-baseline.json
  artifacts:
    when: always
    paths: [reports/performance/]
    expire_in: 30 days

.security_scan_template:
  stage: security
  image: registry.example.com/ci/security-tools:2.1
  script:
    - mkdir -p reports/security
    - ./ci/scan-source.sh
    - ./ci/scan-dependencies.sh
    - ./ci/scan-secrets.sh
    - ./ci/check-licenses.sh
    - ./ci/generate-sbom.sh dist/image.tar reports/sbom.cdx.json
    - ./ci/scan-container.sh dist/image.tar
  artifacts:
    when: always
    paths:
      - reports/security/
      - reports/sbom.cdx.json
    expire_in: 30 days

security_scan_mr:
  extends: .security_scan_template
  tags: [untrusted-ephemeral]
  needs:
    - job: build_artifact_mr
      artifacts: true
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'

security_scan_release:
  extends: .security_scan_template
  tags: [protected-validation]
  needs:
    - job: build_artifact_release
      artifacts: true
  rules:
    - if: '$CI_COMMIT_REF_PROTECTED == "true" && $CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
    - if: '$CI_COMMIT_TAG && $CI_COMMIT_REF_PROTECTED == "true"'
    - when: never

.build_artifact_template:
  stage: package
  image: registry.example.com/ci/build-tools:5.0
  script:
    - mkdir -p reports dist
    - ./ci/build-package.sh
    - ./ci/build-container-archive.sh dist/image.tar
    - ./ci/write-build-metadata.sh dist/ > reports/build-metadata.json
    - ./ci/checksum-artifact.sh dist/
  artifacts:
    paths:
      - dist/
      - reports/build-metadata.json
      - reports/checksums.txt
    expire_in: 30 days

build_artifact_mr:
  extends: .build_artifact_template
  tags: [untrusted-ephemeral]
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'

build_artifact_release:
  extends: .build_artifact_template
  tags: [protected-validation]
  rules:
    - if: '$CI_COMMIT_REF_PROTECTED == "true" && $CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
    - if: '$CI_COMMIT_TAG && $CI_COMMIT_REF_PROTECTED == "true"'
    - when: never

.acceptance_gate_template:
  stage: verify
  image: registry.example.com/ci/policy-tools:1.2
  allow_failure: false
  script:
    - mkdir -p reports
    - >-
      ./ci/evaluate-acceptance.sh
      --lint reports/ci-lint/
      --unit reports/unit/
      --integration reports/integration/
      --performance reports/performance/
      --security reports/security/
      --sbom reports/sbom.cdx.json
      --build-metadata reports/build-metadata.json
      --artifact dist/
      --decision reports/release-decision.json
  artifacts:
    when: always
    paths: [reports/release-decision.json]
    expire_in: 1 year

mr_acceptance_gate:
  extends: .acceptance_gate_template
  tags: [untrusted-ephemeral]
  needs:
    - job: ci_lint_mr
      artifacts: true
    - job: unit_tests_mr
      artifacts: true
    - job: integration_tests_mr
      artifacts: true
    - job: performance_tests_mr
      artifacts: true
    - job: security_scan_mr
      artifacts: true
    - job: build_artifact_mr
      artifacts: true
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'

release_gate:
  extends: .acceptance_gate_template
  tags: [protected-validation]
  needs:
    - job: ci_lint_release
      artifacts: true
    - job: unit_tests_release
      artifacts: true
    - job: integration_tests_release
      artifacts: true
    - job: performance_tests_release
      artifacts: true
    - job: security_scan_release
      artifacts: true
    - job: build_artifact_release
      artifacts: true
  rules:
    - if: '$CI_COMMIT_REF_PROTECTED == "true" && $CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
    - if: '$CI_COMMIT_TAG && $CI_COMMIT_REF_PROTECTED == "true"'
    - when: never

publish_release:
  stage: publish
  image: registry.example.com/ci/release-publisher:1.0
  tags: [protected-release]
  interruptible: false
  retry: 0
  needs:
    - job: release_gate
      artifacts: true
    - job: security_scan_release
      artifacts: true
    - job: build_artifact_release
      artifacts: true
  rules:
    - if: '$CI_COMMIT_TAG && $CI_COMMIT_REF_PROTECTED == "true"'
    - when: never
  script:
    - mkdir -p reports
    - ./ci/verify-release-decision.sh reports/release-decision.json
    - ./ci/publish-and-sign.sh dist/ reports/build-metadata.json reports/sbom.cdx.json
  artifacts:
    paths: [reports/publish-metadata.json]
    expire_in: 1 year

deploy_production:
  stage: deploy
  image: registry.example.com/ci/production-deployer:1.0
  tags: [protected-production]
  interruptible: false
  retry: 0
  resource_group: production
  environment:
    name: production
  needs:
    - job: publish_release
      artifacts: true
  rules:
    - if: '$CI_COMMIT_TAG && $CI_COMMIT_REF_PROTECTED == "true"'
      when: manual
      allow_failure: false
    - when: never
  script:
    - mkdir -p reports/production-deploy
    - ./ci/deploy-by-digest.sh reports/publish-metadata.json
    - ./ci/wait-for-rollout.sh production
  artifacts:
    when: always
    paths: [reports/production-deploy/]
    expire_in: 1 year

post_deploy_verify:
  stage: post_deploy
  image: registry.example.com/ci/production-verifier:1.0
  tags: [protected-production]
  interruptible: false
  environment:
    name: production
  needs:
    - job: deploy_production
      artifacts: true
  rules:
    - if: '$CI_COMMIT_TAG && $CI_COMMIT_REF_PROTECTED == "true"'
    - when: never
  script:
    - mkdir -p reports/post-deploy
    - ./ci/post-deploy-smoke.sh production
    - ./ci/check-production-slo-window.sh production 10m
  artifacts:
    when: always
    paths: [reports/post-deploy/]
    expire_in: 1 year
```

### Cách đọc pipeline mẫu

- `workflow:rules` chỉ tạo MR pipeline, push pipeline của protected default branch và protected tag pipeline. Project cần bảo vệ default branch; nếu dùng schedule, API, trigger hoặc downstream pipeline thì thêm rule có chủ đích.
- MR jobs chạy trên `untrusted-ephemeral`, không có production credential. Nếu build container ở đây, dùng builder rootless/isolated và không mount Docker socket hoặc host path. Các job kiểm tra trên protected branch/tag chạy lại trên `protected-validation`; runner này cần được đánh dấu protected, cô lập và không chứa deploy secret.
- MR artifacts chỉ phục vụ đánh giá MR. `publish_release` chỉ lấy artifact từ `build_artifact_release` của protected pipeline, không lấy artifact do fork MR tạo.
- `mr_acceptance_gate` là tín hiệu cho MR và chạy trên runner untrusted; protected pipeline chạy lại lint/test/performance/scan/build trên runner validation được bảo vệ trước khi release.
- `release_gate` chạy trên protected validation runner và phụ thuộc report bắt buộc. Script evaluator phải fail closed nếu thiếu report, schema sai, artifact digest không khớp hoặc scanner không hoàn tất.
- `publish_release` và `deploy_production` chỉ chạy trên protected tag; runner tương ứng phải được đánh dấu protected và chỉ được gán đúng project/ref.
- `publish_release` lấy thêm SBOM từ `security_scan_release`, xác minh decision report trước khi publish/sign và đính kèm SBOM/provenance theo quy ước registry. `deploy_production` dùng metadata đã publish để triển khai đúng digest.
- `resource_group: production` tuần tự hóa job production trong project; hệ thống đích vẫn cần lock nếu có nguồn deploy khác GitLab.
- `interruptible: false` giữ job publish/deploy khỏi auto-cancel do commit mới; điều đó không thay thế protected ref, approval hoặc guard version.
- `retry: 0` ở publish/deploy tránh tự chạy lại thao tác có side effect khi runner mất kết nối giữa chừng; trước khi retry thủ công phải kiểm tra registry và trạng thái production.
- `post_deploy_verify` chỉ chạy sau deploy thành công và lưu smoke/SLO evidence riêng.

Đây là skeleton để tổ chức tiêu chí. Các script phải được viết và kiểm thử theo schema report của scanner/tool đang dùng. `coverage` regex phải khớp output thật của test runner. `performance_tests_release` cần chạy trên môi trường tải thử riêng với dữ liệu và traffic được kiểm soát; không phát tải thử trực tiếp vào production nếu chưa có kế hoạch được phê duyệt. Đối với GitLab Security scanning tích hợp, có thể thay script wrapper bằng template/analyzer tương ứng và khai báo report type theo đúng phiên bản GitLab. Hidden jobs có tên bắt đầu bằng dấu chấm chỉ là template cho `extends`, không tự tạo job. Cần kiểm tra merged YAML bằng CI Lint trên phiên bản GitLab thực tế trước khi áp dụng.

## 9. Thiết kế release gate fail-closed

`release_gate` là điểm quyết định trung tâm. Nó không nên chỉ kiểm tra job trước có trạng thái success; cần kiểm tra nội dung report và artifact.

Pseudocode:

```text
require CI Lint report exists and is valid
require unit and integration test reports exist
require required tests have zero failures
require coverage >= configured threshold

require security reports exist and are parseable
require no unapproved secret finding
require vulnerability findings satisfy severity/risk policy
require license policy passes

require SBOM exists and subject digest matches artifact
require build metadata identifies commit, pipeline and builder
require artifact checksum/digest is valid

if any required evidence is missing or invalid:
    decision = BLOCK
else if a finding has a valid scoped waiver:
    decision = WAIVED
else if any mandatory criterion fails:
    decision = BLOCK
else:
    decision = PASS

write decision report with findings, evidence and policy version
exit 0 only for PASS or explicitly permitted WAIVED
```

Không biến report thiếu thành danh sách finding rỗng. Không đọc decision từ biến do người chạy pipeline tự đặt như `SKIP_SECURITY=true`. Waiver phải đến từ nguồn policy được bảo vệ, có owner/approver độc lập, scope đúng artifact/environment và expiry chưa qua.

## 10. Định nghĩa ngưỡng chất lượng theo môi trường

MR, staging và production có thể có mức kiểm tra khác nhau, nhưng không được làm mờ điều kiện tối thiểu của release.

| Tiêu chí | Merge request | Protected branch | Production release |
|---|---|---|---|
| CI Lint/config | Bắt buộc | Bắt buộc | Bắt buộc |
| Unit tests | Bắt buộc | Bắt buộc | Kết quả cùng commit/artifact phải được giữ lại |
| Integration tests | Bắt buộc cho luồng chính | Bắt buộc | Không build lại artifact đã qua gate |
| Coverage | Ngưỡng code mới | Ngưỡng toàn bộ + code mới | Dùng kết quả đã được gate chấp nhận |
| Security scan | Scan source/dependency/secret | Scan đầy đủ theo policy | Scan đúng artifact digest và policy hiện hành |
| SBOM/provenance | Có thể tạo sớm để kiểm tra | Bắt buộc cho release candidate | Bắt buộc và gắn với digest được deploy |
| Publish | Không publish kênh release | Có thể lưu candidate nội bộ | Chỉ protected tag sau gate |
| Deploy | Preview/test environment nếu cần | Staging | Protected environment, manual approval |
| Operational checks | Test service dependencies | Smoke/performance rehearsal | Post-deploy smoke, SLO/alerts và rollback readiness |

Nếu scan ở MR chưa chạy được container scan vì chưa build image, ghi rõ bước đó sẽ chạy ở protected pipeline sau merge. Không đánh dấu MR “đã qua toàn bộ security gate” khi một scanner bắt buộc chưa chạy.

## 11. Nghiệm thu triển khai và post-deploy

Sau khi deploy, cần xác minh ứng dụng thực sự hoạt động với traffic và dependency của môi trường đích.

Checklist post-deploy:

- Deployment/rollout đạt trạng thái hoàn tất trong timeout.
- Pod/instance mới đạt readiness và không restart bất thường.
- Health endpoint trả kết quả đúng.
- Smoke test xác minh các luồng nghiệp vụ quan trọng, không chỉ HTTP 200 ở root.
- Error rate, latency p95/p99, saturation và queue lag nằm trong ngưỡng.
- Không xuất hiện alert nghiêm trọng hoặc lỗi migration.
- Release metadata ghi đúng commit, image digest, pipeline ID và environment.
- Có người on-call/owner theo dõi trong cửa sổ sau deploy.

Ví dụ policy theo dõi 10 phút đầu sau deploy có thể yêu cầu:

- HTTP 5xx không tăng quá ngưỡng đã định so với baseline.
- p95 latency không vượt SLO hoặc regression budget.
- Queue lag không tăng liên tục qua nhiều chu kỳ đo.
- Không có crash loop, OOM kill hoặc restart vượt ngưỡng.
- Smoke test cho login/order/payment (hoặc luồng nghiệp vụ tương ứng) pass.

Không nên dùng một giá trị cố định cho mọi hệ thống. Một API nội bộ, hệ thống thanh toán và batch worker có đặc tính vận hành khác nhau; owner dịch vụ phải xác định SLI/SLO phù hợp.

## 12. Tiêu chí rollback và phục hồi

Rollback phải được định nghĩa trước khi phát hành. Một release được nghiệm thu cần biết:

- Release trước đó là digest/version nào.
- Ai có quyền kích hoạt rollback.
- Cách chuyển traffic hoặc khôi phục workload.
- Thời gian rollback dự kiến và điều kiện xác nhận thành công.
- Database migration có tương thích ngược không.
- Message/side effect đã phát sinh có thể xử lý thế nào.
- Ai nhận alert và điều phối incident.

| Chiến lược | Điều kiện rollback | Hành động |
|---|---|---|
| Rolling | Rollout không tiến triển hoặc error/latency vượt ngưỡng. | Đưa Deployment về revision/image trước và xác minh readiness. |
| Blue-green | Green lỗi sau khi chuyển traffic. | Chuyển route/service về blue còn hoạt động. |
| Canary | Metrics canary vượt ngưỡng ở bất kỳ bước tăng traffic nào. | Abort canary, đưa weight về stable và xác minh route. |
| Package/service release | Artifact mới lỗi và release trước còn tương thích. | Redeploy digest trước, kiểm tra config/schema và smoke test. |

Database migration nên theo mô hình expand-contract khi có nhiều phiên bản chạy song song. Không giả định rollback ứng dụng sẽ tự rollback dữ liệu. Với migration phá hủy hoặc side effect không thể đảo ngược, cần kế hoạch forward-fix/restore riêng.

## 13. Kiểm tra bảo mật của chính pipeline

Pipeline có quyền thực thi code và truy cập registry/deployment nên cấu hình CI cũng cần được nghiệm thu.

- Fork MR chạy trên runner untrusted, không có production secret.
- Protected runner chỉ nhận job từ ref đáp ứng chính sách.
- Protected variables và protected environments có scope tối thiểu.
- Runner release không chia sẻ workspace/cache có thể ghi với runner không tin cậy.
- Không mount Docker socket hoặc chạy privileged job trên runner không tin cậy.
- CI template/include được pin version hoặc commit SHA đã review.
- Token có quyền tối thiểu và thời hạn phù hợp; ưu tiên identity ngắn hạn khi có thể.
- Không in biến môi trường, token hoặc private key vào log/artifact.
- Job deploy có `resource_group`, protected ref và phê duyệt.
- Pipeline không cho phép caller tự đặt biến để bỏ qua gate.

Runner tag chỉ là bộ lọc chọn runner; không phải ranh giới bảo mật. Các lớp bảo vệ phải được cấu hình tại GitLab runner/project/environment và hạ tầng thực thi.

## 14. Bằng chứng nghiệm thu và lưu trữ

Mỗi pipeline release nên tạo một bộ evidence gắn với cùng commit và artifact digest:

| Evidence | Nội dung tối thiểu | Nơi lưu gợi ý |
|---|---|---|
| Pipeline configuration | CI Lint result, merged YAML version/ref. | Job artifact hoặc CI configuration repository. |
| Test evidence | JUnit, coverage, integration test result. | GitLab job artifacts/reports. |
| Security evidence | SAST, dependency, secret, license, container scan. | Security report/artifact store. |
| SBOM | Component/version/license/dependency graph. | Artifact store/registry attestation. |
| Provenance | Source SHA, builder, workflow, parameters, timestamp. | Attestation/provenance store. |
| Artifact metadata | Version, digest, checksum, registry path. | Registry/release metadata. |
| Approval | Người duyệt, thời điểm, environment. | GitLab deployment/approval record. |
| Deployment | Commit, digest, cluster/environment, rollout status. | Deployment record/log. |
| Operational verification | Smoke report, metrics snapshot, alert status. | Job artifact/observability platform. |
| Rollback readiness | Previous digest, runbook và kết quả rehearsal. | Release record/runbook repository. |

Đặt retention theo yêu cầu audit và khả năng truy xuất. Artifact tạm của MR có thể hết hạn nhanh; SBOM, signature, provenance và release decision của production có thể cần lưu lâu hơn trong hệ thống chuyên dụng. Không lưu secret trong bất kỳ evidence nào.

## 15. Bài tập thực hành

Thực hiện theo thứ tự trên project thử nghiệm có runner và môi trường staging riêng.

### Phần A — Xác định yêu cầu

1. Chọn một service có ít nhất một API, một dependency dữ liệu và một luồng nghiệp vụ chính.
2. Ghi baseline về pipeline time, coverage, failure rate, queue wait và runtime metrics.
3. Cùng QA, security và vận hành xác định acceptance matrix cho MR, protected branch và production tag.
4. Chốt ngưỡng pass/fail, owner và cách xử lý ngoại lệ.

### Phần B — Tổ chức pipeline

1. Tạo stages validate, test, package, security, verify, publish, deploy và post-deploy.
2. Dùng `workflow:rules` để chọn MR, default branch và protected tag.
3. Tách runner untrusted cho lint/test/scan khỏi runner protected cho publish/deploy.
4. Lưu JUnit, coverage, security reports, SBOM, build metadata và checksum.
5. Dùng `needs` để release gate nhận đủ evidence.
6. Làm gate fail closed và xuất decision report.

### Phần C — Kiểm chứng release gate

Thử ít nhất các trường hợp sau:

| Tình huống | Kết quả mong đợi |
|---|---|
| CI Lint thất bại | Gate block. |
| Unit test thất bại | Gate block và giữ JUnit report. |
| Thiếu security report | Gate block, không coi là không có finding. |
| Có secret finding | Gate block; thực hiện thu hồi/rotate credential. |
| Có High/Critical finding vượt policy | Gate block hoặc chỉ cho phép waiver hợp lệ theo policy. |
| SBOM digest khác artifact digest | Gate block. |
| Signature/provenance không xác minh được | Gate block. |
| Artifact checksum sai | Gate block. |
| Protected tag và mọi gate pass | Publish job được phép chạy. |
| Pipeline từ fork MR | Không có production secret hoặc protected runner. |

### Phần D — Kiểm chứng vận hành

1. Deploy đúng digest vào staging.
2. Chạy smoke test cho các luồng chính.
3. Đo error rate, latency, saturation và queue lag.
4. Thực hành một lần rollback về release trước.
5. Xác minh alert tới đúng nhóm on-call và runbook có thể làm theo.
6. Ghi lại thời gian phát hiện, thời gian phục hồi và vấn đề phát sinh.

### Phần E — Nghiệm thu cuối

Tạo một release evidence package có pipeline URL, commit SHA, artifact digest, test reports, security reports, SBOM, provenance, signature verification, decision report, approval và post-deploy report. Reviewer phải có thể đi từ release record tới đúng job log và đúng artifact đã triển khai.

## 16. Mẫu biên bản nghiệm thu

| Trường | Giá trị cần điền |
|---|---|
| Service/project | Tên service và GitLab project path. |
| Release/version | Tag, version và artifact digest. |
| Source | Commit SHA và branch/tag. |
| Pipeline | Pipeline ID/URL và pipeline source. |
| Quality | Test summary, coverage, lint result và performance result. |
| Security | Scanner versions, finding summary, waiver IDs nếu có. |
| Supply chain | SBOM format, provenance, signature verification. |
| Deployment | Environment, người duyệt, thời điểm và rollout status. |
| Operations | Smoke result, SLI/SLO snapshot, alert status. |
| Recovery | Previous digest, rollback method và kết quả rehearsal. |
| Decision | ACCEPT / REJECT / ACCEPT WITH APPROVED WAIVER. |
| Owners | Developer, QA, security, release manager và on-call. |

Quyết định `ACCEPT WITH APPROVED WAIVER` chỉ hợp lệ khi waiver có scope và expiry được kiểm tra trong release gate. Không dùng biên bản thủ công để bỏ qua policy engine.

## 17. Lỗi nghiệm thu thường gặp

| Triệu chứng | Nguyên nhân | Cách xử lý |
|---|---|---|
| Pipeline xanh nhưng thiếu report | Job scan/test không tạo file hoặc artifact path sai. | Gate kiểm tra sự tồn tại/schema của report; fail closed. |
| Coverage đạt nhưng lỗi nghiệp vụ vẫn lọt | Test không kiểm tra kết quả hoặc thiếu integration scenario. | Bổ sung test theo luồng người dùng và regression case. |
| Scanner pass nhưng image deploy khác image được scan | Build lại hoặc dùng tag mutable sau scan. | Pin digest và xác minh subject digest xuyên suốt. |
| Secret scan report có finding nhưng release vẫn chạy | Gate chỉ kiểm tra exit code hoặc scanner được allow_failure. | Tổng hợp finding và chặn theo policy; không cho bypass tùy ý. |
| Production deploy chạy từ MR | Workflow/rules hoặc protected environment cấu hình sai. | Hạn chế protected tag/ref, protected runner và environment. |
| Deploy pass nhưng người dùng vẫn lỗi | Thiếu post-deploy smoke/metrics gate hoặc test không đại diện. | Kiểm tra SLI/SLO, luồng nghiệp vụ và alert. |
| Rollback làm ứng dụng không tương thích DB | Migration phá hủy hoặc không theo expand-contract. | Thiết kế migration tương thích ngược và forward-fix plan. |
| Không truy ra artifact của release | Thiếu digest, metadata hoặc retention. | Lưu release evidence package và liên kết pipeline/job/artifact. |
| Waiver tồn tại vô thời hạn | Gate không kiểm tra expiry/revocation. | Bắt buộc expiry UTC và kiểm tra trong mọi release. |

## 18. Checklist nghiệm thu trước production

- Pipeline config được CI Lint xác minh và pipeline graph đúng nguồn.
- Lint, unit, integration và contract tests bắt buộc pass.
- Coverage/performance thresholds được đo và nằm trong ngưỡng đã thống nhất.
- Scanner reports đầy đủ, hợp lệ và thuộc đúng commit/artifact.
- Không có secret bị lộ; finding bảo mật được xử lý hoặc waiver hợp lệ.
- License policy pass.
- SBOM, provenance, signature và digest được xác minh.
- Artifact được pin bằng digest/version bất biến và không build lại trong deploy.
- Release gate fail closed khi thiếu evidence hoặc policy engine lỗi.
- Publish/deploy chỉ từ protected ref với runner và environment được bảo vệ.
- Deployment approval, resource locking và audit record đầy đủ.
- Readiness, smoke test, error rate, latency và queue metrics đạt ngưỡng.
- Dashboard, alert, runbook và on-call owner sẵn sàng.
- Database migration tương thích và backup/restore đã được xem xét.
- Rollback target và thao tác phục hồi đã được kiểm thử.
- Evidence package có thể truy ngược tới commit, pipeline, job và artifact digest.

## 19. Ghi nhớ

Nghiệm thu CI/CD cần kết hợp chất lượng, bảo mật, supply chain và vận hành. Mỗi tiêu chí phải có phép đo, ngưỡng, phạm vi, bằng chứng, owner và hành động khi fail. GitLab pipeline nên tạo report cho lint/test/scan/build, sau đó một release gate fail closed xác minh nội dung report và artifact digest trước khi publish. Production chỉ nhận artifact bất biến đã qua gate từ protected ref và protected environment. Sau deploy, smoke test và metrics phải xác nhận dịch vụ khỏe; runbook, on-call và rollback đã kiểm thử giúp đội vận hành phục hồi khi có lỗi. Khi mọi quyết định gắn với cùng commit, pipeline, job và digest, release có thể được đánh giá và truy vết thay vì chỉ dựa vào một trạng thái pipeline màu xanh.

## Tài liệu tham khảo

- [GitLab CI/CD YAML syntax](https://docs.gitlab.com/ci/yaml/)
- [GitLab CI/CD job artifacts](https://docs.gitlab.com/ci/jobs/job_artifacts/)
- [GitLab unit test reports](https://docs.gitlab.com/ci/testing/unit_test_reports/)
- [GitLab security scanning](https://docs.gitlab.com/user/application_security/)
- [GitLab protected environments](https://docs.gitlab.com/ci/environments/protected_environments/)
- [GitLab CI/CD variables](https://docs.gitlab.com/ci/variables/)
