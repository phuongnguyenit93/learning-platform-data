# Kết hợp tooltip, chú thích và giải thích ngữ cảnh

## 1. Vì sao dashboard đúng số vẫn có thể dẫn đến quyết định sai?

Một bảng điều khiển (dashboard) có thể trình bày **doanh thu tháng 11 là 1.380 triệu VND** và một biểu đồ kênh bán, nhưng người xem vẫn có thể đặt ra những câu hỏi chưa được trả lời: Đây là doanh thu gộp hay thuần? Đã trừ hoàn tiền chưa? So với kỳ nào? Tỷ trọng WEB đang tính trên tổng công ty hay chỉ các kênh được lọc? Số liệu đã chốt hay mới tải đến giữa tháng?

Nếu không giải thích các điều kiện đó, người dùng có thể hiểu sai kết quả dù SQL và biểu đồ không hề sai phép cộng. Trong **BUSINESS_INTELLIGENCE**, một dashboard phục vụ quyết định kinh doanh phải phối hợp **chỉ số chuẩn hóa, mô hình dữ liệu, đối soát số, trực quan hóa và ngữ cảnh giải thích**. Có thể triển khai trên Excel, Power BI, Tableau hoặc Looker, nhưng công cụ không thể tự suy ra định nghĩa nghiệp vụ chưa được xác nhận.

Ba phương tiện hỗ trợ nhau:

- **Tooltip:** thông tin chi tiết xuất hiện khi người dùng tương tác với một điểm, hàng hoặc vùng biểu đồ. Nó trả lời “**Điểm đang xem là gì, giá trị và phép so sánh của chính điểm đó ra sao?**”.
- **Chú thích (annotation/footnote):** thông tin đặt cạnh biểu đồ hoặc ở vị trí gắn với sự kiện. Nó trả lời “**Điều kiện nào hoặc thay đổi nào cần được hiểu trước khi diễn giải hình ảnh này?**”.
- **Giải thích ngữ cảnh (contextual explanation):** văn bản, trạng thái và metadata về KPI, bộ lọc, kỳ, phạm vi, mục tiêu, nguồn và độ mới. Nó trả lời “**Tôi đang nhìn phần nào của dữ liệu và có thể tin/so sánh con số đến mức nào?**”.

Sau bài học thuộc chương **Bảng điều khiển**, người học có thể:

1. Phân biệt vai trò tooltip, chú thích, tiêu đề động và phần mô tả KPI; tránh dùng một thành phần để gánh mọi thông tin.
2. Thiết kế hệ thống thông tin theo lớp: **đọc nhanh → xem chi tiết → truy vết định nghĩa/nguồn**, không bắt người dùng phải hover mới thấy điều quan trọng.
3. Hiển thị đúng chỉ số, đơn vị, mốc so sánh, mẫu số, bộ lọc, tình trạng dữ liệu và giới hạn suy luận.
4. Tạo tooltip thay đổi an toàn theo filter, drill-down và quyền truy cập mà không làm sai tỷ trọng hay số kỳ trước.
5. Bổ sung chú thích có căn cứ cho sự kiện, số tạm tính, thay đổi quy tắc và điểm bất thường mà không khẳng định nhân quả quá mức.
6. Đặt tiêu chí kiểm thử cho desktop, touch, bàn phím, trình đọc màn hình và nhiều công cụ BI.

## 2. Ba lớp thông tin: cái gì luôn thấy, cái gì chỉ hiện khi cần?

Thiết kế tốt không đồng nghĩa càng nhiều chữ càng tốt. **Mỗi lớp thông tin phục vụ một nhiệm vụ đọc khác nhau**.

| Lớp | Nên hiển thị | Cách thể hiện thích hợp | Vì sao |
| --- | --- | --- | --- |
| **Luôn nhìn thấy** | Tên KPI, đơn vị, kỳ, giá trị chính, trạng thái chốt/tạm tính, phạm vi lọc quan trọng | Tiêu đề, nhãn trục, KPI card, filter summary, cảnh báo ngắn | Không được giấu điều kiện quyết định cách hiểu số liệu |
| **Khi xem điểm dữ liệu** | Giá trị chính xác, so sánh kỳ trước, delta, tỷ lệ, phần đóng góp, mẫu số liên quan | Tooltip ngắn gọn khi hover/focus/tap hoặc bảng chi tiết | Giúp soi điểm mà không làm biểu đồ quá tải |
| **Khi cần kiểm chứng** | Định nghĩa KPI, công thức, grain, nguồn, ngày chốt, chính sách NULL, người quản trị | Trang glossary/metric detail, drill-through, chú thích phương pháp, metadata | Giúp kiểm toán và giải thích chênh lệch |

**Nguyên tắc:** thông tin **có thể đảo ngược cách hiểu của biểu đồ** phải xuất hiện ở lớp luôn thấy, hoặc có dấu hiệu rõ ngay trên biểu đồ. Ví dụ “tháng hiện tại chưa nạp đủ” không được chỉ đặt trong tooltip mà người xem trên điện thoại hoặc ảnh chụp màn hình có thể không mở được.

### 2.1. Tooltip không phải một bảng báo cáo thứ hai

Một tooltip hữu ích thường ưu tiên **3–5 thông tin gần nhất với thao tác**: tên điểm, giá trị, đơn vị, biến động và một yếu tố bối cảnh cần thiết. Nếu cần hàng chục cột hoặc giải thích dài, nên chuyển phần đó sang **trang chi tiết, drill-through hoặc bảng đi kèm**, thay vì tạo cửa sổ hover che cả biểu đồ.

Ví dụ tooltip cho một cột biểu đồ:

> **WEB · Tháng 11/2026**  
> Doanh thu thuần: **360 triệu VND**  
> So tháng 10: **−40 triệu (−10%)**  
> Tỷ trọng trong tổng công ty: **26,09%**  
> Dữ liệu: **Đã đối soát đủ kỳ**

Ngay dưới biểu đồ, chú thích thường trực vẫn phải nêu: **“Doanh thu đơn hoàn tất, chưa VAT, đã trừ hoàn/giảm trừ; kỳ theo giờ Việt Nam.”** Người xem không cần mở từng tooltip để biết mọi cột đều dùng cùng một định nghĩa.

### 2.2. Phân biệt nội dung cố định, nội dung phụ thuộc filter

