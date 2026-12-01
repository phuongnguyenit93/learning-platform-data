# Dùng include:rules để nạp cấu hình có điều kiện

Một pipeline GitLab CI/CD có thể được chia thành nhiều file cấu hình để nhóm dễ bảo trì và tái sử dụng. Tuy nhiên, không phải pipeline nào cũng cần nạp mọi cấu hình. Dự án có frontend và backend có thể chỉ cần job frontend khi file frontend thay đổi; cấu hình triển khai chỉ cần thiết trên nhánh mặc định; cấu hình Docker chỉ có ý nghĩa khi repository có Dockerfile. `include:rules` cho phép GitLab quyết định có đưa từng file cấu hình vào pipeline hay không ngay khi phân tích cấu hình.

Bài học thuộc chương **Tái sử dụng cấu hình** của module **Thực hành thiết kế pipeline GitLab CI/CD bằng .gitlab-ci.yml**. Người học sẽ dùng `include:rules:if`, `include:rules:exists` và `include:rules:changes` để nạp file cấu hình theo nguồn pipeline, biến CI/CD, sự tồn tại của file và phạm vi thay đổi; đồng thời hiểu cách GitLab ghép các file include, giới hạn biến và cách kiểm tra cấu hình có điều kiện.

## 1. include:rules giải quyết vấn đề gì?

Từ khóa `include` cho phép tách cấu hình pipeline thành các file YAML nhỏ. File gốc .gitlab-ci.yml có thể nạp cấu hình từ cùng repository, project khác, URL bên ngoài, template GitLab hoặc CI/CD component. Với `include:local`, file phải nằm trong cùng repository và cùng branch/ref với file cấu hình đang chứa câu lệnh include; đường dẫn được tính từ thư mục gốc repository.

Nếu mọi file luôn được nạp, pipeline có thể chứa nhiều job không liên quan tới thay đổi hiện tại. `include:rules` giúp nạp file khi điều kiện phù hợp:

- Chỉ nạp cấu hình kiểm thử merge request khi pipeline có nguồn `merge_request_event`.
- Chỉ nạp cấu hình frontend khi file trong `frontend/` hoặc thư viện UI dùng chung thay đổi.
- Chỉ nạp cấu hình Docker khi repository có `Dockerfile`.
- Chỉ nạp cấu hình release khi pipeline chạy trên nhánh mặc định.
- Chỉ nạp template bảo mật từ project dùng chung khi project cần kiểm tra theo chính sách.

Điều kiện được đánh giá khi GitLab tạo pipeline và phân tích cấu hình. Các file được chọn sẽ được ghép vào cấu hình tổng thể trước khi job được lập lịch. Vì vậy, `include:rules` quyết định **file cấu hình nào được nạp**, không phải điều kiện chạy một lệnh trong lúc job đang thực thi.

## 2. Phân biệt workflow:rules, include:rules và rules của job

Ba lớp điều kiện có vai trò khác nhau:

| Cấu hình | Câu hỏi được trả lời | Phạm vi tác động |
|---|---|---|
| `workflow: rules` | Có tạo pipeline hay không? | Toàn bộ pipeline |
| `include:rules` | Có nạp file cấu hình này vào pipeline hay không? | Một mục include |
| `rules` trong job | Có đưa job này vào pipeline đã tạo hay không? | Một job |

Ví dụ, một pipeline chỉ được tạo cho branch và merge request. Khi pipeline đã được tạo, GitLab có thể nạp file cấu hình frontend nếu file frontend thay đổi. Trong file đó, job kiểm thử vẫn có thể có `rules` riêng để chọn đúng nguồn pipeline.

Nếu một file không được nạp, các job và cấu hình được định nghĩa trong file đó không tồn tại trong pipeline. Nếu file được nạp, từng job trong file vẫn có thể bị loại bởi job-level `rules`.

