# Giảm nhiễu thị giác và làm rõ thông điệp chính

## 1. Trực quan hóa BI không phải là trang trí báo cáo

Một dashboard bán hàng có thể chứa rất nhiều biểu đồ, màu sắc và số liệu nhưng vẫn khiến người quản lý không trả lời được ba câu hỏi: **Điều gì đang thay đổi? Thay đổi đó tập trung ở đâu? Cần kiểm tra hoặc quyết định gì tiếp theo?** Ngược lại, một báo cáo chỉ dùng vài biểu đồ phù hợp, tiêu đề có kết luận, nhãn đủ ngữ cảnh và đường xem chi tiết rõ ràng thường giúp ra quyết định nhanh hơn.

Trong module **BUSINESS_INTELLIGENCE**, trực quan hóa phục vụ mục tiêu xây hệ thống báo cáo cho quyết định kinh doanh: chuẩn hóa KPI, dùng mô hình dữ liệu đáng tin, thiết kế bảng tính và dashboard, đối soát số liệu và tổ chức cập nhật qua **Excel, Power BI, Tableau hoặc Looker**. Vì vậy, “giảm nhiễu” không có nghĩa chỉ làm giao diện tối giản. Mục tiêu là **loại yếu tố không giúp đọc dữ liệu, đồng thời giữ đủ bằng chứng để diễn giải chính xác**.

Phân biệt ba loại nhiễu:

| Loại nhiễu | Biểu hiện | Hệ quả |
|---|---|---|
| **Nhiễu thị giác** | Lưới đậm, quá nhiều màu, nền hoa văn, biểu đồ 3D, hiệu ứng, khung trang trí | Mắt phải xử lý nhiều yếu tố không mang thông tin. |
| **Nhiễu thông tin** | Quá nhiều KPI, biểu đồ lặp ý, nhãn dài, ghi tất cả chữ số thập phân | Người đọc khó xác định thông điệp ưu tiên. |
| **Nhiễu ngữ nghĩa** | KPI không ghi kỳ, đơn vị hoặc trạng thái chốt; dùng sai mẫu số; trục gây hiểu nhầm | Người đọc có thể kết luận sai dù hình ảnh đẹp. |

**Kết quả học tập:** sau bài này, người học có thể chọn một thông điệp có thể kiểm chứng, dùng mã hóa thị giác phù hợp, giảm chi tiết không cần thiết, tổ chức thứ bậc thông tin, giữ khả năng truy cập và thiết kế cách kiểm tra biểu đồ trước khi phát hành.

## 2. Bắt đầu bằng câu hỏi kinh doanh, không bắt đầu bằng loại biểu đồ

Trước khi mở công cụ vẽ, hãy điền một bản mô tả ngắn:

| Trường cần chốt | Câu hỏi | Ví dụ |
|---|---|---|
| **Người xem** | Ai sẽ quyết định hoặc hành động? | Trưởng bộ phận kinh doanh. |
| **Câu hỏi** | Người xem cần biết điều gì? | Doanh thu tháng 7 thay đổi thế nào so với tháng 6, ở khu vực nào? |
| **Chỉ số** | Công thức, đơn vị, kỳ, grain? | Doanh thu thuần, triệu VND, theo tháng × khu vực. |
| **So sánh** | Với kỳ trước, mục tiêu hay nhóm tương đương? | Tháng 07/2026 so với 06/2026. |
| **Bằng chứng** | Dữ liệu có đầy đủ và cùng as-of không? | Hai tháng đã được đối soát ở một bản phát hành. |
| **Thông điệp** | Câu kết luận một dòng mà số liệu hỗ trợ? | “Doanh thu tăng 12,5%; Nam tạo 60 triệu VND trong mức tăng ròng 100 triệu”. |
| **Hành động** | Sau khi xem, cần đi sâu vào đâu? | Kiểm tra nguyên nhân tăng ở Nam và giảm ở Trung. |

Một **tiêu đề chủ đề** như “Doanh thu theo khu vực” chỉ thông báo nội dung. Một **tiêu đề mang thông điệp** như “Doanh thu tăng 12,5%; Nam có mức tăng tuyệt đối lớn nhất” giúp người đọc hiểu điểm quan trọng, nhưng phải được tính đúng và không nói quá mức bằng chứng.

Hãy phân biệt rõ:

- **Mô tả quan sát:** “Nam tăng 60 triệu VND” là thông tin từ dữ liệu.
- **Nhận định có điều kiện:** “Nam đóng góp 60% mức tăng ròng toàn công ty” chỉ đúng khi mẫu số là **mức tăng ròng 100 triệu VND** và phạm vi hai kỳ nhất quán.
- **Giải thích nguyên nhân:** “Nam tăng nhờ chiến dịch quảng cáo” là khẳng định nhân quả, **không thể suy ra** chỉ từ biểu đồ doanh thu theo vùng. Cần dữ liệu và thiết kế kiểm chứng bổ sung.

Một trang có thể phục vụ nhiều câu hỏi, nhưng cần xác định **câu hỏi chính** và chuyển những câu hỏi phụ xuống phần hỗ trợ hoặc trang chi tiết. Nếu mọi KPI đều được tô nổi như nhau thì về thực tế không còn KPI nào nổi bật.

## 3. Bộ dữ liệu xuyên suốt: so sánh tháng 6 và tháng 7

