# Sắp xếp, thu hẹp tìm kiếm và lựa chọn trace đáng điều tra

Trong module **OBSERVABILITY_TRACING_TOOLING_JAEGER**, bài học này hướng dẫn cách tìm đúng trace trong Jaeger v2 khi hệ thống có nhiều dịch vụ và lượng request lớn. Jaeger v2 tiếp nhận trace qua OpenTelemetry/OTLP, xử lý dữ liệu qua pipeline Collector, lưu trữ và cung cấp giao diện truy vấn. Khi có hàng nghìn hoặc hàng triệu trace, việc tìm kiếm hiệu quả đòi hỏi biết cách chọn service, operation, khoảng thời gian, duration và tags, sau đó sắp xếp kết quả để ưu tiên trace có giá trị điều tra.

Mục tiêu không chỉ là tìm một trace theo mã định danh. Người vận hành cần bắt đầu từ dấu hiệu quan sát được, thu hẹp tập kết quả theo từng điều kiện, nhận ra trace bất thường trong danh sách và mở đúng trace để phân tích cây span, timeline, lỗi và quan hệ dịch vụ. Bài viết sử dụng một tình huống API thanh toán chậm để minh họa quy trình tìm kiếm có hệ thống.

## 1. Hiểu dữ liệu dùng để tìm trace

Jaeger lưu và truy vấn trace được tạo từ các span. Mỗi span có tên thao tác, thời gian bắt đầu, thời lượng, kind, trạng thái, thuộc tính và quan hệ với span khác. Một trace có thể chứa span từ nhiều service.

Các trường thường dùng để thu hẹp tìm kiếm:

| Trường | Ý nghĩa | Cách sử dụng |
|---|---|---|
| Service | Tên dịch vụ phát ra span | Bắt đầu từ service đang có dấu hiệu bất thường |
| Operation | Tên thao tác của span | Tập trung vào endpoint hoặc nghiệp vụ cụ thể |
| Time range / Lookback | Khoảng thời gian cần truy vấn | Giới hạn vào lúc sự cố xảy ra |
| Min duration | Thời lượng tối thiểu của trace | Tìm trace chậm hơn ngưỡng quan tâm |
| Max duration | Thời lượng tối đa của trace | Loại các trace dài hơn một giới hạn nếu cần phân tích một nhóm khác |
| Tags | Thuộc tính dạng key-value trên span | Lọc theo trạng thái HTTP, lỗi, vùng triển khai hoặc đặc điểm nghiệp vụ |
| Result limit | Số trace tối đa trả về | Giảm lượng kết quả cần xem và kiểm soát truy vấn |

Tên service thường đến từ resource attribute **service.name**. Tên operation thường tương ứng với tên span. Tags có thể là thuộc tính chuẩn OpenTelemetry hoặc thuộc tính riêng của ứng dụng. Ví dụ, một trace có thể có span HTTP với thuộc tính trạng thái response, span database có thuộc tính hệ quản trị và operation, hoặc span nghiệp vụ có thuộc tính kết quả thanh toán.

Hãy dùng những thuộc tính có giá trị ổn định và được ghi nhất quán. Nếu một service không phát ra thuộc tính cần lọc, Jaeger không thể dùng thuộc tính đó để tìm trace. Tương tự, service name hoặc operation name không nhất quán giữa các phiên bản ứng dụng có thể làm truy vấn bị chia thành nhiều nhóm.

## 2. Bắt đầu từ service và thời điểm sự cố

Trong Jaeger UI, mở trang Search và chọn service liên quan trước. Nếu sự cố được phát hiện ở API gateway hoặc service tiếp nhận request, hãy bắt đầu từ service đó vì span server thường đại diện cho điểm vào của hành trình. Nếu cảnh báo chỉ rõ một service downstream, có thể tìm trực tiếp service đó để rút ngắn phạm vi.

Tiếp theo, chọn khoảng thời gian bao quanh sự cố. Hãy dùng múi giờ và thời điểm thống nhất với hệ thống log, dashboard và lịch triển khai. Nếu biết thời điểm bắt đầu, đặt cửa sổ đủ rộng để bao gồm thời gian trước và sau sự cố; nếu chỉ biết khoảng gần đúng, bắt đầu bằng lookback ngắn rồi mở rộng dần.

Ví dụ:

- Sự cố được báo lúc 14:32.
- Chọn service **checkout-api**.
- Chọn khoảng thời gian từ 14:25 đến 14:40.
- Chưa đặt operation hoặc tags ở lượt đầu.
- Quan sát số trace trả về và phân bố thời lượng.

