# Job pending vì runner tag, trạng thái hoặc phạm vi không khớp

Khi một job GitLab CI/CD đã ở trạng thái `pending`, GitLab đang chờ một GitLab Runner đủ điều kiện nhận job. Ở giai đoạn này, các lệnh trong `script` chưa được thực thi. Runner phải đồng thời đáp ứng yêu cầu về tag, trạng thái hoạt động, phạm vi được phép phục vụ project, chính sách bảo vệ ref và sức chứa xử lý. Chỉ cần một điều kiện không thỏa mãn, job có thể tiếp tục chờ; giao diện đôi khi hiển thị thêm thông báo job bị “stuck”.

Bài này hướng dẫn lần theo từng điều kiện để tìm runner phù hợp, sửa cấu hình ở đúng nơi và xác nhận job đã được nhận.

## GitLab chọn runner như thế nào?

Scheduler tìm một runner có thể nhận job theo cấu hình pipeline và chính sách runner. Các điều kiện được xét trên cùng một runner: nhiều runner riêng lẻ không thể ghép tag hoặc quyền truy cập của chúng để cùng đáp ứng một job.

```mermaid
flowchart TD
    A[Job sẵn sàng được lập lịch] --> B{Runner thuộc phạm vi project?}
    B -- Không --> X[Không có runner phù hợp]
    B -- Có --> C{Runner online và không pause?}
    C -- Không --> X
    C -- Có --> D{Runner có đủ mọi tag của job?}
    D -- Không --> X
    D -- Có --> E{Runner được phép chạy ref này?}
    E -- Không --> X
    E -- Có --> F{Còn slot xử lý?}
    F -- Không --> G[Job chờ slot trống]
    F -- Có --> H[Runner nhận job]
```

Vì vậy, thấy một runner đang online trong trang quản trị chưa đủ để kết luận runner đó có thể chạy job đang pending. Cần đối chiếu toàn bộ điều kiện dưới đây.

## 1. Đối chiếu tag của job và runner

GitLab dùng `tags` để chọn runner có khả năng thực thi job. Mỗi tag được khai báo trong job đều phải có mặt trên runner nhận job. Runner có thể mang thêm tag khác; các tag bổ sung không làm job mất khả năng chạy.

Ví dụ job yêu cầu cả `linux` và `docker`:

```yaml
package:
  stage: build
  tags:
    - linux
    - docker
  script:
    - ./build.sh
```

Runner có các tag `linux`, `docker`, `cache` đáp ứng yêu cầu này. Runner chỉ có `linux` hoặc có `docker`, `shell` thì không đáp ứng vì thiếu ít nhất một tag bắt buộc. Các tag phải khớp với giá trị đã cấu hình trong GitLab.

Kiểm tra cấu hình job thực tế, kể cả tag được đặt ở `default: tags`, cấu hình dùng qua `extends` hoặc tệp YAML được `include`. Một job có thể nhận tag mặc định dù phần khai báo riêng của job không có dòng `tags`. Dùng CI Lint hoặc Pipeline Editor để kiểm tra cấu hình đã được GitLab hợp nhất nếu dự án có nhiều tệp cấu hình.

### Job không khai báo tag

Nếu job không có tag, job cần một runner được cấu hình cho phép chạy job không tag (thường hiển thị là **Run untagged jobs**). Nếu tùy chọn này tắt trên tất cả runner có thể phục vụ project, job không tag sẽ không được nhận.

Ngược lại, bật **Run untagged jobs** không giúp runner nhận một job đã khai báo tag mà runner còn thiếu. Với job có tag, runner vẫn phải có đủ tất cả tag đó.

### Cách sửa

- Nếu job cần môi trường cụ thể, thêm các tag còn thiếu vào runner chuyên dụng có đúng executor và công cụ cần thiết.
- Nếu job có thể chạy trên runner hiện có, điều chỉnh `tags` của job cho đúng năng lực runner.
- Nếu job không tag, bật **Run untagged jobs** trên runner phù hợp hoặc gán tag rõ ràng cho job và runner.
- Sau khi sửa, kiểm tra lại tất cả tag của job cùng xuất hiện trên ít nhất một runner đang được phép nhận job.

Không xóa tag chỉ để làm job chạy nếu tag đó đang thể hiện yêu cầu thực tế, chẳng hạn runner Linux, Docker hoặc môi trường triển khai production.

## 2. Kiểm tra trạng thái hoạt động của runner

Runner phải kết nối được với GitLab và không bị tạm dừng. Trong trang **Settings > CI/CD > Runners** của project (tên hoặc vị trí mục có thể thay đổi theo phiên bản GitLab), kiểm tra runner có đang online hay offline và có bị pause hay không. Nếu runner thuộc group hoặc instance, mở trang quản lý tương ứng để xem trạng thái và quyền quản lý.

- **Online:** runner gần đây đã liên hệ với GitLab. Vẫn cần kiểm tra tag, phạm vi, ref và slot xử lý.
- **Offline:** runner không liên hệ được với GitLab trong khoảng thời gian GitLab dùng để đánh giá trạng thái. Kiểm tra máy chủ, dịch vụ runner, mạng, DNS, proxy, TLS và khả năng truy cập GitLab.
- **Paused:** runner đã bị tạm dừng nên không nhận job mới. Chỉ resume khi việc tạm dừng không còn cần thiết và runner được phép phục vụ project.

