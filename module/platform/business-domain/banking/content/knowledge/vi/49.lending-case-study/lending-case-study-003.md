# Tính phần hạn mức còn lại khi có yêu cầu rút vốn đang chờ

Khi khách hàng có một khoản vay hoặc hạn mức tín dụng đã được phê duyệt, phần hạn mức còn lại không chỉ phụ thuộc vào số tiền đã giải ngân. Ngân hàng còn phải tính các yêu cầu rút vốn đã được chấp thuận và đang giữ chỗ, cùng các khoản sử dụng khác nếu hợp đồng dùng chung hạn mức. Nếu bỏ qua khoản rút vốn đang chờ, ngân hàng có thể chấp thuận vượt cam kết. Nếu tính một khoản giữ chỗ hai lần sau khi giải ngân, ngân hàng có thể từ chối sai yêu cầu hợp lệ.

Bài thực hành này thuộc module **BUSINESS_DOMAIN_BANKING**, chương **Thực hành tín dụng**. Trọng tâm là hồ sơ hạn mức, dư nợ gốc, khoản rút vốn đã được duyệt/giữ chỗ, phần hạn mức còn lại, điều kiện giải ngân, bút toán, lãi/phí, quyền phê duyệt và đối soát. Nội dung dùng biến động hạn mức và trạng thái giao dịch để làm rõ quy tắc tín dụng ngân hàng.

## 1. Tình huống nghiệp vụ

Một doanh nghiệp có hạn mức tín dụng quay vòng được ngân hàng phê duyệt để tài trợ vốn lưu động. Khách hàng đã sử dụng một phần hạn mức và có một yêu cầu rút vốn được chấp thuận trước đó, đang chờ đến ngày giải ngân.

### Hồ sơ hạn mức tại thời điểm nhận yêu cầu mới

| Thuộc tính | Giá trị |
|---|---|
| Khách hàng | CIF-CORP-2048 |
| Hợp đồng hạn mức | FAC-2026-018 |
| Tài khoản vay | LOAN-77102 |
| Loại hạn mức | Hạn mức tín dụng quay vòng |
| Đồng tiền | VND |
| Hạn mức được phê duyệt | 2.000.000.000 |
| Dư nợ gốc đã giải ngân | 1.100.000.000 |
| Yêu cầu rút vốn trước đó | DD-500 |
| Số tiền DD-500 | 500.000.000 |
| Trạng thái DD-500 | Đã được chấp thuận, đã giữ chỗ hạn mức, chờ ngày giải ngân |
| Số tiền DD-500 đã giải ngân | 0 |
| Khoản sử dụng khác cùng hạn mức | 0 |
| Yêu cầu rút vốn mới | DD-700 |
| Số tiền yêu cầu mới | 700.000.000 |

Giả định hợp đồng cho phép nhiều lần rút vốn trong thời hạn hiệu lực; DD-500 đã hoàn tất phê duyệt và ngân hàng đã xác nhận chấp nhận thông báo rút vốn, vì vậy 500 triệu đang được reserve. Các điều kiện tiên quyết của DD-500 đã đạt và ngày giải ngân theo lịch là ngày làm việc kế tiếp. Hạn mức không dùng chung với bảo lãnh/thư tín dụng trong tình huống này.

### Câu hỏi cần giải quyết

1. Phần hạn mức còn lại trước yêu cầu DD-700 là bao nhiêu?
2. Ngân hàng có thể chấp thuận toàn bộ yêu cầu mới 700 triệu không?
3. DD-500 đang chờ giải ngân có được tính vào mức sử dụng không?
4. Nếu DD-500 được giải ngân, hạn mức còn lại có thay đổi không?
5. Nếu DD-500 bị hủy hợp lệ hoặc hết hiệu lực, phần hạn mức nào được khôi phục?
6. Nếu khách hàng gửi lại DD-500 do timeout, có tạo thêm một khoản reserve không?

## 2. Phân biệt hạn mức, dư nợ và khoản rút vốn đang chờ

Ba đại lượng cần được theo dõi riêng:

- **Hạn mức được phê duyệt (approved facility limit):** mức tín dụng tối đa ngân hàng cam kết theo hợp đồng, trong thời hạn và điều kiện xác định.
- **Dư nợ gốc đã giải ngân (drawn outstanding):** phần vốn ngân hàng đã giải ngân và chưa được hoàn trả/ghi giảm gốc hợp lệ.
- **Khoản rút vốn đã được giữ chỗ (reserved drawdown):** phần hạn mức đã dành cho một yêu cầu rút vốn được chấp thuận nhưng chưa chuyển thành dư nợ đã giải ngân.

Không dùng tổng số dư khoản vay bao gồm lãi dự thu, phí, phạt hoặc khoản phải thu khác thay cho dư nợ gốc khi tính hạn mức, trừ khi hợp đồng quy định các khoản đó cũng tiêu thụ hạn mức.

### Công thức cơ bản

Với hạn mức chỉ tài trợ khoản vay trong tình huống này:

\[
\text{Hạn mức còn lại}
=\text{Hạn mức được phê duyệt}
-\text{Dư nợ gốc đã giải ngân}
-\text{Khoản rút vốn đang giữ chỗ}
-\text{Khoản sử dụng khác cùng hạn mức}
\]

Thay số:

\[
2.000.000.000-1.100.000.000-500.000.000-0
=400.000.000\text{ VND}
\]

| Chỉ tiêu | Số tiền |
|---|---:|
| Hạn mức được phê duyệt | 2.000.000.000 |
| Dư nợ gốc đã giải ngân | (1.100.000.000) |
| DD-500 đã được giữ chỗ | (500.000.000) |
| Khoản sử dụng khác | 0 |
| **Hạn mức còn lại** | **400.000.000** |
| Yêu cầu DD-700 | 700.000.000 |
| **Phần vượt hạn mức còn lại** | **300.000.000** |

DD-700 không thể được chấp thuận toàn bộ trong điều kiện hiện tại. Khách hàng có thể được xem xét rút tối đa 400 triệu nếu hợp đồng, mục đích sử dụng, điều kiện giải ngân và thẩm quyền đều cho phép; phần còn thiếu 300 triệu phải bị từ chối hoặc xử lý như đề nghị sửa số tiền theo xác nhận của khách hàng.

## 3. Trạng thái yêu cầu rút vốn quyết định có reserve hạn mức hay không

Không phải mọi yêu cầu đang hiển thị là “pending” đều đã tiêu thụ hạn mức. Cần định nghĩa trạng thái nghiệp vụ và thời điểm reservation có hiệu lực.

