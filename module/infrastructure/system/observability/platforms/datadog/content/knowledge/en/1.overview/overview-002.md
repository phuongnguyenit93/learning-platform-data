# Vị trí của Datadog trong kiến trúc ứng dụng và hạ tầng

Datadog nằm trong lớp quan sát và vận hành của hệ thống: nó nhận dữ liệu từ hạ tầng, ứng dụng và các dịch vụ phụ thuộc, rồi giúp người vận hành hiểu hệ thống đang làm gì, gặp vấn đề ở đâu và ảnh hưởng đến người dùng như thế nào. Để dùng Datadog hiệu quả, cần phân biệt kiến trúc chạy nghiệp vụ với kiến trúc thu thập tín hiệu về nghiệp vụ đó.

Bài học này tập trung vào vị trí của Datadog trong một hệ thống thực tế, cách metrics, logs và traces đi từ nguồn phát đến nơi phân tích, cùng những quyết định kiến trúc liên quan đến độ tin cậy, tag và chi phí thu thập.

## 1. Hai luồng cần tách biệt trong sơ đồ hệ thống

Hãy xét một ứng dụng đặt hàng:

- Người dùng mở giao diện, đăng nhập và gửi yêu cầu đặt hàng.
- API kiểm tra dữ liệu, gọi dịch vụ tồn kho và ghi đơn hàng vào cơ sở dữ liệu.
- Một worker xử lý thanh toán hoặc gửi thông báo thông qua hàng đợi.

Đó là **luồng nghiệp vụ**. Hệ thống phải tiếp tục cung cấp các chức năng này ngay cả khi dashboard quan sát tạm thời không truy cập được.

Song song với luồng nghiệp vụ là **luồng telemetry**, tức dữ liệu mô tả hoạt động của hệ thống:

- Metrics cho biết số yêu cầu, mức sử dụng CPU, độ dài hàng đợi hoặc phân bố thời gian phản hồi.
- Logs ghi nhận những sự kiện cụ thể như một yêu cầu thất bại hoặc một lần kết nối cơ sở dữ liệu bị lỗi.
- Traces ghi lại các bước thực thi của một yêu cầu hoặc một công việc, cùng quan hệ giữa các bước đó.

Datadog nhận các tín hiệu này để xây dựng góc nhìn vận hành. Trong kiến trúc thông thường, API của ứng dụng không cần gọi Datadog để quyết định một đơn hàng có được tạo hay không. Việc thêm instrumentation không biến Datadog thành dịch vụ xử lý đơn hàng.

> Nguyên tắc thiết kế: telemetry cần hỗ trợ vận hành, nhưng sự cố ở đường xuất telemetry không nên trở thành điều kiện làm nghiệp vụ thất bại.

Điều đó không có nghĩa instrumentation hoàn toàn không có tác động. Thư viện tracing, hàng đợi xuất dữ liệu, agent và xử lý logs đều dùng tài nguyên. Cần đặt giới hạn phù hợp và quan sát chính cơ chế thu thập.

## 2. Sơ đồ vị trí tổng thể

```mermaid
flowchart LR
    U[Người dùng] --> FE[Giao diện]
    FE --> API[API ứng dụng]
    API --> DB[(Cơ sở dữ liệu)]
    API --> Q[Hàng đợi]
    Q --> W[Worker]

    API -. logs, metrics, traces .-> COL[Agent hoặc bộ thu thập]
    W -. logs, metrics, traces .-> COL
    HOST[Máy chủ hoặc node] -. metrics, logs .-> COL
    DB -. tín hiệu giám sát đã cấu hình .-> COL
    COL -. xuất telemetry .-> DD[Datadog]
    CLOUD[Nền tảng cloud] -. tích hợp dịch vụ .-> DD
    DD --> VIEW[Dashboard và điều tra]
    DD --> ALERT[Cảnh báo và xử lý sự cố]
```

Mũi tên liền giữa các thành phần nghiệp vụ thể hiện đường xử lý của ứng dụng. Mũi tên nét đứt thể hiện đường xuất dữ liệu quan sát. Đây là sơ đồ khái niệm; cách triển khai cụ thể có thể dùng Datadog Agent, bộ thu thập tương thích, tích hợp dịch vụ hoặc đường gửi dữ liệu trực tiếp.

