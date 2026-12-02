# Tạo mới trước khi xóa cũ và giới hạn tên, hạn mức, chi phí

Khi thay đổi một thuộc tính khiến tài nguyên hạ tầng phải được thay thế, công cụ IaC thường cần tạo tài nguyên mới và loại bỏ tài nguyên cũ. Thứ tự hai thao tác có thể quyết định dịch vụ có bị gián đoạn hay không. Nếu xóa tài nguyên cũ trước, hệ thống có thể mất điểm phục vụ trong lúc tài nguyên mới đang được tạo. Nếu tạo tài nguyên mới trước, dịch vụ có cơ hội duy trì hoạt động trong thời gian chuyển đổi, nhưng nhóm phải bảo đảm nền tảng cho phép hai tài nguyên cùng tồn tại.

Chiến lược **tạo mới trước khi xóa cũ (create before destroy)** giúp giảm khoảng thời gian gián đoạn trong một số trường hợp. Tuy nhiên, nó đòi hỏi tên tài nguyên không xung đột, quota và năng lực đủ cho giai đoạn chạy song song, ngân sách chấp nhận được, dependency được chuyển đúng thời điểm và dữ liệu được xử lý an toàn. Nếu bỏ qua các giới hạn này, thao tác thay thế có thể thất bại hoặc tạo ra trạng thái khó phục hồi.

Trong module DEVOPS_IAC_FUNDAMENTALS, quản lý vòng đời tài nguyên cần kết hợp mô tả trạng thái mong muốn với hiểu biết về API nền tảng, state, dependency và chi phí. Mục tiêu là thay thế tài nguyên có kiểm soát, giữ dịch vụ hoạt động trong khả năng cho phép và tránh xóa nhầm dữ liệu hoặc tài nguyên dùng chung.

## 1. Vì sao phải quan tâm đến thứ tự thay thế?

Một số thuộc tính của tài nguyên có thể được cập nhật tại chỗ. Một số thuộc tính khác không thể đổi sau khi tạo, hoặc provider/API yêu cầu tạo tài nguyên mới để áp dụng giá trị mới. Khi đó, công cụ phải thay thế tài nguyên.

Ví dụ:

- Thay đổi kích thước máy ảo có thể cập nhật tại chỗ hoặc yêu cầu khởi động lại tùy nền tảng và loại máy.
- Thay đổi vùng hoặc subnet của một máy có thể yêu cầu tạo máy mới.
- Thay đổi một số thuộc tính mã hóa hoặc loại lưu trữ có thể yêu cầu tạo tài nguyên thay thế.
- Thay đổi cấu hình cụm có thể cần tạo node pool mới rồi chuyển workload.

Nếu thực hiện destroy trước, hệ thống có thể mất tài nguyên đang phục vụ trước khi bản thay thế sẵn sàng. Nếu create trước, hai phiên bản có thể cùng tồn tại trong một khoảng thời gian. Nhóm cần chọn thứ tự dựa trên khả năng chạy song song, khả năng chuyển lưu lượng, trạng thái dữ liệu và giới hạn của dịch vụ đích.

| Chiến lược | Thứ tự | Ưu điểm | Rủi ro hoặc giới hạn |
| --- | --- | --- | --- |
| Destroy before create | Xóa cũ rồi tạo mới | Không cần chạy song song; tránh trùng tên khi tên phải duy nhất | Có thể tạo downtime; nếu tạo mới thất bại, tài nguyên cũ đã mất |
| Create before destroy | Tạo mới, chuyển phụ thuộc, rồi xóa cũ | Có thể giảm downtime và giữ đường quay lui trong giai đoạn chuyển đổi | Cần tên khác nhau, quota và chi phí cho hai tài nguyên; phải quản lý cutover |
| Blue-green | Duy trì hai môi trường, chuyển lưu lượng giữa chúng | Có thể kiểm thử bản mới trước khi chuyển; rollback bằng cách chuyển lại | Tốn tài nguyên trong thời gian song song; dữ liệu cần tương thích |
| Rolling replacement | Thay từng phần của một nhóm tài nguyên | Giảm nhu cầu tạo cả nhóm cùng lúc | Cần kiểm soát sức chứa tối thiểu và tính sẵn sàng trong mỗi bước |

