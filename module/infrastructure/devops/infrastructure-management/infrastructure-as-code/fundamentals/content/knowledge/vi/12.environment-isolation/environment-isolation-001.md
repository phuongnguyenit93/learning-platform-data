# Phân biệt môi trường phát triển, kiểm thử và sản xuất

Một hệ thống thường cần nhiều môi trường để nhóm có thể phát triển tính năng, kiểm tra thay đổi và phục vụ người dùng thật. Infrastructure as Code (IaC) giúp mô tả hạ tầng bằng mã để các môi trường có thể được tạo theo cùng một chuẩn. Tuy nhiên, dùng chung mã không có nghĩa là nên dùng chung tài nguyên, state, thông tin xác thực hoặc dữ liệu giữa mọi môi trường.

Phân biệt môi trường đúng cách giúp giảm nguy cơ một thử nghiệm làm ảnh hưởng dịch vụ đang chạy, ngăn thông tin xác thực có quyền thấp truy cập production và cho phép kiểm tra thay đổi trước khi phát hành. Mức cô lập cần dựa trên mức độ rủi ro, yêu cầu bảo mật, chi phí và cách vận hành của hệ thống.

Trong module `DEVOPS_IAC_FUNDAMENTALS`, việc tách môi trường hỗ trợ tái tạo hạ tầng nhất quán, quản lý state và sai lệch cấu hình, đồng thời tạo đường đi có kiểm soát từ thay đổi mã đến triển khai. Bài viết tập trung vào ba nhóm chính: phát triển (development), kiểm thử (test) và sản xuất (production); môi trường staging/pre-production và môi trường tạm thời cũng được đề cập như các biến thể thường dùng.

## 1. Mục đích của từng môi trường

Mỗi môi trường có mục tiêu, dữ liệu, quyền truy cập và mức độ sẵn sàng khác nhau. Không nên chỉ đổi tên môi trường trong biến cấu hình mà bỏ qua các khác biệt về tài nguyên và kiểm soát vận hành.

### Development — môi trường phát triển

Development phục vụ công việc hàng ngày của kỹ sư: thử nghiệm cấu hình, phát triển tính năng, kiểm tra module mới và gỡ lỗi tích hợp. Môi trường này thường thay đổi thường xuyên và có thể được tạo hoặc hủy theo nhu cầu.

Đặc điểm thường gặp:

- Quy mô tài nguyên nhỏ hơn production để tiết kiệm chi phí.
- Có thể dùng dữ liệu tổng hợp hoặc dữ liệu thử nghiệm.
- Cho phép nhóm phát triển thử nghiệm trong phạm vi quyền được cấp.
- Có thể dùng tài nguyên dùng chung của nhóm, nhưng cần quy định rõ chủ sở hữu và giới hạn tác động.
- Thường được tạo lại từ mã để kiểm tra khả năng tái lập.

Development không nên có quyền mặc định để thay đổi production. Khóa truy cập production, dữ liệu khách hàng thật và state production không nên được sao chép vào môi trường phát triển.

### Test — môi trường kiểm thử

Test dùng để xác minh thay đổi trước khi phát hành. Tùy mục tiêu, có thể có môi trường kiểm thử tích hợp, kiểm thử chấp nhận, hiệu năng, bảo mật hoặc tương thích.

Đặc điểm thường gặp:

- Cấu hình gần với production ở những phần ảnh hưởng đến kết quả kiểm thử.
- Có dữ liệu tổng hợp, dữ liệu đã ẩn danh hoặc tập dữ liệu được phê duyệt.
- Tích hợp với hệ thống kiểm thử tự động và công cụ quan sát.
- Có thể được tạo mới cho mỗi nhánh, pull request hoặc lượt kiểm thử rồi hủy sau đó.
- Quyền thay đổi được giới hạn theo pipeline và nhóm phụ trách.

Test cần đủ giống production để phát hiện vấn đề, nhưng không nhất thiết phải có cùng quy mô hoặc cùng dữ liệu. Với kiểm thử hiệu năng, cần ghi rõ những khác biệt về kích thước tài nguyên, lưu lượng và dữ liệu vì chúng ảnh hưởng đến kết quả.

### Staging hoặc Pre-production — môi trường tiền sản xuất

Staging mô phỏng production gần nhất có thể trong phạm vi chi phí và yêu cầu vận hành. Đây thường là nơi kiểm tra bản phát hành cuối, cấu hình triển khai, migration dữ liệu, tích hợp dịch vụ và quy trình rollback trước khi phát hành thật.

