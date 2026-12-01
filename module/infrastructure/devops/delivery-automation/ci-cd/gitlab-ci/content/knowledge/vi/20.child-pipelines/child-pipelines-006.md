# Liên kết trạng thái thành công hoặc thất bại giữa các pipeline

Trong module **DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI**, người học thực hành thiết kế pipeline GitLab CI/CD bằng `.gitlab-ci.yml`, từ job, stage, rule và runner đến build, kiểm thử, đóng gói và triển khai. Khi chia quy trình thành parent pipeline và child pipeline hoặc kích hoạt pipeline ở project khác, nhóm cần biết kết quả ở pipeline downstream có ảnh hưởng thế nào tới trạng thái pipeline upstream. Nếu không cấu hình quan hệ chờ và truyền trạng thái phù hợp, parent pipeline có thể xanh ngay cả khi child pipeline sau đó thất bại.

Bài học này giải thích trigger job, cách chờ downstream pipeline hoàn tất, sự khác nhau giữa `depend` và `mirror`, cùng cách xử lý manual jobs, `allow_failure`, cancellation và biến được truyền giữa các pipeline. Sau bài học, người học có thể:

- Phân biệt parent-child pipeline và multi-project downstream pipeline.
- Tạo trigger job để khởi chạy pipeline khác.
- Giải thích trạng thái trigger job khi không khai báo `strategy`.
- Dùng `strategy: depend` hoặc `strategy: mirror` để liên kết trạng thái upstream/downstream.
- Dự đoán trạng thái parent khi child thành công, thất bại, bị hủy hoặc chờ manual job.
- Tránh vô tình biến lỗi downstream thành trạng thái thành công bằng `allow_failure`.
- Truyền biến và artifacts đúng cách giữa các pipeline.
- Tổ chức dynamic child pipeline và xử lý lỗi thường gặp.

## 1. Vì sao phải liên kết trạng thái giữa các pipeline?

Một pipeline lớn có thể chia thành nhiều pipeline nhỏ theo thành phần hoặc trách nhiệm. Ví dụ, parent pipeline điều phối build ứng dụng, child pipeline kiểm thử frontend, child pipeline kiểm thử backend và downstream pipeline ở project triển khai. Cách chia này giúp cấu hình dễ bảo trì, phân quyền rõ ràng và cho phép nhiều nhóm làm việc độc lập.

Tuy nhiên, parent pipeline cần biết liệu công việc downstream đã hoàn tất và có thành công hay không. Nếu trigger job chỉ khởi tạo pipeline rồi kết thúc ngay, parent có thể chuyển sang stage tiếp theo trong khi test hoặc deploy ở downstream vẫn đang chạy.

Ví dụ rủi ro:

1. Parent pipeline kích hoạt child pipeline kiểm thử.
2. GitLab tạo child pipeline và trigger job kết thúc thành công ngay.
3. Parent pipeline chuyển sang bước publish.
4. Child pipeline phát hiện test thất bại sau đó.

Trong tình huống này, trạng thái thành công của parent không phản ánh kết quả kiểm thử thực tế. Để parent chờ và phản ánh kết quả downstream, cần cấu hình `strategy` trong trigger job.

## 2. Phân biệt parent-child và multi-project pipeline

GitLab hỗ trợ hai cách phổ biến để kích hoạt downstream pipeline:

| Loại | Cấu hình trigger | Phạm vi | Giá trị `CI_PIPELINE_SOURCE` ở downstream |
| --- | --- | --- | --- |
| Parent-child pipeline | `trigger: include` | Cùng project, ref và commit SHA với parent. | `parent_pipeline` |
| Multi-project pipeline | `trigger: project` | Một project khác và ref/branch được chỉ định. | `pipeline` |

Parent-child phù hợp khi chia một repository thành các pipeline theo thư mục, module hoặc thành phần. Multi-project phù hợp khi một project điều phối quy trình của project khác, ví dụ project ứng dụng kích hoạt project triển khai hoặc project kiểm thử tích hợp.