Create before destroy là một lựa chọn về thứ tự vòng đời, không phải một bảo đảm rằng thay thế sẽ không gây gián đoạn. Tài nguyên mới vẫn cần thời gian khởi tạo, kiểm tra sức khỏe và kết nối với dependency trước khi có thể nhận lưu lượng.

## 2. Terraform quản lý create-before-destroy như thế nào?

Trong Terraform, meta-argument lifecycle có tùy chọn create_before_destroy. Khi một thay đổi yêu cầu thay thế resource, tùy chọn này yêu cầu Terraform ưu tiên tạo bản thay thế trước khi xóa bản cũ, nếu provider và nền tảng hỗ trợ cách thực hiện đó.

Ví dụ:

~~~hcl
resource "example_instance" "application" {
  name          = var.instance_name
  instance_type = var.instance_type
  subnet_id     = var.subnet_id

  lifecycle {
    create_before_destroy = true
  }
}
~~~

Nếu thay đổi instance_type buộc thay thế, Terraform sẽ cố gắng tạo instance mới trước. Khi bản mới được tạo và các điều kiện phụ thuộc được đáp ứng, instance cũ mới được xóa theo kế hoạch.

### 2.1. Terraform vẫn phải tuân theo dependency graph

Terraform xây dựng đồ thị phụ thuộc từ các tham chiếu và quy tắc vòng đời. Create-before-destroy có thể ảnh hưởng đến thứ tự của những tài nguyên phụ thuộc. Terraform có thể truyền hành vi create-before-destroy tới dependency cần thiết để tránh việc xóa một dependency trước khi tài nguyên mới phụ thuộc vào nó được tạo.

Điều này có nghĩa thay đổi lifecycle ở một resource có thể tác động đến thứ tự xử lý các resource liên quan. Khi review plan, cần xem toàn bộ nhóm thay đổi chứ không chỉ dòng resource có khai báo lifecycle.

### 2.2. Không phải API nào cũng cho phép hai bản cùng tồn tại

Terraform có thể sắp xếp thứ tự tạo và xóa, nhưng không thể vượt qua giới hạn của API. Nếu nền tảng yêu cầu tên duy nhất và resource cũ đang giữ tên đó, yêu cầu tạo resource mới với cùng tên có thể bị từ chối.

Tương tự, một số tài nguyên gắn với định danh cố định hoặc endpoint không thể tồn tại đồng thời. Trong trường hợp đó, create-before-destroy có thể không thực hiện được nếu không đổi tên hoặc dùng một kiến trúc chuyển đổi khác.

### 2.3. Lifecycle không thay thế quy trình chuyển dịch vụ

Tạo xong máy mới không đồng nghĩa ứng dụng đã sẵn sàng. Có thể cần cài đặt, đồng bộ dữ liệu, đăng ký vào load balancer, cập nhật DNS, kiểm tra health endpoint hoặc chuyển consumer sang endpoint mới.

Terraform quản lý thứ tự thao tác trên tài nguyên trong phạm vi dependency graph. Việc điều phối cutover ở cấp ứng dụng thường cần thêm pipeline, hệ thống điều phối hoặc quy trình vận hành.

## 3. Giới hạn tên và xung đột định danh

Nhiều dịch vụ yêu cầu tên tài nguyên duy nhất trong một phạm vi như account, project, vùng hoặc toàn cầu. Khi create-before-destroy tạo bản mới trước khi xóa bản cũ, tên cố định có thể gây xung đột.

Ví dụ, resource hiện tại dùng tên:

~~~hcl
resource "example_bucket" "assets" {
  name = "company-assets"
}
~~~

Nếu thay đổi thuộc tính buộc thay thế nhưng tên vẫn là company-assets, API có thể từ chối tạo bucket mới vì tên đã được bản cũ sử dụng.

### 3.1. Dùng tên có phiên bản hoặc hậu tố duy nhất