Để thực hành có thể kiểm tra kết quả, giả sử một công ty có bốn khu vực bán hàng. Dữ liệu dưới đây hoàn toàn **minh họa**, tính theo **doanh thu thuần triệu VND** của các đơn hợp lệ. Một đơn thuộc đúng một khu vực bán tại thời điểm ghi nhận; các khoản giảm giá/hoàn đủ điều kiện đã được xử lý theo cùng một định nghĩa KPI. Cả hai tháng dùng ngày kinh doanh theo **Asia/Ho_Chi_Minh**, được đối soát tại **08:00 ngày 03/08/2026, giờ Việt Nam**.

| Khu vực | Tháng 6: doanh thu (triệu VND) | Tháng 7: doanh thu (triệu VND) | Đơn tháng 6 | Đơn tháng 7 |
|---|---:|---:|---:|---:|
| Bắc | 240 | 270 | 120 | 135 |
| Trung | 160 | 150 | 80 | 75 |
| Nam | 300 | 360 | 150 | 180 |
| Tây | 100 | 120 | 50 | 60 |
| **Tổng** | **800** | **900** | **400** | **450** |

### 3.1. Tính những chỉ số nền trước khi vẽ

| Khu vực | Chênh lệch tháng 7 − tháng 6 (triệu VND) | Tăng/giảm so với tháng 6 |
|---|---:|---:|
| Nam | **+60** | **+20,00%** |
| Bắc | **+30** | **+12,50%** |
| Tây | **+20** | **+20,00%** |
| Trung | **−10** | **−6,25%** |
| **Toàn công ty** | **+100** | **+12,50%** |

Các phép đối soát:

~~~text
Tổng tháng 6 = 240 + 160 + 300 + 100 = 800 triệu VND
Tổng tháng 7 = 270 + 150 + 360 + 120 = 900 triệu VND
Chênh lệch    = 900 - 800 = +100 triệu VND
Tăng trưởng   = (900 - 800) / 800 × 100% = +12,50%

Đóng góp chênh lệch theo vùng:
Nam +60 + Bắc +30 + Tây +20 + Trung (-10) = +100 triệu VND

Số đơn: 450 - 400 = +50 đơn (+12,50%)
AOV tháng 6 = 800 / 400 = 2 triệu VND/đơn
AOV tháng 7 = 900 / 450 = 2 triệu VND/đơn
~~~

Một thông điệp chính được số liệu hỗ trợ là: **“Doanh thu thuần tăng 100 triệu VND (+12,5%); Nam tăng tuyệt đối nhiều nhất (+60 triệu), trong khi Trung giảm 10 triệu.”** Đơn tăng 12,5% và AOV không đổi trong bộ dữ liệu này; điều đó giúp xác định điểm cần điều tra, **không tự chứng minh** nguyên nhân từ lượng khách, marketing hay giá bán.

### 3.2. Những mẫu số dễ bị nhầm

- **Tỷ trọng doanh thu của Nam tháng 7:** 360 / 900 = **40,00%**. Tháng 6 là 300 / 800 = **37,50%**; tỷ trọng tăng **2,50 điểm phần trăm**, không phải “tăng 2,5%” theo nghĩa tăng tương đối.
- **Tốc độ tăng của Nam:** (360 − 300) / 300 = **20,00%**. Đây là một chỉ số khác với tỷ trọng 40%.
- **Đóng góp của Nam vào tăng trưởng ròng:** +60 / +100 = **60% của mức tăng ròng**. Do khu vực Trung giảm, tổng các mức tăng dương là **110 triệu VND**, nên 60/110 ≈ **54,55% của các mức tăng dương**. Phải nêu rõ mẫu số.
- **Khi mức tăng ròng gần bằng 0:** tỷ lệ “đóng góp vào tăng ròng” có thể cực lớn hoặc không xác định; nên dùng chênh lệch tuyệt đối thay vì cố hiển thị phần trăm đóng góp.

Những khác biệt này ảnh hưởng cách chọn biểu đồ và cách viết nhãn hơn cả việc chọn màu.

## 4. Biến câu hỏi thành một bố cục có thông điệp

Một trang tổng quan có thể tổ chức theo **trình tự đọc**: thông điệp → bằng chứng chính → chi tiết hỗ trợ → bước điều tra.

~~~mermaid
flowchart TD
    A["Câu hỏi kinh doanh và KPI đã duyệt"] --> B["Xác định 1 thông điệp chính"]
    B --> C["Chọn phép so sánh và biểu đồ phù hợp"]
    C --> D["Bỏ yếu tố không phục vụ so sánh"]
    D --> E["Nhấn điểm quan trọng bằng vị trí, nhãn và màu có chọn lọc"]
    E --> F["Đưa ngữ cảnh, độ mới và hạn chế dữ liệu"]
    F --> G["Thử với người xem và đối soát số liệu"]
~~~

**Phác thảo sau khi rút gọn** cho ví dụ:

~~~text
DOANH THU THÁNG 7 TĂNG 12,5%; NAM TĂNG MẠNH NHẤT
Tháng 07/2026 so với 06/2026 • Doanh thu thuần • Triệu VND

DOANH THU THÁNG 7         THAY ĐỔI SO VỚI THÁNG 6
900 triệu VND             +100 triệu VND (+12,50%)

CHÊNH LỆCH THEO KHU VỰC (triệu VND)
Nam       +60  [thanh nổi bật]
Bắc       +30  [thanh trung tính]
Tây       +20  [thanh trung tính]
Trung     -10  [thanh âm từ mốc 0]

GỢI Ý ĐÀO SÂU: Kiểm tra các cửa hàng Nam tăng và đơn Trung giảm.
Nguồn: dữ liệu đơn hàng đã đối soát • As-of 03/08/2026 08:00 ICT
~~~

