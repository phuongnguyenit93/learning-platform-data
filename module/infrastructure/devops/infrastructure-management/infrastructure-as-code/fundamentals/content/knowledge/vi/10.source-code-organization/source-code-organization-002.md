# Phân chia theo miền hạ tầng, môi trường và phạm vi thay đổi

Khi một hệ thống Infrastructure as Code (IaC) phát triển, mã nguồn thường tăng từ vài tệp cấu hình thành nhiều module, tài nguyên và quy trình triển khai. Nếu tất cả được đặt trong một cấu hình lớn, một thay đổi nhỏ có thể tác động đến nhiều thành phần không liên quan. Nếu chia quá vụn, nhóm lại phải quản lý quá nhiều state, giao diện và phụ thuộc giữa các phần.

Tổ chức mã tốt cần cân bằng ba chiều: **miền hạ tầng** (thành phần nào cùng một trách nhiệm), **môi trường** (dev, staging, production khác nhau ở đâu) và **phạm vi thay đổi** (một lần review hoặc apply có thể tác động đến những gì). Cấu trúc thư mục, ranh giới module, ranh giới state và quyền sở hữu mã nên phản ánh ba chiều này.

## 1. Ba chiều dùng để tổ chức mã IaC

### Miền hạ tầng: nhóm theo trách nhiệm kỹ thuật

Miền hạ tầng là nhóm thành phần cùng phục vụ một năng lực hoặc có vòng đời quản lý gần nhau. Ví dụ:

- **Network:** VPC/VNet, subnet, route table, gateway, firewall và kết nối mạng.
- **Identity and access:** role, policy, trust relationship, service account và quyền truy cập.
- **Compute:** máy ảo, node pool, autoscaling group và cấu hình nền tảng tính toán.
- **Data:** database, storage, backup policy và các thành phần lưu trữ.
- **Platform services:** cluster, registry, logging, monitoring và dịch vụ dùng chung.
- **Application infrastructure:** load balancer, DNS record, queue hoặc tài nguyên gắn với một ứng dụng cụ thể.

Phân chia theo miền giúp người đọc hiểu một nhóm mã chịu trách nhiệm cho điều gì và nhóm nào cần review khi thay đổi. Một miền không nhất thiết tương ứng một thư mục hoặc một state trong mọi dự án; quyết định đó còn phụ thuộc vào quyền sở hữu, vòng đời và mức độ phụ thuộc.

### Môi trường: tách biệt vòng đời và mức độ bảo vệ

Các môi trường thường có mục đích và yêu cầu khác nhau:

| Môi trường | Mục đích | Đặc điểm thường gặp |
|---|---|---|
| Development | Phát triển và thử nghiệm nhanh | Chi phí thấp, có thể tạo/xóa thường xuyên, dữ liệu không quan trọng |
| Staging/Test | Xác minh tích hợp và gần production | Cấu hình gần production, có dữ liệu thử nghiệm và kiểm tra trước phát hành |
| Production | Phục vụ người dùng thật | Quyền chặt, thay đổi có phê duyệt, backup, giám sát và yêu cầu sẵn sàng cao |

Mỗi môi trường nên có cấu hình đầu vào, quyền truy cập và state được xác định rõ. Việc tách môi trường có thể được thực hiện bằng root module, workspace, tài khoản cloud, subscription, project hoặc tổ hợp các cách đó. Với môi trường có ranh giới bảo mật cao như production, dùng tài khoản hoặc project riêng thường tạo ranh giới quyền và sự cố rõ ràng hơn chỉ dựa vào tên workspace.

### Phạm vi thay đổi: giới hạn blast radius

Phạm vi thay đổi là tập tài nguyên có thể bị ảnh hưởng bởi một lần plan/apply. Một pull request sửa module mạng dùng chung có thể ảnh hưởng nhiều môi trường; một thay đổi chỉ sửa cấu hình ứng dụng dev thường có phạm vi nhỏ hơn.

Một ranh giới thay đổi hợp lý giúp:

- Review tập trung vào các tài nguyên liên quan.
- Plan cho thấy tác động trong phạm vi có thể hiểu và phê duyệt.
- Pipeline chỉ cần quyền cho đúng miền và môi trường.
- Có thể triển khai, phục hồi hoặc điều tra từng phần độc lập.
- Giảm khả năng một thay đổi nhỏ vô tình thay thế hoặc xóa tài nguyên quan trọng ở nơi khác.

Không nên chọn ranh giới chỉ dựa trên số lượng tệp. Hãy xem ai sở hữu tài nguyên, chúng thay đổi cùng nhau thường xuyên đến đâu, có cần cùng một quyền hay cửa sổ triển khai không và khi lỗi xảy ra có cần phục hồi độc lập không.

## 2. Phân biệt module tái sử dụng và root module triển khai

Trong Terraform, module là một tập hợp tệp cấu hình được gọi như một đơn vị. **Root module** là module trong thư mục làm việc mà Terraform chạy; các module được gọi từ nó là **child module**.

Một cách tổ chức phổ biến là:

- `modules/` chứa các thành phần có thể tái sử dụng, có giao diện input/output rõ ràng.
- `live/` hoặc `environments/` chứa root module cho từng môi trường và miền triển khai.
- Mỗi root module đại diện cho một đơn vị plan/apply và thường có state riêng.

Ví dụ cấu trúc:

```text
infra/
  modules/
    network/
      main.tf
      variables.tf
      outputs.tf
    compute-group/
      main.tf
      variables.tf
      outputs.tf
    workload-identity/
      main.tf
      variables.tf
      outputs.tf
  live/
    dev/
      network/
        main.tf
        providers.tf
        backend.tf
        terraform.tfvars
      application/
        main.tf
        providers.tf
        backend.tf
        terraform.tfvars
    staging/
      network/
      application/
    production/
      network/
      application/
```

Ở đây, module mô tả cách tạo một thành phần có thể dùng lại; root module kết hợp các module với giá trị cụ thể cho một miền và một môi trường. Ví dụ `live/dev/network` và `live/production/network` có thể cùng gọi `modules/network`, nhưng dùng CIDR, vùng, tài khoản và chính sách khác nhau.

### Module nên đóng gói một trách nhiệm có ý nghĩa

Một module hữu ích có:

- Mục đích rõ ràng và phạm vi tài nguyên liên quan.
- Các biến đầu vào được đặt tên, định kiểu và kiểm tra hợp lệ.
- Output chỉ công bố dữ liệu cần cho module gọi.
- Các phiên bản provider và phụ thuộc được quản lý theo quy ước dự án.
- Tài liệu ngắn về hành vi, giả định và giới hạn của module.

Không cần tạo module cho từng tài nguyên đơn lẻ nếu việc đó chỉ làm tăng lớp trừu tượng mà không đem lại khả năng tái sử dụng hoặc quyền sở hữu rõ hơn. Ngược lại, một module quá lớn chứa mạng, IAM, database, compute và mọi cấu hình ứng dụng có thể khiến một thay đổi nhỏ kéo theo review và triển khai rộng.

### Root module nên thể hiện môi trường và mục tiêu triển khai

Root module thường là nơi cung cấp biến môi trường, chọn phiên bản module, cấu hình provider và kết nối các thành phần. Ví dụ:

```hcl
module "network" {
  source = "../../../modules/network"

  name       = "orders-dev"
  cidr_block = var.vpc_cidr
  environment = "dev"
}

module "application_compute" {
  source = "../../../modules/compute-group"

  name       = "orders-dev-app"
  subnet_ids = module.network.private_subnet_ids
  min_size   = var.app_min_size
  max_size   = var.app_max_size
}
```

Ví dụ này thể hiện phụ thuộc dữ liệu: compute nhận subnet ID từ output của network. Trong triển khai thật, nên kiểm tra cách module được version hóa, provider được cấu hình và các giá trị theo môi trường được cấp. Root module không nên chứa bí mật dạng văn bản rõ.

## 3. Chọn ranh giới state theo quyền sở hữu và vòng đời

