# Sử dụng màu, nhãn và chú giải nhất quán, dễ tiếp cận

Một dashboard Business Intelligence (BI) có thể tính đúng mọi KPI nhưng vẫn gây ra quyết định sai nếu người xem **nhầm màu của kênh bán**, không nhìn thấy **đơn vị tiền**, tưởng **giá trị thiếu là số 0**, hoặc phải phân biệt hai đường xu hướng chỉ bằng màu sắc. Trực quan hóa dữ liệu đáng tin cậy cần vừa **chính xác về số**, vừa **nhất quán về cách mã hóa ý nghĩa**, đồng thời **dễ tiếp cận với người có khả năng nhìn màu, thị lực, thiết bị và cách tương tác khác nhau**.

Bài thuộc chương **Trực quan hóa** của module **BUSINESS_INTELLIGENCE**. Mục tiêu của module là xây dựng báo cáo hỗ trợ quyết định kinh doanh, chuẩn hóa chỉ số, mô hình dữ liệu, thiết kế bảng tính và dashboard, đối soát và vận hành cập nhật bằng **Excel, Power BI, Tableau hoặc Looker**. Trong phạm vi đó, màu, nhãn và chú giải không phải phần trang trí: chúng là **một phần của hợp đồng diễn giải KPI**.

Bài sử dụng bộ dữ liệu giả định riêng, có đủ số liệu, thời điểm và giới hạn để người học kiểm chứng. Mã màu và cách trình bày được đề xuất là **điểm khởi đầu cho thiết kế**, không phải bảo đảm sẵn về tương phản hay tuân thủ tiêu chuẩn trên mọi nền tảng.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Chọn cách dùng màu phù hợp với **dữ liệu phân loại, dữ liệu có thứ tự, thang liên tục và chênh lệch quanh mốc tham chiếu**.
2. Xây dựng **quy tắc ánh xạ màu nhất quán** giữa overview, trang chi tiết, bộ lọc và các báo cáo dùng chung.
3. Bổ sung **nhãn trực tiếp, hình dạng, nét vẽ, vị trí, giá trị và mô tả bằng chữ** để thông tin không phụ thuộc duy nhất vào màu.
4. Thiết kế tiêu đề, trục, đơn vị, ký hiệu, quy tắc làm tròn và chú giải đủ rõ để tránh suy luận sai.
5. Nhận biết các yêu cầu tiếp cận quan trọng: **độ tương phản, trình đọc màn hình, bàn phím, bảng dữ liệu thay thế và kiểm tra chế độ tương phản cao**.
6. Kiểm thử một bộ biểu đồ thực hành theo số liệu nguồn, phạm vi người dùng, hiệu năng và các tình huống dữ liệu thiếu.

## 1. Màu, nhãn và chú giải là ba lớp truyền đạt thông tin

Một biểu đồ tốt cần cùng lúc trả lời:

| Lớp | Câu hỏi mà người xem cần trả lời | Ví dụ |
|---|---|---|
| **Màu / kiểu dấu** | Những đối tượng nào khác nhau? Giá trị nào được nhấn mạnh? | WEB màu xanh, APP màu tím; chênh lệch âm nằm bên trái mốc 0 |
| **Nhãn / đơn vị** | Đang đo gì, ở kỳ nào, giá trị bao nhiêu? | Net After Refund, 250 triệu VND, tháng 11/2026 |
| **Chú giải / hướng dẫn** | Mỗi dấu hoặc kiểu nét có ý nghĩa gì? Có giới hạn nào? | Thanh đặc = actual, vạch ngang = target; dữ liệu chỉ gồm ba kênh |

Nếu chỉ dùng màu mà thiếu nhãn, người xem phải nhớ màu nào là nhóm nào. Nếu biểu đồ có trục ghi **250** nhưng không ghi đơn vị, người xem có thể hiểu 250 VND thay vì **250 triệu VND**. Nếu chú giải ghi “Vùng A/Vùng B” nhưng dữ liệu thực sự là WEB/APP, con số vẫn đúng mà cách đọc hoàn toàn sai.

**Nguyên tắc:** một visual phải cung cấp đủ tín hiệu để người xem hiểu nó khi **không phân biệt được màu** và không cần tìm một tài liệu ở xa dashboard.

### 1.1. Tính nhất quán có nhiều cấp

- **Trong cùng biểu đồ:** màu, nhãn, vị trí và ký hiệu không tự đổi nghĩa giữa các nhóm.
- **Giữa các trang:** WEB giữ cùng màu/ký hiệu ở overview và detail.
- **Giữa các loại biểu đồ:** nếu màu đang biểu diễn kênh, đừng đột ngột dùng màu đó để biểu diễn “đạt/không đạt” mà không tách ngữ cảnh.
- **Giữa các công cụ:** workbook Excel, báo cáo Power BI, Tableau và Looker phải theo cùng định nghĩa KPI, đơn vị và mã nhóm.
- **Theo thời gian:** khi kênh hoặc danh mục mới xuất hiện, không để toàn bộ bảng màu tự đảo thứ tự vì danh sách được sắp xếp lại.

Chỉ cần một trang tự hoán đổi màu WEB và APP cũng có thể làm cuộc họp hiểu nhầm nhóm đang tăng hoặc giảm.

## 2. Chọn màu theo loại dữ liệu

### 2.1. Dữ liệu phân loại không có thứ tự: *categorical*

Các kênh **WEB, APP, PARTNER** là những nhóm riêng, không có ý nghĩa kênh “cao hơn” kênh khác. Cần các màu **phân biệt được**, thay vì ba sắc độ đậm nhạt của một màu làm người xem tưởng đây là thang thứ bậc.

Bảng ánh xạ màu minh họa:

| Nhóm nghiệp vụ | Màu nền/dấu đề xuất | Mã màu tham khảo | Nhãn luôn đi kèm |
|---|---|---|---|
| **WEB** | Xanh dương | **#0072B2** | WEB |
| **APP** | Tím hồng | **#CC79A7** | APP |
| **PARTNER** | Cam | **#E69F00** | PARTNER |
| **Không xác định** | Xám trung tính | **#767676** | Chưa phân loại |

Đây là **màu cho thành phần đồ họa**, không tự động là màu chữ thích hợp trên nền trắng. Đặc biệt màu cam sáng có thể khó đọc khi dùng cho **chữ nhỏ**; hãy dùng chữ tối có tương phản đạt và để màu thể hiện ở thanh hoặc chấm. Cần thử trên nền thật, chế độ sáng/tối và bảng màu của toàn dashboard.

Không đặt một kênh mới vào màu đã dành cho nhóm khác. Đối với số nhóm rất lớn, ưu tiên phân nhóm/tìm kiếm/bộ lọc và nhãn trực tiếp hơn là cố chọn 20 màu mà người dùng phải ghi nhớ.

### 2.2. Dữ liệu có thứ tự hoặc độ lớn: *sequential*

Ví dụ tỷ lệ hoàn tiền của từng sản phẩm từ thấp tới cao hoặc số đơn theo khu vực. Có thể dùng **một dải màu từ nhạt tới đậm** với chiều ý nghĩa rõ ràng.

