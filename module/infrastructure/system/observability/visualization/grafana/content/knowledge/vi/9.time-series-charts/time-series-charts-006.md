# Hiển thị điểm, độ dày đường và vùng tô phù hợp

## 1. Mục tiêu: để biểu đồ Time series nói đúng điều dữ liệu có thể chứng minh

Trong chương **Biểu đồ thời gian** của module **OBSERVABILITY_VISUALIZATION_GRAFANA**, người học thiết kế các dashboard Grafana để truy vấn và trực quan hóa metrics, logs và traces từ Prometheus, Loki, Tempo hoặc nguồn tương thích. Bên cạnh việc chọn truy vấn đúng, cách hiển thị **điểm dữ liệu (points)**, **độ dày đường (line width)** và **vùng tô (fill opacity)** quyết định một tín hiệu quan sát có dễ đọc, dễ đối chiếu và ít gây hiểu nhầm hay không.

Ví dụ: một chuỗi độ trễ có 12 mẫu trong một giờ, trong đó chỉ một mẫu tăng lên 900 ms. Nếu đường kẻ quá dày và không làm lộ điểm mẫu, người đọc có thể tưởng đó là một “khoảng chậm kéo dài”. Ngược lại, khi hiển thị hàng trăm nghìn điểm với kích thước lớn, các điểm che nhau và biến biểu đồ thành mảng màu khó phân biệt. Vùng tô có thể giúp theo dõi một xu hướng đơn lẻ nhưng cũng có thể che khuất nhiều series hoặc tạo cảm giác sai về “khối lượng”.

Bài học này tập trung vào các tùy chọn hiển thị trong **Time series visualization** của Grafana. Sau khi học, bạn có thể:

1. Phân biệt **giá trị thực được lấy mẫu** với **đường và diện tích được vẽ giữa các mẫu**.
2. Chọn `Show points` và `Point size` dựa trên độ thưa/dày, tần suất lấy mẫu và mục tiêu tìm bất thường.
3. Chọn `Line width` phù hợp cho một hoặc nhiều series, giữ được nét nổi bật mà không che mất chi tiết.
4. Sử dụng `Fill opacity` và stacking có ý thức, không đánh đồng diện tích tô với lượng dữ liệu thực.
5. Kiểm tra ảnh hưởng của `Connect null values`, interpolation, step, unit, time range, transformations và field overrides lên kết luận.
6. Thực hiện so sánh A/B có kiểm soát trên cùng một truy vấn, ghi lại cấu hình panel và lý do chọn kiểu hiển thị.

**Phạm vi:** bài sử dụng tên các tùy chọn phổ biến của Grafana Time series. Tên menu, vị trí điều khiển, mặc định và thuộc tính JSON có thể thay đổi theo **phiên bản Grafana, data source plugin và loại panel**. Không mặc định mọi phiên bản đều cung cấp tất cả tùy chọn ở cùng vị trí.

## 2. Một Time series gồm những gì?

Giả sử Prometheus trả chuỗi số request trên giây của dịch vụ `checkout`:

| Time (UTC) | `request_rate` (requests/s) |
| --- | ---: |
| 10:00:00 | 24 |
| 10:00:15 | 25 |
| 10:00:30 | 26 |
| 10:00:45 | 61 |
| 10:01:00 | 27 |
| 10:01:15 | 25 |

Trong một panel Time series, những thứ cần phân biệt là:

- **Điểm mẫu:** các cặp `(Time, Value)` trả về trong data frame. Chúng có timestamp và giá trị cụ thể.
- **Đường vẽ:** các đoạn hoặc đường cong tạo ra bởi chế độ nội suy/kiểu nét để nối các điểm; đường nằm giữa các mốc không nhất thiết là giá trị đo thật.
- **Vùng tô:** màu nằm dưới đường hoặc giữa các giới hạn theo quy tắc vẽ; không tạo thêm bản ghi và không tự thể hiện độ tin cậy thống kê.
- **Trục X:** thời gian, chịu ảnh hưởng của time range, timezone và cách timestamp được diễn giải.
- **Trục Y:** giá trị và unit (`requests/s`, `ms`, `%`, `bytes`...), min/max, scale và axis placement.
- **Series:** tập điểm có cùng danh tính nhãn/trường, ví dụ một service, một pod hoặc một phân vị độ trễ.

~~~text
Value
 65 |                  ●                 <- mẫu tại 10:00:45, giá trị 61
 55 |                /   \
 45 |              /       \
 35 |            /           \
 25 | ●----●----●              ●----●
    +----------------------------------> Time
      :00  :15  :30   :45  :01  :01:15

Dấu ●: mẫu đo có timestamp.
Nét /, \ và ─: đường trực quan hóa do panel vẽ.
~~~

Đồ thị này chỉ minh họa hình dạng. Nếu không có mẫu ở `10:00:38`, ta **không biết chính xác** giá trị tại thời điểm đó chỉ từ đường thẳng do panel nối. Việc tô vùng dưới đường cũng không bổ sung thông tin thời gian hoặc độ chính xác.

### 2.1. Đúng schema và query trước khi chỉnh thẩm mỹ

Một Time series cần có trường thời gian đúng kiểu và một hoặc nhiều trường giá trị số. Đối với Prometheus, mỗi series có nhãn (labels) và các samples với timestamp; đối với nguồn SQL/CSV, phải xác nhận trường Time được parse đúng và sắp xếp phù hợp.

~~~mermaid
flowchart LR
  A[Backend: metrics/log-derived data] --> B[Query + time range + step]
  B --> C[Data frame: Time / Value / Labels]
  C --> D[Expressions và transformations]
  D --> E[Time series renderer]
  E --> F[Points + Lines + Fill + Legend]
~~~

**Trang trí không sửa được dữ liệu sai.** Nếu `rate()` thiếu mẫu, một log không có timestamp, một series bị lọc mất bởi transformation hoặc counter bị đọc như gauge, thay line width hay fill opacity chỉ làm vấn đề khó phát hiện hơn.

## 3. Ba tùy chọn trọng tâm và vai trò riêng

| Điều khiển | Tác động trực tiếp | Trường hợp hữu ích | Nguy cơ khi chọn sai |
| --- | --- | --- | --- |
| **Show points** | Có hiển thị ký hiệu tại từng điểm mẫu hay không | Nhấn mạnh các mẫu thưa, quan sát outlier, phân biệt “có đo” và “đường được vẽ” | Mật độ điểm lớn làm rối, che các đường khác |
| **Point size** | Kích thước ký hiệu điểm được vẽ | Làm điểm hiếm/quan trọng dễ thấy | Điểm quá lớn khiến một mẫu trông như một khoảng kéo dài |
| **Line width** | Độ dày nét nối các điểm | Theo dõi xu hướng, phân biệt đường chính với đường tham chiếu | Nét quá dày che spike nhỏ, nhiều series đè nhau |
| **Fill opacity** | Độ đậm của vùng màu tô dưới/giữa đường | Làm rõ một vùng xu hướng, số lượng/phần đóng góp khi có quy tắc stacking phù hợp | Che series khác, gây cảm giác có thêm dữ liệu hoặc ý nghĩa diện tích |
| **Connect null values** | Có nối qua các chỗ `null`/thiếu điểm hay không | Chỉ khi ý nghĩa dữ liệu cho phép nối các đoạn | Che mất downtime, mất scrape hoặc khoảng đo bị thiếu |
| **Line interpolation** | Hình dạng đường giữa các điểm | Linear cho xu hướng mẫu, Step cho trạng thái đổi theo nấc | Smooth tạo đường cong không có trong mẫu; Step sai ngữ nghĩa |

