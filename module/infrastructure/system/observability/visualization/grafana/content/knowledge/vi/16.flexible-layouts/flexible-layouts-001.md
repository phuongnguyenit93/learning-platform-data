# Tổ chức panel theo nhóm câu hỏi và thứ tự điều tra

## 1. Mục tiêu: bố cục là một phần của quy trình điều tra

Trong module **OBSERVABILITY_VISUALIZATION_GRAFANA**, người học xây dựng dashboard Grafana để truy vấn và trực quan hóa **metrics, logs và traces** từ Prometheus, Loki, Tempo hoặc nguồn tương thích; sử dụng Explore, panels, variables, transformations, liên kết tín hiệu, phân quyền và provisioning để phân tích sự cố hệ thống. Ở chương **Bố cục linh hoạt**, mục tiêu không chỉ là kéo thả các panel cho vừa màn hình mà là **sắp thông tin theo câu hỏi người trực ca cần trả lời, theo thứ tự cần ra quyết định**.

Một dashboard chứa đủ CPU, RPS, p95, logs và traces vẫn có thể khó dùng nếu người xem phải tìm kiếm ngẫu nhiên giữa hàng chục biểu đồ để biết dịch vụ đang có sự cố hay không. Ngược lại, dashboard ít panel nhưng có cấu trúc rõ **triệu chứng → phạm vi ảnh hưởng → manh mối → kiểm chứng** thường giúp rút ngắn thời gian định hướng.

Sau bài học, bạn có thể:

1. Chuyển một kịch bản điều tra thành **cây câu hỏi**, thay vì liệt kê metrics theo thứ tự lấy được từ datasource.
2. Nhóm panel thành các lớp **nhận biết, định lượng ảnh hưởng, khoanh vùng, tìm nguyên nhân, đối chiếu log/trace, kiểm chứng phục hồi**.
3. Sử dụng **hàng (Rows), nhóm theo vị trí trên dashboard, kích thước panel, tiêu đề/mô tả, variables và data links** để dẫn luồng đọc mà không làm người dùng mất ngữ cảnh.
4. Phân biệt **dashboard tổng quan trực ca** với dashboard điều tra chuyên sâu, đồng thời giữ đường chuyển qua **Explore**.
5. Kiểm tra tính nhất quán của **time range, labels, đơn vị, mẫu số, độ mới dữ liệu** khi các panel nằm cạnh nhau.
6. Thực hành bố cục một dashboard Grafana cho tình huống lỗi 5xx và độ trễ checkout tăng, kiểm chứng trên màn hình lớn và nhỏ.

> Giao diện biên tập và cơ chế grid, Rows, panel links, data links, repeating panels hoặc trình bày trên thiết bị nhỏ có thể khác giữa phiên bản Grafana. Bài học dùng nguyên tắc bố cục và các chức năng phổ biến; hãy xác nhận thao tác cụ thể trên phiên Grafana đang sử dụng.

## 2. Bắt đầu từ câu hỏi, không bắt đầu từ loại biểu đồ

Hãy viết những điều người trực ca cần biết theo thứ tự. Với dịch vụ `checkout` trong môi trường `prod`, một luồng câu hỏi hợp lý:

| Thứ tự | Câu hỏi | Tín hiệu cần thiết | Quyết định hỗ trợ |
| --- | --- | --- | --- |
| 1 | **Có bất thường thật sự không?** | Error rate, latency, traffic, data freshness | Bắt đầu xử lý hay tiếp tục theo dõi? |
| 2 | **Ảnh hưởng lớn đến đâu?** | Số request lỗi, RPS, tuyến/region/user journey bị ảnh hưởng | Mức độ ưu tiên và phạm vi thông báo |
| 3 | **Bắt đầu khi nào, ở đâu?** | Time series theo service, route, cluster, version, region | Khoanh khoảng thời gian và đối tượng |
| 4 | **Sự cố liên quan tài nguyên hoặc dependency nào?** | CPU, memory, queue, connection pool, dependency latency | Tạo và kiểm chứng giả thuyết |
| 5 | **Có bằng chứng cụ thể nào?** | Logs Loki và trace Tempo tương quan với metrics | Tìm request/span/log điển hình |
| 6 | **Hệ thống đã phục hồi chưa?** | Error rate, latency, traffic, saturation và freshness sau can thiệp | Xác nhận khôi phục, tránh đóng sự cố sớm |

**Lưu ý:** đây là **thứ tự điều tra điển hình**, không phải quy trình cứng. Nếu đang có cảnh báo từ một dependency cụ thể, người vận hành có thể đi thẳng tới panel dependency; nếu phát hiện telemetry bị mất, cần xác nhận sức khỏe quan sát **trước khi** kết luận tình trạng dịch vụ.

Nguyên tắc bố cục: **câu hỏi thường gặp và cần ra quyết định sớm đặt ở vùng dễ nhìn; câu hỏi chi tiết hoặc tốn tài nguyên đặt sâu hơn và có đường liên kết rõ**.

## 3. Chuyển cây câu hỏi thành bố cục

Một luồng đọc thường bắt đầu từ **trên xuống dưới**, với các panel liên quan đặt **gần nhau**. Trong giao diện đọc trái sang phải, vị trí bên trái thường được chú ý trước; tuy nhiên, trên màn hình hẹp các panel có thể xếp lại, nên không dựa duy nhất vào tọa độ pixel.

```mermaid
flowchart TD
    A["1. Nhận biết: lỗi, latency, RPS, độ mới"]
    B["2. Ảnh hưởng: route, region, phiên bản, số request"]
    C["3. Khoanh vùng: khi nào, pod nào, dependency nào"]
    D["4. Bằng chứng: Loki logs và Tempo traces"]
    E["5. Xác minh: sau deploy/rollback, các SLI có hồi phục?"]
    A --> B
    B --> C
    C --> D
    D --> E
    B -. "Thiếu telemetry?" .-> F["Kiểm tra datasource / scrape / ingest"]
    F --> A
```

Có thể chia dashboard thành các khu vực:

- **Thanh điều khiển/ngữ cảnh:** tiêu đề, mô tả phạm vi, time picker, các variables như environment, cluster, service.
- **Hàng thứ nhất – Tình hình hiện tại:** panel tóm tắt error rate, p95 latency, request rate và dữ liệu mới nhất.
- **Hàng thứ hai – Diễn biến theo thời gian:** Time series giúp xác định lúc bắt đầu, thời lượng và quan hệ giữa lưu lượng–lỗi–độ trễ.
- **Hàng thứ ba – Phạm vi và phân rã:** Table/Bar theo route, region, instance, deploy version; có mẫu số và đơn vị.
- **Hàng thứ tư – Giả thuyết kỹ thuật:** saturation và phụ thuộc như queue, pool, CPU, memory, lỗi gateway.
- **Hàng thứ năm – Đi sâu bằng chứng:** các liên kết hoặc panel phù hợp để xem logs, traces; truy vấn nặng có thể để trong Explore/dashboard chuyên biệt.
- **Hàng thứ sáu – Xác minh và ghi chú:** chỉ số trước/sau can thiệp, liên kết runbook, dashboard nguồn hoặc quy trình escalation.

