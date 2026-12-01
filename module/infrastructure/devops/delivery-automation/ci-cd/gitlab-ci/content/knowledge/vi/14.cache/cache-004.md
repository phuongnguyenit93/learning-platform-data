# Fallback key và cách ứng xử khi không tìm thấy cache

Bài học thuộc chương **Cache** của module **DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI**. Module hướng dẫn thiết kế pipeline GitLab CI/CD bằng .gitlab-ci.yml, từ job, stage, rule và runner đến build, kiểm thử, đóng gói và triển khai. Người học cũng thực hành quản lý artifact, cache, secrets, merge request và môi trường phát hành để tự động hóa quy trình giao phần mềm an toàn.

Cache giúp job tái sử dụng dữ liệu đã tải hoặc tạo ở lần chạy trước, chẳng hạn gói phụ thuộc và dữ liệu trung gian của công cụ build. Tuy nhiên, cache có thể chưa tồn tại, không dùng chung được giữa các Runner hoặc đã bị thay đổi sau khi dependency cập nhật. Nếu job chỉ tìm một khóa cache duy nhất, lần chạy đầu tiên trên branch mới thường phải tải lại toàn bộ dependency.

GitLab hỗ trợ **fallback key** để job thử khôi phục cache từ những khóa dự phòng khi khóa chính không tìm thấy. Bài học này giải thích thứ tự tìm kiếm, cách chọn khóa dự phòng theo branch và cách job tiếp tục khi tất cả cache đều vắng mặt.

Sau bài học, bạn có thể:

- Giải thích cache key chính, `fallback_keys` và global fallback key.
- Mô tả thứ tự GitLab tìm cache và điều kiện dừng khi đã tìm thấy một cache.
- Thiết kế chuỗi khóa dự phòng từ branch hiện tại đến default branch và cache dùng chung.
- Phân biệt cache miss với lỗi thực thi job.
- Hiểu cách `policy`, `when` và cơ chế tách cache protected/non-protected ảnh hưởng đến fallback.
- Chẩn đoán trường hợp fallback không được tìm thấy hoặc cache được khôi phục nhưng không còn phù hợp.

## 1. Cache miss là tình huống bình thường

Cache là tối ưu hiệu năng, không phải dữ liệu bắt buộc để job hoàn thành. Một job cần cài dependency phải có khả năng tải hoặc tạo lại dependency khi không có cache.

Một cache miss xảy ra khi Runner không tìm được archive tương ứng với cache key cần khôi phục. Các nguyên nhân thường gặp:

- Đây là lần đầu job hoặc branch dùng khóa cache đó.
- Cache đã bị xóa thủ công hoặc đổi key.
- Job chạy trên Runner khác và cache cục bộ không được chia sẻ.
- Cache backend hoặc distributed cache tạm thời không khả dụng. Trường hợp này có thể tạo lỗi truy cập hoặc truyền archive trong log, không chỉ là cache miss bình thường.
- Cache key thực tế khác dự kiến do biến, suffix bảo vệ hoặc index sau khi clear cache.
- Cache của nhánh khác tồn tại nhưng không được phép chia sẻ do chính sách protected branch.

Khi cache không có, GitLab Runner vẫn chạy job. Lệnh cài dependency hoặc build trong script phải tự tạo lại dữ liệu cần thiết. Với cấu hình upload cache phù hợp, Runner có thể lưu dữ liệu mới sau khi job kết thúc để lần chạy sau sử dụng.

Đừng thiết kế job phụ thuộc vào việc cache chắc chắn tồn tại. Nếu một file là đầu ra bắt buộc để job tiếp theo dùng trong cùng pipeline, hãy cân nhắc artifacts và needs/dependencies; cache phù hợp hơn cho dữ liệu có thể tái tạo.

## 2. Thứ tự tìm kiếm cache

GitLab có ba lớp khóa khôi phục:

1. **Cache key chính**: giá trị trong cache:key.
2. **Per-cache fallback keys**: danh sách cache:fallback_keys, được thử theo đúng thứ tự khai báo.
3. **Global fallback key**: khóa được đặt trong biến CACHE_FALLBACK_KEY.

GitLab dừng tìm kiếm ngay khi khôi phục thành công một cache. Các khóa còn lại không được thử cho cache entry đó.

~~~mermaid
flowchart TD
    A[Job bắt đầu khôi phục cache] --> B{Tìm thấy cache:key?}
    B -->|Có| H[Giải nén cache và tiếp tục job]
    B -->|Không| C{Còn fallback_keys?}
    C -->|Có| D[Thử fallback key kế tiếp]
    D --> E{Tìm thấy cache?}
    E -->|Có| H
    E -->|Không| C
    C -->|Không| F{Có CACHE_FALLBACK_KEY?}
    F -->|Có| G[Thử global fallback key]
    G --> I{Tìm thấy cache?}
    I -->|Có| H
    I -->|Không| J[Chạy job không có cache]
    F -->|Không| J
~~~

Mỗi cache entry hỗ trợ tối đa **5 fallback keys**. Các fallback key được tìm tuần tự, vì vậy hãy đặt khóa phù hợp nhất ở đầu danh sách và khóa tổng quát hơn ở cuối.

Ví dụ, branch feature có thể tìm theo thứ tự:

| Thứ tự | Cache key | Mục đích |
|---:|---|---|
| 1 | npm-feature-login | Cache riêng của branch hiện tại. |
| 2 | npm-main | Cache gần nhất từ default branch. |
| 3 | npm-seed | Cache dùng chung làm điểm khởi đầu. |
| 4 | CACHE_FALLBACK_KEY (nếu khai báo) | Cache dự phòng toàn cục của dự án. |

Nếu npm-main có cache, GitLab dừng ở bước 2. Nó không ghép nội dung của npm-feature-login, npm-main và npm-seed với nhau; chỉ một archive đầu tiên tìm thấy được khôi phục.

## 3. Khai báo fallback keys cho từng cache

fallback_keys nằm bên trong một cache entry, cùng cấp với key, paths và policy. Ví dụ:

~~~yaml
dependencies:
  stage: build
  image: node:22
  cache:
    key: "npm-$CI_COMMIT_REF_SLUG"
    fallback_keys:
      - "npm-$CI_DEFAULT_BRANCH"
      - "npm-seed"
    paths:
      - .npm/
    policy: pull-push
  script:
    - npm ci --cache .npm --prefer-offline
    - npm run build
~~~

Trong ví dụ:

- Cache chính có tên theo branch hiện tại, chẳng hạn npm-feature-login.
- Nếu không có cache của branch, Runner thử npm-main khi default branch là main.
- Nếu cache default branch cũng chưa có, Runner thử npm-seed.
- Nếu không tìm thấy cache nào, npm ci vẫn tải các gói cần thiết theo package-lock.json.

Đường dẫn .npm/ chứa cache tải gói của npm. npm ci vẫn tuân thủ lockfile và kiểm tra dependency theo manifest; cache giúp giảm tải lại các gói đã có. Không nên xem thư mục cache là nguồn xác thực cho phiên bản dependency.

### Chọn fallback key theo mức độ tương thích

Fallback cache cần có nội dung phù hợp với job đang chạy. Một thứ tự hợp lý thường là:

1. Cache của branch hiện tại.
2. Cache của default branch trong cùng dự án.
3. Cache khởi tạo hoặc cache dùng chung có cùng runtime/toolchain.

Ví dụ, cache chứa package đã tải cho Node.js 22 không nên dùng làm cache chung cho job Node.js 18 nếu định dạng hoặc nội dung cache phụ thuộc phiên bản runtime. Có thể đưa tên runtime hoặc hệ điều hành vào tiền tố key:

~~~yaml
cache:
  key: "npm-node22-$CI_COMMIT_REF_SLUG"
  fallback_keys:
    - "npm-node22-$CI_DEFAULT_BRANCH"
    - "npm-node22-seed"
  paths:
    - .npm/
~~~

Không nên đặt một fallback quá rộng chỉ để tăng tỷ lệ cache hit. Cache sai phiên bản hoặc sai kiến trúc có thể làm job chậm hơn, lỗi khó đoán hoặc sử dụng dữ liệu không phù hợp.

## 4. Global fallback key bằng CACHE_FALLBACK_KEY

Nếu nhiều cache entry trong dự án cùng cần một khóa dự phòng chung, có thể đặt biến CACHE_FALLBACK_KEY. Đây là global fallback key được Runner thử sau cache key chính và các fallback_keys riêng của cache entry.

~~~yaml
variables:
  CACHE_FALLBACK_KEY: "shared-dependencies-node22"

install_dependencies:
  image: node:22
  cache:
    key: "npm-$CI_COMMIT_REF_SLUG"
    fallback_keys:
      - "npm-$CI_DEFAULT_BRANCH"
    paths:
      - .npm/
  script:
    - npm ci --cache .npm --prefer-offline
~~~

Với ví dụ trên, Runner tìm cache theo thứ tự:

1. npm-$CI_COMMIT_REF_SLUG.
2. npm-$CI_DEFAULT_BRANCH.
3. shared-dependencies-node22.

Global fallback key không được khai báo trong cache:fallback_keys; nó được cung cấp qua biến CACHE_FALLBACK_KEY. Nếu một job khai báo nhiều cache entry và một entry không tìm thấy cache, global fallback có thể được tải cho mỗi entry bị miss. Vì vậy, không nên dùng global fallback như một archive lớn chứa mọi loại dependency.

### Khi nào nên dùng fallback riêng và global fallback?

| Cơ chế | Phạm vi | Trường hợp phù hợp |
|---|---|---|
| fallback_keys | Một cache entry | Cache branch có thứ tự dự phòng riêng, ví dụ branch → default branch → seed. |
| CACHE_FALLBACK_KEY | Khóa dự phòng toàn cục của job/dự án | Nhiều cache entry có thể dùng một cache nền tương thích. |

Nếu chỉ có một cache entry hoặc các cache có vòng đời khác nhau, fallback riêng thường dễ hiểu và dễ kiểm soát hơn. Global fallback tiện cho cache dùng chung nhưng cần chú ý phạm vi chia sẻ và tính tương thích.

## 5. Điều gì xảy ra sau khi tìm được fallback?

Fallback key chỉ điều khiển **khôi phục cache**. Nó không thay đổi cache key chính của job.

Với policy: pull-push (mặc định):

- Khi job bắt đầu, Runner thử cache key chính rồi các khóa dự phòng.
- Nếu tìm thấy fallback, Runner tải và giải nén archive đó vào workspace.
- Script chạy với dữ liệu đã khôi phục và có thể bổ sung hoặc cập nhật cache.
- Khi job kết thúc thành công, Runner lưu cache theo **cache key chính** của job, không ghi đè khóa fallback đã dùng để đọc.

Điều này giúp branch mới có thể khởi đầu từ cache default branch rồi dần tạo cache riêng.

~~~yaml
test:
  stage: test
  image: python:3.12
  cache:
    key: "pip-$CI_COMMIT_REF_SLUG"
    fallback_keys:
      - "pip-$CI_DEFAULT_BRANCH"
      - "pip-seed"
    paths:
      - .cache/pip/
    policy: pull-push
  script:
    - python -m pip install --cache-dir .cache/pip -r requirements.txt
    - pytest
~~~

Nếu branch feature-x không có cache riêng nhưng khôi phục được pip-main, sau khi job thành công Runner lưu dữ liệu mới theo pip-feature-x. Các lần chạy sau của branch có thể sử dụng cache riêng đó.

### policy ảnh hưởng đến fallback

