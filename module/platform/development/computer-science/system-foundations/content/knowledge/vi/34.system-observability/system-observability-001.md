# Log, metric, trace và câu hỏi phù hợp với từng loại bằng chứng

## 1. Vì sao cần quan sát hệ thống?

Một hệ thống đang chạy thường gồm nhiều thành phần: tiến trình, máy chủ, bộ nhớ, cơ sở dữ liệu, hàng đợi, dịch vụ mạng và các ứng dụng giao tiếp với nhau. Khi người dùng báo một yêu cầu chậm hoặc thất bại, trạng thái bên trong không thể được nhìn thấy trực tiếp từ giao diện ứng dụng. Ta cần thu thập bằng chứng từ quá trình thực thi để hiểu điều gì đã xảy ra.

**Observability** (khả năng quan sát) là khả năng suy luận trạng thái bên trong của một hệ thống dựa trên những dữ liệu mà hệ thống phát ra. Ba loại dữ liệu thường được nhắc đến là:

- **Log** ghi lại sự kiện đã xảy ra tại một thời điểm.
- **Metric** biểu diễn một đại lượng có thể đo và theo dõi theo thời gian.
- **Trace** mô tả đường đi và quan hệ thời gian của một yêu cầu qua một hoặc nhiều thành phần.

Ba loại dữ liệu bổ sung cho nhau. Metric có thể cho thấy tỷ lệ lỗi tăng; log có thể ghi lại nguyên nhân cụ thể của một lần lỗi; trace có thể chỉ ra thành phần nào trong chuỗi xử lý gây ra độ trễ. Không loại nào tự mình trả lời tốt mọi câu hỏi.

Trong Computer Science System Foundations, quan sát hệ thống giúp kết nối kiến thức về tiến trình, luồng, bộ nhớ, hệ điều hành, mạng và hệ phân tán với hoạt động vận hành thực tế. Khi biết chọn bằng chứng phù hợp, ta có thể phân biệt một máy chủ quá tải với một dịch vụ phụ thuộc bị chậm, hoặc phân biệt lỗi ứng dụng với lỗi kết nối.

## 2. Observability và monitoring

**Monitoring** (giám sát) thường theo dõi các tín hiệu và điều kiện đã xác định trước, chẳng hạn CPU vượt ngưỡng, dung lượng đĩa còn thấp hoặc tỷ lệ HTTP 5xx tăng. Monitoring trả lời tốt những câu hỏi quen thuộc và có thể kích hoạt cảnh báo khi một điều kiện xảy ra.

**Observability** tập trung vào khả năng điều tra những trạng thái chưa biết trước. Khi một chỉ số bất thường xuất hiện, người vận hành cần truy vấn dữ liệu theo thời gian, dịch vụ, phiên bản, vùng triển khai hoặc một yêu cầu cụ thể để tìm lời giải thích. Monitoring là một phần quan trọng của vận hành hệ thống có khả năng quan sát.

Ví dụ, cảnh báo “tỷ lệ yêu cầu lỗi vượt 2% trong 5 phút” cho biết một điều kiện đã xảy ra. Để tìm nguyên nhân, ta có thể:

1. Xem metric theo dịch vụ và phiên bản để xác định phạm vi ảnh hưởng.
2. Mở trace của các yêu cầu lỗi để xem thành phần nào trả lỗi hoặc chờ lâu.
3. Tra log theo trace ID hoặc request ID để đọc thông báo lỗi và ngữ cảnh tại thời điểm đó.

Một hệ thống có nhiều dashboard chưa chắc dễ điều tra. Khả năng quan sát còn phụ thuộc chất lượng instrumentation, cách gắn ngữ cảnh, độ đầy đủ của dữ liệu và khả năng truy vấn dữ liệu đó.

## 3. Log: bằng chứng về sự kiện

**Log** là bản ghi mô tả một sự kiện mà chương trình hoặc hệ điều hành đã quan sát được. Một bản ghi thường có thời điểm, mức độ nghiêm trọng, thông điệp và các trường ngữ cảnh. Ví dụ: tiến trình khởi động, người dùng đăng nhập thất bại, một kết nối bị từ chối hoặc một truy vấn cơ sở dữ liệu vượt thời gian chờ.