Không phải mọi nguồn dữ liệu đều phải đi qua một Agent duy nhất. Chẳng hạn, tín hiệu từ một dịch vụ cloud được quản lý có thể được lấy thông qua tích hợp với nền tảng cloud; log ứng dụng có thể đi qua một tuyến thu thập riêng; dữ liệu trình duyệt có cơ chế thu thập riêng. Điều cần giữ nhất quán là danh tính dịch vụ và ngữ cảnh liên kết giữa các tín hiệu.

## 3. Datadog thuộc lớp nào trong kiến trúc?

Có thể chia hệ thống thành bốn lớp để xác định trách nhiệm:

| Lớp | Thành phần ví dụ | Vai trò đối với quan sát |
|---|---|---|
| Nghiệp vụ | API, frontend, worker, dịch vụ thanh toán | Thực thi chức năng và phát sinh tín hiệu về hành vi |
| Nền tảng chạy | Máy ảo, container, Kubernetes, mạng, cơ sở dữ liệu | Cung cấp tài nguyên và tín hiệu về trạng thái hạ tầng |
| Thu thập và chuyển tiếp | Instrumentation, Agent, bộ thu thập, tích hợp cloud | Nhận tín hiệu, thêm ngữ cảnh, xử lý và chuyển tiếp theo cấu hình |
| Phân tích và vận hành | Datadog, dashboard, monitor, công cụ điều tra | Tập hợp tín hiệu để phát hiện, giải thích và hỗ trợ ứng phó sự cố |

Một thành phần có thể tham gia nhiều lớp. Agent chạy trên máy chủ là một phần của cơ chế quan sát nhưng vẫn tiêu thụ CPU, bộ nhớ và băng thông của nền tảng đó. Thư viện tracing nằm trong tiến trình ứng dụng, nên cấu hình của nó cần được xem xét cùng việc triển khai ứng dụng.

Cách phân lớp này giúp tránh hai nhầm lẫn:

1. Cài Agent không đồng nghĩa đã quan sát đầy đủ hành vi bên trong mã ứng dụng.
2. Có traces ứng dụng không đồng nghĩa đã nhìn thấy mọi giới hạn tài nguyên của máy chủ, node, cơ sở dữ liệu hay mạng.

Để điều tra tốt, thường cần kết hợp tín hiệu từ cả ứng dụng và hạ tầng.

## 4. Các thành phần đưa dữ liệu vào Datadog

### 4.1. Instrumentation ở trong hoặc gần ứng dụng

Instrumentation là việc bổ sung cơ chế ghi nhận hoạt động. Nó có thể đến từ thư viện tracing, tích hợp tự động với framework, đoạn mã đo nghiệp vụ hoặc logger của ứng dụng.

Ví dụ, khi API nhận yêu cầu tạo đơn hàng, instrumentation có thể ghi nhận:

- Thời điểm bắt đầu và kết thúc xử lý.
- Các bước gọi cơ sở dữ liệu và dịch vụ tồn kho.
- Trạng thái thành công hoặc lỗi của từng bước.
- Ngữ cảnh giúp liên kết các bước trong cùng một trace.

Instrumentation tự động có thể giúp nhìn thấy nhiều hoạt động phổ biến, nhưng các ranh giới nghiệp vụ quan trọng đôi khi vẫn cần được mô tả rõ trong mã. Ví dụ, một bước kiểm tra hạn mức tín dụng không nhất thiết được hiểu đầy đủ chỉ từ các cuộc gọi HTTP và SQL bên dưới.

Cần tránh đưa bí mật hoặc dữ liệu cá nhân không cần thiết vào tên span, log hay thuộc tính được xuất ra. Việc quan sát nên được thiết kế từ nguồn phát, không chỉ xử lý ở màn hình tìm kiếm.

### 4.2. Agent hoặc bộ thu thập

