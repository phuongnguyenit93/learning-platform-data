# Chọn đường dẫn cache cho phụ thuộc và công cụ dựng

Trong module **DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI**, người học thực hành thiết kế pipeline GitLab CI/CD bằng `.gitlab-ci.yml`, từ job, stage, rule và runner đến build, kiểm thử, đóng gói và triển khai. Nhiều job phải tải lại cùng package hoặc để công cụ build tạo lại dữ liệu trung gian. Nếu lưu đúng các thư mục có thể tái tạo này vào cache, những lần chạy sau có thể giảm thời gian tải và dựng.

Bài học này hướng dẫn cách chọn đường dẫn cache cho package manager và build tool, thiết kế cache key ổn định theo lockfile và toolchain, cũng như chia sẻ cache giữa các job. Sau bài học, người học có thể:

- Phân biệt dữ liệu phù hợp để cache với đầu ra cần lưu bằng artifact.
- Chọn `cache:paths` đúng thư mục và nằm trong project workspace.
- Tạo cache key theo lockfile, phiên bản công cụ và nền tảng thực thi.
- Chọn `pull`, `push` hoặc `pull-push` để kiểm soát việc đọc và ghi cache.
- Dùng fallback key khi cache theo lockfile chưa tồn tại.
- Tổ chức cache cho npm, pip, Maven và Gradle.
- Nhận diện cache miss, cache race, khác biệt runner và rủi ro chia sẻ cache.

## 1. Cache dùng để làm gì?

Cache lưu dữ liệu có thể tái tạo để job sau hoặc pipeline sau sử dụng lại. Ví dụ, package manager có thể tải hàng trăm package một lần rồi lưu bản tải về; build tool có thể lưu metadata, dependency đã giải quyết hoặc kết quả biên dịch trung gian để tránh làm lại toàn bộ công việc.

Cache giúp giảm thời gian chạy và lượng dữ liệu phải tải từ bên ngoài. Tuy nhiên, cache chỉ là tối ưu hiệu năng. GitLab hoặc runner có thể không tìm thấy cache, cache có thể hết hạn, bị thay thế hoặc không được chia sẻ giữa hai runner. Vì vậy, job phải chạy đúng ngay cả khi cache rỗng.

Các trường cấu hình quan trọng:

| Trường | Vai trò |
| --- | --- |
| `cache:paths` | Chỉ định thư mục hoặc file cần lưu và khôi phục. |
| `cache:key` | Xác định nhóm cache nào được dùng chung. |
| `cache:policy` | Chọn job chỉ tải, chỉ tải lên hay vừa tải vừa tải lên cache. |
| `cache:fallback_keys` | Khai báo các key dự phòng khi key chính không có cache. |
| `cache:untracked` | Có đưa tất cả file untracked vào cache hay không; cần cân nhắc kỹ vì phạm vi rộng. |

Cache có thể được khai báo ở cấp toàn cục hoặc trong từng job. Cấu hình cấp job phù hợp khi mỗi loại công cụ có đường dẫn và key riêng.

## 2. Chọn dữ liệu cache và dữ liệu artifact

Điều đầu tiên là xác định dữ liệu có thể tái tạo hay là đầu ra cần giữ lại.

| Loại dữ liệu | Nên dùng | Lý do |
| --- | --- | --- |
| Package tải về từ npm, pip, Maven hoặc NuGet | Cache | Có thể tải lại nếu cache không tồn tại. |
| Metadata và dữ liệu trung gian của Gradle hoặc compiler | Cache | Giúp công cụ tránh giải quyết dependency hoặc dựng lại từ đầu. |
| Thư mục output `dist/`, file JAR hoặc binary cần triển khai | Artifact | Đây là đầu ra cụ thể của một lần build cần chuyển tiếp và truy vết. |
| Báo cáo JUnit, coverage hoặc security report | Report artifact | GitLab cần phân tích và hiển thị báo cáo. |
| File cấu hình, source code đã có trong repository | Không cần cache | Runner checkout repository ở mỗi job. |
| Token, private key, file chứa credentials | Không cache | Cache có thể được chia sẻ hoặc tải xuống bởi job khác. |

Ví dụ: với npm, cache thư mục package đã tải về như `.npm/`; không nên dùng cache thay cho `dist/` nếu job deploy cần đúng bản build của pipeline hiện tại. `dist/` nên được khai báo trong `artifacts:paths`.

