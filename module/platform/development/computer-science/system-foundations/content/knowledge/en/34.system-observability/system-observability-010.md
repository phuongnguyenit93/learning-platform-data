# Chi phí quan sát, lấy mẫu, số tổ hợp nhãn (cardinality) và dữ liệu nhạy cảm

Quan sát hệ thống (observability) giúp nhóm vận hành suy luận trạng thái bên trong của một hệ thống từ những dữ liệu mà hệ thống phát ra. Metrics cho biết xu hướng và mức độ, logs ghi lại sự kiện, còn traces thể hiện đường đi của một yêu cầu qua nhiều thành phần. Những dữ liệu này có giá trị khi chẩn đoán sự cố, phân tích hiệu năng và kiểm chứng độ tin cậy.

Tuy nhiên, thu thập mọi thứ với độ chi tiết cao sẽ tốn CPU, bộ nhớ, băng thông, dung lượng lưu trữ và chi phí truy vấn. Nhãn có quá nhiều giá trị khác nhau có thể làm số chuỗi thời gian tăng đột biến. Logs và traces cũng có thể vô tình chứa mật khẩu, token, thông tin cá nhân hoặc dữ liệu nghiệp vụ nhạy cảm. Vì vậy, thiết kế observability phải cân bằng giữa khả năng chẩn đoán, chi phí vận hành và bảo vệ dữ liệu.

Bài học này tập trung vào ba quyết định thiết kế: kiểm soát chi phí telemetry, chọn dữ liệu cần lấy mẫu và giữ cardinality ở mức có thể quản lý; đồng thời xây dựng quy trình giảm thiểu dữ liệu nhạy cảm từ lúc phát sinh đến khi lưu trữ.

## 1. Telemetry có giá trị nhưng không miễn phí

Telemetry là dữ liệu được tạo ra để mô tả hoạt động của phần mềm và hạ tầng. Một pipeline phổ biến gồm:

```mermaid
flowchart LR
  A["Ứng dụng và hạ tầng"] --> B["SDK / Agent"]
  B --> C["Collector"]
  C --> D["Lọc, lấy mẫu, biến đổi"]
  D --> E["Backend metrics"]
  D --> F["Backend logs"]
  D --> G["Backend traces"]
  E --> H["Dashboard / Alert"]
  F --> H
  G --> H
```

Mỗi giai đoạn đều có chi phí:

- **Sinh dữ liệu:** ứng dụng phải tạo sự kiện, đọc đồng hồ, định dạng thuộc tính và ghi vào buffer.
- **Truyền dữ liệu:** SDK, agent và collector tiêu thụ CPU, RAM và băng thông để gom, nén, gửi lại khi lỗi.
- **Tiếp nhận và xử lý:** backend phải parse, index, phân vùng, nén và tổng hợp dữ liệu.
- **Lưu trữ:** dung lượng phụ thuộc tốc độ phát sinh, kích thước bản ghi và thời gian retention.
- **Truy vấn và hiển thị:** truy vấn rộng hoặc dashboard refresh quá thường xuyên có thể tiêu tốn tài nguyên đáng kể.
- **Vận hành:** cần quản lý collector, schema, quyền truy cập, cảnh báo, lưu trữ dự phòng và quy trình xử lý dữ liệu nhạy cảm.

Có thể hình dung chi phí tổng là tổng của chi phí tạo, vận chuyển, tiếp nhận, lưu trữ, truy vấn và quản trị. Tối ưu một thành phần chưa chắc làm giảm tổng chi phí: nén tốt có thể giảm băng thông nhưng tăng CPU; lưu lâu hơn giúp điều tra sự cố cũ nhưng làm tăng lưu trữ và phạm vi dữ liệu cần bảo vệ.

### Ước lượng dung lượng cơ bản

Với dữ liệu phát sinh đều, dung lượng thô có thể ước lượng:

\[
V = R \times S \times T
\]

Trong đó:

- **R:** số bản ghi hoặc mẫu mỗi giây.
- **S:** kích thước trung bình mỗi bản ghi tính bằng byte.
- **T:** số giây lưu trữ.

