# Thu thập thông tin phiên bản, plan và log để tái hiện lỗi

Khi Terraform gặp lỗi, thông báo cuối cùng thường chỉ cho biết thao tác nào thất bại. Để tìm nguyên nhân và tái hiện lỗi một cách đáng tin cậy, cần thu thập đủ ngữ cảnh của lần chạy: phiên bản Terraform và provider, cấu hình đầu vào, workspace và backend, trạng thái hạ tầng tại thời điểm chạy, plan đã tạo và log liên quan. Nếu thiếu một trong các yếu tố này, cùng một cấu hình có thể cho kết quả khác khi chạy trên máy khác hoặc vào thời điểm khác.

Trong module Terraform, người học thực hành quản lý hạ tầng bằng HCL, provider, resource, module, state, plan/apply và CI/CD. Chương **Quan sát và chẩn đoán** tập trung vào cách tạo bằng chứng kỹ thuật có thể kiểm tra lại, bảo vệ dữ liệu nhạy cảm và giúp thành viên khác tái hiện lỗi mà không vô tình thay đổi hạ tầng.

## 1. Mục tiêu của một lần thu thập chẩn đoán

Một gói chẩn đoán tốt phải trả lời được năm câu hỏi:

1. **Lệnh nào đã chạy?** Ghi lại chính xác thư mục làm việc, câu lệnh, tham số, các tệp biến và bước pipeline.
2. **Terraform và provider phiên bản nào?** Ghi nhận phiên bản CLI, nguồn và phiên bản provider được chọn, phiên bản module bên ngoài nếu có.
3. **Lệnh chạy trong môi trường nào?** Xác định hệ điều hành, kiến trúc runner, workspace, backend, danh tính truy cập và các biến môi trường liên quan.
4. **Terraform đã dự định làm gì?** Lưu plan và phần hiển thị có thể đọc được để xác định resource nào được tạo, cập nhật, thay thế hoặc xóa.
5. **Lỗi xuất hiện ở đâu?** Ghi nhận log, thời điểm, bước thực thi, thông báo lỗi nguyên văn và các sự kiện xảy ra ngay trước đó.

Nên phân biệt ba loại thông tin. **Cấu hình** cho biết nhóm muốn Terraform quản lý điều gì. **State và dữ liệu đọc từ API** cho biết Terraform nhìn thấy trạng thái nào. **Plan** cho biết Terraform dự định thay đổi ra sao khi so sánh cấu hình với trạng thái đã đọc. Log giúp giải thích quá trình dẫn tới kết quả đó.

Không có một tệp log đơn lẻ nào thay thế được các dữ liệu này. Ví dụ, log có thể cho biết API trả về lỗi quyền truy cập, nhưng nếu không biết provider đang dùng danh tính nào và kết nối tới endpoint nào thì người khác khó tái hiện. Ngược lại, chỉ có plan cũng chưa chắc giải thích được vì sao provider không thể khởi tạo hoặc truy vấn API.

## 2. Ghi nhận phiên bản Terraform và provider

Khác biệt phiên bản có thể làm thay đổi cách Terraform phân tích HCL, cách provider diễn giải schema, giá trị mặc định, quy trình refresh hoặc cách xử lý state. Vì vậy, bước đầu tiên là ghi nhận phiên bản thực sự được dùng trong lần chạy lỗi.

Chạy các lệnh sau tại đúng thư mục root module:

```shell
terraform version
terraform providers
terraform workspace show
```

- `terraform version` hiển thị phiên bản Terraform CLI và các provider đã được cài trong working directory.
- `terraform providers` trình bày các provider mà cấu hình và module yêu cầu, giúp đối chiếu nguồn provider với dependency tree.
- `terraform workspace show` xác nhận workspace hiện tại. Cùng một cấu hình có thể quản lý các tập tài nguyên khác nhau theo workspace.

Tệp `.terraform.lock.hcl` ghi nhận lựa chọn phiên bản provider và checksum của gói provider. Hãy lưu cùng thay đổi mã nguồn và kiểm tra diff của tệp này khi có nâng cấp. Nếu lock file thay đổi ngoài dự kiến, cần xác định lệnh hoặc quy trình nào đã cập nhật nó.