Một số thông tin **cố định theo hợp đồng KPI** (định nghĩa doanh thu thuần, nguồn chủ quản, quy tắc tính ngày). Thông tin khác **phụ thuộc lựa chọn hiện tại** (kênh, vùng, kỳ, tỷ trọng, kỳ so sánh). Nhập cứng văn bản “Tỷ trọng toàn công ty” trong tooltip khi người dùng đã lọc còn hai kênh có thể làm nó sai, dù tỷ lệ được tính đúng trên hai kênh đang hiện.

Thiết kế cần xác định:

- **Scope:** toàn doanh nghiệp, đơn vị được cấp quyền hay tập đang được chọn?
- **Filter context:** bộ lọc nào ảnh hưởng tới tử số, mẫu số và kỳ tham chiếu?
- **Comparison context:** kỳ trước có cùng phạm vi, định nghĩa KPI và điều kiện hoàn tất không?
- **Permission context:** người xem có được truy cập chi tiết nguồn hay chỉ dữ liệu tổng hợp?

## 3. Các loại chú thích và khi nên sử dụng

Chú thích không chỉ là dấu sao (*). Nó giúp người dùng đọc được bối cảnh mà đường, cột hoặc màu không truyền đạt.

| Loại chú thích | Ví dụ | Vị trí nên cân nhắc |
| --- | --- | --- |
| **Định nghĩa/chính sách** | “Doanh thu thuần chưa VAT, đã trừ hoàn hợp lệ” | Dưới KPI hoặc biểu đồ, liên kết tới glossary |
| **Đơn vị/thang đo** | “Đơn vị: triệu VND; tăng trưởng: %; tỷ trọng: %” | Tiêu đề trục, subtitle hoặc nhãn bảng |
| **Kỳ và mốc so sánh** | “11/2026 so 10/2026; hai kỳ đã chốt” | Phụ đề biểu đồ và filter summary |
| **Chất lượng dữ liệu** | “Ngày 30/11 chưa hoàn tất – số kỳ tạm tính” | Cảnh báo cạnh KPI, không chỉ tooltip |
| **Sự kiện có căn cứ** | “Ngày 15/11 thay đổi chính sách vận chuyển” | Đánh dấu tại vị trí tương ứng trên trục thời gian |
| **Thay đổi định nghĩa** | “Từ 01/11 đổi cách phân bổ hoàn tiền; kỳ cũ không trực tiếp so sánh” | Đường mốc/ghi chú cố định gần biểu đồ |
| **Nguồn và thời điểm cập nhật** | “ERP + dữ liệu hoàn; chốt 30/11 23:59 ICT” | Metadata hoặc footer chung; trạng thái nguồn chậm cần hiển thị nổi bật |
| **Giới hạn phương pháp** | “Các nhóm chiến dịch có thể chồng lấn, không cộng thành tổng người dùng” | Ghi chú gần biểu đồ hoặc trang định nghĩa |

Chú thích về một sự kiện chỉ nói rằng sự kiện **đã xảy ra gần thời điểm biến động**. Không tự viết “Doanh thu tăng *vì* đổi chính sách” trừ khi có phân tích nhân quả đủ căn cứ. Cách viết an toàn là **“Chính sách vận chuyển thay đổi ngày 15/11; kiểm tra thêm tác động”**.

### 3.1. Chú thích có ba mức ưu tiên

1. **Bắt buộc để không hiểu sai:** trạng thái chưa chốt, đơn vị, mẫu số thay đổi, thay đổi định nghĩa. Phải nhìn thấy mà không cần tương tác.
2. **Giúp lý giải biến động:** sự kiện, triển khai chương trình, lần đóng cửa, thay đổi nguồn. Gắn đúng vị trí và dẫn tới bằng chứng khi có.
3. **Chi tiết tham khảo:** công thức SQL, data lineage, tên bảng vật lý, kiểm thử đầy đủ. Đưa sang trang thông tin hoặc liên kết có kiểm soát.

Chỉ một vài chú thích quan trọng nên được gắn trực tiếp lên đồ thị. Quá nhiều đường đánh dấu hoặc nhãn dài sẽ che mất dữ liệu; có thể dùng ghi chú tổng hợp theo kỳ và drill vào danh sách sự kiện.

## 4. Hợp đồng nội dung cho tooltip và chú thích

Trước khi cấu hình giao diện, nhóm BI nên thống nhất **bảng đặc tả** để tooltip không lệch giữa nhiều biểu đồ:

| Trường | Nội dung bắt buộc hoặc điều kiện hiển thị | Ví dụ |
| --- | --- | --- |
| `metric_id` / tên | Dùng cùng KPI được quản trị | `net_revenue_vnd` / Doanh thu thuần |
| `period` | Kỳ và thời gian nghiệp vụ | Tháng 11/2026, UTC+7 |
| `entity` | Điểm đang xem: kênh, vùng, cửa hàng | WEB |
| `value`, `unit` | Số đúng đơn vị, mức làm tròn nhất quán | 360 triệu VND |
| `reference_period` | Kỳ dùng so sánh, cùng phạm vi | Tháng 10/2026 |
| `absolute_delta` | Giá trị hiện tại trừ kỳ trước | −40 triệu VND |
| `relative_delta` | Delta chia giá trị kỳ trước khi mẫu số hợp lệ | −10% |
| `share`, `share_scope` | Tỷ trọng và **mẫu số nào** | 26,09% tổng ba kênh toàn công ty |
| `target`, `target_version` | Mục tiêu đã duyệt cùng kỳ/đối tượng | 420 triệu VND của WEB |
| `coverage_status` | Kỳ đủ dữ liệu, tạm tính hay thiếu nguồn | COMPLETE |
| `data_as_of`, `refreshed_at` | Nguồn chốt tới đâu, pipeline mới nạp khi nào | 30/11 23:59; 01/12 07:30 ICT |
| `definition_link` | Đường dẫn tới định nghĩa, nguồn gốc và ngoại lệ | KPI glossary |

Không nhất thiết hiển thị đủ 12 trường trong một tooltip. Quan trọng là **hợp đồng nêu rõ trường nào được dùng ở đâu**, thông tin nào cố định trong ghi chú và thông tin nào thay đổi theo tương tác.

### 4.1. Nhận diện mẫu số và điều kiện tính

