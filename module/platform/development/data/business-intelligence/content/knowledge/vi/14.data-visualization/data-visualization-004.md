# Thiết kế bản đồ và tránh diễn giải sai dữ liệu theo địa lý

Trong **Business Intelligence (BI)**, vị trí địa lý có thể giúp trả lời các câu hỏi rất thực tế: khu vực nào giao hàng trễ nhiều, nơi nào có tỷ lệ chuyển đổi thấp, doanh số tập trung ở đâu, hoặc vùng nào chưa được phục vụ? Tuy nhiên, **bản đồ là một biểu đồ có nhiều giả định**. Một vùng tô đậm có thể chỉ vì vùng đó đông dân, có nhiều đơn hàng hoặc diện tích lớn; một địa điểm có thể bị đặt sai do trùng tên; một tỷ lệ có thể có vẻ vượt trội dù mẫu số chỉ gồm vài giao dịch.

Thiết kế bản đồ tốt phải giữ nguyên những nguyên tắc của module `BUSINESS_INTELLIGENCE`: **chuẩn hóa chỉ số, xác định grain và mẫu số, mô hình hóa dữ liệu có khóa tin cậy, kiểm tra nguồn, chọn cách hiển thị theo câu hỏi kinh doanh**, rồi mới dựng biểu đồ bằng Excel, Power BI, Tableau hoặc Looker. Hình dạng trực quan chỉ có ích khi người xem hiểu **đang đo gì, ở đâu, khi nào và với độ tin cậy nào**.

Sau bài học, bạn có thể:

- Xác định câu hỏi nào nên dùng bản đồ và khi nào biểu đồ thanh/bảng phù hợp hơn.
- Phân biệt bản đồ tô vùng (*choropleth*), điểm/ký hiệu tỷ lệ, bản đồ dòng di chuyển và lớp thông tin địa điểm.
- Chuẩn bị mã vùng, tọa độ, ranh giới, mức chi tiết và thời điểm hiệu lực cho mô hình BI.
- Tránh so sánh sai do **giá trị tuyệt đối, mẫu số khác nhau, vùng có diện tích lớn, màu sắc hoặc dữ liệu không khớp địa lý**.
- Thiết kế chú giải, tooltip, bộ lọc, bảo vệ vị trí nhạy cảm và kiểm thử kết quả bản đồ trước khi phát hành.

## 1. Bắt đầu từ câu hỏi kinh doanh, chưa bắt đầu từ bản đồ

Hãy phân biệt những câu hỏi sau:

| Câu hỏi cần trả lời | Vị trí có phải trọng tâm? | Cách thể hiện ban đầu nên cân nhắc |
|---|---|---|
| Cửa hàng nào hụt mục tiêu nhiều nhất? | Không nhất thiết; cần **xếp hạng**. | Biểu đồ thanh sắp theo mức hụt; bản đồ chỉ là góc nhìn bổ trợ. |
| Đơn hàng giao trễ tập trung thành cụm ở khu vực nào? | Có; cần **quan hệ không gian**. | Bản đồ điểm/cụm điểm theo mức độ chi tiết được phép. |
| Tỷ lệ giao đúng hẹn khác nhau theo vùng phục vụ ra sao? | Có; cần **so sánh vùng**. | Bản đồ tô vùng theo tỷ lệ, kèm bảng có tử số/mẫu số. |
| Kênh web hay cửa hàng đóng góp doanh thu lớn nhất? | Chưa chắc; chủ yếu so kênh. | Biểu đồ thanh hoặc bảng. |
| Kho và các điểm giao liên quan như thế nào về hành trình? | Có; cần **kết nối/đường đi**. | Bản đồ tuyến hoặc dòng di chuyển, có chú giải đúng. |
| Tỷ lệ giao đúng hẹn tháng này tăng hay giảm qua từng ngày? | Thời gian là trọng tâm. | Biểu đồ đường; bản đồ nếu còn cần xem biến động ở đâu. |

**Nguyên tắc chọn:** dùng bản đồ khi khoảng cách, vị trí tương đối, ranh giới hoặc sự phân bố trong không gian thực sự giúp trả lời câu hỏi. Nếu người xem chỉ cần tìm **top 5 đơn vị có chênh lệch lớn nhất**, biểu đồ thanh thường dễ so sánh chính xác hơn một bản đồ.

Trước khi dựng bản đồ, ghi một phát biểu rõ ràng, chẳng hạn:

> “Trong các đơn hàng đã cam kết và có ngày hứa giao thuộc tháng 7/2026, tỷ lệ giao đúng hẹn ở từng **vùng giao hàng** là bao nhiêu; vùng nào có nhiều đơn không đúng hẹn nhất để ưu tiên cải thiện vận hành?”

Câu này chứa **hai chỉ số khác nhau**: *tỷ lệ giao đúng hẹn* và *số đơn không đúng hẹn*. Một bản đồ tô màu theo tỷ lệ không tự động trả lời câu hỏi thứ hai.

## 2. Hiểu loại dữ liệu địa lý trước khi trực quan hóa

Địa lý trong BI có thể được biểu diễn bằng **khóa**, **tọa độ** hoặc **hình học**, mỗi loại phục vụ mục đích khác nhau:

| Dữ liệu | Ví dụ | Dùng để làm gì? | Rủi ro thường gặp |
|---|---|---|---|
| **Mã khu vực** | `region_code = 'R03'` | Nối fact vào danh mục vùng và lớp ranh giới. | Mã bị tái sử dụng, trùng giữa nguồn hoặc thiếu phiên bản. |
| **Tên khu vực** | “Vùng C”, tên tỉnh/quận | Nhãn đọc được trên tooltip và bảng. | Tên trùng, đổi tên, dấu tiếng Việt khác nhau. |
| **Vĩ độ/kinh độ** | `latitude`, `longitude` | Đặt điểm cửa hàng, kho, địa chỉ được phép thể hiện. | Đảo thứ tự tọa độ; điểm `(0,0)` do thiếu dữ liệu. |
| **Đa giác (polygon)** | GeoJSON/geometry có ID vùng | Tô màu vùng, xác định điểm thuộc vùng. | Ranh giới sai phiên bản, đa giác lỗi hoặc chồng lấn. |
| **Đường (line)** | Tuyến vận chuyển hoặc kết nối kho–điểm giao | Vẽ hành trình và dòng luân chuyển. | Đường thẳng giữa hai điểm bị hiểu thành tuyến đường thực tế. |
| **Phân cấp địa lý** | Tỉnh → quận/huyện → cửa hàng | Drill-down và tổng hợp nhiều mức. | Quan hệ cha–con không đúng thời điểm hoặc đơn vị chồng lấn. |

**Khóa địa lý ổn định quan trọng hơn tên hiển thị.** Với dữ liệu Việt Nam, không nên dựa vào mỗi tên phường/quận/tỉnh để ghép dữ liệu: tên có thể trùng, viết tắt, thay đổi hoặc khác cấp hành chính. Nếu dùng thông tin địa giới hành chính, phải xác minh mã, cấp, bộ ranh giới và **thời điểm hiệu lực** theo nguồn dữ liệu chính thức mà dự án lựa chọn.

### 2.1. Địa lý nghiệp vụ khác địa lý hành chính

