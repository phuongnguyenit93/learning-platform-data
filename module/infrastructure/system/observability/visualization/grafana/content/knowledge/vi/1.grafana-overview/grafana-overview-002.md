# Vai trò của dashboard trong quan sát và điều tra sự cố

## Mục tiêu học tập

Sau bài này, người học có thể:

- Giải thích dashboard Grafana giúp trả lời những câu hỏi nào trong giám sát và điều tra sự cố, cũng như giới hạn của nó.
- Phân biệt cách dùng metrics, logs và traces khi cần nhận diện bất thường, thu hẹp phạm vi ảnh hưởng và kiểm chứng giả thuyết.
- Đề xuất bố cục dashboard phục vụ vận hành hệ thống, chọn panel, khung thời gian, biến lọc và đường dẫn điều tra phù hợp.
- Thực hiện một quy trình điều tra mẫu từ dấu hiệu bất thường trên dashboard tới dữ liệu gốc trong Explore.

## 1. Dashboard nằm ở đâu trong hoạt động quan sát hệ thống?

**Quan sát hệ thống (observability)** là khả năng hiểu trạng thái và hành vi bên trong hệ thống thông qua các tín hiệu mà hệ thống phát ra. Trong một ứng dụng phân tán, việc một máy chủ vẫn chạy không đồng nghĩa với việc người dùng đang sử dụng dịch vụ thành công. Ta cần biết số yêu cầu, thời gian phản hồi, lỗi, mức sử dụng tài nguyên và đường đi của từng yêu cầu qua các dịch vụ.

Grafana cung cấp giao diện để **truy vấn, kết hợp ngữ cảnh và trực quan hóa** những tín hiệu đó. Một **dashboard** là tập hợp các panel được bố trí theo các câu hỏi vận hành chung, chẳng hạn:

- Dịch vụ có đang đáp ứng mục tiêu chất lượng cho người dùng không?
- Tỷ lệ lỗi và độ trễ thay đổi từ khi nào, ở môi trường hay phiên bản nào?
- Bất thường xuất hiện ở toàn hệ thống hay chỉ một dịch vụ, endpoint hoặc khu vực?
- Sự thay đổi này trùng với một lần triển khai, một đợt tăng lưu lượng hay một dấu hiệu nghẽn tài nguyên?

Dashboard **không phải nơi lưu trữ toàn bộ dữ liệu quan sát**. Grafana thường truy vấn các nguồn đã được cấu hình, ví dụ Prometheus cho metrics, Loki cho logs và Tempo cho traces. Giá trị của dashboard là đặt các kết quả truy vấn cạnh nhau, giữ cùng bối cảnh thời gian và cho người vận hành thấy sự thay đổi theo thời gian.

| Tín hiệu | Câu hỏi trả lời tốt nhất | Ví dụ nguồn dữ liệu | Vai trò trong điều tra |
| --- | --- | --- | --- |
| **Metrics** | *Bao nhiêu? Tăng hay giảm từ lúc nào?* | Prometheus hoặc nguồn metrics tương thích | Nhận biết xu hướng, mức độ ảnh hưởng, tỷ lệ lỗi, độ trễ, tải và tài nguyên |
| **Logs** | *Ứng dụng ghi nhận sự kiện và lỗi cụ thể gì?* | Loki hoặc hệ thống logs tương thích | Tìm thông điệp lỗi, mã lỗi, thông tin triển khai, dấu hiệu timeout và ngữ cảnh của sự kiện |
| **Traces** | *Một yêu cầu đi qua những thành phần nào, chậm hoặc hỏng ở bước nào?* | Tempo hoặc nguồn traces tương thích | Theo dõi các span và quan hệ phụ thuộc giữa dịch vụ trong một yêu cầu |

