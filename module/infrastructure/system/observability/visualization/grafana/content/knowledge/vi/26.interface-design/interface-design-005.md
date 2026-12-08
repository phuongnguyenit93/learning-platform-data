# Chọn màu có độ tương phản và không chỉ dựa vào đỏ hoặc xanh

Hãy tưởng tượng một dashboard Grafana của dịch vụ checkout đang được chiếu trong phòng trực sự cố. Hàng đầu hiển thị một ô **màu xanh** và một ô **màu đỏ** nhưng không có chữ: hai ô khác nhau, song người trực không biết ô nào đại diện cho error ratio, ô nào đại diện cho tình trạng datasource. Một đồng nghiệp gặp khó khăn khi phân biệt đỏ–xanh; người khác đang xem dashboard trên máy tính bảng có màn hình tối. Khi không có nhãn và tương phản không đủ, thông tin quan trọng nhất lại khó đọc nhất.

**Màu sắc phải hỗ trợ việc hiểu dữ liệu, chứ không được là con đường duy nhất để hiểu dữ liệu.** Một dashboard có thể đẹp và vẫn khó sử dụng. Mục tiêu của bài học là giúp bạn chọn bảng màu đủ tương phản, dùng màu nhất quán theo ngữ nghĩa và luôn truyền tải tín hiệu quan trọng bằng **ít nhất một kênh không phụ thuộc màu**, như chữ, giá trị, ký hiệu, đường kẻ, vị trí hoặc cách sắp xếp.

Bài học thuộc chương **Thiết kế giao diện** trong module **OBSERVABILITY_VISUALIZATION_GRAFANA**. Phạm vi module là thiết kế dashboard Grafana để truy vấn và trực quan hóa metrics, logs và traces từ Prometheus, Loki, Tempo hoặc nguồn tương thích; sử dụng Explore, panels, variables, transformations, liên kết tín hiệu, phân quyền và provisioning để điều tra sự cố hệ thống. Nội dung sau tập trung vào tính dễ đọc, độ tương phản và cách dùng màu có trách nhiệm trong những giao diện này.

Sau bài học, bạn có thể:

- Phân biệt **tương phản chữ/nền**, **tương phản đối tượng đồ họa** và **khả năng phân biệt giữa các series**.
- Giải thích các mốc tham chiếu WCAG: 4,5:1 cho chữ thông thường; 3:1 cho chữ lớn; 3:1 cho thông tin phi văn bản quan trọng.
- Thiết kế trạng thái **Healthy / Warning / Critical / No traffic / No data** có chữ hoặc ký hiệu, không chỉ dùng xanh/đỏ.
- Chọn màu phù hợp với dữ liệu phân loại, tuần tự, phân kỳ và trạng thái.
- Cấu hình Grafana Stat, Time series, Table, Bar gauge, Gauge, Heatmap, State timeline và liên kết điều tra để dễ đọc.
- Kiểm tra dashboard ở dark/light theme, chế độ thang xám, các mô phỏng suy giảm nhận biết màu và màn hình nhỏ.
- Phân biệt lỗi quan sát (No data, stale) với giá trị 0 thật khi tô màu trạng thái dịch vụ.
- Thực hành kiểm tra và sửa một dashboard checkout bằng tiêu chí nghiệm thu có thể quan sát.

## 1. Màu là một kênh mã hóa, không phải dữ liệu

### 1.1. Người xem thực sự cần biết điều gì?

Trước khi chọn màu, hãy viết ra thông điệp mà biểu đồ cần truyền tải:

| Thông tin | Điều người xem cần biết | Kênh không phụ thuộc màu |
| --- | --- | --- |
| Trạng thái dịch vụ | Đang ổn, suy giảm, nghiêm trọng hay thiếu dữ liệu | Chữ trạng thái và giá trị SLI |
| Tỷ lệ lỗi | Lỗi bao nhiêu và tăng từ khi nào | Giá trị %, đường thời gian, nhãn ngưỡng |
| Latency | p50/p95/p99 khác nhau thế nào | Legend có tên, kiểu nét và tooltip |
| Nguồn dữ liệu | Dữ liệu mới hay bị mất | Nhãn No data, Last updated, kiểm tra scrape |
| Phân phối | Khu vực mật độ thấp/cao | Trục, thang số, legend, tooltip |
| Logs | Dòng nào có level Error/Warning | Tên level, timestamp, message |
| Traces | Span nào chậm/lỗi và quan hệ cha con | Duration, span name, status, vị trí cây |

Màu có thể giúp mắt nhìn nhanh, nhưng người xem phải trả lời được các câu hỏi trên **khi bỏ hết màu**.

### 1.2. Ba vai trò màu cần tách biệt

Trong dashboard Grafana, màu thường đóng một trong ba vai trò:

1. **Màu phân loại (categorical):** phân biệt các series như checkout, inventory và payment. Các màu này không nhất thiết có thứ tự hơn/kém.
2. **Màu định lượng (sequential/diverging):** thể hiện cường độ hoặc mức lệch của một đại lượng như latency heatmap, saturation hoặc biến thiên quanh baseline.
3. **Màu trạng thái (semantic):** gắn với ý nghĩa vận hành như bình thường, cảnh báo, nghiêm trọng hoặc không xác định.

Không trộn ba vai trò tùy tiện. Nếu đường checkout luôn xanh lam ở dashboard A nhưng chuyển sang đỏ ở dashboard B chỉ vì auto palette, người trực phải học lại ý nghĩa. Nếu màu đỏ ở biểu đồ traffic có nghĩa “một service bất kỳ” nhưng ở panel bên cạnh lại có nghĩa “lỗi nghiêm trọng”, hãy dùng nhãn thật rõ để tránh hiểu sai.

### 1.3. Quy tắc kiểm tra nhanh: bỏ màu còn hiểu được không?

Với mỗi panel, tưởng tượng nó được in đen trắng hoặc gửi trong một ảnh nén:

- Các series có còn nhận ra bằng tên hay nét đường không?
- Có đọc được lỗi và độ trễ bằng số không?
- Panel critical có hiện chữ **CRITICAL** không?
- Người xem có phân biệt **0% error** và **No data** không?
- Tooltip, legend và bảng có cho biết ngữ cảnh service/route/time range không?

Nếu câu trả lời là “không”, hãy bổ sung nhãn, giá trị, ký hiệu, mẫu nét hoặc bố cục trước khi đổi sang một màu khác.

## 2. Hiểu độ tương phản và các mốc WCAG

### 2.1. Tương phản là quan hệ giữa màu tiền cảnh và nền

Một màu không tự có “độ tương phản cao”. Độ tương phản phụ thuộc **cặp màu**: chữ và nền, đường biểu đồ và vùng plot, đường viền hoặc trạng thái focus và màu xung quanh.

Ví dụ, chữ xám nhạt có thể rất dễ đọc trên nền đen nhưng khó đọc trên nền trắng. Một đường vàng sáng có thể nổi bật trên dark theme song biến mất trên light theme.

Theo cách đo tương phản dựa trên độ chói tương đối của WCAG:

\[
\mathrm{ContrastRatio}=\frac{L_{\mathrm{sáng}}+0.05}{L_{\mathrm{tối}}+0.05}
\]

Trong đó \(L\) là độ chói tương đối từ 0 (đen) đến 1 (trắng); tỷ số từ **1:1** (không có tương phản) đến **21:1** (đen với trắng). Độ chói không phải giá trị trung bình trực tiếp của ba kênh RGB; phải tuyến tính hóa các thành phần sRGB.

### 2.2. Các ngưỡng tham chiếu hữu ích

| Thành phần | Mốc tương phản WCAG AA thường áp dụng | Ví dụ trong Grafana |
| --- | ---: | --- |
| Chữ thông thường | Ít nhất **4,5:1** | Panel title, text, legend, value |
| Chữ lớn | Ít nhất **3:1** | Giá trị Stat lớn, tiêu đề lớn đủ điều kiện |
| Thông tin phi văn bản quan trọng | Ít nhất **3:1** với màu kề cận thích hợp | Đường biểu đồ mang thông tin, biểu tượng trạng thái, ranh giới control cần nhận biết |
| Chữ thông thường theo mức AAA (tham khảo nâng cao) | **7:1** | Khu vực cần tăng độ dễ đọc |

Theo WCAG, “chữ lớn” được hiểu theo ngưỡng kích thước tương đương **18 pt thông thường** hoặc **14 pt đậm**; không phải bất kỳ chữ nào được tô đậm đều được dùng ngưỡng 3:1. Một số trường hợp có ngoại lệ trong tiêu chí WCAG; đây là mốc thiết kế thực dụng, không phải tuyên bố rằng chỉ đạt các số này là toàn dashboard đã đạt WCAG.

**Ví dụ dễ kiểm chứng:** chữ đen `#000000` trên nền trắng `#FFFFFF` có tỷ số **21:1**. Chữ xám `#777777` trên nền trắng có tỷ số xấp xỉ **4,48:1**, sát nhưng **dưới** mức 4,5:1 dành cho chữ thông thường. Thay đổi nền hay font size sẽ thay yêu cầu đánh giá.

### 2.3. Biểu đồ có thể đạt tương phản chữ mà vẫn khó đọc

Một dashboard có label màu trắng đủ tương phản nhưng các đường series vàng nhạt trên plot trắng gần như biến mất. Ngược lại, thanh status có màu rõ nhưng **chữ nằm bên trong thanh** lại không đủ tương phản với chính nền thanh.

Kiểm tra tách biệt:

1. **Text–background:** tên metric, con số, chú giải, tooltip, value mappings.
2. **Graphical object–adjacent color:** đường series, đường ngưỡng, ranh giới ô hoặc thành phần trạng thái.
3. **Series–series discrimination:** các đường khác nhau có dễ phân biệt không, kể cả khi đều tương phản với nền?
4. **Focus/interaction:** khi dùng bàn phím hoặc hover, trạng thái focus/selection có nhận ra được không?

Một cặp màu vượt 3:1 so với nền không có nghĩa hai series cũng khác biệt đối với mọi người xem. Do đó cần mã hóa bổ sung ngoài màu.

