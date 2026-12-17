# Giữ tiền và giữ hạn mức trong thời gian xử lý kéo dài

## 1. Mục tiêu nghiệp vụ

Trong giờ cao điểm, cuối ngày, khi chờ phê duyệt hoặc khi hệ thống thanh toán bên ngoài phản hồi chậm, một giao dịch có thể đã được tiếp nhận nhưng chưa thể ghi sổ hoặc quyết toán ngay. Ngân hàng cần bảo đảm số tiền đã dành cho giao dịch không bị khách hàng sử dụng cho một lệnh khác, đồng thời phần hạn mức cần thiết không bị giao dịch khác chiếm mất.

Hai biện pháp thường được dùng là:

- **Giữ tiền (funds hold/reservation):** dành một khoản trên tài khoản nguồn, làm giảm số dư khả dụng theo quy tắc sản phẩm. Khoản giữ chưa nhất thiết là bút toán ghi Nợ trên sổ cái.
- **Giữ hạn mức (limit reservation):** dành trước một phần hạn mức giao dịch, hạn mức ngày, hạn mức tín dụng hoặc hạn mức cam kết để giao dịch khác không sử dụng cùng phần năng lực đó. Việc giữ hạn mức không tự động làm tăng dư nợ hoặc ghi Nợ tiền gửi.

Một giao dịch có thể cần cả hai. Ví dụ chuyển tiền 12 triệu VND có thể đồng thời giữ 12 triệu trên tài khoản thanh toán và giữ 12 triệu trong hạn mức chuyển tiền ngày. Nếu chỉ giữ tiền mà không giữ hạn mức, một giao dịch khác có thể vượt hạn mức ngày. Nếu chỉ giữ hạn mức mà không giữ tiền, khách có thể dùng số dư cho mục đích khác trước khi lệnh được thực thi.

Phân tích nghiệp vụ cần xác định:

- Giữ tiền và giữ hạn mức bắt đầu ở trạng thái nào?
- Thời điểm nào cần giữ: khi khách gửi lệnh, khi qua kiểm tra, khi trình duyệt hay khi chuẩn bị thực thi?
- Khoản giữ có hiệu lực trên tài khoản, hạn mức nào, đồng tiền nào và cho chỉ thị nào?
- Giữ bao lâu, ai được gia hạn và gia hạn tối đa đến khi nào?
- Khi giao dịch thành công, khoản giữ được chuyển thành ghi sổ như thế nào?
- Khi giao dịch thất bại, bị hủy, hết hạn hoặc chỉ thực hiện một phần, phần giữ còn lại được giải phóng ra sao?
- Khi timeout chưa rõ giao dịch đã thực hiện hay chưa, có được giải phóng tiền/hạn mức không?
- Retry cùng một chỉ thị có tạo thêm khoản giữ không?
- Hai lệnh hợp lệ độc lập cùng sử dụng một tài khoản được giữ tiền và hạn mức riêng thế nào?
- Trong tải cao, ngân hàng bảo vệ số dư, hạn mức, độ trễ và khả năng đối soát ra sao?

Nội dung tập trung vào nghiệp vụ ngân hàng. Thời hạn giữ, thời điểm ghi Nợ, cách tính hạn mức, cutoff, ngày giá trị và điều kiện thu hồi phải theo sản phẩm, hợp đồng, quy tắc thanh toán và chính sách của ngân hàng. Số tiền và SLA trong ví dụ là giả định minh họa, không phải chuẩn áp dụng chung.

## 2. Phân biệt giữ tiền, giữ hạn mức và ghi sổ

| Khái niệm | Đối tượng được giữ | Tác động chính | Có tự tạo bút toán tiền gửi không? |
|---|---|---|---|
| Funds hold | Số dư có thể sử dụng trên tài khoản nguồn | Giảm số dư khả dụng | Không, nếu mới chỉ là reservation |
| Transaction limit reservation | Hạn mức mỗi giao dịch hoặc theo ngày | Giảm hạn mức còn có thể sử dụng | Không |
| Credit limit reservation | Phần hạn mức tín dụng còn có thể giải ngân | Giảm phần tín dụng còn khả dụng | Không tự tăng dư nợ |
| Commitment reservation | Phần năng lực/nguồn lực được dành cho một cam kết | Giảm phần chưa cam kết còn khả dụng | Tùy hệ thống kế toán có tài khoản ngoại bảng/memo; không mặc định là giải ngân |
| Debit posting | Nghĩa vụ tiền gửi của ngân hàng đối với khách hàng giảm | Giảm số dư sổ cái và thường giảm số dư khả dụng | Có |
| Credit posting | Nghĩa vụ tiền gửi của ngân hàng đối với khách hàng tăng | Tăng số dư sổ cái và thường tăng số dư khả dụng | Có |
| Settlement | Nghĩa vụ thanh toán giữa các bên được quyết toán | Tất toán payable/receivable và thay đổi tài sản thanh toán | Có bút toán liên quan theo sơ đồ kế toán |

Giữ tiền không đồng nghĩa tiền đã rời tài khoản khách hàng. Giữ hạn mức không đồng nghĩa hạn mức đã được sử dụng vĩnh viễn. Ghi sổ và settlement là các sự kiện khác với reservation.

Một reservation có thể được thể hiện trong sổ theo dõi riêng hoặc tài khoản ghi nhớ/ngoại bảng theo chính sách ngân hàng. Tuy nhiên, không được ghi nhận khoản giữ như một bút toán Nợ tiền gửi thật nếu chưa có sự kiện ghi sổ.

## 3. Phân loại các loại hạn mức

Không dùng một trường “hạn mức” chung cho mọi nghiệp vụ. Cần xác định hạn mức thuộc chủ thể nào, đo theo đại lượng gì và reset theo chu kỳ nào.

| Loại hạn mức | Chủ thể | Ví dụ | Điều cần giữ |
|---|---|---|---|
| Hạn mức mỗi giao dịch | Khách hàng/tài khoản/kênh | Tối đa 200 triệu/lệnh | Kiểm tra lệnh không vượt ngưỡng; không mặc định là hạn mức cộng dồn cần giữ |
| Hạn mức ngày/tháng | Khách hàng hoặc nhóm tài khoản | Tổng chuyển tiền tối đa 1 tỷ/ngày | Phần hạn mức kỳ hiện tại đã dành cho lệnh chờ |
| Hạn mức thẻ/ATM/POS | Thẻ hoặc tài khoản thẻ | Rút ATM 50 triệu/ngày | Authorization còn hiệu lực |
| Hạn mức tín dụng | Khách hàng/hợp đồng | Hạn mức vay 5 tỷ | Phần cam kết hoặc giải ngân đang được dành |
| Hạn mức giải ngân | Hợp đồng/khoản vay | Số tiền được giải ngân theo đợt | Đợt giải ngân đang chờ thực hiện |
| Hạn mức thấu chi | Tài khoản thanh toán | Hạn mức âm tối đa | Phần thấu chi đang được sử dụng/giữ |
| Hạn mức đối tác | Ngân hàng/đối tác/hệ thống | Hạn mức thanh toán với đối tác | Nghĩa vụ thanh toán đang chờ |
| Hạn mức phê duyệt nhân viên | Maker/checker/approver | Nhân viên được duyệt tối đa 500 triệu/lệnh | Kiểm tra thẩm quyền; không mặc định là hạn mức tiêu dùng |
| Hạn mức tổng hợp | Nhóm khách hàng, tập đoàn, sản phẩm | Một hạn mức dùng chung cho nhiều tài khoản | Tổng mức đã dùng và đã giữ trên toàn nhóm |