Log phù hợp với các câu hỏi:

- Sự kiện cụ thể nào đã xảy ra?
- Thành phần nào phát ra thông báo?
- Lỗi được ghi nhận với mã, thông điệp và ngữ cảnh gì?
- Sự kiện xảy ra lúc nào và liên quan đến yêu cầu nào?

### 3.1. Log có cấu trúc và log văn bản

Log văn bản tự do thường là một dòng thông điệp dễ đọc:

~~~text
2026-11-29 10:15:42 ERROR Payment request failed: upstream timeout
~~~

Log có cấu trúc lưu các thuộc tính thành những trường riêng. Ví dụ JSON:

~~~json
{
  "timestamp": "2026-11-29T10:15:42.381Z",
  "severity": "ERROR",
  "service.name": "payment-api",
  "event.name": "payment.authorize.failed",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "request_id": "req-7f2a",
  "error.type": "UpstreamTimeout",
  "message": "Payment authorization timed out"
}
~~~

Với log có cấu trúc, hệ thống có thể lọc theo `service.name`, `severity`, `error.type` hoặc `trace_id` mà không cần phân tích chuỗi thông điệp. Các tên trường cụ thể phụ thuộc quy ước của ứng dụng hoặc hệ sinh thái telemetry.

Nên ưu tiên các trường có ý nghĩa ổn định, nhất quán và có thể truy vấn. Nội dung `message` có thể phục vụ người đọc, còn các trường riêng biệt hỗ trợ phân tích tự động.

### 3.2. Mức độ nghiêm trọng

Các hệ thống thường dùng những mức log như:

| Mức | Ý nghĩa thường gặp | Ví dụ |
|---|---|---|
| TRACE | Chi tiết rất sâu để theo dõi luồng thực thi | Giá trị trung gian của một bước xử lý |
| DEBUG | Thông tin phục vụ gỡ lỗi | Nhánh xử lý được chọn |
| INFO | Sự kiện vận hành bình thường | Dịch vụ khởi động thành công |
| WARN | Tình huống bất thường nhưng xử lý vẫn tiếp tục | Một lần thử lại do dịch vụ phụ thuộc chậm |
| ERROR | Một thao tác thất bại hoặc cần điều tra | Không thể ghi dữ liệu |
| FATAL | Lỗi nghiêm trọng khiến tiến trình không thể tiếp tục | Lỗi khởi tạo bắt buộc |

Tên và số lượng mức log không phải chuẩn thống nhất cho mọi thư viện. Một ứng dụng cũng cần quy định rõ khi nào một sự kiện là WARN hay ERROR, để tránh việc mọi thông báo đều bị nâng lên mức nghiêm trọng cao.

### 3.3. Log tốt cần những gì?

Một log hữu ích thường có:

- **Thời điểm**: thời gian sự kiện xảy ra, kèm múi giờ hoặc quy ước UTC rõ ràng.
- **Nguồn phát**: tên dịch vụ, tiến trình, thành phần hoặc module.
- **Mức độ**: mức log để lọc và ưu tiên điều tra.
- **Sự kiện**: thông điệp ngắn, mô tả điều đã xảy ra.
- **Ngữ cảnh**: request ID, trace ID, phiên bản ứng dụng, môi trường hoặc định danh tác vụ phù hợp.
- **Chi tiết lỗi**: loại lỗi, mã lỗi và thông tin nguyên nhân cần thiết.

Không nên ghi mật khẩu, token truy cập, khóa bí mật, dữ liệu thanh toán đầy đủ hoặc thông tin cá nhân không cần thiết vào log. Log thường được tập trung và lưu lâu hơn dữ liệu ứng dụng; quyền truy cập, thời hạn lưu và chính sách che dữ liệu cần được thiết kế ngay từ đầu.

### 3.4. Giới hạn của log

Log có thể rất chi tiết nhưng cũng có thể tạo ra khối lượng lớn, khó tìm và tốn chi phí lưu trữ. Một hệ thống chỉ ghi log khi có lỗi có thể thiếu dữ liệu về những bước bình thường đã dẫn đến lỗi. Ngược lại, ghi mọi biến và mọi vòng lặp ở mức DEBUG trong môi trường sản xuất có thể làm tăng chi phí và làm lộ dữ liệu nhạy cảm.

