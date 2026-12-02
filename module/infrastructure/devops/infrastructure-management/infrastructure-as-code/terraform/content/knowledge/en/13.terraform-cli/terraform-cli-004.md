# Lưu kế hoạch bằng -out và áp dụng đúng tệp plan đã duyệt

Trong Terraform, `terraform plan` cho biết những thay đổi dự kiến khi đưa cấu hình hiện tại về trạng thái mong muốn. Với môi trường có kiểm soát thay đổi, người triển khai cần lưu kế hoạch đó thành một artifact, để người review có thể kiểm tra và pipeline chỉ áp dụng đúng kế hoạch đã được phê duyệt.

Tùy chọn `-out` của lệnh `terraform plan` tạo một saved plan file. Sau khi review, truyền chính tệp đó cho `terraform apply`. Terraform sẽ thực hiện các hành động đã lưu trong plan thay vì tính toán một kế hoạch mới. Quy trình này tạo ra một ranh giới rõ ràng giữa bước lập kế hoạch, bước phê duyệt và bước áp dụng hạ tầng.

Trong module **DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM**, đây là một phần quan trọng của quy trình `plan/apply`, quản lý state, backend, khóa và CI/CD. Saved plan cần được xem như artifact triển khai có kiểm soát, bởi nó gắn với state và có thể chứa dữ liệu nhạy cảm.

## 1. Vì sao cần lưu plan bằng -out?

Thông thường, khi chạy `terraform plan` mà không có `-out`, Terraform hiển thị bản xem trước thay đổi trên terminal. Kế hoạch này hữu ích để kiểm tra trực tiếp, nhưng nếu sau đó chạy `terraform apply` không kèm plan file, Terraform sẽ lập kế hoạch lại từ cấu hình và state tại thời điểm apply.

Điều đó có nghĩa là bản kế hoạch được review trước đó không nhất thiết là bản được áp dụng. State, cấu hình, biến đầu vào hoặc dữ liệu provider có thể đã thay đổi giữa hai lần chạy.

Dùng `-out` giúp lưu lại kế hoạch cụ thể:

```shell
terraform plan -out=tfplan
```

Trong đó:

- `terraform plan` đánh giá thay đổi dựa trên cấu hình, input variables, state, provider và dữ liệu đọc được.
- `-out=tfplan` lưu kế hoạch đã tạo vào file tên `tfplan`.
- File `tfplan` là định dạng nhị phân dành cho Terraform, không phải tệp HCL hoặc văn bản để chỉnh sửa thủ công.

Sau khi lưu, có thể xem lại nội dung bằng:

```shell
terraform show tfplan
```

Lệnh này hiển thị các hành động dự kiến trong saved plan. Người review có thể kiểm tra resource nào được tạo, cập nhật, thay thế hoặc xóa trước khi cho phép apply.

### 1.1. Plan thông thường và saved plan

| Cách chạy | Kết quả | Cách sử dụng tiếp |
|---|---|---|
| `terraform plan` | Hiển thị kế hoạch trên terminal | Dùng để xem xét tại chỗ; `terraform apply` sau đó sẽ lập kế hoạch mới |
| `terraform plan -out=tfplan` | Hiển thị kế hoạch và lưu một saved plan file | Review file bằng `terraform show`, sau đó áp dụng chính file đó |
| `terraform apply` | Tự lập kế hoạch rồi hỏi xác nhận trong chế độ tương tác | Phù hợp với quy trình thủ công khi không có saved plan |
| `terraform apply tfplan` | Áp dụng kế hoạch đã lưu trong `tfplan` | Không tính toán lại một kế hoạch mới và không hỏi xác nhận tương tác cho plan file |

Khi đưa một saved plan file vào `terraform apply`, chính file đó là đầu vào xác định các hành động Terraform sẽ thực hiện. Vì vậy, phải review đúng artifact sẽ được truyền tới bước apply.

## 2. Tạo saved plan với các input đã xác định