### 2.4. Đường mảnh, nền trong suốt và font nhỏ làm giảm độ dễ đọc

Tỷ số màu trên lý thuyết có thể cao, nhưng đường chỉ rộng 1 px, opacity thấp, anti-aliasing và độ sáng màn hình vẫn làm dữ liệu khó thấy. Khi thiết kế:

- Tăng độ dày những đường quan trọng thay vì chỉ tăng độ bão hòa.
- Tránh đường grid quá đậm cạnh tranh với dữ liệu; nhưng vẫn giữ trục và ngưỡng cần thiết nhìn thấy được.
- Không đặt text nhỏ trên vùng gradient hoặc ô background liên tục thay đổi mà chưa kiểm tra tương phản.
- Hạn chế dùng opacity rất thấp cho series quan trọng hoặc critical annotations.
- Thử cả dark và light theme; đừng chỉ xem giao diện nơi bạn tạo dashboard.

### 2.5. Đo tương phản theo màu đã render

Đừng chỉ nhìn HEX trong cấu hình. Màu hiển thị thực còn phụ thuộc theme, opacity, background, hover, panel transparency và trình duyệt.

Quy trình đo đáng tin cậy:

1. Lấy foreground và background của **trạng thái thực tế** bằng color picker/contrast checker.
2. Tính tỷ số màu; đối chiếu mốc tương ứng.
3. Đo lại khi threshold khiến màu thay đổi, khi tooltip mở, khi panel được chọn và khi chuyển theme.
4. Thử ở kích cỡ màn hình và mức zoom thường dùng.
5. Ghi kết quả với cặp màu cụ thể, ví dụ “text Stat cảnh báo trên dark theme”, không chỉ ghi “palette đạt chuẩn”.

Không mặc định một color palette được quảng cáo là “colorblind safe” cũng đạt tương phản chữ ở mọi background.

## 3. Vì sao không được chỉ dùng đỏ và xanh?

### 3.1. Đỏ–xanh không phải tín hiệu phổ quát

Các dạng khác biệt trong cảm nhận màu, đặc biệt liên quan dải đỏ–xanh lá, có thể khiến hai trạng thái vốn “rõ” với người thiết kế trở nên gần giống nhau. Điều kiện ánh sáng, chất lượng màn hình, tuổi tác, suy giảm thị lực hoặc ảnh chụp màn hình cũng ảnh hưởng.

Một dashboard chỉ có hai chấm màu:

```text
● checkout     ● inventory
```

không nói được dấu chấm nào Healthy và dấu nào Critical khi mất màu. Ngay cả với người phân biệt màu tốt, họ vẫn phải ghi nhớ legend ở nơi khác.

### 3.2. Truyền cùng một trạng thái qua nhiều kênh

Thay vì một ô chỉ đổi màu, thiết kế:

| Trạng thái | Nhãn chữ | Ký hiệu phụ trợ | Ý nghĩa vận hành |
| --- | --- | --- | --- |
| Healthy | **OK** | ✓ | Có dữ liệu hợp lệ và các tiêu chí được xác nhận đáp ứng |
| Warning | **WARNING** | ! | Một chỉ số vượt ngưỡng cảnh báo |
| Critical | **CRITICAL** | ✕ | Có dấu hiệu nghiêm trọng theo quy tắc đã công bố |
| No traffic | **NO TRAFFIC** | – | Gần như không có request hợp lệ trong cửa sổ |
| No data | **NO DATA** | ? | Không có dữ liệu đủ tin cậy để đánh giá |

Ký hiệu chỉ là **bổ sung**, không thay nhãn. Các trạng thái mang ví dụ ý nghĩa; logic cụ thể phải được lấy từ SLI/SLO, telemetry freshness và policy của từng service.

### 3.3. Redundant encoding trong biểu đồ

Đối với hai Time series “p95 latency” và “SLO threshold”:

- Dùng **màu khác nhau** nếu phù hợp.
- Dùng **nét liền** cho dữ liệu và **nét đứt/chấm** cho đường mục tiêu.
- Ghi nhãn `p95 latency` và `SLO 300 ms` trong legend hoặc annotation.
- Dùng tooltip hiển thị giá trị có đơn vị.
- Nếu cần, hiển thị thêm một Stat giá trị p95 và trạng thái `ABOVE TARGET`.

Một người không phân biệt được màu đường vẫn thấy nét, tên và con số.

### 3.4. Màu không thay thế vị trí hay thứ tự

Trong Table, sắp xếp lỗi giảm dần giúp hàng có tác động lớn lên đầu. Trong Time series, đánh dấu vùng thời gian sự cố và dùng legend tên đầy đủ. Trong Bar gauge, hiển thị thanh dài/ngắn với số và tên service. Các cách này truyền tải thứ tự và mức độ ngay cả khi mất màu.

### 3.5. Không dùng ký hiệu đơn lẻ làm giải pháp “thay màu”

Một biểu tượng ✕ không kèm chữ có thể khó hiểu với người không quen quy ước hoặc công nghệ hỗ trợ. Một emoji cũng có thể hiển thị khác nhau giữa các hệ điều hành. Gắn ký hiệu với **nhãn văn bản** và ý nghĩa nghiệp vụ tường minh: “CRITICAL — 5xx 4,8%, vượt ngưỡng 2%”.

## 4. Chọn bảng màu phù hợp loại dữ liệu

### 4.1. Bảng màu phân loại

Khi cần so sánh các services hoặc nhiều series không có thứ tự, hãy dùng các màu đủ phân biệt với nhau và với background. Một tập màu minh họa có thể bắt đầu từ:

| Series | Màu ví dụ | Nhãn bắt buộc |
| --- | --- | --- |
| Checkout | Xanh lam `#0072B2` | `checkout` |
| Inventory | Cam `#E69F00` | `inventory` |
| Payment | Tím hồng `#CC79A7` | `payment` |
| Gateway | Xanh lục lam `#009E73` | `gateway` |

Đây là các màu minh họa thường dùng cho việc phân biệt nhóm, **không phải chứng nhận đã đạt 3:1 trên mọi theme**, và cũng không thay thế nhãn. Nếu màu nào không tương phản với nền thực, điều chỉnh sáng/tối hoặc đổi màu. Nên dùng ít series trên một panel; chuyển phần lớn sang Table hoặc drilldown khi số lượng quá nhiều.

### 4.2. Bảng màu tuần tự

Màu tuần tự biểu diễn thứ tự từ thấp đến cao, ví dụ thời gian xử lý, số requests hoặc mật độ histogram. Thang tuần tự nên thay đổi độ sáng rõ ràng, có legend và giá trị; không nên dùng dải “cầu vồng” khiến mức tăng trông như nhiều nhóm rời rạc.

Ví dụ Heatmap latency:

```text
Mật độ request (events/s) tăng dần:
thấp  →  trung bình  →  cao
ít đậm                đậm hơn

Trục dọc: latency bucket (ms)
Trục ngang: timestamp
Tooltip: bucket + time + count/rate
```

Quan trọng: trong Heatmap phổ biến, màu thường mã hóa **số lượng/mật độ quan sát trong bucket**, còn latency được mã hóa bởi **vị trí trên trục dọc**. Không nói “ô càng đỏ thì latency càng chậm” nếu màu thực sự biểu thị count.

### 4.3. Bảng màu phân kỳ

Màu phân kỳ phù hợp với dữ liệu có mốc trung tâm có ý nghĩa, ví dụ sai lệch so với baseline hoặc tăng/giảm so với SLO. Hai phía cần khác nhau về hướng hoặc sắc độ, nhưng cũng cần:

- Mốc trung tâm được ghi rõ là `0`, `baseline` hoặc `target`.
- Trục/legend có nhãn âm, dương và đơn vị.
- Các mức độ lớn/nhỏ thể hiện bằng vị trí hoặc độ đậm, không chỉ hue.
- Tooltip hiển thị giá trị cụ thể.

Không mặc định màu xanh là tốt và màu đỏ là xấu nếu metric có ý nghĩa ngược, ví dụ độ trễ giảm là tốt còn throughput tăng có thể trung tính.

### 4.4. Bảng màu ngữ nghĩa

Với trạng thái vận hành, ưu tiên **định nghĩa thống nhất** hơn lựa chọn màu cố định:

| Trạng thái | Màu có thể dùng | Bắt buộc hiển thị thêm |
| --- | --- | --- |
| Healthy | Xanh lục lam hoặc trung tính | `OK`, giá trị/đơn vị, cửa sổ tính |
| Warning | Cam hoặc vàng đậm | `WARNING`, mức vượt ngưỡng |
| Critical | Đỏ sẫm hoặc tím đỏ dễ phân biệt | `CRITICAL`, triệu chứng và ngưỡng |
| No traffic | Xám có độ tương phản tốt | `NO TRAFFIC`, số requests |
| No data | Nền trung tính riêng | `NO DATA`, nguồn và thời điểm cập nhật |

Các màu đề xuất là **vai trò** cần đo lại theo theme. Không mặc định “Critical phải đỏ” hoặc “Healthy phải xanh”; màu trạng thái không được trở thành thông tin duy nhất.

### 4.5. Giữ bảng màu nhất quán giữa dashboards

Nếu checkout luôn là xanh lam trong service comparison, giữ màu đó khi chuyển từ dashboard overview sang dashboard dependency. Nếu Error luôn dùng một kiểu nhấn, giữ cùng kiểu nhấn trên Stat, Table và annotations. Tuy nhiên, một đường series có màu đỏ vì phân loại không được làm người xem nhầm với trạng thái lỗi: hãy thêm tên series và phân biệt semantic palette với categorical palette.

## 5. Độ tương phản phải được kiểm tra theo theme

### 5.1. Dark theme và light theme có nền khác nhau

Grafana cho phép người dùng xem dashboard theo theme và cấu hình giao diện tương ứng. Một màu xanh lam đậm trên dark theme có thể rất khó nhìn, trong khi vàng sáng trên light theme có thể không tách khỏi plot background. Vì vậy, không phê duyệt palette chỉ dựa trên một ảnh chụp dashboard.

Một bảng kiểm theo từng theme:

| Thành phần | Dark theme | Light theme |
| --- | --- | --- |
| Text title/legend | Đo trên nền panel tối | Đo trên nền panel sáng |
| Đường chính | Thấy rõ trên plot tối | Thấy rõ trên plot sáng |
| Đường ngưỡng | Nhìn ra nét và nhãn | Nhìn ra nét và nhãn |
| Ô Stat đổi màu nền | Chữ không chìm vào background | Chữ không chìm vào background |
| Tooltip và dropdown | Đọc được cả text và focus | Đọc được cả text và focus |
| No data / warning | Có chữ riêng và đủ contrast | Có chữ riêng và đủ contrast |

### 5.2. Đừng tô kín cả panel chỉ để truyền trạng thái

Color mode của Stat có thể tô **giá trị** hoặc **nền**. Nền có màu rất mạnh làm tăng độ chú ý, nhưng nếu áp dụng rộng có thể khiến người trực khó đọc những panel quan trọng khác; nền màu cũng dễ làm chữ và icon mất tương phản.

Thực hành tốt:

- Ưu tiên text có nhãn, con số lớn và nền trung tính cho overview nhiều panels.
- Chỉ dùng background color cho một số trạng thái cần chú ý đặc biệt.
- Thử cả màu threshold bình thường và trạng thái cảnh báo/critical.
- Nếu dùng nền màu, chọn màu chữ theo **chính nền đó**, không mặc định text trắng hoặc text đen đều phù hợp.

### 5.3. Phân biệt màu đường, màu vùng và độ mờ

Time series cho phép sử dụng line style, fill opacity, gradient hoặc overrides tùy phiên bản Grafana. Khi tô vùng dưới đường, đừng để fill opacity che series khác hoặc làm đường ngưỡng không rõ. Trên stacked chart, việc dùng nhiều lớp màu có thể gây khó hiểu: chú giải, tooltip và thứ tự series phải đủ rõ khi người xem bỏ màu.

### 5.4. Không dùng mã màu như một cam kết tương phản

Các mã HEX trong bài chỉ giúp minh họa ý tưởng. Một màu có thể đạt tỷ lệ tương phản trên nền `#FFFFFF` nhưng không đạt trên một ô Table có background khác. Khi copy màu vào Grafana, đo **màu đã render sau opacity và theme**. Nếu một override đổi màu dựa trên metric, phải đo mọi trạng thái có thể được hiển thị, không chỉ trạng thái mặc định.

## 6. Thực hiện trên Grafana: field options, thresholds và value mappings

### 6.1. Bắt đầu từ dữ liệu thay vì chọn màu trước

Trong một dashboard được phép chỉnh sửa:

1. Mở panel cần điều chỉnh, chọn **Edit**.
2. Xem **Query** và kết quả dữ liệu. Kiểm tra field name, type, unit, labels, time range.
3. Chọn visualization phù hợp với câu hỏi: Stat, Time series, Table, Gauge hoặc loại khác.
4. Trong **Standard options**, đặt Unit, Decimals, Min/Max và Display name nếu cần.
5. Cấu hình **Thresholds** hoặc **Value mappings** theo policy đã xác nhận.
6. Dùng **Overrides** khi các fields trong cùng panel có cách hiển thị khác nhau.
7. Xem thử panel ở trạng thái OK, Warning, Critical, No traffic và No data.
8. Lưu dashboard, thử dark/light theme và kiểm tra bằng trình đo tương phản.

Tên và vị trí các nhóm tùy Grafana version/visualization. Điểm cốt lõi là giá trị/ngữ nghĩa phải đúng **trước** khi thay màu.

### 6.2. Thresholds cần có ngưỡng, chiều tốt/xấu và đơn vị rõ ràng

Ví dụ dịch vụ checkout quy ước riêng cho **tỷ lệ lỗi HTTP 5xx**:

| Tỷ lệ lỗi trong cửa sổ 5 phút | Trạng thái ví dụ | Cách hiển thị |
| ---: | --- | --- |
| Dưới 0,5% | OK | `OK — 5xx 0,2%` |
| Từ 0,5% đến dưới 2% | WARNING | `WARNING — 5xx 1,1%` |
| Từ 2% trở lên | CRITICAL | `CRITICAL — 5xx 4,8%` |
| Không có traffic hợp lệ | NO TRAFFIC | `NO TRAFFIC — 0 req/s` |
| Thiếu dữ liệu / stale | NO DATA | `NO DATA — scrape missing` |

Các ngưỡng 0,5% và 2% **chỉ là ví dụ học tập**, không phải ngưỡng chung cho mọi dịch vụ. Error ratio là một tỷ số từ 0 đến 1, nên ngưỡng tương ứng trong field dữ liệu là **0,005** và **0,02**, không phải 0,5 và 2 nếu query chưa nhân 100.

**Chú ý:** Threshold đổi màu theo giá trị và không tự giải quyết điều kiện No traffic hay No data. Một hệ thống có 0 request và 0 lỗi **không** được kết luận “OK” chỉ vì phép chia hoặc mapping đã thay kết quả trống bằng 0.

### 6.3. Ví dụ fragment cấu hình thresholds trong dashboard JSON

Đoạn dưới minh họa cấu trúc cấu hình field của một panel dùng fraction 0–1:

```json
{
  "fieldConfig": {
    "defaults": {
      "unit": "percentunit",
      "min": 0,
      "max": 1,
      "thresholds": {
        "mode": "absolute",
        "steps": [
          { "color": "#475569", "value": null },
          { "color": "#A16207", "value": 0.005 },
          { "color": "#C026D3", "value": 0.02 }
        ]
      }
    },
    "overrides": []
  }
}
```

Đây là **fragment minh họa**, chưa phải dashboard JSON hoàn chỉnh và chưa bao gồm query, text labels hoặc trạng thái No data. Chọn màu ở đây nhằm minh họa việc không mặc định chỉ dùng đỏ/xanh. **Không kết luận các HEX này đạt tương phản** nếu chưa đo trên foreground/background và theme cụ thể. Với panel dùng giá trị phần trăm 0–100 thay vì fraction, các ngưỡng phải đổi tương ứng.

### 6.4. Value mappings phải truyền thông tin bằng chữ

Value mappings hữu ích khi field thực sự đại diện cho mã trạng thái rời rạc hoặc khoảng giá trị. Ví dụ query chuẩn hóa trạng thái thành:

```text
0 → OK
1 → WARNING
2 → CRITICAL
3 → NO TRAFFIC
4 → NO DATA
```

Trong panel editor, cấu hình mapping theo value hoặc range, chọn nhãn dễ hiểu và màu nếu cần. Phải có **logic dữ liệu** ở upstream xác định các mã đó; value mapping chỉ hiển thị giá trị được trả về, không tự kiểm chứng dữ liệu còn tươi hay SLO đã đạt.

Khi trạng thái cần lý do, hiển thị kèm giá trị như `5xx 4,8%` hoặc đặt panel error ratio ngay cạnh. Nếu dùng Stat chỉ hiện chữ CRITICAL mà không có giá trị và ngưỡng, người trực vẫn thiếu thông tin để hành động.

### 6.5. Field overrides giúp giữ quy ước giữa các series

Nếu Time series có nhiều fields:

1. Chọn **Overrides → Add field override**.
2. Chọn field theo tên, regex hoặc thuộc tính phù hợp.
3. Đặt display name, color, line style, line width, show points hoặc các tùy chọn được visualization hỗ trợ.
4. Giữ tên series trong legend và tooltip.
5. Thử sau khi labels/variables thay đổi để bảo đảm override vẫn khớp.

Ví dụ:

| Field | Màu (tùy theme) | Phong cách phụ trợ | Legend |
| --- | --- | --- | --- |
| p50 | Màu phân loại A | Nét mảnh | `p50 — ms` |
| p95 | Màu phân loại B | Nét rõ hơn | `p95 — ms` |
| p99 | Màu phân loại C | Nét chấm nếu hỗ trợ | `p99 — ms` |
| SLO target | Màu trung tính tương phản tốt | Nét đứt, hoặc threshold line có nhãn | `Target — 300 ms` |

Không giả định mọi visualization hỗ trợ cùng kiểu nét/điểm. Nếu series không thể phân biệt bằng hình thức nét ở phiên bản đang dùng, hãy chia thành small multiples hoặc panels riêng thay vì chỉ chọn thêm hue.

### 6.6. Chỉ chọn phép biến đổi khi ý nghĩa dữ liệu đúng

Transformations như Organize fields, Reduce, Join by field hoặc Labels to fields giúp bố trí dữ liệu cho Table/Stat, nhưng **không sửa được semantics sai**. Nếu join hai metric theo service mà thiếu environment, bạn có thể ghép nhầm hàng production với staging; nếu Reduce chọn Last trong khi series đã stale, panel có thể hiện giá trị cũ thành “mới”.

Đặt data correctness trước styling; sau mỗi transformation, kiểm tra lại:

- Field được tô màu đúng với metric nào?
- Unit đã chuyển đúng chưa?
- Một hàng bị null có bị map thành 0 không?
- Data link còn giữ đúng service/route không?
- Tên và màu field có ổn định khi variable thay đổi không?

## 7. Mã hóa ngoài màu theo từng visualization

### 7.1. Stat: ưu tiên tên trạng thái và con số

Stat hữu ích cho error ratio, p95 latency, request rate và SLO burn rate, nhưng dễ bị thiết kế thành “một ô xanh/đỏ”. Hãy cấu hình:

- Panel title nêu metric và cửa sổ: `5xx error ratio — last 5m`.
- Value có unit: `4,8%` hoặc `420 ms`.
- Text bổ sung: `CRITICAL` hoặc `ABOVE TARGET` nếu policy yêu cầu.
- Threshold color chỉ là tín hiệu phụ.
- Description ghi rõ ngưỡng và event population.
- No data state riêng, không ẩn dưới màu normal.

Nếu Stat không đủ chỗ chứa cả nhãn trạng thái, giá trị và ngưỡng, dùng hai Stats cạnh nhau hoặc một Table nhỏ có cột Status/Value/Threshold, không cố ép mọi thông tin vào màu nền.