```mermaid
flowchart TD
    A[GitLab nhận sự kiện tạo pipeline] --> B{workflow:rules cho phép?}
    B -- Không --> C[Không tạo pipeline]
    B -- Có --> D[Đánh giá từng include]
    D --> E{include:rules khớp?}
    E -- Có --> F[Nạp và ghép file cấu hình]
    E -- Không --> G[Bỏ qua file include]
    F --> H[Đánh giá rules của từng job]
    G --> H
    H --> I[Đưa các job phù hợp vào pipeline]
```

Cần chọn đúng cấp điều kiện. Nếu mục tiêu là bỏ một nhóm job khi không có thay đổi frontend, có thể dùng job-level `rules:changes` trong file frontend. Nếu mục tiêu là không nạp cả cấu hình frontend, hãy dùng `include:rules:changes`.

## 3. Cú pháp cơ bản của include:rules

`include:rules` được đặt bên trong từng mục của danh sách `include`. Các loại điều kiện chính được hỗ trợ:

- `if`: đánh giá biểu thức biến CI/CD.
- `exists`: kiểm tra file hoặc đường dẫn có tồn tại trong repository hay không.
- `changes`: kiểm tra các file có thay đổi so với mốc so sánh hay không.

Ví dụ đơn giản:

```yaml
include:
  - local: '/ci/deploy.yml'
    rules:
      - if: '$CI_COMMIT_REF_NAME == "main"'
```

Trong ví dụ, GitLab chỉ nạp `/ci/deploy.yml` khi ref là `main`; thay `main` bằng tên nhánh mặc định của project. Các job trong file được nạp sẽ tham gia cấu hình tổng thể và tiếp tục chịu các điều kiện job-level `rules` nếu có.

Có thể khai báo nhiều rule:

```yaml
include:
  - local: '/ci/release.yml'
    rules:
      - if: '$CI_COMMIT_REF_NAME =~ /^v[0-9]+\.[0-9]+\.[0-9]+$/'
      - if: '$CI_COMMIT_REF_NAME == "main"'
```

Các rule trong danh sách được đánh giá theo thứ tự. Nếu một rule khớp, include được xử lý theo rule đó và GitLab dừng đánh giá các rule tiếp theo. Có thể hiểu các rule riêng biệt là những trường hợp thay thế nhau: tag hoặc nhánh mặc định đều có thể khiến file được nạp.

Trong một rule, nếu kết hợp nhiều điều kiện như `if`, `exists` và `changes`, tất cả điều kiện trong rule đó phải cùng khớp. Ví dụ:

```yaml
include:
  - local: '/ci/frontend.yml'
    rules:
      - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
        changes:
          - 'frontend/**/*'
          - 'packages/ui/**/*'
```

Ở đây pipeline phải là merge request pipeline **và** phải có thay đổi trong ít nhất một trong các đường dẫn được liệt kê. Nhiều đường dẫn trong một danh sách `changes` được hiểu theo quan hệ OR.

### when trong include:rules

Trên GitLab từ phiên bản 16.2, `include:rules` hỗ trợ `when: never` và `when: always`. Chúng cho phép diễn đạt trường hợp loại trừ hoặc luôn nạp khi rule được xét:

```yaml
include:
  - local: '/ci/experimental.yml'
    rules:
      - if: '$DISABLE_EXPERIMENTAL == "true"'
        when: never
      - if: '$CI_COMMIT_REF_NAME == "main"'
        when: always
```

Rule đầu tiên loại include khi biến `DISABLE_EXPERIMENTAL` bằng `true`. Nếu rule đầu không khớp, rule tiếp theo có thể nạp file trên nhánh mặc định. Vì quy tắc first-match dừng ở rule đầu tiên khớp, hãy đặt điều kiện loại trừ trước điều kiện cho phép rộng hơn.

Không dùng toàn bộ keyword của job-level `rules` trong include. `include:rules` chỉ hỗ trợ tập con được GitLab công bố; các thuộc tính dành cho job như `allow_failure`, `start_in` hoặc `needs` không phải điều kiện của một mục include.

## 4. Dùng include:rules:if theo biến CI/CD

`include:rules:if` phù hợp khi cấu hình phụ thuộc vào nguồn pipeline, branch, tag hoặc biến do project quản lý.

Ví dụ nạp cấu hình kiểm thử merge request và cấu hình phát hành:

```yaml
include:
  - local: '/ci/merge-request.yml'
    rules:
      - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'

  - local: '/ci/release.yml'
    rules:
      - if: '$CI_COMMIT_REF_NAME == "main"'

  - local: '/ci/tag-release.yml'
    rules:
      - if: '$CI_COMMIT_REF_NAME =~ /^v[0-9]+\.[0-9]+\.[0-9]+$/'
```

Kết quả:

- Pipeline merge request nạp `merge-request.yml`.
- Pipeline trên nhánh mặc định nạp `release.yml`.
- Pipeline được tạo từ tag nạp `tag-release.yml`.

Trong ví dụ, `main` là tên nhánh mặc định minh họa; thay bằng tên nhánh của project. Điều kiện tag dùng `CI_COMMIT_REF_NAME` và quy ước tag dạng `vMAJOR.MINOR.PATCH`, vì đây là biến ref được hỗ trợ trong ngữ cảnh include.

Một số biến có thể dùng trong `include`, bao gồm project/group/instance variables, một số predefined variables như `CI_PROJECT_*`, `CI_PIPELINE_SOURCE`, `CI_PIPELINE_TRIGGERED`, `CI_COMMIT_REF_NAME`, cùng trigger variables, scheduled pipeline variables và manual pipeline run variables.

Không phải mọi biến đều có sẵn ở giai đoạn này. Vì GitLab xử lý include trước khi tạo job:

- Không dùng biến khai báo bên trong job.
- Không dùng biến được tạo trong `script`.
- Không dùng biến từ dotenv report của job trước.
- Không dùng các biến khai báo trong global `variables` của chính file YAML làm đầu vào cho include.

Ví dụ sau không hoạt động như mong đợi:

```yaml
variables:
  INCLUDE_BACKEND: "true"

include:
  - local: '/ci/backend.yml'
    rules:
      - if: '$INCLUDE_BACKEND == "true"'
```

Biến global trong YAML chưa có trong môi trường xử lý include. Hãy dùng project/group/instance CI/CD variable được quản lý trong GitLab UI, trigger variable, predefined variable phù hợp hoặc một điều kiện có thể đánh giá ngay từ repository.

## 5. Dùng include:rules:exists theo cấu trúc repository

`include:rules:exists` giúp nạp cấu hình khi repository có một file hoặc thư mục nhất định. Cách này hữu ích với monorepo hoặc project có nhiều loại ứng dụng.

Ví dụ, chỉ nạp cấu hình Docker khi repository có Dockerfile:

```yaml
include:
  - local: '/ci/docker-build.yml'
    rules:
      - exists:
          - 'Dockerfile'
          - 'docker/Dockerfile'
```

Nếu ít nhất một đường dẫn tồn tại, rule khớp và file `/ci/docker-build.yml` được nạp. Các đường dẫn được xét tương đối với repository trong ngữ cảnh include.

Một ví dụ monorepo:

```yaml
include:
  - local: '/ci/frontend.yml'
    rules:
      - exists:
          - 'apps/web/package.json'

  - local: '/ci/backend.yml'
    rules:
      - exists:
          - 'services/api/go.mod'

  - local: '/ci/mobile.yml'
    rules:
      - exists:
          - 'apps/mobile/pubspec.yaml'
```

Mỗi cấu hình chỉ được nạp khi dấu hiệu của ứng dụng tương ứng có mặt trong repository. Cách này phù hợp khi các thư mục thành phần có vòng đời tương đối độc lập.

### Lưu ý về ngữ cảnh kiểm tra exists

Với `include:rules:exists`, GitLab kiểm tra file trong project và ref chứa câu lệnh `include`. Khi include lồng nhau hoặc file include đến từ project khác, project/ref dùng để kiểm tra có thể là project/ref của file cấu hình đang chứa include, không nhất thiết là project đang khởi chạy pipeline.

Điều này dễ gây nhầm lẫn. Ví dụ, .gitlab-ci.yml của project ứng dụng include một file từ project template. Nếu file template lại có include với `rules:exists`, GitLab có thể tìm file trong repository template. Nếu muốn kiểm tra repository khác, ở các phiên bản hỗ trợ `rules:exists:paths` và `rules:exists:project`, có thể chỉ rõ project và ref:

```yaml
include:
  - project: 'platform/ci-templates'
    ref: 'v2.4.0'
    file: '/templates/optional-backend.yml'
    rules:
      - exists:
          paths:
            - 'services/api/go.mod'
          project: 'platform/application'
          ref: 'main'
```

Mẫu trên minh họa việc chỉ rõ nơi GitLab tìm file. `rules:exists:paths` và `rules:exists:project` được giới thiệu ở GitLab 16.11 và khả dụng rộng rãi từ 17.0; hãy xác nhận phiên bản GitLab hỗ trợ các thuộc tính `paths`, `project` và `ref` trong `rules:exists` trước khi áp dụng. Không thể dùng `exists` để kiểm tra artifact do job tạo ra, vì include được đánh giá trước khi job chạy và artifact được tải.

## 6. Dùng include:rules:changes theo file được sửa

`include:rules:changes` nạp file cấu hình khi các đường dẫn liên quan thay đổi. Đây là cách thường dùng để giảm số job không cần thiết trong monorepo.

Ví dụ chỉ nạp cấu hình frontend khi có thay đổi trong frontend hoặc UI dùng chung:

```yaml
include:
  - local: '/ci/frontend.yml'
    rules:
      - changes:
          - 'frontend/**/*'
          - 'packages/ui/**/*'
          - 'package-lock.json'
```

Nếu file `frontend.yml` chỉ chứa các job frontend, những thay đổi ở backend không làm file này được nạp. Nếu thư viện dùng chung thay đổi và có thể ảnh hưởng frontend, đường dẫn `packages/ui/**/*` đảm bảo cấu hình frontend vẫn được nạp để kiểm thử.

Có thể kết hợp `if` và `changes`:

```yaml
include:
  - local: '/ci/backend.yml'
    rules:
      - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
        changes:
          - 'backend/**/*'
          - 'shared/database/**/*'
```

Cả hai điều kiện phải khớp: pipeline là merge request pipeline và thay đổi chạm vào backend hoặc thư viện database dùng chung.

### Mốc so sánh của changes

Cách GitLab xác định thay đổi phụ thuộc loại pipeline:

- Với merge request pipeline, GitLab so sánh thay đổi với nhánh đích của merge request.
- Với branch pipeline được tạo bởi push, GitLab so sánh với commit trước đó trên nhánh.
- Với tag pipeline, schedule hoặc pipeline không có sự kiện Git push tương ứng, `changes` có thể luôn khớp nếu không chỉ định mốc so sánh.
- Khi tạo branch mới, `changes` cũng có thể khớp vì không có commit trước đó để so sánh.

Nếu muốn dùng `changes` cho schedule hoặc pipeline không có push event, hãy chỉ định `compare_to` trong cấu trúc `changes:paths`:

```yaml
include:
  - local: '/ci/nightly-backend.yml'
    rules:
      - if: '$CI_PIPELINE_SOURCE == "schedule"'
        changes:
          paths:
            - 'backend/**/*'
          compare_to: 'refs/heads/main'
```

Trong ví dụ, GitLab so sánh đường dẫn backend của ref được pipeline chạy với `refs/heads/main`. Hãy chọn mốc phù hợp với quy trình. Nếu pipeline schedule chạy trên chính nhánh `main`, việc so sánh với `main` có thể không phát hiện thay đổi; cần chọn baseline thực sự có ý nghĩa.

`include:rules:changes` được hỗ trợ từ GitLab 16.4. `compare_to` giúp kiểm soát baseline nhưng cần cân nhắc với merged results pipeline và fork, vì ref dùng để so sánh có thể dẫn đến kết quả khác với dự kiến.

## 7. Ghép nhiều file cấu hình sau khi include

Khi một include được chọn, GitLab đọc file và ghép nội dung vào cấu hình tổng thể. Các file include được xử lý trước, sau đó cấu hình trong .gitlab-ci.yml gốc được ghép vào sau cùng, bất kể từ khóa `include` xuất hiện ở vị trí nào trong file.