Một cách xử lý là thêm một thành phần định danh để hai phiên bản có thể cùng tồn tại:

~~~hcl
resource "example_service" "api" {
  name = join("-", [var.service_name, var.release_id])

  lifecycle {
    create_before_destroy = true
  }
}
~~~

release_id có thể là mã phiên bản, mã build hoặc một định danh duy nhất được pipeline cấp. Cần bảo đảm tên kết quả tuân thủ giới hạn độ dài, ký tự hợp lệ, quy tắc chữ hoa/chữ thường và phạm vi duy nhất của nền tảng.

Không nên dùng một chuỗi ngẫu nhiên mới ở mỗi lần plan nếu nó khiến tên thay đổi liên tục. Định danh cần ổn định cho cùng một lần phát hành và chỉ thay đổi khi có ý định tạo phiên bản tài nguyên mới.

### 3.2. Chọn chiến lược tên theo loại tài nguyên

| Loại tài nguyên | Vấn đề tên thường gặp | Cách xử lý có thể cân nhắc |
| --- | --- | --- |
| Máy ảo hoặc instance | Tên hiển thị có thể trùng nhưng ID nền tảng riêng | Dùng hậu tố phiên bản hoặc ID triển khai |
| Bucket hoặc storage account | Tên có thể duy nhất toàn cục hoặc trong account | Dùng tên phiên bản; chuyển tham chiếu và dữ liệu trước khi xóa cũ |
| Database | Endpoint/tên có thể gắn với định danh duy nhất | Dùng instance mới và cơ chế chuyển dữ liệu/endpoint |
| Load balancer | Tên và địa chỉ IP có thể có giới hạn hoặc phạm vi duy nhất | Tạo LB mới với tên riêng, chuyển target hoặc DNS |
| DNS record | Cùng tên có thể đại diện một endpoint đang phục vụ | Chuẩn bị record chuyển đổi, TTL và chiến lược rollback |
| Nhóm tài nguyên hoặc namespace | Tên có thể bị ràng buộc bởi phạm vi tổ chức | Tạo phạm vi phiên bản mới nếu kiến trúc cho phép |

Tên phiên bản giúp tạo song song nhưng kéo theo yêu cầu quản lý tham chiếu. Caller cần biết endpoint nào đang hoạt động, tài nguyên nào là bản cũ và thời điểm nào có thể xóa bản cũ.

### 3.3. Giữ tên ổn định ở lớp định tuyến

Trong nhiều kiến trúc, tài nguyên phía sau có tên riêng theo phiên bản nhưng người dùng truy cập qua một địa chỉ ổn định như DNS name, service name hoặc load balancer. Khi đó, có thể tạo backend mới, kiểm thử rồi chuyển định tuyến ở lớp trung gian.

Cách này giảm việc đổi endpoint công khai mỗi lần thay thế. Tuy nhiên, bản thân lớp định tuyến cũng cần được cập nhật có kiểm soát và có phương án chuyển ngược nếu kiểm thử sau cutover thất bại.

## 4. Quota, sức chứa và khả năng tạo song song

Create-before-destroy yêu cầu nền tảng cấp phát tài nguyên mới trong khi tài nguyên cũ vẫn tồn tại. Vì vậy, nhóm cần kiểm tra quota và capacity trước khi apply.

Các giới hạn có thể gặp:

- Số lượng instance tối đa trong một vùng hoặc account.
- Tổng số vCPU, RAM, GPU hoặc địa chỉ IP được phép sử dụng.
- Số lượng volume, snapshot, database hoặc load balancer.
- Giới hạn băng thông, throughput hoặc kết nối.
- Giới hạn tên, API request rate và số thao tác đồng thời.
- Dung lượng subnet hoặc số địa chỉ IP còn trống.

Ví dụ, quota chỉ cho phép 10 instance nhưng môi trường đang dùng đủ 10. Nếu cần tạo instance mới trước khi xóa instance cũ, API có thể trả lỗi quota exceeded. Kế hoạch thay thế sẽ thất bại dù cấu hình IaC hợp lệ.

### 4.1. Tính sức chứa đỉnh trong thời gian thay thế

