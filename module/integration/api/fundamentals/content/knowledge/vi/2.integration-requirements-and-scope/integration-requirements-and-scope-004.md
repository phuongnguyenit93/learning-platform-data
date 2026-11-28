# Thu thập yêu cầu về độ trễ, lưu lượng, tính sẵn sàng và độ mới dữ liệu

## 1. Vì sao cần thu thập các yêu cầu này trước khi thiết kế API?

Trong mô-đun **INTEGRATION_API_FUNDAMENTALS**, API được xem là **hợp đồng giao tiếp giữa các hệ thống**. Hợp đồng không chỉ mô tả đường dẫn, phương thức HTTP, request body và response body, mà còn cần làm rõ những điều kiện vận hành mà bên cung cấp và bên sử dụng cùng dựa vào.

Xét một nền tảng bán hàng tích hợp với **hệ thống quản lý kho (WMS)**:

- Website cần hiển thị số lượng hàng tồn khi khách xem sản phẩm.
- Dịch vụ đặt hàng cần giữ hàng để tránh bán vượt tồn kho.
- WMS cập nhật tồn kho sau mỗi lần nhập, xuất hoặc kiểm kê.
- Đối tác vận chuyển cần nhận các thay đổi trạng thái đơn hàng.

Các bên có thể đưa ra yêu cầu như: “API phải nhanh”, “chịu được nhiều đơn”, “luôn hoạt động”, “dữ liệu tồn kho phải theo thời gian thực”. Những câu này là **điểm khởi đầu để hỏi**, chưa phải tiêu chí đủ rõ để thiết kế hoặc nghiệm thu.

Một yêu cầu dùng được trong hợp đồng cần trả lời: **đo đại lượng gì, tại đâu, trên luồng nào, dưới tải nào, trong khoảng thời gian nào, bằng phương pháp nào và chuyện gì xảy ra nếu không đạt?**

Bài học tập trung vào bốn nhóm yêu cầu:

| Nhóm yêu cầu | Câu hỏi trung tâm | Ví dụ phát biểu có thể đo |
| --- | --- | --- |
| **Độ trễ (latency)** | Từ lúc bắt đầu đến lúc có kết quả mất bao lâu? | 95% lần gọi GET tồn kho hoàn tất trong 300 ms tại tải định mức |
| **Lưu lượng (traffic/throughput)** | Bao nhiêu request/sự kiện đi qua hệ thống, đặc biệt lúc cao điểm? | Trung bình 80 request/giây; đỉnh dự kiến 400 request/giây trong 5 phút |
| **Tính sẵn sàng (availability)** | Khi nào dịch vụ có thể thực hiện chức năng đã cam kết? | Tỷ lệ phản hồi đúng cho request hợp lệ đạt ít nhất 99,9% mỗi tháng |
| **Độ mới dữ liệu (data freshness)** | Dữ liệu mà bên sử dụng thấy chậm hơn nguồn bao lâu? | 99% thay đổi tồn kho được phản ánh ở API đọc trong vòng 20 giây |

**Phân biệt quan trọng:** Độ trễ trả lời một request không đồng nghĩa với độ mới của dữ liệu trong response. Một API có thể trả kết quả trong **50 ms** nhưng số lượng hàng tồn đã **cũ 10 phút**.

## 2. Bắt đầu bằng luồng nghiệp vụ và ranh giới tích hợp

Không nên thu thập chỉ số hiệu năng cho “toàn bộ hệ thống” rồi áp dụng đồng loạt. Trước hết, cần biết **ai gọi ai, để làm gì, dữ liệu xuất phát từ đâu, kết quả được sử dụng ở đâu**.

Ví dụ luồng đọc tồn kho:

~~~mermaid
flowchart LR
    W["WMS: nguồn tồn kho"] -->|"Phát sinh thay đổi"| E["Đồng bộ sự kiện/CDC"]
    E --> P["Dịch vụ tồn kho"]
    P -->|"GET /inventory/{sku}"| A["API Gateway"]
    A --> B["Website bán hàng"]
~~~

Trong luồng này có ít nhất **hai thời gian cần đo riêng**:

1. **Độ trễ HTTP**: website gửi GET đến API Gateway cho tới khi nhận xong response.
2. **Độ mới dữ liệu**: WMS ghi nhận thay đổi tồn kho cho tới khi website có thể đọc được giá trị mới qua API.

Luồng **giữ hàng** lại có yêu cầu khác:

~~~mermaid
flowchart LR
    O["Dịch vụ đặt hàng"] -->|"POST /reservations"| R["API giữ hàng"]
    R --> L["Nguồn tồn kho có kiểm soát đồng thời"]
    L --> R
    R -->|"Kết quả giữ hàng"| O
~~~

Ở đây, tính đúng đắn của việc giữ hàng và ngăn **bán vượt tồn** có thể quan trọng hơn việc trả response thật nhanh. Giá trị tồn kho hiển thị trên trang sản phẩm có thể là dữ liệu gần đúng; quyết định giữ hàng cuối cùng phải dựa trên cơ chế kiểm tra và cập nhật có kiểm soát.

### Những thông tin cần chốt trước khi hỏi về chỉ số

