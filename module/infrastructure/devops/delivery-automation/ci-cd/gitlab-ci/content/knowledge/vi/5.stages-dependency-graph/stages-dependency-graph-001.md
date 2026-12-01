# Thứ tự thực thi theo stage và các job chạy song song

Một pipeline GitLab CI/CD thường gồm nhiều công việc như biên dịch mã nguồn, chạy kiểm thử và đóng gói sản phẩm. Để điều khiển thứ tự các công việc, GitLab cung cấp `stages` và thuộc tính `stage` của từng job. Các job cùng stage có thể được thực thi song song; những stage khác nhau mặc định được xử lý theo thứ tự đã khai báo.

Hiểu cách GitLab lập lịch giúp thiết kế pipeline vừa dễ theo dõi vừa tận dụng được năng lực của GitLab Runner. Khi cần bỏ qua điểm chờ giữa các stage, có thể khai báo quan hệ phụ thuộc trực tiếp bằng `needs` để tạo đồ thị thực thi (DAG).

## 1. Stage xác định thứ tự tổng thể

`stages` là danh sách ở cấp cao nhất trong `.gitlab-ci.yml`. Thứ tự phần tử trong danh sách xác định thứ tự mặc định của các giai đoạn. Mỗi job chọn một giai đoạn bằng thuộc tính `stage`:

```yaml
stages:
  - build
  - test
  - package
  - deploy

compile-app:
  stage: build
  script:
    - echo "Compile application"

unit-tests:
  stage: test
  script:
    - echo "Run unit tests"

create-package:
  stage: package
  script:
    - echo "Create package"

deploy-staging:
  stage: deploy
  script:
    - echo "Deploy to staging"
```

Trong ví dụ, pipeline đi theo thứ tự `build` → `test` → `package` → `deploy`. GitLab bắt đầu một stage sau khi các job cần thiết của stage trước đã hoàn tất thành công. Theo cách tổ chức mặc định này, stage tạo ra một ranh giới đồng bộ: job ở stage sau chờ các job của stage trước kết thúc.

Nếu job không khai báo `stage`, GitLab xếp job vào stage mặc định `test`. Nếu dự án không khai báo danh sách `stages`, GitLab sử dụng các stage mặc định `.pre`, `build`, `test`, `deploy` và `.post`. Các job thuộc `.pre` chạy trước các stage thông thường; các job thuộc `.post` chạy sau cùng. Khi tự khai báo `stages`, cần bảo đảm mọi giá trị `stage` mà job sử dụng đều nằm trong danh sách đó.

## 2. Các job cùng stage có thể chạy song song

Các job cùng thuộc một stage không cần chờ nhau hoàn tất. GitLab có thể giao chúng cho những Runner phù hợp cùng lúc, miễn là có đủ năng lực thực thi. Ví dụ, ứng dụng có phần API và giao diện web có thể được biên dịch trong hai job riêng:

```yaml
stages:
  - build
  - test

build-api:
  stage: build
  script:
    - echo "Build API"

build-web:
  stage: build
  script:
    - echo "Build web application"

test-api:
  stage: test
  script:
    - echo "Test API"

test-web:
  stage: test
  script:
    - echo "Test web application"
```

Hai job `build-api` và `build-web` cùng ở stage `build`, vì vậy GitLab có thể chạy chúng song song. Sau khi các job trong stage `build` hoàn tất thành công, GitLab bắt đầu stage `test`; hai job kiểm thử cũng có thể chạy song song với nhau.

```mermaid
flowchart TD
    A[Pipeline bắt đầu] --> B[build-api]
    A --> C[build-web]
    B --> D{Stage build hoàn tất?}
    C --> D
    D --> E[test-api]
    D --> F[test-web]
    E --> G[Pipeline hoàn tất]
    F --> G
```

Sơ đồ cho thấy các job trong cùng stage là những nhánh độc lập, nhưng stage tiếp theo vẫn phải chờ ranh giới đồng bộ của stage trước. Thứ tự bắt đầu hoặc kết thúc giữa `build-api` và `build-web` không được bảo đảm; một job có thể hoàn tất sớm hơn job còn lại.

## 3. Song song phụ thuộc vào Runner và tài nguyên