Một **vùng bán hàng** có thể gom nhiều địa bàn; một **vùng giao hàng** có thể cắt qua ranh giới hành chính; một cửa hàng có thể phục vụ khách ở nhiều vùng. Vì vậy cần phân biệt:

- **Nơi đặt cửa hàng** (*store location*): phù hợp để phân tích mạng lưới chi nhánh.
- **Nơi giao hàng** (*delivery destination*): phù hợp để đo tỷ lệ giao đúng hẹn theo vùng giao.
- **Nơi cư trú khách hàng** (*customer residence*): có thể thay đổi và thường nhạy cảm.
- **Vùng người phụ trách kinh doanh** (*territory*): có thể không trùng tỉnh/thành hoặc vùng giao.
- **Vùng phát sinh giao dịch** (*transaction location*): có thể là điểm thanh toán, thiết bị hoặc kênh, khác nơi sử dụng dịch vụ.

Khi báo cáo ghi “doanh số theo địa phương”, cần nêu **địa phương được xác định bằng trường nào**. Một đơn bán trên web từ cửa hàng A nhưng giao đến vùng C phải được gán đúng theo quy tắc KPI; không gán tùy ý lúc chuẩn bị bản đồ.

### 2.2. Tọa độ và hệ quy chiếu

Với các điểm trên Trái Đất, nguồn thường dùng tọa độ WGS 84, ví dụ hệ quy chiếu **EPSG:4326**. Nên đặt tên riêng `latitude` và `longitude`, kiểm tra miền giá trị **vĩ độ từ −90 đến 90**, **kinh độ từ −180 đến 180**. Nhiều định dạng GIS dùng thứ tự **kinh độ, vĩ độ** (`longitude, latitude`) trong khi giao diện nhập liệu có thể hiển thị ngược lại. Không suy luận từ thứ tự hai số mà thiếu quy định nguồn.

Nếu cần tính **khoảng cách, diện tích**, không nhân/chia trực tiếp số độ kinh vĩ như thể đó là mét. Hãy dùng phép tính địa lý thích hợp hoặc hệ chiếu phù hợp vùng nghiên cứu. Khi hiển thị bản đồ nền, kiểm tra phép biến đổi hệ quy chiếu từ lớp điểm sang lớp đa giác: một điểm hiển thị lệch vùng có thể là lỗi CRS chứ không phải lỗi nghiệp vụ.

## 3. Chọn đúng loại bản đồ và phép mã hóa

### 3.1. Bản đồ tô vùng (choropleth)

Bản đồ tô vùng dùng **màu bên trong đa giác** để mô tả một chỉ số theo vùng. Nó đặc biệt phù hợp với **tỷ lệ hoặc giá trị đã chuẩn hóa theo mẫu số có nghĩa**, ví dụ tỷ lệ giao đúng hẹn, tỷ lệ trả hàng, doanh số bình quân trên một cửa hàng đủ điều kiện.

Không nên mặc định tô màu theo **tổng số đơn/doanh thu** rồi diễn giải màu đậm là “vùng hiệu quả nhất”: các vùng có quy mô khách hàng, số cửa hàng hoặc diện tích khác nhau sẽ khó so sánh. Giá trị tuyệt đối đôi khi vẫn có mục đích riêng, nhưng người xem cần biết rõ **độ lớn tổng**, không đánh đồng với tỷ suất, mật độ hay hiệu quả.

**Ví dụ:** vùng có 2.000 đơn và 1.600 đơn đúng hẹn có tỷ lệ 80%; vùng có 100 đơn và 95 đơn đúng hẹn có tỷ lệ 95%. Chọn màu theo 95%–80% để so chất lượng dịch vụ, nhưng nếu mục tiêu là giảm **số đơn không đúng hẹn**, phải xem thêm 400 so với 5 đơn.

### 3.2. Bản đồ điểm hoặc ký hiệu có kích thước tỷ lệ

Với **vị trí kho, cửa hàng, điểm giao** hoặc **tổng số sự kiện**, bản đồ điểm/ký hiệu tỷ lệ thường phù hợp hơn. Có thể đặt vòng tròn tại tâm của mỗi vùng với **diện tích biểu tượng tỷ lệ theo giá trị**, ví dụ số đơn giao không đúng hẹn. Nếu muốn kích thước biểu tượng tương ứng giá trị, bán kính cần tỷ lệ với **căn bậc hai** của giá trị, bởi diện tích hình tròn tỷ lệ với bình phương bán kính; đừng lấy bán kính tỷ lệ trực tiếp với số đơn rồi vô tình phóng đại các vùng lớn.

Nếu các vòng tròn chồng lấp, cân nhắc độ trong suốt, phân cụm, chuyển mức zoom hoặc một biểu đồ thanh xếp hạng bên cạnh. Không đặt tâm vùng (*centroid*) lên bản đồ rồi để người xem tưởng đó là vị trí chính xác của mọi giao dịch.

### 3.3. Bản đồ mật độ và dòng di chuyển

**Heatmap điểm** giúp nhận biết nơi **mật độ điểm** cao khi có nhiều tọa độ đáng tin cậy, nhưng kết quả còn phụ thuộc độ rộng làm mượt (*bandwidth*), mức zoom và mật độ điểm được ghi nhận. Vùng sáng không tự chứng minh rủi ro cao hơn nếu vùng đó có nhiều giao dịch hơn. Để đo **tỷ lệ rủi ro**, phải có mẫu số/phơi nhiễm tương ứng.

**Flow map** biểu diễn quan hệ từ điểm xuất phát đến điểm đến và có thể dùng độ dày đường cho số chuyến/số hàng. Đường vẽ nối hai điểm **không phải tuyến đường đã di chuyển**, trừ khi đã có dữ liệu tuyến thực tế. Nếu có quá nhiều kết nối, chuyển sang lọc theo nhóm quan trọng hoặc bảng OD (*origin–destination*) sẽ dễ hiểu hơn.

### 3.4. Bảng chọn nhanh

| Nhiệm vụ | Biểu diễn ưu tiên | Cảnh báo thiết kế |
|---|---|---|
| So **tỷ lệ** giữa các vùng không chồng lấn | Choropleth theo phần trăm/giá trị chuẩn hóa | Hiển thị mẫu số và trạng thái dữ liệu. |
| So **tổng số giao dịch** theo vùng | Vòng tròn tỷ lệ diện tích, kèm thanh xếp hạng | Không dùng kích thước bán kính trực tiếp làm tỷ lệ. |
| Chỉ vị trí cửa hàng/kho | Ký hiệu điểm | Kiểm tra tọa độ và mức zoom; không hiển thị vị trí nhạy cảm quá chính xác. |
| Phân tích phân bố điểm giao | Điểm/cụm điểm/heatmap | Phân biệt mật độ điểm với tỷ lệ thất bại. |
| Phân tích luồng xuất–nhập | Đường kết nối hoặc sơ đồ OD | Tránh hiểu đường thẳng là tuyến đường. |
| Tìm vùng có KPI xấu nhất | Thanh xếp hạng cạnh bản đồ | Bản đồ có thể làm vùng nhỏ khó thấy. |
| Xem xu hướng qua các tháng | Đường theo thời gian + chọn vùng trên bản đồ | Giữ thang màu nhất quán khi so qua kỳ. |

