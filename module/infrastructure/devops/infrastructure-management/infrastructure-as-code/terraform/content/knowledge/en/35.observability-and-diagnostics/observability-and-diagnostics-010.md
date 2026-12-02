# Ghi nhận nguyên nhân, biện pháp sửa và kiểm chứng bằng plan mới

Khi một lần chạy Terraform gặp lỗi, thông báo lỗi chỉ là điểm bắt đầu của việc chẩn đoán. Một lỗi xác thực có thể đến từ cấu hình HCL, phiên bản provider, quyền truy cập, mạng, trạng thái từ xa hoặc thay đổi đã xảy ra một phần trong lúc apply. Nếu chỉ sửa dòng lệnh đang báo lỗi rồi chạy lại ngay, nhóm vận hành có thể bỏ qua nguyên nhân gốc, lặp lại một thao tác đã thực hiện dở dang hoặc tạo ra thay đổi ngoài dự kiến.

Quy trình xử lý sự cố cần tạo được một chuỗi bằng chứng có thể kiểm tra: ghi nhận bối cảnh và lỗi ban đầu, xác định giai đoạn phát sinh, tìm nguyên nhân gốc, chọn biện pháp sửa có phạm vi rõ ràng, tạo một plan mới và kiểm chứng kết quả. Plan mới cho biết Terraform dự định làm gì sau khi sửa; nó là một điểm kiểm tra quan trọng trước apply, nhưng không thay thế kiểm tra sức khỏe của hạ tầng và dịch vụ sau khi triển khai.

Bài học này đặt quy trình đó trong bối cảnh quản lý hạ tầng bằng Terraform và HCL. Các ví dụ dùng lệnh Terraform CLI phổ biến; hãy điều chỉnh tên workspace, backend, provider và tham số theo dự án thực tế.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Ghi nhận đủ thông tin để một người khác có thể tái hiện và điều tra lỗi Terraform.
- Phân loại lỗi theo giai đoạn: khởi tạo, kiểm tra cấu hình, plan, apply hoặc kiểm chứng sau triển khai.
- Phân biệt thông báo trực tiếp với nguyên nhân gốc và nhận diện các lỗi dây chuyền.
- Chọn biện pháp sửa phù hợp với cấu hình, provider, quyền, mạng, API, state hoặc hạ tầng.
- Xử lý an toàn khi apply chỉ hoàn thành một phần, state bị khóa hoặc hạ tầng đã drift.
- Tạo plan mới sau khi sửa, đọc kỹ thay đổi và chỉ apply khi kế hoạch đã được review.
- Lưu lại bằng chứng trước và sau xử lý mà không làm lộ bí mật.

## 1. Quy trình xử lý sự cố có thể kiểm chứng

Một lần apply thất bại không có nghĩa mọi thao tác đều được hoàn tác. Provider có thể đã tạo một số resource trước khi lỗi xuất hiện; một API bên ngoài có thể đã nhận yêu cầu dù client không nhận được phản hồi; state có thể đã được ghi checkpoint cho một phần công việc. Vì vậy, bước đầu tiên là bảo toàn bằng chứng và xác định trạng thái thực tế.

Quy trình tổng quát:

1. **Ghi nhận:** lưu thời điểm, workspace, commit, phiên bản công cụ, lệnh chạy và thông báo lỗi đã được che bí mật.
2. **Khoanh vùng:** xác định lỗi xuất hiện ở init, validate, plan, apply hay bước kiểm tra sau triển khai.
3. **Tìm nguyên nhân gốc:** đối chiếu log Terraform, log provider, mã phản hồi API và trạng thái resource.
4. **Chọn biện pháp sửa:** sửa đúng lớp gây lỗi, đánh giá tác động tới state và các hệ thống phụ thuộc.
5. **Tạo plan mới:** dùng cùng backend, workspace, biến đầu vào và danh tính triển khai; xem lại toàn bộ thay đổi.
6. **Review và apply:** xác nhận kế hoạch không chứa thay đổi ngoài dự kiến rồi mới triển khai theo quy trình được kiểm soát.
7. **Kiểm chứng và đóng sự cố:** kiểm tra resource, dịch vụ, log và các chỉ số; ghi lại kết quả cùng bài học vận hành.

~~~mermaid
flowchart TD
    A["Lỗi hoặc kết quả bất thường"] --> B["Ghi nhận bối cảnh và bằng chứng"]
    B --> C["Xác định giai đoạn phát sinh"]
    C --> D["Tìm nguyên nhân gốc"]
    D --> E["Chọn và thực hiện biện pháp sửa"]
    E --> F["Tạo plan mới"]
    F --> G{"Plan đúng với mục tiêu?"}
    G -- "Không" --> D
    G -- "Có" --> H["Review và apply"]
    H --> I["Kiểm chứng hạ tầng và dịch vụ"]
    I --> J["Ghi kết quả và đóng sự cố"]
~~~

Không nên xóa log hoặc chạy lại liên tục trước khi lưu thông tin ban đầu. Mỗi lần thử lại có thể làm thay đổi trạng thái từ xa, khiến việc xác định lỗi ban đầu khó hơn.

## 2. Ghi nhận bối cảnh trước khi điều tra

Một thông báo lỗi chỉ có ý nghĩa khi đi kèm bối cảnh của lần chạy. Hai lần chạy cùng một cấu hình có thể cho kết quả khác nhau nếu dùng workspace, credential, biến đầu vào, phiên bản provider hoặc backend khác nhau.

