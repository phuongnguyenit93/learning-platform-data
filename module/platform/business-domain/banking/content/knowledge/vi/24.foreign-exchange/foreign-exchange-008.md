# Hoàn giao dịch ngoại tệ theo điều kiện đã thỏa thuận

Khi khách hàng mua hoặc bán ngoại tệ với ngân hàng, giao dịch thường được xác nhận theo một cặp đồng tiền, số tiền, tỷ giá, thời điểm chốt, ngày giá trị, phí và phương thức giao nhận. Nếu khách hàng yêu cầu hoàn hoặc giao dịch không thể tiếp tục, ngân hàng phải xác định thỏa thuận cho phép hủy ở giai đoạn nào, hoàn theo tỷ giá nào, bên nào phải hoàn lại đồng tiền đã nhận và phí nào được giữ hoặc hoàn.

**Hoàn giao dịch ngoại tệ không mặc nhiên có nghĩa trả lại đúng số tiền ban đầu theo tỷ giá ban đầu.** Kết quả phụ thuộc vào trạng thái giao dịch và điều khoản đã được hai bên chấp thuận. Nếu giao dịch chưa quyết toán, có thể hủy và giải phóng khoản giữ chỗ. Nếu hai chân tiền đã được giao, việc unwind/đảo chiều có thể là một giao dịch ngoại tệ ngược lại, dùng tỷ giá gốc hoặc tỷ giá mua/bán lại theo điều khoản. Nếu ngân hàng ghi sổ sai, đó là nghiệp vụ sửa sai kế toán có căn cứ, không phải yêu cầu hoàn theo giá thị trường.

Bài này tập trung vào hoàn giao dịch mua/bán ngoại tệ tại ngân hàng, bao gồm giao dịch tiền mặt, chuyển khoản và giao dịch có ngày giá trị trong tương lai. Cần tách ba trường hợp: hủy trước khi hoàn tất, sửa sai do ghi nhận sai và hoàn/unwind sau khi giao dịch đã thực hiện. Nội dung cũng làm rõ cách tính chênh lệch tỷ giá, phí, bút toán hai đồng tiền, hạn mức, phê duyệt, retry và đối soát.

## 1. Phân biệt hủy, sửa sai và hoàn/unwind

Ba nghiệp vụ có thể cùng làm khách hàng nhận lại tiền nhưng căn cứ và bút toán khác nhau.

| Nghiệp vụ | Khi nào áp dụng | Cách xử lý |
|---|---|---|
| Hủy giao dịch (cancellation) | Giao dịch chưa hoàn tất theo điều kiện hủy đã thỏa thuận; ví dụ chưa giao ngoại tệ hoặc chưa đến mốc khóa không thể hủy. | Dừng nghĩa vụ chưa thực hiện, giải phóng giữ chỗ và hoàn khoản đã thu trước theo điều khoản. |
| Sửa sai/đảo bút toán (correction/reversal) | Ngân hàng ghi sai số tiền, tỷ giá, tài khoản, đồng tiền hoặc ghi trùng do lỗi vận hành. | Điều chỉnh bút toán sai theo dấu vết kiểm soát; không dùng tỷ giá thị trường để tính lại lỗi ghi sổ. |
| Hoàn/unwind theo thỏa thuận | Giao dịch đã được xác nhận hoặc đã giao một hoặc cả hai chân tiền, nhưng hợp đồng cho phép hoàn, mua lại hoặc chấm dứt trước hạn. | Thực hiện nghĩa vụ hoàn theo công thức, tỷ giá, phí và ngày giá trị đã thỏa thuận. |
| Giao dịch ngược độc lập | Không có quyền hủy/hoàn theo điều khoản, nhưng hai bên đồng ý giao dịch ngoại tệ ngược lại. | Tạo một giao dịch mua/bán mới theo tỷ giá và điều kiện được chấp thuận tại thời điểm mới. |

Không dùng lệnh hoàn để xóa lịch sử giao dịch gốc. Hồ sơ phải giữ giao dịch ban đầu, yêu cầu hoàn, phê duyệt, các chân tiền trả lại và kết quả cuối.

### 1.1. Hủy trước khi giao tiền

Ví dụ khách hàng đặt mua 5.000 USD, ngân hàng đã giữ 125 triệu VND nhưng chưa giao USD hoặc chuyển tiền ra ngoài. Nếu khách hàng được quyền hủy trong thời hạn đã thỏa thuận, ngân hàng hủy lệnh, giải phóng giữ chỗ và hoàn các khoản đã thu theo quy định. Chưa phát sinh giao dịch mua lại USD nếu USD chưa được giao.

### 1.2. Hoàn sau khi hai bên đã giao tiền

Nếu ngân hàng đã nhận VND và giao 5.000 USD cho khách hàng, giao dịch gốc đã thực hiện. Muốn hoàn, khách hàng phải trả lại USD hoặc thực hiện nghĩa vụ tương đương theo hợp đồng. Ngân hàng trả VND theo công thức đã thỏa thuận. Không thể chỉ ghi Có VND cho khách hàng mà bỏ qua chân USD phải thu lại.

### 1.3. Sửa sai do ngân hàng ghi nhầm

Nếu thỏa thuận là bán 5.000 USD nhưng nhân viên nhập nhầm 50.000 USD, đây là lỗi giao dịch cần xử lý theo quy trình sai sót và thẩm quyền. Không tự coi phần 45.000 USD là một giao dịch hoàn thương mại nếu khách hàng chưa từng nhận phần tiền đó. Phải đối chiếu chứng từ, lệnh đã xác nhận và dòng tiền thực tế.

## 2. Điều kiện hoàn phải có trong thỏa thuận

Trước khi xử lý hoàn, ngân hàng phải đọc đúng điều kiện của giao dịch gốc và các sửa đổi đã được chấp thuận.

| Điều khoản | Câu hỏi cần xác định |
|---|---|
| Giao dịch gốc | Mã giao dịch, khách hàng, ngân hàng, cặp đồng tiền, số tiền mua/bán. |
| Tỷ giá | Tỷ giá cố định, tỷ giá có điều kiện hay tỷ giá mua/bán lại tại ngày hoàn? |
| Hiệu lực báo giá | Báo giá có thời hạn đến lúc nào; khi nào được coi là khách hàng đã chấp nhận? |
| Ngày giá trị | Giao dịch thanh toán ngay hay có ngày giá trị tương lai? |
| Phương thức giao | Tiền mặt, ghi Có tài khoản ngoại tệ, chuyển tiền quốc tế hay chuyển nội bộ? |
| Quyền hủy | Khách hàng có được hủy trước mốc nào; ngân hàng có quyền hủy khi điều kiện không đạt không? |
| Điều kiện hoàn | Có hoàn toàn bộ, một phần, theo tỷ giá gốc hay theo công thức khác? |
| Phí | Phí nào được hoàn, phí nào không hoàn và có phí hủy/hoàn không? |
| Chênh lệch thị trường | Bên nào chịu lãi/lỗ tỷ giá khi unwind? |
| Thời hạn yêu cầu | Khách hàng phải gửi yêu cầu trong khoảng thời gian nào? |
| Chứng từ | Cần biên nhận, lệnh chuyển, giấy tờ giao nhận hoặc xác nhận của bên nhận nào? |
| Phê duyệt | Mức tiền nào cần cấp kiểm soát hoặc phê duyệt ngoại lệ? |

