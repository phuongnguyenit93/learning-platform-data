# Phân tách cache cho nhánh được bảo vệ và mã không tin cậy

Bài học này thuộc module `DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI`. Module hướng dẫn thực hành thiết kế pipeline GitLab CI/CD bằng `.gitlab-ci.yml`, từ job, stage, rule và runner đến build, kiểm thử, đóng gói và triển khai. Người học cũng thực hành quản lý artifact, cache, secrets, merge request và môi trường phát hành để tự động hóa quy trình giao phần mềm an toàn.

GitLab CI/CD cache giúp job tái sử dụng dữ liệu giữa các lần chạy, thường là dependency đã tải hoặc dữ liệu trung gian có thể tạo lại. Cache có thể được chia sẻ giữa nhiều job và pipeline thông qua cache key và backend của Runner. Điều này tăng tốc pipeline, nhưng cũng tạo ra một ranh giới tin cậy: nếu mã không tin cậy có thể ghi vào cache mà job phát hành hoặc nhánh được bảo vệ sẽ khôi phục, kẻ tấn công có thể đầu độc dữ liệu được dùng trong một lần build sau.

Sau bài học, người học có thể phân biệt cache của ref được bảo vệ và ref không được bảo vệ, thiết kế cache key/fallback key theo mức tin cậy, chọn `pull`/`push`/`pull-push` phù hợp, xử lý pipeline từ merge request hoặc fork, và điều tra khi cache bị dùng nhầm hoặc có dấu hiệu bị đầu độc.

## 1. Cache là dữ liệu có thể bị thay đổi

Cache không phải artifact phát hành và không phải kho lưu trữ đáng tin cậy. GitLab dùng cache để tái sử dụng dữ liệu có thể tạo lại, chẳng hạn thư mục package manager đã tải. Job có thể khôi phục cache trước khi chạy script và upload cache mới sau khi hoàn tất, tùy `cache:policy`.

```mermaid
flowchart TD
    A[Pipeline job] --> B[Tính cache key]
    B --> C[Runner khôi phục cache nếu có]
    C --> D[Job sử dụng dữ liệu cache]
    D --> E{Policy cho phép upload?}
    E -- Không --> F[Kết thúc job]
    E -- Có --> G[Runner upload cache]
    G --> H[Backend cache lưu dữ liệu]
    H --> I[Job khác có key phù hợp khôi phục]
```

Vì cache có thể được ghi lại, mọi nội dung lấy từ cache cần được xem là dữ liệu có thể thay đổi. Nếu cache chứa binary, script, package hoặc file cấu hình mà job tin tưởng tuyệt đối, người có thể ghi cache có thể ảnh hưởng hành vi của job khôi phục cache.

### Cache và artifact có mục đích khác nhau

| Đặc điểm | Cache | Artifact |
| --- | --- | --- |
| Mục đích | Tăng tốc bằng cách tái sử dụng dữ liệu | Lưu đầu ra của job để tải xuống hoặc chuyển cho job khác |
| Nguồn | Cache key và backend Runner | Job producer trong pipeline |
| Tính sẵn có | Có thể miss, hết hạn hoặc bị thay thế | Được gắn với job/pipeline và chịu retention |
| Tính đúng đắn | Không nên là nguồn duy nhất của đầu ra phát hành | Phù hợp để chuyển đúng đầu ra giữa các job có dependency rõ ràng |
| Rủi ro | Có thể bị ghi đè hoặc đầu độc bởi job khác có quyền ghi cùng vùng cache | Có thể bị lộ qua quyền tải artifact hoặc retention không phù hợp |

Không dùng cache làm nguồn duy nhất của binary sẽ triển khai. Hãy build đầu ra trong pipeline hiện tại, lưu bằng artifact hoặc publish vào package/container registry có version/digest rõ ràng.

## 2. Vì sao phải tách cache theo mức độ tin cậy?

Hãy xét một project có branch `main` được bảo vệ và các branch feature do nhiều người đóng góp. Pipeline của `main` có thể chạy build phát hành với quyền truy cập registry hoặc môi trường triển khai. Pipeline từ branch feature hoặc merge request có thể chạy mã do người đóng góp thay đổi.