Cache không bảo đảm dữ liệu tồn tại lâu dài. Nếu job B bắt buộc cần file do job A tạo trong cùng pipeline, hãy truyền file đó bằng artifact và khai báo quan hệ phụ thuộc. Đừng dựa vào việc hai job tình cờ dùng chung cache để chuyển giao đầu ra.

## 3. Chọn đường dẫn cache đúng

`cache:paths` chỉ định đường dẫn tương đối với thư mục làm việc của project (`CI_PROJECT_DIR`). Hãy ưu tiên thư mục cache nằm trong repository workspace và tránh đường dẫn tuyệt đối tới thư mục riêng trên máy runner.

Ví dụ:

```yaml
cache:
  paths:
    - .npm/
    - .cache/pip/
    - .gradle/caches/
```

Các đường dẫn trên chỉ là ví dụ. Cần cấu hình package manager hoặc build tool để chúng thực sự ghi cache vào đúng thư mục đó. Nếu công cụ đang dùng cache ở một vị trí khác, hãy kiểm tra cấu hình của công cụ và thay đường dẫn tương ứng.

Một số vị trí thường dùng:

| Công cụ | Thư mục có thể cache | Cách xác nhận |
| --- | --- | --- |
| npm | `.npm/` | Gọi npm với `--cache .npm` hoặc cấu hình `cache` trong `.npmrc`. |
| Yarn | `.yarn/cache/` với Yarn Berry hoặc thư mục cache được cấu hình | Kiểm tra phiên bản Yarn và thiết lập `enableGlobalCache`/cache folder. |
| pnpm | Store path do pnpm cấu hình | Dùng `pnpm store path` để xác định vị trí; cấu hình store nằm trong workspace nếu muốn cache theo `cache:paths`. |
| pip | `.cache/pip/` | Đặt `PIP_CACHE_DIR` trỏ vào thư mục trong project. |
| Maven | `.m2/repository/` | Dùng `-Dmaven.repo.local=.m2/repository` hoặc cấu hình Maven settings. |
| Gradle | `.gradle/caches/` | Đặt `GRADLE_USER_HOME` trong workspace, ví dụ `$CI_PROJECT_DIR/.gradle`. |
| NuGet | `.nuget/packages/` | Đặt `NUGET_PACKAGES` trong workspace hoặc cấu hình package folder. |

Không cache cả thư mục home của người dùng một cách tùy tiện. Đường dẫn mặc định của công cụ có thể nằm ngoài `CI_PROJECT_DIR`, khi đó GitLab không lưu được nó bằng `cache:paths` thông thường. Hãy cấu hình công cụ ghi cache vào một thư mục con của workspace.

## 4. Đường dẫn cache cho npm

Với dự án Node.js, `npm ci` cài đúng phiên bản dependency từ `package-lock.json`. Có thể cache các package đã tải về để giảm thời gian tải mạng:

```yaml
node_dependencies:
  image: node:22-alpine
  stage: test
  cache:
    key:
      prefix: "npm-node22-linux"
      files:
        - package-lock.json
    paths:
      - .npm/
    policy: pull-push
  script:
    - npm ci --cache .npm --prefer-offline
    - npm test
```

Trong ví dụ:

- `--cache .npm` yêu cầu npm dùng thư mục `.npm/` trong project workspace.
- `package-lock.json` làm đầu vào cho cache key; khi dependency thay đổi, key cũng thay đổi.
- `prefix` phân tách cache của toolchain Node.js 22 trên môi trường Linux. Nếu dự án có nhiều hệ điều hành hoặc phiên bản Node.js, hãy dùng prefix riêng cho từng tổ hợp tương thích.
- `pull-push` cho phép job tải cache trước khi chạy và tải cache mới lên sau khi job hoàn tất.

Không nhất thiết phải cache `node_modules/`. Thư mục này có thể lớn, chứa file phụ thuộc nền tảng hoặc cần được tạo lại bởi `npm ci`. Cache npm download thường phù hợp hơn để tái sử dụng giữa các lần cài đặt vì chứa dữ liệu tải về thay vì thư mục đã được dựng theo môi trường cụ thể. Hãy đo thời gian thực tế để chọn thư mục có lợi ích rõ ràng.

## 5. Đường dẫn cache cho pip và Python

Với pip, thư mục tải package có thể được chuyển vào workspace bằng biến `PIP_CACHE_DIR`:

```yaml
python_test:
  image: python:3.12-slim
  stage: test
  variables:
    PIP_CACHE_DIR: "$CI_PROJECT_DIR/.cache/pip"
  cache:
    key:
      prefix: "pip-python312-linux"
      files:
        - requirements.lock
    paths:
      - .cache/pip/
    policy: pull-push
  script:
    - python --version
    - pip install -r requirements.lock
    - pytest
```

Nếu dự án dùng `requirements.txt`, `poetry.lock` hoặc `uv.lock`, hãy chọn file lock thực sự quyết định dependency. Không dùng một file không phản ánh phiên bản package làm cache key, vì cache có thể bị tái sử dụng sau khi dependency đã thay đổi.

Cache package tải về không thay thế môi trường ảo. Thư mục `.venv/` có thể phụ thuộc đường dẫn tuyệt đối, phiên bản Python, hệ điều hành và binary native. Thường nên tạo lại virtual environment trong mỗi job, đồng thời cache download wheel/package để giảm thời gian cài đặt.

## 6. Đường dẫn cache cho Maven và Gradle

Maven thường lưu dependency trong repository cục bộ `.m2/repository`. Có thể đặt repository vào workspace để GitLab lưu được:

```yaml
maven_test:
  image: maven:3.9-eclipse-temurin-21
  stage: test
  cache:
    key:
      prefix: "maven-jdk21-linux"
      files:
        - pom.xml
    paths:
      - .m2/repository/
    policy: pull-push
  script:
    - mvn -Dmaven.repo.local=.m2/repository test
```

Nếu dự án dùng nhiều module, parent POM hoặc file quản lý dependency riêng, hãy cân nhắc đưa các file ảnh hưởng đến dependency resolution vào key. Một key quá rộng có thể tái sử dụng cache sau khi dependency thay đổi; một key quá hẹp có thể tạo nhiều cache gần giống nhau và giảm tỷ lệ cache hit.

Gradle có thể dùng thư mục `.gradle` trong workspace:

```yaml
gradle_test:
  image: gradle:8.10-jdk21
  stage: test
  variables:
    GRADLE_USER_HOME: "$CI_PROJECT_DIR/.gradle"
  cache:
    key:
      prefix: "gradle8-jdk21-linux"
      files:
        - gradle.lockfile
    paths:
      - .gradle/caches/
      - .gradle/wrapper/
    policy: pull-push
  script:
    - gradle --version
    - gradle test --build-cache
```

Đường dẫn và lockfile cần điều chỉnh theo dự án. Gradle có thể dùng dependency locking, version catalog hoặc file cấu hình khác để xác định dependency. Nếu không có `gradle.lockfile`, hãy dùng file thích hợp hiện có hoặc một key có prefix phản ánh phiên bản toolchain và chiến lược dependency của nhóm.

Cache Gradle có thể lớn. Không nên cache mọi file trong `.gradle/` nếu chỉ một phần đem lại lợi ích. Bắt đầu với dependency cache và wrapper distribution cần thiết, sau đó đo kích thước, thời gian tải lên/tải xuống và thời gian build để điều chỉnh.

## 7. Thiết kế cache key theo dependency và toolchain

Cache key quyết định job nào có thể dùng chung cache. Nếu key không phản ánh thay đổi dependency hoặc môi trường thực thi, job có thể nhận cache cũ hoặc không tương thích.

Một chiến lược thường dùng là kết hợp:

- **Lockfile:** xác định phiên bản dependency mà package manager cài.
- **Toolchain prefix:** phân tách cache theo phiên bản Node.js, Python, JDK, compiler hoặc package manager.
- **Nền tảng:** tách cache Linux, Windows, macOS hoặc kiến trúc CPU khi dữ liệu cache phụ thuộc hệ điều hành hay binary.
- **Phạm vi dự án:** dùng cache key trong đúng project hoặc namespace được phép chia sẻ.

Ví dụ:

```yaml
cache:
  key:
    prefix: "node22-linux-amd64"
    files:
      - package-lock.json
  paths:
    - .npm/
```

GitLab tạo key dựa trên nội dung của file được khai báo trong `key:files`. Khi nội dung lockfile đổi, key mới được tạo. Nếu cần tách cache khi thay phiên bản công cụ, hãy cập nhật prefix hoặc dùng biến có giá trị ổn định, có kiểm soát.

