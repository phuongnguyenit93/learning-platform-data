# Dùng bảng tính để lập ma trận, phân tích chênh lệch và so sánh phương án

## Mục tiêu bài học

Sau bài này, bạn có thể:

- Thiết kế bảng tính để truy vết một nhu cầu đến tiêu chí kiểm chứng, bằng chứng và kết luận.
- Lập ma trận Fit-Gap cho hai phương án CRM mà không biến nhận xét chủ quan thành điểm số có vẻ chính xác.
- Tính điểm có trọng số, kiểm tra điều kiện bắt buộc và xử lý dữ liệu chưa đủ.
- Kiểm tra độ nhạy của kết quả trước khi đề xuất phương án cho người quyết định.

Trong BUSINESS_ANALYSIS, bảng tính giúp BA tổ chức thông tin đã thu thập từ khảo sát, mô hình quy trình, quy tắc nghiệp vụ và kiểm thử nghiệm thu. Một bảng điểm không thay thế việc xác nhận yêu cầu hoặc kiểm chứng giải pháp. Giá trị của nó nằm ở khả năng trả lời: **đang so sánh điều gì, dựa vào bằng chứng nào, còn chênh lệch nào và điều gì có thể làm thay đổi quyết định?**

## 1. Chọn đúng loại ma trận

| Loại bảng | Một dòng đại diện cho | Câu hỏi được trả lời |
|---|---|---|
| Ma trận truy vết yêu cầu | Một liên kết giữa mã yêu cầu và mã tài liệu hoặc ca kiểm thử | Yêu cầu này được mô hình hóa và nghiệm thu ở đâu? |
| Ma trận Fit-Gap | Một tiêu chí đối với một phương án | Phương án đáp ứng đến đâu, còn thiếu gì? |
| Bảng tổng hợp phương án | Một phương án | Phương án nào đủ điều kiện so sánh và có kết quả tốt hơn theo tiêu chí đã thống nhất? |
| Nhật ký quyết định | Một quyết định hoặc một thay đổi giả định | Ai chấp nhận đánh đổi nào, khi nào phải xem lại? |

Nếu một yêu cầu có ba ca kiểm thử, bảng truy vết có thể có ba dòng với cùng mã yêu cầu và ba mã kiểm thử khác nhau. Không nhét danh sách mã vào một ô rồi đếm số ô để kết luận độ bao phủ. Cần đếm yêu cầu duy nhất và kiểm tra kết quả của các ca kiểm thử liên quan.

Ví dụ cấu trúc truy vết:

| Ma_YC | Nguon_nhu_cau | Ma_quy_trinh | Ma_quy_tac | Ma_test | Trang_thai_test |
|---|---|---|---|---|---|
| CRM-R01 | Phỏng vấn vận hành | BPMN-NhapKH | RULE-ChuanHoaSDT | TC-01 | Đạt |
| CRM-R01 | Phỏng vấn vận hành | BPMN-NhapKH | RULE-ChuanHoaSDT | TC-02 | Chưa chạy |

Chỉ một ca đạt chưa đủ để ghi toàn bộ CRM-R01 đã được nghiệm thu. Các mã trên minh họa cách nối bảng tính với sản phẩm BA; không hàm ý phải có BPMN hay DMN cho mọi yêu cầu.

## 2. Từ nhu cầu đến tiêu chí có thể kiểm tra

Nhận xét như “CRM dễ dùng”, “báo cáo mạnh” hoặc “tích hợp tốt” chưa đủ để chấm điểm. BA cần chuyển chúng thành kết quả quan sát được, có phạm vi và điều kiện kiểm tra.

Một dòng tiêu chí nên có:

1. **Mã ổn định:** không dùng số thứ tự dòng làm mã nghiệp vụ.
2. **Phát biểu nhu cầu:** bên sử dụng muốn đạt kết quả gì.
3. **Điều kiện chấp nhận:** dữ liệu đầu vào, thao tác và kết quả mong đợi.
4. **Trọng số:** mức quan trọng tương đối khi so sánh.
5. **Cờ bắt buộc:** không được dùng điểm tốt ở tiêu chí khác để bù cho tiêu chí này.
6. **Nguồn xác nhận:** người có thẩm quyền và tài liệu đã thống nhất tiêu chí.

Không sửa tiêu chí chỉ vì một phương án làm tốt hoặc làm kém trong buổi trình diễn. Khi nhu cầu thay đổi thật sự, ghi lý do và chạy lại cùng bộ tiêu chí cho cả hai phương án.

