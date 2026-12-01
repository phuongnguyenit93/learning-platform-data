# parallel:matrix cho tổ hợp phiên bản, nền tảng hoặc cấu hình

Một repository thường cần kiểm thử trên nhiều phiên bản runtime, hệ điều hành, kiến trúc CPU hoặc cấu hình dịch vụ. Với monorepo, nhiều thành phần còn có thể cần các tổ hợp khác nhau: frontend chạy trên nhiều phiên bản Node.js, backend kiểm thử với nhiều phiên bản database, còn worker cần chạy trên Linux và Windows. Nếu viết một job riêng cho từng tổ hợp, .gitlab-ci.yml nhanh chóng dài, lặp lại và khó bảo trì.

GitLab CI/CD hỗ trợ parallel:matrix để tạo nhiều job từ một định nghĩa chung. Mỗi job nhận một bộ giá trị riêng dưới dạng CI/CD variables, nhưng dùng chung script và cấu hình nền. GitLab tạo các job song song trong cùng pipeline, giúp kiểm tra nhiều tổ hợp mà không cần nhân bản thủ công cấu hình.

Bài học này thuộc module thực hành thiết kế pipeline GitLab CI/CD bằng .gitlab-ci.yml, từ job, stage, rule và runner đến build, kiểm thử, đóng gói và triển khai. Trong chương Monorepo và ma trận, người học sẽ thiết kế ma trận phiên bản, nền tảng và cấu hình; hiểu cách GitLab tạo tổ hợp; kết nối job bằng needs:parallel:matrix; quản lý artifacts/cache theo từng tổ hợp; và kiểm soát số lượng job để pipeline không vượt quá năng lực Runner.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích cách parallel:matrix tạo nhiều job từ một job definition.
- Tính số job được tạo từ các danh sách giá trị trong ma trận.
- Thiết kế ma trận cho runtime, OS, architecture, database hoặc component trong monorepo.
- Dùng nhiều nhóm matrix để chỉ tạo các tổ hợp tương thích.
- Truy cập matrix variables trong script, image, tags và artifact names.
- Kết nối các job tương ứng bằng needs:parallel:matrix.
- Tránh ghi đè artifacts và cache giữa các tổ hợp.
- Ước lượng số job, thời gian và tải Runner trước khi mở rộng ma trận.
- Nhận biết giới hạn và các trường hợp cần child pipeline thay cho một ma trận tĩnh.

## parallel và parallel:matrix

Thuộc tính parallel có thể tạo nhiều bản sao của cùng một job. Khi dùng một số nguyên, GitLab tạo số job giống nhau và cung cấp biến CI_NODE_INDEX, CI_NODE_TOTAL để phân biệt vị trí trong nhóm.

~~~yaml
split_tests:
  stage: test
  parallel: 4
  script:
    - ./ci/run-test-shard.sh "$CI_NODE_INDEX" "$CI_NODE_TOTAL"
~~~

Trong ví dụ, bốn job chạy cùng lệnh nhưng mỗi job xử lý một shard khác nhau. Cách này phù hợp để chia nhỏ một bộ test lớn.

parallel:matrix mở rộng cách làm đó bằng cách gán các giá trị cấu hình khác nhau cho từng job:

~~~yaml
test_runtime:
  stage: test
  parallel:
    matrix:
      - NODE_VERSION: ["20", "22"]
  script:
    - ./ci/test-node.sh "$NODE_VERSION"
~~~

GitLab tạo hai job, một job nhận NODE_VERSION=20 và job còn lại nhận NODE_VERSION=22. Script được dùng chung, nhưng hành vi của mỗi job có thể thay đổi theo biến matrix.

Chọn parallel dạng số khi cần chia dữ liệu hoặc test shard. Chọn parallel:matrix khi mỗi job cần chạy với một cấu hình cụ thể như phiên bản, nền tảng hoặc thành phần.

## Ma trận tạo tổ hợp như thế nào?

Trong một nhóm matrix, mỗi identifier có thể chứa một hoặc nhiều giá trị. Khi một nhóm có nhiều identifier với nhiều giá trị, GitLab tạo tích Descartes (Cartesian product): mỗi giá trị của biến này được kết hợp với mọi giá trị của biến kia.

