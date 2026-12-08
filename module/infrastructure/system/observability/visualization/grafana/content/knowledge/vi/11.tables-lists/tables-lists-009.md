# Giới hạn số nhóm và xử lý phần còn lại có chủ đích

> **Chương:** Bảng và danh mục  
> **Module:** OBSERVABILITY_VISUALIZATION_GRAFANA  
> **Phạm vi:** Thiết kế dashboard Grafana để truy vấn và trực quan hóa metrics, logs, traces từ Prometheus, Loki, Tempo hoặc nguồn tương thích. Bài này tập trung vào quyết định **hiển thị bao nhiêu nhóm trong Table/Bar chart/Bar gauge**, **xếp hạng theo chỉ số nào**, **xử lý các nhóm không được hiển thị ra sao**, và cách giữ đúng tổng, tỷ lệ, ngữ cảnh sự cố trong Explore, panels, variables và transformations.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích vì sao một bảng hàng nghìn dòng không giúp trực ca tốt hơn một bảng **Top N có mục tiêu rõ**.
2. Phân biệt **giới hạn số hàng chỉ ở giao diện**, **lọc Top N ở query/backend** và **gộp phần còn lại thành Other**.
3. Chọn tiêu chí xếp hạng phù hợp với câu hỏi điều tra: traffic, lỗi tuyệt đối, tỷ lệ lỗi, latency, mức tiêu thụ tài nguyên.
4. Tính đúng **Other = Total − tổng các nhóm Top N** đối với **đại lượng có tính cộng gộp phù hợp**, không áp dụng công thức này tùy tiện cho percentile, ratio hoặc số lượng phân biệt.
5. Viết PromQL **topk()**, **bottomk()**, **sum by()** và một query riêng cho phần còn lại; giải thích sự khác nhau giữa instant và range query.
6. Dùng Grafana Table, Bar gauge hoặc Bar chart với **Sort**, **Limit**, **Reduce**, **Organize fields** và các phép biến đổi phù hợp mà không nhầm giới hạn hiển thị với dữ liệu nguồn.
7. Phân tích ảnh hưởng của **ties**, group labels, series biến mất, cardinality, query step và biến dashboard đến kết quả.
8. Kiểm tra với Explore và số liệu tổng trước khi dùng bảng Top N để xử lý sự cố; biết cách drill down vào nhóm đang nằm trong Other.
9. Vận dụng nguyên tắc tương tự cho LogQL trong Loki và trace search trong Tempo, đồng thời nhận diện giới hạn đặc thù của mỗi loại dữ liệu.

**Câu hỏi dẫn đường:** “Người xem cần thấy **nhóm nào**, vì sao chúng được chọn, và **những nhóm bị ẩn có còn được tính đúng và có thể điều tra được không**?”

## 2. Vấn đề: quá nhiều nhóm, quá ít thông tin

Một dashboard vận hành có thể có hàng trăm service, route, region, instance, cluster, namespace hoặc error type. Một bảng cho mọi kết quả thường gặp những vấn đề:

- Người xem phải cuộn lâu mới tìm thấy nhóm gây ảnh hưởng lớn.
- Các dòng ít lưu lượng chiếm nhiều không gian hơn các lỗi ảnh hưởng người dùng.
- Chi phí truy vấn, xử lý và render tăng khi số nhóm/series lớn.
- Các nhóm mới sau deployment bị lẫn trong một danh sách dài.
- Bảng được sắp theo tên hoặc thời điểm thay vì mức ảnh hưởng, gây hiểu nhầm thứ tự ưu tiên.
- Nếu chỉ hiển thị Top N mà không nói gì về phần còn lại, người xem có thể tưởng Top N là **toàn bộ hệ thống**.

Giới hạn là một **quyết định thiết kế thông tin**, không chỉ là tùy chọn hiển thị. Một bảng có tiêu đề **“Top 5 route theo traffic 5 phút gần nhất”** trả lời câu hỏi khác với bảng **“Top 5 route theo số lỗi 5xx trong 1 giờ”**.

### 2.1. Ví dụ dữ liệu minh họa

Trong một cửa sổ 5 phút, hệ thống checkout ghi nhận số request và lỗi 5xx như sau:

| Route đã chuẩn hóa | Tổng request | Lỗi 5xx | Tỷ lệ lỗi |
|---|---:|---:|---:|
| /checkout | 420 | 2 | 0,48% |
| /products | 250 | 5 | 2,00% |
| /search | 130 | 0 | 0,00% |
| /cart | 90 | 9 | 10,00% |
| /login | 60 | 3 | 5,00% |
| /payment | 30 | 6 | 20,00% |
| /health | 20 | 3 | 15,00% |
| **Tổng** | **1.000** | **28** | **2,80%** |

Nếu chọn **Top 5 theo tổng request**, các route được hiển thị là /checkout, /products, /search, /cart và /login:

- Tổng của Top 5: **950 request**, **19 lỗi**.
- Phần còn lại: **50 request**, **9 lỗi** từ /payment và /health.
- **Other chiếm 5% traffic nhưng 32,14% số lỗi** của toàn hệ thống.
- Tỷ lệ lỗi Top 5 tính đúng theo tổng: **19/950 = 2%**.
- Tỷ lệ lỗi Other: **9/50 = 18%**, cao hơn rất nhiều.
- Tỷ lệ lỗi toàn bộ: **28/1.000 = 2,8%**.

**Nếu chỉ nhìn Top 5 traffic và bỏ Other, ta sẽ bỏ qua hai route có tỷ lệ lỗi cao và không thấy được 9/28 lỗi.** Đây là lý do phải quyết định cách xử lý phần còn lại **theo mục đích điều tra**, không chỉ chọn N vì giao diện vừa đủ chỗ.

## 3. Ba quyết định độc lập khi giới hạn nhóm

### 3.1. Chọn thứ hạng: Top theo tiêu chí gì?

“Top” cần được diễn giải đầy đủ:

| Mục tiêu | Tiêu chí xếp hạng | Rủi ro nếu chọn sai |
|---|---|---|
| Tìm nơi có tải lớn | Request count hoặc requests/s | Bỏ qua route ít request nhưng tỷ lệ lỗi cao |
| Tìm nơi gây nhiều lỗi nhất | Số lỗi 5xx hoặc errors/s | Không thấy vấn đề về latency không gây lỗi |
| Tìm route có tỷ lệ lỗi cao | Errors / requests, có ngưỡng traffic tối thiểu | Một route chỉ có 1 request lỗi có thể đứng đầu 100% |
| Tìm bottleneck theo latency | p95/p99 được tính đúng cho từng nhóm | Percentile nhiễu khi lượng request thấp |
| Tìm instance dùng CPU lớn | CPU utilization hoặc CPU usage theo metric đúng | Xếp theo usage mà bỏ qua core count/mức giới hạn |
| Tìm tài nguyên sắp cạn | Free bytes thấp nhất (Bottom N) | Top của free bytes chọn những nơi còn rất nhiều chỗ |
| Tìm log lỗi tập trung | Error log count/rate theo service/namespace | Log entries không đồng nhất với request lỗi |

Hãy nêu rõ **chỉ số**, **cửa sổ tính**, **môi trường** và **cách xử lý nhóm bằng nhau**.

### 3.2. Chọn N: hiển thị bao nhiêu nhóm?

Không có N lý tưởng cho mọi dashboard. Có thể bắt đầu với **5 hoặc 10** khi thiết kế một bảng tổng quan, rồi điều chỉnh theo:

- Kích thước panel, thiết bị sử dụng và thời gian ra quyết định.
- Số nhóm thực tế và mức độ tập trung của phân phối.
- Mức bao phủ của Top N so với Total.
- Rủi ro nhóm ít traffic nhưng ảnh hưởng lớn.
- Cách thao tác đi sâu vào nhóm bị ẩn.
- Chi phí query/backend và nhu cầu lưu vết.

**N không thay thế tiêu chí bao phủ.** Một Top 5 có thể chiếm 99% request ở hệ thống A, nhưng chỉ 20% ở hệ thống B. Với hệ thống B, nhóm Other rất lớn và việc chỉ xem năm nhóm có thể không đủ.

