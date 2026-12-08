# Kiểm tra dữ liệu từng bước và tạm vô hiệu hóa phép biến đổi

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích vai trò của **transformations** trong Grafana và nhận biết sự khác nhau giữa **dữ liệu backend trả về**, **data frame sau mỗi phép biến đổi** và **giá trị được visualization hiển thị**.
- Xây dựng quy trình kiểm tra từng bước một chuỗi transformations; biết dùng **Table view**, **Inspect/Query inspector**, công cụ **Debug** của transformation khi phiên bản hỗ trợ và đối chiếu trong **Explore**.
- Tạm **disable** một transformation để cô lập nguyên nhân sai dữ liệu, rồi **enable lại và kiểm tra lần cuối**, không vô tình lưu một dashboard sản xuất bị mất phép biến đổi cần thiết.
- Phát hiện lỗi do thứ tự transformations, lọc mất hàng, ẩn cột, join sai khóa, mất labels, reducer sai, phép tính tỷ lệ sai đơn vị và trường hợp No data.
- Phân biệt việc **tắt transformation**, **ẩn một series**, **vô hiệu hóa một query** và **thay đổi điều kiện truy vấn tại backend**.
- Kiểm chứng một bảng điều tra sự cố checkout kết hợp metrics Prometheus, dữ liệu log Loki và liên kết đến traces trong Tempo mà không diễn giải vượt quá bằng chứng.
- Lập biên bản kiểm tra có thể tái hiện với Ref ID, data source UID, biến dashboard, time range, input/output ở từng bước và kết quả PASS/FAIL/NOT TESTED.

## 1. Vì sao một panel có dữ liệu nhưng vẫn có kết quả sai?

Giả sử dashboard checkout có bảng “Số request và tỷ lệ HTTP 5xx theo service”. Một nhân viên trực hệ thống thấy:

| Service | Requests/s | HTTP 5xx/s | HTTP 5xx rate (%) |
| --- | ---: | ---: | ---: |
| checkout | 120 | 6 | 5,0 |
| payment | 40 | — | — |

Họ hỏi: **“Payment không có lỗi, hay dashboard đã làm mất cột kết quả?”**. Chỉ nhìn dấu `—` không thể trả lời. Có ít nhất bốn khả năng:

1. Query Prometheus không trả series HTTP 5xx của payment trong khoảng đã chọn.
2. Query trả dữ liệu nhưng một **Join** hoặc **Filter** transformation loại hàng payment.
3. Trường HTTP 5xx vẫn có trong data frame nhưng đã bị **Organize fields / field override** ẩn.
4. Data source trả lỗi hoặc không đủ quyền, trong khi một query khác vẫn trả requests/s.

Grafana không chỉ vẽ nguyên xi response của backend. Một panel có thể nhận nhiều queries, thực hiện transformations theo thứ tự, áp field options rồi mới đưa kết quả tới Stat, Table, Time series, Bar chart hoặc loại visualization khác.

**Bài học chính:** Khi panel có vẻ sai, đừng chỉnh màu, sửa thresholds hoặc đổi tên trường ngay. Hãy xác định **giá trị bị thay đổi, bị loại hoặc không còn có mặt ở bước nào**.

> Transformation biến đổi dữ liệu **trong quy trình xử lý của panel Grafana**; nó không tự sửa counter ở Prometheus, dòng log trong Loki hoặc spans đã lưu trong Tempo.

## 2. Mô hình “đầu vào → biến đổi → đầu ra”

Một chuỗi xử lý minh họa:

~~~mermaid
flowchart TD
    A["Prometheus/Loki/backend khác"] --> B["Query A, B... / response"]
    B --> C["Data frames thô: Time, Value, labels..."]
    C --> D["Transform 1: Labels to fields"]
    D --> E["Transform 2: Join by field"]
    E --> F["Transform 3: Add field from calculation"]
    F --> G["Transform 4: Organize / Filter"]
    G --> H["Field options / overrides"]
    H --> I["Table, Stat, Time series..."]
    I --> J["Người dùng thấy giá trị và drilldown"]
~~~

Đây là mô hình khái niệm. Hình dạng frames thực tế, tên phép biến đổi và cách engine xử lý phụ thuộc phiên bản Grafana, loại data source, query format và thứ tự cấu hình.

Đặt tên:

~~~text
D0 = Dữ liệu do query trả về trước transformations
D1 = T1(D0)
D2 = T2(D1)
D3 = T3(D2)
...
Dn = Dữ liệu sau transformation cuối cùng
V  = Visualization(Dn, field options, overrides)
~~~

Khi một số ở `V` sai, có hai câu hỏi:

- **Tính toán hoặc tập dữ liệu sai?** Kiểm tra `D0 → D1 → ... → Dn`.
- **Dữ liệu đúng nhưng hiện sai?** Kiểm tra `Dn → V`: unit, decimals, display name, mappings, hidden fields, reducer hoặc trục đồ thị.

### 2.1. Một data frame không chỉ có giá trị

Grafana thường biểu diễn kết quả bằng những **fields** có tên, kiểu dữ liệu, values và metadata/labels. Ví dụ:

| Field | Kiểu | Ý nghĩa |
| --- | --- | --- |
| `Time` | Time | Thời điểm đo hoặc đánh giá truy vấn |
| `Value` | Number | Giá trị metric |
| `service` | String/label | Nhóm dịch vụ |
| `environment` | String/label | Môi trường |
| `trace_id` | String | Định danh truy vết nếu log chứa |

Một transformation có thể đổi **số hàng, số trường, kiểu field, tên, labels hoặc giá trị**, tùy chức năng. Điều này giải thích vì sao rule override theo tên cũ hoặc data link theo field cũ có thể không còn khớp sau khi đổi chuỗi transformations.

### 2.2. Các lớp không tương đương nhau

| Lớp | Có thể kiểm tra | Không thể kết luận chỉ từ lớp đó |
| --- | --- | --- |
| Query backend | Metric/labels, log streams, trace results, lỗi truy vấn | Panel cuối có giữ đầy đủ fields không |
| Data frames trước transformation | Tập dữ liệu panel nhận được | Phép join, calculate, filter ở bước sau có đúng không |
| Input/output từng transformation | Chính bước nào đổi tên, giá trị hoặc loại hàng | Data source vẫn sẽ có dữ liệu mãi về sau |
| Visualization | Giá trị, màu, nhãn, trục và tooltip người trực thấy | Dữ liệu bị ẩn có thật sự không tồn tại ở nguồn |

## 3. Trước khi debug: cố định điều kiện thử

Việc so sánh trước/sau transformations chỉ có ý nghĩa nếu **điều kiện truy vấn không đổi**.

Ghi lại ít nhất:

| Thuộc tính | Ví dụ cần ghi |
| --- | --- |
| Dashboard và panel | `Checkout – Service details / Error rate table` |
| Data source UID | Ví dụ `metrics-prod`, không phải chỉ tên hiển thị |
| Query Ref IDs | `A` cho requests/s, `B` cho HTTP 5xx/s |
| Thời gian | 14:00–14:30 UTC+7, ngày cụ thể; hoặc một khung tuyệt đối tương đương |
| Variables | `environment=production`, `service=checkout,payment` |
| Chế độ truy vấn | Instant hay Range; query format Table/Time series nếu có |
| Query step và cửa sổ | Step 30s; `rate(...[5m])` hoặc `$__rate_interval` đã nội suy |
| Data source errors | Có/không; quyền/tenant |
| Transformation chain | Tên và thứ tự T1, T2, T3... |

Không cần ghi credential hoặc token. Nếu một dashboard dùng time range kiểu “Last 15 minutes”, dữ liệu sẽ thay đổi ngay trong khi debug. Với bài lab hoặc một ca sự cố cần tái hiện, ưu tiên **khung thời gian tuyệt đối**; khi đổi sang dữ liệu live, ghi rõ thời điểm kiểm tra.