Hai loại downstream pipeline đều có thể được điều khiển bởi trigger job. Quy tắc liên kết trạng thái thông qua `strategy` áp dụng cho trigger job; cần chọn đúng loại pipeline trước khi cấu hình.

## 3. Trigger job và trạng thái mặc định

Một trigger job dùng `trigger` để yêu cầu GitLab tạo downstream pipeline. Ví dụ parent pipeline kích hoạt child pipeline từ file `.gitlab-ci.yml` khác trong cùng repository:

```yaml
stages:
  - build
  - child
  - release

build_app:
  stage: build
  script:
    - ./ci/build.sh

run_tests:
  stage: child
  trigger:
    include:
      - local: '/ci/child-tests.yml'

publish_app:
  stage: release
  script:
    - ./ci/publish.sh
```

Khi không khai báo `strategy`, trigger job mặc định thành công sau khi downstream pipeline được tạo thành công. Nó không chờ toàn bộ job trong child pipeline kết thúc. Vì vậy, `publish_app` có thể bắt đầu trước khi child pipeline hoàn tất.

Hành vi mặc định có ích khi parent chỉ cần gửi yêu cầu khởi chạy pipeline khác và không cần chờ kết quả. Nhưng nếu downstream là bước kiểm tra hoặc triển khai bắt buộc, cần cấu hình trigger job để chờ và liên kết trạng thái.

Trigger job là một loại job đặc biệt. Nó không chạy `script` như job thông thường; nội dung chính của nó là cấu hình `trigger`, các biến và các thuộc tính được GitLab hỗ trợ cho trigger job.

## 4. Dùng strategy: depend để chờ downstream

`strategy: depend` khiến trigger job chờ downstream pipeline hoàn tất. Trạng thái của trigger job được quyết định dựa trên kết quả downstream:

- Downstream thành công: trigger job thành công.
- Downstream thất bại: trigger job thất bại.
- Downstream bị hủy: trạng thái trigger job phản ánh kết quả hủy theo hành vi của downstream.
- Downstream còn bị chặn bởi manual job bắt buộc: trigger job tiếp tục chờ.

Ví dụ:

```yaml
run_tests:
  stage: child
  trigger:
    include:
      - local: '/ci/child-tests.yml'
    strategy: depend
```

Với cấu hình này, parent pipeline không thể coi bước `run_tests` hoàn tất trước khi child pipeline kết thúc. Nếu child test thất bại, trigger job thất bại và parent pipeline thông thường cũng thất bại.

`depend` vẫn được hỗ trợ, nhưng có một số khác biệt trong cách phản ánh trạng thái so với downstream pipeline. Với cấu hình mới, GitLab khuyến nghị `strategy: mirror` khi cần parent phản ánh chính xác trạng thái downstream.

## 5. Dùng strategy: mirror để phản ánh trạng thái chính xác

`strategy: mirror` làm cho trạng thái trigger job phản ánh trạng thái của downstream pipeline. Tính năng này được giới thiệu từ GitLab 18.2. Khi dùng phiên bản hỗ trợ, đây là lựa chọn nên ưu tiên cho các pipeline cần trạng thái upstream đồng bộ với downstream.

```yaml
run_tests:
  stage: child
  trigger:
    include:
      - local: '/ci/child-tests.yml'
    strategy: mirror
```

Khi dùng `mirror`:

- Parent chờ child pipeline hoàn tất.
- Child thành công thì trigger job thành công.
- Child thất bại thì trigger job thất bại.
- Trạng thái blocked do manual job bắt buộc được phản ánh lên trigger job.
- Các trạng thái downstream khác như canceled hoặc skipped được phản ánh theo trạng thái pipeline tương ứng.

Điểm khác biệt với `depend` là `mirror` phản ánh chính xác trạng thái downstream, bao gồm trạng thái chờ phê duyệt. `depend` chờ kết quả và xác định trạng thái trigger job theo kết quả downstream nhưng không mirror mọi trạng thái một cách chính xác.

Nếu GitLab instance chưa hỗ trợ `strategy: mirror`, hãy dùng `depend` và kiểm tra hành vi với phiên bản đang vận hành. Không thêm `mirror` vào cấu hình nếu phiên bản GitLab không hỗ trợ keyword này.