Nếu thỏa thuận không nói rõ tỷ giá hoàn, ngân hàng không được tự chọn tỷ giá có lợi cho mình hoặc khách hàng. Cần áp dụng điều khoản chuẩn đang có hiệu lực hoặc chuyển cấp pháp chế/nghiệp vụ xác định căn cứ trước khi ghi sổ.

### 2.1. Tỷ giá gốc và tỷ giá tại thời điểm hoàn

Có hai cơ chế thường gặp, cần phân biệt rõ:

- **Hoàn theo tỷ giá gốc:** hợp đồng quy định khi đáp ứng điều kiện hoàn, hai bên hoàn lại đúng giá trị quy đổi theo tỷ giá đã chốt ở giao dịch gốc. Chênh lệch thị trường thuộc bên đã nhận rủi ro theo thỏa thuận.
- **Mua/bán lại theo tỷ giá tại thời điểm hoàn:** việc hoàn được thực hiện như một giao dịch ngoại tệ ngược chiều. Số tiền đồng tiền đối ứng được tính theo tỷ giá mua/bán lại có hiệu lực tại thời điểm mới hoặc theo công thức đã thỏa thuận.

Một số hợp đồng quy định tỷ giá gốc nhưng trừ phí hủy; một số hợp đồng quy định tỷ giá thị trường cộng chi phí unwind. Phải tách phần tỷ giá, phí và khoản bồi hoàn/đền bù nếu có.

### 2.2. Điều kiện không đủ để hoàn

Yêu cầu của khách hàng không tự động tạo quyền hoàn. Cần xác định:

- Giao dịch có thuộc loại được phép hủy/hoàn không.
- Đã qua mốc không thể hủy hay chưa.
- Ngoại tệ đã được giao hoặc chuyển ra ngoài chưa.
- Có bên thứ ba đã nhận tiền không.
- Yêu cầu có đúng người có quyền yêu cầu không.
- Có lệnh hoàn trước đó đang xử lý không.
- Giao dịch có đang bị phong tỏa, tra soát hoặc tranh chấp không.

Nếu tiền đã được chuyển ra ngoài và không thể thu hồi ngay, ngân hàng phải theo dõi khoản phải thu/tra soát; không ghi nhận đã hoàn thành chỉ vì đã gửi yêu cầu thu hồi.

## 3. Các bên và hồ sơ giao dịch ngoại tệ

| Chủ thể | Vai trò | Hồ sơ liên quan |
|---|---|---|
| Khách hàng mua/bán ngoại tệ | Chấp thuận cặp tiền, số tiền, tỷ giá, phí và phương thức giao. | Đề nghị giao dịch, xác nhận tỷ giá, chứng từ định danh/quyền giao dịch. |
| Giao dịch viên/đơn vị kinh doanh | Báo giá, lập lệnh, kiểm tra điều kiện và chuyển phê duyệt. | Phiếu giao dịch, báo giá, lịch sử sửa đổi. |
| Người kiểm soát/phê duyệt | Duyệt theo hạn mức, loại giao dịch và ngoại lệ. | Dấu vết phê duyệt và căn cứ ngoại lệ. |
| Bộ phận kho quỹ/thanh toán | Giao/nhận tiền mặt, chuyển khoản hoặc thanh toán qua tài khoản nostro. | Phiếu thu chi, lệnh chuyển, sao kê và xác nhận giao nhận. |
| Bộ phận kế toán | Ghi nhận hai chân tiền, phí, chênh lệch và khoản phải thu/phải trả. | Bút toán, sổ phụ, tài khoản trung gian. |
| Đối tác/ngân hàng đại lý | Thực hiện chuyển hoặc nhận ngoại tệ ở ngoài ngân hàng. | Mã tham chiếu, xác nhận thanh toán và sao kê. |

### 3.1. Hồ sơ giao dịch gốc

Tối thiểu phải truy xuất được:

- Mã giao dịch gốc duy nhất.
- Khách hàng và tài khoản liên quan.
- Chiều giao dịch: khách mua ngoại tệ hay bán ngoại tệ.
- Đồng tiền khách giao, đồng tiền ngân hàng giao.
- Số tiền mỗi chân, tỷ giá và cách tính.
- Thời điểm báo giá, chấp nhận và hết hiệu lực.
- Ngày giao dịch và ngày giá trị.
- Phí, bên chịu phí và thuế nếu có.
- Phương thức giao nhận và bằng chứng đã giao.
- Trạng thái từng chân tiền.
- Điều khoản hủy/hoàn đã chấp thuận.

### 3.2. Hồ sơ yêu cầu hoàn

Yêu cầu hoàn phải liên kết với mã gốc và có:

- Người yêu cầu, thời điểm và căn cứ quyền yêu cầu.
- Lý do hoàn và điều khoản được viện dẫn.
- Số tiền/đồng tiền muốn hoàn.
- Phần tiền khách đã giao và phần ngân hàng đã giao.
- Tỷ giá/công thức hoàn theo thỏa thuận.
- Phí dự kiến, phí không hoàn và chênh lệch.
- Trạng thái phê duyệt.
- Mã giao dịch hoàn và bút toán từng chân.
- Bằng chứng tiền đã quay về hoặc nghĩa vụ đã được tất toán.

Không tạo yêu cầu hoàn mới chỉ dựa trên số tiền và ngày giao dịch; cần mã gốc hoặc bảng ánh xạ có thể kiểm tra.

## 4. Vòng đời giao dịch và mốc có thể hoàn

Một giao dịch ngoại tệ có thể đi qua các trạng thái sau:

~~~mermaid
stateDiagram-v2
    [*] --> Quoted: Báo giá
    Quoted --> Accepted: Khách hàng chấp thuận
    Quoted --> Expired: Báo giá hết hiệu lực
    Accepted --> Approved: Đủ quyền/phê duyệt
    Accepted --> Cancelled: Hủy trước mốc cam kết
    Approved --> Reserved: Giữ chỗ nguồn
    Reserved --> PartiallyDelivered: Giao một chân/một phần
    Reserved --> Delivered: Hai chân tiền đã giao
    PartiallyDelivered --> Delivered: Hoàn tất giao
    Delivered --> RefundRequested: Yêu cầu hoàn
    RefundRequested --> RefundApproved: Đủ điều kiện
    RefundRequested --> RefundRejected: Không đủ điều kiện
    RefundApproved --> Unwinding: Thực hiện hoàn/đảo chiều
    Unwinding --> Refunded: Hai chân hoàn đã tất toán
    Unwinding --> Pending: Còn chân tiền chưa rõ
    Pending --> Refunded: Xác nhận đủ hai chân
    Pending --> RefundRejected: Không thể hoàn theo điều khoản
~~~

