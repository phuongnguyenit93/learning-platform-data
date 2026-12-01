# Cache là dữ liệu tối ưu tốc độ và không thay thế artifact

Trong GitLab CI/CD, nhiều job cần tải đi tải lại cùng một dependency hoặc tạo lại dữ liệu trung gian giống nhau. Việc cài package, tải compiler dependency hoặc chuẩn bị thư viện có thể chiếm phần lớn thời gian pipeline. `cache` giúp tái sử dụng những dữ liệu có thể tạo lại giữa các lần chạy để giảm thời gian chờ và lượng dữ liệu tải xuống.

Cache được thiết kế để **tăng tốc**, vì vậy pipeline phải tiếp tục hoạt động đúng ngay cả khi cache chưa tồn tại, bị xóa, hết hạn hoặc không được runner khôi phục. Những file đầu ra mà job sau bắt buộc phải sử dụng cần được truyền bằng `artifacts` hoặc lưu ở registry/storage phù hợp. Hiểu ranh giới này là nền tảng để cấu hình cache có key đúng, tránh dữ liệu cũ và không làm pipeline phụ thuộc vào trạng thái không bảo đảm.

## 1. Cache giải quyết vấn đề gì?

Giả sử một ứng dụng Node.js có nhiều job chạy `npm ci`. Mỗi lần chạy, package manager phải tải dependency từ registry. Nếu các dependency chưa thay đổi, phần lớn dữ liệu tải về có thể được tái sử dụng.

Cache cho phép job lưu những thư mục có thể dùng lại, ví dụ:

- Cache tải package của npm, pip, Maven hoặc Gradle.
- Cache compiler và build tool.
- Cache dependency của framework hoặc công cụ phân tích mã.
- Dữ liệu trung gian có thể tái tạo từ source và cấu hình.

Cache không nên chứa đầu ra duy nhất của một lần build, báo cáo bắt buộc hoặc gói phát hành mà job tiếp theo cần chính xác. Các dữ liệu đó thuộc phạm vi artifact hoặc registry.

## 2. Phân biệt cache và artifact

Hai cơ chế đều có thể chuyển file giữa các job, nhưng mục đích và độ tin cậy khác nhau.

| Tiêu chí | Cache | Artifact |
|---|---|---|
| Mục đích | Tăng tốc bằng cách tái sử dụng dữ liệu có thể tạo lại. | Lưu đầu ra của một job để tải xuống, kiểm tra hoặc chuyển cho job khác. |
| Nguồn dữ liệu | Có thể được tạo hoặc cập nhật bởi nhiều job dùng cùng cache key. | Gắn với job đã tạo artifact. |
| Tính sẵn có | Không được bảo đảm; cache có thể không được khôi phục hoặc bị xóa. | Được GitLab quản lý theo cấu hình artifact và thời hạn lưu. |
| Cách chọn | `cache:key`, `cache:paths`, `cache:policy`. | `artifacts:paths`, `artifacts:reports`, `expire_in`. |
| Ví dụ | Package manager download cache, compiler cache. | `dist/`, file nhị phân, báo cáo test, dotenv report. |
| Khi mất dữ liệu | Job phải có thể tải hoặc tạo lại dữ liệu. | Job phụ thuộc có thể không có đầu ra cần thiết và cần được xử lý như lỗi pipeline. |

Ví dụ: `.npm/` là cache để giảm tải dependency; `dist/` là artifact chứa kết quả build cần được job triển khai sử dụng.

```yaml
build_app:
  stage: build
  image: node:22-alpine
  cache:
    key:
      files:
        - package-lock.json
      prefix: npm
    paths:
      - .npm/
  script:
    - npm ci --cache .npm --prefer-offline
    - npm run build
  artifacts:
    paths:
      - dist/
    expire_in: 1 week
```

Trong ví dụ, `.npm/` có thể được tái sử dụng ở lần chạy sau. `dist/` được lưu thành artifact của job build. Nếu cache bị mất, `npm ci` vẫn có thể tải dependency lại; nếu artifact `dist/` bị thiếu ở job triển khai, đó là vấn đề đầu ra cần điều tra.

