# Rà soát khả năng tiếp cận và tính dễ sử dụng của báo cáo

Một dashboard **Business Intelligence (BI)** có thể tính đúng doanh thu nhưng vẫn khiến người sử dụng ra quyết định sai: biểu đồ chỉ phân biệt vùng bằng màu, số tiền không ghi đơn vị, bộ lọc đang áp dụng bị che khuất hoặc người sử dụng bàn phím không thể mở một phần thông tin. **Rà soát khả năng tiếp cận (accessibility) và tính dễ sử dụng (usability)** giúp bảo đảm người dùng **nhận biết, điều hướng, hiểu và thao tác** với báo cáo theo mục đích công việc.

Trong chương **Thiết kế báo cáo**, bài học này cung cấp phương pháp rà soát từ yêu cầu kinh doanh đến giao diện, tương tác, thông tin số liệu và thử nghiệm với người dùng. Những nguyên tắc áp dụng cho báo cáo được thiết kế bằng **Excel, Power BI, Tableau hoặc Looker**; chức năng hỗ trợ tiếp cận thực tế phải được kiểm tra trên **phiên bản, trình duyệt, thiết bị và cách xuất bản cụ thể**, không chỉ trên bản thiết kế.

> **Nguyên tắc cốt lõi:** Một báo cáo đạt yêu cầu khi người được phép sử dụng có thể **tìm đúng chỉ số, hiểu phạm vi của con số, thao tác với bộ lọc và rút ra nhận định đúng**, kể cả khi không phân biệt màu tốt, không dùng chuột, cần phóng to chữ hoặc dùng công nghệ hỗ trợ. “Đẹp” và “nhiều biểu đồ” không thay thế được khả năng sử dụng thực tế.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **accessibility**, **usability**, **data correctness** và khả năng **diễn giải dữ liệu** trong thiết kế báo cáo.
2. Sử dụng checklist để rà soát chữ, độ tương phản, màu sắc, biểu đồ, bảng, nhãn và thứ tự đọc.
3. Kiểm tra thao tác **bàn phím, focus, trình đọc màn hình, bộ lọc, điều hướng** và giao diện trên thiết bị nhỏ.
4. Đánh giá một dashboard bằng **nhiệm vụ thực tế**, đo tỷ lệ hoàn thành và lỗi diễn giải thay vì chỉ lấy ý kiến thích/không thích.
5. Viết báo cáo vấn đề, xếp mức ưu tiên, xác nhận đã khắc phục và tổ chức kiểm thử lại sau các lần cập nhật BI.

## 2. Phân biệt những khía cạnh thường bị đánh đồng

| Khía cạnh | Câu hỏi chính | Ví dụ chưa đạt |
|---|---|---|
| **Khả năng tiếp cận – accessibility** | Người có nhu cầu hoặc phương thức tương tác khác nhau có **nhận biết và sử dụng được nội dung/chức năng** không? | Trạng thái chỉ biểu thị bằng đỏ/xanh, không có chữ; người dùng bàn phím không mở được bộ lọc. |
| **Tính dễ sử dụng – usability** | Người dùng mục tiêu có **hoàn thành đúng công việc với nỗ lực hợp lý** không? | Mất nhiều lần nhấp mới tìm được doanh thu theo vùng; nút reset bộ lọc khó thấy. |
| **Tính chính xác dữ liệu – data correctness** | Số liệu có đúng định nghĩa và phản ánh đúng nguồn không? | Doanh thu bị nhân đôi do JOIN sai độ hạt. |
| **Khả năng hiểu và diễn giải – interpretability** | Người đọc biết con số **đo cái gì, trong kỳ nào và dùng bộ lọc nào** không? | Thẻ “330” không có đơn vị hay thời điểm; không rõ là triệu VND hay số đơn. |

Bốn khía cạnh liên quan chặt chẽ: giao diện dễ đọc nhưng số liệu sai vẫn nguy hiểm; dữ liệu đúng nhưng biểu đồ khó đọc cũng có thể dẫn đến quyết định sai. **Rà soát UI không thay thế đối soát dữ liệu nguồn**, và đối soát dữ liệu cũng không thay thế kiểm thử với người sử dụng.

### 2.1. Không hiểu accessibility là một chế độ riêng cho một nhóm

Thiết kế cho nhiều phương thức tiếp cận giúp ích cho cả những người:

- Khó phân biệt màu, nhìn kém, cần phóng to, dùng kính lúp màn hình hoặc trình đọc màn hình.
- Không dùng được chuột, chỉ điều hướng bằng bàn phím hoặc thiết bị hỗ trợ.
- Khó nghe thông báo bằng âm thanh, dùng môi trường thiếu sáng/ồn hoặc thiết bị màn hình nhỏ.
- Ít kinh nghiệm công cụ BI, cần nhãn rõ ràng và đường đi ngắn để hoàn thành việc.
- Dùng thiết bị khác nhau, mạng chậm hoặc cần in/xuất dữ liệu để gửi cho đồng nghiệp.

Không nên suy đoán một cá nhân có hay không có nhu cầu hỗ trợ chỉ từ vai trò công việc; hãy thiết kế chức năng có thể sử dụng bằng nhiều cách và **thử nghiệm với người dùng phù hợp, trên cơ sở tự nguyện**.

## 3. Bắt đầu từ nhiệm vụ kinh doanh của người dùng

Rà soát hiệu quả không khởi đầu bằng câu hỏi “biểu đồ có đẹp không?” mà bằng **“người xem cần quyết định điều gì?”**.

Ví dụ báo cáo bán lẻ có ba nhóm người dùng:

| Người dùng mục tiêu | Câu hỏi quan trọng | Thao tác phải thực hiện được |
|---|---|---|
| **Giám đốc kinh doanh** | Doanh số kỳ này đạt bao nhiêu, khu vực nào cần chú ý? | Xem KPI tổng, so khu vực và kiểm tra mức chênh. |
| **Quản lý vùng** | Vùng của tôi có thay đổi thế nào theo kênh? | Chọn vùng/kênh, hiểu phạm vi đang lọc, trở về toàn công ty. |
| **Nhân viên phân tích** | Con số của biểu đồ đến từ những dòng nào? | Xem định nghĩa KPI, bảng dữ liệu chi tiết trong quyền cho phép, ngày làm mới và xuất số liệu phục vụ đối soát. |

Với mỗi vai trò, viết **nhiệm vụ có đáp án hoặc điều kiện thành công**. Ví dụ: “Trong 60 giây, tìm doanh số thuần quản trị của vùng Trung theo kênh WEB trong tháng 11 và xác nhận đơn vị tiền.” Thời gian 60 giây chỉ là **mục tiêu thử nghiệm do nhóm lựa chọn**, không phải chuẩn chung.

