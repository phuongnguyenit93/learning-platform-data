# Dùng Histogram cho tập quan sát và chọn độ rộng khoảng

> **Chương:** Phân bố và trạng thái  
> **Module:** `OBSERVABILITY_VISUALIZATION_GRAFANA`  
> **Phạm vi:** Thiết kế dashboard Grafana để truy vấn và trực quan hóa metrics, logs và traces từ Prometheus, Loki, Tempo hoặc nguồn tương thích. Người học sử dụng Explore, panels, variables, transformations, liên kết tín hiệu, phân quyền và provisioning để phân tích sự cố hệ thống.

Một dashboard báo `p95 latency = 620 ms` có thể khiến người vận hành nhận biết yêu cầu đang chậm, nhưng **không cho biết phân bố các request**. Phần lớn request có độ trễ gần nhau hay có một nhóm nhỏ cực chậm? Có hai cụm độ trễ khác biệt không? **Histogram** là một cách trả lời: chia những quan sát dạng số thành các **khoảng giá trị (bins/buckets)** và đếm số quan sát rơi vào từng khoảng.

Điểm quyết định chất lượng biểu đồ không chỉ là chọn visualization **Histogram**, mà là chọn **dữ liệu đầu vào thật sự đại diện cho các quan sát** và một **độ rộng khoảng (bucket size/bin width)** hợp lý. Khoảng quá nhỏ tạo biểu đồ răng cưa, khoảng quá lớn che khuất hình dạng phân bố. Trong hệ observability, còn phải phân biệt **Histogram panel do Grafana tính từ các giá trị** với **metric histogram đã có bucket trong Prometheus**; hai khái niệm liên quan nhưng không thể thay thế tùy ý.

**Sau bài này, người học có thể:** xác định khi nào cần Histogram thay vì Time series/Heatmap; đọc trục, số lượng quan sát, khoảng trống và ngoại lệ; tính và kiểm tra số mẫu trong từng khoảng; cấu hình bucket size/offset trong Grafana; so sánh hai tập quan sát mà không để lệch kích thước mẫu; và đưa những phát hiện trở lại Explore, logs hoặc traces để điều tra.

## 1. Histogram trả lời câu hỏi nào?

Histogram mô tả **phân bố của các giá trị số** trong một tập quan sát. Ví dụ mỗi dòng dữ liệu là thời lượng của **một request checkout** được ghi trong môi trường thử nghiệm.

| Câu hỏi | Histogram giúp trả lời? | Công cụ thường hợp hơn nếu không |
|---|---|---|
| Các request thường mất bao lâu? | **Có**: vùng độ trễ tập trung | — |
| Có đuôi độ trễ cao hoặc nhiều cụm giá trị không? | **Có**: xem khoảng ít/nhiều mẫu | — |
| Trong 30 phút, thời điểm nào bắt đầu chậm? | Chỉ gián tiếp, nếu so nhiều khoảng | **Time series** hoặc **Heatmap theo thời gian** |
| Request cụ thể nào gây chậm? | **Không**: Histogram đã gộp quan sát | Logs và trace từ **Loki/Tempo** |
| p95 có vượt ngưỡng trong từng phút không? | Không trực tiếp khi chỉ có Histogram tổng hợp | Time series của percentile đã tính đúng |
| Dịch vụ đang Running, Warning hay Failed? | Không phù hợp với trạng thái rời rạc | **State timeline**, **Status history** hoặc Table |

**Trục X** của Histogram là **giá trị đại lượng**, chẳng hạn độ trễ tính bằng mili giây; **trục Y** thường là **số quan sát** trong mỗi khoảng. Trục X **không phải thời gian**, trừ khi dữ liệu đang phân bố là thời lượng hoặc một đại lượng mang đơn vị thời gian.

~~~mermaid
flowchart LR
    A["20 quan sát latency (ms)"] --> B["Chọn khoảng 100 ms"]
    B --> C["Gán mỗi quan sát vào một bin"]
    C --> D["Đếm số quan sát mỗi bin"]
    D --> E["Histogram: X = latency, Y = count"]
    E --> F["Đọc trung tâm, độ phân tán, đuôi và outliers"]
~~~

Khi cần điều tra nguyên nhân, một khoảng độ trễ cao chỉ cho biết **có quan sát chậm**. Để biết đó là checkout hay payment, endpoint nào, bản triển khai nào hoặc span nào bị chờ, phải giữ **labels/thuộc tính gốc** và đi sâu bằng các query hoặc links phù hợp.

## 2. Thống nhất từ vựng: quan sát, bin, bucket, count

| Thuật ngữ | Định nghĩa | Ví dụ |
|---|---|---|
| **Observation (quan sát)** | Một giá trị số đo được ở một đối tượng/sự kiện xác định | Một request có latency `205 ms` |
| **Sample (mẫu)** | Giá trị được thu thập cho tập dữ liệu; ở bài này thường là một observation | 20 thời lượng request được ghi |
| **Bin / bucket** | Một **khoảng giá trị** dùng để gom các observation | 200–300 ms |
| **Bin width / bucket size** | Độ rộng của khoảng trên trục X | 100 ms |
| **Bin edge** | Ranh giới giữa các khoảng | 0, 100, 200, 300... ms |
| **Count / frequency** | Số quan sát rơi vào một bin | 5 request trong bin 200–300 ms |
| **Relative frequency** | Tỷ lệ count của một bin so với tổng số mẫu | 5/20 = 25% |
| **Bucket offset** | Dịch chuyển vị trí ranh giới các bin khi visualization hỗ trợ | Bins bắt đầu ở 50, 150, 250... thay vì 0, 100, 200... |

Lưu ý: trong Prometheus, tên **histogram bucket** còn dùng cho chuỗi metric `_bucket` chứa **counter tích lũy đến một ngưỡng `le`**. Đây không phải dữ liệu bin count độc lập của một histogram trong Grafana. Sự khác biệt này rất quan trọng và sẽ được làm rõ ở phần 9.

### Quy ước ranh giới

