# Trigger job và cách khởi tạo pipeline phía dưới

Bài học thuộc chương **Pipeline phân cấp** của mô-đun `DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI`. Mô-đun hướng dẫn thiết kế pipeline GitLab CI/CD bằng `.gitlab-ci.yml`, từ job, stage, rule và runner đến build, kiểm thử, đóng gói và triển khai. Người học cũng thực hành quản lý artifact, cache, secrets, merge request và môi trường phát hành để tự động hóa quy trình giao phần mềm an toàn.

Khi một repository chứa nhiều thành phần, một pipeline duy nhất có thể trở nên dài và khó bảo trì. GitLab cho phép một job khởi tạo pipeline phía dưới bằng keyword `trigger`. Với child pipeline, pipeline cha chọn một file cấu hình khác trong cùng project hoặc cấu hình được tạo trong lúc chạy, rồi yêu cầu GitLab tạo pipeline con để xử lý một phần công việc. Cách tổ chức này giúp chia pipeline theo thành phần, nhóm công việc hoặc điều kiện thay đổi mà vẫn giữ được quan hệ giữa pipeline cha và pipeline con.

## 1. Trigger job là gì?

Trigger job là một job dùng keyword `trigger` để yêu cầu GitLab tạo pipeline downstream. Với child pipeline, job trigger chọn cấu hình bằng `trigger:include`. Trigger job không chạy `script` như job thông thường; GitLab xử lý cấu hình trigger và tạo pipeline con.

Pipeline cha được gọi là *parent pipeline*. Pipeline được tạo từ trigger job trong cùng project được gọi là *child pipeline*. GitLab hiển thị quan hệ này trong pipeline graph để người dùng có thể mở pipeline con từ job trigger.

Một trigger job tối giản:

```yaml
stages:
  - test
  - child

run_service_tests:
  stage: child
  trigger:
    include:
      - local: 'services/payment/.gitlab-ci.yml'
```

Khi job `run_service_tests` được thực thi, GitLab đọc file `services/payment/.gitlab-ci.yml` và tạo child pipeline theo cấu hình đó. File được chọn phải tồn tại trong repository và ref mà pipeline cha đang sử dụng. Trigger job không cần `script` hoặc Runner để chạy lệnh; GitLab điều phối việc tạo pipeline.

## 2. Child pipeline và multi-project pipeline

GitLab có hai kiểu downstream pipeline thường gặp. Cả hai đều được khởi tạo bằng trigger job, nhưng cách xác định cấu hình và phạm vi project khác nhau:

| Khía cạnh | Child pipeline | Multi-project pipeline |
| --- | --- | --- |
| Cách trigger | `trigger:include` | `trigger:project` |
| Project thực thi | Cùng project với pipeline cha | Một project khác |
| Ref và commit | Dùng ref và commit SHA của pipeline cha | Dùng ref được chỉ định cho project downstream |
| Nguồn pipeline (`CI_PIPELINE_SOURCE`) | `parent_pipeline` | `pipeline` |
| Mục tiêu thường gặp | Chia pipeline monorepo theo service, module hoặc nhóm công việc | Điều phối build/deploy giữa nhiều project hoặc repository |

Ví dụ multi-project trigger:

```yaml
deploy_platform:
  stage: deploy
  trigger:
    project: platform/deployment
    branch: main
```

Ví dụ này tạo pipeline ở project `platform/deployment` trên nhánh `main`. Nó không phải child pipeline; đó là multi-project downstream pipeline. Người dùng hoặc token khởi tạo pipeline cần có quyền phù hợp trong project đích.

Trong bài này, trọng tâm là child pipeline được tạo từ file cấu hình được chỉ định trong `trigger:include`.

## 3. Khởi tạo child pipeline từ file cấu hình tĩnh

Cách đơn giản nhất là lưu cấu hình child pipeline trong repository. Parent pipeline có thể gọi file đó bằng `include:local`:

```yaml
# .gitlab-ci.yml của pipeline cha
stages:
  - build
  - child

build_payment:
  stage: build
  script:
    - ./services/payment/build.sh

payment_child:
  stage: child
  trigger:
    include:
      - local: 'services/payment/child-pipeline.yml'
    strategy: depend
```

File `services/payment/child-pipeline.yml` chứa các job của pipeline con:

```yaml
# services/payment/child-pipeline.yml
stages:
  - test
  - package

payment_tests:
  stage: test
  script:
    - cd services/payment
    - ./test.sh

payment_package:
  stage: package
  script:
    - cd services/payment
    - ./package.sh
```

`include:local` giúp cấu hình child pipeline được version cùng source code. Khi parent chạy trên một nhánh hoặc tag, file local được lấy từ ref tương ứng. Vì vậy, thay đổi mã nguồn và thay đổi pipeline con có thể được review trong cùng merge request.

Child pipeline có thể khai báo `stages`, `workflow:rules`, `variables`, `default`, `include` và các job như một cấu hình pipeline độc lập. Các job trong child pipeline có vòng đời Runner riêng; chúng không dùng chung workspace đang tồn tại của trigger job.

## 4. Chọn cấu hình child pipeline từ project hoặc template

Ngoài file local, `trigger:include` có thể lấy cấu hình từ project khác hoặc template GitLab được hỗ trợ.

Ví dụ lấy file cấu hình từ một project chứa CI template:

```yaml
run_shared_child:
  stage: child
  trigger:
    include:
      - project: platform/ci-templates
        ref: v2.4.0
        file: '/child-pipelines/java-library.yml'
    strategy: depend
```

Các trường có ý nghĩa:

- `project`: đường dẫn project chứa file cấu hình.
- `ref`: branch, tag hoặc commit mà GitLab dùng để lấy file. Nên pin vào tag phát hành hoặc commit SHA đã được review để tránh thay đổi template bất ngờ.
- `file`: đường dẫn file cấu hình trong project được chỉ định.

Child pipeline vẫn được tạo trong project của pipeline cha; project được nêu trong `include:project` chỉ là nơi lưu file cấu hình. Cần bảo đảm project chứa template có thể truy cập được và file tồn tại tại ref đã chọn.

Nếu dùng `include:template`, hãy chọn một template GitLab phù hợp với mục tiêu pipeline con và xác minh template đó được hỗ trợ trong phiên bản GitLab đang sử dụng.

## 5. Chờ pipeline con hoàn tất bằng `strategy`

Mặc định, trigger job có thể hoàn tất sau khi GitLab tạo downstream pipeline. Khi cần pipeline cha phản ánh kết quả thực thi của pipeline con, hãy cấu hình strategy.

```yaml
run_tests_child:
  stage: child
  trigger:
    include:
      - local: 'ci/child-tests.yml'
    strategy: depend
```

Với `strategy: depend`, trigger job chờ downstream pipeline kết thúc và nhận trạng thái phụ thuộc vào kết quả downstream. Nếu child pipeline thất bại, trigger job có thể thất bại và khiến pipeline cha thất bại theo luồng stage thông thường.

Ở các phiên bản GitLab mới hỗ trợ `strategy: mirror` (được giới thiệu từ GitLab 18.2), `mirror` là lựa chọn được khuyến nghị khi muốn trạng thái trigger job phản chiếu chính xác trạng thái downstream pipeline. Nếu project cần tương thích với phiên bản GitLab cũ hơn, kiểm tra hỗ trợ trước khi dùng; `depend` vẫn thường được dùng trong các cấu hình tương thích.

Chọn strategy theo mục tiêu:

- Không cần chờ kết quả downstream: có thể dùng hành vi mặc định.
- Cần pipeline cha chờ pipeline con và tổng hợp trạng thái: dùng `depend` hoặc `mirror` theo phiên bản GitLab.
- Cần pipeline cha chỉ xanh khi các công việc con đạt điều kiện: không để trigger job hoàn tất quá sớm bằng hành vi mặc định.