| Trạng thái yêu cầu | Ý nghĩa | Cách tính hạn mức |
|---|---|---|
| Draft | Khách hàng đang lập yêu cầu, chưa gửi | Chưa reserve |
| Submitted | Ngân hàng đã nhận yêu cầu | Theo hợp đồng/chính sách; trong tình huống này chưa reserve nếu chưa được chấp thuận |
| Awaiting authorization | Chờ người có thẩm quyền phê duyệt | Chưa reserve chính thức; có thể có cảnh báo/soft check để tránh hứa vượt hạn mức |
| Under review | Đang kiểm tra điều kiện giải ngân | Chưa reserve nếu chưa chấp thuận cam kết rút vốn |
| Approved internally | Đã đủ phê duyệt nội bộ nhưng chưa có xác nhận chấp thuận/booking theo hợp đồng | Chỉ reserve khi quy tắc facility xác định thời điểm cam kết |
| Accepted and reserved | Ngân hàng đã chấp thuận và giữ chỗ một phần hạn mức | Phải trừ vào hạn mức còn lại |
| Ready for disbursement | Đã đạt điều kiện, chờ ngày/phiên giải ngân | Tiếp tục tính là reserved |
| Partially disbursed | Đã giải ngân một phần | Phần đã giải ngân chuyển sang dư nợ; phần chưa giải ngân còn reserve |
| Fully disbursed | Đã giải ngân hết | Reserve của yêu cầu bằng 0; toàn bộ số đã giải ngân nằm trong dư nợ |
| Rejected/cancelled/expired | Bị từ chối, hủy có hiệu lực hoặc hết hiệu lực theo hợp đồng | Giải phóng reserve còn lại sau khi xác nhận không còn nghĩa vụ |

Trong bài này, DD-500 ở trạng thái **Accepted and reserved**. Do đó 500 triệu phải được trừ khi tính phần hạn mức còn lại dù chưa có bút toán giải ngân.

Nếu một yêu cầu mới chỉ đang chờ chữ ký và chưa đến thời điểm reserve theo hợp đồng, không được tự động coi toàn bộ số tiền là dư nợ. Ngược lại, nếu thông báo rút vốn đã được ngân hàng chấp thuận và tạo cam kết giải ngân, không được bỏ qua chỉ vì journal khoản vay chưa phát sinh.

## 4. Quyết định đối với yêu cầu DD-700

Hạn mức còn lại là 400 triệu, trong khi khách hàng yêu cầu 700 triệu. Ngân hàng có thể xử lý theo các nhánh:

| Điều kiện | Kết quả |
|---|---|
| Khách hàng đồng ý sửa yêu cầu còn 400 triệu và đủ điều kiện | Chấp thuận tối đa 400 triệu, tạo reservation riêng |
| Khách hàng không đồng ý giảm số tiền | Từ chối DD-700 do vượt hạn mức còn lại |
| Hợp đồng không cho phép rút một phần | Từ chối yêu cầu 700 triệu; không tự chia thành khoản 400 triệu |
| DD-500 bị hủy hợp lệ trước khi DD-700 được quyết định | Tính lại hạn mức; có thể tăng lên 900 triệu |
| DD-500 chỉ timeout/chưa rõ kết quả | Giữ reservation 500 triệu cho đến khi tra cứu có kết luận |

Không tự giảm yêu cầu 700 triệu xuống 400 triệu nếu khách hàng chưa xác nhận thay đổi. Hồ sơ phải lưu số tiền ban đầu, số tiền khách hàng đồng ý sửa và lý do.

### Kết quả đề xuất trong tình huống chính

Giả sử khách hàng đồng ý sửa DD-700 từ 700 triệu xuống 400 triệu, và hồ sơ tín dụng đáp ứng các điều kiện còn lại:

- DD-500 tiếp tục reserve 500 triệu.
- DD-700 được chấp thuận và reserve 400 triệu.
- Tổng dư nợ đã giải ngân: 1,1 tỷ.
- Tổng reserve: 900 triệu.
- Hạn mức còn lại: 0.

\[
2.000.000.000-1.100.000.000-500.000.000-400.000.000=0
\]

Nếu khách hàng không đồng ý sửa số tiền, DD-700 bị từ chối và hạn mức còn lại vẫn là 400 triệu.

## 5. Hồ sơ facility và điều kiện giải ngân

Trước khi chấp thuận một yêu cầu rút vốn, ngân hàng phải xác định hạn mức còn hiệu lực và các điều kiện rút vốn theo hợp đồng.

### Hồ sơ facility

- Mã hợp đồng/hạn mức và CIF khách hàng vay.
- Bên vay, bên đồng nghĩa vụ và bên bảo lãnh nếu có.
- Hạn mức gốc và hạn mức hiện tại sau điều chỉnh.
- Đồng tiền, mục đích sử dụng vốn và loại facility.
- Ngày hiệu lực, ngày hết hạn và thời hạn availability period.
- Lịch trả nợ, kỳ hạn từng lần rút và điều kiện quay vòng.
- Lãi suất, biên độ, phí cam kết và phí giải ngân.
- Tài sản bảo đảm, tỷ lệ bảo đảm và điều kiện giải chấp.
- Các sublimit, covenant và khoản sử dụng chung facility.
- Thẩm quyền phê duyệt và lịch sử sửa đổi hạn mức.

### Điều kiện rút vốn cần kiểm tra

- Yêu cầu được gửi trong availability period.
- Mục đích sử dụng phù hợp hợp đồng.
- Hồ sơ chứng minh mục đích/nhà cung cấp/hóa đơn nếu hợp đồng yêu cầu.
- Điều kiện tiên quyết (conditions precedent) đã đạt.
- Không có sự kiện vi phạm hoặc sự kiện làm dừng quyền rút vốn theo hợp đồng.
- Tài sản bảo đảm và tỷ lệ bảo đảm còn đạt yêu cầu.
- Dư nợ, reserve và sublimit sau giao dịch không vượt giới hạn.
- Lịch giải ngân, đồng tiền và tài khoản thụ hưởng hợp lệ.

Đủ hạn mức không đồng nghĩa tự động đủ điều kiện giải ngân. Một yêu cầu có thể còn room nhưng vẫn bị giữ lại vì chứng từ mục đích, covenant, tài sản bảo đảm hoặc thời hạn rút vốn chưa đạt.

## 6. Tính hạn mức khi có sublimit hoặc khoản sử dụng chung

Một facility có thể có hạn mức tổng và các giới hạn con theo mục đích, sản phẩm hoặc loại nghĩa vụ.