Thứ tự khu vực trong biểu đồ được xếp theo **chênh lệch giảm dần**, không phải thứ tự chữ cái. Nếu có nhiệm vụ tìm một khu vực đã biết trong danh sách rất dài, sắp xếp theo tên có thể hữu ích hơn; thứ tự cần phù hợp câu hỏi và được thể hiện nhất quán.

Trong trường hợp này, **một biểu đồ thanh chênh lệch** có khả năng làm rõ nơi tạo ra thay đổi hơn bốn biểu đồ riêng lẻ. Một bảng doanh thu hai tháng vẫn có thể nằm trong trang chi tiết cho người cần đối soát. Giảm nhiễu **không có nghĩa xóa bảng gốc hoặc che bằng chứng**.

## 5. Dọn nhiễu thị giác theo thứ tự ưu tiên

**Biểu đồ đã tốt về số liệu** có thể được đơn giản hóa qua một danh sách kiểm tra:

| Thành phần | Khi nào nên loại hoặc giảm | Khi nào nên giữ |
|---|---|---|
| Viền, khung và nền trang trí | Khi không phân tách nội dung có ích | Giữ ranh giới nhẹ nếu nhiều khối cần nhóm. |
| Lưới ngang/dọc đậm | Khi nhãn trực tiếp đã cho giá trị cần đọc | Giữ lưới mảnh nếu người đọc cần ước lượng chính xác nhiều mức. |
| Hiệu ứng 3D, bóng đổ, gradient | Khi làm méo chiều dài/diện tích hoặc tăng tải nhận thức | Hầu như không cần cho so sánh KPI BI thông thường. |
| Nhãn trên mọi phần tử | Khi quá dày hoặc lặp với trục và bảng | Giữ nhãn số quan trọng, giá trị đầu/cuối, điểm bất thường. |
| Chú giải màu | Khi có thể ghi tên trực tiếp bên cạnh thanh/đường | Giữ chú giải khi có nhiều nhóm và nhãn trực tiếp không khả thi. |
| Màu nổi bật | Khi mọi thanh/cột đều được tô khác màu không mang ý nghĩa | Dùng cho điểm quan trọng hoặc nhóm có ý nghĩa cố định. |
| Số chữ số | Khi hiển thị độ chính xác giả tạo, ví dụ 12,500000% | Giữ đủ chữ số để không che chênh lệch quan trọng. |
| Biểu đồ lặp | Khi hai hình kể lại cùng một so sánh mà không thêm bằng chứng | Giữ hình bổ trợ nếu trả lời câu hỏi khác, ví dụ xu hướng và cơ cấu. |

### 5.1. Thứ gì không nên loại bỏ?

Không được dùng chủ nghĩa tối giản để **xóa đơn vị, mốc 0 cần thiết, cỡ mẫu, kỳ đo, chú thích ngoại lệ, nguồn dữ liệu hoặc trạng thái tạm tính**. Những thông tin này ít gây chú ý nhưng giúp ngăn hiểu nhầm. Nếu KPI dựa trên mẫu nhỏ, ghi `n` hoặc số giao dịch; nếu thay đổi do số liệu đến muộn, ghi phiên bản và as-of.

Ví dụ, rút gọn tiêu đề “Tăng trưởng 12,5%” nhưng bỏ chữ “doanh thu thuần” và “tháng 7 so với tháng 6” khiến trang báo cáo có thể bị hiểu thành tăng trưởng khách hàng hoặc tăng trưởng cả năm. Đó là **giảm chữ nhưng tăng nhiễu ngữ nghĩa**.

### 5.2. Khoảng trắng tạo nhóm, không phải lãng phí

Dùng khoảng cách giữa các cụm KPI, bảng và ghi chú để thể hiện quan hệ. Những phần cùng nhiệm vụ nên ở gần nhau; những phần phục vụ quyết định khác nên có khoảng tách hợp lý. Không nhất thiết vẽ khung quanh từng thẻ KPI. Khi một trang có nhiều thẻ với cùng mức đậm, người đọc có thể không nhận ra trật tự quan trọng.

Ưu tiên thiết kế một hệ thống nhất quán: font, kích cỡ chữ, khoảng cách, định dạng số, cách viết nhãn và trạng thái cảnh báo. Sự nhất quán giúp người đọc không phải học lại ngôn ngữ biểu đồ ở mỗi trang.

## 6. Chọn biểu đồ theo phép so sánh cần làm

Một sai lầm phổ biến là chọn biểu đồ vì bắt mắt rồi ép dữ liệu vào đó. Nên xác định **người xem cần so cái gì** trước:

| Câu hỏi | Hình thức phù hợp | Điều cần lưu ý |
|---|---|---|
| Khu vực nào tăng/giảm nhiều nhất? | **Thanh ngang chênh lệch**, đi hai phía mốc 0 nếu có số âm | Nhãn dấu +/− và đơn vị; sắp theo mức chênh. |
| Doanh thu hai tháng theo khu vực khác nhau thế nào? | **Cột nhóm**, thanh song song hoặc biểu đồ *dumbbell* nếu ít nhóm | Dùng chung thang đo, màu hai kỳ nhất quán. |
| Doanh thu biến động qua 12 tháng? | **Đường thời gian** trên trục ngày/tháng liên tục | Phân biệt khoảng trống dữ liệu với giá trị 0; nêu trục rõ. |
| Phân bố đóng góp trong một kỳ? | **Thanh ngang sắp xếp**, hoặc stacked bar cho ít thành phần | Tỷ trọng có mẫu số rõ; nhãn trực tiếp. |
| So hai biến số giữa nhiều cửa hàng? | **Scatter plot** nếu quan hệ là câu hỏi chính | Không kết luận nhân quả chỉ từ tương quan. |
| So nhiều vùng × nhiều tháng? | **Heatmap** kèm thang màu và giá trị khi cần | Cần thang màu có thứ tự và hỗ trợ người không phân biệt màu. |
| Cần tra mã đơn hoặc số chính xác? | **Bảng dữ liệu** có sắp xếp/lọc | Biểu đồ không thay bảng khi yêu cầu đối soát từng bản ghi. |
| Phân tích biến động tổng thành các đóng góp? | **Waterfall** hoặc thanh chênh lệch | Kiểm tra tổng đóng góp khớp chênh ròng; chú thích thành phần âm. |

