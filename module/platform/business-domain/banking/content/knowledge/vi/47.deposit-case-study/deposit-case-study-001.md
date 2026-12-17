# Lập hồ sơ khách hàng có tài khoản thanh toán và khoản gửi kỳ hạn

Case study này mô phỏng một khách hàng cá nhân mở tài khoản thanh toán, nộp tiền, trích một phần số dư để mở khoản tiền gửi có kỳ hạn và nhận gốc/lãi khi đáo hạn. Hồ sơ phải liên kết được thông tin khách hàng, tài khoản thanh toán, hợp đồng tiền gửi, chứng từ, bút toán và biến động số dư trong suốt vòng đời sản phẩm.

Trọng tâm là phân biệt ba đối tượng: hồ sơ khách hàng (CIF), tài khoản thanh toán và khoản tiền gửi có kỳ hạn. Một khách hàng có thể có nhiều tài khoản/sản phẩm; mở khoản tiền gửi có kỳ hạn không tạo ra khách hàng mới. Trên sổ ngân hàng, tiền gửi thanh toán và tiền gửi có kỳ hạn đều là nghĩa vụ phải trả khách hàng, nhưng phải được theo dõi riêng theo sản phẩm, kỳ hạn, lãi suất và ngày đáo hạn.

Các dữ liệu cá nhân trong tình huống đều là dữ liệu giả lập. Số tiền, lãi suất, kỳ hạn và quy tắc sản phẩm được nêu rõ để người học tính toán; khi triển khai thực tế phải áp dụng biểu phí, hợp đồng, chính sách KYC, hệ thống tài khoản và quy định hiện hành của ngân hàng.

## 1. Mục tiêu của case study

Sau khi xử lý tình huống, người học cần xác định được:

- Hồ sơ khách hàng cần lưu dữ liệu nào để mở tài khoản thanh toán và tiền gửi kỳ hạn.
- Điều kiện nào phải đạt trước khi kích hoạt tài khoản hoặc nhận tiền gửi.
- Cách liên kết CIF, tài khoản thanh toán, khoản tiền gửi và chứng từ.
- Số dư sổ cái, số dư khả dụng, khoản giữ và số dư tiền gửi kỳ hạn thay đổi ra sao.
- Bút toán Nợ/Có của ngân hàng khi nộp tiền, mở khoản gửi, dự thu lãi và đáo hạn.
- Cách xử lý rút trước hạn, phong tỏa, thiếu số dư, giao dịch timeout và sai lệch hồ sơ.
- Cách phân biệt một lệnh gửi lại với hai lệnh chuyển tiền riêng cùng tác động tài khoản.
- Yêu cầu về độ trễ, tính đúng số dư và đối soát khi lượng giao dịch tăng cao.

## 2. Tình huống nghiệp vụ và giả định

Khách hàng cá nhân A đến ngân hàng mở tài khoản thanh toán VND để nhận lương, chi tiêu và quản lý tiền tiết kiệm. Sau khi hoàn tất xác minh danh tính, khách hàng nộp 200.000.000 VND tiền mặt vào tài khoản thanh toán.

Khách hàng muốn gửi có kỳ hạn 150.000.000 VND trong 180 ngày, lãi suất cố định 5%/năm, nhận lãi khi đáo hạn. Gốc và lãi được chuyển vào tài khoản thanh toán vừa mở. Khách hàng không đăng ký tự động tái tục. Phần còn lại 50.000.000 VND được giữ trong tài khoản thanh toán để sử dụng.

| Thuộc tính | Giá trị giả định |
|---|---|
| Loại khách hàng | Cá nhân cư trú |
| Đồng tiền | VND |
| Tài khoản thanh toán | Không trả lãi trong tình huống |
| Tiền nộp ban đầu | 200.000.000 VND |
| Tiền gửi có kỳ hạn | 150.000.000 VND |
| Kỳ hạn | 180 ngày |
| Lãi suất tiền gửi | 5%/năm, cố định trong kỳ |
| Cơ sở tính lãi | Actual/365 |
| Phương thức trả lãi | Trả cuối kỳ |
| Đáo hạn | Chuyển gốc và lãi vào tài khoản thanh toán liên kết |
| Tự động tái tục | Không |
| Rút trước hạn | Tất toán toàn bộ; lãi 0,1%/năm cho số ngày thực gửi |
| Phí mở tài khoản/mở tiền gửi | Không thu trong tình huống |
| Thấu chi | Không có |

Lãi cuối kỳ được tính theo số ngày thực tế và làm tròn đến đồng VND ở bước xác định số tiền phải trả. Ngân hàng có thể có quy tắc làm tròn và cách dự thu riêng; bài này dùng một quy tắc thống nhất để người học kiểm tra được số liệu.

## 3. Hồ sơ khách hàng (CIF)

### 3.1. Thông tin nhận diện giả lập

| Trường dữ liệu | Giá trị trong hồ sơ mẫu |
|---|---|
| Mã khách hàng (CIF) | CIF-DEP-0001 |
| Họ tên | Nguyễn An (dữ liệu giả lập) |
| Loại khách hàng | Cá nhân |
| Tình trạng cư trú | Cư trú tại Việt Nam |
| Giấy tờ định danh | CCCD, số hiển thị dạng che: 0790******** |
| Ngày sinh | 12/05/1990 |
| Địa chỉ liên hệ | Địa chỉ mẫu tại TP. Hồ Chí Minh |
| Điện thoại | Số mẫu đã che |
| Email | Địa chỉ mẫu |
| Nghề nghiệp | Nhân viên văn phòng |
| Nguồn tiền dự kiến | Thu nhập và khoản tiết kiệm cá nhân |
| Mức độ rủi ro khách hàng | Mức thông thường theo kết quả đánh giá nội bộ |
| Trạng thái KYC | Đã xác minh, còn hiệu lực |
| Trạng thái sàng lọc | Không có cảnh báo cần xử lý trong tình huống |