Không chỉ kiểm tra số lượng tài nguyên cuối cùng. Cần tính tổng sức chứa trong khoảng thời gian hai phiên bản cùng tồn tại.

Ví dụ, một nhóm có 6 máy cũ và cần thay toàn bộ bằng 6 máy mới. Trong giai đoạn create-before-destroy, nhu cầu đỉnh có thể là 12 máy, chưa kể máy dự phòng hoặc tài nguyên dùng cho kiểm thử.

Nếu thay theo từng đợt, có thể giảm nhu cầu đỉnh. Ví dụ thay 2 máy mỗi đợt, kiểm tra sức khỏe và chuyển tải trước khi chuyển sang đợt tiếp theo. Cách này cần bảo đảm phần còn lại vẫn đủ năng lực phục vụ tải.

### 4.2. Kiểm tra quota trước khi apply

Pipeline hoặc người review nên kiểm tra:

1. Quota hiện tại của account và vùng.
2. Tài nguyên đang sử dụng và phần quota còn lại.
3. Số lượng và cấu hình tài nguyên mới theo plan.
4. Tài nguyên tạm thời cần cho migration, snapshot hoặc rollback.
5. Quota dự phòng cho scale-out hoặc hoạt động khẩn cấp.

Không nên chỉ dựa vào một con số quota được ghi trong tài liệu cũ. Quota thực tế có thể thay đổi theo account, vùng, loại dịch vụ và yêu cầu tăng quota đang chờ xử lý.

### 4.3. Quota và concurrency

Nhiều thay thế đồng thời có thể vượt quota dù từng thay đổi riêng lẻ đều hợp lệ. Giới hạn số pipeline hoặc resource replacement chạy đồng thời giúp giảm nguy cơ này.

Nếu một API có rate limit, cần giới hạn tốc độ gọi và xử lý lỗi throttling theo chính sách retry có giới hạn. Retry dồn dập có thể khiến việc tạo tài nguyên mới kéo dài và làm tăng thời gian hai phiên bản phải chạy song song.

## 5. Chi phí của giai đoạn chạy song song

Khi tài nguyên cũ và mới cùng tồn tại, chi phí có thể tăng trong một khoảng thời gian. Chi phí không chỉ đến từ compute mà còn từ storage, IP, load balancer, database, backup, log và lưu lượng dữ liệu.

Một ước tính đơn giản:

\[
C_{\text{overlap}} \approx C_{\text{old}} \times t + C_{\text{new}} \times t + C_{\text{transfer}} + C_{\text{temporary}}
\]

Trong đó:

- \(C_{\text{old}}\) là chi phí theo đơn vị thời gian của tài nguyên cũ.
- \(C_{\text{new}}\) là chi phí theo đơn vị thời gian của tài nguyên mới.
- \(t\) là thời gian hai phiên bản cùng tồn tại.
- \(C_{\text{transfer}}\) là chi phí truyền hoặc sao chép dữ liệu.
- \(C_{\text{temporary}}\) là chi phí snapshot, log, IP hoặc tài nguyên phụ trợ.

Công thức chỉ mang tính ước tính; cách tính thực tế phụ thuộc mô hình tính phí của nền tảng. Một số dịch vụ tính phí theo giờ, giây, dung lượng, request hoặc mức sử dụng.

### 5.1. Giảm thời gian overlap

Có thể giảm chi phí bằng cách:

- Chuẩn bị image, package và cấu hình trước khi bắt đầu cửa sổ thay thế.
- Tạo tài nguyên mới trong khoảng thời gian có kiểm soát.
- Chạy kiểm tra sức khỏe tự động thay vì chờ kiểm tra thủ công kéo dài.
- Chuyển lưu lượng theo từng bước với tiêu chí rõ ràng.
- Xóa bản cũ ngay sau khi xác nhận bản mới ổn định và đáp ứng chính sách lưu giữ.
- Đặt cảnh báo chi phí khi tài nguyên cũ và mới cùng tồn tại quá thời gian dự kiến.

