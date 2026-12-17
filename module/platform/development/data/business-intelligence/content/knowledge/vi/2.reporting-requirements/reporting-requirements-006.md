# Lập danh mục báo cáo và ưu tiên theo giá trị, công sức và rủi ro

Trong một dự án **Business Intelligence (BI)**, yêu cầu “làm dashboard cho phòng kinh doanh” chưa đủ để bắt đầu phát triển. Trước khi xây dựng bảng tính, mô hình dữ liệu hay bảng điều khiển bằng Excel, Power BI, Tableau hoặc Looker, nhóm BI cần biết **ai ra quyết định gì, cần chỉ số nào, dữ liệu có đáng tin không và làm yêu cầu nào trước**. Danh mục báo cáo (*report catalog*) là điểm chung để tiếp nhận, rà soát, ưu tiên, triển khai và duy trì các nhu cầu báo cáo phục vụ quyết định kinh doanh.

Bài học thuộc chương **Nhu cầu báo cáo**, tập trung vào cách xây dựng một danh mục có thể quản trị, sau đó dùng **giá trị kinh doanh, công sức và rủi ro** để lập thứ tự thực hiện. Các ví dụ là số liệu giả định dùng để học phương pháp; không đại diện cho dữ liệu hoặc cam kết của một doanh nghiệp cụ thể.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Chuyển yêu cầu báo cáo mơ hồ thành mục danh mục có **mục đích quyết định, người sở hữu, chỉ số, phạm vi và tiêu chí nghiệm thu**.
2. Thiết kế một biểu mẫu danh mục đủ thông tin để phát hiện báo cáo trùng lặp, thiếu định nghĩa KPI và phụ thuộc dữ liệu.
3. Chấm điểm và xếp hạng yêu cầu theo **giá trị, công sức, rủi ro triển khai**, đồng thời tách riêng yêu cầu bắt buộc và rủi ro do trì hoãn.
4. Chuyển bảng điểm thành kế hoạch giao hàng dựa trên **phụ thuộc, năng lực đội ngũ và điều kiện sẵn sàng**.
5. Thiết lập quy trình cập nhật danh mục, quản lý thay đổi, nghiệm thu và đánh giá giá trị sau khi đưa báo cáo vào sử dụng.

## 1. Danh mục báo cáo giải quyết vấn đề gì?

Khi một tổ chức có nhiều phòng ban, các vấn đề thường xuất hiện đồng thời:

- Hai phòng ban có dashboard “doanh thu” nhưng số khác nhau vì **kỳ ghi nhận, đơn hủy, hoàn tiền hoặc bộ lọc** không giống nhau.
- Nhiều nhóm yêu cầu báo cáo gần trùng, gây lặp dữ liệu, chi phí phát triển và bảo trì.
- Báo cáo được làm vì “sếp muốn xem”, nhưng không có **quyết định cụ thể** nào sẽ dùng đến nó.
- Yêu cầu gấp chen ngang mọi kế hoạch trong khi rủi ro dữ liệu, phân quyền và nghiệm thu chưa được làm rõ.
- Báo cáo ít được dùng vẫn được làm mới, còn nhu cầu có giá trị cao bị trì hoãn.

**Danh mục báo cáo** là bản ghi có cấu trúc về mỗi nhu cầu báo cáo: mục tiêu, người dùng, phạm vi dữ liệu, chỉ số, chủ sở hữu, rủi ro, trạng thái và quyết định ưu tiên. Danh mục có thể bắt đầu bằng một bảng Excel hoặc bảng quản lý công việc, sau đó liên kết đến Power BI, Tableau hoặc Looker khi hệ thống trưởng thành.

Cần phân biệt ba đối tượng:

| Đối tượng | Ý nghĩa | Ví dụ |
|---|---|---|
| **Yêu cầu báo cáo** (*report request*) | Nhu cầu chưa được xác nhận và phê duyệt | “Muốn biết kênh nào bán tốt để điều chỉnh ngân sách tuần tới.” |
| **Báo cáo/dashboard** (*report asset*) | Sản phẩm đã được định nghĩa hoặc triển khai | “Hiệu quả bán hàng theo kênh — cập nhật hằng ngày.” |
| **Chỉ số dùng chung** (*metric/KPI*) | Quy tắc tính được quản trị và tái sử dụng trên nhiều báo cáo | “Doanh thu thuần = doanh thu đơn hợp lệ − giá trị hoàn/giảm theo quy định.” |

Một yêu cầu có thể **được đáp ứng bởi báo cáo sẵn có**; một dashboard có thể phục vụ nhiều yêu cầu; một KPI xuất hiện trong nhiều dashboard. Không nhất thiết mỗi yêu cầu mới phải tạo ra một báo cáo mới.

## 2. Tiếp nhận yêu cầu từ quyết định kinh doanh

### 2.1. Hỏi về quyết định trước khi hỏi loại biểu đồ

