# Thiết kế bảng giá theo kênh, nhóm khách và số lượng

> **Trọng tâm:** Thiết kế bảng giá theo kênh, nhóm khách và lượng của đúng đơn vị mua, từ quyền chọn giá đến bằng chứng của từng dòng đơn. **Nguyên tắc cốt lõi:** Chỉ so giá trong tập quy tắc khách được phép dùng; thay đổi trước cam kết cần xác nhận mới, còn hoàn một phần phải bám thực trả lịch sử.

## Mục tiêu học tập

- Phân biệt bảng giá thay thế với ưu đãi và xác định nguồn thắng theo kênh, nhóm khách có thẩm quyền.
- Thiết kế phạm vi gộp lượng, biên bậc, cách tính toàn bộ lượng hoặc lũy tiến và ca đối chứng.
- Tính tiền dòng, quyền dùng mã, phân bổ ưu đãi và khoản hoàn của từng lượng đã mua.
- Đặc tả hiệu lực, bảo lưu báo giá, thiếu giá và xung đột mà không tự cấp quyền hay thay tổng đã xác nhận.
- Kiểm chứng chấp nhận đơn khi tranh tồn và gửi lại, đồng thời bảo toàn nguồn giá cùng bằng chứng tiền.

Một chai nước có thể được bán với giá khác nhau trên website và ứng dụng, cho khách thông thường và thành viên, hoặc khi mua một chiếc và mua cả nhóm. Khó khăn không nằm ở việc thêm ba cột vào bảng giá. Khó khăn là xác định **giá nào được quyền áp dụng cho đúng người, đúng dòng mua, tại đúng điểm cam kết**, rồi giữ được lời giải thích ấy khi khách tăng số lượng, đổi kênh, gửi lại yêu cầu hoặc trả một phần hàng.

Bài học xây dựng một hợp đồng giá có thể bàn giao cho phát triển, vận hành và kiểm thử. Các con số, thời hạn và chính sách trong ví dụ là giả định học tập của cửa hàng Mộc, không phải mặc định của một nền tảng hay quy định pháp luật. Toàn bộ ví dụ dùng VND, số tiền nguyên đồng; giá đã bao gồm nghĩa vụ thuế trong phạm vi bài, không có thuế cộng riêng. Không có phí giao, tiền điểm thưởng, thẻ quà tặng hoặc chênh lệch tỷ giá trừ khi tình huống nêu riêng.

## 1. Một bảng giá phải trả lời được sáu câu hỏi

Không nên bắt đầu từ màn hình nhập giá. Trước hết cần chốt các câu hỏi nghiệp vụ sau:

1. **Định giá đối tượng nào?** Sản phẩm cha, biến thể cụ thể, đề xuất bán của một nhà bán, hay một quy cách đóng gói?
2. **Kênh nào có thẩm quyền?** Website, ứng dụng, cổng bán sỉ hoặc một kênh khác; kênh hiện tại được xác định ở đâu?
3. **Nhóm khách nào được dùng?** Khách vãng lai, thành viên hợp lệ, khách sỉ đã duyệt; quyền thuộc nhóm được xác minh khi nào?
4. **Số lượng nào được tính?** Lượng của từng dòng, tổng lượng cùng SKU, lượng trong một giỏ, hay lượng mua tích lũy qua nhiều đơn?
5. **Nếu nhiều quy tắc cùng khớp hoặc không có giá thì làm gì?** Chọn theo thứ tự, tìm mức thấp nhất trong tập được phép, dùng dự phòng hay từ chối giao dịch?
6. **Giá được bảo vệ đến thời điểm nào?** Chỉ để tham khảo khi xem hàng, được giữ trong báo giá có hạn, hay đã trở thành giá lịch sử của dòng đơn?

Cùng một số tiền 270.000đ có thể có ý nghĩa rất khác nhau. Nó có thể là giá công khai của ứng dụng, giá thành viên cho lượng từ ba chiếc, hoặc kết quả sau một ưu đãi. Không giữ nguồn và điều kiện sẽ khiến đội hỗ trợ không giải thích được vì sao hai khách thấy khác giá, còn bộ kiểm thử chỉ kiểm tra được con số cuối.

Đầu ra tối thiểu của phân tích gồm hợp đồng áp dụng, bảng giá có phiên bản, quy tắc chọn một mức giá cho dòng, bảng quyết định ngoại lệ, ví dụ tính tiền và tiêu chí nghiệm thu. Chưa cần mô tả giao diện hay chọn cơ sở dữ liệu để chốt được các nội dung đó.

## 2. Phân biệt giá cơ sở, bảng giá và ưu đãi

### 2.1. Không coi mọi khoản giảm là một loại

| Thành phần | Câu hỏi nó trả lời | Ví dụ trong bài |
|---|---|---|
| Giá tham chiếu | Mức nào được dùng để giới thiệu hoặc so sánh theo chính sách công bố? | Một mức niêm yết nếu cửa hàng có căn cứ sử dụng |
| Bảng giá theo ngữ cảnh | Giá đơn vị nào áp dụng trước ưu đãi cho giao dịch này? | Thành viên mua bốn chai trên ứng dụng: 270.000đ/chai |
| Ưu đãi đủ điều kiện | Dòng hoặc giỏ được hưởng quyền lợi nào ngoài giá cơ sở đã chọn? | Mã giảm 128.000đ cho giỏ đủ 1.000.000đ |
| Phân bổ tiền ở dòng đơn | Mỗi dòng thực trả bao nhiêu sau ưu đãi? | Bốn chai thực trả 972.000đ sau phân bổ |
| Tổng cần thanh toán | Khách cần trả bao nhiêu cho giao dịch đã xác nhận? | 1.152.000đ cho hai dòng trong ca mẫu |

Trong chính sách Mộc, giá thành viên là **giá cơ sở thay thế** giá công khai, không phải một khoản giảm được trừ thêm lần nữa. Mã ưu đãi giỏ là lớp tiếp theo và chỉ dùng nếu hợp đồng ưu đãi cho phép kết hợp với bảng giá đó. Nếu bảng giá đã là giá ròng không kết hợp, hệ thống không tự trừ tiếp mã chỉ vì khách nhập được mã.

Không lấy mức niêm yết của sản phẩm cha trừ “chênh lệch thành viên” rồi trừ thêm “chênh lệch ứng dụng” nếu chưa có chính sách cộng dồn. Ví dụ 300.000đ trên website và 285.000đ cho thành viên trên ứng dụng là hai ô giá được chọn theo ngữ cảnh, không phải bằng chứng rằng mọi nhóm đều được giảm thêm 15.000đ trên mọi kênh.

### 2.2. Giá cơ sở không tự tạo quyền mua

Có bảng giá hợp lệ không đồng nghĩa sản phẩm được phép bán, địa chỉ được phục vụ hoặc còn đủ hàng. Ngược lại, còn tồn kho cũng không đủ để bán khi chưa xác định được giá có thẩm quyền.

Kết quả đánh giá một dòng cần tách ít nhất:

- Được công bố hay không và được công bố phần giá nào.
- Có giá cơ sở áp dụng hay chưa; nếu có thì từ quy tắc nào.
- Được mua với lượng hiện tại hay không.
- Có thể giao theo ngữ cảnh đã chọn hay chưa.
- Ưu đãi nào đã đủ điều kiện và tổng tiền nào cần xác nhận.

Không dùng giá 0 để biểu diễn “chưa có bảng giá”. Giá 0 hợp lệ, nếu được cho phép, phải là một quyết định có chủ ý và có nguồn. Trường hợp chưa có giá cần trạng thái riêng để tránh tạo đơn miễn phí ngoài chính sách.

## 3. Xác định đúng cấp giá và dữ liệu của quy tắc

### 3.1. Đơn vị được định giá

Trong bài, chai B500 là một SKU cụ thể, bán theo đơn vị chiếc bởi nhà bán Mộc. Túi T500 là SKU riêng. Không gộp nhiều màu, dung tích hoặc nhà bán chỉ vì chúng cùng nằm trên một trang sản phẩm.

Nếu kinh doanh cả lốc sáu chiếc và từng chiếc, phải chốt lốc là SKU/quy cách bán riêng hay chỉ là cách tính lượng của cùng SKU. Một giá “240.000đ” không có đơn vị có thể bị hiểu là giá mỗi chiếc, mỗi lốc hoặc mỗi dòng. Việc quy đổi đơn vị và cách làm tròn phải nhất quán từ trang sản phẩm đến đơn và hoàn tiền.