### Trọng số và điều kiện bắt buộc là hai khái niệm khác nhau

- Trọng số cao làm một tiêu chí ảnh hưởng nhiều hơn đến tổng điểm.
- Điều kiện bắt buộc quyết định phương án có được đưa vào danh sách cân nhắc hay không.
- Tiêu chí bắt buộc vẫn có thể có trọng số để phân biệt các phương án đều đã vượt ngưỡng. Tuy nhiên, tổng điểm không được phép “cứu” phương án đã không đạt điều kiện bắt buộc.
- Thiếu bằng chứng không đồng nghĩa với đã chứng minh không đáp ứng.

Ngưỡng điểm trong bài này là quy ước mô phỏng được thống nhất trước khi đánh giá, không phải chuẩn áp dụng cho mọi dự án.

## 3. Thiết kế sổ làm việc dễ kiểm tra

Bài thực hành dùng ba trang tính với tên chính xác:

| Trang tính | Nội dung | Quy tắc |
|---|---|---|
| TieuChi | Danh mục yêu cầu, tiêu chí chấp nhận, trọng số, cờ bắt buộc | Một mã yêu cầu chỉ xuất hiện một lần |
| FitGap | Kết quả đánh giá từng yêu cầu cho từng CRM | Một cặp mã yêu cầu và phương án chỉ có một dòng |
| TongHop | Công thức tổng hợp, tình trạng đủ dữ liệu, điều kiện bắt buộc | Không nhập tay tổng điểm |

Tài liệu bằng chứng và nhật ký quyết định có thể đặt ở trang riêng hoặc liên kết đến nơi lưu đã được cấp quyền. Mỗi bằng chứng cần chỉ rõ phiên bản giải pháp, cấu hình, dữ liệu kiểm tra, kết quả và người xác nhận. Trong bài mô phỏng này, toàn bộ bằng chứng được mô tả ngay bên dưới để người học không cần tài liệu ngoài.

### Các thiết lập nên làm trước khi nhập dữ liệu

- Không gộp ô trong vùng dữ liệu. Mỗi cột có một loại giá trị.
- Dùng danh sách chọn cho phương án; chỉ nhận CRM-A hoặc CRM-B.
- Cột điểm chỉ nhận số nguyên từ 0 đến 4, được phép để trống khi chưa đánh giá.
- Trọng số là số dương, tổng bằng 100; cờ bắt buộc chỉ nhận 0 hoặc 1.
- Định dạng phần trăm, tiền và ngày đúng loại; không lưu “20 điểm” hoặc “15%” thành chuỗi nếu còn phải tính toán.
- Cố định hàng tiêu đề, bật bộ lọc, khóa vùng công thức và phân biệt ô nhập với ô tính.
- Không chỉ dùng màu để truyền đạt trạng thái. Có nhãn chữ để người khác lọc và đọc được.
- Khi thêm dòng, mở rộng tất cả vùng công thức và kiểm tra dữ liệu. Ví dụ của bài cố định ở 5 tiêu chí và 10 dòng đánh giá.

Quyền bảo vệ ô chủ yếu giúp tránh sửa nhầm, không thay thế quyền truy cập tài liệu. Trước khi chia sẻ, kiểm tra cả trang ẩn, ghi chú, liên kết và lịch sử có thể được người nhận truy cập; dùng dữ liệu giả lập khi đào tạo.

## 4. Thang điểm Fit-Gap và cách ghi bằng chứng

Dùng cùng một thang cho cả hai CRM:

| Điểm | Ý nghĩa trong bài | Cách giải thích |
|---:|---|---|
| 4 | Đạt toàn bộ tiêu chí bằng chức năng chuẩn hoặc cấu hình thông thường đã kiểm chứng | Fit, không cần thành phần bổ sung |
| 3 | Đạt toàn bộ tiêu chí qua tiện ích bổ sung đã kiểm chứng, được phép dùng trong phương án | Fit có điều kiện, phải giữ phụ thuộc triển khai |
| 2 | Chỉ đạt một phần; còn khoảng trống chức năng cần xử lý | Gap, chưa đạt toàn bộ tiêu chí |
| 1 | Chỉ có cách làm thủ công thay thế, không đạt kết quả yêu cầu | Gap lớn |
| 0 | Đã kiểm chứng không đáp ứng tiêu chí | Không đáp ứng |
| Trống | Chưa đánh giá hoặc chưa có đủ bằng chứng | Chưa biết, không quy thành 0 |

