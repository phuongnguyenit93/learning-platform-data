# Cache key theo nhánh, lockfile, nền tảng và phiên bản công cụ

Cache giúp GitLab CI/CD tái sử dụng dữ liệu giữa các job và pipeline, thường là dependency đã tải về hoặc dữ liệu trung gian có thể tạo lại. Nhưng cache chỉ được dùng lại khi job tìm được đúng cache key. Nếu key quá chung, các nhánh hoặc môi trường khác nhau có thể ghi đè cache của nhau. Nếu key quá chi tiết, pipeline tạo nhiều cache nhỏ và hiếm khi dùng lại được.

Một cache key tốt cần phản ánh những yếu tố làm thay đổi tính tương thích của dữ liệu được lưu. Với dependency, các yếu tố thường gặp là nhánh, lockfile, hệ điều hành, kiến trúc CPU và phiên bản runtime hoặc package manager. Bài này hướng dẫn kết hợp các yếu tố đó bằng **cache:key**, **cache:key:files** và **cache:key:prefix**.

## 1. Cache key quyết định dữ liệu nào được dùng lại

GitLab dùng cache key để định danh một gói cache. Những job dùng cùng key sẽ tìm và có thể dùng cùng cache, kể cả khi chúng thuộc các pipeline khác nhau. Nếu không khai báo key, GitLab dùng key mặc định **default**; mọi job không chỉ định key có thể chia sẻ cùng cache đó.

Ví dụ:

~~~yaml
install_dependencies:
  stage: prepare
  image: node:22-bookworm
  script:
    - npm ci --cache .npm --prefer-offline
  cache:
    key: node-dependencies
    paths:
      - .npm/
~~~

Job trên lưu thư mục cache của npm vào cache có key **node-dependencies**. Những job dùng cùng key và cùng đường dẫn cache có thể khôi phục dữ liệu này. Nếu dự án thay lockfile, chuyển sang nền tảng khác hoặc nâng phiên bản công cụ, key tĩnh vẫn không đổi. Điều đó có thể khiến cache cũ được sử dụng trong môi trường không còn tương thích.

Cache là tối ưu hiệu năng, không phải nguồn dữ liệu bắt buộc. Runner có thể không tìm thấy cache do chạy trên máy khác, cache bị xóa hoặc cache backend tạm thời không sẵn sàng. Lệnh cài dependency phải vẫn chạy được khi cache trống.

## 2. Chọn chiến lược key theo nhánh

Biến **CI_COMMIT_REF_SLUG** cung cấp tên branch hoặc tag đã chuẩn hóa để dùng trong cache key. Nó thay các ký tự không phù hợp bằng dấu gạch ngang và tránh dấu gạch chéo thường có trong tên branch như **feature/login**.

~~~yaml
cache:
  key: "node-$CI_COMMIT_REF_SLUG"
  paths:
    - .npm/
~~~

Với cấu hình này, nhánh **main** và **feature/login** có key khác nhau. Mỗi nhánh có thể tự tạo cache và cập nhật cache của mình. Cache key không được chứa dấu gạch chéo hoặc chỉ gồm dấu chấm; dùng **CI_COMMIT_REF_SLUG** giúp tránh trường hợp tên branch chứa dấu gạch chéo.

| Chiến lược | Ưu điểm | Hạn chế |
|---|---|---|
| Key theo branch | Cách ly cache giữa các nhánh; ít ghi đè lẫn nhau. | Mỗi nhánh có thể phải tải dependency lại lần đầu, dù lockfile giống nhau. |
| Key dùng chung giữa các branch | Tái sử dụng cache tốt hơn khi dependency giống nhau. | Nhiều pipeline có thể cùng ghi cache; cần bảo đảm dữ liệu tương thích và tránh ghi đè không mong muốn. |

Slug có thể rút gọn hoặc chuẩn hóa tên branch, nên hai tên khác nhau trong một số trường hợp có thể tạo slug giống nhau. Nếu cần cách ly nghiêm ngặt cho một nhóm nhánh đặc biệt, hãy cân nhắc thêm quy ước prefix riêng hoặc dùng cache riêng cho nhóm đó.

## 3. Tạo key theo nội dung lockfile bằng files

Đối với dependency, lockfile thường là tín hiệu tốt hơn tên branch. Khi nội dung lockfile thay đổi, tập phiên bản dependency có thể thay đổi; khi nội dung không đổi, cache dependency thường vẫn có thể tái sử dụng giữa các commit.