Ví dụ khai báo ràng buộc phiên bản:

```hcl
terraform {
  required_version = ">= 1.5.0, < 2.0.0"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }
}
```

Ràng buộc `required_version` mô tả các phiên bản Terraform CLI được chấp nhận. Ràng buộc `version` trong từng provider mô tả các phiên bản provider phù hợp. Hai ràng buộc có ý nghĩa khác nhau và không thay thế lock file. Trong môi trường cần tái lập, cần giữ lock file trong version control và chỉ cập nhật nó qua thay đổi có chủ đích.

Khi cần tái hiện lỗi, không tự ý chạy `terraform init -upgrade`. Tùy chọn này có thể chọn phiên bản provider mới hơn trong giới hạn constraint và làm thay đổi điều kiện ban đầu. Nếu cần xác nhận lock file có thể được sử dụng nguyên trạng, có thể chạy:

```shell
terraform init -lockfile=readonly
```

Lệnh này yêu cầu Terraform không cập nhật lock file. Việc khởi tạo vẫn cần truy cập backend và tải provider nếu chúng chưa có sẵn. Hãy dùng đúng cấu hình backend và quyền truy cập đã được phê duyệt cho môi trường tái hiện.

Ngoài Terraform và provider, cần ghi nhận phiên bản module bên ngoài. Module lấy từ registry hoặc Git có thể thay đổi theo version hoặc revision. Nếu khai báo module dùng nhánh Git thay vì commit cụ thể, cùng một cấu hình có thể tải mã nguồn khác ở hai thời điểm. Với module quan trọng, nên cố định version hoặc revision và ghi lại nguồn đã chọn.

## 3. Ghi lại môi trường và đầu vào của lần chạy

Một plan phụ thuộc vào nhiều yếu tố ngoài tệp `.tf`. Trước khi tái hiện lỗi, hãy lập hồ sơ môi trường với các mục sau:

| Nhóm thông tin | Nội dung cần ghi | Vì sao quan trọng |
| --- | --- | --- |
| Mã nguồn | Commit ID, nhánh, thay đổi chưa commit, thư mục root module | Xác định đúng cấu hình và template được đọc |
| Công cụ | Terraform CLI, hệ điều hành, kiến trúc, shell, phiên bản công cụ phụ trợ | Phát hiện khác biệt giữa máy cá nhân và CI runner |
| Provider và module | Source, version, lock file, module version/revision | Xác định schema và hành vi plugin |
| Backend và state | Loại backend, workspace, key hoặc tên state đã che thông tin nhạy cảm, thời điểm snapshot | Xác định tập tài nguyên mà Terraform đang quản lý |
| Đầu vào | Các tệp `.tfvars`, biến môi trường được sử dụng, giá trị mặc định có liên quan | Tái tạo cùng giá trị cấu hình |
| Kết nối | Region, account/project, endpoint, cluster context và danh tính đã được làm mờ | Xác định đúng API và phạm vi quyền |
| Câu lệnh | Lệnh đầy đủ, tham số, thư mục chạy và mã thoát | Tái hiện cùng thao tác |

Có thể ghi lại một số thông tin không nhạy cảm bằng lệnh:

```shell
git rev-parse HEAD
git status --short
terraform version
terraform providers
terraform workspace show
```

Nếu dự án không dùng Git, ghi nhận revision hoặc bản phát hành của gói cấu hình theo quy trình của nhóm. Với CI/CD, lưu tên pipeline, job, runner image và mã lần chạy. Không đưa token, mật khẩu, private key hoặc toàn bộ giá trị biến nhạy cảm vào báo cáo.

Đặc biệt, phải ghi lại các tệp biến đã truyền vào lệnh và thứ tự sử dụng chúng. Terraform có thể nhận giá trị từ biến mặc định, tệp `.tfvars`, tùy chọn `-var-file`, biến môi trường `TF_VAR_*` hoặc tham số `-var`. Nếu cùng một biến được đặt ở nhiều nguồn, thứ tự ưu tiên có thể ảnh hưởng đến kết quả. Chỉ liệt kê tên tệp và tên biến khi không được phép chia sẻ giá trị.

