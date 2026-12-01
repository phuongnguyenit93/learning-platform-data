# Truyền đầu vào, biến và tham chiếu mã nguồn qua ranh giới pipeline

Pipeline phân cấp giúp chia một quy trình CI/CD lớn thành các phần có thể quản lý độc lập. Pipeline cha có thể gọi child pipeline trong cùng project, hoặc kích hoạt pipeline ở một project khác. Khi tách pipeline, nhóm cần quyết định rõ dữ liệu nào được truyền sang, dữ liệu nào chỉ dùng trong lúc chạy job và mã nguồn nào sẽ được build ở pipeline nhận.

GitLab cung cấp nhiều cơ chế cho các nhu cầu này: **CI/CD inputs** để khai báo tham số có kiểu và được kiểm tra; **CI/CD variables** để truyền giá trị vào môi trường job; **secrets** để lấy thông tin xác thực từ nguồn được quản lý; và **artifacts** để chuyển file đầu ra giữa các job/pipeline. Các cơ chế này có mục đích khác nhau. Chọn đúng cơ chế giúp pipeline có giao diện rõ ràng, dễ tái sử dụng và tránh nhầm lẫn giữa commit của pipeline cha với commit của pipeline con.

## 1. Phân biệt child pipeline và multi-project pipeline

Hai loại downstream pipeline có ranh giới mã nguồn khác nhau:

| Đặc điểm | Parent-child pipeline | Multi-project pipeline |
| --- | --- | --- |
| Project | Cùng project với pipeline cha | Project khác |
| Ref và commit | Child pipeline chạy trên cùng ref và commit SHA của parent pipeline | Pipeline downstream dùng ref được chỉ định trong project đích |
| Cấu hình | Thường dùng `trigger:include` để nạp cấu hình child | Dùng `trigger:project` để gọi project khác |
| Biến pipeline | Có thể truyền biến và input từ trigger job | Có thể truyền biến và input nếu project đích hỗ trợ |
| Mục tiêu thường gặp | Chia frontend/backend, test/deploy hoặc thành phần của một repository | Điều phối nhiều repository, nhóm hoặc dịch vụ độc lập |

Với parent-child pipeline, GitLab giữ nguyên mã nguồn của pipeline cha. Child pipeline dùng cùng commit SHA và ref, nên có thể build các thư mục khác nhau của cùng repository mà không cần checkout lại một commit khác.

Với multi-project pipeline, GitLab tạo pipeline trong project được gọi. `CI_COMMIT_SHA` và `CI_COMMIT_REF_NAME` của pipeline downstream mô tả mã nguồn của project downstream, không phải commit của project cha. Nếu project đích cần biết commit upstream đã kích hoạt nó, phải truyền tham chiếu đó bằng biến riêng.

## 2. Chọn giữa inputs, variables, secrets và artifacts

| Cơ chế | Dùng để làm gì? | Ví dụ |
| --- | --- | --- |
| CI/CD inputs | Tham số đầu vào có tên, kiểu, mô tả và ràng buộc giá trị | `target_environment=staging`, `run_integration=true` |
| CI/CD variables | Giá trị môi trường job hoặc thông tin ngữ cảnh được truyền qua trigger | `UPSTREAM_COMMIT_SHA`, `UPSTREAM_PROJECT_PATH` |
| Secrets | Thông tin xác thực cần được cấp qua cơ chế bảo mật | Database password, deploy credential, signing key |
| Artifacts | File đầu ra cần chuyển từ job/pipeline này sang job/pipeline khác | JAR, ZIP, report, manifest, checksum |

Inputs phù hợp khi cấu hình pipeline cần một hợp đồng rõ ràng. GitLab kiểm tra giá trị theo khai báo trong `spec:inputs` trước khi tạo pipeline. Variables phù hợp với dữ liệu ngữ cảnh, thông tin runtime và các giá trị được script đọc qua môi trường. Artifacts phù hợp với dữ liệu dạng file.

