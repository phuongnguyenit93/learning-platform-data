# Đo hiệu quả cache thay vì mặc định cache càng lớn càng tốt

## Mục tiêu

Sau bài này, bạn có thể đo xem cache có thực sự rút ngắn thời gian pipeline hay không, xác định chi phí tải lên/tải xuống và chọn dữ liệu đáng cache. Bạn sẽ biết cách so sánh pipeline không cache với lần chạy cache lạnh và cache ấm, chọn cache key phù hợp, kiểm soát job ghi cache và quyết định khi nào nên bỏ cache.

Bài học thuộc module `DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI`, nơi bạn thực hành thiết kế pipeline GitLab CI/CD bằng `.gitlab-ci.yml`. Cache có thể giảm thời gian tải dependency hoặc tạo lại dữ liệu trung gian, nhưng mỗi cache cũng cần thời gian nén, tải, giải nén và lưu trữ. Cache lớn hơn có thể khiến job chậm hơn nếu chi phí truyền dữ liệu vượt phần thời gian tiết kiệm được.

## Cache tối ưu thời gian nào?

GitLab cache lưu các đường dẫn được khai báo trong `cache:paths` để job ở lần chạy sau có thể khôi phục dữ liệu. Cache thường phù hợp với dependency download hoặc dữ liệu trung gian có thể tạo lại, chẳng hạn npm package cache, pip cache hoặc Maven repository cục bộ.

Một job dùng cache có thể phát sinh các khoảng thời gian sau:

1. **Restore:** tìm cache theo key, tải archive về runner và giải nén.
2. **Work:** chạy lệnh cài dependency, build hoặc kiểm thử với dữ liệu đã khôi phục.
3. **Save:** đóng gói và tải cache mới lên nơi lưu trữ sau khi job hoàn tất theo policy.

Để đánh giá hiệu quả, cần tính cả ba phần. Nếu cache tiết kiệm 20 giây cài dependency nhưng mất 35 giây tải và giải nén archive, tổng job sẽ chậm hơn.

```mermaid
flowchart LR
    A[Restore cache] --> B[Chạy công việc]
    B --> C[Save cache]
    A --> D[Chi phí tải và giải nén]
    B --> E[Thời gian cài/build]
    C --> F[Chi phí nén và upload]
    D --> G[So sánh tổng thời gian]
    E --> G
    F --> G
```

Cache không phải nguồn dữ liệu chuẩn của dự án và không bảo đảm luôn tồn tại. Runner có thể không tìm thấy cache, cache có thể hết hạn hoặc job có thể chạy trên runner không chia sẻ cùng nơi lưu trữ. Pipeline phải vẫn chạy đúng khi cache rỗng.

## Phân biệt cache với artifact

Cache và artifact đều có thể lưu tệp, nhưng phục vụ mục đích khác nhau:

| Tiêu chí | Cache | Artifact |
| --- | --- | --- |
| Mục đích | Tăng tốc các lần chạy sau bằng cách tái sử dụng dữ liệu có thể tạo lại. | Lưu kết quả do job tạo ra để tải xuống, xem báo cáo hoặc chuyển cho job khác. |
| Độ tin cậy | Có thể không có hoặc bị thay thế; không nên phụ thuộc để bảo đảm tính đúng đắn. | Là đầu ra được GitLab lưu theo cấu hình và thời hạn của artifact. |
| Ví dụ | Package manager download cache, dependency cache. | Binary build, gói phát hành, JUnit report, file cần bàn giao cho deploy job. |
| Khai báo | `cache:paths`. | `artifacts:paths` hoặc `artifacts:reports`. |

Nếu job build tạo `dist/` mà job deploy bắt buộc phải nhận đúng đầu ra đó, hãy dùng artifact. Nếu job chỉ muốn tránh tải lại package từ registry, cache thư mục package manager là lựa chọn phù hợp hơn.

## Đo baseline trước khi thêm cache

Trước khi thay đổi pipeline, hãy đo một baseline không cache. Dùng cùng commit, image, runner, lock file, lệnh và điều kiện mạng để so sánh công bằng.

