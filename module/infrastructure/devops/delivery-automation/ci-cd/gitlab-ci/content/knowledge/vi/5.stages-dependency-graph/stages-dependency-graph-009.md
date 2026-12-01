# Kiểm tra đồ thị để phát hiện phụ thuộc thiếu hoặc xung đột

Trong module **DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI**, người học thực hành thiết kế pipeline bằng `.gitlab-ci.yml`, từ job, stage, rule và runner đến build, kiểm thử, đóng gói và triển khai. Khi pipeline có nhiều job chạy song song, nhiều điều kiện `rules` và nhiều bước chuyển artifact, chỉ nhìn tên stage chưa đủ để biết job nào thực sự phải chờ job nào. Một cạnh phụ thuộc bị thiếu có thể khiến job chạy quá sớm; một phụ thuộc trỏ tới job không được tạo có thể khiến pipeline không được tạo; một chu trình có thể làm cấu hình không hợp lệ.

Bài học này hướng dẫn cách đọc và kiểm tra đồ thị phụ thuộc của GitLab CI/CD để phát hiện các vấn đề trước khi đưa cấu hình vào sử dụng. Sau bài học, người học có thể:

- Mô hình hóa pipeline thành các nút job và cạnh phụ thuộc.
- Phân biệt thứ tự stage với quan hệ `needs` và luồng chuyển artifact.
- Nhận diện job chạy sớm ngoài dự kiến, job thiếu phụ thuộc và phụ thuộc không tồn tại.
- Phát hiện chu trình, tham chiếu stage không hợp lệ và xung đột giữa `needs` với `dependencies`.
- Xử lý job được tạo có điều kiện bằng cách đồng bộ `rules` hoặc dùng `needs:optional` đúng mục đích.
- Dùng CI Lint và đồ thị pipeline để xác minh cấu hình theo từng loại sự kiện.

## 1. Đọc pipeline như một đồ thị

Có thể xem pipeline như một đồ thị có hướng. Mỗi job là một nút. Một mũi tên từ job A đến job B biểu thị B phụ thuộc vào A và phải chờ A hoàn thành theo quy tắc đã khai báo. Đồ thị hợp lệ phải có hướng thực thi nhất quán và không chứa chu trình.

Ví dụ, một pipeline đơn giản có các bước kiểm tra mã, build, kiểm thử tích hợp và triển khai:

```mermaid
flowchart LR
    A[lint] --> C[build]
    B[unit_test] --> C
    C --> D[integration_test]
    C --> E[deploy_staging]
    D --> E
```

Trong sơ đồ này, `lint` và `unit_test` có thể chạy song song. `build` chờ cả hai hoàn tất. `integration_test` cần gói build. `deploy_staging` chỉ được chạy sau khi build và kiểm thử tích hợp thành công. Đồ thị giúp nhìn rõ quan hệ này ngay cả khi các job nằm ở những stage khác nhau.

Khi kiểm tra một pipeline, cần phân biệt ba lớp thông tin:

| Lớp | Câu hỏi cần trả lời | Thành phần GitLab thường dùng |
| --- | --- | --- |
| Thứ tự tổng quát | Nhóm job nào phải hoàn tất trước nhóm job nào? | `stages` |
| Phụ thuộc thực thi | Job nào phải chờ job nào? | `needs` |
| Dữ liệu đầu vào | Job sau lấy artifact từ job nào? | `needs:artifacts`, `artifacts`, hoặc `dependencies` trong pipeline không dùng `needs` cho job đó |

Một pipeline có thể có thứ tự stage hợp lý nhưng vẫn có đồ thị phụ thuộc sai. Ví dụ, job triển khai ở stage `deploy` có thể bắt đầu ngay khi một job build hoàn tất nếu chỉ khai báo `needs: [build]`, dù các job kiểm thử khác trong stage `test` vẫn chưa hoàn thành. Điều này có thể là chủ ý, nhưng cũng có thể là một phụ thuộc bị bỏ sót.

## 2. Stage tạo thứ tự mặc định, needs tạo cạnh cụ thể

Nếu không dùng `needs`, GitLab thực hiện pipeline theo thứ tự stage. Các job trong cùng một stage có thể chạy song song khi runner có đủ năng lực. Stage tiếp theo bắt đầu sau khi các job cần thiết ở stage trước hoàn tất theo quy tắc trạng thái của GitLab.

