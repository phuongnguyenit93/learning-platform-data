# Kiểm tra khả năng đọc ở giao diện sáng và tối

## Mục tiêu bài học

Một dashboard Grafana dùng để theo dõi độ trễ, tỷ lệ lỗi, logs và traces của dịch vụ `checkout-api`. Trên màn hình máy tính của người thiết kế ở giao diện tối (dark theme), các nhãn và đường biểu đồ khá rõ. Nhưng khi một đồng nghiệp mở dashboard với giao diện sáng (light theme), đường biểu đồ màu vàng nhạt gần như biến mất trên nền trắng; ghi chú trong Text panel có màu xám quá nhạt; một ô Stat có màu xanh nhưng không ghi rõ ý nghĩa. Cả hai người đang xem **cùng dữ liệu** nhưng có thể đi đến **hai kết luận khác nhau** do khả năng đọc.

Bài này thuộc chương **Thiết kế giao diện** của module `OBSERVABILITY_VISUALIZATION_GRAFANA`. Module tập trung thiết kế dashboard Grafana để truy vấn và trực quan hóa metrics, logs và traces từ Prometheus, Loki, Tempo hoặc nguồn tương thích. Người học sử dụng Explore, panels, variables, transformations, liên kết tín hiệu, phân quyền và provisioning để phân tích sự cố hệ thống.

**Mục tiêu quan trọng nhất:** Một dashboard vận hành không chỉ phải đẹp ở theme người thiết kế đang dùng. Dashboard phải giúp người dùng nhận ra tín hiệu quan trọng, đọc chính xác giá trị, phân biệt trạng thái và thao tác điều tra ở **cả giao diện sáng lẫn tối**, kể cả khi thu nhỏ màn hình hoặc dùng cách nhìn màu khác nhau.

Sau bài, bạn có thể:

1. Xác định những thành phần cần kiểm tra ở light và dark themes của Grafana.
2. Phân biệt màu giao diện, màu dữ liệu và màu cảnh báo; hiểu vì sao một bảng màu không thể đánh giá chỉ trên một nền.
3. Áp dụng nguyên tắc tương phản chữ, nhãn, icon, đường biểu đồ và yếu tố không phải văn bản.
4. Kiểm tra cách đọc Time series, Stat, Gauge, Bar gauge, Table, Logs, Trace và Text panels ở hai theme.
5. Kết hợp màu với nhãn, đơn vị, threshold, kiểu đường, marker và thứ tự hiển thị để không truyền đạt thông tin bằng màu duy nhất.
6. Kiểm tra màn hình có dữ liệu, không dữ liệu, lỗi truy vấn và dữ liệu cũ.
7. Đánh giá tooltip, legends, variables, annotations và data links.
8. Thiết kế quy trình kiểm thử có bằng chứng, tiêu chí pass/fail và phương án sửa.
9. Hiểu các giới hạn khi dùng màu cố định, HTML/CSS tùy biến và ảnh/screenshot trong dashboard.
10. Thực hiện kiểm thử hồi quy khi thay theme, Grafana version, provisioning hoặc dashboard JSON.

> **Nguyên tắc nền tảng:** Không suy ra “dễ đọc trên dark” nghĩa là “dễ đọc trên light”. **Kiểm thử cả hai theme với chính dữ liệu và ngữ cảnh sử dụng thực tế**; nếu một yếu tố chỉ phân biệt được bằng màu, thiết kế đó cần được bổ sung tín hiệu khác.

---

## 1. Khả năng đọc là một yêu cầu vận hành

### 1.1. Một dashboard khó đọc gây hậu quả gì?

Dashboard quan sát hệ thống không đơn thuần là bản vẽ trang trí. Người trực ca dùng nó để quyết định:

- Có sự cố thật hay chỉ là biến động bình thường?
- Service nào đang vượt ngưỡng SLO?
- Vùng thời gian nào lỗi xuất hiện?
- Traffic, error ratio và latency có liên quan không?
- Logs hay traces nào cần mở trong Explore?
- “No data” là không có dữ liệu hay hệ thống thật sự khỏe?

Nếu màu yếu, nhãn không đọc được hoặc legend dễ nhầm, người dùng có thể bỏ lỡ tín hiệu lỗi hoặc diễn giải sai dữ liệu. Điều này càng dễ xảy ra khi dashboard được mở trên laptop, màn hình phòng trực, màn hình có độ sáng cao, qua chia sẻ màn hình hoặc ảnh chụp.

### 1.2. Theme thay đổi bối cảnh của màu

Một màu đường biểu đồ không tồn tại độc lập. Người dùng nhìn thấy nó trên:

- Nền panel.
- Nền đồ thị (plot area).
- Gridlines và axes.
- Các dải threshold hoặc region fill.
- Overlay của tooltip.
- Ô bảng có text hoặc cell background.
- Giao diện sáng/tối do viewer chọn.

Cùng một màu `#F4D35E` có thể nổi bật trên nền tối nhưng yếu trên nền trắng; màu xanh đậm có thể dễ nhìn ở light theme nhưng khó nhìn trên dark theme. Đây là **ví dụ về phụ thuộc tương phản**, không phải quy tắc rằng tất cả màu vàng/xanh đều tệ.

### 1.3. Ba lớp của khả năng đọc

| Lớp | Câu hỏi kiểm tra | Ví dụ lỗi |
| --- | --- | --- |
| **Nhìn thấy** | Chữ, đường, điểm và vùng cảnh báo có đủ tương phản không? | Grid và series bị hòa vào nhau |
| **Đọc hiểu** | Có biết giá trị, đơn vị, service, threshold và trạng thái không? | Hai series cùng màu không có legend rõ |
| **Hành động** | Người xem có tìm được filter, tooltip, link hoặc bước tiếp theo không? | Data link chỉ xuất hiện khi hover rất khó nhận biết |

Cả ba lớp cần được kiểm tra, không chỉ dựa vào ảnh chụp tổng thể.

### 1.4. Tách chất lượng dữ liệu và chất lượng trình bày

Một panel đọc được không có nghĩa dữ liệu đúng. Ngược lại, query đúng vẫn có thể tạo hình ảnh gây hiểu nhầm. Khi đánh giá giao diện, hãy giữ query và time range ổn định để phân biệt lỗi trình bày với lỗi dữ liệu.

Ví dụ:
- Query Prometheus trả đúng p95 latency, nhưng unit milliseconds bị bỏ.
- Query Loki trả logs lỗi, nhưng phần severity chỉ phân biệt bằng màu chữ.
- Tempo trace view có child span dài, nhưng tooltip che mất nhãn hoặc phần duration.
- Panel No data hiển thị mờ đến mức người xem tưởng panel chưa tải xong.

---

## 2. Theme trong Grafana: hiểu đúng phạm vi

### 2.1. Light và dark do ai chọn?

Grafana hỗ trợ các thiết lập giao diện sáng/tối, thường thông qua user profile/preferences và cấu hình hệ thống tùy phiên bản. Một số bản hoặc môi trường có chế độ theo cài đặt hệ thống.

Khi kiểm thử:

1. Mở Grafana bằng tài khoản test được cấp quyền.
2. Tìm phần **Preferences / Appearance / Theme** tùy phiên bản.
3. Chuyển sang **Light** và mở lại dashboard.
4. Kiểm tra toàn bộ panels, variables, tooltip và links.
5. Chuyển sang **Dark** và thực hiện cùng kịch bản.
6. Nếu có chế độ theo hệ điều hành, xác minh cách nó hoạt động.

Không phụ thuộc vào vị trí menu cố định: UI Grafana thay đổi giữa các phiên bản. Cũng không mặc định theme được lưu trong chính dashboard JSON; trong nhiều cách triển khai, theme gắn với viewer/preferences hơn là một thuộc tính của mỗi panel.

### 2.2. Cùng dashboard có thể hiển thị khác nhau giữa người dùng

Hai người dùng có thể:
- Có theme khác nhau.
- Có zoom hoặc độ phân giải khác nhau.
- Có fonts do trình duyệt và hệ điều hành render khác nhau.
- Có chế độ màu/độ tương phản khác nhau.
- Có quyền xem dashboard nhưng khác quyền Edit/Explore.

Vì vậy, người kiểm thử nên xác nhận **quyền viewer thực tế** và cách dashboard hoạt động ngoài môi trường tác giả.

### 2.3. Các yếu tố có thể tự thích ứng theme

Nhiều thành phần Grafana chuẩn sử dụng theme tokens của ứng dụng cho nền, văn bản, viền, dropdown và tooltip. Tuy nhiên, **màu do người thiết kế đặt cố định** trong field overrides, thresholds, Text panel, image, plugin tùy biến hoặc HTML/CSS có thể không tự thích ứng.

Không giả định “Grafana có light/dark” sẽ tự sửa mọi màu custom.

### 2.4. Không thiết kế bằng cách đoán màu nền

Nếu dashboard chứa custom HTML/CSS hoặc plugin:
- Ưu tiên khả năng theme-aware chính thức của component/plugin.
- Tránh hard-code nền trắng/đen trong nội dung nếu không có cơ chế thay đổi theo theme.
- Hạn chế CSS can thiệp DOM nội bộ của Grafana vì có thể vỡ khi nâng phiên bản.
- Với ảnh SVG/PNG được nhúng, kiểm tra cả hai nền và mô tả thay thế khi cần.
- Tránh hình ảnh chỉ chứa chữ nhỏ hoặc chú giải màu không thể đọc.

### 2.5. Provisioning không thay kiểm thử

Dashboard được provisioning bằng JSON hoặc triển khai qua repository vẫn phải được mở trong light/dark themes. Kiểm thử sau thay đổi:
- Field color overrides.
- Threshold colors và alpha/opacity.
- Text/Markdown panels.
- Plugin version.
- Dashboard variables.
- Grafana upgrade.
- Rendering/export/screenshot pipeline.

Provisioning nhất quán về cấu hình, không chứng minh nhất quán về trải nghiệm thị giác.


---

## 3. Độ tương phản: biến cảm giác thành tiêu chí đo

### 3.1. Độ tương phản là gì?

Độ tương phản (contrast ratio) giữa hai màu dựa trên **độ chói tương đối**, không chỉ cảm giác màu này đậm/màu kia nhạt. Với văn bản, cần so màu chữ và màu nền thực tế ở vị trí văn bản. Với đường biểu đồ, cần so màu đường với nền đồ thị và với các đường khác trong cùng vùng hiển thị.

Ví dụ:

- Chữ xám trên nền xám nhạt có thể khó đọc ở light theme.
- Chữ xám đậm trên nền đen có thể khó đọc ở dark theme.
- Đường màu cam nhạt trên nền trắng có thể thiếu tương phản, nhưng vẫn rõ trên nền than.
- Vùng tô biểu đồ có opacity thấp có thể bị hòa với background khi chồng lên grid.

Không có một quy tắc “màu xanh luôn dễ đọc” hoặc “màu đỏ luôn nổi bật” áp dụng cho mọi theme.

### 3.2. Ngưỡng tham chiếu WCAG

Các mục tiêu WCAG 2.2 thường được dùng khi kiểm tra thiết kế giao diện:

| Thành phần | Ngưỡng tương phản AA thường dùng | Lưu ý |
| --- | --- | --- |
| Văn bản kích thước thông thường | Ít nhất **4,5:1** | So text với nền mà text đang nằm trên |
| Văn bản lớn | Ít nhất **3:1** | Thường hiểu là khoảng 18 pt thường hoặc 14 pt đậm trở lên |
| Thành phần UI hoặc chi tiết đồ họa cần thiết để hiểu/thao tác | Ít nhất **3:1** | So với màu liền kề theo yêu cầu phi văn bản |
| Văn bản trang trí/không thiết yếu hoặc disabled | Có ngoại lệ theo WCAG | Không lạm dụng ngoại lệ cho dữ liệu vận hành quan trọng |

