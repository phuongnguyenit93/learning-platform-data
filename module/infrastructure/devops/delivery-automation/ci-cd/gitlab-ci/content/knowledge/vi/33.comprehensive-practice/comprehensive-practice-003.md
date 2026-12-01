# Tách artifact với cache và đo thời gian trước, sau tối ưu

Bài thực hành thuộc chương **Thực hành tổng hợp** của mô-đun DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI. Mô-đun hướng dẫn thiết kế pipeline GitLab CI/CD bằng .gitlab-ci.yml, từ job, stage, rule và runner đến build, kiểm thử, đóng gói và triển khai. Người học cũng thực hành quản lý artifact, cache, secrets, merge request và môi trường phát hành để tự động hóa quy trình giao phần mềm an toàn.

Trong một pipeline, nhiều job có thể cùng tải dependency, biên dịch source và tạo đầu ra. Nếu mỗi job tự làm lại mọi bước, thời gian chạy và chi phí Runner tăng lên. Nếu dùng cache và artifact sai mục đích, pipeline có thể phụ thuộc vào dữ liệu không ổn định, chạy trên kết quả cũ hoặc làm lộ thông tin nhạy cảm.

Bài thực hành này xây dựng một pipeline mẫu cho ứng dụng Node.js. Trước tiên đo baseline khi các job tự cài dependency và không chuyển đầu ra giữa các job. Sau đó tối ưu bằng cách dùng cache cho dữ liệu dependency có thể tái tạo, artifact để chuyển kết quả cần thiết giữa các job, và đo lại trên cùng điều kiện. Mục tiêu là biết phần nào đã nhanh hơn, vì sao nhanh hơn và mức bao phủ đầu ra có còn đúng hay không.

## 1. Mục tiêu và kết quả cần đạt

Sau bài thực hành, người học có thể:

- Phân biệt cache, artifact và workspace của job.
- Chọn dữ liệu phù hợp để cache và dữ liệu cần lưu thành artifact.
- Tạo cache key dựa trên lockfile và phiên bản runtime.
- Chỉ định job nào được đọc/ghi cache bằng cache policy.
- Truyền dependency đã cài từ job chuẩn bị sang job lint, test và build.
- Truyền gói build từ job build sang job deploy bằng artifact.
- Đo thời gian thực thi của từng bước và thời gian pipeline.
- So sánh trước/sau tối ưu bằng các lần chạy tương đương.
- Kiểm tra cache miss, artifact hết hạn và job chạy trên Runner khác.

Kết quả thực hành gồm một pipeline baseline, một pipeline đã tối ưu, bảng đo ít nhất năm lần chạy cho mỗi trạng thái, và giải thích các đánh đổi về tốc độ, độ tin cậy, dung lượng lưu trữ và chi phí.

## 2. Hiểu đúng cache, artifact và workspace

Ba khái niệm này giải quyết ba nhu cầu khác nhau:

| Cơ chế | Mục đích | Vòng đời | Ví dụ |
| --- | --- | --- | --- |
| Workspace | File tạm của một job đang chạy | Thường gắn với job; không nên giả định job sau dùng được | Source checkout, file tạm, thư mục build |
| Cache | Tái sử dụng dữ liệu có thể tạo lại để giảm công việc lặp | Có thể dùng lại giữa các job/pipeline nếu cùng cache key và backend | npm download cache, Maven/Gradle dependency cache |
| Artifact | Lưu đầu ra của job để job khác hoặc người dùng sử dụng | Được GitLab lưu theo pipeline/job và giữ theo expire policy | Binary, package, báo cáo test, file deploy |

Một quy tắc dễ áp dụng:

- Nếu mất dữ liệu mà job có thể tạo lại từ đầu, dữ liệu đó có thể phù hợp với cache.
- Nếu job sau cần chính xác đầu ra do job trước tạo ra, hãy dùng artifact.
- Nếu dữ liệu chỉ dùng trong một job, để trong workspace và không cần tải lên GitLab.

Ví dụ:

- Thư mục npm download cache .npm/ phù hợp với cache vì npm có thể tải lại package nếu cache trống.
- Thư mục node_modules/ được cài theo lockfile có thể chuyển giữa các job trong cùng pipeline bằng artifact nếu các job dùng cùng runtime, OS và kiến trúc.
- Thư mục dist/ là đầu ra build cần được deploy, nên lưu thành artifact.
- File log tạm hoặc thư mục coverage scratch chỉ dùng trong một job không nhất thiết phải lưu.