Ví dụ:

```yaml
stages:
  - verify
  - test
  - package
  - deploy

lint:
  stage: verify
  script:
    - npm run lint

unit_test:
  stage: test
  script:
    - npm test

build:
  stage: package
  script:
    - npm run build

deploy:
  stage: deploy
  script:
    - ./scripts/deploy.sh
```

Luồng mặc định là `verify` → `test` → `package` → `deploy`. Đây là cách dễ đọc với pipeline nhỏ. Tuy nhiên, nếu job `lint` và `unit_test` độc lập, việc đặt chúng ở hai stage khác nhau khiến `unit_test` phải chờ `lint`, dù không có quan hệ dữ liệu hay thực thi nào giữa hai job.

`needs` cho phép mô tả cạnh phụ thuộc cụ thể và chạy job theo đồ thị DAG (directed acyclic graph). Một job có thể bắt đầu ngay khi các job được liệt kê trong `needs` hoàn tất, không cần chờ tất cả job trong stage trước kết thúc. Job được tham chiếu phải nằm trong cùng pipeline và ở stage trước hoặc cùng stage với job phụ thuộc.

```yaml
stages:
  - verify
  - package
  - test
  - deploy

lint:
  stage: verify
  script:
    - npm run lint

unit_test:
  stage: verify
  script:
    - npm test

build:
  stage: package
  needs:
    - job: lint
      artifacts: false
    - job: unit_test
      artifacts: false
  script:
    - npm run build

deploy:
  stage: deploy
  needs:
    - job: build
      artifacts: true
  script:
    - ./scripts/deploy.sh dist/
```

Ở đây `lint` và `unit_test` cùng stage nên có thể chạy đồng thời. `build` chỉ chờ hai job này. `deploy` chờ `build` và nhận artifact từ job build. Khi `build` hoàn tất, deploy có thể bắt đầu ngay vì không có job nào khác mà nó cần chờ.

Một job khai báo `needs: []` không có phụ thuộc cần chờ và có thể bắt đầu ngay khi pipeline được tạo, không cần đợi stage trước. Chỉ dùng cách này khi job thực sự độc lập, ví dụ kiểm tra thông tin phiên bản hoặc một bước chuẩn bị không cần đầu ra của các job khác.

## 3. Kiểm tra phụ thuộc thực thi và phụ thuộc artifact

`needs` vừa có thể xác định quan hệ thực thi vừa có thể quyết định artifact nào được tải về. Với mỗi cạnh trong đồ thị, hãy hỏi hai câu riêng:

1. Job sau có cần chờ job trước hoàn tất không?
2. Job sau có cần nhận artifact của job trước không?

Nếu chỉ cần chờ, có thể đặt `artifacts: false`. Nếu cần file do job trước tạo, đặt `artifacts: true` hoặc dùng dạng khai báo job rút gọn phù hợp. Ví dụ:

```yaml
stages:
  - verify
  - package
  - test

lint:
  stage: verify
  script:
    - npm run lint

unit_test:
  stage: verify
  script:
    - npm test

build:
  stage: package
  script:
    - npm run build
  artifacts:
    paths:
      - dist/

security_scan:
  stage: test
  needs:
    - job: build
      artifacts: true
  script:
    - ./scripts/scan-directory.sh dist/

quality_gate:
  stage: test
  needs:
    - job: lint
      artifacts: false
    - job: unit_test
      artifacts: false
  script:
    - ./scripts/check-quality-gate.sh
```

`security_scan` cần thư mục `dist/` nên nhận artifact từ `build`. `quality_gate` chỉ cần chờ `lint` và `unit_test`; nó không cần tải artifact của hai job đó.

Với job dùng `needs`, nên khai báo artifact theo từng dependency để người đọc biết chính xác nguồn dữ liệu. Không dùng cache làm kênh chuyển giao đầu ra bắt buộc vì cache có thể không tồn tại hoặc bị thay thế. Artifact cũng có thời hạn lưu; thời hạn phải đủ dài để job phụ thuộc có thể tải dữ liệu trong pipeline.

