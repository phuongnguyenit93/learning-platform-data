# Sử dụng cache phụ thuộc và phân biệt cache với artifact trong Bitbucket Pipelines Cloud

> **Chương:** Pipelines cơ bản  
> **Module:** `COLLABORATION_BITBUCKET` — học tổ chức cộng tác phát triển trên Bitbucket qua workspace, repository Git, phân quyền, branch, pull request, code review, merge checks, Bitbucket Pipelines, webhook, runner và các biện pháp bảo mật để quản lý thay đổi mã và phát hành theo nhóm.  
> **Phạm vi:** **Bitbucket Cloud**. Bài tập trung vào cơ chế **dependency cache** và **pipeline artifact**, cách dùng trong tệp `bitbucket-pipelines.yml`, giới hạn và tính an toàn. Tên workspace/repository, thời gian đo và output trong ví dụ đều giả định; chỉ thực hành ở repository sandbox.

Một nhóm có pipeline cho `payment-api`: bước đầu chạy `npm ci`, unit tests và build ra thư mục `dist/`; bước sau có nhiệm vụ kiểm tra rồi đóng gói kết quả. Dù bước đầu hiển thị thành công, bước hai báo `dist/` không tồn tại. Một lập trình viên đề xuất thêm `caches: - node` vào bước đầu để giữ `dist/`. Cách này giải quyết **sai vấn đề**.

Trong Bitbucket Pipelines, **cache** giúp giảm thời gian lấy hoặc tạo lại dependencies giữa các lần chạy. **Artifact** giúp chuyển hoặc lưu **output của một step** để các steps sau trong pipeline run sử dụng, hoặc để người có quyền tải về phục vụ điều tra. Hai cơ chế này khác mục đích, vòng đời và độ tin cậy. Việc nhầm lẫn có thể dẫn đến pipeline chậm, build không tái lập, phát hành nhầm file, thất thoát artifact hoặc lộ dữ liệu nhạy cảm.

**Nguyên tắc:** Cache để **tăng tốc**; artifact để **bàn giao output**. Cả hai không thay thế lockfile, kiểm thử, quản lý quyền, merge checks hoặc kho phát hành chính thức.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích cache, artifact, working directory, container image, package registry và build status khác nhau thế nào.
2. Nhận diện bước nào nên cache dữ liệu tải xuống, bước nào cần artifact để chia sẻ file.
3. Dùng predefined caches như `node`, `pip`, `maven`, `gradle` và xác định đường dẫn tương ứng.
4. Tạo custom cache trong `definitions.caches`, tham chiếu bằng `step.caches` và sử dụng file-based cache key.
5. Hiểu cache hit/miss, upload sau step thành công, giới hạn dưới 1 GB sau nén và thời hạn khoảng 7 ngày.
6. Tạo shared artifacts bằng cú pháp đơn giản và cú pháp `artifacts.upload`/`download`.
7. Phân biệt `shared`, `scoped`, `test-reports`, `capture-on`, selective download và hạn dùng artifact.
8. Xây YAML kết hợp npm dependency cache với artifact `dist/` truyền giữa hai steps.
9. Điều tra stale cache, cache key sai, artifact thiếu, download bị tắt và lỗi do steps chạy song song.
10. Dùng số đo cold/warm runs để tối ưu build minutes mà không bỏ kiểm thử hay làm lộ secrets.

**Yêu cầu thực hành:** Repository Bitbucket Cloud sandbox đã bật Pipelines; quyền commit cấu hình theo chính sách branch/PR. Ví dụ Node.js cần `package.json`, `package-lock.json`, scripts `test`/`build` và thư mục `dist/` được sinh ra. Nếu chưa có ứng dụng, dùng bài lab Alpine không cần dependency ở phần 10.

## 2. Trực giác: cache dùng xuyên lần chạy, artifact dùng giữa steps

### 2.1. Cache cho những lần chạy tiếp theo

```text
Pipeline run #101 — cache miss
   │
   ├── Không có ~/.npm đã lưu
   ├── npm ci tải package từ registry
   ├── npm test thành công
   └── Cache ~/.npm được lưu sau step thành công
                        │
                        ▼
Pipeline run #102 — cache hit
   │
   ├── Khôi phục ~/.npm
   ├── npm ci tái sử dụng các package download hợp lệ
   └── npm test vẫn phải chạy
```

Dữ liệu cache có thể **không tồn tại** ở lần đầu, bị xóa, hết hạn hoặc không khớp key. Một pipeline được thiết kế đúng phải **chạy đúng cả khi không có cache**. Cache chỉ tối ưu thời gian và băng thông.

### 2.2. Artifact bàn giao output bên trong một pipeline run

```text
Pipeline run #102
    │
    ├── Step A: Build
    │     ├── npm ci
    │     ├── npm run build → dist/
    │     └── Upload artifact "app-dist" từ dist/
    │
    └── Step B: Inspect
          ├── Download artifact "app-dist"
          ├── test -d dist
          └── Kiểm tra nội dung package
```

Step B chạy trong **môi trường riêng**. Nếu không có artifact, `dist/` do Step A tạo **không tự xuất hiện**. Artifact không phải cách phù hợp để thay thế cache downloads cho các lần build tương lai.

### 2.3. Bảng so sánh nhanh

| Tiêu chí | Cache | Artifact |
| --- | --- | --- |
| Câu hỏi chính | “Làm sao không tải/cài lại dữ liệu tốn thời gian?” | “Làm sao chuyển file Step A tạo sang Step B?” |
| Nội dung thường gặp | npm/pip/Maven download stores | Binary, `dist/`, JAR, log, báo cáo test |
| Vòng đời | Giữa các pipeline runs khi còn phù hợp | Output của các steps trong **một run**, lưu tạm để tải |
| Khi không có | Build chậm hơn nhưng vẫn cần đúng | Consumer thiếu file có thể thất bại |
| Tạo/khôi phục | Cache path, key và step status | Artifact upload/download và type |
| Hết hạn tham khảo | Khoảng **7 ngày** | **14 ngày** |
| Giới hạn tham khảo | **Dưới 1 GB sau nén** | **1 GB** theo tài liệu |
| Đồng bộ giữa steps | Không phải cơ chế bàn giao bảo đảm | **Shared artifact** được thiết kế để bàn giao |
| Giữ output release dài hạn | Không | Không, dùng registry/object storage |
| Rủi ro chính | Stale/poisoned dependencies | Thiếu file, hết hạn, lộ secrets |

**Nhớ nhanh:** Tăng tốc `npm ci` → **cache**. Truyền `dist/` sang bước kiểm tra/deploy → **artifact**.