Ví dụ, hai lệnh sau không nhất thiết tạo cùng một plan:

```shell
terraform plan -var-file="staging.tfvars"
terraform plan -var-file="production.tfvars"
```

Không nên thay thế tệp biến production bằng một tệp khác rồi kết luận đã tái hiện lỗi ban đầu. Nếu cần chia sẻ đầu vào, hãy tạo bản đã khử nhạy cảm và xác minh rằng các giá trị còn lại vẫn giữ điều kiện gây lỗi.

## 4. Thu thập và đọc plan

Plan là bằng chứng quan trọng để hiểu Terraform dự định thay đổi những resource nào. Khi chạy `terraform plan`, Terraform đọc cấu hình, state và thường refresh thông tin từ provider trước khi tính toán thay đổi. Vì vậy, plan phản ánh trạng thái mà Terraform quan sát tại thời điểm chạy, với các đầu vào và quyền truy cập cụ thể.

Để lưu plan vào một tệp có thể đọc lại:

```shell
terraform plan -input=false -no-color -out="artifacts/diagnostic.tfplan"
terraform show -no-color "artifacts/diagnostic.tfplan"
```

Thư mục `artifacts` cần tồn tại trước khi chạy. Tùy chọn `-input=false` ngăn Terraform chờ nhập dữ liệu tương tác, phù hợp với pipeline và lần tái hiện có đầu vào đã khai báo đầy đủ. Tùy chọn `-no-color` giúp đầu ra dễ lưu và so sánh trong log. Tùy chọn `-out` lưu plan đã tạo để có thể dùng `terraform show` đọc lại.

Đầu ra plan thường dùng các dấu hiệu sau:

| Dấu hiệu | Ý nghĩa |
| --- | --- |
| `+` | Resource được tạo |
| `~` | Resource được cập nhật tại chỗ |
| `-` | Resource bị xóa |
| `-/+` | Resource bị thay thế, thường gồm xóa và tạo |
| `<=` | Data source được đọc |

Hãy chú ý các thay đổi thay thế. Một thuộc tính thay đổi có thể buộc provider xóa và tạo lại resource thay vì cập nhật tại chỗ. Nếu resource lưu dữ liệu, giữ địa chỉ IP hoặc phục vụ traffic production, thao tác thay thế có thể tạo gián đoạn hoặc mất dữ liệu nếu không có chiến lược bảo vệ.

Có thể dùng `-detailed-exitcode` trong CI để phân biệt trạng thái plan:

```shell
terraform plan -detailed-exitcode -input=false -no-color
```

- Mã thoát `0`: plan thành công và không có thay đổi cần thực hiện.
- Mã thoát `1`: có lỗi khi tạo plan.
- Mã thoát `2`: plan thành công và có thay đổi.

Pipeline phải xử lý mã thoát `2` như kết quả plan có thay đổi, không được xem nó là lỗi thực thi thông thường. Khi dùng lệnh này trong script, cần giữ lại mã thoát gốc và ghi rõ cách pipeline diễn giải kết quả.

Nếu cần dữ liệu máy đọc được, Terraform có thể xuất JSON từ plan đã lưu:

```shell
terraform show -json "artifacts/diagnostic.tfplan" > "artifacts/diagnostic-plan.json"
```

JSON hữu ích khi cần lọc resource, so sánh thuộc tính hoặc tích hợp với công cụ kiểm tra policy. Tuy nhiên, plan và JSON có thể chứa giá trị nhạy cảm, kể cả khi giao diện plan che một số giá trị bằng `(sensitive value)`. Không gửi các tệp này vào ticket công khai, kho mã hoặc kênh chat không được phép. Chỉ lưu ở nơi có kiểm soát quyền truy cập và thời hạn lưu giữ.