### 3.1. Chỉ sửa trong môi trường được phép

- Nếu dashboard production được dùng cho on-call, cân nhắc **tạo bản thử nghiệm trong Grafana** hoặc làm việc trong phiên Edit mà **không Save** cho tới khi đã khôi phục cấu hình.
- Nếu dashboard được **provisioned**, kiểm tra nguồn quản lý và chính sách sửa, tránh tưởng một thay đổi UI sẽ tồn tại sau đồng bộ.
- Không xóa transformations hàng loạt hoặc ghi đè một panel chung đang được đội khác sửa.
- Không tắt alert rule chỉ vì muốn debug màu panel: transformations và alert evaluation là hai cơ chế khác nhau.

**Tạm vô hiệu hóa để chẩn đoán** không đồng nghĩa **loại bỏ vĩnh viễn khỏi dashboard**.

## 4. Phân biệt các công cụ xem dữ liệu trong Grafana

Grafana có các chức năng xem kết quả ở nhiều cấp. Cách đặt tên và khả năng phụ thuộc phiên bản, plugin và quyền.

### 4.1. Explore: kiểm chứng câu hỏi ở backend

Mở **Explore** với data source UID, query, variables đã nội suy, time range và tenant tương đương. Explore hữu ích để xác định **PromQL/LogQL/TraceQL trả gì**, trước khi đi qua chuỗi transformations riêng của panel.

Ví dụ:

~~~promql
sum by (service) (
  rate(
    http_requests_total{
      environment="production",
      service=~"checkout|payment"
    }[5m]
  )
)
~~~

Đây là query minh họa. Nếu Explore có series checkout và payment, nhưng Table panel chỉ hiện checkout, ta cần kiểm tra **khác biệt trong panel query, transformations, overrides và visualization**, không vội đổ lỗi cho exporter.

### 4.2. Table view trong panel editor

Với nhiều loại panel, chức năng **Table view** hoặc chế độ xem dữ liệu dạng bảng giúp nhận biết fields và rows thay vì chỉ nhìn đồ thị.

Tuy nhiên, dữ liệu trong Table view **có thể là kết quả sau một số bước xử lý của panel**, không nhất thiết là response thô. Muốn khẳng định giá trị là đầu vào của T1, cần dùng đúng chế độ xem **trước transformations** hoặc công cụ debug phù hợp, không chỉ dựa vào tiêu đề “Table view”.

### 4.3. Inspect và Query inspector

Các khu vực như **Inspect → Data**, **Query inspector** hoặc **Panel inspect** có thể cho biết:

- Query request sau khi Grafana nội suy variables và macros.
- Data source UID hoặc thông tin query.
- Response và thông báo lỗi backend.
- Số frames/fields/rows, tùy plugin và cách panel export dữ liệu.
- Thời gian thực thi hoặc dữ liệu chẩn đoán khi có hỗ trợ.

Một số giao diện có lựa chọn **áp dụng hoặc bỏ qua panel transformations** khi xem/xuất dữ liệu. Không mặc định Inspect Data luôn là raw hoặc luôn là final: đọc **trạng thái của tùy chọn đang dùng**.

### 4.4. Debug một transformation

Ở những phiên bản Grafana có công cụ **Debug** trong danh sách transformations, người thiết kế có thể xem **input và output** của phép biến đổi đã chọn. Tính năng này đặc biệt hữu ích khi bảng dài hoặc một transformation xuất ra nhiều data frames.

Nếu phiên bản không có Debug input/output tương đương, có thể kiểm tra bằng **bản thử nghiệm** chỉ bật chuỗi tới T1, tới T2... rồi đối chiếu kết quả. Không khẳng định đã xem input/output từng bước khi giao diện chỉ cho kết quả cuối.

## 5. Quy trình kiểm tra từng bước một chuỗi transformations

Giả sử panel có:

~~~text
T1: Labels to fields
T2: Join by field (service)
T3: Add field from calculation
T4: Filter data by values
T5: Organize fields
~~~

Thực hiện kiểm tra theo nguyên tắc **một thay đổi mỗi lần**:

1. **Chụp trạng thái ban đầu bằng ghi chú:** tên panel, biến, time range, Ref IDs, data source UID, toàn bộ transformations và cấu hình visibility.
2. **Kiểm tra D0:** chạy A/B trong Explore hoặc xem response trước transformations theo công cụ có sẵn; ghi các trường và các hàng tiêu biểu.
3. **Kiểm tra T1:** xem input/output; xác nhận labels chuyển thành columns hay đã bị thay tên/mất.
4. **Kiểm tra T2:** so số dòng, khóa `service`, hàng nào bị mất hoặc nhân lên sau Join.
5. **Kiểm tra T3:** tính thủ công một vài hàng để xác minh công thức và đơn vị.
6. **Kiểm tra T4:** xác nhận điều kiện lọc, trường hợp 0/null/NaN và những hàng bị loại.
7. **Kiểm tra T5:** xác nhận cột chỉ bị **ẩn/đổi tên** hay dữ liệu đã biến mất trước đó.
8. **Tạm tắt một transformation nghi vấn**, quan sát thay đổi; không đồng thời sửa query/variables nếu muốn cô lập nguyên nhân.
9. **Bật lại hoặc sửa đúng một bước**, rồi kiểm tra lại **toàn chuỗi**.
10. **Apply/Save theo quyền** và mở lại dashboard sau khi chắc chắn trạng thái cuối phù hợp.

### 5.1. Mẫu biên bản từng bước

| Bước | Input | Output | Số hàng | Kết luận |
| --- | --- | --- | ---: | --- |
| D0 / Query A | PromQL | service, requests/s | 3 | Có checkout, payment, inventory |
| D0 / Query B | PromQL | service, 5xx/s | 2 | Thiếu series inventory |
| T1 / chuẩn hóa | Hai frames | Hai bảng có cột service | 3 + 2 | Tên khóa thống nhất |
| T2 / Join | Hai bảng | Một bảng ghép | 2 | Inventory bị loại ở kiểu inner join |
| T3 / Calculate | Hai cột số | Thêm error_percent | 2 | Tính công thức từng hàng |
| T4 / Filter | Bảng có error_percent | Chỉ hàng lớn hơn 1 | 1 | Payment có thể bị lọc |
| T5 / Organize | Bảng đã lọc | Cột hiển thị | 1 | Đổi tên/ẩn cột |

Các số trên là giả định để minh họa. **Không kết luận Join sai** chỉ vì số hàng ít hơn; nếu yêu cầu nghiệp vụ là chỉ giữ service có đủ cả hai metrics thì inner join có thể đúng. Sai hay đúng phụ thuộc **câu hỏi mà bảng được thiết kế để trả lời**.

### 5.2. Cần ghi cả schema, không chỉ số hàng

Ví dụ từ T1 sang T2 số hàng vẫn bằng 3 nhưng field `error_rate` bị đổi kiểu từ number sang string. Nếu chỉ kiểm tra hàng, lỗi sẽ bị bỏ qua. Mỗi bước cần xem:

- **Field name** và type.
- Labels/metadata cần giữ.
- Rows và keys.
- Null, NaN, Inf hoặc khoảng trống.
- Unit/semantics.
- Giá trị mẫu ở những đối tượng cần điều tra.

## 6. Tạm vô hiệu hóa transformation để khoanh vùng lỗi

Việc **disable** một transformation là một thao tác chẩn đoán: so sánh kết quả **có** và **không có** T_k trong cùng một điều kiện.

### 6.1. Quy trình an toàn

