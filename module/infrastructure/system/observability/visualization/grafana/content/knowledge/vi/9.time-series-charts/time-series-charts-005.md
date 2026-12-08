# Dùng trục logarithm và nhiều trục khi có lý do rõ ràng

Một biểu đồ Grafana có thể hiển thị chính xác dữ liệu mà vẫn khiến người xem **đánh giá sai mức độ sự cố**. Ví dụ, một dịch vụ dùng 10 MB RAM có thể gần như biến mất trên cùng trục tuyến tính với dịch vụ dùng 10 GB. Ở tình huống khác, hai đường *requests/giây* và *tỷ lệ lỗi (%)* chồng lên nhau trông có vẻ biến động đồng thời chỉ vì người thiết kế tùy chỉnh hai trục Y. Cả hai cách trình bày đều cần sự cân nhắc kỹ trước khi sử dụng.

Bài học thuộc chương **Biểu đồ thời gian** của module **OBSERVABILITY_VISUALIZATION_GRAFANA**. Người học thiết kế dashboard Grafana để truy vấn và trực quan hóa metrics, logs, traces từ **Prometheus, Loki, Tempo** hoặc nguồn tương thích; dùng **Explore, panels, variables, transformations, liên kết tín hiệu, phân quyền và provisioning** để phân tích sự cố hệ thống. Trọng tâm ở đây là **cách chọn và giải thích trục của Time series**: khi nào dùng trục logarithm, khi nào cần hai trục Y, và cách chứng minh quyết định đó giúp đọc dữ liệu đúng hơn.

## 1. Học xong cần làm được gì?

Người học cần có khả năng:

1. Giải thích vì sao trục tuyến tính nhấn mạnh **độ chênh tuyệt đối**, còn trục logarithm làm rõ **tỷ lệ và bậc độ lớn**.
2. Nhận ra điều kiện quan trọng của log scale: giá trị phải **dương**; 0 và số âm cần xử lý minh bạch.
3. Quyết định khi nào hai đại lượng có **đơn vị khác nhau** nên nằm trên hai panel, hoặc có thể đặt cùng panel với hai trục Y.
4. Cấu hình **Scale, Unit, Axis placement, Axis label và Field overrides** của Time series theo khả năng của phiên bản Grafana đang dùng.
5. Dùng **Explore, Query inspector, Inspect → Data** để xác nhận biểu đồ chưa che khoảng trống, thay đổi ý nghĩa của số liệu hoặc tạo tương quan giả.
6. Viết tiêu chí nghiệm thu, đặt chú thích và kiểm tra dashboard bằng người dùng mục tiêu.

## 2. Trục tuyến tính và logarithm diễn giải giá trị theo hai cách

### 2.1. Trục tuyến tính: khoảng cách bằng nhau cho chênh lệch tuyệt đối bằng nhau

Trên **trục tuyến tính (linear)**, khoảng cách từ 10 đến 20 bằng khoảng cách từ 90 đến 100 vì đều tăng **10 đơn vị**. Đây thường là lựa chọn mặc định dễ đọc nhất cho số request/giây, phần trăm lỗi, mức sử dụng CPU, độ trễ trong một dải hẹp hoặc mức dung lượng cần đánh giá theo ngưỡng.

Ví dụ với giá trị 10, 20, 30, 40:

```text
Linear
40 |                         *
30 |                  *
20 |           *
10 |    *
 0 +------------------------------> Thời gian
      t1     t2     t3     t4

Mỗi bước tăng 10 đơn vị tạo cùng khoảng cách theo trục Y.
```

Khi có một số rất lớn đứng cạnh số rất nhỏ, phần nhỏ có thể dồn sát đáy biểu đồ. Điều đó không có nghĩa dữ liệu nhỏ là không quan trọng; chỉ có nghĩa **một đơn vị có cùng chiều cao ở mọi vị trí của trục**.

### 2.2. Trục logarithm: khoảng cách bằng nhau cho tỷ số bằng nhau

Với **trục logarithm (logarithmic/log scale)**, khoảng cách giữa 1 và 10 bằng khoảng cách giữa 10 và 100, nếu dùng cùng cơ số 10: cả hai đều tăng **10 lần**. Giá trị gốc vẫn là 1, 10 hoặc 100; trục chỉ thay cách bố trí vị trí của điểm trên hình.

| Giá trị gốc | `log10(giá trị)` | Khoảng cách tương đối trên log₁₀ |
|---:|---:|---|
| 0,1 | -1 | Một mức dưới 1 |
| 1 | 0 | Mốc tham chiếu |
| 10 | 1 | Cao hơn 1 mức |
| 100 | 2 | Cao hơn 2 mức |
| 1.000 | 3 | Cao hơn 3 mức |
| 10.000 | 4 | Cao hơn 4 mức |

**Các số âm ở cột `log10(giá trị)` không có nghĩa giá trị dữ liệu là âm.** Ví dụ `log10(0.1) = -1` trong khi giá trị gốc 0,1 vẫn dương.

```text
Linear axis cho 1, 10, 100, 1000
1000 |                     *
 100 |
  10 |
   1 | *    *     *
     +---------------------------> Thời gian

Logarithmic axis, cơ số 10
1000 |                     *
 100 |              *
  10 |       *
   1 | *
     +---------------------------> Thời gian

Sơ đồ chỉ minh họa vị trí trục Y, không đại diện dữ liệu thực.
```

Trên log scale, một đường đi từ 1 lên 10 có cùng **mức tăng trên hình** với đường từ 100 lên 1.000. Tuy nhiên:

- Tăng từ 1 lên 10 là thêm 9 đơn vị.
- Tăng từ 100 lên 1.000 là thêm 900 đơn vị.
- Cả hai đều có **tỷ lệ tăng 10 lần**.

Vì vậy log scale phù hợp khi câu hỏi là **“khác nhau bao nhiêu lần?”**, nhưng có thể gây hiểu nhầm khi người xem cần biết **“tăng bao nhiêu đơn vị tuyệt đối?”**.

### 2.3. Đổi trục khác với tính logarithm trong truy vấn