Trong tình huống này, tiện ích ở mức 3 đã được đưa vào phạm vi và chi phí dự kiến của phương án. Không được cho điểm 3 chỉ vì một bên hứa sẽ phát triển thêm.

Với tiêu chí bắt buộc, phương án phải đạt ít nhất 3 và có bằng chứng hợp lệ. Với tiêu chí không bắt buộc, điểm dưới 3 không tự động loại phương án nhưng vẫn phải ghi gap, tác động và hướng xử lý.

### Ghi gap đủ để hành động

“Chưa hỗ trợ báo cáo” quá chung chung. Một mô tả tốt hơn là:

> Không lọc đồng thời vùng và tháng trên báo cáo cơ hội. Người quản lý phải xuất dữ liệu rồi lọc thủ công, làm chậm việc đối chiếu báo cáo. Cần kiểm chứng báo cáo bổ sung trước khi chấp nhận đóng gap.

Phân biệt rõ:

- **Hiện trạng đã chứng minh:** tính năng nào đang có, kết quả kiểm tra ra sao.
- **Giải pháp đề xuất:** cấu hình, tiện ích, tùy chỉnh, thay đổi quy trình hay chấp nhận hạn chế.
- **Việc chưa chứng minh:** ai kiểm chứng, điều kiện nào để chấp nhận và mốc ra quyết định.

Nếu có ước tính chi phí xử lý gap, ghi đơn vị, phạm vi, nguồn và phần chưa chắc chắn. Không cộng chi phí theo từng dòng một cách máy móc: một tiện ích có thể xử lý nhiều gap, còn hai phương án CRM là hai lựa chọn thay thế, không phải hai khoản phải cộng chung.

## 5. Tình huống thực hành: so sánh hai phương án CRM

### 5.1. Bối cảnh và giả định

Doanh nghiệp muốn thay bảng theo dõi khách hàng và cơ hội bán hàng bằng một CRM. CRM-A và CRM-B là hai **phương án giải pháp giả lập**, không phải ba hồ sơ nhà cung cấp.

Bài này chỉ phân tích mức phù hợp chức năng và phụ thuộc triển khai. Kết quả chưa phải quyết định mua, vì chưa đánh giá đầy đủ chi phí vòng đời, bảo mật, vận hành, hợp đồng hoặc năng lực nhà cung cấp. Dữ liệu của bài không dùng để suy ra kết quả của một bài lựa chọn nhà cung cấp khác.

Hai phương án được kiểm tra trên cùng một bộ dữ liệu và cùng tiêu chí. Các tiện ích được mô tả ở mức 3 là thành phần có sẵn, đã kiểm chứng trong phương án tương ứng. Mọi khoảng trống ở mức 2 vẫn đang mở.

### 5.2. Dữ liệu trang TieuChi

Nhập bảng sau vào A1:E6. Cột D là trọng số theo **điểm phần trăm**, nhập 25 chứ không nhập 25%. Cột E dùng 1 cho bắt buộc và 0 cho không bắt buộc.

| A: Ma_YC | B: Nhu_cau | C: Tieu_chi_chap_nhan | D: Trong_so | E: Bat_buoc |
|---|---|---|---:|---:|
| CRM-R01 | Nhập khách hàng không trùng | Nhập 100 dòng có 90 số điện thoại khác nhau sau chuẩn hóa và 10 dòng lặp các số đã có; kết quả còn 90 khách hàng, có nhật ký 10 dòng trùng | 25 | 1 |
| CRM-R02 | Quản lý cơ hội theo quy trình bán | Có hai luồng bán hàng, mỗi luồng 5 giai đoạn; chuyển giai đoạn được lưu người sửa và thời điểm | 25 | 1 |
| CRM-R03 | Báo cáo cơ hội theo vùng và tháng | Lọc đồng thời vùng và tháng; bộ kiểm tra 120 cơ hội có đúng 12 cơ hội vùng Bắc trong tháng 6 | 20 | 0 |
| CRM-R04 | Xuất dữ liệu để chuyển hệ thống | Xuất toàn bộ 90 khách hàng và 100 cơ hội của bộ kiểm tra chuyển đổi; giữ mã liên kết và tiếng Việt | 15 | 1 |
| CRM-R05 | Nhắc công việc quá hạn | Mỗi ngày gửi email nhắc người phụ trách về công việc quá hạn, không chỉ hiển thị nhắc trong ứng dụng | 15 | 0 |