Tránh dùng `$CI_COMMIT_SHA` làm key duy nhất cho cache dependency. Mỗi commit sẽ có key mới, khiến cache khó được tái sử dụng giữa các commit dù lockfile không đổi. Ngược lại, dùng một key cố định cho mọi phiên bản công cụ có thể khiến các môi trường không tương thích chia sẻ cùng cache.

`key:files_commits` có thể dùng thời điểm commit gần nhất làm cơ sở key trong trường hợp muốn thay đổi cache theo lịch sử commit của các file được chỉ định. Hãy chọn `files` khi nội dung file là tín hiệu phù hợp hơn; chọn `files_commits` khi semantics theo commit là điều nhóm thực sự cần.

## 8. Dùng fallback key khi cache chính chưa có

Một cache key theo lockfile có thể chưa tồn tại ở lần đầu chạy hoặc sau khi dependency thay đổi. `fallback_keys` cho phép GitLab thử các key dự phòng theo thứ tự:

```yaml
cache:
  key:
    prefix: "node22-linux"
    files:
      - package-lock.json
  fallback_keys:
    - "node22-linux-default"
    - "node22-default"
  paths:
    - .npm/
  policy: pull-push
```

Nếu key chính không có cache, GitLab lần lượt thử các key dự phòng. Điều này có thể giúp tái sử dụng các package đã tải trước đó khi lockfile vừa thay đổi. Package manager vẫn phải kiểm tra tính toàn vẹn và phiên bản theo lockfile; cache chỉ giúp giảm tải dữ liệu.

Fallback key cần cùng mức tương thích với cache được dùng. Không nên fallback từ cache Linux sang Windows nếu dữ liệu chứa binary phụ thuộc nền tảng, hoặc từ JDK khác nhau khi build tool lưu dữ liệu phụ thuộc phiên bản runtime. Fallback rộng quá mức có thể tăng cache hit nhưng cũng làm tăng rủi ro dùng dữ liệu không tương thích.

Fallback key không bảo đảm cache tồn tại. Job phải xử lý bình thường khi tất cả key đều cache miss và tải lại dependency từ nguồn chính thức.

## 9. Chọn policy để tránh ghi cache không cần thiết

`cache:policy` kiểm soát hành vi tải và tải lên cache:

| Policy | Tải cache trước job | Tải cache lên sau job | Khi dùng |
| --- | --- | --- | --- |
| `pull-push` | Có | Có | Job vừa cần cache vừa chịu trách nhiệm cập nhật cache. Đây là mặc định. |
| `pull` | Có | Không | Job chỉ đọc cache, ví dụ nhiều job test chạy song song. |
| `push` | Không | Có | Job chuyên làm nóng hoặc cập nhật cache. |

Nếu nhiều job cùng chạy song song và cùng ghi một cache key, chúng có thể tải lên các archive khác nhau; lần ghi cuối có thể thay thế cache trước. Điều này không nhất thiết làm pipeline sai nếu cache chỉ chứa dữ liệu có thể tái tạo, nhưng có thể làm giảm hiệu quả hoặc tạo cache không ổn định.

Một cách tổ chức là dùng một job chuẩn bị dependency ghi cache, sau đó các job kiểm thử chỉ tải cache:

```yaml
stages:
  - prepare
  - test

.npm_cache:
  image: node:22-alpine
  cache:
    key:
      prefix: "npm-node22-linux"
      files:
        - package-lock.json
    paths:
      - .npm/

warm_npm_cache:
  extends: .npm_cache
  stage: prepare
  cache:
    key:
      prefix: "npm-node22-linux"
      files:
        - package-lock.json
    paths:
      - .npm/
    policy: pull-push
  script:
    - npm ci --cache .npm --prefer-offline

unit_test:
  extends: .npm_cache
  stage: test
  needs:
    - warm_npm_cache
  cache:
    key:
      prefix: "npm-node22-linux"
      files:
        - package-lock.json
    paths:
      - .npm/
    policy: pull
  script:
    - npm ci --cache .npm --prefer-offline
    - npm test
```

Ở đây `warm_npm_cache` có thể tải và cập nhật cache; `unit_test` chỉ tải cache để tránh nhiều test job cùng ghi một key. Trong dự án có nhiều job độc lập, có thể dùng một job warm-up chung hoặc cho mỗi job tự `pull-push` nếu chi phí ghi cache thấp và runner storage hỗ trợ tốt. Hãy chọn theo đo đạc thực tế.

## 10. Chia sẻ cache giữa job và runner