Cache không phải nơi lưu kết quả bắt buộc. GitLab hoặc Runner có thể không tìm thấy cache, cache có thể hết hạn hoặc bị xóa. Pipeline phải vẫn chạy đúng khi cache miss.

Artifact không phải cache dùng chung giữa các pipeline. Artifact gắn với kết quả của job cụ thể, có thể được tải xuống bởi job phụ thuộc và có thời hạn lưu. Nếu job deploy cần đúng binary đã được test/build trong pipeline đó, artifact là cơ chế phù hợp.

## 3. Kịch bản ứng dụng mẫu

Giả sử repository Node.js có cấu trúc:

~~~text
.
├── package.json
├── package-lock.json
├── src/
├── test/
├── scripts/
│   └── deploy-preview.sh
└── .gitlab-ci.yml
~~~

Các script trong package.json cung cấp những lệnh:

| Lệnh | Nhiệm vụ |
| --- | --- |
| npm run lint | Kiểm tra quy tắc code |
| npm test | Chạy unit test |
| npm run build | Tạo đầu ra trong dist/ |

Giả định npm ci cài dependency đúng theo package-lock.json và tạo node_modules/. Lệnh build tạo dist/; lệnh deploy đọc dist/ và triển khai lên môi trường preview. Tên script có thể thay theo ứng dụng thực tế.

Tất cả job trong ví dụ dùng cùng image Node.js 22 trên Linux để bảo đảm node_modules được tạo và sử dụng trong môi trường tương thích. Nếu dự án có native module, cần giữ đồng nhất OS, kiến trúc CPU, phiên bản Node.js và các thư viện hệ thống giữa job chuẩn bị dependency với job tiêu thụ artifact.

## 4. Thiết lập baseline trước tối ưu

Trước khi tối ưu, tạo một pipeline đơn giản. Mỗi job tự checkout source và cài dependency. Không cấu hình cache và không chuyển node_modules/ giữa các job.

~~~yaml
stages:
  - verify
  - build
  - deploy

default:
  image: node:22-bookworm

lint:
  stage: verify
  script:
    - npm ci
    - npm run lint

unit_tests:
  stage: verify
  script:
    - npm ci
    - npm test

build:
  stage: build
  script:
    - npm ci
    - npm run build
  artifacts:
    paths:
      - dist/
    expire_in: 1 day

deploy_preview:
  stage: deploy
  needs:
    - job: build
      artifacts: true
  script:
    - test -d dist
    - ./scripts/deploy-preview.sh dist/
  rules:
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
      when: manual
      allow_failure: true
    - when: never
~~~

Ở baseline, lint, unit_tests và build đều chạy npm ci riêng. Hai job verify có thể chạy song song, nhưng cả hai đều tải và cài cùng dependency. Job build cài lại dependency sau khi stage verify hoàn tất.

Artifact dist/ được chuyển tới deploy_preview để thể hiện đầu ra cần thiết cho bước tiếp theo. Deploy là manual và không chặn pipeline; khi so sánh thời gian baseline với bản tối ưu, không khởi chạy manual deploy hoặc phải đo thời gian deploy riêng ở cả hai trạng thái.

### Ghi nhận baseline

Chạy pipeline trên một commit cố định và cùng nhóm Runner. Ghi thời gian thực thi của npm ci, lint, test, build; đồng thời ghi tổng pipeline duration và queue time.

Có thể đo thời gian một lệnh bằng GNU date trên Linux:

~~~bash
start_ms=$(date +%s%3N)
npm ci
end_ms=$(date +%s%3N)
elapsed_ms=$((end_ms - start_ms))
echo "npm_ci_ms=$elapsed_ms"
~~~

Lệnh trên đo thời gian chạy lệnh trong script, không tính thời gian job nằm trong queue trước khi Runner bắt đầu. Nếu một lệnh thất bại, job vẫn phải fail; không được bỏ qua exit code chỉ để ghi được thời gian.

Ghi số liệu vào bảng. Chạy tối thiểu năm pipeline để giảm ảnh hưởng của tải Runner, network và registry:

| Lần chạy | npm ci trong lint (ms) | npm ci trong test (ms) | npm ci trong build (ms) | Lint + test (ms) | Build (ms) | Queue time (s) | Pipeline duration (s) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 |  |  |  |  |  |  |  |
| 2 |  |  |  |  |  |  |  |
| 3 |  |  |  |  |  |  |  |
| 4 |  |  |  |  |  |  |  |
| 5 |  |  |  |  |  |  |  |
| Median |  |  |  |  |  |  |  |