Ví dụ:

- Hạn mức tổng: 2 tỷ VND.
- Sublimit vốn lưu động: 1,5 tỷ VND.
- Sublimit nhập khẩu: 800 triệu VND.
- Dư nợ và reserve vốn lưu động có thể dùng chung hạn mức tổng.

Phần có thể rút phải đáp ứng đồng thời giới hạn tổng và sublimit liên quan:

\[
\text{Room được phép}
=\min(\text{Room facility},\text{Room sublimit},\text{Room theo điều kiện khác})
\]

Nếu facility dùng chung với bảo lãnh/thư tín dụng, khoản phát hành hoặc cam kết chưa giải ngân có thể tiêu thụ một phần hạn mức theo hệ số quy định trong hợp đồng. Không cộng toàn bộ giá trị danh nghĩa nếu hợp đồng quy định cách quy đổi hoặc tỷ lệ sử dụng khác.

Trong tình huống chính, không có khoản sử dụng khác hoặc sublimit ràng buộc nên room facility là 400 triệu.

## 7. Theo dõi hạn mức theo đồng tiền

Nếu hạn mức và yêu cầu rút vốn khác đồng tiền, phải xác định tỷ giá quy đổi và thời điểm dùng để kiểm tra room.

Các quy tắc cần ghi trong hợp đồng/chính sách:

- Đồng tiền gốc của facility.
- Đồng tiền yêu cầu rút và đồng tiền giải ngân.
- Tỷ giá áp dụng để tiêu thụ hạn mức.
- Nguồn tỷ giá, thời điểm chốt và hướng mua/bán.
- Biên độ tỷ giá hoặc buffer nếu chính sách yêu cầu.
- Cách xử lý biến động tỷ giá giữa ngày reserve và ngày giải ngân.
- Cách xử lý phần chênh lệch nếu số tiền quy đổi vượt room.

Không dùng tỷ giá hiện tại để viết lại số tiền reserve cũ nếu hợp đồng quy định khóa tỷ giá tại thời điểm chấp thuận. Nếu room được tính lại theo tỷ giá ngày giải ngân, phải tính và kiểm tra phần vượt trước khi thực hiện.

## 8. Vòng đời hạn mức từ reserve đến giải ngân

Hạn mức phải chuyển trạng thái nhất quán khi yêu cầu rút vốn thay đổi.

### Trước khi DD-500 được chấp thuận

Giả sử DD-500 đang ở trạng thái draft/submitted và chưa reserve:

\[
2.000.000.000-1.100.000.000=900.000.000
\]

Room có thể xem xét vẫn là 900 triệu, tùy quy tắc tiếp nhận và chấp thuận thông báo rút vốn.

### Khi DD-500 được accepted và reserve

\[
2.000.000.000-1.100.000.000-500.000.000=400.000.000
\]

Room còn lại giảm xuống 400 triệu.

### Khi DD-500 giải ngân đủ 500 triệu

- Dư nợ gốc tăng từ 1,1 tỷ lên 1,6 tỷ.
- Reserve DD-500 giảm từ 500 triệu xuống 0.
- Room còn lại vẫn là 400 triệu.

\[
2.000.000.000-1.600.000.000-0=400.000.000
\]

Việc chuyển reserve sang dư nợ không làm thay đổi tổng mức sử dụng hạn mức.

### Khi DD-500 giải ngân một phần 300 triệu

- Dư nợ gốc tăng lên 1,4 tỷ.
- Phần reserve còn lại của DD-500 là 200 triệu.
- Room còn lại vẫn là 400 triệu.

\[
2.000.000.000-1.400.000.000-200.000.000=400.000.000
\]

Không được giải phóng toàn bộ reserve 500 triệu khi mới giải ngân 300 triệu. Phần 200 triệu còn lại tiếp tục chiếm room đến khi giải ngân, hủy hoặc hết hiệu lực hợp lệ.

## 9. Khi nào reserve được giải phóng?

Reserve chỉ được giải phóng theo sự kiện có căn cứ.

| Sự kiện | Xử lý reserve |
|---|---|
| Giải ngân toàn bộ | Chuyển toàn bộ reserve thành dư nợ; reserve về 0 |
| Giải ngân một phần | Chuyển phần đã giải ngân thành dư nợ; giữ phần chưa giải ngân |
| Khách hàng hủy trước khi ngân hàng chấp thuận | Không có reserve chính thức hoặc giải phóng soft reservation |
| Hủy sau khi đã accepted | Chỉ giải phóng khi việc hủy có hiệu lực theo hợp đồng và ngân hàng xác nhận |
| Hết availability period | Xử lý phần chưa rút theo điều khoản; không tự giải phóng nếu còn nghĩa vụ không hủy ngang |
| Từ chối do điều kiện giải ngân không đạt | Không reserve hoặc giải phóng phần chưa cam kết theo quy tắc |
| Timeout/chưa rõ trạng thái | Giữ nguyên reserve cho đến khi tra cứu kết quả |
| Khách hàng sửa giảm số tiền | Giải phóng phần giảm sau khi sửa đổi được chấp thuận |

Nếu ngân hàng đã chấp nhận một thông báo rút vốn không thể hủy theo hợp đồng, không được giải phóng reserve chỉ vì khách hàng yêu cầu hủy. Cần kiểm tra thời điểm hủy và nghĩa vụ cam kết của ngân hàng.

## 10. Tác động đến dư nợ, lãi và phí

Khoản reserve chưa giải ngân thường chưa tạo dư nợ gốc. Tuy nhiên, hợp đồng có thể quy định phí cam kết trên phần hạn mức chưa sử dụng hoặc phí xử lý thông báo rút vốn.

| Thành phần | Khi reserve | Khi giải ngân |
|---|---|---|
| Dư nợ gốc | Chưa tăng | Tăng theo số tiền giải ngân |
| Hạn mức còn lại | Giảm theo reserve | Không đổi nếu reserve chuyển thành dư nợ cùng số tiền |
| Lãi vay trên dư nợ | Chưa tính trên phần chưa giải ngân, trừ thỏa thuận khác | Bắt đầu theo ngày giá trị/ngày giải ngân và hợp đồng |
| Phí cam kết | Có thể tính trên phần hạn mức chưa sử dụng theo hợp đồng | Cơ sở tính giảm khi room chưa sử dụng giảm |
| Phí giải ngân | Theo sự kiện và biểu phí/hợp đồng | Thu theo điều kiện hợp đồng |
| Lịch trả nợ | Chưa bắt đầu cho phần chưa giải ngân | Bắt đầu theo lịch của lần rút |

