# Giao dịch trực tuyến phát sinh trong thời gian xử lý cuối ngày

## 1. Mục tiêu nghiệp vụ

Trong thời gian ngân hàng xử lý cuối ngày (End of Day - EOD), khách hàng vẫn có thể gửi lệnh qua Mobile Banking, Internet Banking, ATM, POS, QR hoặc API đối tác. Cùng lúc, ngân hàng có thể đang chốt số dư, tính lãi, thu phí, xử lý batch, đối chiếu clearing và chuyển ngày kế toán. Vì vậy, một lệnh trực tuyến phát sinh trong khoảng này cần được xác định rõ có được xử lý ngay, được xếp hàng chờ, bị từ chối hay được ghi nhận vào ngày nghiệp vụ kế tiếp.

Không có một quy tắc duy nhất cho mọi sản phẩm. Chuyển khoản nội bộ, chuyển khoản liên ngân hàng, giao dịch thẻ, thu nợ tự động, tiền gửi có kỳ hạn và giao dịch ngoại tệ có thể có cutoff và cách ghi sổ khác nhau. Ngân hàng phải xác định theo từng loại giao dịch:

- Thời điểm nào được coi là ngân hàng đã nhận lệnh?
- Lệnh đến trước cutoff nhưng chưa ghi sổ có thuộc ngày T hay ngày T+1?
- Lệnh đến sau cutoff có được tiếp nhận để xử lý ngày kế tiếp không?
- Khi batch EOD đang chạy, hệ thống có cho phép ghi sổ trực tuyến song song không?
- Snapshot số dư cuối ngày được chốt theo mốc thời gian hay số thứ tự giao dịch nào?
- Hold, phong tỏa, số dư khả dụng và hạn mức được tính ra sao trong lúc chuyển ngày?
- Giao dịch đã ghi Nợ nhưng clearing chưa settlement được theo dõi thế nào?
- Nếu kênh timeout và khách gửi lại, làm sao tránh ghi Nợ hai lần?
- Làm sao phân biệt retry cùng một chỉ thị với hai lệnh hợp lệ cùng trừ tiền?
- Giao dịch đến muộn, return hoặc reversal sau khi đã đóng ngày được hạch toán vào ngày nào?
- Cuối ngày phải đối chiếu kênh, sổ phụ, sổ cái, batch, clearing và tài khoản trung gian ra sao?

Phân tích tập trung vào ảnh hưởng của giao dịch trực tuyến đến ngày nghiệp vụ, số dư, bút toán và đối soát. Cutoff, ngày giá trị, cách tính lãi và thời điểm settlement phải theo sản phẩm, hợp đồng, quy tắc của hệ thống thanh toán và chính sách kế toán của ngân hàng. Các mốc giờ và số liệu trong ví dụ là giả định minh họa, không phải chuẩn áp dụng chung.

## 2. Phân biệt các mốc thời gian

Một giao dịch có thể có nhiều mốc thời gian. Không dùng một timestamp duy nhất để suy ra toàn bộ trạng thái nghiệp vụ.

| Mốc | Ý nghĩa |
|---|---|
| Thời điểm khách khởi tạo | Khách bắt đầu nhập lệnh trên kênh |
| Thời điểm khách xác nhận | Khách hoàn tất OTP/sinh trắc học/chữ ký hoặc xác nhận cuối |
| Thời điểm kênh gửi | Kênh gửi yêu cầu sang ngân hàng |
| Thời điểm ngân hàng tiếp nhận | Ngân hàng ghi nhận lệnh và cấp mã tham chiếu |
| Thời điểm chấp nhận xử lý | Lệnh vượt qua kiểm tra đầu vào và được nhận vào luồng xử lý |
| Thời điểm giữ tiền | Khoản hold/reservation có hiệu lực trên số dư khả dụng |
| Thời điểm ghi sổ | Bút toán được ghi nhận vào sổ phụ/sổ cái |
| Ngày nghiệp vụ (business date) | Ngày kế toán/ngày hoạt động mà giao dịch được phân bổ theo lịch và cutoff |
| Ngày hạch toán (posting/booking date) | Ngày ghi nhận kế toán của bút toán |
| Ngày giá trị (value date) | Ngày hiệu lực để tính lãi/quyền lợi hoặc thanh toán theo quy tắc sản phẩm |
| Thời điểm gửi clearing | Thời điểm ngân hàng gửi thông điệp sang mạng/đối tác |
| Thời điểm settlement | Thời điểm nghĩa vụ thanh toán được quyết toán |
| Thời điểm thông báo | Thời điểm ngân hàng gửi SMS/push/email/callback |

Ví dụ khách xác nhận lệnh lúc 23:58, ngân hàng tiếp nhận lúc 23:59, nhưng lệnh được ghi sổ lúc 00:04 sau khi chuyển ngày. Giao dịch có thể được ghi nhận vào ngày nghiệp vụ T+1 theo cutoff của sản phẩm, dù khách khởi tạo trước nửa đêm. Ngược lại, một giao dịch được tiếp nhận và ghi sổ trước cutoff có thể thuộc ngày T dù thông báo push đến sau nửa đêm.

## 3. Ngày nghiệp vụ và cutoff

### 3.1. Ngày nghiệp vụ

Ngày nghiệp vụ là ngày mà ngân hàng phân loại giao dịch vào chu kỳ kế toán/hoạt động tương ứng. Ngày này có thể khác ngày lịch và có thể khác ngày khách khởi tạo lệnh.

Ngày nghiệp vụ cần được xác định theo:

- Lịch làm việc của ngân hàng và ngày nghỉ.
- Lịch của hệ thống thanh toán liên quan.
- Loại giao dịch và đồng tiền.
- Cutoff của sản phẩm/kênh.
- Đơn vị hoặc pháp nhân hạch toán.
- Ngày giá trị được thỏa thuận.

Không mặc định 00:00 là cutoff cho mọi nghiệp vụ. Một số luồng có cutoff sớm hơn; một số luồng trực tuyến nội bộ có thể hoạt động liên tục.

### 3.2. Cutoff

Cutoff là mốc cuối để một loại giao dịch được xử lý trong một chu kỳ/ngày nghiệp vụ theo quy tắc cụ thể. Cutoff có thể khác nhau giữa:

- Chuyển khoản nội bộ.
- Chuyển khoản liên ngân hàng nhanh.
- Chuyển khoản liên ngân hàng theo lô.
- Thanh toán thẻ/POS.
- Nộp/rút tiền mặt.
- Trích nợ khoản vay.
- Tất toán tiền gửi.
- Giao dịch ngoại tệ.
- Thanh toán quốc tế.

Cutoff phải xác định theo múi giờ, lịch ngày làm việc, ngày nghỉ và hệ thống nhận lệnh. Cần quy định rõ cutoff áp dụng cho thời điểm ngân hàng tiếp nhận, thời điểm ghi sổ hay thời điểm gửi clearing.