- Giá trị thấp → nhạt, giá trị cao → đậm (hoặc ngược lại, nếu chú giải ghi đúng).
- Dải nên có biến đổi độ sáng dễ nhận biết, kể cả với người phân biệt màu kém.
- Với heatmap, hiển thị thước màu có **giá trị đầu/cuối và đơn vị**.
- Nếu người xem phải đọc giá trị chính xác, cung cấp **bảng hoặc tooltip và nhãn số**, không chỉ màu.

Không dùng palette màu phân loại ngẫu nhiên cho đại lượng liên tục; một ô vàng và một ô xanh có thể khiến người xem tưởng chúng là hai loại dữ liệu.

### 2.3. Dữ liệu có mốc trung tính: *diverging*

Khi biểu diễn **Gap = Actual − Target**, có một mốc trung tính tự nhiên là **0**. Một thang phân kỳ có thể biểu thị âm và dương ở hai phía, với màu trung tính gần 0.

Cần phân biệt hai việc:

- **Dấu số học:** Gap âm nghĩa là Actual nhỏ hơn Target; dương nghĩa là Actual lớn hơn Target.
- **Đánh giá kinh doanh:** Với chỉ số doanh số cần tăng, âm thường bất lợi; với chỉ số chi phí cần giảm, âm có thể **có lợi**.

Vì thế không lập quy tắc máy móc “âm = đỏ = xấu” cho mọi KPI. Chỉ dùng màu thể hiện **tốt/xấu** khi mục tiêu, hướng ưu tiên và ngưỡng đã được chủ sở hữu KPI phê duyệt.

Để biểu diễn gap, có thể dùng **thanh vươn sang trái/phải mốc 0, nhãn có dấu −/+, giá trị cụ thể**, và thêm màu như một tín hiệu phụ. Khi in đen trắng, hướng thanh và dấu số vẫn giữ nguyên ý nghĩa.

### 2.4. Màu thông báo và trạng thái là một loại mã riêng

Một visual có thể mang nhãn **CHÍNH THỨC**, **TẠM TÍNH**, **CHƯA ĐỦ NGUỒN** hoặc **DỮ LIỆU CŨ**. Không nên dùng cùng màu phân loại kênh để ngầm biểu diễn các trạng thái này.

| Trục ý nghĩa | Ví dụ | Cách biểu diễn ít nhầm lẫn |
|---|---|---|
| **Danh mục** | WEB, APP, PARTNER | Màu nhóm cố định và tên nhóm |
| **Chênh lệch** | −5, +10 triệu VND | Mốc 0, dấu số, độ dài thanh |
| **Chất lượng dữ liệu** | Đủ, thiếu, không xác nhận | Nhãn bằng chữ + biểu tượng/chú thích |
| **Phiên bản nguồn** | Snapshot r1, r2 | Tên phiên bản/mốc dữ liệu, không chỉ sắc màu |

**Một màu không nên đồng thời mang hai ý nghĩa độc lập** trong cùng hình mà không có cách đọc rõ ràng. Nếu biểu đồ đã dùng màu để phân biệt ba kênh, hãy dùng **vị trí trên trục và dấu −/+** để thể hiện gap thay vì thay màu WEB từ xanh thành đỏ khi WEB không đạt.

## 3. Độ tương phản và khả năng phân biệt khi không nhìn màu

### 3.1. Các tiêu chí tham khảo khi thiết kế dễ tiếp cận

Khi dùng tiêu chí phổ biến của **WCAG 2.2** làm mốc kiểm tra, cần chú ý:

| Thành phần | Mục tiêu tương phản tham khảo | Cách kiểm tra |
|---|---|---|
| **Chữ thông thường** | Tối thiểu **4,5:1** giữa chữ và nền theo tiêu chí AA | Đo cặp màu chữ/nền thực tế, kể cả chữ trên thẻ KPI |
| **Chữ lớn** | Tối thiểu **3:1** theo điều kiện chữ lớn của WCAG | Kiểm tra cỡ và độ đậm đáp ứng định nghĩa chữ lớn |
| **Đối tượng đồ họa cần thiết để hiểu dữ liệu / thành phần giao diện** | Thường cần **3:1** với màu liền kề theo tiêu chí tương phản phi văn bản | Đo đường, điểm, biên, vạch tham chiếu cần thiết |
| **Thông tin phân biệt bằng màu** | **Không dùng màu là tín hiệu duy nhất** | Thử bỏ màu, xem nhãn/hình dạng/dấu số còn đủ nghĩa không |

Các tiêu chí có chi tiết về phạm vi và ngoại lệ; tỷ lệ trên là **mốc kiểm thử thiết kế**, không phải tuyên bố một bảng màu sẽ tự động tuân thủ WCAG. Khi đánh giá tuân thủ thực tế, cần xem giao diện, mục đích thông tin, mức tương phản của thành phần thiết yếu và tiêu chí áp dụng cho sản phẩm.

Một màu có thể **đủ dễ nhận trong thanh lớn** nhưng **không đủ tương phản để làm chữ nhỏ**. Vì vậy đừng lấy mã màu kênh đặt trực tiếp cho toàn bộ nhãn chữ mà không đo.

### 3.2. Thiết kế không chỉ dựa vào đỏ và xanh

Một phần người dùng khó phân biệt các tổ hợp màu, đặc biệt những cặp đỏ–xanh lá hoặc các sắc độ gần nhau. Giải pháp thực tế:

- **Biểu đồ đường:** kết hợp màu với **dấu điểm tròn/vuông/tam giác, nét liền/nét đứt** và nhãn tên trực tiếp ở cuối đường.
- **Biểu đồ thanh:** có nhãn nhóm cạnh thanh và nhãn giá trị; có thể dùng họa tiết/hatching khi cần so các loại thanh.
- **Trạng thái:** hiện chữ “Đạt”, “Chưa đạt”, “Thiếu nguồn” và biểu tượng phù hợp, không chỉ ô màu.
- **Bảng:** cột Gap chứa **−5 / +10** ngay cả khi ô được tô nhấn.
- **Bản in đen trắng:** xem sự khác biệt có còn đọc được không; nếu không, tăng mã hóa khác ngoài màu.

Màu phù hợp là hỗ trợ nhận biết nhanh, **không thay nhiệm vụ của nhãn, trục hay số liệu**.

### 3.3. Kiểm tra trên bối cảnh sử dụng thực

Hãy thử visual ở:

1. Giao diện **nền sáng và nền tối** nếu sản phẩm hỗ trợ.
2. Màn hình nhỏ, màn hình có độ sáng thấp, khi phóng to.
3. Chế độ tương phản cao và chế độ mô phỏng suy giảm phân biệt màu.
4. Bản xuất ảnh/PDF hoặc in đen trắng nếu báo cáo thường được chia sẻ.
5. Bảng dữ liệu thay thế và trình đọc màn hình nếu công cụ hỗ trợ.

Nếu một biểu đồ chỉ có thể hiểu bằng cách rê chuột vào tooltip, người dùng bàn phím, cảm ứng hoặc trình đọc màn hình có thể không tiếp cận đầy đủ. Cần có **cách lấy thông tin tương đương**.

## 4. Viết nhãn để con số không mất ý nghĩa

