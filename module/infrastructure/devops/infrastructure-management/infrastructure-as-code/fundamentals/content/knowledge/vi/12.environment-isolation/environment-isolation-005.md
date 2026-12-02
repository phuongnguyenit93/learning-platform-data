# Khác biệt hợp lý giữa môi trường và nguy cơ sai lệch thiết kế

Một hệ thống thường có nhiều môi trường như development (dev), test, staging và production (prod). Các môi trường phục vụ mục đích khác nhau nên không nhất thiết phải có cùng kích thước máy, số bản sao, dữ liệu, quyền truy cập hay chính sách sao lưu. Tuy nhiên, nếu mỗi môi trường được cấu hình và phát triển theo một cách riêng, chúng có thể dần trở thành những hệ thống khác nhau. Khi đó, kết quả kiểm thử ở staging không còn phản ánh đáng tin cậy điều sẽ xảy ra ở production.

Infrastructure as Code (IaC) giúp quản lý sự khác biệt bằng mã và dữ liệu đầu vào có cấu trúc. Mục tiêu là cho phép những khác biệt có lý do, được ghi nhận và kiểm soát, đồng thời giữ các nguyên tắc kiến trúc, bảo mật và vận hành nhất quán. Bài học này giải thích cách phân biệt biến thể hợp lý với sai lệch thiết kế, cách tổ chức mã dùng chung và cách phát hiện khác biệt ngoài dự kiến.

## 1. Vì sao cần nhiều môi trường?

Mỗi môi trường tạo một không gian để thực hiện một nhóm hoạt động trong vòng đời phần mềm:

| Môi trường | Mục đích chính | Đặc điểm thường gặp |
|---|---|---|
| Development (dev) | Phát triển tính năng, thử nghiệm sớm và debug | Chi phí thấp, dễ tạo/xóa, dữ liệu thử nghiệm, thay đổi thường xuyên |
| Test / QA | Kiểm thử chức năng, tích hợp và hồi quy | Cấu hình đủ ổn định để chạy test lặp lại, có dữ liệu kiểm thử được quản lý |
| Staging / pre-production | Xác minh bản phát hành trong điều kiện gần production | Kiến trúc và phiên bản dịch vụ gần production, tải và dữ liệu được kiểm soát |
| Production (prod) | Phục vụ người dùng và xử lý dữ liệu thật | Yêu cầu cao về bảo mật, sẵn sàng, sao lưu, giám sát và kiểm soát thay đổi |

Không phải tổ chức nào cũng cần đủ bốn môi trường hoặc dùng cùng tên gọi. Một nhóm nhỏ có thể chỉ có dev, staging và production; một tổ chức lớn có thể có nhiều môi trường kiểm thử chuyên biệt hoặc môi trường tạm thời theo pull request.

Việc phân chia môi trường cần xuất phát từ nhu cầu kiểm thử, rủi ro và vòng đời phát hành. Tạo quá nhiều môi trường có thể làm tăng chi phí và gánh nặng quản lý; có quá ít môi trường có thể khiến nhóm phải thử nghiệm trực tiếp trên hệ thống đang phục vụ người dùng.

## 2. Khác biệt nào là hợp lý?

Khác biệt hợp lý là khác biệt có mục đích rõ ràng, có chủ sở hữu và được mô tả trong cấu hình hoặc chính sách. Một số khác biệt thường có lý do chính đáng:

### Quy mô và năng lực

Dev có thể chạy một máy ứng dụng nhỏ; staging dùng số bản sao gần với cấu hình production; production có nhiều bản sao và cơ chế mở rộng để đáp ứng tải. Các giá trị như loại máy, số replica, dung lượng lưu trữ và ngưỡng autoscaling có thể thay đổi theo môi trường.

### Mức độ sẵn sàng và phục hồi

Production thường cần triển khai đa vùng hoặc nhiều vùng sẵn sàng, sao lưu thường xuyên, retention dài hơn và quy trình phục hồi được kiểm thử. Dev có thể dùng một vùng và dữ liệu dễ tái tạo. Staging nên mô phỏng những cơ chế phục hồi quan trọng nếu chúng ảnh hưởng đến hành vi phát hành.