1. Trong panel editor, mở danh sách **Transformations**.
2. Xác định đúng phép biến đổi đang nghi vấn và vị trí của nó.
3. Nếu phiên bản có **toggle/biểu tượng bật–tắt/Disable transformation**, tắt **chỉ phép đó**.
4. Xem lại output và ghi nhận field/row thay đổi ra sao.
5. **Bật lại** trước khi thử phép khác, hoặc quyết định sửa/xóa nó trên một bản thử nghiệm có quy trình review.
6. Kiểm tra toàn bộ chain sau mỗi thay đổi; những phép sau T_k có thể phụ thuộc schema đầu ra của T_k.
7. Chỉ Save cấu hình cuối khi đã kiểm chứng đủ các trạng thái dự kiến.

Tên icon, vị trí toggle và khả năng bật/tắt từng transformation phụ thuộc phiên bản Grafana. Nếu bản hiện tại **không hỗ trợ** tạm disable riêng lẻ, dùng một bản panel thử được phép chỉnh sửa hoặc cách kiểm tra input/output; **không xóa transformation trên dashboard production chỉ để thử**.

### 6.2. Kết quả phép thử nói lên điều gì?

| Sau khi tắt T_k | Có thể suy ra | Chưa thể suy ra |
| --- | --- | --- |
| Hàng payment xuất hiện lại | T_k hoặc chuỗi phía sau liên quan việc thiếu hàng | T_k chắc chắn sai nghiệp vụ |
| Giá trị phần trăm đổi từ 500% thành 5% | T_k có ảnh hưởng đến phép tính/đơn vị | Query gốc đúng trong mọi time range |
| Panel báo lỗi field không tồn tại | Transformations phía sau phụ thuộc field của T_k | Backend mất field |
| Không thấy thay đổi | T_k có thể không ảnh hưởng ở bộ dữ liệu này | T_k luôn vô dụng và có thể xóa |
| Query duration không đổi | Tắt T_k không làm thay đổi cách backend tính query trong lần thử | T_k không có bất kỳ chi phí xử lý nào |

### 6.3. Tắt transformation không phải tắt query

**Transformation** thường xử lý dữ liệu sau khi queries đã trả về. Tạm tắt T4 không mặc nhiên ngừng query A/B ở Prometheus hoặc Loki. Nếu mục tiêu là giảm tải backend, phải xem **query, time range, refresh, filter, cache và hiệu năng data source**, không chỉ tắt một bước xử lý tại panel.

Tương tự:

- **Hide field / Hide in visualization:** chỉ ảnh hưởng cách hiển thị theo khả năng của panel.
- **Disable query:** có thể khiến một query không chạy hoặc không tham gia xử lý, tùy cơ chế editor.
- **Remove transformation:** thay đổi cấu hình chuỗi, khác một phép thử tạm thời.
- **Alert rule:** logic đánh giá riêng, không tự bị tắt chỉ vì bạn thử disable panel transformation.

### 6.4. Đừng lưu khi đang ở trạng thái thử nghiệm

Nếu bạn tắt phép Filter để kiểm tra vì sao các service có lỗi thấp không xuất hiện, một bảng có thể đột nhiên hiển thị hàng trăm dòng. Đừng nhấn Save và rời đi khi:

- Chưa xác nhận tiêu đề, đơn vị, phạm vi và quyền.
- Chưa chắc phép Filter đó có phải yêu cầu sản phẩm (ví dụ Top N) hay không.
- Chưa bật lại hoặc sửa các phép tính phụ thuộc.
- Chưa kiểm tra với lựa chọn All và nhiều service.

Hãy lưu **cấu hình đã được thiết kế, kiểm chứng và review**, không phải trạng thái giữa quá trình debug.

## 7. Ví dụ A: Filter làm biến mất hàng có giá trị 0

Giả sử query trả bảng:

| service | http_5xx_per_second |
| --- | ---: |
| checkout | 2.4 |
| payment | 0.0 |
| inventory | 0.0 |

Sau transformation **Filter data by values** chỉ giữ giá trị `http_5xx_per_second > 0`:

| service | http_5xx_per_second |
| --- | ---: |
| checkout | 2.4 |

**Bài toán chẩn đoán:** Người trực không thấy payment trong Table.

### Kiểm chứng từng bước

1. Trong Query inspector hoặc trước Filter, xác nhận có hàng payment với giá trị `0.0`.
2. Xem điều kiện Filter: có đang chọn `> 0` và trường số đúng không?
3. Tạm disable Filter; payment và inventory có xuất hiện lại không?
4. Nếu có, nguyên nhân hàng vắng mặt ở Table là **quy tắc hiển thị/lọc của panel**, không phải Prometheus thiếu series.
5. Bật lại Filter nếu mục đích là bảng “Các service đang có HTTP 5xx/s > 0”.
6. Đổi title/mô tả để người xem biết bảng **chỉ là tập con**, không ghi “Tất cả service”.

### Giá trị 0 khác hàng vắng mặt

Nếu Query gốc **không trả hàng payment**, không được tự đổi thành “payment = 0 lỗi”. Có thể không có request, không có metric, label sai, series trở nên stale hoặc counter 5xx không được phát. Chỉ khi semantics và dữ liệu nguồn cho phép mới quyết định điền 0.

**Lưu ý:** Nếu dùng loại transformation lọc theo giá trị trên một chuỗi theo thời gian, cần xác định điều kiện đang lọc **hàng/điểm hay field**. Tên chức năng chung không đủ để suy ra mức độ lọc ở mọi kiểu frame.

## 8. Ví dụ B: Join làm mất hàng hoặc nhân số dòng

Giả sử hai query kiểu instant trả dữ liệu được chuẩn hóa thành bảng:

**Query A — requests/s**

| service | requests_per_second |
| --- | ---: |
| checkout | 120 |
| payment | 40 |
| inventory | 60 |

**Query B — HTTP 5xx/s**

| service | http_5xx_per_second |
| --- | ---: |
| checkout | 6 |
| payment | 1 |

### 8.1. Inner join

Nếu dùng Join by field `service` theo kiểu chỉ giữ khóa có ở cả hai nguồn, kết quả:

| service | requests_per_second | http_5xx_per_second |
| --- | ---: | ---: |
| checkout | 120 | 6 |
| payment | 40 | 1 |

Inventory biến mất **sau Join**, dù Query A vẫn có requests/s của inventory. Tạm tắt Join và xem hai bảng nguồn giúp xác định nguyên nhân.

### 8.2. Outer join

Nếu chọn cách ghép giữ các khóa chỉ có ở một phía theo khả năng của phiên bản:

| service | requests_per_second | http_5xx_per_second |
| --- | ---: | ---: |
| checkout | 120 | 6 |
| payment | 40 | 1 |
| inventory | 60 | null |

Ở đây `null` **không đương nhiên là 0 HTTP 5xx/s**. Có thể Query B không phát series khi không có lỗi, nhưng cũng có thể là metric thiếu hoặc nhãn không đồng nhất.

### 8.3. Join sai khóa

Ví dụ Query A nhóm theo `service, environment` nhưng Query B chỉ nhóm theo `service`. Nếu service `checkout` tồn tại ở cả staging và production, join chỉ theo service có thể gắn kết quả production vào staging hoặc nhân hàng.

Trước khi ghép, xác minh:

- Các query dùng **cùng environment/tenant/time range**.
- Khóa join xác định đúng đối tượng, ví dụ `service + environment`.
- Với time series, join theo **Time** và nhãn phù hợp, không ghép tùy tiện hai mẫu ở những timestamp khác nhau.
- Mỗi phía có bao nhiêu hàng cho một khóa? Có cần tổng hợp trước join không?
- Có chấp nhận hàng chỉ xuất hiện ở một nguồn hay không?

Nếu sau Join số dòng tăng từ 3 lên 9, hãy tìm **khóa lặp hoặc phép ghép nhiều–nhiều**. Đổi Display name không sửa được số request bị nhân lên.

### 8.4. Biên bản chẩn đoán Join

