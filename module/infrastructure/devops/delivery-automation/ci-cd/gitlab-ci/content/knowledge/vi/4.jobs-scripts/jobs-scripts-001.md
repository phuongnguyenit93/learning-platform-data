# before_script, script và after_script trong vòng đời job

Bài học thuộc chương **Job và script** của mô-đun `DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI`. Mô-đun hướng dẫn thiết kế pipeline GitLab CI/CD bằng `.gitlab-ci.yml`, từ job, stage, rule và runner đến build, kiểm thử, đóng gói và triển khai; đồng thời giúp người học quản lý artifact, cache, secrets, merge request và môi trường phát hành để tự động hóa quy trình giao phần mềm an toàn.

Trong GitLab CI/CD, mỗi job mô tả một đơn vị công việc mà GitLab Runner thực thi. Ba phần `before_script`, `script` và `after_script` cho phép tổ chức lệnh chuẩn bị, lệnh chính và lệnh hậu xử lý trong vòng đời của job. Hiểu đúng thứ tự chạy và môi trường shell của từng phần giúp pipeline dễ bảo trì, dễ chẩn đoán lỗi và lưu được báo cáo cần thiết.

## 1. Vai trò của từng phần

### `before_script`: chuẩn bị trước khi chạy công việc chính

`before_script` chứa các lệnh cần chạy trước `script`, ví dụ kiểm tra phiên bản công cụ, tạo thư mục làm việc, cấu hình môi trường hoặc xác thực với dịch vụ cần thiết. Các lệnh này thường được dùng để chuẩn hóa bước chuẩn bị giữa nhiều job.

Một số ví dụ:

```yaml
before_script:
  - echo "Job: $CI_JOB_NAME"
  - test -n "$CI_COMMIT_SHA"
  - mkdir -p reports
```

`before_script` có thể được khai báo trong `default` để dùng chung cho các job. Khi một job khai báo `before_script` riêng, danh sách của job thay thế danh sách mặc định; GitLab không tự nối hai danh sách lại với nhau.

### `script`: các lệnh thực hiện nhiệm vụ của job

`script` là phần chính của job và thường là nơi chạy linter, kiểm thử, build, đóng gói hoặc triển khai. Đây là keyword cốt lõi để một job thực hiện công việc. `script` có thể là một lệnh dạng chuỗi hoặc một danh sách các lệnh chạy theo thứ tự.

```yaml
unit_tests:
  script:
    - npm ci
    - npm run lint
    - npm test
```

Nếu một lệnh trong phần chính thất bại và trả mã thoát khác `0`, job thường được đánh dấu thất bại và GitLab không tiếp tục các lệnh `script` còn lại theo cách chạy tuần tự thông thường. Có thể dùng cấu trúc shell có chủ đích để xử lý lỗi, nhưng không nên che giấu lỗi kiểm thử hoặc build vì điều đó khiến trạng thái pipeline không còn phản ánh đúng kết quả.

### `after_script`: hậu xử lý sau phần lệnh chính

`after_script` chứa các lệnh chạy sau phần `script`, thường dùng để thu thập thông tin chẩn đoán, tạo báo cáo dọn dẹp hoặc xóa tệp tạm. Phần này hữu ích khi cần thực hiện một số thao tác sau job kể cả khi lệnh chính kết thúc với lỗi.

```yaml
after_script:
  - echo "Kết thúc job: $CI_JOB_NAME"
  - mkdir -p reports
  - printf 'after_script đã chạy\n' > reports/cleanup.txt
```

`after_script` chạy trong một shell context riêng. Vì vậy, nó không dùng lại các biến shell được `export`, hàm, alias hoặc thư mục hiện hành đã thay đổi trong `before_script`/`script`. Những thay đổi đối với tệp trên workspace vẫn tồn tại và có thể được dùng ở bước upload artifact hoặc cache sau đó.

Lỗi trong `after_script` không làm thay đổi mã thoát của phần `script` và không tự biến một job thành thất bại nếu phần chính đã thành công. Do đó, không đặt kiểm thử bắt buộc hoặc bước triển khai quyết định kết quả phát hành trong `after_script`; hãy đặt chúng trong `script` để trạng thái job phản ánh đúng kết quả.

## 2. Thứ tự thực thi trong vòng đời job

Ở mức khái quát, một job được Runner thực thi theo trình tự sau:

```mermaid
flowchart TD
    A[Runner chuẩn bị môi trường] --> B[Lấy mã nguồn]
    B --> C[Khôi phục cache]
    C --> D[Tải artifacts từ job phụ thuộc]
    D --> E[before_script]
    E --> F[script]
    F --> G[after_script]
    G --> H[Upload artifacts và cache]
    H --> I[Dọn dẹp môi trường job]
```