Không nên rút ngắn thời gian kiểm thử đến mức bỏ qua kiểm tra cần thiết chỉ để giảm chi phí. Chi phí overlap cần được cân đối với rủi ro downtime và chi phí phục hồi.

### 5.2. Ngân sách cho phương án rollback

Giữ tài nguyên cũ trong thời gian chuyển tiếp có thể là một phần của phương án rollback. Ngân sách cần tính cả khoảng thời gian này. Nếu bản mới không đạt, có thể chuyển lưu lượng lại bản cũ mà không phải tạo lại từ đầu.

Tuy nhiên, rollback chỉ an toàn nếu dữ liệu và giao thức tương thích. Nếu bản mới đã ghi dữ liệu theo schema không tương thích với bản cũ, chuyển lưu lượng trở lại có thể gây lỗi hoặc mất dữ liệu. Cần kiểm tra tương thích trước khi coi việc giữ bản cũ là phương án khôi phục.

## 6. Dependency và thời điểm chuyển đổi

Tạo tài nguyên mới chỉ là một phần của quá trình. Những thành phần phụ thuộc cần được chuyển sang bản mới trước khi xóa bản cũ.

Một trình tự điển hình:

1. Tạo tài nguyên mới với định danh riêng.
2. Cấu hình network, security group, IAM và dependency cần thiết.
3. Cài đặt phần mềm hoặc triển khai workload.
4. Đồng bộ dữ liệu hoặc cấu hình nếu cần.
5. Kiểm tra readiness, health endpoint, kết nối và policy.
6. Đưa bản mới vào load balancer hoặc cập nhật tham chiếu.
7. Theo dõi lỗi, độ trễ và tải trong giai đoạn chuyển tiếp.
8. Chuyển toàn bộ lưu lượng khi tiêu chí đạt.
9. Giữ bản cũ trong thời gian rollback đã định.
10. Xóa bản cũ và xác minh không còn dependency tham chiếu.

~~~mermaid
flowchart TD
    A["Tài nguyên cũ đang phục vụ"] --> B["Tạo tài nguyên mới"]
    B --> C["Cấu hình và đồng bộ"]
    C --> D["Kiểm tra readiness và policy"]
    D --> E{"Đạt tiêu chí?"}
    E -->|Không| F["Dừng chuyển đổi và xử lý lỗi"]
    F --> B
    E -->|Có| G["Chuyển lưu lượng hoặc tham chiếu"]
    G --> H["Theo dõi bản mới"]
    H --> I{"Ổn định?"}
    I -->|Không| J["Chuyển lại bản cũ"]
    I -->|Có| K["Hết cửa sổ rollback"]
    K --> L["Xóa tài nguyên cũ"]
    L --> M["Xác minh và cập nhật state"]
~~~

Thứ tự thực tế phụ thuộc loại tài nguyên. Với một nhóm máy stateless, có thể thêm máy mới vào load balancer rồi giảm máy cũ. Với database, cần quy trình sao chép dữ liệu, kiểm tra tính nhất quán và chuyển kết nối. Với storage, cần đồng bộ object hoặc file, kiểm tra checksum và xác định cách xử lý ghi đồng thời.

## 7. Dữ liệu có thể khiến create-before-destroy phức tạp

Không phải tài nguyên nào cũng có thể tạo bản thay thế rồi xóa bản cũ một cách đơn giản. Những tài nguyên chứa dữ liệu cần được xử lý riêng.

### 7.1. Database

Tạo database mới không tự sao chép dữ liệu từ database cũ. Nhóm cần chọn phương pháp migration phù hợp:

- Backup/restore trong cửa sổ bảo trì.
- Replication hoặc cơ chế đồng bộ liên tục.
- Migration schema theo hướng tương thích ngược.
- Chuyển kết nối sau khi xác minh dữ liệu đã đồng bộ.

Nếu ứng dụng cũ và mới cùng ghi dữ liệu trong giai đoạn overlap, cần có cơ chế đồng bộ hoặc phân định nguồn ghi. Nếu không, hai database có thể lệch dữ liệu.

### 7.2. Volume và storage

