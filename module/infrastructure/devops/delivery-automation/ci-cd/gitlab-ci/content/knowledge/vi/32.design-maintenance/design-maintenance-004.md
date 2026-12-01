# Kiểm tra cấu hình trên nhánh thử trước khi thay đổi diện rộng

Một thay đổi nhỏ trong `.gitlab-ci.yml` có thể ảnh hưởng tới mọi merge request, runner, artifact hoặc lần phát hành của một project. Nếu cấu hình nằm trong CI template dùng chung, thay đổi còn có thể tác động đến nhiều repository cùng lúc. Vì vậy, trước khi sửa cấu hình trên nhánh mặc định hoặc cập nhật template chung, hãy kiểm tra trên một nhánh thử có phạm vi giới hạn, xác minh cả cấu hình đã merge lẫn hành vi pipeline thực tế, sau đó triển khai theo từng đợt.

Trong GitLab CI/CD, việc kiểm tra cần đi qua nhiều lớp: cú pháp YAML và include, pipeline graph được tạo, job thực sự chạy trên runner phù hợp, biến và artifact được truyền đúng, rồi mới thử deploy vào môi trường thử nghiệm. CI Lint báo cấu hình có hợp lệ hay không; pipeline chạy trên nhánh thử mới chứng minh được các job có hoạt động với runner, quyền và dịch vụ thực tế hay không.

## 1. Vì sao cần nhánh thử?

Nhánh thử là nơi xác minh thay đổi trước khi áp dụng vào nhánh mặc định hoặc template mà nhiều project đang sử dụng. Nó giúp giới hạn tác động và tạo cơ hội so sánh kết quả với cấu hình hiện tại.

Các thay đổi nên được thử trước gồm:

- Thêm, xóa hoặc đổi tên job/stage.
- Thay `workflow:rules`, job `rules`, `only/except`, `needs` hoặc `dependencies`.
- Thay `include`, CI component, shared template hoặc phiên bản template.
- Thay image, service, package manager, cache key hoặc artifact path.
- Đổi runner tags, executor, timeout, retry, interruptible hoặc concurrency.
- Đổi CI/CD variables, protected/masked settings hoặc cách lấy secret.
- Thay quy trình build, scan, publish, deploy hoặc rollback.
- Thay đổi có thể tác động đến nhiều project, group hoặc runner pool.

Nhánh thử không phải một bản sao production có toàn bộ quyền. Nên dùng runner, biến và môi trường thử nghiệm có phạm vi riêng. Nếu cần kiểm tra một thay đổi ảnh hưởng tới group/instance runner hoặc group variables, một nhánh trong project đơn lẻ chưa đủ để chứng minh cấu hình ở cấp quản trị hoạt động đúng; cần một project pilot hoặc subgroup thử nghiệm được cấu hình tương đương.

## 2. Xác định phạm vi và baseline trước khi sửa

Trước khi tạo nhánh thử, ghi nhận cấu hình hiện tại và xác định thay đổi cần chứng minh điều gì.

| Nội dung | Cần ghi nhận |
|---|---|
| Source | Commit SHA, branch/tag và phiên bản `.gitlab-ci.yml` hiện tại. |
| Includes | Project, file, ref hoặc component version đang được dùng. |
| Pipeline graph | Các stage/job, `needs`, rules và nguồn pipeline. |
| Runner | Tags, executor, protected status, concurrency và thời gian chờ. |
| Variables/secrets | Tên biến, phạm vi project/group, protected/masked và nguồn secret; không ghi giá trị bí mật. |
| Artifact/cache | Đường dẫn, retention, cache key và job tiêu thụ. |
| Hiệu năng | Queue wait, tổng thời gian pipeline, thời gian từng job và tỷ lệ retry/failure. |
| Release behavior | Môi trường được deploy, người phê duyệt và cách rollback. |

Baseline giúp phân biệt lỗi do thay đổi mới với sự cố đã tồn tại. Ví dụ, nếu pipeline vốn đã chờ runner 8 phút, sau thay đổi thời gian chờ 9 phút không nhất thiết do YAML; cần so sánh nhiều lần chạy tương đương và xem runner pool.

Định nghĩa tiêu chí chấp nhận trước khi thử, chẳng hạn: tất cả job bắt buộc được tạo đúng, không có secret xuất hiện trong job không tin cậy, test pass, artifact có thể tải ở downstream, queue wait không tăng quá ngưỡng và deploy staging có thể rollback.

