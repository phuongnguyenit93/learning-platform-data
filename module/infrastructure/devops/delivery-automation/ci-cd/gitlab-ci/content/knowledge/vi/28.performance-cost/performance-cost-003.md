# Tận dụng cache phụ thuộc và giảm tải artifact không cần thiết

Pipeline CI/CD thường lặp lại những thao tác tốn thời gian: tải package từ registry, cài dependency, biên dịch và chuyển file build giữa các job. Nếu không tổ chức dữ liệu hợp lý, Runner phải tải lại cùng dependency ở mỗi lần chạy, lưu nhiều bản artifact không cần thiết và truyền những thư mục lớn qua mạng. Kết quả là pipeline chậm hơn, tiêu tốn dung lượng lưu trữ và làm tăng chi phí vận hành.

GitLab CI/CD cung cấp hai cơ chế chính để quản lý dữ liệu giữa các job: cache và artifacts. Cache giữ dữ liệu có thể tái tạo, thường là package đã tải hoặc kết quả trung gian giúp lần chạy sau nhanh hơn. Artifacts lưu đầu ra cụ thể của một job để job khác sử dụng, người dùng tải xuống hoặc hệ thống giữ lại làm bằng chứng của lần build. Hiểu đúng sự khác nhau này giúp pipeline vừa nhanh, vừa có thể tái lập và kiểm soát được chi phí.

Bài học này thuộc module thực hành thiết kế pipeline GitLab CI/CD bằng .gitlab-ci.yml, từ job, stage, rule và runner đến build, kiểm thử, đóng gói và triển khai. Trong chương Hiệu năng và chi phí, người học sẽ tận dụng cache phụ thuộc theo lockfile, lựa chọn cache key và policy phù hợp, giới hạn artifact theo nhu cầu thực tế và đo hiệu quả bằng thời gian, dung lượng lưu trữ cùng lưu lượng truyền tải.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt cache với artifacts theo mục đích, vòng đời và cách chia sẻ.
- Chọn dữ liệu phù hợp để cache và dữ liệu cần lưu dưới dạng artifact.
- Tạo cache key dựa trên lockfile và phiên bản runtime.
- Sử dụng fallback keys và cache policy để giảm tải cho Runner.
- Tổ chức job warm-up cache và các job chỉ đọc cache.
- Tránh ghi đè cache khi nhiều pipeline chạy song song.
- Giới hạn artifact bằng paths, exclude, expire_in, dependencies và needs:artifacts.
- Phân biệt artifacts:paths với artifacts:reports.
- Kiểm soát dữ liệu nhạy cảm, cache poisoning và quyền tải artifact.
- Đo thời gian tiết kiệm được so với chi phí khôi phục, nén, upload và lưu trữ.

## Cache và artifacts giải quyết hai bài toán khác nhau

Cache và artifacts đều có thể chuyển dữ liệu giữa các job hoặc lần chạy pipeline, nhưng mục đích của chúng khác nhau.

| Tiêu chí | Cache | Artifacts |
|---|---|---|
| Mục đích | Tăng tốc bằng cách tái sử dụng dữ liệu có thể tạo lại | Lưu đầu ra của job để chuyển giao, tải xuống hoặc kiểm tra |
| Ví dụ | Package cache, thư mục dependency đã tải, cache compiler | Binary, thư mục dist, package đã build, báo cáo test |
| Độ tin cậy | Best-effort; có thể mất hoặc không được khôi phục | Gắn với job/pipeline và được GitLab quản lý theo thời hạn |
| Phạm vi | Có thể dùng giữa nhiều pipeline nếu cache key và Runner backend phù hợp | Thường gắn với pipeline/job cụ thể |
| Nơi lưu | Runner local hoặc distributed cache backend | GitLab artifact storage |
| Thời điểm | Khôi phục trước script và lưu lại sau job theo policy | Tạo sau khi job chạy và upload theo cấu hình |
| Cách chọn | Cache key, paths, policy và fallback keys | paths, reports, expire_in, dependencies hoặc needs |
| Vai trò trong release | Hỗ trợ build nhanh | Chuyển chính sản phẩm đã build và kiểm thử |

Một quy tắc hữu ích: nếu xóa dữ liệu đó mà pipeline vẫn có thể tạo lại đúng kết quả, dữ liệu có thể phù hợp với cache. Nếu job sau cần chính xác đầu ra của job trước, hoặc cần lưu bằng chứng để kiểm tra và phát hành, hãy dùng artifacts hoặc registry/package repository.

Cache paths và artifact paths không nên trùng nhau. GitLab khôi phục cache trước rồi mới khôi phục artifacts; nếu hai cơ chế ghi vào cùng một thư mục, artifact có thể ghi đè file cache và khiến kết quả khó dự đoán.

Ví dụ:

- Thư viện npm đã tải về: cache thư mục .npm.
- File dist/ được build từ source: artifact.
- Image container đã push: lưu trong Container Registry; manifest chứa digest có thể là artifact.
- Báo cáo kiểm thử: artifacts:reports và có thể kèm artifacts:paths nếu cần tải file trực tiếp.
- File .env chứa token: không cache và không upload thành artifact.