Ví dụ kiểm thử trên hai hệ điều hành, hai phiên bản runtime và hai database:

~~~yaml
integration_test:
  stage: test
  parallel:
    matrix:
      - OS: ["ubuntu", "alpine"]
        NODE_VERSION: ["20", "22"]
        DATABASE: ["postgres14", "postgres16"]
  script:
    - ./ci/integration-test.sh "$OS" "$NODE_VERSION" "$DATABASE"
~~~

Số job được tạo là:

\[
2 \times 2 \times 2 = 8
\]

Các tổ hợp gồm:

| OS | NODE_VERSION | DATABASE |
|---|---:|---|
| ubuntu | 20 | postgres14 |
| ubuntu | 20 | postgres16 |
| ubuntu | 22 | postgres14 |
| ubuntu | 22 | postgres16 |
| alpine | 20 | postgres14 |
| alpine | 20 | postgres16 |
| alpine | 22 | postgres14 |
| alpine | 22 | postgres16 |

Mỗi tổ hợp là một job riêng. GitLab có thể lên lịch các job đồng thời tùy năng lực Runner, concurrency và các giới hạn của project.

### Tính số job

Với một nhóm matrix có các biến chứa lần lượt \(n_1, n_2, \ldots, n_k\) giá trị, số tổ hợp của nhóm là:

\[
N = \prod_{i=1}^{k} n_i
\]

Nếu matrix có nhiều nhóm map độc lập, tổng số job là tổng số tổ hợp của từng nhóm:

\[
N_{total} = N_1 + N_2 + \cdots + N_m
\]

Ví dụ nhóm thứ nhất có 2 phiên bản runtime và 2 OS, nhóm thứ hai có 1 runtime và 1 OS. Tổng số job là \(2 \times 2 + 1 \times 1 = 5\).

Tính số job trước khi commit cấu hình giúp dự đoán thời gian pipeline, số Runner cần thiết và lượng artifacts/cache được tạo.

## Chỉ tạo các tổ hợp hợp lệ

Tích Descartes có thể tạo ra những tổ hợp không được hỗ trợ. Ví dụ ứng dụng chỉ hỗ trợ runtime 20 trên Alpine và runtime 20 hoặc 22 trên Ubuntu. Nếu viết một ma trận gồm cả hai OS và cả hai runtime, GitLab sẽ tạo bốn tổ hợp, trong đó có một tổ hợp không hợp lệ.

Có thể khai báo nhiều nhóm map để giới hạn tổ hợp:

~~~yaml
compatibility_test:
  stage: test
  parallel:
    matrix:
      - OS: ["ubuntu"]
        NODE_VERSION: ["20", "22"]
      - OS: ["alpine"]
        NODE_VERSION: ["20"]
  script:
    - ./ci/test-runtime.sh "$OS" "$NODE_VERSION"
~~~

Kết quả là ba job:

| OS | NODE_VERSION |
|---|---:|
| ubuntu | 20 |
| ubuntu | 22 |
| alpine | 20 |

Mỗi map trong danh sách là một nhóm tổ hợp riêng. Các giá trị trong cùng map được kết hợp với nhau; các map khác nhau được cộng lại. Cách khai báo này giúp thể hiện ma trận tương thích trực tiếp trong YAML.

parallel:matrix không có cú pháp include/exclude giống một số công cụ CI khác. Khi cần bỏ tổ hợp hoặc mô tả những cặp tương thích khác nhau, hãy chia thành các nhóm map rõ ràng. Đừng tạo toàn bộ tích Descartes rồi hy vọng script tự bỏ qua các job không hợp lệ.

## Matrix variables trong job

Mỗi giá trị matrix được đưa vào môi trường job như một CI/CD variable. Script có thể dùng biến để chọn phiên bản công cụ, file cấu hình hoặc lệnh kiểm thử:

~~~yaml
test_component:
  stage: test
  parallel:
    matrix:
      - COMPONENT: ["api", "web", "worker"]
        RUNTIME: ["20", "22"]
  script:
    - ./ci/test-component.sh "$COMPONENT" "$RUNTIME"