Để tính tay, ta dùng các khoảng **trái đóng, phải mở**, ví dụ `[100, 200)` chứa 100 và các giá trị nhỏ hơn 200, không chứa 200. Một giá trị ở đúng mép 200 sẽ được tính vào `[200, 300)`. Các công cụ có thể có quy tắc xử lý bin edge riêng, vì vậy cần xem mô tả/tooltip và xác minh bằng dữ liệu nhỏ trong phiên bản Grafana đang chạy; không suy ra chính xác quy tắc của tất cả plugin từ quy ước minh họa.

## 3. Tính bằng tay từ 20 quan sát độ trễ

Giả sử dịch vụ `checkout` ghi được **20 giá trị độ trễ request**, đơn vị **milliseconds**, đã sắp tăng dần:

~~~text
45, 73, 91, 104, 126,
148, 165, 184, 199, 205,
226, 248, 273, 289, 305,
338, 362, 415, 489, 620
~~~

Đây là **dữ liệu giả lập cho việc học**, không phải log/trace hoặc metric mặc định có sẵn. Tập mẫu nhỏ giúp tự kiểm tra phép gom nhóm, nhưng **không đủ** để kết luận tỷ lệ lỗi/độ trễ của một hệ production.

Chọn **bucket size = 100 ms**, offset để ranh giới lần lượt là 0, 100, 200, ...:

| Bin độ trễ (ms) | Các quan sát rơi vào bin | Count | Tỷ lệ trên 20 mẫu |
|---|---|---:|---:|
| [0, 100) | 45, 73, 91 | 3 | 15% |
| [100, 200) | 104, 126, 148, 165, 184, 199 | 6 | 30% |
| [200, 300) | 205, 226, 248, 273, 289 | 5 | 25% |
| [300, 400) | 305, 338, 362 | 3 | 15% |
| [400, 500) | 415, 489 | 2 | 10% |
| [500, 600) | Không có | 0 | 0% |
| [600, 700) | 620 | 1 | 5% |
| **Tổng** | **20 quan sát** | **20** | **100%** |

Ví dụ dạng văn bản:

~~~text
Latency (ms)    Count
  0–100         ███         3
100–200         ██████      6
200–300         █████       5
300–400         ███         3
400–500         ██          2
500–600                     0
600–700         █           1
~~~

**Nhận xét đúng:** Nhiều quan sát nằm trong 100–300 ms; một quan sát ở 620 ms tạo đuôi phải; bin 500–600 ms không có mẫu trong tập minh họa. **Nhận xét không đủ căn cứ:** “95% traffic production nhanh hơn 500 ms” hoặc “lỗi chỉ xảy ra với request 620 ms”. Cần thêm mẫu, hiểu sampling, kết nối dữ liệu lỗi và kiểm chứng bằng nguồn.

### Phép kiểm tra tối thiểu

1. Tổng counts bằng tổng số observations: **3 + 6 + 5 + 3 + 2 + 0 + 1 = 20**.
2. Tất cả giá trị từ 45 đến 620 ms được phân vào **đúng một** bin.
3. Unit trên trục X là **ms**, không phải seconds hay requests/second.
4. Count là số observations, **không phải** tổng latency tính bằng ms.
5. Nếu có giá trị rỗng/không phải số trong nguồn, phải quyết định có loại hay không và ghi rõ số mẫu hợp lệ còn lại.

## 4. Tại sao độ rộng khoảng thay đổi hình dạng phân bố?

Vẫn 20 quan sát trên, nhưng thay bằng **bucket size = 200 ms**:

| Bin (ms) | Count |
|---|---:|
| [0, 200) | 9 |
| [200, 400) | 8 |
| [400, 600) | 2 |
| [600, 800) | 1 |
| **Tổng** | **20** |

Với 200 ms/bin, biểu đồ chỉ còn bốn cột. Hình nhìn **mượt và gọn hơn**, nhưng ta không còn thấy rõ cụm 100–200 so với 200–300 ms. Nếu giảm còn **20 ms/bin**, tập mẫu này sẽ tạo nhiều cột rất thấp hoặc trống; các biến động ngẫu nhiên dễ bị đọc nhầm thành nhiều “đỉnh”.

### Hai cực trị cần tránh

| Chọn quá nhỏ | Chọn quá lớn |
|---|---|
| Nhiều bins rỗng, hình dạng gồ ghề | Ít bins, che mất nhiều cụm quan sát |
| Dễ phóng đại nhiễu khi ít mẫu | Dễ che outliers/tail nhỏ |
| Tốn chỗ và khó giải thích | Không phân biệt tốt vùng sát ngưỡng |
| Phân biệt tốt hơn các biến đổi nhỏ khi có đủ dữ liệu | Phù hợp hơn cho overview nhưng giảm độ chi tiết |

**Bucket width là một quyết định phân tích**, không phải tùy chọn trang trí. Nếu mục tiêu là tìm nhóm latency nằm ngay sát ngưỡng SLO 300 ms, bucket rộng 500 ms có thể làm ranh giới 300 ms mất ý nghĩa.

### Bucket offset cũng ảnh hưởng kết luận trực quan

Với width 100 ms, các bin [0,100), [100,200) khác [50,150), [150,250). Dù width giữ nguyên, việc dịch ranh giới có thể khiến một cụm quan sát bị chia hoặc dồn lại thành các cột khác nhau.

Vì vậy, khi **so sánh hai nhóm dịch vụ hoặc hai lần triển khai**, nên cố định **cả width lẫn offset/ranh giới**, giữ cùng đơn vị và phạm vi trục X. Không nên đặt hai histogram cạnh nhau mà một panel chia bin tại 100, 200, ... còn panel kia tại 50, 150, ... rồi kết luận phân bố thay đổi dựa vào độ cao cột.

## 5. Cách chọn bucket size có cơ sở

Không có một độ rộng đúng cho mọi dữ liệu. Hãy bắt đầu từ **đơn vị, độ chính xác mẫu, mục tiêu điều tra, kích thước tập dữ liệu và hình dạng phân bố**.

### Cách 1 — Dựa vào ý nghĩa nghiệp vụ

Nếu độ trễ thường ở khoảng 0–2.000 ms và ngưỡng mục tiêu là 300 ms, có thể thử:

- **25–50 ms** nếu có đủ nhiều quan sát và cần xem thay đổi quanh 300 ms.
- **100 ms** để nhìn rõ phân bố tổng quan ở các mức dưới giây.
- **250–500 ms** khi chủ yếu cần biết vùng chậm ở mức vài giây.

Các độ rộng trên chỉ là **điểm khởi đầu minh họa**, không phải chuẩn riêng của Grafana. Với thời lượng CPU tính bằng microseconds hoặc kích thước payload tính bằng bytes, con số hoàn toàn khác.

### Cách 2 — Chọn số bins mục tiêu

Nếu tập dữ liệu trải từ `min` đến `max`, và muốn khoảng `k` bins, độ rộng sơ bộ:

\[
h \approx \frac{\max(x)-\min(x)}{k}
\]

Với ví dụ 45–620 ms và muốn khoảng 6 bins:

\[
h \approx \frac{620-45}{6} \approx 95{,}8\text{ ms}
\]

Làm tròn thành **100 ms/bin** là một lựa chọn dễ đọc. Sau đó chọn mốc bắt đầu hợp lý, chẳng hạn 0 ms.

Đây là **công thức chọn độ rộng sơ bộ**, không quyết định ngưỡng thống kê tối ưu. Nếu nhiều ngoại lệ cực lớn kéo `max` lên cao, cách dựa vào toàn bộ khoảng min–max có thể tạo nhiều bins trống trong vùng tập trung.

### Cách 3 — Quy tắc thống kê khi có đủ dữ liệu

Với `n` observations, một số quy tắc tham khảo:

| Quy tắc | Ý tưởng | Hạn chế |
|---|---|---|
| **Sturges** | Số bin ước lượng `k ≈ 1 + log₂(n)` | Có thể quá ít bins khi dữ liệu lớn hoặc phân bố phức tạp |
| **Square-root** | Số bin khoảng `k ≈ √n` | Dễ dùng, chưa xét độ phân tán dữ liệu |
| **Freedman–Diaconis** | Width `h = 2 × IQR × n^(-1/3)` | Khá bền vững trước outlier nhưng không hữu ích khi IQR = 0 hoặc ít giá trị phân biệt |

`IQR` là khoảng tứ phân vị `Q3 − Q1`. Những quy tắc này cung cấp **điểm xuất phát để thử**, không thay thế câu hỏi vận hành. Grafana có thể tự ước lượng width khi bạn để chế độ tự động, nhưng **không nên khẳng định Grafana bắt buộc sử dụng một quy tắc cụ thể** nếu chưa kiểm tra phiên bản và cách tính.

### Quy trình lựa chọn thực tế

1. Xem **min, max, số observations hợp lệ, median, p95** nếu có tính sẵn hợp lệ.
2. Chọn width đầu tiên dựa trên đơn vị và câu hỏi: với latency thử 100 ms.
3. Xem histogram ở **một width nhỏ hơn và một width lớn hơn** (ví dụ 50, 100 và 200 ms).
4. Kiểm tra hình dạng chính có bền vững không: cụm lớn, đuôi dài, khoảng trống và tỷ lệ vượt ngưỡng.
5. Cố định width/offset khi dùng để **so sánh** nhiều dịch vụ hoặc giai đoạn.
6. Ghi rõ width và phạm vi thời gian trong title/description của panel để người sau hiểu thống kê đang được xem.

## 6. Chuẩn bị dữ liệu để đưa vào Grafana Histogram

Histogram cần **những giá trị số phù hợp** hoặc cấu trúc dữ liệu thống kê đã được panel hỗ trợ. Hình dạng an toàn để học là **mỗi hàng một observation và một cột số đo rõ đơn vị**.

Ví dụ dạng bảng:

| request_id | service | duration_ms |
|---|---|---:|
| r-001 | checkout | 45 |
| r-002 | checkout | 73 |
| r-003 | checkout | 91 |
| r-004 | checkout | 104 |

`request_id` chỉ để nhận diện trong ví dụ; không cần đưa định danh cá nhân hoặc dữ liệu nhạy cảm vào panel. Histogram sử dụng **giá trị số của `duration_ms`** để gộp bins, không thể tính phân bố chính xác nếu chỉ có một số tổng hoặc p95.

### Các nguồn dữ liệu có thể cung cấp observations

| Nguồn | Cách lấy số đo | Điều cần kiểm tra |
|---|---|---|
| **SQL / data source bảng tương thích** | Một dòng cho mỗi request hoặc đo lường | Có cột số, bộ lọc time range, đúng đơn vị và số mẫu |
| **Loki** | Logs có trường numeric `duration_ms` sau parse/extract, nếu phiên bản/plugin hỗ trợ | Log không thiếu sự kiện, field đã thành number, giới hạn số log lines |
| **Prometheus gauge** | Chuỗi giá trị được lấy mẫu theo thời gian | Đây là **phân bố những điểm gauge được scrape**, không phải phân bố từng request |
| **Prometheus histogram metric** | Các counter `_bucket` đại diện số observation tích lũy theo ngưỡng | **Không** nạp trực tiếp các số cumulative `_bucket` như raw observations |
| **Tempo trace data** | Thời lượng spans/traces từ tìm kiếm hoặc bảng có numeric duration phù hợp | Sampling, retention, loại span và tính đại diện; không tự giả định mọi plugin trả raw observations cho Histogram |

Một trường **chuỗi** `"245 ms"` không tự tương đương số `245`. Khi cần, dùng nguồn query hoặc transformation **Convert field type** phù hợp để chuyển kiểu và chuẩn hóa unit. Những giá trị không parse được cần được xử lý/tính vào số lượng bị loại.

### Ví dụ SQL khi có bảng quan sát request

Nếu nguồn PostgreSQL giả định có bảng `request_events` và các cột `event_time`, `service`, `duration_ms`:

~~~sql
SELECT duration_ms
FROM request_events
WHERE $__timeFilter(event_time)
  AND service = 'checkout'
  AND duration_ms IS NOT NULL;
~~~