Ba điều khiển đầu và fill opacity thường nằm trong phần kiểu đồ thị của **Time series visualization editor**. Khi gặp tên gọi khác nhau, hãy tìm các tùy chọn tương đương về **Draw style**, **Show points**, **Line width**, **Point size** và **Fill opacity**.

### 3.1. Đừng nhầm độ nổi bật trực quan với độ quan trọng nghiệp vụ

Một đường dày và có vùng tô đậm thường **thu hút mắt hơn**, nhưng không chứng minh rằng nó quan trọng hơn hay có độ tin cậy cao hơn một đường mảnh. Nếu cần biểu đạt ý nghĩa “mức cảnh báo”, nên sử dụng **threshold, annotation, tên series, tooltip và mô tả panel**, rồi mới điều chỉnh kiểu vẽ để hỗ trợ.

## 4. Show points: Auto, Always và Never

Tùy phiên bản, Time series thường có ba chế độ:

| Chế độ | Ý nghĩa | Nên ưu tiên khi |
| --- | --- | --- |
| **Auto** | Grafana quyết định cách hiển thị điểm theo mật độ/bối cảnh vẽ | Dashboard tổng quan với dữ liệu tương đối đều, muốn giảm nhiễu mà vẫn thấy mẫu khi phù hợp |
| **Always** | Cố gắng hiển thị điểm mẫu ở mọi vị trí dữ liệu được vẽ | Dữ liệu thưa, cần kiểm tra từng sample hoặc làm rõ giá trị cực trị |
| **Never** | Không vẽ ký hiệu điểm; vẫn có thể vẽ đường | Dữ liệu dày, nhiều series, ưu tiên đường xu hướng rõ ràng |

**Auto không phải cam kết về quy tắc số lượng điểm cố định** giữa các phiên bản hoặc kích thước panel. Khi điều tra một outlier, kiểm tra trong Inspector/tooltip rằng sample thực sự tồn tại; đừng phụ thuộc duy nhất vào biểu tượng mà Auto quyết định vẽ.

### 4.1. Khi nào Always giúp nhận ra vấn đề?

Giả sử đo mức dùng bộ nhớ đúng mỗi 10 phút:

~~~text
10:00  50%
10:10  51%
10:20  53%
10:30  92%  <- một sample bất thường
10:40  54%
10:50  52%
~~~

Đặt **Show points = Always**, point size vừa đủ để nhìn thấy sáu sample. Người xem dễ nhận ra `92%` chỉ là **một điểm đã được đo**; đường trước/sau không chứng minh mức dùng bộ nhớ tăng dần một cách trơn tru tới 92%.

Nếu dữ liệu vốn được thu thập mỗi 5 giây trong một dashboard 24 giờ, **Always** có thể sinh rất nhiều biểu tượng chồng nhau. Khi đó dùng **Never** hoặc **Auto**, giữ tooltip để xem từng sample khi drilldown.

### 4.2. Khi nào Never là lựa chọn tốt?

Đối với số lượng request trên mỗi giây từ hàng chục service, số điểm và đường có thể dày đặc. Khi đó:

- `Show points = Never`.
- Dùng line width vừa phải, tránh tô kín vùng dưới mọi đường.
- Giới hạn số series hoặc tách theo service/namespace.
- Dùng legend và tooltip để xác định đường đang quan tâm.
- Drilldown sang Explore để xem một series ở thời gian hẹp hơn khi cần xác minh mẫu gốc.

**Never không xóa sample trong data frame.** Nó chỉ ẩn ký hiệu điểm tại vị trí sample; các giá trị vẫn có thể truy vấn và đọc bằng Query Inspector/tooltip theo khả năng của panel.

## 5. Point size: cỡ điểm phản ánh khả năng đọc, không phải giá trị

`Point size` điều chỉnh kích thước hình tròn/dấu điểm khi chế độ hiển thị điểm có hiệu lực. Một cấu hình khởi đầu cho nhiều bài lab là cỡ điểm khoảng **4–6** (theo đơn vị/tỷ lệ UI của Grafana ở phiên bản đang dùng), sau đó đánh giá bằng mắt và số series thực tế. Đây **không phải chuẩn bắt buộc**.

| Tình huống | Chọn điểm nhỏ/vừa/lớn | Vì sao |
| --- | --- | --- |
| 6–12 mẫu trong một giờ | Vừa, có thể nhích lớn | Để mỗi quan sát đơn lẻ nhìn thấy được |
| Hàng nghìn điểm một panel | Ẩn hoặc rất nhỏ | Tránh tạo dải chấm kín màn hình |
| 10 series chồng nhau tại một thời điểm | Nhỏ hoặc ẩn | Giữ khả năng phân biệt đường/legend |
| Một outlier hiếm nhưng quan trọng | Vừa và dùng tooltip/annotation | Không làm biểu đồ bị xuyên tạc bởi một ký hiệu quá lớn |
| Chỉ muốn đánh dấu các lần đo sự kiện | `Show points = Always`, `Line width = 0` nếu hỗ trợ | Gần với scatter plot, tránh ngụ ý các trạng thái trung gian |

**Lưu ý:** kích thước điểm chỉ đổi cách vẽ, **không được dùng để mã hóa magnitude** nếu panel không thực sự có thiết lập “size by value”. Một điểm lớn hơn không có nghĩa metric cao hơn.

### 5.1. Trường hợp “chỉ điểm, không đường”

Nếu dữ liệu là quan sát không liên tục (ví dụ một lần kiểm tra định kỳ hoặc một lô kiểm thử), cấu hình:

~~~text
Draw style: Lines (nếu panel sử dụng kiểu này)
Line width: 0
Show points: Always
Point size: 5
Fill opacity: 0
~~~

cho cách đọc gần **scatter-like**: người xem thấy nơi có mẫu mà không bị gợi ý về giá trị ở giữa. Khả năng cho phép đặt line width bằng 0 và cách panel vẽ có thể tùy phiên bản. Nếu panel chuyên dụng kiểu scatter thích hợp hơn với dữ liệu hai biến số không phải thời gian, hãy chọn đúng visualization thay vì ép Time series.

## 6. Line width: độ dày đường và khả năng đọc xu hướng

`Line width` thường là thuộc tính của đường trong Time series. Giá trị **0** (khi được hỗ trợ) có thể ẩn nét; giá trị nhỏ cho đường thanh, tăng lên sẽ làm nét nổi bật hơn.

**Gợi ý để bắt đầu thử**, không phải giá trị chuẩn cho mọi dashboard:

| Bối cảnh | Line width khởi điểm tham khảo | Cách điều chỉnh |
| --- | ---: | --- |
| 1–2 series chính, panel rộng | 2 | Đủ nổi bật mà vẫn thấy biến thiên |
| 6–12 series cùng trục | 1 | Giảm che nhau, kết hợp legend và filter |
| Series mục tiêu so với baseline | 2–3 cho mục tiêu; 1 cho baseline | Dùng field override để làm nổi bật dòng cần theo dõi |
| Dữ liệu sự kiện rời rạc | 0 + Show points Always | Không tạo đường liên tục giả |
| Phân vị p50/p95/p99 chồng nhau | 1–2, tránh đường quá dày | Nêu rõ từng quantile; không tô đặc mọi series |

Không lấy bảng này thay cho kiểm thử với kích thước panel và dữ liệu thực tế. Trên màn hình nhỏ hoặc khi dùng chế độ thu/phóng, đường dày 3 có thể che nhiều điểm lân cận.

### 6.1. Hai cách hiểu sai do độ dày nét

**Một đỉnh ngắn có thể trông như khoảng cao kéo dài.** Khi nét dày và time range rộng, một outlier tại một mẫu tạo thành một vùng nhìn thấy có bề ngang lớn hơn thực tế. Để kiểm chứng, chuyển Show points sang Always và zoom gần thời điểm đó.

**Hai series sát nhau có thể hợp thành một nét.** Người xem dễ bỏ qua chênh lệch quan trọng giữa p95 và p99. Giảm line width, chọn màu tương phản, bật tooltip và cân nhắc tách panel nếu có quá nhiều đường.

### 6.2. Line interpolation là tùy chọn khác với line width

Grafana có thể cung cấp các kiểu nối điểm như **Linear**, **Smooth** và các dạng **Step before/Step after**. Ý nghĩa trực quan rất khác nhau:

- **Linear:** nối bằng đoạn thẳng. Hữu ích cho nhiều metrics nhưng không chứng minh giá trị thực giữa các mẫu.
- **Smooth:** làm đường mềm; có thể tạo cực trị/hình dạng trung gian không trùng với sample. Không chọn chỉ vì “đẹp hơn” khi phân tích spikes và ngưỡng.
- **Step before/after:** vẽ biến thiên theo nấc, thích hợp cho những số đo được hiểu là một trạng thái giữ cho tới lần thay đổi tiếp theo, khi giả định này đúng.
- **Đổi interpolation không đổi giá trị mẫu** nhưng có thể làm người xem nhận định khác về thời điểm tăng/giảm.

Ví dụ `up` của Prometheus là trạng thái scrape `0/1`. Một đường có dạng bậc có thể giúp nhấn mạnh trạng thái trong từng khoảng, nhưng vẫn phải hiểu thời điểm mất phục vụ chính xác **nằm giữa các lần scrape**, không nhất thiết trùng mốc sample.

## 7. Fill opacity: vùng tô có ích nhưng không phải dữ liệu bổ sung

`Fill opacity` quyết định độ đậm vùng tô của series:

- **0**: không tô, tập trung vào nét/điểm.
- **Thấp** (ví dụ khoảng 5–15 theo thang UI thường gặp): tô nhẹ để hỗ trợ theo dõi một đường chính.
- **Trung bình** (ví dụ 15–30): nhấn mạnh một vùng, phù hợp khi số series ít và vùng tô không che nhau nhiều.
- **Rất cao**: diện tích trở nên nổi bật; có thể che đường/điểm hoặc làm biểu đồ nặng nề.

Các mức số ở đây chỉ là **điểm bắt đầu thử**, không phải khuyến nghị tuyệt đối. Tên và thang độ mờ có thể thay đổi theo phiên bản; trong JSON Time series phổ biến, thuộc tính `fillOpacity` thường dùng giá trị phần trăm từ 0 đến 100.

### 7.1. Một series và nhiều series

Một series đơn lẻ như dung lượng đĩa đang dùng có thể dễ theo dõi hơn với fill nhẹ:

~~~text
Disk used (%)   Line width = 2, Fill opacity = 15, Show points = Auto
              _____
           __/     \__
  baseline _____________
~~~

Với 12 series ứng dụng, mỗi series đều tô 30% có thể tạo nhiều vùng chồng màu khó đọc; khi ấy nên dùng fill 0 hoặc rất thấp, giảm số series hoặc tách panel.

### 7.2. Vùng tô không đồng nghĩa “lượng tích lũy”

Khi một panel hiển thị **requests/second**, vùng dưới đường không tự được định nghĩa là “tổng request” trong Grafana. Tích phân theo thời gian có thể mang ý nghĩa toán học, nhưng **fill opacity không tính tích phân** và người xem không được đọc diện tích bằng mắt rồi kết luận số request.

Tương tự, vùng tô không phải **confidence interval** (khoảng tin cậy), **ngưỡng SLA** hay “số lượng bản ghi log” trừ khi dashboard có dữ liệu/phép tính được thiết kế rõ ràng để thể hiện đúng khái niệm đó.

### 7.3. Gradient và color không sửa được lựa chọn fill sai

Một số phiên bản Time series hỗ trợ **Gradient mode** hoặc cách tô theo thang màu/ngưỡng. Đây là cách tạo màu cho vùng, **không phải phép kiểm định thống kê**. Nếu dùng ngưỡng màu cho latency:

- Ghi rõ threshold dựa trên unit và SLO nào.
- Kiểm tra ngưỡng áp dụng cho từng field hay toàn bộ panel.
- Không để gradient đậm che mất spike hoặc làm người đọc nhầm màu sắc với mức độ chắc chắn.
- Kiểm tra ở theme sáng/tối và khi nhiều series chồng nhau.

## 8. Mật độ dữ liệu, độ phân giải và khoảng thời gian quyết định kiểu vẽ

Một Time series nhìn rõ ở `Last 15 minutes` có thể rất rối khi mở `Last 7 days`. Lý do là số điểm được lấy/trả về và số điểm ảnh để vẽ thay đổi.

| Điều kiện | Hệ quả | Gợi ý |
| --- | --- | --- |
| 1 điểm/phút trong 15 phút | Mẫu thưa | Show points Always; line width vừa; fill nhẹ/0 |
| 1 điểm/5 giây trong 24 giờ | Rất nhiều điểm | Auto/Never; line width mảnh; khoanh vùng lúc điều tra |
| Một series có vài phút thiếu dữ liệu | Khoảng trống quan trọng | Không nối xuyên null nếu làm mất dấu hiệu sự cố |
| 20 service trên cùng một panel hẹp | Đường và điểm giao nhau | Ẩn points, giảm line width, tách/filter series |
| Chỉ một lần tăng vọt tại một mẫu | Outlier dễ bị chìm khi zoom xa | Zoom gần, bật points, dùng tooltip và raw data |
| Thời gian được bucket hóa mỗi phút | Mốc bucket là kết quả gộp, không phải event time của từng request | Ghi rõ interval, tránh dùng điểm lớn để ngụ ý từng request |

### 8.1. Time range, Max data points và interval

Các yếu tố cần kiểm tra khi biểu đồ trông “khác thường”:

- **Dashboard time range:** cùng dữ liệu nhưng khoảng 15 phút/7 ngày khác nhau làm mức chi tiết thay đổi.
- **Max data points:** Grafana/data source có thể điều chỉnh số điểm trả về hoặc step dựa theo giới hạn; đây không phải thao tác chỉ thay kiểu vẽ.
- **Min interval / query step:** nếu tăng step, những đợt biến thiên ngắn có thể bị làm mượt hoặc khó nhìn.
- **Scrape interval:** dữ liệu Prometheus vốn chỉ có mẫu theo chu kỳ; đổi point size không bổ sung các mẫu bị bỏ lỡ.
- **Range selector:** `rate(counter[1m])` và `rate(counter[5m])` có ý nghĩa làm mượt khác nhau; cần đủ sample để tính có ý nghĩa.
- **Transformations:** Reduce, Filter, Join hoặc Group by có thể biến đổi số điểm/series trước khi panel vẽ.

**Phương pháp:** giữ nguyên query, time range và data source khi so sánh ba kiểu `Show points`. Sau đó, **tách riêng** thử nghiệm thay đổi interval/step để không quy nhầm thay đổi dữ liệu thành tác động của phong cách.

### 8.2. Null, missing và phép nối qua khoảng trống

Nếu sample bị thiếu, đừng tự động xem chúng là số 0.

| Dữ liệu thô | Cách đọc đúng |
| --- | --- |
| `Value = 0` tại một timestamp | Nguồn đã trả giá trị bằng 0 tại mốc đó. |
| `Value = null` | Giá trị không hiện diện tại mốc đó trong kết quả; không suy thành 0. |
| Không có timestamp tại khoảng giữa | Có thể không scrape/không trả điểm; cần xác minh nguồn. |
| Series không tồn tại trong một thời gian | Có thể staleness, target down, retention, lọc nhãn hoặc pipeline hỏng. |

Tùy phiên bản, **Connect null values** có thể có các chế độ như **Never**, **Always** và **Threshold** để giới hạn độ dài khoảng nối. **Never** thường là điểm bắt đầu an toàn khi khoảng trống thể hiện mất quan sát. **Always** chỉ phù hợp khi người thiết kế chấp nhận ngụ ý dữ liệu tiếp diễn giữa hai mẫu rời rạc; nó có thể khiến outage biến mất khỏi đồ thị. Dùng **Threshold** khi có lý do nghiệp vụ và hiểu đúng ngưỡng thời gian được hỗ trợ.

**Quan trọng:** nếu data source không trả một hàng có `null` hoặc dấu hiệu mất mẫu, chỉ thay chế độ `Connect null values` có thể chưa đủ để làm khoảng trống hiển thị như kỳ vọng. Cần kiểm tra raw frames, cách backend xử lý staleness và tùy chọn xử lý missing data của plugin/renderer.

## 9. Thiết lập một Time series panel trong Grafana

Bài thực hành giả định Grafana đã được kết nối tới Prometheus hoặc nguồn tương thích. Nếu không có metric ứng dụng bên dưới, có thể thay bằng metric thật có cùng ngữ nghĩa. Hướng dẫn không yêu cầu thay đổi cấu hình hệ thống ngoài panel.

### 9.1. Tạo query

1. Mở dashboard cần thực hành, chọn **Add visualization** hoặc **Add panel** (tên tùy phiên bản).
2. Chọn data source **Prometheus** và visualization **Time series**.
3. Chọn time range `Last 30 minutes`, rồi ghi lại mốc tuyệt đối khi cần kiểm thử chính xác.
4. Nếu metric `http_requests_total` có các nhãn `service` và `status`, dùng query minh họa:

~~~promql
sum by (service) (
  rate(
    http_requests_total{
      service=~"checkout|payments",
      status=~"5.."
    }[$__rate_interval]
  )
)
~~~

5. Xác nhận query trả đúng các series và `$__rate_interval` không nhỏ hơn mức cần thiết để có đủ mẫu. Nếu metric không tồn tại, thử kiểm tra kết nối Prometheus bằng `up` trước khi tìm metric thích hợp.
6. Trong **Query Inspector**, kiểm tra số điểm, labels, timestamps, lỗi truy vấn và kết quả thô. Đừng nhầm `No data` do thiếu metric với lựa chọn line width/fill opacity.

### 9.2. Cấu hình kiểu vẽ khởi đầu

Trong các tùy chọn của **Time series** (thường nhóm **Graph styles**, **Display** hoặc tương đương):

~~~text
Draw style: Lines
Line interpolation: Linear
Line width: 2
Fill opacity: 10
Show points: Auto
Point size: 5
Connect null values: Never
Stack series: Off / None
Unit: requests/second (nếu query trả rate)
~~~

Đây là **cấu hình khởi đầu để thử**, không phải preset chuẩn cho mọi trường hợp. Kiểm tra ảnh chụp panel ở kích thước dùng thực tế. Với nhiều service, giảm line width xuống 1 và fill về 0 nếu vùng tô khó đọc.

### 9.3. Thay đổi một biến hiển thị mỗi lần

Dùng **cùng một query và time range**, thực hiện:

1. Đổi `Show points` từ Auto → Always → Never. So sánh nơi thấy được mẫu thật, đặc biệt quanh spike.
2. Đặt `Show points = Always`, tăng/giảm `Point size` để thấy điểm bắt đầu chồng nhau tại mật độ nào.
3. Khôi phục `Show points = Auto`, thay `Line width` giữa một nét mảnh và một nét dày; quan sát khả năng nhận diện từng series.
4. Giữ line width, so `Fill opacity = 0` với mức tô nhẹ; tìm vùng giao nhau của hai service và ghi khả năng đọc.
5. Trong Query Inspector, xác nhận **dữ liệu thô không đổi** giữa các lần chỉ chỉnh style.
6. Lưu lựa chọn phù hợp, viết một câu giải thích: “Dữ liệu 2 series/15 giây, dùng điểm Auto, line width 2, fill 10 vì vẫn rõ spike và không che nhau”.

### 9.4. Xem trước trên màn hình và đối tượng sử dụng khác nhau

Một panel rộng trên desktop có thể rõ ràng nhưng đặt trong dashboard nhiều cột sẽ khó đọc. Kiểm tra ở hai kích thước hoặc chế độ mà nhóm vận hành thường dùng. Nếu người dùng dùng theme khác hoặc không phân biệt màu tốt, tăng phân biệt bằng legend, tên series, tooltip, kiểu đường phù hợp và chia panel thay vì chỉ thêm màu đậm.

## 10. Nhiều series: dùng Field overrides thay vì tô tất cả giống nhau

Khi một panel theo dõi `checkout`, `payments`, `catalog` và `inventory`, việc đặt cùng một line width, point size và fill opacity cho toàn bộ series có thể khiến cảnh báo quan trọng bị chìm. Grafana hỗ trợ **field overrides** để áp dụng một số thuộc tính cho các field/series được chọn.

### 10.1. Cách tạo override có kiểm chứng

1. Trong panel editor, xác nhận trường cần nhấn mạnh có tên/labels đúng như mong đợi, ví dụ `checkout` hoặc một trường phản ánh query A.
2. Mở phần **Overrides** và tạo quy tắc chọn field theo **name**, **regex** hoặc matcher tương ứng mà phiên bản cung cấp.
3. Áp dụng các thuộc tính **Show points**, **Line width**, **Fill opacity** khi có sẵn trong danh sách property của field.
4. Kiểm tra xem quy tắc có tác động đúng series mong muốn hay vô tình chọn thêm các series khác.
5. Đổi dashboard variable, ví dụ `service = checkout` thành `payments`, để xem matcher theo tên còn phù hợp không.
6. Kiểm tra tương phản màu/legend trước khi lưu.