~~~

Ma trận này tạo sáu job. Ví dụ một job chạy API trên runtime 20, job khác chạy worker trên runtime 22. Script dùng chung nhưng nhận component và runtime khác nhau.

Tên identifier nên viết theo quy ước biến CI/CD: chữ in hoa, số và dấu gạch dưới; bắt đầu bằng chữ cái hoặc dấu gạch dưới. Dùng tên có ý nghĩa như OS, ARCH, NODE_VERSION, DATABASE, COMPONENT hoặc FEATURE_SET. Tránh dùng tên trùng với predefined variables như CI_COMMIT_SHA hoặc CI_JOB_ID vì có thể gây xung đột và làm kết quả khó hiểu.

Matrix variables là giá trị cấu hình công khai của job. Chúng có thể xuất hiện trong tên job, giao diện, log hoặc thông tin pipeline. Không đặt password, token, private key hay dữ liệu nhạy cảm trong matrix. Dùng CI/CD variables được bảo vệ hoặc secret manager cho thông tin xác thực.

## Ma trận phiên bản và nền tảng

Một trường hợp phổ biến là kiểm tra thư viện hoặc ứng dụng trên nhiều phiên bản runtime và nền tảng:

~~~yaml
stages:
  - test

test_runtime:
  stage: test
  image: "node:$NODE_VERSION-$OS_FAMILY"
  parallel:
    matrix:
      - NODE_VERSION: ["20", "22"]
        OS_FAMILY: ["alpine", "bookworm"]
  script:
    - node --version
    - npm ci
    - npm test
~~~

Ma trận tạo bốn job, tương ứng với hai runtime và hai biến thể image. Image tag được chọn theo matrix variable. Trong project thực tế, cần xác nhận các tag image tồn tại và phù hợp với kiến trúc Runner.

Nếu OS khác nhau cần Runner khác nhau, có thể ánh xạ matrix variable sang Runner tags:

~~~yaml
test_platform:
  stage: test
  parallel:
    matrix:
      - RUNNER_TAG: ["linux-amd64"]
        ARCH: ["amd64"]
      - RUNNER_TAG: ["linux-arm64"]
        ARCH: ["arm64"]
  tags:
    - "$RUNNER_TAG"
  script:
    - ./ci/test-architecture.sh "$ARCH"
~~~

Mỗi job chỉ được Runner nhận nếu Runner có tag phù hợp và được phép chạy project. Tên tag là cấu hình của GitLab Runner, không tự động tạo Runner mới. Kiểm tra có đủ Runner cho mọi nền tảng trong ma trận; nếu không, một số job sẽ chờ ở trạng thái pending.

Không nên ghép mọi OS, architecture và runtime vào một ma trận duy nhất nếu chúng không tương thích. Chia thành nhóm map hoặc tách job để giữ rõ ràng mối quan hệ giữa image, Runner và bộ kiểm thử.

## Ma trận cấu hình cho monorepo

Trong monorepo, các thư mục thành phần có thể dùng chung pipeline nhưng có cấu hình riêng. Matrix có thể biểu diễn thành phần, phiên bản runtime và loại test:

~~~yaml
component_test:
  stage: test
  parallel:
    matrix:
      - COMPONENT: ["api", "web"]
        NODE_VERSION: ["20", "22"]
      - COMPONENT: ["worker"]
        NODE_VERSION: ["22"]
  script:
    - ./ci/test-component.sh "$COMPONENT" "$NODE_VERSION"
  artifacts:
    name: "$COMPONENT-node$NODE_VERSION"
    when: always
    paths:
      - "reports/$COMPONENT/"
    expire_in: 1 week
~~~

Nhóm api và web được kiểm thử trên hai runtime, worker chỉ kiểm thử trên runtime 22. Artifact name có component và runtime để phân biệt đầu ra. Đường dẫn report cũng được phân chia theo component để tránh nhiều job cùng ghi vào một tên file khi artifacts được tải về.

Nếu mỗi component có dependency manifest riêng, script cần chạy đúng thư mục:

~~~sh
cd "components/$COMPONENT"
npm ci
npm test
~~~

Không dựa vào matrix để tự động phát hiện thư mục thay đổi. Matrix là danh sách tổ hợp được khai báo khi pipeline được tạo. Nếu muốn chỉ tạo job cho component có thay đổi, kết hợp với rules:changes hoặc thiết kế child pipeline theo danh sách thành phần. Cần kiểm tra cách rules được áp dụng cho từng job được mở rộng từ matrix trên phiên bản GitLab đang dùng.

### Matrix theo feature/configuration

Có thể dùng matrix để kiểm tra các feature flag hoặc profile cấu hình:

~~~yaml
configuration_test:
  stage: test
  parallel:
    matrix:
      - FEATURE_SET: ["minimal", "standard"]
        AUTH_MODE: ["mock", "oidc"]
      - FEATURE_SET: ["full"]
        AUTH_MODE: ["oidc"]
  script:
    - ./ci/test-config.sh "$FEATURE_SET" "$AUTH_MODE"
~~~

Ma trận này tạo năm job. Hai cấu hình feature set minimal/standard được kiểm tra với hai chế độ auth; full chỉ được kiểm tra với OIDC. Các tổ hợp được liệt kê thể hiện hợp đồng cấu hình mà nhóm thực sự hỗ trợ.

Nếu giá trị matrix quyết định bật/tắt tính năng, script phải xác thực giá trị và chọn cấu hình tương ứng. Không để giá trị không xác định âm thầm rơi về cấu hình production hoặc chế độ bảo mật yếu.

## Tên job được tạo từ matrix

GitLab tạo tên job từ tên job gốc và các giá trị matrix. Ví dụ:

~~~yaml
test:
  parallel:
    matrix:
      - OS: ["ubuntu", "alpine"]
        ARCH: ["amd64", "arm64"]
  script:
    - ./ci/test.sh "$OS" "$ARCH"
~~~

Các job sẽ có tên dựa trên test và bộ giá trị tương ứng, chẳng hạn test: [ubuntu, amd64] hoặc test: [alpine, arm64]. Tên này giúp người xem nhận ra job đang kiểm tra tổ hợp nào.

Các lưu ý:

- Tên job được sinh tự động; không thể đặt tên tùy ý riêng cho từng tổ hợp trong cùng một matrix definition.
- Hai tổ hợp tạo ra cùng tên job sẽ xung đột. Bảo đảm các giá trị và tổ hợp có tính phân biệt.
- Giữ tên ngắn, nhất là khi dùng needs. GitLab giới hạn độ dài tên job; giới hạn thấp hơn được áp dụng trong một số trường hợp dùng needs.
- Không đưa dữ liệu nhạy cảm hoặc chuỗi dài vào giá trị matrix vì chúng có thể xuất hiện trong tên job.

Nếu mỗi tổ hợp cần tên riêng hoàn toàn hoặc có logic rất khác nhau, cân nhắc khai báo nhiều job hoặc tạo child pipeline có cấu hình được sinh riêng.

## Kết nối matrix jobs bằng needs:parallel:matrix

Khi một job matrix cần đầu ra từ một job matrix khác, cần xác định job nào phụ thuộc vào tổ hợp nào. Nếu chỉ khai báo needs tới job gốc, job tiêu thụ có thể phụ thuộc vào tất cả job được mở rộng từ matrix đó và nhận nhiều artifacts hơn cần thiết.

Ví dụ build theo OS và architecture:

~~~yaml
stages:
  - build
  - test

build_binary:
  stage: build
  parallel:
    matrix:
      - OS: ["ubuntu", "alpine"]
        ARCH: ["amd64", "arm64"]
  script:
    - ./ci/build.sh "$OS" "$ARCH"
  artifacts:
    name: "binary-$OS-$ARCH"
    paths:
      - "out/$OS/$ARCH/"
    expire_in: 1 week

test_ubuntu_amd64:
  stage: test
  needs:
    - job: build_binary
      parallel:
        matrix:
          - OS: ubuntu
            ARCH: amd64
  script:
    - ./ci/test-binary.sh ubuntu amd64
