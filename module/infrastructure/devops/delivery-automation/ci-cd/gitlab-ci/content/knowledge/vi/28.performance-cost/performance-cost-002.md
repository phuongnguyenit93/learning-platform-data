# Tối ưu DAG trước khi tăng tài nguyên máy chạy

Một pipeline chậm không nhất thiết có nghĩa runner thiếu CPU hoặc RAM. Nhiều pipeline mất thời gian vì job phải đợi cả một stage hoàn tất dù chỉ phụ thuộc vào một job cụ thể. Trong trường hợp đó, tăng số runner hoặc chọn máy lớn hơn có thể làm tăng chi phí mà không xử lý được thời gian chờ do cấu trúc pipeline.

GitLab CI/CD hỗ trợ mô hình **Directed Acyclic Graph (DAG)** thông qua keyword `needs`. DAG cho phép job bắt đầu ngay sau khi các prerequisite trực tiếp hoàn thành, kể cả khi những job khác ở stage trước vẫn đang chạy. Khi thiết kế đúng, pipeline giảm thời gian chờ, rút ngắn đường găng và sử dụng runner hiệu quả hơn.

Bài học thuộc chương **Hiệu năng và chi phí** của module **Thực hành thiết kế pipeline GitLab CI/CD bằng .gitlab-ci.yml**. Người học sẽ phân tích stage barrier, xác định critical path, chuyển các phụ thuộc thực sự thành DAG bằng `needs`, điều khiển artifact transfer, xử lý job tùy chọn bằng `needs:optional`, tổ chức fan-out/fan-in và đo hiệu quả trước khi tăng tài nguyên runner.

## 1. Vì sao stage có thể tạo ra thời gian chờ không cần thiết?

Trong pipeline cơ bản, GitLab chạy các job cùng stage song song nếu có runner khả dụng. Stage tiếp theo chỉ bắt đầu khi tất cả job ở các stage trước hoàn thành thành công.

Ví dụ, một repository có hai ứng dụng frontend và backend:

```yaml
stages:
  - build
  - test
  - deploy

build_frontend:
  stage: build
  script:
    - ./ci/build-frontend.sh

build_backend:
  stage: build
  script:
    - ./ci/build-backend.sh

test_frontend:
  stage: test
  script:
    - ./ci/test-frontend.sh

test_backend:
  stage: test
  script:
    - ./ci/test-backend.sh

deploy_frontend:
  stage: deploy
  script:
    - ./ci/deploy-frontend.sh

deploy_backend:
  stage: deploy
  script:
    - ./ci/deploy-backend.sh
```

Mặc dù frontend chỉ cần frontend build và frontend test, job deploy frontend vẫn phải đợi toàn bộ stage test hoàn tất. Nếu backend test kéo dài, frontend phải chờ dù không phụ thuộc vào kết quả backend.

```mermaid
flowchart TD
    subgraph B["Stage build"]
      BF[Build frontend]
      BB[Build backend]
    end
    subgraph T["Stage test"]
      TF[Test frontend]
      TB[Test backend]
    end
    subgraph D["Stage deploy"]
      DF[Deploy frontend]
      DB[Deploy backend]
    end
    BF --> TF
    BB --> TB
    TF --> DF
    TB --> DB
    TB -. stage barrier .-> DF
    TF -. stage barrier .-> DB
```

Hai đường công việc vốn độc lập bị ràng buộc bởi stage barrier. Pipeline vì vậy có thể có nhiều khoảng thời gian runner đã rảnh ở một nhánh nhưng job tiếp theo vẫn chưa được phép bắt đầu.

## 2. DAG và critical path

DAG là đồ thị có hướng không chứa chu trình. Trong pipeline, mỗi node đại diện một job; mỗi cạnh biểu thị một job cần kết quả hoặc trạng thái của job khác trước khi bắt đầu.

Thay vì quy định mọi job trong stage A phải xong trước khi stage B bắt đầu, DAG chỉ khai báo các phụ thuộc thực tế. Job có thể chạy ngay khi tất cả dependency của nó hoàn tất.

**Critical path (đường găng)** là đường phụ thuộc có tổng thời gian dài nhất trong đồ thị. Khi runner luôn sẵn sàng và không có thời gian chờ, thời gian hoàn tất pipeline bị chi phối bởi đường găng này.