## 3. Khai báo cache trong `.gitlab-ci.yml`

Cache được cấu hình trong job bằng từ khóa `cache`:

```yaml
unit_tests:
  stage: test
  image: node:22-alpine
  cache:
    key: npm-dependencies
    paths:
      - .npm/
  script:
    - npm ci --cache .npm --prefer-offline
    - npm test
```

Các thuộc tính cơ bản:

| Thuộc tính | Vai trò |
|---|---|
| `key` | Định danh cache. Các job dùng cùng key có thể dùng chung một vùng cache nếu backend và chính sách runner cho phép. |
| `paths` | Danh sách đường dẫn cần lưu và khôi phục. Đường dẫn được tính tương đối với thư mục làm việc của project. |
| `policy` | Quyết định job tải cache, tải và tải lên, hay chỉ tải lên. |
| `when` | Quyết định thời điểm upload cache theo trạng thái job. |
| `fallback_keys` | Danh sách key dự phòng khi key chính không có cache, nếu phiên bản GitLab đang dùng hỗ trợ. |

`paths` phải trỏ đến đúng thư mục được công cụ sử dụng. Khai báo cache một thư mục nhưng package manager lại ghi dữ liệu vào vị trí khác sẽ không tạo ra lợi ích. Với đường dẫn ngoài project workspace, hãy kiểm tra giới hạn của runner và công cụ; cách dễ quản lý nhất là đặt cache directory bên trong project như `.npm/` hoặc `.cache/pip/`.

## 4. Chọn cache key phù hợp

Cache key quyết định job nào có thể tái sử dụng dữ liệu của job khác. Key quá chung có thể làm các dependency hoặc môi trường không tương thích dùng chung cache. Key quá riêng lại làm giảm tỷ lệ cache hit và khiến dữ liệu bị nhân bản.

### Key cố định

```yaml
cache:
  key: npm-cache
  paths:
    - .npm/
```

Key cố định phù hợp khi dữ liệu cache có thể dùng chung giữa các job trong cùng phạm vi và package manager tự xác minh dependency theo lockfile. Tuy nhiên, nếu nhiều nhánh hoặc nhiều phiên bản công cụ có cấu hình khác nhau, key cố định có thể gây chia sẻ ngoài ý muốn.

### Key theo branch hoặc ref

```yaml
cache:
  key: "npm-$CI_COMMIT_REF_SLUG"
  paths:
    - .npm/
```

Key theo ref giúp tách cache giữa các branch. `CI_COMMIT_REF_SLUG` được chuẩn hóa để dùng trong tên key. Cách này hữu ích khi các branch có dependency hoặc quá trình phát triển khác nhau, nhưng có thể tạo nhiều bản cache gần giống nhau.

### Key theo lockfile bằng `key:files`

Với dependency cache, lockfile thường là tín hiệu phù hợp để xác định khi nào cache cần được làm mới:

```yaml
cache:
  key:
    prefix: npm
    files:
      - package-lock.json
  paths:
    - .npm/
```

GitLab tạo phần key dựa trên nội dung file được liệt kê. Khi `package-lock.json` thay đổi, key thay đổi và job bắt đầu dùng một vùng cache mới. Cách này giúp cache gắn với phiên bản dependency thay vì chỉ gắn với tên branch.

`key:files` phù hợp khi file được chọn tồn tại trong repository và phản ánh dependency. Ví dụ:

- Node.js: `package-lock.json`, `yarn.lock` hoặc `pnpm-lock.yaml`.
- Python: `poetry.lock`, `uv.lock` hoặc file lock tương ứng của công cụ.
- Ruby: `Gemfile.lock`.
- Java: lockfile hoặc file mô tả dependency phù hợp với công cụ đang dùng.