### 3.3. Chọn cách xử lý phần không được hiển thị

Có ba cách hợp lý, tùy câu hỏi:

1. **Hiển thị nhóm Other được tính đúng**: phù hợp tổng request, tổng errors, dung lượng... khi đại lượng có thể cộng.
2. **Ẩn nhưng ghi rõ độ bao phủ**, ví dụ “Top 10 bao phủ 84% traffic; còn 16% chưa hiển thị”, kèm đường Explore để xem tất cả.
3. **Không giới hạn** ở bảng phục vụ phân tích chuyên sâu hoặc khi mọi nhóm đều quan trọng; dùng filter, pagination hay drill-down để kiểm soát khả năng đọc.

Không nên tự động gộp mọi phần còn lại thành một “Other” có vẻ hợp lệ nếu các đại lượng **không thể cộng hoặc cần trọng số**.

## 4. Một nhóm là gì? Xác định labels trước khi đếm

Trong Prometheus, “nhóm” thường được tạo bằng một tập labels. Với HTTP requests, đó có thể là **service**, **route**, **status_code**, **region** hoặc tổ hợp của chúng.

Ví dụ:

~~~promql
sum by (route) (
  rate(http_requests_total{
    service="checkout", environment="prod"
  }[5m])
)
~~~

Query giả định metric counter **http_requests_total** với các labels **service**, **environment**, **route**. Tên/nhãn chỉ là ví dụ; phải xác minh instrumentation thực trong Explore.

Ở đây, mỗi **route** tạo một series tốc độ request/giây. Những labels không nằm trong **by (route)** được tổng hợp giữa các series phù hợp. Vì vậy:

- Nếu có nhiều instance cùng phục vụ một route, chúng được cộng vào cùng route.
- Nếu muốn tách theo vùng, dùng **sum by (region, route)**; lúc này “nhóm” là **cặp region–route**, không còn chỉ là route.
- Nếu query vô tình giữ cả **instance** hoặc **pod**, Top 5 có thể chọn năm pods thay vì năm routes.
- Nếu route label chứa URL cụ thể như /users/123 và /users/456, cardinality tăng mạnh. Cần chuẩn hóa theo **route template** như /users/{id} từ instrumentation nếu có.

**Sai định nghĩa nhóm sẽ dẫn tới Top N sai ngay cả khi phép toán và giao diện đúng.**

### 4.1. Không đánh đồng “Other” với “Unknown”

- **Other:** tập các nhóm **hợp lệ nhưng không được chọn vào Top N**.
- **Unknown / missing label:** dữ liệu thiếu nhãn phân loại, nhãn rỗng hoặc bị ghi sai.

Hai khái niệm khác nhau. Ví dụ nếu route label bị thiếu trên 20% request, “Unknown route” có thể cần được hiển thị riêng để chẩn đoán instrumentation. Không nên giấu lỗi chất lượng nhãn vào Other mà không cảnh báo.

## 5. Ba cách giới hạn trong Grafana

### 5.1. Giới hạn từ query/backend

Backend chỉ trả nhóm được chọn. Với Prometheus, ví dụ **topk()**:

~~~promql
topk(
  5,
  sum by (route) (
    rate(http_requests_total{
      service="checkout", environment="prod"
    }[5m])
  )
)
~~~

Ưu điểm:

- Giảm số series **được trả về cho mỗi lần đánh giá**, tùy loại query và backend.
- Nêu rõ tiêu chí xếp hạng trong expression.
- Có thể tái sử dụng trong Explore hoặc panel khác.

Hạn chế:

- Những nhóm không được trả về không còn trong dữ liệu đầu vào của panel.
- Nếu chỉ có Top N, transformations của Grafana **không thể tự phục hồi** giá trị đã bị loại.
- Top N trong Range query có thể thay đổi ở mỗi mốc, dẫn tới nhiều series xuất hiện trong toàn khoảng.
- Top N của một phép tính sai ngữ nghĩa vẫn là Top N sai.

### 5.2. Giới hạn tại transformations hoặc visualization

Một số phiên bản Grafana có phép biến đổi **Sort by**, **Limit**, **Filter data by values**, **Reduce** và **Organize fields**, với tên/vị trí cụ thể phụ thuộc phiên bản. Có thể:

1. Query trả bảng hoặc series đủ nhóm.
2. Sắp xếp theo trường giá trị dùng làm tiêu chí.
3. Giữ **N hàng** theo thứ tự.
4. Ẩn bớt cột phụ, định dạng đơn vị và tạo data links.

Ưu điểm: thuận tiện để tạo bảng từ query trả nhiều fields, ít phải sửa expression.

Hạn chế:

- **Giới hạn ở UI không nhất thiết giảm tải query backend**, vì nhiều hàng có thể đã được tải về.
- Nếu Reduce/Sort/Limit sai thứ tự, “Top 10” có thể là mười dòng đầu theo label chứ không phải mười nhóm có giá trị lớn nhất.
- Việc giới hạn hàng không tự sinh nhóm Other, không kiểm tra Total và không bảo vệ tính đúng của SLI.
- Một transformation có thể hoạt động trên **mỗi frame**, không nhất thiết toàn bộ datasource chung; phải quan sát đầu ra.

### 5.3. Pagination, cuộn bảng và giới hạn thực sự

**Pagination hoặc thanh cuộn** chỉ là cách xem nhiều hàng trên một màn hình. Nó **không tương đương** lọc Top N hay giảm số lượng dữ liệu query trả về.

| Kỹ thuật | Ít dòng thấy trên màn hình? | Backend có thể vẫn trả mọi nhóm? | Có tự tạo Other? |
|---|---|---|---|
| Query topk(5, ...) | Có | Backend vẫn phải tính đầu vào trước khi chọn Top | Không |
| Transform Sort + Limit | Có | Có, vì lọc sau query | Không |
| Table pagination | Có trên mỗi trang | Có | Không |
| Ẩn series/field khỏi view | Có | Có | Không |
| Query topk + query Total/Other riêng | Có | Tùy expressions | Có thể hiển thị Other được tính đúng |

**Không được** quảng bá một panel “tối ưu query” chỉ vì đã bật pagination; cần đo query time, số series và response từ datasource.

## 6. PromQL Top N: topk(), bottomk() và xếp hạng

### 6.1. topk chọn nhóm theo giá trị

Biểu thức:

~~~promql
topk(
  5,
  sum by (route) (
    rate(http_requests_total{
      service="checkout", environment="prod"
    }[5m])
  )
)
~~~

Ở một **thời điểm đánh giá**:

1. **rate** ước lượng request/giây từ counter trong cửa sổ 5 phút.
2. **sum by (route)** cộng traffic giữa các instance cho từng route.
3. **topk(5, ...)** chọn năm route có giá trị cao nhất.

Kết quả phù hợp bảng **Top 5 route theo request/s tại mốc cuối** khi chạy kiểu **Instant**. Trong bảng, cần thêm cột/tên biểu thị đơn vị **requests/s**, thời gian đánh giá và bộ lọc service/environment.

### 6.2. bottomk chọn những nhóm thấp nhất

Ví dụ tìm năm instance có dung lượng trống thấp nhất, giả sử metric có thật:

~~~promql
bottomk(
  5,
  node_filesystem_avail_bytes{
    mountpoint="/",
    fstype!="tmpfs"
  }
)
~~~

Ví dụ chỉ minh họa, chưa xét nhiều filesystem, labels thiết bị hoặc hệ thống có overlay. Trong môi trường thực, lọc đúng mountpoint, filesystem, instance và group trước khi xếp hạng.

**Bottom N không có nghĩa “kém nhất” nếu chưa xác định chiều ý nghĩa**. Với error rate, lớn nhất thường xấu; với free space, nhỏ nhất thường xấu.

### 6.3. Rủi ro hòa điểm và thứ tự không ổn định

Nếu nhiều nhóm có cùng giá trị ở ranh giới Top N:

- Những nhóm được chọn có thể thay đổi theo mẫu, nhãn và hành vi backend.
- Không nên dựa vào thứ tự tie để khẳng định nhóm nào “quan trọng hơn”.
- Trong một số bảng, thêm thứ tự phụ theo **route/service** giúp hiển thị dễ lặp lại, nhưng không thay đổi quy tắc lựa chọn Top N ở backend.
- Nếu quyết định quan trọng, ghi rõ có bao nhiêu nhóm bằng điểm quanh ranh giới và cân nhắc hiển thị thêm hoặc dùng điều kiện phân loại cố định.

Đừng gán ý nghĩa nguyên nhân cho thay đổi thứ hạng nhỏ do nhiễu đo lường.

### 6.4. Instant và Range có ngữ nghĩa khác nhau

**Instant query** thực hiện topk tại một mốc T: thường có không quá N series ở thời điểm đó.

**Range query** thực hiện biểu thức topk ở **nhiều mốc T**. Top 5 tại 10:00 có thể khác Top 5 tại 10:15, nên trong toàn bộ Time series panel có thể xuất hiện **hơn năm đường** (hợp của nhiều nhóm từng lọt Top 5). Một series có thể chỉ có điểm trong vài mốc và tạo đường đứt đoạn.

Nếu mục tiêu là **“năm route hàng đầu của cả một giờ, rồi xem lịch sử của đúng năm route đó”**, việc dùng topk trên từng mốc **không bảo đảm một danh sách cố định**. Cần xây phương pháp chọn tập route theo tiêu chí toàn khoảng, sau đó áp tập chọn ấy vào query lịch sử, ví dụ qua query/biến, recording rule hoặc quy trình chọn nhóm tách biệt tùy khả năng backend/Grafana.

**Ghi rõ chú thích:** “Top 5 tại mỗi điểm trong thời gian” khác “Lịch sử của 5 route đứng đầu toàn giờ”.

## 7. Nhóm Other đúng với số liệu có thể cộng

### 7.1. Công thức nguyên tắc

Với một hệ phân nhóm **đầy đủ, không trùng nhau** và đại lượng **có thể cộng**:

\[
\text{Other}=\text{Total}-\sum_{g \in \mathrm{TopN}} \text{Value}(g)
\]

Đơn vị và cửa sổ của **Total**, **TopN** và **Other** phải giống nhau. Ví dụ:

- Tất cả đều là **request/giây tính rate 5m** cho cùng service/env.
- Hoặc tất cả là **số request trong cùng khoảng 5 phút**.
- Không trừ request count khỏi request rate.
- Không dùng tổng ở một vùng nhưng Top N ở toàn vùng.
- Không trừ dữ liệu production khỏi Top N staging.

### 7.2. Query A — Top 5 request/s theo route

~~~promql
topk(
  5,
  sum by (route) (
    rate(http_requests_total{
      service="checkout", environment="prod"
    }[5m])
  )
)
~~~

Dùng cho Table hoặc Bar gauge. Ở chế độ Instant, query này trả các route Top 5 tại mốc đánh giá. Trường giá trị là **requests/s**.

### 7.3. Query B — Tổng request/s của tất cả route

~~~promql
sum(
  rate(http_requests_total{
    service="checkout", environment="prod"
  }[5m])
)
~~~

Query Total không giới hạn Top N. Nếu dữ liệu có route không gắn nhãn, chúng vẫn nằm trong tổng khi metric selector khớp; cần quyết định xử lý nhóm thiếu nhãn riêng.

### 7.4. Query C — Phần còn lại Other

~~~promql
sum(
  rate(http_requests_total{
    service="checkout", environment="prod"
  }[5m])
)
-
sum(
  topk(
    5,
    sum by (route) (
      rate(http_requests_total{
        service="checkout", environment="prod"
      }[5m])
    )
  )
)
~~~

Biểu thức lấy **tổng toàn bộ trừ tổng năm route có traffic cao nhất** trong cùng cửa sổ tại cùng mốc đánh giá. Với Instant query, kết quả là một giá trị tổng hợp **không mang nhãn route**; có thể đặt display name hoặc legend của riêng query thành **Other** ở Grafana.

**Cách hiển thị đơn giản, dễ kiểm chứng:** đặt Table/Bar gauge cho query A và hai Stat nhỏ cho **Total** (query B), **Other** (query C). Nếu cần một bảng chung gồm năm route + Other, chỉ ghép sau khi đã chuẩn hóa schema cột/tên nhóm bằng transformations phù hợp. Không giả định query C tự có label route="Other".

### 7.5. Trường hợp không có dữ liệu và số âm

Với số liệu không âm, cùng phạm vi, cùng mốc và cùng cách tính, Other về lý thuyết nằm từ **0 đến Total**. Nếu thấy:

- **Other âm:** có thể lệch query/labels/window, tính trùng, đổi N giữa các bước, sai vector matching hoặc số học sai. Sai số rất nhỏ có thể do phép tính floating-point; cần xác minh trước khi làm tròn.
- **Other lớn hơn Total:** có thể dữ liệu Top N không khớp, khác nguồn hoặc phép tính bất thường.
- **Other không có dữ liệu:** có thể một vế thiếu series; không tự biến thành 0 mà không chứng minh nguồn và phạm vi.
- **Total bằng 0:** không có cơ sở chia tỷ lệ bao phủ; phân biệt 0 traffic hợp lệ với mất dữ liệu.

Nếu cần xử lý nhiễu làm tròn của số thực, phải ghi rõ quy tắc; không dùng một phép ép về 0 để che các lỗi logic.

## 8. Đại lượng nào có thể gộp Other?

Công thức trừ chỉ đúng khi đang làm việc với một **đại lượng cộng được**, các nhóm **rời nhau** và cùng định nghĩa.

| Đại lượng | Có thể tính Other bằng hiệu? | Điều kiện hoặc giải thích |
|---|---|---|
| Tổng số request theo route | **Có** | Mỗi request thuộc đúng một route group; cùng khoảng |
| Lỗi 5xx theo route | **Có** | Tử số lỗi được phân nhóm cùng định nghĩa |
| Request rate (requests/s) | **Có** | Cùng cửa sổ rate và thời điểm đánh giá |
| Bytes truyền theo service | **Có, nếu cộng được** | Không đếm trùng tại nhiều tầng |
| Tổng CPU usage theo container | **Có điều kiện** | Xác nhận đơn vị, đối tượng và quy tắc cộng |
| Error ratio (%) | **Không trừ trực tiếp** | Cần tử số lỗi và mẫu số requests riêng |
| p95/p99 latency | **Không** | Percentile không có tính cộng; phải dùng phân phối phù hợp |
| Latency trung bình | **Không trừ trực tiếp** | Cần tổng latency và request count để tính weighted mean |
| Số người dùng phân biệt | **Không nói chung** | Một người có thể xuất hiện nhiều nhóm; cần semantics tập hợp |
| Số trace trong mẫu sampling | **Có điều kiện** | Có thể cộng traces được thấy nhưng không tự suy tổng requests thật |
| Log error count theo service | **Có điều kiện** | Tính số log entries, không phải số HTTP errors |
| Số hàng đã hiển thị trong Table | **Không** | UI có thể đã lọc, giới hạn hoặc phân trang |

### 8.1. Không lấy “Other p95” bằng cách trừ percentiles

Giả sử Top 5 có p95 latency 700 ms và toàn bộ có p95 800 ms. **Không thể** nói Other p95 là 100 ms. Percentile là đặc trưng phân phối, không phải tổng một đại lượng.

Để có p95 của Other theo route, cần **lọc những route thuộc tập Other** rồi tính percentile trên **phân phối latency của chính tập đó**, chẳng hạn tổng hợp các histogram buckets thích hợp trước khi áp dụng histogram_quantile. Việc trừ p95 hoặc lấy trung bình cộng p95 của các route là sai.

### 8.2. Other error ratio tính theo tử số và mẫu số

Với Top N được chọn theo traffic, hãy tính:

\[
\text{OtherErrorRate}
=
\frac{\text{TotalErrors}-\text{TopErrors}}
     {\text{TotalRequests}-\text{TopRequests}}
\]

