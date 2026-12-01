# Giảm thời gian checkout bằng chiến lược Git phù hợp

Trong module **DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI**, người học thực hành thiết kế pipeline GitLab CI/CD bằng `.gitlab-ci.yml`, từ job, stage, rule và runner đến build, kiểm thử, đóng gói và triển khai. Trước khi script của job bắt đầu, GitLab Runner cần chuẩn bị thư mục làm việc và lấy mã nguồn ở đúng commit của pipeline. Với repository lớn, nhiều submodule hoặc nhiều file Git LFS, bước này có thể chiếm phần đáng kể thời gian pipeline.

Giảm thời gian checkout không chỉ là giảm số commit tải về. Cần chọn chiến lược clone/fetch theo loại runner, chỉ lấy lịch sử cần thiết, tránh tải submodule hoặc LFS không dùng, và cân nhắc sparse checkout/partial clone cho monorepo. Bài học này hướng dẫn cách đo thời gian lấy mã nguồn và chọn cấu hình phù hợp cho từng job.

Sau bài học, người học có thể:

- Xác định các thành phần tạo nên thời gian checkout.
- Phân biệt `GIT_STRATEGY` gồm `clone`, `fetch`, `none` và `empty`.
- Chọn `GIT_DEPTH` theo nhu cầu của build, test, merge request và release jobs.
- Tránh lỗi do shallow clone khi cần Git history, tags hoặc merge base.
- Giảm chi phí lấy submodule và Git LFS objects.
- Phân biệt sparse checkout với partial clone.
- Dùng các biến GitLab Runner như `GIT_SUBMODULE_DEPTH`, `GIT_LFS_PULL_FLAGS` và `GIT_CLONE_EXTRA_FLAGS` đúng điều kiện.
- Giữ tính cô lập, sạch và tái lập của workspace trong khi tối ưu.

## 1. Thời gian checkout gồm những gì?

Trong log của job, phần lấy mã nguồn thường xuất hiện với thông báo `Getting source from Git repository`. Thời gian thực tế có thể gồm nhiều công đoạn:

1. Chuẩn bị build directory và worktree.
2. Clone repository hoặc tái sử dụng worktree có sẵn.
3. Fetch commit, refs và Git objects từ remote.
4. Checkout commit của pipeline vào working tree.
5. Làm sạch file còn lại từ job trước.
6. Khởi tạo và cập nhật submodules.
7. Tải Git LFS objects.
8. Giải nén object và ghi hàng nghìn hoặc hàng triệu file xuống filesystem.

Mỗi công đoạn có nút thắt khác nhau. Repository có history dài có thể tốn băng thông tải packfile; monorepo có nhiều file nhỏ có thể chậm do thao tác filesystem; submodule có thể tạo nhiều kết nối mạng; LFS có thể tải các file media lớn. Chỉ thay `GIT_DEPTH` sẽ không giải quyết được mọi trường hợp.

## 2. Đo trước khi tối ưu

Trước tiên, hãy lấy baseline từ nhiều pipeline cùng loại. Ghi lại thời gian job bắt đầu, thời gian phần `Getting source from Git repository`, thời gian restore cache/artifact và thời gian script. So sánh các lần chạy trên cùng loại runner và cùng commit hoặc kích thước repository gần tương đương.

Trong job, có thể ghi thêm một số thông tin chẩn đoán:

```yaml
checkout_diagnostics:
  stage: test
  script:
    - echo "strategy=$GIT_STRATEGY depth=$GIT_DEPTH"
    - git rev-parse --short HEAD
    - git rev-parse --is-shallow-repository
    - git count-objects -vH
    - du -sh .git . 2>/dev/null || true
```

Các lệnh này chạy sau khi Runner đã checkout, nên giúp quan sát trạng thái repository chứ không đo riêng thời gian checkout. Muốn đo riêng, dùng thời gian trong job log và so sánh nhiều lần chạy.

Hãy phân biệt:

- **Runner queue time:** job chờ runner nhận việc.
- **Source preparation time:** Git fetch/clone/checkout, submodule và LFS.
- **Cache/artifact time:** tải dependency cache hoặc artifact.
- **Build time:** biên dịch, kiểm thử và đóng gói.