### 4.1. Tiêu đề nói rõ thông điệp và kỳ

So sánh:

- **Chưa rõ:** “Biểu đồ 3”, “Doanh thu”, “Kênh”.
- **Rõ hơn:** “Giá trị thanh toán sau hoàn theo kênh — tháng 11/2026”.
- **Khi có câu hỏi quyết định:** “Kênh nào tạo chênh lệch so mục tiêu tháng 11/2026?”.

Tiêu đề phải phù hợp phạm vi dữ liệu, không khẳng định “toàn doanh nghiệp” khi chỉ có ba kênh hoặc một số vùng. Nếu tiêu đề động theo bộ lọc, thử khi người dùng chọn một kênh, nhiều kênh hoặc một kỳ khác.

### 4.2. Ghi đơn vị, định dạng và dấu số

| Thành phần | Ví dụ nên dùng | Điều cần tránh |
|---|---|---|
| **Tiền** | **250 triệu VND** | 250 không đơn vị |
| **Đơn vị đếm** | **1.500 đơn** | 1.500 nếu không rõ là đơn hay khách |
| **Tỷ lệ** | **96,2%** | 0,962 không ghi đây là tỷ lệ |
| **Gap tuyệt đối** | **−10 triệu VND** | “−10%” khi thực chất là triệu VND |
| **Gap tương đối so target** | **−3,8% so với target** | “Giảm 3,8%” không có mẫu số |
| **Kỳ báo cáo** | **Tháng 11/2026** | “Tháng này” trong file xuất lưu lâu |
| **Mốc chốt** | **Trước 05/12/2026 06:30 UTC+07** | “Đã cập nhật sáng nay” |

Trong tiếng Việt, ví dụ thường trình bày **dấu phẩy thập phân** và **dấu chấm phân nhóm hàng nghìn**. Điều quan trọng nhất là **nhất quán với locale đã chọn**, tránh một trang ghi 96.2% và trang khác 96,2% mà không có quy ước.

Khi dữ liệu có phần thập phân, tính toán trên **giá trị chưa làm tròn**, chỉ làm tròn khi hiển thị. Tổng các nhãn đã làm tròn đôi khi khác tổng tính từ dữ liệu gốc; có thể nêu quy tắc làm tròn ở phần hướng dẫn.

### 4.3. Nhãn trục và vạch tham chiếu

- Trục ngang chứa **kênh** → đặt WEB, APP, PARTNER theo đúng thứ tự và cách viết đã chuẩn hóa.
- Trục dọc chứa **triệu VND** → ghi đơn vị ở trục hoặc tiêu đề, không chỉ “Giá trị”.
- Đối với **chiều dài thanh biểu diễn độ lớn**, nên có gốc 0 để tránh phóng đại chênh lệch.
- Đối với gap có âm và dương, vạch **0** phải rõ; nếu dùng màu phân kỳ, 0 là mốc trung tâm.
- Với biểu đồ đường so xu hướng thời gian, nhãn tháng phải theo **thứ tự thời gian**, không sắp xếp theo giá trị lớn nhỏ.
- Với tỷ lệ 0–100%, cân nhắc thang trục và khoảng giá trị để không khiến mức khác biệt nhỏ bị phóng đại, đồng thời không giấu biến thiên hữu ích.

Vạch target, benchmark hoặc ngưỡng cần **ghi con số và nguồn ngưỡng**. Không mặc định mọi vạch ngang là “mục tiêu 100%” nếu ngưỡng thuộc một chỉ số khác.

### 4.4. Data labels và tooltip

Nhãn trực tiếp nên xuất hiện ở những vị trí **giúp ra quyết định**:

- Tổng KPI và gap chính: luôn dễ nhìn, kèm đơn vị.
- Nhóm âm/dương bất thường: hiện dấu và giá trị.
- Điểm cuối đường xu hướng: nên gắn tên nhóm trực tiếp nếu tránh được chồng lấn.
- Biểu đồ có nhiều điểm: không nhất thiết gắn nhãn từng điểm; có thể cung cấp tooltip, bảng số và công cụ lọc.

**Tooltip là bổ sung, không nên là đường truy cập duy nhất** đến thông tin cốt lõi. Trên thiết bị cảm ứng hoặc với người dùng không dùng chuột, cần cách tương tác tương đương. Kiểm tra nội dung tooltip có khớp nhãn, đơn vị, kỳ và filter đang hoạt động.

### 4.5. Ba trạng thái số liệu không được gộp

| Trạng thái | Nghĩa | Cách thể hiện phù hợp |
|---|---|---|
| **0 xác nhận** | Đã nhận và kiểm tra đủ nguồn; không có giá trị phát sinh theo định nghĩa | Hiện **0** với đơn vị |
| **Thiếu/chưa xác nhận** | Chưa biết giá trị vì thiếu nguồn hoặc chưa đạt quality gate | **Chưa có dữ liệu xác nhận**, không thay bằng 0 |
| **Không áp dụng (N/A)** | Phép đo không có ý nghĩa, ví dụ tỷ lệ với mẫu số 0 | **N/A**, có giải thích |

Dùng ba màu khác nhau mà không có chữ giải thích là chưa đủ. Các trạng thái này phải nhất quán từ bảng đến biểu đồ và tệp xuất.

## 5. Thiết kế chú giải (*legend*) ít tốn công giải mã

### 5.1. Khi nào cần legend?

Nên có chú giải khi màu, nét, ký hiệu hoặc họa tiết mang ý nghĩa **không thể nhận ra trực tiếp từ nhãn cạnh dữ liệu**. Ví dụ ba đường xu hướng khác màu và có marker khác nhau.

Không nhất thiết cần legend nếu mỗi thanh đã có nhãn **WEB, APP, PARTNER** cạnh chính thanh đó và không còn mã hóa khác. Bỏ legend dư thừa giúp dành chỗ cho câu hỏi chính.

### 5.2. Quy tắc một legend dễ hiểu

1. **Tên nhóm cụ thể:** “WEB”, “APP”, “PARTNER” tốt hơn “Loại 1/2/3”.
2. **Thứ tự khớp hình:** nếu thanh được sắp WEB → APP → PARTNER, legend nên cùng thứ tự hoặc lý do khác được giải thích.
3. **Đặt gần biểu đồ:** tránh buộc người xem dò màu qua màn hình rộng.
4. **Không tự đảo màu khi filter:** WEB luôn dùng màu quy định, kể cả khi APP bị ẩn.
5. **Nêu đủ mã hóa:** nếu nét đứt biểu thị target, legend cũng phải diễn giải **nét đứt = Target**; không chỉ diễn giải màu kênh.
6. **Không chỉ dựa vào màu:** thêm nhãn và ký hiệu trực quan phù hợp.
7. **Không viết chữ khó đọc trong ô màu:** với ô màu sáng, dùng chữ tối ở ngoài ô hoặc kiểm tra tương phản.

### 5.3. Phân biệt chú giải kênh với chú giải loại số liệu

Một biểu đồ có thể cần **hai loại legend độc lập**:

| Legend | Ví dụ | Không nên đánh đồng |
|---|---|---|
| **Theo kênh** | Chấm xanh: WEB; vuông tím: APP; tam giác cam: PARTNER | Màu nào “đạt target” |
| **Theo loại số liệu** | Thanh đặc: Actual; vạch ngang đậm: Target | Kênh bán nào |

Nếu biểu đồ đã dùng màu để phân biệt kênh, dùng **hình dạng hoặc vị trí** để phân biệt Actual và Target. Tránh tạo 6 màu tổ hợp như “WEB actual”, “WEB target”, “APP actual”, “APP target”… nếu người xem chỉ cần so ba kênh.

### 5.4. Chú giải thang màu liên tục

Nếu heatmap dùng sắc độ để thể hiện tỷ lệ hoàn từ **0% tới 15%**, legend phải có:

- Tên đại lượng: **Tỷ lệ hoàn**.
- Hai đầu thang: **0%** và **15%** (hoặc các mốc bổ sung).
- Hướng tăng và ghi chú ngưỡng nếu có.
- Quy tắc cho ô thiếu dữ liệu: ký hiệu/nhãn **Chưa xác nhận**, không đặt chung màu với giá trị 0%.

Không để người dùng đoán màu đậm nghĩa là “tốt hơn”, “cao hơn” hay “mới hơn”.

## 6. Chọn cách mã hóa phù hợp từng biểu đồ BI

| Mục tiêu | Kiểu trực quan | Màu nên mang nghĩa | Tín hiệu không phụ thuộc màu |
|---|---|---|---|
| So doanh số theo 3 kênh | Thanh | Kênh cố định | Nhãn WEB/APP/PARTNER và giá trị |
| Theo dõi 3 kênh qua các tháng | Đường | Mỗi kênh một màu | Marker, kiểu nét, tên ở cuối đường |
| So Actual với Target | Thanh kèm vạch mục tiêu / thanh nhóm | Kênh hoặc một màu trung tính | Chữ “Actual”, “Target”, vạch và số |
| Xem gap quanh mục tiêu | Thanh phân kỳ quanh 0 | Có thể dùng màu kênh nhất quán | Bên trái/phải mốc 0, dấu −/+ và nhãn số |
| So tỷ lệ hoàn theo khu vực | Heatmap | Thang liên tục nhạt → đậm | Số %, tiêu đề trục, thang legend |
| Xem biến động tăng/giảm có trung điểm | Thang phân kỳ | Hai nhánh quanh mốc 0 | Mốc 0, trị số âm/dương, đường tham chiếu |
| Xem cơ cấu của tổng | Thanh xếp chồng nếu phần không giao nhau | Phân loại cố định | Nhãn phần, tổng, bảng thay thế |
| Đọc chi tiết chính xác | Bảng | Chỉ tô nhấn ngoại lệ khi phù hợp | Số, đơn vị, tiêu đề cột, dấu chênh |

**Không dùng biểu đồ tròn cho dữ liệu âm/dương** như gap; tổng các gap có thể bằng 0 hoặc có số âm, không phù hợp khái niệm “miếng của một chiếc bánh”. Với nhiều nhóm nhỏ, thanh sắp xếp hoặc bảng thường dễ so hơn một legend dài.

## 7. Bộ dữ liệu thực hành: ba kênh, ba tháng và mục tiêu

### 7.1. Bối cảnh, đơn vị và phạm vi

Một doanh nghiệp giả định có ba kênh **WEB, APP, PARTNER**. Chỉ số được duyệt là **Net After Refund (giá trị thanh toán sau hoàn)**, tính từ các đơn đã thanh toán hợp lệ, trừ khoản hoàn được xác nhận theo **chính sách chốt dữ liệu của từng kỳ**.

Dữ liệu **09/2026, 10/2026 và 11/2026** đã được xác nhận đầy đủ cho ba kênh; tất cả giá trị dưới đây đo bằng **triệu VND**. Các kênh không giao nhau, không có doanh số ngoài ba kênh trong **phạm vi dashboard này**; tuy nhiên không suy rằng dashboard đại diện toàn bộ hoạt động của doanh nghiệp ngoài phạm vi đã nêu. Không có dữ liệu theo ngày hoặc theo sản phẩm trong bộ mẫu.

Số của **tháng 11/2026** đã được chốt theo cutoff **05/12/2026 06:30 UTC+07**. Data mart được phát hành **05/12 lúc 07:20**, semantic model refresh thành công **07:32**, dashboard được xác minh lúc **07:40**, tất cả theo UTC+07. Các mốc **cutoff, publish, refresh, verify** khác nhau và phải được giải thích rõ.

### 7.2. Số liệu tháng

| Kênh | 09/2026 (triệu VND) | 10/2026 (triệu VND) | 11/2026 (triệu VND) | Target 11/2026 (triệu VND) |
|---|---:|---:|---:|---:|
| **WEB** | **80** | **90** | **95** | **100** |
| **APP** | **65** | **85** | **110** | **100** |
| **PARTNER** | **55** | **55** | **45** | **60** |
| **Tổng** | **200** | **230** | **250** | **260** |

**Giới hạn:** chỉ có target cho tháng 11/2026. Vì vậy không được tự vẽ target của tháng 9 hoặc 10, hay tính attainment cho các tháng đó từ bộ mẫu này. Dữ liệu tháng không đủ để tự vẽ biến động theo ngày.

### 7.3. Các phép tính cần đối soát

Với kênh \(c\):

**Gap(c) = Actual tháng 11(c) − Target tháng 11(c)**.

**Attainment(c) = Actual tháng 11(c) / Target tháng 11(c)**, khi target khác 0.

Kết quả:

| Kênh | Actual | Target | Gap (triệu VND) | Attainment |
|---|---:|---:|---:|---:|
| **WEB** | **95** | **100** | **−5** | **95,0%** |
| **APP** | **110** | **100** | **+10** | **110,0%** |
| **PARTNER** | **45** | **60** | **−15** | **75,0%** |
| **Tổng** | **250** | **260** | **−10** | **96,2%** |

Attainment toàn bộ tính từ **250 / 260 × 100% = 96,1538…% ≈ 96,2%**. **Không lấy trung bình số học 95%, 110%, 75%** để suy ra tỷ lệ tổng, vì target của mỗi kênh là mẫu số có trọng số khác nhau.

Tăng trưởng tháng 11 so với tháng 10 cho **tổng ba kênh**:

\[
\frac{250-230}{230}\times100\%\approx+8,7\%
\]

Tổng tăng so với tháng trước nhưng vẫn **thiếu 10 triệu VND so target**. Hai nhận định không mâu thuẫn: một nhận định so **tháng trước**, một nhận định so **kế hoạch**. Mỗi nhãn phải ghi đúng mốc so sánh.

## 8. Từ dữ liệu đến thiết kế dashboard nhất quán

### 8.1. Sơ đồ tổng quan

