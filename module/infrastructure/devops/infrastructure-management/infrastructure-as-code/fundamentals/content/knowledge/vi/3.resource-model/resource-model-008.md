# Nhãn, thẻ và quy tắc đặt tên để nhận diện tài nguyên

Một hệ thống hạ tầng có thể gồm hàng trăm hoặc hàng nghìn tài nguyên: mạng, máy ảo, ổ đĩa, cơ sở dữ liệu, bộ cân bằng tải, cụm Kubernetes, bucket lưu trữ và các thành phần phụ trợ. Khi số lượng tài nguyên tăng, chỉ dựa vào loại tài nguyên hoặc mã định danh do nhà cung cấp sinh ra sẽ khó trả lời những câu hỏi vận hành cơ bản: tài nguyên này phục vụ ứng dụng nào, thuộc môi trường nào, ai chịu trách nhiệm, có chứa dữ liệu quan trọng không, chi phí được tính cho nhóm nào và có thể xóa khi nào?

Tên, nhãn (label) và thẻ (tag) bổ sung thông tin nhận diện cho tài nguyên. Tên giúp con người và hệ thống tham chiếu đến một tài nguyên; nhãn và thẻ gắn các thuộc tính có cấu trúc để phân loại, tìm kiếm, tự động hóa, quản trị và báo cáo. Trong Infrastructure as Code (IaC), những thông tin này nên được khai báo cùng tài nguyên để có thể review, tái sử dụng và áp dụng nhất quán giữa các môi trường.

## 1. Phân biệt tên, nhãn và thẻ

Các nền tảng hạ tầng không phải lúc nào cũng dùng thuật ngữ giống nhau. Một nền tảng có thể gọi metadata là tag, nền tảng khác gọi là label hoặc resource label. Ý nghĩa và khả năng áp dụng cũng có thể khác nhau. Vì vậy, cần hiểu vai trò của từng loại thông tin và kiểm tra quy tắc cụ thể của nhà cung cấp.

| Thành phần | Mục đích chính | Ví dụ |
|---|---|---|
| Tên tài nguyên (name) | Nhận diện và tham chiếu một tài nguyên cụ thể | `prod-orders-api-apse1-01` |
| Thẻ (tag) | Gắn cặp khóa–giá trị để phân loại, quản trị và tổng hợp | `environment=prod`, `owner=platform` |
| Nhãn (label) | Gắn thuộc tính có cấu trúc, thường được dùng để nhóm hoặc chọn đối tượng trong một hệ thống | `app=orders`, `tier=backend` |

Tên thường là một thuộc tính riêng của tài nguyên và có thể chịu giới hạn về độ dài, ký tự, phạm vi duy nhất hoặc khả năng thay đổi. Một số tên được dùng trong DNS, URL hoặc API nên có ảnh hưởng trực tiếp đến cách hệ thống được truy cập. Mã định danh nội bộ do nhà cung cấp cấp (ID) lại có thể khác với tên hiển thị mà nhóm đặt.

Tag và label thường là tập hợp các cặp khóa–giá trị gắn với tài nguyên. Chúng giúp bổ sung ngữ cảnh mà không cần nhồi mọi thông tin vào tên. Chẳng hạn, tên máy chủ có thể ngắn gọn, trong khi tag cung cấp chủ sở hữu, mã hệ thống, môi trường, trung tâm chi phí và thời hạn lưu giữ.

Không nên giả định tag và label luôn có cùng hành vi. Trong một số hệ thống đám mây, tag chủ yếu phục vụ tìm kiếm, phân bổ chi phí và chính sách quản trị. Trong Kubernetes, label còn được dùng bởi selector để Service, Deployment hoặc thành phần khác chọn đúng tập Pod. Một số nền tảng có metadata dạng annotation dành cho thông tin mô tả dài hoặc công cụ tích hợp; annotation thường không được dùng làm selector. Hãy dùng đúng cơ chế mà nền tảng hỗ trợ.

## 2. Vì sao nhận diện tài nguyên quan trọng?

