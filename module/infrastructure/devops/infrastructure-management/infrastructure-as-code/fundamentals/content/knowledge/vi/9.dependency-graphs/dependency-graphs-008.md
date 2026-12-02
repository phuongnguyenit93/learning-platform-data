# Giới hạn tốc độ API, thời gian chờ và mức độ song song

Khi công cụ Infrastructure as Code (IaC) tạo hoặc cập nhật nhiều tài nguyên, tốc độ thực thi không chỉ phụ thuộc vào máy chạy pipeline. Mỗi thao tác còn phải gọi API của nhà cung cấp, chờ dịch vụ xử lý và tuân theo giới hạn về số yêu cầu hoặc số tài nguyên. Nếu gửi quá nhiều yêu cầu cùng lúc, API có thể trả lỗi throttling; nếu chờ quá lâu, thao tác có thể hết thời gian; nếu chạy quá tuần tự, triển khai sẽ chậm dù các tài nguyên không phụ thuộc nhau.

Đồ thị phụ thuộc giúp công cụ xác định thao tác nào có thể chạy song song và thao tác nào phải chờ. Việc đặt giới hạn song song, retry, backoff và timeout phù hợp giúp cân bằng tốc độ với độ ổn định. Các thiết lập này cần được xem xét cùng quota của API, số pipeline chạy đồng thời, state locking và khả năng phục hồi sau lỗi.

## 1. Đồ thị phụ thuộc điều khiển thứ tự thực thi

Terraform xây dựng đồ thị phụ thuộc từ các tài nguyên, data source, module và tham chiếu trong cấu hình. Mỗi node đại diện cho một thao tác hoặc đối tượng cần xử lý; cạnh thể hiện quan hệ mà một node phải chờ node khác hoàn tất.

Ví dụ, một máy ảo cần subnet và security group trước khi có thể được tạo:

~~~hcl
resource "aws_vpc" "main" {
  cidr_block = var.vpc_cidr
}

resource "aws_subnet" "app" {
  vpc_id     = aws_vpc.main.id
  cidr_block = var.app_subnet_cidr
}

resource "aws_security_group" "app" {
  name   = "app-access"
  vpc_id = aws_vpc.main.id
}

resource "aws_instance" "app" {
  ami                    = var.ami_id
  instance_type          = var.instance_type
  subnet_id              = aws_subnet.app.id
  vpc_security_group_ids = [aws_security_group.app.id]
}
~~~

Terraform suy ra các cạnh phụ thuộc từ những tham chiếu như aws_vpc.main.id, aws_subnet.app.id và aws_security_group.app.id. VPC phải được tạo trước subnet và security group; máy ảo phải chờ subnet và security group. Subnet và security group có thể được tạo đồng thời sau khi VPC sẵn sàng.

~~~mermaid
flowchart TD
    A["VPC"] --> B["Subnet"]
    A --> C["Security group"]
    B --> D["Instance"]
    C --> D
~~~

Đồ thị này có cả node nối tiếp và node độc lập. Nếu mọi thao tác đều được chạy lần lượt, thời gian chờ của các nhánh độc lập bị cộng dồn. Nếu chạy song song không giới hạn, nhiều yêu cầu có thể dồn vào API cùng lúc và vượt quá khả năng phục vụ. Công cụ cần một giới hạn song song để khai thác phần độc lập trong đồ thị mà vẫn giữ tải ở mức có thể kiểm soát.

### Phụ thuộc ngầm và phụ thuộc khai báo tường minh

Phụ thuộc ngầm được Terraform suy ra từ tham chiếu thuộc tính. Đây thường là cách tốt nhất vì quan hệ dữ liệu thể hiện ngay trong cấu hình.

Khi có quan hệ phụ thuộc về hành vi mà không thể biểu diễn bằng tham chiếu trực tiếp, có thể dùng thuộc tính depends_on:

~~~hcl
resource "aws_instance" "app" {
  ami           = var.ami_id
  instance_type = var.instance_type

  depends_on = [
    aws_iam_role_policy_attachment.app
  ]
}
~~~

Trong ví dụ, máy ảo chờ policy attachment hoàn tất dù thuộc tính của attachment không được dùng trực tiếp trong cấu hình instance. Chỉ thêm depends_on khi thật sự có quan hệ cần chờ. Phụ thuộc quá rộng làm giảm số node có thể chạy đồng thời và có thể khiến plan/apply chậm hơn.