Một buổi trao đổi hiệu quả nên xác nhận:

1. **Người quyết định:** ai sẽ dùng kết quả? Ai có quyền chốt định nghĩa và nghiệm thu?
2. **Câu hỏi kinh doanh:** quyết định nào đang bị thiếu thông tin? Khi nào phải quyết định?
3. **Hành động tiếp theo:** kết quả vượt/ngược ngưỡng nào sẽ làm người dùng thay đổi hành động?
4. **Nhịp ra quyết định:** theo ngày, tuần, tháng hay theo sự kiện? Tần suất dữ liệu cần có thật sự là bao nhiêu?
5. **Phạm vi:** đơn vị kinh doanh, địa lý, cửa hàng, kênh, sản phẩm, khách hàng và kỳ thời gian nào?
6. **Chỉ số:** tử số, mẫu số, đơn vị, bộ lọc, thời điểm ghi nhận và nguồn nào được tin cậy?
7. **Mức chi tiết:** người dùng cần tổng quan, drill-down tới đâu, có cần xuất dữ liệu chi tiết?
8. **Báo cáo hiện có:** điều gì ở báo cáo cũ chưa đáp ứng? Có thể chỉnh sửa hoặc gộp nhu cầu không?
9. **Điều kiện vận hành:** thời hạn, người cấp dữ liệu, yêu cầu truy cập và người phản hồi khi dữ liệu có lỗi?
10. **Tiêu chí thành công:** báo cáo được coi là hữu ích khi giúp rút ngắn thời gian, giảm sai sót hay cải thiện quyết định gì?

Ví dụ, thay vì ghi “Làm dashboard bán hàng”, hãy ghi rõ:

> Mỗi sáng ngày làm việc, trưởng kinh doanh cần xác định kênh nào lệch mục tiêu doanh thu thuần so với cùng số ngày của kỳ trước, để quyết định phân bổ hoạt động bán hàng trong cuộc họp 9:00. Báo cáo phải lọc theo kênh và khu vực, hiện số đơn và doanh thu thuần, ghi rõ thời điểm dữ liệu đã khóa sổ.

Yêu cầu sau có **đối tượng, thời điểm, quyết định, chỉ số, phạm vi** và căn cứ đánh giá hiệu quả; nhờ đó nhóm BI có thể ước lượng công sức và kiểm thử.

### 2.2. Phân biệt giải pháp mong muốn với nhu cầu thật

Người dùng có thể đề xuất “cần 20 biểu đồ”, “cần thời gian thực”, “cần file Excel tải về”. Nhóm BI nên hỏi “để làm gì?” và đánh giá chi phí tương xứng:

- Ra quyết định mỗi tuần có thể chỉ cần làm mới dữ liệu hằng ngày.
- Cảnh báo một KPI vượt ngưỡng có thể hữu ích hơn dashboard phức tạp.
- Nếu chỉ cần hai chỉ số ở cuộc họp định kỳ, có thể mở rộng báo cáo đang có.
- Nếu yêu cầu chứa dữ liệu cá nhân nhạy cảm, cần xem xét **quyền truy cập và nguyên tắc tối thiểu hóa dữ liệu** ngay từ bước tiếp nhận.

Không chuyển yêu cầu thành bản thiết kế chi tiết trước khi xác định vấn đề cần giải quyết.

## 3. Xây dựng danh mục báo cáo chuẩn hóa

### 3.1. Các trường dữ liệu cần có

Một danh mục cơ bản nên có các nhóm thông tin sau:

| Nhóm | Trường gợi ý | Vì sao cần |
|---|---|---|
| **Định danh** | Mã yêu cầu duy nhất, tên chuẩn, mô tả ngắn, loại sản phẩm | Tránh trùng tên và theo dõi lịch sử |
| **Nhu cầu** | Câu hỏi kinh doanh, quyết định hỗ trợ, chỉ số thành công | Kiểm tra giá trị thực tế |
| **Con người** | Người yêu cầu, người quyết định, chủ sở hữu nghiệp vụ, chủ sở hữu kỹ thuật | Làm rõ trách nhiệm |
| **Người dùng** | Nhóm sử dụng, số người dự kiến, vai trò truy cập | Xác định phạm vi và bảo mật |
| **Nội dung** | KPI và từ điển định nghĩa, chiều phân tích, độ hạt dữ liệu, bộ lọc | Chống hiểu sai và đếm trùng |
| **Vận hành** | Tần suất sử dụng, thời điểm cập nhật, độ trễ chấp nhận, thời hạn | Thiết kế công việc làm mới |
| **Dữ liệu** | Nguồn dữ liệu, độ sẵn sàng, chất lượng, phụ thuộc, ranh giới quyền | Ước tính rủi ro và khả thi |
| **Ưu tiên** | Điểm giá trị, công sức, rủi ro triển khai, mức tin cậy, lý do ưu tiên | Ra quyết định nhất quán |
| **Quản lý** | Trạng thái, ngày cập nhật, người phê duyệt, phiên bản, liên kết sản phẩm | Theo dõi vòng đời |
| **Nghiệm thu** | Kịch bản đối soát, ngưỡng sai lệch, người ký duyệt, KPI sử dụng | Quyết định khi nào hoàn tất |