Có thể ước lượng:

\[
T_{\text{pipeline}} \approx \max_{p \in \text{paths}} \sum_{j \in p} T_j
\]

Trong thực tế, thời gian còn chịu ảnh hưởng của queue, tải runner, clone source, tải image, truyền artifact và các dịch vụ bên ngoài. Vì vậy, công thức là mô hình để hiểu phụ thuộc, không phải cam kết thời gian chính xác.

### Ví dụ tính thời gian

Giả sử pipeline có các job với thời lượng trung bình sau:

| Job | Thời gian |
|---|---:|
| Lint | 2 phút |
| Security scan | 9 phút |
| Build frontend | 6 phút |
| Build backend | 18 phút |
| Test frontend | 8 phút |
| Test backend | 4 phút |
| Package release | 2 phút |
| Deploy | 3 phút |

Nếu tổ chức theo stage và tất cả job trong stage phải hoàn tất trước stage kế tiếp:

| Stage | Job lâu nhất trong stage | Thời gian stage |
|---|---|---:|
| Verify | Security scan (9), lint (2) | 9 phút |
| Build | Backend build (18), frontend build (6) | 18 phút |
| Test | Frontend test (8), backend test (4) | 8 phút |
| Package | Package release | 2 phút |
| Deploy | Deploy | 3 phút |
| **Tổng** | | **40 phút** |

Có thể tổ chức DAG để lint mở đường cho hai nhánh build, security scan chạy song song và package chỉ chờ những kết quả thật sự cần:

- Lint hoàn tất thì hai job build được bắt đầu.
- Frontend build xong thì frontend test bắt đầu.
- Backend build xong thì backend test bắt đầu.
- Security scan chạy độc lập cùng lúc với build/test.
- Package đợi cả hai test và security scan.
- Deploy đợi package.

Đường dài nhất là:

\[
2 + 18 + 4 + 2 + 3 = 29 \text{ phút}
\]

Đường security scan chỉ dài:

\[
9 + 2 + 3 = 14 \text{ phút}
\]

Đường frontend dài:

\[
2 + 6 + 8 + 2 + 3 = 21 \text{ phút}
\]

Trong điều kiện có đủ runner và không có thời gian chờ, DAG có thể hoàn tất sau khoảng 29 phút thay vì 40 phút. Lợi ích đến từ việc chồng lấp các công việc độc lập và loại bỏ thời gian đợi stage không cần thiết.

```mermaid
flowchart TD
    L[Lint<br/>2 phút] --> BF[Build frontend<br/>6 phút]
    L --> BB[Build backend<br/>18 phút]
    BF --> TF[Test frontend<br/>8 phút]
    BB --> TB[Test backend<br/>4 phút]
    S[Security scan<br/>9 phút] --> P[Package release<br/>2 phút]
    TF --> P
    TB --> P
    P --> D[Deploy<br/>3 phút]
```

DAG không làm cho từng job tự chạy nhanh hơn. Nó giảm thời gian pipeline bằng cách cho các nhánh độc lập tiến triển đồng thời và cho phép downstream bắt đầu sớm hơn.

## 3. Dùng needs để khai báo phụ thuộc trực tiếp

Keyword `needs` cho GitLab biết job cần chờ những job nào. Khi tất cả dependency được khai báo đã hoàn tất thành công, job có thể bắt đầu ngay cả khi job khác ở stage trước chưa xong.

Ví dụ:

```yaml
stages:
  - build
  - test
  - deploy

build_app:
  stage: build
  script:
    - ./ci/build.sh
  artifacts:
    paths:
      - dist/
    expire_in: 1 day

test_app:
  stage: test
  needs:
    - build_app
  script:
    - ./ci/test.sh dist/

deploy_app:
  stage: deploy
  needs:
    - test_app
  script:
    - ./ci/deploy.sh dist/
```

Trong ví dụ, test chỉ phụ thuộc build; deploy chỉ phụ thuộc test. GitLab có thể chạy test ngay sau build, không cần đợi các job build khác trong cùng pipeline hoàn tất.

