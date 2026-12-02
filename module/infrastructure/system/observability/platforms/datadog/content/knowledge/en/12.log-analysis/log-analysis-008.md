# Đi từ log đến trace, host, container và source code

Một log lỗi là điểm vào của cuộc điều tra, chưa phải toàn bộ câu chuyện. Trace có thể cho thấy request đi qua những thao tác nào; host và container giúp đọc điều kiện tài nguyên; source code giúp hiểu logic của đúng phiên bản đang chạy.

Datadog có thể cung cấp những đường chuyển giữa các góc nhìn khi dữ liệu, instrumentation và các tích hợp tương ứng đã được cấu hình. Việc cùng có trong một nền tảng không tự tạo mọi liên kết. Mỗi đường cần định danh đúng và dữ liệu đích còn khả dụng trong phạm vi truy cập.

Bài học hướng dẫn bắt đầu từ một log, kiểm tra ngữ cảnh rồi đi sâu mà không nhầm liên hệ thời gian với bằng chứng nguyên nhân.

## 1. Bốn hướng điều tra từ một log

```mermaid
flowchart TD
    L[Log đang điều tra] --> T[Trace: đường thực thi và thời gian]
    L --> H[Host: điều kiện của máy hoặc node]
    L --> C[Container/Pod: workload cụ thể và vòng đời]
    L --> S[Source code: logic của artifact đã triển khai]
    X[Service, env, version và thời gian] --> L
    X --> T
    X --> H
    X --> C
    X --> S
```

| Hướng | Câu hỏi chính | Định danh/ngữ cảnh cần có |
| --- | --- | --- |
| Trace | Thao tác nào lỗi hoặc chậm, request đi đâu? | Trace ID, span ID khi áp dụng, service/env và thời gian |
| Host | Máy/node có dấu hiệu hạn chế tài nguyên không? | Host đúng nguồn, vòng đời và thời gian |
| Container/Pod | Workload nào phát log, có restart/giới hạn/thay thế không? | Định danh container/Pod và metadata triển khai phù hợp |
| Source code | Logic nào tạo tình huống và ở phiên bản nào? | Repository, commit/artifact, file/line hoặc thông tin mapping cần thiết |

Không phải mọi nguồn có host hoặc container. Một log serverless hoặc dịch vụ managed có mô hình tài nguyên khác. Không tạo host giả chỉ để có một liên kết.

## 2. Kiểm tra log trước khi chuyển màn hình

Mở chi tiết một bản ghi đại diện và ghi:

- Service, môi trường và phiên bản khi có.
- Timestamp chính thức và khoảng điều tra.
- Loại sự kiện, kết quả và mức độ.
- Trace/span ID đã được nhận diện nếu có.
- Host, container, Pod, namespace, cluster theo nguồn.
- Error type, message và stack trace nếu liên quan.
- Metadata phiên bản/source code theo cơ chế hỗ trợ.

### 2.1. Phân biệt field nguồn với field chuẩn

Một chuỗi JSON có `hostname` hoặc `trace_id` chưa tự chứng minh Datadog đã nhận diện chúng để tạo liên kết. Pipeline có thể cần parse hoặc remap theo định dạng được hỗ trợ.

Kiểm tra ngữ cảnh cuối trong bản ghi. Nếu một field vẫn nằm trong message dạng text, nó có thể chưa tham gia tương quan như mong muốn.

### 2.2. Giữ thời gian khi điều hướng

Một log có thể đến muộn hơn thời điểm sự kiện. Các góc nhìn đích cần khoảng thời gian chứa sự kiện, không chỉ thời điểm người dùng đang mở log.

Ghi một cửa sổ chung, có bối cảnh trước/sau đủ cho giả thuyết. Nếu đổi cửa sổ, ghi lý do để tránh so dữ liệu khác giai đoạn.

## 3. Từ log đến trace

### 3.1. Trace ID và span ID có vai trò riêng

Trace ID nhận diện trace của một công việc được theo dõi. Span ID nhận diện thao tác bên trong trace. Một trace phân tán có thể đi qua nhiều service.

