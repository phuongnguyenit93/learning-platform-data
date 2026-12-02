# Time Slice SLO và định nghĩa khoảng thời gian tốt

Một SLO theo thời gian cần trả lời được câu hỏi: **một khoảng thời gian được tính là tốt khi nào?** “Dịch vụ còn chạy” có thể quá yếu nếu người dùng phải chờ rất lâu hoặc nhận dữ liệu cũ. Ngược lại, chỉ cần một request chậm để coi cả năm phút là hỏng có thể không phù hợp với cam kết mà team muốn bảo vệ.

Time Slice SLO trong Datadog cho phép định nghĩa uptime bằng một điều kiện trên chuỗi metric. Giá trị đã tổng hợp của từng slice được so với ngưỡng, rồi thời gian được phân loại thành tốt hoặc không tốt. Cách này không cần một monitor nền. [Time Slice SLOs](https://docs.datadoghq.com/service_level_objectives/time_slice/)

Bài này giải thích cách chọn điều kiện tốt, đọc tỷ lệ và nhận biết những giả định ẩn trong phép đo. Các metric tự đặt, số liệu và ngưỡng bên dưới là ví dụ học tập; chúng không phải cấu hình mặc định hoặc cam kết độ tin cậy được đề xuất cho mọi hệ thống.

## 1. Phân biệt ba loại tỷ lệ trước khi cấu hình

Ba câu sau trông giống nhau nhưng có mẫu số khác nhau:

1. 99,9% request hoàn tất đúng trong một giây.
2. 99,9% thời gian, p95 độ trễ của nhóm request không vượt một giây.
3. 99,9% thời gian, monitor theo dõi độ trễ ở trạng thái được tính là tốt.

Câu thứ nhất đếm request. Câu thứ hai phân loại các khoảng thời gian dựa trên thống kê của request. Câu thứ ba đo thời gian từ trạng thái monitor, vốn còn phụ thuộc cấu hình và cách đánh giá của monitor đó.

| Loại SLO | Cơ sở đánh giá | Đơn vị cần đọc đúng |
|---|---|---|
| Metric-based theo số sự kiện | Số sự kiện tốt trong tập sự kiện được tính | Request, lần thử, job hoặc sự kiện theo đặc tả |
| Time Slice | Điều kiện trên giá trị metric của từng slice | Khoảng thời gian được phân loại tốt |
| Monitor-based | Lịch sử trạng thái của monitor được chọn | Thời gian theo quy tắc của monitor |

Datadog phân biệt các loại này theo cách tính SLI. Time Slice hỗ trợ metric, kể cả gauge, và tự đánh giá điều kiện uptime thay vì sử dụng trạng thái của một monitor. [SLO Type Comparison](https://docs.datadoghq.com/service_level_objectives/guide/slo_types_comparison/)

### Vì sao trọng số khác nhau làm kết quả khác nhau?

Giả sử có hai phút:

| Phút | Lưu lượng | Request lỗi | Kết luận theo điều kiện “tỷ lệ lỗi không quá 1%” |
|---|---:|---:|---|
| A | 100 | 10 | Phút không tốt: 10% lỗi |
| B | 9.900 | 0 | Phút tốt: 0% lỗi |

Theo request, 9.990 trong 10.000 request thành công, tức 99,9%. Theo hai khoảng thời gian bằng nhau, chỉ một trong hai phút đạt điều kiện, tức 50% thời gian tốt. Phút A và phút B có trọng số ngang nhau trong phép đo thời gian, dù lưu lượng chênh lệch rất lớn.

Hai kết quả không mâu thuẫn. Chúng trả lời hai câu hỏi khác nhau. Chọn Time Slice khi cam kết thực sự quan tâm đến việc điều kiện dịch vụ được duy trì qua thời gian; chọn phép đo sự kiện khi muốn error budget gắn trực tiếp với số sự kiện không đạt. Datadog cũng đặt lựa chọn giữa count-based và time-based trong quy trình chọn SLO. [SLO Checklist](https://docs.datadoghq.com/service_level_objectives/guide/slo-checklist/)

## 2. Mô hình tính: metric, giá trị slice, điều kiện tốt

Có thể mô tả quá trình theo bốn bước:

```mermaid
flowchart LR
    A[Metric và bộ lọc phạm vi] --> B[Tổng hợp thành giá trị mỗi slice]
    B --> C[So sánh giá trị với ngưỡng]
    C --> D[Đếm thời gian tốt và không tốt]
    D --> E[Tính SLI và error budget]
```

Gọi độ dài slice là Δ. Trong đoạn quan sát gồm N slice đầy đủ và bằng nhau, mỗi slice có một giá trị xᵢ theo query đã chọn. Với điều kiện tốt là xᵢ ≤ T:

```text
uᵢ = 1 nếu slice được tính là tốt
uᵢ = 0 nếu slice không tốt

Thời gian tốt = Δ × tổng(uᵢ)
Tổng thời gian = Δ × N

SLI = thời gian tốt / tổng thời gian
    = số slice tốt / tổng số slice
```

Công thức trên mô tả các slice có thể được phân loại theo quy tắc. Datadog có quy tắc riêng cho missing data và status correction, được giải thích ở phần sau. Không dùng một quy tắc tự suy ra để thay cho hành vi của sản phẩm.

Đối tượng so sánh là **giá trị đại diện của slice**, không mặc nhiên là mọi điểm thô, mọi request hay mọi mili giây bên trong. Nếu giá trị đại diện là trung bình, một đỉnh ngắn có thể được làm nhẹ đi. Nếu là maximum, cùng đỉnh đó có thể làm cả slice không đạt. Nếu là p95, câu hỏi lại liên quan đến phân bố quan sát được trong phạm vi tính percentile.

### Ba thông số thường bị nhầm với nhau

| Thông số | Vai trò | Ví dụ minh họa |
|---|---|---|
| Ngưỡng tốt của slice | Phân loại từng slice | p95 duration ≤ 1 giây |
| Độ dài slice | Độ phân giải của phép phân loại | Một phút hoặc năm phút |
| Mục tiêu và cửa sổ SLO | Đánh giá tỷ lệ thời gian tốt trên một giai đoạn | Đạt 99,9% trong cửa sổ 7 ngày |

Đổi ngưỡng không giống đổi độ dài slice. Đổi độ dài slice cũng không giống đổi cửa sổ SLO. Một SLO có thể nhìn lại nhiều ngày nhưng vẫn phân loại từng khoảng ngắn bên trong.

API Datadog thể hiện điều kiện Time Slice bằng query, comparator, threshold và tùy chọn query interval. Các comparator được hỗ trợ là `>`, `>=`, `<`, `<=`; interval hiện nhận 60 hoặc 300 giây. [Create an SLO object](https://docs.datadoghq.com/api/latest/service-level-objectives/create-an-slo-object/)

Chọn `<= 1` có nghĩa giá trị đúng bằng 1 vẫn tốt; `< 1` thì không. Quyết định ở ranh giới này nên có chủ ý và nhất quán với đơn vị metric.

## 3. Viết định nghĩa tốt đủ rõ để người khác triển khai được

Một định nghĩa có thể bắt đầu bằng mẫu câu:

> Trong phạm vi [dịch vụ, môi trường, nhóm], mỗi [độ dài slice] là tốt khi [giá trị được tính cụ thể] [phép so sánh] [ngưỡng và đơn vị].

Ví dụ:

- Với API checkout production, mỗi phút là tốt khi p95 thời gian xử lý các request thuộc phạm vi đã định không quá một giây.
- Với dữ liệu báo cáo production, mỗi phút là tốt khi giá trị lớn nhất của tuổi dữ liệu trong phạm vi đo không quá 120 giây.
- Với một bộ xử lý công việc, mỗi năm phút là tốt khi chỉ số trạng thái sẵn sàng đã định đạt điều kiện công bố.

Các câu này vẫn cần chốt query và nguồn dữ liệu. Tuy nhiên, chúng đã rõ hơn “latency ổn” hoặc “pipeline khỏe”. Trước khi mở trình tạo SLO, hãy ghi:

| Thành phần hợp đồng | Câu hỏi cần trả lời |
|---|---|
| Kết quả cần bảo vệ | Người dùng hoặc hệ thống tiêu thụ cần kết quả nào? |
| Metric nguồn | Metric đo trực tiếp kết quả hay chỉ là một chỉ dấu đại diện? |
| Phạm vi | Tag nào bao gồm production, dịch vụ, tuyến xử lý và vùng cần tính? |
| Giá trị slice | Average, maximum, percentile hay một formula cụ thể? |
| Chiều tốt | Nhỏ hơn tốt hay lớn hơn tốt? |
| Ngưỡng và đơn vị | Một giây, 1.000 mili giây hay giá trị phần trăm nào? |
| Nhóm | Có tách theo vùng hoặc nhóm khách hàng không? |
| Dữ liệu thiếu | Là do không có hoạt động, mất nguồn thu thập hay query sai? |

Không nên dùng CPU thấp để tự kết luận hành trình người dùng đạt yêu cầu nếu chưa chứng minh được mối liên hệ. CPU, queue depth và connection pool hữu ích để điều tra nguyên nhân; chỉ số tốt của hành trình cần gắn với kết quả mà người dùng nhận được.

## 4. Tổng hợp dữ liệu là một phần của định nghĩa SLI

Trong Datadog, truy vấn metric có tổng hợp theo thời gian và theo không gian. Tổng hợp theo thời gian gom các điểm vào bucket; tổng hợp theo không gian kết hợp các chuỗi theo host hoặc tag và quyết định các nhóm được hiển thị. [Metrics](https://docs.datadoghq.com/metrics/)

Hai truy vấn trông gần giống nhau có thể phân loại slice khác nhau nếu đổi một trong hai phép tổng hợp này.

### Tổng hợp theo thời gian: cùng dữ liệu, hai ý nghĩa

Giả sử một gauge tuổi dữ liệu có năm quan sát, đơn vị giây:

```text
30, 30, 300, 30, 30
```

Với ngưỡng tốt là không quá 120 giây:

```text
Average = (30 + 30 + 300 + 30 + 30) / 5 = 84 giây
Maximum = 300 giây
```

Nếu một slice sử dụng average, giá trị 84 đạt điều kiện. Nếu sử dụng maximum, giá trị 300 không đạt. Lựa chọn thứ nhất bảo vệ mức tuổi dữ liệu trung bình theo các quan sát được tính; lựa chọn thứ hai phản ứng với quan sát xấu nhất trong tập đó.

Đừng mô tả query dùng average thành “không lúc nào dữ liệu cũ hơn hai phút”. Dữ liệu minh họa đã có một quan sát 300 giây dù average vẫn đạt. Ngược lại, maximum của metric lấy mẫu cũng chỉ biết các mẫu đã được thu thập; một đỉnh xảy ra giữa các lần lấy mẫu có thể không được ghi nhận.

Hàm `.rollup()` có thể điều khiển cách tổng hợp theo thời gian; `.rollup(avg, ...)` và `.rollup(max, ...)` khác nhau về ý nghĩa. `moving_rollup()` lại tổng hợp trên khoảng nhìn lại gần nhất, không phải cách diễn đạt thay thế tùy ý cho một bucket cố định. [Rollup](https://docs.datadoghq.com/dashboards/functions/rollup/)

### Tổng hợp theo không gian: trung bình các nguồn hay nguồn xấu nhất?

Xét ba nguồn đang báo tuổi dữ liệu trong một vùng:

| Nguồn | Tuổi dữ liệu |
|---|---:|
| A | 30 giây |
| B | 40 giây |
| C | 240 giây |

Average là khoảng 103,33 giây, còn maximum là 240 giây. Nếu điều kiện là không quá 120 giây, average đạt nhưng maximum không đạt.

Muốn bảo vệ việc mọi nguồn thuộc phạm vi đều không quá cũ có thể cần nhìn giá trị lớn nhất. Nếu ba nguồn là bản sao phục vụ cùng dữ liệu và chỉ một nguồn đủ để người dùng nhận kết quả, điều kiện “mọi nguồn tốt” lại có thể nghiêm hơn mục tiêu sản phẩm. Phép tổng hợp phải theo kiến trúc phục vụ và cam kết, không chỉ theo cách làm cho đường đồ thị trông ổn định.

Với gauge tự thiết kế `learning.report.data_age_seconds`, một phần truy vấn minh họa là:

```text
max:learning.report.data_age_seconds{env:prod,report:daily_sales} by {region}
```

`max:` ở đầu thể hiện cách kết hợp nguồn trong mỗi nhóm; `by {region}` tách nhóm vùng. Nó không tự diễn đạt đầy đủ quyết định “lấy maximum của mọi mẫu theo thời gian trong mỗi slice”. Cần kiểm tra cả cấu hình tổng hợp thời gian và giá trị slice trong trình tạo SLO. Tên metric và tag trong ví dụ chỉ có tác dụng khi hệ thống thực sự phát dữ liệu tương ứng.

### Với percentile, giữ đúng tập quan sát

Nếu dùng p95 latency, hãy xác định p95 của request nào, tại đâu và được tính bằng dữ liệu nào. Trung bình các p95 của nhiều host không tự trở thành p95 chung của toàn bộ request; trung bình các p95 của nhiều phút cũng không tự trở thành p95 của cả khoảng gộp.

Datadog distribution hỗ trợ percentile tổng hợp trên dữ liệu phân phối qua các nguồn khi bật chức năng percentile tương ứng. Đây là cơ chế khác với việc lưu p95 cục bộ thành nhiều gauge rồi lấy average. [Distributions](https://docs.datadoghq.com/metrics/distributions/)

Vì vậy, trước khi đặt điều kiện “p95 ≤ 1 giây”, cần kiểm tra loại metric, khả năng truy vấn percentile, bộ lọc và đơn vị duration. Giá trị `1` chỉ biểu diễn một giây nếu metric đang dùng đơn vị giây; với mili giây, cùng ngưỡng vật lý sẽ là `1000`.

## 5. Chọn slice một phút hay năm phút

Độ dài slice quyết định đơn vị thời gian bị phân loại. Slice dài hơn không chỉ khiến kết quả cập nhật theo khối lớn hơn; nếu phép tổng hợp cũng thay đổi trên phạm vi dài hơn, kết quả tốt/xấu có thể thay đổi.

Dùng lại chuỗi gauge 30, 30, 300, 30, 30 và giả sử mỗi số đã đại diện cho một phút:

| Thiết kế minh họa | Cách phân loại năm phút đó | Tỷ lệ thời gian tốt trong đoạn minh họa |
|---|---|---:|
| Slice một phút, ngưỡng ≤ 120 | Bốn phút tốt, một phút không tốt | 80% |
| Một slice năm phút, average = 84 | Cả slice tốt | 100% |
| Một slice năm phút, maximum = 300 | Cả slice không tốt | 0% |

Đây là phép tính với các giá trị và quy tắc được chỉ rõ, không phải khẳng định Datadog luôn dùng average hoặc maximum mặc định trong mọi query. Khi đọc kết quả thật, lấy đúng phép tổng hợp của SLO đang kiểm tra.

Slice ngắn giúp thấy diễn biến ngắn rõ hơn nhưng chịu ảnh hưởng rõ của việc lấy mẫu thưa và giá trị dao động. Slice dài có thể làm nhẹ đỉnh nếu lấy average, hoặc quy một đỉnh thành nhiều phút không tốt nếu lấy maximum. Không có lựa chọn tối ưu cho mọi dịch vụ.

Hãy cân nhắc ba mối liên hệ:

- Người dùng có chịu ảnh hưởng từ sự suy giảm ngắn ở độ dài này không?
- Metric có đủ dữ liệu trong mỗi slice để giá trị đại diện đáng tin cậy không?
- Error budget của mục tiêu có phù hợp với đơn vị thời gian nhỏ nhất bị tính không tốt không?

Ví dụ, trong 7 ngày đầy đủ có 10.080 phút. Với mục tiêu minh họa 99,9%, ngân sách thời gian không tốt là:

```text
10.080 × (1 - 0,999) = 10,08 phút
```

Nếu mỗi slice không tốt chiếm một phút, 10 slice tiêu thụ 10 phút. Nếu mỗi slice chiếm năm phút, hai slice cũng tiêu thụ 10 phút, nhưng ba slice tiêu thụ 15 phút và đã vượt ngân sách này. Các số trên giả định không có correction và đang xét đúng một cửa sổ đầy đủ.

Không nên diễn giải một slice năm phút không tốt thành bằng chứng rằng người dùng không thể dùng hệ thống liên tục trong đúng 300 giây. Nó chứng minh giá trị tổng hợp của slice vi phạm điều kiện và SLO quy đổi cả slice đó thành thời gian không tốt theo cách tính đã chọn.

## 6. Groups và overall: điều kiện đồng thời tốt

Khi query tách nhóm, Datadog tính uptime cho từng nhóm. Với overall của Time Slice, tất cả nhóm phải tốt trong một slice để overall tốt; một nhóm không tốt làm overall không tốt. [SLO Type Comparison](https://docs.datadoghq.com/service_level_objectives/guide/slo_types_comparison/)

Xét hai vùng trong mười slice một phút, mọi giá trị đều có dữ liệu:

| Slice | Vùng A | Vùng B | Overall |
|---|---|---|---|
| 1–2 | Tốt | Tốt | Tốt |
| 3 | Không tốt | Tốt | Không tốt |
| 4–7 | Tốt | Tốt | Tốt |
| 8 | Tốt | Không tốt | Không tốt |
| 9–10 | Tốt | Tốt | Tốt |

Kết quả:

```text
Vùng A: 9/10 = 90%
Vùng B: 9/10 = 90%
Overall: 8/10 = 80%
```

Overall không phải trung bình 90% và 90%. Nó đếm hợp các khoảng mà có ít nhất một nhóm không tốt. Nếu cả hai vùng chỉ không tốt ở cùng slice số 3, overall sẽ là 90%, dù số phút không tốt riêng của từng vùng vẫn là một.

Hệ quả thiết kế là group-by có thể thay đổi ý nghĩa cam kết. Group theo host ngắn hạn biến SLO thành yêu cầu đồng thời tốt của các nhóm host xuất hiện trong phạm vi đánh giá; group theo vùng thường gần với ranh giới người dùng hơn trong một hệ thống phục vụ theo vùng. Cần xem cách sản phẩm phục vụ trước khi quyết định.

Không trộn staging vào production bằng một bộ lọc quá rộng. Đồng thời theo dõi tập nhóm dự kiến: nhóm biến mất khỏi telemetry không phải bằng chứng nhóm đó khỏe. Với nhóm mới, nhóm ngừng hoạt động hoặc nhóm thưa dữ liệu, cần đối chiếu timeline và phạm vi metric thực tế trước khi kết luận overall đã bao phủ đúng tập dịch vụ cần bảo vệ.

## 7. Missing data: quy tắc tính và bằng chứng quan sát khác nhau

**Datadog tính missing data là uptime trong Time Slice SLO**, bao gồm phép tính SLO status và error budget. Đây là hành vi cần biết khi chọn loại SLO, không phải một mặc định được quyền tự giả định là downtime. [SLO Type Comparison](https://docs.datadoghq.com/service_level_objectives/guide/slo_types_comparison/)

Trên timeline, missing data được thể hiện màu xám dù được tính là uptime. [Time Slice SLOs](https://docs.datadoghq.com/service_level_objectives/time_slice/)

Cần phân biệt hai phát biểu:

- “Khoảng này được sản phẩm tính là uptime theo quy tắc SLO.”
- “Có đủ dữ liệu chứng minh dịch vụ đạt điều kiện trong khoảng này.”

Phát biểu thứ nhất có thể đúng khi phát biểu thứ hai chưa được chứng minh. Nếu Agent ngừng gửi, bộ phát metric bị lỗi hoặc query lọc nhầm tag, một phần downtime thật có thể không xuất hiện như slice vi phạm điều kiện. Vì vậy, đừng chỉ nhìn tỷ lệ xanh khi timeline có đoạn xám.

### Query có thể thay đổi cách khoảng trống xuất hiện

Trước khi SLO đánh giá, query có thể đã nội suy hoặc thêm giá trị mặc định. `.fill()` điều khiển nội suy; `default_zero()` có thể bổ sung giá trị cho các khoảng trống theo cơ chế của metric và query. Một giá trị đã được bổ sung có thể tiếp tục đi vào phép so sánh ngưỡng. [Interpolation](https://docs.datadoghq.com/dashboards/functions/interpolation/)

Với metric tuổi dữ liệu, zero mang nghĩa dữ liệu rất mới. Nếu lấp phần thiếu bằng zero, câu “tuổi dữ liệu không quá 120 giây” có thể đạt nhờ giá trị được bổ sung. Với metric sẵn sàng quy ước 1 là tốt và 0 là không tốt, zero lại mang ý nghĩa ngược lại. Không áp dụng cùng một hàm lấp dữ liệu cho mọi metric mà không xem đơn vị và ý nghĩa.

Ngoài ra, “không có lỗi được ghi nhận” khác với “đã quan sát được không lỗi”. Một ratio lỗi/request cần xem cả lưu lượng. Không có request có thể là trạng thái nhàn rỗi hợp lệ, cũng có thể là mất dữ liệu ở cả tử và mẫu. Không coi phép chia không có giá trị hợp lệ là bằng chứng tự động về sức khỏe dịch vụ.

### Thiết kế thêm phép đo bao phủ

Với SLO quan trọng, đặt cạnh nó bằng chứng rằng metric vẫn đến đúng phạm vi:

- Timestamp hoặc độ trễ của dữ liệu telemetry mới nhất.
- Số nguồn hoặc vùng dự kiến đang phát metric.
- Lưu lượng hoặc số quan sát dùng để tính thống kê.
- Tỷ lệ thời gian có dữ liệu hợp lệ theo một phép đo bao phủ được định nghĩa riêng.

Nếu yêu cầu vận hành là “mất tín hiệu phải tiêu thụ error budget”, cần chọn một cơ chế thực thi được yêu cầu đó. Có thể cần một phép đo trạng thái do thành phần quan sát độc lập xuất ra, hoặc một loại SLO khác với chính sách dữ liệu thiếu phù hợp. Tuy nhiên, một bộ phát trạng thái cũng có thể mất dữ liệu; phải kiểm tra đến cùng đường đo thay vì cho rằng đổi tên metric đã giải quyết vấn đề.

## 8. Ví dụ tính tay từ các slice đã tổng hợp

Xét một đoạn 60 phút có 12 slice, mỗi slice năm phút. Đây là một đoạn minh họa bên trong lịch sử SLO, không phải lựa chọn timeframe 60 phút trong trình tạo SLO. Giả sử query đã tạo p95 duration theo đơn vị giây, điều kiện tốt là `p95 <= 1`, có đúng một nhóm, không có correction và khoảng thiếu không được lấp thành giá trị số.

| Slice | Giá trị p95 của slice | Phân loại theo dữ liệu | Cách đóng góp vào phép tính |
|---|---:|---|---|
| 1 | 0,62 | Tốt | 5 phút uptime |
| 2 | 0,71 | Tốt | 5 phút uptime |
| 3 | 0,99 | Tốt | 5 phút uptime |
| 4 | 1,00 | Tốt do dùng `<=` | 5 phút uptime |
| 5 | 1,18 | Không tốt | 5 phút downtime |
| 6 | 0,79 | Tốt | 5 phút uptime |
| 7 | Không có giá trị | Missing data | 5 phút được tính uptime |
| 8 | 0,87 | Tốt | 5 phút uptime |
| 9 | 0,92 | Tốt | 5 phút uptime |
| 10 | 1,07 | Không tốt | 5 phút downtime |
| 11 | 0,65 | Tốt | 5 phút uptime |
| 12 | 0,68 | Tốt | 5 phút uptime |

Có chín slice quan sát được là tốt, hai slice không tốt và một slice thiếu dữ liệu:

```text
Uptime theo quy tắc Time Slice:
    (9 + 1) × 5 = 50 phút

Downtime theo các slice vi phạm:
    2 × 5 = 10 phút

SLI của đoạn minh họa:
    50 / 60 × 100 ≈ 83,33%
```

Bằng chứng về bao phủ dữ liệu lại là:

```text
Thời gian có giá trị query hợp lệ:
    11 × 5 = 55 phút

Tỷ lệ thời gian có dữ liệu trong ví dụ:
    55 / 60 × 100 ≈ 91,67%
```

Tỷ lệ bao phủ 91,67% không thay thế SLI 83,33%. Nó bổ sung một câu hỏi khác: độ tin cậy của kết luận có bị giới hạn bởi thời gian không quan sát được hay không? Khi báo cáo, nên giải thích cả các slice vi phạm lẫn slice xám, đặc biệt khi phần xám trùng thời điểm sự cố thu thập.

Cũng không thể suy ra tỷ lệ request dưới một giây từ bảng trên. Bảng chỉ có một thống kê p95 cho mỗi slice, không có tổng số request và phân bố đầy đủ để thực hiện phép đếm request trên toàn đoạn.

## 9. Status correction và ngân sách thời gian

Với Time Slice SLO, khoảng được status correction được tính là uptime; nó không bị rút khỏi tổng thời gian như cách correction của monitor-based SLO. Datadog cũng phân biệt cách xử lý correction theo từng loại SLO trong tài liệu tổng quan. [Service Level Objectives](https://docs.datadoghq.com/service_level_objectives/)

Ví dụ một đoạn 60 phút có 6 phút không tốt và 54 phút tốt. Giả sử correction bao phủ trọn hai phút trong phần không tốt:

```text
Không áp dụng correction:
    SLI = 54/60 = 90%

Time Slice sau correction:
    Thời gian được tính tốt = 54 + 2 = 56 phút
    Tổng thời gian = 60 phút
    SLI = 56/60 ≈ 93,33%
```

Đây khác với giả thuyết loại hai phút khỏi mẫu số:

```text
54/(60 - 2) ≈ 93,10%
```

Công thức sau không phải cách tính correction của Time Slice. Khi đối chiếu số liệu hoặc chuyển loại SLO, sự khác nhau về mẫu số có thể làm các tỷ lệ không khớp dù lịch sử sự cố giống nhau.

Correction thay đổi cách báo cáo khoảng thời gian đã được chỉ định; nó không sửa lỗi hoặc khôi phục trải nghiệm của người dùng. Ghi lý do và phạm vi correction theo chính sách đã thống nhất, đồng thời giữ bằng chứng về sự cố gốc để điều tra. Không suy luận một khoảng được miễn chỉ vì đã tắt thông báo: hãy kiểm tra correction nào thực sự đang áp dụng cho SLO.

Với cửa sổ có tổng thời gian W và mục tiêu S dưới dạng số từ 0 đến 1:

```text
Ngân sách downtime cho phép = W × (1 - S)
Downtime đã tính = W - uptime đã tính
Ngân sách thời gian còn lại = ngân sách cho phép - downtime đã tính
```

Trong một cửa sổ đầy đủ với độ dài cố định, ngân sách tổng có đơn vị thời gian. Các slice cũ ra khỏi cửa sổ và slice mới đi vào làm downtime đã tính thay đổi; không thể chỉ cộng dồn sự cố từ ngày bắt đầu mà bỏ qua ranh giới cửa sổ hiện tại.

Nếu tiếp tục ví dụ 7 ngày, mục tiêu 99,9% có ngân sách 10,08 phút. Khi đã có 10 phút bị tính không tốt, còn 0,08 phút ngân sách theo phép tính. Đó không phải khả năng ghi nhận thêm một sự cố 4,8 giây bằng SLO có slice một phút; độ phân giải của phép đo vẫn là slice đã chọn.

## 10. Cấu hình trong Datadog theo hợp đồng đã viết

Trên trang SLOs, chọn **+ New SLO**, rồi **By Time Slices**. Chọn metric query, comparator, threshold và độ dài slice một hoặc năm phút. [Time Slice SLOs](https://docs.datadoghq.com/service_level_objectives/time_slice/)

Thực hiện các quyết định còn lại theo thứ tự sau:

1. **Khoanh phạm vi dữ liệu.** Chọn đúng metric và tag môi trường, dịch vụ hoặc hành trình. Xem dữ liệu thực để chắc rằng tag dùng trong bộ lọc đang tồn tại và bao phủ đúng nguồn.
2. **Xác định giá trị slice.** Kiểm tra tổng hợp theo thời gian, theo không gian và formula. Đối chiếu một khoảng có giá trị đã biết để nhận ra query đang lấy average, maximum hay percentile nào.
3. **Kiểm tra chiều tốt và đơn vị.** Tuổi dữ liệu thường nhỏ hơn tốt; chỉ số trạng thái 1/0 lại có quy ước riêng. Đừng chuyển nguyên comparator của một cảnh báo “giá trị xấu” sang điều kiện “giá trị tốt” mà không đảo nghĩa phù hợp.
4. **Xem nhóm và overall.** Kiểm tra các đường nhóm có đúng tập vùng cần bảo vệ không. Tách rõ production và các hoạt động thử nghiệm.
5. **Đặt mục tiêu, cửa sổ, tên và mô tả.** Ghi định nghĩa đủ để người khác hiểu vì sao slice được coi là tốt. Thêm tag sở hữu và liên kết đến dashboard điều tra.
6. **Đọc phần không có dữ liệu và correction.** Xem timeline có phần xám hoặc khoảng điều chỉnh nào có thể làm thay đổi cách đọc tỷ lệ. Lưu cấu hình khi đã hiểu các trường hợp này.

Các cửa sổ mục tiêu cuốn 7, 30 hoặc 90 ngày trong cấu hình SLO là khoảng lịch sử dùng để đánh giá mục tiêu. [Service Level Objectives](https://docs.datadoghq.com/service_level_objectives/)

Chúng khác với rolling period trong query monitor. Khi import từ monitor, Time Slice không chuyển rolling period của query sang phép đánh giá slice cố định. [Time Slice SLOs](https://docs.datadoghq.com/service_level_objectives/time_slice/)

Ví dụ, một monitor đánh giá giá trị trong “năm phút gần nhất” tại nhiều thời điểm có thể có các cửa sổ chồng lên nhau. SLO dùng các slice năm phút rời nhau lại chia lịch sử thành những khối riêng. Một đỉnh nằm gần ranh giới có thể ảnh hưởng khác nhau tới hai phép đánh giá. Vì vậy, import là bước tạo cấu hình ban đầu; không nên hứa tỷ lệ và timeline sẽ giống hệt monitor cũ nếu chưa đối chiếu phép tổng hợp, ranh giới thời gian và cách xử lý dữ liệu thiếu.

### SLO status và thông báo là các cấu hình khác nhau

Một slice không tốt đóng góp vào phép tính SLO; nó không có nghĩa mỗi slice tự gửi một thông báo đến người trực. Datadog cung cấp SLO alert theo error budget hoặc burn rate cho Time Slice SLO. Nếu cần cảnh báo vận hành, cấu hình loại alert phù hợp và kiểm tra phạm vi overall hoặc group của nó. [SLO Alerts](https://docs.datadoghq.com/monitors/types/slo/)

Dashboard nên giúp người trực đi từ SLO suy giảm đến khoảng thời gian, vùng và metric nguồn. Với pipeline dữ liệu, có thể bổ sung log của job lỗi hoặc trace của truy vấn chậm trong đúng khoảng liên quan. Các tín hiệu đó giải thích nguyên nhân; chúng không tự thay đổi quy tắc phân loại slice.

## 11. Một thiết kế minh họa cho độ mới dữ liệu báo cáo

Giả sử người vận hành cần xem số liệu bán hàng gần hiện tại. Một tiến trình kiểm tra tuổi dữ liệu của báo cáo theo từng vùng và phát gauge riêng. Metric này đo thời gian từ mốc dữ liệu nghiệp vụ gần nhất đã xuất hiện đúng ở nơi người dùng đọc được, không chỉ mốc job bắt đầu chạy.

Bản đặc tả có thể viết như sau. Đây là tài liệu thiết kế, không phải cú pháp Agent hoặc payload API để gửi trực tiếp:

```yaml
name: report_freshness_prod
user_outcome: nguoi_van_hanh_doc_duoc_du_lieu_du_moi
metric: learning.report.data_age_seconds
metric_type: gauge
metric_unit: seconds
scope:
  env: prod
  report: daily_sales
source_sampling: khoang_30_giay_mot_lan
space_aggregation: max_trong_moi_vung
within_slice_aggregation: max
group_by:
  - region
slice_seconds: 60
good_condition: value <= 120
slo_target_percent: 99.5
slo_window_days: 30
owner: nhom_du_lieu_ban_hang
coverage_evidence:
  - do_tre_telemetry
  - so_vung_du_kien_dang_bao
  - so_quan_sat_trong_moi_slice
```

Định nghĩa tốt ở đây là “giá trị lớn nhất đo được trong mỗi phút, sau khi tổng hợp đúng phạm vi vùng, không vượt 120 giây”. Nó không đảm bảo đã quan sát mọi thời điểm liên tục. Chất lượng kết luận còn phụ thuộc tần suất lấy mẫu, đồng hồ và độ đầy đủ của nguồn phát metric.

Khi triển khai trong một môi trường được phép, các tình huống đối chiếu nên thể hiện đúng ý nghĩa của thiết kế:

| Tình huống đã biết | Điều cần thấy trong phép đo |
|---|---|
| Metric ghi nhận 119 giây trong slice | Giá trị này nằm phía tốt của ngưỡng |
| Giá trị đại diện đúng 120 giây | Slice vẫn đạt do comparator là `<=` |
| Có quan sát 180 giây và thiết kế dùng maximum | Giá trị xấu không bị che bởi average |
| Một vùng vi phạm, vùng còn lại đạt | Overall phản ánh slice có nhóm vi phạm |
| Bộ phát ngừng gửi | Timeline và bằng chứng bao phủ cho thấy thiếu dữ liệu, không chỉ nhìn tỷ lệ SLO |
| Hai nguồn có kết quả không nhất quán | Phép tổng hợp theo vùng vẫn đúng với hợp đồng max đã chọn |

Các tình huống này dùng để đối chiếu cách thu thập và cách tính, không phải lý do thay đổi ngưỡng đến khi tất cả đều tốt. Nếu metric đang đo timestamp của job nhưng người dùng vẫn đọc dữ liệu cũ ở cache, cần sửa vị trí quan sát hoặc đổi mô tả phạm vi; tăng ngưỡng chưa giải quyết được sai lệch giữa kết quả người dùng và chỉ dấu đang đo.

Trong tài liệu bàn giao, nên ghi phiên bản định nghĩa. Đổi từ average sang maximum, đổi slice năm phút sang một phút, thêm vùng vào group-by hoặc sửa cách tính tuổi dữ liệu đều có thể làm tỷ lệ thay đổi dù hệ thống chưa đổi hành vi phục vụ. Khi so sánh trước và sau, đặt thay đổi phép đo cạnh lịch sử triển khai và sự cố.

Một mô tả ngắn gắn với SLO có thể là:

```text
Đo độ mới dữ liệu báo cáo bán hàng production theo vùng.
Mỗi slice 1 phút tốt nếu max tuổi dữ liệu đo được không quá 120 giây.
Overall yêu cầu các nhóm vùng đều tốt trong slice.
Missing data được tính uptime theo Time Slice; xem thêm dashboard bao phủ.
Người phụ trách: nhóm dữ liệu bán hàng.
Nguồn điều tra: metric tuổi dữ liệu, log cập nhật báo cáo và trace truy vấn liên quan.
```