Không cần tạo sáu Rows cho mọi hệ thống. Với dashboard chỉ có sáu panel, nhóm bằng **vị trí và tiêu đề** là đủ; khi số lượng panel lớn, Rows có thể giúp quản lý độ dài và đóng/mở nhóm.

## 4. Nguyên tắc “một nhóm = một câu hỏi”

Một nhóm panel tốt có **tên câu hỏi rõ** và những phép đo hỗ trợ câu trả lời chung. Ví dụ:

| Nhóm | Tiêu đề có thể dùng | Nên có | Không nên trộn |
| --- | --- | --- | --- |
| **Nhận biết** | “Checkout có đang đáp ứng SLO?” | 5xx rate, latency, traffic, freshness | Hàng chục biểu đồ log thô |
| **Ảnh hưởng** | “Người dùng/route nào bị ảnh hưởng?” | Error count, tỷ lệ theo route, region, version | P95 toàn hệ thống không phân tách |
| **Khoanh vùng** | “Sự cố bắt đầu từ đâu?” | Time series theo pod/version, annotations deploy | Bảng tổng hợp không có timestamps |
| **Giả thuyết** | “Có tài nguyên/dependency bị nghẽn?” | Saturation, queue, dependency metrics | Mọi chỉ số hạ tầng không liên quan |
| **Bằng chứng** | “Request nào thể hiện lỗi?” | Loki logs, trace links, exemplars nếu có | Một tỷ lệ tính từ logs sampled rồi gọi SLI |
| **Phục hồi** | “Đã trở lại bình thường và đủ dữ liệu chưa?” | SLI, traffic, saturation, sample age | Chỉ một ô màu xanh hoặc chỉ số tổng cũ |

Đừng đặt hàng có tên chung chung `Metrics` chứa tất cả panel và hàng `Other` cho phần còn lại. Những tên đó nói **dữ liệu thuộc loại gì**, chứ không cho biết **người vận hành phải làm gì với nó**.

### 4.1. Đặt tên panel theo ý nghĩa, đơn vị và cửa sổ

So sánh:

| Tiêu đề mơ hồ | Tiêu đề rõ hơn |
| --- | --- |
| `Errors` | `Checkout 5xx rate (%) – 5m window` |
| `Requests` | `Checkout HTTP requests/s` |
| `P95` | `Checkout p95 duration (ms)` |
| `Top 10` | `Top 10 routes by 5xx count (selected range)` |
| `Data` | `Last successful metrics sample age (s)` |
| `Logs` | `Checkout timeout logs (selected range, Loki)` |

Cửa sổ `rate(...[5m])` và dashboard time range `Last 30 minutes` là **hai điều khác nhau**. Tiêu đề và mô tả cần tránh khiến người xem hiểu sai. Nếu panel là snapshot theo cửa sổ 5 phút cuối, ghi rõ; nếu là tổng trong khoảng được chọn, không gắn nhãn `requests/s` cho count.

## 5. Chọn loại visualization theo tác vụ của từng nhóm

Bố cục linh hoạt không đồng nghĩa dùng nhiều loại biểu đồ nhất có thể. Chọn loại theo **câu hỏi cụ thể**:

| Câu hỏi | Visualization gợi ý | Vì sao? | Điều phải kiểm tra |
| --- | --- | --- | --- |
| Error rate hiện tại bao nhiêu? | **Stat** + Time series kế bên | Nhìn nhanh một mức và diễn biến | Reducer, sample age, tỷ lệ có mẫu số |
| Error rate tăng lúc nào? | **Time series** | Nhìn biến động theo thời gian | Time range, step, gaps, giá trị 0 khác No data |
| Route nào ảnh hưởng nhiều nhất? | **Table** hoặc Bar chart | Xếp hạng có số lỗi và requests | Sort key, Top N, tỷ lệ tính đúng |
| Hạ tầng có bão hòa? | Time series/Stat theo loại tài nguyên | Thấy ngưỡng và xu hướng | CPU cores vs %, memory bytes, queue jobs |
| Log cụ thể nào liên quan? | **Explore Logs** hoặc panel Logs nếu phù hợp | Đọc nội dung, labels, timestamps | Không xem log lines bằng số request |
| Span nào chậm? | **Tempo trace view** qua liên kết | Xem dependency và thời gian span | Trace sampling, ID, khoảng thời gian |
| Nơi nào bị ảnh hưởng? | **Table + Geomap** khi có địa lý thật | So vùng và vị trí | Centroid, mẫu số, time range, privacy |

Một **Stat** đơn lẻ hiển thị `0% lỗi` không đủ chứng minh hệ thống khỏe nếu không còn traffic hay dữ liệu. Đặt **Traffic** và **Freshness** gần nhau khiến việc đối chiếu tự nhiên hơn.

### 5.1. Tránh bố cục “mỗi panel tự nói một ngôn ngữ”

Khi hai panel kề nhau đều đo latency, nên dùng cùng unit (ví dụ **ms**) nếu có thể. Khi so error rate theo route, chọn chung thang 0–100% hoặc nêu rõ mức tương ứng; không để một panel trả 0–1, panel khác trả 0–100 nhưng đều có tiêu đề `%`.

Dùng field overrides để định dạng trường riêng khi cần, nhưng **overrides không sửa công thức hoặc mẫu số**. Những panel có cùng nhãn `Error rate` phải có định nghĩa tử/mẫu tương thích nếu người dùng được khuyến khích so sánh trực tiếp.

## 6. Vùng nhìn đầu tiên: ưu tiên tín hiệu tối thiểu nhưng đủ

Giả sử ca trực có một màn hình trong phòng vận hành. Người trực cần biết ngay **“Có vấn đề nào đang xảy ra và ảnh hưởng mức nào?”**. Một lựa chọn thiết kế hợp lý là bốn panel đầu:

| Vị trí đề xuất | Panel | Mục tiêu |
| --- | --- | --- |
| Trên cùng, dễ thấy | **5xx error rate (%)** | Phát hiện tỷ lệ phản hồi lỗi |
| Cùng nhóm | **p95 latency (ms)** | Nhìn mức suy giảm độ trễ |
| Cùng nhóm | **HTTP requests/s** | Kiểm tra lưu lượng và mẫu số |
| Cùng nhóm | **Metrics sample age (s)** hoặc indicator telemetry | Không nhầm missing data là hệ thống khỏe |

