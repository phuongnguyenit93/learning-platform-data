# Kiểm tra điều kiện giải chấp khi còn khoản vay khác được bảo đảm

Giải chấp một tài sản không tự động được chấp thuận chỉ vì một khoản vay trong gói tín dụng đã được tất toán. Nếu tài sản đang bảo đảm đồng thời cho nhiều khoản vay hoặc nghĩa vụ theo một thỏa thuận bảo đảm chung, ngân hàng phải kiểm tra toàn bộ nghĩa vụ còn được bảo đảm sau khi giải chấp. Việc kiểm tra phải bao gồm dư nợ gốc, lãi đã phát sinh, phí, nghĩa vụ dự phòng và hạn mức cam kết chưa giải ngân nếu hợp đồng/chính sách tính các khoản này vào phạm vi bảo đảm.

Case study này mô tả Công ty Đại Phát có hai khoản vay cùng được bảo đảm bằng một bất động sản và một dây chuyền máy móc. Đại Phát tất toán khoản vay LN-01 và đề nghị giải chấp bất động sản RE-01 để chuyển nhượng. Khoản vay LN-02 vẫn còn dư nợ và còn hạn mức cam kết chưa giải ngân. Khi chỉ còn máy móc EQ-02, giá trị tài sản đủ điều kiện ban đầu không đáp ứng tỷ lệ bảo đảm tối thiểu. Sau khi khách hàng hủy không thể đảo ngược phần hạn mức cam kết chưa giải ngân và ngân hàng hoàn tất sửa đổi hợp đồng, giá trị tài sản còn lại mới đáp ứng điều kiện giải chấp.

Hồ sơ còn có hai khoản thanh toán 1,521 tỷ đồng từ cùng tài khoản nguồn đến cùng tài khoản thu nợ, cùng số tiền nhưng là hai chỉ thị độc lập có mã và xác thực riêng. Chỉ thị thứ nhất bị timeout và được gửi lại cùng mã gốc. Đây là retry của một khoản thanh toán; chỉ thị thứ hai là một khoản thanh toán hợp lệ khác. Ngân hàng phải ghi nhận đúng hai khoản, không ghi nhận ba khoản và cũng không gộp hai khoản độc lập thành một.

Số tiền, tên khách hàng, hợp đồng, tài sản, tỷ lệ haircut, ngưỡng bảo đảm, phí và thời gian trong bài là giả định học tập. Điều kiện pháp lý và nghiệp vụ thực tế phải theo hợp đồng tín dụng, hợp đồng bảo đảm, quy định đăng ký giao dịch bảo đảm, chính sách tín dụng và thẩm quyền phê duyệt của ngân hàng.

## 1. Mục tiêu và phạm vi hồ sơ

Hồ sơ cần chứng minh được khoản vay nào đã tất toán và khoản vay nào còn nghĩa vụ; tài sản nào đang bảo đảm cho khoản vay nào; giá trị tài sản được chấp nhận sau haircut; tổng nghĩa vụ còn được bảo đảm sau khi giải chấp; tỷ lệ bảo đảm tối thiểu có được đáp ứng; hạn mức cam kết chưa giải ngân có nằm trong phạm vi nghĩa vụ được bảo đảm hay không; việc hủy hạn mức đã có hiệu lực chưa; tài sản còn lại có quyền ưu tiên, bảo hiểm và tình trạng pháp lý phù hợp không; người lập, người thẩm định, người phê duyệt và người thực hiện có đúng thẩm quyền không; hồ sơ đăng ký thay đổi/xóa đăng ký đã hoàn tất chưa; khoản thanh toán tất toán có được ghi nhận đúng một lần và phân bổ đúng khoản vay không.

Case bao gồm hai khoản vay doanh nghiệp, một gói tài sản bảo đảm dùng chung, yêu cầu tất toán LN-01, yêu cầu giải chấp RE-01, khoản vay LN-02 còn dư nợ và hạn mức cam kết, hai khoản thanh toán độc lập cùng số tiền, một lần retry, kiểm tra giá trị tài sản sau haircut, điều chỉnh hạn mức, phê duyệt giải chấp, đăng ký thay đổi bảo đảm, bút toán thu nợ và tiêu chí nghiệm thu.

Không giả định việc ngân hàng đã nhận đủ tiền đồng nghĩa tài sản đã tự động được giải chấp. Việc tất toán nghĩa vụ tín dụng, chấp thuận giải chấp và hoàn tất thủ tục xóa/điều chỉnh đăng ký bảo đảm là các sự kiện khác nhau.

## 2. Hồ sơ khách hàng và tài khoản

| Thuộc tính | Dữ liệu hồ sơ |
|---|---|
| Tên pháp lý | Công ty CP Đại Phát |
| Mã khách hàng | CUS-DP-210 |
| Loại khách hàng | Doanh nghiệp |
| Ngành nghề | Sản xuất bao bì và vật liệu đóng gói |
| Người đại diện | Trần Thị H |
| Người lập giao dịch | Nguyễn Văn M, kế toán trưởng |
| Trạng thái KYC | Đã hoàn tất theo giả định |
| Tài khoản tiền gửi thanh toán | 100-210-001 |
| Đồng tiền | VND |
| Ngân hàng cấp tín dụng | Bank A |

Nguyễn Văn M được lập lệnh thanh toán trong phạm vi quyền doanh nghiệp đăng ký. Trần Thị H là người có quyền duyệt thanh toán và ký yêu cầu giải chấp theo hồ sơ pháp lý. Việc lập lệnh, xác thực thanh toán, ký phụ lục hủy cam kết và ký văn bản giải chấp là các quyền riêng; không mặc định một quyền thay thế các quyền còn lại.

Tài khoản 100-210-001 tại Bank A có số dư đầu ngày 30/06/2027:

| Chỉ tiêu | Số tiền |
|---|---:|
| Số dư sổ cái | 5.000.000.000 VND |
| Khoản giữ từ giao dịch khác còn hiệu lực | 200.000.000 VND |
| Số dư khả dụng ban đầu | 4.800.000.000 VND |

Khoản giữ 200 triệu có Hold ID riêng và không liên quan đến việc trả nợ LN-01. Không được giải phóng khoản này khi xử lý hai khoản thanh toán tất toán.

## 3. Hồ sơ hai khoản vay

### 3.1. Khoản vay LN-01

| Thuộc tính | Dữ liệu |
|---|---|
| Mã khoản vay | LN-01 |
| Sản phẩm | Vay trung hạn bổ sung vốn lưu động |
| Số tiền giải ngân ban đầu | 3.000.000.000 VND |
| Dư nợ gốc tại ngày 30/06/2027 trước tất toán | 3.000.000.000 VND |
| Lãi đã phát sinh chưa thanh toán | 36.000.000 VND |
| Phí tất toán trước hạn | 6.000.000 VND |
| Nghĩa vụ khác | Không còn theo giả định của case |
| Hạn mức chưa giải ngân | 0 VND |
| Tình trạng | Đang hoạt động, khách hàng đề nghị tất toán toàn bộ |