Đây là **truy vấn minh họa cấu trúc đầu vào**, không đòi người học phải tạo PostgreSQL. Macro `$__timeFilter` cần được Grafana xử lý trong data source SQL tương thích; nếu chạy trực tiếp ngoài Grafana phải thay bằng điều kiện thời gian thật. Kiểm tra quyền query và giới hạn bản ghi trước khi đọc một tập dữ liệu quá lớn.

### Ví dụ khi dữ liệu gốc ở Loki

Giả sử một dòng log có nội dung JSON:

~~~json
{
  "service": "checkout",
  "duration_ms": 245,
  "status": 200,
  "trace_id": "trace-example-001"
}
~~~

Trong Explore có thể bắt đầu bằng LogQL:

~~~logql
{service="checkout",env="staging"} | json | __error__ = ""
~~~

Sau đó kiểm tra khả năng chuyển kết quả log thành **Table/Data frame có trường `duration_ms` kiểu number** bằng chế độ truy vấn/transformations được plugin hỗ trợ. Chỉ khi đã có từng giá trị số tương ứng với từng sự kiện, mới dùng Histogram để nhóm quan sát. **Đừng** lấy số dòng log theo phút hoặc kết quả `count_over_time` rồi gọi nó là phân bố latency của từng request.

Một request có thể sinh nhiều log lines; nếu muốn histogram độ trễ **mỗi request**, phải đảm bảo **một observation đúng cho một request** hoặc dùng quy tắc lọc/khử trùng thích hợp. Nếu logs chỉ được ghi cho lỗi, histogram thu được là phân bố **trong nhóm lỗi**, không đại diện toàn bộ traffic.

## 7. Dựng Histogram panel trong Grafana

Tên tùy chọn và vị trí điều khiển có thể khác nhau theo phiên bản Grafana và data source, nhưng quy trình chính:

1. Vào dashboard cần thiết, chọn **Add visualization** hoặc sửa panel đang có.
2. Chọn data source đã thử trong **Explore** và chạy query trả về những **quan sát dạng số**.
3. Trong **Visualization**, chọn **Histogram**.
4. Mở **Table view** hoặc **Inspect → Data**, xác nhận có cột numeric thực (ví dụ `duration_ms`), giá trị nằm trong đơn vị mong muốn và số dòng hợp lý.
5. Nếu kết quả có nhiều numeric fields như `duration_ms`, `status_code`, `request_size_bytes`, chỉ chọn field cần lập phân bố bằng **Filter fields by name** hoặc transformation phù hợp. Không gom các đại lượng khác đơn vị vào cùng histogram.
6. Tại phần tùy chọn Histogram, tìm **Bucket size**. Chọn độ rộng như `100` khi dữ liệu gốc được lưu dưới đơn vị **milliseconds**.
7. Nếu phiên bản cho phép **Bucket offset**, đặt ranh giới ổn định, ví dụ offset phù hợp để các bins bắt đầu từ mốc 0, 100, 200... ms.
8. Đặt **Field unit** đúng cho trục giá trị: milliseconds (hoặc time unit tương ứng). Chọn tên panel rõ: `Checkout request duration distribution (100 ms bins)`.
9. Kiểm tra trục và tooltip: mỗi cột thể hiện khoảng độ trễ và số quan sát trong khoảng, không phải mean latency hay số request/giây.
10. Lưu dashboard, đổi time range rồi quan sát sự thay đổi **mẫu đầu vào** và histogram; đừng nhầm thay đổi phân bố với thay đổi width.

### Tự động hay cố định bucket size?

- **Auto/default:** hữu ích trong khám phá nhanh khi chưa biết khoảng biến thiên. Tuy nhiên độ rộng có thể phụ thuộc dữ liệu, kích thước panel hoặc hành vi phiên bản; **không dùng như cam kết độ rộng chung** giữa các dashboard.
- **Fixed bucket size:** phù hợp bài học đo đạc, SLO hoặc so sánh nhiều panel. Quy định rõ đơn vị; `100` trên dữ liệu milliseconds rất khác `100` trên dữ liệu seconds.
- **Bucket offset:** nếu có, giữ cùng giá trị khi so sánh, vì thay offset có thể thay count từng cột dù observations không đổi.
- **Combine series:** khi phiên bản Histogram hỗ trợ, tùy chọn này có thể gộp các series đầu vào thành một phân bố. **Chỉ bật nếu câu hỏi thật sự muốn phân bố chung**; việc gộp checkout và payment có thể che khác biệt giữa hai service.

**Tuyệt đối không dùng `Bucket size = 100` mà không xác minh unit của giá trị gốc.** Cột `duration_seconds = 0.245` có nghĩa 245 ms; cần tính/gán width theo seconds, ví dụ `0.1` giây tương ứng 100 ms. Việc chỉ đặt unit hiển thị là ms không nhất thiết biến các giá trị số gốc thành milliseconds để thuật toán gom bin.

## 8. Đọc Histogram đúng cách trong vận hành

### 8.1. Đếm, tần suất và kích thước mẫu

Nếu một bin chứa 50 observations trong **500 mẫu**, nó đại diện 10% của tập này; nếu chứa 50 observations trong **5.000 mẫu**, chỉ còn 1%. Khi traffic thay đổi, **chiều cao count tuyệt đối không đủ để nói tỷ lệ request chậm tăng**.

Do đó:

- Ghi **tổng observations `n`** và time range trên dashboard hoặc description.
- Nếu so sánh hai giai đoạn có lưu lượng khác biệt, xem **tỷ trọng bins** hoặc một phép chuẩn hóa được định nghĩa rõ (nếu visualization hỗ trợ).
- Đừng tự giả định **trục Y luôn là percent**. Histogram thông thường có trục Y là counts; muốn phần trăm phải tính/hiển thị đúng công thức và công cụ hỗ trợ.
- Nếu dùng dữ liệu sampling, count trên biểu đồ là count **mẫu đã thu thập**, không nhất thiết tổng số sự kiện hệ thống.

### 8.2. Đuôi dài và outliers

Một cột rất xa ở 620 ms trong tập 20 mẫu cho thấy có **quan sát chậm hơn đa số**. Tuy nhiên:

1. Kiểm tra đơn vị, timestamp và độ tin cậy của observation.
2. Kiểm tra có dữ liệu lỗi đo đạc/timeout bị mã hóa thành giá trị thời gian quá lớn không.
3. Xem những request có latency cao trong logs hoặc traces nếu còn các khóa tương quan.
4. So sánh histogram của checkout với baseline và environment tương ứng.
5. Không chỉ nhìn đuôi rồi suy ra **nguyên nhân** (CPU, I/O, database hay network) nếu không có tín hiệu bổ sung.

### 8.3. Phân bố lệch và nhiều đỉnh

Một histogram lệch phải có thể chỉ ra nhiều request nhanh và ít request cực chậm. Nhiều đỉnh có thể là sự pha trộn endpoint/route, kích thước payload hoặc loại operation khác nhau; cũng có thể là artefact do bin width/offset. Hãy lọc hoặc tách theo route/service trước khi kết luận có “hai chế độ vận hành”.

Histogram chỉ thể hiện **phân bố gộp** trong khoảng thời gian chọn. Nếu spike xảy ra 1 phút rồi biến mất giữa 24 giờ dữ liệu, histogram cả ngày có thể che nó. Khi mục tiêu là xem **phân bố thay đổi qua thời gian**, chọn **Heatmap**, hoặc Time series percentiles rồi drill down.

## 9. Không nhầm Grafana Histogram với histogram metric Prometheus

Prometheus **classic histogram** thường phát các chuỗi:

~~~text
http_request_duration_seconds_bucket{le="0.1",service="checkout"}
http_request_duration_seconds_bucket{le="0.3",service="checkout"}
http_request_duration_seconds_bucket{le="1.0",service="checkout"}
http_request_duration_seconds_bucket{le="+Inf",service="checkout"}
http_request_duration_seconds_sum{service="checkout"}
http_request_duration_seconds_count{service="checkout"}
~~~

**Các chuỗi `_bucket` là counters tích lũy:** `le="0.3"` đếm tất cả observations **≤ 0,3 giây**, không chỉ riêng bin 0,1–0,3 giây. Trong ví dụ hư cấu ở một thời điểm, có thể có:

| Ngưỡng `le` | Cumulative count |
|---|---:|
| 0.1 s | 3 |
| 0.3 s | 14 |
| 1.0 s | 20 |
| +Inf | 20 |

Nếu muốn đếm các quan sát trong khoảng **(0,1; 0,3] giây**, phải **lấy hiệu 14 − 3 = 11** cho cùng nhóm nhãn và cùng phạm vi thời gian. **Không** coi 14 là count riêng của bin 0,1–0,3 giây. Với counter qua một khoảng thời gian, cần tính thay đổi/rate của từng cumulative bucket trước khi suy ra các count không chồng nhau.

### Ví dụ p95 từ classic histogram

Để ước lượng p95 latency trong cửa sổ của Grafana, có thể dùng:

~~~promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(
      http_request_duration_seconds_bucket{
        service="checkout",
        env="staging"
      }[$__rate_interval]
    )
  )
)
~~~

Đây là **ước lượng percentile từ bucket counter**, không phải danh sách từng request gốc. Nó phù hợp **Stat/Time series** của p95 theo thời gian và cần xem xét độ phân giải buckets đã instrument. Muốn thấy phân bố **qua thời gian** từ classic histogram, hãy cân nhắc **Heatmap** với dữ liệu bucket/rate và cấu hình phù hợp thay vì đẩy thẳng `_bucket` cumulative vào Histogram đang mong chờ raw observations.

### Vì sao “vẽ lại histogram” từ Prometheus không đơn giản?

1. Classic histogram **đã chọn ranh giới bucket ngay từ instrumentation**. Bạn không thể tái tạo chính xác các quan sát trong bin 100–200 ms nếu nguồn chỉ có bucket ở 100 và 300 ms.
2. `_bucket` là **cumulative**; cần xử lý rate/increase và lấy chênh lệch giữa các ngưỡng để có counts không chồng nhau.
3. **Native histograms** trong Prometheus có cấu trúc và hàm xử lý khác classic `_bucket`; không áp dụng nguyên xi công thức cho hai loại.
4. Một Histogram trên các giá trị `rate(http_requests_total[5m])` là **phân bố của các điểm rate được đánh giá theo thời gian**, không phải phân bố latency từng request.
5. Mọi kết luận so sánh cần tính đến scrape interval, time range, sampling/retention và khác biệt nhãn.

Do đó, với Prometheus histogram metrics, thiết kế cần bắt đầu từ **dữ liệu nguồn và câu hỏi**, không từ việc chọn một visualization tên “Histogram” rồi giả định Grafana sẽ tự khôi phục tất cả request.

## 10. Histogram, Heatmap, Time series hay Bar chart?

| Visualization | Trục X | Trục Y | Mục tiêu chính |
|---|---|---|---|
| **Histogram** | Khoảng **giá trị** của observation | Số/tỷ trọng observation trong khoảng theo cấu hình | Xem **phân bố** của một tập quan sát |
| **Heatmap** | Thường là **thời gian** | Bucket **giá trị** | Xem phân bố thay đổi **qua thời gian** bằng màu |
| **Time series** | **Thời gian** | Giá trị chỉ số | Xem xu hướng như p95, RPS, error ratio |
| **Bar chart** | Danh mục | Giá trị số theo danh mục | So sánh service, endpoint hoặc loại lỗi |
| **State timeline / Status history** | Thời gian | Trạng thái hoặc các hàng thực thể | Xem khoảng hoạt động/cảnh báo/thất bại |

Ví dụ:

- **Histogram:** “Trong 30 phút, checkout có bao nhiêu request trong mỗi khoảng 100 ms?”
- **Heatmap:** “Tại phút nào trong 30 phút, phân bố latency chuyển từ 100–300 ms sang 500–1.000 ms?”
- **Time series:** “p95 checkout tăng từ lúc nào?”
- **Bar chart:** “Service nào có tỷ lệ lỗi 5xx cao nhất?”
- **State timeline:** “Pod chuyển trạng thái Ready/NotReady lúc nào?”

Các panel bổ trợ nhau. Với một sự cố, có thể dùng Time series phát hiện p95 tăng, Heatmap xác nhận phân bố thay đổi theo thời điểm, Histogram xem một **time window đã chọn**, và logs/traces để mở những request chậm.

