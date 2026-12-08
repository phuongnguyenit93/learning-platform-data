# Phân biệt hiển thị từng giá trị với tổng hợp cả tập dữ liệu

## 1. Bài toán: một truy vấn, nhiều cách hiển thị và nhiều kết luận

Trong một dashboard Grafana, cùng một kết quả truy vấn có thể được trình bày dưới dạng **nhiều giá trị riêng lẻ** hoặc **một giá trị đại diện đã được tính từ một tập dữ liệu**. Hai cách này không tương đương về ý nghĩa vận hành.

Ví dụ, số lượng request đang xử lý của dịch vụ `checkout` trong ba thời điểm lần lượt là `12`, `25` và `9`. Nếu muốn biết **giá trị mới nhất**, ta chọn `Last` hoặc `Last not null`. Nếu muốn biết **đỉnh trong khoảng quan sát**, ta chọn `Max`, kết quả `25`. Nếu chọn `Mean`, kết quả là `15,33`, nhưng đó là trung bình của **các mẫu được trả về**, không tự động là trung bình có trọng số theo thời gian. Nếu chọn **All values**, panel có thể hiển thị cả ba giá trị theo các dòng hoặc các mục riêng, thay vì tóm tắt chúng.

Vì vậy, câu hỏi đầu tiên không phải “chọn màu nào cho Stat?” mà là:

> **Người xem cần thấy từng quan sát, từng đối tượng, hay một phép tổng hợp đại diện cho tập dữ liệu?**

Bài học thuộc chương **Chỉ số và ngưỡng** của module **`OBSERVABILITY_VISUALIZATION_GRAFANA`**. Trong phạm vi module, Grafana được dùng để thiết kế dashboards truy vấn và trực quan hóa **metrics, logs, traces** từ **Prometheus, Loki, Tempo** hoặc nguồn tương thích. Người học dùng **Explore**, panels, variables, transformations, liên kết tín hiệu, phân quyền và provisioning để phân tích sự cố. Bài này tập trung vào các lựa chọn kiểu **Show → Calculate** và **Show → All values** trong những visualization thích hợp, cùng ngữ nghĩa phép giảm (*reduction*) và ngưỡng hiển thị.

Sau bài học, bạn có thể:

1. Phân biệt một **giá trị trong field**, một **series theo thời gian**, và một **giá trị đại diện** do Grafana tính.
2. Hiểu **Calculate** và **All values** trong Stat, Gauge, Bar gauge và những phiên bản/visualization hỗ trợ.
3. Chọn `Last`, `Last not null`, `Mean`, `Min`, `Max`, `Sum`, `Count` theo câu hỏi vận hành.
4. Tránh nhầm **tổng các mẫu** với **tổng số request thực tế**, hoặc **trung bình của các tỷ lệ** với **tỷ lệ tổng thể**.
5. Áp dụng units, thresholds, value mappings và field overrides một cách nhất quán.
6. Kiểm chứng panel bằng Explore và bảng dữ liệu, phát hiện các trường hợp `0`, `null`, `No data` hay dữ liệu đã cũ.

> **Phạm vi giao diện:** Tên, vị trí và tùy chọn của **Value options** có thể thay đổi theo phiên bản Grafana và plugin panel. Bài học mô tả hành vi thường gặp của các panel Stat, Gauge và Bar gauge; hãy đối chiếu trực tiếp phiên bản đang dùng.

## 2. Từ dữ liệu thô đến giá trị được hiển thị

Grafana nhận kết quả truy vấn dưới dạng **data frames**. Một frame chứa các **fields** có tên, kiểu dữ liệu và giá trị; field còn có thể mang labels và cấu hình hiển thị. Với metrics time series, thông thường có field thời gian và các field số đại diện cho những series.

Giả sử truy vấn Prometheus trả request rate cho hai services:

| Time | checkout (requests/s) | payment (requests/s) |
| --- | ---: | ---: |
| 10:00 | 120 | 80 |
| 10:01 | 135 | 92 |
| 10:02 | 150 | 100 |

Bảng là **dữ liệu ví dụ đã được rút gọn**, không phải kết quả đo thật của lab. Có hai field số với mỗi field ba quan sát. Một panel cần biết nên:

- Vẽ cả **sáu điểm theo thời gian**?
- Hiển thị **mỗi điểm như một giá trị riêng**?
- Hiển thị **một giá trị đại diện cho checkout** và **một cho payment**?
- Tính **tổng traffic của cả hai services tại cùng thời điểm**?
- Hay tính **một số chung** cho toàn hệ thống?

Các lựa chọn đó tác động tới **đối tượng và phép đo** đang được báo cáo, không đơn thuần là thay đổi phong cách biểu đồ.

```mermaid
flowchart TD
    Q["Query: request rate theo service"] --> D["Data frame: Time + các numeric fields"]
    D --> S{"Câu hỏi vận hành?"}
    S --> A["Diễn biến từng mẫu<br/>Time series"]
    S --> B["Mỗi giá trị riêng<br/>Show: All values"]
    S --> C["Một giá trị đại diện/field<br/>Show: Calculate"]
    C --> R["Last / Mean / Max / Sum / Count"]
    B --> F["Đơn vị · màu · nhãn · ngưỡng"]
    R --> F
```

### 2.1. Field, series, record và aggregate

| Khái niệm | Ví dụ | Điểm cần nhớ |
| --- | --- | --- |
| **Field** | `checkout requests/s` | Một trường chứa các giá trị cùng kiểu, có thể là một series |
| **Sample/điểm** | `135` lúc 10:01 | Một quan sát trong field |
| **Series** | Requests/s của checkout qua thời gian | Một tập điểm theo thời gian và nhãn đối tượng |
| **Row/record** | Dòng `10:01, checkout=135, payment=92` | Các giá trị ở cùng vị trí/dòng trong frame |
| **Reduction** | `Max(checkout)=150` | Tóm tắt nhiều mẫu của một field thành một số |
| **Aggregation tại nguồn** | `sum by(service)(rate(...))` | Tính toán trên các series ở Prometheus trước khi trả về Grafana |

**Reduction ở Grafana không mặc nhiên tương đương aggregation tại nguồn**. Nếu muốn “tổng traffic checkout + payment tại thời điểm hiện tại”, ta thường cần cộng hai series **tại cùng timestamp** ở Prometheus hoặc bằng phép xử lý có nghĩa tương đương, không lấy `Sum` của tất cả điểm theo thời gian một cách tùy tiện.

## 3. Hai chế độ Show: Calculate và All values

Trong các panel thích hợp, phần **Value options → Show** thường có hai hướng chính:

| Chế độ | Cách xử lý khái niệm | Câu hỏi thường trả lời |
| --- | --- | --- |
| **Calculate** | Dùng một phép reduction được chọn để tạo **một giá trị đại diện cho mỗi field/series phù hợp** | “Giá trị cuối cùng/trung bình/cao nhất của mỗi service là bao nhiêu?” |
| **All values** | Hiển thị **các giá trị riêng** của các field/dòng phù hợp, thường kèm tùy chọn giới hạn số mục | “Những bản ghi hoặc giá trị riêng nào đang có?” |

Không nên hiểu “Calculate” luôn tạo **chỉ một số cho cả panel**. Nếu truy vấn trả ba series số (checkout, payment, catalog), panel có thể tạo **ba giá trị đại diện**, mỗi series một giá trị. Nếu muốn đúng một số toàn hệ thống, cần tổng hợp qua các services ở truy vấn hoặc transformation thích hợp.

Ngược lại, **All values** không phải một phép cộng hoặc một phép lấy trung bình. Nó cố gắng giữ các giá trị riêng để trình bày; số mục thực tế chịu ảnh hưởng của frame, giới hạn hiển thị, các phép biến đổi và visualization.

### 3.1. Ví dụ tính toán cụ thể

Từ bảng ở mục 2, các phép reduction cho **từng field** cho ra:

| Calculation | Checkout | Payment | Ý nghĩa |
| --- | ---: | ---: | --- |
| **Last / Last not null** | 150 | 100 | Giá trị cuối mỗi series khi dữ liệu đầy đủ |
| **Mean** | 135 | 90,67 | Trung bình số học các điểm được trả về |
| **Min** | 120 | 80 | Mức thấp nhất trong tập điểm |
| **Max** | 150 | 100 | Mức cao nhất trong tập điểm |
| **Sum / Total** | 405 | 272 | Tổng các **giá trị mẫu** trong mỗi field |
| **Count** | 3 | 3 | Số quan sát được tính theo phép reduction và cách xử lý giá trị thiếu |

Khi chọn **All values**, các số 120, 135, 150, 80, 92, 100 có thể được trình bày riêng. Cách nhóm, thứ tự và tên mỗi mục phụ thuộc data frame và visualization; không đảm bảo mọi loại panel có cùng bố cục.

**Cảnh báo:** `405` và `272` ở hàng Sum **không phải** “405 và 272 requests” trong ba phút. Đây là tổng các **mức requests/s đã lấy mẫu**. Nếu khoảng cách giữa các mẫu không đều, việc cộng lại càng không mô tả tổng request. Muốn tổng số request trong khoảng, cần truy vấn counter với `increase()` hoặc cách tích phân rate có định nghĩa phù hợp.

### 3.2. Vì sao Calculate không nhất thiết tương đương “toàn tập dữ liệu”?

Một field có thể chỉ đại diện cho **một service**, **một route** hoặc **một instance**. Phép Mean trên field đó chỉ tính trên **các mẫu của chính field**, chứ không gộp tất cả route, service hoặc mọi bản ghi của nguồn.

Muốn tính một aggregate **qua nhiều đối tượng**, cần xác định chính xác nhóm và khóa:

- **Theo service:** `sum by (service)` ở Prometheus.
- **Toàn hệ thống:** `sum(...)` với bộ lọc và tập đối tượng đúng.
- **Theo route trong table:** có thể dùng group by/transformation phù hợp nếu các hàng có đầy đủ khóa.
- **Theo thời gian:** reduction như Mean/Max/Last áp dụng cho tập điểm được cung cấp.

Hai chiều **“qua các đối tượng”** và **“qua các điểm thời gian”** không nên trộn lẫn.

## 4. Chọn phép Calculation nào cho đúng?

Đừng chọn “Mean” hoặc “Sum” vì quen tay. Mỗi phép reduction trả lời một câu hỏi khác nhau.

| Calculation thường gặp | Câu hỏi phù hợp | Cảnh báo |
| --- | --- | --- |
| **Last** | Giá trị ở vị trí cuối trong dữ liệu là gì? | Có thể là `null` nếu điểm cuối thiếu |
| **Last not null** | Giá trị không thiếu gần cuối tập dữ liệu là gì? | Có thể là **mẫu cũ** nếu nguồn đã ngừng cập nhật |
| **First / First not null** | Giá trị đầu tập dữ liệu là gì? | Thường không phải “hiện tại”; phụ thuộc thứ tự |
| **Mean** | Trung bình số học các giá trị đã lấy mẫu? | Không tự là trung bình theo thời gian có trọng số |
| **Min** | Mức thấp nhất đã quan sát? | Không cho biết mức thấp kéo dài bao lâu |
| **Max** | Mức cao nhất đã quan sát? | Nhạy với spike/outlier, có thể phù hợp khi săn đỉnh |
| **Sum / Total** | Tổng các giá trị mẫu có nghĩa cộng lại? | Không đúng cho mọi đơn vị hoặc đại lượng |
| **Count** | Có bao nhiêu mẫu/giá trị được tính? | Không phải số request trừ khi mỗi mẫu chính là một request |
| **Difference / Change** nếu hỗ trợ | Chênh lệch giữa giá trị đầu/cuối theo định nghĩa phép tính | Dùng sai với counter reset hoặc missing data gây sai |

Những phép tính sẵn có và cách xử lý null có thể khác giữa panel/phiên bản; hãy nhìn **Data/Inspect** và giải thích phép đo thay vì chỉ dựa vào tên.

### 4.1. Last khác Last not null khi có điểm thiếu

Giả sử một field số chứa:

| Thời điểm | CPU utilization |
| --- | ---: |
| 10:00 | 0,42 |
| 10:01 | 0,55 |
| 10:02 | `null` |

**Last** có thể biểu diễn tình trạng thiếu ở điểm cuối; **Last not null** sẽ lấy `0.55` theo quy tắc bỏ qua giá trị null. Số `0.55` **không chứng minh CPU ở 10:02 là 55%**. Nó chỉ là giá trị không null cuối cùng trong dữ liệu có sẵn.

Nếu exporter đã chết, Stat “55%” có thể tạo cảm giác hệ thống vẫn hoạt động. Khi cần biết nguồn có còn gửi dữ liệu, hãy kiểm tra độ tươi của mẫu, khoảng thời gian và metric như `up` khi phù hợp. Có thể hiển thị **“Unknown / dữ liệu cũ”** thay vì cố ép trạng thái khỏe.

### 4.2. Mean là trung bình các mẫu, không phải mọi loại “trung bình”

Với các mẫu RPS checkout `120`, `135`, `150`, phép Mean trả:

\[
\frac{120 + 135 + 150}{3} = 135\ \text{requests/s}
\]

Tuy nhiên, nếu lần lấy mẫu ở 10:01 và 10:02 cách nhau không đều, trung bình số học này **không nhất thiết** tương đương trung bình trên một khoảng thời gian cố định.

Với Prometheus, nếu mục tiêu là **request rate trung bình trên toàn khoảng**, nên cân nhắc phép tính trực tiếp tại nguồn với khoảng truy vấn phù hợp và định nghĩa rõ theo counter/rate, thay vì mặc định Mean của các điểm đã downsample trên panel.

