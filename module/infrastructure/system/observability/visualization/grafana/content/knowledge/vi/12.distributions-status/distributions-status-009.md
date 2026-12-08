# Xử lý trạng thái null, không xác định và khoảng gián đoạn

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt **giá trị 0**, **null**, **NaN**, **không có series**, **No data** và **khoảng gián đoạn (gap)** trong kết quả truy vấn và trên các panel Grafana.
- Giải thích vì sao **không quan sát được trạng thái** khác với **quan sát được trạng thái lỗi**, đặc biệt với metrics `up` của Prometheus.
- Chọn cách hiển thị gap, nối giá trị null và ánh xạ nhãn trạng thái trong **State timeline**, **Status history**, **Time series**, **Stat** và **Table** khi phù hợp.
- Sử dụng PromQL để kiểm tra việc thu thập dữ liệu, mức độ đầy đủ mẫu và sự vắng mặt của một tập tín hiệu đã biết.
- Tránh các phép điền 0 hoặc giữ giá trị cũ làm dashboard đưa ra kết luận sai; phân biệt giá trị không xác định với tình huống lỗi trong Loki và Tempo.
- Thiết kế kiểm chứng và xử lý **No Data / Error** cho dashboard và alerting nhằm phục vụ điều tra sự cố hệ thống.

## 1. Khi không có dữ liệu, điều gì thực sự đã xảy ra?

Trong hệ thống quan sát, Grafana hiển thị metrics, logs và traces từ Prometheus, Loki, Tempo hoặc nguồn tương thích. Mỗi loại tín hiệu có độ hạt, giới hạn lưu trữ và cơ chế thu thập riêng. Vì vậy, biểu đồ không có dữ liệu không tự trả lời câu hỏi **dịch vụ đang hoạt động tốt hay gặp sự cố**.

Giả sử một panel theo dõi tình trạng scrape của dịch vụ checkout:

| Thời điểm | Giá trị thô quan sát được | Điều được phép kết luận |
| --- | --- | --- |
| 14:00 | `up = 1` | Prometheus scrape target thành công tại lần kiểm tra liên quan |
| 14:02 | `up = 0` | Một lần scrape target thất bại |
| 14:04 | Không có mẫu phù hợp | Chưa biết trạng thái scrape ở thời điểm này từ kết quả đang xét |
| 14:06 | `up = 1` | Scrape đã thành công trở lại trong dữ liệu được quan sát |

Nếu nối liền hai đoạn màu xanh qua 14:04 và ẩn toàn bộ khoảng thiếu mẫu, người xem có thể tưởng rằng hệ thống đã được đo liên tục. Ngược lại, nếu **tự thay null bằng 0**, người xem có thể tưởng Prometheus đã quan sát một lần scrape thất bại, trong khi thực tế không có bằng chứng như vậy.

**Nguyên tắc quan trọng nhất:** Một giá trị **không xác định** là thông tin về **giới hạn quan sát**, không phải một trạng thái sức khỏe được đo. Thiết kế panel phải giữ được sự phân biệt ấy.

## 2. Từ vựng để không nhầm giữa các trạng thái

| Hiện tượng | Ý nghĩa ở lớp dữ liệu | Ví dụ | Không được tự suy ra |
| --- | --- | --- | --- |
| **Giá trị 0** | Có giá trị số bằng 0, với ngữ nghĩa do metric định nghĩa | `up = 0` | Mọi metric bằng 0 đều là Down |
| **Giá trị 1** | Có giá trị số bằng 1 | `up = 1` | Ứng dụng chắc chắn phục vụ nghiệp vụ bình thường |
| **Null** | Một trường/điểm có mặt nhưng không chứa giá trị hữu ích | Một ô Table là null | Đây chắc chắn là lỗi ứng dụng |
| **NaN** | Kết quả số không xác định theo ngữ nghĩa tính toán | Một phép toán tạo giá trị NaN | Mọi NaN đều do exporter hỏng |
| **+Inf / -Inf** | Giá trị vô cực có thể xuất hiện trong tính toán/đầu vào | Kết quả phép chia đặc biệt | Đây là 0 hoặc null |
| **Series vắng mặt** | Query không trả series với bộ nhãn mong đợi | Không còn `up{instance="api-2"}` | Giá trị của target ấy bằng 0 |
| **No data** | Panel hoặc truy vấn không nhận được dữ liệu có thể hiển thị theo ngữ cảnh | Khung thời gian không có kết quả | Hệ thống khỏe mạnh hoặc hỏng |
| **Gap** | Có một khoảng thời gian không có giá trị có thể vẽ hoặc có sự gián đoạn hiển thị | Đường Time series bị đứt | Dịch vụ đã ngừng hoạt động chính xác suốt khoảng đó |
| **Query error** | Truy vấn không chạy thành công hoặc backend trả lỗi | HTTP 403, timeout, cú pháp sai | Kết quả tương đương No data bình thường |

**Null và No data khác nhau.** Một Table có ba hàng nhưng một ô null là tình huống khác với một query trả **0 hàng**. Một Special value mapping cho null có thể áp dụng với trường null đã tồn tại; nó **không tự tạo hàng hoặc time series** khi backend không trả dữ liệu.

**Gap và null cũng khác nhau.** Một đường đứt trên biểu đồ có thể xuất phát từ null trong data frame, sự vắng mặt của mẫu trong response, kết quả bị lọc, cấu hình vẽ hoặc giới hạn thời gian. Cần xem request/response để xác định nguyên nhân.

### 2.1. Ba lớp cần tách bạch

~~~mermaid
flowchart TD
    A["Ứng dụng và collector xuất dữ liệu?"] --> B["Backend lưu được mẫu, log, trace?"]
    B --> C["Truy vấn đúng nguồn, nhãn và khoảng thời gian?"]
    C --> D["Grafana nhận data frame nào?"]
    D --> E["Panel xử lý null, gap, value mapping"]
    E --> F["Người trực nhìn thấy trạng thái"]
    F --> G["Kiểm chứng bằng Explore và tín hiệu khác"]