| cache:policy | Khôi phục cache khi job bắt đầu | Lưu cache khi job kết thúc |
|---|---|---|
| pull-push (mặc định) | Có; thử key chính và fallback. | Có, theo key chính nếu điều kiện lưu cho phép. |
| pull | Có; thử key chính và fallback. | Không. |
| push | Không tải cache; không có bước tìm fallback để khôi phục. | Có, theo key chính nếu điều kiện lưu cho phép. |

Nếu job chỉ cần dùng cache mà không nên cập nhật archive dùng chung, đặt policy: pull. Nếu job chuyên tạo cache, dùng policy: push. Đối với job có nhiều consumer chạy song song, một job chuẩn bị cache có thể dùng pull-push hoặc push, còn các job consumer dùng pull để tránh ghi đè lẫn nhau.

### when quyết định thời điểm lưu cache

cache:when điều khiển việc upload cache dựa trên trạng thái job:

- on_success là mặc định: chỉ lưu cache khi job thành công.
- on_failure: chỉ lưu cache khi job thất bại.
- always: lưu cache dù job thành công hay thất bại.

when không thay đổi thứ tự tìm fallback lúc job bắt đầu. Ví dụ, policy: pull vẫn khôi phục fallback nhưng không upload cache; when: always không khiến một job có policy: pull bắt đầu upload.

Chỉ dùng on_failure hoặc always khi dữ liệu cache vẫn an toàn và nhất quán sau lỗi. Nếu job thất bại giữa lúc cập nhật dependency, việc lưu trạng thái dở dang có thể khiến lần chạy tiếp theo phải xử lý thêm lỗi.

## 6. Khi không tìm thấy cache nào

Nếu cache key chính, mọi fallback key và global fallback key đều không có archive, Runner tiếp tục thực thi job mà không khôi phục cache. Đây không phải lỗi cấu hình pipeline và cũng không tự làm job thất bại.

Job phải có bước tạo lại dữ liệu:

~~~yaml
install:
  stage: build
  image: node:22
  cache:
    key: "npm-$CI_COMMIT_REF_SLUG"
    fallback_keys:
      - "npm-$CI_DEFAULT_BRANCH"
      - "npm-seed"
    paths:
      - .npm/
    policy: pull-push
  script:
    - npm ci --cache .npm --prefer-offline
    - npm run build
~~~

Khi không có cache, npm ci tải các package theo lockfile. Nếu job thành công, Runner có thể upload thư mục .npm/ dưới key npm-$CI_COMMIT_REF_SLUG. Lần sau cùng branch có thể dùng cache vừa tạo.

Để ứng xử đúng khi cache miss:

- Giữ lệnh cài đặt hoặc tạo dependency trong script; không bỏ qua chỉ vì kỳ vọng cache có sẵn.
- Pin phiên bản dependency bằng lockfile hoặc file khóa tương ứng.
- Không để cache chứa đầu ra bắt buộc duy nhất của một job.
- Quan sát log khôi phục cache để phân biệt cache miss bình thường với lỗi truy cập backend.
- Chấp nhận lần chạy đầu tiên chậm hơn; mục tiêu của fallback là giảm chi phí các lần chạy tiếp theo.

## 7. Protected và non-protected cache ảnh hưởng đến fallback

GitLab có thể tách cache giữa branch/tag được bảo vệ và không được bảo vệ. Khi tùy chọn **Use separate caches for protected branches** được bật, GitLab thêm hậu tố tương ứng vào cache key và các per-cache fallback keys:

- -protected cho nhóm cache được bảo vệ.
- -non_protected cho nhóm cache không được bảo vệ.

Do đó, npm-main mà bạn thấy trong cấu hình có thể được lưu dưới một tên nội bộ có hậu tố bảo vệ. Một job từ branch không được bảo vệ có thể không tìm thấy cache của branch được bảo vệ dù phần tên key trước hậu tố giống nhau.