Không có nghĩa phải đặt cả bốn Stat thành những khối lớn không có lịch sử. Một **Stat với sparkline** hoặc một hàng Stat ngắn phía trên **Time series chi tiết** có thể cân bằng giữa nhìn nhanh và hiểu xu hướng, tùy chức năng phiên bản Grafana.

**Tránh “tường ô xanh”** gồm nhiều Stat dễ khiến người dùng có cảm giác hệ thống an toàn. Một số có thể cũ, bị làm tròn, tính từ mẫu số 0 hoặc query thành công nhưng không có dữ liệu. Nhóm nhận biết nên có **ít nhất một cách kiểm tra freshness hoặc khả năng quan sát**.

## 7. Nhóm Time series để so sánh quan hệ, không chỉ xếp cạnh nhau

Các panel gần nhau khuyến khích người xem liên hệ biến động. Với sự cố 5xx, ba tín hiệu hỗ trợ tốt:

1. **Requests/s** – lưu lượng có tăng/giảm đột biến không?
2. **5xx error rate (%)** – xác suất response lỗi theo thời gian có tăng không?
3. **p95 latency (ms)** – độ trễ có tăng trước, cùng lúc hay sau tỷ lệ lỗi?

Hãy dùng **cùng time range, timezone và nhãn `environment`, `service`** khi mục tiêu là so quan hệ. Nếu một panel dùng time override `Last 24h` còn panel kế bên là `Last 15m`, đặt nhãn khác biệt và không so trục X như cùng thời gian.

### 7.1. Tách khối lượng và tỷ lệ

Ví dụ ở thời điểm A có 1.000 requests/s và 1% lỗi; thời điểm B có 100 requests/s và 5% lỗi. B có tỷ lệ cao hơn, nhưng **lỗi tuyệt đối mỗi giây** lần lượt là 10 và 5. Người trực cần biết đang ưu tiên **tỷ lệ vi phạm SLO** hay **số lượng giao dịch lỗi**.

Bố cục nên đặt **error rate gần traffic**; một Table theo route có thể thêm **total requests** cùng **5xx count** để người xem hiểu mẫu số. Không đặt một panel tỷ lệ lỗi ở đầu dashboard và giấu traffic ở cuối trang.

### 7.2. Tính nhất quán không đồng nghĩa dùng chung mọi trục Y

RPS, % và ms là các đại lượng khác đơn vị; không stack chúng hoặc gộp trên một trục Y chỉ để tiết kiệm không gian. Có thể đặt ba Time series ở cùng hàng hoặc chia hai hàng, nhưng **mỗi panel phải có trục/đơn vị rõ**.

Đồng thời, biểu đồ p95 của hai service **không được cộng** như một đại lượng tổng. Khi cần p95 toàn hệ thống, phải tính từ phân phối/histogram hoặc nguồn phù hợp; không lấy trung bình hai p95 rồi đặt trong nhóm “Global latency”.

## 8. Nhóm “Phạm vi ảnh hưởng”: bảng xếp hạng cần mẫu số

Sau khi đã biết có bất thường, câu hỏi tiếp theo là **“Ai hoặc thành phần nào bị ảnh hưởng?”**. Một Table có thể hiển thị:

| route | Requests (30m) | 5xx (30m) | 5xx rate (%) | Gợi ý hành động |
| --- | ---: | ---: | ---: | --- |
| `/checkout` | 20.000 | 800 | 4,0 | Kiểm tra hành trình thanh toán |
| `/payment` | 5.000 | 500 | 10,0 | Ưu tiên khi SLO/criticality cao |
| `/catalog` | 100.000 | 200 | 0,2 | Nhiều traffic nhưng tỷ lệ thấp |

Dữ liệu minh họa, không phải trạng thái hệ thống thật. **Sort theo số lỗi** sẽ cho `/checkout` đứng đầu; **sort theo tỷ lệ** sẽ cho `/payment` đứng đầu. Không gọi chung là `Worst routes` mà không ghi rõ tiêu chí.

Nhóm này nên có:

- Cột **tử số + mẫu số**, không chỉ phần trăm.
- Time range và scope **cùng môi trường/service** với nhóm đầu.
- Cột `route`/`region`/`version` có data link đến trang chi tiết.
- Cờ dữ liệu quá ít mẫu, mất telemetry hoặc mẫu số bằng 0.
- Giới hạn **Top N có nhãn rõ**: nếu query là Top 10 theo count, người xem bấm sort theo tỷ lệ trên mười hàng đó **không** tự tạo Top 10 theo tỷ lệ trên toàn bộ routes.

### 8.1. Lặp panel theo region hay để Table?

Nếu có 50 regions, tạo 50 panel riêng dễ thành dashboard không đọc nổi. Một Table hoặc Bar hiển thị Top N rồi **drilldown một region** thường tốt hơn. Repeating panels/Rows có thể thích hợp khi số nhóm nhỏ, tương đối cố định và bạn thật sự cần so sánh song song; với số nhóm lớn và thay đổi liên tục, ưu tiên query/variable và danh sách có điều kiện.

## 9. Nhóm “Giả thuyết”: sắp theo quan hệ nhân quả có thể kiểm chứng

Khi thấy lỗi và latency tăng, các panel tài nguyên giúp tạo giả thuyết:

| Giả thuyết | Tín hiệu hỗ trợ | Câu hỏi xác minh |
| --- | --- | --- |
| CPU hoặc memory pressure | CPU usage theo core/quota, memory working set, restart | Tăng trước lỗi hay chỉ là hệ quả? |
| Queue backlog | Queue depth, enqueue/dequeue rate, age of oldest item | Queue tăng và throughput xử lý có giảm không? |
| Database connection pool cạn | Active/idle/pending connections, timeout/error logs | Chờ connection tăng cùng request latency? |
| Một deploy gây hồi quy | Error rate/latency phân nhóm theo version, deploy annotation | Chỉ phiên bản mới bị ảnh hưởng? |
| Dependency bên ngoài chậm | Upstream request latency, timeout, circuit breaker | Span/log tương quan có cùng dependency? |
| Observability pipeline có vấn đề | Scrape targets, sample age, dropped logs, ingest lag | Dữ liệu có thực sự đại diện cho trạng thái hiện tại? |

Không cần bày mọi metric infrastructure ở ngay hàng đầu. Hãy nhóm theo các **nguyên nhân hợp lý nhất** của hệ thống, có thể dùng Rows gấp lại cho các nhóm ít dùng. **Không suy quan hệ nhân quả chỉ từ hai đường có cùng thời điểm tăng**; dùng logs, traces và thay đổi deploy để kiểm tra.

### 9.1. Đặt panel manh mối gần panel kết quả

Ví dụ đặt `DB pool pending` bên cạnh `checkout p95 latency` trong một row “Dependency / saturation”. Nếu backlog tăng trước p95, người xem thấy một manh mối. Nếu chúng ở hai dashboard không có link, sự tương quan dễ bị bỏ qua.