## 11. So sánh hai tập dữ liệu mà không gây hiểu nhầm

Giả sử muốn so sánh latency `checkout` trước và sau deploy:

| Yếu tố cần giữ nhất quán | Vì sao quan trọng |
|---|---|
| **Unit và kiểu số** | 0,3 seconds phải tương đương 300 ms |
| **Bucket size và offset** | Bins không khớp sẽ làm so sánh độ cao sai |
| **Phạm vi trục X** | Tránh zoom mỗi nhóm khác nhau để tạo ấn tượng phân bố khác |
| **Định nghĩa mỗi observation** | Không so một sample/request với một sample/scrape |
| **Khoảng thời gian/độ dài giai đoạn** | Tập dài hơn thường có nhiều observations hơn |
| **Tổng count và sampling** | Count thô khác nhau vì traffic hoặc tỷ lệ lấy mẫu |
| **Service, route, environment, version** | Tránh so hai nhóm workload khác bản chất |

### Count hay percentage?

Giả sử trước deploy có 1.000 requests, sau deploy có 2.000 requests. Nếu bin chậm > 400 ms có lần lượt 50 và 80 requests:

- Count tăng từ **50 → 80**, nhưng
- Tỷ trọng giảm từ **5% → 4%**.

Nói “request chậm tăng 60%” là đúng về **số lượng tuyệt đối**, nhưng nói “tỷ lệ request chậm xấu đi” lại **không đúng** trong ví dụ. Khi so sánh hành vi hệ thống, nên xem cả **count lẫn proportion**, cùng traffic, sampling và định nghĩa threshold.

Nếu Histogram trong phiên bản đang dùng không hỗ trợ trực tiếp hiển thị theo tỷ lệ, có thể chuẩn bị **dữ liệu per-bin đã chuẩn hóa** ở backend/transformations và dùng visualization phù hợp. Đừng chỉ đổi unit của counts thành percent: nó không tính phép chia cho tổng observations.

### Combine series không phải lúc nào cũng hợp lý

Trong Grafana Histogram, gộp hai series có thể có ích khi chúng là hai phần của **cùng một quần thể** và bạn muốn phân bố tổng. Nhưng khi checkout nhanh và payment chậm, gộp hai tập có thể tạo một histogram khó hiểu, mất khả năng xác định dịch vụ nào tạo đuôi. Khi mục tiêu là tìm bottleneck theo service, giữ **phân nhóm service** hoặc tạo panel riêng rồi so sánh với cùng bins/units.

## 12. Bẫy dữ liệu: vì sao hình đẹp vẫn có thể sai?

### 12.1. Thiếu observations hoặc bị giới hạn số dòng

Nếu Loki chỉ trả **tối đa một số log lines** hoặc query SQL có `LIMIT`, Histogram có thể bỏ qua nhiều request ngoài giới hạn. Đừng khẳng định đây là phân bố “toàn bộ requests” trừ khi đã xác minh mức bao phủ, sampling và limit.

### 12.2. Dữ liệu không đại diện

Nếu chỉ log các request timeout, Histogram sẽ chỉ mô tả **latency của các timeout đã được ghi log**, chứ không mô tả latency của tất cả requests. Nếu tracing sampling ưu tiên requests chậm/lỗi, Histogram lấy từ traces có thể lệch về đuôi dài.

### 12.3. Đơn vị sai hoặc trộn đại lượng

Đừng gộp `duration_ms` và `duration_seconds` thành một cột nếu chưa quy đổi. Cũng không gom request latency với payload size vào một Histogram vì hai trường đều là number nhưng **đơn vị khác nhau**.

### 12.4. Counter và gauge bị hiểu sai

Histogram từ các điểm `rate(http_requests_total[5m])` trả về một phân bố **requests/s theo thời điểm đánh giá**, không phải ước lượng số request thuộc từng độ trễ. Histogram của gauge CPU có thể hữu ích để hỏi “CPU thường nằm ở vùng sử dụng nào trong 24 giờ”, nhưng từng quan sát là **một lần scrape/đánh giá**, không nhất thiết có trọng số thời gian tương đương khi scrape bị gián đoạn.

### 12.5. Bins có zero và observations ngoài khoảng

Bin count = 0 có nghĩa không có sample hợp lệ trong khoảng theo dữ liệu đang xử lý. Điều đó **khác** với query không có dữ liệu. Outliers ở rất xa có thể buộc trục X mở rộng, làm những bins chính trông dồn lại; khi điều chỉnh hiển thị, cần ghi rõ có lọc hoặc cắt phạm vi và báo số observations bị bỏ.

### 12.6. Lệch timezone, time range và biến dashboard

Histogram cả ngày có thể khác Histogram 15 phút vì **tập quan sát đã đổi**, ngay cả khi width giữ nguyên. Khi đối chiếu với metrics/logs/traces, xác nhận cùng service, environment, route, time range và timezone. Một màu cột “đỏ” không chứng minh mức độ lỗi nếu chưa có ngưỡng/legend với ý nghĩa rõ.

## 13. Tình huống điều tra: tail latency checkout tăng sau deploy

**Bối cảnh giả định:** dashboard Prometheus báo p95 checkout tăng sau một bản deploy. Nhóm muốn biết độ trễ tăng cho mọi request hay chỉ một nhóm nhỏ.

### Bước 1 — Định nghĩa hai tập quan sát

Chọn khoảng **trước deploy** và **sau deploy** có độ dài và workload có thể so sánh. Dữ liệu phải có **latency mỗi request** hoặc một thống kê histogram nguồn được xử lý đúng; không biến một chuỗi p95 mỗi phút thành “raw latency per request”.

### Bước 2 — Dựng hai Histogram

Với dữ liệu request duration từ nguồn phù hợp:

1. Chọn `checkout`, cùng environment/route khi có thể.
2. Dùng một field số `duration_ms` và bucket size **100 ms** ở cả hai panel.
3. Giữ cùng bucket offset và phạm vi trục X.
4. Ghi rõ tổng số mẫu mỗi giai đoạn; cân nhắc tỷ lệ per-bin khi lượng traffic khác nhau.
5. Kiểm tra có ngoại lệ cực lớn, giá trị bị cắt, hoặc phần log/trace không được ingest.