Agent hoặc bộ thu thập thường nằm gần nguồn dữ liệu. Tùy cách triển khai, nó có thể thu metrics của máy chủ, nhận telemetry từ ứng dụng, đọc log đã cấu hình và chuyển dữ liệu ra ngoài môi trường chạy.

Vai trò chính của lớp này là:

- Tập trung một số cấu hình thu thập tại vị trí phù hợp.
- Bổ sung thông tin về host, container hoặc môi trường triển khai.
- Chuyển dữ liệu đến đích quan sát theo tuyến được cấu hình.
- Áp dụng những xử lý được hỗ trợ và đã cấu hình, chẳng hạn lọc hoặc loại bỏ dữ liệu không cần thiết.

Không nên coi bộ thu thập là kho lưu trữ vô hạn. Khả năng đệm, giới hạn hàng đợi, thời gian thử lại và hành vi khi mất kết nối phụ thuộc thành phần cùng cấu hình triển khai. Nếu cần đảm bảo lưu log theo yêu cầu riêng, phải thiết kế đường lưu trữ và cơ chế phục hồi tương ứng.

### 4.3. Tích hợp với dịch vụ cloud và dịch vụ được quản lý

Với cơ sở dữ liệu được quản lý, load balancer hoặc dịch vụ hàng đợi, tổ chức có thể không truy cập được máy chủ bên dưới. Khi đó, tín hiệu thường đến từ giao diện giám sát của nhà cung cấp hoặc tích hợp phù hợp.

Một tích hợp cần được xem như một kết nối có phạm vi quyền và phạm vi dữ liệu rõ ràng:

- Nó được phép đọc tài khoản, dự án hoặc tài nguyên nào?
- Nó thu những loại tín hiệu nào?
- Nó gắn ngữ cảnh tài nguyên vào dữ liệu bằng cách nào?
- Khi không có dữ liệu, nguyên nhân là dịch vụ không hoạt động hay kết nối thu thập gặp lỗi?

Tích hợp hạ tầng cho biết trạng thái của dịch vụ phụ thuộc, nhưng không tự thay thế instrumentation trong ứng dụng gọi đến dịch vụ đó. Chẳng hạn, metrics cơ sở dữ liệu và span truy vấn từ ứng dụng trả lời những câu hỏi khác nhau.

### 4.4. Các nguồn bổ sung

Kiến trúc quan sát còn có thể bao gồm dữ liệu trải nghiệm trình duyệt, kiểm tra tổng hợp, sự kiện triển khai và metrics nghiệp vụ. Các nguồn này giúp đặt câu hỏi từ phía người dùng hoặc từ một mốc thay đổi, thay vì chỉ bắt đầu bằng CPU và bộ nhớ.

Ví dụ, việc gắn một đợt phát hành với thời điểm độ trễ tăng giúp khoanh vùng điều tra. Tuy nhiên, hai sự kiện xuất hiện gần nhau chưa đủ để khẳng định quan hệ nhân quả; vẫn phải kiểm tra đường xử lý và các tín hiệu hỗ trợ.

## 5. Vị trí triển khai trong các kiểu hệ thống phổ biến

### 5.1. Ứng dụng trên máy ảo

Một mô hình đơn giản là ứng dụng và Agent cùng chạy trên máy ảo. Ứng dụng ghi log, phát metrics hoặc traces theo cơ chế đã cấu hình; Agent thu dữ liệu của máy và chuyển telemetry đến Datadog.

Các điểm cần thiết kế:

- Agent đọc được đúng nguồn log mà không được cấp quyền quá rộng.
- Tiến trình ứng dụng biết nơi gửi telemetry khi cần một bộ thu thập cục bộ.
- Có đường kết nối ra ngoài đến đích thu thập phù hợp.
- Tài nguyên dành cho Agent đủ để hoạt động mà không gây tranh chấp đáng kể với ứng dụng.

Nhờ kết hợp dữ liệu host và ứng dụng, nhóm vận hành có thể kiểm tra liệu độ trễ tăng có đi kèm CPU bão hòa, áp lực bộ nhớ hay vấn đề ở dịch vụ phụ thuộc hay không.

### 5.2. Ứng dụng trên Kubernetes