Plan cần được tạo trong đúng root module, workspace, backend và bộ biến đầu vào của môi trường đích. Ví dụ, khi triển khai môi trường production bằng một tệp biến:

```powershell
terraform plan -var-file="production.tfvars" -input=false -lock-timeout=5m -out="tfplan"
```

Đây là lệnh PowerShell một dòng. Trên bash hoặc zsh, có thể viết:

```shell
terraform plan \
  -var-file="production.tfvars" \
  -input=false \
  -lock-timeout=5m \
  -out="tfplan"
```

Ý nghĩa các tùy chọn:

- `-var-file` cung cấp input variables theo môi trường. Tệp này phải là đúng bộ giá trị dự kiến được review.
- `-input=false` không cho Terraform dừng lại để yêu cầu nhập dữ liệu tương tác; biến bắt buộc còn thiếu sẽ khiến lệnh thất bại.
- `-lock-timeout=5m` yêu cầu chờ tối đa năm phút để lấy state lock nếu backend hỗ trợ khóa.
- `-out=tfplan` lưu kế hoạch đã tạo để có thể review và áp dụng sau.

Các giá trị biến phải được xác định nhất quán giữa các môi trường. Không tạo plan bằng tệp biến development rồi áp dụng artifact đó cho production. Nếu có thay đổi trong bộ biến đầu vào, cần tạo lại plan và review lại.

### 2.1. Chọn đúng workspace và backend

Saved plan được tạo trong ngữ cảnh làm việc cụ thể. Trước khi lập kế hoạch, cần xác nhận đúng thư mục root module, backend và workspace:

```shell
terraform init
terraform workspace show
terraform state list
```

`terraform init` khởi tạo thư mục làm việc và backend. `terraform workspace show` cho biết workspace hiện tại. `terraform state list` hiển thị các địa chỉ resource được quản lý trong state.

Các lệnh trên giúp kiểm tra ngữ cảnh trước khi tạo plan. Trong một số backend không dùng workspace, hoặc khi tổ chức tách môi trường bằng backend riêng, cần kiểm tra cấu hình backend và cách pipeline chọn state tương ứng.

Không chuyển saved plan sang một workspace hoặc backend khác với ngữ cảnh đã tạo nó. Một plan cho production phải được tạo và áp dụng với đúng state production. Việc chọn nhầm workspace có thể dẫn đến kế hoạch thay đổi sai tập tài nguyên.

### 2.2. Khóa state khi lập kế hoạch

Với backend hỗ trợ state locking, Terraform khóa state trong các thao tác cần bảo vệ state khỏi cập nhật đồng thời. Khóa được giải phóng sau khi lệnh plan hoàn tất; saved plan không giữ khóa trong suốt thời gian chờ review.

Khi người khác hoặc pipeline khác cập nhật state sau khi plan được lưu, saved plan cũ có thể trở nên stale. Khi apply, Terraform kiểm tra tính hợp lệ của plan với state hiện tại và có thể từ chối áp dụng nếu state đã thay đổi.

Không nên tắt khóa bằng `-lock=false` chỉ để tránh phải chờ. Khóa giúp ngăn nhiều tiến trình đồng thời ghi state và giảm nguy cơ xung đột. Hãy điều tra tiến trình đang giữ khóa và sử dụng `-lock-timeout` phù hợp.

## 3. Review nội dung saved plan trước khi phê duyệt

Sau khi tạo plan, cần xem đúng artifact đã lưu:

```shell
terraform show -no-color tfplan
```

Khi review, tập trung vào:

- Những resource sẽ được tạo mới.
- Những resource sẽ được cập nhật tại chỗ.
- Những resource sẽ bị thay thế, tức là cần destroy và create.
- Những resource sẽ bị xóa.
- Giá trị input và output có đúng môi trường không.
- Thay đổi mạng, IAM, firewall, storage và quyền truy cập có nằm trong phạm vi được yêu cầu không.
- Các tài nguyên phụ thuộc có bị ảnh hưởng dây chuyền không.

Các ký hiệu trong bản plan dạng văn bản thường giúp nhận biết hành động:

| Ký hiệu | Ý nghĩa thường gặp |
|---|---|
| `+` | Tạo resource |
| `~` | Cập nhật resource tại chỗ |
| `-` | Xóa resource |
| `-/+` hoặc `+/-` | Thay thế resource bằng thao tác destroy/create theo thứ tự hiển thị |

Không chỉ đếm số lượng resource thay đổi. Một thay đổi duy nhất ở database, route table hoặc security group có thể ảnh hưởng lớn hơn nhiều thay đổi nhỏ ở tag. Hãy đọc phần chi tiết của từng resource và xem thuộc tính nào gây ra replacement.

### 3.1. Đọc plan dạng JSON khi cần tự động hóa

Terraform có thể xuất saved plan sang JSON:

```shell
terraform show -json tfplan
```

JSON phù hợp cho công cụ kiểm tra policy, báo cáo thay đổi hoặc bước kiểm soát tự động trong CI/CD. Ví dụ, pipeline có thể kiểm tra xem plan có hành động `delete` hay `replace` trên một nhóm resource quan trọng hay không.

Khi xử lý JSON plan, cần sử dụng schema và phiên bản định dạng mà Terraform công bố. Không nên dựa vào chuỗi văn bản hiển thị trên terminal để viết bộ kiểm tra policy phức tạp.

Đặc biệt, JSON plan có thể chứa các giá trị nhạy cảm ở dạng rõ. Không ghi toàn bộ JSON plan vào log pipeline công khai, không đính kèm vào issue không được bảo vệ và không gửi nó tới dịch vụ không được phép tiếp nhận dữ liệu hạ tầng.

### 3.2. Saved plan không phải một bản tóm tắt vô hại

Saved plan có thể chứa:

- Một phần cấu hình và thông tin về provider.
- Dữ liệu state cần thiết để đánh giá thay đổi.
- Giá trị input variables.
- Giá trị thuộc tính của resource và data source.
- Thông tin nhạy cảm được dùng trong quá trình lập kế hoạch.

Đánh dấu variable hoặc output là `sensitive` không có nghĩa là saved plan được mã hóa hoặc loại bỏ giá trị đó. Vì vậy, cần bảo vệ `tfplan` như một artifact có thể chứa secret.

Không commit plan file vào Git. Có thể thêm các mẫu sau vào `.gitignore` theo quy ước dự án:

```gitignore
# Terraform saved plan files
*.tfplan
*.plan
tfplan
```

Trong CI/CD, lưu plan trong artifact store có phân quyền, thời hạn lưu phù hợp và kiểm soát tải xuống. Không đặt plan trong thư mục public hoặc chia sẻ rộng hơn phạm vi người được phép review và apply.

## 4. Áp dụng đúng saved plan đã duyệt

Sau khi plan được review và phê duyệt, truyền đúng file đó cho `terraform apply`:

```shell
terraform apply tfplan
```

Hoặc trong pipeline không tương tác:

```shell
terraform apply -input=false -lock-timeout=5m tfplan
```

Khi nhận saved plan file, Terraform thực hiện kế hoạch đã lưu và không yêu cầu xác nhận tương tác thêm. Không cần thêm `-auto-approve` trong trường hợp này. Điều đó khiến bước kiểm soát trước apply trở nên quan trọng: quy trình phê duyệt phải xảy ra trước khi pipeline gọi lệnh apply.

Lệnh apply có saved plan không tạo ra một plan mới để thay thế kế hoạch đã duyệt. Nếu muốn thay đổi cấu hình hoặc input, hãy quay lại bước plan, tạo artifact mới và review lại. Không sửa file plan nhị phân bằng tay.

### 4.1. Plan cũ có thể bị từ chối

Saved plan gắn với state mà nó được tạo ra. Nếu state đã thay đổi sau khi plan được lưu, Terraform có thể báo saved plan stale và từ chối apply.

Ví dụ:

1. Pipeline A tạo `tfplan` dựa trên state serial hiện tại.
2. Một người khác apply thay đổi từ pipeline B và cập nhật state.
3. Pipeline A cố apply plan cũ.
4. Terraform phát hiện plan không còn hợp lệ với state mới và yêu cầu tạo plan khác.

Khi gặp tình huống này:

- Không cố ép apply plan cũ.
- Kiểm tra ai hoặc pipeline nào đã thay đổi state.
- Chạy lại `terraform plan` với cấu hình và input hiện tại.
- Review lại kế hoạch mới và xin phê duyệt theo quy trình.

Không nhầm lỗi stale plan với lỗi cấu hình. Đây là cơ chế bảo vệ để tránh áp dụng một kế hoạch được tạo trên nền state đã thay đổi.

### 4.2. Thay đổi cấu hình sau khi plan đã được duyệt

Saved plan đại diện cho kế hoạch được tạo tại thời điểm chạy `terraform plan`. Nếu mã nguồn hoặc input thay đổi sau khi review, artifact cũ vẫn mô tả ý định triển khai trước đó.

Vì vậy, nếu có commit mới, thay đổi biến môi trường, cập nhật module hoặc thay đổi provider selection sau khi plan được tạo, không nên tự động áp dụng artifact cũ chỉ vì nó còn tồn tại. Hãy xác định thay đổi có nằm trong phạm vi đã review không; nếu có bất kỳ khác biệt nào ảnh hưởng đến ý định triển khai, tạo plan mới và review lại.

Quy trình release nên gắn plan artifact với commit, workspace, môi trường và lần chạy pipeline cụ thể. Điều này giúp người review biết chính xác họ đang phê duyệt thay đổi nào.

## 5. Quy trình plan, review, approval và apply trong CI/CD

Một pipeline triển khai có kiểm soát thường tách thành các giai đoạn:

```mermaid
flowchart TD
    A["Checkout commit đã chọn"] --> B["Chọn backend, workspace và biến môi trường"]
    B --> C["terraform init"]
    C --> D["terraform plan -out=tfplan"]
    D --> E["Lưu artifact tfplan có kiểm soát"]
    E --> F["Review nội dung plan"]
    F --> G{"Được phê duyệt?"}
    G -- "Không" --> H["Dừng pipeline và điều chỉnh cấu hình"]
    G -- "Có" --> I["Tải đúng artifact đã duyệt"]
    I --> J["Kiểm tra đúng commit và môi trường"]
    J --> K["terraform apply tfplan"]
    K --> L["Kiểm tra kết quả và lưu nhật ký"]
```

Mỗi giai đoạn cần có đầu vào và đầu ra rõ ràng:

| Giai đoạn | Việc thực hiện | Kiểm soát cần có |
|---|---|---|
| Checkout | Lấy đúng commit cần triển khai | Ghi nhận commit hash |
| Khởi tạo | Chọn backend, workspace và provider | Xác nhận môi trường đích |
| Plan | Tạo saved plan với biến đã xác định | Không để nhập tương tác trong pipeline |
| Lưu artifact | Lưu `tfplan` | Hạn chế quyền đọc và thời hạn lưu |
| Review | Xem hành động create/update/delete/replace | Kiểm tra tác động và dữ liệu nhạy cảm |
| Approval | Ghi nhận người hoặc nhóm phê duyệt | Phê duyệt đúng artifact |
| Apply | Áp dụng chính plan đã duyệt | Không tạo lại plan khác ở bước apply |
| Hậu kiểm | Kiểm tra output, trạng thái triển khai và log | Ghi nhận kết quả và xử lý sai lệch |

Artifact phải được truyền nguyên vẹn từ bước plan sang bước apply. Không chạy lại `terraform plan` ở bước apply rồi dùng kết quả mới trong khi vẫn giữ trạng thái approval của plan cũ. Nếu artifact bị mất, hỏng, hết hạn hoặc không xác định được nguồn gốc, tạo plan mới và review lại.

### 5.1. Gắn artifact với commit và môi trường

Trong pipeline, có thể lưu metadata cùng artifact, ví dụ:

- Commit hash của mã nguồn đã checkout.
- Tên workspace hoặc tên môi trường.
- Backend hoặc định danh state đã chọn.
- Phiên bản Terraform CLI.
- Phiên bản provider theo `.terraform.lock.hcl`.
- Tệp biến hoặc phiên bản cấu hình đầu vào đã dùng.
- Mã lần chạy pipeline và thông tin người phê duyệt.

Metadata này giúp tránh lấy nhầm plan giữa các nhánh, môi trường hoặc lần chạy. Không đưa secret hoặc nội dung đầy đủ của biến nhạy cảm vào metadata.

## 6. Một quy trình thực hành từ terminal

Giả sử nhóm có root module cho môi trường staging và tệp `staging.tfvars`. Một quy trình minh họa:

**Bước 1 — Khởi tạo và xác nhận môi trường**

```shell
terraform init
terraform workspace show
```

**Bước 2 — Tạo saved plan**

```shell
terraform plan -var-file="staging.tfvars" -input=false -lock-timeout=5m -out="staging.tfplan"
```

**Bước 3 — Review saved plan**

```shell
terraform show -no-color staging.tfplan
```

**Bước 4 — Chuyển artifact qua bước review**

Lưu đúng file `staging.tfplan` trong artifact store có kiểm soát. Người review kiểm tra nội dung plan và phê duyệt artifact gắn với commit, workspace và môi trường staging.

**Bước 5 — Áp dụng chính plan đã duyệt**

```shell
terraform apply -input=false -lock-timeout=5m staging.tfplan
```

Sau khi apply, kiểm tra kết quả bằng các output cần thiết và trạng thái pipeline. Không tái sử dụng plan file cũ cho một lần triển khai khác; mỗi lần thay đổi cấu hình hoặc state cần một plan mới.

## 7. Một số tùy chọn và lưu ý khi chạy trong automation

### 7.1. Dùng detailed exit code để nhận biết có thay đổi

`terraform plan` hỗ trợ tùy chọn `-detailed-exitcode`:

```shell
terraform plan -detailed-exitcode -out=tfplan
```

Kết quả exit code:

| Exit code | Ý nghĩa |
|---|---|
| `0` | Lệnh chạy thành công và không có thay đổi cần thực hiện |
| `1` | Có lỗi khi lập kế hoạch |
| `2` | Lệnh chạy thành công và có thay đổi được đề xuất |

Trong CI/CD, pipeline có thể dùng exit code để quyết định có cần bước review hay không. Cần cấu hình pipeline hiểu `2` là trạng thái có thay đổi cần review, không xem nó như lỗi thông thường. Nếu không có thay đổi, nhóm có thể kết thúc pipeline hoặc lưu kết quả không có thay đổi theo quy ước.

### 7.2. Không dùng các tùy chọn thay đổi phạm vi một cách tùy tiện

Các tùy chọn như `-target`, `-replace` hoặc `-refresh-only` làm thay đổi phạm vi hoặc mục đích của plan. Chỉ dùng khi có lý do vận hành cụ thể và người review hiểu rõ giới hạn của kế hoạch đó.

Một saved plan chỉ chứa các hành động được tạo theo các tùy chọn đã dùng. Nếu dùng `-target` để chỉ lập kế hoạch cho một phần đồ thị, không nên coi kết quả là kế hoạch đầy đủ cho toàn bộ module. Với quy trình triển khai thông thường, ưu tiên plan đầy đủ và chỉ dùng targeting theo quy trình xử lý ngoại lệ đã được nhóm thống nhất.

### 7.3. Không dùng plan artifact thay cho state backup

Saved plan không phải bản sao lưu state và không phải phương án khôi phục tài nguyên. State backup, backend versioning và quy trình recovery giải quyết mục tiêu khác. Nếu cần khôi phục state, phải dùng quy trình backup/restore của backend và kiểm tra tính nhất quán trước khi tiếp tục triển khai.

## 8. Lỗi thường gặp khi lưu và áp dụng plan