Đây là dữ liệu mẫu để minh họa cấu trúc hồ sơ. Hệ thống thực tế phải lưu dữ liệu nhận diện theo yêu cầu pháp luật, chính sách ngân hàng và phân quyền truy cập; bản sao hiển thị trong báo cáo cần che thông tin nhạy cảm.

### 3.2. Dữ liệu xác minh và chứng từ

Hồ sơ cần có các chứng từ hoặc kết quả xác minh tương ứng:

- Giấy tờ định danh hợp lệ và kết quả đối chiếu thông tin.
- Ảnh/chứng cứ nhận diện theo quy trình áp dụng cho kênh mở tài khoản.
- Thông tin địa chỉ, số điện thoại và email đã xác minh theo chính sách.
- Thông tin nghề nghiệp và nguồn tiền phù hợp với mục đích sử dụng sản phẩm.
- Kết quả kiểm tra trùng CIF để tránh tạo hồ sơ khách hàng thứ hai.
- Kết quả sàng lọc và đánh giá rủi ro theo quy trình ngân hàng.
- Điều khoản sử dụng tài khoản, biểu phí và xác nhận của khách hàng.
- Chữ ký mẫu, phương thức xác thực hoặc chấp thuận điện tử theo kênh.
- Chỉ thị mở tiền gửi, xác nhận lãi suất, kỳ hạn, ngày đáo hạn và tài khoản nhận gốc/lãi.

Không được coi việc nhập đủ trường dữ liệu là đã hoàn tất KYC. Hồ sơ chỉ đạt trạng thái được phép mở sản phẩm khi các bước xác minh bắt buộc đã có kết quả hợp lệ.

### 3.3. Liên kết hồ sơ

| Đối tượng | Mã giả lập | Quan hệ |
|---|---|---|
| Hồ sơ khách hàng | CIF-DEP-0001 | Hồ sơ chủ thể |
| Tài khoản thanh toán | DDA-0001 | Thuộc CIF-DEP-0001 |
| Hợp đồng tiền gửi kỳ hạn | TD-0001 | Thuộc CIF-DEP-0001 |
| Tài khoản nhận gốc/lãi | DDA-0001 | Tài khoản thanh toán do khách hàng chỉ định |
| Chứng từ mở tài khoản | DOC-DDA-0001 | Liên kết với CIF và DDA |
| Chỉ thị mở tiền gửi | DOC-TD-0001 | Liên kết với CIF và TD |

Mã CIF nhận diện khách hàng; mã tài khoản nhận diện một quan hệ tiền gửi thanh toán; mã hợp đồng/mã khoản tiền gửi nhận diện một khoản gửi cụ thể. Không dùng số tài khoản thanh toán làm mã định danh duy nhất của khách hàng.

## 4. Hồ sơ tài khoản thanh toán

Tài khoản thanh toán cần lưu đủ thông tin để vận hành và giải thích số dư:

| Nhóm thông tin | Trường dữ liệu |
|---|---|
| Định danh | Mã tài khoản, CIF chủ sở hữu, loại tài khoản, chi nhánh mở |
| Sản phẩm | Mã sản phẩm, đồng tiền, ngày mở, biểu phí, điều kiện sử dụng |
| Chủ thể | Chủ tài khoản, người được ủy quyền nếu có, quyền giao dịch |
| Kênh | Quầy, ngân hàng số, ATM/POS hoặc kênh được đăng ký |
| Xác thực | Chữ ký mẫu, phương thức xác thực, trạng thái đăng ký |
| Số dư | Số dư sổ cái, số dư khả dụng, tổng khoản giữ, số dư phong tỏa |
| Trạng thái | Chờ kích hoạt, hoạt động, hạn chế, phong tỏa, đóng |
| Kiểm soát | Ngày hiệu lực, lý do hạn chế, người phê duyệt và lịch sử thay đổi |

Trong tình huống, DDA-0001 được mở ở trạng thái hoạt động sau khi KYC hoàn tất và khách hàng chấp thuận điều khoản. Tài khoản không có hạn mức thấu chi. Mọi giao dịch chi phải kiểm tra số dư khả dụng và các hạn chế đang có hiệu lực.

## 5. Hồ sơ khoản tiền gửi có kỳ hạn

Khoản tiền gửi kỳ hạn là một sản phẩm/nghĩa vụ riêng, dù tiền được trích từ tài khoản thanh toán cùng CIF.

| Nhóm thông tin | Giá trị khoản TD-0001 |
|---|---|
| Mã khoản tiền gửi | TD-0001 |
| CIF | CIF-DEP-0001 |
| Tài khoản nguồn | DDA-0001 |
| Tài khoản nhận gốc/lãi | DDA-0001 |
| Số tiền gốc | 150.000.000 VND |
| Kỳ hạn | 180 ngày |
| Lãi suất | 5%/năm cố định |
| Cơ sở tính lãi | Actual/365 |
| Phương thức trả lãi | Cuối kỳ |
| Ngày bắt đầu | Ngày giao dịch được ghi nhận hiệu lực |
| Ngày đáo hạn | Ngày bắt đầu cộng 180 ngày theo lịch sản phẩm |
| Tái tục | Không tự động tái tục |
| Rút trước hạn | Tất toán toàn bộ, lãi 0,1%/năm cho số ngày thực gửi |
| Trạng thái ban đầu | Chờ ghi nhận tiền gửi |