Số tiền tất toán được Bank A xác nhận có hiệu lực đến hết ngày 30/06/2027:

\[
Payoff_{LN01}=3.000.000.000+36.000.000+6.000.000=3.042.000.000\ VND
\]

### 3.2. Khoản vay LN-02

| Thuộc tính | Dữ liệu |
|---|---|
| Mã khoản vay | LN-02 |
| Sản phẩm | Vay trung hạn đầu tư dây chuyền sản xuất |
| Hạn mức tín dụng đã ký | 3.000.000.000 VND |
| Dư nợ gốc đã giải ngân | 2.400.000.000 VND |
| Hạn mức cam kết chưa giải ngân | 600.000.000 VND |
| Lãi đã phát sinh chưa thanh toán | 45.000.000 VND |
| Phí và nghĩa vụ đến hạn khác | 5.000.000 VND |
| Tình trạng trả nợ | Trong hạn theo giả định |
| Tình trạng hạn mức | Còn 600 triệu có thể được giải ngân theo điều kiện hợp đồng |

Theo giả định chính sách tín dụng của case, hạn mức cam kết chưa giải ngân vẫn được tính vào nghĩa vụ có bảo đảm nếu ngân hàng còn cam kết cấp vốn và khách hàng vẫn có quyền yêu cầu giải ngân khi đáp ứng điều kiện. Vì vậy, không được chỉ lấy dư nợ gốc 2,4 tỷ để tính tỷ lệ bảo đảm.

### 3.3. Tổng nghĩa vụ được bảo đảm

Trước khi tất toán LN-01:

| Khoản mục | Số tiền |
|---|---:|
| Gốc LN-01 | 3.000.000.000 |
| Lãi và phí tất toán LN-01 | 42.000.000 |
| Gốc LN-02 | 2.400.000.000 |
| Lãi LN-02 | 45.000.000 |
| Phí LN-02 | 5.000.000 |
| Cam kết chưa giải ngân LN-02 | 600.000.000 |
| **Tổng nghĩa vụ tham chiếu** | **6.092.000.000** |

Sau khi LN-01 được tất toán đầy đủ, nghĩa vụ còn lại liên quan LN-02:

\[
Exposure_{LN02}=2.400.000.000+45.000.000+5.000.000+600.000.000=3.050.000.000\ VND
\]

## 4. Hồ sơ tài sản bảo đảm

### 4.1. Danh mục tài sản

Hai tài sản RE-01 và EQ-02 cùng nằm trong gói bảo đảm cho LN-01 và LN-02 theo hợp đồng bảo đảm chung. Phạm vi bảo đảm bao gồm nghĩa vụ hiện tại và nghĩa vụ cam kết được mô tả trong hợp đồng.

| Mã tài sản | Loại tài sản | Giá trị thị trường | Haircut | Giá trị đủ điều kiện |
|---|---|---:|---:|---:|
| RE-01 | Quyền sử dụng đất và nhà xưởng | 9.000.000.000 | 20% | 7.200.000.000 |
| EQ-02 | Dây chuyền máy móc đóng gói | 4.000.000.000 | 20% | 3.200.000.000 |
| **Tổng** | | **13.000.000.000** | | **10.400.000.000** |

Giá trị đủ điều kiện được tính:

\[
EligibleValue=MarketValue\times(1-Haircut)
\]

### 4.2. Hồ sơ pháp lý RE-01

| Thuộc tính | Dữ liệu |
|---|---|
| Chủ sở hữu/bên có quyền | Công ty CP Đại Phát |
| Mã tài sản | RE-01 |
| Mô tả | Thửa đất và nhà xưởng tại Khu công nghiệp P |
| Giá trị định giá gần nhất | 9 tỷ VND |
| Ngày định giá | 15/06/2027 |
| Haircut theo chính sách | 20% |
| Giá trị đủ điều kiện | 7,2 tỷ VND |
| Đăng ký bảo đảm | Đã đăng ký tại cơ quan có thẩm quyền theo giả định |
| Thứ tự ưu tiên | Bank A có quyền ưu tiên thứ nhất theo hồ sơ case |
| Tình trạng pháp lý | Không có tranh chấp/phong tỏa theo hồ sơ cập nhật |
| Yêu cầu | Khách hàng đề nghị giải chấp toàn bộ RE-01 |

### 4.3. Hồ sơ pháp lý EQ-02

| Thuộc tính | Dữ liệu |
|---|---|
| Chủ sở hữu | Công ty CP Đại Phát |
| Mã tài sản | EQ-02 |
| Mô tả | Dây chuyền máy đóng gói số 01, có danh sách máy và số serial |
| Giá trị định giá gần nhất | 4 tỷ VND |
| Ngày định giá | 15/06/2027 |
| Haircut theo chính sách | 20% |
| Giá trị đủ điều kiện | 3,2 tỷ VND |
| Đăng ký bảo đảm | Đã đăng ký theo hồ sơ case |
| Thứ tự ưu tiên | Bank A có quyền ưu tiên thứ nhất |
| Bảo hiểm | Còn hiệu lực đến 31/12/2027 |
| Tình trạng | Máy móc còn tại địa điểm đã kiểm tra; chưa phát hiện dịch chuyển trái phép |

### 4.4. Phạm vi bảo đảm chung

Hợp đồng bảo đảm quy định RE-01 và EQ-02 cùng bảo đảm cho các nghĩa vụ của LN-01 và LN-02. Việc LN-01 được tất toán chỉ làm giảm nghĩa vụ của LN-01 về 0; không tự động chấm dứt quyền bảo đảm trên RE-01 vì LN-02 vẫn còn nghĩa vụ.

Ngân hàng phải kiểm tra điều khoản giải chấp từng tài sản, điều khoản bảo đảm chéo, phạm vi nghĩa vụ được bảo đảm và quyền ưu tiên sau khi thay đổi danh mục. Không suy ra tài sản nào chỉ bảo đảm riêng khoản vay có giá trị lớn nhất hoặc khoản vay được giải ngân trước.

## 5. Yêu cầu của khách hàng

Ngày 30/06/2027, Đại Phát gửi hồ sơ:

1. Đề nghị tất toán toàn bộ khoản vay LN-01.
2. Đề nghị giải chấp RE-01 để thực hiện giao dịch chuyển nhượng nhà xưởng.
3. Cam kết tiếp tục thực hiện LN-02 theo lịch trả nợ.
4. Đề nghị giữ nguyên tài sản EQ-02 làm tài sản bảo đảm cho LN-02.
5. Sau khi được ngân hàng thông báo thiếu tỷ lệ bảo đảm, Đại Phát đề nghị hủy vĩnh viễn phần hạn mức cam kết chưa giải ngân 600 triệu của LN-02.