Tuy vậy, **gần nhau chỉ giúp điều tra**, không làm hai phép đo trở nên có quan hệ nhân quả. Ghi giả thuyết và kiểm tra với span/timeout logs.

## 10. Nhóm “Bằng chứng”: metrics → logs → traces

Grafana giúp đi từ **tín hiệu tổng hợp** tới **sự kiện cụ thể**, nhưng ba loại telemetry trả lời câu hỏi khác nhau.

```mermaid
flowchart TD
    A["Dashboard metrics: 5xx và p95 tăng"]
    B["Chọn route/service, khoảng thời gian, environment"]
    C["Explore Loki: log liên quan, timestamp, trace ID"]
    D["Tempo: một trace có spans và dependency"]
    E["Đối chiếu nguyên nhân với metrics/sự kiện deploy"]
    A --> B
    B --> C
    C --> D
    D --> E
    B -. "Có exemplar/trace link?" .-> D
```

Một luồng cụ thể:

1. Nhấp vào vùng tăng của Time series hoặc vào một hàng `route=/payment` nếu visualization và data link hỗ trợ.
2. Mở **Explore Loki** với time range tương đương, labels `service`/`environment`/`route` được phép và thực sự tồn tại.
3. Đọc log lỗi, timestamp, thông điệp và trace ID nếu được instrument; **số dòng log không mặc nhiên bằng số request lỗi**.
4. Dùng trace ID/derived field hoặc liên kết được cấu hình để mở **Tempo**; xem spans, duration và dependency chậm. Một trace không được tìm thấy có thể do **sampling, retention, ingest lag hoặc filter**.
5. Trở lại metrics để xác minh giả thuyết trên **tập request đủ rộng**, không suy toàn hệ thống từ một log hoặc một trace điển hình.

**Lựa chọn bố cục:** thay vì nhúng một panel Logs/Trace search nặng chạy auto-refresh cùng mọi panel tổng quan, có thể đặt **link “Explore related logs” / “Open trace”** trong bảng/tooltip hoặc row “Bằng chứng”. Điều này giảm nhiễu và giúp chỉ chạy truy vấn sâu khi cần; hiệu quả thực phụ thuộc query, cache và cách Grafana triển khai.

## 11. Thao tác bố cục trong Grafana: grid, Resize, Move và Rows

Ở chế độ **Edit dashboard** (khi được cấp quyền), Grafana thường cho **di chuyển và thay đổi kích thước panel** trên bố cục dạng lưới. Một số phiên bản có chế độ bố cục mới hoặc cách quản lý Rows khác. Thực hiện theo chức năng thực tế có sẵn thay vì giả định số cột hay điểm breakpoint cố định.

### 11.1. Nhóm bằng vị trí

- Đặt những panel cùng câu hỏi **cạnh nhau** với tiêu đề thống nhất.
- Để panel cần đọc chi tiết như Table/Logs **đủ rộng và cao**; không ép thành khối nhỏ vì muốn đủ số lượng.
- Tránh để **Stat quan trọng quá nhỏ**, khiến tiêu đề, đơn vị hoặc trạng thái No data bị cắt.
- Phân biệt **tổng quan** với **điều tra sâu** bằng tiêu đề hàng và khoảng cách, không chỉ bằng màu.
- Kiểm tra trong chế độ View sau khi di chuyển: thứ tự mà người dùng nhìn thấy có thể khác cảm nhận khi đang chỉnh sửa.

### 11.2. Nhóm bằng Rows

Khi dashboard dài, một **Row** (nếu phiên bản hỗ trợ) tạo một nhóm panel có thể **mở/gấp**. Ví dụ:

```text
[ Tình hình hiện tại ]
  5xx rate  |  p95  |  RPS  |  sample age

[ Diễn biến theo thời gian ]
  RPS timeline  |  Error-rate timeline
  p95 timeline  |  Queue / dependency timeline

[ Phạm vi ảnh hưởng ]
  Top routes by 5xx count  |  Errors by region/version

[ Manh mối kỹ thuật ]  (có thể gấp)
  DB pool  |  Queue depth  |  CPU/restarts

[ Bằng chứng và drilldown ]  (có thể gấp)
  Data links to Loki/Tempo | Runbook links
```

Rows giúp **giảm độ dài khi xem**, nhưng không tự giải quyết chất lượng thông tin: một Row chứa 30 panel và tên `Other` vẫn khó điều tra.

### 11.3. Khi nào nên gấp Row?

- **Nhóm không cần thường trực**, chẳng hạn chi tiết memory, node internals, logging nâng cao, có thể gấp.
- **Nhóm nhận biết** và các SLI quan trọng thường nên ở vị trí dễ thấy ngay sau khi mở dashboard.
- Một số phiên bản/thiết lập có thể tác động cách query của panels trong row gấp; **không mặc định** rằng gấp Row luôn tiết kiệm toàn bộ chi phí query. Hãy đo request/query behavior thực khi cần tối ưu.
- Nếu người dùng chỉ xem trên màn hình nhỏ, có thể nên **tách dashboard** hơn là để họ mở nhiều Rows liên tiếp.

## 12. Dashboard tổng quan và dashboard chuyên sâu: không nhồi tất cả vào một trang

Khi một dashboard phải vừa trực ca vừa điều tra sâu, nó thường trở nên nặng và rối. Hãy xét hai tầng:

| Tầng | Đối tượng sử dụng | Nội dung chính | Cách điều hướng |
| --- | --- | --- | --- |
| **Tổng quan dịch vụ** | Người trực ca, SRE, nhóm vận hành | Error rate, latency, RPS, data freshness, top affected routes | Links tới dashboard theo service/region và Explore |
| **Chi tiết điều tra** | Người đang xử lý incident | Dependency, pod/version, logs, traces, query chi tiết | Trở lại tổng quan với cùng time range/variables |

Hai dashboard cần **chung định nghĩa metrics và nhãn scope**. Nếu tổng quan tính 5xx trên mọi status code mà chi tiết chỉ tính 5xx cho `/payment`, phải ghi rõ tập lọc; không dùng cùng tên panel `Error rate` khiến người đọc tưởng số có thể so trực tiếp.

### 12.1. Dấu hiệu nên tách dashboard

- Người xem phải cuộn qua hàng chục panel trước khi thấy khu vực mình cần.
- Một lần refresh kéo theo nhiều truy vấn logs/trace search nặng không phục vụ câu hỏi tổng quan.
- Có hai đối tượng dùng hoàn toàn khác nhau: lãnh đạo cần tình hình dịch vụ, người trực ca cần điều tra hạ tầng chi tiết.
- Thời gian tải và render tăng, nhiều panels trả kết quả bị giới hạn.
- Variables phải dùng những scope mâu thuẫn giữa các nhóm.