### 3.3. Cutoff không đồng nghĩa đóng kênh

Sau cutoff, kênh có thể vẫn nhận lệnh nhưng hiển thị “sẽ xử lý vào ngày nghiệp vụ tiếp theo”. Một số giao dịch có thể bị từ chối nếu không thể giữ trạng thái chờ. Vì vậy, trạng thái kênh cần phản ánh đúng:

- Đã tiếp nhận, chờ xử lý ngày kế tiếp.
- Đã ghi sổ ngày hiện tại.
- Không tiếp nhận do đã qua cutoff.
- Đã tiếp nhận nhưng đang chờ hệ thống thanh toán mở lại.

Không thông báo “giao dịch thất bại” chỉ vì cutoff đã qua nếu lệnh thực tế đã được tiếp nhận và xếp hàng hợp lệ.

## 4. EOD là chuỗi xử lý, không phải một nút đóng duy nhất

Một chu kỳ EOD thường gồm nhiều bước nghiệp vụ, tùy kiến trúc và sản phẩm:

1. Áp dụng cutoff cho từng luồng giao dịch.
2. Chốt danh sách giao dịch được phân bổ vào ngày T.
3. Xử lý các giao dịch đã nhận nhưng đang chờ.
4. Ghi nhận phí, lãi, khoản đến hạn và các batch định kỳ.
5. Tính lãi tiền gửi, lãi vay và các khoản dồn tích theo quy tắc.
6. Tất toán hoặc chuyển trạng thái các khoản hold hết hạn.
7. Đối chiếu sổ phụ với sổ cái.
8. Đối chiếu clearing, settlement và tài khoản trung gian.
9. Chốt số dư cuối ngày và tạo báo cáo/sao kê.
10. Chuyển ngày nghiệp vụ sang T+1.
11. Mở lại các luồng xử lý theo lịch.

Không phải ngân hàng nào cũng dừng toàn bộ giao dịch trong toàn bộ chuỗi EOD. Một số hệ thống cho phép ghi sổ trực tuyến song song với batch; một số hệ thống khóa một nhóm tài khoản hoặc sản phẩm trong thời gian ngắn. Chính sách phải xác định rõ luồng nào vẫn chạy, luồng nào xếp hàng và luồng nào tạm dừng.

## 5. Phân loại giao dịch trực tuyến phát sinh quanh thời điểm EOD

| Trường hợp | Mốc cần kiểm tra | Cách xử lý nghiệp vụ có thể áp dụng |
|---|---|---|
| Tiếp nhận và ghi sổ trước cutoff | Thời điểm tiếp nhận/booking | Ghi nhận ngày T nếu đáp ứng quy tắc |
| Tiếp nhận trước cutoff, ghi sổ sau cutoff | Trạng thái lệnh và quy tắc cutoff | Ghi ngày T hoặc T+1 theo quy tắc đã công bố; phải lưu thời điểm nhận và thời điểm posting |
| Khởi tạo trước cutoff nhưng ngân hàng nhận sau cutoff | Thời điểm ngân hàng tiếp nhận | Thường xét theo thời điểm nhận, trừ khi quy tắc sản phẩm quy định khác |
| Tiếp nhận sau cutoff | Loại giao dịch và khả năng xếp hàng | Xếp hàng ngày T+1 hoặc từ chối có lý do |
| Đã ghi Nợ, clearing chưa settlement | Journal và trạng thái clearing | Giữ payable/clearing và theo dõi qua ngày |
| Đã giữ tiền, chưa posting | Hold và thời hạn | Giữ khoản reservation theo quy tắc, không tính như đã ghi Nợ |
| Đã gửi clearing nhưng timeout | Mã lệnh gốc và phản hồi đối tác | Giữ Unknown Outcome, tra cứu trước retry |
| Giao dịch return đến sau EOD | Thời điểm nhận return và ngày giá trị | Ghi nhận return theo ngày và quy tắc áp dụng, liên kết giao dịch gốc |
| Batch EOD đang chạy, khách tạo lệnh mới | Phạm vi khóa và trạng thái tài khoản | Cho chạy, xếp hàng hoặc từ chối theo chính sách từng luồng |

Điểm quan trọng là phân loại theo sự kiện đã thực sự xảy ra, không chỉ theo giờ hiển thị trên điện thoại khách hàng.

## 6. Giao dịch trực tuyến trong lúc batch EOD đang chạy

### 6.1. Cho phép ghi sổ song song

Nếu ngân hàng cho phép ghi sổ trực tuyến trong lúc batch chạy, cần xác định:

- Tài khoản nào được phép cập nhật.
- Batch có lấy snapshot cố định hay đọc số dư đang thay đổi.
- Giao dịch mới được đưa vào ngày T hay T+1.
- Báo cáo cuối ngày lấy số liệu tại mốc nào.
- Batch lãi/phí có bao gồm giao dịch vừa ghi sổ hay không.
- Cách xử lý khi giao dịch và batch cùng cập nhật một tài khoản.

Không để batch lấy số dư đầu vào một lần rồi ghi đè số dư mới phát sinh từ giao dịch trực tuyến. Số dư cuối phải phản ánh đầy đủ các journal thuộc ngày nghiệp vụ.

### 6.2. Khóa một phần trong thời gian chốt

Nếu một nhóm tài khoản hoặc sản phẩm cần tạm khóa để tính lãi/chốt số liệu:

- Xác định phạm vi tài khoản bị khóa.
- Thông báo kênh về trạng thái tạm dừng.
- Xếp hàng lệnh mới hoặc từ chối theo quy tắc.
- Lưu thời điểm nhận lệnh và thứ tự xử lý.
- Mở lại sau khi bước EOD liên quan hoàn tất.
- Xử lý các lệnh đang chờ theo thứ tự và quy tắc ngày nghiệp vụ.

Không để khách thấy lệnh “đã thành công” trong khi tài khoản bị khóa và chưa có bút toán.

### 6.3. Xử lý theo nhóm giao dịch

Chuyển khoản nội bộ có thể ghi sổ ngay nếu sổ cái vẫn mở. Giao dịch liên ngân hàng có thể ghi Nợ khách và ghi Có payable trước khi settlement. Giao dịch thẻ có thể chỉ giữ tiền và chờ clearing. Tất toán tiền gửi hoặc trích nợ khoản vay có thể phụ thuộc ngày giá trị và lịch batch. Không áp dụng một cách xử lý cho tất cả.

## 7. Snapshot số dư cuối ngày

### 7.1. Snapshot phải có mốc xác định

Snapshot cuối ngày là tập số dư và giao dịch được chốt tại một mốc nghiệp vụ cụ thể. Mốc này cần được định nghĩa bằng:

- Ngày nghiệp vụ.
- Thời điểm cutoff.
- Số thứ tự giao dịch/journal cuối cùng được đưa vào.
- Phạm vi sản phẩm, tài khoản và đồng tiền.
- Trạng thái batch và các bút toán điều chỉnh đã hoàn tất.

Nếu chỉ chụp số dư tại một thời điểm trong khi giao dịch vẫn ghi sổ không kiểm soát, snapshot có thể bỏ sót hoặc tính trùng journal.

### 7.2. Giao dịch sau snapshot

Giao dịch được ghi sổ sau mốc snapshot phải được phân loại rõ:

- Thuộc ngày T+1.
- Là bút toán điều chỉnh ngày T được phép theo chính sách.
- Là giao dịch đến muộn cần ghi nhận ở ngày hiện tại nhưng có ngày giá trị khác.

Không tự sửa snapshot đã khóa bằng cách cập nhật trực tiếp số dư. Nếu cần điều chỉnh, tạo journal có căn cứ và giữ dấu vết.

### 7.3. Snapshot không thay thế đối soát

Snapshot cho biết trạng thái tại một mốc; đối soát xác định dữ liệu có đầy đủ và khớp giữa các hệ thống hay không. Snapshot có thể cân bằng tổng thể nhưng vẫn có một giao dịch trùng và một giao dịch thiếu bù trừ nhau. Cần đối chiếu theo mã giao dịch/journal, không chỉ theo tổng tiền.

## 8. Tác động đến số dư sổ cái và số dư khả dụng

### 8.1. Số dư sổ cái

Số dư sổ cái phản ánh các bút toán đã ghi nhận vào tài khoản theo ngày hạch toán và quy tắc sản phẩm. Lệnh mới chỉ được tiếp nhận hoặc đang chờ phê duyệt không tự làm thay đổi số dư sổ cái.

### 8.2. Số dư khả dụng

Số dư khả dụng phản ánh số tiền có thể sử dụng sau khi tính hold, phong tỏa, giao dịch chờ được tính vào khả dụng và hạn mức thấu chi nếu có.

Biểu thức minh họa:

~~~text
Số dư khả dụng
= Số dư sổ cái
  - Hold/phong tỏa
  - Khoản chờ ghi Nợ được tính vào khả dụng
  + Khoản ghi Có chờ được phép sử dụng
  + Hạn mức thấu chi còn khả dụng (nếu có)
~~~

Quy tắc cụ thể tùy sản phẩm. Không tự cộng khoản phải thu clearing vào số dư khách hàng khi khách chưa được ghi Có.

### 8.3. Hold qua thời điểm EOD

Hold được tạo trước cutoff nhưng chưa capture có thể tiếp tục làm giảm số dư khả dụng sau khi chuyển ngày. Việc giữ tiền không tự chuyển thành ghi Nợ khi EOD chạy. Cần theo dõi ngày hết hạn, số tiền còn giữ và sự kiện capture/release.

### 8.4. Giao dịch ghi Nợ trong EOD

Nếu lệnh được ghi Nợ vào ngày T, số dư sổ cái cuối ngày T phải bao gồm bút toán đó theo quy tắc ngày hạch toán. Nếu lệnh được xếp hàng và chỉ ghi Nợ vào ngày T+1, không được đưa vào số dư sổ cái cuối ngày T như một bút toán đã hoàn tất. Có thể phải phản ánh khoản chờ/hold riêng nếu sản phẩm quy định.

## 9. Ngày hạch toán và ngày giá trị quanh EOD

Ngày hạch toán xác định kỳ ghi nhận kế toán; ngày giá trị xác định ngày hiệu lực để tính lãi hoặc quyền lợi theo sản phẩm. Hai ngày có thể khác nhau.

Ví dụ:

- Lệnh được ghi sổ ngày T+1 sau cutoff nhưng ngày giá trị theo quy tắc có thể là T+1.
- Giao dịch thanh toán được ghi sổ ngày T+1 nhưng có ngày giá trị T nếu hệ thống thanh toán và chính sách cho phép.
- Một giao dịch đến muộn được hạch toán ngày hiện tại nhưng phải tính điều chỉnh lãi theo ngày giá trị được phê duyệt.

Mọi chênh lệch giữa ngày hạch toán và ngày giá trị cần có:

- Lý do.
- Căn cứ sản phẩm/hợp đồng/quy tắc thanh toán.
- Người hoặc quy trình phê duyệt nếu cần.
- Ảnh hưởng lãi tiền gửi/lãi vay.
- Dấu vết trên sao kê và báo cáo.

Không tự backdate ngày giá trị để làm giảm phí hoặc tăng lãi cho khách mà không có căn cứ.

## 10. Tác động của EOD đến lãi và phí

### 10.1. Tiền gửi thanh toán

Lãi tiền gửi không kỳ hạn có thể được tính theo số dư đủ điều kiện từng ngày hoặc phương pháp quy định trong hợp đồng. Giao dịch ghi Nợ/Có trước hay sau cutoff có thể ảnh hưởng số dư được dùng để tính lãi ngày T. Vì vậy, phải thống nhất cutoff và value date giữa posting và batch tính lãi.

### 10.2. Tiền gửi có kỳ hạn

Ngày mở, ngày đáo hạn, ngày tái tục và ngày tất toán phải theo hợp đồng. Lệnh tất toán trực tuyến đến sát cutoff có thể được tiếp nhận nhưng xử lý vào ngày làm việc tiếp theo. Thông báo phải nêu trạng thái và ngày hiệu lực dự kiến, không hứa lãi suất hoặc số tiền tất toán cuối nếu chưa tính theo điều kiện hợp đồng.

### 10.3. Khoản vay

Batch EOD có thể tính lãi vay, phí đến hạn, phân bổ khoản thu và chuyển trạng thái quá hạn. Giao dịch trả nợ trực tuyến gần cutoff phải được xác định ngày hạch toán và ngày giá trị để biết nghĩa vụ đã được thanh toán đúng hạn chưa. Không dùng thời điểm khách bấm xác nhận thay cho thời điểm ngân hàng ghi nhận tiền nếu hợp đồng quy định khác.

### 10.4. Phí

Phí giao dịch có thể được ghi cùng journal chính hoặc thu riêng. Nếu giao dịch được tiếp nhận ngày T nhưng ghi sổ ngày T+1, quy tắc thu phí phải xác định rõ phí thuộc ngày nào, có được thu khi lệnh bị từ chối hay không và có hoàn khi return không.

## 11. Giao dịch chuyển khoản nội bộ phát sinh gần cutoff

### 11.1. Trường hợp ghi sổ trước cutoff

Khách A chuyển 6.000.000 VND cho B cùng ngân hàng. Lệnh được tiếp nhận, xác thực và ghi sổ lúc 23:57; cutoff giả định là 23:59.