~~~text
Query A: 3 service keys
Query B: 2 service keys
T2 Inner join: 2 service keys
T2 disabled: xem lại hai bảng đầu vào
Kết luận: inventory bị loại vì không có key tương ứng ở B
Quyết định: dùng outer join kèm null hoặc giữ inner join,
           tùy định nghĩa bảng đang xây
~~~

Đây là kết luận **về phép ghép**, không phải kết luận inventory khỏe hoặc hỏng.

## 9. Ví dụ C: Calculation tạo tỷ lệ lỗi sai

Từ bảng đã join:

| service | requests/s | HTTP 5xx/s |
| --- | ---: | ---: |
| checkout | 120 | 6 |
| payment | 40 | 1 |

Muốn có tỷ lệ HTTP 5xx phần trăm:

\[
\text{HTTP 5xx rate (\%)} =
100 \times \frac{\text{HTTP 5xx/s}}{\text{Requests/s}}
\]

Kết quả:

| service | Phép tính | Tỷ lệ lỗi |
| --- | --- | ---: |
| checkout | `100 × 6 / 120` | 5% |
| payment | `100 × 1 / 40` | 2,5% |

### 9.1. Kiểm tra Add field from calculation

Khi dùng transformation kiểu **Add field from calculation** (hoặc phép tính tương đương), cần kiểm tra:

1. Đã chọn đúng **hai numeric fields** làm tử số và mẫu số?
2. Phép toán là `errors / requests` hay ngược lại?
3. Có nhân `100` ở **query hoặc transformation** chưa?
4. Field mới là **tỷ phần 0–1** hay **phần trăm 0–100**?
5. Giá trị null, mẫu số bằng 0, Inf/NaN được xử lý thế nào?
6. Phép tính được áp dụng ở **từng hàng đúng service**, không lấy errors của service này chia requests của service khác?

**Lỗi nhân 100 hai lần:** Nếu query đã trả 5 trên thang 0–100, transformation lại nhân 100, panel có thể hiển thị 500. Một override unit percent chỉ đổi cách hiển thị, không chữa phép tính đã sai.

**Lỗi chia ngược:** `requests/errors` với checkout là 20, nhưng không phải 20%. Đặt title “Error rate” không thay đổi semantics.

### 9.2. So sánh với phép tính tại Prometheus

Một phương án kiểm chứng độc lập là tính tỷ lệ trong PromQL, giữ nhãn service:

~~~promql
100 *
sum by (service) (
  rate(
    http_requests_total{
      environment="production",
      status=~"5.."
    }[5m]
  )
)
/
sum by (service) (
  rate(
    http_requests_total{environment="production"}[5m]
  )
)
~~~

Đây là ví dụ với counter `http_requests_total` và nhãn `status` dạng chuỗi mã HTTP. Phải xác nhận metric/labels tồn tại. Nếu không có series tử số hoặc mẫu số không hợp lệ, kết quả có thể rỗng hoặc không xác định; **không tự coi No data là 0%**.

So kết quả PromQL trực tiếp với kết quả Add field from calculation trong Table ở cùng time range/cửa sổ tính. Nếu khác nhau, kiểm tra timestamp alignment, grouping, transformations và đơn vị trước khi kết luận backend sai.

## 10. Ví dụ D: Reduce làm mất ý nghĩa thời gian

Một Time series có các điểm giả định:

~~~text
14:00  0 HTTP 5xx/s
14:01  0 HTTP 5xx/s
14:02  12 HTTP 5xx/s
14:03  2 HTTP 5xx/s
14:04  0 HTTP 5xx/s
~~~

Các phép reducer cho kết quả khác nhau:

| Calculation | Kết quả minh họa | Câu hỏi trả lời |
| --- | ---: | --- |
| Last | 0 | Giá trị cuối đang có là bao nhiêu? |
| Max | 12 | Tốc độ lỗi cao nhất trong các điểm là bao nhiêu? |
| Mean | 2,8 | Trung bình các mẫu tốc độ lỗi là bao nhiêu? |
| Total/Sum | 14 | Tổng **các giá trị điểm**; không tự là tổng request lỗi |

Nếu một Table được thiết kế để **phát hiện service từng có spike**, Reduce bằng Last có thể che mất điểm 12 ở giữa. Tạm tắt Reduce hoặc chuyển sang Time series sẽ làm spike xuất hiện lại; điều đó **không có nghĩa Reduce tự tạo lỗi**. Có thể nó đã hoạt động đúng theo cách tính Last, nhưng phép tính **không đúng mục tiêu vận hành**.

### 10.1. Last và Last (not null)

Trong một số visualizations, `Last (not null)` có thể chọn giá trị hợp lệ cuối cùng ngay cả khi gần thời điểm hiện tại có khoảng trống telemetry. Với trạng thái sức khỏe, việc hiển thị giá trị cũ màu xanh có thể gây hiểu nhầm là dữ liệu mới nhất vẫn khỏe.

Cần phân biệt:

- **Giá trị cuối:** một phép chọn giá trị.
- **Độ tươi dữ liệu:** timestamp của mẫu cuối so với thời điểm hiện tại.
- **Trạng thái ứng dụng:** điều metric thật sự đo.

Không dùng một reducer và value mapping để thay thế giám sát **missing telemetry**.

### 10.2. Total của rate không mặc nhiên là tổng events

Nếu các điểm `rate` có đơn vị requests/second, cộng chúng tạo tổng các mẫu tốc độ; không tự tương đương số requests trong cả khoảng nếu không tích phân theo thời gian đúng cách.

Đối với counter Prometheus, khi muốn **số request tăng trong một cửa sổ**, có thể cân nhắc:

~~~promql
sum by (service) (
  increase(
    http_requests_total{
      environment="production",
      status=~"5.."
    }[$__range]
  )
)
~~~

Macro `$__range` do Grafana nội suy thành độ dài time range. `increase` của Prometheus có cơ chế ngoại suy ở biên, vì vậy có thể trả số thập phân. Không đổi label đơn vị thành “requests” cho một phép Total trên mẫu `rate` mà chưa xác minh công thức.

## 11. Thứ tự transformations thay đổi kết quả

Một chuỗi transformations là một **pipeline**. Đổi thứ tự có thể thay cả schema và phép tính.

### 11.1. Filter trước hay sau Calculate?

Giả sử có các cột `service`, `requests_per_second` và `http_5xx_per_second`.

**Cách 1:**

~~~text
Join -> Calculate error_rate_percent -> Filter error_rate_percent >= 5
~~~

Kết quả chọn service có **tỷ lệ lỗi >= 5%**.

**Cách 2:**

~~~text
Join -> Filter http_5xx_per_second >= 5 -> Calculate error_rate_percent
~~~

Kết quả chọn service có **tốc độ lỗi >= 5 lỗi/giây**, không phải tỷ lệ >= 5%. Hai cách cho tập service khác nhau.

### 11.2. Organize fields trước hay sau phép tính?

Nếu Organize fields hoặc Filter fields by name loại cột `requests_per_second` trước Add field from calculation, phép tính error rate có thể không tìm thấy mẫu số. Tạm tắt một phép biến đổi phía trước có thể làm công thức hoạt động lại.

Không kết luận đơn giản “phép sau bị lỗi”; cần xem **field đầu vào của phép sau còn không**.

### 11.3. Rename trước hay sau matcher?

Giả sử Query A trả field `Value`, một bước Rename by regex đổi thành `requests_per_second`. Transformations hoặc overrides tiếp theo tham chiếu tên cũ `Value` có thể không còn khớp.

Khi đổi tên, ghi cả:

~~~text
Trước: Value (Query A)
Sau:   requests_per_second
~~~

và kiểm tra mọi rule downstream phụ thuộc vào tên field.

### 11.4. Group by và Reduce trước Join?