Các bộ kiểm tra phục vụ tiêu chí khác nhau: bộ báo cáo có 120 cơ hội, còn bộ kiểm tra chuyển đổi có 100 cơ hội. Không cộng chúng hoặc lấy kết quả của bộ này làm chuẩn cho bộ kia. Trong một dự án thật, mã bộ dữ liệu và quy tắc chuẩn hóa số điện thoại phải được lưu cùng bằng chứng.

Kiểm tra tổng trọng số:

    =SUM(D2:D6)

Kết quả phải là 100. Chưa chốt trọng số hoặc tổng khác 100 thì chưa diễn giải kết quả dưới dạng điểm trên 100.

### 5.3. Bộ bằng chứng mô phỏng

Các mã dưới đây là tham chiếu nội bộ của bài, không phải liên kết tới tài liệu thật.

| Mã bằng chứng | Kết quả quan sát được |
|---|---|
| A01 | CRM-A nhập bằng chức năng chuẩn, còn đúng 90 khách hàng và ghi 10 dòng trùng |
| A02 | Tiện ích luồng bán hàng của CRM-A chạy đủ hai luồng, mỗi luồng 5 giai đoạn, có người sửa và thời điểm |
| A03 | CRM-A chỉ lọc được tháng, trả 41 cơ hội tháng 6; chưa có bộ lọc vùng đồng thời nên chưa cho được kết quả 12 |
| A04 | CRM-A xuất chuẩn đủ 90 khách hàng, 100 cơ hội, giữ mã liên kết và tiếng Việt |
| A05 | CRM-A gửi email nhắc quá hạn hằng ngày bằng cấu hình chuẩn |
| B01 | Tiện ích nhập của CRM-B cho đúng 90 khách hàng và nhật ký 10 dòng trùng |
| B02 | CRM-B đáp ứng đầy đủ hai luồng bán hàng và lịch sử thay đổi bằng chức năng chuẩn |
| B03 | CRM-B lọc đồng thời vùng Bắc và tháng 6, trả đúng 12 cơ hội từ bộ 120 cơ hội |
| B04 | Tiện ích xuất của CRM-B cho đủ 90 khách hàng, 100 cơ hội, giữ mã liên kết và tiếng Việt |
| B05 | CRM-B chỉ nhắc trong ứng dụng, chưa gửi email nhắc quá hạn hằng ngày |

### 5.4. Dữ liệu nhập trang FitGap

Nhập các cột A:G tại hàng 1; dữ liệu CRM-A ở hàng 2–6 và CRM-B ở hàng 7–11, theo đúng thứ tự bảng dưới.

| A: Ma_YC | B: Phuong_an | C: Diem | D: Bang_chung | E: Gap_hoac_phu_thuoc | F: Huong_xu_ly | G: Chu_tri |
|---|---|---:|---|---|---|---|
| CRM-R01 | CRM-A | 4 | A01 | Không có gap theo tiêu chí | Giữ cấu hình đã kiểm chứng | Vận hành bán hàng |
| CRM-R02 | CRM-A | 3 | A02 | Phụ thuộc tiện ích luồng bán hàng | Đưa tiện ích vào cấu hình triển khai và kiểm thử hồi quy | CNTT |
| CRM-R03 | CRM-A | 2 | A03 | Chưa lọc đồng thời vùng và tháng | Kiểm chứng báo cáo bổ sung; chưa coi gap đã đóng | BA |
| CRM-R04 | CRM-A | 4 | A04 | Không có gap theo tiêu chí | Lưu cấu hình xuất và kiểm tra lại trước chuyển đổi | CNTT |
| CRM-R05 | CRM-A | 4 | A05 | Không có gap theo tiêu chí | Giữ lịch nhắc và mẫu email đã kiểm chứng | Vận hành bán hàng |
| CRM-R01 | CRM-B | 3 | B01 | Phụ thuộc tiện ích nhập | Giữ tiện ích trong cấu hình triển khai | CNTT |
| CRM-R02 | CRM-B | 4 | B02 | Không có gap theo tiêu chí | Giữ cấu hình đã kiểm chứng | Vận hành bán hàng |
| CRM-R03 | CRM-B | 4 | B03 | Không có gap theo tiêu chí | Lưu bộ lọc và bộ kiểm tra | BA |
| CRM-R04 | CRM-B | 3 | B04 | Phụ thuộc tiện ích xuất | Giữ tiện ích và kiểm thử lại khi nâng cấp | CNTT |
| CRM-R05 | CRM-B | 2 | B05 | Chưa gửi email nhắc quá hạn | Thử phương án bổ sung hoặc xin chấp nhận hạn chế | Vận hành bán hàng |