Không nên bắt đầu với quá nhiều bộ lọc cùng lúc. Nếu kết quả rỗng, sẽ khó biết điều kiện nào đã loại trace cần tìm. Tạo truy vấn cơ sở bằng service và thời gian trước, sau đó thêm từng điều kiện để xác định tập trace thay đổi ra sao.

## 3. Thu hẹp bằng operation và tags

Sau khi có tập trace ban đầu, chọn operation phù hợp với hành vi đang điều tra. Ví dụ, nếu service có nhiều endpoint, có thể tập trung vào thao tác xử lý thanh toán thay vì tất cả request của service.

Tags giúp lọc sâu hơn. Một số ví dụ thuộc tính có thể xuất hiện tùy instrumentation và phiên bản semantic conventions:

| Nhóm | Ví dụ thuộc tính | Mục đích |
|---|---|---|
| HTTP | **http.response.status_code** | Tập trung vào response lỗi |
| HTTP | **http.request.method** | Phân biệt GET, POST hoặc phương thức khác |
| RPC | **rpc.system**, **rpc.method** | Tìm lời gọi RPC cụ thể |
| Database | **db.system**, **db.operation.name** | Tập trung vào thao tác database |
| Ứng dụng | **app.payment.result** | Lọc theo kết quả nghiệp vụ đã chuẩn hóa |
| Triển khai | **deployment.environment.name** | Thu hẹp vào môi trường hoặc vùng triển khai nếu được phát ra |

Tên thuộc tính thực tế phụ thuộc thư viện instrument, phiên bản OpenTelemetry và cấu hình ứng dụng. Hãy mở một span mẫu để xem đúng tên và kiểu dữ liệu đang được lưu, sau đó dùng chính các key đó trong truy vấn. Không giả định mọi phiên bản đều dùng cùng tên thuộc tính.

Ví dụ điều tra lỗi thanh toán:

1. Chọn service **checkout-api**.
2. Chọn operation xử lý yêu cầu thanh toán.
3. Giới hạn thời gian vào cửa sổ sự cố.
4. Thêm điều kiện trạng thái HTTP lỗi nếu span có thuộc tính phù hợp.
5. Nếu vẫn có quá nhiều kết quả, thu hẹp theo vùng triển khai hoặc loại giao dịch đã chuẩn hóa.

Một tag dạng chuỗi có thể được lưu dưới dạng boolean, số hoặc chuỗi. Giá trị truy vấn phải phù hợp với kiểu và cách biểu diễn trong span. Nếu key không tồn tại hoặc giá trị bị ghi không nhất quán, bộ lọc có thể trả về ít kết quả hơn dự kiến.

Không nên thêm ID người dùng, email, token hoặc dữ liệu cá nhân vào tags chỉ để tiện tìm kiếm. Với mã giao dịch cần điều tra, chỉ dùng thuộc tính đã được phê duyệt theo chính sách dữ liệu và quyền truy cập. Ưu tiên các nhãn có tập giá trị hữu hạn như kết quả, loại thao tác hoặc vùng triển khai.

## 4. Dùng duration để tìm trace chậm

Thời lượng trace giúp tìm các request vượt ngưỡng SLO hoặc khác biệt rõ rệt so với mức bình thường. Trong Jaeger UI, dùng Min Duration để loại các trace ngắn và tập trung vào trace đủ chậm. Max Duration có thể giúp tạo một nhóm thời lượng cụ thể, ví dụ tìm các trace từ 500 ms đến 3 giây để so sánh với nhóm chậm hơn.

Ví dụ:

| Điều kiện | Giá trị minh họa |
|---|---:|
| Min Duration | 800 ms |
| Max Duration | 5 s |
| Time range | 14:25–14:40 |
| Service | checkout-api |
| Operation | checkout.submit |

Đây chỉ là ngưỡng ví dụ. Hãy dùng SLO, percentile latency hoặc baseline của dịch vụ để chọn giá trị phù hợp. Một endpoint vốn mất vài giây có thể không bất thường, trong khi một endpoint thường hoàn tất trong vài chục mili giây có thể đáng điều tra ngay khi tăng lên vài trăm mili giây.

Cần phân biệt duration của trace với duration của một span cụ thể. Duration trace thường phản ánh khoảng thời gian từ span sớm nhất tới span muộn nhất trong trace, còn một span con có thời lượng riêng. Trace có thể kéo dài do chờ queue hoặc do các nhánh bất đồng bộ, dù từng span xử lý riêng lẻ không quá dài.