Ví dụ job cài dependency Node.js không dùng GitLab cache:

```yaml
install_without_cache:
  stage: test
  image: node:22-alpine
  cache: []
  script:
    - time npm ci --cache .npm --prefer-offline
```

`cache: []` tắt cache GitLab cho job. Lệnh npm vẫn dùng thư mục `.npm` trong workspace của job, nhưng thư mục này không được khôi phục hoặc lưu như GitLab cache. Khi đo baseline, chạy job riêng hoặc trong một pipeline thử nghiệm riêng để tránh hai job cạnh tranh CPU, mạng hoặc runner cùng lúc.

Ghi lại tổng thời gian job từ GitLab và thời gian của lệnh cài dependency. Dùng nhiều lần chạy để giảm ảnh hưởng của tải mạng nhất thời; median thường hữu ích hơn một lần chạy đơn lẻ. Ghi rõ runner, image, commit và trạng thái cache để có thể so sánh lại.

## Thêm cache có key gắn với lock file

Với npm, nên cân nhắc cache package download directory thay vì mặc định cache `node_modules/`. Lệnh `npm ci` tái tạo `node_modules` theo lock file và xóa thư mục cũ trước khi cài, vì vậy cache `node_modules` có thể bị xóa ngay khi job bắt đầu. Cache `.npm/` giúp npm tái sử dụng package đã tải mà vẫn cài đặt đúng theo `package-lock.json`.

```yaml
install_with_cache:
  stage: test
  image: node:22-alpine
  cache:
    key:
      prefix: "npm-linux-node22"
      files:
        - package-lock.json
    paths:
      - .npm/
    policy: pull-push
  script:
    - time npm ci --cache .npm --prefer-offline
```

Trong ví dụ:

- `cache:key:files` tạo key dựa trên nội dung `package-lock.json`. Khi dependency thay đổi và lock file đổi, key mới được sử dụng.
- `prefix` phân tách cache theo hệ điều hành hoặc runtime để tránh tái sử dụng dữ liệu không tương thích giữa môi trường khác nhau.
- `paths` chỉ lưu thư mục `.npm/` bên trong workspace của project.
- `pull-push` tải cache nếu có rồi upload cache được cập nhật sau job; đây là policy mặc định nếu không khai báo.

Đối với dự án dùng pnpm, pip hoặc Maven, hãy cache đúng thư mục download/repository của công cụ và đưa lock file hoặc file mô tả dependency vào key. Tránh tạo một key chung cho nhiều runtime hoặc hệ điều hành nếu dữ liệu cache không tương thích.

## Chọn cache key và phạm vi chia sẻ

Cache key quyết định job tìm và ghi cache nào. Key quá rộng có thể tái sử dụng dữ liệu không tương thích; key quá hẹp làm cache ít khi được dùng lại.

Những yếu tố nên cân nhắc:

- **Lock file:** đưa `package-lock.json`, `pnpm-lock.yaml`, `poetry.lock` hoặc file tương đương vào key để cache thay đổi khi dependency thay đổi.
- **Runtime và hệ điều hành:** thêm prefix như `linux-node22` hoặc `python312-linux` khi cache phụ thuộc môi trường.
- **Branch hoặc nhóm job:** chỉ đưa branch vào key nếu cần cô lập cache theo branch. Nếu mọi branch có thể chia sẻ package download cache an toàn, key chung có thể tăng hit rate.
- **Mức độ tin cậy:** không chia sẻ cache có dữ liệu nhạy cảm giữa job hoặc project có quyền truy cập khác nhau.
- **Tính tương thích:** cache compiler output hoặc binary phụ thuộc kiến trúc, toolchain và flags cần key chặt hơn cache package download.

GitLab có thể thêm hậu tố phân tách cache của ref được bảo vệ và không được bảo vệ theo cấu hình project. Hãy kiểm tra hành vi của phiên bản GitLab đang dùng khi thiết kế cache giữa protected và unprotected branches; không dùng cache như nơi lưu secrets.