Tối thiểu hãy ghi lại:

| Nhóm thông tin | Nội dung cần ghi |
|---|---|
| Thời điểm và lần chạy | Thời gian bắt đầu/kết thúc, mã pipeline, job ID hoặc correlation ID |
| Mã nguồn | Repository, branch, commit, thay đổi chưa commit và đường dẫn root module |
| Terraform | Phiên bản CLI, nền tảng runner, lệnh và các tham số đã dùng |
| Provider | Tên provider, phiên bản được khóa trong dependency lock file và các thay đổi gần đây |
| State | Backend, workspace, key hoặc định danh state; trạng thái khóa nếu có |
| Đầu vào | Tên các variable file, biến môi trường liên quan và nguồn cấp giá trị; không ghi giá trị bí mật |
| Resource | Địa chỉ resource hoặc data source liên quan, ví dụ module.network.aws_subnet.private[0] |
| Kết quả | Giai đoạn lỗi, mã thoát, thông báo chính, request ID từ API và phần việc đã hoàn thành |
| Tác động | Resource đã được tạo, cập nhật, thay thế hoặc hủy; dịch vụ nào đang bị ảnh hưởng |

Ghi lại đúng lệnh đã chạy, kể cả các tham số như -var-file, -target, -replace, -refresh=false hoặc tên plan file. Các tham số này làm thay đổi phạm vi và cách Terraform lập kế hoạch.

### Bảo vệ dữ liệu trong bằng chứng

Log, plan file, state, đầu ra của terraform state show và biến môi trường có thể chứa thông tin nhạy cảm. Trước khi chia sẻ bằng chứng:

- Che token, mật khẩu, khóa riêng, access key, thông tin kết nối và dữ liệu cá nhân.
- Không gửi toàn bộ state hoặc plan file vào ticket công khai.
- Giới hạn quyền truy cập log và thời gian lưu theo chính sách của tổ chức.
- Giữ nguyên mã lỗi, tên resource, request ID và dấu thời gian nếu chúng không chứa bí mật.
- Không sửa nội dung log gốc; tạo một bản đã che thông tin để chia sẻ và giữ bản gốc ở nơi được bảo vệ.

Đánh dấu một variable là sensitive giúp che một số giá trị trong đầu ra Terraform, nhưng không bảo đảm bí mật biến mất khỏi state, plan file, log hoặc hệ thống CI.

## 3. Xác định lỗi xuất hiện ở giai đoạn nào

Phân loại theo giai đoạn giúp thu hẹp nguyên nhân. Không phải mọi lỗi đều xuất phát từ resource đang được nhắc đến; một lỗi cấu hình provider có thể làm nhiều resource cùng thất bại.

| Giai đoạn | Dấu hiệu | Những nơi cần kiểm tra |
|---|---|---|
| init | Không tải được provider/module, checksum không khớp, backend không truy cập được | Mạng runner, registry, cấu hình backend, phiên bản và lock file |
| fmt hoặc validate | HCL sai cú pháp, kiểu dữ liệu không phù hợp, tham chiếu không hợp lệ | File cấu hình, biến, output, module interface và schema provider |
| plan | Lỗi đọc resource, data source, xác thực hoặc refresh; thay đổi ngoài dự kiến | Credential, quyền đọc, API, drift, biến đầu vào và dependency |
| apply | API từ chối tạo/cập nhật/xóa, timeout, quota, lỗi kết nối hoặc thao tác một phần | Log provider, request ID, trạng thái resource từ xa, quota và quyền ghi |
| Sau apply | Terraform báo thành công nhưng ứng dụng không sẵn sàng hoặc chỉ số xấu | Health check, log hệ điều hành/ứng dụng, network, DNS và giám sát nền tảng |

### Các lệnh hỗ trợ kiểm tra ban đầu

Các lệnh sau là ví dụ để người vận hành chạy trong đúng thư mục cấu hình và đúng workspace. Chúng không thay thế việc xác nhận danh tính, backend và biến đầu vào:

~~~bash
terraform version
terraform workspace show
terraform providers
terraform fmt -check -recursive
terraform validate
terraform plan
~~~

terraform init thường cần chạy trước khi validate hoặc plan nếu thư mục chưa được khởi tạo hoặc module/provider thay đổi. Không thêm -upgrade chỉ để thử vận may: tùy chọn này có thể cập nhật provider trong giới hạn version constraint và làm thay đổi dependency lock file. Chỉ nâng cấp khi đó là một biện pháp sửa đã được đánh giá, có kiểm soát phiên bản và được review.

terraform validate kiểm tra cấu hình về mặt cú pháp và tính nhất quán với schema đã cài. Nó không chứng minh credential có quyền thao tác trên cloud, mạng tới API hoạt động hay resource có thể được tạo thành công. Plan mới là bước cần thiết để quan sát các truy vấn và thay đổi Terraform dự định thực hiện với trạng thái từ xa.

## 4. Đọc thông báo lỗi và log theo thứ tự

Khi một lần chạy thất bại, hãy đọc từ thông báo đầu tiên có ý nghĩa đến các lỗi tiếp theo. Một lỗi gốc có thể tạo ra nhiều lỗi dây chuyền. Ví dụ, runner không phân giải được hostname của API có thể khiến nhiều data source và resource báo timeout. Sửa từng resource riêng lẻ trong trường hợp đó sẽ không giải quyết được nguyên nhân.

Một thông báo Terraform thường có các thành phần:

- **Resource address:** resource hoặc data source đang được xử lý.
- **Operation:** đọc, tạo, cập nhật, thay thế hoặc xóa.
- **Provider message:** mô tả từ provider hoặc API.
- **Error code/status:** mã lỗi, chẳng hạn 401, 403, 404, 409, 429 hoặc 5xx nếu API trả về HTTP.
- **Request ID:** mã để tìm sự kiện tương ứng trong log phía cloud hoặc dịch vụ.
- **Context:** thuộc tính hoặc biểu thức cấu hình liên quan; không phải lúc nào cũng là vị trí gây lỗi gốc.

Không suy ra nguyên nhân chỉ từ một mã HTTP. Ví dụ, 403 có thể là thiếu quyền, policy từ chối theo điều kiện, sai project/account, hoặc credential hợp lệ nhưng không được phép truy cập đúng tài nguyên. Hãy đối chiếu principal đang được dùng, scope, policy và request ID.

### Bật log Terraform khi cần thêm bằng chứng

Terraform CLI hỗ trợ biến môi trường TF_LOG để điều chỉnh mức log. Mức TRACE rất chi tiết và thường chỉ nên bật trong một lần tái hiện có kiểm soát. TF_LOG_PATH có thể chỉ định tệp nhận log.

Ví dụ trên Bash:

~~~bash
TF_LOG=DEBUG TF_LOG_PATH=terraform-debug.log terraform plan
~~~

Ví dụ trên PowerShell:

~~~powershell
$env:TF_LOG = "DEBUG"
$env:TF_LOG_PATH = "terraform-debug.log"
terraform plan
Remove-Item Env:TF_LOG
Remove-Item Env:TF_LOG_PATH
~~~

Hãy dùng mức log thấp nhất đủ để điều tra. Log TRACE có thể rất lớn và có thể chứa dữ liệu nhạy cảm, nội dung request hoặc chi tiết xác thực. Lưu tệp ở nơi hạn chế quyền, kiểm tra trước khi đính kèm ticket và xóa theo chính sách lưu trữ. Khi đã có bằng chứng, tắt log chi tiết để tránh ghi dư dữ liệu ở các lần chạy tiếp theo.

Log provider có thể cho biết request nào được gửi và phản hồi nào nhận được. Tuy nhiên, không phải provider nào cũng ghi đủ mọi chi tiết hoặc có cùng định dạng log. Nếu cần phân tích sâu, kết hợp log Terraform với audit log của nền tảng, request ID, log runner và thông tin từ đội vận hành dịch vụ.

## 5. Phân loại nguyên nhân gốc

Một cách hữu ích là nhóm lỗi theo lớp. Bảng dưới đây gợi ý câu hỏi cần kiểm tra và loại bằng chứng cần tìm.

| Nhóm nguyên nhân | Dấu hiệu thường gặp | Bằng chứng nên kiểm tra |
|---|---|---|
| Cấu hình HCL | Lỗi parse, kiểu, thuộc tính không hỗ trợ hoặc tham chiếu sai | Dòng cấu hình, schema provider, biến và output |
| Phiên bản provider/module | Schema khác, hành vi thay đổi, lỗi plugin hoặc checksum | required_providers, .terraform.lock.hcl, release note và phiên bản CLI |
| Xác thực | Credential thiếu, hết hạn hoặc sai account/project | Danh tính thực tế của runner, thời hạn token và log đăng nhập |
| Phân quyền | API trả 401/403 hoặc policy từ chối | Principal, role, scope, condition và audit log |
| Mạng và TLS | DNS lỗi, timeout, connection refused, chứng thư không tin cậy | DNS, route, proxy, firewall, endpoint, chứng thư và log runner |
| API và quota | 404, 409, 429, 5xx hoặc giới hạn tài nguyên | Request ID, trạng thái API, quota, rate limit và sự kiện dịch vụ |
| Phụ thuộc và readiness | Resource phụ thuộc chưa sẵn sàng, dịch vụ chưa mở cổng | Dependency graph, trạng thái máy, health endpoint và log khởi động |
| State và drift | Lock contention, object đã tồn tại, địa chỉ resource thay đổi | Backend, lock ID, state version, plan refresh và lịch sử thay đổi |
| Runner và công cụ ngoài | Shell thiếu, script lỗi, biến môi trường khác | Image runner, PATH, phiên bản CLI và log script |

### Đặt câu hỏi để tìm nguyên nhân gốc

Thay vì chỉ hỏi “dòng nào báo lỗi?”, hãy hỏi:

1. Lỗi đầu tiên xuất hiện ở thời điểm nào và sau thao tác nào?
2. Có thay đổi nào gần đây trong commit, provider, credential, policy, mạng hoặc nền tảng?
3. Lỗi xảy ra với một resource hay nhiều resource cùng lúc?
4. Có thể tái hiện bằng cùng workspace, cùng biến và cùng danh tính không?
5. API đã nhận yêu cầu chưa? Có request ID hoặc đối tượng đã được tạo không?
6. Trạng thái thực tế có khác state hoặc cấu hình mong muốn không?
7. Biện pháp nào sửa được nguyên nhân mà không mở rộng quyền hoặc thay thế thêm resource?

Một nguyên nhân gốc tốt giải thích được cả dấu hiệu chính lẫn các lỗi dây chuyền. Nếu giả thuyết chỉ giải thích một dòng lỗi nhưng không giải thích các sự kiện khác, cần tiếp tục điều tra.