Bút toán:

~~~text
Nợ  Tiền gửi khách hàng A       6.000.000
Có  Tiền gửi khách hàng B       6.000.000
~~~

Nếu journal được ghi nhận trước mốc chốt ngày T, số dư cuối ngày T của A giảm 6 triệu và của B tăng 6 triệu. Thông báo có thể gửi sau nửa đêm nhưng phải phản ánh ngày hạch toán T.

### 11.2. Trường hợp tiếp nhận trước, ghi sổ sau cutoff

Khách xác nhận 23:58, ngân hàng tiếp nhận 23:58:30, nhưng giao dịch được đưa vào hàng chờ do batch khóa sổ và chỉ ghi sổ 00:03. Nếu chính sách quy định lệnh chưa posting trước cutoff được hạch toán ngày T+1:

- Ghi nhận thời điểm tiếp nhận ngày T.
- Trạng thái là Accepted/Pending Posting, không phải Posted.
- Không đưa journal vào snapshot sổ cái cuối ngày T.
- Ghi Nợ A/Có B ngày T+1 khi xử lý thành công.
- Nếu có hold, tính vào số dư khả dụng từ thời điểm hold có hiệu lực.

### 11.3. Trường hợp sau cutoff

Nếu lệnh được ngân hàng tiếp nhận 00:01, áp dụng cutoff ngày T+1 hoặc lịch giao dịch tiếp theo. Không gán ngày T chỉ vì khách bắt đầu nhập lệnh trước nửa đêm.

## 12. Giao dịch liên ngân hàng phát sinh gần cutoff

### 12.1. Ghi Nợ khách trước, settlement sau

Khách chuyển 10.000.000 VND qua ngân hàng khác. Ngân hàng ghi Nợ khách ngày T và ghi Có tài khoản phải trả clearing:

~~~text
Nợ  Tiền gửi khách hàng nguồn             10.000.000
Có  Phải trả thanh toán liên ngân hàng    10.000.000
~~~

Cuối ngày T, khoản phải trả có thể còn số dư nếu settlement chưa hoàn tất. Đây không tự động là sai lệch; cần có mã thanh toán và trạng thái chờ giải thích.

### 12.2. Settlement ngày T+1

Khi hệ thống thanh toán xác nhận quyết toán ngày T+1:

~~~text
Nợ  Phải trả thanh toán liên ngân hàng    10.000.000
Có  Tài khoản thanh toán/nostro           10.000.000
~~~

Tất toán payable ngày T+1 theo ngày hạch toán và ngày giá trị được quy định. Không quay lại sửa journal ghi Nợ khách ngày T chỉ vì settlement diễn ra ngày T+1.

### 12.3. Return sau cutoff

Nếu ngân hàng nhận trả lại lệnh ngày T+1, ngân hàng nguồn ghi nhận return theo ngày có căn cứ và liên kết mã gốc. Khi hoàn cho khách:

~~~text
Nợ  Phải trả khoản return/clearing         10.000.000
Có  Tiền gửi khách hàng nguồn             10.000.000
~~~

Phí và chênh lệch (nếu có) xử lý riêng. Không ghi hoàn hai lần khi thông điệp return và sao kê nostro cùng phản ánh một dòng tiền.

## 13. Giao dịch thẻ và hold qua ngày

### 13.1. Authorization trước EOD

Khách thanh toán POS 2.000.000 VND lúc 23:50. Ngân hàng cấp authorization và giữ 2 triệu. Số dư sổ cái chưa đổi, số dư khả dụng giảm 2 triệu.

### 13.2. Clearing sau EOD

Đơn vị chấp nhận gửi clearing ngày T+1 với số tiền cuối 1.900.000 VND. Ngân hàng ghi Nợ 1,9 triệu và giải phóng 100.000 VND hold còn dư theo quy tắc.

Không ghi Nợ 1,9 triệu trên số dư khả dụng đã trừ 2 triệu mà vẫn để nguyên hold 2 triệu. Sau capture và release, số dư khả dụng phải phản ánh đúng một lần chi tiêu 1,9 triệu.

### 13.3. Hold hết hạn trong EOD

Nếu hold hết hạn khi batch EOD chạy:

- Kiểm tra clearing đã đến chưa.
- Nếu capture đã nhận, chuyển hold sang posting.
- Nếu chưa có capture và quy tắc cho phép release, giải phóng hold.
- Nếu giao dịch đang tranh chấp/tra soát, xử lý theo quy tắc riêng.
- Lưu thời điểm release và mã sự kiện.

Không giải phóng chỉ vì qua ngày nếu quy tắc mạng thẻ hoặc trạng thái giao dịch yêu cầu tiếp tục giữ.

## 14. Batch thu nợ và lệnh thanh toán trực tuyến cùng thời điểm

### 14.1. Rủi ro nghiệp vụ

Khách có khoản vay đến hạn 5.000.000 VND. Batch thu nợ tự động đang chạy cuối ngày, đồng thời khách mở Mobile Banking và trả 5.000.000 VND. Nếu cả hai luồng cùng dùng số dư cũ hoặc không kiểm tra khoản thu đã phát sinh, khách có thể bị trừ hai lần.

### 14.2. Nguyên tắc xử lý

- Mỗi nghĩa vụ đến hạn có mã kỳ trả nợ và số tiền phải thu.
- Batch và lệnh chủ động của khách phải tra cứu cùng trạng thái nghĩa vụ.
- Khi một luồng đã thu đủ, luồng còn lại không thu lại cùng nghĩa vụ.
- Nếu khách trả thêm cho kỳ khác hoặc trả trước hạn, đó là chỉ thị riêng và cần phân bổ theo hợp đồng.
- Nếu một luồng mới chỉ giữ tiền, luồng còn lại phải tính khoản giữ vào số dư khả dụng.

### 14.3. Bút toán minh họa

Khi thu gốc 4.000.000 và lãi 1.000.000:

~~~text
Nợ  Tiền gửi khách hàng                  5.000.000
Có  Cho vay khách hàng - dư nợ gốc       4.000.000
Có  Thu nhập lãi/ lãi phải thu           1.000.000
~~~

Nếu batch đã ghi nhận journal này, lệnh trực tuyến retry cho cùng kỳ phải trả trạng thái đã thu; không tạo journal thứ hai. Nếu khách tạo lệnh trả trước riêng, phải xác định đó là nghĩa vụ khác và áp dụng điều kiện hợp đồng.

## 15. Giao dịch tiền gửi có kỳ hạn và ngày đáo hạn

Lệnh tất toán hoặc tái tục tiền gửi trực tuyến có thể phát sinh sát cutoff hoặc trong lúc batch tính lãi:

- Kiểm tra ngày đáo hạn và điều kiện tái tục.
- Xác định thời điểm ngân hàng tiếp nhận chỉ thị.
- Xác định chỉ thị có được phép thay đổi trước cutoff hay không.
- Tính lãi theo ngày giá trị và điều khoản sản phẩm.
- Ghi giảm tiền gửi có kỳ hạn và ghi Có tài khoản nhận khi đủ điều kiện.
- Nếu lệnh xếp hàng T+1, không thông báo đã tất toán ngày T.
- Nếu tái tục tự động đã chạy, không thực hiện thêm tái tục do retry của khách.

Ví dụ khách yêu cầu tất toán lúc 23:58 ngày đáo hạn nhưng ngân hàng tiếp nhận sau cutoff 00:01. Ngân hàng phải áp dụng quy tắc thời điểm tiếp nhận và ngày giá trị trong hợp đồng; không tự suy diễn khách được hưởng lãi đến ngày nào chỉ từ thời điểm bấm nút.

## 16. Giao dịch ngoại tệ và thanh toán quốc tế

Giao dịch ngoại tệ và thanh toán quốc tế có thể phụ thuộc cutoff riêng của đồng tiền, ngân hàng đại lý, múi giờ và ngày làm việc tại nước liên quan.

Trước khi chấp nhận lệnh:

- Kiểm tra cutoff của đồng tiền và hệ thống thanh toán.
- Kiểm tra ngày làm việc của ngân hàng đại lý.
- Xác định tỷ giá được chốt tại thời điểm nào.
- Xác định ngày giá trị và phí trung gian.
- Xác định lệnh được gửi trong ngày T hay xếp sang ngày làm việc kế tiếp.
- Theo dõi tài khoản nostro và khoản phải trả clearing.

Không áp dụng cutoff VND nội địa cho lệnh USD hoặc ngoại tệ khác. Nếu lệnh được tiếp nhận nhưng không thể gửi đi do đã qua cutoff ngoại tệ, thông báo cần nêu rõ trạng thái chờ và ngày xử lý dự kiến.

## 17. Giao dịch đến muộn và điều chỉnh sau khi đã đóng ngày

### 17.1. Giao dịch đến muộn (late arriving)

Giao dịch đến muộn là giao dịch được ngân hàng nhận hoặc nhận kết quả sau mốc cutoff/snapshot, dù chỉ thị hoặc sự kiện kinh tế có thể phát sinh trước đó. Cần xác định:

- Ngày ngân hàng nhận.
- Ngày giao dịch gốc.
- Ngày hạch toán.
- Ngày giá trị.
- Quy tắc có cho phép ghi nhận hồi tố không.
- Ảnh hưởng lãi, phí, báo cáo và sao kê.

### 17.2. Không sửa trực tiếp ngày đã khóa

Nếu ngày T đã khóa, điều chỉnh thường phải tạo bút toán ở ngày mở hiện tại hoặc ngày được phép điều chỉnh, có tham chiếu giao dịch gốc. Việc điều chỉnh ngày giá trị hoặc kỳ kế toán trước phải theo quy trình riêng, có thẩm quyền và dấu vết.

### 17.3. Bút toán điều chỉnh

Nếu journal ngày T bị sai và phát hiện ngày T+1:

- Giữ journal gốc.
- Tạo reversal/adjustment có mã riêng.
- Liên kết journal gốc và lý do.
- Xác định ngày hạch toán và ngày giá trị điều chỉnh.
- Tính lại lãi/phí nếu có ảnh hưởng.
- Đối soát lại sổ phụ và GL.

Không xóa hoặc ghi đè journal ngày T để làm báo cáo cuối ngày khớp.

## 18. Phân biệt retry cùng lệnh với hai lệnh hợp lệ

### 18.1. Retry cùng chỉ thị

Khách A gửi lệnh chuyển 8.000.000 VND lúc 23:58, mã yêu cầu EOD-801. Ngân hàng đã ghi Nợ và tạo payable clearing, nhưng kênh timeout khi EOD đang chạy. Ứng dụng gửi lại cùng mã EOD-801 lúc 00:02.

Đây là retry của cùng một chỉ thị:

- Tra cứu mã EOD-801 và trả trạng thái gốc.
- Không ghi Nợ tài khoản A lần hai.
- Không tạo thêm payable.
- Không gửi lệnh clearing lần hai.
- Không đổi ngày nghiệp vụ chỉ vì khách gửi lại sau nửa đêm.
- Nếu giao dịch gốc đã ghi sổ ngày T, giữ nguyên ngày hạch toán gốc.

### 18.2. Hai lệnh độc lập cùng số tiền

Khách A chủ động tạo:

- EOD-802: chuyển 8.000.000 VND cho nhà cung cấp X.
- EOD-803: chuyển 8.000.000 VND cho nhà cung cấp Y.

Hai lệnh có chỉ thị và xác thực riêng. Nếu cả hai hợp lệ, ngân hàng xử lý thành hai giao dịch và ghi Nợ tổng cộng 16 triệu, với điều kiện số dư khả dụng/hạn mức đủ theo thứ tự xử lý.

### 18.3. Hai mã khác nhau nhưng cùng một ý định

Khi ứng dụng tạo mã mới sau timeout, hai mã khác nhau vẫn có thể là một chỉ thị. Cần đối chiếu:

- Mã idempotency/tham chiếu gốc của kênh.
- Nội dung xác nhận và kết quả xác thực.
- Tài khoản nguồn, người thụ hưởng, số tiền và đồng tiền.
- Thời điểm tiếp nhận và trạng thái EOD.
- Journal Nợ/Có đã phát sinh.
- Mã clearing/đối tác.

Không kết luận trùng chỉ dựa vào số tiền và thời điểm; cũng không kết luận độc lập chỉ vì mã khác nhau.

### 18.4. Bảng phân biệt

| Tiêu chí | Retry cùng chỉ thị | Hai lệnh hợp lệ |
|---|---|---|
| Ý định khách hàng | Một lệnh | Hai lệnh riêng |
| Mã yêu cầu | Cùng mã hoặc liên kết cùng chỉ thị | Mã riêng, chỉ thị riêng |
| Xác thực | Một xác nhận gốc | Xác thực riêng |
| Ngày nghiệp vụ | Theo giao dịch gốc | Xác định riêng theo cutoff từng lệnh |
| Journal | Một hiệu ứng tài chính | Hai hiệu ứng nếu cả hai hợp lệ |
| Clearing | Một lệnh thanh toán | Hai lệnh thanh toán |
| Phản hồi khi retry | Trả trạng thái gốc | Không gộp hai lệnh |

## 19. Giao dịch chưa rõ kết quả trong lúc EOD

### 19.1. Timeout ở kênh

Timeout chỉ cho biết kênh chưa nhận phản hồi. Giao dịch có thể đã tiếp nhận, giữ tiền, ghi Nợ, gửi clearing hoặc đã ghi Có. Không kết luận thất bại từ timeout.

