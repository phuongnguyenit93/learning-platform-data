# Ảnh hưởng của biện pháp kiểm soát đến lệnh định kỳ và lô thanh toán

Lệnh định kỳ và lô thanh toán giúp khách hàng thực hiện nhiều khoản chi mà không phải tạo từng lệnh thủ công. Chúng cũng tạo ra rủi ro đặc thù: một lệnh định kỳ có thể tiếp tục chạy sau khi hành vi, thiết bị, tài khoản hoặc người thụ hưởng đã thay đổi; một tệp thanh toán có thể chứa hàng trăm hoặc hàng nghìn dòng, trong đó chỉ một số dòng bất thường. Kiểm soát gian lận phải đánh giá đúng từng lệnh, từng dòng và tổng lô, đồng thời giữ được khả năng thanh toán hợp lệ.

Biện pháp kiểm soát có thể làm giao dịch được chấp nhận, yêu cầu xác thực bổ sung, tạm giữ để xem xét, từ chối một dòng, tạm dừng một ủy nhiệm hoặc giữ toàn bộ lô. Mỗi quyết định có tác động khác nhau đến số dư khả dụng, số dư sổ cái, hạn mức, lịch chạy và nghĩa vụ với người nhận. Không được coi một cảnh báo rủi ro là bút toán ghi Nợ, cũng không được coi việc lệnh đã qua phê duyệt của khách hàng là bằng chứng giao dịch không có gian lận.

## 1. Phạm vi và khái niệm

### 1.1. Lệnh định kỳ

Lệnh định kỳ là chỉ thị được khách hàng thiết lập trước để thực hiện thanh toán theo lịch hoặc theo một điều kiện lặp lại. Có thể gặp:

- Lệnh chuyển tiền định kỳ giữa các tài khoản của cùng khách hàng.
- Lệnh chuyển tiền định kỳ đến người thụ hưởng cố định.
- Lệnh thanh toán hóa đơn tự động theo kỳ.
- Ủy nhiệm thu/trích nợ định kỳ do bên nhận khởi tạo trên cơ sở ủy quyền của khách hàng.
- Khoản thanh toán định kỳ cho nhà cung cấp hoặc dịch vụ đăng ký.

Phải phân biệt lệnh do khách hàng chủ động lập và lệnh thu do bên nhận khởi tạo dựa trên mandate. Ai được phép tạo lần chạy, số tiền có cố định hay thay đổi, và khách hàng có quyền hủy/sửa ở đâu phụ thuộc loại sản phẩm và thỏa thuận.

### 1.2. Lô thanh toán

Lô thanh toán là tập hợp nhiều chỉ thị được gửi cùng nhau, thường bằng tệp hoặc giao diện doanh nghiệp. Ví dụ: bảng lương, thanh toán nhà cung cấp, chi hoa hồng, hoàn tiền khách hàng, thanh toán đại lý hoặc các khoản chi theo hợp đồng.

Một lô có thể được xử lý theo một trong các mô hình:

- Toàn lô thành công hoặc toàn lô bị từ chối.
- Mỗi dòng được chấp nhận/từ chối độc lập.
- Tệp được kiểm tra toàn vẹn trước, sau đó từng dòng được kiểm tra rủi ro và điều kiện thanh toán.
- Lô cần phê duyệt tổng giá trị, đồng thời một số dòng cần kiểm soát bổ sung.

Ngân hàng và khách hàng phải thống nhất mô hình xử lý. Không được tự suy ra rằng một dòng lỗi sẽ làm hủy cả lô hoặc ngược lại.

### 1.3. Phân biệt các quyết định

| Quyết định | Câu hỏi được trả lời | Ví dụ |
|---|---|---|
| Xác thực/ủy quyền | Ai đã ra chỉ thị và họ có quyền không? | Khách hàng đã xác nhận mandate hoặc người ký file có quyền |
| Phê duyệt nghiệp vụ | Giao dịch có đủ phê duyệt theo thẩm quyền không? | Hai người ký theo mandate doanh nghiệp |
| Kiểm soát gian lận | Hành vi/giao dịch có dấu hiệu bất thường hoặc chiếm đoạt không? | Tài khoản nhận mới, thiết bị lạ, số tiền lệch hành vi |
| Kiểm tra điều kiện thanh toán | Có đủ số dư, hạn mức và điều kiện sản phẩm không? | Số dư khả dụng đủ, tài khoản không bị phong tỏa |
| Thực hiện và ghi sổ | Tiền đã được ghi Nợ/ghi Có hoặc chuyển qua clearing chưa? | Bút toán đã ghi Nợ tài khoản nguồn |
| Tra soát | Kết quả cuối cùng có rõ và khớp giữa các bên không? | Ngân hàng nhận chưa xác nhận ghi Có |

Một lệnh có thể được khách hàng xác thực và phê duyệt nhưng vẫn bị kiểm soát gian lận giữ lại. Ngược lại, điểm rủi ro thấp không thay thế chữ ký hoặc thẩm quyền còn thiếu.

## 2. Các thời điểm kiểm soát đối với lệnh định kỳ

Kiểm soát không nên chỉ chạy khi khách hàng tạo lệnh lần đầu. Rủi ro có thể thay đổi trước mỗi lần thanh toán.

| Thời điểm | Nội dung kiểm tra | Kết quả có thể |
|---|---|---|
| Tạo mandate/lệnh | Danh tính, quyền tạo, người nhận, tài khoản, tần suất, số tiền/giới hạn, ngày hiệu lực | Chấp nhận thiết lập, yêu cầu xác thực tăng cường hoặc từ chối |
| Sửa mandate | Người sửa, thay đổi người nhận/số tiền/tần suất/tài khoản nguồn, phiên bản điều khoản | Yêu cầu xác nhận lại hoặc phê duyệt độc lập |
| Trước mỗi lần chạy | Tình trạng mandate, tài khoản, người nhận, số tiền, hành vi gần đây, hạn mức và trạng thái phong tỏa | Cho chạy, xác thực bổ sung, giữ hoặc bỏ lần chạy |
| Khi gửi lệnh thanh toán | Chống gửi trùng, số dư khả dụng, hạn mức, danh sách kiểm soát và trạng thái đối tác | Gửi một lần, từ chối hoặc chuyển tra soát |
| Sau khi thực hiện | Đối chiếu ghi Nợ, ghi Có, clearing, hoàn tiền và khiếu nại | Đóng giao dịch hoặc mở hồ sơ điều tra |