Không truyền password, access token, private key hoặc credential qua input. Giá trị input là tham số cấu hình pipeline và không phải kho bí mật. Với secrets, hãy dùng GitLab CI/CD variables có scope phù hợp hoặc tích hợp external secrets/OIDC để pipeline nhận quyền ngắn hạn.

## 3. Khai báo inputs trong cấu hình child pipeline

Một file pipeline có thể khai báo `spec:inputs` ở đầu file. Dấu phân cách `---` kết thúc phần header và bắt đầu phần cấu hình pipeline.

~~~yaml
spec:
  inputs:
    target_environment:
      description: Environment nhận bản triển khai
      type: string
      options:
        - staging
        - production
    run_integration:
      description: Có chạy integration test hay không
      type: boolean
      default: false
---
stages:
  - test
  - deploy

variables:
  RUN_INTEGRATION: "$[[ inputs.run_integration ]]"

integration-tests:
  stage: test
  rules:
    - if: '$RUN_INTEGRATION == "true"'
  script:
    - ./scripts/test-integration.sh

deploy:
  stage: deploy
  environment:
    name: $[[ inputs.target_environment ]]
  script:
    - ./scripts/deploy.sh "$[[ inputs.target_environment ]]"
~~~

Trong ví dụ:

- `target_environment` là input kiểu string và chỉ nhận `staging` hoặc `production`.
- `run_integration` là input kiểu boolean, mặc định `false`.
- `$[[ inputs.target_environment ]]` được thay bằng giá trị input khi GitLab xử lý cấu hình pipeline.
- `RUN_INTEGRATION` là CI/CD variable được tạo từ input boolean để job có thể dùng trong `rules`.

Input có thể có `default`, `options`, `regex`, `type` và `description` tùy yêu cầu. Nếu không khai báo default cho một input bắt buộc, bên gọi phải cung cấp giá trị. Giá trị cần đúng kiểu và đáp ứng ràng buộc trước khi pipeline được tạo.

Inputs được nội suy vào cấu hình tại thời điểm tạo pipeline. Chúng không tự động trở thành environment variable của mọi job. Nếu script cần đọc giá trị, hãy ánh xạ input sang `variables` như ví dụ hoặc dùng trực tiếp biểu thức input trong trường cấu hình hỗ trợ nội suy.

## 4. Truyền inputs từ parent pipeline sang child pipeline

Parent pipeline truyền input bằng `trigger:include:inputs`. Tên input phải trùng với tên khai báo trong `spec:inputs` của child pipeline.

~~~yaml
stages:
  - build
  - downstream

build-app:
  stage: build
  script:
    - ./gradlew --no-daemon build

run-child-pipeline:
  stage: downstream
  trigger:
    include:
      - local: .gitlab/ci/child-pipeline.yml
        inputs:
          target_environment: staging
          run_integration: true
    strategy: mirror
~~~

Đường dẫn `local` được tính từ repository của parent pipeline. Trong ví dụ, child pipeline nhận hai input đã khai báo và dùng chúng để quyết định môi trường cùng nhóm test.

Với pipeline downstream ở project khác, dùng `trigger:inputs` nếu cấu hình của project đích khai báo `spec:inputs`:

~~~yaml
run-acceptance-project:
  stage: downstream
  trigger:
    project: platform/acceptance-tests
    branch: main
    inputs:
      target_environment: staging
      test_suite: smoke
    strategy: mirror
~~~

Inputs của multi-project pipeline phải khớp tên và kiểu với cấu hình nhận ở project đích. Hãy kiểm tra phiên bản GitLab đang dùng có hỗ trợ cú pháp inputs cho loại downstream pipeline tương ứng hay không. Với GitLab cũ chưa hỗ trợ, có thể dùng variables làm giao diện tương thích, nhưng cần tự kiểm tra giá trị ở pipeline nhận.

## 5. Truyền variables bằng trigger job

Có thể đặt `variables` trong trigger job để chuyển ngữ cảnh của pipeline cha sang pipeline con. Các giá trị này xuất hiện như CI/CD variables trong pipeline nhận.