| Trạng thái | Có thể hủy/hoàn? | Tác động tiền |
|---|---|---|
| Báo giá chưa chấp thuận | Không cần hoàn; báo giá có thể hết hạn. | Chưa có giao nhận, thường chưa có bút toán. |
| Đã chấp thuận, chưa phê duyệt | Hủy theo điều kiện giao dịch và quyền của khách hàng. | Có thể chưa giữ chỗ hoặc chỉ có giữ chỗ tạm. |
| Đã phê duyệt, đã giữ chỗ | Có thể hủy nếu chưa qua mốc khóa. | Giải phóng giữ chỗ và hoàn khoản đã thu trước theo quy tắc. |
| Một chân tiền đã giao | Không thể chỉ hủy như chưa xảy ra. | Phải thu hồi/hoàn chân đã giao và xử lý chân còn lại. |
| Hai chân tiền đã giao | Chỉ hoàn theo điều khoản hoặc giao dịch ngược được chấp thuận. | Phải ghi nhận hai chân tiền trả lại. |
| Đã yêu cầu hoàn, đang xử lý | Không tạo yêu cầu hoàn thứ hai cho cùng phần tiền. | Theo dõi khoản phải thu/phải trả và trạng thái từng chân. |
| Đã hoàn tất | Chỉ có thể xử lý điều chỉnh mới nếu có căn cứ. | Giao dịch hoàn có mã riêng, liên kết giao dịch gốc. |

Không đánh dấu “đã hoàn” khi mới gửi lệnh chuyển ngoại tệ trả lại. Phải có bằng chứng cả hai chân tiền đã được hoàn/tất toán theo đúng điều kiện.

## 5. Hoàn giao dịch khách hàng mua ngoại tệ từ ngân hàng

Trong chiều mua, khách hàng trả đồng tiền A (thường là VND) và nhận đồng tiền B (ngoại tệ). Nếu giao dịch đã hoàn tất, hoàn thường yêu cầu khách hàng trả lại ngoại tệ B và ngân hàng trả lại đồng tiền A theo tỷ giá/công thức đã thỏa thuận.

### 5.1. Ví dụ hoàn theo tỷ giá gốc

Khách hàng mua 1.000 USD từ ngân hàng:

- Tỷ giá bán USD đã chốt: 25.000 VND/USD.
- Khách hàng trả: 25.000.000 VND.
- Phí giao dịch: 20.000 VND, giả định không hoàn theo điều khoản.
- Ngân hàng đã giao đủ 1.000 USD.
- Điều khoản hoàn cho phép khách trả lại đủ 1.000 USD trong thời hạn quy định và nhận lại VND theo tỷ giá gốc.

Khi hoàn đủ điều kiện:

| Thành phần | Giá trị |
|---|---:|
| Khách trả lại | 1.000 USD |
| Ngân hàng hoàn VND theo tỷ giá gốc | 25.000.000 VND |
| Phí ban đầu | 20.000 VND |
| Phí được hoàn | 0 VND theo giả định |
| Phí hủy/hoàn | Theo điều khoản, ví dụ 0 VND |

Khách hàng nhận lại 25 triệu VND khi ngân hàng thực nhận 1.000 USD. Phí 20.000 VND được xử lý riêng theo điều khoản; không tự động cộng vào khoản hoàn.

### 5.2. Ví dụ mua lại theo tỷ giá tại thời điểm hoàn

Nếu điều khoản quy định ngân hàng mua lại 1.000 USD theo tỷ giá mua USD tại thời điểm hoàn là 24.800 VND/USD:

\[
1.000 \times 24.800 = 24.800.000\ \text{VND}
\]

Khách nhận 24.800.000 VND trước phí hoàn nếu có. So với 25.000.000 VND ban đầu, chênh lệch 200.000 VND là tác động tỷ giá theo cơ chế mua lại, không phải phí. Nếu hợp đồng quy định hoàn theo tỷ giá gốc, không được thay bằng 24.800 để giảm số tiền trả khách.

### 5.3. Ngân hàng đã ghi Nợ VND nhưng chưa giao USD

Nếu VND đã bị trừ nhưng USD chưa được giao/chuyển, cần kiểm tra giao dịch đang ở trạng thái chờ giao ngoại tệ. Nếu khách được hủy theo thỏa thuận, ngân hàng hoàn VND theo điều khoản và giải phóng các giữ chỗ liên quan. Không ghi nhận khách đã bán lại USD vì khách chưa nhận USD.

### 5.4. Ngân hàng đã giao USD nhưng khách chưa trả đủ VND

Nếu khách được nhận USD trước theo một thỏa thuận tín dụng/ứng trước, khoản VND chưa thu phải được theo dõi là khoản phải thu theo hợp đồng. Khi hủy, ngân hàng cần thu hồi USD hoặc xử lý nghĩa vụ thanh toán; không chỉ hoàn phần VND đã thu rồi bỏ qua số USD đã giao.

## 6. Hoàn giao dịch khách hàng bán ngoại tệ cho ngân hàng

Trong chiều bán, khách giao ngoại tệ B cho ngân hàng và nhận đồng tiền A. Nếu hoàn sau khi giao dịch hoàn tất, ngân hàng trả lại ngoại tệ B và thu hồi/điều chỉnh số tiền A đã trả cho khách theo điều khoản.

### 6.1. Ví dụ hoàn theo tỷ giá gốc

Khách bán 1.000 USD cho ngân hàng:

- Tỷ giá mua USD đã chốt: 24.700 VND/USD.
- Ngân hàng trả khách: 24.700.000 VND.
- Khách đã giao 1.000 USD.
- Điều khoản cho phép hoàn theo tỷ giá gốc nếu khách trả lại đủ VND trong thời hạn quy định.

Khi hoàn:

- Khách hoàn lại 24.700.000 VND theo nghĩa vụ.
- Ngân hàng trả lại 1.000 USD.
- Phí ban đầu và phí hoàn xử lý riêng theo thỏa thuận.
- Chỉ đóng hồ sơ khi cả hai chân tiền đã được xác nhận.

### 6.2. Nếu trả lại USD theo tỷ giá mới

Nếu hợp đồng quy định ngân hàng bán lại USD theo tỷ giá bán hiện tại 25.100 VND/USD, số VND cần thu để trả 1.000 USD là 25.100.000 VND. Chênh lệch 400.000 VND so với số VND ngân hàng đã trả lúc đầu là rủi ro tỷ giá theo cơ chế giao dịch ngược, không phải khoản phí tự ý áp dụng.

### 6.3. Ngân hàng đã nhận USD nhưng chưa trả VND

Nếu ngân hàng đã nhận ngoại tệ nhưng chưa thanh toán VND, hủy theo điều khoản có thể chỉ cần trả lại USD và giải phóng nghĩa vụ VND chưa thực hiện. Không tạo bút toán thu hồi VND nếu khách chưa nhận tiền.

## 7. Cách tính số tiền hoàn và chênh lệch tỷ giá

Phải tính theo chiều giao dịch và điều khoản hoàn. Không áp một công thức duy nhất cho mọi trường hợp.

### 7.1. Hoàn theo tỷ giá gốc

Với giao dịch mua ngoại tệ B bằng A:

\[
\text{Giá trị hoàn bằng A}
=
\text{Số lượng B được hoàn}
\times
\text{Tỷ giá gốc A/B}
\]

Công thức chỉ áp dụng nếu điều khoản quy định hoàn theo tỷ giá gốc và khách trả đủ đồng tiền B tương ứng.

### 7.2. Hoàn theo tỷ giá mua/bán lại tại thời điểm hoàn

Nếu khách mua B từ ngân hàng rồi bán lại B, giá trị A có thể được tính:

\[
\text{Tiền A hoàn}
=
\text{Số lượng B ngân hàng mua lại}
\times
\text{Tỷ giá mua B tại thời điểm hoàn}
\]