Plan được lưu có thể dùng làm đầu vào cho `terraform apply`. Vì vậy, tệp plan là một artifact có khả năng tác động hạ tầng nếu được áp dụng, không phải tệp log vô hại. Trong công việc chẩn đoán, chỉ đọc plan và không apply nó. Nếu cần thử nghiệm apply, hãy dùng môi trường thử nghiệm và quy trình phê duyệt riêng.

Plan cũng có giới hạn về thời gian. Nếu state hoặc hạ tầng thay đổi sau khi tạo plan, plan có thể không còn hợp lệ để apply. Khi tái hiện, hãy ghi lại thời điểm tạo plan và trạng thái backend tương ứng; không giả định hai lần plan ở hai thời điểm sẽ giống nhau.

## 5. Thu thập log Terraform

Terraform hỗ trợ logging qua biến môi trường `TF_LOG`. Các mức thường dùng gồm `TRACE`, `DEBUG`, `INFO`, `WARN`, `ERROR` và `OFF`. Khi chẩn đoán lỗi khó tái hiện, `TRACE` cung cấp nhiều chi tiết nhất, nhưng tạo lượng dữ liệu lớn và có thể ghi thông tin nhạy cảm.

Trên Linux hoặc macOS, có thể bật log tạm thời trong một lệnh:

```shell
mkdir -p artifacts
TF_LOG=TRACE TF_LOG_PATH="artifacts/terraform-trace.log" terraform plan -input=false -no-color
```

Trên PowerShell:

```powershell
New-Item -ItemType Directory -Force artifacts | Out-Null
$env:TF_LOG = "TRACE"
$env:TF_LOG_PATH = "artifacts/terraform-trace.log"
terraform plan -input=false -no-color
Remove-Item Env:TF_LOG -ErrorAction SilentlyContinue
Remove-Item Env:TF_LOG_PATH -ErrorAction SilentlyContinue
```

`TF_LOG_PATH` chỉ định nơi ghi log. Nếu không đặt biến này, log thường được ghi ra standard error. Dùng đường dẫn riêng cho mỗi lần chạy để tránh ghi đè hoặc trộn nhiều lần tái hiện. Cần kiểm tra quyền truy cập và dung lượng lưu trữ của thư mục log.

Trong các phiên bản Terraform hỗ trợ logging theo thành phần, `TF_LOG_CORE` và `TF_LOG_PROVIDER` có thể dùng để tập trung log vào phần Terraform Core hoặc provider. Ví dụ:

```shell
TF_LOG_CORE=DEBUG TF_LOG_PROVIDER=TRACE TF_LOG_PATH="artifacts/provider-debug.log" terraform plan -input=false -no-color
```

Log Core hữu ích khi cần tìm hiểu quá trình phân tích cấu hình, đồ thị phụ thuộc, state hoặc điều phối thao tác. Log provider hữu ích khi lỗi xảy ra trong quá trình khởi tạo plugin, xác thực, gửi yêu cầu hoặc đọc phản hồi API. Cú pháp và mức độ chi tiết có thể phụ thuộc phiên bản; nếu biến theo thành phần không có tác dụng trong môi trường đang dùng, hãy kiểm tra tài liệu của phiên bản Terraform đó và dùng `TF_LOG` tổng quát trong thời gian ngắn.

Không nên để `TRACE` bật thường trực trên pipeline. Chỉ bật trong lần chạy chẩn đoán có kiểm soát, giới hạn phạm vi và tắt ngay sau khi thu thập đủ bằng chứng. Log có thể chứa URL nội bộ, tên tài khoản, header, payload request/response, giá trị cấu hình hoặc dữ liệu do provider ghi ra. Cần xem xét nội dung và phân loại trước khi chia sẻ.

## 6. Tái hiện lỗi một cách có kiểm soát

Tái hiện lỗi có nghĩa là tạo lại cùng điều kiện đủ để quan sát cùng hiện tượng. Chỉ chạy lại cùng một câu lệnh chưa chắc tái hiện được lỗi nếu phiên bản provider, state, workspace hoặc dữ liệu API đã thay đổi.

Quy trình thực hiện:

1. **Cố định revision.** Dùng cùng commit hoặc bản cấu hình đã tạo ra lỗi. Ghi lại mọi thay đổi chưa commit nếu lần chạy gốc có sử dụng chúng.
2. **Cố định công cụ.** Dùng cùng phiên bản Terraform CLI, provider và module. Giữ nguyên `.terraform.lock.hcl`; không nâng cấp provider trong lần tái hiện.
3. **Cố định working directory.** Chạy từ đúng root module, giữ nguyên cấu trúc tệp, module source và các tệp template mà cấu hình tham chiếu.
4. **Cố định đầu vào.** Dùng đúng các tệp biến, biến môi trường không nhạy cảm và giá trị cấu hình đã được phê duyệt. Ghi rõ các giá trị bí mật được cung cấp qua secret manager mà không sao chép chúng vào báo cáo.
5. **Cố định phạm vi state.** Xác nhận backend, workspace và state key. Nếu tái hiện ngoài môi trường gốc, dùng state snapshot được cấp quyền và bảo vệ như dữ liệu nhạy cảm.
6. **Cố định danh tính và mạng.** Xác nhận account/project, region, endpoint, role, quyền API, DNS, proxy và khả năng truy cập mạng của runner.
7. **Chạy lại plan.** Tạo plan và log mới trong thư mục artifact riêng. Ghi mã thoát, thời điểm, thời lượng và lỗi nguyên văn.
8. **So sánh bằng chứng.** Đối chiếu plan, phiên bản, log và đầu vào giữa lần gốc và lần tái hiện. Ghi lại điểm khác biệt thay vì thay đổi nhiều yếu tố cùng lúc.

Với lỗi production, ưu tiên tái hiện trong môi trường cô lập có dữ liệu và quyền tương đương. Nếu phải đọc state production, thực hiện qua backend và quyền được phê duyệt, tránh tải state về máy cá nhân hoặc tạo bản sao không được kiểm soát. Không chạy apply để thử xem lỗi có biến mất hay không.

Một số tùy chọn có thể giúp khoanh vùng, nhưng làm thay đổi điều kiện plan:

- `-refresh=false` bỏ qua bước refresh thông thường và có thể hữu ích để phân biệt lỗi khi đọc API với lỗi tính toán từ state/configuration. Kết quả không phản ánh đầy đủ drift bên ngoài và không nên dùng thay cho plan bình thường.
- `-target` giới hạn phạm vi resource được xét. Nó có thể bỏ qua phụ thuộc hoặc thay đổi liên quan, vì vậy chỉ dùng để điều tra một giả thuyết cụ thể và ghi rõ trong báo cáo.
- `-replace=ADDRESS` yêu cầu thay thế một resource. Đây là chỉ thị thay đổi plan, không phải tùy chọn thu thập thông tin vô hại. Không thêm nó trong lần tái hiện chỉ để thử nghiệm.

Không tắt khóa state để né lỗi lock. Khóa bảo vệ các lần chạy đồng thời khỏi ghi đè state. Nếu gặp lỗi lock, ghi lại backend, thời gian, thông báo lock và quy trình xử lý khóa của nhóm; chỉ giải phóng khóa theo quy trình được ủy quyền sau khi xác nhận không còn tiến trình đang chạy.

## 7. Phân loại lỗi theo bằng chứng

Phân loại lỗi giúp chọn đúng dữ liệu cần xem. Không nên sửa HCL ngay khi chưa xác định lỗi đến từ cấu hình, provider, backend hay môi trường chạy.

