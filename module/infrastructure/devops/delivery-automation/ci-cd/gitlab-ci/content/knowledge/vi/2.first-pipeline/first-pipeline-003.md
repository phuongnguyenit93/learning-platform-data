# Định nghĩa job đầu tiên với `script` và `stage`

Trong GitLab CI/CD, một pipeline được tạo từ cấu hình trong file `.gitlab-ci.yml`. File này mô tả những công việc cần chạy, thứ tự các giai đoạn và các lệnh thực thi. Đơn vị công việc cơ bản là **job**. Để tạo job đầu tiên, ta đặt tên job ở cấp cao nhất của YAML, khai báo `script` chứa các lệnh cần chạy và dùng `stage` để xác định job thuộc giai đoạn nào.

Bài học này xây dựng một job đơn giản, đọc cấu trúc YAML của job và theo dõi job khi GitLab Runner thực thi. Đây là nền tảng để mở rộng pipeline thành các bước build, kiểm thử, đóng gói và triển khai phần mềm.

## 1. Phân biệt pipeline, stage và job

Ba khái niệm này mô tả ba cấp độ khác nhau của quy trình CI/CD:

- **Pipeline** là toàn bộ lượt chạy CI/CD được GitLab tạo ra cho một sự kiện hoặc một lần chạy thủ công. Pipeline chứa một hoặc nhiều job.
- **Stage** là giai đoạn logic trong pipeline, chẳng hạn `build`, `test` hoặc `deploy`. Danh sách stage xác định thứ tự tổng thể mà các nhóm job được thực hiện.
- **Job** là một đơn vị công việc cụ thể, ví dụ biên dịch mã nguồn, chạy kiểm thử hoặc kiểm tra định dạng. GitLab lập lịch job và giao job cho một GitLab Runner phù hợp.

Một pipeline có thể có nhiều stage; mỗi stage có thể chứa nhiều job. Theo mặc định, các job cùng stage có thể chạy song song. GitLab chuyển sang stage tiếp theo sau khi các job bắt buộc của stage hiện tại hoàn tất thành công. Cơ chế `needs` có thể tạo quan hệ phụ thuộc và thay đổi cách lập lịch, nhưng chưa cần dùng trong job đầu tiên.

Ví dụ, pipeline của một ứng dụng có thể đi qua ba stage:

1. `build`: biên dịch hoặc tạo gói ứng dụng.
2. `test`: chạy kiểm thử để phát hiện lỗi.
3. `deploy`: đưa phiên bản đã kiểm tra lên môi trường đích.

Trong mỗi stage, ta có thể chia công việc thành nhiều job nhỏ. Việc chia như vậy giúp theo dõi log, trạng thái và nguyên nhân lỗi theo từng nhiệm vụ.

## 2. Tạo job đầu tiên trong `.gitlab-ci.yml`

GitLab đọc cấu hình pipeline từ file `.gitlab-ci.yml` ở thư mục gốc của repository. Tạo file này nếu dự án chưa có, sau đó thêm nội dung sau:

```yaml
stages:
  - verify

hello-ci:
  stage: verify
  script:
    - echo "Xin chao tu GitLab CI/CD"
    - echo "Job dau tien da duoc thuc thi"
```

Cấu hình trên khai báo một stage tên `verify` và một job tên `hello-ci`.

### `stages`: khai báo thứ tự giai đoạn

`stages` là một danh sách ở cấp cao nhất của file YAML. Các stage được thực hiện theo thứ tự xuất hiện trong danh sách. Trong ví dụ, pipeline chỉ có một stage là `verify`, phù hợp với mục tiêu chạy thử một job đầu tiên.

Khi dự án không khai báo `stages`, GitLab sử dụng danh sách stage mặc định gồm `.pre`, `build`, `test`, `deploy` và `.post`. Job không khai báo `stage` sẽ được xếp vào stage mặc định `test`. Khi tự khai báo danh sách `stages`, hãy bảo đảm mọi giá trị `stage` mà job sử dụng đều có trong danh sách đó.

### `hello-ci`: tên job

`hello-ci` là tên của job. Tên này chính là khóa YAML nằm ở cấp cao nhất, cùng cấp với `stages`; nó không phải một thuộc tính nằm bên trong một khối `job` khác. Nên chọn tên mô tả hành động, chẳng hạn `lint-source`, `compile-app` hoặc `run-unit-tests`, để người đọc dễ hiểu mục đích của job trong giao diện GitLab.