### 7.2. Time series: tên, nét đường, trục và chú giải

Với biểu đồ p50/p95/p99:

- Dùng legend với đủ tên và đơn vị; không chỉ hiển thị swatches.
- Đặt đường quan trọng dày hơn nếu cần.
- Dùng override Solid/Dash/Dots phù hợp cho đường mục tiêu so với đường dữ liệu.
- Tooltip nên hiển thị tên field, timestamp và giá trị.
- Đường ngưỡng cần nhãn; nếu không hỗ trợ nhãn trực tiếp, đặt trong panel title/description hoặc legend của series riêng.
- Tránh quá nhiều series cùng màu và quá nhiều điểm không đọc được.

Với đồ thị error ratio, chọn Unit phù hợp với scale 0–1 hoặc 0–100 và để trục/tooltip thể hiện giá trị **theo phần trăm**. Đường màu cảnh báo không thay thế số.

### 7.3. Table: màu ô chỉ là lớp nhấn

Table phù hợp để so sánh nhiều dịch vụ/route:

| Route | Request/s | 5xx (%) | p95 (ms) | Status |
| --- | ---: | ---: | ---: | --- |
| `GET /catalog` | 120 | 0,1 | 85 | **OK** |
| `POST /orders` | 45 | 2,4 | 680 | **CRITICAL** |
| `GET /stock` | 0 | — | — | **NO TRAFFIC** |
| `POST /pay` | — | — | — | **NO DATA** |

Đây là dữ liệu giả định; dấu “—” không đồng nghĩa 0. Có thể bật Colored text/Colored background/Gauge cell type theo phiên bản Grafana, nhưng giữ:

- Tên cột và đơn vị.
- Giá trị số (nếu hợp lệ).
- Trạng thái chữ đầy đủ.
- Thứ tự sort có ý nghĩa, ví dụ Error count hoặc ratio có xét traffic.
- Data link để điều tra route, không chỉ ô màu.

Chọn các màu ô sao cho text vẫn đủ tương phản trên nền ô; nếu không, chuyển sang colored text + background trung tính.

### 7.4. Bar gauge và Gauge: độ dài, số và mốc

Thanh Gauge/Bar gauge cần thể hiện:

- Giá trị và unit.
- Min/Max có ý nghĩa.
- Mốc target/threshold.
- Tên dịch vụ/instance.
- Thứ tự so sánh.

Ví dụ `CPU 0,82 cores` khác `CPU 82% limit`; hãy ghi đơn vị thật. Nếu gauge chuyển màu ở 80% nhưng không có số hay nhãn, người trực không biết nó vượt ngưỡng bao xa.

### 7.5. Heatmap: trục, density legend và tooltip

Heatmap thường dùng màu để biểu thị mật độ trong bucket. Cần giữ trục thời gian, bucket latency và color legend hiển thị dải số. Khi người xem không phân biệt được các sắc độ lân cận, tooltip/hover cho giá trị tại bucket giúp đọc chính xác.

Nếu quyết định phụ thuộc vào một mức mật độ cụ thể, cân nhắc hiển thị thêm Time series p95/p99 hoặc bảng số liệu, thay vì bắt người xem ước lượng chỉ bằng màu Heatmap.

### 7.6. State timeline và status history: phải có tên trạng thái

Các trạng thái như `Ready`, `NotReady`, `Deploying` và `Unknown` cần value mappings có **chữ hiển thị**. Cấu hình tooltip để xem start/end/duration; sử dụng legend mô tả trạng thái và kiểm tra gap khi dữ liệu thiếu.

Không dùng chung màu normal cho giá trị `Unknown` chỉ vì nó chưa có mapping. Một khoảng data gap trên timeline không phải bằng chứng workload đã hoạt động bình thường.

### 7.7. Logs: severity không chỉ là màu

Trong Logs visualization của Loki, màu level có thể giúp quét nhanh. Tuy nhiên, người xem vẫn phải đọc được:

- Timestamp.
- Severity text như `ERROR`, `WARN`, `INFO`.
- Service/stream label.
- Message.
- Trace ID hoặc request ID nếu có.

Không tô đỏ cả một log line mà bỏ level text. LogQL query và filters phải dùng field values thật; màu hiển thị không thay thế error classification.

### 7.8. Traces: cấu trúc và duration quan trọng hơn màu

Trong Tempo Trace view, đọc span name, service, status, duration, start offset, indentation và quan hệ parent-child. Màu có thể nhấn spans lỗi hoặc critical path, nhưng không thể thay:

- Span status và error event.
- Nhãn operation/service.
- Giá trị duration.
- Dòng thời gian và overlap.
- Link tới logs/metrics.

Critical path không đồng nghĩa span có màu rực nhất, và một span Error không nhất thiết chứng minh toàn request thất bại. Nhìn vào span details trước khi kết luận.

### 7.9. Annotations: mốc và mô tả phải đi cùng nhau

Annotation đánh dấu deploy hoặc incident có thể là một vạch màu trên đồ thị, nhưng nên có timestamp, title, description và link đến release/incident record (nếu được phép). Hai annotations sát nhau không nên chỉ khác màu; tên sự kiện và thời điểm giúp người xem hiểu rõ ngữ cảnh.

## 8. Trạng thái vận hành: tránh nhầm “khỏe” với “không có dữ liệu”

### 8.1. Một lỗi UI có thể bắt đầu từ một phép tính đúng nhưng thiếu ngữ cảnh

Giả sử query cho error ratio trả 0. Đó có thể là:

- Service có traffic và đúng là không có lỗi trong cửa sổ.
- Service không nhận request nào, nên tỷ lệ lỗi không xác định hoặc không có ý nghĩa.
- Không có series error vì metric chưa phát sinh nhãn 5xx.
- Telemetry đã mất và giá trị cuối cùng còn lưu trong panel.
- Filters chọn sai environment hoặc service.

Không thể quyết định “Healthy” chỉ dựa vào màu của giá trị 0.

### 8.2. Phân biệt năm trạng thái cơ bản

| Trạng thái | Dữ liệu và ý nghĩa | Hiển thị khuyến nghị |
| --- | --- | --- |
| OK | Metrics đủ mới, có traffic hợp lệ và đạt policy | `OK — 5xx 0,1% / 110 req/s` |
| Warning | Metrics mới, vượt ngưỡng cảnh báo | `WARNING — p95 420 ms > 300 ms` |
| Critical | Metrics mới, vượt ngưỡng nghiêm trọng | `CRITICAL — 5xx 4,8% ≥ 2%` |
| No traffic | Telemetry hoạt động, requests bằng 0 hoặc dưới ngưỡng tối thiểu | `NO TRAFFIC — 0 req/s` |
| No data | Thiếu hoặc stale telemetry; chưa thể đánh giá | `NO DATA — last sample 8m ago` |

Đây là ví dụ về **hợp đồng hiển thị**; xác định ngưỡng theo SLO và workload thực tế. Có những hệ thống **không traffic là bình thường** (batch service); cũng có hệ thống zero traffic là dấu hiệu outage. Không dùng màu để quyết định thay cho quy tắc vận hành.

### 8.3. Một state machine đơn giản

```mermaid
flowchart TD
    A["Có dữ liệu metrics hợp lệ và đủ mới?"] -->|Không| N["NO DATA: hiện lý do và thời điểm gần nhất"]
    A -->|Có| B{"Request volume đủ để đánh giá?"}
    B -->|Không| T["NO TRAFFIC: hiện 0 req/s"]
    B -->|Có| C{"Vượt ngưỡng nghiêm trọng?"}
    C -->|Có| D["CRITICAL: nhãn + giá trị + ngưỡng"]
    C -->|Không| E{"Vượt ngưỡng cảnh báo?"}
    E -->|Có| W["WARNING: nhãn + giá trị + ngưỡng"]
    E -->|Không| O["OK: nhãn + giá trị + thời gian"]
```

Đây là **mô hình khái niệm**, không phải quy tắc Grafana tự tạo chỉ bằng value mappings. Phải có query, expressions hoặc hệ thống upstream xác định health, traffic và freshness. Không triển khai state machine nếu thiếu dữ liệu cần thiết.

### 8.4. Staleness cần được nói bằng chữ

Một Time series có thể cho cảm giác “còn xanh” khi giá trị cuối cùng cũ. Kiểm tra scrape timestamp/data freshness và giới hạn lookback theo datasource. Nếu dữ liệu không được cập nhật trong ngưỡng chấp nhận được, hiển thị `STALE` hoặc `NO DATA`; đừng dùng Reduce Last để biến dữ liệu cũ thành “mới”.

### 8.5. Không đánh đồng threshold và alert rule

Threshold trong panel là cách **hiển thị**. Grafana Alerting có điều kiện, evaluation interval, pending period, NoData/Error handling, contact point và notification policy riêng. Một panel đỏ không chứng minh alert đã firing; một panel xám không chứng minh alert im lặng an toàn.

### 8.6. Trạng thái có thể phân biệt bằng cấu trúc UI

Một đề xuất bố cục hàng overview:

```text
┌──────────────────┬──────────────────┬──────────────────┐
│ CHECKOUT STATUS  │ 5xx ERROR RATIO  │ p95 LATENCY      │
│ CRITICAL         │ 4.8%             │ 820 ms           │
│ Error > 2%       │ Window: last 5m  │ Target: 300 ms   │
├──────────────────┴──────────────────┴──────────────────┤
│ Telemetry: FRESH (last update 14:26:10)                 │
│ Requests: 110 req/s   |   Environment: production      │
└─────────────────────────────────────────────────────────┘
```

Người xem đọc được điều gì sai mà không cần thấy màu. Màu chỉ là một lớp nhấn có thể bật/tắt.

## 9. Truy vấn minh họa: tách giá trị, dữ liệu thiếu và trạng thái

Phần này dùng Prometheus làm ví dụ vì phần lớn service health dashboard hiển thị RED metrics. Các metric/label chỉ để minh họa; dữ liệu Loki và Tempo cũng phải được kiểm tra theo schema thực tế trước khi tạo link. Trước khi thiết kế màu, query cần trả đúng metric, unit và population.

### 9.1. RPS làm ngữ cảnh cho error ratio