| Cần xác định | Câu hỏi gợi mở | Vì sao ảnh hưởng đến yêu cầu? |
| --- | --- | --- |
| **Mục đích nghiệp vụ** | API phục vụ hiển thị, báo giá, thanh toán hay đồng bộ nền? | Mỗi luồng chịu được độ trễ và dữ liệu cũ khác nhau |
| **Consumer** | Ai gọi API: trình duyệt, dịch vụ nội bộ, đối tác, batch job? | Vị trí mạng, quyền truy cập và nhịp gọi khác nhau |
| **Nguồn dữ liệu chính** | Hệ thống nào có quyền quyết định giá trị chính xác? | Xác định mốc đo độ mới và xử lý xung đột |
| **Hình thức trao đổi** | Đồng bộ request–response, webhook, polling hay hàng đợi? | Quyết định latency, khả năng chịu tải và cách theo dõi kết quả |
| **Phạm vi đo** | Chỉ server API hay toàn bộ đường đi qua mạng và hệ thống phụ trợ? | Tránh hai bên cùng đo nhưng ra số khác nhau |
| **Mức độ quan trọng** | Chậm, thiếu dữ liệu hoặc ngừng dịch vụ gây hậu quả gì? | Giúp ưu tiên ngân sách và chọn mức cam kết phù hợp |

## 3. Thu thập yêu cầu về độ trễ

**Latency** là khoảng thời gian một thao tác mất để phản hồi hoặc hoàn tất. Khi nói “API đáp ứng dưới 300 ms”, cần chỉ rõ **điểm bắt đầu**, **điểm kết thúc** và **đơn vị đo**.

### 3.1. Phân biệt các loại độ trễ

| Loại | Mốc bắt đầu → kết thúc | Dùng khi nào? |
| --- | --- | --- |
| **Client-perceived latency** | Client bắt đầu gửi request → nhận response hoàn chỉnh | Trải nghiệm thực tế của consumer; bao gồm mạng |
| **Gateway/server latency** | Gateway/server nhận request → gửi xong response | SLO của nền tảng API khi có thể đo nhất quán tại gateway |
| **Upstream latency** | Dịch vụ API gọi phụ trợ → nhận kết quả phụ trợ | Phát hiện nguyên nhân chậm trong chuỗi phụ thuộc |
| **Queue waiting time** | Tác vụ được nhận vào hàng đợi → bắt đầu xử lý | Luồng bất đồng bộ |
| **Job completion time** | Tác vụ được chấp nhận → có trạng thái cuối | Yêu cầu xử lý nghiệp vụ nền, không phải thời gian phản hồi HTTP ban đầu |

Với request đồng bộ, có thể hình dung:

~~~text
Tổng thời gian client chờ
≈ truyền request + xử lý tại gateway/API + gọi phụ trợ
  + truyền response + thời gian chờ ở các hàng đợi liên quan
~~~

Đây là phép phân rã để phân tích, không phải công thức cộng đơn giản trong mọi kiến trúc: các thao tác song song có thể chồng lấp thời gian.

### 3.2. Hỏi về phân vị, không chỉ trung bình

Độ trễ phân bố không đều: phần lớn request có thể nhanh nhưng một phần nhỏ rất chậm. Vì vậy cần hỏi:

- **p50 (median)**: khoảng 50% request có độ trễ không vượt quá giá trị này.
- **p95**: khoảng 95% request có độ trễ không vượt quá giá trị này.
- **p99**: khoảng 99% request có độ trễ không vượt quá giá trị này.

Ví dụ “**p95 ≤ 300 ms**” nghĩa là trong tập mẫu được định nghĩa, ít nhất khoảng 95% số lần đo có độ trễ tối đa 300 ms; khoảng 5% còn lại có thể chậm hơn. Một yêu cầu chỉ ghi “thời gian trung bình < 300 ms” có thể che giấu đuôi trễ dài gây ảnh hưởng đến người dùng.

**Câu hỏi phỏng vấn cần hỏi:**

1. Người dùng hoặc hệ thống gọi có thể chờ bao lâu trước khi thao tác trở nên vô ích?
2. Ngưỡng áp dụng cho **p95, p99 hay mọi request**? Đơn vị là mili giây hay giây?
3. Đo ở phía client, gateway hay dịch vụ? Tính cả độ trễ mạng liên vùng không?
4. Kết quả đo được tính dưới mức tải nào, kích cỡ payload nào, với bộ lọc lỗi nào?
5. Có cần ngưỡng riêng cho đọc dữ liệu, ghi dữ liệu, truy vấn phức tạp và xử lý nền không?
6. Timeout của client, gateway và upstream hiện đặt bao nhiêu? Chúng có phù hợp với ngưỡng mong muốn không?

**Ví dụ chuyển yêu cầu mơ hồ thành tiêu chí rõ:**

> Mong muốn: “Tra cứu tồn kho phải nhanh.”

> Yêu cầu đề xuất: “Đối với **GET /v1/inventory/{sku}**, ở tải 120 request/giây và payload phản hồi tối đa 5 KiB, **p95 latency tại API Gateway ≤ 300 ms** và **p99 ≤ 700 ms** trong bài thử ổn định 30 phút, với môi trường, dữ liệu và vị trí client được ghi rõ.”

Đây là **giá trị minh họa** cần xác nhận bằng số liệu thực tế, không phải ngưỡng mặc định áp dụng cho mọi API. Trong hệ thống thực, phải thống nhất cách lấy mẫu, yêu cầu hợp lệ, số request tối thiểu và cách tính phân vị.

### 3.3. Phân bổ ngân sách thời gian

Một cuộc trao đổi hữu ích là yêu cầu các bên liệt kê thành phần của luồng: mạng, gateway, xác thực, dịch vụ nghiệp vụ, cơ sở dữ liệu, dịch vụ phụ trợ và serialization. Khi mục tiêu end-to-end là 800 ms nhưng một dịch vụ phụ trợ thường mất 1,2 giây, yêu cầu hiện tại không khả thi nếu không đổi kiến trúc hoặc luồng nghiệp vụ.