~~~

Một ô xám trên State timeline có thể là **kết quả trình bày** ở lớp E, không phải một trạng thái “UNKNOWN” được ứng dụng cố tình xuất ở lớp A. Muốn kết luận, cần lần về lớp dữ liệu ban đầu.

## 3. Chọn mô hình trạng thái trước khi chọn màu

Giả sử một ứng dụng có metric `checkout_dependency_state` được tài liệu hóa:

| Mã số do ứng dụng xuất | Trạng thái nghiệp vụ |
| --- | --- |
| `0` | Bình thường |
| `1` | Suy giảm |
| `2` | Gián đoạn |

Ở đây, 0 là **Bình thường**, khác với `up = 0` của Prometheus là **Scrape thất bại**. Vì thế, không được sao chép một Value mapping giữa hai metric chỉ vì cùng dùng số nguyên 0/1/2.

Đề xuất mô hình hiển thị cho metric nghiệp vụ:

| Dữ liệu đầu vào | Nhãn người trực nhìn thấy | Ý nghĩa |
| --- | --- | --- |
| 0 | Bình thường | Trạng thái đã được ứng dụng báo |
| 1 | Suy giảm | Trạng thái đã được ứng dụng báo |
| 2 | Gián đoạn | Trạng thái đã được ứng dụng báo |
| Null | Không xác định | Có điểm/field null nhưng không có giá trị trạng thái hợp lệ |
| Không có series | Thiếu dữ liệu | Chưa có bằng chứng quan sát cho đối tượng |
| Query error | Không truy vấn được | Cần điều tra data source, quyền, network hoặc backend |

Tên nhãn có thể giống ở hai hàng cuối, nhưng **nguyên nhân và hướng xử lý không giống nhau**. Không gán tất cả thành “Gián đoạn” hoặc tất cả thành “Bình thường”.

### 3.1. UNKNOWN có thể là trạng thái thật hoặc do quan sát thất bại

Một ứng dụng có thể chủ động xuất mã `3 = UNKNOWN` khi không thể xác định trạng thái dependency. Trong trường hợp đó, `3` là **giá trị có thật** và Value mapping có thể đổi nó thành “Không xác định do ứng dụng báo”.

Trái lại, nếu ứng dụng ngừng gửi metric, dashboard không nhận được `3`; đó là **sự vắng mặt của dữ liệu**. Không nên hiển thị hai trường hợp bằng cùng một thông điệp nếu đội vận hành cần biết trách nhiệm điều tra khác nhau.

### 3.2. Thể hiện tính không chắc chắn một cách có trách nhiệm

Đề xuất:

- **Có trạng thái đã đo:** hiển thị nhãn có ý nghĩa và màu quy ước.
- **Thiếu dữ liệu:** dùng màu trung tính hoặc đánh dấu “Chưa xác minh”, “Mất telemetry”, tùy bằng chứng.
- **Query lỗi:** hiển thị lỗi truy vấn hoặc chỉ báo chất lượng quan sát, không coi đó là trạng thái ứng dụng.
- **Giá trị ngoài quy ước:** hiện raw value hoặc “Mã trạng thái chưa nhận diện”, đồng thời ghi nhận cần cập nhật quy tắc.

Màu xanh không được xuất hiện chỉ vì một giá trị null bị ép thành 0 trong metric mà 0 mang nghĩa “Bình thường”.

## 4. State timeline và Status history: trạng thái theo thời gian

Hai visualization này đặc biệt hữu ích khi cần biết **một đối tượng ở trạng thái nào trong từng đoạn thời gian**. Ví dụ:

- Một hàng cho `dependency="payment"`, một hàng cho `dependency="inventory"`.
- Màu biểu thị các trạng thái bình thường, suy giảm, gián đoạn hoặc không xác định.
- Trục ngang cho biết thời điểm quan sát.

### 4.1. State timeline: nhấn mạnh các đoạn trạng thái

State timeline thường có thể biểu diễn các trạng thái liên tiếp thành những đoạn màu. Một số phiên bản hỗ trợ các tùy chọn như **Merge equal consecutive values**, **Show values**, **Row height** và cách xử lý null/đoạn nối.

Điểm cần hiểu: **một đoạn màu không tự chứng minh trạng thái được đo liên tục từng mili giây**. Hình thức đoạn thường được suy ra từ những giá trị ở các thời điểm lấy mẫu hoặc cấu trúc khoảng mà query trả về. Độ hạt của dữ liệu và cách nối các điểm quyết định mức chính xác có thể khẳng định.

Ví dụ một chuỗi trạng thái nghiệp vụ:

~~~text
14:00  0  Bình thường
14:01  0  Bình thường
14:02  1  Suy giảm
14:03  1  Suy giảm
14:04  null  Không xác định
14:05  null  Không xác định
14:06  0  Bình thường
~~~

Một cách biểu diễn đúng về mặt ý nghĩa cần cho phép người trực thấy **đoạn thiếu dữ liệu ở 14:04–14:05**, không vẽ liền màu “Suy giảm” hoặc “Bình thường” qua đoạn ấy mà không ghi chú về việc suy diễn.

### 4.2. Status history: giữ dấu vết giá trị theo các mốc

Status history thường thích hợp khi muốn thấy **các ô/mẫu trạng thái theo trục thời gian** thay vì ưu tiên gộp thành đoạn kéo dài. Nếu cần kiểm tra một chuỗi đổi 0 → 1 → 0 và chỗ nào thiếu mẫu, cách biểu diễn theo các mốc có thể thuận tiện.

Tuy nhiên, không nên khẳng định Status history luôn hiển thị chính xác mọi lần scrape. Kết quả vẫn chịu ảnh hưởng **query step**, aggregation, retention, dữ liệu đầu ra và những tùy chọn của phiên bản Grafana.

### 4.3. Chọn giữa hai visualization

