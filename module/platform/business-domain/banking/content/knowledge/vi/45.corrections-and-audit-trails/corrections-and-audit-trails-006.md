# Giao dịch đã được hoàn nhưng tiếp tục nhận kết quả từ bên ngoài

Trong hoạt động thanh toán, ngân hàng có thể hoàn tiền cho khách hàng khi giao dịch ở trạng thái chưa rõ kết quả, bị từ chối hoặc đã nhận thông báo trả lại. Sau khi khoản hoàn đã được ghi Có, hệ thống vẫn có thể nhận kết quả từ ngân hàng nhận, trung tâm thanh toán, ngân hàng đại lý hoặc đối tác. Kết quả đến muộn có thể xác nhận giao dịch gốc đã quyết toán, xác nhận tiền đã trả lại, hoặc mâu thuẫn với trạng thái ngân hàng đang lưu.

Đây là tình huống cần kiểm soát chặt vì ngân hàng có thể đã ghi Có khách hàng trong khi tiền thực tế đã rời tài khoản thanh toán; hoặc khách hàng đã được hoàn tiền một lần nhưng thông điệp trả lại tiếp tục được gửi lại. Nếu xử lý như một giao dịch mới, ngân hàng có thể ghi Có hai lần, ghi Nợ khách hàng sai, đảo nhầm bút toán hoặc làm lệch clearing và sổ cái.

Nguyên tắc nghiệp vụ là tách riêng **trạng thái giao dịch gốc**, **trạng thái hoàn tiền cho khách hàng** và **dòng tiền thực tế với bên ngoài**. Kết quả đến muộn phải được liên kết với giao dịch gốc, kiểm tra thời điểm sự kiện và bằng chứng quyết toán trước khi điều chỉnh số dư. Không xóa lịch sử hoàn tiền và không tự động ghi Nợ lại khách hàng chỉ vì nhận được một thông điệp success.

## 1. Phạm vi và mục tiêu kiểm soát

Tình huống áp dụng khi:

- Ngân hàng đã ghi Có hoàn tiền cho khách hàng nhưng sau đó nhận được thông báo từ bên ngoài về trạng thái giao dịch gốc.
- Ngân hàng đã đánh dấu giao dịch trả lại và hoàn khách hàng, nhưng sau đó nhận thông điệp xác nhận giao dịch đã quyết toán.
- Ngân hàng đã hoàn tiền tạm thời vì timeout/pending/unknown, sau đó statement cho thấy tiền đã chuyển thành công.
- Một thông điệp return/refund đã được xử lý nhưng đối tác gửi lại cùng kết quả qua file hoặc API.
- Giao dịch được hoàn một phần, nhưng sau đó nhận kết quả quyết toán/return cho phần còn lại.
- Ngân hàng nhận thông tin từ hai nguồn bên ngoài có trạng thái hoặc số tiền mâu thuẫn.
- Kết quả đến sau cut-off, sau khi batch đã đóng hoặc sau khi kỳ kế toán đã khóa.

Mục tiêu kiểm soát:

1. Không ghi Có hoàn tiền lần hai cho cùng một phần nghĩa vụ.
2. Không ghi Nợ lại khách hàng khi chưa xác minh giao dịch gốc thực sự đã quyết toán và ngân hàng có căn cứ thu hồi.
3. Không ghi nhận tiền return là đã về nếu mới chỉ có thông điệp thông báo.
4. Giữ liên kết giữa chỉ thị gốc, bút toán gốc, bút toán hoàn, thông điệp ngoài, settlement và bút toán điều chỉnh.
5. Phân biệt thông điệp đến muộn với sự kiện thực tế xảy ra muộn.
6. Bảo toàn lịch sử, bằng chứng, người phê duyệt và tác động số dư qua từng lần sửa.

## 2. Phân biệt giao dịch gốc, hoàn tiền và kết quả bên ngoài

| Đối tượng | Ý nghĩa | Ví dụ trạng thái |
|---|---|---|
| Giao dịch gốc | Chỉ thị thanh toán ban đầu của khách hàng. | Submitted, pending, settled, rejected, returned. |
| Hoàn tiền khách hàng | Khoản ngân hàng ghi Có lại cho khách hàng theo return thực nhận, chính sách tạm hoàn hoặc quyết định bồi hoàn. | Refund requested, provisional credit, credited, reversed/recovered. |
| Kết quả bên ngoài | Thông điệp hoặc bằng chứng do ngân hàng nhận, hệ thống thanh toán, đại lý hoặc đối tác cung cấp. | Accepted, settled, credited, rejected, return initiated, returned. |
| Dòng tiền settlement | Tiền thực tế được ghi Nợ/Ghi Có tại tài khoản thanh toán hoặc tài khoản đại lý. | Debit/credit trên statement, settlement confirmation. |
| Hồ sơ tra soát | Vụ việc theo dõi sai lệch hoặc kết quả chưa rõ. | Open, investigating, pending counterparty, resolved, closed. |

Một giao dịch có thể có trạng thái gốc là settled, trạng thái hoàn tiền khách hàng là credited và hồ sơ thu hồi là open cùng lúc. Đây không phải mâu thuẫn nếu ngân hàng đã tạm hoàn cho khách hàng trong khi đang xử lý rủi ro giao dịch gốc đã thành công.

Không dùng một trường trạng thái duy nhất để biểu diễn cả ba đối tượng. Nếu chỉ có SUCCESS hoặc REFUNDED, người vận hành có thể hiểu nhầm rằng giao dịch gốc đã bị hủy hoặc tiền đã quay về dù thực tế chỉ có khoản tín dụng tạm thời cho khách hàng.

## 3. Các loại hoàn tiền phải phân biệt

### 3.1. Hoàn do tiền đã thực sự quay về

Ngân hàng đã nhận tiền return/refund vào tài khoản settlement hoặc có căn cứ ghi nhận khoản phải nhận theo quy tắc tuyến. Khoản hoàn khách hàng được liên kết với số tiền thực nhận, ngày giá trị và thông điệp return. Nếu tiền về 100 triệu và khách hàng được hoàn 100 triệu, khoản hoàn đã có nguồn tiền đối ứng rõ ràng.

Hoàn tiền cho khách hàng không đồng nghĩa đảo bút toán thanh toán gốc. Nếu tiền đã quyết toán ra ngoài, bút toán gốc vẫn phản ánh giao dịch đã xảy ra; khoản return là một dòng tiền/sự kiện mới được hạch toán và liên kết với giao dịch gốc. Chỉ đảo bút toán gốc khi bản chất nghiệp vụ và chính sách kế toán yêu cầu, không dùng reversal để giả định tiền đã quay về.

### 3.2. Tạm hoàn khi kết quả chưa rõ

Ngân hàng ghi Có khách hàng trước khi nhận được xác nhận cuối cùng từ bên ngoài, theo chính sách dịch vụ hoặc xử lý khiếu nại. Khoản này là provisional credit/tạm hoàn; không chứng minh giao dịch gốc thất bại, bị hủy hoặc tiền đã quay về.

Hồ sơ tạm hoàn phải ghi rõ lý do, số tiền, phạm vi, thời hạn rà soát, căn cứ có thể thu hồi hoặc không thu hồi và người phê duyệt. Tùy chính sách kế toán, khoản đối ứng có thể là khoản phải thu tạm thời, tài khoản chờ hoặc chi phí; không tự chọn tài khoản chỉ để cân số.

### 3.3. Bồi hoàn do ngân hàng chịu