Thêm các tiêu đề công thức:

| Cột | Tiêu đề |
|---|---|
| H | Trong_so |
| I | Bat_buoc |
| J | Hop_le |
| K | Diem_quy_doi |
| L | Vi_pham_bat_buoc |

Đây là dạng dữ liệu dài: mỗi dòng là một cặp yêu cầu và phương án. Khi số phương án tăng, bảng không phải thêm một cụm cột cho mỗi phương án; có thể tổng hợp bằng bộ lọc, công thức hoặc bảng tổng hợp động.

## 6. Tạo công thức có kiểm soát

Các công thức dùng tên hàm tiếng Anh và dấu phẩy phân cách tham số. Nếu thiết lập bảng tính yêu cầu dấu chấm phẩy, đổi dấu phân cách tham số tương ứng. Không thay mã phương án hoặc tên trang tính.

### 6.1. Tra cứu thuộc tính của tiêu chí

Tại FitGap!H2:

    =IFERROR(VLOOKUP(A2,TieuChi!$A$2:$E$6,4,FALSE),"")

Tại FitGap!I2:

    =IFERROR(VLOOKUP(A2,TieuChi!$A$2:$E$6,5,FALSE),"")

Sao chép xuống hàng 11. Dấu $ giữ cố định vùng danh mục khi sao chép. Tham số FALSE yêu cầu khớp mã chính xác.

IFERROR ở đây chỉ giúp lộ trạng thái thiếu dữ liệu dưới dạng ô trống; không được coi ô trống đó là giá trị hợp lệ. Việc kiểm tra ở cột J sẽ chặn dòng này khỏi tổng điểm.

### 6.2. Kiểm tra một dòng đủ điều kiện tính điểm

Tại FitGap!J2, nhập một công thức liên tục:

    =IFERROR(IF(AND(COUNTIF(TieuChi!$A$2:$A$6,A2)=1,OR(B2="CRM-A",B2="CRM-B"),COUNTIFS($A$2:$A$11,A2,$B$2:$B$11,B2)=1,ISNUMBER(H2),H2>0,OR(I2=0,I2=1),ISNUMBER(C2),C2=INT(C2),C2>=0,C2<=4,LEN(TRIM(D2))>0),1,0),0)

Sao chép xuống hàng 11. Kết quả 1 nghĩa là:

- Mã yêu cầu tồn tại đúng một lần trong danh mục.
- Phương án thuộc danh sách được phép.
- Cặp yêu cầu và phương án không bị trùng trong vùng dữ liệu.
- Trọng số là số dương, cờ bắt buộc thuộc tập 0 hoặc 1.
- Điểm là số nguyên trong khoảng 0–4.
- Có mã bằng chứng, không chỉ có khoảng trắng.

Kết quả 0 yêu cầu người đánh giá kiểm tra dòng dữ liệu. Công thức chỉ xác nhận ô bằng chứng đã được nhập; BA vẫn phải mở và kiểm tra bằng chứng có thật, còn hiệu lực, phù hợp tiêu chí hay không. Một mã gõ sai hoặc tài liệu chỉ có lời hứa không trở thành bằng chứng đạt chỉ nhờ công thức.

### 6.3. Tính điểm quy đổi và cờ vi phạm

Tại FitGap!K2:

    =IF(J2=1,H2*C2/4,"")

Tại FitGap!L2:

    =IF(AND(I2=1,J2=1,C2<3),1,0)

Sao chép cả hai xuống hàng 11.

Mỗi tiêu chí đóng góp tối đa bằng trọng số của nó. Ví dụ CRM-A ở CRM-R02 được 3/4 × 25 = 18,75 điểm. Khi tổng trọng số là 100, tổng điểm quy đổi nằm trong khoảng 0–100.

Cột L chỉ đánh dấu **vi phạm đã có dữ liệu hợp lệ**. Khi thiếu bằng chứng, cột L có thể bằng 0 nhưng phương án chưa được coi là đạt; tình trạng thiếu dữ liệu phải được chặn riêng ở trang TongHop.