**Lưu ý về hạn mức đơn lệnh và quyền phê duyệt:** hạn mức tối đa cho một giao dịch của khách hàng và hạn mức thẩm quyền của nhân viên thường là ngưỡng kiểm tra, không phải một số dư cộng dồn để tiêu dần. Ví dụ một lệnh 150 triệu nằm dưới ngưỡng 200 triệu thì đạt kiểm tra đơn lệnh; việc đó không làm ngưỡng 200 triệu giảm còn 50 triệu. Chỉ reservation khi có một hạn mức tổng hợp có thể được nhiều giao dịch cùng sử dụng, như hạn mức ngày/tháng, hạn mức thẻ, hạn mức tín dụng hoặc ngân sách phê duyệt theo kỳ. Hạn mức thẩm quyền của approver vẫn phải được kiểm tra riêng tại thời điểm duyệt.

## 4. Số dư và năng lực còn khả dụng

### 4.1. Số dư sổ cái

Số dư sổ cái phản ánh các bút toán đã ghi vào tài khoản khách hàng. Một khoản hold thông thường chưa làm thay đổi số dư sổ cái.

### 4.2. Số dư khả dụng

Số dư khả dụng là số tiền có thể dùng cho giao dịch mới sau khi tính các khoản giữ, phong tỏa và hạn mức theo quy tắc sản phẩm.

Biểu thức minh họa:

~~~text
Số dư khả dụng
= Số dư sổ cái
  - Funds hold còn hiệu lực
  - Khoản phong tỏa
  - Khoản chờ ghi Nợ được tính vào khả dụng
  + Khoản ghi Có chờ được phép sử dụng
  + Hạn mức thấu chi còn khả dụng (nếu có)
~~~

Không phải mọi khoản chờ đều được tính giống nhau. Cần xác định rõ sản phẩm có tính lệnh đã tiếp nhận nhưng chưa ghi Nợ vào số dư khả dụng hay không.

### 4.3. Hạn mức còn khả dụng

Với một hạn mức có thể được sử dụng nhiều lần:

~~~text
Hạn mức còn khả dụng
= Hạn mức có hiệu lực
  - Mức đã sử dụng
  - Cam kết đã được tính vào mức sử dụng
  - Reservation còn hiệu lực chưa chuyển thành mức sử dụng
~~~

Các thành phần phải loại trừ nhau để tránh trừ hai lần. Khi reservation được chuyển thành khoản đã sử dụng, phải giảm reservation tương ứng trong cùng một chuyển đổi nghiệp vụ.

Trong biểu thức này, “mức đã sử dụng” là phần đã được ghi nhận là usage/dư nợ; các cam kết chưa giải ngân và reservation chưa chuyển thành usage được theo dõi ở các thành phần riêng. Nếu chính sách ngân hàng đã gộp cam kết vào usage, không được trừ cam kết lần nữa.

### 4.4. Hạn mức dùng chung

Nếu nhiều tài khoản cùng dùng một hạn mức tập đoàn, reservation phải được tính trên tổng mức dùng chung. Không kiểm tra riêng từng tài khoản rồi cho phép tổng các giao dịch vượt hạn mức chung.

## 5. Khi nào cần giữ tiền?

Giữ tiền phù hợp khi ngân hàng cần dành một phần số dư khả dụng cho một chỉ thị chưa hoàn tất. Các trường hợp thường gặp:

- Chuyển khoản đã được chấp nhận nhưng đang chờ phê duyệt hoặc chờ xử lý.
- Giao dịch thẻ đã authorization nhưng chưa capture/clearing.
- Rút tiền ATM đã được xác thực nhưng ATM chưa xác nhận nhả tiền.
- Giao dịch mua hàng trực tuyến cần xác nhận từ đơn vị chấp nhận.
- Thanh toán liên ngân hàng đã được tiếp nhận nhưng đang chờ bước ghi Nợ theo sản phẩm.
- Giao dịch ngoại tệ đang chờ chốt hoặc xác nhận tỷ giá.
- Khoản tiền cần dành cho nghĩa vụ đến hạn theo ủy quyền trích nợ.

Không phải giao dịch nào cũng cần hold. Nếu ngân hàng ghi Nợ khách ngay khi chấp nhận lệnh và ghi Có tài khoản phải trả clearing, tác động giảm số dư đã được phản ánh bằng bút toán; không tạo thêm hold cùng số tiền trên tài khoản khách.

## 6. Khi nào cần giữ hạn mức?

Giữ hạn mức phù hợp khi một giao dịch chưa hoàn tất nhưng đã chiếm một phần năng lực giao dịch hoặc cam kết:

- Lệnh chuyển tiền đang chờ xử lý nhưng phải dành trước hạn mức ngày.
- Authorization thẻ phải dành hạn mức chi tiêu của thẻ.
- Khoản vay đã được duyệt và đang chờ giải ngân.
- Cam kết tín dụng đã phát hành nhưng chưa giải ngân.
- Một batch thanh toán đã được phê duyệt và cần dành tổng hạn mức cho các dòng đang chờ.
- Hạn mức thanh toán đối tác được sử dụng cho một lệnh chưa settlement.
- Hạn mức tổng hợp của khách hàng doanh nghiệp được dùng chung giữa nhiều tài khoản.

Giữ hạn mức không tự tạo dư nợ. Ví dụ khoản vay 1 tỷ được phê duyệt nhưng chưa giải ngân: ngân hàng có thể dành 1 tỷ trong hạn mức còn khả dụng theo hợp đồng, nhưng dư nợ gốc chưa tăng chỉ vì reservation.

## 7. Giữ tiền và giữ hạn mức trong cùng một giao dịch

Một giao dịch có thể phải giữ cả hai:

| Bước | Funds reservation | Limit reservation |
|---|---|---|
| Khách tạo lệnh | Chưa nhất thiết giữ | Chưa nhất thiết giữ |
| Qua kiểm tra đầu vào | Có thể giữ tiền nếu chính sách yêu cầu | Có thể giữ hạn mức |
| Chờ phê duyệt | Có thể tiếp tục giữ trong thời hạn quy định | Có thể tiếp tục giữ phần hạn mức |
| Được duyệt, chờ thực thi | Giữ đến khi ghi Nợ hoặc hủy | Giữ đến khi chuyển thành mức đã dùng |
| Ghi Nợ/capture | Chuyển hold thành posting, giải phóng hold tương ứng | Chuyển reservation thành mức đã sử dụng |
| Từ chối/hủy | Giải phóng hold | Giải phóng reservation |
| Thực hiện một phần | Ghi nhận phần đã capture, giải phóng phần dư theo quy tắc | Chuyển phần đã dùng, giải phóng phần chưa dùng |

Không bắt buộc hai loại reservation phải bắt đầu cùng lúc. Chính sách phải xác định mốc giữ tiền và mốc giữ hạn mức theo rủi ro, thời gian xử lý và sản phẩm.

## 8. Vòng đời reservation

### 8.1. Trạng thái nghiệp vụ