Một job không khai báo `needs` vẫn tuân theo thứ tự stage thông thường. Có thể trộn job kiểu stage barrier và job kiểu DAG trong cùng một pipeline, nhưng nên giữ mô hình nhất quán để người đọc dễ hiểu.

### needs: [] để bắt đầu ngay

Khi job không cần kết quả của bất kỳ job nào khác, có thể khai báo `needs: []`. Job sẽ bắt đầu ngay khi pipeline được tạo, không đợi các stage trước.

Ví dụ:

```yaml
stages:
  - verify
  - build
  - test

lint_yaml:
  stage: verify
  needs: []
  script:
    - ./ci/lint-yaml.sh

dependency_audit:
  stage: verify
  needs: []
  script:
    - ./ci/audit-dependencies.sh

build_app:
  stage: build
  needs:
    - lint_yaml
  script:
    - ./ci/build.sh
```

`lint_yaml` và `dependency_audit` có thể bắt đầu ngay. `build_app` chỉ chờ `lint_yaml` vì đó là prerequisite được khai báo.

Chỉ dùng `needs: []` khi job thực sự độc lập với các kết quả trước đó. Không dùng nó để bỏ qua một kiểm tra bắt buộc hoặc để job deploy bắt đầu trước khi artifact và test đã sẵn sàng.

## 4. Chuyển một pipeline sang DAG theo từng bước

Không cần chuyển toàn bộ pipeline sang DAG cùng lúc. Có thể chọn một nhánh đang chờ lâu, xác định dependency trực tiếp rồi refactor từng phần.

Ví dụ dưới đây minh họa pipeline frontend/backend với security scan chạy song song:

```yaml
stages:
  - verify
  - build
  - test
  - package
  - deploy

lint:
  stage: verify
  image: alpine:3.21
  script:
    - ./ci/lint.sh

security_scan:
  stage: verify
  image: alpine:3.21
  needs: []
  script:
    - ./ci/security-scan.sh
  artifacts:
    when: always
    paths:
      - reports/security-summary.json
    expire_in: 1 week

build_frontend:
  stage: build
  image: node:22-alpine
  needs:
    - lint
  script:
    - ./ci/build-frontend.sh
  artifacts:
    paths:
      - frontend/dist/
    expire_in: 1 day

build_backend:
  stage: build
  image: golang:1.24-alpine
  needs:
    - lint
  script:
    - ./ci/build-backend.sh
  artifacts:
    paths:
      - backend/dist/
    expire_in: 1 day

test_frontend:
  stage: test
  image: node:22-alpine
  needs:
    - build_frontend
  script:
    - ./ci/test-frontend.sh frontend/dist/

test_backend:
  stage: test
  image: golang:1.24-alpine
  needs:
    - build_backend
  script:
    - ./ci/test-backend.sh backend/dist/

package_release:
  stage: package
  image: alpine:3.21
  needs:
    - job: build_frontend
      artifacts: true
    - job: build_backend
      artifacts: true
    - job: test_frontend
      artifacts: false
    - job: test_backend
      artifacts: false
    - job: security_scan
      artifacts: false
  script:
    - mkdir -p release
    - tar -czf release/application.tar.gz frontend/dist backend/dist
  artifacts:
    paths:
      - release/application.tar.gz
    expire_in: 1 week

deploy_production:
  stage: deploy
  image: alpine:3.21
  needs:
    - package_release
  script:
    - ./ci/deploy.sh release/application.tar.gz
  environment:
    name: production
```

Cách đọc đồ thị:

1. Lint và security scan bắt đầu độc lập.
2. Hai job build chờ lint, sau đó chạy song song.
3. Mỗi job test chỉ chờ artifact của thành phần tương ứng.
4. Package chờ hai test và security scan thành công.
5. Package tải trực tiếp artifact từ hai job build.
6. Deploy chỉ chờ package.

Trong cấu hình này, security scan không chặn thời điểm bắt đầu build hoặc test, nhưng vẫn là điều kiện bắt buộc trước package. Đây là cách chồng lấp kiểm tra độc lập mà vẫn giữ cổng kiểm soát trước khi tạo release.

Tên script và đường dẫn artifact trong ví dụ là quy ước minh họa. Repository thực tế cần bảo đảm script tạo đúng các thư mục mà job downstream sử dụng.

## 5. Kiểm soát artifact khi dùng needs

