# Tối ưu thời lượng, khả năng tái lập và phạm vi build theo thay đổi

Một pipeline chất lượng cần đáp ứng **ba mục tiêu cùng lúc**: trả kết quả nhanh để reviewer không phải chờ lâu; tạo ra kết quả có thể kiểm chứng và tái lập từ một commit cụ thể; và chỉ chạy phần kiểm tra cần thiết khi phạm vi mã thay đổi, **không bỏ lọt rủi ro**. Một pipeline chạy nhanh nhưng bỏ qua kiểm thử khi sửa thư viện dùng chung sẽ làm code review mất giá trị. Một pipeline chạy toàn bộ trên mọi thay đổi tài liệu có thể đúng về an toàn nhưng gây chờ đợi và lãng phí tài nguyên.

Bài học thuộc chương **Pipeline nâng cao** của mô-đun **`COLLABORATION_BITBUCKET`**. Nội dung áp dụng trong quy trình tổ chức cộng tác trên Bitbucket qua workspace, repository Git, phân quyền, branch, pull request (PR), code review, merge checks, Bitbucket Pipelines, webhook, runner và chính sách bảo mật. Trọng tâm là **tối ưu có đo lường**: giảm *wall-clock time*, bảo đảm *reproducible build* và lựa chọn đúng *affected scope*.

> **Phạm vi:** Các ví dụ sử dụng **Bitbucket Cloud Pipelines** và tệp `bitbucket-pipelines.yml`. Những đường dẫn như `services/api`, `apps/web`, tên npm scripts, tên workspace và hình thức release đều là minh họa, không phải mặc định của Bitbucket. Khả năng dùng runner, cấu hình tài nguyên, điều kiện động, định mức concurrency và tính năng merge checks phụ thuộc gói, phiên bản runtime và chính sách workspace. Đối chiếu tài liệu Atlassian và kiểm thử trên repository thử nghiệm trước khi áp dụng thực tế.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Đo thời lượng pipeline và xác định bước nằm trên **critical path**.
2. Phân biệt **thời gian chờ kết quả** với **tổng thời gian tài nguyên/build minutes**.
3. Sử dụng cache cho dependency, hiểu vì sao cache không thay thế lockfile hoặc artifact.
4. Giữ môi trường build nhất quán bằng commit SHA, phiên bản công cụ, Docker image digest và cấu hình xác định.
5. Chạy kiểm thử song song, chia test theo shard và truyền artifact giữa các bước đúng cách.
6. Dùng `condition: changesets`, `includePaths` và `excludePaths` để giới hạn công việc theo file thay đổi.
7. Nhận diện rủi ro khi PR pipeline xét nhiều commit nhưng branch pipeline chỉ xét commit cuối đối với changeset conditions.
8. Không để việc bỏ qua một step tạo ra **build xanh giả**, nhất là với dependency chung, CI config, secret và bảo vệ nhánh.
9. Lập kế hoạch rollout, kiểm thử và rollback khi cải tiến pipeline.

## 2. Ba trục tối ưu không thể đánh đồng

| Trục | Câu hỏi chính | Chỉ số hoặc bằng chứng | Rủi ro khi tối ưu sai |
| --- | --- | --- | --- |
| **Thời lượng (speed)** | Bao lâu sau push/PR reviewer có kết quả? | Median/p95 wall-clock, queue time, setup/install/test/upload time. | Tăng song song nhưng tổng chi phí tăng hoặc làm quá tải runner. |
| **Tái lập (reproducibility)** | Cùng input, môi trường và revision có tạo cùng kết quả? | Commit SHA, lockfile, image digest, toolchain, artifact checksum, test ổn định. | Cache cũ, image tag trôi, phụ thuộc mạng làm kết quả thay đổi. |
| **Phạm vi (affected scope)** | Thay đổi này phải build/test phần nào? | Paths, dependency graph, test matrix, tỷ lệ false skip. | Thay đổi dùng chung hoặc config không chạy test cần thiết. |

Mục tiêu thực tế không phải “pipeline ngắn nhất” mà là **thời gian phản hồi hợp lý với mức tin cậy đủ để đưa thay đổi vào nhánh được bảo vệ**.

### 2.1. Thời gian pipeline gồm những gì?

Một cách phân rã:

~~~text
Tổng thời gian chờ = queue + startup/clone + restore cache
                  + install/build/test + upload artifact/report
                  + bước nối tiếp khác
~~~

Mỗi step có thời gian riêng, nhưng khi các step chạy **song song**, thời gian chờ của nhóm gần với **step chậm nhất**, không phải tổng từng step. Đây là lý do cần đo *critical path*.

Ví dụ minh họa:

| Giai đoạn | Chạy nối tiếp | Chạy song song phù hợp |
| --- | --- | --- |
| Chuẩn bị + cài dependency | 3 phút | 3 phút |
| Unit test API | 7 phút | Chạy cùng web test. |
| Unit test Web | 5 phút | Chạy cùng API test. |
| Tổng hợp báo cáo | 2 phút | 2 phút |
| **Wall time gần đúng** | **17 phút** | **12 phút** |

Đây là phép tính minh họa, bỏ qua overhead. **Tổng build minutes tính phí có thể không giảm** khi chạy parallel; số phút sử dụng là tổng thời lượng các step có tính đến cấu hình tài nguyên và chính sách billing. Parallel chủ yếu giúp người phát triển **nhận kết quả sớm hơn**.