Hai thao tác sau **không tương đương** về dữ liệu trả về:

- **Đổi Axis Scale sang Logarithmic trong Grafana:** query vẫn trả số đo gốc; trục Y bố trí theo quy luật log, nhãn trục phải thể hiện đại lượng và đơn vị gốc.
- **Áp dụng `log10()` cho dữ liệu trong truy vấn hoặc transformation:** kết quả trở thành log của giá trị ban đầu; đơn vị và cách diễn giải số thay đổi. Trên trục tuyến tính, `2` lúc này có thể đại diện giá trị gốc `100` nếu dùng log₁₀.

Khi chỉ muốn **nhìn được nhiều bậc độ lớn**, ưu tiên đổi **scale của trục**. Không cần biến đổi tất cả giá trị gốc thành log rồi lại chọn log scale, vì có thể làm trùng phép biến đổi và khiến người đọc hiểu sai giá trị/đơn vị.

## 3. Khi nào log scale thực sự hữu ích?

Một quyết định dùng log scale nên xuất phát từ **phân bố dữ liệu, câu hỏi cần trả lời và người xem**.

### 3.1. Những tình huống có lý do rõ ràng

| Tình huống | Vì sao log scale có ích | Điều cần ghi rõ |
|---|---|---|
| Nhiều service có mức tiêu thụ bộ nhớ khác nhau hàng trăm hoặc hàng nghìn lần | Các đường nhỏ không bị ép sát trục 0 | Tên service, đơn vị byte/MiB/GiB, giá trị thực |
| Lưu lượng từ vài requests/s đến hàng chục nghìn requests/s | Dễ quan sát sự thay đổi **theo tỷ lệ** của cả service nhỏ và lớn | Log scale, khoảng thời gian, cách xử lý giá trị 0 |
| Thời lượng dương trải rộng từ mili giây đến nhiều giây | Có thể đọc đồng thời nhiều bậc độ lớn | Độ trễ gốc, đơn vị, định nghĩa p50/p95/p99 |
| Số bản ghi/log có dải giá trị dương rất rộng | Không để các series lớn che gần hết những series nhỏ | Số log mỗi cửa sổ hay logs/giây, không nhầm đơn vị |
| Phân tích xu hướng tăng theo cấp số nhân | Đường gần tuyến tính trên log scale có thể gợi ý tăng theo tỷ lệ gần như ổn định | Giải thích không suy ra nguyên nhân chỉ từ hình dạng |

Ví dụ, một panel so sánh **working set memory** của các tiến trình có giá trị từ vài MB đến hàng chục GB có thể dùng log scale để các tiến trình nhỏ vẫn nhìn được. Tuy nhiên, khi mục tiêu là **“còn bao nhiêu GB trước khi đầy RAM?”**, một panel tuyến tính theo dung lượng thật thường phù hợp hơn.

### 3.2. Khi nào nên giữ trục tuyến tính?

- **Tỷ lệ phần trăm có ngưỡng rõ ràng** như CPU utilization 0–100%, tỷ lệ thành công hoặc lỗi theo SLO. Trục tuyến tính giúp người trực nhìn chênh lệch theo *điểm phần trăm* và vị trí của ngưỡng.
- **Số lượng/công suất cần tính chênh tuyệt đối:** tăng 500 requests/s có thể quan trọng hơn tỷ lệ tăng 10%, tùy quy mô hệ thống.
- **Dữ liệu có số 0 hoặc số âm có nghĩa:** ví dụ tỷ lệ lỗi bằng 0%, nhiệt độ dưới 0, thay đổi dòng tiền hoặc độ lệch âm/dương.
- **Chuỗi nằm trong dải hẹp:** ví dụ latency từ 110 ms đến 180 ms, log scale thường không thêm thông tin.
- **Khi phải đọc chính xác ngưỡng:** ví dụ disk free bytes so với mức dung lượng tối thiểu cần để chạy một tác vụ.

Nếu mục tiêu là so **thay đổi tương đối** giữa các dịch vụ khác quy mô, đôi khi nên tính **tỷ lệ tăng (%)** rồi dùng trục tuyến tính, thay vì dùng log scale cho hai giá trị tuyệt đối.

### 3.3. Câu hỏi quyết định nhanh

```mermaid
flowchart TD
    A["Muốn so sánh các chuỗi cùng đại lượng"] --> B{"Dữ liệu có nhiều bậc độ lớn?"}
    B -->|Không| C["Ưu tiên trục tuyến tính"]
    B -->|Có| D{"Cần đọc tỷ lệ tăng/giảm?"}
    D -->|Không| C
    D -->|Có| E{"Có số 0 hoặc âm quan trọng?"}
    E -->|Có| F["Cân nhắc panel riêng, tuyến tính hoặc scale đặc thù được hỗ trợ"]
    E -->|Không| G["Thử log scale, xác minh nhãn và khả năng đọc"]
    G --> H["Kiểm tra Explore/Inspect và người dùng mục tiêu"]
```

Đây là hướng dẫn lựa chọn, không phải quy tắc tự động. Nếu một panel log làm người xem hiểu nhầm dữ liệu, **hai panel tuyến tính chia theo quy mô** có thể dễ đọc hơn.

## 4. Giới hạn quan trọng: 0, số âm, null và dữ liệu thưa

Logarithm thông thường của một số thực chỉ xác định khi số đó **lớn hơn 0**. Vì vậy:

- `log10(1) = 0` là hợp lệ.
- `log10(0)` **không xác định**.
- `log10(-2)` không có giá trị thực.
- Các điểm `null` hoặc *No data* vẫn là dữ liệu thiếu, bất kể trục được chọn.

Cách các điểm không hợp lệ được Grafana **bỏ qua, giấu hoặc hiển thị** có thể thay đổi theo phiên bản, visualization và tùy chọn scale. Không được dựa vào một hành vi mặc định mà chưa thử.

### 4.1. Ví dụ phản ví dụ: lỗi HTTP bằng 0%

Một panel error ratio trả:

| Thời gian | Error ratio (%) |
|---|---:|
| 10:00 | 0 |
| 10:05 | 0,2 |
| 10:10 | 4,5 |
| 10:15 | 0 |

Nếu dùng log scale, **hai giá trị 0 không có vị trí hợp lệ trên trục logarithm**. Người xem có thể bỏ lỡ sự kiện “không còn lỗi” hoặc nhầm khoảng trống thành thiếu dữ liệu. Với loại tỷ lệ này, thường chọn **trục tuyến tính** và ngưỡng phần trăm rõ ràng. Nếu cần quan sát tỷ lệ lỗi rất nhỏ, cân nhắc panel bổ sung, thuyết minh riêng hoặc phương pháp phù hợp với dữ liệu; không tự đổi số 0 thành số dương chỉ để vẽ.

### 4.2. Vì sao không nên tự thêm epsilon?

Một thủ thuật thường gặp là thay `0` bằng `0.001` bằng query hoặc transformation để dùng log scale. Ví dụ:

```promql
clamp_min(
  sum(rate(http_server_requests_total{
    service="checkout",
    status=~"5.."
  }[5m])),
  0.001
)
```

Câu trên có thể ép **các giá trị có mặt nhưng nhỏ hơn 0,001** lên 0,001. Nó **không tự sinh series cho vector rỗng**. Ngưỡng 0,001 cũng làm mọi giá trị nhỏ hơn nó bị hiển thị giống nhau, thay đổi ý nghĩa của biểu đồ.

Vì vậy **không khuyến nghị dùng thủ thuật này để báo cáo vận hành mặc định**. Nếu trường hợp nghiên cứu thực sự cần một cận hiển thị, phải ghi rõ quy tắc, hiển thị dữ liệu gốc bên cạnh và thử đủ các trường hợp 0, không có series, null. Không gọi số đã bị ép là “kết quả đo nguyên bản”.

### 4.3. Symlog hoặc scale hỗn hợp

Một số công cụ/phiên bản có chế độ scale xử lý vùng gần 0 và số âm khác với log thuần, ví dụ **symmetric logarithmic**. Nếu phiên bản Grafana và visualization thực sự có tùy chọn tương ứng, cần đọc tài liệu của phiên bản đó và thử dữ liệu mẫu để biết cách chuyển đổi, vùng tuyến tính gần 0 và ý nghĩa tick.

**Không mặc định một lựa chọn tên gần giống log sẽ xử lý số 0 hoặc số âm đúng với mục tiêu.** Nếu không kiểm chứng được, phương án rõ ràng nhất là giữ tuyến tính hoặc tách panel.

### 4.4. Khoảng trống khác điểm 0

Một time series trả 0 là một quan sát được tính từ dữ liệu theo định nghĩa query; một điểm null hoặc không có series có thể là do collector, scrape, sampling hoặc transformation. Đổi scale không tạo ra dữ liệu mới.

Khi dùng log scale, luôn thử ít nhất bốn trường hợp:

1. Giá trị dương nhỏ.
2. Giá trị dương lớn.
3. Giá trị 0.
4. Khoảng thiếu/null hoặc query trả rỗng.

Nếu có dữ liệu âm hợp lệ, thêm trường hợp thứ năm. Kiểm tra đường biểu diễn, tooltip và Inspect → Data để không nhầm điểm bị ẩn với 0.

## 5. Nhiều trục Y: cùng thời gian, khác thước đo

Một Time series thường có trục **X là thời gian** và trục **Y biểu diễn giá trị**. Khi muốn đặt hai đại lượng khác **đơn vị** hoặc khác **độ lớn** trong cùng panel, Grafana có thể cho phép bố trí các series trên trục Y **trái/phải** bằng cấu hình axis và field overrides tùy phiên bản.

Ví dụ dịch vụ checkout có hai đại lượng:

- **Traffic:** 800–1.600 requests/s.
- **Error ratio:** 0,2–6%.

Nếu ép hai series lên một trục Y tuyến tính 0–1.600, đường phần trăm sát 0 và khó nhìn. Nhưng nếu đưa tỷ lệ lỗi lên **trục phải 0–100%**, cả hai đường có thể đọc được trong một khung thời gian.

```text
Trục trái (req/s)                      Trục phải (%)
1.600 |          traffic /\           | 10
1.200 |   traffic  ____/  \___        |  7
  800 |  __________            \__   |  4
      |          error ratio  /\      |  2
      |                     _/  \_    |  0
      +------------------------------------> Thời gian

Sơ đồ minh họa; giá trị thực chỉ được xác định từ query.
```

**Trục Y trái/phải không biến traffic thành tỷ lệ lỗi hoặc chứng minh quan hệ nhân quả.** Hai trục chỉ đặt dữ liệu có thang đo khác nhau vào chung một vùng nhìn. Việc chọn min/max có thể khiến hai đường trông như đồng biến hoặc ngược biến mạnh hơn thực tế.

### 5.1. Điều kiện để dùng hai trục Y

Chỉ cân nhắc khi **tất cả** điều kiện sau hợp lý:

1. Hai chỉ số có **mối liên quan vận hành cần quan sát theo thời gian**, ví dụ traffic và error ratio quanh lúc deploy.
2. Hai chỉ số có **đơn vị khác nhau** hoặc dải giá trị quá chênh khiến một trục không đọc được.
3. Người xem cần đối chiếu **thời điểm biến động**, chứ không dùng vị trí của hai đường để kết luận rằng giá trị bằng nhau.
4. Có thể gắn **tên trục, đơn vị, legend và series** rõ ràng, dễ đọc cả khi xuất ảnh.
5. Đã đánh giá xem **hai panel xếp dọc với cùng time range** có đơn giản, trung thực và dễ vận hành hơn không.

Nếu kết hợp hai đại lượng chỉ để “đỡ tốn chỗ”, thường chưa đủ lý do.

### 5.2. Những trường hợp nên tách panel

