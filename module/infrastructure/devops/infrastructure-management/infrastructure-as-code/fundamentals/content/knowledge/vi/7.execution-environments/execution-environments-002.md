# Chuỗi tương tác từ cấu hình qua công cụ đến API hạ tầng

Infrastructure as Code (IaC) không trực tiếp tạo máy chủ, mạng hay cơ sở dữ liệu chỉ bằng cách lưu một tệp cấu hình. Để thay đổi hạ tầng, cấu hình phải đi qua một môi trường thực thi, được công cụ IaC phân tích và chuyển thành các thao tác cụ thể, sau đó được provider gửi đến API của nền tảng. Kết quả từ nền tảng được trả về qua các lớp này để công cụ cập nhật state và báo cáo cho người vận hành.

Hiểu chuỗi tương tác đó giúp xác định lỗi nằm ở đâu, biết thành phần nào chịu trách nhiệm về xác thực, phụ thuộc, trạng thái và thao tác API, đồng thời thiết kế pipeline an toàn. Một quy trình thường có các thành phần: mã cấu hình, môi trường chạy, lõi công cụ IaC, provider/plugin, API của nền tảng và state backend.

## 1. Các lớp trong chuỗi thực thi

### Mã cấu hình IaC

Mã cấu hình mô tả trạng thái hạ tầng mong muốn: tài nguyên nào cần có, thuộc tính nào cần thiết lập, quan hệ phụ thuộc ra sao và những giá trị nào được truyền từ môi trường. Ví dụ, cấu hình Terraform có thể khai báo VPC, subnet và máy ảo, cùng các biến như vùng triển khai, dải CIDR và loại máy.

Tệp cấu hình là đầu vào có thể quản lý trong hệ thống kiểm soát phiên bản. Nó thường không chứa thông tin xác thực dài hạn. Thông tin nhạy cảm nên được cung cấp qua cơ chế xác thực của môi trường chạy hoặc hệ thống quản lý bí mật.

### Môi trường thực thi

Môi trường thực thi là nơi lệnh IaC được chạy. Nó có thể là:

- Máy của kỹ sư trong quá trình phát triển và thử nghiệm.
- Runner hoặc agent của hệ thống CI/CD khi kiểm tra pull request hay triển khai.
- Dịch vụ thực thi được quản lý từ xa, nơi công cụ chạy trong môi trường do nền tảng cung cấp.

Môi trường này cung cấp hệ điều hành, phiên bản CLI, provider/plugin, biến môi trường, quyền truy cập mạng, thông tin xác thực và các tệp đầu vào. Hai lần chạy cùng một mã có thể cho kết quả khác nhau nếu phiên bản công cụ, provider, biến môi trường hoặc quyền truy cập khác nhau. Vì vậy, cần kiểm soát các yếu tố ảnh hưởng đến quá trình thực thi.

### Lõi công cụ IaC

Lõi công cụ đọc cấu hình, kiểm tra cú pháp và kiểu dữ liệu, xử lý biến, xây dựng quan hệ phụ thuộc, đối chiếu state và lập kế hoạch thay đổi. Với Terraform, Terraform Core thực hiện phần điều phối này và giao tiếp với provider plugin để đọc hoặc thay đổi tài nguyên.

Lõi công cụ hiểu mô hình cấu hình và kế hoạch. Nó không nhất thiết biết cách gọi từng API riêng của mọi nhà cung cấp. Phần giao tiếp đặc thù được giao cho provider hoặc plugin tương ứng.

### Provider hoặc plugin

Provider là thành phần triển khai cách làm việc với một nền tảng hoặc dịch vụ. Provider định nghĩa những loại tài nguyên, data source, thuộc tính và thao tác mà công cụ có thể sử dụng. Khi cần đọc một subnet hoặc tạo máy ảo, lõi công cụ gọi provider tương ứng; provider chuyển yêu cầu thành các lệnh API phù hợp với nền tảng.

Provider cũng xử lý một phần chi tiết như chuyển đổi kiểu dữ liệu, xác thực thuộc tính, gọi API, chờ thao tác bất đồng bộ và diễn giải lỗi trả về. Hành vi cụ thể phụ thuộc công cụ và provider.

### API và dịch vụ hạ tầng