`dependencies` có vai trò chọn artifact từ các job ở stage trước trong mô hình pipeline theo stage. Nó không thay thế `needs` để tạo cạnh DAG. GitLab không cho phép kết hợp `needs` và `dependencies` trong cùng một job. Khi job đã dùng `needs`, hãy dùng `needs:artifacts` để kiểm soát artifact được tải.

## 4. Phát hiện phụ thuộc thiếu

Phụ thuộc thiếu xảy ra khi job cần kết quả hoặc dữ liệu của một job khác nhưng đồ thị không thể hiện quan hệ đó. Có thể nhận ra qua các dấu hiệu:

- Job bắt đầu trước khi bước chuẩn bị dữ liệu hoàn tất.
- Job đọc một file mà chỉ job khác tạo ra, nhưng không nhận artifact từ job tạo file.
- Job triển khai không chờ một cổng kiểm thử hoặc phê duyệt bắt buộc.
- Job dùng `needs` chỉ tới một job build nhưng quên một job kiểm tra bảo mật cần thiết.
- Pipeline chạy thành công trong một lần thử do runner tình cờ thực thi theo thứ tự thuận lợi, nhưng thất bại khi các job chạy song song.

Ví dụ thiếu phụ thuộc:

```yaml
stages:
  - verify
  - package
  - test
  - deploy

lint:
  stage: verify
  script:
    - npm run lint

build:
  stage: package
  script:
    - npm run build
  artifacts:
    paths:
      - dist/

integration_test:
  stage: test
  needs:
    - job: build
      artifacts: true
  script:
    - ./scripts/integration-test.sh dist/

deploy:
  stage: deploy
  needs:
    - job: build
      artifacts: true
  script:
    - ./scripts/deploy.sh dist/
```

Job `deploy` chờ `build` nhưng không chờ `integration_test`. Vì `deploy` dùng `needs`, nó có thể bắt đầu ngay sau khi build hoàn tất trong lúc kiểm thử tích hợp vẫn đang chạy. Nếu kiểm thử tích hợp là cổng bắt buộc trước phát hành, đồ thị đang thiếu cạnh `integration_test` → `deploy`.

Có thể sửa bằng cách thêm `integration_test` vào `needs`:

```yaml
deploy:
  stage: deploy
  needs:
    - job: build
      artifacts: true
    - job: integration_test
      artifacts: false
  script:
    - ./scripts/deploy.sh dist/
```

Hoặc tạo job `quality_gate` phụ thuộc vào toàn bộ kiểm tra bắt buộc, sau đó yêu cầu deploy chờ `quality_gate` và artifact từ build. Cách thứ hai hữu ích khi có nhiều loại kiểm tra và muốn một điểm kiểm soát rõ ràng.

## 5. Phát hiện job được tham chiếu nhưng không được tạo

Một lỗi cấu hình thường gặp xuất hiện khi `needs` tham chiếu tới job chỉ được tạo trong một số điều kiện. Ví dụ:

```yaml
build_release:
  stage: package
  rules:
    - if: '$CI_COMMIT_TAG'
  script:
    - ./scripts/build-release.sh

deploy_staging:
  stage: deploy
  needs:
    - build_release
  rules:
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
  script:
    - ./scripts/deploy.sh staging
```

Trong pipeline của nhánh mặc định, `deploy_staging` có thể được tạo nhưng `build_release` không được tạo vì chỉ chạy trên tag. Khi đó pipeline có một dependency bắt buộc trỏ tới job không tồn tại và GitLab không thể tạo pipeline hợp lệ.

Có hai cách thiết kế, tùy ý nghĩa thực tế:

**Cách 1: Đồng bộ điều kiện.** Nếu deploy staging bắt buộc cần `build_release`, hãy để cả hai job được tạo trong cùng ngữ cảnh và bảo đảm điều kiện của producer phù hợp với consumer. Thường nên dùng một job build riêng cho nhánh mặc định và một job build release cho tag.

**Cách 2: Dùng needs:optional.** Chỉ dùng khi job phụ thuộc thực sự có thể vắng mặt và job consumer vẫn hợp lệ khi không có nó:

```yaml
deploy_preview:
  stage: deploy
  needs:
    - job: optional_security_report
      optional: true
  script:
    - ./scripts/deploy-preview.sh
```

