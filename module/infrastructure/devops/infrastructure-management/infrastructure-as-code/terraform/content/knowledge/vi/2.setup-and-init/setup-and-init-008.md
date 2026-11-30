# Hủy tài nguyên thực hành và xác minh không còn tài nguyên tính phí

## 1. Vì sao cần dọn dẹp hạ tầng sau khi thực hành?

Khi học Terraform, ta thường tạo máy ảo, mạng, ổ đĩa, cơ sở dữ liệu, vùng lưu trữ hoặc các dịch vụ đám mây để quan sát vòng đời tài nguyên. Những tài nguyên này có thể tiếp tục phát sinh chi phí sau khi bài thực hành kết thúc. Một máy ảo đã dừng vẫn có thể đi kèm ổ đĩa tính phí; địa chỉ IP, NAT gateway, cân bằng tải, bản sao lưu và dữ liệu lưu trữ cũng có thể bị tính phí độc lập.

Vì vậy, hoàn thành một bài Terraform cần bao gồm cả việc hủy tài nguyên và kiểm tra kết quả. Mục tiêu là xác nhận những tài nguyên do bài thực hành tạo ra đã được thu hồi, các tài nguyên phụ thuộc có thể phát sinh chi phí đã được kiểm tra, và không còn cấu hình hoặc thao tác nào vô tình tạo lại chúng.

Terraform hỗ trợ việc dọn dẹp bằng cách lập kế hoạch hủy và thực thi kế hoạch đó theo đồ thị phụ thuộc. Tuy nhiên, kết quả `terraform destroy` chỉ bao phủ các tài nguyên mà state hiện tại quản lý trong cấu hình gốc và workspace đang chọn. Muốn xác minh không còn chi phí, cần kết hợp kiểm tra state, bảng điều khiển của nhà cung cấp và dữ liệu thanh toán.

## 2. Terraform hủy những gì?

`terraform destroy` yêu cầu Terraform hủy các resource instance được quản lý bởi state hiện tại. Terraform đọc state, làm mới thông tin tài nguyên qua provider khi có thể, tính toán kế hoạch xóa và thực hiện các thao tác theo thứ tự phù hợp. Những tài nguyên phụ thuộc thường được gỡ trước tài nguyên mà chúng phụ thuộc vào. Ví dụ, một máy ảo có thể được xóa trước khi mạng hoặc nhóm bảo mật liên quan bị xóa.

Phạm vi của lệnh phụ thuộc vào một số yếu tố:

- **Thư mục cấu hình gốc:** Terraform chỉ xử lý cấu hình và state của thư mục đang làm việc. Một dự án có nhiều thư mục root module độc lập cần được kiểm tra và dọn dẹp riêng.
- **Backend và workspace:** state được chọn từ backend và workspace hiện tại. Hủy ở workspace thử nghiệm không tự động hủy tài nguyên trong workspace khác.
- **Resource trong state:** tài nguyên được khai báo và quản lý bởi Terraform, bao gồm tài nguyên đã import vào state, có thể được đưa vào kế hoạch hủy.
- **Data source:** data source chỉ đọc thông tin của đối tượng bên ngoài. Terraform không hủy đối tượng được truy vấn bằng data source.
- **Tài nguyên ngoài phạm vi state:** tài nguyên tạo thủ công trên giao diện nhà cung cấp, được quản lý bởi state khác hoặc đã bị đưa ra khỏi state bằng `terraform state rm` không nằm trong kế hoạch hủy của state hiện tại.

Do đó, một lần `terraform destroy` thành công không chứng minh toàn bộ tài khoản hoặc dự án đám mây đã hết tài nguyên tính phí. Ta phải biết chính xác bài thực hành đã dùng tài khoản, vùng, workspace và các thư mục cấu hình nào.

## 3. Chuẩn bị trước khi hủy

Trước khi thực hiện, hãy xác định đúng môi trường thực hành và chắc chắn rằng nó không phải môi trường dùng chung hoặc sản xuất. Việc chọn nhầm tài khoản, subscription, project, region hay workspace có thể dẫn đến xóa nhầm tài nguyên.

Trong đúng thư mục cấu hình đã dùng để tạo hạ tầng, khởi tạo backend và kiểm tra workspace:

```bash
terraform init
terraform workspace show
terraform workspace list
terraform state list
```