| Câu hỏi | Cách hiển thị nên cân nhắc | Điều phải kiểm chứng |
| --- | --- | --- |
| Dependency duy trì trạng thái degraded trong giai đoạn nào? | State timeline | Quy tắc nối, gộp và ý nghĩa thời lượng |
| Ở từng mốc lấy mẫu có trạng thái gì? | Status history | Độ hạt dữ liệu và gap |
| Có bao nhiêu lần chuyển trạng thái trong 1 giờ? | Query/logic đếm transition hoặc dữ liệu sự kiện | Các lần chuyển có được thu mẫu đầy đủ? |
| Sự cố xảy ra đúng thời điểm nào? | State timeline + Explore/logs/traces | Timezone, timestamp, sample interval |
| Tại sao một hàng trống hẳn? | Explore, kiểm tra label, query và permissions | Có series nào được trả về không? |

**Không suy số lần đổi trạng thái chỉ từ số đoạn màu** khi có thể có mất mẫu hoặc query quá thưa.

## 5. Connect null values: nối hay giữ khoảng trống?

Trong các visualization hỗ trợ, Grafana có thiết lập **Connect null values** hoặc tùy chọn xử lý null/gap tương đương. Đối với Time series, các lựa chọn quen thuộc gồm **Never**, **Always** và **Threshold**; khả năng cụ thể và vị trí menu có thể khác giữa phiên bản/visualization.

| Thiết lập | Cách hiểu thường gặp | Phù hợp khi | Rủi ro |
| --- | --- | --- | --- |
| **Never** | Không tự nối qua các khoảng null được nhận diện | Muốn người trực thấy rõ mất dữ liệu | Dữ liệu thưa nhưng hợp lệ có thể trông bị đứt |
| **Always** | Nối qua các giá trị null | Muốn làm đường xu hướng liên tục trong trường hợp đã hiểu gap | Che khoảng không chắc chắn hoặc thời gian mất thu thập |
| **Threshold** | Chỉ nối nếu gap thỏa một giới hạn thời gian cấu hình | Chấp nhận thiếu mẫu ngắn, nhưng không che mất dữ liệu dài | Cần chọn giới hạn theo scrape interval và mục tiêu điều tra |

Giả sử metric nhiệt độ được thu thập đều mỗi 15 giây và bị thiếu một mẫu duy nhất. Nối một gap ngắn có thể giúp đọc **xu hướng gần đúng**. Nhưng với **trạng thái Up/Down**, nối một khoảng không biết bằng màu xanh có thể khiến người xem tưởng tình trạng khỏe mạnh đã được xác minh xuyên suốt.

**Khuyến nghị:** Đối với panel về sức khỏe hoặc điều tra sự cố, hãy ưu tiên thể hiện rõ khoảng thiếu dữ liệu. Chỉ nối gap nếu có lý do kỹ thuật, giới hạn được tài liệu hóa và người dùng vẫn có cách biết dữ liệu từng bị vắng mặt.

### 5.1. Nối null không tạo ra mẫu thật

Tùy cách render, Grafana có thể nối các điểm nhìn thấy bằng đường thẳng hoặc các dải trạng thái; đó là thay đổi **hình ảnh**. Không tự suy ra backend đã đo được những giá trị nằm giữa hai điểm.

Nếu một query đã áp dụng phép nội suy hoặc điền giá trị trước khi tới panel, tùy chọn Connect null values có thể **không còn gap để nhìn thấy**. Khi đó cần xem lại truy vấn hoặc transformations, chứ không chỉ thay cài đặt visualization.

### 5.2. Merge equal consecutive values không đồng nghĩa điền dữ liệu thiếu

Tùy chọn gộp các trạng thái liên tiếp giống nhau làm State timeline gọn hơn. Nó không nên được dùng làm lý do để bỏ qua khoảng null. Kiểm tra riêng hai khía cạnh:

1. Các mẫu **đã biết** có cùng trạng thái có thể được gộp về mặt hiển thị.
2. Một khoảng **không có bằng chứng** không mặc nhiên mang trạng thái của mẫu trước hoặc mẫu sau.

Nếu cấu hình đang nối/gộp làm hai khía cạnh không còn phân biệt được, hãy điều chỉnh hoặc thêm một panel chất lượng telemetry.

### 5.3. Độ phân giải truy vấn quyết định gap có hiện hay không

Prometheus scrape mỗi 15 giây, trong khi Grafana có thể chọn query step 1 phút cho panel hẹp xem 24 giờ. Một gián đoạn 30 giây có thể không hiện rõ vì:

- Những thời điểm đánh giá của PromQL không trùng đúng vùng thiếu mẫu.
- Range function vẫn tính được từ các mẫu khác trong cửa sổ.
- Prometheus có quy tắc staleness/lookback khi đánh giá instant vector.
- Visualization giảm mật độ hiển thị hoặc nối các điểm.

Không khẳng định “không có gap” nghĩa là đã thu đủ mẫu. Muốn kiểm tra khoảng thiếu ngắn, phóng gần time range và xem **tần suất mẫu thật**.

## 6. Các tùy chọn Grafana khác có thể ảnh hưởng cách đọc trạng thái

### 6.1. Value mappings và Special values

Trong phần **Value mappings**, tùy phiên bản Grafana có các kiểu mapping như **Value**, **Range**, **Regex** và **Special**. Có thể dùng:

~~~text
0    -> "Bình thường"
1    -> "Suy giảm"
2    -> "Gián đoạn"
null -> "Không xác định"
~~~

Đây là cấu hình mẫu cho `checkout_dependency_state` theo ngữ nghĩa đã xác nhận. **Không dùng bảng này cho `up` của Prometheus**, vì `up=0` có nghĩa scrape thất bại.

Một **Special mapping cho Null** có thể đổi text/màu của giá trị null mà panel đang nhận. Nó **không tạo ra sample**, không biến một query hoàn toàn rỗng thành series có đủ nhãn và không xử lý mọi loại query error.

### 6.2. No value trong Standard options

Tùy visualization và phiên bản, **No value** là cách cấu hình text thay thế khi một field không có giá trị để hiển thị. Nó hữu ích cho Stat/Table, nhưng:

- Không tự chứng minh nguyên nhân thiếu dữ liệu.
- Không tự tạo một hàng tương ứng với target đã biến mất khỏi query.
- Không thay thế chính sách **No Data** cho alert rules.
- Không nên thay giá trị thiếu bằng text “OK” hoặc “Không có lỗi” nếu không có bằng chứng.

Hãy sử dụng “Chưa có dữ liệu”, “Không xác định” hoặc nhãn trung tính theo ngữ cảnh. Kiểm thử cả trường hợp **null trong một field** và **response không có series**.

### 6.3. Display mode và màu

State timeline, Status history, Table hay Stat có thể tô màu theo **value mapping**, **thresholds** hoặc **field overrides** nếu visualization hỗ trợ. Cần kiểm tra thứ tự áp dụng và hiệu quả trên phiên bản đang dùng.

Một panel tốt không chỉ dùng màu:

| Trạng thái | Nhãn đề xuất | Màu gợi ý |
| --- | --- | --- |
| Bình thường đã đo | Bình thường | Xanh |
| Suy giảm đã đo | Suy giảm | Vàng/cam |
| Gián đoạn đã đo | Gián đoạn | Đỏ |
| Chưa thể kết luận | Không xác định / Thiếu dữ liệu | Xám/trung tính |
| Truy vấn lỗi | Lỗi truy vấn dữ liệu | Dấu hiệu khác biệt, không ngụ ý lỗi ứng dụng |

**Màu không phải cơ chế cấp quyền hoặc cảnh báo.** Một ô đỏ không tự gửi alert; một ô xanh không bảo đảm ứng dụng đang phục vụ người dùng thành công.

## 7. Prometheus: phân biệt scrape thất bại và series biến mất

### 7.1. Metric up đo điều gì?

Truy vấn:

~~~promql
up{job="checkout"}
~~~

thường trả giá trị:

- **1:** lần scrape target liên quan thành công.
- **0:** lần scrape target liên quan thất bại nhưng target vẫn được theo dõi và Prometheus có mẫu phản ánh thất bại.
- **Không có series:** không có kết quả khớp tại thời điểm truy vấn; có thể do nhãn sai, target không còn được discovery, dữ liệu hết hạn, scope sai hoặc khoảng trống lớn.

Không xem “không có series” là **up=0**. Khi target bị loại khỏi service discovery, Prometheus có thể xử lý staleness; sau một thời gian, instant vector query không còn trả series ấy. Người trực cần có **danh sách target mong đợi** hoặc một nguồn inventory khác nếu muốn biết target nào biến mất.

### 7.2. Kiểm tra lịch sử 0/1 của target

~~~promql
up{job="checkout", instance="api-1:9090"}
~~~

Dùng **range query** trong Explore để xem chuỗi theo thời gian. Với State timeline/Status history, có thể áp dụng mapping:

~~~text
1 -> "Scrape thành công"
0 -> "Scrape thất bại"
null -> "Chưa có mẫu"
~~~

Khi vẽ trạng thái, cần kiểm tra query step và xử lý gap. Nếu panel hiện dải xanh xuyên qua khoảng thời gian target không còn báo cáo, hãy so truy vấn gốc, cách Grafana render và dữ liệu target.

### 7.3. Đếm số mẫu nhận được trong một cửa sổ

~~~promql
count_over_time(
  up{job="checkout", instance="api-1:9090"}[5m]
)
~~~

Hàm đếm **số mẫu up có mặt trong cửa sổ 5 phút**. Ví dụ scrape interval 15 giây, ta kỳ vọng gần khoảng 20 mẫu trong 5 phút khi thu thập đều, nhưng con số thực còn tùy biên cửa sổ, căn mốc, cấu hình và tình trạng backend.

**Giới hạn của phép thử:** `up=0` vẫn là một mẫu và vẫn được đếm. Vì thế `count_over_time` kiểm tra **sự hiện diện của mẫu**, không phải **số lần scrape thành công**. Một series có 20 mẫu đều bằng 0 có thể có count 20.

Để xem dấu hiệu có scrape thất bại trong cửa sổ:

~~~promql
min_over_time(
  up{job="checkout", instance="api-1:9090"}[5m]
)
~~~

Nếu cửa sổ có một mẫu 0, min bằng 0. Nếu chỉ có các mẫu 1, min bằng 1. Nếu **không có mẫu**, query có thể **không trả series**, không được tự suy ra giá trị 1.

### 7.4. Phát hiện sự vắng mặt của một tập metric

~~~promql
absent_over_time(
  up{job="checkout"}[5m]
)
~~~

Hàm này có thể trả một vector có giá trị 1 nếu **không có mẫu nào** khớp selector trong toàn bộ 5 phút; khi vẫn có mẫu khớp, nó trả vector rỗng. Đây là phép thử cho **toàn bộ selector**, không mặc định tạo một bản ghi 1 cho **từng instance bị mất** nếu các instance khác vẫn còn.

Ví dụ còn 9/10 instance thì `absent_over_time(up{job="checkout"}[5m])` không báo riêng instance thứ mười đã biến mất. Muốn kiểm tra từng instance mong đợi phải thiết kế theo inventory hoặc selector cụ thể với ngữ nghĩa rõ.

**Chú ý:** Không có mẫu trong 5 phút không đồng nghĩa dịch vụ đã downtime toàn bộ 5 phút; đây là thông tin về **khả năng quan sát** của selector.

### 7.5. Kiểm tra độ tươi của mẫu khi query còn dữ liệu

Trong tình huống thích hợp, có thể xem khoảng thời gian kể từ timestamp của mẫu gần nhất mà PromQL hiện nhìn thấy:

~~~promql
time() - timestamp(
  up{job="checkout"}
)
~~~

Kết quả, khi series có mặt, có đơn vị **giây**. Tuy nhiên, nếu series đã trở nên stale và biến mất khỏi instant query thì phép tính cũng **không trả dữ liệu**. Nó không phải cơ chế inventory và không thay thế kiểm tra trạng thái backend.