Trên máy Linux cài GitLab Runner bằng dịch vụ hệ thống, quản trị viên có thể kiểm tra bằng các lệnh:

```bash
sudo gitlab-runner status
sudo gitlab-runner verify
sudo journalctl -u gitlab-runner -n 100 --no-pager
```

`status` cho biết dịch vụ runner trên máy; `verify` kiểm tra khả năng xác minh các runner đã cấu hình với GitLab; log giúp tìm lỗi kết nối hoặc lỗi cấu hình. Nếu runner chạy trong Docker, kiểm tra container và log của container:

```bash
docker ps --filter name=gitlab-runner
docker logs --tail 100 gitlab-runner
```

Tên dịch vụ hoặc container có thể khác theo cách cài đặt. Không đưa runner authentication token, registration token hay secret vào log chia sẻ hoặc nội dung báo lỗi công khai.

Runner online nhưng job vẫn pending thường hướng sự chú ý sang tag, phạm vi, protected ref hoặc sức chứa. Lỗi executor xuất hiện sau khi runner đã nhận job thường khiến job chuyển sang chạy rồi thất bại; đó là nhánh điều tra khác với trường hợp job chưa được runner nhận.

## 3. Xác nhận runner có thuộc phạm vi project

Runner phải được chia sẻ hoặc gán cho đúng project. GitLab có các phạm vi runner phổ biến:

| Loại runner | Phạm vi sử dụng | Điều cần xác nhận |
| --- | --- | --- |
| Project runner | Project được gán trực tiếp | Runner được gán cho đúng project và đang được bật |
| Group runner | Các project thuộc group và phạm vi con được hỗ trợ | Group runner được bật cho project; project nằm trong group phù hợp |
| Instance runner | Các project được quản trị viên cho phép sử dụng | Instance runner được bật ở cấp instance và project không tắt quyền sử dụng |

Trong trang runner của project, kiểm tra runner có thực sự xuất hiện trong danh sách runner khả dụng hay chỉ tồn tại ở một project, group hoặc instance khác. Nếu dự án vừa chuyển group hoặc thay đổi thiết lập sử dụng runner cấp group/instance, xác nhận lại phạm vi sau thay đổi.

Runner có thể online và có tag hoàn toàn phù hợp nhưng vẫn không được scheduler xem là ứng viên nếu runner không được phép phục vụ project đó.

## 4. Kiểm tra chính sách protected runner và ref

Runner được đánh dấu **Protected** chỉ nhận job chạy trên protected branch hoặc protected tag theo chính sách GitLab. Ví dụ runner chuyên dùng để triển khai production được bảo vệ, trong khi pipeline hiện tại chạy trên một feature branch chưa được bảo vệ. Khi đó, runner không đủ điều kiện nhận job dù tag khớp và trạng thái online.

Đối chiếu ba thông tin:

1. Ref của pipeline là branch hay tag nào?
2. Ref đó có được đánh dấu protected trong **Settings > Repository > Protected branches/tags** hay không?
3. Runner có bật tùy chọn **Protected** hay không?

Nếu job cần triển khai production, giữ runner production ở chế độ protected và chạy job trên ref được bảo vệ theo quy trình phát hành của dự án. Nếu job chỉ cần kiểm thử trên feature branch, dùng runner kiểm thử phù hợp với chính sách đó. Không bỏ bảo vệ runner production chỉ để giải quyết một job pending.

## 5. Kiểm tra sức chứa và giới hạn chạy đồng thời

Runner có thể online, đúng tag và đúng phạm vi nhưng đang bận toàn bộ slot. Khi tất cả slot chạy job đã được sử dụng, job mới tiếp tục chờ đến khi có slot trống.

Với GitLab Runner tự quản lý, kiểm tra các giới hạn trong cấu hình runner:

- `concurrent` giới hạn tổng số job mà tiến trình GitLab Runner có thể chạy đồng thời.
- `limit` giới hạn số job đồng thời của một runner được khai báo trong cấu hình.
- Kiểm tra danh sách job đang chạy, tài nguyên máy chủ và cấu hình autoscaling nếu runner tạo máy thực thi theo nhu cầu.

Ví dụ, nếu `concurrent` được đặt thấp hơn số job đến cùng lúc, các job vượt quá số slot sẽ chờ dù runner vẫn online. Chỉ tăng giới hạn khi máy chủ, executor và hạ tầng có đủ CPU, bộ nhớ, dung lượng lưu trữ và năng lực mạng. Tăng giới hạn quá cao có thể làm các job chậm hơn hoặc khiến máy runner quá tải.

Nếu runner không còn slot, chờ job hiện tại hoàn tất hoặc điều chỉnh năng lực xử lý theo tải thực tế. Nếu runner có vẻ rảnh nhưng job vẫn pending, tiếp tục đối chiếu tag, phạm vi và protected ref thay vì chỉ tăng `concurrent`.