Ngân hàng quyết định bồi hoàn cho khách hàng theo chính sách dịch vụ, kết quả khiếu nại hoặc trách nhiệm vận hành. Khoản này có thể không có quyền thu hồi từ khách hàng. Nếu kết quả bên ngoài sau đó xác nhận giao dịch gốc đã thành công, ngân hàng đánh giá khoản bồi hoàn và tổn thất theo chính sách; không tự động ghi Nợ lại khách hàng.

### 3.4. Hoàn một phần

Khách hàng chỉ được hoàn một phần số tiền gốc, hoặc ngân hàng chỉ nhận được một phần tiền return. Phải lưu số tiền gốc, số đã ghi Nợ, số đã quyết toán, số return thực nhận, số đã hoàn khách hàng và số còn đang tranh chấp. Không đánh dấu toàn bộ giao dịch là refunded khi chỉ một phần đã hoàn.

### 3.5. Hủy trước ghi sổ

Nếu lệnh bị hủy trước khi ghi Nợ khách hàng, không có bút toán hoàn tiền. Chỉ cập nhật trạng thái lệnh và giải phóng hold nếu có. Không tạo một khoản refund để bù cho một khoản tiền chưa từng bị ghi Nợ.

## 4. Thông điệp đến muộn và sự kiện xảy ra muộn

Phải phân biệt:

- **Late arrival:** sự kiện xảy ra trước đó nhưng thông điệp được truyền tới ngân hàng muộn.
- **Late event:** sự kiện thực tế xảy ra sau một sự kiện khác, ví dụ return được phát hành sau settlement.
- **Duplicate delivery:** cùng một sự kiện được gửi lại nhiều lần.
- **Out-of-order delivery:** thông điệp đến không theo thứ tự sự kiện thực tế.
- **Conflicting result:** hai nguồn cung cấp kết quả cuối không thống nhất.

Ví dụ: bên ngoài đã quyết toán giao dịch lúc 10:00 nhưng thông điệp settled bị trễ đến 14:00. Ngân hàng đã tạm hoàn khách hàng lúc 12:00 vì timeout. Đây là late arrival; không được xem 14:00 là thời điểm tiền vừa mới rời ngân hàng.

Trường dữ liệu cần tách:

| Trường thời gian | Ý nghĩa |
|---|---|
| event_time | Thời điểm sự kiện thực tế phát sinh tại hệ thống nguồn. |
| sent_time | Thời điểm bên ngoài gửi thông điệp. |
| received_time | Thời điểm ngân hàng nhận được thông điệp. |
| processed_time | Thời điểm ngân hàng xử lý thông điệp. |
| posting_time | Thời điểm ghi bút toán. |
| value_date | Ngày giá trị tài chính theo quy tắc sản phẩm/tuyến. |

Không dùng received_time thay cho event_time để sắp thứ tự trạng thái. Nếu nguồn không cung cấp event time hoặc sequence đáng tin cậy, phải tra soát thay vì tự suy diễn thứ tự.

## 5. Mô hình trạng thái tách biệt

Một mô hình nghiệp vụ tham khảo:

| Đối tượng | Trạng thái | Ý nghĩa |
|---|---|---|
| Giao dịch gốc | Submitted | Đã gửi đi, chưa có kết quả cuối. |
| Giao dịch gốc | Pending/unknown | Chưa xác định được bên ngoài đã thực hiện hay chưa. |
| Giao dịch gốc | Settled | Có bằng chứng quyết toán theo định nghĩa tuyến. |
| Giao dịch gốc | Rejected | Bị từ chối cuối cùng theo tuyến. |
| Giao dịch gốc | Returned | Tiền đã được trả lại theo kết quả và dòng tiền liên quan. |
| Hoàn khách hàng | Not refunded | Chưa ghi Có hoàn tiền. |
| Hoàn khách hàng | Provisional credit | Đã tạm ghi Có, còn rà soát. |
| Hoàn khách hàng | Return-funded credit | Ghi Có dựa trên tiền return thực nhận. |
| Hoàn khách hàng | Compensation | Bồi hoàn do ngân hàng chịu theo quyết định. |
| Hoàn khách hàng | Recovery pending | Đã phát sinh căn cứ xem xét thu hồi khoản tạm hoàn, chưa hoàn tất. |
| Hoàn khách hàng | Recovered | Đã thu hồi hợp lệ toàn bộ hoặc một phần. |
| Hoàn khách hàng | Written off | Khoản tạm hoàn được xử lý thành tổn thất theo phê duyệt. |
| Hồ sơ tra soát | Open/Investigating | Đang xác minh kết quả hoặc số tiền. |
| Hồ sơ tra soát | Resolved/Closed | Có bằng chứng và quyết định cuối được duyệt. |

Trạng thái giao dịch gốc không bị ghi đè bởi trạng thái hoàn khách hàng. Một provisional credit không tự biến giao dịch gốc thành rejected hoặc returned.

Kết quả ngoài nên được lưu như các sự kiện có thứ tự và trạng thái tổng hợp được tính từ chuỗi sự kiện hợp lệ. Không cho một event cũ đến muộn ghi đè terminal state mới hơn nếu sequence/event time và bằng chứng cho thấy event cũ chỉ là bước trung gian. Khi không xác định được thứ tự, giữ trạng thái cần điều tra thay vì tự chọn kết quả cuối.

## 6. Nguồn bằng chứng để xác định kết quả cuối

Tùy tuyến, ngân hàng cần thu thập và đối chiếu:

- Chỉ thị gốc đã được phê duyệt.
- Mã giao dịch, mã tham chiếu xuyên suốt và idempotency key.
- Thông điệp gửi/nhận, mã phản hồi, event ID, sequence/version.
- Settlement confirmation và báo cáo clearing.
- Statement tài khoản thanh toán/Nostro.
- Bằng chứng ngân hàng nhận đã ghi Có người thụ hưởng.
- Thông điệp return, mã lý do và số tiền trả.
- Hồ sơ refund đã ghi Có khách hàng.
- Journal, subledger, GL và các bút toán liên quan.
- Hồ sơ khiếu nại, phê duyệt tạm hoàn/bồi hoàn và thông báo khách hàng.

Một thông điệp success đơn lẻ không nhất thiết chứng minh tiền đã quyết toán. Phải xác định success đang nói tới bước tiếp nhận, chấp nhận nghiệp vụ, ghi Có người nhận hay settlement. Statement/settlement reference và dòng tiền thực tế là bằng chứng quan trọng để xác nhận việc tiền đã đi/đã về.

Không kết luận chỉ dựa trên ảnh chụp màn hình hoặc trạng thái trên giao diện đối tác nếu có thể lấy thông điệp gốc và statement. Nếu các nguồn chính thức mâu thuẫn, mở tra soát và giữ nguyên dữ liệu gốc.

## 7. Quy tắc nhận diện kết quả đến muộn

Một thông điệp đến muộn phải được ghép với giao dịch gốc bằng nhiều thuộc tính:

- Original transaction ID/instruction ID.
- End-to-end/payment reference.
- Clearing/settlement reference.
- Mã ngân hàng gửi/nhận và tài khoản liên quan.
- Số tiền, đồng tiền và người thụ hưởng.
- Event ID, message ID, sequence number hoặc version.
- Event time, sent time và received time.
- Mã return/recall/refund nếu là sự kiện hoàn.

Nếu thông điệp không có mã tham chiếu gốc hoặc chỉ khớp một phần, đưa vào hàng đợi ghép thủ công. Không gắn một thông điệp vào giao dịch đã hoàn chỉ vì số tiền và tài khoản giống nhau.

Một thông điệp trùng phải được ghi nhận là lần nhận lặp của cùng event, không phải một giao dịch tiền mới. Khóa chống trùng cần xét cả mã event và quan hệ nghiệp vụ; không dùng message ID kỹ thuật duy nhất nếu đối tác có thể tạo ID mới cho lần truyền lại cùng sự kiện.

