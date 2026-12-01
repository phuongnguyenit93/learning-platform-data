# rules:exists và sự hiện diện của tệp cấu hình

Trong một repository, không phải dự án con nào cũng có cùng cấu trúc. Một dịch vụ có thể có `Dockerfile`, dịch vụ khác dùng `package.json`, còn một thư mục chỉ chứa tài liệu có thể không cần chạy job build. GitLab CI/CD cung cấp `rules:exists` để quyết định có tạo job hoặc nạp một tệp cấu hình hay không dựa trên sự hiện diện của tệp hoặc thư mục trong repository.

Trong module `DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI`, người học thiết kế pipeline bằng `.gitlab-ci.yml` để tự động hóa build, kiểm thử, đóng gói và triển khai. `rules:exists` giúp pipeline thích ứng với cấu trúc repository, đặc biệt trong monorepo hoặc khi một số cấu hình chỉ được bật cho những thành phần có tệp đánh dấu riêng.

## 1. `rules:exists` kiểm tra điều gì?

`rules:exists` kiểm tra xem một đường dẫn có tồn tại trong cây repository tại project và ref được chọn hay không. Nếu điều kiện khớp, GitLab có thể thêm job vào pipeline hoặc đưa một cấu hình được `include` vào cấu hình pipeline cuối cùng.

Ví dụ, chỉ chạy job đóng gói Docker khi repository có `Dockerfile` ở thư mục gốc:

```yaml
docker_build:
  stage: build
  rules:
    - exists:
        - Dockerfile
  script:
    - docker build -t "$CI_REGISTRY_IMAGE:$CI_COMMIT_SHA" .
```

Nếu commit hiện tại có tệp `Dockerfile`, job `docker_build` được thêm vào pipeline. Nếu tệp không tồn tại, rule không khớp và job không được thêm vào pipeline.

Điều kiện này được GitLab đánh giá khi tạo pipeline, trước khi GitLab Runner bắt đầu chạy job. Vì vậy, `rules:exists` phù hợp để kiểm tra cấu trúc mã nguồn đã commit, tệp cấu hình và marker file. Nó không kiểm tra được tệp do job trước tạo ra hoặc artifact được tải xuống trong lúc chạy job.

Có thể hình dung quá trình như sau:

```mermaid
flowchart TD
  A["Push hoặc sự kiện tạo pipeline"] --> B["GitLab đọc .gitlab-ci.yml"]
  B --> C["Đánh giá workflow và rules"]
  C --> D{"Đường dẫn cần kiểm tra có tồn tại?"}
  D -->|Có| E["Thêm job hoặc include cấu hình"]
  D -->|Không| F["Bỏ qua job hoặc include"]
  E --> G["GitLab tạo pipeline"]
  G --> H["Runner thực thi các job"]
```

Phân biệt hai khái niệm:

- **Tệp có trong repository:** GitLab nhìn thấy tệp tại commit/ref đang được kiểm tra.
- **Tệp có trên máy runner:** tệp xuất hiện trong workspace sau khi job bắt đầu chạy.

`rules:exists` làm việc với trường hợp thứ nhất. Một tệp được tạo trong `before_script`, `script`, cache hoặc artifact không thể làm cho rule đã đánh giá trước đó thay đổi kết quả.

## 2. Cú pháp và cách chỉ định đường dẫn

Có thể khai báo một hoặc nhiều đường dẫn trong một rule:

```yaml
rules:
  - exists:
      - Dockerfile
      - Containerfile
      - build/container.yml
```

Đường dẫn được tính tương đối từ thư mục gốc của project, tương ứng với `$CI_PROJECT_DIR`. Không dùng đường dẫn tuyệt đối trên máy runner như `C:\build\Dockerfile` hoặc `/home/runner/project/Dockerfile`. `rules:exists` không tìm kiếm file tùy ý ngoài repository.

Nếu một trong các đường dẫn được liệt kê tồn tại, điều kiện `exists` khớp. Nhiều đường dẫn trong cùng một `exists` được kết hợp theo logic **OR**:

```yaml
rules:
  - exists:
      - package.json
      - pnpm-lock.yaml
```

Rule trên khớp nếu có `package.json` hoặc `pnpm-lock.yaml`. Nó không yêu cầu cả hai tệp cùng tồn tại. Nếu nghiệp vụ đòi hỏi tất cả tệp phải có mặt, cần kiểm tra bổ sung trong script hoặc thiết kế điều kiện riêng; không diễn giải danh sách `exists` như phép AND.

### Đường dẫn chính xác và glob

Có thể kiểm tra một tệp chính xác hoặc dùng glob để tìm theo mẫu:

| Mẫu | Phạm vi tìm kiếm |
| --- | --- |
| `services/api/Dockerfile` | Đúng tệp Dockerfile trong dịch vụ API |
| `services/api/*` | Các mục trực tiếp trong thư mục API |
| `services/api/**/*` | Các tệp và thư mục con trong API |
| `**/Dockerfile` | Dockerfile ở thư mục gốc hoặc bất kỳ thư mục con nào |
| `services/*/package.json` | package.json trong các thư mục con trực tiếp của services |
| `services/api/**/*.{go,mod}` | Các tệp có phần mở rộng go hoặc mod trong API |

Các glob được GitLab xử lý bằng Ruby `File.fnmatch` với các cờ hỗ trợ phân tách đường dẫn, tệp ẩn và extended glob. `*` không vượt qua dấu phân cách thư mục; `**` có thể khớp nhiều cấp thư mục. Khi một mẫu bắt đầu bằng ký tự `*`, hãy đặt mẫu trong dấu nháy kép để YAML không diễn giải nó thành alias.

Ví dụ, kiểm tra một Dockerfile ở bất kỳ cấp nào:

```yaml
docker_build:
  rules:
    - exists:
        - "**/Dockerfile"
  script:
    - docker build -t "$CI_REGISTRY_IMAGE:$CI_COMMIT_SHA" .
```

### Kiểm tra thư mục

Từ GitLab 18.2, `rules:exists` hỗ trợ kiểm tra đường dẫn thư mục. Đường dẫn thư mục phải kết thúc bằng dấu gạch chéo xuôi:

```yaml
api_jobs:
  rules:
    - exists:
        - "services/api/"
  script:
    - ./services/api/ci/run.sh
```

Với GitLab trước 18.2, kiểm tra trực tiếp đường dẫn thư mục không được hỗ trợ. Có thể dùng glob để kiểm tra tệp bên trong thư mục, ví dụ `services/api/**/*`. Git không lưu thư mục rỗng; do đó, trong thực tế một thư mục được kiểm tra thường phải có ít nhất một tệp được commit.

### Dùng biến CI/CD trong đường dẫn

Đường dẫn có thể chứa CI/CD variables. Cách này hữu ích khi tên thư mục hoặc thành phần cần kiểm tra phụ thuộc vào biến:

```yaml
variables:
  SERVICE_PATH: "services/payment"

service_build:
  rules:
    - exists:
        - "$SERVICE_PATH/Dockerfile"
  script:
    - docker build -f "$SERVICE_PATH/Dockerfile" "$SERVICE_PATH"
```

GitLab mở rộng biến trong đường dẫn trước khi kiểm tra. Khi dùng biến, hãy xác nhận biến có giá trị ở thời điểm tạo pipeline và giá trị sau khi mở rộng tạo thành đường dẫn hợp lệ trong repository. Với cấu hình include, không phải mọi loại biến đều khả dụng; cần đối chiếu danh sách biến được hỗ trợ cho `include`.

## 3. Kết hợp `exists` với `if` và các rule khác

Có thể kết hợp nhiều điều kiện trong cùng một rule. Khi đó, các điều kiện trong rule phải cùng khớp. Ví dụ dưới đây chỉ thêm job nếu pipeline đến từ push và có Dockerfile:

```yaml
docker_build:
  rules:
    - if: '$CI_PIPELINE_SOURCE == "push"'
      exists:
        - Dockerfile
  script:
    - docker build -t "$CI_REGISTRY_IMAGE:$CI_COMMIT_SHA" .
```

