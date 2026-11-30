# Kết nối qua proxy, TLS và các endpoint gửi dữ liệu

Datadog Agent cần gửi dữ liệu từ môi trường vận hành đến các đầu nhận của Datadog. Trong nhiều hệ thống, đường đi này phải qua proxy hoặc chính sách egress; kết nối TLS còn phụ thuộc DNS, chứng thư, đồng hồ và kho CA tin cậy. Một lỗi ở bất kỳ chặng nào có thể khiến dữ liệu chậm hoặc mất dù Agent vẫn đang chạy.

Bài học xây dựng cách đọc đường kết nối, cấu hình proxy ở mức cơ bản và kiểm tra từng lớp. Trọng tâm là chứng minh một loại dữ liệu đã đi đến đúng organization và site, đồng thời giữ việc xác thực TLS hoạt động đúng.

Các ví dụ dùng placeholder hoặc địa chỉ lab. Cần thay bằng thông số thực tế được phép sử dụng, đúng với site, phiên bản Agent và khả năng thu thập đang bật.

## 1. Vẽ đường đi trước khi sửa cấu hình

Có hai nhóm kết nối cần phân biệt:

```mermaid
flowchart LR
    A[Ứng dụng hoặc nguồn dữ liệu] --> L[Đầu nhận hoặc bộ thu thập cục bộ]
    L --> G[Datadog Agent]
    G --> P[Proxy nếu được yêu cầu]
    P --> D[Endpoint tiếp nhận Datadog]
    G -. Đường trực tiếp khi thiết kế cho phép .-> D
```

### 1.1. Kết nối từ nguồn đến Agent

Nguồn có thể là file log, integration endpoint, ứng dụng gửi DogStatsD hoặc thư viện tracing. Những kết nối này diễn ra trong phạm vi host, container, cluster hoặc mạng nội bộ tùy thiết kế.

Ví dụ, DogStatsD thường có đầu nhận UDP ở cổng 8125 và APM thường có đầu nhận TCP ở cổng 8126 khi các khả năng tương ứng được cấu hình. Cổng, socket, địa chỉ lắng nghe và trạng thái bật/tắt thực tế cần được xác nhận trên bản triển khai.

Việc mở đường HTTPS đi Datadog không tự sửa một ứng dụng đang gửi đến sai địa chỉ Agent. Tương tự, thư viện tracing kết nối được Agent chưa chứng minh Agent đã gửi được trace ra ngoài.

### 1.2. Kết nối từ Agent đến nền tảng

Agent có thể dùng các endpoint khác nhau cho metrics, logs, traces, profiles hoặc các khả năng khác. Site xác định phạm vi Datadog cần kết nối, nhưng không có nghĩa mọi loại dữ liệu chỉ gửi vào một hostname duy nhất.

Phần lớn tuyến tiếp nhận dữ liệu thông dụng dùng HTTPS. Các chi tiết về hostname, cổng, giao thức hoặc endpoint bổ sung phụ thuộc tín hiệu và tính năng đang bật. Chính sách mạng phải dựa trên danh sách endpoint phù hợp của triển khai, không chỉ tên miền giao diện web.

### 1.3. Một bản đồ kết nối tối thiểu

| Thành phần gửi | Đích | Mục đích | Có qua proxy không? | Cách xác nhận |
| --- | --- | --- | --- | --- |
| Ứng dụng | Agent hoặc đầu nhận cục bộ | Gửi telemetry nội bộ | Theo thiết kế mạng nội bộ | Trạng thái đầu nhận, lỗi phía ứng dụng |
| Agent | Nguồn integration | Đọc dữ liệu hoặc chạy check | Theo phạm vi nguồn | Kết quả check và quyền truy cập |
| Agent | Proxy egress | Tạo tuyến đi ra | Có nếu tổ chức yêu cầu | Kết nối tới proxy, phản hồi proxy |
| Agent hoặc proxy | Endpoint Datadog | Gửi đúng loại dữ liệu | Tùy tuyến | Trạng thái gửi và dữ liệu mới ở Datadog |
| Thành phần cần phân giải tên | DNS resolver | Xác định địa chỉ đích | Theo hạ tầng | Kết quả phân giải và lỗi DNS |