Hồ sơ phải lưu phiên bản điều khoản áp dụng khi mở khoản gửi. Nếu lãi suất hoặc điều kiện sản phẩm thay đổi sau đó, không được ghi đè lịch sử khoản gửi đã xác nhận.

### 5.1. Trạng thái khoản tiền gửi

| Trạng thái | Ý nghĩa |
|---|---|
| Draft | Đang lập chỉ thị, chưa xác nhận |
| Pending verification | Đang kiểm tra hồ sơ/điều kiện |
| Pending funding | Đủ điều kiện mở nhưng chưa trích được tiền |
| Active | Gốc đã được ghi nhận, kỳ hạn bắt đầu có hiệu lực |
| Matured | Đã đến ngày đáo hạn nhưng chưa hoàn tất thanh toán gốc/lãi |
| Settled | Gốc/lãi đã được thanh toán theo chỉ thị |
| Early terminated | Tất toán trước hạn theo điều khoản |
| Frozen/blocked | Bị hạn chế theo căn cứ có thẩm quyền |
| Cancelled | Hủy trước khi khoản gửi có hiệu lực |

Không chuyển trạng thái sang Active chỉ vì khách hàng đã ký chỉ thị. Cần có kết quả trích tiền và ghi nhận khoản tiền gửi thành công.

## 6. Quy trình mở tài khoản và tạo khoản tiền gửi

### 6.1. Tiếp nhận và xác minh khách hàng

1. Tra cứu CIF hiện hữu theo thông tin định danh.
2. Nếu đã có CIF, xác minh và cập nhật thông tin theo quy trình; không tạo CIF mới chỉ vì khách hàng mở sản phẩm khác.
3. Nếu chưa có CIF, lập hồ sơ mới và thực hiện xác minh.
4. Kiểm tra giấy tờ, trạng thái KYC, thông tin liên hệ và kết quả sàng lọc.
5. Ghi nhận nguồn tiền/mục đích sử dụng phù hợp với chính sách.
6. Nếu có sai lệch hoặc cảnh báo, chuyển xử lý theo quy trình; chưa kích hoạt sản phẩm khi điều kiện bắt buộc chưa đạt.

### 6.2. Mở tài khoản thanh toán

1. Khách hàng chọn sản phẩm và đồng tiền VND.
2. Ngân hàng xác nhận chủ tài khoản, điều kiện sản phẩm, phí và kênh sử dụng.
3. Khách hàng chấp thuận điều khoản và phương thức xác thực.
4. Hệ thống tạo DDA-0001 liên kết với CIF-DEP-0001.
5. Tài khoản được kích hoạt khi các điều kiện bắt buộc hoàn tất.
6. Ngân hàng cung cấp thông tin tài khoản và xác nhận mở tài khoản.

Mở tài khoản không tự tạo số dư. Nếu chưa nộp tiền, số dư sổ cái và khả dụng bằng 0, trừ trường hợp sản phẩm có giao dịch ghi nhận ban đầu khác đã được phê duyệt.

### 6.3. Nộp tiền vào tài khoản

Khách hàng nộp 200.000.000 VND tiền mặt tại quầy. Giao dịch chỉ hoàn tất khi tiền được kiểm đếm/xác nhận theo quy trình và ghi nhận vào tài khoản khách hàng.

### 6.4. Lập chỉ thị mở tiền gửi

Khách hàng yêu cầu trích 150.000.000 VND từ DDA-0001 để mở TD-0001. Nhân viên/hệ thống kiểm tra:

- Tài khoản nguồn thuộc đúng CIF và đang hoạt động.
- Số dư khả dụng đủ 150 triệu và các phí nếu có.
- Không có phong tỏa hoặc hạn chế ngăn giao dịch.
- Khách hàng đủ điều kiện sản phẩm.
- Kỳ hạn, lãi suất, cách tính lãi, ngày đáo hạn và chỉ thị đáo hạn được xác nhận.
- Người lập/người duyệt có thẩm quyền theo ma trận áp dụng.
- Yêu cầu không phải bản gửi lại của một chỉ thị đã xử lý.

### 6.5. Ghi nhận khoản gửi

Khi trích tiền và tạo khoản gửi thành công:

- Số dư tiền gửi thanh toán giảm 150 triệu.
- Số dư tiền gửi có kỳ hạn tăng 150 triệu.
- Tổng nghĩa vụ tiền gửi của ngân hàng với khách hàng không đổi tại thời điểm chuyển nội bộ sản phẩm, trước lãi/phí.
- TD-0001 chuyển sang Active.
- Ngày bắt đầu, ngày đáo hạn, lãi suất và chỉ thị nhận tiền được khóa theo phiên bản đã xác nhận.

## 7. Bút toán và biến động số dư trên sổ ngân hàng

Tiền gửi khách hàng là nợ phải trả của ngân hàng. Tiền mặt tại quỹ là tài sản. Các bút toán dưới đây đứng trên sổ ngân hàng; không dùng góc nhìn kế toán của khách hàng để đảo chiều Nợ/Có.

### 7.1. Nộp tiền mặt 200 triệu vào tài khoản thanh toán

| Tài khoản | Nhóm | Nợ | Có |
|---|---|---:|---:|
| Tiền mặt tại quỹ | Tài sản | 200.000.000 | |
| Tiền gửi thanh toán khách hàng | Nợ phải trả | | 200.000.000 |