### Bước 3 — Đặt giả thuyết

| Dấu hiệu trong Histogram | Giả thuyết cần kiểm chứng |
|---|---|
| Toàn bộ phân bố dịch sang phải | Thời gian xử lý trung bình của nhiều request tăng |
| Chỉ có đuôi bên phải dài hơn | Một nhóm nhỏ request chậm hoặc workload khác |
| Hai đỉnh rõ | Có thể trộn hai endpoint/dependency/đường xử lý khác nhau |
| Tăng counts ở mọi bin | Có thể chỉ vì traffic/số mẫu tăng, chưa chắc phân bố xấu đi |
| Histogram gần như không đổi nhưng p95 panel khác tăng | Có thể khác time range, đơn vị, sampling, nguồn dữ liệu hoặc cách tính |

### Bước 4 — Đi sâu bằng tín hiệu khác

- **Prometheus / Explore:** kiểm tra requests/s, error ratio và p95 theo thời gian, chú ý `rate()` và bucket schema.
- **Loki / Logs Drilldown:** lọc request chậm trong khoảng nghi vấn, tìm route, version, thông điệp timeout và `trace_id` nếu có.
- **Tempo / Traces Drilldown:** mở một trace chậm đã được lưu, kiểm tra spans của checkout/payment và thời gian chờ.
- **Provisioning/quyền:** nếu dashboard được quản lý qua Git, lưu width/queries/field options theo nguồn quản lý; không chỉnh production một cách tự phát. Các links sang logs/traces cần tôn trọng quyền data source và tránh làm lộ IDs/metadata nhạy cảm.

**Kết luận đúng mức:** Histogram cung cấp bằng chứng về **hình dạng phân bố của tập mẫu**. Nó không trực tiếp xác định lỗi ở CPU, database, network hay deployment. Cần thêm điều tra có liên kết thời gian/service/request trước khi xác nhận nguyên nhân.

## 14. Lỗi thường gặp và cách xử lý

| Hiện tượng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Histogram chỉ có một cột rất cao | Bucket quá rộng, unit sai hoặc giá trị gần nhau | Đọc min/max, giảm width, kiểm tra field number |
| Có hàng trăm cột mảnh và nhiều khoảng trống | Width quá nhỏ so với tập mẫu | Tăng width, xem count tổng và độ tin cậy mẫu |
| Hai histogram trông khác dù dữ liệu gần giống | Auto width/offset, trục hoặc số mẫu khác | Cố định width/offset và so cùng time range/units |
| Đuôi request chậm biến mất | Trục bị cắt, filter/limit hoặc nguồn chỉ giữ một phần dữ liệu | Inspect, kiểm tra giá trị lớn nhất và log/query limit |
| Trục X ghi milliseconds nhưng cột gom sai | Giá trị gốc tính bằng seconds; chỉ đổi display unit | Quy đổi numeric hoặc đặt width tương ứng với đơn vị gốc |
| Panel hiển thị mã trạng thái trong histogram latency | Lấy nhầm field số như `status_code` | Filter fields by name chỉ giữ `duration_ms` |
| Grafana báo No data | Không có numeric field, query trống, time range sai | Explore và Inspect → Data, kiểm tra type và values |
| Có nhiều dòng logs nhưng count thấp bất thường | Bị line limit, parsing lỗi hoặc dropped samples | Đối chiếu raw log count và số observations sau transform |
| Dùng `_bucket` Prometheus rồi counts kỳ lạ | Đã lấy cumulative counters làm raw observations | Dùng xử lý histogram đúng hoặc Heatmap từ bucket data phù hợp |
| Histogram của RPS bị gọi là latency | Query lấy `rate(http_requests_total)` thay vì request duration | Xác nhận đơn vị/ý nghĩa của mỗi observation |
| Gộp hai dịch vụ làm mất outlier | Combine series che phân bố theo service | Tách nhóm hoặc dùng panels với cùng bins |
| Dữ liệu lỗi biến thành `0 ms` | Thao tác replace null bằng 0 không có căn cứ | Giữ null/loại sai hợp lệ và báo số mẫu bị loại |
| Cột thay đổi sau khi thêm biến lọc | Variable làm thay tập quan sát | Kiểm tra số mẫu, service, environment và time range |

**Trình tự chẩn đoán:** xác minh query/source → xem numeric fields và đơn vị → đếm observations hợp lệ → chọn width/offset → kiểm tra trục/tooltip → đối chiếu với dữ liệu thô và các tín hiệu liên quan.

## 15. Bài thực hành: chọn bucket size và giải thích phân bố

**Nhiệm vụ:** Dựng một Histogram cho latency của checkout bằng dữ liệu giả lập hoặc dữ liệu quan sát thật trong môi trường lab; giải thích vì sao chọn bucket size và tránh nhầm số mẫu với số request toàn hệ thống.

### Phần A — Tính tay để hiểu histogram

1. Dùng **20 observations** trong phần 3.
2. Tạo bảng counts với width **100 ms**, offset theo các ranh giới 0,100,200,... ms. Kiểm tra counts bằng **3, 6, 5, 3, 2, 0, 1**.
3. Tính lại với width **200 ms** và xác nhận các counts **9, 8, 2, 1**.
4. Mô tả vùng tập trung, khoảng trống và quan sát ở 620 ms.
5. Tính tỷ lệ observations từ 400 ms trở lên: có 3/20, bằng **15%** trong tập minh họa. Đây không phải p95 hay tỷ lệ của toàn traffic.

### Phần B — Dựng panel Grafana