Các job dùng cùng key và đường dẫn có thể tái sử dụng cache nếu runner và backend lưu trữ cho phép truy cập cùng dữ liệu. Với runner dùng local cache, cache có thể nằm trên máy runner. Nếu hai job được phân phối tới hai máy khác nhau, cache local ở máy thứ hai có thể không có.

Để chia sẻ giữa nhiều runner, tổ chức thường cấu hình distributed cache trên object storage hoặc một backend dùng chung mà GitLab Runner hỗ trợ. Khi vận hành nhiều runner, hãy kiểm tra:

- Runner có dùng cùng cache backend và cấu hình bucket/prefix không?
- Quyền đọc/ghi cache có đúng không?
- Cache có bị giới hạn theo runner, project hoặc namespace không?
- Có chính sách lifecycle để dọn cache cũ không?
- Dung lượng và thời gian truyền archive có lớn hơn lợi ích tiết kiệm không?

Cache key giống nhau không có nghĩa mọi runner tự động thấy cùng một archive. Nếu không có shared cache, hãy coi cache hit giữa các máy là không bảo đảm. Pipeline vẫn phải chạy đúng khi job được chuyển sang runner khác.

## 11. An toàn khi chọn đường dẫn và chia sẻ cache

Cache có thể được tạo bởi job từ branch hoặc merge request khác. Nếu job có quyền cao tải cache do mã không tin cậy tạo ra, dữ liệu cache có thể bị thay đổi có chủ đích hoặc chứa file độc hại. Rủi ro này đặc biệt đáng chú ý khi cache được dùng bởi job deploy hoặc job chạy với credentials đặc quyền.

Các nguyên tắc an toàn:

- Không cache secrets, token, private key, kubeconfig hoặc file cấu hình chứa thông tin xác thực.
- Không dùng `cache:untracked: true` nếu không kiểm soát được file untracked; tùy chọn này có thể đưa nhiều file không dự kiến vào archive.
- Chỉ cache các đường dẫn cụ thể, không cache toàn bộ workspace hoặc thư mục home.
- Tách cache theo toolchain và nền tảng khi nội dung không tương thích.
- Kiểm tra thiết lập phân tách cache giữa protected và non-protected branches của GitLab instance; không giả định mọi project đều dùng cùng chính sách.
- Không để job deploy có quyền đặc biệt phụ thuộc vào cache có thể bị pipeline không tin cậy ghi.
- Dùng lockfile và package registry đáng tin cậy; cache không thay thế xác minh checksum hoặc chữ ký package.
- Đặt lifecycle và giới hạn dung lượng để cache cũ không tích lũy vô hạn.

Cache nên chứa dữ liệu tăng tốc, không chứa dữ liệu làm căn cứ duy nhất để quyết định quyền hoặc tính toàn vẹn của bản phát hành.

## 12. Đo hiệu quả và xử lý cache miss

Không phải cache nào cũng giúp pipeline nhanh hơn. Runner phải tải archive cache, giải nén, rồi có thể tải lên archive mới. Với thư mục lớn hoặc nhiều file nhỏ, thời gian đóng gói và truyền cache có thể lớn hơn thời gian tải dependency từ registry.

Khi đánh giá, so sánh:

- Thời gian restore cache.
- Thời gian cài dependency khi cache hit và cache miss.
- Thời gian đóng gói và upload cache.
- Kích thước archive.
- Tỷ lệ cache hit giữa các pipeline và runner.
- Số lượng cache key được tạo và tốc độ tăng dung lượng.

Một số triệu chứng phổ biến:

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Luôn cache miss | Key thay đổi mỗi commit hoặc file dùng trong `key:files` không ổn định. | Dùng lockfile và prefix toolchain ổn định. |
| Cache có nhưng job không thấy | Runner khác máy, local cache không được chia sẻ hoặc backend lỗi. | Kiểm tra runner cache backend và quyền storage. |
| Cache restore lâu hơn cài package | Archive quá lớn hoặc chứa nhiều file nhỏ. | Thu hẹp `paths`, bỏ thư mục ít giá trị và đo lại. |
| Dùng cache cũ sau khi đổi dependency | Key không phản ánh lockfile hoặc toolchain. | Đưa lockfile vào key và cập nhật prefix khi thay runtime. |
| Các job ghi đè cache lẫn nhau | Nhiều writer song song cùng key. | Dùng một job push, các job còn lại pull; hoặc tách key theo job. |
| Job thất bại khi không có cache | Script phụ thuộc cache như dữ liệu bắt buộc. | Thiết kế để package manager tải lại dependency khi cache rỗng. |
| Job deploy nhận dữ liệu sai từ cache | Dùng cache để chuyển output giữa job hoặc cache bị ghi bởi nguồn không tin cậy. | Dùng artifact cho output và giới hạn nguồn có quyền ghi cache. |