Ví dụ:

```yaml
# .gitlab-ci.yml
include:
  - local: '/ci/common.yml'
  - local: '/ci/backend.yml'

stages:
  - verify
  - test

backend_tests:
  variables:
    TEST_MODE: "strict"
```

Giả sử `/ci/backend.yml` cũng định nghĩa job `backend_tests`. GitLab ghép hai định nghĩa theo quy tắc merge cấu hình. Định nghĩa ở file gốc có thể bổ sung hoặc ghi đè các khóa tương ứng trong cấu hình include.

Những điểm cần nhớ:

- Include được ghép theo thứ tự khai báo; file include sau có thể ghi đè cấu hình trùng từ file include trước.
- Cấu hình gốc .gitlab-ci.yml được ghép sau các file include và có mức ưu tiên cuối cùng khi có khóa trùng.
- Các mapping có thể được ghép sâu theo cấu trúc cấu hình.
- Không mặc định các danh sách như `script`, `rules`, `stages` sẽ được nối thêm; giá trị mảng có thể bị thay thế bởi định nghĩa sau.
- Trùng tên job có thể là cách chủ ý để tùy chỉnh template, nhưng cũng có thể gây ghi đè ngoài ý muốn.

Vì vậy, khi nhiều file định nghĩa cùng một job, hãy xem cấu hình đã được GitLab ghép lại thay vì chỉ đọc riêng một file. Dùng CI Lint hoặc Pipeline Editor để xem kết quả hợp nhất và phát hiện lỗi.

## 8. Ví dụ hoàn chỉnh: monorepo nạp cấu hình theo thành phần

Giả sử repository có cấu trúc:

```text
.
├── .gitlab-ci.yml
├── ci/
│   ├── common.yml
│   ├── frontend.yml
│   ├── backend.yml
│   ├── docker.yml
│   └── release.yml
├── frontend/
├── backend/
├── shared/
└── Dockerfile
```

File .gitlab-ci.yml ở gốc có thể nạp cấu hình như sau:

```yaml
include:
  # Các job dùng chung trong mọi pipeline được phép.
  - local: '/ci/common.yml'

  # Chỉ nạp frontend khi thay đổi phần frontend hoặc UI dùng chung.
  - local: '/ci/frontend.yml'
    rules:
      - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
        changes:
          - 'frontend/**/*'
          - 'shared/ui/**/*'

  # Chỉ nạp backend khi repository có mã nguồn backend.
  - local: '/ci/backend.yml'
    rules:
      - exists:
          - 'backend/go.mod'

  # Chỉ nạp job build container nếu có Dockerfile.
  - local: '/ci/docker.yml'
    rules:
      - exists:
          - 'Dockerfile'

  # Chỉ nạp quy trình release trên nhánh mặc định.
  - local: '/ci/release.yml'
    rules:
      - if: '$CI_COMMIT_REF_NAME == "main"'

stages:
  - verify
  - test
  - package
  - deploy
```

Trong cấu hình này, `common.yml` luôn được nạp. Các file còn lại phụ thuộc vào loại thay đổi, cấu trúc repository hoặc nhánh đang chạy.

Ví dụ file `ci/frontend.yml`:

```yaml
frontend_lint:
  stage: verify
  image: node:22-alpine
  script:
    - cd frontend
    - npm ci
    - npm run lint

frontend_tests:
  stage: test
  image: node:22-alpine
  script:
    - cd frontend
    - npm ci
    - npm test
```

Ví dụ file `ci/backend.yml`:

```yaml
backend_tests:
  stage: test
  image: golang:1.24-alpine
  script:
    - cd backend
    - go test ./...
```

Các ví dụ chỉ minh họa cấu trúc. Repository thật cần có đúng file include và lệnh phù hợp với ứng dụng. Nếu include không được nạp, job trong file đó không xuất hiện; nếu include được nạp nhưng job có rule riêng không khớp, job vẫn có thể bị loại.

## 9. Kết hợp include:rules với cấu hình dùng chung ở project khác