### 3.1. Những điều cần chốt trước khi duyệt giao diện

1. **KPI và định nghĩa:** con số là doanh thu gộp, tiền hàng sau giảm giá, dòng tiền thu hay doanh thu đã hạch toán?
2. **Độ hạt và bộ lọc:** người dùng được xem theo ngày, tháng, kênh, vùng, sản phẩm hay khách hàng?
3. **Vai trò và quyền:** ai có thể xem dữ liệu tổng, ai có thể drill đến giao dịch? Quyền hàng dữ liệu (RLS) có áp dụng không?
4. **Bối cảnh sử dụng:** màn hình desktop, máy tính xách tay, thiết bị di động, trình chiếu, PDF, bảng tính?
5. **Khả năng tiếp cận:** cần điều khiển qua bàn phím, đọc bằng trình đọc màn hình, phóng to hoặc dùng dữ liệu dưới dạng bảng?
6. **Tần suất làm mới:** dữ liệu cập nhật ngày/giờ nào và người dùng cần thấy cảnh báo độ trễ ra sao?

## 4. Thứ bậc thông tin và bố cục dễ hiểu

Một dashboard nên có thứ tự đọc tự nhiên: **tên báo cáo và phạm vi → KPI chính → phân tích nguyên nhân → thông tin chi tiết → ghi chú dữ liệu**.

| Khu vực giao diện | Thành phần nên có | Lý do |
|---|---|---|
| **Tiêu đề** | Tên báo cáo nói rõ mục đích, phạm vi tổ chức, kỳ số liệu. | Người dùng biết mình đang xem cái gì. |
| **Bộ lọc và trạng thái** | Kỳ, vùng, kênh, nhãn “Đang lọc: ...”, thao tác xóa/đặt lại. | Không diễn giải nhầm con số đã bị lọc thành tổng doanh nghiệp. |
| **KPI đầu trang** | Giá trị, đơn vị, tên chỉ số, mốc cập nhật và định nghĩa ngắn. | Câu hỏi ưu tiên được trả lời ngay. |
| **Biểu đồ so sánh** | Phân rã theo chiều có ý nghĩa, đơn vị và chú giải. | Người dùng nhận ra nhóm chênh và xu hướng. |
| **Bảng tương đương** | Dữ liệu số theo hàng/cột, có thể sắp xếp/đọc bằng phương thức phù hợp. | Người không đọc được biểu đồ vẫn truy xuất thông tin. |
| **Nguồn và lưu ý** | Phạm vi KPI, mốc dữ liệu, trạng thái thiếu, liên hệ hỗ trợ. | Giúp kiểm chứng và tránh hiểu sai giới hạn báo cáo. |

### 4.1. Đặt nhãn rõ, không bắt người dùng đoán

Một số ví dụ:

| Chưa rõ | Rõ và có ngữ cảnh hơn |
|---|---|
| `Revenue: 330` | **Tiền bán sau hoàn – 330 triệu VND**, tháng 11/2026, mọi kênh. |
| `Orders: 1.4K` | **Đơn hoàn tất: 1.400 đơn**; tính theo mã đơn phân biệt. |
| `Last updated: yesterday` | **Dữ liệu cập nhật lúc 07:00 ngày 01/12/2026 (GMT+7)**. |
| `All` trong một bộ lọc không có nhãn | **Kênh: Tất cả**; có thể mở danh sách lựa chọn. |
| `No data` | **Không có giao dịch trong kỳ/bộ lọc đã chọn** hoặc **Chưa nhận đủ dữ liệu** – hai tình trạng khác nhau. |

Viết rõ **đơn vị, khoảng kỳ và trạng thái dữ liệu** trong nội dung; không chỉ dựa vào tooltip xuất hiện khi rê chuột.

### 4.2. Mật độ thông tin và thứ tự chú ý

Đặt các con số ra quyết định ở vị trí dễ thấy nhưng tránh **nhồi nhiều KPI cùng trọng số**. Nhóm nội dung theo câu hỏi nghiệp vụ, giảm đường kẻ/hiệu ứng không cần thiết, duy trì căn chỉnh, khoảng trắng và thứ tự đọc logic. Nếu phải cuộn dài, cung cấp tiêu đề vùng rõ ràng; không nhồi chữ quá nhỏ chỉ để vừa một màn hình.

Không có một số “KPI tối đa mỗi trang” đúng cho mọi báo cáo. Quy tắc thực hành là **thử nhiệm vụ của người dùng**: nếu người quản lý không tìm thấy số họ cần hoặc thường chọn nhầm KPI, bố cục cần điều chỉnh dù trông cân đối.

## 5. Rà soát chữ, màu và độ tương phản

### 5.1. Dùng màu có ngữ nghĩa nhưng không dùng màu làm tín hiệu duy nhất

Nếu KPI thấp hơn ngưỡng được đánh dấu đỏ, hãy đi kèm **nhãn trạng thái**, biểu tượng có ý nghĩa hoặc câu giải thích. Nếu biểu đồ dùng ba màu cho ba vùng, gắn **tên vùng** bằng nhãn/trục/chú giải rõ ràng, có thể bổ sung kiểu đường, điểm đánh dấu hoặc bảng số.

Ví dụ:

- **Không nên:** “Cột đỏ là kém, cột xanh là đạt” và không có từ nào khác.
- **Nên:** “**Chưa đạt – 84% kế hoạch**” và “**Đạt – 103% kế hoạch**”; màu chỉ hỗ trợ nhận biết.

Kiểm tra bằng cách xem biểu đồ ở chế độ thang xám hoặc mô phỏng hạn chế phân biệt màu; nếu không còn phân biệt được nhóm và trạng thái, cần bổ sung tín hiệu không phụ thuộc màu.

### 5.2. Tham chiếu tiêu chí độ tương phản

Các mức thường dùng khi rà soát theo **WCAG 2.2 mức AA**, áp dụng trong đúng phạm vi tiêu chí tương ứng:

| Loại nội dung | Ngưỡng tham chiếu | Cách áp dụng |
|---|---|---|
| **Chữ thông thường** và ảnh của chữ cần thiết | **Tỷ lệ tương phản ít nhất 4,5:1** với nền, trừ những ngoại lệ được tiêu chuẩn quy định. | Nhãn trục, mô tả KPI, bộ lọc, thông báo lỗi. |
| **Chữ lớn** theo định nghĩa WCAG | **Ít nhất 3:1**, trong phạm vi tiêu chí và ngoại lệ. | Tiêu đề/chỉ số lớn; đừng gọi chữ nhỏ là “lớn” chỉ vì bôi đậm. |
| **Thông tin đồ họa và thành phần giao diện thiết yếu** | **Ít nhất 3:1** với màu liền kề theo tiêu chí tương phản phi văn bản, khi áp dụng. | Đường biểu đồ cần để hiểu dữ liệu, ranh giới ô nhập liệu, biểu tượng chức năng. |