## 3. Tạo nhánh thử và giới hạn tác động

Tạo nhánh riêng từ commit mới nhất của nhánh mặc định, ví dụ `ci-config-trial`. Tên nhánh nên thể hiện mục đích và dễ tìm trong pipeline history.

Quy trình đề xuất:

1. Đồng bộ nhánh mặc định và tạo `ci-config-trial`.
2. Thay đổi cấu hình trong một commit nhỏ, có mô tả rõ mục đích.
3. Nếu thay đổi shared template, tạo nhánh thử tương ứng trong repository template.
4. Trong project pilot, trỏ `include:project` tới nhánh thử đó.
5. Chạy CI Lint/Pipeline Editor để kiểm tra cấu hình đã resolve.
6. Tạo merge request từ nhánh thử để kiểm tra MR pipeline.
7. Chạy branch pipeline trên nhánh thử và xác minh job thực tế.
8. Chỉ deploy vào môi trường thử nghiệm với credential riêng.
9. Ghi nhận kết quả, sửa lỗi và lặp lại trước khi đề xuất rollout.

Nếu nhánh thử cần nhận protected variables hoặc protected runner để kiểm tra một luồng được bảo vệ, chỉ bật quyền trên project pilot và bảo đảm nhánh thử được bảo vệ theo chính sách. Không bật quyền truy cập protected resources cho fork MR hoặc source không tin cậy chỉ để làm pipeline thử chạy được.

## 4. Kiểm tra YAML bằng CI Lint và Pipeline Editor

Trước khi chạy job, dùng công cụ kiểm tra cấu hình của GitLab:

- Mở **Build > Pipeline editor** hoặc **CI/CD > Editor** tùy phiên bản giao diện.
- Chọn branch/ref cần kiểm tra, đặc biệt là nhánh thử.
- Dùng chức năng **Validate** hoặc CI Lint để kiểm tra cú pháp và cấu hình đã được resolve.
- Xem merged YAML để kiểm tra nội dung đến từ `include` và thứ tự merge.
- Xem pipeline graph/simulation nếu phiên bản GitLab hỗ trợ để xác nhận job được tạo theo rules.

CI Lint có thể phát hiện YAML sai, keyword không hợp lệ, include không tìm thấy hoặc một số lỗi cấu trúc pipeline. Tuy nhiên, nó không thay thế việc chạy job: runner có thể thiếu tag, image không pull được, secret không có trong ref thử hoặc script có lỗi lúc thực thi.

### Các mục cần kiểm tra trong merged YAML

- `include` có trỏ đúng project, file và ref không?
- Template mới có ghi đè `rules`, `variables`, `image`, `before_script` hoặc `stages` ngoài dự kiến không?
- Job có stage tồn tại trong `stages` không?
- `needs` có tham chiếu job tồn tại và không tạo dependency không hợp lệ không?
- `rules` có tạo pipeline/job cho đúng `CI_PIPELINE_SOURCE` và ref không?
- Biến được mở rộng đúng ở nơi cần thiết không?
- Có job nào vô tình được tạo trên mọi branch/tag do rule quá rộng không?
- Job release/deploy có bị lộ trên nhánh thử hoặc MR không?

Nếu CI Lint chỉ kiểm tra một file đơn lẻ, hãy xác minh cả cấu hình đã merge với các include và ref thực tế mà pipeline sẽ dùng. Kết quả lint của file template riêng chưa đủ để chứng minh project tiêu thụ template tạo đúng graph.

## 5. Thử shared template bằng `include:project`

Khi thay đổi nằm trong repository CI template dùng chung, không cần publish template mới ngay. Tạo nhánh thử trong repository template rồi cho một project pilot tham chiếu trực tiếp nhánh đó.

Ví dụ trong `.gitlab-ci.yml` của project pilot:

```yaml
include:
  - project: platform/ci-templates
    ref: ci-template-trial
    file:
      - /templates/base.yml
      - /templates/security.yml

stages:
  - validate
  - test
  - package

validate_project:
  stage: validate
  script:
    - ./ci/validate-project-config.sh
```

`ref: ci-template-trial` yêu cầu GitLab lấy template từ nhánh thử của repository `platform/ci-templates`. Khi nhánh template thay đổi, project pilot có thể kiểm tra nội dung mới mà chưa ảnh hưởng các project vẫn tham chiếu ref hiện tại.

Trong lúc thử nghiệm, cần kiểm tra quyền đọc repository template của project tiêu thụ. Include có thể thất bại nếu project pilot không có quyền truy cập hoặc tên file/ref sai.