Không điền số đo ước lượng. Lấy dữ liệu từ job log và trang pipeline/job của GitLab. Dùng median thay vì chỉ chọn lần chạy nhanh nhất.

## 5. Đo thời gian đúng cách

Để phép so sánh có ý nghĩa, cần phân biệt:

- **Queue time:** thời gian job chờ Runner trước khi được thực thi.
- **Job duration:** thời gian GitLab ghi nhận cho toàn bộ job.
- **Command duration:** thời gian của lệnh cụ thể như npm ci hoặc npm run build.
- **Pipeline duration:** thời gian từ khi pipeline bắt đầu tới khi hoàn tất; có thể bao gồm queue và các khoảng chờ giữa stage.

Nếu command duration giảm nhưng queue time tăng, người dùng có thể không cảm nhận pipeline nhanh hơn. Nếu nhiều job chạy song song, tổng pipeline duration không bằng tổng thời gian của tất cả job; nó phụ thuộc critical path và mức độ song song.

Khi so sánh:

1. Dùng cùng commit SHA và cùng bộ test.
2. Giữ nguyên image, Runner tags, CPU/RAM và vùng mạng.
3. Giữ concurrency và điều kiện tải Runner gần tương đương.
4. Ghi riêng lần chạy cache lạnh và cache ấm.
5. Chạy ít nhất năm lần mỗi trạng thái, tính median.
6. Ghi số lần cache hit/miss, artifact size và thời gian tải artifact.
7. Không tính một pipeline bị hủy hoặc thất bại giữa chừng như một phép đo hoàn chỉnh.

Để tính tỷ lệ cải thiện:

~~~text
improvement_percent =
  (median_before - median_after) / median_before * 100
~~~

Tính riêng cho pipeline duration và các command quan trọng. Nếu median trước tối ưu bằng 0 hoặc dữ liệu không cùng điều kiện, không tính phần trăm cải thiện.

## 6. Chọn dữ liệu để cache

Với npm, thư mục cache package download .npm/ phù hợp để tái sử dụng. npm ci vẫn tạo lại node_modules theo lockfile, nhưng có thể lấy package từ cache local thay vì tải lại toàn bộ từ registry.

Lệnh npm ci xóa node_modules hiện có trước khi cài dependency theo lockfile. Vì vậy, cache node_modules/ thường không đem lại lợi ích như mong đợi khi job luôn chạy npm ci. Cache thư mục download .npm/ phù hợp hơn: npm vẫn dựng lại node_modules sạch nhưng có thể tái sử dụng package đã tải.

Ví dụ cache key dựa trên package-lock.json:

~~~yaml
cache:
  key:
    prefix: "npm-node22"
    files:
      - package-lock.json
  paths:
    - .npm/
  policy: pull-push
~~~

Các thành phần của cấu hình:

- prefix tách cache theo hệ sinh thái và phiên bản Node.js.
- files tạo key từ nội dung lockfile; khi dependency thay đổi, key cũng thay đổi.
- paths xác định thư mục được lưu và khôi phục.
- pull-push cho phép job đọc cache trước khi chạy và cập nhật cache sau khi hoàn tất thành công.

Không dùng một key cố định cho mọi trạng thái dependency. Nếu package-lock.json thay đổi mà cache key không đổi, dữ liệu cũ có thể được dùng lại ngoài ý muốn. Cache không thay thế lockfile; lockfile mới là nguồn xác định dependency chính xác.

### Cache policy

| Policy | Hành vi | Cách dùng |
| --- | --- | --- |
| pull-push | Đọc cache trước job và ghi cache sau job | Job chuẩn bị dependency hoặc job được chọn làm cache writer |
| pull | Chỉ đọc cache | Các job tiêu thụ, tránh nhiều job đồng thời ghi cùng cache |
| push | Chỉ ghi cache, không tải cache trước job | Job chuyên tạo cache mới khi cần |

Nếu nhiều job cùng ghi một cache key, job hoàn tất sau có thể ghi đè cache do job trước tạo. Chọn một job writer có chủ đích, các job khác dùng pull khi chúng thực sự cần cache đó.

### Vì sao không cache mọi thứ?

Không nên mặc định cache:

- File secret, token, private key hoặc cấu hình chứa credential.
- Workspace toàn bộ project.
- Binary cần deploy chính xác từ pipeline hiện tại.
- Thư mục có nội dung thay đổi liên tục nhưng key không phản ánh các thay đổi đó.
- node_modules/ giữa các môi trường khác OS, kiến trúc hoặc phiên bản runtime.

Cache cần có thể tái tạo. Nếu cache bị xóa, pipeline vẫn phải tạo lại dependency hoặc build output một cách chính xác.

