# Tạo, chọn, liệt kê và xóa CLI workspace đúng điều kiện

## Mục tiêu

Terraform CLI workspace cho phép một root module và cùng một bộ cấu hình làm việc với nhiều state độc lập trong cùng backend. Mỗi workspace có state riêng, nhờ đó nhóm có thể tách trạng thái của các môi trường hoặc bản triển khai có cùng cấu trúc. Tuy nhiên, thao tác workspace ảnh hưởng trực tiếp đến state mà Terraform sẽ đọc và cập nhật. Chọn nhầm workspace có thể khiến một plan hợp lệ nhắm tới sai môi trường; xóa workspace sai cách có thể làm mất state tracking trong khi tài nguyên thật vẫn tồn tại.

Bài học thuộc module `DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM`. Module hướng dẫn thực hành quản lý hạ tầng bằng Terraform và HCL, từ provider, resource, module đến quy trình `plan`/`apply` và đồ thị phụ thuộc; đồng thời giúp bạn bảo vệ state, sử dụng backend và khóa, phát hiện drift, kiểm thử thay đổi và tích hợp CI/CD để triển khai hạ tầng có kiểm soát. Trong chương `Môi trường và workspace`, bài này hướng dẫn tạo, chọn, liệt kê và xóa CLI workspace, đồng thời xác định các điều kiện cần kiểm tra để bảo vệ state và tài nguyên.

Sau khi hoàn thành, bạn có thể:

- Giải thích CLI workspace là gì và mỗi workspace liên kết với một state riêng như thế nào.
- Liệt kê workspace và xác định workspace hiện tại.
- Tạo workspace mới và hiểu workspace nào được chọn sau khi tạo.
- Chuyển sang workspace đã tồn tại và kiểm tra state tương ứng.
- Xóa workspace khi nó không còn được sử dụng và không còn resource cần quản lý.
- Phân biệt xóa workspace với destroy tài nguyên thật.
- Giải thích rủi ro của `terraform workspace delete -force`.
- Tự động chọn hoặc tạo workspace trong CI/CD mà không triển khai nhầm môi trường.
- Nhận biết giới hạn của CLI workspace như một ranh giới phân tách môi trường và bảo mật.

## CLI workspace là gì?

Workspace là một phạm vi state độc lập gắn với cùng một cấu hình Terraform và backend. Khi chuyển workspace, Terraform dùng state của workspace đó để so sánh với cấu hình hiện tại. Các resource block và module vẫn là cùng một bộ cấu hình; state và các giá trị phụ thuộc workspace có thể khác nhau.

Một working directory mới thường bắt đầu với workspace tên `default`. Workspace `default` luôn tồn tại và không thể bị xóa. Khi tạo workspace khác, Terraform tạo state riêng cho workspace mới và tự động chuyển sang workspace đó.

Ví dụ một root module có thể có các workspace:

| Workspace | Mục đích minh họa | State |
|---|---|---|
| `default` | State mặc định của working directory | State riêng của `default` |
| `dev` | Bản triển khai development | State riêng của `dev` |
| `staging` | Bản triển khai staging | State riêng của `staging` |
| `prod` | Bản triển khai production | State riêng của `prod` |

Các workspace này không phải các thư mục cấu hình riêng. Chúng dùng cùng root module và cùng source code tại working directory hiện tại. Nếu cần cấu hình khác biệt lớn, quyền truy cập khác biệt hoặc vòng đời độc lập, nên cân nhắc root module và backend riêng cho từng môi trường.

## Khởi tạo thư mục trước khi thao tác workspace

Các lệnh workspace cần được chạy trong một working directory Terraform đã được khởi tạo. Trước tiên, chuyển đến root module và chạy init:

```shell
cd terraform-project
terraform init
```

`terraform init` cài provider/module và khởi tạo backend. Nếu backend đã được cấu hình, Terraform xác định nơi lưu state cho các workspace. Không chạy workspace command từ một thư mục khác chỉ vì thư mục đó có cùng tên project; hãy xác minh root module và backend trước.

Với remote backend, cần có quyền truy cập backend và workspace state tương ứng. Với local backend, các state của workspace không mặc định được lưu cùng một file state duy nhất; Terraform tổ chức chúng theo cơ chế lưu trữ local backend.

## Liệt kê workspace bằng terraform workspace list

Dùng lệnh:

```shell
terraform workspace list
```