### 4.3. Max giúp tìm đỉnh nhưng không thể hiện thời lượng

Giả sử p95 latency có một đỉnh `1.8 s` trong 30 phút, còn phần lớn thời gian là `0.2–0.3 s`. Stat chọn `Max` sẽ hiển thị `1.8 s` — hữu ích để nhấn mạnh đã từng có mức cao như vậy. Nhưng nó không cho biết đỉnh kéo dài bao lâu. Người vận hành cần mở **Time series** ở đúng khoảng, hoặc kiểm tra thêm error rate/logs/traces, trước khi đánh giá mức độ ảnh hưởng.

### 4.4. Sum không phải lúc nào cũng là tổng nghiệp vụ

Có thể cộng:

- Số request trong các nhóm **không trùng nhau** cùng khoảng thời gian.
- Dung lượng đang dùng ở các nhóm tách biệt nếu định nghĩa cho phép cộng.

Không nên cộng tùy ý:

- **Các mẫu RPS ở những thời điểm khác nhau** rồi gọi là tổng request.
- **Các p95 latency của nhiều services** để tạo p95 toàn hệ thống.
- **Các tỷ lệ lỗi** của các dịch vụ có lượng traffic khác nhau để gọi là tỷ lệ lỗi chung.
- Các logs có nhiều dòng trên cùng một request rồi gọi là số request thất bại.

Phép cộng phải có **đơn vị, tập đối tượng và phạm vi thời gian** nhất quán.

## 5. Phép tổng hợp theo thời gian khác phép tổng hợp qua các series

Đây là điểm dễ sai nhất khi bắt đầu dùng Stat và Gauge.

Giả sử Prometheus có hai series requests/s: `checkout=120`, `payment=80` ở 10:00; sau đó lần lượt tăng tới `150` và `100` ở 10:02.

**Câu hỏi A:** “Giá trị mới nhất của mỗi service là bao nhiêu?”

Chọn Calculate → Last not null trên **mỗi series**, thu được khoảng 150 và 100 requests/s, giả định dữ liệu còn tươi.

**Câu hỏi B:** “Tổng lưu lượng hai services ở thời điểm mới nhất là bao nhiêu?”

Cần **cộng theo service ở cùng thời điểm**, ví dụ PromQL:

```promql
sum(
  rate(http_requests_total{
    environment="prod",
    service=~"checkout|payment"
  }[5m])
)
```

Sau đó mới chọn Calculate → Last not null cho **series tổng**, giá trị khoảng `250 requests/s` ở 10:02. Truy vấn ví dụ giả định metric `http_requests_total` là counter hợp lệ và mỗi request được đếm theo cách không trùng; nếu checkout và payment cùng đo một request xuyên dịch vụ, **tổng số lần xử lý ở hai service** không đồng nghĩa số request độc nhất của khách hàng.

**Câu hỏi C:** “Đỉnh của tổng lưu lượng trong 30 phút là bao nhiêu?”

Tổng hợp các services ở mỗi timestamp bằng query tổng như trên, rồi chọn **Max** theo chuỗi tổng. **Không đồng nhất** kết quả này với việc cộng `Max` của từng series riêng: hai service có thể đạt đỉnh ở **những thời điểm khác nhau**.

### 5.1. Phép so sánh có số cụ thể

| Time | Checkout | Payment | Tổng tại thời điểm |
| --- | ---: | ---: | ---: |
| 10:00 | 120 | 100 | 220 |
| 10:01 | 150 | 80 | 230 |
| 10:02 | 130 | 120 | 250 |

- **Max tổng theo thời gian** = `250`.
- **Max checkout** = `150`, **Max payment** = `120`.
- Cộng hai Max riêng ra `270`, **không bằng đỉnh của tổng**.

Kết quả này cho thấy reduction theo field và tổng hợp qua series **không thể tùy tiện đổi thứ tự**.

### 5.2. Tỷ lệ: lấy tổng tử chia tổng mẫu

Giả sử ở một khoảng quan sát:

| Nhóm | Requests | Requests lỗi | Error rate |
| --- | ---: | ---: | ---: |
| Nhóm A | 10 | 1 | 10% |
| Nhóm B | 1.000 | 1 | 0,1% |

Lấy trung bình cộng hai tỷ lệ được `(10% + 0,1%) / 2 = 5,05%` — **không phải tỷ lệ lỗi toàn hệ thống**.

Tỷ lệ đúng trên toàn tập request là:

\[
\frac{1+1}{10+1000}\times100\% \approx 0.198\%.
\]

Nguyên tắc này áp dụng khi xây dashboard tỷ lệ lỗi: **tổng các tử số có cùng phạm vi, tổng các mẫu số có cùng phạm vi, rồi mới chia**. Không lấy Mean các series tỷ lệ hoặc Mean những phần trăm có trọng số không đồng đều để gọi là tỷ lệ chung.

## 6. Cấu hình Calculate và All values trong các panel phổ biến

### 6.1. Stat: một số nổi bật hoặc nhiều giá trị con

**Stat panel** đặc biệt phù hợp cho chỉ số mà người vận hành cần đọc nhanh, ví dụ:

- Error rate đang quan sát.
- Mức sử dụng CPU của mỗi instance.
- Số request đang xử lý.
- Đỉnh p95 trong khung 30 phút.

Trong panel editor, tìm phần tương đương **Value options**:

1. Chọn **Show = Calculate** khi mục tiêu là giảm các điểm của **mỗi field/series** thành một giá trị đại diện.
2. Chọn **Calculation**, ví dụ `Last not null` cho giá trị gần hiện tại hoặc `Max` cho đỉnh trong khoảng.
3. Kiểm tra **Fields** hoặc các cấu hình lọc field nếu có, để panel không lấy nhầm một field số kỹ thuật.
4. Chọn unit, display name, thresholds và value mappings theo giá trị **sau reduction**.
5. Nếu muốn xem **từng giá trị** thay vì reduction, chọn **Show = All values** khi được visualization hỗ trợ; dùng giới hạn số mục (**Limit**) nếu có để tránh hiển thị quá nhiều.

**Chú ý:** Với query trả một instant value cho mỗi series, Calculate và All values có thể **trông giống nhau** vì thực tế mỗi series chỉ có một giá trị. Sự khác nhau xuất hiện rõ khi mỗi field có **nhiều điểm**, hoặc khi bảng có nhiều hàng.

### 6.2. Gauge: mức hiện tại so với một phạm vi

**Gauge** hữu ích khi đại lượng có mốc tối thiểu/tối đa có nghĩa, chẳng hạn dung lượng đã dùng so với dung lượng cho phép hoặc CPU utilization.

Với một series CPU theo thời gian, bạn có thể:

- Chọn Calculate → Last not null để Gauge trình bày một giá trị gần nhất.
- Chọn Calculate → Max để trình bày mức cao nhất trong khoảng đã xem.
- Chọn All values để hiển thị nhiều gauges cho các giá trị/hàng, nếu phù hợp.

Nhưng nếu label dưới Gauge chỉ ghi “CPU”, người xem khó biết **đang nhìn current hay max over 1h**. Tiêu đề nên phản ánh chính xác phép reduction, ví dụ `CPU gần nhất` hoặc `Đỉnh CPU — 1 giờ`.

**Min/Max của Gauge** quy định phạm vi hiển thị, không thay đổi dữ liệu nguồn. Đặt min=0, max=100 cho tỷ lệ phần trăm **thang 0–100**, hoặc min=0, max=1 cho tỷ lệ **thang 0–1**, tùy cách cấu hình thực tế.

### 6.3. Bar gauge: so sánh các đối tượng

**Bar gauge** thường hữu ích để so sánh nhiều services, routes hoặc instances:

- Calculate → Last not null cho mỗi service: **một thanh/service**, phản ánh số đo gần cuối mỗi series.
- Calculate → Max: **một thanh/service**, nhưng phản ánh đỉnh trong time range, không phải hiện tại.
- All values: có thể hiển thị **nhiều thanh cho nhiều hàng/giá trị**, thích hợp cho một tập bản ghi đủ nhỏ; quá nhiều mục sẽ khó đọc.

Nếu query trả 500 routes, All values có thể tạo ra một panel dày đặc, khó tìm đối tượng quan trọng. Cần **lọc ở query**, dùng `topk()` với định nghĩa phù hợp hoặc dùng Table/Explore để điều tra chi tiết. Một giới hạn hiển thị không tự đảm bảo rằng các giá trị bị ẩn là ít quan trọng.

### 6.4. Table và Time series có vai trò khác

- **Table** phù hợp khi người xem cần biết **từng bản ghi**, nhiều trường đi kèm và thứ tự xếp hạng. Khi cần kiểm tra từng giá trị mà không có reduction, Table thường minh bạch hơn Stat nhiều ô.
- **Time series** phù hợp khi câu hỏi liên quan **biến động theo thời gian**, ví dụ lỗi bắt đầu tăng lúc nào. Một số duy nhất như Mean/Max không thay thế được đồ thị xu hướng.
- **Logs** là giao diện phù hợp để đọc timestamp và message, còn **Trace waterfall** phù hợp để xem các spans của một trace. Không nên ép toàn bộ log/trace thành Stat nếu chúng ta thực sự cần điều tra sự kiện cụ thể.

## 7. All values: “từng giá trị” nghĩa là giá trị nào?

Một hiểu lầm thường gặp là **All values** luôn có nghĩa “một mục cho mỗi service”. Thực tế, số mục và cách nhóm phụ thuộc **dạng dữ liệu đầu vào**.

### 7.1. Một range query theo service

Một PromQL query theo service trong range 30 phút có thể trả mỗi service **hàng trăm mẫu**. Khi bật All values, panel có thể phải xử lý **nhiều giá trị thời gian của mỗi service**, chứ không chỉ một giá trị/service.

Nếu mục tiêu là “mỗi service có đúng một giá trị gần nhất”, lựa chọn rõ ràng hơn thường là:

- **Calculate → Last not null** trên mỗi series; hoặc
- **Instant query** nếu data source/query thích hợp, với một giá trị tại thời điểm đánh giá cho mỗi series.

Nhớ rằng **Instant** và **Range** không chỉ là lựa chọn trình bày: chúng quyết định kiểu/tập kết quả do data source trả về.

### 7.2. Một bảng nhiều hàng

Giả sử kết quả là:

| service | requests_per_second | error_ratio |
| --- | ---: | ---: |
| checkout | 120 | 0,035 |
| payment | 80 | 0,012 |
| catalog | 210 | 0,004 |

Nếu muốn xem **tỷ lệ lỗi của từng service**, cần giữ trường tên service làm ngữ cảnh và chỉ hiển thị trường `error_ratio` theo từng hàng. Cách làm có thể dùng Table hoặc Bar gauge/Stat phù hợp, với transformations như **Organize fields** và **Labels to fields** khi cần.

Nếu chọn Calculate → Mean trên numeric field `error_ratio`, bạn nhận được trung bình của ba tỷ lệ — **không nhất thiết là tỷ lệ lỗi tổng**, và có thể làm mất thông tin nhóm nào đang có vấn đề.

### 7.3. Các giới hạn cần hiểu

Khi hiển thị từng giá trị:

- **Limit** ở Value options nếu có giới hạn số giá trị được render, không làm đổi dữ liệu gốc tại source.
- Query có thể trả ít hoặc nhiều điểm tùy **time range, step, max data points** và điều kiện lọc.
- Một transformation trước visualization có thể lọc hoặc gom hàng, thay đổi “tập dữ liệu” mà All values nhìn thấy.
- Để người vận hành hiểu rõ đối tượng, giữ **labels/field names** thích hợp; chỉ hiển thị hàng loạt con số không có tên là khó sử dụng.
- Không dùng “All values” để thay thế việc làm **pagination, xếp hạng hoặc điều tra logs** nếu số bản ghi rất lớn.

## 8. Reductions trong Grafana khác phép tổng hợp của Prometheus

### 8.1. Counter: muốn số yêu cầu trong một khoảng, dùng đúng hàm

Giả sử Prometheus lưu metric counter:

```text
http_requests_total{service="checkout", environment="prod", status="200"}
```

Để lấy tốc độ requests/s:

```promql
sum(
  rate(
    http_requests_total{
      service="checkout",
      environment="prod"
    }[5m]
  )
)
```

Để ước lượng **số lần tăng của counter trong 30 phút** có tính đến reset:

```promql
sum(
  increase(
    http_requests_total{
      service="checkout",
      environment="prod"
    }[30m]
  )
)
```

Đây là truy vấn theo **ngữ nghĩa counter**, không phải Sum các điểm requests/s mà Grafana đã lấy mẫu. Giá trị `increase()` có thể là số thập phân do Prometheus ngoại suy, dù counter nguồn đếm sự kiện rời rạc.

Nếu dùng Stat để hiển thị số request trong 30 phút, có thể thực hiện **instant query** với `increase(...[30m])` tại thời điểm đánh giá, thay vì vẽ một range query `increase(...[30m])` rồi chọn Sum trên các điểm chồng lấn của nhiều cửa sổ.

### 8.2. Gauge: Last, Mean và Max đều có thể hữu ích

Metric gauge `http_requests_in_flight` biểu diễn số request đang xử lý tại thời điểm đo. Dùng:

```promql
sum by (service) (
  http_requests_in_flight{environment="prod"}
)
```