Nếu Query A có nhiều instance cho service checkout còn Query B đã tổng hợp theo service, Join trước khi tổng hợp có thể tạo nhiều dòng checkout. Tùy mục tiêu, cần **tổng hợp/Group by đúng cấp độ** trước rồi mới Join.

Một phép Group by có thể loại đi nhãn instance/route không được giữ lại; sau khi mất nhãn, một bước Organize không thể **khôi phục thông tin gốc** bằng cách đổi tên cột.

## 12. Những transformation thường gây hiểu nhầm khi debug

| Transformation | Mục đích phổ biến | Cần kiểm chứng đầu vào/đầu ra |
| --- | --- | --- |
| **Labels to fields** | Đưa labels của series thành các trường | Tên label, khóa, số hàng, cách hợp nhất |
| **Join by field** | Ghép frames theo field chung | Khóa join, join mode, hàng bị mất hoặc nhân |
| **Merge** | Hợp nhất data frames theo quy tắc hỗ trợ | Trường nào trùng, cách ghép và ý nghĩa dòng |
| **Filter fields by name** | Giữ/loại fields theo tên/regex | Field quan trọng có bị lọc mất không |
| **Filter data by values** | Giữ/loại các hàng/điểm thỏa điều kiện | Giá trị 0, null, biên ngưỡng |
| **Organize fields** | Ẩn, đổi tên, sắp xếp cột | Field bị ẩn hay thực sự đã bị loại ở bước trước |
| **Add field from calculation** | Tạo trường tính toán mới | Đúng hai operands, thứ tự, đơn vị và NaN |
| **Reduce** | Rút nhiều điểm thành giá trị tổng hợp | Last/Max/Mean/Total khác ý nghĩa |
| **Group by** | Tổng hợp theo một hay nhiều khóa | Có cộng gộp nhầm cluster/service/route không |
| **Convert field type** | Chuyển field sang number/string/time... | Giá trị parse được không; null phát sinh ở đâu |
| **Rename by regex** | Đổi tên field theo quy luật | Regex có đổi nhầm fields hoặc trùng tên không |
| **Prepare time series** | Chuẩn hóa cấu trúc cho dữ liệu thời gian | Timestamp, các series và nhãn còn đúng không |

Không phải mọi transformation xuất hiện trong mọi phiên bản hoặc áp dụng được cho mọi kiểu data frame. Khi một bước báo “cannot apply” hoặc không có output, trước tiên kiểm tra **shape/type** đầu vào và điều kiện của transformation.

### 12.1. Chỉ số đếm để phát hiện lỗi

Sau mỗi bước, hỏi:

- **Số frames:** đã thay đổi chưa?
- **Số fields:** tăng/giảm vì rename, pivot hay filter?
- **Số rows:** có rơi hàng hoặc nhân bản?
- **Số nhãn phân biệt:** service/cluster/route còn không?
- **Số điểm thời gian:** reduce hay join đã làm mất time dimension?

Một bước có thể giữ nguyên số rows nhưng đổi giá trị sai. Do vậy, kiểm tra **giá trị mẫu cụ thể** luôn cần đi cùng kiểm tra kích thước.

## 13. Dữ liệu từ Prometheus: khám phá theo metric và labels thật

Trong Explore Prometheus, có thể dùng truy vấn minh họa:

~~~promql
sum by (service, environment) (
  rate(
    http_requests_total{
      environment="production",
      service=~"checkout|payment|inventory"
    }[5m]
  )
)
~~~

Nếu Data frame sau transformations mất field `environment`, kiểm tra:

1. Query gốc có còn nhãn `environment` không?
2. Có sử dụng `sum` không có `by` ở một bản query khác không?
3. `Labels to fields` có chọn đúng cách chuyển metadata không?
4. `Organize fields` có ẩn cột môi trường không?
5. `Filter fields by name` có loại nó không?

**Tuyệt đối không thay `environment="production"` bằng một UI label cố định rồi coi đó là bằng chứng query đã lọc đúng production.** Cần kiểm tra request sau interpolation.

### 13.1. Instant vs Range ảnh hưởng data frames

Một query Prometheus dạng:

~~~promql
sum by (service) (
  rate(http_requests_total{environment="production"}[5m])
)
~~~

ở **Instant mode** thường tạo một giá trị tại thời điểm đánh giá cho mỗi service, trong khi **Range mode** tạo nhiều điểm theo thời gian.

Nếu chuyển query format mà không thay transformations, các bước Join/Reduce/Prepare time series có thể không còn nhận dạng cũ. Khi lỗi vừa xuất hiện sau thay Instant ↔ Range, kiểm tra **frame shape trước** khi nghi ngờ phép tính.

### 13.2. Lỗi nhiều giá trị của biến

Khi dashboard variable `service` cho phép Multi-value, cú pháp minh họa:

~~~promql
sum by (service) (
  rate(
    http_requests_total{
      environment="production",
      service=~"${service:regex}"
    }[$__rate_interval]
  )
)
~~~

Nếu dùng exact matcher `service="$service"` khi chọn hai giá trị, query có thể rỗng dù backend có cả hai services. **Không thể sửa lỗi này bằng transformation** vì nó xảy ra ở **lớp query interpolation** trước khi dữ liệu đến Grafana panel.

## 14. Loki: đếm log hay xem log gốc?

Một bảng log có thể nhận trường `Time`, `line`, `level`, `service_name` và `trace_id` nếu pipeline parser/format hỗ trợ. Trước khi dùng transformations:

- Xác minh log stream labels và các trường được parse thật.
- Kiểm tra filter nội dung log đã loại dòng nào.
- Phân biệt số **dòng log** và số **request**.
- Kiểm tra time range, tenant, quyền và retention.

### 14.1. Ví dụ LogQL metric query

~~~logql
sum by (service_name) (
  count_over_time(
    {environment="production",service_name=~"checkout|payment"} |= "timeout" [5m]
  )
)
~~~

Kết quả mang đơn vị **số dòng log khớp trong cửa sổ 5 phút**. Nếu một transformation sau query đổi field name thành “Timeout requests”, đó chỉ là tên hiển thị; nó **không biến log count thành request count**.

### 14.2. Ví dụ lọc mất trace ID

Một raw log query:

~~~logql
{environment="production",service_name="checkout"} |= "ERROR"
~~~

có thể cho Table chứa `trace_id` nếu log có trường ấy. Nếu transformation **Organize fields** ẩn `trace_id` hoặc **Filter fields by name** loại nó, người trực có thể nghĩ không có liên kết sang Tempo.

Hãy so **raw log và frame trước transformation**. Một trace ID chỉ có ở một số log vẫn là bằng chứng hạn chế: không tự suy rằng mọi request đều có trace.

### 14.3. Query log trống khác Filter transformation trống

Một LogQL query có `|= "ERROR"` có thể trả 0 dòng vì không có message khớp trong phạm vi. Nếu Query trả 200 log lines nhưng một transformation chỉ giữ `level="ERROR"` và output bằng 0, đó là **kết quả của điều kiện transformation**, không phải “Loki không có log”.

Kiểm tra **cả hai bộ lọc**: filter đã được áp ở LogQL và filter được áp sau đó trong Grafana.

## 15. Tempo: traces thường cần cách xem riêng

TraceQL minh họa:

~~~traceql
{ resource.service.name = "checkout" }
~~~

Tempo thường trả kết quả tìm traces/spans phù hợp với plugin và API. Kết quả không mặc nhiên là một time series dạng Time/Value để xử lý bằng tất cả transformations của Time series.

Nếu muốn hiển thị một Table có `traceID`, `duration`, `service` hoặc status của spans:

1. Kiểm tra plugin đã trả **fields nào và kiểu gì**.
2. Nếu chuyển kiểu duration, xác nhận đơn vị giây/mili giây.
3. Nếu join với dữ liệu khác, xác định khóa ghép có ngữ nghĩa thật, ví dụ trace ID đã được truyền từ log.
4. Nếu transformation ẩn trace ID, giữ cách mở trace phù hợp khi điều tra.
5. Không dùng một Table trace search bị giới hạn số kết quả làm **số request thực tế**.

Một trace không xuất hiện có thể do sampling, search limits, retention, thiếu instrumentation, sai resource attribute, tenant hoặc quyền. Tạm tắt transformation trong một panel không khôi phục traces mà backend chưa lưu.

### 15.1. Liên kết metrics → logs → traces

~~~text
Prometheus: HTTP 5xx theo service/route tăng
    ↓
Grafana: kiểm tra query và các transformations của panel
    ↓
Loki: log ERROR cùng service, environment và time range
    ↓
Log có trace_id (nếu thu thập)
    ↓
Tempo: mở trace thật để xem spans và dependency
~~~

Đường điều tra chỉ hoạt động nếu **data source UID, quyền, tenant, labels và trace context** khớp. Không cố tạo link tới trace ID không có trong dữ liệu.

## 16. Khi không có dữ liệu: lỗi ở đâu?

Một transformation có thể xuất frame rỗng. Nhưng bản thân frame rỗng không cho biết nguyên nhân.

| Hiện tượng | Phân biệt cần làm | Bước tiếp theo |
| --- | --- | --- |
| Query trả **0 rows/series** | Không có mẫu phù hợp, filter sai hay quyền? | Explore, labels, time range, query errors |
| Query có rows, Filter trả 0 | Điều kiện Filter có loại hết không? | Debug/tạm disable Filter |
| Query A/B có dữ liệu, Join trả 0 | Khóa có khớp và join mode đúng không? | So hai phía, key và type |
| Một field bị Organize ẩn | Field vẫn tồn tại ở output trước Organize? | Xem config visibility |
| **Null** sau outer join | Thiếu giá trị một phía, không phải auto 0 | Kiểm tra nguồn và join semantics |
| **NaN/Inf** trong calculated field | Chia 0, giá trị không hợp lệ hoặc type sai | Kiểm tra operands và quy ước phép tính |
| Query **error/timeout** | Không phải một phép đo 0 | Kiểm tra lỗi backend/permission |
| Trên Stat chỉ hiện giá trị cũ | Reduce chọn Last not null? Dữ liệu còn tươi? | Xem timestamp, telemetry quality |
| Visualization ẩn một series | Có phải do legend/overrides? | Kiểm tra visibility và data frame |

### 16.1. Prometheus up có 0 khác absent series

~~~promql
up{job="checkout"}
~~~

`up=0` là một mẫu phản ánh scrape target thất bại. **Không có series `up`** có thể do target bị loại khỏi phạm vi, dữ liệu stale, selector sai hoặc backend thiếu dữ liệu. Một transformation điền null bằng 0 có thể khiến hai trường hợp bị đánh đồng.

Để kiểm tra có mẫu trong cửa sổ:

~~~promql
count_over_time(
  up{job="checkout",instance="api-1:9090"}[5m]
)
~~~

Hàm đếm **mẫu up có mặt**, kể cả giá trị 0; nó không đếm riêng số scrape thành công. Khi không có mẫu, kết quả cũng có thể vắng series. Muốn phát hiện một target mong đợi biến mất cần có inventory hoặc kiểm tra absence đúng đối tượng.

### 16.2. Debug không phải lúc nào cũng “truy ngược” được dữ liệu

Nếu Query gốc đã dùng `sum without (instance)` hoặc `sum by (service)` để loại nhãn instance, một phép transformation không thể tự khôi phục instance bằng cách disable bước sau. Phải điều chỉnh **query gốc** nếu nhiệm vụ cần chi tiết mà query đã gộp mất.

Ngược lại, nếu query gốc có labels đầy đủ nhưng một Join/Organize loại đi, vấn đề nằm ở transformation. Việc phân biệt này giúp sửa **đúng lớp**.

## 17. Thao tác thử nghiệm có kiểm soát và hiệu năng

### 17.1. Chỉ thay một yếu tố

Để biết T3 có làm tỷ lệ sai hay không, giữ nguyên:

- Query A/B và Ref IDs.
- Data source UID.
- Absolute time range.
- Variables `environment`, `service`, `cluster`.
- Query step/cửa sổ khi có thể.
- Các transformations còn lại.

Sau đó **tắt riêng T3**, xem khác biệt, rồi bật lại. Nếu đồng thời đổi All thành một service hoặc từ 1 giờ sang 24 giờ, thay đổi kết quả không còn chỉ phản ánh T3.

### 17.2. Đừng nhầm disable với tối ưu tải backend

Tắt một phép Rename/Organize không nhất thiết giảm lượng dữ liệu Prometheus trả về. Trong một số trường hợp, transformations trên lượng lớn data frames có thể ảnh hưởng hiệu năng ở Grafana/browser; nhưng chi phí query backend vẫn cần đo độc lập.

Các dấu hiệu cần theo dõi:

- Thời gian query và số series backend trả.
- Số rows/fields đi vào bước transformations.
- Thời gian panel render hoặc độ trễ UI.
- Refresh interval, số panels/repeated rows cùng chạy.
- Sự thay đổi khi dashboard chọn Multi-value hoặc All.

Một phép giảm số rows **sau** backend query không nhất thiết làm **backend đọc ít dữ liệu hơn**. Nếu mục tiêu là tiết kiệm tải nguồn, nên đẩy điều kiện lọc/tổng hợp phù hợp vào query khi đúng ngữ nghĩa và bảo đảm quyền.

### 17.3. Khi panel có nhiều transformations

Nếu đã có 12–15 bước và rất khó debug:

1. Xác nhận mỗi bước thực sự cần thiết.
2. Gộp hoặc loại các bước thừa trong bản thử nghiệm, **sau khi** hiểu tác dụng.
3. Ưu tiên query có schema rõ ràng hơn khi backend tính được điều cần hỏi.
4. Đặt tên field nhất quán, tránh liên tục rename rồi regex match.
5. Document lý do của những bước join, fill và filter không hiển nhiên.

Không xóa toàn bộ transformations rồi xây lại theo phỏng đoán khi panel đang dùng cho vận hành.

## 18. Tình huống điều tra checkout: từ bảng sai tới nguyên nhân thật

**Bối cảnh giả định:** Một dashboard “Checkout errors” nhận metrics từ Prometheus, query A tính requests/s và query B tính 5xx/s theo service. Biến `service` đang chọn checkout, payment, inventory. Table chỉ có checkout và payment; ca trực lo inventory đã mất telemetry.

### Bước 1 — Ghi lại phạm vi

~~~text
Dashboard: Checkout errors
Time range: 2026-12-08 14:00–14:30 (UTC+7) [minh họa]
Environment: production
Service: checkout, payment, inventory
Data source: metrics-prod [UID minh họa]
Queries: A=requests/s, B=HTTP 5xx/s
Transforms: Labels to fields -> Join -> Calculate -> Filter -> Organize
~~~

Không phải dữ liệu đo thực; mọi tên UID và thời gian chỉ minh họa cho cách ghi biên bản.

### Bước 2 — Xem raw Query A và B

Ví dụ nhận được:

~~~text
A: checkout 120; payment 40; inventory 60  (requests/s)
B: checkout 6;   payment 1                (HTTP 5xx/s)
~~~

Như vậy inventory **có ở Query A nhưng chưa có ở B**. Chưa được kết luận inventory có lỗi bằng 0 hay mất telemetry.

### Bước 3 — Debug Join

T2 đang dùng kiểu inner join theo `service` nên kết quả chỉ còn checkout và payment. Tạm disable T2 và so các input frames, sau đó bật lại.