Không tự tính lãi vay trên DD-500 chỉ vì đã reserve. Cần xác định ngày giá trị giải ngân và điều khoản lãi. Ngược lại, phí cam kết có thể tính trên room chưa sử dụng, vì vậy việc reserve có thể làm thay đổi cơ sở tính phí dù dư nợ chưa tăng.

### Ví dụ lãi sau giải ngân

Nếu DD-500 giải ngân 500 triệu, lãi suất minh họa 9%/năm, số ngày tính lãi là 30 ngày, quy ước 365 ngày:

\[
500.000.000\times9\%\times\frac{30}{365}
=3.698.630,14\text{ VND}
\]

Đây là lãi minh họa trên phần đã giải ngân, trước làm tròn và trước các điều khoản khác. Không tính lãi trên 200 triệu còn reserve nếu chưa giải ngân.

## 11. Bút toán và hồ sơ theo dõi hạn mức

Reserve hạn mức và giải ngân là hai sự kiện khác nhau.

### 11.1. Khi DD-500 được accepted và reserve

Giả định chưa giải ngân:

- Tạo bản ghi cam kết/rút vốn đã được chấp thuận trong hồ sơ facility.
- Ghi giảm room khả dụng 500 triệu.
- Theo dõi 500 triệu ở sổ cam kết/ngoại bảng hoặc sổ phụ hạn mức theo chính sách ngân hàng.
- Chưa ghi tăng dư nợ gốc 500 triệu.
- Chưa ghi journal giải ngân vào tài khoản khách hàng.

Việc theo dõi ngoại bảng có thể sử dụng bút toán cam kết theo sơ đồ kế toán của ngân hàng. Không được coi bản ghi reserve là journal ghi Nợ khoản vay.

### 11.2. Khi DD-500 giải ngân 500 triệu vào tài khoản tiền gửi khách hàng

Ví dụ bút toán trên sổ ngân hàng:

| Journal | Tài khoản minh họa | Nợ (VND) | Có (VND) |
|---|---|---:|---:|
| JRN-DD-500 | Cho vay khách hàng - dư nợ gốc | 500.000.000 |  |
| JRN-DD-500 | Tiền gửi thanh toán khách hàng |  | 500.000.000 |
| **Tổng** |  | **500.000.000** | **500.000.000** |

Sau khi journal có hiệu lực:

- Dư nợ gốc tăng 500 triệu.
- Reserve DD-500 giảm 500 triệu.
- Room không đổi ở mức 400 triệu.
- Lãi bắt đầu tính theo ngày giá trị và điều khoản khoản vay.

Nếu tiền được chuyển thẳng cho nhà cung cấp, tài khoản Có có thể là tài khoản thanh toán/clearing phù hợp thay vì tiền gửi khách hàng. Phải ghi theo dòng tiền thực tế và hợp đồng.

### 11.3. Khi DD-500 bị hủy hợp lệ trước giải ngân

- Cập nhật trạng thái DD-500 thành cancelled theo căn cứ.
- Giải phóng reserve 500 triệu.
- Không ghi journal tăng dư nợ gốc.
- Không ghi Có tiền gửi khách hàng.
- Room tăng từ 400 triệu lên 900 triệu.

Giải phóng reserve không phải thu nợ và không tạo dòng tiền.

## 12. Xử lý DD-700 khi khách hàng không đồng ý giảm số tiền

Nếu khách hàng giữ yêu cầu 700 triệu:

- Từ chối DD-700 do room hiện tại chỉ còn 400 triệu.
- Không tạo reserve 700 triệu.
- Không ghi journal giải ngân.
- Không thay đổi dư nợ gốc 1,1 tỷ.
- Không thay đổi reserve DD-500 500 triệu.
- Room còn lại vẫn là 400 triệu.
- Gửi thông báo nêu số tiền yêu cầu, room hiện có và lý do không thể chấp thuận toàn bộ.

Nếu khách hàng muốn tăng hạn mức, phải có quy trình đề nghị sửa đổi facility, thẩm định/phê duyệt và ký sửa đổi hợp đồng theo thẩm quyền. Không dùng một yêu cầu rút vốn để ngầm tăng cam kết tín dụng.

## 13. Hủy DD-500 và tính lại room

Giả sử khách hàng yêu cầu hủy DD-500. Ngân hàng phải xác định DD-500 còn hủy được hay đã trở thành nghĩa vụ cam kết không thể hủy.

Nếu việc hủy được chấp thuận và có hiệu lực:

\[
2.000.000.000-1.100.000.000-0=900.000.000\text{ VND}
\]

Room tăng lên 900 triệu. Khi đó DD-700 700 triệu có thể được xem xét, nhưng vẫn phải kiểm tra các điều kiện giải ngân khác.

Nếu DD-500 đã được chấp thuận không hủy ngang hoặc ngân hàng đã gửi xác nhận giải ngân theo hợp đồng:

- Không tự giải phóng reserve.
- Chuyển yêu cầu hủy đến cấp có thẩm quyền/đơn vị quản lý hợp đồng.
- Chỉ cập nhật room sau khi có xác nhận hủy hợp lệ.
- Nếu có phí hủy hoặc chi phí cam kết, tính theo điều khoản.

## 14. Retry DD-500 và hai yêu cầu rút vốn độc lập

Tải cao hoặc timeout có thể khiến khách hàng gửi lại yêu cầu rút vốn. Phải phân biệt retry của cùng thông báo với hai yêu cầu độc lập.

### Một yêu cầu DD-500 bị gửi lại

Khách hàng gửi DD-500 500 triệu. Ngân hàng đã chấp thuận và reserve 500 triệu nhưng phản hồi đến kênh bị timeout. Kênh gửi lại cùng mã yêu cầu:

| Dấu vết | Lần đầu | Lần gửi lại |
|---|---|---|
| Mã yêu cầu rút vốn | DD-500 | DD-500 |
| Khóa chống gửi trùng | IDEM-DD-500 | IDEM-DD-500 |
| Request ID | REQ-01 | REQ-02 |
| Facility | FAC-2026-018 | FAC-2026-018 |
| Số tiền | 500.000.000 | 500.000.000 |
| Reserve | 500.000.000 | 0 bổ sung |
| Dư nợ gốc | Chưa tăng | 0 bổ sung |
| Phí/hiệu ứng cam kết | Theo DD-500 một lần | Không tạo lần hai |