**Độ tương phản không phải cảm giác “màu khá đậm”**. Nên dùng công cụ đo theo cặp màu foreground/background thực tế, kiểm tra cả trạng thái hover, focus, disabled khi nội dung còn cần đọc, chế độ sáng/tối và xuất/in nếu có. Bảng trên là những mốc kiểm tra thông dụng, **không thay thế đánh giá WCAG đầy đủ**; từng tiêu chí có phạm vi và ngoại lệ cụ thể.

### 5.3. Phóng to và đọc trên màn hình nhỏ

Rà soát khi người dùng tăng kích thước chữ hoặc mức zoom theo nhu cầu: chữ có bị cắt, nhãn KPI có chồng lên nhau, các lựa chọn lọc có còn truy cập được và bảng có thể xem mà không mất thông tin quan trọng không? **Không ép giảm chữ xuống mức khó đọc để giữ bố cục cố định.**

Khi nội dung quá dài, ưu tiên xuống dòng, tái bố cục hoặc xem chi tiết có điều hướng; không giấu phần định nghĩa KPI chỉ vì thiếu chỗ.

## 6. Biểu đồ, bảng và khả năng diễn giải dữ liệu

### 6.1. Chọn loại biểu đồ phù hợp câu hỏi

| Nhu cầu | Cách trình bày thường phù hợp | Rủi ro cần rà soát |
|---|---|---|
| So sánh doanh số giữa vài vùng | **Biểu đồ thanh ngang**, sắp xếp có lý do. | Trục không ghi đơn vị; nhãn vùng bị cắt. |
| Xem xu hướng theo ngày/tháng | **Đường theo thời gian**, có mốc và đơn vị. | Không phân biệt được các đường, thiếu điểm thời gian, trục bị cắt gây phóng đại. |
| Xem thành phần của tổng | **Thanh xếp chồng** hoặc bảng có phần trăm. | Tổng các phần không đủ 100%, màu khó phân biệt, khó so phần ở giữa. |
| Xem tỷ lệ đạt mục tiêu | Giá trị thực tế, mục tiêu và chênh lệch được gắn nhãn. | Dùng gauge không có thang hoặc không nói mục tiêu là bao nhiêu. |
| Tra cứu số chính xác | **Bảng** với tiêu đề và đơn vị rõ. | Dồn quá nhiều cột, không phân biệt giá trị thiếu và 0. |

Với **biểu đồ cột/thanh dùng chiều dài để so giá trị**, trục số thường cần bắt đầu tại **0** để tránh phóng đại khác biệt. Với biểu đồ đường phân tích biến động trong phạm vi hẹp, trục không nhất thiết bắt đầu từ 0, nhưng giới hạn trục phải rõ ràng và không tạo kết luận gây hiểu sai.

### 6.2. Bảo đảm có đường truy cập thông tin ngoài hình vẽ

Một biểu đồ tốt nên có:

1. **Tên biểu đồ** mô tả nội dung, đơn vị, kỳ hoặc phạm vi quan trọng.
2. **Nhãn trục**, đơn vị và tên nhóm đủ hiểu mà không cần đoán từ màu.
3. **Tóm tắt có ý nghĩa** về thông tin chính, ví dụ “Vùng Bắc cao nhất: 143 triệu VND; vùng Trung thấp nhất: 70 triệu VND”.
4. **Bảng dữ liệu tương đương** hoặc đường xuất/xem chi tiết có thể sử dụng được, nhất là với biểu đồ chứa nhiều giá trị.
5. **Ghi chú về thiếu dữ liệu, kỳ chưa hoàn tất hoặc giá trị ước tính**, nếu có.

**Văn bản thay thế (alt text)** của biểu đồ không nên chỉ ghi “Biểu đồ cột”. Với một biểu đồ đơn giản, mô tả ngắn nên cho biết **điều được đo và phát hiện chính**. Với bảng nhiều giá trị, không nhồi toàn bộ bảng vào alt text: cung cấp bảng dữ liệu có tiêu đề hàng/cột và thứ tự đọc phù hợp.

### 6.3. Thiết kế bảng có thể hiểu và truy cập

Đặt tên cột như **“Tiền bán (triệu VND)”**, **“Số đơn hoàn tất”**; phân biệt số âm, 0, chưa biết và chưa đủ dữ liệu. Căn phải số để dễ so, dùng cùng số chữ số thập phân trong một cột khi hợp lý, không chỉ dựa vào nền màu xen kẽ.

Trong những định dạng hỗ trợ cấu trúc truy cập, tiêu đề bảng và hàng/cột nên có **vai trò ngữ nghĩa** để trình đọc màn hình xác định dữ liệu theo cột. Nếu phải xuất Excel/PDF, rà soát lại tiêu đề, thứ tự đọc và khả năng truy cập của **tệp đã xuất**, không giả định bản xuất giữ nguyên trải nghiệm của dashboard.

**Định dạng có thể gây hiểu nhầm:** `1.4` có thể là **1,4 triệu**, **1.400 đơn** hoặc một tỷ lệ; hãy hiển thị đơn vị/ghi chú rõ ràng và dùng quy ước dấu phân cách số thống nhất với đối tượng người xem.

## 7. Kiểm thử bàn phím, focus và trình đọc màn hình

### 7.1. Một báo cáo có thể thao tác mà không dùng chuột không?

Kiểm tra trên **bản báo cáo đã xuất bản thực tế** bằng cách tạm không dùng chuột:

1. Dùng **Tab** và **Shift+Tab** để đi qua các điều khiển có thể thao tác.
2. Kiểm tra **thứ tự focus** có hợp lý: tên/nội dung chính → lọc → biểu đồ/bảng → chi tiết; không nhảy bất ngờ.
3. Xác nhận **dấu hiệu focus nhìn thấy được**, không chỉ biểu thị bằng đổi màu khó nhận ra.
4. Dùng **Enter/Space** hoặc phím thích hợp theo loại control để mở/chọn bộ lọc, nút, tab và thao tác khác.
5. Nếu mở menu/hộp thoại, có cách đóng và **quay lại vị trí focus phù hợp**; không bị kẹt bàn phím.
6. Các chức năng cần thiết không chỉ xuất hiện khi **rê chuột (hover)**.