GitLab hỗ trợ **cache:key:files** để tạo key dựa trên checksum nội dung của các file được chỉ định:

~~~yaml
cache:
  key:
    files:
      - package-lock.json
  paths:
    - .npm/
~~~

GitLab tính checksum từ nội dung **package-lock.json**. Khi lockfile giữ nguyên nội dung, các branch và pipeline có thể nhận cùng key. Khi lockfile đổi, key mới được tạo và cache cũ không bị dùng nhầm cho bộ dependency mới.

Một số điểm cần nhớ:

- Đường dẫn file tính từ thư mục dự án.
- Có thể dùng mẫu đường dẫn với hai dấu sao ở đầu nếu repository có cấu trúc nhiều package, để tìm lockfile trong các thư mục con.
- Biến CI/CD không được hỗ trợ bên trong danh sách **files**.
- File không tồn tại bị bỏ qua khi tính key. Nếu không file nào trong danh sách tồn tại, GitLab dùng key dự phòng **default**.
- Theo cấu hình ổn định phổ biến, tối đa hai file được khai báo. Tài liệu GitLab có ghi nhận giới hạn có thể tăng lên mười file từ GitLab 19.5 khi feature flag tương ứng được bật; không giả định tính năng đó đã bật trên instance của bạn.

Với dự án Node.js, nên dùng **package-lock.json**, **yarn.lock** hoặc **pnpm-lock.yaml** tương ứng với package manager đang dùng. Với các hệ sinh thái khác, chọn file khóa dependency tương đương như **Gemfile.lock**, **poetry.lock**, **uv.lock**, **composer.lock**, **Cargo.lock** hoặc **go.sum**.

Không nên dùng riêng **package.json** làm tín hiệu cache nếu dự án đã có lockfile. File manifest thường cho phép khoảng phiên bản, trong khi lockfile mô tả tập phiên bản cụ thể mà lần cài đặt cần tái tạo.

## 4. Kết hợp prefix với lockfile

Key theo lockfile có thể được dùng chung giữa các branch. Tuy nhiên, dependency có thể chứa binary hoặc dữ liệu phụ thuộc nền tảng và phiên bản công cụ. GitLab cho phép kết hợp **prefix** với checksum của **files** để thêm các chiều phân tách khác.

Ví dụ dưới đây tách cache theo branch, nền tảng Linux AMD64 và nhóm phiên bản Node.js/npm; checksum lockfile được nối vào key:

~~~yaml
install_dependencies:
  stage: prepare
  image: node:22-bookworm
  tags:
    - linux-amd64
  script:
    - node --version
    - npm --version
    - npm ci --cache .npm --prefer-offline
  cache:
    key:
      prefix: "linux-amd64-node22-npm10-$CI_COMMIT_REF_SLUG"
      files:
        - package-lock.json
    paths:
      - .npm/
    policy: pull-push
~~~

Key kết hợp gồm bốn thành phần:

1. **linux-amd64** xác định nền tảng mà job được cấu hình để chạy. Tag **linux-amd64** ở đây là tag do tổ chức gán cho Runner; nó cần thực sự trỏ đến Runner chạy job trên nền tảng tương ứng.
2. **node22-npm10** mô tả nhóm phiên bản công cụ. Ví dụ giả định image đang dùng Node.js 22 và npm 10; hãy xác minh bằng **node --version** và **npm --version**, sau đó cập nhật prefix khi nâng phiên bản.
3. **CI_COMMIT_REF_SLUG** tách cache theo branch hoặc tag.
4. GitLab thêm checksum nội dung **package-lock.json** để tạo key cuối cùng.

**prefix** chấp nhận chuỗi và CI/CD variables; **files** nhận đường dẫn file và không nội suy biến. Không đặt **$CI_COMMIT_REF_SLUG** vào danh sách **files** vì GitLab không hỗ trợ biến ở đó.

Nếu muốn các branch dùng chung cache khi cùng lockfile và toolchain, bỏ phần branch khỏi prefix:

~~~yaml
cache:
  key:
    prefix: "linux-amd64-node22-npm10"
    files:
      - package-lock.json
  paths:
    - .npm/
~~~

Lúc này hai branch có cùng lockfile, nền tảng và phiên bản công cụ sẽ tìm cùng cache. Chọn cách này khi dữ liệu cache tương thích giữa các branch và nhóm chấp nhận việc nhiều pipeline cùng cập nhật cache.

## 5. Phân tách theo hệ điều hành, kiến trúc và toolchain