Một volume mới có thể cần snapshot hoặc sao chép dữ liệu. Cần xác định filesystem, mount point, quyền truy cập và thời điểm dừng ghi. Xóa volume cũ trước khi xác minh bản sao có thể làm mất dữ liệu.

### 7.3. Định danh và địa chỉ IP

Một số dịch vụ gắn IP, endpoint hoặc định danh với tài nguyên cũ. Bản mới có thể nhận địa chỉ khác. Nếu client, firewall hoặc DNS vẫn trỏ tới địa chỉ cũ, dịch vụ sẽ không hoạt động sau khi xóa.

Có thể dùng lớp định tuyến ổn định như load balancer hoặc DNS để chuyển endpoint, nhưng cần tính tới DNS cache, TTL, kết nối đang mở và thời gian cập nhật cấu hình ở client.

### 7.4. Không đồng nhất tạo mới với sao lưu

Giữ tài nguyên cũ trong vài phút hoặc vài giờ không thay thế backup. Một lỗi logic hoặc thao tác xóa có thể ảnh hưởng cả hai phiên bản nếu chúng dùng chung dữ liệu. Với dữ liệu quan trọng, vẫn cần backup và kiểm tra khả năng khôi phục độc lập.

## 8. Các lifecycle rule liên quan trong Terraform

Ngoài create_before_destroy, Terraform có các lifecycle meta-argument khác cần hiểu khi quản lý thay thế.

| Meta-argument | Vai trò | Lưu ý |
| --- | --- | --- |
| create_before_destroy | Ưu tiên tạo bản thay thế trước khi xóa bản cũ | Cần khả năng tồn tại song song, tên không xung đột và đủ quota |
| prevent_destroy | Từ chối kế hoạch phá hủy resource khi quy tắc này còn được khai báo | Không phải cơ chế backup; nếu xóa hẳn resource block khỏi cấu hình, quy tắc cũng không còn để bảo vệ |
| ignore_changes | Bỏ qua một số thay đổi thuộc tính khi đối chiếu | Có thể che drift; chỉ dùng khi có chủ đích và xác định rõ nguồn quản lý |
| replace_triggered_by | Yêu cầu thay thế resource khi một resource hoặc thuộc tính được chỉ định thay đổi | Cần hiểu tác động và plan được tạo ra |

Ví dụ kết hợp:

~~~hcl
resource "example_instance" "worker" {
  name          = join("-", [var.name, var.release_id])
  instance_type = var.instance_type

  lifecycle {
    create_before_destroy = true
  }
}
~~~

Tên theo release_id giúp bản mới và bản cũ cùng tồn tại. Tuy nhiên, cần có bước chuyển tham chiếu và cleanup bản cũ. Nếu không có bước đó, tài nguyên cũ có thể tồn tại lâu hơn dự kiến và tiếp tục phát sinh chi phí.

### 8.1. Không dùng prevent_destroy như cơ chế quản lý vòng đời duy nhất

prevent_destroy có thể giúp chặn thao tác phá hủy ngoài ý muốn khi resource block vẫn còn trong cấu hình. Nhưng nếu người dùng xóa resource block hoặc thay đổi cấu trúc theo cách loại bỏ resource khỏi cấu hình, quy tắc này không phải một hàng rào độc lập để bảo vệ dữ liệu.

Với database hoặc storage quan trọng, cần kết hợp backup, quyền xóa hạn chế, policy phía nền tảng, review plan và quy trình phục hồi. Không nên coi một lifecycle meta-argument là biện pháp bảo vệ dữ liệu đầy đủ.

## 9. Khi create-before-destroy không phù hợp

Chiến lược này không phù hợp hoặc cần kiến trúc khác trong các trường hợp:

- Tên tài nguyên bắt buộc duy nhất và không thể thay đổi.
- Dịch vụ chỉ cho phép một tài nguyên trong một phạm vi.
- Quota hoặc capacity không đủ để tạo bản mới trước khi xóa bản cũ.
- Chi phí chạy song song vượt ngân sách.
- Hai phiên bản không thể cùng truy cập dữ liệu hoặc không tương thích.
- Bản mới không thể được tạo nếu bản cũ vẫn giữ một khóa hoặc địa chỉ.
- Việc tạo mới gây tác động phụ không thể lặp an toàn.
- API/provider không hỗ trợ thứ tự thay thế cần thiết.