Không đặt tên job trùng với các từ khóa cấu hình cấp cao nhất mà GitLab dành riêng, chẳng hạn `stages`, `variables`, `workflow`, `include` hoặc `default`.

### `stage`: gắn job vào một giai đoạn

Thuộc tính `stage` nằm bên trong cấu hình của job. Giá trị `verify` cho GitLab biết job `hello-ci` thuộc stage `verify` đã khai báo ở đầu file.

Nếu `stage` không được ghi, GitLab mặc định xếp job vào `test`. Nếu ghi một stage không có trong danh sách `stages` do dự án khai báo, cấu hình pipeline sẽ không hợp lệ. Vì vậy, hãy kiểm tra tên stage ở hai vị trí có khớp nhau hay không.

### `script`: các lệnh của job

`script` xác định những lệnh mà Runner thực thi khi chạy job. Giá trị thường dùng là một danh sách các chuỗi; mỗi phần tử là một lệnh:

```yaml
script:
  - echo "Bat dau kiem tra"
  - echo "Kiem tra da hoan tat"
```

`script` cũng có thể là một chuỗi YAML nhiều dòng. Tuy nhiên, với người mới học, danh sách lệnh thường dễ đọc và dễ xác định lệnh nào gây lỗi hơn.

Các lệnh được chạy trong môi trường thực thi của Runner. Môi trường này phụ thuộc vào executor và hệ điều hành của Runner, vì vậy cú pháp shell hoặc công cụ có sẵn có thể khác nhau giữa các dự án. Ví dụ `echo` thường có trên các shell phổ biến, trong khi lệnh kiểm tra file hoặc cú pháp biến môi trường có thể phụ thuộc hệ điều hành.

Thông thường, lệnh kết thúc với mã thoát `0` được xem là thành công; mã thoát khác `0` báo hiệu lỗi và có thể làm job thất bại. Khi job thất bại, mở log của job để xem lệnh nào chạy cuối cùng và thông báo lỗi mà Runner trả về.

## 3. Mở rộng thành pipeline có nhiều stage

Sau khi hiểu một job, có thể thêm job thứ hai để thấy cách stage điều khiển thứ tự. Ví dụ dưới đây mô phỏng một bước chuẩn bị và một bước kiểm tra:

```yaml
stages:
  - build
  - test

prepare-demo:
  stage: build
  script:
    - echo "Chuan bi buoc build"

check-demo:
  stage: test
  script:
    - echo "Chay buoc test sau build"
```

GitLab thực hiện `prepare-demo` ở stage `build` trước. Khi stage `build` hoàn tất theo quy tắc thành công của pipeline, GitLab mới bắt đầu stage `test` và chạy `check-demo`. Trong ví dụ này, mỗi stage chỉ có một job nên thứ tự dễ quan sát. Nếu một stage có nhiều job, các job đó có thể được chạy song song khi Runner đáp ứng đủ điều kiện.

Hai job ở hai stage khác nhau không tự động chia sẻ hệ thống file hoặc trạng thái tiến trình. Khi một job tạo ra file cần dùng ở job khác, pipeline cần cấu hình cơ chế truyền dữ liệu phù hợp, thường là `artifacts` hoặc `cache` tùy mục đích. Nội dung đó sẽ được triển khai ở bài học chuyên về lưu trữ kết quả và cache.

## 4. Vai trò của GitLab Runner

File `.gitlab-ci.yml` mô tả công việc; GitLab Runner là thành phần nhận job và thực thi các lệnh trong `script`. Khi pipeline được tạo, GitLab đưa job vào hàng đợi và tìm Runner đáp ứng các điều kiện của job.

Với ví dụ đầu tiên, job không khai báo `tags`, do đó cần có Runner đang hoạt động và được phép nhận job không gắn tag. Nếu dự án chỉ có Runner yêu cầu tag cụ thể, job phải khai báo tag phù hợp hoặc quản trị viên cần điều chỉnh cấu hình Runner. Khi không có Runner phù hợp, job thường ở trạng thái `pending` dù cấu hình YAML có thể hợp lệ.