`terraform workspace show` cho biết workspace đang hoạt động. `terraform workspace list` liệt kê các workspace có trong cấu hình hiện tại; dấu `*` đánh dấu workspace đang chọn. Nếu cần dọn một workspace khác, phải chọn đúng workspace bằng `terraform workspace select <ten-workspace>` rồi kiểm tra lại trước khi lập kế hoạch.

`terraform state list` liệt kê các địa chỉ được ghi nhận trong state, giúp đối chiếu với tài nguyên đã tạo trong bài. Hãy nhận diện cả tài nguyên nằm trong module, ví dụ `module.network.aws_vpc.main`, và các tài nguyên được khai báo trực tiếp ở root module. Địa chỉ có thành phần `data` đại diện cho data source; đó là tham chiếu đọc dữ liệu, không phải resource instance do Terraform tạo để hủy.

Trước khi xóa, cần rà soát:

- Đúng tài khoản hoặc project, subscription, region và workspace đang chứa tài nguyên thực hành.
- Các tài nguyên trong state có thuộc bài thực hành và có thể xóa hay không.
- Có dữ liệu cần giữ lại hay không, ví dụ cơ sở dữ liệu, tệp lưu trữ, snapshot hoặc bản sao lưu.
- Có tài nguyên dùng chung với bài học hoặc hệ thống khác hay không, như mạng, subnet, DNS, khóa mã hóa hoặc nhóm bảo mật.
- Có chính sách bảo vệ, deletion protection, retention hoặc `lifecycle { prevent_destroy = true }` đang ngăn việc xóa hay không.
- State backend vẫn truy cập được và có quyền khóa phù hợp để tránh hai tiến trình cùng thao tác.

Nếu cần giữ dữ liệu, hãy sao lưu và xác minh có thể khôi phục trước khi hủy. Không chạy lệnh xóa chỉ để làm cho state trống khi chưa hiểu tác động đến dữ liệu và tài nguyên dùng chung.

## 4. Lập kế hoạch hủy và xem xét tác động

Nên tạo một kế hoạch hủy riêng để có thể kiểm tra toàn bộ thay đổi trước khi thực thi:

```bash
terraform plan -destroy -out=destroy.tfplan
```

Lệnh trên chỉ lập kế hoạch. Nó chưa xóa tài nguyên. Mở kế hoạch đã lưu để xem các thao tác cụ thể:

```bash
terraform show destroy.tfplan
```

Trong kết quả, hãy kiểm tra tên và địa chỉ từng resource, loại thao tác xóa, các phụ thuộc và thông báo cảnh báo. Dòng tổng kết có thể có dạng:

```text
Plan: 0 to add, 0 to change, 5 to destroy.
```

Con số chỉ là ví dụ. Hãy đối chiếu số lượng và danh sách thực tế với những gì bài thực hành đã tạo. Đặc biệt chú ý máy chủ, cơ sở dữ liệu, ổ đĩa, snapshot, địa chỉ IP, NAT gateway, load balancer và tài nguyên lưu trữ. Nếu kế hoạch đề xuất xóa tài nguyên dùng chung hoặc dữ liệu cần giữ, dừng lại để điều chỉnh phạm vi và đánh giá lại.

Nếu kế hoạch báo không có thay đổi cần hủy, điều đó chỉ cho biết state đang chọn không có resource instance cần xóa theo kế hoạch hiện tại. Vẫn phải kiểm tra các tài nguyên được tạo ngoài Terraform, các workspace khác và bảng điều khiển của nhà cung cấp.

Tệp kế hoạch có thể chứa giá trị nhạy cảm. Chỉ lưu nó trong khu vực được bảo vệ, giới hạn người truy cập và xóa theo chính sách lưu giữ artifact sau khi hoàn tất công việc.

## 5. Thực thi việc hủy

Có hai cách phổ biến để thực hiện kế hoạch hủy.

**Cách 1: dùng lệnh `terraform destroy` có xác nhận.**

```bash
terraform destroy
```

Terraform tạo kế hoạch hủy rồi hiển thị các thay đổi để người vận hành xem xét. Chỉ nhập xác nhận khi đã kiểm tra đúng môi trường và đồng ý xóa toàn bộ tài nguyên thuộc state hiện tại.

**Cách 2: áp dụng tệp kế hoạch đã xem xét.**

```bash
terraform apply destroy.tfplan
```