Không nhất thiết yêu cầu khách hàng nhập lại OTP cho mọi kỳ nếu mandate hợp lệ và rủi ro thấp. Tuy nhiên, phải tái kiểm tra những điều kiện có thể thay đổi: tài khoản bị khóa, mandate hết hạn/hủy, người nhận bị thay đổi, số tiền vượt giới hạn, dấu hiệu chiếm đoạt hoặc rủi ro tăng đột biến.

## 3. Hồ sơ mandate và giới hạn của lệnh định kỳ

Hồ sơ mandate cần đủ dữ liệu để xác định giao dịch nào được phép tự động thực hiện:

- Mã mandate duy nhất và khách hàng/chủ tài khoản.
- Loại chỉ thị: khách hàng chủ động chuyển hay bên nhận khởi tạo trích nợ.
- Tài khoản nguồn và đồng tiền.
- Người thụ hưởng/đơn vị thu, tài khoản nhận và định danh đối tác.
- Số tiền cố định, số tiền tối đa hoặc công thức tính số tiền.
- Tần suất, ngày chạy, khoảng thời gian hiệu lực và ngày kết thúc.
- Số lần tối đa hoặc tổng giá trị lũy kế nếu có.
- Quy tắc xử lý ngày nghỉ, ngày không làm việc và kỳ bị bỏ lỡ.
- Điều kiện thông báo trước khi trích tiền nếu thỏa thuận yêu cầu.
- Cách sửa, tạm dừng, hủy và khôi phục mandate.
- Bằng chứng khách hàng đã chấp thuận và phiên bản điều khoản tại thời điểm chấp thuận.

Ví dụ mandate cho phép thanh toán tối đa 3 triệu đồng mỗi tháng cho nhà cung cấp X. Một lần thu 3,5 triệu không được tự động chấp nhận chỉ vì cùng người nhận và cùng tần suất. Phải kiểm tra giới hạn, lý do thay đổi, thỏa thuận mới và yêu cầu xác thực/phê duyệt.

Mandate không phải giấy phép vô hạn. Nó chỉ cho phép những giao dịch trong phạm vi, thời gian và điều kiện khách hàng đã đồng ý.

## 4. Dấu hiệu gian lận và tín hiệu rủi ro

Một tín hiệu đơn lẻ không đủ để kết luận gian lận. Cần kết hợp lịch sử, bối cảnh, dữ liệu khách hàng, kênh và trạng thái giao dịch.

### 4.1. Dấu hiệu trên lệnh định kỳ

- Người thụ hưởng hoặc tài khoản nhận vừa được thay đổi.
- Số tiền tăng bất thường so với các kỳ trước hoặc vượt mức tối đa.
- Tần suất bị thay đổi từ hàng tháng sang hàng ngày/tuần.
- Ngày chạy bị chuyển sang thời điểm khác thường.
- Mandate được tạo hoặc sửa ngay trước kỳ thanh toán lớn.
- Tài khoản nguồn có dấu hiệu bị chiếm quyền hoặc thay đổi thông tin xác thực gần đây.
- Nhiều lần thất bại, retry hoặc yêu cầu thay đổi liên tiếp.
- Cùng một tài khoản nhận xuất hiện trên nhiều khách hàng không có quan hệ hợp lý.
- Lệnh tiếp tục chạy sau khi khách hàng đã yêu cầu hủy/tạm dừng.
- Số tiền thực tế không khớp công thức, hóa đơn hoặc thông báo thu đã đăng ký.

### 4.2. Dấu hiệu trên lô thanh toán

- Tệp có chữ ký, mã phiên bản hoặc tổng kiểm tra không khớp.
- Số dòng hoặc tổng tiền khác với thông tin người lập khai báo.
- Có dòng trùng mã chỉ thị hoặc trùng tham chiếu thanh toán.
- Nhiều dòng mới chuyển đến cùng một người nhận không có căn cứ.
- Một dòng có số tiền lớn bất thường so với lịch sử hoặc hợp đồng.
- Lô được tải lại nhiều lần sau timeout nhưng trạng thái lô cũ chưa rõ.
- Tài khoản nhận thay đổi so với danh sách nhà cung cấp đã xác minh.
- Tỷ lệ dòng mới, dòng ngoài danh sách hoặc dòng bị sửa tăng đột biến.
- Tổng tiền lô tăng mạnh so với kỳ trước hoặc vượt hạn mức/ngân sách.
- Người tạo file, người ký và người tải file có quan hệ quyền không phù hợp.
- File bị thay đổi sau khi đã được phê duyệt.

### 4.3. Tín hiệu theo hành vi và bối cảnh

Ngân hàng có thể xem xét thiết bị/kênh, thời điểm, tần suất đăng nhập, lịch sử giao dịch, vị trí ở mức được phép, thay đổi thông tin bảo mật, mức độ mới của người thụ hưởng và quan hệ giữa các tài khoản. Những tín hiệu này chỉ hỗ trợ đánh giá rủi ro; không được dùng một mình để kết luận khách hàng gian lận.

Thông tin nhạy cảm và dữ liệu chống gian lận chỉ được dùng theo mục đích, quyền truy cập và chính sách bảo vệ dữ liệu của ngân hàng.

## 5. Mô hình quyết định kiểm soát

Ngân hàng có thể thiết kế nhiều mức phản ứng. Mức dưới đây là mô hình minh họa; ngưỡng thực tế phải được hiệu chỉnh theo dữ liệu, sản phẩm và khẩu vị rủi ro.

| Mức | Quyết định | Tác động đến lệnh | Tác động số dư/hạn mức |
|---|---|---|---|
| Thấp | Cho phép | Lệnh tiếp tục theo lịch | Chỉ giữ/ghi Nợ theo quy trình thanh toán thông thường |
| Trung bình | Yêu cầu xác thực bổ sung | Chờ khách hàng xác nhận qua kênh hợp lệ | Có thể chưa giữ tiền; nếu đã giữ phải hiển thị rõ |
| Cao | Tạm giữ để xem xét | Không gửi thanh toán cho đến khi có quyết định | Có thể giữ số dư khả dụng hoặc hạn mức theo chính sách |
| Rất cao | Từ chối lần chạy hoặc tạm dừng mandate/lô | Không thực hiện giao dịch bị chặn | Không ghi Nợ; giải phóng hold khi chắc chắn lệnh không thể thực hiện |
| Chưa rõ kết quả | Tra soát | Không gửi lại cùng lệnh; xác minh trạng thái gốc | Không ghi Nợ lần hai; không giải phóng hold nếu tiền có thể đã đi |

Quyết định có thể áp dụng ở cấp mandate, lần chạy, dòng thanh toán, toàn lô hoặc tài khoản. Phạm vi chặn phải tương ứng với bằng chứng. Một dòng bất thường không mặc nhiên chứng minh tất cả các dòng khác gian lận; tuy nhiên, nếu tệp không toàn vẹn hoặc chữ ký lô không hợp lệ, có thể phải giữ toàn bộ lô.