**Kết luận kỹ thuật:** Hàng inventory không hiện là hệ quả của phép ghép theo khóa không có ở cả hai phía.

### Bước 4 — Xác định thiết kế mong muốn

Nếu bảng cần **tất cả service có traffic**, chọn cách join giữ cả các khóa từ Query A (nếu phiên bản hỗ trợ), có thể hiển thị null cho 5xx/s inventory.

Nếu bảng chỉ cần **service có đủ A và B**, giữ inner join nhưng đổi title cho rõ giới hạn.

Không tự điền null bằng 0 chỉ vì muốn một bảng trông “đẹp”.

### Bước 5 — Debug Calculate

Với checkout: `6 / 120 × 100 = 5%`; payment: `1 / 40 × 100 = 2,5%`. Nếu Table hiện 500% và 250%, kiểm tra phép nhân 100 và unit của field.

Đối chiếu với một PromQL tỷ lệ thực hiện trực tiếp trên nguồn tương đương để phát hiện công thức sai trong transformation.

### Bước 6 — Debug Filter

T4 chỉ giữ rows có `error_percent >= 5`. Sau bước này payment 2,5% biến mất, dù B đã có giá trị. Tạm tắt Filter làm payment xuất hiện lại.

**Kết luận kỹ thuật:** Sau T2 inventory bị loại do Join; sau T4 payment bị loại do Filter. Hai hàng “biến mất” ở **hai bước khác nhau**, không phải vì Prometheus không có data của cả hai.

### Bước 7 — Sửa title và đường drilldown

Nếu mục tiêu chỉ hiển thị nhóm có tỷ lệ lỗi cao:

~~~text
Title: Service có HTTP 5xx rate >= 5% trong khoảng đã chọn
Note: Các service không xuất hiện không mặc nhiên có tỷ lệ 0%.
~~~

Với checkout vượt ngưỡng, mở Time series xác định khi nào lỗi tăng, dùng Explore Loki tìm log ERROR và Tempo nếu có trace ID. Không dùng màu cảnh báo của bảng làm kết luận root cause.

### Bước 8 — Khôi phục trạng thái và xác minh

Bật lại các transformations đã tắt, áp dụng sửa đổi đã thống nhất, kiểm tra input/output toàn chuỗi, lưu theo quy trình và mở lại dashboard. Nếu không đủ quyền hoặc dữ liệu thử, ghi **NOT TESTED** thay vì PASS.

## 19. Bài thực hành: kiểm tra và tạm tắt từng phép biến đổi

**Điều kiện:** Một Grafana lab được phép chỉnh sửa panel, có data source Prometheus tương thích. Nếu không có metrics thật, người học có thể mô phỏng bảng đầu vào bằng nguồn dữ liệu thử phù hợp, nhưng phải ghi rõ phần không kiểm chứng được trên backend. Có thêm Loki/Tempo là lợi thế, không bắt buộc cho mọi bước.

### Phần A — Thiết lập dữ liệu nguồn

1. Tạo Query A trả requests/s theo `service`, Query B trả HTTP 5xx/s theo `service` từ metric thật trong lab.
2. Chọn khung thời gian tuyệt đối có traffic.
3. Xác nhận UID, Ref IDs, labels và hình dạng frames.
4. Ghi hai bảng kết quả thô trong Explore/Inspect trước transformations.
5. Đánh dấu service có mặt ở A nhưng vắng ở B, nếu có.

### Phần B — Thử một chuỗi transformations

6. Dùng các phép chuyển labels thành fields/chuẩn hóa bảng khi cần.
7. Dùng Join theo `service`. Ghi số rows trước và sau.
8. Tạo trường tỷ lệ lỗi theo công thức `100 × 5xx/s / requests/s`.
9. Thêm Filter chỉ giữ tỷ lệ lỗi >= một mốc minh họa, ví dụ 5%.
10. Dùng Organize fields để đổi tên hoặc ẩn cột phục vụ hiển thị.
11. Chụp lại (bằng ghi chú hoặc công cụ lab) schema và một hàng mẫu sau mỗi bước.

### Phần C — Debug và disable

12. Chọn transformation Filter và tạm tắt nếu phiên bản hỗ trợ.
13. Kiểm tra những service nào xuất hiện lại, xác định lý do.
14. Bật lại Filter, sau đó tạm tắt Join ở bản thử nghiệm.
15. Xem những phép sau Join có báo thiếu field không; giải thích phụ thuộc schema.
16. Khôi phục Join và Filter, kiểm tra toàn chuỗi một lần nữa.
17. Nếu bản Grafana không cho disable riêng lẻ, dùng bản panel thử có thể hoàn nguyên và ghi **NOT SUPPORTED** cho thao tác toggle, không xóa bừa bước trong panel gốc.

### Phần D — Kiểm tra giá trị và đơn vị

18. Với checkout giả định có 120 requests/s, 6 HTTP 5xx/s, tính tỷ lệ bằng tay.
19. Chỉnh sai phép nhân 100 trong bản lab có kiểm soát rồi kiểm tra hệ quả, sau đó sửa lại.
20. Thử trường hợp mẫu số 0 hoặc không có series; ghi khác biệt giữa 0, null, NaN và No data.
21. Thử Reduce Last và Max trên một chuỗi có spike để thấy khác biệt câu hỏi.

### Phần E — Logs và traces

22. Trong Explore Loki, tìm log ERROR cho cùng service/time range; phân biệt bộ lọc LogQL với Filter transformation sau query.
23. Nếu Table có trường `trace_id`, thử ẩn nó bằng Organize và chứng minh field có còn ở input trước bước đó không.
24. Nếu có trace ID thật và quyền Tempo, mở trace tương ứng. Nếu không tìm thấy trace, ghi sampling/retention/query/tenant là các giả thuyết cần kiểm tra.

### Phần F — Nghiệm thu sau khi Save

25. Khôi phục hoặc sửa đúng chuỗi transformations đã thống nhất; không để bước nào bị tắt do sơ suất.
26. Kiểm thử biến một service, nhiều service và All nếu dashboard hỗ trợ.
27. Kiểm tra dưới role Viewer và mở lại dashboard sau Save.
28. Ghi rõ PASS/FAIL/NOT TESTED cho từng bước và đính kèm số liệu đối chiếu không nhạy cảm.

### Bảng nghiệm thu

| Kiểm tra | Bằng chứng | Kết quả |
| --- | --- | --- |
| D0 | Query A/B và schema trước transformations được xác minh | PASS / FAIL / NOT TESTED |
| T1 | Labels/fields đã chuyển đúng | PASS / FAIL / NOT TESTED |
| T2 | Join mode và key không làm mất/nhân hàng ngoài ý định | PASS / FAIL / NOT TESTED |
| T3 | Error rate khớp công thức và đơn vị | PASS / FAIL / NOT TESTED |
| T4 | Filter loại đúng hàng theo điều kiện | PASS / FAIL / NOT TESTED |
| T5 | Organize/visibility không ẩn field bắt buộc | PASS / FAIL / NOT TESTED |
| Disable | Tắt/bật có kiểm soát, xác định tác dụng | PASS / FAIL / NOT TESTED |
| Query inspector | Data source, variable, time range, errors đúng | PASS / FAIL / NOT TESTED |
| Missing data | Không nhầm 0, null, absent và query error | PASS / FAIL / NOT TESTED |
| Save/reload | Cấu hình cuối được phục hồi và hoạt động | PASS / FAIL / NOT TESTED |

## 20. Câu hỏi tự đánh giá và gợi ý

### Câu 1

Một Table có 3 service ở Query A nhưng chỉ 2 service sau Join. Có thể kết luận service thứ ba không có traffic không?

**Gợi ý:** Không. Cần kiểm tra kiểu join, khóa và dữ liệu Query B; nếu Query A đã có traffic thì hàng bị mất sau Join không phủ định dữ liệu A.