Global fallback key là ngoại lệ: GitLab không thêm suffix protected/non-protected vào global fallback key. Vì vậy, global fallback có thể được dùng chung qua ranh giới bảo vệ nếu cấu hình và quyền truy cập cho phép. Chỉ đặt dữ liệu không nhạy cảm và tương thích vào cache toàn cục; không dùng nó để chia sẻ credential, file cấu hình bí mật hoặc dữ liệu có quyền truy cập hạn chế.

Không bật cache:unprotect: true chỉ để khắc phục cache miss. Tùy chọn này cho phép cache được chia sẻ giữa protected và unprotected branches; người không có quyền vào protected branch có thể đọc và ghi cache key dùng cho protected branch. Chỉ cân nhắc khi mọi người có quyền Developer trong dự án đều được tin cậy và nội dung cache không tạo rủi ro bảo mật.

## 8. Cache fallback và việc xóa cache

Khi xóa cache thủ công từ GitLab UI, GitLab tăng index nội bộ của cache. Các per-cache fallback keys được xử lý tương tự cache key và cũng có thể được thêm index. Vì vậy, sau khi clear cache, một fallback key có cùng tên trong YAML có thể được tìm dưới tên nội bộ mới.

Có hai cách làm mới cache:

1. **Đổi cache key:** thêm phiên bản vào key, ví dụ npm-v2-$CI_COMMIT_REF_SLUG. Cách này tạo namespace cache mới và có thể giữ cache cũ cho đến khi hệ thống lưu trữ dọn dẹp.
2. **Clear cache thủ công:** dùng thao tác Clear runner caches trong trang Build > Pipelines. Lần chạy sau sử dụng index mới.

Khi thay key, hãy cập nhật cả fallback keys nếu chúng cũng cần chuyển sang namespace mới. Nếu chỉ đổi key chính nhưng fallback vẫn trỏ đến cache cũ, job có thể tiếp tục khôi phục dữ liệu cũ ngoài dự kiến.

Đừng clear cache chỉ vì một job thất bại. Trước tiên, xác định cache có thật sự hỏng hay lỗi đến từ script, lockfile, toolchain hoặc cấu hình Runner. Nếu dependency không được pin, clear cache có thể khiến lần cài mới lấy phiên bản upstream khác và làm kết quả pipeline thay đổi.

## 9. Thiết kế fallback key an toàn và hiệu quả

Một chiến lược tốt cân bằng giữa khả năng cache hit, độ tương thích và ranh giới bảo mật.

### Chọn nội dung phù hợp để cache

Nên cache:

- Thư mục package manager tải về như .npm/, .cache/pip/ hoặc vendor/bundle/.
- Dependency đã tải có thể xác minh lại bằng lockfile hoặc metadata của package manager.
- Dữ liệu build trung gian có thể tái tạo và tương thích với runtime/kiến trúc đang chạy.

Không nên cache:

- Access token, mật khẩu, private key hoặc file chứa secret.
- Artifact phát hành cần lưu trữ hoặc chuyển giao chính xác giữa các job.
- Dữ liệu đầu ra bắt buộc mà job sau không thể tự tạo lại.
- Thư mục có thể chứa dữ liệu của nhiều dự án hoặc nhiều mức tin cậy.

### Thiết kế chuỗi fallback

Ví dụ chiến lược cho dự án Node.js:

~~~yaml
default:
  cache:
    key: "npm-node22-$CI_COMMIT_REF_SLUG"
    fallback_keys:
      - "npm-node22-$CI_DEFAULT_BRANCH"
      - "npm-node22-seed"
    paths:
      - .npm/
    policy: pull-push

stages:
  - build
  - test

install_dependencies:
  stage: build
  image: node:22
  script:
    - npm ci --cache .npm --prefer-offline
    - npm run build

unit_tests:
  stage: test
  image: node:22
  cache:
    key: "npm-node22-$CI_COMMIT_REF_SLUG"
    fallback_keys:
      - "npm-node22-$CI_DEFAULT_BRANCH"
      - "npm-node22-seed"
    paths:
      - .npm/
    policy: pull
  script:
    - npm ci --cache .npm --prefer-offline
    - npm test