## 6. Chọn biện pháp sửa theo nguyên nhân

Sửa lỗi cần hướng tới lớp gây ra lỗi. Không nên thay đổi nhiều biến, nâng cấp provider, mở rộng quyền và đổi cấu trúc resource cùng một lúc, vì sau đó rất khó xác định biện pháp nào thực sự giải quyết vấn đề.

### Lỗi HCL hoặc interface module

Kiểm tra tên thuộc tính, kiểu dữ liệu, biểu thức, biến bắt buộc và output. Nếu một module thay đổi interface, cập nhật nơi gọi module theo hợp đồng mới hoặc giữ tương thích ngược nếu có nhiều consumer. Sửa lỗi theo nguyên tắc thay đổi nhỏ, sau đó chạy fmt, validate và plan mới.

Không dùng giá trị mặc định tùy tiện chỉ để vượt qua lỗi biến bắt buộc. Giá trị đó có thể thay đổi kích thước máy, subnet, vùng triển khai hoặc quyền truy cập.

### Lỗi phiên bản provider

Đối chiếu phiên bản Terraform CLI, required_providers và .terraform.lock.hcl. Nếu lỗi do một phiên bản provider cụ thể, hãy kiểm tra release note, issue đã biết và schema của phiên bản dự kiến. Thực hiện nâng cấp hoặc hạ phiên bản trong một thay đổi riêng, review lock file và kiểm tra các resource bị ảnh hưởng.

Không xóa lock file như cách sửa lỗi chung. Lock file giúp nhóm dùng cùng dependency đã chọn; xóa nó có thể khiến provider được giải quyết sang phiên bản khác và tạo ra thay đổi ngoài phạm vi.

### Lỗi xác thực hoặc phân quyền

Xác định chính xác danh tính đang được runner sử dụng. Kiểm tra account, subscription, project, tenant hoặc role assumption; sau đó đối chiếu quyền tối thiểu cần cho thao tác cụ thể. Cấp quyền ở scope nhỏ nhất có thể và theo thời hạn phù hợp.

Không giải quyết lỗi 403 bằng cách cấp quyền quản trị toàn cục hoặc mở rộng quyền cho mọi pipeline. Nếu policy có điều kiện, hãy kiểm tra điều kiện resource, tag, vùng, network hoặc principal. Sau khi thay đổi policy, xác minh danh tính mới trong đúng môi trường pipeline trước khi tạo plan mới.

### Lỗi mạng, DNS hoặc TLS

Kiểm tra runner có phân giải đúng hostname và kết nối được tới endpoint cần thiết không. Đối chiếu proxy, route, firewall, private endpoint, DNS zone, chứng thư và thời gian hệ thống. Nếu endpoint chỉ truy cập từ mạng riêng, runner phải chạy trong mạng hoặc có đường kết nối được phê duyệt.

Không tắt xác minh TLS hoặc chuyển sang endpoint không an toàn để vượt qua lỗi. Sửa trust store, chứng thư, DNS hoặc cấu hình proxy theo đúng nguồn tin cậy.

### Lỗi quota, rate limit hoặc API tạm thời

Kiểm tra quota hiện tại, số lượng thao tác đồng thời, giới hạn request và trạng thái dịch vụ. Với lỗi 429 hoặc lỗi tạm thời, sử dụng retry/backoff theo khả năng của provider hoặc pipeline. Không tăng số lần retry vô hạn; cần giới hạn thời gian và ghi lại request ID.

Nếu API đã tạo resource nhưng phản hồi bị timeout, trước khi retry phải kiểm tra xem đối tượng đã tồn tại chưa. Tạo lại một cách mù quáng có thể gây trùng lặp hoặc xung đột tên.

### Lỗi phụ thuộc và readiness

Tham chiếu thuộc tính resource thường tạo dependency tự động. depends_on bổ sung thứ tự khi không có tham chiếu trực tiếp, nhưng thứ tự đó không bảo đảm dịch vụ đã sẵn sàng xử lý request.

Nếu thao tác tiếp theo cần máy hoặc API đã sẵn sàng, dùng health check, waiter hoặc cơ chế retry có giới hạn phù hợp với nền tảng. Tránh thêm sleep cố định mà không kiểm tra điều kiện; thời gian chờ ngắn có thể vẫn lỗi, còn thời gian chờ dài chỉ làm pipeline chậm.

### Lỗi runner hoặc script

Xác định shell, PATH, quyền file, thư mục làm việc, biến môi trường và phiên bản công cụ. Pin phiên bản CLI và công cụ phụ trợ trong runner image hoặc quy trình cài đặt. Chạy script trong môi trường tương đương CI và bảo đảm mã thoát phản ánh đúng kết quả.

Không đưa secret vào tham số command line hoặc log. Dùng secret store và cơ chế truyền bí mật được nền tảng CI hỗ trợ; chỉ cấp cho job cần sử dụng.

## 7. Xử lý state, drift và thao tác đã hoàn thành một phần

State là bản ghi Terraform dùng để liên kết địa chỉ resource trong cấu hình với đối tượng thực tế. Khi apply thất bại, không được mặc định rằng hạ tầng đã quay lại trạng thái trước đó. Provider có thể đã hoàn tất một số thao tác và Terraform có thể đã lưu state cho các phần đó.

### Kiểm tra trạng thái trước khi thử lại

Trước khi chạy apply lần nữa:

- Xác định resource nào đã tạo, cập nhật hoặc xóa thành công.
- Kiểm tra trạng thái thực tế qua API hoặc console của nền tảng.
- Đọc state bằng các lệnh chỉ đọc khi cần, chẳng hạn terraform state list hoặc terraform state show với đúng địa chỉ.
- Tạo plan mới để thấy Terraform đang nhận diện trạng thái hiện tại như thế nào.
- Xác minh các hành động bên ngoài do script hoặc pipeline phụ trợ đã hoàn thành đến đâu.

Không chỉnh sửa state thủ công hoặc xóa resource khỏi state chỉ để làm biến mất lỗi. Các thao tác state có thể làm Terraform mất liên kết với đối tượng thật và khiến lần apply sau tạo trùng hoặc bỏ sót quản lý.

### Khi resource đã tồn tại ngoài state

Nếu API báo đối tượng đã tồn tại, hãy xác định đối tượng đó có đúng là resource mà cấu hình đang mô tả không. Nếu đúng, xem xét import bằng import block hoặc lệnh terraform import theo quy trình của dự án. Sau import, kiểm tra state và tạo plan mới để cấu hình khớp với đối tượng thực tế.

Không xóa đối tượng đang chạy chỉ để Terraform có thể tạo lại, đặc biệt với dữ liệu lưu trữ, database, địa chỉ IP hoặc tài nguyên dùng chung. Import cần đúng resource address, đúng ID từ provider và đúng workspace.

### Khi có drift do thay đổi ngoài Terraform

Plan thông thường refresh trạng thái từ provider và có thể hiển thị thay đổi được thực hiện ngoài Terraform. Hãy quyết định thay đổi đó là:

- **Có chủ đích:** cập nhật cấu hình để mô tả trạng thái mới và quản lý nó lâu dài.
- **Không được phép:** lập kế hoạch đưa hạ tầng trở về trạng thái khai báo sau khi xác nhận tác động.
- **Cần tiếp tục giữ bên ngoài:** xác định ranh giới sở hữu rõ ràng và cân nhắc ignore_changes chỉ cho các thuộc tính được một hệ thống khác quản lý.

ignore_changes không phải công cụ xóa drift hoặc che lỗi tổng quát. Dùng nó mà không xác định owner sẽ khiến thay đổi ngoài ý muốn khó phát hiện hơn.

### Khi cần đồng bộ state với thay đổi ngoài ý muốn hoặc có chủ đích

terraform plan -refresh-only cho biết state sẽ thay đổi thế nào nếu cập nhật theo trạng thái thật mà provider đọc được. terraform apply -refresh-only có thể ghi nhận các thay đổi đó vào state mà không yêu cầu Terraform thay đổi hạ tầng từ plan refresh-only.

Chỉ dùng quy trình này khi đã xác nhận trạng thái thực tế là nguồn cần ghi nhận. Nó không tự cập nhật mã HCL để mô tả trạng thái mới. Nếu cấu hình vẫn khác thực tế, một plan thông thường tiếp theo có thể đề xuất thay đổi hạ tầng.

Không dùng -refresh=false như cách xử lý drift thông thường. Tắt refresh có thể làm plan bỏ qua khác biệt mới nhất giữa state và hạ tầng, khiến quyết định apply dựa trên thông tin cũ.

### State lock và force-unlock

Nếu Terraform báo không lấy được state lock, hãy kiểm tra lock ID, người sở hữu, thời điểm, pipeline và tiến trình đang chạy. Chờ hoặc phối hợp với job đang giữ khóa nếu nó vẫn hoạt động.

terraform force-unlock chỉ được cân nhắc khi đã xác minh tiến trình sở hữu khóa thực sự kết thúc và khóa còn sót lại. Dùng sai lock ID hoặc mở khóa khi apply khác vẫn chạy có thể cho phép hai tiến trình cùng ghi state và gây hỏng trạng thái quản lý. Không tự động force-unlock trong pipeline chỉ vì chờ khóa quá lâu.

## 8. Tạo plan mới sau khi sửa

Plan mới là bằng chứng cho biết cấu hình sau sửa sẽ dẫn Terraform tới những hành động nào. Để kết quả có thể so sánh và review, lần plan mới cần dùng đúng bối cảnh triển khai dự kiến.

### Giữ nhất quán đầu vào

Trước khi tạo plan, xác nhận:

- Đang ở đúng root module và workspace.
- Backend và state key đúng môi trường.
- Terraform CLI và provider version đúng theo dự án.
- Đã dùng đúng variable file và biến đầu vào.
- Credential trỏ tới đúng account/project/subscription và có quyền cần thiết.
- Các thay đổi cấu hình và script đã được lưu vào commit hoặc phiên bản có thể truy vết.
- Không còn một apply khác đang thay đổi cùng state.

Nếu một trong các điều kiện này khác với lần chạy ban đầu, ghi rõ trong biên bản sự cố. Không so sánh hai plan khác workspace hoặc khác biến như thể chúng là cùng một phép kiểm chứng.

### Tạo và lưu plan

Ví dụ một quy trình tạo plan có thể review:

~~~bash
terraform plan -var-file="env/prod.tfvars" -out="incident-fix.tfplan"
terraform show "incident-fix.tfplan"
~~~

Đọc toàn bộ plan, không chỉ phần summary. Kiểm tra:

- Resource nào được tạo, cập nhật, thay thế hoặc hủy.
- Có resource nào bị thay thế ngoài dự kiến không.
- Giá trị nào còn unknown cho đến apply và chúng ảnh hưởng tới resource nào.
- Thay đổi IAM, network, firewall, encryption, backup, database và storage có đúng mục tiêu không.
- Output hoặc thuộc tính nhạy cảm có thể lộ thông tin khi chia sẻ plan không.
- Plan có còn chứa nguyên nhân gây lỗi ban đầu không.

Plan file có thể chứa dữ liệu nhạy cảm dù đầu ra hiển thị đã che một số giá trị. Lưu nó trong vùng bảo vệ, giới hạn quyền đọc, đặt thời hạn lưu và không commit vào repository.

Nếu pipeline dùng terraform plan -detailed-exitcode, hãy diễn giải mã thoát đúng:

| Mã thoát | Ý nghĩa |
|---|---|
| 0 | Plan thành công và không có thay đổi được đề xuất |
| 1 | Có lỗi khi tạo plan |
| 2 | Plan thành công và có thay đổi được đề xuất |

Pipeline phải xử lý mã 2 như một plan có thay đổi cần review, không xem đó là lỗi kỹ thuật. Mã 0 cũng không chứng minh ứng dụng đang khỏe; nó chỉ nói Terraform không đề xuất thay đổi trong phạm vi plan đó.

### Không dùng plan cũ sau khi đã sửa

Nếu đã thay đổi HCL, provider version, biến đầu vào, credential, policy hoặc trạng thái hạ tầng sau khi tạo plan, hãy tạo plan mới. Một saved plan đại diện cho cấu hình và trạng thái tại thời điểm nó được tạo. Terraform có thể từ chối áp dụng plan cũ nếu state đã thay đổi; ngay cả khi một plan file còn dùng được về mặt kỹ thuật, nó không phản ánh biện pháp sửa mới nếu được tạo trước thay đổi đó.

Không dùng lại plan cũ để tiết kiệm thời gian sau một lần sửa. Tạo lại, review lại và lưu lại bằng chứng plan mới. Khi plan được review và phê duyệt, apply đúng plan file đã review nếu quy trình dự án sử dụng saved plan:

~~~bash
terraform apply "incident-fix.tfplan"
~~~

Không chạy apply chỉ vì lệnh plan kết thúc thành công. Plan có thể chứa hành động phá hủy hoặc thay thế hợp lệ về mặt kỹ thuật nhưng sai với mục tiêu vận hành.

### Tránh làm hẹp plan để che vấn đề

-target chỉ nên dùng trong một số tình huống khôi phục có lý do rõ ràng và hiểu được tác động lên dependency graph. Nó có thể bỏ qua thay đổi cần thiết ở nơi khác. Không dùng target như cách thường xuyên để khiến plan “xanh”.

-replace có thể yêu cầu Terraform thay thế một resource cụ thể. Chỉ dùng khi đã xác nhận cần thay resource đó, hiểu tác động downtime/data và có kế hoạch bảo vệ dữ liệu. Không dùng thay thế resource để xử lý lỗi quyền, DNS, quota hoặc credential.

## 9. Ví dụ điều tra: API từ chối tạo subnet

Một pipeline chạy terraform apply và nhận lỗi tương tự:

~~~text
Error: creating Subnet: API returned 403 Forbidden
Resource: module.network.example_subnet.private
Request ID: req-7f31...
~~~

Nhóm vận hành không nên lập tức thêm quyền quản trị cho service principal hoặc đổi subnet sang một vùng khác. Hãy đi theo chuỗi bằng chứng:

1. Ghi nhận commit, workspace, provider version, runner identity, thời điểm và request ID.
2. Xác minh lỗi xuất hiện trong apply khi gọi API tạo subnet, không phải do validate hoặc lỗi phân giải endpoint.
3. Kiểm tra audit log của cloud theo request ID để biết principal và policy nào đã từ chối.
4. Xác minh principal đang dùng có đúng subscription/project và role được gán ở đúng scope không.
5. Kiểm tra policy có điều kiện về vùng, CIDR, tag hoặc network parent hay không.
6. Chọn biện pháp sửa hẹp nhất: sửa scope/condition hoặc cấp đúng quyền cần cho thao tác tạo subnet.
7. Tạo plan mới trong cùng workspace và với cùng biến đầu vào. Xác nhận plan chỉ tạo subnet mong muốn và không thay thế network hiện hữu.
8. Review plan, apply theo quy trình và kiểm tra subnet qua API, route table, security rule cùng kết nối cần thiết.
9. Ghi request ID, policy đã sửa, plan mới, người review và kết quả kiểm chứng vào biên bản.

Nếu audit log cho thấy principal đúng quyền nhưng policy từ chối do CIDR không hợp lệ, việc cấp thêm quyền sẽ không giải quyết lỗi. Nguyên nhân gốc phải giải thích được phản hồi 403 trong bối cảnh API và policy thực tế; không nên dừng ở giả định đầu tiên.

## 10. Kiểm chứng sau apply

Apply thành công xác nhận Terraform hoàn tất các thao tác mà provider báo thành công. Nó không tự chứng minh mọi ứng dụng, kết nối hoặc luồng nghiệp vụ hoạt động bình thường.

Sau apply, kiểm chứng ở nhiều lớp:

| Lớp | Điều cần xác nhận | Ví dụ bằng chứng |
|---|---|---|
| Terraform | State liên kết đúng resource và không còn thay đổi ngoài dự kiến | Plan sau apply không đề xuất thay đổi ngoài dự kiến; state đọc đúng địa chỉ |
| Nền tảng | Resource tồn tại, thuộc tính và trạng thái đúng | API/console, instance status, subnet, route, firewall |
| Kết nối | DNS, route, TLS, cổng và danh tính hoạt động | Kiểm tra endpoint từ vị trí client phù hợp, log kết nối |
| Dịch vụ | Process, health endpoint và dependency sẵn sàng | Health check, system log, application log |
| Quan sát | Metric, log và alert phản ánh trạng thái mới | CPU, memory, latency, error rate, alert và dashboard |
| Nghiệp vụ | Luồng quan trọng hoạt động | Smoke test hoặc giao dịch kiểm thử có kiểm soát |

Nếu plan mới không còn thay đổi nhưng dịch vụ vẫn lỗi, chuyển điều tra sang lớp vận hành phù hợp. Không tiếp tục sửa Terraform khi nguyên nhân là lỗi ứng dụng, dữ liệu, DNS hoặc dịch vụ phụ thuộc mà Terraform không sở hữu.

Một plan sau apply có thể hữu ích để xác nhận không còn drift ngoài dự kiến. Tuy nhiên, plan không thay thế health check, và việc plan không có thay đổi không đồng nghĩa mọi resource đều có thể phục vụ lưu lượng.

## 11. Ghi lại sự cố để người khác có thể tiếp tục

Biên bản sự cố cần ngắn gọn nhưng đủ để tái hiện quyết định. Có thể dùng mẫu sau trong ticket hoặc hệ thống quản lý sự cố:

~~~text
Mã sự cố:
Thời điểm:
Môi trường / workspace:
Repository / commit:
Terraform CLI / provider:
Backend / state:
Lệnh và giai đoạn phát sinh:
Resource address:
Thông báo lỗi đã che bí mật:
Request ID / correlation ID:
Tác động đã xác nhận:
Nguyên nhân gốc:
Bằng chứng xác nhận nguyên nhân:
Biện pháp sửa:
Rủi ro và cách giảm thiểu:
Plan mới: mã lần chạy / vị trí lưu an toàn
Các thay đổi trong plan đã review:
Người review / thời điểm:
Apply: kết quả và mã lần chạy:
Kiểm chứng sau apply:
Việc còn lại / người phụ trách:
~~~

Phân biệt rõ ba điều trong biên bản:

- **Giả thuyết:** điều nhóm nghi ngờ trước khi có bằng chứng.
- **Nguyên nhân gốc:** điều được xác nhận bằng log, API, cấu hình hoặc trạng thái.
- **Biện pháp sửa:** thay đổi cụ thể được thực hiện để loại bỏ nguyên nhân hoặc giảm tác động.

Không ghi “đã sửa” chỉ vì lần chạy sau không còn báo cùng lỗi. Hãy ghi plan mới đã đề xuất gì, apply đã hoàn thành ra sao và lớp nào đã được kiểm chứng.

## 12. Những cách xử lý dễ làm sự cố nghiêm trọng hơn

| Cách xử lý | Vì sao rủi ro | Cách làm phù hợp hơn |
|---|---|---|
| Chạy apply lặp lại mà không kiểm tra trạng thái | Có thể tạo trùng hoặc lặp hành động đã hoàn thành một phần | Kiểm tra API, state và plan mới trước khi retry |
| Cấp quyền quản trị toàn cục để sửa 403 | Mở rộng quyền quá mức và che nguyên nhân policy/scope | Xác minh principal, scope và policy; cấp quyền tối thiểu |
| Xóa lock file hoặc force-unlock ngay | Có thể cho phép hai apply ghi cùng state | Xác minh tiến trình sở hữu lock và chỉ xử lý lock mồ côi |
| Xóa state entry để làm mất lỗi | Terraform có thể quên đối tượng vẫn tồn tại | Import hoặc sửa địa chỉ state theo quy trình được review |
| Xóa lock file provider | Có thể đổi phiên bản provider ngoài dự kiến | Sửa version constraint có chủ đích và cập nhật lock file có kiểm soát |
| Dùng -refresh=false để plan không còn drift | Plan có thể dựa trên trạng thái cũ | Điều tra khác biệt và quyết định đồng bộ state hoặc sửa hạ tầng |
| Dùng -target để bỏ qua resource gây lỗi | Có thể bỏ sót dependency và thay đổi liên quan | Sửa nguyên nhân gốc; chỉ dùng target trong kế hoạch khôi phục có review |
| Dùng -replace khi lỗi không liên quan resource | Có thể gây downtime hoặc mất dữ liệu | Sửa đúng lớp gây lỗi; chỉ thay resource khi có lý do và kế hoạch |
| Tắt TLS verification hoặc ghi secret vào log | Tạo rủi ro bảo mật mới | Sửa trust chain và dùng secret store |
| Xem apply thành công là kết thúc | Ứng dụng có thể vẫn chưa sẵn sàng | Kiểm tra health, metric, log và smoke test |

## 13. Bài tập vận dụng

### Bài tập 1: Phân loại lỗi

Một pipeline có ba dấu hiệu:

- terraform plan báo timeout khi đọc data source của cloud.
- Một số resource trong plan hiển thị giá trị unknown.
- Audit log không ghi nhận request tạo resource.

Hãy xác định giai đoạn và nhóm nguyên nhân có khả năng nhất. Liệt kê bằng chứng cần thu thập trước khi sửa.