Ví dụ muốn nhấn mạnh lỗi checkout so với các service còn lại:

| Series | Show points | Line width | Fill opacity | Mục đích |
| --- | --- | ---: | ---: | --- |
| `checkout` (đang điều tra) | Auto hoặc Always khi zoom gần | 3 | 10 | Theo dõi rõ đường trọng tâm |
| `payments` | Never | 1 | 0 | Đường đối chiếu ít nổi bật |
| `catalog` | Never | 1 | 0 | Bối cảnh |
| `inventory` | Never | 1 | 0 | Bối cảnh |

**Không dùng độ dày làm ý nghĩa cố định “service nguy hiểm”** nếu dashboard không giải thích. Tên series, màu threshold, annotation hoặc alert status nên mang thông tin thực chất. Khi người dùng thay variable, service trọng tâm có thể đổi nên override cần được thiết kế theo trường ổn định hoặc cập nhật có chủ đích.

### 10.2. Cấu hình trong dashboard JSON

Grafana lưu nhiều style trong mô hình dashboard/panel. Ví dụ sau chỉ minh họa phần **`fieldConfig.defaults.custom`** của một Time series panel phổ biến, **không phải JSON hoàn chỉnh để import**:

~~~json
{
  "fieldConfig": {
    "defaults": {
      "custom": {
        "drawStyle": "line",
        "lineInterpolation": "linear",
        "lineWidth": 2,
        "fillOpacity": 10,
        "showPoints": "auto",
        "pointSize": 5,
        "spanNulls": false,
        "gradientMode": "none",
        "stacking": {
          "mode": "none",
          "group": "A"
        }
      }
    },
    "overrides": []
  }
}
~~~

Điểm đáng nhớ:

- `lineWidth`, `fillOpacity`, `showPoints` và `pointSize` là **tùy chọn trình bày**, không phải truy vấn hoặc dữ liệu raw.
- `spanNulls: false` thể hiện ý định không nối xuyên các giá trị null trong mô hình được minh họa.
- `stacking.mode: "none"` tránh cộng các series với nhau khi chưa có lý do.
- Cấu trúc và tên trường có thể khác theo **panel type/Grafana version**; khi provisioning/GitOps, lấy mẫu JSON từ **panel đã lưu bằng chính phiên bản đang dùng** rồi đối chiếu, thay vì sao chép một đoạn JSON lẻ như cấu hình production.
- Các thay đổi style bằng UI được lưu trong dashboard khi người dùng có quyền lưu; không làm thay đổi Prometheus/Loki/Tempo.

### 10.3. Mặc định và override phối hợp thế nào?

Một cấu hình dễ bảo trì là đặt **defaults** tương đối tiết chế (`Auto`, line width 1–2, fill opacity 0–10), sau đó chỉ override những series cần mục đích cụ thể. Đừng tạo quá nhiều override theo một tên series động có thể thay đổi sau khi rename label/legend; quy tắc cũ có thể âm thầm không áp dụng.

Khi debugging, nếu hai đường có độ dày khác nhau bất thường, xem **Field overrides** trước khi kết luận có lỗi renderer.

## 11. Fill opacity, stacking và những vùng dễ bị hiểu sai

### 11.1. Tô vùng thông thường khác stacking

**Area fill** tô dưới đường theo quy tắc của visualization; nó **không tự động cộng** các series. **Stacking**, ngược lại, thay đổi cách các series được bố trí trên trục Y để trình bày giá trị cộng dồn hoặc tỷ lệ phần trăm.

| Kiểu vẽ | Câu hỏi đang trả lời | Nên dùng khi |
| --- | --- | --- |
| Không tô, không stack | Mỗi series biến thiên độc lập ra sao? | So sánh latency p95/p99, CPU, lỗi nhiều dịch vụ |
| Tô nhẹ, không stack | Một vài xu hướng chính có dễ theo dõi hơn không? | Một hoặc hai series, ít chồng lên nhau |
| Stack bình thường | Các thành phần cộng lại thành một tổng có ý nghĩa không? | Phân rã lưu lượng theo trạng thái loại trừ lẫn nhau, cùng unit/cùng thời điểm |
| Stack 100% | Tỷ trọng từng thành phần thay đổi ra sao? | Cần xem cơ cấu phần trăm của một tổng có ý nghĩa |

**Ví dụ phù hợp stacking:** số request mỗi giây của cùng dịch vụ, chia thành hai tập **thành công** và **thất bại** không giao nhau, dùng cùng phạm vi và độ phân giải. Khi đó stacking có thể giúp thấy tổng và phần đóng góp. Tuy nhiên, cần tránh đánh đồng “request thành công” của một metric và “error log count” của Loki vì **khác đơn vị và không bảo đảm một log/ một request**.

**Ví dụ không phù hợp stacking:** latency p50, p95, p99. Ba phân vị không phải ba thành phần cộng được; stacked p99 phía trên p95 tạo trục Y vô nghĩa cho chẩn đoán độ trễ.

### 11.2. Vùng tô đậm làm gì với dữ liệu nhiều series?

Ví dụ 4 service có rate lỗi lần lượt 2, 3, 4, 5 requests/s tại cùng một thời điểm. Nếu các vùng tô được vẽ chồng, vùng giao nhau có thể tối hơn mặc dù không tồn tại một metric mới. Màu tối chỉ là **kết quả alpha blending** của nhiều lớp; không phải bằng chứng rằng số lỗi đã tăng.

Khi thiết kế:

- Dùng fill thấp nếu nhiều series cần vẽ chung.
- Kiểm tra legend, tooltip và đơn vị, không đọc độ tối như thang số.
- Khi cần phần đóng góp tổng, dùng stacking có chủ đích, xác minh tính cộng được và cấu hình group.
- Với dữ liệu có số âm, tỷ lệ 0–100 hoặc trục log, kiểm tra kỹ ý nghĩa của baseline và cách render diện tích; không mặc định vùng tô luôn từ mốc 0 theo cách người xem nghĩ.

### 11.3. Đường ngưỡng và vùng cảnh báo không giống area fill

Nếu muốn thể hiện CPU vượt 80% hoặc latency p95 vượt 500 ms:

1. Chọn unit đúng, ví dụ `percent (0–100)` hay `milliseconds`.
2. Tạo threshold thực sự theo ngưỡng vận hành, không chỉ chỉnh fill opacity cao.
3. Kiểm tra **Thresholds style** (nếu phiên bản hỗ trợ) và giới hạn trục Y để người xem nhận diện ngưỡng.
4. Hiển thị tooltip/annotation liên quan nếu cần xác minh sự kiện.
5. Với dải `confidence band` hay upper/lower bound, phải có **hai chuỗi giới hạn thật** hoặc một cơ chế band được hỗ trợ. Chỉ tô dưới một đường không tạo thành confidence interval.

## 12. Chọn style theo tín hiệu quan sát: metrics, logs, traces

### 12.1. Prometheus: counter, gauge và histogram không có cùng cách đọc

**Counter** như `http_requests_total` tăng tích lũy và có thể reset. Để xem lưu lượng theo thời gian, thường nên dùng `rate()` thay vì một counter thô:

~~~promql
sum by (service) (
  rate(
    http_requests_total{service=~"checkout|payments"}[$__rate_interval]
  )
)
~~~

Gợi ý: line width 1–2, points Auto/Never, fill 0–10 tùy số series. Khi xem một đợt tăng ngắn, zoom gần và thử points Always. Hãy kiểm tra số mẫu và cửa sổ rate trước khi kết luận đỉnh bị mất vì style.

**Gauge** như CPU/memory đo tại mỗi mốc, có thể lên xuống:

~~~promql
avg by (instance) (
  process_resident_memory_bytes{job="checkout"}
)
~~~

Nếu có nhiều instance, dùng line width nhỏ và fill 0; đặt unit là bytes. Nếu muốn so sánh một instance đơn lẻ, fill nhẹ có thể hữu ích nhưng không nên che các instance khác.

**Histogram**: các chuỗi `_bucket` thường dùng để tính phân vị/độ trễ bằng `histogram_quantile()` trên **classic histograms**. Ví dụ chỉ dùng khi exporter thực sự phát metric classic histogram sau:

~~~promql
histogram_quantile(
  0.95,
  sum by (le, service) (
    rate(
      http_request_duration_seconds_bucket{
        service=~"checkout|payments"
      }[$__rate_interval]
    )
  )
)
~~~

Query trả **seconds**; chọn unit thời gian đúng hoặc quy đổi nếu cần. Với p95 của hai service, line width 1–2 và fill 0 thường giúp so sánh tốt hơn. **Không stack** các phân vị và không xem vùng tô như độ bất định.

**Trạng thái scrape** có thể xem bằng:

~~~promql
up{job="checkout"}
~~~

Series `up` dùng giá trị `1` cho scrape thành công và `0` cho scrape thất bại; một lần scrape thất bại không tự chứng minh toàn bộ dịch vụ HTTP đang ngừng phục vụ. Đặt trục Y phù hợp với 0/1, cân nhắc Step interpolation nếu muốn nhấn mạnh trạng thái quan sát theo chu kỳ, giữ khoảng trống khi thiếu dữ liệu.

### 12.2. Loki: log-derived metrics khác raw logs

Raw logs được đọc tốt hơn trong **Logs visualization** hoặc Explore Logs. Nếu mục tiêu là vẽ số lượng log lỗi theo thời gian, có thể tạo **log-derived time series** bằng LogQL metric query:

~~~logql
sum by (service_name) (
  count_over_time(
    {service_name=~"checkout|payments"}
    | json
    | level="error"
    [5m]
  )
)
~~~

Query minh họa đếm **dòng log lỗi trong cửa sổ 5 phút**, không phải số request lỗi. Nếu một request sinh nhiều log, metric log-derived có thể lớn hơn số request. Nếu pipeline bỏ log, số đếm có thể thấp hơn. Chọn unit theo **log entries per 5-minute window** hoặc mô tả rõ trong tiêu đề; đừng gán unit `requests/s` cho `count_over_time()`.

Nếu dùng tốc độ log trên giây, có thể cân nhắc một query `rate()` LogQL thích hợp với cùng selector/pipeline và chọn unit `logs/s`. Mọi trường hợp vẫn phải xác nhận time range và resolution trước khi quyết định show points/fill.

### 12.3. Tempo: traces không mặc định là một series Prometheus

Tempo lưu và truy vấn **traces/spans**. Một trace riêng lẻ thường được xem dưới dạng timeline spans, duration, events và attributes, không phải đường Time series trực tiếp. Một số triển khai có **TraceQL metrics** hoặc Tempo metrics-generator xuất số liệu về hệ lưu trữ metrics; khả năng truy vấn series và tên metric phụ thuộc phiên bản/cấu hình.

Vì vậy:

- Khi nhìn **trace timeline**, không cố áp dụng khái niệm fill opacity của một time series số nếu visualization không hỗ trợ.
- Khi đã có **metrics suy ra từ traces** hợp lệ, chọn Show points/Line width/Fill opacity dựa trên mật độ và ngữ nghĩa giống mọi time series khác.
- Khi điều tra một đỉnh p95, dùng **data link/exemplar** hoặc chức năng liên kết có sẵn để mở trace liên quan, nếu hệ thống đã cấu hình các thành phần cần thiết.
- Một đỉnh metric và một trace chậm xuất hiện gần nhau là tương quan; cần trace ID và mẫu đại diện để đưa ra kết luận về nguyên nhân.

## 13. Đơn vị, trục và khả năng tiếp cận quan trọng hơn vùng tô đẹp

### 13.1. Đặt unit đúng trước khi quyết định đường dày hay mảnh

| Query/kết quả | Đơn vị nên biểu diễn | Sai lầm thường gặp |
| --- | --- | --- |
| `rate(http_requests_total[5m])` | Requests/second | Ghi thành tổng request |
| `increase(http_requests_total[5m])` | Estimated requests per 5-minute window | Ghi là requests/second |
| `process_resident_memory_bytes` | Bytes hoặc đơn vị bộ nhớ tự động đổi | So giá trị bytes thô với MiB |
| `histogram_quantile(...seconds_bucket)` | Seconds, hoặc milliseconds nếu đã nhân 1000 | Ghi ms trong khi query còn là seconds |
| `up` | Unitless 0/1 trạng thái scrape | Hiển thị dạng percent 0–1 nhưng gắn nhãn 0–100% sai |
| `count_over_time({..}[5m])` | Log entries trong 5 phút | Gọi là số request lỗi |

Một đường mảnh có thể diễn đạt sai nếu trục Y dùng unit sai. Ngược lại, một đường dày vẫn có thể chấp nhận nếu trục, legend và mô tả rõ ràng.

### 13.2. Màu sắc, legend, tooltip và accessibility

- Không dựa hoàn toàn vào hai màu rất giống nhau để phân biệt `checkout` và `payments`. Kết hợp **legend có tên rõ**, nét/độ dày vừa phải hoặc tách panel.
- Dùng tooltip để xác nhận **giá trị và timestamp thực** khi rê lên một đỉnh; kết quả tooltip phụ thuộc chế độ hiển thị và số điểm thực có trong frame.
- Đặt mô tả panel có **unit, phép gộp và cửa sổ**, ví dụ “Checkout 5xx / second — rate over 5m”.
- Kiểm tra theme sáng/tối. Một vùng tô 30% ở nền tối có thể rất khác trên nền sáng; đừng suy ra cùng độ tương phản.
- Với người xem khó phân biệt màu, ưu tiên giảm số series, hiển thị legend và chọn cách trình bày không phụ thuộc duy nhất vào hue.
- Một đường rất dày có thể trông mạnh hơn chỉ do style. Tránh dành style nổi bật cho một service nếu đó không phải trọng tâm được giải thích rõ.

### 13.3. Trục Y và những kết luận dễ sai

Khi điều chỉnh `Soft min/max`, `Min/Max` hoặc trục log (nếu phiên bản hỗ trợ):

- Cắt trục Y gần một giá trị nền có thể phóng đại một thay đổi nhỏ.
- Trục quá rộng có thể che mất spike quan trọng; cần ghi rõ range/threshold.
- Trục log không xử lý giá trị 0 hoặc âm theo cách trục tuyến tính thông thường; cần xét ngữ nghĩa.
- So sánh hai pane/panel có trục Y khác nhau có thể làm hai series trông giống hoặc khác dù giá trị thật không tương ứng.