~~~yaml
trigger-child:
  stage: downstream
  variables:
    UPSTREAM_PROJECT_PATH: $CI_PROJECT_PATH
    UPSTREAM_COMMIT_SHA: $CI_COMMIT_SHA
    UPSTREAM_REF_NAME: $CI_COMMIT_REF_NAME
    UPSTREAM_PIPELINE_ID: $CI_PIPELINE_ID
    UPSTREAM_PIPELINE_URL: $CI_PIPELINE_URL
  trigger:
    include:
      - local: .gitlab/ci/child-pipeline.yml
    forward:
      yaml_variables: true
      pipeline_variables: false
    strategy: mirror
~~~

Những biến `UPSTREAM_*` là dữ liệu ngữ cảnh của parent. Đặt tên riêng giúp phân biệt với predefined variables của pipeline nhận. Ví dụ, child pipeline có thể dùng `$UPSTREAM_COMMIT_SHA` để ghi nhận commit nguồn trong report, trong khi `$CI_COMMIT_SHA` vẫn mô tả commit mà child pipeline đang chạy.

`trigger:forward` điều khiển nhóm variables được chuyển tiếp:

| Thuộc tính | Mặc định | Ý nghĩa |
| --- | --- | --- |
| `yaml_variables` | `true` | Chuyển tiếp variables được định nghĩa trong YAML, gồm biến toàn cục và biến của trigger job theo phạm vi kế thừa |
| `pipeline_variables` | `false` | Chuyển tiếp pipeline variables được cung cấp khi tạo/chạy pipeline, chẳng hạn qua API hoặc thao tác Run pipeline |

Các biến được forward trở thành pipeline variables trong downstream và có độ ưu tiên cao. Nếu downstream cũng định nghĩa cùng key, giá trị được forward có thể ghi đè giá trị ở cấu hình downstream. Tránh dùng chung tên biến cho hai ý nghĩa khác nhau.

Variables được forward không tự động tiếp tục truyền qua mọi tầng. Nếu child pipeline lại trigger một pipeline khác, cần cấu hình forward ở trigger job tiếp theo.

## 6. Giới hạn variables kế thừa bằng inherit:variables

Mặc định, trigger job có thể kế thừa các YAML variables toàn cục của parent pipeline. Khi project có nhiều biến chung, chỉ truyền những biến downstream thực sự cần.

Tắt kế thừa variables toàn cục:

~~~yaml
trigger-child:
  stage: downstream
  inherit:
    variables: false
  variables:
    UPSTREAM_PROJECT_PATH: $CI_PROJECT_PATH
    UPSTREAM_COMMIT_SHA: $CI_COMMIT_SHA
  trigger:
    include:
      - local: .gitlab/ci/child-pipeline.yml
    forward:
      yaml_variables: true
    strategy: mirror
~~~

Hoặc chỉ cho phép kế thừa một danh sách biến toàn cục:

~~~yaml
variables:
  GLOBAL_LOG_LEVEL: info
  INTERNAL_PROXY_CONFIG: proxy-a
  BUILD_REGION: ap-southeast-1

trigger-child:
  inherit:
    variables:
      - GLOBAL_LOG_LEVEL
      - BUILD_REGION
  variables:
    UPSTREAM_COMMIT_SHA: $CI_COMMIT_SHA
  trigger:
    include:
      - local: .gitlab/ci/child-pipeline.yml
~~~

`inherit:variables` giới hạn các YAML variables được kế thừa từ cấp toàn cục. Biến khai báo trực tiếp trong trigger job vẫn có thể được forward theo cấu hình `trigger:forward`. Hãy xem lại danh sách biến của trigger job để bảo đảm không vô tình đưa thông tin không cần thiết sang downstream.

## 7. Phân biệt inputs với variables khi thiết kế giao diện pipeline

Dùng inputs khi giá trị là một phần của giao diện pipeline và cần kiểm tra ngay lúc tạo pipeline. Ví dụ: môi trường triển khai, nhóm test, phiên bản runtime hoặc chế độ build.

Dùng variables khi cần:

- Chuyển commit SHA, project path, pipeline ID hoặc URL của parent.
- Cung cấp cấu hình runtime cho script.
- Cho phép hệ thống gọi pipeline truyền dữ liệu động.
- Tích hợp với công cụ hoặc script đã đọc environment variables.

Không dùng input để truyền giá trị cần giữ bí mật. Không coi việc bật `masked` ở parent là bảo đảm giá trị sẽ được che giống hệt trong downstream; cấu hình masking không phải một ranh giới bảo mật được kế thừa giữa các project. Với secret, hãy để pipeline nhận tự lấy từ nguồn được quản lý bằng danh tính phù hợp.

Nếu một giá trị được truyền qua variable nhưng chỉ chấp nhận một tập giá trị cố định, hãy kiểm tra nó ở pipeline nhận bằng `rules`, `workflow:rules` hoặc script validation. Inputs có `options`/`regex` thường là lựa chọn rõ ràng hơn nếu phiên bản GitLab hỗ trợ.

## 8. Truyền tham chiếu mã nguồn qua pipeline

### Parent-child: cùng commit nguồn

Child pipeline trong cùng project chạy trên cùng ref và commit SHA với parent pipeline. Vì vậy:

- `$CI_COMMIT_SHA` trong child mô tả cùng commit như parent.
- `$CI_COMMIT_REF_NAME` mô tả cùng branch hoặc tag.
- Child có thể build thư mục khác trong cùng repository mà không cần clone một project khác.

Nếu cần ghi rõ nguồn kích hoạt trong log, report hoặc artifact metadata, có thể truyền `UPSTREAM_COMMIT_SHA`, `UPSTREAM_REF_NAME` và `UPSTREAM_PIPELINE_ID`. Những tên biến riêng này cũng giúp cấu hình downstream dễ đọc hơn.

### Multi-project: commit downstream và upstream là hai tham chiếu khác nhau

Khi dùng `trigger:project`, `branch` chọn ref của project đích. Pipeline đích checkout mã nguồn của project đó. Các predefined variables như `CI_COMMIT_SHA` và `CI_COMMIT_REF_NAME` thuộc repository downstream.

Nếu downstream cần build hoặc kiểm thử đúng source commit của upstream, hãy truyền các giá trị tường minh:

~~~yaml
trigger-acceptance:
  stage: downstream
  variables:
    UPSTREAM_PROJECT_PATH: $CI_PROJECT_PATH
    UPSTREAM_COMMIT_SHA: $CI_COMMIT_SHA
    UPSTREAM_REF_NAME: $CI_COMMIT_REF_NAME
    UPSTREAM_PIPELINE_ID: $CI_PIPELINE_ID
  trigger:
    project: platform/acceptance-tests
    branch: main
    strategy: mirror
~~~

Project đích có thể chỉ dùng các giá trị này để gắn nhãn kết quả kiểm thử. Nếu cần checkout source upstream, job downstream phải fetch đúng `UPSTREAM_COMMIT_SHA` từ repository upstream bằng một credential có quyền đọc. Với `CI_JOB_TOKEN`, project upstream phải cho phép project downstream trong job token allowlist và quyền truy cập repository phải đáp ứng chính sách của project.

Không chỉ truyền branch rồi giả định mã nguồn không thay đổi. Branch có thể tiến lên commit mới trong lúc pipeline chạy. Với kiểm thử hoặc phát hành cần tính tái lập, dùng commit SHA bất biến làm tham chiếu nguồn.

## 9. Truyền file đầu ra giữa parent và child pipeline

Variables chỉ truyền giá trị dạng chuỗi; chúng không thay thế việc chuyển file. Với parent-child pipeline, dùng `needs:pipeline:job` để job trong child tải artifact từ job của parent hoặc một pipeline trong cùng hierarchy.

Parent pipeline tạo artifact và truyền pipeline ID:

~~~yaml
build-package:
  stage: build
  script:
    - ./gradlew --no-daemon build
  artifacts:
    paths:
      - build/libs/app.jar
    expire_in: 1 week

trigger-deploy-child:
  stage: downstream
  variables:
    PARENT_PIPELINE_ID: $CI_PIPELINE_ID
  trigger:
    include:
      - local: .gitlab/ci/deploy-child.yml
    strategy: mirror