Khi muốn **trạng thái gần hiện tại**, chọn Instant query rồi hiển thị từng service, hoặc range query với Last not null nếu cần lịch sử và chấp nhận độ tươi dữ liệu đã kiểm chứng.

Muốn biết **đỉnh xử lý đồng thời** trong một khoảng, có thể dùng Max trên kết quả range; nhưng nếu hỏi **đỉnh tổng số request đồng thời trên mọi instances**, trước tiên cần tổng hợp các instances **ở cùng timestamp**, rồi mới lấy Max của chuỗi tổng.

### 8.3. Histogram: p95 là phân vị, không phải trung bình các phân vị

Độ trễ p95 từ classic histogram được tính theo các buckets:

```promql
histogram_quantile(
  0.95,
  sum by (le, service) (
    rate(
      http_request_duration_seconds_bucket{
        environment="prod",
        service="checkout"
      }[5m]
    )
  )
)
```

Kết quả là **p95 latency tính bằng giây** cho các thời điểm đánh giá phù hợp. Chọn Calculate → Last not null sẽ cho một **p95 gần cuối**; chọn Max sẽ cho **giá trị p95 cao nhất trong các cửa sổ được quan sát**; chọn Mean cho **trung bình số học của các p95 ở những điểm trên biểu đồ**, không phải p95 của tất cả requests trong toàn khoảng.

Không dùng `Mean` của p95 theo instances để tuyên bố p95 toàn dịch vụ. Cần tập hợp buckets đúng phạm vi trước khi tính phân vị. Với native histogram, biểu thức có thể khác classic histogram.

## 9. Kết hợp nhiều field, transformations và overrides

Nếu một panel nhận nhiều numeric fields (RPS, tỷ lệ lỗi, latency), một lựa chọn chung **Calculation = Last not null** có thể áp dụng cho từng field nhưng **đơn vị hiển thị của ba field khác nhau**.

| Field | Giá trị gần nhất | Unit phù hợp |
| --- | ---: | --- |
| `checkout_rps` | 120 | requests/s |
| `checkout_error_ratio` | 0,035 | Percent (0.0–1.0) |
| `checkout_p95_seconds` | 0,80 | Seconds (hoặc hiển thị duration phù hợp) |

**Field overrides** cho phép gắn Unit, Display name, Min/Max và thresholds riêng cho từng field. Đừng dùng một cấu hình percent chung cho field requests/s chỉ vì ba số cùng xuất hiện trong Stat.

**Transformations** tác động lên các data frames trước khi visualization hiển thị:

| Transformation thường gặp | Có thể dùng để | Rủi ro |
| --- | --- | --- |
| **Filter fields by name** | Chỉ lấy các fields cần xem | Loại mất field cần thiết |
| **Organize fields** | Đặt tên/ẩn/sắp thứ tự cột trong bảng phù hợp | Che mất labels nhận diện |
| **Labels to fields** | Chuyển labels của series thành các cột khi thích hợp | Nhãn đã bị query loại bỏ thì không thể khôi phục |
| **Reduce** | Tạo giá trị đại diện từ series/fields | Chọn sai calculation hoặc làm mất chiều thời gian |
| **Group by** | Gom những bản ghi theo khóa và tính thống kê | Nhầm khóa, cộng trùng hoặc gộp khác môi trường |
| **Join by field** | Ghép results theo khóa | Ghép sai nếu thiếu service, route hoặc timestamp |

Nếu đã áp dụng **Reduce transformation** rồi tiếp tục chọn Calculate trong Stat, bạn có thể đang thực hiện **hai bước reduction**. Kiểm tra dữ liệu sau transformations bằng Table view/Inspect để biết phép tính thực sự diễn ra ở đâu.

### 9.1. Reduce không tự kết hợp tất cả truy vấn đúng nghĩa

Khi có queries **A = RPS theo service** và **B = p95 latency theo service**, một transformation nhận cả hai kết quả không tự hiểu bạn muốn một “health score”. Muốn tính health score phải định nghĩa rõ chuẩn hóa, phép toán, đơn vị, trọng số và mục tiêu. Reduction chỉ tóm tắt những fields nó nhận, không tạo ngữ nghĩa nghiệp vụ mới.

## 10. Thresholds: tô màu đúng giá trị đã được tính

Trong chương **Chỉ số và ngưỡng**, không chỉ cần biết con số nào xuất hiện mà còn phải hiểu **giá trị nào thực sự được đem so ngưỡng**.

Giả sử panel Stat hiển thị p95 latency:

- Dữ liệu p95 theo phút: `0.2 s`, `0.3 s`, `1.2 s`, `0.4 s`.
- Với Calculate → **Last not null**, giá trị stat là `0.4 s`.
- Với Calculate → **Max**, giá trị stat là `1.2 s`.

Nếu ngưỡng tô đỏ là **0.8 s**, Stat có thể đổi màu khác nhau giữa hai cách Calculate. **Ngưỡng không sai**; hai panel đang trả lời **hai câu hỏi khác nhau**: gần nhất đã phục hồi, hay trong khoảng có từng vượt mục tiêu.

### 10.1. Unit và threshold phải cùng thang

| Kết quả từ query | Unit | Threshold đỏ giả định | Điều kiện |
| ---: | --- | ---: | --- |
| `0.035` | Percent (0.0–1.0) | `0.01` | Tỷ lệ lớn hơn 1% |
| `3.5` | Percent (0–100) | `1` | Tỷ lệ lớn hơn 1% |
| `0.80` | Seconds | `0.75` | Latency lớn hơn 750 ms |
| `800` | Milliseconds | `750` | Latency lớn hơn 750 ms |

Đây là **ngưỡng ví dụ**, không phải SLO mặc định. Với đúng phép đo, thay đổi unit hiển thị không được làm thay đổi tiêu chí vận hành. Nếu đổi query từ giây sang milliseconds, cũng phải đổi giá trị threshold tương ứng.

### 10.2. Thresholds theo giá trị tuyệt đối và theo phần trăm của phạm vi

Trong Grafana, ngoài chế độ threshold theo **giá trị tuyệt đối**, một số visualization/phiên bản còn có chế độ threshold theo **percentage của khoảng Min/Max**. Đây **không đồng nghĩa** với việc metric của bạn là một tỷ lệ lỗi.

Ví dụ Gauge có Min = 0, Max = 200 và threshold đặt ở **80% của phạm vi** thì ngưỡng số có thể tương ứng `160`. Nếu Max bị thay thành 500, cùng 80% của phạm vi lại thành `400`. Với metric SLA/SLO cần ngưỡng nghiệp vụ cố định, cần biết mình đang dùng **giá trị tuyệt đối** hay **phần trăm của miền trục**.

**Ranh giới quan trọng:** màu xanh/đỏ của Stat, Gauge hay Bar gauge là **định dạng trực quan**, không tự tạo **Grafana Alerting rule**, kênh thông báo hay lịch đánh giá. Muốn cảnh báo, cần cấu hình và kiểm thử alerting riêng theo yêu cầu vận hành.