Với bộ dữ liệu mục 3, biểu đồ **thanh chênh lệch** phù hợp hơn biểu đồ tròn vì có **một giá trị âm** ở Trung và câu hỏi là “vùng nào làm tăng/giảm”, không phải “cơ cấu trong một tổng dương”. Biểu đồ tròn theo cơ cấu doanh thu tháng 7 có thể hợp cho câu hỏi khác: “Nam chiếm bao nhiêu doanh thu hiện tại?”; đó không phải cùng câu hỏi.

Đối với hơn mười hai khu vực, có thể hiển thị Top/Bottom theo tiêu chí minh bạch và cho phép xem danh sách đầy đủ. Không giấu các khu vực bị cắt khỏi bảng mà vẫn gọi biểu đồ là “tất cả khu vực”.

## 7. Trục, mốc so sánh và thang đo: tránh tạo chênh lệch giả

### 7.1. Thanh/cột thể hiện độ lớn phải có gốc phù hợp

Với biểu đồ cột doanh thu **800 và 900 triệu VND**, bắt đầu trục ở **700** khiến hai cột có phần nhìn thấy lần lượt 100 và 200, trông như doanh thu tháng 7 **gấp đôi** tháng 6. Thực tế chỉ tăng **12,5%**. Nếu chiều dài hoặc chiều cao cột mã hóa độ lớn của giá trị, thường nên cho thang **bắt đầu từ 0**.

Với **thanh chênh lệch** (+60, +30, +20, −10), dùng **mốc 0 ở giữa** để thấy rõ dấu và độ lớn. Không vẽ các giá trị âm thành thanh dương rồi chỉ đổi màu: người xem có thể đọc nhầm Trung cũng đóng góp tăng.

### 7.2. Đường thời gian không phải lúc nào phải bắt đầu từ 0

Biểu đồ đường nhấn **biến động** có thể dùng khoảng trục hẹp hơn để quan sát sai khác nhỏ, miễn là **ghi rõ thang và phạm vi** và không dùng lựa chọn trục để thổi phồng biến động. Cần xem mức zoom có phù hợp câu hỏi không. Khi so sánh trực tiếp độ lớn tuyệt đối bằng chiều cao/diện tích, nên thận trọng hơn.

### 7.3. Tránh hai trục tung gây liên tưởng sai

Đặt doanh thu và tỷ lệ chuyển đổi trên hai trục tung khác nhau rồi tự chỉnh khoảng trục để hai đường “trông như đi cùng nhau” có thể tạo tương quan thị giác không có ý nghĩa. Thay vào đó, cân nhắc:

- Hai biểu đồ nhỏ cùng trục thời gian (*small multiples*) với nhãn đơn vị riêng.
- Chỉ số được chuẩn hóa về cùng mốc đầu kỳ khi mục tiêu là so **tốc độ thay đổi**, đồng thời ghi rõ dữ liệu đã biến đổi.
- Scatter plot khi cần đánh giá quan hệ giữa hai biến, không kết luận nhân quả chỉ từ hình.

### 7.4. Phần trăm, điểm phần trăm và số tuyệt đối

Trong ví dụ, Nam tăng **20% so với doanh thu Nam tháng 6**, tăng **60 triệu VND**, đồng thời tỷ trọng trong tổng doanh thu tăng từ **37,5% lên 40%**, tức **+2,5 điểm phần trăm**. Ba giá trị đều đúng nhưng trả lời ba câu hỏi khác nhau. Không dùng một trục “%” để đặt chung tăng trưởng, tỷ trọng và điểm phần trăm nếu không làm rõ.

Một thay đổi +50% của vùng có nền 2 triệu VND chỉ là +1 triệu VND; một thay đổi +5% của vùng có nền 200 triệu VND là +10 triệu VND. Khi ưu tiên nguồn lực theo **tác động tuyệt đối**, biểu đồ nên trình bày cả nền và chênh lệch, không chỉ % tăng trưởng.

## 8. Dùng màu có chọn lọc và thiết kế tiếp cận được

Màu nên mang nghĩa rõ ràng và được dùng **nhất quán**:

1. **Màu trung tính cho nền dữ liệu:** các khu vực không phải trọng tâm có thể dùng cùng màu thanh vừa đủ tương phản.
2. **Một màu nhấn cho ý chính:** ví dụ Nam là khu vực có mức tăng tuyệt đối lớn nhất, nổi bật trong biểu đồ chênh lệch.
3. **Mã hóa trạng thái nhất quán:** nếu sử dụng màu cho tăng/giảm hoặc đạt/chưa đạt, phải có **dấu +/−, nhãn hoặc biểu tượng** đi kèm; không dùng màu là dấu hiệu duy nhất.
4. **Hạn chế màu không mang dữ liệu:** bốn khu vực không nhất thiết phải dùng bốn màu sáng khác nhau trong biểu đồ chỉ so mức tăng.
5. **Đảm bảo tương phản và phân biệt được:** xem thử ở chế độ thang xám, điều kiện ánh sáng thấp, với các dạng giảm khả năng phân biệt màu; kiểm tra trên thiết bị thực tế.