Ngữ cảnh tracing có thể được thư viện hỗ trợ đưa vào log. Ví dụ minh họa:

```json
{
  "service": "checkout-api",
  "env": "lab",
  "version": "lab-v1",
  "message": "Synthetic payment timeout",
  "request_id": "lab-demo-001",
  "dd.trace_id": "<TRACE_ID_DO_TRACER_CUNG_CAP>",
  "dd.span_id": "<SPAN_ID_DO_TRACER_CUNG_CAP>"
}
```

Các ID là placeholder, không dùng để tạo dữ liệu tương quan thật. Tên trường và định dạng thực tế phải theo thư viện cùng pipeline đang dùng.

### 3.2. Request ID không tự là trace ID

Ứng dụng có thể tạo request ID để tìm logs. Giá trị này hữu ích nhưng không tự mở được một trace nếu chưa có cơ chế liên hệ tương ứng.

Không cắt, đổi kiểu số hoặc tự sao chép request ID vào field trace chỉ để xuất hiện một trường giống tên. Giữ nguyên định dạng định danh được tracer cung cấp, tránh mất độ chính xác hoặc đổi biểu diễn ngoài hỗ trợ.

### 3.3. Chuyển bằng đường liên kết được cung cấp

Nếu chi tiết log có đường tương quan đến trace, mở nó rồi xác nhận:

1. Trace chứa service và thao tác phù hợp.
2. Timestamp cùng khoảng điều tra.
3. Span liên quan có ngữ cảnh hợp lý với log.
4. Route, dependency hoặc kết quả không mâu thuẫn.

Một link mở được vẫn cần kiểm tra nội dung. Ngữ cảnh truyền sai giữa các công việc có thể làm ID có mặt nhưng không mô tả đúng thao tác.

### 3.4. Đọc trace để đặt log vào đường thực thi

Log có thể nói “payment timeout”, còn trace cho biết:

- Thời gian chờ nằm ở lời gọi nào.
- Có retry hay nhiều lời gọi nối tiếp không.
- Lỗi child span có được request phục hồi không.
- Có phần thời gian chưa được instrument không.

Không cộng mọi span để suy tổng độ trễ; span có thể lồng nhau hoặc chạy song song. Một child span lỗi cũng không tự chứng minh kết quả cuối của request là lỗi.

### 3.5. Vì sao log có ID nhưng trace không mở được?

Các khả năng gồm:

| Khả năng | Cần kiểm tra |
| --- | --- |
| ID chưa được nhận diện đúng | Field, kiểu và định dạng sau parse/remap |
| Trace không được tiếp nhận/giữ | Sampling và chính sách dữ liệu theo đường tracing |
| Trace/log hết phạm vi lưu giữ | Thời gian khả dụng của từng loại dữ liệu |
| Sai service/env hoặc cửa sổ | Cấu hình danh tính và thời gian |
| Thiếu quyền | Phạm vi truy cập dữ liệu đích |
| Context sai trong async/thread | Cơ chế instrumentation và vòng đời ngữ cảnh |

Không thấy trace không chứng minh request chưa từng xảy ra. Log và trace có đường thu, lựa chọn và lưu giữ khác nhau.

## 4. Từ log đến host

### 4.1. Host phải là nguồn liên quan

Trong một tuyến có forwarder hoặc collector, host của thành phần vận chuyển có thể khác máy ứng dụng. Nếu gán nhầm, liên kết sẽ dẫn đến tài nguyên không giải thích được lỗi.

Với container, host thường liên quan node chạy container, không phải một máy riêng chỉ phục vụ service. Cần giữ rõ phạm vi.

### 4.2. Kiểm tra tài nguyên trong cùng thời gian

Ở góc host phù hợp, xem những dữ liệu có thể kiểm tra giả thuyết:

- CPU và mức công suất/giới hạn tương ứng.
- Bộ nhớ, áp lực hoặc dấu hiệu tiến trình bị kết thúc.
- Đĩa/filesystem và I/O.
- Mạng/kết nối theo khả năng thu thập.
- Tiến trình hoặc workload khác có thể dùng chung tài nguyên.

Một CPU host cao cùng lúc log lỗi là tương quan cần kiểm tra thêm. Nó có thể đến từ workload khác hoặc phản ánh hệ thống xử lý nhiều việc hợp lệ.

### 4.3. Danh tính và vòng đời host

Tên host có thể được dùng lại hoặc tài nguyên có thể đã bị thay thế. Dữ liệu hiện tại không nhất thiết mô tả cùng tài nguyên tại thời điểm log cũ.

Kết hợp thời gian, định danh tài nguyên cloud/instance và metadata được cung cấp. Không chỉ dựa vào một tên hiển thị giống nhau.

### 4.4. Nếu không có dữ liệu host

Có thể nguồn là managed/serverless, host chưa được quan sát hoặc lịch sử không còn khả dụng. Ghi khoảng trống và dùng góc tài nguyên phù hợp với nền tảng.

Không đổi hostname trong pipeline chỉ để ép log gắn với một host đang có dữ liệu.

## 5. Từ log đến container hoặc Pod

### 5.1. Container ID khác tên logic

Container ID nhận diện một lần hiện thực tài nguyên. Service, Deployment hoặc tên ứng dụng nhận diện lớp logic có thể sống lâu hơn container.

Một service rollout có thể tạo nhiều container qua thời gian. Cần xác nhận container trong log là container đã chạy tại thời điểm sự kiện.

### 5.2. Metadata Kubernetes cần đặt trong ngữ cảnh

Những chiều như Pod, namespace, cluster và node giúp tìm workload. Namespace cùng tên có thể tồn tại ở nhiều cluster.

Pod nhiều container cần phân biệt ứng dụng với sidecar. Một log của proxy sidecar không tự là log của mã ứng dụng, dù chúng phục vụ cùng hành trình request.

### 5.3. Những dấu hiệu cần xem

| Nhóm thông tin | Câu hỏi |
| --- | --- |
| Vòng đời | Container/Pod có restart, bị thay thế hoặc chưa sẵn sàng không? |
| Tài nguyên | Có tiến gần giới hạn CPU/bộ nhớ hoặc bị hạn chế không? |
| Công suất | Số replica/worker có thay đổi không? |
| Phiên bản | Container chạy image/artifact nào? |
| Ngữ cảnh | Node, namespace và cluster có khớp nguồn log không? |

Các khả năng này phụ thuộc metadata và dữ liệu đã được thu. Có container ID trong log chưa chắc đã có mọi metric hoặc sự kiện lịch sử của container đó.

### 5.4. Liên hệ container và host

Nếu nhiều Pod trên cùng node cùng lỗi, góc host/node giúp kiểm tra miền tài nguyên dùng chung. Nếu chỉ một container bị ảnh hưởng, xem giới hạn và cấu hình riêng của workload.

Đây là hướng thu hẹp, không phải quy tắc nguyên nhân tuyệt đối. Một phụ thuộc từ xa cũng có thể chỉ ảnh hưởng một nhóm Pod do routing hoặc cấu hình.

## 6. Từ log hoặc stack trace đến source code

### 6.1. Điều kiện của liên kết source code

Muốn mở đúng mã cần có đủ thông tin để xác định:

- Repository chứa mã.
- Commit hoặc phiên bản artifact đã triển khai.
- File và line tương ứng, hoặc metadata/debug mapping theo runtime.
- Kết nối và quyền đọc source code được hỗ trợ.

Chỉ có `service:checkout-api` chưa đủ biết repository hay dòng code nào.

Datadog có các khả năng Source Code Integration và liên kết mã trong những ngữ cảnh được hỗ trợ. Cần cấu hình theo runtime, cách build và tích hợp thực tế; không mặc định mọi stack trace đều tự có link chính xác.

### 6.2. Metadata Git và phiên bản