Ví dụ, một dịch vụ phát 2.000 log mỗi giây, trung bình 500 byte/log. Dung lượng thô mỗi ngày xấp xỉ:

\[
2.000 \times 500 \times 86.400 = 86.400.000.000\text{ byte}
\]

Tức khoảng 86,4 GB/ngày theo đơn vị thập phân, trước khi tính nén, metadata, index, bản sao và chi phí lưu trữ phụ trợ. Nếu giữ 30 ngày, lượng dữ liệu thô tương đương khoảng 2,592 TB. Phép tính này cho thấy chỉ một thay đổi nhỏ về log rate hoặc kích thước sự kiện cũng có thể ảnh hưởng lớn đến hóa đơn.

Với metrics, số mẫu phụ thuộc số chuỗi thời gian và chu kỳ scrape. Nếu có **N** chuỗi và scrape mỗi **Δ** giây, số mẫu mỗi ngày gần bằng:

\[
M = N \times \frac{86.400}{\Delta}
\]

Ví dụ, 100.000 chuỗi được scrape mỗi 15 giây tạo khoảng 576 triệu mẫu/ngày. Đây là lý do phải quan tâm đến cardinality trước khi thêm nhãn mới.

## 2. Cardinality là gì và vì sao tăng nhanh?

Trong hệ thống metrics dạng chuỗi thời gian, mỗi tổ hợp tên metric và tập nhãn (label set) xác định một chuỗi riêng. **Cardinality** là số lượng chuỗi khác nhau được tạo ra trong một phạm vi đo.

Giả sử metric `http_requests_total` có các nhãn:

- `method`: 4 giá trị.
- `status_class`: 5 giá trị.
- `service`: 8 giá trị.
- `region`: 3 giá trị.

Nếu mọi tổ hợp đều có thể xuất hiện, số chuỗi tối đa là:

\[
4 \times 5 \times 8 \times 3 = 480
\]

Khi thêm nhãn `user_id` với 100.000 giá trị, số tổ hợp lý thuyết có thể tăng lên 48 triệu. Trên thực tế không phải mọi tổ hợp đều xuất hiện, nhưng chỉ một nhãn có nhiều giá trị đã có thể làm cardinality tăng rất mạnh.

Một số nhãn dễ tạo cardinality cao:

- ID người dùng, session ID, request ID, trace ID.
- URL đầy đủ có path parameter hoặc query string.
- Tên tệp, tên đơn hàng, mã giao dịch.
- Địa chỉ IP nguồn nếu có quá nhiều client.
- Tên container hoặc pod thay đổi liên tục trong môi trường autoscaling.
- Exception message hoặc câu truy vấn động.

Không phải mọi nhãn có nhiều giá trị đều xấu trong mọi hệ thống. Vấn đề là số chuỗi được tạo, thời gian tồn tại của chúng và khả năng backend quản lý. Nhãn có giá trị thay đổi theo từng request thường không phù hợp với metrics vì nó tạo ra chuỗi mới liên tục.

### Cardinality nhân theo tổ hợp

Số giá trị riêng của từng nhãn chỉ là một phần. Cardinality phát sinh từ tổ hợp nhãn. Ví dụ, 20 dịch vụ × 10 vùng × 6 mã trạng thái × 5 phương thức đã tạo tối đa 6.000 chuỗi cho một metric. Nếu metric đó có 10 bucket histogram cộng thêm các chuỗi tổng hợp, số chuỗi có thể tăng thêm một hệ số đáng kể.

Với histogram kiểu classic Prometheus, mỗi bucket là một chuỗi riêng cho từng tổ hợp nhãn, ngoài các chuỗi `_sum` và `_count`. Nếu histogram có **B** bucket (tính cả bucket `+Inf`) và **L** tổ hợp nhãn, số chuỗi xấp xỉ:

\[
N \approx L \times (B + 2)
\]