### 5.1. Điểm rủi ro không phải quyết định cuối cùng

Nếu sử dụng điểm rủi ro, cần quy định:

- Tín hiệu đầu vào và thời điểm dữ liệu được lấy.
- Ngưỡng phân loại và chủ sở hữu chính sách.
- Quyết định tương ứng với từng dải điểm.
- Cách xử lý tín hiệu thiếu hoặc dữ liệu lỗi.
- Cách nhân viên xem xét và ghi lý do override.
- Cách theo dõi tỷ lệ chặn nhầm và gian lận lọt qua.

Không ghi “điểm rủi ro cao” thành lý do duy nhất trong hồ sơ mà thiếu tín hiệu, quyết định và bằng chứng. Không dùng điểm số để thay thế quyền phê duyệt hoặc nghĩa vụ xác minh danh tính.

## 6. Ảnh hưởng của kiểm soát đến lịch chạy định kỳ

Kiểm soát gian lận có thể làm một lần chạy bị trì hoãn, bỏ qua, yêu cầu xác thực hoặc tạm dừng mandate. Cần xác định rõ hành vi theo từng kết quả:

| Kết quả kiểm soát | Xử lý kỳ hiện tại | Xử lý các kỳ sau |
|---|---|---|
| Cho phép | Chạy theo lịch | Tiếp tục lịch bình thường |
| Yêu cầu xác thực bổ sung | Chờ khách hàng xác nhận trong thời hạn | Tiếp tục nếu xác nhận thành công; nếu không, xử lý theo quy tắc hết hạn |
| Tạm giữ | Không gửi lệnh thanh toán trong khi xem xét | Có thể tiếp tục kỳ sau nếu mandate không bị tạm dừng và rủi ro được giải quyết |
| Bỏ qua kỳ | Không thu ở kỳ hiện tại | Chạy kỳ kế tiếp; không tự cộng dồn kỳ bỏ lỡ nếu mandate không cho phép |
| Tạm dừng mandate | Không chạy kỳ hiện tại | Không chạy kỳ sau cho đến khi được khôi phục hợp lệ |
| Hủy mandate | Dừng các lần chạy chưa thực hiện | Không tạo kỳ mới; giao dịch đã hoàn tất vẫn giữ lịch sử |
| Từ chối giao dịch | Không thực hiện lần chạy đó | Không mặc định hủy toàn bộ mandate nếu chỉ lỗi ở một lần chạy |

Nếu một kỳ bị bỏ qua do kiểm soát, khách hàng phải biết kỳ đó có được chạy bù hay không. Không tự động thu hai kỳ trong một lần nếu có thể làm số tiền vượt giới hạn hoặc gây trùng nghĩa vụ.

### 6.1. Không tự thay đổi lịch hoặc số tiền

Kiểm soát gian lận không được tự ý đổi ngày chạy, số tiền, người nhận hoặc tần suất của mandate. Nếu cần thay đổi, phải có chỉ thị và chấp thuận hợp lệ của khách hàng, sau đó áp dụng lại kiểm soát.

Nếu hệ thống cần dời lần chạy do ngày nghỉ, cut-off hoặc sự cố thanh toán, phải tuân theo quy tắc lịch đã công bố. Dời lịch không được làm phát sinh hai lần thu hoặc thay đổi nghĩa vụ mà khách hàng không biết.

## 7. Ví dụ lệnh định kỳ tăng số tiền bất thường

Khách hàng có mandate thanh toán hóa đơn 2.000.000 đồng vào ngày 10 hàng tháng, tối đa 2.500.000 đồng. Kỳ này bên thu gửi yêu cầu 2.400.000 đồng. Giao dịch nằm trong giới hạn nhưng cao hơn lịch sử thông thường.

Ngân hàng có thể:

1. Kiểm tra mandate còn hiệu lực và bên thu có đúng định danh đã đăng ký không.
2. Đối chiếu số tiền với thông báo hóa đơn nếu sản phẩm có dữ liệu này.
3. Đánh giá mức tăng so với các kỳ trước và các thay đổi bảo mật gần đây.
4. Nếu rủi ro trung bình, yêu cầu khách hàng xác nhận số tiền kỳ này.
5. Nếu khách hàng xác nhận hợp lệ, tiếp tục kiểm tra số dư/hạn mức và thực hiện.
6. Nếu không xác nhận trước thời hạn, bỏ qua kỳ hoặc xử lý theo điều khoản; không tự thu lại bằng lệnh mới.

Ví dụ số dư:

| Chỉ tiêu | Trước lần chạy | Sau khi giữ 2,4 triệu để chờ xác nhận |
|---|---:|---:|
| Số dư sổ cái | 12.000.000 | 12.000.000 |
| Khoản đang giữ | 0 | 2.400.000 |
| Số dư khả dụng | 12.000.000 | 9.600.000 |

Nếu khách hàng từ chối hoặc không xác nhận và lệnh bị hủy trước khi gửi đi, ngân hàng giải phóng 2,4 triệu đồng. Không ghi Nợ rồi tạo bút toán hoàn nếu thực tế chỉ có hold.

## 8. Ví dụ lệnh định kỳ có dấu hiệu chiếm quyền

Mandate đang chuyển 1.500.000 đồng mỗi tháng cho nhà cung cấp A. Trước ngày chạy, người thụ hưởng bị đổi sang tài khoản B và thông tin xác thực của khách hàng vừa được thay đổi.

Đây là thay đổi trọng yếu. Kiểm soát có thể:

- Tạm dừng mandate và không chạy kỳ hiện tại.
- Yêu cầu xác minh lại khách hàng qua kênh độc lập với phiên giao dịch đang nghi ngờ.
- Xác minh thay đổi người thụ hưởng và căn cứ thanh toán.
- Giữ lại lịch sử mandate cũ và tạo phiên bản mới sau khi được xác nhận.
- Chỉ khôi phục lịch khi đủ bằng chứng và phê duyệt theo chính sách.

Không chỉ thay tài khoản nhận trong mandate rồi tiếp tục dùng chấp thuận cũ. Nếu giao dịch đã được gửi đi trước khi phát hiện cảnh báo, phải tra soát trạng thái lệnh và dòng tiền; không tự gửi một lệnh đảo hoặc hoàn tiền khi chưa xác minh.

## 9. Kiểm soát lô thanh toán ở cấp tệp

Trước khi kiểm tra từng dòng, ngân hàng cần xác minh tệp và lệnh lô:

- Khách hàng/đơn vị gửi tệp có quyền sử dụng dịch vụ không.
- Người tải và người ký có đúng vai trò/mandate không.
- Tệp thuộc đúng định dạng, phiên bản và kỳ thanh toán.
- Chữ ký số hoặc cơ chế xác thực tệp còn hiệu lực.
- Mã lô, số dòng, tổng tiền và đồng tiền có khớp thông tin khai báo không.
- Tệp có bị thay đổi sau khi ký/phê duyệt không.
- Tệp đã được tiếp nhận trước đó chưa.
- Hạn mức lô và hạn mức lũy kế trong ngày có đủ không.

Nếu chữ ký không hợp lệ, checksum/tổng kiểm tra không khớp hoặc tệp bị sửa sau phê duyệt, không được xử lý từng dòng như một lô đã được chấp thuận. Phải giữ hoặc từ chối toàn bộ tệp theo quy tắc và yêu cầu khách hàng gửi lại phiên bản hợp lệ.

### 9.1. Phê duyệt phải gắn với phiên bản tệp

Phê duyệt lô phải gắn với dữ liệu đã được người duyệt xem:

- Mã lô và phiên bản tệp.
- Số dòng và tổng số tiền theo từng đồng tiền.
- Danh sách người nhận hoặc bản tổng hợp đủ để người duyệt xác định phạm vi.
- Mã kiểm tra toàn vẹn/chữ ký theo cơ chế ngân hàng.
- Người lập, người ký, thời điểm và quyền ký.
- Quyết định xử lý dòng lỗi và dòng được phép tách riêng.

Nếu tệp thay đổi sau khi ký, phê duyệt của phiên bản cũ không được áp dụng cho phiên bản mới. Không chấp nhận cùng tên file nhưng nội dung khác như thể đó là bản đã được duyệt.

## 10. Kiểm soát gian lận ở cấp từng dòng và toàn lô

Kiểm soát lô cần có hai lớp:

1. **Cấp lô:** tổng giá trị, số dòng, cấu trúc, chữ ký, kỳ thanh toán, tốc độ gửi, quan hệ với lịch sử và hạn mức.
2. **Cấp dòng:** người nhận, tài khoản, số tiền, mục đích, hóa đơn/hợp đồng, lịch sử, trạng thái người thụ hưởng và dấu hiệu bất thường.

Một lô có tổng tiền hợp lý vẫn có thể chứa một dòng gian lận. Một dòng riêng lẻ có thể bình thường nhưng tổng lô lại vượt xa hành vi hoặc hạn mức của doanh nghiệp.

| Kiểm soát | Cấp lô | Cấp dòng |
|---|---|---|
| Giá trị | Tổng tiền, đồng tiền, tổng theo ngày | Số tiền từng người nhận |
| Số lượng | Tổng số dòng, số người nhận mới | Số lần thanh toán tới một người nhận |
| Người thụ hưởng | Tỷ lệ người nhận mới và thay đổi danh sách | Tên, tài khoản, ngân hàng nhận, trạng thái xác minh |
| Hành vi | So với lô/kỳ trước | So với lịch sử người nhận và hợp đồng |
| Trùng lặp | Tệp/lô gửi lại, mã lô trùng | Mã chỉ thị, hóa đơn hoặc tham chiếu trùng |
| Thẩm quyền | Người ký, quorum, tổng giá trị được duyệt | Dòng có vượt ngưỡng riêng hoặc cần duyệt bổ sung |
| Hạn mức | Tổng lô và lũy kế khách hàng | Hạn mức người nhận/kênh/sản phẩm nếu áp dụng |
| Kết quả | Tỷ lệ dòng lỗi và giá trị bị giữ | Cho phép, xác thực, giữ, từ chối từng dòng |

### 10.1. Chọn phạm vi giữ: dòng hay toàn lô

Giữ riêng dòng phù hợp khi:

- Tệp toàn vẹn và chữ ký hợp lệ.
- Dữ liệu các dòng khác không bị ảnh hưởng.
- Chính sách cho phép xử lý từng dòng độc lập.
- Có thể bảo đảm không giải phóng một phần tệp làm sai tổng nghĩa vụ đã phê duyệt.

Giữ toàn lô phù hợp khi:

- Tệp hoặc chữ ký không toàn vẹn.
- Không xác định được người có quyền gửi/duyệt.
- Tổng tiền/số dòng không khớp dữ liệu đã ký.
- Có dấu hiệu chiếm quyền ở tài khoản doanh nghiệp hoặc quy trình phê duyệt.
- Nhiều dòng liên quan cùng một mẫu bất thường cần điều tra.

Không áp dụng giữ toàn lô chỉ vì một người nhận mới nếu chính sách cho phép cô lập dòng và không có dấu hiệu tệp bị xâm phạm. Ngược lại, không chỉ giữ một dòng khi có bằng chứng toàn bộ tệp bị thay đổi sau phê duyệt.

## 11. Ví dụ lô thanh toán nhà cung cấp

Doanh nghiệp gửi lô BATCH-2026-041 gồm 4 dòng, tổng 1,2 tỷ đồng:

| Dòng | Người nhận | Số tiền | Trạng thái dữ liệu |
|---|---|---:|---|
| 001 | Nhà cung cấp A | 400.000.000 | Đã xác minh, phù hợp lịch sử |
| 002 | Nhà cung cấp B | 300.000.000 | Đã xác minh, phù hợp hóa đơn |
| 003 | Nhà cung cấp C | 250.000.000 | Tài khoản nhận vừa thay đổi |
| 004 | Nhà cung cấp D | 250.000.000 | Đã xác minh, phù hợp lịch sử |
| **Tổng** | | **1.200.000.000** | |

Giả sử tệp và chữ ký lô hợp lệ, khách hàng đã phê duyệt tổng lô, và chính sách cho phép xử lý từng dòng. Kiểm soát có thể giữ riêng dòng 003 để xác minh tài khoản nhận, trong khi các dòng 001, 002 và 004 tiếp tục nếu các điều kiện còn lại đạt.

| Kết quả | Số dòng | Số tiền |
|---|---:|---:|
| Có thể tiếp tục xử lý | 3 | 950.000.000 |
| Tạm giữ để xác minh | 1 | 250.000.000 |
| Tổng lô ban đầu | 4 | 1.200.000.000 |

Nếu khách hàng đã giữ 1,2 tỷ đồng cho cả lô, phần 950 triệu được thực hiện sẽ chuyển thành ghi Nợ theo từng dòng; 250 triệu của dòng 003 tiếp tục giữ hoặc được giải phóng theo quyết định cuối cùng. Không được vừa giữ 1,2 tỷ cho toàn lô vừa tạo thêm hold 950 triệu cho ba dòng đã thực hiện.