Cache không phải kho lưu trữ release. Artifacts không nên bị dùng như một cache dependency dài hạn nếu mục đích chỉ là tránh tải lại package.

## Cách GitLab khôi phục và lưu cache

Khi một job bắt đầu, Runner cố gắng khôi phục cache có key phù hợp trước khi thực thi script. Sau khi job kết thúc, Runner có thể upload lại các đường dẫn cache tùy thuộc cache policy và cache:when. Cache paths phải nằm trong project directory; GitLab không dùng cache để liên kết file bên ngoài workspace của project.

Một cấu hình cơ bản:

~~~yaml
build:
  stage: build
  cache:
    key: project-dependencies
    paths:
      - .cache/
  script:
    - ./ci/build.sh
~~~

Trong ví dụ, Runner khôi phục nội dung cache có key project-dependencies vào workspace rồi chạy script. Sau job, cache được upload theo policy mặc định. Nếu một pipeline khác dùng cùng key và có quyền truy cập cache tương ứng, Runner có thể khôi phục dữ liệu đó.

Các điểm cần nhớ:

- Cache paths được tính tương đối từ thư mục project của job, thường là CI_PROJECT_DIR.
- Cache có thể không tồn tại ở lần chạy đầu tiên hoặc sau khi bị xóa.
- Cache có thể không được chia sẻ giữa Runner nếu chúng không dùng cùng backend cache hoặc không cấu hình distributed cache.
- Cache của GitLab không được chia sẻ trực tiếp giữa các project khác nhau; dùng Package Registry nếu cần phân phối package giữa project.
- Cache không bảo đảm được khôi phục trong mọi lần chạy; script phải hoạt động được khi cache miss.
- Nhiều job cùng upload một cache key có thể ghi đè nội dung của nhau.
- Không đặt dữ liệu bắt buộc để triển khai hoặc rollback duy nhất trong cache.

Với Runner tự quản lý, cache có thể nằm trên local disk hoặc distributed cache backend như object storage. Nếu job luân phiên giữa nhiều máy Runner, cấu hình distributed cache phù hợp giúp tránh tải dependency lại trên từng máy. Tuy vậy, distributed cache cũng phát sinh chi phí lưu trữ, request và truyền dữ liệu.

## Chọn dữ liệu phù hợp để cache

Ưu tiên cache dữ liệu tốn thời gian tải hoặc tính toán lại nhưng có thể tái tạo:

| Hệ sinh thái | Dữ liệu thường cache | Gợi ý |
|---|---|---|
| npm | .npm/ | Lưu package tarball; dùng npm ci để cài theo lockfile |
| pnpm | Store directory của pnpm | Đảm bảo đường dẫn store ổn định trong project hoặc Runner |
| Yarn | Cache directory của Yarn | Đồng bộ cache mode với phiên bản Yarn |
| Python/pip | .cache/pip/ | Đặt PIP_CACHE_DIR bên trong project directory |
| Poetry | Cache package của Poetry | Key theo poetry.lock và phiên bản Python |
| Maven | .m2/repository/ | Key theo pom và JDK/toolchain phù hợp |
| Gradle | Cache dependency của Gradle | Phân biệt dependency cache với build cache |
| Go | GOMODCACHE hoặc GOCACHE | Key theo go.sum, phiên bản Go và hệ điều hành |
| Rust/Cargo | Registry/git cache hoặc target cache có chọn lọc | Phân biệt package source với file build phụ thuộc target |

Không phải thư mục lớn nào cũng nên cache. Ví dụ node_modules có thể chứa rất nhiều file nhỏ, chi phí nén và giải nén có thể lớn hơn thời gian cài đặt từ package cache. Thư mục target của Rust hoặc Gradle có thể phụ thuộc hệ điều hành, kiến trúc, compiler và build flags; chia sẻ không đúng phạm vi có thể gây lỗi khó tái hiện.

Trước khi cache một đường dẫn, hãy hỏi:

1. Dữ liệu có thể tạo lại từ source và dependency manifest không?
2. Việc tạo lại có thực sự tốn thời gian hoặc tài nguyên đáng kể không?
3. Cache có tương thích giữa các branch, Runner, OS và runtime không?
4. Dữ liệu có chứa credentials hoặc thông tin riêng tư không?
5. Chi phí nén, tải, giải nén và lưu trữ có thấp hơn lợi ích không?

## Cache key theo lockfile

Cache key quyết định nhóm job nào có thể dùng chung cache. Nếu dùng một key cố định cho mọi thay đổi, dependency cũ có thể tồn tại trong cache sau khi lockfile thay đổi. Nếu key thay đổi ở mọi commit, cache bị phân mảnh và ít được tái sử dụng.

GitLab hỗ trợ cache:key:files để tạo key dựa trên nội dung file. Khi lockfile thay đổi, key thay đổi và Runner tạo một cache mới:

~~~yaml
variables:
  NPM_CONFIG_CACHE: "$CI_PROJECT_DIR/.npm"

install_dependencies:
  stage: build
  image: node:22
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
~~~

Trong ví dụ:

- package-lock.json xác định phiên bản dependency được giải quyết.
- prefix phân biệt cache theo runtime hoặc môi trường build.
- .npm/ chứa package cache, không phải sản phẩm release.
- npm ci vẫn cài dependency theo lockfile; cache chỉ giúp giảm lượt tải từ registry.
- pull-push cho phép job khôi phục cache và upload lại dữ liệu mới sau khi chạy.

Không dùng cache để thay thế lockfile. Nếu package-lock.json không có trong repository, cần giải quyết vấn đề quản lý dependency trước khi dựa vào cache key.

### Kết hợp lockfile với runtime

Một lockfile giống nhau chưa chắc tạo ra cache build tương thích nếu job dùng runtime hoặc kiến trúc khác. Ví dụ, package có thể chứa binary native phụ thuộc Node.js, Python, OS hoặc CPU architecture. Hãy thêm prefix phù hợp:

~~~yaml
cache:
  key:
    prefix: "python311-linux-amd64"
    files:
      - requirements.lock
  paths:
    - .cache/pip/
~~~

Prefix nên mô tả những yếu tố làm thay đổi khả năng tương thích, chẳng hạn hệ điều hành, kiến trúc, runtime major/minor hoặc package manager. Không thêm commit SHA vào mọi key nếu mục tiêu là chia sẻ cache giữa các commit có cùng dependency; cách đó sẽ làm cache miss thường xuyên.

## Fallback keys khi cache chính chưa có

Khi key mới chưa tồn tại, GitLab có thể thử các fallback keys đã khai báo trước khi job tiếp tục mà không có cache. Fallback giúp một branch mới dùng tạm cache từ branch mặc định hoặc cache nền có cùng runtime.

Ví dụ:

~~~yaml
install_dependencies:
  stage: build
  image: node:22
  cache:
    key: "npm-node22-$CI_COMMIT_REF_SLUG"
    fallback_keys:
      - "npm-node22-$CI_DEFAULT_BRANCH"
      - "npm-node22-shared"
    paths:
      - .npm/
    policy: pull-push
  script:
    - npm ci --cache .npm --prefer-offline
~~~

Fallback là dữ liệu khởi đầu để giảm thời gian tải package; job vẫn phải kiểm tra dependency theo lockfile hiện tại. Mỗi fallback key chỉ có tác dụng khi đã có job khác tạo cache bằng đúng key đó; nếu không, GitLab thử lần lượt rồi tiếp tục không có cache. Mỗi cache entry hỗ trợ tối đa năm fallback keys. Không dùng fallback để khôi phục thư mục build có thể chứa binary không tương thích hoặc dữ liệu của một release khác.

Nếu nhiều branch dùng chung fallback key và đều upload lại, cache có thể bị ghi đè liên tục. Một cách an toàn hơn là để job warm-up của branch mặc định quản lý cache nền, còn các job khác chỉ pull.

## Cache policy: pull-push, pull và push

Cache policy điều khiển việc job khôi phục và upload cache:

| Policy | Khôi phục cache | Upload cache | Trường hợp dùng |
|---|---:|---:|---|
| pull-push | Có | Có | Job chuẩn bị hoặc cập nhật cache |
| pull | Có | Không | Job chỉ đọc cache, thường là test hoặc build song song |
| push | Không | Có | Job tạo/cập nhật cache mà không cần khôi phục trước |

Nếu nhiều job chạy song song và cùng dùng một cache key, để tất cả job pull-push có thể tạo nhiều lần upload và ghi đè nhau. Một mẫu phổ biến là một job chuẩn bị cache, còn các job tiêu thụ chỉ dùng pull:

~~~yaml
stages:
  - prepare
  - test

cache_dependencies:
  stage: prepare
  image: node:22
  variables:
    NPM_CONFIG_CACHE: "$CI_PROJECT_DIR/.npm"
  cache:
    key:
      prefix: "npm-node22"
      files:
        - package-lock.json
    paths:
      - .npm/
    policy: pull-push
  script:
    - npm ci --cache .npm --prefer-offline

unit_test:
  stage: test
  image: node:22
  variables:
    NPM_CONFIG_CACHE: "$CI_PROJECT_DIR/.npm"
  cache:
    key:
      prefix: "npm-node22"
      files:
        - package-lock.json
    paths:
      - .npm/
    policy: pull
  script:
    - npm ci --cache .npm --prefer-offline
    - npm test

lint:
  stage: test
  image: node:22
  variables:
    NPM_CONFIG_CACHE: "$CI_PROJECT_DIR/.npm"
  cache:
    key:
      prefix: "npm-node22"
      files:
        - package-lock.json
    paths:
      - .npm/
    policy: pull
  script:
    - npm ci --cache .npm --prefer-offline
    - npm run lint
~~~

Job cache_dependencies chạy trước stage test và cập nhật cache. unit_test và lint khôi phục cùng key nhưng không upload lại. Mỗi job vẫn chạy npm ci để tạo node_modules chính xác theo lockfile. Nếu cache chưa có hoặc không thể tải, npm ci vẫn có thể lấy package từ registry.