Việc đặt nhiều job trong cùng stage cho phép chạy song song, nhưng không có nghĩa tất cả chắc chắn bắt đầu cùng một thời điểm. GitLab đưa job vào hàng đợi và phân công cho Runner phù hợp. Khả năng chạy đồng thời phụ thuộc vào:

- Số lượng Runner đang hoạt động và được phép nhận job của dự án.
- Giới hạn `concurrent` và `limit` được cấu hình cho Runner.
- `tags` của job và những tag Runner có thể nhận.
- Tài nguyên máy như CPU, bộ nhớ, dung lượng đĩa và năng lực mạng.
- Thời gian job đang chiếm Runner và các job khác đang chờ.

Ví dụ, nếu stage `build` có bốn job nhưng chỉ có một Runner với khả năng chạy một job tại một thời điểm, các job vẫn được xếp cùng stage nhưng sẽ lần lượt chờ đến lượt. Nếu có hai Runner phù hợp và mỗi Runner còn một slot, tối đa hai job có thể chạy đồng thời. Khi tất cả job của stage đã hoàn tất, GitLab mới chuyển sang stage tiếp theo theo quy tắc mặc định.

Vì vậy, khi quan sát pipeline, cần phân biệt **khả năng song song do cấu hình** với **mức song song thực tế do Runner cung cấp**. Nếu nhiều job thường xuyên ở trạng thái `pending`, hãy kiểm tra Runner, tag và giới hạn thực thi trước khi thay đổi cấu trúc stage.

## 4. Điều gì xảy ra khi một job thất bại?

Theo mặc định, nếu một job thất bại, pipeline chuyển sang trạng thái thất bại và các stage tiếp theo không được chạy. Những job khác đã bắt đầu trong cùng stage vẫn có thể tiếp tục cho đến khi kết thúc hoặc bị hủy theo trạng thái và cấu hình pipeline. Điều này giúp tránh triển khai một phiên bản khi bước kiểm thử hoặc build bắt buộc chưa đạt.

Ví dụ, nếu `build-api` thành công nhưng `build-web` thất bại, stage `test` sẽ không bắt đầu theo luồng stage mặc định. Cần mở log của `build-web` để xác định lệnh lỗi. Nếu một công việc được phép thất bại mà không chặn pipeline, có thể cấu hình `allow_failure: true` cho job đó; chỉ nên dùng khi kết quả thất bại thực sự không phải điều kiện bắt buộc để đi tiếp.

```yaml
lint-advisory:
  stage: test
  allow_failure: true
  script:
    - echo "Run advisory lint"
```

Job trên là một ví dụ về bước kiểm tra mang tính khuyến nghị. Nếu job thất bại, GitLab đánh dấu đó là lỗi được cho phép và pipeline vẫn có thể tiếp tục. Không nên bật `allow_failure` cho build hoặc kiểm thử quan trọng chỉ để làm pipeline luôn xanh, vì điều đó có thể che giấu lỗi cần xử lý.

## 5. Từ ranh giới stage đến đồ thị phụ thuộc với `needs`

Mô hình stage mặc định dễ hiểu, nhưng đôi khi tạo thời gian chờ không cần thiết. Giả sử `build-api` hoàn tất nhanh trong khi `build-web` cần thêm nhiều phút. Nếu `test-api` chỉ cần kết quả của `build-api`, không nhất thiết phải chờ `build-web` hoàn tất.

Thuộc tính `needs` cho phép khai báo những job mà một job phụ thuộc trực tiếp. GitLab có thể bắt đầu job ngay khi các job được liệt kê trong `needs` hoàn tất, dù một số job khác ở stage trước vẫn đang chạy. Các quan hệ này tạo thành đồ thị có hướng không chu trình (Directed Acyclic Graph, DAG): mỗi mũi tên biểu thị một điều kiện phụ thuộc, không phải một thứ tự chạy cố định giữa mọi job.

```yaml
stages:
  - build
  - test
  - deploy

build-api:
  stage: build
  script:
    - echo "Build API"

build-web:
  stage: build
  script:
    - echo "Build web application"

test-api:
  stage: test
  needs:
    - build-api
  script:
    - echo "Test API after build-api"

test-web:
  stage: test
  needs:
    - build-web
  script:
    - echo "Test web after build-web"

deploy-app:
  stage: deploy
  needs:
    - test-api
    - test-web
  script:
    - echo "Deploy after both tests"
```