Chọn **line width/fill** sau khi trục và unit đã chính xác.

## 14. Bộ mẫu thiết kế cho sáu tình huống thường gặp

Đây là các **giá trị khởi đầu để thử**, không phải cấu hình tuyệt đối.

| Trường hợp | Show points | Line width | Fill opacity | Lưu ý quyết định |
| --- | --- | ---: | ---: | --- |
| 1. Lưu lượng `requests/s`, 2 service, mẫu mỗi 15 giây | Auto | 2 | 5–10 | Dễ theo dõi xu hướng, quan sát spikes qua tooltip |
| 2. CPU của 12 pods trên cùng panel | Never | 1 | 0 | Giảm chồng đường; tốt hơn nếu chia theo service/cluster |
| 3. Thời gian đáp ứng p95/p99 của cùng service | Auto | 1–2 | 0 | Không stack phân vị; nêu đơn vị s/ms |
| 4. Đo kiểm định kỳ mỗi 10 phút, 6 mẫu | Always | 0–1 | 0 | Nhấn mạnh những thời điểm thật sự có đo |
| 5. Dung lượng đĩa đang dùng của một instance | Auto | 2 | 10–20 | Vùng tô nhẹ hỗ trợ xu hướng, ngưỡng phải cấu hình riêng |
| 6. `up` = 0/1 của target Prometheus | Always/Auto | 1–2 | 0 | Giữ missing data; cân nhắc Step phù hợp ngữ nghĩa |

**Cần lưu ý về số điểm:** có thể một hệ thống chỉ scrape mỗi phút nhưng query trong panel tạo 60 mốc đánh giá/giờ. Chế độ Show points làm nổi **điểm trả về của query**, không nhất thiết là mỗi phép đo gốc. Với `rate()`, các giá trị điểm là **kết quả tính toán tại mỗi step**, không phải từng request. Khi cần biết mẫu gốc, xem raw metric hoặc time series nguồn phù hợp.

### 14.1. Một biểu đồ tốt không nhất thiết có nhiều màu và điểm

Nếu 12 đường che nhau, phương án đúng có thể là **chia hai panel**, dùng dashboard variable để lọc hoặc hiển thị một bảng top N thay vì cố dùng points lớn, line width cao và fill đậm. Mục đích là giảm thời gian tìm sự cố, không tối đa hóa yếu tố trang trí.

## 15. Chẩn đoán khi Time series trông sai

| Triệu chứng | Khả năng nguyên nhân | Việc cần làm |
| --- | --- | --- |
| Không thấy points dù đã có samples | `Show points = Never/Auto`, quá nhiều mẫu hoặc override | Thử Always, inspect raw Data/JSON, kiểm tra field overrides |
| Points thành một dải kín | Mật độ rất lớn, point size cao | Chuyển Auto/Never, giảm cỡ điểm, giới hạn series |
| Đỉnh ngắn trông như cao kéo dài | Line width lớn, fill đậm, step/query interval rộng | Zoom gần, bật points, kiểm tra timestamps và step |
| Hai series khác nhau trông thành một | Nét dày, màu giống nhau, fill chồng | Giảm width/fill, chọn legend, tách panel hoặc override |
| Đường không liên tục dù query có dữ liệu | `null`, missing samples, staleness | Xem data frame, kiểm tra Connect null values và nguồn |
| Đường liền mạch qua downtime | `Connect null values = Always` hoặc backend đã fill/nối | Đổi chế độ, xem raw data; không ngụy tạo tính liên tục |
| Đồ thị tô kín như “một khối” | Fill opacity cao, nhiều series, stacking bật | Tắt stacking nếu không có ý nghĩa cộng; giảm fill |
| Đường p95 cao bất thường sau stacking | Stack các phân vị không cộng được | Tắt stacking, kiểm tra query/units |
| Chuyển Last 15m sang Last 7d thì spike biến mất | Query step, max data points, rate window/aggregation thay đổi | So sánh query request và Inspector, zoom gần |
| Fill có màu “cảnh báo” nhưng không có threshold | Chỉ là gradient/color mapping | Xác nhận thresholds/units thực tế, không suy từ màu |
| Time series “No data” | Query, quyền, schema, interval, transform sai | Kiểm tra data source, query result, frame, không chỉnh style trước |
| Trong JSON style có giá trị đúng mà UI khác | Version/migration, override, panel type, field khác | Inspect panel model đã lưu và field overrides trên chính bản Grafana đó |

### Quy trình kiểm tra

~~~mermaid
flowchart TD
  A[Biểu đồ khó đọc hoặc gây nghi ngờ] --> B{Raw Data có Time và Value đúng?}
  B -- Không --> B1[Sửa query, schema, timestamp và data source]
  B -- Có --> C{Time range, step, unit và labels đúng?}
  C -- Không --> C1[Chỉnh query options/interval/axis]
  C -- Có --> D{Có missing/null hoặc xử lý stacking sai?}
  D -- Có --> D1[Đối chiếu nguồn, Connect null, stacking]
  D -- Không --> E{Dữ liệu thưa hay dày?}
  E -- Thưa --> F[Points Always/Auto; line mảnh; fill ít]
  E -- Dày --> G[Points Never/Auto; line mảnh; fill thấp hoặc 0]
  F --> H[Kiểm tra ở kích thước và quyền thực tế]
  G --> H
  H --> I[Lưu style và ghi lý do]
~~~

## 16. Bài thực hành: chứng minh phong cách không làm thay đổi dữ liệu

### 16.1. Điều kiện thực hành

Yêu cầu Grafana có data source Prometheus hoạt động. Nếu có metric ứng dụng `http_requests_total`, dùng query ở mục 9. Nếu chưa có, bắt đầu bằng:

~~~promql
up
~~~

`up` là metric do Prometheus phát cho targets mà nó scrape, nhưng kết quả vẫn phụ thuộc việc target/data source có được cấu hình và truy vấn trong khoảng thời gian tương ứng. Người học **không cần** tạo thêm data source hoặc ghi dữ liệu thật để làm bài thiết kế.

### 16.2. Thử nghiệm A — Mật độ điểm

1. Tạo một panel Time series từ một query có ít nhất vài điểm mẫu; đặt `Last 15 minutes`.
2. Xác nhận có dữ liệu trong **Query Inspector** và ghi số series, số points, field Time/Value.
3. Với cùng query, chụp/ghi ba trạng thái `Show points = Always`, `Auto`, `Never`.
4. Đặt `Point size` nhỏ và lớn, ghi nhận ở kích thước nào bắt đầu che đường/series.
5. Mở rộng sang `Last 24 hours`, ghi sự khác biệt; nếu điểm số query thay đổi, ghi rõ step/range đã thay đổi thay vì coi đó chỉ là thay đổi style.

**Kết luận mong đợi:** điểm phù hợp khi cần chứng minh nơi có sample; khi dữ liệu dày, Auto/Never có thể dễ đọc hơn. Show points không tạo hoặc loại bỏ dữ liệu đo trong backend.

### 16.3. Thử nghiệm B — Độ dày đường và outlier

