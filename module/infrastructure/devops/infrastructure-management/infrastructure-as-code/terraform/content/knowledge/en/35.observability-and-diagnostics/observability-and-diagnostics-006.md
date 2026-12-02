# Sử dụng TF_LOG và TF_LOG_PATH có kiểm soát dữ liệu nhạy cảm

Terraform có thể ghi log chi tiết về quá trình khởi tạo, đánh giá cấu hình, lập kế hoạch và giao tiếp với provider. Những log này giúp tìm nguyên nhân khi một resource không được tạo như dự kiến, API trả lỗi hoặc provider xử lý chậm. Tuy nhiên, log ở mức chi tiết cao cũng có thể chứa giá trị cấu hình, dữ liệu đầu vào, thông tin xác thực hoặc nội dung request và response. Vì vậy, bật logging phải đi cùng giới hạn phạm vi, bảo vệ tệp log và quy trình tắt, lưu trữ hoặc loại bỏ dữ liệu sau khi chẩn đoán.

Trong module `DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM`, nội dung này thuộc chương **Quan sát và chẩn đoán**. Khi vận hành Terraform qua `plan`, `apply` và CI/CD, người thực hiện cần biết cách thu thập bằng chứng đủ dùng để tìm lỗi, đồng thời bảo vệ state, backend, thông tin đăng nhập và dữ liệu của hệ thống được quản lý.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích vai trò của `TF_LOG` và `TF_LOG_PATH`, cũng như mối quan hệ giữa hai biến môi trường.
- Chọn mức log phù hợp và giới hạn thời gian, lệnh Terraform và thành phần cần quan sát.
- Bật log trong một phiên làm việc có kiểm soát trên Bash hoặc PowerShell.
- Nhận diện dữ liệu nhạy cảm có thể xuất hiện trong log và bảo vệ tệp log trong máy cá nhân lẫn pipeline.
- Tắt logging sau khi chẩn đoán, xử lý bản log đã thu thập và phản ứng khi thông tin bí mật có nguy cơ bị lộ.

## 1. Terraform logging hoạt động như thế nào?

Terraform CLI và các provider có thể phát ra thông tin chẩn đoán ở nhiều mức độ. Khi bật logging, các thông tin này giúp quan sát những gì xảy ra bên trong một lệnh Terraform, ví dụ:

- Terraform đang nạp cấu hình, khởi tạo backend hoặc chuẩn bị provider.
- Một resource đang được đọc, tạo, cập nhật hoặc xóa.
- Provider gửi request tới API của nền tảng và nhận phản hồi.
- Một thao tác được thử lại, chờ hoặc kết thúc bằng lỗi.
- Một thành phần gặp lỗi cấu hình, xác thực, kết nối mạng hoặc xử lý dữ liệu.

Log bổ sung góc nhìn về quá trình thực thi. Nó không thay thế Terraform state, plan, output, thông báo lỗi của provider hoặc log của hệ thống đích. Mỗi nguồn bằng chứng trả lời một câu hỏi khác nhau: state cho biết Terraform đang theo dõi tài nguyên nào; plan mô tả thay đổi dự kiến; log cung cấp dấu vết của quá trình chạy; log của dịch vụ đích cho biết ứng dụng hoặc API phía nền tảng đã xử lý ra sao.

### `TF_LOG`: bật và chọn mức chi tiết

Biến môi trường `TF_LOG` bật logging của Terraform. Có thể chọn các mức phổ biến sau:

| Mức | Mục đích | Cách sử dụng |
|---|---|---|
| `TRACE` | Dấu vết rất chi tiết của quá trình thực thi | Dùng khi cần điều tra sâu và đã giới hạn phạm vi |
| `DEBUG` | Thông tin phục vụ gỡ lỗi | Điểm bắt đầu hợp lý cho nhiều tình huống chẩn đoán |
| `INFO` | Sự kiện thông tin tổng quát | Theo dõi tiến trình khi chưa cần dấu vết sâu |
| `WARN` | Cảnh báo về tình huống bất thường | Xem các vấn đề có thể ảnh hưởng kết quả |
| `ERROR` | Lỗi được ghi nhận | Tập trung vào sự cố đã xảy ra |