Lệnh hiển thị các workspace hiện có trong backend mà working directory đang sử dụng. Dấu `*` đứng trước tên cho biết workspace hiện tại:

```text
  default
  dev
* staging
  prod
```

Trong ví dụ, `staging` là workspace đang được chọn. Lệnh list chỉ cho biết workspace nào tồn tại và workspace hiện tại; nó không xác nhận resource trong state có đúng môi trường hoặc backend có đang trỏ tới tài khoản mong muốn hay không.

Nếu không thấy workspace dự kiến, hãy kiểm tra lại backend, working directory và quyền truy cập. Không vội tạo workspace trùng tên trong một backend khác vì điều đó có thể tạo state rỗng trong khi state thật nằm ở nơi khác.

## Xem workspace hiện tại bằng terraform workspace show

Dùng:

```shell
terraform workspace show
```

Lệnh trả về tên workspace đang được chọn, ví dụ:

```text
staging
```

Nên kiểm tra workspace hiện tại trước mỗi lần plan hoặc apply, đặc biệt trong pipeline chạy nhiều môi trường. Có thể kết hợp với kiểm tra backend, biến môi trường và provider identity để xác nhận đầy đủ ngữ cảnh triển khai.

Workspace hiện tại cũng có thể được tham chiếu trong cấu hình bằng biểu thức `terraform.workspace`. Ví dụ:

```hcl
locals {
  environment = terraform.workspace
  name_prefix = "orders-${local.environment}"
}

resource "aws_s3_bucket" "logs" {
  bucket = "${local.name_prefix}-logs"
}
```

Với workspace `dev`, tên bucket được tạo theo prefix `orders-dev`; với workspace `staging`, prefix trở thành `orders-staging`. Ví dụ chỉ minh họa cách lấy tên workspace; tên bucket thực tế phải đáp ứng quy tắc đặt tên của AWS và tính duy nhất toàn cầu. Không dùng `terraform.workspace` như bằng chứng duy nhất rằng provider đang xác thực vào đúng account.

## Tạo workspace mới bằng terraform workspace new

Dùng `terraform workspace new` kèm tên workspace:

```shell
terraform workspace new dev
```

Lệnh tạo workspace `dev` và tự động chọn workspace vừa tạo. Nếu tạo thành công, Terraform thông báo đã chuyển sang workspace mới.

Có thể tạo thêm workspace:

```shell
terraform workspace new staging
terraform workspace new prod
```

Sau mỗi lệnh tạo thành công, workspace vừa tạo trở thành workspace hiện tại. Vì vậy, nếu chạy liên tiếp các lệnh trên, lệnh cuối cùng khiến `prod` được chọn. Hãy kiểm tra bằng `terraform workspace show` trước khi plan.

Nếu tên workspace đã tồn tại, lệnh `new` báo lỗi thay vì ghi đè state hiện có. Khi workspace đã tồn tại và bạn muốn chuyển sang nó, dùng `terraform workspace select`.

Workspace mới thường bắt đầu với state trống. Terraform không tự sao chép resource từ workspace khác và cũng không tạo hạ tầng chỉ vì workspace được tạo. Resource chỉ được tạo khi cấu hình được plan và apply trong workspace đó.

## Chọn workspace bằng terraform workspace select

Để chuyển sang workspace đã tồn tại:

```shell
terraform workspace select staging
```

Terraform chuyển working directory sang state của `staging`. Cấu hình HCL vẫn giữ nguyên; từ thời điểm này các lệnh plan/apply sẽ đọc và cập nhật state của workspace đang chọn.

Sau khi chọn, xác minh:

```shell
terraform workspace show
terraform workspace list
```

Không chọn workspace chỉ dựa trên tên. Hãy đối chiếu tên với backend, biến môi trường, provider account/role và region. Workspace `prod` trong một backend thử nghiệm không tự động là production; tên workspace không chứng minh tài khoản cloud hoặc state key đang được sử dụng.

### Chọn hoặc tạo nếu chưa tồn tại

Terraform hỗ trợ tùy chọn `-or-create` cho lệnh select:

```shell
terraform workspace select -or-create dev
```

Nếu workspace `dev` đã có, Terraform chọn nó. Nếu chưa có, Terraform tạo workspace mới rồi chọn. Tùy chọn này hữu ích trong CI/CD khi pipeline cần bảo đảm workspace tồn tại trước khi plan.