Khi job dùng `needs`, GitLab chỉ tải artifact từ các job được liệt kê trong `needs`. Mặc định, artifact từ mỗi dependency được tải về, tương đương `artifacts: true`.

Có hai trường hợp:

- Job cần file đầu ra của dependency: dùng `artifacts: true` hoặc bỏ thuộc tính này vì mặc định là true.
- Job chỉ cần biết dependency đã thành công: dùng `artifacts: false` để tránh tải file không cần thiết.

Ví dụ:

```yaml
package:
  stage: package
  needs:
    - job: build_frontend
      artifacts: true
    - job: build_backend
      artifacts: true
    - job: test_frontend
      artifacts: false
    - job: test_backend
      artifacts: false
  script:
    - ./ci/package.sh
```

Package nhận output từ hai job build và chỉ chờ trạng thái hai job test. Artifact của test không bị tải nếu package không cần chúng.

Một điểm dễ nhầm: artifact mà job test tải từ build không tự động được chuyển tiếp sang job package. Nếu package cần file build, hãy khai báo trực tiếp các job build trong `needs` của package.

Không nên kết hợp `needs` với keyword `dependencies` trong cùng một job. Dùng `needs:artifacts` để chỉ định artifact cần tải trong mô hình DAG.

Trong bài này, `needs` được dùng để khai báo dependency giữa các job trong cùng pipeline. `needs:project` dùng để tải artifact từ pipeline của project khác; `needs:pipeline` dùng để phản ánh trạng thái pipeline upstream. Hai dạng này không thay thế `needs:job` khi xây dựng DAG nội bộ.

### Phân biệt cache và artifact

| Cơ chế | Mục đích | Ví dụ |
|---|---|---|
| Cache | Tái sử dụng dữ liệu có thể tạo lại giữa các lần chạy | Package manager cache, dependency download |
| Artifact | Chuyển kết quả xác định từ job này sang job khác hoặc lưu báo cáo | Binary, bundle, test report, package |

Cache không nên được dùng làm kênh truyền kết quả build bắt buộc giữa hai job. Cache có thể bị thiếu hoặc bị thay thế; artifact thể hiện rõ job nguồn và kết quả cần được downstream sử dụng.

DAG có thể giảm thời gian chờ nhưng nếu mỗi job tải artifact lớn không cần thiết, thời gian truyền file có thể trở thành bottleneck mới. Hãy chỉ truyền những output mà downstream thực sự cần, giới hạn đường dẫn artifact và đặt thời gian lưu phù hợp.

## 6. Job tùy chọn và needs:optional

Khi job được tạo có điều kiện bằng `rules`, một job khác có thể tham chiếu tới job đó trong `needs`. Nếu job được tham chiếu không xuất hiện trong pipeline, GitLab có thể báo lỗi tạo pipeline:

```text
'deploy' job needs 'security_scan' job, but 'security_scan' does not exist in the pipeline.
```

Nếu dependency thực sự là tùy chọn, dùng `optional: true`:

```yaml
build_app:
  stage: build
  script:
    - ./ci/build.sh
  artifacts:
    paths:
      - dist/

test_app:
  stage: test
  needs:
    - build_app
  script:
    - ./ci/test.sh dist/

security_scan:
  stage: verify
  rules:
    - if: '$RUN_SECURITY_SCAN == "true"'
  script:
    - ./ci/security-scan.sh

package:
  stage: package
  needs:
    - job: build_app
      artifacts: true
    - job: test_app
      artifacts: false
    - job: security_scan
      optional: true
      artifacts: false
  script:
    - ./ci/package.sh
```

Khi `RUN_SECURITY_SCAN` là true, package đợi security scan hoàn thành. Khi biến không bật và job không được tạo, dependency optional được bỏ qua.

Nếu tất cả dependency của một job đều là optional và không job nào xuất hiện trong pipeline, job đó có thể bắt đầu ngay khi pipeline được tạo. Hãy giữ ít nhất một dependency bắt buộc nếu job cần chờ một prerequisite quan trọng.

Không đặt `optional: true` cho một kiểm tra bắt buộc như test chính hoặc approval gate. Nếu job đó không xuất hiện do cấu hình sai, pipeline vẫn có thể tiếp tục mà không có điều kiện kiểm soát mong muốn.