Đề nghị hủy hạn mức phải được người đại diện có thẩm quyền ký, được Bank A chấp thuận và có hiệu lực theo phụ lục sửa đổi hợp đồng. Một email đề nghị hoặc thao tác giảm hạn mức trên màn hình chưa đủ để xác nhận nghĩa vụ cam kết đã chấm dứt.

## 6. Hồ sơ thanh toán tất toán LN-01

### 6.1. Số tiền và cách thanh toán

Bank A phát hành thông báo tất toán LN-01 có hiệu lực đến hết ngày 30/06/2027:

| Khoản mục | Số tiền |
|---|---:|
| Gốc LN-01 | 3.000.000.000 |
| Lãi phát sinh | 36.000.000 |
| Phí tất toán trước hạn | 6.000.000 |
| **Tổng phải thanh toán** | **3.042.000.000** |

Đại Phát yêu cầu thanh toán thành hai khoản bằng nhau từ tài khoản 100-210-001 vào tài khoản thu nợ LN-01:

| Trường | PAY-901 | PAY-902 |
|---|---|---|
| Instruction ID | INS-P901 | INS-P902 |
| Request key | KEY-P901 | KEY-P902 |
| Số tiền | 1.521.000.000 | 1.521.000.000 |
| Tài khoản nguồn | 100-210-001 | 100-210-001 |
| Tài khoản nhận/thu nợ | REPAY-LN01 | REPAY-LN01 |
| Người duyệt | Trần Thị H | Trần Thị H |
| Bằng chứng xác thực | AUTH-P901 | AUTH-P902 |
| Tính chất | Chỉ thị độc lập thứ nhất | Chỉ thị độc lập thứ hai |

Hai khoản thanh toán có cùng tài khoản nguồn, tài khoản nhận và số tiền, nhưng có hai chỉ thị, hai request key và hai sự kiện xác thực riêng. Tổng hai khoản đúng bằng số tiền tất toán.

### 6.2. Lịch sử retry của PAY-901

| Lần gửi | Request key | Nội dung | Kết quả |
|---|---|---|---|
| ATT-P901-01 | KEY-P901 | Thanh toán 1,521 tỷ vào REPAY-LN01 | Bank A tiếp nhận và tạo hold; phản hồi về ứng dụng bị timeout |
| ATT-P901-02 | KEY-P901 | Cùng nội dung và cùng chỉ thị | Retry; Bank A trả lại trạng thái của INS-P901, không tạo hold mới |

PAY-901 chỉ là một nghĩa vụ thanh toán 1,521 tỷ dù có hai lần truyền. PAY-902 là chỉ thị thứ hai do khách hàng chủ động tạo, có AUTH-P902 riêng; không được gộp vào PAY-901.

### 6.3. Kiểm tra số dư và khoản giữ

Tài khoản nguồn có ledger 5 tỷ và hold cũ 200 triệu. Khi hai khoản thanh toán được tiếp nhận, Bank A giữ 1,521 tỷ cho mỗi chỉ thị:

\[
NewHolds=1.521.000.000+1.521.000.000=3.042.000.000
\]

\[
TotalHolds=200.000.000+3.042.000.000=3.242.000.000
\]

\[
Available=5.000.000.000-3.242.000.000=1.758.000.000
\]

Retry ATT-P901-02 không làm tăng hold. Nếu hệ thống giữ thêm 1,521 tỷ cho lần retry, số dư khả dụng sẽ sai và có thể chặn nhầm giao dịch khác của khách hàng.

## 7. Dòng thời gian xử lý

Ngày nghiệp vụ D là 30/06/2027. Tất cả thời gian dùng múi giờ Việt Nam.

| Thời điểm | Sự kiện | Trạng thái nghiệp vụ |
|---|---|---|
| 08:30 | Bank A phát hành payoff statement LN-01 | Payoff 3,042 tỷ có hiệu lực đến hết ngày D |
| 09:00 | Đại Phát gửi PAY-901 | INS-P901/KEY-P901 được tiếp nhận |
| 09:01 | Bank A giữ 1,521 tỷ cho PAY-901 | Hold-P901 active |
| 09:02 | Ứng dụng timeout | Chưa nhận phản hồi; lệnh gốc vẫn được xử lý |
| 09:04 | Đại Phát gửi lại PAY-901 cùng KEY-P901 | Bank A trả trạng thái pending của INS-P901; không giữ thêm |
| 09:10 | Đại Phát gửi PAY-902 | INS-P902/KEY-P902 riêng |
| 09:11 | Bank A giữ 1,521 tỷ cho PAY-902 | Hold-P902 active |
| 09:20 | Hai khoản thanh toán được xác nhận và chuyển vào luồng thu nợ | Mỗi chỉ thị có một payment reference |
| 09:25 | Hệ thống thu nợ nhận đủ 3,042 tỷ | Phân bổ vào LN-01 |
| 09:30 | LN-01 hết gốc, lãi và phí | Loan status chuyển sang settled/closed sau đối soát |
| 10:00 | Bộ phận tín dụng kiểm tra yêu cầu giải chấp RE-01 | Phát hiện LN-02 còn nghĩa vụ và cam kết 600 triệu |
| 10:30 | Tính coverage nếu chỉ còn EQ-02 | Không đạt tỷ lệ 120% |
| 11:00 | Bank A thông báo chưa đủ điều kiện giải chấp | Yêu cầu xử lý cam kết chưa giải ngân hoặc bổ sung tài sản |
| 13:00 | Đại Phát ký yêu cầu hủy hạn mức chưa giải ngân 600 triệu | Chờ Bank A phê duyệt phụ lục |
| 14:00 | Bank A phê duyệt và ký phụ lục sửa đổi LN-02 | Cam kết 600 triệu chấm dứt có hiệu lực |
| 14:30 | Tính lại nghĩa vụ và coverage | EQ-02 đáp ứng tỷ lệ 120% |
| 15:00 | Các bộ phận hoàn tất thẩm định pháp lý, định giá và phê duyệt giải chấp | Có quyết định giải chấp có điều kiện |
| 16:00 | Bank A phát hành văn bản đồng ý giải chấp RE-01 | Chờ thủ tục đăng ký thay đổi/xóa đăng ký |
| 02/07/2027 | Cơ quan đăng ký xác nhận cập nhật RE-01 | Hoàn tất giải chấp RE-01; EQ-02 tiếp tục bảo đảm LN-02 |