## 2. Giới hạn tốc độ API và quota

Nhà cung cấp cloud thường giới hạn số yêu cầu API trong một khoảng thời gian để bảo vệ dịch vụ và phân bổ tài nguyên. Giới hạn có thể áp dụng theo tài khoản, vùng, dịch vụ, API operation, danh tính gọi hoặc một tổ hợp các phạm vi đó.

Cần phân biệt hai loại giới hạn:

- **Rate limit:** giới hạn số yêu cầu trong một khoảng thời gian hoặc mức burst được phép. Gửi quá nhanh có thể bị throttling tạm thời.
- **Service quota:** giới hạn số lượng tài nguyên hoặc dung lượng được phép sử dụng, chẳng hạn số địa chỉ IP, số máy ảo hoặc số load balancer. Retry không làm tăng quota đã hết.

Ví dụ, API có thể cho phép một số lượng yêu cầu mỗi giây. Nếu Terraform cùng lúc tạo nhiều tài nguyên và đọc nhiều data source, số yêu cầu có thể vượt giới hạn. Dịch vụ có thể trả HTTP 429, mã lỗi Throttling, RequestLimitExceeded hoặc phản hồi tương đương tùy nhà cung cấp.

Ngoài giới hạn tốc độ, thao tác có thể bị từ chối vì quota tài nguyên đã hết. Khi đó, cần giải phóng tài nguyên, thay đổi thiết kế hoặc yêu cầu tăng quota theo quy trình của nhà cung cấp. Tăng retry hoặc giảm tốc độ không giải quyết được quota cứng.

### Những nguồn tạo tải API

Một lần chạy IaC có thể phát sinh nhiều yêu cầu hơn số resource được khai báo:

- Đọc trạng thái hiện tại và refresh tài nguyên.
- Đọc data source trong giai đoạn plan.
- Tạo, cập nhật, xóa và kiểm tra trạng thái tài nguyên.
- Polling API để chờ một thao tác bất đồng bộ hoàn tất.
- Đọc metadata hoặc kiểm tra quyền.
- Các pipeline khác sử dụng cùng tài khoản hoặc cùng API.
- Công cụ khác như autoscaler, controller và hệ thống giám sát gọi chung dịch vụ.

Vì thế, chỉ nhìn số lượng resource trong mã là chưa đủ để dự đoán tải. Một resource có thể cần nhiều request; một thao tác chờ có thể tạo ra nhiều lần polling.

### Ví dụ tình huống throttling

Giả sử một module dùng for_each để tạo 80 security group rule. Nếu nhiều rule được xử lý đồng thời, provider có thể gửi một đợt yêu cầu lớn tới cùng API. Cùng lúc đó, pipeline khác đang cập nhật mạng trong cùng tài khoản. Kết quả có thể là một số thao tác thành công, một số bị throttling và lần apply kết thúc với lỗi từng phần.

Terraform thường lưu state theo các thao tác đã hoàn tất, nhưng trạng thái tài nguyên và kết quả từ provider vẫn cần được kiểm tra. Không giả định một lần apply thất bại đồng nghĩa mọi thao tác đều chưa xảy ra. Trước khi chạy lại, hãy xem lỗi, state và plan mới.

## 3. Điều chỉnh mức độ song song trong Terraform

Terraform có tùy chọn dòng lệnh -parallelism để giới hạn số thao tác trên đồ thị được thực hiện đồng thời. Mức mặc định thường là 10. Có thể giảm mức này khi provider hoặc API dễ bị throttling:

~~~bash
terraform plan -parallelism=4
terraform apply -parallelism=4
~~~

Giảm parallelism có thể làm giảm số thao tác cạnh tranh cùng lúc, nhưng cũng kéo dài thời gian triển khai. Tăng parallelism có thể rút ngắn thời gian khi nhiều node độc lập, nhưng làm tăng burst request và cạnh tranh tài nguyên.

Tùy chọn -parallelism giới hạn số thao tác graph mà Terraform thực hiện đồng thời; nó không phải một bộ giới hạn chính xác cho mọi HTTP request. Provider hoặc SDK có thể phát sinh nhiều request nội bộ cho một thao tác, còn các pipeline hoặc tiến trình Terraform khác vẫn có thể gọi cùng API.