~~~text
┌──────────────────────────────────────────────────────────────────┐
│ GIÁ TRỊ THANH TOÁN SAU HOÀN | 11/2026 | WEB + APP + PARTNER      │
│ CHÍNH THỨC | Cutoff 05/12 06:30 | Refresh 07:32 | Verify 07:40  │
├──────────────────────────────────────────────────────────────────┤
│ ACTUAL            TARGET            GAP              ATTAINMENT │
│ 250 triệu VND     260 triệu VND     −10 triệu VND    96,2%      │
│ So tháng 10/2026: +8,7%                                        │
├─────────────────────────────────┬────────────────────────────────┤
│ Xu hướng theo tháng             │ Actual vs Target tháng 11      │
│ 09/2026  10/2026  11/2026       │ WEB       95 / 100             │
│ WEB · APP · PARTNER             │ APP      110 / 100             │
│ (màu + marker + nhãn kênh)       │ PARTNER   45 / 60              │
├─────────────────────────────────┴────────────────────────────────┤
│ Gap theo kênh: WEB −5 | APP +10 | PARTNER −15 (triệu VND)        │
│ [Mở bảng số] [Giới hạn dữ liệu] [Định nghĩa KPI]                 │
└──────────────────────────────────────────────────────────────────┘
~~~

Không phụ thuộc vào ký tự trong wireframe để mã hóa dữ liệu thực tế: trong dashboard cần tạo visual có **nhãn chữ, bảng số hoặc cách đọc thay thế** phù hợp.

### 8.2. Biểu đồ xu hướng ba tháng

**Mục tiêu:** xem kênh nào tăng/giảm theo tháng.

- Trục X: **09/2026 → 10/2026 → 11/2026**.
- Trục Y: **Net After Refund (triệu VND)**.
- WEB: **80 → 90 → 95**, đường xanh, có marker tròn và nhãn **WEB** ở cuối.
- APP: **65 → 85 → 110**, đường tím, marker vuông và nhãn **APP** ở cuối.
- PARTNER: **55 → 55 → 45**, đường cam, marker tam giác và nhãn **PARTNER** ở cuối.
- Legend ghi đúng **màu + marker + tên kênh**, hoặc có nhãn ở cuối đường thì legend bổ sung có thể không cần.

Nếu dùng nét liền/đứt làm mã thứ hai, phải giữ cùng kiểu nét trên các trang liên quan. Tránh cho cả ba đường trùng marker và chỉ khác màu.

**Mô tả bằng chữ thay thế:** “Từ tháng 9 đến tháng 11/2026, WEB tăng từ 80 lên 95 triệu VND, APP tăng từ 65 lên 110 triệu VND, PARTNER giảm từ 55 xuống 45 triệu VND; tất cả là Net After Refund và cùng phạm vi nguồn.” Mô tả chỉ nêu số liệu và biến động, **chưa suy đoán nguyên nhân**.

### 8.3. Actual so với Target tháng 11

**Mục tiêu:** xem kênh nào đạt kế hoạch.

Đề xuất **thanh Actual mang màu kênh**, vạch Target mang **màu trung tính tối/đường riêng**, với nhãn cụ thể:

| Kênh / màu | Nhãn trên thanh | Nhãn tại vạch mục tiêu | Nhãn gap |
|---|---|---|---|
| WEB / xanh | Actual **95** | Target **100** | **−5 triệu VND** |
| APP / tím | Actual **110** | Target **100** | **+10 triệu VND** |
| PARTNER / cam | Actual **45** | Target **60** | **−15 triệu VND** |

Chú giải của loại biểu đồ này cần giải thích: **“Thanh đặc = Actual; vạch tham chiếu = Target”**. Màu kênh đã được nêu trực tiếp ở trục hoặc legend nhóm.

Nếu dùng hai thanh cạnh nhau cho mỗi kênh, có thể quy định **Actual = thanh đặc** và **Target = viền/nét gạch** với nhãn, nhưng tránh quá nhiều màu tổ hợp. Không mặc định màu xanh dương luôn là “Actual” khi nó đang được dành cho **WEB**.

### 8.4. Gap quanh 0

**Mục tiêu:** nhìn ra phần thiếu mục tiêu tạo ra ở kênh nào.

Biểu đồ thanh phân kỳ có trục **0**, giá trị âm bên trái và dương bên phải:

~~~text
Gap so Target tháng 11 (triệu VND)

                    0
WEB         −5  ◀────┤
APP                 ├────────▶ +10
PARTNER   −15 ◀──────────────┤

(độ dài chỉ mang tính sơ đồ; số chính xác nằm ở bảng)
~~~

Trong visual thật cần trục có tỷ lệ hợp lý. Có thể vẫn giữ **màu kênh** cho từng thanh, trong khi **vị trí trái/phải và dấu số** thể hiện gap. Nếu chọn palette âm/dương thay vì palette kênh, phải tách biểu đồ đó khỏi mã màu kênh và thêm chú giải; tuyệt đối không cho APP mang màu WEB trong cùng một loạt trang mà không giải thích.

Điểm cần chú thích: **PARTNER thiếu 15 triệu**, APP vượt 10 triệu, WEB thiếu 5 triệu, nên tổng thiếu **10 triệu**. Không kết luận nguồn nguyên nhân là giá, số đơn hay quảng cáo chỉ từ gap.

### 8.5. Bảng thay thế luôn giúp kiểm chứng

| Kênh | 09/2026 | 10/2026 | 11/2026 | Target 11/2026 | Gap | Attainment |
|---|---:|---:|---:|---:|---:|---:|
| WEB | 80 | 90 | 95 | 100 | −5 | 95,0% |
| APP | 65 | 85 | 110 | 100 | +10 | 110,0% |
| PARTNER | 55 | 55 | 45 | 60 | −15 | 75,0% |
| **Tổng** | **200** | **230** | **250** | **260** | **−10** | **96,2%** |

Tất cả giá trị tiền trong bảng tính bằng **triệu VND**. Bảng nên xuất được hoặc truy cập được qua cấu trúc dễ đọc, giữ đúng **số liệu và đơn vị** của biểu đồ. Đây cũng là cơ sở để xác minh khi người dùng không phân biệt được màu.

## 9. Triển khai trong Excel, Power BI, Tableau và Looker

### 9.1. Hợp đồng màu/nhãn dùng chung

Tạo một bảng quy tắc được quản trị cùng báo cáo:

| Thành phần | Quy tắc thiết kế | Kiểm thử bắt buộc |
|---|---|---|
| **Tên nhóm** | WEB, APP, PARTNER; không tự viết tắt khác nhau | Cùng nhãn trong filter, chart, legend và export |
| **Màu nhóm** | WEB #0072B2; APP #CC79A7; PARTNER #E69F00 | Màu giữ nguyên khi lọc, sắp xếp, mở trang |
| **Màu chữ** | Chữ/nền chọn theo cặp có tương phản đạt | Nhãn đọc được cả chế độ sáng/tối |
| **Ký hiệu chuỗi** | WEB tròn; APP vuông; PARTNER tam giác | Không mất ý nghĩa khi bỏ màu |
| **Giá trị actual** | Số tiền kèm đơn vị triệu VND | Cùng định dạng số ở KPI, visual, bảng |
| **Target** | Vạch/kiểu nét và nhãn Target rõ | Không trộn target với màu kênh |
| **Gap** | Actual − Target, dấu −/+ và vạch 0 | Đúng hướng đối với KPI lợi ích/chi phí |
| **Số thiếu** | “Chưa xác nhận”, có biểu thị trạng thái | Không biến thiếu thành 0 |
| **Thông tin nguồn** | Kỳ, cutoff, refresh, trạng thái chính thức | Thông tin cập nhật theo bản phát hành |