## 4. Lựa chọn màu, chú giải, thang đo và nhãn

Một bản đồ đúng dữ liệu vẫn có thể làm người xem hiểu sai vì cách mã hóa:

- **Thang màu tuần tự (sequential):** dùng khi giá trị tăng/giảm theo một hướng, chẳng hạn tỷ lệ từ 0% đến 100%. Chọn sắc độ dễ phân biệt; màu nhạt/đậm có ý nghĩa được ghi rõ.
- **Thang màu phân kỳ (diverging):** dùng cho **chênh lệch so mục tiêu** có mốc trung tâm 0. Ví dụ `−10 điểm phần trăm → 0 → +5 điểm phần trăm`; mốc 0 phải có vị trí đúng, tránh tự đặt tâm ở trung bình nếu đang muốn biểu diễn chênh mục tiêu.
- **Màu phân loại (categorical):** dùng để phân biệt trạng thái như `COMPLETE`, `PENDING`, `UNMAPPED`; không thể hiện quan hệ nhiều–ít bằng một dãy màu tùy ý.
- **Màu cho dữ liệu thiếu:** dùng ký hiệu/mẫu tô/nhãn riêng cho `N/A`, `UNKNOWN`, `PENDING`. Không tô màu như **0%** hoặc vùng không đạt.
- **Thang tuyệt đối và thang tự co:** nếu so bản đồ nhiều tháng hoặc nhiều vùng, dùng **cùng thang màu** để một sắc độ mang cùng giá trị. Tự điều chỉnh thang theo từng tháng có thể làm biến động trông lớn hoặc nhỏ giả tạo.

**Chú giải phải trả lời:** màu đang đo **phần trăm, số đơn, đồng, điểm phần trăm hay đơn/km²**? Bao gồm khoảng nào? Có mốc mục tiêu không? Dữ liệu thiếu được thể hiện thế nào? Khi dùng lớp màu và lớp vòng tròn cùng lúc, cần chú giải **riêng** cho tỷ lệ và tổng lượng.

### 4.1. Các lựa chọn thang cần ghi rõ

Với tỷ lệ giao đúng hẹn, có thể dùng thang cố định **0%–100%** để bảo toàn ý nghĩa giữa các kỳ; nhưng khi dữ liệu thực nằm trong khoảng hẹp, khác biệt nhỏ sẽ khó thấy. Có thể bổ sung bảng xếp hạng hoặc bảng chênh mục tiêu, hoặc dùng thang màu **80%–100%** có nhãn giới hạn rõ ràng nếu bài toán cần nhấn các mức gần nhau. Không giấu điểm bắt đầu thang, không dùng màu ấn tượng để tạo cảm giác chênh lệch mạnh.

Với tỷ lệ mục tiêu **90%**, một cách hiển thị tốt là bản đồ tô màu theo tỷ lệ thực hiện và thanh/bảng bên cạnh ghi **chênh lệch so 90% bằng điểm phần trăm (pp)**. Nếu tô bản đồ theo chênh lệch, dùng thang phân kỳ có mốc **0 pp**.

**Độ lớn vùng trên màn hình không phải độ lớn KPI.** Bản đồ theo diện tích địa lý thường làm vùng rộng, ít người trông quan trọng hơn vùng nhỏ, đông giao dịch. Luôn cung cấp bảng hoặc biểu đồ thanh để so sánh chính xác, nhất là khi có vùng nhỏ khó nhấp hoặc bị che.

## 5. Ví dụ xuyên suốt: tỷ lệ giao đúng hẹn của bốn vùng

Toàn bộ dữ liệu ở đây là **giả định phục vụ học tập**. Bốn vùng A, B, C, D là **vùng vận hành mô phỏng**, không ám chỉ tỉnh/thành có thật và không cung cấp ranh giới thực. Khi thực hành trên công cụ bản đồ, người học cần một bộ **polygon có mã vùng phù hợp**; không được tự gán hình học ngẫu nhiên rồi gọi đó là địa giới chính thức.

### 5.1. Định nghĩa KPI trước khi đặt lên bản đồ

| Thuộc tính | Quy ước trong ví dụ |
|---|---|
| Câu hỏi | Vùng nào có tỷ lệ giao đúng hẹn thấp và vùng nào có nhiều đơn không đúng hẹn? |
| Grain | Một dòng/`order_id` đã chuẩn hóa trong snapshot đơn hàng. |
| Kỳ | Đơn có **ngày hứa giao** thuộc `[01/07/2026, 01/08/2026)` theo `Asia/Ho_Chi_Minh`. |
| Đủ điều kiện | Đơn đã chốt cam kết và thuộc quy trình giao hàng, không phải đơn test/gian lận đã xác nhận. |
| Tử số | Đơn đủ điều kiện có ngày giao thành công **không sau** ngày hứa giao. |
| Mẫu số | **Tất cả** đơn đủ điều kiện; đơn chưa giao, giao trễ hoặc hủy sau khi chốt vẫn ở mẫu số. |
| Không đúng hẹn | `eligible_orders − on_time_orders`; gồm cả chưa giao theo định nghĩa, không đồng nhất với “đã giao trễ”. |
| Gán vùng | Vùng giao hàng **được chốt khi xác nhận cam kết**; khóa `region_key` gắn với phiên bản ranh giới đã chọn. |
| Chốt dữ liệu | `as_of = 03/08/2026 00:00 +07`; cùng phiên bản snapshot cho tất cả vùng. |
| Mục tiêu | Tỷ lệ giao đúng hẹn **90%** ở mỗi vùng; đây là mục tiêu giả định. |
| Đơn vị báo cáo | Đơn hàng, %, và **điểm phần trăm (pp)** cho chênh lệch mục tiêu. |

### 5.2. Bảng dữ liệu tổng hợp

| Vùng | Đơn đủ điều kiện | Đơn đúng hẹn | Đơn không đúng hẹn | Tỷ lệ đúng hẹn | Chênh so mục tiêu 90% |
|---|---:|---:|---:|---:|---:|
| A | 900 | 810 | 90 | 90,00% | 0 pp |
| B | 100 | 95 | 5 | **95,00%** | +5 pp |
| C | **2.000** | 1.600 | **400** | **80,00%** | −10 pp |
| D | 500 | 400 | 100 | 80,00% | −10 pp |
| **Tổng** | **3.500** | **2.905** | **595** | **83,00%** | **−7 pp** |

Tổng tỷ lệ đúng hẹn là:

\[
\frac{810+95+1600+400}{900+100+2000+500}\times100\%=\frac{2905}{3500}\times100\%=83\%.
\]

**Không tính trung bình đơn giản các tỷ lệ vùng:** `(90% + 95% + 80% + 80%) / 4 = 86,25%`, **khác** tỷ lệ thật **83,00%**. Mỗi vùng có số đơn khác nhau; phải **cộng tử số và mẫu số rồi mới chia**. Cũng không cộng 4 tỷ lệ để kết luận hiệu quả toàn mạng lưới.

### 5.3. Hai cách xem cho hai quyết định khác nhau