Hãy dùng tên workspace được xác định từ cấu hình pipeline đã kiểm soát. Không lấy tên workspace tùy ý từ input không tin cậy hoặc cho phép người chạy tự nhập tên production mà không có kiểm tra. Sau lệnh `-or-create`, nên xác minh workspace và backend trước khi tiếp tục.

## State của từng workspace được lưu ở đâu?

Vị trí state phụ thuộc backend. Với local backend, state mặc định thường ở `terraform.tfstate`; các workspace khác được lưu riêng dưới thư mục `terraform.tfstate.d/`. Với remote backend, backend áp dụng quy tắc riêng để phân biệt state của từng workspace.

Ví dụ cấu hình S3 backend:

```hcl
terraform {
  backend "s3" {
    bucket               = "company-terraform-state"
    key                  = "orders/terraform.tfstate"
    region               = "ap-southeast-1"
    workspace_key_prefix = "env"
    use_lockfile         = true
    encrypt              = true
  }
}
```

Với S3 backend và cấu hình `workspace_key_prefix = "env"`, state của workspace không mặc định được lưu cùng key của `default`. Ví dụ workspace `staging` được ánh xạ theo prefix workspace và key do backend tạo ra. Hãy kiểm tra quy tắc đường dẫn cụ thể của backend để xác định chính xác object key.

Với cấu hình trên, key của workspace `staging` có dạng `env/staging/orders/terraform.tfstate`; workspace `default` tiếp tục dùng key gốc `orders/terraform.tfstate`. Nếu không khai báo `workspace_key_prefix`, S3 backend dùng prefix mặc định `env:` cho các workspace khác `default`.

Workspace state độc lập không có nghĩa backend hoặc credential độc lập. Nếu cùng một role có quyền đọc mọi object trong bucket, người hoặc pipeline đó có thể truy cập state của nhiều workspace. Cần phân quyền theo backend key/prefix hoặc tách backend/account khi cần ranh giới bảo mật rõ ràng.

## Xóa workspace bằng terraform workspace delete

Chỉ xóa workspace khi đã xác nhận nó không còn cần thiết và state của nó không còn resource cần Terraform quản lý.

Trước tiên, xem workspace hiện tại và danh sách workspace:

```shell
terraform workspace show
terraform workspace list
```

Nếu workspace cần xóa đang được chọn, chuyển sang một workspace khác trước. Ví dụ:

```shell
terraform workspace select default
```

Sau đó xóa workspace không còn sử dụng:

```shell
terraform workspace delete dev
```

Lệnh delete mặc định từ chối xóa workspace đang chứa resource được Terraform quản lý. Đây là bảo vệ quan trọng để tránh xóa state tracking khi tài nguyên thật vẫn tồn tại. Workspace hiện tại không thể bị xóa; workspace `default` cũng không thể bị xóa.

Nếu workspace chưa có resource được quản lý, lệnh delete có thể xóa workspace đó. Sau khi xóa, xác minh lại danh sách:

```shell
terraform workspace list
```

Không coi thao tác xóa workspace là cách dọn dẹp hạ tầng. Lệnh này quản lý workspace/state, không thay thế quy trình destroy tài nguyên.

## Điều kiện trước khi xóa workspace

Trước khi chạy delete, hãy xác nhận:

1. Đang ở đúng root module và backend.
2. Workspace đích có đúng tên và không phải workspace hiện tại.
3. Workspace đích không phải `default`.
4. State của workspace đã được kiểm tra và không còn resource cần quản lý.
5. Nếu resource còn tồn tại, đã có quyết định rõ ràng: giữ lại và chuyển ownership, hay destroy theo một change plan được duyệt.
6. State backup/version cần thiết đã được bảo vệ theo chính sách.
7. Không còn pipeline hoặc thành viên đang dùng workspace đó.

Với môi trường production hoặc state dùng chung, việc xóa workspace cần approval theo quy trình quản lý thay đổi. Không xóa chỉ vì workspace lâu không được dùng hoặc plan hiện tại không hiển thị thay đổi.

## `-force` có nghĩa gì và vì sao nguy hiểm?

Lệnh sau bỏ qua kiểm tra ngăn xóa workspace còn resource được quản lý:

```shell
terraform workspace delete -force dev
```

`-force` không chạy `terraform destroy` và không xóa tài nguyên thật trên cloud. Nó xóa workspace/state tracking dù state còn ghi nhận resource. Những tài nguyên đó có thể tiếp tục tồn tại nhưng Terraform không còn state tương ứng để quản lý trong workspace đã xóa. Kết quả có thể là tài nguyên mồ côi, khó phát hiện, khó cập nhật và phát sinh chi phí.

