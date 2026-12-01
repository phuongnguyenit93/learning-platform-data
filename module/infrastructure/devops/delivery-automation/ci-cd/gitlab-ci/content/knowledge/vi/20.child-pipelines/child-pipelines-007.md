# Truy cập artifact liên pipeline theo phạm vi và quyền hỗ trợ

Trong GitLab CI/CD, một pipeline có thể tạo artifact mà pipeline khác cần sử dụng. Ví dụ, pipeline cha build một package rồi giao cho child pipeline kiểm thử; project thư viện tạo JAR để project ứng dụng tải về; hoặc pipeline phát hành lấy image/package đã được build ở một pipeline trước đó. Việc truy cập artifact liên pipeline cần chọn đúng cơ chế theo quan hệ giữa các pipeline, định danh job nguồn, phạm vi quyền và thời hạn lưu trữ.

Không phải mọi pipeline đều nằm trong cùng một phạm vi. Child pipeline và parent pipeline thuộc cùng một pipeline hierarchy; multi-project pipeline chạy ở project khác; một pipeline độc lập có thể chỉ biết branch hoặc version của pipeline tạo artifact. GitLab cung cấp các cách truy cập khác nhau cho từng trường hợp, nổi bật là `needs:pipeline:job` và `needs:project`. Khi cần định danh chính xác một job/pipeline cụ thể hoặc tích hợp ngoài các trường hợp được hỗ trợ, có thể dùng Job Artifacts API hoặc lưu package vào registry/storage có version.

## 1. Artifact liên pipeline là gì?

Artifact là file hoặc thư mục do job tạo và GitLab lưu lại theo cấu hình `artifacts`. Job khác có thể tải artifact để tiếp tục kiểm thử, đóng gói hoặc triển khai.

```yaml
build_package:
  stage: build
  script:
    - ./ci/build.sh
  artifacts:
    paths:
      - dist/
    expire_in: 7 days
```

Job `build_package` tạo thư mục `dist/` và upload nó thành artifact. Trong cùng pipeline, job ở stage sau có thể nhận artifact theo cơ chế mặc định hoặc qua `needs`/`dependencies`. Khi job tiêu thụ nằm trong pipeline khác, cần một cơ chế truy cập liên pipeline phù hợp.

Artifact thường phù hợp với đầu ra gắn với một lần chạy pipeline, chẳng hạn test report, binary hoặc file cấu hình sinh ra. Nếu package cần tồn tại lâu dài, được nhiều project sử dụng hoặc có vòng đời phát hành độc lập, package registry, container registry hoặc object storage có version thường phù hợp hơn.

## 2. Chọn cơ chế theo quan hệ pipeline

Hãy xác định pipeline nguồn và pipeline tiêu thụ có quan hệ gì trước khi viết YAML.

| Trường hợp | Cơ chế thường dùng | Định danh nguồn |
|---|---|---|
| Job trong cùng pipeline | `needs:job` hoặc `dependencies` | Tên job trong pipeline hiện tại. |
| Child pipeline lấy artifact từ parent hoặc pipeline cùng hierarchy | `needs:pipeline:job` | Pipeline ID và tên job nguồn. |
| Pipeline ở project khác lấy artifact theo ref | `needs:project` | Project path, ref và tên job nguồn. |
| Cần lấy artifact từ một job cụ thể theo job ID | Job Artifacts API nếu endpoint và quyền cho phép | Project ID và job ID. |
| Package cần chia sẻ lâu dài, có version rõ ràng | Package registry, container registry hoặc object storage | Package version, image digest hoặc object version. |

```mermaid
flowchart TD
    A["Pipeline tạo artifact"] --> B{"Pipeline tiêu thụ ở đâu?"}
    B -->|"Cùng pipeline"| C["needs:job / dependencies"]
    B -->|"Parent-child hierarchy"| D["needs:pipeline:job"]
    B -->|"Project khác, lấy theo ref"| E["needs:project"]
    B -->|"Job ID cụ thể / tích hợp API"| F["Job Artifacts API + quyền truy cập"]
    B -->|"Package phát hành lâu dài"| G["Package / Container Registry hoặc Storage"]
    C --> H["Job tiêu thụ"]
    D --> H
    E --> H
    F --> H
    G --> H
```

Không nên dùng `needs:project` chỉ vì pipeline có tên project khác nhau mà chưa xác định ref/job nguồn. Cũng không nên dùng `needs:pipeline:job` cho pipeline ở project độc lập, vì keyword này giới hạn trong cùng parent-child pipeline hierarchy.