Trong công thức, **B** bao gồm cả bucket `+Inf`; nếu chỉ đếm các bucket hữu hạn thì cần cộng thêm một bucket nữa. Vì vậy, thêm histogram có nhiều bucket vào metric vốn đã có cardinality cao có thể làm số chuỗi tăng nhanh.

### Cardinality không đồng nghĩa với tốc độ ingest

Hai hệ thống có thể có cùng số mẫu mỗi giây nhưng cardinality khác nhau. Cardinality cao thường làm tăng chi phí index, metadata, bộ nhớ và truy vấn; ingest cao làm tăng lượng mẫu cần nhận và lưu. Chúng liên quan nhưng không phải cùng một chỉ số.

Nên theo dõi cả:

- Số chuỗi đang hoạt động.
- Số chuỗi mới xuất hiện trong một khoảng thời gian.
- Số mẫu mỗi giây.
- Tỷ lệ chuỗi không còn được ghi nhưng vẫn còn trong retention.
- Số nhãn và số giá trị riêng của từng nhãn.
- Dung lượng index và thời gian truy vấn.

## 3. Thiết kế nhãn có cardinality kiểm soát

Nhãn nên mô tả những chiều phân tích có giá trị vận hành và có tập giá trị hữu hạn hoặc được giới hạn. Ví dụ, thay vì ghi URL cụ thể:

```text
path="/orders/847291?session=abc123"
```

hãy dùng route template:

```text
route="/orders/{order_id}"
method="GET"
status_class="2xx"
```

Route template giữ lại ý nghĩa nghiệp vụ nhưng không tạo một chuỗi mới cho từng order ID.

Các nguyên tắc thực tế:

1. **Ưu tiên nhãn có miền giá trị hữu hạn:** method, status class, operation, region hoặc phiên bản API đã chuẩn hóa.
2. **Chuẩn hóa trước khi xuất telemetry:** chuyển URL động thành route template; nhóm exception theo loại; ánh xạ mã lỗi vào danh mục ổn định.
3. **Không dùng ID duy nhất làm nhãn metrics:** request ID và trace ID phù hợp hơn với logs hoặc traces.
4. **Giới hạn số giá trị:** quy định tập nhãn hợp lệ, số lượng tối đa và hành vi khi gặp giá trị mới.
5. **Tránh nhãn có thể thay đổi liên tục:** tên pod, container hoặc instance ephemeral có thể làm chuỗi cũ biến mất và chuỗi mới xuất hiện liên tục.
6. **Xem xét histogram:** chọn bucket theo mục tiêu SLO và phân bố độ trễ, không thêm bucket chỉ vì muốn có độ phân giải cao hơn.
7. **Đặt ngân sách cardinality:** mỗi metric hoặc nhóm dịch vụ có giới hạn, kèm cảnh báo khi vượt ngưỡng.

Không nên loại bỏ mọi nhãn có cardinality cao một cách máy móc. Một nhãn như `region` có thể rất hữu ích để phát hiện sự cố chỉ xảy ra ở một khu vực. Hãy đánh giá lợi ích phân tích so với chi phí và rủi ro trước khi quyết định.

## 4. Phân biệt nhãn metrics, thuộc tính logs và traces

Ba loại telemetry có cách sử dụng dữ liệu khác nhau:

| Loại | Mục đích chính | Thuộc tính phù hợp | Điều cần tránh |
|---|---|---|---|
| Metrics | Đo xu hướng, tỷ lệ, phân vị, trạng thái | service, operation, method, status class, region | request ID, user ID, URL động |
| Logs | Ghi lại sự kiện và ngữ cảnh cụ thể | event name, error type, request/trace ID đã được kiểm soát | token, mật khẩu, body chứa dữ liệu nhạy cảm |
| Traces | Theo dõi đường đi của một request qua nhiều service | span name, service, operation, peer, trace context | ghi toàn bộ payload, query chứa bí mật |

Metrics cần nhãn ổn định vì mỗi tổ hợp nhãn tạo chuỗi riêng. Logs và traces có thể mang nhiều thuộc tính có giá trị thay đổi hơn, nhưng không có nghĩa chúng miễn phí hoặc không có rủi ro. Chúng vẫn làm tăng ingest, index, lưu trữ và có thể chứa dữ liệu nhạy cảm.