Nếu khách bán B cho ngân hàng rồi mua lại B, số tiền A cần thu có thể là:

\[
\text{Tiền A thu lại}
=
\text{Số lượng B ngân hàng bán lại}
\times
\text{Tỷ giá bán B tại thời điểm hoàn}
\]

Tỷ giá mua và tỷ giá bán khác nhau. Phải chọn đúng chiều báo giá theo vai trò ngân hàng trong giao dịch ngược.

### 7.3. Phí và khoản được hoàn

\[
\text{Tiền thực trả khách}
=
\text{Giá trị hoàn theo điều khoản}
+ \text{Phí được hoàn}
- \text{Phí hủy/hoàn hợp lệ}
- \text{Khoản phải thu hợp lệ khác}
\]

Mỗi thành phần phải có căn cứ. Không khấu trừ phí chưa được công bố hoặc không thuộc điều kiện giao dịch.

### 7.4. Hoàn một phần

Nếu khách chỉ trả lại một phần ngoại tệ hoặc hợp đồng cho phép hoàn một phần:

- Tính số tiền hoàn theo số lượng ngoại tệ thực nhận lại.
- Cập nhật số lượng đã hoàn và còn lại.
- Phân bổ phí theo điều khoản: theo tỷ lệ, cố định mỗi lần hay không hoàn.
- Không hoàn vượt số tiền gốc hoặc số lượng ngoại tệ đã nhận.
- Giữ phần còn lại ở trạng thái chưa hoàn.
- Không đóng giao dịch gốc khi còn nghĩa vụ chưa được xử lý.

Ví dụ khách mua 1.000 USD, đã nhận đủ; thỏa thuận cho phép hoàn tối đa 400 USD. Khách trả lại 250 USD. Nếu hoàn theo tỷ giá gốc 25.000 VND/USD, giá trị VND hoàn là 6.250.000 VND trước phí. Số lượng còn chưa hoàn là 750 USD, trong đó 600 USD không thuộc phạm vi hoàn theo giới hạn 400 USD và 150 USD còn lại trong hạn mức hoàn có thể được xử lý nếu khách tiếp tục trả USD.

## 8. Bút toán hai chân tiền khi hoàn

Giao dịch ngoại tệ có hai đồng tiền. Bút toán hoàn phải thể hiện đồng tiền ngân hàng nhận lại và đồng tiền ngân hàng trả ra. Tài khoản kế toán cụ thể phụ thuộc sơ đồ của ngân hàng; ví dụ dưới đây chỉ minh họa.

Các bảng dưới đây mô tả luồng ghi nhận theo từng sổ tiền tệ để người học theo dõi hai chân giao nhận. Đây không phải là một bút toán Nợ/Có duy nhất có thể cộng trực tiếp VND với USD. Sổ cái tổng hợp phải quy đổi theo đồng tiền hạch toán của ngân hàng, dùng tỷ giá ghi sổ và ghi nhận chênh lệch ngoại hối theo chính sách kế toán.

### 8.1. Giao dịch gốc: khách mua 1.000 USD bằng VND

Giả sử ngân hàng nhận 25.000.000 VND và giao 1.000 USD:

**Chân VND**

| Tài khoản kế toán minh họa | Nợ (VND) | Có (VND) |
|---|---:|---:|
| Nghĩa vụ tiền gửi khách hàng | 25.000.000 |  |
| Tài khoản đối ứng giao dịch ngoại tệ VND |  | 25.000.000 |

**Chân USD**

| Tài khoản kế toán minh họa | Nợ (USD) | Có (USD) |
|---|---:|---:|
| Tài khoản đối ứng giao dịch ngoại tệ USD | 1.000 |  |
| Tiền mặt/nostro USD xuất ra |  | 1.000 |

Hai đồng tiền được theo dõi theo sổ tiền tệ riêng; không cộng trực tiếp VND và USD thành một tổng.

### 8.2. Hoàn theo tỷ giá gốc

Khách trả lại 1.000 USD, ngân hàng hoàn 25.000.000 VND:

**Chân USD nhận lại**

| Tài khoản kế toán minh họa | Nợ (USD) | Có (USD) |
|---|---:|---:|
| Tiền mặt/nostro USD nhận lại | 1.000 |  |
| Tài khoản đối ứng giao dịch ngoại tệ USD |  | 1.000 |

**Chân VND trả khách**

| Tài khoản kế toán minh họa | Nợ (VND) | Có (VND) |
|---|---:|---:|
| Tài khoản đối ứng giao dịch ngoại tệ VND | 25.000.000 |  |
| Nghĩa vụ tiền gửi khách hàng |  | 25.000.000 |

Nếu ngân hàng dùng tài khoản trung gian cho giao dịch FX, cần ghi nhận và tất toán tài khoản trung gian theo từng chân. Không dùng một bút toán quy đổi ròng để che việc chưa nhận đủ USD.

Ở sổ cái tổng hợp, hai chân được quy đổi về đồng tiền hạch toán để cân đối. Nếu giá trị ghi sổ của 1.000 USD khác 25.000.000 VND hoặc giá trị VND hoàn, phần chênh lệch được ghi nhận vào tài khoản lãi/lỗ ngoại hối hoặc tài khoản liên quan theo chính sách. Tài khoản đối ứng trong ví dụ chỉ là tài khoản theo dõi nghiệp vụ, không thay thế sơ đồ tài khoản chính thức.

### 8.3. Hoàn theo tỷ giá mua lại hiện tại

Nếu ngân hàng nhận 1.000 USD và hoàn 24.800.000 VND, cần ghi nhận giá trị theo quy tắc kế toán ngoại tệ, tỷ giá ghi sổ và khoản lãi/lỗ chênh lệch. Ví dụ minh họa:

- Tiền USD nhận lại: 1.000 USD.
- Tiền VND trả khách: 24.800.000 VND.
- Giá trị ghi sổ USD theo tỷ giá gốc có thể khác 24.800.000 VND.
- Phần chênh lệch được hạch toán vào tài khoản lãi/lỗ ngoại hối hoặc tài khoản liên quan theo chính sách.

Không tự kết luận lãi/lỗ chỉ bằng phép trừ giữa hai số VND nếu sổ kế toán ghi nhận ngoại tệ theo tỷ giá và phương pháp đánh giá riêng.

### 8.4. Giao dịch gốc chưa hoàn tất

Nếu ngân hàng mới giữ chỗ VND và chưa giao USD, khi hủy:

- Giải phóng khoản giữ chỗ VND.
- Nếu đã thu VND vào sổ cái, ghi Có trả khách theo căn cứ.
- Không ghi Nợ tiền USD nhận lại vì chưa từng giao USD.
- Phí hủy chỉ ghi nhận nếu điều khoản cho phép và sự kiện tính phí đã phát sinh.

### 8.5. Phí hoàn

Phí hoàn phải được tách riêng khỏi giá trị ngoại tệ. Nếu phí được thu bằng VND, ghi nhận theo đồng tiền VND. Nếu phí bằng ngoại tệ, ghi nhận theo đồng tiền phí và quy tắc quy đổi kế toán. Không khấu trừ phí vào lượng USD trả lại nếu hợp đồng quy định thu riêng bằng VND.

## 9. Ngày giá trị và giao dịch ngoại tệ có kỳ hạn