Không phải cache nào cũng có thể chia sẻ giữa mọi môi trường. Thư mục chứa package tải về thường dễ chia sẻ hơn thư mục chứa binary đã biên dịch. Nếu cache có binary, native module hoặc kết quả build, cần tính đến:

- Hệ điều hành: Linux, Windows hoặc macOS.
- Kiến trúc: x86_64/AMD64, ARM64 hoặc nền tảng khác.
- Phiên bản runtime: Node.js, Python, Ruby, Java hoặc Go.
- Phiên bản package manager và công cụ build: npm, pnpm, Yarn, pip, Poetry, Maven, Gradle, compiler hoặc linker.
- ABI và thư viện hệ thống mà binary phụ thuộc.

Ví dụ prefix cho các môi trường khác nhau:

| Môi trường | Prefix gợi ý |
|---|---|
| Linux AMD64, Node.js 22, npm 10 | **linux-amd64-node22-npm10** |
| Linux ARM64, Node.js 22, npm 10 | **linux-arm64-node22-npm10** |
| Windows AMD64, Node.js 22, npm 10 | **windows-amd64-node22-npm10** |
| Linux AMD64, Node.js 20, npm 10 | **linux-amd64-node20-npm10** |

Đừng chỉ dựa vào tên image để kết luận kiến trúc của job. Một image đa kiến trúc có thể chạy trên nhiều nền tảng tùy Runner. Hãy gán tag Runner hoặc cấu hình job rõ ràng để prefix phản ánh đúng môi trường thực tế. Biến **CI_RUNNER_EXECUTABLE_ARCH** mô tả kiến trúc của binary Runner; nó không nhất thiết luôn giống kiến trúc môi trường container hoặc môi trường build của job.

Nếu thay đổi phiên bản compiler, runtime hoặc package manager mà cache chứa dữ liệu phụ thuộc phiên bản, hãy thay phần toolchain trong prefix. Khi cache chỉ lưu package download có tính di động, có thể dùng key ít chi tiết hơn; khi cache chứa native module hoặc binary, cần phân tách chặt hơn.

## 6. files và files_commits khác nhau thế nào?

Ngoài **cache:key:files**, GitLab có **cache:key:files_commits**. Hai cơ chế đều tạo key từ file nhưng dựa trên tín hiệu khác nhau:

| Cơ chế | Key thay đổi khi nào? | Trường hợp phù hợp |
|---|---|---|
| **files** | Nội dung file thay đổi. | Dependency cache dựa trên lockfile; nội dung giống nhau có thể dùng chung cache giữa commit hoặc branch. |
| **files_commits** | Commit mới nhất tác động đến file thay đổi. | Muốn cache mới khi file được commit lại, kể cả nội dung cuối cùng giống hệt. |

Ví dụ dùng **files_commits**:

~~~yaml
cache:
  key:
    files_commits:
      - package.json
      - package-lock.json
  paths:
    - .npm/
~~~

Key thay đổi khi commit mới nhất tác động đến một trong các file được liệt kê thay đổi. Nếu file được sửa rồi đưa nội dung trở lại giống phiên bản cũ, key vẫn có thể khác vì commit gần nhất đã thay đổi.

Không dùng **files** và **files_commits** cùng lúc trong một cấu hình cache key. Với dependency, **files** thường là lựa chọn dễ dự đoán hơn vì nội dung lockfile mới là yếu tố quyết định bộ phiên bản cần cài.

## 7. Tổ chức job ghi cache và job đọc cache

Cache key giống nhau không có nghĩa mọi job nên đồng thời ghi vào cache. Hai job cùng tải, sửa và upload một cache có thể ghi đè kết quả của nhau. Thuộc tính **policy** điều khiển cách job tương tác với cache:

| Policy | Hành vi |
|---|---|
| **pull-push** | Tải cache nếu có, sau đó upload cache mới. Đây là mặc định. |
| **pull** | Chỉ tải cache; không upload lại. Phù hợp với các job tiêu thụ cache. |
| **push** | Chỉ upload cache; không tải cache trước. Phù hợp với job chuyên tạo cache. |

Ví dụ một job chuẩn bị cache và hai job kiểm thử chỉ đọc:

~~~yaml
stages:
  - prepare
  - test

prepare_npm_cache:
  stage: prepare
  image: node:22-bookworm
  tags:
    - linux-amd64
  script:
    - npm ci --cache .npm --prefer-offline
  cache:
    key:
      prefix: "linux-amd64-node22-npm10-$CI_COMMIT_REF_SLUG"
      files:
        - package-lock.json
    paths:
      - .npm/
    policy: pull-push