### Bảo mật và quyền truy cập

Production thường yêu cầu quyền chặt hơn, xác thực mạnh, mạng riêng, mã hóa và phê duyệt khi thay đổi. Dev có thể cho phép nhiều thao tác thử nghiệm hơn, nhưng vẫn cần quyền tối thiểu và giới hạn truy cập. Dev không nên trở thành nơi chứa credential production hoặc bản sao dữ liệu nhạy cảm không được bảo vệ.

### Dữ liệu và tích hợp

Dev và test thường dùng dữ liệu giả lập hoặc đã ẩn danh. Staging có thể dùng bộ dữ liệu kiểm thử có cấu trúc gần thực tế. Production sử dụng dữ liệu vận hành thật và cần tuân thủ chính sách truy cập, lưu giữ và bảo vệ dữ liệu.

### Tính năng và quan sát

Một số tính năng thử nghiệm có thể chỉ bật ở dev hoặc test. Mức log chi tiết cũng có thể cao hơn trong môi trường phát triển. Tuy nhiên, production vẫn cần log, metric, trace và cảnh báo đủ để vận hành; không nên giảm quan sát đến mức không thể điều tra sự cố.

Khác biệt hợp lý nên được diễn đạt thành tham số có tên rõ, cấu trúc dữ liệu và chính sách kiểm tra. Nếu chỉ được lưu trong ghi chú cá nhân hoặc thao tác trên giao diện cloud, chúng sẽ khó được rà soát và tái tạo.

## 3. Phân biệt biến thể có chủ đích với sai lệch thiết kế

Không phải mọi khác biệt giữa hai môi trường đều là drift. Cần phân biệt ba trường hợp:

1. **Biến thể được thiết kế:** khác biệt đã được mô tả trong mã hoặc dữ liệu môi trường, có lý do và được review. Ví dụ production có ba replica còn dev có một.
2. **Sai lệch ngoài dự kiến (configuration drift):** hạ tầng thực tế khác với trạng thái được khai báo hoặc chính sách được phê duyệt. Ví dụ một security rule được mở thủ công và không có trong IaC.
3. **Khác biệt kiến trúc tích tụ:** các môi trường có mã nguồn hoặc module đã tách nhánh lâu ngày, khiến cùng một thành phần được triển khai với hành vi khác nhau. Đây là rủi ro thiết kế và bảo trì, ngay cả khi từng môi trường không có drift so với mã riêng của nó.

Ví dụ, dev dùng máy nhỏ và một replica vì tải thấp; đây có thể là khác biệt hợp lý. Nếu dev dùng một module cũ, thiếu cấu hình mã hóa và không còn nhận các bản sửa bảo mật của module production, đó là dấu hiệu sai lệch thiết kế. Nếu production được mở thêm cổng trực tiếp trên cloud mà mã không thay đổi, đó là drift.

Để phân biệt, nhóm cần một chuẩn chung: những thuộc tính nào phải giống nhau, thuộc tính nào được phép khác, ai phê duyệt ngoại lệ và nơi ghi nhận ngoại lệ. Không thể phát hiện sai lệch nếu không xác định trước trạng thái hoặc chính sách chuẩn để so sánh.

## 4. Dùng chung module, tách dữ liệu môi trường

Một cách tổ chức phổ biến là dùng cùng module cho nhiều môi trường và truyền giá trị khác nhau qua biến đầu vào. Mã mô tả cách tạo tài nguyên; dữ liệu môi trường mô tả các giá trị phù hợp với dev, staging hoặc production.

Ví dụ cấu trúc repository:

```text
infrastructure/
  modules/
    application/
    network/
    database/
  environments/
    dev/
      main.tf
      terraform.tfvars
      backend.hcl
    staging/
      main.tf
      terraform.tfvars
      backend.hcl
    production/
      main.tf
      terraform.tfvars
      backend.hcl
```