Nếu thời gian lớn nằm ở cache hoặc build, thay đổi Git strategy sẽ không cải thiện đáng kể. Nếu thời gian checkout biến động mạnh giữa các lần chạy, kiểm tra runner có giữ được worktree và có tải đồng thời quá cao hay không.

## 3. Chọn GIT_STRATEGY: clone, fetch, none hay empty

`GIT_STRATEGY` quyết định Runner chuẩn bị build directory và lấy mã nguồn như thế nào. Có thể đặt ở project Settings > CI/CD hoặc ghi đè ở cấp pipeline/job bằng biến.

| Giá trị | Cách hoạt động | Khi phù hợp | Đánh đổi |
| --- | --- | --- | --- |
| `clone` | Xóa worktree hiện có và clone repository mới cho mỗi job. | Runner không giữ workspace; job cần môi trường sạch và độc lập. | Thường tốn thời gian và băng thông nhất. |
| `fetch` | Tái sử dụng worktree nếu có, làm sạch thay đổi cũ rồi fetch commit mới; nếu không có worktree thì clone. | Runner có thể giữ workspace giữa các job, ví dụ một số cấu hình Shell hoặc Docker executor. | Nhanh hơn khi tái sử dụng được; phụ thuộc worktree cũ và cấu hình runner. |
| `none` | Tái sử dụng build directory nhưng bỏ qua các thao tác Git thông thường. | Job chỉ xử lý artifact/cache đã được cung cấp và tự kiểm soát dữ liệu đầu vào. | Mã nguồn có thể cũ; cache/artifact cũ có thể còn lại. |
| `empty` | Xóa rồi tạo build directory mới, sau đó mới tải cache/artifact; không fetch Git source. | Job không cần repository và muốn workspace sạch. | Không có source; cần artifact/cache cung cấp đầy đủ dữ liệu. |

Ví dụ dùng `fetch` cho các job thông thường:

```yaml
variables:
  GIT_STRATEGY: fetch
  GIT_DEPTH: "1"

stages:
  - test

unit_test:
  stage: test
  script:
    - ./ci/unit-test.sh
```

`fetch` chỉ có lợi khi runner thực sự giữ được worktree giữa các job. Với runner dùng môi trường hoàn toàn tạm thời, worktree có thể không tồn tại và Runner phải clone lại. Khi đó, `clone` có thể dễ dự đoán hơn; tập trung giảm depth, submodule và LFS.

### 3.1. Khi nào dùng none hoặc empty?

Ví dụ job chỉ triển khai artifact đã được build ở job trước:

```yaml
deploy_from_artifact:
  stage: deploy
  variables:
    GIT_STRATEGY: empty
  needs:
    - job: package_app
      artifacts: true
  script:
    - ./deploy/deploy.sh dist/app.tar.gz
```

`empty` tạo workspace mới rồi tải artifact. Đây thường là lựa chọn an toàn hơn `none` khi job không cần source. `none` có thể giữ lại file từ workspace cũ và bỏ qua các hook `pre_get_sources_script`/`post_get_sources_script`; nếu dùng, chỉ đọc dữ liệu được cung cấp rõ ràng qua artifact hoặc cache.

Không dùng `none` chỉ để tiết kiệm vài giây khi job thực tế cần source hiện tại. Nó có thể chạy nhầm mã cũ mà không báo lỗi rõ ràng.

## 4. Dùng GIT_DEPTH để giới hạn lịch sử

Shallow clone chỉ lấy một phần lịch sử Git. GitLab Runner điều khiển độ sâu bằng `GIT_DEPTH`; giá trị được truyền cho `git clone` hoặc `git fetch`.

```yaml
variables:
  GIT_DEPTH: "1"
```

Với job build, lint, unit test hoặc scan chỉ cần nội dung ở commit của pipeline, depth `1` thường là lựa chọn nhanh. Các project mới tạo trên GitLab có giá trị depth mặc định là `20` nếu chưa được thay đổi trong project settings. Đặt `GIT_DEPTH: "0"` để lấy đầy đủ lịch sử và refs theo cấu hình fetch.