## 3. Lấy artifact từ parent pipeline bằng `needs:pipeline:job`

`needs:pipeline:job` cho phép child pipeline tải artifact từ job trong parent pipeline hoặc pipeline khác thuộc cùng hierarchy. Cấu hình cần biết pipeline ID chứa job nguồn và tên job đã tạo artifact.

Ví dụ parent pipeline:

```yaml
stages:
  - build
  - child

build_parent_package:
  stage: build
  script:
    - mkdir -p dist
    - ./ci/build.sh --output dist/app.tar.gz
  artifacts:
    paths:
      - dist/app.tar.gz
    expire_in: 2 days

run_child_tests:
  stage: child
  variables:
    PARENT_PIPELINE_ID: "$CI_PIPELINE_ID"
  trigger:
    include:
      - local: child-pipeline.yml
```

Job `run_child_tests` chuyển `PARENT_PIPELINE_ID` sang child pipeline. Giá trị được gán khi job trigger chạy, lúc đó `CI_PIPELINE_ID` là ID của parent pipeline.

File `child-pipeline.yml`:

```yaml
stages:
  - test

test_parent_package:
  stage: test
  needs:
    - pipeline: "$PARENT_PIPELINE_ID"
      job: build_parent_package
  script:
    - test -f dist/app.tar.gz
    - ./ci/test-package.sh dist/app.tar.gz
```

Child job tải artifact từ `build_parent_package` trong pipeline có ID được truyền vào. Vì parent stage `child` chỉ chạy sau stage `build`, job nguồn đã hoàn tất trước khi child pipeline được kích hoạt.

### Điều kiện và giới hạn

- Pipeline nguồn và pipeline tiêu thụ phải nằm trong cùng parent-child pipeline hierarchy.
- Job nguồn phải tồn tại trong pipeline được chỉ định và đã hoàn tất thành công để artifact có thể được tải.
- `pipeline` nhận pipeline ID; `job` là tên job tạo artifact, không phải tên stage hay tên file.
- Job nguồn phải khai báo `artifacts:paths` hoặc report artifact phù hợp.
- Artifact cần còn hạn và chưa bị xóa.
- Không dùng `needs:pipeline:job` để truy cập job trong project khác; dùng `needs:project` hoặc cơ chế API/registry phù hợp.
- Không dùng keyword này trong trigger job; đặt nó ở job thực sự tiêu thụ artifact.

Nếu pipeline ID bị thiếu hoặc không hợp lệ, child job không thể xác định pipeline nguồn. Nếu job name sai hoặc artifact không được khai báo, bước tải artifact sẽ thất bại hoặc không có file cần thiết.

## 4. Truyền pipeline ID một cách rõ ràng

Child pipeline có `CI_PIPELINE_ID` riêng. Bên trong child pipeline, biến này không còn là ID của parent. Vì vậy, nếu child cần tải artifact từ parent, hãy truyền ID parent qua biến riêng như `PARENT_PIPELINE_ID`.

Không nên viết trong child:

```yaml
needs:
  - pipeline: "$CI_PIPELINE_ID"
    job: build_parent_package
```

Đoạn này trỏ tới pipeline hiện tại của child, không phải parent. Thay vào đó, parent trigger job truyền giá trị:

```yaml
run_child_tests:
  stage: child
  variables:
    PARENT_PIPELINE_ID: "$CI_PIPELINE_ID"
  trigger:
    include: child-pipeline.yml
```

Trong child, dùng `$PARENT_PIPELINE_ID` để tham chiếu đúng pipeline nguồn. Đặt tên biến dễ hiểu để tránh nhầm với `CI_PIPELINE_ID` của child.

## 5. Lấy artifact từ project khác bằng `needs:project`

`needs:project` cho phép job tải artifact từ job trong một project khác theo project path, ref và job name.

Ví dụ project `platform/shared-library` tạo package:

```yaml
package_library:
  stage: package
  script:
    - ./mvnw -B -ntp package
  artifacts:
    paths:
      - target/shared-library.jar
    expire_in: 14 days
```

Project ứng dụng có thể lấy artifact từ job `package_library` trên branch `main`:

```yaml
use_shared_library:
  stage: test
  needs:
    - project: 'platform/shared-library'
      job: package_library
      ref: main
      artifacts: true
  script:
    - test -f target/shared-library.jar
    - ./mvnw -B -ntp test
```

