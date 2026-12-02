# Giới hạn của workspace hoặc thư mục trong việc bảo đảm cách ly

Khi tổ chức Infrastructure as Code (IaC), nhóm thường tách môi trường bằng workspace, thư mục hoặc các root module riêng. Cách tổ chức này giúp quản lý cấu hình và state thuận tiện hơn, nhưng bản thân tên workspace hay đường dẫn thư mục không tạo ra ranh giới bảo mật. Nếu các môi trường vẫn dùng chung thông tin xác thực, quyền truy cập, tài khoản cloud hoặc backend state, một thao tác nhầm vẫn có thể tác động đến môi trường khác.

Để hiểu mức độ cách ly thực tế, cần phân biệt **ranh giới tổ chức cấu hình**, **ranh giới state** và **ranh giới bảo mật/vận hành**. Workspace và thư mục chủ yếu hỗ trợ hai lớp đầu. Cách ly mạnh cần thêm quyền IAM riêng, tài khoản hoặc project riêng, backend được phân quyền, mạng và quy trình triển khai độc lập.

## 1. Ba lớp cách ly cần phân biệt

Một môi trường IaC có thể được xem xét qua ba lớp:

| Lớp | Mục tiêu | Ví dụ cơ chế |
|---|---|---|
| Tổ chức cấu hình | Giúp nhóm xác định bộ cấu hình và đầu vào của từng môi trường | Thư mục dev, staging, production; workspace; root module |
| Quản lý trạng thái | Ngăn các lần chạy ghi nhầm hoặc cùng quản lý một tập tài nguyên | State riêng, backend key riêng, locking, quyền đọc/ghi state |
| Bảo mật và vận hành | Hạn chế ai có thể tác động đến môi trường và giới hạn ảnh hưởng khi có lỗi | Account/project/subscription riêng, IAM role riêng, network policy, pipeline và phê duyệt riêng |

Một thư mục production có thể làm cho cấu hình sản xuất dễ nhận biết, nhưng hệ điều hành vẫn cho phép người có quyền truy cập đọc hoặc chạy các tệp đó. Một workspace production có thể giữ state riêng, nhưng người dùng vẫn có thể chọn workspace khác nếu họ có quyền truy cập backend và thông tin xác thực phù hợp.

Vì vậy, khi đánh giá cách ly, không nên chỉ hỏi đã tách workspace hay thư mục chưa. Cần hỏi thêm state được lưu ở đâu, ai có quyền đọc/ghi state, công cụ đang dùng danh tính nào và danh tính đó có thể tác động đến những tài nguyên nào.

## 2. Giới hạn của Terraform CLI workspaces

Terraform CLI workspace cho phép một thư mục cấu hình làm việc với nhiều state độc lập. Mỗi workspace có state riêng, nhờ đó cùng một cấu hình có thể quản lý nhiều instance hạ tầng tương tự.

Ví dụ, người vận hành có thể tạo và chuyển workspace:

~~~bash
terraform workspace new dev
terraform workspace new staging
terraform workspace new production

terraform workspace select staging
terraform workspace show
~~~

Terraform có thể dùng tên workspace trong biểu thức terraform.workspace để thay đổi tên tài nguyên hoặc một số tham số:

~~~hcl
locals {
  environment = terraform.workspace
}

resource "aws_s3_bucket" "logs" {
  bucket = format("example-%s-logs", local.environment)
}
~~~

Đoạn mã dùng tên workspace để tạo tên bucket khác nhau giữa các lần triển khai. Cách đặt tên giúp tránh trùng tên tài nguyên, nhưng không ngăn danh tính có quyền rộng truy cập hoặc thay đổi tài nguyên của workspace khác.

Các workspace có state riêng, nhưng vẫn dùng chung thư mục cấu hình, backend configuration và phần lớn ngữ cảnh thực thi. Nếu cùng một cấu hình provider sử dụng một danh tính AWS có quyền trên cả dev và production, người có thể chạy Terraform với danh tính đó vẫn có khả năng tác động đến cả hai môi trường.

Terraform CLI workspace không tự cung cấp:

- Phân quyền để người dùng dev chỉ nhìn thấy workspace dev.
- Danh tính cloud riêng cho từng workspace.
- Chính sách mạng hoặc tài khoản cloud độc lập.
- Backend vật lý riêng hoặc quyền truy cập riêng cho từng state.
- Cơ chế phê duyệt bắt buộc trước khi apply production.
- Bảo đảm rằng người vận hành đang chọn đúng workspace trước khi chạy lệnh.