Trong ví dụ này:

- `if` yêu cầu nguồn pipeline là push.
- `exists` yêu cầu tệp `Dockerfile` có mặt.
- Job chỉ được thêm khi cả hai điều kiện đều đúng.

Các rule trong danh sách được đánh giá từ trên xuống. Rule đầu tiên khớp sẽ quyết định job và GitLab dừng đánh giá các rule tiếp theo. Nếu không rule nào khớp, job không được thêm vào pipeline.

Có thể dùng marker file để tắt một job:

```yaml
api_test:
  rules:
    - exists:
        - ".ci/disable-api-tests"
      when: never
    - exists:
        - "services/api/package.json"
  script:
    - ./services/api/run-tests.sh
```

Nếu tệp `.ci/disable-api-tests` tồn tại, rule đầu tiên khớp và job bị loại. Nếu tệp marker không tồn tại, GitLab tiếp tục xét rule thứ hai; job chỉ được thêm nếu có `services/api/package.json`.

Cần phân biệt **nhiều đường dẫn trong một rule** và **nhiều rule riêng biệt**:

- Nhiều đường dẫn trong cùng `exists`: khớp khi có ít nhất một đường dẫn.
- Nhiều rule trong `rules`: được xét theo thứ tự; rule đầu tiên khớp quyết định kết quả.
- Nhiều keyword trong cùng rule, chẳng hạn `if` và `exists`: phải cùng khớp.

## 4. Dùng `rules:exists` ở cấp pipeline và include

`rules:exists` có thể được dùng trong job, trong `include:rules` và trong `workflow:rules`. Mỗi vị trí giải quyết một nhu cầu khác nhau.

### Chọn job

Đây là cách dùng phổ biến nhất: chỉ thêm job khi thành phần có tệp cấu hình cần thiết.

```yaml
lint_frontend:
  stage: test
  rules:
    - exists:
        - "frontend/package.json"
  script:
    - cd frontend
    - npm ci
    - npm run lint
```

### Chọn tệp cấu hình bằng include

Trong monorepo, có thể chia cấu hình CI/CD theo từng thành phần. Chỉ nạp cấu hình frontend khi repository có `frontend/package.json`:

```yaml
include:
  - local: "/ci/frontend.yml"
    rules:
      - exists:
          - "frontend/package.json"

  - local: "/ci/backend.yml"
    rules:
      - exists:
          - "backend/go.mod"
```

Khi điều kiện khớp, GitLab nạp cấu hình tương ứng rồi hợp nhất với cấu hình chính. Nếu không khớp, tệp include đó không được đưa vào pipeline. Với `include:local`, tệp cấu hình được nạp phải nằm trong cùng repository và branch với tệp chứa khai báo include.

Cách chia cấu hình này giúp mỗi thành phần quản lý job riêng, trong khi tệp gốc điều phối thành phần nào được kích hoạt. Cần bảo đảm các đường dẫn include tồn tại ở đúng ref; `rules:exists` kiểm tra marker hoặc tệp nguồn để quyết định nạp cấu hình, còn GitLab vẫn phải đọc được chính tệp cấu hình được include.

### Kiểm soát toàn bộ pipeline bằng workflow:rules

Nếu muốn pipeline chỉ được tạo khi repository có marker file, có thể dùng `exists` ở cấp workflow:

```yaml
workflow:
  rules:
    - exists:
        - ".ci/pipeline-enabled"
    - when: never

stages:
  - test

repository_checks:
  stage: test
  script:
    - ./scripts/verify.sh
```

Khi `.ci/pipeline-enabled` tồn tại, pipeline được tạo. Khi tệp không tồn tại, rule cuối `when: never` loại pipeline. Cấu hình này áp dụng cho toàn bộ pipeline, nên cần cân nhắc các nguồn pipeline mà dự án cần hỗ trợ trước khi dùng.

## 5. Project và ref được dùng để tìm tệp

Với job-level `rules:exists`, GitLab mặc định tìm tệp trong project và ref đang chạy pipeline. Điều này thường đúng với cấu hình đặt trong `.gitlab-ci.yml` của chính ứng dụng.

