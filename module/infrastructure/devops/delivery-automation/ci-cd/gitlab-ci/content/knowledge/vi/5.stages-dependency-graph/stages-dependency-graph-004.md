# Phân biệt phụ thuộc thực thi với tải artifact

## Mục tiêu

Sau bài này, bạn có thể phân biệt hai mối quan hệ thường gặp trong `.gitlab-ci.yml`: quan hệ quyết định khi nào một job được phép chạy và quan hệ quyết định job nhận artifact từ đâu. Bạn sẽ biết khi nào dùng `dependencies`, khi nào dùng `needs`, và cách cấu hình để job chỉ chờ đúng những công việc cần thiết.

Bài học thuộc module `DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI`, nơi bạn thực hành thiết kế pipeline GitLab CI/CD từ job, stage, rule và runner đến build, kiểm thử, đóng gói và triển khai. Khi pipeline có nhiều job, hiểu đúng đồ thị thực thi và luồng chuyển artifact giúp bạn rút ngắn thời gian chờ mà vẫn giữ đủ các điều kiện chất lượng trước khi phát hành.

## Hai câu hỏi khác nhau trong một pipeline

Khi một job cần kết quả do job khác tạo ra, hãy xác định riêng hai điều:

- **Job này phải chờ job nào hoàn tất?** Đây là quan hệ thực thi. Nó quyết định thời điểm job có thể bắt đầu.
- **Job này cần nhận những tệp nào từ job khác?** Đây là quan hệ truyền artifact. Nó quyết định những đầu ra nào được GitLab tải vào workspace của job.

Hai quan hệ có liên quan nhưng không đồng nghĩa. Một job có thể phải chờ một job khác mà không cần tải artifact của job đó. Ngược lại, khi tải artifact, job nhận được tệp đầu ra đã lưu từ job tạo ra nó; việc truyền tệp không phải là ý nghĩa duy nhất của quan hệ thực thi.

## Stage tạo thứ tự thực thi cơ bản

GitLab chia pipeline thành các stage theo thứ tự trong `stages`. Nếu job không khai báo `needs`, GitLab xử lý các stage lần lượt: job trong stage sau thường chờ tất cả job cần thiết ở các stage trước hoàn tất thành công hoặc được xử lý theo chính sách `allow_failure`.

Ví dụ, pipeline có ba stage:

```yaml
stages:
  - build
  - test
  - package
```

```mermaid
flowchart LR
    A[Stage build] --> B[Stage test]
    B --> C[Stage package]
```

Trong mô hình này, `package` phải chờ stage `test` hoàn tất. Nếu stage `test` có nhiều job, một job test chạy lâu có thể khiến toàn bộ stage package phải chờ, kể cả khi job package chỉ cần kết quả của một job test cụ thể.

## `dependencies` chọn artifact cần tải

Trong pipeline dùng thứ tự stage thông thường, keyword `dependencies` xác định job hiện tại sẽ tải artifact từ những job nào ở các stage trước. Nó không tạo đường phụ thuộc thực thi và không làm thay đổi thứ tự stage.

Giả sử `build_app` tạo thư mục `dist/`, còn `unit_test` chạy kiểm thử mã nguồn. Job `package_app` cần thư mục `dist/` để tạo gói. Ta có thể viết:

```yaml
stages:
  - build
  - test
  - package

build_app:
  stage: build
  script:
    - mkdir -p dist
    - printf 'Build %s\n' "$CI_COMMIT_SHORT_SHA" > dist/build-info.txt
  artifacts:
    paths:
      - dist/

unit_test:
  stage: test
  script:
    - npm ci
    - npm test

package_app:
  stage: package
  dependencies:
    - build_app
  script:
    - tar -czf app.tar.gz dist/
  artifacts:
    paths:
      - app.tar.gz
```

Ở ví dụ này:

- `build_app` chạy ở stage `build` và lưu `dist/` thành artifact.
- `unit_test` chạy ở stage `test`. Job này không cần nhận artifact từ `build_app` nếu bộ kiểm thử làm việc trực tiếp với mã nguồn.
- `package_app` chạy ở stage `package`. `dependencies: - build_app` yêu cầu GitLab tải artifact của `build_app` vào workspace để lệnh `tar` sử dụng.

Dù chỉ tải artifact từ `build_app`, `package_app` vẫn tuân theo thứ tự stage. Nó phải chờ stage `test` hoàn tất; `dependencies` không cho phép package bắt đầu sớm khi `unit_test` còn chạy.