Không nhất thiết mỗi điểm dữ liệu trên một biểu đồ đều có thể nhận focus riêng trong mọi mô hình; điều cần đánh giá là **người dùng có cách tương đương để truy xuất thông tin và hoàn thành tác vụ** hay không. Đừng dùng hình ảnh “có nút” làm bằng chứng rằng nút có thể dùng bằng bàn phím.

### 7.2. Kiểm tra với trình đọc màn hình

Với trình đọc màn hình phù hợp nền tảng, kiểm tra:

- Tên trang, tiêu đề phần và cấu trúc điều hướng có **thứ tự đọc logic**.
- Bộ lọc có **tên dễ hiểu**, giá trị đang chọn, trạng thái mở/đóng và hướng dẫn cần thiết.
- Nút “Đặt lại bộ lọc” có **tên truy cập** rõ; không được chỉ được đọc là “Button 7”.
- KPI được đọc kèm **tên, giá trị, đơn vị, kỳ và trạng thái**; tránh chỉ đọc “330”.
- Biểu đồ có phần mô tả hoặc bảng dữ liệu tương đương, không buộc người dùng phán đoán từ vị trí các điểm trên hình.
- Thông báo lỗi, trạng thái “đang tải”, “chưa có dữ liệu”, “chưa làm mới” có thể được nhận biết mà không phụ thuộc hiệu ứng thị giác.

Không nên coi việc **thêm alt text** là đã làm dashboard hoàn toàn accessible. Khả năng tiếp cận còn phụ thuộc cấu trúc control, thao tác bàn phím, thứ tự đọc, nhãn và nội dung tương đương.

### 7.3. Tooltip và thông tin quan trọng

Nếu số tiền của từng vùng **chỉ xem được khi hover lên cột**, người dùng bàn phím/chạm có thể không truy cập được. Hãy hiển thị nhãn số khi có không gian, hoặc có bảng chi tiết/điều khiển có thể focus để xem dữ liệu. Tooltip bổ sung có thể hữu ích, nhưng **không làm nơi duy nhất chứa KPI, định nghĩa hoặc cảnh báo quan trọng**.

## 8. Bộ lọc và điều hướng: nơi usability thường bị lỗi

Một giao diện có thể dễ nhìn nhưng dẫn người dùng tới **kết luận sai** vì bộ lọc không rõ.

### 8.1. Hiển thị trạng thái lọc hiện hành

Ở vị trí gần KPI hoặc đầu trang, nên thể hiện:

> **Kỳ:** 01–30/11/2026 · **Vùng:** Tất cả · **Kênh:** WEB · **Dữ liệu cập nhật:** 07:00, 01/12/2026 (GMT+7)

Khi user chọn `Kênh = WEB`, tiêu đề/nhãn giá trị cần cho thấy **tiền bán WEB**, không âm thầm giữ tiêu đề “Tiền bán toàn công ty”. Tối thiểu phải có nơi xem được **các bộ lọc đang tác động** lên con số.

### 8.2. Bộ lọc phải dễ thao tác, dễ hoàn tác

| Tình huống | Thiết kế tốt hơn |
|---|---|
| Một slicer chiếm quá nhiều chỗ | Nhãn ngắn, mở được danh sách và tìm kiếm khi có nhiều lựa chọn. |
| Chọn nhầm làm KPI đổi mà không biết vì sao | Hiển thị rõ giá trị đã chọn và trạng thái đang lọc. |
| Người dùng không biết cách quay về mặc định | Nút **“Đặt lại bộ lọc”** dễ thấy; ghi rõ mặc định là gì. |
| Bộ lọc chỉ thực hiện trên một số visual | Chú thích phạm vi áp dụng hoặc đồng bộ filter khi phù hợp nghiệp vụ. |
| Bookmark lưu trạng thái cũ | Khi mở báo cáo, hiển thị bộ lọc thực tế được khôi phục, không chỉ tên bookmark. |
| Chuyển trang làm mất bối cảnh | Xác định chính sách giữ/xóa filter và hiển thị trạng thái rõ ràng. |

**Một bộ lọc có hiệu lực nhưng bị ẩn** là rủi ro diễn giải đáng kể. Khi kiểm thử, người rà soát nên so kết quả với truy vấn SQL cùng phạm vi và xác nhận có thể quay lại **tất cả vùng/tất cả kênh** bằng thao tác minh bạch.

### 8.3. Tìm kiếm, drill-down và đường quay lại

Với báo cáo nhiều lớp, nút đi từ **tổng vùng → kênh → sản phẩm → chi tiết** cần có nhãn hành động và đường quay lại. Người dùng không nên phải nhớ thứ tự bấm hoặc dùng nút Back của trình duyệt để thoát khỏi một trạng thái lọc khó hiểu.

Nếu drill-through bị chặn bởi phân quyền, báo **“Bạn không có quyền xem chi tiết giao dịch”** hoặc thông báo phù hợp, không để một biểu đồ trống khiến người dùng tưởng doanh thu bằng 0.

## 9. Trạng thái dữ liệu và hiển thị có trách nhiệm

Dashboard là hệ thống cập nhật liên tục; vì thế ngoài trạng thái bình thường, phải rà soát:

| Trạng thái | Người dùng cần biết | Không nên làm |
|---|---|---|
| **Đang tải** | Dữ liệu chưa hoàn tất, có dấu hiệu tiến trình phù hợp. | Hiển thị 0 như giá trị cuối trong lúc tải. |
| **Không có giao dịch hợp lệ** | Trong phạm vi chọn không có bản ghi đủ điều kiện. | Đánh đồng với pipeline bị lỗi. |
| **Thiếu dữ liệu** | Nguồn/kỳ nào chưa nhận đủ, thời điểm làm mới cuối. | Giấu thiếu dữ liệu và trình bày tổng như đã chốt. |
| **Không có quyền** | Phạm vi bị hạn chế hoặc lý do không xem được chi tiết. | Dùng thông báo “không có dữ liệu” cho dữ liệu bị RLS ẩn. |
| **Lỗi tải/lỗi kết nối** | Có sự cố; người dùng cần thử lại hoặc liên hệ đầu mối. | Để một khoảng trắng không giải thích. |
| **Số liệu bị điều chỉnh hồi tố** | Kỳ nào đã được tính lại, phiên bản cập nhật. | Đổi số quá khứ âm thầm khiến người dùng mất niềm tin. |

Định nghĩa KPI nên đi cùng **nguồn, điều kiện và thời điểm chốt**, nhưng không cần nhồi toàn bộ hợp đồng dữ liệu lên thẻ chính. Có thể mở phần giải thích chuyên sâu bằng nút/đường dẫn **có thể dùng bằng bàn phím**, đồng thời giữ chú thích thiết yếu ngay tại chỗ.