Các lựa chọn thay thế có thể gồm:

- **Destroy before create có cửa sổ bảo trì:** chấp nhận downtime đã được lên lịch khi không thể chạy song song.
- **Blue-green:** tạo môi trường mới độc lập, kiểm thử rồi chuyển lưu lượng qua lớp định tuyến.
- **Rolling update:** thay một phần tài nguyên mỗi đợt, giữ đủ năng lực phục vụ.
- **In-place update:** dùng cập nhật tại chỗ nếu nền tảng hỗ trợ và mức gián đoạn chấp nhận được.
- **Migration có bước trung gian:** tách thay đổi schema, dữ liệu, endpoint và tài nguyên thành các đợt riêng.

Không có một chiến lược thay thế phù hợp cho mọi loại tài nguyên. Cần chọn theo khả năng của nền tảng, yêu cầu sẵn sàng, dữ liệu, quota và chi phí.

## 10. Quy trình review trước khi thay thế tài nguyên

Trước khi bật create-before-destroy hoặc áp dụng một thay đổi buộc thay thế, nên thực hiện:

1. **Xác định nguyên nhân thay thế.** Thuộc tính nào thay đổi và provider/API yêu cầu hành vi gì?
2. **Kiểm tra tên và định danh.** Bản mới có thể cùng tồn tại với bản cũ không? Tên, ID hoặc địa chỉ có bị xung đột không?
3. **Kiểm tra quota và capacity.** Tổng nhu cầu đỉnh trong giai đoạn overlap là bao nhiêu? Có đủ IP, CPU, RAM, storage và quota không?
4. **Ước tính chi phí.** Hai phiên bản cần tồn tại bao lâu? Có chi phí truyền dữ liệu, snapshot, backup hoặc dịch vụ phụ trợ không?
5. **Rà soát dependency.** Thành phần nào đang tham chiếu bản cũ? Chuyển tham chiếu vào thời điểm nào?
6. **Đánh giá dữ liệu.** Có cần đồng bộ, backup, migration hoặc kiểm tra nhất quán không?
7. **Tạo plan.** Xác minh thứ tự create/update/destroy và mọi thao tác ngoài dự kiến.
8. **Xác định tiêu chí cutover.** Readiness, health check, latency, error rate và policy nào phải đạt trước khi chuyển lưu lượng?
9. **Xác định cửa sổ rollback.** Bản cũ được giữ trong bao lâu và điều kiện nào cho phép xóa?
10. **Phê duyệt và theo dõi.** Ghi nhận người chịu trách nhiệm, thời gian, chi phí và kết quả từng giai đoạn.

## 11. Ví dụ: thay thế máy chủ ứng dụng mà không đổi endpoint công khai

Giả sử dịch vụ API đang chạy trên một nhóm máy có cấu hình cũ. Nhóm cần chuyển sang image mới và loại máy mới. Thay đổi yêu cầu tạo instance mới.

**Chuẩn bị:** pipeline tạo release_id ổn định, kiểm tra quota vùng và tính chi phí cho số máy cũ cộng số máy mới. IaC khai báo tên instance theo release_id để tránh trùng tên.

**Tạo mới:** Terraform tạo nhóm máy mới, gắn IAM role, security group và cấu hình runtime. Load balancer hiện tại chưa chuyển toàn bộ lưu lượng.

**Kiểm tra:** pipeline kiểm tra readiness, kết nối database, truy cập secret manager, metric và log. Các máy mới chỉ được thêm vào target group khi health check đạt.

**Chuyển lưu lượng:** load balancer chuyển dần traffic sang nhóm mới. Nhóm vận hành theo dõi error rate, latency và tài nguyên. Nếu tiêu chí không đạt, có thể đưa traffic về nhóm cũ trong cửa sổ rollback.