**Không bắt buộc mọi trường phải điền ngay lúc nhận yêu cầu.** Có thể phân biệt *thông tin tối thiểu để tiếp nhận* và *thông tin bắt buộc trước khi duyệt triển khai*. Ví dụ, đầu vào mới có thể chưa biết chính xác bảng nguồn, nhưng không thể phê duyệt triển khai nếu chưa có chủ sở hữu KPI và đường đi truy cập hợp lệ.

Các **trường chọn từ danh sách chuẩn** (trạng thái, phòng ban, tần suất, mức sẵn sàng) giúp lọc và báo cáo tồn đọng; trường diễn giải vẫn cần cho quyết định, giả định và rủi ro.

### 3.2. Một bản ghi ví dụ

| Trường | Giá trị minh họa |
|---|---|
| Mã | **R01** |
| Tên chuẩn | Tổng quan doanh thu và đơn hàng theo kênh hằng ngày |
| Người sử dụng / quyết định | Trưởng kinh doanh: điều chỉnh ưu tiên kênh trong cuộc họp buổi sáng |
| Chỉ số | Đơn hợp lệ, doanh thu thuần, mức đạt mục tiêu, biến động so với kỳ chuẩn |
| Độ hạt & bộ lọc | Ngày × kênh; lọc khu vực và nhóm sản phẩm |
| Nguồn dữ liệu | Hệ thống đơn hàng và bảng mục tiêu đã được phê duyệt |
| Tần suất & dữ liệu mới nhất | Dùng hằng ngày; dữ liệu ngày trước được chốt trước cuộc họp |
| Phụ thuộc | Quy tắc hủy/hoàn và đối soát đơn hàng từ yêu cầu R02 |
| Người nghiệm thu | Chủ sở hữu nghiệp vụ kinh doanh cùng người phụ trách dữ liệu |
| Tiêu chí nghiệm thu | Tổng đơn/doanh thu đối soát với nguồn chuẩn; lọc đúng; người dùng thử thành công 3 tình huống quyết định |

Các trường trên là ví dụ về cấu trúc; **quy tắc doanh thu thuần phải được thống nhất chính thức** trước khi ghi vào từ điển KPI. Không tự mặc định rằng dữ liệu đơn hàng ở mọi doanh nghiệp đều có cùng cách ghi nhận.

### 3.3. Chuẩn hóa và loại trùng trước khi chấm điểm

Trước khi tạo mục mới, tra danh mục theo **quyết định cần hỗ trợ, KPI, tập người dùng, chiều phân tích, nhịp cập nhật**; tránh chỉ so khớp tên. Sau đó phân loại:

- **Dùng lại** báo cáo hiện hữu nếu chức năng và quyền truy cập đáp ứng.
- **Mở rộng** báo cáo nếu nhu cầu chỉ cần thêm bộ lọc/KPI với định nghĩa nhất quán.
- **Tạo mới** khi có quyết định, logic, nguồn hoặc nhu cầu vận hành khác biệt thực sự.
- **Từ chối/hoãn có lý do** khi không có quyết định rõ, trùng lặp hoặc dữ liệu chưa đủ điều kiện.

Ghi liên kết từ yêu cầu đến báo cáo thực thi và từ báo cáo đến KPI chuẩn để có thể truy vết. Khi có thay đổi lớn về định nghĩa hoặc nguồn, ghi phiên bản; không sửa âm thầm các số liệu đã được dùng cho quyết định trước đó.

## 4. Chấm điểm ưu tiên: giá trị, công sức và rủi ro

Một bảng điểm giúp các bên so sánh yêu cầu bằng cùng tiêu chí, nhưng **không thay thế phê duyệt, nghĩa vụ bắt buộc hoặc kiểm soát dữ liệu**.

### 4.1. Định nghĩa ba tiêu chí

**Giá trị (V — Value):** lợi ích kỳ vọng nếu báo cáo được dùng đúng cách, bao gồm mức quan trọng của quyết định, mức tác động có thể đo, phạm vi người dùng, tần suất sử dụng và mức khẩn cấp trong hoạt động. *Giá trị báo cáo* không đồng nghĩa trực tiếp với doanh thu mà báo cáo hiển thị.

**Công sức (E — Effort):** nguồn lực cần để hoàn thành giải pháp đủ dùng và nghiệm thu: xác minh dữ liệu, mô hình hóa, tính KPI, thiết kế, kiểm thử, phân quyền và hướng dẫn sử dụng. Có thể ước tính bằng người-ngày, sau đó chuyển thành thang điểm. Ghi riêng chi phí duy trì định kỳ để tránh chọn một sản phẩm dễ làm nhưng tốn công vận hành mãi về sau.