6. Chuẩn bị một bảng numeric observations thật từ data source được phép, hoặc nguồn dữ liệu mẫu mà lab đã có. Không tạo thêm file trong module bài học.
7. Trong Explore/Inspect, kiểm tra **kiểu number, unit, số observations, filter thời gian**.
8. Tạo Histogram panel với field duration, chọn **bucket size 100 ms** theo đơn vị dữ liệu đang lưu, rồi thử **50 ms** và **200 ms**.
9. Nếu Grafana cho phép, chỉnh Bucket offset và quan sát các cột thay đổi; giữ nguyên giá trị nguồn.
10. Ghi lại kết quả và giải thích width nào phản ánh câu hỏi nghiệp vụ rõ nhất, không chỉ width nào cho biểu đồ “đẹp”.
11. Tạo một bản so sánh trước/sau hoặc hai service nếu có dữ liệu: **cố định width/offset và range X**, ghi tổng số samples.
12. Mở một số observation chậm trong logs/traces khi có `trace_id` và đường liên kết hợp lệ. Nếu không có, giải thích cần instrumentation và retention nào để làm được.

### Phần C — Phân biệt nguồn histogram

13. Nếu có Prometheus classic histogram, chạy query kiểm tra `_bucket` theo `le` trong Explore. Giải thích vì sao `le="1"` là cumulative và khác count của bin 0,3–1,0 giây.
14. Thử query p95 bằng `histogram_quantile(...)` và vẽ Time series. Ghi rõ nó **không tái tạo** các raw observations trong Histogram.
15. Nêu một tình huống nên dùng **Heatmap** thay Histogram, ví dụ phân bố latency thay đổi theo phút trong một incident.

### Rubric kết quả

| Yêu cầu | Đạt khi |
|---|---|
| Đúng dữ liệu đầu vào | Một observation số có đơn vị và phạm vi dữ liệu rõ |
| Hiểu bins | Count cộng lại bằng số observations hợp lệ |
| Đổi bucket width | So sánh ít nhất ba độ rộng và giải thích trade-off |
| Kiểm soát offset/units | Ranh giới và độ rộng tương ứng dữ liệu gốc |
| Đọc histogram | Mô tả cụm, đuôi, khoảng trống và giới hạn của tập mẫu |
| So sánh công bằng | Cùng bin definitions, ghi tổng mẫu, không nhầm count với proportion |
| Phân biệt Prometheus histogram | Biết cumulative `_bucket` khác dữ liệu raw |
| Kết nối observability | Khi cần đi tới LogQL/TraceQL, nêu field/ID và điều kiện dữ liệu |
| Bảo trì dashboard | Tên panel, width và đơn vị được ghi lại; quyền/links phù hợp |

### Câu hỏi tự đánh giá

1. Histogram có trục X là giá trị gì khi đang vẽ request latency? Vì sao không gọi đó là “biểu đồ theo thời gian”?
2. Với 20 mẫu trong bài, width 100 ms cho counts nào? Tổng bằng bao nhiêu?
3. Vì sao cùng tập observations nhưng width 20 ms và 200 ms có thể tạo hai câu chuyện trực quan rất khác nhau?
4. Dịch ranh giới bins đi 50 ms dù giữ nguyên width có ảnh hưởng như thế nào?
5. Khi traffic sau deploy gấp đôi, histogram count tăng có chứng minh hiệu năng xấu đi không?
6. `http_request_duration_seconds_bucket{le="0.3"}` là count của riêng bin 0.1–0.3 hay count tích lũy? Cần xử lý gì?
7. Một histogram được tạo từ `rate(http_requests_total[5m])` thể hiện phân bố của đại lượng nào?
8. Nếu Loki chỉ log lỗi, histogram độ trễ thu được đại diện cho tập request nào?
9. Vì sao không chỉ đổi unit hiển thị từ seconds sang milliseconds mà vẫn giữ bucket width `100` trong mọi trường hợp?
10. Khi một request ở đuôi 620 ms, làm sao tìm bằng chứng nguyên nhân qua Loki và Tempo?
11. Khi nào Heatmap hợp lý hơn Histogram?
12. Vì sao thiếu telemetry không thể được sửa bằng cách biến mọi `null` thành 0?

## 16. Checklist áp dụng khi thiết kế dashboard

1. **Xác định observation:** một request, một span, một mẫu CPU hay một điểm query?
2. **Đọc dữ liệu thô:** field có thật sự numeric, đủ mẫu, đúng unit và đúng phạm vi?
3. **Chọn công cụ:** Histogram để xem phân bố tĩnh; Heatmap khi cần phân bố theo thời gian; Time series cho xu hướng.
4. **Chọn bucket width có lý do:** dựa trên thang đo, số mẫu, ngưỡng nghiệp vụ và các thử nghiệm nhỏ/lớn hơn.
5. **Ghi rõ bin definitions:** width, offset nếu có và phạm vi trục X; giữ chúng nhất quán khi so sánh.
6. **Đếm đúng:** tổng count, dữ liệu bị loại, sampling và query limit; phân biệt counts với proportions.
7. **Không nhầm metric loại histogram:** với Prometheus classic, `_bucket` tích lũy theo `le`, không phải raw observations.
8. **Giữ bối cảnh sự cố:** service, environment, time range, version và links sang logs/traces khi dữ liệu cho phép.
9. **Kiểm tra tính đúng sau mỗi thay đổi:** thay variable, đơn vị, time range hoặc phiên bản Grafana đều có thể ảnh hưởng cách đọc phân bố.
10. **Trình bày giới hạn:** Histogram hỗ trợ nêu giả thuyết về phân bố; việc xác định nguyên nhân cần thêm bằng chứng.

**Ghi nhớ:** Chọn Histogram không chỉ là vẽ những cột sát nhau. Đó là việc định nghĩa **quan sát nào được đếm**, **khoảng giá trị nào được gom**, và **người xem được phép kết luận điều gì** từ phân bố. Một bucket size hợp lý giúp nhận ra vùng tập trung, đuôi chậm và những thay đổi có ý nghĩa, nhưng không thay thế dữ liệu thô, ý nghĩa của metrics hoặc quá trình lần theo logs và traces.

### Tài liệu tham khảo chính thức

- [Grafana — Histogram visualization](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/visualizations/histogram/).
- [Grafana — Heatmap visualization](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/visualizations/heatmap/).
- [Grafana — Transform data](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/query-transform-data/transform-data/).
- [Prometheus — Metric types: Histograms and summaries](https://prometheus.io/docs/concepts/metric_types/).
- [Prometheus — Histograms and summaries practices](https://prometheus.io/docs/practices/histograms/).
- [Prometheus — Query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/).