Trong đó **TopErrors** phải lấy **đúng tập route đã được chọn vào Top N traffic**, không phải một tập Top N mới theo số lỗi. Nếu hai tập khác nhau, phép tính vẫn có thể ra một con số nhưng không còn là tỷ lệ lỗi của nhóm Other đã định nghĩa.

Với bảng minh họa ở mục 2:

- Top 5 traffic: 950 request, 19 lỗi.
- Other: 1.000 − 950 = **50 request**; 28 − 19 = **9 lỗi**.
- Other error ratio = 9/50 = **18%**.
- Tổng error ratio = 28/1.000 = **2,8%**.

Không lấy **2,8% − 2% = 0,8%** để gọi là tỷ lệ lỗi Other. Tỷ lệ không cộng trừ như số request.

### 8.3. Chọn Top N theo lỗi khác chọn theo traffic

Nếu chọn Top N bằng lỗi 5xx:

- Tập route Top N có thể gồm các route rất ít traffic nhưng nhiều lỗi.
- Phần Other phải được tính tương ứng **tập route Top N theo lỗi** đó.
- Nếu muốn hiển thị cả traffic và error ratio của những route ấy, phải giữ đúng **tập route đã chọn**, không lấy Top N riêng cho từng cột rồi ghép theo vị trí.

**Quy tắc:** Mỗi bảng cần một **tập nhóm đã chọn**, một **tiêu chí xếp hạng** và các phép tính khác **theo cùng tập nhóm**.

## 9. Bảng Top N và hàng Other trong Grafana

### 9.1. Mô hình bảng mong muốn

Ví dụ một bảng cho Top 5 theo traffic:

| Nhóm | Requests/5m | Lỗi 5xx/5m | Tỷ lệ lỗi | Ghi chú |
|---|---:|---:|---:|---|
| /checkout | 420 | 2 | 0,48% | Top traffic |
| /products | 250 | 5 | 2,00% | Top traffic |
| /search | 130 | 0 | 0,00% | Top traffic |
| /cart | 90 | 9 | 10,00% | Top traffic |
| /login | 60 | 3 | 5,00% | Top traffic |
| **Other (2 routes)** | **50** | **9** | **18,00%** | Không phải route đơn lẻ |
| **Total** | **1.000** | **28** | **2,80%** | Tất cả route |

Những con số chỉ minh họa cách tổ chức bảng, không phải dữ liệu thật đã lấy từ Prometheus. Nếu đo bằng **rate()** và **increase()**, giá trị có thể là số thực do đặc điểm ước lượng/extrapolation của counter trong Prometheus; không mặc định luôn là số nguyên.

### 9.2. Trình tự transformations có ý nghĩa

Nếu dùng transformations để dựng Table từ nhiều queries:

~~~text
Prometheus queries (theo đúng route, cùng time range)
      ↓
Chọn field/Reduce về một giá trị mỗi route khi cần
      ↓
Join theo route label, không join theo vị trí dòng
      ↓
Calculate field: error ratio = errors / requests
      ↓
Sort theo tiêu chí xếp hạng đã chọn
      ↓
Giữ Top N
      ↓
Thêm Other/Total đã tính độc lập, đúng định nghĩa
      ↓
Organize fields, Unit, thresholds, Data links
~~~

Thứ tự trên là **mô hình xử lý**; không khẳng định tất cả Grafana versions có một transformation tự động “Append Other”. Trong nhiều môi trường, việc tính Other ở backend hoặc query riêng rồi hiển thị panel bên cạnh sẽ **rõ ràng và dễ kiểm chứng hơn** một chuỗi transformations phức tạp.

**Cảnh báo:** Nếu tính tổng bằng **Reduce sau khi đã Limit còn N hàng**, bạn chỉ tính được tổng của Top N, không thể suy ra toàn bộ Total. Muốn tạo Other đúng phải giữ một query **Total không bị cắt**.

### 9.3. Sắp xếp phải dựa trên trường số

Một Table có cột giá trị hiển thị “100 ms”, “20 ms”, “9 ms” cần sắp xếp theo **field số**, không phải chuỗi đã format, vì sắp xếp chuỗi có thể cho thứ tự sai. Dùng **Unit** của Grafana để định dạng sau, thay vì đổi số thành text ngay ở query nếu không cần.

Nếu xếp theo error ratio, nên hiển thị thêm **request count** để người xem phát hiện route có 100% lỗi do chỉ một request.

### 9.4. Không nhầm hiển thị hàng Other với nhãn telemetry thật

Một hàng tên **Other** do dashboard tổng hợp không nhất thiết tương ứng với label **route="Other"** đã được instrument trong backend. Đó là **nhóm được tạo cho mục đích trình bày**.

Nên ghi trong panel description:

> Other = các route không thuộc Top 5 theo requests/5m tại thời điểm đánh giá; tỷ lệ lỗi được tính từ tổng lỗi và tổng request của chính nhóm đó.

Điều này giúp người dùng không tìm kiếm một route có tên “Other” trong ứng dụng mà không tồn tại.

## 10. Giới hạn số nhóm qua biến dashboard

Variables như **service**, **environment**, **region**, **cluster** hoặc **route** giúp người xem giảm phạm vi query trước khi xếp hạng. Nhưng chọn variables khác nhau có thể làm Top N thay đổi hoàn toàn.

Ví dụ:

- **Top 5 routes của checkout trong prod** khác **Top 5 routes của checkout trong staging**.
- **Top 5 routes toàn region** khác **Top 5 routes tại region A**.
- Nếu variable **All** được mở, bảng có thể tự động tính Top 5 trên toàn dịch vụ hoặc trả hàng nghìn series tùy expression.
- Nếu variable cho multi-value selection, plugin thường nội suy các giá trị vào điều kiện lọc; phải kiểm tra expression thực trong Query Inspector/Explore.

### 10.1. Ghi phạm vi ngay trong tên và mô tả

Thay vì **“Top 5”**, dùng:

- **“Top 5 route theo RPS — checkout, prod, 5m”**
- **“Top 10 namespaces theo error log count — 1h”**
- **“5 node ít free disk nhất — cluster A”**

Nếu một bộ lọc làm thay đổi định nghĩa “Total”, hãy đảm bảo **query Other và query Total có cùng filter**.

### 10.2. Lựa chọn All không có nghĩa “mọi nhóm đều được hiển thị”

Nếu người dùng chọn **All services** rồi panel dùng **topk(5, ...)**, kết quả vẫn là năm nhóm đứng đầu **trong toàn tập đã chọn**. Người xem có thể nhầm “All” là “đã xem tất cả”. Ghi rõ bằng title, chú thích mức bao phủ hoặc nút điều hướng sang Explore.

## 11. Thời gian, ranking churn và khoảng đánh giá

### 11.1. Ranking theo thời điểm hay cả khoảng?

Trong Prometheus, query **topk(5, sum by(route)(rate(...[5m])))**:

- Ở **Instant**: xếp hạng theo rate 5m ở một mốc T.
- Ở **Range**: xếp hạng lại **tại từng mốc T**; danh sách thay đổi theo thời gian.

Nếu bạn muốn danh sách **“Top 5 routes có tổng request lớn nhất trong 24h”**, có thể cân nhắc tính **increase(counter[24h])** tại mốc cuối, chọn Top N rồi truy vấn lịch sử của những route đã chọn. Cách giữ tập route nhất quán qua toàn khoảng phụ thuộc backend, query design và khả năng tương tác Grafana.

Ví dụ Instant chọn theo toàn khoảng 24h:

~~~promql
topk(
  5,
  sum by (route) (
    increase(http_requests_total{
      service="checkout", environment="prod"
    }[24h])
  )
)
~~~

Expression ước lượng mức tăng của counter trong cửa sổ 24 giờ trước thời điểm đánh giá. Khi đổi time range dashboard, **[24h] vẫn cố định** trừ khi chủ động dùng macro và xác nhận ngữ nghĩa.

### 11.2. Query step ảnh hưởng số đường và điểm nhìn thấy