API là giao diện mà nền tảng cung cấp để tạo, đọc, cập nhật hoặc xóa tài nguyên. API có thể trả về kết quả ngay lập tức hoặc tiếp nhận một yêu cầu dài hạn rồi trả mã theo dõi để client kiểm tra tiến độ. Nền tảng có thể áp dụng giới hạn tốc độ, kiểm tra quyền, kiểm tra quota và xác thực ràng buộc của tài nguyên.

Khi API chấp nhận yêu cầu, điều đó chưa nhất thiết có nghĩa tài nguyên đã sẵn sàng phục vụ ứng dụng. Một số thao tác cần thời gian để hoàn tất hoặc cần các bước kiểm tra tiếp theo.

### State và kết quả thực thi

State lưu thông tin để công cụ liên kết địa chỉ tài nguyên trong cấu hình với đối tượng thực tế được quản lý. State có thể được lưu cục bộ hoặc trong backend dùng chung. Nó giúp công cụ biết tài nguyên nào thuộc phạm vi quản lý, ghi nhận định danh do nền tảng cấp và tính toán thay đổi cho lần chạy tiếp theo.

State không thay thế cấu hình mong muốn và cũng không phải bản sao tức thời hoàn hảo của toàn bộ nền tảng. Công cụ cần đọc dữ liệu từ provider để đối chiếu với trạng thái hiện tại. Kết quả thực thi thường gồm kế hoạch, thông báo, lỗi, output và cập nhật state.

## 2. Luồng từ mã cấu hình đến tài nguyên hạ tầng

Một lần thực thi điển hình có thể được chia thành các giai đoạn sau:

1. **Chuẩn bị môi trường.** Chọn thư mục làm việc, phiên bản CLI, provider, biến đầu vào, thông tin xác thực và backend state.
2. **Khởi tạo.** Công cụ tải hoặc cấu hình provider/module cần thiết và kết nối với backend state. Với Terraform, `terraform init` thường thực hiện các công việc khởi tạo này.
3. **Đọc và đánh giá cấu hình.** Công cụ đọc các tệp, nạp biến, kiểm tra biểu thức, kiểu dữ liệu và tham chiếu giữa tài nguyên.
4. **Đối chiếu trạng thái.** Công cụ đọc state và, tùy quy trình, truy vấn provider để làm mới thông tin về tài nguyên hiện có.
5. **Xây dựng kế hoạch.** Công cụ so sánh trạng thái mong muốn với thông tin hiện tại, sau đó xác định tài nguyên cần tạo, cập nhật, thay thế hoặc xóa.
6. **Rà soát và phê duyệt.** Người có trách nhiệm kiểm tra kế hoạch, môi trường đích, quyền, tác động, chi phí và nguy cơ mất dữ liệu.
7. **Gửi thao tác đến API.** Khi được chấp thuận, lõi công cụ yêu cầu provider thực hiện các thao tác theo đồ thị phụ thuộc. Provider gọi API của nền tảng và chờ kết quả theo cơ chế của dịch vụ.
8. **Ghi nhận kết quả.** Công cụ cập nhật state, hiển thị output và báo cáo thành công hoặc lỗi. Nhóm tiếp tục xác minh dịch vụ thực tế.

```mermaid
flowchart TD
    A[Mã cấu hình IaC] --> B[Môi trường thực thi]
    B --> C[Lõi công cụ IaC]
    C --> D[Đọc cấu hình và state]
    D --> E[Đối chiếu và lập kế hoạch]
    E --> F{Kế hoạch được duyệt?}
    F -- Không --> G[Dừng hoặc sửa cấu hình]
    F -- Có --> H[Provider hoặc plugin]
    H --> I[API nền tảng]
    I --> J[Tạo hoặc cập nhật tài nguyên]
    J --> K[Phản hồi qua provider]
    K --> L[Cập nhật state và output]
    L --> M[Xác minh sau triển khai]
```

Ví dụ với Terraform, các lệnh thường xuất hiện trong luồng này là:

```bash
terraform init
terraform fmt -check
terraform validate
terraform plan -out=change.tfplan
terraform apply change.tfplan
```

Các lệnh trên chỉ minh họa thứ tự công việc. Cấu hình thực tế còn cần provider, backend, biến đầu vào và thông tin xác thực phù hợp. `terraform plan` tạo kế hoạch để rà soát; `terraform apply` thực hiện kế hoạch đã lưu khi được chạy theo cách đó.