Trình tự tra cứu:

1. Tra mã yêu cầu gốc từ kênh.
2. Kiểm tra thời điểm ngân hàng tiếp nhận.
3. Kiểm tra ngày nghiệp vụ đã gán.
4. Kiểm tra trạng thái phê duyệt/hold.
5. Tra cứu journal và số dư tài khoản.
6. Tra cứu clearing/settlement.
7. Kiểm tra return/reversal nếu có.
8. Trả trạng thái mới nhất và hướng xử lý.

### 19.2. Timeout trong khi ghi sổ

Nếu không rõ journal đã commit hay chưa:

- Tra cứu mã giao dịch và mã journal.
- Kiểm tra cả sổ phụ và GL.
- Nếu journal đã có, trả trạng thái gốc.
- Nếu journal chưa có và lệnh còn hiệu lực, tiếp tục cùng chỉ thị theo kiểm soát.
- Không tạo mã mới rồi ghi Nợ lại.

### 19.3. Timeout khi chuyển ngày

Nếu lệnh được nhận ở ngày T nhưng kết quả ghi sổ chưa rõ tại thời điểm chuyển T+1:

- Giữ nguyên timestamp tiếp nhận.
- Không tự gán ngày hạch toán chỉ từ thời điểm retry.
- Tra cứu snapshot và số thứ tự journal cuối ngày T.
- Xác định lệnh đã nằm trong tập giao dịch ngày T hay hàng chờ T+1.
- Nếu chưa có kết quả, giữ Unknown Outcome và giao người phụ trách.

### 19.4. Timeout khi gửi clearing

Tra cứu mã thanh toán gốc và trạng thái đối tác. Nếu đã gửi, không gửi lại lệnh mới. Nếu chưa gửi và vẫn còn hiệu lực, retry cùng tham chiếu theo quy tắc. Nếu kết quả chưa rõ qua cutoff, giữ payable và theo dõi ngày T+1.

## 20. Phê duyệt và quyền trong thời gian EOD

Một giao dịch có thể được tạo trước cutoff nhưng approver quyết định sau cutoff. Chính sách phải xác định:

- Phê duyệt có được thực hiện sau cutoff không?
- Lệnh sau phê duyệt có được ghi sổ ngày T+1 không?
- Số dư/hạn mức có phải kiểm tra lại trước thực thi không?
- Phê duyệt có hết hạn khi chuyển ngày không?
- Người duyệt có được quyền duyệt trên ngày nghiệp vụ mới không?
- Các lệnh đang chờ có được tự chuyển hàng đợi không?

Không dùng số dư tại thời điểm maker lập lệnh để đảm bảo đủ tiền cho đến lúc thực thi. Trước khi ghi Nợ, phải kiểm tra số dư khả dụng và hạn mức mới nhất.

Nếu giao dịch cần nhiều cấp duyệt, mọi cấp phải duyệt đúng phiên bản. Việc chuyển ngày không làm thay đổi nội dung giao dịch; nếu thay đổi số tiền, người thụ hưởng hoặc ngày giá trị thì phải kiểm tra có cần trình duyệt lại hay không.

## 21. Bút toán và tài khoản trung gian qua ngày

### 21.1. Chuyển tiền ra đã ghi Nợ, chưa settlement

Ngày T:

~~~text
Nợ  Tiền gửi khách hàng nguồn             8.000.000
Có  Phải trả thanh toán liên ngân hàng     8.000.000
~~~

Ngày T+1 khi settlement:

~~~text
Nợ  Phải trả thanh toán liên ngân hàng     8.000.000
Có  Tài khoản thanh toán/nostro            8.000.000
~~~

Payable còn số dư qua EOD T là khoản đang chờ có căn cứ, không phải bút toán lỗi nếu còn trong thời hạn settlement.

### 21.2. Tiền đến chưa xác định người hưởng

Khi nhận tiền:

~~~text
Nợ  Tài khoản thanh toán/nostro            8.000.000
Có  Tiền nhận chưa xác định người hưởng    8.000.000
~~~

Ngày T+1 khi xác minh đúng người nhận:

~~~text
Nợ  Tiền nhận chưa xác định người hưởng    8.000.000
Có  Tiền gửi khách hàng nhận               8.000.000
~~~

Không ghi Có tài khoản khách hàng ngày T nếu đến thời điểm snapshot chưa xác định đúng người hưởng và chính sách không cho phép ghi Có tạm thời.

### 21.3. Giao dịch được ghi Có sớm

Nếu sản phẩm cho phép ghi Có khách trước settlement, ngân hàng có thể ghi Nợ khoản phải thu và ghi Có tiền gửi khách. Khoản phải thu tiếp tục được theo dõi qua EOD đến khi settlement. Đây là quyết định chấp nhận rủi ro, không phải cách mặc định cho mọi khoản tiền đến.

### 21.4. Journal qua ngày

Mỗi journal phải lưu ngày hạch toán, ngày giá trị, mã giao dịch, mã gốc, tài khoản đối ứng và trạng thái settlement. Không gộp journal ngày T và T+1 thành một số tổng mà mất khả năng truy vết.

## 22. Xử lý batch và giao dịch trực tuyến cùng tác động một tài khoản

### 22.1. Batch thu phí và khách chuyển tiền

Nếu batch thu phí tài khoản chạy cùng lúc khách chuyển tiền, ngân hàng phải xác định thứ tự hiệu lực và kiểm tra số dư khả dụng sau khi tính phí. Không để cả hai giao dịch cùng sử dụng một số dư cũ và làm tài khoản vượt mức được phép.

### 22.2. Batch trả lãi và khách tất toán

Nếu batch tính lãi tiền gửi chạy đồng thời với lệnh tất toán:

- Xác định lệnh tất toán có hiệu lực trước hay sau mốc tính lãi.
- Dùng đúng ngày giá trị và điều kiện sản phẩm.
- Không trả lãi hai lần.
- Không bỏ sót lãi đến hạn.
- Nếu batch đã tính lãi nhưng lệnh tất toán có ngày giá trị trước đó theo căn cứ, thực hiện điều chỉnh có kiểm soát.

### 22.3. Batch thu nợ và khách trả nợ

Liên kết cả hai luồng với cùng mã nghĩa vụ/kỳ trả nợ. Một khoản thu đủ phải ngăn thu trùng; khoản trả thêm phải được xác định là trả trước hoặc trả kỳ khác.

### 22.4. Batch chuyển tiền và lệnh trực tuyến

Nếu batch lương và lệnh chuyển tiền cá nhân cùng sử dụng tài khoản doanh nghiệp, kiểm tra tổng số tiền, quyền phê duyệt, số dư và hạn mức. Phê duyệt batch phải gắn với đúng phiên bản file và danh sách dòng.