Có thể lưu những quy tắc này trong **bộ thiết kế báo cáo (design system)** hoặc tài liệu dashboard. Điều cần thiết là một **nguồn quy tắc được tham chiếu** chứ không phải bốn trang mỗi nơi có một bảng màu.

### 9.2. Excel và Power Query

- Dùng bảng dữ liệu có cột **Channel, Month, NetActual, NetTarget**; các cột Target trước tháng 11 nên để **không có mục tiêu**, không tự điền 0.
- Với biểu đồ, gán màu ổn định cho từng series kênh, kể cả sau khi cập nhật dữ liệu và sắp xếp.
- Định dạng có điều kiện cho Gap có thể dùng màu nền phụ trợ nhưng luôn giữ **dấu −/+ và giá trị** trong ô.
- Ghi tên KPI, đơn vị và kỳ ở tiêu đề chart/sheet; tạo sheet **Dữ liệu & hướng dẫn** cho nguồn và mốc chốt.
- Khi chia sẻ workbook qua file, cập nhật **thời gian xuất dữ liệu và phiên bản** vì người nhận có thể xem bản cũ.

Công thức minh họa nếu ô **C2** chứa Actual và ô **D2** chứa Target cùng đơn vị triệu VND:

~~~excel
=C2-D2
~~~

Với tỷ lệ đạt mục tiêu, có thể sử dụng:

~~~excel
=IF(D2=0,NA(),C2/D2)
~~~

Kết quả lỗi **#N/A** trong ví dụ cần được giao diện hoặc báo cáo giải thích là **không có mẫu số hợp lệ**, không tô đỏ rồi suy diễn đó là số 0. Nếu Target bị thiếu, cũng phải phân biệt trường hợp đó với Target bằng 0; quy tắc dữ liệu đầu vào và công thức cần đáp ứng cách phân biệt ấy. Dấu phân cách hàm có thể khác theo thiết lập locale của Excel.

### 9.3. Power BI

- Tạo **theme màu nhất quán** cho các channel; kiểm màu khi visual tự sắp xếp lại hoặc người dùng lọc bớt nhóm.
- Dùng measure được chứng nhận; nhãn hiển thị rõ đơn vị và kỳ, tránh mỗi visual tự tính một phiên bản khác.
- Kiểm **data labels, tooltips, sort order, legends** ở cả trang tổng quan và trang chi tiết.
- Sử dụng tính năng mô tả, tiêu đề, bảng dữ liệu và điều hướng bàn phím/khả năng truy cập mà phiên bản công cụ hỗ trợ.
- Kiểm **RLS**, trạng thái lọc và ngày refresh; người dùng chỉ thấy số trong phạm vi được cấp quyền.

DAX minh họa, giả định hai measure nguồn đã được chuẩn hóa cùng grain/kỳ:

~~~dax
Net Gap =
    [Net Actual] - [Net Target]

Target Attainment =
    DIVIDE([Net Actual], [Net Target])
~~~

Không cố định “màu đỏ nếu Net Gap âm” cho mọi metric. Hãy xét **hướng ưu tiên của KPI** và quy tắc trạng thái đã duyệt trước khi thiết lập conditional formatting. Chú giải vẫn phải cho biết màu biểu thị **kênh, trạng thái hay mức độ chênh lệch**.

### 9.4. Tableau

- Dùng color palette theo **mã kênh cố định**, không phụ thuộc thứ tự dữ liệu mỗi dashboard.
- Kết hợp Color với **Shape, Size hoặc Label** khi cần; tránh để Shape trở thành một legend khác quá phức tạp.
- Gắn **chú giải và tiêu đề trục có đơn vị**, kiểm cách hiển thị giá trị âm và trường hợp không có dữ liệu.
- Với dashboard action/filter, bảo đảm màu và ý nghĩa **không thay đổi** khi chọn một kênh hoặc vùng.
- Thêm bảng chi tiết hoặc mô tả văn bản để người dùng có thể nhận thông tin ngoài màu; kiểm chế độ xuất và thiết bị mục tiêu.

### 9.5. Looker

- Đặt tên measure, dimension và mô tả trong mô hình dùng chung; không để mỗi dashboard viết lại ý nghĩa KPI.
- Cấu hình palette có **ánh xạ nhóm ổn định** nếu công cụ/visual cho phép; kiểm thay đổi màu khi legend reorder.
- Hiển thị giá trị và đơn vị trong nhãn/tooltip; kiểm sự khác nhau giữa **NULL, 0 và trường hợp bị giới hạn quyền**.
- Kiểm dashboard filters, legend và các bảng dữ liệu khi mở Explore hoặc xuất kết quả.
- Khi thay palette/định nghĩa, cập nhật hướng dẫn và xác nhận các dashboard phụ thuộc không bị đổi nghĩa.

Các sản phẩm khác nhau về tính năng và cấu hình. **Không giả định** một file theme hoặc bộ màu khai báo ở một công cụ sẽ tự đồng bộ sang ba công cụ còn lại; cần có bài kiểm tra đầu ra chung.

## 10. Kiểm thử tính nhất quán và khả năng tiếp cận

### 10.1. Ma trận nghiệm thu

| Tình huống kiểm thử | Kết quả cần quan sát |
|---|---|
| **Overview có đủ ba kênh** | WEB xanh, APP tím, PARTNER cam; tên và legend khớp |
| **Ẩn APP bằng filter** | WEB vẫn xanh, PARTNER vẫn cam; không tự đổi thứ tự màu |
| **Xem chart xu hướng** | Đúng 80/90/95, 65/85/110, 55/55/45; marker khác nhau và có nhãn kênh |
| **Xem actual vs target** | Đúng 95/100, 110/100, 45/60; target có ký hiệu và nhãn riêng |
| **Xem gap** | WEB −5, APP +10, PARTNER −15; mốc 0 rõ; tổng −10 |
| **Bỏ toàn bộ màu/in đen trắng** | Đọc được tên, số, hướng gap, dấu âm/dương |
| **Giả lập giảm phân biệt màu** | Các nhóm còn phân biệt qua nhãn/marker/kiểu nét |
| **Kiểm tương phản** | Chữ, thành phần thiết yếu và trạng thái đủ đọc trên nền thực tế |
| **Bàn phím / trình đọc màn hình** | Có đường truy cập tới số liệu và bối cảnh tương đương |
| **Hiển thị trên điện thoại** | Tiêu đề, đơn vị, KPI, legend và thao tác không bị cắt quan trọng |
| **Nguồn chưa đủ hoặc KPI N/A** | Có chữ mô tả trạng thái; không dùng màu hoặc số 0 giả |
| **Bản xuất Excel/PDF** | Nhãn, đơn vị, kỳ, mốc chốt và giới hạn sử dụng đi cùng bảng/biểu đồ |
| **Bộ lọc quyền** | Màu nhóm vẫn đúng, tổng và hướng dẫn phản ánh phạm vi được phép |
| **Refresh thất bại** | Không hiển thị dấu thời gian thất bại như lần cập nhật thành công |