**Câu hỏi 1 — Vùng nào đạt chất lượng thấp?** Tô **đa giác** theo tỷ lệ đúng hẹn. B có mức **95%** cao nhất; C và D đều **80%**, thấp hơn mục tiêu 10 pp. Nhưng B chỉ có **100 đơn đủ điều kiện**, vì vậy không nên kết luận B vận hành “tốt nhất một cách chắc chắn” nếu chưa đánh giá độ biến động và độ đầy đủ dữ liệu.

**Câu hỏi 2 — Giảm số đơn không đúng hẹn ở đâu tạo tác động lớn?** Xem **số đơn không đúng hẹn** hoặc biểu đồ thanh xếp hạng: C có **400/595**, tương đương khoảng **67,23% tổng số đơn không đúng hẹn**; D có 100; A có 90; B chỉ có 5. Nếu năng lực cải thiện tương đương và không có ràng buộc khác, **C là nơi đáng kiểm tra trước về quy mô vấn đề**, nhưng vẫn cần phân tích nguyên nhân và chi phí xử lý.

Hai góc nhìn có thể đứng cạnh nhau:

```text
┌────────────────────────────────┬─────────────────────────────────┐
│ BẢN ĐỒ VÙNG                    │ XẾP HẠNG SỐ ĐƠN KHÔNG ĐÚNG HẸN  │
│ Màu: tỷ lệ đúng hẹn (%)        │ C  400                           │
│ A 90%   B 95%                 │ D  100                           │
│ C 80%   D 80%                 │ A   90                           │
│ [Dùng polygon đã xác minh]     │ B    5                           │
├────────────────────────────────┴─────────────────────────────────┤
│ Tổng mạng lưới: 2.905 / 3.500 = 83,00% (mục tiêu 90%; −7 pp)     │
│ Tooltip: mã vùng, kỳ, tử số, mẫu số, tỷ lệ, không đúng hẹn, as-of │
└──────────────────────────────────────────────────────────────────┘
```

Sơ đồ chữ **không phải bản đồ địa lý thật**; nó mô tả nội dung giao diện. Người học cần gắn các tỷ lệ vào ranh giới thực của vùng đã được kiểm tra, đồng thời giữ biểu đồ thanh cho việc xếp hạng chính xác.

### 5.4. Mẫu số nhỏ và mức độ chắc chắn

Vùng B có tỷ lệ cao hơn A 5 pp nhưng chỉ **100 đơn**, trong khi A có **900 đơn**. Một vài đơn thay đổi trạng thái có thể làm tỷ lệ B thay đổi đáng kể: nếu thêm **5 đơn không đúng hẹn** vào mẫu số của B (không đổi 95 đơn đúng hẹn), tỷ lệ trở thành `95/105 ≈ 90,48%`. Đây là **minh họa về độ nhạy theo mẫu số**, không phải tính toán khoảng tin cậy thống kê.

Dashboard nên cho biết **n = 100** của B, mức độ đầy đủ nguồn và chính sách công bố nhóm có ít quan sát. Có thể dùng ngưỡng mẫu số tối thiểu để gắn cảnh báo “mẫu nhỏ”, nhưng **ngưỡng phải do chủ sở hữu chỉ số phê duyệt**; không có một ngưỡng đúng cho mọi KPI. Nếu dùng khoảng tin cậy hoặc phân tích thống kê, phải công bố giả định và cách tính.

## 6. Mô hình dữ liệu giúp bản đồ tính đúng

Một sơ đồ sao phù hợp cho ví dụ có bảng fact ở grain **một đơn**, bảng chiều thời gian và bảng chiều vùng. Lớp hình học nên liên kết bằng khóa ổn định với phiên bản ranh giới đã chọn:

```mermaid
erDiagram
    DIM_DATE ||--o{ FACT_DELIVERY : "promised_date_key"
    DIM_REGION ||--o{ FACT_DELIVERY : "region_key"
    DIM_REGION ||--o{ MAP_REGION_GEOMETRY : "region_code + version"
    DIM_DATE {
        int date_key PK
        date calendar_date
        int calendar_year
        int month_number
    }
    DIM_REGION {
        bigint region_key PK
        string region_code
        string region_name
        string boundary_version
    }
    FACT_DELIVERY {
        string order_id PK
        int promised_date_key FK
        bigint region_key FK
        boolean metric_eligible_flag
        boolean on_time_flag
    }
    MAP_REGION_GEOMETRY {
        string region_code
        string boundary_version
        string polygon_ref
    }
```

Trong mô hình thật, quan hệ **`DIM_REGION` → `MAP_REGION_GEOMETRY`** phải được thiết kế theo khóa/phiên bản **duy nhất**; ký hiệu Mermaid thể hiện ý tưởng liên kết logic, không có nghĩa được phép nhân một vùng thành nhiều đa giác rồi nhân doanh số. Một vùng có thể có nhiều mảnh rời trong hình học (*multipolygon*) nhưng chỉ là **một đối tượng vùng BI** theo `region_key` khi tính KPI.

### 6.1. Quy tắc ghép vùng

1. **Chọn grain địa lý:** một đơn được gán vào **một vùng giao hàng** theo định nghĩa. Nếu một đơn có nhiều điểm giao, phải chuyển grain sang *lượt giao* hoặc quy định phân bổ; không nhân đơn khi nối đa giác.
2. **Dùng khóa ổn định:** `region_key`/`region_code` kèm `boundary_version` khi cần; tránh nối theo tên có thể trùng hoặc đổi.
3. **Giữ lịch sử:** nếu ranh giới vùng được chia/gộp, các giao dịch cũ giữ vùng tại thời điểm nào? Cần chính sách *as-was* (địa lý tại lúc xảy ra) hoặc *as-is* (quy về địa lý hiện tại), không trộn hai cách trong cùng chuỗi thời gian.
4. **Đối soát phép nối:** một fact khớp **đúng một** vùng đủ điều kiện; vùng không có giao dịch vẫn có thể xuất hiện trên bản đồ với mẫu số 0 và tỷ lệ `N/A`.
5. **Giữ dòng chưa khớp:** mã vùng thiếu, không hợp lệ hoặc điểm ngoài mọi polygon phải đưa vào **nhóm chưa gán địa lý** và bảng chất lượng dữ liệu; không xóa âm thầm.
6. **Quản trị hình học:** polygon có nguồn, phiên bản, CRS, ngày hiệu lực, khóa vùng và kiểm tra lỗi hình học/chồng lấn theo quy tắc nghiệp vụ.

**Đặc biệt:** nếu một hệ thống vận hành phân vùng theo **vùng quản lý**, nhưng lớp bản đồ lại theo **tỉnh hành chính**, không thể nối nhãn giống nhau hay dùng tọa độ tâm để suy đoán tỷ lệ theo tỉnh. Cần bảng ánh xạ hợp lệ hoặc dữ liệu gốc đủ chi tiết để phân bổ theo quy tắc được phê duyệt; phép phân bổ suy diễn phải được gắn nhãn.

## 7. Tính dữ liệu bản đồ bằng SQL có đối soát

Giả định một warehouse PostgreSQL có:

- `reporting.fact_delivery`: **một dòng cho mỗi `order_id`** trong snapshot đã chọn, với `region_key`, `promised_date_local`, `metric_eligible_flag`, `on_time_flag` và `snapshot_id`.
- `reporting.dim_region`: danh mục vùng với `region_key` duy nhất cho mỗi phiên bản ranh giới, `region_code`, `region_name`, `boundary_version`.
- Biến `:snapshot_id` và `:boundary_version` được cấp từ phiên bản báo cáo đã chốt, **không lấy tùy ý từ người xem**; bộ lọc kỳ theo **ngày hứa giao** của KPI.

Truy vấn dưới đây tạo một dòng/vùng, giữ cả vùng **không có đơn đủ điều kiện** nhưng trả `NULL` cho tỷ lệ khi mẫu số bằng 0:

```sql
-- PostgreSQL: :snapshot_id và :boundary_version là tham số đã xác nhận.
WITH eligible AS (
    SELECT
        f.order_id,
        f.region_key,
        CASE WHEN f.on_time_flag IS TRUE THEN 1 ELSE 0 END AS on_time
    FROM reporting.fact_delivery AS f
    WHERE f.snapshot_id = :snapshot_id
      AND f.metric_eligible_flag IS TRUE
      AND f.promised_date_local >= DATE '2026-07-01'
      AND f.promised_date_local <  DATE '2026-08-01'
),
per_region AS (
    SELECT
        region_key,
        COUNT(*) AS eligible_orders,
        SUM(on_time) AS on_time_orders
    FROM eligible
    GROUP BY region_key
)
SELECT
    r.region_code,
    r.region_name,
    COALESCE(p.eligible_orders, 0) AS eligible_orders,
    COALESCE(p.on_time_orders, 0) AS on_time_orders,
    COALESCE(p.eligible_orders - p.on_time_orders, 0) AS not_on_time_orders,
    ROUND(
        100.0 * p.on_time_orders / NULLIF(p.eligible_orders, 0), 2
    ) AS on_time_rate_pct
FROM reporting.dim_region AS r
LEFT JOIN per_region AS p ON r.region_key = p.region_key
WHERE r.boundary_version = :boundary_version
ORDER BY r.region_code;
```

Với **bộ bốn vùng** ở mục 5, truy vấn phải cho `eligible_orders = 3.500`, `on_time_orders = 2.905`, `not_on_time_orders = 595` khi cộng bốn dòng; tỷ lệ tổng phải tính lại `2.905/3.500 = 83%`, **không lấy trung bình cột `on_time_rate_pct`**.

**Lưu ý đối soát:** truy vấn chủ động bắt đầu từ `dim_region` để vẫn hiển thị vùng chưa có đơn, nên một dòng fact có `region_key` **không khớp** có thể **không xuất hiện** trong kết quả. Trước khi công bố, phải có bước kiểm tra số đơn đủ điều kiện **không khớp danh mục vùng/phiên bản**, bao gồm `region_key IS NULL`; nếu có, đưa vào nhóm `UNMAPPED` có số lượng và lý do hoặc chặn công bố theo chính sách. Đồng thời xác minh `region_key` trong `dim_region` là duy nhất tại phiên bản được chọn, không để `LEFT JOIN` nhân số liệu.

Không đặt `COALESCE(on_time_rate_pct, 0)` để tô vùng không có đơn thành **0%**, vì mẫu số 0 có nghĩa **chưa có cơ sở tính tỷ lệ**. Trên bản đồ, vùng đó phải có trạng thái riêng như **“Không có đơn đủ điều kiện”**, khác với **“0% đơn đúng hẹn trong N đơn đã đo”**.

## 8. Đưa mô hình vào Excel, Power BI, Tableau và Looker

### 8.1. Excel

Excel phù hợp để **đối soát dữ liệu bản đồ** bằng PivotTable và bảng xếp hạng trước khi đưa vào visual. Tạo một bảng chuẩn với `region_code`, `eligible_orders`, `on_time_orders`, `not_on_time_orders`, `on_time_rate`, `boundary_version`, `as_of`. Với một bảng tên `MapRegions`, có thể tính tỷ lệ mỗi dòng bằng công thức:

```excel
=IF([@eligible_orders]=0,"N/A",[@on_time_orders]/[@eligible_orders])
```

Trong bảng tổng, phải dùng `=SUM(MapRegions[on_time_orders])/SUM(MapRegions[eligible_orders])` khi tổng mẫu số > 0; không dùng `AVERAGE(MapRegions[on_time_rate])` làm tỷ lệ chung. Nếu công cụ bản đồ của phiên bản Excel hiện dùng không hỗ trợ mã vùng nghiệp vụ tùy chỉnh, nên xuất bản dữ liệu với **GeoJSON/shape từ nền tảng bản đồ phù hợp** hoặc dùng bảng/biểu đồ thanh thay vì ép tên vùng mô phỏng thành địa danh thật.

### 8.2. Power BI

Trong mô hình sao, `DimRegion` (khóa duy nhất) lọc `FactDelivery` qua quan hệ một-nhiều; `DimDate` liên kết theo **ngày hứa giao** của KPI. Nếu fact có một dòng/đơn và `order_id` duy nhất trong snapshot được chọn, có thể định nghĩa:

```dax
Eligible Orders =
CALCULATE(
    DISTINCTCOUNT('FactDelivery'[order_id]),
    'FactDelivery'[metric_eligible_flag] = TRUE()
)

On-Time Orders =
CALCULATE(
    DISTINCTCOUNT('FactDelivery'[order_id]),
    'FactDelivery'[metric_eligible_flag] = TRUE(),
    'FactDelivery'[on_time_flag] = TRUE()
)

Not-On-Time Orders = [Eligible Orders] - [On-Time Orders]
On-Time Rate = DIVIDE([On-Time Orders], [Eligible Orders])
```

Đặt định dạng `On-Time Rate` là %, không tự nhân 100 trong measure nếu định dạng đã là phần trăm. Để dựng bản đồ vùng nghiệp vụ, dùng lớp ranh giới/visual được nền tảng hỗ trợ với **khóa mã vùng và phiên bản geometry khớp mô hình**; tránh để dịch vụ tự geocode các nhãn `A`, `B`, `C`, `D` thành địa danh khác. Phải kiểm thử filter context, RLS theo vùng, tooltip có tử số/mẫu số và trạng thái `BLANK()` khi mẫu số 0.

### 8.3. Tableau và Looker

Trong Tableau, gắn dữ liệu chỉ số vào **lớp không gian** bằng khóa vùng; với mã vùng nghiệp vụ, có thể cần geometry từ nguồn được quản trị thay vì vai trò địa lý suy đoán qua tên. Kiểm tra mức chi tiết: một polygon có nhiều mảnh không được làm tăng số đơn khi tổng hợp. Tooltip nêu chỉ số, mẫu số, phiên bản ranh giới và kỳ báo cáo.

Trong Looker, khai báo dimension `region_code` và các measure tổng `eligible_orders`, `on_time_orders`, rồi định nghĩa tỷ lệ từ **tổng tử số chia tổng mẫu số** trong tầng semantic phù hợp. Visual bản đồ sử dụng mã địa lý hoặc lớp geometry đã được xác thực; kiểm thử khả năng hiển thị của vùng nhỏ và quyền truy cập theo tenant/vùng.