Nếu `optional_security_report` được tạo, `deploy_preview` vẫn chờ job đó. Nếu nó không được tạo do `rules` hoặc điều kiện khác, dependency được bỏ qua. Nếu tất cả dependency đều optional và không có job nào được tạo, consumer có thể chạy như một job không có needs. Không dùng `optional: true` để che giấu việc thiếu một bước kiểm tra bắt buộc.

Khi nhiều job được tạo theo các `rules` khác nhau, hãy kiểm tra đồ thị cho từng nguồn pipeline: push, merge request, tag, schedule hoặc pipeline chạy thủ công. Một cấu hình có thể hợp lệ cho nhánh mặc định nhưng không hợp lệ cho merge request.

## 6. Phát hiện chu trình và tham chiếu stage không hợp lệ

Đồ thị phụ thuộc phải là DAG, tức đồ thị có hướng không có chu trình. Nếu A cần B, B cần C và C lại cần A, không có job nào có thể bắt đầu trước. GitLab phát hiện cấu hình phụ thuộc vòng và từ chối tạo pipeline.

Ví dụ minh họa một chu trình:

```yaml
job_a:
  stage: test
  needs: [job_b]
  script: echo A

job_b:
  stage: test
  needs: [job_c]
  script: echo B

job_c:
  stage: test
  needs: [job_a]
  script: echo C
```

Chu trình là `job_a` → `job_b` → `job_c` → `job_a`. Hãy loại bỏ một cạnh hoặc tách công việc thành các bước có thứ tự hợp lý. Không thể khắc phục chu trình bằng cách tăng số runner vì đây là lỗi logic của đồ thị.

`needs` dạng job chỉ được tham chiếu job trong cùng pipeline ở stage trước hoặc cùng stage. Một job không thể dùng `needs` để phụ thuộc vào job thuộc stage phía sau nó. Ví dụ job ở stage `test` không thể cần job ở stage `deploy`. Nếu cần nhận artifact từ pipeline của project khác, `needs:project` có thể tải artifact từ pipeline thành công gần nhất phù hợp; nó không chờ pipeline đó hoàn tất. Trong quan hệ pipeline cha-con, `needs:pipeline:job` có thể tải artifact từ job của pipeline cha hoặc pipeline con liên quan. Các cơ chế này có ngữ nghĩa khác với dependency job trong cùng pipeline.

Khi kiểm tra đồ thị, cần rà soát:

- Tên job trong `needs` có chính xác và tồn tại trong cấu hình sau khi include/merge không?
- Job được tham chiếu có nằm trong stage trước hoặc cùng stage không?
- Có chuỗi phụ thuộc nào quay trở lại job ban đầu không?
- Có job nào vô tình phụ thuộc vào job ở stage sau không?
- Các job có điều kiện `rules` có cùng xuất hiện trong pipeline hiện tại không?

## 7. Phát hiện xung đột và điểm không nhất quán

Ngoài chu trình và dependency không tồn tại, đồ thị có thể chứa các xung đột về ý nghĩa:

| Dấu hiệu | Rủi ro | Cách xử lý |
| --- | --- | --- |
| Deploy chỉ cần `build` nhưng bỏ qua test hoặc scan bắt buộc | Phát hành trước khi kiểm tra hoàn tất. | Thêm dependency bắt buộc hoặc quality gate tổng hợp. |
| Job khai báo `needs` nhưng vẫn khai báo `dependencies` | Cấu hình không hợp lệ theo quy tắc GitLab. | Dùng `needs:artifacts` để chọn artifact cần tải. |
| `needs` trỏ tới job bị loại bởi `rules` | Pipeline có thể không được tạo. | Đồng bộ rules hoặc dùng `optional: true` khi thật sự phù hợp. |
| Job dùng `needs: []` ngoài ý muốn | Job có thể chạy ngay, bỏ qua stage barrier. | Bỏ `needs: []` nếu job cần chờ stage trước. |
| Nhiều job song song tạo artifact cùng đường dẫn | Khi tải nhiều artifact, file có thể ghi đè lẫn nhau. | Dùng đường dẫn hoặc tên artifact riêng theo job/matrix. |
| `needs` chứa job không cung cấp artifact nhưng consumer cần file | Job chạy được nhưng thiếu đầu vào. | Bật `artifacts: true` và khai báo `artifacts.paths` ở producer. |
| Job consumer có rule rộng hơn producer bắt buộc | Một số pipeline có consumer mà không có producer. | Kiểm tra từng nguồn pipeline và đồng bộ điều kiện tạo job. |