## 3. Vì sao bước thứ hai không thấy file của bước đầu?

Bitbucket Pipelines thường chạy mỗi **step** trong môi trường/container độc lập. Dù hai steps dùng cùng Docker image, chúng không chia sẻ nguyên trạng filesystem tạm.

```text
Repository Git
     │
     ▼
Pipeline run on commit abc123
     │
     ├── Step 1 / Container A
     │     npm ci
     │     npm run build
     │     dist/app.js được tạo
     │
     └── Step 2 / Container B
           Working directory được chuẩn bị mới
           Không tự có dist/app.js
           Cần artifact từ Step 1
```

Tương tự, biến được `export` trong shell của step trước không tự trở thành biến môi trường của step sau. Đối với cấu hình, dùng pipeline variables; đối với file output, dùng artifact; đối với dependency caches, dùng `caches`.

### 3.1. Năm nhóm dữ liệu dễ nhầm

| Dữ liệu | Nguồn tin cậy/đường đi |
| --- | --- |
| Code source | Git commit trên Bitbucket Cloud |
| Runtime/toolchain | Container image hoặc runner |
| Dependency đã tải | Package registry và cache tải xuống |
| Kết quả build/test | Shared/scoped/test-report artifacts |
| Release package ổn định | Package registry, container registry hoặc object storage |

Một artifact **có thể được tạo từ cùng một commit** nhưng khác nội dung nếu toolchain hoặc dependencies thay đổi. Cần ghi SHA, build run, version/digest theo chính sách phát hành.

### 3.2. Không cache mọi thứ trong working tree

Cache toàn bộ workspace có thể giữ file từ commit cũ, binary sai runtime, logs chứa thông tin nhạy cảm hoặc output không thể truy vết. Chỉ cache những thư mục **có thể tái tạo** và thực sự tạo lợi ích về thời gian.

## 4. Predefined caches trong Bitbucket Cloud

Bitbucket Pipelines cung cấp tên cache có sẵn. Cấu hình ngắn:

```yaml
image: node:22

pipelines:
  default:
    - step:
        caches:
          - node
        script:
          - npm install
          - npm test
```

Các tên được Atlassian công bố:

| Cache | Đường dẫn mặc định | Hệ sinh thái |
| --- | --- | --- |
| `node` | `node_modules` | Node.js |
| `pip` | `~/.cache/pip` | Python |
| `maven` | `~/.m2/repository` | Maven |
| `gradle` | `~/.gradle/caches` | Gradle |
| `ivy2` | `~/.ivy2/cache` | Ivy |
| `sbt` | `~/.sbt` | sbt, thường kết hợp `ivy2` |
| `composer` | `~/.composer/cache` | PHP Composer |
| `dotnetcore` | `~/.nuget/packages` | .NET |
| `docker` | Docker layers theo runtime được hỗ trợ | Docker image build |

**Chú ý:** `gradlewrapper` thường là **custom cache** do dự án tự định nghĩa, không thuộc predefined caches cần có sẵn. Các đường dẫn thực tế còn phụ thuộc cách tool được cấu hình và user/home trong container.

### 4.1. `npm ci` và predefined `node`

Predefined cache `node` giữ `node_modules`. Nhưng `npm ci` sẽ **xóa `node_modules` hiện tại** trước khi cài dependency theo lockfile. Vì vậy cache `node_modules` thường không mang lại nhiều lợi ích trong workflow dùng `npm ci`.

Giải pháp hay dùng hơn: cache npm **download store** ở `~/.npm`, vẫn chạy `npm ci` và unit tests. Đó là ví dụ custom cache được trình bày dưới đây.

### 4.2. Ngoại lệ Docker Runtime v3

Atlassian ghi rõ predefined Docker cache đã bị **deprecated/không được hỗ trợ trong Pipelines Runtime v3**. Đừng thêm `caches: - docker` rồi tin rằng Docker layers tự được reuse trên Runtime v3. Khi tối ưu Docker builds, tham khảo Docker **Buildx cache backends** và xác minh môi trường runner/registry tương ứng.

## 5. Custom cache: dùng đúng thư mục package manager

Tệp cấu hình **`bitbucket-pipelines.yml` phải nằm ở root repository**. Custom cache được đặt tên tại `definitions.caches`, sau đó **từng step** muốn dùng phải tham chiếu.

```yaml
image: node:22

definitions:
  caches:
    npm-downloads: ~/.npm

pipelines:
  default:
    - step:
        name: Install and test
        caches:
          - npm-downloads
        script:
          - npm ci --cache ~/.npm --prefer-offline
          - npm test
```

Trong YAML trên:

- `definitions.caches.npm-downloads` khai báo nơi giữ dữ liệu.
- `caches: - npm-downloads` chọn cache cho **step hiện tại**.
- `npm ci` cài dependencies thật, dựa trên `package-lock.json`.
- `npm test` thực thi kiểm thử. Cache **không làm test tự pass**.
- Nếu chưa có cache, npm tải packages từ registry hợp lệ.

### 5.1. Xác minh path trên container

Nếu package manager đã được cấu hình dùng đường dẫn khác, cache `~/.npm` có thể trống. Trong sandbox:

```bash
npm config get cache
echo "$HOME"
ls -ld ~/.npm || true
```

Không in toàn bộ environment variables vì có thể lộ credentials. Nếu npm dùng một thư mục khác, cập nhật cache path hoặc lệnh install để chúng trùng nhau.

### 5.2. Các điểm đặt YAML khác nhau

| Cấu hình | Có tác dụng gì? |
| --- | --- |
| `definitions.caches` | Đặt tên/path/key cho cache |
| `step.caches` | Yêu cầu step dùng cache đã khai báo |
| `step.script` | Chạy install/test/build thật |
| `step.artifacts` | Xuất/nhận file output, không phải dependency cache |

Đừng nhầm việc **định nghĩa cache** với việc cache thực sự **được sử dụng**. Nếu không tham chiếu trong step hoặc lệnh không ghi đúng path, lợi ích có thể bằng không.

## 6. File-based cache keys: làm mới khi dependencies đổi

Static cache chỉ khai báo thư mục. Khi dependencies thay đổi, Bitbucket có thể vẫn tìm thấy cache cũ nhưng nội dung không phù hợp. Với file-based cache key, Bitbucket tính phiên bản cache theo **hash của file được liệt kê**.

### 6.1. Ví dụ npm tối ưu có kiểm soát

```yaml
image: node:22

definitions:
  caches:
    npm-downloads:
      key:
        files:
          - package-lock.json
      path: ~/.npm

pipelines:
  default:
    - step:
        name: Test with dependency cache
        caches:
          - npm-downloads
        script:
          - npm ci --cache ~/.npm --prefer-offline
          - npm test
```