Quy ước nhận diện tốt tạo ra một ngữ cảnh chung cho nhóm phát triển, vận hành, bảo mật và tài chính. Khi một cảnh báo xuất hiện, người trực ca có thể nhanh chóng tìm ra dịch vụ và nhóm chịu trách nhiệm. Khi hóa đơn tăng, nhóm có thể tổng hợp chi phí theo hệ thống, môi trường hoặc đơn vị sở hữu. Khi cần rà soát quyền, nhóm có thể lọc các tài nguyên thuộc phạm vi ứng dụng hoặc có mức độ quan trọng nhất định.

Các mục đích thường gặp gồm:

- **Tìm kiếm và điều tra:** lọc tài nguyên theo ứng dụng, môi trường, vùng triển khai hoặc chủ sở hữu.
- **Phân bổ chi phí:** tổng hợp mức sử dụng theo nhóm, dự án, sản phẩm hoặc trung tâm chi phí.
- **Quản lý vòng đời:** nhận biết tài nguyên tạm thời, tài nguyên production, thời hạn hết hiệu lực và chính sách lưu giữ.
- **Quản trị và tuân thủ:** áp dụng chính sách mã hóa, sao lưu, ghi log hoặc vị trí lưu trữ theo phân loại tài nguyên.
- **Tự động hóa vận hành:** chọn đúng tài nguyên để sao lưu, kiểm kê, giám sát, tắt theo lịch hoặc thu hồi.
- **Phân định trách nhiệm:** xác định nhóm sở hữu, kênh hỗ trợ và hệ thống liên quan khi có sự cố.

Ví dụ, nếu một tổ chức có nhiều máy ảo nhưng không có thông tin về ứng dụng và chủ sở hữu, nhóm vận hành có thể phải tra cứu nhiều tài liệu hoặc hỏi nhiều nhóm mới biết máy nào đang phục vụ chức năng nào. Khi tài nguyên được gắn metadata thống nhất, việc lọc và điều tra nhanh hơn, đồng thời giảm nguy cơ xóa nhầm tài nguyên còn được sử dụng.

## 3. Thiết kế quy tắc đặt tên

Quy tắc đặt tên nên giúp người đọc nhận biết tài nguyên ở mức cần thiết, đồng thời đáp ứng giới hạn kỹ thuật của nền tảng. Một mẫu tên có thể được xây dựng từ các thành phần sau:

```text
<environment>-<system>-<component>-<region>-<sequence>
```

Ví dụ:

```text
prod-orders-api-apse1-01
staging-orders-worker-apse1-02
dev-payments-db-apse1-01
```

Trong đó:

| Thành phần | Ý nghĩa | Giá trị minh họa |
|---|---|---|
| `environment` | Môi trường triển khai | `prod`, `staging`, `dev` |
| `system` | Hệ thống hoặc sản phẩm | `orders`, `payments` |
| `component` | Vai trò của tài nguyên | `api`, `worker`, `db` |
| `region` | Khu vực triển khai | `apse1` |
| `sequence` | Số thứ tự khi cần phân biệt các tài nguyên cùng loại | `01`, `02` |

Đây chỉ là một mẫu tham khảo. Không phải tài nguyên nào cũng cần tất cả thành phần. Một bucket có tên phải duy nhất trên phạm vi rộng có thể cần tiền tố tổ chức hoặc một chuỗi định danh ngắn; một tài nguyên có tên duy nhất trong một nhóm có thể không cần vùng hay số thứ tự. Nhóm nên chọn mẫu phù hợp với loại tài nguyên và giới hạn của nền tảng.

### 3.1. Nguyên tắc đặt tên dễ quản lý

Một quy ước tốt thường có các đặc điểm sau:

1. **Có cấu trúc ổn định:** thành phần xuất hiện theo một thứ tự nhất quán để người đọc và công cụ có thể phân tích.
2. **Dễ đọc và ngắn gọn:** dùng từ viết tắt có quy ước, tránh ghép nhiều thông tin không cần thiết.
3. **Nhất quán về chữ hoa, chữ thường và dấu phân cách:** ví dụ dùng chữ thường và dấu gạch ngang cho tên DNS-compatible nếu loại tài nguyên cho phép.
4. **Có phạm vi duy nhất rõ ràng:** xác định tên phải duy nhất trong tài khoản, dự án, vùng, tổ chức hay trên toàn nền tảng.
5. **Phù hợp giới hạn nhà cung cấp:** kiểm tra độ dài tối đa, ký tự được phép, tiền tố bắt buộc và khả năng đổi tên.
6. **Ổn định theo vòng đời:** không đưa thông tin thường xuyên thay đổi như số phiên bản triển khai hoặc địa chỉ IP động vào tên định danh lâu dài.
7. **Không chứa dữ liệu nhạy cảm:** tránh tên người dùng, địa chỉ email, mã khách hàng, dữ liệu cá nhân hoặc thông tin bí mật.

Tên tài nguyên có thể trở thành một phần của endpoint, bản ghi DNS, đường dẫn lưu trữ hoặc tham chiếu trong hệ thống khác. Đổi tên vì thế có thể gây gián đoạn hoặc buộc tạo lại tài nguyên. Trước khi chọn quy tắc, cần kiểm tra tài liệu của loại tài nguyên cụ thể và xem việc đổi tên có được hỗ trợ hay không.

### 3.2. Quản lý từ viết tắt và từ điển tên

Nếu mỗi nhóm tự chọn từ viết tắt, cùng một thành phần có thể được gọi bằng nhiều cách. Ví dụ, môi trường production có thể xuất hiện dưới dạng `prod`, `prd` hoặc `production`; nhóm cơ sở dữ liệu có thể dùng `db`, `database` hoặc `data`. Điều này làm giảm khả năng tìm kiếm và khiến các script phải xử lý nhiều trường hợp.

Nên duy trì một từ điển quy ước nhỏ, có chủ sở hữu và quy trình cập nhật. Từ điển có thể định nghĩa:

- Tên môi trường chuẩn và các giá trị được phép.
- Mã hệ thống, sản phẩm và thành phần.
- Mã vùng hoặc khu vực theo danh mục nội bộ.
- Cách viết tắt loại tài nguyên.
- Dấu phân cách, kiểu chữ và quy tắc số thứ tự.
- Những trường hợp ngoại lệ do giới hạn của nhà cung cấp.

Không nên tạo một tên viết tắt chỉ để rút ngắn vài ký tự nếu nó khiến người khác khó hiểu. Mục tiêu là giúp nhận diện nhất quán qua thời gian, không phải mã hóa càng nhiều thông tin càng tốt.

## 4. Thiết kế bộ tag và label dùng chung

Tên không nên gánh toàn bộ thông tin quản trị. Tag và label cho phép bổ sung thuộc tính theo từng mục đích. Một bộ metadata cơ bản có thể gồm các trường sau:

| Khóa gợi ý | Ví dụ giá trị | Mục đích |
|---|---|---|
| `environment` | `prod`, `staging`, `dev` | Phân biệt môi trường |
| `system` | `orders`, `payments` | Xác định hệ thống hoặc sản phẩm |
| `component` | `api`, `worker`, `database` | Xác định vai trò |
| `owner` | `team-platform` | Xác định nhóm chịu trách nhiệm |
| `cost-center` | `cc-042` | Phân bổ chi phí |
| `managed-by` | `terraform` | Nhận diện công cụ hoặc quy trình quản lý |
| `repository` | `orders-service` | Liên kết với kho mã nguồn |
| `criticality` | `high`, `medium`, `low` | Hỗ trợ phân loại mức độ quan trọng |
| `data-classification` | `internal`, `confidential` | Thể hiện phân loại dữ liệu theo chính sách |
| `lifecycle` | `temporary`, `persistent` | Hỗ trợ quản lý vòng đời |
| `expires-at` | `2027-03-31` | Xác định thời điểm xem xét hoặc hết hạn tài nguyên tạm thời |