### Cách chọn mức ban đầu

Không có một con số phù hợp cho mọi dự án. Có thể bắt đầu bằng mức vừa phải rồi điều chỉnh dựa trên dữ liệu:

| Dấu hiệu quan sát | Hướng điều chỉnh |
|---|---|
| Nhiều lỗi throttling/429 trong lúc tạo hàng loạt | Giảm parallelism, kiểm tra retry và tải từ pipeline khác |
| API phản hồi ổn định, runner chờ lâu dù nhiều node độc lập | Thử tăng parallelism từng bước |
| Một số API operation bị throttling trong khi operation khác ổn định | Tách phạm vi triển khai hoặc điều chỉnh cấu hình/provider nếu có hỗ trợ |
| Một node phụ thuộc lâu khiến toàn bộ nhánh phải chờ | Kiểm tra dependency graph và thời gian xử lý của node đó |
| Nhiều pipeline cùng chạy trên một tài khoản | Phối hợp lịch chạy hoặc giới hạn concurrency ở cấp pipeline |
| Quota tài nguyên đã hết | Xử lý quota hoặc thiết kế tài nguyên; giảm parallelism không đủ |

### Vì sao không nên dùng depends_on để giảm tải?

Thêm các phụ thuộc nhân tạo để ép mọi resource chạy nối tiếp thường làm đồ thị phức tạp và che giấu quan hệ thực tế. Nếu mục tiêu là giới hạn tốc độ, hãy dùng tùy chọn parallelism hoặc cơ chế giới hạn của pipeline/provider. Dùng depends_on cho quan hệ thực sự cần chờ, không dùng nó như bộ điều tiết API.

## 4. Retry và backoff khi API tạm thời từ chối yêu cầu

Một số lỗi là tạm thời và có thể thử lại: throttling, lỗi mạng ngắn hạn, dịch vụ quá tải hoặc một số phản hồi 5xx. Retry phù hợp giúp thao tác vượt qua dao động ngắn của dịch vụ.

Tuy nhiên, không phải lỗi nào cũng nên retry:

| Loại lỗi | Ví dụ | Cách xử lý thường phù hợp |
|---|---|---|
| Throttling | HTTP 429, ThrottlingException | Chờ theo Retry-After nếu có, nếu không dùng backoff |
| Lỗi dịch vụ tạm thời | HTTP 500, 502, 503, 504 | Retry có giới hạn nếu thao tác có thể chạy lại an toàn |
| Lỗi mạng tạm thời | Connection reset, timeout ngắn | Kiểm tra trạng thái thao tác rồi retry có giới hạn |
| Xác thực | HTTP 401, token hết hạn | Sửa hoặc cấp lại credential; retry mù không giải quyết |
| Phân quyền | HTTP 403, AccessDenied | Sửa policy hoặc phạm vi quyền |
| Cấu hình không hợp lệ | HTTP 400, validation error | Sửa input hoặc cấu hình |
| Hết service quota | QuotaExceeded hoặc lỗi giới hạn tài nguyên | Giải phóng hoặc yêu cầu tăng quota |
| Tài nguyên xung đột | ResourceAlreadyExists, conflict | Đọc trạng thái thực tế và xử lý xung đột |

### Exponential backoff

Thay vì gửi lại yêu cầu ngay lập tức, client chờ lâu dần sau mỗi lần lỗi:

\[
t_n = \min(t_{\max}, t_0 \times 2^n)
\]

Trong đó:

- \(t_0\) là thời gian chờ ban đầu.
- \(n\) là số lần retry đã thực hiện.
- \(t_{\max}\) là giới hạn thời gian chờ cho mỗi lần.

Ví dụ, nếu thời gian ban đầu là 1 giây, các lần chờ có thể tăng xấp xỉ 1, 2, 4, 8 giây trước khi chạm mức trần. Trong thực tế nên thêm **jitter** (độ ngẫu nhiên) để nhiều runner không đồng loạt gửi lại cùng một thời điểm.

Nếu API trả header Retry-After, client nên tôn trọng hướng dẫn đó trong giới hạn chính sách retry của mình. Mỗi lần retry cần có giới hạn số lần hoặc tổng thời gian; nếu không, pipeline có thể chờ vô hạn.