Nguồn: [Atlassian — Parallel step options](https://support.atlassian.com/bitbucket-cloud/docs/parallel-step-options/).

## 3. Đo trước, tối ưu sau

### 3.1. Tạo baseline

Trước khi sửa YAML, thu thập mẫu từ nhiều PR có kích thước và loại thay đổi khác nhau:

- Thời gian queue chờ runner và thời gian startup.
- Thời gian clone/fetch, giải nén cache, cài dependency.
- Thời gian compile, test từng nhóm, quét bảo mật, xuất report/artifact.
- Tổng **elapsed/wall-clock** và mức sử dụng build minutes.
- P50 và P95, tỷ lệ thất bại, tỷ lệ rerun, tỷ lệ flaky test.
- Tần suất PR chỉ sửa docs so với thay đổi API/web/config chung.
- Số lần step bị skip và lý do skip.

Một bảng baseline ví dụ:

| Loại PR | P50 trước tối ưu | Nút thắt | Giả thuyết |
| --- | --- | --- | --- |
| Chỉ thay `docs/**` | 9 phút | Vẫn build toàn ứng dụng. | Giữ lint/secret scan cơ bản, bỏ build không liên quan. |
| Sửa API | 15 phút | Tải package và test nối tiếp. | Cache download, chạy test độc lập song song. |
| Sửa package chung | 18 phút | Test API + Web đều cần chạy. | Giữ đầy đủ phạm vi, tối ưu build/cache. |
| Sửa cấu hình CI | 14 phút | Không có test xác thực pipeline config. | Chạy validation và test các tuyến có thể bị ảnh hưởng. |

Không lấy **một lần build có cache nóng** làm đại diện cho hiệu năng thực. Cần đo cả **cold cache** và **warm cache**, nhiều kích thước PR, tải runner và biến động mạng.

### 3.2. Phân biệt tối ưu thực sự với thay đổi số liệu

- Giảm step bằng cách **skip test cần thiết** không phải cải thiện chất lượng.
- Tăng `size` có thể rút thời gian nhưng sử dụng nhiều tài nguyên hơn.
- Chạy parallel rút elapsed time nhưng không chắc giảm tổng minutes.
- Cache quá lớn có thể mất nhiều thời gian tải/giải nén hơn thời gian tiết kiệm được.
- Một test bị flaky thường khiến rerun tốn nhiều thời gian hơn việc sửa tận gốc.

**Nguyên tắc:** Mỗi thay đổi tối ưu cần có một giả thuyết, chỉ số đo và tiêu chí không được giảm chất lượng.

## 4. Khả năng tái lập bắt đầu từ việc cố định input

Tái lập một build nghĩa là có thể đối chiếu **cùng mã, dependency, cấu hình, toolchain và điều kiện chạy**. Pipeline “chạy xanh” không đồng nghĩa kết quả chắc chắn tái lập.

### 4.1. Năm lớp input cần kiểm soát

| Lớp | Cách kiểm soát | Ví dụ lỗi |
| --- | --- | --- |
| **Mã nguồn** | Dùng commit SHA thực sự được pipeline build. | Dùng HEAD đang di chuyển của `main` khi upload artifact. |
| **Toolchain** | Pin phiên bản Node/JDK/Go, image digest, build tools. | `image: node:latest` thay đổi ngầm sau mỗi pull. |
| **Dependency** | Lockfile được commit và install theo chế độ cố định. | Dùng `npm install` cập nhật lockfile trong CI. |
| **Biến môi trường** | Định nghĩa rõ config, locale, timezone và feature flags. | Test phụ thuộc ngày hiện tại hoặc default timezone. |
| **External input** | Dữ liệu test cố định, mock bên thứ ba hoặc snapshot có version. | Download trực tiếp dữ liệu “mới nhất” mỗi lần chạy. |

Bitbucket cung cấp biến mặc định `BITBUCKET_COMMIT` biểu thị commit liên quan đến lần pipeline. Ghi biến này trong metadata artifact, kèm source branch/PR nếu thích hợp. Không suy ra kết quả scan trên commit A có hiệu lực cho commit B chỉ vì cùng tên branch.

### 4.2. Docker image tag không phải digest bất biến

Ví dụ:

~~~yaml
# Minh họa đơn giản, nhưng tag có thể được registry cập nhật:
image: node:22
~~~

Có thể dùng image theo **SHA-256 digest** để kiểm soát chính xác nội dung:

~~~yaml
# Thay YOUR_VERIFIED_IMAGE_DIGEST bằng digest thật lấy từ registry tin cậy.
# Đây là mẫu cấu trúc, KHÔNG thể chạy nguyên văn.
image:
  name: node@sha256:YOUR_VERIFIED_IMAGE_DIGEST
~~~

Không dùng một digest giả vào pipeline production. Quy trình đúng:
1. Chọn image từ registry được duyệt và xác minh kiến trúc hỗ trợ.
2. Lấy digest do registry công bố; lưu phiên bản/digest trong hồ sơ build.
3. Kiểm tra công cụ bên trong image (`node --version`, `npm --version`).
4. Cập nhật digest định kỳ qua PR, chạy test trước khi merge.
5. Quét image và quản lý bản vá bảo mật; **pin không có nghĩa giữ một image lỗi thời vĩnh viễn**.

Nguồn: [Atlassian — Use Docker images as build environments](https://support.atlassian.com/bitbucket-cloud/docs/use-docker-images-as-build-environments/).

### 4.3. Install theo lockfile

Với dự án Node.js có `package-lock.json` đã commit, dùng:

~~~bash
node --version
npm --version
npm ci
npm run build
npm test
~~~

`npm ci` yêu cầu lockfile nhất quán và triển khai dependency theo bản khóa. Nếu lockfile sai hoặc dependency thiếu, pipeline cần **fail** thay vì tự ý sửa lockfile trong CI. Với pnpm/Yarn/Gradle/Maven, dùng cơ chế khóa version/dependency và lệnh strict tương ứng; không giả định `npm ci` phù hợp với mọi dự án.

**Tái lập mạnh hơn** còn đòi hỏi kiểm soát registry, integrity checksum, dependency có native compilation, base image, timezone/locale, dữ liệu test và tool version.

## 5. Cache tăng tốc, không phải nguồn sự thật

**Cache** lưu những dữ liệu *có thể tái tạo*, giúp pipeline không phải tải hoặc build lại dependency từ đầu. Cache khác với lockfile và artifact:

| Đối tượng | Mục đích | Có thể mất không? | Có dùng làm artifact phát hành không? |
| --- | --- | --- | --- |
| **Lockfile** | Cố định dependency tree. | Không nên; phải được version trong Git. | Không, chỉ mô tả đầu vào. |
| **Cache** | Tăng tốc tải/cài dependency/build trung gian. | **Có**, phải coi là dữ liệu tạm. | **Không**. |
| **Artifact** | Truyền output giữa steps hoặc giữ bằng chứng build. | Có retention/quota; không thay kho lưu phát hành dài hạn. | Có thể, nếu đã kiểm chứng provenance/checksum. |
| **Release image/package** | Đối tượng được đưa tới môi trường. | Phải có registry/storage và chính sách retention. | **Có**, phải gắn SHA/tag/digest rõ ràng. |

### 5.1. Pre-defined cache và custom cache

Bitbucket Pipelines có các pre-defined cache như `node`, `pip`, `maven`, `gradle` và một số công cụ khác. Những cache có sẵn **không hỗ trợ file-based cache keys**; muốn kiểm soát việc tạo cache theo lockfile, tạo **custom cache**.

Ví dụ custom cache cho npm download directory:

~~~yaml
definitions:
  caches:
    npm-downloads:
      key:
        files:
          - package-lock.json
      path: ~/.npm
~~~

Trong step:

~~~yaml
- step:
    name: Install and test
    caches:
      - npm-downloads
    script:
      - npm ci --prefer-offline
      - npm test
~~~

`npm ci` xóa/cài lại `node_modules` theo lockfile, còn cache `~/.npm` tăng tốc phần download/tarball; cách này hạn chế việc tái sử dụng mù một cây `node_modules` không phù hợp.

**Lưu ý:** Cách khai báo cache bằng `definitions.caches` và `key.files` là cấu trúc của Bitbucket Pipelines. File `package-lock.json` và scripts ví dụ phải tồn tại trong repository thật.

### 5.2. Vòng đời cache và invalidation

Theo tài liệu Atlassian:
- Cache được lưu khi build thành công và cache chưa có.
- Cache được restore vào đầu build nếu đã tồn tại.
- Cache chỉ được lưu khi **dung lượng nén dưới 1 GB**.
- Cache **cũ hơn một tuần** có thể tự bị xóa và cần xây lại.
- Có thể xóa cache thủ công trong giao diện Pipelines.
- Cache không bảo toàn symlink theo cách luôn hữu ích với mọi công cụ.

**Hệ quả:** Pipeline phải chạy thành công cả khi cache trống. Nếu xóa cache mà build thất bại, vấn đề nằm ở tính đúng đắn/tái lập của dự án, không phải chỉ ở tối ưu hiệu năng.

Nguồn: [Atlassian — Caches](https://support.atlassian.com/bitbucket-cloud/docs/cache-dependencies/).

### 5.3. Rủi ro cache

- **Cache key thiếu lockfile:** dependency thay đổi nhưng pipeline phục hồi gói cũ.
- **Cache chứa secret:** dữ liệu nhạy cảm tồn tại ngoài phạm vi sử dụng mong muốn.
- **Cache quá lớn:** thời gian tải/giải nén có thể lớn hơn thời gian cài từ đầu.
- **Cache ghi từ nguồn chưa tin cậy:** nguy cơ dependency poisoning; cân nhắc ai được phép viết/đọc cache.
- **Cache bị mất:** không nên khiến build không thể hoàn thành.
- **Nhiều bước song song cùng ghi cache:** khó dự đoán cache nào được tạo; cần bước chuẩn bị phù hợp hoặc kiểm thử cụ thể.

**Quy tắc:** Cache phải có **khóa theo input ảnh hưởng tới nội dung**; nếu công cụ/toolchain thay đổi đáng kể, có thể cần invalidation theo file cấu hình và phiên bản.

## 6. Chạy song song để rút critical path

Các test độc lập có thể chạy song song; các bước có quan hệ dữ liệu phải giữ thứ tự.

~~~mermaid
flowchart LR
    A["Clone + restore dependencies"] --> B["Build output"]
    B --> C["API integration tests"]
    B --> D["Web smoke tests"]
    B --> E["Security scan"]
    C --> F["Aggregate results"]
    D --> F
    E --> F
    F --> G["Review / merge checks"]
~~~

### 6.1. Ví dụ parallel steps

~~~yaml
pipelines:
  custom:
    full-validation:
      - step:
          name: Build once
          script:
            - ./scripts/build.sh
          artifacts:
            - "dist/**"
      - parallel:
          fail-fast: true
          steps:
            - step:
                name: Contract tests
                script:
                  - ./scripts/test-contract.sh
            - step:
                name: Smoke tests
                script:
                  - ./scripts/test-smoke.sh
~~~

Các file `./scripts/build.sh`, `./scripts/test-contract.sh` và `./scripts/test-smoke.sh` là **script của dự án**, cần được tạo và kiểm chứng; chúng không phải lệnh tích hợp sẵn của Bitbucket. Ở ví dụ này, hai step test có thể đọc artifact `dist/**` do **step trước nhóm parallel** xuất ra.

**Giới hạn quan trọng từ Atlassian:**
- Các step trong **cùng một parallel group không thể sử dụng artifact vừa được tạo bởi step đồng cấp khác trong nhóm**.
- Các step chạy **sau** parallel group có thể đọc tập artifact từ những step trước, tùy xung đột đường dẫn.
- Nếu parallel steps ghi artifact cùng path, file từ bước đứng sau trong YAML có thể thắng theo quy tắc hợp nhất; nên dùng **tên file/path riêng**.
- `fail-fast: true` có thể dừng các step đồng cấp khi một step lỗi; dùng cho những job thất bại khiến phần còn lại không còn giá trị.
- Giới hạn số step, concurrency và tài nguyên phụ thuộc kế hoạch workspace/runtime.

Nguồn: [Atlassian — Parallel step options](https://support.atlassian.com/bitbucket-cloud/docs/parallel-step-options/) và [Pipeline artifacts](https://support.atlassian.com/bitbucket-cloud/docs/use-bitbucket-artifacts-in-step/).

### 6.2. Chia test theo shard

Khi một bộ test dài không phụ thuộc thứ tự, có thể chia thành N shard. Atlassian cung cấp biến:
- `BITBUCKET_PARALLEL_STEP`: chỉ số step trong nhóm, bắt đầu từ **0**.
- `BITBUCKET_PARALLEL_STEP_COUNT`: số step của nhóm.

Trong một step parallel, script minh họa:

~~~bash
./scripts/run-tests-shard.sh \
  "$BITBUCKET_PARALLEL_STEP" \
  "$BITBUCKET_PARALLEL_STEP_COUNT"
~~~

Script này **phải do dự án triển khai**. Nó cần chia tập test theo quy tắc xác định, bảo đảm **mỗi test chạy đúng một lần**, không bỏ test hoặc test trùng, và có cách phát hiện shard thiếu. Nếu test dùng database/port/file cố định, phải cô lập state của từng shard để tránh race condition.

### 6.3. Không phải bước nào cũng nên chạy song song

| Bước | Có nên parallel? | Giải thích |
| --- | --- | --- |
| Unit test API và Web độc lập | Thường có | Giảm chờ, nếu không chia sẻ state. |
| Hai nhóm integration test dùng chung DB | Chỉ khi có isolation | Cùng sửa DB dễ gây flaky. |
| Build tạo artifact và test tiêu thụ artifact | **Build trước**, test sau | Test không nên dùng output chưa tồn tại. |
| Scan độc lập sau build | Có thể | Phụ thuộc input/report cần thiết. |
| Deploy staging và production | Không tự động | Cần chính sách approval, sequencing và quyền môi trường. |
| Migrate DB và start app mới | Thường có thứ tự | Phải bảo đảm tương thích và rollback. |

Parallel tối ưu **thời gian chờ**, nhưng nếu tăng quá nhiều step có thể gây contention tài nguyên và làm thời gian thực tế tăng.

## 7. Build theo phạm vi thay đổi với changesets

`condition: changesets` trong Bitbucket Pipelines cho phép **chạy hoặc bỏ qua step/stage** tùy file thay đổi. Hai lựa chọn phổ biến là:
- **`includePaths`**: step chạy nếu **ít nhất một file thay đổi** khớp một pattern trong danh sách.
- **`excludePaths`**: step được **bỏ qua chỉ khi tất cả file thay đổi** đều nằm trong tập pattern loại trừ; nếu có file ngoài tập đó, step sẽ chạy.

**Không dùng đồng thời `includePaths` và `excludePaths` trong cùng một điều kiện `changesets`**. Pattern được tính **tương đối với thư mục clone gốc** và theo glob, không phải regular expression tùy ý.

### 7.1. Cú pháp includePaths

~~~yaml
- step:
    name: Test API when relevant
    condition:
      changesets:
        includePaths:
          - "services/api/**"
          - "packages/shared/**"
          - "package-lock.json"
          - "bitbucket-pipelines.yml"
    script:
      - npm ci
      - npm run test:api
~~~

Mục tiêu: Step API chạy khi sửa mã API, package dùng chung, lockfile hoặc CI config. Các path là ví dụ, cần sửa theo **dependency graph thực**. Nếu `apps/web` gọi API thông qua generated SDK, việc sửa OpenAPI schema hoặc generator phải được thêm vào includePaths.

### 7.2. Cú pháp excludePaths

~~~yaml
- step:
    name: Build unless docs-only
    condition:
      changesets:
        excludePaths:
          - "docs/**"
          - "*.md"
    script:
      - npm ci
      - npm run build
~~~

Nếu PR chỉ sửa `docs/guide.md` và `README.md` ở gốc, step có thể bị skip. Nếu PR đồng thời sửa `services/api/refund.ts`, step vẫn chạy vì có file **không khớp** tập loại trừ.

**Chú ý:** `*.md` thường chỉ bao phủ một cấp đường dẫn; các file Markdown lồng sâu nên được liệt kê rõ phạm vi phù hợp. Không đưa `**/*.yml` vào danh sách bỏ qua nếu các file YAML đó có thể ảnh hưởng đến cấu hình build, triển khai hoặc bảo mật.

### 7.3. Sự khác biệt quan trọng giữa PR và branch pipelines

Theo Atlassian:

- Trong **`pull-requests` pipeline**, `changesets` xét **tất cả commit thuộc PR**. Một file khớp trong bất kỳ commit được xét nào có thể khiến step chạy.
- Với **các loại pipeline khác**, changeset condition chỉ xét **commit cuối**. Nếu push nhiều commit cùng lúc, những thay đổi ở commit trước có thể không được phản ánh trong phép kiểm tra mà bạn kỳ vọng.

Ví dụ:
1. Commit 1 sửa `packages/shared/auth.ts`.
2. Commit 2 chỉ sửa `docs/README.md`.
3. Một **branch pipeline** điều kiện includePaths `packages/shared/**` có thể bỏ qua test nếu chỉ xét commit 2.
4. **PR pipeline** xét các commit của PR nên nhận diện phần sửa shared package.

Đây là lý do không nên copy y nguyên điều kiện changesets của PR vào nhánh bảo vệ rồi mặc định mọi sửa đổi đều được kiểm tra. Với build **trên `main`, release hoặc khi phát hành**, nên có pipeline toàn diện hoặc cơ chế xác định diff đầy đủ đã được kiểm chứng.

Nguồn: [Atlassian — Step options: changesets](https://support.atlassian.com/bitbucket-cloud/docs/step-options/).

### 7.4. Glob: một cấp và nhiều cấp

| Pattern | Ý nghĩa minh họa | Ngộ nhận dễ gặp |
| --- | --- | --- |
| `services/api/*` | File trong một cấp dưới `services/api`. | Không chắc bắt file nhiều cấp như `src/auth/x.ts`. |
| `services/api/**` | Các file/thư mục lồng sâu. | Không phải regex. |
| `package-lock.json` | Tệp lockfile ở gốc. | Không bao phủ lockfile riêng ở subproject. |
| `**/*.ts` | File TypeScript trong các thư mục lồng. | Theo tài liệu dynamic conditions, có thể **không** khớp file TypeScript ở repo root. |
| `docs/**` | Tài liệu dưới `docs`. | Không tự bao gồm README ở gốc. |

Multiple includePaths dùng logic **OR**: chỉ cần một pattern khớp. Với excludePaths, step chạy nếu có file thay đổi **ngoài** các pattern loại trừ.

Nguồn: [Atlassian — Dynamic step conditions](https://support.atlassian.com/bitbucket-cloud/docs/dynamic-step-conditions/).

## 8. Ví dụ tổng hợp: monorepo Payments

Giả sử repository `acme-engineering/payments-platform` có cấu trúc:

~~~text
payments-platform/
├── bitbucket-pipelines.yml
├── package.json
├── package-lock.json
├── services/
│   └── api/
├── apps/
│   └── web/
├── packages/
│   └── shared/
├── scripts/
│   └── ci/
└── docs/
    └── README.md
~~~

Đội muốn:
- Mọi PR chạy kiểm tra **cơ bản không được bỏ qua**.
- PR sửa API hoặc shared package chạy API tests.
- PR sửa Web hoặc shared package chạy Web tests.
- PR chỉ sửa docs có thể skip build ứng dụng, nhưng **không skip kiểm tra tài liệu/bảo mật cơ bản**.
- `main` luôn chạy xác minh toàn diện sau merge, không phụ thuộc changesets chỉ xét commit cuối.
- Cache npm download được quản lý theo lockfile để tăng tốc mà không bỏ qua install đúng.

### 8.1. Mẫu bitbucket-pipelines.yml

~~~yaml
# Ví dụ Bitbucket Cloud, cần thay scripts bằng lệnh thực của repository.
# image: node:22 là ví dụ dễ đọc; bản production nên pin digest được phê duyệt.
image: node:22

definitions:
  caches:
    npm-downloads:
      key:
        files:
          - package-lock.json
      path: ~/.npm

pipelines:
  pull-requests:
    '**':
      # Bước nền tảng luôn chạy với mọi PR.
      - step:
          name: Baseline lint and critical checks
          caches:
            - npm-downloads
          script:
            - npm ci --prefer-offline
            - npm run lint
            - npm run test:critical

      # Hai nhóm test độc lập, mỗi nhóm chỉ chạy khi file liên quan thay đổi.
      - parallel:
          fail-fast: true
          steps:
            - step:
                name: API tests
                condition:
                  changesets:
                    includePaths:
                      - "services/api/**"
                      - "packages/shared/**"
                      - "package.json"
                      - "package-lock.json"
                      - "bitbucket-pipelines.yml"
                      - "scripts/ci/**"
                caches:
                  - npm-downloads
                script:
                  - npm ci --prefer-offline
                  - npm run test:api

            - step:
                name: Web tests
                condition:
                  changesets:
                    includePaths:
                      - "apps/web/**"
                      - "packages/shared/**"
                      - "package.json"
                      - "package-lock.json"
                      - "bitbucket-pipelines.yml"
                      - "scripts/ci/**"
                caches:
                  - npm-downloads
                script:
                  - npm ci --prefer-offline
                  - npm run test:web

      # Chỉ bỏ qua khi mọi file thay đổi thuộc tập docs-only.
      - step:
          name: Build affected application
          condition:
            changesets:
              excludePaths:
                - "docs/**"
                - "*.md"
          caches:
            - npm-downloads
          script:
            - npm ci --prefer-offline
            - npm run build
          artifacts:
            - "dist/**"

  branches:
    main:
      - step:
          name: Full verification on main
          caches:
            - npm-downloads
          script:
            - npm ci --prefer-offline
            - npm run verify:all
~~~

**Giả định của ví dụ:** `package.json` có scripts `lint`, `test:critical`, `test:api`, `test:web`, `build` và `verify:all`, và lệnh build ghi output vào `dist/`. Chúng là **script của dự án**, không phải lệnh mặc định của Bitbucket. Nếu là monorepo pnpm/Yarn/Turborepo hoặc mỗi package có lockfile riêng, cần điều chỉnh cache key, command và dependency graph.

### 8.2. Phân tích các quyết định trong mẫu

| Thiết kế | Lợi ích | Điều phải kiểm chứng |
| --- | --- | --- |
| Bước baseline không có condition | Mỗi PR vẫn có tín hiệu kiểm tra tối thiểu. | Baseline phải gồm những kiểm tra bắt buộc, không chỉ `echo ok`. |
| API/Web chạy parallel | Giảm đường tới kết quả review. | Test thực sự độc lập và không dùng chung DB/port. |
| `packages/shared/**` trong cả hai | Thay đổi dùng chung kích hoạt cả API và Web tests. | Dependency thực tế có thể còn mã dùng chung khác. |
| `package-lock.json`, `package.json` trong includePaths | Thay đổi dependency chạy lại cả hai nhóm test. | Có thêm lockfile dưới project con không? |
| `bitbucket-pipelines.yml` và `scripts/ci/**` | Thay đổi hạ tầng kiểm thử không bị skip theo nhánh. | Script khác cũng có thể ảnh hưởng build. |
| Build step `excludePaths` cho docs-only | Giảm việc build ứng dụng không liên quan. | PR chứa docs + code vẫn phải build. |
| `main` chạy `verify:all` | Không phụ thuộc limit chỉ xét commit cuối. | Phải phù hợp chính sách branch protection/merge checks. |
| Cache npm keyed by lockfile | Giảm download, invalidation khi dependency thay đổi. | Cold cache, mất cache và secret policy. |

### 8.3. Hạn chế cần nêu rõ

- Đây là **bản mẫu học tập**; không có cơ chế tự suy dependency graph từ tên path.
- `Build affected application` thực tế vẫn gọi `npm run build` cho cả ứng dụng khi có file ngoài docs; muốn chỉ build package bị ảnh hưởng cần script/build tool biết graph và target.
- PR pipeline và branch main pipeline có thể là **hai lần chạy khác nhau** cho những sự kiện khác nhau. Tránh trigger trùng mà không mang lại kiểm tra bổ sung.
- Nếu một hệ thống yêu cầu build/test toàn diện **trước merge**, không thể trông đợi chỉ chạy `verify:all` **sau merge vào main**. Cần cấu hình full validation trước merge, hoặc merge checks bổ sung phù hợp.
- Nếu repository có code generation, migration, schema, workflow hoặc script nằm ngoài paths đã liệt kê, phải thêm chúng vào includePaths hoặc chọn **fail-safe full build**.
- Tên image `node:22` không pin digest; áp dụng pinning trước khi dùng cho phát hành cần khả năng tái lập chặt chẽ.

## 9. Phạm vi build theo dependency graph

Sử dụng file path là một phép xấp xỉ. Trong monorepo, phần thay đổi có thể ảnh hưởng gián tiếp tới nhiều project.

~~~mermaid
flowchart TD
    S["packages/shared"] --> A["services/api"]
    S --> W["apps/web"]
    A --> IT["API integration tests"]
    W --> E2E["Web E2E tests"]
    C["Root config / lockfile"] --> A
    C --> W
~~~

### 9.1. Ma trận ảnh hưởng minh họa

| File thay đổi | API tests | Web tests | Full/integration |
| --- | --- | --- | --- |
| `services/api/refund.ts` | Có | Tùy contract phụ thuộc | Có khi thay đổi API contract. |
| `apps/web/components/Button.tsx` | Không, nếu độc lập | Có | Có khi ảnh hưởng end-to-end. |
| `packages/shared/auth.ts` | Có | Có | Nên kiểm tra integration liên quan. |
| `package-lock.json` | Có | Có | Nên kiểm tra rộng. |
| `bitbucket-pipelines.yml` | Có | Có | Xác minh CI config và môi trường. |
| `docs/README.md` | Không nhất thiết | Không nhất thiết | Docs lint/link/secret scan vẫn cần. |
| `db/migrations/2026...sql` | Có | Có thể | Integration/migration tests bắt buộc. |
| `infra/runner-config.yaml` | Có thể | Có thể | CI/security/full validation. |

Đây là **ma trận quyết định của nhóm**, không tự suy ra từ Bitbucket. Nếu không chắc file có ảnh hưởng hay không, **chọn chạy thêm kiểm thử** thay vì skip để được màu xanh.

### 9.2. Từ path filtering sang affected-target engine

Với repo lớn, có thể dùng công cụ build graph như Nx, Bazel, Turborepo hoặc một script nội bộ. Quy trình cần:
1. Xác định **base revision** và commit cần phân tích.
2. Tính tập file thay đổi theo **diff range đúng**.
3. Ánh xạ file tới target/package và các **dependent** cần kiểm tra.
4. Xử lý root config, lockfile, CI config và file không phân loại như **global impact**.
5. Chạy target cần thiết, giữ danh sách target vào log/artifact.
6. Chạy một bộ kiểm tra toàn diện theo lịch hoặc trên release branch để phát hiện sai sót của bộ suy luận.

**Không dùng `git diff HEAD~1` một cách máy móc cho mọi PR**. Một PR có thể chứa nhiều commit, merge commit hoặc shallow clone không có parent mong đợi. Khi tự tính diff, dùng base/head và Git history đúng phạm vi đã được xác minh, lấy đủ lịch sử khi cần.

## 10. Artifact và cache: dùng đúng dữ liệu giữa các steps

### 10.1. Khi nào dùng artifact?

Artifact phù hợp để truyền output do **step trước tạo ra** tới step sau:
- Package compile `dist/**`.
- Test report `reports/**`.
- Coverage report `coverage/**`.
- Scan result không nhạy cảm hoặc metadata có phạm vi kiểm soát.

Ví dụ:

~~~yaml
pipelines:
  custom:
    verify-built-output:
      - step:
          name: Produce package
          script:
            - ./scripts/build.sh
          artifacts:
            - "dist/**"
      - step:
          name: Verify same output
          script:
            - ./scripts/verify-dist.sh
~~~

Ở ví dụ này step 2 nhận output step 1. Không nên **rebuild lại artifact** với dependency mới rồi tự nhận đó là cùng đối tượng đã test. Tính reproducibility của release cần thêm checksum và provenance.

### 10.2. Bằng chứng provenance của artifact

Một manifest tối thiểu có thể gồm:

~~~text
repository: acme-engineering/payments-platform
source_commit: <SHA actually built>
build_pipeline: <pipeline/run identifier>
toolchain: <approved image digest, package manager version>
dependency_lock: <checksum of lockfile>
artifact_sha256: <SHA-256 of the produced archive/package>
security_scan: <linked report/check IDs>
~~~

Không nhầm placeholder này với file Bitbucket tự tạo. Nhóm có thể sinh manifest trong một build step, đưa cùng artifact vào nơi lưu được kiểm soát và dùng **chính artifact ấy** để triển khai. Nếu rebuild tại production bằng `npm install` không khóa version, rất khó chứng minh đối tượng deployed giống đối tượng đã test.

### 10.3. Giới hạn artifact và quyền

Artifact có giới hạn về thời gian lưu, kích thước và hành vi download theo loại/phiên bản. Không dùng artifact tạm của Pipelines làm nơi lưu pháp lý lâu dài; với release package, xuất bản sang registry/object storage được duyệt. Không đưa secret, token, dữ liệu khách hàng hoặc private key vào artifact và test reports.

Nguồn: [Atlassian — Pipeline artifacts](https://support.atlassian.com/bitbucket-cloud/docs/use-bitbucket-artifacts-in-step/).

## 11. Tối ưu runner và tài nguyên

### 11.1. Queue time không phải execution time

Nếu step chỉ chạy 4 phút nhưng phải đợi self-hosted runner 12 phút, tối ưu `npm ci` từ 2 phút còn 1 phút không giải quyết nút thắt chính. Cần:
- Theo dõi queue time và concurrency theo workspace/runner.
- Xem runner online/offline, capacity, CPU, RAM, disk I/O và network.
- Tránh nhiều pipeline cùng tranh một runner hoặc cùng cache/path tạm.
- Phân loại step cần tài nguyên lớn; không cấp máy mạnh cho mọi lint step.
- Cân bằng số parallel steps với quota và chi phí.

### 11.2. `size` và `max-time`

Bitbucket có các tùy chọn cấu hình step như `size` để cấp thêm tài nguyên, và `max-time` để giới hạn thời lượng step; các giá trị hợp lệ tùy gói và loại runner/runtime.

Ví dụ minh họa:

~~~yaml
- step:
    name: Memory-intensive integration tests
    size: 2x
    max-time: 30
    script:
      - ./scripts/test-integration.sh
~~~

Không cho rằng `size: 2x` chắc chắn nhanh gấp đôi. Nếu bottleneck là mạng, queue hoặc lock contention thì tăng CPU/RAM có thể gần như không giúp. Tăng size còn có thể ảnh hưởng chi phí tính phút; phải đo trước/sau.

### 11.3. Tách workload theo độ tin cậy

- Step build/test PR từ fork hoặc nhánh chưa tin cậy nên chạy trong môi trường **không có production secret**.
- Step release cần credential riêng, được bảo vệ bởi deployment permissions/approval khi sản phẩm hỗ trợ.
- Runner self-hosted có network và filesystem của tổ chức, cần cách ly môi trường, tránh cho PR không tin cậy chạy trên runner có quyền rộng.
- Không đặt token vào Docker build arguments vì có thể bị ghi vào layer/log; dùng secret mechanism được hỗ trợ.
- Cân nhắc giới hạn số job song song với các hệ thống dependency như database test để tránh quá tải và flaky test.

Nguồn: [Atlassian — Run Docker commands in Pipelines](https://support.atlassian.com/bitbucket-cloud/docs/run-docker-commands-in-bitbucket-pipelines/), [Variables and secrets](https://support.atlassian.com/bitbucket-cloud/docs/variables-and-secrets/).

## 12. Không được tối ưu bằng cách làm mất quality gate

Bitbucket Pipelines và merge checks là hai lớp khác nhau:
- **Pipelines** quyết định step nào chạy và kết quả của step đó.
- **Build status** báo trạng thái của CI trên commit.
- **Merge checks** kiểm tra yêu cầu build/approval/task theo cấu hình branch, gói và mức cưỡng chế.
- **Branch restrictions** giới hạn người push/merge vào branch quan trọng.
- **Reviewer** đánh giá nội dung và những thứ CI không tự bắt được.

### 12.1. Nguy cơ “xanh vì skip”

Ví dụ một PR sửa `packages/shared/auth.ts` nhưng đường dẫn includePaths chỉ có `services/api/**`. API test bị skip, baseline lint pass, PR có thể hiện một build thành công. Màu xanh này **không chứng minh** kiểm thử API đã chạy.

Hãy kiểm tra:
1. Những step nào chạy và những step nào **skipped**.
2. Điều kiện changeset có khớp đầy đủ các dependency.
3. Status build cần cho merge checks có đang phản ánh kiểm tra bắt buộc không.
4. Có yêu cầu full verification trước merge cho loại PR rủi ro cao không.
5. Khi commit mới tới PR, checks được cập nhật đúng revision và approvals có cần review lại không.

**Không dựa vào “số build xanh” nếu build đó chỉ chạy một lệnh vô nghĩa hoặc bỏ qua toàn bộ test bắt buộc.**

### 12.2. Chính sách fail-safe

| Loại thay đổi | Chính sách đề xuất |
| --- | --- |
| Docs-only có phạm vi rõ | Có thể skip build ứng dụng, nhưng chạy docs lint/link/secret scan và baseline. |
| Lockfile/toolchain/root config | Chạy lại mọi target chịu ảnh hưởng, hoặc full pipeline. |
| Shared library/schema | Chạy dependent tests và integration liên quan. |
| CI config/runner/secret wiring | Full CI validation và security review. |
| Auth, payment, migration | Không skip security/integration test chỉ vì path filter thiếu. |
| Release/hotfix | Full validation, provenance và approval theo quy trình. |

Trong gói hỗ trợ **merge checks cưỡng chế**, hãy dùng để bảo vệ nhánh đích; nhưng không mặc định mọi gói workspace cưỡng chế check giống nhau. Kiểm thử một PR thiếu điều kiện trong repository thử nghiệm để xác nhận hành vi thật.

Nguồn: [Atlassian — Suggest or require checks before a merge](https://support.atlassian.com/bitbucket-cloud/docs/suggest-or-require-checks-before-a-merge/).

## 13. Kiểm thử chiến lược changesets bằng ma trận

Trước khi rollout, lập ma trận expected-run như sau:

| PR thay đổi | Baseline | API | Web | Build | Rủi ro cần xem |
| --- | --- | --- | --- | --- | --- |
| Chỉ `docs/README.md` | Chạy | Skip | Skip | Skip | Docs checks vẫn cần. |
| `services/api/refund.ts` | Chạy | Chạy | Skip* | Chạy | *Nếu API contract tác động Web, cần bổ sung test. |
| `apps/web/cart.tsx` | Chạy | Skip | Chạy | Chạy | Theo dõi E2E. |
| `packages/shared/auth.ts` | Chạy | Chạy | Chạy | Chạy | Auth có thể cần integration/security. |
| `package-lock.json` | Chạy | Chạy | Chạy | Chạy | Dependency thay đổi rộng. |
| `bitbucket-pipelines.yml` | Chạy | Chạy | Chạy | Chạy | CI/security review. |
| `docs/README.md` + `services/api/refund.ts` | Chạy | Chạy | Skip* | Chạy | Tránh excludePaths bỏ qua cả PR. |
| `db/migrations/001.sql` | Chạy | **Cần mở rộng rule** | **Tùy kiến trúc** | Chạy | Migration/integration test. |
| Commit 1 sửa shared, commit 2 sửa docs | Chạy | Chạy trong PR | Chạy trong PR | Chạy trong PR | Khác với branch pipeline xét commit cuối. |

Dấu **Skip*** chỉ phù hợp nếu thực sự chứng minh Web không chịu ảnh hưởng. Nếu có shared API contract, generated client hoặc E2E phụ thuộc, cần sửa ma trận. Đây là **kỳ vọng thiết kế**, không phải bằng chứng thực tế cho đến khi chạy trên môi trường test và đối chiếu danh sách step.

## 14. Kế hoạch thực hành: rút PR pipeline từ 18 phút xuống hợp lý hơn

### 14.1. Bối cảnh

Nhóm Payments phát triển monorepo gồm `services/api`, `apps/web` và `packages/shared`. Mỗi PR hiện chạy tuần tự lint, cài package, unit test API, unit test Web, build. Nhóm muốn cải thiện tốc độ phản hồi nhưng không cho phép bỏ qua kiểm tra auth/payment/CI config.

### 14.2. Các bước triển khai

1. **Đo baseline** 10–20 PR đại diện: wall time, billed minutes, queue, setup, install, compile, tests, cache hits/misses, retry/flaky.
2. **Vẽ dependency graph** và chọn nhóm file quan trọng: API, Web, shared package, lockfile, CI config, migration, infra.
3. **Pin input**: lockfile, Node/tool version, Docker image digest đã phê duyệt, test data/locale.
4. **Thêm custom cache** `npm-downloads` keyed theo lockfile, chạy test khi cache trống và có cache.
5. **Chia API/Web tests** chạy song song; tách resource nếu DB/port dùng chung.
6. **Giữ baseline luôn chạy** và định nghĩa phạm vi kiểm tra tối thiểu.
7. **Thêm includePaths** cho API/Web; bổ sung shared deps và CI config trước khi chạy.
8. **Thêm excludePaths** chỉ cho bước build đắt tiền và docs-only theo chính sách.
9. **Giữ full verification** trên nhánh được bảo vệ hoặc trước merge khi nhóm cần.
10. **Tạo PR thử nghiệm** theo ma trận ở mục 13, xác nhận các step chạy/skip đúng.
11. **Kiểm tra artifact**: output cùng SHA được build và test, không rebuild thiếu kiểm soát.
12. **Đo lại** p50/p95, build minutes, queue time, failure rate và false skips.
13. **Review bảo mật**: runner, secret, token, fork PR, branch restrictions, merge checks.
14. **Rollout từng phần** và ghi cách rollback nếu gặp lỗi.

### 14.3. Tiêu chí chấp nhận

| Tiêu chí | Kết quả mong đợi |
| --- | --- |
| **Tốc độ** | P50/p95 giảm hoặc có nguyên nhân đo được khi không giảm. |
| **Chi phí** | Tổng minutes/size/concurrency không vượt ngân sách mà thiếu phê duyệt. |
| **Tái lập** | Build chạy được khi xóa cache; cùng SHA và input cho kết quả nhất quán. |
| **Phạm vi** | Shared/config/migration không bị skip kiểm thử cần thiết. |
| **Song song** | Test độc lập, không race DB/port/artifact. |
| **Artifact** | Output có SHA/checksum/provenance tương ứng. |
| **Quality gate** | CI status và merge checks được xác minh, không có “green do skip”. |
| **Bảo mật** | Không lộ secret/cache/artifact; runner ít quyền nhất. |
| **Khả năng quay lui** | Có PR cấu hình cũ và kế hoạch rollback. |

## 15. Sự cố thường gặp và cách khắc phục

| Triệu chứng | Nguyên nhân thường gặp | Cách xử lý |
| --- | --- | --- |
| Thêm cache nhưng pipeline không nhanh hơn. | Cache quá lớn, restore chậm, network đã đủ nhanh. | Đo restore/install, thu hẹp phạm vi cache. |
| Thay lockfile nhưng dùng dependency cũ. | Cache key tĩnh hoặc không gồm lockfile. | Dùng file-based key, chạy `npm ci` hoặc lệnh strict tương ứng. |
| Build thành công chỉ khi cache nóng. | Dự án phụ thuộc dữ liệu cache không được khai báo. | Xóa cache, sửa dependency/build input để cold build thành công. |
| Image giống tag nhưng kết quả khác. | Tag được cập nhật, toolchain trôi. | Pin digest, cập nhật có kiểm soát qua PR. |
| Parallel tests không nhanh hơn. | Queue nhiều, service contention, step trùng setup. | Đo critical path, điều chỉnh shard/concurrency. |
| Step parallel không thấy artifact của step khác. | Artifact được tạo bởi step **đồng cấp** cùng parallel group. | Tạo artifact ở step trước, hoặc nhóm pipeline theo đúng dependency. |
| Kết quả artifact bị ghi đè. | Parallel steps ghi cùng path. | Dùng path/tên file riêng, tổng hợp sau. |
| PR chỉ sửa docs nhưng build vẫn chạy. | excludePaths thiếu path hoặc có file khác ngoài docs. | Kiểm tra changed files, root README và glob. |
| API test bị skip khi sửa shared package. | includePaths chỉ xét API folder. | Thêm shared dependency/schema/config. |
| Branch pipeline skip test dù push nhiều commit. | Changeset chỉ xét commit cuối. | Dùng PR/full validation hoặc cơ chế diff range đã xác minh. |
| Pipeline xanh dù test quan trọng không chạy. | Step skipped được coi là không lỗi; merge checks chỉ xem build status. | Giữ baseline/full gate, kiểm tra danh sách step và chính sách merge. |
| `npm ci` fail khi package thay đổi. | Lockfile chưa cập nhật hoặc không nhất quán. | Sửa lockfile trong PR; không dùng install tự thay lockfile. |
| Build quá chậm khi dùng runner nội bộ. | Queue, tài nguyên, disk/network hoặc runner offline. | Đo queue/capacity, điều chỉnh runner pool đúng quyền. |
| Build pass nhưng production khác. | Rebuild artifact khi deploy, env drift, secret/config khác. | Dùng same artifact/digest, version env và deployment checks. |
| Cache/artifact chứa secret. | Upload cả thư mục chứa config hoặc output log nhạy cảm. | Thu hồi/rotate, xóa dữ liệu theo chính sách, giới hạn glob. |

## 16. Checklist triển khai Pipelines tối ưu

**Thời lượng**
- [ ] Có baseline p50/p95, queue time, step time và build minutes.
- [ ] Biết critical path thực tế, không tối ưu theo cảm giác.
- [ ] Các test song song không phụ thuộc state chung hoặc có isolation.
- [ ] Cache có lợi sau khi tính cả download/restore overhead.
- [ ] `size`/`max-time` phù hợp workload và ngân sách.

**Tái lập**
- [ ] Sử dụng đúng commit SHA và lockfile đã commit.
- [ ] Toolchain và Docker image được pin/version theo chính sách.
- [ ] Build chạy được khi cache rỗng.
- [ ] Dữ liệu test, timezone, locale và external dependency được kiểm soát.
- [ ] Artifact có manifest/provenance và không rebuild không kiểm soát.
- [ ] Không có secret trong cache, artifact hoặc log.

**Phạm vi thay đổi**
- [ ] `includePaths` gồm code, shared dependency, lockfile và CI config có liên quan.
- [ ] `excludePaths` chỉ dùng khi tất cả changed files nằm trong nhóm an toàn để bỏ qua.
- [ ] Không trộn `includePaths` và `excludePaths` trong cùng changeset.
- [ ] Đã kiểm thử docs-only, API, Web, shared, config, migration và multi-commit PR.
- [ ] Hiểu PR changesets khác branch/default changesets.
- [ ] Có baseline hoặc full validation cho trường hợp chưa phân loại.

**Chất lượng và vận hành**
- [ ] Merge checks/branch restrictions được cấu hình và kiểm chứng.
- [ ] Reviewer thấy rõ step nào bị skip.
- [ ] Pipeline từ fork không nhận production secret hoặc quyền runner quá rộng.
- [ ] Có log/artifact/report phù hợp và owner theo dõi false skip/flaky.
- [ ] Có quy trình thay đổi, đo sau rollout và rollback.

## 17. Tài liệu Atlassian tham khảo

1. [Bitbucket Cloud — Caches](https://support.atlassian.com/bitbucket-cloud/docs/cache-dependencies/): cache có sẵn, custom cache với `key.files`, giới hạn lưu cache và cold/warm builds.
2. [Bitbucket Cloud — Step options](https://support.atlassian.com/bitbucket-cloud/docs/step-options/): `condition: changesets`, `includePaths`, `excludePaths`, sự khác nhau giữa PR và branch pipeline, tài nguyên step.
3. [Bitbucket Cloud — Dynamic step conditions](https://support.atlassian.com/bitbucket-cloud/docs/dynamic-step-conditions/): glob và điều kiện theo thay đổi/biến.
4. [Bitbucket Cloud — Parallel step options](https://support.atlassian.com/bitbucket-cloud/docs/parallel-step-options/): song song, fail-fast, step index và giới hạn artifact.
5. [Bitbucket Cloud — Pipeline artifacts](https://support.atlassian.com/bitbucket-cloud/docs/use-bitbucket-artifacts-in-step/): chia sẻ output giữa steps và quản trị artifact.
6. [Bitbucket Cloud — Use Docker images as build environments](https://support.atlassian.com/bitbucket-cloud/docs/use-docker-images-as-build-environments/): pin image bằng digest.
7. [Bitbucket Cloud — Variables and secrets](https://support.atlassian.com/bitbucket-cloud/docs/variables-and-secrets/): `BITBUCKET_COMMIT`, biến parallel và credential.
8. [Bitbucket Cloud — Run Docker commands in Pipelines](https://support.atlassian.com/bitbucket-cloud/docs/run-docker-commands-in-bitbucket-pipelines/): runtime, Docker services, cache và bảo vệ secret.
9. [Bitbucket Cloud — Pipeline configuration reference](https://support.atlassian.com/bitbucket-cloud/docs/bitbucket-pipelines-configuration-reference/): cấu trúc YAML, stages, steps, clone và parallel.
10. [Bitbucket Cloud — Suggest or require checks before a merge](https://support.atlassian.com/bitbucket-cloud/docs/suggest-or-require-checks-before-a-merge/): cơ chế quality gate và mức cưỡng chế theo gói.

## 18. Ghi nhớ

Tối ưu Bitbucket Pipelines không chỉ là **giảm thời lượng**. Một pipeline hữu ích cần **đo đúng critical path**, dùng cache để tăng tốc mà vẫn **cài dependency theo lockfile và tái lập được khi không có cache**, chạy parallel đúng ranh giới artifact và data, rồi dùng `changesets` để **chỉ skip khi đã chứng minh phần thay đổi không ảnh hưởng kiểm tra đó**. Trong PR pipeline, changeset xét toàn bộ commits của PR; trong branch/default pipeline, điều kiện theo file thay đổi có thể chỉ xét commit cuối. Đặc biệt, **shared libraries, lockfile, CI config, migration và những rủi ro bảo mật phải được xem là tác động lan truyền**, không chỉ một folder đơn lẻ. Cuối cùng, luôn giữ **review, branch restrictions, build status, merge checks và quyền triển khai** làm các lớp kiểm soát độc lập: pipeline chạy nhanh hơn chỉ có giá trị khi kết quả vẫn đúng, có thể truy vết và đáng tin.