### 6.4. Tổng hợp và ngăn xếp hạng khi dữ liệu chưa đầy đủ

Tại TongHop, tạo các cột và nhập CRM-A vào A2, CRM-B vào A3:

| Cột | Tiêu đề | Ý nghĩa |
|---|---|---|
| A | Phuong_an | Tên phương án |
| B | So_dong | Số dòng đánh giá của phương án |
| C | So_dong_hop_le | Số dòng được phép tính điểm |
| D | So_vi_pham_bat_buoc | Số tiêu chí bắt buộc đã xác nhận không đạt |
| E | Tong_diem | Điểm trên 100, để trống nếu dữ liệu chưa đủ |
| F | Trang_thai | Điều kiện sử dụng kết quả |

Nhập các công thức hàng 2, rồi sao chép xuống hàng 3.

B2:

    =COUNTIF(FitGap!$B$2:$B$11,A2)

C2:

    =SUMIFS(FitGap!$J$2:$J$11,FitGap!$B$2:$B$11,A2)

D2:

    =SUMIFS(FitGap!$L$2:$L$11,FitGap!$B$2:$B$11,A2)

E2:

    =IF(AND(SUM(TieuChi!$D$2:$D$6)=100,B2=COUNTA(TieuChi!$A$2:$A$6),C2=B2),SUMIFS(FitGap!$K$2:$K$11,FitGap!$B$2:$B$11,A2),"")

F2:

    =IF(SUM(TieuChi!$D$2:$D$6)<>100,"LOI TRONG SO",IF(OR(B2<>COUNTA(TieuChi!$A$2:$A$6),C2<>B2),"CHUA DU DU LIEU",IF(D2>0,"KHONG QUA DIEU KIEN","DU DE SO SANH")))

Thứ tự kiểm tra ở đây có chủ ý:

1. Kiểm tra tổng trọng số.
2. Kiểm tra đủ dòng và tất cả dòng hợp lệ.
3. Kiểm tra vi phạm tiêu chí bắt buộc.
4. Chỉ khi không còn vấn đề mới cho phép dùng tổng điểm để so sánh.

Nếu đồng thời thiếu dữ liệu và có vi phạm đã xác nhận, F vẫn báo CHUA DU DU LIEU theo thứ tự trên; D vẫn cho thấy vi phạm đã biết. Không hiểu nhãn thiếu dữ liệu là đã xóa vi phạm.

Điểm E có thể vẫn hiển thị cho phương án đủ dữ liệu nhưng không qua điều kiện bắt buộc. Đó là số phục vụ chẩn đoán, không phải quyền được xếp hạng. Nếu tạo bảng xếp hạng, chỉ đưa các dòng có F = DU DE SO SANH vào đó.

## 7. Diễn giải kết quả và kiểm tra độ nhạy

Đừng kết luận chỉ bằng câu “CRM-A cao điểm hơn”. Phải nêu cả phạm vi, chênh lệch và đánh đổi.

Với dữ liệu ban đầu:

| Tiêu chí | Trọng số | Điểm quy đổi CRM-A | Điểm quy đổi CRM-B |
|---|---:|---:|---:|
| CRM-R01 | 25 | 25,00 | 18,75 |
| CRM-R02 | 25 | 18,75 | 25,00 |
| CRM-R03 | 20 | 10,00 | 20,00 |
| CRM-R04 | 15 | 15,00 | 11,25 |
| CRM-R05 | 15 | 15,00 | 7,50 |
| **Tổng** | **100** | **83,75** | **82,50** |

Cả hai có 5/5 dòng hợp lệ, không vi phạm điều kiện bắt buộc. CRM-A cao hơn 1,25 điểm, nhưng yếu ở báo cáo. CRM-B tốt hơn ở báo cáo và luồng bán hàng chuẩn, nhưng còn gap email nhắc quá hạn và phụ thuộc tiện ích nhập, xuất.

### Độ nhạy theo trọng số

Giả sử bên kinh doanh coi báo cáo quan trọng hơn nhắc việc: tăng CRM-R03 từ 20 lên 25, giảm CRM-R05 từ 15 xuống 10. Các trọng số khác và điểm đánh giá giữ nguyên, tổng vẫn là 100.

| Kịch bản | CRM-A | CRM-B | Phương án dẫn điểm |
|---|---:|---:|---|
| Trọng số ban đầu | 83,75 | 82,50 | CRM-A |
| Báo cáo +5, nhắc việc −5 | 81,25 | 85,00 | CRM-B |