## 8. Vì sao PromQL có thể làm khoảng gián đoạn khó nhìn?

### 8.1. Range functions dùng một cửa sổ lịch sử

Giả sử mỗi 15 giây Prometheus nhận một mẫu. Một truy vấn:

~~~promql
avg_over_time(
  checkout_dependency_latency_seconds{dependency="payment"}[5m]
)
~~~

được đánh giá tại nhiều thời điểm. Mỗi điểm có thể tính từ **các mẫu còn nằm trong 5 phút trước đó**. Ngay cả khi thiếu vài mẫu ngắn, hàm vẫn có thể trả giá trị trung bình vì vẫn còn các mẫu khác trong cửa sổ.

Điều này **không có nghĩa phần thiếu mẫu đã được giải quyết**. Nếu cần giám sát chất lượng telemetry, nên theo dõi số lượng mẫu hoặc độ trễ ingest riêng, không chỉ nhìn chuỗi đã được làm mượt.

### 8.2. Cẩn trọng khi dùng or vector(0)

Một kỹ thuật dễ gây hiểu nhầm là:

~~~promql
some_metric{service="checkout"} or vector(0)
~~~

Biểu thức có thể đưa thêm **một series hằng số 0** khi không có kết quả tương ứng theo logic `or`, nhưng đó **không phải bản ghi số 0 thực sự của target đã mất**. Hơn nữa, hằng `vector(0)` không tự mang đầy đủ labels của mọi instance/route mà ta muốn giám sát.

Nếu 0 trong metric được hiểu là “khỏe mạnh”, phép điền 0 có thể che hoàn toàn mất telemetry. Ngay cả khi 0 được hiểu là “lỗi”, kỹ thuật này vẫn đánh đồng **không quan sát được** với **đã quan sát thất bại**.

Chỉ dùng phép điền/khôi phục số 0 khi định nghĩa nghiệp vụ cho phép và đã kiểm chứng tập đối tượng kỳ vọng. Với dashboard sức khỏe, tốt hơn nên giữ một trạng thái **không xác định** hoặc hiển thị chỉ báo chất lượng dữ liệu riêng.

### 8.3. Null xuất hiện sau transformations

Ví dụ query A trả request count theo route, query B trả HTTP 5xx theo route. Trong Table, khi **Join by field** theo `route`, một route chỉ có ở A có thể nhận null ở cột B, tùy kiểu join.

Không thể mặc định:

~~~text
http_5xx_count = null -> 0 lỗi
~~~

vì null có thể đến từ **không có series 5xx**, lỗi ingestion, nhãn không khớp, time range khác, hoặc join sai khóa. Trước khi điền 0, phải xác nhận query định nghĩa trường hợp không có lỗi và bảo đảm các điều kiện về nguồn, labels, scope, thời gian đều phù hợp.

Nếu kết quả đưa vào State timeline đã có các khoảng bị lấp bởi transformation, việc bật/tắt Connect null values **không còn đủ** để khôi phục sự vắng mặt ban đầu.

## 9. Loki và Tempo: khi thiếu dữ liệu không đồng nghĩa thiếu sự cố

### 9.1. Loki: không có dòng log không chứng minh hệ thống khỏe

Trong Explore Loki, một truy vấn:

~~~logql
{service_name="checkout", environment="production"} |= "timeout"
~~~

có thể trả 0 dòng vì:

- Không có timeout thật trong khoảng.
- Ứng dụng không ghi log với nội dung đó.
- Log agent hoặc pipeline đang mất dữ liệu.
- Nhãn stream, environment hoặc tenant không khớp.
- Thời gian tìm kiếm nằm ngoài retention.
- Quyền đọc hoặc kết nối có vấn đề.

Nếu mục tiêu là **kiểm tra agent có đang ingest logs hay không**, hãy dùng **heartbeat log** hoặc tín hiệu kỹ thuật được phát ra đều và đã được xác nhận, thay vì đợi dòng lỗi `timeout` vốn không nhất thiết xuất hiện khi hệ thống khỏe.

Ví dụ LogQL đếm các dòng heartbeat trong 5 phút:

~~~logql
sum by (service_name) (
  count_over_time(
    {service_name="checkout", environment="production"} |= "HEARTBEAT" [5m]
  )
)
~~~

Kết quả phản ánh **số dòng log khớp** trong cửa sổ, không phải tần suất scrape và không thay thế kiểm tra tình trạng ứng dụng. Nếu query không trả series, hãy phân biệt với **một series có giá trị 0**. Heartbeat chỉ hữu ích nếu quy ước phát heartbeat thực sự tồn tại.

### 9.2. Tempo: trace không được ghi có thể là do sampling

Trong Explore với Tempo, người vận hành có thể tìm traces của checkout:

~~~traceql
{ resource.service.name = "checkout" }
~~~

Không thấy trace chưa chứng minh không có request hay không có sự cố. Những nguyên nhân thường gặp gồm **sampling**, thiếu propagation context, collector lỗi, tenant sai, không có trace trong time range, retention hoặc query không khớp resource attribute.

Nên kiểm tra bằng **trace ID đã biết được lưu**, nếu có, và đối chiếu logs/metrics tại cùng thời điểm. Với traces, dữ liệu là những đối tượng sự kiện/spans có timestamp; khái niệm “connect null values” của Time series **không áp dụng trực tiếp** cho một danh sách trace ID.

### 9.3. Đừng gộp ba loại “không tìm thấy” thành một

| Truy vấn | Kết quả rỗng có thể có nghĩa | Bằng chứng bổ sung cần có |
| --- | --- | --- |
| PromQL `up` | Series không được trả ở một thời điểm | Target inventory, scrape state, query và labels |
| LogQL tìm `timeout` | Không có log khớp từ khóa trong khoảng | Trạng thái ingest, log mẫu/heartbeat và scope |
| TraceQL tìm service | Không có trace được tìm thấy trong phạm vi | Sampling, trace ID đã biết, collector và tenant |