| Trạng thái | Ý nghĩa | Tác động |
|---|---|---|
| Requested | Khách/đơn vị gửi chỉ thị | Chưa có reservation nếu chưa qua điều kiện |
| Validated | Đã kiểm tra dữ liệu cơ bản | Có thể chuẩn bị reservation |
| Reserved | Đã giữ tiền và/hoặc hạn mức | Giảm phần khả dụng tương ứng |
| Pending Approval | Đang chờ người có thẩm quyền | Reservation tiếp tục có hiệu lực trong TTL |
| Approved | Đã được duyệt | Chưa đồng nghĩa đã ghi sổ |
| Executing | Đang gửi/đang thực hiện | Không tự giải phóng khi chưa rõ kết quả |
| Partially Captured | Đã thực hiện một phần | Phần đã thực hiện chuyển thành mức sử dụng; phần còn lại tiếp tục giữ hoặc được giải phóng |
| Posted/Captured | Đã ghi sổ phần tiền thực tế | Hold tương ứng được chuyển đổi/giải phóng |
| Settled | Nghĩa vụ thanh toán đã quyết toán | Tất toán các khoản trung gian theo quy tắc |
| Rejected/Cancelled | Bị từ chối/hủy hợp lệ | Giải phóng phần giữ còn lại |
| Expired | Reservation hết hạn theo quy tắc và đủ căn cứ | Giải phóng phần giữ còn lại |
| Unknown Outcome | Chưa rõ giao dịch đã thực hiện hay chưa | Giữ trạng thái an toàn, tra cứu trước khi giải phóng |
| Reversed/Returned | Giao dịch đã ghi sổ bị đảo/trả lại | Ghi bút toán đối ứng; không khôi phục reservation cũ như thể giao dịch chưa xảy ra |

Trạng thái đối soát có thể khác trạng thái tài chính. Một giao dịch có thể Posted nhưng còn Pending Reconciliation; hoặc Reserved nhưng chưa được ghi sổ.

### 8.2. Mốc bắt đầu giữ

Ngân hàng phải xác định sự kiện kích hoạt reservation:

- Khi tiếp nhận chỉ thị.
- Sau khi xác thực khách hàng.
- Sau khi kiểm tra số dư/hạn mức.
- Khi gửi phê duyệt.
- Khi approver phê duyệt.
- Ngay trước khi gửi lệnh thanh toán.

Ví dụ lệnh cần phê duyệt hai cấp có thể giữ hạn mức ngay khi trình duyệt nhưng chỉ giữ tiền khi approver cuối cùng chấp thuận. Sản phẩm khác có thể giữ cả tiền và hạn mức ngay khi tiếp nhận để tránh khách sử dụng tiền cho mục đích khác. Phải nêu rõ quy tắc và thời hạn tương ứng.

### 8.3. Mốc kết thúc

Reservation kết thúc khi:

- Được chuyển thành posting/usage.
- Giao dịch bị từ chối hoặc hủy hợp lệ.
- Giao dịch hết hạn và trạng thái thực thi đã được xác minh.
- Một phần được capture và phần dư được release.
- Có quyết định giải phóng theo tra soát hoặc phê duyệt.

Không kết thúc reservation chỉ vì kênh không nhận được phản hồi hoặc đã qua nửa đêm.

## 9. Quy tắc tạo reservation

Trước khi giữ tiền/hạn mức, cần xác định:

1. Chỉ thị có mã duy nhất và có thể tra cứu.
2. Khách hàng/tài khoản còn hoạt động và đủ quyền giao dịch.
3. Loại giao dịch, kênh, đồng tiền và người hưởng hợp lệ.
4. Số dư khả dụng hiện tại.
5. Hạn mức có hiệu lực và mức đã dùng/đang giữ.
6. Phí, tỷ giá, buffer và số tiền tối đa có thể bị ghi Nợ.
7. Trạng thái phê duyệt và thẩm quyền.
8. Thời hạn dự kiến của luồng xử lý.
9. Có reservation nào cho cùng chỉ thị đã tồn tại chưa.
10. Có giao dịch độc lập nào đang cùng sử dụng số dư/hạn mức không.

Reservation phải được gắn với giao dịch gốc, tài khoản/hạn mức cụ thể, số tiền, đồng tiền, ngày nghiệp vụ, thời điểm bắt đầu và thời hạn.

## 10. Ví dụ 1: Giữ tiền cho lệnh chuyển khoản đang chờ

### 10.1. Dữ kiện

Tài khoản A có số dư sổ cái 50.000.000 VND. Đang có một khoản hold khác 5.000.000 VND. Khách tạo lệnh chuyển 12.000.000 VND, phí 10.000 VND. Tổng số tiền tối đa cần dành là 12.010.000 VND.

Trước lệnh mới:

| Chỉ tiêu | Số tiền |
|---|---:|
| Số dư sổ cái | 50.000.000 |
| Hold đang tồn tại | 5.000.000 |
| Số dư khả dụng | 45.000.000 |

### 10.2. Khi reservation thành công

Ngân hàng giữ 12.010.000 VND cho mã lệnh PAY-701.

| Chỉ tiêu | Trước | Sau reservation |
|---|---:|---:|
| Số dư sổ cái | 50.000.000 | 50.000.000 |
| Hold tổng | 5.000.000 | 17.010.000 |
| Số dư khả dụng | 45.000.000 | 32.990.000 |

Chưa ghi Nợ sổ cái. Nếu lệnh đang chờ phê duyệt hoặc chờ thanh toán, khách không thể sử dụng phần 12.010.000 VND đã giữ cho giao dịch khác theo quy tắc tài khoản.

### 10.3. Khi ghi Nợ thành công

Giả định lệnh được thực hiện đủ 12.000.000 VND tiền gốc và 10.000 VND phí:

~~~text
Nợ  Tiền gửi khách hàng A                 12.010.000
Có  Phải trả thanh toán                   12.000.000
Có  Thu nhập phí dịch vụ                       10.000
~~~

Hold 12.010.000 VND của PAY-701 được chuyển thành posting và giải phóng khỏi danh sách reservation. Hold cũ 5.000.000 VND vẫn còn.

| Chỉ tiêu | Sau posting |
|---|---:|
| Số dư sổ cái | 37.990.000 |
| Hold còn lại | 5.000.000 |
| Số dư khả dụng | 32.990.000 |

Số dư khả dụng sau posting bằng số dư khả dụng ngay sau reservation vì phần đã giữ đã chuyển thành ghi Nợ đúng một lần.

## 11. Ví dụ 2: Giữ hạn mức chuyển tiền ngày

### 11.1. Dữ kiện

Khách hàng có hạn mức chuyển tiền ngày 30.000.000 VND. Trong ngày đã sử dụng 8.000.000 VND. Một lệnh mới 12.000.000 VND đang chờ xử lý và được giữ hạn mức.

| Chỉ tiêu | Số tiền |
|---|---:|
| Hạn mức ngày | 30.000.000 |
| Đã sử dụng | 8.000.000 |
| Reservation đang chờ | 12.000.000 |
| Hạn mức còn khả dụng | 10.000.000 |

Một lệnh mới 11.000.000 VND không đủ hạn mức còn khả dụng và phải bị từ chối hoặc xử lý theo cơ chế chờ/phê duyệt bổ sung nếu sản phẩm cho phép.

### 11.2. Khi lệnh 12 triệu được thực hiện

12 triệu được chuyển từ trạng thái reservation sang mức đã sử dụng:

| Chỉ tiêu | Trước capture | Sau capture |
|---|---:|---:|
| Đã sử dụng | 8.000.000 | 20.000.000 |
| Reservation | 12.000.000 | 0 |
| Còn khả dụng | 10.000.000 | 10.000.000 |

Không trừ 12 triệu khỏi hạn mức hai lần. Nếu lệnh bị hủy trước thực hiện, reservation 12 triệu được giải phóng và hạn mức còn khả dụng trở lại 22 triệu.

## 12. Ví dụ 3: Giữ hạn mức tín dụng cho khoản vay chờ giải ngân

### 12.1. Dữ kiện