**Một điểm quan trọng:** biểu đồ không phải lúc nào cũng nên tô giá trị âm bằng màu “nguy hiểm”. Nếu doanh thu âm là khoản hoàn tiền hợp lệ, cần giải thích nghiệp vụ chứ không mặc định có lỗi. Sắc thái màu phải phù hợp ngữ cảnh và quy ước tổ chức.

Đối với biểu đồ đường có nhiều chuỗi, kết hợp **màu, kiểu nét và nhãn cuối đường** để tránh bắt người đọc đi qua lại giữa chú giải và đường. Với heatmap, giữ thang màu có thứ tự phù hợp đại lượng; không chọn phổ màu cầu vồng khiến mắt cảm nhận những ranh giới giả.

### Văn bản và khả năng truy cập

- Dùng tiêu đề ngắn nhưng đầy đủ ý, tránh font trang trí và chữ hoa toàn bộ ở đoạn dài.
- Giữ nhãn trục đủ cỡ đọc; xuống dòng hoặc dùng thanh ngang khi tên nhóm dài thay vì xoay nhiều nhãn chéo.
- Với thành phần tương tác, có mô tả cho trình đọc màn hình, thao tác bàn phím và thông tin thay thế cho biểu đồ khi nền tảng hỗ trợ.
- Không để KPI chỉ hiển thị khi hover: trên màn hình cảm ứng và bản in không có hover.
- Kiểm tra phiên bản in đen trắng, PDF và thiết bị nhỏ, không chỉ màu sắc trên màn hình thiết kế.

## 9. Làm rõ thông điệp bằng nhãn, chú thích và định dạng số

Nhãn tốt giúp người đọc giảm số bước suy luận. Ví dụ:

| Nhãn mơ hồ | Nhãn rõ hơn | Vì sao tốt hơn |
|---|---|---|
| “Sales” | “Doanh thu thuần — tháng 7/2026 (triệu VND)” | Chỉ đúng chỉ số, kỳ, đơn vị. |
| “+12.5” | “+12,50% so với tháng 6” | Tránh hiểu +12,5 triệu thay vì phần trăm. |
| “Nam 60” | “Nam: +60 triệu VND” | Cho biết đây là **chênh lệch** có dấu. |
| “Share 40” | “Nam chiếm 40,00% doanh thu tháng 7” | Chốt mẫu số và kỳ. |
| “Không có dữ liệu” | “Chưa có bản ghi đến mốc as-of; cần xác minh nguồn” nếu đúng | Tránh biến mất dữ liệu thành 0. |

### 9.1. Chọn mức làm tròn theo quyết định

Trong trang tổng quan, **900 triệu VND** có thể dễ đọc hơn **900.000.000 VND**; ở bảng đối soát, nên giữ đơn vị VND đầy đủ. Tỷ lệ **12,50%** đủ cho ví dụ này; không cần **12,500000%**. Nhưng nếu theo dõi sai lệch tài chính rất nhỏ, mức làm tròn có thể cần chặt hơn và phải theo quy định nghiệp vụ.

Nên tính toán trên **giá trị chưa làm tròn** rồi mới định dạng hiển thị. Nếu từng nhóm được làm tròn trước khi cộng, tổng nhãn có thể chênh vài đơn vị dù dữ liệu gốc đã khớp. Khi bảng tỷ trọng cộng thành 99,99% hoặc 100,01% do làm tròn, có thể chú thích, không tự sửa ngẫu nhiên một dòng khi chưa có quy tắc hiển thị.

### 9.2. Chú thích hữu ích thay vì trang trí

Một chú thích nên giải thích **sự kiện đáng chú ý hoặc giới hạn dữ liệu**, không nhắc lại điều mắt đã thấy. Ví dụ:

> “Trung là khu vực duy nhất giảm doanh thu thuần trong tháng 7 (−10 triệu VND, −6,25%); kiểm tra số đơn và cơ cấu sản phẩm trước khi kết luận nguyên nhân.”

Không chú thích “Nam cao nhất” nếu biểu đồ có nhãn và thứ tự đã khiến điều đó hiển nhiên, trừ khi đây là thông điệp chính cần dẫn người xem tới hành động. Với điểm bất thường, cần tách **quan sát** khỏi **giả thuyết giải thích** và không diễn đạt giả thuyết thành sự thật.

## 10. Thiết kế một dashboard có thứ bậc thị giác rõ ràng

Một trang dashboard nên có các lớp:

| Lớp | Thứ cần đặt | Mục đích |
|---|---|---|
| **Định hướng** | Tiêu đề có thông điệp, kỳ, phạm vi, trạng thái dữ liệu | Người xem hiểu ngay đang xem cái gì. |
| **Tín hiệu chính** | 1–3 KPI quan trọng nhất và mức so sánh | Trả lời điều gì đang xảy ra. |
| **Giải thích biến động** | 1 biểu đồ chính theo nhóm/thời gian, có nhãn trực tiếp | Chỉ ra phần nào đóng góp thay đổi. |
| **Ngữ cảnh bổ sung** | Bảng chi tiết, số đơn, AOV, dữ liệu theo cửa hàng | Đưa đủ bằng chứng để điều tra. |
| **Điều hướng và chất lượng** | Bộ lọc, drill-through, as-of, trạng thái chốt, nguồn | Cho phép đi sâu mà không mất ngữ cảnh. |