Bản đồ giúp xác định thành phần nào cần biết hostname và nơi nào có thể chặn đường đi.

## 2. Site, organization và endpoint có vai trò khác nhau

### 2.1. Site phải khớp tổ chức đang dùng

Agent cần cấu hình site phù hợp với organization nhận dữ liệu. Ví dụ dạng cấu hình chung:

```yaml
site: "<DATADOG_SITE>"
env: lab
```

`<DATADOG_SITE>` là chỗ giữ chỗ, không phải giá trị hoạt động. Lấy giá trị site từ thông tin tài khoản và phương thức cài đặt đã chọn.

Thông tin xác thực cũng phải phù hợp với organization đích. Không đổi site tùy ý chỉ vì một endpoint khác dễ kết nối hơn. Điều đó có thể làm đường gửi sai phạm vi hoặc thất bại xác thực.

### 2.2. Giao diện web và endpoint tiếp nhận không cùng mục đích

Truy cập được trang Datadog trong trình duyệt chỉ chứng minh một đường web nhất định hoạt động trong môi trường của trình duyệt. Agent có thể chạy trên máy khác, qua proxy khác, dùng kho CA khác hoặc cần kết nối tới hostname tiếp nhận khác.

Tương tự, firewall cho phép tên miền trang đăng nhập chưa chắc đã cho phép endpoint metrics, logs hay traces.

### 2.3. Lập danh sách endpoint theo chức năng

| Nhóm chức năng | Luồng cần quan tâm |
| --- | --- |
| Metrics và dữ liệu Agent liên quan | Đầu nhận cho dữ liệu số liệu và hoạt động gửi tương ứng |
| Logs | Tuyến tiếp nhận logs được cấu hình |
| APM traces | Tuyến gửi traces từ Agent hoặc đường tích hợp đang dùng |
| Profiles | Đầu nhận profiles khi profiler và tuyến tương ứng được bật |
| Process, container hoặc orchestrator | Các endpoint cần cho tính năng quan sát đó |
| Khả năng bổ sung | Những endpoint được yêu cầu bởi cấu hình và tính năng thực tế |

Bảng mô tả nhóm mục đích, không phải danh sách hostname để đưa nguyên vào firewall. Khi triển khai, cần lấy danh sách chính thức phù hợp với site và phiên bản/khả năng đang dùng, rồi đối chiếu cấu hình cùng trạng thái Agent.

Không suy ra mọi hostname bằng cách thay một phần tên miền theo trí nhớ. Một cấu hình gửi tùy chỉnh cũng có thể khiến tuyến thực tế khác mặc định.

### 2.4. Ghi đè URL thường có phạm vi riêng

Agent và các thành phần có thể có tùy chọn ghi đè điểm đến phục vụ những kiến trúc chuyển tiếp được hỗ trợ. Một tùy chọn của metrics không nên được mặc định là sẽ đổi cả logs, traces và mọi dữ liệu khác.

Khi có URL override, ghi rõ:

- Nó thuộc thành phần hoặc tín hiệu nào.
- Đích đó là Datadog, proxy hay bộ chuyển tiếp chuyên dụng.
- Cơ chế xác thực và TLS ở từng chặng.
- Cách chứng minh dữ liệu cuối cùng đến đúng tổ chức.

## 3. Hiểu cách proxy tham gia kết nối HTTPS

### 3.1. Proxy chuyển tiếp và đường trực tiếp

Nếu hệ thống yêu cầu egress qua proxy, Agent cần kết nối được đến proxy trước. Proxy sau đó xử lý việc kết nối đến endpoint đích theo chính sách mạng.

```text
Agent → proxy → endpoint Datadog
```

Đường trực tiếp có dạng:

```text
Agent → endpoint Datadog
```