**Tách dashboard không có nghĩa cắt đứt ngữ cảnh**: đặt links rõ, truyền time range và các variables tương ứng theo cơ chế mà phiên bản hỗ trợ, đồng thời bảo toàn quyền truy cập.

## 13. Variables và liên kết: bố cục phải giữ đúng ngữ cảnh

Một dashboard có thể có variables `environment`, `cluster`, `service`, `region`, `route`. Chúng giúp người dùng chuyển từ câu hỏi rộng sang hẹp mà không sửa nhiều queries thủ công.

### 13.1. Chọn biến có thứ tự phụ thuộc rõ

Một thứ tự thường dễ hiểu:

```text
Environment → Cluster → Service → Region/Route
```

Không phải hệ thống nào cũng có quan hệ `cluster → service`, nên dùng thứ tự theo **mô hình triển khai thật**. Nếu biến `service` phụ thuộc `environment`, danh sách dịch vụ cần được lấy từ đúng environment. Nếu thay environment nhưng panel vẫn dùng selector cố định `environment="prod"`, UI có thể hiển thị một phạm vi, query lại trả phạm vi khác.

**Biến trên dashboard không tự lọc mọi panel**. Mỗi query, transformation hoặc link phải dùng biến đúng khi cần. Với PromQL multi-select, cú pháp matcher như `=~"$service"` có thể phù hợp tùy cách Grafana nội suy biến; hãy xác minh query thực tế bằng Inspect/Explore để tránh chọn quá rộng hoặc quá hẹp.

### 13.2. Chuyển người xem từ tổng quan sang chi tiết

Có thể dùng:

- **Dashboard links:** điều hướng tới dashboard liên quan.
- **Panel links:** cung cấp đường dẫn từ panel tới tài liệu hoặc dashboard.
- **Data links:** gắn đường dẫn với một field hoặc datapoint theo hỗ trợ của visualization.
- **Explore links/drilldowns:** chuyển bộ lọc, khoảng thời gian và ID liên quan để điều tra logs/traces, nếu được cấu hình.

Không phải mọi loại panel đều cho click vào mọi điểm hoặc giữ variables tự động. Hãy **thử thực tế từng liên kết**, kiểm tra khoảng thời gian, timezone, `service`, `environment` và quyền đích. Không nhúng token, thông tin cá nhân hoặc raw log nhạy cảm vào URL chỉ để thuận tiện chuyển trang.

## 14. Mẫu query metrics minh họa cho bố cục điều tra

Giả sử Prometheus có counter `http_requests_total` với labels `service`, `environment`, `status` và histogram `http_request_duration_seconds_bucket` có cùng labels hợp lý. Các tên metric **chỉ là giả định**, cần thay bằng instrumentation thực tế.

### 14.1. Requests/s của checkout

```promql
sum(
  rate(
    http_requests_total{
      service="checkout",
      environment="prod"
    }[$__rate_interval]
  )
)
```

Đặt trong nhóm **Nhận biết**, cạnh error rate và latency. Query này cho **requests mỗi giây**, không phải số requests toàn time range.

### 14.2. Tỷ lệ 5xx (%) của checkout

```promql
100 *
sum(
  rate(
    http_requests_total{
      service="checkout",
      environment="prod",
      status=~"5.."
    }[5m]
  )
)
/
sum(
  rate(
    http_requests_total{
      service="checkout",
      environment="prod"
    }[5m]
  )
)
```

Tử và mẫu cùng service, environment, window. Đây là **% (0–100)** nếu dữ liệu đầy đủ và mẫu số dương. Nếu exporter **không tạo series 5xx** khi không có lỗi, tử số có thể rỗng khiến tỷ lệ query không trả kết quả, chứ không tự thành 0%. Nếu không có traffic, `0/0` không xác định. **Không biến mọi No data thành màu xanh**.

### 14.3. p95 latency của checkout

```promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_request_duration_seconds_bucket{
      service="checkout",
      environment="prod"
    }[5m])
  )
)
```

Đây là ví dụ cho **classic histogram** có bucket `le`. Kết quả theo **giây** nếu metric bucket đo seconds; phải định dạng/đổi sang ms đúng cách khi trình bày. Không lấy trung bình p95 của từng instance để tạo “p95 checkout”. Tùy loại histogram và metric thật, công thức có thể khác; kiểm tra datasource trước khi dùng.

### 14.4. Số lỗi theo route

```promql
topk(
  10,
  sum by (route) (
    increase(
      http_requests_total{
        service="checkout",
        environment="prod",
        status=~"5.."
      }[30m]
    )
  )
)
```

Dùng dạng **Instant** để lấy snapshot Top 10 theo số 5xx **ước tính trong 30 phút**, rồi trình bày trong nhóm **Phạm vi ảnh hưởng**. `increase()` có thể cho số không nguyên do extrapolation. Bảng cần thêm **mẫu số responses** cùng phạm vi nếu dùng tỷ lệ; sắp lại trên Top 10 theo count không tự tạo Top 10 toàn tập theo error rate.

### 14.5. Đi sâu từ metrics vào logs/traces

Ví dụ LogQL khi Loki có label `service_name`:

```logql
{service_name="checkout"} |= "timeout"
```

Đây là lọc **dòng log**, không phải truy vấn tỷ lệ request lỗi. Để tìm trace trong Tempo nếu TraceQL và instrumentation hỗ trợ:

```traceql
{ resource.service.name = "checkout" && duration > 500ms }
```

Query trace tìm bằng chứng về một số request chậm; không phải phép đếm toàn bộ request trong hệ thống có sampling. Giữ nhóm “Bằng chứng” ở vị trí có **liên kết rõ** với khoảng thời gian và route mà panel metrics xác định.

## 15. Dùng annotations và mô tả để giữ mốc điều tra

Khi incident bắt đầu sau một deploy, người xem cần biết **điểm thay đổi** trên trục thời gian. Nếu hệ thống đã cấu hình **annotations**, mốc deploy/rollback hoặc sự kiện hạ tầng có thể hiện trên các Time series thích hợp.

Cần lưu ý:

- Annotation giúp **đối chiếu thời điểm**, không chứng minh deploy gây ra lỗi.
- Tên sự kiện cần rõ; giữ timestamp và timezone nhất quán.
- Không chèn thông tin nhạy cảm vào annotation công khai.
- Nếu datasource/phiên bản không có annotation như mong muốn, có thể dùng dashboard note, links tới changelog hoặc một Table sự kiện nhỏ.
- Khi so trước/sau deploy, kiểm tra **traffic, lỗi, độ trễ và độ mới dữ liệu**; một đường lỗi giảm về 0 trong khi metrics mất scrape không phải phục hồi.

Một panel **Text** hoặc phần mô tả dashboard có thể chứa **định nghĩa SLI, giới hạn dữ liệu và runbook link**. Đừng biến dashboard thành một trang tài liệu dài chắn toàn bộ tín hiệu; chỉ để thông tin đủ giúp người xem diễn giải và có đường đến tài liệu đầy đủ.

