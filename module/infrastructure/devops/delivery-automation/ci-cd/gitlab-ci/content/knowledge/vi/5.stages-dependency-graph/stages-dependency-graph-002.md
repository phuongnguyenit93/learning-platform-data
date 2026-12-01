# needs để thiết kế đồ thị phụ thuộc thay cho chờ toàn bộ stage

Bài học này thuộc module `DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI`. Module hướng dẫn thực hành thiết kế pipeline GitLab CI/CD bằng `.gitlab-ci.yml`, từ job, stage, rule và runner đến build, kiểm thử, đóng gói và triển khai. Người học cũng thực hành quản lý artifact, cache, secrets, merge request và môi trường phát hành để tự động hóa quy trình giao phần mềm an toàn.

Trong pipeline GitLab CI/CD, `stages` cung cấp thứ tự các chặng thực hiện. Theo cách chạy stage thông thường, GitLab đợi các job ở stage trước hoàn tất rồi mới bắt đầu stage tiếp theo. Cách tổ chức này dễ hiểu nhưng có thể khiến pipeline chờ lâu: một job kiểm thử chỉ cần kết quả build của một thành phần vẫn phải đợi các job không liên quan ở stage trước.

Keyword `needs` cho phép khai báo phụ thuộc trực tiếp giữa các job. GitLab dùng những quan hệ này để lập lịch theo đồ thị phụ thuộc (DAG — directed acyclic graph). Khi các job mà một job cần đã hoàn tất, job đó có thể bắt đầu ngay khi runner phù hợp sẵn sàng, dù những job khác ở stage trước vẫn đang chạy. Nhờ vậy, pipeline có thể tận dụng thời gian tốt hơn và thể hiện rõ job nào thực sự cần đầu ra của job nào.

Sau bài học, người học có thể mô tả khác biệt giữa lập lịch theo stage và DAG, khai báo `needs` dạng danh sách hoặc mapping, điều khiển artifact được tải từ job phụ thuộc, xử lý job phụ thuộc có điều kiện bằng `optional`, và thiết kế đồ thị không có chu trình.

## 1. Từ thứ tự stage đến đồ thị phụ thuộc

Giả sử pipeline có hai job build độc lập và hai job kiểm thử. `test-frontend` chỉ cần `build-frontend`; `test-api` chỉ cần `build-api`. Nếu chỉ dùng stage, hai job kiểm thử thường phải chờ cả hai job build kết thúc:

```yaml
stages:
  - build
  - test

build-frontend:
  stage: build
  script:
    - ./build-frontend.sh

build-api:
  stage: build
  script:
    - ./build-api.sh

test-frontend:
  stage: test
  script:
    - ./test-frontend.sh

test-api:
  stage: test
  script:
    - ./test-api.sh
```

Trong cách tổ chức này, `test-frontend` phải chờ `build-api` dù hai job không có quan hệ dữ liệu với nhau. Nếu build API mất nhiều thời gian, kết quả frontend đã sẵn sàng vẫn không được kiểm thử sớm.

Khai báo `needs` giúp diễn đạt phụ thuộc thực tế:

```yaml
stages:
  - build
  - test

build-frontend:
  stage: build
  script:
    - ./build-frontend.sh

build-api:
  stage: build
  script:
    - ./build-api.sh

test-frontend:
  stage: test
  needs: [build-frontend]
  script:
    - ./test-frontend.sh

test-api:
  stage: test
  needs: [build-api]
  script:
    - ./test-api.sh
```

Khi `build-frontend` hoàn tất, GitLab có thể đưa `test-frontend` vào hàng đợi ngay mà không cần chờ `build-api`. Tương tự, `test-api` chỉ cần chờ `build-api`. Các job vẫn cần runner phù hợp và tài nguyên thực thi; `needs` quyết định điều kiện phụ thuộc của job, không bảo đảm job bắt đầu tức thời.

```mermaid
flowchart TD
    subgraph StageBuild[Stage build]
        BF[build-frontend]
        BA[build-api]
    end
    subgraph StageTest[Stage test]
        TF[test-frontend]
        TA[test-api]
    end
    BF --> TF
    BA --> TA
```