Đây là các khóa minh họa, không phải danh sách bắt buộc cho mọi tổ chức. Nhóm cần xác định trường nào thực sự hữu ích, trường nào bắt buộc cho từng loại tài nguyên và giá trị nào được chấp nhận. Nếu đã có từ điển metadata cấp tổ chức, module IaC nên tuân theo từ điển đó thay vì tự tạo bộ khóa riêng.

### 4.1. Chọn khóa và giá trị nhất quán

Khóa nên có cách viết thống nhất, dễ đọc và không trùng nghĩa. Chẳng hạn, nếu đã chọn `environment`, tránh đồng thời tạo `env` với cùng ý nghĩa. Giá trị cũng nên đến từ danh sách chuẩn: `prod` và `production` không nên cùng được dùng nếu chúng biểu thị một môi trường.

Một quy ước đơn giản có thể dùng chữ thường, dấu gạch ngang cho khóa nhiều từ và giá trị có định dạng nhất quán. Tuy nhiên, một số nền tảng phân biệt chữ hoa và chữ thường hoặc áp dụng giới hạn riêng cho khóa và giá trị. Cần kiểm tra khả năng của nhà cung cấp trước khi chọn định dạng cuối cùng.

Không nên lưu mật khẩu, token, khóa truy cập, thông tin cá nhân hoặc dữ liệu nhạy cảm trong tag hay label. Metadata thường được nhiều vai trò đọc, được đưa vào báo cáo hoặc log và có thể xuất hiện trong API. Chỉ lưu thông tin phân loại hoặc tham chiếu an toàn, không lưu chính bí mật.

### 4.2. Phân biệt metadata bắt buộc và tùy chọn

Nếu mọi tag đều là tùy chọn, theo thời gian nhóm sẽ nhận được những bộ metadata thiếu hoặc không nhất quán. Nếu yêu cầu quá nhiều tag trên mọi loại tài nguyên, người viết IaC có thể điền giá trị giả chỉ để vượt qua kiểm tra.

Nên chia thành hai nhóm:

- **Bắt buộc:** trường tối thiểu để nhận diện và quản trị, chẳng hạn môi trường, hệ thống, chủ sở hữu và cách quản lý.
- **Theo điều kiện:** trường chỉ áp dụng khi tài nguyên có đặc điểm liên quan, chẳng hạn phân loại dữ liệu cho nơi lưu dữ liệu hoặc thời hạn hết hạn cho môi trường tạm thời.

Ví dụ, một máy chủ ứng dụng có thể cần `environment`, `system`, `owner` và `managed-by`. Một bucket chứa dữ liệu khách hàng có thể cần thêm `data-classification` và thông tin về chính sách lưu giữ. Một môi trường kiểm thử tạm thời cần `expires-at` để nhóm biết khi nào phải xem xét hoặc thu hồi.

## 5. Áp dụng tên, tag và label trong IaC

Khi khai báo tài nguyên bằng IaC, nên tạo tên và metadata từ các biến đầu vào có kiểm soát hoặc một bộ giá trị dùng chung. Cách này giảm việc lặp lại khóa và giá trị ở nhiều tài nguyên, đồng thời giúp thay đổi quy ước tại một nơi.

Ví dụ Terraform dưới đây minh họa cách tạo tên và bộ tag chung cho một máy chủ trên AWS:

```hcl
variable "environment" {
  type = string
}

variable "system_name" {
  type = string
}

variable "owner_team" {
  type = string
}

variable "cost_center" {
  type = string
}

variable "region_code" {
  type = string
}

locals {
  resource_name = "${var.environment}-${var.system_name}-api-${var.region_code}-01"

  common_tags = {
    Environment = var.environment
    System      = var.system_name
    Owner       = var.owner_team
    CostCenter  = var.cost_center
    ManagedBy   = "Terraform"
  }
}

resource "aws_instance" "api" {
  ami           = var.ami_id
  instance_type = var.instance_type

  tags = merge(local.common_tags, {
    Name      = local.resource_name
    Component = "api"
  })
}
```