### 10.3. Value mappings và No value không thay dữ liệu

Value mappings có thể biến `true` thành `Healthy`, hoặc số trạng thái thành nhãn thân thiện. Chúng thay **cách hiển thị**, không thay ý nghĩa truy vấn. Đặc biệt:

- Không ánh xạ `No data` thành “Healthy” nếu chưa có bằng chứng.
- Không coi `Last not null` từ một sample quá cũ là tình trạng hiện tại.
- Nếu panel được tô xanh vì Mean thấp, kiểm tra Max và Time series trước khi kết luận không có spike.
- Mọi trường hợp `NaN`, `Inf` hoặc query lỗi cần được điều tra ở nguồn và phép tính.

## 11. Metrics, logs và traces cần hình thức trình bày khác nhau

### 11.1. Prometheus: từ nhiều mẫu metrics đến số đại diện

Prometheus phù hợp để truy vấn các series định lượng. Ví dụ, muốn so sánh **RPS gần nhất theo service**, dùng:

```promql
sum by (service) (
  rate(http_requests_total{environment="prod"}[5m])
)
```

Trong Bar gauge, chọn Calculate → Last not null trên các series để nhận **một thanh theo service**, rồi đối chiếu với truy vấn gốc trong Explore. Nếu query được thực hiện dạng Instant, mỗi service có thể chỉ có một sample; hai chế độ Calculate và All values khi ấy có thể ít khác biệt.

### 11.2. Loki: All values không thay cho giao diện đọc log

Một truy vấn Loki có thể lấy các dòng log:

```logql
{service="checkout", environment="prod"} |= "timeout"
```

Khi mục tiêu là đọc **từng thông điệp**, timestamp, labels và nội dung JSON, dùng **Logs view hoặc Table/Explore** phù hợp. Không cần ép nhiều dòng log vào Stat → All values chỉ để “hiện hết”, vì người xem sẽ mất ngữ cảnh, thứ tự sự kiện hoặc gặp giới hạn số mục.

Nếu cần một chỉ số định lượng như **số dòng log timeout trong mỗi cửa sổ năm phút**, dùng LogQL metric query:

```logql
sum(
  count_over_time(
    {service="checkout", environment="prod"} |= "timeout" [5m]
  )
)
```

Đây là **số dòng log khớp trong từng cửa sổ 5 phút**, không mặc nhiên là tổng HTTP requests lỗi. Trong Stat, `Last` hoặc `Max` trên series kết quả có thể trả lời “cửa sổ gần nhất có bao nhiêu dòng log” hoặc “cửa sổ cao nhất có bao nhiêu dòng log”. `Sum` các cửa sổ chồng lấn **có thể đếm lặp**, nên không tự gọi là tổng log duy nhất trong toàn time range.

### 11.3. Tempo: mỗi trace là bằng chứng, không phải một sample chung

Tempo dùng để truy vấn và phân tích **traces/spans**. Khi mục tiêu là xem một request đã đi qua dịch vụ nào, dùng **trace waterfall**; khi cần tìm các trace chậm, dùng Explore/TraceQL theo khả năng của môi trường.

Không nên lấy vài durations của các traces tìm được rồi **Mean** và gọi đó là latency trung bình của toàn bộ request. Tracing có thể có **sampling** và kết quả tìm kiếm không đảm bảo đại diện cho toàn bộ traffic. Nếu muốn chỉ số latency toàn hệ thống, cần metrics đủ đại diện hoặc pipeline chuyển traces thành metrics được thiết kế và xác minh.

Data links có thể nối từ Stat/Error rate tới Loki logs và từ log có `trace_id` tới Tempo, nhưng cần **giữ đúng service, environment, time range và quyền truy cập**.

## 12. Thời gian, sampling và độ phân giải ảnh hưởng reductions

Khi chọn Calculate → Mean hoặc Max, panel chỉ tính trên **dữ liệu nhận được sau truy vấn và các transformations**. Điều đó có thể khác với toàn bộ dữ liệu nguyên thủy.

Ví dụ:

- Dashboard `Last 15 minutes` có khoảng 30 điểm.
- Dashboard `Last 24 hours` có thể nhận khoảng 500 điểm sau khi nguồn xử lý step/downsampling.
- Dashboard `Last 30 days` có thể trả điểm thưa hơn nữa.

Nếu có một spike kéo dài 10 giây nhưng các điểm được đánh giá mỗi 2 phút, phép **Max** trên các điểm trả về có thể bỏ lỡ spike. Nếu cần chắc chắn phát hiện đỉnh, dùng truy vấn thích hợp tại nguồn và độ phân giải đáp ứng khoảng thời gian cần phát hiện, thay vì tin tuyệt đối vào Max của dữ liệu đã bị lấy thưa.

### 12.1. Ngữ nghĩa cửa sổ tính Prometheus

Một truy vấn:

```promql
sum(rate(http_requests_total{service="checkout"}[5m]))
```

trả **requests/s được tính trên cửa sổ năm phút tại từng timestamp đánh giá**. Chọn Calculate → Max trên series này là **mức cao nhất trong các giá trị rate năm phút mà panel nhận được**, không phải tốc độ request tức thời cao nhất từng giây của toàn thời gian thực.

Nếu muốn tổng requests trong 24 giờ, hãy dùng cách tính trên counter phù hợp (ví dụ `increase(...[24h])`) và bảo đảm khoảng truy vấn tương ứng. Nếu muốn tỷ lệ lỗi trong 24 giờ, cần xác định numerator/denominator trên đúng 24 giờ trước khi hiển thị.

### 12.2. Khoảng tuyệt đối để so sánh có thể tái hiện

Khi kiểm tra Calculate và All values, dùng **time range tuyệt đối** có dữ liệu để tránh việc giá trị thay đổi chỉ vì “Last 15m” dịch theo đồng hồ.

Ghi lại:

- Data source và tổ chức đang truy cập.
- Metric và nhãn `service`, `environment`, `route` nếu có.
- Time range/step/query interval.
- Calculation và số giá trị đầu vào.
- Các transformations/field overrides được áp dụng.

Khi chạy lại trong Explore, đảm bảo cùng điều kiện. Nếu backend đã hết retention hoặc ingest thêm dữ liệu muộn, kết quả vẫn có thể khác dù cấu hình panel không đổi.

## 13. Bài thực hành: so sánh All values và Calculate trên cùng dữ liệu

**Mục tiêu:** tự nhìn thấy khác biệt giữa “hiện từng giá trị” và “tóm tắt các giá trị” rồi quyết định cách hiển thị đúng câu hỏi vận hành.