Job chuẩn bị cache không phải lúc nào cũng có lợi. Với project nhỏ hoặc pipeline chỉ có một job cài dependency, một cấu hình pull-push đơn giản có thể nhanh hơn việc tạo thêm stage. Hãy đo trước khi thêm job warm-up.

### cache:when

cache:when điều khiển khi nào cache được upload sau job:

- on_success: upload khi job thành công; đây là hành vi mặc định.
- on_failure: upload khi job thất bại.
- always: upload sau cả thành công và thất bại.

Ví dụ:

~~~yaml
build:
  cache:
    key: "compiler-cache"
    paths:
      - .compiler-cache/
    when: on_success
  script:
    - ./ci/build.sh
~~~

Không nên upload cache lỗi hoặc dữ liệu dở dang chỉ để giữ cache mới nhất. Nếu job thất bại do dependency download bị gián đoạn, cache on_failure có thể lưu một trạng thái chưa hoàn chỉnh. Chỉ dùng always hoặc on_failure khi dữ liệu vẫn an toàn và có thể tái sử dụng.

## Cache cho nhiều hệ sinh thái

### Python với pip

Đặt cache trong project directory để Runner có thể lưu:

~~~yaml
install_python_dependencies:
  stage: build
  image: python:3.12
  variables:
    PIP_CACHE_DIR: "$CI_PROJECT_DIR/.cache/pip"
  cache:
    key:
      prefix: "pip-py312-linux"
      files:
        - requirements.lock
    paths:
      - .cache/pip/
    policy: pull-push
  script:
    - pip install -r requirements.lock
~~~

requirements.lock cần pin phiên bản dependency theo cách phù hợp với dự án. Nếu dùng Poetry hoặc uv, cache path và lockfile sẽ khác; hãy dùng đúng cache directory của package manager thay vì cache tùy tiện toàn bộ home directory.

### Maven

Maven thường lưu dependency đã tải trong .m2/repository. Có thể cache theo pom và JDK:

~~~yaml
maven_test:
  stage: test
  image: maven:3.9-eclipse-temurin-21
  cache:
    key:
      prefix: "maven-jdk21"
      files:
        - pom.xml
    paths:
      - .m2/repository/
    policy: pull-push
  variables:
    MAVEN_OPTS: "-Dmaven.repo.local=$CI_PROJECT_DIR/.m2/repository"
  script:
    - mvn --batch-mode test
~~~

Nếu project có nhiều module hoặc parent POM, key cần phản ánh các file có thể làm thay đổi dependency resolution. Với nhiều file cấu hình, có thể tạo một file dependency fingerprint trong job chuẩn bị hoặc dùng cache key phù hợp với cấu trúc repository. Không để cache dùng chung giữa các JDK hoặc kiến trúc không tương thích.

### Go

Go có module cache và build cache. Hai cache này có vòng đời và điều kiện tương thích khác nhau:

~~~yaml
go_test:
  stage: test
  image: golang:1.24
  variables:
    GOMODCACHE: "$CI_PROJECT_DIR/.cache/go-mod"
    GOCACHE: "$CI_PROJECT_DIR/.cache/go-build"
  cache:
    key:
      prefix: "go124-linux-amd64"
      files:
        - go.sum
    paths:
      - .cache/go-mod/
      - .cache/go-build/
    policy: pull-push
  script:
    - go test ./...
~~~

Module cache chủ yếu chứa module đã tải; build cache chứa kết quả biên dịch phụ thuộc toolchain và môi trường. Nếu cache build quá lớn hoặc tỷ lệ hit thấp, chỉ giữ module cache có thể tiết kiệm chi phí hơn.

## Cache không phải artifacts: các lỗi thiết kế thường gặp

Một số trường hợp dễ dùng nhầm hai cơ chế:

| Tình huống | Cách phù hợp | Lý do |
|---|---|---|
| Tái sử dụng package đã tải trong lần chạy sau | Cache | Có thể tải lại từ package registry |
| Chuyển dist/ từ job build sang job deploy | Artifact | Job deploy cần đúng đầu ra của lần build này |
| Lưu image để triển khai nhiều môi trường | Container Registry | Image cần định danh và vòng đời release rõ |
| Chuyển manifest chứa image digest | Artifact hoặc package registry | Manifest thuộc về release cụ thể |
| Lưu log test và coverage report | artifacts:reports và/hoặc paths | Là bằng chứng của lần chạy |
| Lưu token để job sau dùng | Secret manager/CI variable theo quyền | Cache và artifact không phải kho secrets |
| Lưu thư mục tạm để job sau dùng trong cùng pipeline | Artifact nếu là đầu ra cần thiết; cache nếu chỉ tăng tốc | Chọn theo tính đúng đắn và vòng đời |

Nếu job deploy lấy binary từ cache, một cache key cũ có thể khiến nó triển khai nhầm phiên bản. Luôn dùng artifact hoặc registry có định danh release để chuyển giao sản phẩm.

## Giảm tải artifacts

Artifacts có giá trị vì giữ đầu ra của job, nhưng upload và download quá nhiều dữ liệu làm tăng thời gian pipeline và dung lượng lưu trữ. Hãy chỉ lưu file mà job sau hoặc người review thật sự cần.

