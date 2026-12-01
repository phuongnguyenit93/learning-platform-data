# Giảm job không liên quan bằng quy tắc theo đường dẫn thay đổi

Trong một repository chứa nhiều ứng dụng hoặc nhiều thành phần, không phải mỗi thay đổi đều cần chạy toàn bộ pipeline. Một thay đổi chỉ nằm trong `frontend/` thường không cần build lại service Java ở `backend/`; ngược lại, sửa thư viện dùng chung có thể ảnh hưởng đến nhiều thành phần cùng lúc. GitLab CI/CD cho phép dùng `rules:changes` để chỉ tạo job khi các đường dẫn liên quan có thay đổi.

Lọc job theo đường dẫn giúp giảm thời gian chờ, tải cho runner và chi phí pipeline. Để không bỏ sót kiểm thử, nhóm cần xác định rõ quan hệ giữa thư mục, dependency dùng chung và job tương ứng; đồng thời hiểu GitLab so sánh thay đổi với mốc nào trong từng loại pipeline.

## 1. `rules:changes` dùng để làm gì?

`rules:changes` kiểm tra danh sách file thay đổi trong diff của pipeline. Nếu một hoặc nhiều pattern khớp, rule được xem là đúng và job có thể được thêm vào pipeline.

Ví dụ đơn giản:

```yaml
frontend_tests:
  stage: test
  image: node:22-alpine
  script:
    - cd frontend
    - npm ci
    - npm test
  rules:
    - changes:
        - frontend/**
        - package.json
        - package-lock.json
```

Job `frontend_tests` chỉ được chọn khi một trong các đường dẫn được liệt kê thay đổi. Các pattern trong cùng danh sách có quan hệ OR: chỉ cần một pattern khớp là điều kiện `changes` thỏa mãn.

`rules` được GitLab đánh giá khi tạo pipeline, trước khi Runner thực thi job. Vì vậy, `rules:changes` quyết định job có xuất hiện trong pipeline hay không; nó không kiểm tra file trong lúc script chạy và không tự động giới hạn những file mà job có thể đọc.

## 2. GitLab so sánh thay đổi với mốc nào?

Kết quả `rules:changes` phụ thuộc nguồn pipeline. Cùng một cấu hình có thể cho kết quả khác khi chạy merge request, push branch, tag hoặc schedule.

| Loại pipeline | Cách GitLab xác định thay đổi mặc định | Lưu ý |
|---|---|---|
| Merge request pipeline | So sánh thay đổi của source branch với target branch của merge request. | Phù hợp để chỉ chạy job liên quan đến phần diff của MR. |
| Pipeline do push lên branch | So sánh với commit trước đó trên branch. | Job phản ứng với thay đổi trong push hiện tại. |
| Push đầu tiên của branch mới | `rules:changes` có thể đánh giá là đúng cho mọi path. | Không có commit trước trên branch để làm mốc so sánh. |
| Pipeline tag | Không có push diff theo cách branch thông thường; `changes` có thể luôn đúng. | Nên kết hợp `if` theo nguồn pipeline hoặc dùng `compare_to`. |
| Schedule, web/manual, API hoặc pipeline không phát sinh từ push | Không có push event để so sánh; `changes` có thể luôn đúng. | Nếu không muốn chạy, giới hạn bằng `if: $CI_PIPELINE_SOURCE`. |

Đây là nguyên nhân phổ biến khiến job tưởng như chỉ chạy khi file đổi nhưng lại xuất hiện trong schedule hoặc pipeline tag. Khi dùng `rules:changes`, nên kết hợp với `if` để giới hạn đúng loại pipeline.

## 3. Kết hợp `if` và `changes` trong cùng một rule

Các điều kiện trong cùng một phần tử `rules` phải cùng đúng. Ví dụ, job chỉ chạy trong merge request pipeline và chỉ khi file frontend thay đổi:

```yaml
frontend_tests:
  stage: test
  script:
    - cd frontend
    - npm ci
    - npm test
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
      changes:
        paths:
          - frontend/**
          - package.json
          - package-lock.json
    - when: never
```

Ở rule đầu, cả `if` và `changes` phải thỏa mãn. Nếu pipeline không phải MR hoặc không có path nào khớp, rule đầu không khớp; rule cuối `when: never` ngăn job được thêm vào.