| Nhóm lỗi | Dấu hiệu thường gặp | Bằng chứng cần xem |
| --- | --- | --- |
| Cú pháp hoặc cấu hình | Lỗi parse HCL, thiếu biến, kiểu dữ liệu không phù hợp | Tệp cấu hình, dòng lỗi, biến đầu vào, kết quả `terraform validate` |
| Khởi tạo provider | Không tải được plugin, checksum sai, không khởi động được tiến trình provider | `terraform version`, lock file, `terraform init`, log Core/provider, mạng tới registry |
| Xác thực hoặc phân quyền | API trả về 401/403 hoặc lỗi access denied | Danh tính đã làm mờ, account/project, role, scope và log request liên quan |
| Kết nối API | Timeout, DNS failure, TLS, proxy hoặc endpoint không truy cập được | Runner, endpoint, DNS, chứng thư, proxy, thời gian chờ và log provider |
| Backend hoặc state | Không truy cập backend, state lock, workspace hoặc lineage không như dự kiến | Loại backend, workspace, state key đã che thông tin, thông báo lock và log init |
| Plan khác dự kiến | Resource bị thay thế, thuộc tính thay đổi lặp lại hoặc xuất hiện drift | Plan, state tại thời điểm chạy, refresh, provider version và thay đổi bên ngoài |
| Lỗi trong apply | API từ chối thao tác, quota, dependency hoặc thao tác một phần | Plan đã duyệt, log apply, event/API response và trạng thái thực tế sau lỗi |
| Khác biệt giữa local và CI | Máy cá nhân thành công nhưng runner thất bại | Runner image, OS/architecture, biến môi trường, credentials, mạng và working directory |

Ví dụ, lỗi `AccessDenied` từ cloud API thường cần kiểm tra danh tính và policy. Thay đổi version constraint không giải quyết được lỗi quyền. Tương tự, lỗi plugin không tải được thường cần kiểm tra registry, proxy, checksum và lock file trước khi sửa resource.

Nếu plan báo resource sẽ bị thay thế, hãy xác định thuộc tính nào buộc thay thế theo schema provider. Đối chiếu giá trị trong cấu hình với giá trị trong state và dữ liệu API. Không xóa resource khỏi state hoặc import lại chỉ để làm plan trông sạch hơn; các thao tác state cần giả thuyết rõ ràng, bản sao lưu và quy trình được phê duyệt.

## 8. So sánh hai lần chạy

Khi lần tái hiện cho kết quả khác lần gốc, hãy so sánh theo thứ tự từ môi trường đến dữ liệu:

| Thứ tự | Câu hỏi so sánh | Ví dụ khác biệt |
| --- | --- | --- |
| 1 | Có cùng mã nguồn không? | Commit khác hoặc file chưa commit |
| 2 | Có cùng Terraform/provider/module không? | Lock file được cập nhật hoặc module Git lấy revision mới |
| 3 | Có cùng working directory và lệnh không? | Thiếu `-var-file` hoặc chạy nhầm root module |
| 4 | Có cùng workspace/backend/state không? | Chạy staging thay vì production hoặc state đã thay đổi |
| 5 | Có cùng đầu vào không? | Biến môi trường `TF_VAR_*` khác hoặc secret trỏ tới tài khoản khác |
| 6 | Có cùng môi trường truy cập không? | Runner không có quyền, proxy khác hoặc endpoint bị giới hạn |
| 7 | Hạ tầng có thay đổi ngoài Terraform không? | Người vận hành chỉnh tay hoặc controller cập nhật thuộc tính |

Nếu tất cả điều kiện trên giống nhau nhưng lỗi vẫn không tái hiện, kiểm tra yếu tố thời gian và tính nhất quán của dịch vụ: API có rate limit, eventual consistency, token ngắn hạn, dữ liệu data source thay đổi hoặc sự kiện đồng thời hay không. Ghi lại timestamp và request ID do dịch vụ trả về nếu có; chúng giúp đối chiếu log phía nhà cung cấp.

Không nên thay nhiều yếu tố trong một lần thử. Hãy thay một yếu tố có giả thuyết rõ ràng, chạy lại trong môi trường phù hợp và ghi nhận kết quả. Cách này giúp xác định yếu tố nào có liên quan tới lỗi.

## 9. Bảo vệ state, plan và log

Artifact chẩn đoán có thể nhạy cảm hơn mã nguồn. Terraform state, saved plan, JSON plan và log chi tiết có thể chứa mật khẩu, token, private endpoint, thông tin tài khoản, giá trị biến và dữ liệu tài nguyên. Đánh dấu biến bằng `sensitive = true` chủ yếu ảnh hưởng cách Terraform hiển thị một số giá trị; nó không đảm bảo loại bỏ giá trị khỏi state hoặc mọi loại log.

