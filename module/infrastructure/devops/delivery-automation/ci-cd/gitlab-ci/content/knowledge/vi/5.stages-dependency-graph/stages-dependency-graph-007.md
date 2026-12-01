# Các stage đặc biệt `.pre`, `.post` và phạm vi sử dụng

Trong GitLab CI/CD, `stages` xác định thứ tự các giai đoạn của pipeline. Ngoài những stage do nhóm phát triển tự đặt như `verify`, `build`, `package` và `deploy`, GitLab còn cung cấp hai stage đặc biệt là **`.pre`** và **`.post`**. `.pre` dành cho các job cần chạy ở đầu pipeline; `.post` dành cho các job cần chạy ở cuối pipeline.

Hai stage này hữu ích khi cần kiểm tra đầu vào trước các bước chính, chuẩn bị metadata dùng chung, tổng hợp báo cáo hoặc dọn dẹp tài nguyên sau quy trình. Chúng vẫn là job GitLab bình thường: có `script`, runner, log, artifact, biến, rule và trạng thái riêng. Hiểu đúng thời điểm thực thi và quan hệ phụ thuộc giúp sử dụng chúng đúng mục đích, đặc biệt khi pipeline có job thất bại hoặc cần thu thập thông tin chẩn đoán.

## 1. Vị trí của `.pre` và `.post` trong pipeline

GitLab luôn cung cấp `.pre` và `.post`; không cần khai báo hai tên này trong danh sách `stages`. Các job thuộc `.pre` chạy trước các stage thông thường. Các job thuộc `.post` chạy sau các stage thông thường.

```mermaid
flowchart LR
    PRE[".pre<br/>Kiểm tra và chuẩn bị"] --> VERIFY["verify<br/>Lint và test"]
    VERIFY --> BUILD["build<br/>Biên dịch"]
    BUILD --> DEPLOY["deploy<br/>Phát hành"]
    DEPLOY --> POST[".post<br/>Báo cáo và dọn dẹp"]
```

Ví dụ khai báo các stage thông thường:

```yaml
stages:
  - verify
  - build
  - deploy

preflight:
  stage: .pre
  script:
    - echo "Check pipeline inputs"

lint:
  stage: verify
  script:
    - npm run lint

build_app:
  stage: build
  script:
    - npm run build

publish_summary:
  stage: .post
  script:
    - echo "Collect pipeline summary"
```

Trong ví dụ, `preflight` chạy trước `lint`; `publish_summary` chạy ở giai đoạn cuối sau các stage thông thường. Hai tên `.pre` và `.post` không xuất hiện trong danh sách `stages`, vì GitLab đã cung cấp chúng sẵn.

Nếu không khai báo `stages`, GitLab dùng các stage mặc định `build`, `test` và `deploy`; `.pre` và `.post` vẫn có sẵn. Nếu có khai báo `stages` tùy chỉnh, `.pre` vẫn đứng trước và `.post` vẫn đứng sau danh sách stage thông thường.

Một pipeline chỉ gồm các job thuộc `.pre` và/hoặc `.post`, không có job ở stage thông thường, sẽ không được chạy. Pipeline cần có ít nhất một job thuộc stage thông thường để hình thành luồng thực thi.

## 2. Stage `.pre`: kiểm tra và chuẩn bị trước công việc chính

`.pre` là stage bắt đầu pipeline. Các job trong stage này thích hợp với những thao tác có thể thực hiện độc lập trước khi bắt đầu build, kiểm thử hoặc triển khai.

Một số tình huống thường gặp:

- Kiểm tra biến đầu vào bắt buộc, tên branch hoặc metadata của commit.
- Xác minh file cấu hình, manifest hoặc phiên bản công cụ cần dùng.
- Tạo metadata phát hành như version, commit label hoặc thông tin build.
- Sinh file dotenv để truyền biến không nhạy cảm cho các job ở stage sau.
- Thực hiện preflight check đối với điều kiện môi trường mà pipeline cần.