### 22.5. Bất biến số dư

Tại mọi thời điểm, số dư sổ cái phải bằng số dư đầu kỳ cộng tổng phát sinh Có trừ tổng phát sinh Nợ theo đồng tiền và phạm vi. Số dư khả dụng phải tính thêm hold, phong tỏa và hạn mức theo quy tắc. Batch không được ghi đè phát sinh trực tuyến đã được commit.

## 23. Đối soát cuối ngày và đầu ngày kế tiếp

Đối soát phải nối được giao dịch trực tuyến, batch EOD, sổ phụ, GL, clearing và thông báo khách hàng.

### 23.1. Đối soát giao dịch kênh

- Mã yêu cầu/mã giao dịch.
- Kênh và thời điểm khách xác nhận.
- Thời điểm ngân hàng tiếp nhận.
- Cutoff áp dụng.
- Ngày nghiệp vụ được gán.
- Trạng thái phê duyệt, hold và posting.
- Các lần retry/callback gửi lại.

### 23.2. Đối soát posting và snapshot

- Journal đã ghi sổ trong ngày T.
- Journal sau cutoff được phân bổ ngày T+1.
- Sequence/journal cuối cùng thuộc snapshot.
- Số dư đầu ngày/cuối ngày.
- Bút toán batch và giao dịch trực tuyến.
- Điều chỉnh/reversal sau khóa sổ.

### 23.3. Đối soát tài khoản trung gian

- Clearing payable/receivable còn số dư.
- Suspense chưa xác định người hưởng.
- Nostro/vostro và sao kê đối tác.
- Settlement đến muộn.
- Return/reversal qua ngày.
- Tuổi khoản và người phụ trách.

### 23.4. Đối soát batch

- Tổng số dòng batch.
- Số dòng thành công, thất bại, chờ.
- Tổng tiền và phí.
- Mã batch/phiên bản file.
- Các dòng đã xử lý trực tuyến trước khi batch chạy.
- Các dòng bị loại do đã thu/đã thanh toán.
- Journal và trạng thái từng dòng.

### 23.5. Đối soát số dư và lãi

- Số dư sổ cái và số dư khả dụng.
- Hold/phong tỏa qua ngày.
- Số dư dùng tính lãi.
- Lãi dồn tích và lãi đã ghi.
- Phí và khoản thu tự động.
- Ngày giá trị và ngày hạch toán.
- Hạn mức và cam kết chưa giải ngân.

### 23.6. Ngoại lệ cần đưa vào hàng đợi

- Lệnh tiếp nhận trước cutoff nhưng không xác định được ngày nghiệp vụ.
- Lệnh hiển thị thành công nhưng không có journal.
- Journal đã ghi nhưng kênh vẫn pending.
- Một mã yêu cầu tạo hai journal.
- Hai lệnh độc lập bị gộp.
- Payable còn số dư không có mã clearing.
- Clearing đã settlement nhưng payable chưa tất toán.
- Tiền nhận vào suspense quá hạn chưa xác minh.
- Hold qua ngày không có thời hạn hoặc chủ xử lý.
- Batch và giao dịch trực tuyến cùng thu một nghĩa vụ.
- Lãi/phí tính sai do ngày giá trị.
- Snapshot không khớp tổng journal.
- Return đến muộn chưa hoàn cho khách.

Mỗi ngoại lệ cần có mã giao dịch, tài khoản, số tiền, đồng tiền, ngày T/T+1, cutoff, trạng thái posting/clearing, nguyên nhân, người phụ trách và thời hạn. Không điều chỉnh số dư trực tiếp để làm khớp báo cáo.

## 24. Chỉ số vận hành trong thời gian EOD

Theo dõi riêng theo kênh, sản phẩm, đồng tiền và ngày nghiệp vụ:

- Số lệnh tiếp nhận trong cửa sổ EOD.
- Số lệnh được ghi sổ ngày T và T+1.
- Số lệnh bị từ chối do cutoff.
- Số lệnh chờ posting/clearing.
- Số giao dịch timeout/Unknown Outcome.
- Số hold qua ngày và hold quá hạn.
- Số giao dịch retry và số giao dịch nghi trùng.
- Số journal bị đảo/điều chỉnh sau khóa sổ.
- Số dư clearing/suspense cuối ngày và tuổi khoản.
- Số chênh lệch sổ phụ/GL và batch.

Đo p50, p95, p99 cho tiếp nhận, xác thực, posting, cập nhật số dư, gửi clearing, nhận settlement, thông báo và tra cứu trạng thái. SLA cụ thể do ngân hàng quy định theo hệ thống; ví dụ mục tiêu nội bộ minh họa p95 chuyển khoản nội bộ dưới 3 giây khi luồng online mở, và p95 tra cứu trạng thái lệnh Unknown Outcome dưới 2 giây. Đây không phải chuẩn chung hoặc cam kết cho luồng liên ngân hàng.

## 25. Mẫu bảng theo dõi giao dịch trực tuyến qua EOD

| Trường | Nội dung |
|---|---|
| Transaction ID | Mã giao dịch ngân hàng |
| Channel Request ID | Mã yêu cầu từ kênh |
| Original Request ID | Mã chỉ thị gốc để nhận diện retry |
| Channel | Mobile, Internet, ATM, POS, QR, API, quầy |
| Transaction Type | Chuyển tiền, trả nợ, tiền gửi, thẻ... |
| Customer/Account | Khách hàng và tài khoản liên quan |
| Amount/Currency | Số tiền và đồng tiền |
| Customer Confirmed At | Thời điểm khách xác nhận |
| Bank Received At | Thời điểm ngân hàng tiếp nhận |
| Cutoff Rule | Quy tắc cutoff áp dụng |
| Business Date | Ngày nghiệp vụ |
| Posting Date/Time | Ngày/giờ hạch toán |
| Value Date | Ngày giá trị |
| Hold Amount/Status | Khoản giữ và trạng thái |
| Ledger/Available Balance | Số dư sổ cái/khả dụng |
| Approval Status | Trạng thái phê duyệt |
| Posting Reference | Mã journal |
| Clearing Reference | Mã clearing/đối tác |
| Settlement Status | Trạng thái quyết toán |
| Batch ID/Sequence | Batch và thứ tự giao dịch |
| Retry Count | Số lần gửi lại cùng chỉ thị |
| Return/Reversal Reference | Mã trả lại/đảo |
| Notice Status | Trạng thái thông báo |
| Reconciliation Status | Trạng thái đối soát |
| Exception Owner | Người phụ trách ngoại lệ |

Một giao dịch có thể có nhiều sự kiện qua hai ngày nghiệp vụ. Bảng cần giữ quan hệ giữa yêu cầu gốc, journal, clearing, batch và return; không ghi đè trạng thái cũ.