Lệnh này áp dụng đúng kế hoạch đã lưu. Đây là cách phù hợp khi quy trình yêu cầu người khác xem xét kế hoạch trước khi triển khai hoặc khi CI/CD cần tách bước lập kế hoạch và bước phê duyệt. Nếu state hoặc môi trường thay đổi khiến kế hoạch không còn hợp lệ, Terraform có thể từ chối áp dụng; khi đó cần lập kế hoạch mới và xem xét lại.

`terraform destroy` tương đương với quy trình `terraform apply -destroy`. Không nên dùng `-auto-approve` trong thực hành ban đầu vì tùy chọn này bỏ qua bước xác nhận tương tác. Trong CI/CD, nếu dùng phê duyệt tự động, phải có cơ chế bảo vệ môi trường, phân quyền và kiểm tra kế hoạch tương ứng.

Terraform tự sắp xếp thứ tự hủy theo đồ thị phụ thuộc. Thông thường, tài nguyên phụ thuộc được xóa trước tài nguyên nền tảng mà chúng tham chiếu. Nếu thao tác bị lỗi, đọc thông báo từ provider để xác định nguyên nhân, chẳng hạn tài nguyên còn dữ liệu, đang được sử dụng, có chính sách bảo vệ hoặc chưa hoàn tất thao tác xóa trước đó. Khắc phục nguyên nhân rồi lập kế hoạch mới; không tự ý xóa state để bỏ qua lỗi.

## 6. Xác minh state sau khi hủy

Sau khi lệnh hoàn tất, kiểm tra lại state trong cùng thư mục, backend và workspace:

```bash
terraform state list
terraform plan -destroy
```

Đối chiếu danh sách sau khi hủy với danh sách trước khi hủy. Các resource instance được quản lý và đã xóa thành công không còn được ghi nhận như tài nguyên đang tồn tại trong state. Tùy cấu hình, state vẫn có thể chứa dữ liệu về data source hoặc output; sự tồn tại của tệp state không có nghĩa tài nguyên tính phí vẫn còn.

Kế hoạch `terraform plan -destroy` sau khi hủy giúp kiểm tra xem state hiện tại còn resource instance nào mà Terraform dự định xóa hay không. Nếu không còn thao tác hủy, có thể xem là các resource do state này quản lý đã được dọn theo kế hoạch. Đây vẫn chưa phải bằng chứng về những tài nguyên nằm ngoài state.

Không chạy `terraform plan` thông thường chỉ để xác minh việc hủy trong khi các khối `resource` vẫn còn trong cấu hình. Một kế hoạch thông thường sẽ so sánh cấu hình mong muốn với state và có thể đề xuất tạo lại những tài nguyên vừa bị xóa. Điều đó không có nghĩa lệnh destroy thất bại; đó là hành vi phù hợp với cấu hình vẫn mô tả các tài nguyên cần tồn tại.

Không dùng `terraform state rm` như một cách hủy tài nguyên. Lệnh này chỉ xóa ánh xạ khỏi state, không gọi provider để xóa đối tượng trên nền tảng. Nếu dùng nhầm, tài nguyên có thể vẫn tồn tại và tiếp tục phát sinh chi phí nhưng Terraform không còn quản lý nó.

## 7. Kiểm tra trực tiếp trên nền tảng đám mây

Sau khi kiểm tra state, đăng nhập vào đúng tài khoản hoặc project của bài thực hành và kiểm tra inventory của nhà cung cấp. Chọn đúng region, đồng thời kiểm tra các dịch vụ toàn cục hoặc dịch vụ không gắn với region nếu nền tảng có hỗ trợ.

Với một bài thực hành trên AWS, các nhóm tài nguyên nên kiểm tra có thể gồm:

| Nhóm tài nguyên | Ví dụ cần kiểm tra | Lý do cần chú ý |
| --- | --- | --- |
| Máy tính | EC2 instance, Auto Scaling group, ECS task, EKS node | Máy chủ hoặc workload có thể tiếp tục chạy và phát sinh phí |
| Lưu trữ khối | EBS volume, snapshot, AMI liên quan | Ổ đĩa và snapshot có thể tính phí dù máy ảo đã dừng hoặc bị xóa |
| Mạng | NAT Gateway, Elastic IP, load balancer, endpoint | Một số thành phần mạng có phí theo thời gian hoặc lưu lượng |
| Cơ sở dữ liệu | RDS instance, cluster, bản sao lưu, snapshot | Dữ liệu, bản sao lưu và tài nguyên cơ sở dữ liệu có vòng đời riêng |
| Lưu trữ đối tượng | S3 bucket, object version, multipart upload còn dang dở | Dung lượng và một số thao tác lưu trữ có thể tiếp tục tính phí |
| Giám sát và triển khai | Log group, log stream, image registry, artifact | Log, image và artifact tồn tại lâu dài có thể chiếm dung lượng |
| Dịch vụ toàn cục | DNS zone, domain, khóa hoặc dịch vụ quản lý khác | Có dịch vụ không nằm trong danh sách tài nguyên của region đang xem |