## 7. Tạo dependency một lần và chuyển bằng artifact

Trong pipeline tối ưu, một job cài dependency. Job lint và test nhận node_modules/ từ job đó qua artifact. Cache .npm/ vẫn giúp job chuẩn bị dependency ở những pipeline tiếp theo.

Luồng dữ liệu:

~~~mermaid
flowchart TD
    A[prepare_dependencies] -->|node_modules artifact| B[lint]
    A -->|node_modules artifact| C[unit_tests]
    B --> D[build gate]
    C --> D
    A -->|node_modules artifact| E[build]
    D --> E
    E -->|dist artifact| F[deploy_preview]
    G[.npm cache] -.-> A
~~~

Job chuẩn bị dependency có hai đầu ra với mục đích khác nhau:

- Cache .npm/ giúp giảm tải package giữa các pipeline.
- Artifact node_modules/ chuyển dependency đã cài sang job khác trong cùng pipeline.

Nếu chỉ dùng cache node_modules/, job sau có thể nhận cache miss và phải cài lại dependency. Điều đó có thể đúng về chức năng nếu script tự cài lại, nhưng không tạo quan hệ bàn giao rõ ràng. Artifact biểu thị chính xác đầu ra mà các job sau cần.

Đổi lại, artifact node_modules/ có thể lớn và tốn thời gian upload/download. Với dự án có dependency nhỏ hoặc cài rất nhanh, chuyển node_modules có thể không có lợi. Hãy đo thời gian cài, nén, upload và tải artifact trước khi quyết định.

## 8. Cấu hình pipeline sau tối ưu

Ví dụ dưới đây dùng:

- Cache npm package download trong job prepare_dependencies.
- Artifact node_modules/ để lint, test và build dùng chung dependency đã cài.
- Artifact dist/ để deploy nhận đúng đầu ra build của pipeline.
- needs để chỉ rõ job phụ thuộc và artifact cần tải.
- File timing riêng để ghi nhận thời gian từng bước.

~~~yaml
stages:
  - prepare
  - verify
  - build
  - deploy

default:
  image: node:22-bookworm

prepare_dependencies:
  stage: prepare
  cache:
    key:
      prefix: "npm-node22"
      files:
        - package-lock.json
    paths:
      - .npm/
    policy: pull-push
  script:
    - mkdir -p metrics
    - start_ms=$(date +%s%3N)
    - npm ci --cache .npm --prefer-offline
    - end_ms=$(date +%s%3N)
    - elapsed_ms=$((end_ms - start_ms))
    - echo "DEPENDENCY_INSTALL_MS=$elapsed_ms" | tee metrics/dependency-install.env
  artifacts:
    paths:
      - node_modules/
      - metrics/dependency-install.env
    expire_in: 2 hours

lint:
  stage: verify
  needs:
    - job: prepare_dependencies
      artifacts: true
  script:
    - start_ms=$(date +%s%3N)
    - npm run lint
    - end_ms=$(date +%s%3N)
    - elapsed_ms=$((end_ms - start_ms))
    - mkdir -p metrics
    - echo "LINT_MS=$elapsed_ms" | tee metrics/lint.env
  artifacts:
    when: always
    paths:
      - metrics/lint.env
    expire_in: 1 week

unit_tests:
  stage: verify
  needs:
    - job: prepare_dependencies
      artifacts: true
  script:
    - start_ms=$(date +%s%3N)
    - npm test
    - end_ms=$(date +%s%3N)
    - elapsed_ms=$((end_ms - start_ms))
    - mkdir -p metrics
    - echo "UNIT_TEST_MS=$elapsed_ms" | tee metrics/unit-test.env
  artifacts:
    when: always
    paths:
      - metrics/unit-test.env
    expire_in: 1 week

build:
  stage: build
  needs:
    - job: prepare_dependencies
      artifacts: true
    - job: lint
      artifacts: false
    - job: unit_tests
      artifacts: false
  script:
    - start_ms=$(date +%s%3N)
    - npm run build
    - end_ms=$(date +%s%3N)
    - elapsed_ms=$((end_ms - start_ms))
    - mkdir -p metrics
    - echo "BUILD_MS=$elapsed_ms" | tee metrics/build.env
  artifacts:
    paths:
      - dist/
      - metrics/build.env
    expire_in: 1 day

deploy_preview:
  stage: deploy
  needs:
    - job: build
      artifacts: true
  script:
    - test -d dist
    - ./scripts/deploy-preview.sh dist/
  rules:
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
      when: manual
      allow_failure: true
    - when: never