Đây là **mốc tham chiếu để thiết kế và kiểm thử**. Không phải mọi yếu tố của biểu đồ được đánh giá giống văn bản tĩnh; cần xem yêu cầu cụ thể và vai trò của thành phần. Dữ liệu quan trọng nên được kiểm tra nghiêm ngặt hơn mức tối thiểu khi môi trường xem khó khăn.

### 3.3. Cách tính contrast ratio

Với hai màu sRGB, có thể tính độ chói tương đối bằng cách tuyến tính hóa từng kênh rồi kết hợp:

~~~text
C_srgb = channel_0_to_255 / 255

C_linear =
  C_srgb / 12.92                         nếu C_srgb <= 0.04045
  ((C_srgb + 0.055) / 1.055) ^ 2.4       nếu C_srgb > 0.04045

L = 0.2126 * R_linear
  + 0.7152 * G_linear
  + 0.0722 * B_linear

Contrast ratio = (L_sáng + 0.05) / (L_tối + 0.05)
~~~

Giá trị từ 1:1 (không chênh lệch) đến 21:1 (đen và trắng chuẩn). Trong thực tế, nên dùng công cụ kiểm tra tương phản đáng tin cậy để đo **màu được render**, vì opacity, overlay, theme tokens và trạng thái hover có thể thay đổi màu cuối cùng.

### 3.4. Vì sao màu hex cố định chưa đủ?

Giả sử cùng một màu đường trong panel:

~~~text
Chart line: #F4D35E  (màu minh họa)
Light theme: background gần trắng
Dark theme:  background gần đen
~~~

Tương phản phải được tính riêng trên mỗi background. Cần kiểm tra cả:
- Nền bình thường.
- Nền lúc tooltip mở.
- Vùng đang được highlight/selection.
- Nền overlay của annotation.
- Cell table khi được tô màu.
- Màu khi hover/focus, nếu thiết bị và UI hỗ trợ.

Đừng chốt thiết kế bằng ảnh đơn sắc của đường trên nền trắng rồi giả định nó sẽ ổn trên nền tối.

### 3.5. Không dùng màu làm tín hiệu duy nhất

Theo nguyên tắc accessibility, màu không nên là phương thức duy nhất truyền đạt trạng thái hoặc sự khác biệt.

**Thiết kế yếu:**
- Đường đỏ = lỗi, đường xanh = bình thường; legend không nêu gì khác.
- Cả ba đường p50/p95/p99 chỉ khác sắc độ của cùng màu.
- Status cell đỏ/xanh nhưng không ghi chữ.
- Log severity chỉ biểu diễn bằng màu background.

**Thiết kế mạnh hơn:**
- Đường có legend text rõ: `error_rate`, `request_rate`, `p95_latency`.
- Ngưỡng được ghi giá trị và đơn vị trên axis/tooltip.
- Threshold crossing có annotation/label.
- Trạng thái có chữ: `HEALTHY`, `DEGRADED`, `ERROR`, `NO DATA`.
- Khi panel hỗ trợ, thêm line styles/width/point markers/series naming để phân biệt các series.

### 3.6. Không chỉ dựa vào bài test tương phản số

Một cặp màu đạt tỷ lệ contrast chưa chắc dễ phân biệt với nhau. Hai đường có độ chói gần giống có thể cùng rõ trên nền nhưng khó phân biệt trong legend, nhất là khi chồng lấn. Cần **hai loại kiểm tra**:

1. Tương phản từng thành phần với nền.
2. Khả năng phân biệt **các thành phần dữ liệu với nhau**.

Kiểm tra thêm ở chế độ grayscale hoặc mô phỏng suy giảm phân biệt màu khi phù hợp. Không dùng mô phỏng như một chứng chỉ accessibility tự động; hãy kết hợp với đánh giá của người dùng và cách đọc bằng nhãn.

---

## 4. Chữ, cỡ chữ và mật độ thông tin

### 4.1. Hệ thống phân cấp chữ

Trên dashboard vận hành, người xem thường đọc theo thứ tự:

1. Dashboard title, environment, time range.
2. Các chỉ số sức khỏe cấp cao: request rate, error ratio, p95 latency.
3. Tiêu đề panel và ngữ cảnh filter.
4. Nhãn trục, legend, threshold markers.
5. Tooltip, table cells, log lines, span attributes.
6. Hướng dẫn điều tra và data links.

Cỡ chữ/độ đậm cần hỗ trợ thứ tự này. Không nên phóng to mọi thứ như nhau, vì sẽ làm mất khả năng quét thông tin nhanh.

### 4.2. Đừng dùng chữ nhỏ để nhồi panel

Một panel Table có nhiều cột không đồng nghĩa nên giảm font cực nhỏ. Ưu tiên:

- Chỉ giữ cột phục vụ quyết định.
- Dùng tên cột ngắn nhưng có nghĩa.
- Giảm số chữ số thập phân hiển thị.
- Đặt đơn vị đúng.
- Sắp xếp cột theo mức quan trọng.
- Dùng chiều rộng panel/scroll phù hợp thay vì ép mọi cột vào một hàng.
- Chia panel theo câu hỏi vận hành.

### 4.3. Kiểm tra font ở cả hai theme

Khi chuyển theme, cần xem:
- Trọng lượng chữ (normal/bold) có đủ khác biệt?
- Text phụ (subtitle, timestamp, unit) có bị mờ?
- Số 0, 6, 8; chữ I, l, 1 có phân biệt đủ không?
- Dấu tiếng Việt có hiển thị trọn vẹn và không bị clipping?
- Chữ in hoa của trạng thái có bị rối hoặc quá dài?
- Emoji/icon dùng kèm trạng thái có hiển thị nhất quán không?

### 4.4. Kiểm thử zoom và kích thước cửa sổ

Ít nhất kiểm tra:
- 100% browser zoom ở viewport desktop thường dùng.
- 125% hoặc 150% zoom.
- 200% zoom cho khả năng đọc phóng to khi có thể.
- Cửa sổ hẹp/laptop.
- Màn hình phòng trực/wallboard nếu dashboard phục vụ ngữ cảnh này.

Ở mỗi mức, kiểm tra title/legend/axis labels có bị cắt, tooltip che đường, dropdown variables có overflow, table có đủ cuộn và các liên kết có thể chọn được.

### 4.5. Đơn vị và chữ số là một phần của tính dễ đọc

Một Stat hiển thị `450` nhưng không ghi ms hay requests/s sẽ dễ bị hiểu sai. Dùng:
- Standard options → Unit.
- Decimals đủ cho mục tiêu điều tra.
- Display name theo service/operation.
- Tooltip cung cấp giá trị đầy đủ khi số hiển thị được làm tròn.

Ví dụ `p95 latency 450 ms` hữu ích hơn `450`; `error ratio 1,8%` hữu ích hơn `0.018` nếu panel không giải thích dữ liệu ở dạng fraction.

---

## 5. Đọc biểu đồ Time series ở hai theme

### 5.1. Bốn thứ phải nhìn thấy

Một panel Time series phải cho người xem nhận ra:
1. Các đường/series.
2. Trục và đơn vị.
3. Gridlines vừa đủ định hướng.
4. Threshold/annotation cần thiết.

Nếu grid quá đậm, nó lấn át series; nếu grid quá nhạt, người dùng khó ước lượng trục. Hãy đánh giá cả sự cân bằng giữa các thành phần.

### 5.2. Tránh nhiều series cùng sắc độ

Giả sử panel có:

~~~text
requests/s
errors/s
retries/s
timeouts/s
~~~

Nếu cả bốn đường đều có các sắc độ xanh gần nhau, trên màn hình nhỏ chúng có thể gần như không phân biệt. Khi không thể chọn màu bảo đảm đủ khác biệt trên hai theme:

- Dùng tên legend rõ.
- Tách nhóm dữ liệu khác đơn vị vào panels riêng.
- Chỉ hiển thị series quan trọng theo mặc định.
- Chọn line width/point marker/line style khác nhau nếu visualization hỗ trợ.
- Dùng tooltip và legend table để đọc chính xác.
- Tránh vượt số series hợp lý đối với kích thước panel.

### 5.3. Thresholds trong Time series

Một đường threshold thường có màu và vị trí. Nhưng chỉ màu chưa đủ để biết threshold là 500 ms hay 1 s.

Ví dụ:
- Threshold p95 latency: `500 ms`.
- Vùng nguy hiểm: `> 500 ms`.
- Tooltip ghi lại giá trị và thời gian.
- Panel description liên kết SLO hoặc runbook.

Kiểm tra đường threshold trên cả nền sáng/tối, cả khi nằm trùng gần series và khi series có area fill.

### 5.4. Vùng tô (fill opacity) có thể che chi tiết

Area fill giúp thấy quy mô nhưng khi opacity cao, nó có thể:
- Che gridlines.
- Che những đường nhỏ hơn phía sau.
- Làm khó đọc annotation.
- Tạo mảng màu quá rực trên dark theme.
- Làm mất tương phản của series khác trên light theme.

Giảm fill opacity hoặc chọn line-only khi dữ liệu cần so sánh nhiều series. Đừng dùng opacity thay cho việc giảm bớt các chiều hiển thị.

### 5.5. Negative values, zero line và logarithmic scale

Với các metric có âm/dương:
- Zero baseline phải phân biệt được.
- Tick labels không được hòa vào grid.
- Tooltip cần nêu dấu âm.
- Nếu dùng log scale hoặc trục phụ, phải mô tả rõ để tránh nhầm mức độ.

Khả năng đọc của một scale không chỉ là màu: nhãn, khoảng chia và unit quyết định người xem hiểu đúng hay không.

### 5.6. Tooltip trong điều tra

Kiểm tra tooltip khi:
- Hover vào nhiều series gần nhau.
- Series có tên dài kèm labels.
- Các giá trị khác đơn vị.
- Cursor gần mép panel.
- Browser zoom cao.
- Theme sáng/tối.
- Tooltip có nhiều dòng.

Nếu tooltip che mất toàn bộ biểu đồ hoặc có chữ mờ, cần thay đổi panel layout, legend placement hoặc tập series.

### 5.7. Legend là bản đồ đọc biểu đồ

Một legend tốt có:
- Tên series có ý nghĩa.
- Màu khớp với đường.
- Giá trị hiện tại/min/max/mean khi thực sự hữu ích.
- Đơn vị và chữ số rõ ràng.
- Không tràn mất tên quan trọng.

Dùng display names có ngữ cảnh, ví dụ `checkout-api — p95 latency`, nhưng tránh nhồi toàn bộ label set lên mỗi legend item nếu có thể dùng variable hoặc panel title để cung cấp context.

---

## 6. Stat, Gauge và Bar gauge: số lớn phải có nghĩa

### 6.1. Stat: số lớn không tự có bối cảnh

Stat panel lý tưởng cho KPI quan trọng, nhưng cần title, unit, time window và trạng thái dữ liệu. Ví dụ:

~~~text
Panel: 5xx error ratio
Value: 1.8%
Window: Last 5 minutes
Threshold: Warning >= 1%, Critical >= 5%
Service: checkout-api
Environment: production
~~~