Hai đường có thể khác nhau về phân giải DNS, firewall, xác thực và chứng thư được nhìn thấy. Một phép thử đi trực tiếp thành công chưa chứng minh tuyến proxy hoạt động, và kết quả ngược lại cũng vậy.

### 3.2. HTTP CONNECT cho đích HTTPS

Với một HTTP proxy hỗ trợ CONNECT, Agent yêu cầu proxy mở một đường hầm đến đích HTTPS. Sau khi proxy chấp nhận, phiên TLS đến đích có thể chạy qua đường hầm đó.

Vì vậy, cấu hình proxy có URL bắt đầu bằng `http://` cho lưu lượng đích HTTPS không tự có nghĩa payload gửi đến Datadog đang được truyền dưới dạng HTTP không mã hóa. Cần phân biệt giao thức kết nối tới proxy với giao thức của đích bên trong đường hầm.

Mức bảo vệ của từng chặng phụ thuộc thiết kế thực tế, bao gồm việc proxy có yêu cầu kênh bảo vệ riêng hoặc có thực hiện kiểm tra TLS hay không.

### 3.3. Proxy có kiểm tra TLS

Một số proxy doanh nghiệp kết thúc TLS từ phía Agent rồi thiết lập kết nối TLS mới đến đích. Agent khi đó có thể thấy chứng thư do CA nội bộ ký thay vì chuỗi chứng thư từ đích gốc.

Thiết kế này yêu cầu Agent tin cậy đúng CA nội bộ theo phương thức được hỗ trợ. Nó cũng thay đổi nơi có thể thấy nội dung telemetry và thông tin xác thực trong đường đi. Cần hiểu và sử dụng đúng kiến trúc được tổ chức lựa chọn.

Không xử lý lỗi chứng thư bằng cách tắt xác thực TLS cho mọi đích. Cần tìm đúng nguyên nhân: CA chưa có, hostname không khớp, chứng thư hết hạn, đồng hồ sai hay proxy trả về nội dung khác.

## 4. Cấu hình proxy cơ bản cho Agent

Ví dụ một phần `datadog.yaml` cho môi trường lab:

```yaml
site: "<DATADOG_SITE>"
env: lab

proxy:
  http: http://proxy.lab.internal:3128
  https: http://proxy.lab.internal:3128
  no_proxy:
    - localhost
    - 127.0.0.1
```

`proxy.lab.internal` và cổng 3128 là ví dụ; thay bằng proxy được phép dùng. Chỉ áp dụng các mục cần thiết cho đường triển khai thực tế.

Trong ví dụ, giá trị của `https` chỉ proxy dành cho các kết nối HTTPS, không tự khẳng định proxy đó dùng TLS ở chặng kết nối ban đầu. Cách proxy được hỗ trợ và các ngoại lệ cho từng thành phần cần được đối chiếu với bản Agent cùng tính năng đang triển khai.

### 4.1. Ý nghĩa của no_proxy

`no_proxy` mô tả những đích không đi qua proxy theo cách cơ chế tương ứng xử lý danh sách. Nó hữu ích cho các kết nối cục bộ hoặc nội bộ cần đi trực tiếp.

Không coi `no_proxy` là một quyền firewall. Bỏ qua proxy chỉ thay tuyến của máy khách; đường trực tiếp vẫn phải được mạng cho phép.

Cũng không thêm toàn bộ endpoint Datadog vào ngoại lệ khi chính sách yêu cầu gửi qua proxy. Làm vậy có thể khiến Agent đi vào một tuyến không hoạt động hoặc ngoài thiết kế.

Cách khớp hostname, miền và địa chỉ trong danh sách ngoại lệ có thể phụ thuộc thành phần và cấu hình. Dùng giá trị đủ rõ, kiểm chứng tuyến thực tế, tránh giả định mọi dạng wildcard hoặc ký hiệu đều được hiểu giống nhau.

### 4.2. Proxy cần xác thực