## 6. Truyền biến từ pipeline cha sang pipeline con

Trigger job có thể khai báo `variables` để gửi giá trị cho child pipeline. Ví dụ:

```yaml
run_component_pipeline:
  stage: child
  variables:
    COMPONENT_NAME: payment
    DEPLOY_ENVIRONMENT: staging
  trigger:
    include:
      - local: 'ci/component-pipeline.yml'
    strategy: depend
```

Các job trong child pipeline có thể dùng `COMPONENT_NAME` và `DEPLOY_ENVIRONMENT` như biến môi trường:

```yaml
component_tests:
  script:
    - echo "Kiểm thử ${COMPONENT_NAME}"
    - ./scripts/test-component.sh "$COMPONENT_NAME"
```

GitLab cũng cung cấp `trigger:forward` để kiểm soát việc chuyển biến:

```yaml
run_component_pipeline:
  stage: child
  variables:
    COMPONENT_NAME: payment
  trigger:
    include:
      - local: 'ci/component-pipeline.yml'
    strategy: depend
    forward:
      yaml_variables: true
      pipeline_variables: false
```

Hai tùy chọn thường dùng:

- `yaml_variables`: chuyển các biến được khai báo trong cấu hình YAML của pipeline cha; mặc định là `true`.
- `pipeline_variables`: chuyển các biến được truyền khi khởi tạo pipeline cha, ví dụ qua giao diện hoặc API; mặc định là `false`.

Biến được forward sẽ trở thành pipeline variable ở downstream và có độ ưu tiên cao. Nếu child pipeline tự khai báo biến trùng tên, giá trị được forward có thể ghi đè giá trị trong cấu hình child. Vì vậy, hãy đặt tên biến rõ ràng, chỉ truyền dữ liệu cần thiết và tránh gửi secret không cần thiết.

Không nên dùng biến pipeline để truyền password, private key hoặc token chỉ vì trigger job có thể forward chúng. Với secret, dùng CI/CD variables được bảo vệ hoặc secret manager, giới hạn quyền và ref được phép nhận secret.

## 7. Điều kiện tạo child pipeline bằng `rules`

Trigger job là job trong pipeline cha, vì vậy có thể dùng `rules` để quyết định khi nào cần tạo pipeline con. Ví dụ monorepo chỉ chạy child pipeline của payment khi file thuộc service đó thay đổi:

```yaml
payment_child:
  stage: child
  rules:
    - changes:
        - services/payment/**
        - libs/payment-contract/**
  trigger:
    include:
      - local: 'services/payment/child-pipeline.yml'
    strategy: depend
```

Nếu thay đổi chỉ nằm ở service khác, trigger job `payment_child` có thể không được thêm vào pipeline. Điều này giảm số pipeline con và Runner job không cần thiết.

Có thể dùng điều kiện theo nhánh hoặc nguồn pipeline:

```yaml
release_child:
  stage: child
  rules:
    - if: '$CI_COMMIT_TAG && $CI_COMMIT_REF_PROTECTED == "true"'
  trigger:
    include:
      - local: 'ci/release-child.yml'
    strategy: depend
```

Trong ví dụ, child pipeline phát hành chỉ được tạo từ protected tag. Hãy kiểm tra rules của trigger job và `workflow:rules` trong child config để tránh trường hợp trigger job được tạo nhưng child pipeline bị loại bởi workflow.

## 8. `CI_PIPELINE_SOURCE` trong child pipeline

Một điểm quan trọng khi viết `rules` trong child pipeline là giá trị `CI_PIPELINE_SOURCE` khác với pipeline cha:

| Loại pipeline | Giá trị `CI_PIPELINE_SOURCE` |
| --- | --- |
| Pipeline cha do push | `push` |
| Pipeline cha do merge request | `merge_request_event` |
| Child pipeline | `parent_pipeline` |
| Multi-project downstream pipeline | `pipeline` |