Nếu hai loại pipeline dùng cùng cache key và cùng backend, một job không tin cậy có thể upload nội dung giả mạo. Pipeline đáng tin cậy sau đó khôi phục cache đó và sử dụng nội dung như thể nó đã được tạo bởi job tin cậy.

Ví dụ rủi ro:

1. Pipeline merge request chạy `npm install` và ghi nội dung vào cache key `npm-main` do cấu hình key dùng chung.
2. Một job trên `main` khôi phục cache có cùng key.
3. Nội dung cache đã bị thay đổi có thể ảnh hưởng dependency, script build hoặc kết quả kiểm thử.
4. Job phát hành sử dụng kết quả bị ảnh hưởng và có thể tạo ra gói không đáng tin cậy.

Đây là dạng cache poisoning. Kẻ tấn công không nhất thiết phải đọc secret trực tiếp từ cache; chỉ cần thay đổi nội dung được một job có quyền cao hơn tin cậy hoặc thực thi.

### Protected và non-protected cache

GitLab hỗ trợ tách cache của ref được bảo vệ và ref không được bảo vệ. Khi tính năng tách cache này được bật, GitLab Runner thêm hậu tố tương ứng vào cache key, thường là `-protected` hoặc `-non_protected`. Nhờ đó, hai nhóm ref không dùng chung cùng một cache object chỉ vì cấu hình YAML có cùng key cơ sở.

Ví dụ cùng khai báo:

```yaml
cache:
  key: npm-dependencies
  paths:
    - .npm/
```

Khi cơ chế tách protected cache hoạt động, key hiệu lực của job từ protected ref và non-protected ref sẽ khác nhau theo hậu tố. Chi tiết hiển thị có thể còn bao gồm chỉ số cache sau thao tác clear cache.

Hãy kiểm tra cài đặt **Use separate caches for protected branches** của project và phiên bản GitLab/Runner đang sử dụng. Không nên giả định cơ chế này luôn bật trong mọi instance hoặc mọi cấu hình cũ. Nếu tắt, cùng cache key có thể được dùng chung giữa hai mức tin cậy; khi đó cần chủ động thiết kế key, policy và quyền runner để tránh chia sẻ.

Tách cache protected/non-protected là một lớp cách ly hữu ích, nhưng không thay thế quyền project, bảo vệ runner, kiểm soát pipeline từ fork/MR hoặc việc xác minh dependency. Cache key không phải cơ chế xác thực nội dung.

## 3. Xác định ranh giới tin cậy của pipeline

Không phải mọi pipeline trong một project đều có cùng mức tin cậy. Hãy phân loại trước khi chọn cache:

| Nguồn hoặc ref | Mức tin cậy thường gặp | Nguyên tắc cache |
| --- | --- | --- |
| Protected branch như `main` hoặc `release/*` | Được kiểm soát bởi quy trình bảo vệ branch và quyền merge | Có thể dùng cache riêng cho protected refs; chỉ job đáng tin cậy được ghi cache dùng chung trong nhóm này |
| Branch feature nội bộ | Phụ thuộc người có quyền push và chính sách review | Dùng cache non-protected riêng theo ref hoặc nhóm tin cậy; không chia sẻ với protected cache |
| Merge request từ fork | Có thể chứa mã do bên ngoài kiểm soát | Không cho phép ghi vào cache được job phát hành sử dụng; cân nhắc không dùng cache hoặc dùng cache riêng biệt |
| Merge request từ branch nội bộ | Vẫn có thể chứa thay đổi chưa review | Áp dụng chính sách non-protected; không suy ra đáng tin cậy chỉ vì cùng project |
| Tag phát hành được bảo vệ | Được kiểm soát theo protected tag policy | Dùng cache protected và xác minh ref/tag đúng quy trình phát hành |

Predefined variable `CI_COMMIT_REF_PROTECTED` cho biết ref hiện tại có được bảo vệ hay không. Có thể dùng nó trong `rules` để phân nhánh cấu hình job. Tuy nhiên, cần kiểm tra loại pipeline, ref và phiên bản GitLab thực tế; đừng suy luận trạng thái bảo vệ chỉ từ `CI_PIPELINE_SOURCE` hoặc việc pipeline đến từ cùng project.