Với đồ thị này, `test-api` có thể bắt đầu ngay sau khi `build-api` hoàn tất, kể cả khi `build-web` còn chạy. Tương tự, `test-web` chỉ cần chờ `build-web`. `deploy-app` cần cả hai job kiểm thử hoàn tất nên phải chờ `test-api` và `test-web`.

```mermaid
flowchart LR
    A[build-api] --> C[test-api]
    B[build-web] --> D[test-web]
    C --> E[deploy-app]
    D --> E
```

Khi dùng `needs`, job được lập lịch dựa trên các phụ thuộc đã khai báo. Hãy liệt kê đầy đủ những job thực sự cần hoàn tất trước khi chạy. Nếu thiếu một quan hệ, job có thể bắt đầu sớm hơn dự định. `needs` cũng ảnh hưởng đến việc tải artifact: theo mặc định, job có thể tải artifact từ các job trong danh sách `needs`; có thể đặt `artifacts: false` cho một quan hệ nếu chỉ cần phụ thuộc về thứ tự mà không cần artifact từ job đó.

`needs` không xóa bỏ khái niệm stage. Stage vẫn giúp nhóm và hiển thị các job theo giai đoạn; `needs` tinh chỉnh đường đi và thời điểm khởi chạy giữa các job. Khi pipeline đơn giản, dùng thứ tự stage mặc định thường dễ bảo trì hơn. Khi có thể xác định rõ các phụ thuộc và cần giảm thời gian chờ, DAG là lựa chọn phù hợp.

## 6. Đọc đồ thị pipeline để tìm điểm chờ

Khi pipeline chạy lâu, hãy quan sát thời điểm bắt đầu và kết thúc của từng job thay vì chỉ nhìn tổng thời gian. Một số dấu hiệu giúp xác định điểm nghẽn:

- Nhiều job cùng stage chạy nối tiếp dù có thể độc lập: kiểm tra số Runner, giới hạn concurrency và tag.
- Một job trong stage kết thúc sớm nhưng stage tiếp theo vẫn chờ: xác định job nào còn chạy trong stage hiện tại.
- Một job cần ít đầu vào nhưng phải chờ một job dài không liên quan: xem xét mô hình DAG với `needs`.
- Job ở trạng thái `pending` lâu: kiểm tra Runner phù hợp, tag và năng lực còn trống.
- Job thường xuyên thất bại: đọc log và sửa nguyên nhân trước khi tối ưu thứ tự.

Không phải lúc nào thêm nhiều Runner hoặc thêm `needs` cũng cải thiện pipeline. Song song hóa có thể làm tăng mức sử dụng CPU, bộ nhớ và dịch vụ dùng chung. Nếu các job tranh chấp tài nguyên hoặc chạy trên cùng môi trường không an toàn khi đồng thời, thời gian tổng thể có thể không giảm và kết quả có thể thiếu ổn định.

## 7. Thực hành

Tạo một pipeline có ba stage `build`, `test` và `deploy`. Trong stage `build`, khai báo hai job độc lập `build-api` và `build-web`. Trong stage `test`, khai báo hai job tương ứng `test-api` và `test-web`. Trong stage `deploy`, tạo `deploy-app`. Ban đầu không dùng `needs`; chạy pipeline và quan sát ranh giới chờ giữa các stage cùng khả năng chạy song song của các job trong một stage.

Sau đó, thêm `needs` để `test-api` chỉ phụ thuộc `build-api`, `test-web` chỉ phụ thuộc `build-web`, còn `deploy-app` phụ thuộc cả hai job kiểm thử. Chạy lại pipeline và so sánh thời điểm bắt đầu của các job kiểm thử. Nếu thời gian build hai thành phần khác nhau, bạn có thể quan sát job kiểm thử thành phần nhanh bắt đầu trước khi build thành phần còn lại kết thúc.

Cuối cùng, thử giới hạn năng lực Runner hoặc gắn tag khiến một số job phải chờ. Quan sát trạng thái `pending` và thời điểm job bắt đầu. Ghi lại khác biệt giữa thời gian chờ Runner, thời gian thực thi job và thời gian chờ do quan hệ phụ thuộc. Qua bài thực hành, hãy giải thích vì sao hai job cùng stage có thể chạy song song nhưng không nhất thiết chạy đồng thời trên mọi dự án.