**Không dùng timeout để thay cho SLO**: timeout 3 giây chỉ là thời điểm client ngừng chờ, không chứng minh API đáp ứng mục tiêu p95 300 ms. Nếu tác vụ thực sự cần vài phút, có thể chuyển sang mô hình **202 Accepted + trạng thái tác vụ**, với **SLO thời gian hoàn tất công việc** riêng.

## 4. Thu thập yêu cầu về lưu lượng

**Traffic** mô tả nhu cầu gọi và khối lượng dữ liệu; **throughput** mô tả mức xử lý đạt được trong một khoảng thời gian. Không nên hỏi duy nhất “bao nhiêu người dùng”, vì một người dùng có thể tạo một hoặc nhiều request, còn job đồng bộ có thể phát hàng nghìn request mà không gắn với người dùng trực tiếp.

### 4.1. Những con số cần thu thập

| Đại lượng | Đơn vị ví dụ | Câu hỏi cần làm rõ |
| --- | --- | --- |
| **Request rate** | RPS, request/phút | Trung bình và cực đại cho từng endpoint là bao nhiêu? |
| **Tốc độ sự kiện** | Event/giây, message/phút | WMS, đối tác hoặc webhook phát sinh bao nhiêu thay đổi? |
| **Peak và burst** | 400 RPS trong 5 phút; 1.000 RPS trong 10 giây | Đỉnh kéo dài bao lâu? Xảy ra lúc flash sale hay đồng bộ theo lịch? |
| **Concurrency** | Số request đang xử lý đồng thời | Có bao nhiêu kết nối/tác vụ xử lý cùng lúc? |
| **Payload** | KiB/request, MiB/tệp | Kích thước trung bình, p95 và tối đa; có file, danh sách lớn không? |
| **Read/write mix** | 90% GET, 10% POST/PATCH | Đọc và ghi chiếm tỷ lệ nào? Có tài nguyên nào đặc biệt nóng không? |
| **Số consumer** | 30 đối tác, 5 hệ thống nội bộ | Mỗi consumer có quota hoặc lịch chạy riêng không? |
| **Tăng trưởng** | Tăng 2 lần theo mùa; 25% mỗi năm | Dự báo tới kỳ thiết kế tiếp theo cần bao nhiêu năng lực? |

**Ví dụ:** Một đợt đồng bộ phát sinh **60.000 sự kiện trong 10 phút** tương ứng **100 sự kiện/giây tính trung bình trên 10 phút**. Tuy nhiên, nếu WMS gửi dồn trong 30 giây, đỉnh tức thời sẽ cao hơn nhiều. Thiết kế chỉ dựa vào giá trị trung bình dễ dẫn đến quá tải, tăng độ trễ và sinh lỗi khi cao điểm.

### 4.2. Đỉnh tải, đồng thời và hiệu ứng khuếch đại

Các câu hỏi cần xác minh:

- Request có đến đều theo thời gian hay tập trung vào đầu giờ, cuối ngày, ngày khuyến mãi?
- Một hành động người dùng tạo bao nhiêu HTTP request, lần gọi phụ trợ và thông báo cho đối tác?
- Có cơ chế **polling** hay **retry** nào khiến lưu lượng tăng khi hệ thống chậm không?
- Nhiều đối tác có cùng lịch đồng bộ lúc 00:00 không?
- Giới hạn phân trang, batch size và kích thước payload tối đa là bao nhiêu?
- Quota cần quản lý theo **API key, tenant, đối tác hay endpoint**?

Nếu 100 consumer cùng hỏi tiến độ job mỗi giây, riêng việc polling đã phát sinh khoảng 100 RPS, kể cả không có request tạo job mới. Nếu request lỗi và mỗi client thử lại vài lần cùng lúc, tải lên server còn có thể tăng khi hệ thống đang yếu.

### 4.3. Biến lưu lượng thành chính sách API

Các quyết định thường theo sau việc thu thập số liệu:

- **Pagination và filtering** để tránh trả tập dữ liệu quá lớn trong một request.
- **Batch API** nếu chi phí mỗi request lớn và nghiệp vụ cho phép xử lý nhóm.
- **Caching** cho dữ liệu đọc nhiều và ít thay đổi, nhưng phải phù hợp yêu cầu độ mới.
- **Queue/buffer** để hấp thụ đỉnh sự kiện khi downstream không xử lý ngay được.
- **Rate limiting/quotas** phân biệt người dùng công bằng; response **429 Too Many Requests**, có thể kèm **Retry-After**.
- **Load shedding và backpressure** khi vượt công suất; làm rõ cách phản hồi và tác động tới client.

**Đừng cam kết chịu 1.000 RPS nếu chưa nêu điều kiện**: loại endpoint, tỉ lệ đọc/ghi, payload, thời gian giữ đỉnh, số consumer và chất lượng phản hồi trong khi chịu tải.

## 5. Thu thập yêu cầu về tính sẵn sàng

**Availability** cho biết trong thời gian quan sát, dịch vụ **có thể đáp ứng chức năng đã cam kết** đến mức nào. “Server còn chạy” hoặc “cổng TCP còn mở” chưa chắc đồng nghĩa với việc client có thể thực hiện yêu cầu nghiệp vụ.

### 5.1. Làm rõ đo cái gì, từ đâu, trong bao lâu