GitLab tìm artifact của job `package_library` từ pipeline thành công mới nhất trên ref `main` của project `platform/shared-library`. `artifacts: true` yêu cầu tải artifact về workspace của job tiêu thụ.

### `needs:project` không chờ pipeline nguồn

`needs:project` lấy artifact từ lần chạy thành công gần nhất của job trên ref được chỉ định; nó không đợi pipeline đang chạy ở project nguồn hoàn tất. Ví dụ, nếu pipeline mới nhất trên `main` đang build nhưng chưa xong, job tiêu thụ có thể vẫn lấy artifact từ pipeline thành công trước đó.

Điều này có ý nghĩa lớn với tính nhất quán:

- Nếu mục tiêu là lấy bản ổn định mới nhất đã hoàn tất, hành vi này có thể phù hợp.
- Nếu cần đúng artifact của một pipeline cụ thể vừa được trigger, không nên giả định `needs:project` sẽ chờ pipeline đó.
- Nếu phải đồng bộ producer và consumer theo một lần phát hành, hãy truyền định danh version/job cụ thể, dùng Job Artifacts API theo job ID khi được hỗ trợ hoặc publish package với version bất biến.

### Giới hạn cần kiểm tra

- `project` là đường dẫn project chứa artifact, ví dụ `group/subgroup/project`.
- `job` phải khớp tên job tạo artifact trong project nguồn.
- `ref` là branch, tag hoặc ref được GitLab hỗ trợ; chọn ref ổn định và có ý nghĩa phát hành.
- `needs:project` không dùng để tải artifact từ job trong parent-child hierarchy; dùng `needs:pipeline:job` cho trường hợp đó.
- Một job có giới hạn số mục `needs:project`; kiểm tra tài liệu phiên bản GitLab đang triển khai nếu cần lấy nhiều artifact nguồn.
- Kiểm tra GitLab tier và phiên bản của instance vì phạm vi hỗ trợ `needs:project` có thể phụ thuộc gói dịch vụ và phiên bản.
- Job nguồn phải lưu artifact và artifact chưa hết hạn hoặc bị xóa.

## 6. Quyền truy cập artifact từ project khác

Artifact liên project chịu kiểm soát bởi quyền đọc project nguồn và chính sách truy cập artifact. Một cấu hình YAML đúng vẫn có thể thất bại nếu người chạy pipeline không có quyền đọc project chứa artifact.

Khi thiết kế `needs:project`, cần xác minh:

1. Project nguồn có tồn tại và job nguồn đã tạo artifact.
2. Người khởi chạy pipeline tiêu thụ có quyền đọc project nguồn theo yêu cầu của GitLab (thông thường cần ít nhất quyền Reporter đối với project private).
3. Artifact access policy của job nguồn cho phép phương thức tải đang dùng.
4. Ref và job được chỉ định là đúng, artifact còn hạn và chưa bị xóa.
5. Nếu dùng API với `CI_JOB_TOKEN`, project đích đã cấu hình job token allowlist phù hợp và người khởi chạy có quyền cần thiết.

Không nhầm quyền đọc project với quyền chạy job. Người có thể chạy pipeline trong project consumer chưa chắc có quyền đọc project producer.

### Giới hạn quyền tải artifact bằng `artifacts:access`

Project nguồn có thể dùng `artifacts:access` để giới hạn ai có thể tải artifact qua giao diện hoặc API theo các mức được GitLab hỗ trợ. Ví dụ:

```yaml
publish_internal_report:
  stage: test
  script:
    - ./ci/create-report.sh
  artifacts:
    access: maintainer
    paths:
      - reports/internal/
```

`artifacts:access` chủ yếu kiểm soát tải artifact qua giao diện và API. Theo hành vi GitLab được hỗ trợ, thiết lập này không thay thế quyền của job token và không nhất thiết chặn luồng artifact được job khác sử dụng. Hãy kiểm tra tài liệu của đúng phiên bản trước khi dựa vào nó làm ranh giới bảo mật cho `needs:project` hoặc API. Không đưa secret vào artifact chỉ vì đã giới hạn quyền tải; credential vẫn nên được cấp qua CI/CD variables hoặc secret manager.

## 7. Job token allowlist khi dùng API liên project