Các phần tử trong danh sách `rules` được xét theo thứ tự. GitLab dừng ở rule đầu tiên khớp và áp dụng thuộc tính của rule đó. Vì vậy, đặt rule rộng như `- when: always` ở đầu có thể khiến các rule `changes` phía sau không bao giờ được xét.

## 4. Dùng `paths` để liệt kê file và thư mục

Có thể viết danh sách trực tiếp sau `changes` hoặc dùng dạng mapping với `paths`:

```yaml
rules:
  - changes:
      paths:
        - frontend/**
        - shared/ui/**
        - package.json
        - package-lock.json
```

Các pattern được tính từ gốc repository. Một số cách viết thường gặp:

| Pattern | Ý nghĩa mong muốn |
|---|---|
| `frontend/**` | Các file và thư mục bên trong `frontend/`. |
| `frontend/**/*` | Các file ở mọi cấp bên trong `frontend/`. |
| `frontend/*.json` | Các file JSON ở ngay cấp `frontend/`. |
| `**/*.gradle` | Các file có đuôi `.gradle` ở nhiều cấp trong repository. |
| `pom.xml` | File `pom.xml` ở gốc repository. |
| `services/api/**` | Toàn bộ nội dung của service API. |

Nên dùng pattern rõ ràng, thống nhất và dễ review. Đừng giả định `frontend/` hoặc `frontend/*` bao phủ mọi cấp thư mục con; khi cần mọi cấp, dùng pattern recursive phù hợp như `frontend/**/*`.

Các pattern trong `changes` được GitLab xử lý theo quy tắc glob của nền tảng. Tránh đưa đường dẫn tuyệt đối của máy runner, dấu `./` hoặc đường dẫn ngoài repository. Nếu một file cấu hình gốc ảnh hưởng đến mọi thành phần, hãy liệt kê file đó trong các nhóm job liên quan hoặc tạo job kiểm tra cấu hình chung.

## 5. `compare_to` cho branch mới và mốc so sánh ổn định

Khi push đầu tiên lên branch mới, mặc định GitLab có thể xem mọi path là đã thay đổi vì không có commit trước trên branch. `rules:changes:compare_to` cho phép chỉ định ref làm mốc so sánh.

Ví dụ branch feature so sánh với branch mặc định `main`:

```yaml
frontend_tests:
  stage: test
  script:
    - cd frontend
    - npm ci
    - npm test
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
      changes:
        paths:
          - frontend/**
          - shared/ui/**
          - package.json
          - package-lock.json
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH != $CI_DEFAULT_BRANCH'
      changes:
        compare_to: 'refs/heads/main'
        paths:
          - frontend/**
          - shared/ui/**
          - package.json
          - package-lock.json
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
      changes:
        paths:
          - frontend/**
          - shared/ui/**
          - package.json
          - package-lock.json
    - when: never
```

Trong ví dụ, `main` là branch mặc định của repository. Hãy thay bằng ref thực tế nếu project dùng tên khác. MR pipeline so sánh với target branch theo ngữ cảnh MR; push lên feature branch so sánh với `main`; push lên chính `main` dùng so sánh mặc định với commit trước đó để tránh so sánh branch với chính nó.

GitLab hỗ trợ biến trong `compare_to` ở các phiên bản mới (từ GitLab 17.2). Nếu instance hỗ trợ, có thể dùng `refs/heads/$CI_DEFAULT_BRANCH` để không phải cố định tên `main`. Với phiên bản cũ hơn, dùng ref tĩnh phù hợp hoặc nâng cấp GitLab trước khi áp dụng cú pháp biến.

`compare_to` chỉ thay đổi mốc so sánh của `changes`; nó không tự tạo MR pipeline và cũng không thay thế việc giới hạn nguồn pipeline bằng `if`.

## 6. Thiết kế path rules cho monorepo

Trong monorepo, mỗi thành phần thường có một tập đường dẫn chính và một số dependency dùng chung. Ví dụ:

```text
repository/
├── .gitlab-ci.yml
├── frontend/
│   ├── src/
│   └── package.json
├── backend/
│   ├── src/
│   └── pom.xml
├── shared/
│   ├── ui/
│   └── server/
├── infra/
└── scripts/
```

Có thể lập ma trận path-to-job:

| Đường dẫn thay đổi | Job cần chạy |
|---|---|
| `frontend/**`, `shared/ui/**` | Lint, test và build frontend. |
| `backend/**`, `shared/server/**` | Compile, test và package backend. |
| `infra/**` | Kiểm tra cấu hình hạ tầng và policy liên quan. |
| `.gitlab-ci.yml`, `ci/**` | Kiểm tra cấu hình pipeline hoặc chạy các job xác minh chung. |
| `scripts/**` | Chạy test/lint cho script và những thành phần phụ thuộc script đó. |
| File lock hoặc cấu hình build ở gốc | Các thành phần sử dụng dependency hoặc build configuration đó. |

Đừng chỉ nhìn thư mục chứa file được sửa. Ví dụ `shared/ui/**` có thể ảnh hưởng đến frontend; `pom.xml` ở gốc có thể ảnh hưởng đến mọi module Maven. Cần đưa dependency dùng chung vào rules của tất cả job liên quan để không bỏ sót kiểm thử.

### Ví dụ job frontend và backend độc lập

```yaml
stages:
  - lint
  - test
  - build

frontend_lint:
  stage: lint
  image: node:22-alpine
  script:
    - cd frontend
    - npm ci
    - npm run lint
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
      changes:
        - frontend/**
        - shared/ui/**
        - package.json
        - package-lock.json
    - if: '$CI_PIPELINE_SOURCE == "push"'
      changes:
        - frontend/**
        - shared/ui/**
        - package.json
        - package-lock.json
    - when: never

frontend_tests:
  stage: test
  image: node:22-alpine
  script:
    - cd frontend
    - npm ci
    - npm test
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
      changes:
        - frontend/**
        - shared/ui/**
        - package.json
        - package-lock.json
    - if: '$CI_PIPELINE_SOURCE == "push"'
      changes:
        - frontend/**
        - shared/ui/**
        - package.json
        - package-lock.json
    - when: never

backend_tests:
  stage: test
  image: maven:3.9.9-eclipse-temurin-21
  script:
    - cd backend
    - mvn -B -ntp test
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
      changes:
        - backend/**
        - shared/server/**
        - pom.xml
    - if: '$CI_PIPELINE_SOURCE == "push"'
      changes:
        - backend/**
        - shared/server/**
        - pom.xml
    - when: never

frontend_build:
  stage: build
  image: node:22-alpine
  script:
    - cd frontend
    - npm ci
    - npm run build
  artifacts:
    paths:
      - frontend/dist/
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
      changes:
        - frontend/**
        - shared/ui/**
        - package.json
        - package-lock.json
    - if: '$CI_PIPELINE_SOURCE == "push"'
      changes:
        - frontend/**
        - shared/ui/**
        - package.json
        - package-lock.json
    - when: never
```

Đây là ví dụ khung. Trong project thật, hãy điều chỉnh thư mục làm việc, lockfile, toolchain và script theo cấu trúc repository. Nếu `package.json`/`package-lock.json` nằm trong `frontend/`, nên dùng đường dẫn `frontend/package.json` và `frontend/package-lock.json` thay vì path ở gốc như ví dụ rút gọn.

Ví dụ trên dùng so sánh mặc định cho push branch. Vì push đầu tiên của branch mới có thể khiến `changes` khớp mọi path, nếu cần tránh chạy tất cả job ở lần push đầu, hãy áp dụng `compare_to` như phần trước cho feature branch.

## 7. Xử lý file dùng chung và cấu hình gốc

Lọc job quá chặt có thể khiến thay đổi ảnh hưởng rộng không chạy đủ kiểm thử. Hãy lập danh sách dependency chung và đưa vào rules.

Ví dụ:

| File hoặc thư mục | Thành phần chịu ảnh hưởng |
|---|---|
| `shared/contracts/**` | Frontend, backend và contract tests. |
| `shared/ui/**` | Frontend và visual/component tests. |
| `shared/server/**` | Backend và integration tests. |
| `gradle/**`, `gradlew`, `settings.gradle*` | Các module Gradle liên quan. |
| `pom.xml`, `.mvn/**`, `mvnw` | Các module Maven liên quan. |
| `Dockerfile`, `.dockerignore` | Job build image của service sử dụng Dockerfile đó. |
| `.gitlab-ci.yml`, `ci/**` | Job kiểm tra cấu hình pipeline hoặc các job bị ảnh hưởng bởi template/script CI. |

Với file cấu hình ở gốc tác động đến mọi thành phần, có thể đưa nó vào mọi path list liên quan hoặc dùng một job kiểm tra chung. Nếu dùng cấu hình pipeline dùng chung từ `include`, thay đổi trong project template không nhất thiết xuất hiện như một path thay đổi trong repository consumer; cần quy trình versioning và nâng cấp template riêng.