| Depth | Ý nghĩa | Dùng khi |
| --- | --- | --- |
| `1` | Chỉ lấy commit pipeline và dữ liệu tối thiểu cần để checkout. | Build/test/lint không đọc lịch sử. |
| `10`, `20`, `50` | Lấy thêm lịch sử ở phía sau commit pipeline. | Job cần một phần lịch sử gần đây. |
| `0` | Tắt shallow clone, lấy toàn bộ lịch sử cần thiết. | Release notes, `git describe`, `git log`, `git merge-base` hoặc tác vụ cần tags/history đầy đủ. |

Lưu ý, depth là số bước theo đồ thị commit từ commit pipeline, không phải luôn là số commit tuyến tính. Git đi theo mọi parent của merge commit; do đó depth `20` trong repository dùng merge commits có thể tải nhiều hơn 20 commit. Với lịch sử fast-forward tuyến tính, số commit gần với depth hơn.

## 5. Shallow clone và các lệnh cần Git history

Một số lệnh có thể thất bại hoặc trả kết quả không đầy đủ khi repository shallow:

- `git log` chỉ hiển thị tới ranh giới lịch sử đã tải.
- `git describe --tags` có thể không tìm thấy tag gần nhất.
- `git merge-base` có thể không tìm thấy common ancestor nếu lịch sử cần thiết chưa được tải.
- Công cụ tạo changelog hoặc tính version từ Git history có thể tạo kết quả sai.
- Một số công cụ phân tích thay đổi cần commit base của merge request.

Không nên đặt `GIT_DEPTH: "0"` toàn cục chỉ vì một job cần history. Hãy tăng depth hoặc tắt shallow clone riêng cho job đó:

```yaml
release_notes:
  stage: release
  variables:
    GIT_DEPTH: "0"
  script:
    - git describe --tags --always
    - git log -20 --oneline
    - ./ci/generate-release-notes.sh
```

Job build/test còn lại vẫn có thể dùng depth `1`. Cách này giảm lượng dữ liệu cho phần lớn pipeline mà không làm hỏng bước phát hành.

### 5.1. Chỉ fetch commit base cần thiết cho merge request

Nếu job chỉ cần so sánh danh sách file thay đổi trong MR, không nhất thiết tải toàn bộ history. Có thể fetch đúng base commit với depth nhỏ:

```yaml
list_changed_files:
  stage: test
  variables:
    GIT_DEPTH: "1"
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
  script:
    - BASE_SHA="${CI_MERGE_REQUEST_TARGET_BRANCH_SHA:-$CI_MERGE_REQUEST_DIFF_BASE_SHA}"
    - git fetch --depth=1 origin "$BASE_SHA"
    - git diff --name-only "$BASE_SHA" HEAD
```

Trong merged results pipeline, `CI_MERGE_REQUEST_TARGET_BRANCH_SHA` là commit target branch làm cơ sở cho merge result. Trong MR pipeline thông thường, biến này rỗng; có thể dùng `CI_MERGE_REQUEST_DIFF_BASE_SHA`. `git diff` so sánh trực tiếp hai commit nên không cần tải toàn bộ lịch sử giữa chúng.

Sau shallow clone, nếu tự gọi `git fetch`, hãy chỉ định `--depth` hoặc `--deepen` khi phù hợp. Một lệnh fetch không giới hạn có thể tải nhiều lịch sử hơn dự kiến khi hai commit không có phần lịch sử chung trong shallow repository.

## 6. Tối ưu submodules

Submodule là repository riêng được gắn vào một đường dẫn trong repository chính. Nếu project có nhiều submodule hoặc submodule lớn, mỗi lần checkout có thể tạo thêm kết nối mạng và tải nhiều object.

GitLab Runner hỗ trợ:

| Biến | Tác dụng |
| --- | --- |
| `GIT_SUBMODULE_STRATEGY` | `none` không lấy submodule (mặc định); `normal` lấy submodule cấp đầu; `recursive` lấy cả submodule lồng nhau. |
| `GIT_SUBMODULE_DEPTH` | Giới hạn lịch sử submodule, độc lập với `GIT_DEPTH`. |
| `GIT_SUBMODULE_PATHS` | Chỉ định các submodule cần đồng bộ hoặc loại trừ. |
| `GIT_SUBMODULE_UPDATE_FLAGS` | Thêm flags cho `git submodule update`, ví dụ `--jobs 4`. |
| `GIT_SUBMODULE_FORCE_HTTPS` | Chuyển URL Git/SSH của submodule cùng GitLab instance sang HTTPS khi cần. |