Với mọi công cụ, không viết một công thức tỷ lệ khác nhau ở từng trang. Dữ liệu nguồn, semantic layer, bản đồ và biểu đồ thanh phải dùng **cùng định nghĩa KPI, cùng `as_of`, cùng quyền xem và cùng khóa vùng**.

## 9. Những sai lệch diễn giải phổ biến trên bản đồ

| Sai lệch | Tình huống | Cách phòng tránh |
|---|---|---|
| **Tuyệt đối thay cho tỷ lệ** | Vùng C có 400 đơn không đúng hẹn nên bị gọi là có tỷ lệ tệ nhất, dù D cũng 80%. | Tách **số lượng** và **tỷ lệ**; công bố mẫu số. |
| **Trung bình các tỷ lệ vùng** | `(90+95+80+80)/4 = 86,25%` được gọi là tỷ lệ toàn hệ thống. | Tính `SUM(on_time)/SUM(eligible) = 83%`. |
| **Hiệu ứng diện tích** | Vùng rộng chiếm nhiều mực màu nên trông quan trọng hơn vùng nhỏ. | Có biểu đồ thanh và nhãn; không suy quy mô giao dịch từ diện tích. |
| **Màu tự co qua các tháng** | Tháng nào cũng có vùng đậm nhất dù tỷ lệ thực cải thiện đồng đều. | Giữ thang màu cố định khi so thời gian hoặc ghi rõ phạm vi thang. |
| **Sai địa chỉ/tọa độ** | Hai nơi trùng tên hoặc đảo `lat/lon` làm điểm rơi sai. | Nối theo khóa và kiểm tra geocoding/CRS, điểm bất thường. |
| **Lệch phiên bản ranh giới** | Vùng A được chia thành hai vùng mới, dashboard so hai tháng như thể phân vùng không đổi. | Chọn một phiên bản ranh giới để tái phân bổ theo chính sách hoặc ghi rõ thay đổi. |
| **Điểm tâm thay cho địa điểm thật** | Tâm vùng được trình bày như địa chỉ phát sinh giao dịch. | Chú thích “điểm đại diện vùng”; dùng vị trí thực khi được phép. |
| **Thiếu dữ liệu thành 0** | Vùng không có dữ liệu bị tô cùng màu với 0% đúng hẹn. | Phân biệt `N/A`, `PENDING` và số 0 đã xác minh. |
| **Nhân fact khi spatial join** | Một điểm nằm trong hai polygon chồng nhau, bị cộng hai lần. | Thiết lập quy tắc biên, vùng độc quyền hoặc xử lý trường hợp chồng lấn trước tổng hợp. |
| **Suy nguyên nhân từ không gian** | Hai vùng gần nhau cùng giảm KPI nên kết luận do thời tiết. | Coi đây là **giả thuyết**; cần dữ liệu thời tiết và phân tích kiểm chứng. |
| **Suy luận về cá nhân từ vùng** | Vùng có tỷ lệ không đúng hẹn cao bị gán cho mọi khách tại vùng đó. | Tránh *ngụy biện sinh thái*; kết quả cấp vùng không mô tả mọi cá nhân. |
| **Bỏ qua mẫu số nhỏ** | Vùng B 95% được gọi chắc chắn là tốt hơn A 90%. | Hiển thị `n`, mức độ bao phủ và bất định nếu phù hợp. |
| **Lộ vị trí riêng tư** | Điểm giao/nhà khách được hiển thị hoặc xuất với tọa độ chính xác. | Tổng hợp theo cấp đủ an toàn và phân quyền điểm dữ liệu. |

### 9.1. Ngụy biện sinh thái và MAUP

**Ngụy biện sinh thái (ecological fallacy)** xảy ra khi suy từ số liệu **cấp vùng** sang hành vi của **từng cá nhân/đơn**. Ví dụ C có tỷ lệ giao đúng hẹn 80% không có nghĩa mọi địa chỉ tại C đều có xác suất đúng hẹn 80% như nhau. KPI có thể khác đáng kể giữa các tuyến, loại hàng hay nhóm khách.

**Vấn đề đơn vị không gian có thể thay đổi (MAUP — modifiable areal unit problem)** là hiện tượng kết quả so sánh/quan hệ thống kê phụ thuộc cách **chia và gom vùng**. Một cụm điểm giao trễ có thể nổi bật ở cấp phường nhưng bị che khi gộp lên cấp vùng lớn; ngược lại, tỷ lệ vùng nhỏ có thể rất biến động. Nếu so kết quả ở các cấp địa lý khác nhau, cần nêu rõ cấp và không coi việc gộp vùng là một phép biến đổi trung tính.

### 9.2. Bản đồ không chứng minh quan hệ nhân quả

Khi thấy khu vực gần kho có tỷ lệ giao đúng hẹn cao hơn, đừng vội kết luận **kho gần làm giảm giao trễ**. Các vùng có thể khác về mật độ đơn, loại hàng, giờ cam kết, mạng lưới giao, điều kiện đường sá và nhiều biến khác. Bản đồ giúp **phát hiện mô hình cần điều tra**, không thay thế phép kiểm chứng nguyên nhân.

## 10. Dữ liệu thiếu, bất định và quyền riêng tư

### 10.1. Tách các trạng thái dữ liệu

Trên bản đồ, ít nhất cần phân biệt:

| Trạng thái | Ý nghĩa | Cách thể hiện gợi ý |
|---|---|---|
| `VALID` | Tử số/mẫu số đủ điều kiện; mẫu số > 0. | Tô màu theo tỷ lệ và hiển thị số lượng. |
| `ZERO_DENOMINATOR` | Vùng hợp lệ nhưng không có đơn thuộc mẫu số. | “Không áp dụng/N/A”; không tô màu 0%. |
| `PENDING` | Dữ liệu của vùng chưa tải đủ tại as-of. | Ký hiệu riêng, thông báo chưa hoàn tất. |
| `UNMAPPED` | Có giao dịch nhưng chưa gán được khóa/geometry. | Bảng chất lượng riêng với số dòng bị ảnh hưởng. |
| `INVALID` | Dữ liệu sai khóa, tọa độ, đơn vị hoặc quy tắc nghiệp vụ. | Chặn hoặc cách ly theo chính sách; không tự đổi thành 0. |
| `SUPPRESSED` | Đã ẩn có chủ đích theo chính sách bảo mật/mẫu nhỏ. | “Dữ liệu được giới hạn”, không hiển thị giá trị hay vị trí nhạy cảm. |

Không đưa mọi trạng thái vào cùng một màu xám mà thiếu nhãn nếu người xem cần phân biệt lỗi tải, không có mẫu số và dữ liệu bị giới hạn. Một thẻ tổng có thể hiển thị **“X vùng đã đủ dữ liệu / Y vùng cần có”** cùng số đơn chưa định vị được.

### 10.2. Bảo vệ địa điểm cá nhân

Tọa độ chính xác của nhà khách hàng, nơi làm việc hoặc điểm giao có thể là dữ liệu nhạy cảm. Ngay cả khi không hiển thị tên khách, vị trí chính xác kết hợp thời gian vẫn có thể giúp nhận diện một cá nhân. Nên xác định **mục đích và quyền truy cập**, sau đó áp dụng mức chi tiết nhỏ nhất thực sự cần thiết: tổng hợp theo vùng, làm tròn hoặc giảm độ chính xác, chỉ dùng các cụm đủ số quan sát theo chính sách và giới hạn quyền tải dữ liệu điểm.