Mỗi thư mục môi trường là một root module riêng, gọi các module dùng chung nhưng có backend, giá trị đầu vào và quyền truy cập riêng. Cách tổ chức này giúp xác định rõ môi trường đang được thao tác và tách vòng đời state.

Ví dụ module ứng dụng nhận các giá trị có thể thay đổi theo môi trường:

```hcl
variable "environment" {
  type = string
}

variable "instance_type" {
  type = string
}

variable "instance_count" {
  type = number
}

variable "subnet_id" {
  type = string
}

module "application" {
  source         = "../../modules/application"
  environment    = var.environment
  instance_type  = var.instance_type
  instance_count = var.instance_count
  subnet_id      = var.subnet_id
}
```

Tệp `terraform.tfvars` của dev có thể chứa:

```hcl
environment    = "dev"
instance_type  = "t3.small"
instance_count = 1
subnet_id      = "subnet-dev-example"
```

Tệp của production có thể chứa:

```hcl
environment    = "prod"
instance_type  = "m6i.large"
instance_count = 3
subnet_id      = "subnet-prod-example"
```

Các ID trong ví dụ chỉ là giá trị minh họa; cấu hình thực tế cần lấy ID đúng từ môi trường hoặc module mạng tương ứng. Tệp biến chỉ nên chứa dữ liệu không nhạy cảm nếu được commit vào Git. Credential và bí mật cần được cấp qua secret manager hoặc cơ chế bảo vệ của pipeline.

## 5. Đặt ranh giới cô lập giữa các môi trường

Tách cấu hình trong thư mục không tự động cô lập hạ tầng. Muốn giảm nguy cơ một lần chạy nhầm môi trường hoặc một credential bị lạm dụng, cần thiết kế ranh giới ở cấp nền tảng và quyền truy cập.

Các ranh giới thường được xem xét:

- **Account, subscription hoặc project riêng:** giới hạn phạm vi tài nguyên và quyền quản trị.
- **State riêng:** tránh một lần chạy dev ghi hoặc xóa tài nguyên production.
- **Danh tính triển khai riêng:** pipeline dev chỉ có quyền trên dev; pipeline production dùng role và phê duyệt riêng.
- **Secret riêng:** mỗi môi trường có bộ bí mật và quyền đọc phù hợp.
- **Mạng và dữ liệu riêng:** hạn chế đường truy cập giữa môi trường, tránh dùng dữ liệu thật ở nơi không đủ bảo vệ.
- **Policy và log riêng:** theo dõi ai đã thay đổi môi trường nào và áp dụng yêu cầu kiểm soát phù hợp.

Terraform CLI workspaces có thể tạo nhiều state riêng trong cùng một cấu hình và backend. Chúng hữu ích khi các bản triển khai có cùng cấu trúc, quyền và mô hình vận hành. Tuy nhiên, workspace không tự tạo ranh giới bảo mật giữa các account, role, secret hoặc quyền truy cập. Với production có mức rủi ro cao, nên cân nhắc root module, backend, tài khoản và danh tính triển khai tách biệt.

Một lần chạy nên xác định rõ đồng thời mã nguồn, workspace hoặc root module, backend state, tài khoản đích và danh tính thực thi. Chỉ dựa vào tên workspace như `prod` không đủ để chứng minh runner đang dùng đúng tài khoản production.

## 6. Giữ staging đủ gần production

Staging có giá trị khi giúp dự đoán kết quả phát hành. Nếu staging khác production quá nhiều, một số lỗi chỉ xuất hiện sau khi phát hành.

Những yếu tố thường nên gần nhau:

- Phiên bản ứng dụng, runtime, hệ điều hành và provider dịch vụ.
- Cấu trúc mạng, DNS, load balancing và cách kết nối dịch vụ.
- Cơ chế xác thực, phân quyền và mã hóa quan trọng.
- Cách triển khai, health check, logging và monitoring.
- Các giới hạn hoặc đặc tính dịch vụ ảnh hưởng đến hành vi ứng dụng.