## 3. Một yêu cầu tạo tài nguyên đi qua các lớp như thế nào?

Giả sử nhóm cần tạo một subnet trong VPC đã có. Cấu hình tham chiếu đến VPC và khai báo dải địa chỉ của subnet. Chuỗi tương tác có thể diễn ra như sau:

1. Kỹ sư commit cấu hình mô tả subnet và tham chiếu đến VPC.
2. Runner CI/CD lấy đúng phiên bản mã, khởi tạo thư mục Terraform và tải provider AWS theo phiên bản đã khóa.
3. Terraform Core phân tích cấu hình, xác định subnet phụ thuộc vào VPC và đọc state hiện có.
4. Provider AWS truy vấn API để lấy thông tin cần thiết về VPC và các tài nguyên liên quan.
5. Terraform tạo kế hoạch cho biết subnet sẽ được tạo với VPC và CIDR nào.
6. Người rà soát kiểm tra kế hoạch, xác nhận CIDR không chồng lấn và subnet thuộc đúng môi trường.
7. Khi áp dụng, Terraform Core gọi provider AWS; provider gửi yêu cầu tạo subnet đến API AWS.
8. API trả về định danh subnet hoặc thông tin thao tác đang diễn ra. Provider xử lý phản hồi và có thể tiếp tục truy vấn đến khi tài nguyên đạt trạng thái mà thao tác yêu cầu.
9. Terraform ghi nhận định danh và các thuộc tính cần thiết vào state, sau đó báo kết quả cho runner.
10. Pipeline hoặc bước kiểm tra tiếp theo xác minh subnet, route, quyền truy cập và kết nối theo yêu cầu.

Ví dụ này cho thấy mỗi lớp có một trách nhiệm. Mã mô tả kết quả mong muốn; runner cung cấp môi trường; lõi công cụ phân tích và điều phối; provider hiểu API AWS; API tạo tài nguyên; state lưu mối liên hệ để quản lý về sau.

## 4. Xác thực và quyền truy cập trong quá trình thực thi

Provider cần một danh tính có quyền gọi API. Danh tính đó có thể đến từ thông tin xác thực của người dùng, role được gán cho máy hoặc runner, workload identity, hoặc cơ chế xác thực riêng của nền tảng. Cách cụ thể phụ thuộc provider và môi trường chạy.

Một số nguyên tắc quan trọng:

- Ưu tiên danh tính ngắn hạn hoặc cơ chế liên kết danh tính của nền tảng khi có thể.
- Cấp quyền tối thiểu theo phạm vi tài nguyên và thao tác cần thiết.
- Tách quyền lập kế hoạch và quyền áp dụng khi quy trình cần kiểm soát chặt.
- Tránh ghi access key, token hoặc mật khẩu trực tiếp vào mã nguồn, tệp biến được commit hay log.
- Lưu bí mật trong secret manager hoặc kho bí mật của CI/CD; hạn chế người và job có thể đọc.
- Kiểm tra quyền ở đúng tài khoản, subscription, project, vùng và môi trường đích.

Việc xác thực thành công chỉ chứng minh danh tính đã được chấp nhận. API vẫn có thể từ chối thao tác do thiếu quyền trên một tài nguyên, policy tổ chức, quota hoặc điều kiện dịch vụ. Do đó, cần phân biệt lỗi xác thực với lỗi phân quyền và lỗi ràng buộc của tài nguyên.

## 5. State backend và thao tác đồng thời

Trong môi trường nhóm, state thường được lưu ở backend dùng chung để nhiều người hoặc runner có thể truy cập theo quyền được cấp. Backend có thể cung cấp mã hóa, sao lưu, lịch sử phiên bản và cơ chế khóa state.

Khóa state giúp tránh hai tiến trình cùng lúc đọc một trạng thái rồi áp dụng các thay đổi xung đột. Khi công cụ hỗ trợ locking, thao tác ghi state cần giữ khóa trong thời gian thực thi thích hợp. Không nên vô hiệu hóa khóa chỉ để vượt qua lỗi khóa đang tồn tại mà chưa xác định tiến trình nào đang sử dụng state.