- **Tỷ trọng**: `doanh_thu_kênh / tổng_doanh_thu_trong_phạm_vi`; phải nêu rõ phạm vi bị tác động bởi filter nào.
- **MoM**: `(tháng_hiện_tại − tháng_trước) / tháng_trước`, chỉ dùng khi kỳ trước có giá trị hợp lệ khác 0 và cả hai kỳ đã đủ.
- **Tỷ lệ hoàn thành mục tiêu**: `thực_tế / mục_tiêu`, cần mục tiêu đã được duyệt và lớn hơn 0 trong ví dụ doanh thu.
- **Đóng góp vào tăng trưởng tổng**: `delta_kênh / tổng_kỳ_trước`; khi hiển thị theo dạng phần trăm, đó là **điểm phần trăm đóng góp**, khác tăng trưởng riêng kênh.
- **Không xác định**: nếu mẫu số bằng 0, không có kế hoạch hoặc kỳ chưa chốt, ghi `Không tính được`/`Chưa đủ dữ liệu`, không tự gán 0%.

Đối với tỷ lệ âm và mức tăng có dấu, đặt dấu **+** hoặc **−** cạnh giá trị. Đừng để màu đỏ/xanh trở thành nguồn thông tin duy nhất, vì ý nghĩa màu có thể khác theo văn hóa hoặc người dùng không phân biệt được màu.

## 5. Ví dụ xuyên suốt: dashboard doanh thu ba kênh

**Tình huống giả định để học tập.** Một chuỗi bán lẻ quản lý kênh `WEB`, `STORE`, `PARTNER`. Hai tháng **10 và 11/2026** đã hoàn tất và đối soát, dùng cùng phạm vi, một đơn thuộc đúng một kênh. KPI là **doanh thu thuần của đơn hoàn tất**, chưa VAT và đã trừ hoàn/giảm trừ hợp lệ, đơn vị **triệu VND**. Thời gian theo `Asia/Ho_Chi_Minh`.

| Kênh | Tháng 10 | Tháng 11 | Mục tiêu tháng 11 |
| --- | ---: | ---: | ---: |
| WEB | 400 | 360 | 420 |
| STORE | 600 | 750 | 710 |
| PARTNER | 200 | 270 | 270 |
| **Tổng** | **1.200** | **1.380** | **1.400** |

Cả ba kênh đều đủ dữ liệu. Theo giả định của ví dụ, `data_as_of` là **30/11/2026 23:59 ICT** và `last_successful_refresh` là **01/12/2026 07:30 ICT**. Đây là **hai thời điểm có chức năng khác nhau**, không thay thế cho nhau.

### 5.1. Tính giá trị để đưa vào biểu đồ và tooltip

| Kênh | Delta MoM (triệu VND) | MoM | Tỷ trọng tháng 11 | Hoàn thành mục tiêu | Chênh mục tiêu |
| --- | ---: | ---: | ---: | ---: | ---: |
| WEB | **−40** | **−10%** | **26,09%** | **85,71%** | **−60** |
| STORE | **+150** | **+25%** | **54,35%** | **105,63%** | **+40** |
| PARTNER | **+70** | **+35%** | **19,57%** | **100%** | **0** |
| **Tổng** | **+180** | **+15%** | **100%** | **98,57%** | **−20** |

Các phép kiểm tra:

- Tăng trưởng tổng: `(1.380−1.200)/1.200 = 15%`; ba delta `−40 + 150 + 70 = +180`.
- Tỷ trọng WEB trong tổng toàn công ty: `360/1.380 ≈ 26,09%`; tháng 10 `400/1.200 ≈ 33,33%`; thay đổi tỷ trọng **−7,25 điểm phần trăm** (tính trên số chưa làm tròn).
- Tỷ lệ hoàn thành của WEB: `360/420 ≈ 85,71%`; của STORE: `750/710 ≈ 105,63%`.
- Toàn doanh nghiệp: `1.380/1.400 ≈ 98,57%`, **không lấy trung bình giản đơn** ba tỷ lệ kênh; hụt kế hoạch `1.380−1.400=−20` triệu.

**Nhận định quan trọng:** doanh thu tăng **15%** nhưng vẫn **chưa đạt 100% kế hoạch**. STORE tăng mạnh nhất về giá trị tuyệt đối (+150 triệu), còn WEB giảm 40 triệu và hụt kế hoạch 60 triệu. Đặt **thẻ KPI tổng** cạnh biểu đồ **đóng góp tăng trưởng theo kênh** sẽ giúp người đọc không chỉ nhìn tỷ lệ tổng.

### 5.2. Tooltip nên nói gì về cột WEB?

**Phiên bản gọn cho điểm WEB tháng 11:**

> **WEB · 11/2026**  
> Doanh thu thuần: **360 triệu VND**  
> So 10/2026: **−40 triệu (−10%)**  
> Trong tổng công ty: **26,09%**  
> Dữ liệu: **đã đối soát đủ kỳ**

Tooltip **không** cần lặp một đoạn giải thích dài về VAT, nhưng dashboard có **chú thích cố định** gần biểu đồ: “Doanh thu thuần đơn hoàn tất, chưa VAT; hai tháng đã chốt, múi giờ Việt Nam”. Một nút/liên kết **Xem định nghĩa KPI** có thể mở trang chứa công thức và nguồn, nếu ứng dụng hỗ trợ.

**Khi người dùng cần chi tiết hơn**, trang drill-through cho WEB có thể hiển thị mục tiêu **420 triệu**, tỷ lệ hoàn thành **85,71%**, mức thiếu **60 triệu**, nhóm sản phẩm, trạng thái đơn, độ mới và nguồn. Tránh nhồi mọi thông tin vào một tooltip che mất phần còn lại của trang.

### 5.3. Filter làm thay đổi tỷ trọng dù doanh thu WEB không đổi

Giả sử người dùng chọn **chỉ WEB và STORE** thay vì cả ba kênh. Khi đó:

- Doanh thu WEB vẫn là **360 triệu VND** trong ví dụ.
- Tổng của hai kênh được chọn là `360 + 750 = 1.110 triệu`.
- **Tỷ trọng WEB trong lựa chọn** là `360/1.110 ≈ 32,43%`, **không phải 26,09%**.
- Nếu báo cáo vẫn yêu cầu **tỷ trọng WEB trong toàn công ty**, phải giữ mẫu số `1.380` theo chính sách và hiển thị rõ nhãn “% tổng công ty”.

**Sai phổ biến:** tooltip hiển thị `32,43%` do measure tính theo bộ lọc, nhưng chữ cố định bên cạnh ghi “chiếm 26,09% tổng công ty”, hoặc tooltip tiếp tục gọi tỷ trọng đã lọc là “toàn công ty”. Cách sửa là xác định rõ **tỷ trọng trong phần đang chọn** và **tỷ trọng trên toàn bộ phạm vi được phép xem**, có nhãn riêng nếu cần cả hai.