~~~

Job test_ubuntu_amd64 chỉ nhận artifact từ build_binary của tổ hợp ubuntu/amd64. Nếu muốn tạo một test matrix đầy đủ và ghép từng test job với build job có cùng OS và ARCH, có thể dùng matrix expressions trên phiên bản GitLab hỗ trợ:

~~~yaml
test_binary:
  stage: test
  parallel:
    matrix:
      - OS: ["ubuntu", "alpine"]
        ARCH: ["amd64", "arm64"]
  needs:
    - job: build_binary
      parallel:
        matrix:
          - OS: ['$[[ matrix.OS ]]']
            ARCH: ['$[[ matrix.ARCH ]]']
  script:
    - ./ci/test-binary.sh "$OS" "$ARCH"
~~~

Matrix expressions cho phép tham chiếu identifier của matrix job hiện tại trong needs:parallel:matrix để tạo quan hệ một-một. Tính năng này được giới thiệu trong GitLab 18.6; cần xác nhận phiên bản và trạng thái hỗ trợ trên instance trước khi dùng. Thứ tự identifier trong selector phải tương ứng với thứ tự khai báo trong matrix của job được tham chiếu.

Khi chưa hỗ trợ matrix expressions, có thể khai báo needs selector với giá trị cụ thể cho từng job hoặc tổ chức nhiều job riêng. Không thay thế selector bằng needs tới toàn bộ matrix nếu mục tiêu là mỗi test chỉ nhận artifact của build tương ứng.

Một job dùng needs để chọn artifacts không nên đồng thời khai báo dependencies. Hãy chọn một cơ chế nhất quán cho từng job.

### needs tới toàn bộ matrix

Nếu job cần chờ mọi tổ hợp build hoàn tất, có thể khai báo needs tới job matrix mà không chọn một tổ hợp. Khi đó, job tiêu thụ đợi tất cả job được tạo từ matrix và có thể tải artifacts từ tất cả chúng.

Điều này phù hợp với job tổng hợp báo cáo hoặc đóng gói release cần mọi nền tảng. Nếu các job matrix tạo file cùng tên và cùng đường dẫn, khi tải về có thể xảy ra ghi đè. Hãy đặt artifact name/path duy nhất theo biến matrix hoặc tạo job tổng hợp xử lý từng đầu ra riêng.

## Quản lý artifacts theo tổ hợp

Mỗi matrix job có thể tạo artifacts riêng. Tên artifact nên chứa các biến định danh tổ hợp:

~~~yaml
build:
  stage: build
  parallel:
    matrix:
      - OS: ["ubuntu", "alpine"]
        ARCH: ["amd64", "arm64"]
  script:
    - ./ci/build.sh "$OS" "$ARCH"
  artifacts:
    name: "app-$OS-$ARCH"
    paths:
      - "out/$OS/$ARCH/"
    expire_in: 1 week
~~~

Trong ví dụ, mỗi job upload một thư mục riêng và artifact name có OS cùng architecture. Điều này giúp phân biệt file khi tải từ giao diện hoặc khi job khác cần nhiều artifacts.

Nếu nhiều matrix jobs tạo cùng đường dẫn artifacts, một job phụ thuộc vào toàn bộ matrix có thể tải file từ nhiều job và file trùng tên có thể ghi đè theo thứ tự tải. Không giả định GitLab tự hợp nhất các thư mục có cùng tên thành một cấu trúc không xung đột.

Chỉ lưu file cần thiết. Không upload cache package, workspace đầy đủ hoặc file debug lớn từ mọi tổ hợp nếu job tổng hợp không dùng chúng. Đặt expire_in theo thời hạn cần review; release binaries dài hạn nên được lưu trong package/container registry.

## Cache key cần bao gồm biến matrix

Nếu cache được chia sẻ giữa các tổ hợp không tương thích, một job có thể khôi phục dependency hoặc build output của nền tảng khác. Ví dụ cache build native cho amd64 không nên được dùng làm cache build cho arm64.

Thêm matrix variables vào cache key:

~~~yaml
test:
  stage: test
  parallel:
    matrix:
      - OS: ["ubuntu", "alpine"]
        ARCH: ["amd64", "arm64"]
        NODE_VERSION: ["20", "22"]
  cache:
    key:
      prefix: "npm-$OS-$ARCH-node$NODE_VERSION"
      files:
        - package-lock.json
    paths:
      - .npm/
    policy: pull-push
  script:
    - npm ci --cache .npm --prefer-offline
    - npm test
~~~

Cache key kết hợp lockfile và cấu hình runtime/nền tảng. Với package cache thuần không chứa binary native, có thể chia sẻ rộng hơn nếu package manager bảo đảm an toàn; với build cache, compiler output hoặc native modules, cần tách theo OS, architecture và toolchain.

Cache chỉ là dữ liệu tăng tốc. Nếu matrix job không tìm được cache phù hợp, script phải vẫn có thể tải dependency hoặc tạo lại dữ liệu. Không dùng cache làm đầu vào duy nhất cho artifact cần phát hành.

## Ma trận và rules

rules quyết định một job có được đưa vào pipeline và chạy trong điều kiện nào. Khi kết hợp với matrix, rules ở cấp job có thể giới hạn cả nhóm matrix theo pipeline source, branch hoặc tag:

~~~yaml
component_test:
  stage: test
  parallel:
    matrix:
      - COMPONENT: ["api", "web", "worker"]
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
    - when: never
  script:
    - ./ci/test-component.sh "$COMPONENT"
~~~

Trong ví dụ, cả nhóm matrix chỉ được tạo cho merge request pipeline hoặc branch mặc định. Nếu muốn chỉ chạy component có file thay đổi, đừng mặc định rằng biến COMPONENT sẽ được mở rộng trong mọi trường path của rules:changes. Kiểm tra giới hạn variable expansion của GitLab version đang dùng; với danh sách component được xác định động hoặc logic chọn thành phần phức tạp, child pipeline được sinh từ job chuẩn bị thường dễ kiểm soát hơn.

Không dùng rules để thay thế việc xác định ma trận hợp lệ. Nếu một component không hỗ trợ runtime nào đó, mô tả các tổ hợp tương thích ngay trong các nhóm matrix thay vì tạo job rồi loại bỏ phần lớn bằng rules.

## Giới hạn số job và tải Runner

Mỗi tổ hợp matrix tạo một job thực sự. GitLab giới hạn tối đa 200 permutations cho một matrix job. Ngoài giới hạn này, project còn chịu các giới hạn số job trong pipeline, concurrency, quota và năng lực Runner.

Một ma trận lớn có thể làm:

- Nhiều job chờ Runner và kéo dài thời gian hoàn tất cuối cùng.
- Tăng số lần checkout source, tải dependency, khởi động container và khôi phục cache.
- Tăng artifacts, log, báo cáo và dung lượng lưu trữ.
- Tạo nhiều request đến package registry, database test hoặc dịch vụ dùng chung.
- Làm quá tải môi trường tích hợp nếu nhiều job cùng chạy migration hoặc test dữ liệu.

Ví dụ 4 OS × 4 runtime × 3 database × 2 feature sets tạo:

\[
4 \times 4 \times 3 \times 2 = 96\text{ jobs}
\]

Nếu mỗi job cần 3 phút Runner và không có giới hạn concurrency, tổng công việc tương đương 288 phút Runner, dù thời gian thực tế có thể thấp hơn nhờ chạy song song. Nếu chỉ có 8 slot Runner, pipeline cần nhiều đợt lập lịch và thời gian hoàn tất sẽ dài hơn.

### Chọn ma trận tối thiểu có giá trị

Không cần kiểm tra mọi tổ hợp nếu nhiều tổ hợp không đại diện cho rủi ro khác nhau. Có thể:

- Chạy toàn bộ ma trận trên nightly pipeline và chạy subset nhỏ trên mỗi merge request.
- Kiểm tra runtime thấp nhất và cao nhất trên mọi OS, các tổ hợp còn lại chạy theo lịch.
- Chỉ chạy database compatibility matrix cho component có truy cập database.
- Tách smoke test nhanh và full integration test.
- Dùng rules để chỉ kích hoạt nhóm job liên quan đến thay đổi, sau khi xác nhận cấu hình.
- Giới hạn concurrency hoặc dùng resource_group cho tài nguyên tích hợp dùng chung.