Nếu Range query dùng step 5 phút, một route chỉ tăng đột biến 30 giây có thể không lọt Top N ở bất kỳ mốc nào. Việc dùng step 15 giây có thể giúp hiển thị nếu raw metrics được scrape đủ nhanh và biểu thức không làm mượt spike.

Đừng nhầm:

- **Scrape interval:** nhịp Prometheus thu sample.
- **Range query step:** khoảng cách giữa các lần tính topk.
- **Rate window [5m]:** cửa sổ để ước lượng request/s tại từng mốc.
- **Refresh interval:** tần suất browser chạy lại query.

### 11.3. Giai đoạn thay đổi sau deployment

Route mới sau deployment có thể lọt vào Top N khiến route cũ biến mất khỏi bảng, dù traffic tổng không đổi. Đây là **ranking churn**, không nhất thiết là mất dữ liệu.

Muốn điều tra:

1. Xem Total và Other có thay đổi bất thường không.
2. Kiểm tra nhãn route cũ/mới; service version có đổi route name không.
3. Xem cùng khoảng thời gian trong Explore thay vì chỉ xem Top N tại hiện tại.
4. Nếu cần, cố định tập nhóm trong một bảng theo service/route quan trọng để theo dõi trước–sau deploy.
5. Không suy rằng một route biến mất khỏi Top N nghĩa là route đã ngừng phục vụ.

## 12. Chất lượng dữ liệu và cardinality

### 12.1. Thường xuyên đổi nhóm có thể là vấn đề instrumentation

Một số lỗi phổ biến:

- Dùng **raw URL path** có ID người dùng trong label thay vì route template.
- Đưa **request_id**, **trace_id**, session ID, email hoặc timestamp vào labels metrics.
- Đổi cấu trúc nhãn qua các version, khiến cùng route xuất hiện thành nhiều tên.
- Một số instance thiếu nhãn **route** hoặc **environment**, làm xuất hiện nhóm rỗng/unknown.
- Khi query qua nhiều backend, nhãn có thể không được chuẩn hóa.

Làm thế nào nhận biết?

- Tăng nhanh số series dù traffic không tăng tương ứng.
- Top N đầy các nhãn gần giống chỉ khác ID.
- Other luôn chiếm phần rất lớn dù tăng N.
- Join nhiều query theo label bị thiếu hoặc sai.

**Giảm số hàng hiển thị không chữa cardinality của dữ liệu nguồn.** Giải pháp bền vững thường là sửa instrumentation, chuẩn hóa schema, giới hạn labels động và truy vấn trên nhãn có ý nghĩa ổn định.

### 12.2. Dữ liệu thiếu và giá trị 0

Với một route không có request trong khoảng:

- Nếu counter vẫn tồn tại và đủ samples, rate có thể bằng **0**.
- Nếu series không tồn tại hoặc đã stale, query có thể trả **No data**, không phải 0.
- Nếu route có request nhưng không có series counter dành riêng cho lỗi 5xx, phép chia lỗi/tổng có thể thiếu tử số; cần kiểm tra schema và cách tạo zero hợp lệ.
- Nếu một hàng bị loại do limit, điều đó khác với route không hề xuất hiện trong datasource.

Không âm thầm điền 0 cho mọi No data rồi xếp hạng, vì có thể che tình trạng mất telemetry.

## 13. Logs trong Loki: Top nhóm nào và giới hạn nào?

Với Loki, cần phân biệt **bảng tổng hợp log entries theo nhóm** với **danh sách raw logs**.

### 13.1. Top service theo số log error

Giả sử Loki có stream labels **service_name**, **env** và log JSON có trường **level**:

~~~logql
topk(
  5,
  sum by (service_name) (
    count_over_time(
      {env="prod", service_name=~".+"}
      | json
      | level="error"
      [5m]
    )
  )
)
~~~

Đây là ví dụ minh họa. Query đếm **dòng log error được thu thập trong cửa sổ 5 phút**, rồi lấy năm service có số dòng lớn nhất. Không tự gọi đó là “số request lỗi” vì một request có thể phát nhiều log.

Tương tự metrics:

- Nếu muốn **Other error log count**, cần tính **tổng log count − tổng log count của Top N cùng tập**.
- Nếu muốn **tỷ lệ lỗi request**, không dùng log count thay request counter khi chưa có cơ sở mapping.
- Nếu log stream thiếu nhãn service_name, chúng bị loại bởi bộ lọc **service_name=~".+"**; phải làm rõ vì sao và liệu còn nằm trong Total hay không.

### 13.2. Limit log lines khác Top N service

Khi mở danh sách log thô trong Explore:

- **Limit** có thể chỉ giới hạn số dòng trả về/hiển thị trong khoảng.
- Một ngàn dòng đầu không có nghĩa toàn bộ log trong thời gian đó chỉ có 1.000 dòng.
- Thứ tự mới nhất/cũ nhất ảnh hưởng loại log nằm trên trang đầu.
- Muốn biết tổng/Top service, dùng **metric query được định nghĩa đúng**, không đếm số dòng UI.
- Backend Loki có thể áp timeout, query limits, retention và quy tắc tenant.

Giới hạn dòng logs nhằm quản lý khối lượng chi tiết; Top N service nhằm quản lý **các nhóm đã tổng hợp**. Đừng nhầm chúng.

### 13.3. Giữ đường đi từ tổng hợp sang log gốc

Nếu Table cho thấy service checkout đứng đầu số log error:

1. Ghi service, env và khoảng thời gian query.
2. Mở Explore Loki với đúng bộ lọc và khoảng đó.
3. Tìm messages, error types hoặc correlation ID.
4. Nếu có trace_id, theo data link tới Tempo khi cấu hình và quyền cho phép.
5. Đối chiếu metrics request lỗi để tránh coi log count là tác động nghiệp vụ.

Nếu service nằm trong Other, cần có cách bỏ Top N hoặc mở danh sách đầy đủ để điều tra nó.

## 14. Traces trong Tempo: giới hạn kết quả tìm kiếm không phải Other

Tempo lưu traces/spans; một truy vấn tìm trace theo điều kiện có thể là:

~~~traceql
{ resource.service.name = "checkout" && duration > 500ms }
~~~

Bản Tempo và Grafana có thể hỗ trợ tìm theo service, thời gian, duration, attributes và giới hạn số traces trả về. Tuy nhiên:

- **Limit = 100 traces** trong tìm kiếm không có nghĩa đây là **Top 100 traces của toàn bộ hệ thống**.
- Danh sách kết quả bị giới hạn không tự có một nhóm **Other** mang ý nghĩa “traces chưa xem”.
- Sampling có thể khiến nhiều request không có trace; không được suy số lượng request thực bằng số traces đã tìm thấy.
- Nếu backend có TraceQL metrics/metrics-generator tương thích, đó là loại truy vấn tổng hợp riêng, cần kiểm tra phiên bản và semantics.

Để hỗ trợ điều tra:

1. Dùng metrics Prometheus xác định service và khoảng bất thường.
2. Mở Tempo với cùng time range và filter phù hợp.
3. Xem traces lỗi/chậm, không chỉ các trace ở trang đầu.
4. Kiểm tra sampling, retention và search limit nếu không thấy trace.
5. Khi tổng hợp latency theo service, không tính “Other p95” bằng cách trừ các p95 riêng.

**Mỗi nguồn dữ liệu có khái niệm limit riêng**. Không sao chép tùy chọn table Top N của metrics sang trace search mà không xác minh loại dữ liệu.

## 15. Chiến lược trình bày để Other không trở thành “thùng rác”

### 15.1. Hiện mức bao phủ

Một số panel phụ hữu ích:

| Chỉ số | Công thức | Tác dụng |
|---|---|---|
| **Coverage** | TopN / Total | Cho biết bao nhiêu phần traffic được hiển thị |
| **Other share** | Other / Total | Cho biết lượng dữ liệu đang được gộp |
| **Other error share** | OtherErrors / TotalErrors | Cho biết bao nhiêu lỗi nằm ngoài Top N |
| **Other error ratio** | OtherErrors / OtherRequests | Cho biết phần bị ẩn có tỷ lệ lỗi cao không |
| **Total** | Tổng không giới hạn | Mốc đối chiếu để không quên các nhóm nhỏ |