Người dùng không nên phải nhớ từ màu chữ đỏ/xanh để biết 1,8% nghĩa gì.

### 6.2. Kiểm tra màu chữ và màu nền

Stat có thể dùng màu theo value hoặc background theo threshold, tùy cấu hình. Cần kiểm tra:

- Value có đủ tương phản với background?
- Title vẫn rõ khi background đổi màu?
- Threshold color có bị nhìn như decoration không?
- Trạng thái No data có được phân biệt với Healthy?
- Value mappings có tạo text dài bị cắt không?
- Unit có hiển thị phù hợp khi font tự co giãn?

### 6.3. Gauge và Bar gauge có vùng nền phụ

Gauge không chỉ có phần màu “filled”, mà còn có track/background/unfilled area, min/max, ticks, tên và value. Ở dark theme, phần chưa fill có thể quá mờ; ở light theme, filled segment có thể nhạt.

Kiểm tra:
1. Có đọc được giá trị số không?
2. Có thấy được khoảng tiến triển?
3. Có hiểu min/max và đơn vị?
4. Có nhìn thấy threshold marker?
5. Có phân biệt được nhiều gauge đứng cạnh nhau?
6. Có còn dễ đọc nếu màu bị mất trong ảnh đen trắng?

### 6.4. Không đánh đồng “xanh” với “đang khỏe”

Một panel Stat có thể nhận màu xanh theo threshold nhưng query đã stale. Muốn gán trạng thái Healthy, cần có dữ liệu mới và đủ coverage. Nếu không có dữ liệu, hiển thị Unknown/No data thay vì dùng màu xanh mặc định.

### 6.5. Dùng số và chữ thay vì chỉ biểu tượng

Ví dụ một ô hiển thị màu đỏ nhưng không có text khiến người xem không biết nguyên nhân. Cách trình bày rõ hơn:

~~~text
STATUS: DEGRADED
Reason: p95 latency above 500 ms
Observed: 780 ms
Last sample: 14:08:32
~~~

Màu có thể giúp quét nhanh, nhưng chữ và số xác nhận ý nghĩa.


---

## 7. Table: hàng, cột, ô và trạng thái có màu

### 7.1. Table cần đọc được mà không trông chờ tooltip

Bảng thường chứa dữ liệu chi tiết: service, instance, namespace, error count, p95 latency, trạng thái health. Người dùng nên đọc được tên cột, giá trị và mối quan hệ ngay cả khi không hover.

Ví dụ:

| Service | Error ratio | p95 latency | Trạng thái |
| --- | ---: | ---: | --- |
| checkout-api | 0,3% | 220 ms | HEALTHY |
| payment-api | 2,1% | 780 ms | DEGRADED |
| inventory-worker | — | — | NO DATA |

Trạng thái được viết bằng chữ. Màu hỗ trợ đọc nhanh, không phải thông tin duy nhất.

### 7.2. Kiểm tra màu chữ trên Cell display mode

Grafana Table có thể tô màu text, background hoặc dùng thanh/gradient tùy phiên bản và field options. Với cell background được tô màu:
- So tương phản chữ với background **sau khi threshold áp dụng**.
- Kiểm tra text khi cell được chọn/hover.
- Đảm bảo giá trị âm, null và string mapping có cách biểu diễn rõ.
- Tránh để background quá bão hòa lấn át chữ.
- Nếu màu cell thay đổi theo value, người dùng vẫn cần đọc được **value và unit**.

Một cấu hình đạt ở dark theme có thể thất bại ở light theme khi cell dùng màu custom hoặc overlay.

### 7.3. Chiều rộng cột và dấu ba chấm

Khi tên service hoặc label dài:
- Tránh đặt width quá nhỏ khiến các service names đều thành `checkout-…`.
- Dùng title/description hoặc tooltip để đọc tên đầy đủ.
- Cân nhắc bỏ bớt cột phụ và đưa thông tin chi tiết vào data link.
- Đảm bảo người dùng dùng bàn phím có thể truy cập nội dung/link khi UI hỗ trợ.

### 7.4. Hàng xen kẽ và gridlines

Table có thể có alternating rows, divider và background khác nhau. Ở theme tối, nếu hai hàng gần như cùng màu, người xem khó lần theo hàng dài; ở theme sáng, viền quá đậm có thể biến bảng thành lưới nặng.

Chọn mức phân cách đủ nhìn mà không cạnh tranh với số liệu. Kiểm tra với số lượng cột thật, không chỉ ba dòng dữ liệu mẫu.

### 7.5. Bảng nhiều trạng thái

Đừng gán mặc định:
- `0` = HEALTHY.
- `null` = HEALTHY.
- `-1` = UNKNOWN nhưng dùng cùng màu với HEALTHY.
- Query error = NO DATA mà không có giải thích.

Đảm bảo value mappings, No value và thresholds không che giấu telemetry loss. Khi thiếu dữ liệu hãy để người xem nhận ra thiếu dữ liệu, không tạo cảm giác an toàn giả.

---

## 8. Logs panel: mật độ chữ và severity

### 8.1. Thách thức của logs ở hai theme

Logs thường có:
- Nhiều dòng và timestamps.
- Mức severity.
- Tên service, labels, structured metadata.
- JSON payload dài.
- Trace ID/Span ID.
- Cụm từ được highlight theo search/filter.
- Data links sang Tempo.

Ở dark theme, nhiều mức màu có thể hòa vào nền. Ở light theme, chữ rất nhạt hoặc highlight vàng nhạt có thể gần như biến mất.

### 8.2. Không đọc severity bằng màu duy nhất

Ví dụ:

~~~text
2026-12-08T14:08:01Z  INFO   checkout-api  request accepted
2026-12-08T14:08:02Z  WARN   checkout-api  payment retry
2026-12-08T14:08:03Z  ERROR  checkout-api  payment timeout
~~~

Người dùng nhìn thấy cả nhãn severity và nội dung sự kiện. Nếu giao diện dùng màu để nhấn mức ERROR, nhãn vẫn phải đọc được ở light/dark.

### 8.3. Đọc timestamp và source metadata

Kiểm tra:
- Timestamp có đủ tương phản và không bị cắt.
- Timezone/time format nhất quán với dashboard.
- Service/namespace/pod labels không bị chìm.
- Metadata expanded view không có chữ gần trùng background.
- Dòng logs dài có thể cuộn hoặc wrap dễ hiểu.
- JSON keys/values vẫn phân biệt rõ mà không chỉ dựa vào syntax colors.

### 8.4. Highlight tìm kiếm và filter

Khi filter `|= "timeout"`, phần `timeout` được highlight (nếu UI hỗ trợ) phải đọc được ở cả hai theme, kể cả khi:
- Dòng log vốn có màu severity.
- Selection/hover làm đổi background.
- Text nằm trong JSON value.
- Đang xem trên màn hình nhỏ.

Nếu highlight có background vàng nhưng text trắng, có thể trở nên khó đọc. Không chỉ nhìn tổng thể; thử chọn và sao chép chuỗi để kiểm chứng.

### 8.5. Trace links trong logs

Dữ liệu có trace ID chưa đủ để người dùng điều tra nếu link quá nhỏ hoặc không có dấu hiệu tương tác. Kiểm tra:
- Link có nhãn hoặc style rõ ràng.
- Hover/focus thể hiện được trạng thái tương tác.
- Mở đúng Tempo datasource/Trace ID.
- Không cần suy đoán “chuỗi màu xanh là link”.
- Quyền truy cập có đủ để mở nơi đích.

### 8.6. Đừng ẩn No data trong Logs panel

Một Logs panel rỗng có thể vì không có log khớp filter, ingestion bị lỗi hoặc time range sai. Empty state cần giúp phân biệt “không có kết quả theo filter” với “không có logs do mất pipeline”; có link Explore và runbook khi cần.

---

## 9. Trace view: đọc parent-child, duration và attributes

### 9.1. Trace không chỉ là hình thanh màu

Một trace từ Tempo có thể có nhiều spans qua gateway, checkout-api, payment-api và database. Các thanh timeline cho thấy duration và quan hệ thời gian, nhưng cần thêm:
- Operation names.
- Service names.
- Parent-child indentation.
- Start/duration values.
- Error Status.
- Attributes/Events.
- Trace ID và navigation.

Nếu chỉ màu thanh span phân biệt service, người xem có thể gặp khó khăn khi các màu giống nhau hoặc thay đổi giữa hai theme.

### 9.2. Chọn một span trong cả light và dark

Kiểm tra:
1. Span được chọn có highlight/focus đủ rõ.
2. Tên và duration vẫn đọc được.
3. Parent-child hierarchy không bị lẫn.
4. Phần Resource attributes/Span attributes có text contrast đủ.
5. Events và status description hiển thị rõ.
6. Span ERROR có nhãn/trạng thái ngoài màu sắc.
7. Tooltip không che mất operation name khi zoom.
8. Data link sang logs có thể nhận biết và thao tác.

### 9.3. Span Status và mức độ lỗi

Trong OpenTelemetry, Span Status có thể UNSET, OK hoặc ERROR. Cần đọc status code/description và HTTP/RPC attributes. Một span được tô màu nổi bật không đủ chứng minh sự cố; màu có thể biểu diễn service grouping hoặc duration chứ không phải lỗi.

Cần có legend/ngữ cảnh để tránh nhầm **màu của service** với **màu của trạng thái**.

### 9.4. Parent-child và độ dài

Không nên dùng độ dài thanh làm bằng chứng duy nhất về root cause. Một span dài có thể chờ downstream, nằm trên critical path hoặc bao phủ các child spans. Hãy kiểm tra duration numeric và các spans liên quan.

### 9.5. Sampling và trace không tìm thấy

Không thấy trace không có nghĩa không có request, vì sampling, retention, ingestion và propagation có thể ảnh hưởng. Nếu Grafana hiển thị empty trace search, người xem cần biết đó là **No traces found** trong phạm vi truy vấn, không phải trạng thái Healthy của service.

---

## 10. Variables, controls, tooltip và data links

### 10.1. Dashboard variables

Các filters thường dùng:
- `$environment`.
- `$service`.
- `$cluster`.
- `$namespace`.
- `$version`.

Ở cả light/dark, cần kiểm tra labels, selected value, dropdown menu, search field, disabled state và chiều rộng. Đừng để một variable có 20 giá trị dài che dashboard title hoặc nút thời gian.

### 10.2. Nhiều giá trị và All

Khi variable chọn nhiều service hoặc All:
- UI phải cho thấy đang chọn phạm vi rộng.
- Panel titles/legends phải thể hiện sự thay đổi.
- Không dùng màu khác nhau làm cách duy nhất để phân biệt các service.
- Test menu cuộn và tìm kiếm khi nhiều lựa chọn.
- Kiểm tra contrast của selected/unselected items.

### 10.3. Time picker và refresh

Người xem cần biết time range và khoảng refresh. Kiểm tra:
- Text của absolute/relative ranges.
- Dropdown options.
- Nút refresh và trạng thái đang tải.
- Timezone.
- Tooltip của icon/shortcut khi có.
- Giao diện trên màn hình hẹp.

Một dashboard không tự làm mới có thể hiển thị dữ liệu cũ dù theme rất đẹp; status/freshness phải được biểu diễn riêng.

### 10.4. Hover tooltip, focus và điều hướng bàn phím

Nếu một hành động chỉ lộ ra khi hover, người dùng bàn phím hoặc touch có thể khó thực hiện. Khi Grafana/plugin hỗ trợ, thử:
1. Tab qua các controls.
2. Nhận biết focus indicator.
3. Mở dropdown bằng bàn phím.
4. Kích hoạt link.
5. Đọc tooltip/focus content.
6. Đóng popup và trở về vị trí trước.