~~~

Trong child pipeline:

~~~yaml
deploy-package:
  stage: deploy
  needs:
    - pipeline: $PARENT_PIPELINE_ID
      job: build-package
  script:
    - test -s build/libs/app.jar
    - ./scripts/deploy-package.sh build/libs/app.jar
~~~

Job `build-package` phải hoàn tất thành công và lưu artifact. Child dùng đúng pipeline ID của parent để lấy artifact, tránh vô tình tải file từ một pipeline khác cùng branch. Tên job trong `needs:pipeline:job` phải trùng với job đã tạo artifact.

### Multi-project: lấy artifact từ project khác

Với multi-project pipeline, có thể dùng `needs:project`:

~~~yaml
consume-upstream-build:
  stage: test
  needs:
    - project: platform/service-api
      job: build-package
      ref: main
      artifacts: true
  script:
    - test -s build/libs/service-api.jar
    - ./scripts/test-consumer.sh build/libs/service-api.jar
~~~

`needs:project` tải artifact của job thành công gần nhất theo project, job và ref được chỉ định. Nó không chờ một pipeline upstream đang chạy hoàn tất. Vì vậy, nếu nhiều pipeline cùng cập nhật branch `main`, job có thể lấy artifact từ pipeline thành công gần nhất thay vì pipeline vừa kích hoạt nó.

Khi cần ghép đúng artifact với một lần build cụ thể, hãy dùng package version bất biến, release identifier hoặc cơ chế lưu trữ có thể định danh bằng commit SHA. Kiểm tra quyền truy cập của job token và cấu hình cho phép project downstream đọc artifact từ project nguồn.

## 10. Cấu hình động child pipeline bằng artifact

Trong một số trường hợp, parent pipeline cần tạo cấu hình child pipeline dựa trên danh sách module hoặc thành phần thay đổi. Job có thể sinh file YAML rồi dùng `trigger:include:artifact` để GitLab nạp file đó làm cấu hình child.

~~~yaml
generate-child-config:
  stage: build
  script:
    - ./scripts/generate-child-config.sh > generated-child.yml
  artifacts:
    paths:
      - generated-child.yml

run-generated-child:
  stage: downstream
  trigger:
    include:
      - artifact: generated-child.yml
        job: generate-child-config
    strategy: mirror
~~~

GitLab server lấy file artifact đã tạo và phân tích cấu hình child. Đường dẫn `artifact` phải khớp chính xác tên file trong artifact của job tạo cấu hình. Với GitLab server chạy trên Windows, dấu phân cách đường dẫn trong `artifact` cần theo quy tắc của server; không suy ra từ hệ điều hành của Runner tạo file.

File cấu hình sinh động phải được kiểm soát như mã pipeline: chỉ sinh từ dữ liệu đã xác thực, giới hạn giá trị được phép và không đưa chuỗi do người dùng kiểm soát trực tiếp vào YAML hoặc shell command. Cấu hình sinh ra có thể tạo job và lệnh thực thi, nên một lỗi injection ở bước này có thể ảnh hưởng toàn pipeline.

## 11. Quy tắc pipeline source ở child và multi-project pipeline

`CI_PIPELINE_SOURCE` của downstream khác với source của parent:

| Pipeline | Giá trị CI_PIPELINE_SOURCE |
| --- | --- |
| Parent pipeline được tạo từ push | `push` |
| Parent pipeline được tạo từ merge request | `merge_request_event` |
| Child pipeline | `parent_pipeline` |
| Multi-project downstream pipeline | `pipeline` |

Trong child pipeline, không dùng điều kiện `CI_PIPELINE_SOURCE == "merge_request_event"` để nhận diện trực tiếp nguồn merge request. Child có source là `parent_pipeline`. Khi child được tạo từ parent merge request pipeline, các merge request predefined variables phù hợp có thể được dùng để kiểm tra ngữ cảnh, ví dụ `CI_MERGE_REQUEST_ID`.