Hợp đồng tín dụng được duyệt hạn mức 5.000.000.000 VND. Dư nợ đã giải ngân 2.000.000.000 VND; cam kết chưa giải ngân đã được ghi nhận 1.000.000.000 VND. Theo chính sách minh họa, hạn mức còn khả dụng là 2.000.000.000 VND.

Khách yêu cầu giải ngân thêm 1.500.000.000 VND. Ngân hàng giữ trước 1,5 tỷ trong phần hạn mức còn lại trong khi chờ hoàn tất điều kiện giải ngân.

### 12.2. Trước và sau reservation

| Chỉ tiêu | Trước | Sau reservation |
|---|---:|---:|
| Hạn mức được duyệt | 5.000.000.000 | 5.000.000.000 |
| Dư nợ đã giải ngân | 2.000.000.000 | 2.000.000.000 |
| Cam kết hiện hữu | 1.000.000.000 | 1.000.000.000 |
| Reservation giải ngân mới | 0 | 1.500.000.000 |
| Phần còn khả dụng | 2.000.000.000 | 500.000.000 |

Reservation không làm dư nợ gốc tăng. Nếu giải ngân thành công, 1,5 tỷ được chuyển từ reservation sang dư nợ đã giải ngân:

| Chỉ tiêu | Sau giải ngân |
|---|---:|
| Dư nợ đã giải ngân | 3.500.000.000 |
| Cam kết hiện hữu | 1.000.000.000 |
| Reservation giải ngân mới | 0 |
| Phần còn khả dụng | 500.000.000 |

Nếu điều kiện giải ngân không đạt và yêu cầu bị hủy, giải phóng reservation 1,5 tỷ. Không tạo dư nợ chỉ vì hồ sơ đã được duyệt về nguyên tắc.

## 13. Phân biệt hạn mức giao dịch và thẩm quyền phê duyệt

Một giao dịch có thể đồng thời chịu:

- Hạn mức khách hàng được phép giao dịch.
- Hạn mức theo kênh.
- Hạn mức ngày/tháng.
- Hạn mức tín dụng hoặc thấu chi.
- Hạn mức thẩm quyền của người phê duyệt.

Ví dụ lệnh chuyển 450 triệu VND:

- Khách có hạn mức giao dịch 500 triệu.
- Hạn mức ngày còn 600 triệu.
- Số dư khả dụng đủ 700 triệu.
- Approver có thẩm quyền tối đa 400 triệu/lệnh.

Lệnh vẫn không thể được approver đó duyệt vì vượt thẩm quyền 400 triệu, dù khách đủ tiền và hạn mức giao dịch. Cần chuyển cấp duyệt có thẩm quyền phù hợp.

Ngưỡng thẩm quyền theo từng giao dịch thường chỉ được kiểm tra tại bước phê duyệt; không giảm dần sau mỗi lệnh. Nếu có ngân sách hoặc hạn mức phê duyệt tổng hợp theo kỳ, phải quản lý riêng và có reservation theo quy chế.

## 14. Thời hạn giữ và gia hạn reservation

### 14.1. Thời hạn phải theo loại giao dịch

Một hold thẻ, một lệnh chuyển liên ngân hàng, một khoản giải ngân chờ chứng từ và một lệnh phê duyệt nội bộ có thời gian xử lý khác nhau. Không áp dụng một TTL duy nhất cho tất cả.

Thời hạn giữ cần căn cứ:

- Thời gian xử lý bình thường của sản phẩm.
- Cutoff và lịch ngày làm việc.
- SLA của đối tác/mạng thanh toán.
- Thời gian khách bổ sung chứng từ.
- Thời gian phê duyệt theo ma trận.
- Khả năng thu hồi hoặc hủy lệnh.
- Mức rủi ro nếu giữ quá lâu hoặc giải phóng quá sớm.

### 14.2. Gia hạn

Chỉ gia hạn khi:

- Giao dịch vẫn hợp lệ và còn nhu cầu xử lý.
- Chưa có trạng thái terminal như Posted, Settled, Rejected hoặc Cancelled.
- Có lý do chờ cụ thể.
- Người/luồng có thẩm quyền chấp thuận theo chính sách.
- Gia hạn không vượt thời hạn tối đa của sản phẩm.

Mỗi lần gia hạn lưu thời điểm, thời hạn cũ/mới, lý do và người quyết định. Không gia hạn tự động vô hạn chỉ vì hàng đợi đang tồn đọng.

### 14.3. Hết hạn

Khi hết TTL, hệ thống phải xác định trạng thái thực thi trước khi giải phóng. Nếu đã xác nhận lệnh chưa được gửi hoặc bị từ chối, có thể release theo quy tắc. Nếu lệnh đã gửi ra ngoài và kết quả chưa rõ, chuyển Unknown Outcome và tiếp tục tra soát; không tự release chỉ vì timer hết hạn.

## 15. Gia hạn khi xử lý kéo dài qua cutoff/EOD

Reservation có thể được tạo ngày T nhưng giao dịch chỉ thực hiện ngày T+1:

- Giữ nguyên mã giao dịch và lịch sử reservation gốc.
- Xác định ngày nghiệp vụ dự kiến và ngày giá trị.
- Kiểm tra hạn mức ngày T có được chuyển sang T+1 hay phải giải phóng và reserve lại.
- Kiểm tra hạn mức tổng hợp/thẻ/tín dụng có còn hiệu lực.
- Không reset reservation chỉ vì ngày lịch đổi.
- Nếu quy tắc yêu cầu dùng hạn mức của ngày T+1, thực hiện chuyển reservation có kiểm soát trước khi thực thi.
- Ghi rõ thời điểm chuyển ngày và kết quả kiểm tra lại.

Với hạn mức ngày, reservation thường gắn với ngày sử dụng dự kiến. Nếu lệnh được xếp sang ngày tiếp theo, cần xác định reservation có được chuyển sang chu kỳ mới hay phải yêu cầu khách xác nhận lại. Không tính một reservation đồng thời vào cả hai ngày.

## 16. Capture toàn bộ, capture một phần và release phần dư

### 16.1. Capture toàn bộ

Khi số tiền thực tế đúng bằng reservation, chuyển toàn bộ khoản giữ thành posting/usage và đóng reservation.

### 16.2. Capture một phần

Giả định hold 12.000.000 VND nhưng giao dịch chỉ capture 10.000.000 VND. Ngân hàng phải:

- Ghi Nợ 10 triệu khi đủ điều kiện.
- Chuyển 10 triệu từ reservation sang mức đã sử dụng.
- Giải phóng 2 triệu còn lại nếu không còn nghĩa vụ giữ.
- Cập nhật số dư khả dụng và hạn mức còn lại.

Ví dụ tài khoản có ledger 50 triệu, hold cũ 5 triệu và hold mới 12 triệu:

| Giai đoạn | Ledger | Hold còn lại | Available |
|---|---:|---:|---:|
| Trước giao dịch mới | 50.000.000 | 5.000.000 | 45.000.000 |
| Giữ 12 triệu | 50.000.000 | 17.000.000 | 33.000.000 |
| Capture 10 triệu, release 2 triệu | 40.000.000 | 5.000.000 | 35.000.000 |

Số dư khả dụng tăng 2 triệu so với thời điểm đang giữ vì 2 triệu chưa sử dụng được giải phóng.

### 16.3. Capture vượt reservation

Nếu số tiền capture lớn hơn reservation, không tự động ghi Nợ phần vượt. Cần:

- Kiểm tra số dư khả dụng mới nhất.
- Kiểm tra hạn mức còn lại.
- Xác định phí/tỷ giá có thay đổi không.
- Xin xác nhận/phê duyệt bổ sung nếu cần.
- Tạo reservation bổ sung hoặc từ chối phần vượt theo quy tắc.

### 16.4. Nhiều lần capture

Nếu một reservation được capture nhiều lần theo sản phẩm:

- Tổng capture lũy kế không vượt mức được phép.
- Mỗi capture có reference riêng và liên kết reservation gốc.
- Phần chưa capture tiếp tục giữ hoặc release theo thời hạn.
- Không sử dụng cùng một phần reservation cho hai capture khác nhau.

## 17. Hủy, từ chối và giải phóng

### 17.1. Từ chối trước khi giữ

Không tạo reservation. Không tạo bút toán hoàn tiền vì chưa giữ hoặc ghi Nợ.

### 17.2. Từ chối sau khi giữ

Khi có kết quả từ chối cuối cùng:

- Chuyển trạng thái reservation sang Releasing/Released.
- Giải phóng funds hold.
- Giải phóng limit reservation.
- Cập nhật số dư khả dụng/hạn mức còn khả dụng.
- Lưu mã lý do và sự kiện từ chối.

### 17.3. Khách hủy

Chỉ chấp nhận hủy nếu giao dịch chưa ở trạng thái không thể hủy theo quy tắc. Nếu đã gửi thanh toán, phải xác định có thể cancel, recall hay chỉ chờ kết quả.

### 17.4. Release một phần

Nếu một phần nghĩa vụ đã thực hiện, chỉ giải phóng phần chưa sử dụng và không còn ràng buộc. Không giải phóng toàn bộ hold khi phần còn lại vẫn đang được đối tác xử lý.

### 17.5. Release do hết hạn

Hết hạn không đồng nghĩa chắc chắn giao dịch thất bại. Chỉ release khi trạng thái thực thi được xác minh hoặc quy tắc sản phẩm cho phép giải phóng an toàn. Trường hợp không rõ phải đưa vào Unknown Outcome.

## 18. Unknown Outcome: không giải phóng khi chưa rõ kết quả

### 18.1. Timeout không phải kết quả thất bại

Khi kênh timeout, có thể:

- Lệnh chưa đến ngân hàng.
- Lệnh đã tiếp nhận nhưng chưa giữ tiền.
- Đã giữ tiền/hạn mức nhưng chưa ghi sổ.
- Đã ghi Nợ nhưng callback bị mất.
- Đã gửi clearing nhưng chưa nhận ACK.
- Đã settlement nhưng thông báo đến chậm.

Vì vậy timeout không đủ căn cứ để release hold hoặc tạo một lệnh mới.

### 18.2. Trình tự tra cứu

1. Tra cứu Request ID và idempotency key gốc.
2. Kiểm tra Bank Transaction ID.
3. Kiểm tra reservation tiền và hạn mức.
4. Kiểm tra journal sổ phụ/GL.
5. Kiểm tra message/outbox và clearing reference.
6. Tra cứu ACK, settlement, return hoặc reject từ đối tác.
7. Xác định trạng thái tài chính mới nhất.
8. Chỉ release khi có kết quả cuối cùng hoặc căn cứ an toàn theo chính sách.

### 18.3. Trạng thái Unknown Outcome

Trong khi chưa rõ kết quả:

- Giữ reservation đang có hiệu lực hoặc áp dụng cơ chế giữ an toàn theo chính sách.
- Không tạo thêm reservation cho cùng chỉ thị.
- Không ghi Nợ/ghi Có lần hai.
- Không báo thất bại chắc chắn cho khách.
- Giao người phụ trách và thời hạn tra soát.
- Cập nhật khách bằng thông tin trung thực về trạng thái đang xác minh.

Nếu giữ tiền quá lâu có thể gây ảnh hưởng khách hàng, cần quy trình escalation và quyết định giải phóng có căn cứ; không để giao dịch treo vô hạn.

## 19. Phân biệt retry cùng chỉ thị với hai lệnh hợp lệ

### 19.1. Retry cùng chỉ thị

Khách A gửi lệnh HOLD-801 chuyển 8.000.000 VND. Ngân hàng đã giữ tiền và hạn mức, nhưng kênh timeout. Ứng dụng gửi lại cùng chỉ thị.

Kết quả:

- Trả trạng thái của HOLD-801.
- Không giữ thêm 8 triệu lần hai.
- Không giữ thêm hạn mức lần hai.
- Không tạo thêm journal hoặc lệnh clearing.
- Nếu reservation đã capture/đã release, trả đúng trạng thái cuối của giao dịch gốc.

### 19.2. Hai lệnh độc lập

Khách A tạo hai lệnh:

- HOLD-802: chuyển 8.000.000 VND cho nhà cung cấp X.
- HOLD-803: chuyển 8.000.000 VND cho nhà cung cấp Y.

Hai chỉ thị có xác thực riêng và mã riêng. Nếu hợp lệ, ngân hàng giữ tổng 16 triệu và giữ hạn mức tương ứng cho hai lệnh. Nếu chỉ còn 10 triệu khả dụng, không được chấp nhận cả hai chỉ dựa trên cùng số dư 10 triệu ban đầu.

### 19.3. Hai mã khác nhau nhưng cùng ý định

Nếu kênh tạo mã mới sau timeout, hai mã khác nhau chưa đủ để chứng minh hai ý định. Cần kiểm tra:

- Mã yêu cầu gốc và idempotency key.
- Bằng chứng khách xác nhận.
- Tài khoản nguồn, người thụ hưởng, số tiền, đồng tiền.
- Thời điểm và kênh.
- Reservation đã tạo.
- Journal, clearing và settlement.

Không dùng riêng số tiền hoặc timestamp làm khóa duy nhất. Nếu chưa đủ bằng chứng, giữ trạng thái tra soát và không tạo thêm hiệu ứng tài chính.

### 19.4. Bảng phân biệt

| Tiêu chí | Retry cùng chỉ thị | Hai lệnh độc lập |
|---|---|---|
| Ý định khách hàng | Một | Hai |
| Mã gốc | Cùng mã hoặc liên kết cùng chỉ thị | Hai mã/chỉ thị riêng |
| Funds hold | Một reservation | Mỗi lệnh một reservation |
| Limit hold | Một reservation | Mỗi lệnh một reservation |
| Journal | Một hiệu ứng nếu thực hiện | Hai hiệu ứng nếu cả hai hợp lệ |
| Clearing | Một lệnh thanh toán | Hai lệnh thanh toán |
| Phản hồi | Trả trạng thái gốc | Theo dõi riêng từng lệnh |

## 20. Xử lý đồng thời trên cùng tài khoản hoặc hạn mức

### 20.1. Hai lệnh cùng kiểm tra một số dư

Giả định số dư khả dụng của tài khoản A là 10.000.000 VND. Hai lệnh độc lập, mỗi lệnh 8.000.000 VND, đến gần như đồng thời.

Kết quả nghiệp vụ đúng:

- Một lệnh được giữ 8 triệu.
- Số dư khả dụng còn 2 triệu.
- Lệnh còn lại không được giữ thêm 8 triệu.
- Lệnh thứ hai bị từ chối hoặc chờ theo quy tắc.

Không để cả hai lệnh cùng đọc số dư 10 triệu rồi cùng được chấp nhận.

### 20.2. Hai lệnh cùng dùng hạn mức ngày

Nếu hạn mức còn 15 triệu và hai lệnh độc lập mỗi lệnh 10 triệu đến đồng thời, chỉ có thể dành tối đa 15 triệu. Hệ thống phải xác định thứ tự hiệu lực và kết quả từng lệnh; không để tổng reservation vượt 15 triệu.