Kiểm tương phản nên dùng **công cụ đo trên giao diện cuối cùng**, không chỉ đo các mã HEX trong một bảng thiết kế riêng.

### 10.2. Bài thử tác vụ với người dùng

Giao cho người chưa biết thiết kế ba nhiệm vụ:

1. “Trong tháng 11, kênh nào đạt mục tiêu và kênh nào thiếu nhiều nhất?”
2. “WEB là đường nào trong biểu đồ ba tháng khi chuyển sang bản in đen trắng?”
3. “250 triệu VND là của kỳ nào, dữ liệu được chốt và làm mới lúc nào?”

Người dùng phải trả lời được **APP vượt 10**, **PARTNER thiếu 15**, nhận diện WEB qua **nhãn/marker**, và đọc đúng **tháng 11**, **cutoff 05/12 06:30** và **refresh 07:32**. Nếu cần hướng dẫn miệng hoặc phải dò legend quá lâu, cải tiến vị trí nhãn, bố cục hoặc mã hóa bổ sung.

### 10.3. Không bỏ qua việc số liệu phải chính xác

Màu đẹp không sửa được lỗi mô hình dữ liệu. Đối soát:

- Tổng NET tháng 11: **95 + 110 + 45 = 250 triệu**.
- Tổng target: **100 + 100 + 60 = 260 triệu**.
- Tổng gap: **−5 + 10 − 15 = −10 triệu**.
- Attainment: **250/260 = 96,2%** sau làm tròn.
- Xu hướng tổng: **200 → 230 → 250 triệu** cho tháng 9–11.
- Thông tin ngày/chốt, version, phạm vi và quyền phải nhất quán giữa dashboard và bảng nguồn.

Không dùng nhãn “Tổng +10” nếu mã hóa màu/trục đang thể hiện gap **−10**. Bất kỳ đổi màu nào cũng không được che sự mâu thuẫn số học hoặc thay định nghĩa KPI.

## 11. Quản trị bảng màu và phiên bản báo cáo

### 11.1. Quy trình thay đổi màu và chú giải

Khi bổ sung một kênh mới hoặc thay thiết kế:

1. Xác định **mã nhóm nghiệp vụ ổn định** và các báo cáo đang sử dụng.
2. Chọn màu mới **phân biệt được** trong palette hiện có, kiểm cả nền sáng/tối và khả năng phân biệt màu.
3. Chốt **nhãn, thứ tự, marker/nét**, ý nghĩa trạng thái và quy tắc hiển thị dữ liệu trống.
4. Cập nhật bảng quy tắc chung và các template.
5. Kiểm mọi trang overview/detail, phiên bản mobile, report export và công cụ BI liên quan.
6. Thông báo cho người dùng nếu có đổi mã hóa đã quen thuộc, ghi phiên bản thiết kế và lý do.

Nếu brand guideline buộc dùng một màu chủ đạo, có thể dùng màu thương hiệu cho **điểm nhấn chung**, còn các kênh dùng palette phân biệt nhưng vẫn hài hòa. Không hy sinh khả năng đọc chỉ để mọi visual trông cùng một màu.

### 11.2. Vai trò và trách nhiệm

| Vai trò | Cần phê duyệt hoặc kiểm tra |
|---|---|
| **Business Metric Owner** | Định nghĩa Gap, Target, ý nghĩa đạt/không đạt và ngưỡng nghiệp vụ |
| **BI Designer/Developer** | Mã hóa màu, nhãn, legend, khả năng tiếp cận, các phiên bản trang |
| **Data Owner/Steward** | Mã kênh, dữ liệu trống, coverage, snapshot và số nguồn |
| **Chủ thiết kế thương hiệu / UX nếu có** | Palette, typography, độ tương phản và tính nhất quán |
| **Chủ bảo mật / Accessibility reviewer nếu có** | Quyền truy cập và đánh giá tiếp cận theo tiêu chuẩn phù hợp |
| **Business Consumer** | Kiểm thử đọc nhanh, hiểu đúng giá trị và hành động |

Trong nhóm nhỏ, vai trò có thể kiêm nhiệm, nhưng phải có **người chịu trách nhiệm cuối cùng** về ý nghĩa KPI và người kiểm đầu ra trực quan. Một thiết kế có thể tuân thủ quy tắc màu nhưng vẫn khó hiểu với người thật; kiểm thử tác vụ là bước bổ sung quan trọng.

## 12. Những sai lầm phổ biến và cách sửa

| Sai lầm | Hậu quả | Cách sửa |
|---|---|---|
| Màu WEB thay đổi khi ẩn APP | Người xem nhận diện nhầm chuỗi | Ánh xạ màu theo mã nhóm ổn định |
| Dùng màu cho kênh và cho “đạt” cùng lúc | Hai ý nghĩa cạnh tranh | Tách mã hóa danh mục và mã hóa gap/trạng thái |
| Chỉ dùng đỏ/xanh cho tốt/xấu | Người khó phân biệt màu không đọc được | Có dấu số, nhãn, vị trí, kiểu nét |
| Chữ cam sáng nhỏ trên nền trắng | Tương phản có thể không đủ | Dùng chữ tối, đo cặp màu thực tế |
| Dùng 15 màu cho 15 nhóm và legend dài | Người xem tốn công dò, khó phân biệt | Lọc, nhóm lại, direct labels, bảng |
| Tiêu đề ghi “Doanh thu” không có phạm vi | Nhầm chỉ số vận hành với kế toán/toàn công ty | Tên KPI, định nghĩa, nguồn và kỳ rõ |
| Thanh thực tế không có vạch 0 nhưng dùng chiều dài để so | Phóng đại khác biệt | Thiết kế trục phù hợp |
| Gap không ghi dấu +/− hoặc đơn vị | Không biết thiếu hay vượt bao nhiêu | Nhãn signed value và đơn vị |
| AVG tỷ lệ đạt target của từng kênh | Tổng phần trăm sai | Tính từ tổng actual/tổng target |
| Dùng ngày refresh thay cutoff | Người dùng nghĩ sự kiện tới giờ refresh đã được tính | Hiển thị các mốc thời gian riêng |
| Chỉ có tooltip, không có bảng hoặc nhãn | Người dùng bàn phím/cảm ứng khó đọc | Bổ sung nhãn, mô tả hoặc dữ liệu tương đương |
| Dữ liệu thiếu được tô xám nhưng không giải thích | Bị hiểu nhầm là bằng 0 hoặc bị loại | Hiển thị “Chưa xác nhận” và quy tắc rõ |
| Legend sắp xếp khác thứ tự chart | Dò nhầm nhóm | Đồng bộ legend/series hoặc gắn nhãn trực tiếp |
| Tự vẽ target tháng 9–10 khi không có dữ kiện | Suy luận sai mục tiêu lịch sử | Chỉ vẽ kỳ có target được phê duyệt |
| Palette chỉ kiểm trên màn hình lớn nền trắng | Mobile, dark mode và bản in khó hiểu | Kiểm đa thiết bị/chế độ và xuất file |
| Sửa bảng màu ở một trang nhưng bỏ trang khác | Dashboard mất nhất quán | Design token và regression checklist |