## 26. Tiêu chí nghiệm thu nghiệp vụ

Các tiêu chí dưới đây kiểm tra cách ngân hàng xử lý giao dịch trực tuyến phát sinh trong cửa sổ EOD. Cutoff và ngày giá trị cụ thể phải được cấu hình theo sản phẩm, hệ thống thanh toán và chính sách ngân hàng.

### 26.1. Ngày nghiệp vụ và cutoff

1. **Cutoff:** Mỗi loại giao dịch có cutoff, múi giờ và lịch ngày làm việc được xác định.
2. **Thời điểm nhận:** Phân biệt thời điểm khách khởi tạo với thời điểm ngân hàng tiếp nhận.
3. **Ngày nghiệp vụ:** Gán ngày T/T+1 theo quy tắc được công bố.
4. **Ngày hạch toán:** Lưu riêng với ngày giá trị khi khác nhau.
5. **Sau cutoff:** Lệnh được xếp hàng hoặc từ chối theo đúng loại giao dịch.
6. **Thông báo:** Không báo thất bại chỉ vì lệnh hợp lệ đang chờ ngày T+1.
7. **Múi giờ:** Timestamp được quy đổi theo lịch và múi giờ của nghiệp vụ.
8. **Ngoại tệ:** Áp dụng cutoff và ngày làm việc riêng của đồng tiền/hệ thống liên quan.

### 26.2. EOD, snapshot và batch

9. **Chuỗi EOD:** Các bước cutoff, batch, đối soát và chuyển ngày có trạng thái rõ.
10. **Online song song:** Xác định luồng được ghi sổ trong lúc batch chạy.
11. **Khóa một phần:** Phạm vi tài khoản/sản phẩm bị khóa được xác định.
12. **Snapshot:** Có mốc cutoff và sequence/journal cuối cùng.
13. **Không ghi đè:** Batch không ghi đè journal trực tuyến đã commit.
14. **Giao dịch sau snapshot:** Được phân bổ T+1 hoặc điều chỉnh theo quy trình có căn cứ.
15. **Batch từng dòng:** Có trạng thái thành công/thất bại/chờ riêng cho từng dòng.
16. **Tính lãi/phí:** Batch dùng đúng số dư, ngày giá trị và điều kiện sản phẩm.

### 26.3. Số dư, hold và bút toán

17. **Số dư sổ cái:** Chỉ thay đổi khi journal được ghi nhận.
18. **Số dư khả dụng:** Tính đúng hold, phong tỏa và giao dịch chờ.
19. **Hold qua ngày:** Tiếp tục theo dõi đúng thời hạn và số tiền còn giữ.
20. **Capture/release:** Chuyển hold thành posting không làm giảm khả dụng hai lần.
21. **Chuyển khoản nội bộ:** Journal Nợ/Có hai tài khoản khách cân bằng.
22. **Liên ngân hàng:** Payable/receivable được theo dõi đến settlement/return.
23. **Suspense:** Tiền chưa xác định người hưởng không ghi Có nhầm khách.
24. **Ngày giá trị:** Chênh lệch ngày hạch toán/ngày giá trị có căn cứ và phê duyệt khi cần.

### 26.4. Retry và giao dịch chưa rõ

25. **Retry cùng mã:** Trả trạng thái gốc, không tạo journal hoặc lệnh clearing thứ hai.
26. **Hai lệnh độc lập:** Hai chỉ thị có xác thực riêng được xử lý riêng nếu đủ số dư/hạn mức.
27. **Hai mã cùng ý định:** Tra cứu tham chiếu gốc trước khi tạo hiệu ứng tài chính mới.
28. **Timeout posting:** Tra cứu journal/sổ phụ/GL trước khi retry.
29. **Timeout clearing:** Tra cứu đối tác trước khi gửi lệnh mới.
30. **Unknown Outcome:** Có trạng thái, người phụ trách và thời hạn xử lý.
31. **Return qua ngày:** Liên kết giao dịch gốc và ghi nhận đúng ngày hạch toán/giá trị.
32. **Điều chỉnh sau khóa sổ:** Giữ journal gốc và tạo reversal/adjustment có tham chiếu.

### 26.5. Tải cao và đối soát

33. **Đồng thời:** Không dùng cùng số dư cũ để chấp nhận các lệnh vượt khả dụng.
34. **Độ trễ:** Có p50, p95, p99 cho tiếp nhận, posting, clearing và tra cứu.
35. **Batch và online:** Không thu/trừ hai lần cùng một nghĩa vụ.
36. **Sổ phụ/GL:** Tổng phát sinh và số dư khớp theo ngày, đồng tiền và tài khoản.
37. **Clearing:** Khoản còn số dư có mã giao dịch và trạng thái giải thích.
38. **Thông báo:** Trạng thái hiển thị khớp với posting/settlement thực tế.
39. **Đối soát T/T+1:** Giao dịch, batch, hold, clearing, return và snapshot được đối chiếu.
40. **Dấu vết:** Lưu timestamp, cutoff, ngày nghiệp vụ, journal, batch, retry và người xử lý.

## 27. Nguyên tắc vận hành xuyên suốt

Giao dịch trực tuyến phát sinh trong EOD phải được phân loại theo thời điểm ngân hàng tiếp nhận, quy tắc cutoff, trạng thái ghi sổ và ngày giá trị. Thời điểm khách bấm nút không tự quyết định ngày hạch toán. EOD là chuỗi bước; có luồng vẫn ghi sổ trực tuyến, có luồng xếp hàng và có luồng tạm dừng. Mỗi loại giao dịch phải có chính sách riêng và thông báo đúng trạng thái.

Snapshot cuối ngày phải có mốc và sequence rõ ràng; batch không được ghi đè phát sinh online đã commit. Số dư sổ cái chỉ thay đổi khi có journal, còn số dư khả dụng có thể thay đổi trước đó do hold/phong tỏa. Giao dịch liên ngân hàng đã ghi Nợ nhưng chưa settlement tiếp tục được theo dõi qua payable; tiền đến chưa rõ người hưởng được theo dõi qua suspense; không tất toán tài khoản trung gian khi chưa có căn cứ.

Retry cùng một chỉ thị chỉ trả trạng thái gốc, không tạo thêm journal, hold hoặc lệnh clearing. Hai lệnh độc lập có xác thực riêng vẫn là hai giao dịch nếu đủ số dư và hạn mức. Khi timeout hoặc chuyển ngày, tra cứu mã gốc, journal, snapshot và clearing trước khi thử lại. Đối soát cuối ngày và đầu ngày T+1 phải nối được kênh, core banking, batch, sổ phụ, GL, clearing, settlement, hold, phí và thông báo; mọi giao dịch chưa rõ cần có người phụ trách và thời hạn xử lý.