Với job dùng `parallel`, một dependency đến job song song có thể khiến consumer phụ thuộc vào tất cả instance của job đó. Artifact từ các instance có thể được tải cùng lúc; nếu chúng ghi cùng một tên file hoặc thư mục, dữ liệu có thể ghi đè. Hãy dùng thư mục riêng theo shard hoặc matrix value, và chỉ phụ thuộc vào đúng instance nếu cấu hình hỗ trợ lựa chọn bằng `needs:parallel:matrix`.

## 8. Ví dụ pipeline có quality gate và luồng artifact rõ ràng

Ví dụ sau mô tả một ứng dụng Node.js. Hai bước kiểm tra chạy song song, build chờ cả hai, kiểm thử tích hợp nhận artifact build, và deploy staging chỉ chạy sau quality gate cùng kiểm thử tích hợp:

```yaml
stages:
  - verify
  - package
  - test
  - deploy

lint:
  stage: verify
  script:
    - npm ci
    - npm run lint

unit_test:
  stage: verify
  script:
    - npm ci
    - npm test

build:
  stage: package
  needs:
    - job: lint
      artifacts: false
    - job: unit_test
      artifacts: false
  script:
    - npm ci
    - npm run build
  artifacts:
    paths:
      - dist/
    expire_in: 1 week

integration_test:
  stage: test
  needs:
    - job: build
      artifacts: true
  script:
    - ./scripts/integration-test.sh dist/

quality_gate:
  stage: test
  needs:
    - job: lint
      artifacts: false
    - job: unit_test
      artifacts: false
  script:
    - ./scripts/quality-gate.sh

deploy_staging:
  stage: deploy
  needs:
    - job: build
      artifacts: true
    - job: integration_test
      artifacts: false
    - job: quality_gate
      artifacts: false
  script:
    - ./scripts/deploy.sh staging dist/
  environment:
    name: staging
```

Đồ thị có thể đọc như sau:

```mermaid
flowchart TD
    A[lint] --> C[build]
    B[unit_test] --> C
    A --> E[quality_gate]
    B --> E
    C --> D[integration_test]
    C --> F[deploy_staging]
    D --> F
    E --> F
```

`build` chỉ chờ lint và unit test. `integration_test` nhận artifact từ build. `quality_gate` tổng hợp kết quả của hai job kiểm tra. `deploy_staging` cần artifact từ build, đồng thời phải chờ cả integration test và quality gate. Vì vậy, deploy không thể chạy sớm chỉ vì build đã xong.

Ví dụ giả định các script và package đã có trong repository. Trong dự án thật, có thể tách cài dependency thành job hoặc dùng cache để tránh cài lặp; điều quan trọng là không để việc tối ưu làm mất các cạnh kiểm soát bắt buộc.

## 9. Quy trình kiểm tra đồ thị trước khi merge

Khi review thay đổi `.gitlab-ci.yml`, có thể kiểm tra theo trình tự sau:

1. **Xác định mục tiêu của mỗi job.** Viết ngắn gọn đầu vào, đầu ra và điều kiện hoàn tất của job.
2. **Vẽ các cạnh bắt buộc.** Với mỗi job, liệt kê những job phải hoàn tất trước khi nó chạy.
3. **Kiểm tra artifact.** Xác định job tạo file, đường dẫn artifact và job nào cần nhận file đó.
4. **Đối chiếu stage.** Bảo đảm dependency chỉ trỏ tới stage trước hoặc cùng stage; rà soát job có `needs: []`.
5. **Đối chiếu rules.** Kiểm tra job producer có thể bị loại khỏi pipeline trong khi consumer vẫn được tạo hay không.
6. **Tìm chu trình và cạnh thừa.** Xác định đường quay lại nút ban đầu, dependency trùng lặp hoặc dependency không phục vụ yêu cầu.
7. **Kiểm tra cấu hình bằng CI Lint.** Xác thực YAML và cấu hình sau hợp nhất trước khi chạy pipeline.
8. **Chạy thử theo từng nguồn pipeline.** Tối thiểu kiểm tra merge request, push nhánh mặc định và tag nếu cấu hình có các luồng đó.
9. **Đọc đồ thị pipeline thực tế.** Xác minh job được tạo, job bị bỏ qua, thời điểm bắt đầu và artifact được tải đúng như thiết kế.