Nếu không khai báo `dependencies`, job thường tải artifact từ tất cả job ở các stage trước. Nếu chỉ cần artifact từ một vài job, hãy liệt kê rõ các job đó. Nếu job không cần artifact nào, có thể dùng `dependencies: []` để tắt việc tải artifact từ các stage trước.

```yaml
package_without_artifacts:
  stage: package
  dependencies: []
  script:
    - echo "Không cần tải artifact từ stage trước"
```

Điểm cần nhớ: `dependencies` trả lời câu hỏi “tải artifact từ đâu?”. Nó không trả lời câu hỏi “cần chờ job nào để bắt đầu?”.

## `needs` tạo quan hệ thực thi trong đồ thị DAG

Keyword `needs` khai báo các job mà job hiện tại phụ thuộc để được phép chạy. Khi những job được liệt kê hoàn tất, job hiện tại có thể bắt đầu ngay, dù vẫn còn job khác trong stage trước đang chạy. Cách tổ chức này tạo đồ thị phụ thuộc có hướng (DAG — Directed Acyclic Graph) thay cho việc bắt buộc chờ toàn bộ stage trước.

Với `needs`, GitLab cũng có thể tải artifact từ những job được liệt kê. Mỗi mục `needs` có thuộc tính `artifacts` để điều khiển việc truyền tệp:

- `artifacts: true` yêu cầu tải artifact từ job được liệt kê. Đây là giá trị mặc định nếu không ghi thuộc tính này.
- `artifacts: false` vẫn giữ quan hệ chờ thực thi, nhưng không tải artifact từ job đó.

Ví dụ dưới đây có hai job ở stage `test`: `unit_test` và `slow_lint`. Job `package_app` chỉ cần chờ `build_app` và `unit_test`; nó cần artifact từ `build_app`, nhưng không cần artifact từ `unit_test`.

```yaml
stages:
  - build
  - test
  - package

build_app:
  stage: build
  script:
    - mkdir -p dist
    - printf 'Build %s\n' "$CI_COMMIT_SHORT_SHA" > dist/build-info.txt
  artifacts:
    paths:
      - dist/

unit_test:
  stage: test
  script:
    - npm ci
    - npm test

slow_lint:
  stage: test
  script:
    - npm ci
    - npm run lint

package_app:
  stage: package
  needs:
    - job: build_app
      artifacts: true
    - job: unit_test
      artifacts: false
  script:
    - tar -czf app.tar.gz dist/
  artifacts:
    paths:
      - app.tar.gz
```

Đồ thị phụ thuộc của ví dụ:

```mermaid
flowchart LR
    A[build_app] -->|needs| C[package_app]
    A -.->|Tải artifact dist/| C
    B[unit_test] -->|needs| C
    D[slow_lint]
```

Khi `build_app` và `unit_test` hoàn tất, `package_app` có thể bắt đầu mà không cần chờ `slow_lint`. Artifact `dist/` được tải từ `build_app` vì mục đó đặt `artifacts: true`. `unit_test` vẫn là điều kiện thực thi, nhưng artifact của nó không được tải vì đặt `artifacts: false`.

Đây là khác biệt quan trọng: `needs` vừa mô tả các job phải chờ, vừa cho phép chọn artifact từ các job đó. Một job không có trong danh sách `needs` sẽ không tự động trở thành điều kiện chờ của job hiện tại.

Trong ví dụ, `slow_lint` được cố ý bỏ khỏi `needs` để minh họa khả năng chạy sớm. Nếu lint là điều kiện bắt buộc trước khi đóng gói hoặc phát hành, hãy thêm nó vào danh sách `needs`: 

```yaml
package_app:
  stage: package
  needs:
    - job: build_app
      artifacts: true
    - job: unit_test
      artifacts: false
    - job: slow_lint
      artifacts: false
```

Khi đó, `package_app` chỉ bắt đầu sau khi cả ba job được liệt kê hoàn tất. Hãy đưa tất cả kiểm tra bắt buộc vào đồ thị phụ thuộc của job phát hành để tránh bỏ qua một cổng chất lượng.

## So sánh `dependencies` và `needs`