Những yếu tố có thể khác:

- Quy mô máy và số replica để giảm chi phí.
- Kích thước dữ liệu và tải kiểm thử.
- Endpoint của dịch vụ tích hợp, nếu có môi trường sandbox tương ứng.
- Thời hạn lưu giữ dữ liệu thử nghiệm, nếu không làm thay đổi kết quả kiểm thử cần thiết.

Nếu một khác biệt có thể làm thay đổi hành vi phát hành, staging cần mô phỏng nó hoặc có một bài kiểm tra bổ sung. Ví dụ, nếu production dùng nhiều vùng sẵn sàng nhưng staging chỉ có một vùng, nhóm nên có kiểm thử hoặc diễn tập riêng cho tình huống mất vùng; nếu không, kết quả staging không chứng minh được khả năng phục hồi đó.

## 7. Nguy cơ khi sao chép và phân nhánh cấu hình

Một cách làm dễ bắt đầu là sao chép toàn bộ cấu hình dev sang staging, rồi sao chép staging sang production. Theo thời gian, mỗi bản sao được chỉnh riêng. Các bản sửa lỗi, cập nhật provider, policy hoặc cải tiến module không còn được áp dụng đồng đều.

Hậu quả thường gặp:

- Một môi trường có cấu hình bảo mật mới, môi trường khác vẫn dùng thiết lập cũ.
- Các bản sao module có hành vi khác nhau dù tên tài nguyên tương tự.
- Lỗi đã sửa ở staging nhưng vẫn tồn tại trong production do mã không được đồng bộ.
- Người vận hành không biết thay đổi nào là khác biệt có chủ đích và thay đổi nào là bỏ sót.
- Kiểm thử trở nên khó so sánh vì mỗi môi trường dùng cấu hình hoặc quy trình khác nhau.

Không phải mọi cấu hình phải giống hệt nhau. Điều cần tránh là sao chép toàn bộ mã rồi để các nhánh phát triển độc lập mà không có chính sách đồng bộ. Hãy dùng module dùng chung và dữ liệu đầu vào riêng, chỉ tách module khi có lý do về vòng đời, trách nhiệm hoặc khác biệt nền tảng thực sự.

## 8. Mô hình hóa khác biệt bằng dữ liệu có cấu trúc

Thay vì rải nhiều điều kiện `if` trong từng resource, có thể tập trung các khác biệt hợp lệ vào một cấu trúc theo môi trường. Cách này giúp reviewer nhìn thấy chính sách khác nhau ở một nơi.

Ví dụ:

```hcl
variable "environment" {
  type = string

  validation {
    condition     = contains(["dev", "staging", "prod"], var.environment)
    error_message = "environment phải là dev, staging hoặc prod."
  }
}

locals {
  environment_settings = {
    dev = {
      instance_type  = "t3.small"
      instance_count = 1
      backup_enabled = false
    }
    staging = {
      instance_type  = "t3.medium"
      instance_count = 2
      backup_enabled = true
    }
    prod = {
      instance_type  = "m6i.large"
      instance_count = 3
      backup_enabled = true
    }
  }

  selected_settings = local.environment_settings[var.environment]
}
```

Resource hoặc module có thể sử dụng `local.selected_settings.instance_count` và các giá trị tương ứng. Trong triển khai thực tế, cần bảo đảm cấu hình backup production đáp ứng chính sách retention và phục hồi; một cờ `backup_enabled = true` tự nó không chứng minh backup đã được kiểm thử.

Khi số lượng khác biệt tăng lên, có thể dùng tệp biến riêng cho mỗi môi trường thay vì giữ một map lớn trong cùng module. Dù chọn cách nào, cần bảo đảm chỉ có một nguồn có thẩm quyền cho mỗi giá trị để tránh biến môi trường, tệp tự động nạp và tham số dòng lệnh ghi đè lẫn nhau mà reviewer không nhận ra.

## 9. Promotion: đưa cùng phiên bản qua các môi trường