Ví dụ giả định các biến như `ami_id` và `instance_type` được khai báo ở phần cấu hình khác. Tên và tag được tạo từ cùng một bộ đầu vào, nhờ đó thông tin môi trường, hệ thống và chủ sở hữu nhất quán. Hàm `merge` cho phép bổ sung tag riêng cho tài nguyên mà vẫn giữ các tag dùng chung.

Trong module dùng chung, nên cho phép người gọi truyền thêm tag theo quy ước, nhưng xác định rõ cách xử lý khi tag tùy chỉnh trùng khóa với tag bắt buộc. Nếu `owner` hoặc `environment` là trường quản trị bắt buộc, module cần bảo vệ giá trị chuẩn để một đầu vào tùy chỉnh không vô tình ghi đè chúng.

Có thể kiểm tra các giá trị đầu vào bằng validation để chỉ chấp nhận môi trường và mã vùng hợp lệ. Ví dụ:

```hcl
variable "environment" {
  type = string

  validation {
    condition     = contains(["dev", "staging", "prod"], var.environment)
    error_message = "environment must be dev, staging, or prod."
  }
}
```

Kiểm tra này giúp phát hiện lỗi sớm khi tạo kế hoạch. Với quy tắc phức tạp hơn, tổ chức có thể dùng kiểm tra chính sách (policy as code) để xác nhận tài nguyên có đủ tag bắt buộc, tên đúng định dạng và cấu hình đáp ứng tiêu chuẩn.

## 6. Label trong Kubernetes và cách sử dụng selector

Kubernetes là ví dụ rõ về vai trò vận hành của label. Label là cặp khóa–giá trị gắn vào object như Pod, Node hoặc các tài nguyên khác. Selector dùng các label để chọn một tập object phù hợp. Vì vậy, label cần ổn định và có ý nghĩa nhất quán.

Ví dụ một Deployment có thể gắn các label cho ứng dụng và thành phần:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
  labels:
    app.kubernetes.io/name: orders
    app.kubernetes.io/component: api
    app.kubernetes.io/part-of: commerce
spec:
  selector:
    matchLabels:
      app.kubernetes.io/name: orders
      app.kubernetes.io/component: api
  template:
    metadata:
      labels:
        app.kubernetes.io/name: orders
        app.kubernetes.io/component: api
    spec:
      containers:
        - name: api
          image: example/orders-api:1.0.0