| Trường nghiệp vụ | Ý nghĩa cần chốt | Ví dụ |
|---|---|---|
| Mã bảng giá, phiên bản | Định danh gói quy tắc đã được duyệt | MOCPRICE-APP-MEMBER, v3 |
| SKU/đề xuất bán | Đối tượng thực được định giá | B500, nhà bán Mộc |
| Đơn vị và tiền tệ | Cơ sở của số tiền | Chiếc, VND |
| Kênh áp dụng | Kênh giao dịch được phép | APP |
| Nhóm được quyền | Nhóm khách đã xác minh | MEMBER |
| Lượng từ/đến | Biên của bậc giá, theo đơn vị đã chốt | Từ 3 đến dưới 6 chiếc |
| Cách tính bậc | Toàn bộ lượng hay lũy tiến từng phần | Toàn bộ lượng |
| Giá đơn vị | Tiền trước ưu đãi giỏ | 270.000đ |
| Hiệu lực | Khoảng thời gian và múi giờ | Từ mốc bắt đầu, không gồm mốc kết thúc, UTC+7 |
| Ưu tiên và dự phòng | Cách giải quyết trùng/thiếu | Nhóm thành viên trước công khai khi được quyền |
| Quyền kết hợp ưu đãi | Cho phép lớp ưu đãi nào | Mã giỏ C128 được phép trong ca mẫu |
| Trạng thái duyệt | Có được đưa vào quyết định giá hay chưa | Nháp, chờ duyệt, hiệu lực, ngừng |

Đây là mô hình nghiệp vụ, không phải yêu cầu phải dùng đúng tên cột hay tách thành từng bảng kỹ thuật. Điều quan trọng là mỗi quyết định đều truy được về phiên bản và điều kiện cụ thể.

### 3.2. Thiếu dữ liệu khác với không đủ điều kiện

Khách chưa đăng nhập chưa có bằng chứng là thành viên. Một dịch vụ xác minh nhóm bị lỗi cũng không có nghĩa khách chắc chắn không phải thành viên. Cần phân biệt:

| Trạng thái | Cách xử lý theo chính sách mẫu |
|---|---|
| Khách vãng lai, không yêu cầu giá riêng | Có thể tính giá công khai của kênh |
| Đã xác minh là thành viên còn hiệu lực | Có thể chọn bảng thành viên |
| Tài khoản chưa được duyệt bán sỉ | Không dùng bảng sỉ |
| Đang yêu cầu giá thành viên nhưng xác minh thất bại | Báo chưa xác minh được; không chốt giá riêng dựa vào dữ liệu trình duyệt |
| Thiếu giá cho SKU đã chọn | Chặn chốt dòng; không thay bằng 0 hoặc giá SKU khác |

Nếu cửa hàng cho phép khách chọn mua theo giá công khai trong lúc xác minh lỗi, phải trình bày rõ giá và xin xác nhận phương án mới. Không âm thầm chuyển sang giá cao hơn rồi thu tiền dưới danh nghĩa giá thành viên.

## 4. Kênh và nhóm khách: điều kiện phải đến từ nguồn có thẩm quyền

### 4.1. Kênh không chỉ là một tham số giao diện

Kênh giá có thể gắn với nơi khởi tạo, nơi xác nhận hoặc một hợp đồng riêng. Phân tích cần chọn một ý nghĩa. Trong Mộc, kênh của giao dịch mới là **kênh tại điểm xác nhận có thẩm quyền**, được hệ thống xác minh; nhãn do máy khách gửi không tự cấp giá ứng dụng.

Khách xem hàng trên ứng dụng rồi mở giỏ trên website sẽ được tính lại giá website trước xác nhận. Giỏ chuyển kênh không được giữ giá ứng dụng mãi chỉ vì dòng từng được thêm ở ứng dụng. Nếu có chương trình chuyển kênh bảo lưu báo giá, phải mô tả riêng phạm vi, thời hạn và cách xác thực quyền đó.

Đối với đơn đã được chấp nhận, việc khách mở lại bằng một kênh khác không sửa giá lịch sử. Kênh theo dõi hoặc kênh thanh toán không nhất thiết là kênh định giá mới của cùng giao dịch. Tránh đánh giá lại toàn bộ đơn mỗi lần khách bấm liên kết thanh toán nếu quyền giá đã được chốt hợp lệ.

### 4.2. Một người có thể thuộc nhiều nhóm

Tài khoản có thể đồng thời là thành viên và được duyệt khách sỉ. Không chọn nhóm theo thứ tự kết quả trả về hoặc tên nhóm theo bảng chữ cái. Chính sách mẫu dùng các đường giao dịch khác nhau:

- Trên website/ứng dụng bán lẻ: dùng MEMBER nếu được xác minh, nếu không thì PUBLIC khi đủ dữ kiện. Nhóm bán sỉ không tự mang bảng sỉ sang kênh bán lẻ.
- Trên cổng B2B: chỉ tài khoản WHOLESALE được duyệt mới được dùng bảng sỉ; phải đạt lượng tối thiểu. Không có dự phòng sang giá bán lẻ trong luồng B2B này.
- Nếu sau này có nhiều hợp đồng riêng cùng khớp, phải có quy tắc ưu tiên được duyệt. Hai quy tắc ngang ưu tiên nhưng cho kết quả khác nhau là lỗi cấu hình cần chặn công bố hoặc đưa về xử lý có kiểm soát, không lựa chọn ngẫu nhiên.

Có thể thiết kế chính sách “lấy giá thấp nhất trong các bảng được phép”, nhưng đó là một lựa chọn khác. Khi chọn cách này phải định nghĩa rõ tập được phép, cơ sở so sánh, quyền kết hợp ưu đãi và cách giải thích nguồn thắng. Không áp dụng nguyên tắc “giá thấp nhất” cho cả bảng nội bộ, bảng hết hiệu lực hoặc hợp đồng của khách khác.

### 4.3. Bảo vệ quyền xem và quyền sử dụng

Giá hợp đồng có thể không được công bố cho khách chưa đủ quyền. Cần kiểm tra không chỉ số tiền trên trang mà cả khoảng giá, giá “từ”, bộ lọc, dữ liệu tải xuống, thông báo lỗi và liên kết chia sẻ. Một ô báo “giá chỉ 230.000đ cho nhóm X” vẫn có thể tiết lộ giá riêng dù nút mua bị khóa.

Bộ nhớ tạm hoặc báo giá dùng chung phải được phân tách đủ theo ngữ cảnh. Không trả giá thành viên của người trước cho khách vãng lai vì hai người cùng xem một SKU. Khi đăng xuất, đổi tài khoản hoặc bị thu hồi nhóm trước điểm chốt, giá cần đánh giá lại theo chính sách.

## 5. Thiết kế bậc số lượng: chốt phạm vi trước công thức

### 5.1. Lượng nào được gộp?

Mộc dùng lượng mua của **cùng SKU, cùng nhà bán, cùng đơn vị và cùng giao dịch hiện tại**. Bốn chai B500 vẫn được tính là bốn nếu giao diện tách thành hai dòng giống hệt nhau. Không gộp B500 với màu/dung tích khác; không cộng túi T500; không cộng đơn trước hoặc giỏ khác.

Nếu điều kiện bổ sung như kho, gói dịch vụ hay hợp đồng làm cho các dòng không còn cùng đơn vị định giá, phải quyết định chúng có được gộp hay không. Không để cách hiển thị dòng tự quyết định quyền dùng giá.

| Tình huống | Lượng chọn bậc trong chính sách mẫu |
|---|---|
| Hai dòng B500 cùng nhà bán, lượng 1 và 2 | Gộp thành 3 để chọn bậc; tổng tiền vẫn truy được về từng lượng |
| Hai B500 và một B750 | B500 là 2, B750 là 1; không đủ bậc 3 của B500 |
| Ba B500 nhưng thuộc hai nhà bán | Tính riêng cho từng đề xuất bán |
| Hai B500 hôm qua, một B500 hôm nay | Đơn hôm nay là 1; không phải chính sách tích lũy |
| Giỏ có bốn B500, khách chỉ chọn mua hai | Giao dịch đang xác nhận có lượng 2 |
| Mua sáu nhưng chỉ được chấp nhận hai | Không dùng bậc 6 cho hai chiếc; phải báo lại giá và xin xác nhận |

Số lượng cần hợp lệ theo quy cách: nguyên dương, không có giá trị thiếu hoặc chuỗi không hợp lệ, không vượt lượng tối đa nếu có. Không tự đổi lượng 2,5 thành 3 chỉ để khớp bậc. Giá theo lượng cũng không thay kiểm tra hạn mức mua hoặc tồn có thể bán.

### 5.2. Toàn bộ lượng và lũy tiến là hai hợp đồng khác nhau

Với bậc **toàn bộ lượng**, chọn một giá đơn vị cho tất cả lượng đủ điều kiện của giao dịch:

`Tiền hàng = Lượng mua × Giá đơn vị của bậc chứa lượng mua`

Với bậc **lũy tiến**, mỗi phần lượng nằm trong một đoạn có giá riêng:

`Tiền hàng = Tổng (Lượng trong từng đoạn × Giá của đoạn đó)`

Ví dụ chỉ để so sánh hai cách, ba chiếc có các mốc 1–2: 300.000đ, từ 3: 285.000đ:

- Toàn bộ lượng: 3 × 285.000đ = 855.000đ.
- Lũy tiến: 2 × 300.000đ + 1 × 285.000đ = 885.000đ.

Hai kết quả đều có thể đúng với hai chính sách khác nhau. Không được ghi một nhãn “mua từ ba” rồi để nhóm phát triển tự suy công thức. Bài này dùng **toàn bộ lượng** trong toàn bộ bảng giá Mộc.

### 5.3. Biên số lượng không chồng và không hở ngoài chủ ý

Các bậc bán lẻ là [1, 3), [3, 6), [6, không giới hạn trên theo bảng]. Với lượng nguyên, tương ứng 1–2, 3–5, từ 6. Lượng 3 chỉ thuộc bậc thứ hai, lượng 6 chỉ thuộc bậc thứ ba.

Bảng B2B bắt đầu từ 6 vì cửa hàng chủ ý có mức tối thiểu. Khoảng 1–5 không phải lỗi cần tự lấp; hệ thống phải giải thích chưa đạt lượng tối thiểu. Ngược lại, nếu bảng bán lẻ bỏ sót lượng 3 mà không có chính sách, đó là lỗi cấu hình.

Nên thử tính tiền ở hai phía mốc bậc. Ví dụ website PUBLIC có 2 × 300.000đ = 600.000đ, 3 × 285.000đ = 855.000đ, 5 × 285.000đ = 1.425.000đ, 6 × 270.000đ = 1.620.000đ. Với dữ kiện này tổng vẫn tăng khi thêm một chiếc. Bảng khác có mức giảm sâu có thể làm tổng giảm khi qua bậc; đây phải là hệ quả đã được duyệt, không phải tự động xem là lỗi hoặc tự sửa giá cho khách.

## 6. Bảng giá mẫu và thuật toán quyết định có thể giải thích

### 6.1. Bộ bảng giá B500

Các bảng dưới đây cùng hiệu lực từ 00:00 ngày 17/12/2026 đến trước 00:00 ngày 01/01/2027, theo UTC+7. Tất cả đã được duyệt. Không có quy tắc khác cùng ưu tiên. Không dùng những mốc này như quy định cho hệ thống thật.

| Kênh | Nhóm | 1–2 chiếc | 3–5 chiếc | Từ 6 chiếc | Cách tính |
|---|---|---:|---:|---:|---|
| WEB | PUBLIC | 300.000đ | 285.000đ | 270.000đ | Toàn bộ lượng |
| APP | PUBLIC | 295.000đ | 280.000đ | 265.000đ | Toàn bộ lượng |
| WEB | MEMBER | 290.000đ | 275.000đ | 260.000đ | Toàn bộ lượng |
| APP | MEMBER | 285.000đ | 270.000đ | 255.000đ | Toàn bộ lượng |

Túi T500 có giá 100.000đ/chiếc ở cả WEB và APP, cho PUBLIC và MEMBER, không có bậc lượng trong ca này. Giá của túi không được đưa vào bảng chọn bậc của chai.

| Kênh | Nhóm | Lượng | Giá B500/chiếc | Nếu không khớp |
|---|---|---|---:|---|
| B2B | WHOLESALE đã duyệt | 6–11 | 240.000đ | Không có dự phòng bán lẻ |
| B2B | WHOLESALE đã duyệt | Từ 12 | 230.000đ | Không có dự phòng bán lẻ |

T500 chưa có bảng B2B trong bộ dữ liệu. Nếu thêm T500 vào giao dịch B2B, dòng đó chưa có giá, không được mượn giá APP. Nếu nghiệp vụ cho phép loại riêng dòng chưa có giá, khách phải xác nhận lại phần còn mua và tổng tiền trước chốt.

### 6.2. Trình tự chọn giá

1. Xác định SKU/nhà bán/đơn vị/tiền tệ và lượng giao dịch đã chuẩn hóa.
2. Xác minh kênh giao dịch và bằng chứng nhóm được quyền sử dụng tại điểm xét.
3. Chọn tập bảng đã duyệt, đúng hiệu lực và được phép dùng cho ngữ cảnh.
4. Áp dụng thứ tự nhóm và dự phòng của kênh; không mở rộng tập chỉ để có giá rẻ.
5. Tìm đúng bậc số lượng và tính tiền theo phương pháp đã khai báo.
6. Phát hiện thiếu giá hoặc nhiều quy tắc thắng khác kết quả; trả trạng thái có giải thích thay vì âm thầm chọn.
7. Kiểm tra quyền kết hợp ưu đãi, tính và phân bổ ưu đãi đủ điều kiện.
8. Trả báo giá gồm lượng, giá, nguồn, tổng, thời hạn và các điều kiện chưa được cam kết.
9. Tại chấp nhận đơn, kiểm tra lại quyền và bảo đảm việc chốt giá, lượng giữ và dòng đơn không tạo một cam kết không thể thực hiện theo chính sách.

```mermaid
flowchart TD
    A["Nhận SKU, nhà bán, lượng và ngữ cảnh"] --> B["Xác minh kênh và nhóm khách"]
    B --> C{"Đủ dữ kiện và quyền giá?"}
    C -->|"Không"| X["Yêu cầu làm rõ hoặc chọn phương án khác"]
    C -->|"Có"| D["Lọc bảng đã duyệt và đúng hiệu lực"]
    D --> E["Áp dụng ưu tiên nhóm và dự phòng cho phép"]
    E --> F{"Có đúng một quy tắc thắng?"}
    F -->|"Thiếu hoặc xung đột"| Y["Chặn chốt và nêu trạng thái giá"]
    F -->|"Có"| G["Chọn bậc và tính tiền theo lượng"]
    G --> H["Tính ưu đãi đủ quyền và tổng cần xác nhận"]
    H --> I{"Khách xác nhận báo giá còn hợp lệ?"}
    I -->|"Chưa"| X
    I -->|"Có"| J["Chấp nhận có kiểm soát và giữ lượng hợp lệ"]
    J --> K["Lưu nguồn giá, phân bổ tiền và kết quả chống lặp"]
```

Sơ đồ không hàm ý mọi bước phải thành một dịch vụ riêng. Nó mô tả thứ tự quyết định và các điểm không được vượt qua. Một báo giá hợp lệ chưa giữ hàng nếu chính sách không kèm quyền giữ tồn.

### 6.3. Bảng quyết định nhanh

| Mã | Dữ kiện | Kết quả giá cơ sở |
|---|---|---|
| P01 | Khách vãng lai APP, B500 lượng 2 | PUBLIC APP, 295.000đ/chiếc, tiền hàng 590.000đ |
| P02 | MEMBER hợp lệ APP, B500 lượng 4 | MEMBER APP, 270.000đ/chiếc, tiền hàng 1.080.000đ |
| P03 | Cùng khách và lượng như P02, chuyển WEB trước chốt | MEMBER WEB, 275.000đ/chiếc, tiền hàng 1.100.000đ; cần xác nhận giá mới |
| P04 | MEMBER APP có hai dòng B500 lượng 1 và 2, cùng nhà bán | Lượng chọn bậc 3, 270.000đ/chiếc, tổng 810.000đ |
| P05 | MEMBER APP có B500 lượng 2 và B750 lượng 1 | B500 vẫn lượng 2, giá 285.000đ; B750 dùng bảng riêng nếu có |
| P06 | WHOLESALE hợp lệ B2B, B500 lượng 5 | Chưa đạt tối thiểu; không chốt, không tự lấy giá bán lẻ |
| P07 | WHOLESALE hợp lệ B2B, B500 lượng 12 | 230.000đ/chiếc, tiền hàng 2.760.000đ |
| P08 | WHOLESALE mở APP bán lẻ nhưng không có MEMBER | Dùng PUBLIC APP theo quyền đã xác minh; không cấp bảng B2B |
| P09 | Xác minh MEMBER lỗi khi khách đang yêu cầu giá MEMBER | Chưa thể xác nhận quyền giá; không tin nhãn MEMBER từ trình duyệt |
| P10 | Hai quy tắc cùng ưu tiên, cùng hiệu lực, giá khác nhau | Xung đột cấu hình; không chốt một mức ngẫu nhiên |

## 7. Thời hạn, phiên bản và cam kết giá

### 7.1. Tách ba thời điểm

| Thời điểm | Ý nghĩa | Có được thay đổi không? |
|---|---|---|
| Xem sản phẩm/giỏ | Tính giá tham khảo theo ngữ cảnh hiện tại | Có; phải báo thay đổi trước xác nhận gây nghĩa vụ tiền |
| Nhận báo giá có hạn | Có một đề nghị giá gắn dữ kiện và hạn dùng | Theo quyền bảo lưu giá đã công bố, không tự bao gồm giữ tồn |
| Chấp nhận đơn | Giá được lưu thành lịch sử giao dịch | Không tính lại chỉ vì bảng giá, kênh xem hoặc nhóm khách hiện tại đổi |