Nếu chữ ký tệp không hợp lệ hoặc phát hiện nội dung file đã bị thay đổi sau phê duyệt, phải giữ toàn bộ lô. Việc tách ba dòng để thực hiện trong tình huống đó sẽ vượt phạm vi chỉ thị mà khách hàng đã xác nhận.

## 12. Tác động đến số dư, khoản giữ và hạn mức

Kiểm soát gian lận có thể trì hoãn giao dịch nhưng không được làm sai số dư. Cần phân biệt:

- Số dư sổ cái: chỉ thay đổi khi bút toán ghi sổ có hiệu lực.
- Số dư khả dụng: có thể giảm khi ngân hàng tạo hold hợp lệ.
- Hold của lệnh định kỳ: giữ tiền cho một lần chạy cụ thể.
- Hold của lô: có thể giữ tổng lô hoặc từng dòng theo mô hình xử lý.
- Hạn mức thanh toán: có thể bị giữ trước khi gửi lệnh.
- Hạn mức tín dụng: có thể bị chiếm dụng bởi dư nợ hoặc cam kết theo chính sách.

Ví dụ tài khoản có 1,5 tỷ đồng. Lô 1,2 tỷ được chấp nhận tiếp nhận và ngân hàng giữ đủ số tiền:

| Chỉ tiêu | Trước lô | Khi toàn lô đang chờ |
|---|---:|---:|
| Số dư sổ cái | 1.500.000.000 | 1.500.000.000 |
| Hold lô | 0 | 1.200.000.000 |
| Số dư khả dụng | 1.500.000.000 | 300.000.000 |

Nếu ba dòng 950 triệu được thực hiện và ghi Nợ, dòng 250 triệu tiếp tục chờ:

| Chỉ tiêu | Sau khi 950 triệu đã ghi Nợ |
|---|---:|
| Số dư sổ cái | 550.000.000 |
| Hold còn lại | 250.000.000 |
| Số dư khả dụng | 300.000.000 |

Khi dòng 003 bị từ chối và hold 250 triệu được giải phóng:

| Chỉ tiêu | Sau khi giải phóng |
|---|---:|
| Số dư sổ cái | 550.000.000 |
| Hold còn lại | 0 |
| Số dư khả dụng | 550.000.000 |

Không ghi Nợ 1,2 tỷ ngay từ lúc giữ lô rồi lại ghi Nợ 950 triệu khi thực hiện. Không giải phóng 250 triệu trước khi xác định dòng 003 không còn khả năng thanh toán.

## 13. Phân biệt retry với hai lệnh thanh toán hợp lệ

Đây là kiểm soát trọng yếu khi khách hàng tải lại tệp hoặc kênh gửi lại yêu cầu do timeout.

| Trường hợp | Dấu hiệu | Xử lý |
|---|---|---|
| Retry cùng lệnh định kỳ | Cùng mã mandate và mã lần chạy, cùng kỳ và nội dung | Một lần chạy; tra cứu trạng thái gốc; không tạo lần thu thứ hai |
| Hai kỳ định kỳ khác nhau | Hai kỳ/ngày đến hạn khác nhau, mỗi kỳ được mandate cho phép | Hai lần chạy độc lập; kiểm tra giới hạn và lịch |
| Retry cùng lô | Cùng mã lô/phiên bản tệp hoặc mã chống gửi trùng | Trả trạng thái lô gốc; không tạo thêm dòng hoặc hold |
| Hai lô độc lập | Hai mã lô và hai lần xác nhận/phê duyệt riêng | Xử lý riêng nếu cả hai hợp lệ và hạn mức đủ |
| Cùng người nhận, cùng số tiền, khác mã | Có thể là hai khoản thanh toán hợp lệ | Không tự gộp chỉ theo số tiền/người nhận |
| Cùng mã nhưng nội dung thay đổi | Số tiền, tài khoản hoặc dòng khác với bản gốc | Báo xung đột; yêu cầu phiên bản/lệnh mới và phê duyệt lại |
| Tệp gửi lại sau timeout nhưng lô gốc chưa rõ | Chưa biết lô cũ đã thực hiện dòng nào | Tra cứu lô gốc; không chạy lại toàn bộ tệp |

Ví dụ doanh nghiệp gửi file BATCH-01 gồm 100 dòng. Kênh timeout sau khi ngân hàng đã tiếp nhận và xử lý 60 dòng. Doanh nghiệp tải lại cùng file. Ngân hàng phải trả trạng thái của BATCH-01 và tiếp tục xử lý theo trạng thái từng dòng; không tạo 100 dòng mới hoặc ghi Nợ lại 60 dòng đã hoàn tất.

Sau đó doanh nghiệp tạo BATCH-02 với 100 chỉ thị mới, dù có một số dòng cùng số tiền và cùng người nhận với BATCH-01. Nếu có hai lần xác nhận và hai mã lô độc lập, ngân hàng phải kiểm tra từng lô như chỉ thị riêng. Không tự loại bỏ các dòng BATCH-02 chỉ vì trùng số tiền hoặc người nhận.

Khóa chống gửi trùng nên dựa trên định danh lệnh/lần chạy/lô và phiên bản nội dung. Các dấu hiệu tương đồng như số tiền, tài khoản, ngày và người nhận chỉ dùng để phát hiện cần xem xét, không đủ để kết luận hai lệnh là một.

## 14. Xử lý khi khách hàng sửa hoặc hủy lệnh định kỳ

Mọi thay đổi có thể ảnh hưởng quyền trích tiền cần được lưu thành phiên bản:

| Thay đổi | Kiểm soát cần áp dụng |
|---|---|
| Đổi người thụ hưởng/tài khoản nhận | Xác minh người nhận mới và yêu cầu xác nhận lại mandate |
| Tăng số tiền hoặc nâng mức tối đa | Kiểm tra thẩm quyền, giới hạn và xác nhận khách hàng |
| Giảm số tiền | Ghi phiên bản mới; bảo đảm lần chạy tiếp theo dùng số tiền mới |
| Tăng tần suất | Đánh giá số lần thu và tổng giá trị lũy kế |
| Đổi tài khoản nguồn | Xác minh quyền sử dụng tài khoản mới và số dư/hạn mức |
| Đổi ngày chạy | Kiểm tra không tạo hai lần thu trong cùng kỳ |
| Tạm dừng | Không tạo lần chạy mới trong thời gian tạm dừng |
| Hủy | Chặn các lần chạy chưa gửi; tra soát nếu lần hiện tại đã gửi đi |