## 13. Bài tập tự luyện

Dùng **duy nhất dữ liệu tháng 9–11/2026 và target tháng 11 ở mục 7**, các kênh WEB, APP, PARTNER, cùng phạm vi và mốc chốt đã nêu.

**Câu 1.** Tính tổng Net After Refund từng tháng, tổng target tháng 11, gap tổng và attainment tổng. Có thể lấy trung bình số học attainment của ba kênh để thay tỷ lệ tổng không?

**Câu 2.** Kênh nào **thiếu target nhiều nhất** trong tháng 11? Nên dùng màu, vị trí, nhãn và đơn vị thế nào để người không phân biệt màu vẫn đọc được?

**Câu 3.** Thiết kế ba đường xu hướng 09–11/2026 sao cho khi bỏ màu người xem vẫn phân biệt được WEB/APP/PARTNER. Viết quy tắc màu và marker cho từng kênh.

**Câu 4.** Một trang dùng màu **xanh** cho WEB, nhưng khi lọc APP thì WEB tự thành **cam**. Đề xuất cách sửa trong thiết kế và bài kiểm thử hồi quy.

**Câu 5.** Một dashboard hiển thị **Target = 0** trong tháng 10, dù dữ liệu chỉ cung cấp target tháng 11. Người dùng có nên kết luận tháng 10 vượt mục tiêu vô hạn hay attainment là 100% không? Cách hiển thị đúng là gì?

**Câu 6.** Vì sao thông báo “Đã cập nhật 07:32 ngày 05/12” chưa đủ? Cần bổ sung ít nhất ba thông tin nào để người xem hiểu độ mới và phạm vi?

**Câu 7.** Nếu một kênh mới xuất hiện trong kỳ sau, làm thế nào để thêm nó mà không đổi màu ba kênh hiện có? Cần kiểm gì ở chế độ tương phản cao và bản in không màu?

**Câu 8.** Có thể kết luận nguyên nhân PARTNER giảm từ 55 xuống 45 triệu giữa tháng 10 và 11 chỉ từ biểu đồ đường không? Nếu không, câu chú thích đúng nên viết thế nào?

**Câu 9.** Một người dùng không dùng chuột mở biểu đồ Actual–Target có thông tin target chỉ trong tooltip. Hãy đề xuất hai cách cung cấp thông tin tương đương mà vẫn giữ bố cục dễ đọc.

### Gợi ý tự đối chiếu

1. Tổng theo tháng **200, 230, 250 triệu VND**; target tháng 11 **260 triệu**, gap **−10 triệu**, attainment **250/260 ≈ 96,2%**. Không AVG tỷ lệ 95%, 110%, 75%; phải tính từ **tổng tử số và tổng mẫu số**.
2. **PARTNER** thiếu **15 triệu VND**. Nên dùng thanh **bên trái mốc 0**, dấu **−15**, nhãn **PARTNER** và đơn vị **triệu VND**, màu chỉ là tín hiệu bổ sung.
3. Ví dụ: WEB **#0072B2 + marker tròn**, APP **#CC79A7 + marker vuông**, PARTNER **#E69F00 + marker tam giác**, có nhãn kênh trên trục/đầu đường và độ tương phản được kiểm tra. Không phụ thuộc duy nhất màu.
4. Ánh xạ **theo mã kênh**, không theo thứ tự series còn hiển thị. Kiểm trước/sau filter, khi sắp xếp, mở detail và xuất bản.
5. **Không.** Target tháng 10 **chưa được cung cấp**, không phải 0. Hiện “Chưa có mục tiêu”/N/A, không tính attainment hoặc gap so target cho kỳ đó.
6. Cần **kỳ nghiệp vụ 11/2026**, **cutoff 05/12/2026 06:30 UTC+07**, phạm vi **WEB/APP/PARTNER**, trạng thái **nguồn/quality chính thức**, thời điểm mart publish **07:20**, refresh **07:32**, verify **07:40** tùy mức chi tiết.
7. Tạo mã màu/marker **mới, khác các nhóm cũ**; giữ ba ánh xạ đã có. Kiểm cặp màu thực tế, trường hợp trùng độ sáng, nhãn trực tiếp, marker và bảng thay thế.
8. **Không đủ bằng chứng nhân quả.** Có thể viết “Net After Refund của PARTNER giảm từ **55 xuống 45 triệu VND** giữa 10 và 11/2026; cần dữ liệu bổ sung để xác định nguyên nhân”.
9. Thêm **nhãn target/vạch tham chiếu** trực tiếp trên biểu đồ hoặc **bảng số tương đương** có thể truy cập qua bàn phím/trình đọc màn hình. Tooltip không được là cách duy nhất để biết target.

### Checklist nghiệm thu màu, nhãn và chú giải

- [ ] Mỗi màu có **một ý nghĩa rõ ràng** theo loại dữ liệu; danh mục và trạng thái không bị trộn.
- [ ] Ánh xạ màu/marker cho WEB, APP, PARTNER **ổn định trên mọi trang và khi lọc**.
- [ ] Biểu đồ hiểu được khi bỏ màu nhờ nhãn, dấu −/+, vị trí hoặc kiểu nét.
- [ ] Đã đo tương phản của **chữ, thành phần đồ họa thiết yếu và trạng thái** trên nền thực tế.
- [ ] Trục, KPI, bảng và tooltip ghi **đúng đơn vị, kỳ, phạm vi, mẫu số và quy tắc làm tròn**.
- [ ] Legend giải thích **màu nhóm, kiểu Actual/Target và thang giá trị** khi cần.
- [ ] Chỉ dùng số 0 khi nguồn đã xác nhận không phát sinh; phân biệt **thiếu và N/A**.
- [ ] Dữ liệu tháng 11 được đối soát **250 actual, 260 target, −10 gap, 96,2% attainment**.
- [ ] Không tự tạo giá trị target hoặc mức chi tiết không tồn tại trong dữ liệu nguồn.
- [ ] Có **cutoff, thời điểm refresh, trạng thái chất lượng và giới hạn sử dụng**.
- [ ] Đã kiểm tra responsive, phóng to, chế độ tương phản cao, bản in không màu và đường truy cập không dùng chuột.
- [ ] Có bảng/mô tả bằng chữ tương đương cho thông tin quan trọng khi công cụ hỗ trợ.
- [ ] Đã chạy bài thử tác vụ với người dùng, kiểm tính nhất quán overview/detail và bản xuất.
- [ ] Quy tắc màu, nhãn, legend và phiên bản thiết kế có **người chịu trách nhiệm cập nhật**.

**Ghi nhớ:** Trực quan hóa dễ tiếp cận không có nghĩa bỏ hết màu sắc; đó là cách dùng màu **có mục đích**, nhất quán với ý nghĩa KPI, đồng thời cung cấp **nhãn, ký hiệu, đơn vị, vạch tham chiếu, bảng số và hướng dẫn** để mọi người đọc đúng thông tin. Khi biểu đồ vẫn rõ ràng trong bản in đen trắng, ở màn hình nhỏ và với dữ liệu thiếu, dashboard có cơ hội cao hơn để hỗ trợ những quyết định kinh doanh chính xác.