```yaml
show-ref-trust:
  script:
    - echo "Ref: $CI_COMMIT_REF_NAME"
    - echo "Protected: $CI_COMMIT_REF_PROTECTED"
    - echo "Pipeline source: $CI_PIPELINE_SOURCE"
```

Ví dụ chỉ in metadata không nhạy cảm. Không in toàn bộ environment để kiểm tra nguồn pipeline vì môi trường có thể chứa secrets.

## 4. Thiết kế cache key không dùng chung ngoài ý muốn

Cache key xác định vùng dữ liệu được khôi phục và ghi. Key quá rộng khiến nhiều branch hoặc loại job dùng chung cache; key quá hẹp làm giảm khả năng tái sử dụng và tăng dung lượng cache.

Một key nên cân nhắc các thành phần:

- Tên loại dependency hoặc công cụ, ví dụ `npm`, `pip`, `maven`.
- Lockfile hoặc file mô tả dependency, để cache đổi khi dependency thay đổi.
- Ref/branch nếu cần tách dữ liệu giữa các branch không cùng mức tin cậy.
- Hệ điều hành, kiến trúc hoặc runtime nếu dữ liệu cache không tương thích chéo môi trường.
- Mức tin cậy của producer/consumer nếu cấu hình và phiên bản GitLab yêu cầu tách thủ công.

Ví dụ cache npm theo lockfile và ref:

```yaml
cache:
  key:
    prefix: "npm-$CI_COMMIT_REF_SLUG"
    files:
      - package-lock.json
  paths:
    - .npm/
  policy: pull-push
```

`prefix` phân tách cache theo ref; `files` thêm checksum của lockfile vào key. Khi lockfile thay đổi, key mới được tạo và cache cũ không còn được khôi phục bằng key đó. Nếu tính năng protected/non-protected cache separation được bật, GitLab còn áp dụng hậu tố phân tách theo trạng thái bảo vệ.

### Không dùng fallback key bắc cầu giữa hai vùng tin cậy

`fallback_keys` cho phép Runner thử các cache key dự phòng khi key chính không có. Đây là cách hữu ích để tái sử dụng dependency cache từ một lần chạy trước, nhưng có thể vô tình mở đường chia sẻ giữa branch hoặc nhóm tin cậy nếu fallback key quá chung.

Ví dụ không nên dùng một fallback chung như `npm-default` cho cả pipeline protected và untrusted nếu cơ chế tách cache không được xác nhận:

```yaml
cache:
  key: "npm-$CI_COMMIT_REF_SLUG"
  fallback_keys:
    - npm-default
  paths:
    - .npm/
```

Hãy thiết kế fallback trong cùng trust domain. Nếu cần fallback chung, xác minh GitLab có áp dụng suffix protected/non-protected cho fallback key trong phiên bản đang dùng và bảo đảm cache nguồn chỉ được ghi bởi job phù hợp. Khi không chắc, bỏ fallback thay vì tạo một đường chia sẻ không kiểm soát.

### Tránh cache key cố định cho mọi thứ

Key như `cache`, `dependencies` hoặc `build` có thể khiến nhiều job không tương thích ghi đè lẫn nhau. Dùng prefix mô tả công cụ và runtime, thêm lockfile và ref khi cần. Tránh đặt cache chứa kết quả build có thể thực thi chung với cache dependency.

## 5. Kiểm soát quyền đọc và ghi bằng cache policy

`cache:policy` quyết định job có khôi phục cache, upload cache hay cả hai:

| Policy | Hành vi | Trường hợp sử dụng |
| --- | --- | --- |
| `pull` | Chỉ tải cache, không upload cache mới | Job test hoặc job tiêu thụ không nên thay đổi cache dùng chung |
| `push` | Chỉ upload cache, không khôi phục cache cũ | Job tạo cache mới theo quy trình riêng, không cần dữ liệu cũ |
| `pull-push` | Tải cache đầu vào và upload cache sau job | Job producer đáng tin cậy quản lý cache trong cùng trust domain |