Trong Kubernetes, một cách triển khai phổ biến là có Agent tại các node và một số thành phần thu thập ngữ cảnh ở cấp cluster tùy cấu hình. Ứng dụng vẫn cần instrumentation phù hợp để có traces và các tín hiệu bên trong tiến trình.

Các tên pod thường thay đổi qua mỗi lần triển khai. Vì thế, quan sát chỉ dựa trên một pod cụ thể dễ mất tính liên tục. Cần giữ được cả hai góc nhìn:

- **Góc nhìn dịch vụ:** cùng một dịch vụ hoạt động ra sao qua nhiều pod và phiên bản?
- **Góc nhìn tài nguyên:** pod hoặc node nào đang bất thường trong thời điểm điều tra?

Tag và metadata đóng vai trò nối hai góc nhìn này. Một node gặp vấn đề có thể ảnh hưởng nhiều dịch vụ; một dịch vụ gặp lỗi có thể chạy trên nhiều node khỏe mạnh. Datadog hỗ trợ tập hợp và đối chiếu tín hiệu, nhưng kiến trúc thu thập phải cung cấp đủ ngữ cảnh để làm điều đó.

### 5.3. Serverless và môi trường có vòng đời ngắn

Không phải môi trường nào cũng có máy chủ lâu dài để đặt Agent theo mô hình truyền thống. Với workload có vòng đời ngắn, cần chọn cơ chế instrumentation và xuất telemetry phù hợp với thời điểm khởi tạo, thực thi và kết thúc.

Câu hỏi kiến trúc quan trọng là: dữ liệu được xuất vào lúc nào, có còn trong bộ đệm khi tiến trình dừng hay không, và ứng dụng chịu thêm bao nhiêu tài nguyên cho việc ghi nhận? Không nên sao chép nguyên cấu hình của máy ảo sang môi trường này.

### 5.4. Hệ thống hybrid hoặc nhiều tài khoản cloud

Một ứng dụng có thể chạy ở nhiều trung tâm dữ liệu, vùng hoặc tài khoản cloud. Datadog tạo một nơi phân tích chung cho các tín hiệu được gửi vào, nhưng không tự làm cho mạng giữa các hệ thống kết nối được và không thay thế cơ chế quản lý danh tính của từng nền tảng.

Cần thống nhất cách đặt tên môi trường, dịch vụ và chủ sở hữu. Nếu một phía dùng tên môi trường là `prod`, phía khác dùng `production` mà không có quy ước chung, việc truy vấn và đối chiếu sẽ dễ thiếu dữ liệu.

## 6. Ba tín hiệu nhìn cùng một sự cố như thế nào?

Giả sử người dùng phản ánh rằng chức năng đặt hàng chậm sau một đợt triển khai.

| Tín hiệu | Câu hỏi có thể trả lời | Giới hạn cần nhớ |
|---|---|---|
| Metrics | Độ trễ bắt đầu tăng khi nào? Tỷ lệ lỗi và lưu lượng có thay đổi không? | Dữ liệu tổng hợp thường không giải thích đầy đủ một yêu cầu cụ thể |
| Traces | Yêu cầu dành thời gian ở bước nào? Dịch vụ hoặc truy vấn nào nằm trên đường chậm? | Những yêu cầu không được thu hoặc giữ lại có thể không còn để xem chi tiết |
| Logs | Mã lỗi, thông báo hoặc ngữ cảnh nào xuất hiện ở bước lỗi? | Log thiếu cấu trúc hoặc thiếu ngữ cảnh liên kết làm điều tra khó hơn |

Một tiến trình điều tra hợp lý:

1. Xác định khoảng thời gian và dịch vụ bị ảnh hưởng qua metrics.
2. Đối chiếu theo môi trường và phiên bản triển khai.
3. Tìm traces có độ trễ cao trong phạm vi đó.
4. Xác định bước chậm hoặc lỗi nằm trong ứng dụng, truy vấn cơ sở dữ liệu hay cuộc gọi sang dịch vụ khác.
5. Tìm logs liên quan để hiểu thông báo và ngữ cảnh của bước đó.
6. Kiểm tra metrics của tài nguyên liên quan để đánh giá giả thuyết.