## Quy trình chẩn đoán theo thứ tự

Thực hiện các bước sau trên đúng job đang pending:

1. Mở job và đọc thông báo trạng thái. Ghi lại project, pipeline, branch/tag và tên job.
2. Kiểm tra cấu hình CI/CD đã hợp nhất để xác định chính xác danh sách `tags` mà job yêu cầu.
3. Trong danh sách runner khả dụng của project, tìm một runner duy nhất có đủ mọi tag bắt buộc.
4. Với runner đó, kiểm tra online/offline, trạng thái pause và quyền chạy job không tag nếu job không khai báo tag.
5. Xác nhận runner thuộc phạm vi project và không bị giới hạn bởi thiết lập group hoặc instance.
6. Đối chiếu protected runner với branch/tag của pipeline.
7. Kiểm tra slot chạy đồng thời và log runner nếu mọi điều kiện trước đó đều đúng.
8. Sửa điều kiện không khớp ở nơi quản lý tương ứng, sau đó chạy lại pipeline để xác nhận.

Bảng dưới đây giúp khoanh vùng nhanh từ triệu chứng:

| Triệu chứng | Nguyên nhân thường gặp | Hướng kiểm tra |
| --- | --- | --- |
| Không có runner online | Dịch vụ runner dừng, máy chủ mất kết nối hoặc runner bị pause | Trạng thái dịch vụ, kết nối GitLab và cờ pause |
| Có runner online nhưng job vẫn pending | Thiếu một hoặc nhiều tag, sai phạm vi hoặc protected ref không phù hợp | So sánh toàn bộ tag; xác nhận project/group/instance và ref |
| Job không có `tags` vẫn pending | Không runner phù hợp nào cho phép chạy job không tag | Tùy chọn **Run untagged jobs** |
| Job chỉ pending vào giờ cao điểm | Tất cả slot runner đang bận hoặc giới hạn đồng thời quá thấp | Job đang chạy, `concurrent`, `limit` và tài nguyên máy |
| Runner hiện trong group nhưng project không sử dụng được | Group runner chưa được bật cho project hoặc project không thuộc phạm vi đó | Thiết lập runner ở group và project |
| Job trên feature branch không được runner production nhận | Runner production chỉ nhận protected branch/tag | Thiết lập protected của runner và ref pipeline |

## Ví dụ xử lý

### Trường hợp A: job yêu cầu tag runner không có

Job khai báo:

```yaml
deploy_staging:
  stage: deploy
  tags:
    - linux
    - docker
    - staging
  script:
    - ./deploy-staging.sh
```

Runner đang online có tag `linux`, `docker` nhưng thiếu `staging`. Job sẽ không được runner này nhận. Nếu runner đó thực sự được phép triển khai staging, bổ sung tag `staging` trong cấu hình runner. Nếu runner không có quyền hoặc không có công cụ triển khai staging, giữ nguyên yêu cầu của job và chọn runner staging phù hợp.

### Trường hợp B: job không tag nhưng runner từ chối job không tag

Job chỉ có `script` và không khai báo `tags`. Runner đã gán cho project nhưng tùy chọn **Run untagged jobs** đang tắt. Bật tùy chọn trên runner thích hợp, hoặc gán tag rõ ràng cho job và cấu hình tag tương ứng trên runner. Chọn cách phù hợp với chính sách phân tách workload của dự án.

### Trường hợp C: runner đúng tag nhưng không nhận feature branch

Runner có đủ tag và online, nhưng được đánh dấu **Protected**. Pipeline chạy trên branch chưa được bảo vệ nên runner không đủ điều kiện. Dùng runner kiểm thử được phép chạy feature branch; giữ runner production protected để giới hạn quyền triển khai.

## Xác nhận sau khi sửa

Sau khi cập nhật YAML hoặc thiết lập runner:

- Xác nhận có ít nhất một runner đáp ứng đồng thời tag, trạng thái, phạm vi và chính sách ref của job.
- Chạy lại pipeline trên đúng branch hoặc tag cần kiểm tra.
- Mở job và xác nhận trạng thái chuyển từ `pending` sang `running`, đồng thời kiểm tra tên runner đã nhận job.
- Theo dõi log để xác nhận job chạy bằng executor và môi trường dự kiến.
- Nếu job vẫn pending, đọc lại thông báo mới nhất và kiểm tra cấu hình CI/CD đã hợp nhất; tránh thay đổi nhiều điều kiện cùng lúc vì sẽ khó xác định nguyên nhân.

Không chia sẻ token runner hoặc secret trong báo cáo chẩn đoán. Với runner dùng cho production, giữ tag, phạm vi project và chính sách protected theo nguyên tắc cấp quyền tối thiểu.

## Ghi nhớ

Job pending vì runner chưa được chọn thành công. Hãy tìm một runner duy nhất có đủ mọi tag của job, đang hoạt động, được phép phục vụ project và ref hiện tại, đồng thời còn slot xử lý. Kiểm tra theo thứ tự đó giúp xác định đúng điểm nghẽn và sửa cấu hình ở đúng nơi.