Trong ca mẫu, báo giá Q4 tạo lúc 10:00 có hạn đến trước 10:05 ngày 17/12/2026, UTC+7. Báo giá bảo lưu giá trong thời hạn nếu khách vẫn cùng tài khoản, quyền MEMBER còn hiệu lực, cùng kênh APP, cùng lượng và nội dung. Nó **không bảo lưu tồn kho** và không vượt lệnh chặn bán có thẩm quyền. Một bảng giá được cập nhật trong khoảng này không làm đổi tiền của Q4 nếu quyền bảo lưu còn hợp lệ; cấu hình thật có thể chọn chính sách khác nhưng phải nói rõ từ đầu.

Đúng 10:05, Q4 đã hết hạn. Khách cần báo giá mới trước chốt; không gia hạn chỉ vì gửi lại cùng yêu cầu chưa được chấp nhận. Nếu đơn đã được chấp nhận lúc 10:02, việc truy vấn lại lúc 10:06 là đọc kết quả giao dịch cũ, không phải dùng Q4 để tạo thêm giao dịch.

### 7.2. Điều kiện làm báo giá không còn áp dụng

Đổi lượng, kênh, SKU, nhà bán, đơn vị, tài khoản hoặc dữ kiện ưu đãi liên quan làm thay nội dung tính giá. Khách phải được thấy tổng mới và xác nhận. Việc địa chỉ làm thay phí hoặc quyền mua cũng phải đi qua bước đánh giá lại phần liên quan; không được giữ một tổng cũ cho giao dịch đã thay nghĩa.

Thu hồi quyền MEMBER trước chấp nhận trong chính sách mẫu làm Q4 không còn đủ điều kiện. Không tự chuyển sang giá PUBLIC và thu tiền chênh mà không hỏi lại. Thu hồi sau khi đơn đã được chấp nhận không làm tăng giá đơn đã nhận trong bài; gian lận hoặc vô hiệu hợp đồng nếu có là một luồng riêng cần chính sách rõ, không suy ra từ việc đổi nhóm.

### 7.3. Công bố bảng mới không được ghi đè lịch sử

Bảng giá mới cần được kiểm tra vùng hiệu lực, bậc lượng, xung đột ưu tiên, tiền tệ, đơn vị và quyền kết hợp trước công bố. Tác vụ công bố lặp không được nhân đôi quy tắc. Ngừng bảng mới không xóa chứng cứ của đơn dùng phiên bản đó.

Khi sửa lỗi nhập giá, cần phân biệt giỏ chưa xác nhận, báo giá còn quyền bảo lưu và đơn đã chấp nhận. Không tự xóa đơn hoặc truy thu khách chỉ vì giá trong bảng hiện tại khác giá đã nhận. Quyết định xử lý đơn có sai sót phải có thẩm quyền và nội dung giao tiếp phù hợp, không trộn với thuật toán chọn bảng cho giao dịch mới.

## 8. Sản phẩm mẫu: giá ứng dụng, bậc lượng và hoàn một phần

### 8.1. Đầu vào đầy đủ

Khách K là MEMBER đã xác minh và còn hiệu lực, mua trên APP của Mộc. Giỏ được chọn mua có bốn B500 và hai T500, cùng nhà bán; tất cả được phép bán và giao tới địa chỉ đã xác nhận. Tồn có thể bán đủ cho cả hai dòng. Bảng giá mục 6 đang hiệu lực. Giá bậc tính trên toàn bộ lượng trong từng SKU.

Mã C128 giảm cố định 128.000đ nếu tổng tiền hàng trước mã đạt ít nhất 1.000.000đ, cho phép kết hợp với bảng MEMBER APP và áp dụng cho cả hai SKU. Trong ca này, mã đã được xác minh quyền dùng và còn lượt; một giao dịch thành công chỉ dùng một lần. Mã phân bổ theo tỷ lệ tiền hàng từng dòng trước mã. Không có phí giao hoặc khoản cộng khác. Mộc bảo lưu phân bổ ưu đãi gốc khi chấp thuận trả một phần sau mua; không truy thu lại ưu đãi của phần khách giữ vì lượng sau trả rơi dưới bậc ban đầu.

Q4 được tạo 10:00 và có hạn theo mục 7. Khách xác nhận cùng nội dung lúc 10:02; hệ thống chấp nhận đơn D4, giữ đúng lượng và lưu quyền ưu đãi. Thu thành công 1.152.000đ lúc 10:03 theo chính sách thanh toán của ca. Sau giao, ba B500 được chấp thuận trả tiền hàng; hai T500 và một B500 được giữ lại. Khoản hoàn chỉ được gọi là thành công sau khi có kết quả xác nhận của bên thanh toán.

### 8.2. Chọn bảng và tính tổng trước chấp nhận

| Dòng | Lượng | Quy tắc giá thắng | Giá/chiếc | Tiền trước mã |
|---|---:|---|---:|---:|
| B500 | 4 | APP + MEMBER + bậc 3–5 | 270.000đ | 1.080.000đ |
| T500 | 2 | APP + MEMBER + giá phẳng | 100.000đ | 200.000đ |
| Tổng | | | | 1.280.000đ |

C128 đủ ngưỡng: 1.280.000đ ≥ 1.000.000đ. Phân bổ:

- B500: 128.000đ × 1.080.000 / 1.280.000 = 108.000đ.
- T500: 128.000đ × 200.000 / 1.280.000 = 20.000đ.
- Tổng phân bổ: 108.000đ + 20.000đ = 128.000đ, không thất thoát một đồng.

| Dòng | Tiền trước mã | Mã phân bổ | Thực trả dòng | Thực trả mỗi chiếc trong ca |
|---|---:|---:|---:|---:|
| B500 | 1.080.000đ | 108.000đ | 972.000đ | 243.000đ |
| T500 | 200.000đ | 20.000đ | 180.000đ | 90.000đ |
| Tổng | 1.280.000đ | 128.000đ | 1.152.000đ | |

Ca này chia hết. Với dữ liệu không chia hết, đặc tả cần quy tắc làm tròn nguyên đồng, cách phân phần dư ổn định và phân bổ theo từng đơn vị/lượng để hoàn nhiều lần vẫn không vượt thực trả dòng. Không làm tròn độc lập mỗi bước rồi chấp nhận tổng chênh so với số tiền đã thu.

### 8.3. Sau trả ba chai: không áp lại bậc của lượng còn giữ

Khoản thực trả của ba B500 được chấp thuận trả là 3 × 243.000đ = 729.000đ. Một B500 còn giữ có thực trả 243.000đ; hai T500 còn giữ tổng 180.000đ. Sau khi hoàn thành công:

`729.000đ đã hoàn + 243.000đ B500 giữ lại + 180.000đ T500 giữ lại = 1.152.000đ đã thu`

Thu ròng còn 423.000đ. Không dùng giá 285.000đ của một B500 mới mua trên APP MEMBER để điều chỉnh đơn cũ. Không hoàn 3 × 270.000đ = 810.000đ vì bỏ qua mã đã phân bổ. Không hoàn thêm 108.000đ sau khi đã hoàn 729.000đ, vì phần mã của lượng trả đã nằm trong giá trị thực trả.

Cửa hàng ghi nghĩa vụ hoàn 729.000đ cho đúng dòng/lượng và một tham chiếu riêng. Callback hoàn gửi hai lần vẫn cho một kết quả hoàn thành công, không trừ thêm tiền hoặc tạo nghĩa vụ mới. Nếu trước đó đã hoàn một B500 là 243.000đ, rồi mới chấp thuận thêm hai B500, khoản bổ sung là 486.000đ, lũy kế vẫn 729.000đ. Đây là biến thể thay thế của trình tự hoàn, không cộng thêm vào ca đã hoàn ba chai một lần.

### 8.4. Bỏ ba chai trước chốt là một nhánh độc lập

Giả sử khách chưa chấp nhận đơn, bỏ ba B500 khỏi giỏ rồi yêu cầu báo giá mới cho một B500 và hai T500. B500 lượng 1 có giá 285.000đ; túi vẫn 200.000đ. Tổng trước mã là 485.000đ, không đạt ngưỡng 1.000.000đ, nên C128 không áp dụng. Tổng cần xác nhận là 485.000đ.

Nhánh này không phải bằng chứng rằng sau trả ba chai phải còn nợ 485.000đ. Trước chấp nhận, khách đang tạo giao dịch mới với lượng mới; sau trả, đang xử lý quyền lợi của một giao dịch lịch sử. Khác thời điểm và khác hợp đồng nên kết quả 485.000đ và 423.000đ đều đúng trong hai nhánh riêng.

### 8.5. Ngoại lệ tồn chỉ còn hai trước chấp nhận

Q4 có giá cho bốn chai nhưng không giữ tồn. Nếu tại điểm chấp nhận chỉ còn hai B500 có thể bán, hệ thống không tự tạo D4 với hai chai vẫn giá 270.000đ hoặc giữ sáu chai “cho đủ bậc”. Chính sách mẫu từ chối chấp nhận toàn bộ phương án Q4 và cho khách chọn báo giá lại.