**Đừng buộc mọi thành phần xuất hiện trong một màn hình**. Một trang cho lãnh đạo có thể tập trung vào xu hướng và các ngoại lệ; trang phân tích tác nghiệp có thể chứa bảng chi tiết, nhiều bộ lọc và kiểm tra chất lượng. Nếu có quá nhiều yêu cầu độc lập, chia thành các trang có câu hỏi rõ ràng thay vì thu nhỏ tất cả để nhét vào một lưới.

### 10.1. Trật tự đọc và lối đi điều tra

Từ thông điệp “doanh thu tăng”, người dùng có thể chọn Nam → xem các cửa hàng Nam → mở danh sách đơn. Khi drill, giữ **kỳ tháng 7, định nghĩa doanh thu thuần, phiên bản dữ liệu và quyền truy cập**. Nếu một bộ lọc khác khiến KPI không còn bằng 900 triệu VND, phải hiển thị phạm vi mới thay vì để tiêu đề cũ dẫn đến hiểu nhầm.

### 10.2. Dữ liệu rỗng, đang tải và lỗi nguồn

Không được tô nền một ô KPI “0” trong cả ba trường hợp: thực sự không phát sinh đơn, nguồn chưa nạp đủ, hoặc người xem không có quyền. Cần trạng thái riêng như **“0 đơn hợp lệ”**, **“Dữ liệu chưa đủ để xác minh”**, **“Không thể tải dữ liệu”** hoặc **“Không có quyền xem”**. Thiết kế trực quan rõ ràng phải bao gồm các trường hợp không bình thường.

### 10.3. Trên thiết bị nhỏ và khi in

Điện thoại ưu tiên thông điệp, KPI và biểu đồ chính, đưa bộ lọc phụ vào vùng mở rộng; bảng chi tiết có thể dùng thẻ hoặc cuộn ngang có chủ ý. Bản in/PDF cần nhãn và số liệu đủ để tự đọc vì không còn tooltip và drill. Nội dung cốt lõi phải giữ nguyên, không bỏ đơn vị hoặc chú thích “tạm tính” chỉ để tiết kiệm chỗ.

## 11. Từ biểu đồ nhiều nhiễu đến biểu đồ có thông điệp: quy trình chỉnh sửa

Giả sử một trang báo cáo ban đầu gồm **biểu đồ tròn doanh thu tháng 6, một biểu đồ tròn tháng 7, biểu đồ 3D theo vùng, sáu thẻ KPI cùng màu nổi và bảng đơn hàng 30 cột**. Người xem phải tự so góc/diện tích của hai hình tròn, suy chênh lệch, rồi dò lại bảng để biết Nam tăng bao nhiêu. Trang chứa nhiều dữ liệu nhưng chưa trả lời trực tiếp câu hỏi chính.

Chỉnh sửa theo các bước:

1. **Viết một câu thông điệp có số liệu:** “Doanh thu tháng 7 tăng 100 triệu VND (+12,5%); Nam tăng nhiều nhất (+60 triệu)”.
2. **Giữ hai KPI cần thiết:** doanh thu tháng 7 = 900 triệu; thay đổi so với tháng 6 = +100 triệu (+12,5%). Số đơn/AOV nằm ở phần hỗ trợ.
3. **Thay hai biểu đồ tròn và 3D** bằng một biểu đồ thanh chênh lệch theo vùng: Nam +60, Bắc +30, Tây +20, Trung −10.
4. **Xếp theo chênh lệch**, hiển thị mốc 0 rõ, đưa tên vùng và giá trị trực tiếp vào thanh.
5. **Nhấn Nam có chọn lọc**, để các vùng còn lại trung tính; Trung có dấu âm/nhãn riêng, không dựa vào màu.
6. **Dời bảng đơn hàng** sang trang drill-through. Trên trang chính giữ bảng tổng hợp hai tháng nếu người xem cần kiểm tra số gốc.
7. **Thêm ngữ cảnh:** kỳ, đơn vị triệu VND, as-of 03/08/2026 08:00 ICT, nguồn và trạng thái đã đối soát.
8. **Kiểm thử:** người xem có đọc đúng thông điệp trong vài giây không; tổng biến động của các vùng có bằng +100 không; bản mobile/PDF có còn đọc được không?

Kết quả mong muốn không phải ít biểu đồ nhất bằng mọi giá. **Một biểu đồ chính và một bảng kiểm tra đúng câu hỏi** thường hiệu quả hơn bốn hình trang trí; nhưng nếu người dùng cần theo dõi xu hướng 12 tháng và tìm biến động bất thường, vẫn nên có thêm đồ thị thời gian cho câu hỏi đó.

## 12. Triển khai nguyên tắc trong Excel, Power BI, Tableau và Looker

| Công cụ | Cách giảm nhiễu và làm rõ thông điệp | Kiểm soát cần có |
|---|---|---|
| **Excel** | Dùng PivotTable hoặc bảng tổng hợp đúng kỳ; biểu đồ thanh/cột 2D; sắp xếp theo chênh lệch; bỏ hiệu ứng; định dạng số gọn; bảng dữ liệu gốc ở sheet riêng. | Công thức tăng trưởng dùng đúng kỳ và mẫu số; khi lọc PivotTable, tiêu đề/tỷ trọng phải phản ánh bộ lọc. |
| **Power BI** | Tạo measure doanh thu, doanh thu kỳ trước và chênh lệch trong semantic model; dùng KPI card và bar chart; ưu tiên nhãn trực tiếp, tooltip bổ trợ, drill-through. | Bộ lọc theo kỳ/vùng và filter context không làm KPI so sánh các phạm vi khác nhau; chọn đúng as-of. |
| **Tableau** | Dùng biểu đồ thanh sắp xếp và bảng chi tiết; đặt chú thích trên điểm quan trọng; tối giản lưới và màu; tổ chức dashboard theo câu hỏi. | Table calculation/LOD, bộ lọc và thứ tự tính cần khớp định nghĩa KPI; kiểm tra khi đổi cấp chi tiết. |
| **Looker** | Định nghĩa measure dùng chung và field label có nghĩa; tạo biểu đồ/bảng theo câu hỏi; đặt filter và ghi chú phạm vi nhất quán. | Join cardinality và chính sách filter phải tránh nhân doanh thu; tổng số sau drill khớp với bảng chuẩn. |