## 16. Bố cục linh hoạt trên màn hình lớn, nhỏ và trong ca trực

Không giả định mọi người dùng đều mở dashboard trên màn hình 4K. Người trực có thể dùng laptop, màn hình chia cửa sổ hoặc di động, trong khi một TV trực ca cần nhìn xa.

### 16.1. Kiểm tra nhiều kích thước màn hình

- **Đọc được chữ, đơn vị và trạng thái** ở màn hình hẹp; tên panel không bị cắt đến mức mất ý nghĩa.
- Time series quan trọng đủ chiều rộng để quan sát xu hướng, không biến thành đường rất hẹp.
- Table đủ chiều rộng cho các cột `service`, `errors`, `requests`, `rate`; nếu không, dùng bảng chuyên sâu thay vì nhồi cột.
- Nhóm thông tin còn đúng **thứ tự đọc** khi panel sắp lại trên viewport nhỏ.
- Tooltip, legend và links có thể tương tác được; không yêu cầu hover chuột chính xác mới đọc được thông tin quan trọng.
- Màu đỏ/xanh nên đi kèm nhãn/số và ngữ cảnh, không là tín hiệu duy nhất.

Grafana có thể tự điều chỉnh bố cục theo màn hình hoặc phiên bản; **hãy kiểm chứng trực tiếp**, không chỉ tin thiết kế trên màn hình của người tạo.

### 16.2. Tính nhất quán của chiều cao và khoảng trắng

Một hàng có ba Stat nhỏ, một hàng có hai Time series lớn và một khu vực Table rộng thường có lý hơn việc cho mọi panel **cùng kích thước**. Kích thước biểu diễn **độ phức tạp và tầm quan trọng**, không phải địa vị của một đội.

Khoảng trắng có mục đích: ngăn người dùng đọc nhầm các panel thuộc hai nhóm khác nhau. Nếu dashboard dài, tiêu đề Rows rõ có ích hơn việc dùng hàng chục đường phân cách vô nghĩa.

### 16.3. Tải và refresh của nhiều panel

Độ “linh hoạt” không đồng nghĩa panel nào cũng auto-refresh liên tục. Khi dashboard chứa nhiều panels Prometheus, Loki và Tempo:

- Ưu tiên các truy vấn nhẹ cần theo dõi thường trực trong vùng tổng quan.
- Đặt truy vấn logs/traces nặng ở phần sâu hoặc Explore chạy theo nhu cầu.
- Đo query duration, số queries/refresh, số users đồng thời và độ mới dữ liệu.
- Chọn refresh interval **tương xứng với scrape/ingestion lag**, không cứ ngắn nhất có thể.
- Không giả định gấp một Row sẽ dừng mọi query theo mọi phiên bản; quan sát hành vi thực tế.

## 17. Quản lý “lớp nghĩa”: màu, thứ tự và giới hạn phải nhất quán

Bố cục có thể vô tình nói sai thông điệp ngay cả khi từng query trả đúng:

| Thiết kế gây hiểu nhầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| Error rate 5% đứng ngay cạnh Traffic 5 req/s nhưng không có mẫu số | Người dùng đánh giá sai mức ảnh hưởng | Hiển thị count/denominator và điều kiện đủ mẫu |
| Một panel `p95=0,8` không ghi unit, panel bên cạnh `p95=800 ms` | Hai số có thể là cùng giá trị nhưng bị hiểu khác | Chuẩn hóa ms/s và chú thích |
| RPS và % dùng cùng một trục Y để “tiết kiệm chỗ” | So độ cao mất ý nghĩa | Tách panel/trục có nhãn đúng |
| Hàng “Tình hình hiện tại” dùng giá trị cũ 15 phút | Tưởng service đang khỏe | Kiểm tra freshness, sample age, No data |
| Logs panel trong tổng quan trả 1.000 dòng, lọc từ `error` | Người đọc tưởng 1.000 request lỗi | Đặt tên “log lines”, dùng SLI riêng |
| Top 10 bảng đã bị backend giới hạn rồi bấm sort theo cột khác | Tưởng ranking toàn tập đã thay | Ghi tiêu chí Top N và đổi query khi cần |
| Các vùng dùng time override khác mà không hiển thị | So sai diễn biến theo thời gian | Đồng nhất range hoặc ghi nhãn rõ |
| Một field override tô xanh `null` thành 0 | Che mất telemetry | Phân biệt No data với số 0 |
| Chỉ dựa vào màu đỏ/xanh | Người xem khó phân biệt severity và data quality | Gắn số, ngưỡng, trạng thái và mô tả |

**Thứ tự thị giác tạo ra ưu tiên tâm lý.** Đặt một panel quá lớn ở đầu dashboard có thể khiến người dùng tưởng nó là chỉ số quyết định duy nhất. Hãy cho **những tín hiệu hỗ trợ kiểm chứng lẫn nhau** cùng xuất hiện trong vùng nhìn đầu tiên.

## 18. Quy trình biên tập dashboard trong Grafana

Thực hiện trên **bản sao thực hành hoặc dashboard được phép sửa**.

### Bước 1 — Ghi sơ đồ câu hỏi

Trước khi mở Panel editor, viết tối đa 5–6 câu hỏi vận hành cho dịch vụ: có sự cố không, ảnh hưởng ai, bắt đầu khi nào, manh mối gì, bằng chứng nào, đã phục hồi chưa. Chọn người dùng chính: **người trực ca** hay **người điều tra chuyên sâu**.

### Bước 2 — Kiểm chứng các query trong Explore

Chạy các queries nguồn với datasource phù hợp, xác định time range, biến, labels, units, No data và data freshness. Đừng kéo panel vào vị trí “đẹp” trước khi biết query đo gì. Nếu dùng Prometheus/Loki/Tempo, kiểm tra mỗi datasource trả kết quả theo đúng ý nghĩa metrics/logs/traces.

### Bước 3 — Tạo nhóm trên dashboard

Trong dashboard editor, thêm hoặc sắp xếp panels:

- **Tình hình:** 5xx rate, p95, RPS, sample age.
- **Diễn biến:** error rate, latency, traffic theo thời gian.
- **Ảnh hưởng:** Top routes hoặc regions với count, tỷ lệ và mẫu số.
- **Manh mối:** queue, DB pool, CPU/restarts, deploy/version.
- **Bằng chứng:** links tới Logs/Traces và runbooks, có thể gấp.

Chỉ tạo Rows nếu nó giúp quản lý, không để tăng số lượng thành phần trong editor.

### Bước 4 — Chọn kích thước và thứ tự