**Chu kỳ:**

1. Pipelines đọc `package-lock.json` ở phiên bản branch/commit đang chạy.
2. Tính hash của key files.
3. Nếu cache version có sẵn, restore `~/.npm`.
4. `npm ci` cài dependencies và kiểm tra tính nhất quán với lockfile.
5. Step thành công mới có điều kiện lưu cache.
6. Khi `package-lock.json` thay đổi, hash khác nên có cache version mới.
7. Không có cache vẫn phải chạy đúng.

### 6.2. Nên dùng những file key nào?

| Hệ sinh thái | File key thường hợp lý |
| --- | --- |
| npm | `package-lock.json` |
| Yarn | `yarn.lock` |
| pnpm | `pnpm-lock.yaml` |
| Python | `requirements.txt` hoặc lockfile tương ứng |
| Poetry | `poetry.lock`, `pyproject.toml` |
| Maven | `pom.xml` và file POM ở modules có thật |
| Gradle | `build.gradle`/`build.gradle.kts`, dependency locks/version catalogs có thật |
| Bundler | `Gemfile.lock` |

Nếu file không tồn tại trên branch chạy, có thể gặp lỗi **`Cache key files could not be found`**. Không thêm `gradle.lockfile` vào key chỉ vì tutorial đề cập, khi dự án chưa dùng dependency locking.

### 6.3. File-based key không bảo vệ toàn bộ supply chain

Hash lockfile giúp thay đổi cache khi file đổi; nó **không tự xác minh package đáng tin cậy** hoặc ngăn mã độc trong dependency. Vẫn cần registry tin cậy, package integrity, review dependency, lockfile và runner/secret restrictions.

Nếu đổi image Node major version, file-based key chỉ có `package-lock.json` có thể vẫn trỏ cùng version cache. Cân nhắc **tách cache theo toolchain** khi cache chứa native binaries hoặc nội dung phụ thuộc nền tảng.

## 7. Cache hit, miss và upload sau step

### 7.1. Vòng đời điển hình

```text
Step bắt đầu
  │
  ├── Compute key hoặc dùng tên static
  ├── Tìm cache
  │     ├── Hit → Restore thư mục
  │     └── Miss → Chạy không cache
  │
  ├── Cài dependency, chạy test/build
  │
  ├── Step thành công?
  │     ├── Có → xem xét lưu cache
  │     └── Không → không tạo cache mới
  │
  └── Step kết thúc
```

Cache **không được lưu chỉ vì nó có trong YAML**. Atlassian mô tả cache được tạo sau một **successful step**; nếu tất cả step đều fail, bạn có thể liên tục thấy cache miss dù đường dẫn đúng.

### 7.2. Những giới hạn cần nhớ

Theo tài liệu Cloud và KB troubleshooting:

- Cache được giữ khoảng **7 ngày (một tuần)** rồi hết hạn.
- Cache phải **dưới 1 GB sau nén** mới có thể được lưu.
- Thư mục cache rỗng hoặc không tồn tại sẽ không tạo cache hữu ích.
- Step fail không tạo cache mới.
- Với static/predefined cache, đổi dependency không tự động tạo cache version theo lockfile.
- File-based key cho phép phiên bản cache mới khi file được theo dõi thay đổi.
- Docker predefined cache không được hỗ trợ trên Runtime v3 theo hướng dẫn hiện hành.

Đây là các giới hạn sản phẩm có thể thay đổi theo thời gian; khi tối ưu một hệ thống đang chạy, đối chiếu lại trang Atlassian và logs thực tế.

### 7.3. Xóa và tạo lại cache stale

Trên repository Bitbucket Cloud:

1. Mở **Pipelines**.
2. Chọn khu vực **Caches** gần các tùy chọn quản lý Pipelines/Usage.
3. Xác định cache theo tên và thời gian.
4. Nếu cần, xóa **đúng cache** bị stale hoặc lỗi theo quyền được cấp.
5. Chạy lại step có khả năng tạo cache thành công.
6. Xem **Build teardown** để xác nhận cache đã được lưu.

Xóa cache không được làm sai kết quả build; nó chỉ có thể làm bước install chậm hơn. Không xóa toàn bộ caches của production khi chưa đánh giá tác động và chủ sở hữu.

## 8. Artifacts: dữ liệu đầu ra của một step

Bitbucket Cloud lưu artifacts do step tạo ra để các steps tiếp theo sử dụng hoặc để người có quyền xem/tải.

Ba loại quan trọng:

1. **Shared artifacts:** chia sẻ giữa các steps theo workflow.
2. **Scoped artifacts:** gắn với step tạo ra; **không** chuyển cho steps khác.
3. **Test-reports artifacts:** dành cho XML test reports được ingested, phạm vi **step**.

Tài liệu chính thức còn mô tả:

- Artifacts có **giới hạn 1 GB**.
- Artifacts được giữ **14 ngày** sau khi được tạo.
- Mặc định step sau tải các **available shared artifacts** của bước trước.
- Có thể `download: false` hoặc chỉ tải tên artifact cần thiết.
- `capture-on: success`, `failed`, `always`; mặc định là `always` đối với cấu hình upload có type/name.
- Artifacts trong **cùng nhóm parallel** không được bảo đảm sẽ có sẵn cho nhau.
- Những self-hosted runner **phiên bản cũ** có thể chưa hỗ trợ `type: test-reports`.

### 8.1. Cú pháp artifact đơn giản

```yaml
image: node:22

pipelines:
  default:
    - step:
        name: Build
        script:
          - npm ci
          - npm run build
          - test -d dist
        artifacts:
          - dist/**

    - step:
        name: Inspect build
        script:
          - test -d dist
          - find dist -type f
```

`dist/**` được khai báo như shared artifact theo cách đơn giản. Nếu project thực tế tạo `build/`, `target/` hoặc `out/`, sửa đúng path. `artifacts` **không tự tạo file** nếu step build chưa sinh ra nó.

### 8.2. Cú pháp có tên và upload/download

```yaml
image: node:22

pipelines:
  default:
    - step:
        name: Produce package
        script:
          - npm ci
          - npm run build
          - test -d dist
        artifacts:
          upload:
            - name: app-dist
              type: shared
              paths:
                - dist/**
              capture-on: success

    - step:
        name: Consume package
        artifacts:
          download:
            - app-dist
        script:
          - test -d dist
          - find dist -maxdepth 2 -type f
```