Nếu khách chọn hai B500 và hai T500, giá B500 trở về 285.000đ/chiếc; tiền hàng 570.000đ + 200.000đ = 770.000đ. C128 không đủ ngưỡng. Chỉ sau xác nhận mới mới chấp nhận giao dịch 770.000đ nếu tồn còn phù hợp. Không thu 1.152.000đ của Q4 rồi âm thầm gửi ít hàng hơn.

### 8.6. Bộ đầu ra bàn giao và lý do thiết kế

Ngoài bảng tiền ở trên, gói đặc tả D4 phải nối được quyết định giá với trạng thái thực tế. Bảng sau là sản phẩm đầu ra dùng trực tiếp để viết ca kiểm thử; mọi hàng cùng nói về ca D4 trừ hàng ghi rõ nhánh thay thế.

| Quy tắc | Given — điều kiện đầu vào | When — tác động | Then — kết quả và bằng chứng |
|---|---|---|---|
| BG-01 | K là MEMBER APP hợp lệ, giỏ 4 B500 và 2 T500, các quyền C128 còn hợp lệ | Phát Q4 lúc 10:00 | Báo giá 1.152.000đ tới trước 10:05, B500 cơ sở 270.000đ; lưu phiên bản bảng và phạm vi bảo lưu, chưa giữ tồn |
| BG-02 | Q4 cùng ngữ cảnh còn hạn, đủ tồn và lượt C128 | R4 được chấp nhận lúc 10:02 | Một D4 giữ 4 B500 và 2 T500; lưu 972.000đ và 180.000đ thực trả dòng, dùng một lượt mã; trạng thái tiền chưa gọi là đã thu |
| BG-03 | D4 đã được nhận, bên thanh toán xác nhận thu 1.152.000đ lúc 10:03 | Ghi kết quả và nhận lại cùng R4 | Một khoản thu gắn D4; trả đúng D4 hiện tại, không giữ hoặc dùng mã thêm, không thu lần hai |
| BG-04 | D4 đã giao, ba B500 được chấp thuận trả theo chính sách bảo lưu | Tạo nghĩa vụ hoàn RF4 | RF4 gắn đúng dòng/lượng 3 và số tiền 729.000đ; trạng thái phải hoàn/đang xử lý, chưa phải đã hoàn; một B500 và hai T500 giữ quyền thực trả 423.000đ |
| BG-05 | RF4 đã được bên thanh toán xác nhận thành công | Ghi kết quả hai lần | Một kết quả thành công 729.000đ; lũy kế hoàn không tăng lần hai; đối chiếu 729.000đ + 423.000đ = 1.152.000đ |
| BG-06 — nhánh thay thế | Chưa có D4, điểm chấp nhận chỉ còn 2 B500 | Khách chọn mua 2 B500 và 2 T500 | Q4 không được sửa ngầm; phát báo giá mới 770.000đ không C128, chỉ giữ/thu sau xác nhận mới và đủ điều kiện hiện hành |

Bốn quyết định thiết kế cần giải thích được:

1. **Tách quyền chọn giá khỏi phép so tiền:** Khách sỉ không được mang bảng B2B sang APP chỉ vì rẻ hơn; lọc quyền trước mới tránh cấp sai giá qua tham số hoặc bộ nhớ tạm.
2. **Chốt phương pháp và phạm vi lượng:** Cùng SKU/nhà bán/đơn vị được gộp, nhưng SKU hoặc nhà bán khác không bị cộng nhầm. Ca lượng 3 đối chứng toàn bộ lượng với lũy tiến giúp phát hiện sai công thức ngay cả khi các ca lượng 1 đều đúng.
3. **Lưu ảnh chụp quyết định ở dòng đã nhận:** Nguồn giá, bậc, quyền mã và phân bổ gốc bảo vệ khoản hoàn sau khi nhóm hoặc bảng hiện tại đổi; chỉ lưu tổng đơn không đủ giải thích 729.000đ.
4. **Tách báo giá, giữ hàng và tiền:** Q4 không giữ tồn; D4 nhận cam kết; thu và hoàn có kết quả xác nhận riêng. Vì vậy báo giá hết hạn không xóa D4, còn gửi lại R4 không tạo một vòng giữ/thu mới.

**Ngoại lệ phải theo dõi đến kết quả:** Nếu RF4 mất phản hồi, giữ nghĩa vụ 729.000đ và tham chiếu để đối soát, không lập RF5 chỉ vì chưa thấy thành công. Nếu xác định RF4 thất bại và cần thử lại, vẫn gắn một nghĩa vụ với lịch sử xử lý, kiểm soát tổng đã hoàn cộng phần đang xử lý để không trả vượt quyền. Trường hợp tồn giảm ở BG-06 là nhánh trước cam kết độc lập; không trộn 770.000đ vào sổ tiền của D4 đã thu.

## 9. Tranh chiếc cuối và yêu cầu gửi lại không được làm sai giá

### 9.1. Bảng giá theo lượng không cho phép hứa vượt tồn

Xét một ca độc lập: B500 chỉ còn một chiếc, hai thành viên cùng mua một chiếc trên APP. Mỗi người được báo 285.000đ trước ưu đãi; không có mã trong ca này. Tại điểm chấp nhận, tổng lượng cam kết chỉ được tối đa một. Người không giữ được chiếc cuối không bị thu tiền hoặc nhận một dòng đơn đã chấp nhận nhưng không có cách thực hiện theo chính sách.

Việc cả hai báo giá hợp lệ không phải lỗi giá, bởi báo giá không giữ hàng. Lỗi là dùng dữ liệu tồn đã xem để chấp nhận hai lần. Phân tích phải chỉ ra điểm quyết định có thẩm quyền, kết quả khi không đủ tồn và cách giải phóng quyền tạm nếu giao dịch không được chấp nhận. Không cần chọn kỹ thuật khóa cụ thể để nêu bất biến “lượng chấp nhận không vượt lượng được phép”.

Tương tự, nếu ưu đãi có lượt cuối hoặc hạn mức khách, phải bảo vệ quyền dùng ưu đãi tại điểm cam kết. Không lấy thành công của việc giữ hàng làm bằng chứng rằng mã chắc chắn còn lượt, rồi thu một tổng khác với tổng khách đã xác nhận.

### 9.2. Cùng mã yêu cầu không có nghĩa là cùng mọi nội dung

Yêu cầu chấp nhận R4 cần gắn với đúng tài khoản, báo giá, lượng, SKU/nhà bán, ngữ cảnh và nội dung liên quan. Theo chính sách mẫu:

| Lần nhận | Xử lý phải quan sát được |
|---|---|
| R4 lần đầu, Q4 hợp lệ và đủ điều kiện | Chấp nhận D4 một lần; lưu giá, giữ lượng, quyền mã và tổng đã xác nhận |
| R4 cùng nội dung gửi lại sau thành công | Trả về D4 và trạng thái thực tế; không tạo D5, không giữ thêm hàng, không dùng mã hoặc thu tiền thêm |
| R4 nhưng sửa lượng từ 4 thành 6 | Báo xung đột nội dung; không xem lượng tăng là đã được chấp nhận với giá cũ |
| Yêu cầu mới sau Q4 hết hạn, chưa có đơn chấp nhận | Cần báo giá hợp lệ mới; không tự gia hạn Q4 |
| Kết quả chưa rõ do mất phản hồi | Kiểm tra kết quả theo tham chiếu; không kết luận thất bại rồi thu lần hai |

Thời điểm báo giá hết hạn không xóa một giao dịch đã chấp nhận. Nếu R4 đã tạo D4 lúc 10:02, lần gửi lại 10:06 vẫn phải nhận diện giao dịch cũ. Ngược lại, không được dùng khóa R4 chưa thành công để biến dữ liệu đã đổi thành một đơn khác mà người dùng không xác nhận.

### 9.3. Hết giữ chờ thanh toán không tự đổi quyền tiền

Trong tình huống có giữ tồn hết hạn trước thu, cần chốt điều kiện hủy/tiếp tục và giá của lần mua lại. Nếu tiền tới sau khi đơn đã hủy, ghi nhận tiền thực tế và đối soát nghĩa vụ; không tự tái giữ hàng bằng bảng giá cũ hoặc khôi phục đơn chỉ vì đã thấy tiền.

Đơn đã thu và được tiếp tục thực hiện không được tác vụ hết hạn chờ thanh toán hủy nhầm. Khi hủy một phần đã trả tiền, lượng hủy, quyền hoàn và trạng thái hàng cần tách nhau. Giải phóng quyền giữ không có nghĩa hàng hỏng hoặc bị chặn được quay lại bán ngay.

## 10. Tiêu chí nghiệm thu và bằng chứng cần thu

Một ca chỉ kiểm tra số tiền trên giao diện là chưa đủ. Mỗi ca nên có đầu vào, thời điểm và quyền được xác minh, nguồn giá thắng, lượng dùng chọn bậc, tổng cần xác nhận, kết quả cam kết và dữ liệu đối chiếu.

