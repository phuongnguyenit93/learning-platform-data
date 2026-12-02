# API tests cho HTTP, DNS, TCP, SSL và gRPC theo hỗ trợ

Một endpoint có thể nhận kết nối TCP nhưng trả lỗi ứng dụng. Một API có thể trả HTTP 200 trong khi nội dung sai. Một chứng chỉ có thể còn hạn nhưng tên miền đang trỏ tới địa chỉ không mong muốn. Muốn kiểm thử tổng hợp có ích, cần chọn đúng lớp giao thức và diễn đạt rõ điều kiện thành công.

Bài học thuộc chương **Kiểm thử tổng hợp**, hướng dẫn thiết kế Datadog Synthetic API tests cho HTTP, DNS, TCP, SSL/TLS và gRPC theo khả năng hỗ trợ của từng loại test. Nội dung kết hợp assertions, vị trí chạy, thời gian chờ, cảnh báo và cách nối bằng chứng với logs, APM, metrics để điều tra. Các tên dịch vụ, domain, địa chỉ, hợp đồng và ngưỡng trong bài là ví dụ tự dựng; không phải endpoint để gửi lưu lượng thử. Bài viết không tạo hoặc chạy test trên hệ thống thật.

## 1. Synthetic API test kiểm tra một hợp đồng từ một vị trí