Ví dụ kiểm tra đầu vào:

```yaml
preflight:
  stage: .pre
  script:
    - test -f package.json
    - test -f package-lock.json
    - echo "Required project files are present"
```

Nếu một lệnh kiểm tra thất bại, job `preflight` thất bại. Các job ở stage thông thường dùng hành vi mặc định `when: on_success` sẽ bị bỏ qua. Job `.post` được cấu hình `when: always` vẫn có thể chạy để thu thập chẩn đoán. Điều này phù hợp với điều kiện tiên quyết thực sự bắt buộc.

### Tạo metadata dùng chung bằng dotenv artifact

Job `.pre` có thể tạo thông tin đơn giản rồi xuất ra file dotenv. GitLab đọc file này và cung cấp các biến cho những job phù hợp ở các stage sau:

```yaml
prepare_version:
  stage: .pre
  script:
    - VERSION="build-${CI_COMMIT_SHORT_SHA}"
    - printf 'APP_VERSION=%s\n' "$VERSION" > build.env
  artifacts:
    reports:
      dotenv: build.env

build_app:
  stage: build
  script:
    - echo "Building version $APP_VERSION"
    - npm run build
```

Trong ví dụ, `prepare_version` tạo biến `APP_VERSION` từ mã commit. `build_app` có thể dùng biến này khi chạy ở stage sau. File dotenv không phải nơi lưu bí mật; chỉ đưa vào đó những giá trị không nhạy cảm và phù hợp với quy tắc định dạng dotenv của GitLab.

### Những giới hạn cần nhớ với `.pre`

Các job cùng thuộc `.pre` có thể chạy song song khi có runner phù hợp. Không nên giả định job khai báo trước trong YAML sẽ hoàn tất trước job khai báo sau. Nếu hai công việc có phụ thuộc thực sự, cần thể hiện phụ thuộc bằng `needs` và cấu hình artifact phù hợp, hoặc tổ chức chúng trong một job theo thứ tự rõ ràng.

`.pre` không tạo ra một shell dùng chung cho toàn pipeline. Mỗi job có môi trường và tiến trình thực thi riêng; biến shell, thư mục hiện hành hoặc tiến trình nền của job `.pre` không tự động tồn tại trong job tiếp theo. Muốn truyền dữ liệu, hãy dùng artifact, dotenv report, cache hoặc một hệ thống lưu trữ ngoài phù hợp.

## 3. Stage `.post`: tổng hợp và dọn dẹp ở cuối pipeline

`.post` là stage cuối của pipeline, phù hợp với công việc hậu xử lý sau các stage thông thường:

- Tổng hợp trạng thái, báo cáo hoặc metadata kết quả.
- Thu thập file chẩn đoán và log cần giữ lại.
- Dọn dẹp môi trường preview hoặc tài nguyên tạm được tạo trong pipeline.
- Ghi nhận thông tin kết thúc của một quy trình build hoặc phát hành.

Ví dụ tạo báo cáo cuối pipeline:

```yaml
collect_pipeline_report:
  stage: .post
  when: always
  script:
    - echo "Pipeline $CI_PIPELINE_ID finished"
    - echo "Commit $CI_COMMIT_SHORT_SHA"
  artifacts:
    when: always
    paths:
      - reports/
    expire_in: 1 week
```

`when: always` yêu cầu job chạy dù các job ở stage trước thành công hay thất bại, miễn là pipeline vẫn được thực thi và job có thể được lập lịch. Đây là thiết lập hữu ích cho báo cáo hoặc thu thập chẩn đoán sau lỗi. Nếu không đặt `when: always`, job thường dùng mặc định `on_success` và có thể bị bỏ qua khi một job trước đó thất bại.

`artifacts: when: always` có ý nghĩa riêng: GitLab cố gắng lưu artifact của chính job này dù script của nó thành công hay thất bại. Nó không thay thế `when: always` ở cấp job. Nếu muốn job `.post` chạy sau khi stage trước thất bại, cần cấu hình điều kiện chạy của job; nếu muốn file đầu ra của job `.post` được lưu cả khi script lỗi, cấu hình thêm `artifacts: when: always`.