Chỉ một thay đổi ưu tiên vừa phải đã đảo thứ tự. Vì vậy, kết luận hợp lý là **chưa có phương án thắng vững theo ưu tiên kinh doanh**, thay vì trình bày 1,25 điểm như khác biệt quyết định.

Trọng số và điểm là mô hình quyết định đã thỏa thuận, không phải độ đo khách quan tuyệt đối. Dùng phân tích độ nhạy để tìm điểm cần thảo luận, không chỉnh trọng số sau đánh giá nhằm làm phương án ưa thích thắng.

### Một ghi nhận quyết định có thể dùng

> Trong phạm vi năm tiêu chí chức năng đã kiểm chứng, cả CRM-A và CRM-B đều qua điều kiện bắt buộc. CRM-A dẫn 1,25 điểm theo trọng số ban đầu nhưng thứ tự đảo khi tăng ưu tiên báo cáo. Cần người phụ trách kinh doanh xác nhận mức ưu tiên báo cáo so với email nhắc việc. Gap báo cáo của CRM-A và gap email của CRM-B vẫn mở. Chưa đề xuất mua trước khi đánh giá các phạm vi ngoài bài này.

Nếu người có thẩm quyền chấp nhận một gap, lưu rõ ai chấp nhận, tác động, thời hạn và điều kiện xem lại. Không tự nâng điểm đáp ứng chức năng chỉ vì đã chấp nhận rủi ro.

## 8. Bài tập tự thực hành

Dùng nguyên dữ liệu ở mục 5 và công thức ở mục 6, không dùng dữ liệu từ tình huống khác.

1. Dựng ba trang tính, kiểm tra tổng trọng số và tính kết quả ban đầu. Giải thích tại sao CRM-R02 của CRM-A được 3 chứ không phải 4.
2. Thực hiện kịch bản đổi trọng số ở mục 7. Ghi lại việc gì phải được xác nhận trước khi thay khuyến nghị. Sau đó khôi phục trọng số ban đầu.
3. Xóa tạm mã bằng chứng B04 ở FitGap!D10. Tổng hợp CRM-B phải thể hiện thế nào? Vì sao không được tự điền điểm 0?
4. Khôi phục B04. Giả sử kiểm chứng bổ sung xác nhận CRM-B chỉ xuất được khách hàng, không xuất được cơ hội. Thay bằng chứng ở D10 bằng B04-v2, mô tả phát hiện này, cập nhật gap và cho C10 = 2. CRM-B có còn được xếp hạng không?
5. Khôi phục dữ liệu gốc. Thử nhập lặp cặp CRM-R01/CRM-A vào một dòng khác trong vùng hiện có. Quan sát cờ hợp lệ và trạng thái tổng hợp, rồi hoàn tác. Vì sao chỉ đếm đủ 5 dòng chưa bảo đảm đủ 5 yêu cầu khác nhau?
6. Viết một đoạn đề xuất tối đa 120 từ: phạm vi đánh giá, kết quả, gap còn mở và việc cần xác nhận tiếp theo.

### Tự đối chiếu sau khi làm

- Bài 1: CRM-A = 83,75; CRM-B = 82,50. Cả hai đủ dữ liệu và qua điều kiện bắt buộc. A02 chứng minh kết quả đạt nhờ tiện ích bổ sung đã nằm trong phương án, tương ứng mức 3.
- Bài 2: CRM-A = 81,25; CRM-B = 85,00. Người quyết định phải xác nhận ưu tiên thay đổi; không chỉ sửa bảng rồi coi đó là quyết định đã được duyệt.
- Bài 3: CRM-B còn 4 dòng hợp lệ; E3 để trống và F3 = CHUA DU DU LIEU. Mất mã bằng chứng là thiếu thông tin, chưa phải bằng chứng chức năng không đáp ứng.
- Bài 4: CRM-B đủ 5 dòng hợp lệ nhưng có 1 vi phạm bắt buộc. Điểm tính được là 78,75; trạng thái là KHONG QUA DIEU KIEN. Không xếp hạng CRM-B dù ở tiêu chí khác có điểm cao.
- Bài 5: Các dòng trùng cặp nhận J = 0; số dòng hợp lệ không còn đủ. Việc thay một dòng bằng dòng lặp còn làm thiếu một tiêu chí khác. Cần vừa kiểm tra khóa duy nhất vừa kiểm tra độ đầy đủ.
- Bài 6: Đề xuất phải nói rõ chênh lệch nhỏ và độ nhạy, không gọi tổng điểm chức năng là quyết định mua cuối cùng.