Điều tra đa tín hiệu không chỉ giúp tìm nguyên nhân sự cố ứng dụng, mà còn giúp phân biệt **sự cố thật** với **mất khả năng quan sát**.

## 10. Không có dữ liệu trên dashboard khác lỗi hoặc mất dữ liệu ở backend

Khi một panel chỉ hiển thị **No data**, hãy kiểm tra theo thứ tự:

1. **Nguồn đúng chưa?** Data source UID, plugin type, URL, organization, tenant và environment.
2. **Truy vấn thành công chưa?** Có lỗi 401/403, timeout, DNS, TLS hoặc cú pháp không?
3. **Có series nhưng null không?** Hay response hoàn toàn rỗng?
4. **Time range đúng chưa?** Dữ liệu có quá cũ, nằm ngoài retention hoặc lệch múi giờ?
5. **Có filter hoặc variable sai không?** Service, namespace, cluster, instance, route.
6. **Có transformations làm mất field/series không?** Join, Reduce, Filter fields, Regex rename.
7. **Visualization xử lý gap thế nào?** Connect null values, No value, value mappings và overrides.
8. **Chất lượng ingest thế nào?** Scrape interval, collector, log pipeline, trace sampling và remote write.

Một query có thể chạy thành công về mặt HTTP mà vẫn trả kết quả rỗng. Ngược lại, lỗi phân quyền là lỗi thực thi, không nên bị trình bày thành một dòng “0 lỗi”.

### 10.1. Query inspector và Explore

Khi cần tìm nguyên nhân, mở **Query inspector** của panel nếu phiên bản/plugin hỗ trợ. Đối chiếu request và response:

- Query sau khi nội suy variables và macros.
- From/to, query step, Min interval và cửa sổ range-vector.
- Tên labels/fields thật và số series trả về.
- Có null, NaN, điểm vắng mặt hay response hoàn toàn rỗng?
- Có lỗi backend hoặc giới hạn truy vấn không?

Mở cùng truy vấn trong Explore với **cùng data source UID, khung thời gian và bộ lọc**. Nếu hai biểu đồ khác nhau, kiểm tra transformations và cách render gap thay vì suy ra một nguồn dữ liệu tự mâu thuẫn.

### 10.2. Khoảng thời gian và độ phân giải

Khi dashboard xem **Last 7 days**, Grafana có thể chọn query step lớn hơn khi xem **Last 15 minutes**. Một khoảng mất mẫu ngắn có thể không hiện rõ trong biểu đồ thưa hoặc một hàm tính rolling average.

Với Prometheus, phân biệt:

- **Scrape interval:** tần suất Prometheus thu sample thực tế.
- **Query step:** khoảng cách giữa các thời điểm đánh giá range query.
- **Range-vector window:** độ dài khoảng mẫu mà hàm `rate`, `min_over_time`... xem ở mỗi điểm.
- **Refresh interval:** chu kỳ Grafana gửi lại query.

Điều chỉnh độ rộng panel/Max data points **không làm Prometheus scrape lại dữ liệu quá khứ ở độ hạt cao hơn**.

## 11. Cảnh báo khi mất dữ liệu: không dùng màu panel thay alert rule

Grafana Alerting có cơ chế xử lý những kết quả như **No Data** hoặc **Error** đối với các alert rules phù hợp; tên trạng thái, tùy chọn và cách routing cụ thể phụ thuộc phiên bản/cấu hình.

Khi thiết kế cảnh báo, phải phân biệt:

| Tình huống | Ví dụ | Hướng thiết kế |
| --- | --- | --- |
| **Sự cố đã đo** | `up = 0` hoặc tỷ lệ lỗi vượt ngưỡng có mẫu hợp lệ | Alert trên điều kiện sức khỏe/SLO cụ thể |
| **Thiếu telemetry** | Không có mẫu từ một target được kỳ vọng | Alert độc lập cho khả năng quan sát, inventory hoặc phép kiểm tra absence |
| **Lỗi thực thi truy vấn** | Backend timeout, credential hết hạn | Chính sách lỗi alert rule và giám sát data source |
| **Không có request hợp lệ** | Mẫu số tỷ lệ lỗi bằng 0 | Xử lý theo định nghĩa SLI, tránh mặc định đánh giá healthy |
| **Lỗi thu thập logs/traces** | Không có heartbeat hoặc exporter không gửi | Kiểm tra pipeline và chỉ báo ingest/collector |

**Value mapping null → “Không xác định” trên Stat** là cấu hình giao diện. Nó **không tự biến thành alert rule** và không chứng minh rằng cơ chế alert sẽ thông báo khi mất telemetry.

### 11.1. Tránh cảnh báo sai vì không có dữ liệu theo dự kiến

Một batch job chỉ chạy ban đêm có thể không phát metric hoạt động mỗi phút. Nếu cấu hình alert “absent 5m = lỗi ứng dụng” mà không xét lịch chạy và loại metric, sẽ có nhiều báo động giả.

Ngược lại, nếu một target có trách nhiệm phát heartbeat đều mỗi 15 giây, không có mẫu trong 5 phút là bằng chứng đáng lưu ý về **khoảng trống quan sát**, dù chưa xác định nguyên nhân ứng dụng hay pipeline.

Hãy xác định rõ **tần suất kỳ vọng**, **cửa sổ kiểm tra**, **đối tượng mong đợi** và **hành động khi không có dữ liệu**.

## 12. Tình huống điều tra: một dependency mất dữ liệu giữa sự cố

**Bối cảnh minh họa:** Một dashboard production có State timeline cho ba dependency của checkout. Ở 14:00, payment và inventory đều bình thường; sau một lần deploy, trạng thái payment xuất hiện gap.