## 10. Rà soát hiển thị trên thiết bị nhỏ và khi xuất báo cáo

### 10.1. Bố cục đáp ứng (responsive)

Thử màn hình máy tính xách tay, màn hình hẹp và điện thoại nếu đây là thiết bị sử dụng thật. Với màn hình nhỏ, có thể chuyển từ ba cột KPI sang một cột và hiển thị bảng cuộn có chỉ dẫn; quan trọng là **không cắt mất nhãn, giá trị hoặc bộ lọc đang áp dụng**.

Kiểm tra vùng chạm của các nút/slicer đủ dễ thao tác, khoảng cách giúp tránh chọn nhầm, các danh sách có thể cuộn/đóng được. Không đặt nút “Xóa bộ lọc” quá sát một nút “Xuất dữ liệu” khi dễ gây thao tác sai.

### 10.2. Khi zoom hoặc đổi hướng thiết bị

Kiểm tra phóng to theo nhu cầu, thay đổi chiều dọc/ngang và tăng cỡ chữ nếu nền tảng hỗ trợ. Một KPI bị cắt từ “330 triệu VND” thành “330” là lỗi nghiêm trọng vì mất đơn vị. Nếu biểu đồ không thể trình bày rõ trên màn hình nhỏ, cung cấp bảng rút gọn hoặc góc xem chi tiết, thay vì cố thu nhỏ mọi chữ.

### 10.3. Khi xuất Excel, PDF hoặc in

Bản xuất phải giữ **kỳ, đơn vị, nguồn, bộ lọc và trạng thái dữ liệu** nếu cần để hiểu số. Với Excel, xem tiêu đề bảng, định dạng số/ngày, khả năng lọc và cấu trúc đọc; với PDF, rà soát thứ tự đọc, nhãn, độ tương phản và cấu trúc có thể truy cập theo khả năng phương thức xuất. **Bản dashboard đạt kiểm thử không có nghĩa tệp xuất đạt kiểm thử**.

Nếu bản xuất chia sẻ ngoài nhóm có RLS, phải bảo đảm **không rò dữ liệu vượt quyền**. Khả năng tiếp cận không đồng nghĩa bỏ qua phân quyền.

## 11. Ví dụ xuyên suốt: rà soát dashboard bán lẻ

Giả định báo cáo **“Kết quả bán hàng tháng 11/2026”** có các số liệu quản trị sau; đây là **dữ liệu giả lập**, không phải dữ liệu tổ chức thực. Đơn vị tiền là **triệu VND**, các giao dịch đã được chuẩn hóa, không có bản ghi trùng. Quy ước `Tiền bán sau hoàn = Tiền bán gộp − Khoản hoàn phát sinh trong kỳ` được sử dụng **chỉ cho ví dụ quản trị này**, không tự đồng nhất với doanh thu thuần đã ghi nhận kế toán.

| Vùng | Kênh | Đơn hoàn tất | Tiền bán gộp (triệu VND) | Hoàn tiền (triệu VND) | Tiền bán sau hoàn (triệu VND) |
|---|---|---:|---:|---:|---:|
| Bắc | WEB | 400 | 100 | 5 | **95** |
| Bắc | POS | 200 | 50 | 2 | **48** |
| Trung | WEB | 160 | 40 | 4 | **36** |
| Trung | POS | 140 | 35 | 1 | **34** |
| Nam | WEB | 300 | 75 | 6 | **69** |
| Nam | POS | 200 | 50 | 2 | **48** |
| **Tổng** | **Tất cả** | **1.400** | **350** | **20** | **330** |

Từ dữ liệu này:

- **Bắc:** `95 + 48 = 143 triệu VND`, **600 đơn**.
- **Trung:** `36 + 34 = 70 triệu VND`, **300 đơn**.
- **Nam:** `69 + 48 = 117 triệu VND`, **500 đơn**.
- **WEB:** `95 + 36 + 69 = 200 triệu VND`, **860 đơn**.
- **POS:** `48 + 34 + 48 = 130 triệu VND`, **540 đơn**.
- **Toàn báo cáo:** `143 + 70 + 117 = 330 triệu VND`, **1.400 đơn**.

**Lưu ý:** Tổng số đơn theo nhóm cộng được trong ví dụ vì giả định mỗi đơn thuộc **đúng một vùng và một kênh**, và số liệu đã được đếm đơn phân biệt theo nhóm. Nếu một đơn xuất hiện ở nhiều kênh, không thể mặc nhiên cộng `DISTINCTCOUNT(order_id)` từ nhiều nhóm để có số đơn toàn doanh nghiệp.

### 11.1. Thiết kế ban đầu có nhiều lỗi

Giả định nhóm thiết kế gửi bản dashboard có các đặc điểm:

1. Một thẻ KPI lớn chỉ ghi **“330”**, không có đơn vị hoặc định nghĩa.
2. Biểu đồ doanh số ba vùng dùng **ba màu** nhưng không có tên vùng ngay tại số liệu; chú giải nhỏ, tương phản thấp.
3. Bộ lọc **WEB** đang được chọn từ bookmark nhưng bị thu gọn, tiêu đề vẫn ghi “Toàn công ty”.
4. Chi tiết số chỉ hiện khi **hover** lên cột; không có bảng dữ liệu tương đương.
5. Tab đi qua các slicer nhưng **không tới được nút mở bảng chi tiết**.
6. Dòng cập nhật chỉ ghi “Yesterday”; dữ liệu thiếu ở một kho/nguồn không có cảnh báo.
7. Khi xem điện thoại, thẻ KPI bị cắt mất chữ “triệu VND”, nút reset nằm ngoài vùng nhìn thấy.
8. Xuất PDF chỉ có hình biểu đồ, không có ghi chú về bộ lọc và trạng thái nguồn.

**Kết quả được trình bày ở thẻ 330 trong khi bộ lọc WEB đang áp dụng là đặc biệt nguy hiểm**: nếu 330 là tổng toàn bộ kênh, thẻ không đồng bộ với filter; nếu thật sự được lọc theo WEB thì giá trị đúng của bộ dữ liệu ví dụ là **200 triệu VND**, không phải 330. Nhóm rà soát phải truy lại measure, phạm vi của thẻ và logic tương tác, thay vì chỉ đổi tiêu đề.

### 11.2. Sắp xếp nội dung và đường thao tác hợp lý

Một phương án cải thiện:

~~~text
KẾT QUẢ BÁN HÀNG THÁNG 11/2026
Kỳ: 01–30/11/2026 | Vùng: Tất cả | Kênh: Tất cả [Đặt lại bộ lọc]
Nguồn cập nhật: 07:00 ngày 01/12/2026 (GMT+7)