**Rủi ro triển khai (R — Delivery risk):** khả năng và mức độ hậu quả nếu làm sai hoặc không giao được như cam kết: dữ liệu chưa đáng tin, định nghĩa tranh chấp, nguồn không ổn định, thiếu người phê duyệt, quyền truy cập chưa được giải quyết, phụ thuộc khó kiểm soát.

**Phải tách rủi ro triển khai khỏi rủi ro trì hoãn.** Một báo cáo bắt buộc do cam kết kiểm toán có thể **khó triển khai và rủi ro cao** nhưng vẫn phải được đưa vào kế hoạch theo hạn. Không trừ điểm bắt buộc chỉ vì báo cáo khó.

### 4.2. Thang điểm mẫu 1–5

Đội BI nên thống nhất các mốc trước khi chấm. Bảng dưới là **quy ước minh họa**, có thể điều chỉnh theo quy mô tổ chức:

| Điểm | Giá trị V (cao hơn là tốt) | Công sức E (cao hơn là tốn hơn) | Rủi ro R (cao hơn là rủi ro hơn) |
|---:|---|---|---|
| **1** | Ít người dùng, ít ảnh hưởng tới quyết định | ≤ 1 người-ngày | Nguồn ổn định, định nghĩa rõ, rủi ro nhỏ |
| **2** | Hỗ trợ cải thiện cục bộ có thể quan sát | 2–3 người-ngày | Chủ yếu cấu hình, ít phụ thuộc |
| **3** | Hữu ích cho quyết định định kỳ của một bộ phận | 4–5 người-ngày | Một số bất định về dữ liệu/phê duyệt |
| **4** | Tác động nhiều nhóm hoặc quyết định quan trọng | 6–9 người-ngày | Phụ thuộc lớn hoặc dữ liệu cần xử lý phức tạp |
| **5** | Tác động chiến lược, giá trị/thiệt hại đáng kể nếu không có | ≥ 10 người-ngày | Rủi ro trọng yếu chưa xử lý, khả năng giao đúng thấp |

Điểm giá trị nên có **bằng chứng**: ví dụ số giờ đối soát thủ công mỗi tuần, số quyết định chậm, chi phí sai sót, người dùng thực, thời hạn kinh doanh. Điểm rủi ro cần ghi **sự kiện có thể xảy ra, tác động và cách giảm thiểu**, tránh nhãn mơ hồ như “khó” hoặc “nguy hiểm”.

**Mức tin cậy của ước lượng** là thông tin riêng. Ví dụ một yêu cầu có V=5 nhưng bằng chứng lợi ích yếu cần được đưa vào bước khám phá, chưa nên coi giá trị 5 là chắc chắn. Nếu nhiều người chấm điểm, họ nên thống nhất quy ước và lý do đánh giá.

### 4.3. Công thức điểm ưu tiên có trọng số

Giả sử tổ chức muốn ưu tiên giá trị 50%, công sức 30% và rủi ro 20%, trên cùng thang 1–5:

**Điểm ưu tiên = 0,50 × V + 0,30 × (6 − E) + 0,20 × (6 − R).**

Trong đó, đảo chiều E và R bằng **6 − điểm** để công sức/rủi ro càng thấp thì ưu tiên càng cao. Điểm thu được trong khoảng 1–5. Trọng số 50/30/20 là **quy ước thảo luận**, không phải tiêu chuẩn bắt buộc hoặc phép đo lợi ích tuyệt đối.

Nếu bảng Excel đặt V ở cột D, E ở cột E, R ở cột F (dòng 2), công thức là:

~~~excel
=0.5*D2+0.3*(6-E2)+0.2*(6-F2)
~~~

Với bảng Excel dùng dấu phẩy thập phân, phải điều chỉnh dấu theo thiết lập vùng. Nên bảo vệ ô công thức, dùng danh sách chọn từ 1 tới 5 và lưu lịch sử thay đổi trọng số.

**Một quy tắc nền:** trước khi xếp hạng, xử lý yêu cầu có **hạn bắt buộc, nghĩa vụ pháp lý/hợp đồng, quyền truy cập dữ liệu** hoặc vấn đề chất lượng dữ liệu nghiêm trọng bằng luồng quyết định riêng. Điểm ưu tiên không tự động cho phép phát hành báo cáo chưa đạt kiểm soát.

## 5. Ví dụ: lập danh mục và lựa chọn thứ tự triển khai

Một nhóm BI có sáu yêu cầu mới. Dữ liệu và thời lượng dưới đây đều là **giả định để luyện tập**; mỗi người-ngày là một ngày công của một người. Đánh giá E dựa trên quy tắc ở mục 4; R là **rủi ro triển khai**, không phải rủi ro do trì hoãn.