Lần gửi lại phải trả trạng thái DD-500 và tham chiếu reserve gốc. Không tạo DD-501 mới, không reserve thêm 500 triệu và không làm room giảm xuống âm 100 triệu.

### Hai yêu cầu độc lập

Khách hàng có hai chỉ thị riêng:

- DD-601: rút 250 triệu cho đơn hàng A.
- DD-602: rút 200 triệu cho đơn hàng B.

Nếu room khả dụng là 400 triệu:

- Nếu DD-601 reserve trước, room còn 150 triệu; DD-602 200 triệu không đủ.
- Nếu DD-602 reserve trước, room còn 200 triệu; DD-601 250 triệu không đủ.
- Không được chấp thuận cả hai vì tổng 450 triệu vượt room 400 triệu.

Hai yêu cầu có số tiền hoặc thời điểm giống nhau vẫn có thể là hai chỉ thị hợp lệ. Cần căn cứ mã yêu cầu gốc, khóa chống gửi trùng, chứng từ/mục đích sử dụng và xác nhận khách hàng.

## 15. Hai yêu cầu rút vốn đồng thời

Hai kênh hoặc hai người dùng doanh nghiệp có thể gửi yêu cầu gần như cùng lúc. Cả hai không được cùng kiểm tra room 400 triệu rồi cùng reserve vượt tổng.

| Thứ tự reserve | Room ban đầu | Reserve trước | Room còn lại | Kết quả yêu cầu sau |
|---|---:|---:|---:|---|
| Nhánh A | 400.000.000 | DD-601: 250.000.000 | 150.000.000 | DD-602: 200 triệu bị từ chối/đề nghị sửa |
| Nhánh B | 400.000.000 | DD-602: 200.000.000 | 200.000.000 | DD-601: 250 triệu bị từ chối/đề nghị sửa |

Thứ tự chấp nhận phải có thể truy vết theo thời điểm và quyết định phê duyệt. Không được để tổng reserve vượt room facility hoặc sublimit.

## 16. Hạn mức quay vòng và hạn mức không quay vòng

Việc trả nợ có khôi phục room hay không phụ thuộc loại facility và điều khoản.

| Loại facility | Khi khách hàng trả gốc | Tác động đến room |
|---|---|---|
| Hạn mức quay vòng (revolving) | Gốc được trả hợp lệ trong thời hạn và không có hạn chế | Room có thể được khôi phục theo hợp đồng |
| Khoản vay kỳ hạn/không quay vòng (term/non-revolving) | Gốc được trả theo lịch | Không tự động khôi phục quyền rút vốn đã sử dụng |
| Hạn mức có sublimit | Trả một khoản có thể chỉ khôi phục sublimit tương ứng | Phải kiểm tra room tổng và room con |
| Hạn mức có borrowing base | Giá trị tài sản/hàng tồn kho phải đáp ứng tỷ lệ | Room có thể giảm dù dư nợ không tăng |

Trong tình huống chính, facility là revolving nên gốc trả hợp lệ có thể khôi phục room. Nếu là term/non-revolving, không được cộng khoản trả nợ vào room còn lại trừ khi hợp đồng cho phép tái rút.

### Ví dụ trả gốc

Sau khi DD-500 được giải ngân, dư nợ gốc là 1,6 tỷ và room còn 400 triệu. Khách hàng trả gốc 100 triệu:

- Với facility revolving: dư nợ còn 1,5 tỷ; room có thể tăng lên 500 triệu.
- Với facility non-revolving: dư nợ còn 1,5 tỷ; room không tự tăng, vẫn theo lịch cam kết/khả năng rút còn lại của hợp đồng.

Phải phân biệt tiền khách hàng nộp để trả lãi/phí với khoản trả gốc. Chỉ phần được hạch toán giảm dư nợ gốc mới có thể tác động đến room theo điều khoản.

## 17. Hạn mức bị ảnh hưởng bởi điều kiện tài sản bảo đảm và covenant

Room theo phép tính hạn mức không nhất thiết bằng số tiền được giải ngân ngay.

Ví dụ:

- Room facility sau dư nợ và reserve: 400 triệu.
- Room theo giá trị tài sản bảo đảm sau haircut: 350 triệu.
- Room theo sublimit vốn lưu động: 300 triệu.

Số tiền tối đa có thể xem xét:

\[
\min(400,350,300)=300\text{ triệu VND}
\]

Nếu khách hàng đề nghị rút 400 triệu, phần 100 triệu vượt điều kiện khác phải được xử lý theo hợp đồng/chính sách. Không gọi 400 triệu là số tiền có thể giải ngân ngay chỉ vì facility room còn 400 triệu.

Các điều kiện có thể làm giảm khả năng rút:

- Giá trị tài sản bảo đảm giảm hoặc hết hiệu lực định giá.
- Tỷ lệ cho vay trên giá trị tài sản bảo đảm vượt ngưỡng.
- Covenant tài chính không đạt.
- Chứng từ mục đích sử dụng vốn thiếu hoặc không phù hợp.
- Hết availability period.
- Sự kiện vi phạm hoặc điều kiện dừng giải ngân phát sinh.
- Sublimit theo ngành, sản phẩm hoặc đồng tiền đã được sử dụng hết.

## 18. Phí cam kết trên hạn mức chưa sử dụng

Phí cam kết có thể tính trên phần hạn mức chưa sử dụng theo hợp đồng. Vì vậy reserve DD-500 có thể làm thay đổi cơ sở tính phí ngay cả khi chưa tăng dư nợ gốc.

Ví dụ minh họa:

- Hạn mức: 2 tỷ.
- Dư nợ gốc: 1,1 tỷ.
- Reserve DD-500: 500 triệu.
- Room chưa sử dụng: 400 triệu.
- Phí cam kết giả định: 0,5%/năm.

Phí cam kết một ngày theo cơ sở 365 ngày:

\[
400.000.000\times0,5\%\times\frac{1}{365}
=5.479,45\text{ VND}
\]

Nếu hợp đồng quy định phí cam kết tính trên hạn mức chưa sử dụng sau khi trừ reserve, đây là số tiền cơ sở minh họa. Nếu hợp đồng định nghĩa cơ sở tính khác, phải áp dụng đúng điều khoản, không tự chọn công thức này.

## 19. Bút toán khi giải ngân và thu nợ

### Giải ngân DD-500

Khi giải ngân 500 triệu vào tài khoản tiền gửi của khách hàng:

| Journal | Tài khoản minh họa | Nợ (VND) | Có (VND) |
|---|---|---:|---:|
| JRN-DD-500 | Cho vay khách hàng - dư nợ gốc | 500.000.000 |  |
| JRN-DD-500 | Tiền gửi thanh toán khách hàng |  | 500.000.000 |
| **Tổng** |  | **500.000.000** | **500.000.000** |

### Thu gốc 100 triệu

Giả sử khách hàng trả gốc bằng tiền trong tài khoản tiền gửi:

| Journal | Tài khoản minh họa | Nợ (VND) | Có (VND) |
|---|---|---:|---:|
| JRN-REPAY-100 | Tiền gửi thanh toán khách hàng | 100.000.000 |  |
| JRN-REPAY-100 | Cho vay khách hàng - dư nợ gốc |  | 100.000.000 |
| **Tổng** |  | **100.000.000** | **100.000.000** |

Chỉ giảm room sau khi khoản thu được phân bổ vào gốc theo đúng hợp đồng. Tiền thu để trả lãi hoặc phí không làm giảm dư nợ gốc.

### Thu lãi

Nếu khách hàng trả 3,7 triệu tiền lãi, bút toán phải vào tài khoản lãi phải thu/thu nhập lãi phù hợp. Không ghi giảm dư nợ gốc 3,7 triệu chỉ để tăng room.

## 20. Thông tin trạng thái cần hiển thị cho khách hàng/doanh nghiệp

Thông tin hạn mức cần phân biệt:

- Hạn mức được phê duyệt.
- Dư nợ gốc đã giải ngân.
- Khoản rút vốn đã được chấp thuận và đang reserve.
- Khoản rút vốn mới đang chờ phê duyệt.
- Hạn mức còn lại có thể đề nghị rút.
- Hạn mức có thể giải ngân sau khi kiểm tra điều kiện.
- Ngày hết hiệu lực/availability period.
- Điều kiện còn thiếu và trạng thái xử lý.

Ví dụ thông báo:

> Hạn mức FAC-2026-018 là 2.000.000.000 VND. Dư nợ gốc hiện tại là 1.100.000.000 VND. Khoản rút vốn DD-500 trị giá 500.000.000 VND đã được chấp thuận và đang giữ chỗ. Hạn mức còn lại hiện tại là 400.000.000 VND. Yêu cầu DD-700 trị giá 700.000.000 VND vượt hạn mức còn lại 300.000.000 VND. Ngân hàng có thể xem xét số tiền tối đa 400.000.000 VND nếu khách hàng xác nhận sửa yêu cầu và các điều kiện giải ngân được đáp ứng.

Không hiển thị “đã giải ngân” cho khoản chỉ mới reserve. Không hiển thị “còn hạn mức 900 triệu” nếu DD-500 đã được chấp thuận và reserve có hiệu lực.

## 21. Timeout và yêu cầu rút vốn chưa rõ kết quả

Nếu ngân hàng đã chấp thuận DD-500 nhưng phản hồi đến khách hàng bị timeout, khách hàng có thể gửi lại yêu cầu. Timeout không chứng minh ngân hàng chưa reserve.

### Quy trình tra cứu

1. Tra cứu mã DD-500 và khóa chống gửi trùng.
2. Kiểm tra trạng thái phê duyệt và thời điểm accepted.
3. Kiểm tra sổ theo dõi reserve của FAC-2026-018.
4. Kiểm tra DD-500 đã giải ngân toàn bộ/một phần chưa.
5. Kiểm tra journal tăng dư nợ và tài khoản nhận tiền.
6. Kiểm tra lịch sử gửi lại, sửa số tiền hoặc hủy.
7. Nếu đã reserve, trả trạng thái gốc và không tạo reserve mới.
8. Nếu đã giải ngân, trả trạng thái giải ngân gốc; không ghi nợ khoản vay lần hai.
9. Nếu chưa rõ ngân hàng đã chấp thuận hay chưa, chuyển pending/unknown và điều tra trước khi thay đổi room.
10. Khi có kết luận, cập nhật reserve, dư nợ, room và đối soát.

Không tự giải phóng 500 triệu chỉ vì khách hàng không nhận được phản hồi. Nếu ngân hàng đã tạo cam kết hợp lệ, khoản reserve phải được duy trì cho đến khi có sự kiện hủy/giải phóng có hiệu lực.

## 22. Tải cao và yêu cầu độ trễ khi kiểm tra room

Trong giờ cao điểm, nhiều yêu cầu rút vốn có thể đến đồng thời trên cùng facility. Ngân hàng cần trả kết quả nhanh nhưng không được cho phép tổng dư nợ cộng reserve vượt hạn mức.

### Chỉ tiêu cần đo

- Thời gian tra cứu facility, dư nợ và reserve.
- Thời gian tính room sau khi nhận yêu cầu.
- Thời gian kiểm tra sublimit, covenant và điều kiện giải ngân.
- Thời gian từ nhận yêu cầu đến accepted/rejected/pending.
- Thời gian tạo reserve sau phê duyệt.
- Thời gian cập nhật room sau giải ngân/hủy/thu gốc.
- Thời gian tra cứu timeout và trạng thái unknown.
- Tuổi khoản yêu cầu đang chờ phê duyệt hoặc chờ giải ngân.

### Mục tiêu minh họa

| Nghiệp vụ | Điểm kết thúc | Mục tiêu ví dụ ở tải cao |
|---|---|---|
| Tra cứu room facility | Trả hạn mức, dư nợ, reserve và room | P95 ≤ 1 giây; P99 ≤ 2 giây |
| Kiểm tra yêu cầu rút vốn | Trả room và điều kiện sơ bộ | P95 ≤ 2 giây; P99 ≤ 5 giây |
| Reserve sau phê duyệt | Room phản ánh khoản reserve mới | P95 ≤ 1 giây; P99 ≤ 2 giây |
| Cập nhật sau giải ngân | Dư nợ tăng, reserve giảm và room nhất quán | P95 ≤ 2 giây; P99 ≤ 5 giây |
| Tra cứu trạng thái DD | Trả trạng thái mới nhất đã biết | P95 ≤ 1 giây; P99 ≤ 2 giây |

Các ngưỡng là mục tiêu minh họa, cần hiệu chỉnh theo sản phẩm, tải dự báo và thỏa thuận dịch vụ. Không dùng SLA tra cứu room để cam kết thời gian chuyển tiền đến người thụ hưởng.

### Điều kiện đúng khi tải cao