Ba tín hiệu bổ sung cho nhau. Metrics có thể chỉ ra độ trễ tăng nhưng thường không giải thích chính xác nguyên nhân. Logs chứa chi tiết cục bộ, trong khi traces cho thấy luồng yêu cầu xuyên nhiều dịch vụ. Muốn liên kết chúng hiệu quả, hệ thống cần truyền các thuộc tính nhất quán như tên dịch vụ, môi trường, phiên bản, nhãn lỗi và mã trace.

~~~mermaid
flowchart LR
    P[Prometheus: metrics] --> D[Dashboard Grafana]
    L[Loki: logs] --> D
    T[Tempo: traces] --> D
    D --> O[Phát hiện và khoanh vùng]
    O --> E[Explore và liên kết dữ liệu]
    E --> H[Kiểm chứng giả thuyết]
    H --> A[Khắc phục và xác nhận phục hồi]
~~~

Sơ đồ mô tả luồng điều tra thông thường, không mặc định dashboard sẽ tự động tìm ra nguyên nhân gốc. Các liên kết từ metrics sang logs hoặc traces cần được cấu hình và cần có trường dữ liệu tương ứng.

## 2. Dashboard đóng góp gì trong vòng đời một sự cố?

### 2.1. Phát hiện bất thường và đánh giá mức độ nghiêm trọng

Trong vận hành, dashboard là nơi nhìn thấy **diễn biến** của các chỉ số quan trọng: lưu lượng yêu cầu, tỷ lệ lỗi, độ trễ và mức bão hòa tài nguyên. Một đồ thị độ trễ tăng trong vài giây có ý nghĩa khác với độ trễ duy trì cao trong 30 phút. Thể hiện chuỗi thời gian giúp phân biệt thay đổi ngắn hạn với xu hướng kéo dài.

Dashboard cũng hữu ích sau khi có cảnh báo: mở đúng khung thời gian và thấy các chỉ số liên quan giúp người trực nhanh chóng đánh giá tác động. Tuy nhiên, **dashboard được mở trên màn hình không tự tạo ra cảnh báo**. Muốn chủ động phát hiện sự cố, cần cấu hình alert rules, chính sách thông báo và quy trình phản ứng phù hợp.

### 2.2. Khoanh vùng phạm vi ảnh hưởng

Giả sử tỷ lệ HTTP 5xx của dịch vụ thanh toán tăng. Một panel tổng hợp cho toàn hệ thống chỉ nói rằng *có vấn đề*. Các phân tách hợp lý giúp trả lời câu hỏi tiếp theo:

- Tăng ở dịch vụ thanh toán hay ở dịch vụ gọi đến nó?
- Chỉ xảy ra với một endpoint, một cụm máy, một khu vực hoặc một phiên bản mới?
- Tỷ lệ lỗi tăng cùng lưu lượng, cùng độ trễ hay cùng mức sử dụng CPU/bộ nhớ?

Các **dashboard variables** (biến lọc) như môi trường, cluster, namespace, service và instance cho phép dùng lại cùng dashboard cho nhiều phạm vi. Panel nên giữ bộ lọc nhất quán để tránh vô tình so sánh dữ liệu của các môi trường khác nhau.

### 2.3. Hình thành và kiểm chứng giả thuyết

Một dashboard tốt không chỉ tô màu ô chỉ số. Nó đặt các biểu đồ có quan hệ vận hành gần nhau, giúp người điều tra đặt giả thuyết: *độ trễ tăng do bão hòa tài nguyên*, *tỷ lệ lỗi tăng sau triển khai*, hoặc *một dịch vụ phụ thuộc đang trả về timeout*.

Giả thuyết phải được **kiểm chứng bằng dữ liệu chi tiết**. Chẳng hạn, hai đường biểu diễn cùng tăng sau 14:00 chỉ thể hiện tương quan về thời gian; chúng chưa chứng minh quan hệ nhân quả. Khi cần đọc log cụ thể, xem span hoặc tự viết truy vấn để kiểm tra một tập con dữ liệu, hãy chuyển sang **Grafana Explore**.