Không tự động kết luận dashboard đạt toàn bộ accessibility chỉ vì một số controls có thể dùng với Tab; phải kiểm tra theo phiên bản/plugin.

### 10.5. Data links và dashboard links

Links sang Explore, logs/traces, runbooks và dashboards khác cần:
- Text mô tả đích.
- Trạng thái tương tác nhận biết được ở light/dark.
- Không nhầm với label thường.
- Giữ time range/service/environment khi cần.
- Mở đúng datasource hoặc dashboard.
- Không hiển thị URL dài gây tràn layout.

### 10.6. Annotations và events

Annotations có thể đánh dấu deploy, config change, alert hoặc incident. Kiểm tra:
- Marker/line không hòa vào series.
- Annotation text đủ tương phản.
- Event không chỉ được phân biệt bằng một màu.
- Tooltip hiển thị timestamp, title và mô tả đầy đủ.
- Khi nhiều annotations cùng thời điểm, vẫn có cách đọc chi tiết.

---

## 11. Trạng thái Empty, No data, Error và loading

### 11.1. Không có dữ liệu không có nghĩa hệ thống khỏe

Các trạng thái cần phân biệt:

| Trạng thái | Ví dụ | Cách thể hiện |
| --- | --- | --- |
| Loading | Query đang chạy | Spinner/progress có thể nhận biết, không để text giả làm dữ liệu |
| No data | Query không có samples | Chữ `NO DATA`/`Unknown` đủ tương phản |
| Query error | Datasource timeout hoặc bị từ chối quyền | Message lỗi và gợi ý kiểm tra |
| Stale | Sample cuối quá cũ | Thời gian last sample và chữ `STALE` |
| Partial | Một số instances không có dữ liệu | Coverage và danh sách thiếu |
| Healthy | Có dữ liệu mới, SLI/coverage đủ | Chữ `HEALTHY` và số liệu hỗ trợ |

### 11.2. Tránh màu xanh mặc định cho panel No data

Khi query Prometheus trả empty vector, panel Stat có thể hiển thị No data hoặc text custom. Đừng đặt `No value = 0` rồi dùng thresholds tô xanh, vì không có dữ liệu không phải một số đo bằng zero.

### 11.3. Error và No data cần khác nhau

Một Loki query không trả entry và một Tempo query bị permission denied không phải cùng một vấn đề. Cần để:
- Empty state mô tả không có kết quả.
- Error state cho biết truy vấn thất bại.
- Link mở Query inspector/Explore hoặc runbook.

Kiểm tra màu và chữ cả hai theme; đừng chỉ dùng viền đỏ nhỏ mà không có message.

### 11.4. Trạng thái hover/selected không được che message

Khi panel có overlay hoặc Text panel tùy biến, hãy kiểm tra Loading/No data/Error message không bị panel background, hover selection hoặc translucent color biến thành khó đọc.

---

## 12. Màu sắc, sắc độ và khả năng phân biệt

### 12.1. Palette dữ liệu và palette trạng thái không cùng mục đích

- **Màu dữ liệu (categorical):** phân biệt series/service, không mặc định mang ý nghĩa tốt/xấu.
- **Màu tuần tự (sequential):** biểu diễn mức độ từ thấp đến cao.
- **Màu phân kỳ (diverging):** biểu diễn âm/dương hoặc lệch khỏi baseline.
- **Màu trạng thái:** đánh dấu normal/warning/critical/unknown.

Không dùng màu trạng thái một cách tùy tiện để mã hóa service, vì người đọc có thể nhầm “service màu đỏ” với “service đang lỗi”.

### 12.2. Không cố giữ cùng một màu cố định bằng mọi giá

Một màu hex cố định giúp nhận diện series giữa các dashboard, nhưng có thể thiếu tương phản trong một theme. Khi yêu cầu nhận diện xuyên dashboard:
1. Chọn palette đã kiểm thử ở light và dark.
2. Dùng display name/service label nhất quán.
3. Thử theme switching với cùng dữ liệu.
4. Bổ sung line style, marker hoặc grouping khi cần.
5. Dùng legend và tooltip để xác định series, không chỉ màu.

### 12.3. Bảng trạng thái có nhãn rõ

Ví dụ:

| Trạng thái | Text hiển thị | Màu chỉ đóng vai trò hỗ trợ |
| --- | --- | --- |
| Bình thường | HEALTHY — p95 220 ms | Xanh |
| Cảnh báo | WARNING — p95 620 ms | Vàng/cam |
| Lỗi | CRITICAL — 5xx 8,2% | Đỏ |
| Không dữ liệu | NO DATA — chưa nhận sample | Xám/trung tính |
| Truy vấn lỗi | QUERY ERROR — datasource timeout | Màu cảnh báo kỹ thuật riêng |

Không dựa vào cặp đỏ/xanh duy nhất. Chữ và số phải vẫn đúng khi đổi theme, in ảnh đen trắng hoặc dùng màn hình kém chất lượng.

### 12.4. Thử grayscale

Một bài thử nhanh:
- Chụp cùng dashboard ở light/dark.
- Xem bản grayscale hoặc mô phỏng giảm khả năng phân biệt màu.
- Thử nhận diện series, trạng thái và threshold **chỉ bằng nhãn/kiểu hình**.
- Nếu không phân biệt được, tăng thông tin phi màu hoặc giảm số series.

Grayscale là công cụ hỗ trợ đánh giá, không thay thế kiểm thử thực tế với người dùng có nhu cầu accessibility.

### 12.5. Không tô đậm mọi thứ

Nếu toàn bộ dashboard đều dùng màu cảnh báo, người xem khó xác định phần thực sự cần hành động. Dùng màu nổi bật cho sự kiện vượt ngưỡng, lỗi, mất dữ liệu và điểm cần drill-down; dùng nền/đường trung tính cho cấu trúc.

Số lượng màu ít nhưng có ý nghĩa thường dễ đọc hơn bảng màu nhiều sắc ngẫu nhiên.


---

## 13. Các dạng visualization khác cần kiểm thử

### 13.1. Heatmap

Heatmap dùng màu để mô tả cường độ, ví dụ phân bố request duration theo thời gian. Nguy cơ lớn nhất là màu nền và các mức cường độ khó phân biệt ở một theme.

Cần kiểm tra:
- Color scale có legend hoặc colorbar giải thích giá trị.
- Các vùng có giá trị thấp khác rõ vùng chưa có dữ liệu.
- Các bin có tooltip cho phép đọc giá trị chính xác.
- Trục thời gian, y-axis buckets và đơn vị rõ.
- Không để vùng rỗng nhìn giống vùng giá trị thấp nhất.
- Palette vẫn cho thấy gradient có nghĩa ở light/dark và trong grayscale.
- Nếu dùng log scale, panel title/description phải ghi rõ.

### 13.2. Bar chart và histogram

Với bar chart:
- Nhãn từng category vẫn đọc được.
- Cột có đường viền/khoảng cách đủ để phân biệt.
- Cột rỗng không bị hiểu thành giá trị 0 nếu thực tế thiếu dữ liệu.
- Trục âm/dương hoặc baseline rõ.
- Tooltip có số và đơn vị.

Với histogram:
- Bin labels và count/density cần được giải thích.
- Không dùng gradient quá nhạt đến mức các cột biến mất.
- Khi so sánh nhiều distributions, tránh để các vùng fill che nhau.

### 13.3. State timeline và Status history

Các panel này dễ bị lệ thuộc vào màu. Ví dụ màu xanh biểu thị HEALTHY, vàng WARNING, đỏ CRITICAL, xám NO DATA. Cần:

- Mỗi trạng thái có nhãn, tooltip hoặc legend.
- Người dùng biết cửa sổ thời gian và duration.
- Các đoạn rất ngắn vẫn có thể xem chi tiết.
- Có cách phân biệt NO DATA và UNKNOWN.
- Màu giữa các states vẫn đủ phân biệt ở hai theme.
- Không tô màu green kéo dài qua khoảng không có samples do lựa chọn connect/interpolate không phù hợp.

### 13.4. Pie chart và tỷ lệ

Pie chart hiển thị tỷ trọng, nhưng nhiều lát màu gần nhau gây khó phân biệt, đặc biệt trong dark theme với legend dài.

Ưu tiên:
- Số lượng categories vừa phải.
- Legend có tên và phần trăm.
- Tooltip có giá trị.
- Tránh chỉ dựa vào màu lát để kể câu chuyện.
- Cân nhắc Bar chart nếu cần so sánh chính xác nhiều category.

### 13.5. Text/Markdown panel

Text panel thường chứa runbook, link, hướng dẫn hoặc trạng thái bằng chữ. Kiểm tra:
- Heading có phân cấp phù hợp.
- Link có thể nhận biết ngoài màu.
- Code/monospace text và blockquote có tương phản tốt.
- Table trong Markdown không tràn ở viewport hẹp.
- Custom HTML/CSS (nếu được cho phép) không hard-code màu nền/chữ đối nghịch với theme.
- Không dùng raw HTML để giả lập status khi một panel chuyên dụng đã hỗ trợ nhãn và thresholds.

### 13.6. Third-party panels

Một plugin panel ngoài hệ sinh thái chuẩn có thể không dùng theme tokens hoặc không cập nhật theo phiên bản Grafana. Kiểm tra:
- Plugin version và compatibility.
- Màu default ở light/dark.
- Custom overrides.
- Responsive rendering.
- Tooltip và keyboard focus.
- No data/error state.
- Export/screenshot nếu workflow yêu cầu.

Nếu plugin không đáp ứng, cân nhắc panel chuẩn trước khi xây workaround bằng CSS.

---

## 14. Ma trận kiểm thử light/dark có thể lặp lại

### 14.1. Đừng thử nghiệm bằng cảm giác ngẫu nhiên

Một kết quả “trông ổn trên máy tôi” không thể tái lập. Kiểm thử phải có:
- URL/dashboard UID và phiên bản dashboard.
- Grafana version/plugin version khi có.
- Viewer role.
- Theme.
- Viewport/zoom.
- Dataset và time range.
- Kết quả mong đợi.
- Bằng chứng và lỗi tìm được.

### 14.2. Ma trận tối thiểu

| Kịch bản | Light | Dark | Điều phải xác nhận |
| --- | --- | --- | --- |
| Desktop, dữ liệu bình thường | Test | Test | Titles, values, series, legends, thresholds |
| Desktop, trạng thái cảnh báo | Test | Test | Warning/critical phân biệt bằng chữ và màu |
| Không có dữ liệu | Test | Test | NO DATA rõ, không biến thành Healthy |
| Query error | Test | Test | Message dễ đọc, không bị lẫn empty state |
| Nhiều series | Test | Test | Đường và legend phân biệt |
| Màn hình hẹp | Test | Test | Variables, axes, tables, tooltip không vỡ |
| Zoom 200% | Test | Test | Text/controls không bị mất thông tin thiết yếu |
| Logs dài | Test | Test | Severity, timestamps, JSON, trace link |
| Trace phức tạp | Test | Test | Parent-child, Resource, Events, Status |
| Hover/focus/selected | Test | Test | Tooltip, selected state, keyboard focus |
| Grayscale | Test | Test | Có thể hiểu nội dung mà không dựa duy nhất vào màu |
| Screenshot/export | Nếu dùng | Nếu dùng | Nội dung còn dễ đọc trong sản phẩm đầu ra |