Danh sách này là gợi ý kiểm tra, không phải danh mục đầy đủ cho mọi tài khoản. Với Azure, kiểm tra Resource groups, Disks, Public IP, NAT Gateway, Load Balancer, snapshots, managed database và các dịch vụ lưu trữ. Với Google Cloud, kiểm tra VM instances, persistent disks, snapshots, static external IP, load balancer, Cloud SQL, buckets, images và các dịch vụ đang hoạt động. Tên và vị trí của từng mục phụ thuộc nền tảng cũng như loại dịch vụ.

Hãy đối chiếu từng tài nguyên còn tồn tại với cấu hình và lịch sử bài thực hành. Một số thao tác xóa diễn ra bất đồng bộ nên tài nguyên có thể ở trạng thái `deleting` trong một khoảng thời gian. Chờ đến khi nhà cung cấp xác nhận đã xóa hoặc chuyển sang trạng thái không còn tính phí rồi mới kết luận.

## 8. Xác minh chi phí và các khoản phí còn lại

Mở công cụ quản lý chi phí hoặc hóa đơn của nhà cung cấp, lọc theo tài khoản, project, subscription, region, dịch vụ, thẻ hoặc khoảng thời gian phù hợp. Nếu bài thực hành dùng thẻ như `Environment=Practice` hoặc `ManagedBy=Terraform`, có thể dùng chúng để hỗ trợ truy vết. Không phải mọi tài nguyên đều có thẻ, vì vậy cần kết hợp bộ lọc theo dịch vụ và inventory.

Đọc báo cáo chi phí theo từng dịch vụ để tìm mức sử dụng còn phát sinh sau thời điểm hủy. Dữ liệu thanh toán thường có độ trễ tổng hợp; hóa đơn cũng có thể ghi nhận phần sử dụng đã phát sinh trước khi tài nguyên được xóa. Vì vậy, một dòng chi phí mới xuất hiện sau thời điểm destroy không nhất thiết có nghĩa tài nguyên vẫn đang chạy. Cần xem khoảng thời gian sử dụng, loại phí và trạng thái tài nguyên để phân biệt.

Một số khoản có thể tiếp tục xuất hiện dù tài nguyên chính đã bị xóa:

- Phí lưu trữ cho snapshot, backup, object version, log hoặc image còn giữ lại.
- Phí địa chỉ IP, NAT, load balancer hoặc endpoint độc lập chưa được thu hồi.
- Phí sử dụng đã phát sinh trước thời điểm xóa nhưng được tổng hợp hoặc xuất hóa đơn sau đó.
- Cam kết sử dụng, gói hỗ trợ, giấy phép, tên miền hoặc dịch vụ đăng ký có chu kỳ riêng, không được hủy cùng resource trong Terraform.

Nếu phát hiện khoản phí bất thường, lần theo tên dịch vụ, region, resource ID, thẻ và khoảng thời gian sử dụng. Kiểm tra xem tài nguyên có thuộc một workspace hoặc cấu hình Terraform khác hay được tạo thủ công hay không. Nếu chưa xác định được nguồn gốc, cần lưu lại mã định danh và thông tin thanh toán để tiếp tục điều tra qua công cụ hỗ trợ của nhà cung cấp.

Chỉ có thể kết luận rằng tài nguyên thực hành đã được dọn khi state và inventory xác nhận không còn tài nguyên thuộc phạm vi bài học, đồng thời báo cáo chi phí không cho thấy mức sử dụng mới từ những tài nguyên đó sau thời gian tổng hợp phù hợp. `terraform destroy` đơn lẻ không thể bảo đảm tài khoản không còn bất kỳ khoản phí nào.

## 9. Dọn dẹp nhiều workspace và nhiều cấu hình