~~~

Đây là mẫu thực hành; các lệnh lint, test, build và deploy phải khớp ứng dụng. GNU date với định dạng %s%3N được dùng để đo mili giây trong image Debian. Nếu dùng image khác, xác minh date hỗ trợ định dạng này hoặc thay bằng công cụ đo thời gian tương ứng.

### Đọc luồng artifact trong cấu hình

- prepare_dependencies lưu node_modules/ thành artifact trong hai giờ.
- lint và unit_tests khai báo needs tới prepare_dependencies, vì vậy job chỉ bắt đầu khi dependency đã sẵn sàng và nhận artifact đó.
- build chờ prepare_dependencies, lint và unit_tests. Artifact chỉ được tải từ prepare_dependencies; lint và unit_tests chỉ là điều kiện hoàn tất.
- deploy_preview chỉ nhận artifact từ build, vì vậy thư mục dist/ là đầu vào được tạo bởi đúng job build trong pipeline.

Khi dùng needs, job có thể chạy ngay khi các dependency được khai báo hoàn tất, không cần đợi tất cả job của stage trước. Điều này hữu ích cho DAG lớn, nhưng cần khai báo đủ các merge gate. Trong ví dụ, build cần cả lint và unit_tests nên khai báo cả hai trong needs.

## 9. Hiểu cache miss và artifact expiration

Pipeline phải xử lý được các trường hợp:

**Cache miss:** Runner không tìm thấy cache key, cache backend không khả dụng hoặc cache đã hết hạn. Job prepare_dependencies vẫn chạy npm ci và tạo node_modules/ artifact. Kết quả vẫn đúng, chỉ chậm hơn.

**Lockfile thay đổi:** cache key thay đổi theo package-lock.json. npm ci cài dependency theo lockfile mới và cache được cập nhật dưới key mới.

**Artifact hết hạn:** job downstream của cùng pipeline thông thường tải artifact đã được tạo theo quan hệ needs. Nếu artifact bị xóa hoặc hết hạn trước khi job cần nó chạy, job tiêu thụ sẽ không thể lấy đầu vào. Đặt expire_in đủ dài cho thời gian pipeline, manual approval và thời gian deploy dự kiến.

**Runner khác:** cache cần được chia sẻ qua backend phù hợp nếu job chạy trên nhiều Runner. Local cache trên một máy không bảo đảm job tiếp theo ở máy khác tìm thấy. Artifact do GitLab quản lý theo pipeline giúp job lấy đúng đầu ra dù Runner khác nhau.

**Job bị hủy:** cache có thể chưa được cập nhật nếu job writer không hoàn tất thành công. Không thiết kế pipeline dựa trên giả định cache luôn được ghi.

## 10. Bảo vệ cache và artifact

Cache có thể được ghi bởi pipeline không đáng tin cậy. Nếu job release tin cậy khôi phục cache do merge request từ fork tạo ra, dữ liệu cache có thể bị đầu độc và ảnh hưởng đến lệnh build hoặc công cụ được thực thi.

Các biện pháp:

- Không đưa secret vào cache hoặc artifact.
- Không dùng chung cache key ghi được giữa pipeline untrusted và release nếu không có ranh giới tin cậy.
- Giữ tách biệt cache protected/non-protected theo thiết lập GitLab phù hợp; không tắt cơ chế phân tách nếu chưa đánh giá rủi ro.
- Chỉ định job nào được ghi cache; các consumer chỉ đọc bằng policy pull nếu cần cache.
- Giới hạn thời gian lưu artifact và cache; xóa dữ liệu nhạy cảm nếu lỡ đưa vào.
- Dùng protected Runner, protected ref và protected environment cho deploy job.
- Không coi artifact là nơi lưu secret lâu dài; artifact có thể được tải bởi người có quyền truy cập pipeline.

Nếu cache bị nghi ngờ đầu độc, đổi cache key/prefix để tạo namespace mới, xóa cache cũ theo quyền quản trị và kiểm tra pipeline đã khôi phục dữ liệu nào.

## 11. Khi nào artifact node_modules không phù hợp?

Chuyển node_modules/ qua artifact tiện lợi khi các job dùng chung môi trường tương thích. Tuy nhiên, nó không phải giải pháp tối ưu cho mọi repository:

- Native addon có thể phụ thuộc OS, CPU architecture, libc hoặc phiên bản Node.js.
- node_modules/ có thể chứa file lớn, làm tăng thời gian nén và tải artifact.
- Một số package postinstall cần chạy trong môi trường của job tiêu thụ.
- Artifact có giới hạn dung lượng hoặc thời hạn lưu theo cấu hình GitLab.
- Runner có thể có network nhanh tới package registry nhưng artifact transfer chậm hơn cài lại.