Giả sử bạn có chuỗi mẫu có đỉnh đơn lẻ; dùng query thật hoặc môi trường dữ liệu mẫu đã chuẩn bị:

| Time | latency_ms |
| --- | ---: |
| 10:00:00 | 105 |
| 10:01:00 | 110 |
| 10:02:00 | 940 |
| 10:03:00 | 108 |
| 10:04:00 | 106 |

Thử `Line width` mảnh, vừa và rất dày trong cùng một panel; so sánh kiểu Linear và Smooth nếu được hỗ trợ. Bật Show points Always để xác nhận có **một sample `940 ms`**. Ghi ý nghĩa của việc **không thể khẳng định độ trễ cao trong toàn bộ khoảng 10:01–10:03** chỉ từ các điểm được nối.

Nếu không có nguồn chứa chuỗi này, bảng chỉ dùng để **phân tích bằng lời**; không giả định Prometheus tự có metric `latency_ms`. Dữ liệu minh họa không phải bằng chứng từ môi trường thật.

### 16.4. Thử nghiệm C — Vùng tô và stacking

1. Chọn hai series cùng unit, ví dụ request rate của `checkout` và `payments`.
2. Giữ line width và points, thử fill opacity `0`, `10` và `30`.
3. Ghi vùng nào gây che khuất trong hai series. Chọn mức thấp nhất vẫn giúp người xem.
4. Thử bật stacking để quan sát thay đổi **vị trí đường trên trục Y**, sau đó tắt nếu hai series không phải thành phần của một tổng hợp lý.
5. Trả lời: “Fill opacity có làm số lượng request tăng không?” — **Không.** “Stacking có thể khiến tọa độ đường hiển thị khác giá trị riêng của series không?” — **Có**, vì đây là cách trình bày giá trị chồng.

### 16.5. Thử nghiệm D — Missing data và nhận thức sai

Cho bảng giả định:

| Time UTC | CPU (%) |
| --- | ---: |
| 10:00 | 40 |
| 10:01 | 42 |
| 10:02 | `null` |
| 10:03 | `null` |
| 10:04 | 43 |

Giải thích sự khác biệt khi `Connect null values = Never` và `Always`. Sau đó trả lời câu hỏi: “Từ biểu đồ nối liền, có thể khẳng định CPU ở 10:02 bằng 42,5% không?” — **Không.** Các mẫu giữa bị thiếu và đường nối chỉ là quy ước hiển thị. Nếu trong nguồn thực không có hàng null rõ ràng, cần xem cách Grafana biểu diễn missing intervals trước khi kết luận.

### 16.6. Báo cáo kết quả và thang đánh giá

~~~text
Tên dashboard / panel / UID:
Grafana version và panel type:
Data source UID, query và refId:
Time range / timezone:
Scrape interval / query step / Max data points:
Số series và số điểm raw theo Inspector:
Style 1 - Show points / Point size / Line width / Fill opacity:
Style 2 - Show points / Point size / Line width / Fill opacity:
Kiểu interpolation / Connect null values / Stacking:
Field overrides (matcher và field được áp dụng):
Đơn vị Y, thresholds và axis range:
Điều nhìn rõ hơn / điều có thể gây hiểu nhầm:
Bằng chứng raw values không đổi khi chỉ sửa style:
Lựa chọn cuối cùng và lý do:
~~~

Bài đạt khi người học chứng minh được rằng **ít nhất hai phong cách vẽ khác nhau phản ánh cùng dữ liệu raw**, giải thích tại sao một phong cách phù hợp hơn cho câu hỏi điều tra, và chỉ ra ít nhất một nguy cơ diễn giải sai do điểm, nét hoặc vùng tô.

## 17. Checklist trước khi xuất bản dashboard

- [ ] Trường Time, Values và labels đúng; query trả dữ liệu phù hợp và có nguồn xác minh.
- [ ] Time range, query step, Min interval, Max data points và scrape interval đã được kiểm tra.
- [ ] Show points được chọn dựa trên mật độ mẫu, không chỉ theo sở thích thẩm mỹ.
- [ ] Point size đủ thấy mẫu hiếm nhưng không phủ kín các điểm lân cận.
- [ ] Line width cho phép đọc từng series và không che outlier.
- [ ] Line interpolation phản ánh ngữ nghĩa mẫu; không dùng Smooth để giấu biến thiên.
- [ ] Fill opacity có mục đích cụ thể; không làm người xem nhầm diện tích với lượng đo thật.
- [ ] Stacking chỉ bật nếu các series là thành phần cộng được của một tổng có nghĩa.
- [ ] Null/missing không bị nối xuyên theo cách che giấu mất dữ liệu mà không có giải thích.
- [ ] Unit, min/max của trục, threshold, legend và tooltip đúng với query.
- [ ] Field overrides đã được kiểm tra với các lựa chọn dashboard variables khác nhau.
- [ ] Panel có thể đọc được ở kích thước sử dụng thực tế và ở theme/điều kiện truy cập phù hợp.
- [ ] Đã so sánh raw data trong Inspector trước và sau những thay đổi chỉ thuộc style.
- [ ] Dashboard đã được lưu, mở lại và xác nhận style/overrides vẫn được giữ đúng.
- [ ] Data links tới Explore, logs hoặc traces (nếu có) trỏ đúng data source UID/time range và không tiết lộ thông tin nhạy cảm.

**Quy tắc chốt:** điểm cho biết **nơi có quan sát**, đường cho biết **cách nối/nhìn xu hướng**, vùng tô cho biết **vùng được nhấn mạnh theo quy tắc vẽ**. Chúng là ba lớp biểu diễn, không thay thế query, schema hoặc bằng chứng về nguyên nhân sự cố.

## 18. Tài liệu tham khảo để đối chiếu phiên bản

Các nguồn sau dùng để xem lại giao diện và thuật ngữ khi triển khai trên phiên bản Grafana khác:

- Grafana — Time series visualization: https://grafana.com/docs/grafana/latest/panels-visualizations/visualizations/time-series/
- Grafana — Configure visualizations: https://grafana.com/docs/grafana/latest/panels-visualizations/configure-visualization/
- Grafana — Configure field overrides: https://grafana.com/docs/grafana/latest/panels-visualizations/configure-overrides/
- Grafana — Query and transform data: https://grafana.com/docs/grafana/latest/panels-visualizations/query-transform-data/
- Grafana — Prometheus data source: https://grafana.com/docs/grafana/latest/datasources/prometheus/
- Grafana — Loki data source và LogQL: https://grafana.com/docs/grafana/latest/datasources/loki/
- Grafana — Tempo data source và trace navigation: https://grafana.com/docs/grafana/latest/datasources/tempo/
- Prometheus — Query functions: https://prometheus.io/docs/prometheus/latest/querying/functions/
- Loki — LogQL metric queries: https://grafana.com/docs/loki/latest/query/metric_queries/

Các liên kết dùng nhánh `latest` để tra cứu và **có thể khác** tính năng/tên menu ở bản Grafana đang chạy. Khi làm việc với dashboard được provisioning hoặc quản lý bằng Git, hãy kiểm tra JSON từ **chính phiên bản ứng dụng của bạn**, lưu bối cảnh test và xác minh hiển thị sau khi triển khai.