Giả sử ứng dụng có counter `http_requests_total` và labels `service`, `environment`, `status_code`. Query request rate:

```promql
sum(
  rate(
    http_requests_total{
      service=~"$service",
      environment=~"$environment"
    }[$__rate_interval]
  )
)
```

Kết quả là requests/second. Nếu query hợp lệ, trả 0 có thể là không phát sinh request trong cửa sổ, **không chứng minh** service đang khỏe. Nếu không trả series, hãy xem lại selectors, ingestion và target health.

### 9.2. Error ratio phải có mẫu số và điều kiện traffic

Query minh họa tính 5xx/total:

```promql
(
  sum(
    rate(
      http_requests_total{
        service=~"$service",
        environment=~"$environment",
        status_code=~"5.."
      }[$__rate_interval]
    )
  ) or vector(0)
)
/
sum(
  rate(
    http_requests_total{
      service=~"$service",
      environment=~"$environment"
    }[$__rate_interval]
  )
)
```

`or vector(0)` ở tử số minh họa cách trả 0 khi chưa có series 5xx; **nó không xử lý** tình huống không có requests hoặc thiếu toàn bộ series. Nếu mẫu số = 0, phép chia không phải một tỷ lệ lỗi hữu nghĩa. Cần panel traffic/freshness riêng và một quy tắc trạng thái kiểm tra request volume trước khi gắn nhãn OK.

Trên Stat, nếu giá trị ratio là fraction 0–1, chọn Unit hiển thị **percent (0–1)**. Với 0,024, người xem phải đọc được **2,4%**, không chỉ thấy nền màu critical.

### 9.3. p95 latency và đường mục tiêu

Với classic Prometheus histogram có suffix `_bucket` và label `le`:

```promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(
      http_request_duration_seconds_bucket{
        service=~"$service",
        environment=~"$environment"
      }[$__rate_interval]
    )
  )
)
```

Kết quả có đơn vị giây. Đặt Unit phù hợp; nếu panel hiển thị milliseconds, phải đảm bảo query/field config đổi đúng scale. Không tính p95 toàn service bằng trung bình các p95 theo pod; cần tổng hợp histogram buckets trước khi tính quantile.

Ví dụ policy p95 mục tiêu 300 ms:

- Đường dữ liệu: `p95 latency` có giá trị trong tooltip.
- Đường tham chiếu/threshold: `Target 300 ms` có nhãn.
- Nếu phân biệt bằng style được hỗ trợ, dữ liệu dùng nét liền và target dùng nét đứt.
- Một Stat hoặc text phụ có thể hiện `ABOVE TARGET — 820 ms > 300 ms`.

### 9.4. Kiểm tra khả năng quan sát độc lập

Ví dụ query scrape target:

```promql
up{job=~"$job"}
```

`up == 1` cho biết target Prometheus được scrape thành công; không tự chứng minh HTTP endpoint phục vụ khách hàng tốt. `up == 0` và **không có series** cũng khác nhau. Tùy môi trường, kiểm tra thêm service readiness, scrape freshness, external availability probe hoặc request metrics.

### 9.5. Query interval và trạng thái màu không được mâu thuẫn

`$__rate_interval` phụ thuộc cấu hình datasource và resolution. Nếu Time series dùng cửa sổ 5 phút mà Stat khác dùng 1 giờ, một panel có thể hiển thị Warning trong khi panel kia hiển thị OK. Điều đó có thể đúng về mặt dữ liệu nhưng phải được ghi **rõ cửa sổ** trong title/description.

Threshold màu phải tuân theo định nghĩa SLI/SLO/alert policy đã thống nhất; không dùng màu để che sự khác nhau giữa các cửa sổ đánh giá.

## 10. Tương tác, drilldown và thông tin bổ trợ không phụ thuộc màu

### 10.1. Tooltip không được là nơi duy nhất chứa thông tin cốt lõi

Tooltip rất hữu ích để xem timestamp, giá trị và labels chính xác, nhưng người xem không nên phải hover mới biết một panel đang báo CRITICAL. Dùng label và số ngay ở trạng thái mặc định; tooltip chỉ bổ sung chi tiết như route, instance và thời gian.

Đặc biệt với màn hình cảm ứng hoặc ảnh chụp dashboard, hover không phải một tương tác đáng tin cậy để chuyển tải tình trạng chính.

### 10.2. Data link cần là hành động dễ hiểu

Thay vì một hàng Table chỉ tô màu, cung cấp Data link với tên:

- `Xem lỗi của route trong Explore`.
- `Mở dashboard dependency inventory`.
- `Tìm trace theo Trace ID`.
- `Mở runbook checkout`.

Tên link nói rõ kết quả sau khi click; không đặt tên là “Click here” hoặc chỉ dùng một biểu tượng có màu. Giữ environment/service/time range và quyền truy cập khi chuyển sang trang khác.

### 10.3. Annotations và alert states cần chữ

Deploy annotation chỉ có một đường tím không thể cho người xem biết release nào đã triển khai. Ghi title như `Deploy checkout 2.4.1` và timestamp; tooltip/link có thể bổ sung change ticket. Tương tự, trạng thái alert phải có tên Firing, Pending, Normal, NoData hoặc Error phù hợp với Grafana version và rule state, không suy ra từ màu panel.

### 10.4. Màu không được là biện pháp bảo mật

Ẩn một series bằng opacity thấp hoặc đổi màu chữ trùng nền **không phải** cách bảo vệ dữ liệu nhạy cảm. Người có quyền truy cập datasource vẫn có thể xem thông tin qua query, tooltip hoặc Explore. Nếu logs/traces chứa dữ liệu cá nhân, dùng phân quyền folder/datasource/backend và masking đúng chính sách thay vì “giấu” bằng style.

### 10.5. Giữ bố cục ưu tiên tín hiệu quan trọng

Trong dashboard sức khỏe dịch vụ:

1. Hàng đầu có chữ trạng thái, RPS, error ratio, p95 và telemetry freshness.
2. Hàng kế tiếp có Time series và ngưỡng có nhãn.
3. Tiếp theo là Table routes/dependencies có link điều tra.
4. Phía dưới có USE metrics, Logs/Traces hoặc liên kết tới Explore.
5. Annotations cho release/incident xuất hiện trên đồ thị có liên quan.

Màu nhấn phải hướng mắt tới triệu chứng, không được làm mọi panel đều rực đến mức không còn thứ tự ưu tiên.

## 11. Tình huống thực tế: dashboard checkout khó dùng trong sự cố

### 11.1. Bản thiết kế ban đầu

Giả sử người trực nhìn thấy bốn ô:

```text
Checkout: [xanh]     Inventory: [đỏ]
Payment:  [xanh]     Database:  [xanh]
```

Không có nhãn trạng thái, con số, time range hoặc độ tươi dữ liệu. Người trực không biết inventory lỗi hay chỉ đang vượt CPU warning, còn checkout xanh vì không có lỗi hay vì mất telemetry.

Time series bên dưới có hai đường gần nhau, chỉ phân biệt bằng đỏ và xanh; legend hiển thị “A” và “B”. Khi chuyển dark sang light theme, đường màu xanh nhạt gần như biến mất.

### 11.2. Thiết kế lại dựa trên câu hỏi vận hành

Trước khi chọn palette, nhóm thống nhất:

- **OK:** có telemetry mới, đủ request volume và error ratio dưới mức cảnh báo.
- **WARNING:** có telemetry mới, error ratio vượt 0,5% trong 5 phút.
- **CRITICAL:** có telemetry mới, error ratio từ 2% trở lên trong 5 phút.
- **NO TRAFFIC:** telemetry còn hoạt động nhưng không có request hợp lệ.
- **NO DATA:** telemetry không đủ mới hoặc thiếu dữ liệu.

Các ngưỡng chỉ là ví dụ minh họa. Dashboard phải dùng SLO và incident policy thực nếu đã có.

### 11.3. Sau khi chỉnh sửa

| Dịch vụ | 5xx (%) | Request/s | Freshness | Trạng thái |
| --- | ---: | ---: | --- | --- |
| Checkout | 0,1 | 120 | 15 s | **OK** |
| Inventory | 4,8 | 68 | 12 s | **CRITICAL** |
| Payment | 0,7 | 25 | 18 s | **WARNING** |
| Database gateway | — | — | 8 min | **NO DATA** |

Thay vì chỉ nhìn màu, người trực đọc được rằng **inventory có 5xx cao**, payment có mức cảnh báo và database gateway **thiếu dữ liệu**. Cột status có thể được nhấn màu nhưng không cần màu để hiểu bảng.

### 11.4. Time series được sửa thế nào?

Đồ thị p95 latency gồm:

- Đường `Inventory p95` có legend đầy đủ và giá trị đơn vị ms.
- Đường `Checkout p95` có màu/kiểu nét khác.
- Mốc `SLO target — 300 ms` có nhãn và kiểu nét riêng.
- Tooltip nêu giá trị timestamp khi cần đọc chính xác.
- Stat `Inventory p95: 860 ms — ABOVE TARGET` ngay phía trên.

Khi chuyển sang ảnh đen trắng, đường target vẫn có thể phân biệt qua nét; legend và Stat giúp đọc được kết luận.

### 11.5. Từ nhận biết sang xác minh

Người trực bấm `Xem logs inventory` để mở Loki, chọn event time range và kiểm tra service. Sau đó mở Tempo để xem spans inventory/DB; nếu có Trace ID, liên kết qua derived fields hoặc Trace to logs.

Đây là **quy trình điều tra**, không phải bằng chứng rằng inventory chắc chắn là nguyên nhân gốc. Metrics cho thấy triệu chứng; logs/traces và dữ liệu dependency cần xác minh thời điểm, loại lỗi và phạm vi.

### 11.6. Tiêu chí đánh giá bản sửa

Một người chỉ nhìn ảnh grayscale phải trả lời được:

1. Dịch vụ nào đang Critical?
2. Critical vì chỉ số nào, giá trị bao nhiêu, so với ngưỡng nào?
3. Dịch vụ nào không có dữ liệu?
4. Đường nào là p95 và đường nào là target?
5. Bấm đâu để tìm logs/traces liên quan?