Log cũng không tự chứng minh quan hệ nhân quả. Hai dòng log xuất hiện gần nhau về thời gian chưa chắc thuộc cùng một yêu cầu hoặc cùng một tiến trình. Cần có trace ID, request ID, định danh tác vụ hoặc các trường tương quan đáng tin cậy để nối các sự kiện.

## 4. Metric: bằng chứng định lượng theo thời gian

**Metric** (chỉ số đo) là dữ liệu số được thu thập hoặc tính toán theo thời gian. Metric cho biết hệ thống đang hoạt động ở mức nào và xu hướng thay đổi ra sao. Ví dụ:

- Số yêu cầu mỗi giây.
- Tỷ lệ yêu cầu thành công hoặc thất bại.
- Độ trễ của yêu cầu.
- Mức sử dụng CPU và bộ nhớ.
- Số kết nối đang mở.
- Độ dài hàng đợi và số tác vụ đang chờ.

Metric phù hợp với các câu hỏi:

- Tình trạng có đang xấu đi không?
- Bất thường bắt đầu từ khi nào và kéo dài bao lâu?
- Bao nhiêu phần trăm yêu cầu bị ảnh hưởng?
- Thành phần nào đang bão hòa tài nguyên?
- Một thay đổi triển khai có làm thay đổi hiệu năng không?

### 4.1. Counter, gauge và histogram

Các loại metric phổ biến có ngữ nghĩa khác nhau:

| Loại | Ý nghĩa | Ví dụ |
|---|---|---|
| Counter | Giá trị chỉ tăng trong vòng đời của tiến trình, có thể được khởi tạo lại khi tiến trình khởi động lại | Tổng số yêu cầu đã nhận |
| Gauge | Giá trị có thể tăng hoặc giảm | Số kết nối đang mở, bộ nhớ đang dùng |
| Histogram | Phân phối các quan sát theo các khoảng hoặc bucket | Phân phối độ trễ yêu cầu |

Counter thường được phân tích bằng tốc độ tăng trong một khoảng thời gian thay vì chỉ đọc tổng tích lũy. Ví dụ, trong hệ Prometheus, truy vấn `rate(http_requests_total[5m])` ước lượng số yêu cầu mỗi giây trong cửa sổ 5 phút, có xử lý việc counter bị reset theo quy tắc của hàm.

Gauge phù hợp với trạng thái tức thời. Nếu muốn biết mức bộ nhớ sử dụng hiện tại, lấy giá trị gauge trực tiếp có ý nghĩa hơn việc tính tốc độ tăng của nó.

Histogram ghi nhận phân phối, cho phép ước lượng các phân vị như p50, p95 hoặc p99 từ bucket đã thu thập. Khi tổng hợp histogram từ nhiều máy, cần giữ lại dữ liệu bucket hoặc cấu trúc phân phối tương ứng. Một giá trị trung bình duy nhất có thể che khuất một nhóm yêu cầu rất chậm.

### 4.2. Trung bình và phân vị độ trễ

Giả sử 100 yêu cầu có 95 yêu cầu hoàn thành trong 100 ms và 5 yêu cầu hoàn thành trong 2 giây. Trung bình là:

~~~text
(95 × 100 ms + 5 × 2000 ms) / 100 = 195 ms
~~~

Con số trung bình 195 ms không cho thấy rõ nhóm 5% yêu cầu chậm tới 2 giây. **p95** là giá trị mà khoảng 95% quan sát nằm ở hoặc dưới nó; **p99** tương tự với 99%. Các phân vị giúp nhìn thấy phần đuôi của phân phối độ trễ, đặc biệt khi người dùng gặp trải nghiệm không đồng đều.

Không nên tính trung bình của các p95 từ nhiều máy để suy ra p95 toàn hệ thống. Muốn tính phân vị tổng hợp đúng, cần kết hợp các phân phối hoặc bucket gốc theo phương pháp phù hợp.