Nhiều nhóm lưu template CI/CD trong một project riêng để tái sử dụng giữa các ứng dụng. `include:project` cho phép nạp file từ project đó:

```yaml
include:
  - project: 'platform/ci-templates'
    ref: 'v3.2.1'
    file: '/security/dependency-scan.yml'
    rules:
      - if: '$CI_COMMIT_REF_NAME == "main"'
```

GitLab chỉ nạp template bảo mật trên nhánh mặc định. `project` xác định project chứa file; `ref` xác định branch, tag hoặc commit; `file` xác định đường dẫn file trong project template.

Hãy ưu tiên pin template bằng tag được bảo vệ hoặc commit SHA thay vì trỏ tới branch có thể thay đổi. Nếu template trên branch thay đổi, cùng một pipeline config của ứng dụng có thể nhận nội dung khác ở lần chạy sau. Pin version giúp thay đổi cấu hình có thể được review và tái lập.

Với `include:remote`, file được tải từ URL bên ngoài. Chỉ sử dụng nguồn đáng tin cậy. Trên GitLab từ phiên bản 17.9, `include:integrity` cho phép khai báo SHA-256 Base64 để GitLab xác minh nội dung file remote trước khi xử lý. Nếu nội dung tải về không khớp checksum, pipeline thất bại.

## 10. Lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Job không xuất hiện | Include không được nạp do rule không khớp | Kiểm tra `CI_PIPELINE_SOURCE`, biến điều kiện và đường dẫn |
| Include luôn được nạp dù không đổi file | Pipeline không có push event nên `changes` luôn khớp | Thêm `if` giới hạn nguồn hoặc dùng `compare_to` |
| Include theo exists không hoạt động | File nằm ở project/ref khác với ngữ cảnh GitLab đang kiểm tra | Kiểm tra project/ref chứa câu lệnh include và dùng exists paths/project/ref nếu cần |
| Biến trong `include:rules:if` rỗng | Dùng job/global YAML variable không khả dụng ở thời điểm include | Dùng predefined hoặc project/group/instance variable được hỗ trợ |
| Pipeline báo file include không tồn tại | Sai đường dẫn, sai ref hoặc file chưa được commit | Kiểm tra local path, project, ref và tên file |
| Job bị ghi đè | Nhiều file định nghĩa cùng tên job hoặc global keyword | Kiểm tra cấu hình hợp nhất và thứ tự include |
| Pipeline báo stage không tồn tại | File được nạp khai báo job dùng stage chưa có trong cấu hình cuối | Khai báo stage cần thiết ở cấu hình gốc hoặc file include |
| Thay đổi template làm pipeline khác trước | Include trỏ tới branch hoặc ref di động | Pin template bằng protected tag hoặc commit SHA |

Khi debug, kiểm tra theo thứ tự:

1. Pipeline có được `workflow:rules` cho phép hay không.
2. Giá trị thực tế của biến dùng trong include.
3. Rule `if`, `exists` hoặc `changes` nào khớp.
4. File có tồn tại tại project/ref và đường dẫn được khai báo hay không.
5. File đã được nạp có định nghĩa job/stage hợp lệ không.
6. Job-level `rules` có loại job sau khi include hay không.

Không in secret hoặc toàn bộ biến môi trường vào log chỉ để chẩn đoán. Có thể in các biến không nhạy cảm như `CI_PIPELINE_SOURCE`, `CI_COMMIT_REF_NAME` và `CI_PROJECT_PATH`.

## 11. Bài thực hành: nạp cấu hình theo điều kiện

Thực hiện trên project thử nghiệm hoặc nhánh riêng. Tạo các file cấu hình nhỏ để quan sát hành vi include.

**Bước 1 — Tạo file cấu hình dùng chung.**

Tạo `ci/common.yml` với một job kiểm tra đơn giản và include file này không có rules. Xác nhận job xuất hiện trong pipeline.

**Bước 2 — Thử include theo nguồn pipeline.**

Tạo `ci/merge-request.yml` với job kiểm tra merge request. Dùng `include:rules:if` chỉ nạp file khi `CI_PIPELINE_SOURCE` bằng `merge_request_event`. So sánh branch pipeline và merge request pipeline.