Một cách định nghĩa **SLI về tính sẵn sàng** là tỷ lệ request hợp lệ nhận được **kết quả đúng theo hợp đồng** trong ngưỡng thời gian đã quy định:

~~~text
Availability SLI (%)
 = 100 × số request đủ điều kiện được phục vụ đúng
       / tổng số request đủ điều kiện
~~~

“**Request đủ điều kiện**” và “**phục vụ đúng**” phải định nghĩa cụ thể. Ví dụ, **404** khi truy vấn tài nguyên thực sự không tồn tại có thể là một response **đúng hợp đồng**, trong khi **500** do lỗi backend là không đạt. Những **401** do token hết hạn có thể được tách khỏi mẫu tính vì đó là request không đáp ứng điều kiện xác thực. Nếu chọn chỉ đo request **2xx** mà bỏ qua ngữ nghĩa endpoint, chỉ số có thể sai lệch.

Những điều cần hỏi:

1. Đo availability của **toàn dịch vụ**, **từng endpoint** hay **luồng nghiệp vụ quan trọng**?
2. Đo bằng tổng request thực tế, **synthetic probes**, hay kết hợp? Vị trí của điểm đo là ở đâu?
3. Thời gian đánh giá là **7 ngày, 30 ngày, tháng lịch** hay khung thời gian kinh doanh?
4. Bảo trì có kế hoạch có được tính vào thời gian không sẵn sàng không? Điều khoản nào quy định?
5. Khi bên phụ trợ ngừng hoạt động, API có cách phục vụ ở chế độ suy giảm (degraded) không?
6. Những thành phần phụ thuộc như mạng liên vùng, DNS, gateway, xác thực và WMS thuộc phạm vi cam kết của bên nào?

### 5.2. SLI, SLO và SLA là ba khái niệm khác nhau

| Khái niệm | Vai trò | Ví dụ |
| --- | --- | --- |
| **SLI (Service Level Indicator)** | Chỉ số quan sát, đo thực tế | 99,93% request đủ điều kiện được phục vụ đúng trong 30 ngày |
| **SLO (Service Level Objective)** | Mục tiêu nội bộ hoặc mục tiêu thống nhất | SLI availability phải đạt ≥ 99,9% trên cửa sổ 30 ngày |
| **SLA (Service Level Agreement)** | Thỏa thuận cam kết với hệ quả nếu vi phạm, khi có áp dụng | Điều khoản dịch vụ xác định phạm vi, cách đo, mức hỗ trợ/đền bù |

Không phải API nội bộ nào cũng cần SLA pháp lý, nhưng các bên vẫn nên có **SLO đo được** và quy trình xử lý sự cố rõ ràng.

Để hình dung quy mô: với cửa sổ liên tục **30 ngày**, mục tiêu **99,9% theo thời gian** tương ứng tối đa khoảng **43,2 phút** không sẵn sàng, nếu tính theo thời gian và không có ngoại lệ. **99,95%** tương ứng khoảng **21,6 phút**. Nếu SLI được tính **theo số request**, không thể tự động đổi chính xác thành số phút downtime vì lưu lượng theo thời gian không đồng đều.

### 5.3. Xác định hành vi khi lỗi

“99,9% available” chưa trả lời hệ thống làm gì trong phần thời gian còn lại. Cần bàn thêm:

- **Timeout và retry:** client có được thử lại không? Có backoff, jitter, giới hạn số lần?
- **Circuit breaker:** có tránh gọi liên tục vào dịch vụ phụ trợ đang lỗi không?
- **Fallback:** có thể dùng cache cũ cho thông tin tham khảo nào? Có thao tác nào bắt buộc từ chối?
- **Khôi phục:** ai trực hệ thống, phát hiện sự cố trong bao lâu, thông báo cho consumer bằng kênh nào?
- **Điểm lỗi chung:** gateway, cơ sở dữ liệu, khóa xác thực hay mạng có tạo single point of failure không?
- **Khả năng phục hồi dữ liệu:** cần thu thập riêng **RTO** (mục tiêu thời gian phục hồi) và **RPO** (mức mất mát dữ liệu tối đa chấp nhận) nếu nghiệp vụ cần; hai chỉ số này **khác availability**.

Ví dụ, đọc mô tả sản phẩm có thể cho phép hiển thị bản cache cũ khi backend gặp sự cố, kèm dấu hiệu dữ liệu đã cũ. Ngược lại, một API **giữ hàng** không nên trả thành công dựa trên dữ liệu tồn kho cũ nếu không có cơ chế đảm bảo tính đúng đắn.

## 6. Thu thập yêu cầu về độ mới dữ liệu

**Data freshness** diễn tả mức chậm trễ giữa thời điểm dữ liệu thay đổi tại **nguồn có thẩm quyền** và thời điểm dữ liệu mới có thể được bên sử dụng đọc hoặc nhận theo hợp đồng.

### 6.1. Chọn mốc đo rõ ràng

Với cập nhật tồn kho:

~~~text
t0: WMS xác nhận lưu thay đổi số lượng (source commit)
t1: sự kiện được phát ra hoặc thay đổi được CDC ghi nhận
t2: dịch vụ tích hợp nhận và xử lý thay đổi
t3: API đọc bắt đầu trả giá trị mới
t4: consumer gọi lại API và nhận được giá trị mới
~~~

Có ít nhất ba thước đo khác nhau:

- **Propagation delay:** từ **t0 đến t3**; độ trễ lan truyền đến hệ thống đọc.
- **Observed data age:** ở thời điểm đọc, phiên bản dữ liệu được trả đã cách thời điểm nguồn xác nhận phiên bản đó bao lâu; có thể theo dõi thời gian cập nhật và watermark.
- **Consumer observation delay:** từ **t0 đến t4**; còn phụ thuộc client gọi lại lúc nào, chính sách cache và polling.

Nếu hợp đồng ghi “tồn kho mới trong 20 giây”, cần hỏi **20 giây kể từ mốc nào đến mốc nào**. Hai bên chỉ có thể nghiệm thu nếu cùng dùng một định nghĩa.

**Ví dụ định nghĩa có thể kiểm thử:**

> “Đối với cập nhật tồn kho được WMS **commit thành công**, trong điều kiện hệ thống và đường đồng bộ hoạt động bình thường, **p99 propagation delay từ commit của WMS đến khả năng đọc giá trị mới qua GET /v1/inventory/{sku} ≤ 20 giây**; đo trên các sự kiện hợp lệ trong cửa sổ 24 giờ.”

Mục tiêu trên là **ví dụ để đàm phán**. Cần xác định phương án đồng bộ, đồng hồ giữa các hệ thống và cách đo khi dữ liệu cùng SKU thay đổi liên tiếp. Timestamps từ máy khác nhau có thể lệch nhau; nên dùng đồng bộ thời gian hoặc quan sát có correlation ID và nguồn thời gian thống nhất để tránh đo sai.

### 6.2. Phân biệt freshness, consistency và correctness

| Khái niệm | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Freshness** | Giá trị phản ánh thay đổi gần đây đến mức nào? | GET tồn kho trả phiên bản được cập nhật cách đây 8 giây |
| **Consistency** | Các bản sao và thao tác có nhìn thấy các phiên bản theo quy tắc nào? | Sau ghi, một lần đọc có bảo đảm nhìn thấy thay đổi vừa ghi không? |
| **Correctness** | Giá trị hoặc quyết định có đúng quy tắc nghiệp vụ không? | Không giữ hàng vượt số lượng thực sự còn sẵn |
| **Completeness** | Đã nhận đủ bản ghi/sự kiện cần thiết chưa? | Đồng bộ đủ toàn bộ 20.000 SKU của lô nhập |

Một dữ liệu có vẻ “mới” không nhất thiết **đúng** nếu source đã ghi sai; một bản ghi **đúng tại thời điểm cũ** vẫn có thể không đáp ứng yêu cầu nghiệp vụ hiện tại. Đừng dùng một chỉ tiêu “real-time” để gộp cả bốn vấn đề.

### 6.3. Những câu hỏi về độ mới

1. Hệ thống nào là **source of truth** cho từng trường dữ liệu?
2. “Cần mới” ở mức **mili giây, giây, phút hay ngày**? Tỷ lệ bảo đảm là p95, p99 hay toàn bộ sự kiện?
3. Tại consumer, dữ liệu được **đọc qua API**, nhận bằng **webhook/event**, hay lấy theo **batch**?
4. Nếu dữ liệu cũ hơn ngưỡng, client phải **từ chối**, **hiển thị cảnh báo**, **chờ làm mới** hay vẫn dùng được?
5. Khi sự kiện đến **trễ, lặp hoặc không đúng thứ tự**, bên nhận quyết định phiên bản nào mới nhất bằng cách nào?
6. Có cần đồng bộ sửa sai (reconciliation), replay sự kiện, watermark, hoặc đối soát định kỳ không?
7. Dữ liệu có **TTL/cache** ở gateway, CDN, client và service không? Mỗi lớp giữ dữ liệu bao lâu?

**TTL là một yếu tố ảnh hưởng freshness nhưng không phải bảo đảm đầy đủ.** Ví dụ TTL 60 giây ở gateway chưa tính thời gian WMS phát sự kiện, hàng đợi, các cache phía client hoặc việc mất sự kiện. Muốn cam kết độ mới end-to-end, phải xác định toàn bộ đường đi.

### 6.4. Phân nhóm theo mức chấp nhận dữ liệu cũ

| Dữ liệu | Hậu quả nếu cũ | Khả năng chọn mô hình |
| --- | --- | --- |
| Mô tả sản phẩm | Hiển thị thông tin chưa cập nhật, thường tác động thấp | Cache có TTL và làm mới định kỳ |
| Giá khuyến mãi | Báo giá sai hoặc tranh chấp với khách hàng | Làm mới nhanh; xác nhận giá tại bước đặt hàng |
| Tồn kho hiển thị | Khách có thể thấy còn hàng trong khi đã hết | Đồng bộ gần thời gian thực; ghi rõ độ mới và xác nhận khi đặt |
| Giữ hàng/thanh toán | Bán vượt tồn, ghi nhận giao dịch sai | Xử lý giao dịch trên dữ liệu có thẩm quyền; kiểm soát đồng thời và idempotency |
| Báo cáo tài chính định kỳ | Thông tin trễ vài phút có thể vẫn chấp nhận, tùy kỳ chốt | Batch, watermark và công bố thời điểm dữ liệu gần nhất |

Những lựa chọn trên là **ví dụ để hỏi về mức độ quan trọng**, không phải chuẩn cố định. Mỗi nghiệp vụ cần chủ sở hữu xác nhận ngưỡng và rủi ro được chấp nhận.

## 7. Thu thập bằng phỏng vấn, số liệu và kịch bản cao điểm

Một workshop thu thập yêu cầu có thể làm theo trình tự:

1. **Chọn một luồng tích hợp ưu tiên.** Bắt đầu từ hành động nghiệp vụ và consumer; vẽ request/event đi qua các thành phần.
2. **Xác định kết quả và tác động.** Nếu kết quả đến muộn, hệ thống dừng bao lâu, hay dữ liệu cũ 5 phút thì điều gì xảy ra?
3. **Lấy baseline hiện có.** Thu logs, traces, số request theo phút, percentiles, lỗi, batch lịch sử, thời gian đồng bộ nếu đã có hệ thống.
4. **Hỏi tình huống tăng tải và sự cố.** Chạy chiến dịch lớn, đóng sổ cuối tháng, mạng đối tác ngắt, WMS bảo trì, nhiều consumer retry cùng lúc.
5. **Đề xuất ngưỡng và phạm vi đo.** Ghi đơn vị, phân vị, tải, cửa sổ, nguồn đo, ngoại lệ, điều kiện vận hành.
6. **Kiểm tra tính khả thi và ưu tiên.** Đối chiếu kiến trúc, chi phí, năng lực hiện có; nếu mâu thuẫn cần chọn trade-off cùng chủ sở hữu nghiệp vụ.
7. **Xác nhận bằng văn bản.** Mỗi yêu cầu có người chịu trách nhiệm, cách nghiệm thu, thời điểm xem xét lại và liên kết đến operation trong hợp đồng API.

### Bộ câu hỏi phỏng vấn gợi ý

| Người trả lời | Câu hỏi trọng tâm | Bằng chứng nên xin |
| --- | --- | --- |
| **Product/business owner** | Chậm bao lâu hoặc dữ liệu cũ đến mức nào khiến nghiệp vụ sai? | Mức độ ưu tiên, thiệt hại, cam kết với khách hàng |
| **Consumer/đối tác tích hợp** | Timeout, tần suất gọi, lịch batch, retry, cache phía bạn ra sao? | Client metrics, lịch job, giới hạn mạng |
| **API/backend engineer** | Đường xử lý, tác vụ nền, bottleneck, dependency nào? | Traces, p95/p99, dependency map |
| **SRE/operations** | Mục tiêu uptime, lịch bảo trì, phát hiện/khôi phục sự cố? | SLI/SLO hiện tại, logs sự cố, dashboard |
| **Data owner** | Nguồn dữ liệu, phiên bản, lịch thay đổi và mức trễ chấp nhận? | CDC/event timestamps, watermark, reconciliation |
| **Security/architecture** | Đối tác có giới hạn truy cập hoặc vùng dữ liệu bắt buộc không? | Chính sách xác thực, phân quyền, luồng dữ liệu |

Khi câu trả lời mâu thuẫn, phải ghi nhận **điểm chưa thống nhất** thay vì tự chọn con số. Chẳng hạn, bên bán hàng muốn tồn kho cập nhật dưới 1 giây, nhưng WMS chỉ xuất dữ liệu mỗi 10 phút: cần thảo luận thay đổi cơ chế nguồn, điều chỉnh mục tiêu hoặc thay đổi quy trình đặt hàng.

## 8. Chuyển lời nói thành yêu cầu có thể nghiệm thu

Một yêu cầu tốt phải có **đối tượng + điều kiện + ngưỡng + cách đo + phạm vi + chủ sở hữu**.

| Câu nói ban đầu | Yêu cầu viết lại (ví dụ) | Phần cần xác minh |
| --- | --- | --- |
| “API tra cứu nhanh” | GET tồn kho có **p95 ≤ 300 ms** ở **120 RPS** trong bài thử **30 phút**, đo tại gateway | Vùng đo, payload, dữ liệu thử, SLI theo thời gian thực |
| “Chịu được flash sale” | API đọc chịu tải đỉnh **400 RPS trong 5 phút** với **tỷ lệ phản hồi đúng ≥ 99,5%** và p95 dưới ngưỡng đã chốt | Cơ cấu endpoint, burst ngắn hơn, số lần retry |
| “Luôn chạy” | SLO cho GET tồn kho **≥ 99,9% request hợp lệ thành công** mỗi cửa sổ **30 ngày**, theo định nghĩa SLI thống nhất | Điểm đo, điều kiện loại trừ, phụ thuộc bên thứ ba |
| “Tồn kho gần realtime” | **99% cập nhật hợp lệ** từ WMS có thể đọc qua API trong **≤ 20 giây sau source commit** | Đồng bộ đồng hồ, cache, mất/lặp sự kiện |

Các số liệu trên chỉ là **ngưỡng giả định** để minh họa cách ghi yêu cầu. Không sử dụng làm SLA mặc định khi chưa xác nhận với stakeholder và dữ liệu đo thực tế.

### Mẫu phiếu yêu cầu phi chức năng cho một luồng

~~~yaml
requirementId: NFR-INV-READ-01
businessFlow: "Website hiển thị tồn kho của một SKU"
consumer: "Website bán hàng"
producer: "Inventory API"
operation: "GET /v1/inventory/{sku}"
owner: "Nhóm nền tảng tích hợp"

latency:
  indicator: "p95 gateway request latency"
  target: "<= 300 ms"
  condition: "120 RPS; payload <= 5 KiB; phép đo 30 phút"

traffic:
  average: "80 RPS"
  expectedPeak: "400 RPS trong 5 phút"
  source: "Log truy cập + dự báo flash sale"

availability:
  indicator: "Tỷ lệ request hợp lệ nhận kết quả đúng hợp đồng"
  target: ">= 99.9% trong cửa sổ 30 ngày"
  exclusions: "Cần thống nhất cách tính request lỗi do client"