[Tiền bán sau hoàn] 330 triệu VND    [Đơn hoàn tất] 1.400 đơn

Tiền bán sau hoàn theo vùng (triệu VND)
Bắc    143
Nam    117
Trung   70

[Bảng dữ liệu tương đương theo vùng và kênh]
[Định nghĩa KPI, điều kiện bao gồm/loại trừ và trạng thái nguồn]
~~~

Đây là **phác thảo thứ tự thông tin**, không phải chứng nhận giao diện đã accessible. Cần kiểm thử control thực tế, đặc biệt trạng thái focus, thứ tự đọc, bảng dữ liệu, filter và bản xuất.

### 11.3. Nhiệm vụ người dùng có đáp án kiểm chứng

| Nhiệm vụ | Thao tác mong đợi | Kết quả đúng theo dữ liệu giả định |
|---|---|---|
| **T1. Đọc tổng kỳ** | Mở báo cáo ở trạng thái mặc định, nêu số tiền và đơn vị. | **330 triệu VND**, 1.400 đơn. |
| **T2. Lọc kênh WEB** | Chọn WEB, đọc lại phạm vi hiện hành. | **200 triệu VND**, 860 đơn. |
| **T3. Lọc Trung + WEB** | Chọn vùng Trung và WEB. | **36 triệu VND**, 160 đơn. |
| **T4. Trở về tất cả** | Dùng nút đặt lại, xác nhận vùng/kênh đều Tất cả. | Quay lại **330 triệu VND**, 1.400 đơn. |
| **T5. Xem chi tiết mà không dùng chuột** | Đi đến bảng dữ liệu bằng bàn phím, đọc số theo vùng. | Đọc được **Bắc 143, Trung 70, Nam 117** triệu VND và hiểu các đơn vị. |

Nếu T2 ra 330 thay vì 200, đó là vấn đề **bộ lọc không tác động đến KPI hoặc trạng thái hiển thị sai**. Nếu T3 hiển thị 0 do dữ liệu chưa nạp nhưng báo “không có giao dịch”, đó là lỗi **thông báo tình trạng dữ liệu**; không chỉ là bố cục.

## 12. Quy trình rà soát thực tế theo nhiều lớp

### Bước 1 – Chuẩn bị phạm vi và bằng chứng

Ghi tên báo cáo, trang, visual, phiên bản, môi trường, nhóm người xem, trình duyệt/thiết bị, cách phát hành, thời điểm dữ liệu và quyền được dùng. Chốt KPI quan trọng, tác vụ thực tế và trường hợp nhạy cảm (ví dụ thiếu dữ liệu, bộ lọc ẩn, quyền hạn chế).

### Bước 2 – Kiểm tra chuyên gia bằng checklist

Người rà soát đi từ tiêu đề, đơn vị, cách đặt nhãn, tương phản, bảng/biểu đồ, bộ lọc, trạng thái dữ liệu tới quyền truy cập và bản xuất. Ghi **vị trí, cách tái hiện và ảnh hưởng đến quyết định**, không chỉ chấm “đẹp/xấu”.

### Bước 3 – Kiểm tra thao tác và tiếp cận

Thử dùng **chỉ bàn phím**, tăng zoom, đọc bằng trình đọc màn hình phù hợp, xem trên màn hình nhỏ và kiểm tra bảng thay thế cho biểu đồ. Kết quả kiểm tra công cụ tự động có thể hỗ trợ phát hiện một số lỗi tương phản/cấu trúc, nhưng **không thay thế thử nghiệm thao tác thực tế**.

### Bước 4 – Kiểm thử nhiệm vụ với người dùng

Đưa nhiệm vụ có đáp án như T1–T5 cho người dùng mục tiêu. Tránh giải thích đường đi trước, không dẫn tay trong lúc thử nếu mục tiêu là đánh giá mức tự tìm hiểu. Ghi tỷ lệ hoàn thành, lỗi diễn giải, bước thao tác khiến người dùng bối rối và phản hồi bằng lời; mời người có phương thức tương tác khác nhau tham gia khi phù hợp và có sự đồng thuận.

### Bước 5 – Phân loại và xử lý lỗi

Phân biệt lỗi **tiếp cận**, **usability**, **chất lượng dữ liệu**, **định nghĩa KPI**, **quyền** và **giới hạn công cụ**. Giao đúng nhóm sở hữu và xác định điều kiện xác minh sau sửa.

### Bước 6 – Kiểm thử lại trên bản đã xuất bản

Không chỉ kiểm tra file thiết kế. Thử đúng **vai trò người xem**, thiết bị/trình duyệt và bản xuất dự kiến; kiểm tra những nhiệm vụ cũ và các phần dễ bị tác động bởi thay đổi bố cục hoặc bộ lọc.

## 13. Đánh giá usability bằng số liệu có mẫu số rõ ràng

Số liệu usability không thay thế việc quan sát chi tiết, nhưng giúp so sánh trước/sau một cải tiến.

| Chỉ số | Cách đo | Cần thận trọng |
|---|---|---|
| **Tỷ lệ hoàn thành nhiệm vụ** | Số lần người dùng tự hoàn thành đúng / tổng số lần thử đủ điều kiện. | Nêu rõ có được hỗ trợ hay không; không gộp nhiệm vụ có độ khó khác nhau mà không ghi chú. |
| **Tỷ lệ trả lời đúng** | Số câu trả lời đúng với số liệu đã đối soát / số câu cần trả lời. | Có thể hoàn thành thao tác nhưng hiểu sai đơn vị hoặc bộ lọc. |
| **Thời gian hoàn thành** | Thời gian từ lúc đọc yêu cầu đến khi hoàn tất, theo từng nhiệm vụ. | Nên xem phân bố/trung vị; tốc độ không phải tiêu chí duy nhất, đặc biệt với người dùng công nghệ hỗ trợ. |
| **Số lỗi thao tác** | Nhấp nhầm, mở sai trang, chọn sai filter, không reset được. | Phân loại theo mức độ ảnh hưởng; không phải mọi thao tác thêm đều là lỗi. |
| **Khả năng tự tìm lại** | Người xem có thể quay lại phạm vi mặc định mà không cần hướng dẫn? | Xem trạng thái lọc và chỉ dẫn có rõ hay không. |
| **Mức độ tin cậy/hiểu số liệu** | Người dùng giải thích được tên KPI, kỳ, đơn vị và giới hạn? | Không chỉ khảo sát “Bạn có thích dashboard không?”. |