## 6. So sánh ba cách xử lý trạng thái

| Cấu hình trigger | Parent có chờ downstream? | Downstream thất bại có làm trigger job thất bại? | Phản ánh trạng thái blocked? |
| --- | --- | --- | --- |
| Không có `strategy` | Không | Không, trigger job thường đã thành công sau khi tạo pipeline. | Không. |
| `strategy: depend` | Có | Có, theo kết quả downstream. | Không mirror trạng thái chính xác như `mirror`. |
| `strategy: mirror` | Có | Có | Có, phản ánh trạng thái downstream. |

Ví dụ minh họa luồng trạng thái:

```mermaid
flowchart TD
    A[Parent trigger job] --> B[Create downstream pipeline]
    B --> C{Có strategy?}
    C -->|Không| D[Trigger job thành công sau khi tạo]
    C -->|depend| E[Chờ downstream hoàn tất]
    C -->|mirror| F[Chờ và mirror trạng thái]
    E --> G{Downstream kết quả}
    F --> H{Downstream trạng thái}
    G -->|Success| I[Trigger job success]
    G -->|Failed| J[Trigger job failed]
    H -->|Success| K[Trigger job success]
    H -->|Failed| L[Trigger job failed]
    H -->|Blocked| M[Trigger job blocked]
```

Khi parent cần chặn release cho đến khi test downstream hoàn tất, không nên để trigger job ở chế độ mặc định.

## 7. Trạng thái manual job trong downstream pipeline

Downstream pipeline có thể chứa manual job để yêu cầu người có quyền phê duyệt trước khi tiếp tục. Với `strategy: mirror`, nếu downstream pipeline bị blocked bởi manual job bắt buộc, trigger job của parent cũng ở trạng thái blocked. Parent pipeline không được xem là hoàn tất cho đến khi manual job được xử lý.

Ví dụ child pipeline:

```yaml
stages:
  - test
  - deploy

integration_test:
  stage: test
  script:
    - ./ci/integration-test.sh

approve_release:
  stage: deploy
  script:
    - echo 'Approved release step'
  when: manual
  allow_failure: false
```

Trong ví dụ, `approve_release` là manual job bắt buộc. Parent trigger job dùng `strategy: mirror` sẽ phản ánh trạng thái blocked của child pipeline cho tới khi người có quyền chạy job phê duyệt.

Nếu manual job chỉ mang tính tùy chọn, hãy đặt `allow_failure: true` một cách rõ ràng. Một manual job tùy chọn không chặn kết quả thành công của downstream pipeline. Cần phân biệt:

- Manual job bắt buộc: pipeline chờ người dùng thao tác.
- Manual job tùy chọn: pipeline có thể hoàn tất mà không cần chạy job đó.
- Trigger job đặt `when: manual`: parent chờ người dùng kích hoạt trigger; downstream chưa được tạo trước khi trigger job chạy.

Hãy xác định rõ job nào là gate phê duyệt và job nào chỉ là thao tác tùy chọn để tránh parent pipeline bị blocked ngoài dự kiến.

## 8. Ảnh hưởng của allow_failure

`allow_failure` có thể làm thay đổi cách trạng thái lỗi ảnh hưởng đến pipeline chứa job đó. Nếu trigger job được đặt `allow_failure: true`, lỗi downstream được phản ánh thành lỗi ở trigger job nhưng được xem là allowed failure trong parent pipeline. Parent pipeline có thể tiếp tục và cuối cùng được xem là thành công.

Ví dụ:

```yaml
optional_security_pipeline:
  allow_failure: true
  trigger:
    include:
      - local: '/ci/security.yml'
    strategy: mirror
```

Cấu hình này phù hợp nếu security pipeline là bước cung cấp thông tin tùy chọn, không phải gate phát hành. Nếu kiểm tra downstream là bắt buộc, không đặt `allow_failure: true` ở trigger job hoặc ở các job kiểm tra quan trọng trong downstream.

Hãy xem xét `allow_failure` ở cả hai cấp:

- Trong child pipeline, một test job có `allow_failure: true` được xem là allowed failure; nó không nhất thiết làm child pipeline thất bại.
- Trong parent pipeline, trigger job có `allow_failure: true` có thể cho phép parent tiếp tục dù downstream thất bại.

Không dùng `allow_failure` để che giấu lỗi kiểm thử hoặc deploy mà nhóm yêu cầu phải thành công trước khi phát hành.

## 9. Liên kết trạng thái với multi-project pipeline

Multi-project pipeline cho phép một project kích hoạt pipeline trong project khác. Ví dụ project ứng dụng kích hoạt project triển khai sau khi build và kiểm thử thành công.

```yaml
stages:
  - build
  - test
  - deploy

build_app:
  stage: build
  script:
    - ./ci/build.sh

test_app:
  stage: test
  script:
    - ./ci/test.sh

deploy_project:
  stage: deploy
  trigger:
    project: platform/deployment
    branch: main
    strategy: mirror
```

Trigger job yêu cầu GitLab tạo pipeline ở project `platform/deployment`, nhánh `main`, rồi chờ và mirror trạng thái downstream. Nếu pipeline triển khai thất bại, trigger job thất bại và parent pipeline cũng thất bại theo mặc định.

Để cấu hình hoạt động:

- Project downstream phải tồn tại và có ref/branch được chỉ định.
- Người khởi tạo pipeline phải có quyền phù hợp để kích hoạt pipeline ở project đích.
- Project downstream phải có runner và cấu hình CI/CD cần thiết.
- Các biến cần thiết phải được truyền theo cách có kiểm soát.
- Nếu project downstream dùng protected branch hoặc protected environment, quyền của người khởi tạo phải đáp ứng chính sách tương ứng.

Multi-project pipeline chạy trong project khác, vì vậy không nên giả định workspace, artifacts hoặc file hệ thống của parent tự xuất hiện ở downstream. Hãy truyền dữ liệu qua artifacts, package/container registry hoặc cơ chế chia sẻ được thiết kế rõ ràng.

## 10. Truyền biến giữa các pipeline

Liên kết trạng thái và truyền biến là hai việc riêng biệt. `strategy: mirror` chỉ điều khiển cách chờ và phản ánh trạng thái; nó không tự động chuyển mọi biến môi trường của parent sang downstream.

Có thể khai báo biến ngay trong trigger job:

```yaml
run_child:
  variables:
    BUILD_VERSION: "$CI_COMMIT_SHORT_SHA"
    DEPLOY_ENV: staging
  trigger:
    include:
      - local: '/ci/deploy-child.yml'
    strategy: mirror
    forward:
      yaml_variables: true
      pipeline_variables: false
```

`trigger:forward` kiểm soát việc chuyển biến vào downstream:

- `yaml_variables` điều khiển việc forward các YAML variables được khai báo trong trigger job; mặc định là `true`.
- `pipeline_variables` điều khiển việc forward các pipeline variables được truyền khi khởi chạy parent pipeline; mặc định là `false`.

Các biến được forward trở thành pipeline variables ở downstream và có mức ưu tiên cao. Vì vậy, hãy dùng tên biến có ngữ cảnh, tránh ghi đè ngoài ý muốn biến cùng tên ở project con và chỉ forward những gì downstream thực sự cần.

Không forward secrets rộng rãi chỉ vì downstream cần một vài metadata. Với credentials, ưu tiên cấp secret riêng cho downstream qua secret manager hoặc CI/CD variables có scope và quyền phù hợp. Tránh ghi secrets vào log, artifact hoặc file cấu hình child pipeline.

## 11. Truyền artifacts và báo cáo giữa các pipeline

Child pipeline không tự động nhìn thấy file trong workspace của parent. Nếu child cần sản phẩm build, parent phải truyền artifact hoặc lưu sản phẩm trong registry dùng chung.

Một cách thường dùng là job child tải artifact từ parent bằng `needs:pipeline:job`:

```yaml
# Parent pipeline
build_app:
  stage: build
  script:
    - ./ci/build.sh
  artifacts:
    paths:
      - dist/app.tar.gz
    expire_in: 1 day

run_child_tests:
  stage: test
  needs:
    - build_app
  variables:
    PARENT_PIPELINE_ID: "$CI_PIPELINE_ID"
  trigger:
    include:
      - local: '/ci/child-tests.yml'
    strategy: mirror
    forward:
      yaml_variables: true
```

Trong child pipeline:

```yaml
test_built_app:
  stage: test
  needs:
    - pipeline: $PARENT_PIPELINE_ID
      job: build_app
  script:
    - tar -tzf dist/app.tar.gz
    - ./ci/test-package.sh dist/app.tar.gz
```

Để dùng `needs:pipeline:job`, cần truyền `PARENT_PIPELINE_ID` cho child pipeline và bảo đảm job producer trong parent đã hoàn tất thành công, artifact còn thời hạn lưu và đúng tên. Trigger job khai báo biến bằng `$CI_PIPELINE_ID` và forward YAML variables để child nhận đúng ID của parent pipeline.

Với multi-project pipeline, dùng package/container registry hoặc cơ chế artifact/API phù hợp giữa project. Không dựa vào đường dẫn file tương đối vì workspace của hai project độc lập.

GitLab có thể hiển thị một số báo cáo từ child pipeline trong giao diện merge request khi trigger job dùng `strategy: depend` hoặc `strategy: mirror` và report được khai báo đúng. Việc hiển thị báo cáo không có nghĩa toàn bộ file artifact của child tự động được tải vào workspace parent.

## 12. Dynamic child pipeline

Trong một số hệ thống, parent pipeline tạo cấu hình child pipeline dựa trên danh sách module thay đổi. Job đầu tiên sinh file YAML, upload file đó làm artifact; trigger job tiếp theo dùng artifact để tạo child pipeline.

```yaml
stages:
  - prepare
  - child

generate_child_config:
  stage: prepare
  script:
    - ./ci/generate-child-config.sh > generated-child.yml
    - test -s generated-child.yml
  artifacts:
    paths:
      - generated-child.yml

run_generated_child:
  stage: child
  trigger:
    include:
      - artifact: generated-child.yml
        job: generate_child_config
    strategy: mirror
```

GitLab tải artifact từ `generate_child_config`, đọc file YAML và tạo child pipeline. `strategy: mirror` khiến parent chờ kết quả của pipeline được sinh động. Nếu file YAML không hợp lệ hoặc job tạo cấu hình thất bại, downstream pipeline không được tạo và trigger job thất bại.

Với dynamic child pipeline, cần kiểm tra:

- File cấu hình được tạo đúng cú pháp YAML và không rỗng.
- Tên job và stage hợp lệ, mọi `needs` đều tồn tại.
- Nội dung cấu hình không đưa dữ liệu không tin cậy trực tiếp vào lệnh shell.
- Job trigger dùng đúng artifact path và tên producer.
- Child pipeline có rule phù hợp với nguồn `parent_pipeline`.

## 13. Rules bên trong child pipeline

Trong child pipeline, `CI_PIPELINE_SOURCE` có giá trị `parent_pipeline`, không phải `merge_request_event`. Điều này quan trọng khi child được tạo từ một parent MR pipeline.

Ví dụ child job chỉ chạy khi được kích hoạt từ parent pipeline:

```yaml
child_tests:
  rules:
    - if: '$CI_PIPELINE_SOURCE == "parent_pipeline"'
  script:
    - ./ci/test-component.sh
```

Nếu child được tạo từ MR pipeline, các biến `CI_MERGE_REQUEST_*` có thể được truyền vào child context. Khi cần kiểm tra ngữ cảnh MR bên trong child, hãy kiểm tra biến MR phù hợp, chẳng hạn:

```yaml
child_mr_checks:
  rules:
    - if: '$CI_MERGE_REQUEST_ID'
  script:
    - ./ci/check-mr-component.sh
```

Đừng dùng `CI_PIPELINE_SOURCE == "merge_request_event"` trong child để nhận diện nguồn MR gốc; giá trị pipeline source của child vẫn là `parent_pipeline`.