## Đo cache hit, chi phí truyền và thời gian tổng

Mỗi lần chạy, ghi lại tối thiểu các chỉ số sau:

| Chỉ số | Cách lấy | Ý nghĩa |
| --- | --- | --- |
| Tổng thời gian job | Duration trên trang job hoặc pipeline. | Kết quả người dùng thực sự cảm nhận, gồm cả restore và save cache. |
| Thời gian lệnh chính | `time` hoặc timestamp quanh lệnh cài/build. | Cho biết cache có giảm thời gian xử lý công việc hay không. |
| Cache hit/miss | Đọc job trace: tìm thông báo kiểm tra cache, tải cache, giải nén thành công hoặc không tìm thấy cache. | Đo tần suất job khôi phục được cache mong muốn. |
| Thời gian restore | Thời gian tải và giải nén trong job trace/runner log nếu được ghi nhận. | Cho biết chi phí đọc cache. |
| Thời gian save | Thời gian tạo archive và upload trong job trace/runner log. | Cho biết chi phí ghi cache. |
| Kích thước cache | Dung lượng archive hoặc số byte truyền được log/runner/object storage cung cấp. | Phát hiện cache phình to hoặc chứa dữ liệu ít được tái sử dụng. |

Ví dụ, nếu có 10 lần chạy đủ điều kiện và 8 lần khôi phục cache thành công, hit rate là 80%. Hãy phân biệt cache miss do key mới với trường hợp runner không truy cập được cache; hai nguyên nhân này cần cách xử lý khác nhau.

Hiệu quả ròng có thể tính bằng:

\[
\text{Tiết kiệm ròng} = \text{Median thời gian không cache} - \text{Median thời gian có cache}
\]

Nếu kết quả dương, cache giúp rút ngắn job theo số đo này. Nếu bằng hoặc âm, cache không mang lại lợi ích thời gian trong thí nghiệm hiện tại. Có thể xem thêm tỷ lệ phần trăm:

\[
\text{Mức cải thiện (\%)} = \frac{T_{không\ cache} - T_{có\ cache}}{T_{không\ cache}} \times 100
\]

Trong đó, `T_có cache` phải là tổng thời gian job bao gồm restore và save, không chỉ thời gian lệnh cài dependency. Nếu cache làm lệnh chính nhanh hơn nhưng tổng job chậm hơn, cần giảm kích thước cache hoặc thay đổi dữ liệu được cache.

## Thiết kế thí nghiệm cold cache và warm cache

Để đánh giá cache có ổn định hay không, phân biệt hai trạng thái:

- **Cold cache:** key chưa có dữ liệu hoặc runner không thể khôi phục cache. Lần chạy này thường phải tải dependency từ nguồn gốc và có thể upload cache mới.
- **Warm cache:** key đã có cache tương thích và runner khôi phục thành công. Đây là trạng thái dùng để đánh giá lợi ích tái sử dụng.

Một quy trình thử nghiệm có thể thực hiện như sau:

1. Chọn một commit cố định và ghi nhận runner, image, lock file, concurrency và điều kiện mạng.
2. Chạy baseline với `cache: []`; ghi tổng thời gian và thời gian lệnh cài dependency.
3. Chọn một cache key thử nghiệm riêng, chưa được dùng trước đó; chạy job có cache để đo cold run và tạo cache.
4. Chạy lại cùng job với cùng key để đo warm run.
5. Lặp lại các lần chạy, ghi hit/miss, restore/save time, kích thước archive và tổng duration.
6. So sánh median của baseline với warm runs; ghi riêng cold run vì lần đầu tạo cache có thể chậm hơn.
7. Thử với thay đổi lock file để xác nhận key được invalidated đúng lúc.

Không xóa hoặc làm sạch cache dùng chung của project chỉ để tạo cold run nếu việc đó ảnh hưởng job khác. Dùng key/prefix thử nghiệm riêng hoặc môi trường thử nghiệm cô lập.

## Kiểm soát job ghi cache