- `name` đặt tên artifact.
- `type: shared` cho phép bước sau tải.
- `paths` chọn file do producer tạo.
- `capture-on: success` chỉ upload khi step thành công.
- Consumer dùng `download: - app-dist` để lấy đúng artifact.

Khai báo `caches` sẽ **không** truyền `dist/` nếu producer không upload artifact.

## 9. Shared, scoped và test-reports: chọn đúng theo dữ liệu

### 9.1. Shared cho output được dùng tiếp

```yaml
artifacts:
  upload:
    - name: packaged-app
      type: shared
      paths:
        - dist/**
      capture-on: success
```

Phù hợp với output compile, JAR, wheel hoặc một file cấu hình đã sinh từ build mà step khác cần. Nếu output fail hoặc chưa được test, không nên chuyển cho deployment chỉ để pipeline chạy tiếp.

### 9.2. Scoped cho log và bằng chứng debug

```yaml
artifacts:
  upload:
    - name: integration-debug
      type: scoped
      paths:
        - logs/**
      capture-on: failed
```

Nếu step fail và đã tạo files trong `logs/`, Bitbucket có thể giữ chúng để người có quyền kiểm tra. Scoped **không** chuyển file sang downstream step; đây là khác biệt căn bản với shared.

### 9.3. Test-reports cho XML được ingest

```yaml
artifacts:
  upload:
    - name: junit-results
      type: test-reports
      paths:
        - test-results/*.xml
      capture-on: always
```

Loại này dành cho các **XML test reports** tương ứng, không phải cách bàn giao JAR/`dist` cho deploy. Với runner cũ, cần kiểm tra version vì `type: test-reports` có hạn chế hỗ trợ.

### 9.4. Bảng lựa chọn

| Tệp | Nên chọn | Vì sao |
| --- | --- | --- |
| `dist/**` từ Build sang Verify | `shared` | Consumer cần file |
| `target/*.jar` sang Publish | `shared` | Bàn giao package trong cùng run |
| `logs/**` khi tests fail | `scoped`, `capture-on: failed` | Chỉ để điều tra |
| Browser screenshots khi UI test fail | `scoped`, `capture-on: failed` | Không cần download cho deploy |
| JUnit XML | `test-reports` | Ingest test reports theo hỗ trợ sản phẩm |
| npm download store | **Cache**, không phải artifact | Dùng xuyên các builds |
| Release image giữ 6 tháng | Registry, không phải artifact tạm | Retention và provenance dài hạn |
| `.env` chứa credential | **Không** dùng cache/artifact | Bảo mật |

### 9.5. Khi `capture-on: always` không có file

`always` chỉ bảo đảm Bitbucket **cố gắng thu thập các file khớp** khi step kết thúc; nó không tạo ra `logs/**` hoặc `test-results/*.xml` nếu script dừng trước khi sinh output. Nếu cần log phục vụ triage, thiết kế script/test runner phát log sớm và không ghi secret vào file.

## 10. Bài lab Alpine: chứng minh artifact giúp bước sau thấy file

Bài lab này không dùng Node/Python và không cần secret.

### 10.1. Cấu hình sai: không có artifact

```yaml
image: alpine:3.20

pipelines:
  default:
    - step:
        name: Produce a file
        script:
          - mkdir -p output
          - echo "created by step one" > output/result.txt

    - step:
        name: Read the file
        script:
          - cat output/result.txt
```

**Dự kiến:** step 2 không thấy `output/result.txt`. Đó là do step isolation, không phải vì không có `caches`.

### 10.2. Cấu hình đúng

```yaml
image: alpine:3.20

pipelines:
  default:
    - step:
        name: Produce shared artifact
        script:
          - mkdir -p output
          - echo "created by step one" > output/result.txt
        artifacts:
          upload:
            - name: training-output
              type: shared
              paths:
                - output/**

    - step:
        name: Consume shared artifact
        artifacts:
          download:
            - training-output
        script:
          - cat output/result.txt
          - test "$(cat output/result.txt)" = "created by step one"
```

**Dự kiến:** step 2 tìm thấy file, in nội dung và trả trạng thái thành công.

### 10.3. Thử `download: false`

Đổi phần consumer thành:

```yaml
artifacts:
  download: false
```

Step 2 không tải artifacts, nên file có thể lại thiếu. Khôi phục `download: - training-output` sau khi quan sát. Bài lab chứng minh artifact **chuyển output**; thêm `caches: - node` không liên quan.

## 11. Node.js: kết hợp npm cache và build artifact đúng cách

Giả sử repository có `package-lock.json`, script `test`/`build`, và `npm run build` tạo `dist/`.

```yaml
image: node:22

definitions:
  caches:
    npm-downloads:
      key:
        files:
          - package-lock.json
      path: ~/.npm

pipelines:
  branches:
    main:
      - step:
          name: Install, test and build
          caches:
            - npm-downloads
          script:
            - npm ci --cache ~/.npm --prefer-offline
            - npm test
            - npm run build
            - test -d dist
          artifacts:
            upload:
              - name: application-dist
                type: shared
                paths:
                  - dist/**
              capture-on: success

      - step:
          name: Verify package from previous step
          artifacts:
            download:
              - application-dist
          script:
            - test -d dist
            - find dist -type f
            - echo "Output ready for controlled publishing"
```

### 11.1. Đâu là cache?

```yaml
definitions:
  caches:
    npm-downloads:
      key:
        files:
          - package-lock.json
      path: ~/.npm
```

Cùng với `caches: - npm-downloads` trong step đầu. Cache tăng tốc các lần `npm ci` khi khóa còn phù hợp. **Vẫn phải chạy test và build mỗi lần theo workflow.**

### 11.2. Đâu là artifact?

```yaml
artifacts:
  upload:
    - name: application-dist
      type: shared
      paths:
        - dist/**
```

và:

```yaml
artifacts:
  download:
    - application-dist
```

`dist/` thuộc **lần build hiện tại**. Nếu cache miss hoặc key thay đổi, pipeline vẫn tạo artifact mới sau khi test/build thành công.

### 11.3. Ba lần chạy nên thử

| Lần | Điều kiện | Điều cần quan sát |
| --- | --- | --- |
| A | Cache chưa có | Dependencies tải từ registry, build pass, cache upload và artifact được tạo |
| B | Lockfile không đổi | Cache có thể hit, install nhanh hơn; artifact mới vẫn được tạo |
| C | Lockfile đổi hợp lệ | Cache key đổi, chạy cài đúng dependency mới, tạo artifact cho run mới |

**Không dựa vào cache có sẵn như dấu hiệu code tốt.** Luôn xem logs và build status gắn với commit HEAD mới nhất của PR.