Không có **một ngưỡng số quan sát** hoặc kích thước ô lưới nào bảo đảm an toàn cho mọi ngữ cảnh. Với nhóm ít đơn, cần đánh giá nguy cơ nhận diện và các truy vấn chênh lệch có thể suy ra dữ liệu đã ẩn. Đặc biệt, một map ẩn tooltip nhưng cho xuất CSV toàn bộ tọa độ vẫn là rò rỉ dữ liệu.

## 11. Tổ chức tương tác để người xem kiểm chứng được kết quả

Một dashboard bản đồ BI có thể tổ chức theo luồng **tổng quan → vùng bất thường → phân rã → nguyên nhân cần kiểm tra**, thay vì chỉ cho phóng to/thu nhỏ:

1. **Tiêu đề có bối cảnh:** “Tỷ lệ giao đúng hẹn theo vùng giao hàng — 07/2026 — dữ liệu chốt 03/08/2026”.
2. **Thẻ KPI toàn hệ thống:** `2.905/3.500 = 83,00%`, mục tiêu `90%`, chênh `−7 pp`, số đơn không đúng hẹn `595`.
3. **Bản đồ tô vùng:** dùng thang màu và polygon đúng phiên bản; có chú giải % và trạng thái dữ liệu thiếu.
4. **Biểu đồ thanh phụ trợ:** xếp hạng **số đơn không đúng hẹn**; giúp vùng nhỏ không bị bỏ qua chỉ vì diện tích.
5. **Tooltip có kiểm chứng:** mã vùng, tên, kỳ, tử số, mẫu số, tỷ lệ, số đơn không đúng hẹn, mục tiêu, mốc dữ liệu, nguồn.
6. **Bộ lọc:** kỳ, cấp vùng, kênh hoặc loại đơn hợp lệ; lọc phải áp **cả tử số và mẫu số** của KPI.
7. **Drill-through:** chọn vùng C để xem tuyến, thời gian, đơn hàng theo **quyền truy cập**; khi không có dữ liệu ở cấp sâu hơn, ghi rõ giới hạn.
8. **Đặt lại và truy xuất:** có nút đặt lại, xem định nghĩa chỉ số và bảng dữ liệu tổng hợp có thể đối soát.

**Kiểm tra tương tác:** nếu người dùng lọc chỉ các đơn đã giao trước khi tính tỷ lệ, mẫu số sẽ không còn các đơn chưa giao và tỷ lệ có thể tăng giả. Bộ lọc phân tích phải không âm thầm **thay đổi định nghĩa KPI**. Nếu cần đo “tỷ lệ đúng hẹn trong các đơn đã giao”, hãy đặt tên **chỉ số khác**, định nghĩa mẫu số khác và công bố rõ.

### 11.1. Khả năng tiếp cận và sử dụng trên nhiều màn hình

- Không chỉ dùng đỏ–xanh để báo đạt/không đạt; kèm **nhãn %, dấu chênh và biểu đồ/bảng** cho người khó phân biệt màu.
- Vùng nhỏ phải có cách tìm bằng danh sách, ô tìm kiếm hoặc bảng xếp hạng; người không dùng chuột vẫn cần chọn được vùng.
- Giữ **đơn vị, chú giải và mốc as-of** khi xuất ảnh, PDF hoặc in trang, vì tương tác và tooltip có thể biến mất.
- Trên màn hình nhỏ, ưu tiên **KPI → bản đồ → xếp hạng → chi tiết**, tránh đặt chú giải che đa giác hoặc yêu cầu thao tác phức tạp để đọc số chính.
- Nếu bản đồ nền có nhãn, dùng độ tương phản phù hợp để lớp dữ liệu vẫn được đọc rõ; không để bản đồ nền lấn át KPI.

## 12. Kiểm tra chất lượng trước khi công bố bản đồ

| Kiểm tra | Cách thực hiện | Kỳ vọng với ví dụ |
|---|---|---|
| **Grain** | Mỗi `order_id` hợp lệ xuất hiện đúng một lần trong fact snapshot. | Không đếm trùng 3.500 đơn. |
| **Mẫu số/tử số** | `on_time_orders <= eligible_orders`; cả hai cùng kỳ, vùng, điều kiện lọc. | Tổng `2.905/3.500 = 83,00%`. |
| **Đối soát lượng không đạt** | `eligible − on_time`. | Tổng **595**, vùng C **400**. |
| **Tính duy nhất khóa vùng** | Kiểm tra một `region_key`/mã/phiên bản tương ứng đúng một vùng logic. | Không nhân doanh số qua join. |
| **Khớp hình học** | Mọi mã vùng được dùng có polygon hợp lệ, đúng phiên bản và CRS. | Cả A/B/C/D ghép đúng lớp bản đồ mô phỏng được cung cấp. |
| **Dòng chưa gán vùng** | Đếm `UNMAPPED`, điểm nằm ngoài polygon hoặc vùng không còn hiệu lực. | **0** trong bộ dữ liệu đã chuẩn hóa minh họa; nếu khác phải báo rõ. |
| **Không có mẫu số** | Kiểm tra hành vi của vùng không có đơn. | Tỷ lệ `N/A`, không là 0%. |
| **Cùng thang màu** | So cùng tỷ lệ qua hai kỳ hoặc các vùng được chọn. | 80% luôn tương ứng sắc độ theo chú giải đã công bố. |
| **Mẫu số nhỏ** | Xem số lượng ở tooltip và cảnh báo được duyệt. | Vùng B có **n = 100**. |
| **Đúng vị trí** | Kiểm tra mẫu điểm/ranh giới, `lat/lon`, bbox và hệ quy chiếu. | Không xuất hiện điểm nằm ngoài vùng bất hợp lý. |
| **Quyền truy cập** | Thử người dùng có quyền một vùng, nhiều vùng, không quyền; thử export. | Không lộ fact hoặc tọa độ ngoài quyền. |
| **Bộ lọc và drill** | So kết quả bản đồ với bảng sau mỗi thao tác. | Tổng đúng ở phạm vi đã lọc; không tự đổi mẫu số. |
| **Ngày và phiên bản** | Xác minh kỳ theo ngày hứa giao, `as_of` và phiên bản ranh giới. | Không trộn dữ liệu 02/08 với ranh giới khác mà không công bố. |

**Quy tắc đối soát xuyên lớp:** số liệu bảng theo vùng, biểu đồ thanh, tooltip bản đồ và thẻ KPI tổng phải truy về **cùng một bộ giao dịch hợp lệ**. Nếu màu bản đồ dựa trên một bảng vùng tổng hợp nhưng thẻ KPI lấy fact mới hơn, kết quả có thể khác dù mỗi biểu đồ tự tính đúng.

## 13. Bài tập thực hành

Dùng **duy nhất dữ liệu giả định bốn vùng** ở mục 5 và mục tiêu đúng hẹn 90%. Phần câu hỏi tách khỏi đáp án để tự luyện tập.