| Tình huống | Vì sao tách panel có lợi? |
|---|---|
| CPU utilization (%) và memory usage (bytes) cùng cần theo dõi ngưỡng riêng | Hai trục, hai threshold và hai cách đọc cùng lúc dễ gây nhiễu |
| Tỷ lệ lỗi (%) và latency p95 (ms) đều có SLO riêng | Mỗi chỉ số cần vùng nhìn và ngưỡng cụ thể |
| Một series dùng log scale, series còn lại dùng tuyến tính | Khó đọc mức tăng và dễ hiểu nhầm cùng độ cao là cùng ý nghĩa |
| Có nhiều hơn hai đơn vị | Trục trái/phải không đủ trình bày rõ mọi đại lượng |
| Người trực phải đọc số chính xác lúc incident | Các panel riêng có trục và đơn vị nhất quán hơn |
| Dashboard dùng trên màn hình hẹp | Nhãn và legend của hai trục có thể bị chồng/cắt |

Hai panel **đặt trên/dưới cùng dashboard, dùng cùng time range** vẫn giúp đối chiếu thời điểm mà không tạo mối tương quan thị giác quá mạnh. Có thể dùng dashboard links, shared cursor hoặc thao tác khám phá tương ứng nếu phiên bản hỗ trợ.

## 6. Nguy cơ diễn giải sai khi sử dụng hai trục

### 6.1. Tương quan giả do tự chọn min/max

Giả sử traffic tăng từ 1.000 lên 1.100 requests/s (**tăng 10%**) và latency p95 tăng từ 100 lên 180 ms (**tăng 80%**).

Nếu trục traffic bị cắt còn 1.000–1.100 và trục latency đặt 100–180, hai đường có thể cùng đi từ đáy đến đỉnh panel, tạo cảm giác “tăng giống nhau”. Nhưng **tỷ lệ tăng và đơn vị hoàn toàn khác**.

Một số câu hỏi cần đặt:

- Min/max đã được chọn theo ngưỡng vận hành hay chỉ để các đường chồng đẹp?
- Nếu đổi min/max một chút, người xem có còn rút ra cùng kết luận không?
- Tooltip có cho thấy hai con số và đơn vị gốc không?
- Người đọc có nhận ra **đường nào thuộc trục nào** không?
- Có dữ liệu/thử nghiệm nào xác nhận quan hệ nhân quả, hay chỉ cùng biến động theo thời gian?

**Hai đường cùng tăng không chứng minh traffic gây ra latency.** Có thể cùng bị tác động bởi deploy, tải CPU, lỗi downstream hoặc một biến khác.

### 6.2. Không gộp hoặc stack các đơn vị khác nhau

Stacking chỉ có ý nghĩa khi các series có thể **cộng được** trong cùng đại lượng và cùng đơn vị. Không nên stack:

- Requests/s với phần trăm lỗi.
- CPU (%) với memory bytes.
- Latency p95 (ms) với requests/s.
- Logs/giây với độ trễ request.

Nếu cần hiểu thành phần của **cùng** một tổng, ví dụ requests/s theo HTTP status code, có thể cân nhắc stacking với cùng đơn vị, nhưng còn phải kiểm tra tính cộng được và mục đích biểu đồ. Một số metric tỷ lệ, quantile hoặc trung bình **không thể cộng theo cách có nghĩa**.

### 6.3. Đừng đánh đồng “đường giao nhau” với “giá trị bằng nhau”

Trên hai trục Y, giao điểm của hai đường chỉ là **vị trí pixel trùng nhau**, không có nghĩa 1.000 requests/s “bằng” 3% lỗi. Vì hai trục dùng hai phép ánh xạ độc lập, giao điểm có thể đổi vị trí khi bạn chỉnh scale hoặc min/max.

Tốt nhất, ghi rõ trong mô tả: *“Hai trục có đơn vị khác nhau; so sánh thời điểm biến động, không so độ cao tuyệt đối hoặc giao điểm.”*

## 7. Quy trình cấu hình trong Grafana Time series

Tên và vị trí tùy chọn có thể khác giữa các phiên bản Grafana hoặc plugins. Phần này mô tả **thao tác logic phổ biến**; người học cần xác nhận UI đang dùng và thực hiện với data source đã kết nối.

### 7.1. Bắt đầu từ query có ý nghĩa

Ví dụ với Prometheus có counter `http_server_requests_total` cùng nhãn `service` và `status`.

**Query A — traffic (requests/s):**

```promql
sum(
  rate(
    http_server_requests_total{
      service="checkout"
    }[$__rate_interval]
  )
)
```

**Query B — HTTP 5xx error ratio (%):**

```promql
100 *
sum(
  rate(
    http_server_requests_total{
      service="checkout",
      status=~"5.."
    }[$__rate_interval]
  )
)
/
sum(
  rate(
    http_server_requests_total{
      service="checkout"
    }[$__rate_interval]
  )
)
```

Các metric và labels là **ví dụ**: cần thay bằng định nghĩa instrumentation thực tế. Với query B:

- Kết quả về **0–100** nếu mẫu số hợp lệ và logic numerator/denominator đúng. Chọn unit phần trăm tương ứng với 0–100.
- Nếu metric 5xx vắng mặt, tỷ lệ có thể không có series; nếu tổng request bằng 0, phép chia có thể không xác định.
- Query B không phù hợp để vẽ log scale nếu các giá trị 0% là trạng thái thường xuyên/có ý nghĩa.
- Với biến dashboard hỗ trợ nhiều giá trị/*All*, cần dùng selector và cách nội suy đúng, ví dụ `service=~"$service"` khi cấu hình biến phù hợp.

Nên thử cả hai query độc lập trong **Explore** trước. Đừng giải quyết lỗi query bằng cách thay trục.

### 7.2. Thiết lập một panel hai trục

1. Mở dashboard, thêm hoặc chỉnh sửa **Time series** panel, chọn đúng Prometheus data source và đặt queries `A`, `B`.
2. Xác nhận hai query cùng time range, cùng bối cảnh service, cùng cách tính cửa sổ và có kết quả dạng time series phù hợp.
3. Trong **Standard options**, đặt tên hiển thị và unit đúng cho mỗi field/series (thường qua **Overrides** khi một panel có nhiều loại đơn vị).
4. Gán **traffic** vào **trục trái**, unit requests/second; gán **error ratio** vào **trục phải**, unit Percent (0–100). Tùy phiên bản, thao tác tương ứng thường ở nhóm tùy chọn **Axis / Placement / Scale** và **Field overrides**.
5. Đặt **Axis label** mô tả đại lượng và đơn vị, ví dụ “Traffic (req/s)” và “HTTP 5xx ratio (%)”.
6. Mặc định dùng **Linear** cho cả hai ví dụ này; cấu hình min/max khi có lý do nghiệp vụ. Với tỷ lệ phần trăm có ý nghĩa 0–100, có thể chọn phạm vi thích hợp và ghi rõ nếu trục chỉ zoom một phần.
7. Bật tooltip/legend đủ để người xem biết mỗi series thuộc trục nào; chọn màu phân biệt mà vẫn dễ đọc với người không phân biệt màu tốt.
8. Kiểm tra dữ liệu vào **Inspect → Data**, query vào **Query inspector**; thử trên khoảng có traffic thấp, cao, tỷ lệ lỗi bằng 0 và lúc backend không có dữ liệu.
9. Lưu dashboard; **Apply panel** nếu UI yêu cầu, rồi **Save dashboard** và tải lại để xác minh mọi thay đổi còn tồn tại.

Các version có thể cho phép cấu hình **scale trên từng field hoặc nhóm series** theo cách khác nhau. Nếu UI không hỗ trợ bố trí/mix scale như dự định, **tách panel** thay vì cố tạo một biểu đồ thiếu giải thích.

### 7.3. Cấu hình log scale cho một đại lượng dương

Giả sử muốn so sánh RSS memory của nhiều service qua thời gian với nhiều bậc độ lớn:

```promql
sum by (service) (
  process_resident_memory_bytes{
    service=~"checkout|payment|batch"
  }
)
```

Query này chỉ hoạt động nếu exporter thực tế phát `process_resident_memory_bytes` với nhãn `service` như ví dụ. Trong nhiều hệ thống, metric này mang các nhãn khác như `job` hoặc `instance`; cần điều chỉnh trước khi dùng.

Sau khi thử query:

1. Chọn **Time series**, xem các series thật và dải giá trị dương.
2. Ở tùy chọn axis, chọn **Scale → Logarithmic** nếu phiên bản hỗ trợ; kiểm tra cơ số/ticks nếu UI cung cấp lựa chọn.
3. Đặt unit **bytes** (theo định nghĩa metric). Tooltip phải hiển thị giá trị gốc theo đơn vị đọc được, chẳng hạn MiB/GiB nếu cấu hình phù hợp.
4. Ghi trong tên/mô tả panel: **“Memory per service — logarithmic Y axis”** hoặc ghi chú tương đương bằng tiếng Việt.
5. Kiểm tra trường hợp service mới, không có series, metric 0 hoặc không còn scrape; xác nhận biểu đồ không làm mất thông tin quan trọng.
6. Đặt một panel tuyến tính hoặc Table cạnh đó khi người trực cần đọc **mức tiêu thụ tuyệt đối và ngưỡng dung lượng**.

**Đừng lấy log scale làm mặc định cho mọi chart có biên độ lớn.** Nếu bài toán là “service nào vượt giới hạn 4 GiB?”, trục tuyến tính với threshold 4 GiB có thể giúp xác định hành động hơn.

### 7.4. Những cấu hình cần kiểm tra khi lưu/provisioning

Dashboard JSON hoặc cơ chế provisioning thường lưu cấu hình panel, field options và overrides bên cạnh query. Quy trình vận hành nên kiểm tra:

- UID dashboard và UID data source ổn định.
- Ref IDs của queries đúng khi áp field overrides.
- Matching field của override không phụ thuộc tên hiển thị dễ thay đổi.
- Axis placement, scale, unit, min/max và labels được áp **đúng series** sau khi triển khai.
- Dashboard được mở bằng quyền của người trực/Viewer; quyền truy vấn Prometheus/Loki/Tempo còn hoạt động.
- Nếu dashboard được quản lý bằng file/provisioning, thay đổi thủ công trên UI có được đưa về nguồn cấu hình chính theo quy trình hay không.

Cấu hình scale và axis là **thuộc tính trình bày**, không thay đổi dữ liệu được ingest. Khi cần kiểm chứng số liệu, vẫn phải xem query nguồn.

## 8. Khi dữ liệu đến từ Loki hoặc Tempo

Đường Time series không nhất thiết chỉ lấy metrics từ Prometheus, nhưng **đầu vào phải có dạng số theo thời gian và ngữ nghĩa phù hợp**.

### 8.1. Loki: đếm hoặc tính tốc độ log trước khi vẽ

Nếu Loki chứa log với nhãn `service_name="checkout"`, query sau đếm số dòng chứa `timeout` trong mỗi cửa sổ 5 phút:

```logql
sum by (service_name) (
  count_over_time(
    {service_name="checkout"} |= "timeout" [5m]
  )
)
```

Kết quả là **log lines/cửa sổ 5 phút**, không phải requests/s. Nếu muốn tốc độ logs/giây, có thể dùng:

```logql
sum by (service_name) (
  rate(
    {service_name="checkout"} |= "timeout" [5m]
  )
)
```

Khi so sánh **requests/s** từ Prometheus với **logs/s** từ Loki:

- Hai đại lượng có đơn vị khác nhau, có thể có trục riêng nếu người xem thật sự cần xem thời điểm biến động.
- Một request có thể tạo **nhiều** dòng log hoặc không có dòng log; logs/s không được mặc định gọi là error ratio.
- Một LogQL query trả **log lines thô** không trực tiếp là numeric time series để đặt lên trục Y.
- Nếu log lỗi thường bằng 0, log scale có thể che điểm 0; sử dụng tuyến tính hoặc panel riêng hợp lý hơn.
- Nên giữ cùng time range và hiểu khoảng lấy mẫu/aggregation của cả hai nguồn.

### 8.2. Tempo: trace waterfall và metrics từ traces là hai thứ khác nhau

Một trace Tempo chứa spans, duration và quan hệ cha–con; trace view dành cho việc điều tra request cụ thể. **Không thể đặt nguyên một trace waterfall lên trục Y bên phải của Time series** như một chuỗi metric.

Muốn vẽ chuỗi số từ traces, cần một cơ chế tạo/truy vấn **span metrics, service graph metrics hoặc TraceQL metrics** phù hợp nếu backend, phiên bản và cấu hình hỗ trợ. Kết quả phải được đánh giá về đơn vị, nhãn, mẫu và độ tin cậy trước khi dùng trục log hoặc hai trục.

Khi phân tích sự cố, thường hợp lý hơn khi:

1. Dùng panel metrics Prometheus phát hiện thời điểm lỗi hoặc latency tăng.
2. Dùng Loki xem logs cùng service và khoảng thời gian.
3. Dùng trace ID từ log, exemplar hoặc data link để mở trace tương ứng trong Tempo.
4. Chỉ thêm biểu đồ metric sinh từ traces khi có pipeline và định nghĩa metric rõ ràng.

Việc kết nối ba data sources trong Grafana **không tự tạo** chuỗi số cho mọi trace query.

## 9. Độ phân giải và cửa sổ tính có thể thay đổi hình dạng đường

Trước khi kết luận trục log hoặc hai trục “cho thấy xu hướng mới”, kiểm tra **thời gian và độ phân giải**:

- **Time range:** 15 phút khác 24 giờ. Ở khoảng dài, các đỉnh ngắn có thể bị làm mờ.
- **Query step / Max data points:** số mốc đánh giá biểu thức phụ thuộc độ phân giải và giới hạn truy vấn.
- **`$__rate_interval` hoặc cửa sổ cố định `[5m]`:** `rate()` đọc mẫu trong cửa sổ, nên khi cửa sổ khác nhau, đường có thể có độ mượt và đỉnh khác nhau.
- **Refresh interval:** nhịp gọi query mới không tạo thêm mẫu tại backend.
- **Time shift/offset:** so sánh hai khoảng cần làm rõ giá trị lịch sử được căn vào thời gian nào.
- **Labels và biến:** thay service/environment có thể đổi số chuỗi và dải giá trị.

Ví dụ, nếu một panel A dùng `rate(counter[1m])` và panel B dùng `rate(counter[15m])`, việc hai đường cùng xuất hiện ở một tỷ lệ khác nhau **có thể do cửa sổ tổng hợp**, không phải scale trục. Chỉ so sánh trực tiếp khi định nghĩa, bước đánh giá và phạm vi tương thích.

### 9.1. Giữ các giá trị thiếu tách biệt khỏi giá trị 0

Khi đường log scale bị gián đoạn, cần phân biệt:

| Điều quan sát | Nguyên nhân có thể | Kiểm tra |
|---|---|---|
| Có giá trị 0 trong Inspect → Data nhưng điểm không hiện trên log axis | Log scale không biểu diễn được 0 theo định nghĩa toán học | Thử tuyến tính, xem tooltip/giá trị nguồn |
| Không có field hoặc series | Query trả rỗng, nhãn lọc sai, backend chưa ingest | Kiểm tra Explore, time range và data source |
| Frame có null | Mất mẫu hoặc transformation tạo khoảng thiếu | Xem data trước/sau Join, Reduce, Convert |
| Giá trị âm xuất hiện | Metric có dấu thật, phép tính/sửa query gây âm hoặc dữ liệu bất thường | Xem ngữ nghĩa, tránh ép log |
| Đường được nối qua đoạn thiếu | Cấu hình connect nulls/hiển thị | Tắt nối null để quan sát khoảng thiếu |
| Query lỗi/timeout | Backend, quyền, cú pháp hoặc tải | Query inspector và kiểm tra kết nối |

**Trục log chỉ tác động cách đặt vị trí điểm**, không thể tự khôi phục series đã bị mất và không phải công cụ xử lý null.

## 10. Ba tình huống thiết kế cần lựa chọn có lý do

### Tình huống A — So CPU của ba service

Ba service có CPU utilization lần lượt 15%, 35% và 92%. Câu hỏi của on-call là service nào gần ngưỡng cảnh báo 85%.

**Chọn trục tuyến tính 0–100%**, thể hiện ngưỡng theo đúng định nghĩa và giữ tên service. Log scale có thể khiến phần thấp trông lớn hơn, trong khi người trực đang quyết định theo **điểm phần trăm đến ngưỡng**, không theo bậc độ lớn.

### Tình huống B — So tải hai API khác quy mô

API nhỏ có lưu lượng từ 1 đến 15 req/s, API lớn từ 800 đến 12.000 req/s. Câu hỏi là API nhỏ có cùng trải qua đợt tăng **gấp khoảng 10 lần** không.

Có thể thử **log scale** cho cả hai series nếu tất cả điểm được quan tâm đều dương. Nhấn mạnh:

- Đồ thị minh họa biến động **theo tỷ lệ**.
- Tooltip phải hiện số req/s thật.
- Các mốc bằng 0 hoặc không có mẫu cần cách hiển thị/kiểm tra riêng.
- Nếu on-call cần lập kế hoạch capacity tuyệt đối, nên có panel tuyến tính bổ sung.

### Tình huống C — Theo dõi traffic và error ratio quanh một deployment

Traffic biến động 500–2.000 req/s, error ratio biến động 0–8%. Người trực muốn biết tỷ lệ lỗi bắt đầu tăng **trước hay sau** khi traffic đổi.

Có thể cân nhắc một Time series với **traffic trục trái (req/s), error ratio trục phải (%)**, cả hai **Linear** và legend rõ. Nhưng cần:

- Ghi ngưỡng SLO của error ratio theo phần trăm đúng.
- Không khẳng định traffic gây lỗi chỉ vì hai đường biến động gần nhau.
- Tránh chỉnh min/max để hai đường “đẹp” hoặc giao nhau.
- Dùng Explore/logs/traces và dấu mốc deployment để tìm nguyên nhân.
- Nếu người dùng đọc không rõ hoặc có nhiều metrics khác, tách thành hai panel cùng time range.

## 11. Quy trình kiểm tra một biểu đồ log hoặc hai trục đang gây nghi ngờ

### Bước 1 — Ghi lại câu hỏi và tiêu chí cần đọc

Ví dụ “Quan sát mức thay đổi theo tỷ lệ của bộ nhớ các service” hoặc “Đối chiếu thời điểm tăng traffic và tỷ lệ lỗi”. Nếu không thể phát biểu rõ mục tiêu, chưa nên dùng cấu hình nâng cao.

### Bước 2 — Đọc query thô trong Explore

Chạy từng query với **cùng time range, service và data source**. Xác nhận:

- Giá trị gốc và đơn vị.
- Có 0, số âm, null hoặc series vắng mặt không?
- Giá trị nào là counter, gauge, rate, ratio hoặc percentile?
- Nhãn có bị tổng hợp mất hay biến `$service` lọc sai không?

### Bước 3 — Kiểm tra data frame

Trong panel mở **Inspect → Data**, ghi:

- Các field kiểu time và number.
- Series nào thuộc Query A/B.
- Labels, số điểm, giá trị min/max gốc.
- Có transformation nào làm thay đổi giá trị trước visualization không?

Nếu sau transformation số liệu không còn khớp Explore, sửa transformation trước khi đánh giá trục.

### Bước 4 — So cùng dữ liệu trên linear và log

Tạo một phiên bản thử hoặc tạm đổi cấu hình trong panel để so:

- Có hiểu tỷ lệ tăng/giảm tốt hơn không?
- Có giá trị 0 hoặc điểm âm bị ẩn không?
- Có bớt đọc được độ chênh tuyệt đối không?
- Người trực có thấy nhãn **logarithmic scale** và đơn vị không?

Không kết luận “log tốt hơn” chỉ vì đường nhỏ trông rõ hơn. Nó phải cải thiện **quyết định vận hành cụ thể**.

### Bước 5 — Thử một trục và hai trục

Nếu hai metric khác đơn vị, so hai cách: **một panel hai trục** và **hai panel xếp dọc**. Cho người dùng mục tiêu trả lời những câu hỏi như:

- Vào lúc 10:05, traffic bao nhiêu req/s? Error ratio bao nhiêu %?
- Biểu đồ nào cho biết sự thay đổi bắt đầu trước?
- Có suy ra quan hệ nhân quả chỉ từ độ dốc hay giao điểm không?
- Có đọc đúng khi chụp ảnh màn hình không có tooltip không?

Nếu một cấu hình khiến người dùng thường xuyên nhầm đơn vị hoặc hiểu sai quan hệ, chọn cách còn lại.

### Bước 6 — Readback sau khi lưu

Lưu dashboard, tải lại và kiểm tra field overrides. Nếu dùng provisioning/GitOps, phải kiểm chứng cấu hình trục có mặt trong dashboard được triển khai từ nguồn chính. Chạy thử bằng tài khoản có quyền xem thực tế; quyền data source và folder/dashboard có thể tác động khả năng hiển thị dù cấu hình trục đúng.

## 12. Bài thực hành: quyết định có cần log scale và hai trục hay không

### Điều kiện lab

Có Grafana và Prometheus data source hoạt động, được phép tạo/sửa một dashboard thử. Nếu Loki/Tempo có dữ liệu, thực hiện phần mở rộng. Ví dụ metric/label chỉ có tác dụng khi hệ thống thật xuất chúng; thay bằng series tương đương đã xác nhận trong Explore.

### Phần A — Phân biệt linear và logarithmic

1. Mở **Explore** với Prometheus, tìm ít nhất hai chuỗi dương của cùng một đại lượng có dải giá trị chênh nhau rõ.
2. Tạo Time series với hai chuỗi, chọn unit đúng, ghi min/max của từng chuỗi.
3. Quan sát với **Linear**, lưu ảnh chụp hoặc ghi nhận liệu chuỗi nhỏ có đọc được không.
4. Chuyển **Scale → Logarithmic** nếu phiên bản hỗ trợ; đọc lại các tick trục và ghi giá trị thật tại tooltip.
5. Mô tả một trường hợp log scale tốt hơn và một trường hợp tuyến tính tốt hơn.
6. Thử dữ liệu có điểm 0 hoặc một khoảng không có dữ liệu; xác định biểu đồ thể hiện khác nhau ra sao mà không tự thay dữ liệu gốc.

### Phần B — Hai trục cho hai đơn vị

1. Tạo hai query PromQL có cùng service và time range: **traffic (req/s)** và **error ratio (%)**.
2. Trước tiên dùng **hai panel độc lập** để hiểu dữ liệu và ngưỡng.
3. Đưa hai query vào một Time series, cấu hình trục trái/phải bằng overrides nếu UI hỗ trợ.
4. Đặt nhãn rõ, unit đúng và legend phân biệt. Kiểm tra tooltip ở ít nhất ba mốc thời gian.
5. Thay đổi min/max trong bản thử và ghi lại cách cảm nhận độ dốc/giao điểm thay đổi, dù giá trị gốc không đổi.
6. Chọn phương án cuối cùng (hai panel hay hai trục) kèm lý do gắn với nhu cầu đọc của người trực.

### Phần C — So kết quả trước và sau cấu hình

1. Dùng **Query inspector** và **Inspect → Data** ghi các giá trị gốc của Query A/B.
2. Chuyển Linear ↔ Logarithmic và Left ↔ Right ở bản thử; kiểm tra giá trị thô không tự thay đổi.
3. Nếu có transformations hoặc giá trị min/max bất thường, xem trước/sau transformation.
4. Lưu và tải lại dashboard, xác nhận các field overrides còn đúng.
5. Ghi lại ngữ nghĩa của một điểm null, một giá trị 0 và một query error nếu lab có thể tái hiện.

### Phần D — Mở rộng sang Loki/Tempo

1. Với Loki, tạo metric query bằng `rate()` hoặc `count_over_time()` và giải thích đơn vị log/s hay log/cửa sổ.
2. Nếu muốn so với traffic Prometheus, cân nhắc tách panel hoặc dùng hai trục khi có lý do rõ.
3. Với Tempo, mở một trace cụ thể bằng Explore hoặc data link; giải thích vì sao trace waterfall không phải series số để gán trục phải.
4. Nếu hệ thống có span metrics/TraceQL metrics tương thích, kiểm tra ngữ nghĩa và đơn vị trước khi đưa chúng vào Time series.

### Bảng nghiệm thu

| Mã | Tiêu chí đạt |
|---|---|
| **AC-01** | Giải thích đúng khoảng cách theo **chênh tuyệt đối** trên linear và **tỷ số** trên log |
| **AC-02** | Chỉ rõ giá trị 0/âm không có vị trí trên trục log thuần, phân biệt với *No data* |
| **AC-03** | Chứng minh được ít nhất một tình huống log scale có ích và một tình huống phải dùng linear |
| **AC-04** | Cấu hình và giải thích được traffic trục trái, error ratio trục phải hoặc có lý do chọn hai panel |
| **AC-05** | Không nhầm giao điểm hai đường với hai giá trị bằng nhau, không suy nhân quả từ đồng biến |
| **AC-06** | Dùng Inspect/Explore xác minh query, field types, đơn vị và giá trị gốc khi đổi trục |
| **AC-07** | Không stack các đại lượng khác đơn vị hoặc tự lấp dữ liệu thiếu thành 0 |
| **AC-08** | Sau Save/readback, dashboard giữ đúng axis overrides, units, labels; người xem mục tiêu đọc được |

## 13. Checklist trước khi bàn giao biểu đồ

- [ ] Đã nêu **câu hỏi vận hành** mà cấu hình trục giải quyết.
- [ ] Đã kiểm tra **giá trị gốc, đơn vị, time range, interval và các labels** trong Explore.
- [ ] Nếu dùng **logarithmic**, các giá trị quan trọng phải dương; đã kiểm thử 0, âm và null.
- [ ] Đã giải thích **trục logarithm** ngay trong tiêu đề/mô tả hoặc nhãn phù hợp.
- [ ] Không dùng phép `log()` hoặc `clamp_min()` chỉ để che dữ liệu 0/thiếu mà không có quy tắc đã thống nhất.
- [ ] Nếu dùng **hai trục Y**, mỗi trục có đơn vị, label và series dễ phân biệt.
- [ ] Đã thử **hai panel xếp dọc** và chọn cấu hình dễ đọc hơn cho người sử dụng.
- [ ] Đã kiểm tra **min/max, thresholds, tooltip, legend, null handling** để không tạo cảm giác tương quan giả.
- [ ] Không **stack** các metric không cộng được hoặc khác đơn vị.
- [ ] Đã thử trên **điểm bình thường, đỉnh, giá trị 0 và khoảng thiếu dữ liệu**.
- [ ] Đã kiểm tra **Loki log metric** và **Tempo traces** có đúng kiểu dữ liệu nếu dùng chung dashboard.
- [ ] Đã lưu, tải lại, xác minh **overrides và quyền xem**, đưa thay đổi vào provisioning/version control nếu quy trình yêu cầu.

## 14. Câu hỏi tự kiểm tra

1. Vì sao 1 → 10 và 100 → 1.000 chiếm khoảng cách bằng nhau trên trục log₁₀?
2. Trục log giúp thấy những điều gì mà trục tuyến tính có thể che khi các series lệch nhau nhiều bậc độ lớn?
3. Trong một biểu đồ tỷ lệ lỗi có số 0%, vì sao log scale thường là lựa chọn rủi ro?
4. Khác nhau giữa đổi **axis scale** và áp dụng `log10()` trong query là gì?
5. Thêm một epsilon nhỏ vào mọi số 0 có thể làm sai nhận định nào?
6. Khi đặt req/s và % trên cùng Time series, cần làm gì để người dùng không nhầm lẫn trục?
7. Hai đường giao nhau trên biểu đồ hai trục có chứng minh các đại lượng bằng nhau không?
8. Vì sao không nên stack latency p95 với số requests/s?
9. Nếu muốn đọc traffic và error ratio tại thời điểm có sự cố, khi nào hai panel tuyến tính có lợi hơn một panel hai trục?
10. Vì sao `$__rate_interval`, time range và step phải được giữ tương đương khi so hình dạng đường?
11. Một truy vấn LogQL trả log lines có thể đặt trực tiếp lên trục Y số không? Cần kiểu query nào nếu muốn vẽ log/s?
12. Vì sao một Tempo trace không tự động trở thành chuỗi p95 latency của toàn dịch vụ?
13. Khi dashboard được provision từ Git, vì sao cần kiểm tra axis overrides sau triển khai?
14. Nếu log scale khiến đường “hết lỗi” biến mất, bạn sẽ kiểm chứng tình trạng thực bằng công cụ nào?

## Ghi nhớ

**Trục tuyến tính thích hợp khi cần đọc mức chênh tuyệt đối; trục logarithm thích hợp khi cần so tỷ lệ trên nhiều bậc độ lớn và dữ liệu quan trọng dương.** Hai trục Y có thể giúp đối chiếu thời điểm biến động của hai đại lượng khác đơn vị, nhưng cũng dễ tạo tương quan thị giác sai. Trong phần lớn dashboard vận hành, **một trục rõ ràng cho mỗi đại lượng** hoặc hai panel dùng chung time range là lựa chọn dễ kiểm chứng.

Mọi quyết định dùng log scale hay nhiều trục phải có **lý do gắn với câu hỏi người dùng**, nhãn/đơn vị minh bạch và bằng chứng kiểm tra trong **Explore, Query inspector và Inspect → Data**. Mục tiêu cuối cùng là để dashboard hỗ trợ điều tra hệ thống chính xác, thay vì chỉ làm các đường biểu diễn trông nổi bật.