State có thể chứa dữ liệu nhạy cảm được provider trả về. Việc đánh dấu một output hoặc biến là `sensitive` không có nghĩa mọi giá trị liên quan được loại khỏi state. Vì vậy, cần giới hạn quyền đọc, mã hóa backend và bảo vệ bản sao state như dữ liệu vận hành quan trọng.

Mỗi môi trường hoặc phạm vi quản lý nên có state phù hợp. Tách state giúp giới hạn tác động của một lần chạy và tránh việc một pipeline dev vô tình quản lý tài nguyên production. Tuy nhiên, cần thiết kế ranh giới state dựa trên quyền sở hữu tài nguyên và vòng đời, không chỉ dựa trên tên môi trường.

## 6. Thực thi cục bộ, trên CI/CD và từ xa

Mã cấu hình có thể giống nhau nhưng môi trường thực thi tạo ra khác biệt về quyền, mạng, phiên bản và khả năng truy vết.

| Môi trường | Đặc điểm | Điều cần chú ý |
|---|---|---|
| Máy kỹ sư | Phản hồi nhanh, thuận tiện thử nghiệm và debug | Phiên bản công cụ, biến cục bộ, thông tin xác thực và khác biệt máy cá nhân |
| CI/CD runner | Có thể chuẩn hóa theo pipeline, gắn với pull request và log triển khai | Quyền của job, secret, runner isolation, phê duyệt và bảo vệ nhánh |
| Dịch vụ thực thi từ xa | Môi trường chạy và state có thể được quản lý tập trung | Quyền truy cập workspace, biến nhạy cảm, chính sách thực thi và vị trí dữ liệu |

Máy cục bộ phù hợp cho học tập và phát triển, nhưng không nên trở thành nơi duy nhất có thể áp dụng production. Pipeline giúp tổ chức quy trình kiểm tra và phê duyệt có thể lặp lại. Dịch vụ thực thi từ xa có thể giảm gánh nặng quản lý runner, nhưng vẫn cần xác định rõ ai được kích hoạt run, ai có quyền phê duyệt và bí mật được cung cấp ra sao.

## 7. Xử lý lỗi và tính bất đồng bộ của API

Không phải mọi lỗi đều phát sinh từ mã cấu hình. Một lần chạy có thể thất bại ở nhiều lớp:

| Lớp | Ví dụ lỗi | Hướng kiểm tra |
|---|---|---|
| Môi trường thực thi | Thiếu CLI, sai phiên bản, không truy cập được mạng | Kiểm tra image runner, PATH, phiên bản và kết nối |
| Cấu hình | Sai cú pháp, thiếu biến, kiểu dữ liệu không hợp lệ | Xem lỗi validate và vị trí cấu hình |
| Provider/plugin | Sai phiên bản, lỗi khởi tạo hoặc lỗi chuyển đổi thuộc tính | Kiểm tra phiên bản provider, log và tài liệu tương thích |
| Xác thực | Credential hết hạn hoặc không được tìm thấy | Kiểm tra nguồn cấp credential và thời hạn |
| Phân quyền | Danh tính không được phép tạo hoặc đọc tài nguyên | Kiểm tra policy, role, scope và quyền trên tài nguyên |
| API nền tảng | Quota, rate limit, xung đột tên hoặc giới hạn dịch vụ | Xem mã lỗi, request ID, quota và trạng thái nền tảng |
| State backend | Không lấy được khóa, lỗi ghi hoặc mất kết nối | Kiểm tra backend, locking, quyền và trạng thái phiên chạy |
| Sau triển khai | Tài nguyên đã tạo nhưng ứng dụng chưa sẵn sàng | Kiểm tra health check, mạng, log và phụ thuộc ứng dụng |

Một số API xử lý yêu cầu bất đồng bộ. Provider có thể gửi yêu cầu, nhận operation ID rồi truy vấn định kỳ cho đến khi nền tảng báo hoàn tất hoặc thất bại. Trong thời gian đó, tài nguyên có thể đang ở trạng thái provisioning và chưa sẵn sàng cho bước tiếp theo.

Nền tảng cũng có thể có độ trễ nhất quán: API tạo tài nguyên đã trả thành công nhưng một API đọc khác chưa thấy ngay kết quả mới. Provider thường có logic chờ hoặc thử đọc lại, nhưng thời gian chờ có giới hạn. Nếu một bước sau thất bại, cần xem tài nguyên nào đã được tạo thành công và state đã ghi nhận gì trước khi thử lại.