Staging nên dùng phiên bản mã, module, container image hoặc machine image giống phiên bản dự kiến đưa lên production. Những khác biệt không thể tránh khỏi, như quy mô nhỏ hơn hoặc dữ liệu đã ẩn danh, cần được ghi nhận để người đánh giá hiểu giới hạn của kết quả.

Staging không thay thế hoàn toàn kiểm thử tự động. Nó là một môi trường có mục đích riêng trong chuỗi xác minh trước khi production nhận thay đổi.

### Production — môi trường sản xuất

Production phục vụ người dùng và xử lý dữ liệu thật. Mọi thay đổi có thể ảnh hưởng đến tính sẵn sàng, bảo mật, tính toàn vẹn dữ liệu hoặc chi phí vận hành.

Đặc điểm thường gặp:

- Quyền truy cập chặt chẽ, theo nguyên tắc đặc quyền tối thiểu.
- State và bí mật được bảo vệ bằng cơ chế lưu trữ, mã hóa, phân quyền và kiểm toán phù hợp.
- Thay đổi đi qua review, plan, phê duyệt và quy trình phát hành.
- Có sao lưu, giám sát, cảnh báo và phương án khôi phục.
- Tài nguyên được thay đổi theo lịch hoặc quy trình vận hành đã thống nhất khi cần.

Không nên dùng production để thử cú pháp, kiểm tra module mới hoặc xác minh hành vi chưa được kiểm thử ở môi trường thấp hơn.

## 2. So sánh các môi trường

| Tiêu chí | Development | Test | Staging / Pre-production | Production |
|---|---|---|---|---|
| Mục tiêu | Phát triển và gỡ lỗi | Xác minh chức năng, tích hợp, hiệu năng hoặc bảo mật | Diễn tập phát hành cuối | Phục vụ người dùng thật |
| Tần suất thay đổi | Cao | Theo lượt kiểm thử | Theo bản phát hành | Có kiểm soát |
| Quy mô | Thường nhỏ | Theo loại kiểm thử | Gần production, có thể giảm quy mô | Theo tải và yêu cầu dịch vụ |
| Dữ liệu | Tổng hợp hoặc dữ liệu thử nghiệm | Tổng hợp/ẩn danh/được phê duyệt | Dữ liệu đại diện đã kiểm soát | Dữ liệu vận hành thật |
| Quyền truy cập | Nhóm phát triển trong phạm vi cho phép | Nhóm kiểm thử và pipeline | Nhóm phát hành, vận hành | Giới hạn chặt, có kiểm toán |
| Thay đổi hạ tầng | Có thể linh hoạt | Theo kịch bản kiểm thử | Qua review và kiểm tra phát hành | Qua quy trình phê duyệt nghiêm ngặt |
| Khả năng hủy/tạo lại | Thường cao | Cao nếu kiểm thử cho phép | Theo lịch phát hành | Chỉ theo kế hoạch vận hành và phục hồi |

Đây là mô hình tham khảo. Một hệ thống nhỏ có thể chỉ có development, test và production; hệ thống lớn có thể tách thêm integration, performance, security, staging hoặc sandbox. Điều quan trọng là mỗi môi trường có mục tiêu và ranh giới rõ ràng.

## 3. Các lớp cần cô lập

Tách môi trường hiệu quả cần xem xét nhiều lớp. Chỉ đặt tên workspace khác nhau hoặc dùng biến `environment` riêng chưa đủ nếu mọi môi trường vẫn dùng chung danh tính đặc quyền, state hoặc mạng không phân tách.

### Tài khoản, project hoặc subscription

Một cách cô lập mạnh là đặt từng môi trường trong cloud account, project, subscription hoặc tenant riêng. Cách này giúp tách phạm vi quyền, quota, billing, policy và một số tài nguyên dùng chung.

Ví dụ, nhóm có thể dùng một account cho development/test và account riêng cho production; hoặc tách cả ba nếu yêu cầu kiểm soát cao. Việc tách account không loại bỏ nhu cầu kiểm soát kết nối liên môi trường, quyền quản trị cấp tổ chức và cấu hình dùng chung.

### Mạng và kết nối

Mạng development/test nên được giới hạn để không thể truy cập tùy tiện vào database hoặc dịch vụ production. Nếu cần kết nối liên môi trường, hãy thiết kế rõ luồng, cổng, danh tính và mục đích.

Các biện pháp thường dùng:

- Tách VPC/VNet, subnet, security group và firewall rule.
- Không mở kết nối production chỉ để thuận tiện cho kiểm thử.
- Dùng private endpoint, VPN hoặc kết nối được kiểm soát khi cần truy cập dịch vụ nội bộ.
- Giới hạn egress để runner hoặc workload không thể tùy ý gửi dữ liệu ra ngoài.
- Ghi nhận luồng kết nối được cho phép và kiểm tra định kỳ.

### Danh tính và quyền truy cập

Mỗi môi trường nên có danh tính thực thi riêng. Pipeline development không nên dùng service account có quyền apply production. Một danh tính chỉ nên có quyền trên account/project, workspace và tài nguyên cần thiết cho nhiệm vụ của nó.

Ưu tiên workload identity, OIDC federation hoặc thông tin xác thực ngắn hạn khi nền tảng hỗ trợ. Nếu cần khóa dài hạn, phải lưu trong secret manager, giới hạn quyền đọc, xoay vòng và thu hồi khi không còn cần.

### State và backend

State của từng môi trường cần được tách biệt để một lượt chạy development không thể vô tình cập nhật state production. Có thể dùng backend riêng, key/path riêng hoặc workspace riêng tùy công cụ và kiến trúc.

Với Terraform, các root configuration có thể dùng backend cùng loại nhưng mỗi môi trường có cấu hình backend riêng. Ví dụ dưới đây minh họa cách tổ chức tệp cấu hình backend:

```text
environments/
  development/
    backend.hcl
    main.tf
    terraform.tfvars
  test/
    backend.hcl
    main.tf
    terraform.tfvars
  production/
    backend.hcl
    main.tf
    terraform.tfvars
```

Khởi tạo backend với cấu hình tương ứng:

```shell
terraform -chdir=environments/development init -backend-config=backend.hcl
terraform -chdir=environments/production init -backend-config=backend.hcl
```

Tên và nội dung thực tế của `backend.hcl` phụ thuộc backend được chọn. Không đặt thông tin xác thực nhạy cảm trực tiếp trong file backend được commit. Dùng cơ chế danh tính hoặc secret được quản lý bên ngoài.

Workspace có thể giúp phân tách state logic trong một số quy trình, nhưng workspace đơn thuần không phải ranh giới bảo mật đầy đủ. Nếu các môi trường cần quyền, backend, policy hoặc lịch phát hành khác nhau, nên đánh giá root configuration, backend và danh tính riêng thay vì dựa duy nhất vào workspace.

### Dữ liệu và bí mật

Dữ liệu production thường chứa thông tin nhạy cảm hoặc chịu ràng buộc pháp lý. Không sao chép nguyên trạng dữ liệu đó sang development/test nếu chưa có phê duyệt và biện pháp bảo vệ phù hợp.

Ưu tiên dữ liệu tổng hợp hoặc dữ liệu đã ẩn danh. Nếu phải dùng bản sao dữ liệu thật, cần giới hạn trường dữ liệu, mã hóa, kiểm soát truy cập, thời hạn lưu và quy trình xóa. Bí mật như mật khẩu, token và private key phải được cấp riêng theo môi trường; không tái sử dụng secret production ở môi trường thấp hơn.

## 4. Dùng chung mã nhưng tách cấu hình và quyền

Một nguyên tắc quan trọng là giữ logic IaC nhất quán giữa các môi trường, đồng thời truyền các giá trị khác nhau qua đầu vào được kiểm soát. Việc sao chép toàn bộ mã thành ba bản riêng dễ dẫn đến drift: một môi trường được sửa nhưng các môi trường khác không được cập nhật.

Có thể tổ chức repository với module dùng chung và root configuration theo môi trường:

```text
infrastructure/
  modules/
    network/
    compute/
    database/
  environments/
    development/
      main.tf
      variables.tf
      backend.hcl
      terraform.tfvars
    test/
      main.tf
      variables.tf
      backend.hcl
      terraform.tfvars
    staging/
      main.tf
      variables.tf
      backend.hcl
      terraform.tfvars
    production/
      main.tf
      variables.tf
      backend.hcl
      terraform.tfvars
```

Các root configuration gọi cùng module nhưng dùng backend, biến, danh tính và chính sách khác nhau. Với hệ thống lớn, có thể tách repository hoặc root module theo miền dịch vụ; miễn là ranh giới state và quyền được xác định rõ.

Ví dụ module dùng chung nhận các tham số theo môi trường:

```hcl
variable "environment" {
  type = string

  validation {
    condition = contains(
      ["development", "test", "staging", "production"],
      var.environment
    )
    error_message = "environment không nằm trong danh sách được hỗ trợ."
  }
}

variable "instance_count" {
  type = number

  validation {
    condition     = var.instance_count >= 0 && floor(var.instance_count) == var.instance_count
    error_message = "instance_count phải là số nguyên không âm."
  }
}

variable "instance_type" {
  type = string
}

locals {
  common_tags = {
    environment = var.environment
    managed_by  = "terraform"
  }
}

resource "example_server" "app" {
  count = var.instance_count

  name          = "${var.environment}-app-${count.index + 1}"
  instance_type = var.instance_type
  tags          = local.common_tags
}
```

Mỗi môi trường có thể truyền `instance_count` và `instance_type` khác nhau. Những giá trị này nên được quản lý trong cấu hình môi trường hoặc hệ thống tham số của pipeline. Không nên để module tự suy đoán môi trường từ tên máy chạy hoặc nhánh Git nếu có thể truyền đầu vào tường minh.

## 5. Ví dụ cấu hình khác nhau theo môi trường

Các giá trị theo môi trường nên thể hiện rõ trong file cấu hình tương ứng và được kiểm tra trước khi áp dụng.

```hcl
# environments/development/terraform.tfvars
environment    = "development"
instance_count = 1
instance_type  = "small"
```

```hcl
# environments/production/terraform.tfvars
environment    = "production"
instance_count = 4
instance_type  = "large"
```

Các tệp `.tfvars` này chỉ chứa cấu hình không nhạy cảm. Bí mật cần được lấy từ secret manager hoặc cơ chế xác thực của pipeline. Nếu file chứa giá trị riêng tư hoặc có quyền truy cập hạn chế, không commit file đó vào repository.

Nên xác thực các giá trị có rủi ro cao. Ví dụ, module có thể yêu cầu production không được tắt mã hóa hoặc không được mở endpoint công khai ngoài chính sách cho phép. Validation trong biến có thể kiểm tra điều kiện đơn giản; policy as code và kiểm tra pipeline phù hợp hơn cho quy tắc tổ chức áp dụng trên nhiều module.

## 6. Promotion từ development đến production

Promotion là quá trình đưa cùng một thay đổi đã được kiểm tra qua các môi trường theo thứ tự và điều kiện xác định. Mục tiêu là xác minh một thay đổi trước khi mở rộng phạm vi ảnh hưởng.

Một luồng phổ biến:

1. Kỹ sư tạo nhánh và thay đổi module hoặc root configuration.
2. Pull request chạy format, validate, lint, kiểm tra bảo mật và policy.
3. Pipeline tạo plan cho môi trường development; nhóm xem xét và áp dụng.
4. Thực hiện kiểm thử chức năng và tích hợp ở test.
5. Đưa cùng commit hoặc phiên bản module đã xác minh sang staging; kiểm tra migration, quan sát và quy trình phát hành.
6. Tạo plan production từ cùng phiên bản mã và đầu vào production; review các thay đổi, yêu cầu phê duyệt phù hợp.
7. Apply production bằng danh tính được cấp riêng; xác minh sức khỏe dịch vụ và theo dõi sau triển khai.

```mermaid
flowchart TD
    A[Thay đổi mã IaC] --> B[Format, validate, lint, policy]
    B --> C[Plan và review Development]
    C --> D[Apply Development]
    D --> E[Test chức năng và tích hợp]
    E --> F[Staging: diễn tập phát hành]
    F --> G[Plan Production]
    G --> H{Review và phê duyệt?}
    H -- Không --> I[Điều chỉnh hoặc dừng]
    H -- Có --> J[Apply Production]
    J --> K[Kiểm tra sức khỏe và giám sát]
```

Promotion nên chuyển cùng phiên bản mã hoặc artifact đã xác định, nhưng mỗi môi trường vẫn có plan riêng vì state, biến, quyền và tài nguyên thực tế khác nhau. Không nên lấy plan của development rồi áp dụng nguyên trạng vào production nếu plan đó được tạo từ state hoặc đầu vào của development.

## 7. Quản lý state độc lập cho từng môi trường

State liên kết cấu hình IaC với tài nguyên thật. Nếu nhiều môi trường cùng ghi vào một state, địa chỉ tài nguyên có thể va chạm và một lượt apply có thể tác động đến tài nguyên của môi trường khác.

Các nguyên tắc quan trọng:

- Mỗi môi trường có state riêng, hoặc có ranh giới state rõ ràng theo workspace/root module phù hợp.
- Quyền đọc/ghi state được cấp riêng theo môi trường.
- Backend cần mã hóa, kiểm soát truy cập, sao lưu và hỗ trợ locking khi nhiều lượt chạy có thể cùng thao tác.
- Không sao chép state production vào môi trường phát triển để thử nghiệm thông thường.
- Không dùng một backend key mặc định chung cho mọi môi trường.
- Ghi nhận thay đổi backend và thao tác di chuyển state như một thay đổi có rủi ro cần review.

State có thể chứa dữ liệu nhạy cảm dù output đã được đánh dấu `sensitive`. Hãy bảo vệ state, plan artifact và log như dữ liệu quan trọng, đồng thời giới hạn ai có thể tải hoặc đọc chúng.

## 8. Quyền và kiểm soát thay đổi theo môi trường

Mức quyền nên tăng theo mức độ ảnh hưởng của môi trường. Một mô hình tham khảo:

| Vai trò | Development | Test/Staging | Production |
|---|---|---|---|
| Kỹ sư phát triển | Có thể tạo plan và apply trong phạm vi sandbox được cấp | Có thể đề xuất thay đổi, apply theo quy trình nhóm | Không có quyền apply trực tiếp mặc định |
| CI job kiểm tra | Đọc mã, chạy validate và kiểm tra tĩnh | Chạy kiểm thử và plan | Chạy kiểm tra và plan với quyền cần thiết |
| CI job triển khai | Apply theo policy của nhóm | Apply sau điều kiện kiểm thử/phê duyệt | Apply bằng danh tính riêng sau phê duyệt |
| Người phê duyệt | Có thể không cần với sandbox nhỏ | Theo mức độ ảnh hưởng | Người có thẩm quyền theo quy trình phát hành |
| Nhóm vận hành | Hỗ trợ khi cần | Giám sát và xử lý sự cố | Quản lý vận hành, khôi phục và ứng phó sự cố |

Phân tách trách nhiệm giữa người đề xuất, người phê duyệt và danh tính thực thi giúp giảm nguy cơ một người hoặc một pipeline có thể tự ý đưa thay đổi rủi ro vào production. Quy trình cần cân bằng với quy mô nhóm và yêu cầu dịch vụ, tránh tạo bước phê duyệt hình thức không có giá trị kiểm soát.

Các thay đổi production nên có:

- pull request hoặc cơ chế review tương đương;
- plan được tạo từ đúng commit, backend và biến production;
- kiểm tra policy và phát hiện thao tác destroy/replace;
- phê duyệt theo phạm vi tác động;
- danh tính triển khai riêng, quyền tối thiểu;
- log kiểm toán và kiểm tra sau triển khai.

## 9. Ngăn drift giữa các môi trường

Drift có thể xuất hiện khi một môi trường được chỉnh sửa trực tiếp, khi module được cập nhật không đồng đều hoặc khi các biến môi trường khác nhau ngoài dự kiến.

Để kiểm soát:

1. Dùng chung module và quy ước cấu hình cho những thành phần cần nhất quán.
2. Pin phiên bản module, provider và dependency.
3. Chạy plan định kỳ hoặc theo sự kiện để phát hiện thay đổi ngoài mã.
4. So sánh cấu hình theo môi trường bằng dữ liệu đầu vào đã quản lý.
5. Điều tra drift trước khi ghi đè; xác định thay đổi thủ công có phải ngoại lệ được phê duyệt không.
6. Cập nhật mã nếu thay đổi là chủ ý và cần duy trì; nếu không, khôi phục trạng thái mong muốn qua quy trình IaC.

Không nên ép mọi môi trường có cấu hình giống hệt nhau. Production có thể cần quy mô, dự phòng, mã hóa và giám sát cao hơn development. Mục tiêu là giữ nhất quán về cấu trúc, chuẩn bảo mật và cách triển khai, trong khi các khác biệt hợp lệ được khai báo tường minh.

## 10. Môi trường tạm thời và vòng đời tự động

Môi trường tạm thời (ephemeral environment) được tạo cho một nhánh, pull request, buổi kiểm thử hoặc tác vụ cụ thể rồi hủy khi không còn cần. Cách này giúp nhóm kiểm thử nhiều thay đổi song song và tránh để tài nguyên thử nghiệm tồn tại vô thời hạn.

Khi thiết kế môi trường tạm thời, cần xác định:

- tên và định danh duy nhất để tránh hai nhánh ghi vào cùng tài nguyên;
- state riêng cho từng lượt hoặc từng môi trường;
- quyền tạo và hủy có giới hạn;
- TTL hoặc thời hạn tự động dọn dẹp;
- cách bảo vệ dữ liệu và bí mật;
- cách xử lý nếu pipeline bị hủy giữa chừng;
- cơ chế ngăn lệnh cleanup tác động đến tài nguyên dùng chung hoặc production.

Không nên tự động hủy tài nguyên chỉ dựa trên tiền tố tên. Hãy dùng metadata hoặc registry trạng thái có kiểm soát để xác định chính xác tài nguyên thuộc môi trường tạm thời nào và ai sở hữu nó.

## 11. Những lỗi thường gặp

| Lỗi | Hệ quả | Cách cải thiện |
|---|---|---|
| Chỉ đổi biến `environment` nhưng dùng chung state | Có thể quản lý nhầm tài nguyên giữa các môi trường | Tách backend key/state và quyền truy cập |
| Dùng credential production trong development | Tăng nguy cơ truy cập hoặc phá hủy tài nguyên thật | Danh tính riêng, quyền tối thiểu và credential ngắn hạn |
| Sao chép dữ liệu production không kiểm soát sang test | Có thể lộ dữ liệu nhạy cảm | Dùng dữ liệu tổng hợp/ẩn danh hoặc quy trình sao chép được phê duyệt |
| Sao chép mã thành nhiều bản riêng | Các môi trường dễ drift và nhận bản sửa không đồng đều | Dùng module chung và root configuration theo môi trường |
| Dùng workspace như ranh giới bảo mật duy nhất | Quyền, backend và pipeline vẫn có thể dùng chung | Kết hợp workspace với backend, account, identity và policy phù hợp |
| Dùng plan development để apply production | Plan không phản ánh state và đầu vào production | Tạo plan riêng cho từng môi trường từ cùng phiên bản mã |
| Staging khác production mà không ghi nhận | Kiểm thử không đại diện cho triển khai thật | Ghi rõ khác biệt về quy mô, dữ liệu và dịch vụ phụ thuộc |
| Môi trường tạm thời không có cleanup | Tài nguyên tồn đọng và phát sinh chi phí | TTL, owner tag, state riêng và cleanup có kiểm soát |
| Áp dụng tự động mọi drift | Có thể ghi đè thay đổi hợp lệ hoặc gây gián đoạn | Điều tra, phân loại và review trước khi sửa |

## 12. Quy trình thực hành đề xuất

Khi thiết kế chiến lược tách môi trường cho một hệ thống IaC, có thể thực hiện theo trình tự:

1. Xác định mục tiêu và mức rủi ro của từng môi trường.
2. Quyết định ranh giới account/project, mạng, backend state và danh tính.
3. Xác định dữ liệu nào được phép sử dụng và cách cấp secret theo môi trường.
4. Tách root configuration và state; tái sử dụng module chung cho logic hạ tầng.
5. Khai báo rõ biến và policy khác nhau giữa development, test, staging và production.
6. Thiết kế pipeline promotion dùng cùng phiên bản mã nhưng tạo plan riêng cho từng môi trường.
7. Đặt điều kiện phê duyệt và quyền apply tương ứng với mức ảnh hưởng.
8. Thiết lập kiểm tra drift, backup, giám sát và phương án khôi phục.
9. Nếu có môi trường tạm thời, xác định owner, TTL và cleanup an toàn.

## 13. Tự kiểm tra

Với một ứng dụng có database, API và mạng riêng, hãy trả lời:

- Development, test, staging và production khác nhau ở mục tiêu và dữ liệu nào?
- Tài nguyên nên được tách bằng account/project, network hay chỉ bằng cấu hình? Vì sao?
- Mỗi môi trường dùng backend/state và danh tính nào?
- Module nào có thể dùng chung, còn biến và policy nào cần khác nhau?
- Làm sao bảo đảm cùng một phiên bản mã được kiểm tra trước khi promotion?
- Ai có quyền plan và apply production? Bằng chứng phê duyệt được lưu ở đâu?
- Làm thế nào phát hiện drift mà không ghi đè thay đổi hợp lệ?
- Môi trường tạm thời được định danh và dọn dẹp an toàn ra sao?

Khi phân định rõ mục đích, quyền, state, dữ liệu và quy trình thay đổi của từng môi trường, nhóm có thể kiểm thử thường xuyên mà vẫn bảo vệ production, đồng thời tái sử dụng mã IaC để duy trì cấu hình nhất quán qua toàn bộ vòng đời phát hành.