Nếu cần ma trận thay đổi theo dữ liệu runtime, danh sách package hoặc cấu hình được phát hiện trong repository, cân nhắc tạo child pipeline với YAML được sinh từ job chuẩn bị. parallel:matrix được khai báo tĩnh trong pipeline configuration; script chạy sau khi pipeline tạo không thể sửa ma trận đã được mở rộng.

## YAML anchors và tái sử dụng cấu hình

Nếu nhiều job dùng chung một ma trận, YAML anchor có thể giảm lặp:

~~~yaml
.linux_matrix: &linux_matrix
  parallel:
    matrix:
      - OS: ["ubuntu", "alpine"]
        ARCH: ["amd64", "arm64"]

build:
  stage: build
  <<: *linux_matrix
  script:
    - ./ci/build.sh "$OS" "$ARCH"

test:
  stage: test
  <<: *linux_matrix
  script:
    - ./ci/test.sh "$OS" "$ARCH"
~~~

Anchor được xử lý trong YAML và giúp giữ cùng danh sách tổ hợp ở nhiều job trong một file. Khi cần dùng cấu hình từ file include khác hoặc chia sẻ logic phức tạp, cân nhắc extends hoặc cơ chế include phù hợp. Sau khi tái sử dụng, kiểm tra merged YAML để chắc chắn mỗi job vẫn có stage, script, tags, needs và artifacts đúng.

## Lỗi thường gặp và cách khắc phục

### Số job nhiều hơn dự kiến

Tính tích số giá trị trong từng nhóm matrix. Mỗi identifier trong cùng map nhân số tổ hợp; các map khác nhau cộng số job. Dùng nhiều map để mô tả các cặp tương thích thay vì đưa tất cả giá trị vào một nhóm.

### Job dùng sai phiên bản hoặc nền tảng

Kiểm tra tên và giá trị matrix variables, image, script và Runner tags. In giá trị cấu hình không nhạy cảm ở đầu job để xác nhận job đang chạy đúng tổ hợp.

### Runner không nhận một số job

Kiểm tra tags của Runner có khớp với matrix variable được dùng trong tags hay không, Runner có được phép chạy project và có hỗ trợ executor/image tương ứng không. Job không có Runner phù hợp sẽ ở trạng thái pending.

### Job test tải nhầm artifact

Kiểm tra needs:parallel:matrix hoặc dependencies. Nếu job phụ thuộc vào toàn bộ matrix, xác nhận việc tải nhiều artifacts là chủ đích và các paths không trùng nhau.

### Artifacts ghi đè nhau

Đưa matrix variables vào artifacts:name và artifacts:paths. Tách thư mục output theo component, OS, architecture hoặc runtime.

### Cache dùng chung giữa hai kiến trúc

Thêm OS, ARCH, runtime hoặc toolchain vào cache key. Chỉ chia sẻ cache rộng khi dữ liệu thực sự tương thích.

### Ma trận không tạo đúng tổ hợp hỗ trợ

Tách ma trận thành nhiều map. Không giả định parallel:matrix có include/exclude như GitHub Actions.

### Tên job quá dài hoặc trùng nhau

Rút ngắn giá trị matrix và tên identifier. Loại bỏ tổ hợp trùng, bảo đảm mỗi job có tên duy nhất; chú ý giới hạn ngắn hơn khi dùng needs.

### Pipeline vượt năng lực Runner

Giảm số chiều hoặc số giá trị, tách full matrix sang lịch chạy định kỳ, chọn subset cho merge request và theo dõi concurrency.

### Matrix động nhưng YAML không thay đổi

Ma trận được mở rộng khi GitLab tạo pipeline. Nếu tổ hợp cần tính từ dữ liệu hoặc kết quả job khác, tạo child pipeline từ YAML được sinh ra thay vì cố sửa matrix sau khi pipeline đã bắt đầu.