**Ví dụ minh họa cách tính:** 5 người tham gia, mỗi người thử 4 nhiệm vụ, có **20 lượt thử hợp lệ**. Nếu **18 lượt hoàn thành đúng mà không được hướng dẫn**, tỷ lệ hoàn thành là `18/20 = 90%`. Nếu có **19 câu trả lời số liệu đúng** trên 20 câu, tỷ lệ trả lời đúng là `19/20 = 95%`. Hai tỷ lệ đo **hai điều khác nhau**; không được tuyên bố mọi người đều thành công chỉ vì tổng tỷ lệ cao.

Các ngưỡng như **90% hoàn thành** hay **không có lỗi nghiêm trọng** phải được nhóm dự án xác định theo **mức rủi ro và đối tượng sử dụng**, không tự coi chúng là chuẩn WCAG hoặc tiêu chuẩn ngành. Với dashboard dùng ra quyết định tài chính quan trọng, một lỗi khiến người xem hiểu nhầm đơn vị có thể không chấp nhận được dù tỷ lệ hoàn thành tổng thể cao.

## 14. Cách ghi và ưu tiên vấn đề

Một phiếu vấn đề nên có: **mã lỗi, trang/visual, phiên bản, bước tái hiện, kết quả thực tế, kết quả mong đợi, nhóm người bị ảnh hưởng, tác động nghiệp vụ, bằng chứng, mức ưu tiên, owner và trạng thái**.

| Mức ưu tiên minh họa | Dấu hiệu | Ví dụ |
|---|---|---|
| **Nghiêm trọng – chặn công bố** | Không thực hiện được nhiệm vụ thiết yếu; dễ dẫn tới quyết định sai; không có cách tiếp cận tương đương; hoặc vi phạm quyền dữ liệu. | KPI 330 triệu hiển thị như số WEB trong khi số WEB là 200; bảng chi tiết duy nhất không dùng được bằng bàn phím. |
| **Cao** | Người dùng mục tiêu thường đọc nhầm hoặc không thể thao tác một phần quan trọng. | Bộ lọc hiện hành không hiển thị; màu là cách duy nhất để phân biệt trạng thái. |
| **Trung bình** | Tăng thời gian, khó hiểu hoặc ảnh hưởng tác vụ phụ nhưng có cách thay thế phù hợp. | Tiêu đề nhóm chưa rõ, phải mở nhiều menu để về mặc định. |
| **Thấp** | Không gây sai số hoặc cản trở đáng kể nhưng cần cải thiện nhất quán. | Khoảng trắng chưa đều, nhãn chưa thống nhất viết hoa. |

Mức ưu tiên phụ thuộc **mức độ ảnh hưởng, tần suất sử dụng, phạm vi người bị ảnh hưởng, khả năng khắc phục và rủi ro nghiệp vụ**. Không hạ thấp vấn đề tiếp cận chỉ vì nhóm thử nghiệm ban đầu chưa có người dùng công nghệ hỗ trợ; cần đánh giá **người có nhu cầu sử dụng tính năng**.

### 14.1. Ví dụ phiếu ghi lỗi

~~~text
ID: ACC-014
Báo cáo: Kết quả bán hàng tháng 11/2026
Vị trí: Nút "Xem bảng số liệu" bên dưới biểu đồ theo vùng
Môi trường: Bản báo cáo đã xuất bản, desktop, tài khoản người xem
Cách tái hiện: Chỉ dùng Tab/Shift+Tab/Enter, thử mở bảng
Thực tế: Không thể đưa focus đến nút; không mở được bảng
Mong đợi: Có đường thao tác bàn phím để xem thông tin số tương đương
Ảnh hưởng: Người không dùng chuột không truy được số chi tiết của vùng
Ưu tiên: Nghiêm trọng nếu đây là đường duy nhất đến bảng
Owner: Nhóm thiết kế/triển khai báo cáo
Tiêu chí đóng: Thao tác được bằng bàn phím và đọc được bảng;
               kiểm thử lại trên bản đã xuất bản
~~~

## 15. Lưu ý khi triển khai trong Excel, Power BI, Tableau và Looker

Các nền tảng khác nhau về cách thể hiện focus, cấu trúc semantic, điều hướng biểu đồ, chế độ xuất và khả năng hỗ trợ công nghệ tiếp cận. Vì tính năng thay đổi theo phiên bản, nên **kiểm tra thực tế thay vì hứa rằng tất cả biểu đồ mặc định đáp ứng mọi yêu cầu**.

| Công cụ | Hạng mục cần kiểm tra trên sản phẩm cuối |
|---|---|
| **Excel** | Thứ tự và tên trang tính, tiêu đề bảng, định dạng số/ngày, khả năng điều hướng bàn phím, biểu đồ có giải thích/bảng dữ liệu, vùng in và tệp chia sẻ. |
| **Power BI** | Tiêu đề/alt text có ý nghĩa, thứ tự Tab, điều hướng slicer, focus trên visual, bộ lọc đang áp dụng, quan hệ và tương tác visual, RLS, giao diện mobile và bản xuất. |
| **Tableau** | Cấu trúc dashboard, nhãn sheet/biểu đồ, điều hướng và tương tác với filters, bảng số tương đương, quyền truy cập, bố cục thiết bị và nội dung xuất. |
| **Looker** | Tiêu đề tile/Explore, tên trường/measure dễ hiểu, filter và quyền, phương thức xem bảng/đồ thị, thứ tự điều hướng, nội dung xuất/chia sẻ. |

Ví dụ, việc thiết lập **alt text và thứ tự focus** trong một tệp xây dựng báo cáo là hữu ích, nhưng **sau khi nhúng báo cáo vào cổng thông tin nội bộ**, người dùng có thể gặp một lớp điều hướng, bộ lọc hoặc phân quyền khác. Cần kiểm thử **đường truy cập cuối cùng mà họ thực sự sử dụng**.

## 16. Bài thực hành: rà soát và sửa dashboard có rủi ro

Sử dụng **bộ số liệu giả định tại mục 11**. Nhóm BI gửi một dashboard có giao diện như sau:

- Thẻ lớn ghi “**Sales = 330**” nhưng không ghi kỳ, đơn vị hay công thức.
- Slicer đang chọn **WEB** từ một bookmark, được thu gọn và không có dòng trạng thái lọc.
- Biểu đồ theo vùng dùng ba màu đỏ/vàng/xanh, chỉ xem giá trị qua hover, không có bảng thay thế.
- Trạng thái cập nhật hiển thị “Yesterday”.
- Người dùng bàn phím không mở được chi tiết, còn ở điện thoại nút reset bị khuất.
- Khi xuất PDF, bộ lọc và đơn vị bị mất.

**Yêu cầu:**