Ví dụ workflow cho child chỉ nhận trigger từ parent:

~~~yaml
workflow:
  rules:
    - if: '$CI_PIPELINE_SOURCE == "parent_pipeline"'
    - when: never
~~~

Ví dụ rules cho job cần chạy khi child được tạo từ merge request:

~~~yaml
mr-validation:
  rules:
    - if: '$CI_PIPELINE_SOURCE == "parent_pipeline" && $CI_MERGE_REQUEST_ID'
  script:
    - ./scripts/validate-merge-request.sh
~~~

Với multi-project downstream, dùng `CI_PIPELINE_SOURCE == "pipeline"` nếu cần giới hạn job cho pipeline được trigger từ project khác. Nếu downstream cần biết merge request nào đã kích hoạt pipeline upstream, truyền rõ IID, source branch hoặc URL của merge request bằng các biến `UPSTREAM_*`; không giả định mọi ngữ cảnh MR sẽ tự trở thành predefined variables của project đích.

## 12. Đồng bộ trạng thái pipeline cha và pipeline con

`strategy` quyết định trigger job chờ và phản ánh kết quả downstream như thế nào:

- `strategy: mirror` khiến trigger job chờ downstream hoàn tất và phản ánh trạng thái của downstream. Đây là lựa chọn phù hợp khi pipeline cha chỉ được xem là thành công nếu child thành công.
- `strategy: depend` cũng chờ downstream nhưng là cách cũ hơn; dùng khi cần tương thích với phiên bản GitLab chưa hỗ trợ `mirror`.
- Không khai báo strategy có thể khiến trigger job hoàn tất ngay sau khi downstream được tạo, không đợi toàn bộ công việc downstream.

Ví dụ:

~~~yaml
run-required-child:
  trigger:
    include:
      - local: .gitlab/ci/required-tests.yml
    strategy: mirror
~~~

Với pipeline test/deploy bắt buộc, chờ kết quả child giúp trạng thái pipeline cha phản ánh đúng chất lượng của toàn bộ quy trình. Kiểm tra phiên bản GitLab của tổ chức để chọn strategy được hỗ trợ.

## 13. Bảo vệ ranh giới tin cậy khi truyền dữ liệu

Pipeline downstream có thể có quyền truy cập repository, registry, môi trường hoặc secrets khác với parent. Chỉ truyền dữ liệu cần thiết và xem mỗi trigger là một ranh giới tin cậy.

- Không truyền password, private key hoặc access token qua inputs.
- Hạn chế variables được forward; dùng `inherit:variables` để giảm biến toàn cục được kế thừa.
- Không forward pipeline variables do người dùng nhập nếu downstream không cần chúng.
- Tránh trùng tên biến giữa parent và child vì biến được forward có độ ưu tiên cao.
- Không dùng dữ liệu input chưa kiểm tra để ghép trực tiếp thành shell command, tên branch hoặc đường dẫn nhạy cảm.
- Với multi-project, giới hạn quyền trigger và quyền `CI_JOB_TOKEN` theo đúng project cần giao tiếp.
- Chỉ cấp quyền đọc source/artifact/package cho project nhận khi có nhu cầu.
- Để downstream lấy secret từ secret manager bằng OIDC hoặc cơ chế danh tính riêng; không chuyển secret từ project cha.
- Ghi nhận upstream project, commit SHA và pipeline ID để truy vết nguồn kích hoạt.

Nếu một pipeline downstream chạy mã do merge request hoặc fork kiểm soát, không cấp secrets production hoặc quyền triển khai rộng. Kiểm tra protected ref, quyền người khởi chạy, job token allowlist và chính sách protected environment trước khi cho phép downstream truy cập tài nguyên.