Ví dụ chỉ lấy hai submodule cần cho job và giới hạn history:

```yaml
build_service:
  stage: build
  variables:
    GIT_SUBMODULE_STRATEGY: normal
    GIT_SUBMODULE_PATHS: "libs/common libs/contracts"
    GIT_SUBMODULE_DEPTH: "1"
    GIT_SUBMODULE_UPDATE_FLAGS: "--jobs 4"
  script:
    - ./ci/build-service.sh
```

Nếu build cần cả submodule lồng nhau, dùng `recursive`. Nếu job không dùng submodule, giữ `none` để tránh fetch không cần thiết.

Không dùng `--remote` chỉ để tăng tốc. Flag này lấy revision mới nhất từ remote thay vì commit submodule được pin trong superproject, làm build kém tái lập và có thể khiến hai lần pipeline cùng commit sử dụng dependency khác nhau. Nên giữ submodule ở commit được ghi trong repository chính và cập nhật có chủ đích.

Với submodule private, cần kiểm tra quyền `CI_JOB_TOKEN` và cấu hình allowlist của repository submodule. Lỗi xác thực thường bị nhầm là lỗi checkout hoặc lỗi mạng.

## 7. Tối ưu Git LFS

Git LFS lưu nội dung file lớn bên ngoài Git object database và để lại pointer file trong repository. Nếu mỗi job tải tất cả LFS objects, checkout có thể tốn nhiều thời gian và dung lượng dù job chỉ cần một phần dữ liệu.

Nếu Runner hỗ trợ `GIT_LFS_PULL_FLAGS` (được giới thiệu trong GitLab Runner 19.6), có thể chỉ tải những đường dẫn cần thiết:

```yaml
build_assets:
  stage: build
  variables:
    GIT_LFS_PULL_FLAGS: "--include=assets/**,models/** --exclude=videos/**"
  script:
    - ./ci/build-assets.sh
```

Runner gọi `git lfs pull` với các flags này. Các pattern được phân tách theo cú pháp của Git LFS; giá trị biến được Runner tách theo khoảng trắng nên không dùng pattern chứa dấu cách và không đặt dấu nháy bao quanh pattern.

Với Runner chưa hỗ trợ biến trên, có thể bỏ tải tự động bằng `GIT_LFS_SKIP_SMUDGE: "true"`, rồi gọi `git lfs pull` có chọn lọc trong script:

```yaml
build_assets:
  stage: build
  variables:
    GIT_LFS_SKIP_SMUDGE: "true"
  script:
    - git lfs pull --include="assets/**,models/**" --exclude="videos/**"
    - ./ci/build-assets.sh
```

Khi bỏ qua LFS objects, file trong working tree chỉ là pointer nhỏ. Job nào cần nội dung thật phải tải object trước khi sử dụng. Ví dụ, security scanner hoặc test đọc file LFS mà không tải object có thể xử lý pointer thay vì nội dung cần quét/kiểm thử.

## 8. Sparse checkout và partial clone cho monorepo

Với monorepo, một job có thể chỉ cần `apps/api/` và `libs/common/` trong khi repository còn nhiều ứng dụng, tài liệu và tài nguyên khác. Hai kỹ thuật có thể giúp giảm chi phí:

- **Sparse checkout:** giới hạn những đường dẫn được đưa vào working tree. Nó giảm số file cần checkout và thao tác filesystem.
- **Partial clone:** giới hạn Git objects được tải từ server. Ví dụ `--filter=blob:none` bỏ qua file contents (blobs) cho tới khi Git cần chúng.

Hai kỹ thuật bổ trợ nhau. Sparse checkout đơn lẻ có thể vẫn tải nhiều Git objects; partial clone kết hợp sparse checkout mới có thể giảm cả dữ liệu truyền lẫn số file được materialize. Khi job truy cập một file chưa tải, Git có thể cần lấy blob đó từ remote theo nhu cầu.

Git hỗ trợ:

```bash
git clone --filter=blob:none --sparse https://git.example.com/group/monorepo.git
cd monorepo
git sparse-checkout set apps/api libs/common
```