Khi mở trace, hãy xác định span nào chiếm thời gian lớn nhất và span nào nằm trên đường găng. Một span có thời lượng dài chưa chắc là nguyên nhân gốc: nó có thể đang chờ downstream, khóa, retry hoặc phản hồi từ hệ thống bên ngoài.

## 5. Sắp xếp và ưu tiên kết quả tìm kiếm

Danh sách kết quả thường hiển thị thông tin như thời điểm bắt đầu, duration, số span và các service tham gia. Tên cột và khả năng sắp xếp có thể khác theo phiên bản Jaeger UI hoặc bản phân phối Jaeger v2. Nếu giao diện có điều khiển sắp xếp ở tiêu đề cột, hãy dùng trường phù hợp với câu hỏi điều tra. Nếu không có điều khiển đó, hãy thu hẹp thời gian và duration trước, rồi so sánh metadata của các kết quả được trả về.

Có ba cách ưu tiên phổ biến:

**Ưu tiên theo thời điểm**

Dùng khi cần tái dựng một sự cố vừa xảy ra. Tập trung vào trace trong cửa sổ thời gian ngay trước và sau thời điểm cảnh báo. Các trace mới nhất thường là nơi bắt đầu phù hợp để đối chiếu với log và deployment event.

**Ưu tiên theo duration**

Dùng khi cảnh báo liên quan latency. Tập trung vào trace dài nhất trong tập kết quả hoặc trace vượt ngưỡng SLO. So sánh trace dài với trace bình thường cùng service và operation để tìm span khác biệt.

**Ưu tiên theo lỗi và mức độ ảnh hưởng**

Dùng khi cần điều tra lỗi. Lọc theo trạng thái hoặc tag lỗi nếu dữ liệu đã được instrument, rồi xem trace có nhiều service tham gia, nhiều span lỗi hoặc có nhánh downstream bất thường. Một lỗi ở service đầu vào có thể chỉ là hậu quả của timeout từ service khác.

Không nên chọn trace chỉ vì nó có nhiều span hoặc thời lượng lớn nhất. Hãy kết hợp thời điểm, operation, trạng thái, số service và bối cảnh cảnh báo để chọn một số trace đại diện. Một trace bất thường đơn lẻ có thể là dữ liệu thử nghiệm, request bị hủy hoặc trường hợp hiếm không liên quan tới sự cố diện rộng.

## 6. Giới hạn kết quả và mở rộng truy vấn có kiểm soát

Result limit giới hạn số trace được trả về. Khi tập kết quả lớn, bắt đầu với một giới hạn vừa phải giúp giao diện dễ xem và giảm chi phí truy vấn. Tuy nhiên, kết quả bị giới hạn không đồng nghĩa toàn bộ trace phù hợp đã được trả về.

Nếu kết quả đạt đúng giới hạn nhưng vẫn cần tìm thêm, hãy chia truy vấn thành các cửa sổ thời gian nhỏ hơn. Có thể tách theo service, operation hoặc môi trường để kiểm tra từng nhóm. Khi so sánh hai giai đoạn, giữ nguyên các điều kiện khác và chỉ thay đổi thời gian để tránh so sánh hai tập dữ liệu khác nhau.

Một cách làm có kiểm soát:

1. Chạy truy vấn cơ sở với service và time range.
2. Ghi lại số kết quả và giới hạn đang dùng.
3. Thêm operation rồi ghi nhận thay đổi.
4. Thêm một tag có ý nghĩa rồi ghi nhận thay đổi.
5. Thêm Min Duration nếu đang điều tra latency.
6. Nếu kết quả chạm limit, chia time range thành các phần nhỏ hơn.
7. Mở một vài trace đại diện từ mỗi nhóm để xác minh giả thuyết.

Khi truy vấn rỗng, bỏ lần lượt điều kiện được thêm gần nhất. Kiểm tra service name, operation, tag key/value, kiểu dữ liệu và khoảng thời gian trước khi kết luận không có trace. Một khoảng thời gian sai múi giờ hoặc retention đã hết hạn cũng có thể khiến truy vấn không trả kết quả.

## 7. Truy vấn trace qua Jaeger Query API