Một quy trình phát hành đáng tin cậy cần giữ cùng phiên bản mã nguồn và module khi đưa thay đổi từ dev sang staging rồi production. Mỗi môi trường vẫn cần một kế hoạch riêng vì state, giá trị đầu vào, tài khoản và tài nguyên hiện tại khác nhau.

Một quy trình có thể gồm:

1. Tạo thay đổi trong nhánh phát triển và kiểm tra tự động.
2. Review mã IaC, policy và các giá trị môi trường.
3. Tạo plan cho dev, áp dụng và xác minh kết quả.
4. Dùng cùng commit và phiên bản module để tạo plan riêng cho staging.
5. Chạy kiểm thử chức năng, tích hợp, bảo mật và vận hành trên staging.
6. Sau phê duyệt, dùng cùng commit và phiên bản module để tạo plan production mới.
7. Review plan production, xác nhận đúng state, tài khoản và tác động rồi apply.
8. Theo dõi dịch vụ và ghi nhận kết quả phát hành.

Không nên dùng lại một tệp Terraform plan của dev để apply vào staging hoặc production. Plan gắn với cấu hình, state và ngữ cảnh cụ thể của lần lập kế hoạch. Điều cần promotion là phiên bản mã và module đã được kiểm thử; kế hoạch phải được tạo riêng cho từng môi trường và được review trong đúng ngữ cảnh.

## 10. Phát hiện drift và sai lệch thiết kế

Configuration drift xảy ra khi hạ tầng thực tế khác với trạng thái được mô tả trong IaC. Drift có thể phát sinh do thao tác thủ công, thay đổi từ một công cụ khác, thay đổi mặc định của dịch vụ hoặc một lần triển khai không hoàn tất.

Để phát hiện và xử lý:

- Chạy kế hoạch định kỳ hoặc theo lịch phù hợp để đối chiếu state và hạ tầng thực tế.
- Rà soát thay đổi thủ công qua audit log và hệ thống quản trị nền tảng.
- So sánh cấu hình môi trường với chuẩn chung và danh sách ngoại lệ được phê duyệt.
- Khi phát hiện drift, xác định thay đổi có chủ đích hay không trước khi quyết định cập nhật mã hoặc đưa hạ tầng về trạng thái đã khai báo.
- Ghi nhận ngoại lệ tạm thời, người chịu trách nhiệm và thời hạn xử lý.

Không nên tự động sửa mọi drift ngay khi phát hiện. Một thay đổi thủ công có thể là biện pháp khắc phục khẩn cấp hoặc một điều chỉnh được phê duyệt nhưng chưa được phản ánh vào mã. Cần hiểu nguyên nhân và tác động trước khi áp dụng kế hoạch có thể ghi đè thay đổi đó.

Drift cũng không chỉ là khác biệt giữa state và cloud. Nếu hai môi trường có mã riêng đã lệch nhau, cần so sánh cả phiên bản module, cấu hình, policy và pipeline để phát hiện sai lệch thiết kế.

## 11. Kiểm soát ngoại lệ và chính sách môi trường

Không phải khác biệt nào cũng nên được cho phép chỉ vì có thể cấu hình. Một chính sách môi trường có thể phân loại:

| Thuộc tính | Có thể khác theo môi trường? | Ví dụ kiểm soát |
|---|---|---|
| Kích thước máy, số replica | Có | Giới hạn tối thiểu/tối đa theo tải và chi phí |
| Region hoặc account | Có, theo kiến trúc được duyệt | Allowlist môi trường và tài khoản |
| Mã hóa dữ liệu | Có thể khác mức triển khai, nhưng production phải đáp ứng chuẩn bắt buộc | Policy từ chối storage production không mã hóa |
| Quyền triển khai | Có | Production chỉ cho phép role của pipeline được bảo vệ |
| Backup và retention | Có | Production bắt buộc backup và retention tối thiểu |
| Dữ liệu thật | Có giới hạn | Chỉ production hoặc môi trường được phê duyệt mới được truy cập |
| Phiên bản module | Nên được quản lý theo quy trình promotion | Khóa phiên bản và kiểm tra tương thích |