Nếu proxy yêu cầu xác thực, cần dùng phương thức mà cả Agent và proxy hỗ trợ. Thông tin này được cấp bằng cơ chế bí mật phù hợp, không ghi trong ví dụ công khai hay đưa vào lịch sử mã nguồn.

Thông tin xác thực nằm trong URL có thể xuất hiện ở file cấu hình, môi trường, thông báo lỗi hoặc lệnh chẩn đoán. Cần lựa chọn cách cấp và cách chia sẻ đầu ra chẩn đoán theo thiết kế quản lý bí mật của môi trường.

Proxy trả lỗi xác thực không đồng nghĩa API key Datadog sai. Hai lớp xác thực phục vụ hai đích khác nhau.

### 4.3. Biến môi trường và service đang chạy

Cách triển khai có thể cung cấp proxy qua biến môi trường được Agent hỗ trợ thay vì file tĩnh. Cần kiểm tra biến nào được áp dụng cho thành phần nào và cấu hình đang có hiệu lực.

Đặt một biến trong terminal không tự thay đổi môi trường của Agent đang chạy dưới service manager hoặc trong container khác. Cập nhật phải đi qua nguồn cấu hình khởi chạy Agent, sau đó được áp dụng theo quy trình triển khai.

Nếu file cấu hình và biến môi trường cùng chứa giá trị, xác nhận giá trị hiệu lực. Không chẩn đoán chỉ từ một bản `datadog.yaml` trong repository.

## 5. TLS: những điều phải xác nhận

### 5.1. Bốn nhóm kiểm tra cơ bản

| Nhóm | Câu hỏi |
| --- | --- |
| Danh tính đích | Chứng thư có khớp hostname mà máy khách đang kết nối không? |
| Chuỗi tin cậy | Máy khách có xây được chuỗi chứng thư đến CA được tin cậy không? |
| Thời gian hiệu lực | Chứng thư có hợp lệ theo đồng hồ của máy khách không? |
| Tương thích và thương lượng | Máy khách, proxy và đích có thiết lập được phiên TLS theo cấu hình không? |

Lỗi TLS xảy ra trước hoặc trong quá trình thiết lập kênh bảo vệ, khác với việc đích đã nhận HTTP request rồi từ chối API key.

### 5.2. SNI và hostname

Các hạ tầng có thể phục vụ nhiều hostname qua cùng địa chỉ. Máy khách cần dùng hostname đích phù hợp để thương lượng và kiểm tra chứng thư.

Kết nối trực tiếp tới một địa chỉ IP rồi bỏ kiểm tra hostname không mô phỏng đúng một phiên gửi đến hostname. Cũng không nên cố định IP của một hostname thay đổi theo hạ tầng mà chưa có cơ chế được hỗ trợ.

Khi thiết kế firewall, dùng danh sách hostname/phạm vi theo hướng dẫn của hệ thống thay vì giữ một IP được tra ở một thời điểm làm giả định lâu dài.

### 5.3. Kho CA của Agent có thể khác công cụ thử

Trình duyệt, công cụ dòng lệnh, Agent và container có thể dùng kho chứng thư khác nhau. Do đó, trình duyệt tin một CA nội bộ chưa chứng minh Agent cũng tin CA đó.

Nếu cần bổ sung CA, dùng phương thức được thành phần hỗ trợ, xác nhận đúng bundle hoặc vị trí tin cậy và cách áp dụng cấu hình. Một bundle tùy chỉnh không đầy đủ có thể làm hỏng những kết nối khác trước đó vẫn hoạt động.

Cần kiểm tra cả chặng tới proxy nếu dùng proxy HTTPS và chặng tới đích hoặc chặng được proxy kiểm tra TLS. Các lỗi có thể phát sinh ở những quan hệ tin cậy khác nhau.

### 5.4. Đồng hồ sai có thể làm TLS thất bại

Nếu đồng hồ của host hoặc môi trường quá lệch, chứng thư có thể bị xem là chưa có hiệu lực hoặc đã hết hạn. Đồng hồ sai cũng làm timestamp telemetry sai, gây khó khăn ngay cả khi kết nối đã hoạt động.