Điểm mấu chốt là **cùng kịch bản dữ liệu phải được chạy ở cả hai theme**. Nếu chỉ chụp light với dữ liệu bình thường và dark với dữ liệu lỗi, rất khó so sánh màu.

### 14.3. Dữ liệu kiểm thử nên có các trạng thái

Một tập dữ liệu test hữu ích gồm:

~~~text
Service A: Healthy, p95 = 220 ms, error ratio = 0.2%
Service B: Warning, p95 = 620 ms, error ratio = 1.8%
Service C: Critical, p95 = 1200 ms, error ratio = 8.1%
Service D: No data, không có sample mới
Service E: Stale, sample cuối cách đây 20 phút
Service F: Query error, datasource timeout
Logs: INFO / WARN / ERROR, JSON dài, trace_id
Traces: Nhiều services, một ERROR span và một exception event
~~~

Các giá trị chỉ dùng minh họa. Khi chạy thực tế, phải tránh gây lỗi trên production hoặc đưa dữ liệu nhạy cảm vào screenshots.

### 14.4. Giữ điều kiện đo ổn định

Để so sánh trước/sau hoặc light/dark:
1. Dùng cùng dashboard version.
2. Cố định time range, ưu tiên absolute range cho test có thể tái lập.
3. Giữ variables giống nhau.
4. Giữ browser zoom và viewport tương ứng.
5. Đợi panels tải xong; ghi rõ query errors nếu có.
6. Chuyển theme, mở lại cùng dashboard.
7. Chụp các vị trí giống nhau.
8. Ghi các chênh lệch thay vì chọn ảnh “đẹp nhất”.

Nếu dữ liệu thay đổi liên tục, freeze time range hoặc dùng test datasource/dữ liệu ổn định.

### 14.5. Kết hợp công cụ và kiểm tra bằng mắt

Công cụ đo contrast hữu ích cho các cặp màu chữ/nền, nhưng không thể tự xác nhận:
- Series có dễ phân biệt không.
- Legend có quá đông không.
- Heatmap có khiến thiếu dữ liệu giống zero không.
- Người dùng tìm được link trong Logs không.
- Tooltip có che nội dung khi zoom không.

Cần kết hợp contrast measurement, visual inspection, keyboard test và user task test.

---

## 15. Quy trình kiểm tra bằng công cụ Grafana

### 15.1. Bắt đầu từ dashboard đang dùng thật

1. Ghi Dashboard UID, folder và người sở hữu.
2. Chọn time range và variables cố định.
3. Kiểm tra các panels quan trọng nhất: service health, latency, errors.
4. Chuyển Light, ghi nhận các điểm khó đọc.
5. Chuyển Dark, ghi nhận tương tự.
6. Kiểm tra Logs/Trace links nếu dashboard có cross-signal navigation.
7. Kiểm tra viewer role, không chỉ editor mode.

### 15.2. Khi vấn đề ở series color

Trong panel editor:
- Mở Time series visualization options.
- Kiểm tra Standard options → Color scheme.
- Kiểm tra Field overrides hoặc series-specific color.
- Kiểm tra line width, fill opacity, points và legend.
- Thử màu có tương phản/khả năng phân biệt tốt hơn trên cả hai nền.
- Đọc lại cùng trace/time series ở light/dark.

Không chỉnh query chỉ để thay một vấn đề về màu nếu dữ liệu vẫn chính xác.

### 15.3. Khi vấn đề ở thresholds

Kiểm tra:
- Threshold values.
- Threshold mode (absolute/percentage nếu visualization hỗ trợ).
- Threshold colors.
- Background hoặc text color mode.
- Value mappings.
- Unit và min/max.
- Ngưỡng hiển thị trong tooltip/annotation.

Một màu threshold rõ trên nền tối nhưng nhạt trên nền sáng có thể cần thay màu hoặc thay kiểu hiển thị, không nhất thiết thay giá trị ngưỡng nghiệp vụ.

### 15.4. Khi vấn đề ở nhãn

Kiểm tra:
- Display name.
- Field labels/tags.
- Legend placement và width.
- Axis label.
- Decimals.
- Panel title/description.
- Dashboard variables.

Tăng font lớn hơn không khắc phục được tên series vô nghĩa như `A`, `B` nếu người dùng không biết chúng đại diện gì.

### 15.5. Query inspector để phân biệt lỗi dữ liệu

Nếu một panel trống hoặc hiện zero sai:
1. Mở Query inspector.
2. Kiểm tra datasource request.
3. Xác định response thành công, empty hay error.
4. Kiểm tra data frames trước transformations.
5. So query với dashboard variables.
6. Chỉ sửa màu/no-value sau khi biết semantics dữ liệu.

Không dùng một màu xanh để che query error hoặc mất telemetry.

### 15.6. Kiểm tra Panel JSON/provisioning

Nếu dashboard được quản lý bằng code:
- Xem thay đổi trong color scheme/overrides/thresholds.
- Ghi rõ ý nghĩa của custom colors.
- Test lại trên bản Grafana triển khai.
- Kiểm tra plugin dependencies.
- Quản lý screenshot/QA evidence cùng bản dashboard release khi cần.
- Không sửa JSON ngoài quy trình phân quyền/review.

Một màu được khai báo đúng trong JSON không chứng minh nó đạt tương phản trên UI render thực tế.

---

## 16. Quy tắc sửa lỗi theo mức độ tác động

### 16.1. Phân loại mức ưu tiên

| Mức | Ví dụ | Hành động đề xuất |
| --- | --- | --- |
| **P0 — Nguy cơ kết luận sai** | NO DATA bị tô xanh thành HEALTHY; critical line không thấy | Chặn release hoặc sửa ngay trước khi dùng vận hành |
| **P1 — Che mất tín hiệu quan trọng** | Error severity khó đọc; threshold gần như biến mất | Sửa trước khi đưa vào dashboard chính |
| **P2 — Gây khó khăn đáng kể** | Legend tràn, table text nhỏ, tooltip cắt bớt thông tin | Sửa trong vòng cải thiện giao diện |
| **P3 — Trang trí** | Spacing chưa đều, màu phụ không tối ưu nhưng vẫn hiểu đúng | Cân nhắc sau các vấn đề dữ liệu/khả năng đọc |

Mức P0–P3 là **quy ước triage minh họa**, không phải chuẩn có sẵn của Grafana; tổ chức có thể thay bằng severity model riêng.

### 16.2. Chọn phương án sửa đúng bản chất

| Vấn đề | Hướng sửa ưu tiên |
| --- | --- |
| Text/label thiếu contrast | Chọn màu chữ/background hoặc component theme-aware phù hợp |
| Hai series giống nhau | Cải thiện legend, màu, line style/marker hoặc tách panel |
| Threshold không rõ | Ghi giá trị/unit, điều chỉnh cách render, màu/opacity |
| Table cell status khó đọc | Thêm text status, điều chỉnh cell background/text |
| Log severity không rõ | Thêm severity text, chỉnh màu và metadata layout |
| Trace span khó phân biệt | Tên span/service, duration, selection/focus, tooltip |
| Dashboard quá dày | Giảm số panels/series/columns, nhóm theo câu hỏi |
| No data giống Healthy | Sửa no-value semantics, mapping, query fallback |
| Text panel màu cứng | Thay bằng Markdown/theme-aware style; giảm custom CSS |
| Plugin không hỗ trợ theme | Nâng plugin hoặc thay visualization thích hợp |

### 16.3. Mỗi lỗi cần bằng chứng

Một issue dễ xử lý nên có:
- Dashboard/panel ID.
- Theme và viewport.
- Mô tả vấn đề có thể tái hiện.
- Screenshot (nếu không lộ dữ liệu nhạy cảm).
- Bằng chứng đo contrast nếu liên quan.
- Tác động đến khả năng đọc hoặc quyết định.
- Cách sửa được đề xuất.
- Kết quả retest light/dark.

### 16.4. Không sửa light rồi phá dark

Sau mỗi thay đổi màu, width, layout hoặc text:
1. Kiểm tra light.
2. Kiểm tra dark.
3. Kiểm tra hover/focus/tooltip.
4. Kiểm tra mobile/zoom ở tình huống đã lỗi.
5. Xác nhận dữ liệu/threshold không thay đổi ngoài dự kiến.

Thiết kế theme-safe là **quy trình kiểm thử hai chiều**, không phải hai lần chỉnh sửa độc lập.

---

## 17. Ví dụ báo cáo kiểm thử có cấu trúc

### 17.1. Mẫu bảng kết quả

| Mã | Panel | Theme | Viewport | Điều kiện | Kết quả | Mức |
| --- | --- | --- | --- | --- | --- | --- |
| UI-01 | p95 latency | Light | Desktop | Đường warning vàng nhạt gần trùng nền | FAIL | P1 |
| UI-02 | p95 latency | Dark | Desktop | Đường warning rõ, legend đọc được | PASS | — |
| UI-03 | Service status | Dark | Desktop | No data bị map thành 0/Healthy | FAIL | P0 |
| UI-04 | Logs | Light | Laptop | Trace link chỉ nhận biết khi hover | FAIL | P2 |
| UI-05 | Trace view | Dark | Zoom 150% | Event attributes không bị cắt | PASS | — |
| UI-06 | Variables | Light | Viewport hẹp | Menu chọn service tràn viewport | FAIL | P2 |

Đây là bảng mẫu. Số liệu và kết quả phải được xác minh trên dashboard thực tế; không dùng làm chứng cứ rằng một bản Grafana cụ thể đang có các lỗi này.

### 17.2. Mẫu mô tả issue

~~~text
Issue: UI-01
Panel: p95 latency
Grafana dashboard: app-checkout / UID: illustrative
Theme: Light
Viewport: 1366 x 768
Browser zoom: 100%

Expected:
  Đường p95, threshold 500 ms và legend nhìn rõ.

Observed:
  Đường threshold vàng nhạt gần hòa vào vùng đồ thị.

Impact:
  Người xem có thể không nhận ra ngưỡng SLO.

Fix:
  Chỉnh màu/line style và thêm nhãn threshold 500 ms.

Retest:
  Light: PASS/FAIL
  Dark:  PASS/FAIL
~~~

### 17.3. Báo cáo là một phần của quản lý dashboard

Khi dashboard được provisioning:
- Lưu issue trong hệ thống làm việc của nhóm.
- Liên kết tới commit/change request.
- Ghi reviewer và ngày retest.
- Đưa test matrix vào checklist release.
- Không chụp ảnh chứa tokens, usernames nhạy cảm, raw SQL hoặc thông tin khách hàng nếu chưa được phép.

### 17.4. Tiêu chí chấp nhận trước khi dùng trực ca

Một dashboard có thể được coi là đủ điều kiện kiểm thử giao diện khi:
- Không còn vấn đề P0/P1 ảnh hưởng diễn giải trạng thái.
- Mọi panel critical đều có text/unit/threshold rõ ở light/dark.
- No data, stale, error, warning, critical có cách nhận biết không dựa riêng vào màu.
- Variables/tooltip/links hoạt động ở ít nhất một viewport vận hành mục tiêu.
- Dữ liệu và semantic meanings không bị thay đổi bởi sửa giao diện.
- Có người sử dụng trực ca review ít nhất một kịch bản xử lý tình huống.


---

## 18. Case study 1 — Đường p95 latency mất trên light theme

### Bối cảnh

Một dashboard `checkout-api` có ba series: p50, p95 và p99 latency. Trên dark theme, đường p95 vàng nhạt rất rõ. Khi mở light theme, p95 gần như hòa vào nền trắng, đặc biệt khi nằm gần đường grid.