## 8. Ma trận xử lý khi kết quả ngoài đến sau hoàn tiền

| Tình huống | Bằng chứng cần kiểm tra | Hướng xử lý |
|---|---|---|
| Đã tạm hoàn, sau đó nhận settled | Settlement statement, event time, tài khoản người nhận đã được ghi Có chưa. | Xác nhận giao dịch gốc đã thành công; mở hồ sơ recovery, không tự động ghi Nợ khách hàng. |
| Đã hoàn theo return thực nhận, sau đó nhận settled event | Event sequence, event time, statement return và settlement. | Xác định success là sự kiện cũ đến muộn hay kết quả mâu thuẫn; không hoàn/ghi Nợ lần nữa. |
| Đã tạm hoàn, sau đó nhận return message nhưng chưa có tiền về | Return reference, statement tài khoản thanh toán, ngày giá trị. | Giữ trạng thái return initiated/awaiting funds; không ghi Có thêm cho khách hàng. |
| Đã hoàn theo return, nhận lại cùng return message | Event ID, reference gốc, số tiền, sequence. | Deduplicate; không tạo bút toán hoàn mới. |
| Đã hoàn một phần, bên ngoài xác nhận phần còn lại settled | Số đã hoàn, số đã quyết toán, số tiền còn lại. | Tách phần đã hoàn và phần đã chuyển; xử lý recovery theo căn cứ. |
| Đã hoàn, bên ngoài xác nhận chỉ một phần được return | Số tiền return thực nhận và phần chưa quay về. | Ghi nhận return đúng phần; phần còn lại tiếp tục tra soát. |
| Hai nguồn ngoài báo settled và returned trái nhau | Message sequence, statement và trạng thái clearing. | Mở exception trọng yếu, yêu cầu xác nhận đối tác; không tự chọn trạng thái thuận tiện. |
| Kết quả đến sau khóa sổ | Event time, posting date, kỳ kế toán, materiality. | Ghi nhận điều chỉnh trong kỳ phù hợp theo chính sách; giữ dấu vết kỳ gốc. |

## 9. Xử lý khi đã tạm hoàn nhưng nhận xác nhận settled

Đây là ca rủi ro điển hình. Khách hàng đã được ghi Có lại tiền vì ngân hàng chưa nhận được kết quả cuối; sau đó ngân hàng nhận statement xác nhận giao dịch gốc đã quyết toán.

Quy trình:

1. Ghép kết quả settled với đúng giao dịch gốc và kiểm tra event time.
2. Xác minh số tiền đã thực sự quyết toán và tài khoản người thụ hưởng đã được ghi Có hay chưa.
3. Kiểm tra khoản hoàn khách hàng là provisional credit, return-funded credit hay compensation.
4. Kiểm tra số tiền hoàn có bằng toàn bộ hay một phần số tiền gốc.
5. Mở hồ sơ recovery hoặc xử lý tổn thất theo chính sách.
6. Kiểm tra hợp đồng, điều khoản tài khoản, quy định và căn cứ cho phép thu hồi khoản tạm hoàn.
7. Thông báo cho khách hàng về kết quả xác minh, số tiền và cách xử lý theo chính sách.
8. Lấy phê duyệt độc lập trước khi ghi Nợ lại tài khoản hoặc bù trừ khoản phải thu.
9. Nếu không có căn cứ thu hồi, xử lý khoản tạm hoàn theo chính sách tổn thất/chi phí.
10. Đối chiếu số dư khách hàng, khoản phải thu, settlement, GL và hồ sơ tra soát.

Không tự động ghi Nợ khách hàng khi nhận thông điệp settled. Có thể khách hàng đã được bồi hoàn không thể thu hồi, khoản hoàn là quyết định cuối cùng của ngân hàng, hoặc giao dịch bên ngoài có vấn đề khác. Quyết định phải căn cứ loại hoàn và quyền thu hồi.

Số tiền recovery không được vượt quá khoản provisional credit thực tế đã ghi Có và phần có căn cứ thu hồi. Phải trừ đi phần đã được tài trợ bằng return thực nhận, phần đã thu hồi trước đó và mọi khoản không thuộc trách nhiệm khách hàng. Không lấy tổng settlement làm số tiền recovery mặc định.

## 10. Xử lý khi đã hoàn theo return nhưng nhận settled event muộn

Nếu ngân hàng đã nhận tiền return và hoàn khách hàng, nhưng sau đó nhận thông điệp settled, phải xác định thứ tự sự kiện thực tế:

- Nếu settled xảy ra trước returned nhưng thông điệp settled đến sau, trạng thái cuối có thể vẫn là returned. Sự kiện settled chỉ xác nhận bước trung gian trước khi tiền quay lại.
- Nếu settled là sự kiện mới hơn return, cần xác định liệu có một giao dịch mới/đảo return hay thông điệp đang tham chiếu sai.
- Nếu statement cho thấy tiền đã quay lại nhưng không có bằng chứng dòng tiền ra lần nữa, không ghi Nợ lại khách hàng.
- Nếu statement cho thấy có một khoản settlement mới thực sự ra ngoài, xác định nó có phải lệnh khác hay sự kiện điều chỉnh của giao dịch gốc trước khi xử lý.

Thông điệp đến muộn không làm thay đổi trình tự tài chính. Trạng thái cuối phải dựa trên chuỗi sự kiện, sequence, statement và dòng tiền, không dựa vào thứ tự thông điệp được nhận tại ngân hàng.

## 11. Xử lý khi đã tạm hoàn và nhận return message nhưng tiền chưa về

Return message có thể thông báo bên nhận đã khởi tạo trả lại tiền. Tuy nhiên, tiền có thể còn đang chuyển qua clearing hoặc ngân hàng đại lý.

Ngân hàng cần:

- Ghi nhận return initiated, chưa coi là return settled.
- Liên kết return reference với giao dịch gốc.
- Theo dõi số tiền, đồng tiền, ngày giá trị dự kiến và thời hạn tuyến.
- Kiểm tra statement để xác nhận tiền thực về.
- Không ghi Có hoàn khách hàng lần hai nếu khách hàng đã nhận provisional credit.
- Khi tiền về, ghi nhận return asset/clearing và tất toán khoản tạm hoàn hoặc khoản phải thu theo chính sách.

Nếu tiền không về trong SLA, mở tra soát với đối tác. Không tự đóng hồ sơ chỉ vì thông điệp return đã nhận.

## 12. Xử lý kết quả đến muộn bị trùng

Đối tác có thể gửi lại một event do timeout hoặc cơ chế retry. Ví dụ cùng một RETURN-9001 được gửi ba lần, cùng tham chiếu giao dịch T-001 và cùng số tiền 100 triệu.

Ngân hàng phải:

- Lưu mỗi lần nhận trong nhật ký kỹ thuật nếu cần kiểm toán.
- Nhận diện đây là cùng event nghiệp vụ bằng event ID/reference/sequence và nội dung.
- Chỉ tạo một hiệu lực nghiệp vụ cho event đó.
- Không ghi Có khách hàng ba lần.
- Không tạo ba khoản phải thu hoặc ba exception riêng cho cùng một event.
- Nếu nội dung cùng event ID nhưng số tiền khác nhau, coi là mâu thuẫn dữ liệu và mở exception.

Không xóa các lần truyền lại. Ghi nhận event đầu tiên, các lần nhận lặp, kết quả deduplication và lý do chỉ xử lý một lần.

## 13. Hoàn một phần và kết quả muộn cho phần còn lại

Ví dụ lệnh T-200 có giá trị 120.000.000 đồng:

- Ngân hàng đã ghi Nợ khách hàng 120 triệu.
- Bên ngoài xác nhận 70 triệu đã quyết toán.
- 50 triệu còn lại chưa có kết quả.
- Ngân hàng tạm hoàn 50 triệu cho khách hàng theo chính sách.
- Sau đó bên ngoài gửi kết quả settled cho 50 triệu còn lại.

Kết quả muộn không làm thay đổi 70 triệu đã quyết toán. Phần 50 triệu phải được xử lý riêng:

1. Xác nhận 50 triệu thực sự đã quyết toán hay chỉ được tiếp nhận.
2. Kiểm tra người thụ hưởng đã nhận phần tiền đó hay chưa.
3. Xác định 50 triệu khách hàng nhận lại là provisional credit hay bồi hoàn cuối cùng.
4. Nếu có quyền thu hồi, mở recovery và phê duyệt theo quy định.
5. Nếu không có quyền thu hồi, ghi nhận chi phí/tổn thất theo chính sách.
6. Không tạo thêm lệnh thanh toán 50 triệu.

Nếu chỉ có 30 triệu trong phần 50 triệu được quyết toán và 20 triệu bị return, cần tách 30 triệu settled và 20 triệu return; không gộp thành một kết quả chung.

## 14. Hai lệnh hợp lệ cùng tài khoản và một lệnh retry

Phải xác định đúng giao dịch gốc trước khi điều chỉnh khoản đã hoàn.

### 14.1. Một lệnh retry

Khách hàng tạo lệnh T-001 chuyển 100.000.000 đồng cho nhà cung cấp A theo hóa đơn INV-01. Sau timeout, hệ thống gửi lại cùng instruction ID và idempotency key. Ngân hàng tạm hoàn khách hàng 100 triệu do chưa có phản hồi cuối. Sau đó ngân hàng nhận kết quả settled cho T-001.

Đây vẫn là một chỉ thị nghiệp vụ. Không được coi lần retry là lệnh thứ hai, không tạo thêm settlement hoặc bút toán ghi Nợ. Khoản tạm hoàn phải được xử lý theo mục 9; nếu có căn cứ thu hồi, chỉ thu hồi đúng một khoản provisional credit.

### 14.2. Hai lệnh hợp lệ

Khách hàng tạo hai lệnh:

- T-101: chuyển 100.000.000 đồng cho nhà cung cấp A theo hóa đơn INV-01.
- T-102: chuyển 100.000.000 đồng cho cùng nhà cung cấp A theo hóa đơn INV-02.

Hai lệnh có instruction ID, mục đích và phê duyệt riêng. Nếu ngân hàng hoàn T-101 do kết quả chưa rõ, kết quả settled đến muộn của T-101 chỉ liên quan T-101. Không gắn kết quả đó vào T-102, không thu hồi khoản hoàn của T-102 và không đảo T-102 nếu T-102 vẫn là giao dịch hợp lệ.

### 14.3. Bảng phân biệt

| Tiêu chí | Retry cùng lệnh | Hai lệnh hợp lệ |
|---|---|---|
| Instruction ID | Một ID gốc, nhiều lần truyền. | Hai ID riêng. |
| Idempotency key | Giống nhau. | Khác nhau. |
| Nghĩa vụ | Một hóa đơn/chỉ thị. | Hai hóa đơn/nghĩa vụ riêng. |
| Khoản hoàn | Gắn với lệnh gốc một lần. | Mỗi khoản hoàn gắn đúng lệnh tương ứng. |
| Kết quả ngoài đến muộn | Cập nhật trạng thái gốc, không tạo giao dịch mới. | Cập nhật đúng một trong hai lệnh. |
| Số lần ghi Nợ đúng | Một lần cho lệnh thành công. | Hai lần nếu cả hai lệnh thành công. |

Không dựa vào số tiền, người nhận hoặc thời điểm gần nhau để gộp hai lệnh.

## 15. Tác động đến số dư và hạn mức

Khi khách hàng được hoàn tiền, cần xác định loại hoàn và trạng thái khoản tiền:

| Sự kiện | Số dư ghi sổ khách hàng | Số dư khả dụng | Tài khoản ngân hàng liên quan |
|---|---|---|---|
| Lệnh gốc ghi Nợ | Giảm theo số tiền giao dịch. | Giảm theo ghi Nợ/hold. | Clearing chuyển tiền phải trả tăng. |
| Provisional credit | Tăng theo khoản tạm hoàn. | Tăng theo quy tắc cho phép sử dụng khoản tạm hoàn. | Có thể phát sinh khoản phải thu/tài khoản chờ hoặc chi phí theo chính sách. |
| Return message, chưa nhận tiền | Không tự tăng thêm. | Không tự tăng thêm. | Theo dõi return initiated/receivable nếu đủ căn cứ. |
| Return funds thực nhận | Chỉ tăng nếu khách hàng chưa được ghi Có khoản tương ứng; nếu đã provisional credit thì không ghi Có lần nữa. | Tăng theo số tiền được giải phóng, hoặc giữ nguyên nếu khoản đó đã được tạm hoàn và đang khả dụng. | Settlement asset tăng; tất toán khoản phải thu tạm hoàn hoặc suspense theo cách hạch toán ban đầu. |
| Late settled sau provisional credit | Không tự ghi Nợ lại. | Không tự giảm lại. | Mở recovery receivable hoặc xử lý loss theo phê duyệt. |
| Thu hồi khoản tạm hoàn hợp lệ | Giảm theo số tiền được thu hồi. | Giảm theo quy tắc và thông báo. | Khoản phải thu giảm. |
| Compensation không thu hồi | Không thay đổi số dư đã hoàn. | Không thu hồi từ khách hàng. | Ghi nhận chi phí/tổn thất theo phê duyệt. |

Hạn mức giao dịch và hạn mức số dư khả dụng phải được tính theo chính sách sản phẩm. Không cộng một khoản provisional credit vào hạn mức hoặc nguồn tiền như thể đó là một khoản tiền return đã quyết toán nếu sản phẩm phân biệt hai loại.

## 16. Bút toán minh họa: giao dịch gốc đã quyết toán

Giả sử khách hàng chuyển 100.000.000 đồng từ tài khoản AC-01. Ngân hàng ghi nhận lệnh và quyết toán ra ngoài:

### 16.1. Ghi nhận giao dịch gốc

| Tài khoản kế toán minh họa | Nợ | Có |
|---|---:|---:|
| Tiền gửi thanh toán khách hàng AC-01 | 100.000.000 |  |
| Clearing chuyển tiền phải trả |  | 100.000.000 |

### 16.2. Quyết toán ra ngoài

| Tài khoản kế toán minh họa | Nợ | Có |
|---|---:|---:|
| Clearing chuyển tiền phải trả | 100.000.000 |  |
| Tiền gửi tại NHNN/Nostro/tài khoản settlement |  | 100.000.000 |

Kết quả: khách hàng đã bị ghi Nợ 100 triệu và tiền đã rời tài khoản settlement. Một thông điệp đến muộn chỉ xác nhận trạng thái; không tự tạo bút toán ghi Nợ lần nữa.

## 17. Bút toán minh họa: tạm hoàn trước khi nhận kết quả cuối

Do chưa nhận được phản hồi, ngân hàng tạm ghi Có 100 triệu cho khách hàng theo chính sách. Ví dụ dưới đây minh họa cách theo dõi khoản phải thu tạm thời khi chính sách kế toán và căn cứ hợp đồng cho phép:

| Tài khoản kế toán minh họa | Nợ | Có |
|---|---:|---:|
| Khoản phải thu/tạm ứng hoàn tiền chờ xác minh | 100.000.000 |  |
| Tiền gửi thanh toán khách hàng AC-01 |  | 100.000.000 |