Do đó, CLI workspaces thường phù hợp khi cần nhiều bản triển khai tương tự, cùng nhóm vận hành và cùng mô hình quyền truy cập. Chúng ít phù hợp hơn khi production cần ranh giới quyền, danh tính, quy trình phê duyệt hoặc chính sách bảo mật riêng.

### Không nhầm Terraform CLI workspace với workspace của dịch vụ điều phối từ xa

Tên workspace còn được dùng trong các dịch vụ như HCP Terraform. Workspace của dịch vụ từ xa có thể là đơn vị quản lý cấu hình, state, biến, quyền thành viên và quy trình chạy theo khả năng của dịch vụ. Những quyền kiểm soát đó đến từ nền tảng điều phối từ xa và cách tổ chức cấu hình, không phải tự động có trong khái niệm Terraform CLI workspace.

Khi đánh giá một thiết kế, hãy xác định rõ đang nói đến CLI workspace, workspace của dịch vụ quản lý từ xa hay một thư mục làm việc trong repository. Các khái niệm có tên giống nhau nhưng ranh giới và khả năng phân quyền khác nhau.

## 3. Giới hạn của việc tách thư mục

Một cách tổ chức phổ biến là tạo root module riêng cho từng môi trường:

~~~text
infrastructure/
  modules/
    network/
    application/
    storage/
  environments/
    dev/
      main.tf
      backend.hcl
      terraform.tfvars
    staging/
      main.tf
      backend.hcl
      terraform.tfvars
    production/
      main.tf
      backend.hcl
      terraform.tfvars
~~~

Mỗi thư mục môi trường có thể chứa cấu hình root module, biến đầu vào và cấu hình backend riêng. Cách này giúp nhóm nhìn thấy rõ điểm bắt đầu của từng lần chạy và có thể sử dụng cùng module tái sử dụng với các tham số khác nhau.

Tuy nhiên, thư mục chỉ là ranh giới trên hệ thống tệp:

- Người có quyền đọc repository có thể đọc nhiều thư mục môi trường.
- Người có quyền chạy pipeline có thể chọn đường dẫn của môi trường khác nếu pipeline không giới hạn.
- Hai thư mục có thể vô tình trỏ đến cùng backend key hoặc cùng state.
- Hai root module có thể dùng chung một IAM role có quyền trên tất cả tài khoản hoặc project.
- Một script ở thư mục cha có thể chạy nhiều root module trong cùng một job.
- Tách thư mục không ngăn người dùng gọi API cloud trực tiếp bằng credential có sẵn.

Vì vậy, tách thư mục giúp giảm nhầm lẫn trong cấu trúc mã, nhưng không đủ để ngăn truy cập hoặc thay đổi trái phép.

## 4. State riêng là cần thiết nhưng chưa đủ

Mỗi môi trường nên có state riêng để các lần plan/apply chỉ theo dõi tài nguyên thuộc phạm vi đã xác định. Ví dụ, dev và production không nên dùng chung một state chứa cả máy chủ thử nghiệm và cơ sở dữ liệu sản xuất.

Với backend S3, có thể dùng các key riêng:

~~~hcl
terraform {
  backend "s3" {}
}
~~~

Ví dụ file cấu hình backend cho dev:

~~~hcl
bucket = "company-terraform-state"
key    = "dev/network/terraform.tfstate"
region = "ap-southeast-1"
~~~

File cấu hình backend cho production có key khác:

~~~hcl
bucket = "company-terraform-state"
key    = "production/network/terraform.tfstate"
region = "ap-southeast-1"
~~~

Nhóm có thể khởi tạo thư mục tương ứng với file backend đã chọn, chẳng hạn:

~~~bash
terraform init -backend-config=backend.hcl
~~~

Key riêng giúp các state không ghi đè cùng một đối tượng. Nhưng nếu cùng một IAM role có quyền đọc, ghi hoặc xóa toàn bộ bucket, state production vẫn có thể bị truy cập từ pipeline dev. Tách key không tự tạo quyền truy cập độc lập.

Để bảo vệ state, cần xem xét:

- Quyền đọc, ghi và xóa theo từng môi trường hoặc từng backend.
- Mã hóa khi lưu và khi truyền.
- Cơ chế khóa state hoặc kiểm soát đồng thời phù hợp với backend.
- Sao lưu và khả năng khôi phục state.
- Nhật ký truy cập và thay đổi.
- Hạn chế quyền truy cập state vì state có thể chứa dữ liệu nhạy cảm.

Nếu mức độ nhạy cảm cao, có thể dùng bucket, tài khoản lưu trữ hoặc backend riêng cho production với chính sách IAM riêng. Cách này tạo ranh giới quyền rõ hơn so với việc chỉ dùng các key khác nhau trong cùng một bucket.

## 5. Credential và quyền IAM quyết định phạm vi tác động

Một công cụ IaC thực thi thao tác bằng danh tính mà provider hoặc hệ thống triển khai sử dụng. Nếu tất cả môi trường dùng chung một credential có quyền quản trị rộng, workspace hoặc thư mục riêng không ngăn được việc tác động nhầm môi trường.

Một thiết kế an toàn hơn thường có:

- Danh tính triển khai dev chỉ có quyền trên tài khoản hoặc project dev.
- Danh tính staging chỉ có quyền trên staging.
- Danh tính production riêng, chỉ pipeline production hoặc người được ủy quyền mới có thể sử dụng.
- Quyền đọc/plan và quyền apply được phân tách khi công cụ và quy trình hỗ trợ.
- Quyền truy cập state được cấp theo môi trường và theo vai trò.
- Credential ngắn hạn hoặc workload identity thay cho khóa truy cập dài hạn khi nền tảng hỗ trợ.

Ví dụ về phân định:

| Danh tính | Phạm vi được phép | Hoạt động |
|---|---|---|
| iac-dev-runner | Tài khoản/project dev | Plan và apply dev |
| iac-staging-runner | Tài khoản/project staging | Plan; apply theo quy trình staging |
| iac-production-plan | Tài khoản/project production, quyền đọc cần thiết | Đọc trạng thái và tạo plan |
| iac-production-apply | Tài khoản/project production, quyền thay đổi có giới hạn | Apply sau phê duyệt |

Tên danh tính trong bảng chỉ là ví dụ. Điều quan trọng là quyền thực tế được giới hạn bằng IAM, trust policy và chính sách của nền tảng cloud. Không nên dựa vào tên biến environment=production hoặc điều kiện trong mã nguồn để thay thế quyền kiểm soát ở phía nền tảng.

## 6. Tài khoản, project và subscription tạo ranh giới mạnh hơn

Khi yêu cầu cách ly cao, hãy cân nhắc tách môi trường ở cấp tài khoản hoặc đơn vị quản lý tương đương:

- AWS account riêng cho dev, staging và production.
- Azure subscription riêng hoặc các management group với policy phù hợp.
- Google Cloud project riêng, có thể nằm trong folder hoặc organization theo cấu trúc quản trị.

Ranh giới này giúp tách nhiều loại tài nguyên và chính sách như IAM, quota, billing, audit log, network và policy. Nó làm giảm khả năng một credential của môi trường thử nghiệm có thể thay đổi tài nguyên sản xuất, nếu trust và quyền liên tài khoản được cấu hình đúng.

Tách account/project không tự động bảo đảm an toàn tuyệt đối. Quyền cross-account, service principal, role assumption, tổ chức mạng và tài khoản quản trị trung tâm vẫn có thể tạo đường truy cập giữa các môi trường. Cần kiểm tra cả quyền kế thừa và quan hệ tin cậy.

Với môi trường quan trọng, nên có guardrail ở cấp tổ chức như policy cấm tắt audit, cấm xóa log bảo mật, giới hạn vùng triển khai hoặc yêu cầu mã hóa. Các guardrail này giúp giảm rủi ro ngay cả khi mã IaC có lỗi.

## 7. Mạng và dữ liệu cũng cần được cách ly

Hai môi trường có state riêng và IAM riêng vẫn có thể dùng chung một mạng phẳng hoặc cùng một kho dữ liệu. Điều này có thể tạo đường truy cập không mong muốn.

Hãy đánh giá:

- Dải mạng, subnet, route và firewall có phân biệt môi trường không?
- Production có bị truy cập trực tiếp từ mạng dev hoặc máy trạm thử nghiệm không?
- Database và bucket có chính sách truy cập giới hạn theo danh tính và môi trường không?
- Secret của production có thể được đọc từ pipeline dev không?
- Log, backup và dữ liệu thử nghiệm có chứa thông tin production không?
- Có luồng chia sẻ dữ liệu nào cần phê duyệt, lọc hoặc ẩn danh không?

