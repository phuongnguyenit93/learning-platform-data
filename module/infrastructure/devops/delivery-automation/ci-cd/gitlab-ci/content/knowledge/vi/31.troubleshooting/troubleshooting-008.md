# Cache cũ, không chia sẻ giữa runner hoặc bị ghi đè

Trong module **DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI**, người học thiết kế pipeline bằng `.gitlab-ci.yml`, tổ chức job và stage, cấu hình runner, rồi tự động hóa build, kiểm thử, đóng gói và triển khai. Cache giúp các job tái sử dụng dữ liệu đã tải hoặc tính toán để giảm thời gian chạy. Tuy nhiên, cache có thể chứa dữ liệu cũ, chỉ tồn tại trên một runner hoặc bị job khác ghi đè. Bài học này hướng dẫn cách nhận diện và xử lý ba nhóm sự cố đó để pipeline vẫn cho kết quả đáng tin cậy.

## 1. Hiểu đúng cách GitLab CI sử dụng cache

Khi một job bắt đầu, GitLab Runner dùng cache key để tìm cache tương ứng, tải cache nếu tìm thấy rồi giải nén các đường dẫn được khai báo. Sau khi script chạy xong, runner có thể đóng gói và tải cache mới lên tùy theo `cache:policy`. Vì vậy, cache là cơ chế tăng tốc có tính best effort: job phải chạy đúng ngay cả khi cache chưa tồn tại, không tải được hoặc bị xóa.

Ba thuộc tính quyết định cache được dùng như thế nào:

| Thuộc tính | Vai trò | Câu hỏi cần kiểm tra |
|---|---|---|
| `key` | Xác định nhóm cache mà job đọc và ghi | Những đầu vào nào làm cache trở nên lỗi thời? |
| `paths` | Chỉ định thư mục hoặc tệp nằm trong cache | Đường dẫn có tồn tại và nằm trong thư mục dự án không? |
| `policy` | Quyết định job tải cache, tải lên hay thực hiện cả hai | Job nào được phép cập nhật cache dùng chung? |

Cache và artifact phục vụ hai mục đích khác nhau. Cache chủ yếu tái sử dụng dữ liệu giữa các lần chạy để tăng tốc, chẳng hạn bộ nhớ đệm của npm hoặc Maven. Artifact lưu kết quả mà job sau cần nhận chính xác, chẳng hạn gói build, báo cáo kiểm thử hoặc tệp phát hành. Nếu job triển khai cần đúng gói đã được job build tạo ra, hãy truyền gói đó bằng `artifacts` và `needs`/`dependencies` theo thiết kế pipeline; không dựa vào cache để chuyển giao kết quả bắt buộc.

## 2. Nhận diện triệu chứng và nguyên nhân

### Cache cũ được sử dụng dù mã nguồn đã thay đổi

Nguyên nhân thường gặp là cache key cố định, ví dụ `key: npm-cache`, trong khi nội dung phụ thuộc vào `package-lock.json` có thể thay đổi. Runner vẫn tìm thấy cache mang key cũ và dùng lại dữ liệu không còn phù hợp.

Hãy chọn key dựa trên tệp mô tả phiên bản phụ thuộc. Với npm, đó thường là `package-lock.json`; với Yarn hoặc pnpm, dùng lockfile tương ứng. Nếu cache phụ thuộc cả phiên bản runtime, thêm phiên bản đó vào prefix để thay đổi Node.js major version cũng tạo ra cache mới.

### Job lúc có cache, lúc phải tải lại từ đầu

Runner có thể lưu cache trên ổ đĩa cục bộ. Nếu hai job được điều phối đến hai máy runner khác nhau, runner thứ hai có thể không nhìn thấy cache mà runner thứ nhất đã tạo. Tình trạng này thường xuất hiện ở nhóm runner autoscaling, runner chạy trong container hoặc Kubernetes, hay môi trường có nhiều runner độc lập.

Kiểm tra runner thực tế đã nhận job, tag của runner, log tải cache và cấu hình lưu trữ. Nếu các runner cần dùng chung cache, quản trị viên cần cấu hình distributed cache trên runner, thường thông qua object storage như S3, Google Cloud Storage hoặc Azure Blob Storage. Các runner phải trỏ đến cùng backend và có quyền truy cập phù hợp. Chỉ đặt cùng một `cache:key` trong `.gitlab-ci.yml` không tự tạo ra kho cache dùng chung.