`before_script` chạy ngay trước `script`; hai phần này được nối vào cùng một shell context. `after_script` chạy sau phần lệnh chính trong shell context riêng. Sau đó Runner mới upload artifact và cache. Thứ tự này giải thích vì sao một tệp được tạo trong `after_script` vẫn có thể được lưu trong artifact của job.

| Phần | Thời điểm | Mục đích thường gặp | Ảnh hưởng đến trạng thái job |
| --- | --- | --- | --- |
| `before_script` | Trước `script` | Chuẩn bị công cụ, thư mục và môi trường | Lệnh chuẩn bị thất bại có thể làm job thất bại và ngăn phần chính chạy tiếp |
| `script` | Phần thực thi chính | Kiểm tra, build, đóng gói, triển khai | Mã thoát của phần chính quyết định thành công/thất bại thông thường của job |
| `after_script` | Sau phần chính, trước upload artifact/cache | Thu thập báo cáo, dọn tệp tạm | Lỗi tại đây không thay đổi kết quả thành công/thất bại của `script` |

Trình tự trên mô tả một job đã được Runner khởi chạy bình thường. Nếu job không được Runner thực thi, chẳng hạn còn pending hoặc Runner không thể bắt đầu job, các hook này không thể được xem là cơ chế bảo đảm sẽ chạy.

## 3. Phạm vi cấu hình: dùng chung và ghi đè ở từng job

Để tránh lặp lệnh chuẩn bị và hậu xử lý, có thể khai báo hai phần trong `default`:

```yaml
default:
  image: alpine:3.20
  before_script:
    - echo "Chuẩn bị $CI_JOB_NAME"
  after_script:
    - echo "Hậu xử lý $CI_JOB_NAME"

stages:
  - test

unit_tests:
  stage: test
  script:
    - echo "Chạy kiểm thử"
```

Trong ví dụ này, `unit_tests` nhận `before_script` và `after_script` từ `default`. Nếu job có khai báo riêng một trong hai keyword, cấu hình riêng thay thế cấu hình tương ứng trong `default`:

```yaml
lint:
  stage: test
  before_script:
    - apk add --no-cache shellcheck
  script:
    - shellcheck scripts/*.sh
```

Job `lint` chạy lệnh cài `shellcheck` trong `before_script` riêng. Nó không tự chạy thêm lệnh `echo "Chuẩn bị $CI_JOB_NAME"` từ `default.before_script`. Nếu `lint` không khai báo `after_script`, phần `default.after_script` vẫn được áp dụng. Quy tắc thay thế này giúp mỗi job kiểm soát rõ các bước cần thiết, nhưng cũng có nghĩa là khi ghi đè phải tự đưa vào mọi lệnh dùng chung mà job vẫn cần.

## 4. Ví dụ hoàn chỉnh: kiểm thử và lưu báo cáo sau job

Ví dụ dưới đây dùng image Alpine để minh họa một job shell đơn giản. `before_script` tạo biến môi trường dùng trong `script`; `after_script` tạo thêm một tệp báo cáo; `artifacts` lưu cả hai tệp sau khi các hook hoàn tất.

```yaml
default:
  image: alpine:3.20
  before_script:
    - export BUILD_LABEL="ci-${CI_COMMIT_SHORT_SHA}"
    - echo "Chuẩn bị job ${CI_JOB_NAME}"
  after_script:
    - mkdir -p reports
    - printf 'Hậu xử lý job %s đã chạy\n' "$CI_JOB_NAME" > reports/after-script.txt

stages:
  - test

unit_tests:
  stage: test
  script:
    - echo "Đang kiểm tra phiên bản ${BUILD_LABEL}"
    - mkdir -p reports
    - printf 'Kết quả kiểm thử: PASS\n' > reports/test-result.txt
  artifacts:
    when: always
    paths:
      - reports/
    expire_in: 7 days
```

Diễn biến của job:

1. Runner chuẩn bị image, lấy mã nguồn và xử lý cache/artifact đầu vào nếu có.
2. `before_script` đặt `BUILD_LABEL` và in tên job. Vì `before_script` và `script` dùng cùng shell context, `script` đọc được biến `BUILD_LABEL`.
3. `script` tạo `reports/test-result.txt`. Nếu các lệnh kiểm thử trả mã thoát khác `0`, job được đánh dấu thất bại theo kết quả phần chính.
4. `after_script` chạy trong shell context mới. Nó vẫn đọc được biến CI như `CI_JOB_NAME`, nhưng không thể dựa vào biến shell `BUILD_LABEL` đã export ở bước trước. Nó tạo `reports/after-script.txt` trên cùng workspace.
5. Runner upload thư mục `reports/` thành artifact. Vì `after_script` chạy trước bước upload, cả báo cáo kiểm thử và báo cáo hậu xử lý đều có thể nằm trong artifact.