Vì vậy, child pipeline không có `CI_PIPELINE_SOURCE=merge_request_event`, kể cả khi pipeline cha được tạo từ merge request. Nếu child job cần biết pipeline cha bắt nguồn từ merge request, có thể kiểm tra biến merge request được chuyển vào child, ví dụ `CI_MERGE_REQUEST_ID`:

```yaml
mr_component_checks:
  rules:
    - if: '$CI_MERGE_REQUEST_ID'
  script:
    - ./scripts/check-merge-request.sh
```

Nếu muốn chỉ nhận diện child pipeline nói chung, dùng:

```yaml
rules:
  - if: '$CI_PIPELINE_SOURCE == "parent_pipeline"'
```

Đừng sao chép nguyên điều kiện `CI_PIPELINE_SOURCE == "merge_request_event"` từ parent vào child rồi kỳ vọng nó khớp. Hãy chọn biến phù hợp với ngữ cảnh mà job cần kiểm tra.

## 9. Tạo child pipeline động từ file cấu hình sinh ra trong job

Với monorepo lớn hoặc hệ thống có nhiều thành phần, danh sách job con có thể phụ thuộc vào kết quả phân tích source code. GitLab hỗ trợ dynamic child pipeline: một job tạo file YAML cấu hình, lưu file đó thành artifact, sau đó trigger job dùng artifact làm cấu hình child pipeline.

Ví dụ:

```yaml
stages:
  - prepare
  - child

generate_child_config:
  stage: prepare
  script:
    - ./scripts/detect-components.sh > generated-child.yml
    - ./scripts/validate-generated-config.sh generated-child.yml
  artifacts:
    paths:
      - generated-child.yml
    expire_in: 1 day

run_generated_child:
  stage: child
  trigger:
    include:
      - artifact: generated-child.yml
        job: generate_child_config
    strategy: depend
```

Luồng thực hiện:

1. `generate_child_config` phân tích repository và sinh file `generated-child.yml`.
2. Job xác minh file được sinh có cú pháp và nội dung hợp lệ, sau đó upload thành artifact.
3. `run_generated_child` yêu cầu GitLab lấy artifact do job `generate_child_config` tạo.
4. GitLab đọc file YAML trong artifact và tạo child pipeline từ cấu hình đó.

Tên job trong thuộc tính `job` phải khớp với job tạo artifact. Đường dẫn trong `artifact` là đường dẫn file được lưu trong artifact; GitLab server sử dụng đường dẫn này khi nạp cấu hình. Không cần tải file về workspace của trigger job.

Dynamic child pipeline hữu ích khi muốn tạo job theo danh sách service thay đổi, module được chọn hoặc môi trường cần kiểm tra. Tuy nhiên, file YAML được sinh ra có thể quyết định lệnh nào sẽ chạy. Không đưa nội dung tùy ý từ issue, merge request hoặc input không tin cậy trực tiếp vào YAML. Hãy kiểm tra/escape dữ liệu, chỉ cho phép tên thành phần trong danh sách đã định nghĩa, review script và xác minh cấu hình trước khi upload artifact.

## 10. Truyền artifact từ parent sang child

Child pipeline có commit và ref liên quan đến pipeline cha nhưng có workspace riêng. File được tạo trong job của parent không tự xuất hiện trong workspace của child. Nếu child cần artifact từ parent, phải khai báo cách tải artifact một cách rõ ràng.

Với job trong child pipeline, GitLab hỗ trợ `needs:pipeline:job` để tải artifact từ job thành công trong pipeline cùng hierarchy. Parent có thể truyền ID pipeline cho child:

```yaml
build_parent:
  stage: build
  script:
    - ./scripts/build-shared.sh
  artifacts:
    paths:
      - shared-output/

run_child:
  stage: child
  variables:
    PARENT_PIPELINE_ID: $CI_PIPELINE_ID
  trigger:
    include:
      - local: 'ci/consume-parent-artifact.yml'
    strategy: depend
```