Khi dùng `include` từ một repository cấu hình dùng chung, ngữ cảnh tìm kiếm có thể thay đổi. Với `include:rules:exists`, GitLab tìm tệp trong project và ref của tệp đang chứa khai báo `include`. Nếu một template trong project khác khai báo nested include, GitLab mặc định tìm trong project/ref của template đó, không nhất thiết trong project ứng dụng đang chạy pipeline.

Ví dụ, ứng dụng `my-group/storefront` include một template từ `platform/ci-templates`. Bên trong template có một nested include kiểm tra `services/api/package.json`. Nếu không chỉ định project/ref, GitLab tìm tệp trong repository chứa template. Khi muốn kiểm tra repository ứng dụng, khai báo `project` và `ref` trong rule của nested include.

Trong `.gitlab-ci.yml` của ứng dụng:

```yaml
include:
  - project: "platform/ci-templates"
    ref: "v2"
    file: "/templates/monorepo.yml"
```

Trong `/templates/monorepo.yml` của project `platform/ci-templates`:

```yaml
include:
  - project: "platform/ci-templates"
    ref: "v2"
    file: "/templates/api-jobs.yml"
    rules:
      - exists:
          paths:
            - "services/api/package.json"
          project: "my-group/storefront"
          ref: "main"
```

Trong cấu hình trên:

- `paths` là các đường dẫn cần kiểm tra.
- `project` là project chứa các tệp cần kiểm tra, viết đầy đủ namespace/group.
- `ref` là branch, tag hoặc commit SHA dùng để tìm tệp. Nếu bỏ qua, GitLab dùng HEAD của project được chỉ định.

`rules:exists:paths` tương đương với cách viết `exists` dạng danh sách thông thường. Cặp `project` và `ref` giúp làm rõ repository và phiên bản nguồn khi cấu hình CI/CD được tái sử dụng giữa nhiều dự án.

Các trường `exists:paths` và `exists:project` được giới thiệu trong GitLab 16.11 dưới feature flag và được cung cấp chính thức từ GitLab 17.0. Nếu dùng instance cũ hơn, kiểm tra phiên bản và cú pháp được hỗ trợ trước khi áp dụng.

## 6. Giới hạn và lưu ý hiệu năng

GitLab giới hạn số lần kiểm tra để việc đánh giá rule không làm chậm quá trình tạo pipeline:

- Mỗi phần `rules:exists` có tối đa 50 đường dẫn hoặc mẫu.
- GitLab thực hiện tối đa 50.000 lần kiểm tra đối với đường dẫn/mẫu exists. Khi vượt ngưỡng, các rule dùng glob có thể được giả định là khớp để giới hạn chi phí tìm kiếm.
- Nếu có nhiều glob trong một rule, ngân sách kiểm tra được chia cho số glob. Ví dụ, 5 glob chia ngưỡng thành 10.000 lần kiểm tra cho mỗi glob.
- Danh sách `exists` dùng logic OR; chỉ cần một đường dẫn khớp là điều kiện đúng.

Điều này đặc biệt quan trọng với monorepo lớn. Một glob quá rộng như `**/*` có thể khiến job được thêm vào gần như mọi pipeline; ở repository rất lớn, ngưỡng kiểm tra còn có thể làm glob được giả định là khớp. Hãy ưu tiên đường dẫn chính xác hoặc glob giới hạn vào một thành phần, ví dụ `services/payment/**/*`, thay vì quét toàn bộ repository.

Một số giới hạn khác cần nhớ:

- `rules:exists` chỉ đọc repository tree tại project/ref được chọn; không kiểm tra artifact hoặc tệp sinh ra trong job.
- Đường dẫn phải tương đối với root của repository, không dùng đường dẫn tuyệt đối của runner.
- Để kiểm tra thư mục, đường dẫn phải kết thúc bằng `/` và yêu cầu GitLab 18.2 trở lên.
- Glob được xử lý theo quy tắc của Ruby `File.fnmatch`, không phải theo cú pháp wildcard của shell.
- Với include từ project khác, phải xác định rõ project/ref dùng để kiểm tra nếu template không nên tự kiểm tra repository của nó.