### Tránh retry khuếch đại tải

Nếu một pipeline, provider SDK và script đều tự retry, số lần gọi thực tế có thể tăng theo cấp số nhân. Ví dụ, một lớp thử lại 5 lần và lớp bên ngoài cũng thử lại 5 lần có thể tạo ra nhiều lần gọi hơn dự kiến.

Hãy xác định lớp nào chịu trách nhiệm retry, số lần tối đa, thời gian tổng và cách ghi log. Với thao tác tạo tài nguyên hoặc thay đổi trạng thái, cần biết provider có sử dụng idempotency token hoặc cơ chế nhận biết thao tác đã được tiếp nhận hay không. Một timeout sau khi gửi request không chứng minh máy chủ chưa thực hiện thao tác.

Terraform provider và SDK có thể triển khai retry/backoff riêng cho một số lỗi hoặc API operation. Hành vi cụ thể phụ thuộc provider và phiên bản; cần xem tài liệu và log tương ứng. Không giả định mọi lỗi từ mọi API đều được Terraform tự động retry.

## 5. Timeout: giới hạn thời gian chờ ở đúng lớp

Timeout ngăn một bước chờ vô hạn, nhưng cần đặt đúng lớp. Một quy trình IaC có thể có nhiều loại timeout:

| Lớp timeout | Giới hạn điều gì? | Ví dụ |
|---|---|---|
| DNS/connect timeout | Thời gian phân giải tên hoặc thiết lập kết nối | Không kết nối được endpoint |
| TLS handshake timeout | Thời gian hoàn thành bắt tay TLS | Proxy hoặc endpoint phản hồi chậm |
| HTTP request/read timeout | Thời gian chờ phản hồi cho một request | API không trả lời |
| Resource operation timeout | Thời gian chờ thao tác tạo/cập nhật/xóa hoàn tất | Cloud resource provisioning |
| Polling/waiter timeout | Tổng thời gian chờ trạng thái đạt điều kiện | Instance chuyển sang running |
| Pipeline/job timeout | Tổng thời gian một job hoặc workflow được phép chạy | CI job hết thời gian |
| State lock timeout | Thời gian chờ lấy khóa state | Một apply khác đang giữ khóa |

Timeout ngắn quá có thể làm thao tác hợp lệ thất bại khi dịch vụ đang xử lý lâu. Timeout quá dài có thể giữ runner, khóa state và tài nguyên thực thi trong thời gian không cần thiết. Hãy chọn theo thời gian xử lý thực tế và mục tiêu vận hành.

### Resource timeout trong Terraform

Một số resource của provider hỗ trợ khối timeouts để cấu hình thời gian chờ cho các thao tác create, update hoặc delete. Cú pháp minh họa:

~~~hcl
resource "example_resource" "service" {
  name = "application-service"

  timeouts {
    create = "30m"
    update = "20m"
    delete = "30m"
  }
}
~~~

Đây là ví dụ về cấu trúc, không phải mọi resource đều hỗ trợ đủ các trường timeout. Phải kiểm tra tài liệu của resource/provider cụ thể trước khi thêm. Một số provider có mặc định riêng và có thể chỉ hỗ trợ một vài thao tác.

Timeout của resource thường kiểm soát thời gian provider chờ cho một thao tác vòng đời. Nó khác với timeout kết nối HTTP của SDK và khác timeout tổng của pipeline. Tăng timeout resource không khắc phục DNS, proxy hoặc kết nối bị chặn.

### Timeout và thao tác bất đồng bộ

Nhiều API nhận yêu cầu rồi trả về operation ID, sau đó xử lý ở phía dịch vụ. Provider tiếp tục poll để biết thao tác đã hoàn tất chưa. Nếu timeout xảy ra, tài nguyên có thể vẫn đang được tạo ở phía cloud.

Sau timeout:

1. Xem log để xác định request đã được gửi hay chưa.
2. Tra cứu operation hoặc tài nguyên theo ID/tên nếu có.
3. Kiểm tra state và trạng thái trên nền tảng.
4. Chạy plan mới để xác định trạng thái hiện tại.
5. Chỉ chạy lại sau khi hiểu thao tác trước đã hoàn tất, thất bại hay vẫn đang xử lý.