Không tự dùng bộ lọc “bỏ hết filter” để khôi phục tổng toàn công ty khi người dùng bị giới hạn quyền theo vùng. Quyền truy cập phải tiếp tục được thực thi ở nguồn/mô hình; nếu toàn công ty vượt phạm vi được phép, không nên hiển thị tỷ trọng đó như thể người dùng được quyền xem đầy đủ.

### 5.4. Chú thích về sự kiện và mức chắc chắn

Giả sử log vận hành **xác nhận** chương trình miễn phí giao hàng bắt đầu 15/11/2026. Trên biểu đồ đường theo ngày, có thể thêm đường mốc với chú thích:

> **15/11:** Bắt đầu chương trình miễn phí giao hàng; cần kiểm tra thay đổi số đơn và giá trị đơn theo nhóm tham gia.

Không được viết “**Miễn phí giao hàng làm STORE tăng 150 triệu**” nếu chưa có thiết kế đo tác động. Hơn nữa, chương trình áp cho kênh nào cũng phải xác minh trước khi gắn sự kiện lên đúng biểu đồ. Với biến động cả tháng, cần xem xu hướng trước/sau, mùa vụ và các yếu tố đồng thời.

## 6. Thiết kế tooltip theo loại biểu đồ

Mỗi loại biểu đồ đặt một câu hỏi, vì vậy nội dung tooltip nên ưu tiên phép tính **tương ứng**:

| Loại biểu đồ | Nội dung tooltip nên ưu tiên | Điều dễ bị hiểu sai |
| --- | --- | --- |
| **Cột doanh thu theo kênh** | Kênh, kỳ, doanh thu, chênh kỳ trước, trạng thái dữ liệu | Chỉ hiện giá trị nhưng không cho biết định nghĩa và đơn vị |
| **Cột chồng 100%** | Tên nhóm, tỷ trọng %, doanh thu tuyệt đối, tổng mẫu số | Hai kỳ cột đều cao 100% dù doanh thu tổng khác nhau |
| **Waterfall** | Delta có dấu và đóng góp vào thay đổi tổng; mức đầu/cuối | Nhầm delta có dấu với doanh thu hiện tại hoặc coi mọi delta là nguyên nhân |
| **Đường theo ngày** | Ngày chính xác, giá trị, đã chốt/tạm tính, mốc so sánh nếu đủ | Nối qua ngày thiếu thành một đường liên tục giả |
| **Bản đồ** | Địa bàn, KPI, đơn vị, thời kỳ và phạm vi địa lý | Nhầm giá trị tuyệt đối với tỷ lệ khi địa bàn có quy mô khác nhau |
| **Phễu chuyển đổi** | Số lượng tại bước, mẫu số, tỷ lệ từ bước trước/từ đầu, kỳ và cohort | So các bước có tập người hoặc cửa sổ theo dõi không tương đương |
| **Bảng/heatmap** | Tên hàng/cột, giá trị, cách tính màu hoặc ngưỡng cảnh báo | Màu mạnh bị hiểu là giá trị lớn dù thang đo đã đổi |

### 6.1. Các nguyên tắc tương tác

- **Gắn đúng điểm đang xem:** tooltip của WEB–11/2026 không được vô tình hiển thị số tháng 10 vì ngữ cảnh bị giữ sau khi drill.
- **Không che chính dữ liệu:** vị trí và kích thước hợp lý, có thể di chuyển theo con trỏ hoặc cố định vào cạnh vùng chart tùy công cụ.
- **Không nhấp nháy/lặp nội dung:** tránh tooltip biến mất ngay khi người dùng đưa chuột đến liên kết hoặc cần đọc vài dòng.
- **Không giấu hành động thiết yếu chỉ trong hover:** cần đường khác cho màn hình cảm ứng hoặc điều hướng bàn phím.
- **Không dùng HTML/URL từ dữ liệu nguồn chưa được kiểm soát** để dựng tooltip; chống chèn nội dung không tin cậy, và không đưa token hoặc PII vào tooltip/log.
- **Kiểm tra khả năng đọc trên nền sáng/tối:** chữ nhỏ, bóng đổ và độ tương phản thấp làm chi tiết không dùng được.

Tooltip có thể là một biểu đồ con (*viz in tooltip*) trong một số công cụ, nhưng phải giữ **đúng bộ lọc điểm hiện tại và giới hạn quyền**. Nếu giá trị cấp con cộng lại không bằng cấp trên vì có sự kiện nhiều–nhiều, cần chú thích phương pháp thay vì đưa một biểu đồ mini gây tin tưởng sai.

## 7. Chú thích trên biểu đồ theo thời gian

Đường thời gian thường có nhiều thông tin “ngoài số” như thay đổi chính sách, khai trương cửa hàng, sửa quy tắc đo, ngày khuyến mại hoặc đứt nguồn dữ liệu. Một chú thích hữu ích phải thỏa **ba điều kiện**:

1. **Có mốc rõ ràng:** ngày/giờ trong cùng múi giờ và thang thời gian với dữ liệu.
2. **Có nguồn bằng chứng:** sự kiện được xác nhận, không dựa vào phỏng đoán.
3. **Không vượt mức suy luận:** mô tả sự kiện, không tự khẳng định nó gây ra biến động khi chưa kiểm chứng.

Ví dụ:

| Cách viết | Đánh giá | Phiên bản nên dùng |
| --- | --- | --- |
| “Doanh số giảm vì đổi chính sách” | Khẳng định nhân quả chưa có bằng chứng | “Chính sách giá thay đổi ngày 12/11; cần đánh giá tác động” |
| “Dữ liệu ngày 30/11 bằng 0” | Có thể che lỗi nạp | “Ngày 30/11 chưa hoàn tất – chưa công bố số cuối” |
| “Mục tiêu tăng mạnh” | Thiếu số và đơn vị | “Mục tiêu tháng 11 tăng từ 1.300 lên 1.400 triệu VND (+7,69%)” nếu nguồn kế hoạch xác nhận |
| “Điểm gãy” | Không biết gãy theo quy tắc nào | “Từ 01/11 thay quy tắc ghi nhận hoàn tiền; các kỳ trước/sau cần đối chiếu định nghĩa” |