Trong đồ thị này, mỗi mũi tên biểu diễn một quan hệ phụ thuộc. Các nhánh độc lập có thể tiến triển song song. Một job có nhiều phụ thuộc chỉ sẵn sàng khi tất cả job được liệt kê trong `needs` của nó đã đáp ứng điều kiện hoàn tất.

## 2. Khai báo `needs`

### Dạng danh sách tên job

Khi chỉ cần khai báo quan hệ phụ thuộc đơn giản, có thể dùng danh sách tên job:

```yaml
test-unit:
  stage: test
  needs:
    - build-app
    - prepare-test-data
  script:
    - ./run-unit-tests.sh
```

`test-unit` chỉ được đưa vào thực thi sau khi cả `build-app` và `prepare-test-data` hoàn tất theo quy tắc pipeline. Tên job trong `needs` phải khớp chính xác với tên job được khai báo trong cùng pipeline. Nếu một tên không tồn tại hoặc job đó không được tạo trong pipeline, cấu hình có thể khiến pipeline không được tạo; trường hợp phụ thuộc có điều kiện được xử lý bằng `optional` ở dạng mapping.

### Dạng mapping

Dạng mapping cho phép cấu hình thêm cách tải artifact hoặc tính tùy chọn của một phụ thuộc:

```yaml
test-unit:
  stage: test
  needs:
    - job: build-app
      artifacts: true
    - job: lint
      artifacts: false
  script:
    - ./run-unit-tests.sh
```

Trong ví dụ, job cần đợi cả `build-app` và `lint`. Artifact của `build-app` được tải về workspace của job kiểm thử; artifact của `lint` không được tải. Nếu không chỉ định `artifacts`, GitLab mặc định lấy artifact từ job được khai báo trong `needs` (`artifacts: true`).

Có thể dùng dạng danh sách tên job khi cấu hình đơn giản và dùng dạng mapping khi cần kiểm soát chi tiết:

| Cú pháp | Mục đích |
| --- | --- |
| `needs: [build-app, lint]` | Chờ các job được liệt kê; mặc định lấy artifact từ chúng |
| `needs: [{ job: build-app, artifacts: false }]` | Chờ job nhưng không tải artifact của job đó |
| `needs: [{ job: optional-build, optional: true }]` | Chỉ phụ thuộc nếu job tùy chọn thực sự có trong pipeline |

## 3. `needs` và luồng artifact

`needs` vừa xác định điều kiện lập lịch vừa có thể xác định nguồn artifact được tải về. Khi một job dùng `needs`, GitLab chỉ tải artifact từ những job được khai báo trong danh sách đó và có `artifacts: true`. Hành vi này khác với luồng stage thông thường, nơi job có thể nhận artifact từ các job ở stage trước theo cấu hình tải artifact mặc định.

Ví dụ, job build tạo thư mục `dist/`, còn job kiểm thử cần dùng chính đầu ra này:

```yaml
stages:
  - build
  - test
  - deploy

build-web:
  stage: build
  script:
    - npm ci
    - npm run build
  artifacts:
    paths:
      - dist/
    expire_in: 1 day

test-web:
  stage: test
  needs:
    - job: build-web
      artifacts: true
  script:
    - test -d dist
    - npm test

deploy-web:
  stage: deploy
  needs:
    - job: build-web
      artifacts: true
    - job: test-web
      artifacts: false
  script:
    - ./deploy.sh dist/
```

`test-web` chờ `build-web` và tải artifact `dist/`. `deploy-web` cần cả build và test hoàn tất, nhưng chỉ tải artifact từ `build-web`; job test chỉ đóng vai trò điều kiện phụ thuộc nên đặt `artifacts: false`. Như vậy, dữ liệu đầu ra cần thiết được chuyển rõ ràng và tránh tải artifact không cần thiết.

Nếu job không cần artifact của một phụ thuộc, nên ghi rõ `artifacts: false`. Việc này giúp người đọc hiểu job đang chờ kết quả nào và tránh tải tệp không cần thiết. Đường dẫn artifact phải được khai báo trong `artifacts:paths` của job tạo ra và được tính tương đối từ thư mục project.

Không dùng `dependencies` cùng với `needs` trong cùng một job. `needs` đã cung cấp cả quan hệ phụ thuộc và tùy chọn tải artifact cho những job được liệt kê. Nếu một job cần kiểm soát tải artifact theo cách truyền thống mà không dùng DAG, có thể dùng `dependencies` với mô hình stage phù hợp; khi chuyển sang `needs`, hãy chuyển lựa chọn artifact sang thuộc tính `artifacts` của từng mục `needs`.