### 4.3. Nhãn và cardinality

Metric thường đi kèm nhãn (label/attribute) như tên dịch vụ, môi trường, vùng triển khai hoặc mã trạng thái HTTP. Nhãn cho phép phân tách số liệu:

~~~text
http_requests_total{service="catalog",status="200"}
http_requests_total{service="catalog",status="500"}
~~~

Mỗi tổ hợp nhãn tạo ra một chuỗi thời gian riêng. Số lượng chuỗi tăng rất nhanh khi nhãn có nhiều giá trị khác nhau; hiện tượng này gọi là **cardinality cao**. Ví dụ, gắn `user_id`, địa chỉ IP tùy ý hoặc URL đầy đủ làm nhãn có thể tạo hàng triệu chuỗi.

Nhãn metric nên có tập giá trị hữu hạn và được kiểm soát, như `service`, `region`, `method` hoặc `status_code`. Định danh từng yêu cầu, người dùng hoặc trace thường phù hợp hơn với log và trace. Không đưa dữ liệu nhạy cảm vào nhãn.

### 4.4. Các nhóm chỉ số vận hành hữu ích

Một cách phổ biến để nhìn sức khỏe dịch vụ là bốn tín hiệu vàng:

| Tín hiệu | Câu hỏi | Ví dụ metric |
|---|---|---|
| Latency | Yêu cầu mất bao lâu? | Histogram độ trễ HTTP |
| Traffic | Có bao nhiêu công việc đang đến? | Yêu cầu/giây, thông điệp/giây |
| Errors | Bao nhiêu thao tác thất bại? | Tỷ lệ HTTP 5xx, số lần xử lý lỗi |
| Saturation | Tài nguyên đang gần giới hạn đến đâu? | CPU, bộ nhớ, hàng đợi, giới hạn kết nối |

Ở mức máy chủ, mô hình USE cũng hữu ích: **Utilization** (mức sử dụng), **Saturation** (mức chờ do quá tải) và **Errors** (lỗi) cho từng tài nguyên như CPU, đĩa hoặc mạng. Với dịch vụ hướng yêu cầu, mô hình RED thường theo dõi **Rate**, **Errors** và **Duration**.

Các mô hình này là khung đặt câu hỏi, không phải danh sách metric bắt buộc. Cần chọn chỉ số phản ánh đúng tài nguyên và hành vi của hệ thống.

## 5. Trace: bằng chứng về đường đi của một yêu cầu

**Distributed trace** (dấu vết phân tán) mô tả đường đi của một yêu cầu qua các thành phần. Một trace gồm nhiều **span** (khoảng công việc). Mỗi span đại diện cho một thao tác có thời điểm bắt đầu, thời lượng, ngữ cảnh và trạng thái. Span có thể là thao tác nhận HTTP, gọi dịch vụ khác, truy vấn cơ sở dữ liệu hoặc xử lý thông điệp.

Trace phù hợp với các câu hỏi:

- Yêu cầu đã đi qua những dịch vụ nào?
- Thành phần nào đóng góp nhiều nhất vào độ trễ?
- Một lần gọi dịch vụ phụ thuộc đã thất bại ở đâu?
- Hai thao tác có quan hệ cha-con hay chỉ xảy ra gần nhau?
- Độ trễ phát sinh trong ứng dụng, mạng hay hệ thống lưu trữ?

### 5.1. Trace ID và span ID

Mỗi trace có một **trace ID** dùng để nhận diện toàn bộ hành trình. Mỗi span có một **span ID** riêng. Span con tham chiếu đến span cha để biểu diễn cấu trúc phân cấp.

Ví dụ một yêu cầu đặt hàng:

~~~text
Trace: T-123
  Span A: API Gateway             0–420 ms
    Span B: Order Service         8–400 ms
      Span C: Inventory Service  30–110 ms
      Span D: Payment Service    120–390 ms
        Span E: Database query   150–370 ms
~~~

Trong ví dụ, thời gian của span cha thường bao trùm các span con, nhưng không phải lúc nào tổng thời lượng các span con cũng bằng thời lượng span cha. Span cha có thể thực hiện công việc riêng, chờ hoặc xử lý nhiều nhánh song song.