## Quy trình thiết kế matrix

Khi xây dựng ma trận cho một project hoặc monorepo, hãy thực hiện theo thứ tự:

1. Xác định câu hỏi kiểm thử: phiên bản runtime, OS, architecture, database, component hay feature configuration.
2. Liệt kê các giá trị hợp lệ và ghi rõ cặp nào không tương thích.
3. Tính số job cho từng nhóm và tổng số permutations.
4. Chọn ma trận đầy đủ cho nightly hoặc subset có giá trị cao cho merge request.
5. Khai báo matrix variables có tên rõ ràng, không trùng predefined variables và không chứa secrets.
6. Dùng script chung nhận biến matrix để chạy test hoặc build.
7. Ánh xạ OS/architecture sang Runner tags và xác nhận có Runner tương ứng.
8. Dùng needs:parallel:matrix khi job sau chỉ cần đầu ra của tổ hợp tương ứng.
9. Tách artifact paths, artifact names và cache keys theo tổ hợp.
10. Kiểm tra giới hạn 200 permutations, tên job và concurrency.
11. Validate YAML và xem pipeline graph trước khi merge.
12. Theo dõi thời gian, số job pending, dung lượng artifacts/cache và điều chỉnh ma trận theo số liệu.

## Ghi nhớ

- parallel:matrix tạo nhiều job từ một định nghĩa và gán matrix variables khác nhau cho từng job.
- Các giá trị trong cùng map tạo tích Descartes; nhiều map là nhiều nhóm tổ hợp được cộng lại.
- Dùng nhiều map để chỉ tạo các tổ hợp phiên bản, OS hoặc cấu hình tương thích.
- Matrix variables có thể dùng trong script và các trường hỗ trợ variable expansion; không dùng chúng để chứa secrets.
- Tên job được tạo từ tên job gốc và giá trị matrix; cần bảo đảm tên ngắn và duy nhất.
- needs:parallel:matrix giúp một job phụ thuộc vào đúng tổ hợp upstream thay vì toàn bộ matrix.
- Matrix expressions được giới thiệu trong GitLab 18.6 để ánh xạ identifier của matrix job hiện tại vào needs selector; kiểm tra phiên bản trước khi dùng.
- Tách artifact name/path và cache key theo tổ hợp để tránh ghi đè hoặc dùng nhầm dữ liệu.
- Một matrix job có tối đa 200 permutations; mọi tổ hợp đều tiêu thụ job slot, Runner, network và storage.
- Ma trận được xác định khi pipeline tạo; dùng child pipeline nếu cần sinh tổ hợp động từ dữ liệu runtime.

## Câu hỏi tự kiểm tra

1. Một matrix có OS gồm 3 giá trị, runtime gồm 2 giá trị và database gồm 2 giá trị. Một map tạo ra bao nhiêu job?
2. Vì sao hai nhóm map có thể mô tả tổ hợp hợp lệ tốt hơn một tích Descartes duy nhất?
3. Matrix variables khác predefined variables như thế nào và vì sao không nên đưa token vào chúng?
4. Khi nào needs:parallel:matrix hữu ích hơn needs tới toàn bộ job matrix?
5. Vì sao artifact name/path và cache key nên chứa OS, architecture hoặc runtime?
6. Một matrix tạo 96 job nhưng Runner chỉ có 8 slot. Điều gì ảnh hưởng đến thời gian pipeline?
7. Nếu danh sách component cần test chỉ được biết sau khi một job chạy, vì sao child pipeline phù hợp hơn việc sửa parallel:matrix?

## Tài liệu tham khảo

- [GitLab: Run jobs in parallel](https://docs.gitlab.com/ci/jobs/job_control/#run-a-one-dimensional-matrix-of-parallel-jobs)
- [GitLab: Use matrix expressions in needs:parallel:matrix](https://docs.gitlab.com/ci/yaml/matrix_expressions/)
- [GitLab: needs:parallel:matrix](https://docs.gitlab.com/ci/yaml/#needsparallelmatrix)
- [GitLab: CI/CD YAML syntax reference](https://docs.gitlab.com/ci/yaml/)