Các trường/tag như repository URL và commit SHA có thể tham gia cơ chế liên kết theo khả năng được hỗ trợ. Nhiều đường build/instrumentation có cách cung cấp metadata tương ứng, nhưng cần xác nhận với triển khai đang dùng.

`version` là danh tính phát hành; nó có thể là một nhãn build chứ chưa phải commit SHA. Nếu một nhãn được dùng lại cho nhiều artifact, việc tìm đúng mã sẽ khó tin cậy.

Một hợp đồng có thể ghi:

```text
Service: checkout-api
Release version: release-42
Repository: repository đã được quản lý
Commit: SHA của mã tạo artifact release-42
Artifact/image: bản đã triển khai và có thể đối chiếu
```

Không đưa token hoặc mật khẩu vào repository URL trong telemetry.

### 6.3. Dòng code phải khớp bản đã triển khai

Giả sử stack trace tổng hợp:

```text
SyntheticPaymentTimeout: payment attempt timed out
  at com.example.checkout.PaymentClient.authorize(PaymentClient.java:87)
  at com.example.checkout.CheckoutService.submit(CheckoutService.java:142)
```

Các file/line là minh họa. Dòng 87 trên nhánh mặc định hiện tại có thể khác dòng 87 của commit đã build ứng dụng.

Khi mở source, kiểm tra commit và đường dẫn trước khi phân tích. Một tên file trùng không chứng minh nội dung đang xem là nội dung đã chạy.

### 6.4. Thông tin debug và mapping

Một số runtime/artifact cần thông tin dòng, source map hoặc cơ chế mapping tương ứng để liên kết chính xác. Mã đã tối ưu, bundle hoặc biến đổi có thể cần dữ liệu hỗ trợ riêng.

Cần biết bước build có tạo và cung cấp những dữ liệu đó theo cơ chế được hỗ trợ không. Không đoán một dòng code từ message khi thiếu bằng chứng ánh xạ.

### 6.5. Nơi phát lỗi khác nguyên nhân sâu hơn

Dòng throw timeout có thể là nơi ghi nhận vấn đề, không phải nơi làm phụ thuộc chậm. Một stack có thể có wrapper và nguyên nhân bên trong.

Dùng source để hiểu timeout, retry, exception handling và logic ghi log, rồi đối chiếu trace cùng cấu hình hiệu lực. Giá trị trong source có thể còn bị môi trường triển khai ghi đè.

## 7. Giữ đúng phạm vi khi di chuyển giữa các góc nhìn

Một lần chuyển màn hình có thể thay filter hoặc cửa sổ. Trước khi kết luận, đối chiếu:

| Ngữ cảnh | Điều cần giữ rõ |
| --- | --- |
| Service | Dịch vụ đang điều tra hay một phụ thuộc trong trace? |
| Env | Lab/test/prod có bị đổi không? |
| Version | Đang xem bản phát hành nào? |
| Time | Khoảng sự kiện có chứa log và dữ liệu đích không? |
| Resource | Host/container có đúng vòng đời và nguồn không? |
| Dataset/quyền | Dữ liệu nào đang khả dụng cho danh tính hiện tại? |

Một trace có thể hợp lệ chứa nhiều service, nên giữ service gốc để hiểu điểm xuất phát nhưng không ép mọi span phải có cùng tên.

Một góc host có thể tổng hợp nhiều workload, nên không tự coi mọi biến động ở đó chỉ do service đang xem.

## 8. Ví dụ điều tra từ một log timeout

### Điểm bắt đầu

Log của `checkout-api`, môi trường lab, phiên bản thử đã xác định báo timeout đến phụ thuộc thanh toán. Bản ghi có ngữ cảnh trace và metadata container phù hợp.

### Bước 1: xem trace

Trace cho thấy request mất phần lớn thời gian ở hai lần gọi nối tiếp đến phụ thuộc. Log thuộc một attempt timeout; kết quả cuối cùng cần được đọc ở span/response tương ứng.

Điều này giúp phân biệt lỗi của một lần thử với lỗi cuối của request người dùng.