Số dư ghi sổ và số dư khả dụng của khách hàng tăng 100 triệu theo điều kiện của khoản tạm hoàn. Khoản phải thu chờ xác minh được liên kết với T-001 và hồ sơ hoàn. Tên tài khoản và cách ghi nhận phải theo chế độ kế toán, chính sách rủi ro và căn cứ pháp lý của ngân hàng; nếu khoản hoàn là bồi hoàn không thu hồi, không được trình bày nó như khoản phải thu khách hàng.

## 18. Bút toán khi kết quả settled đến muộn

Sau khi đối tác xác nhận T-001 đã quyết toán, ngân hàng xác minh quyền thu hồi khoản tạm hoàn.

### 18.1. Có quyền thu hồi và khách hàng hoàn trả

Nếu khách hàng nộp lại 100 triệu hoặc ngân hàng được phép thu hồi từ tài khoản theo hợp đồng/quy định và đã hoàn tất phê duyệt:

| Tài khoản kế toán minh họa | Nợ | Có |
|---|---:|---:|
| Tiền gửi thanh toán khách hàng AC-01 | 100.000.000 |  |
| Khoản phải thu/tạm ứng hoàn tiền chờ xác minh |  | 100.000.000 |

Khoản phải thu được tất toán. Phải lưu căn cứ thu hồi, thông báo khách hàng, người phê duyệt và ngày ghi Nợ. Nếu tài khoản không đủ tiền, theo dõi khoản phải thu theo quy trình; không tự tạo số dư âm nếu sản phẩm không cho phép.

### 18.2. Không có quyền thu hồi hoặc ngân hàng quyết định chịu tổn thất

Nếu khoản hoàn là compensation không thu hồi, hoặc không có căn cứ thu hồi từ khách hàng, ngân hàng xử lý khoản tạm phải thu thành chi phí/tổn thất theo chính sách và phê duyệt:

| Tài khoản kế toán minh họa | Nợ | Có |
|---|---:|---:|
| Chi phí bồi hoàn/tổn thất vận hành hoặc tài khoản phù hợp | 100.000.000 |  |
| Khoản phải thu/tạm ứng hoàn tiền chờ xác minh |  | 100.000.000 |

Không ghi Nợ khách hàng trong trường hợp này. Nếu khoản tạm hoàn ban đầu đã được ghi nhận trực tiếp là chi phí, bút toán xử lý sau đó sẽ khác; phải tránh ghi nhận chi phí hai lần.

Nếu ngay từ đầu khoản bồi hoàn được xác định là không thu hồi và ghi nhận trực tiếp vào chi phí, bút toán minh họa tại thời điểm ghi Có khách hàng là:

| Tài khoản kế toán minh họa | Nợ | Có |
|---|---:|---:|
| Chi phí bồi hoàn/tổn thất vận hành | 100.000.000 |  |
| Tiền gửi thanh toán khách hàng AC-01 |  | 100.000.000 |

Khi nhận kết quả settled muộn, không tự ghi Nợ khách hàng và không ghi nhận lại khoản phải thu đã không được xác lập. Nếu sau đó có khoản tiền return thực nhận hoặc khoản bồi hoàn từ đối tác, kế toán ghi nhận khoản thu hồi chi phí/tài sản theo bản chất và chính sách, không ghi Có khách hàng lần nữa.

## 19. Bút toán khi return thực nhận sau khi đã tạm hoàn

Nếu ngân hàng đã tạm hoàn khách hàng 100 triệu và khoản tạm hoàn được ghi nhận là khoản phải thu chờ xác minh, sau đó nhận 100 triệu return thực tế từ tuyến thanh toán, bút toán khi đã ghép đúng T-001 có thể là:

| Tài khoản kế toán minh họa | Nợ | Có |
|---|---:|---:|
| Tiền gửi tại NHNN/Nostro/tài khoản settlement | 100.000.000 |  |
| Khoản phải thu/tạm ứng hoàn tiền chờ xác minh |  | 100.000.000 |

Khoản phải thu được tất toán bằng dòng tiền return thực nhận. Khách hàng không được ghi Có thêm vì đã nhận provisional credit trước đó.

Nếu tiền về nhưng chưa xác định được giao dịch gốc, trước hết có thể ghi nhận vào tài khoản suspense theo quy trình:

| Tài khoản kế toán minh họa | Nợ | Có |
|---|---:|---:|
| Tiền gửi tại NHNN/Nostro/tài khoản settlement | 100.000.000 |  |
| Return suspense |  | 100.000.000 |

Sau khi ghép được return với T-001 và xác định khoản phải thu tạm hoàn đang tồn tại:

| Tài khoản kế toán minh họa | Nợ | Có |
|---|---:|---:|
| Return suspense | 100.000.000 |  |
| Khoản phải thu/tạm ứng hoàn tiền chờ xác minh |  | 100.000.000 |

Nếu khoản hoàn ban đầu đã được ghi nhận trực tiếp vào chi phí vì không có quyền thu hồi từ khách hàng, tiền return thực nhận được ghi nhận là khoản thu hồi/giảm chi phí hoặc tài khoản phù hợp theo chính sách kế toán. Không ghi Có khách hàng lần hai. Tên tài khoản và cách bù trừ cụ thể phụ thuộc cấu trúc GL; không tạo bút toán cân đối giả.

## 20. Bút toán khi hoàn tiền hai lần do event bị gửi lặp

Giả sử khách hàng đã được hoàn 100 triệu theo event RETURN-9001. Đối tác gửi lại cùng event ba lần. Hệ thống phải nhận diện cùng event và không tạo thêm hai bút toán ghi Có. Nếu lỗi đã làm ghi Có khách hàng tổng 300 triệu, ngân hàng cần xác định hai khoản ghi Có dư, lập hồ sơ sai sót và xử lý thu hồi/điều chỉnh theo căn cứ và phê duyệt.

Không xóa hai bút toán thừa khỏi sổ. Tạo bút toán điều chỉnh/reversal liên kết từng dòng thừa; nếu khách hàng đã sử dụng tiền, xử lý khoản phải thu hoặc tổn thất theo chính sách và quyền thu hồi.

## 21. Bút toán khi nhận kết quả muộn sau kỳ kế toán

Nếu kết quả bên ngoài đến sau khi kỳ kế toán đã khóa:

- Giữ event time, received time và posting time riêng.
- Không ghi lùi ngày để làm như ngân hàng đã biết kết quả trong kỳ cũ.
- Đánh giá trọng yếu, ảnh hưởng báo cáo và chính sách sai sót kỳ trước.
- Ghi nhận điều chỉnh trong kỳ được phép hoặc quy trình mở kỳ có phê duyệt.
- Tham chiếu giao dịch gốc, khoản hoàn và kỳ liên quan.
- Giữ phiên bản báo cáo trước/sau điều chỉnh và người phê duyệt.

Nếu sự kiện thực tế phát sinh trong kỳ cũ nhưng chỉ được nhận sau cut-off, kế toán xác định cách ghi nhận theo chế độ kế toán và quy định áp dụng; không tự suy diễn ngày ghi sổ từ event time.

## 22. Quy tắc ghi nhận và liên kết audit trail

Một hồ sơ đầy đủ cần có:

| Nhóm | Trường dữ liệu |
|---|---|
| Giao dịch gốc | original_transaction_id, instruction_id, customer_reference, end_to_end_reference. |
| Bút toán gốc | original_posting_id, journal_line_id, debit/credit, amount, currency, posting_date, value_date. |
| Hoàn tiền | refund_id, refund_type, refund_amount, refund_date, refund_status, customer_account. |
| Kết quả ngoài | external_event_id, message_id, event_type, event_sequence, event_time, sent_time, received_time. |
| Settlement | settlement_reference, statement_id, settlement_amount, currency, value_date, counterparty. |
| Return | return_id, original_reference, return_amount, reason_code, funds_received_time. |
| Recovery | recovery_case_id, recoverable_amount, legal_basis, approval_id, recovery_status. |
| Phê duyệt | maker_id, checker_id, approver_id, decision, decision_time, authority_limit. |
| Chứng từ | evidence_id, source, file/reference, received_time, integrity/hash reference if available. |
| Đối soát | reconciliation_id, exception_id, match_result, discrepancy, close_reason. |

Audit trail phải ghi sự kiện append-only hoặc cơ chế tương đương bảo toàn lịch sử. Không ghi đè trạng thái cũ; lưu ai thay đổi, thay đổi gì, trước/sau, lý do và phê duyệt. Nếu một event bị xác định sai, tạo sự kiện sửa/đính chính liên kết event cũ.

## 23. Phân quyền và phê duyệt xử lý kết quả muộn

Không để cùng một người tự xác định kết quả ngoài, quyết định thu hồi, ghi Nợ khách hàng và đóng exception nếu chính sách yêu cầu phân tách.

| Công việc | Vai trò tham gia | Kiểm soát |
|---|---|---|
| Nhận và ghép event | Vận hành thanh toán/hệ thống đối soát | Kiểm tra mã gốc, event ID và nguồn. |
| Xác minh settlement/return | Vận hành thanh toán/tra soát | Đối chiếu statement, clearing và phản hồi đối tác. |
| Phân loại provisional/compensation | Dịch vụ khách hàng/rủi ro/kế toán | Kiểm tra chính sách hoàn và căn cứ thu hồi. |
| Đề xuất recovery | Đơn vị xử lý khiếu nại/thu hồi | Nêu số tiền, quyền thu hồi, thời hạn và tác động khách hàng. |
| Phê duyệt ghi Nợ lại | Người duyệt độc lập theo hạn mức | Kiểm tra hợp đồng, thông báo và quyền tài khoản. |
| Ghi bút toán | Kế toán/vận hành có quyền | Maker-checker, liên kết bút toán gốc và khoản hoàn. |
| Đóng exception | Kiểm soát độc lập | Kiểm tra số dư, GL, statement, bằng chứng và quyết định. |

Nếu khách hàng là doanh nghiệp, phải kiểm tra người có quyền đại diện, ma trận phê duyệt và quyền cho phép ghi Nợ/thu hồi theo hợp đồng. Không dùng xác nhận của một người lập lệnh để thay thế phê duyệt cần thiết.

## 24. Thông báo và xử lý với khách hàng

Khi kết quả bên ngoài đến sau khi đã hoàn tiền, ngân hàng cần thông báo rõ:

- Giao dịch gốc nào đang được xác minh.
- Khoản hoàn trước đó là tạm hoàn, hoàn do return hay bồi hoàn.
- Kết quả mới từ bên ngoài và bằng chứng liên quan.
- Số tiền nào đã quyết toán, số tiền nào đã được hoàn.
- Ngân hàng có căn cứ yêu cầu hoàn trả/thu hồi hay không.
- Cách thức, thời điểm và quyền phản hồi/khiếu nại của khách hàng.

Không dùng thông báo “hệ thống ghi nhận giao dịch thành công” để tự động yêu cầu khách hàng nộp tiền nếu chưa xác định khoản hoàn có thể thu hồi. Nếu ngân hàng quyết định ghi Nợ lại tài khoản, cần thông báo theo quy định và hợp đồng, nêu số tiền, căn cứ, ngày hiệu lực và kênh tra soát.

## 25. Ngoại lệ cần xử lý riêng

### 25.1. Không tìm được giao dịch gốc

Thông điệp ngoài thiếu mã tham chiếu hoặc không khớp với giao dịch nào. Đưa vào suspense/exception; không gắn với khoản hoàn gần giống chỉ theo số tiền.

### 25.2. Số tiền ngoài khác số tiền đã hoàn

Kiểm tra phí, partial settlement, FX, return một phần và khoản hoàn tạm. Tách từng cấu phần; không ghi nhận toàn bộ số tiền mới vào một khoản hoàn cũ.

### 25.3. Hai bên đều xác nhận settled nhưng khách hàng đã được hoàn

Xác minh statement, tài khoản nhận và khoản provisional credit. Mở recovery case hoặc ghi nhận loss theo quyết định; không xóa khoản hoàn cũ.

### 25.4. Ngân hàng nhận báo return nhưng ngân hàng gửi chưa nhận tiền

Giữ return initiated/awaiting funds, tra soát tuyến và không ghi Có khách hàng lần hai.

### 25.5. Khách hàng đã đóng tài khoản

Không ghi Nợ tài khoản đã đóng hoặc mở lại tài khoản chỉ để thu hồi. Theo dõi khoản phải thu theo căn cứ hợp đồng/quy định, phương thức thanh toán và quy trình xử lý khách hàng đã đóng tài khoản.

### 25.6. Tài khoản không đủ số dư

Không tự tạo thấu chi nếu sản phẩm không cho phép. Nếu quyền thu hồi hợp lệ, ghi nhận khoản phải thu và theo dõi theo quy trình; không làm sai lệch số dư khả dụng.

### 25.7. Có dấu hiệu gian lận hoặc chiếm đoạt

Chuyển bộ phận kiểm soát gian lận, bảo toàn log, thiết bị, thông điệp và lịch sử thay đổi. Không thông báo chi tiết quy tắc phát hiện cho đối tượng không được xác thực.

### 25.8. Kết quả bên ngoài mâu thuẫn giữa hai đối tác

Giữ exception mở, lấy statement và xác nhận theo kênh chính thức; không tự chọn trạng thái dựa trên thông điệp đến sau cùng.

## 26. Đối soát cuối ngày và tuổi tồn

Báo cáo phải tách các nhóm:

- Giao dịch gốc đã settled nhưng khách hàng đã được provisional credit.
- Giao dịch gốc returned và khoản hoàn đã được tài trợ bằng tiền return.
- Return initiated nhưng chưa nhận tiền.
- Event success/return đến muộn hoặc sai thứ tự.
- Event trùng đã deduplicated.
- Khoản hoàn một phần và số dư còn phải xử lý.
- Recovery pending, recovered và written off.
- Giao dịch không tìm được mã gốc.
- Exception đang chờ đối tác hoặc chờ phê duyệt.

Mỗi dòng cần có transaction ID, refund ID, event ID, số tiền/đồng tiền, ngày giá trị, event time, received time, số dư khách hàng, số tiền settlement, số tiền return, khoản phải thu, tuổi tồn, người xử lý và hạn xử lý.

Tuổi tồn nên được tính từ khi vượt SLA của tuyến hoặc từ khi phát sinh nghĩa vụ xử lý nội bộ. Không tính từ received time nếu event thực tế đã tồn tại trước đó và điều này ảnh hưởng hạn tra soát.

## 27. Yêu cầu khi tải giao dịch cao

Cuối ngày, cuối tháng hoặc khi đối tác gửi lại file kết quả lớn, hệ thống phải xử lý event đến muộn mà không tạo bút toán trùng hoặc làm sai số dư.

**Độ trễ:** đo thời gian nhận event, ghép với giao dịch gốc, xác minh trạng thái, tạo exception và cập nhật kết quả. Mục tiêu nội bộ tham khảo: ghép event với giao dịch gốc p95 không quá 2 giây, p99 không quá 5 giây; deduplicate batch 10.000 event p95 không quá 60 giây, p99 không quá 120 giây ở tải thiết kế. Đây là mục tiêu nội bộ tham khảo, không phải thời hạn pháp định.