Tên mức thường được viết hoa. `TRACE` tạo lượng dữ liệu lớn và có thể ghi lại chi tiết nhạy cảm trong quá trình xử lý. Hãy bắt đầu bằng mức ít chi tiết hơn như `DEBUG`; chỉ chuyển sang `TRACE` khi bằng chứng hiện có chưa đủ và đã chuẩn bị nơi lưu log an toàn.

Để tắt logging, bỏ đặt hoặc xóa biến `TF_LOG` khỏi môi trường của tiến trình Terraform. Không nên để biến này tồn tại lâu trong profile shell, cấu hình máy phát triển hoặc môi trường runner dùng chung.

### `TF_LOG_PATH`: chỉ định nơi ghi log

`TF_LOG_PATH` chỉ định tệp nhận log. Biến này có tác dụng khi logging đã được bật bằng `TF_LOG`. Nếu không đặt `TF_LOG_PATH`, log có thể được ghi ra đầu ra chuẩn hoặc đầu ra lỗi của tiến trình tùy cách chạy và môi trường.

Ví dụ:

```bash
TF_LOG=DEBUG TF_LOG_PATH=/secure/temp/terraform-debug.log terraform plan
```

Lệnh trên bật mức `DEBUG`, yêu cầu ghi log vào đường dẫn đã chọn và chỉ áp dụng các biến môi trường đó cho tiến trình Terraform được gọi trong lệnh. Đường dẫn minh họa phải được thay bằng thư mục riêng có quyền truy cập phù hợp. Không đặt log vào thư mục mã nguồn được commit hoặc thư mục artifact công khai.

`TF_LOG_PATH` chỉ quyết định vị trí ghi. Nó không mã hóa log, không tự che giá trị nhạy cảm, không đặt thời hạn lưu trữ và không kiểm soát ai có thể tải tệp xuống.

### Log toàn cục và log theo thành phần

Một số phiên bản Terraform hỗ trợ `TF_LOG_CORE` và `TF_LOG_PROVIDER` để điều chỉnh mức log cho phần core và provider. Chúng hữu ích khi đã xác định khu vực cần điều tra, chẳng hạn cần xem chi tiết tương tác với provider nhưng không cần tăng mức log cho mọi thành phần.

Ví dụ trong một phiên bản hỗ trợ các biến này:

```bash
TF_LOG_CORE=INFO TF_LOG_PROVIDER=DEBUG terraform plan
```

Hãy kiểm tra tài liệu tương ứng với phiên bản Terraform đang dùng trước khi áp dụng. Không phải mọi môi trường hay phiên bản đều có cùng hành vi logging. Khi đặt đồng thời các biến điều khiển log, cần hiểu mức ưu tiên và phạm vi của từng biến để tránh thu thập nhiều dữ liệu hơn dự kiến.

## 2. Vì sao log có thể chứa dữ liệu nhạy cảm?

Một lệnh Terraform có thể xử lý nhiều loại dữ liệu ngoài những dòng cấu hình mà người vận hành nhìn thấy. Trong quá trình chạy, CLI và provider có thể ghi lại thông tin liên quan đến:

- Giá trị biến đầu vào, thuộc tính resource và dữ liệu được render từ template.
- Tên tài khoản, địa chỉ email, địa chỉ IP nội bộ, tên máy, tên dự án hoặc định danh tài nguyên.
- Thông tin xác thực, token truy cập, khóa API, thông tin phiên và header của request.
- Nội dung request hoặc response từ API của nhà cung cấp cloud.
- Thông tin kết nối backend, cấu hình provider hoặc đường dẫn chứa dữ liệu nội bộ.
- Nội dung lệnh, biến môi trường hoặc thông báo lỗi có chứa dữ liệu được truyền vào.