Một lựa chọn khác là điều chỉnh `rules` để job prerequisite và job downstream luôn được tạo cùng nhau. Cách này phù hợp khi cả hai job có cùng điều kiện chạy.

## 7. Fan-out, fan-in và parallel jobs

DAG thường có hai dạng cấu trúc:

- **Fan-out:** một job đầu vào mở ra nhiều job độc lập.
- **Fan-in:** nhiều nhánh hội tụ vào một job tổng hợp.

Ví dụ build một thư viện chung rồi chạy kiểm thử trên nhiều nền tảng:

```yaml
build_sdk:
  stage: build
  script:
    - ./ci/build-sdk.sh
  artifacts:
    paths:
      - dist/sdk/
    expire_in: 1 day

test_sdk_linux:
  stage: test
  needs:
    - build_sdk
  tags:
    - linux
  script:
    - ./ci/test-sdk.sh linux dist/sdk/

test_sdk_windows:
  stage: test
  needs:
    - build_sdk
  tags:
    - windows
  script:
    - ./ci/test-sdk.sh windows dist/sdk/

test_sdk_macos:
  stage: test
  needs:
    - build_sdk
  tags:
    - macos
  script:
    - ./ci/test-sdk.sh macos dist/sdk/

publish_sdk:
  stage: deploy
  needs:
    - test_sdk_linux
    - test_sdk_windows
    - test_sdk_macos
  script:
    - ./ci/publish-sdk.sh
```

Sau khi build hoàn tất, ba job test chạy độc lập. Publish đợi cả ba nhánh thành công.

Nếu một bộ test đơn lẻ quá lớn, có thể chia thành nhiều shard bằng `parallel`:

```yaml
test_suite:
  stage: test
  needs:
    - build_app
  parallel: 4
  script:
    - ./ci/test-shard.sh "$CI_NODE_INDEX" "$CI_NODE_TOTAL"
```

Script test phải phân chia tập test dựa trên `CI_NODE_INDEX` và `CI_NODE_TOTAL` để các shard không chạy lặp cùng toàn bộ bộ test. Nếu mỗi shard tạo artifact cùng tên, hãy dùng đường dẫn riêng theo index để tránh ghi đè khi artifact được tải cùng lúc.

Có thể dùng `parallel:matrix` để kiểm thử nhiều runtime hoặc cấu hình. Tuy nhiên, mỗi tổ hợp ma trận tạo thêm job; hãy chỉ giữ những tổ hợp có giá trị kiểm thử thực tế.

## 8. Đừng biến DAG thành quá nhiều job hoặc quá nhiều cạnh

DAG không đồng nghĩa với việc mọi job phải có một danh sách `needs` thật dài. Đồ thị quá phức tạp khó hiểu và tốn công bảo trì.

Các lỗi thiết kế thường gặp:

- **All-to-all dependency:** mỗi job downstream phụ thuộc tất cả job upstream dù không cần kết quả của chúng. Cách này tái tạo stage barrier dưới dạng DAG.
- **Thiếu dependency:** job package/deploy bắt đầu khi một kiểm tra bắt buộc chưa xong.
- **Dependency không tồn tại:** job có `rules` không được tạo nhưng job downstream vẫn khai báo `needs` bắt buộc.
- **Artifact transfer dư thừa:** downstream tải toàn bộ file từ dependency dù chỉ cần trạng thái.
- **Quá nhiều shard nhỏ:** thời gian khởi tạo runner, checkout và tải image lớn hơn thời gian thực thi test.
- **Không xét năng lực runner:** DAG cho phép nhiều job sẵn sàng cùng lúc nhưng runner không đủ concurrency; job chuyển sang pending và tổng thời gian không giảm.
- **Nhánh không hội tụ đúng:** một job release không chờ đủ test, scan hoặc package cần thiết.
- **Dùng cache làm artifact:** downstream nhận dữ liệu cũ hoặc không xác định khi cache bị cập nhật đồng thời.

Hãy khai báo cạnh theo dependency dữ liệu và điều kiện chất lượng thực tế. Nếu hai job không chia sẻ input/output và không có yêu cầu kiểm soát thứ tự, chúng thường có thể chạy độc lập.

