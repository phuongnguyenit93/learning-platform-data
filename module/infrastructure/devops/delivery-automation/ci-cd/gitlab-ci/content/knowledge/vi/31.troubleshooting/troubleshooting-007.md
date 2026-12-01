# Artifact không được tải vì sai đường dẫn, phụ thuộc hoặc hết hạn

Trong module **DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI**, người học thực hành thiết kế pipeline bằng `.gitlab-ci.yml`, từ job, stage, rule và runner đến build, kiểm thử, đóng gói và triển khai. Artifact giúp chuyển kết quả của một job sang job khác hoặc lưu lại để tải xuống sau pipeline. Khi artifact không xuất hiện ở job nhận, không tải được từ giao diện GitLab hoặc báo đã hết hạn, cần kiểm tra nơi tạo artifact, cách job nhận khai báo phụ thuộc và thời hạn lưu trữ.

## Artifact được tạo và chuyển giữa các job như thế nào?

Artifact là các tệp mà GitLab Runner thu thập từ workspace của job sau khi chạy script. Job khai báo `artifacts:paths` để chỉ ra tệp hoặc thư mục cần lưu. Các đường dẫn này được tính tương đối từ thư mục dự án (`$CI_PROJECT_DIR`), thường là thư mục gốc của repository trong lần chạy job.

Ví dụ, nếu lệnh build tạo `dist/index.html` thì cấu hình `artifacts:paths` phải trỏ đến `dist/`. Khai báo `build/` hoặc `public/` trong khi công cụ thực tế ghi kết quả vào `dist/` sẽ khiến Runner không tìm thấy tệp cần lưu.

```yaml
build_app:
  stage: build
  script:
    - npm ci
    - npm run build
    - test -d dist
    - find dist -maxdepth 3 -type f -print
  artifacts:
    name: "app-$CI_COMMIT_SHORT_SHA"
    paths:
      - dist/
    expire_in: 7 days
```

Trong ví dụ này, job lưu toàn bộ thư mục `dist/` thành artifact có tên gắn với commit. `expire_in` đặt thời hạn lưu bảy ngày. Các lệnh kiểm tra sau build giúp phát hiện trường hợp thư mục đầu ra không tồn tại hoặc không chứa tệp như dự kiến. Ví dụ dùng lệnh shell thường có trên Linux runner; nếu runner dùng hệ điều hành khác, hãy thay lệnh kiểm tra cho phù hợp.

Khi job ở stage sau cần dùng kết quả build, GitLab tải artifact của job tạo ra vào workspace của job nhận. Cách chọn job nguồn phụ thuộc vào cấu hình `dependencies` hoặc `needs`.

## Kiểm tra đường dẫn artifact

Lỗi đường dẫn thường xuất hiện ngay ở job tạo artifact. Trong log của job, tìm phần `Uploading artifacts`. Nếu thấy cảnh báo dạng `no matching files` hoặc thông báo yêu cầu đường dẫn tương đối với working directory, Runner không tìm được tệp khớp với `artifacts:paths`.

Thực hiện lần lượt các bước sau:

1. Xác định chính xác thư mục làm việc và thư mục đầu ra của lệnh build. Kiểm tra log của lệnh build để biết build có hoàn tất hay không.
2. Liệt kê tệp sau build, chẳng hạn `pwd`, `ls -lah` và `find dist -maxdepth 3 -type f -print` trên Linux runner.
3. So sánh đường dẫn thực tế với từng mục trong `artifacts:paths`. Đường dẫn phải tính từ thư mục dự án, không phải từ thư mục mà người viết pipeline đang mở trên máy cá nhân.
4. Sửa `paths` để khớp đầu ra thực tế, rồi chạy lại pipeline và kiểm tra log tải artifact lên.

Ví dụ, nếu build tạo `dist/` nhưng YAML đang khai báo `build/`, hãy sửa thành:

```yaml
artifacts:
  paths:
    - dist/
```

Nếu build tạo tệp ở thư mục con, hãy khai báo đúng đường dẫn tương đối, ví dụ `packages/web/dist/`. Có thể dùng glob để chọn nhiều tệp, nhưng cần kiểm tra mẫu có khớp với cấu trúc thư mục thực tế. Tránh khai báo đường dẫn tuyệt đối hoặc đường dẫn dựa trên vị trí repository trên máy phát triển, vì workspace của Runner có thể nằm ở vị trí khác.

Nếu job build thất bại trước khi tạo đủ đầu ra, artifact cũng có thể không được tải lên. Mặc định artifact được tải lên khi job thành công. Với log phục vụ chẩn đoán, có thể cân nhắc `artifacts:when: always` để lưu log ngay cả khi script thất bại; chỉ dùng cách này khi cần thiết và kiểm tra nội dung được lưu có an toàn hay không.