Mức độ xuất hiện phụ thuộc vào Terraform, provider, phiên bản, thao tác và cách từng thành phần ghi log. Không thể giả định rằng một giá trị sẽ luôn bị che chỉ vì nó được khai báo là nhạy cảm trong cấu hình.

### Thuộc tính `sensitive` không phải cơ chế che log

Ví dụ:

```hcl
variable "database_password" {
  type      = string
  sensitive = true
}
```

Thuộc tính `sensitive = true` giúp Terraform ẩn giá trị trong một số đầu ra CLI và giao diện hiển thị. Nó không tự mã hóa giá trị trong state, không bảo đảm provider không ghi giá trị vào log và không thay thế quyền truy cập, mã hóa hoặc chính sách lưu giữ dữ liệu.

Tương tự, dùng secret manager để cấp thông tin xác thực không loại bỏ mọi rủi ro. Secret có thể được đọc vào tiến trình, truyền tới provider hoặc xuất hiện trong request nếu thành phần ghi log không xử lý an toàn. Cần kiểm soát cả nguồn cấp secret, cách truyền secret, log của tiến trình và nơi lưu artifact.

### Phân loại dữ liệu trước khi bật log

Trước khi bật logging, hãy xác định log có thể chứa loại dữ liệu nào và ai được phép xem. Một cách phân loại thực tế:

| Nhóm dữ liệu | Ví dụ | Cách xử lý |
|---|---|---|
| Bí mật xác thực | Password, access token, private key, session cookie | Không chia sẻ log thô; nếu có nguy cơ lộ phải xem xét thu hồi hoặc xoay vòng |
| Dữ liệu cá nhân | Email, tên người dùng, địa chỉ hoặc mã định danh | Giới hạn người xem, thời gian lưu và nội dung chia sẻ |
| Thông tin nội bộ | IP private, tên tài khoản cloud, ID dự án, hostname | Chỉ lưu ở nơi được phép; loại bỏ phần không cần thiết trước khi chia sẻ |
| Thông tin vận hành | Tên resource, thời gian, mã lỗi, request ID | Có thể hữu ích cho điều tra; vẫn cần kiểm soát quyền truy cập và ngữ cảnh |

Không cần thu thập toàn bộ log để chứng minh một lỗi. Hãy ưu tiên dấu thời gian, mã lỗi, request ID, tên thành phần và các dòng liên quan trực tiếp đến thao tác thất bại.

## 3. Quy trình bật log có kiểm soát

Một quy trình an toàn có thể chia thành sáu bước:

1. Xác định câu hỏi cần trả lời, ví dụ provider không tạo được security group hay backend không xác thực được.
2. Chọn lệnh có thể tái hiện sự cố, chẳng hạn `terraform plan`, và chọn mức log thấp nhất đủ dùng.
3. Tạo thư mục log riêng với quyền truy cập giới hạn và tên tệp duy nhất cho lần chạy.
4. Bật `TF_LOG` cùng `TF_LOG_PATH` trong phạm vi một tiến trình hoặc một phiên tạm thời.
5. Chạy đúng thao tác cần chẩn đoán, ghi nhận mã thoát và thời điểm xảy ra lỗi.
6. Tắt logging, kiểm tra bản log ở nơi an toàn, loại bỏ dữ liệu không cần thiết và xóa bản tạm theo chính sách lưu giữ.

Tránh bật `TRACE` trên mọi lệnh trong cả ngày làm việc. Nếu sự cố chỉ xảy ra ở `terraform plan`, hãy bắt đầu bằng đúng lệnh đó. Chỉ chạy `apply` khi cần điều tra hành vi chỉ xuất hiện trong quá trình thay đổi thực tế và đã có phê duyệt vận hành tương ứng.

### Bash: chỉ bật cho một lệnh

Ví dụ sau tạo một thư mục tạm riêng, đặt quyền mặc định hạn chế và chỉ truyền biến log cho lệnh `terraform plan`:

```bash
umask 077
log_dir="$(mktemp -d "${TMPDIR:-/tmp}/terraform-log.XXXXXX")"
log_file="$log_dir/terraform-plan.log"

TF_LOG=DEBUG TF_LOG_PATH="$log_file" terraform plan
terraform_exit_code=$?

printf 'Terraform exit code: %s\n' "$terraform_exit_code"
printf 'Log file: %s\n' "$log_file"

exit "$terraform_exit_code"
```

`umask 077` giới hạn quyền mặc định của các tệp được tạo bởi tiến trình trong môi trường POSIX. Thư mục tạm riêng giúp tránh dùng chung tên tệp giữa các lần chạy. Hãy kiểm tra quyền thực tế của thư mục trên hệ điều hành và runner đang dùng; không giả định mọi nền tảng đều áp dụng quyền giống nhau.

Ví dụ cố ý giữ tệp log để người vận hành kiểm tra trong thư mục được bảo vệ. Sau khi xử lý, hãy xóa hoặc chuyển log vào kho lưu trữ được phê duyệt theo chính sách. Không tự động xóa trước khi đã thu thập bằng chứng cần thiết.

### PowerShell: bật trong phiên chẩn đoán

Trên Windows, có thể đặt biến môi trường trong tiến trình PowerShell hiện tại:

```powershell
$logDir = Join-Path $env:TEMP ("terraform-log-" + [guid]::NewGuid().ToString("N"))
New-Item -ItemType Directory -Path $logDir | Out-Null

$env:TF_LOG = "DEBUG"
$env:TF_LOG_PATH = Join-Path $logDir "terraform-plan.log"

terraform plan
$terraformExitCode = $LASTEXITCODE

Remove-Item Env:TF_LOG
Remove-Item Env:TF_LOG_PATH

Write-Host "Terraform exit code: $terraformExitCode"
Write-Host "Log file: $logDir\terraform-plan.log"
exit $terraformExitCode
```

Thư mục trong ví dụ nằm dưới thư mục tạm của người dùng. Trong môi trường công ty, hãy dùng thư mục được quản trị và xác minh ACL chỉ cho phép người vận hành hoặc tài khoản runner cần thiết đọc. Nếu phiên PowerShell đã có giá trị `TF_LOG` hoặc `TF_LOG_PATH` từ trước, hãy lưu và khôi phục giá trị cũ thay vì xóa mù quáng. Có thể chạy ví dụ trong một tiến trình PowerShell tạm để tránh ảnh hưởng tới phiên làm việc khác.

### Chọn mức log theo mục tiêu

| Tình huống | Bước đầu | Khi nào tăng chi tiết |
|---|---|---|
| Terraform dừng ở bước khởi tạo | Xem thông báo lỗi và dùng `DEBUG` nếu cần | Khi cần dấu vết nội bộ của core hoặc provider |
| Provider trả lỗi API | Dùng `DEBUG` và lưu log riêng | Dùng `TRACE` ngắn hạn nếu cần xem chuỗi request/response |
| Kết nối backend thất bại | Kiểm tra endpoint, quyền và cấu hình backend | Tăng log khi cần phân biệt lỗi khởi tạo, xác thực và kết nối |
| Resource bị thử lại hoặc chờ lâu | Ghi nhận thời gian và dùng `DEBUG` | Tăng log để tìm bước bị chậm hoặc vòng thử lại |
| Không tái hiện được lỗi | Thu thập phiên bản, thời điểm và điều kiện chạy | Chỉ bật log sâu ở lần tái hiện có kiểm soát |

## 4. Bảo vệ log trên máy cá nhân và CI/CD

Tệp log nên được xem như dữ liệu vận hành có thể chứa bí mật. Hãy bảo vệ từ lúc tạo tới khi xóa:

- Dùng thư mục riêng có quyền đọc giới hạn cho người vận hành hoặc tài khoản runner cần thiết.
- Tạo tên tệp riêng cho mỗi lần chạy để tránh ghi đè hoặc trộn nhiều sự cố.
- Không ghi log vào repository, thư mục public, workspace được chia sẻ rộng hoặc artifact mặc định.
- Không gửi log thô qua email, chat, ticket công khai hay kho mã nguồn.
- Đặt thời hạn lưu giữ ngắn theo yêu cầu điều tra và chính sách của tổ chức.
- Nếu phải lưu tập trung, dùng hệ thống được phê duyệt có kiểm soát truy cập, mã hóa, ghi nhận truy cập và thời hạn lưu phù hợp.
- Xem xét cả log của shell, runner, provider và hệ thống quản lý secret; bảo vệ riêng từng nơi.

### Trong pipeline

Nếu cần thu thập log trong CI/CD, hãy bật trong đúng job và thời gian ngắn nhất có thể. Ví dụ shell minh họa:

```bash
log_file="$RUNNER_TEMP/terraform-plan-debug.log"
TF_LOG=DEBUG TF_LOG_PATH="$log_file" terraform plan
terraform_exit_code=$?

# Chỉ tải log lên kho artifact được bảo vệ sau khi kiểm tra chính sách.
exit "$terraform_exit_code"
```

`RUNNER_TEMP` là biến ví dụ trong một số môi trường CI; hãy thay bằng thư mục tạm riêng của runner đang sử dụng. Đừng tải log lên artifact không giới hạn quyền xem hoặc có thời gian lưu dài. Nếu pipeline tự động lưu artifact khi job thất bại, cần kiểm tra chính sách đó trước khi bật logging.

Một số lưu ý khi tích hợp:

- Không đặt `TF_LOG=TRACE` ở cấp tổ chức, project hoặc runner dùng chung nếu chỉ một job đang cần chẩn đoán.
- Không đưa secret vào tham số dòng lệnh hoặc lệnh debug chỉ để dễ quan sát.
- Không coi chức năng masking của CI là biện pháp bảo đảm. Masking có thể không nhận ra giá trị đã mã hóa, biến đổi, chia nhỏ hoặc xuất hiện trong ngữ cảnh khác.
- Không in nội dung log ra console nếu console được lưu lâu hơn hoặc có nhiều người truy cập hơn tệp log riêng.
- Tắt biến log trong mọi nhánh kết thúc của job và kiểm tra bước upload artifact có được giới hạn đúng không.
- Ghi lại phiên bản Terraform, provider, runner và thời điểm chạy để có thể liên hệ log với môi trường tái hiện.

### Không nhầm log với state và plan

Bảo vệ log không thay thế bảo vệ các tệp Terraform khác. State có thể chứa dữ liệu nhạy cảm ngay cả khi output được đánh dấu `sensitive`. Saved plan cũng có thể chứa dữ liệu cấu hình và giá trị được tính toán. Các tệp này cần được bảo vệ theo chính sách riêng về backend, mã hóa, phân quyền, khóa và lưu giữ.

Không nên đưa state, plan, log và file cấu hình chứa secret vào cùng một artifact chỉ vì chúng được tạo trong một job. Mỗi loại dữ liệu cần người nhận, mục đích và thời gian lưu giữ phù hợp.

## 5. Phân tích log và chia sẻ bằng chứng an toàn

Log chi tiết thường dài và có thể chứa nhiều dòng không liên quan. Khi điều tra:

1. Bắt đầu từ thời điểm lệnh thất bại và mã thoát của Terraform.
2. Tìm lỗi đầu tiên có liên quan, sau đó đọc các dòng ngay trước và sau nó để hiểu chuỗi sự kiện.
3. Ghi nhận tên provider/resource, thao tác API, mã HTTP hoặc mã lỗi, request ID và dấu thời gian nếu có.
4. Đối chiếu với thông báo lỗi CLI, trạng thái resource, plan và log phía dịch vụ đích.
5. Thu hẹp nguyên nhân thành một nhóm như xác thực, quyền truy cập, mạng, giới hạn API, dữ liệu đầu vào hoặc lỗi provider.
6. Tạo bản trích xuất tối thiểu để chia sẻ; giữ bản gốc ở nơi được bảo vệ nếu chính sách cho phép.