Trong biểu đồ có nhiều sự kiện cùng thời điểm, gom các mốc vào bảng “Sự kiện kỳ này” hoặc mở chi tiết từ một nhãn ngắn. Chỉ gắn lên trực quan những sự kiện thực sự liên quan tới **phạm vi đang chọn**; sự kiện của cửa hàng S01 không nên xuất hiện như lời giải thích mặc định cho mọi vùng.

### 7.1. Kết hợp tiêu đề giải thích, chú thích và tooltip

Một cấu trúc trang ví dụ:

```mermaid
flowchart TB
    A["Tiêu đề động: Doanh thu thuần +15% MoM, chưa đạt mục tiêu"] --> B["Thanh phạm vi: Toàn công ty | 11/2026 so 10/2026 | COMPLETE"]
    B --> C["KPI tổng: 1.380 triệu / Mục tiêu 1.400"]
    C --> D["Biểu đồ: doanh thu và delta theo WEB, STORE, PARTNER"]
    D --> E["Tooltip điểm: giá trị + delta + tỷ trọng trong đúng mẫu số"]
    D --> F["Chú thích cố định: định nghĩa KPI, đơn vị, mốc chốt"]
    E --> G["Drill-through: công thức, chi tiết kỳ, nguồn, owner"]
    F --> G
    G --> H["Quyết định: điều tra WEB giảm 40 triệu"]
```

Khi một filter đổi từ **toàn công ty** sang **WEB + STORE**, thanh phạm vi và nhãn tỷ trọng phải đổi cùng dữ liệu. Tiêu đề không được giữ “toàn công ty” trong khi thẻ KPI đang thể hiện tập kênh được chọn.

## 8. Độ mới, dữ liệu thiếu và trạng thái chốt phải nhìn thấy

Một dashboard thường kết hợp ERP, CRM, kế toán và dữ liệu số. Các nguồn có thể cập nhật ở thời điểm khác nhau. **Lần làm mới giao diện thành công** không chứng minh dữ liệu nghiệp vụ đã đầy đủ tới cùng mốc.

| Thuộc tính | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| `business_period` | Kỳ nghiệp vụ được đo | Tháng 11/2026 |
| `data_as_of` | Nguồn đã bao phủ/đối soát tới thời điểm nào | 30/11 23:59 ICT |
| `last_successful_refresh` | Pipeline hoặc mô hình làm mới thành công khi nào | 01/12 07:30 ICT |
| `coverage_status` | Trạng thái đủ dữ liệu | COMPLETE, INCOMPLETE, MISSING_CONTROL |
| `metric_version` | Phiên bản định nghĩa KPI | `net_revenue_v1` |
| `target_version` | Phiên bản kế hoạch được duyệt | `plan_2026_11_final` |

### 8.1. Ba trường hợp phải hiện khác nhau

1. **Có giao dịch và kỳ đã chốt:** hiển thị giá trị cùng tooltip so sánh bình thường.
2. **Không có giao dịch nhưng kỳ đã được chứng nhận đầy đủ:** cho phép hiển thị **0** đối với KPI dạng luồng (số đơn, doanh thu theo định nghĩa).
3. **Chưa có bằng chứng hoàn tất:** hiển thị **“Chưa đủ dữ liệu”**, `NULL/BLANK` hoặc trạng thái tạm tính theo chính sách; **không tự ép thành 0**.

Ví dụ, nếu tháng 11 đã tải tới 20/11 nhưng chưa hoàn tất, không ghi “Doanh thu tháng 11 giảm 30%” như kết quả cuối kỳ. Nên hiển thị “**Tạm tính đến 20/11**”, và nếu cần so sánh thì so với khoảng tương đương đã hoàn tất của kỳ trước, kèm chú thích rõ cách lấy ngày.

**Vị trí hiển thị:** trạng thái chưa đủ phải nằm cạnh KPI, trên biểu đồ hoặc thanh trạng thái của trang, không bị giấu trong hover. Với ảnh chụp màn hình được gửi qua email, người nhận vẫn phải thấy chữ “Tạm tính” và thời điểm dữ liệu.

### 8.2. Khi thay đổi định nghĩa KPI

Nếu từ tháng 11 bộ phận tài chính thay cách phân bổ khoản hoàn, có thể không so trực tiếp với tháng 10 theo công thức cũ. Lúc này tooltip cần nêu phiên bản metric, nhưng **chú thích cố định** cũng phải cảnh báo tính so sánh:

> “Từ 11/2026 áp dụng quy tắc hoàn tiền mới. Chênh lệch so tháng 10 chỉ được công bố khi hai kỳ đã được tính theo định nghĩa tương thích hoặc có bảng đối chiếu.”

Không sửa âm thầm nhãn hoặc dùng biểu đồ nối liền hai định nghĩa như một chuỗi đồng nhất. Khi đã tái trình bày số kỳ cũ, cần ghi mốc tái xử lý và phiên bản mới.

## 9. Công cụ triển khai: giữ ngữ nghĩa đồng nhất

Các công cụ BI hỗ trợ tooltip và chú thích ở mức khác nhau. Không nên dựa vào một hiệu ứng giao diện riêng của một nền tảng để mang **thông tin bắt buộc**.

### 9.1. Excel

Trong Excel, có thể tạo PivotTable/PivotChart theo kênh và kỳ, đặt **tiêu đề + ghi chú cố định ngay cạnh biểu đồ**, dùng nhãn dữ liệu để nêu số chính. Khả năng chỉnh nội dung khi hover phụ thuộc loại biểu đồ và phiên bản Excel; không mặc định có cơ chế custom tooltip giống Power BI.

Nếu cần chi tiết phong phú, đặt **bảng giải thích theo điểm hoặc liên kết tới sheet “Định nghĩa KPI”** có bộ lọc/slicer tương ứng. Khi xuất PDF hoặc chụp hình, các chú thích cốt lõi vẫn phải xuất hiện vì người nhận không có hover. Tránh lưu mô tả KPI ở comment cá nhân mà không có quy trình quản trị phiên bản.

### 9.2. Power BI

Power BI có thể dùng tooltip mặc định, trang **report-page tooltip** và measure DAX động theo filter context. Thiết kế có thể gồm thẻ giá trị, MoM, tỷ trọng, trạng thái nguồn và liên kết đi tới trang giải thích, tùy khả năng cấu hình bản báo cáo.