### 20.3. Hạn mức dùng chung

Nếu ba tài khoản cùng dùng hạn mức tập đoàn, reservation của từng tài khoản phải làm giảm phần còn lại của hạn mức chung. Không tính mỗi tài khoản có một hạn mức riêng nếu hợp đồng chỉ cấp một hạn mức tổng.

### 20.4. Thay đổi hạn mức trong lúc đang giữ

Nếu hạn mức giảm trong khi có reservation:

- Xác định reservation đã được cam kết theo quyết định cũ hay chưa.
- Áp dụng quy tắc chuyển tiếp của hợp đồng.
- Không tự xóa phần đã giữ nếu giao dịch đã được cam kết hợp lệ.
- Không cho giao dịch mới sử dụng phần hạn mức đã dành.
- Ghi nhận quyết định xử lý từng reservation đang mở.

### 20.5. Thay đổi số tiền của lệnh

Nếu khách sửa lệnh từ 8 triệu lên 10 triệu:

- Kiểm tra quyền sửa và trạng thái hiện tại.
- Kiểm tra số dư và hạn mức cho phần tăng thêm.
- Cập nhật reservation theo cơ chế thay thế có kiểm soát.
- Không giữ cả 8 triệu cũ và 10 triệu mới như hai lệnh độc lập.
- Trình duyệt lại nếu thay đổi trọng yếu.

Nếu giảm từ 8 triệu xuống 6 triệu, giải phóng 2 triệu sau khi phiên bản mới hợp lệ; giữ liên kết với reservation cũ.

## 21. Tác động đến kế toán và sổ cái

### 21.1. Reservation tiền gửi

Khi chỉ giữ tiền:

- Số dư sổ cái chưa đổi.
- Số dư khả dụng giảm.
- Không ghi Nợ tài khoản tiền gửi.
- Có thể ghi nhận ở sổ reservation hoặc tài khoản ghi nhớ theo chính sách.

Khi capture/ghi Nợ:

~~~text
Nợ  Tiền gửi khách hàng
Có  Phải trả thanh toán/đối ứng phù hợp
~~~

Sau đó giải phóng reservation tương ứng. Không để vừa giữ hold cũ vừa tính lại toàn bộ khoản đã ghi Nợ vào phần bị trừ khả dụng.

### 21.2. Reservation hạn mức tín dụng

Giữ hạn mức tín dụng chưa làm dư nợ gốc tăng. Khi giải ngân:

~~~text
Nợ  Cho vay khách hàng
Có  Tiền gửi khách hàng hoặc tài khoản phải trả người thụ hưởng
~~~

Hạn mức đã dành được chuyển sang dư nợ/commitment đã sử dụng theo quy tắc hợp đồng. Nếu chỉ mới phê duyệt hoặc giữ hạn mức mà chưa giải ngân, không ghi nhận dư nợ đã giải ngân.

### 21.3. Reservation hạn mức thanh toán

Giữ hạn mức chuyển tiền ngày không tạo bút toán tiền gửi. Khi giao dịch được ghi Nợ hoặc thanh toán, cập nhật mức đã sử dụng trong sổ theo dõi hạn mức. Khi hủy trước thực hiện, giải phóng reservation.

### 21.4. Lãi và phí

Hold không mặc nhiên làm thay đổi cơ sở tính lãi. Cần theo sản phẩm xác định lãi dựa trên số dư sổ cái, số dư thực tế hay số dư khác. Phí chỉ ghi nhận khi sự kiện thu phí đạt điều kiện; không thu phí hai lần do retry hoặc gia hạn reservation.

## 22. Xử lý theo từng nghiệp vụ ngân hàng

### 22.1. Chuyển khoản nội bộ

Ngân hàng có thể giữ tiền và hạn mức khi lệnh chờ phê duyệt. Khi ghi sổ thành công, ghi Nợ tài khoản nguồn và ghi Có tài khoản đích trong journal cân bằng; chuyển hold thành posting. Nếu từ chối trước posting, giải phóng cả hai reservation.

### 22.2. Chuyển khoản liên ngân hàng

Nếu ghi Nợ khách ngay khi chấp nhận lệnh, đối ứng có thể là phải trả clearing. Khi đó không giữ thêm funds hold cùng số tiền đã ghi Nợ trên tài khoản khách. Hạn mức ngày có thể chuyển từ reservation sang mức đã sử dụng. Nếu chỉ mới giữ tiền và chưa ghi Nợ, tiếp tục hold cho đến khi có sự kiện ghi sổ hoặc hủy hợp lệ.

### 22.3. Giao dịch thẻ

Authorization thường tạo hold; capture xác định số tiền cuối. Nếu hold 2 triệu nhưng capture 1,9 triệu, ghi Nợ 1,9 triệu và release 100.000 đồng còn lại theo quy tắc. Reversal của authorization không được tạo thêm khoản hoàn tiền nếu hold đã được giải phóng.

### 22.4. ATM

Có thể giữ tiền trước khi ATM xác nhận nhả tiền. Nếu ATM nhả tiền, chuyển hold thành ghi Nợ. Nếu ATM không nhả tiền và có bằng chứng xác nhận, release hold. Nếu timeout chưa rõ ATM đã nhả tiền hay chưa, giữ Unknown Outcome và tra cứu journal, switch, dispenser/cash counter trước khi hoàn.

### 22.5. Giải ngân khoản vay

Giữ hạn mức cho đợt giải ngân đã được phê duyệt nhưng còn chờ chứng từ hoặc điều kiện. Chỉ ghi tăng dư nợ khi giải ngân thực tế theo hợp đồng. Nếu giải ngân một phần, chuyển phần đã giải ngân thành dư nợ và release phần không còn cam kết.

### 22.6. Thu nợ tự động

Batch thu nợ có thể giữ số dư trước thời điểm thu. Khi thu thành công, chuyển khoản giữ thành ghi Nợ và phân bổ gốc/lãi/phí. Nếu khách chủ động trả cùng kỳ trong lúc batch đang giữ, hai luồng phải tham chiếu cùng nghĩa vụ để không thu hai lần.

### 22.7. Tiền gửi có kỳ hạn

Khi khách yêu cầu tất toán hoặc tái tục, ngân hàng có thể giữ chỉ thị hoặc khóa thao tác trên khoản tiền gửi trong thời gian tính lãi/kiểm tra điều kiện. Không tự coi khoản tiền đã tất toán khi chưa có bút toán. Nếu lệnh chờ qua cutoff, ngày giá trị và lãi áp dụng theo hợp đồng.

### 22.8. Ngoại tệ

Nếu reservation bằng đồng tiền tài khoản nhưng lệnh bằng đồng tiền khác, cần xác định tỷ giá khóa, buffer và thời hạn báo giá. Nếu tỷ giá hết hiệu lực, tính lại số tiền cần giữ và yêu cầu khách xác nhận/phê duyệt lại khi quy tắc yêu cầu. Không âm thầm thay đổi số tiền quy đổi.

## 23. Phí, tỷ giá và buffer khi giữ tiền

Số tiền cần giữ có thể bao gồm:

- Tiền gốc.
- Phí do khách chịu.
- Thuế hoặc khoản thu hợp lệ.
- Buffer tỷ giá theo sản phẩm.
- Khoản dự phòng được hợp đồng cho phép.