Khi phát hành template chính thức, nên dùng tag version bất biến hoặc commit SHA được phê duyệt thay vì phụ thuộc lâu dài vào một branch có thể tiếp tục thay đổi. Ghi lại version template trong release note để project tiêu thụ có thể nâng cấp có chủ đích.

## 6. Kiểm tra nguồn pipeline và job rules

Một cấu hình có thể hợp lệ về YAML nhưng không tạo pipeline hoặc tạo thừa job do `workflow:rules` và job `rules` không khớp.

Ví dụ nhánh thử chỉ cho phép MR pipeline và push pipeline của branch thử:

```yaml
workflow:
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH == "ci-config-trial"'
    - when: never

stages:
  - validate
  - test

validate_config:
  stage: validate
  rules:
    - if: '$CI_COMMIT_BRANCH == "ci-config-trial"'
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
  script:
    - ./ci/validate-config.sh

unit_tests:
  stage: test
  rules:
    - if: '$CI_COMMIT_BRANCH == "ci-config-trial"'
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
  script:
    - ./ci/unit-test.sh
```

Đây là ví dụ giới hạn pipeline cho mục đích thử nghiệm. Nếu project cần schedule, API, trigger hoặc downstream pipeline, phải bổ sung rule tương ứng có chủ đích. Không sao chép nguyên ví dụ này vào production mà không rà soát nguồn pipeline hiện có.

Kiểm tra các tình huống:

| Nguồn | Kết quả mong đợi |
|---|---|
| Push lên `ci-config-trial` | Tạo branch pipeline thử. |
| MR từ `ci-config-trial` | Tạo MR pipeline với các job kiểm tra dự kiến. |
| Push lên branch khác | Không tạo pipeline theo cấu hình thử này. |
| Push tag | Không tạo pipeline trừ khi đã thêm rule tag. |
| Schedule/API/trigger | Chỉ tạo nếu đã thêm rule phù hợp. |

Trong pipeline thực tế, kiểm tra `CI_PIPELINE_SOURCE`, ref và job graph thay vì chỉ nhìn trạng thái xanh/đỏ.

## 7. Chạy job trên runner phù hợp

Sau khi CI Lint pass, chạy pipeline thử để kiểm tra runner và executor thực tế.

Kiểm tra:

- Job có tag nào và runner có đầy đủ tag đó không?
- Runner có được project pilot sử dụng và đang online không?
- Protected runner có yêu cầu protected branch/tag không?
- Executor có thể pull image và khởi chạy service không?
- Network/DNS/TLS có truy cập được dependency registry hoặc dịch vụ test không?
- CPU, memory, disk và concurrency có đủ không?
- Timeout có phù hợp với thời gian thực tế không?

Nếu thay đổi liên quan runner tags hoặc executor, hãy thử trên runner pilot riêng. Đổi tag của runner group/instance có thể ảnh hưởng nhiều project cùng lúc; một pipeline trên nhánh thử không tự cô lập được thay đổi quản trị đó. Nên có runner pilot hoặc pool thử nghiệm có cùng phiên bản và cấu hình gần tương đương trước khi cập nhật pool dùng chung.

Không cho job thử nghiệm chạy trên runner production chỉ để xác nhận cấu hình. Dùng runner pilot với credential và network giới hạn, đặc biệt nếu branch chứa mã chưa được review.

## 8. Kiểm tra variables và secrets

Biến CI/CD có thể đến từ nhiều phạm vi: instance, group, subgroup, project, pipeline, job hoặc dotenv/artifact. Giá trị có thể bị ghi đè theo precedence. Thay đổi biến ở cấp group/instance có thể ảnh hưởng rộng hơn phạm vi nhánh thử.

Trước khi đổi biến:

- Liệt kê tên, scope và mục đích của biến; không xuất giá trị secret vào báo cáo.
- Xác định biến có `protected`, `masked`, `hidden` hoặc environment scope không.
- Kiểm tra ref thử có đủ điều kiện nhận protected variable không.
- Dùng biến thử có giá trị riêng cho staging; không sao chép production credential.
- Kiểm tra script không in `env`, `printenv`, token hoặc secret ra log.
- Kiểm tra pipeline input/variable có bị caller ghi đè ngoài dự kiến không.
- Nếu dùng external secrets/OIDC, xác minh trust policy cho đúng project, ref và environment.

