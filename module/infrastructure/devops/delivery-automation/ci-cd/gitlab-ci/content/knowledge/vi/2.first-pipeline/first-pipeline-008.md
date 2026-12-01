# Mở rộng ví dụ thành kiểm thử rồi tạo sản phẩm đóng gói

## Mục tiêu

Sau bài này, bạn có thể mở rộng pipeline cơ bản thành ba giai đoạn: kiểm thử mã nguồn, tạo bản build và đóng gói sản phẩm. Bạn sẽ biết cách dùng `artifacts` để chuyển kết quả build giữa các job, kiểm tra điều kiện để pipeline đi tiếp và tải gói đầu ra từ GitLab.

Bài học thuộc module `DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI`, tập trung thực hành thiết kế pipeline GitLab CI/CD bằng `.gitlab-ci.yml`. Trong module này, job, stage, rule và runner kết hợp để tự động hóa build, kiểm thử, đóng gói và triển khai; ví dụ dưới đây hoàn thiện bước kiểm thử và đóng gói trước khi bạn học các luồng phát hành phức tạp hơn.

## Luồng công việc

Ta giả sử repository chứa một ứng dụng Node.js với `package.json` và `package-lock.json`. Trong `package.json`, dự án đã định nghĩa hai script:

- `npm test` chạy bộ kiểm thử tự động và trả mã thoát khác 0 nếu có kiểm thử thất bại.
- `npm run build` tạo thư mục `dist/` chứa các tệp đã build, sẵn sàng để đóng gói.

Pipeline sẽ thực hiện ba giai đoạn theo thứ tự:

1. **test:** cài các dependency đúng theo lock file và chạy kiểm thử.
2. **build:** nếu kiểm thử thành công, build ứng dụng và lưu `dist/` thành artifact.
3. **package:** tải artifact từ job build, nén thư mục `dist/` thành `app.tar.gz` rồi lưu gói nén thành artifact của pipeline.

```mermaid
flowchart LR
    A[Commit] --> B[test_app]
    B -->|Thành công| C[build_app]
    C -->|dist/ artifact| D[package_app]
    D --> E[app.tar.gz artifact]
    B -->|Thất bại| F[Pipeline failed]
```

GitLab chạy các stage theo thứ tự khai báo. Với cấu hình mặc định, job ở stage sau chỉ bắt đầu khi các job cần thiết ở stage trước hoàn tất thành công. Vì vậy, nếu `test_app` thất bại, `build_app` và `package_app` sẽ không chạy trong pipeline thông thường này.

## Chuẩn bị repository

Ví dụ cần có cấu trúc gần như sau:

```text
.
├── .gitlab-ci.yml
├── package.json
├── package-lock.json
├── src/
├── test/
└── scripts/
```

Thư mục và tên tệp thực tế phụ thuộc vào ứng dụng. Điều quan trọng là `npm test` phải chạy được bộ kiểm thử, còn `npm run build` phải tạo thư mục `dist/`. Nếu dự án hiện dùng lệnh khác hoặc tạo đầu ra ở thư mục khác, hãy điều chỉnh các lệnh và đường dẫn artifact cho khớp.

`npm ci` cần lock file như `package-lock.json`. Lệnh này cài dependency theo lock file và phù hợp với môi trường CI có thể được tạo mới ở mỗi lần chạy. Ví dụ cũng dùng image `node:22-alpine`; runner của project cần hỗ trợ Docker image, chẳng hạn Docker executor hoặc Kubernetes executor. Nếu runner sử dụng shell executor, hãy dùng môi trường runner đã cài Node.js phù hợp và điều chỉnh cấu hình image.

## Cấu hình pipeline test, build và package

Đặt nội dung sau trong `.gitlab-ci.yml` ở thư mục gốc repository:

```yaml
stages:
  - test
  - build
  - package

default:
  image: node:22-alpine

test_app:
  stage: test
  script:
    - npm ci
    - npm test

build_app:
  stage: build
  script:
    - npm ci
    - npm run build
    - test -d dist
  artifacts:
    paths:
      - dist/
    expire_in: 1 week

package_app:
  stage: package
  dependencies:
    - build_app
  script:
    - tar -czf app.tar.gz dist/
    - ls -lh app.tar.gz
  artifacts:
    name: "app-$CI_COMMIT_SHORT_SHA"
    paths:
      - app.tar.gz
    expire_in: 1 week
```