### Dọn dẹp tài nguyên tạm

Giả sử pipeline tạo một môi trường preview cho merge request. Có thể khai báo job dọn dẹp ở `.post`:

```yaml
cleanup_preview:
  stage: .post
  when: always
  script:
    - ./ci/cleanup-preview.sh "$CI_COMMIT_REF_SLUG"
```

Script dọn dẹp cần có khả năng xử lý trường hợp tài nguyên chưa từng được tạo, đã bị xóa hoặc không còn truy cập được. Nếu lệnh cleanup thất bại, job cũng có thể thất bại; hãy quyết định rõ việc đó có nên ảnh hưởng trạng thái pipeline hay không. Với công việc dọn dẹp chỉ mang tính best-effort, có thể dùng `allow_failure: true` và vẫn ghi log để người vận hành biết thao tác chưa hoàn tất.

`when: always` không phải cơ chế bảo đảm dọn dẹp trong mọi tình huống. Khi pipeline bị hủy, runner mất kết nối hoặc job không thể được lập lịch, job `.post` có thể không thực thi. Tài nguyên có vòng đời dài nên có thêm thời hạn tự hết hạn hoặc cơ chế dọn dẹp định kỳ ở hạ tầng quản lý.

## 4. Hành vi khi job trước thất bại

Mặc định, job GitLab có `when: on_success`. Job chỉ chạy khi các job cần thiết ở những stage trước thành công. Điều này cũng ảnh hưởng đến `.post`:

```yaml
stages:
  - verify
  - build

unit_tests:
  stage: verify
  script:
    - npm test

build_app:
  stage: build
  script:
    - npm run build

final_report:
  stage: .post
  script:
    - echo "Write final report"
```

Nếu `unit_tests` thất bại, `build_app` bị bỏ qua theo mặc định và `final_report` cũng có thể bị bỏ qua vì đang dùng `on_success`. Muốn báo cáo vẫn chạy sau lỗi, hãy viết:

```yaml
final_report:
  stage: .post
  when: always
  script:
    - echo "Write final report, including failed jobs"
```

`when: always` cho phép job chạy bất kể trạng thái các job trước, nhưng script vẫn cần tự kiểm tra dữ liệu đầu vào có tồn tại hay không. Ví dụ, nếu `build_app` bị bỏ qua thì file build artifact có thể không tồn tại; job báo cáo phải xử lý trường hợp đó mà không nhầm thành lỗi không dự kiến.

## 5. Quan hệ giữa `.pre`, `.post` và `needs`

Khi không có quan hệ `needs`, pipeline chủ yếu tuân theo thứ tự stage: `.pre`, các stage thông thường theo thứ tự khai báo, rồi `.post`. `needs` tạo đồ thị phụ thuộc trực tiếp và cho phép job bắt đầu ngay khi các job được chỉ định đã hoàn tất, thay vì chờ toàn bộ stage trước.

Ví dụ:

```yaml
stages:
  - verify
  - build
  - deploy

lint:
  stage: verify
  script:
    - npm run lint

unit_tests:
  stage: verify
  script:
    - npm test

build_app:
  stage: build
  needs:
    - job: lint
  script:
    - npm run build

final_report:
  stage: .post
  when: always
  needs:
    - job: lint
    - job: unit_tests
    - job: build_app
  script:
    - echo "Summarize all required jobs"
```