Với multi-project downstream pipeline, `CI_PIPELINE_SOURCE` là `pipeline`. Hãy phân biệt hai giá trị này khi dùng chung cấu hình cho child và multi-project pipeline.

## 14. Hủy pipeline và các tình huống trạng thái đặc biệt

Downstream pipeline có thể kết thúc bằng success, failed, canceled hoặc bị blocked bởi manual job. Khi dùng `strategy: mirror`, trigger job phản ánh trạng thái downstream và parent pipeline bị ảnh hưởng theo trạng thái đó.

Một số tình huống cần kiểm tra:

- **Child thất bại:** trigger job thất bại; parent pipeline thất bại nếu trigger job không được phép failure.
- **Child bị hủy:** trạng thái hủy được phản ánh; kiểm tra quy trình retry hoặc khởi chạy pipeline mới.
- **Child bị blocked:** parent trigger job cũng chờ nếu downstream có manual job bắt buộc.
- **Trigger job được hủy:** downstream có thể bị ảnh hưởng tùy cách hủy và cấu hình pipeline; cần kiểm tra trạng thái thực tế, không giả định job đã kết thúc đồng nghĩa mọi downstream đã dừng.
- **Parent bị auto-cancel:** hành vi hủy downstream phụ thuộc cơ chế auto-cancel, `interruptible` và cấu hình GitLab; kiểm tra cả parent và child sau khi hủy.

Không nên dùng `when: always` ở một job downstream chỉ để che lấp trạng thái thất bại của bước kiểm tra bắt buộc. Nếu cần cleanup sau lỗi, tạo job cleanup riêng và giữ nguyên trạng thái test/deploy để parent có thể phản ánh đúng kết quả.

## 15. Lỗi thường gặp và cách xử lý

| Hiện tượng | Nguyên nhân thường gặp | Cách xử lý |
| --- | --- | --- |
| Parent xanh trong khi child đang chạy | Trigger job dùng strategy mặc định. | Dùng `strategy: mirror` hoặc `depend` nếu parent phải chờ. |
| Parent xanh dù downstream thất bại | Trigger job không chờ hoặc được đặt `allow_failure: true`. | Bỏ strategy mặc định và kiểm tra `allow_failure` ở cả trigger/job downstream. |
| Parent bị blocked | Child có manual job bắt buộc hoặc trigger job là manual. | Xác định gate phê duyệt; đặt `allow_failure` rõ ràng cho manual job tùy chọn. |
| Child không được tạo | Sai đường dẫn include, project/ref không tồn tại, quyền không đủ hoặc dynamic YAML sai. | Kiểm tra trigger config, artifact producer và quyền downstream. |
| Child job không chạy | Dùng sai `CI_PIPELINE_SOURCE` trong `rules`. | Dùng `parent_pipeline` cho child hoặc `pipeline` cho multi-project. |
| Child không thấy biến parent | Chưa forward biến hoặc biến nằm ngoài phạm vi được chuyển. | Kiểm tra `trigger:forward` và khai báo biến rõ ràng trong trigger job. |
| Child không tải được artifact parent | Thiếu `needs:pipeline:job`, sai pipeline ID/job name hoặc artifact hết hạn. | Truyền đúng parent pipeline ID, xác minh producer và thời hạn artifact. |
| Downstream pipeline thất bại nhưng parent không đổi trạng thái | Trigger job đã thành công trước khi downstream kết thúc hoặc lỗi được allow. | Dùng `mirror`/`depend` và rà soát `allow_failure`. |
| Multi-project trigger bị từ chối | Người khởi tạo không có quyền tạo pipeline ở project đích. | Cấp quyền tối thiểu phù hợp và kiểm tra protected branch/ref. |

Khi điều tra, hãy xem trạng thái trigger job trước, sau đó mở downstream pipeline tương ứng. Kiểm tra strategy, `allow_failure`, manual jobs, biến được forward, quyền project đích và trạng thái cuối cùng của downstream. Không chỉ nhìn màu xanh của parent nếu trigger job đang dùng chế độ mặc định.

## 16. Ví dụ tổng hợp: parent chờ test và deploy child

Parent pipeline:

```yaml
stages:
  - build
  - verify
  - release

build_app:
  stage: build
  script:
    - ./ci/build.sh
  artifacts:
    paths:
      - dist/app.tar.gz
    expire_in: 7 days

run_child_tests:
  stage: verify
  variables:
    PARENT_PIPELINE_ID: "$CI_PIPELINE_ID"
  trigger:
    include:
      - local: '/ci/child-tests.yml'
    strategy: mirror
    forward:
      yaml_variables: true

release_downstream:
  stage: release
  trigger:
    project: platform/release
    branch: main
    strategy: mirror
```

Child pipeline `ci/child-tests.yml`:

```yaml
stages:
  - test

package_test:
  stage: test
  needs:
    - pipeline: $PARENT_PIPELINE_ID
      job: build_app
  script:
    - ./ci/test-package.sh dist/app.tar.gz
```

Luồng thực hiện:

1. Parent build sản phẩm và lưu artifact.
2. Parent kích hoạt child test pipeline và forward `PARENT_PIPELINE_ID`.
3. Child tải artifact từ job `build_app` trong parent và kiểm thử gói.
4. Parent chờ child nhờ `strategy: mirror`.
5. Nếu child test thất bại, parent trigger job thất bại và job release ở stage sau không chạy theo luồng mặc định.
6. Nếu child thành công, parent có thể tiếp tục tới bước release downstream.
7. Parent kích hoạt project release và tiếp tục chờ trạng thái của project đó.

Ví dụ giả định file `dist/app.tar.gz`, script kiểm thử và project `platform/release` đã tồn tại, người khởi tạo có quyền truy cập và runner đã được cấu hình. Trong pipeline thật, cần đồng bộ điều kiện `rules` giữa các job để tránh trigger job phụ thuộc vào producer không được tạo.

## 17. Nguyên tắc liên kết trạng thái giữa các pipeline

- Dùng trigger job để khởi chạy child hoặc multi-project downstream pipeline.
- Hiểu rằng không có `strategy` thì trigger job thường thành công ngay sau khi downstream được tạo, không chờ kết quả.
- Ưu tiên `strategy: mirror` trên GitLab 18.2 trở lên khi cần phản ánh chính xác trạng thái downstream.
- Dùng `strategy: depend` khi phiên bản chưa hỗ trợ `mirror`, đồng thời kiểm tra khác biệt trạng thái.
- Không đặt `allow_failure: true` cho trigger job nếu downstream là gate bắt buộc.
- Xác định manual job nào bắt buộc và job nào tùy chọn bằng `allow_failure` rõ ràng.
- Truyền biến qua `trigger:forward` có chọn lọc; không forward secrets không cần thiết.
- Dùng artifact, registry hoặc cơ chế chia sẻ rõ ràng để truyền sản phẩm; không giả định workspace parent tồn tại trong child.
- Dùng `parent_pipeline` trong child pipeline và `pipeline` trong multi-project downstream khi viết rules.
- Kiểm tra trạng thái downstream khi retry, cancel hoặc auto-cancel.
- Đồng bộ `rules`, `needs` và điều kiện tạo pipeline ở tất cả cấp.

Liên kết trạng thái giúp parent pipeline phản ánh đúng kết quả của công việc được giao cho pipeline downstream. Khi trigger job chờ đúng cách, manual gate được xác định rõ và lỗi không bị `allow_failure` che khuất, nhóm có thể chia pipeline thành nhiều phần mà vẫn giữ được một luồng kiểm soát thành công hoặc thất bại nhất quán.

## Tài liệu tham khảo

- [GitLab Docs: Downstream pipelines](https://docs.gitlab.com/ci/pipelines/downstream_pipelines/)
- [GitLab Docs: Trigger a downstream pipeline](https://docs.gitlab.com/ci/pipelines/downstream_pipelines/#trigger-a-downstream-pipeline-from-a-job-in-the-gitlab-ciyml-file)
- [GitLab Docs: Control how jobs run with rules](https://docs.gitlab.com/ci/jobs/job_rules/)
- [GitLab Docs: Predefined variables](https://docs.gitlab.com/ci/variables/predefined_variables/)