**Tính đúng số dư:** một phần giao dịch chỉ được hoàn tối đa theo số tiền đủ điều kiện; event trùng không làm tăng số dư khách hàng. Provisional credit, return-funded credit và compensation phải có mã loại riêng.

**Tính đúng trạng thái:** xử lý theo event sequence/time và bằng chứng settlement; không để thông điệp đến muộn ghi đè trạng thái cuối hợp lệ. Khi thiếu sequence hoặc nguồn mâu thuẫn, chuyển exception.

**Tính đúng retry:** cùng event được gửi lại nhiều lần chỉ có một hiệu lực nghiệp vụ. Hai giao dịch hợp lệ có instruction ID riêng phải giữ riêng dù cùng tài khoản, người nhận và số tiền.

**Tính đúng phê duyệt:** batch có nhiều khoản recovery không được dùng một phê duyệt chung vượt hạn mức hoặc bỏ qua kiểm tra từng giao dịch. Phải lưu người lập, người duyệt và căn cứ của từng dòng.

**Đối soát sau batch:** tổng hợp số event nhận, event duplicate, late success, late return, refund, recovery, write-off và exception; đối chiếu subledger, GL, clearing, statement và số dư cuối.

## 28. Ví dụ tổng hợp: tạm hoàn nhưng kết quả settled đến muộn

Khách hàng A có tài khoản AC-01 và lập lệnh T-001 chuyển 100.000.000 đồng cho nhà cung cấp B theo hóa đơn INV-01. Ngân hàng ghi Nợ tài khoản khách hàng và gửi lệnh ra hệ thống thanh toán. Do không nhận được phản hồi trong thời hạn, trạng thái nội bộ là pending/unknown. Theo chính sách dịch vụ, ngân hàng tạm hoàn 100 triệu cho khách hàng lúc 12:00.

Lúc 14:00, ngân hàng nhận thông điệp từ hệ thống thanh toán xác nhận T-001 đã settled lúc 10:30. Statement settlement và xác nhận ngân hàng nhận cho thấy 100 triệu đã được quyết toán và ghi Có cho B. Thông điệp đến muộn nhưng event time 10:30 xảy ra trước thời điểm tạm hoàn 12:00.

### 28.1. Dữ liệu trước kết quả muộn

| Thành phần | Giá trị |
|---|---|
| Mã lệnh gốc | T-001 |
| Số tiền chỉ thị | 100.000.000 VND |
| Ghi Nợ khách hàng | 100.000.000 VND |
| Kết quả bên ngoài lúc 12:00 | Pending/unknown |
| Hoàn khách hàng | Provisional credit 100.000.000 VND |
| Thời điểm hoàn | 12:00 |
| Số dư ghi sổ ròng do giao dịch và hoàn | Trở về mức trước giao dịch, theo cách ghi nhận tạm hoàn |

### 28.2. Kết quả ngoài đến muộn

| Trường | Giá trị |
|---|---|
| Event type | Settled |
| Event time | 10:30 |
| Received time | 14:00 |
| Settlement reference | ST-7001 |
| Số tiền quyết toán | 100.000.000 VND |
| Ngân hàng nhận | Xác nhận ghi Có B 100.000.000 VND |

### 28.3. Cách xử lý

1. Ghép event với T-001 bằng payment reference, settlement reference và thông tin người nhận.
2. Ghi nhận đây là late arrival vì event time 10:30 trước thời điểm tạm hoàn 12:00.
3. Xác nhận statement và bằng chứng ghi Có của B; không dựa riêng vào thông điệp success.
4. Giữ nguyên bút toán provisional credit và mở recovery case.
5. Kiểm tra điều khoản tạm hoàn có cho phép thu hồi khi giao dịch gốc được xác nhận settled hay không.
6. Nếu có căn cứ, thông báo A và lấy phê duyệt trước khi ghi Nợ lại AC-01 hoặc thu hồi theo phương thức hợp lệ.
7. Nếu không có căn cứ thu hồi hoặc ngân hàng quyết định chịu rủi ro, chuyển khoản tạm hoàn sang chi phí/tổn thất theo phê duyệt.
8. Đối chiếu số dư khách hàng, khoản phải thu/chi phí, clearing, settlement statement và audit trail.

Không tạo một lệnh T-002 để thay thế T-001. Không ghi Nợ khách hàng ngay khi event settled đến. Không xóa bút toán hoàn lúc 12:00.

## 29. Ví dụ độc lập: return đến sau khi khách hàng đã được hoàn

Lệnh T-200 có giá trị 120.000.000 đồng. Ngân hàng đã ghi Nợ khách hàng 120 triệu. Do chưa rõ kết quả, ngân hàng tạm hoàn 120 triệu theo chính sách. Ngày hôm sau, đối tác gửi return message cho 70 triệu; statement xác nhận 70 triệu thực về, 50 triệu còn lại chưa có kết quả cuối.

Xử lý:

- Ghép return 70 triệu với T-200.
- Xác nhận 70 triệu đã thực nhận qua statement.
- Tất toán phần 70 triệu vào khoản tạm hoàn/return clearing theo cấu trúc GL.
- 50 triệu còn lại vẫn là khoản tạm hoàn chưa được tài trợ bằng tiền return; tiếp tục tra soát.
- Không ghi Có thêm 70 triệu cho khách hàng vì họ đã được tạm hoàn 120 triệu.
- Không đánh dấu toàn bộ T-200 là returned; lưu trạng thái partial return.

Nếu sau đó đối tác gửi lại cùng return event 70 triệu, deduplicate và không tạo bút toán lần hai.

## 30. Tiêu chí nghiệm thu nghiệp vụ