Nếu khách hàng hủy mandate sau khi lệnh của kỳ hiện tại đã được gửi sang đối tác, hủy mandate chỉ ngăn các kỳ tương lai theo quy tắc. Giao dịch đang xử lý cần được tra soát riêng; không giả định lệnh hiện tại tự động bị hủy.

## 15. Xử lý khi một dòng trong lô bị nghi ngờ

Khi một dòng bị giữ, cần lưu:

- Mã lô, phiên bản tệp và số thứ tự dòng.
- Mã chỉ thị/dòng thanh toán và mã tham chiếu gốc.
- Người thụ hưởng, tài khoản nhận và trạng thái xác minh.
- Số tiền, đồng tiền, hóa đơn/hợp đồng tham chiếu.
- Tín hiệu rủi ro và thời điểm phát hiện.
- Quyết định giữ/từ chối/yêu cầu xác thực và người có thẩm quyền.
- Tác động hold/hạn mức và các dòng đã được thực hiện.
- Kết quả xác minh, bằng chứng và thời hạn xử lý.

Nếu dòng bị giữ được xác minh hợp lệ, có thể giải phóng để tiếp tục nếu lô còn hiệu lực và khách hàng chưa hủy. Nếu bị từ chối, ghi nhận trạng thái dòng và giải phóng khoản giữ đúng phần tiền của dòng đó. Không thay đổi tổng lô đã duyệt mà không lưu phiên bản và sự chấp thuận cần thiết.

## 16. Phân bổ kết quả của lô và thông báo cho khách hàng

Khách hàng cần nhận được kết quả ở cả cấp lô và cấp dòng:

| Cấp lô | Cấp dòng | Thông tin cần thể hiện |
|---|---|---|
| Đã tiếp nhận | Chờ xử lý | Mã lô, số dòng, tổng tiền, thời điểm nhận |
| Đang kiểm tra | Đang kiểm tra rủi ro | Trạng thái tệp và thời gian cập nhật |
| Xử lý một phần | Một số dòng hoàn tất, một số dòng chờ/từ chối | Số dòng và số tiền theo từng trạng thái |
| Hoàn tất | Các dòng đã ghi nhận kết quả cuối | Tổng tiền thực hiện, phí và tham chiếu |
| Có ngoại lệ | Dòng bị giữ/tra soát | Mã dòng, số tiền bị giữ, lý do có thể công bố và bước tiếp theo |
| Bị từ chối | Toàn lô không được chấp nhận | Lý do cấp lô và tình trạng hold/hạn mức |

Không chỉ gửi thông báo “Lô thành công” nếu vẫn còn dòng đang tra soát. Có thể dùng “Đã xử lý một phần” và thể hiện tổng số dòng/tiền hoàn tất, đang giữ và bị từ chối.

Thông tin lý do phải đủ để khách hàng hành động nhưng không tiết lộ ngưỡng phát hiện, tín hiệu chống gian lận nhạy cảm hoặc cách né kiểm soát. Ví dụ có thể thông báo “Cần xác minh tài khoản nhận” thay vì nêu chi tiết quy tắc nội bộ.

## 17. Bút toán minh họa

Bút toán cụ thể phụ thuộc sơ đồ tài khoản và cách ngân hàng giữ tiền. Các ví dụ sau chỉ mô tả quan hệ giữa số dư khách hàng và trạng thái thanh toán.

### 17.1. Lệnh định kỳ được giữ tiền

Giả sử ngân hàng giữ 2,4 triệu đồng trước khi khách hàng xác nhận:

- Số dư sổ cái không đổi.
- Số dư khả dụng giảm 2,4 triệu.
- Lịch sử có khoản hold liên kết với mã mandate và mã lần chạy.
- Chưa ghi nhận bút toán chuyển tiền hoàn tất.

Nếu khách hàng xác nhận và lệnh được gửi đi, khoản hold được chuyển thành bút toán ghi Nợ theo quy trình. Nếu khách hàng từ chối và lệnh bị hủy trước khi gửi, giải phóng hold; không ghi một bút toán hoàn tiền khi chưa có bút toán ghi Nợ.

### 17.2. Ghi Nợ khi thực hiện một khoản thanh toán

Giả sử ngân hàng ghi Nợ tài khoản khách hàng 2,4 triệu và chuyển sang clearing:

| Tài khoản kế toán | Nợ | Có |
|---|---:|---:|
| Tiền gửi thanh toán khách hàng | 2.400.000 | |
| Tài khoản thanh toán/clearing chuyển tiền | | 2.400.000 |

Nếu trước đó đã giữ 2,4 triệu, khi ghi Nợ phải tiêu thụ khoản hold đó. Không giảm số dư khả dụng thêm lần nữa do cùng một khoản tiền.

### 17.3. Một dòng lô bị từ chối trước khi ghi Nợ

Nếu dòng 003 bị giữ 250 triệu nhưng chưa ghi Nợ, sau khi từ chối:

- Giải phóng hold 250 triệu.
- Không ghi Có tiền gửi khách hàng như một khoản hoàn tiền.
- Giữ trạng thái từ chối và lý do xử lý ở cấp dòng.
- Các dòng đã thực hiện vẫn giữ nguyên bút toán.

### 17.4. Dòng đã ghi Nợ bị trả lại

Nếu một dòng đã ghi Nợ 250 triệu và sau đó ngân hàng nhận trả tiền:

| Tài khoản kế toán | Nợ | Có |
|---|---:|---:|
| Tài khoản thanh toán/clearing nhận hoàn | 250.000.000 | |
| Tiền gửi thanh toán khách hàng | | 250.000.000 |

Đây là bút toán hoàn/return, khác với giải phóng hold. Dòng hoàn phải liên kết với chỉ thị gốc và không làm cho dòng gốc biến mất khỏi lịch sử.

## 18. Quản lý ngoại lệ và xem xét thủ công

Nhân viên kiểm soát cần có đủ thông tin để đưa ra quyết định nhất quán:

- Tín hiệu nào kích hoạt cảnh báo và thời điểm phát hiện.
- Mandate hoặc lô nào bị ảnh hưởng.
- Dữ liệu trước và sau thay đổi.
- Lịch sử giao dịch và hành vi liên quan trong phạm vi được phép.
- Số tiền, đồng tiền, người nhận và tác động số dư/hạn mức.
- Bằng chứng khách hàng xác nhận hoặc phủ nhận.
- Kết quả kiểm tra với bên thu/đơn vị nhận nếu cần.
- Người xem xét, người phê duyệt override và lý do.
- Thời hạn xử lý, thông báo khách hàng và kết quả cuối.