Không xóa state hoặc tạo resource mới ngay chỉ vì một thao tác hết thời gian chờ. Làm vậy có thể khiến công cụ mất liên kết với tài nguyên đã được tạo thành công.

### State lock timeout không phải API timeout

Terraform có thể phải chờ state lock vì một tiến trình khác đang thao tác trên cùng state. Có thể cấu hình thời gian chờ khóa bằng tùy chọn:

~~~bash
terraform apply -lock-timeout=5m
~~~

Tùy chọn này điều khiển thời gian chờ lấy khóa state. Nó không giới hạn thời gian cloud API xử lý tài nguyên. Nếu lock không được lấy trong thời gian cho phép, cần kiểm tra tiến trình đang giữ khóa và quy trình vận hành; không tự ý force-unlock khi chưa xác định khóa còn được sử dụng hay không.

## 6. Kết hợp parallelism, retry và timeout

Ba cơ chế này giải quyết những vấn đề khác nhau:

- **Parallelism** kiểm soát số thao tác có thể chạy cùng lúc.
- **Retry/backoff** xử lý lỗi tạm thời bằng cách thử lại sau khoảng chờ phù hợp.
- **Timeout** giới hạn thời gian chờ một kết nối, thao tác hoặc quy trình.

Không nên dùng một cơ chế để thay thế cơ chế khác. Nếu API bị throttling do tải đồng thời quá cao, chỉ tăng số lần retry có thể kéo dài pipeline mà vẫn duy trì tải lớn. Nếu API xử lý lâu nhưng ổn định, giảm parallelism có thể không giải quyết được timeout của một resource đơn lẻ.

Ví dụ, một lần apply có 40 tài nguyên độc lập:

- Parallelism đặt ở 4 để giới hạn số thao tác graph đồng thời.
- Provider retry lỗi throttling theo backoff có giới hạn.
- Resource có thời gian tạo lâu được cấu hình timeout phù hợp nếu provider hỗ trợ.
- Pipeline có timeout tổng đủ dài cho toàn bộ plan/apply và bước kiểm tra sau đó.
- State lock timeout được đặt riêng để xử lý trường hợp có một tiến trình khác đang giữ state.

~~~mermaid
flowchart TD
    A["Terraform xây dependency graph"] --> B["Chọn các node đã sẵn sàng"]
    B --> C["Áp dụng giới hạn parallelism"]
    C --> D["Gọi provider/API"]
    D --> E{"Kết quả"}
    E -->|Thành công| F["Cập nhật trạng thái và mở node phụ thuộc"]
    E -->|Throttling hoặc lỗi tạm thời| G["Backoff và retry có giới hạn"]
    G --> D
    E -->|Lỗi vĩnh viễn| H["Dừng và báo lỗi"]
    E -->|Hết timeout| I["Kiểm tra trạng thái thao tác từ xa"]
    I --> J["Plan lại và quyết định bước tiếp theo"]
~~~

## 7. Nhiều pipeline có thể vượt quota dù từng pipeline chạy chậm

Giới hạn parallelism của một tiến trình Terraform không điều phối các tiến trình khác. Hai pipeline cùng đặt parallelism bằng 3 vẫn có thể tạo sáu thao tác graph đồng thời; nếu có thêm autoscaler hoặc công cụ khác, tổng tải còn cao hơn.

Ngoài ra, state locking chỉ bảo vệ các tiến trình cùng dùng một state backend và cơ chế khóa tương ứng. Hai state khác nhau vẫn có thể gọi cùng API trong một tài khoản hoặc vùng, cùng tiêu thụ một quota.

Có thể kiểm soát tải ở cấp tổ chức bằng cách:

- Giới hạn số job triển khai đồng thời trong CI/CD.
- Chia lịch chạy theo môi trường hoặc tài khoản.
- Dùng concurrency group để tránh các pipeline cùng sửa một phạm vi tài nguyên.
- Tách state theo ranh giới sở hữu hợp lý nhưng vẫn theo dõi quota dùng chung.
- Dùng provider alias hoặc phân vùng tài khoản/vùng khi kiến trúc cho phép.
- Theo dõi metric throttling và API usage để điều chỉnh mức tải.
- Phối hợp với đội quản trị cloud khi cần tăng quota.