### Dấu hiệu

- Tooltip vẫn trả đúng p95 tại mỗi timestamp.
- Legend hiển thị tên p95.
- Query Prometheus không lỗi.
- Chỉ khả năng nhìn đường bị suy giảm.

### Nguyên nhân

Một field override ấn định màu custom cố định, kiểm tra màu mới chỉ được thực hiện trên dark theme.

### Hướng khắc phục

1. Ghi lại series, color override, line width và fill opacity.
2. Đo tương phản màu đường với background thực tế ở hai theme.
3. Chọn màu có khả năng đọc ở cả hai theme.
4. Tăng độ dày đường hoặc dùng marker/line style nếu panel hỗ trợ.
5. Giữ legend p50/p95/p99 và đơn vị ms.
6. Kiểm tra vùng p95 chồng lên p99 và threshold 500 ms.
7. Retest light/dark với cùng time range.

### Tiêu chí đạt

Người kiểm thử có thể chỉ ra p95 bằng mắt và xác minh giá trị bằng tooltip ở cả hai theme mà không dựa vào trí nhớ về màu.

---

## 19. Case study 2 — Stat No data bị hiểu là Healthy

### Bối cảnh

Stat panel “5xx error ratio” được cấu hình No value thành `0`. Threshold dưới 1% tô xanh. Sau khi target scrape bị mất, query không có datapoint nhưng Stat vẫn thể hiện giá trị 0 và nền xanh.

### Hậu quả

Người trực ca cho rằng error ratio bằng 0%, trong khi thực tế service đang không được quan sát.

### Gốc vấn đề

Không phải chỉ là màu: một empty response đã bị chuyển thành số zero có ý nghĩa sức khỏe. Trên light và dark, nền xanh càng củng cố kết luận sai.

### Hướng khắc phục

1. Kiểm tra Query inspector xác nhận result empty.
2. Bỏ fallback/No value = 0 khi không có cơ sở nghiệp vụ.
3. Dùng text `NO DATA` hoặc `UNKNOWN`.
4. Hiển thị freshness và target coverage riêng.
5. Chỉ map màu Healthy cho giá trị SLI thực với dữ liệu đủ mới.
6. Kiểm tra No data text trên cả light và dark.
7. Test lại với sample thực sự bằng zero để bảo đảm không bị hiểu nhầm.

### Tiêu chí đạt

Zero hợp lệ và No data hiển thị khác nhau về **text và trạng thái**, không chỉ khác sắc độ.

---

## 20. Case study 3 — Area fill che mất threshold

### Bối cảnh

Time series “requests/s” có area fill đậm. Đường threshold warning bị che một phần ở light theme; trên dark theme vùng tô trông quá rực, che một series nhỏ.

### Điều tra

- Xem fill opacity và gradient.
- So background panel/plot area.
- Kiểm tra ngưỡng ở vị trí giao nhau.
- Mở tooltip để xác nhận giá trị.
- Xem legend và màu của series nhỏ.

### Hướng khắc phục

- Giảm fill opacity hoặc chỉ hiển thị line.
- Dùng threshold label hoặc annotation nêu giá trị.
- Tách series khác đơn vị khỏi panel.
- Kiểm tra line width và legend.
- Retest các đoạn peak và low traffic, không chỉ đoạn trung bình.

### Bài học

Hiệu ứng đẹp mắt không được làm giảm khả năng nhìn nhận số liệu hoặc ngưỡng SLO.

---

## 21. Case study 4 — Table status khó đọc vì cell background

### Bối cảnh

Một bảng hiển thị Service, p95 và Status. Cell `CRITICAL` được tô đỏ nhưng text có màu đậm quá gần nền đỏ; cell `WARNING` có màu vàng nhạt và chữ trắng gần như biến mất trong light theme.

### Nguyên nhân

Cấu hình custom background colors không xét contrast của text trên nền cell, và trạng thái được kiểm thử trên vài dòng dữ liệu bình thường.

### Hướng khắc phục

1. Tạo dữ liệu mẫu đủ HEALTHY/WARNING/CRITICAL/NO DATA.
2. Kiểm tra mọi background state ở hai theme.
3. Điều chỉnh text/background mapping hoặc chọn kiểu hiển thị khác.
4. Giữ chữ trạng thái ngay trong cell.
5. Kiểm tra hover/selected state.
6. Kiểm tra view hẹp và hàng có tên service dài.
7. Đo contrast tại cell render thực tế.

### Tiêu chí đạt

Mỗi trạng thái đọc được khi xem bình thường, grayscale và khi chọn hàng.

---

## 22. Case study 5 — Log severity và JSON highlight mờ

### Bối cảnh

Logs panel hiển thị INFO, WARN và ERROR từ Loki. Ở dark theme, severity text đủ rõ; ở light theme, WARN vàng nhạt không nổi bật, đoạn JSON key/value màu xám khó đọc.

### Điều tra

- So text color với background.
- Kiểm tra selector và log line thực tế.
- Đọc dòng ERROR và WARN không dựa vào màu.
- Test filter highlight `timeout`.
- Mở expanded log details.
- Kiểm tra trace ID link.

### Hướng khắc phục

- Bảo đảm severity labels có chữ.
- Giảm màu trang trí không cần thiết.
- Đặt trọng tâm vào timestamp, service và message.
- Kiểm tra contrast của highlight và JSON metadata.
- Giữ link trace có dấu hiệu tương tác rõ.

### Bài học

Nhật ký là dữ liệu chữ dày đặc; nếu chỉ chỉnh màu severity mà bỏ qua typography, người dùng vẫn khó đọc.

---

## 23. Case study 6 — Trace view có nhiều màu nhưng khó hiểu

### Bối cảnh

Trace trong Tempo đi qua gateway, checkout-api, payment-api và database. Người xem thấy nhiều màu spans nhưng không biết màu nào đại diện service, status hay duration.

### Điều tra

1. Chọn root span và đọc service name.
2. Chọn child span và kiểm tra Resource attributes.
3. Xem Span Kind, duration, Events và Status.
4. So parent-child.
5. Mở log liên kết.
6. Chuyển light/dark để kiểm tra selected span và tooltip.

### Hướng khắc phục

- Dùng tên operation/service rõ.
- Đảm bảo selected state không chỉ khác về màu nền rất nhẹ.
- Trình bày numeric duration và status description.
- Không gán ý nghĩa lỗi cho màu nếu màu chỉ dùng để phân biệt service.
- Kiểm tra long trace với nhiều child spans và cuộn dọc.

### Bài học

Màu phải có legend hoặc ngữ cảnh; operation name, relationship và numeric details vẫn là bằng chứng chính.

---

## 24. Case study 7 — Dashboard khó thao tác ở zoom 200%

### Bối cảnh

Trên laptop, dashboard có hàng variables dài và nhiều panel nhỏ. Ở zoom 200%, dropdown `$service` tràn ra ngoài màn hình, legend bị cắt và tooltip che toàn bộ plot. Cả light và dark đều bị ảnh hưởng nhưng mức khó nhìn khác nhau.

### Điều tra

- Xác định viewport và zoom.
- Dùng cùng variables và time range.
- Kiểm tra scrollbar và dropdown placement.
- Test click/keyboard focus.
- Kiểm tra title, unit và tooltip.

### Hướng khắc phục

- Bỏ bớt variables không quan trọng khỏi hàng chính.
- Đặt tên variable ngắn, dễ hiểu.
- Tăng chiều cao panel/giảm mật độ legend.
- Bỏ bớt series hiển thị mặc định.
- Chia dashboard theo luồng điều tra thay vì nhồi một màn hình.
- Duy trì link drill-down tới dashboard chi tiết.

### Bài học

Contrast đạt nhưng layout vỡ vẫn là dashboard khó đọc. Khả năng zoom là một phần quan trọng của kiểm thử accessibility.

---

## 25. Case study 8 — Text panel hard-code màu làm dashboard mất chữ

### Bối cảnh

Một Text panel dùng HTML/CSS riêng để tạo “trạng thái service”. Style đặt chữ trắng và background trong suốt. Dark theme trông bình thường; light theme khiến chữ trắng trên nền sáng gần như vô hình.

### Nguyên nhân

Style của nội dung không dùng theme-aware tokens và phụ thuộc vào màu nền do người thiết kế giả định.

### Hướng khắc phục

1. Xác định phần CSS/HTML nào đang hard-code text/background.
2. Ưu tiên Markdown và theme-aware components sẵn có.
3. Nếu cần custom component, dùng API/theme capabilities chính thức của plugin.
4. Không hack selectors DOM nội bộ Grafana để đổi màu theo theme.
5. Dùng text status và ngưỡng có nghĩa.
6. Test sau khi deploy/provision ở light và dark.
7. Kiểm tra screenshot/export và quyền viewer.

### Bài học

Một widget tùy biến không tự thích ứng chỉ vì giao diện Grafana xung quanh tự thích ứng.


---

## 26. Quy trình thực hành A — Kiểm tra một dashboard ở light/dark

**Mục tiêu:** Tạo báo cáo kiểm thử lặp lại được cho một dashboard ứng dụng Grafana.

**Điều kiện:** Có dashboard test với ít nhất một Time series, một Stat, một Table và một Text panel; có quyền xem cả light và dark themes. Nếu dashboard chính không có đủ loại panel, dùng một dashboard staging hoặc một bản sao được cấp quyền.

### Bước thực hiện

1. Ghi dashboard UID, Grafana version nếu biết, time range và service/environment.
2. Dùng time range cố định, ví dụ một khoảng absolute trên dữ liệu test.
3. Chọn Light theme từ preferences.
4. Kiểm tra title, variables và time picker.
5. Đọc từng panel: value, unit, axis, legend và threshold.
6. Mở tooltip của một điểm bình thường và một điểm vượt ngưỡng.
7. Đọc một Table row có HEALTHY, WARNING, CRITICAL và NO DATA nếu dữ liệu hỗ trợ.
8. Chụp hoặc ghi bằng chứng từ dashboard không chứa dữ liệu nhạy cảm.
9. Chuyển Dark theme.
10. Lặp lại các thao tác tương ứng, giữ nguyên time range và variables.
11. Ghi lỗi chỉ xuất hiện ở một theme.
12. Sửa một field color override hoặc label theo đúng nguyên nhân.
13. Retest cả hai theme sau sửa.
14. Ghi rõ trạng thái PASS/FAIL từng nhóm thành phần.

### Bảng kết quả thực hành

| Thành phần | Light | Dark | Bằng chứng |
| --- | --- | --- | --- |
| Title và variables | PASS/FAIL | PASS/FAIL | Text có rõ, menu có cắt không? |
| Time series | PASS/FAIL | PASS/FAIL | Series, legend, threshold |
| Stat | PASS/FAIL | PASS/FAIL | Unit, value, No data |
| Table | PASS/FAIL | PASS/FAIL | Headers, status cells, links |
| Tooltip | PASS/FAIL | PASS/FAIL | Hover/focus, nội dung đầy đủ |
| Text panel | PASS/FAIL | PASS/FAIL | Chữ/link rõ, không hard-code nền |
| Data links | PASS/FAIL | PASS/FAIL | Mở đúng đích |

**Tiêu chí đạt:** Không có panel quan trọng nào yêu cầu người xem biết trước màu để hiểu metric, trạng thái hoặc đường điều tra.

---

## 27. Quy trình thực hành B — Kiểm tra màu threshold và WCAG contrast