Đừng chỉ lấy dòng cuối cùng của log làm nguyên nhân. Lỗi cuối có thể là hậu quả của một lỗi xác thực hoặc kết nối xảy ra trước đó. Cũng đừng suy đoán rằng mọi request đều được gửi tới API chỉ vì log có dòng bắt đầu thao tác; cần kiểm tra phản hồi và kết quả thực tế.

### Che dữ liệu trước khi chia sẻ

Trước khi gửi log cho đồng nghiệp, nhà cung cấp hoặc hệ thống hỗ trợ:

- Xác định các trường chứa token, password, private key, cookie, header xác thực, dữ liệu cá nhân và thông tin nội bộ.
- Thay giá trị bằng placeholder nhất quán như `<REDACTED_TOKEN_A>` để vẫn giữ khả năng theo dõi cùng một giá trị qua nhiều dòng.
- Giữ lại dấu thời gian, mã lỗi, tên thao tác và request ID nếu chúng không bị phân loại là nhạy cảm.
- Kiểm tra cả nội dung đã mã hóa, chuỗi base64, URL có query string, thông báo lỗi và phần response.
- Đọc lại toàn bộ bản đã che trước khi chia sẻ, bảo đảm không còn giá trị bí mật hoặc dữ liệu ngoài phạm vi.

Không nên chỉ dùng một biểu thức chính quy đơn giản rồi mặc định bản log đã an toàn. Giá trị bí mật có thể được biểu diễn theo nhiều dạng hoặc xuất hiện trong trường không dự đoán trước. Nếu không thể xác minh việc che dữ liệu, hãy chia sẻ mô tả lỗi và các dòng đã chọn thay vì tệp thô.

## 6. Tắt logging và xử lý khi nghi ngờ lộ bí mật

Sau khi thu thập đủ bằng chứng:

- Xóa `TF_LOG`, `TF_LOG_PATH` và các biến điều khiển log khác khỏi môi trường của tiến trình tiếp theo.
- Kiểm tra profile shell, script khởi chạy, biến cấp runner và cấu hình job để bảo đảm logging không còn bật ngoài dự kiến.
- Chuyển bản log cần giữ vào vị trí lưu trữ được phê duyệt; xóa bản tạm và artifact không cần thiết theo chính sách.
- Kiểm tra lịch sử chia sẻ, quyền truy cập và thời điểm tệp được tải xuống nếu log đã được lưu ở nơi dùng chung.
- Ghi lại sự cố và phạm vi dữ liệu đã thu thập để có thể đánh giá rủi ro.

Nếu phát hiện token, password, private key hoặc thông tin xác thực trong log đã được chia sẻ hoặc truy cập ngoài phạm vi cho phép, hãy xử lý như một sự cố lộ bí mật:

1. Giới hạn quyền truy cập vào bản log và ngăn việc chia sẻ tiếp.
2. Xác định bí mật nào bị lộ, hệ thống nào sử dụng và khoảng thời gian có thể bị truy cập.
3. Thu hồi hoặc xoay vòng thông tin xác thực theo quy trình của tổ chức.
4. Kiểm tra nhật ký truy cập của dịch vụ liên quan để tìm dấu hiệu sử dụng bất thường.
5. Xóa hoặc hạn chế các bản sao log theo quy trình ứng phó sự cố và lưu bằng chứng cần thiết.
6. Điều chỉnh cách bật log, quyền lưu trữ và quy trình chia sẻ để tránh lặp lại.