Ví dụ, traces cho thấy phần lớn thời gian nằm ở truy vấn cơ sở dữ liệu. Logs lại ghi nhận thời gian chờ lấy kết nối tăng. Metrics cơ sở dữ liệu chưa cho thấy tải tăng tương ứng. Những bằng chứng này gợi ý cần kiểm tra pool kết nối trong ứng dụng, thay vì kết luận ngay rằng máy chủ cơ sở dữ liệu thiếu CPU.

Kết luận ở mỗi bước vẫn là giả thuyết cho đến khi có bằng chứng phù hợp. Datadog giúp rút ngắn hành trình nối bằng chứng; nó không tự biến sự trùng thời điểm thành nguyên nhân.

## 7. Ngữ cảnh chung là điều kiện để liên kết dữ liệu

### 7.1. Danh tính dịch vụ và môi trường

Một bộ ngữ cảnh hữu ích thường mô tả:

| Thuộc tính | Ví dụ minh họa | Mục đích |
|---|---|---|
| Dịch vụ | `order-api` | Nhóm tín hiệu theo ranh giới ứng dụng |
| Môi trường | `production` | Tách dữ liệu vận hành thật với thử nghiệm |
| Phiên bản | `2026.11.29.1` | Đối chiếu hành vi giữa các đợt phát hành |
| Chủ sở hữu | `commerce` | Hỗ trợ phân công điều tra và quản lý |
| Vùng triển khai | `region-a` | Phát hiện vấn đề chỉ xảy ra ở một khu vực |

Trong Datadog, `env`, `service` và `version` là các tag quan trọng để thống nhất nhận diện dịch vụ. Các giá trị cần được áp dụng nhất quán tại nguồn và trong cấu hình thu thập; việc điền đúng tag ở một nơi không bảo đảm mọi loại dữ liệu khác đã tự có cùng tag.

### 7.2. Ngữ cảnh theo yêu cầu

Để nối các bước xử lý qua nhiều dịch vụ, tracing cần truyền ngữ cảnh giữa các thành phần. Khi dịch vụ A gọi dịch vụ B, nếu ngữ cảnh không được truyền hoặc không được trích xuất đúng, hai phần xử lý có thể xuất hiện như các trace rời nhau.

Với hàng đợi, cần xem xét cả phía gửi và phía nhận. Việc có trace của producer không tự bảo đảm worker nhận được ngữ cảnh tương ứng.

Đối với logs, cần cấu hình phù hợp để ghi thông tin liên kết với trace khi ứng dụng đang xử lý trong ngữ cảnh đó. Một log nền không thuộc yêu cầu nào không nhất thiết có trace tương ứng. Không nên tạo một định danh giả chỉ để làm mọi dòng log trông như đã liên kết.

### 7.3. Tag không thay thế định danh sự kiện

Một tag cho metrics nên phục vụ phân nhóm ổn định. Nếu gắn từng mã đơn hàng hoặc từng mã yêu cầu thành một giá trị tag, số tổ hợp có thể tăng rất nhanh.

Ví dụ, một metric có 4 môi trường, 20 dịch vụ và 3 kết quả đã có thể tạo nhiều tổ hợp. Nếu thêm mã đơn hàng với hàng triệu giá trị, không gian tổ hợp tăng mạnh. Số chuỗi thời gian thực tế còn phụ thuộc những tổ hợp thực sự xuất hiện và cách dữ liệu được thu, nhưng hướng tác động là rõ ràng: nhãn có quá nhiều giá trị làm việc quản lý dữ liệu khó hơn.

Thông tin chi tiết của một sự kiện thường phù hợp hơn với log hoặc thuộc tính trace, kèm chính sách dữ liệu và bảo mật phù hợp. Điều này không có nghĩa các thuộc tính đó miễn phí hoặc không cần giới hạn; mỗi loại tín hiệu vẫn có cách thu, xử lý và lưu riêng.

## 8. Datadog không thay thế các thành phần nào?

Đặt đúng ranh giới giúp đưa ra quyết định khi có sự cố:

| Thành phần hoặc trách nhiệm | Quan hệ với Datadog |
|---|---|
| Cơ sở dữ liệu nghiệp vụ | Datadog quan sát hành vi và sức khỏe; dữ liệu nghiệp vụ vẫn nằm trong hệ thống lưu trữ được thiết kế cho nó |
| Load balancer và service discovery | Đường định tuyến yêu cầu vẫn do nền tảng ứng dụng đảm nhiệm |
| CI/CD | Datadog có thể nhận ngữ cảnh triển khai; quy trình xây dựng và phát hành vẫn có hệ thống thực thi riêng |
| Sao lưu và phục hồi | Có cảnh báo về sự cố không đồng nghĩa đã có bản sao lưu hoặc phương án phục hồi |
| Runbook và người chịu trách nhiệm | Monitor cần gắn với hành động và chủ sở hữu; dashboard tự nó không giải quyết sự cố |
| Kiểm soát truy cập và quản lý bí mật | Cơ chế quan sát cần tuân theo quyền truy cập của tổ chức và không được trở thành nơi phát tán bí mật |

Một thông báo cảnh báo chỉ có giá trị vận hành khi người nhận hiểu ảnh hưởng, biết kiểm tra ở đâu và có khả năng hành động.

## 9. Thiết kế đường telemetry khi xảy ra lỗi

### 9.1. Đường thu thập phải có giới hạn

Nếu mạng tới đích thu thập gián đoạn, cần biết thành phần xuất dữ liệu sẽ thử lại, đệm hay loại bỏ theo cách nào. Các lựa chọn này đánh đổi giữa khả năng giữ dữ liệu và tài nguyên tiêu thụ.

Một thiết kế cần trả lời được:

- Bộ đệm dùng bộ nhớ hay đĩa và có giới hạn bao nhiêu?
- Khi đầy, tín hiệu nào bị giảm hoặc loại bỏ?
- Mất telemetry có làm request nghiệp vụ chờ lâu không?
- Khi kết nối phục hồi, lưu lượng gửi bù có gây áp lực lên mạng hoặc máy chủ không?

Không mặc định rằng mọi loại telemetry đều được gửi bất đồng bộ hoặc không thể bị mất. Phải xác nhận hành vi của thành phần thực tế khi triển khai.

### 9.2. Không có dữ liệu khác với giá trị bằng không

Nếu biểu đồ số lỗi về 0, có thể ứng dụng đã hết lỗi. Nhưng cũng có thể ứng dụng hoặc đường thu thập đã dừng nên không còn điểm dữ liệu.

Cần phân biệt:

- **Giá trị 0:** có dữ liệu đo cho biết không phát sinh lỗi trong phạm vi đo.
- **Không có dữ liệu:** chưa đủ bằng chứng để kết luận hệ thống khỏe.

Một hệ thống quan sát nên có cách phát hiện việc mất tín hiệu quan trọng, phù hợp với chu kỳ hoạt động của nguồn phát. Workload chạy theo lịch không thể dùng cùng giả định về tính liên tục với API phục vụ liên tục.

### 9.3. Quan sát chính hệ thống quan sát

Khi ứng dụng vẫn chạy nhưng Datadog không nhận đủ dữ liệu, cần kiểm tra từng chặng:

1. Nguồn có phát tín hiệu không?
2. Instrumentation có hoạt động trong tiến trình đúng không?
3. Agent hoặc bộ thu thập có nhận được dữ liệu không?
4. Có lỗi quyền đọc, cấu hình đích gửi, mạng hoặc xác thực không?
5. Dữ liệu có bị lọc, lấy mẫu hoặc gắn sai ngữ cảnh không?
6. Truy vấn có chọn đúng thời gian, môi trường và dịch vụ không?

Việc mất một loại tín hiệu không chứng minh rằng mọi loại khác cũng mất. Logs, traces và metrics có thể đi qua các tuyến khác nhau.

## 10. Ranh giới bảo mật và quyền sở hữu dữ liệu

Telemetry đi qua một ranh giới dữ liệu khi rời ứng dụng hoặc môi trường hạ tầng. Kiến trúc cần xác định dữ liệu nào được phép gửi, ai được phép xem và ai chịu trách nhiệm cấu hình.