unit_tests:
  stage: test
  image: node:22-bookworm
  tags:
    - linux-amd64
  script:
    - npm ci --cache .npm --prefer-offline
    - npm run test:unit
  cache:
    key:
      prefix: "linux-amd64-node22-npm10-$CI_COMMIT_REF_SLUG"
      files:
        - package-lock.json
    paths:
      - .npm/
    policy: pull

integration_tests:
  stage: test
  image: node:22-bookworm
  tags:
    - linux-amd64
  script:
    - npm ci --cache .npm --prefer-offline
    - npm run test:integration
  cache:
    key:
      prefix: "linux-amd64-node22-npm10-$CI_COMMIT_REF_SLUG"
      files:
        - package-lock.json
    paths:
      - .npm/
    policy: pull
~~~

Job **prepare_npm_cache** có thể tải cache cũ, cài dependency và upload cache cập nhật. Các job test chỉ tải cache, tránh cùng lúc ghi đè một cache chung. Các job vẫn chạy **npm ci**, vì cache **.npm/** là dữ liệu tải package để cài nhanh hơn, không phải thư mục **node_modules/** đã được bảo đảm sẵn.

Trong pipeline thực tế, có thể để job đầu tiên có **pull-push** và các job song song có **pull**. Nếu pipeline được khởi chạy từ nhiều branch hoặc nhiều pipeline đồng thời, hãy cân nhắc cách đặt key và job tạo cache để tránh ghi đè ngoài ý muốn.

## 8. Bảo vệ cache của protected và unprotected branches

GitLab tách cache của protected refs và non-protected refs theo mặc định để giảm nguy cơ một pipeline không đáng tin cậy ghi dữ liệu vào cache mà pipeline phát hành tin cậy sử dụng.

GitLab tự thêm hậu tố như **-protected** hoặc **-non_protected** vào cache key theo chính sách của phiên bản và ngữ cảnh pipeline. Ở các phiên bản mới, trạng thái protected của ref và quyền của người khởi chạy có thể cùng ảnh hưởng đến hậu tố. Vì vậy, cache key thực tế có thể khác chuỗi prefix bạn viết trong YAML.

Có thể thay đổi hành vi này bằng thiết lập **Use separate caches for protected branches** ở Settings > CI/CD hoặc thuộc tính **cache:unprotect**. Khi bật chia sẻ, người dùng không có quyền truy cập protected branch có thể đọc hoặc ghi cache key được dùng bởi protected branch. Chỉ tắt cơ chế cách ly khi tất cả người có quyền Developer đều được tin cậy để tạo dữ liệu cache.

Không dùng cache chung để truyền bí mật, token hoặc file cấu hình có thông tin đăng nhập. Cache có thể được khôi phục bởi các job khác có cùng key và phạm vi truy cập; nội dung cache cần được xem là dữ liệu có thể bị job khác đọc hoặc ghi.

## 9. Cache key không bảo đảm cache luôn có sẵn

Cache là tối ưu hiệu năng và phụ thuộc cấu hình Runner:

- Nếu các job chạy trên cùng một Runner, cache cục bộ thường có thể được tái sử dụng.
- Nếu job chạy trên nhiều Runner khác nhau, cần distributed cache hoặc thư mục dùng chung được cấu hình đúng để cache có thể được chia sẻ.
- Hai Runner có kiến trúc hoặc môi trường khác nhau có thể không dùng được cùng cache chứa binary.
- Cache có thể bị xóa, hết dung lượng, không được upload hoặc bị ghi đè bởi job khác.
- GitLab giới hạn số cache riêng trong một job; cấu hình hiện hành hỗ trợ tối đa bốn cache.

Vì thế, script phải có khả năng tạo lại dữ liệu khi cache miss. Đối với dữ liệu đầu ra bắt buộc như gói build cần chuyển sang job deploy, dùng **artifacts** hoặc package registry. Cache không thay thế artifact và không nên là kênh duy nhất để truyền đầu ra quan trọng.

## 10. Những lỗi thường gặp

| Hiện tượng | Nguyên nhân | Cách xử lý |
|---|---|---|
| Cache không được dùng lại sau khi đổi lockfile | Key dựa trên lockfile đã đổi nên GitLab tạo cache mới. | Đây là hành vi mong muốn; để job tạo cache mới từ dependency hiện tại. |
| Hai branch không dùng chung cache dù lockfile giống nhau | Prefix có chứa **CI_COMMIT_REF_SLUG**. | Bỏ phần branch khỏi prefix nếu muốn chia sẻ cache giữa các branch. |
| Hai nền tảng dùng nhầm cache | Key không có OS hoặc kiến trúc. | Thêm platform vào prefix và gán Runner tag phù hợp. |
| Nâng Node.js nhưng cache vẫn được khôi phục | Toolchain version chưa được cập nhật trong prefix. | Cập nhật phần phiên bản công cụ hoặc pin image rõ ràng. |
| Cache cứ bị ghi đè giữa các job | Nhiều job dùng cùng key nhưng cache paths hoặc nội dung khác nhau. | Tách key theo mục đích hoặc dùng một job ghi cache và các job còn lại chỉ pull. |
| Không thấy cache trên Runner khác | Cache chỉ lưu cục bộ hoặc Runner chưa cấu hình distributed cache. | Dùng distributed cache hoặc bố trí Runner có storage dùng chung. |
| Branch không được bảo vệ đọc được cache phát hành | Cơ chế tách cache protected đã bị tắt hoặc dùng **cache:unprotect: true**. | Bật lại cách ly cache và kiểm tra quyền truy cập của Runner, pipeline. |
| Key luôn trở về default | Không file nào trong **cache:key:files** tồn tại tại đường dẫn đã khai báo. | Kiểm tra working directory, tên và vị trí lockfile. |
| Cache chứa dependency cũ nhưng cài đặt không đúng | Dùng cache như nguồn dependency đã cài thay vì cache tải package. | Chạy lại lệnh cài đặt có lockfile, ví dụ **npm ci**. |

Khi debug, ghi lại cache key mà GitLab hiển thị trong log, prefix đã khai báo, lockfile và nền tảng job. Kiểm tra cả hậu tố protected/non-protected do GitLab thêm vào và xem Runner có dùng chung cache backend hay không.

## 11. Bài thực hành

Trong một repository Node.js thử nghiệm:

1. Tạo cache key tĩnh và chạy pipeline trên hai branch để quan sát chúng dùng chung cache.
2. Đổi key thành **node-$CI_COMMIT_REF_SLUG** và chạy lại để quan sát cache tách theo branch.
3. Chuyển sang **cache:key:files** dựa trên **package-lock.json**; chạy hai branch có cùng lockfile và so sánh key.
4. Thêm prefix chứa nền tảng, phiên bản Node.js và npm; kiểm tra log phiên bản công cụ có khớp với prefix.
5. Thay đổi một dependency để lockfile đổi, sau đó xác nhận GitLab tạo cache key mới.
6. Tạo job chuẩn bị cache dùng **pull-push** và các job test dùng **pull**; kiểm tra log khôi phục và upload cache.
7. Chạy một pipeline trên protected branch và một pipeline trên branch không được bảo vệ; quan sát hậu tố cache key trong log.
8. Tắt cache hoặc xóa cache trong môi trường thử nghiệm và xác nhận pipeline vẫn cài dependency, kiểm thử thành công khi không có cache.

## 12. Tự kiểm tra

- [ ] Tôi giải thích được cache key định danh dữ liệu cache giữa các job và pipeline.
- [ ] Tôi biết dùng **CI_COMMIT_REF_SLUG** để tạo cache key theo branch.
- [ ] Tôi biết dùng **cache:key:files** để đổi key theo nội dung lockfile.
- [ ] Tôi phân biệt được **files** và **files_commits**.
- [ ] Tôi biết dùng **prefix** để thêm branch, hệ điều hành, kiến trúc và phiên bản công cụ.
- [ ] Tôi hiểu biến CI/CD không được nội suy bên trong danh sách **files**.
- [ ] Tôi biết khi nào nên tách cache theo branch và khi nào có thể chia sẻ giữa branch.
- [ ] Tôi phân biệt được **pull-push**, **pull** và **push**.
- [ ] Tôi hiểu cơ chế tách cache protected/non-protected và rủi ro khi dùng chung.
- [ ] Tôi biết cache có thể miss và pipeline vẫn phải tạo lại dependency khi cần.

## Tài liệu tham khảo

- [GitLab Docs: Caching in GitLab CI/CD](https://docs.gitlab.com/ci/caching/)
- [GitLab Docs: cache:key, files, files_commits và prefix](https://docs.gitlab.com/ci/yaml/#cachekey)
- [GitLab Docs: cache:policy và cache:unprotect](https://docs.gitlab.com/ci/yaml/#cachepolicy)