### Bước 2: xem container

Kiểm tra container có restart hoặc chạm giới hạn trong cùng khoảng không. Nếu không có dấu hiệu đó, giả thuyết tài nguyên container chưa được ủng hộ bởi dữ liệu đang có.

Không kết luận tuyệt đối “container không liên quan” chỉ từ một metric bình thường; ghi giới hạn thu thập và tiếp tục câu hỏi chưa trả lời.

### Bước 3: xem host/node

Đối chiếu CPU, bộ nhớ, I/O hoặc dữ liệu phù hợp. Nếu các workload khác cùng node bình thường, đây là thêm bối cảnh cho phạm vi ảnh hưởng, chưa tự chứng minh phụ thuộc là nguyên nhân.

### Bước 4: mở source đúng commit

Xem logic timeout/retry tại các frame liên quan. Đối chiếu với cấu hình runtime của phiên bản triển khai, vì code có thể chỉ là giá trị mặc định.

Nếu thấy một thay đổi chính sách retry, đó là giả thuyết cần kiểm chứng bằng mốc deploy, trace đại diện và dữ liệu trước/sau.

### Bước 5: xác nhận sau hành động

Sau điều chỉnh theo quy trình lab, tạo request mới và kiểm tra traffic, độ trễ, lỗi, trace và logs. Một log không còn xuất hiện khi traffic đã dừng không phải bằng chứng đủ về phục hồi.

## 9. Khi liên kết không có hoặc dẫn sai nơi

| Hiện tượng | Hướng kiểm tra |
| --- | --- |
| Log không có trace ID | Instrumentation, log injection và ngữ cảnh thực thi |
| Có ID nhưng link trace không hoạt động | Parse/định dạng, lấy mẫu/lưu giữ, quyền và thời gian |
| Log dẫn tới host collector | Mapping nguồn/hostname của tuyến chuyển tiếp |
| Container không tìm thấy hiện tại | Tài nguyên đã thay thế, thời gian lịch sử và dữ liệu còn giữ |
| Namespace đúng nhưng workload sai | Cluster, Pod, container và danh tính logic |
| Source link mở nhánh hiện tại | Repository/commit mapping chưa đúng artifact |
| File có nhưng dòng khác nghĩa | Commit, build artifact, debug/source mapping |
| Có stack trace nhưng không có code link | Khả năng hỗ trợ, metadata repository/commit và quyền repo |
| Một dòng lỗi xuất hiện ở nhiều trace | Kiểm tra context propagation, nhiều sự kiện hay ghi log lặp |

Nếu liên kết tự động không có, vẫn có thể tìm thủ công bằng định danh đáng tin cậy. Ghi rõ các bước và độ chắc chắn, không tự bịa repository, commit hoặc host để lấp chỗ trống.

## 10. Chất lượng metadata là một phần của instrumentation

Các điểm cần duy trì:

- Service/env/version nhất quán giữa logs và traces.
- Trace context được giữ đúng qua async, thread và ranh giới service.
- Host/container metadata phản ánh nguồn thực, không chỉ bộ vận chuyển.
- Timestamp được parse/remap theo hợp đồng.
- Build metadata nối được version với artifact/commit.
- Error fields và stack trace được parse theo khả năng tương ứng.

Một thay đổi thư viện logging, tracer, image hoặc forwarder có thể làm một mắt xích mất tác dụng. Kiểm chứng sau những thay đổi này bằng một thao tác tổng hợp có thể nhận diện.

Không thêm trace ID vào mọi metric tag để tạo tương quan. Metrics tổng hợp và định danh thao tác có vai trò khác nhau; logs/traces giữ chi tiết theo cơ chế được thiết kế.

## 11. Quyền truy cập và chia sẻ bằng chứng

Có quyền đọc logs không tự có quyền xem trace, host hoặc repository. Các đường liên kết có thể mở đến dữ liệu ngoài phạm vi của một danh tính.