| Mã | Given — dữ kiện | When — tác động | Then — kết quả kiểm chứng |
|---|---|---|---|
| AC01 | B500 PUBLIC WEB, lượng 2 | Tính giá | Giá 300.000đ, tiền hàng 600.000đ, đúng nguồn PUBLIC WEB |
| AC02 | B500 MEMBER APP, lần lượt lượng 2, 3, 5, 6 | Tính từng ca độc lập | Giá lần lượt 285.000đ, 270.000đ, 270.000đ, 255.000đ; lượng 3/6 không thuộc hai bậc |
| AC03 | MEMBER APP, ba B500 | So phương pháp được khai báo | Toàn bộ lượng cho 810.000đ; không dùng công thức lũy tiến |
| AC04 | MEMBER APP, hai dòng B500 cùng đề xuất bán, lượng 1 và 2 | Tính giá | Chọn bậc từ 3 cho tổng 810.000đ; tách dòng không đổi quyền giá |
| AC05 | Hai B500 và một SKU khác | Tính giá | B500 vẫn dùng bậc 1–2; không cộng SKU khác cho đủ bậc |
| AC06 | WHOLESALE hợp lệ B2B, lượng 5 | Yêu cầu chấp nhận | Chưa đạt tối thiểu; không tạo đơn hay giá 0, không dự phòng trái phép |
| AC07 | Người chưa đủ quyền cố gửi nhóm MEMBER | Tính giá có thẩm quyền | Không cấp giá MEMBER từ nhãn máy khách; kết quả và thông báo không lộ bảng riêng ngoài quyền |
| AC08 | MEMBER APP đổi sang WEB trước chốt | Yêu cầu xác nhận bốn B500 | Tổng cơ sở đổi từ 1.080.000đ sang 1.100.000đ; khách thấy và xác nhận lại |
| AC09 | Hai quy tắc ngang ưu tiên khác giá cùng khớp | Công bố hoặc đánh giá giá | Phát hiện xung đột; không có lựa chọn phụ thuộc thứ tự phản hồi |
| AC10 | Q4 chưa tạo đơn, tới đúng 10:05 | Chấp nhận Q4 | Báo giá hết hạn; không giữ/thu bằng đề nghị đã hết hạn |
| AC11 | Q4 chưa hết hạn, bảng mới công bố nhưng các quyền Q4 còn hợp lệ | Chấp nhận cùng nội dung | Bảo lưu đúng giá Q4 theo chính sách; kiểm tra tồn độc lập |
| AC12 | Q4 chỉ còn hai chai khả dụng | Chấp nhận lượng bốn | Không tự mua hai với giá bậc bốn; báo giá mới 770.000đ cho phương án mục 8.5 nếu khách chọn |
| AC13 | Ca D4 có đủ quyền mã và tồn | Chấp nhận rồi thu thành công | Một D4; giữ 4 B500 và 2 T500; thực trả dòng 972.000đ và 180.000đ; tổng 1.152.000đ |
| AC14 | R4 đã thành công | Gửi lại cùng nội dung rồi thử khác lượng | Cùng nội dung trả đúng D4, khác lượng bị nhận diện xung đột; không thêm giữ/thu/lượt mã |
| AC15 | Hai khách tranh một B500 độc lập | Chấp nhận đồng thời | Tối đa một chiếc được cam kết, không thu của yêu cầu thua; giá mỗi báo giá không thay bất biến tồn |
| AC16 | D4 đã giao, ba B500 được chấp thuận trả | Hoàn thành công và gửi lại callback | Lũy kế hoàn 729.000đ một lần; phần giữ 423.000đ; không áp lại giá một chiếc hiện tại |
| AC17 | MEMBER bị thu hồi trước chấp nhận | Dùng báo giá MEMBER | Chưa chấp nhận theo quyền đã mất; nếu mua PUBLIC phải có tổng và xác nhận mới |
| AC18 | D4 đã chấp nhận, khách đổi kênh xem hoặc nhóm sau đó đổi | Mở lại đơn và xử lý hoàn | Giữ nguồn giá lịch sử và phân bổ cũ; không tăng tiền đơn hoặc sửa nghĩa vụ hoàn chỉ vì ngữ cảnh hiện tại |

Ngoài kết quả đúng, kiểm thử cần đối chứng dữ liệu không được dùng: giá SKU khác, nhóm chưa đủ quyền, bảng chưa duyệt, lượng của đơn khác và báo giá đã đổi nội dung. Nếu chỉ thử các đường có giá, lỗi dự phòng và rò quyền thường không được phát hiện.

## Lỗi thường gặp và cách sửa

| Sai lầm | Hậu quả với giao dịch | Cách sửa ở mức nghiệp vụ |
|---|---|---|
| Bảng giá có kênh và nhóm nhưng không có quy tắc ưu tiên | Hai giá cùng khớp; hệ thống chọn theo thứ tự tình cờ | Công bố thứ tự, điều kiện dự phòng và cách chặn xung đột |
| Lấy giá rẻ nhất từ mọi bảng | Khách nhận giá hợp đồng không thuộc quyền hoặc bảng hết hạn | Lọc tập được phép trước rồi mới dùng cách chọn đã duyệt |
| Coi giá thành viên là một mã giảm cộng thêm | Trừ chênh lệch hai lần, sai thực thu | Tách giá cơ sở thay thế khỏi ưu đãi kết hợp |
| Không định nghĩa lượng gộp | Tách dòng có thể né hoặc tạo quyền bậc; nhiều SKU bị cộng nhầm | Chốt SKU/nhà bán/đơn vị/giao dịch và thử ca tách dòng |
| Dùng nhãn “từ ba” cho cả toàn bộ lượng và lũy tiến | Cùng ba chiếc cho hai tổng khác nhau | Ghi phương pháp và phép tính mẫu tại biên |
| Giữ giá bậc cao khi hệ thống chỉ nhận được lượng thấp | Thu sai số tiền đã thỏa thuận hoặc hứa lượng không có | Báo giá lại phương án mới, không sửa lượng hộ khách |
| Đồng nhất hết hạn báo giá với hết hiệu lực đơn | Gửi lại tạo đơn mới hoặc sửa giá giao dịch đã nhận | Tách báo giá, cam kết đơn và trạng thái thanh toán |
| Tin kênh/nhóm do trình duyệt khai báo | Cấp giá riêng sai người và sai kênh | Xác minh ở nguồn có thẩm quyền; tách quyền xem và dùng |
| Dùng 0 hoặc giá sản phẩm cha khi thiếu giá SKU | Bán miễn phí hoặc bán sai biến thể | Có trạng thái chưa có giá và hành động khắc phục rõ |
| Tính hoàn theo bảng hiện tại hoặc lượng còn giữ | Hoàn sai thực trả và thu hồi ưu đãi không có căn cứ | Bám dòng lịch sử, lượng trả, phân bổ và hoàn lũy kế |
| Ghi “đã hoàn” ngay khi lập yêu cầu | Khách tưởng đã có tiền; mất dấu khoản đang xử lý | Tách nghĩa vụ, yêu cầu và kết quả hoàn đã xác nhận |
| Mỗi lần gửi lại đều giữ hàng và thu mới | Vượt tồn, dùng mã nhiều lần, thu trùng | Gắn kết quả với yêu cầu và nội dung, xử lý trạng thái chưa rõ |

Khi rà soát một bảng thật, nên yêu cầu người phân tích giải thích một ca giá khác nhau và một ca **không được phép lấy giá**. Hai câu hỏi này thường lộ nhanh khoảng trống về quyền và dự phòng hơn việc xem hàng trăm hàng số tiền.

## Bài thực hành

Mỗi bài dưới đây độc lập với các giao dịch D4 ở trên. Không cộng lượng mua hoặc hoàn giữa các bài. Toàn bộ số tiền theo giả định chung, không có phí giao hay thuế cộng riêng. Dùng bảng B500 mục 6 khi đề không ghi giá riêng.

### Bài 1. Lập kết quả chọn bảng và kiểm tra biên

Tính giá cơ sở, tiền hàng và nêu nguồn thắng cho bốn ca riêng:

1. MEMBER mua ba B500 trên WEB.
2. MEMBER mua sáu B500 trên APP.
3. Khách vãng lai APP có hai dòng B500 cùng nhà bán: lượng 1 và 2.
4. WHOLESALE đã duyệt B2B yêu cầu năm B500. Người dùng đề nghị lấy giá 240.000đ vì họ đã mua sáu chai ở đơn tuần trước.

5. Nêu một ca chứng minh hệ thống đang dùng toàn bộ lượng, không phải lũy tiến.
6. Nêu một ca kiểm tra không được gộp lượng SKU khác.

<details>
<summary>Tự đối chiếu bài 1</summary>