Nếu không trả lời được, thiết kế chưa đạt, dù màu trông đẹp.

## 12. Quy trình đánh giá khả năng đọc và độ tương phản

### 12.1. Kiểm tra chữ và thành phần đồ họa

Với mỗi panel quan trọng, lập danh sách cặp foreground/background:

| Khu vực cần đo | Cặp màu thực tế | Mốc cần so | Bằng chứng |
| --- | --- | --- | --- |
| Panel title | Text và nền panel | 4,5:1 nếu chữ thường | Tỷ số + theme |
| Legend | Text và nền legend | 4,5:1 nếu chữ thường | Tỷ số + theme |
| Stat value lớn | Text và nền hoặc màu ngưỡng | 3:1 nếu đạt tiêu chuẩn chữ lớn | Tỷ số + font |
| Nhãn WARNING/CRITICAL | Text và background đổi màu | 4,5:1 nếu chữ thường | Tỷ số ở mọi trạng thái |
| Đường dữ liệu quan trọng | Line và plot background | Tham chiếu 3:1 nếu cần phân biệt nội dung phi văn bản | Tỷ số + thử nhìn thực |
| Ranh giới/indicator cần nhận ra | Indicator và màu kề cận | Tham chiếu 3:1 khi thuộc phạm vi Non-text Contrast | Tỷ số + kiểm tra tương tác |

Không áp dụng ngưỡng 3:1 cho mọi chữ chỉ vì chúng nằm trong Stat. Hãy đo kích thước và độ đậm thực. Ngược lại, một line chart có độ tương phản màu tốt vẫn có thể không dùng được nếu nhiều đường không phân biệt được với nhau.

### 12.2. Tự tính tỷ lệ cho màu sRGB (tùy chọn)

Một ví dụ JavaScript thuần để **kiểm tra sơ bộ** hai màu HEX sáu ký tự:

```javascript
function luminance(hex) {
  const raw = hex.replace("#", "");
  if (!/^[0-9a-fA-F]{6}$/.test(raw)) {
    throw new Error("Expected six-digit HEX color");
  }
  const rgb = [0, 2, 4].map((i) => parseInt(raw.slice(i, i + 2), 16) / 255);
  const linear = rgb.map((c) =>
    c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4
  );
  return 0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2];
}

function contrastRatio(a, b) {
  const x = luminance(a);
  const y = luminance(b);
  return (Math.max(x, y) + 0.05) / (Math.min(x, y) + 0.05);
}

console.log(contrastRatio("#000000", "#FFFFFF").toFixed(2)); // 21.00
console.log(contrastRatio("#777777", "#FFFFFF").toFixed(2)); // about 4.48
```

Đoạn mã tính trên màu HEX **đã chọn**, chưa tính alpha compositing hoặc effects của trình duyệt. Với màu đã pha trong panel, lấy màu foreground/background sau render hoặc dùng công cụ accessibility/contrast checker để kiểm tra chính xác. Bài tập không yêu cầu chạy script trên production.

### 12.3. Kiểm tra bằng chế độ thang xám

Chuyển ảnh dashboard sang grayscale hoặc dùng công cụ mô phỏng phù hợp:

1. Ẩn màu, không ẩn text.
2. Xem lại hàng Overview: trạng thái nào Critical, No data?
3. Xem đồ thị: đường p95 khác đường target bằng nét/nhãn không?
4. Xem Table: có thể sắp xếp và đọc thứ tự ưu tiên không?
5. Xem Heatmap: trục, legend và tooltip có làm rõ dữ liệu không?
6. Ghi panel nào chỉ còn hiểu được khi có màu; ưu tiên sửa panel đó.

Grayscale không thay thế mô phỏng các dạng khác biệt nhận biết màu; đây là phép thử bổ sung đơn giản.

### 12.4. Kiểm tra nhiều kiểu suy giảm phân biệt màu

Nếu có công cụ mô phỏng, thử các kiểu thường được gọi là **protanopia, deuteranopia, tritanopia**. Điều cần đánh giá không phải “đỏ đã đổi thành màu gì”, mà là:

- Một người vẫn đọc được hai series nào tương ứng hai metric?
- Có phân biệt Warning với Critical nhờ chữ/số/ngưỡng không?
- Legend và labels còn đủ rõ?
- Có màu nào bị chìm vào background không?

Không dùng kết quả từ một mô phỏng đơn lẻ như bằng chứng mọi người đều nhìn thấy giống nhau. Phản hồi từ người sử dụng thực tế vẫn rất giá trị.

### 12.5. Kiểm tra bàn phím, focus và thao tác trên thiết bị nhỏ

Với khả năng hỗ trợ của phiên bản Grafana/browser:

- Dùng Tab/Shift+Tab qua các control chính; quan sát focus indicator.
- Kiểm tra tên các dashboard/panel links có dễ hiểu khi không hover.
- Thử mở tooltip, dropdown variable và menu nếu chúng có thể thao tác được bằng bàn phím.
- Phóng to trình duyệt ở 200%; xác định text/legend quan trọng có bị cắt hay ẩn.
- Thử màn hình hẹp: nội dung quan trọng có bị đẩy xuống quá xa hoặc bị truncate?
- Nếu team có quy trình hỗ trợ screen reader, thực hiện kiểm tra với sản phẩm/browser đang triển khai; không giả định widget đồ thị tự có mô tả đầy đủ.

Đây là kiểm tra trải nghiệm, không phải tuyên bố chứng nhận WCAG cho toàn Grafana.

### 12.6. Kiểm tra trường hợp âm tính

Đừng chỉ kiểm tra khi mọi chỉ số đều khỏe. Tạo dữ liệu mô phỏng (trong lab được phép) hoặc dùng trạng thái có sẵn để xác minh:

- Error ratio bằng 0 nhưng có traffic.
- Error ratio vượt Warning.
- Error ratio vượt Critical.
- Request rate bằng 0 nhưng telemetry còn sống.
- Query trả No data.
- Một series bị thiếu trong Table join.
- Đường target và đường dữ liệu có cùng giá trị.
- Dashboard có 8–12 series trong một panel.

Mỗi tình huống phải có chữ, giá trị hoặc cách biểu đạt khác ngoài màu, và không được trộn lẫn tình trạng lỗi dữ liệu với trạng thái khỏe.

### 12.7. Tiêu chí chấp nhận có thể kiểm chứng

Dashboard đạt về **thiết kế màu** khi:

1. Các chữ có mốc tương phản phù hợp với kích cỡ/loại chữ.
2. Đường/biểu tượng mang thông tin quan trọng đủ phân biệt với màu kề cận.
3. Khi chỉ xem grayscale vẫn xác định được OK/Warning/Critical/No data.
4. Các series quan trọng có nhãn, đơn vị và cách phân biệt không phụ thuộc hue.
5. Dark và light theme đều được thử.
6. Threshold và value mapping khớp cùng error/latency policy.
7. No traffic và No data được xử lý minh bạch.
8. Không có link hoặc hành động chỉ biểu diễn bằng một màu vô danh.

Nếu mốc contrast đạt nhưng một người vẫn không thể đọc biểu đồ, tiêu chí usability vẫn **chưa** đạt; cần tiếp tục chỉnh bố cục/nét/nhãn.

## 13. Lỗi thường gặp khi dùng màu trong Grafana

| Triệu chứng | Nguyên nhân có thể | Cách sửa hoặc xác minh |
| --- | --- | --- |
| Chữ Stat khó đọc khi chuyển sang Warning | Text foreground không tương phản với background threshold | Đo cặp màu tại Warning; đổi text/background mode |
| Một màu đẹp trên dark nhưng chìm trên light | Chỉ kiểm thử một theme | Kiểm tra cả hai, dùng override/palette phù hợp |
| Critical chỉ là một ô đỏ | Thiếu value mapping/chữ trạng thái | Thêm `CRITICAL`, giá trị và ngưỡng |
| Người xem không phân biệt hai series | Hai hue gần nhau; nét giống nhau | Đổi pattern nét, legend và chia panels khi cần |
| Đường SLO không rõ | Threshold không có nhãn hoặc line quá mảnh | Gắn label `Target`, tăng tính phân biệt |
| Heatmap hiểu nhầm là “màu đỏ = lỗi” | Legend màu mã hóa density, không phải status | Ghi rõ density, bucket latency, tooltip |
| Ô Table colored background che chữ | Màu chữ không được đo trên từng nền | Chọn cặp màu đủ contrast hoặc chuyển Colored text |
| Mọi Grafana panels đều “đỏ” | Semantic color bị dùng cho categorical series | Tách bảng màu phân loại và bảng màu trạng thái |
| Gauge màu đổi nhưng không biết vượt bao xa | Thiếu số và unit | Hiển thị value, min/max và mốc target |
| No data bị tô xanh | Null/no data được thay bằng 0 hoặc value mapping không đúng | Xem query output, giữ trạng thái Unknown/No data |
| Zero traffic bị báo Healthy | Chỉ dựa vào error ratio 0 | Kiểm tra traffic và freshness trước khi gán Healthy |
| Màu vẫn hiển thị giá trị cũ | Reduce Last chọn sample stale | Kiểm tra timestamp, ingestion, freshness |
| Percent unit hiện sai số | Threshold dùng scale 0–100 thay vì 0–1 | Xác nhận field value và unit |
| Override đổi nhầm series | Matcher theo field name/regex quá rộng | Xem kết quả sau khi chọn service/route |
| Đổi variable khiến series mất nhãn | Dynamic labels nhưng display name cố định | Dùng tên field/legend có ngữ cảnh |
| Logs đỏ nhưng không biết level | Chỉ tô màu severity | Hiển thị level text, timestamp và message |
| Tempo span có màu lỗi nhưng không thấy lý do | Không mở span details | Xem status, attributes, events và trace context |
| Annotation là một vạch tím vô danh | Thiếu title/time/link | Đặt release name, timestamp và description |
| Tooltip giúp đọc số nhưng ảnh chụp không đọc được | Thông tin thiết yếu chỉ có trong tooltip | Hiển thị label và số ngoài tooltip |
| Focus ring khó thấy khi Tab | Màu focus gần nền | Kiểm tra state focus và contrast ở theme thực |
| Bảng màu “colorblind safe” nhưng đường mờ | Chưa kiểm tra tương phản và line width | Đo trên plot thực, điều chỉnh line width/opacity |
| Text đạt 4,5 nhưng biểu đồ vẫn rối | Tương phản không giải quyết sự phân biệt nhiều series | Giảm số series, thêm kiểu nét, small multiples |
| Query hiển thị No data do sai selector | Field/label names hoặc environment không khớp | Kiểm tra Prometheus/Loki/Tempo trong Explore |