| Thời điểm | payment | inventory | Ghi chú |
| --- | --- | --- | --- |
| 14:00 | 0 – Bình thường | 0 – Bình thường | Dữ liệu trạng thái có mặt |
| 14:03 | 1 – Suy giảm | 0 – Bình thường | Metric payment báo suy giảm |
| 14:05 | Không có mẫu | 0 – Bình thường | Khoảng thiếu dữ liệu payment |
| 14:07 | Không có mẫu | 0 – Bình thường | Chưa xác định trạng thái payment |
| 14:09 | 2 – Gián đoạn | 0 – Bình thường | Metric payment báo gián đoạn |
| 14:12 | 0 – Bình thường | 0 – Bình thường | Có mẫu báo phục hồi |

Đây là dữ liệu học tập **giả định**, không phải chứng cứ của một sự cố thật.

### Bước 1 — Giữ khoảng không xác định

Nếu panel đã nối màu “Suy giảm” từ 14:03 đến 14:09, hãy kiểm tra Connect null values, Merge equal consecutive values và query đầu ra. Điều quan trọng là làm rõ **14:05–14:07 chưa có thông tin trạng thái payment**, không suy đoán nó vẫn degraded hay đã healthy.

### Bước 2 — Kiểm tra metric gốc

Trong Explore Prometheus, tìm chuỗi:

~~~promql
checkout_dependency_state{
  dependency="payment",
  environment="production"
}
~~~

Xem nhãn target/instance, timestamp của các mẫu, có series hay không, và các phép tính/truy vấn đang làm mất điểm. Nếu ứng dụng xuất metric qua Prometheus scrape, có thể kiểm tra `up` của target liên quan để phân biệt scrape thất bại với series bị lọc mất.

### Bước 3 — Kiểm tra lỗi liên quan

Truy vấn HTTP 5xx/s và p95 latency của checkout trong cùng khoảng. Nếu metrics nghiệp vụ tiếp tục phát trong khi riêng state metric mất, có thể do instrumentation hoặc tên metric thay đổi; cần có thêm bằng chứng để khẳng định.

### Bước 4 — Mở logs và traces

Trong Loki, tra logs quanh thời điểm deploy và các lỗi dependency payment. Nếu có trace ID liên quan, mở Tempo để xem spans payment bị lỗi/chậm. Nếu không thấy trace, xem lại sampling, collector, tenant và khả năng ingest trước khi suy ra ứng dụng không có vấn đề.

### Bước 5 — Kết luận theo bằng chứng

Một kết luận phù hợp là: **“Metric trạng thái payment ghi nhận suy giảm lúc 14:03, thiếu dữ liệu trong một khoảng giữa đó và 14:09, rồi ghi nhận gián đoạn lúc 14:09; cần kiểm tra pipeline và logs để xác định giai đoạn không quan sát được.”**

Không nên viết: **“Payment gián đoạn liên tục từ 14:03 đến 14:09”** nếu những mẫu còn thiếu không chứng minh điều đó.

## 13. Các lỗi thường gặp và cách xử lý

| Sai lầm | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Map null thành “Healthy” | Che mất dữ liệu | Giữ nhãn trung tính và kiểm tra ingest |
| Xem `up=0` giống target biến mất | Mất phân biệt scrape failure và absence | Kiểm tra instant/range query và target inventory |
| Bật Connect null values Always trên trạng thái sức khỏe | Vẽ liên tục qua khoảng không chắc chắn | Dùng Never/Threshold có kiểm soát, xem dữ liệu gốc |
| Gộp trạng thái giống nhau mà không kiểm tra gap | Kéo dài trạng thái sai theo cảm giác thị giác | Thử với dữ liệu null có chủ ý |
| Dùng `or vector(0)` để biến mọi vắng dữ liệu thành 0 | Sai ngữ nghĩa và có thể mất labels | Thiết kế absence riêng, kiểm tra zero-filling |
| Chỉ dùng Special Null mapping để xử lý response rỗng | Panel vẫn No data hoặc mất toàn bộ hàng | Phân biệt null field và absent series |
| Xem `count_over_time` thấp là lỗi ứng dụng | Có thể do ít mẫu hoặc ingestion | So scrape interval, `up`, lỗi collector |
| Xem min của `up` trả 1 là mọi thời điểm đều khỏe | Không xét mẫu bị mất trong cửa sổ | Kiểm tra số mẫu và gap riêng |
| Nối đường Time series sau khi dùng transformation fill | Không thấy mất mẫu ở nguồn | Xem dữ liệu trước transformation |
| Gọi một khoảng trống log là “không có lỗi” | Logging có thể ngừng hoặc bộ lọc sai | Kiểm tra heartbeat/ingest và time range |
| Không thấy trace rồi kết luận request không tồn tại | Sampling có thể bỏ trace | So metrics/logs, thử trace ID đã biết |
| Xem No Data trong alert giống trạng thái OK | Bỏ lỡ mất telemetry | Xác định chính sách No Data/Error theo loại tín hiệu |
| Không đối chiếu UID và tenant | Đọc nhầm staging hoặc phạm vi không được cấp | Kiểm tra data source, environment, quyền |
| Khung thời gian quá rộng, query step quá thưa | Gap ngắn biến mất khỏi màn hình | Phóng gần, xem mẫu thực |
| Dùng màu xám nhưng không có nhãn | Người trực không hiểu vì sao thiếu trạng thái | Thêm “Không xác định” và mô tả điều kiện |

## 14. Checklist cấu hình trước khi lưu dashboard