Jaeger cung cấp API truy vấn để tìm trace bằng chương trình hoặc tích hợp vào công cụ vận hành. Với Jaeger v2, endpoint và khả năng truy vấn phụ thuộc cấu hình Query service và bản phân phối đang chạy. Khi API tương thích Jaeger được bật, có thể dùng endpoint tìm trace với các tham số như service, operation, tags, khoảng thời gian, duration và limit.

Một request minh họa:

~~~http
GET /api/traces?service=checkout-api&operation=checkout.submit&limit=20&minDuration=800ms
~~~

Có thể thêm tags và giới hạn thời gian theo tham số mà API của phiên bản triển khai hỗ trợ. Khi truyền tags dưới dạng JSON trong query string, cần URL-encode toàn bộ giá trị JSON để tránh ký tự đặc biệt bị diễn giải sai. Ví dụ về cấu trúc tags:

~~~json
{
  "http.response.status_code": "500",
  "app.payment.result": "declined"
}
~~~

Các tham số thời gian và định dạng duration phải tuân theo API của phiên bản Jaeger đang sử dụng. Hãy kiểm tra API endpoint và tài liệu đi kèm bản triển khai; không giả định một endpoint công khai hoặc cổng mặc định luôn được bật trong mọi cụm.

API phù hợp cho việc tự động hóa truy vấn, tạo báo cáo hoặc liên kết trace với hệ thống incident. Không nên gửi truy vấn quá rộng liên tục vào storage đang chịu tải cao. Dùng khoảng thời gian nhỏ, giới hạn kết quả, timeout và cơ chế kiểm soát tần suất cho các job tự động.

## 8. Chọn trace đáng điều tra

Sau khi lọc và sắp xếp, chọn trace có khả năng giải thích vấn đề. Một trace đáng xem thường có một hoặc nhiều dấu hiệu:

- Duration vượt rõ rệt so với baseline của cùng operation.
- Có span mang trạng thái lỗi hoặc event ghi nhận exception.
- Có khoảng chờ lớn giữa hai span liên tiếp.
- Một service downstream chiếm phần lớn thời gian của trace.
- Có retry hoặc nhiều lần gọi tới cùng dependency.
- Số service hoặc cấu trúc span khác thường so với request bình thường.
- Một nhánh bất đồng bộ không có span tiếp nối như dự kiến.

Khi mở trace, xem cây span và timeline. Cây span cho biết quan hệ cha-con; timeline giúp so sánh thời điểm và thời lượng giữa các nhánh. Đọc span gốc trước để hiểu request tổng thể, sau đó đi vào span con có duration lớn hoặc trạng thái lỗi.

Kiểm tra các thuộc tính và event trên span liên quan. Đối chiếu Trace ID với log ứng dụng nếu log đã tích hợp trace context. Nếu một span HTTP client chờ lâu, xem span server ở dịch vụ nhận; nếu span database chậm, kiểm tra operation và thuộc tính database; nếu khoảng trống xuất hiện giữa publish và consume, kiểm tra queue và context propagation.

Một trace không nhất thiết chứa nguyên nhân gốc. Nó cho thấy đường đi và thời gian được instrument. Nếu thành phần không phát span hoặc context bị đứt, cần đối chiếu với log, metric và dữ liệu broker để hoàn thiện bức tranh.

## 9. Ví dụ thực hành: tìm trace của API thanh toán chậm

Giả sử dashboard báo p95 latency của **checkout-api** tăng mạnh trong khoảng 14:25–14:40. Thực hiện truy vấn theo từng bước:

**Bước 1 — Tạo tập kết quả cơ sở**

- Service: **checkout-api**
- Time range: 14:25–14:40
- Operation: để trống ở lượt đầu
- Tags: để trống ở lượt đầu
- Duration: chưa giới hạn

Mục tiêu là xác nhận service có trace trong khoảng thời gian đó và hiểu quy mô kết quả.

**Bước 2 — Tập trung vào thao tác liên quan**

Chọn operation **checkout.submit**. Nếu số kết quả vẫn lớn, dùng Min Duration theo SLO hoặc ngưỡng latency đang cảnh báo, ví dụ 800 ms.

**Bước 3 — Chia nhóm theo kết quả**

Nếu span có thuộc tính kết quả hoặc trạng thái HTTP, lọc nhóm lỗi riêng. Giữ một nhóm trace thành công nhưng chậm để so sánh với nhóm lỗi. Điều này giúp nhận ra timeout, từ chối nghiệp vụ và lỗi hạ tầng có thể tạo ra các dấu hiệu khác nhau.

**Bước 4 — Sắp xếp và chọn mẫu đại diện**