Trace giúp xác định phần nào của hành trình chiếm thời gian lớn. Tuy nhiên, thời lượng span là thời gian quan sát ở thành phần instrumented; nó có thể bao gồm chờ mạng, chờ hàng đợi hoặc chờ dịch vụ phụ thuộc, tùy cách tạo span.

### 5.2. Context propagation

Để nối các span qua nhiều dịch vụ, ngữ cảnh trace cần được truyền cùng lời gọi. Với HTTP, hệ thống thường đưa thông tin trace context vào header; một định dạng phổ biến là W3C Trace Context với header `traceparent` và tùy chọn `tracestate`.

Khi dịch vụ A gọi dịch vụ B, A tạo hoặc tiếp tục span rồi gửi trace context. B đọc context, tạo span con hoặc span liên quan và tiếp tục truyền context khi gọi dịch vụ C. Nếu một thành phần không truyền context, trace có thể bị tách thành nhiều phần rời rạc.

Với hàng đợi thông điệp, context có thể được truyền trong metadata của message. Khi consumer xử lý thông điệp, nó có thể tạo span liên kết với hoạt động phát message. Mối quan hệ giữa producer và consumer có thể là parent-child hoặc link tùy mô hình xử lý; không nên mặc định mọi công việc bất đồng bộ đều nằm trong cùng một cây span đơn giản.

### 5.3. Span chứa những thông tin nào?

Một span thường có:

- Tên thao tác, ví dụ `HTTP GET /orders` hoặc `SELECT inventory`.
- Thời điểm bắt đầu và kết thúc hoặc thời lượng.
- Trace ID, span ID và quan hệ với span khác.
- Thuộc tính mô tả dịch vụ, phương thức, mã trạng thái hoặc loại thao tác.
- Sự kiện xảy ra trong span, chẳng hạn một lần thử lại.
- Trạng thái kết thúc, ví dụ thành công hoặc lỗi.

Không nên đặt dữ liệu có độ đa dạng rất cao hoặc dữ liệu bí mật vào thuộc tính span nếu không có nhu cầu rõ ràng. Trace thường được truy vấn theo trace ID, dịch vụ, tên thao tác và các thuộc tính có ý nghĩa; dữ liệu nhạy cảm trong span có thể lan qua nhiều hệ thống lưu trữ.

## 6. Ba loại dữ liệu trả lời ba nhóm câu hỏi

| Loại dữ liệu | Đơn vị chính | Mạnh nhất khi cần biết | Hạn chế thường gặp |
|---|---|---|---|
| Log | Sự kiện | Chính xác điều gì đã được ghi nhận? | Khối lượng lớn, khó tổng hợp xu hướng, thiếu liên kết nếu không có ID |
| Metric | Giá trị số theo thời gian | Mức độ, xu hướng và phạm vi ảnh hưởng ra sao? | Ít ngữ cảnh cho từng yêu cầu; cardinality có thể tăng cao |
| Trace | Hành trình gồm các span | Yêu cầu đi qua đâu và chậm ở bước nào? | Có thể bị lấy mẫu, đứt context hoặc thiếu span do instrumentation |

Ví dụ cùng một sự cố:

- Metric cho thấy p95 độ trễ của `checkout-api` tăng từ 200 ms lên 1,8 giây.
- Trace của một yêu cầu chậm cho thấy span gọi `payment-api` mất 1,5 giây.
- Log của `payment-api` ghi `UpstreamTimeout` khi gọi nhà cung cấp thanh toán.

Metric chỉ ra xu hướng và phạm vi; trace chỉ ra vị trí trong đường đi; log bổ sung chi tiết sự kiện và lỗi. Kết hợp cả ba tạo thành lời giải thích có căn cứ hơn.

## 7. Tương quan log, metric và trace

Giá trị của observability tăng lên khi các loại dữ liệu có thể liên kết với nhau. Một số cách tương quan phổ biến:

- Đưa `trace_id` và `span_id` vào log trong lúc xử lý yêu cầu.
- Gắn `service.name`, `service.version`, môi trường và vùng triển khai nhất quán vào log, metric và trace.
- Dùng liên kết từ một điểm bất thường trên biểu đồ metric tới trace mẫu trong khoảng thời gian đó.
- Dùng exemplar để lưu tham chiếu đến một trace có liên quan với quan sát trong histogram, nếu nền tảng hỗ trợ.
- Đồng bộ đồng hồ giữa các máy và ghi timestamp theo quy ước rõ ràng.

Trace ID không phải là nhãn metric thích hợp trong đa số trường hợp vì mỗi yêu cầu có thể tạo một giá trị riêng, làm cardinality tăng rất lớn. Thay vào đó, trace ID nên nằm trong log hoặc trace; metric có thể dùng exemplar để trỏ đến một trace đại diện.

Thời gian cũng cần được xử lý cẩn thận. Đồng hồ trên nhiều máy có thể lệch nhau; timestamp của log ở hai máy không nhất thiết phản ánh chính xác thứ tự nhân quả. Quan hệ cha-con trong trace context cung cấp thông tin quan hệ tốt hơn việc chỉ sắp xếp các dòng log theo thời gian. Trong đo thời lượng nội bộ, hệ thống thường ưu tiên đồng hồ monotonic để tránh ảnh hưởng khi đồng hồ lịch bị điều chỉnh.

## 8. Pipeline thu thập telemetry

**Telemetry** là dữ liệu mà hệ thống phát ra để mô tả hoạt động của nó, bao gồm log, metric, trace và đôi khi cả profile. Một pipeline quan sát thường có các bước:

1. **Instrumentation**: ứng dụng, thư viện hoặc hệ điều hành tạo dữ liệu quan sát.
2. **Thu thập**: agent hoặc collector nhận dữ liệu từ tiến trình và máy chủ.
3. **Xử lý**: chuẩn hóa thuộc tính, lọc, gắn metadata, lấy mẫu hoặc loại bỏ dữ liệu không cần thiết.
4. **Xuất dữ liệu**: gửi tới hệ thống lưu trữ và truy vấn phù hợp.
5. **Phân tích và cảnh báo**: dashboard, truy vấn, cảnh báo và công cụ điều tra sử dụng dữ liệu.

~~~mermaid
flowchart LR
    A["Ứng dụng và hệ điều hành"] --> B["Instrumentation"]
    B --> C["Agent / Collector"]
    C --> D["Chuẩn hóa, lọc, lấy mẫu"]
    D --> E1["Kho log"]
    D --> E2["Kho metric"]
    D --> E3["Kho trace"]
    E1 --> F["Truy vấn và điều tra"]
    E2 --> F
    E3 --> F
    F --> G["Dashboard và cảnh báo"]
~~~

OpenTelemetry là một bộ tiêu chuẩn và công cụ mã nguồn mở phổ biến để tạo, thu thập và xuất telemetry. Nó cung cấp API, SDK, quy ước ngữ nghĩa và Collector cho log, metric và trace. OpenTelemetry không phải là một backend lưu trữ duy nhất; dữ liệu có thể được xuất tới nhiều hệ thống phân tích khác nhau.

Khi thiết kế pipeline, cần cân nhắc độ tin cậy của đường truyền telemetry, bộ đệm khi mất kết nối, giới hạn tài nguyên, chi phí lưu trữ, quyền truy cập và chính sách giữ dữ liệu. Hệ thống quan sát cũng tiêu thụ CPU, bộ nhớ, băng thông và dung lượng đĩa; nếu thu thập quá mức, nó có thể làm tăng tải cho chính hệ thống cần quan sát.

## 9. Instrumentation và chất lượng dữ liệu

**Instrumentation** là việc thêm khả năng phát telemetry vào ứng dụng hoặc hệ thống. Có thể dùng instrumentation thủ công trong mã nguồn, thư viện tự động hoặc agent tích hợp ở runtime.

Ví dụ, một HTTP server có thể tạo metric đếm yêu cầu và histogram độ trễ; middleware tạo span cho mỗi request; phần xử lý lỗi ghi log có cấu trúc với trace ID. Các thư viện client cho cơ sở dữ liệu và HTTP có thể tạo span cho lời gọi phụ thuộc.