## 12. Ví dụ Python, Maven và Gradle

### 12.1. Python pip download cache

Ví dụ repository có `requirements.txt`, trong đó đã khai báo dependencies cần để chạy pytest.

```yaml
image: python:3.12

definitions:
  caches:
    pip-downloads:
      key:
        files:
          - requirements.txt
      path: ~/.cache/pip

pipelines:
  default:
    - step:
        name: Install and test Python
        caches:
          - pip-downloads
        script:
          - python -m pip install -r requirements.txt
          - python -m pytest
```

Không xem cache pip là giải pháp thay thế pin version hoặc lockfile. Tránh cache virtual environment có binary/path phụ thuộc OS nếu không có cơ sở tương thích.

### 12.2. Maven predefined cache và JAR artifact

```yaml
image: maven:3.9-eclipse-temurin-21

pipelines:
  default:
    - step:
        name: Maven verify and package
        caches:
          - maven
        script:
          - mvn -B -ntp verify
        artifacts:
          - target/*.jar
```

Ví dụ giả định Maven module tạo `target/*.jar`; với multi-module, thay pattern bằng đường dẫn thật. `maven` cache thư mục dependencies `~/.m2/repository`, còn JAR tạo trong step là artifact.

### 12.3. Gradle với custom cache

Giả sử dự án có `gradlew`, `build.gradle`, `settings.gradle` và `gradle/wrapper/gradle-wrapper.properties`:

```yaml
image: eclipse-temurin:21

definitions:
  caches:
    gradle-wrapper:
      key:
        files:
          - gradle/wrapper/gradle-wrapper.properties
      path: ~/.gradle/wrapper
    gradle-downloads:
      key:
        files:
          - build.gradle
          - settings.gradle
      path: ~/.gradle/caches

pipelines:
  default:
    - step:
        name: Gradle tests
        caches:
          - gradle-wrapper
          - gradle-downloads
        script:
          - chmod +x ./gradlew
          - ./gradlew --no-daemon test
```

Nếu repo dùng `.gradle.kts` hoặc version catalog, phải thay key files cho đúng. `~/.gradle/caches` có thể rất lớn; cần theo dõi kích thước nén và tốc độ upload/download.

## 13. Tối ưu việc tải artifact

### 13.1. Mặc định tải các shared artifacts sẵn có

Theo hướng dẫn Atlassian, một step mặc định tải các artifacts có thể sử dụng từ các step trước. Nếu pipeline có reports, dist và logs lớn, việc tải tất cả có thể tốn thời gian không cần thiết.

### 13.2. Tắt download khi bước không cần file

```yaml
- step:
    name: Notify build completion
    artifacts:
      download: false
    script:
      - echo "This step does not require build output"
```

Ví dụ chỉ minh họa download behavior; không thực sự gửi thông báo ra ngoài.

### 13.3. Chỉ tải artifact được đặt tên

```yaml
- step:
    name: Inspect distribution
    artifacts:
      download:
        - application-dist
    script:
      - test -d dist
```

Đây là cách giảm bớt dữ liệu truyền vào consumer và giúp người đọc YAML hiểu step phụ thuộc artifact nào.

### 13.4. Parallel steps không chờ nhau

```text
Parallel group:
  Step A: Unit tests
  Step B: Build package
  Step C: Lint

After group:
  Step D: Consume shared artifacts
```

Không giả định Step C có thể tải artifact do Step B vừa tạo trong **cùng parallel group**; các steps chạy đồng thời và artifact có thể chưa được upload. Nếu cần dependency tuần tự, đưa consumer **sau** producer/parallel group.

### 13.5. Quyền file sau khi download

Atlassian lưu ý artifact files được tải xuống có thể có quyền mặc định `644`. Nếu output là script cần thực thi, consumer có thể cần:

```bash
chmod +x dist/deploy-check.sh
```

Chỉ làm với script đáng tin và đã được xác minh, không tự chạy binary nhận từ nguồn không rõ.

## 14. Giới hạn artifacts và phát hành dài hạn

### 14.1. Giữ 14 ngày, không phải kho lưu trữ vĩnh viễn

Artifacts được giữ **14 ngày** từ lúc được tạo. Sau khi hết hạn, manual step phụ thuộc artifacts cũ có thể không còn chạy được. Không xem artifact là nơi lưu release trong nhiều tháng.

Atlassian cũng giới hạn artifacts ở **1 GB**. Nếu output rất lớn, chuyển package sang artifact repository hoặc object storage sau khi kiểm tra thay vì cố lưu toàn bộ vào Pipelines.

### 14.2. Phân biệt artifact và package registry

| Nhu cầu | Lựa chọn |
| --- | --- |
| Step kế tiếp sử dụng `dist` để kiểm tra | Shared artifact |
| Xem screenshot lỗi UI test | Scoped artifact |
| Tải test XML cho UI | Test-reports artifact |
| Giữ package 6 tháng và rollback | Package registry/object storage với retention |
| Deploy đúng version không rebuild | Artifact được publish và định danh bằng version/digest |
| Chứng minh package thuộc commit nào | Ghi commit SHA, pipeline run ID, checksum/provenance |

Nếu cần lưu trên 14 ngày hoặc quá giới hạn artifact, Atlassian khuyến nghị dùng kho bên ngoài như S3 hoặc hệ thống quản lý artifacts. Không tự gửi secrets vào kho bên ngoài khi chưa có quyền và encryption/retention policy.

### 14.3. Checksum là một lớp kiểm tra

Trong step build, nếu app thực sự sinh `dist/app.js`:

```bash
test -f dist/app.js
sha256sum dist/app.js > dist/app.js.sha256
```

Trong consumer sau khi download:

```bash
sha256sum -c dist/app.js.sha256
```

Checksum giúp phát hiện sai khác file khi **tin được file checksum và quá trình tạo ra nó**. Nó không tự chứng minh build an toàn, đã được ký hoặc đã được duyệt triển khai.

## 15. Bảo mật: không cache hoặc publish dữ liệu nhạy cảm

### 15.1. Không được đưa gì vào cache/artifact?

- `.env` chứa API token hoặc credentials.
- SSH private keys, cloud service-account credentials.
- File cấu hình Docker registry chứa password.
- Log chứa dữ liệu khách hàng hoặc secret từ bước CI.
- Toàn bộ HOME của runner có thể chứa auth files.
- Source/build output chưa được kiểm tra provenance nhưng dùng làm production release.

Một artifact có thể tải được từ UI bởi người có quyền repo; một cache có thể được restore trong luồng build phù hợp. Vì vậy **cả hai đều không phải secret store**.