Tăng chiều rộng cho Time series cần quan sát nhiều điểm và Table nhiều cột; giữ Stat ngắn và dễ đọc. Đặt những panels dùng cùng nhãn `service`/`environment` gần nhau. Đảm bảo thứ tự vẫn hợp lý trên màn hình nhỏ.

### Bước 5 — Thống nhất context và semantic

Cấu hình variables và time picker dùng chung, kiểm tra panel time overrides nếu có. Đặt unit, legend, description, thresholds, value mapping; phân biệt **0**, **No data**, **NaN**. Đặt tên theo phép đo, đơn vị và cửa sổ.

### Bước 6 — Thêm đường drilldown

Tạo dashboard/panel/data links theo quyền và tính năng phiên bản. Một hàng `route=/payment` phải mở đúng route, environment và khoảng thời gian. Nếu link sang Loki/Tempo, xác minh labels và trace ID có thật. Không giả định link tự giữ mọi biến.

### Bước 7 — Kiểm tra tương tác thực

Đọc dashboard **từ trên xuống dưới như người mới vào ca trực**: ở mỗi nhóm, viết một câu trả lời mà người dùng có thể đưa ra. Nếu phải cuộn qua nhiều panel không cần thiết, gộp/tách hoặc chuyển chúng xuống phần điều tra sâu.

### Bước 8 — Kiểm tra tải và nhiều thiết bị

Mở ở chiều rộng màn hình khác, đọc tên cột/đơn vị. Theo dõi query duration, response size, tần suất refresh. Nếu panel logs/traces nặng, cân nhắc chuyển thành links/Explore thay vì query liên tục.

### Bước 9 — Lưu và kiểm tra sau reload

Dùng **Save dashboard** nếu có quyền và dashboard không bị quản lý bởi nguồn khác. Với dashboard **provisioning/Git**, cập nhật nguồn quản lý theo quy trình hoặc dùng bản sao thực hành. Sau reload, kiểm tra vị trí panels, trạng thái Rows, variables, data links, time ranges và đơn vị còn đúng.

## 19. Case study: từ 28 panel rời rạc đến một quy trình điều tra

Một nhóm SRE có dashboard checkout gồm 28 panel: 6 CPU/memory, 4 network, 5 HTTP, 6 database, 5 logs và 2 trace searches. Các panel được thêm dần theo thời gian, không chia nhóm; người trực ca phải cuộn tìm kiếm khi 5xx tăng sau một deploy.

Trong một sự cố giả định, tại **14:10**:

- 5xx error rate tăng từ **0,2% lên 6%**.
- Traffic giữ khoảng **300 requests/s**.
- p95 latency tăng từ **180 ms lên 900 ms**.
- DB pool pending connections tăng mạnh từ **14:08**.
- Logs có timeout từ một dependency, và một số traces được sampled cho thấy request chờ kết nối database.

**Bố cục cũ:** CPU chiếm gần cả màn hình đầu, còn error rate ở cuối trang. Logs cập nhật liên tục và nhiều dòng timeout cũ làm nhiễu; người xem không thấy ngay traffic vẫn ổn định nên khó đánh giá lỗi có thực.

Nhóm thiết kế lại:

| Nhóm mới | Nội dung | Lợi ích đối với điều tra |
| --- | --- | --- |
| **1. Triệu chứng hiện tại** | 5xx rate, p95, RPS, sample age | Nhìn ra sự cố và xác nhận telemetry còn mới |
| **2. Thời điểm và phạm vi** | Time series ba SLI, Top routes theo lỗi | Xác định bắt đầu quanh 14:10, route ảnh hưởng |
| **3. Giả thuyết DB/dependency** | Pending connections, pool usage, dependency latency | Thấy manh mối xuất hiện trước triệu chứng |
| **4. Bằng chứng** | Links Loki logs trong 14:08–14:15, Tempo traces có trace ID | Đối chiếu timeout/spans thay vì đoán |
| **5. Sau khắc phục** | Error rate, p95, RPS, pool pending và freshness | Kiểm chứng không chỉ màu xanh mà còn tải và nguồn đo |

Sau khi xác nhận nguyên nhân ở tầng DB và thực hiện can thiệp **theo quy trình vận hành**, nhóm theo dõi 5xx, p95 và pool trở lại mức mong đợi, đồng thời kiểm tra RPS vẫn tương đương trước sự cố. Bài học không yêu cầu đoán hoặc tự động áp một biện pháp như rollback khi chưa có bằng chứng.

**Kết luận:** sắp panel theo **luồng câu hỏi** làm nổi bật tín hiệu quyết định, giảm tìm kiếm ngẫu nhiên và cho phép nhảy nhanh tới logs/traces. Việc đổi bố cục không chứng minh tự thân thời gian xử lý sự cố sẽ giảm bao nhiêu; muốn đánh giá hiệu quả, cần đo thao tác thực tế của đội trực ca.

## 20. Tình huống dễ sai và cách sửa

| Sai lầm | Tác động | Cách sửa |
| --- | --- | --- |
| Xếp theo thứ tự tạo panel, không theo câu hỏi | Người xem tìm thông tin rất lâu | Viết cây câu hỏi trước rồi mới bố cục |
| Đặt 20 Stat ở đầu dashboard | Thiếu xu hướng và tương quan | Giữ KPI tối thiểu, thêm Time series phù hợp |
| Dùng Rows chỉ để che sự lộn xộn | Nhóm vẫn không có ý nghĩa | Đặt tên row theo tác vụ và tinh gọn panels |
| Giấu RPS/freshness ở cuối trang | Error rate 0% có thể bị hiểu là khỏe dù mất dữ liệu | Đưa traffic và freshness gần error rate |
| Nhóm log lines cùng HTTP requests mà không ghi đơn vị | So sánh những đại lượng khác nhau | Đặt tên, unit và nguồn rõ ràng |
| Trộn đơn vị p95 ms và seconds giữa các panel | Suy diễn sai độ trễ | Chuẩn hóa query/format |
| Một panel Top 10 không ghi thứ tự sort | Người xem hiểu nhầm mức ảnh hưởng | Đặt tên đầy đủ và hiển thị count+mẫu số |
| Không truyền variables/time range khi drilldown | Đi vào màn hình đích khác ngữ cảnh | Test links bằng một sự kiện cụ thể |
| Nhúng trace searches nặng trong nhóm đầu | Dashboard chậm và rối | Dùng link/Explore hoặc dashboard chuyên sâu |
| Repeating panel cho hàng trăm service | Dashboard rất dài, tải tăng | Table/variable và drilldown |
| Chỉ thử layout trên màn hình lớn | Người dùng laptop mất thứ tự đọc | Test viewport nhỏ, bảng dài và tooltip |
| Tô màu ngưỡng nhưng không có No data policy | Che mất telemetry | Xác minh query và tình trạng data quality |
| Coi annotation deploy là bằng chứng nhân quả | Đưa ra kết luận vội | Đối chiếu dependency, logs, traces |
| Sửa trực tiếp dashboard do provisioning quản lý | Thay đổi bị ghi đè hoặc sai quản trị | Cập nhật nguồn có quyền hoặc dùng bản sao |