Ví dụ công thức SQL PostgreSQL để dựng bảng **chênh lệch theo khu vực** cho dữ liệu thật, sau khi bảng `mart_region_month` đã được đối soát và có grain **một tháng × một khu vực**:

~~~sql
WITH comparable AS (
    SELECT
        region_code,
        SUM(revenue_vnd) FILTER (
            WHERE month_start = DATE '2026-06-01'
        ) AS revenue_june_vnd,
        SUM(revenue_vnd) FILTER (
            WHERE month_start = DATE '2026-07-01'
        ) AS revenue_july_vnd,
        COUNT(*) FILTER (
            WHERE month_start = DATE '2026-06-01'
        ) AS june_rows,
        COUNT(*) FILTER (
            WHERE month_start = DATE '2026-07-01'
        ) AS july_rows
    FROM mart_region_month
    WHERE month_start IN (
        DATE '2026-06-01', DATE '2026-07-01'
    )
    GROUP BY region_code
)
SELECT
    region_code,
    revenue_june_vnd,
    revenue_july_vnd,
    revenue_july_vnd - revenue_june_vnd AS delta_vnd,
    ROUND(
        100 * (revenue_july_vnd - revenue_june_vnd)
        / NULLIF(revenue_june_vnd, 0),
        2
    ) AS change_pct
FROM comparable
WHERE june_rows = 1
  AND july_rows = 1
ORDER BY delta_vnd DESC, region_code;
~~~

Trong mô hình ví dụ, `mart_region_month` phải có **khóa duy nhất (month_start, region_code)**; nếu mỗi kỳ bị nhân thành nhiều bản theo phiên bản, điều kiện `june_rows = 1` và `july_rows = 1` chỉ giúp phát hiện sự không đơn trị, **không thay thế** quy tắc chọn đúng bản đã chốt. Khu vực không có hàng ở một tháng bị truy vấn loại khỏi tập so sánh và phải được **báo riêng là chưa có cặp kỳ đủ điều kiện**; không tự coi thiếu dữ liệu là doanh thu 0.

Khi `revenue_june_vnd = 0`, tỷ lệ tăng trưởng trong truy vấn là `NULL`, cần hiển thị “không xác định” hoặc quy tắc doanh nghiệp đã duyệt. Nếu số liệu thuần có thể âm do hoàn/điều chỉnh, phép tính % và so sánh vùng cũng cần xem lại cách diễn giải. Đo lường phải đi trước trình bày.

## 13. Kiểm thử khả năng hiểu và tính đúng của thông điệp

Một vòng kiểm thử tối thiểu nên đánh giá **hai mặt độc lập**:

1. **Hiểu đúng:** người xem xác định được câu trả lời cần thiết, đơn vị và dấu của biến động mà không phải dò nhiều bảng.
2. **Tính đúng:** số liệu và phép tính trên biểu đồ có thể đối soát với nguồn, không đổi nghĩa khi lọc, xuất PDF hoặc dùng điện thoại.

| Kiểm thử | Cách thực hiện | Kỳ vọng |
|---|---|---|
| **Đọc thông điệp** | Cho người xem nhìn trang trong khoảng thời gian ngắn, hỏi doanh thu thay đổi bao nhiêu và vùng nào đáng chú ý | Nêu được +100 triệu (+12,5%), Nam +60, Trung −10. |
| **Khả năng so sánh** | Kiểm tra thứ tự, thang đo, mốc 0 và nhãn trong chart | Không nhầm vùng tăng mạnh nhất theo % với vùng tăng tuyệt đối. |
| **Đối soát tổng** | Cộng từng vùng hai tháng và chênh lệch | 800 → 900; +60 +30 +20 −10 = +100. |
| **Công thức tỷ trọng** | Đối chiếu Nam trong tổng tháng 7 | 360/900 = 40%; phân biệt với tăng trưởng 20%. |
| **Phạm vi lọc** | Chỉ chọn Nam hoặc một cửa hàng | Tiêu đề/KPI/bộ lọc thể hiện phạm vi mới; không giữ kết luận toàn công ty như thể vẫn đúng. |
| **Tình huống thiếu nguồn** | Loại một bản ghi nguồn khi chưa xác minh | Hiển thị trạng thái không đủ dữ liệu; không tự thay NULL bằng 0. |
| **Màu và tiếp cận** | Xem ở thang xám, tăng cỡ chữ, dùng thiết bị cảm ứng | Dấu +/− và nhãn vẫn truyền được thông điệp. |
| **Màn hình nhỏ và in** | Xem ở điện thoại, xuất PDF/in đen trắng | Nhãn không chồng, nội dung cốt lõi không bị cắt. |
| **Thời điểm dữ liệu** | So cùng kỳ ở hai bản as-of khác nhau | Nhìn được phiên bản/trạng thái dữ liệu, lý do điều chỉnh nếu có. |
| **Diễn giải có trách nhiệm** | Kiểm tra câu khẳng định nguyên nhân | Không gọi thay đổi quan sát được là tác động chiến dịch khi chưa kiểm chứng. |