Phê duyệt nội bộ và hoàn tất giải chấp trên hồ sơ đăng ký là hai mốc khác nhau. Trước khi có xác nhận đăng ký theo quy định, RE-01 vẫn có thể còn ghi nhận tình trạng bảo đảm. Không thông báo khách hàng có thể chuyển nhượng tự do khi thủ tục pháp lý chưa hoàn tất.

## 8. Xác nhận tất toán và bút toán thu nợ LN-01

### 8.1. Xác nhận khoản thanh toán

Bank A phải kiểm tra INS-P901 và INS-P902 là hai chỉ thị riêng; PAY-901 retry có cùng KEY-P901 và cùng nội dung gốc; PAY-902 có KEY-P902 và AUTH-P902 riêng; mỗi khoản 1,521 tỷ chỉ được ghi nhận một lần; tổng tiền thực nhận vào luồng thu nợ là 3,042 tỷ; ngày giá trị nằm trong thời hạn payoff statement; không có khoản thanh toán nào đang unknown hoặc chờ quyết toán làm sai tổng.

### 8.2. Bút toán nhận tiền vào tài khoản thu nợ

Theo giả định, hệ thống ghi nhận từng khoản thanh toán vào tài khoản trung gian thu nợ trước khi phân bổ:

| Nợ | Có | Số tiền |
|---|---|---:|
| Tiền gửi thanh toán khách hàng Đại Phát | | 1.521.000.000 |
| | Tài khoản tiền thu nợ chờ phân bổ LN-01 | 1.521.000.000 |

Bút toán này được thực hiện một lần cho PAY-901 và một lần cho PAY-902. Retry PAY-901 không tạo bút toán thứ ba.

### 8.3. Phân bổ tổng tiền vào nghĩa vụ LN-01

Khi đã đối chiếu đủ hai khoản tiền và payoff statement, hệ thống phân bổ:

| Nợ | Có | Số tiền |
|---|---|---:|
| Tài khoản tiền thu nợ chờ phân bổ LN-01 | | 3.042.000.000 |
| | Dư nợ gốc khoản vay LN-01 | 3.000.000.000 |
| | Lãi phải thu khoản vay LN-01 | 36.000.000 |
| | Phí tất toán phải thu | 6.000.000 |

Case giả định lãi và phí đã được ghi nhận phải thu trước thời điểm thu. Nếu hệ thống ghi nhận lãi/phí theo cách khác, tài khoản Có phải theo sơ đồ kế toán thực tế nhưng tổng phân bổ phải khớp số tiền payoff.

### 8.4. Số dư sau tất toán

| Chỉ tiêu LN-01 | Trước thanh toán | Sau phân bổ |
|---|---:|---:|
| Dư nợ gốc | 3.000.000.000 | 0 |
| Lãi phải thu chưa thanh toán | 36.000.000 | 0 |
| Phí tất toán phải thu | 6.000.000 | 0 |
| Tiền thu nợ chờ phân bổ | 0 | 0 |
| Tổng nghĩa vụ trong payoff statement | 3.042.000.000 | 0 |

LN-01 chỉ được đánh dấu settled/closed khi tiền đã được ghi nhận và phân bổ đủ, không còn phần thiếu hoặc khoản chờ chưa rõ kết quả. Việc đóng LN-01 không tự động xóa đăng ký bảo đảm của RE-01 và EQ-02 vì hai tài sản còn bảo đảm LN-02.

### 8.5. Số dư tài khoản nguồn sau thu nợ

Hai khoản thanh toán được ghi Nợ tổng cộng 3,042 tỷ. Hold của hai khoản được giải phóng tương ứng sau khi chuyển sang posting; hold cũ 200 triệu vẫn còn:

\[
Ledger_{after}=5.000.000.000-3.042.000.000=1.958.000.000
\]

\[
Available_{after}=1.958.000.000-200.000.000=1.758.000.000
\]

Số dư khả dụng không đổi khi hai khoản hold chuyển thành bút toán ghi Nợ nếu hold được giải phóng đúng bằng số tiền đã post. Nếu số dư khả dụng giảm thêm 3,042 tỷ, có thể hold chưa được giải phóng; nếu tăng 3,042 tỷ trước khi ghi Nợ, có thể hold đã được giải phóng quá sớm.

## 9. Kiểm tra điều kiện giải chấp lần thứ nhất

### 9.1. Xác định nghĩa vụ còn lại

Sau khi LN-01 được tất toán, LN-02 vẫn còn:

| Thành phần nghĩa vụ LN-02 | Số tiền |
|---|---:|
| Dư nợ gốc | 2.400.000.000 |
| Lãi đã phát sinh | 45.000.000 |
| Phí và nghĩa vụ đến hạn khác | 5.000.000 |
| Hạn mức cam kết chưa giải ngân | 600.000.000 |
| **Tổng nghĩa vụ được tính trong case** | **3.050.000.000** |

### 9.2. Tỷ lệ bảo đảm tối thiểu

Chính sách giả định yêu cầu giá trị tài sản bảo đảm đủ điều kiện phải bằng ít nhất 120% nghĩa vụ được bảo đảm:

\[
RequiredCollateral=Exposure\times120\%
\]

Với LN-02 trước khi hủy cam kết:

\[
RequiredCollateral=3.050.000.000\times120\%=3.660.000.000
\]

### 9.3. Giá trị còn lại nếu giải chấp RE-01

Nếu RE-01 được giải chấp, tài sản còn lại là EQ-02:

\[
Eligible_{EQ02}=4.000.000.000\times(1-20\%)=3.200.000.000
\]

| Chỉ tiêu | Giá trị |
|---|---:|
| Giá trị đủ điều kiện EQ-02 | 3.200.000.000 |
| Nghĩa vụ LN-02 gồm cam kết chưa giải ngân | 3.050.000.000 |
| Tỷ lệ bảo đảm tối thiểu | 120% |
| Giá trị tài sản yêu cầu | 3.660.000.000 |
| Thiếu hụt | 460.000.000 |
| Tỷ lệ thực tế | 104,92% |

Vì 3,2 tỷ nhỏ hơn 3,66 tỷ, yêu cầu giải chấp RE-01 chưa đáp ứng chính sách. Việc LN-01 đã hết dư nợ không làm thay đổi kết luận này.

### 9.4. Quyết định lần thứ nhất

Bank A chưa chấp thuận giải chấp RE-01. Khách hàng có thể hủy phần cam kết chưa giải ngân nếu hợp đồng cho phép và việc hủy có hiệu lực; bổ sung tài sản bảo đảm đủ điều kiện; trả bớt nghĩa vụ LN-02 theo phương án được phê duyệt; hoặc đề xuất tài sản thay thế và hoàn tất thẩm định/đăng ký trước khi giải chấp.