Áp dụng các nguyên tắc sau:

- Lưu artifact trong vùng lưu trữ được kiểm soát quyền đọc và tải xuống. Chỉ cấp quyền cho người xử lý sự cố.
- Đặt thời hạn lưu giữ ngắn theo chính sách nội bộ; xóa artifact tạm khi hoàn thành chẩn đoán.
- Không commit state, saved plan, plan JSON, log TRACE hoặc tệp chứa credentials vào repository.
- Không đăng artifact thô lên issue công khai, paste service hoặc kênh trò chuyện không được phê duyệt.
- Khi chia sẻ, tạo bản sao đã khử nhạy cảm. Giữ bản gốc trong kho an toàn nếu cần đối chiếu.
- Không chỉnh sửa log gốc để che thông tin rồi coi đó là bằng chứng nguyên bản. Ghi rõ bản nào đã được khử nhạy cảm và lưu hash hoặc metadata của bản gốc theo quy trình nhóm.
- Nếu phát hiện token hoặc bí mật đã bị ghi vào artifact và bị chia sẻ ngoài phạm vi, báo theo quy trình xử lý sự cố và thu hồi/đổi bí mật tương ứng.

Trước khi gửi gói chẩn đoán, hãy rà soát tên tài khoản, ID subscription/project, URL nội bộ, địa chỉ IP, header, payload và các giá trị có thể nhận diện môi trường. Có thể thay bằng placeholder nhất quán như `ACCOUNT_A`, `CLUSTER_TEST` hoặc `TOKEN_REDACTED`, miễn là không làm mất quan hệ cần thiết để hiểu lỗi.

## 10. Mẫu báo cáo lỗi có thể tái hiện

Một báo cáo rõ ràng giúp người tiếp nhận biết cần chạy lệnh nào và kiểm tra dữ liệu nào. Có thể dùng mẫu sau:

```text
Tiêu đề:
  [Terraform] <thao tác> thất bại tại <resource/module>

Thời điểm:
  <ISO-8601 timestamp và múi giờ>

Mã nguồn:
  Commit: <commit-id>
  Working directory: <root module>
  Thay đổi chưa commit: <có/không; mô tả>

Phiên bản:
  Terraform CLI: <terraform version>
  Provider: <source và version>
  Module: <source và version/revision>
  Lock file: <commit hoặc checksum>

Môi trường:
  Runner/OS/architecture: <đã khử nhạy cảm>
  Backend/workspace: <loại backend và workspace>
  Account/region/endpoint: <placeholder>
  Danh tính: <role/service account đã làm mờ>

Lệnh:
  <câu lệnh đầy đủ, bỏ giá trị bí mật>

Đầu vào:
  <tên var-file, tên biến môi trường liên quan, không ghi secret>

Kết quả mong đợi:
  <mô tả>

Kết quả thực tế:
  <thông báo lỗi nguyên văn đã khử nhạy cảm>
  Exit code: <mã>

Plan:
  <resource/action liên quan; vị trí artifact trong kho an toàn>

Log:
  <vị trí artifact, mức log, khoảng thời gian và request ID nếu có>

Các bước tái hiện:
  1. <bước>
  2. <bước>
  3. <lệnh và kết quả>

Đã thử:
  <thay đổi từng yếu tố và kết quả>

Giới hạn chia sẻ:
  <artifact nào có dữ liệu nhạy cảm và nơi lưu an toàn>
```

Thông báo lỗi nên được giữ nguyên về mặt kỹ thuật sau khi khử thông tin bí mật. Nếu rút gọn log, hãy ghi rõ đoạn nào bị lược và giữ mốc thời gian hoặc dòng lỗi liên quan để người khác có thể tìm lại trong bản gốc.

## 11. Bài tập tình huống

Một pipeline chạy Terraform trên CI runner. Lệnh plan thành công trên máy của kỹ sư nhưng thất bại trên runner với lỗi provider trả về `403 Forbidden`. Nhóm cần xác định đây là lỗi cấu hình, phiên bản hay quyền truy cập.