Instrumentation tốt cần thống nhất tên và ngữ nghĩa. Nếu một dịch vụ ghi `status=500`, dịch vụ khác ghi `result=server_error`, còn dịch vụ thứ ba ghi `failed=true`, việc so sánh và truy vấn xuyên hệ thống sẽ khó hơn. Các semantic conventions giúp đặt tên thuộc tính nhất quán giữa các thư viện và dịch vụ.

Không phải mọi thao tác đều cần một span hoặc một dòng log riêng. Cần chọn ranh giới có giá trị điều tra: nhận yêu cầu, gọi dịch vụ phụ thuộc, truy vấn dữ liệu, gửi message và các bước có khả năng tạo độ trễ hoặc lỗi đáng kể.

## 10. Sampling và đánh đổi về chi phí

Một dịch vụ có thể nhận hàng triệu yêu cầu mỗi phút. Lưu toàn bộ trace, đặc biệt các span chi tiết, có thể tốn nhiều tài nguyên. **Sampling** (lấy mẫu) chọn một phần dữ liệu để lưu hoặc xuất.

Một số cách lấy mẫu:

- **Head-based sampling** quyết định sớm ở đầu trace, thường dựa trên tỷ lệ hoặc quy tắc. Cách này tiết kiệm tài nguyên nhưng có thể bỏ qua một trace lỗi nếu quyết định lấy mẫu đã được đưa ra trước khi biết kết quả.
- **Tail-based sampling** quyết định sau khi collector đã nhận đủ các span của trace hoặc hết thời gian chờ, ví dụ ưu tiên giữ trace có lỗi hoặc độ trễ cao. Cách này cần collector giữ trạng thái và bộ đệm để chờ quyết định, nên tốn tài nguyên hơn.
- **Sampling theo quy tắc** có thể ưu tiên một số dịch vụ, loại thao tác hoặc nhóm yêu cầu nhất định.

Lấy mẫu làm giảm khả năng nhìn thấy từng yêu cầu. Vì vậy, metric vẫn cần ghi nhận tổng thể để phản ánh tỷ lệ lỗi và độ trễ, kể cả khi chỉ một phần trace được giữ lại. Nếu chỉ dựa vào số trace đã lấy mẫu để tính tỷ lệ lỗi, kết quả có thể sai lệch tùy chính sách lấy mẫu.

## 11. Quy trình điều tra một sự cố

Một quy trình thực tế thường bắt đầu từ triệu chứng, sau đó chọn dữ liệu phù hợp để thu hẹp phạm vi:

1. **Xác định triệu chứng và khoảng thời gian**: người dùng thấy chậm, yêu cầu lỗi hay dịch vụ không phản hồi?
2. **Xem metric tổng quan**: latency, traffic, errors và saturation có thay đổi cùng thời điểm không?
3. **Khoanh vùng**: lỗi chỉ xảy ra ở một vùng, một phiên bản, một endpoint hay tất cả máy chủ?
4. **Mở trace đại diện**: xem các span để tìm thành phần có thời lượng bất thường hoặc trả trạng thái lỗi.
5. **Tra log liên quan**: dùng trace ID, request ID, thời điểm và service name để tìm thông điệp cụ thể.
6. **Đối chiếu tài nguyên và thay đổi triển khai**: kiểm tra CPU, bộ nhớ, đĩa, mạng, hàng đợi và lịch sử release.
7. **Kiểm chứng giả thuyết**: tìm thêm bằng chứng độc lập hoặc so sánh với khoảng thời gian bình thường trước khi kết luận.

Ví dụ: dashboard cho thấy tỷ lệ lỗi của `catalog-api` tăng sau một lần triển khai. Metric theo phiên bản cho thấy chỉ các instance phiên bản mới bị ảnh hưởng. Trace của yêu cầu lỗi chỉ ra thời gian chờ tăng ở span gọi cơ sở dữ liệu. Log ứng dụng ghi lỗi hết thời gian chờ lấy kết nối từ pool. Kết hợp các dữ liệu này giúp thu hẹp nguyên nhân về cấu hình hoặc mức sử dụng connection pool của phiên bản mới.