Không được giảm giá trị nghĩa vụ trên bảng tính nếu cam kết 600 triệu vẫn còn hiệu lực. Không được dùng giá thị trường 4 tỷ của EQ-02 thay cho giá trị đủ điều kiện 3,2 tỷ sau haircut.

## 10. Hủy hạn mức cam kết chưa giải ngân LN-02

### 10.1. Hồ sơ cần có

Đại Phát đề nghị hủy toàn bộ 600 triệu chưa giải ngân. Bộ hồ sơ gồm văn bản đề nghị hủy hạn mức có chữ ký đúng thẩm quyền; phụ lục sửa đổi hợp đồng tín dụng LN-02; xác nhận không có yêu cầu giải ngân đang chờ xử lý; xác nhận không có khoản giải ngân đang chuyển tiền; kiểm tra phí hủy cam kết nếu hợp đồng quy định; phê duyệt của cấp có thẩm quyền tại Bank A; cập nhật hạn mức trên hệ thống tín dụng và sổ theo dõi cam kết.

### 10.2. Điều kiện có hiệu lực

Chỉ giảm nghĩa vụ cam kết sau khi:

1. Đại Phát ký văn bản hủy đúng thẩm quyền.
2. Bank A chấp thuận và ký phụ lục sửa đổi.
3. Không còn yêu cầu giải ngân hợp lệ đang chờ.
4. Ngày hiệu lực hủy được xác định.
5. Hệ thống hạn mức và hồ sơ tín dụng được cập nhật nhất quán.

Một yêu cầu hủy đang chờ phê duyệt chưa làm giảm exposure. Nếu khách hàng vẫn có quyền rút vốn theo hợp đồng, khoản 600 triệu tiếp tục được tính.

### 10.3. Tác động hạn mức

| Chỉ tiêu LN-02 | Trước sửa đổi | Sau sửa đổi có hiệu lực |
|---|---:|---:|
| Hạn mức đã ký | 3.000.000.000 | 2.400.000.000 |
| Dư nợ gốc | 2.400.000.000 | 2.400.000.000 |
| Hạn mức chưa giải ngân | 600.000.000 | 0 |
| Lãi phải thu | 45.000.000 | 45.000.000 |
| Phí phải thu | 5.000.000 | 5.000.000 |
| Tổng exposure theo case | 3.050.000.000 | 2.450.000.000 |

Việc hủy cam kết không làm giảm dư nợ gốc LN-02 và không tạo bút toán thu nợ 600 triệu. Đây là thay đổi nghĩa vụ cấp tín dụng chưa giải ngân, được cập nhật trong hồ sơ hạn mức/cam kết theo quy tắc kế toán và quản trị liên quan.

## 11. Kiểm tra điều kiện giải chấp lần thứ hai

### 11.1. Tính lại exposure

Sau khi phụ lục hủy cam kết có hiệu lực:

\[
Exposure_{LN02}=2.400.000.000+45.000.000+5.000.000=2.450.000.000
\]

### 11.2. Giá trị tài sản yêu cầu

\[
RequiredCollateral=2.450.000.000\times120\%=2.940.000.000
\]

### 11.3. So sánh với EQ-02

| Chỉ tiêu | Giá trị |
|---|---:|
| Giá trị thị trường EQ-02 | 4.000.000.000 |
| Haircut | 20% |
| Giá trị đủ điều kiện EQ-02 | 3.200.000.000 |
| Exposure LN-02 sau hủy cam kết | 2.450.000.000 |
| Giá trị yêu cầu ở mức 120% | 2.940.000.000 |
| Phần vượt yêu cầu | 260.000.000 |
| Tỷ lệ bảo đảm thực tế | 130,61% |

\[
CoverageRatio=\frac{3.200.000.000}{2.450.000.000}\times100\%=130,61\%
\]

EQ-02 đáp ứng tỷ lệ bảo đảm tối thiểu 120%, với phần giá trị đủ điều kiện vượt yêu cầu 260 triệu. Theo giả định case, điều kiện định lượng để giải chấp RE-01 đã đạt.

### 11.4. Điều kiện định tính còn phải đạt

Đạt tỷ lệ bảo đảm chưa đủ để tự động giải chấp. Trước khi phê duyệt, Bank A còn phải xác nhận:

- EQ-02 thuộc quyền sở hữu hợp lệ của Đại Phát.
- Đăng ký bảo đảm trên EQ-02 còn hiệu lực và Bank A giữ thứ tự ưu tiên phù hợp.
- Không có chủ nợ khác có quyền ưu tiên cao hơn hoặc tranh chấp chưa xử lý.
- Tài sản còn tồn tại, đúng serial, địa điểm và tình trạng đã thẩm định.
- Bảo hiểm còn hiệu lực và quyền thụ hưởng bảo hiểm phù hợp.
- Giá trị định giá còn trong thời hạn chính sách và không có sự kiện làm giảm giá trị.
- LN-02 không có khoản quá hạn hoặc vi phạm điều kiện khiến ngân hàng phải giữ nguyên gói bảo đảm.
- Không còn khoản vay, bảo lãnh, nghĩa vụ dự phòng hoặc nghĩa vụ khác được bảo đảm bằng RE-01 theo hợp đồng.
- Hủy cam kết 600 triệu đã có hiệu lực, không còn yêu cầu giải ngân chờ.
- Văn bản giải chấp đúng tài sản, đúng phạm vi và được phê duyệt đúng cấp.

## 12. Phê duyệt và hoàn tất giải chấp RE-01

### 12.1. Ma trận trách nhiệm

| Công việc | Đơn vị thực hiện | Bằng chứng |
|---|---|---|
| Xác nhận LN-01 đã tất toán | Quản lý tín dụng/kế toán cho vay | Loan statement, payoff reconciliation |
| Xác nhận LN-02 còn exposure bao nhiêu | Quản lý tín dụng | Dư nợ, lãi, phí, cam kết |
| Kiểm tra hạn mức chưa giải ngân | Quản lý hạn mức | Facility record và phụ lục hủy |
| Định giá EQ-02 | Bộ phận định giá | Báo cáo định giá và haircut |
| Kiểm tra hồ sơ pháp lý | Pháp chế/tài sản bảo đảm | Chứng từ sở hữu và đăng ký |
| Tính tỷ lệ bảo đảm | Quản trị rủi ro/tín dụng | Bảng tính coverage |
| Phê duyệt giải chấp | Cấp có thẩm quyền | Quyết định phê duyệt |
| Phát hành văn bản đồng ý | Bộ phận tài sản bảo đảm | Văn bản giải chấp |
| Nộp hồ sơ đăng ký | Đơn vị được ủy quyền | Biên nhận hồ sơ |
| Xác nhận hoàn tất | Bộ phận tài sản bảo đảm | Kết quả cập nhật đăng ký |