Khi gặp lỗi thời hạn chứng thư bất thường, đối chiếu giờ hệ thống với nguồn thời gian của hạ tầng trước khi thay đổi chính sách tin cậy.

### 5.5. Giữ xác thực TLS trong quá trình sửa lỗi

Một tùy chọn bỏ kiểm tra chứng thư có thể làm triệu chứng biến mất nhưng đồng thời bỏ mất kiểm tra danh tính của đích. Nó không xác nhận CA hoặc hostname đã được sửa đúng.

Hướng xử lý là sửa nguyên nhân và chạy lại với xác thực đầy đủ. Đầu ra cuối cùng cần chứng minh đúng endpoint, đúng tuyến và chuỗi tin cậy hợp lệ.

## 6. Chẩn đoán kết nối theo từng lớp

Chẩn đoán nên thực hiện từ môi trường gần với Agent nhất có thể: cùng host, container hoặc namespace mạng thích hợp. Công cụ bên ngoài chỉ cung cấp bằng chứng cho vị trí nơi công cụ đó chạy.

### Bước 1: xác định cấu hình và tuyến dự kiến

Ghi lại:

- Site và organization đích.
- Loại dữ liệu đang bị thiếu.
- Endpoint hoặc nhóm endpoint liên quan theo cấu hình.
- Proxy có được yêu cầu không.
- Những ngoại lệ nào được áp dụng.
- Agent và thành phần gửi đang chạy ở đâu.
- Có URL override hoặc bộ chuyển tiếp trung gian không.

Đừng kiểm tra một endpoint thuận tiện nhưng không thuộc tuyến đang lỗi.

### Bước 2: kiểm tra DNS đúng vị trí

Ví dụ trên Windows:

```powershell
Resolve-DnsName '<INGESTION_HOST>'
```

Thay placeholder bằng hostname cụ thể đã xác định. Với đường proxy, proxy có thể tham gia phân giải đích theo cơ chế của nó; máy Agent còn cần phân giải hostname proxy nếu dùng tên.

Kết quả DNS chỉ chứng minh phân giải ở vị trí đó. Nó chưa chứng minh TCP, TLS hoặc quyền gửi dữ liệu.

### Bước 3: kiểm tra kết nối đến chặng kế tiếp

Nếu Agent phải đi qua proxy, chặng kế tiếp cần kiểm tra là proxy:

```powershell
Test-NetConnection -ComputerName '<PROXY_HOST>' -Port 3128
```

Thay cổng theo proxy thực tế. Nếu đi trực tiếp, kiểm tra hostname và cổng của endpoint phù hợp.

TCP kết nối được chưa chứng minh proxy cho phép CONNECT đến Datadog hoặc TLS có thể xác thực. Nếu TCP thất bại, kiểm tra tuyến mạng, firewall, địa chỉ lắng nghe và trạng thái proxy trước.

### Bước 4: kiểm tra đường HTTP/TLS qua đúng proxy

Ví dụ dùng curl trong môi trường có công cụ đó:

```bash
curl \
  --proxy "http://<PROXY_HOST>:3128" \
  --connect-timeout 5 \
  --max-time 10 \
  --head "https://<INGESTION_HOST>/"
```

Trên Windows có thể gọi `curl.exe` để tránh nhầm với alias của shell. Các placeholder phải được thay bằng đích đã xác định. Không thêm khóa thật vào lệnh chỉ để thử bắt tay TLS.

Request HEAD vào đường dẫn gốc có thể nhận phản hồi không thành công ở tầng ứng dụng vì đó không phải thao tác ingest hợp lệ. Nếu TLS đã xác thực và có phản hồi HTTP từ đúng chặng, kết quả đó hữu ích cho việc kiểm tra mạng/TLS, nhưng chưa chứng minh payload Datadog được chấp nhận.