Ưu tiên trace mới nhất quanh thời điểm cảnh báo và trace có duration cao. Chọn một trace lỗi, một trace thành công nhưng chậm và một trace bình thường làm baseline. Ghi lại Trace ID, thời điểm bắt đầu, duration, số span và service tham gia.

**Bước 5 — Mở trace và tìm span chi phối**

Giả sử trace chậm có các span:

~~~text
checkout.submit                 2.4 s
├── inventory.reserve           0.1 s
├── payment.authorize            2.1 s
│   └── HTTP POST /authorize     2.0 s
└── order.persist                0.08 s
~~~

Trong ví dụ, phần lớn thời gian nằm ở nhánh thanh toán. Mở span HTTP client và tìm span server tương ứng trong service thanh toán. Nếu span server mất nhiều thời gian, đi tiếp vào database hoặc provider span. Nếu không có span phía nhận, kiểm tra propagation, sampling và export trước khi kết luận dịch vụ không xử lý request.

**Bước 6 — So sánh với baseline**

Mở trace bình thường cùng operation, cùng service và khoảng thời gian gần đó. So sánh cấu trúc span, duration của từng nhánh, tags và service tham gia. Sự khác biệt lặp lại ở nhiều trace sẽ là bằng chứng tốt hơn một trace đơn lẻ.

## 10. Những giới hạn cần nhớ khi tìm kiếm

Sampling ảnh hưởng trực tiếp tới tập kết quả. Nếu SDK dùng head sampling, Jaeger chỉ nhận những trace được gửi từ nguồn. Nếu Collector dùng probabilistic sampler hoặc tail sampling, một số trace có thể bị loại theo policy. Vì vậy, không thấy trace không đồng nghĩa request không xảy ra.

Storage có thể áp dụng retention và giới hạn truy vấn. Trace cũ có thể đã hết hạn; query limit có thể làm kết quả không đầy đủ; backend có thể trả kết quả chậm hoặc lỗi khi tải cao. Khoảng thời gian tìm kiếm phải phù hợp với retention và đồng bộ thời gian của hệ thống.

Một số tag có cardinality cao hoặc dữ liệu không được chuẩn hóa sẽ làm truy vấn khó sử dụng và có thể gây chi phí lưu trữ. Hãy ưu tiên thuộc tính có tập giá trị ổn định. Không dùng trace search như hệ thống phân tích dữ liệu tùy ý; metrics thường phù hợp hơn để tổng hợp phân phối latency và tỷ lệ lỗi trên lưu lượng lớn.

Các service cần phát **service.name** nhất quán. Nếu tên service thay đổi giữa pod hoặc phiên bản, danh sách service và kết quả tìm kiếm có thể bị phân mảnh. Hãy dùng resource attributes để mô tả service và instance theo quy ước, đồng thời kiểm tra instrumentation khi service hoặc operation không xuất hiện như mong đợi.

## 11. Checklist tìm kiếm và lựa chọn trace

- [ ] Chọn đúng service dựa trên điểm phát hiện hoặc thành phần đang điều tra.
- [ ] Đặt time range phù hợp với thời điểm sự cố và múi giờ hệ thống.
- [ ] Bắt đầu với truy vấn cơ sở trước khi thêm nhiều bộ lọc.
- [ ] Chọn operation đúng với tên span thực tế.
- [ ] Dùng tag key/value đã được xác minh từ span mẫu.
- [ ] Chọn Min Duration và Max Duration dựa trên SLO hoặc baseline.
- [ ] Hiểu result limit và chia nhỏ khoảng thời gian khi kết quả chạm giới hạn.
- [ ] Ưu tiên trace theo thời điểm, duration, trạng thái lỗi và service tham gia.
- [ ] Mở trace để kiểm tra cây span, timeline, event và thuộc tính.
- [ ] So sánh trace bất thường với trace bình thường cùng operation.
- [ ] Đối chiếu Trace ID với log, metrics và dữ liệu downstream khi cần.
- [ ] Kiểm tra sampling, retention và trạng thái storage trước khi kết luận trace không tồn tại.

Tìm kiếm hiệu quả trong Jaeger v2 bắt đầu từ service và thời điểm, sau đó thu hẹp bằng operation, tags và duration. Sắp xếp kết quả theo câu hỏi điều tra giúp chọn trace đại diện; việc đọc cây span, timeline và thuộc tính sẽ biến trace đó thành bằng chứng để khoanh vùng service hoặc thao tác gây ra vấn đề.