Một trace ID thường hữu ích để liên kết logs với trace tương ứng. Thay vì biến trace ID thành nhãn của metric, hãy đặt nó vào log hoặc trace context và dùng exemplar nếu backend metrics hỗ trợ. Exemplar cho phép một mẫu metric tham chiếu đến trace đại diện mà không tạo một chuỗi thời gian mới cho từng trace.

## 5. Lấy mẫu là gì?

**Sampling** là chọn một phần dữ liệu telemetry để thu thập hoặc lưu lại, thay vì giữ toàn bộ sự kiện. Mục tiêu là giảm chi phí mà vẫn giữ đủ tín hiệu để phát hiện và điều tra vấn đề.

Sampling có thể diễn ra ở nhiều vị trí:

- **Tại ứng dụng/SDK:** quyết định ngay khi sự kiện hoặc trace được tạo.
- **Tại agent/collector:** nhận dữ liệu rồi loại bớt trước khi gửi backend.
- **Tại backend:** giữ dữ liệu đầu vào hoặc một phần dữ liệu sau khi tiếp nhận.

Lấy mẫu sớm thường giảm cả băng thông và chi phí phía sau, nhưng có ít thông tin để ra quyết định. Lấy mẫu muộn có nhiều ngữ cảnh hơn nhưng phải nhận và xử lý dữ liệu trước khi loại bỏ.

### Head sampling

Head sampling quyết định giữ hay bỏ trace khi trace bắt đầu, thường dựa trên xác suất hoặc thuộc tính có sẵn tại thời điểm đầu.

Ví dụ, tỷ lệ 10% nghĩa là trung bình giữ khoảng một trong mười trace. Ưu điểm là dễ mở rộng và giảm dữ liệu ngay từ SDK. Nhược điểm là quyết định được đưa ra trước khi biết request có lỗi hoặc chậm hay không. Một trace hiếm nhưng quan trọng có thể bị bỏ.

### Tail sampling

Tail sampling đợi trace có thêm thông tin hoặc hoàn tất rồi mới quyết định. Collector có thể giữ trace nếu nó có lỗi, độ trễ cao hoặc thuộc nhóm dịch vụ cần theo dõi kỹ.

Ưu điểm là có thể ưu tiên trace bất thường. Nhược điểm là collector phải giữ trạng thái của trace trong bộ nhớ hoặc bộ đệm, gom đủ các span và có thể cần định tuyến cùng trace về cùng một collector. Điều này làm tăng độ phức tạp, độ trễ và yêu cầu tài nguyên. Nếu trace bị thiếu span hoặc collector không nhận được toàn bộ trace, quyết định tail sampling có thể không chính xác.

### Các chiến lược sampling thường gặp

| Chiến lược | Cách hoạt động | Phù hợp khi |
|---|---|---|
| Probabilistic | Chọn ngẫu nhiên theo tỷ lệ xác định | Muốn lấy mẫu đều với chi phí dễ dự báo |
| Rate limiting | Giới hạn số sự kiện hoặc trace mỗi giây | Muốn đặt trần ingest trong lúc tải tăng |
| Head sampling | Quyết định khi trace bắt đầu | Cần giảm dữ liệu sớm và pipeline đơn giản |
| Tail sampling | Quyết định sau khi có thêm thông tin | Muốn giữ lỗi, trace chậm hoặc nhóm quan trọng |
| Adaptive sampling | Điều chỉnh tỷ lệ theo tải hoặc mục tiêu | Lưu lượng thay đổi mạnh và có cơ chế kiểm soát |
| Reservoir sampling | Giữ một mẫu đại diện có kích thước giới hạn trong một cửa sổ | Cần mẫu thống kê trong luồng sự kiện |

Các chiến lược có thể kết hợp, nhưng phải hiểu cách chúng tương tác. Ví dụ, nếu SDK head-sample bỏ trace lỗi trước khi collector nhận được, tail sampler không thể khôi phục trace đó.