| Mã | Yêu cầu báo cáo | V | E | R | Ước tính công (người-ngày) | Điểm ưu tiên |
|---|---|---:|---:|---:|---:|---:|
| **R01** | Tổng quan doanh thu/đơn theo kênh hằng ngày | 5 | 2 | 2 | 3 | **4,50** |
| **R02** | Đối soát đơn, hủy và hoàn để chuẩn hóa KPI | 5 | 3 | 2 | 4 | **4,20** |
| **R03** | Hiệu quả quảng cáo theo kênh và chiến dịch | 4 | 3 | 3 | 5 | **3,50** |
| **R04** | Lợi nhuận theo nhóm khách và kỳ mua | 5 | 5 | 5 | 12 | **3,00** |
| **R05** | Cảnh báo tồn kho và sản phẩm có nguy cơ hết hàng | 4 | 4 | 3 | 6 | **3,20** |
| **R06** | Đối soát quyền truy cập báo cáo phục vụ kiểm toán cam kết | 3 | 3 | 4 | 5 | **2,80** |

R01 và R02 được kỳ vọng tạo giá trị cao cho điều hành; R04 có thể có tác động lớn nhưng đòi hỏi nhiều quy tắc phân bổ chi phí và xử lý dữ liệu chưa xác nhận. R06 được giả định là **có hạn bắt buộc theo cam kết nội bộ** và cần thẩm định bảo mật, nên thuộc luồng ưu tiên có điều kiện riêng.

Ví dụ kiểm tra phép tính:

- R01: 0,50 × 5 + 0,30 × (6 − 2) + 0,20 × (6 − 2) = 2,50 + 1,20 + 0,80 = **4,50**.
- R04: 0,50 × 5 + 0,30 × (6 − 5) + 0,20 × (6 − 5) = 2,50 + 0,30 + 0,20 = **3,00**.
- R06: 0,50 × 3 + 0,30 × (6 − 3) + 0,20 × (6 − 4) = 1,50 + 0,90 + 0,40 = **2,80**.

Nếu **chỉ xét điểm** và chưa tính ngoại lệ, thứ tự là **R01 → R02 → R03 → R05 → R04 → R06**. Đây mới là danh sách để thảo luận, chưa phải lịch giao hàng.

### 5.1. Thêm phụ thuộc và năng lực thực tế

Giả sử nhóm có **9 người-ngày dành cho sprint** và R01 cần số liệu đơn được xác nhận bởi quy trình đối soát của R02. Khi **không có hạn bắt buộc trong sprint**, một phương án hợp lý là:

1. Hoàn thành **R02 (4 người-ngày)** để chốt cách xử lý hủy/hoàn, đối soát nguồn và định nghĩa KPI.
2. Hoàn thành **R01 (3 người-ngày)** trên dữ liệu đã đối soát, nghiệm thu cùng người dùng.
3. Dành **2 người-ngày còn lại** cho kiểm thử tích hợp, tài liệu và dự phòng.

Điểm R01 cao hơn R02, nhưng **R02 được làm trước vì là tiền đề chất lượng dữ liệu**. Nếu ưu tiên theo đúng thứ tự điểm mà bỏ phụ thuộc, có thể phải sửa lại R01.

Ở một kịch bản khác, **R06 đến hạn bắt buộc trong sprint**. Sau khi xác nhận đủ người có thẩm quyền phê duyệt và xử lý, nhóm có thể dành **5 người-ngày cho R06** và **4 người-ngày cho R02** (tổng cộng 9 người-ngày), sau đó chuyển R01 sang sprint tiếp theo. Cách sắp xếp này xử lý hạn của R06 và chuẩn bị dữ liệu để triển khai R01. R06 chỉ được phát hành khi vượt qua bước kiểm soát truy cập; hạn bắt buộc không phải lý do bỏ qua an toàn dữ liệu. Nếu điều kiện an toàn chưa thể đáp ứng trước hạn, cần báo chủ sở hữu cam kết để điều chỉnh kế hoạch và quyết định xử lý.

Các con số trên chỉ minh họa năng lực lập kế hoạch. Không lấy tổng điểm ưu tiên làm “tổng lợi ích” hay chọn tùy tiện tổ hợp có điểm cao nhất: cần cân nhắc **phụ thuộc, kỳ hạn, năng lực theo kỹ năng, vận hành và kiểm thử**.

### 5.2. Kiểm tra độ nhạy của xếp hạng

Điểm số phụ thuộc cách chọn trọng số. Nếu chiến lược thay đổi, hãy thử các kịch bản:

| Trọng số (V / E / R) | R01 | R02 | R03 | R04 | R05 | R06 |
|---|---:|---:|---:|---:|---:|---:|
| **50% / 30% / 20%** | 4,50 | 4,20 | 3,50 | 3,00 | 3,20 | 2,80 |
| **70% / 20% / 10%** | 4,70 | 4,50 | 3,70 | 3,80 | 3,50 | 2,90 |