- Không có hai yêu cầu cùng reserve một phần room.
- Tổng dư nợ gốc + reserve + khoản sử dụng khác không vượt giới hạn.
- Reserve được tạo một lần cho một mã yêu cầu.
- Khi reserve chuyển thành dư nợ, room không giảm hai lần.
- Retry trả trạng thái gốc, không tạo yêu cầu mới.
- Hai yêu cầu độc lập được kiểm tra cộng dồn.
- Hủy chỉ giải phóng reserve sau khi có hiệu lực.
- Giao dịch unknown có người xử lý, SLA và không bị giải phóng tự động.

## 23. Đối soát hạn mức cuối ngày

Đối soát phải xác nhận số dư facility, dư nợ và các khoản reserve khớp với từng yêu cầu rút vốn.

### Bảng cầu nối hạn mức

| Thành phần | Số tiền |
|---|---:|
| Hạn mức được phê duyệt | 2.000.000.000 |
| Dư nợ gốc đã giải ngân | (1.100.000.000) |
| DD-500 đã reserve | (500.000.000) |
| Khoản sử dụng khác | 0 |
| Room cuối ngày | 400.000.000 |

### Dữ liệu cần đối chiếu

1. Facility ID, CIF và hạn mức có hiệu lực.
2. Các sửa đổi hợp đồng và ngày hiệu lực.
3. Dư nợ gốc đầu ngày/cuối ngày.
4. Các lần giải ngân và thu gốc.
5. Danh sách drawdown request theo trạng thái.
6. Reserve tạo mới, giảm, chuyển thành dư nợ và giải phóng.
7. Sublimit và khoản sử dụng chung facility.
8. Đồng tiền và tỷ giá quy đổi hạn mức.
9. Điều kiện giải ngân, covenant và tài sản bảo đảm.
10. Journal giải ngân, thu gốc, lãi và phí.
11. Lịch sử retry, timeout, hủy và return.
12. Người phê duyệt và bằng chứng chấp thuận.

### Câu hỏi đối soát

- Mỗi reserve có đúng một drawdown request gốc không?
- DD-500 có bị tính đồng thời là reserve và dư nợ sau giải ngân không?
- Phần reserve còn lại có đúng sau giải ngân một phần không?
- Hạn mức có bị tăng lại khi khoản hủy chưa có hiệu lực không?
- Khoản thu lãi/phí có bị tính nhầm là thu gốc để khôi phục room không?
- Hai yêu cầu độc lập có bị gộp thành một hoặc bỏ sót không?
- Retry có tạo reserve hoặc giải ngân lần hai không?
- Room theo facility có khớp room theo sublimit và tài sản bảo đảm không?
- Giao dịch pending/unknown có owner, SLA và thời điểm xem xét lại không?

## 24. Quyền phê duyệt và hồ sơ ngoại lệ

| Vai trò | Trách nhiệm |
|---|---|
| Quan hệ khách hàng/tín dụng | Tiếp nhận yêu cầu, đối chiếu mục đích và hồ sơ |
| Chuyên viên tín dụng | Tính room, kiểm tra điều kiện và đề xuất chấp thuận |
| Kiểm soát tín dụng | Kiểm tra hạn mức, dư nợ, reserve và điều kiện hợp đồng |
| Cấp phê duyệt | Phê duyệt theo thẩm quyền và mức rủi ro |
| Bộ phận giải ngân | Kiểm tra điều kiện cuối và thực hiện giải ngân |
| Kế toán tín dụng | Đối chiếu journal, dư nợ và phân bổ thu nợ |
| Quản lý tài sản bảo đảm | Xác nhận giá trị, phạm vi và hiệu lực tài sản bảo đảm |

Hồ sơ ngoại lệ cần có:

- Facility ID và drawdown request ID.
- Hạn mức gốc/hiện tại và ngày hiệu lực.
- Dư nợ gốc, reserve và khoản sử dụng khác.
- Công thức tính room và số tiền vượt.
- Trạng thái từng yêu cầu rút vốn.
- Điều kiện giải ngân còn thiếu.
- Tài sản bảo đảm, sublimit và covenant liên quan.
- Số tiền khách hàng yêu cầu và số tiền khách hàng đồng ý sửa.
- Journal và bằng chứng giải ngân/thu nợ nếu có.
- Người lập, người kiểm soát, người duyệt và thời điểm.
- SLA và kết quả xử lý pending/unknown.

Người lập yêu cầu không tự phê duyệt tăng hạn mức hoặc giải phóng cam kết vượt thẩm quyền. Việc sửa hạn mức phải có hồ sơ, quyết định và hiệu lực hợp đồng.

## 25. Tiêu chí nghiệm thu nghiệp vụ

| ID | Điều kiện | Kết quả cần đạt |
|---|---|---|
| LND-003-01 | Tra cứu facility | Lấy đúng hạn mức 2 tỷ và loại revolving |
| LND-003-02 | Tra cứu dư nợ gốc | Lấy đúng dư nợ 1,1 tỷ |
| LND-003-03 | Tra cứu DD-500 | Nhận diện yêu cầu 500 triệu đã accepted và reserved |
| LND-003-04 | Tính room | Tính đúng 2 tỷ - 1,1 tỷ - 500 triệu = 400 triệu |
| LND-003-05 | Yêu cầu DD-700 | Nhận diện yêu cầu 700 triệu vượt room 300 triệu |
| LND-003-06 | Yêu cầu đang draft | Không tính là reserve chính thức |
| LND-003-07 | Yêu cầu chờ phê duyệt | Áp dụng đúng thời điểm reserve theo hợp đồng/chính sách |
| LND-003-08 | Accepted and reserved | Trừ room ngay khi reservation có hiệu lực |
| LND-003-09 | Ready for disbursement | Tiếp tục tính là reserve cho đến khi giải ngân/hủy hợp lệ |
| LND-003-10 | Giải ngân toàn bộ DD-500 | Dư nợ tăng 500 triệu, reserve giảm 500 triệu, room giữ ở 400 triệu |
| LND-003-11 | Giải ngân một phần | Phần đã giải ngân chuyển thành dư nợ; phần còn lại tiếp tục reserve |
| LND-003-12 | Hủy DD-500 hợp lệ | Giải phóng reserve và room tăng lên 900 triệu |
| LND-003-13 | Timeout DD-500 | Tra cứu trạng thái gốc trước khi thay đổi reserve |
| LND-003-14 | Retry DD-500 | Không tạo reserve hoặc giải ngân lần hai |
| LND-003-15 | Hai yêu cầu độc lập | Cộng dồn reserve riêng và không vượt room |
| LND-003-16 | Yêu cầu vượt room | Không chấp thuận toàn bộ nếu chưa tăng hạn mức hợp lệ |
| LND-003-17 | Sửa giảm số tiền | Chỉ cập nhật sau xác nhận khách hàng và phê duyệt cần thiết |
| LND-003-18 | Sublimit | Room được giới hạn bởi facility và sublimit áp dụng |
| LND-003-19 | Tài sản bảo đảm | Kiểm tra room theo giá trị bảo đảm/haircut |
| LND-003-20 | Covenant/điều kiện giải ngân | Không giải ngân khi điều kiện bắt buộc chưa đạt |
| LND-003-21 | Đồng tiền khác nhau | Quy đổi theo tỷ giá và thời điểm quy định |
| LND-003-22 | Lãi vay | Chỉ tính trên dư nợ đã giải ngân theo ngày giá trị |
| LND-003-23 | Phí cam kết | Tính theo cơ sở và điều khoản hợp đồng |
| LND-003-24 | Hạn mức revolving | Chỉ khôi phục room sau thu gốc hợp lệ theo hợp đồng |
| LND-003-25 | Hạn mức non-revolving | Không tự khôi phục room khi thu gốc |
| LND-003-26 | Journal giải ngân | Nợ khoản vay/Có tài khoản nhận tiền cân bằng |
| LND-003-27 | Thu nợ gốc | Chỉ phần phân bổ vào gốc làm giảm dư nợ gốc |
| LND-003-28 | Tải cao | Hai yêu cầu đồng thời không reserve vượt room |
| LND-003-29 | Đối soát cuối ngày | Facility, dư nợ, reserve, journal và room khớp |
| LND-003-30 | Hồ sơ ngoại lệ | Có nguyên nhân, bằng chứng, người xử lý, SLA và phê duyệt |