Cấu hình dùng `default:image` để các job sử dụng cùng môi trường Node.js. Mỗi job có thể được runner thực thi trong một môi trường riêng, vì vậy `test_app` và `build_app` đều chạy `npm ci` để tự chuẩn bị dependency. `package_app` chỉ cần công cụ `tar` và các tệp build đã được tải về.

### Job `test_app` kiểm tra mã nguồn

`test_app` thuộc stage `test`. Runner cài dependency bằng `npm ci`, sau đó chạy `npm test`. Công cụ kiểm thử cần trả mã thoát khác 0 khi phát hiện lỗi để GitLab đánh dấu job là `failed`. Nếu bộ kiểm thử chỉ in thông báo lỗi nhưng vẫn kết thúc với mã 0, pipeline có thể bị đánh dấu thành công dù ứng dụng có lỗi.

Bạn có thể mở job `test_app` trên GitLab để đọc log, xác nhận lệnh kiểm thử đã chạy và xem kiểm thử nào thất bại. Khi job thất bại, hãy xử lý nguyên nhân trước khi xem xét kết quả build và đóng gói.

### Job `build_app` tạo đầu ra và lưu artifact

`build_app` chạy ở stage `build`, sau stage `test`. Job cài dependency, thực thi `npm run build` rồi kiểm tra thư mục `dist/` đã được tạo. Dòng `test -d dist` giúp job báo lỗi sớm nếu script build không tạo đầu ra tại vị trí dự kiến.

Phần `artifacts` yêu cầu GitLab lưu thư mục `dist/` sau khi job hoàn tất. Đường dẫn trong `artifacts:paths` được tính từ thư mục làm việc của repository. `expire_in: 1 week` đặt thời hạn lưu artifact là một tuần theo cấu hình này.

Artifact là đầu ra của job được GitLab lưu lại để tải xuống hoặc chuyển cho job khác. Khi một job kết thúc, thư mục làm việc của runner có thể không còn được dùng cho job tiếp theo; do đó, không nên dựa vào việc các job tự nhìn thấy tệp trong workspace của nhau.

### Job `package_app` nhận artifact và tạo gói

`package_app` chạy ở stage `package`. Khai báo `dependencies: - build_app` yêu cầu GitLab tải artifact từ job `build_app` vào workspace của job này. Nhờ vậy, lệnh `tar` có thể đọc `dist/` dù package job được thực thi trên runner hoặc workspace khác.

Lệnh `tar -czf app.tar.gz dist/` tạo một tệp nén gzip có tên `app.tar.gz`. Phần `artifacts` tiếp theo lưu tệp nén đó lên GitLab. Tên artifact hiển thị được gắn với mã commit rút gọn qua biến `CI_COMMIT_SHORT_SHA`, giúp phân biệt gói được tạo từ các commit khác nhau.

Sau khi pipeline hoàn tất, bạn có thể mở job `package_app` và tải `app.tar.gz` trong khu vực artifacts. Gói này là sản phẩm build có thể chuyển sang bước kiểm tra hoặc triển khai tiếp theo. Việc lưu artifact không tự động triển khai ứng dụng lên môi trường chạy.

## Artifact và cache phục vụ hai mục đích khác nhau

`artifacts` lưu kết quả mà pipeline tạo ra, chẳng hạn `dist/`, báo cáo kiểm thử hoặc gói cài đặt. Chúng có thể được tải xuống từ GitLab hoặc truyền cho job ở stage sau. Trong ví dụ này, `build_app` tạo artifact `dist/`, còn `package_app` nhận nó để tạo `app.tar.gz`.

`cache` chủ yếu tái sử dụng dữ liệu để giảm thời gian chạy, ví dụ thư mục dependency đã tải. Cache có thể không tồn tại trên runner tiếp theo hoặc có thể bị làm mới; vì vậy, không dùng cache làm cơ chế bàn giao sản phẩm build bắt buộc giữa các job. Nếu sau này thêm cache npm, vẫn giữ artifact cho `dist/` và gói phát hành.