Nếu có biến proxy hoặc ngoại lệ trong môi trường của công cụ, cần biết chúng ảnh hưởng tuyến thế nào. Công cụ thử và Agent vẫn có thể dùng thư viện hoặc kho CA khác nhau.

### Bước 5: kiểm tra TLS trực tiếp khi tuyến cho phép

Trong môi trường có OpenSSL và được phép kết nối trực tiếp, có thể kiểm tra hostname cùng chuỗi tin cậy:

```bash
openssl s_client \
  -connect "<INGESTION_HOST>:443" \
  -servername "<INGESTION_HOST>" \
  -verify_return_error </dev/null
```

Lệnh minh họa một kết nối trực tiếp; nó không thay thế phép thử qua proxy khi đường thực tế yêu cầu proxy. Kết quả còn phụ thuộc kho CA mà OpenSSL dùng.

Ưu tiên đọc hostname, bên cấp chứng thư, thời hạn và kết quả xác minh. Không nhập một chứng thư bất kỳ vào kho tin cậy chỉ vì nó xuất hiện trong một phiên kết nối đang lỗi.

### Bước 6: kiểm tra trạng thái Agent và đường gửi

Với cách cài đặt Linux thông dụng:

```bash
sudo datadog-agent status
```

Tìm phần liên quan đến loại dữ liệu đang xét: trạng thái forwarder, logs, tracing hoặc thành phần được bật. Kiểm tra lỗi gửi, retry, phản hồi từ đích và việc dữ liệu mới có đang được xử lý.

Tên lệnh và cách gọi khác nhau theo hệ điều hành hoặc cách đóng gói. Đầu ra có thể chứa thông tin cấu hình và hạ tầng; kiểm tra phạm vi trước khi chia sẻ.

### Bước 7: kiểm chứng dữ liệu đầu cuối

Tạo một điểm dữ liệu thử không nhạy cảm theo đường đang kiểm tra, sau đó tìm trong đúng organization và khoảng thời gian.

- Với logs, dùng một bản ghi có dấu nhận diện trong trường chi tiết phù hợp.
- Với metrics, dùng phép thử có tên và tập tag ổn định, tránh tag riêng cho mỗi request.
- Với traces, tạo request được instrument và kiểm tra chính sách lấy mẫu hoặc lưu giữ khi tìm dữ liệu.

Chỉ khi dữ liệu mới xuất hiện đúng ngữ cảnh mới có bằng chứng về đường gửi đầu cuối. Một phản hồi TLS tốt hoặc một bộ đếm gửi thành công là bằng chứng ở một chặng.

## 7. Đọc lỗi theo nơi phát sinh

| Dấu hiệu | Hướng điều tra | Điều chưa nên kết luận |
| --- | --- | --- |
| Không phân giải được tên | DNS, hostname, vị trí resolver | API key sai |
| Kết nối bị từ chối | Đích/cổng, dịch vụ lắng nghe, chính sách mạng | Dữ liệu đã tới intake và bị loại |
| Kết nối timeout | Tuyến, firewall, proxy, đích chậm hoặc không phản hồi | Một nguyên nhân duy nhất chỉ từ chữ timeout |
| Proxy authentication required, thường thấy 407 | Xác thực proxy và cách Agent cung cấp thông tin | API key Datadog bị từ chối |
| Không cho phép CONNECT | Chính sách proxy, hostname/cổng đích | YAML integration của nguồn chắc chắn sai |
| Certificate verify failed | CA, hostname, thời gian, proxy kiểm tra TLS | Cần tắt xác thực TLS |
| HTTP 403 | Xác định ai trả: proxy, gateway hay intake; kiểm tra quyền và chính sách | Chắc chắn lỗi ở Datadog hoặc chắc chắn lỗi API key |
| HTTP 404/405 từ phép HEAD thử | Đường dẫn hoặc phương thức không phù hợp | Không có kết nối mạng/TLS |
| HTTP 429 | Giới hạn ở chặng trả phản hồi, tốc độ gửi và retry | Mọi dữ liệu đều đã mất |
| HTTP 5xx | Chặng phát sinh, lỗi tạm thời và hành vi retry | Chỉ cần restart Agent là nguyên nhân đã được sửa |