Policy as code có thể kiểm tra các ràng buộc này trong pull request hoặc trước khi apply. Các chính sách quan trọng nên được thực thi ở nhiều lớp: validation trong module, policy trong pipeline và quyền hạn ở nền tảng. Không nên dựa vào một biến `environment = "prod"` duy nhất để bảo vệ toàn bộ tài nguyên production.

Ngoại lệ cần có lý do, phạm vi, người phê duyệt và thời hạn. Nếu ngoại lệ không có thời hạn, nó dễ trở thành cấu hình riêng vĩnh viễn mà không ai còn nhớ tại sao tồn tại.

## 12. Tình huống thực tế

Một nhóm vận hành dịch vụ web ở ba môi trường. Dev dùng một máy nhỏ và dữ liệu giả lập; staging dùng hai máy, cùng phiên bản runtime với production và một bộ dữ liệu kiểm thử đã ẩn danh; production dùng ba máy ở nhiều vùng sẵn sàng, backup định kỳ và quyền triển khai chỉ cấp cho pipeline được phê duyệt.

Nhóm xây dựng một module ứng dụng chung. Các giá trị số lượng, loại máy, subnet và cấu hình backup được cung cấp từ dữ liệu môi trường. Module mạng, module ứng dụng và module database được quản lý theo trách nhiệm riêng. Mỗi môi trường có state backend, danh tính triển khai và secret riêng.

Một pull request nâng phiên bản module được triển khai trên dev. Sau khi kiểm thử, cùng commit được áp dụng ở staging bằng một plan mới. Staging phát hiện ứng dụng không tương thích với một thiết lập mạng đã thay đổi. Nhóm sửa module hoặc cấu hình dùng chung, chạy lại kiểm thử và promotion lại cùng phiên bản mới. Khi staging đạt yêu cầu, pipeline tạo plan production riêng, yêu cầu phê duyệt và áp dụng bằng role production.

Vài ngày sau, audit log cho thấy một security rule production được mở thủ công. Nhóm xác định đây là thao tác khẩn cấp, kiểm tra lưu lượng và cập nhật IaC nếu thay đổi cần duy trì. Nếu không có lý do hợp lệ, nhóm lập plan để khôi phục chính sách chuẩn. Ngoại lệ được ghi lại và đóng sau khi xử lý.

Trong tình huống này, các khác biệt về quy mô, dữ liệu và quyền là có chủ đích; mã và module vẫn được dùng chung. Quy trình promotion và drift detection giúp phát hiện các sai lệch không được thiết kế.

## 13. Những điểm cần ghi nhớ

- Mỗi môi trường cần phục vụ một mục đích rõ ràng trong vòng đời phát triển và vận hành.
- Khác biệt về quy mô, dữ liệu, quyền, backup và sẵn sàng có thể hợp lý nếu được ghi nhận và kiểm soát.
- Phân biệt biến thể có chủ đích, drift của hạ tầng thực tế và sai lệch tích tụ trong mã nguồn.
- Dùng module chung và dữ liệu đầu vào riêng để giảm sao chép cấu hình.
- Cô lập account/project, state, danh tính, secret và mạng theo mức rủi ro.
- Staging cần đủ gần production ở những yếu tố ảnh hưởng đến hành vi phát hành.
- Promotion cùng commit và phiên bản module; tạo plan riêng cho từng môi trường.
- Dùng policy, audit log và kế hoạch định kỳ để phát hiện khác biệt ngoài dự kiến.
- Ngoại lệ cần có người phê duyệt, lý do, phạm vi và thời hạn.

Thiết kế nhiều môi trường tốt không yêu cầu mọi giá trị phải giống hệt nhau. Nó yêu cầu mỗi khác biệt đều có lý do và được kiểm soát, còn những quy tắc kiến trúc quan trọng vẫn nhất quán. IaC giúp nhóm biến các quyết định đó thành mã có thể review, kiểm thử, tái tạo và theo dõi trong suốt vòng đời triển khai.