Thực hiện theo trình tự:

1. Ghi nhận commit, root module, câu lệnh plan và các tệp biến được sử dụng ở cả hai môi trường.
2. Thu thập `terraform version`, `terraform providers` và lock file; xác nhận hai môi trường dùng cùng Terraform CLI, provider và module revision.
3. Ghi lại workspace, backend, account/project, region và endpoint đã được làm mờ. Không sao chép token vào báo cáo.
4. Xác nhận runner có dùng cùng loại danh tính với môi trường local hay không. Nếu dùng danh tính khác, đối chiếu role và policy ở mức quyền API cần thiết.
5. Tạo plan và log provider trong một lần chạy có kiểm soát. Ghi request ID, thời điểm và mã phản hồi nếu API cung cấp.
6. So sánh danh tính, endpoint và quyền trước khi thay đổi cấu hình Terraform.

Nếu phiên bản và cấu hình giống nhau nhưng runner dùng service account thiếu quyền đọc một loại resource, nguyên nhân nằm ở danh tính hoặc policy. Nếu runner dùng sai account hoặc endpoint, cần sửa cấu hình môi trường. Nếu provider không khởi tạo được trước khi gọi API, hãy chuyển hướng kiểm tra sang plugin, lock file, mạng và log khởi tạo.

Sau khi xác định nguyên nhân, nhóm tạo thay đổi nhỏ nhất trong cấu hình hoặc quyền truy cập, chạy plan lại và yêu cầu review. Không cần và không nên chạy apply chỉ để xác nhận lỗi 403 đã biến mất.

## 12. Danh sách kiểm tra trước khi bàn giao

- [ ] Có commit hoặc revision chính xác của cấu hình.
- [ ] Có phiên bản Terraform CLI, provider và module.
- [ ] Đã ghi nhận lock file và mọi thay đổi dependency.
- [ ] Có working directory, câu lệnh, tham số và mã thoát.
- [ ] Đã ghi workspace, backend và phạm vi state theo cách không lộ bí mật.
- [ ] Đã liệt kê các tệp biến và biến môi trường liên quan.
- [ ] Có plan đã lưu hoặc phần plan cần thiết, đặt trong vùng lưu trữ an toàn.
- [ ] Có log với mức phù hợp và mốc thời gian.
- [ ] Có các bước tái hiện và kết quả mong đợi/thực tế.
- [ ] Đã rà soát và khử nhạy cảm trước khi chia sẻ.
- [ ] Không thực hiện apply hoặc thao tác state ngoài phạm vi được phê duyệt.

## 13. Câu hỏi tự kiểm tra

1. Vì sao cần lưu cả phiên bản Terraform CLI và phiên bản provider khi tái hiện lỗi?
2. `.terraform.lock.hcl` giúp tái lập dependency như thế nào?
3. Plan khác log ở điểm nào, và vì sao một saved plan cần được bảo vệ?
4. Khi nào nên dùng `TF_LOG`, `TF_LOG_CORE` hoặc `TF_LOG_PROVIDER`?
5. Vì sao chạy plan với `-refresh=false` có thể cho kết quả khác plan thông thường?
6. Những yếu tố nào cần giống nhau giữa local và CI để có thể tái hiện một lỗi?
7. Vì sao không được tắt state locking hoặc apply plan chỉ để điều tra lỗi?
8. `sensitive = true` có bảo đảm token không xuất hiện trong state hoặc log hay không?

Khi bàn giao một lỗi Terraform, người nhận cần có đủ dữ liệu để hiểu môi trường, xác định đúng thao tác và tái hiện có kiểm soát. Việc ghi lại phiên bản, plan và log theo cùng một mốc thời gian giúp phân biệt lỗi cấu hình với lỗi provider, backend, state, quyền truy cập hoặc thay đổi bên ngoài, đồng thời giảm nguy cơ tạo thêm thay đổi ngoài ý muốn trong lúc chẩn đoán.