Trong ví dụ mục 2:

- Top5 coverage = 950/1.000 = **95% request**.
- Other traffic share = 5%.
- Other error share = 9/28 ≈ **32,14%**.
- Other error ratio = 18%.

Chỉ số coverage 95% nghe có vẻ đủ cao nhưng **Other error share 32,14%** cho thấy phải xem thêm nhóm bị ẩn. Vì vậy tiêu chí bao phủ nên gắn với **rủi ro cần phát hiện**, không chỉ phần trăm traffic.

### 15.2. Cho phép khoan sâu từ Other

Một nhóm Other khó điều tra nếu người dùng không biết thành phần của nó. Có thể thiết kế:

- Một data link mở **Explore với cùng datasource/time range**, bỏ limit Top N.
- Một dashboard chi tiết có filter service/region và bảng đủ groups.
- Một bảng **Bottom/Next N** khi cần xem các nhóm tiếp theo.
- Một panel riêng cho các **service/route quan trọng dù chưa lọt Top N**.
- Chú thích rõ Other gồm gì, chọn Top N dựa trên tiêu chí nào, và phạm vi khi variables thay đổi.

Không gắn một data link **route=Other** nếu backend chưa có nhãn giả ấy; link phải truy vấn được **tập nhóm thực** hoặc mở danh sách đầy đủ.

### 15.3. Đừng che nhóm có SLO quan trọng

Nếu một route thanh toán ít traffic nhưng ảnh hưởng trực tiếp doanh thu, nó có thể đáng được hiển thị cố định bất kể có lọt Top 5 theo RPS hay không.

Một thiết kế hữu ích:

- **KPI cố định:** /payment, /checkout và SLO chung.
- **Top N động:** route theo số lỗi hoặc request rate.
- **Other + coverage:** nhóm tổng hợp và tỷ trọng.
- **Explore đầy đủ:** tra cứu tất cả route khi có sự cố.

Như vậy, Top N hỗ trợ ưu tiên, nhưng không quyết định duy nhất nhóm nào được theo dõi.

## 16. Hướng dẫn xây panel Top N có chủ đích

### 16.1. Bước 1 — Xác định câu hỏi và đối tượng

Giả sử mục tiêu là **“Năm route có request/giây cao nhất trong checkout prod ở thời điểm cuối, và phần traffic ngoài chúng.”**

Ghi:

- Metrics: request rate dựa vào counter HTTP.
- Nhóm: route template, không phải raw path có ID.
- Môi trường: prod, service: checkout.
- Cửa sổ tính: rate 5 phút.
- Query mode: Instant cho xếp hạng hiện tại.
- N: 5.
- Other: tổng traffic trừ traffic Top 5, theo cùng thời điểm.

### 16.2. Bước 2 — Xác minh metric và nhãn trong Explore

Nếu metric được instrument như ví dụ:

~~~promql
sum by (route) (
  rate(http_requests_total{
    service="checkout", environment="prod"
  }[5m])
)
~~~

Xem số route, labels, values, đơn vị, time range và target scrape. Nếu không có series, điều tra metric name, environment label, route label, scrape health và thời điểm dữ liệu trước khi tạo panel.

### 16.3. Bước 3 — Tạo Query A là Top 5

Sử dụng biểu thức ở mục 7.2 và một Table hoặc Bar gauge.

- Chọn **Sort descending** theo requests/s nếu cần.
- Hiển thị route label.
- Đặt tên “Top 5 route theo RPS (5m) — checkout/prod”.
- Không chọn units là “requests” nếu query thực là **requests/s**.
- Không giả định năm route luôn có dữ liệu; có thể ít hơn năm.

### 16.4. Bước 4 — Tạo Query B Total và Query C Other

Dùng query ở mục 7.3 và 7.4. Đặt display names tương ứng:

- **Total requests/s**.
- **Other requests/s — outside Top 5**.

Nếu dùng transformations để gộp vào cùng Table, kiểm tra schema/labels và đảm bảo Other hiển thị đúng như một **hàng tổng hợp**, không phải một route thật.

### 16.5. Bước 5 — Đặt một kiểm tra đối chiếu

Tại cùng mốc đánh giá:

\[
\text{Total} \approx \text{TopN Sum} + \text{Other}
\]

Dấu xấp xỉ để bao quát sai số tính toán nhỏ của số thực và các trường hợp query được chạy ở mốc lệch nhau. Nếu chênh lệch đáng kể, phải điều tra, không đánh dấu “đạt”.

### 16.6. Bước 6 — Kiểm tra Other có quá quan trọng không

Từ metrics đã có, cân nhắc hiển thị thêm:

- Other share = Other / Total khi Total > 0.
- Error rate của Top N và Other tính từ tử số/mẫu số phù hợp.
- Các route quan trọng nằm ngoài Top N.

Nếu tỷ trọng Other lớn hoặc tỷ lệ lỗi Other tăng, mở dashboard chi tiết/Explore, tăng N có kiểm soát hoặc thêm nhóm cố định.

### 16.7. Bước 7 — Thử với các biến và thời gian khác nhau

Thay:

1. Environment lab/staging/prod nếu có quyền, ghi khác biệt.
2. Region hoặc service.
3. N từ 5 sang 10 nếu dùng variable và backend hỗ trợ biểu thức tương ứng.
4. Time range và mode Instant/Range.
5. Trường hợp có nhóm thiếu nhãn.
6. Trường hợp zero traffic, missing series và backend error.

Sau mỗi thay đổi, kiểm tra Query Inspector để bảo đảm Total và Other vẫn dùng cùng filter/time range.

## 17. Lab kiểm chứng trên Grafana

### 17.1. Điều kiện đầu vào

Giả định môi trường có Grafana kết nối datasource Prometheus với ít nhất một metric đã thu thập. Nhiều lab có thể chỉ có **up** của Prometheus tự scrape; khi đó có thể thực hành cú pháp topk trên danh sách jobs/instances nhưng không có đủ route business để dựng Other theo ví dụ checkout.

Nếu không có counter request theo route, hãy:

- Dùng metric theo nhãn thực có trong lab cho phần query/sort/limit.
- Tính các bảng ví dụ bằng tay để hiểu Other.
- Ghi rõ **chưa kiểm chứng ingestion checkout** thay vì bịa dữ liệu.
- Không tự tạo metrics production hay sửa pipeline ngoài phạm vi bài.

### 17.2. Phần A — Tìm tất cả nhóm

Mở Explore, chọn Prometheus và dùng một query được xác nhận có nhiều series:

~~~promql
sum by (job) (up)
~~~

Ở đây, ví dụ **sum by(job)(up)** cho số targets scrape thành công theo job tại thời điểm đánh giá; đây không phải request count. Chỉ dùng để luyện cách nhóm và xếp hạng. Nếu có route request metrics thật, dùng query ở mục 16.2.

Ghi số nhóm và nhãn. Không dùng query này để kết luận chất lượng nghiệp vụ checkout.

### 17.3. Phần B — Chọn Top 3 nhóm

~~~promql
topk(3, sum by (job) (up))
~~~

Chọn Instant để xem nhóm Top 3 hiện tại. So với query không giới hạn; giải thích vì sao số nhóm ít hơn và vì sao **topk() không tạo nhóm Other**.

Nếu có ít hơn ba jobs, kết quả ít hơn ba là bình thường. Khi nhiều jobs cùng giá trị, chú ý tie và thứ tự sắp xếp.

### 17.4. Phần C — Tính Other đơn giản với metric up

Để minh họa phép trừ trên cùng tập group, có thể xem:

~~~promql
sum(up)
-
sum(
  topk(3, sum by (job) (up))
)
~~~

Trong ví dụ này, Other là **số targets đang scrape thành công thuộc các jobs không được chọn vào Top 3** ở thời điểm đánh giá. Nó không đại diện số jobs hay số request và không có ý nghĩa “service healthy” trong mọi trường hợp; dùng chỉ để luyện tính cộng gộp.