Synthetic Monitoring tạo các yêu cầu hoặc hành động mô phỏng để kiểm tra hệ thống chủ động. Datadog cung cấp nhiều loại API test, trong đó có năm loại của bài này; API test đơn và multistep test có mục tiêu khác nhau. Xem [Getting Started with API Tests](https://docs.datadoghq.com/getting_started/synthetics/api_test/).

Một phát biểu kiểm thử tốt có dạng:

```text
Từ vị trí L, theo lịch F,
phát yêu cầu R tới đích D với danh tính thử nghiệm I;
coi lần chạy đạt nếu các điều kiện A đều thỏa mãn;
phân tích hoặc cảnh báo theo chính sách P.
```

Đây là hợp đồng quan sát. Kết quả pass chỉ nói rằng yêu cầu đã chọn thỏa điều kiện từ vị trí và thời điểm đó. Nó không chứng minh mọi người dùng, mọi DNS resolver, mọi thao tác nghiệp vụ hoặc mọi phiên bản ứng dụng đều hoạt động tốt.

Ví dụ, một GET đọc danh mục chạy mỗi vài phút có thể phát hiện endpoint không phản hồi khi website chưa có khách truy cập. Nó không kiểm tra được toàn bộ tương tác trình duyệt như nút bấm, JavaScript, bố cục hay tình trạng đăng nhập của người dùng thật.

Đặt Synthetic cạnh RUM và APM: Synthetic cho một phép đo có chủ đích; RUM cho trải nghiệm quan sát được từ người dùng; APM giải thích phần backend đã được instrument. Ba tín hiệu bổ sung phạm vi quan sát cho nhau.

## 2. Chọn loại test theo câu hỏi cần trả lời

| Loại test | Câu hỏi trực tiếp | Đầu vào trọng tâm | Kết luận không nên suy ra chỉ từ test này |
| --- | --- | --- | --- |
| HTTP | Endpoint trả response đúng hợp đồng và đủ nhanh không? | URL, method, headers, auth, body | Toàn bộ giao diện web hoạt động |
| DNS | Resolver được chọn trả bản ghi mong đợi đủ nhanh không? | Domain, DNS server/port, assertions bản ghi | API phục vụ nội dung đúng |
| TCP | Thiết lập kết nối tới host:port có được không? | Host, port, timeout | Giao thức ứng dụng và nghiệp vụ đều tốt |
| SSL | TLS handshake và chứng chỉ có đáp ứng điều kiện không? | Host, port, server name, chính sách TLS/cert | Đã kiểm toán đầy đủ bảo mật TLS |
| gRPC | Unary RPC hoặc health check được hỗ trợ có đạt không? | Host:port, service/method, schema hoặc health service | Mọi RPC và streaming đều hoạt động |

Các loại trên là những phép thử riêng, không phải một thang thay thế nhau. Khi HTTP đã bao gồm việc lấy dữ liệu qua HTTPS, DNS/TCP/TLS tests vẫn có thể hữu ích để khoanh lớp hỏng; không nhất thiết tạo mọi loại cho mọi endpoint.

Ví dụ, ưu tiên HTTP để giám sát hợp đồng đọc danh mục, SSL để theo dõi hạn chứng chỉ trước khi có sự cố, và DNS test riêng khi việc chuyển bản ghi cần quan sát theo resolver. Chọn bằng nhu cầu phát hiện và người có thể xử lý kết quả.

## 3. Ghi một bản thiết kế trước khi cấu hình

Mẫu sau là kế hoạch tự dựng, không phải JSON/YAML nhập trực tiếp vào Datadog:

```text
Tên: lab-catalog-http-read
Mục đích: Đọc được mặt hàng giả qua API danh mục
Owner: Nhóm catalog
Phạm vi: env:lab, service:catalog-api, team:catalog
Đích: GET /synthetic/catalog/items/synthetic-item-001
Danh tính: Tài khoản hoặc token lab chỉ có quyền đọc cần thiết
Vị trí: Một location có đường mạng tới endpoint lab
Timeout request: 5 giây, ngưỡng response time: 800 ms
Điều kiện: HTTP 200; JSON đúng trường item; available đúng kỳ vọng
Lịch: 5 phút/lần trong cửa sổ lab đã thống nhất
Dữ liệu: Chỉ mặt hàng giả ổn định
Khi kết thúc: Pause test hoặc giữ theo quyết định owner
```

Timeout, ngưỡng và lịch ở đây chỉ minh họa, không phải mặc định hoặc khuyến nghị chung của Datadog. Chúng phải phù hợp với hợp đồng và điều kiện mạng của hệ thống học viên.

Tên test nên cho biết mục tiêu, còn tag ổn định giúp lọc theo môi trường, service và nhóm. Không đưa token, email khách hàng hoặc ID duy nhất của mỗi lần chạy vào tên/tag để mô tả test.

Nếu chưa xác định một lần fail đòi hỏi hành động gì, bổ sung mục đích và owner trước. Một test tạo kết quả đều đặn nhưng không ai biết nó đang bảo vệ điều gì sẽ khó vận hành khi số lượng test tăng lên.

## 4. Vị trí chạy là một phần của hợp đồng

Managed location phù hợp với phép đo tới đích có thể truy cập từ vị trí đó. Private location cho phép chạy worker trong mạng có đường tới endpoint nội bộ. Worker nhận cấu hình và gửi kết quả về Datadog; khả năng tới đích vẫn phụ thuộc mạng, DNS và chính sách tại nơi worker chạy. Xem [Run Synthetic Tests from Private Locations](https://docs.datadoghq.com/synthetics/platform/private_locations/).

```mermaid
flowchart LR
    ML[Managed location] --> EDGE[Đích public hoặc edge cho phép]
    PL[Private location trong mạng lab] --> INT[Endpoint nội bộ]
    DD[Datadog quản lý cấu hình] --> PL
    PL -->|Kết quả chạy| DD
    ML -->|Kết quả chạy| DD
```

Không dùng URL `localhost` của máy học viên rồi giả định managed location sẽ gọi vào máy đó. Tên host và địa chỉ được diễn giải từ môi trường thực thi test; loopback ở worker là loopback của chính worker.

Khi chọn nhiều location, hỏi chúng đại diện đường mạng nào: người dùng ngoài internet, mạng doanh nghiệp, một vùng cloud hay mạng gần backend. Hai location cùng bị ảnh hưởng bởi một egress proxy không tạo ra hai bằng chứng độc lập hoàn toàn.

Với endpoint nội bộ, kiểm tra thêm resolver và phiên bản worker hỗ trợ tính năng cần dùng. Không đưa endpoint nội bộ ra public chỉ để thuận tiện tạo test; chọn nơi chạy có quyền truy cập phù hợp với kiến trúc lab.

## 5. HTTP: kiểm tra nội dung, trạng thái và thời gian

HTTP test hỗ trợ kiểm tra response qua status code, header, body và response time; các điều kiện body có thể dùng JSONPath hoặc JSON Schema theo lựa chọn hỗ trợ. Xem [HTTP Testing](https://docs.datadoghq.com/synthetics/api_tests/http_tests/).

Giả sử API đọc mặt hàng lab có response dự kiến do nhóm định nghĩa:

```json
{
  "itemId": "synthetic-item-001",
  "available": true,
  "source": "catalog"
}
```

Tạo nhóm điều kiện logic sau trong giao diện assertions, chọn operator và kiểu dữ liệu tương ứng:

| Điều kiện của ví dụ | Mục đích |
| --- | --- |
| Status code bằng 200 | Bắt response không theo status thành công dự kiến |
| Header `content-type` chứa `application/json` | Cho phép tham số charset nhưng vẫn kiểm tra loại nội dung |
| JSONPath `$.itemId` bằng `synthetic-item-001` | Xác nhận đúng đối tượng lab |
| JSONPath `$.available` bằng boolean `true` | Xác nhận một thuộc tính nghiệp vụ đã thống nhất |
| Response time nhỏ hơn 800 ms | Phát hiện chậm theo ngưỡng minh họa |

Đây là bộ assertion do người học thiết kế, không phải kết quả quan sát được. Đừng lấy response hiện tại làm chuẩn một cách máy móc: endpoint trả một trang đăng nhập HTTP 200 vẫn có thể tạo assertion sai nếu chấp nhận nguyên response ấy.

Với dữ liệu động, kiểm tra trường ổn định, kiểu dữ liệu và quan hệ có ý nghĩa. Không buộc timestamp của mọi response bằng timestamp lúc tạo test. Không kiểm tra hash toàn bộ body nếu payload có trường đổi hợp lệ ở mỗi lần gọi.

Endpoint health cần hợp đồng rõ: nó chứng minh process sống, dependency sẵn sàng hay khả năng đọc dữ liệu? Một body `ok` không tự chứng minh những dependency mà endpoint không kiểm tra.

## 6. HTTP: giữ chính sách redirect, auth và TLS rõ ràng

HTTP test có các tùy chọn như follow redirects, timeout, headers, auth và kiểm tra chứng chỉ. Assertions được thêm từ response xem trước cần được rà lại theo mục tiêu. Xem [cấu hình HTTP test](https://docs.datadoghq.com/synthetics/api_tests/http_tests/).

Nếu mục tiêu là API trả trực tiếp JSON ở URL cố định, redirect bất ngờ có thể là tín hiệu cần phát hiện. Nếu mục tiêu cho phép redirect, xác định rõ response cuối nào được chấp nhận. Việc đi tới một trang login và nhận 200 không chứng minh API đã phục vụ người gọi có quyền.

Lỗi 401/403 có thể là credential thử hết hạn, scope thiếu hoặc hệ thống xác thực đang gặp vấn đề. Ghi lại danh tính và cách cấp credential để phân biệt với lỗi endpoint. Không đổi kỳ vọng thành chấp nhận mọi status chỉ để test chuyển xanh.

Đối với HTTPS, giữ việc kiểm tra chứng chỉ phù hợp với người dùng mục tiêu. Bỏ qua lỗi chứng chỉ có thể dùng trong một chẩn đoán lab tách biệt có giải thích, nhưng không được dùng kết quả đó làm bằng chứng endpoint có chứng chỉ hợp lệ.

API HTTP test không phải trình duyệt chạy JavaScript. Một endpoint qua được phép thử HTTP không chứng minh browser vượt qua CORS, render đúng hay giữ phiên đăng nhập đúng. Chọn Browser test cho câu hỏi trải nghiệm cần môi trường browser.

## 7. DNS: chỉ rõ domain, resolver và bản ghi kỳ vọng

DNS test hỗ trợ các điều kiện cho A, AAAA, CNAME, MX, NS và TXT; có thể yêu cầu ít nhất một bản ghi hoặc mọi bản ghi được trả về thỏa điều kiện. SOA không được hỗ trợ trong loại test này theo [DNS Testing](https://docs.datadoghq.com/synthetics/api_tests/dns_tests/).

Ghi rõ DNS server và port khi mục tiêu phụ thuộc resolver. Đừng giả định giá trị resolver mặc định của test giống cấu hình DNS trên laptop hoặc container ứng dụng. Với DNS nội bộ, location và resolver cần cùng tiếp cận được vùng DNS phù hợp.

Hai câu hỏi sau cần được giữ riêng:

- Resolver nội bộ có trả tên service nội bộ theo mong đợi không?
- Resolver được người dùng public sử dụng có thấy bản ghi public mong đợi không?

Một tên miền split-horizon có thể trả đáp án khác nhau một cách hợp lệ ở hai phía. Test fail vì đối chiếu đáp án public với resolver nội bộ là lỗi thiết kế kỳ vọng, chưa phải sự cố DNS.

Đối với CDN, DNS có thể thay đổi theo vị trí và thời gian. Chỉ cố định IP khi hợp đồng quản lý đòi hỏi IP đó; nếu hạ tầng cho phép một tập địa chỉ hoặc tên đích, diễn đạt điều kiện phù hợp với tập hợp được phép.

## 8. DNS: “có một đáp án đúng” khác “không có đáp án ngoài tập”

Giả sử một domain lab phải trả A record trong tập hai IP minh họa `198.51.100.21` và `198.51.100.22`. Đây là địa chỉ dành cho tài liệu, không phải đích để thực hành kết nối.

| Đáp án nhận được | Ít nhất một IP thuộc tập | Mọi IP thuộc tập |
| --- | --- | --- |
| Chỉ `.21` | Đạt | Đạt |
| `.21` và `.22` | Đạt | Đạt |
| `.21` và một IP ngoài tập | Đạt | Không đạt |
| Chỉ một IP ngoài tập | Không đạt | Không đạt |

Hai điều kiện nói những điều khác nhau. Nếu mục tiêu cấm đáp án ngoài tập, chỉ yêu cầu “ít nhất một” sẽ bỏ sót đáp án lẫn sai. Nếu muốn xác nhận domain có bản ghi A hợp lệ, kiểm tra rõ sự hiện diện của đáp án cần thiết; đừng suy luận từ một điều kiện áp dụng lên tập rỗng.

Khi dùng regex để biểu diễn tập địa chỉ trong ví dụ, mẫu cần phân biệt dấu chấm với ký tự bất kỳ và cần ràng buộc toàn giá trị:

```text
^(198\.51\.100\.21|198\.51\.100\.22)$
```

Đây chỉ là biểu thức cho tập IP của tình huống tự dựng. Đối chiếu preview và cách operator xử lý giá trị thực trước khi dùng trong lab; không áp nó vào CDN có danh sách IP thay đổi.

Nếu kết quả thay đổi sau chuyển DNS, đối chiếu resolver, cache, TTL và cửa sổ thay đổi. Một lần query không mô tả toàn bộ quá trình lan truyền DNS, cũng không chứng minh mọi resolver trên internet đã nhìn thấy cùng đáp án.

## 9. TCP: kiểm tra kết nối, giữ đúng ranh giới

TCP test nhận host và port, hỗ trợ điều kiện connection như `established`, `refused`, `timeout`, response time và tùy chọn theo dõi network hops. Xem [TCP Testing](https://docs.datadoghq.com/synthetics/api_tests/tcp_tests/).

Ví dụ, test TCP tới port 443 đạt chỉ cho biết phép kết nối TCP đã thành công theo điều kiện của test. Nó chưa xác minh chứng chỉ TLS, HTTP status, dữ liệu JSON hoặc quyền gọi API.

Nếu TCP bị `refused`, đích hoặc thành phần trên đường đi đã chủ động từ chối kết nối. Nếu timeout, nhiều khả năng vẫn cần phân biệt route, firewall, đích không phản hồi hoặc tài nguyên tại nơi chạy test. Không gắn ngay timeout với “server tắt” khi chưa có bằng chứng ở ranh giới tiếp theo.

TCP 53 cũng không tương đương một phép query DNS thông thường của ứng dụng. Cần loại test DNS khi mục tiêu là bản ghi hoặc thời gian phân giải, thay vì chỉ hỏi port TCP có nhận kết nối hay không.

Nếu bật network hops, đọc nó như thông tin phục vụ điều tra đường đi. Số hop không tự là một ngân sách độ trễ hoặc bằng chứng route an toàn. Tránh nhầm TTL dùng trong khám phá hop với TTL cache của DNS record.

TCP test phù hợp làm bằng chứng bổ sung khi một phép HTTP/gRPC thất bại và cần khoanh việc thiết lập kết nối từ cùng mạng đo.

## 10. SSL: chứng chỉ, server name và phạm vi TLS

Datadog gọi loại test là **SSL**, còn kết nối được kiểm tra là TLS. Test có các tùy chọn host, port, Server Name và điều kiện như thời gian còn hạn chứng chỉ, property, response time, minimum/maximum TLS version. Xem [SSL Testing](https://docs.datadoghq.com/synthetics/api_tests/ssl_tests/).

Một kế hoạch lab có thể yêu cầu:

```text
Đích: Host lab và port TLS thực tế
Server Name: Tên phục vụ chứng chỉ dự kiến trên endpoint
Certificate: Hợp lệ theo chính sách kiểm tra đã chọn
Expiration: Còn hơn 21 ngày, ngưỡng minh họa
TLS: Điều kiện phiên bản phù hợp với chính sách nhóm
Location: Nơi đại diện đường truy cập cần quan sát
```

Nếu nhiều tên dịch vụ dùng chung IP:port, Server Name ảnh hưởng việc server chọn chứng chỉ trong handshake. Khi thay host bằng IP để chẩn đoán, giữ tên server theo mục tiêu đo; không coi chứng chỉ mặc định của IP là chứng chỉ mà client theo hostname luôn nhận được.

Tài liệu hiện hành nêu SSL test kết nối bằng TLS 1.2 hoặc 1.3 và không kiểm tra TLS 1.0/1.1. Do đó assertion minimum TLS version của test không chứng minh phiên bản cũ đã bị vô hiệu hóa. Xem [giới hạn phiên bản trong SSL Testing](https://docs.datadoghq.com/synthetics/api_tests/ssl_tests/).

Còn hạn và hợp lệ là hai chiều khác nhau. Chứng chỉ có thể chưa tới ngày hết hạn nhưng sai tên hoặc thiếu chain phù hợp. Không tắt kiểm tra chứng chỉ rồi báo cáo test xanh như bằng chứng xác thực TLS.

Nếu cần đánh giá đầy đủ cipher suites, mọi phiên bản cũ, chính sách thu hồi hoặc nhiều đường edge, dùng phương pháp và công cụ chuyên biệt theo chính sách nhóm. Một SSL Synthetic test bảo vệ các điều kiện đã đặt trong phạm vi hỗ trợ của nó.

## 11. gRPC: chọn behavior check hoặc health check

Datadog có hai hướng: **Behavior Check** gọi một unary method và **Health Check** dùng giao thức health checking. Behavior check dùng server reflection hoặc file `.proto` để chọn service/method và request. Streaming methods chưa được hỗ trợ trong loại test này theo [gRPC Testing](https://docs.datadoghq.com/synthetics/api_tests/grpc_tests/).

Vì vậy, xác định loại RPC trước khi cấu hình:

| Mục tiêu | Cách tiếp cận trong phạm vi bài |
| --- | --- |
| Một unary method trả thông tin mặt hàng giả | Behavior check và assertions response |
| Dịch vụ tự công bố khả năng phục vụ | Health check khi server triển khai health service |
| Server/client/bidirectional streaming | Không diễn giải test unary như kiểm thử luồng đó |
| Chỉ xem port gRPC nhận TCP không | TCP test bổ sung, chưa thay thế gRPC check |

Reflection là khả năng server cung cấp mô tả service, không phải điều bắt buộc phải mở public. Nếu kiến trúc không bật reflection, chuẩn bị schema phù hợp qua lựa chọn được hỗ trợ thay vì thay đổi chính sách server cho thuận tiện kiểm thử.

Tên service/method, metadata xác thực, TLS và endpoint phải khớp hợp đồng thực. Một host có port lắng nghe nhưng gateway không route đúng gRPC method vẫn có thể khiến behavior check thất bại.

## 12. Ví dụ unary gRPC với hợp đồng tự dựng

Schema dưới đây được viết cho bài học, không phải dịch vụ có sẵn:

```proto
syntax = "proto3";
package demo.catalog.v1;

service Catalog {
  rpc GetProduct(GetProductRequest) returns (GetProductResponse);
}

message GetProductRequest {
  string sku = 1;
}

message GetProductResponse {
  string sku = 1;
  bool available = 2;
}
```

Khi lab triển khai contract này, chọn method `demo.catalog.v1.Catalog/GetProduct` theo cách giao diện hiển thị service/method. Request minh họa:

```json
{
  "sku": "synthetic-item-001"
}
```

Response dự kiến do lab định nghĩa:

```json
{
  "sku": "synthetic-item-001",
  "available": true
}
```

Đặt điều kiện cho response có đúng SKU, `available` đạt kỳ vọng và response time nằm trong ngân sách lab. Nếu dùng JSONPath, chọn đúng dữ liệu response mà preview cung cấp; đừng nhập nguyên một payload cấu hình HTTP test vào gRPC test.

Theo hợp đồng gRPC, RPC trả status riêng, không chỉ một HTTP status. Các status như `UNAVAILABLE`, `UNAUTHENTICATED`, `PERMISSION_DENIED` và `DEADLINE_EXCEEDED` giúp phân loại triệu chứng; chúng không tự xác định nguyên nhân gốc. Xem [gRPC Status Codes](https://grpc.io/docs/guides/status-codes/).

Với TLS/mTLS hoặc metadata, cấu hình theo giao diện và phiên bản worker hỗ trợ. Giữ credential lab qua cơ chế biến/secret phù hợp, không hard-code bearer token vào `.proto`, tên test hoặc ví dụ request.

## 13. Health check gRPC không thay thế unary nghiệp vụ

Chuẩn gRPC health checking có service riêng và trạng thái do ứng dụng cập nhật. `SERVING` biểu thị khả năng phục vụ theo định nghĩa health của server; tên service rỗng có thể đại diện health toàn server theo chuẩn. Xem [gRPC Health Checking](https://grpc.io/docs/guides/health-checking/).

Khi cấu hình test, hỏi server đã triển khai health service chưa và tên service nào được công bố. Không giả định mọi gRPC server tự có health endpoint chỉ vì dùng thư viện gRPC.

Nếu catalog health báo `SERVING` nhưng behavior check trả SKU sai, hai kết quả có thể đồng thời đúng theo hai hợp đồng khác nhau. Health có thể không kiểm tra dữ liệu catalog, quyền của danh tính thử hoặc đường gọi downstream của method đó.

Ngược lại, health check fail vì dùng sai tên service chưa chứng minh method nghiệp vụ đã hỏng. Kiểm tra đúng tên và policy health trước khi quy kết.

Health status là trạng thái giao thức, không phải thời lượng. Giữ assertion health tách khỏi response time và không diễn giải giá trị số biểu diễn enum thành millisecond.

Đối với dịch vụ streaming, health check đạt vẫn không là bằng chứng quá trình truyền stream dài, reconnect hoặc backpressure hoạt động như mong muốn.

## 14. Assertions và timeout phải phục vụ cùng mục đích

Timeout giới hạn thời gian chờ của một request. Assertion response time là tiêu chí đạt/chưa đạt của phép đo. Ví dụ, timeout 5 giây và yêu cầu dưới 800 ms cho phép test nhận response 1.200 ms để báo không đạt về hiệu năng; tăng timeout không làm ngân sách hiệu năng tự thay đổi.

Đơn vị cũng khác nhau theo trường: timeout request thường nhập giây, response time assertion dùng ms, hạn chứng chỉ dùng ngày, số hop là số đếm. Đọc đơn vị tại từng control thay vì sao chép cùng một con số qua các loại test.

Chọn assertions nhỏ nhưng có sức phân biệt. Một condition quá rộng sẽ tạo false green; một condition bám dữ liệu biến động không liên quan sẽ tạo false alarm.

Ví dụ, cùng một lần HTTP lab:

```text
Status 200                         -> đạt trạng thái dự kiến
JSON itemId đúng                    -> đạt danh tính dữ liệu
available = false, kỳ vọng true     -> không đạt hợp đồng nghiệp vụ
Response time 300 ms, ngưỡng 800 ms  -> đạt ngân sách thời gian
Kết luận                           -> lần chạy vẫn không đạt
```

Một kết quả nhanh không bù được response sai. Một nội dung đúng nhưng chậm vượt ngân sách cũng có thể là failure đúng chủ đích. Nếu nhóm chỉ quan tâm availability ở một test và latency ở test khác, diễn đạt rõ thay vì để người vận hành đoán tiêu chí.

## 15. Đọc failure theo lớp đã đi tới

Một test có thể thất bại trước khi so được assertion với response, chẳng hạn DNS lỗi, kết nối bị từ chối, TLS handshake thất bại hoặc timeout. `INCORRECT_ASSERTION` khác với lỗi không nhận được response để kiểm tra. Xem [API Testing Errors](https://docs.datadoghq.com/synthetics/api_tests/errors/).

Dùng lớp đầu tiên có bằng chứng hỏng để định hướng:

| Bằng chứng | Câu hỏi tiếp theo |
| --- | --- |
| Không có đáp án DNS hợp lệ | Domain, resolver, đường tới DNS server và kỳ vọng có đúng không? |
| TCP không thiết lập được | Port, listener, route và firewall từ location đó ra sao? |
| TLS thất bại | Tên server, chain, thời gian hiệu lực và trust có phù hợp không? |
| HTTP 401/403 | Danh tính thử, scope và xác thực có còn hợp lệ không? |
| HTTP 200 nhưng body sai | Hợp đồng ứng dụng, dữ liệu lab hoặc routing có thay đổi không? |
| gRPC status lỗi | Method, auth, deadline và dependency có bằng chứng gì? |
| Không có kết quả chạy | Test có thực thi và worker có gửi kết quả không? |

Đừng nhảy từ “HTTP không có response” sang sửa JSONPath. Nếu request chưa đi qua TLS, assertion body chưa phải điểm cần điều chỉnh.

Khi so sánh nhiều test, đảm bảo chúng đo cùng đích và đường đi. TCP test ở private location đạt và HTTP test từ managed location fail chưa chứng minh HTTP là lớp hỏng; hai phép đo có thể khác route, IP đáp án hoặc quyền truy cập.

## 16. Dùng waterfall để khoanh độ trễ

API test cung cấp các timing theo giao thức và tình huống. Với HTTP, có thể xem các phần như DNS, TCP, TLS, time to first byte, download và redirect theo dữ liệu có sẵn. Datadog lưu ý các timing mạng khác với redirect time tương ứng request cuối khi follow redirects. Xem [Understand API Test Timings](https://docs.datadoghq.com/synthetics/guide/api_test_timing_variations/).

Khi một test chậm, tách các hướng sau:

- DNS tăng: đối chiếu resolver và đường phân giải.
- Connect hoặc TLS tăng: đối chiếu đường mạng, edge và handshake.
- Chờ byte đầu tăng: điều tra server cùng các đoạn trung gian; chưa thể coi toàn bộ là thời gian xử lý ứng dụng.
- Download tăng: đối chiếu kích thước response và đường truyền.
- Redirect tăng: xem thay đổi điều hướng hoặc route tới đích cuối.

Một giá trị timing không có không nhất thiết bằng 0. Chẳng hạn khi dùng IP trực tiếp, phép phân giải tên có thể không diễn ra. Không dùng tổng chênh giữa hai công cụ làm “network latency” nếu ranh giới đo khác nhau.

So sánh các lần chạy theo location và phiên bản cấu hình. Ngưỡng hợp lý cho worker gần API có thể không phù hợp cho một location ở xa. Tín hiệu quan trọng là thay đổi có giải thích được theo chính vị trí đo và hợp đồng đã chọn.

Một Synthetic API test theo lịch không phải bài load test. Nó không xác định throughput tối đa, giới hạn đồng thời hoặc p99 dưới mọi mức tải. Để đánh giá tải, cần phương pháp riêng có mô hình workload và tài nguyên kiểm soát.

## 17. Tách lần chạy fail khỏi monitor cảnh báo

Synthetic test có monitor liên quan, được cấu hình theo test. Một lần chạy và trạng thái monitor là hai đối tượng cần đọc riêng. Xem [Synthetic Monitors](https://docs.datadoghq.com/monitors/types/synthetic_monitoring/).

Các điều kiện như retry, số location cần fail và thời gian fail tối thiểu quyết định khi nào chuyển trạng thái cảnh báo. Fast retry có thể tạo thêm lần chạy; khi dùng minimum duration, việc đánh giá bắt đầu theo kết quả retry cuối. Xem [Understanding Synthetic Monitor Alerting](https://docs.datadoghq.com/synthetics/guide/how-synthetics-monitors-trigger-alerts/).

Một kế hoạch cảnh báo cần ghi rõ:

```text
Test frequency: Mức thường xuyên lấy mẫu
Fast retries: Số lần thử lại và khoảng cách
Location rule: Cần location nào hoặc bao nhiêu location bị ảnh hưởng
Minimum duration: Điều kiện fail cần kéo dài bao lâu
Owner và thông điệp: Ai xử lý, mở bằng chứng nào, kiểm tra gì trước
```

Không chọn quy tắc “mọi location cùng fail” nếu mục tiêu là phát hiện một vùng người dùng bị gián đoạn. Ngược lại, yêu cầu báo ngay từ mọi trục trặc ngắn có thể tạo nhiều thông báo mà nhóm không xử lý được. Quy tắc cần theo tác động nghiệp vụ, độ nhiễu và mục tiêu phát hiện.

Retry giúp phân biệt một số lỗi thoáng qua nhưng cũng thay đổi thời điểm cảnh báo và cách đọc availability sau retry. Giữ các attempt để điều tra chập chờn; đừng kết luận hạ tầng không từng lỗi chỉ vì retry cuối đạt.

Monitor `OK` chưa chắc mọi lần chạy đều pass, còn `No Data` cần kiểm tra lịch, trạng thái test và worker. Khi thử lab, đọc đúng loại run: CI/CD, chạy tay và lịch có thể tham gia đánh giá monitor khác nhau theo trạng thái test.

## 18. Nối Synthetic với APM, logs và metrics khi có bằng chứng

Datadog hỗ trợ liên kết APM cho HTTP API tests cùng các loại test được tài liệu liệt kê khi endpoint backend đã được instrument và hỗ trợ distributed tracing. Không suy rộng rằng DNS, TCP, SSL hoặc mọi gRPC test tự có server trace. Xem [Synthetics APM](https://docs.datadoghq.com/tracing/other_telemetry/synthetics/).

Ví dụ HTTP danh mục chậm từ hai location. Nếu run có trace tương ứng, mở trace để đối chiếu endpoint, service, thời gian và các span downstream. Khi trace cho thấy gọi kho dữ liệu chậm, tiếp tục kiểm tra log trong context đó và metrics tài nguyên ở cùng khoảng thời gian.

Nếu run thất bại ngay ở DNS, có thể chưa có HTTP request tới server và không có trace ứng dụng tương ứng. Không coi thiếu trace là một lỗi APM trong tình huống này.

Giữ các mức bằng chứng rõ ràng:

| Mức quan sát | Có thể hỗ trợ kết luận gì? |
| --- | --- |
| Một test run và assertion lỗi | Điều kiện nào không đạt trong lần chạy đó |
| Nhiều location cùng triệu chứng | Phạm vi có thể rộng hơn một điểm đo |
| Trace đúng request | Cách backend đã xử lý request được nối |
| Log cùng context | Chi tiết sự kiện trong lần xử lý |
| Metrics hạ tầng cùng khoảng thời gian | Tình trạng tài nguyên để kiểm tra giả thuyết |

Cùng thời điểm không đủ chứng minh quan hệ nhân quả. CPU tăng lúc test fail là hướng kiểm tra; cần đường đi request hoặc bằng chứng bổ sung để kết luận CPU đã gây failure đó.

## 19. Credentials và dữ liệu thử cần có vòng đời

Dùng danh tính riêng cho phép đo tổng hợp, quyền đủ cho các endpoint đã chọn và dữ liệu giả có thể giữ ổn định. Với test định kỳ, credential hết hạn là một trạng thái vận hành phải dự tính, không phải điều chỉ xử lý khi monitor báo lỗi.

Datadog có global variables dùng trong bộ test, với tùy chọn obfuscate giá trị. Xem [Synthetic Testing and Monitoring Settings](https://docs.datadoghq.com/synthetics/platform/settings/). Chọn cơ chế secret/variable phù hợp và giới hạn quyền xem, chỉnh hoặc thực thi test.

Test chỉ đọc vẫn có thể gửi auth và nhận dữ liệu nhạy cảm. HTTP test có tùy chọn không lưu response body; cân nhắc nhu cầu điều tra với dữ liệu thực tế và chính sách của nhóm. Xem [Synthetic Monitoring Data Security](https://docs.datadoghq.com/data_security/synthetics/) và [HTTP Testing](https://docs.datadoghq.com/synthetics/api_tests/http_tests/).

Không đưa credential vào query string, tên test, tag hoặc thông báo lỗi tự viết. Obfuscation hỗ trợ che giá trị ở các bề mặt được hỗ trợ; nó không thay thế việc tránh đưa bí mật vào body/URL hoặc phản hồi của ứng dụng.

Nếu dùng test có tác dụng ghi, cần dữ liệu dành riêng, tính lặp lại, cleanup và giới hạn ảnh hưởng. Với bài mở đầu này, ưu tiên read-only và unary đọc mặt hàng giả thay vì tạo đơn, gửi email hoặc kích hoạt thanh toán thật.

## 20. Tính quy mô thực thi trước khi tăng độ phủ

Số lần chạy cơ sở tăng theo số test, số location và tần suất. Một ước lượng tự dựng cho lịch đều, không có cửa sổ nghỉ:

```text
Runs/ngày cơ sở
  = số test × số location mỗi test × 1.440 / khoảng cách chạy theo phút

Ví dụ:
  5 test × 2 location × 1.440 / 5 phút = 2.880 runs/ngày cơ sở
```

Công thức chỉ đếm lịch giả định, chưa gồm retry, chạy tay, CI/CD hoặc khác biệt lịch từng test. Nó không phải công thức hóa đơn và không xác định giá của gói Datadog đang dùng.

Chọn nhịp theo loại tín hiệu. Endpoint quan trọng có thể cần kiểm tra thường xuyên; hạn chứng chỉ giảm dần theo ngày không nhất thiết cần cùng nhịp với hợp đồng API tương tác. Cân bằng thời gian phát hiện, độ nhiễu, tải vào endpoint và mức sử dụng đã thống nhất.

Trong private location, theo dõi sức khỏe và năng lực worker. Worker quá tải hoặc không báo kết quả làm giảm độ tin cậy của phép đo ngay cả khi endpoint tốt. Không biến khoảng trống thực thi thành kết luận dịch vụ đạt vì không thấy run fail.

Định kỳ gỡ hoặc pause test không còn owner, endpoint cũ hoặc phép đo trùng mục đích mà không thêm thông tin. Giữ inventory theo service/env, người phụ trách và lý do tồn tại thay vì tăng số test như một chỉ số chất lượng tự thân.

## 21. Thực hành lab theo năm giao thức

Các bước dưới đây để học viên tự thực hiện trên môi trường có quyền dùng, dữ liệu giả và worker/location phù hợp. Đây chưa phải kết quả chạy thật.

1. **Lập bảng năm hợp đồng.** Mỗi dòng có HTTP, DNS, TCP, SSL hoặc gRPC; ghi câu hỏi, đích, location, kỳ vọng, ngưỡng và giới hạn kết luận. Nếu lab không có gRPC hoặc TLS phù hợp, ghi rõ phần chưa thực hiện, không thay bằng một test khác rồi tuyên bố tương đương.
2. **Tạo HTTP test nhỏ.** Dùng endpoint đọc dữ liệu giả, kiểm tra status, content type, một trường ổn định và thời gian. Đối chiếu response preview với contract đã định nghĩa.
3. **Tạo DNS test có resolver xác định.** Chọn domain lab và tập bản ghi thật do nhóm quản lý; kiểm tra ý nghĩa “ít nhất một” và “mọi bản ghi” trên các đáp án mô phỏng được phép.
4. **Tạo TCP test.** Chọn host:port lab có listener và connection kỳ vọng. So kết luận TCP với HTTP/gRPC để thấy khác biệt phạm vi.
5. **Tạo SSL test nếu có TLS.** Giữ tên server và chính sách xác thực chứng chỉ đúng. Xem hạn còn lại và giới hạn kiểm tra phiên bản TLS đã nêu; không sửa đồng hồ hoặc chứng chỉ của dịch vụ dùng chung để gây lỗi.
6. **Tạo gRPC test nếu được hỗ trợ.** Dùng unary method đọc dữ liệu giả qua reflection hoặc schema đã chuẩn bị, hoặc health service đã triển khai. Ghi loại check đã chọn và điều gì nó thực sự bảo vệ.
7. **Quan sát ít lần chạy.** Kiểm tra location, expected/actual, lỗi theo lớp và timing. Phân biệt kết quả attempt với monitor; tránh tự gửi thông báo tới kênh chung trong một bài học.
8. **Thu hồi cấu hình thử.** Pause test không giữ lại, xử lý credential lab và dữ liệu thử theo thỏa thuận; lưu ghi chép đã giảm dữ liệu nhạy cảm.

Có thể tạo một trường hợp âm bằng cách đổi expected assertion trong bản test lab tách biệt để quan sát failure có kiểm soát. Không cần làm hỏng DNS, tắt listener hoặc thay chứng chỉ của hệ thống thật để học đọc kết quả.

Bằng chứng hoàn thành gồm test đang kiểm tra hợp đồng nào, một lần đạt, một lần không đạt hoặc mô phỏng có giải thích, và nhận định đúng về giới hạn. Không ghi kết quả không được thực thi thành “đã pass”.

## 22. Mẫu bàn giao một API test

```text
Danh tính:
  Tên test, service, env, owner:
  Loại giao thức và mục tiêu:

Hợp đồng:
  Host/URL/port hoặc service/method:
  Location và resolver/server name khi liên quan:
  Danh tính thử và nơi quản lý credential:
  Dữ liệu giả sử dụng:

Điều kiện:
  Assertions và lý do chọn:
  Timeout, đơn vị và ngân sách response:
  Hành vi redirect/TLS/auth cần chú ý:
  Giới hạn hỗ trợ hoặc phần chưa được kiểm tra:

Vận hành:
  Lịch, retries, location rule, minimum duration:
  Owner và hướng điều tra từ run lỗi:
  Khả năng nối APM/logs/metrics nếu có:
  Quy mô runs, dữ liệu lưu và điều kiện pause/thu hồi:

Bằng chứng:
  Run/location/thời gian và cấu hình đã kiểm tra:
  Expected/actual, lỗi hoặc timing liên quan:
  Đã chạy thật hay mới thiết kế/mô phỏng:
  Điều kết luận được và phần cần xác minh tiếp:
```

Mỗi test nên giữ một hợp đồng quan sát rõ qua vòng đời của dịch vụ. Khi endpoint, DNS, chứng chỉ, auth hoặc schema đổi, cập nhật kỳ vọng theo thay đổi được phê duyệt và giữ bằng chứng vì sao đổi. Một bộ API tests có ích cho vận hành khi kết quả dẫn tới hành động cụ thể, đồng thời giữ đúng phạm vi giao thức và vị trí mà nó đã đo.