1. Nếu câu hỏi là “Vùng nào có **tỷ lệ đúng hẹn thấp**?”, hãy chọn bản đồ gì, đo trường nào và cần ghi gì trong chú giải?
2. Nếu câu hỏi là “Ưu tiên giảm **số đơn không đúng hẹn**”, nên kết hợp bản đồ với biểu đồ gì? Vùng nào có đóng góp lớn nhất vào tổng số đơn không đúng hẹn?
3. Tính tỷ lệ đúng hẹn toàn hệ thống từ bảng gốc. Vì sao trung bình cộng bốn tỷ lệ vùng là sai?
4. Tính tỷ lệ đóng góp của vùng C vào **tổng số đơn không đúng hẹn**, làm tròn hai chữ số thập phân.
5. Một công cụ tự geocode các nhãn vùng `A`, `B`, `C`, `D` thành địa điểm bất kỳ. Có thể chấp nhận bản đồ đó không? Cần dữ liệu và khóa nào để sửa?
6. Nếu có vùng E đã xác nhận **0 đơn đủ điều kiện**, tỷ lệ đúng hẹn của E là 0% hay không xác định? Cần hiển thị ra sao?
7. Một người muốn so bản đồ tháng 6 và tháng 7, nhưng tháng 7 vùng C được chia làm hai vùng mới. Có những lựa chọn đối soát nào trước khi kết luận một vùng “cải thiện”?
8. Một nguồn dữ liệu giao hàng đang thiếu **50 đơn** chưa ánh xạ được vùng. Có nên loại khỏi mọi tổng và tuyên bố tỷ lệ chung của bản đồ bao phủ toàn bộ doanh nghiệp không?
9. Giả sử xác minh thêm **50 đơn của vùng C** vốn bị coi là không đúng hẹn đã thực sự giao đúng hẹn, còn mẫu số mọi vùng giữ nguyên. Hãy tính tỷ lệ mới của C và toàn hệ thống; nêu điều kiện để thay đổi được chấp nhận.
10. Hãy nêu hai lý do vì sao một bản đồ có vùng C màu xấu không đủ chứng minh chính xác **nguyên nhân** giao trễ ở C.

### Đáp án tự đối chiếu

1. Bản đồ **choropleth** theo `on_time_orders/eligible_orders`, đơn vị **%**, chú giải thang tỷ lệ và `N/A` riêng. Tooltip cần tử số, mẫu số, mốc dữ liệu, mục tiêu và trạng thái.
2. Kết hợp **biểu đồ thanh xếp hạng số đơn không đúng hẹn** hoặc vòng tròn tỷ lệ diện tích. **C** có **400 đơn**, lớn nhất.
3. `(810+95+1600+400)/(900+100+2000+500) = 2.905/3.500 = 83,00%`. Trung bình `(90+95+80+80)/4 = 86,25%` sai do **không trọng số theo mẫu số**.
4. `400/595 × 100 ≈ 67,23%`.
5. **Không.** `A`–`D` là nhãn nghiệp vụ giả định, không phải mã địa danh toàn cầu. Cần **`region_code` ổn định, bộ polygon có `boundary_version` và phép nối đã xác minh**.
6. Mẫu số bằng 0 → tỷ lệ **không xác định/không áp dụng**, hiển thị `N/A` hoặc “Không có đơn đủ điều kiện”, khác với 0% trên mẫu số dương.
7. Cần chốt cách so **theo ranh giới cũ** (ánh xạ vùng mới về cũ), **theo ranh giới mới** (tái phân bổ giao dịch cũ nếu có địa lý đủ chi tiết) hoặc ghi rõ **không so trực tiếp được**; không ghép tùy ý tên vùng.
8. **Không.** Phải báo nhóm `UNMAPPED`, số lượng 50 và tác động lên độ bao phủ; cần xử lý/đánh giá theo chính sách trước khi công bố tuyên bố “toàn bộ doanh nghiệp”. Nếu phép đo tổng công ty bao gồm những đơn này, cần xác định đúng tử số/mẫu số của chúng hoặc ghi rõ giới hạn dữ liệu.
9. C có `1.650/2.000 = 82,50%`. Toàn hệ thống có `2.955/3.500 ≈ 84,43%`, tăng khoảng **1,43 pp** so với 83,00%. Chỉ cập nhật khi có **bằng chứng sửa trạng thái**, cùng kỳ, cùng snapshot/version được phê duyệt và lưu dấu điều chỉnh.
10. Các vùng có thể khác về **quy mô, loại hàng, tuyến giao, giờ cam kết, dữ liệu đến muộn**, và số liệu cấp vùng không chỉ ra nguyên nhân từng đơn. Cần phân rã/kiểm chứng độc lập trước khi kết luận.

## 14. Mẫu đặc tả bản đồ BI có thể dùng lại

| Hạng mục | Câu hỏi cần trả lời trước khi phát hành |
|---|---|
| **Quyết định** | Người dùng cần tìm vùng bất thường, tổng lượng hay khoảng cách/tuyến? |
| **KPI** | Công thức, grain, tử số, mẫu số, đơn vị, nhóm loại trừ và mục tiêu là gì? |
| **Địa lý** | Nơi giao, nơi bán, nơi cư trú hay vùng phụ trách? Cấp vùng nào? |
| **Khóa và ranh giới** | Mã vùng, nguồn geometry, `boundary_version`, CRS và thời điểm hiệu lực? |
| **Phân bổ** | Một giao dịch được gán một vùng hay nhiều vùng? Nếu nhiều thì trọng số nào? |
| **Loại biểu đồ** | Choropleth tỷ lệ, ký hiệu tỷ lệ lượng, điểm, luồng hay thanh xếp hạng? |
| **Mã hóa** | Thang màu, mốc 0/mục tiêu, phạm vi thang, kích thước biểu tượng, trạng thái thiếu? |
| **Độ tin cậy** | Mẫu số nhỏ, dữ liệu chưa đầy đủ, chưa gán vùng, độ chính xác tọa độ có được công bố không? |
| **Bảo mật** | Có dữ liệu vị trí nhạy cảm, quyền theo vùng, quyền xuất và nguy cơ nhận diện không? |
| **Tương tác** | Bộ lọc, tooltip, tìm vùng nhỏ, drill-through và reset có giữ đúng mẫu số không? |
| **Đối soát** | Tổng theo vùng khớp fact, không nhân bản join, tỷ lệ tổng tính lại đúng chưa? |
| **Vận hành** | Lịch refresh, `as_of`, chính sách đổi ranh giới và phiên bản KPI được quản trị ra sao? |

**Ghi nhớ:** Bản đồ giúp nhìn thấy **vị trí và cấu trúc không gian** của vấn đề, nhưng một màu đậm không nói đầy đủ **quy mô, hiệu quả hay nguyên nhân**. Chọn đúng đơn vị địa lý, làm rõ tử số/mẫu số, dùng ký hiệu đúng kiểu dữ liệu, giữ ranh giới và thang màu nhất quán, công bố dữ liệu thiếu và kiểm tra quyền riêng tư. Khi đó bản đồ cùng bảng/biểu đồ bổ trợ mới giúp Excel, Power BI, Tableau hoặc Looker hỗ trợ quyết định kinh doanh đáng tin cậy.