Trong GitLab, dùng CI/CD → Editor hoặc CI Lint để validate cấu hình. Sau khi pipeline chạy, mở đồ thị pipeline để xem quan hệ job và trạng thái. CI Lint phát hiện lỗi cấu hình trước khi thực thi, nhưng không thay thế việc kiểm tra artifact thực tế, quyền runner, script hoặc các job được tạo theo điều kiện runtime.

## 10. Cách điều tra khi đồ thị có vấn đề

| Triệu chứng | Nguyên nhân thường gặp | Việc cần kiểm tra |
| --- | --- | --- |
| Pipeline không được tạo và báo job cần thiết không tồn tại | `needs` trỏ tới job bị loại bởi `rules`, `only` hoặc `except`. | So sánh điều kiện tạo producer và consumer; xem xét `needs:optional`. |
| Pipeline báo dependency cycle | Các cạnh tạo thành chu trình. | Lần theo `needs` của từng job, bỏ cạnh vòng hoặc tách bước. |
| Job chạy trước một kiểm tra bắt buộc | Job dùng DAG nhưng thiếu cạnh tới job kiểm tra. | Bổ sung dependency hoặc quality gate. |
| Job chạy nhưng báo thiếu file | Artifact không được tạo, không khai báo path hoặc không được tải. | Kiểm tra `artifacts.paths`, `needs:artifacts` và thời hạn lưu. |
| Job pending dù dependency đã xong | Không có runner phù hợp hoặc runner đang bận. | Kiểm tra runner, tags, giới hạn concurrency và trạng thái job. |
| Pipeline chạy khác giữa MR và branch | `workflow:rules`, `rules` hoặc include có điều kiện tạo đồ thị khác nhau. | So sánh nguồn pipeline, ref và danh sách job thực tế. |
| File artifact bị ghi đè | Nhiều job song song tạo file cùng đường dẫn. | Dùng đường dẫn riêng theo job hoặc shard. |

Khi sửa, chỉ thay đổi cạnh hoặc điều kiện liên quan tới nguyên nhân đã xác định. Sau đó chạy lại đúng loại pipeline gây lỗi và xác minh cả trạng thái job lẫn luồng artifact. Một pipeline thành công trên nhánh mặc định không chứng minh pipeline merge request hoặc tag cũng hợp lệ.

## 11. Nguyên tắc giữ đồ thị dễ hiểu

- Mỗi job nên có mục tiêu, đầu vào và đầu ra rõ ràng.
- Dùng stage để nhóm công việc theo giai đoạn lớn; dùng `needs` cho quan hệ phụ thuộc thực sự.
- Chỉ thêm cạnh khi consumer cần kết quả hoặc dữ liệu của producer.
- Đánh dấu `artifacts: false` khi chỉ cần chờ job và không cần tải file.
- Đồng bộ `rules` của producer và consumer; chỉ dùng `needs:optional` cho dependency có thể vắng mặt hợp lệ.
- Tránh chuỗi kế thừa hoặc đồ thị quá phức tạp; cân nhắc quality gate để gom các điều kiện phát hành.
- Không dùng cache thay cho artifact bắt buộc.
- Đặt tên và đường dẫn artifact riêng cho các job song song.
- Validate cấu hình và kiểm tra các loại pipeline mà repository thực sự sử dụng.

Khi xem pipeline như một đồ thị, nhóm phát triển có thể phát hiện sớm các cạnh còn thiếu, job không tồn tại, chu trình và xung đột giữa điều kiện tạo job với quan hệ phụ thuộc. Đồ thị được thiết kế rõ ràng giúp pipeline tận dụng chạy song song mà vẫn bảo đảm kiểm thử, đóng gói và triển khai theo đúng thứ tự cần thiết.