**Điều kiện:** Lab có Grafana và một data source Prometheus hoặc nguồn tương thích với ít nhất một metric thay đổi theo thời gian. Ví dụ giả định `http_requests_total` và nhãn `service`, `environment`; thay bằng metrics/labels thật sau khi kiểm tra trong Explore.

### Bước 1 — Kiểm tra truy vấn đầu vào

Trong Explore với Prometheus, chạy:

```promql
sum by (service) (
  rate(
    http_requests_total{
      environment="prod",
      service=~"checkout|payment"
    }[5m]
  )
)
```

Chọn một **khoảng tuyệt đối** có traffic. Đảm bảo có ít nhất một series và nhiều điểm theo thời gian. Nếu không có đủ hai services, dùng một metric/nhãn thật có dữ liệu.

Ghi số series, time range và một số điểm kiểm chứng. Truy vấn này đo **requests/s**, không đo số request tổng.

### Bước 2 — Tạo Stat với Calculate = Last not null

1. Thêm panel và chọn visualization **Stat**.
2. Sử dụng đúng query ở bước 1, kiểu truy vấn range nếu muốn có nhiều điểm.
3. Trong Value options, chọn **Show → Calculate**.
4. Chọn **Calculation → Last not null**.
5. Đặt Unit requests/s, display name giữ thông tin `service`.
6. Quan sát mỗi service có một giá trị đại diện hay không.

**Diễn giải:** Đây là giá trị không thiếu gần cuối **trên mỗi series**, không nhất thiết là “request rate hiện tại” nếu dữ liệu đã cũ hoặc query bị gián đoạn.

### Bước 3 — Thay sang Calculate = Mean, Max và Sum

Giữ nguyên query và time range rồi lần lượt chọn:

| Calculation | Câu hỏi cần trả lời | Điều phải kiểm tra |
| --- | --- | --- |
| Last not null | Mẫu không null gần cuối của từng service là bao nhiêu? | Timestamp có còn mới? |
| Mean | Trung bình các điểm đã trả về của mỗi service? | Độ phân giải, cửa sổ tính rate, sampling |
| Max | Đỉnh trong các điểm đã nhận của mỗi service? | Spike có bị bước truy vấn bỏ lỡ không? |
| Sum | Tổng các mức RPS được lấy mẫu là bao nhiêu? | Không được gọi kết quả là tổng request |

Khi chuyển giữa các phép tính, ghi lại số hiển thị của ít nhất một service. Dùng **Table view/Inspect** nếu có để đối chiếu các điểm đầu vào.

### Bước 4 — Chuyển sang All values

Giữ đúng dữ liệu đầu vào và chọn **Show → All values**. Quan sát số mục được tạo ra. Nếu có **Limit**, đặt một mức nhỏ để thấy chức năng giới hạn hiển thị; sau đó thử mức đủ lớn trong lab không chứa dữ liệu nhạy cảm.

Trả lời:

- Có còn một mục/service không, hay nhiều mục cho mỗi field?
- Thứ tự của các mục có rõ nghĩa theo thời gian không?
- Có dễ nhận biết tên service và thời điểm của mỗi giá trị không?
- Panel còn hữu ích nếu số series hoặc số điểm tăng gấp 100 lần không?

**Kỳ vọng:** Trên range query nhiều điểm, All values có thể tạo nhiều mục và khác Calculate đáng kể. Với instant query một điểm/series, hai chế độ có thể gần như giống nhau; đây là hệ quả của dạng dữ liệu đầu vào, không phải lỗi Grafana.

### Bước 5 — Thử Bar gauge và bảng

Tạo panel Bar gauge cùng query:

1. Chọn Calculate → Last not null để có một thanh theo series.
2. Chọn Calculate → Max, quan sát thanh có thể tăng so với Last.
3. So sánh với All values và nhận xét mức độ dễ đọc.
4. Nếu cần xem toàn bộ giá trị theo timestamp, thử **Time series hoặc Table** thay vì tăng Limit quá lớn.

### Bước 6 — Bổ sung thresholds có nghĩa

Với một metric thích hợp như error ratio, thay query bằng:

```promql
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

Nếu query trả tỷ lệ **0–1**, chọn **Percent (0.0–1.0)**. Đặt một threshold minh họa **0.01** (1%) ở chế độ ngưỡng tuyệt đối nếu phù hợp. So sánh màu của **Last not null** và **Max** trên cùng khoảng có biến động.

Giải thích: nếu Last = 0,5% nhưng Max = 2%, một panel có thể xanh và một panel có thể đỏ, vì **chúng đo hai đại lượng tóm tắt khác nhau**. Không suy ra cấu hình màu nào là đúng khi chưa xác định câu hỏi vận hành.

Nếu query không có series lỗi hoặc tổng traffic bằng 0, cần xử lý và ghi nhận thiếu dữ liệu; không tuyên bố kết quả là 0% nếu chưa có phép đo xác nhận.

### Bước 7 — Lưu, tải lại và đối chiếu

Save dashboard rồi reload. Kiểm tra Calculation/Show/Limit/Unit/Threshold còn nguyên. Nếu dashboard được quản lý bằng **provisioning**, những thay đổi cần được cập nhật đúng file nguồn và theo quy trình đồng bộ; chỉnh UI không mặc nhiên bền vững sau redeploy.

Dùng tài khoản có quyền xem phù hợp để đảm bảo các panel vẫn truy vấn được data source; **variables không phải cơ chế phân quyền**.

### Bước 8 — Ghi kết quả thực hành

| Hạng mục | Trạng thái cần ghi |
| --- | --- |
| Query, data source, metric và labels | … |
| Khoảng thời gian, step/interval | … |
| Số series và số điểm mỗi series | … |
| Calculate → Last not null | … |
| Calculate → Mean / Max / Sum | … |
| Show → All values, Limit | … |
| Unit và threshold được áp dụng | … |
| Vì sao có/không có khác biệt giữa các chế độ | … |
| Bằng chứng từ Explore/Inspect | … |
| Trạng thái sau Save/reload | … |

**Tiêu chí đạt:** người học giải thích được **đang tóm tắt những điểm của field nào**, chỉ ra vì sao Sum requests/s không phải tổng request, và chọn chế độ hiển thị phù hợp cho câu hỏi vận hành.

## 14. Các lỗi thường gặp và cách chẩn đoán

| Triệu chứng | Nguyên nhân cần xem xét | Bước kiểm tra |
| --- | --- | --- |
| Stat có ba số dù đã chọn Calculate | Query trả ba series/fields; Calculate áp dụng từng field | Xem series labels; tổng hợp ở nguồn nếu cần một số chung |
| All values tạo hàng trăm ô | Query range trả nhiều mẫu/field | Giới hạn hợp lý, chuyển Calculate hoặc Time series/Table |
| All values gần giống Calculate | Mỗi series chỉ có một sample, ví dụ instant query | Xem dạng query và số điểm |
| Stat `Sum=405` bị gọi là 405 requests | Cộng các mẫu 120, 135, 150 **requests/s** | Dùng `increase()` nếu muốn số request trong khoảng |
| Mean của tỷ lệ lỗi khác tỷ lệ lỗi toàn hệ thống | Các nhóm có lưu lượng/mẫu số khác nhau | Tổng tử, tổng mẫu rồi chia |
| Max của tổng nhỏ hơn tổng các Max | Đỉnh các series không trùng thời điểm | Cộng theo timestamp trước rồi lấy Max |
| Last not null vẫn xanh dù exporter chết | Giá trị cuối không null quá cũ | Xem timestamp/độ tươi và `up`/chất lượng nguồn |
| Mean thấp nhưng vẫn có spike lớn | Mean làm mờ các đỉnh ngắn | Xem Max và Time series ở độ phân giải phù hợp |
| Stat error rate hiện 0,035% thay vì 3,5% | Chọn Percent (0–100) cho tỷ lệ thang 0–1 | Sửa Unit theo kết quả query |
| Threshold 80% đặt nhầm thành 80% error rate | Đang dùng percentage của Min/Max range | Phân biệt threshold % range và percent metric |
| Màu đổi giữa Max và Last | Hai calculations tạo hai kết quả khác nhau | Xác định mục tiêu panel rồi chọn đúng reduction |
| Query metrics không có dữ liệu nhưng Stat hiện 0 | Value mapping hoặc phép ép thiếu dữ liệu | Phân biệt 0/null/No data/NaN |
| Grafana panel trông khác Explore | Khác time range, step, variables, Reduce transformation | So sánh data frame trước/sau transformations |
| Bar gauge thiếu tên service | Labels bị aggregate mất hoặc field display name không giữ ngữ cảnh | Kiểm tra PromQL grouping và field naming |
| Sau cập nhật dashboard, setting quay về mặc định | Provisioning ghi đè bản UI, thiếu Save/quyền | Kiểm tra nguồn dashboard và phiên bản |

## 15. Checklist quyết định trước khi xuất bản dashboard

Với mỗi Stat/Gauge/Bar gauge, hãy xác nhận:

1. **Câu hỏi:** cần một giá trị đại diện, một giá trị cho mỗi đối tượng, hay tất cả các giá trị?
2. **Dữ liệu:** query là range hay instant; có bao nhiêu frames, fields, series, hàng?
3. **Phạm vi reduction:** tính trên điểm thời gian của field nào, hay đã tổng hợp qua nhiều series ở nguồn?
4. **Calculation:** Last, Last not null, Mean, Max, Sum, Count có đúng ngữ nghĩa?
5. **Đơn vị:** requests/s, tổng request, seconds, bytes, phần của 1 hoặc percent 0–100 có nhất quán?
6. **Ngưỡng:** threshold áp vào số đã tính, đúng thang đo và phản ánh chính sách đã thống nhất?
7. **Giá trị thiếu:** `0` có phân biệt với `null`, `No data`, sample cũ và NaN?
8. **Độ phân giải:** time range, step và cửa sổ của `rate()` có ảnh hưởng kết quả Max/Mean?
9. **Labels:** còn xác định đúng service, instance, route; không cộng trùng đối tượng?
10. **All values:** có quá nhiều mục, có cần dùng Table hoặc Time series thay không?
11. **Bằng chứng:** đã đối chiếu kết quả trong Explore/Inspect bằng time range và query giống nhau?
12. **Liên kết:** có thể đi từ chỉ số bất thường tới logs Loki/traces Tempo đúng ngữ cảnh không?
13. **Bảo trì:** dashboard đã Save, quyền đúng và provisioning có lưu cấu hình chính thức?

## 16. Câu hỏi tự kiểm tra

**Câu 1.** Một Time series có ba giá trị CPU 50%, 65%, 40%. Stat chọn Calculate → Max hiển thị bao nhiêu? Chọn All values có gì khác?

*Trả lời:* Max hiển thị 65% như giá trị đại diện; All values tìm cách hiển thị 50%, 65%, 40% riêng nếu frame và panel hỗ trợ.

**Câu 2.** Trong 5 phút, query Prometheus trả 20 giá trị requests/s. Chọn Sum trong Stat có thể kết luận tổng số requests không?

*Trả lời:* Không. Đó là tổng các **tốc độ tại các điểm được đánh giá**. Muốn tổng counter trong khoảng cần query được định nghĩa phù hợp, chẳng hạn `increase()`.

**Câu 3.** Hai services có error ratio 10% và 0,1%. Có thể lấy Mean hai tỷ lệ để báo tỷ lệ lỗi toàn bộ không?

*Trả lời:* Không, nếu các services có số requests khác nhau. Tổng requests lỗi và tổng requests cùng phạm vi rồi chia mới có nghĩa tỷ lệ toàn tập.

**Câu 4.** Một Stat dùng Last not null hiển thị giá trị CPU 55% màu xanh, nhưng sample mới nhất cách đây một giờ. Có đủ cơ sở nói dịch vụ khỏe ở hiện tại không?

*Trả lời:* Không. Cần kiểm tra độ tươi dữ liệu, tình trạng collector và metric sức khỏe thích hợp; Last not null có thể giữ giá trị cũ.

**Câu 5.** Tại sao một Bar gauge có ba thanh khi Show = Calculate?

*Trả lời:* Có thể query trả ba series/fields; Calculate giảm **mỗi field** thành một giá trị, không tự gộp toàn panel thành một số.

**Câu 6.** Ngưỡng đỏ 0,01 trên error ratio thang 0–1 tương đương mấy phần trăm?

*Trả lời:* 1%. Nếu query trả thang 0–100, ngưỡng tương đương phải là 1, khi dùng threshold tuyệt đối.

## 17. Tổng kết

**All values** và **Calculate** giải quyết hai nhu cầu khác nhau. **All values** giúp người xem giữ các quan sát riêng trong những visualization phù hợp; **Calculate** chọn một phép reduction để tạo **giá trị đại diện của mỗi field/series**. Cả hai đều nhận dữ liệu từ truy vấn và những transformations đã áp dụng, vì vậy kết quả phụ thuộc cấu trúc data frame, số series, time range và độ phân giải.

Để thiết kế dashboard chỉ số và ngưỡng đáng tin cậy, cần xác định đúng **đối tượng**, **đại lượng**, **phạm vi thời gian**, **phép tổng hợp**, **đơn vị** và **ngưỡng**. `Mean` của những tỷ lệ chưa chắc là tỷ lệ chung; `Sum` của các tốc độ chưa chắc là tổng sự kiện; `Max` không cho biết đỉnh kéo dài bao lâu; `Last not null` không bảo đảm dữ liệu còn mới. Khi cần chứng minh điều gì đã xảy ra, hãy kết hợp Stat/Gauge với Time series, Explore và khả năng drilldown sang logs/traces.