Các phương án thay thế:

1. Mỗi job tự chạy npm ci nhưng dùng cache .npm/ để giảm tải download.
2. Dùng image build đã đóng gói dependency ổn định nếu dependency thay đổi ít và image được cập nhật có kiểm soát.
3. Chia pipeline theo package để chỉ cài dependency của workspace bị ảnh hưởng.
4. Dùng cache dependency riêng theo lockfile và runtime; vẫn để job cài lại dependency nếu cần tái tạo môi trường.

Hãy đo tổng chi phí của giải pháp, không chỉ đo thời gian npm ci. Artifact lớn có thể chuyển chi phí từ registry sang GitLab artifact storage và network.

## 12. Tính hiệu quả tối ưu

Sau khi áp dụng pipeline mới, chạy lại ít nhất năm lần trong cùng điều kiện và ghi kết quả:

| Lần chạy | Cache trạng thái | Prepare dependency (ms) | Lint (ms) | Unit test (ms) | Build (ms) | Artifact tải (MB) | Queue time (s) | Pipeline duration (s) |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | Cold |  |  |  |  |  |  |  |
| 2 | Warm |  |  |  |  |  |  |  |
| 3 | Warm |  |  |  |  |  |  |  |
| 4 | Warm |  |  |  |  |  |  |  |
| 5 | Warm |  |  |  |  |  |  |  |
| Median warm | Warm |  |  |  |  |  |  |  |

Không gộp lần cold với các lần warm khi tính median warm. Báo cáo riêng:

- Baseline median pipeline duration.
- Optimized cold median pipeline duration.
- Optimized warm median pipeline duration.
- Median queue time.
- Median command duration của npm ci, lint, test và build.
- Kích thước artifact node_modules và dist.
- Cache hit/miss hoặc thông tin restore/upload trong job log.

Một pipeline có thể cải thiện rõ ở lần warm nhưng không cải thiện lần cold. Điều đó không nhất thiết là vấn đề nếu workload thường chạy nhiều pipeline liên tiếp; tuy nhiên, cần nêu rõ tác động với pipeline đầu tiên sau khi cache hết hạn hoặc lockfile thay đổi.

Có thể ghi kích thước đầu ra để giải thích chi phí transfer:

~~~bash
du -sh node_modules dist .npm 2>/dev/null || true
~~~

Lệnh này chỉ dùng để chẩn đoán trong job Linux; nếu thư mục chưa tồn tại, output có thể báo thiếu. Không dùng kết quả kích thước thư mục thay cho kích thước artifact đã nén và tải lên GitLab; hãy đối chiếu thêm thông tin upload/download trong job log.

## 13. Ví dụ cách diễn giải kết quả

Giả sử sau khi đo, nhóm thấy:

- Baseline cài dependency ba lần trong ba job.
- Pipeline mới cài dependency một lần rồi chuyển node_modules qua artifact.
- Cache .npm/ giúp lần cài dependency sau nhanh hơn.
- Thời gian upload/download artifact tăng do node_modules lớn.

Khi đó, kết luận cần xem xét tổng thời gian:

| Thành phần | Baseline | Sau tối ưu | Cách diễn giải |
| --- | --- | --- | --- |
| Số lần npm ci | 3 | 1 | Giảm công việc cài lặp |
| Dependency cache | Không | Có | Có thể giảm tải registry ở lần chạy sau |
| node_modules transfer | Không | Có | Phát sinh upload/download artifact |
| Build output | Artifact dist/ | Artifact dist/ | Job deploy nhận đúng kết quả build |
| Pipeline duration | Đo thực tế | Đo thực tế | So sánh median trên cùng điều kiện |

Đây là mô tả dạng kết quả, không phải số liệu đo của repository cụ thể. Không kết luận pipeline nhanh hơn chỉ từ việc số lần npm ci giảm. Nếu artifact node_modules mất nhiều thời gian truyền, có thể giải pháp cache .npm/ và để mỗi job tự npm ci nhanh hơn về tổng thể.

## 14. Phân tích critical path

Pipeline duration thường bị quyết định bởi đường đi dài nhất trong DAG. Với baseline:

~~~text
Stage verify:
  lint:       npm ci + lint
  unit_tests: npm ci + test
  (hai job chạy song song)

Stage build:
  build:      npm ci + build
~~~

Với pipeline tối ưu:

~~~text
prepare:
  prepare_dependencies: npm ci (một lần)

verify:
  lint:       nhận node_modules + lint
  unit_tests: nhận node_modules + test
  (hai job chạy song song)

build:
  build:      nhận node_modules + chờ lint và test + build

deploy:
  deploy_preview: nhận dist artifact
~~~

Nếu prepare_dependencies mất 40 giây, lint 10 giây, unit test 25 giây, build 15 giây, đường đi chính xấp xỉ 40 + max(10, 25) + 15 = 80 giây, chưa tính queue và artifact transfer. Đây chỉ là phép tính minh họa; hãy thay bằng số liệu thực tế và tính thời gian tải artifact trong các job tiêu thụ.

Nếu build chỉ phụ thuộc prepare_dependencies mà không khai báo lint và unit_tests trong needs, build có thể chạy sớm hơn nhưng bỏ qua merge gate. Không đánh đổi tính đúng đắn để rút ngắn critical path.

## 15. Lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Job vẫn tải dependency dù đã cấu hình cache | Cache miss, key khác, Runner không chia sẻ cache hoặc path sai | Kiểm tra key, paths, backend và log cache restore |
| Cache cũ được dùng sau khi dependency thay đổi | Key không dựa trên lockfile hoặc prefix không phản ánh runtime | Dùng cache key files theo lockfile và prefix theo runtime |
| Job test không tìm thấy node_modules | Không khai báo needs artifact hoặc artifact path sai | Kiểm tra artifacts paths và needs:artifacts |
| Deploy không có dist/ | Build không lưu artifact hoặc deploy không tải artifact từ build | Lưu dist/ trong artifacts và khai báo needs tới build |
| Artifact quá lớn, tải lâu | Đưa quá nhiều file vào artifacts | Chỉ lưu thư mục/file cần cho job sau; cân nhắc cài lại dependency |
| Pipeline chạy sai khi cache bị xóa | Cache đang bị dùng như dữ liệu bắt buộc | Thiết kế job để tạo lại dữ liệu khi cache miss |
| Hai job ghi đè cache lẫn nhau | Nhiều writer dùng chung key | Chọn một writer; consumer dùng policy pull |
| node_modules lỗi trên Runner khác | Khác OS, kiến trúc hoặc runtime | Đồng nhất image/runtime hoặc chuyển sang cài dependency riêng |
| Build/deploy dùng binary cũ | Dùng cache cho đầu ra cần phát hành | Dùng artifact gắn với job build của pipeline hiện tại |
| Artifact hết hạn trước khi deploy thủ công | expire_in ngắn hơn thời gian chờ approval | Tăng expire_in hoặc thiết kế lại thời điểm tạo artifact |
| Cache chứa credential | Cache nhầm thư mục cấu hình hoặc secret file | Thu hồi/rotate credential, xóa cache và loại file khỏi paths |
| Thời gian job giảm nhưng pipeline không nhanh hơn | Queue time, artifact transfer hoặc job khác trở thành critical path | Phân tích từng thành phần và DAG, không chỉ command duration |

## 16. Bài tập thực hành

Thực hiện trên một branch thử nghiệm để có thể so sánh và sửa pipeline an toàn.

### Bước 1: Tạo baseline

1. Xác nhận package-lock.json được commit.
2. Thêm pipeline baseline ở mục 4.
3. Chạy pipeline trên một commit cố định.
4. Đo thời gian npm ci, lint, test, build, queue và pipeline.
5. Lặp lại ít nhất năm lần và tính median.

### Bước 2: Tách cache và artifact

1. Thêm cache .npm/ với key dựa trên package-lock.json và prefix theo Node.js.
2. Tạo job prepare_dependencies chạy npm ci một lần.
3. Lưu node_modules/ thành artifact có expire_in phù hợp.
4. Cho lint và unit_tests nhận artifact từ prepare_dependencies.
5. Giữ dist/ là artifact của job build.
6. Tạo deploy_preview chỉ nhận artifact từ build.

### Bước 3: Kiểm tra tính đúng đắn

1. Chạy pipeline với cache ấm.
2. Thay đổi package-lock.json trong branch thử nghiệm để tạo cache key mới.
3. Chạy lại và xác nhận cache miss vẫn không làm pipeline thất bại.
4. Kiểm tra lint/test/build nhận cùng dependency artifact.
5. Kiểm tra deploy_preview nhận đúng dist/ từ job build.
6. Xác nhận build không chạy nếu lint hoặc unit_tests thất bại.
7. Kiểm tra artifact có thời hạn lưu đủ cho quy trình review/deploy.