Với bộ trọng số 70/20/10, R04 vượt R03 và R05 nhờ giá trị kỳ vọng cao, dù công sức và rủi ro vẫn lớn. Thay đổi này **không làm mất các điều kiện phụ thuộc và kiểm soát bắt buộc**.

**Đừng chọn trọng số chỉ để hợp thức hóa kết quả mong muốn.** Thống nhất trọng số, thang điểm, danh sách yêu cầu và các ngoại lệ trước cuộc họp phê duyệt; sau đó ghi lại lý do quyết định cuối cùng. Nếu xếp hạng đảo mạnh khi thay trọng số một chút, nên xem lại bằng chứng V/E/R thay vì tin tuyệt đối vào một điểm số.

## 6. Từ bảng xếp hạng đến lộ trình giao hàng

Một danh sách điểm ưu tiên thường cần thêm **ba lớp quyết định**.

### 6.1. Điều kiện bắt buộc và quyền phát hành

Kiểm tra trước khi duyệt triển khai hoặc phát hành:

- Có **chủ sở hữu nghiệp vụ** xác nhận câu hỏi, định nghĩa KPI và giá trị không?
- Dữ liệu có nguồn chính thức, quyền sử dụng và mức chất lượng đủ tin cậy không?
- Báo cáo có dữ liệu cá nhân/nhạy cảm hay tác động lớn nếu sai? Ai phê duyệt quyền truy cập?
- Có hạn pháp lý/hợp đồng hoặc kỳ vận hành không thể bỏ lỡ? Hậu quả trì hoãn là gì?
- Có điều kiện **chưa thể khắc phục** khiến phát hành phải bị chặn không?

Ví dụ: khi thiếu quy tắc phân quyền trên dữ liệu khách hàng, lựa chọn đúng có thể là **ưu tiên hoàn thành kiểm soát truy cập** trước, rồi mới xuất bản báo cáo.

### 6.2. Quan hệ phụ thuộc và năng lực

Có thể vẽ sơ đồ phụ thuộc ngắn:

~~~mermaid
flowchart TD
    A["Nguồn đơn hàng và quy tắc KPI"] --> B["R02: Đối soát và chuẩn hóa"]
    B --> C["R01: Tổng quan doanh thu"]
    C --> D["R03: Mở rộng phân tích kênh"]
    E["Quy tắc phân bổ chi phí"] --> F["R04: Lợi nhuận theo nhóm khách"]
    G["Dữ liệu tồn kho tin cậy"] --> H["R05: Cảnh báo tồn kho"]
    I["Phê duyệt truy cập"] --> J["R06: Đối soát quyền cho kiểm toán"]
~~~

Mũi tên thể hiện **phụ thuộc minh họa của chương trình**, không khẳng định R03 luôn bắt buộc phụ thuộc R01 ở mọi tổ chức.

Với mỗi yêu cầu, tách **công sức xây dựng** và **công sức duy trì**; xem ai phải cung cấp dữ liệu, ai kiểm tra quy tắc nghiệp vụ và ai nghiệm thu. Kế hoạch phải tính thêm thời gian họp xác nhận, xử lý lỗi, kiểm thử và bàn giao. Không lập cam kết chỉ bằng cách cộng số ngày lập dashboard.

### 6.3. Phân loại danh mục để hành động

| Nhóm quyết định | Điều kiện điển hình | Cách xử lý |
|---|---|---|
| **Làm ngay** | Giá trị rõ, dữ liệu đủ tin cậy, năng lực đáp ứng | Đưa vào sprint sau khi kiểm tra phụ thuộc |
| **Bắt buộc theo hạn** | Có nghĩa vụ và ngày chốt được xác nhận | Lập đường găng, chủ sở hữu và điều kiện phát hành |
| **Khám phá trước** | Giá trị lớn nhưng nguồn/định nghĩa chưa chắc | Timebox khảo sát dữ liệu, thử mẫu, chấm lại E/R |
| **Gộp/tái sử dụng** | Nhu cầu đã được báo cáo hiện hữu đáp ứng phần lớn | Chỉnh sửa hoặc cấp quyền phù hợp |
| **Hoãn/cất danh mục** | Giá trị thấp, thiếu người sử dụng hoặc thiếu dữ liệu | Ghi lý do, điều kiện mở lại và ngày đánh giá |

Không biến phân loại thành nhãn vĩnh viễn: giá trị, nhu cầu, rủi ro và trạng thái dữ liệu có thể thay đổi.

## 7. Quản trị vòng đời của danh mục

### 7.1. Trạng thái đề xuất

~~~mermaid
flowchart LR
    A["Mới tiếp nhận"] --> B["Đang làm rõ"]
    B --> C["Đã chấm điểm"]
    C --> D["Đã phê duyệt"]
    D --> E["Đang triển khai"]
    E --> F["Chờ nghiệm thu"]
    F --> G["Đang sử dụng"]
    G --> H["Lưu trữ/ngừng dùng"]
    B --> I["Gộp / từ chối / hoãn"]
    C --> I
    F --> E