Ví dụ job xác minh chỉ có sự hiện diện của biến thử, không in giá trị:

```yaml
check_trial_variables:
  stage: validate
  script:
    - test -n "$STAGING_API_URL"
    - test -n "$STAGING_DEPLOY_TOKEN"
    - echo "Required staging variables are available"
```

Job này chỉ kiểm tra biến có giá trị; không chứng minh token có quyền đúng hoặc endpoint hoạt động. Có thể thêm một request health check không thay đổi dữ liệu để xác minh quyền truy cập. Không dùng production token trong nhánh thử.

## 9. Kiểm tra artifact, cache và dependency

Thay đổi đường dẫn artifact hoặc cache có thể khiến job downstream không tìm thấy file, tải nhầm kết quả hoặc khôi phục cache không tương thích.

Hãy xác minh:

- Artifact được tạo đúng path và được upload khi job thành công/thất bại theo cấu hình.
- `needs` có tải đúng artifact từ job nguồn không.
- Artifact có thể được tải trong downstream job và tên file không va chạm giữa matrix jobs.
- `expire_in` phù hợp với thời gian cần debug hoặc audit.
- Cache key có thay đổi theo lockfile/runtime/platform khi cần không.
- Cache không bị chia sẻ sai giữa branch không tin cậy và release pipeline.
- Dependency mirror và registry có thể truy cập từ runner thử.
- Build dùng đúng version/digest của image và toolchain dự kiến.

Một pipeline pass nhưng artifact rỗng hoặc sai phiên bản vẫn là kết quả không đạt. Hãy kiểm tra nội dung artifact và metadata, không chỉ xem job có màu xanh.

## 10. Kiểm tra deploy vào môi trường thử nghiệm

Nếu thay đổi ảnh hưởng deploy, tạo một environment riêng như `ci-config-trial` hoặc `staging-ci-trial`. Không trỏ job thử vào production environment.

Ví dụ job deploy thủ công vào môi trường thử:

```yaml
stages:
  - validate
  - test
  - deploy

deploy_ci_trial:
  stage: deploy
  environment:
    name: ci-config-trial
  resource_group: ci-config-trial
  rules:
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH == "ci-config-trial" && $CI_COMMIT_REF_PROTECTED == "true"'
      when: manual
      allow_failure: false
    - when: never
  script:
    - ./ci/deploy.sh ci-config-trial
    - ./ci/smoke-test.sh ci-config-trial
```

Environment cần được cấu hình protected nếu có credential hoặc tài nguyên cần giới hạn người deploy. Job này cần runner và secret dành riêng cho thử nghiệm. `rules` trong YAML không phải lớp bảo mật duy nhất; cần protected environment, protected variables và runner scope phù hợp.

Sau deploy, kiểm tra smoke test, health endpoint, log, error rate và khả năng rollback. Nếu job chỉ kiểm tra pipeline structure, không cần deploy thật; chỉ thực hiện khi thay đổi cần xác minh tương tác với môi trường đích.

## 11. Đánh giá kết quả thử nghiệm bằng tiêu chí cụ thể

Không kết luận thành công chỉ vì pipeline pass một lần. Chạy nhiều trường hợp đại diện, gồm các nguồn pipeline và nhánh có liên quan.

| Nhóm kiểm tra | Bằng chứng cần có |
|---|---|
| Cấu hình | CI Lint pass, merged YAML đúng, không có job ngoài dự kiến. |
| Rules/workflow | MR, branch, tag và schedule tạo đúng pipeline theo policy. |
| Runner | Job vào đúng runner pool, queue wait và executor ổn định. |
| Variables | Chỉ biến đúng scope được cấp; không có secret trong log. |
| Build/test | Exit code và report đúng; test coverage không giảm ngoài ngưỡng. |
| Artifact/cache | File đúng path, downstream tải được, cache không gây sai kết quả. |
| Deploy | Chỉ môi trường thử bị thay đổi; smoke test và rollback hoạt động. |
| Hiệu năng | Thời gian pipeline, runner utilization và retry rate trong ngưỡng. |
| Bảo mật | Không mở protected resource cho source không tin cậy; không có quyền production ngoài ý muốn. |

Ghi lại pipeline URL, commit SHA, runner description, thời điểm, kết quả từng job và các khác biệt so với baseline. Khi có lỗi, phân loại lỗi do YAML, rule, runner, network, secret, script hay dịch vụ bên ngoài.

## 12. Dùng project pilot trước khi rollout nhiều project