Không nên chạy lại một lệnh tạo tài nguyên một cách mù quáng sau lỗi. Trước tiên, kiểm tra API và state để xác định thao tác trước đó đã hoàn tất hay chưa. Lặp lại thao tác không idempotent có thể tạo tài nguyên trùng hoặc phát sinh chi phí.

## 8. Quan sát và truy vết một lần thực thi

Để điều tra và kiểm toán, cần lưu dấu vết từ mã nguồn đến API và kết quả. Một lần thực thi nên có thể trả lời:

- Phiên bản commit hoặc mã cấu hình nào đã được chạy?
- Ai hoặc pipeline nào đã khởi chạy và phê duyệt?
- Phiên bản CLI, provider và module nào được sử dụng?
- Môi trường, tài khoản, subscription, project và state nào bị tác động?
- Kế hoạch dự kiến thay đổi những tài nguyên nào?
- API đã nhận thao tác nào, có request ID hoặc operation ID nào?
- Kết quả cuối cùng là gì và các bước xác minh sau triển khai có đạt không?

Không nên đưa bí mật hoặc dữ liệu nhạy cảm vào log chỉ để tăng khả năng debug. Cần che giá trị nhạy cảm, giới hạn quyền đọc log và state, đồng thời giữ đủ thông tin định danh để liên kết sự kiện giữa pipeline, công cụ và nền tảng.

## 9. Thiết kế một chuỗi thực thi an toàn

Một pipeline IaC có thể tổ chức theo luồng sau:

1. Lấy mã từ commit đã được xem xét và xác định môi trường đích.
2. Dùng phiên bản CLI, provider và module đã khóa hoặc được kiểm soát.
3. Khởi tạo backend state và provider; cấp credential ngắn hạn với quyền tối thiểu.
4. Định dạng, xác thực cấu hình và chạy kiểm tra chính sách.
5. Tạo kế hoạch, lưu kết quả theo cách bảo vệ dữ liệu nhạy cảm.
6. Yêu cầu review hoặc phê duyệt phù hợp với mức ảnh hưởng.
7. Áp dụng đúng kế hoạch được chấp thuận bằng runner có quyền phù hợp.
8. Thu thập kết quả, cập nhật state và ghi log có thể truy vết.
9. Xác minh tài nguyên, ứng dụng, quyền và các chỉ số vận hành.
10. Theo dõi drift và đưa thay đổi lâu dài trở lại mã nguồn.

Với Terraform, có thể tạo tệp kế hoạch bằng `terraform plan -out=change.tfplan` và áp dụng tệp đó bằng `terraform apply change.tfplan`. Tệp kế hoạch có thể chứa dữ liệu nhạy cảm, do đó cần kiểm soát quyền lưu trữ và thời hạn giữ. Không nên chia sẻ tệp kế hoạch như một artifact công khai.

## 10. Những điểm cần ghi nhớ

- Mã cấu hình mô tả trạng thái mong muốn; môi trường thực thi cung cấp CLI, provider, credential, mạng và biến đầu vào.
- Lõi công cụ phân tích cấu hình, đọc state, xây dựng đồ thị phụ thuộc và lập kế hoạch.
- Provider chuyển thao tác của công cụ thành yêu cầu API đặc thù cho nền tảng.
- API có thể xử lý đồng bộ hoặc bất đồng bộ; yêu cầu được chấp nhận chưa chắc đồng nghĩa dịch vụ đã sẵn sàng.
- State liên kết cấu hình với tài nguyên được quản lý và cần được lưu trữ, khóa, sao lưu và bảo vệ đúng mức.
- Lỗi có thể xuất hiện ở môi trường, cấu hình, provider, xác thực, phân quyền, API, state hoặc bước xác minh.
- Pipeline an toàn cần kiểm tra, plan, phê duyệt, apply, ghi nhận kết quả và xác minh sau triển khai.

Khi nắm được đường đi từ cấu hình đến API và quay lại state, nhóm có thể xác định đúng trách nhiệm của từng thành phần, điều tra lỗi nhanh hơn và kiểm soát tốt hơn những thay đổi tác động đến hạ tầng đang vận hành.