Không nên chia state quá nhỏ chỉ để tăng song song. Việc chia state làm thay đổi ranh giới quản lý, dependency liên state và quy trình bàn giao; cần giữ nguyên tắc mỗi tài nguyên có một state có thẩm quyền.

## 8. Ví dụ điều chỉnh một đợt triển khai lớn

Giả sử một module cần tạo 60 máy ảo trong một vùng. Mỗi máy cần đọc image metadata, tạo instance, gắn volume và chờ trạng thái running. API của dịch vụ tính toán bắt đầu trả throttling khi nhiều request cùng lúc.

Một cách xử lý có kiểm soát:

1. Lưu log và plan để xác định resource nào đã thành công, resource nào lỗi.
2. Kiểm tra quota số instance và volume; xác nhận lỗi là rate limit hay quota tài nguyên.
3. Kiểm tra xem có pipeline hoặc autoscaler khác đang dùng cùng API.
4. Giảm parallelism, ví dụ từ mặc định xuống 4 hoặc 3, rồi quan sát.
5. Xác nhận provider có retry cho lỗi throttling và retry có giới hạn.
6. Kiểm tra timeout create của resource có đủ cho thời gian provisioning thực tế.
7. Chạy plan mới để xác định trạng thái còn thiếu trước khi apply tiếp.
8. Theo dõi thời gian hoàn thành, tỷ lệ throttling và số lần retry để điều chỉnh lần sau.

Lệnh có thể dùng:

~~~bash
terraform plan -parallelism=4
terraform apply -parallelism=4
~~~

Nếu lỗi vẫn tiếp diễn, giảm thêm tải hoặc giới hạn số job chạy đồng thời. Nếu không còn throttling nhưng một số máy vẫn mất quá lâu để sẵn sàng, hãy điều tra thời gian provisioning và timeout của resource. Không tăng timeout để che giấu lỗi quota hoặc quyền truy cập.

## 9. Quan sát và đo lường trước khi điều chỉnh

Không nên chọn parallelism hoặc timeout chỉ dựa trên cảm giác. Hãy thu thập dữ liệu từ cả Terraform, provider, CI/CD và nền tảng cloud.

| Chỉ số | Ý nghĩa | Dùng để quyết định |
|---|---|---|
| Tổng thời gian plan/apply | Thời gian hoàn thành quy trình | So sánh trước/sau khi điều chỉnh |
| Thời gian từng resource | Node hoặc loại resource nào chậm | Phát hiện nút thắt trong DAG |
| Số lỗi 429/throttling | Mức độ vượt rate limit | Giảm burst hoặc phối hợp tải |
| Tỷ lệ lỗi 5xx | Mức ổn định của dịch vụ API | Xem xét retry và thời điểm triển khai |
| Số lần retry và tổng thời gian chờ | Mức độ phụ thuộc vào retry | Phát hiện cấu hình quá tải hoặc API bất ổn |
| Timeout theo lớp | DNS, kết nối, request, resource hay pipeline | Điều chỉnh đúng timeout |
| Số job chạy đồng thời | Tổng tải từ CI/CD | Đặt giới hạn concurrency |
| Quota còn lại | Dung lượng tài nguyên còn được phép | Lập kế hoạch hoặc yêu cầu tăng quota |

Log nên ghi loại API operation, resource address, thời điểm, thời lượng, mã lỗi và số lần retry. Không ghi token, private key, secret hoặc toàn bộ payload có thể chứa dữ liệu nhạy cảm. Dùng request ID do nhà cung cấp trả về để đối chiếu với audit log khi điều tra.

## 10. Quy trình thiết lập an toàn

Một quy trình thực tế để thiết lập mức song song, retry và timeout có thể thực hiện theo các bước:

1. **Xác định dependency graph:** kiểm tra tham chiếu, phụ thuộc tường minh và các nhánh độc lập.
2. **Liệt kê quota và rate limit:** tìm giới hạn theo API, tài khoản, vùng, operation và danh tính gọi.
3. **Đo baseline:** chạy trong môi trường thử nghiệm với mức tải đại diện; ghi thời gian, lỗi và số request nếu có.
4. **Đặt parallelism ban đầu:** chọn mức thận trọng phù hợp với quota và tổng số pipeline có thể chạy đồng thời.
5. **Xác định retry:** phân loại lỗi tạm thời và lỗi vĩnh viễn; dùng backoff, jitter, Retry-After và giới hạn tổng.
6. **Đặt timeout theo lớp:** phân biệt connect/request, resource operation, state lock và pipeline/job.
7. **Thử nghiệm tải tăng dần:** tăng số tài nguyên hoặc parallelism từng bước, theo dõi throttling và thời gian hoàn thành.
8. **Kiểm tra lỗi giữa chừng:** xác minh khả năng chạy lại, state và tài nguyên đã tạo trước khi retry toàn bộ quy trình.
9. **Ghi nhận cấu hình:** lưu các tham số triển khai, lý do chọn và điều kiện cần xem xét lại.
10. **Theo dõi định kỳ:** rà soát quota, thay đổi provider, thời gian provisioning và số pipeline đồng thời.

Trong production, thay đổi giới hạn song song hoặc retry cần được thử nghiệm trên phạm vi nhỏ trước. Một cấu hình chạy tốt với 5 tài nguyên có thể không ổn định với 500 tài nguyên hoặc khi nhiều nhóm cùng triển khai.

## 11. Những lỗi thường gặp

**Tăng parallelism để rút ngắn mọi lần triển khai.** Mức song song cao hơn có thể làm tăng throttling, lỗi từng phần và thời gian retry. Tối ưu dựa trên dữ liệu API và dependency graph.

**Giảm parallelism quá thấp mà không kiểm tra đồ thị.** Nếu phần lớn tài nguyên độc lập, chạy gần như tuần tự làm tăng thời gian tổng. Kiểm tra phụ thuộc trước khi quyết định.

**Dùng depends_on để ép chạy lần lượt.** Điều này làm sai lệch ý nghĩa của đồ thị và giảm khả năng chạy song song. Dùng parallelism hoặc giới hạn job phù hợp cho mục đích điều tiết.

**Retry mọi lỗi.** Lỗi quyền, input không hợp lệ và quota cứng không tự biến mất sau một khoảng chờ. Phân loại lỗi trước khi thử lại.

**Retry không có jitter hoặc giới hạn.** Nhiều runner có thể cùng gửi lại request theo một nhịp, gây thêm tải. Dùng backoff có jitter và tổng thời gian retry hữu hạn.

**Tăng timeout để che lỗi mạng.** Timeout dài không sửa DNS, route, proxy hoặc firewall. Xác định lớp gây lỗi trước khi thay đổi giá trị.

**Nhầm resource timeout với pipeline timeout.** Một resource có thể chờ hợp lý nhưng job bị hủy do giới hạn tổng. Đặt timeout theo từng lớp và bảo đảm chúng tương thích.

**Cho rằng apply thất bại nghĩa là không có tài nguyên nào được tạo.** Một số thao tác đã hoàn tất trước khi lỗi xảy ra hoặc API đã nhận yêu cầu nhưng client timeout. Kiểm tra state, plan và nền tảng trước khi chạy lại.

**Quên tải từ pipeline khác.** Giới hạn song song của một Terraform process không kiểm soát những job khác cùng gọi API. Điều phối concurrency ở cấp CI/CD và tài khoản.

**Force-unlock state khi chỉ thấy job chậm.** Khóa có thể vẫn được một tiến trình đang hoạt động sử dụng. Kiểm tra chủ sở hữu và trạng thái tiến trình trước khi xử lý khóa.

## 12. Ghi nhớ

Đồ thị phụ thuộc xác định những thao tác nào có thể chạy đồng thời. Parallelism giới hạn số thao tác graph đang thực hiện; rate limit và quota của API đặt giới hạn từ phía nhà cung cấp; retry/backoff xử lý lỗi tạm thời; timeout giới hạn thời gian chờ ở từng lớp.

Hãy điều chỉnh các cơ chế này dựa trên dependency graph, dữ liệu throttling, thời gian xử lý, quota và số pipeline cùng hoạt động. Dùng retry có giới hạn, phân biệt lỗi tạm thời với lỗi vĩnh viễn, đặt timeout theo đúng lớp và kiểm tra state sau khi thao tác thất bại. Cách tiếp cận này giúp IaC tận dụng được các nhánh độc lập mà vẫn giữ triển khai ổn định và có thể phục hồi.