### 15.2. Cache poisoning và PR chưa tin cậy

Nếu pipeline từ contributor chưa tin cậy có thể tạo hoặc sửa dữ liệu cache được tái sử dụng bởi workflow nhạy cảm, cache có thể thành đường đưa mã độc/dependency thay đổi vào build sau.

Các biện pháp:

1. Dùng lockfile/integrity checks của package manager.
2. Giới hạn quyền/tokens trên các steps chạy mã PR chưa được review.
3. Phân tách runner hoặc workflow theo mức tin cậy khi cần.
4. Không dùng cache làm nguồn duy nhất của build output.
5. Kiểm tra thay đổi `bitbucket-pipelines.yml` qua PR và branch permissions.
6. Không đưa production deployment secret vào các step kiểm thử không đáng tin.
7. Giữ status của CI và merge checks độc lập với việc cache hit.

**Cache hit không có nghĩa nội dung cache an toàn.** Build `PASSED` cũng chỉ chứng minh các kiểm tra **đã được chạy theo cấu hình** đạt; reviewer vẫn phải xem diff, nguồn dependency và security findings phù hợp.

### 15.3. Artifact thuộc đúng commit

Khi PR nhận commit mới, artifact run cũ không tự đại diện cho commit mới. Trước khi bàn giao cho release:

- Xác minh SHA và pipeline run.
- Xác minh step tạo artifact thực sự đã test/build thành công.
- Kiểm tra size, checksum và nguồn package.
- Xuất bản artifact đã duyệt vào registry với version/digest.
- Không deploy output `dist` không rõ từ build nào.

## 16. Đo hiệu quả cold run và warm run

Không phải cache nào cũng rút ngắn thời gian: nén/upload/download có overhead.

### 16.1. Phép đo đề xuất

1. Chạy một pipeline với cache trống; ghi thời gian cài dependency và tổng step.
2. Xem step thành công và cache có được upload ở Build teardown không.
3. Chạy lại cùng lockfile/image/branch, xem hit và thời gian restore.
4. So sánh thời gian `npm ci`, thời gian cache download/upload và tổng hosted build minutes.
5. Thay đổi lockfile trong branch sandbox, xác nhận key đổi và cache miss.
6. Chạy không cache để bảo đảm build vẫn pass.
7. Chỉ giữ cache nếu lợi ích vượt overhead/độ phức tạp.

### 16.2. Bảng số liệu minh họa, không phải kết quả đo thật

| Chỉ số | Cold run | Warm run |
| --- | ---: | ---: |
| Restore cache | 0 s | 8 s |
| Install dependencies | 100 s | 36 s |
| Unit tests | 45 s | 45 s |
| Cache upload | 12 s | 0–12 s |
| Tổng gần đúng | 157 s | 89–101 s |

Số đo thực tế phụ thuộc kích thước cache, tốc độ network, package registry, compression và runner. Không tự suy luận cache tiết kiệm build minutes nếu dữ liệu benchmark không xác nhận.

### 16.3. Tối ưu artifact transfer

- Chọn glob file cần thiết thay vì upload toàn workspace.
- Dùng `scoped` cho logs, `shared` cho output cần chuyển.
- Dùng `artifacts.download: false` ở step không dùng artifact.
- Dùng named artifacts để chọn download có chủ đích.
- Không upload `node_modules` như artifact chỉ để tránh cài dependencies mà không đánh giá kỹ tính tái lập.
- Với release dài hạn, xuất bản package vào registry có retention phù hợp.

**Không** tối ưu bằng cách bỏ unit tests, dùng `|| true` để che lỗi hoặc bỏ security checks bắt buộc.

## 17. Chẩn đoán cache miss và stale cache

| Triệu chứng | Nguyên nhân có thể | Kiểm tra | Hành động |
| --- | --- | --- | --- |
| Cache không có ở run đầu | Chưa từng có successful step | Build teardown | Chạy thành công để tạo cache |
| Có khai báo nhưng cache chưa upload | Step fail | Status của step và teardown | Sửa lỗi step trước |
| Cache upload bị bỏ qua | Dung lượng nén ≥1 GB | Teardown warning | Thu hẹp/chia cache path |
| Thư mục cache trống | Sai path, sai HOME/package manager config | `npm config get cache`, directory listing | Sửa path đúng |
| Cache hết hạn | Cache hơn khoảng một tuần | Caches view, ngày tạo | Chạy lại để tạo cache |
| Dependency đổi nhưng vẫn dùng nội dung cũ | Static/predefined cache | Key và lockfile | Dùng file-based key |
| `Cache key files could not be found` | Key file không có trên branch | Branch tree và YAML `key.files` | Sửa tên/path file |
| `npm ci` vẫn chậm với `node` cache | `npm ci` xóa `node_modules` | Script và loại cache | Cache `~/.npm` |
| Docker cache không hoạt động | Runtime v3 không hỗ trợ cache Docker predefined | Runtime config/teardown | Dùng Buildx cache |
| Cache hit nhưng build sai | Dữ liệu không phù hợp/toolchain đổi | Logs, lockfile, image | Rebuild sạch, cập nhật key |
| Thời gian build tăng sau thêm cache | Cache transfer/compression overhead | Cold/warm timing | Giảm hoặc bỏ cache |
| Runner khác không restore như kỳ vọng | Runtime/runner/scope không tương thích | Runner type và logs | Kiểm tra khả năng hỗ trợ |

### 17.1. Trình tự xử lý

1. Xem đúng **run, step và source SHA**.
2. Kiểm tra step có tham chiếu đúng cache name không.
3. Kiểm tra package manager ghi đúng directory không.
4. Kiểm tra `key.files` có tồn tại trên branch đó không.
5. Xem thông báo restore đầu step.
6. Xem step có thành công không.
7. Đọc **Build teardown** để biết cache upload/skip.
8. Kiểm tra size, expiration và runtime type.
9. Chạy thử khi cache trống để tách lỗi code với lỗi cache.
10. Chỉ xóa cache cần thiết, không tự xóa mọi cache production.

## 18. Chẩn đoán artifact không tới step tiếp theo