Ghi Total, Sum Top3, Other. Kiểm tra Total = Sum Top3 + Other khi có dữ liệu hợp lệ.

### 17.5. Phần D — Sort, Limit và hiển thị trong Table

Tạo Table từ dữ liệu có nhiều nhóm:

1. Query đủ nhóm.
2. Xem frame và fields.
3. Sắp xếp giảm dần theo trường số.
4. Thử chỉ hiển thị ba hàng bằng transformation hoặc tùy chọn được phiên bản Grafana hỗ trợ.
5. So sánh với **topk(3)** từ backend.
6. Kiểm tra query inspector và số series trả về để phân biệt UI limit với query reduction.

Nếu sử dụng **Limit transformation** mà bản Grafana không có, không cần tự cài plugin; ghi rõ phiên bản/hạn chế và dùng PromQL topk để đạt mục đích.

### 17.6. Phần E — Phân tích ví dụ checkout

Dựa trên bảng ở mục 2:

- Chọn Top 5 theo request.
- Tính request và lỗi Top 5, Other, Total.
- Tính tỷ lệ lỗi Other.
- So Top 5 theo request với Top 5 theo số lỗi.
- Giải thích vì sao route /payment có thể bị ẩn trong một bảng traffic nhưng rất quan trọng với vận hành.

**Kết quả đối chiếu:** Top5 = 950 requests và 19 errors; Other = 50 requests và 9 errors; Other error ratio 18%; Total error ratio 2,8%.

### 17.7. Phần F — Kiểm tra ranking churn

Nếu môi trường có traffic biến động:

1. Chạy Top N ở Instant và ghi tập route.
2. Chạy cùng expression ở Range trong 30 phút.
3. Quan sát số series xuất hiện trong toàn khoảng.
4. Kiểm tra các route chỉ từng lọt Top N trong một giai đoạn.
5. Giải thích vì sao Time series có thể hiện nhiều hơn N đường mặc dù expression là topk(N).

Nếu dữ liệu ổn định, dùng ví dụ lý thuyết và ghi “chưa quan sát ranking churn” thay vì cố gây lỗi.

### 17.8. Bảng ghi kết quả

| Kiểm tra | Kết quả cần ghi | Tiêu chí |
|---|---|---|
| Nhóm ban đầu | Số groups, labels, query | Đúng định nghĩa nhóm |
| Top N | N, tiêu chí, danh sách/values | Có thứ tự và đơn vị |
| Total | Query không giới hạn | Cùng phạm vi và thời gian |
| Other | Total − Top N | Không âm bất thường và được mô tả đúng |
| Coverage | Top N / Total | Có ý nghĩa khi Total > 0 |
| UI Limit | Số hàng hiển thị và series backend | Không nhầm pagination/limit với topk |
| Ranking churn | Số series qua range | Hiểu topk theo từng mốc |
| Drill down | Link hoặc query chi tiết | Điều tra được nhóm bị ẩn |
| Missing data | Cách panel hiển thị | Không biến No data thành 0 vô căn cứ |

**Tiêu chí hoàn thành:** người học chứng minh được Top N chọn theo đúng một tiêu chí, Other được tính từ cùng tập/phạm vi, và những nhóm bị ẩn vẫn có đường truy vấn lại.

## 18. Case study: incident từ nhóm không lọt Top traffic

Giả định dashboard checkout chỉ hiển thị Top 5 routes theo traffic. Một route thanh toán **/payment** chỉ chiếm 3% số request, nằm trong Other. Trong khi đó, tỷ lệ lỗi của nó là 20%.

~~~mermaid
flowchart TD
    A["Dashboard: Top 5 traffic"] --> B["Other chỉ 5% traffic"]
    B --> C{"Other có bao nhiêu lỗi và tỷ lệ lỗi?"}
    C -->|Cao| D["Mở bảng không giới hạn / Explore"]
    C -->|Chưa biết| E["Tính OtherErrors / OtherRequests"]
    E --> D
    D --> F["Thấy /payment và /health"]
    F --> G["So số lỗi tuyệt đối, traffic và tỷ lệ lỗi"]
    G --> H["Mở Loki theo route/service/time"]
    H --> I["Mở trace tương ứng trong Tempo nếu có"]
    I --> J["Đánh giá nguyên nhân, tác động và hành động"]
~~~

### 18.1. Điều gì sẽ xảy ra nếu bỏ Other?

Một Stat **Top5 error ratio 2%** có thể khiến nhóm vận hành nghĩ lỗi toàn checkout thấp, nhưng **Total error ratio 2,8%**, và **Other error ratio 18%**. Người xem mất dấu nhóm ít traffic nhưng có tỷ lệ lỗi cao.

### 18.2. Cải thiện thiết kế

- Bảng **Top traffic** trả lời nơi có lượng request lớn.
- Bảng **Top absolute errors** trả lời nhóm gây nhiều lỗi nhất.
- Một danh sách **critical routes** cố định bảo đảm /payment không bị ẩn.
- Panel **Other traffic + Other error ratio** cảnh báo khi phần ngoài Top N có rủi ro.
- Data link tới Explore không dùng route="Other" giả, mà truy vấn tất cả route trong cùng phạm vi.

**Lưu ý:** Nếu traffic ít, error ratio có thể nhiễu; luôn xem request count, cửa sổ và mức độ tác động trước khi kết luận.

## 19. Các lỗi thường gặp và cách khắc phục

| Lỗi | Hậu quả | Cách kiểm tra và sửa |
|---|---|---|
| Top N không nêu tiêu chí | Người xem không biết bảng thể hiện ưu tiên gì | Ghi metric, thời gian, đơn vị trong title |
| Sort theo chuỗi giá trị đã format | Thứ tự 100, 20, 9 có thể sai | Sắp theo field số trước khi định dạng |
| Limit rồi mới tính Total | Total chỉ còn nhóm hiển thị | Tính Total bằng query không cắt |
| Gán Other = Total − TopN nhưng khác filter | Giá trị âm/sai | Đồng bộ service/env/time/labels |
| Trừ hai tỷ lệ để có tỷ lệ Other | Sai toán học | Tính tử số và mẫu số riêng |
| Trừ p95/p99 để có Other percentile | Không có nghĩa thống kê | Lọc tập Other rồi tính trên histogram |
| Top N theo traffic, cột errors lại dùng Top N theo lỗi | Ghép hai tập nhóm khác nhau | Chọn tập nhóm một lần, lấy các cột theo tập đó |
| Nhầm Other với route="Other" thật | Data link không tìm thấy dữ liệu | Ghi Other là nhóm tổng hợp và cung cấp truy vấn đầy đủ |
| Query topk ở Range rồi nghĩ luôn chỉ có N đường | Top N thay đổi theo mỗi thời điểm | Phân biệt ranking tại T và ranking toàn khoảng |
| Hòa điểm quanh vị trí N | Kết quả/chọn nhóm dao động | Ghi tie, thêm quy tắc hiển thị/điều tra |
| Chọn Top error ratio với traffic rất thấp | Một request lỗi làm tỷ lệ 100% | Thêm cột count hoặc điều kiện traffic |
| Dùng raw URL có ID làm route label | Nổ cardinality, Other lớn | Chuẩn hóa route templates |
| Ẩn missing label trong Other | Che lỗi instrumentation | Theo dõi Unknown riêng |
| Dùng Table pagination để khẳng định query nhẹ | Backend vẫn có thể trả mọi hàng | Đo Inspector, tối ưu query thực |
| Cho rằng Loki line limit là Top N service | Đếm thiếu log | Phân biệt raw lines và aggregated metric queries |
| Cho rằng Tempo search limit tạo Other | Suy sai độ phủ trace | Kiểm tra sampling/search/retention |
| Coi không có series là 0 | Che lỗi nguồn | Phân biệt No data, 0 và stale |
| Chỉ xem Top traffic khi điều tra lỗi | Bỏ sót route ít traffic nhưng nhiều lỗi | Thêm Top errors, critical routes và Other |
| Other tăng nhưng dashboard không cảnh báo | Che phân phối long tail đang đổi | Hiển thị coverage và kiểm tra breakdown |