## 9. DAG có giúp giảm chi phí runner không?

DAG thường giảm thời gian hoàn tất pipeline, nhưng không tự động giảm tổng thời gian runner được tính phí.

Cần phân biệt ba đại lượng:

| Chỉ số | Ý nghĩa |
|---|---|
| Pipeline wall-clock duration | Thời gian từ khi pipeline bắt đầu đến khi hoàn tất |
| Runner execution time | Tổng thời gian các runner thực thi job |
| Queue time | Thời gian job chờ runner hoặc chờ resource trước khi bắt đầu |

Ví dụ, stage pipeline chạy 40 phút với bốn job chạy lần lượt. DAG có thể hoàn tất trong 29 phút bằng cách chạy nhiều nhánh đồng thời. Thời gian runner cộng lại có thể gần như không đổi; thậm chí tăng nếu phát sinh thêm clone, image pull hoặc artifact download.

DAG giúp giảm chi phí khi nó loại bỏ công việc dư thừa, giảm thời gian runner chờ hoặc cho phép runner autoscale về sớm hơn. Nếu số job đồng thời tăng mạnh, chi phí compute phút có thể tăng dù feedback nhanh hơn.

Vì vậy, hãy đo đồng thời:

- Thời gian pipeline hoàn tất.
- Tổng runner execution time.
- Queue time theo job và theo tag runner.
- Số job chạy đồng thời và thời gian runner nhàn rỗi.
- CPU, memory, disk I/O và network trên runner.
- Dung lượng artifact, cache và container image được tải.

Nếu job chờ runner lâu, bottleneck có thể là năng lực runner. Nếu job đã chạy nhưng chờ một stage không liên quan, bottleneck nằm ở DAG. Nếu thời gian chủ yếu dành cho clone, image pull hoặc tải dependency, hãy tối ưu dữ liệu và môi trường trước khi tăng CPU/RAM.

## 10. Đo và tìm critical path trong GitLab

Trước khi sửa pipeline, hãy ghi lại baseline trong nhiều lần chạy đại diện. Một lần chạy nhanh hoặc chậm bất thường không đủ để kết luận.

### Các bước phân tích

1. Mở pipeline gần đây và ghi thời lượng từng job.
2. Xem job nào bắt đầu muộn dù dependency trực tiếp đã hoàn tất.
3. Mở **Full pipeline graph** và bật **Job dependencies** để xem các cạnh `needs`.
4. Xác định đường phụ thuộc dài nhất và job nào nằm trên critical path.
5. So sánh thời gian chờ với thời gian script thực thi.
6. Kiểm tra runner tags, concurrency, trạng thái pending và tài nguyên máy.
7. Kiểm tra thời gian tải source, container image, cache và artifact.
8. Thay đổi một nhóm dependency, sau đó đo lại bằng cùng loại pipeline.

GitLab Pipeline Insights và các biểu đồ thời lượng giúp theo dõi tổng thời gian và tỷ lệ job thất bại. Quản trị viên runner có thể bổ sung Prometheus Node Exporter hoặc metrics Kubernetes để quan sát CPU, memory, disk I/O và tài nguyên runner process.

### Bảng chẩn đoán nhanh

| Dấu hiệu | Bottleneck có thể | Hướng xử lý |
|---|---|---|
| Job ở stage sau chờ một job không liên quan | Stage barrier | Khai báo `needs` theo prerequisite trực tiếp |
| Job có dependency đã xong nhưng vẫn chưa chạy | Runner queue hoặc concurrency | Kiểm tra runner tags, capacity và autoscaling |
| Job chạy nhanh nhưng clone mất nhiều thời gian | Repository checkout | Xem Git strategy, depth, submodule và mạng |
| Mỗi job mất nhiều thời gian tải image | Container image lớn hoặc registry chậm | Dùng image gọn, registry gần runner, prebuilt tool image |
| Downstream tải artifact rất lớn | Artifact transfer dư thừa | Dùng `artifacts: false` cho dependency chỉ cần trạng thái; thu hẹp paths |
| Test cuối pipeline thường xuyên thất bại | Fail-fast đặt quá muộn | Đưa kiểm tra nhanh lên sớm và cho job độc lập chạy song song |
| CPU cao liên tục, job thực thi chậm | Thiếu compute hoặc job không tối ưu | Profile script trước, sau đó mới cân nhắc runner lớn hơn |
| Memory pressure hoặc job bị OOM | Thiếu RAM hoặc memory leak | Kiểm tra giới hạn container, profile và chia workload hợp lý |
| Disk I/O cao khi giải nén cache/artifact | Storage bottleneck | Giảm file thừa, tối ưu cache/artifact và loại bỏ bước giải nén lặp |