### Cache bị thay thế hoặc kết quả thay đổi giữa các job

Khi nhiều job cùng dùng một key và cùng có quyền upload, mỗi job có thể đóng gói rồi ghi lên cache đó. Job chạy sau có thể thay thế nội dung do job trước tạo ra. Nếu các job ghi những tập đường dẫn khác nhau vào cùng key, cache cuối cùng có thể thiếu dữ liệu mà một job khác mong đợi.

Hãy kiểm tra tất cả job có cùng cache key, `paths` và `policy` hay không. Với cache dùng chung, nên chọn một job làm nơi cập nhật cache; các job tiêu thụ chỉ tải cache bằng `policy: pull`. Nếu hai nhóm job thực sự cần nội dung cache khác nhau, tách key theo mục đích hoặc theo job. Tách key làm giảm khả năng chia sẻ cache, nhưng giúp mỗi nhóm có vòng đời dữ liệu rõ ràng.

## 3. Thiết kế key để hạn chế cache lỗi thời

Ví dụ dưới đây dùng npm. Cache lưu thư mục tải gói `.npm/`, còn `package-lock.json` quyết định phiên bản phụ thuộc. Prefix `npm-node22` tách cache theo công cụ và phiên bản Node.js đang dùng.

~~~yaml
stages:
  - prepare
  - test

install_dependencies:
  stage: prepare
  image: node:22
  cache:
    key:
      prefix: npm-node22
      files:
        - package-lock.json
    paths:
      - .npm/
    policy: pull-push
  script:
    - npm ci --cache .npm --prefer-offline

unit_tests:
  stage: test
  image: node:22
  cache:
    key:
      prefix: npm-node22
      files:
        - package-lock.json
    paths:
      - .npm/
    policy: pull
  script:
    - npm ci --cache .npm --prefer-offline
    - npm test
~~~

GitLab tính key từ nội dung các tệp khai báo trong `key:files`. Khi lockfile đổi, key đổi theo và job không tiếp tục dùng cache được tạo cho bộ phụ thuộc cũ. `prefix` cho phép bổ sung ngữ cảnh như tên công cụ hoặc phiên bản runtime. Nếu dự án đổi cách tạo cache hoặc muốn chủ động loại bỏ cache cũ, có thể đổi prefix, ví dụ từ `npm-node22` sang `npm-node22-v2`.

Trong ví dụ, `install_dependencies` dùng `pull-push` để tải cache hiện có và cập nhật cache sau khi cài đặt. `unit_tests` dùng `pull`, chỉ tải cache và không ghi đè nội dung dùng chung. Cách phân vai này hạn chế các job trong cùng pipeline cạnh tranh upload cùng một key. Nếu có nhiều pipeline chạy đồng thời và cùng ghi một key, chúng vẫn có thể thay thế cache của nhau; khi đó cân nhắc tách key theo nhánh hoặc theo nhóm job. Dùng key chứa `CI_PIPELINE_ID` sẽ cô lập cache giữa các pipeline, nhưng cũng làm giảm khả năng tái sử dụng cache giữa những lần chạy khác nhau.

Một số lưu ý khi chọn key:

- Đưa lockfile hoặc tệp đầu vào quyết định phiên bản phụ thuộc vào `key:files`; không dùng một key cố định cho dữ liệu có thể thay đổi theo dependency.
- Đưa phiên bản runtime hoặc công cụ vào `prefix` nếu cache không tương thích giữa các phiên bản đó.
- Dùng key riêng cho những tập đường dẫn hoặc loại dữ liệu khác nhau. Không gộp cache npm, cache Maven và thư mục build vào một key chỉ vì chúng cùng thuộc một dự án.
- Không đưa token, mật khẩu, tệp `.env` hoặc thông tin xác thực vào cache. Cache có thể được tái sử dụng bởi nhiều job theo cấu hình và quyền truy cập của dự án.
- Chỉ cache những dữ liệu có thể tái tạo. Nếu cache mất đi, job vẫn phải cài đặt hoặc tạo lại được dữ liệu cần thiết.

## 4. Xử lý cache không được chia sẻ giữa runner

Trước tiên, xác định pipeline có thật sự cần chia sẻ cache giữa nhiều runner hay không. Nếu job luôn chạy trên cùng một runner ổn định, cache cục bộ có thể đáp ứng yêu cầu. Nếu job có thể chạy trên bất kỳ runner nào trong một nhóm, cần một backend cache dùng chung.

Quy trình kiểm tra:

1. Mở log của job và tìm các dòng cho biết runner đang kiểm tra key, tải cache, giải nén cache hoặc upload cache. Ghi lại key và kết quả tải cache ở từng lần chạy.
2. So sánh runner thực hiện job có cache hit với runner thực hiện job bị cache miss. Kiểm tra runner ID, tag, executor và việc runner có bị tạo mới hoặc thay thế giữa các job hay không.
3. Kiểm tra `cache:paths`. Các đường dẫn phải tương ứng với thư mục làm việc của dự án và phải được tạo trước khi runner đóng gói cache.
4. Nếu dùng nhiều runner, nhờ người quản trị kiểm tra distributed cache trong cấu hình GitLab Runner. Xác minh loại backend, bucket/container, endpoint, quyền đọc ghi và cách các runner cùng truy cập backend.
5. Chạy lại pipeline sau khi cấu hình lưu trữ được xác nhận. Đối chiếu log tải cache trên hai runner để xác minh cache thực sự dùng chung.

Ví dụ, nếu runner A tải lên cache thành công nhưng runner B liên tục báo không tìm thấy cache, việc đổi `key` trong `.gitlab-ci.yml` thường không giải quyết được nguyên nhân. Cần xác minh nơi lưu cache của hai runner. Với runner dùng cache cục bộ, hai máy có thể có cùng key nhưng vẫn có hai kho dữ liệu riêng.

## 5. Xử lý cache bị ghi đè

Hãy lập danh sách các job dùng cùng key và xem job nào có `policy: pull-push` hoặc `policy: push`. Nếu nhiều job độc lập cùng cập nhật một cache, chọn một job làm writer và đặt các job còn lại thành reader (`pull`). Ví dụ ở phần trước áp dụng mô hình này cho cache npm.

Nếu mỗi job tạo ra dữ liệu riêng, tách key để tránh ghi đè. Ví dụ:

~~~yaml
cache:
  key: "maven-$CI_COMMIT_REF_SLUG-$CI_JOB_NAME"
  paths:
    - .m2/repository/
  policy: pull-push
~~~

Key này tách cache theo nhánh và tên job. Chỉ dùng cách này khi các job cần vùng cache riêng; nếu các job có thể tái sử dụng cùng một kho phụ thuộc thì nên giữ key chung và giới hạn job được phép upload. Khi dùng biến trong key, kiểm tra giá trị biến ở pipeline thực tế để bảo đảm các job cần chia sẻ tạo ra cùng key.

Đối với dữ liệu build cần được chuyển nguyên vẹn sang job sau, hãy chuyển sang artifact thay vì tìm cách đồng bộ cache. Ví dụ, job build có thể khai báo `artifacts:paths` cho thư mục `dist/`, còn job deploy nhận artifact bằng quan hệ `needs`. Cách này làm rõ đầu ra nào thuộc pipeline hiện tại và tránh phụ thuộc vào trạng thái cache từ lần chạy trước.

## 6. Quy trình chẩn đoán theo log

Khi cache có biểu hiện bất thường, kiểm tra theo thứ tự dưới đây để khoanh vùng nguyên nhân:

| Bước | Dấu hiệu cần tìm | Hướng xử lý |
|---|---|---|
| 1. Key | Log cho thấy key khác giữa các job hoặc giữa các pipeline dù đầu vào giống nhau | Kiểm tra `key`, `prefix`, biến môi trường và lockfile |
| 2. Cache hit/miss | Runner không tìm thấy cache hoặc không giải nén được | Kiểm tra cache đã được upload chưa, backend và quyền truy cập |
| 3. Paths | Thư mục không tồn tại hoặc không nằm trong workspace | Sửa `cache:paths` và bảo đảm script tạo đúng thư mục |
| 4. Policy | Job tiêu thụ lại upload cache hoặc job tạo cache chỉ dùng `pull` | Phân vai writer/reader bằng `pull-push` và `pull` |
| 5. Runner | Cache chỉ xuất hiện trên một runner | Kiểm tra distributed cache và cấu hình runner |
| 6. Ghi đè | Nhiều job cùng upload một key | Chỉ định writer hoặc tách key theo dữ liệu cần lưu |

Có thể thêm lệnh chẩn đoán tạm thời vào job để xác nhận thư mục cache tồn tại trước khi kết thúc:

~~~yaml
script:
  - npm ci --cache .npm --prefer-offline
  - if [ -d .npm ]; then du -sh .npm; else echo "Cache directory .npm is missing"; fi
  - npm test