Môi trường dev nên dùng dữ liệu giả lập hoặc dữ liệu đã được xử lý phù hợp. Không nên sao chép dữ liệu production sang môi trường ít được bảo vệ hơn chỉ vì thư mục và state đã tách riêng.

## 8. Pipeline có thể phá vỡ cách ly nếu quyền không được giới hạn

Một repository có thể chứa nhiều thư mục môi trường, nhưng pipeline vẫn là thành phần quyết định lệnh nào được chạy, bằng credential nào và trên nhánh hoặc sự kiện nào.

Ví dụ, pipeline có thể vô tình chạy terraform apply trong thư mục production khi một pull request chỉ thay đổi cấu hình dev. Hoặc một job dev có thể nhận biến bí mật production do cấu hình phạm vi secret quá rộng.

Quy trình CI/CD nên:

1. Xác định môi trường từ cấu hình pipeline đã được kiểm soát, không chỉ từ một chuỗi do người dùng tự nhập.
2. Ràng buộc job với đúng thư mục root module và backend tương ứng.
3. Cấp credential riêng cho từng môi trường và chỉ trong thời gian job cần.
4. Giới hạn secret theo environment, branch, repository hoặc deployment context phù hợp.
5. Yêu cầu review và phê duyệt riêng cho production.
6. Dùng plan artifact gắn với commit và môi trường cụ thể; kiểm tra lại trước apply.
7. Ghi nhận người phê duyệt, danh tính thực thi, commit, backend và kết quả triển khai.
8. Chặn job dev truy cập credential hoặc backend của production bằng quyền ở hệ thống CI/CD và cloud.

Điều kiện trong YAML pipeline hoặc câu lệnh shell giúp giảm lỗi thao tác, nhưng quyền thực tế vẫn phải được kiểm soát ở hệ thống cấp credential và nền tảng đích. Nếu job dev có thể lấy credential production, một điều kiện kiểm tra sai hoặc bị bỏ qua có thể làm mất tác dụng của cách tách thư mục.

## 9. So sánh mức độ cách ly của các cách tổ chức

| Cách tổ chức | Tách cấu hình | Tách state | Tách quyền thực thi | Mức cách ly đạt được |
|---|---|---|---|---|
| Chỉ dùng tên workspace | Không; cùng cấu hình | Có state riêng theo workspace | Không tự tách | Thấp |
| Chỉ tách thư mục | Có | Tùy backend được cấu hình | Không tự tách | Thấp |
| Tách thư mục và backend key | Có | Có | Không tự tách nếu cùng quyền backend/cloud | Trung bình về tổ chức và state |
| Tách root module, backend và IAM role | Có | Có | Có phân quyền theo role | Cao hơn, tùy phạm vi quyền |
| Tách account/project, state backend, IAM, network và pipeline | Có | Có | Có ranh giới ở nhiều lớp | Mạnh hơn cho môi trường nhạy cảm |

Không có một mô hình duy nhất phù hợp với mọi tổ chức. Mức độ cách ly cần tương xứng với tác động nếu môi trường bị thay đổi nhầm, yêu cầu tuân thủ, quyền sở hữu và chi phí vận hành.

## 10. Một mô hình tham khảo cho dev, staging và production

Một tổ chức có thể tổ chức repository và nền tảng như sau:

~~~text
infrastructure/
  modules/
    network/
    application/
    storage/
  environments/
    dev/
    staging/
    production/
~~~

Các module dùng chung được quản lý phiên bản và kiểm thử. Mỗi thư mục môi trường là một root module riêng, có đầu vào và backend state riêng. Phía cloud có account hoặc project riêng, cùng danh tính triển khai giới hạn theo môi trường. Pipeline production có phê duyệt và credential riêng.

~~~mermaid
flowchart TD
    A["Repository IaC"] --> B["Shared modules"]
    A --> C["Root module: dev"]
    A --> D["Root module: staging"]
    A --> E["Root module: production"]
    B --> C
    B --> D
    B --> E
    C --> F["Dev state + dev identity"]
    D --> G["Staging state + staging identity"]
    E --> H["Production state + production identity"]
    F --> I["Dev account/project"]
    G --> J["Staging account/project"]
    H --> K["Production account/project"]
    H --> L["Production approval gate"]