Một phản hồi hữu ích của người xem không chỉ là “biểu đồ đẹp hơn” mà là **“tôi hiểu Nam tăng 60 triệu và có thể đi sâu vào cửa hàng Nam, còn Trung giảm 10 triệu cần kiểm tra”**. Nếu người xem giải thích sai dấu, mẫu số hoặc kỳ so sánh, thiết kế chưa đạt dù trang có ít chi tiết.

## 14. Bài tập tự thực hành

Sử dụng đúng bảng **bốn khu vực, hai tháng** tại mục 3, với định nghĩa doanh thu thuần và số đơn đã cho. Đừng bổ sung dữ liệu marketing, khách hàng, chi phí hoặc giả định nguyên nhân chưa có.

**Yêu cầu:**

1. Viết **tiêu đề một câu** có thông điệp dựa trên doanh thu toàn công ty và khu vực thay đổi tuyệt đối mạnh nhất. Nêu rõ kỳ và đơn vị.
2. Tính doanh thu và số đơn toàn công ty ở hai tháng, mức chênh tuyệt đối, tăng trưởng % và AOV từng tháng.
3. Chọn hình thức biểu đồ để chỉ ra nơi tạo tăng trưởng ròng. Nêu cách sắp xếp, gốc trục và cách dùng màu/nhãn để Trung giảm không bị nhầm là tăng.
4. Tính **tỷ trọng doanh thu Nam tháng 6 và tháng 7**; cho biết thay đổi tỷ trọng bằng **điểm phần trăm**. Phân biệt với % tăng trưởng Nam.
5. Giả sử một nhà thiết kế đưa **bốn biểu đồ tròn**, mỗi khu vực một biểu đồ so sánh doanh thu tháng 6/tháng 7; chín màu, bóng 3D và chú giải nằm xa hình. Hãy đề xuất ít nhất bốn cải tiến không làm mất ngữ cảnh quan trọng.
6. Nếu Trung tháng 7 **chưa nạp đủ dữ liệu**, nên xử lý số `150` như thế nào trong bản phát hành? Vì sao không tự kết luận mức giảm −10 là thực tế kinh doanh?
7. Khi nhấn vào Nam để drill xuống cửa hàng, cần giữ những bộ lọc/thông tin nào để KPI không đổi nghĩa?

### Đáp án tự đối chiếu

| Câu | Kết quả |
|---|---|
| 1 | Ví dụ: **“Doanh thu thuần tháng 7/2026 tăng 12,5% so với tháng 6; Nam tăng 60 triệu VND, nhiều nhất về giá trị tuyệt đối.”** |
| 2 | Tháng 6: **800 triệu VND, 400 đơn, AOV 2 triệu VND/đơn**. Tháng 7: **900 triệu VND, 450 đơn, AOV 2 triệu VND/đơn**. Tăng **100 triệu VND** và **12,50%**. |
| 3 | Biểu đồ thanh ngang **chênh lệch theo khu vực** có mốc 0, sắp Nam +60, Bắc +30, Tây +20, Trung −10; nhấn Nam có chọn lọc, ghi dấu +/− và đơn vị triệu VND trực tiếp. |
| 4 | Nam tháng 6 **300/800 = 37,50%**; tháng 7 **360/900 = 40,00%**; thay đổi **+2,50 điểm phần trăm**. Doanh thu Nam tự nó tăng **20,00%** so với nền 300 triệu. |
| 5 | Thay hình tròn/3D bằng thanh chênh lệch hoặc cột nhóm; bỏ bóng/lưới đậm; dùng màu nhất quán có một điểm nhấn; nhãn trực tiếp; sắp xếp theo mức thay đổi; giữ tiêu đề, kỳ, đơn vị, as-of và nguồn. |
| 6 | Đánh dấu dữ liệu **chưa đủ/tạm tính**; kiểm tra nguồn và đối soát trước khi kết luận mức giảm. Không biến dữ liệu chưa nhận thành giá trị 0 hoặc chốt kết luận từ số chưa đầy đủ. |
| 7 | Giữ tháng 6–7, quy tắc doanh thu thuần, múi giờ/ngày kinh doanh, as-of/phiên bản, vùng Nam, phạm vi quyền và trạng thái dữ liệu; ghi rõ khi một bộ lọc được thay đổi. |

**Đối soát cuối:** tổng tháng 6 **800**, tháng 7 **900**, chênh **+100 triệu VND**; các vùng +60, +30, +20, −10 cộng lại đúng +100. Khi trình bày, hãy phân biệt **tỷ trọng trong tổng**, **% tăng trưởng của vùng** và **tỷ trọng trong mức tăng ròng**.

## 15. Nguyên tắc ghi nhớ

**Giảm nhiễu thị giác là ưu tiên việc hiểu đúng, không chỉ ít màu hay ít chữ.** Bắt đầu từ câu hỏi và một thông điệp có thể kiểm chứng; chọn biểu đồ theo phép so sánh; dùng trục, thứ tự, nhãn và màu có chủ đích; bỏ hiệu ứng không mang thông tin; giữ kỳ, đơn vị, as-of, phạm vi và giới hạn dữ liệu. Khi giao diện nối được **thông điệp → bằng chứng → đường điều tra**, người dùng Excel, Power BI, Tableau hoặc Looker có thể ra quyết định nhanh hơn mà không hy sinh tính chính xác của báo cáo.