1. MEMBER WEB, bậc 3–5: 275.000đ/chiếc, tiền hàng 825.000đ. Không dùng giá APP dù cùng tài khoản.
2. MEMBER APP, bậc từ 6: 255.000đ/chiếc, tiền hàng 1.530.000đ. Lượng 6 không thuộc bậc 3–5.
3. Tổng B500 là 3 trong cùng giao dịch: PUBLIC APP giá 280.000đ, tiền hàng 840.000đ. Không tính riêng một chiếc 295.000đ và hai chiếc 590.000đ rồi cộng 885.000đ, vì chính sách cho phép gộp cùng SKU/nhà bán.
4. Chưa đạt lượng tối thiểu B2B. Lượng tuần trước không thuộc phạm vi gộp hiện tại. Không có đơn chấp nhận hoặc khoản thu cho yêu cầu chưa đủ điều kiện; khách có thể thay lượng theo lựa chọn của họ rồi lấy báo giá mới.
5. Đối chứng phương pháp: PUBLIC WEB lượng 3 phải là 3 × 285.000đ = 855.000đ, không phải 885.000đ theo lũy tiến; đây là kết quả bắt buộc của phương pháp đã chọn.
6. Đối chứng SKU: PUBLIC APP có hai B500 và một B750 thì B500 vẫn giá 295.000đ, tiền B500 590.000đ; B750 phải có giá riêng, không tự dùng bậc 3 của B500.

</details>

### Bài 2. Đổi kênh và bảo lưu báo giá

Một MEMBER tạo báo giá QX trên APP cho bốn B500 lúc 10:00, hạn trước 10:05. Không có ưu đãi giỏ. Chính sách bảo lưu như mục 7, tồn đủ. Xét bốn nhánh độc lập:

1. Bảng APP mới được công bố lúc 10:01; khách chấp nhận QX cùng nội dung lúc 10:02, nhóm vẫn hợp lệ.
2. Khách chuyển sang WEB lúc 10:02 rồi yêu cầu chấp nhận giỏ cũ.
3. Khách chưa có đơn, tới đúng 10:05 mới chấp nhận QX.
4. Yêu cầu RX đã được chấp nhận thành DX lúc 10:02, nhưng phản hồi mất. Khách gửi lại RX cùng nội dung lúc 10:06; sau đó thử RX với lượng 6.

Nêu tiền cơ sở khi xác định được; điều kiện cần xác nhận lại; và tác động được phép lên đơn, giữ hàng, thu tiền.

<details>
<summary>Tự đối chiếu bài 2</summary>

1. QX vẫn bảo lưu giá 270.000đ, tiền hàng 1.080.000đ nếu toàn bộ điều kiện bảo lưu còn đúng. Công bố bảng mới không tự phủ quyền bảo lưu đã cấp trong giả định. Tồn cần kiểm tra độc lập; chỉ một lần chấp nhận.
2. Kênh thay đổi làm QX không còn cùng ngữ cảnh. Giá MEMBER WEB cho lượng 4 là 275.000đ, tiền hàng 1.100.000đ. Phải trình bày và nhận xác nhận mới, không tự thu phần chênh 20.000đ dưới QX.
3. QX hết hạn tại đúng 10:05 vì biên kết thúc không bao gồm. Chưa được chấp nhận nên cần báo giá hợp lệ mới; không thể khẳng định giá mới nếu đề không cho phiên bản bảng hiện hành. Không tạo giữ/thu bằng báo giá đã hết hạn.
4. Gửi lại cùng RX trả đúng DX và trạng thái hiện tại; không tạo đơn, giữ thêm hoặc thu lần hai. Hết hạn QX không xóa DX đã nhận. RX khác lượng là xung đột nội dung, không phải một giao dịch lượng 6 hợp lệ; muốn mua thêm cần giao dịch mới với quyền và giá được xác nhận.

</details>

### Bài 3. Bỏ hàng trước chốt khác trả hàng sau mua

Một ca độc lập dùng cùng bảng MEMBER APP. Khách có ba B500 và một T500. Mã C91 giảm cố định 91.000đ khi tiền hàng trước mã đạt ít nhất 900.000đ; cả hai SKU đủ quyền và được phép kết hợp. Phân bổ theo tỷ lệ tiền hàng, chia nguyên đồng đúng trong dữ kiện này. Không có khoản tiền khác.

1. Tính giá, tổng trước mã, phân bổ mã và thực trả từng dòng nếu khách chấp nhận mua đủ.
2. Sau thu và giao thành công, hai B500 được chấp thuận trả. Cửa hàng bảo lưu ưu đãi gốc của phần giữ như ca mẫu. Tính tiền phải hoàn và tiền còn giữ sau hoàn thành công.
3. Xét nhánh khác: khách chưa chấp nhận, bỏ hai B500 rồi báo giá lại một B500 và một T500. Tính tổng mới và quyền dùng C91.
4. Đề xuất bằng chứng để callback hoàn gửi hai lần không làm hoàn trùng; giải thích vì sao không lấy giá 285.000đ tính lại khoản hoàn lịch sử.

<details>
<summary>Tự đối chiếu bài 3</summary>

1. B500 lượng 3 có giá 270.000đ, tiền trước mã 810.000đ; T500 là 100.000đ. Tổng 910.000đ đạt ngưỡng C91. Phân bổ mã B500 = 91.000 × 810.000 / 910.000 = 81.000đ; T500 = 10.000đ. Thực trả B500 729.000đ, tức 243.000đ/chiếc; T500 90.000đ. Tổng thu 819.000đ.
2. Hai B500 hoàn 486.000đ. Phần giữ gồm một B500 243.000đ và T500 90.000đ, tổng 333.000đ. Đối chiếu 486.000đ + 333.000đ = 819.000đ. Không tính lại giá hoặc điều kiện mã của một giỏ mới sau khi trả.
3. Giao dịch mới có B500 lượng 1 giá 285.000đ và T500 100.000đ, tổng 385.000đ; không đạt ngưỡng 900.000đ nên C91 không áp dụng. Kết quả này độc lập, không thay tiền còn giữ 333.000đ của nhánh sau mua.
4. Cần tham chiếu nghĩa vụ hoàn gắn dòng B500 và lượng 2, số tiền 486.000đ, tham chiếu yêu cầu và kết quả từ bên thanh toán, lũy kế hoàn và kiểm tra sự kiện đã ghi. Sau hai callback, chỉ một khoản hoàn thành công 486.000đ. Giá 285.000đ là giá của lượng 1 trong giao dịch mới, không phải thực trả của lượng đã mua; dùng nó sẽ thay hợp đồng lịch sử và làm sai phân bổ C91.

</details>

### Bài 4. Thiết kế hợp đồng cho bảng giá có quyền và xung đột

Ca độc lập bán C200 của nhà bán S1 theo chiếc nguyên dương. Giá dùng phương pháp toàn bộ lượng, gộp cùng SKU/nhà bán/đơn vị trong giao dịch hiện tại; không gộp sang S2 hoặc đơn trước. Tất cả sản phẩm hợp lệ, giao được, tồn đủ, không có ưu đãi hoặc khoản tiền khác.

| Bảng | Kênh và quyền | Lượng | Giá/chiếc | Hiệu lực ngày 18/12/2026, UTC+7 |
|---|---|---|---:|---|
| W1 | WEB, PUBLIC | 1–2 / từ 3 | 200.000đ / 190.000đ | Từ 09:00 đến trước 11:00 |
| A1 | APP, MEMBER đã xác minh | 1–2 / từ 3 | 195.000đ / 185.000đ | Từ 09:00 đến trước 11:00 |
| A2 | APP, MEMBER đã xác minh | Từ 3 | 183.000đ | Từ 10:00 đến trước 11:00 |

A1 và A2 ngang ưu tiên; nếu cùng khớp khác giá thì phải chặn chốt vì xung đột, không chọn thấp nhất. Ngoài khoảng trên chưa có bảng được duyệt. Trong APP không có bảng PUBLIC dự phòng trong ca này. Một người thuộc nhóm khác không được đọc hay dùng giá MEMBER.

1. Lập hợp đồng chọn giá gọn, gồm kiểm quyền, phạm vi lượng, thứ tự đánh giá và cách xử lý thiếu/xung đột.
2. Tính kết quả của ba nhánh độc lập: WEB PUBLIC mua 3 lúc 09:00; APP MEMBER có hai dòng S1 lượng 1 và 2 lúc 09:30; cùng giỏ APP lúc 10:00.
3. Viết năm ca Given–When–Then phủ đúng mốc 11:00, giả nhóm, gộp dòng, nhiều nhà bán và xung đột. Với ca nhiều nhà bán, chỉ xét lượng/giá S1 khi có 2 chiếc S1 và 1 chiếc S2; không suy giá S2 khi chưa có dữ kiện.

<details>
<summary>Đáp án gợi ý bài 4</summary>