`CI_JOB_TOKEN` là token ngắn hạn do GitLab cấp cho mỗi job. Nó có thể truy cập một số endpoint và tài nguyên GitLab được hỗ trợ. Khi job ở project A truy cập API hoặc tài nguyên của project B bằng job token, project B có thể cần cho phép project A trong job token allowlist.

Allowlist giới hạn project nào có thể dùng job token để yêu cầu tài nguyên. Nó không biến token thành quyền quản trị và không thay thế quyền của người khởi chạy pipeline. Khi truy cập liên project, cần xét đồng thời:

- Project consumer có nằm trong allowlist của project nguồn hay không.
- Người khởi chạy pipeline có đủ quyền trên project nguồn hay không.
- Endpoint được gọi có hỗ trợ `CI_JOB_TOKEN` hay không.
- Scope/quyền cần thiết đã được bật ở project nguồn hay chưa.

Không thêm toàn bộ group hoặc nhiều project vào allowlist nếu chỉ một project consumer cần truy cập. Rà soát allowlist định kỳ và thu hồi project không còn sử dụng.

## 8. Tải artifact theo job ID qua Job Artifacts API

`needs:project` xác định artifact theo project, ref và job name; đôi khi quy trình cần một job cụ thể đã biết job ID. Khi endpoint hỗ trợ và quyền truy cập được cấu hình, có thể dùng Job Artifacts API để tải archive của job.

Ví dụ minh họa với `CI_JOB_TOKEN`:

```yaml
download_exact_artifact:
  stage: test
  image: alpine:3.20
  variables:
    UPSTREAM_PROJECT_ID: "12345"
    UPSTREAM_JOB_ID: "67890"
  script:
    - apk add --no-cache curl unzip
    - >-
      curl --fail --location
      --header "JOB-TOKEN: ${CI_JOB_TOKEN}"
      "${CI_API_V4_URL}/projects/${UPSTREAM_PROJECT_ID}/jobs/${UPSTREAM_JOB_ID}/artifacts"
      --output upstream-artifacts.zip
    - unzip -q upstream-artifacts.zip -d upstream-artifacts
    - test -d upstream-artifacts
```

Project ID và job ID ở ví dụ là placeholder; trong pipeline thực tế, truyền chúng từ một hệ thống điều phối hoặc biến được kiểm soát. Endpoint tải artifact theo job ID trả về archive artifact của job đã chọn. Cú pháp xác thực bằng `JOB-TOKEN` chỉ dùng được nếu GitLab version/endpoint hỗ trợ job token và project nguồn cho phép truy cập theo cấu hình job token.

Khi không thể dùng `CI_JOB_TOKEN`, có thể dùng credential có scope đọc tối thiểu được quản lý an toàn. Tránh personal access token của người dùng có quyền rộng. Không đưa token vào URL query string, log, artifact hoặc command output.

### Tải theo ref khác với tải theo job ID

API có thể cung cấp endpoint tải artifact theo ref và job name, nhưng ref thường resolve tới job thành công mới nhất phù hợp. Nếu cần tái lập chính xác một lần build, job ID hoặc package version bất biến giúp xác định nguồn rõ hơn.

## 9. Dùng package registry cho đầu ra cần vòng đời dài

Job artifacts thường có `expire_in` và chịu chính sách dọn dẹp. Nếu một package được nhiều project dùng hoặc cần triển khai sau nhiều tuần/tháng, package registry hoặc container registry thường phù hợp hơn.

Ví dụ Maven package có version:

```text
com.example:shared-library:2.4.1
```

Ví dụ container image có digest:

```text
registry.example.com/platform/api@sha256:<manifest-digest>
```

Lợi ích:

- Package có version hoặc digest ổn định, dễ truy vết.
- Consumer không phụ thuộc thời hạn artifact của một job cụ thể.
- Registry có cơ chế quyền đọc/ghi và retention riêng.
- Nhiều pipeline có thể tiêu thụ cùng một package mà không phải tải lại artifact từ job nguồn.
- Có thể triển khai promotion giữa staging/production bằng cùng package version hoặc image digest.

Không dùng version mutable như `latest` làm định danh duy nhất cho release quan trọng. Hãy lưu commit SHA, package version, image digest và pipeline ID trong metadata phát hành.

## 10. Truyền artifact giữa parent và child pipeline: ví dụ hoàn chỉnh

Ví dụ này minh họa parent pipeline build package rồi trigger child pipeline để kiểm thử chính package đó.

File `.gitlab-ci.yml` của parent:

```yaml
stages:
  - build
  - child

build_application:
  stage: build
  image: eclipse-temurin:21-jdk
  script:
    - ./gradlew --no-daemon clean build
    - mkdir -p handoff
    - cp app/build/libs/app.jar handoff/app.jar
  artifacts:
    paths:
      - handoff/app.jar
    expire_in: 2 days

trigger_child_tests:
  stage: child
  variables:
    PARENT_PIPELINE_ID: "$CI_PIPELINE_ID"
  trigger:
    include:
      - local: child-tests.yml
```

File `child-tests.yml`:

```yaml
stages:
  - verify

test_parent_build:
  stage: verify
  image: eclipse-temurin:21-jdk
  needs:
    - pipeline: "$PARENT_PIPELINE_ID"
      job: build_application
  script:
    - test -s handoff/app.jar
    - java -jar handoff/app.jar --version
    - ./ci/test-built-jar.sh handoff/app.jar
```

Parent build lưu JAR trong artifact; trigger job truyền parent pipeline ID; child job dùng `needs:pipeline:job` để tải đúng artifact. Child không cần build lại ứng dụng, nhờ đó kiểm thử đúng file đã được tạo trong parent pipeline.

Nếu child job chạy lâu hơn thời hạn artifact, file có thể hết hạn trước khi được tải. Đặt `expire_in` đủ dài cho thời gian chờ và xử lý downstream; với package quan trọng hoặc quy trình phê duyệt dài, hãy publish vào registry thay vì phụ thuộc artifact ngắn hạn.

## 11. Ví dụ multi-project: consumer lấy artifact theo ref

Project producer `platform/contracts` tạo file schema:

```yaml
publish_contract:
  stage: package
  script:
    - ./ci/generate-contract.sh --output dist/
  artifacts:
    paths:
      - dist/openapi.yaml
    expire_in: 14 days
```

Project consumer `apps/gateway` tải artifact từ branch `main`:

```yaml
validate_contract:
  stage: test
  needs:
    - project: 'platform/contracts'
      job: publish_contract
      ref: main
      artifacts: true
  script:
    - test -s dist/openapi.yaml
    - ./ci/validate-api-compatibility.sh dist/openapi.yaml
```

Consumer lấy artifact của lần chạy thành công gần nhất của `publish_contract` trên `main`. Nếu producer đang chạy pipeline mới, consumer không đợi pipeline đó; nó có thể nhận artifact của lần thành công trước. Nếu consumer cần đúng contract version đã được release, hãy publish schema với version hoặc digest bất biến trong package registry và tham chiếu version đó.

## 12. Phạm vi, quyền và tính nhất quán của dữ liệu

Khi thiết kế luồng artifact liên pipeline, cần tách ba câu hỏi:

1. **Có xác định được artifact không?** Project, pipeline/ref, job và đường dẫn artifact phải chính xác.
2. **Có quyền tải artifact không?** Người chạy, project allowlist, artifact access policy và credential phải cho phép phương thức truy cập.
3. **Artifact có còn đúng và còn tồn tại không?** Job nguồn phải thành công, artifact chưa hết hạn/bị xóa và ref phải trỏ đến phiên bản mong muốn.

Một pipeline xanh ở project consumer không tự chứng minh artifact là bản mới nhất theo nghĩa nghiệp vụ. Với `needs:project`, “latest successful job trên ref” là quy tắc tìm nguồn; nếu ref được cập nhật thường xuyên, kết quả có thể đổi theo thời gian. Với pipeline release, nên pin version hoặc digest thay vì phụ thuộc branch đang di chuyển.

## 13. Bảo vệ artifact và credential

Artifact có thể chứa source map, test report, file cấu hình hoặc package nội bộ. Hãy xem quyền truy cập artifact như một phần của quyền truy cập source và package.

- Không lưu password, token, private key hoặc `.env` có secret trong artifact.
- Đặt `expire_in` phù hợp với nhu cầu sử dụng và thời hạn downstream.
- Giới hạn `artifacts:access` theo khả năng của phiên bản GitLab và mức nhạy cảm của dữ liệu.
- Cấp quyền đọc project nguồn cho đúng nhóm consumer.
- Nếu dùng Job Artifacts API với `CI_JOB_TOKEN`, giới hạn job token allowlist ở project cần thiết.
- Dùng credential đọc tối thiểu nếu job token không hỗ trợ endpoint cần thiết.
- Không in token hoặc URL chứa credential vào log.
- Xóa hoặc thu hồi artifact/package khi có yêu cầu bảo mật, đồng thời kiểm tra bản sao ở registry/storage.