### 2.4. Phối hợp xử lý và xác nhận phục hồi

Dashboard còn là bức tranh chung để người trực hệ thống, nhóm ứng dụng và người phụ trách sự cố trao đổi bằng cùng số liệu. Việc chia sẻ khoảng thời gian, biến lọc, tên panel và điểm thay đổi giúp tránh các nhận định cảm tính.

Sau khi áp dụng biện pháp khắc phục, theo dõi dashboard để xác nhận lỗi, độ trễ, lưu lượng và mức sử dụng tài nguyên đã trở về trạng thái phù hợp. Cần quan sát đủ lâu và đối chiếu với mục tiêu dịch vụ; một panel vừa chuyển màu xanh chưa đủ chứng minh hệ thống đã ổn định.

## 3. Nên đưa những tín hiệu nào lên dashboard?

Không có một bố cục thích hợp cho mọi hệ thống. Hãy bắt đầu bằng câu hỏi của người sử dụng dashboard, sau đó chọn tín hiệu và panel trả lời câu hỏi ấy.

### 3.1. Tập trung vào chất lượng dịch vụ

Với dịch vụ phục vụ yêu cầu, mô hình **RED** là một điểm xuất phát hữu ích:

| Chỉ số RED | Ý nghĩa | Panel gợi ý | Điều cần kiểm tra |
| --- | --- | --- | --- |
| **Rate** | Số yêu cầu xử lý trong một đơn vị thời gian | Time series, requests/second | Có tăng đột biến hoặc sụt lưu lượng bất thường không? |
| **Errors** | Tỷ lệ hoặc số lượng yêu cầu lỗi | Time series, tỷ lệ % và số lỗi | Lỗi tăng ở endpoint, phiên bản hoặc nhóm khách hàng nào? |
| **Duration** | Phân phối thời gian phản hồi | Time series với p50, p95, p99 | Độ trễ ở phần lớn yêu cầu hay chủ yếu ở nhóm chậm nhất? |

Để có góc nhìn rộng hơn, có thể sử dụng **bốn tín hiệu vàng**: latency (độ trễ), traffic (lưu lượng), errors (lỗi) và saturation (mức bão hòa). Với tài nguyên hạ tầng, mô hình **USE** gồm utilization (mức sử dụng), saturation (mức bão hòa) và errors (lỗi) giúp nhận diện giới hạn CPU, bộ nhớ, hàng đợi, kết nối hoặc I/O.

Nếu dịch vụ có **SLO** (mục tiêu mức dịch vụ), hãy hiển thị thêm tỷ lệ yêu cầu tốt theo tiêu chí đã định nghĩa, xu hướng SLI và mức tiêu hao error budget. SLO phải gắn với trải nghiệm người dùng; CPU thấp không đồng nghĩa với tỷ lệ giao dịch thành công cao.

### 3.2. Chọn cách biểu diễn phù hợp

- **Time series** để so sánh xu hướng, điểm đổi trạng thái và các tín hiệu có quan hệ thời gian.
- **Stat** để xem một giá trị tổng hợp quan trọng trong khoảng thời gian được chọn, chẳng hạn tỷ lệ lỗi 5 phút gần nhất.
- **Table** để liệt kê top endpoint lỗi, dịch vụ có độ trễ cao, instance bất thường hoặc nhóm nhãn.
- **Logs panel** (nếu nguồn dữ liệu và visualization hỗ trợ) để xem các bản ghi liên quan; thông thường việc lọc và đào sâu linh hoạt hơn được thực hiện trong Explore.

Đặt **đơn vị** đúng cho từng panel: requests/second, %, milliseconds, bytes, CPU cores... Một đường độ trễ không có đơn vị hoặc hai trục có thang đo gây hiểu lầm có thể dẫn đến kết luận sai.