Ngày giao dịch, ngày giá trị và ngày hoàn có thể khác nhau. Với giao dịch spot, ngày giá trị theo lịch và quy tắc sản phẩm; với giao dịch forward, hai bên cam kết trao đổi tiền ở ngày tương lai.

### 9.1. Giao dịch spot

Nếu khách mua ngoại tệ giao ngay nhưng ngân hàng chưa chuyển tiền, việc hủy có thể phụ thuộc cut-off và trạng thái thanh toán. Nếu đã giao tiền mặt hoặc chuyển ngoại tệ, phải hoàn theo điều khoản đã thực hiện.

### 9.2. Giao dịch forward

Với giao dịch kỳ hạn, khách và ngân hàng đã chốt số tiền, tỷ giá kỳ hạn và ngày giá trị tương lai. Nếu khách yêu cầu hủy trước ngày đáo hạn:

- Kiểm tra điều khoản chấm dứt trước hạn.
- Xác định giá trị thị trường hiện tại của nghĩa vụ còn lại theo phương pháp được thỏa thuận.
- Tính chi phí/lãi lỗ unwind và phí nếu có.
- Xác định đồng tiền thanh toán khoản chênh lệch.
- Phê duyệt theo hạn mức và phân quyền.
- Ghi nhận giao dịch đóng vị thế và nghĩa vụ thanh toán riêng.

Không hoàn theo tỷ giá spot hiện tại nếu hợp đồng forward quy định công thức mark-to-market hoặc khoản bồi hoàn khác. Không coi việc hủy forward là trả lại tiền gốc nếu trước ngày giá trị chưa có tiền nào được trao đổi.

### 9.3. Đổi ngày giá trị

Nếu hai bên đồng ý dời ngày giá trị, đây có thể là sửa đổi giao dịch gốc hoặc giao dịch rollover theo hợp đồng. Cần tính lại lãi suất/điểm kỳ hạn, phí và chênh lệch nếu điều khoản quy định. Không ghi nhận là hoàn toàn bộ giao dịch nếu nghĩa vụ chỉ được dời ngày.

## 10. Phí, hạn mức và quyền phê duyệt

Hoàn giao dịch ngoại tệ có thể tạo thêm rủi ro thị trường và rủi ro thanh khoản. Cần kiểm tra hạn mức và thẩm quyền theo chiều giao dịch gốc lẫn giao dịch hoàn.

| Kiểm soát | Nội dung |
|---|---|
| Hạn mức giao dịch gốc | Số tiền ngoại tệ tối đa được mua/bán cho khách hàng. |
| Hạn mức giao dịch hoàn | Số tiền/giá trị quy đổi được phép hoàn hoặc unwind. |
| Hạn mức vị thế ngoại tệ | Ảnh hưởng vị thế mua/bán của ngân hàng sau khi nhận/trả lại ngoại tệ. |
| Hạn mức quầy/kho quỹ | Khả năng nhận/trả tiền mặt theo đồng tiền. |
| Hạn mức thanh toán | Khả năng chuyển tiền qua tài khoản nostro/ngân hàng đại lý. |
| Quyền phê duyệt | Cấp phê duyệt theo số tiền, loại tiền, khách hàng và mức chênh lệch. |
| Phí hủy/hoàn | Phí theo biểu phí hoặc điều khoản, có sự kiện tính phí rõ. |
| Rủi ro tỷ giá | Lãi/lỗ khi tỷ giá hoàn khác tỷ giá gốc theo điều khoản. |

### 10.1. Hoàn không được vượt số tiền gốc

Nếu giao dịch gốc là 1.000 USD, tổng lượng USD đã hoàn hoặc đã thu hồi không được vượt 1.000 USD, trừ trường hợp có giao dịch mới riêng. Nếu hoàn một phần, phần đã hoàn phải được loại khỏi số còn có thể hoàn.

### 10.2. Kiểm tra hạn mức theo thời điểm hoàn

Hạn mức có thể thay đổi từ ngày giao dịch gốc đến ngày hoàn. Ngân hàng cần xác định hoàn là tất toán nghĩa vụ gốc hay giao dịch ngoại tệ ngược mới theo chính sách. Nếu là giao dịch mới, kiểm tra hạn mức và quyền phê duyệt tại thời điểm hoàn; nếu là thực hiện quyền hoàn đã cam kết, áp dụng quy tắc quản trị rủi ro và phê duyệt được quy định cho nghĩa vụ đó.

### 10.3. Không thu phí trùng do gửi lại yêu cầu

Một yêu cầu hoàn bị gửi lại do timeout không được tạo hai khoản phí hủy/hoàn hoặc hai giao dịch unwind. Phí dịch vụ tra soát riêng chỉ phát sinh nếu khách hàng yêu cầu dịch vụ đó và biểu phí quy định.

## 11. Phân biệt retry yêu cầu hoàn với hai yêu cầu hoàn hợp lệ

Một giao dịch gốc có thể nhận nhiều thông điệp yêu cầu hoàn do khách hàng bấm gửi lại hoặc đối tác truyền lại. Ngân hàng phải bảo đảm cùng một yêu cầu hoàn chỉ tạo một tác động tài chính.

**Retry cùng yêu cầu hoàn** là cùng mã yêu cầu hoàn, cùng giao dịch gốc, cùng số lượng ngoại tệ và cùng công thức hoàn. Các lần truyền phải trả trạng thái của yêu cầu hoàn gốc.

**Hai yêu cầu hoàn hợp lệ** có thể là hai phần hoàn độc lập được hợp đồng cho phép, có mã yêu cầu riêng, tổng số tiền không vượt phần còn được hoàn và mỗi phần có xác nhận/phê duyệt riêng.

| Tình huống | Cách nhận diện | Xử lý |
|---|---|---|
| Cùng mã yêu cầu hoàn gửi lại | Cùng mã hoàn, mã giao dịch gốc và nội dung. | Trả trạng thái gốc; không trả tiền/nhận tiền lần hai. |
| Cùng mã hoàn nhưng đổi số lượng hoặc tỷ giá | Định danh trùng, nội dung kinh tế khác. | Từ chối xung đột; yêu cầu sửa có kiểm soát hoặc mã mới. |
| Hai yêu cầu hoàn từng phần riêng | Hai mã hoàn, hai xác nhận; tổng trong giới hạn còn lại. | Xử lý riêng, cập nhật số lượng còn được hoàn. |
| Hai yêu cầu hoàn cùng số tiền nhưng khác giao dịch gốc | Hai mã gốc khác nhau. | Xử lý độc lập nếu từng giao dịch đủ điều kiện. |
| Cùng giao dịch gốc có một yêu cầu hoàn đang chờ | Chưa rõ kết quả của lần đầu. | Tra cứu yêu cầu gốc; không tạo yêu cầu mới có thể hoàn trùng. |
| Một yêu cầu hoàn đã hoàn tất được gửi lại | Có bút toán hoàn và trạng thái cuối. | Trả kết quả đã hoàn; không tạo thêm bút toán. |

### 11.1. Ví dụ một yêu cầu hoàn bị gửi lại

Khách mua 1.000 USD, sau đó yêu cầu hoàn theo tỷ giá gốc. Khách gửi yêu cầu hoàn mã FXR-001. Ngân hàng nhận yêu cầu, nhận lại USD và chuyển VND nhưng phản hồi cuối bị timeout. Khách gửi lại cùng mã FXR-001.