Trong GitLab Runner, có thể cấu hình native clone bằng `GIT_CLONE_EXTRA_FLAGS` nếu phiên bản runner/helper và Git đáp ứng yêu cầu. Ví dụ:

```yaml
build_api:
  stage: build
  variables:
    FF_USE_GIT_NATIVE_CLONE: "true"
    GIT_STRATEGY: clone
    GIT_CLONE_EXTRA_FLAGS: "--filter=blob:none --sparse"
  script:
    - git sparse-checkout set apps/api libs/common
    - ./ci/build-api.sh
```

`GIT_CLONE_EXTRA_FLAGS` chỉ được dùng với native Git clone, `GIT_STRATEGY: clone` và Git client đủ mới (tài liệu Runner hiện yêu cầu Git 2.49 trở lên; helper image Linux 18.1 trở lên đáp ứng điều kiện này). Partial clone còn phụ thuộc server hỗ trợ filter. Hãy thử trên runner cụ thể và kiểm tra xem các blob có được tải theo nhu cầu hay không.

Nếu job cần gần như toàn bộ repository, sparse/partial clone có thể không giúp ích và còn phát sinh nhiều request lấy blob. Dùng kỹ thuật này khi job chỉ cần một phần nhỏ monorepo và đường dẫn phụ thuộc đã xác định rõ.

## 9. Điều khiển fetch/clone flags

GitLab Runner cung cấp hai biến cho các flags bổ sung:

- `GIT_FETCH_EXTRA_FLAGS`: thêm tùy chọn cho `git fetch`. Runner vẫn giữ các tham số mặc định như depth, refspec và remote `origin`; mặc định thường có `--prune --quiet`.
- `GIT_CLONE_EXTRA_FLAGS`: thêm tùy chọn cho native `git clone`, ví dụ `--reference-if-available` hoặc partial clone flags. Cần bật native clone và dùng `GIT_STRATEGY: clone`.

Ví dụ bật output dễ đọc hơn khi điều tra fetch:

```yaml
diagnose_checkout:
  variables:
    GIT_STRATEGY: fetch
    GIT_FETCH_EXTRA_FLAGS: "--prune"
  script:
    - git status --short --branch
```

Đừng dùng `GIT_FETCH_EXTRA_FLAGS` để thay thế `GIT_DEPTH`; độ sâu lịch sử nên được đặt bằng biến chuyên dụng. Cũng không thêm refspec tùy chỉnh nếu chưa hiểu job cần branch, tag hoặc commit nào; thiếu ref có thể khiến `git describe`, release job hoặc phân tích MR thất bại.

## 10. Tái sử dụng worktree và cấu hình runner

`fetch` chỉ nhanh hơn nếu job có thể truy cập worktree của lần chạy trước. Runner có thể giữ worktree trong một số cấu hình Shell/Docker executor, nhưng điều này phụ thuộc cấu hình `builds_dir`, concurrency và vòng đời môi trường.

Nếu dùng `GIT_CLONE_PATH`, đường dẫn phải nằm trong `$CI_BUILDS_DIR` và runner phải bật `custom_build_dir`. Khi runner có concurrency lớn hơn 1, mỗi job cần đường dẫn riêng để tránh nhiều job cùng sửa một worktree.

Ví dụ:

```yaml
variables:
  GIT_CLONE_PATH: "$CI_BUILDS_DIR/$CI_CONCURRENT_ID/$CI_PROJECT_PATH"
  GIT_STRATEGY: fetch
  GIT_DEPTH: "1"
```

`CI_CONCURRENT_ID` tạo đường dẫn riêng cho từng slot chạy đồng thời, nhưng slot có thể được tái sử dụng ở lần chạy sau. Hãy kiểm tra runner config để bảo đảm đường dẫn ổn định trong phạm vi cần reuse và không bị hai job dùng cùng lúc.

## 11. Giữ workspace sạch khi dùng fetch

Với `fetch`, Runner dùng `git clean` để xóa thay đổi còn lại trong worktree. Mặc định `GIT_CLEAN_FLAGS` là `-ffdx`, gồm cả file untracked và ignored. Đây là một phần quan trọng giúp job không đọc nhầm file do job trước để lại.

Có thể điều chỉnh bằng `GIT_CLEAN_FLAGS`, nhưng đặt `none` sẽ bỏ qua bước clean:

```yaml
variables:
  GIT_CLEAN_FLAGS: none
```

Không nên dùng cách này như một tối ưu mặc định. File build cũ, file cấu hình hoặc dữ liệu nhạy cảm có thể còn trong workspace và ảnh hưởng kết quả. Nếu muốn giữ cache dependency, dùng cơ chế `cache` của GitLab cho đúng thư mục và key thay vì dựa vào file sót lại trong worktree.

`GIT_CHECKOUT: "false"` cũng làm Runner không checkout commit pipeline; khi dùng `fetch`, worktree có thể vẫn ở revision hiện tại, và `git clean` bị vô hiệu hóa. Chỉ dùng khi job tự quản lý fetch/checkout rõ ràng, không phải một cách rút ngắn checkout cho mọi job.

## 12. Cache dependency không phải Git checkout cache

GitLab cache thường dùng để giữ dependency đã tải như `.m2/repository`, `.npm/` hoặc `.gradle/caches`. Nó không thay thế `GIT_STRATEGY` và không tự động làm Git history được fetch nhanh hơn.

Ví dụ cache Maven:

```yaml
variables:
  MAVEN_OPTS: "-Dmaven.repo.local=$CI_PROJECT_DIR/.m2/repository"

cache:
  key:
    files:
      - pom.xml
  paths:
    - .m2/repository/

test:
  script:
    - ./mvnw --batch-mode test
```

Cache giúp giảm tải dependency sau khi source đã được chuẩn bị. Không cache `.git` bằng một key chung cho nhiều branch/project nếu chưa có thiết kế kiểm soát refs và quyền truy cập; việc dùng nhầm Git object hoặc metadata giữa pipeline có thể gây lỗi khó tái hiện. Với persistent runner, `fetch` là cơ chế tái sử dụng worktree được Runner hỗ trợ trực tiếp.

## 13. Cấu hình mẫu cho pipeline nhiều loại job

Một cách tổ chức hợp lý là đặt depth nhỏ cho phần lớn job và ghi đè ở các job cần history:

```yaml
stages:
  - validate
  - test
  - release
  - deploy

variables:
  GIT_STRATEGY: fetch
  GIT_DEPTH: "1"
  GIT_SUBMODULE_STRATEGY: none

lint:
  stage: validate
  script:
    - ./ci/lint.sh

unit_test:
  stage: test
  script:
    - ./ci/unit-test.sh

changed_files:
  stage: validate
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
  script:
    - BASE_SHA="${CI_MERGE_REQUEST_TARGET_BRANCH_SHA:-$CI_MERGE_REQUEST_DIFF_BASE_SHA}"
    - git fetch --depth=1 origin "$BASE_SHA"
    - git diff --name-only "$BASE_SHA" HEAD

release_notes:
  stage: release
  variables:
    GIT_DEPTH: "0"
  rules:
    - if: '$CI_COMMIT_TAG'
  script:
    - git describe --tags --always
    - ./ci/generate-release-notes.sh

package:
  stage: release
  script:
    - ./ci/package.sh
  artifacts:
    paths:
      - dist/app.tar.gz
      - deploy/deploy.sh

deploy:
  stage: deploy
  variables:
    GIT_STRATEGY: empty
  needs:
    - job: package
      artifacts: true
  script:
    - ./deploy/deploy.sh dist/app.tar.gz
```

Ví dụ thể hiện các nguyên tắc:

- Lint và unit test chỉ cần source tại commit pipeline nên dùng shallow depth `1`.
- MR job fetch base SHA cụ thể để so sánh thay đổi.
- Release notes cần tags/history nên dùng depth `0` riêng.
- Deploy chỉ cần artifact nên dùng `empty` để tạo workspace sạch.
- Submodules bị tắt mặc định; job nào thực sự cần mới bật chiến lược tương ứng.

Ví dụ giả định job `package` tạo `dist/app.tar.gz` và đưa cả `deploy/deploy.sh` vào artifact; các script đã tồn tại và runner có thể giữ worktree nếu dùng `fetch`. Job deploy dùng `empty`, vì vậy chỉ những file được cung cấp qua artifact/cache mới có mặt trong workspace. Trong cấu hình thực tế, kiểm tra stage và dependency của `package` để bảo đảm artifact được tải trước khi deploy.