- [ ] Đã định nghĩa đúng ý nghĩa `0`, `1`, `2` và mã UNKNOWN của metric đang dùng.
- [ ] Có quy ước hiển thị **thiếu dữ liệu** khác **lỗi đã đo**.
- [ ] Đã kiểm tra trạng thái có null field, NaN, absent series và response hoàn toàn No data.
- [ ] Value mappings chỉ áp dụng cho fields phù hợp; không ghi đè ngữ nghĩa backend.
- [ ] Đã xem hành vi Connect null values, giới hạn Threshold và gộp trạng thái liên tiếp nếu có.
- [ ] Có thể đọc thời gian, nhãn service/dependency, environment và nguồn dữ liệu từ panel.
- [ ] Đã đối chiếu time range, query step, scrape interval và dữ liệu gốc trong Explore.
- [ ] Không tự điền 0 hoặc giữ last value khi chưa có định nghĩa dữ liệu rõ.
- [ ] Có cách nhận diện target/stream/traces vắng mặt độc lập với giá trị 0.
- [ ] Có đường drilldown tới Prometheus, Loki và Tempo nếu cần.
- [ ] Đã kiểm tra role của người trực, UID data source và tenant.
- [ ] Nếu cần cảnh báo, có alert rule/policy No Data/Error được cấu hình và kiểm thử riêng.
- [ ] Đã lưu dashboard, mở lại và thử với một khoảng thời gian thực sự có dữ liệu thiếu.

## 15. Bài thực hành có hướng dẫn

### Phần A — Phân biệt năm dạng trạng thái

Cho chuỗi quan sát giả định:

~~~text
14:00  state=0       (ứng dụng định nghĩa 0 = Healthy)
14:01  state=1       (ứng dụng định nghĩa 1 = Degraded)
14:02  state=null
14:03  không có series
14:04  query error
14:05  state=2       (ứng dụng định nghĩa 2 = Down)
~~~

1. Đặt tên trạng thái theo đúng ý nghĩa của các mã 0, 1 và 2.
2. Giải thích vì sao không thể dùng một Value mapping Null để tự sinh dòng ở 14:03.
3. Phân biệt 14:02, 14:03 và 14:04 về điều tra nguyên nhân.
4. Thiết kế màu, nhãn và đường mở Explore tương ứng.
5. Với State timeline, chọn cách xử lý Connect null values và giải thích vì sao.

**Gợi ý đối chiếu:** 14:02 có giá trị null, 14:03 query không trả series và 14:04 là lỗi thực thi. Cả ba đều thiếu bằng chứng cho trạng thái nghiệp vụ, nhưng nguyên nhân tiềm năng khác nhau; không ép thành Healthy hoặc Down.

### Phần B — Prometheus scrape và khoảng thiếu dữ liệu

Một target checkout được kỳ vọng scrape mỗi 15 giây. Viết và giải thích ba truy vấn:

~~~promql
up{job="checkout",instance="api-1:9090"}
~~~

~~~promql
count_over_time(up{job="checkout",instance="api-1:9090"}[5m])
~~~

~~~promql
min_over_time(up{job="checkout",instance="api-1:9090"}[5m])
~~~

Trả lời:

1. Truy vấn nào cho biết scrape thành công/thất bại tại các mốc?
2. Truy vấn nào đếm **mẫu có mặt** mà không phân biệt 0/1?
3. Truy vấn nào phát hiện có ít nhất một `up=0` trong cửa sổ, nếu có mẫu?
4. Nếu toàn bộ series biến mất, ba truy vấn có nhất thiết trả một số 0 không?
5. Vì sao cần inventory để biết một trong mười target kỳ vọng đã biến mất?

### Phần C — Cấu hình và kiểm tra trên Grafana

1. Tạo panel State timeline hoặc Status history cho một metric trạng thái có thật trong lab; nếu không có, thiết kế bằng dữ liệu mẫu và đánh dấu **NOT TESTED** cho thao tác chưa chạy.
2. Cấu hình Value mappings theo định nghĩa metric và nhãn riêng cho null khi hỗ trợ.
3. So cách hiển thị với Connect null values Never, Always và Threshold nếu phiên bản cho phép.
4. Thay time range từ 15 phút sang 24 giờ; ghi lại sự khác biệt về độ phân giải và khả năng nhìn thấy gap.
5. Dùng Query inspector xem query, labels, timestamps và response; phân biệt field null với không có series.
6. Thiết kế thêm một tín hiệu về chất lượng telemetry để không dựa vào trạng thái nghiệp vụ duy nhất.
7. Mở Loki/Tempo ở thời gian xảy ra gap nếu có dữ liệu và quyền phù hợp.

### Phần D — Alerting

Thiết kế sơ bộ hai điều kiện độc lập:

1. **Application degraded:** có giá trị trạng thái nghiệp vụ báo degraded/down trong phạm vi đã được xác định.
2. **Telemetry missing:** không còn dữ liệu theo tần suất kỳ vọng của một đối tượng hoặc bộ đối tượng được xác định.

Giải thích vì sao một quy tắc không thể tự thay thế quy tắc còn lại, và khi nào trạng thái No Data/Error của Grafana Alerting cần được xử lý riêng.

### Tiêu chí đánh giá

Người học đạt yêu cầu khi giải thích đúng các khác biệt **0 / null / absent / No data / query error**, xác nhận tác động của nối gap bằng dữ liệu thật, không dùng số 0 tự sinh để che mất mẫu, và có cách điều tra chất lượng telemetry trước khi kết luận về trạng thái dịch vụ.

## 16. Ghi nhớ

**Không quan sát được không có nghĩa là bình thường, cũng không tự động có nghĩa là gián đoạn.** Trong Grafana, null là một loại giá trị đầu vào, No data có thể là thiếu kết quả của cả query, còn gap là cách thiếu dữ liệu thể hiện trên trục thời gian. Prometheus `up=0` là bằng chứng scrape thất bại; series `up` biến mất là một tình huống khác. Logs không xuất hiện trong Loki và traces không tìm thấy trong Tempo cũng có nhiều nguyên nhân riêng.

Khi thiết kế State timeline, Status history hoặc Time series, hãy **giữ nguyên sự không chắc chắn**, cấu hình Value mappings và Connect null values theo ngữ nghĩa đã xác nhận, kiểm tra độ phân giải và so sánh với Explore. Nếu cần cảnh báo, hãy quản lý riêng **sức khỏe ứng dụng**, **sự hiện diện của telemetry** và **lỗi truy vấn**. Một dashboard đáng tin cậy phải thể hiện được cả điều hệ thống đã đo và điều hệ thống **chưa có bằng chứng để khẳng định**.