Chỉ cân nhắc `-force` khi đã có kế hoạch ownership thay thế được phê duyệt, ví dụ resource sẽ được import vào một state khác hoặc được quản lý bởi hệ thống khác. Trước khi thực hiện, cần:

- Xác định chính xác các resource address và ID thật trong state.
- Sao lưu state theo quy trình và xác minh bản backup có thể đọc.
- Xác định công cụ/state mới sẽ tiếp nhận ownership.
- Tạm dừng pipeline có thể thao tác trên workspace.
- Có kế hoạch import hoặc bàn giao, cùng người chịu trách nhiệm.
- Review kết quả sau khi chuyển để không còn resource không có chủ sở hữu.

Nếu mục tiêu là xóa cả hạ tầng, hãy thực hiện quy trình destroy trong workspace đúng:

```shell
terraform plan -destroy -out=destroy.tfplan
terraform show destroy.tfplan
terraform apply destroy.tfplan
```

Review saved plan và thực hiện apply theo approval. Khi state đã không còn resource cần quản lý, chuyển sang workspace khác rồi mới xóa workspace cũ. Không dùng `-force` thay cho destroy.

## Quy trình vòng đời workspace an toàn

Một quy trình thông thường có thể gồm:

```text
terraform init
       |
       v
terraform workspace list
       |
       v
terraform workspace show
       |
       v
new hoặc select workspace
       |
       v
xác minh backend, account, region, variables
       |
       v
terraform plan và review
       |
       v
apply theo approval
       |
       v
khi ngừng dùng: kiểm tra state và resource
       |
       v
destroy/bàn giao nếu cần
       |
       v
select workspace khác, rồi delete workspace rỗng
```

Các lệnh tạo/chọn/xem workspace không thay đổi hạ tầng. Plan/apply mới là quy trình kiểm soát thay đổi resource. Delete workspace tác động tới state tracking; destroy tác động tới tài nguyên thật. Luôn phân biệt ba nhóm thao tác này khi viết runbook.

## Sử dụng CLI workspace trong CI/CD

Pipeline nên chọn workspace một cách tường minh và kiểm tra trước khi tạo plan:

```shell
terraform init -input=false
terraform workspace select -or-create "$TF_WORKSPACE"
terraform workspace show
terraform plan -input=false -var-file="$TF_ENV.tfvars" -out=tfplan
```

Đoạn lệnh minh họa cho shell kiểu Unix; cú pháp biến môi trường trong PowerShell khác. `TF_WORKSPACE` và `TF_ENV` phải được pipeline cấp từ cấu hình đã kiểm soát. Không mặc định rằng hai biến này tự động tồn tại hoặc cùng một biến có thể thay thế cả workspace, backend và provider environment.

Một pipeline production nên kiểm tra thêm:

- Workspace có thuộc danh sách được phép của job không?
- Backend và state key có đúng môi trường không?
- Provider identity có đúng account/project/subscription không?
- Region và file biến có khớp workspace không?
- Saved plan được tạo từ đúng commit và workspace không?
- Apply có sử dụng đúng saved plan đã được review không?

Không cho hai job đồng thời thao tác cùng một workspace/state nếu pipeline không có cơ chế điều phối phù hợp. Backend state locking bảo vệ thao tác state theo backend, nhưng concurrency control của pipeline vẫn hữu ích để tránh job chạy chồng và tạo plan cũ.

## CLI workspace có phải ranh giới bảo mật không?

Không. CLI workspace tạo state riêng nhưng thường dùng chung:

- Root module và source code.
- Provider requirements và phần lớn provider configuration.
- Quy trình CI/CD và các identity được cấp cho working directory.
- Backend hoặc phạm vi lưu trữ lớn hơn chứa nhiều workspace state.

Nếu cùng một pipeline role có thể đọc/ghi state của mọi workspace và assume role vào mọi account, tên workspace không ngăn được truy cập chéo môi trường. Workspace cũng không tự tách policy, approval hoặc quyền truy cập như các hệ thống quản lý môi trường chuyên biệt.

CLI workspace phù hợp khi các bản triển khai có cùng cấu trúc và khác nhau chủ yếu ở dữ liệu đầu vào hoặc state. Với production cần quyền truy cập riêng, provider credential riêng, lifecycle độc lập hoặc thay đổi cấu trúc lớn, nên cân nhắc root module/backend riêng và identity tách biệt.