Ví dụ cấu hình artifact tối thiểu:

~~~yaml
build_application:
  stage: build
  script:
    - npm ci
    - npm run build
  artifacts:
    name: "app-$CI_COMMIT_SHORT_SHA"
    paths:
      - dist/
      - release-manifest.yml
    expire_in: 1 week
~~~

Chỉ thư mục dist và manifest được upload. Không upload node_modules, toàn bộ workspace, cache package hoặc file log debug không cần thiết.

### Chọn paths và exclude

artifacts:paths xác định các đường dẫn cần upload, tương đối với project directory. Có thể dùng patterns để chọn file cụ thể. artifacts:exclude loại các file không cần thiết khỏi đường dẫn đã chọn.

~~~yaml
test:
  stage: test
  script:
    - ./ci/test.sh
  artifacts:
    when: always
    paths:
      - reports/
    exclude:
      - reports/raw-traces/**/*
      - reports/screenshots/**/*.tmp
    expire_in: 3 days
~~~

Ví dụ giữ báo cáo tổng hợp nhưng bỏ raw traces và file tạm có dung lượng lớn. Cần kiểm tra pattern exclude khớp đúng file trong artifact; đừng loại nhầm file mà người điều tra sự cố cần.

Các pattern trong artifacts:exclude không tự loại đệ quy toàn bộ nội dung của một thư mục. Hãy chỉ rõ pattern cho file con, chẳng hạn dùng **/* khi cần khớp các cấp thư mục bên dưới.

Không dùng paths quá rộng như . hoặc toàn bộ project nếu chỉ cần dist/. Những thư mục như .git, node_modules, .cache, coverage raw data hoặc build intermediates có thể làm artifact phình to nhanh.

### Đặt expire_in theo mục đích

expire_in đặt thời hạn lưu artifact. Chọn thời hạn theo mục đích:

| Loại artifact | Thời hạn gợi ý | Lý do |
|---|---|---|
| File trung gian chỉ dùng giữa các job | Vài giờ đến vài ngày | Không cần lưu lâu sau pipeline |
| Test report và coverage | Vài ngày đến vài tuần | Hỗ trợ review và điều tra |
| Package build thử trên branch | Vài ngày | Dọn nhanh để giảm dung lượng |
| Release manifest và bằng chứng phát hành | Theo chính sách audit/hỗ trợ | Cần tra cứu khi rollback |
| Binary/image production | Theo retention của registry/package store | Cần lưu lâu hơn artifact trung gian |

Các giá trị chỉ là điểm bắt đầu; thời hạn thực tế phụ thuộc quy định lưu trữ và khả năng khôi phục. Nếu bật Keep artifacts from most recent successful jobs, GitLab giữ artifacts của pipeline mới nhất trên mỗi ref và pipeline thành công gần nhất nếu đó là hai pipeline khác nhau, bất kể expire_in. Hãy kiểm tra cài đặt project/instance thay vì giả định hết hạn luôn đồng nghĩa bị xóa ngay.

Đối với sản phẩm release cần rollback nhiều tháng, lưu image trong Container Registry hoặc package trong Package Registry với retention phù hợp. Không dựa vào artifact trung gian ngắn hạn để giữ bản phát hành duy nhất.

## Giới hạn artifact được tải xuống giữa các job

Theo mặc định, job có thể tải artifacts từ các job ở stage trước. Khi pipeline có nhiều job tạo output lớn, việc tải tất cả artifacts không cần thiết sẽ làm chậm job và tăng lưu lượng.

### Dùng dependencies

dependencies giới hạn những job ở stage trước mà job hiện tại tải artifacts:

~~~yaml
stages:
  - build
  - test
  - deploy

build_frontend:
  stage: build
  script:
    - ./ci/build-frontend.sh
  artifacts:
    paths:
      - frontend-dist/

build_docs:
  stage: build
  script:
    - ./ci/build-docs.sh
  artifacts:
    paths:
      - docs-site/

test_frontend:
  stage: test
  dependencies:
    - build_frontend
  script:
    - ./ci/test-frontend-dist.sh frontend-dist/

deploy_frontend:
  stage: deploy
  dependencies:
    - build_frontend
  script:
    - ./ci/deploy-frontend.sh frontend-dist/
~~~

test_frontend và deploy_frontend chỉ tải artifact từ build_frontend, không tải docs-site từ build_docs. dependencies không thay đổi thứ tự stage; nó chỉ điều khiển artifacts được tải từ stage trước.

Nếu job không cần artifact nào từ stage trước, có thể dùng dependencies: []:

~~~yaml
lint:
  stage: test
  dependencies: []
  script:
    - npm run lint
~~~

### Dùng needs:artifacts trong DAG

Với needs, job khai báo dependency trực tiếp và có thể bắt đầu sớm hơn khi các dependency đã hoàn tất. Mặc định, job được khai báo trong needs có thể gửi artifacts cho job tiêu thụ; đặt artifacts: false nếu chỉ cần quan hệ phụ thuộc mà không cần tải file.

~~~yaml
build_app:
  stage: build
  script:
    - ./ci/build.sh
  artifacts:
    paths:
      - dist/

security_scan:
  stage: test
  needs:
    - job: build_app
      artifacts: false
  script:
    - ./ci/scan-source.sh

deploy_app:
  stage: deploy
  needs:
    - job: build_app
      artifacts: true
    - job: security_scan
      artifacts: false
  script:
    - ./ci/deploy.sh dist/
~~~

deploy_app tải dist từ build_app và chỉ đợi security_scan hoàn tất, không tải artifact từ security_scan. Ví dụ này minh họa quan hệ dữ liệu; trong project thực tế, cần xác định scanner phân tích source hay artifact và khai báo dependency phù hợp.

Khi đã dùng needs để chọn nguồn artifacts, không kết hợp dependencies cho cùng job. Dùng một cơ chế rõ ràng để tránh cấu hình khó dự đoán.

## Artifacts:paths và artifacts:reports

artifacts:paths lưu file thông thường để người dùng tải xuống hoặc job sau sử dụng. artifacts:reports khai báo loại báo cáo có cấu trúc để GitLab xử lý và hiển thị ở giao diện phù hợp.

Ví dụ:

~~~yaml
unit_test:
  stage: test
  script:
    - ./ci/test-with-junit.sh
  artifacts:
    reports:
      junit: reports/junit.xml
    expire_in: 1 week
~~~

reports:junit cho phép GitLab đọc kết quả test theo định dạng JUnit và report được upload bất kể job thành công hay thất bại nếu Runner hoàn tất được bước upload. Không cần đặt artifacts:when: always cho riêng reports vì report artifacts vốn được upload bất kể trạng thái job. Ví dụ không thêm paths vì GitLab chỉ cần đọc report. Nếu người dùng cần tải file XML trực tiếp, có thể thêm reports/junit.xml vào paths; lưu ý GitLab lưu thêm bản artifact cho đường dẫn đó.

Không phải mọi report đều cần thêm vào paths. Nếu GitLab chỉ cần đọc report và người dùng không cần tải file thô, khai báo reports có thể đủ. Nếu cần tải trực tiếp, thêm paths.

## Cache và artifacts có thể phối hợp

Một pipeline hiệu quả thường dùng cache cho dependency và artifacts cho sản phẩm build:

~~~yaml
stages:
  - build
  - test
  - deploy

build:
  stage: build
  image: node:22
  cache:
    key:
      prefix: "npm-node22"
      files:
        - package-lock.json
    paths:
      - .npm/
    policy: pull-push
  variables:
    NPM_CONFIG_CACHE: "$CI_PROJECT_DIR/.npm"
  script:
    - npm ci --cache .npm --prefer-offline
    - npm run build
  artifacts:
    paths:
      - dist/
      - release-manifest.yml
    expire_in: 1 week

test:
  stage: test
  image: node:22
  variables:
    NPM_CONFIG_CACHE: "$CI_PROJECT_DIR/.npm"
  cache:
    key:
      prefix: "npm-node22"
      files:
        - package-lock.json
    paths:
      - .npm/
    policy: pull
  needs:
    - job: build
      artifacts: true
  script:
    - npm ci --cache .npm --prefer-offline
    - npm test
    - ./ci/test-built-output.sh dist/

deploy:
  stage: deploy
  needs:
    - job: build
      artifacts: true
    - job: test
      artifacts: false
  script:
    - ./ci/deploy-artifact.sh dist/ release-manifest.yml
~~~

Ở đây cache .npm/ giảm thời gian tải package. Artifact dist/ và release-manifest.yml là đầu ra cụ thể của job build. Job test và deploy chỉ nhận đúng artifact từ build. Job deploy không tải thêm artifacts từ test.

Ví dụ rút gọn này giả định job test có thể cài dependency lại từ package cache và chạy kiểm thử đầu ra build. Nếu cần chia sẻ node_modules hoặc test report, hãy xác định rõ dữ liệu đó có phải đầu ra cần chuyển giao hay chỉ là dữ liệu có thể tạo lại.

## Cache cho Docker/BuildKit và layer image

Khi build container image, cache package của ứng dụng và cache layer của Dockerfile là hai lớp khác nhau. BuildKit có thể lưu cache layer vào registry hoặc backend phù hợp. Ví dụ khung với buildx:

~~~sh
docker buildx build \
  --cache-from type=registry,ref="$CI_REGISTRY_IMAGE:buildcache" \
  --cache-to type=registry,ref="$CI_REGISTRY_IMAGE:buildcache",mode=max \
  --tag "$CI_REGISTRY_IMAGE:$CI_COMMIT_SHA" \
  --push .
~~~

Đây là cache backend của BuildKit, không phải GitLab cache paths. Cần xác thực registry, kiểm soát ai có quyền ghi tag buildcache và chọn chiến lược key/branch để tránh job không tin cậy ghi đè cache dùng cho release. Image được phát hành vẫn cần tag/digest riêng; cache layer không phải artifact release.

Nếu Dockerfile đặt các bước thay đổi thường xuyên trước bước cài dependency, cache layer có thể bị vô hiệu hóa thường xuyên. Đặt các bước ít thay đổi như copy lockfile và cài dependency trước khi copy toàn bộ source, khi điều đó phù hợp với quy trình build.

## Đo hiệu quả và chi phí

Cache có lợi khi thời gian tải và tạo lại dữ liệu lớn hơn chi phí khôi phục, nén và upload cache. Một cache lớn nhưng ít được dùng có thể làm pipeline chậm hơn.

Có thể so sánh:

~~~text
Thời gian không cache = T_cold
Thời gian có cache = T_restore + T_work_with_cache + T_save
Lợi ích thời gian = T_cold - (T_restore + T_work_with_cache + T_save)
~~~

Nếu lợi ích thời gian không dương, hãy giảm kích thước cache, đổi cache path hoặc bỏ cache đó. Khi đánh giá, lấy nhiều lần chạy đại diện thay vì chỉ một lần có cache nóng.

Theo dõi các chỉ số:

- Thời gian job trước và sau khi bật cache.
- Tỷ lệ cache hit/miss và số lần fallback.
- Dung lượng cache được upload và tải xuống.
- Thời gian nén/giải nén và mức CPU của Runner.
- Dung lượng artifact theo job và pipeline.
- Lưu lượng tải artifact giữa các stage.
- Thời gian giữ artifact và tốc độ tăng storage.
- Số lần job lỗi do cache hoặc artifact.

Đối với artifacts, ưu tiên giảm dữ liệu trước khi upload. Một file zip rất lớn vẫn tốn thời gian tạo, upload, lưu và tải xuống. Chỉ nén nếu định dạng đầu ra hoặc thao tác truyền tải cần nó; GitLab Runner vốn đã có cơ chế đóng gói artifact.

### Ước lượng dung lượng lưu trữ

Có thể ước lượng sơ bộ dung lượng artifacts:

~~~text
Dung lượng lưu = kích thước artifact trung bình
               x số pipeline giữ lại
               x số loại artifact mỗi pipeline
~~~

Đây là ước lượng chưa tính bản sao, overhead metadata, mức nén, cache backend hoặc chính sách giữ pipeline mới nhất. Dùng số liệu thực tế từ project/instance để dự báo. Nếu dung lượng tăng nhanh, giảm paths, rút ngắn expire_in cho output tạm và chuyển release dài hạn sang registry phù hợp.

## Bảo mật cache và artifacts

Cache có thể được tạo từ mã nguồn và dependency do contributor cung cấp. Nếu job không tin cậy có thể ghi vào cache key dùng chung với job phát hành, cache poisoning có thể làm thay đổi file được khôi phục ở lần chạy sau.

Các nguyên tắc:

- Không cache secret, private key, file .env, token hoặc cấu hình registry chứa password.
- Không upload secrets trong artifacts hoặc test reports.
- Tách cache key theo runtime, hệ điều hành và mức độ tin cậy khi cần.
- Không cho pipeline từ fork ghi cache mà pipeline protected branch dùng làm đầu vào đáng tin cậy.
- Kiểm tra thiết lập phân tách cache protected/non-protected của GitLab và Runner.
- Giới hạn quyền đọc artifact nhạy cảm và đặt thời hạn lưu phù hợp.
- Không dùng cache làm nguồn xác thực hoặc làm bằng chứng provenance.
- Dùng artifact hoặc registry có kiểm tra digest/chữ ký cho sản phẩm release.

GitLab mặc định bật cơ chế tách cache của protected và non-protected refs. Cache key có thể nhận hậu tố tương ứng; quản trị viên project có thể thay đổi thiết lập này. Chi tiết hậu tố còn phụ thuộc phiên bản GitLab và quyền của người khởi chạy pipeline. Không tắt cơ chế tách chỉ để tăng cache hit nếu contributor không được tin cậy có thể ghi vào cache dùng cho release.

Artifacts cũng có thể chứa dữ liệu nhạy cảm: test report, crash dump, source map, log request hoặc file cấu hình. Chỉ upload những gì cần cho công việc, giới hạn quyền tải và xóa theo retention policy.

## Lỗi thường gặp và cách khắc phục

### Cache luôn miss

Kiểm tra cache key có thay đổi theo commit không, lockfile có tồn tại đúng đường dẫn không, prefix runtime có giống giữa các job không và Runner có dùng chung backend cache không. Kiểm tra fallback key có được khai báo đúng.

### Cache được tải nhưng không giúp nhanh hơn

Đo thời gian restore, giải nén và save. Cache có thể quá lớn hoặc chứa nhiều file nhỏ. Thử chỉ cache package download directory thay vì toàn bộ thư mục dependency đã cài.

### Nhiều job ghi đè cache của nhau

Dùng một job pull-push để cập nhật cache và các job còn lại dùng pull. Tách key theo runtime/lockfile hoặc theo mức độ tin cậy.

### Dependency thay đổi nhưng cache cũ vẫn được dùng

Tạo key từ lockfile bằng cache:key:files. Không dùng key cố định nếu nội dung dependency thay đổi theo lockfile. Đảm bảo package manager vẫn kiểm tra và cài theo lockfile.

### Job deploy không tìm thấy file build

Kiểm tra job build đã khai báo artifacts:paths, artifact còn hạn và job deploy có lấy artifact từ đúng job không. Nếu dùng needs, kiểm tra artifacts: true; nếu dùng dependencies, xác nhận job build nằm trong danh sách.

### Job tải quá nhiều artifacts

Giới hạn dependencies hoặc dùng needs:artifacts. Đặt dependencies: [] nếu job không cần artifact từ stage trước. Thu hẹp artifacts:paths và loại file không cần.

### Artifact quá lớn hoặc hết hạn sớm

Kiểm tra paths có bao gồm node_modules, .git, .cache hoặc file debug không. Điều chỉnh expire_in theo mục đích và chuyển release dài hạn sang registry/package store.

### Test thất bại nhưng không có report

Kiểm tra artifacts:reports và artifacts:when. Report được khai báo đúng định dạng có thể được upload khi job thất bại; file thông thường trong paths cần when: always nếu muốn giữ sau lỗi.

### Cache làm lộ dữ liệu giữa các branch

Kiểm tra cache key, protected/non-protected separation và quyền Runner. Loại secret khỏi cache paths, tách cache theo trust boundary và không dùng cache từ pipeline không tin cậy làm đầu vào cho release.

## Quy trình tối ưu cache và artifacts

Khi cải thiện một pipeline hiện có, thực hiện theo thứ tự:

1. Đo thời gian job, kích thước cache và artifacts trước khi thay đổi.
2. Liệt kê dữ liệu được tải lại hoặc tạo lại ở mỗi pipeline.
3. Chọn package cache có thể tái tạo; bỏ thư mục không đem lại lợi ích.
4. Tạo cache key theo lockfile và runtime tương thích.
5. Chọn policy pull-push cho job quản lý cache; dùng pull cho job tiêu thụ song song.
6. Chỉ thêm fallback key khi có lợi ích và có ranh giới tin cậy phù hợp.
7. Giữ sản phẩm build, manifest và báo cáo cần thiết bằng artifacts hoặc registry.
8. Thu hẹp artifacts:paths, dùng exclude và đặt expire_in theo vòng đời dữ liệu.
9. Giới hạn artifact được tải bằng dependencies hoặc needs:artifacts.
10. Kiểm tra cache/artifact không chứa secrets và không bị ghi bởi pipeline không tin cậy.
11. So sánh thời gian restore, save, upload, download và dung lượng lưu sau thay đổi.
12. Lặp lại đo đạc sau khi thay đổi Runner, package manager hoặc cấu trúc pipeline.

## Ghi nhớ

- Cache tăng tốc bằng dữ liệu có thể tái tạo; artifacts lưu đầu ra cụ thể của job.
- Cache là best-effort và có thể miss; không dùng cache làm nguồn duy nhất cho release hoặc rollback.
- Dùng cache:key:files theo lockfile và prefix theo runtime/OS/architecture khi cần.
- pull-push vừa tải vừa upload; pull chỉ tải; push chỉ upload.
- Một job quản lý cache và các job tiêu thụ chỉ pull giúp giảm ghi đè khi chạy song song.
- Cache:when điều khiển thời điểm upload cache; không upload dữ liệu lỗi nếu không an toàn để tái sử dụng.
- Giữ artifact bằng paths đúng nhu cầu và expire_in theo vòng đời; release dài hạn nên ở registry/package store.
- dependencies và needs:artifacts giới hạn artifact được tải vào job.
- artifacts:reports dành cho báo cáo có cấu trúc; artifacts:paths dành cho file tải xuống/chuyển giao.
- Không cache hoặc upload secrets; kiểm soát cache poisoning và quyền truy cập artifacts.
- Đo cả thời gian restore/save và dung lượng lưu trữ; cache lớn không mặc nhiên nhanh hơn.

## Câu hỏi tự kiểm tra

1. Vì sao package cache phù hợp với cache nhưng thư mục dist của lần build cụ thể nên được lưu thành artifact?
2. cache:key:files giúp xử lý thay đổi dependency như thế nào?
3. Khi nào nên dùng pull thay vì pull-push?
4. Vì sao nhiều job chạy song song cùng upload một cache key có thể gây vấn đề?
5. dependencies: [] và needs:artifacts: false giúp giảm tải artifact ra sao?
6. artifacts:reports khác artifacts:paths ở mục đích nào?
7. Những dữ liệu nào không nên đưa vào cache hoặc artifact và vì sao?
8. Làm thế nào để xác định một cache thực sự giảm thời gian và chi phí pipeline?

## Tài liệu tham khảo

- [GitLab: Caching in GitLab CI/CD](https://docs.gitlab.com/ci/caching/)
- [GitLab: Job artifacts](https://docs.gitlab.com/ci/jobs/job_artifacts/)
- [GitLab: CI/CD YAML syntax reference](https://docs.gitlab.com/ci/yaml/)
- [GitLab: CI/CD artifacts reports types](https://docs.gitlab.com/ci/yaml/artifacts_reports/)