## 4. Job bắt đầu ngay với `needs: []`

Một job có `needs: []` không phải chờ job nào khác. GitLab có thể lập lịch job này ngay khi pipeline được tạo, miễn là các điều kiện khác cho phép và có runner sẵn sàng.

```yaml
stages:
  - build
  - test

check-metadata:
  stage: test
  needs: []
  script:
    - ./scripts/check-metadata.sh

build-app:
  stage: build
  script:
    - ./build.sh

test-app:
  stage: test
  needs: [build-app]
  script:
    - ./test.sh
```

`check-metadata` có thể bắt đầu ngay dù được đặt trong stage `test`, vì nó không khai báo phụ thuộc. `test-app` vẫn chờ `build-app`. Cách này hữu ích cho các kiểm tra độc lập như xác thực metadata, kiểm tra chính sách hoặc phân tích cấu hình không cần sản phẩm build.

Không nên đặt `needs: []` cho một job chỉ để làm pipeline có vẻ chạy nhanh hơn nếu job thực tế cần đầu ra của job khác. Khi đó job có thể chạy trước khi dữ liệu cần thiết được tạo. Hãy khai báo đúng phụ thuộc để pipeline vừa nhanh vừa đúng.

## 5. Phụ thuộc có điều kiện với `optional`

Một số job chỉ được tạo trong một số pipeline, chẳng hạn job build tài liệu chỉ chạy khi biến `BUILD_DOCS` bật. Nếu job khác luôn khai báo `needs` đến job có điều kiện này, pipeline có thể lỗi khi job được tham chiếu không tồn tại.

Dùng `optional: true` để biểu thị rằng phụ thuộc đó có thể vắng mặt:

```yaml
stages:
  - build
  - test

variables:
  BUILD_DOCS: "false"

build-docs:
  stage: build
  rules:
    - if: '$BUILD_DOCS == "true"'
  script:
    - ./docs/build.sh
  artifacts:
    paths:
      - public/

test-docs:
  stage: test
  needs:
    - job: build-docs
      optional: true
      artifacts: true
  script:
    - ./docs/check.sh
```

Khi `build-docs` được tạo, `test-docs` chờ job đó và tải artifact. Khi `build-docs` không được tạo vì `rules`, GitLab bỏ qua phụ thuộc tùy chọn. Nếu tất cả mục `needs` đều là phụ thuộc tùy chọn và không job nào xuất hiện, danh sách phụ thuộc còn lại rỗng và job có thể bắt đầu như một job không có `needs`.

`optional: true` không có nghĩa job phụ thuộc được phép thất bại. Nó chỉ xử lý trường hợp job được tham chiếu không có trong pipeline. Nếu job tồn tại nhưng thất bại, các quy tắc trạng thái job và `when` vẫn quyết định job phụ thuộc có được chạy hay không.

## 6. Kết quả thất bại và điều kiện tiếp tục

Mặc định, job dùng `needs` chạy theo điều kiện thành công (`when: on_success`). Nếu một job phụ thuộc thất bại, job phía sau thường không được chạy. Điều này giữ cho pipeline tránh triển khai một sản phẩm chưa vượt qua các bước cần thiết.

Với job phụ thuộc có `allow_failure: true`, lỗi của job đó được xem là lỗi không chặn pipeline theo quy tắc `allow_failure`. Job downstream có thể tiếp tục khi những điều kiện phụ thuộc còn lại đáp ứng. Ví dụ, một job phân tích chất lượng không bắt buộc có thể được phép thất bại mà không chặn build hoặc test chính.

```yaml
stages:
  - build
  - test
  - package

build-app:
  stage: build
  script:
    - ./build.sh

quality-advisory:
  stage: test
  script:
    - ./quality/advisory-scan.sh
  allow_failure: true

package-app:
  stage: package
  needs:
    - build-app
    - quality-advisory
  script:
    - ./package.sh
```