## Quan sát kết quả trên GitLab

Sau khi lưu `.gitlab-ci.yml`, commit và push lên GitLab, mở **Build > Pipelines** rồi chọn pipeline gắn với commit đó. Bạn sẽ thấy ba stage `test`, `build` và `package` cùng các job tương ứng.

Khi mọi thứ thành công, kiểm tra theo thứ tự:

1. Mở `test_app`, xác nhận `npm ci` và `npm test` kết thúc thành công.
2. Mở `build_app`, xác nhận lệnh build tạo `dist/` và GitLab tải artifact lên.
3. Mở `package_app`, xác nhận `dist/` có mặt trong workspace, lệnh `tar` tạo `app.tar.gz` và artifact được lưu.
4. Tải `app.tar.gz`, kiểm tra nội dung gói có cấu trúc thư mục mong muốn.

Để kiểm tra gói nén trên máy có hỗ trợ `tar`, bạn có thể chạy:

```bash
tar -tzf app.tar.gz
```

Lệnh trên liệt kê nội dung archive mà không giải nén. Nếu cần kiểm tra tệp thực tế, giải nén vào một thư mục tạm rồi đối chiếu với đầu ra trong `dist/`.

## Xử lý lỗi thường gặp

| Hiện tượng | Nguyên nhân cần kiểm tra | Cách xử lý |
| --- | --- | --- |
| `npm ci` thất bại | Thiếu `package-lock.json`, lock file không đồng bộ hoặc dependency không cài được. | Tạo/cập nhật lock file bằng quy trình của dự án rồi commit cùng mã nguồn. |
| `npm test` thất bại | Kiểm thử phát hiện lỗi hoặc script `test` chưa được khai báo. | Đọc log, sửa mã nguồn hoặc cấu hình script; chạy lại kiểm thử trước khi push. |
| `npm run build` không tạo `dist/` | Script build chưa tồn tại, lỗi hoặc ghi đầu ra sang thư mục khác. | Kiểm tra log và sửa script hoặc `artifacts:paths` cho đúng đầu ra. |
| `package_app` không thấy `dist/` | Artifact không được lưu hoặc job package không tải artifact từ job build. | Kiểm tra `artifacts:paths` trong `build_app` và tên job trong `dependencies`. |
| Không tạo được `app.tar.gz` | `dist/` rỗng/không tồn tại hoặc lệnh `tar` gặp lỗi. | Xem log package job và kiểm tra nội dung artifact đầu vào. |
| Không tải được artifact sau một thời gian | Artifact đã hết hạn theo `expire_in` hoặc bị xóa theo chính sách lưu trữ của project. | Chạy lại pipeline hoặc điều chỉnh thời hạn lưu theo nhu cầu của dự án. |

Nếu job ở trạng thái `pending`, hãy kiểm tra runner có hoạt động và đáp ứng yêu cầu của job hay không. Nếu pipeline dừng ở stage test, tập trung vào log `test_app`; nếu dừng ở build hoặc package, lần theo artifact và log của job ngay trước đó.

## Bài thực hành

1. Thêm cấu hình ba stage vào `.gitlab-ci.yml` và kiểm tra YAML bằng CI Lint.
2. Commit và push cấu hình lên một nhánh thử nghiệm.
3. Quan sát pipeline chạy qua `test_app`, `build_app` và `package_app`.
4. Tạo một lỗi kiểm thử có thể tái hiện, push thay đổi và xác nhận pipeline dừng sau stage `test`.
5. Khôi phục kiểm thử, chạy pipeline thành công và tải `app.tar.gz` từ `package_app`.
6. Liệt kê nội dung archive để xác nhận gói chứa đúng đầu ra cần thiết.

Khi hoàn thành, bạn đã có một pipeline kiểm soát chất lượng trước khi tạo sản phẩm đóng gói. Các bài tiếp theo có thể mở rộng quy trình này bằng cache để tăng tốc, báo cáo kiểm thử, quy tắc chạy theo nhánh hoặc merge request, quản lý secrets và triển khai artifact lên môi trường phát hành.