freshness:
  indicator: "p99 thời gian từ WMS commit đến API đọc thấy phiên bản mới"
  target: "<= 20 giây"
  sourceOfTruth: "WMS"

verification:
  method: "Load test, synthetic checks, correlation ID và đo event lag"
  environment: "Cần thống nhất cấu hình, vùng triển khai và dữ liệu thử"

status: "Đề xuất, chờ xác nhận"
~~~

Mẫu trên là **tài liệu thu thập yêu cầu minh họa**, không phải OpenAPI và không phải cấu hình tự động. Trong một dự án thật, các mốc đo chưa chốt được phải được đánh dấu **TBD** và giao người xác nhận; không giả định chúng đã được chấp nhận.

### Liên hệ với hợp đồng API

Khi đã chốt, cần chuyển yêu cầu vào các phần phù hợp:

- **OpenAPI/đặc tả operation:** phương thức, endpoint, schema, mã thành công/lỗi, giới hạn payload, phân trang, header và hành vi timeout/retry được mô tả.
- **Tài liệu vận hành/SLO:** chỉ số latency/availability, cửa sổ đo, quy tắc loại trừ và mức đáp ứng sự cố.
- **Hợp đồng tích hợp dữ liệu:** định nghĩa source of truth, phiên bản, freshness, thứ tự sự kiện, cách đồng bộ lại và cách client phát hiện dữ liệu cũ.
- **Kế hoạch kiểm thử:** tải đỉnh, phân bố payload, đo percentiles, kiểm thử ngắt kết nối và xác nhận dữ liệu cuối cùng.

OpenAPI mô tả được nhiều phần của giao diện HTTP, nhưng những chỉ tiêu vận hành thường cần **tài liệu hoặc quy ước bổ sung** để đo và kiểm soát.

## 9. Các yêu cầu có quan hệ với nhau: quyết định trade-off

Bốn nhóm yêu cầu ảnh hưởng lẫn nhau; đặt một mục tiêu cực cao có thể làm thay đổi kiến trúc, chi phí và rủi ro của nhóm còn lại.

### 9.1. Lưu lượng tăng có thể kéo theo độ trễ và lỗi

Khi traffic vượt năng lực xử lý, request xếp hàng, kéo dài latency, timeout và xuất hiện lỗi. Retry thiếu kiểm soát tạo thêm tải. Vì vậy **ngưỡng latency phải gắn với tải và payload**, còn mục tiêu availability phải được đánh giá khi có các đỉnh đã thống nhất.

### 9.2. Cache làm API nhanh hơn nhưng có thể làm dữ liệu cũ đi

Một cache TTL dài giúp giảm số lần gọi backend, cải thiện latency và khả năng phục vụ khi nguồn chậm. Tuy nhiên, cache đó có thể vi phạm mục tiêu freshness. Có thể cân nhắc:

- TTL ngắn cho dữ liệu nhạy với thời gian.
- Chủ động vô hiệu hóa cache khi nhận thay đổi từ nguồn.
- Trả **thời điểm dữ liệu được cập nhật** hoặc **version** để client biết mức độ mới.
- Chấp nhận dữ liệu cũ có thông báo với luồng xem thông tin; xác minh bằng nguồn có thẩm quyền khi giao dịch quan trọng.

### 9.3. Tính sẵn sàng và tính đúng đắn không luôn chọn được cùng lúc

Nếu nguồn tồn kho ngừng hoạt động, một API đọc có thể tiếp tục trả dữ liệu cache kèm nhãn dữ liệu cũ, nếu hợp đồng cho phép. Nhưng thao tác **giữ hàng** có thể cần từ chối tạm thời để tránh xác nhận sai. Mục tiêu availability không nên khiến API **trả thành công giả** khi không thể đảm bảo tính đúng đắn.

### 9.4. Xử lý bất đồng bộ thay đổi loại thời gian cần cam kết

Một request lớn có thể được nhận nhanh bằng **202 Accepted**; điều đó **không** chứng minh công việc đã hoàn tất. Cần đặt:

1. **SLO thời gian chấp nhận request** (latency của POST).
2. **SLO thời gian hoàn tất tác vụ** (từ accepted đến succeeded/failed).
3. **SLO độ mới kết quả** nếu tác vụ tạo dữ liệu cho consumer.
4. Chính sách theo dõi trạng thái, retry an toàn và chống tạo job trùng.

## 10. Thiết kế kiểm chứng và quan sát ngay từ đầu

Nếu không có kế hoạch đo, các yêu cầu chỉ là lời hứa khó chứng minh.

| Yêu cầu | Cách đo gợi ý | Điều cần tránh |
| --- | --- | --- |
| **Latency** | HTTP gateway metrics, distributed tracing, load test có phân vị | Chỉ đo thời gian xử lý hàm hoặc lấy trung bình |
| **Traffic** | RPS theo endpoint/consumer, payload, burst, số connection, độ sâu queue | Dựa vào tổng số user hoặc tính trung bình theo ngày |
| **Availability** | Synthetic probes từ vùng tiêu biểu, metrics request hợp lệ, kiểm tra dependency | Chỉ ping server hoặc tính mọi 4xx là lỗi server |
| **Freshness** | Correlation ID, source commit time, thời điểm dữ liệu có thể đọc, event lag/watermark | Đồng nhất latency API với freshness hoặc tin tuyệt đối vào đồng hồ lệch nhau |

### Các bước nghiệm thu một luồng tích hợp