Không chọn file thay đổi thường xuyên nhưng không ảnh hưởng dependency làm cache key, vì điều đó khiến cache bị vô hiệu hóa không cần thiết. Ngược lại, nếu dependency được điều khiển bởi nhiều file, cần cân nhắc đưa đủ các file quan trọng vào key.

### Key có prefix và fallback

`prefix` có thể phân biệt loại dữ liệu cache, còn `fallback_keys` cho phép tìm một cache dự phòng nếu key chính chưa có dữ liệu:

```yaml
cache:
  key:
    prefix: npm
    files:
      - package-lock.json
  fallback_keys:
    - npm-default
  paths:
    - .npm/
```

Fallback có thể giúp branch mới dùng lại cache nền trước khi tạo cache riêng. Tuy nhiên, fallback chỉ là tối ưu; package manager vẫn phải xác minh và cài đúng dependency theo lockfile. Kiểm tra phiên bản GitLab và runner đang dùng để xác nhận hỗ trợ `fallback_keys` trước khi áp dụng.

## 5. `cache:policy` điều khiển tải và tải lên

GitLab cung cấp ba chính sách phổ biến:

| Policy | Hành vi | Trường hợp sử dụng |
|---|---|---|
| `pull-push` | Tải cache trước job và tải lên cache sau job. Đây là giá trị mặc định. | Job vừa cần dữ liệu cũ vừa có thể cập nhật cache. |
| `pull` | Chỉ tải cache, không upload bản mới. | Job test/lint tiêu thụ cache do job khác tạo. |
| `push` | Không tải cache trước job, chỉ upload cache sau khi chạy. | Job chuyên chuẩn bị hoặc làm mới cache. |

Ví dụ job tiêu thụ cache:

```yaml
unit_tests:
  stage: test
  cache:
    key: npm-dependencies
    paths:
      - .npm/
    policy: pull
  script:
    - npm ci --cache .npm --prefer-offline
    - npm test
```

Job này khôi phục cache nếu có, sau đó chạy `npm ci`. Nếu cache không tồn tại hoặc không thể tải, package manager vẫn tải dependency từ registry.

### Tách job chuẩn bị cache và job sử dụng

Khi nhiều job cùng dùng một cache key, để tất cả đều `pull-push` có thể làm nhiều job tải lên các phiên bản cache khác nhau gần như đồng thời. Có thể chọn một job làm nhiệm vụ cập nhật cache, các job còn lại chỉ đọc:

```yaml
stages:
  - prepare
  - test

prepare_npm_cache:
  stage: prepare
  image: node:22-alpine
  cache:
    key:
      prefix: npm
      files:
        - package-lock.json
    paths:
      - .npm/
    policy: push
  script:
    - npm ci --cache .npm --prefer-offline

unit_tests:
  stage: test
  image: node:22-alpine
  cache:
    key:
      prefix: npm
      files:
        - package-lock.json
    paths:
      - .npm/
    policy: pull
  script:
    - npm ci --cache .npm --prefer-offline
    - npm test
```

Job `prepare_npm_cache` chỉ upload cache sau khi chạy. `unit_tests` chỉ khôi phục cache, tránh nhiều test job cùng ghi đè cache dùng chung. Ví dụ này giả định các job có cùng lockfile và cùng cấu hình cache backend. `npm ci` vẫn xác minh và cài dependency đúng theo lockfile; cache chỉ giúp tái sử dụng dữ liệu tải xuống.

## 6. Cache được khôi phục và lưu vào thời điểm nào?

Với một job có cache, Runner thường thực hiện các bước theo luồng tổng quát:

1. Chuẩn bị workspace của job.
2. Tìm và tải cache theo key cùng các đường dẫn đã khai báo.
3. Tải artifact cần thiết theo cấu hình dependency của job.
4. Chạy `before_script` và `script`.
5. Nếu job thỏa điều kiện upload, đóng gói và lưu cache mới.
6. Hoàn tất xử lý artifact và kết thúc job.