| Triệu chứng | Nguyên nhân có thể | Hướng sửa |
| --- | --- | --- |
| Step sau báo `dist` not found | Producer chưa upload artifact | Khai báo `artifacts` cho output |
| `artifacts` có nhưng không thấy file | Glob sai hoặc build không sinh file | Kiểm tra `ls`, `find`, output path |
| Artifact không được download | Consumer đặt `download: false` | Chọn đúng tên hoặc bật download |
| Step sau không dùng được artifact | Artifact `type: scoped` | Đổi thành `shared` nếu cần bàn giao |
| JUnit XML không có ở step tiếp | `type: test-reports` có phạm vi step | Tạo shared artifact riêng nếu cần |
| Build fail, không có package | `capture-on: success` | Sửa build; không publish output lỗi |
| Debug log không lưu khi fail | File log chưa được tạo, glob sai | Tạo log phù hợp và dùng `capture-on: failed` |
| Consumer chạy song song với producer | Artifact chưa kịp upload | Chuyển consumer sau producer |
| Manual step lâu ngày không chạy | Artifact hết hạn **14 ngày** | Publish dài hạn ở registry hoặc chạy lại |
| File script mất executable bit | Download permission có thể là `644` | `chmod +x` nếu cần |
| Artifact quá lớn | Chạm giới hạn **1 GB** | Thu hẹp hoặc dùng remote artifact store |
| Output đến từ run cũ | Dùng nhầm pipeline run/version | Đối chiếu SHA và run ID |

### 18.1. Quy trình kiểm tra artifact

1. Kiểm tra producer có tạo file thật trước khi kết thúc không.
2. Kiểm tra artifact `paths` khớp file thật.
3. Kiểm tra artifact là `shared` khi consumer cần nó.
4. Kiểm tra `capture-on` phù hợp trạng thái producer.
5. Xem **Pipelines → run → Artifacts**.
6. Kiểm tra consumer chạy sau producer, không phải song song.
7. Kiểm tra `download` có tải đúng artifact không.
8. Kiểm tra artifact đã quá **14 ngày** chưa.
9. Xác nhận quyền file khi chạy script được tải về.
10. Không sửa bằng cách cache `dist/` vì sẽ che nguyên nhân.

## 19. Tình huống xuyên suốt: Payment API

### 19.1. Yêu cầu

Nhóm `commerce-team/payment-api` dùng Node.js. Trên nhánh `main`, cần:

- Cài dependencies đúng `package-lock.json`.
- Chạy unit tests.
- Build `dist/`.
- Chuyển file `dist/` sang bước kiểm tra package.
- Tối ưu tốc độ npm install giữa các runs.
- Không đưa secret hay file từ commit cũ vào output release.

### 19.2. Thiết kế sai

```yaml
image: node:22

pipelines:
  default:
    - step:
        caches:
          - node
        script:
          - npm ci
          - npm test
          - npm run build

    - step:
        script:
          - test -d dist
```

**Vấn đề A:** `node` cache lưu `node_modules`, trong khi `npm ci` xóa thư mục này; tối ưu có thể kém.

**Vấn đề B:** Step đầu không upload `dist`, vì vậy step hai không nhận output.

### 19.3. Thiết kế đúng

```yaml
image: node:22

definitions:
  caches:
    npm-cache:
      key:
        files:
          - package-lock.json
      path: ~/.npm

pipelines:
  default:
    - step:
        name: Verify and build
        caches:
          - npm-cache
        script:
          - npm ci --cache ~/.npm --prefer-offline
          - npm test
          - npm run build
          - test -d dist
        artifacts:
          upload:
            - name: payment-dist
              type: shared
              paths:
                - dist/**
              capture-on: success

    - step:
        name: Inspect build output
        artifacts:
          download:
            - payment-dist
        script:
          - test -d dist
          - find dist -type f
```

### 19.4. Bằng chứng trước khi xem là hoàn thành

| Kiểm tra | Kết quả cần có |
| --- | --- |
| Run đầu cache miss | Build vẫn pass |
| Sau step thành công | Cache được upload khi đủ điều kiện |
| Run sau lockfile không đổi | Có cơ hội cache hit và tiết kiệm thời gian |
| Lockfile đổi | File-based cache key đổi |
| Step build | `dist/` thật sự được tạo |
| Artifact | `payment-dist` xuất hiện đúng run |
| Consumer | `dist/` được download và kiểm tra thành công |
| Secrets | Không có token/private key trong cache/artifacts |
| CI status | Gắn với commit hiện tại, không phải SHA cũ |
| Release | Chưa tự deploy chỉ vì có artifact |

## 20. Bài tập thực hành

### Bài A — Tạo output và truyền giữa hai steps

1. Tạo `bitbucket-pipelines.yml` theo ví dụ Alpine ở phần 10.
2. Chạy bản **không khai báo artifact** và ghi kết quả step hai.
3. Thêm named shared artifact `training-output`.
4. Chạy lại; xác nhận step hai thấy `output/result.txt`.
5. Bật `download: false` và giải thích hiện tượng.
6. Khôi phục cấu hình có `download: - training-output`.
7. Giải thích vì sao không cần cache nào cho bài này.

### Bài B — Cache npm theo lockfile

1. Chạy `npm ci` không cache trên Node sandbox và ghi thời gian.
2. Khai báo custom cache `~/.npm` với `package-lock.json` làm file key.
3. Cho step chạy thành công rồi đọc Build teardown.
4. Chạy lại với lockfile không đổi và đo warm time.
5. Thay đổi dependency hợp lệ, cập nhật lockfile và quan sát cache key mới.
6. Xóa cache sandbox, chạy lại và chứng minh test vẫn pass.
7. Không lưu token registry trong cache hoặc log.

### Bài C — Sửa cấu hình thiếu output

Với YAML:

```yaml
pipelines:
  default:
    - step:
        script:
          - mkdir -p generated
          - echo "report" > generated/report.txt
    - step:
        script:
          - cat generated/report.txt
```

Yêu cầu: thêm phần **cần thiết tối thiểu** để step hai thấy `generated/report.txt`. Trình bày hai cách: `artifacts: - generated/**` và cấu hình named `shared`. Giải thích vì sao thêm cache `pip`/`node` không liên quan.

### Bài D — Phân biệt lỗi cache và artifact

| Tình huống | Xử lý |
| --- | --- |
| `Cache key files could not be found` | Kiểm tra file key có tồn tại ở branch |
| Cache bị xóa sau một tuần | Tái tạo qua step thành công, build không được phụ thuộc cache |
| Cache sau nén lớn hơn 1 GB | Thu hẹp/chia cache |
| Artifact không hiện trong consumer | Kiểm tra upload/type/download |
| File log chỉ cần lưu khi fail | Scoped artifact, `capture-on: failed` |
| Manual step không chạy sau hơn 14 ngày | Dùng artifact registry/đường phát hành dài hạn |
| `npm ci` chậm dù dùng `node` cache | Xem xét `~/.npm` với file-based key |

### Bài E — Thiết kế cho Gradle/Maven

Chọn một project Java sandbox:

- Dùng cache cho downloaded dependencies (`maven` hoặc custom `~/.gradle/caches`).
- Chạy `verify`/`test` trong step đầu.
- Xuất JAR thực sự sinh ra bằng shared artifact.
- Tiêu thụ và xác minh file ở step hai.
- Không giả định directory `target/` và `build/libs/` giống nhau giữa mọi project.

## 21. Câu hỏi tự đánh giá

1. Cache và artifact khác nhau về mục đích nào?
2. Vì sao `dist` ở step đầu không tự xuất hiện trong step hai?
3. `caches: - node` mặc định cache thư mục nào?
4. Với `npm ci`, tại sao cache `node_modules` có thể ít lợi ích?
5. `definitions.caches` và `step.caches` có nhiệm vụ khác nhau không?
6. File-based cache key tính phiên bản cache như thế nào?
7. Vì sao nên dùng `package-lock.json` với npm?
8. Nếu key file không tồn tại trên branch, có thể gặp lỗi gì?
9. Cache được tạo sau step fail hay chỉ khi step thành công?
10. Cache có thể hết hạn sau bao nhiêu ngày?
11. Cache giới hạn bao nhiêu sau nén?
12. Vì sao Docker predefined cache không phù hợp với Runtime v3?
13. Khi cache miss, pipeline đúng nên hoạt động thế nào?
14. Shared artifact khác scoped artifact ở đâu?
15. Test-reports artifact có mục đích gì?
16. `capture-on: failed` phù hợp loại tệp nào?
17. `download: false` làm gì?
18. Tại sao không nên dựa vào artifact từ step song song cùng nhóm?
19. Artifacts được giữ khoảng bao nhiêu ngày?
20. Khi manual step cần output sau 14 ngày, nên lưu ở đâu?
21. Vì sao `npm ci` vẫn cần chạy dù cache hit?
22. Nếu artifact có `.env` chứa credentials, đây là rủi ro gì?
23. Cache bị poisoning có thể gây nguy cơ nào với supply chain?
24. Làm sao đo cache có thật sự tiết kiệm thời gian/build minutes?
25. Một artifact có chứng minh code đã được approve không?
26. Đưa file từ cache sang production release có thể gây lỗi gì?
27. Làm sao kiểm tra artifact thuộc đúng commit/run?
28. Nếu build xanh nhưng PR chưa có approvals, có nên merge không?
29. Khi nào dùng package registry thay vì Pipelines artifacts?
30. Vì sao xóa cache không được làm test thay đổi kết quả?

**Tiêu chí đạt:** Người học tạo được custom cache dùng lockfile và shared artifact chuyển file qua hai steps; giải thích rõ lý do cache không thể thay artifact; biết đọc cache/teardown logs, giới hạn TTL/size và tránh lưu dữ liệu nhạy cảm.

## 22. Checklist áp dụng vào repository thật

### Cache

- [ ] Chỉ cache dependency/download data có thể tái tạo.
- [ ] Xác minh package manager dùng đúng cache path.
- [ ] Dùng file-based key cho lockfile thật sự có trong repo.
- [ ] Biết cache có thể miss/hết hạn mà build vẫn phải chạy đúng.
- [ ] Không cache secret, package registry tokens hay workspace toàn bộ.
- [ ] Kiểm tra size dưới giới hạn và upload sau successful step.
- [ ] Không dùng predefined Docker cache nếu runtime không hỗ trợ.
- [ ] Đo cold/warm trước khi kết luận tối ưu.

### Artifacts

- [ ] Producer thực sự tạo file và glob path đúng.
- [ ] Dùng `shared` khi consumer cần, `scoped` khi chỉ xem.
- [ ] Dùng `test-reports` cho XML theo khả năng runner.
- [ ] Chọn `capture-on` có chủ đích.
- [ ] Chỉ download artifacts cần thiết.
- [ ] Không trông chờ file giữa parallel steps không có dependency bảo đảm.
- [ ] Có kế hoạch khi artifact hết hạn sau 14 ngày.
- [ ] Không upload secrets, private keys hoặc dữ liệu khách hàng.
- [ ] Ghi SHA/run ID nếu artifact tham gia phát hành.

### Review và vận hành

- [ ] Bảo vệ thay đổi `bitbucket-pipelines.yml` bằng branch permissions/PR review.
- [ ] Xác minh build status trên commit HEAD hiện tại.
- [ ] Đọc failures thật thay vì che bằng `|| true`.
- [ ] Kiểm tra merge checks độc lập với cache/artifact.
- [ ] Lưu release lâu dài trong registry, không dựa vào cache/artifact tạm.
- [ ] Ghi nhận hiệu quả và chi phí khi thay đổi cơ chế caching.

## 23. Tài liệu tham khảo chính thức

Nguồn cho **Bitbucket Cloud**, không nhầm với Bitbucket Data Center:

- [Caches — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/cache-dependencies/)
- [Pipeline artifacts — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/use-bitbucket-artifacts-in-step/)
- [Cache, service container, step config, and export pipeline definitions — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/cache-and-service-container-definitions/)
- [Step options — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/step-options/)
- [Bitbucket Cloud pipelines cache not used during build — KB](https://support.atlassian.com/bitbucket-cloud/kb/pipeline-build-cache-related-issues/)
- [Resolving Cache key files could not be found — KB](https://support.atlassian.com/bitbucket-cloud/kb/resolving-cache-key-files-could-not-be-found-error-on-bitbucket-pipelines/)
- [Bitbucket Pipelines configuration reference — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/bitbucket-pipelines-configuration-reference/)
- [Limitations of Bitbucket Pipelines — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/limitations-of-bitbucket-pipelines/)
- [Variables and secrets — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/variables-and-secrets/)
- [Publish and link your build artifacts — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/publish-and-link-your-build-artifacts/)
- [Get started with Bitbucket Pipelines — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/get-started-with-bitbucket-pipelines/)
- [Use Bitbucket Pipelines Runtime v3 — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/enable-and-use-runtime-v3-with-your-docker-services/)
- [Docker build cache backends — Docker documentation](https://docs.docker.com/build/cache/backends/)

**Ghi nhớ:** **Cache** giúp tái sử dụng dependencies giữa các lần chạy để tiết kiệm thời gian; **artifact** giữ và chuyển output của một step sang step sau. Cache có thể thiếu, hết hạn hoặc không phù hợp nhưng build vẫn phải đúng. Shared artifact là cách chuyển `dist/` trong cùng pipeline run. Muốn triển khai an toàn, hãy giữ **lockfile, kiểm thử, provenance theo commit, quyền deployment và registry lưu release**, không xem cache hoặc artifact tạm là nguồn chân lý.