Trong child config:

```yaml
consume_shared_output:
  stage: test
  needs:
    - pipeline: $PARENT_PIPELINE_ID
      job: build_parent
  script:
    - ./scripts/test-shared-output.sh shared-output/
```

Job `build_parent` phải hoàn tất thành công và có artifact. Child nhận ID parent qua biến và yêu cầu artifact từ đúng job. Cần bảo đảm ID được truyền đúng, tên job khớp và job nguồn đã lưu artifact.

Nếu không cần dùng artifact từ parent, child pipeline có thể checkout cùng commit và tự build phần việc của mình. Hãy cân nhắc chi phí build lại so với việc truyền artifact; không dùng cache như cơ chế đảm bảo chuyển đúng binary giữa hai pipeline.

## 11. Tổ chức monorepo bằng nhiều child pipeline

Một monorepo có thể chứa nhiều service hoặc thư viện. Parent pipeline phân tích thay đổi rồi tạo trigger job tương ứng:

```yaml
stages:
  - validate
  - components

validate_repository:
  stage: validate
  script:
    - ./scripts/validate-repository.sh

payment_pipeline:
  stage: components
  rules:
    - changes:
        - services/payment/**
        - libs/payment-contract/**
  trigger:
    include:
      - local: 'services/payment/child-pipeline.yml'
    strategy: depend

catalog_pipeline:
  stage: components
  rules:
    - changes:
        - services/catalog/**
        - libs/catalog-contract/**
  trigger:
    include:
      - local: 'services/catalog/child-pipeline.yml'
    strategy: depend
```

Nếu chỉ payment thay đổi, GitLab tạo child pipeline payment; nếu catalog thay đổi, child pipeline catalog được tạo. Nếu cả hai cùng thay đổi, cả hai trigger job có thể được đưa vào stage `components` và chạy song song tùy tài nguyên Runner.

Cách chia này cho phép mỗi service duy trì stage, test và artifact riêng. Parent pipeline vẫn cung cấp một điểm tổng hợp để xem trạng thái toàn bộ thay đổi. Đặt cấu hình dùng chung vào template hoặc file include có phiên bản để tránh sao chép quá nhiều YAML giữa các child pipeline.

## 12. Các lỗi thường gặp khi trigger child pipeline

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| Trigger job báo không tìm thấy child config | Sai đường dẫn local, file không nằm trên ref hiện tại hoặc sai tên artifact/job | Kiểm tra đường dẫn, branch/tag và tên job tạo artifact |
| Trigger job thành công nhưng parent không chờ test con | Không cấu hình strategy chờ downstream | Dùng `depend` hoặc `mirror` theo phiên bản GitLab |
| Child pipeline không được tạo | Trigger job bị loại bởi `rules` hoặc pipeline cha không tạo job | Kiểm tra `rules`, `workflow:rules` và pipeline graph |
| Child pipeline bị loại bởi workflow | `workflow:rules` trong child không cho phép nguồn `parent_pipeline` | Bổ sung điều kiện phù hợp cho child pipeline |
| Rule merge request trong child không khớp | Child có `CI_PIPELINE_SOURCE=parent_pipeline` | Dùng biến MR như `CI_MERGE_REQUEST_ID` khi cần nhận diện ngữ cảnh MR |
| Child không thấy file do parent tạo | Workspace giữa hai pipeline không được chia sẻ tự động | Lưu artifact ở parent và dùng `needs:pipeline:job` trong child |
| Biến child có giá trị bất ngờ | Forwarded variable có độ ưu tiên cao và ghi đè biến cùng tên | Kiểm tra `trigger:forward`, tên biến và giá trị tại parent/child |
| Dynamic child YAML không hợp lệ | Script sinh cấu hình sai cú pháp hoặc dùng dữ liệu chưa kiểm tra | Validate YAML trước upload và giới hạn dữ liệu đầu vào |