Thứ tự chi tiết của một số thao tác có thể phụ thuộc phiên bản Runner và executor. Điều quan trọng là cache được khôi phục trước khi script cần dùng nó và chỉ được upload theo policy/when đã cấu hình.

`cache:when` có thể dùng để điều khiển việc upload:

```yaml
cache:
  key: npm-dependencies
  paths:
    - .npm/
  when: on_success
```

Các giá trị thường dùng là `on_success`, `on_failure` và `always`. Mặc định là `on_success`. Với cache dependency, thường nên chỉ cập nhật sau job thành công để tránh lưu trạng thái dở dang. Chỉ dùng `always` hoặc `on_failure` khi có lý do rõ ràng và dữ liệu được cache vẫn an toàn khi job lỗi.

## 7. Ví dụ Node.js: cache npm download và artifact build

Ví dụ sau thể hiện cách dùng cache cho package download, còn output build được lưu bằng artifact:

```yaml
stages:
  - test
  - build

default:
  image: node:22-alpine
  cache:
    key:
      prefix: npm
      files:
        - package-lock.json
    paths:
      - .npm/
    policy: pull-push

unit_tests:
  stage: test
  script:
    - npm ci --cache .npm --prefer-offline
    - npm test

build_app:
  stage: build
  script:
    - npm ci --cache .npm --prefer-offline
    - npm run build
  artifacts:
    paths:
      - dist/
    expire_in: 1 week
```

`default:cache` áp dụng cấu hình cache mặc định cho các job chưa ghi đè. Hai job dùng cùng key dựa trên lockfile và cùng thư mục `.npm/`. `unit_tests` dùng dependency cache để giảm tải package; `build_app` tạo `dist/` và lưu nó thành artifact. Nếu muốn hạn chế cạnh tranh upload, có thể chuyển sang một job chuẩn bị cache `push` và các job tiêu thụ `pull` như ví dụ ở phần trước.

Không cache `node_modules/` một cách máy móc khi dùng `npm ci`, vì lệnh này xóa và cài lại thư mục đó. Cache thư mục download `.npm/` phù hợp hơn: npm có thể tái sử dụng package đã tải nhưng vẫn dựng lại `node_modules` theo lockfile.

## 8. Ví dụ Python: cache pip

Với Python, có thể đưa pip cache vào workspace để Runner lưu và khôi phục:

```yaml
python_tests:
  stage: test
  image: python:3.12-slim
  variables:
    PIP_CACHE_DIR: "$CI_PROJECT_DIR/.cache/pip"
  cache:
    key:
      prefix: pip
      files:
        - requirements.txt
    paths:
      - .cache/pip/
  script:
    - python -m pip install -r requirements.txt
    - pytest
```

Key dựa trên `requirements.txt` giúp tạo cache mới khi danh sách dependency thay đổi. Với dự án dùng lockfile như `poetry.lock` hoặc `uv.lock`, nên chọn lockfile làm đầu vào key để phản ánh chính xác phiên bản đã khóa.

## 9. Cache phụ thuộc vào runner và backend lưu trữ

Khai báo `cache` trong YAML chưa đủ để bảo đảm mọi job ở mọi runner đều dùng chung cache. Runner cần có cơ chế lưu trữ cache phù hợp.

Các tình huống thường gặp:

- **Một runner cố định**: cache có thể được giữ trên máy runner theo cấu hình local. Job được chuyển sang runner khác có thể không tìm thấy dữ liệu đó.
- **Nhiều runner hoặc autoscaling**: nếu job chạy trên nhiều máy, cần cấu hình distributed cache backend hoặc storage dùng chung để các runner truy cập cùng cache.
- **Docker/Kubernetes executor**: filesystem container/pod có thể bị xóa sau job; cache phải được Runner lưu vào backend được cấu hình thay vì chỉ dựa vào filesystem tạm của container.
- **Cache backend từ xa**: có thể dùng object storage được Runner hỗ trợ, chẳng hạn S3-compatible storage, Google Cloud Storage hoặc Azure Blob Storage theo phiên bản và cấu hình triển khai.