Khi kiểm tra, dùng quyền được cấp cho nhiệm vụ và ghi rõ giới hạn. Một link không mở do quyền không đồng nghĩa dữ liệu nguồn sai.

Khi chia sẻ báo cáo, giữ query, cửa sổ, định danh phiên bản và những trường cần chứng minh. Không sao chép khóa, headers hoặc payload không cần thiết. Với bài thực hành, dùng dữ liệu tổng hợp và các repository/artifact được phép truy cập.

## 12. Báo cáo điều tra có thể tái hiện

Một ghi chép ngắn có thể gồm:

```text
Log bắt đầu: service/env/version, thời gian và loại lỗi
Trace: ID/context hợp lệ, thao tác và bằng chứng thời lượng/kết quả
Container/Pod: nguồn đúng vòng đời, giới hạn và sự kiện liên quan
Host/node: điều kiện cùng khoảng, workload dùng chung cần lưu ý
Source: repository, commit/artifact, file/frame đã kiểm tra
Giả thuyết: điều gì được dữ liệu ủng hộ
Giới hạn: dữ liệu thiếu, sampling, lưu giữ hoặc quyền
Kiểm chứng tiếp: hành động hoặc phép thử cần làm
```

Không cần mọi cuộc điều tra đều dùng đủ bốn hướng. Chọn hướng trả lời câu hỏi còn mở. Một lỗi dữ liệu đầu vào có thể được giải thích ở source mà chưa cần xem mọi metric host.

## 13. Những lỗi thường gặp

| Lỗi | Hệ quả | Cách cải thiện |
| --- | --- | --- |
| Request ID được coi là trace ID | Liên kết không đúng hoặc không có trace | Dùng ngữ cảnh tracer và định dạng hỗ trợ |
| Host của forwarder bị coi là host ứng dụng | Điều tra sai tài nguyên | Giữ nguồn gốc trong mapping |
| Xem container hiện tại cho log của lần chạy trước | Nhầm phiên bản/tài nguyên | Đối chiếu định danh và vòng đời |
| Nhìn CPU cùng lúc rồi kết luận nguyên nhân | Nhầm tương quan với cơ chế | Kiểm tra trace, phạm vi và workload khác |
| Child span lỗi được gọi là request cuối lỗi | Đánh giá sai tác động | Đọc kết quả cùng retry và span cha |
| Mở main branch theo line stack trace | Đọc sai code đã chạy | Khớp commit/artifact |
| Source mặc định được coi là config runtime | Bỏ qua override môi trường | Kiểm tra cấu hình hiệu lực |
| Thiếu link được coi là không có sự kiện | Bỏ qua sampling/quyền/lưu giữ | Phân loại mắt xích thiếu |

## 14. Bài thực hành điều tra từ một log

Trong môi trường được phép:

1. Tạo hoặc chọn một log tổng hợp của một thao tác được instrument.
2. Ghi service/env/version và thời gian chính thức.
3. Kiểm tra trace/span ID đã được nhận diện đúng.
4. Mở trace hoặc tìm bằng ID, xác nhận thao tác liên quan.
5. Xác định host/container/Pod thực sự phát log nếu mô hình nguồn có những tài nguyên đó.
6. Xem một tín hiệu tài nguyên cùng thời gian và nêu điều nó chứng minh được.
7. Xác định artifact hoặc commit đã triển khai.
8. Mở frame/file đúng phiên bản nếu source integration và quyền cho phép.
9. Nêu một liên kết chưa có và nguyên nhân cần kiểm tra, không tự tạo metadata giả.
10. Viết kết luận gồm quan sát, giả thuyết và bước kiểm chứng tiếp theo.

Bài học hoàn tất khi người học đi từ một log sang các ngữ cảnh đúng nguồn, đúng thời gian và đúng phiên bản. Những liên kết trong Datadog lúc đó trở thành đường dẫn tới bằng chứng bổ sung, giúp điều tra có phương pháp thay vì chỉ mở nhiều màn hình rồi suy nguyên nhân từ sự trùng hợp.