## 14. Chẩn đoán lỗi truyền inputs, variables và source reference

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| Child pipeline không tạo được | `trigger:include` sai đường dẫn hoặc child YAML không hợp lệ | Kiểm tra đường dẫn tính từ repository và validate cấu hình child |
| Báo thiếu input | Parent không truyền input bắt buộc và child không có default | Đối chiếu tên input trong `spec:inputs` và trigger |
| Giá trị input bị từ chối | Sai type, không thuộc `options` hoặc không khớp `regex` | Kiểm tra kiểu và ràng buộc ở cấu hình nhận |
| Child không thấy biến upstream | `trigger:forward`, `inherit:variables` hoặc tên biến chưa đúng | Kiểm tra biến tại trigger job và cấu hình forward |
| Downstream nhận giá trị biến cũ | Cùng key được định nghĩa ở nhiều cấp hoặc artifact/ref không đúng | Kiểm tra precedence và đổi tên biến theo namespace `UPSTREAM_*` |
| Child MR job không chạy | Dùng `CI_PIPELINE_SOURCE == "merge_request_event"` trong child | Dùng `parent_pipeline` và kiểm tra `CI_MERGE_REQUEST_ID` |
| Multi-project checkout sai commit | Nhầm `CI_COMMIT_SHA` downstream với upstream SHA | Truyền `UPSTREAM_COMMIT_SHA` và fetch đúng commit nếu cần |
| `needs:pipeline:job` không tìm thấy artifact | Sai parent pipeline ID, tên job hoặc artifact chưa được tạo | Kiểm tra pipeline ID, job thành công và `artifacts:paths` |
| `needs:project` lấy nhầm artifact | Có pipeline khác cập nhật cùng ref sau lần build mong muốn | Dùng version bất biến hoặc artifact/package gắn với commit SHA |
| Trigger job xanh dù child thất bại | Không cấu hình strategy chờ downstream | Dùng `strategy: mirror` hoặc `depend` tùy phiên bản |
| Downstream không truy cập được repository upstream | Job token chưa được allowlist hoặc thiếu quyền | Kiểm tra job token permissions và project allowlist |

Khi debug, chỉ in tên biến và giá trị không nhạy cảm. Không in toàn bộ environment bằng `env`, `printenv` hoặc `set` vì có thể làm lộ token và credential.

## 15. Thực hành

Tạo một parent pipeline có trigger job gọi `.gitlab/ci/child-pipeline.yml`. Trong child, khai báo hai input: `target_environment` với lựa chọn `staging`/`production`, và `run_integration` kiểu boolean. Truyền giá trị từ parent và xác nhận child dùng đúng environment cũng như tạo job integration theo input.

Tiếp theo, truyền `UPSTREAM_PROJECT_PATH`, `UPSTREAM_COMMIT_SHA` và `UPSTREAM_PIPELINE_ID` từ parent. Trong child, ghi các giá trị này vào metadata không nhạy cảm của report. Xác nhận parent-child cùng commit SHA và child có `CI_PIPELINE_SOURCE=parent_pipeline`.

Tạo một job build artifact ở parent, sau đó dùng `needs:pipeline:job` trong child để tải đúng file từ parent pipeline. Thử thay pipeline ID hoặc tên job để quan sát lỗi và sửa lại. Nếu có hai project lab, tạo multi-project trigger đến project thứ hai, truyền upstream SHA và so sánh với `CI_COMMIT_SHA` của project nhận.

Cuối cùng, tắt kế thừa variables toàn cục bằng `inherit:variables: false`, chỉ truyền những biến cần thiết và kiểm tra downstream vẫn hoạt động. Không truyền secrets qua inputs hoặc variables; để job downstream lấy secret thử nghiệm bằng cơ chế riêng. Ghi lại input contract, biến được forward, source commit, artifact source và trạng thái downstream trong báo cáo thực hành.

## Tài liệu tham khảo

- [GitLab Docs: Downstream pipelines](https://docs.gitlab.com/ci/pipelines/downstream_pipelines/)
- [GitLab Docs: CI/CD inputs](https://docs.gitlab.com/ci/inputs/)
- [GitLab Docs: CI/CD variables](https://docs.gitlab.com/ci/variables/)
- [GitLab Docs: Job artifacts](https://docs.gitlab.com/ci/jobs/job_artifacts/)
- [GitLab Docs: CI/CD YAML syntax reference](https://docs.gitlab.com/ci/yaml/)