`artifacts: when: always` yêu cầu GitLab lưu artifact ngay cả khi job thất bại, trong phạm vi các điều kiện upload artifact được hỗ trợ. Cách này hữu ích để lấy báo cáo test khi pipeline đỏ. Artifact vẫn có thời hạn lưu theo `expire_in`; hãy chọn thời hạn phù hợp với nhu cầu điều tra và lưu trữ của dự án.

## 5. Những điểm cần lưu ý khi thiết kế hook

**Giữ `before_script` ngắn và có thể lặp lại.** Chỉ đặt các bước chuẩn bị mà job thực sự cần. Các thao tác cài đặt công cụ nặng lặp lại ở nhiều job có thể làm pipeline chậm; cân nhắc dùng image đã đóng gói sẵn công cụ hoặc cache dependency phù hợp.

**Đặt logic quyết định kết quả trong `script`.** Unit test, kiểm tra bảo mật, build và triển khai phải trả trạng thái chính xác cho GitLab. Không chuyển các lệnh quan trọng sang `after_script` vì lỗi ở đó không quyết định kết quả job theo cách phần `script` thực hiện.

**Không giả định `after_script` chia sẻ trạng thái shell.** Nếu cần dữ liệu giữa hai phần, hãy ghi vào tệp trên workspace rồi đọc lại trong `after_script`, hoặc dùng CI/CD variable được cấu hình từ trước. Không trông chờ biến shell, alias, hàm hoặc `cd` được giữ nguyên qua ranh giới shell context.

**Tận dụng thứ tự trước khi upload artifact.** `after_script` có thể tạo báo cáo, gom log hoặc chuẩn bị tệp cần lưu. Đường dẫn cần lưu phải được khai báo trong `artifacts:paths`; chỉ tạo tệp mà không khai báo đường dẫn thì GitLab không tự lưu nó thành artifact.

**Dọn dẹp theo cách an toàn.** Chỉ xóa tệp hoặc thư mục tạm mà job sở hữu. Không đưa secret vào log hoặc artifact. `after_script` là bước hậu xử lý hữu ích nhưng không phải cơ chế bảo đảm để hoàn tác thay đổi bên ngoài hoặc giải phóng tài nguyên từ xa trong mọi tình huống; với tài nguyên quan trọng, cần có thời hạn hết hạn, cơ chế thu hồi độc lập hoặc quy trình khôi phục riêng.

**Kiểm tra cấu hình bằng pipeline thực tế.** Dùng CI Lint để phát hiện lỗi cú pháp và kiểm tra job trong pipeline để xác nhận thứ tự hook, biến môi trường, artifact và trạng thái khi lệnh thất bại. Đừng chỉ dựa vào việc YAML hợp lệ để kết luận hành vi runtime đã đúng.

## 6. Tình huống tự kiểm tra

**Tình huống 1:** `before_script` chạy `export MODE=ci`, còn `script` in `$MODE`. Giá trị `ci` có được giữ lại không?

**Trả lời:** Có. `before_script` và `script` chạy trong cùng shell context của job, nên biến được export trong phần chuẩn bị có thể được dùng trong phần chính.

**Tình huống 2:** `script` tạo `reports/test.xml`, sau đó `after_script` tạo `reports/summary.txt`. Cả hai tệp có thể được lưu trong cùng artifact không?

**Trả lời:** Có, nếu `artifacts:paths` khai báo thư mục `reports/` và bước upload artifact diễn ra bình thường. `after_script` chạy trước bước upload nên tệp nó tạo vẫn có thể được đưa vào artifact.

**Tình huống 3:** `script` chạy thành công nhưng một lệnh trong `after_script` thất bại. Job có tự chuyển sang trạng thái failed không?

**Trả lời:** Không chỉ vì lỗi đó. Lỗi của `after_script` không thay đổi mã thoát của phần `script`; nếu cần một điều kiện bắt buộc quyết định job thành công hay thất bại, hãy đặt điều kiện đó trong `script`.

**Tình huống 4:** `default.before_script` cài một công cụ. Một job khai báo `before_script` riêng chỉ để in thông báo. Job có còn chạy lệnh cài công cụ từ `default` không?

**Trả lời:** Không. `before_script` riêng của job thay thế danh sách mặc định tương ứng. Hãy thêm lại lệnh cài công cụ nếu job vẫn cần nó, hoặc đưa phần dùng chung vào một cấu hình được tái sử dụng phù hợp.

## Kết luận

`before_script` chuẩn bị môi trường, `script` thực hiện nhiệm vụ và quyết định kết quả chính của job, còn `after_script` xử lý công việc hậu kỳ trước khi Runner upload artifact và cache. Hai phần đầu dùng chung shell context; `after_script` dùng shell context riêng nhưng vẫn thao tác trên workspace của job. Khi kết hợp đúng với `default`, cấu hình riêng từng job và `artifacts`, nhóm có thể xây dựng pipeline dễ đọc, thu thập được báo cáo khi lỗi và kiểm soát rõ trách nhiệm của từng bước.