## 21. Bài thực hành: dựng dashboard điều tra checkout

Bài này thực hành trên một dashboard đã được cấp quyền sửa hoặc bản sao. Nếu không có các metrics như ví dụ, thay bằng metric có ý nghĩa tương ứng của môi trường; **không bịa series đang tồn tại**.

### Nhiệm vụ A — Bản thiết kế

Viết **5 câu hỏi** theo thứ tự mà người trực ca sẽ sử dụng. Ghi rõ **người dùng mục tiêu** và đâu là các tín hiệu cần nhìn trong 10 giây đầu. Phân nhóm 10–14 panels vào **Tình hình, Diễn biến, Ảnh hưởng, Giả thuyết, Bằng chứng** hoặc số nhóm tương đương.

### Nhiệm vụ B — Dữ liệu và đơn vị

Tạo tối thiểu ba metrics chính: `requests/s`, `5xx rate (%)`, `p95 latency (ms)`; một chỉ báo **sample age** nếu nguồn hỗ trợ. Với Table Top routes, hiển thị **5xx count và total requests** cùng cửa sổ. Viết một câu giải thích vì sao **error rate 5% của 10 requests** không giống **5% của 100.000 requests** về mức ảnh hưởng tuyệt đối.

### Nhiệm vụ C — Layout và tương tác

Trong editor, đặt panels theo thứ tự đã vẽ; dùng Rows khi hữu ích. Thêm variables như `environment` và `service`; kiểm tra queries thực sự sử dụng variables đúng. Tạo ít nhất một data link hoặc dashboard link từ route/service sang điều tra chi tiết, bảo toàn time range.

### Nhiệm vụ D — Drilldown bằng ba tín hiệu

Chọn một khoảng lỗi tăng trong dữ liệu thực hành:

1. Xem Time series để biết **khi nào**.
2. Xem Table để biết **route/region nào**.
3. Mở Explore Loki để xem **logs phù hợp**.
4. Mở Tempo để xem **trace cụ thể** nếu tồn tại và có quyền.
5. Ghi ít nhất một giới hạn của logs/traces (ví dụ sampling hoặc ingest lag) trước khi kết luận.

### Nhiệm vụ E — Kiểm chứng bố cục

Đưa dashboard cho một người chưa thiết kế và yêu cầu trả lời:

- Có sự cố tại khoảng thời gian chọn không?
- Dịch vụ có còn traffic và telemetry mới không?
- Route nào có nhiều 5xx nhất và mẫu số bao nhiêu?
- Panel nào giúp kiểm tra giả thuyết về database pool?
- Nhấp vào đâu để xem logs/traces liên quan?
- Sau khắc phục, cần những chỉ số nào để xác minh phục hồi?

Nếu người đó phải tìm quá lâu hoặc đọc sai đơn vị/phạm vi, hãy sửa **thứ tự, tiêu đề hoặc link** trước khi thêm nhiều panel hơn.

## 22. Checklist trước khi chia sẻ dashboard

- [ ] Tôi biết **ai là người dùng chính** và **câu hỏi đầu tiên** họ cần trả lời.
- [ ] Các panel được chia nhóm theo **nhận biết → ảnh hưởng → giả thuyết → bằng chứng → phục hồi**, hoặc một luồng phù hợp đã có lý do.
- [ ] Những chỉ số cần quyết định sớm nằm trong **vùng nhìn đầu**, không bị che bởi các panel ít liên quan.
- [ ] Panel có **tên, đơn vị, time range/cửa sổ và định nghĩa metric** rõ ràng.
- [ ] Error rate nằm gần **traffic, count và/hoặc độ mới dữ liệu** để tránh suy từ No data thành khỏe.
- [ ] Table Top N ghi rõ **sort key, phạm vi và mẫu số**, không coi số log lines là số request lỗi.
- [ ] Nhóm kỹ thuật hỗ trợ **giả thuyết cụ thể**; không ngụ ý nhân quả chỉ vì hai đường tăng cùng lúc.
- [ ] Các variables **thực sự lọc đúng queries** và có thứ tự dễ hiểu.
- [ ] Links sang dashboard khác, Explore, Loki, Tempo **giữ đúng ngữ cảnh** và hoạt động theo quyền.
- [ ] Dashboard có cách phát hiện **No data, stale sample và query error** thay vì chỉ màu xanh/đỏ.
- [ ] Row nào gấp lại cũng có lý do; không giấu SLI cần nhìn thường trực.
- [ ] Đã thử **màn hình hẹp, bảng dài, legend, tooltip và cách sắp lại panel**.
- [ ] Đã cân đối **tải truy vấn, refresh và độ mới thực tế** của Prometheus/Loki/Tempo.
- [ ] Đã Save/reload hoặc cập nhật **nguồn provisioning** qua đúng quy trình.
- [ ] Một người khác có thể **đi từ triệu chứng đến bằng chứng** mà không phải đoán panel nào cần mở.

**Câu hỏi 1:** Vì sao nên đặt `requests/s` và `sample age` cạnh `5xx error rate` thay vì dành chỗ đầu dashboard cho nhiều panel CPU?

**Câu hỏi 2:** Một Row tên `Logs` có 12 panels, mỗi panel auto-refresh 5s. Bạn sẽ thay đổi nhóm này như thế nào nếu dashboard chính phục vụ trực ca?

**Câu hỏi 3:** Dashboard tổng quan hiển thị error rate tăng lúc 14:10. Một data link tới Loki mở `Last 24 hours` và bỏ mất biến `service`. Hãy giải thích cách thiết kế lại link và cách kiểm chứng ngữ cảnh.

**Câu hỏi 4:** Bảng Top routes chỉ có tỷ lệ lỗi nhưng không có request count; route A có 50% lỗi từ hai responses, route B có 10% từ 10.000 responses. Những cột nào cần bổ sung và câu hỏi vận hành nào có thể dẫn đến thứ tự ưu tiên khác nhau?

**Câu hỏi 5:** Một dashboard đọc được trên màn hình lớn nhưng ở laptop, các panels Time series chỉ còn rất hẹp. Nêu ba thay đổi bố cục và cách kiểm chứng chúng không làm mất thông tin quan trọng.

**Ghi nhớ:** **một dashboard Grafana tốt không phải tập hợp mọi panel có thể tạo được**. Đó là một **đường dẫn có chủ đích từ câu hỏi đến bằng chứng**, nơi nhóm thông tin, vị trí, kích thước, tên gọi và các liên kết giúp người vận hành xác nhận vấn đề, khoanh vùng, điều tra và kiểm chứng phục hồi một cách có căn cứ.