Gợi ý: bắt đầu từ DNS, route, proxy, endpoint, TLS và khả năng kết nối của runner tới API. Giá trị unknown có thể là hệ quả của việc data source không đọc được; không nên sửa từng resource phụ thuộc trước khi xác minh kết nối.

### Bài tập 2: Apply thất bại giữa chừng

Một apply tạo được hai máy ảo, tạo subnet thành công nhưng thất bại khi gán một policy. Pipeline bị hủy ngay sau đó. Hãy mô tả các bước xác minh trước khi chạy lại: kiểm tra trạng thái máy và subnet, state checkpoint, policy đã được tạo hay chưa, lock còn tồn tại không, và plan mới sẽ đề xuất những gì.

Gợi ý: không giả định Terraform rollback toàn bộ. Đối chiếu API với state và tạo plan mới trong đúng workspace. Nếu policy đã tồn tại ngoài state, đánh giá import hoặc sửa liên kết theo quy trình thay vì xóa policy ngay.

### Bài tập 3: Đọc plan sau khi sửa quyền

Ban đầu API từ chối tạo một security rule do thiếu quyền. Sau khi cấp quyền đúng scope, plan mới đề xuất tạo rule và thay thế một security group hiện có.

Hãy quyết định có nên apply không. Nêu bằng chứng cần xem để xác định thay thế đó có liên quan đến thay đổi quyền hay là thay đổi ngoài dự kiến từ cấu hình/provider/state.

Gợi ý: không apply chỉ vì lỗi 403 đã hết. Kiểm tra thuộc tính replacement, resource address, provider version, diff chi tiết và tác động tới lưu lượng. Nếu thay thế không thuộc mục tiêu sửa, tiếp tục điều tra trước khi phê duyệt.

## 14. Tự kiểm tra

**Câu 1.** Sau khi sửa cấu hình hoặc quyền truy cập, bước nào xác nhận Terraform sẽ thực hiện những thay đổi nào?

- A. Chạy lại apply với plan cũ.
- B. Tạo và review một plan mới trong đúng workspace và với đúng đầu vào.
- C. Xóa state để Terraform bắt đầu lại.
- D. Bật TRACE cho mọi pipeline.

Đáp án: B. Plan mới phản ánh cấu hình, đầu vào và trạng thái hiện tại sau khi sửa. Nó phải được review trước apply.

**Câu 2.** Một apply thất bại sau khi đã tạo một số resource. Cần giả định điều gì?

- A. Terraform luôn rollback toàn bộ thay đổi.
- B. Mọi resource đều đã được tạo thành công.
- C. Một phần thao tác có thể đã hoàn tất; cần đối chiếu trạng thái thực tế và state.
- D. Có thể chạy apply lặp lại mà không cần kiểm tra.

Đáp án: C. Apply không phải giao dịch nguyên tử trên toàn bộ hạ tầng. Kiểm tra API, state và plan mới trước khi retry.

**Câu 3.** Khi nào nên dùng terraform apply -refresh-only?

- A. Khi muốn tạo lại toàn bộ resource.
- B. Khi đã xác nhận thay đổi ngoài Terraform là trạng thái cần ghi nhận vào state.
- C. Khi muốn bỏ qua mọi lỗi provider.
- D. Khi muốn sửa HCL tự động.

Đáp án: B. Refresh-only cập nhật state theo trạng thái đọc được từ provider; nó không tự sửa cấu hình HCL hoặc thay đổi hạ tầng để khớp cấu hình.

**Câu 4.** Vì sao không nên force-unlock ngay khi gặp lỗi state lock?

- A. Vì lệnh này luôn xóa state.
- B. Vì có thể vẫn còn một tiến trình apply đang hoạt động và ghi state.
- C. Vì Terraform không hỗ trợ remote backend.
- D. Vì mọi lock đều tự hết hạn sau vài giây.

Đáp án: B. Chỉ xử lý khóa mồ côi sau khi xác minh tiến trình sở hữu khóa đã kết thúc; mở khóa khi apply vẫn chạy có thể gây ghi state đồng thời.

**Câu 5.** Plan không còn thay đổi sau apply nhưng health check ứng dụng vẫn thất bại. Cách hiểu nào đúng?

- A. Plan đã chứng minh ứng dụng hoạt động.
- B. Cần tiếp tục điều tra ở lớp dịch vụ, mạng hoặc phụ thuộc mà Terraform không trực tiếp xác minh.
- C. Phải chạy terraform apply liên tục.
- D. Nên dùng -refresh=false.

Đáp án: B. Plan phản ánh thay đổi hạ tầng Terraform quản lý; sức khỏe ứng dụng cần được kiểm tra bằng log, metric, health endpoint và smoke test.

## Kết luận

Một quy trình xử lý sự cố Terraform đáng tin cậy phải nối được bằng chứng ban đầu với nguyên nhân gốc, biện pháp sửa và kết quả kiểm chứng. Hãy ghi nhận bối cảnh trước khi retry, xác định lỗi thuộc lớp nào, kiểm tra trạng thái thực tế nếu apply đã chạy một phần, rồi sửa đúng nguyên nhân với phạm vi nhỏ nhất. Sau sửa, tạo một plan mới trong đúng workspace và với đúng đầu vào, review mọi thay đổi trước apply, sau đó kiểm chứng cả hạ tầng lẫn dịch vụ. Plan mới xác nhận hành động Terraform dự kiến; log, metric và health check xác nhận hệ thống đang vận hành như mong đợi.