Runner thực thi job bằng executor đã cấu hình, chẳng hạn shell hoặc Docker. Executor quyết định môi trường, hệ điều hành và công cụ có sẵn để chạy lệnh. Vì thế, một job chạy thành công trên Runner Linux chưa chắc chạy được nguyên trạng trên Runner Windows nếu `script` sử dụng lệnh riêng của hệ điều hành.

## 5. Lưu cấu hình và quan sát lần chạy đầu tiên

Sau khi tạo `.gitlab-ci.yml`, lưu file vào repository, commit và push lên GitLab:

```bash
git add .gitlab-ci.yml
git commit -m "Add first GitLab CI job"
git push
```

Khi dự án cho phép tạo pipeline cho sự kiện push và không có quy tắc khác loại trừ nhánh đó, GitLab sẽ đọc file cấu hình và tạo pipeline. Trong giao diện dự án, mở **Build > Pipelines** (tên mục có thể khác đôi chút theo phiên bản giao diện) để xem pipeline mới. Chọn pipeline rồi mở job `hello-ci` để xem trạng thái và log.

Các trạng thái thường gặp gồm:

| Trạng thái | Ý nghĩa |
| --- | --- |
| `pending` | Job đang chờ Runner phù hợp nhận việc. |
| `running` | Runner đang thực thi các lệnh trong `script`. |
| `passed` | Job đã hoàn tất thành công. |
| `failed` | Có lỗi trong quá trình thực thi hoặc một lệnh trả về mã thoát khác `0`. |
| `canceled` | Job đã bị hủy trước khi hoàn tất. |
| `skipped` | Job không được thực thi do điều kiện hoặc cấu hình pipeline. |

Nếu pipeline không xuất hiện, kiểm tra xem file có nằm ở thư mục gốc repository và đã được push hay chưa; đồng thời xem lại thiết lập CI/CD và các quy tắc tạo pipeline. Nếu pipeline xuất hiện nhưng job ở `pending`, kiểm tra Runner. Nếu job ở `failed`, đọc log để xác định lệnh lỗi và sửa `script` hoặc môi trường thực thi tương ứng.

## 6. Những lỗi cấu hình thường gặp

- **Sai thụt lề YAML:** `stage` và `script` phải nằm bên trong job; các lệnh phải nằm bên trong danh sách `script`. YAML dùng khoảng trắng để biểu diễn cấu trúc, không dùng tab để thụt lề.
- **Khai báo stage không khớp:** giá trị `stage` của job phải có trong danh sách `stages` tùy chỉnh.
- **Đặt `stages` bên trong job:** `stages` là cấu hình cấp cao nhất, ngang cấp với tên job.
- **Thiếu `script` hoặc cấu hình thực thi hợp lệ:** một job thông thường cần khai báo `script` để Runner biết phải chạy lệnh nào.
- **Dùng lệnh không có trong môi trường Runner:** kiểm tra executor, hệ điều hành và công cụ được cài đặt trên Runner.
- **Không có Runner phù hợp:** kiểm tra trạng thái Runner, quyền sử dụng Runner và tag của job nếu có.

Có thể kiểm tra cấu hình trước khi push bằng CI Lint trong GitLab. CI Lint giúp phát hiện lỗi cú pháp và một số vấn đề cấu hình; việc lint thành công không bảo đảm mọi lệnh trong `script` sẽ chạy thành công trên Runner thực tế.

## 7. Thực hành

Tạo file `.gitlab-ci.yml` chỉ với một stage `verify` và job `hello-ci` như ví dụ ở phần 2. Push thay đổi lên một nhánh có bật pipeline, sau đó mở log của job và xác nhận cả hai dòng thông báo xuất hiện.

Tiếp theo, thử thay đổi tên job thành `check-pipeline`, đổi stage thành `test` và cập nhật danh sách `stages` tương ứng. Chạy lại pipeline để quan sát rằng tên job hiển thị trong giao diện thay đổi, còn cách GitLab phân nhóm và thực thi job vẫn dựa trên `stage`.

Cuối cùng, thử thêm một lệnh có chủ đích trả về mã thoát khác `0` trong `script`, chạy pipeline và xem trạng thái job cùng log. Sau khi quan sát, xóa lệnh gây lỗi để khôi phục job thành công. Thực hành này giúp liên hệ kết quả của lệnh với trạng thái job mà GitLab hiển thị.