### 13.1. Thứ tự chẩn đoán nhanh

1. **Query:** dữ liệu thực có đúng, đủ mới và đúng time range không?
2. **Đơn vị:** query trả fraction, percent, milliseconds hay seconds?
3. **Ý nghĩa:** màu là categorical, sequential hay semantic?
4. **Nhãn:** nếu bỏ màu, người trực còn hiểu được metric/trạng thái không?
5. **Contrast:** chữ/nền, đường/nền và series/series có đủ khác biệt không?
6. **Theme:** dark/light/hover/selection/focus đã được thử chưa?
7. **No data:** null, zero, No traffic và stale có bị đánh đồng?
8. **Tương tác:** tooltip, Table row link và Explore có giữ ngữ cảnh?
9. **Hình thức:** nên sửa hue, nét, độ dày, legend hay tách panel?
10. **Kiểm chứng:** thử lại với người sử dụng và bằng ảnh grayscale.

Thay một yếu tố mỗi lần để biết thay đổi nào giúp tăng khả năng đọc, thay vì đổi toàn bộ palette rồi không xác định được nguyên nhân cải thiện.

## 14. Bài thực hành: làm lại màu và nhãn của dashboard checkout

### 14.1. Mục tiêu và điều kiện lab

Trong một Grafana lab được cấp quyền, xây dựng hoặc chỉnh sửa bản sao của dashboard service health cho checkout, sao cho:

- Stat thể hiện OK/Warning/Critical bằng **chữ, giá trị và màu**.
- No traffic và No data có cách hiển thị riêng.
- Time series phân biệt p95 với SLO target mà không cần nhìn màu.
- Table có trạng thái/giá trị để đọc được trong grayscale.
- Heatmap có trục và color legend đúng ý nghĩa.
- Links sang Explore, Loki hoặc Tempo có tên hành động rõ ràng.
- Text/background và đối tượng đồ họa quan trọng được kiểm tra tương phản ở dark/light theme.
- Người sử dụng có thể giải thích tình trạng chỉ từ ảnh screenshot mất màu.

Điều kiện:

- Có quyền tạo/chỉnh sửa dashboard trong folder lab; không sửa dashboard production nếu chưa có change approval.
- Có Prometheus datasource hoặc nguồn dữ liệu test cho RPS, error ratio và latency.
- Loki/Tempo là tùy chọn để kiểm tra drilldown; nếu không có, ghi NOT_VERIFIED.
- Có công cụ đo contrast ratio và phương tiện tạo ảnh grayscale/mô phỏng khác biệt nhận biết màu.

### 14.2. Bộ dữ liệu mẫu và các ngưỡng

Bộ dữ liệu minh họa dưới đây **không phải số liệu sản xuất**:

| Service | RPS | Error ratio | p95 | Freshness | Trạng thái mong đợi |
| --- | ---: | ---: | ---: | --- | --- |
| checkout | 120 | 0,1% | 210 ms | 15 s | OK |
| inventory | 68 | 4,8% | 860 ms | 12 s | CRITICAL |
| payment | 25 | 0,7% | 340 ms | 18 s | WARNING |
| recommendations | 0 | — | — | 12 s | NO TRAFFIC |
| database-gateway | — | — | — | 8 phút | NO DATA |

Ngưỡng thực hành cho error ratio 5 phút: dưới 0,5% là OK; 0,5% đến dưới 2% là Warning; từ 2% là Critical. Yêu cầu dữ liệu mới trong vòng 2 phút và có request hợp lệ để đánh giá error ratio. Đây chỉ là **quy ước lab**; một hệ thống thật phải dùng SLO/alert contract được chủ dịch vụ phê duyệt. Không dùng bảng dữ liệu mẫu để xác nhận các query Prometheus/Loki/Tempo đã vận hành.

### Phần A — Phân tích giao diện trước khi sửa

1. Ghi Grafana version, folder, dashboard UID, datasource UIDs, theme và quyền chỉnh sửa.
2. Chọn time range 1 giờ và environment lab; ghi lại variables.
3. Mở dashboard mẫu, ghi các panels hiện có và câu hỏi mỗi panel trả lời.
4. Chụp ảnh trước khi sửa tại hai theme; không đưa dữ liệu nhạy cảm vào ảnh.
5. Xác định panel nào chỉ dùng nền xanh/đỏ mà thiếu status text.
6. Xác định các cặp series chỉ khác màu, thiếu legend/tooltip hoặc nhãn unit.
7. Kiểm tra có panel nào map No data/null thành 0 hoặc màu OK không.
8. Ghi các cặp màu chữ/nền cần đo, kể cả trạng thái Warning/Critical.

### Phần B — Sửa ngữ nghĩa và mã hóa trạng thái

9. Chọn quy tắc dữ liệu cho OK, Warning, Critical, No traffic, No data theo lab; ghi rõ cửa sổ 5 phút.
10. Kiểm tra query request rate và error ratio trong Explore trước khi chỉnh style.
11. Xác nhận ratio dùng fraction 0–1 hay percent 0–100 và đặt unit tương ứng.
12. Tạo/cập nhật Stat error ratio có title, value và description nêu ngưỡng.
13. Đặt Thresholds ví dụ ở 0,005 và 0,02 nếu field dùng fraction; thử từng trạng thái.
14. Nếu có status code field, thêm Value mappings cho OK, WARNING, CRITICAL, NO TRAFFIC, NO DATA.
15. Nếu chưa có status code field, dùng Table/Stats kết hợp để hiển thị nhãn rõ; không tự coi mapping màu là logic trạng thái.
16. Tạo panel kiểm tra traffic/freshness hoặc nhãn phụ để giải thích No traffic và No data.
17. Kiểm tra trạng thái database-gateway thiếu dữ liệu không bị biến thành OK.
18. Kiểm tra tình huống inventory Critical hiển thị được cả chữ và con số 4,8%.

### Phần C — Sửa đường, bảng và phân phối

19. Mở Time series p50/p95/p99, đặt tên series/legend có đơn vị.
20. Giảm series không liên quan; giữ 2–4 đường quan trọng cho tình huống.
21. Dùng override để tăng độ dày đường p95 và phân biệt kiểu nét khi visualization hỗ trợ.
22. Tạo đường target 300 ms có tên/nhãn và nét khác với đường dữ liệu, hoặc dùng threshold line được ghi rõ.
23. Kiểm tra tooltip cho timestamp, giá trị và tên series; đồng thời giữ thông tin thiết yếu hiện trên panel.
24. Tạo Table có cột service, RPS, error ratio, p95 và Status bằng chữ.
25. Sắp xếp Table theo mức ưu tiên đã công bố, không chỉ màu ô.
26. Chọn Colored text hoặc Colored background nếu hữu ích; đo tương phản của chữ trên từng màu ô.
27. Tạo Heatmap latency nếu histogram bucket data phù hợp; ghi rõ màu mã hóa count/rate hay metric gì.
28. Kiểm tra color legend, latency axis, time axis và tooltip Heatmap.
29. Nếu dùng State timeline, đặt value mappings tên trạng thái; xác minh No data không xuất hiện thành Ready.

### Phần D — Kiểm thử tương phản và khả năng tiếp cận

30. Đo text/background contrast cho panel title, legend, tooltip và từng giá trị Stat ở dark theme.
31. Đo lại các trường hợp tương ứng ở light theme.
32. Ghi những đối tượng đồ họa quan trọng cần đối chiếu mốc 3:1 với màu kề cận.
33. Nếu cần, điều chỉnh foreground, background, opacity hoặc line width rồi đo lại.
34. Tạo ảnh grayscale của dashboard; thử nhận diện trạng thái năm service mà không nhìn màu.
35. Thử mô phỏng protanopia/deuteranopia/tritanopia nếu có công cụ; kiểm tra khả năng phân biệt các series.
36. Dùng trình duyệt zoom 200% hoặc màn hình hẹp, kiểm tra nhãn và giá trị không bị che/cắt.
37. Thử Tab qua controls/links và quan sát focus state ở cả hai theme theo mức hỗ trợ của phiên bản Grafana.
38. Kiểm tra tooltip chỉ là thông tin bổ sung, không phải nơi duy nhất ghi trạng thái/metric.

### Phần E — Drilldown và bàn giao

39. Tạo link có tên hành động rõ: mở route details, Loki logs hoặc Tempo trace.
40. Thử link trên một row thực; kiểm tra service/environment/time range/tenant đúng.
41. Nếu Loki/Tempo chưa có dữ liệu, ghi NOT_VERIFIED thay vì khẳng định link đã hoạt động.
42. Kiểm tra dashboard với biến All/multi-value và khi No data để bảo đảm overrides không áp sai field.
43. Ghi ảnh trước/sau, các tỷ số tương phản đo được, hạn chế còn tồn tại và owner review.
44. Hoàn thành phiếu kết quả và chuyển cho người phụ trách duyệt trước khi triển khai production.

### 14.3. Phiếu kiểm tra kết quả