| Tiêu chí | `dependencies` | `needs` |
| --- | --- | --- |
| Mục đích chính | Chọn artifact cần tải từ các job ở stage trước. | Khai báo job phải chờ và tạo luồng thực thi DAG. |
| Thay đổi thời điểm chạy | Không. Job vẫn tuân theo thứ tự stage. | Có. Job có thể chạy khi các job trong `needs` hoàn tất, không cần chờ mọi job ở stage trước. |
| Điều khiển tải artifact | Liệt kê job cần tải; `dependencies: []` tắt tải artifact. | Mỗi mục dùng `artifacts: true/false`; mặc định là `true`. |
| Phạm vi tham chiếu | Job ở các stage trước. | Job trong cùng pipeline ở cùng hoặc stage trước, theo giới hạn của cấu hình GitLab. |
| Khi phù hợp | Pipeline theo stage, chỉ cần giới hạn artifact được chuyển. | Pipeline có thể chạy song song và cần bắt đầu job ngay khi các phụ thuộc cụ thể hoàn tất. |

Hãy chọn keyword theo nhu cầu của job. Nếu chỉ cần giới hạn tệp được tải trong một pipeline tuần tự, `dependencies` thường đủ. Nếu cần thay đổi thời điểm chạy và tạo quan hệ chờ cụ thể, dùng `needs`; dùng thuộc tính `artifacts` của từng mục để quyết định có tải tệp hay không.

**Không kết hợp `needs` và `dependencies` trong cùng một job.** Khi job đã dùng `needs`, hãy cấu hình việc nhận artifact ngay trong từng mục `needs` bằng `artifacts: true` hoặc `artifacts: false`.

## Cách đọc đồ thị và chẩn đoán

Khi pipeline chạy, mở trang chi tiết pipeline để quan sát các job và trạng thái. Với cấu hình stage thông thường, hãy nhìn thứ tự stage và xác định job nào đang giữ stage sau. Với cấu hình `needs`, hãy xem danh sách phụ thuộc của job để biết nó đang chờ những job nào.

| Hiện tượng | Cách kiểm tra |
| --- | --- |
| Job package chờ một job test rất lâu dù đã có build artifact | Nếu dùng stage thông thường, package phải chờ stage test hoàn tất. Nếu muốn chạy sớm, thiết kế `needs` với đúng các job bắt buộc. |
| Job package chạy nhưng không thấy thư mục build | Kiểm tra job tạo artifact có khai báo `artifacts:paths` đúng hay không; kiểm tra `dependencies` hoặc `needs:artifacts` có chọn job tạo artifact không. |
| Job tải nhiều tệp không cần thiết | Thu hẹp danh sách `dependencies`, hoặc đặt `artifacts: false` cho các mục `needs` chỉ cần quan hệ chờ. |
| Job phát hành chạy trước khi kiểm tra bắt buộc xong | Kiểm tra danh sách `needs`; thêm các job kiểm tra bắt buộc vào đồ thị phụ thuộc. |
| Job không bắt đầu dù một phụ thuộc đã xong | Xem các job còn lại trong `needs`; job hiện tại phải chờ tất cả job được liệt kê. Kiểm tra thêm trạng thái pipeline và runner. |

Nếu một job có `needs` nhưng không có artifact từ một job khác, hãy kiểm tra liệu job tạo artifact có được liệt kê trong `needs` và `artifacts` có bật hay không. Nếu dùng `dependencies`, hãy chắc chắn job tạo artifact thuộc stage trước và tên job được viết chính xác.

`needs: []` là trường hợp đặc biệt: job không khai báo phụ thuộc thực thi và có thể bắt đầu ngay khi pipeline được tạo, không chờ các stage trước. Chỉ dùng cách này khi công việc thực sự độc lập với kết quả của các job khác.

## Bài thực hành

1. Tạo pipeline có stage `build`, `test` và `package`; cho `build_app` lưu `dist/` thành artifact.
2. Dùng `dependencies: [build_app]` cho `package_app`; quan sát job package vẫn chờ stage test hoàn tất dù chỉ tải artifact từ `build_app`.
3. Thêm hai job vào stage test, một job kiểm thử nhanh và một job kiểm tra chậm. Chuyển `package_app` sang dùng `needs` với `build_app` và job kiểm thử nhanh.
4. Quan sát package có thể bắt đầu trước khi job kiểm tra chậm kết thúc. Thử đặt `artifacts: false` cho job kiểm thử để xác nhận package vẫn chờ job đó nhưng không tải artifact của nó.
5. Nếu job kiểm tra chậm là cổng chất lượng bắt buộc, thêm job này vào `needs` và xác nhận package chờ đủ các điều kiện.

Qua bài thực hành, bạn sẽ thấy rõ thời điểm chạy job và việc chuyển artifact là hai quyết định cấu hình riêng. Kết hợp đúng stage, `needs` và thiết lập artifact giúp pipeline chạy song song hiệu quả mà vẫn giữ đầy đủ các bước kiểm thử và điều kiện phát hành.