1. Chỉ ra **ít nhất sáu vấn đề** về khả năng tiếp cận, usability hoặc diễn giải; giải thích tác động với công việc.
2. Đề xuất cấu trúc hiển thị mới: **tiêu đề, trạng thái bộ lọc, hai KPI, một biểu đồ và bảng tương đương**, cùng cách thông báo dữ liệu thiếu.
3. Với bộ lọc **WEB**, tiền bán sau hoàn và số đơn phải là bao nhiêu? Với bộ lọc **Trung + WEB** thì sao? Khi reset thì sao?
4. Viết **ba nhiệm vụ kiểm thử** có đáp án, trong đó ít nhất một nhiệm vụ yêu cầu sử dụng **bàn phím** và một nhiệm vụ yêu cầu đọc đúng **đơn vị số**.
5. Viết một phiếu lỗi ở mức **nghiêm trọng** và đề xuất điều kiện đóng lỗi có thể kiểm chứng trên bản đã xuất bản.

### Đáp án tự đối chiếu

**1. Các vấn đề có thể nêu:** thiếu đơn vị/định nghĩa KPI, bộ lọc WEB bị ẩn, tên “Toàn công ty” không đúng phạm vi, dùng màu làm tín hiệu duy nhất, giá trị chỉ có hover, thiếu bảng thay thế, điều hướng bàn phím không hoàn chỉnh, mốc cập nhật mơ hồ, không dùng được reset trên mobile và PDF mất ngữ cảnh. Một số lỗi là **rủi ro sai KPI/phạm vi**, không chỉ lỗi mỹ thuật.

**2. Bố cục đề xuất:** tiêu đề “Kết quả bán hàng tháng 11/2026”; trạng thái “Vùng: Tất cả · Kênh: WEB · Cập nhật 07:00 01/12/2026 (GMT+7)” với nút đặt lại; KPI “Tiền bán sau hoàn **200 triệu VND**”, “Đơn hoàn tất **860 đơn**”; biểu đồ theo vùng có tên và số; bảng theo vùng/kênh dùng được bằng nhiều phương thức; cảnh báo riêng “Chưa nhận đủ dữ liệu” khi nguồn thiếu.

**3. Số kiểm tra:**

| Trạng thái lọc | Tiền bán sau hoàn | Đơn hoàn tất |
|---|---:|---:|
| **WEB, mọi vùng** | **200 triệu VND** | **860 đơn** |
| **WEB, vùng Trung** | **36 triệu VND** | **160 đơn** |
| **Reset: mọi kênh, mọi vùng** | **330 triệu VND** | **1.400 đơn** |

**4. Ví dụ nhiệm vụ:** (i) “Hãy đọc tổng tiền bán sau hoàn và đơn vị ở trạng thái mặc định” → **330 triệu VND**; (ii) “Chỉ dùng bàn phím, đến bảng số và cho biết tiền bán vùng Bắc” → **143 triệu VND**; (iii) “Chọn Trung/WEB rồi reset, xác nhận hai trạng thái số” → **36 triệu VND và 160 đơn**, sau reset **330 triệu VND và 1.400 đơn**. Người kiểm thử cần ghi có tự hoàn thành hay phải được hướng dẫn.

**5. Ví dụ lỗi nghiêm trọng:** Bộ lọc WEB đang áp dụng nhưng thẻ KPI vẫn hiển thị **330 triệu VND** như tổng đúng cho WEB, trong khi giá trị đúng là **200 triệu VND**. Tiêu chí đóng: khi WEB được chọn, thẻ nêu rõ phạm vi và trả **200 triệu VND**; khi reset trả **330 triệu VND**; cách chọn/reset có thể sử dụng và trạng thái lọc hiển thị; kết quả đối soát với bảng nguồn đúng.

Không cần đưa nguyên một quy chuẩn kỹ thuật vào đáp án: điều quan trọng là **mỗi phát hiện có tác động cụ thể, cách sửa và cách kiểm chứng kết quả**.

## 17. Checklist trước khi phê duyệt báo cáo

- [ ] Đã xác định người dùng, nhiệm vụ nghiệp vụ và phạm vi quyền cần kiểm thử.
- [ ] Tiêu đề, KPI, đơn vị, kỳ, nguồn, mốc cập nhật và trạng thái dữ liệu được giải thích rõ.
- [ ] Giao diện có thứ bậc thông tin, thứ tự đọc hợp lý và không gây quá tải.
- [ ] Chữ/đồ họa thiết yếu có độ tương phản phù hợp; **không phụ thuộc duy nhất vào màu** để truyền tải thông tin.
- [ ] Biểu đồ có nhãn và bảng dữ liệu/tương đương phù hợp; có thể truy xuất số chính xác mà không chỉ hover.
- [ ] Điều hướng, bộ lọc, nút reset và phần chi tiết có thể sử dụng bằng bàn phím; focus nhìn thấy và không bị mắc kẹt.
- [ ] Tên control, thứ tự đọc, biểu đồ/bảng và thông báo trạng thái được kiểm tra bằng công nghệ hỗ trợ khi phù hợp.
- [ ] Khi zoom, đổi kích thước màn hình hoặc xem trên điện thoại, không mất nhãn, số hoặc điều khiển quan trọng.
- [ ] Filter hiện hành, tương tác visual và RLS được thể hiện/truy vết theo quyền hợp lệ.
- [ ] Phân biệt số **0**, dữ liệu **không tồn tại**, **chưa đủ**, **không có quyền** và **lỗi tải**.
- [ ] Bản in/xuất/chia sẻ giữ thông tin cần thiết và không làm lộ dữ liệu vượt quyền.
- [ ] Người dùng mục tiêu đã thực hiện các nhiệm vụ có đáp án; ghi lỗi diễn giải, thời gian và nhu cầu hỗ trợ.
- [ ] Các lỗi ảnh hưởng quyết định hoặc ngăn truy cập nhiệm vụ cốt lõi đã khắc phục và **kiểm thử lại trên bản đã xuất bản**.
- [ ] Có người chịu trách nhiệm tiếp nhận phản hồi, theo dõi phiên bản và rà soát sau mỗi lần đổi KPI, giao diện hoặc nguồn dữ liệu.

**Kết luận:** Rà soát khả năng tiếp cận và tính dễ sử dụng của báo cáo không chỉ là bước hoàn thiện hình thức. Đó là cách bảo đảm **người được phép sử dụng có thể tiếp cận nội dung, nhận biết đúng phạm vi lọc, đọc được đơn vị, thao tác không bị cản trở và đưa ra kết luận đúng từ số liệu**. Một báo cáo BI đáng tin phải được kiểm chứng **cả bằng dữ liệu đối soát lẫn hành vi sử dụng thực tế**, rồi được giám sát khi báo cáo thay đổi.