Ngân hàng tra cứu giao dịch hoàn gốc, xác nhận số USD đã nhận và số VND đã trả, rồi trả trạng thái hoàn tất. Không nhận thêm 1.000 USD hoặc trả thêm 25.000.000 VND.

### 11.2. Hai lần hoàn từng phần hợp lệ

Thỏa thuận cho phép hoàn tối đa 400 USD. Khách yêu cầu hoàn 150 USD với mã FXR-001, sau đó yêu cầu hoàn 250 USD với mã FXR-002. Nếu cả hai yêu cầu có xác nhận riêng và đủ điều kiện, tổng 400 USD được hoàn. Nếu khách gửi lại FXR-001, đó vẫn là retry của phần 150 USD và không tạo thêm lần hoàn.

## 12. Timeout và giao dịch hoàn chưa rõ kết quả

Timeout có thể xảy ra trước hoặc sau khi một chân tiền đã được giao. Không được kết luận hoàn thất bại chỉ vì chưa nhận được phản hồi.

| Thời điểm timeout | Bằng chứng cần tra cứu | Cách xử lý |
|---|---|---|
| Trước khi tiếp nhận yêu cầu hoàn | Nhật ký yêu cầu và mã giao dịch gốc. | Xác định yêu cầu đã tồn tại chưa; chỉ tạo một hồ sơ hoàn. |
| Sau phê duyệt, trước nhận ngoại tệ | Trạng thái phê duyệt và giao nhận. | Giữ yêu cầu chờ; chưa ghi nhận đã nhận lại ngoại tệ. |
| Đã nhận USD nhưng chưa trả VND | Phiếu thu/kho quỹ hoặc sao kê tài khoản USD. | Theo dõi nghĩa vụ VND phải trả; không yêu cầu khách nộp USD lần nữa. |
| Đã trả VND nhưng phản hồi timeout | Bút toán VND, mã chuyển tiền và bằng chứng khách nhận. | Trả trạng thái gốc; không trả VND lần hai. |
| Đã gửi lệnh chuyển ngoại tệ nhưng chưa xác nhận | Mã tham chiếu ngân hàng đại lý/nostro và trạng thái. | Tra cứu dòng tiền; không tạo lệnh chuyển thứ hai. |
| Một chân đã hoàn, chân kia đang chờ | Bằng chứng giao nhận từng đồng tiền. | Giữ trạng thái hoàn một phần/đang xử lý; theo dõi khoản phải trả/phải thu. |
| Đã hoàn đủ hai chân nhưng phản hồi cuối bị mất | Sổ phụ hai đồng tiền và mã bút toán. | Trả kết quả hoàn tất của yêu cầu gốc. |

### 12.1. Một chân tiền đã hoàn, chân còn lại chưa hoàn

Ví dụ khách đã trả lại 1.000 USD cho ngân hàng, nhưng ngân hàng chưa chuyển VND. Hồ sơ phải ở trạng thái đang xử lý/đã nhận USD, còn nghĩa vụ trả VND. Không báo đã hoàn tất và không ghi nhận lại USD khi yêu cầu bị gửi lại.

Nếu ngân hàng đã chuyển VND nhưng chưa nhận lại USD, cần theo dõi khoản phải thu USD và áp dụng biện pháp theo hợp đồng. Không tự ghi Có thêm VND hoặc đóng hồ sơ.

### 12.2. Không tìm thấy lệnh hoàn nhưng có dòng tiền

Nếu sổ phụ có dòng tiền trả khách hoặc nhận ngoại tệ mà không tìm thấy hồ sơ hoàn, phải đưa vào khoản chờ xác định và tra soát theo mã giao dịch gốc. Không tự tạo hồ sơ hoàn mới chỉ để khớp bút toán.

## 13. Tải cao, độ trễ và tính đúng của số dư

Nhiều yêu cầu hoàn có thể đến đồng thời cho cùng giao dịch gốc, nhất là khi khách hàng không nhận được xác nhận. Ngân hàng phải khóa đúng phần số tiền còn được hoàn và kiểm soát hai chân tiền.

### 13.1. Không hoàn vượt số tiền gốc

Nếu giao dịch gốc là 1.000 USD và đã hoàn 300 USD, phần còn có thể hoàn tối đa là 700 USD theo điều khoản. Hai yêu cầu hoàn đồng thời 500 USD mỗi yêu cầu không được cùng đọc số dư hoàn còn lại 1.000 USD rồi cùng được chấp nhận. Tổng phần đã hoàn và đang được giữ cho hoàn không được vượt giới hạn.

### 13.2. Kiểm soát đồng thời hai chân tiền

Mỗi yêu cầu hoàn cần theo dõi riêng:

- Số lượng ngoại tệ đã nhận lại.
- Số tiền đồng tiền đối ứng đã trả.
- Phí đã thu/hoàn.
- Chênh lệch tỷ giá.
- Số lượng còn có thể hoàn.
- Khoản phải thu/phải trả đang chờ.

Không đóng yêu cầu khi mới hoàn một chân. Nếu phải thực hiện theo nhiều bước, trạng thái phải phản ánh đúng chân nào đã hoàn tất và chân nào còn nghĩa vụ.

### 13.3. Độ trễ và SLA

Cần xác định SLA cho:

- Kiểm tra điều kiện hoàn và quyền yêu cầu.
- Báo giá/công thức tỷ giá hoàn.
- Phê duyệt yêu cầu hoàn.
- Nhận ngoại tệ hoặc thu hồi tiền đã giao.
- Chuyển trả đồng tiền đối ứng.
- Ghi sổ hai chân và phí.
- Đối soát ngân hàng đại lý/kho quỹ.
- Tra soát khi một chân tiền chưa rõ kết quả.

Theo dõi P95/P99, tỷ lệ hoàn đúng SLA, số yêu cầu hoàn đang chờ, tuổi khoản phải thu/phải trả, tỷ lệ hoàn trùng và chênh lệch FX chưa phân bổ. SLA trả phản hồi không đồng nghĩa cả hai chân tiền đã hoàn tất.

### 13.4. Hai giao dịch gốc độc lập

Hai giao dịch FX riêng có thể cùng khách hàng, cùng cặp tiền, cùng số tiền và cùng tỷ giá. Mỗi giao dịch có mã gốc và thỏa thuận riêng; yêu cầu hoàn phải gắn đúng mã. Không gộp hai giao dịch gốc chỉ vì dữ liệu giống nhau.

## 14. Đối soát giao dịch gốc và hoàn

Đối soát phải thực hiện theo từng đồng tiền và từng chân giao nhận, không chỉ theo giá trị quy đổi VND.