| Hiện tượng | Nguyên nhân thường gặp | Cách xử lý |
|---|---|---|
| Apply báo saved plan stale | State đã thay đổi kể từ lúc tạo plan | Tạo plan mới từ state hiện tại và review lại |
| Apply không tìm thấy plan file | Artifact chưa được tải hoặc đường dẫn sai | Kiểm tra bước truyền artifact và working directory |
| Apply chạy trên nhầm môi trường | Workspace hoặc backend không đúng | Xác nhận môi trường, backend và state trước khi tạo plan |
| Plan review không khớp lần apply | Pipeline đã tạo plan mới thay vì dùng artifact đã duyệt | Truyền nguyên vẹn artifact được phê duyệt sang apply |
| Pipeline dừng vì exit code 2 | `-detailed-exitcode` báo có thay đổi | Xử lý exit code 2 như trạng thái cần review |
| Không đọc được plan file | File bị hỏng, không đầy đủ hoặc dùng sai Terraform context | Tạo lại plan trong đúng working directory và lưu artifact nguyên vẹn |
| Plan chứa secret bị lộ | Artifact hoặc JSON plan được lưu/log không an toàn | Hạn chế quyền truy cập, xóa artifact theo quy trình và xử lý credential nếu đã lộ |
| Hai pipeline cùng triển khai một state | Nhiều tiến trình cạnh tranh hoặc chờ state lock | Giữ state locking, tuần tự hóa apply và đặt lock timeout phù hợp |

Khi plan stale, không tìm cách bỏ qua kiểm tra state. Tạo plan mới là cách khôi phục quy trình an toàn vì kế hoạch mới phản ánh state hiện tại.

## 9. Nguyên tắc bảo vệ saved plan

- Lưu plan artifact trong kho lưu trữ riêng tư có phân quyền.
- Không commit `tfplan`, `*.tfplan` hoặc `*.plan` vào Git.
- Không ghi nội dung JSON plan hoặc output có dữ liệu nhạy cảm vào log công khai.
- Giới hạn quyền tải xuống, thời gian tồn tại và phạm vi chia sẻ artifact.
- Gắn plan với commit, workspace, backend, biến môi trường và phiên bản Terraform.
- Áp dụng đúng artifact đã review; nếu artifact thay đổi hoặc không xác minh được nguồn gốc, tạo plan mới.
- Không dùng plan cũ sau khi state đã thay đổi.
- Bảo vệ backend và state độc lập với việc bảo vệ saved plan.

## Checklist

- [ ] Đã xác nhận đúng root module, backend và workspace trước khi tạo plan.
- [ ] Các input variables và tệp biến đúng môi trường đã được chọn.
- [ ] Đã dùng `terraform plan -out=<file>` để lưu saved plan.
- [ ] Đã review nội dung bằng `terraform show`.
- [ ] Đã kiểm tra các hành động create, update, replace và delete.
- [ ] Đã đánh giá các giá trị nhạy cảm trong plan và cách lưu artifact.
- [ ] Artifact gắn với commit, môi trường và lần chạy pipeline cụ thể.
- [ ] Approval được ghi nhận cho đúng artifact sẽ áp dụng.
- [ ] Bước apply dùng chính tệp plan đã duyệt.
- [ ] Không chạy lại plan khác ở bước apply mà vẫn giữ approval cũ.
- [ ] Nếu plan stale hoặc artifact không còn xác minh được, đã tạo plan mới và review lại.
- [ ] State locking và quyền truy cập backend được giữ đúng chính sách.

## Tài liệu tham khảo

- [Terraform CLI: plan](https://developer.hashicorp.com/terraform/cli/commands/plan)
- [Terraform CLI: apply](https://developer.hashicorp.com/terraform/cli/commands/apply)
- [Terraform CLI: show](https://developer.hashicorp.com/terraform/cli/commands/show)
- [Terraform Language: Sensitive Data in State](https://developer.hashicorp.com/terraform/language/state/sensitive-data)
- [Terraform CLI: Workspaces](https://developer.hashicorp.com/terraform/cli/workspaces)