Thông báo cần được đặt trong ngữ cảnh. Một proxy có thể trả trang lỗi HTML thay vì phản hồi mong muốn từ endpoint; HTTP status nhìn thấy không luôn do hệ thống đích phát ra.

## 8. Một tín hiệu khỏe chưa chứng minh tất cả khỏe

Giả sử metrics host vẫn cập nhật nhưng logs không đến. Điều này có thể xảy ra vì:

- Logs chưa được bật hoặc nguồn không đọc được.
- Tuyến logs dùng endpoint hoặc cấu hình khác.
- Proxy/firewall chưa cho phép tuyến đó.
- Chính sách xử lý hoặc lưu giữ làm dữ liệu không xuất hiện trong truy vấn.
- Bộ lọc service, môi trường hoặc thời gian chưa đúng.

Tương tự, Agent nhận trace cục bộ nhưng không gửi được ra ngoài là một lỗi khác với thư viện tracing không kết nối được Agent.

Cần lập kết quả theo từng tuyến:

| Tuyến | Nhận tại Agent | Gửi ra ngoài | Có thể truy vấn |
| --- | --- | --- | --- |
| Metrics host | Có/không/chưa biết | Có/không/chưa biết | Có/không/chưa biết |
| Logs ứng dụng | Có/không/chưa biết | Có/không/chưa biết | Có/không/chưa biết |
| APM traces | Có/không/chưa biết | Có/không/chưa biết | Có/không/chưa biết |
| Profiles nếu bật | Có/không/chưa biết | Có/không/chưa biết | Có/không/chưa biết |

Ghi “chưa biết” khi chưa có bằng chứng tốt hơn việc dùng trạng thái chung của Agent để điền “có” cho mọi dòng.

## 9. Độ trễ, bộ đệm và retry khi mạng không ổn định

Proxy chậm hoặc lỗi mạng tạm thời có thể khiến dữ liệu nằm chờ, bị gửi lại hoặc bị bỏ khi vượt giới hạn. Hành vi cụ thể phụ thuộc loại dữ liệu, thành phần và cấu hình.

Không giả định Agent luôn lưu bền vững toàn bộ telemetry cho đến khi kết nối phục hồi. Cần biết hoặc quan sát:

- Hàng đợi đang tăng hay giảm.
- Số lần gửi lại và phản hồi lỗi.
- Dữ liệu bị bỏ do giới hạn nếu thành phần có thông tin đó.
- Độ trễ từ thời điểm phát sinh đến khi có thể truy vấn.
- Tài nguyên CPU, bộ nhớ hoặc đĩa của thành phần gửi.

Khi tuyến mạng phục hồi, một lượng dữ liệu cũ có thể đến muộn. Dashboard và monitor cần được đọc cùng timestamp sự kiện và các cửa sổ đánh giá. Độ trễ đánh giá có thể giúp khi dữ liệu thường đến chậm, nhưng không khôi phục được dữ liệu đã mất.

## 10. Áp dụng thay đổi mạng và chứng thư có kiểm chứng

Một thay đổi proxy, CA hoặc endpoint có thể ảnh hưởng nhiều loại dữ liệu cùng lúc. Nên có phạm vi thử nhỏ và tiêu chí xác nhận rõ.

Quy trình minh họa:

1. Ghi lại cấu hình nguồn, site, tuyến proxy và những tín hiệu đang hoạt động.
2. Chuẩn bị thay đổi tại đúng lớp quản lý: file, service environment, container hoặc công cụ triển khai.
3. Xác định cách áp dụng mà Agent và thành phần liên quan hỗ trợ.
4. Thử một Agent hoặc một nhóm nhỏ nếu hệ thống cho phép.
5. Kiểm tra DNS, chặng proxy/TCP, TLS và trạng thái gửi theo tuyến.
6. Tạo dữ liệu mới cho các tín hiệu quan trọng.
7. Xác nhận dữ liệu đến đúng organization với timestamp và tag đúng.
8. Mở rộng khi tiêu chí đã đạt; nếu thất bại, khôi phục cấu hình theo quy trình.