Khi thay đổi shared template hoặc group-level configuration, nhánh thử ở một project không đủ đại diện cho tất cả consumer. Chọn một project pilot có pipeline tương đối đầy đủ nhưng không phải dịch vụ rủi ro cao nhất.

Một rollout có thể chia thành:

1. **Lab**: kiểm tra trên project thử nghiệm do nhóm CI quản lý.
2. **Pilot**: áp dụng cho một hoặc vài project đại diện.
3. **Early adopters**: mở rộng cho nhóm project có owner sẵn sàng phản hồi.
4. **Broad rollout**: cập nhật các project còn lại theo đợt.
5. **Default adoption**: đổi version template mặc định hoặc policy chung sau khi các đợt trước ổn định.

Ở mỗi đợt, theo dõi tỷ lệ pipeline pass/fail, runner queue, thời gian build, số lần retry, lỗi include và phản hồi của project owner. Nếu metric vượt ngưỡng hoặc xuất hiện lỗi có ảnh hưởng rộng, dừng đợt tiếp theo và quay lại version đã được xác minh.

## 13. Rollout thay đổi shared template an toàn

Nếu template được tiêu thụ bằng `include:project`, quy trình có thể là:

1. Tạo branch thay đổi trong repository template.
2. Chạy CI Lint và pipeline test ngay trên repository template.
3. Cho project pilot tham chiếu branch thử qua `ref`.
4. Kiểm tra merged YAML và chạy đầy đủ pipeline ở project pilot.
5. Sửa lỗi, review và merge thay đổi vào nhánh phát hành template.
6. Tạo tag version hoặc ghi nhận commit SHA đã được phê duyệt.
7. Nâng cấp project pilot sang version bất biến và xác minh lại.
8. Mở rộng sang từng nhóm consumer, theo dõi metrics.
9. Chỉ cập nhật version mặc định sau khi các consumer quan trọng đã được kiểm tra.

Ưu tiên ref bất biến cho release template. Nếu consumer tham chiếu branch `main`, một thay đổi mới trên branch có thể tác động đến pipeline của consumer ở lần chạy tiếp theo mà không có thay đổi trong repository consumer. Version pin giúp project owner nâng cấp có chủ đích và có thể quay về version trước.

## 14. Rollout thay đổi runner hoặc group settings

Một số cài đặt không nằm trong `.gitlab-ci.yml`, ví dụ runner tags, runner protected flag, group variables, concurrency hoặc executor configuration. Chúng cần quy trình thử riêng:

- Tạo runner pilot hoặc group/subgroup thử nghiệm.
- Dùng cùng phiên bản runner và executor với pool mục tiêu.
- Áp dụng thay đổi trên phạm vi nhỏ trước.
- Chạy job đại diện: build, test, cache, artifact và deploy thử.
- Theo dõi manager online, job pending, system failure, resource usage và network.
- Kiểm tra quyền truy cập protected resource bằng một ref thử được bảo vệ, không dùng fork MR.
- Chuẩn bị giá trị cấu hình cũ để rollback.

Không thay runner tag dùng chung hoặc group variable trên diện rộng chỉ vì một pipeline thử trong project cá nhân đã pass. Các project khác có thể phụ thuộc vào tag, scope hoặc giá trị biến theo cách khác.

## 15. Kế hoạch rollback

Trước khi rollout, xác định cách quay lại trạng thái trước đó. Cách rollback tùy loại thay đổi:

| Thay đổi | Cách rollback |
|---|---|
| `.gitlab-ci.yml` trong project | Revert commit hoặc merge request tạo thay đổi. |
| Shared template | Đổi `include:project.ref` về tag/commit version trước đã xác minh. |
| CI component | Pin lại component version trước. |
| Runner tags/protected settings | Khôi phục tag/flag đã ghi nhận và xác minh runner nhận job đúng. |
| Runner config/concurrency | Khôi phục `config.toml`/deployment config trước rồi restart manager có kiểm soát. |
| Group/project variables | Khôi phục scope/value từ secret manager hoặc bản ghi cấu hình an toàn; không ghi secret vào tài liệu rollback. |
| Artifact/cache layout | Khôi phục path/key trước và giữ tương thích trong thời gian chuyển đổi nếu cần. |

Rollback không chỉ là revert YAML. Nếu thay đổi đã publish artifact hoặc deploy environment, cần kiểm tra side effect ở registry/hệ thống đích và xác minh phiên bản đang chạy. Không xóa cache/artifact cũ trước khi chắc chắn pipeline rollback có thể sử dụng chúng.