Kết quả xem xét có thể là cho phép, yêu cầu khách hàng xác thực, giữ thêm để xác minh, từ chối lần chạy, tạm dừng mandate hoặc khóa quy trình lô theo thẩm quyền. Không được tự mở khóa chỉ vì khách hàng gọi điện nếu chưa hoàn tất bước xác minh danh tính.

## 19. False positive và trải nghiệm khách hàng

Kiểm soát quá chặt có thể làm chậm tiền lương, thanh toán nhà cung cấp hoặc hóa đơn thiết yếu. Kiểm soát quá lỏng có thể cho phép tài khoản bị chiếm quyền tiếp tục gửi tiền.

Ngân hàng nên theo dõi:

- Tỷ lệ lệnh định kỳ bị giữ/từ chối theo sản phẩm và phân khúc.
- Tỷ lệ cảnh báo được xác nhận là gian lận.
- Tỷ lệ cảnh báo được giải tỏa sau xác minh.
- Thời gian xử lý trung vị, p95 và p99.
- Tỷ lệ bỏ lỡ kỳ thanh toán do chờ xác thực.
- Tỷ lệ thanh toán trùng hoặc khiếu nại do retry.
- Tỷ lệ lô xử lý một phần và số dòng bị giữ.
- Tác động của kiểm soát đến thời gian trả lương/thanh toán đúng hạn.

Không dùng tỷ lệ chặn cao làm thước đo duy nhất của hiệu quả. Cần cân bằng gian lận ngăn được, cảnh báo đúng, giao dịch hợp lệ bị cản trở và thời gian xử lý.

## 20. Tải cao, độ trễ và tính đúng của số dư

Lệnh định kỳ thường chạy đồng loạt vào đầu tháng/cuối tháng; lô thanh toán có thể gồm hàng nghìn dòng. Kiểm soát phải hoàn thành trong thời gian cam kết mà không làm mất hoặc nhân đôi giao dịch.

Các yêu cầu nghiệp vụ:

- Đo p95/p99 từ lúc nhận lệnh/lô đến khi có quyết định kiểm soát.
- Đo riêng thời gian xác thực bổ sung, xem xét thủ công và gửi thanh toán.
- Đặt SLA cho lệnh định kỳ, lô nhỏ, lô lớn và lô có ngoại lệ.
- Tái kiểm tra số dư/hạn mức ngay trước khi ghi Nợ hoặc giải phóng lệnh.
- Mỗi lần chạy định kỳ có mã riêng gắn với mandate và kỳ thanh toán.
- Mỗi dòng lô có mã chỉ thị riêng; trạng thái dòng không bị ghi đè bởi trạng thái tổng lô.
- Retry cùng mã không tạo thêm hold, lần phê duyệt hoặc bút toán.
- Hai lệnh độc lập có mã riêng phải được xử lý riêng, kể cả khi cùng người nhận và số tiền.
- Nếu một dòng bị giữ, tổng hold phải phản ánh đúng phạm vi bị giữ, không giữ trùng cả lô và dòng.
- Khi lệnh đã gửi nhưng kết quả chưa rõ, phải tra soát mã gốc trước khi gửi lại hoặc giải phóng hold.
- Các lần chạy bị bỏ qua, dời lịch hoặc chạy bù phải được ghi nhận để tránh thu hai kỳ.

Tốc độ xử lý không được làm giảm tính đúng của số dư, tính toàn vẹn tệp, tính duy nhất của lần chạy hoặc quyền xác nhận của khách hàng.

## 21. Đối soát cuối ngày

Đối soát cần liên kết mandate/lô, lần chạy/dòng thanh toán, quyết định kiểm soát, bút toán và kết quả đối tác.

1. Mandate đang hiệu lực, đã sửa, tạm dừng hoặc hủy.
2. Các lần chạy đến hạn, đã chạy, bị bỏ qua, dời lịch hoặc chạy bù.
3. Mã lần chạy, mã lệnh và trạng thái retry.
4. Tệp/lô đã nhận, phiên bản, chữ ký, số dòng và tổng tiền.
5. Kết quả kiểm soát ở cấp lô và cấp dòng.
6. Các dòng được phép, xác thực bổ sung, giữ, từ chối hoặc tra soát.
7. Hold và hạn mức đã giữ, đã tiêu thụ hoặc đã giải phóng.
8. Bút toán ghi Nợ/ghi Có, clearing, return, reversal và hoàn tiền.
9. Phí và đồng tiền theo từng dòng/lô.
10. Các thay đổi người nhận, số tiền, tần suất, tài khoản nguồn và quyền ký.
11. Các cảnh báo, quyết định override, người xử lý và bằng chứng.
12. Các giao dịch chưa rõ kết quả, người phụ trách và hạn xử lý.

Tổng tiền lô phải đối chiếu được với tổng các dòng đã thực hiện, đang chờ, bị từ chối và phần chênh lệch được giải thích. Không được chỉ đối chiếu tổng tiền đầu vào với một bút toán tổng mà không truy được từng dòng.

## 22. Tiêu chí nghiệm thu nghiệp vụ