Kết luận điều tra nên phân biệt điều đã quan sát, giả thuyết và nguyên nhân đã được kiểm chứng. Một trace chậm ở database span cho biết thời gian được quan sát tại bước đó; nó chưa tự chứng minh database là nguyên nhân gốc, vì độ trễ có thể đến từ mạng, hàng đợi kết nối, khóa hoặc hệ thống lưu trữ.

## 12. Các sai lầm thường gặp

| Sai lầm | Hệ quả | Cách cải thiện |
|---|---|---|
| Dùng log để tính mọi xu hướng | Khó tổng hợp và tốn chi phí truy vấn | Dùng metric cho số liệu tổng hợp theo thời gian |
| Chỉ xem trung bình độ trễ | Che khuất nhóm yêu cầu chậm | Theo dõi histogram và các phân vị phù hợp |
| Đưa user ID hoặc trace ID vào label metric | Cardinality tăng mạnh | Đưa định danh từng yêu cầu vào log/trace |
| Không truyền trace context qua dịch vụ | Trace bị tách đoạn | Chuẩn hóa context propagation ở HTTP và message |
| Ghi log thiếu thời gian và nguồn phát | Khó sắp xếp và khoanh vùng sự kiện | Dùng timestamp, service name và metadata nhất quán |
| Lưu toàn bộ telemetry vô thời hạn | Chi phí và rủi ro dữ liệu tăng | Thiết lập retention, sampling và quyền truy cập |
| Xem trace là bằng chứng đầy đủ tuyệt đối | Có thể bỏ qua span bị sampling hoặc chưa instrument | Đối chiếu log, metric và kiểm tra độ bao phủ instrumentation |
| Đưa dữ liệu bí mật vào telemetry | Rò rỉ thông tin qua hệ thống quan sát | Lọc, che hoặc loại bỏ dữ liệu nhạy cảm trước khi xuất |

## 13. Tự kiểm tra

1. Log, metric và trace khác nhau thế nào về đơn vị dữ liệu và loại câu hỏi chúng trả lời tốt nhất?
2. Vì sao counter thường được phân tích bằng tốc độ tăng, còn gauge thường được đọc như trạng thái hiện tại?
3. p95 có thể cho biết điều gì mà giá trị trung bình không thể hiện rõ?
4. Một trace gồm những thành phần nào? Trace ID và span ID có vai trò gì?
5. Vì sao trace ID thường không phù hợp làm label của metric?
6. Head-based sampling và tail-based sampling khác nhau ở thời điểm đưa ra quyết định như thế nào?
7. Khi metric cho thấy độ trễ tăng, ta nên kết hợp trace và log ra sao để điều tra?

**Gợi ý trả lời:** Log ghi sự kiện, metric đo đại lượng theo thời gian, trace mô tả hành trình yêu cầu; counter là số tích lũy nên tốc độ tăng thể hiện hoạt động trong một khoảng, còn gauge mô tả trạng thái có thể tăng giảm; p95 cho thấy phần đuôi độ trễ; trace gồm các span có quan hệ và thời gian, trace ID nhận diện hành trình còn span ID nhận diện từng thao tác; trace ID có cardinality rất cao; head-based quyết định sớm còn tail-based quyết định sau khi quan sát trace; metric khoanh vùng xu hướng, trace xác định bước chậm và log bổ sung sự kiện/lỗi cụ thể.

## 14. Kết luận

Log, metric và trace là ba loại bằng chứng cốt lõi để hiểu hoạt động của hệ thống. Log cho biết sự kiện cụ thể đã được ghi nhận; metric cho thấy mức độ và xu hướng theo thời gian; trace mô tả đường đi cùng thời lượng của một yêu cầu qua các thành phần. Khi instrumentation nhất quán, context được truyền đúng và dữ liệu được liên kết bằng các định danh phù hợp, người vận hành có thể đi từ một cảnh báo tổng quan đến nguyên nhân có căn cứ. Chọn đúng loại bằng chứng cho từng câu hỏi giúp điều tra nhanh hơn, giảm dữ liệu thừa và giữ cho hệ thống quan sát hữu ích trong vận hành dài hạn.