| Nguồn | Dữ liệu đối chiếu | Mục tiêu |
|---|---|---|
| Thỏa thuận giao dịch gốc | Mã gốc, cặp tiền, số lượng, tỷ giá, ngày giá trị và điều kiện hoàn. | Xác định nghĩa vụ ban đầu và quyền hoàn. |
| Hồ sơ yêu cầu hoàn | Mã hoàn, số lượng, lý do, công thức tỷ giá và phê duyệt. | Chứng minh yêu cầu đúng điều kiện. |
| Sổ phụ đồng tiền A | Tiền khách đã trả/được hoàn, phí và bút toán. | Đối chiếu chân tiền A. |
| Sổ phụ đồng tiền B | Ngoại tệ đã giao/nhận lại, tài khoản ngoại tệ hoặc tiền mặt. | Đối chiếu chân tiền B. |
| Sổ kho quỹ | Phiếu thu/chi ngoại tệ, kiểm đếm và người giao nhận. | Chứng minh tiền mặt thực tế. |
| Tài khoản nostro/đại lý | Chuyển tiền đi/về, mã tham chiếu và ngày giá trị. | Chứng minh dòng ngoại tệ qua bên ngoài. |
| Sổ phí | Phí gốc, phí hoàn, khoản được hoàn và mã sự kiện. | Tránh thu/hoàn phí trùng. |
| Sổ lãi/lỗ ngoại hối | Tỷ giá ghi sổ, tỷ giá hoàn và chênh lệch. | Giải thích kết quả ngoại hối. |

### 14.1. Các phép đối chiếu

- Số lượng ngoại tệ đã giao trong giao dịch gốc phải khớp số lượng đã nhận lại cộng phần còn chưa hoàn.
- Số tiền đồng tiền đối ứng đã trả phải khớp công thức hoàn theo thỏa thuận và số lượng ngoại tệ thực nhận lại.
- Phí được giữ/hoàn phải khớp biểu phí và điều khoản.
- Mọi khoản giữ chỗ phải được giải phóng hoặc chuyển thành bút toán cuối đúng một lần.
- Mỗi giao dịch hoàn phải liên kết với một mã gốc và không vượt số lượng còn được hoàn.
- Chênh lệch tỷ giá phải được ghi nhận vào tài khoản phù hợp, không gộp sai vào phí.
- Các lệnh chuyển ngoại tệ qua đại lý phải khớp sao kê nostro và ngày giá trị.

### 14.2. Đối soát hai đồng tiền riêng biệt

Không cộng 1.000 USD và 25.000.000 VND thành một tổng tiền. Đối chiếu riêng số dư USD và VND, sau đó quy đổi để báo cáo lãi/lỗ theo tỷ giá kế toán phù hợp. Nếu thiếu 100 USD nhưng VND đã trả đủ, hồ sơ vẫn chưa hoàn tất dù tổng giá trị quy đổi có thể gần khớp.

### 14.3. Phân loại sai lệch

| Sai lệch | Dấu hiệu | Xử lý |
|---|---|---|
| Đã nhận ngoại tệ nhưng chưa trả đồng tiền đối ứng | Sổ USD tăng, sổ VND chưa có bút toán trả. | Theo dõi khoản phải trả VND và thời hạn hoàn. |
| Đã trả VND nhưng chưa nhận ngoại tệ | Sổ VND giảm, sổ USD chưa tăng. | Theo dõi khoản phải thu USD, tra soát dòng tiền và không đóng hồ sơ. |
| Tỷ giá hoàn sai điều khoản | Số tiền đối ứng không tái lập được từ công thức đã chấp thuận. | Tính lại, phê duyệt điều chỉnh và ghi nhận chênh lệch đúng. |
| Phí hoàn bị thu hai lần | Cùng mã hoàn có hai khoản phí. | Giữ khoản hợp lệ và hoàn/điều chỉnh khoản trùng. |
| Hoàn vượt số tiền gốc | Tổng số lượng hoàn lớn hơn số lượng được hoàn. | Dừng phần vượt, tra soát và xử lý thu hồi theo thẩm quyền. |
| Cùng yêu cầu hoàn ghi hai lần | Hai bút toán trả cùng đồng tiền và cùng mã hoàn. | Xác định bút toán trùng và xử lý theo quy trình sai sót. |
| Hai giao dịch gốc bị gộp | Hai mã gốc riêng nhưng chỉ một hồ sơ hoàn. | Tách lại từng nghĩa vụ và đối soát từng giao dịch. |
| Giao dịch gốc đã hủy nhưng vẫn có lệnh hoàn | Hủy trước giao tiền nhưng yêu cầu hoàn vẫn ghi nhận nhận lại ngoại tệ. | Kiểm tra trạng thái; loại bỏ bút toán không có chân tiền thực tế. |

## 15. Ngoại lệ nghiệp vụ

| Ngoại lệ | Cách xử lý |
|---|---|
| Khách hàng yêu cầu hoàn sau khi hết thời hạn | Kiểm tra điều khoản; từ chối hoặc chuyển cấp nếu có ngoại lệ được phép. |
| Khách trả lại thiếu ngoại tệ | Chỉ hoàn theo phần thực nhận nếu điều khoản cho phép; theo dõi phần còn thiếu. |
| Ngoại tệ trả lại không đúng loại/đồng tiền | Không tự quy đổi; xác minh điều khoản và khả năng nhận. |
| Tiền mặt ngoại tệ không đủ tiêu chuẩn nhận | Xử lý theo quy tắc kho quỹ; không ghi nhận đã nhận đủ trước khi kiểm đếm. |
| Chuyển khoản ngoại tệ bị ngân hàng đại lý từ chối | Theo dõi tiền quay về, phí trung gian và trạng thái lệnh gốc. |
| Tài khoản nhận VND bị đóng/phong tỏa | Xử lý khoản phải trả theo quy tắc; không chuyển sang tài khoản khác nếu chưa có căn cứ. |
| Tỷ giá hoàn biến động mạnh | Áp dụng đúng công thức hợp đồng, hạn mức và cấp phê duyệt. |
| Giao dịch forward có giá trị thị trường âm | Tính chi phí unwind theo thỏa thuận và phê duyệt; không gọi là hoàn gốc. |
| Khách hàng mất chứng từ gốc | Tra cứu hồ sơ điện tử và xác thực quyền; không bỏ yêu cầu xác minh. |
| Một chân tiền đi qua đại lý chưa xác nhận | Giữ trạng thái chờ; không đánh dấu hoàn tất dựa trên lệnh đã gửi. |
| Có tranh chấp về tỷ giá/phí | Bảo toàn báo giá, xác nhận khách hàng và phiên bản biểu phí; chuyển cấp giải quyết. |
| Nghi ngờ giao dịch bị lợi dụng | Tạm dừng theo quy trình kiểm soát và xác minh; không giải ngân hoàn khi chưa đủ thẩm quyền. |

## 16. Tiêu chí nghiệm thu nghiệp vụ

Các tiêu chí dưới đây kiểm tra hoàn giao dịch ngoại tệ theo đúng điều kiện đã thỏa thuận. Tỷ giá, phí, thời hạn và hạn mức cụ thể lấy từ hợp đồng và cấu hình sản phẩm.