~~~

Mỗi trạng thái cần điều kiện chuyển rõ ràng. Ví dụ **Đã phê duyệt** yêu cầu có KPI, nguồn, quyền truy cập, người nghiệm thu, ước tính và ưu tiên được ghi lại; **Đang sử dụng** yêu cầu đã đối soát dữ liệu, thử quyền, nghiệm thu và có chủ sở hữu vận hành.

### 7.2. Trách nhiệm và nhịp rà soát

| Vai trò | Trách nhiệm chính |
|---|---|
| **Người yêu cầu** | Mô tả quyết định và giá trị kỳ vọng; phản hồi bản thử |
| **Chủ sở hữu nghiệp vụ/KPI** | Chốt định nghĩa, bộ lọc, tiêu chí nghiệm thu, thứ tự ưu tiên nghiệp vụ |
| **Nhóm BI/data** | Xác minh nguồn, ước lượng E/R, thiết kế, kiểm thử, ghi tài liệu |
| **Chủ sở hữu dữ liệu/bảo mật** | Phê duyệt phạm vi dữ liệu và quyền truy cập theo chính sách |
| **Người quyết định danh mục** | Cân đối giá trị, hạn, nguồn lực và ngoại lệ; ghi lý do phê duyệt |

Tổ chức nhỏ có thể gộp nhiều vai trò vào một người nhưng vẫn cần biết **ai chịu trách nhiệm quyết định cuối cùng**.

Một nhịp làm việc thực tế:

- **Khi phát sinh yêu cầu:** cấp mã, kiểm tra trùng, ghi quyết định cần hỗ trợ và người liên quan.
- **Hằng tuần hoặc mỗi sprint:** làm rõ yêu cầu mới, cập nhật V/E/R, kiểm tra phụ thuộc và chốt năng lực.
- **Khi phát hành:** lưu liên kết báo cáo, ngày khóa số liệu, kết quả kiểm thử, quyền truy cập, người nghiệm thu.
- **Hằng tháng/quý:** xem lượt dùng, quyết định đã hỗ trợ, lỗi dữ liệu, chi phí duy trì; gộp hoặc dừng báo cáo không còn giá trị.

Tránh dùng **số lượt mở dashboard** làm thước đo giá trị duy nhất: báo cáo quản trị quan trọng có thể chỉ dùng một lần mỗi tháng nhưng ảnh hưởng lớn đến quyết định. Nên hỏi người dùng đã ra quyết định gì dựa trên số liệu và thời gian chuẩn bị có giảm hay không.

### 7.3. Tiêu chí nghiệm thu phải kiểm chứng được

Thay vì ghi “dashboard đẹp, dữ liệu đúng”, dùng điều kiện quan sát:

- Tổng doanh thu/đơn hàng khớp **nguồn chuẩn** theo kỳ và quy tắc chốt dữ liệu đã thống nhất; mọi sai lệch có log và người xử lý.
- Công thức KPI, bộ lọc, múi giờ, định nghĩa đơn hủy/hoàn được xác nhận.
- Người dùng thử được các tình huống quyết định đại diện và truy vết số liệu tổng đến chi tiết.
- Quyền của từng nhóm dùng dữ liệu được kiểm tra; dữ liệu nhạy cảm chỉ hiển thị cho vai trò được phép.
- Lịch làm mới, cảnh báo lỗi và người nhận sự cố đã được thiết lập.
- Tài liệu sử dụng, nguồn dữ liệu, chủ sở hữu và lịch sử thay đổi được đính kèm vào mục danh mục.

Tỷ lệ dung sai đối soát, độ trễ dữ liệu và mục tiêu thời gian phản hồi cần do các bên liên quan thống nhất theo nghiệp vụ; **không tự đặt ngưỡng chung** cho mọi loại báo cáo.

## 8. Các lỗi ưu tiên thường gặp và cách tránh

| Lỗi | Hậu quả | Cách phòng tránh |
|---|---|---|
| Xếp theo “ai yêu cầu lớn tiếng nhất” | Yêu cầu giá trị cao bị chen ngang | Bảng tiêu chí chung, người ra quyết định danh mục |
| Chấm công sức chỉ theo thời gian vẽ dashboard | Không đủ thời gian làm dữ liệu, QA và phân quyền | Ước tính trọn vòng từ nguồn đến nghiệm thu |
| Dùng một điểm rủi ro cho cả *nguy cơ làm sai* và *nguy cơ không làm* | Báo cáo bắt buộc bị đẩy xuống cuối | Tách rủi ro triển khai, rủi ro trì hoãn và hạn bắt buộc |
| Xem điểm 4,5 như lợi ích bằng tiền | Ưu tiên giả chính xác | Lưu giả định, bằng chứng, phương pháp và độ tin cậy |
| Chấm nhiều yêu cầu trùng nhau | Lãng phí nguồn lực, tăng số KPI mâu thuẫn | Tra cứu và gộp trước khi chấm |
| Bỏ qua phụ thuộc dữ liệu | Làm lại báo cáo sau khi đổi KPI | Lập sơ đồ phụ thuộc và điều kiện sẵn sàng |
| Không xác định người nghiệm thu | Báo cáo làm xong nhưng không ai sử dụng | Chỉ duyệt khi có người dùng và tiêu chí đo được |
| Không rà soát sau phát hành | Báo cáo lỗi thời vẫn tốn công làm mới | Theo dõi sử dụng, lỗi, giá trị và ngừng dùng khi hợp lý |