## 8. Tránh lỗi `needs` khi job upstream bị bỏ qua

Khi lọc job bằng `rules:changes`, một job có thể không tồn tại trong pipeline. Nếu job khác khai báo `needs` bắt buộc đến job đã bị bỏ qua, GitLab có thể báo lỗi tạo pipeline vì dependency không tồn tại.

Ví dụ job tổng hợp cần chạy dù frontend build không được tạo:

```yaml
package_release:
  stage: build
  needs:
    - job: frontend_build
      optional: true
  script:
    - ./ci/package-release.sh
```

`needs:optional: true` cho phép pipeline được tạo khi `frontend_build` không xuất hiện. Nếu frontend build có mặt, job vẫn có thể đợi dependency theo cấu hình `needs`. Script tổng hợp phải xử lý trường hợp không có artifact frontend; optional dependency không tự tạo file đầu ra.

Nếu job downstream thực sự cần artifact của upstream, hãy thiết kế rules sao cho chúng cùng xuất hiện khi có thay đổi liên quan, hoặc dùng `needs:optional` cùng logic kiểm tra artifact rõ ràng. Không đặt optional chỉ để che một dependency bị thiếu mà không xử lý đầu ra tương ứng.

## 9. Kết hợp `rules:changes` với `workflow:rules`

`rules:changes` ở cấp job quyết định job nào được thêm vào pipeline. `workflow:rules` quyết định pipeline có được tạo hay không. Hai cấp này có vai trò khác nhau.

Ví dụ cho phép tạo pipeline khi có merge request hoặc khi push lên branch:

```yaml
workflow:
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH'
    - when: never
```

Sau đó, từng job dùng `rules:changes` để lọc đường dẫn. Nếu workflow loại bỏ MR pipeline, các job có rule theo `merge_request_event` cũng không có cơ hội chạy.

Trong repository có thể tạo đồng thời branch pipeline và MR pipeline cho cùng một lần push nếu không thiết kế `workflow:rules` phù hợp. Hãy xác định loại pipeline mà nhóm muốn dùng làm pipeline kiểm tra chính, rồi cấu hình workflow để tránh chạy trùng không cần thiết. Đừng loại bỏ MR pipeline chỉ để giảm số pipeline nếu quy trình yêu cầu kiểm tra trước khi merge.

## 10. `rules:changes` không thay thế quy tắc bảo vệ release

Path filter là cách tối ưu chi phí CI, không phải cơ chế phân quyền. Không dùng `changes` để quyết định ai được publish image hoặc deploy production. Các job phát hành vẫn cần điều kiện theo nguồn pipeline, protected branch/tag, protected environment và credential có scope phù hợp.

Ví dụ job deploy production cần cả ref được bảo vệ và đường dẫn triển khai thay đổi:

```yaml
deploy_production:
  stage: deploy
  environment:
    name: production
  rules:
    - if: '$CI_COMMIT_REF_PROTECTED == "true" && $CI_COMMIT_TAG'
      changes:
        - deploy/**
        - infra/production/**
      when: manual
    - when: never
  script:
    - ./ci/deploy-production.sh
```

Ví dụ này chỉ minh họa việc kết hợp điều kiện ref với path. Cần xác nhận ngữ cảnh diff của tag pipeline và cách GitLab đánh giá `changes` cho nguồn đó; với tag pipeline không có push diff branch thông thường, `changes` có thể luôn đúng. Vì vậy, không dựa vào `changes` để bảo vệ deploy. Điều kiện bảo mật phải nằm ở protected tag/environment và quyền credential; path filter chỉ là điều kiện tối ưu bổ sung.

## 11. Các giới hạn và hành vi cần lưu ý

- Một `rules:changes` có thể chứa nhiều pattern; GitLab giới hạn số pattern và số phép so khớp để bảo vệ hiệu năng. Nếu repository rất lớn, cần giữ danh sách path gọn và có chủ đích.
- Khi số lượng phép kiểm tra vượt ngưỡng của GitLab, các pattern có thể được xem là khớp để tránh bỏ sót job. Vì vậy, path filter không nên được coi là bảo đảm tuyệt đối rằng một job sẽ không chạy khi có quá nhiều thay đổi.
- Pattern được so sánh với đường dẫn trong repository, không phải đường dẫn trên filesystem runner.
- `rules` dừng ở rule đầu tiên khớp; thứ tự rule làm thay đổi kết quả.
- Biến do `script` tạo không thể được dùng để quyết định `rules:changes` vì rules được đánh giá trước khi job chạy.
- `rules:changes` không phân tích quan hệ dependency của mã nguồn. Nhóm phải tự duy trì mapping giữa path và job.
- Đổi tên hoặc di chuyển file có thể làm path filter khớp theo diff; hãy thử các trường hợp rename và delete.