Không nên chỉ hiển thị giá trị trung bình của độ trễ. Ví dụ, phần lớn yêu cầu xử lý trong 100 ms nhưng một nhóm nhỏ mất nhiều giây: giá trị trung bình có thể che khuất trải nghiệm xấu. Percentile như p95/p99 giúp phát hiện phần đuôi phân phối, với điều kiện cách thu thập và tính percentile là phù hợp.

### 3.3. Bố trí theo thứ tự ra quyết định

Một dashboard cho dịch vụ **checkout** có thể có bố cục sau:

| Khu vực | Nội dung | Câu hỏi vận hành |
| --- | --- | --- |
| **Tổng quan sức khỏe** | SLI/SLO, yêu cầu mỗi giây, tỷ lệ lỗi, p95, số cảnh báo liên quan | Người dùng có bị ảnh hưởng không? |
| **Hiệu năng dịch vụ** | Rate, errors, duration theo endpoint, method, status hoặc phiên bản | Bất thường tập trung ở đâu? |
| **Tài nguyên và phụ thuộc** | CPU, bộ nhớ, kết nối, hàng đợi, thời gian gọi database/API bên ngoài | Có nghẽn hoặc phụ thuộc chậm không? |
| **Điều tra sâu** | Mốc triển khai, liên kết tới logs, traces, dashboard phụ thuộc | Có bằng chứng nào giúp kiểm chứng giả thuyết? |

Panel ở phần đầu nên trả lời những câu hỏi quan trọng nhất khi xảy ra sự cố. Dữ liệu chi tiết hơn có thể đặt bên dưới hoặc ở dashboard riêng để tránh làm màn hình chính quá tải.

## 4. Những khả năng của Grafana giúp điều tra nhanh hơn

**Khung thời gian và làm mới dữ liệu.** Dùng time picker chọn khoảng phù hợp với sự cố; có thể bắt đầu ở 1 giờ gần nhất rồi phóng gần điểm bất thường. Cân nhắc múi giờ hiển thị khi đối chiếu với thời điểm triển khai, nhật ký và thông báo sự cố. Tần suất refresh cần phù hợp với tốc độ thu thập dữ liệu và chi phí truy vấn.

**Variables.** Cấu hình biến cho environment, cluster, service hoặc namespace; dùng chúng thống nhất giữa các panel. Nếu có giá trị *All* hoặc chọn nhiều giá trị, cú pháp lọc trong truy vấn phải hỗ trợ đúng kiểu nội suy của Grafana. Tránh tạo hàng loạt biến từ các thuộc tính có số lượng giá trị cực lớn như user ID hoặc trace ID.

**Annotations.** Đánh dấu sự kiện triển khai, thay đổi cấu hình hoặc mốc điều hành để người xem có thêm ngữ cảnh. Một annotation nằm gần điểm tăng lỗi là đầu mối điều tra, chưa phải bằng chứng khẳng định nguyên nhân.

**Data links, dashboard links và correlations.** Cấu hình liên kết từ một panel hay trường dữ liệu tới dashboard khác, Explore, log hoặc trace tương ứng. Khi metrics chứa exemplar có trace ID và hệ thống đã cấu hình liên kết hợp lệ, người điều tra có thể đi từ một điểm đo tới trace mẫu. Chức năng thực tế phụ thuộc nguồn dữ liệu, nhãn, khả năng hỗ trợ và quyền truy cập.

**Transformations.** Dùng để sắp xếp, nối hoặc đổi cách trình bày kết quả truy vấn cho việc quan sát. Cần ghi rõ cách dữ liệu được biến đổi, tránh để phép tính sau truy vấn khiến người xem hiểu sai định nghĩa của chỉ số.

**Phân quyền và provisioning.** Dashboard là tài sản vận hành chung nên cần quyền xem/sửa phù hợp; quyền truy cập nguồn dữ liệu cũng cần được kiểm soát. Với nhiều môi trường, có thể provisioning dashboard và data source từ cấu hình được quản lý phiên bản, giúp tái tạo, rà soát và triển khai nhất quán. Cần nhận thức rằng dashboard được provision có thể bị ghi đè bởi cấu hình triển khai tùy theo cách quản lý.