Trong ví dụ, `package-app` chờ hai job kết thúc. Nếu `quality-advisory` thất bại nhưng được cho phép thất bại, lỗi đó không nhất thiết chặn package. Tuy nhiên, không nên dùng `allow_failure` cho kiểm tra bảo mật hoặc chất lượng bắt buộc nếu tổ chức yêu cầu phải sửa lỗi trước khi phát hành.

Job thủ công và các giá trị `when` cũng ảnh hưởng đến điều kiện thực thi. Khi thiết kế DAG có job manual, hãy xác định rõ job downstream phải chờ thao tác thủ công hay có thể tiếp tục khi job đó không được chạy. Đừng suy ra hành vi chỉ từ vị trí stage; hãy kiểm tra `when`, `allow_failure`, `rules` và quan hệ `needs` cùng nhau.

## 7. Stage vẫn có vai trò gì khi dùng DAG?

Khi có `needs`, `stages` vẫn hữu ích để nhóm job theo mục đích và cung cấp thứ tự mặc định cho các job không khai báo phụ thuộc. Các stage cũng giúp giao diện pipeline thể hiện quy trình theo các chặng như validate, build, test, package và deploy.

Điểm thay đổi là job có `needs` được lập lịch theo những phụ thuộc đã khai báo, nên có thể bắt đầu trước khi mọi job ở stage trước kết thúc. Một job không có `needs` vẫn theo thứ tự stage thông thường. Vì vậy, pipeline có thể kết hợp hai cách tổ chức: stage để phân nhóm, DAG để mô tả phụ thuộc chính xác.

Ví dụ đồ thị sau có một nhánh kiểm tra độc lập và hai nhánh build/test:

```mermaid
flowchart TD
    A[Pipeline created] --> B[validate-config: needs empty]
    A --> C[build-frontend]
    A --> D[build-api]
    C --> E[test-frontend]
    D --> F[test-api]
    E --> G[package-release]
    F --> G
    B --> G
```

`package-release` chỉ cần chờ các job đã khai báo là `test-frontend`, `test-api` và `validate-config`. Những job khác không nằm trên đường phụ thuộc của nó không cần tạo thêm một hàng rào chờ. Khi đồ thị lớn, nên vẽ sơ đồ trước khi viết YAML để kiểm tra các đường đi và các job thực sự cần nhau.

## 8. Phân biệt `needs`, `dependencies` và `stages`

Ba keyword thường bị nhầm vì đều ảnh hưởng đến quan hệ giữa các job, nhưng mỗi keyword giải quyết một vấn đề khác nhau:

| Thành phần | Vai trò chính | Tác động đến lập lịch |
| --- | --- | --- |
| `stages` | Nhóm job thành các chặng và xác định thứ tự stage mặc định | Job ở stage sau thường chờ stage trước hoàn tất nếu không dùng DAG để chỉ rõ phụ thuộc |
| `needs` | Khai báo job phụ thuộc trực tiếp và có thể chọn artifact cần tải | Tạo quan hệ DAG; job có thể chạy khi các phụ thuộc được đáp ứng |
| `dependencies` | Chọn artifact từ job ở stage trước trong mô hình tải artifact truyền thống | Không tạo quan hệ lập lịch mới |

Ví dụ, nếu `test-app` khai báo `dependencies: [build-app]`, điều đó điều khiển artifact được tải; nó không thay thế `needs` để cho phép job bỏ qua việc chờ toàn bộ stage trước. Nếu muốn vừa lập lịch theo DAG vừa chọn artifact, hãy dùng `needs` với `artifacts: true` hoặc `false` cho từng job phụ thuộc.

## 9. Thiết kế DAG rõ ràng và dễ bảo trì

Một DAG tốt phản ánh quan hệ dữ liệu và điều kiện thật sự giữa các job. Khi thiết kế, hãy thực hiện theo các bước:

1. Liệt kê đầu ra của từng job: binary, thư mục build, báo cáo test, image container hoặc gói phát hành.
2. Với mỗi job downstream, xác định đầu ra nào nó cần và job nào tạo ra đầu ra đó.
3. Khai báo `needs` chỉ cho các job thực sự cần thiết. Tránh thêm phụ thuộc chỉ vì hai job nằm ở hai stage liên tiếp.
4. Đặt `artifacts: true` khi cần nhận đầu ra; đặt `artifacts: false` khi chỉ cần đợi trạng thái của job.
5. Dùng `optional: true` khi job nguồn có thể không được tạo do `rules` hoặc điều kiện pipeline.
6. Kiểm tra các đường phụ thuộc có chu trình hay không. DAG phải là đồ thị có hướng không chu trình; một job không thể phụ thuộc ngược vào job đang cần chính nó hoàn tất.
7. Kiểm tra trạng thái thất bại, `allow_failure`, job manual và điều kiện `rules` để xác định pipeline có tiếp tục đúng mong đợi.