| Mã | Tình huống kiểm tra | Kết quả mong đợi |
|---|---|---|
| FC-01 | Khách hàng tạo mandate định kỳ | Lưu chủ tài khoản, người nhận, tài khoản nguồn, số tiền/giới hạn, tần suất, thời hạn và bằng chứng chấp thuận. |
| FC-02 | Mandate đã hết hạn hoặc bị hủy | Không tạo lần chạy mới; lịch sử mandate và các giao dịch đã thực hiện vẫn được giữ. |
| FC-03 | Số tiền lần chạy vượt mức tối đa trong mandate | Không tự động thanh toán; yêu cầu xác nhận/sửa mandate theo thẩm quyền hoặc từ chối lần chạy. |
| FC-04 | Người thụ hưởng của mandate thay đổi | Xác minh người nhận mới, tạo phiên bản mandate mới và yêu cầu xác nhận lại khi chính sách quy định. |
| FC-05 | Tần suất mandate bị tăng | Đánh giá lại số lần và tổng giá trị; không áp dụng thay đổi nếu thiếu chấp thuận hợp lệ. |
| FC-06 | Thông tin xác thực khách hàng vừa thay đổi và lần chạy có rủi ro cao | Có thể tạm giữ/yêu cầu xác thực độc lập; không khẳng định giao dịch đã ghi Nợ. |
| FC-07 | Lần chạy định kỳ có rủi ro thấp và mandate hợp lệ | Cho phép theo lịch sau khi kiểm tra số dư/hạn mức và điều kiện hiện hành. |
| FC-08 | Lần chạy cần xác thực bổ sung | Giữ trạng thái chờ; chỉ tiếp tục sau xác thực hợp lệ trong thời hạn. |
| FC-09 | Khách hàng không xác nhận trước thời hạn | Bỏ qua/từ chối kỳ theo quy tắc; không tự chạy bù hoặc thu hai kỳ. |
| FC-10 | Khách hàng hủy mandate khi lệnh kỳ hiện tại đã gửi đi | Ngăn kỳ tương lai; tra soát lệnh hiện tại theo trạng thái gốc, không giả định đã hủy. |
| FC-11 | Mandate bị tạm dừng do cảnh báo | Không chạy các kỳ trong thời gian tạm dừng; chỉ khôi phục sau khi được xác minh/phê duyệt. |
| FC-12 | Tài khoản nguồn bị phong tỏa trước ngày chạy | Không ghi Nợ trái điều kiện; xử lý lần chạy theo trạng thái tài khoản và quy tắc sản phẩm. |
| FC-13 | Số dư không đủ vào ngày chạy | Không ghi Nợ vượt số dư/hạn mức; áp dụng số lần retry và thông báo theo quy tắc, không retry vô hạn. |
| FC-14 | Cùng mã mandate và mã lần chạy được gửi lại | Chỉ một lần chạy; không tạo thêm hold hoặc bút toán ghi Nợ. |
| FC-15 | Hai kỳ định kỳ khác nhau đến hạn | Xử lý riêng từng kỳ, kiểm tra giới hạn lũy kế và không gộp thành retry. |
| FC-16 | Tệp lô có chữ ký không hợp lệ | Giữ/từ chối toàn bộ tệp theo chính sách; không xử lý các dòng như đã được phê duyệt. |
| FC-17 | Tệp bị thay đổi sau khi ký | Phê duyệt của phiên bản cũ mất hiệu lực; yêu cầu tệp và phê duyệt mới. |
| FC-18 | Số dòng/tổng tiền trong tệp khác khai báo | Không giải phóng lô; báo sai lệch và yêu cầu xác minh. |
| FC-19 | Cùng mã lô/phiên bản tệp được tải lại do timeout | Trả trạng thái lô gốc; không tạo thêm dòng hoặc giữ tiền lần hai. |
| FC-20 | Hai lô độc lập có mã và phê duyệt riêng | Xử lý riêng; không loại bỏ dòng chỉ vì cùng số tiền/người nhận với lô trước. |
| FC-21 | Một dòng có tài khoản nhận vừa thay đổi, các dòng khác hợp lệ | Nếu mô hình cho phép xử lý từng dòng và tệp toàn vẹn, chỉ giữ dòng rủi ro; các dòng khác tiếp tục theo điều kiện. |
| FC-22 | Chữ ký/tính toàn vẹn của cả tệp không hợp lệ | Giữ toàn bộ lô; không tách dòng để thực hiện. |
| FC-23 | Tổng giá trị lô vượt hạn mức | Không giải phóng lô; yêu cầu phê duyệt bổ sung hoặc giảm phạm vi theo chỉ thị mới. |
| FC-24 | Một dòng vượt ngưỡng riêng | Áp dụng kiểm soát/phê duyệt bổ sung cho dòng hoặc toàn lô theo ma trận. |
| FC-25 | Nhiều dòng có dấu hiệu chia nhỏ cùng nghĩa vụ | Đánh giá tổng giá trị liên quan theo quy tắc; không cho né ngưỡng. |
| FC-26 | Một dòng bị giữ sau khi các dòng khác đã ghi Nợ | Trạng thái lô là xử lý một phần; số tiền và số dòng theo từng trạng thái khớp bút toán. |
| FC-27 | Dòng bị từ chối khi chỉ có hold, chưa ghi Nợ | Giải phóng hold; không tạo bút toán hoàn tiền. |
| FC-28 | Dòng đã ghi Nợ được ngân hàng nhận trả lại | Ghi nhận return/hoàn có liên kết; không xóa bút toán và lịch sử gốc. |
| FC-29 | Hai dòng độc lập cùng số tiền và người nhận | Không tự gộp; mỗi dòng có mã chỉ thị và kết quả riêng. |
| FC-30 | Lô bị gửi lại khi một số dòng đã hoàn tất, một số dòng còn pending | Tra cứu trạng thái từng dòng của lô gốc; không chạy lại các dòng đã hoàn tất. |
| FC-31 | Một lần chạy bị bỏ qua do kiểm soát | Ghi rõ kỳ bị bỏ qua; chỉ chạy bù nếu mandate/quy tắc cho phép và không vượt giới hạn. |
| FC-32 | Hold toàn lô và hold từng dòng cùng tồn tại | Tổng hold không bị tính trùng; khi thực hiện dòng, chỉ tiêu thụ đúng phần hold tương ứng. |
| FC-33 | Khách hàng thay đổi tài khoản nguồn hoặc người nhận | Kiểm tra lại quyền, số dư/hạn mức và rủi ro; yêu cầu xác nhận theo chính sách. |
| FC-34 | Cảnh báo được nhân viên override | Có người duyệt độc lập, lý do, bằng chứng, phạm vi và thời điểm; lưu lịch sử quyết định ban đầu. |
| FC-35 | Nhiều lệnh định kỳ và lô thanh toán chạy đồng thời | Giữ và kiểm tra trên số dư/hạn mức mới nhất; không cho sử dụng vượt hoặc ghi Nợ trùng. |
| FC-36 | Giao dịch đã gửi đi nhưng kết quả đối tác chưa rõ | Giữ trạng thái tra soát, mã tham chiếu và người phụ trách; không gửi lại hoặc giải phóng hold theo suy đoán. |
| FC-37 | Giờ cao điểm có hàng nghìn dòng trong lô | Đo p95/p99 cho tiếp nhận, kiểm soát và cập nhật trạng thái; không mất dòng hoặc tạo bản ghi trùng. |
| FC-38 | Đối soát cuối ngày có dòng đang chờ | Có mã lô/dòng, số tiền, trạng thái tiền/ghi sổ, hold, bằng chứng, người xử lý và hạn xử lý. |

Ảnh hưởng của biện pháp kiểm soát đến lệnh định kỳ và lô thanh toán được quản lý đúng khi mandate chỉ cho phép giao dịch trong phạm vi khách hàng đã chấp thuận; mỗi kỳ và mỗi dòng được đánh giá theo trạng thái mới nhất; tệp được bảo vệ theo phiên bản đã ký; quyết định giữ/từ chối có phạm vi phù hợp; số dư và hạn mức chỉ thay đổi theo hold hoặc bút toán thực tế; retry không tạo lần thu thứ hai; hai lệnh độc lập vẫn được ghi nhận riêng; và mọi ngoại lệ có bằng chứng, người xử lý cùng kết quả đối soát.