Khi thay CA hoặc proxy, cần có kế hoạch cho thời hạn chứng thư và lần thay tiếp theo. Một cấu hình chỉ hoạt động với bundle cũ nhưng không có chủ sở hữu sẽ dễ trở thành sự cố ở lần gia hạn.

Các nguồn cấu hình như repository, chart hoặc công cụ quản lý máy phải được cập nhật cùng thay đổi. Sửa trực tiếp một file trong container đang chạy có thể mất tác dụng khi workload được tạo lại.

## 11. Ví dụ điều tra: metrics có, traces không có

Giả sử một Agent chạy trên máy lab, metrics host vẫn cập nhật nhưng trace mới không xuất hiện sau khi mạng chuyển sang proxy bắt buộc.

### Quan sát ban đầu

- Ứng dụng đã bật instrumentation.
- Đầu nhận cục bộ của Agent có dấu hiệu nhận dữ liệu tracing.
- Metrics tiếp tục xuất hiện trong Datadog.
- Thành phần gửi tracing báo lỗi kết nối hoặc phản hồi từ proxy.

### Thu hẹp giả thuyết

Metrics hoạt động chứng minh một tuyến gửi nhất định còn hoạt động. Nó chưa chứng minh endpoint tracing cũng được phép.

Nhóm kiểm tra endpoint thực tế của tracing theo site và cấu hình, rồi đối chiếu chính sách proxy. Nếu proxy chưa cho phép đích đó, sửa đúng phạm vi. Nếu lỗi là chứng thư, kiểm tra CA và tuyến TLS của thành phần tracing thay vì chỉ sửa phần metrics.

### Xác nhận sau sửa

Tạo một request thử mới, ghi lại thời gian và service/env/version. Kiểm tra thành phần tracing hết lỗi liên quan, sau đó tìm trace theo cách phù hợp với chính sách dữ liệu đang dùng.

Nếu trace chưa xuất hiện, tiếp tục kiểm tra lấy mẫu, lưu giữ, truy vấn và khoảng thời gian. Kết nối mạng đã được sửa là một kết quả có giá trị, nhưng còn cần chứng minh dữ liệu cụ thể đã đi hết tuyến.

## 12. Bài thực hành lập bản đồ và kiểm tra egress

Trong môi trường học được phép:

1. Xác định site, organization và vị trí Agent.
2. Chọn hai tín hiệu đang bật, chẳng hạn metrics host và logs ứng dụng.
3. Ghi danh sách endpoint cần thiết theo triển khai thực tế, không dùng hostname suy đoán.
4. Vẽ tuyến trực tiếp hoặc qua proxy cho mỗi tín hiệu.
5. Kiểm tra nơi cấp proxy, ngoại lệ và thông tin xác thực.
6. Xác định Agent dùng kho CA hoặc cơ chế tin cậy nào; nếu có kiểm tra TLS, ghi rõ chặng liên quan.
7. Thực hiện các phép kiểm tra mạng/TLS phù hợp mà không bỏ xác thực chứng thư.
8. Tạo dữ liệu không nhạy cảm và xác nhận đầu cuối cho từng tín hiệu.
9. Ghi một tình huống lỗi giả định và ranh giới kiểm tra đầu tiên.
10. Mô tả cách khôi phục cấu hình nếu thay đổi làm mất dữ liệu.

Đầu ra là bản đồ kết nối cùng bằng chứng cho từng chặng: Agent tiếp cận được nơi tiếp theo, TLS xác thực đúng và dữ liệu mới xuất hiện ở Datadog. Khi nắm được cách kiểm tra này, người học có thể xử lý lỗi proxy, chứng thư và endpoint theo phạm vi cụ thể, thay vì dựa vào việc một trang web mở được hoặc một tiến trình vẫn đang chạy.