Tác động:

- Tài sản tiền mặt tăng 200 triệu.
- Nghĩa vụ tiền gửi thanh toán tăng 200 triệu.
- Số dư DDA-0001 tăng từ 0 lên 200 triệu.
- Nếu không có hold/phong tỏa, số dư khả dụng là 200 triệu.

### 7.2. Trích 150 triệu mở tiền gửi kỳ hạn

| Tài khoản | Nhóm | Nợ | Có |
|---|---|---:|---:|
| Tiền gửi thanh toán khách hàng | Nợ phải trả | 150.000.000 | |
| Tiền gửi có kỳ hạn khách hàng | Nợ phải trả | | 150.000.000 |

Tác động:

- Số dư DDA-0001 giảm từ 200 triệu xuống 50 triệu.
- Số dư gốc TD-0001 tăng lên 150 triệu.
- Tổng nghĩa vụ tiền gửi của ngân hàng vẫn là 200 triệu.
- Không ghi nhận thu nhập hoặc chi phí tại thời điểm chuyển tiền gửi thanh toán sang tiền gửi kỳ hạn.

### 7.3. Bảng biến động số dư sau khi mở khoản gửi

| Chỉ tiêu | Trước nộp tiền | Sau nộp 200 triệu | Sau mở TD 150 triệu |
|---|---:|---:|---:|
| Số dư DDA-0001 | 0 | 200.000.000 | 50.000.000 |
| Số dư khả dụng DDA-0001 | 0 | 200.000.000 | 50.000.000 |
| Gốc TD-0001 | 0 | 0 | 150.000.000 |
| Tổng tiền gửi khách hàng | 0 | 200.000.000 | 200.000.000 |

Giả định không có phí, hold, phong tỏa hoặc giao dịch khác. Số dư tiền gửi kỳ hạn không được cộng vào số dư khả dụng của tài khoản thanh toán.

## 8. Tính và ghi nhận lãi tiền gửi

### 8.1. Công thức lãi theo giả định của case

Với lãi suất cố định, lãi đơn, cơ sở Actual/365:

\[
Lãi = Gốc \times Lãi\ suất\ năm \times \frac{Số\ ngày\ thực\ gửi}{365}
\]

Thay số:

\[
150.000.000 \times 5\% \times \frac{180}{365}
= 3.698.630,14\ VND
\]

Lãi cuối kỳ làm tròn đến đồng là **3.698.630 VND**.

### 8.2. Dự thu lãi

Ngân hàng có thể ghi nhận chi phí lãi và lãi phải trả theo chu kỳ ngày/tháng tùy chính sách kế toán. Ví dụ, phần lãi phát sinh trong kỳ được ghi:

| Tài khoản | Nhóm | Nợ | Có |
|---|---|---:|---:|
| Chi phí lãi tiền gửi | Chi phí | Số lãi phát sinh | |
| Lãi tiền gửi phải trả | Nợ phải trả | | Số lãi phát sinh |

Tổng lãi phải trả tích lũy đến đáo hạn theo dữ kiện case là 3.698.630 VND. Không ghi Có thu nhập vì đây là chi phí lãi của ngân hàng.

Nếu batch dự thu được chạy lại sau timeout, ngân hàng phải tra cứu kỳ tính lãi và mã lần chạy để tránh ghi nhận cùng một ngày lãi hai lần.

### 8.3. Thanh toán khi đáo hạn

Đến ngày đáo hạn, theo chỉ thị không tái tục, ngân hàng chuyển gốc và lãi vào DDA-0001:

| Tài khoản | Nhóm | Nợ | Có |
|---|---|---:|---:|
| Tiền gửi có kỳ hạn khách hàng | Nợ phải trả | 150.000.000 | |
| Lãi tiền gửi phải trả | Nợ phải trả | 3.698.630 | |
| Tiền gửi thanh toán khách hàng | Nợ phải trả | | 153.698.630 |

Sau bút toán:

- TD-0001 có số dư gốc bằng 0 và chuyển sang Settled.
- DDA-0001 tăng thêm 153.698.630 VND.
- Nếu không có giao dịch khác, số dư DDA-0001 tăng từ 50.000.000 lên **203.698.630 VND**.
- Tổng nghĩa vụ tiền gửi của ngân hàng không đổi do chỉ chuyển từ tiền gửi kỳ hạn và lãi phải trả sang tiền gửi thanh toán.

### 8.4. Đối chiếu số dư tiền gửi

Sau khi mở TD-0001:

| Thành phần | Số dư Có |
|---|---:|
| Tiền gửi thanh toán DDA-0001 | 50.000.000 |
| Tiền gửi có kỳ hạn TD-0001 | 150.000.000 |
| **Tổng tiền gửi gốc** | **200.000.000** |

Khi cộng thêm lãi phải trả tích lũy tại ngày đáo hạn, nghĩa vụ lãi phải trả là 3.698.630 VND. Sổ chi tiết DDA, sổ chi tiết TD, sổ lãi phải trả và các tài khoản kiểm soát GL phải đối chiếu riêng theo đúng sản phẩm và đồng tiền.

## 9. Rút trước hạn và thay đổi chỉ thị

Theo giả định case, sản phẩm chỉ cho tất toán toàn bộ khoản gửi trước hạn; không cho rút một phần. Lãi suất rút trước hạn là 0,1%/năm cho số ngày thực gửi.

Ví dụ khách hàng tất toán sau 60 ngày:

\[
Lãi\ trước\ hạn = 150.000.000 \times 0,1\% \times \frac{60}{365}
= 24.657,53\ VND
\]

Lãi làm tròn là 24.658 VND. Số tiền khách hàng nhận là 150.024.658 VND nếu không có thuế/phí hoặc khoản khấu trừ khác theo chính sách áp dụng.

Nếu ngân hàng đã dự thu lãi theo lãi suất 5% trong 60 ngày, cần điều chỉnh phần chênh lệch về mức lãi rút trước hạn. Không được vừa giữ nguyên lãi dự thu theo 5% vừa trả thêm lãi 0,1%.

Theo cùng quy tắc Actual/365, lãi đã dự thu ở mức 5% cho 60 ngày là khoảng 1.232.877 VND. Chênh lệch cần giảm khỏi nghĩa vụ lãi phải trả là 1.208.219 VND:

| Tài khoản | Nợ | Có |
|---|---:|---:|
| Lãi tiền gửi phải trả | 1.208.219 | |
| Chi phí lãi tiền gửi | | 1.208.219 |

Sau điều chỉnh, lãi phải trả còn 24.658 VND, phù hợp với mức rút trước hạn. Quy tắc làm tròn thực tế phải theo chính sách kế toán của ngân hàng.

### 9.1. Bút toán tất toán trước hạn

Khi khoản lãi cuối cùng đã được xác định và nghĩa vụ lãi phải trả được cập nhật đúng 24.658 VND, bút toán thanh toán vào tài khoản thanh toán có thể là:

| Tài khoản | Nhóm | Nợ | Có |
|---|---|---:|---:|
| Tiền gửi có kỳ hạn khách hàng | Nợ phải trả | 150.000.000 | |
| Lãi tiền gửi phải trả | Nợ phải trả | 24.658 | |
| Tiền gửi thanh toán khách hàng | Nợ phải trả | | 150.024.658 |

Nếu đã dự thu lãi cao hơn mức được hưởng, phải đảo/điều chỉnh chi phí lãi và lãi phải trả trước hoặc đồng thời theo quy trình. Các bút toán điều chỉnh cần liên kết TD-0001 và hồ sơ phê duyệt.

### 9.2. Thay đổi tài khoản nhận gốc/lãi

Nếu khách hàng muốn thay tài khoản nhận tiền đáo hạn:

- Xác minh chủ sở hữu và quyền thay đổi chỉ thị.
- Kiểm tra tài khoản đích đang hoạt động, cùng đồng tiền và đủ điều kiện nhận.
- Lưu chỉ thị mới, thời điểm hiệu lực và người xác nhận.
- Nếu thay đổi thuộc trường trọng yếu theo chính sách, yêu cầu phê duyệt lại.
- Không sửa lịch sử chỉ thị cũ; giữ phiên bản trước và phiên bản mới.

Nếu lệnh đáo hạn đã được tạo hoặc thanh toán, yêu cầu thay đổi phải được xử lý theo trạng thái hiện tại; không âm thầm đổi tài khoản đích sau khi tiền đã được gửi.

## 10. Lệnh chuyển tiền từ tài khoản thanh toán và phân biệt retry

Sau khi mở TD-0001, tài khoản thanh toán còn 50 triệu VND. Khách hàng sử dụng DDA-0001 để chuyển tiền. Đây là phần kiểm tra quan trọng vì tiền đã gửi kỳ hạn không được tính vào số dư khả dụng của DDA.

### 10.1. Một lệnh được gửi lại do timeout

Khách hàng lập lệnh T-001 chuyển 20 triệu VND. Ngân hàng chấp nhận và ghi Nợ tài khoản DDA-0001, nhưng ứng dụng timeout trước khi hiển thị kết quả. Khách hàng bấm gửi lại với cùng mã yêu cầu gốc/idempotency key.

Ngân hàng phải:

- Tra cứu mã yêu cầu gốc T-001.
- Trả về trạng thái hiện tại của T-001.
- Không ghi Nợ thêm 20 triệu.
- Không tạo thêm hold, phí hoặc thông điệp thanh toán có tác động tài chính mới.
- Tiếp tục đối soát clearing nếu chưa có kết quả cuối.

Sau lần ghi Nợ duy nhất, số dư DDA-0001 từ 50 triệu còn 30 triệu, trước phí và giao dịch khác.

### 10.2. Hai lệnh hợp lệ độc lập

Sau đó khách hàng chủ động lập lệnh T-002 chuyển thêm 20 triệu VND với mã yêu cầu mới và xác nhận riêng. T-002 là một chỉ thị độc lập, dù số tiền có thể bằng T-001.

Nếu T-002 hợp lệ và số dư/hạn mức đủ:

| Sự kiện | Số tiền ghi Nợ | Số dư DDA-0001 |
|---|---:|---:|
| Sau mở tiền gửi kỳ hạn | 0 | 50.000.000 |
| T-001 được ghi Nợ | 20.000.000 | 30.000.000 |
| Retry T-001 cùng mã | 0 | 30.000.000 |
| T-002 được ghi Nợ | 20.000.000 | 10.000.000 |

Hai lệnh riêng tạo hai tác động tài chính. Retry của T-001 không tạo tác động thứ hai. Không gộp T-001 và T-002 chỉ vì cùng tài khoản nguồn hoặc số tiền giống nhau.

### 10.3. Bút toán chuyển tiền

Giả sử T-001 là chuyển liên ngân hàng và ngân hàng đã ghi Nợ khách hàng, đồng thời ghi nhận khoản phải trả thanh toán:

| Tài khoản | Nợ | Có |
|---|---:|---:|
| Tiền gửi thanh toán khách hàng | 20.000.000 | |
| Phải trả thanh toán liên ngân hàng | | 20.000.000 |

Khi clearing quyết toán:

| Tài khoản | Nợ | Có |
|---|---:|---:|
| Phải trả thanh toán liên ngân hàng | 20.000.000 | |
| Tiền gửi/dự trữ tại ngân hàng trung ương | | 20.000.000 |

Retry cùng T-001 không tạo thêm hai bút toán trên. T-002 có mã riêng và có bộ bút toán riêng nếu được chấp nhận.

## 11. Ngoại lệ cần xử lý

| Ngoại lệ | Tác động/rủi ro | Cách xử lý nghiệp vụ |
|---|---|---|
| KYC chưa hoàn tất | Mở sản phẩm sai điều kiện | Giữ hồ sơ ở trạng thái chờ xác minh; không kích hoạt tài khoản/tiền gửi |
| CIF trùng | Tạo hồ sơ khách hàng phân mảnh | Tra cứu và xử lý hợp nhất/cập nhật theo thẩm quyền |
| Thông tin giấy tờ không khớp | Nhầm chủ thể hoặc sai hồ sơ | Dừng mở, yêu cầu xác minh lại; lưu kết quả kiểm tra |
| Tài khoản thanh toán chưa hoạt động | Không thể trích tiền gửi | Chỉ cho phép mở khoản gửi khi tài khoản nguồn đủ điều kiện |
| Số dư khả dụng dưới 150 triệu | Không đủ tiền mở TD | Từ chối hoặc chờ nộp thêm; không ghi giảm DDA và không tạo TD Active |
| Có hold/phong tỏa | Số dư sổ cái có thể đủ nhưng khả dụng không đủ | Tính số dư khả dụng sau hạn chế; không dùng tiền đang bị giữ |
| Hai yêu cầu mở TD đồng thời | Có nguy cơ cùng sử dụng một số dư | Kiểm tra số dư và tạo khoản giữ/trích tiền theo một quyết định nhất quán |
| Timeout sau khi trích tiền | Có thể tạo khoản gửi trùng khi khách hàng gửi lại | Tra cứu mã yêu cầu gốc, bút toán DDA và TD trước retry |
| Lãi suất thay đổi sau khi mở | Có nguy cơ áp dụng sai điều khoản | Dùng phiên bản điều khoản đã xác nhận cho TD-0001 |
| Ngày đáo hạn là ngày nghỉ | Chuyển tiền sai ngày hoặc tính lãi sai | Áp dụng lịch sản phẩm và quy tắc ngày làm việc đã công bố |
| Khách hàng rút trước hạn | Tính sai lãi được hưởng | Tất toán theo lãi suất rút trước hạn và điều chỉnh dự thu |
| Đổi tài khoản nhận gốc/lãi | Chuyển tiền sai tài khoản hoặc sai quyền | Xác minh quyền, tài khoản đích và phiên bản chỉ thị |
| Lệnh T-001 timeout sau ghi Nợ | Ghi Nợ hai lần nếu retry tạo lệnh mới | Tra cứu cùng mã gốc; giữ trạng thái pending/unknown nếu chưa rõ |
| T-001 và T-002 là hai chỉ thị riêng | Gộp nhầm giao dịch hợp lệ | Ghi nhận hai mã và kiểm tra số dư/hạn mức cho từng lệnh |
| Batch dự thu lãi chạy lại | Ghi chi phí lãi hai lần | Đối chiếu kỳ tính lãi và mã batch; chỉ ghi nhận phần chưa hạch toán |
| Số dư TD và GL lệch | Sai báo cáo nghĩa vụ tiền gửi | Đối chiếu sổ chi tiết TD, DDA, lãi phải trả và tài khoản kiểm soát GL |

## 12. Tình huống tải cao và tính đúng số dư

Giờ cao điểm có thể phát sinh đồng thời yêu cầu nộp tiền, mở tiền gửi, chuyển tiền và truy vấn số dư. Ngân hàng phải giữ đúng thứ tự tác động lên tài khoản.

### 12.1. Hai yêu cầu cạnh tranh cùng số dư

Giả sử DDA có 200 triệu VND khả dụng. Gần như đồng thời:

- Yêu cầu A mở tiền gửi kỳ hạn 150 triệu.
- Yêu cầu B chuyển liên ngân hàng 60 triệu.

Tổng nhu cầu là 210 triệu, lớn hơn số dư khả dụng 200 triệu. Ngân hàng không được để cả hai yêu cầu cùng đọc số dư cũ rồi cùng chấp nhận.

Nếu A được chấp nhận trước và ngân hàng đã giữ/trích 150 triệu:

- Số dư khả dụng còn 50 triệu.
- B chuyển 60 triệu phải bị từ chối hoặc chờ bổ sung tiền theo chính sách.

Nếu B được chấp nhận trước và giữ/trích 60 triệu:

- Số dư khả dụng còn 140 triệu.
- A mở tiền gửi 150 triệu không đủ điều kiện và phải bị từ chối/chờ bổ sung.

Thứ tự có thể khác theo thời điểm và cơ chế ưu tiên, nhưng tổng số tiền được chấp nhận không được vượt số dư và hạn mức hợp lệ.

### 12.2. Độ trễ và trạng thái khách hàng

Ngân hàng cần đo riêng:

- Thời gian tiếp nhận yêu cầu mở tài khoản.
- Thời gian hoàn tất xác minh và quyết định kích hoạt.
- Thời gian kiểm tra số dư, giữ tiền và tạo khoản tiền gửi.
- Thời gian ghi sổ DDA và TD.
- Thời gian tính lãi/dự thu.
- Thời gian trả trạng thái cuối hoặc trạng thái pending.

Có thể đặt mục tiêu p95/p99 nội bộ cho từng giai đoạn, nhưng phải phân biệt mục tiêu của ngân hàng với thời gian phụ thuộc đối tác. Phản hồi “đã tiếp nhận yêu cầu mở tiền gửi” không có nghĩa khoản tiền gửi đã Active.

### 12.3. Kiểm soát tải cao

- Kiểm tra số dư khả dụng tại thời điểm chấp nhận và gắn với hold/trích tiền nguyên tử.
- Cập nhật DDA và TD nhất quán; không để một chân ghi sổ thành công nhưng trạng thái khoản gửi hiển thị Active khi chân còn lại thất bại.
- Cùng mã yêu cầu mở TD chỉ tạo một khoản tiền gửi và một lần trích tiền.
- Hai chỉ thị mở khoản gửi riêng phải được kiểm tra độc lập nhưng không được dùng trùng số dư.
- Batch dự thu lãi không được ghi trùng khi retry.
- Giao dịch timeout sau ghi Nợ phải được tra cứu theo mã gốc trước khi thử lại.
- Theo dõi p95/p99 cho tiếp nhận, chấp nhận, ghi sổ và cập nhật trạng thái; báo cáo pending quá SLA.
- Đối soát DDA, TD, lãi phải trả và GL theo đồng tiền, sản phẩm, ngày hạch toán.

## 13. Đề bài thực hành

Sử dụng dữ liệu giả lập trong case:

- CIF-DEP-0001 đã hoàn tất KYC và được phép mở tài khoản.
- DDA-0001 được mở bằng VND, không có thấu chi.
- Khách hàng nộp 200.000.000 VND.
- Khách hàng mở TD-0001 với gốc 150.000.000 VND, kỳ hạn 180 ngày, lãi suất 5%/năm, Actual/365, trả lãi cuối kỳ.
- Gốc và lãi khi đáo hạn chuyển vào DDA-0001; không tái tục tự động.
- Phí bằng 0 trong tình huống.

Hãy tự giải các yêu cầu:

1. Liệt kê dữ liệu và chứng từ tối thiểu cần có trong CIF, DDA-0001 và TD-0001.
2. Xác định điều kiện cần đạt trước khi tài khoản thanh toán và khoản tiền gửi được kích hoạt.
3. Lập bút toán ngân hàng khi nộp 200 triệu và khi trích 150 triệu mở TD.
4. Tính số dư DDA, số dư khả dụng và gốc TD sau khi mở khoản gửi.
5. Tính lãi cuối kỳ cho 180 ngày và lập bút toán thanh toán gốc/lãi khi đáo hạn.
6. Tính số tiền nhận nếu khách hàng tất toán sau 60 ngày theo lãi suất rút trước hạn 0,1%/năm.
7. Phân tích cách xử lý nếu yêu cầu mở TD timeout sau khi DDA đã ghi Nợ nhưng ứng dụng chưa nhận kết quả.
8. Phân biệt retry T-001 cùng mã với chỉ thị T-002 mới; tính số dư DDA sau hai lệnh riêng 20 triệu nếu cả hai hợp lệ.
9. Xử lý tình huống đồng thời mở TD 150 triệu và chuyển 60 triệu trên số dư khả dụng 200 triệu.
10. Nêu dữ liệu cần đối soát nếu số dư chi tiết TD, DDA và GL không khớp cuối ngày.

## 14. Lời giải và kiểm tra số liệu tham khảo

### 14.1. Số dư sau khi mở sản phẩm

- Sau nộp tiền: DDA-0001 = 200.000.000 VND.
- Sau trích mở TD: DDA-0001 = 50.000.000 VND.
- Gốc TD-0001 = 150.000.000 VND.
- Tổng tiền gửi gốc của khách hàng tại ngân hàng = 200.000.000 VND.

### 14.2. Lãi đáo hạn

\[
150.000.000 \times 5\% \times \frac{180}{365}
= 3.698.630,14
\]

Lãi làm tròn: 3.698.630 VND.

Tiền chuyển vào DDA khi đáo hạn:

\[
150.000.000 + 3.698.630 = 153.698.630\ VND
\]

Số dư DDA sau đáo hạn nếu không có giao dịch khác:

\[
50.000.000 + 153.698.630 = 203.698.630\ VND
\]

### 14.3. Rút trước hạn sau 60 ngày

\[
150.000.000 \times 0,1\% \times \frac{60}{365}
= 24.657,53\ VND
\]

Lãi làm tròn: 24.658 VND. Tổng gốc/lãi nhận: 150.024.658 VND trước thuế/phí/khấu trừ khác nếu có.

### 14.4. Hai lệnh chuyển tiền

Sau mở TD, DDA còn 50 triệu. T-001 ghi Nợ 20 triệu một lần, retry cùng mã không ghi Nợ thêm; T-002 là chỉ thị riêng ghi Nợ thêm 20 triệu. Số dư DDA còn 10 triệu trước phí.

### 14.5. Hai yêu cầu cạnh tranh