Ví dụ DAX **minh họa** trên mô hình đã có `[Doanh thu]`, `[Doanh thu kỳ trước]` và `[Kỳ dữ liệu hoàn tất]` (measure boolean do lớp kiểm soát cung cấp); tên bảng trường là giả định:

```dax
MoM % =
VAR CurrentComplete = [Kỳ dữ liệu hoàn tất]
VAR CurrentRevenue = [Doanh thu]
VAR PreviousRevenue = [Doanh thu kỳ trước]
RETURN
IF(
    CurrentComplete = TRUE()
        && NOT ISBLANK(CurrentRevenue)
        && NOT ISBLANK(PreviousRevenue)
        && PreviousRevenue > 0,
    DIVIDE(CurrentRevenue - PreviousRevenue, PreviousRevenue),
    BLANK()
)

Nhãn kênh tooltip =
SELECTEDVALUE('DimChannel'[ChannelName], "Nhiều kênh / toàn phạm vi")

Nhãn MoM tooltip =
IF(
    ISBLANK([MoM %]),
    "Chưa đủ dữ liệu hoặc không có nền so sánh",
    FORMAT([MoM %], "+0.0%;-0.0%;0.0%")
)
```

**Điều kiện:** measure `[Kỳ dữ liệu hoàn tất]` phải kiểm tra **cả kỳ hiện tại và kỳ tham chiếu** theo định nghĩa MoM, hoặc có measure riêng cho kỳ trước. Đoạn DAX không tự kiểm tra nguồn nếu measure trạng thái trả sai. `SELECTEDVALUE` không đảm bảo một nhóm được chọn khi người dùng lọc nhiều kênh; trường hợp này cần nhãn tổng quát hoặc tóm tắt lựa chọn riêng. `FORMAT` trả **text**, nên chỉ dùng cho nhãn, không thay thế measure số để tính toán và sắp xếp.

**Đối với tỷ trọng**, phải quyết định filter nào được giữ/bỏ trước khi viết DAX mẫu số. Việc dùng `ALL` hoặc `REMOVEFILTERS` có thể đổi mẫu số và không được bỏ qua bảo mật theo vai trò. Kiểm tra kết quả trong ngữ cảnh một điểm, nhiều điểm, drill và bookmark.

### 9.3. Tableau

Tableau cho phép tùy chỉnh nội dung **Tooltip** trên marks và, trong những bố cục hỗ trợ, nhúng một visualization nhỏ vào tooltip. Cần xác nhận scope của table calculation như `Percent of Total` sau các filter, phép chia theo partition và cách truyền filter từ mark hiện tại sang phần hiển thị chi tiết.

Chú thích cố định hoặc annotation nên có đơn vị, kỳ và nguồn; sự kiện theo ngày phải được đặt đúng trục thời gian. Khi một mark đại diện cho nhiều bản ghi, tooltip không được lấy tùy tiện một giá trị `MIN/MAX` rồi gọi đó là trạng thái chung. Hãy tính một measure/field trạng thái ở đúng grain và kiểm tra phép cộng chi tiết–tổng.

### 9.4. Looker

Trong Looker, tập dữ liệu và measure nên được định nghĩa trong semantic model để giữ cách tổng hợp và join nhất quán. Tooltip của visualization có thể hiển thị thông tin theo field đã cấu hình; khả năng tùy biến sâu phụ thuộc loại visualization và phiên bản/sản phẩm. Khi cần mô tả dài, nên dùng **text tile, subtitle, mô tả field hoặc liên kết Explore/chi tiết** thay vì giả định mọi loại chart đều hỗ trợ rich tooltip tùy ý.

Đặc biệt phải kiểm tra trường hợp người dùng lọc Explore hoặc dashboard: tỷ trọng `% of total` có thể thay vì tổng hàng hiển thị khác tổng công ty. Text tile cần nói rõ bộ lọc đang hoạt động hoặc dùng nhãn có phạm vi cố định đã được quản trị.

## 10. SQL chuẩn bị dữ liệu để tooltip không phải tự tính lại KPI

Một cách giảm sai khác giữa công cụ là chuẩn bị **bảng semantic có grain đúng**. Ví dụ, giả định bảng `mart_channel_month` có một dòng cho mỗi `(channel, month_start)` với `net_revenue_vnd`, `coverage_status`, `reconciled`; bảng `approved_target_month` có **một mục tiêu đã duyệt** cho mỗi kênh–tháng. Những bảng này đã được đối chiếu khóa và trạng thái, không có phiên bản kế hoạch trùng.

Truy vấn **BigQuery GoogleSQL** sau tạo thông tin cho tooltip tháng 11. Kỳ thiếu dữ liệu sẽ không được biến thành **0**; công thức MoM chỉ tính khi cả hai tháng đã hoàn tất:

```sql
WITH per_channel AS (
  SELECT
    channel,
    MAX(IF(month_start = DATE '2026-10-01',
           net_revenue_vnd, NULL)) AS revenue_oct,
    MAX(IF(month_start = DATE '2026-11-01',
           net_revenue_vnd, NULL)) AS revenue_nov,
    COUNTIF(month_start = DATE '2026-10-01'
            AND coverage_status = 'COMPLETE'
            AND reconciled IS TRUE) AS oct_complete,
    COUNTIF(month_start = DATE '2026-11-01'
            AND coverage_status = 'COMPLETE'
            AND reconciled IS TRUE) AS nov_complete
  FROM mart_channel_month
  WHERE month_start IN (DATE '2026-10-01', DATE '2026-11-01')
  GROUP BY channel
),
validated AS (
  SELECT
    channel,
    CASE WHEN oct_complete = 1 THEN revenue_oct
         ELSE NULL END AS revenue_oct,
    CASE WHEN nov_complete = 1 THEN revenue_nov
         ELSE NULL END AS revenue_nov,
    nov_complete = 1 AS is_nov_complete,
    oct_complete = 1 AND nov_complete = 1 AS is_comparable
  FROM per_channel
),
scope_metrics AS (
  SELECT
    *,
    COUNTIF(is_nov_complete) OVER () = COUNT(*) OVER ()
       AS all_channels_complete,
    SUM(revenue_nov) OVER () AS november_total_vnd
  FROM validated
)
SELECT
  m.channel,
  m.revenue_nov AS revenue_vnd,
  CASE WHEN m.is_comparable
       THEN m.revenue_nov - m.revenue_oct
       ELSE NULL END AS delta_vnd,
  CASE WHEN m.is_comparable AND m.revenue_oct > 0
       THEN SAFE_DIVIDE(m.revenue_nov - m.revenue_oct,
                        m.revenue_oct)
       ELSE NULL END AS mom_rate,
  CASE WHEN m.all_channels_complete
       THEN SAFE_DIVIDE(m.revenue_nov, m.november_total_vnd)
       ELSE NULL END AS share_of_report_scope,
  CASE WHEN m.is_nov_complete AND t.target_vnd > 0
       THEN SAFE_DIVIDE(m.revenue_nov, t.target_vnd)
       ELSE NULL END AS target_attainment_rate,
  CASE WHEN m.is_nov_complete THEN 'COMPLETE'
       ELSE 'INCOMPLETE' END AS tooltip_data_status
FROM scope_metrics AS m
LEFT JOIN approved_target_month AS t
  ON m.channel = t.channel
 AND t.month_start = DATE '2026-11-01'
ORDER BY m.channel;
```