### Bước 4: Đo sau tối ưu

1. Chạy ít nhất năm pipeline tương đương.
2. Ghi riêng lần cold và các lần warm.
3. Đo command duration, queue time, artifact transfer và pipeline duration.
4. Tính median và tỷ lệ cải thiện.
5. Giải thích phần tiết kiệm và phần chi phí mới phát sinh.

### Bước 5: Thử tình huống lỗi

- Xóa cache hoặc đổi key để mô phỏng cache miss.
- Cho deploy job chạy sau khi artifact hết hạn trong môi trường thử nghiệm để hiểu lỗi.
- Tạm làm test thất bại và xác nhận build/deploy bị chặn.
- Chạy trên Runner khác để xác nhận artifact vẫn được tải, không phụ thuộc local workspace.
- Kiểm tra cache/artifact không chứa file secret.

## 17. Tiêu chí hoàn thành

| Tiêu chí | Bằng chứng cần có |
| --- | --- |
| Baseline hoạt động | Pipeline chạy lint, test, build thành công |
| Baseline được đo | Ít nhất năm lần chạy và median |
| Cache được tách đúng | Cache chỉ chứa dữ liệu dependency có thể tái tạo |
| Cache key phù hợp | Key đổi khi lockfile hoặc runtime prefix đổi |
| Dependency được bàn giao | lint/test/build nhận node_modules artifact từ prepare job |
| Build output được bàn giao | deploy nhận dist artifact từ build job |
| Merge gate đúng | Build/deploy không vượt qua lint/test thất bại |
| Cache miss an toàn | Pipeline vẫn tạo lại dependency và chạy đúng |
| So sánh công bằng | Cùng commit, Runner, image và điều kiện tải |
| Báo cáo có ý nghĩa | Có median trước/sau, cold/warm, queue và artifact size |
| Bảo mật | Không có secret trong cache/artifact và quyền deploy được giới hạn |

## 18. Câu hỏi tự đánh giá

**Câu 1: Vì sao .npm/ phù hợp làm cache nhưng dist/ nên là artifact?**

Trả lời: .npm/ là dữ liệu package download có thể tải lại khi cache mất. dist/ là đầu ra build cụ thể mà deploy cần nhận đúng từ job build trong pipeline hiện tại, nên cần được lưu và chuyển bằng artifact.

**Câu 2: Nếu cache key chỉ là npm, điều gì có thể xảy ra khi package-lock.json thay đổi?**

Trả lời: Nhiều trạng thái dependency khác nhau dùng chung một key. Điều đó làm cache khó kiểm soát và có thể gây xung đột giữa các job. Key dựa trên lockfile giúp tách cache theo bộ dependency.

**Câu 3: Vì sao cache miss không được làm pipeline thất bại?**

Trả lời: Cache là tối ưu hiệu năng và có thể bị xóa hoặc không tồn tại trên Runner hiện tại. Job phải có khả năng tạo lại dependency từ registry theo lockfile.

**Câu 4: Vì sao build cần needs tới lint và unit_tests?**

Trả lời: Để bảo đảm build chỉ chạy sau khi các merge gate bắt buộc hoàn tất. Nếu build chỉ phụ thuộc job prepare, nó có thể chạy trước khi test kết thúc và tạo đầu ra dù test thất bại.

**Câu 5: Tại sao phải đo queue time riêng với command duration?**

Trả lời: Queue time phản ánh khả năng cung cấp Runner; command duration phản ánh công việc bên trong job. Nếu queue là nút thắt, tối ưu npm ci không giải quyết được thời gian chờ trước khi job bắt đầu.

**Câu 6: Khi nào không nên chuyển node_modules/ bằng artifact?**

Trả lời: Khi artifact quá lớn, transfer chậm hơn cài dependency, hoặc các job khác OS/kiến trúc/runtime khiến native module không tương thích. Khi đó có thể cache package download và để từng job cài dependency.

## Kết luận

Cache và artifact có vai trò khác nhau trong pipeline GitLab CI/CD. Cache giúp giảm công việc có thể tái tạo giữa các lần chạy; artifact lưu đầu ra cụ thể để job sau sử dụng. Bằng cách đo baseline, chọn cache key theo lockfile, cài dependency một lần, chuyển dependency và build output bằng artifact, rồi đo lại trên cùng điều kiện, nhóm có thể chứng minh tối ưu nào thực sự có ích. Kết quả tốt cần đồng thời giảm thời gian phản hồi, giữ nguyên merge gate, chạy đúng khi cache miss và không làm lộ dữ liệu nhạy cảm.