## 9. Thực hành với danh mục mẫu

**Đề bài:** Dùng đúng dữ liệu R01–R06 trong mục 5 và công thức điểm 50/30/20.

1. Tính lại điểm của **R03** và **R05**; giải thích tại sao R03 đứng trước R05 theo quy tắc đang dùng.
2. Nếu giá trị R03 được đánh giá lại từ **V=4 lên V=5**, giữ nguyên E/R, điểm mới là bao nhiêu? Có vượt R02 không?
3. Với năng lực **9 người-ngày**, giả sử R06 **không** đến hạn sprint và R02 là điều kiện bắt buộc để nghiệm thu R01, đề xuất một kế hoạch triển khai khả thi. Ghi cả thời gian kiểm thử/dự phòng.
4. Nếu R06 **đến hạn bắt buộc** và được xác nhận cần phê duyệt truy cập trước khi phát hành, hãy nói rõ quy tắc điều chỉnh kế hoạch.
5. Một yêu cầu mới có mô tả “Cho phòng kinh doanh thêm 10 biểu đồ doanh thu”. Nêu **ít nhất năm câu hỏi** cần làm rõ trước khi chấm điểm.

### Tự đối chiếu

1. R03 = 0,50×4 + 0,30×3 + 0,20×3 = **3,50**; R05 = 0,50×4 + 0,30×2 + 0,20×3 = **3,20**. Trong bảng điểm giả định, giá trị ngang nhau nhưng R03 cần ít công sức hơn.
2. R03 mới = 0,50×5 + 0,30×3 + 0,20×3 = **4,00**; vẫn **thấp hơn R02 = 4,20**. Việc tăng V cần dựa trên bằng chứng thay vì chỉnh điểm để nâng hạng.
3. **R02 (4 ngày) → R01 (3 ngày) → kiểm thử/dự phòng (2 ngày)** là một phương án 9 ngày. Cần phối hợp người chủ sở hữu dữ liệu và nghiệm thu thực tế.
4. Tách R06 khỏi xếp hạng điểm thuần; xác nhận hạn, quyền truy cập, người phê duyệt, công sức và năng lực. Nếu dành 5 ngày cho R06, chỉ còn 4 ngày; không được tự phát hành R01 khi R02 chưa đủ điều kiện. Cần công bố hạng mục bị lùi và lý do.
5. Ví dụ hỏi: ai quyết định? Quyết định gì? Bao lâu cần một lần? Báo cáo hiện có thiếu gì? Định nghĩa doanh thu nào? Theo kênh/khu vực/sản phẩm nào? Nguồn dữ liệu chính thức nào? Ai nghiệm thu và kiểm soát truy cập?

### Checklist khi chốt ưu tiên

- [ ] Mỗi yêu cầu có mã, chủ sở hữu, người dùng và **quyết định được hỗ trợ**.
- [ ] Đã tra cứu và gộp yêu cầu trùng; KPI có định nghĩa, nguồn và độ hạt rõ.
- [ ] Có thang điểm V/E/R, người chấm, bằng chứng và mức tin cậy.
- [ ] Rủi ro **triển khai** được phân biệt với rủi ro **trì hoãn** và hạn bắt buộc.
- [ ] Đã kiểm tra phụ thuộc dữ liệu, quyền truy cập và chất lượng trước khi duyệt.
- [ ] Kế hoạch phản ánh năng lực thực tế, thời gian đối soát và nghiệm thu.
- [ ] Lý do xếp hạng, ngoại lệ, người phê duyệt và ngày rà soát được ghi lại.
- [ ] Báo cáo đã phát hành có người vận hành, lịch làm mới và cách đánh giá giá trị sử dụng.

**Ghi nhớ:** Danh mục tốt không phải là danh sách càng dài càng đầy đủ. Đó là **hệ thống quản trị nhu cầu báo cáo có thể truy vết**, giúp tổ chức biết vì sao báo cáo tồn tại, báo cáo nào đáng làm trước và điều kiện nào phải được đáp ứng để kết quả BI hỗ trợ quyết định kinh doanh một cách đáng tin cậy.