### 12.2. Nội dung phê duyệt

Quyết định giải chấp phải thể hiện khách hàng và mã quan hệ tín dụng; mã tài sản RE-01, mô tả và giấy tờ nhận diện; các khoản vay/nghĩa vụ được bảo đảm trước khi thay đổi; khoản vay LN-01 đã tất toán với số dư gốc, lãi và phí bằng 0; khoản vay LN-02 còn exposure 2,45 tỷ; hạn mức chưa giải ngân 600 triệu đã hủy có hiệu lực; tài sản EQ-02 tiếp tục bảo đảm LN-02; giá trị đủ điều kiện 3,2 tỷ, mức yêu cầu 2,94 tỷ, coverage 130,61%; điều kiện pháp lý và quyền ưu tiên đã kiểm tra; người lập, người thẩm định, người phê duyệt và ngày hiệu lực.

### 12.3. Phê duyệt không đồng nghĩa đã xóa đăng ký

Sau khi được phê duyệt, Bank A phát hành văn bản đồng ý giải chấp RE-01 và thực hiện thủ tục sửa đổi/xóa đăng ký bảo đảm theo quy định. Chỉ khi có kết quả xác nhận của cơ quan đăng ký và hồ sơ nội bộ được cập nhật, trạng thái RE-01 mới chuyển sang released. EQ-02 vẫn giữ trạng thái pledged/active để bảo đảm LN-02.

## 13. Bút toán và biến động sau các sự kiện

### 13.1. Thu nợ LN-01

Tổng bút toán cuối cùng theo giả định:

| Nợ | Có | Số tiền |
|---|---|---:|
| Tài khoản tiền thu nợ chờ phân bổ LN-01 | | 3.042.000.000 |
| | Dư nợ gốc LN-01 | 3.000.000.000 |
| | Lãi phải thu LN-01 | 36.000.000 |
| | Phí tất toán phải thu | 6.000.000 |

Hai khoản thanh toán đã được ghi Nợ tài khoản tiền gửi và ghi Có tài khoản chờ phân bổ ở mục 8.2. Bút toán tại đây chỉ phân bổ số tiền đang chờ vào gốc, lãi và phí; không ghi Nợ tài khoản tiền gửi khách hàng lần thứ hai.

### 13.2. Hủy cam kết chưa giải ngân LN-02

Hủy cam kết 600 triệu không làm giảm dư nợ gốc 2,4 tỷ. Trong case, không có khoản giải ngân thực tế hoặc khoản tiền khách hàng phải trả tương ứng với 600 triệu. Hệ thống cập nhật hạn mức đã ký từ 3 tỷ xuống 2,4 tỷ; undrawn commitment từ 600 triệu xuống 0; exposure dùng để tính coverage giảm 600 triệu; dư nợ gốc, lãi và phí LN-02 không đổi.

Nếu ngân hàng theo dõi cam kết ngoài bảng hoặc tài khoản quản trị, thực hiện bút toán/ghi nhận ngoài bảng theo sơ đồ thực tế. Không ghi Có dư nợ cho vay 600 triệu khi chưa từng giải ngân.

### 13.3. Giải chấp RE-01

Việc giải chấp RE-01 không phải là thu nợ và không làm giảm dư nợ LN-02. Thay đổi chính là RE-01 chuyển từ pledged/active sang release pending rồi released khi hoàn tất đăng ký; EQ-02 tiếp tục pledged/active cho LN-02; danh mục tài sản bảo đảm và giá trị bảo đảm được cập nhật; tỷ lệ bảo đảm sau giải chấp được lưu vào hồ sơ tín dụng.

Không tạo bút toán giảm dư nợ LN-02 chỉ vì giải chấp RE-01.

## 14. Ngoại lệ và cách xử lý

| Tình huống | Kiểm tra nghiệp vụ | Kết quả mong đợi |
|---|---|---|
| LN-01 đã hết gốc nhưng còn lãi chưa thu | Payoff statement và loan subledger | Chưa xác nhận tất toán toàn bộ; thu đủ lãi/phí |
| Một khoản thanh toán payoff bị timeout | Instruction ID và Request key | Tra cứu lệnh gốc; không ghi nhận retry thành khoản thứ hai |
| Hai khoản thanh toán cùng số tiền, cùng tài khoản nhận | Hai Instruction ID và hai xác thực | Ghi nhận hai khoản độc lập nếu cả hai hợp lệ |
| PAY-901 retry bị ghi nhận hai lần | Payment reference và posting ID | Đảo/hoàn phần trùng theo quy trình; không phân bổ trùng vào dư nợ |
| Tổng tiền thu nợ thấp hơn payoff quote | Số tiền settled và ngày giá trị | LN-01 còn dư nghĩa vụ; chưa đóng khoản vay |
| Payoff quote hết hiệu lực trước khi nhận đủ tiền | Ngày giá trị và lãi phát sinh thêm | Tính lại số tiền tất toán, không dùng quote cũ |
| LN-02 còn undrawn commitment600m | Facility record và hợp đồng | Tính vào exposure theo giả định chính sách; giải chấp chưa đạt |
| Khách hàng mới gửi đề nghị hủy hạn mức | Chữ ký, phê duyệt và ngày hiệu lực | Chưa giảm exposure khi phụ lục chưa có hiệu lực |
| Có yêu cầu giải ngân đang chờ cho LN-02 | Drawdown request và trạng thái xử lý | Dừng giải chấp; xử lý yêu cầu giải ngân/hủy theo hợp đồng |
| EQ-02 định giá lại thấp hơn | Báo cáo định giá và haircut | Tính lại coverage; có thể không đạt |
| EQ-02 bảo hiểm hết hạn | Hợp đồng bảo hiểm và quyền thụ hưởng | Yêu cầu gia hạn/khắc phục trước giải chấp nếu chính sách yêu cầu |
| EQ-02 có đăng ký ưu tiên của bên khác | Tra cứu đăng ký và hồ sơ pháp lý | Không giải chấp RE-01 cho đến khi xử lý được rủi ro ưu tiên |
| RE-01 có tranh chấp hoặc phong tỏa | Hồ sơ pháp lý/cơ quan có thẩm quyền | Dừng giải chấp cho đến khi có căn cứ gỡ bỏ |
| Có khoản bảo lãnh khác cũng dùng RE-01 | Danh mục nghĩa vụ và hợp đồng bảo đảm | Tính toàn bộ nghĩa vụ; không chỉ xét hai khoản vay trong bảng |
| Có khoản lãi/phí phát sinh sau ngày định giá/payoff | Loan statement và ngày giá trị | Cập nhật exposure/payoff trước quyết định |
| Phê duyệt nội bộ đã có nhưng đăng ký chưa xong | Biên nhận và kết quả đăng ký | RE-01 vẫn release pending; chưa xác nhận hoàn tất với khách hàng |
| EQ-02 bị di dời hoặc thay đổi tình trạng | Kiểm tra hiện trạng và serial | Định giá/kiểm tra lại; có thể dừng giải chấp |
| Hủy hạn mức bị hủy bỏ hoặc chưa được hệ thống cập nhật | Phụ lục và facility record | Tính lại exposure theo cam kết còn hiệu lực |
| Giá trị đủ điều kiện đúng bằng ngưỡng 120% | Phép tính coverage và sai số định giá | Chỉ đạt nếu chính sách cho phép không có buffer bổ sung |
| Tài sản còn lại đủ giá trị nhưng hồ sơ quyền sở hữu thiếu | Chứng từ sở hữu/đăng ký | Chưa đủ điều kiện giải chấp |
| Giải chấp một tài sản nhưng hệ thống xóa toàn bộ gói bảo đảm | Collateral mapping và hợp đồng | Dừng giao dịch; khôi phục liên kết EQ-02 với LN-02 |
| Khách hàng đề nghị giải chấp cả RE-01 và EQ-02 | Danh mục nghĩa vụ còn lại | Không chấp thuận khi LN-02 còn nghĩa vụ chưa có bảo đảm thay thế |
| Phần thanh toán vượt payoff do retry nhầm | Payment suspense và transaction references | Không tự ghi giảm dư nợ thêm; xử lý khoản thừa theo quy trình hoàn trả/treo chờ |