State của Terraform ghi nhận ánh xạ giữa địa chỉ tài nguyên trong cấu hình và tài nguyên thực tế mà Terraform quản lý. Ranh giới state quyết định những tài nguyên nào được plan và apply cùng nhau, ai cần quyền đọc/ghi state và phạm vi ảnh hưởng khi một lần chạy gặp lỗi.

Một state cho toàn bộ tổ chức có thể khiến plan lớn, quyền truy cập rộng và các nhóm phải chờ nhau. Một state cho từng tài nguyên lại tạo ra quá nhiều điểm bàn giao, phụ thuộc và quy trình vận hành. Ranh giới nên được chọn theo các tiêu chí sau:

| Tiêu chí | Nên cùng một state khi | Nên tách state khi |
|---|---|---|
| Chủ sở hữu | Cùng một nhóm chịu trách nhiệm | Nhóm khác nhau có quyền và trách nhiệm riêng |
| Vòng đời | Thường được tạo, cập nhật và hủy cùng nhau | Có lịch phát hành hoặc vòng đời khác nhau |
| Quyền truy cập | Cùng yêu cầu quyền và mức tin cậy | Cần tách quyền, account hoặc môi trường |
| Tần suất thay đổi | Thay đổi thường đi cùng nhau | Một phần thay đổi thường xuyên, phần khác ổn định |
| Phạm vi sự cố | Có thể phục hồi cùng nhau | Cần giới hạn blast radius hoặc phục hồi độc lập |
| Phụ thuộc | Quan hệ chặt, ít thay đổi giao diện | Có thể bàn giao qua output hoặc API ổn định |

Ví dụ, network nền tảng production có thể được quản lý trong state riêng vì thay đổi ít, cần quyền cao và ảnh hưởng nhiều ứng dụng. Mỗi ứng dụng có state riêng để triển khai compute hoặc tài nguyên gắn với ứng dụng mà không cần quyền sửa mạng lõi.

### Ví dụ bố trí backend theo môi trường và miền

Một backend có thể dùng key riêng cho mỗi root module:

```hcl
# live/dev/network/backend.tf
terraform {
  backend "s3" {
    bucket = "company-iac-state"
    key    = "dev/network/terraform.tfstate"
    region = "ap-southeast-1"
  }
}
```

Root module production/application có thể dùng key khác, chẳng hạn `production/application/terraform.tfstate`. Trong thực tế, bucket, role truy cập, mã hóa, versioning và state locking phải được cấu hình theo yêu cầu backend và chính sách của tổ chức. Backend block không dùng biến Terraform thông thường để tính key; có thể dùng partial backend configuration hoặc tệp cấu hình backend riêng cho từng root module.

Tách key không tự tạo ra bảo vệ hoàn chỉnh. Cần kết hợp phân quyền backend, mã hóa, sao lưu, audit log và khóa state. Không chia sẻ state bằng cách sao chép tệp state qua repository hoặc kênh chat.

## 4. Quản lý phụ thuộc giữa các miền và môi trường

Khi tách root module hoặc state, một miền có thể cần dữ liệu do miền khác tạo ra. Ví dụ, application cần private subnet ID từ network; cluster cần VPC ID; DNS cần endpoint của load balancer.

Có ba cách bàn giao thường gặp:

1. **Module output trong cùng root module:** phù hợp khi hai phần có thể được plan/apply cùng nhau và thuộc cùng ranh giới sở hữu.
2. **Output từ state khác:** có thể dùng `terraform_remote_state` hoặc cơ chế đọc output của backend. Cần bảo vệ quyền đọc state vì người đọc có thể có khả năng truy cập dữ liệu state rộng hơn các output được tham chiếu.
3. **Giao diện chia sẻ độc lập:** service catalog, parameter store, API nội bộ hoặc artifact có schema rõ ràng. Cách này phù hợp khi nhiều nhóm cần dữ liệu nhưng không nên được cấp quyền đọc toàn bộ state của nhau.

Ví dụ đọc output của network state:

```hcl
data "terraform_remote_state" "network" {
  backend = "s3"

  config = {
    bucket = "company-iac-state"
    key    = "dev/network/terraform.tfstate"
    region = "ap-southeast-1"
  }
}

module "application_compute" {
  source = "../../../modules/compute-group"

  subnet_ids = data.terraform_remote_state.network.outputs.private_subnet_ids
}
```

Đây là ví dụ minh họa. Cần xác minh output tồn tại, có kiểu dữ liệu đúng và thuộc đúng account, region, môi trường. Không nên truyền bí mật qua output state. Nếu network state thay đổi giao diện output, các root module phụ thuộc cần được kiểm tra và cập nhật theo kế hoạch tương thích.

Tránh tạo phụ thuộc vòng. Ví dụ, network không nên cần output từ application nếu application cũng cần network ID để tạo tài nguyên. Nếu hai miền cần thông tin lẫn nhau, hãy xem lại ranh giới trách nhiệm hoặc tạo một giao diện nền tảng thứ ba làm điểm kết nối.

## 5. Chọn monorepo hay nhiều repository

Mã IaC có thể nằm trong một repository lớn (*monorepo*) hoặc chia thành nhiều repository theo nhóm, miền hoặc vòng đời phát hành (*multi-repo*).

| Khía cạnh | Monorepo | Multi-repo |
|---|---|---|
| Chia sẻ module | Dễ dùng chung mã và thực hiện thay đổi đồng bộ | Cần version hóa và phát hành module dùng chung |
| Review | Có thể xem tác động xuyên nhiều miền trong một pull request | Pull request thường tập trung theo nhóm hoặc thành phần |
| Quyền truy cập | Có thể cần quy tắc thư mục và CODEOWNERS để giới hạn review | Dễ cấp quyền theo repository nhưng tăng số nơi quản lý |
| CI/CD | Cần phát hiện thư mục thay đổi và chạy đúng root module liên quan | Pipeline độc lập hơn theo repository |
| Phụ thuộc | Thay đổi giao diện module có thể được cập nhật cùng lúc | Phụ thuộc phiên bản đã phát hành, cần quản lý tương thích |
| Khả năng mở rộng | Có thể gặp pipeline lớn và nhiều nhóm cùng làm việc | Có thể tăng chi phí quản lý repository và quy trình phát hành |

Monorepo phù hợp khi nhóm cần thay đổi đồng bộ, chia sẻ nhiều module và có thể tổ chức quyền theo thư mục. Multi-repo phù hợp khi nhóm có quyền sở hữu, lịch phát hành hoặc yêu cầu truy cập độc lập. Không có một lựa chọn đúng cho mọi tổ chức; cần cân nhắc chi phí phối hợp, kiểm soát truy cập và cách quản lý phiên bản module.

## 6. Thiết kế cấu trúc thư mục để giới hạn phạm vi thay đổi

Một cấu trúc dễ hiểu thường tách mã tái sử dụng khỏi cấu hình triển khai:

```text
infra/
  modules/
    network/
    compute-group/
    database/
    workload-identity/
  live/
    dev/
      network/
      application-a/
      application-b/
    staging/
      network/
      application-a/
    production/
      network/
      application-a/
  policies/
  tests/
  docs/
```

Các quy ước có thể áp dụng:

- Tên thư mục thể hiện miền và môi trường, không chỉ là số thứ tự hoặc tên người tạo.
- Mỗi root module có cấu hình provider, backend và đầu vào riêng được quản lý rõ.
- Module dùng chung không chứa giá trị đặc thù của một môi trường cụ thể.
- Tệp ví dụ không chứa bí mật; giá trị nhạy cảm lấy từ secret manager hoặc cơ chế bảo vệ của CI/CD.
- Tài liệu module mô tả input/output, phụ thuộc, quyền cần thiết và tác động khi thay đổi.
- Các file sinh tự động, cache và artifact tạm không được commit trừ khi có lý do rõ ràng.

Không nên tạo thư mục môi trường bằng cách sao chép toàn bộ mã rồi chỉnh tay. Cách đó dễ làm các môi trường lệch nhau theo thời gian. Hãy dùng module chung và truyền giá trị theo môi trường qua biến hoặc cấu hình backend phù hợp.