## 14. Lựa chọn chiến lược theo loại repository

| Loại dự án | Chiến lược thường phù hợp | Điều cần kiểm tra |
| --- | --- | --- |
| Repository nhỏ, runner tạm thời | `clone` + `GIT_DEPTH: "1"` | Clone có phải phần chi phí đáng kể không? |
| Repository lớn, runner giữ workspace | `fetch` + shallow depth | Worktree có được reuse an toàn và ổn định không? |
| Job release tạo changelog | `GIT_DEPTH: "0"` | Tags và history có đầy đủ không? |
| Monorepo, job chỉ build một service | Sparse checkout + partial clone nếu runner/server hỗ trợ | Job có thật sự chỉ cần một phần nhỏ repository không? |
| Repository có nhiều submodule | Chỉ lấy submodule cần thiết, depth nhỏ, `--jobs` phù hợp | Dependency có bị bỏ sót hoặc thay đổi ngoài commit pin không? |
| Repository có nhiều file LFS | Tải chọn lọc LFS objects | Job có đọc đúng nội dung thật thay vì pointer không? |
| Job chỉ triển khai artifact | `GIT_STRATEGY: empty` | Artifact có chứa đầy đủ script và sản phẩm cần dùng không? |

Không có một cấu hình nhanh nhất cho mọi runner và mọi repository. Hãy chọn theo dữ liệu cần thiết của job, khả năng giữ workspace và yêu cầu tái lập.

## 15. Bảo đảm tính đúng đắn và an toàn

Tối ưu checkout không được làm pipeline dùng nhầm mã nguồn hoặc bỏ qua file cần thiết.

- Dùng `fetch` chỉ trên runner có workspace được cô lập và quản lý đúng concurrency.
- Giữ `git clean` mặc định trừ khi có lý do và cơ chế kiểm soát rõ ràng.
- Không dùng `none` nếu job cần commit hiện tại mà không tự fetch/checkout.
- Không giảm `GIT_DEPTH` cho job cần tags, merge-base hoặc release history.
- Không bỏ qua LFS objects nếu test/scanner cần nội dung thật.
- Giữ submodule ở commit được pin; tránh `--remote` trong build tái lập.
- Không chia sẻ `.git` hoặc worktree giữa các project/tenant không cùng trust boundary.
- Dùng artifact/cache có key và scope rõ ràng; không coi cache là nguồn dữ liệu đáng tin cậy duy nhất.
- Pin phiên bản Git và Runner khi dùng native clone flags hoặc tính năng mới.
- Sau mỗi thay đổi, xác minh commit SHA, submodule revision và file đầu vào đúng với pipeline.

## 16. Troubleshooting checkout chậm hoặc lỗi

| Hiện tượng | Nguyên nhân thường gặp | Cách xử lý |
| --- | --- | --- |
| `fetch` vẫn chậm như `clone` | Runner không giữ worktree giữa các job hoặc mỗi job dùng path khác nhau. | Kiểm tra executor, builds directory, `GIT_CLONE_PATH` và concurrency. |
| `fatal: reference is not a tree` hoặc commit không fetch được | Ref/commit không còn khả dụng, shallow depth hoặc fetch flags không phù hợp. | Kiểm tra pipeline SHA, refspec và thử tăng depth hoặc fetch SHA cần thiết. |
| `git describe` không tìm thấy tag | Shallow clone không có lịch sử/tag cần thiết. | Đặt `GIT_DEPTH: "0"` cho release job hoặc fetch tag cụ thể. |
| `git merge-base` trả lỗi hoặc kết quả thiếu | Common ancestor nằm ngoài shallow boundary. | Fetch thêm history hoặc dùng depth `0` cho job đó. |
| MR diff không có base commit | Job chỉ có commit source, target/base SHA chưa được fetch. | Fetch `CI_MERGE_REQUEST_DIFF_BASE_SHA` hoặc target SHA với `--depth=1`. |
| Submodule clone chậm | Lấy recursive toàn bộ submodule hoặc tải nhiều history. | Chọn `normal`, `GIT_SUBMODULE_PATHS`, `GIT_SUBMODULE_DEPTH` và `--jobs`. |
| Submodule bị từ chối quyền | `CI_JOB_TOKEN` chưa có quyền hoặc allowlist chưa cấu hình. | Kiểm tra role và job-token access của repository submodule. |
| Build lỗi vì file LFS là pointer | Đã bật `GIT_LFS_SKIP_SMUDGE` hoặc exclude file cần thiết. | Tải đúng LFS paths trước khi build/test. |
| Sparse checkout thiếu source | Pattern không bao gồm dependency hoặc script cần thiết. | Bổ sung đường dẫn vào `git sparse-checkout set` và xác minh build inputs. |
| Partial clone tải blob liên tục | Job cuối cùng vẫn đọc gần như toàn bộ repository. | Đo lượng blob thực sự cần; cân nhắc bỏ filter nếu không có lợi. |
| Job đọc file cũ | Dùng `GIT_STRATEGY: none`, `GIT_CHECKOUT: false` hoặc bỏ clean. | Dùng `fetch`/`clone` đúng cách và xác nhận `git rev-parse HEAD`. |
| Các job ghi đè worktree | `GIT_CLONE_PATH` giống nhau trong các job chạy đồng thời. | Dùng path có `$CI_CONCURRENT_ID` và kiểm tra custom build dir. |