Nếu cache hit không ổn định, hãy kiểm tra log Runner để xem cache có được tải lên thành công không, job có dùng cùng key không và các runner có dùng chung backend hay không. Không nên suy luận rằng hai job cùng project chắc chắn thấy cùng cache chỉ vì chúng khai báo cùng `cache:key`.

## 10. Cache key, branch và dữ liệu được bảo vệ

Cache có thể chứa package, file trung gian hoặc dữ liệu do script tạo. Nếu các pipeline không cùng mức độ tin cậy chia sẻ cache, một job có thể đọc hoặc ghi dữ liệu mà job khác sử dụng.

Khi thiết kế key, cần xem xét:

- Branch hoặc ref nào được phép chia sẻ cache.
- Cache có phụ thuộc phiên bản lockfile, compiler hoặc runtime không.
- Protected và unprotected branches có được tách cache theo thiết lập GitLab hay không.
- Job từ fork hoặc merge request không tin cậy có thể ghi cache dùng bởi pipeline phát hành hay không.
- Cache có chứa dữ liệu xác thực hoặc file cấu hình nhạy cảm không.

GitLab có cơ chế tách cache protected và non-protected refs theo thiết lập project/instance. Không nên bật chia sẻ cache giữa hai nhóm chỉ để tăng cache hit nếu pipeline không có cùng mức độ tin cậy. Hãy kiểm tra tùy chọn cache protection của GitLab đang sử dụng và quy tắc key/fallback tương ứng.

Không lưu token, private key, `.env`, credential registry hoặc file cấu hình chứa bí mật trong cache. Cache có thể được khôi phục trong pipeline sau và có thể được chia sẻ giữa các job có cùng key. Cấp secret qua CI/CD variables hoặc secret manager, chỉ cho job cần dùng và theo chính sách protected ref/environment.

## 11. Tránh cache cũ và lỗi do chia sẻ cache

Cache có thể gây lỗi khó chẩn đoán nếu key không phản ánh đúng dependency hoặc môi trường.

### Key không đổi khi dependency thay đổi

Nếu dùng key cố định cho mọi lần chạy, cache cũ có thể còn tồn tại sau khi lockfile thay đổi. Package manager thường kiểm tra tính đúng đắn của dependency, nhưng cache không phù hợp vẫn có thể làm tăng dung lượng hoặc gây hành vi khó dự đoán. Dùng `key:files` theo lockfile để tạo key mới khi dependency thay đổi.

### Hai job cùng upload một key

Khi nhiều job dùng `pull-push` với cùng key, job hoàn tất sau có thể upload một bản cache khác lên cùng vùng lưu trữ. Nếu các job tạo nội dung khác nhau, kết quả cache có thể phụ thuộc job nào upload cuối. Dùng một job chuyên upload và các job khác `pull`, hoặc tách key theo môi trường/ref/workload.

### Cache dùng chung giữa môi trường không tương thích

Dependency có thể phụ thuộc OS, kiến trúc CPU, phiên bản runtime hoặc compiler. Ví dụ, cache package native build trên Linux không nhất thiết dùng được trên Windows hoặc kiến trúc khác. Bổ sung thành phần môi trường vào key/prefix hoặc tách runner pool và cache scope phù hợp.

### Cache bị thiếu

Cache miss là tình huống bình thường: lần chạy đầu, key mới, cache hết hạn, runner khác không có backend chung hoặc cache bị dọn. Job phải tiếp tục bằng cách tải hoặc tạo lại dữ liệu. Nếu job thất bại chỉ vì không tìm thấy cache, thiết kế đang phụ thuộc cache như dữ liệu bắt buộc; cần sửa script để có đường đi không dùng cache.

## 12. Làm mới và xóa cache

Khi cache bị lỗi hoặc cần làm mới, có thể:

1. Thay đổi key bằng cách cập nhật prefix hoặc thay đổi file lock được dùng trong `key:files`.
2. Dùng một key mới cho workload sau khi thay đổi runtime/compiler.
3. Dùng chức năng xóa cache của GitLab theo quyền quản trị phù hợp.
4. Kiểm tra và dọn cache ở backend runner/object storage theo chính sách vận hành.

Thay key thường là cách có kiểm soát để bắt đầu vùng cache mới mà không phải xóa toàn bộ dữ liệu. Xóa cache có thể làm các pipeline tiếp theo chậm hơn trong một khoảng thời gian do phải tải dependency lại; nó không được làm thay đổi tính đúng đắn của kết quả build/test.

## 13. Điều tra khi cache không hoạt động

Khi job vẫn tải dependency đầy đủ hoặc cache restore thất bại, hãy kiểm tra theo thứ tự:

1. Xác nhận `cache:paths` trỏ đúng thư mục mà công cụ thực sự sử dụng.
2. Kiểm tra log job có thông báo cache found, download, upload hoặc cache miss hay không.
3. So sánh `cache:key` giữa job tạo cache và job dùng cache; kiểm tra prefix, ref và lockfile.
4. Xác nhận job tạo cache đã upload thành công và không bị bỏ qua do `policy` hoặc `when`.
5. Kiểm tra runner được chọn có cùng cache backend hoặc distributed cache với runner trước đó không.
6. Kiểm tra quyền truy cập object storage, cấu hình endpoint, bucket, credential và dung lượng lưu trữ nếu dùng backend từ xa.
7. Kiểm tra cache có bị tách giữa protected/unprotected refs hoặc giữa các môi trường không.
8. Thử chạy job khi cache trống để bảo đảm script vẫn tải/tạo lại dependency và cho kết quả đúng.

Cache là một tối ưu có thể quan sát được. Log Runner và metrics backend giúp phân biệt cache miss bình thường với lỗi upload/download, sai key hoặc cấu hình storage.

## 14. Những nhầm lẫn thường gặp

- **Dùng cache thay artifact**: cache không bảo đảm tồn tại và không đại diện cho đầu ra chính thức của job; dùng artifact cho file mà job sau bắt buộc cần.
- **Cache toàn bộ workspace**: dễ đưa file build, log hoặc dữ liệu không cần thiết vào cache; chỉ chọn thư mục dependency/cache thực sự có ích.
- **Dùng key cố định cho mọi dependency**: thay đổi lockfile hoặc runtime có thể làm cache không phù hợp; dùng key theo lockfile và môi trường.
- **Cache `node_modules/` khi chạy `npm ci`**: `npm ci` xóa và dựng lại thư mục này; cache npm download directory thường phù hợp hơn.
- **Cho mọi job cùng `pull-push` trên một key**: nhiều job có thể cạnh tranh upload và ghi đè cache; cân nhắc một job push, các job còn lại pull.
- **Giả định mọi runner dùng chung cache**: runner local hoặc autoscaling có thể không chia sẻ filesystem; cấu hình distributed cache khi cần.
- **Lưu secret trong cache**: cache có thể được tái sử dụng bởi pipeline khác; không đưa credential hoặc file nhạy cảm vào đó.
- **Coi cache miss là lỗi pipeline**: cache có thể vắng mặt; script phải có khả năng tải hoặc tạo lại dữ liệu.

## 15. Ghi nhớ

Cache là cơ chế tối ưu tốc độ bằng cách tái sử dụng dữ liệu có thể tạo lại. Artifact lưu đầu ra gắn với job và phục vụ việc truyền kết quả chính xác cho job sau. Chọn cache key phản ánh lockfile và môi trường, chỉ cache các thư mục thực sự cần thiết, dùng `policy` để kiểm soát tải/upload và cấu hình runner backend phù hợp với cách job được phân phối. Không lưu secret trong cache và luôn bảo đảm pipeline chạy đúng khi cache trống. Khi giữ đúng ranh giới đó, cache giúp giảm thời gian pipeline mà không làm giảm độ tin cậy của build, test và phát hành.