**Mục tiêu:** Tìm và sửa một lỗi tương phản thực tế, không chỉ nhận xét “màu hơi nhạt”.

### Chuẩn bị

- Time series chứa hai hoặc ba series.
- Một threshold quan trọng, ví dụ 500 ms.
- Stat hoặc Table có trạng thái màu theo giá trị.
- Công cụ đo contrast được phê duyệt hoặc trình duyệt devtools phù hợp.

### Bước thực hiện

1. Mở Light theme, lấy màu đường p95 và nền thực tại plot area.
2. Kiểm tra bằng công cụ đo contrast hoặc đánh giá rõ ràng trên ảnh render.
3. Xác định chữ/label nào cần ngưỡng văn bản và yếu tố nào là đồ họa.
4. Đo text trên background threshold, không chỉ màu text trên nền panel mặc định.
5. Lặp lại với Dark theme.
6. Ghi các vị trí không đạt hoặc khó phân biệt.
7. Điều chỉnh color override, line width, fill opacity hoặc background mode.
8. Thêm label `Threshold 500 ms` và status text nếu thiếu.
9. Xem biểu đồ grayscale để kiểm tra phân biệt series.
10. Mở tooltip để xác minh số liệu vẫn đúng.
11. Retest cả hai theme và hai giá trị ở hai phía threshold.
12. Ghi screenshot và tỷ lệ contrast đã đo nếu sử dụng công cụ.

### Tiêu chí đạt

- Text quan trọng đáp ứng mục tiêu tương phản phù hợp.
- Đường/marker cần thiết có thể nhìn và nhận diện.
- Trạng thái cảnh báo vẫn hiểu được khi bỏ màu.
- Ngưỡng nghiệp vụ và query không thay đổi chỉ để “làm đẹp”.

---

## 28. Quy trình thực hành C — Kiểm tra Logs và Trace ở cả hai theme

**Mục tiêu:** Đảm bảo quá trình điều tra sự cố xuyên tín hiệu vẫn đọc được, từ dashboard sang Explore và Tempo.

### Dữ liệu test

Một request thử nghiệm hợp lệ có:
- Metric response latency.
- Logs gồm INFO/WARN/ERROR.
- Trace ID/Span ID liên kết.
- Trace có nhiều services và một span ERROR được ghi nhận an toàn trong staging.
- Không có thông tin nhạy cảm trong nội dung minh họa.

### Bước thực hiện

1. Chọn Light theme và mở dashboard ứng dụng.
2. Từ panel Logs, mở Loki Explore.
3. Đọc timestamp, severity, service name và message.
4. Thử filter một từ khóa, kiểm tra highlight.
5. Mở một log JSON dài, kiểm tra key/value text.
6. Theo trace ID mở Tempo trace.
7. Xác định root span, child spans, Resource, Events và Status.
8. Mở tooltip hoặc span details có nội dung dài.
9. Thử data link từ span về logs nếu cấu hình.
10. Chuyển Dark theme và lặp lại.
11. Thử zoom 150% khi đọc logs/traces.
12. Ghi lỗi về màu, clipping, selection hoặc link visibility.
13. Sửa đúng panel/field/plugin nếu được phép; không sửa dữ liệu để che lỗi UI.

### Tiêu chí đạt

Người kiểm thử đọc được mức severity, timestamp, service, Trace ID/Span ID, operation name, duration và Span Status ở cả hai theme; các bước drill-down có thể thao tác.

---

## 29. Quy trình thực hành D — Kiểm thử No data và Query error

**Mục tiêu:** Bảo đảm light/dark không vô tình biến sự thiếu dữ liệu thành trạng thái sức khỏe tốt.

### Kịch bản

- Healthy: có dữ liệu và trong ngưỡng.
- Warning/Critical: có dữ liệu và vượt ngưỡng.
- No data: query không trả datapoint.
- Stale: dữ liệu cũ hơn freshness requirement.
- Partial: một phần service/instances mất dữ liệu.
- Query error: datasource/query không chạy thành công.

### Bước thực hiện

1. Tạo một Stat `Service health` trong dashboard staging.
2. Đặt labels cho Healthy/Warning/Critical/Unknown.
3. Dùng query test có sample hợp lệ.
4. Xem Healthy và vượt ngưỡng trong Light theme.
5. Tạo selector rỗng để kiểm tra No data.
6. Kiểm tra No value text không phải `0`.
7. Dùng mẫu stale/partial nếu có fixture.
8. Tạo query error an toàn (ví dụ sai cú pháp trong dashboard test).
9. Xác nhận thông báo lỗi query khác với No data.
10. Chuyển Dark theme và lặp lại.
11. Kiểm tra value mapping và threshold không biến No data thành màu xanh.
12. Nếu dashboard có alert rule, kiểm tra No Data/Error state theo runbook và policy riêng.
13. Retest sau thay đổi màu/threshold/No value.
14. Khôi phục query hợp lệ và ghi lại kết quả.

### Tiêu chí đạt

Người xem phân biệt được trạng thái do **dữ liệu xác nhận** với trạng thái **chưa có đủ bằng chứng**, bất kể dùng theme nào.

---

## 30. Bài tập tình huống tổng hợp

### Đề bài

Bạn được giao review dashboard `payment-api` sau khi tổ chức nâng Grafana. Một số người dùng báo dashboard dễ đọc trên dark theme nhưng khó đọc trên light theme. Dashboard có:

- Time series p50/p95/p99 latency.
- Stat error ratio và request rate.
- Table theo service instance.
- Logs panel Loki.
- Link sang Tempo traces.
- Một Text panel chứa hướng dẫn runbook.
- Variables environment, service, cluster.
- Một panel `No data` do metrics sampling/collection gap.

**Yêu cầu:**

1. Lập ma trận kiểm thử cho Light/Dark và hai viewport.
2. Chỉ ra ít nhất 5 vị trí có nguy cơ tương phản hoặc đọc hiểu sai.
3. Đề xuất cách biểu diễn threshold, NO DATA và ERROR không dựa riêng vào màu.
4. Xác minh điều kiện nào là vấn đề dữ liệu/query, điều kiện nào là vấn đề giao diện.
5. Viết một issue report theo mẫu mục 17.2.
6. Nêu điều kiện chấp nhận trước khi đưa dashboard trở lại dùng trực ca.

### Gợi ý đáp án

Một kết quả đạt nên:
- Chỉ ra threshold line, Stat text/background, Table cell status, Loki severity/highlight và Text panel CSS là các điểm nguy cơ.
- Kiểm tra labels/units, tooltip, theme switch, zoom, viewport, keyboard focus và link.
- Dùng Query inspector để phân biệt No data với Query error.
- Hiển thị chữ `NO DATA`, `QUERY ERROR`, `DEGRADED` thay vì chỉ màu.
- Kiểm tra contrast với background thực, sửa tại field override/panel settings.
- Retest cả hai theme, không chỉ theme gặp lỗi.
- Có bằng chứng screenshot/notes, owner và trạng thái PASS/FAIL.


---

## 31. Câu hỏi tự kiểm tra

### Câu 1 — Phạm vi kiểm thử

Vì sao dashboard đọc được trong dark theme vẫn phải kiểm tra light theme?

### Câu 2 — Theme preferences

Theme trong Grafana có luôn được lưu riêng trong dashboard JSON không?

### Câu 3 — Color overrides

Vì sao một field color override cố định có thể gây vấn đề khi đổi theme?

### Câu 4 — Contrast

Độ tương phản giữa hai màu phụ thuộc vào những yếu tố nào?

### Câu 5 — WCAG cho văn bản thường

Ngưỡng tương phản AA tham chiếu cho văn bản thông thường thường là bao nhiêu?

### Câu 6 — WCAG cho văn bản lớn

Ngưỡng tương phản AA tham chiếu cho văn bản lớn thường là bao nhiêu?

### Câu 7 — Đồ họa và UI

Ngưỡng tham chiếu không phải văn bản thường được dùng cho các thành phần đồ họa thiết yếu là bao nhiêu?

### Câu 8 — Màu duy nhất

Vì sao chỉ dùng đỏ/xanh để biểu diễn lỗi/bình thường là chưa đủ?

### Câu 9 — Hai series giống màu

Có những cách nào phân biệt hai series ngoài thay màu?

### Câu 10 — Tooltip

Vì sao cần kiểm tra tooltip ở cả hai theme và ở viewport hẹp?

### Câu 11 — Gridlines

Gridlines quá đậm hoặc quá nhạt ảnh hưởng biểu đồ thế nào?

### Câu 12 — Unit

Tại sao số 450 trong Stat cần ghi thêm đơn vị?

### Câu 13 — Threshold

Một threshold 500 ms nên được trình bày thế nào ngoài màu đường?

### Câu 14 — Area fill

Fill opacity cao có thể làm giảm khả năng đọc như thế nào?

### Câu 15 — Table status

Cell background có màu có thể tạo lỗi tương phản ở đâu?

### Câu 16 — Logs severity

Nhật ký chỉ dùng màu để phân biệt INFO/WARN/ERROR có rủi ro gì?

### Câu 17 — Trace view

Vì sao màu thanh span không đủ để kết luận một span có lỗi?

### Câu 18 — No data

Có nên đặt No value = 0 rồi tô xanh theo threshold khi query không có dữ liệu không?

### Câu 19 — Error vs No data

Query error khác No data thế nào trong cách trình bày?

### Câu 20 — Data links

Link có thể chỉ nhận diện bằng màu xanh không?

### Câu 21 — Variables

Nên kiểm tra gì với dropdown khi zoom 200%?

### Câu 22 — Zoom

Đạt contrast ratio có đủ để kết luận dashboard accessible ở zoom cao không?

### Câu 23 — Grayscale

Bài kiểm tra grayscale giúp phát hiện vấn đề gì?

### Câu 24 — Custom CSS

Vì sao hard-code text màu trắng trong một Text panel có thể làm nội dung biến mất?

### Câu 25 — Screenshot

Vì sao cần chụp cùng time range và variables khi so Light/Dark?

### Câu 26 — Query inspector

Khi panel trống, Query inspector giúp phân biệt điều gì?

### Câu 27 — Heatmap

Cần phân biệt vùng không có dữ liệu với vùng có cường độ thấp như thế nào?

### Câu 28 — Priority

Vấn đề NO DATA bị tô xanh thành HEALTHY nên được ưu tiên mức nào trong triage minh họa?

### Câu 29 — Retest

Sau khi sửa một màu threshold ở Light theme, cần làm gì?

### Câu 30 — Tiêu chí hoàn tất

Báo cáo kiểm thử giao diện cần chứa những bằng chứng tối thiểu nào?

---

## 32. Đáp án tham khảo