~~~

Trong mô hình này, module được tái sử dụng nhưng state và quyền triển khai được tách theo môi trường. Nhóm có thể dùng cùng logic cấu hình, đồng thời áp dụng quy mô, quota, mạng và chính sách khác nhau thông qua đầu vào được kiểm soát.

## 11. Các lỗi cách ly thường gặp

| Lỗi | Vì sao workspace/thư mục không ngăn được | Kiểm soát cần bổ sung |
|---|---|---|
| Chạy nhầm workspace | Người chạy vẫn có thể chuyển workspace nếu có quyền | Kiểm tra workspace, pipeline guard và credential theo môi trường |
| Hai thư mục dùng chung state | Đường dẫn khác nhau nhưng backend key giống nhau | Xác định backend riêng và kiểm tra state mapping |
| Dev dùng credential quản trị toàn tổ chức | Workspace không giới hạn quyền cloud | IAM role riêng và quyền tối thiểu |
| Pipeline dev đọc secret production | Thư mục không kiểm soát phạm vi secret của CI/CD | Secret scope và deployment permission riêng |
| Module dùng chung xóa tài nguyên ngoài phạm vi | Module có thể được gọi với provider hoặc state không phù hợp | Kiểm tra provider truyền vào, ownership và plan |
| Dev truy cập database production | State riêng không chặn đường mạng hoặc quyền dữ liệu | Network segmentation, IAM/database policy và dữ liệu phù hợp |
| Người dùng có quyền xóa state production | Key riêng không hữu ích nếu IAM cho phép xóa mọi key | Backend/account riêng, policy và backup |

## 12. Cách kiểm tra một thiết kế cách ly

Trước khi đưa mô hình vào sử dụng, hãy kiểm tra theo các câu hỏi:

- Mỗi môi trường có root module hoặc cấu hình được xác định rõ không?
- Workspace đang dùng là Terraform CLI workspace hay workspace của dịch vụ từ xa?
- Mỗi môi trường có state riêng và backend key chính xác không?
- Quyền đọc, ghi, xóa state có được giới hạn theo môi trường không?
- Provider đang dùng danh tính nào và danh tính đó có thể tác động đến môi trường nào?
- Account, project hoặc subscription có tách biệt theo mức độ rủi ro không?
- Mạng, secret, dữ liệu, log và backup có được giới hạn phù hợp không?
- Pipeline có ràng buộc thư mục, backend, credential và phê duyệt đúng môi trường không?
- Có kiểm tra plan để phát hiện tài nguyên nằm ngoài phạm vi dự kiến không?
- Có quy trình khôi phục state và điều tra khi chạy nhầm môi trường không?

Một phép thử hữu ích là dùng danh tính của dev để thử đọc state production và gọi một thao tác không thay đổi trên tài nguyên production. Nếu danh tính dev vẫn có thể truy cập hoặc thao tác ngoài phạm vi dự kiến, ranh giới cách ly chưa được thực thi ở lớp quyền.

## 13. Nguyên tắc thiết kế

- Dùng workspace hoặc thư mục để tổ chức cấu hình và state theo nhu cầu, không xem tên của chúng là cơ chế bảo mật.
- Tạo state riêng cho từng môi trường và bảo vệ quyền truy cập backend.
- Dùng danh tính thực thi riêng với quyền tối thiểu cho từng môi trường.
- Tách account, project hoặc subscription khi tác động và yêu cầu bảo mật đòi hỏi ranh giới mạnh.
- Phân đoạn mạng và kiểm soát quyền truy cập dữ liệu giữa các môi trường.
- Giới hạn secret và credential theo pipeline, môi trường và danh tính.
- Yêu cầu phê duyệt và lưu vết riêng cho production.
- Kiểm tra plan, backend và danh tính trước khi apply.
- Thử nghiệm quyền truy cập chéo để xác minh ranh giới bằng hành vi thực tế.

Workspace và thư mục là công cụ tổ chức hữu ích trong IaC. Chúng giúp nhóm làm việc rõ ràng hơn với cấu hình và state, nhưng cách ly thực sự phụ thuộc vào backend, danh tính, quyền truy cập, tài khoản nền tảng, mạng và pipeline. Thiết kế các lớp này đồng bộ sẽ giảm nguy cơ một thao tác ở môi trường này tác động đến môi trường khác.