**Bước 3 — Thử include theo file tồn tại.**

Tạo `ci/docker.yml` và khai báo include với `exists: Dockerfile`. Chạy pipeline khi repository có Dockerfile, sau đó đổi tên file trong nhánh thử nghiệm và quan sát cấu hình được nạp.

**Bước 4 — Thử include theo thay đổi.**

Tạo `ci/frontend.yml`. Khai báo `changes` cho `frontend/**/*` và `shared/ui/**/*`. Tạo merge request với thay đổi frontend, sau đó thử thay đổi chỉ ở backend.

**Bước 5 — Kết hợp if và changes.**

Thêm điều kiện `CI_PIPELINE_SOURCE == "merge_request_event"` vào cùng rule với changes. Xác nhận cả điều kiện nguồn pipeline và đường dẫn thay đổi đều phải khớp.

**Bước 6 — Kiểm tra pipeline không có push event.**

Chạy schedule hoặc pipeline thủ công có sử dụng `changes`. Quan sát rằng điều kiện thay đổi có thể luôn khớp nếu không có baseline. Thử `compare_to` với ref phù hợp để so sánh.

**Bước 7 — Kiểm tra cấu hình đã ghép.**

Dùng CI Lint hoặc Pipeline Editor để xem cấu hình tổng thể. Kiểm tra stage, tên job trùng, biến và rule sau khi các file được nạp.

Khi hoàn thành, người học cần giải thích được:

1. `include:rules` khác job-level `rules` ở phạm vi tác động như thế nào?
2. `if`, `exists` và `changes` phù hợp với những trường hợp nào?
3. Vì sao không dùng biến được tạo trong job để quyết định include?
4. Vì sao `changes` có thể luôn khớp trong schedule hoặc tag pipeline?
5. GitLab kiểm tra `exists` trong project/ref nào khi include lồng nhau?
6. Cấu hình ở .gitlab-ci.yml gốc có ảnh hưởng thế nào khi trùng khóa với file include?
7. Vì sao nên pin ref khi nạp template từ project dùng chung?

## 12. Nguyên tắc thiết kế

Hãy tổ chức file cấu hình theo ranh giới có ý nghĩa của dự án: thành phần ứng dụng, loại pipeline hoặc môi trường. Dùng `include:rules:if` cho điều kiện về nguồn và biến, `include:rules:exists` cho cấu trúc repository, và `include:rules:changes` cho thay đổi file.

Giữ file gốc dễ đọc và tránh lặp logic. Đặt các stage cần thiết ở cấu hình tổng thể; dùng job-level rules để kiểm soát chi tiết từng job. Kiểm tra mốc so sánh của changes, ngữ cảnh project/ref của exists và danh sách biến có sẵn tại thời điểm include. Với template bên ngoài, pin version và review thay đổi trước khi áp dụng.

## 13. Kết luận

`include:rules` giúp GitLab nạp cấu hình có điều kiện khi tạo pipeline. Ba điều kiện chính là `if` theo biến CI/CD, `exists` theo file trong repository và `changes` theo các đường dẫn thay đổi. Có thể kết hợp nhiều điều kiện trong một rule để yêu cầu chúng cùng khớp.

Hãy phân biệt rõ `workflow:rules`, `include:rules` và job-level `rules`; mỗi lớp giải quyết một quyết định khác nhau. Khi nạp file từ nhiều project hoặc pipeline source, cần kiểm tra giới hạn biến, project/ref dùng để tìm file, mốc so sánh changes và quy tắc merge cấu hình. Cách tổ chức này giúp pipeline gọn, dễ tái sử dụng và chỉ mang theo những job thực sự cần thiết.

## Tài liệu tham khảo

- [GitLab Docs: Use CI/CD configuration from other files](https://docs.gitlab.com/ci/yaml/includes/)
- [GitLab Docs: CI/CD YAML syntax reference](https://docs.gitlab.com/ci/yaml/)
- [GitLab Docs: Specify when jobs run with rules](https://docs.gitlab.com/ci/jobs/job_rules/)