## 13. Nguyên tắc thiết kế trigger job an toàn và dễ bảo trì

- Chia child pipeline theo ranh giới thành phần hoặc nhóm công việc rõ ràng; tránh tạo child pipeline cho từng lệnh nhỏ.
- Đặt tên trigger job thể hiện thành phần hoặc mục đích, ví dụ `payment_pipeline` hoặc `security_scan_child`.
- Dùng file cấu hình local khi pipeline con thay đổi cùng source code; dùng project/template khi cần tái sử dụng có quản lý phiên bản.
- Pin ref của template bên ngoài vào tag hoặc commit đã review.
- Chọn strategy để parent phản ánh trạng thái downstream theo yêu cầu.
- Truyền ít biến nhất có thể và tránh forward secret không cần thiết.
- Kiểm tra `CI_PIPELINE_SOURCE` đúng ngữ cảnh parent, child hoặc multi-project.
- Chuyển artifact một cách tường minh; không giả định workspace được chia sẻ.
- Validate dynamic child YAML và không đưa dữ liệu không tin cậy thành lệnh pipeline.
- Theo dõi số lượng child pipeline và concurrency để không làm cạn Runner khi nhiều thành phần thay đổi cùng lúc.

## 14. Tình huống tự kiểm tra

**Tình huống 1:** Một job cần khởi tạo pipeline con trong cùng project từ file `ci/test-child.yml`. Nên dùng keyword nào?

**Trả lời:** Dùng `trigger:include` với `local: 'ci/test-child.yml'`. GitLab đọc cấu hình đó và tạo child pipeline.

**Tình huống 2:** Parent pipeline được tạo bởi merge request, nhưng job trong child kiểm tra `CI_PIPELINE_SOURCE == "merge_request_event"` và không chạy. Vì sao?

**Trả lời:** Trong child pipeline, `CI_PIPELINE_SOURCE` là `parent_pipeline`. Nếu cần nhận diện ngữ cảnh merge request, dùng biến như `CI_MERGE_REQUEST_ID` được chuyển vào child.

**Tình huống 3:** Trigger job thành công ngay sau khi child pipeline được tạo, dù test trong child vẫn đang chạy. Cần thay đổi gì nếu parent phải chờ kết quả?

**Trả lời:** Cấu hình `strategy: depend` hoặc `strategy: mirror` trên phiên bản GitLab hỗ trợ để trigger job chờ và phản ánh trạng thái downstream.

**Tình huống 4:** Job parent tạo `shared-output/result.zip`, nhưng child không tìm thấy file. Cần làm gì?

**Trả lời:** Lưu file thành artifact của job parent, truyền `PARENT_PIPELINE_ID` cho child và dùng `needs:pipeline:job` với đúng tên job nguồn để tải artifact.

**Tình huống 5:** Parent pipeline chỉ muốn tạo child pipeline payment khi thư mục `services/payment/` thay đổi. Cấu hình nào phù hợp?

**Trả lời:** Dùng `rules:changes` trên trigger job với pattern `services/payment/**`. Khi không có thay đổi khớp pattern, trigger job không được đưa vào pipeline.

## Kết luận

Trigger job dùng `trigger:include` để khởi tạo child pipeline từ file cấu hình tĩnh hoặc cấu hình động được tạo thành artifact. Có thể lấy cấu hình từ repository hiện tại hoặc project/template dùng chung, chọn strategy để parent chờ kết quả, truyền biến có kiểm soát và dùng rules để chỉ tạo pipeline con khi cần. Child pipeline có `CI_PIPELINE_SOURCE=parent_pipeline`, workspace riêng và cần truyền artifact tường minh. Nắm rõ các quy tắc này giúp chia pipeline lớn thành các phần độc lập, dễ quản lý và vẫn tổng hợp được kết quả trong pipeline cha.