| Mã | Điều kiện kiểm tra | Kết quả mong đợi |
|---|---|---|
| CAT-006-01 | Giao dịch T-001 pending/unknown, ngân hàng đã tạm hoàn khách hàng, sau đó nhận settled event có event time trước thời điểm hoàn. | Ghép đúng T-001, xác minh statement/ghi Có người nhận, mở recovery case; không tự động ghi Nợ khách hàng. |
| CAT-006-02 | Khách hàng được hoàn theo return thực nhận, sau đó nhận settled event cũ đến muộn. | Xác định sequence cho thấy settled xảy ra trước return; giữ trạng thái cuối returned, không ghi Nợ/ghi Có lại. |
| CAT-006-03 | Nhận return message nhưng tiền chưa về settlement account. | Ghi return initiated/awaiting funds; không ghi Có hoàn thêm và không tăng số dư khả dụng lần hai. |
| CAT-006-04 | Cùng return event được gửi ba lần. | Lưu các lần nhận nhưng chỉ tạo một hiệu lực nghiệp vụ và một bút toán hoàn. |
| CAT-006-05 | Event ID giống nhau nhưng số tiền hoặc đồng tiền khác. | Đưa vào exception mâu thuẫn dữ liệu; không deduplicate mù và không hạch toán. |
| CAT-006-06 | Hai nguồn bên ngoài báo settled và returned trái nhau. | Kiểm tra event time/sequence, statement và clearing; giữ exception đến khi có bằng chứng cuối. |
| CAT-006-07 | Tạm hoàn 100 triệu, kết quả ngoài xác nhận settled 100 triệu. | Phân loại khoản hoàn là provisional; kiểm tra quyền thu hồi và phê duyệt trước mọi ghi Nợ lại. |
| CAT-006-08 | Khoản hoàn là compensation cuối cùng, không có quyền thu hồi. | Không ghi Nợ khách hàng; xử lý chi phí/tổn thất theo phê duyệt. |
| CAT-006-09 | Khoản provisional credit được thu hồi hợp lệ sau thông báo và phê duyệt. | Ghi Nợ đúng số tiền được phép, tất toán khoản phải thu và lưu bằng chứng/approval. |
| CAT-006-10 | Tài khoản khách hàng không đủ số dư để thu hồi. | Không tạo thấu chi trái sản phẩm; theo dõi khoản phải thu theo quy trình. |
| CAT-006-11 | Lệnh gốc 120 triệu, return thực nhận 70 triệu, 50 triệu chưa rõ. | Ghi nhận partial return 70 triệu; theo dõi riêng 50 triệu; không đánh dấu returned toàn bộ. |
| CAT-006-12 | Lệnh gốc 120 triệu, 70 triệu settled, 50 triệu tạm hoàn; sau đó 50 triệu được xác nhận settled. | Xử lý recovery chỉ cho phần 50 triệu theo quyền; không tác động lại phần 70 triệu đã quyết toán. |
| CAT-006-13 | Tạm hoàn 100 triệu, nhận late success nhưng không có statement/settlement evidence. | Giữ trạng thái investigating; không ghi Nợ lại khách hàng chỉ từ thông điệp. |
| CAT-006-14 | Late success event có received time sau hoàn nhưng event time trước hoàn. | Ghi riêng event_time/received_time; phân loại late arrival, không xem là giao dịch mới. |
| CAT-006-15 | Late return event có event time sau settlement. | Cập nhật chuỗi sự kiện theo sequence; chỉ ghi nhận return khi có căn cứ dòng tiền. |
| CAT-006-16 | Hai lệnh T-101/T-102 cùng người nhận/số tiền nhưng instruction ID và hóa đơn riêng. | Giữ hai giao dịch riêng; kết quả muộn của T-101 không được gắn vào T-102. |
| CAT-006-17 | Một lệnh T-001 bị retry cùng idempotency key sau timeout. | Chỉ có một giao dịch gốc và một hiệu lực settlement/refund; retry trả trạng thái gốc. |
| CAT-006-18 | Provisional credit đã ghi Có khách hàng. | Số dư khách hàng tăng theo chính sách; khoản đối ứng được phân loại provisional receivable/suspense/expense phù hợp và liên kết T-001. |
| CAT-006-19 | Return funds thực nhận sau khi khách hàng đã provisional credit. | Ghi nhận tiền về và tất toán khoản tạm hoàn; không ghi Có khách hàng lần hai. |
| CAT-006-20 | Late settled được xác nhận nhưng khoản hoàn không thể thu hồi. | Chuyển khoản tạm hoàn sang chi phí/tổn thất theo phê duyệt; không tự ghi Nợ khách hàng. |
| CAT-006-21 | Một event được xử lý nhưng cùng message được gửi lại qua file batch. | Deduplicate theo event/business reference; không tạo bút toán hoặc exception mới. |
| CAT-006-22 | Kết quả ngoài đến sau khi kỳ kế toán đã khóa. | Giữ event/received/posting time; điều chỉnh theo quy trình kỳ khóa, không ghi lùi ngày trái thẩm quyền. |
| CAT-006-23 | Kết quả ngoài không có mã giao dịch gốc rõ ràng. | Đưa vào suspense/exception; không gắn theo số tiền gần giống. |
| CAT-006-24 | Hai event cùng tham chiếu T-001 nhưng sequence ngược thứ tự nhận. | Xử lý theo event time/sequence và bằng chứng; không để event cũ ghi đè trạng thái cuối. |
| CAT-006-25 | Hoàn khách hàng một phần và nhận kết quả ngoài cho phần còn lại. | Tách số đã hoàn, số đã settled, số returned và số pending; tổng các phần không vượt lệnh gốc. |
| CAT-006-26 | Recovery case được phê duyệt nhưng chưa thông báo khách hàng hoặc chưa đủ căn cứ ghi Nợ. | Chưa thực hiện debit; giữ recovery pending và hoàn tất điều kiện trước khi ghi sổ. |
| CAT-006-27 | Đối soát cuối ngày có provisional credit, return-funded credit, late success, late return và duplicate event. | Báo cáo phân loại riêng; số dư khách hàng, GL, clearing, statement và khoản phải thu khớp. |
| CAT-006-28 | Batch 10.000 event kết quả ngoài được gửi lại ở tải thiết kế. | Deduplicate đạt SLA nội bộ p95/p99; mỗi event giữ liên kết giao dịch gốc và kết quả xử lý. |
| CAT-006-29 | Audit trail của một khoản hoàn được kiểm tra. | Truy xuất được lệnh gốc, posting, refund, external event, settlement, người tạo/duyệt, lý do và bút toán điều chỉnh. |
| CAT-006-30 | Khách hàng khiếu nại việc bị ghi Nợ lại sau provisional credit. | Cung cấp được căn cứ hợp đồng/chính sách, thông báo, số tiền, phê duyệt và lịch sử đối soát; nếu thiếu căn cứ, dừng thu hồi và chuyển xử lý. |

Nghiệm thu phải kiểm tra đồng thời trạng thái giao dịch gốc, loại hoàn tiền, event time/received time, settlement thực tế, số dư khách hàng, khoản phải thu/chi phí, bút toán và quyền phê duyệt. Chỉ kiểm tra thông điệp đã nhận hoặc số dư cuối là chưa đủ.

## 31. Thuật ngữ nghiệp vụ

- **Provisional credit/tạm hoàn:** ghi Có tạm thời cho khách hàng khi kết quả giao dịch gốc chưa rõ hoặc đang khiếu nại.
- **Return-funded refund/hoàn có tiền return:** hoàn khách hàng dựa trên tiền trả lại thực nhận hoặc căn cứ thanh toán hợp lệ.
- **Compensation/bồi hoàn:** khoản ngân hàng chịu theo chính sách, có thể không thu hồi từ khách hàng.
- **Late arrival:** thông điệp đến muộn so với thời điểm sự kiện thực tế.
- **Late event:** sự kiện nghiệp vụ thực tế phát sinh muộn hơn sự kiện trước đó.
- **Out-of-order delivery:** thông điệp đến không theo thứ tự sự kiện.
- **Duplicate delivery:** cùng một event được gửi lại nhiều lần.
- **External event:** thông điệp/kết quả do ngân hàng nhận, hệ thống thanh toán hoặc đối tác cung cấp.
- **Recovery:** quy trình thu hồi khoản provisional credit khi có căn cứ và quyền thu hồi.
- **Return initiated:** đối tác đã khởi tạo trả lại nhưng tiền chưa chắc đã về.
- **Settlement:** quyết toán tiền theo cơ chế của tuyến thanh toán.
- **Event sequence:** số thứ tự/phiên bản xác định trình tự sự kiện.
- **Audit trail:** dấu vết liên kết giao dịch, hoàn tiền, kết quả ngoài, phê duyệt và bút toán.
- **Pending/unknown:** trạng thái chưa xác định được kết quả cuối của giao dịch.

## 32. Nguyên tắc vận hành

Khi giao dịch đã được hoàn nhưng tiếp tục nhận kết quả từ bên ngoài, ngân hàng phải xác định loại hoàn, ghép đúng event với giao dịch gốc, phân biệt thời điểm sự kiện với thời điểm nhận, kiểm tra statement và dòng tiền, rồi mới quyết định recovery, write-off hoặc điều chỉnh. Provisional credit không tự chứng minh giao dịch gốc thất bại; return message không tự chứng minh tiền đã về; late success không tự cho phép ghi Nợ lại khách hàng. Mọi bút toán phải giữ liên kết gốc, có căn cứ, phê duyệt và đối soát số dư/GL/clearing trước khi đóng hồ sơ.