## 7. Gắn phạm vi mã với review và pipeline

Phân chia mã chỉ có giá trị khi quy trình review và CI/CD hiểu được cấu trúc đó. Khi một pull request thay đổi `modules/network`, pipeline có thể chạy kiểm tra module và xác định các root module đang sử dụng module đó. Khi chỉ thay đổi `live/dev/application-a`, pipeline có thể giới hạn plan vào root module dev/application-a và các kiểm tra liên quan.

Một pipeline tham khảo:

```mermaid
flowchart TD
    A[Pull request] --> B[Phát hiện thư mục thay đổi]
    B --> C[Kiểm tra format, validate và test module]
    C --> D[Ánh xạ root module bị ảnh hưởng]
    D --> E[Tạo plan theo môi trường và miền]
    E --> F[Review plan và policy]
    F --> G{Được duyệt?}
    G -- Không --> H[Yêu cầu sửa đổi]
    H --> A
    G -- Có --> I[Apply bằng quyền phù hợp]
    I --> J[Xác minh và ghi nhận kết quả]
```

Một thay đổi module dùng chung có thể ảnh hưởng nhiều root module. Pipeline cần xác định các consumer liên quan thay vì chỉ chạy plan trong thư mục chứa module. Nếu không thể xác định tự động, có thể chạy kiểm tra rộng hơn hoặc yêu cầu người review chỉ rõ phạm vi ảnh hưởng.

Các cơ chế hỗ trợ:

- **CODEOWNERS hoặc quy tắc review:** gán người chịu trách nhiệm cho miền network, identity, compute và production.
- **Path-based pipeline:** chạy kiểm tra phù hợp với các thư mục thay đổi, nhưng phải tính đến module dùng chung và phụ thuộc ngược.
- **Policy check:** áp dụng quy tắc khác nhau theo môi trường; ví dụ production yêu cầu mã hóa, backup, vùng được phép và phê duyệt.
- **Plan riêng theo state:** không gộp các state độc lập vào một lệnh apply chỉ để giảm số job.
- **Quyền theo môi trường:** job dev và production dùng danh tính, backend và quyền cloud riêng.
- **Liên kết bằng chứng:** lưu commit SHA, module version, plan, người phê duyệt, pipeline run và kết quả xác minh.

## 8. Quản lý phiên bản module và thay đổi giao diện

Khi module được dùng ở nhiều root module hoặc nhiều repository, thay đổi giao diện của nó có thể ảnh hưởng nhiều nhóm. Cần coi module dùng chung như một thành phần có phiên bản:

- Ghi rõ input/output và ý nghĩa của chúng.
- Tránh đổi tên hoặc thay đổi kiểu biến mà không có kế hoạch tương thích.
- Kiểm thử module độc lập và kiểm thử ít nhất một root module tiêu biểu.
- Gắn tag hoặc phát hành phiên bản khi module được chia sẻ qua registry.
- Pin phiên bản module ở môi trường cần ổn định; nâng cấp theo pull request và plan được review.
- Ghi nhận thay đổi có thể làm tài nguyên bị thay thế hoặc yêu cầu migration.

Ví dụ tham chiếu module đã phát hành:

```hcl
module "network" {
  source  = "app.terraform.io/example/network/aws"
  version = "2.3.1"

  name       = "orders-production"
  cidr_block = var.vpc_cidr
}
```

Đối với module local trong cùng repository, có thể tham chiếu đường dẫn tương đối. Khi module được chia sẻ qua registry hoặc Git source, nên pin phiên bản hoặc ref bất biến phù hợp để tránh một lần plan sau này tự nhận mã module chưa được review.

## 9. Bảo mật và dữ liệu theo môi trường

Tổ chức mã cần phản ánh ranh giới bảo mật:

- Không đặt secret production trong tệp biến được commit hoặc thư mục dev chỉ vì dễ tái sử dụng.
- Giới hạn quyền đọc state theo nhóm và job cần thiết; state có thể chứa dữ liệu nhạy cảm.
- Dùng account/project, backend key và credential riêng cho production khi yêu cầu cách ly cao.
- Không xuất secret qua output để chia sẻ giữa root module.
- Giới hạn ai được thay đổi module IAM, network lõi và policy bảo mật.
- Bảo vệ artifact plan, log CI và tệp biến được sinh trong pipeline.

Một module dùng chung không nên tự cấp quyền rộng chỉ để hoạt động trong mọi môi trường. Hãy truyền các policy hoặc danh tính cần thiết qua giao diện rõ ràng và kiểm tra quyền theo môi trường. Các giá trị mặc định nên an toàn; production cần cấu hình tường minh cho những thuộc tính có ảnh hưởng lớn như public access, encryption, backup và retention.

## 10. Những lỗi tổ chức mã thường gặp

| Cách tổ chức chưa tốt | Hệ quả | Cách cải thiện |
|---|---|---|
| Một root module quản lý mọi miền và mọi môi trường | Plan lớn, quyền rộng, blast radius khó kiểm soát | Chia root module theo quyền sở hữu, môi trường và vòng đời |
| Sao chép toàn bộ mã cho từng môi trường | Dev, staging và production dần khác nhau | Dùng module chung và đầu vào riêng theo môi trường |
| Module chứa quá nhiều trách nhiệm | Thay đổi nhỏ ảnh hưởng nhiều thành phần | Chia module theo năng lực và giao diện rõ |
| Tạo module cho từng tài nguyên nhỏ | Quá nhiều lớp trừu tượng và phụ thuộc | Chỉ đóng gói khi có trách nhiệm hoặc khả năng tái sử dụng có ý nghĩa |
| Chia state theo từng tài nguyên | Quá nhiều output, backend và bước bàn giao | Nhóm tài nguyên theo chủ sở hữu và vòng đời |
| Đặt network production chung state với ứng dụng dev | Quyền và phạm vi thay đổi bị trộn lẫn | Tách theo môi trường và mức độ tin cậy |
| Dùng module source không pin phiên bản | Plan có thể nhận thay đổi chưa review | Pin phiên bản hoặc ref bất biến và nâng cấp có kiểm soát |
| Pipeline chỉ chạy thư mục bị sửa | Bỏ sót root module phụ thuộc module chung | Tính toán dependency và consumer bị ảnh hưởng |
| Chia sẻ state để trao đổi dữ liệu tùy tiện | Cấp quyền đọc state quá rộng | Dùng output có kiểm soát hoặc giao diện chia sẻ riêng |

## 11. Danh sách kiểm tra trước khi chốt cấu trúc

- [ ] Các miền hạ tầng và chủ sở hữu của chúng đã được xác định.
- [ ] Mỗi môi trường có cấu hình, quyền và state phù hợp với mức độ tin cậy.
- [ ] Root module thể hiện rõ đơn vị plan/apply và phạm vi thay đổi.
- [ ] Module dùng chung có input/output rõ, không chứa cấu hình riêng của một môi trường.
- [ ] Ranh giới state phản ánh quyền sở hữu, vòng đời, quyền truy cập và nhu cầu phục hồi.
- [ ] Phụ thuộc giữa các state được bàn giao qua giao diện ổn định và không tạo vòng lặp.
- [ ] Pipeline phát hiện cả root module phụ thuộc vào module dùng chung bị thay đổi.
- [ ] Review, CODEOWNERS, policy và quyền apply phù hợp với miền và môi trường.
- [ ] Phiên bản module/provider được quản lý và nâng cấp có kiểm soát.
- [ ] State, secrets, plan và artifact được bảo vệ theo đúng mức độ nhạy cảm.

Một cấu trúc IaC tốt giúp người đọc nhanh chóng xác định mã thuộc miền nào, môi trường nào và một thay đổi có thể ảnh hưởng đến phạm vi nào. Khi module, root module, state và pipeline được chia theo trách nhiệm và vòng đời thực tế, nhóm có thể tái sử dụng mã mà vẫn giữ review tập trung, quyền truy cập giới hạn và triển khai có thể kiểm soát.