Một module thực hành có thể tạo hạ tầng trong nhiều workspace, nhiều thư mục root module hoặc nhiều tài khoản. Lệnh destroy chỉ tác động đến workspace và backend đang được chọn. Vì vậy, cần lập danh sách môi trường đã dùng và lặp lại quy trình kiểm tra, lập kế hoạch, hủy và xác minh cho từng môi trường được phép dọn.

Ví dụ, nếu có các workspace `dev` và `test`, việc hủy ở `dev` không tự động tác động đến `test`. Có thể chuyển sang workspace cần dọn như sau:

```bash
terraform workspace select test
terraform workspace show
terraform state list
terraform plan -destroy -out=destroy-test.tfplan
terraform show destroy-test.tfplan
terraform apply destroy-test.tfplan
```

Chỉ chạy chuỗi lệnh này sau khi xác minh `test` thực sự là môi trường thực hành được phép xóa. Với mỗi root module độc lập, phải vào đúng thư mục, khởi tạo đúng backend và kiểm tra state tương ứng. Không giả định một lần destroy ở thư mục gốc sẽ xóa các tài nguyên do một state độc lập khác quản lý.

Sau khi tất cả môi trường thực hành được dọn, kiểm tra lại danh sách workspace và cấu hình đã sử dụng. Không xóa workspace hoặc backend chỉ để làm sạch danh sách trước khi đã xác minh state và tài nguyên trong đó. Workspace và backend có thể là nơi lưu dấu vết cần thiết để điều tra hoặc khôi phục.

## 10. Giữ state và xử lý tệp sau khi hoàn tất

Sau khi hủy tài nguyên, state backend vẫn có giá trị kiểm toán: nó giúp xác nhận những gì Terraform đã quản lý và lưu lại thông tin cần thiết cho quy trình vận hành. Không xóa backend hoặc tệp state ngay sau destroy. Nếu state được lưu từ xa, hãy giữ quyền truy cập, lịch sử phiên bản và bản sao lưu theo chính sách của nhóm.

Nếu bài thực hành dùng backend từ xa có tính phí, bản thân backend hoặc kho lưu trữ state cũng có thể phát sinh chi phí. Chỉ dọn backend khi đã xác nhận không còn workspace, state hay dự án nào cần dùng nó, đã sao lưu thông tin cần thiết và được phép thu hồi dịch vụ đó. Đây là một quyết định vòng đời riêng, không phải bước mặc định của `terraform destroy`.

Các tệp kế hoạch như `destroy.tfplan`, log có chứa thông tin nhạy cảm và thông tin xác thực tạm thời cần được xử lý theo chính sách bảo mật. Không commit state, plan hoặc bí mật vào kho mã nguồn. Nếu cần giữ bằng chứng thực hành, lưu kết quả plan, trạng thái xác minh và thời điểm kiểm tra trong nơi được kiểm soát quyền truy cập.

## 11. Lỗi thường gặp khi dọn dẹp

| Tình huống | Nguyên nhân thường gặp | Cách xử lý |
| --- | --- | --- |
| Destroy báo không có thay đổi nhưng vẫn thấy tài nguyên trên cloud | Đang dùng sai workspace, backend, tài khoản hoặc tài nguyên được tạo ngoài Terraform | Kiểm tra identity, region, workspace và inventory của nhà cung cấp |
| Một resource không thể bị xóa | Có deletion protection, `prevent_destroy`, dữ liệu chưa được dọn hoặc resource đang được dịch vụ khác sử dụng | Đọc lỗi provider, đánh giá phụ thuộc và chính sách dữ liệu, rồi điều chỉnh có chủ đích |
| Bucket hoặc kho lưu trữ không xóa được | Vẫn còn object, phiên bản hoặc dữ liệu multipart | Kiểm tra cơ chế lưu trữ và dọn dữ liệu theo chính sách trước khi thử lại |
| State vẫn còn địa chỉ sau destroy | Có thể còn resource instance, data source hoặc thông tin state cần kiểm tra | Phân loại địa chỉ và xác minh resource thực tế trên nền tảng |
| Chi phí vẫn xuất hiện sau khi xóa | Có tài nguyên phụ trợ, khoản sử dụng trước đó hoặc độ trễ báo cáo | Tra cứu theo dịch vụ, resource ID và khoảng thời gian trong báo cáo chi phí |
| Terraform đề xuất tạo lại tài nguyên | Đã chạy `terraform plan` thông thường trong khi cấu hình vẫn khai báo resource | Không apply kế hoạch tạo lại; dùng `plan -destroy` để kiểm tra trạng thái dọn dẹp |