**Giới hạn của ví dụ SQL:** `per_channel` bắt đầu từ các kênh có dòng ở ít nhất một trong hai kỳ. Nếu kênh bắt buộc không có dòng ở cả hai kỳ, truy vấn **không tự sinh kênh đó**; triển khai thật phải lấy **danh mục kênh dự kiến** rồi `LEFT JOIN` dữ liệu/control theo cùng phạm vi. `all_channels_complete` chỉ có ý nghĩa khi danh sách kênh đầu vào đã đầy đủ. Nếu mục tiêu có nhiều phiên bản, phải chọn bản được duyệt trước khi join; tránh nhân dòng. Nên chuyển `data_as_of`, `target_version`, `metric_version` qua lớp metadata được kiểm soát, không hard-code ngày giờ nguồn.

Tỷ trọng truy vấn trên là **tỷ trọng trong phạm vi các kênh đã lấy vào truy vấn**. Nếu dashboard cần **tổng toàn công ty bất kể filter hiển thị**, phải có mẫu số được quản trị riêng với quyền phù hợp. Không diễn giải một tỷ trọng tính trên phạm vi nhỏ là tỷ trọng toàn công ty.

## 11. Khả năng tiếp cận, tính nhất quán và an toàn dữ liệu

Tooltip dạng hover có thể không xuất hiện khi dùng màn hình cảm ứng, bàn phím hoặc khi dashboard được gửi dưới dạng PDF. Những thông tin quyết định cách hiểu KPI cần có **bản thay thế nhìn thấy được** và bố cục phù hợp:

| Tình huống | Cách xử lý |
| --- | --- |
| Dùng **bàn phím** | Kiểm tra người dùng có thể focus điểm hoặc truy cập bảng chi tiết tương đương; đừng yêu cầu hover chuột là cách duy nhất |
| Dùng **thiết bị cảm ứng** | Kiểm tra hành vi tap, cách đóng tooltip và kích thước vùng chạm; cung cấp trang/bảng chi tiết thay thế |
| Dùng **trình đọc màn hình** | Có tiêu đề và mô tả bằng text, nhãn đơn vị, tóm tắt quan trọng hoặc bảng dữ liệu khi công cụ hỗ trợ |
| **Xuất ảnh/PDF/email** | Chú thích về định nghĩa, kỳ, trạng thái chốt, cảnh báo hiển thị ngay trong ảnh/trang, không chỉ hover |
| **Phân biệt màu kém** | Dùng dấu +/−, chữ “Tăng/Giảm”, icon/kiểu đường và nhãn; đủ tương phản |
| **Màn hình nhỏ** | Tooltip ngắn, tránh che số; ưu tiên tóm tắt luôn hiện và drill thay vì popover dài |
| **Quyền theo vai trò** | Tooltip dùng cùng RLS/CLS như biểu đồ và bảng chi tiết; không tiết lộ số ngoài phạm vi |

**Bảo mật:** tooltip có thể gây lộ dữ liệu không dự kiến, chẳng hạn hover vào tổng để thấy tên/email khách hàng hoặc chi tiết bán hàng ngoài phạm vi vai trò. Hạn chế trường nhận diện cá nhân, số nguyên liệu nhạy cảm và đường dẫn chứa token. Khi nhóm quá nhỏ có nguy cơ nhận diện ngược, cân nhắc ngưỡng công bố theo chính sách nội bộ; tooltip không được là “đường vòng” vượt qua chính sách của bảng chính.

**Tính nhất quán:** cùng KPI trong dashboard khác nhau cần có **định nghĩa và đơn vị giống nhau**. Ví dụ, nếu một tile hiển thị doanh thu theo triệu VND, tooltip khác không được tự hiện VND mà thiếu nhãn, khiến người đọc tưởng chênh hàng triệu lần.

## 12. Checklist nghiệm thu tooltip, chú thích và ngữ cảnh

Kiểm tra trước khi công bố dashboard:

| Nhóm | Tiêu chí đạt |
| --- | --- |
| **Nội dung** | Tên KPI, đơn vị, kỳ, đối tượng đúng; tooltip bổ sung thông tin, không chỉ lặp số |
| **Định nghĩa** | Công thức, trạng thái đơn, thuế/hoàn, mục tiêu và ngoại lệ có đường giải thích |
| **Giá trị** | Giá trị tooltip = điểm trên chart = bảng chi tiết với **cùng filter** và cùng mốc dữ liệu |
| **Mẫu số** | Tỷ trọng/MoM/attainment có mẫu số hợp lệ, nhãn ghi đúng phạm vi và đơn vị %/đpt |
| **Filter và drill** | Chọn một kênh, nhiều kênh, vùng, kỳ làm tooltip cập nhật nhất quán |
| **Thiếu dữ liệu** | INCOMPLETE/MISSING không bị đổi thành 0; thông tin quan trọng nhìn thấy được |
| **Sự kiện** | Chú thích có ngày, phạm vi, bằng chứng và không tự suy nhân quả |
| **Độ mới** | Phân biệt `data_as_of` với `last_successful_refresh`; dùng đúng timezone |
| **Phiên bản** | Nếu KPI đổi định nghĩa, có chú thích khả năng so sánh và thông tin version |
| **Tương tác** | Desktop, touch và bàn phím có cách xem chi tiết hợp lý; tooltip không che biểu đồ |
| **Xuất báo cáo** | PDF/ảnh chụp vẫn có kỳ, đơn vị và cảnh báo tạm tính quan trọng |
| **Quyền/bảo mật** | Tooltip không lộ chi tiết ngoài quyền, không chứa thông tin nhạy cảm không cần |
| **Bảo trì** | Nội dung chú thích có chủ sở hữu, liên kết đúng KPI và được sửa cùng lần cập nhật |