~~~

Ở đây, job cài dependency có thể cập nhật cache của branch. Job kiểm thử chỉ tải cache và không upload, giúp các job chạy song song tránh tranh chấp ghi cùng archive. Cả hai job đều có thể dùng cache từ default branch hoặc seed khi cache riêng chưa có.

Trong cấu hình thực tế, có thể dùng YAML anchors để tái sử dụng cache definition và ghi đè riêng policy cho từng job. Lưu ý, default:cache không tự merge với cache khai báo ở cấp job: nếu job có cache riêng, cấu hình cache mặc định bị thay thế. Vì vậy, hãy kế thừa bằng YAML anchor hoặc lặp lại đầy đủ các trường cần thiết.

### Đảm bảo fallback không che lỗi dependency

Fallback cache chỉ nên giúp package manager làm việc nhanh hơn. Hãy để package manager xác minh dependency bằng lockfile, checksum hoặc metadata phù hợp. Với binary cache, đưa hệ điều hành, kiến trúc CPU, phiên bản compiler và runtime vào key khi các yếu tố đó ảnh hưởng đến tính tương thích.

Nếu fallback làm job bắt đầu nhanh hơn nhưng thường xuyên phải tải lại hoặc sửa cache, hãy xem lại chiến lược key. Khóa quá chi tiết gây nhiều cache miss; khóa quá rộng khiến cache không tương thích và khó truy nguyên.

## 10. Chẩn đoán khi fallback không hoạt động

| Dấu hiệu | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| Cache key chính miss và không có fallback hit. | Chưa có archive hoặc tên fallback không đúng. | Đối chiếu key đã mở rộng từ biến và log Runner. |
| Fallback default branch không được tìm thấy từ feature branch. | Suffix -protected/-non_protected khiến tên nội bộ khác nhau. | Kiểm tra tùy chọn tách cache protected branches và trạng thái ref. |
| Cache có trên một Runner nhưng Runner khác không khôi phục được. | Cache chỉ lưu cục bộ, không có shared/distributed cache. | Dùng một Runner chung, shared storage hoặc distributed cache phù hợp. |
| Sau khi clear cache, fallback cũ không còn được tìm thấy. | Index cache nội bộ đã tăng. | Kiểm tra log key sau clear; xác nhận các fallback keys được xử lý với index mới. |
| Cache hit nhưng dependency vẫn phải tải lại. | Cache chứa package khác phiên bản, thiếu file hoặc package manager không thể tái sử dụng. | Kiểm tra lockfile, runtime, cache path và lệnh cài đặt. |
| Cache upload không xuất hiện sau job. | policy: pull, job thất bại với when: on_success, hoặc backend lưu cache gặp lỗi. | Kiểm tra policy, when và log phần upload cache. |
| Job tải global fallback nhiều lần. | Có nhiều cache entry bị miss; global fallback được thử cho từng entry. | Tách cache theo mục đích và tránh archive global quá lớn. |
| Job protected và non-protected không dùng chung cache. | Chính sách tách cache đang bật. | Giữ cách ly nếu cần; chỉ thay đổi chính sách khi đã đánh giá rủi ro. |
| Job chạy chậm dù có cache fallback. | Cache archive lớn, tải qua mạng chậm hoặc fallback không phù hợp. | Giảm paths, tối ưu runner/cache backend và điều chỉnh thứ tự fallback. |

Khi điều tra, đọc log theo thứ tự: cache key chính, từng fallback key, global fallback key, kết quả tải/giải nén và kết quả upload cuối job. Điều này cho biết job đã miss ở đâu và có thực sự không có cache hay cache backend không truy cập được.

## 11. Quy trình thiết kế và kiểm tra fallback

Khi thêm fallback cho một cache:

1. **Xác định cache chính:** đặt key riêng cho branch hoặc theo mục đích của job.
2. **Xác định mức tương thích:** liệt kê runtime, kiến trúc, package manager và lockfile ảnh hưởng đến nội dung cache.
3. **Chọn fallback:** ưu tiên cache gần nhất, sau đó default branch, rồi seed/cache chung tương thích.
4. **Giới hạn số khóa:** dùng tối đa 5 fallback keys và tránh khóa trùng nhau.
5. **Quyết định global fallback:** chỉ khai báo CACHE_FALLBACK_KEY khi nhiều cache entry thực sự có thể dùng chung archive đó.
6. **Chọn policy:** dùng pull-push cho job tạo/cập nhật cache, pull cho consumer và push cho job chỉ upload.
7. **Kiểm tra điều kiện lưu:** xác định cache:when có cần giữ cache khi job thất bại không.
8. **Kiểm tra ranh giới bảo vệ:** xác nhận fallback không mở đường chia sẻ dữ liệu giữa protected và unprotected refs ngoài chủ đích.
9. **Thử cache miss:** dùng key mới hoặc branch mới để xác nhận job vẫn cài dependency và hoàn tất.
10. **Thử fallback hit:** tạo cache default branch, chạy branch mới và kiểm tra log cho thấy fallback được khôi phục.
11. **Kiểm tra cache được ghi:** với pull-push, xác nhận cache mới được upload theo key chính của branch.

## 12. Tự kiểm tra

**Tình huống 1:** Cache key chính không tồn tại, fallback key đầu tiên có cache. GitLab có tiếp tục thử các fallback key phía sau không?

Đáp án: không. GitLab dừng tìm kiếm sau khi khôi phục thành công cache đầu tiên.

**Tình huống 2:** Không tìm thấy cache key chính, các fallback riêng và global fallback. Job có tự thất bại không?

Đáp án: không. Runner tiếp tục chạy job mà không có cache. Script phải tự tải hoặc tạo lại dữ liệu cần thiết.

**Tình huống 3:** Một branch mới khôi phục được cache từ default branch với policy: pull-push. Cache mới được upload dưới khóa nào?

Đáp án: dưới cache key chính của job, tức key dành cho branch mới. Fallback key được dùng để đọc dữ liệu ban đầu, không phải đích upload.

**Tình huống 4:** Job có policy: pull. Dù khai báo fallback_keys, Runner có tải cache dự phòng không?

Đáp án: có. pull cho phép khôi phục cache nhưng không upload cache sau khi job hoàn tất.

**Tình huống 5:** Vì sao global fallback key cần được xem xét riêng về bảo mật?

Đáp án: global fallback key không nhận suffix protected/non-protected như per-cache key khi bật tách cache. Nó có thể trở thành cache dùng chung qua ranh giới bảo vệ, vì vậy chỉ nên chứa dữ liệu không nhạy cảm và tương thích.

**Tình huống 6:** Một job tìm thấy fallback cache nhưng package manager vẫn tải dependency. Điều gì cần kiểm tra?

Đáp án: kiểm tra lockfile, phiên bản runtime/package manager, đường dẫn cache và liệu nội dung fallback có tương thích hay không. Cache chỉ là tối ưu; package manager vẫn phải xác minh dependency.

Fallback key giúp branch mới tận dụng cache sẵn có trong khi vẫn tạo cache riêng cho những lần chạy tiếp theo. Khi hiểu thứ tự tìm kiếm, chính sách upload và ranh giới protected cache, bạn có thể xử lý cache miss có chủ đích và giữ pipeline hoạt động ổn định ngay cả khi không có archive để khôi phục.

## Tài liệu tham khảo

- [Caching in GitLab CI/CD](https://docs.gitlab.com/ci/caching/)
- [GitLab CI/CD YAML syntax reference: cache](https://docs.gitlab.com/ci/yaml/#cache)
- [CI/CD caching examples](https://docs.gitlab.com/ci/caching/examples/)