## 5. Ví dụ truy vấn cho dashboard điều tra lỗi

Giả sử một hệ thống bán hàng phát ra metric HTTP tới Prometheus, log JSON tới Loki và trace phân tán tới Tempo. Khi dashboard checkout có tỷ lệ lỗi cao, ta có thể sử dụng các truy vấn minh họa dưới đây.

> **Lưu ý:** Tên metric, label và attribute dưới đây là ví dụ. Chúng **không mặc định tồn tại** trong mọi ứng dụng. Cần kiểm tra nhãn thực tế, quy ước instrumentation và cấu hình từng data source trước khi sử dụng. Những truy vấn này dành cho học tập, chưa thay cho quy tắc cảnh báo hoặc SLO của hệ thống cụ thể.

### 5.1. PromQL: lưu lượng và tỷ lệ lỗi

Đếm số yêu cầu mỗi giây trong cửa sổ 5 phút:

~~~promql
sum(
  rate(http_requests_total{service="checkout"}[5m])
)
~~~

Tỷ lệ HTTP 5xx tính theo phần trăm:

~~~promql
100 *
sum(
  rate(http_requests_total{service="checkout",status=~"5.."}[5m])
)
/
sum(
  rate(http_requests_total{service="checkout"}[5m])
)
~~~

Ở đây, **rate** chuyển counter thành tốc độ tăng trung bình theo giây; **sum** gộp các series của dịch vụ; bộ lọc status chọn mã HTTP 5xx. Nếu lưu lượng bằng 0, phép chia không có tỷ lệ lỗi có nghĩa: panel cần xử lý trường hợp *No data/NaN* một cách rõ ràng, không tự giải thích là hệ thống khỏe mạnh. Nếu ứng dụng dùng label **status_code** thay vì **status**, phải đổi bộ lọc theo đúng dữ liệu.

### 5.2. PromQL: độ trễ p95

Nếu dịch vụ xuất **classic histogram** có series bucket cho thời gian xử lý HTTP, một truy vấn p95 minh họa là:

~~~promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_request_duration_seconds_bucket{service="checkout"}[5m])
  )
)
~~~

Truy vấn này ước tính p95 từ các bucket; **le** là nhãn ranh giới bucket cần được giữ lại khi gộp. Đơn vị của kết quả là giây nếu metric được đo bằng giây; có thể đổi cách hiển thị sang milliseconds trong panel. Với native histogram hoặc cách instrumentation khác, cách tính truy vấn có thể thay đổi. Không được tính p95 toàn dịch vụ bằng cách lấy trung bình các p95 của từng instance.

### 5.3. LogQL: tìm thông điệp lỗi

Trong Explore, chọn Loki và khung thời gian xảy ra sự cố:

~~~logql
{service_name="checkout"} |= "timeout" | json
~~~

Truy vấn lọc log của dịch vụ và tìm những dòng chứa chuỗi **timeout**, sau đó thử phân tích nội dung JSON thành các trường. Nhãn **service_name** chỉ có ý nghĩa khi pipeline logs đã gán nhãn đó. Hãy đối chiếu thời điểm, phiên bản, mã lỗi, request ID hoặc trace ID; không đưa dữ liệu nhạy cảm từ log lên dashboard chia sẻ rộng.

### 5.4. TraceQL: tìm yêu cầu liên quan

Trong Explore, chọn Tempo và tìm các trace chứa span thuộc dịch vụ:

~~~traceql
{ resource.service.name = "checkout" }
~~~

Sau khi mở một trace phù hợp, kiểm tra các span nối tiếp hoặc song song, thời lượng của từng span, lỗi và lời gọi đến database hoặc dịch vụ ngoài. Kết quả TraceQL phụ thuộc các thuộc tính mà ứng dụng thực sự gửi; nếu không có trace hoặc không thể liên kết, cần kiểm tra instrumentation, trace sampling, thời gian lưu và mã tương quan.