Với 200 triệu khả dụng, yêu cầu mở TD 150 triệu và chuyển 60 triệu không thể cùng được chấp nhận vì tổng 210 triệu. Nếu mở TD được giữ trước, chuyển 60 triệu không đủ số dư; nếu chuyển 60 triệu được giữ trước, mở TD 150 triệu không đủ số dư. Không được tạo hai khoản giữ dựa trên cùng một số dư cũ.

## 15. Tiêu chí nghiệm thu nghiệp vụ

Chức năng lập hồ sơ khách hàng có tài khoản thanh toán và khoản gửi kỳ hạn được nghiệm thu khi đáp ứng:

1. **CIF duy nhất:** tra cứu khách hàng hiện hữu trước khi tạo hồ sơ mới; không tạo CIF trùng.
2. **KYC hợp lệ:** trạng thái xác minh, giấy tờ, thông tin liên hệ và sàng lọc đạt yêu cầu trước khi kích hoạt sản phẩm.
3. **Hồ sơ có chứng từ:** mọi dữ liệu nhận diện, chấp thuận và xác minh có nguồn và thời điểm.
4. **Liên kết đúng:** DDA-0001 và TD-0001 cùng liên kết CIF-DEP-0001; tài khoản nhận gốc/lãi đúng chỉ thị.
5. **Tách sản phẩm:** tài khoản thanh toán và khoản tiền gửi kỳ hạn có mã, trạng thái, số dư và điều kiện riêng.
6. **Điều khoản được lưu:** gốc, kỳ hạn, lãi suất, cơ sở tính lãi, cách trả lãi, ngày đáo hạn và rút trước hạn được lưu theo phiên bản.
7. **Không kích hoạt sớm:** TD chỉ Active sau khi trích tiền và ghi nhận gốc thành công.
8. **Kiểm tra số dư:** chỉ mở khoản gửi khi số dư khả dụng đủ số tiền và phí theo quy tắc.
9. **Nộp tiền đúng:** tiền mặt tăng tài sản ngân hàng và tăng nợ phải trả tiền gửi khách hàng.
10. **Trích tiền đúng:** giảm DDA và tăng tiền gửi có kỳ hạn; không ghi nhận thu nhập/chi phí tại thời điểm chuyển sản phẩm.
11. **Số dư chính xác:** sau nộp và mở TD, DDA là 50 triệu, TD là 150 triệu, tổng tiền gửi gốc là 200 triệu.
12. **Tách booked/available:** hold/phong tỏa làm giảm khả dụng theo quy tắc nhưng không tự động thay đổi số dư sổ cái.
13. **Tính lãi đúng:** sử dụng lãi suất, số ngày, cơ sở Actual/365 và quy tắc làm tròn đã xác nhận.
14. **Dự thu không trùng:** cùng ngày/kỳ tính lãi không bị ghi nhận hai lần khi batch retry.
15. **Đáo hạn đúng:** gốc và lãi được chuyển vào tài khoản nhận theo chỉ thị; TD chuyển Settled và không tái tục ngoài ý muốn.
16. **Rút trước hạn:** áp dụng lãi suất 0,1%/năm cho số ngày thực gửi theo giả định; điều chỉnh phần lãi đã dự thu cao hơn.
17. **Thay đổi chỉ thị:** thay đổi tài khoản nhận gốc/lãi có xác minh, phiên bản và phê duyệt phù hợp.
18. **Retry an toàn:** cùng mã yêu cầu mở TD hoặc chuyển tiền chỉ có một tác động tài chính.
19. **Hai lệnh độc lập:** hai chỉ thị riêng có mã riêng được ghi nhận riêng nếu số dư/hạn mức đủ.
20. **Tải cao:** các yêu cầu cạnh tranh cùng số dư được kiểm tra nhất quán; tổng hold/trích tiền không vượt số dư khả dụng.
21. **Timeout:** tra cứu mã gốc, DDA, TD, GL và trạng thái thanh toán trước khi gửi lại.
22. **Đối soát:** sổ chi tiết DDA, TD, lãi phải trả và GL khớp theo đồng tiền, sản phẩm và ngày hạch toán.
23. **Thông báo:** khách hàng phân biệt đã tiếp nhận, đang kiểm tra, đã mở khoản gửi, đang hoạt động, đáo hạn, tất toán và pending.
24. **Kiểm toán:** lưu người lập/duyệt, thời điểm, chứng từ, mã giao dịch, bút toán và lịch sử thay đổi.

## 16. Kết luận

Hồ sơ tiền gửi cần nối được khách hàng, tài khoản thanh toán, khoản gửi kỳ hạn, chứng từ và bút toán. CIF là hồ sơ chủ thể; DDA là nghĩa vụ tiền gửi không kỳ hạn; TD là nghĩa vụ tiền gửi có kỳ hạn với gốc, lãi suất, kỳ hạn và chỉ thị đáo hạn riêng.

Trong case này, khách hàng nộp 200 triệu VND, chuyển 150 triệu sang tiền gửi kỳ hạn và còn 50 triệu trong tài khoản thanh toán. Lãi 180 ngày theo Actual/365 ở mức 5%/năm là 3.698.630 VND sau làm tròn. Khi đáo hạn, gốc/lãi 153.698.630 VND được chuyển vào DDA nếu không có giao dịch khác.

Khi phát sinh giao dịch đồng thời hoặc timeout, ngân hàng phải giữ đúng số dư và hạn mức, kiểm tra mã yêu cầu gốc trước retry, và đối soát DDA, TD, lãi phải trả với GL. Một chỉ thị gửi lại chỉ tạo một tác động tài chính; hai chỉ thị hợp lệ riêng phải được xử lý riêng nếu đủ điều kiện.