Chỉ xóa tệp khỏi máy làm việc không có nghĩa mọi bản sao đã biến mất. Tệp có thể còn trong artifact CI, cache, bản sao lưu, lịch sử tải xuống hoặc hệ thống log tập trung. Cần xử lý theo từng nơi lưu thực tế và chính sách ứng phó của tổ chức.

## 7. Ví dụ tình huống

Một pipeline chạy `terraform plan` và nhận lỗi provider không thể tạo phiên làm việc với API cloud. Thông báo CLI chỉ ra lỗi xác thực, nhưng chưa rõ lỗi đến từ credential hết hạn, sai cấu hình profile hay runner không nhận được token.

Một cách điều tra có kiểm soát:

1. Xác nhận runner, workspace, phiên bản Terraform và provider đang dùng.
2. Kiểm tra cơ chế cấp danh tính và thời hạn credential mà không in giá trị bí mật ra console.
3. Chạy lại đúng `terraform plan` với `TF_LOG=DEBUG` và `TF_LOG_PATH` trỏ tới thư mục riêng của runner.
4. Tìm dấu thời gian, thành phần provider, thao tác xác thực và mã phản hồi. Không sao chép header hoặc payload có thể chứa token vào ticket.
5. Nếu log chưa đủ, cân nhắc `TRACE` trong một lần chạy giới hạn sau khi đánh giá rủi ro dữ liệu.
6. Xác định credential hết hạn, cấu hình profile sai hay vấn đề kết nối; sửa nguồn cấp danh tính hoặc quyền cần thiết.
7. Tắt logging, giữ bản log đã được kiểm tra trong thời gian cần thiết và xóa bản tạm.

Nếu lỗi do credential hết hạn, tăng quyền cho role hoặc tạo token mới không có căn cứ có thể làm tăng rủi ro. Hãy xác định chính xác danh tính mà runner đang sử dụng, thời hạn và quyền được cấp trước khi thay đổi cấu hình.

## 8. Checklist trước và sau khi bật log

| Thời điểm | Câu hỏi cần kiểm tra |
|---|---|
| Trước khi bật | Mục tiêu chẩn đoán đã rõ chưa? Có thể tái hiện bằng một lệnh hẹp hơn không? |
| Trước khi bật | Mức log có đủ dùng mà không cần `TRACE` không? |
| Trước khi bật | Thư mục log có quyền truy cập giới hạn và thời hạn lưu phù hợp không? |
| Trong khi chạy | Chỉ đúng tiến trình hoặc job cần thiết được bật log chưa? |
| Trong khi chạy | Có tránh in secret ra console hoặc gửi log vào artifact công khai không? |
| Sau khi chạy | Đã ghi nhận mã thoát, phiên bản và thời điểm chưa? |
| Sau khi chạy | Đã tắt biến môi trường và kiểm tra môi trường runner chưa? |
| Trước khi chia sẻ | Đã kiểm tra và che mọi dữ liệu nhạy cảm trong toàn bộ bản trích xuất chưa? |
| Khi kết thúc | Bản gốc, bản trích xuất và artifact được lưu hoặc xóa theo chính sách chưa? |

## Tự kiểm tra

1. Vì sao đặt `TF_LOG_PATH` mà không bật `TF_LOG` chưa đủ để yêu cầu Terraform ghi log vào tệp?
2. `sensitive = true` có bảo đảm giá trị không xuất hiện trong log của provider hay không? Giải thích.
3. Một lỗi chỉ xảy ra trong quá trình `terraform apply`. Bạn sẽ giới hạn phạm vi và thời gian bật logging như thế nào?
4. Vì sao masking của CI không đủ để bảo đảm log đã an toàn khi chia sẻ?
5. Nếu log chứa token đã được tải lên artifact mà nhiều người có thể truy cập, những bước ứng phó nào cần được thực hiện?

Một câu trả lời tốt cần chỉ ra biến môi trường nào được bật, phạm vi tiến trình, mức log, vị trí lưu, loại dữ liệu có nguy cơ xuất hiện và cách xử lý log sau khi chẩn đoán.