### 12.1. Bộ kiểm thử nhỏ cho ví dụ ba kênh

1. Hover điểm WEB tháng 11: doanh thu **360**, delta **−40**, MoM **−10%**, tỷ trọng toàn ba kênh **26,09%**; không lấy tỷ trọng tháng 10.
2. Lọc WEB + STORE: nếu tỷ trọng chạy theo vùng được chọn, tooltip WEB thành **32,43%** và ghi rõ “% hai kênh được chọn”; doanh thu WEB vẫn **360**.
3. Chọn toàn công ty: doanh thu **1.380 triệu** và mục tiêu **1.400 triệu**, hoàn thành **98,57%**. Nếu ô KPI hiển thị `98,57%`, không để tooltip nói “đạt 100%”.
4. Kiểm tra tổng delta `−40+150+70=+180`: waterfall và các nhãn tooltip phải khớp.
5. Đánh dấu tháng 11 `INCOMPLETE` trong môi trường thử: số KPI chốt, MoM và tỷ trọng không được tiếp tục hiển thị như đã hoàn tất; cảnh báo phải nhìn thấy mà không hover.
6. Thay đổi vai trò người xem: không cho tooltip WEB truy vấn/hiển thị chi tiết thuộc kênh hoặc địa bàn mà vai trò không được cấp quyền.
7. Xuất PDF hoặc chụp màn hình: tiêu đề kỳ, đơn vị VND, phạm vi và trạng thái dữ liệu vẫn đủ để đọc đúng.

## 13. Bài thực hành và phần tự đối chiếu

**Tình huống độc lập:** một doanh nghiệp xây dashboard cho hai kênh **ONLINE** và **CỬA HÀNG**, dùng KPI doanh thu thuần của đơn hoàn tất, chưa VAT, đã trừ hoàn; đơn vị **triệu VND**. Hai tháng **08 và 09/2026** đã chốt, cùng phạm vi, dữ liệu đã đối soát đầy đủ:

| Kênh | Tháng 08 | Tháng 09 | Mục tiêu tháng 09 |
| --- | ---: | ---: | ---: |
| ONLINE | 240 | 300 | 320 |
| CỬA HÀNG | 160 | 150 | 130 |
| **Tổng** | **400** | **450** | **450** |

Mốc `data_as_of` giả định là **30/09/2026 23:59 ICT**. Bản dashboard có một biểu đồ cột so hai kỳ, một biểu đồ tỷ trọng tháng 09 và một KPI card thể hiện tỷ lệ hoàn thành mục tiêu.

**Yêu cầu tự thực hiện:**

1. Tính delta và MoM cho từng kênh và tổng. Tính tỷ trọng ONLINE trong tổng tháng 08 và tháng 09, chênh lệch bằng **điểm phần trăm**.
2. Tính tỷ lệ hoàn thành mục tiêu và mức thiếu/vượt kế hoạch của từng kênh và toàn hệ thống.
3. Viết **tooltip gọn** cho điểm ONLINE–09/2026: tên, kỳ, doanh thu, biến động, tỷ trọng, trạng thái dữ liệu.
4. Viết **một chú thích cố định** cho biểu đồ, có định nghĩa KPI, đơn vị, múi giờ, thời điểm dữ liệu; nêu một thông tin quan trọng không được chỉ đặt trong tooltip.
5. Giả sử người dùng có filter chỉ xem ONLINE. Nêu cách ghi nhãn tỷ trọng để không nhầm **100% của kênh được chọn** với **tỷ trọng trên hai kênh**.
6. Đề xuất năm ca kiểm thử, trong đó có kịch bản tháng 09 bị đánh dấu `INCOMPLETE` và một kịch bản người xem chỉ có quyền trên một kênh.

**Tự đối chiếu sau khi tự làm:**

- Delta: ONLINE `300−240=+60` triệu (**+25%**); CỬA HÀNG `150−160=−10` triệu (**−6,25%**); tổng `450−400=+50` triệu (**+12,5%**). Đóng góp `+60−10=+50`.
- Tỷ trọng ONLINE tháng 08 `240/400=60%`, tháng 09 `300/450≈66,67%`; tăng **+6,67 điểm phần trăm**. Tăng trưởng doanh thu ONLINE **+25%** là đại lượng khác.
- Mục tiêu: ONLINE `300/320=93,75%`, hụt **20 triệu**; CỬA HÀNG `150/130≈115,38%`, vượt **20 triệu**; toàn bộ `450/450=100%`, đúng mục tiêu. Không trung bình hai tỷ lệ để ra tỷ lệ tổng.
- Tooltip gợi ý: “**ONLINE · 09/2026** — 300 triệu VND; so 08/2026 **+60 triệu (+25%)**; **66,67% tổng hai kênh**; dữ liệu **COMPLETE**.” Chú thích luôn thấy: “Doanh thu thuần đơn hoàn tất, chưa VAT và đã trừ hoàn; triệu VND, tháng theo giờ Việt Nam; dữ liệu chốt 30/09/2026 23:59 ICT.”
- Nếu chỉ ONLINE được chọn, **tỷ trọng trong phạm vi được chọn = 100%**, còn **tỷ trọng trong cả hai kênh = 66,67%** nếu người xem có quyền và logic giữ tổng; cần ghi nhãn khác nhau, không hiển thị lẫn.
- Kiểm thử tối thiểu: đối soát số điểm/bảng; MoM và điểm phần trăm đúng; filter thay nhãn tỷ trọng; khi `INCOMPLETE` không báo số chốt hoặc ép NULL thành 0; tooltip không vượt quyền; và ảnh/PDF vẫn chứa chú thích bắt buộc.

**Ghi nhớ:** Tooltip giúp trả lời **“chi tiết của điểm đang xem là gì?”**, chú thích giúp trả lời **“điều kiện hoặc sự kiện nào cần biết?”**, còn giải thích ngữ cảnh bảo đảm người dùng biết **“đang xem đúng KPI, kỳ, phạm vi, mẫu số và mức độ hoàn tất nào?”**. Phối hợp ba lớp này, kiểm thử theo bộ lọc và quyền sử dụng, rồi duy trì cùng phiên bản định nghĩa sẽ biến dashboard từ một tập biểu đồ thành công cụ giải thích và hỗ trợ quyết định kinh doanh đáng tin cậy.