## 15. Câu hỏi thực hành

Sử dụng hồ sơ trong các phần 2 đến 7 để trả lời:

1. Vì sao việc LN-01 được tất toán không làm RE-01 tự động được giải chấp?
2. Những nghĩa vụ nào của LN-02 phải được đưa vào exposure theo giả định case?
3. Tính giá trị đủ điều kiện của RE-01 và EQ-02 sau haircut.
4. Nếu giải chấp RE-01 trước khi hủy cam kết 600 triệu, tỷ lệ bảo đảm còn lại là bao nhiêu và thiếu bao nhiêu?
5. Vì sao đề nghị hủy hạn mức của khách hàng chưa đủ làm giảm exposure?
6. Sau khi phụ lục hủy cam kết có hiệu lực, tính lại exposure và tỷ lệ bảo đảm.
7. Giải thích vì sao PAY-901 có hai lần truyền nhưng chỉ là một khoản thanh toán.
8. Giải thích vì sao PAY-902 là khoản thanh toán độc lập dù cùng tài khoản nguồn, tài khoản thu nợ và số tiền.
9. Tính tổng hold và số dư khả dụng của tài khoản nguồn sau khi hai khoản thanh toán được nhận.
10. Lập bút toán nhận tiền và phân bổ payoff LN-01.
11. Xác định điều kiện để LN-01 được đánh dấu settled/closed.
12. Liệt kê các kiểm tra pháp lý và nghiệp vụ phải hoàn tất trước khi phát hành văn bản giải chấp.
13. Phân biệt phê duyệt giải chấp, phát hành văn bản đồng ý và hoàn tất xóa/điều chỉnh đăng ký.
14. Nêu tác động của việc giải chấp RE-01 đối với dư nợ và tài sản EQ-02.
15. Nếu giá trị đủ điều kiện EQ-02 giảm xuống 2,8 tỷ, Bank A có còn đủ điều kiện giải chấp không?

## 16. Tự đối chiếu kết quả

### 16.1. Payoff và phân biệt hai khoản thanh toán

\[
3.000.000.000+36.000.000+6.000.000=3.042.000.000
\]

PAY-901 là 1.521.000.000, KEY-P901, AUTH-P901. PAY-902 là 1.521.000.000, KEY-P902, AUTH-P902. ATT-P901-02 dùng lại KEY-P901 và cùng nội dung INS-P901 nên là retry, không tạo khoản thanh toán thứ ba. PAY-902 có key và xác thực riêng nên là chỉ thị độc lập. Tổng hai khoản là 3,042 tỷ, đúng bằng payoff quote.

### 16.2. Số dư tài khoản nguồn

\[
Available_{initial}=5.000.000.000-200.000.000=4.800.000.000
\]

\[
TotalHolds=200.000.000+1.521.000.000+1.521.000.000=3.242.000.000
\]

\[
Available_{held}=5.000.000.000-3.242.000.000=1.758.000.000
\]

Sau khi hai khoản được ghi Nợ và hold của chúng được giải phóng:

\[
Ledger=5.000.000.000-3.042.000.000=1.958.000.000
\]

\[
Available=1.958.000.000-200.000.000=1.758.000.000
\]

### 16.3. Coverage trước khi hủy cam kết

\[
Exposure=2.400.000.000+45.000.000+5.000.000+600.000.000=3.050.000.000
\]

\[
Required=3.050.000.000\times120\%=3.660.000.000
\]

\[
Coverage=\frac{3.200.000.000}{3.050.000.000}\times100\%=104,92\%
\]

Thiếu giá trị đủ điều kiện:

\[
3.660.000.000-3.200.000.000=460.000.000
\]

Do đó chưa được giải chấp RE-01.

### 16.4. Coverage sau khi hủy cam kết

\[
Exposure=2.400.000.000+45.000.000+5.000.000=2.450.000.000
\]

\[
Required=2.450.000.000\times120\%=2.940.000.000
\]

\[
Coverage=\frac{3.200.000.000}{2.450.000.000}\times100\%=130,61\%
\]

Giá trị đủ điều kiện vượt yêu cầu:

\[
3.200.000.000-2.940.000.000=260.000.000
\]

Sau khi phụ lục hủy cam kết có hiệu lực và các điều kiện pháp lý/định giá khác đều đạt, Bank A có thể phê duyệt giải chấp RE-01 theo thẩm quyền.

### 16.5. Nếu EQ-02 giảm giá trị đủ điều kiện xuống 2,8 tỷ

Giá trị yêu cầu vẫn là 2,94 tỷ:

\[
Coverage=\frac{2.800.000.000}{2.450.000.000}\times100\%=114,29\%
\]

2,8 tỷ nhỏ hơn 2,94 tỷ, nên không đạt mức 120%. Bank A phải từ chối/hoãn giải chấp cho đến khi khách hàng bổ sung tài sản, trả bớt nghĩa vụ hoặc có phương án được phê duyệt.

## 17. Tiêu chí nghiệm thu nghiệp vụ

Các ngưỡng và số liệu dưới đây là giả định của case; cấu hình thực tế phải theo chính sách tín dụng và hợp đồng.