## 12. Kiểm tra path rules trong merge request

Trước khi áp dụng rộng, hãy thử các nhóm thay đổi đại diện:

1. Chỉ sửa file trong `frontend/`: frontend jobs chạy, backend jobs được bỏ qua.
2. Chỉ sửa file trong `backend/`: backend jobs chạy, frontend jobs được bỏ qua.
3. Sửa `shared/ui/`: frontend jobs và các job phụ thuộc UI chạy.
4. Sửa `shared/contracts/`: mọi thành phần tiêu thụ contract chạy.
5. Chỉ sửa tài liệu: các job build/test ứng dụng không liên quan được bỏ qua, nếu nhóm không yêu cầu kiểm tra tài liệu riêng.
6. Sửa `.gitlab-ci.yml` hoặc script CI chung: job kiểm tra cấu hình liên quan chạy.
7. Tạo branch mới và push lần đầu: xác nhận hành vi mặc định hoặc `compare_to` đúng như thiết kế.
8. Tạo schedule/tag/web pipeline: xác nhận `if` giới hạn đúng nguồn và không kích hoạt job ngoài ý muốn.

Trong merge request, kiểm tra danh sách job thực tế trong pipeline graph và lý do job bị skipped. GitLab CI Lint có thể kiểm tra cú pháp và cấu hình được hợp nhất, nhưng cần chạy thử pipeline với các diff đại diện để xác nhận logic path filter.

## 13. Những lỗi thường gặp

| Triệu chứng | Nguyên nhân thường gặp | Cách xử lý |
|---|---|---|
| Mọi job đều chạy trong MR dù chỉ sửa một thư mục | Pattern quá rộng hoặc danh sách có file gốc luôn thay đổi. | Kiểm tra diff và thu hẹp pattern; giữ lại các dependency chung thực sự cần. |
| Job không chạy dù file đã sửa | Path sai, thiếu thư mục dùng chung hoặc rule trước đó đã khớp với `when: never`. | Kiểm tra path tương đối gốc repo và thứ tự `rules`. |
| Job chạy trong schedule/tag dù không có file thay đổi | `changes` không có push diff phù hợp nên đánh giá đúng. | Kết hợp với `if: $CI_PIPELINE_SOURCE` hoặc dùng `compare_to` phù hợp. |
| Push branch mới chạy toàn bộ job | Không có commit trước để so sánh. | Dùng `compare_to` tới branch mặc định cho feature branch. |
| Pipeline lỗi vì `needs` tới job bị bỏ qua | Upstream job bị loại bởi path rules nhưng dependency vẫn bắt buộc. | Đồng bộ rules hoặc dùng `needs:optional: true` và xử lý artifact vắng mặt. |
| MR pipeline không xuất hiện | `workflow:rules` hoặc cấu hình pipeline không cho phép `merge_request_event`. | Bổ sung điều kiện tạo MR pipeline phù hợp. |
| Sửa thư viện chung nhưng job consumer không chạy | Mapping path-to-component thiếu dependency dùng chung. | Bổ sung shared path vào rules của tất cả consumer. |
| Pipeline chạy trùng branch và MR | Workflow chưa loại bỏ nguồn pipeline trùng theo chính sách nhóm. | Thiết kế `workflow:rules` để chọn pipeline cần thiết. |

## 14. Ghi nhớ

`rules:changes` giúp GitLab chỉ tạo job khi đường dẫn liên quan thay đổi, rất hữu ích với monorepo có nhiều ứng dụng và thư viện dùng chung. Cần hiểu diff mặc định theo nguồn pipeline: MR so với target branch, branch push so với commit trước, còn tag/schedule và một số nguồn khác có thể khiến `changes` luôn đúng. Kết hợp `if` để giới hạn nguồn, dùng `compare_to` khi cần mốc ổn định, lập mapping đầy đủ cho shared dependencies và xử lý `needs` khi upstream job có thể bị bỏ qua. Path filter là tối ưu hiệu năng; quyền publish/deploy vẫn phải được bảo vệ bằng cơ chế ref, environment và credential riêng.