## 6. Quy trình thực hành: từ đường biểu diễn bất thường tới giả thuyết

Giả sử lúc **14:10**, dashboard dịch vụ checkout cho thấy tỷ lệ HTTP 5xx tăng từ dưới 1% lên 8%, đồng thời p95 tăng. Đây là một tình huống giả định để luyện quy trình, không phải dữ liệu của một hệ thống có thật.

**Bước 1 — Xác nhận vấn đề.** Chọn khoảng 13:45–14:30, quan sát rate, tỷ lệ lỗi và p95 cùng lúc. Kiểm tra lưu lượng có đủ lớn để tỷ lệ lỗi có ý nghĩa hay không; kiểm tra biểu đồ có mất dữ liệu hoặc bị gián đoạn thu thập hay không. So sánh với khoảng thời gian bình thường có điều kiện lưu lượng tương tự.

**Bước 2 — Xác định phạm vi.** Lọc theo environment và service, rồi phân tách lỗi theo endpoint, phiên bản hoặc khu vực nếu dữ liệu hỗ trợ. Nếu chỉ endpoint thanh toán lỗi, hướng điều tra khác với trường hợp tất cả endpoint đều chậm.

**Bước 3 — Đối chiếu thay đổi và phụ thuộc.** Xem annotations và thời điểm triển khai. Đối chiếu CPU, bộ nhớ, pool kết nối, hàng đợi và độ trễ lời gọi tới database hoặc payment API. Ghi lại các quan sát có thời điểm rõ ràng, tránh chốt nguyên nhân chỉ vì hai tín hiệu cùng biến động.

**Bước 4 — Đi sâu bằng Explore.** Chuyển tới Loki với cùng khung thời gian và dịch vụ để tìm các dòng timeout; nếu log có trace ID, dùng liên kết tới trace trong Tempo. Mở một số trace đại diện cho yêu cầu thành công và lỗi, so sánh điểm nghẽn, trạng thái span và thời gian của dịch vụ phụ thuộc. Không kết luận từ một trace đơn lẻ vì trace có thể được lấy mẫu và chưa đại diện cho toàn bộ lưu lượng.

**Bước 5 — Kiểm chứng giả thuyết.** Ví dụ: *các yêu cầu lỗi đều chờ payment API quá thời hạn*. Xác minh bằng số lượng yêu cầu bị ảnh hưởng, logs liên quan và nhiều trace; nếu không khớp, quay lại bước phân tách. Chỉ định nguyên nhân khi có bằng chứng nhất quán và đã loại trừ cách giải thích cạnh tranh.

**Bước 6 — Xác nhận khắc phục.** Sau khi đội phụ trách thực hiện thay đổi phù hợp, quan sát lỗi, p95 và lưu lượng trong khoảng đủ dài. Đối chiếu với SLI/SLO và kiểm tra các đường đi chính của người dùng. Ghi lại liên kết dashboard, thời điểm, các truy vấn và kết luận để phục vụ hậu kiểm.