Ví dụ khách chuyển 1.000 USD từ tài khoản VND. Nếu tỷ giá tạm tính là 25.000 VND/USD và buffer 1%, số tiền reservation minh họa là 25.250.000 VND trước phí. Khi tỷ giá được chốt, ngân hàng xác định số tiền thực tế và release phần dư hoặc yêu cầu bổ sung nếu thiếu theo điều kiện đã công bố.

Không giữ buffer không có căn cứ hoặc giữ quá số tiền khách đã chấp thuận. Thời điểm hết hiệu lực báo giá phải liên kết với thời hạn reservation.

## 24. Đối soát reservation

### 24.1. Đối soát funds hold

Đối chiếu:

- Tổng hold đang hiệu lực theo tài khoản.
- Tổng hold theo từng giao dịch.
- Số dư sổ cái.
- Số dư khả dụng.
- Các khoản capture/release.
- Hold hết hạn và hold qua ngày.
- Giao dịch đã posting nhưng hold chưa đóng.

### 24.2. Đối soát limit reservation

Đối chiếu:

- Hạn mức được duyệt.
- Mức đã sử dụng.
- Cam kết đã tính vào mức sử dụng.
- Reservation đang mở.
- Phần còn khả dụng.
- Hạn mức hết hiệu lực/tạm dừng.
- Giao dịch được thực hiện theo phiên bản hạn mức nào.

### 24.3. Đối soát với journal và settlement

Mỗi reservation đã capture phải liên kết được với journal. Mỗi lệnh thanh toán phải liên kết được với clearing/settlement hoặc trạng thái chờ có căn cứ. Không tất toán hold chỉ từ thông báo trên kênh nếu chưa có trạng thái tài chính tương ứng.

### 24.4. Ngoại lệ

- Hold còn tồn tại sau khi giao dịch đã Posted.
- Giao dịch bị từ chối nhưng reservation chưa release.
- Một chỉ thị tạo hai hold.
- Hai lệnh độc lập bị gộp thành một hold.
- Hạn mức đã chuyển sang mức sử dụng nhưng reservation vẫn còn.
- Reservation hết hạn trong khi kết quả thanh toán chưa rõ.
- Hạn mức ngày reset làm mất reservation chưa xử lý.
- Capture vượt số tiền giữ.
- Release lớn hơn phần chưa sử dụng.
- Số dư khả dụng không bằng số dư sổ cái trừ các khoản giữ/phong tỏa theo quy tắc.

Mỗi ngoại lệ phải có mã giao dịch, mã reservation, tài khoản/hạn mức, số tiền, đồng tiền, thời điểm, trạng thái, người phụ trách và thời hạn xử lý.

## 25. Tải cao, độ trễ và tính đúng của số dư

Khi số lượng lệnh tăng nhanh, reservation phải được tạo và giải phóng chính xác theo từng chỉ thị. Mục tiêu nghiệp vụ là không sử dụng trùng tiền/hạn mức, không giữ trùng do retry và không giải phóng sớm một khoản có thể đã được thực hiện.

### 25.1. Độ trễ cần theo dõi

Theo dõi riêng:

- Thời gian tiếp nhận đến khi tạo reservation.
- Thời gian cập nhật số dư khả dụng sau hold.
- Thời gian kiểm tra và dành hạn mức.
- Thời gian chờ phê duyệt.
- Thời gian từ gửi lệnh đến phản hồi đối tác.
- Thời gian từ capture đến posting.
- Thời gian từ reject/cancel đến release.
- Thời gian tra cứu và đóng Unknown Outcome.

Đo p50, p95, p99, tỷ lệ timeout, tỷ lệ reservation trùng, reservation quá hạn, capture vượt hold, release chậm và mismatch giữa sổ reservation với sổ cái/hạn mức. SLA phải do ngân hàng xác định theo kênh, sản phẩm và đối tác. Ví dụ mục tiêu nội bộ minh họa: p95 cập nhật số dư khả dụng sau khi giữ tiền dưới 2 giây; p95 cập nhật limit reservation dưới 2 giây; đây không phải chuẩn chung.

### 25.2. Không vượt số dư khi nhiều lệnh đồng thời

Nếu tài khoản có available 10 triệu và hai lệnh độc lập 8 triệu cùng đến, chỉ một lệnh được giữ đủ 8 triệu nếu không có thấu chi. Lệnh còn lại phải bị từ chối hoặc chờ theo chính sách. Không để cả hai cùng dùng số dư 10 triệu cũ.

### 25.3. Không vượt hạn mức khi nhiều lệnh đồng thời

Nếu hạn mức còn 15 triệu và hai lệnh 10 triệu cùng đến, tổng reservation không được vượt 15 triệu. Khi một lệnh chuyển thành mức đã sử dụng, reservation phải giảm tương ứng trong cùng chuyển đổi.

### 25.4. Retry không tạo reservation mới

Khi cùng một chỉ thị được gửi lại:

- Tra cứu Request ID/idempotency key.
- Trả reservation và trạng thái đã tồn tại.
- Không tạo thêm funds hold.
- Không tạo thêm limit hold.
- Không tăng số tiền đã sử dụng.
- Không gửi lại clearing với mã mới.

### 25.5. Timeout không tự release

Nếu timeout xảy ra sau khi gửi lệnh ra ngoài, trạng thái phải là Unknown Outcome cho đến khi có kết quả xác thực. Giữ reservation an toàn theo chính sách và tra cứu đối tác. Không tự giải phóng tiền/hạn mức rồi cho một lệnh mới dùng cùng phần đó.

### 25.6. Không giữ vô hạn

Để tránh khóa tiền/hạn mức quá lâu:

- Mỗi reservation có TTL và mục đích.
- Có cảnh báo gần hết hạn.
- Có gia hạn theo thẩm quyền.
- Có ngưỡng escalation.
- Có tra soát trước release nếu kết quả không rõ.
- Có báo cáo tuổi khoản và người phụ trách.

## 26. Mẫu dữ liệu theo dõi reservation

| Trường | Nội dung |
|---|---|
| Reservation ID | Mã khoản giữ |
| Original Request ID | Mã chỉ thị gốc |
| Idempotency Key | Khóa nhận diện retry |
| Bank Transaction ID | Mã giao dịch ngân hàng |
| Reservation Type | Funds, Transaction Limit, Credit Limit, Commitment |
| Customer/Account | Khách hàng/tài khoản |
| Limit ID/Facility ID | Mã hạn mức/hợp đồng |
| Amount/Currency | Số tiền và đồng tiền |
| Fee/FX Buffer | Phí và buffer tỷ giá |
| Reserved At | Thời điểm bắt đầu giữ |
| Expires At | Thời điểm hết hạn |
| Extended Until | Thời điểm sau gia hạn |
| Business Date | Ngày nghiệp vụ |
| Status | Reserved, Captured, Released, Expired, Unknown Outcome... |
| Captured Amount | Số tiền đã thực hiện |
| Released Amount | Số tiền đã giải phóng |
| Outstanding Reserved | Số tiền còn giữ |
| Approval Reference | Mã phê duyệt |
| Journal Reference | Mã bút toán khi capture |
| Clearing/Settlement Reference | Mã thanh toán |
| Release Reason | Lý do release |
| Owner | Đơn vị/người phụ trách |
| Reconciliation Status | Trạng thái đối soát |

Các giá trị cần thỏa mãn:

~~~text
Outstanding Reserved
= Original Reserved Amount
  - Captured Amount
  - Released Amount
~~~

Không để tổng captured + released vượt original reserved amount, trừ khi có reservation bổ sung riêng được phê duyệt.

## 27. Quy trình xử lý một reservation kéo dài