## 20. Bài tập tự đánh giá

### Bài tập A — Tính Top N và Other

Dùng bảng mục 2, chọn **Top 5 theo request count**.

1. Kể tên năm route được chọn.
2. Tính tổng request của Top 5.
3. Tính số lỗi của Top 5.
4. Tính request và errors của Other.
5. Tính tỷ lệ lỗi của Other và toàn hệ thống.
6. Giải thích vì sao tỷ lệ lỗi của Other không bằng Total ratio trừ Top ratio.

**Đáp án:** Top5 /checkout, /products, /search, /cart, /login; 950 requests; 19 errors; Other 50 requests/9 errors, 18%; toàn hệ thống 2,8%. Tỷ lệ cần tính từ tử/mẫu của cùng tập nhóm.

### Bài tập B — Chọn tiêu chí đúng

Với các mục tiêu sau, hãy chọn Top N/Bottom N, tiêu chí và phép bổ sung:

1. Tìm route ảnh hưởng nhiều request nhất khi 5xx tăng.
2. Tìm route có tỷ lệ 5xx cao nhất nhưng tránh nhiễu traffic thấp.
3. Tìm node có free disk ít nhất.
4. Tìm namespace gửi nhiều error logs nhất.
5. Tìm endpoint thanh toán quan trọng dù traffic thấp.

**Gợi ý:** (1) Top errors/s; (2) Top error ratio kèm requests tối thiểu và counts; (3) Bottom free bytes; (4) Top log error count với chú thích log ≠ request; (5) pinned critical route song song Top N.

### Bài tập C — Gỡ lỗi Other âm

Một panel báo Total RPS=100, Top5 sum=115, Other=-15.

Hãy đưa ra ít nhất năm giả thuyết cần kiểm tra, gồm: query filters không giống nhau, time ranges/mốc đánh giá khác nhau, grouping double-count, sai đơn vị, transform join sai, query trùng vùng/instance, backend data mismatch.

Nêu vì sao không nên dùng phép **max(Other, 0)** hoặc ép số âm về 0 trước khi tìm nguyên nhân.

### Bài tập D — Top N thay đổi theo thời gian

Vì sao một biểu đồ Range query có **topk(5, ...)** có thể xuất hiện tám đường? Hãy giải thích ranking được đánh giá ở mỗi mốc, khác cách chọn đúng năm route cho cả giờ. Đề xuất thiết kế cho câu hỏi “xem lịch sử của năm route có tổng request cao nhất trong 1 giờ”.

### Bài tập E — Percentile của Other

Toàn hệ thống p95 latency=800ms; Top N p95=700ms.

1. Có thể nói Other p95=100ms không?
2. Nếu có classic histogram buckets phân theo route, cần làm gì để tính p95 Other?
3. Vì sao phải xác định đúng tập routes bị loại khỏi Top N trước khi tổng hợp buckets?

**Đáp án định hướng:** Không được trừ percentiles. Phải lọc/nhận diện tập Other, tổng hợp bucket histogram của tập đó, sau đó tính histogram_quantile tương ứng, với sự hiểu biết về dữ liệu/cửa sổ.

### Bài tập F — Dựng dashboard Table có thể kiểm toán

Hãy tạo một Table/Bar gauge với:

- Top 5 theo request rate;
- một Stat Total;
- một Stat Other;
- phần trăm coverage khi Total > 0;
- description nói rõ Other gồm các nhóm không lọt Top 5 ở mốc nào.

Ghi chính xác PromQL, datasource UID, môi trường, time range, query mode, step/cửa sổ và một phép đối chiếu Total≈Top5+Other.

### Bài tập G — Giới hạn ở Grafana hay backend?

Một Table có 20.000 dòng từ nguồn SQL hoặc Prometheus-compatible backend. Người học bật pagination, mỗi trang hiện 20 dòng.

- Có thể nói backend chỉ trả 20 dòng không?
- Có thể nói bảng là Top 20 không?
- Muốn giảm tải query và vẫn có Other, cần thiết kế ở tầng nào?
- Bằng chứng nào từ Query Inspector cho biết truy vấn đã thay đổi?

### Bài tập H — Từ bảng tới logs và traces

Trong dashboard Top errors, service checkout xuất hiện với lỗi tăng lúc 14:20. Hãy mô tả cách mở Loki để xem log theo service/time, lấy trace_id nếu có rồi mở Tempo. Nếu service nằm trong Other, đường đi điều tra phải được sửa như thế nào?

**Tiêu chí đạt chung:** mỗi câu trả lời chỉ rõ nhóm được chọn theo đại lượng nào, còn phần nào bị ẩn, khả năng cộng gộp của đại lượng, và nguồn bằng chứng để kiểm tra lại.

## 21. Checklist nghiệm thu panel Table/Top N

- [ ] Đã xác định câu hỏi vận hành và tiêu chí xếp hạng.
- [ ] Nhóm được định nghĩa rõ bằng label/field, không có cardinality vô nghĩa.
- [ ] N phù hợp với màn hình, phân phối và mức độ quan trọng của nhóm.
- [ ] Nêu rõ service/env/region, cửa sổ tính và đơn vị.
- [ ] Top N áp dụng trên **giá trị số** sau tính toán đúng.
- [ ] Dữ liệu nhiều series/fields đã được group và join theo nhãn, không theo vị trí dòng.
- [ ] Phân biệt query topk với UI Sort/Limit và Table pagination.
- [ ] Total được tính từ tập đầy đủ, không từ dữ liệu đã Limit.
- [ ] Other được xử lý có chủ đích: tính đúng, ẩn có chú thích hoặc giữ bảng đầy đủ.
- [ ] Công thức Other chỉ dùng khi nhóm rời nhau và đại lượng cộng được.
- [ ] Không trừ ratio, percentile hoặc distinct count để dựng Other.
- [ ] Các cột errors, requests, ratios cùng dùng **một tập nhóm Top N**.
- [ ] Có coverage/Other share, đồng thời kiểm tra rủi ro của nhóm long tail.
- [ ] Unknown/missing labels được kiểm tra riêng.
- [ ] Hiểu ranking churn khi dùng topk trong Range query.
- [ ] Query step, scrape và rate window không bỏ sót tín hiệu quan trọng.
- [ ] Mức traffic tối thiểu được xem xét khi xếp theo tỷ lệ.
- [ ] Dữ liệu thiếu/No data không bị coi là 0 một cách mặc định.
- [ ] Bảng có đường Explore/drill-down cho nhóm không hiển thị.
- [ ] Có thể đối chiếu Total≈TopN+Other trên cùng datasource/thời điểm.
- [ ] Phạm vi Logs/Traces được giới hạn đúng theo cơ chế riêng của Loki/Tempo.
- [ ] Bảo mật và quyền truy cập dữ liệu được giữ trong các data links.
- [ ] Tên, description và ngưỡng không làm người xem hiểu sai “Top N = toàn bộ”.

## 22. Ghi nhớ

**Giới hạn số nhóm là quyết định về câu hỏi, không chỉ là quyết định về giao diện.** Hãy chọn **Top/Bottom theo đại lượng đúng**, xác định **N theo mức độ bao phủ**, và xử lý có chủ đích các nhóm không hiển thị.

Với requests, error counts hoặc rates có tính cộng gộp phù hợp, có thể tính **Other = Total − TopN sum** khi mọi query cùng phạm vi và thời điểm. Với **error ratio**, phải tính từ lỗi và requests riêng; với **p95/p99** và các thống kê không cộng được, không trừ hay cộng các giá trị đã tổng hợp.

Một bảng tốt luôn làm rõ **nhóm nào đang được xếp hạng**, **những nhóm còn lại nằm ở đâu**, **người xem đi sâu vào chúng thế nào** và **toàn bộ hệ thống có được phản ánh đúng không**. Trong Grafana, hãy xác minh bằng Explore, Query Inspector, kiểm tra tổng và các dữ liệu Loki/Tempo liên quan trước khi dùng Top N cho quyết định ứng cứu.