1. Vì cùng một màu/text/plugin có thể có tương phản khác nhau trên hai nền; người xem cũng có theme preferences khác nhau.
2. Không. Trong nhiều triển khai theme thuộc user/profile/preferences hoặc cấu hình giao diện, còn dashboard JSON mô tả panels và dữ liệu.
3. Màu cố định không nhất thiết dùng theme tokens nên có thể rõ ở nền này nhưng gần biến mất trên nền kia.
4. Phụ thuộc độ chói tương đối của foreground/background được render, bao gồm opacity/overlay và trạng thái UI.
5. **4,5:1** cho văn bản kích thước thông thường theo mục tiêu WCAG AA phổ biến.
6. **3:1** cho văn bản lớn theo mục tiêu WCAG AA phổ biến.
7. **3:1** cho thành phần UI/đồ họa cần thiết theo yêu cầu tương phản phi văn bản áp dụng.
8. Người dùng khó phân biệt màu có thể không thấy sự khác biệt; cần text, unit, label hoặc kiểu hình.
9. Legend rõ, display name, line width/style, points/markers, tách panel hoặc giảm số series.
10. Tooltip có thể có chữ thiếu tương phản, bị cắt hoặc che dữ liệu khi zoom/viewport hẹp.
11. Grid quá đậm lấn át series; grid quá nhạt làm mất mốc định hướng giá trị.
12. Số 450 có thể là milliseconds, seconds hoặc một đại lượng khác; unit xác nhận ý nghĩa.
13. Có label `Threshold 500 ms`, đơn vị, annotation hoặc tooltip giải thích ngưỡng.
14. Có thể che gridlines, annotation và các series nhỏ; làm màu trở nên quá rực hoặc hòa nhau.
15. Chữ có thể gần trùng màu với background cell sau threshold; còn selected/hover state thay đổi màu cuối.
16. Người dùng có thể bỏ lỡ cảnh báo hoặc nhầm severity, đặc biệt ở theme còn lại hoặc grayscale.
17. Màu có thể chỉ biểu diễn service grouping; phải đọc Span Status, operation, duration, attributes và Events.
18. Không. Empty result không phải sample zero; cần No data/Unknown và kiểm tra telemetry health.
19. No data là kết quả không có sample/row phù hợp; Query error là không thực thi thành công, cần message và cách xử lý riêng.
20. Không nên. Link cần text/indicator nhận biết, hover/focus phù hợp và destination rõ.
21. Chiều rộng/menu overflow, search, selected item contrast, focus, khả năng thao tác và layout.
22. Không. Text/legend/tooltip có thể bị cắt hoặc controls mất khả năng thao tác dù contrast đủ.
23. Phát hiện trường hợp chỉ dựa vào sắc màu để phân biệt series, states hoặc threshold.
24. Chữ trắng có thể mất trên nền sáng nếu background của panel/HTML trong suốt hoặc thay theo theme.
25. Để so đúng giao diện mà không nhầm khác biệt do dữ liệu, thời điểm hoặc filter.
26. Query thành công nhưng empty, null/zero, lỗi truy vấn và những khác biệt trước/sau transformation.
27. Dùng legend/colorbar, tooltip, nhãn và empty state rõ; không để missing bins giống mức thấp nhất.
28. **P0** trong mô hình triage minh họa vì làm người dùng kết luận service khỏe khi không có bằng chứng.
29. Retest Dark, Light, hover/tooltip, các states cảnh báo và viewport/zoom đã gây lỗi.
30. Dashboard/panel, theme, viewport/zoom, dataset/time range, expected/observed, tác động, screenshot/contrast nếu cần, fix, retest status và owner.

---

## 33. Checklist trước khi công bố dashboard

### Theme và điều kiện kiểm thử

- [ ] Cùng dashboard/time range/variables được kiểm tra ở Light và Dark.
- [ ] Đã kiểm tra bằng viewer role, không chỉ editor.
- [ ] Ghi Grafana version/plugin version khi cần tái hiện.
- [ ] Có test ở viewport desktop và màn hình hẹp phù hợp.
- [ ] Có test ở zoom lớn cho các khu vực quan trọng.
- [ ] Có kiểm tra screenshot/export nếu sản phẩm có sử dụng ảnh.

### Chữ và độ tương phản

- [ ] Titles, numbers, units, axis labels, legends đều đọc được ở Light/Dark.
- [ ] Text chính đáp ứng mục tiêu contrast phù hợp (tham chiếu 4,5:1).
- [ ] Text lớn đáp ứng mục tiêu phù hợp (tham chiếu 3:1).
- [ ] UI/non-text graphics thiết yếu có đủ contrast theo tiêu chí áp dụng.
- [ ] Không có text xám nhạt khó đọc trên nền sáng/tối.
- [ ] Dấu tiếng Việt và tên service không bị clipping.
- [ ] Text panel không hard-code màu làm mất nội dung ở một theme.
- [ ] Hyperlinks và focus indicators nhận biết được.

### Time series và các biểu đồ

- [ ] Các series phân biệt được khi chồng lấn.
- [ ] Legend có tên và đơn vị, không tràn/cắt mất thông tin chính.
- [ ] Trục, gridlines và zero baseline có độ nổi phù hợp.
- [ ] Threshold có label/value/units, không chỉ là một đường màu.
- [ ] Area fill không che series hoặc annotation.
- [ ] Tooltip dễ đọc khi hover và ở viewport hẹp.
- [ ] Heatmap có colorbar/tooltip, missing khác low intensity.
- [ ] Charts không phụ thuộc duy nhất vào màu để mã hóa trạng thái.
- [ ] Đã thử grayscale hoặc mô phỏng giảm phân biệt màu khi phù hợp.

### Stat, Gauge và Table

- [ ] Stat có title, unit, time window và context.
- [ ] Threshold background không làm mất tương phản của value/title.
- [ ] Gauge filled/unfilled/threshold segments đủ phân biệt.
- [ ] Table headers và cells đọc được trong cả hai theme.
- [ ] Status cells có chữ HEALTHY/WARNING/CRITICAL/NO DATA.
- [ ] Long names không bị cắt đến mức không phân biệt entities.
- [ ] Hover/selected rows vẫn có text đọc được.

### Logs, Trace và tương tác

- [ ] Severity INFO/WARN/ERROR có text rõ.
- [ ] Log timestamp, service, metadata và JSON vẫn đọc được.
- [ ] Search/filter highlight không che log message.
- [ ] Trace span names, duration, Resource, Events và Status đọc được.
- [ ] Không nhầm màu của service với trạng thái lỗi.
- [ ] Variables, time picker, links và dropdown không bị tràn layout.
- [ ] Data links sang Loki/Tempo/Explore dễ nhận diện.
- [ ] Keyboard focus và popup/menu được kiểm tra khi UI hỗ trợ.

### No data, Alert và chất lượng trình bày

- [ ] No data khác giá trị zero thực.
- [ ] Query error khác No data.
- [ ] Stale/Partial/Unknown có nhãn rõ khi tồn tại.
- [ ] Không map null/empty thành HEALTHY bằng value mapping.
- [ ] Loading state không bị nhầm là dữ liệu.
- [ ] Threshold/value mappings có semantics đúng.
- [ ] Không có màu cố định gây sai nghĩa sau khi đổi theme.

### Release, provisioning và bằng chứng

- [ ] Lỗi P0/P1 theo quy ước nhóm đã được sửa hoặc chặn release.
- [ ] Mỗi thay đổi có retest Light và Dark.
- [ ] Có issue report gồm expected/observed, theme, viewport và tác động.
- [ ] Screenshot được làm sạch thông tin nhạy cảm.
- [ ] Dashboard JSON/provisioning giữ nguyên metric/query semantics.
- [ ] Third-party plugins được test theo Grafana version triển khai.
- [ ] Người trực ca hoặc viewer đại diện đã thử ít nhất một luồng điều tra.

---

## 34. Tổng kết và tài liệu tham khảo

Một dashboard Grafana dễ đọc ở **giao diện sáng và tối** phải thỏa mãn ba yêu cầu cùng lúc:

1. **Nhìn thấy:** chữ, series, ngưỡng, trạng thái và controls có tương phản đủ, kể cả background/opacity/hover thay đổi.
2. **Hiểu đúng:** các giá trị có label, unit, legend, threshold và trạng thái rõ ràng; không dựa duy nhất vào màu.
3. **Hành động được:** variables, tooltip, Logs/Trace links, focus và dữ liệu chi tiết vẫn có thể sử dụng trên viewport thực tế.

Các điểm cần nhớ:

- **Kiểm tra cả Light và Dark** với cùng dataset/time range.
- **WCAG contrast ratios** là tham chiếu có thể đo; phải kết hợp kiểm tra khả năng phân biệt series, màu trạng thái và layout.
- **Time series** cần rõ series, axes, legends, thresholds, fill opacity và tooltip.
- **Stat/Gauge/Table** cần số liệu và trạng thái có chữ, không bị text/background tương phản thấp.
- **Loki Logs và Tempo Traces** cần rõ timestamps, severity, operation, Resource, Events, Status và links.
- **No data, Query error, Stale và Partial** phải được trình bày riêng, không gắn màu Healthy cho dữ liệu không tồn tại.
- **Custom CSS, màu cố định và plugin** là điểm có nguy cơ không theo theme; ưu tiên cách render/theme-aware được hỗ trợ.
- **Kiểm thử có ma trận, bằng chứng và retest** giúp dashboard duy trì độ tin cậy sau upgrade/provisioning.

Quy trình đề xuất:

**Chọn kịch bản dữ liệu → cố định time range/variables → thử Light → thử Dark → đo/quan sát contrast và trạng thái → sửa field/panel → retest cả hai theme → ghi kết quả chấp nhận.**

### Tài liệu chính thức để tham khảo

- [Grafana — Dashboard best practices](https://grafana.com/docs/grafana/latest/dashboards/build-dashboards/best-practices/)
- [Grafana — Configure dashboard preferences](https://grafana.com/docs/grafana/latest/administration/user-management/user-preferences/)
- [Grafana — Time series visualization](https://grafana.com/docs/grafana/latest/panels-visualizations/visualizations/time-series/)
- [Grafana — Stat visualization](https://grafana.com/docs/grafana/latest/panels-visualizations/visualizations/stat/)
- [Grafana — Table visualization](https://grafana.com/docs/grafana/latest/panels-visualizations/visualizations/table/)
- [Grafana — Bar gauge visualization](https://grafana.com/docs/grafana/latest/panels-visualizations/visualizations/bar-gauge/)
- [Grafana — Heatmap visualization](https://grafana.com/docs/grafana/latest/panels-visualizations/visualizations/heatmap/)
- [Grafana — Logs visualization](https://grafana.com/docs/grafana/latest/panels-visualizations/visualizations/logs/)
- [Grafana — Tempo data source](https://grafana.com/docs/grafana/latest/datasources/tempo/)
- [Grafana — Standard options](https://grafana.com/docs/grafana/latest/panels-visualizations/configure-standard-options/)
- [Grafana — Thresholds](https://grafana.com/docs/grafana/latest/panels-visualizations/configure-thresholds/)
- [Grafana — Value mappings](https://grafana.com/docs/grafana/latest/panels-visualizations/configure-value-mappings/)
- [Grafana — Transform data](https://grafana.com/docs/grafana/latest/panels-visualizations/query-transform-data/transform-data/)
- [Grafana — Dashboard variables](https://grafana.com/docs/grafana/latest/dashboards/variables/)
- [Grafana — Alerting fundamentals](https://grafana.com/docs/grafana/latest/alerting/fundamentals/)
- [W3C — Web Content Accessibility Guidelines (WCAG) 2.2](https://www.w3.org/TR/WCAG22/)
- [W3C — Understanding Contrast (Minimum)](https://www.w3.org/WAI/WCAG22/Understanding/contrast-minimum.html)
- [W3C — Understanding Non-text Contrast](https://www.w3.org/WAI/WCAG22/Understanding/non-text-contrast.html)
- [W3C — Understanding Use of Color](https://www.w3.org/WAI/WCAG22/Understanding/use-of-color.html)

**Ghi chú:** Giao diện, tùy chọn visualization và liên kết tài liệu có thể thay đổi theo Grafana version. Trước khi làm việc trên dashboard production, hãy đối chiếu với phiên bản triển khai và quy trình review/provisioning của hệ thống.