GitLab cũng khuyến nghị xem kích thước repository, tổng số stage/job, quan hệ phụ thuộc, build dependencies, container image và network latency khi phân tích pipeline. Đừng chỉ nhìn thời lượng job; hãy xem đồ thị dependency để tìm khoảng chờ trên critical path.

## 11. Quy trình tối ưu DAG trước khi tăng runner

Có thể áp dụng quy trình sau cho một pipeline đang chậm:

**Bước 1 — Xác định mục tiêu.**

Chọn mục tiêu đo được, ví dụ giảm p50 pipeline duration từ 40 xuống dưới 30 phút mà không làm tăng runner minutes quá 10%.

**Bước 2 — Thu thập baseline.**

Lấy thời gian pipeline, thời lượng job, queue time, runner execution time và số job đồng thời qua nhiều lần chạy.

**Bước 3 — Vẽ dependency thực tế.**

Với mỗi job, ghi input cần có, output tạo ra và prerequisite bắt buộc. Bỏ các cạnh chỉ tồn tại vì job nằm ở stage trước.

**Bước 4 — Tìm critical path.**

Tính tổng thời lượng trên các đường phụ thuộc. Ưu tiên tối ưu job hoặc cạnh nằm trên đường găng; tối ưu job ngoài critical path có thể không làm pipeline hoàn tất sớm hơn.

**Bước 5 — Refactor từng nhánh bằng needs.**

Dùng `needs` cho prerequisite trực tiếp, `needs: []` cho job độc lập và `needs:optional` cho dependency thực sự có điều kiện.

**Bước 6 — Kiểm soát artifact.**

Chỉ tải artifact cần thiết. Dùng artifact cho output của job và cache cho dependency có thể tái tạo.

**Bước 7 — Kiểm tra runner capacity.**

Sau khi DAG cho phép nhiều job chạy đồng thời, kiểm tra queue time và tài nguyên runner. Nếu queue time tăng mạnh, giới hạn concurrency hoặc điều chỉnh số shard trước khi tăng máy.

**Bước 8 — So sánh kết quả.**

So sánh p50/p90 pipeline duration, tổng runner minutes, queue time, artifact bytes và tỷ lệ thất bại. Giữ thay đổi nếu cải thiện đúng mục tiêu và không làm tăng chi phí ngoài dự kiến.

## 12. Bài thực hành: chuyển pipeline stage thành DAG

Thực hiện trên project thử nghiệm hoặc nhánh riêng.

**Bước 1 — Tạo pipeline stage cơ bản.**

Tạo job lint, security scan, build frontend/backend, test frontend/backend, package và deploy. Đặt chúng vào các stage verify, build, test, package và deploy.

**Bước 2 — Đo baseline.**

Chạy pipeline nhiều lần. Ghi lại thời lượng từng job, tổng thời gian, queue time và runner minutes. Xác định job dài nhất.

**Bước 3 — Vẽ đồ thị dependency.**

Ghi lại các cạnh thực sự cần thiết:

- Build frontend cần lint.
- Build backend cần lint.
- Test frontend cần build frontend.
- Test backend cần build backend.
- Package cần hai test và security scan.
- Deploy cần package.

**Bước 4 — Chuyển sang needs.**

Khai báo dependency trực tiếp cho từng job. Dùng `needs: []` cho security scan nếu scan có thể chạy độc lập trên source code. Giữ security scan là dependency bắt buộc của package.

**Bước 5 — Kiểm soát artifact.**

Cho build frontend/backend xuất artifact. Test tải artifact từ build tương ứng. Package tải trực tiếp artifact build và chỉ chờ trạng thái test/scan bằng `artifacts: false`.

**Bước 6 — Thử job tùy chọn.**