Các quyết định cơ bản gồm:

- Loại bỏ hoặc che thông tin nhạy cảm càng sớm càng phù hợp, ưu tiên tránh phát sinh dữ liệu không cần thiết.
- Giới hạn quyền của tích hợp cloud theo nhu cầu thu thập.
- Bảo vệ thông tin xác thực dùng để gửi và truy vấn dữ liệu.
- Tách quyền cấu hình thu thập, quản lý cảnh báo và xem dữ liệu theo vai trò thực tế.
- Xác định nơi tiếp nhận, chính sách lưu giữ và phạm vi truy cập theo yêu cầu của tổ chức.

Không đưa khóa gửi dữ liệu hoặc khóa truy vấn dành cho hệ thống tin cậy vào mã frontend công khai. Với cơ chế thu thập ở phía trình duyệt, cần dùng đúng loại cấu hình được thiết kế cho môi trường đó và giới hạn phù hợp.

Tag như tên dịch vụ hoặc môi trường cũng cần được quản lý: nếu chứa dữ liệu cá nhân hoặc bí mật, chúng có thể xuất hiện trên nhiều màn hình và trong nhiều truy vấn.

## 11. Chi phí thu thập là một phần của kiến trúc

Một hệ thống tạo ra lượng telemetry lớn có thể gây chi phí ở nhiều chặng: CPU của ứng dụng, tài nguyên bộ thu thập, băng thông, lượng dữ liệu gửi vào, xử lý và lưu giữ. Các yếu tố tính phí cụ thể phụ thuộc sản phẩm và thỏa thuận sử dụng; không nên suy ra ngân sách từ số lượng máy chủ đơn thuần.

Những quyết định kiến trúc thường ảnh hưởng trực tiếp đến lượng dữ liệu:

| Quyết định | Giá trị đem lại | Điểm cần kiểm soát |
|---|---|---|
| Ghi log chi tiết mọi yêu cầu | Nhiều ngữ cảnh để điều tra | Khối lượng lớn, dữ liệu nhạy cảm và log lặp |
| Thu traces với độ bao phủ cao | Dễ tìm yêu cầu cụ thể hơn | Tài nguyên thu thập và lượng dữ liệu cần xử lý |
| Thêm tag hoặc thuộc tính | Lọc và liên kết tốt hơn | Số lượng giá trị, tính nhất quán và nhu cầu thực tế |
| Giữ dữ liệu lâu hơn | Điều tra hồi cứu và so sánh theo thời gian | Chi phí, yêu cầu truy cập và chính sách lưu giữ |
| Thu tín hiệu từ mọi môi trường | Phát hiện lỗi sớm hơn | Nhiễu từ thử nghiệm và tài nguyên không còn cần thiết |

Cần phân biệt lấy mẫu traces, lọc logs và giảm số chuỗi metrics. Đây là những cơ chế khác nhau, tác động lên những khả năng điều tra khác nhau. Giảm một loại dữ liệu không tự giảm tương ứng các loại còn lại.

Một quy trình hợp lý là xác định câu hỏi vận hành trước, chọn tín hiệu đủ để trả lời, rồi điều chỉnh mức chi tiết theo rủi ro và nhu cầu thực tế. Không nên tăng thu thập chỉ vì chưa hiểu đang thiếu câu hỏi nào.

## 12. Bài tập thiết kế: dịch vụ đặt hàng

### Bối cảnh

Một hệ thống có frontend, `order-api`, cơ sở dữ liệu, hàng đợi và `payment-worker`. API và worker chạy trên Kubernetes. Cơ sở dữ liệu và hàng đợi là dịch vụ được quản lý. Nhóm vận hành cần biết khi nào việc tạo đơn chậm và điều tra được một trường hợp lỗi.

### Bước 1: Vẽ đường nghiệp vụ

Viết lại đường xử lý:

```text
Người dùng -> Frontend -> order-api -> Cơ sở dữ liệu
                                  -> Hàng đợi -> payment-worker
```