Trong ví dụ, `build_app` chỉ khai báo phụ thuộc vào `lint`, nên không cần chờ `unit_tests` hoàn tất mới bắt đầu. Đây là cách minh họa việc job có thể chạy sớm khi đủ dependency. Trong pipeline phát hành thực tế, nếu build phải chờ kiểm thử thành công, hãy thêm `unit_tests` vào `needs` của `build_app`. `final_report` khai báo các job cần tổng hợp để thể hiện rõ nguồn dữ liệu của báo cáo. Khi thiết kế job `.post`, hãy kiểm tra đồ thị `needs`: nếu chỉ phụ thuộc vào một job đã hoàn tất, job có thể không cần chờ những công việc không nằm trong danh sách phụ thuộc. Nếu mục tiêu là tổng hợp toàn bộ pipeline, cần thể hiện đủ các phụ thuộc liên quan hoặc dùng stage ordering mặc định mà không tạo đường tắt ngoài ý muốn.

Đặc biệt, `needs: []` cho phép job bắt đầu ngay khi pipeline được tạo, bất kể stage thông thường. Không đặt cấu hình này vào job `.post` nếu mục tiêu của job là đợi đến cuối pipeline. `needs` cũng ảnh hưởng đến việc tải artifact: với `needs`, chỉ artifact từ những job được khai báo phù hợp mới được tải xuống theo cấu hình của dependency.

## 6. Phân biệt stage đặc biệt với các hook của job

`.pre`, `.post`, `before_script` và `after_script` đều gắn với thời điểm thực thi, nhưng phạm vi khác nhau:

| Thành phần | Phạm vi | Thời điểm | Mục đích phù hợp |
|---|---|---|---|
| `.pre` | Toàn pipeline, là một stage chứa các job độc lập. | Trước các stage thông thường. | Kiểm tra điều kiện và chuẩn bị dữ liệu đầu pipeline. |
| `.post` | Toàn pipeline, là một stage chứa các job độc lập. | Sau các stage thông thường. | Báo cáo, thu thập kết quả và dọn dẹp ở cuối pipeline. |
| `before_script` | Một job. | Trước `script` của chính job đó. | Chuẩn bị công cụ, đăng nhập dịch vụ hoặc thiết lập môi trường cho job. |
| `after_script` | Một job. | Sau `script` của chính job đó. | Dọn dẹp cục bộ hoặc thu thập log của job. |

Job `.pre` không tự thiết lập shell hoặc thư mục cho các job khác. Nếu nhiều job đều cần cài dependency, có thể dùng `default: before_script` hoặc một cơ chế cache phù hợp thay vì tạo một job `.pre` chỉ để chạy `npm ci` rồi kỳ vọng các job sau dùng chung `node_modules`.

Tương tự, `.post` là một job riêng có runner, thời gian thực thi, log và trạng thái riêng. `after_script` là phần hậu xử lý trong vòng đời một job; nó chạy trong shell context riêng và lỗi ở đó không thay đổi trạng thái job. Chọn `.post` khi cần một công việc tổng kết cấp pipeline; chọn `after_script` khi cần thao tác gắn với một job cụ thể.

## 7. Kết hợp `rules` với stage đặc biệt

`.pre` và `.post` chỉ xác định vị trí trong pipeline. Chúng không quyết định pipeline có được tạo hay không, và cũng không tự giới hạn job theo branch hoặc loại pipeline. Có thể dùng `rules` để chọn khi nào một job đặc biệt xuất hiện.

Ví dụ chỉ tạo job kiểm tra metadata cho merge request:

```yaml
check_mr_metadata:
  stage: .pre
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
    - when: never
  script:
    - ./ci/check-mr-metadata.sh
```

Ví dụ chỉ tạo báo cáo phát hành trên branch mặc định:

```yaml
release_summary:
  stage: .post
  rules:
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
      when: always
    - when: never
  script:
    - ./ci/create-release-summary.sh
```

`workflow: rules` kiểm soát việc tạo pipeline ở cấp pipeline. `rules` trong hai ví dụ kiểm soát việc đưa từng job vào pipeline. Nếu `workflow` không cho phép sự kiện hiện tại tạo pipeline, job `.pre` cũng không có cơ hội chạy.

## 8. Khi nào nên dùng và khi nào không nên dùng?