| Hạng mục | Ghi nhận |
| --- | --- |
| Grafana version / dashboard UID | … |
| Folder / owner | … |
| Datasource UID và phạm vi | … |
| Status policy và time window | … |
| Error ratio unit / threshold | … |
| Stat có label + số + ngưỡng | PASS / FAIL |
| No traffic khác No data | PASS / FAIL |
| Time series có legend và nét phân biệt | PASS / FAIL |
| Heatmap có trục/legend đúng đại lượng | PASS / FAIL / NOT_APPLICABLE |
| Table có giá trị và trạng thái chữ | PASS / FAIL |
| Text contrast AA theo trường hợp | PASS / FAIL / NOT_VERIFIED |
| Graphic contrast cần thiết | PASS / FAIL / NOT_VERIFIED |
| Dark theme | PASS / FAIL |
| Light theme | PASS / FAIL |
| Grayscale test | PASS / FAIL |
| Color vision simulation | PASS / FAIL / NOT_VERIFIED |
| Zoom/focus/keyboard check | PASS / FAIL / NOT_VERIFIED |
| Loki/Tempo links | PASS / FAIL / NOT_VERIFIED |
| Các vấn đề còn lại | … |
| Kết quả cuối | PASS / FAIL / NOT_VERIFIED |

**Tiêu chí đạt:** chỉ bằng chữ, giá trị và bố cục, người đọc xác định được inventory là CRITICAL 4,8%, payment là WARNING 0,7%, recommendations là NO TRAFFIC và database-gateway là NO DATA; phân biệt được p95 với đường target trong grayscale; đồng thời các cặp màu được đo và ghi lại ở theme thật. Không đạt nếu panel chỉ truyền một trạng thái quan trọng qua màu dù tương phản màu rất cao.

## 15. Câu hỏi tự kiểm tra

**1. Vì sao “đỏ là lỗi, xanh là khỏe” chưa đủ cho một dashboard?**  
Một số người khó phân biệt hai màu, màu có thể thay đổi theo màn hình/theme và một ảnh grayscale làm mất tín hiệu. Trạng thái phải đi kèm chữ, số hoặc phương thức mã hóa khác.

**2. Tỷ lệ tương phản phụ thuộc vào một màu hay hai màu?**  
Phụ thuộc vào **màu foreground và background** kề nhau. Một màu đơn lẻ không có tỷ lệ tương phản cố định.

**3. Theo WCAG AA, mốc tham chiếu cho chữ thông thường là bao nhiêu?**  
Ít nhất **4,5:1** trong trường hợp áp dụng thông thường.

**4. Chữ lớn thường dùng mốc tương phản nào?**  
Ít nhất **3:1** khi đúng điều kiện về kích cỡ/độ đậm theo WCAG.

**5. Ngưỡng cho thông tin phi văn bản quan trọng là bao nhiêu?**  
Tham chiếu **3:1** với màu kề cận theo phạm vi và ngoại lệ của tiêu chí Non-text Contrast.

**6. Vì sao không thể tuyên bố “bảng màu này đạt chuẩn” chỉ từ mã HEX của series?**  
Vì contrast còn phụ thuộc nền, theme, opacity và trạng thái render; series khác nhau còn cần phân biệt với nhau, không chỉ với nền.

**7. Một đường p95 và đường SLO target nên khác nhau theo cách nào ngoài màu?**  
Nên có tên đầy đủ trong legend, giá trị và đơn vị; có thể dùng nét liền so với nét đứt/chấm nếu visualization hỗ trợ.

**8. Categorical, sequential và diverging colors khác nhau ra sao?**  
Categorical phân biệt nhóm không có thứ tự; sequential biểu diễn tăng/giảm một chiều; diverging biểu diễn độ lệch hai phía của một mốc trung tâm.

**9. Heatmap latency có phải màu đỏ nghĩa là latency cao không?**  
Không nhất thiết. Trong nhiều Heatmap, màu mã hóa count/rate theo bucket; latency nằm ở vị trí trục dọc. Phải đọc legend và tooltip.

**10. Một Stat có nền đỏ và số 4,8% đã đủ chưa?**  
Chưa chắc. Cần tên metric, unit, cửa sổ tính, trạng thái/chữ hoặc ngưỡng để người xem hiểu số 4,8% có ý nghĩa gì.

**11. Ngưỡng error ratio 0,5% tương ứng giá trị bao nhiêu nếu query trả fraction 0–1?**  
**0,005**. Ngưỡng 2% tương ứng **0,02**.

**12. Value mapping có tự kiểm tra datasource có bị mất dữ liệu không?**  
Không. Nó hiển thị dựa trên field value; trạng thái No data/freshness cần logic dữ liệu và xử lý riêng.

**13. Zero, No traffic và No data khác nhau thế nào?**  
Zero là giá trị được quan sát bằng 0; No traffic là không có request hợp lệ trong cửa sổ nhưng telemetry vẫn có thể hoạt động; No data là thiếu dữ liệu đủ tin cậy để đánh giá.

**14. Vì sao không nên chỉ dựa vào Reduce Last để hiện trạng thái?**  
Giá trị cuối có thể đã cũ/stale; phải kiểm tra thời gian cập nhật và ingestion/scrape health.

**15. Field override trong Grafana giúp gì cho màu sắc?**  
Nó cho phép đặt display name, màu, kiểu nét hoặc thuộc tính khác cho field cụ thể, duy trì sự phân biệt và quy ước theo series.

**16. Tại sao chỉ kiểm tra dashboard ở dark theme là chưa đủ?**  
Cùng một màu có thể nổi bật trên nền tối nhưng mất tương phản trên nền sáng; cần đo các cặp foreground/background theo từng theme.

**17. Vì sao cần thử grayscale nếu đã chọn màu “colorblind safe”?**  
Grayscale kiểm tra khả năng truyền thông tin mà không có hue. Palette dễ phân biệt màu không bảo đảm chữ, legend, pattern hoặc độ sáng đủ dùng.

**18. Tooltip có thể là nơi duy nhất chứa nhãn Critical không?**  
Không nên. Người xem ảnh chụp, thiết bị cảm ứng hoặc người không hover có thể mất thông tin cốt lõi.

**19. Threshold đổi màu trong panel có đồng nghĩa Grafana alert đang firing không?**  
Không. Visualization thresholds và alert rules/notification states là các cơ chế khác nhau; cần kiểm tra alert rule riêng.

**20. Tiêu chí nghiệm thu quan trọng nhất là gì?**  
Người xem vẫn nhận biết đúng trạng thái, giá trị, độ lệch ngưỡng và đường điều tra tiếp theo **khi không dựa vào màu**, đồng thời cặp foreground/background được đo tương phản tại những trạng thái thực tế.

## 16. Tài liệu tham khảo và giới hạn áp dụng

Các tài liệu tiêu chuẩn và tài liệu Grafana chính thức để đối chiếu khi triển khai:

1. [W3C WAI — WCAG 2.2: Use of Color (1.4.1)](https://www.w3.org/WAI/WCAG22/Understanding/use-of-color.html): thông tin không được truyền tải chỉ bằng màu.
2. [W3C WAI — WCAG 2.2: Contrast (Minimum) (1.4.3)](https://www.w3.org/WAI/WCAG22/Understanding/contrast-minimum.html): mốc tương phản cho text thông thường và chữ lớn.
3. [W3C WAI — WCAG 2.2: Non-text Contrast (1.4.11)](https://www.w3.org/WAI/WCAG22/Understanding/non-text-contrast.html): thành phần UI và đối tượng đồ họa cần thiết để hiểu nội dung.
4. [Grafana — Configure standard options](https://grafana.com/docs/grafana/latest/panels-visualizations/configure-standard-options/): unit, display name, decimals, min/max và field options.
5. [Grafana — Configure thresholds](https://grafana.com/docs/grafana/latest/panels-visualizations/configure-thresholds/): threshold steps, mode và hiển thị ngưỡng theo visualization.
6. [Grafana — Configure value mappings](https://grafana.com/docs/grafana/latest/panels-visualizations/configure-value-mappings/): ánh xạ value/range/regex/special values sang text và màu.
7. [Grafana — Configure field overrides](https://grafana.com/docs/grafana/latest/panels-visualizations/configure-overrides/): kiểm soát thuộc tính hiển thị của từng field.
8. [Grafana — Time series visualization](https://grafana.com/docs/grafana/latest/panels-visualizations/visualizations/time-series/): line style, tooltip, legend và panel options.
9. [Grafana — Table visualization](https://grafana.com/docs/grafana/latest/panels-visualizations/visualizations/table/): columns, units, cell types, colors và data links.
10. [Grafana — Heatmap visualization](https://grafana.com/docs/grafana/latest/panels-visualizations/visualizations/heatmap/): color scheme, buckets, trục và tooltip.
11. [Grafana — Configure data links](https://grafana.com/docs/grafana/latest/panels-visualizations/configure-data-links/): liên kết panel/dữ liệu sang dashboard hoặc Explore.
12. [Prometheus — Query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): rate, histogram_quantile và các hàm dùng để tính metrics đúng trước khi styling.

Các đường dẫn `/latest/` của Grafana có thể thay đổi theo phiên bản. Không phải mọi panel/plugin hỗ trợ cùng kiểu nét, giá trị mapping, cell type, ngưỡng hoặc tương tác bàn phím. **Chỉ xác nhận đạt ngưỡng tương phản trên dashboard đã render của chính phiên bản, theme và môi trường đang triển khai.** Những đoạn JSON, PromQL và số liệu trong bài là ví dụ; cần kiểm tra lại metric schema, dữ liệu, ngưỡng SLO và quyền truy cập trước khi dùng cho production.

## Ghi nhớ

**Màu sắc là kênh nhấn thông tin, không phải bằng chứng duy nhất về trạng thái hệ thống.** Hãy đo tương phản giữa chữ/đường/biểu tượng với nền thực; tham chiếu mốc WCAG phù hợp với text và non-text; kiểm tra cả dark/light theme. Dùng màu phân loại cho nhóm, màu tuần tự/phân kỳ cho đại lượng, màu ngữ nghĩa cho trạng thái — nhưng luôn kèm **nhãn, số, đơn vị, ngưỡng, kiểu nét, vị trí hoặc thứ tự**. Trong Grafana, cấu hình Standard options, Thresholds, Value mappings và Overrides sau khi truy vấn đã đúng. Đặc biệt, **không tô xanh No data, không suy ra Healthy từ 0 lỗi khi không có traffic**, và không dựa vào một chấm đỏ để thay câu trả lời “điều gì sai, sai bao nhiêu, ở đâu và điều tra tiếp thế nào”. Một dashboard tốt vẫn đọc được khi mất màu.