Tránh các cách xử lý làm mất khả năng quản lý. Đặc biệt, `terraform state rm` không hủy tài nguyên; `-target` chỉ tác động đến một phần đồ thị và có thể để lại tài nguyên phụ thuộc; `-auto-approve` bỏ qua bước xác nhận. Chỉ dùng các tùy chọn này khi có lý do kỹ thuật cụ thể, hiểu rõ hệ quả và tuân theo quy trình của nhóm.

## 12. Ví dụ quy trình hoàn tất một bài thực hành

Giả sử bài thực hành đã tạo một mạng ảo, subnet, nhóm bảo mật, máy ảo và ổ đĩa lưu trữ. Khi kết thúc, người học cần thực hiện theo thứ tự:

1. Mở đúng thư mục Terraform và xác nhận backend, tài khoản, region cùng workspace thực hành.
2. Chạy `terraform state list` để ghi nhận các resource instance do bài học quản lý.
3. Kiểm tra dữ liệu trên ổ đĩa, máy ảo và những dịch vụ có liên quan; sao lưu dữ liệu cần giữ.
4. Chạy `terraform plan -destroy -out=destroy.tfplan`, sau đó dùng `terraform show destroy.tfplan` để đọc từng thao tác.
5. Xác nhận kế hoạch chỉ xóa tài nguyên thực hành rồi chạy `terraform apply destroy.tfplan`.
6. Chạy lại `terraform state list` và `terraform plan -destroy` để kiểm tra các resource instance được quản lý đã được thu hồi.
7. Mở bảng điều khiển cloud, kiểm tra máy ảo, ổ đĩa, snapshot, IP công cộng, NAT, load balancer và những dịch vụ đã tạo trong bài.
8. Mở báo cáo chi phí, lọc theo dịch vụ và thời gian để tìm mức sử dụng còn lại; chờ dữ liệu cập nhật nếu báo cáo chưa phản ánh thời điểm xóa.
9. Lưu bằng chứng xác minh theo quy trình lớp học, xử lý tệp plan và thông tin nhạy cảm, rồi kết thúc phiên thực hành.

Kết quả hoàn tất cần chỉ ra được môi trường nào đã được dọn, state nào đã được kiểm tra, tài nguyên nào đã được xác minh trên nền tảng và báo cáo chi phí được xem vào thời điểm nào. Nếu còn tài nguyên hoặc khoản phí chưa giải thích được, ghi nhận rõ mã định danh và tiếp tục điều tra thay vì đánh dấu đã sạch.

## 13. Danh sách kiểm tra trước khi kết thúc

- [ ] Đã xác nhận đúng tài khoản, project hoặc subscription, region, backend và workspace.
- [ ] Đã rà soát tài nguyên trong state và xác định dữ liệu cần giữ.
- [ ] Đã tạo và đọc kỹ kế hoạch `terraform plan -destroy`.
- [ ] Đã thực thi kế hoạch hủy sau khi xác nhận phạm vi.
- [ ] Đã kiểm tra lại state trong đúng backend và workspace.
- [ ] Đã kiểm tra inventory trên nền tảng, gồm cả tài nguyên phụ trợ và dịch vụ toàn cục.
- [ ] Đã xem báo cáo chi phí và tính đến độ trễ tổng hợp dữ liệu.
- [ ] Đã xử lý an toàn tệp plan, log và thông tin xác thực tạm thời.
- [ ] Đã giữ state/backend cần thiết cho kiểm toán và khôi phục.

## 14. Kết luận

Hủy tài nguyên thực hành là một phần của vòng đời quản lý hạ tầng bằng Terraform. Người vận hành cần xác định đúng state và workspace, xem xét kế hoạch hủy, thực thi có xác nhận, kiểm tra state sau khi hủy và đối chiếu trực tiếp với inventory của nhà cung cấp. Báo cáo chi phí giúp phát hiện những tài nguyên phụ trợ hoặc khoản sử dụng còn lại mà state không thể phản ánh đầy đủ.

Khi kết hợp các bước này, người học có thể kết thúc bài thực hành một cách có kiểm soát, giảm nguy cơ phát sinh chi phí ngoài dự kiến và giữ lại bằng chứng cần thiết để giải thích trạng thái hạ tầng sau khi dọn dẹp.