Tạo một scan bổ sung có `rules`. Thử cả hai trường hợp job được tạo và không được tạo. Dùng `needs:optional` nếu downstream thực sự có thể tiếp tục khi scan bổ sung không xuất hiện.

**Bước 7 — Xem Full pipeline graph.**

Bật Job dependencies và xác nhận các cạnh phản ánh đúng dependency. Kiểm tra frontend test có thể bắt đầu khi backend build vẫn đang chạy hay không.

**Bước 8 — Đo lại.**

So sánh thời gian hoàn tất pipeline, tổng runner time, queue time, số job đồng thời và dung lượng artifact với baseline.

**Bước 9 — Thử giới hạn concurrency.**

Giảm số shard hoặc điều chỉnh concurrency runner trong môi trường thử nghiệm. Quan sát khi nào DAG bị queue time chi phối và xác định mức song song phù hợp.

**Bước 10 — Viết khuyến nghị.**

Ghi rõ phần cải thiện đến từ bỏ stage barrier, phần còn bị critical path chi phối và phần cần tối ưu runner hoặc script.

Khi hoàn thành, người học cần giải thích được:

1. Vì sao stage-based pipeline tạo thời gian chờ giữa các job độc lập?
2. DAG khác stage barrier ở cách xác định thời điểm bắt đầu job như thế nào?
3. Critical path ảnh hưởng tổng thời gian pipeline ra sao?
4. Khi nào dùng `needs: []`?
5. Khi nào cần `needs:optional`?
6. Vì sao artifact từ job build phải được khai báo trực tiếp cho package nếu package cần file đó?
7. Vì sao `artifacts: false` có thể giảm thời gian tải và dung lượng truyền?
8. DAG có luôn làm giảm runner minutes không?
9. Khi nào queue time cho thấy cần tăng capacity runner?
10. Vì sao nên tối ưu critical path trước khi nâng CPU/RAM?

## 13. Nguyên tắc thiết kế

Hãy khai báo dependency theo dữ liệu và điều kiện thực tế. Giữ các job độc lập chạy song song, cho downstream bắt đầu khi prerequisite trực tiếp hoàn tất, và giữ các kiểm tra bắt buộc làm gate trước package/deploy. Dùng `needs:optional` chỉ cho job thật sự tùy chọn; truyền artifact có chọn lọc và không dùng cache làm kênh chuyển output bắt buộc.

Theo dõi critical path, queue time và runner utilization sau mỗi thay đổi. Nếu thời gian nằm ở stage barrier, refactor DAG. Nếu thời gian nằm trong script, profile và tối ưu công việc. Nếu job pending do thiếu runner, điều chỉnh concurrency hoặc capacity sau khi đã loại bỏ phụ thuộc dư thừa.

## 14. Kết luận

Tối ưu DAG giúp GitLab chạy job theo prerequisite trực tiếp thay vì buộc toàn bộ stage trước phải hoàn tất. Keyword `needs` cho phép các nhánh độc lập tiến triển song song, downstream bắt đầu sớm và critical path ngắn hơn. `needs: []` dành cho job độc lập; `needs:optional` xử lý dependency có thể không xuất hiện; `artifacts: false` tránh tải output không cần thiết.

DAG cải thiện thời gian phản hồi nhưng không tự động giảm tổng runner minutes. Cần đo wall-clock duration, queue time, runner execution time, critical path, artifact transfer và tài nguyên máy để chọn đúng giải pháp. Khi đồ thị đã gọn và phụ thuộc chính xác, dữ liệu đo sẽ cho biết có thật sự cần tăng CPU, RAM hoặc số runner hay không.

## Tài liệu tham khảo

- [GitLab Docs: Pipeline efficiency](https://docs.gitlab.com/ci/pipelines/pipeline_efficiency/)
- [GitLab Docs: Make jobs start earlier with needs](https://docs.gitlab.com/ci/yaml/needs/)
- [GitLab Docs: CI/CD YAML syntax reference](https://docs.gitlab.com/ci/yaml/)
- [GitLab Docs: Troubleshooting job artifacts](https://docs.gitlab.com/ci/jobs/job_artifacts_troubleshooting/)
- [GitLab Docs: Resource groups](https://docs.gitlab.com/ci/resource_groups/)