GitLab hỗ trợ các policy chính:

| Policy | Hành vi | Khi phù hợp |
| --- | --- | --- |
| `pull-push` | Tải cache trước job và upload cache sau job. | Job tạo hoặc cập nhật cache dùng chung. |
| `pull` | Chỉ tải cache, không upload thay đổi. | Các job tiêu thụ cache, đặc biệt khi chạy song song. |
| `push` | Không tải cache trước, chỉ upload cache sau job. | Job chuyên tạo cache từ đầu hoặc làm mới cache theo thiết kế cụ thể. |

Nếu nhiều job chạy đồng thời cùng ghi một cache key và cùng đường dẫn, archive có thể bị ghi đè theo thứ tự hoàn tất. Kết quả phụ thuộc job kết thúc sau cùng và có thể gây cache không ổn định.

Một mẫu tổ chức thường dễ kiểm soát hơn là một job chuẩn bị cache dùng `pull-push`, sau đó các job kiểm thử chỉ dùng `pull`:

```yaml
stages:
  - prepare
  - test

prepare_npm_cache:
  stage: prepare
  image: node:22-alpine
  cache:
    key:
      prefix: "npm-linux-node22"
      files:
        - package-lock.json
    paths:
      - .npm/
    policy: pull-push
  script:
    - npm ci --cache .npm --prefer-offline

unit_tests:
  stage: test
  image: node:22-alpine
  cache:
    key:
      prefix: "npm-linux-node22"
      files:
        - package-lock.json
    paths:
      - .npm/
    policy: pull
  script:
    - npm ci --cache .npm --prefer-offline
    - npm test
```

Job `prepare_npm_cache` tạo hoặc cập nhật cache. Job `unit_tests` chỉ khôi phục cache và không upload lại archive, tránh nhiều test job cùng ghi đè cache. Mẫu này cần được đo thực tế: thêm một stage chuẩn bị cache cũng tốn thời gian, và có thể không đáng nếu pipeline chỉ có một job cài dependency.

Để job ở stage `test` khôi phục được cache, runner của hai job cần dùng chung cache backend hoặc cùng vùng cache cục bộ. Nếu chúng chạy trên các runner không chia sẻ cache, `unit_tests` có thể bị cache miss dù key giống hệt.

## Cache lớn có thể làm pipeline chậm hơn

Cache càng lớn càng tốn dung lượng lưu trữ, băng thông, thời gian nén và giải nén. Một cache có nhiều tệp nhỏ cũng có thể tốn thời gian xử lý metadata dù tổng dung lượng không quá lớn.

Trước khi tăng cache, hãy hỏi:

- Dữ liệu nào thực sự được tái sử dụng ở nhiều lần chạy?
- Công cụ có tự xóa hoặc ghi lại dữ liệu đó khi cài dependency không?
- Bao nhiêu phần trăm cache được dùng trong lần chạy tiếp theo?
- Cache có chứa tệp build cũ hoặc dữ liệu không còn cần thiết không?
- Restore và save có tốn nhiều thời gian hơn phần tiết kiệm được không?

Ví dụ, cache toàn bộ `node_modules/` có thể rất lớn và bị `npm ci` xóa trước khi cài lại. Cache `.npm/` nhỏ hơn, phục vụ package download và thường tái sử dụng hiệu quả hơn. Tuy nhiên, cần đo trên repository thực tế vì hiệu quả phụ thuộc dependency, mạng và runner.

## Runner và distributed cache ảnh hưởng đến kết quả

Cache có thể được lưu trên filesystem của runner hoặc trong backend lưu trữ dùng chung nếu runner được cấu hình distributed cache. Nếu pipeline chạy trên nhiều runner không chia sẻ cache, job có thể miss cache dù key giống nhau.

Trong môi trường nhiều runner:

- Xác nhận các runner sử dụng cùng cache backend và cấu hình endpoint, quyền truy cập phù hợp nếu cần chia sẻ.
- Theo dõi cache hit theo runner; một runner có hit rate cao trong khi runner khác luôn miss có thể cho thấy cache chỉ tồn tại cục bộ.
- Tính đến chi phí truyền cache qua mạng và vùng lưu trữ từ xa.
- Không giả định hai job có cùng key luôn thấy cùng một archive nếu chúng dùng backend hoặc phạm vi cache khác nhau.

Nếu cấu hình distributed cache không khả dụng, có thể dùng runner có tính nhất quán cao hơn cho job cần cache. Nhưng việc cố định runner cũng có thể làm giảm khả năng mở rộng và tăng hàng đợi; hãy so sánh tổng thời gian pipeline thay vì chỉ nhìn hit rate.

## Không đưa secrets hoặc đầu ra bắt buộc vào cache

Cache có thể được chia sẻ giữa nhiều lần chạy và nhiều job theo key/policy. Không dùng cache để lưu token, private key, mật khẩu, file cấu hình chứa credential hoặc dữ liệu nhạy cảm. Người có quyền truy cập cache hoặc job liên quan có thể đọc được nội dung archive tùy cấu hình và backend.

Không dùng cache thay artifact cho đầu ra bắt buộc như binary phát hành, báo cáo JUnit hoặc file cần chuyển chính xác sang deploy job. Cache có thể mất, bị thay thế hoặc không được khôi phục. Hãy dùng artifact và kiểm soát thời hạn, quyền tải xuống phù hợp.

## Khi nào nên giảm hoặc bỏ cache?

| Kết quả đo | Quyết định có thể cân nhắc |
| --- | --- |
| Warm cache giảm đáng kể tổng job duration, hit rate ổn định | Giữ cache; tiếp tục theo dõi kích thước và xu hướng hiệu quả. |
| Lệnh cài nhanh hơn nhưng restore/save làm tổng job chậm hơn | Giảm số đường dẫn, loại tệp ít tái sử dụng hoặc bỏ cache. |
| Hit rate thấp do key đổi liên tục | Rà soát key; chỉ thêm fallback key khi dữ liệu fallback tương thích và có thể xác thực lại. |
| Cache bị ghi đè bởi nhiều job đồng thời | Chọn một job writer, dùng `pull` cho consumer hoặc tách key theo workload. |
| Cache gây lỗi không ổn định hoặc dùng dữ liệu cũ | Làm key chặt hơn, cache dữ liệu có thể tái tạo và bảo đảm pipeline chạy đúng khi cache rỗng. |
| Cache chỉ tiết kiệm rất ít thời gian | Cân nhắc bỏ cache để giảm độ phức tạp và chi phí lưu trữ. |

Cache tốt là cache có lợi ích đo được và chi phí hợp lý. Không cần cache mọi thư mục chỉ vì GitLab hỗ trợ cấu hình đó.

## Bài thực hành

1. Chọn một job cài dependency có thời gian đáng kể; cố định commit, runner, image và lock file.
2. Chạy baseline với `cache: []`, ghi tổng duration và thời gian lệnh cài dependency.
3. Thêm cache cho package manager download directory với key dựa trên lock file và runtime prefix.
4. Chạy một lần cold cache và nhiều lần warm cache; ghi hit/miss, restore/save time, archive size và tổng duration.
5. Tính median và mức tiết kiệm ròng; xác định cache có làm tổng job nhanh hơn hay không.
6. Thử một key khác hoặc giảm đường dẫn cache để xem kích thước archive ảnh hưởng thế nào.
7. Nếu có nhiều job tiêu thụ cache, chuyển chúng sang `policy: pull` và giữ một job writer; so sánh độ ổn định.
8. Thay đổi lock file để xác nhận cache key đổi và job vẫn chạy đúng khi cache miss.

Khi hoàn thành, bạn có thể quyết định cache dựa trên thời gian thực tế, hit rate và chi phí truyền dữ liệu. Mục tiêu là giảm tổng thời gian pipeline với cache nhỏ, đúng phạm vi và có thể bỏ đi mà không làm thay đổi tính đúng đắn của build hoặc kiểm thử.