### Các tình huống kiểm tra trọng tâm

**Tình huống 1 — tính room khi có DD-500 đang reserve**

- Hạn mức 2 tỷ; dư nợ gốc 1,1 tỷ; DD-500 500 triệu đã accepted/reserved; DD-700 yêu cầu 700 triệu.
- Kết quả đạt: room còn 400 triệu; DD-700 vượt 300 triệu.

**Tình huống 2 — DD-500 giải ngân toàn bộ**

- DD-500 giải ngân đủ 500 triệu.
- Kết quả đạt: dư nợ tăng 1,6 tỷ; reserve về 0; room vẫn 400 triệu.

**Tình huống 3 — DD-500 giải ngân một phần**

- DD-500 giải ngân 300 triệu trong tổng 500 triệu.
- Kết quả đạt: dư nợ 1,4 tỷ; reserve còn 200 triệu; room vẫn 400 triệu.

**Tình huống 4 — DD-500 bị hủy hợp lệ**

- Ngân hàng xác nhận DD-500 được hủy có hiệu lực trước giải ngân.
- Kết quả đạt: reserve về 0; room tăng lên 900 triệu; DD-700 được xem xét lại.

**Tình huống 5 — retry DD-500 và hai yêu cầu độc lập**

- DD-500 500 triệu bị gửi lại cùng mã/khóa chống gửi trùng; khách hàng đồng thời có DD-601 250 triệu và DD-602 200 triệu là hai chỉ thị riêng.
- Kết quả đạt: retry DD-500 không tạo reserve lần hai; DD-601/DD-602 được kiểm tra cộng dồn, không cùng vượt room 400 triệu.

**Tình huống 6 — sublimit thấp hơn room facility**

- Room facility 400 triệu, room theo sublimit vốn lưu động 300 triệu.
- Kết quả đạt: số tiền tối đa có thể xem xét là 300 triệu trước khi kiểm tra điều kiện khác.

**Tình huống 7 — facility non-revolving**

- Khách hàng trả gốc 100 triệu trên facility không quay vòng.
- Kết quả đạt: dư nợ giảm 100 triệu nhưng room không tự khôi phục nếu hợp đồng không cho tái rút.

## 26. Checklist tính phần hạn mức còn lại

Trước khi trả lời khách hàng hoặc chấp thuận một yêu cầu rút vốn, xác nhận:

1. Facility ID và CIF có đúng khách hàng vay không?
2. Hạn mức được phê duyệt hiện tại là bao nhiêu?
3. Có sửa đổi hạn mức nào đã có hiệu lực chưa?
4. Loại facility là revolving hay non-revolving?
5. Đồng tiền facility và đồng tiền yêu cầu rút có giống nhau không?
6. Tỷ giá và thời điểm quy đổi room được quy định thế nào?
7. Dư nợ gốc đã giải ngân hiện tại là bao nhiêu?
8. Có khoản lãi/phí nào bị cộng nhầm vào dư nợ gốc không?
9. Có yêu cầu rút vốn nào đang draft/submitted/awaiting authorization không?
10. Trạng thái nào làm reservation có hiệu lực theo hợp đồng?
11. DD-500 đã được ngân hàng accepted và reserve chưa?
12. Reserve còn lại của từng yêu cầu là bao nhiêu?
13. Có giải ngân một phần nào cần chuyển reserve sang dư nợ không?
14. Có khoản sử dụng chung facility hoặc sublimit nào không?
15. Room theo tài sản bảo đảm và covenant là bao nhiêu?
16. Availability period còn hiệu lực không?
17. Điều kiện tiên quyết và mục đích sử dụng vốn đã đạt chưa?
18. Yêu cầu mới có vượt room không?
19. Khách hàng có đồng ý sửa giảm số tiền không?
20. Hợp đồng có cho phép rút một phần không?
21. Có phí cam kết/giải ngân/hủy cần tính không?
22. Có yêu cầu timeout/retry nào phải tra cứu theo mã gốc không?
23. Hai yêu cầu độc lập có được cộng dồn room không?
24. Sau reserve/giải ngân/hủy, dư nợ và room có khớp không?
25. Hồ sơ phê duyệt, journal, SLA và kết quả đối soát đã đầy đủ chưa?

Phần hạn mức còn lại phải được tính từ **hạn mức có hiệu lực trừ dư nợ gốc đã giải ngân, reserve còn hiệu lực và các khoản sử dụng chung theo hợp đồng**. Trong tình huống này, room là **400 triệu VND**; DD-700 700 triệu vượt 300 triệu. Khi DD-500 giải ngân, reserve chuyển thành dư nợ nên room không đổi. Chỉ giải phóng reserve khi có hủy/giảm có hiệu lực hoặc kết quả cuối hợp lệ. Một lần gửi lại DD-500 chỉ có một hiệu ứng hạn mức; hai yêu cầu độc lập phải được cộng dồn và kiểm tra riêng.