```

Trong ví dụ, selector của Deployment khớp với label trên Pod template để Deployment quản lý đúng các Pod của nó. Nếu thay đổi label được selector sử dụng mà không cập nhật tương ứng, controller có thể không còn chọn đúng Pod. Do đó, các label dùng để liên kết tài nguyên cần được thiết kế ổn định.

Một số nguyên tắc khi dùng label:

- Chọn khóa có ý nghĩa rõ ràng và tránh tạo nhiều khóa đồng nghĩa.
- Dùng giá trị có danh mục thống nhất cho môi trường, ứng dụng và thành phần.
- Giữ label được dùng trong selector ổn định trong vòng đời object.
- Không đưa thông tin biến động liên tục hoặc giá trị có độ đa dạng rất lớn vào label nếu không cần truy vấn theo thuộc tính đó.
- Dùng annotation cho thông tin mô tả hoặc dữ liệu tích hợp không cần selector, theo quy ước của hệ thống.

Kubernetes có quy tắc riêng về cú pháp tên khóa, tiền tố DNS và độ dài giá trị. Các công cụ IaC quản lý Kubernetes cần tuân theo quy tắc của Kubernetes, trong khi tag của nhà cung cấp đám mây có giới hạn riêng. Không nên sao chép nguyên xi một bộ khóa giữa các nền tảng mà chưa kiểm tra khả năng tương thích.

## 7. Kiểm tra và thực thi quy ước metadata

Một quy ước chỉ có tác dụng khi được áp dụng đều đặn. Nếu nhóm chỉ ghi hướng dẫn trong tài liệu, các module khác nhau có thể dần sử dụng khóa và giá trị khác nhau. IaC cho phép kiểm tra metadata trước khi thay đổi được áp dụng.

Quy trình có thể bao gồm:

1. **Xác thực đầu vào:** kiểm tra môi trường, mã hệ thống, nhóm sở hữu và vùng nằm trong danh mục cho phép.
2. **Kiểm tra tên:** xác minh độ dài, ký tự, tiền tố, hậu tố và phạm vi duy nhất theo loại tài nguyên.
3. **Kiểm tra tag/label:** xác nhận các khóa bắt buộc có mặt và giá trị thuộc danh mục hợp lệ.
4. **Kiểm tra chính sách:** xác minh metadata phù hợp với yêu cầu mã hóa, sao lưu, phân loại dữ liệu và quyền truy cập.
5. **Rà soát kế hoạch:** kiểm tra tài nguyên nào được tạo, thay đổi hoặc thay thế do đổi tên hoặc metadata.
6. **Kiểm tra sau triển khai:** xác nhận tài nguyên thực tế có tên và metadata đúng như mong đợi.

Có thể thực hiện một phần kiểm tra bằng validation của ngôn ngữ IaC, lint, kiểm tra schema hoặc policy as code trong CI/CD. Kiểm tra ở pipeline giúp phát hiện lỗi trước khi apply. Một số tổ chức còn dùng chính sách ở cấp tài khoản hoặc tổ chức để từ chối tạo tài nguyên thiếu tag bắt buộc.

Cần phân biệt việc thay đổi metadata với việc thay đổi thuộc tính định danh. Ở một số nhà cung cấp, đổi tag chỉ cập nhật metadata; ở một số loại tài nguyên, đổi tên có thể yêu cầu thay thế tài nguyên. Kế hoạch IaC phải được xem xét để hiểu chính xác tác động. Không nên cho rằng đổi tên luôn là thao tác an toàn hoặc không gây gián đoạn.

## 8. Quản lý ngoại lệ và cập nhật quy ước

Không phải tài nguyên nào cũng hỗ trợ cùng bộ tag hoặc cùng quy tắc tên. Một số tài nguyên do dịch vụ quản lý tạo ra; một số tài nguyên dùng chung cho nhiều hệ thống; một số tài nguyên kế thừa từ môi trường cũ chưa thể đổi tên ngay. Cần có cách xử lý ngoại lệ minh bạch.

Một ngoại lệ nên ghi nhận lý do, phạm vi, người chịu trách nhiệm và thời hạn xem xét nếu phù hợp. Không nên dùng giá trị giả như `owner=unknown` vô thời hạn để vượt qua kiểm tra. Nếu chưa xác định được chủ sở hữu, hãy dùng trạng thái ngoại lệ được tổ chức chấp thuận và tạo công việc xác định lại trách nhiệm.

Quy ước tên và metadata cũng cần được quản lý như một phần của nền tảng IaC. Khi thêm môi trường, sản phẩm hoặc loại tài nguyên mới, nhóm cần cập nhật từ điển, module dùng chung, kiểm tra tự động và tài liệu hướng dẫn. Thay đổi quy ước cần xem xét khả năng tương thích với các tài nguyên đang tồn tại, báo cáo chi phí, dashboard, script và hệ thống tích hợp đang dựa vào khóa hoặc mẫu tên cũ.

## 9. Ví dụ xuyên suốt: quản lý tài nguyên của dịch vụ đơn hàng

Giả sử nhóm vận hành dịch vụ đơn hàng với một API, một worker xử lý tác vụ nền, cơ sở dữ liệu và bucket lưu hóa đơn. Hệ thống có môi trường staging và production, do hai nhóm phối hợp quản lý.

Nhóm thống nhất quy tắc tên gồm môi trường, hệ thống, thành phần, vùng và số thứ tự. Tên máy chủ API production có thể là `prod-orders-api-apse1-01`; worker có tên `prod-orders-worker-apse1-01`. Tên bucket cần tuân theo giới hạn riêng của dịch vụ lưu trữ và phạm vi duy nhất mà nhà cung cấp yêu cầu.

Các tài nguyên được gắn metadata chung như `environment`, `system`, `owner`, `cost-center` và `managed-by`. Bucket lưu hóa đơn có thêm `data-classification` và thông tin chính sách lưu giữ theo quy định của tổ chức. Môi trường staging tạm thời có `expires-at` để nhóm biết thời điểm cần xem xét thu hồi.

Khi chi phí tăng, nhóm tài chính lọc tài nguyên theo `system=orders` và tổng hợp theo `environment` hoặc `cost-center`. Khi có cảnh báo từ API, nhóm vận hành dùng `owner` và `repository` để tìm đúng nhóm chịu trách nhiệm. Khi tạo môi trường staging mới, module IaC dùng cùng bộ quy tắc để tạo tên và tag, giúp môi trường mới được nhận diện ngay từ đầu.

Nếu một máy chủ được tạo thủ công và thiếu metadata, kiểm tra chính sách có thể phát hiện trước khi tài nguyên được đưa vào vận hành chính thức. Nhóm bổ sung metadata hoặc ghi nhận ngoại lệ theo quy trình. Khi cần đổi quy ước tên, nhóm tạo kế hoạch để xem liệu thao tác đó có buộc thay thế tài nguyên hay ảnh hưởng đến tham chiếu hiện tại hay không.

## 10. Những lỗi thiết kế thường gặp

Một số lỗi khiến hệ thống tên và metadata mất giá trị theo thời gian:

- **Nhồi mọi thông tin vào tên:** tên quá dài, khó đọc và dễ phải đổi khi thuộc tính thay đổi. Hãy giữ tên cho nhận diện cơ bản và dùng tag/label cho ngữ cảnh bổ sung.
- **Dùng nhiều khóa cho cùng ý nghĩa:** chẳng hạn `env`, `environment` và `stage` cùng biểu thị môi trường. Điều này làm truy vấn và báo cáo thiếu nhất quán.
- **Cho phép giá trị tự do không kiểm soát:** nhóm này dùng `prod`, nhóm khác dùng `production`, khiến chính sách phải xử lý nhiều biến thể.
- **Thiếu chủ sở hữu:** tài nguyên không có nhóm chịu trách nhiệm sẽ khó được hỗ trợ và khó xác định có thể thu hồi hay không.
- **Đưa bí mật vào metadata:** tag và label có thể được nhiều hệ thống hoặc vai trò đọc; không dùng chúng để lưu thông tin xác thực.
- **Đưa dữ liệu thay đổi thường xuyên vào tên:** ví dụ phiên bản triển khai, địa chỉ IP hoặc ngày chạy có thể làm tên mất ổn định và tạo nhiều tài nguyên thay thế.
- **Dùng label không ổn định trong selector:** thay đổi label liên kết có thể làm controller không còn chọn đúng đối tượng.
- **Không kiểm tra giới hạn nhà cung cấp:** một mẫu tên hoặc tag hợp lệ ở dịch vụ này có thể bị từ chối ở dịch vụ khác.
- **Không quản lý ngoại lệ:** các trường hợp thiếu tag dần trở thành thông lệ và làm giảm chất lượng dữ liệu quản trị.

## Kết luận

Tên, nhãn và thẻ giúp tài nguyên hạ tầng có thể được nhận diện, phân loại và quản trị nhất quán. Tên cung cấp định danh dễ hiểu theo quy tắc phù hợp với giới hạn của nền tảng; tag và label bổ sung ngữ cảnh cho tìm kiếm, phân bổ chi phí, phân định trách nhiệm, tự động hóa và chính sách vận hành. Khi được khai báo trong IaC, các quy tắc này có thể dùng chung qua module, được kiểm tra trong CI/CD và được rà soát cùng kế hoạch thay đổi. Một bộ quy ước đơn giản, ổn định, có danh mục giá trị và có cơ chế xử lý ngoại lệ sẽ giúp nhóm quản lý hạ tầng rõ ràng hơn khi hệ thống mở rộng.