~~~

Lệnh này chỉ cho biết thư mục có tồn tại và dung lượng của nó; log của runner vẫn là nguồn cần xem để xác định cache đã được tải xuống hay upload thành công. Sau khi tìm được nguyên nhân, bỏ các lệnh chẩn đoán tạm thời nếu chúng không còn phục vụ nhu cầu vận hành.

## 7. Làm mới cache có kiểm soát

Khi xác định cache đã lỗi thời, ưu tiên thay đổi key bằng cách cập nhật lockfile hoặc tăng phiên bản prefix. Cách này tạo một cache mới có danh tính rõ ràng và giữ nguyên cache cũ để đối chiếu khi cần. Nếu cần xóa cache hiện tại, người có quyền phù hợp có thể dùng thao tác xóa cache của dự án hoặc cơ chế quản trị runner theo quy trình của tổ chức.

Không xóa cache chỉ vì một job chạy chậm. Trước khi làm mới, xác minh cache key, runner, đường dẫn và log upload. Nếu nguyên nhân là runner không dùng chung backend, xóa cache sẽ chỉ khiến các runner tiếp tục tạo những cache cục bộ riêng. Nếu nguyên nhân là nhiều job ghi cùng key, xóa cache cũng không ngăn việc ghi đè xảy ra ở pipeline tiếp theo.

Sau khi làm mới, chạy pipeline ít nhất qua hai lượt: lượt đầu tạo cache mới và lượt tiếp theo xác nhận cache được tải lại. Nếu pipeline có nhiều runner, cần quan sát log ở các runner khác nhau để xác nhận phạm vi chia sẻ đúng như thiết kế.

## 8. Tình huống thực hành

Một pipeline Node.js có hai job `install_dependencies` và `unit_tests`. Cả hai cùng dùng key `npm-cache`, lưu `.npm/` và có `policy: pull-push`. Khi hai pipeline chạy gần nhau, log cho thấy một job upload cache, job khác cũng upload cùng key. Sau đó, thời gian chạy và nội dung cache thay đổi giữa các lượt.

Hãy xử lý theo các bước:

1. Thay key cố định bằng key được tính từ `package-lock.json` và prefix chứa phiên bản Node.js.
2. Giữ `pull-push` ở job cài đặt được chọn làm writer; chuyển `unit_tests` sang `pull`.
3. Xác nhận hai job có cùng `paths` và cùng tính ra key khi cần chia sẻ cache.
4. Kiểm tra log upload và download ở hai lượt pipeline liên tiếp.
5. Nếu hai lượt chạy trên runner khác nhau, xác minh distributed cache. Nếu chỉ có cache cục bộ, yêu cầu quản trị viên cấu hình backend dùng chung hoặc điều chỉnh cách phân phối job phù hợp.

Kết quả mong đợi là thay đổi lockfile tạo cache key mới, job kiểm thử chỉ đọc cache đã được chuẩn bị, và các runner có thể truy cập cùng cache khi backend dùng chung được cấu hình đúng. Pipeline vẫn phải cài đặt và kiểm thử thành công khi cache miss.

## 9. Checklist trước khi đưa cấu hình vào sử dụng

- [ ] Cache key thay đổi khi lockfile hoặc đầu vào quyết định dependency thay đổi.
- [ ] Prefix phản ánh phiên bản runtime/công cụ nếu chúng ảnh hưởng đến khả năng tương thích.
- [ ] `paths` trỏ đến dữ liệu có thể tái tạo và nằm trong workspace của dự án.
- [ ] Job được phân vai rõ ràng: writer dùng `pull-push`, reader dùng `pull`.
- [ ] Các runner cần chia sẻ cache cùng sử dụng một distributed cache backend đã được cấu hình và cấp quyền.
- [ ] Cache không chứa secret hoặc dữ liệu bắt buộc phải được chuyển giao chính xác.
- [ ] Artifact được dùng cho đầu ra build, báo cáo và gói phát hành mà job sau cần nhận.
- [ ] Pipeline vẫn chạy đúng khi cache trống hoặc không thể tải xuống.

Thiết kế cache tốt giúp pipeline GitLab CI/CD chạy nhanh hơn mà vẫn giữ tính lặp lại. Khi gặp sự cố, hãy lần theo key, paths, policy và runner để tìm đúng điểm gây lỗi; sau đó xác minh bằng log của các lượt pipeline liên tiếp.