1. Xác minh kênh/quyền từ nguồn có thẩm quyền, xác định cùng C200/S1/chiếc và cộng lượng trong giao dịch. Lọc bảng đã duyệt trong khoảng bắt đầu có gồm, kết thúc không gồm; tìm bậc toàn bộ lượng; yêu cầu đúng một kết quả thắng. Thiếu giá hoặc hai giá ngang ưu tiên khác nhau thì chưa chốt, không gán 0 và không dự phòng ngoài quyền. Trả lượng, nguồn, giá và tổng cần xác nhận khi xác định được.
2. WEB PUBLIC lúc 09:00 thuộc W1: 3 × 190.000đ = 570.000đ. APP MEMBER lúc 09:30 gộp 1 + 2 = 3, A1: 3 × 185.000đ = 555.000đ. Lúc 10:00, cả A1 và A2 khớp lượng 3 và cho giá khác nhau, nên xung đột; không thu 555.000đ hoặc tự đổi sang 549.000đ.
3. Năm ca có thể bàn giao như sau:

| Mã | Given | When | Then |
|---|---|---|---|
| BT4-01 | WEB PUBLIC, lượng 3; chỉ các bảng trong đề | Tính đúng 11:00 | Không còn bảng hiệu lực; chưa có tổng để chốt, không lấy W1 hết hạn |
| BT4-02 | APP, người chưa có quyền MEMBER, trình duyệt tự khai MEMBER | Tính lúc 09:30 | Không dùng A1, không lộ giá MEMBER và không tạo đơn theo quyền giả; không có APP PUBLIC để dự phòng |
| BT4-03 | MEMBER APP, hai dòng S1 lượng 1 và 2 | Tính lúc 09:30 | Lượng bậc 3, tổng 555.000đ; tách dòng không thành tổng 585.000đ |
| BT4-04 | MEMBER APP, 2 C200 của S1 và 1 C200 của S2 | Tính lúc 09:30 | S1 chỉ lượng 2, tiền S1 390.000đ; không đủ bậc 3 của S1. S2 cần bảng riêng, chưa suy được tổng cả giỏ |
| BT4-05 | MEMBER APP, 3 C200 của S1 | Tính đúng 10:00 | A2 đã bắt đầu; xung đột 185.000đ với 183.000đ, chưa chốt/giữ/thu từ đề nghị chưa xác định được |

Các ca dùng đầu vào độc lập. Không cộng lượng hay tiền giữa năm hàng; mục tiêu là chứng minh quyền, biên và phạm vi trước khi nghiệm thu con số cuối.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao giá MEMBER thấp hơn PUBLIC chưa đủ để xem nó là mã giảm được cộng dồn?
2. Khi nào hai dòng cùng mã SKU vẫn không được gộp lượng để chọn bậc?
3. Tại sao có bảng giá hợp lệ và báo giá còn hạn vẫn có thể chưa nhận được đơn?
4. Điều gì khác nhau giữa bảng giá hết hiệu lực, báo giá hết hạn và đơn đã chấp nhận?
5. Một yêu cầu gửi lại sau hạn báo giá nên được nhận diện thế nào nếu lần đầu đã thành công?
6. Vì sao tổng hoàn cho ba chai của D4 là 729.000đ, không phải ba lần giá cơ sở 270.000đ hoặc giá mua mới 285.000đ?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra</summary>

1. MEMBER là giá cơ sở thay thế trong hợp đồng mẫu, còn mã là lớp quyền lợi riêng. Muốn kết hợp phải có chính sách cho phép; tự trừ thêm chênh lệch sẽ tính giảm hai lần.
2. Khi khác nhà bán/đề xuất, đơn vị hoặc giao dịch thuộc phạm vi gộp khác theo chính sách. Cùng chữ SKU không chứng minh các dòng có chung quyền giá.
3. Báo giá trong bài không giữ hàng và không vượt lệnh chặn bán. Điểm chấp nhận còn kiểm tồn, quyền nhóm, lượt ưu đãi và sự nhất quán của nội dung khách xác nhận.
4. Hiệu lực bảng chi phối việc chọn giá mới; hạn báo giá chi phối đề nghị bảo lưu có điều kiện; đơn đã nhận giữ nguồn giá lịch sử. Không lấy hết hạn ở hai lớp trước để tự sửa tiền lớp sau.
5. Theo mã, tài khoản và nội dung, trả đúng đơn cùng trạng thái hiện tại của lần thành công; không gia hạn báo giá để tạo thêm đơn. Nội dung khác với mã cũ là xung đột, không được coi là mua thêm đã được chấp nhận.
6. D4 thực trả B500 là 972.000đ cho bốn chai sau phân bổ C128, tức 243.000đ/chiếc trong ca chia hết. Hoàn 3 × 243.000đ bảo toàn thực trả và chính sách giữ ưu đãi; dùng giá cơ sở hay giá giao dịch mới sẽ bỏ qua quyền lợi lịch sử.

</details>

## Checklist nghiệm thu

- [ ] Mỗi ô giá nêu đúng SKU/đề xuất, nhà bán, đơn vị, tiền tệ, kênh và nhóm được quyền.
- [ ] Nguồn xác minh kênh/nhóm được xác định; kiểm thử nhãn giả, xác minh lỗi và thu hồi quyền trước chốt.
- [ ] Quyền xem giá được kiểm trên thẻ, khoảng giá, dữ liệu chia sẻ và bộ nhớ tạm, không chỉ nút mua.
- [ ] Quy tắc chọn, ưu tiên và dự phòng có ca nhiều bảng khớp, thiếu bảng và ngang ưu tiên khác giá.
- [ ] Bậc lượng không hở/chồng ngoài chủ ý; ca đúng mốc chứng minh phương pháp toàn bộ lượng hay lũy tiến.
- [ ] Ca tách dòng cùng SKU và ca khác SKU/nhà bán chứng minh phạm vi gộp không phụ thuộc giao diện.
- [ ] Thử đúng mốc thời gian, múi giờ, bảng mới và quyền bảo lưu; không tự gia hạn báo giá hết hạn.
- [ ] Thay lượng, kênh hoặc quyền trước chấp nhận trình tổng mới và nhận xác nhận, không thu chênh âm thầm.
- [ ] Chấp nhận đơn bảo vệ đồng thời giá đã xác nhận, lượng có thể giữ và quyền dùng ưu đãi; ca chiếc cuối không cam kết vượt tồn.
- [ ] Gửi lại cùng nội dung trả đúng kết quả; khác nội dung cùng mã bị chặn, không tạo giữ/thu/lượt mã thêm.
- [ ] Dòng đã nhận lưu nguồn giá và phân bổ ưu đãi, có phép đối chiếu tổng thu với thực trả từng dòng/lượng.
- [ ] Hoàn từng phần bám lịch sử và lũy kế; thử kết quả lặp/chưa rõ, không báo đã hoàn trước xác nhận hoặc hoàn vượt nghĩa vụ.

## Kết luận

Một bộ bảng giá được thiết kế tốt không chỉ có số tiền đúng ở ca bình thường. Nó giải thích được vì sao giá đó được dùng, khi nào phải xin xác nhận lại, khi nào không được bán và dữ liệu nào bảo vệ quyền lợi của từng dòng sau khi giao dịch đã được chấp nhận. Khi giữ được ranh giới giữa khám phá giá, cam kết đơn và xử lý tiền lịch sử, kênh, nhóm khách và bậc lượng trở thành các chính sách có thể kiểm chứng thay vì ba nguồn gây lệch tổng.

## Tài liệu tham khảo

Các nguồn dưới đây dùng để đối chiếu khái niệm và hành vi nền tảng, không biến chính sách giả định Mộc thành mặc định của Shopify hoặc Stripe. Thứ tự ưu tiên, phạm vi bảo lưu Q4 và cách giữ ưu đãi khi trả hàng là quyết định nghiệp vụ đã nêu trong bài.

1. [Shopify Help Center — Catalogs and pricing in B2B](https://help.shopify.com/en/manual/b2b/catalogs): Tra cứu cách catalog xác định sản phẩm/giá được cung cấp cho những đối tượng B2B phù hợp; đối chiếu việc tách quyền dùng bảng khỏi con số giá.
2. [Shopify Help Center — Setting up quantity rules and volume pricing in B2B](https://help.shopify.com/en/manual/b2b/catalogs/quantity-pricing): Tra cứu mức lượng tối thiểu, bước lượng và giá theo lượng ở cấp biến thể; đối chiếu vì sao không cộng tùy ý các biến thể.
3. [Stripe Docs — Recurring pricing models](https://docs.stripe.com/products-prices/pricing-models): Tra cứu các mô hình giá và đường dẫn về tiered pricing để phân biệt volume với graduated; đây là tài liệu mô hình giá thuê bao, không phải chính sách bán lẻ mặc định.
4. [Stripe Docs — Refund and cancel payments](https://docs.stripe.com/refunds): Tra cứu hoàn một phần, giới hạn tổng hoàn và trạng thái hoàn; hỗ trợ phân biệt nghĩa vụ hoàn với kết quả thanh toán thực tế.