Mặc định thường là `pull-push`. Nếu mọi job đều dùng `pull-push` cùng key, nhiều job có thể upload đồng thời và ghi đè cache của nhau. Với dữ liệu dependency, thường nên có một job producer được chọn rõ ràng dùng `pull-push`, còn các job khác dùng `pull`.

Ví dụ:

```yaml
stages:
  - prepare
  - test

prepare-dependencies:
  stage: prepare
  rules:
    - if: '$CI_COMMIT_REF_PROTECTED == "true"'
  cache:
    key:
      prefix: "npm-$CI_COMMIT_REF_SLUG"
      files:
        - package-lock.json
    paths:
      - .npm/
    policy: pull-push
  script:
    - npm ci --cache .npm

test-app:
  stage: test
  rules:
    - if: '$CI_COMMIT_REF_PROTECTED == "true"'
  cache:
    key:
      prefix: "npm-$CI_COMMIT_REF_SLUG"
      files:
        - package-lock.json
    paths:
      - .npm/
    policy: pull
  script:
    - npm ci --cache .npm
    - npm test
```

Đây là ví dụ cho nhánh protected: job chuẩn bị có quyền upload cache, job test chỉ đọc cache. `npm ci` vẫn cài đặt theo lockfile và có thể làm sạch `node_modules`; cache `.npm/` chỉ là dữ liệu tải package, không phải kết quả build đáng tin cậy. Với non-protected hoặc MR pipeline, cần quy tắc riêng theo chính sách tin cậy; không để job không tin cậy ghi vào key mà job protected sử dụng.

### Tắt cache cho job không tin cậy

Nếu job xử lý mã từ fork hoặc nguồn không tin cậy và không cần cache để đáp ứng thời gian chạy, có thể tắt cache ở job đó:

```yaml
untrusted-mr-check:
  cache: []
  script:
    - npm ci
    - npm test
```

Đây là lựa chọn đơn giản khi cách ly quan trọng hơn tốc độ. Nếu muốn cache riêng cho branch/MR không tin cậy, hãy dùng key tách biệt và chấp nhận nội dung cache trong vùng đó là không đáng tin cậy. Không cho job untrusted ghi vào cache protected hoặc cache dùng chung với job có quyền cao hơn.

## 6. Merge request, fork và cache poisoning

Pipeline merge request có thể chạy mã mới trước khi được merge. Với fork, người đóng góp có thể kiểm soát cả source code và `.gitlab-ci.yml` trong fork. Vì vậy, job từ fork không nên có quyền ghi vào cache được pipeline của project gốc hoặc protected branch sử dụng.

Các nguyên tắc cần áp dụng:

1. Giữ tách biệt protected và non-protected cache theo cài đặt GitLab.
2. Dùng cache key theo ref hoặc trust domain để tránh nhiều branch không liên quan ghi chung một vùng.
3. Không dùng fallback key chung có thể nối cache không tin cậy với cache phát hành.
4. Hạn chế job untrusted ở policy `pull` hoặc tắt cache; nếu chúng có quyền ghi, chỉ ghi vào vùng riêng của chính chúng.
5. Không cấp secrets cho pipeline từ fork chỉ vì job cần cài dependency.
6. Tách runner có quyền truy cập hạ tầng nhạy cảm khỏi runner chạy mã untrusted.
7. Không tin cậy binary/script lấy từ cache nếu chưa xác minh nguồn và tính toàn vẹn.

Không phải mọi merge request đều là fork và không phải mọi branch nội bộ đều có cùng mức rủi ro. Chính sách cần dựa trên ai có quyền thay đổi mã, pipeline chạy trên ref nào, runner nào thực thi và cache backend nào được chia sẻ.

## 7. Backend cache và phạm vi chia sẻ

Runner có thể lưu cache cục bộ trên máy hoặc dùng distributed cache backend như object storage. Cách lưu trữ ảnh hưởng đến việc job khác có thể khôi phục cache hay không:

- Cache cục bộ phụ thuộc job chạy lại trên runner có cùng vùng cache và cấu hình tương thích.
- Distributed cache cho phép nhiều runner truy cập cùng cache object thông qua backend được cấu hình.
- Shared runner hoặc runner dùng chung backend có thể làm tăng số project/job cùng tương tác với cache nếu key và quyền được cấu hình không phù hợp.

Cache key là định danh logic của object, không phải quyền truy cập. Việc ai có thể đọc/ghi backend còn phụ thuộc cấu hình Runner, project, credentials và hạ tầng object storage. Không chia sẻ credential backend cho job; chỉ Runner nên có quyền truy cập cache storage theo thiết kế vận hành.

Với dữ liệu nhạy cảm hoặc pipeline có mức tin cậy khác nhau, hãy cân nhắc backend/runner riêng hoặc chính sách cache riêng. Kiểm tra cấu hình `config.toml`, cache adapter và quyền bucket mà không in access key hoặc secret ra log.

## 8. Dọn cache và điều tra dấu hiệu bị đầu độc

Khi cache bị hỏng, chứa dữ liệu cũ hoặc nghi bị đầu độc, có thể cần vô hiệu hóa cache hiện tại và tạo key mới. Trong GitLab, thao tác **Clear runner caches** của project thường tạo chỉ số cache mới để những lần chạy tiếp theo dùng key đã được cập nhật. Cache object cũ có thể vẫn còn trong backend cho đến khi lifecycle/retention của storage xóa chúng.

Quy trình xử lý:

1. Xác định project, ref, job và cache key bị ảnh hưởng.
2. Tạm ngăn job không tin cậy tiếp tục upload vào vùng cache đang điều tra.
3. Clear cache hoặc đổi key có kiểm soát để job mới không khôi phục object đáng ngờ.
4. Kiểm tra log producer, thời điểm upload, runner và pipeline đã ghi cache.
5. Xóa object cũ trong backend theo quy trình quản trị nếu cần; không chỉ đổi key rồi cho rằng dữ liệu cũ đã bị xóa vật lý.
6. Chạy lại dependency installation từ lockfile và nguồn package tin cậy.
7. Xác minh build/test và theo dõi xem cache mới có bị ghi nội dung bất thường hay không.

Cache poisoning có thể làm thay đổi dependency hoặc công cụ được thực thi. Nếu có bằng chứng nội dung độc hại đã chạy trong job, hãy xử lý như một sự cố bảo mật: đánh giá secrets mà job có thể truy cập, runner/host bị ảnh hưởng và các artifact/image được tạo ra trong thời gian đó.

## 9. Chẩn đoán lỗi cache và chia sẻ ngoài ý muốn

| Hiện tượng | Nguyên nhân có thể | Hướng kiểm tra |
| --- | --- | --- |
| Protected branch không khôi phục cache đã tạo | Cache separation thêm suffix; key, lockfile hoặc index khác | Kiểm tra key hiệu lực, protected status và lần clear cache gần nhất |
| Non-protected job khôi phục cache không mong muốn | Tính năng tách cache tắt hoặc key/fallback quá rộng | Kiểm tra project setting, fallback keys và prefix |
| Cache miss sau khi đổi lockfile | Key dựa trên checksum lockfile nên đã thay đổi | Đây là hành vi dự kiến; job tạo cache mới theo lockfile hiện tại |
| Cache thay đổi bất thường giữa các lần chạy | Nhiều job cùng upload `pull-push` hoặc pipeline không tin cậy ghi cùng key | Kiểm tra producer, policy, ref và thời điểm upload |
| Cache không xuất hiện trên runner khác | Đang dùng local cache hoặc distributed backend không hoạt động | Kiểm tra executor, runner config, cache adapter và object storage |
| Job test nhận package hoặc binary lạ | Cache chứa dữ liệu có thể thực thi hoặc dependency không được xác minh | Clear/rotate key, cài lại từ lockfile và kiểm tra nguồn package |
| Clear cache nhưng object cũ vẫn còn | Clear tạo index/key mới; backend retention chưa xóa object cũ | Kiểm tra lifecycle policy và quy trình xóa object storage |