| Mã | Tình huống | Kết quả bắt buộc |
|---|---|---|
| AC-01 | Khách mua ngoại tệ, đã chấp thuận nhưng chưa giao tiền. | Hủy theo điều khoản; không tạo giao dịch mua lại ngoại tệ. |
| AC-02 | Khách mua ngoại tệ, VND đã giữ chỗ nhưng chưa giao ngoại tệ. | Giải phóng giữ chỗ khi hủy hợp lệ; không ghi nhận khách trả lại ngoại tệ. |
| AC-03 | Khách mua ngoại tệ, đã trả VND nhưng ngân hàng chưa giao ngoại tệ. | Hoàn VND theo điều khoản và xác nhận chưa có chân ngoại tệ được giao. |
| AC-04 | Khách mua ngoại tệ, hai chân tiền đã giao, hoàn theo tỷ giá gốc. | Nhận lại đủ ngoại tệ và trả đúng giá trị VND theo tỷ giá gốc, phí theo thỏa thuận. |
| AC-05 | Khách mua ngoại tệ, hoàn theo tỷ giá mua lại tại ngày hoàn. | Dùng đúng chiều tỷ giá mua, ngày áp dụng và công thức đã chấp thuận. |
| AC-06 | Khách bán ngoại tệ cho ngân hàng, hai chân tiền đã giao. | Nhận lại VND theo điều khoản và trả đúng số lượng ngoại tệ; đối chiếu cả hai chân. |
| AC-07 | Ngân hàng đã nhận ngoại tệ nhưng chưa trả VND. | Theo dõi nghĩa vụ VND; không ghi nhận đã hoàn đủ hoặc nhận ngoại tệ lần hai. |
| AC-08 | Ngân hàng đã trả VND nhưng chưa nhận lại ngoại tệ. | Theo dõi khoản phải thu ngoại tệ; không đóng hồ sơ. |
| AC-09 | Hoàn một phần giao dịch gốc. | Tổng số lượng hoàn không vượt giới hạn; cập nhật số còn lại và phí đúng công thức. |
| AC-10 | Khách yêu cầu hoàn sau thời hạn được phép. | Từ chối hoặc chuyển phê duyệt ngoại lệ theo điều khoản; không tự áp dụng tỷ giá. |
| AC-11 | Phí giao dịch gốc được quy định không hoàn. | Không cộng phí vào số tiền hoàn; hiển thị rõ căn cứ. |
| AC-12 | Có phí hủy/hoàn theo hợp đồng. | Thu đúng một lần, đúng bên chịu và đúng sự kiện phát sinh. |
| AC-13 | Cùng mã yêu cầu hoàn được gửi lại sau timeout. | Trả trạng thái gốc; không trả tiền/nhận tiền hoặc thu phí lần hai. |
| AC-14 | Hai yêu cầu hoàn từng phần có mã riêng. | Xử lý độc lập; tổng phần hoàn không vượt hạn mức còn lại. |
| AC-15 | Hai giao dịch gốc có cùng khách hàng, cặp tiền và số tiền. | Hoàn theo từng mã gốc; không gộp hai nghĩa vụ. |
| AC-16 | Cùng mã hoàn nhưng thay đổi số lượng hoặc tỷ giá. | Từ chối xung đột hoặc yêu cầu sửa có kiểm soát; giữ nội dung gốc. |
| AC-17 | Giao dịch forward bị chấm dứt trước ngày giá trị. | Tính unwind theo công thức hợp đồng và phê duyệt; không coi là trả lại tiền gốc nếu chưa giao tiền. |
| AC-18 | Chuyển ngoại tệ qua đại lý chưa xác nhận nhận tiền. | Giữ trạng thái chờ; chỉ hoàn tất khi có bằng chứng dòng tiền. |
| AC-19 | Tỷ giá hoàn khác tỷ giá gốc theo điều khoản. | Tính và hạch toán chênh lệch FX riêng; không gộp vào phí. |
| AC-20 | Giao dịch gốc bị ghi sai số tiền/tỷ giá. | Xử lý sửa sai theo chứng từ và thẩm quyền; không dùng quy trình hoàn thị trường để che lỗi. |
| AC-21 | Hai yêu cầu hoàn đồng thời cho cùng phần số tiền còn lại. | Chỉ chấp nhận trong giới hạn còn được hoàn; không hoàn vượt số gốc. |
| AC-22 | Timeout sau khi đã nhận ngoại tệ nhưng trước trả đồng tiền đối ứng. | Tra cứu sổ tiền tệ và chứng từ; không yêu cầu nhận lại ngoại tệ lần hai. |
| AC-23 | Timeout sau khi đã trả đồng tiền đối ứng. | Trả trạng thái hoàn gốc; không chuyển tiền lần hai. |
| AC-24 | Tải cao với nhiều yêu cầu hoàn cùng một giao dịch gốc. | Kiểm soát số lượng còn được hoàn và hai chân tiền nhất quán; P95/P99 đạt SLA. |
| AC-25 | Đối soát cuối ngày giữa VND, ngoại tệ, phí, nostro và kho quỹ. | Mỗi giao dịch có đủ mã gốc/mã hoàn; số lượng từng đồng tiền và bút toán khớp; khoản chờ có người xử lý. |

Một ca nghiệm thu phải lưu mã giao dịch gốc, điều khoản hoàn, báo giá và tỷ giá, số lượng từng đồng tiền, ngày giá trị, phí, phê duyệt, mã yêu cầu hoàn, bút toán hai chân, chứng từ kho quỹ/nostro và kết quả đối soát. Với retry, phải chứng minh nhiều lần truyền cùng một yêu cầu không tạo thêm lần nhận/trả tiền. Với hai yêu cầu hoàn hợp lệ, phải có mã riêng và tổng giá trị không vượt phần được hoàn.

## 17. Checklist xử lý hoàn giao dịch ngoại tệ

- Giao dịch gốc là khách mua hay bán ngoại tệ?
- Cặp đồng tiền, số lượng và tỷ giá gốc đã được khách chấp thuận chưa?
- Giao dịch đang ở trước hay sau mốc giao nhận/quyết toán?
- Khách đã giao tiền chưa; ngân hàng đã giao ngoại tệ chưa?
- Điều khoản cho phép hủy, hoàn toàn bộ hay hoàn một phần?
- Tỷ giá hoàn là tỷ giá gốc hay tỷ giá mua/bán lại tại thời điểm hoàn?
- Ngày giá trị và thời hạn yêu cầu có còn hiệu lực không?
- Phí nào được hoàn, phí nào không hoàn và phí hủy nào được phép thu?
- Có lệnh hoàn nào đang chờ hoặc đã hoàn tất cho cùng phần tiền không?
- Khách đã trả lại đủ ngoại tệ hoặc đồng tiền đối ứng chưa?
- Hai chân tiền đã được ghi nhận và đối chiếu riêng chưa?
- Chênh lệch tỷ giá được tách khỏi phí và hạch toán đúng chưa?
- Hạn mức, quyền phê duyệt và vị thế ngoại tệ đã được kiểm tra chưa?
- Timeout đã được tra cứu theo mã yêu cầu hoàn gốc chưa?
- Tổng số lượng hoàn có vượt số lượng gốc/giới hạn hợp đồng không?
- Sao kê, kho quỹ, tài khoản nostro và sổ phí có khớp không?

Chỉ kết luận giao dịch ngoại tệ đã hoàn tất khi nghĩa vụ theo thỏa thuận được thực hiện đầy đủ: đúng chiều mua/bán, đúng công thức tỷ giá, đúng phí, đúng ngày giá trị và có bằng chứng hai chân tiền đã được giao/nhận hoặc tất toán. Hủy trước khi giao tiền, sửa sai bút toán và unwind sau khi đã giao tiền phải có trạng thái, căn cứ và bút toán riêng. Mọi yêu cầu gửi lại phải liên kết với mã gốc để tránh hoàn trùng; các giao dịch độc lập vẫn được xử lý riêng. Đối soát theo từng đồng tiền giúp giải thích được số dư, khoản phải thu/phải trả và lãi/lỗ ngoại hối.