Các phép thử làm sai dữ liệu ở bài 3–5 chỉ phục vụ học tập. Khôi phục bộ gốc trước khi lưu bản kết quả chính thức.

## 9. Những lỗi bảng tính khiến phân tích sai

| Lỗi | Hậu quả | Cách phòng tránh |
|---|---|---|
| Dùng 0 thay cho chưa biết | Phạt phương án chưa được kiểm chứng, che nhu cầu thu thập bằng chứng | Để trống và chặn tổng hợp |
| Chỉ so tổng điểm | Điểm ở tiêu chí phụ bù cho vi phạm bắt buộc | Tách kiểm tra điều kiện khỏi xếp hạng |
| Dùng trọng số 25% trong công thức thiết kế cho số 25 | Tổng điểm nhỏ hơn 100 lần | Ghi rõ thang trọng số và kiểm tra tổng |
| Tra cứu gần đúng hoặc mã gõ sai | Gắn nhầm trọng số và cờ bắt buộc | Tra cứu chính xác, danh sách chọn, kiểm tra mã |
| Sao chép dòng làm trùng cặp yêu cầu/phương án | Đếm lặp điểm, tưởng đã đủ dữ liệu | Kiểm tra khóa cặp và số dòng hợp lệ |
| Nhập số dưới dạng chữ | Có thể bị bỏ qua hoặc gây lỗi công thức | Kiểm tra kiểu số, không chỉ nhìn định dạng |
| Bỏ sót hàng mới ngoài vùng công thức | Kết quả không phản ánh dữ liệu mới | Dùng vùng bảng mở rộng có kiểm soát hoặc cập nhật đồng bộ mọi vùng |
| Lọc ẩn một số dòng rồi tưởng tổng chỉ còn dòng đang thấy | Đọc sai phạm vi kết quả | Ghi rõ SUMIFS trong bài vẫn tính cả dòng bị lọc ẩn |
| Cho điểm theo cam kết tương lai | Phương án trông như đã đáp ứng | Tách kết quả đã kiểm chứng khỏi kế hoạch xử lý gap |
| Chấm cùng một lợi ích ở nhiều tiêu chí | Vô tình tăng trọng số của một đặc tính | Rà tiêu chí trùng nội dung trước khi thống nhất trọng số |
| Làm tròn ở từng bước | Khuếch đại sai lệch khi nhiều tiêu chí | Giữ giá trị tính gốc, chỉ làm tròn khi hiển thị |
| Chia sẻ bản đang thử nghiệm | Người nhận dùng nhầm kết quả | Gắn phiên bản, trạng thái và ngày chốt dữ liệu |

## 10. Checklist trước khi bàn giao

- [ ] Mỗi tiêu chí có mã, phạm vi và điều kiện chấp nhận cụ thể.
- [ ] Trọng số đã được thống nhất trước, tổng bằng 100.
- [ ] Cờ bắt buộc và ngưỡng đạt được áp dụng giống nhau cho cả hai CRM.
- [ ] Không có cặp yêu cầu và phương án bị trùng hoặc bị thiếu.
- [ ] Điểm là số nguyên đúng thang; ô chưa biết không bị biến thành 0.
- [ ] Mã bằng chứng truy được tới kết quả kiểm tra phù hợp, không chỉ là lời hứa.
- [ ] Phụ thuộc tiện ích và gap còn mở có người phụ trách, bước tiếp theo.
- [ ] Công thức đã thử với một ca thiếu bằng chứng, một ca vi phạm bắt buộc và một ca trùng dữ liệu.
- [ ] Kết quả gốc được khôi phục sau các phép thử.
- [ ] Đã kiểm tra ít nhất một kịch bản độ nhạy.
- [ ] Đề xuất nêu đúng phạm vi và không vượt quá bằng chứng.
- [ ] Bản bàn giao có phiên bản, người xác nhận và quyền xem phù hợp.

Một bảng tính BA tốt không cần nhiều hiệu ứng. Nó cần để người khác lần được từ nhu cầu đến tiêu chí, từ tiêu chí đến bằng chứng và từ bằng chứng đến quyết định, đồng thời nhìn thấy rõ phần nào vẫn chưa biết.