1. Nhận chỉ thị và cấp mã giao dịch gốc.
2. Xác thực khách hàng, quyền giao dịch và dữ liệu người hưởng.
3. Kiểm tra số dư khả dụng và hạn mức có hiệu lực.
4. Xác định loại reservation cần tạo và thời điểm bắt đầu.
5. Tạo funds hold và/hoặc limit reservation theo cùng chỉ thị gốc.
6. Lưu số tiền, đồng tiền, TTL, ngày nghiệp vụ và căn cứ.
7. Chuyển lệnh sang chờ phê duyệt/thực thi/clearing.
8. Theo dõi tiến độ và cảnh báo gần hết TTL.
9. Khi có kết quả, capture/post, partial capture, reject, cancel hoặc release.
10. Nếu timeout chưa rõ, chuyển Unknown Outcome và tra cứu journal/đối tác.
11. Gia hạn hoặc release theo thẩm quyền và bằng chứng.
12. Đối chiếu số dư khả dụng, hạn mức còn lại, journal và clearing.
13. Đóng reservation và lưu dấu vết.

Nếu một giao dịch cần cả funds hold và limit reservation, phải theo dõi hai khoản giữ như hai đối tượng liên quan cùng một giao dịch. Không đóng giao dịch khi một khoản đã được release nhưng khoản kia vẫn còn treo mà chưa có lý do.

## 28. Tiêu chí nghiệm thu nghiệp vụ

Các tiêu chí dưới đây kiểm tra giữ tiền và giữ hạn mức trong thời gian xử lý kéo dài. TTL, ngưỡng và SLA cụ thể phải được quy định theo từng sản phẩm.

### 28.1. Phân loại và tạo reservation

1. **Phân biệt:** Funds hold, limit reservation và posting có trạng thái riêng.
2. **Đối tượng:** Xác định đúng tài khoản, hạn mức, hợp đồng và chủ thể chịu tác động.
3. **Mã gốc:** Mỗi reservation liên kết Request ID/Bank Transaction ID.
4. **Số tiền:** Bao gồm đúng tiền gốc, phí và buffer hợp lệ.
5. **Đồng tiền:** Lưu đồng tiền reservation và quy tắc quy đổi.
6. **Thời điểm:** Ghi Reserved At, Expires At và ngày nghiệp vụ.
7. **Điều kiện:** Chỉ tạo reservation sau khi đủ điều kiện theo sản phẩm.
8. **Không trùng:** Cùng chỉ thị không tạo hai reservation cùng loại.

### 28.2. Số dư và hạn mức

9. **Ledger:** Hold không tự làm thay đổi số dư sổ cái.
10. **Available:** Funds hold làm giảm số dư khả dụng đúng số tiền.
11. **Limit available:** Reservation làm giảm hạn mức còn khả dụng đúng một lần.
12. **Tín dụng:** Giữ hạn mức chưa tự làm tăng dư nợ đã giải ngân.
13. **Cam kết:** Không tính trùng commitment và reservation trong mức sử dụng.
14. **Hạn mức dùng chung:** Tính reservation trên toàn phạm vi dùng chung.
15. **Thẩm quyền:** Phân biệt hạn mức giao dịch với ngưỡng phê duyệt nhân viên.
16. **Đồng thời:** Không chấp nhận tổng hold vượt số dư/hạn mức có hiệu lực.

### 28.3. Capture, partial và release

17. **Capture:** Chuyển hold thành posting/usage mà không trừ khả dụng hai lần.
18. **Partial capture:** Phần đã capture, còn giữ và release được tính riêng.
19. **Over-capture:** Phần vượt reservation phải kiểm tra và phê duyệt bổ sung.
20. **Release:** Chỉ giải phóng phần chưa sử dụng và đủ điều kiện.
21. **Reject:** Từ chối cuối cùng giải phóng đúng funds/limit reservation.
22. **Cancel:** Chỉ hủy khi luồng thanh toán cho phép; nếu đã gửi thì tra cứu/recall.
23. **Expiry:** Hết TTL phải kiểm tra trạng thái thực thi trước release.
24. **Gia hạn:** Có lý do, người duyệt, thời hạn mới và giới hạn gia hạn.

### 28.4. Retry, timeout và tải cao

25. **Retry cùng lệnh:** Trả reservation gốc, không giữ tiền/hạn mức lần hai.
26. **Hai lệnh độc lập:** Tạo reservation riêng và kiểm tra tổng số dư/hạn mức.
27. **Hai mã cùng ý định:** Tra cứu correlation trước khi tạo reservation mới.
28. **Unknown Outcome:** Timeout không tự được coi là thất bại hoặc căn cứ release.
29. **Độ trễ:** Có p50, p95, p99 cho tạo, cập nhật, capture và release reservation.
30. **Tính đúng số dư:** Không sử dụng số dư cũ để cấp reservation đồng thời.
31. **Tính đúng hạn mức:** Không để nhiều lệnh cùng sử dụng một phần hạn mức.
32. **Không giữ vô hạn:** Có TTL, cảnh báo, escalation và xử lý tuổi khoản.

### 28.5. Đối soát và dấu vết

33. **Journal:** Mọi reservation đã capture liên kết journal.
34. **Clearing:** Lệnh đã gửi có clearing/settlement reference hoặc trạng thái chờ có căn cứ.
35. **Hold register:** Tổng reservation khớp số dư hold theo tài khoản.
36. **Limit register:** Hạn mức được duyệt, đã dùng, đang giữ và còn lại khớp.
37. **EOD:** Reservation qua ngày được chuyển/giữ theo quy tắc, không mất khi reset hạn mức.
38. **Ngoại lệ:** Reservation trùng, quá hạn, thiếu kết quả hoặc release chậm có case owner.
39. **Thông báo:** Khách được thông báo đúng trạng thái giữ, ghi sổ, hủy hoặc chờ xác minh.
40. **Audit trail:** Lưu người tạo, người duyệt, thay đổi TTL, capture, release, lý do và bằng chứng.

## 29. Nguyên tắc vận hành xuyên suốt

Giữ tiền làm giảm số dư khả dụng trên tài khoản; giữ hạn mức làm giảm phần năng lực giao dịch hoặc tín dụng còn có thể sử dụng. Hai reservation có thể cùng tồn tại cho một giao dịch nhưng phải có mã, số tiền, thời hạn và trạng thái riêng. Cả hai đều khác với ghi Nợ/Có và settlement. Hạn mức thẩm quyền của approver cũng khác hạn mức giao dịch của khách hàng; không coi ngưỡng duyệt mỗi giao dịch là một khoản hạn mức tiêu dùng.

Khi giao dịch được thực hiện, phần reservation tương ứng phải chuyển thành posting hoặc mức đã sử dụng đúng một lần. Capture một phần chỉ giữ phần còn nghĩa vụ; phần không dùng phải được release theo quy tắc. Hết TTL, qua cutoff hoặc timeout không tự chứng minh giao dịch thất bại. Nếu kết quả chưa rõ, giữ Unknown Outcome, tra cứu mã gốc, journal và đối tác trước khi giải phóng tiền/hạn mức hoặc cho lệnh mới sử dụng lại.

Trong tải cao, ngân hàng phải kiểm soát đồng thời trên số dư và hạn mức dùng chung, đo p50/p95/p99 cho tạo/cập nhật/capture/release, theo dõi reservation quá hạn và bảo đảm retry cùng chỉ thị không tạo thêm khoản giữ. Đối soát cuối ngày phải nối được hold register, limit register, sổ phụ, GL, batch, clearing, settlement và các quyết định phê duyệt; mọi khoản còn treo phải có căn cứ, người phụ trách và thời hạn xử lý.