| Mã | Điều kiện kiểm tra | Kết quả mong đợi |
|---|---|---|
| LC-01 | LN-01 có gốc3bn, lãi36m, phí6m | Payoff chính xác3.042bn đến hết ngày D |
| LC-02 | PAY-901 và PAY-902 mỗi khoản1.521bn | Tổng thanh toán đúng3.042bn |
| LC-03 | PAY-901 timeout rồi retry cùng KEY-P901 | Chỉ một payment transaction/hold/posting |
| LC-04 | PAY-902 có Instruction ID, key và AUTH riêng | Ghi nhận là khoản thanh toán độc lập |
| LC-05 | Hai khoản cùng nguồn, cùng tài khoản thu nợ và cùng số tiền | Không gộp chỉ theo payload giống nhau |
| LC-06 | Ledger nguồn5bn, hold cũ200m | Available ban đầu4.8bn |
| LC-07 | Hai payment hold tổng3.042bn | Total holds3.242bn; available1.758bn |
| LC-08 | Hai khoản thanh toán đã post | Ledger nguồn1.958bn; hold cũ200m; available1.758bn |
| LC-09 | Tổng tiền vào tài khoản thu nợ3.042bn | Phân bổ gốc3bn, lãi36m, phí6m |
| LC-10 | LN-01 sau phân bổ đủ | Gốc, lãi, phí và tiền chờ phân bổ đều bằng0 |
| LC-11 | LN-02 còn gốc2.4bn, lãi45m, phí5m, undrawn600m | Exposure3.05bn |
| LC-12 | RE-01 market9bn, haircut20% | Eligible value7.2bn |
| LC-13 | EQ-02 market4bn, haircut20% | Eligible value3.2bn |
| LC-14 | Cả RE-01 và EQ-02 cùng bảo đảm hai khoản vay | Phải kiểm tra điều khoản cross-collateral |
| LC-15 | LN-01 tất toán nhưng LN-02 còn exposure3.05bn | Không tự động giải chấp RE-01 |
| LC-16 | Chỉ còn EQ-02 trước khi hủy cam kết | Required3.66bn; actual3.2bn; shortfall460m |
| LC-17 | Coverage trước hủy cam kết | 104,92%, không đạt120% |
| LC-18 | Khách hàng mới gửi đề nghị hủy600m | Chưa giảm exposure nếu chưa có hiệu lực |
| LC-19 | Phụ lục hủy600m đã ký và có hiệu lực | Undrawn commitment về0 |
| LC-20 | Exposure sau hủy cam kết | 2.45bn |
| LC-21 | Required collateral sau hủy cam kết | 2.94bn |
| LC-22 | EQ-02 eligible3.2bn sau hủy cam kết | Coverage130,61%, vượt yêu cầu260m |
| LC-23 | EQ-02 eligible value giảm còn2.8bn | Coverage114,29%, không được giải chấp |
| LC-24 | Có drawdown request đang chờ | Không giảm undrawn commitment hoặc giải chấp trước khi xử lý |
| LC-25 | EQ-02 thiếu bảo hiểm/đăng ký hoặc có tranh chấp | Dừng phê duyệt cho đến khi khắc phục |
| LC-26 | Có nghĩa vụ bảo lãnh khác dùng RE-01 | Tính cả nghĩa vụ đó vào exposure |
| LC-27 | Quyền ưu tiên trên EQ-02 không còn phù hợp | Không giải chấp RE-01 |
| LC-28 | Phê duyệt giải chấp đã có nhưng đăng ký chưa cập nhật | RE-01 ở trạng thái release pending |
| LC-29 | Cơ quan đăng ký xác nhận xóa/điều chỉnh RE-01 | RE-01 released; EQ-02 vẫn pledged cho LN-02 |
| LC-30 | Đóng hồ sơ giải chấp | Có payoff, phụ lục hủy cam kết, coverage, phê duyệt, chứng từ đăng ký và audit trail đầy đủ |

## 18. Checklist trước khi giải chấp

- [ ] Đã xác nhận đúng chủ thể vay và bên bảo đảm.
- [ ] Đã xác nhận payoff quote còn hiệu lực.
- [ ] Đã đối chiếu tiền thanh toán thực nhận với payoff.
- [ ] Đã phân biệt retry cùng chỉ thị với hai khoản thanh toán độc lập.
- [ ] Không có khoản thanh toán bị ghi nhận hai lần.
- [ ] LN-01 đã hết gốc, lãi, phí và khoản phải thu liên quan.
- [ ] Đã liệt kê toàn bộ khoản vay và nghĩa vụ cùng được bảo đảm.
- [ ] Đã đưa cam kết chưa giải ngân vào exposure nếu chính sách/hợp đồng yêu cầu.
- [ ] Đã xác minh việc hủy cam kết có chữ ký, phê duyệt và ngày hiệu lực.
- [ ] Không còn yêu cầu giải ngân đang chờ.
- [ ] Đã kiểm tra giá trị thị trường và haircut từng tài sản.
- [ ] Đã xác minh quyền sở hữu, đăng ký và thứ tự ưu tiên của tài sản còn lại.
- [ ] Đã kiểm tra bảo hiểm, hiện trạng và thời hạn định giá.
- [ ] Đã tính coverage sau khi loại tài sản đề nghị giải chấp.
- [ ] Coverage đạt ngưỡng và mọi điều kiện định tính đều đạt.
- [ ] Đã kiểm tra nghĩa vụ khác/contingent liabilities cùng được bảo đảm.
- [ ] Đã phê duyệt đúng cấp và phân tách nhiệm vụ.
- [ ] Văn bản giải chấp ghi đúng mã và mô tả tài sản.
- [ ] Hồ sơ đăng ký thay đổi/xóa bảo đảm đã được nộp và theo dõi.
- [ ] Chỉ xác nhận hoàn tất với khách hàng khi có kết quả đăng ký phù hợp.
- [ ] EQ-02 vẫn liên kết và bảo đảm LN-02 sau khi RE-01 được giải chấp.

Giải chấp RE-01 chỉ được chấp thuận sau khi ngân hàng xác nhận LN-01 đã tất toán, xác định đầy đủ nghĩa vụ còn lại của LN-02, tính giá trị đủ điều kiện của EQ-02 sau haircut và chứng minh tỷ lệ bảo đảm đạt tối thiểu 120%. Trong case, coverage ban đầu chỉ đạt104,92% nên chưa thể giải chấp; sau khi hủy cam kết chưa giải ngân600 triệu có hiệu lực, coverage tăng lên130,61% và đạt điều kiện định lượng. Ngân hàng vẫn phải hoàn tất kiểm tra pháp lý, quyền ưu tiên, bảo hiểm, phê duyệt và đăng ký thay đổi trước khi xác nhận RE-01 đã được giải chấp.