**Thu hồi:** sau thời gian ổn định và khi không còn kết nối tới nhóm cũ, pipeline xóa máy cũ. Nhóm xác minh instance, volume, IP và các tài nguyên phụ trợ đã được xử lý theo chính sách.

Trong ví dụ này, endpoint công khai của dịch vụ không đổi vì load balancer giữ vai trò định tuyến ổn định. Tài nguyên backend có tên và ID riêng theo phiên bản. Chi phí overlap được giới hạn bằng thời gian cutover và cửa sổ rollback đã xác định.

## 12. Kiểm soát tài nguyên cũ sau khi thay thế

Sau khi bản mới hoạt động, tài nguyên cũ không nên bị giữ lại vô thời hạn. Cần có tiêu chí và thời hạn thu hồi:

- Bản mới vượt qua health check và integration test.
- Lưu lượng đã chuyển hoàn toàn hoặc đạt tỷ lệ chuyển đổi được phê duyệt.
- Không còn consumer hoặc dependency tham chiếu bản cũ.
- Dữ liệu đã được đồng bộ và backup theo yêu cầu.
- Cửa sổ rollback đã kết thúc hoặc owner chấp thuận thu hồi sớm.
- Snapshot, log hoặc artifact cần giữ đã được tách ra và có thời hạn lưu riêng.
- Chi phí tài nguyên cũ được theo dõi cho tới khi xóa hoàn tất.

Nên gắn metadata như release_id, owner, created_at, replacement_for và cleanup_after để xác định quan hệ giữa bản mới và bản cũ. Metadata không thay thế state nhưng hỗ trợ inventory và kiểm tra tài nguyên mồ côi.

Nếu cleanup thất bại, không đánh dấu tài nguyên đã thu hồi. Ghi nhận phần đã xóa, phần còn tồn tại và lỗi; đọc lại state cùng trạng thái API trước khi retry. Không xóa state để che giấu tài nguyên vẫn còn trên nền tảng.

## 13. Checklist trước khi dùng create-before-destroy

- Thuộc tính thay đổi có thực sự yêu cầu thay thế tài nguyên không?
- Provider và API có hỗ trợ tạo bản mới khi bản cũ còn tồn tại không?
- Tên và định danh có thể khác nhau mà vẫn giữ được endpoint ổn định không?
- Nền tảng có đủ quota, IP, CPU, RAM, storage và capacity trong thời gian overlap không?
- Chi phí của hai phiên bản và tài nguyên phụ trợ đã được ước tính chưa?
- Dependency, DNS, load balancer và consumer được chuyển đổi theo thứ tự nào?
- Dữ liệu cần đồng bộ hoặc backup ra sao?
- Readiness, health check và tiêu chí cutover đã rõ chưa?
- Có cửa sổ rollback và điều kiện xóa bản cũ không?
- Plan có đúng thứ tự và không xóa tài nguyên ngoài dự kiến không?
- State, lock và inventory có được cập nhật, bảo vệ và truy vết không?
- Có giới hạn thời gian để bản cũ không tiếp tục phát sinh chi phí không?

## Kết luận

Tạo mới trước khi xóa cũ có thể giảm gián đoạn khi thay thế tài nguyên, nhưng chỉ hiệu quả nếu nền tảng cho phép hai phiên bản cùng tồn tại và nhóm quản lý được tên, quota, capacity, chi phí, dependency và dữ liệu. Terraform có thể điều khiển thứ tự qua create_before_destroy, nhưng lifecycle rule không tự thực hiện cutover ứng dụng, đồng bộ dữ liệu hoặc kiểm tra sức khỏe dịch vụ.

Một quy trình thay thế đáng tin cậy xác định nguyên nhân replace, kiểm tra khả năng chạy song song, tạo và review plan, chuẩn bị đường chuyển lưu lượng, xác minh bản mới, duy trì cửa sổ rollback rồi mới xóa bản cũ. Sau cùng, nhóm kiểm tra state, inventory và chi phí để bảo đảm không còn tài nguyên mồ côi. Nhờ đó, vòng đời tài nguyên được kiểm soát từ lúc tạo bản mới tới khi thu hồi hoàn tất.