## 6. Lấy mẫu traces và logs khác lấy mẫu metrics

Với traces, quyết định sampling thường áp dụng theo toàn trace để tránh giữ một số span rời rạc làm mất cấu trúc đường đi. Nếu các span của cùng trace bị phân tán qua nhiều collector, hệ thống cần cơ chế định tuyến hoặc gom nhóm để tail sampling hoạt động đúng.

Với logs, có thể lấy mẫu theo loại sự kiện, mức độ nghiêm trọng, nguồn phát hoặc tỷ lệ. Nhưng nếu lấy mẫu ngẫu nhiên toàn bộ logs, các sự kiện hiếm như lỗi xác thực, lỗi thanh toán hoặc crash có thể bị bỏ. Một chính sách tốt thường giữ 100% các sự kiện quan trọng đã được phân loại, đồng thời lấy mẫu các sự kiện lặp lại có tần suất cao.

Với metrics, cách tiếp cận phổ biến là tổng hợp, giảm độ phân giải theo thời gian hoặc giới hạn chiều nhãn hơn là lấy mẫu từng điểm một cách ngẫu nhiên. Nếu bỏ ngẫu nhiên các mẫu counter hoặc gauge mà không điều chỉnh phép tổng hợp, có thể làm sai tỷ lệ, tổng số hoặc phát hiện đỉnh. Histogram và summary cũng có semantics riêng; phải chọn phương pháp tổng hợp phù hợp.

Một nguyên tắc là **không áp dụng cùng một tỷ lệ sampling cho mọi tín hiệu**. Mỗi loại telemetry phục vụ câu hỏi khác nhau và có cách giữ thông tin khác nhau.

## 7. Thiết kế sampling để không làm mất tín hiệu quan trọng

Sampling cần gắn với mục tiêu quan sát và chính sách xử lý lỗi:

- Giữ toàn bộ sự kiện có mức nghiêm trọng cao nếu chúng không quá nhiều và có cơ sở vận hành.
- Ưu tiên trace có lỗi, timeout, độ trễ vượt ngưỡng hoặc đi qua thành phần quan trọng.
- Giữ mẫu đại diện của request thành công để so sánh với request lỗi.
- Áp dụng tỷ lệ thấp hơn cho endpoint có lưu lượng rất cao nhưng ổn định.
- Dùng rate limit để bảo vệ backend khỏi log storm, nhưng có bộ đếm cho biết số sự kiện đã bị loại.
- Ghi nhận sampling decision hoặc sampling rate để người truy vấn hiểu dữ liệu không đầy đủ.
- Định kỳ kiểm tra xem sampling có làm mất các loại lỗi hiếm hoặc traffic của nhóm người dùng nhỏ hay không.

Ví dụ, một dịch vụ nhận 100.000 request/giây có thể chỉ giữ 1% trace thành công, nhưng giữ toàn bộ trace lỗi và trace có latency trên 2 giây. Nếu trace lỗi chiếm 0,1% lưu lượng, dữ liệu lưu lại vẫn có thể giảm rất nhiều so với giữ tất cả, trong khi giữ được phần lớn tín hiệu quan trọng. Đây chỉ là chính sách minh họa; cần bảo đảm collector đủ khả năng nhận dữ liệu trước khi tail-sample và theo dõi tình huống lưu lượng lỗi tăng đột biến.

Sampling cũng có thể tạo thiên lệch thống kê. Nếu chỉ giữ request chậm, không thể dùng tập trace đó để tính tỷ lệ request chậm của toàn bộ traffic. Nếu chỉ giữ một tỷ lệ ngẫu nhiên, cần biết sampling rate và cách điều chỉnh khi tính toán số lượng hoặc tỷ lệ. Metrics SLO nên được tính từ nguồn có semantics phù hợp, không lấy trực tiếp từ một tập trace đã tail-sample có chủ đích.

## 8. Dữ liệu nhạy cảm trong telemetry

Logs, traces và thuộc tính metrics có thể vô tình chứa dữ liệu không nên thu thập. Ví dụ:

- Mật khẩu, API key, access token, refresh token, cookie và session secret.
- Email, số điện thoại, địa chỉ, tên hoặc mã định danh cá nhân.
- Nội dung request/response, tài liệu tải lên hoặc thông tin thanh toán.
- Query string của URL có token hoặc dữ liệu tìm kiếm.
- SQL statement có literal chứa dữ liệu người dùng.
- Header xác thực, thông tin định danh trong baggage hoặc metadata truyền qua service.
- Stack trace hoặc exception message chứa đường dẫn, tên tài khoản hay giá trị đầu vào.

Telemetry thường được gửi đến hệ thống tập trung, có thể được lưu lâu, sao chép sang nhiều môi trường và cấp quyền cho nhiều nhóm. Vì thế, dữ liệu nhạy cảm trong log hoặc trace có thể tạo ra phạm vi lộ lọt lớn hơn so với dữ liệu chỉ tồn tại trong bộ nhớ ứng dụng.

Không nên dựa vào việc backend có phân quyền để biện minh cho việc thu thập mọi dữ liệu. Cách an toàn hơn là không đưa dữ liệu không cần thiết vào telemetry ngay từ đầu.

## 9. Nguyên tắc giảm thiểu và xử lý dữ liệu nhạy cảm

Một pipeline an toàn nên ưu tiên các bước sau:

1. **Data minimization:** chỉ thu thập thuộc tính cần để trả lời câu hỏi vận hành; tránh ghi toàn bộ payload mặc định.
2. **Allowlist:** xác định trường nào được phép xuất ra telemetry thay vì ghi tất cả rồi cố lọc sau.
3. **Redaction tại nguồn:** loại hoặc che token, mật khẩu, cookie và dữ liệu cá nhân trước khi tạo log/span.
4. **Chuẩn hóa:** dùng route template, error code hoặc nhóm nghiệp vụ thay cho giá trị đầu vào tự do.
5. **Phân loại dữ liệu:** đánh dấu trường công khai, nội bộ, nhạy cảm và bí mật để áp dụng chính sách phù hợp.
6. **Giới hạn quyền:** phân quyền đọc theo vai trò, môi trường và nhu cầu công việc; ghi lại truy cập vào dữ liệu nhạy cảm.
7. **Mã hóa:** bảo vệ dữ liệu khi truyền và khi lưu trữ; quản lý khóa riêng và có quy trình luân chuyển.
8. **Retention:** chỉ giữ trong thời gian cần thiết; có lịch xóa và xử lý bản sao, export, backup phù hợp.
9. **Kiểm tra liên tục:** quét log mẫu, kiểm thử redaction và phát hiện trường mới có dữ liệu không mong muốn.

Redaction nên diễn ra càng sớm càng tốt. Nếu SDK đã gửi secret đến collector rồi mới lọc, secret vẫn có thể xuất hiện trong buffer, log collector, queue hoặc bản sao trung gian. Lọc ở backend là lớp bảo vệ bổ sung, không phải biện pháp duy nhất.

### Hashing không luôn đồng nghĩa với ẩn danh

Thay email bằng hash có thể giảm việc hiển thị trực tiếp, nhưng nếu miền giá trị nhỏ hoặc có thể đoán được, kẻ khác có thể thử hash các giá trị phổ biến để khôi phục. Hash ổn định cũng cho phép liên kết hoạt động của cùng một người qua nhiều hệ thống. Nếu cần correlation, hãy cân nhắc token hóa hoặc HMAC với khóa được quản lý, giới hạn phạm vi và thời hạn; đây vẫn là dữ liệu có khả năng liên kết và cần được bảo vệ.

## 10. Ví dụ redaction và logging an toàn

Không nên ghi trực tiếp header Authorization hoặc toàn bộ URL do client gửi:

```text
Không an toàn:
GET /reset?email=alice@example.com&token=eyJhbGciOi...
Authorization: Bearer eyJhbGciOi...
```

Có thể ghi thông tin đã chuẩn hóa:

```json
{
  "event": "password_reset_requested",
  "route": "/reset",
  "method": "GET",
  "status_class": "2xx",
  "request_id": "req-7f31",
  "token_present": true
}
```

Ví dụ JSON trên dùng request ID giả lập và không ghi email hay giá trị token. Nếu request ID có thể liên kết đến người dùng qua một hệ thống khác, nó vẫn cần được quản lý như dữ liệu có khả năng định danh.

Trong code, hãy tạo log từ trường đã được cho phép thay vì serialize toàn bộ request:

```python
def log_request(logger, request, status_code):
    logger.info(
        "request_completed",
        extra={
            "method": request.method,
            "route": request.route_template,
            "status_class": f"{status_code // 100}xx",
            "request_id": request.safe_request_id,
        },
    )
```

Tên thuộc tính trong ví dụ phụ thuộc framework. Điều quan trọng là `route_template` đã chuẩn hóa và `safe_request_id` được tạo theo chính sách; không đưa header, body hoặc query string tùy ý vào log.

## 11. Kiểm soát quyền truy cập và retention

Ngay cả khi dữ liệu đã được giảm thiểu, hệ thống observability vẫn cần kiểm soát vòng đời:

- **RBAC/ABAC:** người vận hành chỉ xem được dữ liệu phù hợp với vai trò, nhóm dịch vụ và môi trường.
- **Tách môi trường:** dữ liệu production có thể cần quyền chặt hơn dữ liệu development; không sao chép tùy tiện dữ liệu thật sang môi trường thử nghiệm.
- **Audit:** ghi nhận ai truy vấn, export hoặc thay đổi cấu hình retention.
- **Encryption in transit/at rest:** mã hóa đường truyền giữa ứng dụng, collector và backend; mã hóa storage và backup.
- **Retention theo loại tín hiệu:** metrics tổng hợp có thể giữ lâu hơn logs chi tiết; trace chứa payload hoặc thuộc tính nhạy cảm có thể cần retention ngắn hơn.
- **Xóa và export:** xác định cách xử lý dữ liệu trong index, object storage, backup và bản tải xuống khi hết hạn hoặc có yêu cầu xóa phù hợp.

Retention dài hơn không tự động đồng nghĩa với khả năng quan sát tốt hơn. Nếu một sự kiện hiếm cần điều tra sau vài tháng, có thể giữ một bản tổng hợp hoặc metadata tối thiểu thay vì giữ toàn bộ payload chi tiết.

## 12. Ngân sách observability và cơ chế bảo vệ

Một nhóm có thể đặt ngân sách theo dịch vụ hoặc theo tín hiệu:

| Chỉ số ngân sách | Câu hỏi quản trị |
|---|---|
| Samples/second | Tốc độ ingest metrics hiện tại và đỉnh là bao nhiêu? |
| Active time series | Cardinality đang hoạt động có vượt giới hạn không? |
| Logs bytes/day | Dịch vụ nào phát nhiều log nhất? |
| Traces spans/second | Sampling có giảm đủ tải mà vẫn giữ trace quan trọng không? |
| Retention days | Dữ liệu chi tiết cần lưu bao lâu? |
| Query cost/latency | Dashboard hoặc truy vấn nào tiêu tốn nhiều tài nguyên? |
| Dropped telemetry | Có bao nhiêu dữ liệu bị loại do sampling, rate limit hoặc lỗi export? |

Có thể triển khai các guardrail:

- Từ chối hoặc cảnh báo metric mới nếu có nhãn không nằm trong schema cho phép.
- Cảnh báo khi active series tăng bất thường hoặc số giá trị của một label vượt ngân sách.
- Giới hạn kích thước log event và loại bỏ trường payload mặc định.
- Rate-limit log lặp lại để ngăn log storm.
- Thiết lập sampling theo dịch vụ và endpoint, có ưu tiên lỗi và latency cao.
- Giới hạn queue/buffer và theo dõi số telemetry bị drop khi collector quá tải.
- Đặt retention khác nhau theo tín hiệu và phân loại dữ liệu.
- Kiểm tra dashboard, alert và truy vấn cũ trước khi xóa metric để tránh làm hỏng cảnh báo quan trọng.