### Biểu thức chính quy cho đường dẫn (GitLab 19.2 trở lên)

Từ GitLab 19.2, `rules:exists` có thể dùng `regexp` để tìm tệp bằng Ruby regular expression thay vì glob:

```yaml
go_tests:
  rules:
    - exists:
        regexp: '\A.*\.go\z'
  script:
    - go test ./...
```

Ví dụ trên khớp đường dẫn kết thúc bằng `.go` ở bất kỳ thư mục nào. `regexp` và `paths` loại trừ lẫn nhau; chỉ dùng một trong hai trong mỗi khối `exists`. Biểu thức có giới hạn 255 ký tự sau khi mở rộng biến. GitLab dùng Ruby regex engine và áp dụng giới hạn thời gian đánh giá; nếu repository có hơn 50.000 tệp, rule regexp được đánh giá là true mà không chạy so khớp trên toàn bộ danh sách.

Khi cần tương thích với các phiên bản GitLab cũ hơn, dùng glob `**/*.go` thay vì `regexp`. Với regex, nên neo mẫu bằng `\A` và `\z` khi cần khớp toàn bộ đường dẫn, thay vì `^` và `$`.

## 7. Ví dụ thực tế: monorepo có API, frontend và worker

Giả sử một repository có cấu trúc:

```text
.
├── frontend/
│   └── package.json
├── services/
│   ├── api/
│   │   ├── go.mod
│   │   └── Dockerfile
│   └── worker/
│       └── pyproject.toml
├── ci/
│   ├── frontend.yml
│   ├── api.yml
│   └── worker.yml
└── .gitlab-ci.yml
```

Tệp `.gitlab-ci.yml` có thể nạp cấu hình theo thành phần:

```yaml
include:
  - local: "/ci/frontend.yml"
    rules:
      - exists:
          - "frontend/package.json"

  - local: "/ci/api.yml"
    rules:
      - exists:
          - "services/api/go.mod"
          - "services/api/Dockerfile"

  - local: "/ci/worker.yml"
    rules:
      - exists:
          - "services/worker/pyproject.toml"

stages:
  - verify
  - build
```

Ở đây, cấu hình frontend được nạp khi có `frontend/package.json`. Cấu hình API được nạp nếu có `go.mod` hoặc `Dockerfile`; vì hai đường dẫn ở cùng một `exists`, chỉ cần một tệp xuất hiện là điều kiện khớp. Cấu hình worker được nạp khi có `pyproject.toml`.

Trong `ci/api.yml`, có thể tiếp tục chọn job cụ thể theo sự hiện diện của Dockerfile:

```yaml
api_unit_test:
  stage: verify
  rules:
    - exists:
        - "services/api/go.mod"
  script:
    - cd services/api
    - go test ./...

api_container_build:
  stage: build
  rules:
    - exists:
        - "services/api/Dockerfile"
  script:
    - docker build -f services/api/Dockerfile -t "$CI_REGISTRY_IMAGE/api:$CI_COMMIT_SHA" .
```

Nếu API chỉ có mã Go mà chưa có Dockerfile, unit test vẫn chạy nhưng job build container không được thêm. Khi Dockerfile được commit, pipeline tiếp theo tự động đưa job build container vào.

Ví dụ này cho thấy `include:rules:exists` chọn cấu hình cấp thành phần, còn job-level `rules:exists` chọn tác vụ bên trong thành phần đó. Có thể dùng cả hai lớp để tránh tạo job không liên quan đến phần mã nguồn đang có.

## 8. Chẩn đoán khi job hoặc cấu hình không được thêm

Khi một job không xuất hiện hoặc một tệp cấu hình không được include, kiểm tra lần lượt:

1. **Xác nhận đường dẫn trong repository.** Mở đúng branch/tag/commit đang chạy pipeline và kiểm tra tên tệp, chữ hoa/chữ thường, dấu gạch chéo và thư mục.
2. **Xác nhận đường dẫn tương đối.** Với job-level exists, đường dẫn bắt đầu từ root của project chạy pipeline; không dùng đường dẫn trên máy runner.
3. **Kiểm tra glob.** Xác nhận `*` và `**` có phạm vi mong muốn; đặt dấu nháy kép cho mẫu bắt đầu bằng wildcard.
4. **Kiểm tra logic OR.** Nếu liệt kê nhiều đường dẫn, chỉ cần một đường dẫn tồn tại là rule khớp. Đừng giả định tất cả đều phải có.
5. **Đọc thứ tự rules.** Một rule phía trên có thể khớp trước, đặc biệt khi dùng `when: never`.
6. **Kiểm tra kết hợp điều kiện.** Nếu rule có cả `if` và `exists`, mọi điều kiện trong cùng rule phải khớp.
7. **Xác định project/ref tìm kiếm.** Với nested include hoặc template từ project khác, kiểm tra file chứa khai báo include và cân nhắc chỉ định `exists:project` cùng `exists:ref`.
8. **Kiểm tra phiên bản GitLab.** Directory path cần GitLab 18.2 trở lên; `exists:regexp` cần GitLab 19.2 trở lên; `exists:project/ref` chính thức từ 17.0.
9. **Kiểm tra giới hạn glob.** Trong repository lớn, glob rộng có thể vượt ngân sách kiểm tra và được giả định là khớp.
10. **Dùng CI Lint và Pipeline Editor.** Kiểm tra cấu trúc YAML, cách GitLab hợp nhất include và rule nào làm job được thêm hoặc bị bỏ qua.

Một cách debug hiệu quả là kiểm tra một tệp cụ thể trước, ví dụ `services/api/go.mod`, sau đó mới chuyển sang glob. Khi một đường dẫn chính xác hoạt động nhưng glob không hoạt động như mong đợi, thu hẹp mẫu và thử từng cấp thư mục. Không dùng một glob toàn repository để thay thế cho việc xác định rõ thành phần cần kiểm tra.

## 9. Checklist thiết kế rules:exists

- [ ] Đường dẫn được tính từ root của đúng repository.
- [ ] Tệp hoặc thư mục cần kiểm tra đã được commit vào ref được đánh giá.
- [ ] Mẫu glob có phạm vi đủ hẹp và dùng dấu nháy YAML phù hợp.
- [ ] Đã hiểu nhiều đường dẫn trong một `exists` là logic OR.
- [ ] Nếu cần nhiều điều kiện đồng thời, đã kết hợp `if` và `exists` trong cùng rule.
- [ ] Đã kiểm tra thứ tự rule và các trường hợp `when: never`.
- [ ] Đã xác định đúng project/ref khi dùng nested include hoặc template dùng chung.
- [ ] Không dựa vào `rules:exists` để kiểm tra artifact hoặc file tạo ra trong job.
- [ ] Đã kiểm tra giới hạn 50 đường dẫn và ngân sách 50.000 lần kiểm tra.
- [ ] Đã xác nhận phiên bản GitLab hỗ trợ cú pháp directory path, project/ref hoặc regexp nếu có sử dụng.
- [ ] Đã kiểm tra cấu hình bằng CI Lint hoặc Pipeline Editor và thử trên branch có/không có tệp mục tiêu.

## 10. Tài liệu tham khảo

- [CI/CD YAML syntax reference — rules:exists](https://docs.gitlab.com/ci/yaml/) — cú pháp, glob, giới hạn số lần kiểm tra, project/ref và regexp.
- [Use CI/CD configuration from other files](https://docs.gitlab.com/ci/yaml/includes/) — include có điều kiện, ngữ cảnh tìm kiếm của nested include và cách chỉ định project/ref.
- [Specify when jobs run with rules](https://docs.gitlab.com/ci/jobs/job_rules/) — cách đánh giá job rules, thứ tự rule và ví dụ kiểm tra sự hiện diện của tệp.
- [CI Lint](https://docs.gitlab.com/ci/yaml/lint/) — kiểm tra cấu trúc và tính hợp lệ của cấu hình CI/CD.