### Câu 2

Tạm tắt Filter và các hàng có lỗi bằng 0 xuất hiện lại. Có cần xóa Filter vĩnh viễn?

**Gợi ý:** Tùy mục đích. Bảng “Top service đang có lỗi” có thể cần Filter; bảng “Tình trạng tất cả service” không nên âm thầm loại các hàng mà người trực kỳ vọng thấy.

### Câu 3

Tắt transformation Add field from calculation, một bước Filter phía sau không còn hoạt động. Vì sao?

**Gợi ý:** Filter phụ thuộc field tính toán mà bước vừa tắt tạo ra. Đây là **phụ thuộc schema trong pipeline**, không có nghĩa Prometheus mất metric.

### Câu 4

Một Reduce Last cho 0 trong khi Time series trước Reduce từng có spike 12. Query có sai không?

**Gợi ý:** Chưa chắc. Last và Max trả lời hai câu hỏi khác nhau. Nếu mục tiêu “Có từng xảy ra spike không?”, Last có thể không phù hợp.

### Câu 5

Một Table hiển thị 500% thay vì 5%. Đổi unit percent có đủ để sửa?

**Gợi ý:** Không. Kiểm tra thang 0–1 hay 0–100, phép nhân 100, chọn tử/mẫu và field mapping; unit chỉ đổi trình bày.

### Câu 6

Một cột `trace_id` không hiện trong Table. Có thể kết luận logs không có trace context không?

**Gợi ý:** Chưa thể. Kiểm tra raw logs, parser, Filter fields và Organize fields trước. Ngay cả khi tìm được trace ID, cần kiểm tra quyền Tempo và sampling.

### Câu 7

Tắt transformation Filter có làm Prometheus chạy query nhẹ hơn không?

**Gợi ý:** Không tự động. Query backend thường vẫn cần thực thi và trả data; để giảm tải nguồn phải tối ưu PromQL, scope và khung thời gian phù hợp.

## 21. Những lỗi thường gặp và cách khắc phục

| Sai lầm | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Chỉ nhìn visualization để tìm lỗi | Không biết dữ liệu bị mất ở lớp nào | Xem D0 và input/output từng transform |
| Dùng Table view rồi gọi đó là raw response | Có thể đã áp transformations | Đọc rõ chế độ Inspect và đối chiếu Explore |
| Tắt cùng lúc ba transformations | Không cô lập nguyên nhân | Tắt một bước mỗi lần, ghi trạng thái |
| Xóa transformation để thử trên production | Rủi ro mất logic cần thiết | Dùng toggle hoặc bản panel thử được phép sửa |
| Quên bật lại trước Save | Dashboard bị lưu sai trạng thái | Checklist cuối và mở lại xác minh |
| Tắt Join khiến Calculate lỗi rồi kết luận backend hỏng | Downstream phụ thuộc schema Join | Kiểm tra field đầu vào của Calculate |
| Inner join làm biến mất service rồi coi là không traffic | Kết luận sai dữ liệu | So input A/B, lựa chọn join mode đúng mục đích |
| Join chỉ theo service khi có hai environments | Nhân/gắn sai hàng | Dùng khóa đầy đủ và scope đồng nhất |
| Filter giá trị > 0 rồi title “Tất cả services” | Người xem tưởng có đầy đủ | Đổi title hoặc đổi điều kiện lọc |
| Đổi tên field trước khi rule theo tên dùng nó | Rule ngừng khớp | Kiểm tra tên sau mỗi phép đổi |
| Dùng Total của rate làm request count | Sai đơn vị | Dùng phép tính theo cửa sổ đúng semantics |
| Nhân 100 hai lần | Tỷ lệ lỗi hiển thị 500% | Tính lại bằng tay, kiểm tra 0–1 và 0–100 |
| Đổi unit để “sửa” công thức sai | Dữ liệu gốc vẫn sai | Sửa calculation/query |
| Null sau join bị đổi thành 0 vô điều kiện | Che dữ liệu thiếu | Xác minh ngữ nghĩa và quality telemetry |
| Tưởng Query B còn chạy khi đã disabled | Mất tín hiệu lỗi | Kiểm tra Ref ID/request |
| Tưởng tắt transformation đồng nghĩa tắt alert | Bỏ sót logic cảnh báo riêng | Kiểm tra Grafana Alerting độc lập |
| Kết luận Tempo không có trace vì Table ẩn trace_id | Nhầm mất hiển thị với mất telemetry | Kiểm tra field gốc, logs và TraceQL |
| Chạy lại với time range live thay đổi | Kết quả không so được | Dùng khung tuyệt đối trong quá trình debug |
| Chỉ thử một service, không thử All | Join/filter lỗi khi tăng số series | Test single/multi/All và labels |
| Đưa kết quả lỗi/No data thành màu xanh | Che sự cố quan sát | Xử lý trạng thái thiếu dữ liệu riêng |

## 22. Checklist trước khi chia sẻ hoặc bàn giao

- [ ] Đã xác nhận Service, Environment, Data source UID và quyền tương ứng.
- [ ] Đã ghi Query Ref IDs, query sau nội suy, time range và query mode.
- [ ] D0 có schema và số rows/series được kiểm tra bằng công cụ phù hợp.
- [ ] Mỗi transformation có mục tiêu nghiệp vụ rõ và thứ tự được giải thích.
- [ ] Có ghi input/output cho những bước biến đổi làm thay đổi cardinality, schema hoặc giá trị.
- [ ] Đã kiểm tra keys và join mode, không vô tình gộp nhầm environment/cluster.
- [ ] Calculated fields khớp công thức và đơn vị; kiểm tra trường hợp denominator 0.
- [ ] Reduce dùng calculation đúng câu hỏi vận hành.
- [ ] Filter không âm thầm loại nhóm mà title nói là “tất cả”.
- [ ] Organize/overrides không ẩn field quan trọng khỏi Table/tooltip.
- [ ] Mọi phép tạm disable đã được bật lại hoặc thay thế bằng cấu hình được review.
- [ ] Đã thử null, absent series, No data và lỗi query; không ép tất cả về 0.
- [ ] Đã đối chiếu dữ liệu nguồn trong Explore với UID/time range/tenant phù hợp.
- [ ] Đã xem trường hợp biến Multi-value/All và biến phụ thuộc.
- [ ] Link sang logs/traces không dùng ID giả hoặc lộ secrets.
- [ ] Dashboard được Save theo đúng quyền và mở lại thành công.
- [ ] Nếu provisioned, thay đổi đã được thực hiện tại nguồn quản lý.
- [ ] Các phép thử chưa chạy được đánh dấu NOT TESTED, không ghi PASS.

## 23. Ghi nhớ

**Muốn biết dữ liệu sai ở đâu, hãy kiểm tra từng ranh giới “input → transformation → output”, không chỉ nhìn biểu đồ cuối.** Query backend, data frame, phép ghép, phép tính, bộ lọc, field overrides và visualization là những lớp khác nhau. Một hàng biến mất sau Join hay Filter **không chứng minh** Prometheus không còn metric; một trường bị Organize ẩn **không chứng minh** Loki không có log; một trace không thấy trong Table **không chứng minh** Tempo chưa từng lưu trace tương ứng.

**Tạm vô hiệu hóa một transformation là phép thử để cô lập nguyên nhân, không phải hành động sửa lỗi mặc định.** Giữ ổn định time range, variables và queries, tắt một bước, đọc output, sau đó bật lại hoặc sửa đúng logic và kiểm tra toàn chuỗi. Trong dashboard Grafana dùng cho quan sát và điều tra sự cố, sự chính xác của dữ liệu cùng khả năng giải thích **vì sao một hàng hoặc giá trị xuất hiện** quan trọng hơn một Table trông gọn hay một Stat luôn có màu xanh.