## Kiểm tra phụ thuộc giữa job tạo và job nhận

Một artifact được lưu thành công vẫn có thể không xuất hiện ở job sau nếu job nhận không tải artifact từ đúng job nguồn.

Với pipeline tổ chức theo stage, `dependencies` cho phép chỉ định những job ở stage trước mà job hiện tại sẽ tải artifact. Ví dụ:

```yaml
stages:
  - build
  - verify

build_app:
  stage: build
  script:
    - npm ci
    - npm run build
  artifacts:
    paths:
      - dist/
    expire_in: 7 days

verify_artifact:
  stage: verify
  dependencies:
    - build_app
  script:
    - test -f dist/index.html
    - echo "Artifact đã có trong workspace của job verify"
```

Ở đây, `verify_artifact` tải artifact từ `build_app`. Nếu cấu hình `dependencies: []`, job sẽ không tải artifact từ job nào. Nếu danh sách `dependencies` bỏ sót `build_app` hoặc ghi sai tên job, thư mục `dist/` sẽ không được chuyển sang job nhận.

Pipeline dùng `needs` có thể tải artifact trực tiếp từ các job được khai báo trong danh sách `needs`. Thuộc tính `artifacts` quyết định có tải artifact của job được chỉ định hay không:

```yaml
verify_artifact:
  stage: verify
  needs:
    - job: build_app
      artifacts: true
  script:
    - test -f dist/index.html
```

Với `needs`, job nhận chỉ tải artifact từ các job được khai báo trong danh sách `needs`; đặt `artifacts: false` sẽ bỏ qua artifact của job tương ứng. Vì vậy, khi chuyển pipeline sang `needs`, hãy rà soát lại danh sách job nguồn và giá trị `artifacts` cho từng mục. Chọn cách cấu hình phù hợp với luồng pipeline và tránh trộn `needs` với `dependencies` trong cùng một job.

Khi kiểm tra, đối chiếu tên job nguồn trong YAML với tên job trên pipeline. Sau đó mở log của job nhận và tìm phần tải artifact. Nếu log không có bước tải từ job nguồn mong đợi, hãy kiểm tra `dependencies` hoặc `needs`; nếu bước tải có chạy nhưng tệp vẫn thiếu, kiểm tra lại đường dẫn mà job nguồn đã lưu và vị trí tệp trong workspace của job nhận.

## Kiểm tra thời hạn lưu artifact

Artifact có thể đã được tạo đúng và truyền đúng giữa các job nhưng không còn tải được vì đã hết hạn. Trường `expire_in` quy định thời gian GitLab giữ artifact, ví dụ:

```yaml
artifacts:
  paths:
    - dist/
  expire_in: 7 days
```

Sau thời hạn này, GitLab có thể xóa artifact và liên kết tải xuống sẽ không còn dùng được. Nếu không khai báo `expire_in`, thời hạn mặc định do cấu hình GitLab của dự án hoặc instance quyết định. Khi cần lưu lâu hơn, hãy chọn thời hạn phù hợp với vòng đời kiểm thử, phát hành và nhu cầu truy xuất của nhóm.

GitLab có tùy chọn giữ artifact của các job thuộc pipeline thành công mới nhất trên một ref. Khi tùy chọn này được bật, artifact của pipeline mới nhất có thể tiếp tục được giữ dù `expire_in` đã trôi qua. Vì vậy, khi điều tra artifact cũ, hãy kiểm tra cả thời hạn trong YAML lẫn cấu hình lưu artifact của dự án; không nên kết luận chỉ dựa trên giá trị `expire_in`.

Nếu artifact đã hết hạn và bị xóa, cách khôi phục thông thường là chạy lại pipeline để tạo artifact mới. Nếu cần tải artifact cho một bản phát hành cũ, hãy xác nhận artifact đó còn tồn tại trước khi phụ thuộc vào liên kết tải xuống. Với đầu ra cần lưu trữ dài hạn, hãy thiết kế quy trình phát hành hoặc lưu trữ riêng thay vì đặt thời hạn artifact CI quá dài mà không có mục đích rõ ràng.

## Quy trình khoanh vùng lỗi

Khi người dùng báo không tải được artifact, hãy lần theo vòng đời từ job tạo đến job nhận hoặc giao diện tải xuống:

| Dấu hiệu | Nguyên nhân cần kiểm tra | Cách xử lý |
|---|---|---|
| Log job tạo báo `no matching files` | `artifacts:paths` sai hoặc lệnh build không tạo đầu ra | Kiểm tra workspace, lệnh build và sửa đường dẫn tương đối |
| Job tạo thành công nhưng không có artifact trong trang job | Cấu hình artifact thiếu, đường dẫn không khớp hoặc bước upload thất bại | Xem phần `Uploading artifacts`, kiểm tra `paths` và lỗi upload |
| Job nhận chạy nhưng không có thư mục/tệp cần dùng | `dependencies` hoặc `needs` thiếu job nguồn, sai tên hoặc tắt tải artifact | Bổ sung job nguồn và bật tải artifact phù hợp |
| Artifact có trên trang job nhưng liên kết tải không còn hoạt động | Artifact đã hết hạn hoặc đã bị xóa theo chính sách lưu trữ | Kiểm tra `expire_in` và cài đặt giữ artifact; chạy lại pipeline nếu cần tạo bản mới |
| Job nhận tải artifact nhưng kiểm tra tệp vẫn thất bại | Job nguồn lưu một cấu trúc thư mục khác với đường dẫn mà job nhận đang dùng | Kiểm tra cấu trúc artifact và điều chỉnh lệnh kiểm tra hoặc đường dẫn |

Một lượt kiểm tra thực tế nên đi theo thứ tự:

1. Mở pipeline đúng commit và xác định job tạo artifact.
2. Xem log build để xác nhận đầu ra được tạo; kiểm tra phần `Uploading artifacts` để xác nhận Runner tìm thấy và tải lên đúng tệp.
3. Mở cấu hình job nhận, kiểm tra `dependencies` hoặc `needs` có tham chiếu đúng job nguồn và cho phép tải artifact.
4. Xem log job nhận để xác nhận GitLab đã tải artifact; kiểm tra vị trí và tên tệp trong workspace trước khi chạy bước sử dụng.
5. Nếu tải từ giao diện GitLab hoặc API, xác nhận artifact còn tồn tại và chưa hết hạn; đối chiếu chính sách lưu trữ của dự án.
6. Chạy lại pipeline sau khi sửa nguyên nhân và xác nhận job nhận sử dụng được đúng tệp.

## Thực hành: sửa một pipeline không tìm thấy artifact

Giả sử pipeline có job `build_frontend` tạo thư mục `dist/`, còn job `publish_preview` cần dùng `dist/index.html`. Job build khai báo `artifacts:paths` là `build/`, trong khi job publish chỉ tải artifact từ `lint_frontend`. Khi chạy, job build báo không tìm thấy tệp khớp với đường dẫn artifact và job publish không có `dist/index.html`.

Hãy sửa theo các bước:

1. Đổi `artifacts:paths` của `build_frontend` thành `dist/` để khớp đầu ra.
2. Nếu pipeline dùng `dependencies`, khai báo `build_frontend` trong danh sách của `publish_preview`. Nếu dùng `needs`, thêm `build_frontend` với `artifacts: true`.
3. Đặt `expire_in` phù hợp với khoảng thời gian cần kiểm thử hoặc tải artifact.
4. Chạy lại pipeline. Xác nhận log job build cho biết artifact được tải lên và log job publish cho biết artifact từ `build_frontend` được tải xuống.
5. Kiểm tra `dist/index.html` trong workspace của `publish_preview` trước khi thực hiện bước publish.

Ví dụ cấu hình hoàn chỉnh theo cách dùng `needs`:

```yaml
stages:
  - build
  - publish

build_frontend:
  stage: build
  script:
    - npm ci
    - npm run build
    - test -f dist/index.html
  artifacts:
    paths:
      - dist/
    expire_in: 7 days

publish_preview:
  stage: publish
  needs:
    - job: build_frontend
      artifacts: true
  script:
    - test -f dist/index.html
    - echo "Sẵn sàng publish preview"
```

Trong pipeline thực tế, thay `npm run build`, đường dẫn `dist/` và lệnh publish bằng công cụ, thư mục đầu ra và quy trình của dự án. Không đưa token, khóa riêng hoặc tệp bí mật vào artifact có thể được tải bởi người không cần quyền truy cập.

## Checklist trước khi kết luận đã sửa lỗi

- [ ] Job tạo artifact hoàn tất và tạo đúng tệp trong workspace.
- [ ] `artifacts:paths` khớp với đường dẫn tương đối từ thư mục dự án.
- [ ] Log `Uploading artifacts` xác nhận tệp được tìm thấy và tải lên.
- [ ] Job nhận tham chiếu đúng job nguồn qua `dependencies` hoặc `needs`.
- [ ] Cấu hình cho phép tải artifact và log job nhận xác nhận đã tải xuống.
- [ ] Artifact chưa hết hạn và thời hạn lưu phù hợp với nhu cầu sử dụng.
- [ ] Pipeline chạy lại thành công và job nhận đọc được tệp cần thiết.