Không phải mọi job đều cần nhiều phụ thuộc. Một DAG càng ít cạnh không cần thiết thì càng dễ hiểu và có nhiều cơ hội chạy song song. Tuy nhiên, thiếu cạnh cũng nguy hiểm: nếu job deploy đọc artifact mà không khai báo job build là dependency, pipeline có thể không có tệp cần thiết hoặc chạy trước khi đầu ra sẵn sàng.

## 10. Chẩn đoán lỗi thường gặp

| Hiện tượng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| Pipeline không được tạo vì `needs` | Tên job sai hoặc job được tham chiếu không tồn tại trong pipeline hiện tại | Kiểm tra chính tả tên job và các `rules` tạo job |
| Job downstream vẫn chờ lâu | Nó còn phụ thuộc vào job chậm hoặc runner chưa có năng lực nhận job | Kiểm tra danh sách `needs`, trạng thái các job phụ thuộc và runner |
| Job chạy nhưng thiếu file build | Artifact không được khai báo hoặc mục `needs` đặt `artifacts: false` | Kiểm tra `artifacts:paths`, `needs:artifacts` và log tải artifact |
| Job tải quá nhiều tệp | Nhiều dependency không cần artifact vẫn để mặc định `artifacts: true` | Đặt `artifacts: false` cho dependency chỉ dùng để chờ |
| Job phụ thuộc tùy chọn làm pipeline lỗi | Job nguồn không được tạo bởi `rules`, nhưng dependency không có `optional: true` | Xác định job có thể vắng mặt và khai báo `optional` nếu đúng nghiệp vụ |
| Job downstream không chạy sau lỗi | Một dependency thất bại và điều kiện mặc định là `on_success` | Kiểm tra trạng thái dependency, `allow_failure` và `when` |
| Pipeline không tăng tốc dù đã thêm `needs` | Các dependency khai báo vẫn bao gồm mọi job chậm hoặc job cần thiết chưa được tách rõ | Rà soát đồ thị, loại bỏ cạnh không cần thiết nhưng giữ đủ phụ thuộc dữ liệu |

Khi xem một job đang chờ, hãy mở phần quan hệ phụ thuộc để xác định job nào đang giữ nó lại. Sau đó kiểm tra từng dependency đã hoàn tất chưa, artifact có được tạo và tải đúng không, và runner có sẵn sàng không. Cần tách nguyên nhân lập lịch khỏi nguyên nhân thực thi: `needs` có thể đã được đáp ứng nhưng job vẫn chờ runner.

## 11. Ghi nhớ

- `stages` nhóm job và cung cấp thứ tự thực hiện mặc định; `needs` mô tả phụ thuộc trực tiếp giữa các job.
- Job có `needs` có thể bắt đầu khi các dependency hoàn tất, không cần chờ mọi job ở stage trước.
- `needs: []` cho phép job không có dependency được lập lịch ngay khi pipeline được tạo và các điều kiện khác cho phép.
- Khi dùng `needs`, artifact chỉ được tải từ các job được liệt kê và cho phép tải; mặc định `artifacts` là `true`.
- `optional: true` xử lý dependency có thể không xuất hiện trong pipeline; nó không biến lỗi của job thành lỗi được bỏ qua.
- `dependencies` điều khiển tải artifact trong mô hình truyền thống, không thay thế DAG; không kết hợp `dependencies` với `needs` trong cùng job.
- Một DAG đúng phải phản ánh đủ phụ thuộc dữ liệu và không chứa chu trình.

Hãy thiết kế pipeline từ đầu ra và quan hệ cần thiết giữa các job. Khi mỗi cạnh trong DAG có lý do rõ ràng, GitLab có thể khởi chạy các nhánh độc lập sớm hơn, giảm thời gian chờ và giữ cho quy trình build, kiểm thử, đóng gói, triển khai dễ kiểm soát.