Không đồng nhất CLI workspace với workspace của HCP Terraform/Terraform Enterprise. Nền tảng đó có khái niệm workspace gắn với cấu hình, biến, run history và quyền truy cập riêng; quy trình vận hành phụ thuộc cách backend/remote execution được cấu hình. Khi dùng nền tảng này, tuân theo cách ánh xạ workspace của backend thay vì giả định mọi hành vi giống local CLI workspace.

## Lỗi thường gặp và cách xử lý

| Hiện tượng | Nguyên nhân thường gặp | Cách xử lý |
|---|---|---|
| `workspace new` báo tên đã tồn tại | Workspace đã có trong backend hiện tại | Dùng `terraform workspace list`, sau đó `select` nếu đúng workspace |
| Không thấy workspace dự kiến | Sai backend, root module hoặc thiếu quyền truy cập | Xác minh `terraform init`, backend config và identity |
| Plan nhắm tới state không mong muốn | Workspace hiện tại khác môi trường dự định | Chạy `workspace show`, chọn lại và xác minh provider identity trước plan |
| `workspace delete` từ chối xóa | Workspace còn resource trong state | Review state; destroy có kiểm soát hoặc bàn giao ownership trước khi xóa |
| `workspace delete` báo workspace đang được chọn | Đang cố xóa workspace hiện tại | Chuyển sang workspace khác rồi xóa |
| `workspace delete default` thất bại | `default` là workspace đặc biệt, không thể xóa | Giữ workspace default; dọn resource/state theo quy trình riêng nếu cần |
| Dùng `-force` rồi tài nguyên vẫn tồn tại | `-force` xóa workspace/state tracking, không destroy resource | Kiểm kê resource mồ côi và import/bàn giao hoặc xử lý theo quy trình được duyệt |
| Pipeline tạo workspace rỗng ngoài ý muốn | Tên workspace đầu vào sai hoặc dùng `-or-create` không kiểm tra | Validate tên với allowlist trước khi select/create |
| Workspace khác nhau nhưng dùng cùng credential | Workspace không tự tách provider identity | Dùng role/identity và backend permission riêng theo môi trường |

## Checklist trước khi thao tác workspace

- [ ] Đang ở đúng root module và đã `terraform init`.
- [ ] Backend type, key/prefix và account lưu state đã được xác nhận.
- [ ] `terraform workspace list` hiển thị workspace mong muốn.
- [ ] `terraform workspace show` trả về đúng workspace trước plan/apply.
- [ ] Provider identity, region và file biến khớp môi trường.
- [ ] Workspace mới được tạo có mục đích và owner rõ ràng.
- [ ] Trước khi delete, workspace không còn resource cần quản lý.
- [ ] Nếu dùng `-force`, đã có kế hoạch bàn giao/import và approval.
- [ ] State backup/version được bảo vệ khi có thao tác xóa hoặc chuyển ownership.
- [ ] Pipeline không chạy đồng thời ngoài ý muốn trên cùng state.

## Bài tự kiểm tra

1. `terraform workspace new dev` tạo workspace mới và để workspace nào được chọn?
2. Dấu `*` trong kết quả `terraform workspace list` có ý nghĩa gì?
3. `terraform workspace select` thay đổi những gì và có thay đổi source HCL không?
4. Vì sao không thể xóa workspace hiện tại hoặc workspace `default`?
5. Khi nào `terraform workspace delete` từ chối xóa workspace?
6. `terraform workspace delete -force` có xóa tài nguyên cloud thật không? Rủi ro là gì?
7. Vì sao CLI workspace không phải ranh giới bảo mật giữa development và production?
8. Những gì cần xác minh trước khi dùng `-or-create` trong CI/CD?

Bạn hoàn thành bài khi có thể tạo, chọn, liệt kê và xóa workspace đúng điều kiện; giải thích được state nào đang được dùng; và phân biệt rõ thao tác xóa workspace với thao tác destroy hoặc bàn giao resource.

Trong module Terraform, hãy kiểm tra workspace cùng backend và provider identity trước mọi plan/apply. Chỉ xóa workspace sau khi state đã được xử lý và ownership tài nguyên được xác định; không dùng `-force` để thay thế quy trình destroy hoặc bàn giao có kiểm soát.