Không nên âm thầm drop telemetry mà không có chỉ số báo việc drop. Nếu hệ thống quan sát mất dữ liệu nhưng không tự quan sát được tình trạng đó, người vận hành có thể nhầm dữ liệu thiếu với hệ thống đang khỏe.

## 13. Bài toán minh họa

Một API có 30 endpoint, 4 HTTP method, 5 nhóm status, 3 region và 20 instance. Nếu metric `http_requests_total` gắn tất cả các chiều trên, số tổ hợp tối đa là:

\[
30 \times 4 \times 5 \times 3 \times 20 = 36.000
\]

Nếu thêm `user_id` với 50.000 giá trị, số tổ hợp lý thuyết có thể tăng đến 1,8 tỷ. Thực tế có thể thấp hơn, nhưng nhãn định danh người dùng vẫn không phù hợp với metric tổng hợp. Thay `endpoint` bằng route template và bỏ `user_id` giúp kiểm soát cardinality; nếu cần điều tra một request, dùng request ID trong log/trace.

API cũng phát 5.000 trace/giây. Nhóm vận hành thử head sampling 5% cho request thành công, giữ toàn bộ trace có lỗi hoặc vượt ngưỡng latency bằng tail sampling. Họ cần bảo đảm collector đủ tài nguyên, tất cả span của một trace đến cùng nơi xử lý và sampling rate được ghi nhận để diễn giải dữ liệu đúng.

Trong quá trình rà soát, nhóm phát hiện log đang chứa Authorization header và email trong query string. Họ sửa instrumentation để chỉ ghi route template, status class và request ID đã được kiểm soát; redaction ở collector được giữ làm lớp bảo vệ bổ sung. Sau thay đổi, nhóm theo dõi dung lượng log, cardinality, tỷ lệ trace giữ lại, số bản ghi bị drop và khả năng điều tra lỗi trước/sau để xác nhận cả chi phí lẫn chất lượng quan sát.

## 14. Ghi nhớ

Observability cần đủ dữ liệu để giải thích điều gì đang xảy ra, nhưng lượng dữ liệu tăng kéo theo chi phí xử lý, lưu trữ và truy vấn. Cardinality tăng theo tổ hợp nhãn, vì vậy metrics nên dùng các chiều ổn định và hữu hạn; ID duy nhất thường phù hợp hơn với logs hoặc traces. Sampling giảm dữ liệu nhưng có thể tạo thiên lệch hoặc bỏ sót sự kiện hiếm, nên phải chọn chính sách theo loại tín hiệu và giữ lại thông tin về quyết định sampling.

Dữ liệu nhạy cảm cần được giảm thiểu và loại bỏ tại nguồn trước khi đi vào pipeline tập trung. Kết hợp allowlist, redaction, phân quyền, mã hóa, retention và audit để bảo vệ dữ liệu còn lại. Theo dõi cả chi phí lẫn lượng telemetry bị drop để biết hệ thống quan sát có đang cung cấp tín hiệu đủ tin cậy hay không.

## Câu hỏi tự kiểm tra

1. Vì sao cardinality của metric tăng theo tổ hợp nhãn thay vì chỉ theo số tên metric?
2. Một nhãn `user_id` có thể làm tăng số chuỗi thời gian như thế nào?
3. Head sampling và tail sampling khác nhau về thời điểm ra quyết định và khả năng giữ trace lỗi ra sao?
4. Vì sao không nên áp dụng một tỷ lệ sampling giống nhau cho metrics, logs và traces?
5. Exemplar giúp liên kết metrics với trace mà không cần đưa trace ID thành nhãn như thế nào?
6. Vì sao redaction ở nguồn an toàn hơn việc chỉ lọc ở backend?
7. Hash một định danh có luôn làm dữ liệu trở thành ẩn danh không? Vì sao?
8. Những chỉ số nào nên có trong ngân sách observability để phát hiện chi phí và mất dữ liệu?