## 17. Quy trình tối ưu từng bước

1. Đo thời gian source preparation của các job quan trọng.
2. Xác định runner có thể tái sử dụng worktree hay không.
3. Chọn `fetch` hoặc `clone` theo đặc điểm runner.
4. Đặt `GIT_DEPTH: "1"` cho job không cần history.
5. Tách riêng release/versioning jobs cần tags hoặc history đầy đủ.
6. Chỉ fetch submodule và LFS paths mà job sử dụng.
7. Với monorepo, thử sparse checkout; chỉ thêm partial clone nếu server và Runner hỗ trợ.
8. Giữ workspace sạch và dùng GitLab cache cho dependency thay vì giữ file cũ.
9. So sánh thời gian trước/sau trên nhiều lần chạy.
10. Kiểm tra commit SHA, file đầu vào, submodule revisions và kết quả test để bảo đảm tính đúng đắn.

## 18. Nguyên tắc giảm thời gian checkout

- Đo source preparation riêng với queue, cache và build time.
- Dùng `fetch` khi runner giữ worktree; dùng `clone` khi cần workspace mới hoặc runner tạm thời.
- Dùng `empty` cho job chỉ cần artifact; tránh `none` nếu không kiểm soát source cũ.
- Chọn `GIT_DEPTH` theo từng job; không ép mọi job dùng depth nhỏ nếu release cần history.
- Fetch đúng commit base khi MR job chỉ cần diff.
- Tắt submodule nếu không cần; nếu cần, giới hạn path/depth và dùng parallel update hợp lý.
- Tải chọn lọc LFS objects và nhớ rằng file bị bỏ qua chỉ còn pointer.
- Kết hợp sparse checkout và partial clone cho monorepo khi thực sự giảm dữ liệu.
- Không vô hiệu hóa clean hoặc checkout để đổi lấy tốc độ mà không kiểm soát workspace.
- Giữ Git history, artifact và cache đủ để pipeline tái lập và truy vết.

Chiến lược checkout tốt là chiến lược chỉ tải dữ liệu mà job cần, trong khi vẫn giữ đúng commit và môi trường làm việc sạch. Khi chọn đúng `GIT_STRATEGY`, depth, submodule, LFS và phạm vi file, pipeline có thể giảm đáng kể thời gian chờ trước khi bắt đầu build mà không đánh đổi tính tái lập.

## Tài liệu tham khảo

- [GitLab Docs: Configure runners — Git strategy, depth, submodules, LFS and clone flags](https://docs.gitlab.com/ci/runners/configure_runners/)
- [GitLab Docs: Using Git submodules with CI/CD](https://docs.gitlab.com/ci/runners/git_submodules/)
- [GitLab Docs: Customize pipeline configuration](https://docs.gitlab.com/ci/pipelines/settings/)
- [Git documentation: git-clone](https://git-scm.com/docs/git-clone)
- [Git documentation: git-sparse-checkout](https://git-scm.com/docs/git-sparse-checkout)
- [Git documentation: partial clone](https://git-scm.com/docs/partial-clone)