Ghi rõ bước nào đồng bộ và bước nào xử lý sau. Nếu worker thanh toán xử lý bất đồng bộ, độ trễ của API và thời gian hoàn tất thanh toán là hai phép đo khác nhau; một phép đo không thay thế phép đo kia.

### Bước 2: Gắn nguồn tín hiệu

- API: số yêu cầu, tỷ lệ lỗi, độ trễ, traces của các bước xử lý và logs có cấu trúc.
- Worker: số công việc hoàn tất, lỗi xử lý, thời gian xử lý và tín hiệu về công việc tồn đọng khi có thể đo được.
- Kubernetes: trạng thái và tài nguyên của pod, node theo phạm vi thu thập.
- Cơ sở dữ liệu và hàng đợi: tín hiệu qua tích hợp phù hợp với dịch vụ được quản lý.
- Đợt triển khai: thông tin phiên bản để đối chiếu thay đổi hành vi.

### Bước 3: Chọn vị trí thu thập

Đặt bộ thu thập phù hợp ở lớp Kubernetes, cấu hình instrumentation cho API và worker, thiết lập tích hợp cho dịch vụ được quản lý. Xác định riêng đường log nếu log không đi cùng đường traces.

Sơ đồ phải cho thấy các mũi tên telemetry đến Datadog mà không chèn Datadog vào đường phê duyệt đơn hàng hoặc thanh toán.

### Bước 4: Thống nhất ngữ cảnh

Chọn giá trị nhất quán cho môi trường, dịch vụ, phiên bản và chủ sở hữu. Thiết kế truyền ngữ cảnh tracing qua HTTP và hàng đợi khi cơ chế sử dụng hỗ trợ. Không dùng mã đơn hàng làm tag của metric.

### Bước 5: Mô tả một tình huống mất telemetry

Giả sử Agent không gửi được dữ liệu trong một khoảng thời gian. Mô tả hệ thống nghiệp vụ tiếp tục hoạt động như thế nào, giới hạn tài nguyên của bộ thu thập ra sao và nhóm vận hành phát hiện mất tín hiệu bằng cách nào.

Không cần giả định rằng dữ liệu chắc chắn sẽ được gửi bù đầy đủ; đáp án phải gắn với cơ chế đệm và xuất dữ liệu đã chọn.

### Kết quả mong đợi

Một bản thiết kế đạt yêu cầu cần chỉ ra được:

- Ranh giới giữa xử lý nghiệp vụ và xuất telemetry.
- Nguồn phát của từng loại tín hiệu cùng vị trí thu thập.
- Ngữ cảnh dùng để nối dữ liệu giữa ứng dụng và hạ tầng.
- Cách tìm nguyên nhân cho một yêu cầu chậm hoặc một công việc thất bại.
- Hành vi khi đường quan sát gặp sự cố.
- Những dữ liệu cần giới hạn để kiểm soát tài nguyên, bảo mật và chi phí.

## 13. Tự kiểm tra kiến thức

1. Vì sao cài Agent trên mọi node vẫn có thể chưa thấy các bước xử lý bên trong ứng dụng?
2. Nếu API hoạt động bình thường nhưng không thấy log mới, bạn sẽ kiểm tra các chặng nào?
3. Vì sao một biểu đồ trống không đủ chứng minh tỷ lệ lỗi đang bằng 0?
4. Khi nào cần nhìn theo dịch vụ, và khi nào cần nhìn theo pod hoặc node?
5. Mã đơn hàng phù hợp với loại dữ liệu nào hơn là tag của một metric tổng hợp? Vì sao?
6. Nếu trace bị tách tại hàng đợi, cần xem xét phần nào ở producer và consumer?
7. Sự cố ở đường gửi telemetry có thể ảnh hưởng ứng dụng qua những tài nguyên hoặc cơ chế nào?
8. Với một yêu cầu điều tra mới, làm thế nào quyết định nên thêm metric, log hay span?

Sau bài học, bạn nên có thể đặt Datadog đúng vào sơ đồ hệ thống: nguồn dữ liệu nằm ở ứng dụng và hạ tầng, lớp thu thập đưa tín hiệu ra ngoài, còn Datadog cung cấp nơi liên kết, phân tích và chuyển tín hiệu thành hành động vận hành.