## 7. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách cải thiện |
| --- | --- | --- |
| Dashboard có rất nhiều panel nhưng không trả lời câu hỏi cụ thể | Người trực phải tìm kiếm giữa nhiều biểu đồ khi hệ thống lỗi | Thiết kế theo các quyết định cần đưa ra; đưa tín hiệu quan trọng lên đầu |
| Chỉ xem giá trị trung bình, bỏ qua phân phối và tỷ lệ lỗi | Không nhìn thấy nhóm người dùng có trải nghiệm rất xấu | Kết hợp rate, errors, p95/p99 và các chỉ số sát SLO |
| Panel dùng các khoảng thời gian hoặc bộ lọc khác nhau nhưng không ghi rõ | Tưởng hai số liệu mâu thuẫn hoặc tương quan sai | Đồng bộ time range và variables; thể hiện rõ bộ lọc, cửa sổ tính |
| Gộp theo quá nhiều nhãn hoặc dùng nhãn có cardinality cao | Truy vấn chậm, khó đọc, chi phí lưu trữ tăng | Chỉ phân tách theo chiều có ý nghĩa vận hành; đưa chi tiết ID vào logs/traces |
| Diễn giải điểm trống là giá trị 0 hoặc màu xanh | Bỏ sót sự cố mất telemetry | Hiển thị *No data*, theo dõi độ tươi dữ liệu và tình trạng collection |
| Suy ra nguyên nhân chỉ từ biểu đồ trùng thời điểm | Khắc phục sai chỗ, kéo dài sự cố | Kiểm tra logs, traces, thay đổi gần nhất và khả năng tái hiện |
| Không có liên kết từ tín hiệu tổng quan tới chi tiết | Mất thời gian sao chép thời gian, nhãn và tìm truy vấn thủ công | Cấu hình Explore, links và trace correlation có kiểm tra quyền |
| Mỗi người chỉnh trực tiếp dashboard dùng chung mà không kiểm soát | Định nghĩa panel thay đổi, kết quả thiếu nhất quán | Đặt owner, rà soát thay đổi, sử dụng versioning và provisioning khi phù hợp |

Đặc biệt, hãy phân biệt **sự cố thật** với **sự cố quan sát**. Ví dụ Prometheus không scrape được metric hoặc Loki bị trễ ingest sẽ khiến các panel thiếu dữ liệu; việc không thấy lỗi trong dashboard khi đó không chứng minh ứng dụng hoạt động bình thường.

## 8. Bài tập tự thực hành

Hãy phác thảo một dashboard Grafana phục vụ đội trực vận hành của dịch vụ checkout. Có thể dùng dữ liệu lab hoặc dữ liệu giả lập nếu chưa có Prometheus, Loki và Tempo.

1. Xác định hai câu hỏi quan trọng nhất mà người trực cần trả lời trong 2 phút đầu của một cảnh báo tăng HTTP 5xx.
2. Đề xuất ít nhất sáu panel, ghi rõ tên, loại biểu diễn, đơn vị, tín hiệu và nguồn dữ liệu của mỗi panel.
3. Chọn ba biến lọc hữu ích và giải thích vì sao chúng hỗ trợ khoanh vùng lỗi.
4. Mô tả một đường điều tra từ panel tỷ lệ lỗi đến log timeout rồi đến trace; chỉ rõ các nhãn hoặc ID nào cần có để liên kết.
5. Giải thích sẽ xử lý ra sao nếu panel cho thấy *No data* hoặc Tempo không tìm thấy trace ở thời điểm có lỗi.

**Tiêu chí tự kiểm tra:** Dashboard cần thể hiện tác động tới người dùng, giúp thu hẹp phạm vi, chỉ ra nơi đi sâu tới telemetry gốc và hỗ trợ xác nhận phục hồi. Mỗi panel cần có câu hỏi, đơn vị và cách hiểu rõ ràng. Việc chỉ dùng màu sắc hoặc một chỉ số tổng hợp để kết luận hệ thống khỏe mạnh là chưa đủ.

## 9. Ghi nhớ

Dashboard Grafana là **điểm xuất phát và bản đồ điều hướng điều tra sự cố**: nó biến metrics, logs và traces thành bối cảnh chung để phát hiện bất thường, đánh giá tác động và ưu tiên nơi cần kiểm tra. Giá trị của dashboard phụ thuộc vào chất lượng telemetry, cách đặt câu hỏi, thiết kế panel và các liên kết đến dữ liệu chi tiết. Khi nghi ngờ nguyên nhân, hãy chuyển sang Explore và kiểm chứng bằng nhiều bằng chứng trước khi đưa ra kết luận.