Khi debug, có thể in key không nhạy cảm để so sánh:

```yaml
inspect-cache-context:
  script:
    - echo "Ref: $CI_COMMIT_REF_NAME"
    - echo "Protected ref: $CI_COMMIT_REF_PROTECTED"
    - echo "Pipeline source: $CI_PIPELINE_SOURCE"
    - echo "Cache prefix: npm-$CI_COMMIT_REF_SLUG"
```

GitLab/Runner có thể thêm hậu tố hoặc chỉ số vào key hiệu lực. Log Runner thường cung cấp thông tin cache key và thao tác restore/upload. Không in credential backend, token hoặc nội dung cache nhạy cảm trong quá trình điều tra.

## 10. Mẫu chính sách cache theo trust domain

Một chính sách thực tế có thể chia thành ba nhóm:

| Nhóm job | Cache | Quyền ghi | Lý do |
| --- | --- | --- | --- |
| Job trên protected branch/tag | Cache protected, key theo lockfile và ref/toolchain | Một producer được chọn dùng `pull-push`; job khác `pull` | Tái sử dụng trong vùng tin cậy và hạn chế ghi đè |
| Job trên branch nội bộ chưa bảo vệ | Cache non-protected riêng theo ref | Có thể cho producer cùng ref ghi nếu chấp nhận mức tin cậy | Không dùng chung với cache phát hành |
| Job từ fork hoặc mã không tin cậy | Không cache hoặc cache riêng, key tách biệt | Tốt nhất không ghi cache dùng chung; nếu ghi thì chỉ trong vùng riêng | Giảm nguy cơ cache poisoning vào pipeline đáng tin cậy |

Ví dụ cấu hình tách job theo trạng thái protected:

```yaml
trusted-check:
  rules:
    - if: '$CI_COMMIT_REF_PROTECTED == "true"'
  cache:
    key:
      prefix: "npm-$CI_COMMIT_REF_SLUG"
      files:
        - package-lock.json
    paths:
      - .npm/
    policy: pull-push
  script:
    - npm ci --cache .npm
    - npm test

untrusted-check:
  rules:
    - if: '$CI_COMMIT_REF_PROTECTED != "true"'
  cache: []
  script:
    - npm ci
    - npm test
```

Ví dụ minh họa chính sách đơn giản: job trên protected ref dùng cache theo ref và lockfile; job không protected không dùng cache. Trong pipeline thực tế, có thể cần bổ sung điều kiện cho pipeline source, tag, merge request hoặc loại runner. Hãy kiểm tra giá trị biến trong từng loại pipeline trước khi áp dụng quy tắc, đồng thời giữ các kiểm soát protected branch và quyền runner ở cấp project.

## 11. Checklist trước khi bật cache cho pipeline

- Xác định dữ liệu nào có thể tái tạo và thật sự giúp giảm thời gian chạy.
- Không cache secrets, credential files, home directory hoặc toàn bộ workspace.
- Xác nhận tùy chọn tách cache protected/non-protected được bật và hoạt động đúng với GitLab/Runner đang dùng.
- Thiết kế key có prefix rõ ràng, lockfile và ref/trust domain khi cần.
- Kiểm tra mọi `fallback_keys`; không để fallback bắc cầu giữa protected và untrusted.
- Chọn `pull`, `push` hoặc `pull-push` theo vai trò producer/consumer.
- Giới hạn job untrusted không được ghi vào cache mà job có quyền cao hơn sử dụng.
- Xác minh runner/backend cache không chia sẻ ngoài phạm vi dự kiến.
- Có quy trình clear/rotate key và điều tra cache poisoning.
- Dùng artifact hoặc registry cho đầu ra cần tính đúng đắn và truy vết theo commit.

Phân tách cache theo mức độ tin cậy giúp pipeline tận dụng dữ liệu đã tải mà không để mã chưa được tin cậy tác động đến job phát hành. Khi key, fallback, policy và backend được thiết kế rõ ràng, cache trở thành tối ưu hiệu năng có kiểm soát thay vì một kênh truyền dữ liệu ngoài ý muốn giữa các pipeline.