## 16. Những lỗi thường gặp khi thử cấu hình

| Triệu chứng | Nguyên nhân thường gặp | Cách xử lý |
|---|---|---|
| CI Lint pass nhưng pipeline không được tạo | `workflow:rules` loại nguồn pipeline hoặc ref không khớp. | Kiểm tra source, branch/tag và thứ tự rules. |
| Job không xuất hiện | Job-level `rules`, `needs` hoặc `only/except` không khớp. | Xem merged YAML và điều kiện từng job. |
| Include không tải được | Sai project/file/ref hoặc project pilot không có quyền đọc template. | Xác minh đường dẫn và quyền đọc; thử đúng ref template. |
| Job pending | Runner offline, tag không khớp, protected setting hoặc hết slot. | Kiểm tra runner assignment, tags, protected flag và concurrency. |
| Job chạy trên runner không mong muốn | Tag quá rộng hoặc runner scope không phù hợp. | Giới hạn runner scope và dùng runner pilot riêng. |
| Biến không tồn tại trên nhánh thử | Biến protected hoặc environment scope không khớp. | Kiểm tra scope/ref; dùng staging variable riêng, không mở production secret. |
| Downstream thiếu artifact | Path, `needs`, `dependencies` hoặc retention không đúng. | Kiểm tra artifact upload và job tải artifact. |
| Pipeline chậm hơn baseline | Thêm job, cache miss, runner quá tải hoặc image pull lâu. | So sánh từng job và runner metrics trước khi rollout. |
| Deploy thử làm thay đổi production | Environment/rules/credential cấu hình sai. | Dừng rollout, kiểm tra protected environment và thu hồi credential nếu cần. |
| Template pilot pass nhưng consumer khác lỗi | Project khác có variables, stages, rules hoặc runner khác. | Mở rộng pilot đại diện và kiểm tra từng nhóm consumer. |

## 17. Checklist trước khi thay đổi diện rộng

- Đã ghi baseline về pipeline graph, thời gian, runner và tỷ lệ lỗi.
- Có nhánh thử riêng và commit nhỏ, dễ revert.
- Đã chạy CI Lint/Pipeline Editor trên cấu hình và merged YAML đúng ref.
- Đã kiểm tra MR/branch/tag/schedule/API sources cần thiết.
- Đã thử job trên runner pilot phù hợp.
- Đã xác minh variables/secrets đúng scope và không lộ trong log.
- Đã kiểm tra artifact, cache, `needs` và report downstream.
- Đã deploy vào môi trường thử nếu thay đổi cần kiểm tra runtime.
- Đã so sánh metrics với baseline và đáp ứng tiêu chí chấp nhận.
- Đã có project pilot đại diện nếu thay đổi shared template/group settings.
- Đã chuẩn bị rollback và xác minh version/config trước đó.
- Đã có owner theo dõi từng đợt rollout và tiêu chí dừng.
- Chỉ mở rộng khi đợt trước ổn định và không có lỗi chưa được giải quyết.

## 18. Ghi nhớ

Thử cấu hình trên nhánh riêng giúp giới hạn tác động trước khi thay đổi `.gitlab-ci.yml`, shared template, runner hoặc group settings trên diện rộng. Hãy ghi baseline, chạy CI Lint/Pipeline Editor trên merged YAML, xác minh workflow/rules, rồi chạy job thật trên runner pilot với variables và environment thử nghiệm. Với template dùng chung, cho một project pilot tham chiếu branch thử trước khi phát hành version bất biến và mở rộng từng đợt. Với runner/group settings, cần pool hoặc subgroup pilot vì các cài đặt này không được cô lập chỉ bằng branch. Mỗi đợt cần có tiêu chí chấp nhận, metrics theo dõi, owner và phương án rollback đã chuẩn bị. Chỉ rollout tiếp khi bằng chứng thử nghiệm xác nhận thay đổi hoạt động đúng trong phạm vi đại diện.

## Tài liệu tham khảo

- [GitLab CI/CD Pipeline Editor](https://docs.gitlab.com/ci/pipeline_editor/)
- [GitLab CI Lint API](https://docs.gitlab.com/api/lint/)
- [GitLab CI/CD YAML syntax: `include`](https://docs.gitlab.com/ci/yaml/#include)
- [GitLab CI/CD variables](https://docs.gitlab.com/ci/variables/)