| Nhu cầu | Cách tổ chức phù hợp | Lý do |
|---|---|---|
| Kiểm tra file bắt buộc trước khi build | Job ở `.pre` | Phát hiện điều kiện thiếu ngay đầu pipeline. |
| Sinh version hoặc metadata cho các stage sau | Job ở `.pre` với dotenv artifact | Truyền giá trị rõ ràng qua cơ chế artifact của GitLab. |
| Chạy lint và test | Stage thông thường như `verify` | Đây là công việc chính của quy trình, không phải chuẩn bị toàn pipeline. |
| Thu thập báo cáo kể cả khi test lỗi | Job ở `.post` với `when: always` và artifact phù hợp | Giúp giữ thông tin chẩn đoán khi pipeline thất bại. |
| Dọn dẹp tài nguyên tạm sau pipeline | Job ở `.post` | Có trạng thái, log và quyền truy cập riêng cho thao tác cleanup. |
| Cài dependency trước từng job | `default: before_script` hoặc cache | Mỗi job có môi trường riêng; `.pre` không chia sẻ filesystem đang chạy. |
| Dọn dẹp sau một job cụ thể | `after_script` | Gắn với vòng đời của chính job đó. |

Không nên đưa mọi công việc chuẩn bị vào `.pre` hoặc mọi thao tác cuối vào `.post`. Nếu công việc thuộc về một job cụ thể, giữ nó trong job đó sẽ làm quan hệ dữ liệu và trách nhiệm rõ ràng hơn. Dùng stage đặc biệt khi công việc thực sự áp dụng ở cấp pipeline.

## 9. Những nhầm lẫn thường gặp

- **Cho rằng phải khai báo `.pre` và `.post` trong `stages`**: GitLab cung cấp sẵn hai stage này.
- **Cho rằng `.pre` chạy trước khi pipeline được tạo**: `workflow` quyết định pipeline có được tạo; `.pre` chạy sau khi pipeline đã tồn tại.
- **Cho rằng các job `.pre` chạy lần lượt theo thứ tự file**: các job cùng stage có thể chạy song song; cần khai báo dependency nếu có quan hệ thứ tự.
- **Cho rằng `.pre` chia sẻ biến shell hoặc file làm việc với job sau**: mỗi job có môi trường riêng; hãy truyền dữ liệu bằng artifact, dotenv hoặc cơ chế lưu trữ phù hợp.
- **Cho rằng `.post` mặc định luôn chạy khi có lỗi**: mặc định `on_success` có thể khiến job bị bỏ qua; dùng `when: always` khi cần xử lý sau thất bại.
- **Nhầm `artifacts: when: always` với `when: always` của job**: một thiết lập điều khiển lưu artifact; thiết lập kia điều khiển việc job có chạy sau lỗi hay không.
- **Cho rằng `.post` bảo đảm cleanup khi pipeline bị hủy**: việc hủy pipeline hoặc runner không sẵn sàng có thể ngăn job thực thi; tài nguyên tạm nên có cơ chế hết hạn dự phòng.
- **Đặt `needs: []` vào job tổng kết cuối pipeline**: job có thể chạy ngay khi pipeline bắt đầu, không còn chờ các stage trước.

## 10. Ghi nhớ

`.pre` và `.post` là hai stage đặc biệt được GitLab cung cấp sẵn. Dùng `.pre` cho kiểm tra và chuẩn bị cấp pipeline; dùng `.post` cho báo cáo, thu thập chẩn đoán và dọn dẹp sau các stage thông thường. Các job trong hai stage vẫn có runner, script và trạng thái riêng. Hãy dùng artifact hoặc dotenv để truyền dữ liệu giữa job, đặt `when: always` khi `.post` cần chạy sau thất bại, và xem xét `needs` để bảo đảm đồ thị phụ thuộc phản ánh đúng thời điểm mong muốn. Phân biệt chúng với `before_script` và `after_script` sẽ giúp cấu hình pipeline dễ hiểu và vận hành đáng tin cậy.