Artifact access và job token allowlist là hai lớp kiểm soát khác nhau. Không giả định cấu hình một lớp sẽ tự động cấp quyền cho lớp còn lại.

## 14. Lỗi thường gặp khi truy cập artifact liên pipeline

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Child pipeline không tìm thấy artifact từ parent | Dùng `CI_PIPELINE_ID` của child thay vì parent ID; sai job name. | Truyền `PARENT_PIPELINE_ID` từ trigger job và xác minh tên job nguồn. |
| `needs:pipeline:job` bị từ chối | Pipeline ID không thuộc cùng hierarchy hoặc job nguồn chưa thành công. | Kiểm tra quan hệ parent-child, ID và trạng thái job nguồn. |
| `needs:project` tải artifact cũ | Pipeline mới nhất trên ref chưa thành công; keyword lấy latest successful job và không chờ pipeline đang chạy. | Pin version/ref ổn định hoặc dùng job ID/API/registry khi cần đúng build. |
| `needs:project` không truy cập được project private | Người khởi chạy thiếu quyền đọc project nguồn hoặc policy artifact hạn chế. | Cấp quyền tối thiểu phù hợp và kiểm tra `artifacts:access`. |
| API trả về 401/403 | Token không hợp lệ, endpoint không hỗ trợ job token hoặc thiếu allowlist/quyền. | Kiểm tra auth method, project allowlist, quyền người khởi chạy và endpoint/version. |
| API trả về 404 | Sai project/job ID, job không tồn tại hoặc artifact đã bị xóa/hết hạn. | Xác minh ID, job thành công và thời hạn artifact. |
| Job tải archive nhưng không thấy file | Artifact nằm ở đường dẫn khác hoặc archive được giải nén vào thư mục khác. | Kiểm tra `artifacts:paths`, cấu trúc archive và working directory. |
| Artifact biến mất trước khi downstream chạy | `expire_in` quá ngắn hoặc pipeline bị trì hoãn. | Tăng thời hạn hoặc chuyển package sang registry có retention phù hợp. |
| Consumer lấy nhầm phiên bản | Dùng branch mutable như `main` làm nguồn trong khi cần bản phát hành cụ thể. | Dùng version tag bất biến, job ID hoặc digest. |

Khi điều tra, ghi lại project path/ID, pipeline ID, job name/ID, ref, artifact path và thời điểm hết hạn. Các giá trị này giúp phân biệt lỗi định danh, lỗi quyền và lỗi vòng đời artifact.

## 15. Checklist trước khi dùng artifact liên pipeline

- Xác định rõ quan hệ pipeline: cùng pipeline, parent-child hay multi-project.
- Chọn `needs:pipeline:job` cho cùng parent-child hierarchy.
- Chọn `needs:project` khi lấy artifact theo project/ref/job và chấp nhận latest successful semantics.
- Dùng API/job ID hoặc registry khi cần định danh chính xác phiên bản/job.
- Xác nhận job nguồn có khai báo artifact và hoàn tất thành công.
- Kiểm tra artifact còn hạn và chưa bị xóa.
- Xác nhận người chạy có quyền đọc project nguồn.
- Kiểm tra `artifacts:access` và job token allowlist khi áp dụng.
- Không truyền secret trong artifact.
- Lưu version, commit, pipeline ID hoặc digest để truy vết.
- Chạy thử với pipeline nguồn đang chạy, pipeline nguồn thất bại và artifact hết hạn để hiểu hành vi thực tế.

## 16. Ghi nhớ

Truy cập artifact liên pipeline bắt đầu bằng việc xác định đúng phạm vi. `needs:pipeline:job` dành cho parent-child pipeline hierarchy và nhận pipeline ID cùng job name; `needs:project` lấy artifact từ latest successful job theo project, ref và job nhưng không chờ pipeline nguồn đang chạy. Khi cần một job cụ thể, có thể dùng Job Artifacts API nếu endpoint và quyền hỗ trợ; với package cần vòng đời dài, hãy dùng registry/storage có version hoặc digest. Luôn kiểm tra quyền đọc project, artifact access policy, job token allowlist, trạng thái và thời hạn artifact. Định danh nguồn rõ ràng và pin phiên bản giúp pipeline tiêu thụ đúng đầu ra, an toàn và có thể tái lập.