1. **Lập tập dữ liệu và tải đại diện.** Bao gồm SKU phổ biến, payload dài, thời điểm cao điểm và thao tác đọc/ghi thực tế.
2. **Đo latency trong điều kiện định nghĩa trước.** Thu p50/p95/p99, timeout, lỗi và throughput; so sánh cùng một phạm vi quan sát.
3. **Kiểm tra burst và retry.** Tạo đỉnh ngắn, mô phỏng consumer gửi lại khi lỗi, xác nhận rate limiting/backpressure.
4. **Mô phỏng lỗi phụ thuộc.** Ngắt hoặc làm chậm WMS, hàng đợi, gateway; quan sát hành vi degrade, thông báo và phục hồi.
5. **Bơm thay đổi dữ liệu có gắn định danh.** Xác định source commit và lúc bản mới đọc được; đo phân vị freshness, thứ tự và khả năng bỏ sót.
6. **Đối chiếu tiêu chí đã được ký xác nhận.** Ghi PASS/FAIL kèm số liệu, cấu hình, phiên bản, ngày đo và chủ sở hữu hành động khắc phục.

**Không nên lấy kết quả load test trong môi trường quá khác production làm bằng chứng duy nhất** cho cam kết production. Phải ghi rõ cấu hình, dữ liệu, vùng mạng và chênh lệch giữa môi trường thử nghiệm và thực tế.

## 11. Bài tập tình huống: tích hợp bán hàng và kho

Nhóm dự án nhận được các câu phát biểu sau:

> “Dữ liệu kho phải gần thời gian thực. API chạy nhanh khi flash sale. Không được down. Khi đối tác gửi một triệu bản ghi, phải phản hồi ngay.”

### Yêu cầu học viên thực hiện

1. Liệt kê ít nhất **hai câu hỏi cần làm rõ cho mỗi nhóm**: latency, traffic, availability, freshness.
2. Chia luồng **GET tồn kho**, **POST giữ hàng**, **POST nhập dữ liệu hàng loạt** thành các operation riêng. Chỉ ra luồng nào có thể dùng cache cũ và luồng nào không.
3. Viết một yêu cầu đo được cho GET tồn kho, gồm phân vị latency, tải, cửa sổ đo, định nghĩa freshness và source of truth.
4. Chỉ ra vì sao **API trả 202 trong 100 ms** không đồng nghĩa với việc đã nhập xong một triệu bản ghi.
5. Đề xuất cách đo độ trễ lan truyền cập nhật kho nếu WMS và hệ thống tích hợp có thể lệch đồng hồ.

### Gợi ý hướng giải

- Về **latency**, cần làm rõ điểm đo, percentile, payload, timeout và thời gian hoàn thành tác vụ nền.
- Về **traffic**, cần biết lịch gửi batch, RPS trung bình, burst tối đa, kích thước bản ghi và tác động của retry.
- Về **availability**, cần xác định operation quan trọng, SLI request hợp lệ, cửa sổ SLO, ngoại lệ và hành vi khi phụ thuộc lỗi.
- Về **freshness**, cần xác định source commit, thời điểm consumer đọc thấy dữ liệu, ngưỡng chậm, cách xử lý phiên bản và cache.
- **GET tồn kho** có thể dùng cache theo mức độ cho phép; **POST giữ hàng** cần xác minh và kiểm soát số lượng thực tế; **POST nhập dữ liệu lớn** phù hợp cơ chế bất đồng bộ khi không thể xử lý xong trong thời gian request.
- Nếu đồng hồ không đồng bộ, có thể dùng ID/version của thay đổi, timestamps nguồn kèm độ lệch đã hiệu chỉnh, hoặc phép đo có kiểm soát với đồng hồ chuẩn và trace liên hệ các mốc; không lấy hiệu hai timestamp bất kỳ rồi coi là latency chính xác.

## 12. Checklist chốt yêu cầu trước khi thiết kế API

- [ ] Đã chỉ rõ **consumer**, **producer**, **luồng nghiệp vụ**, **operation** và **source of truth**.
- [ ] Latency có mốc đo, phân vị, điều kiện tải, kích cỡ dữ liệu và cửa sổ quan sát.
- [ ] Traffic có trung bình, đỉnh, thời lượng burst, cơ cấu request, batch size và tăng trưởng dự kiến.
- [ ] Availability có SLI, SLO, phạm vi, điểm đo, cách tính request đủ điều kiện và kỳ đánh giá.
- [ ] Freshness có mốc nguồn, mốc consumer, ngưỡng trễ, cách xử lý cache, lặp/mất/trễ sự kiện.
- [ ] Đã mô tả behavior khi chậm, timeout, vượt quota, mất phụ thuộc và dữ liệu quá cũ.
- [ ] Các yêu cầu mâu thuẫn hoặc chưa đủ số liệu đã được ghi rõ để người có thẩm quyền quyết định.
- [ ] Có chủ sở hữu, nguồn bằng chứng, cách nghiệm thu và kế hoạch theo dõi sau triển khai.

---

**Ghi nhớ:** Khi thu thập yêu cầu tích hợp, đừng dừng ở những từ “nhanh”, “nhiều”, “ổn định” hay “real-time”. Hãy gắn từng mục tiêu **độ trễ, lưu lượng, tính sẵn sàng và độ mới dữ liệu** với một luồng nghiệp vụ, một cách đo cụ thể và một hệ quả khi vi phạm. Đó là nền tảng để thiết kế hợp đồng API phù hợp nhu cầu, cân bằng bảo mật, độ tin cậy, hiệu năng và tính đúng đắn của dữ liệu.