Để kiểm tra cache miss, xem log job ở phần restore cache và upload cache. Log cho biết key được yêu cầu, có tìm thấy archive hay không và thao tác lưu có thành công không. Không nên kết luận cache hỏng chỉ vì job vẫn tải package; package manager có thể tiếp tục tải từ registry khi cache không có dữ liệu.

## 13. Ví dụ tổng hợp cho pipeline Node.js

Ví dụ sau dùng một cache npm theo lockfile, job lint và test chỉ đọc cache, còn job build lưu đầu ra bằng artifact:

```yaml
stages:
  - prepare
  - verify
  - package

.node_job:
  image: node:22-alpine
  cache:
    key:
      prefix: "npm-node22-linux"
      files:
        - package-lock.json
    paths:
      - .npm/
    policy: pull

prepare_dependencies:
  extends: .node_job
  stage: prepare
  cache:
    key:
      prefix: "npm-node22-linux"
      files:
        - package-lock.json
    paths:
      - .npm/
    policy: pull-push
  script:
    - npm ci --cache .npm --prefer-offline

lint:
  extends: .node_job
  stage: verify
  needs:
    - prepare_dependencies
  script:
    - npm ci --cache .npm --prefer-offline
    - npm run lint

unit_test:
  extends: .node_job
  stage: verify
  needs:
    - prepare_dependencies
  script:
    - npm ci --cache .npm --prefer-offline
    - npm test

build:
  extends: .node_job
  stage: package
  needs:
    - lint
    - unit_test
  script:
    - npm ci --cache .npm --prefer-offline
    - npm run build
  artifacts:
    paths:
      - dist/
    expire_in: 1 week
```

Trong pipeline này:

- `prepare_dependencies` là job ghi cache npm sau khi cài package.
- `lint` và `unit_test` khôi phục cache bằng policy `pull`, không ghi đè archive dùng chung.
- `build` chờ hai bước kiểm tra thành công và tạo `dist/` thành artifact.
- Cache chỉ chứa dữ liệu tải package; `dist/` là đầu ra của build nên được lưu bằng artifact.

Ví dụ giả định repository có `package-lock.json`, các script npm tương ứng và runner hỗ trợ image Node.js. Cache hit giúp giảm tải mạng; khi cache miss, `npm ci` vẫn phải cài dependency theo lockfile và pipeline vẫn hoạt động đúng.

## 14. Nguyên tắc chọn cache path

- Cache thư mục package download hoặc dữ liệu trung gian có thể tái tạo của build tool.
- Chuyển cache mặc định của công cụ vào thư mục nằm trong `CI_PROJECT_DIR`.
- Dùng `cache:paths` cụ thể; tránh cache toàn bộ workspace, home hoặc file untracked không kiểm soát.
- Dùng lockfile trong `cache:key:files` để cache thay đổi khi dependency thay đổi.
- Thêm prefix phản ánh phiên bản toolchain và nền tảng khi dữ liệu cache phụ thuộc chúng.
- Dùng `pull` cho job đọc chung, `push` cho job cập nhật riêng và `pull-push` khi job cần cả hai.
- Dùng fallback key có cùng mức tương thích và luôn chấp nhận trường hợp cache miss.
- Dùng artifact để chuyển đầu ra bắt buộc giữa các job; không dùng cache như kho lưu trữ phát hành.
- Kiểm tra distributed cache nếu job chạy trên nhiều runner.
- Không lưu secrets hoặc để job không tin cậy ghi cache được job đặc quyền sử dụng.
- Đo thời gian restore, cài dependency, upload và dung lượng trước khi mở rộng cache.

Chọn đúng cache path giúp GitLab CI/CD tái sử dụng package và dữ liệu dựng có thể tạo lại mà vẫn giữ được tính nhất quán của đầu ra. Khi key phản ánh dependency và toolchain, policy phù hợp với vai trò job, còn artifact giữ các file cần chuyển giao, pipeline có thể chạy nhanh hơn mà không phụ thuộc vào cache để bảo đảm tính đúng đắn.
