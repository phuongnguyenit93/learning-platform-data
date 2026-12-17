# Hủy hoặc hoàn tác giải ngân khi tiền chưa được sử dụng

## 1. Bản chất nghiệp vụ

Giải ngân là sự kiện ngân hàng thực hiện nghĩa vụ cấp tiền theo hợp đồng tín dụng đã ký và điều kiện giải ngân đã được đáp ứng. Khi giải ngân được ghi nhận, dư nợ gốc của khách hàng thường tăng; tiền được ghi Có vào tài khoản khách hàng hoặc được chuyển trực tiếp cho người thụ hưởng theo phương thức đã duyệt.

Sau giải ngân, khách hàng có thể phát hiện không còn nhu cầu sử dụng vốn, khoản thanh toán bị hủy, nhà cung cấp chưa giao hàng, lệnh giải ngân bị lập sai hoặc ngân hàng phát hiện giao dịch bị ghi nhận trùng. Nếu tiền vẫn chưa được sử dụng, các bên có thể xem xét hủy phần giải ngân hoặc hoàn trả phần tiền chưa dùng. Tuy nhiên, phải xác định đúng trạng thái giao dịch và bản chất pháp lý/kế toán trước khi giảm dư nợ.

Một yêu cầu “hủy giải ngân” có thể rơi vào những tình huống khác nhau:

- Lệnh giải ngân chưa được ngân hàng chấp nhận hoặc chưa hạch toán: hủy yêu cầu trước khi tạo dư nợ.
- Khoản vay đã ghi Nợ/Có nhưng tiền vẫn còn nguyên và có thể xác định: xử lý hoàn trả/đảo phần giải ngân theo hợp đồng và thẩm quyền.
- Tiền đã chuyển cho nhà cung cấp nhưng lệnh thanh toán chưa hoàn tất: tra cứu và hủy/thu hồi lệnh thanh toán nếu còn khả năng.
- Tiền đã đến người thụ hưởng hoặc đã được khách hàng sử dụng: không thể coi là chưa giải ngân chỉ vì khách hàng không còn muốn dùng vốn; phải xử lý thu hồi tiền hoặc trả nợ theo hợp đồng.
- Chỉ một phần tiền chưa sử dụng: xem xét xử lý đúng phần đó; phần đã sử dụng vẫn là dư nợ.
- Một lệnh giải ngân bị gửi lại do timeout: phải tra cứu giao dịch gốc, không tạo thêm dư nợ hoặc hoàn trả hai lần.

Mục tiêu nghiệp vụ là xác định số tiền thực tế đã được giải ngân, số tiền khách hàng còn nắm giữ/chưa sử dụng, số tiền đã chi, khoản tiền đã thu hồi và dư nợ gốc còn lại. Việc hủy/hoàn tác phải có căn cứ, đúng thẩm quyền, liên kết được với giao dịch gốc và không làm sai lệch lãi, phí, hạn mức, tài sản bảo đảm hoặc lịch trả nợ.

## 2. Phân biệt các khái niệm

| Khái niệm | Bản chất | Tác động đến dư nợ |
|---|---|---|
| Hủy yêu cầu giải ngân | Dừng một yêu cầu trước khi ngân hàng thực hiện/ghi sổ | Không phát sinh dư nợ cho yêu cầu đó |
| Hủy lần rút đã được chấp nhận nhưng chưa hạch toán | Thu hồi quyết định thực hiện lần rút trước điểm ghi sổ, nếu quy trình cho phép | Không tăng dư nợ; giải phóng phần hạn mức đã dành |
| Đảo bút toán giải ngân | Sửa một bút toán sai/trùng hoặc giao dịch được phép hoàn tác sau khi đã ghi sổ | Giảm đúng phần dư nợ đã ghi tăng sai hoặc được hoàn tác hợp lệ |
| Khách hàng hoàn trả tiền chưa sử dụng | Tiền đã được giải ngân, khách hàng chuyển trả lại ngân hàng | Ghi giảm dư nợ khi tiền trả được xác nhận và hạch toán |
| Trả nợ trước hạn | Khách hàng chủ động trả một phần/toàn bộ khoản vay theo hợp đồng | Giảm dư nợ; có thể phát sinh phí hoặc điều kiện trả trước |
| Thu hồi lệnh thanh toán | Yêu cầu ngân hàng thanh toán dừng/thu hồi khoản tiền chuyển cho người thụ hưởng | Không tự động giảm dư nợ; chỉ giảm khi khoản tiền đã quay về và được hạch toán |
| Hủy hạn mức chưa sử dụng | Chấm dứt phần cam kết tín dụng chưa rút theo quyết định/hợp đồng | Không làm giảm dư nợ đã giải ngân |

Các khái niệm này không thay thế nhau. Ví dụ khách hàng đã nhận 5 tỷ đồng vào tài khoản, sau đó yêu cầu trả lại vì không còn nhu cầu. Đây là khoản vay đã giải ngân và khách hàng hoàn trả/trả trước; không mặc nhiên xóa lịch sử giải ngân như thể giao dịch chưa từng xảy ra.

## 3. Khi nào có thể coi tiền chưa được sử dụng?

“Chưa sử dụng” phải được xác định theo mục đích vay, phương thức giải ngân và trạng thái tiền thực tế. Không chỉ căn cứ vào lời đề nghị của khách hàng hoặc số dư tài khoản tại một thời điểm.

### 3.1. Tiền còn trong tài khoản nhận giải ngân

Có thể xem xét là chưa sử dụng khi:

- Số tiền giải ngân đã được ghi Có vào đúng tài khoản.
- Số tiền còn lại có thể xác định và đối chiếu với giao dịch giải ngân.
- Không có lệnh chi đã hoàn tất cho mục đích vay.
- Không có khoản rút tiền mặt, chuyển đi hoặc sử dụng khác làm mất khả năng truy vết.
- Không bị phong tỏa, cấn trừ hoặc dùng để thanh toán nghĩa vụ khác ngoài điều kiện đã duyệt.
- Sao kê và sổ phụ thể hiện được dòng tiền từ lúc giải ngân đến thời điểm đề nghị.

Nếu tài khoản có nhiều nguồn tiền, không được tự động coi toàn bộ số dư là tiền giải ngân còn nguyên. Cần xác định dòng tiền theo quy tắc truy vết được ngân hàng chấp nhận và theo thỏa thuận với khách hàng.

### 3.2. Tiền chuyển giữa các tài khoản của cùng khách hàng

Khách hàng có thể chuyển tiền từ tài khoản nhận giải ngân sang tài khoản khác cùng chủ sở hữu. Việc chuyển nội bộ không nhất thiết đồng nghĩa vốn đã được sử dụng cho mục đích vay, nhưng ngân hàng phải truy vết được:

- Chủ sở hữu tài khoản nguồn và đích.
- Số tiền và thời điểm chuyển.
- Tài khoản đích còn giữ tiền hay đã phát sinh giao dịch chi.
- Việc chuyển có phù hợp phương án sử dụng vốn và thỏa thuận kiểm soát dòng tiền không.

Không kết luận tiền còn nguyên chỉ vì tiền được chuyển sang tài khoản khác của cùng khách hàng. Cũng không tự kết luận tiền đã được sử dụng nếu việc chuyển nội bộ chỉ nhằm quản lý dòng tiền và vẫn đáp ứng điều kiện của khoản vay.

### 3.3. Lệnh thanh toán đã tạo nhưng chưa hoàn tất

Nếu khách đã lập lệnh chuyển cho nhà cung cấp nhưng lệnh đang ở trạng thái chờ, cần phân biệt:

- Lệnh mới tạo, chưa được ngân hàng chấp nhận.
- Lệnh đã được chấp nhận nhưng chưa gửi ra hệ thống thanh toán.
- Lệnh đã gửi đi nhưng chưa có kết quả.
- Lệnh đã được quyết toán/ghi Có người thụ hưởng.
- Lệnh bị từ chối, hủy hoặc trả lại.

Chỉ khi có xác nhận lệnh đã hủy hoặc tiền đã quay về, ngân hàng mới xác định được phần tiền đó còn có thể hoàn trả/đảo. Timeout không phải bằng chứng lệnh thanh toán chưa đi.

### 3.4. Tiền đã đến nhà cung cấp

Nếu ngân hàng đã chuyển tiền và người thụ hưởng đã nhận, khoản giải ngân đã được sử dụng theo phương thức thanh toán đó, kể cả khi:

- Nhà cung cấp chưa giao hàng.
- Hợp đồng mua bán bị hủy sau đó.
- Khách hàng và nhà cung cấp đang tranh chấp.
- Khách hàng muốn đổi nhà cung cấp.

Khi nhà cung cấp hoàn tiền, khoản tiền hoàn phải được xác minh và hạch toán riêng. Chỉ khi tiền hoàn về ngân hàng hoặc tài khoản khách hàng theo cơ chế được duyệt, ngân hàng mới xử lý giảm dư nợ tương ứng.

### 3.5. Tiền mặt đã rút

Nếu khách hàng đã rút tiền mặt, khó xác định tiền còn nguyên chỉ bằng số dư tài khoản. Cần có chứng từ sử dụng vốn, xác nhận của khách hàng, kiểm tra thực tế hoặc bằng chứng khác theo chính sách. Không coi tiền mặt là chưa sử dụng chỉ vì khách hàng cam kết đang giữ.

## 4. Các trạng thái giải ngân cần quản lý

| Trạng thái | Ý nghĩa | Hướng xử lý |
|---|---|---|
| Nháp | Khách hàng mới lập đề nghị | Có thể sửa/hủy theo quyền |
| Chờ kiểm tra | Đang kiểm tra điều kiện, chứng từ và hạn mức | Chưa được ghi nhận dư nợ |
| Chờ phê duyệt | Đang chờ cấp có thẩm quyền chấp thuận | Không thực hiện giải ngân |
| Đã phê duyệt | Lần rút được duyệt trong phạm vi cụ thể | Chưa chắc tiền đã được chuyển/ghi sổ |
| Đã dành hạn mức | Phần hạn mức được giữ cho lần rút | Chưa phải dư nợ nếu chưa hạch toán |
| Chờ hạch toán | Lệnh giải ngân đã được chấp nhận, đang chờ ghi sổ | Không tạo yêu cầu mới cùng giao dịch |
| Đã hạch toán giải ngân | Dư nợ tăng và tiền được ghi Có/chuyển đi | Theo dõi việc sử dụng vốn |
| Đang chuyển tiền | Lệnh thanh toán tới người thụ hưởng đang xử lý | Chờ kết quả thanh toán |
| Đã thanh toán | Người thụ hưởng đã nhận/tiền đã quyết toán | Không coi là tiền chưa sử dụng |
| Bị từ chối | Yêu cầu không được thực hiện | Giải phóng khoản dành nếu có |
| Đã hủy trước hạch toán | Yêu cầu dừng trước khi phát sinh dư nợ | Giải phóng hạn mức dành |
| Chờ xác minh kết quả | Timeout hoặc chưa có phản hồi chắc chắn | Tra cứu giao dịch gốc, không gửi lặp |
| Đề nghị hoàn trả | Khách hàng đề nghị trả lại tiền đã giải ngân | Kiểm tra số tiền còn lại và căn cứ |
| Đang thu hồi thanh toán | Ngân hàng đang yêu cầu dừng/thu hồi lệnh | Chưa giảm dư nợ khi tiền chưa về |
| Đã nhận tiền hoàn | Tiền hoàn đã được xác nhận vào tài khoản | Có thể hạch toán giảm dư nợ theo phê duyệt |
| Đã đảo/hoàn tác | Bút toán gốc được đảo hợp lệ | Kiểm tra dư nợ, lãi, phí và hạn mức |
| Đã trả nợ trước hạn | Khoản tiền được hạch toán là trả nợ | Áp dụng điều khoản trả trước |
| Hoàn tất | Các bút toán và trạng thái liên quan đã khớp | Lưu hồ sơ và đối soát |

Trạng thái tổng của lần giải ngân phải phản ánh đồng thời trạng thái khoản vay, tài khoản nhận tiền và lệnh thanh toán. Không chuyển sang “đã hủy” chỉ vì người dùng bấm nút hủy khi lệnh đã được gửi đi.

## 5. Hồ sơ cần có khi đề nghị hủy hoặc hoàn tác

### 5.1. Hồ sơ khoản vay

- Mã khách hàng/CIF và pháp nhân vay.
- Mã hợp đồng tín dụng, khế ước nhận nợ hoặc phụ lục.
- Mã hạn mức và mã lần giải ngân.
- Số tiền gốc, đồng tiền, ngày giải ngân và ngày giá trị.
- Lãi suất, kỳ tính lãi, phí và lịch trả nợ.
- Mục đích sử dụng vốn được duyệt.
- Tài khoản nhận tiền hoặc thông tin người thụ hưởng.
- Điều kiện giải ngân và phê duyệt kèm theo.

### 5.2. Hồ sơ yêu cầu hủy/hoàn trả

- Đề nghị của khách hàng hoặc biên bản phát hiện sai sót nội bộ.
- Lý do hủy/hoàn trả.
- Số tiền đề nghị xử lý và phần tiền đã sử dụng.
- Thời điểm phát hiện và thời điểm đề nghị.
- Xác nhận người ký có thẩm quyền.
- Phương thức hoàn tiền: tài khoản khách hàng, tài khoản ngân hàng hay tài khoản người thụ hưởng.
- Xác nhận khách hàng chấp nhận việc điều chỉnh dư nợ, lãi, phí và lịch trả.
- Phê duyệt của cấp có thẩm quyền theo quy trình.

### 5.3. Bằng chứng dòng tiền

- Sao kê tài khoản nhận giải ngân từ trước giao dịch đến thời điểm đề nghị.
- Sổ phụ và mã bút toán giải ngân.
- Các giao dịch ghi Nợ sau giải ngân.
- Lệnh thanh toán và trạng thái qua từng hệ thống.
- Xác nhận của người thụ hưởng nếu đã chuyển tiền.
- Chứng từ hoàn tiền hoặc giao dịch trả lại.
- Số dư tài khoản và khoản giữ/phong tỏa.
- Dữ liệu đối chiếu giữa core loan, tài khoản thanh toán và hệ thống thanh toán.

### 5.4. Bằng chứng mục đích sử dụng

Đối chiếu hợp đồng mua hàng, hóa đơn, đơn hàng, biên bản giao nhận, nghiệm thu, chứng từ thanh toán và xác nhận nhà cung cấp. Nếu khoản vay được giải ngân theo phương án nhiều khoản chi, phải xác định khoản nào đã chi, khoản nào chưa chi và khoản nào đã được hoàn lại.

Không chỉ dựa vào một văn bản khách hàng tự lập để kết luận toàn bộ tiền chưa sử dụng nếu sao kê có giao dịch chi ra.

## 6. Xác định số tiền được phép hủy/hoàn trả

### 6.1. Công thức xác định phần chưa sử dụng

Một cách tổng hợp nghiệp vụ:

~~~text
Số tiền giải ngân đã ghi nhận
= Số tiền đã ghi Nợ khoản vay/ghi Có tiền hoặc thanh toán

Số tiền đã sử dụng được xác minh
= Các khoản chi hợp lệ đã hoàn tất
  + Khoản chi khác đã phát sinh nghĩa vụ theo quy tắc

Số tiền chưa sử dụng có thể xem xét hoàn trả
= Số tiền giải ngân đã ghi nhận
  - Số tiền đã sử dụng được xác minh
  - Khoản tiền đang chờ thanh toán/đang tranh chấp
  - Khoản bị phong tỏa hoặc không đủ căn cứ xác định
~~~

Đây là cách phân loại để thẩm định, không phải công thức hạch toán thay thế hợp đồng. Ngân hàng phải xác định khoản nào thực sự đã sử dụng và khoản nào còn có thể thu hồi.

### 6.2. Không dùng số dư cuối kỳ làm bằng chứng duy nhất

Giả sử khách nhận giải ngân 5 tỷ đồng, sau đó tài khoản có số dư 5,2 tỷ đồng. Không thể kết luận 5 tỷ giải ngân còn nguyên vì 5,2 tỷ có thể gồm tiền kinh doanh mới thu về, còn khoản giải ngân đã được dùng để thanh toán nhà cung cấp.

Ngược lại, nếu số dư còn 2 tỷ đồng thì cũng không thể mặc định 2 tỷ đó là phần giải ngân chưa dùng nếu tài khoản có nhiều dòng tiền. Phải đối chiếu luồng tiền, mục đích, thời điểm và cơ chế truy vết được chấp nhận.

### 6.3. Khoản chi đang chờ

Nếu khách đã lập lệnh thanh toán 1 tỷ đồng nhưng lệnh chưa có kết quả cuối:

- Không cộng 1 tỷ vào tiền chưa sử dụng có thể hoàn trả.
- Giữ trạng thái chờ xác minh.
- Tra cứu mã thanh toán gốc.
- Nếu lệnh bị hủy và tiền đã quay về, cập nhật lại số tiền còn có thể hoàn trả.
- Nếu lệnh đã quyết toán, phân loại là đã sử dụng theo mục đích thanh toán.

### 6.4. Khoản tiền bị giữ hoặc phong tỏa

Khoản tiền đang bị giữ để bảo đảm một lệnh thanh toán, nghĩa vụ khác hoặc yêu cầu pháp lý không được coi là tiền tự do có thể hoàn trả. Phải xác định ai có quyền giải phóng và điều kiện giải phóng.

## 7. Hủy trước khi ghi nhận giải ngân

### 7.1. Điều kiện hủy

Có thể hủy yêu cầu trước hạch toán khi:

- Lệnh giải ngân chưa ghi tăng dư nợ.
- Tiền chưa được ghi Có vào tài khoản khách hàng hoặc người thụ hưởng.
- Chưa có lệnh thanh toán không thể hủy.
- Khách hàng có quyền yêu cầu hủy hoặc ngân hàng có căn cứ từ chối/thay đổi.
- Cấp phê duyệt/đơn vị vận hành có thẩm quyền chấp thuận.

Nếu lần rút đã được phê duyệt nhưng chưa thực hiện, phải xác định việc hủy có làm chấm dứt cam kết của ngân hàng hay chỉ hủy lần rút cụ thể. Hạn mức chưa sử dụng có thể vẫn còn hiệu lực.

### 7.2. Trạng thái và tác động

Khi hủy hợp lệ trước hạch toán:

- Không ghi nhận dư nợ gốc.
- Không ghi Có tài khoản tiền gửi khách hàng.
- Giải phóng phần hạn mức đã dành cho lần rút.
- Hủy/đóng lệnh giải ngân theo mã gốc.
- Hủy lệnh thanh toán liên quan nếu chưa được gửi hoặc còn khả năng hủy.
- Phí cam kết/hủy chỉ thu nếu hợp đồng và biểu phí quy định.
- Lịch trả nợ chưa bắt đầu đối với phần chưa giải ngân, trừ nghĩa vụ phí/cam kết khác.

### 7.3. Ví dụ

Khách hàng được phê duyệt rút 3 tỷ đồng nhưng yêu cầu hủy trước khi ngân hàng ghi sổ. Hệ thống đã dành 3 tỷ đồng trong hạn mức:

~~~text
Dư nợ trước hủy:              4 tỷ đồng
Hạn mức được duyệt:           10 tỷ đồng
Khoản rút đang được dành:      3 tỷ đồng
Hạn mức còn có thể rút trước hủy: 3 tỷ đồng
~~~

Sau khi hủy:

~~~text
Dư nợ vẫn là:                  4 tỷ đồng
Khoản rút đang được dành:      0 đồng
Hạn mức còn có thể rút:        6 tỷ đồng
~~~

Giả định không có cam kết hoặc khoản phong tỏa khác. Việc giải phóng 3 tỷ đồng không phải là trả nợ vì khoản đó chưa từng trở thành dư nợ.

## 8. Hoàn trả/đảo sau khi đã hạch toán giải ngân

### 8.1. Khi nào được xem xét?

Sau khi giải ngân đã ghi sổ, việc hoàn tác chỉ được xem xét khi có căn cứ phù hợp, ví dụ:

- Ghi nhận trùng do cùng một yêu cầu bị xử lý hai lần.
- Ghi sai số tiền, sai tài khoản hoặc sai người thụ hưởng và có thể khắc phục hợp lệ.
- Khoản giải ngân được thực hiện nhưng giao dịch thanh toán bị hủy, tiền đã quay về và hợp đồng/quy trình cho phép xử lý.
- Khách hàng đề nghị trả lại phần tiền chưa sử dụng và ngân hàng chấp thuận theo hợp đồng/quy định.
- Phát hiện sai sót nghiệp vụ cần đảo bút toán và tái lập đúng.

Không tự động đảo khoản vay hợp lệ chỉ vì khách hàng đổi ý. Nếu tiền đã được giải ngân hợp lệ, yêu cầu trả lại thường phải xử lý như khoản trả nợ trước hạn hoặc hoàn trả theo thỏa thuận.

### 8.2. Điều kiện trước khi hạch toán giảm dư nợ

- Xác định đúng mã giải ngân gốc.
- Xác định đúng số tiền chưa sử dụng/được hoàn trả.
- Tiền đã về tài khoản ngân hàng hoặc được ghi Có chắc chắn.
- Không có giao dịch thanh toán còn treo đối với phần tiền đó.
- Xác định cách xử lý lãi, phí và ngày giá trị.
- Có phê duyệt theo thẩm quyền.
- Xác định phần hạn mức được khôi phục theo hợp đồng.
- Cập nhật lịch trả nợ và tài khoản liên quan.

Không giảm dư nợ khi khách mới gửi lệnh chuyển tiền trả lại nhưng giao dịch chưa được xác nhận.

### 8.3. Đảo bút toán sai và trả nợ trước hạn

Nếu bút toán giải ngân bị ghi trùng do lỗi xử lý, ngân hàng có thể đảo bút toán trùng theo quy trình sửa sai, liên kết với bút toán gốc và chứng minh khoản tiền tương ứng không được khách sử dụng hợp lệ.

Nếu khoản giải ngân ban đầu là đúng và khách tự nguyện hoàn trả, ghi nhận khoản trả nợ trước hạn. Hai trường hợp có thể có cách tính lãi, phí, báo cáo và xử lý hạn mức khác nhau.

### 8.4. Không xóa lịch sử

Không xóa bút toán giải ngân gốc hoặc ghi đè trạng thái lịch sử. Hoàn tác phải là một sự kiện có mã tham chiếu, thời điểm, người thực hiện, lý do, phê duyệt và bút toán đối ứng. Nhờ đó ngân hàng có thể tái lập được chuỗi sự kiện.

## 9. Hoàn trả một phần khi tiền chỉ được sử dụng một phần

Ví dụ khách hàng được giải ngân 5 tỷ đồng:

- Đã thanh toán nhà cung cấp: 3 tỷ đồng.
- Còn lại trong tài khoản và được xác minh chưa sử dụng: 2 tỷ đồng.

Nếu ngân hàng chấp thuận hoàn trả phần chưa dùng:

- 2 tỷ đồng được ghi nhận là khoản trả gốc/điều chỉnh theo căn cứ đã phê duyệt.
- 3 tỷ đồng đã sử dụng tiếp tục là dư nợ gốc.
- Lãi được tính lại theo số dư gốc và ngày hiệu lực phù hợp.
- Lịch trả nợ được điều chỉnh nếu cần và được chấp thuận.
- Hạn mức được khôi phục phần đã trả chỉ khi khoản vay quay vòng và hợp đồng cho phép.

Không đảo toàn bộ 5 tỷ đồng vì 3 tỷ đã được sử dụng. Cũng không coi phần 2 tỷ còn trong tài khoản là tự động được trả nếu còn lệnh chi, khoản giữ hoặc nghĩa vụ khác.

## 10. Giải ngân trực tiếp cho nhà cung cấp

### 10.1. Ngân hàng thanh toán thay cho khách hàng

Trong một số phương thức, ngân hàng ghi nhận dư nợ và chuyển tiền trực tiếp cho nhà cung cấp. Tài khoản khách hàng có thể không nhận khoản tiền giải ngân.

Khi đó, cần đối chiếu:

- Khế ước nhận nợ/lần rút.
- Hóa đơn/hợp đồng và số tiền phải trả.
- Lệnh thanh toán từ ngân hàng.
- Tài khoản người thụ hưởng.
- Trạng thái chuyển tiền và quyết toán.
- Xác nhận nhà cung cấp đã nhận tiền.

Không dùng số dư tài khoản khách hàng để kết luận tiền chưa được sử dụng vì tiền có thể đã được chuyển thẳng ra ngoài.

### 10.2. Nhà cung cấp chưa giao hàng

Nếu nhà cung cấp đã nhận tiền nhưng chưa giao hàng, khoản giải ngân vẫn đã được thực hiện theo phương thức thanh toán. Ngân hàng phải xử lý rủi ro hợp đồng mua bán và nguồn thu hồi:

- Yêu cầu khách hàng làm rõ nghĩa vụ nhà cung cấp.
- Xác định có quyền hủy giao dịch thanh toán/đòi hoàn tiền không.
- Thu thập xác nhận hủy hợp đồng và cam kết hoàn tiền.
- Theo dõi khoản phải thu/tiền hoàn.
- Chỉ giảm dư nợ khi tiền hoàn đã về và được hạch toán.

### 10.3. Nhà cung cấp hoàn tiền

Khi nhà cung cấp hoàn 1 tỷ đồng:

- Xác định tiền hoàn đúng người gửi, đúng giao dịch và đúng đồng tiền.
- Đối chiếu số tiền hoàn với khoản thanh toán gốc.
- Xác định có phí ngân hàng/chi phí chuyển tiền bị khấu trừ không.
- Ghi Có tiền vào tài khoản phù hợp.
- Hạch toán giảm dư nợ 1 tỷ hoặc số tiền thực nhận theo phê duyệt và hợp đồng.
- Xử lý chênh lệch còn lại riêng; không tự coi phần phí bị trừ là đã trả gốc.

Nếu nhà cung cấp hoàn tiền trực tiếp cho khách hàng, ngân hàng cần xác minh dòng tiền và kiểm soát việc khách hàng sử dụng khoản hoàn theo thỏa thuận tín dụng.

### 10.4. Bút toán giải ngân trực tiếp và trạng thái clearing

Giả sử hợp đồng **CON-240**, lần giải ngân **DRW-240**, lệnh thanh toán **PAY-240** chuyển 4.000.000.000 VND trực tiếp cho Nhà cung cấp B (**BEN-B**). Đây là bút toán khái niệm để minh họa thời điểm ghi nhận khoản vay và thời điểm thanh toán; tài khoản GL cụ thể phải ánh xạ theo COA và quy trình thanh toán của ngân hàng. Hồ sơ và từng Journal ID phải tham chiếu tối thiểu Contract ID, Drawdown ID, Payment ID, beneficiary, amount, currency và trạng thái clearing.

**Phương án qua clearing — ghi nhận khoản vay trước, quyết toán thanh toán sau:**

| Sự kiện | Tài khoản Nợ | Tài khoản Có | Số tiền | Tham chiếu/trạng thái |
|---|---|---|---:|---|
| Giải ngân được ghi nhận, dư nợ tăng | Cho vay khách hàng - dư nợ gốc | Phải trả thanh toán/clearing | 4.000.000.000 | CON-240, DRW-240, PAY-240, BEN-B; POSTED, clearing pending |
| Lệnh thanh toán được quyết toán | Phải trả thanh toán/clearing | Nostro/tiền thanh toán | 4.000.000.000 | Cùng PAY-240; clearing settled |

Mỗi entry cân bằng riêng: tổng Nợ bằng tổng Có 4.000.000.000 VND. Entry đầu tiên là thời điểm ghi nhận khoản vay và tăng dư nợ gốc; entry thứ hai chỉ tất toán nghĩa vụ clearing và giảm Nostro, không ghi tăng dư nợ lần nữa. Vì tiền đi thẳng cho nhà cung cấp, không ghi Có CASA/tài khoản tiền gửi của bên vay.

**Phương án hạch toán trực tiếp tại settlement:**

| Sự kiện | Tài khoản Nợ | Tài khoản Có | Số tiền | Tham chiếu/trạng thái |
|---|---|---|---:|---|
| Giải ngân và thanh toán được xác nhận cùng lúc | Cho vay khách hàng - dư nợ gốc | Nostro/tiền thanh toán | 4.000.000.000 | CON-240, DRW-240, PAY-240, BEN-B; settled |

Entry này cân bằng 4.000.000.000 VND. Đây là phương án thay thế cho mô hình qua clearing; không đồng thời tạo entry ghi tăng dư nợ vào clearing rồi lại ghi Nợ khoản vay ở settlement. Không ghi Có CASA của bên vay.

**Reject, return và UNKNOWN:**

- Nếu lệnh bị reject trước khi ghi nhận giải ngân, không tạo bút toán dư nợ; giải phóng phần hạn mức/reservation sau khi xác minh lệnh gốc đã dừng.
- Nếu đã ghi nhận theo phương án clearing nhưng clearing xác nhận reject và tiền chưa rời ngân hàng, giữ clearing payable cho đến khi có kết quả chắc chắn; sau đó đảo đúng entry giải ngân: Nợ Phải trả thanh toán/clearing, Có Cho vay khách hàng - dư nợ gốc, bằng đúng số tiền bị reject. Entry đảo cân bằng; chỉ khôi phục cam kết/hạn mức theo hợp đồng và phê duyệt.
- Nếu payment đã settlement rồi mới được nhà cung cấp/đối tác trả lại, khi tiền thực nhận: Nợ Nostro/tiền thanh toán, Có Phải trả tiền hoàn/suspense. Khi đã đối chiếu đúng PAY-240, BEN-B, amount/currency và được duyệt giảm gốc: Nợ Phải trả tiền hoàn/suspense, Có Cho vay khách hàng - dư nợ gốc. Mỗi entry cân bằng theo số tiền thực nhận; return một phần chỉ ghi theo phần đã về và được chấp thuận.
- Nếu loan posting đã POSTED nhưng clearing hoặc return còn UNKNOWN, tiếp tục giữ dư nợ đã ghi nhận và khoản phải trả/tiền hoàn ở đúng tài khoản clearing hoặc suspense; không đảo dư nợ hay giải phóng clearing chỉ vì timeout. Nếu chính kết quả ghi nhận drawdown còn UNKNOWN, giữ reservation/hạn mức đang dành, tra cứu Journal ID và Payment ID; không giả định dư nợ đã tăng hoặc tạo lần giải ngân mới trước khi xác định trạng thái gốc.
- Retry cùng DRW-240 hoặc cùng PAY-240 phải tra cứu và trả trạng thái gốc, không tạo thêm loan posting hay payment. Một Drawdown ID khác là lần giải ngân độc lập và phải có phê duyệt, hạn mức và tham chiếu riêng.

Khi đối soát, tổng dư nợ theo DRW-240 phải chỉ tăng một lần; clearing payable phải khớp payment đã POSTED nhưng chưa settled; các khoản reject/return phải có entry đảo hoặc thu hồi tương ứng, reference và bằng chứng tiền. Không dùng bút toán clearing để làm tăng dư nợ lần thứ hai.

## 11. Tác động đến dư nợ, số dư và hạn mức

### 11.1. Dư nợ gốc

Dư nợ gốc chỉ tăng khi khoản giải ngân được ghi nhận theo mô hình hạch toán. Dư nợ giảm khi khoản trả gốc/đảo hợp lệ được ghi Có vào khoản vay. Một yêu cầu hủy chưa hạch toán không làm thay đổi dư nợ.

### 11.2. Số dư tài khoản khách hàng

Nếu giải ngân vào tài khoản khách hàng:

- Khi giải ngân: số dư tiền gửi tăng theo số tiền ghi Có.
- Khi khách chuyển trả ngân hàng: số dư tiền gửi giảm theo lệnh trả.
- Nếu ngân hàng phong tỏa phần tiền chờ xử lý: số dư sổ cái có thể không đổi nhưng số dư khả dụng giảm.

Nếu ngân hàng giải ngân trực tiếp cho nhà cung cấp, tài khoản tiền gửi khách hàng có thể không biến động; khoản vay vẫn tăng nếu ngân hàng đã thực hiện nghĩa vụ giải ngân.

### 11.3. Hạn mức quay vòng và không quay vòng

Với hạn mức quay vòng, khoản gốc đã trả có thể khôi phục hạn mức sử dụng nếu:

- Hợp đồng quy định được rút lại.
- Hạn mức còn hiệu lực và còn thời gian rút.
- Không có điều kiện tạm dừng/vi phạm.
- Khoản trả đã được ghi nhận.

Với khoản vay không quay vòng, trả gốc hoặc hoàn trả phần giải ngân không tự tạo quyền rút lại. Nếu khách muốn vay lại, cần có căn cứ phê duyệt và lần giải ngân mới.

### 11.4. Khoản cam kết chưa giải ngân

Hủy một lần rút chưa hạch toán có thể giải phóng phần hạn mức đã dành nhưng không nhất thiết chấm dứt toàn bộ cam kết cấp tín dụng. Chấm dứt hạn mức chưa sử dụng là một quyết định riêng, theo hợp đồng và thẩm quyền.

### 11.5. Tài sản bảo đảm

Hoàn trả phần giải ngân không tự động giải chấp tài sản bảo đảm. Tài sản có thể đang bảo đảm cho toàn bộ nghĩa vụ theo hợp đồng, gồm dư nợ còn lại, lãi, phí và nghĩa vụ khác. Chỉ giải chấp khi đáp ứng điều kiện và được phê duyệt.

## 12. Bút toán minh họa

Bút toán cụ thể phụ thuộc sơ đồ tài khoản và phương thức giải ngân của ngân hàng. Các ví dụ dưới đây chỉ minh họa biến động dư nợ và tiền.

### 12.1. Giải ngân vào tài khoản khách hàng

Ngân hàng giải ngân 5 tỷ đồng:

~~~text
Nợ  Cho vay khách hàng - dư nợ gốc       5.000.000.000
Có  Tiền gửi thanh toán khách hàng       5.000.000.000
~~~

Sau bút toán, dư nợ khoản vay tăng 5 tỷ đồng và số dư tiền gửi khách hàng tăng 5 tỷ đồng.

### 12.2. Khách hàng hoàn trả 2 tỷ đồng gốc chưa sử dụng

Khi tiền trả đã về và được chấp nhận hạch toán giảm gốc:

~~~text
Nợ  Tiền gửi thanh toán khách hàng       2.000.000.000
Có  Cho vay khách hàng - dư nợ gốc       2.000.000.000
~~~

Nếu tiền được chuyển từ ngân hàng khác, tài khoản Nợ có thể là tài khoản thanh toán/clearing phù hợp thay vì tiền gửi khách hàng tại chính ngân hàng.

### 12.3. Đảo bút toán giải ngân bị ghi trùng

Giả sử có hai bút toán ghi tăng dư nợ 5 tỷ đồng cùng xuất phát từ một mã giải ngân do lỗi xử lý, trong khi chỉ một lần chuyển tiền thực tế được thực hiện. Nếu xác minh bút toán thứ hai là ghi trùng và không tạo thêm quyền sử dụng vốn:

~~~text
Nợ  Tiền gửi/clearing/tài khoản điều chỉnh liên quan  5.000.000.000
Có  Cho vay khách hàng - dư nợ gốc                    5.000.000.000
~~~

Tài khoản Nợ cụ thể phụ thuộc tiền đã đi đâu và cách sửa sai. Không ghi bút toán này chỉ vì hai khoản cùng số tiền; phải chứng minh bút toán thứ hai là trùng, xác định đúng tài khoản đối ứng và có phê duyệt.

### 12.4. Thu hồi tiền từ nhà cung cấp

Nếu ngân hàng nhận lại 1 tỷ đồng từ nhà cung cấp và được phê duyệt giảm gốc:

~~~text
Nợ  Tiền thanh toán/clearing nhận tiền hoàn  1.000.000.000
Có  Cho vay khách hàng - dư nợ gốc           1.000.000.000
~~~

Nếu tiền hoàn trước hết được ghi vào tài khoản khách hàng, có thể phát sinh bút toán qua tiền gửi khách hàng và sau đó thu nợ. Chuỗi bút toán phải phản ánh đúng đường đi thực tế, không tạo thêm một khoản thu gốc.

### 12.5. Lãi đã phát sinh

Nếu lãi đã được ghi nhận trong thời gian khoản vay tồn tại, việc hoàn trả gốc không tự xóa lãi đã phát sinh. Ngân hàng tính lại lãi theo số dư và ngày hiệu lực được chấp nhận; khoản lãi thu thừa (nếu có) được điều chỉnh theo chính sách và hợp đồng.

## 13. Lãi, phí và ngày hiệu lực hoàn tác

### 13.1. Ngày bắt đầu tính lãi

Xác định theo hợp đồng và ngày giá trị giải ngân. Không tự lấy ngày khách yêu cầu hủy làm ngày kết thúc tính lãi nếu tiền đã được sử dụng hoặc nghĩa vụ đã phát sinh trước đó.

### 13.2. Hủy trước hạch toán

Nếu chưa phát sinh dư nợ, thông thường không có lãi gốc cho lần rút đó. Tuy nhiên, phí cam kết, phí hủy hoặc chi phí đã phát sinh có thể vẫn áp dụng theo hợp đồng/biểu phí.

### 13.3. Hoàn trả sau hạch toán

Lãi cần tính đến ngày tiền trả được ghi nhận theo điều khoản và quy tắc giá trị. Nếu ngân hàng chấp thuận đảo sai sót với hiệu lực hồi tố, cách điều chỉnh lãi phải có căn cứ, được phê duyệt và lưu dấu vết; không tự ý lùi ngày để xóa lãi.

### 13.4. Phí

Phân biệt:

- Phí giải ngân.
- Phí chuyển tiền.
- Phí cam kết trên hạn mức chưa sử dụng.
- Phí trả nợ trước hạn.
- Phí hủy/sửa đổi.
- Phí bên thứ ba hoặc phí ngân hàng đại lý.

Không tự hoàn toàn bộ phí khi hoàn trả gốc. Xác định dịch vụ nào đã được thực hiện, phí nào không hoàn theo hợp đồng, phí nào cần hoàn do sai sót của ngân hàng và khoản nào đã bị đối tác thu.

### 13.5. Lãi đã thu và lãi chưa thu

Nếu khách đã trả lãi cho kỳ có phần gốc được hoàn trả, phải tính lại theo ngày hiệu lực và quy tắc phân bổ. Phần lãi thừa có thể được hoàn, bù trừ hoặc giữ theo thỏa thuận; cần có thông báo và bút toán riêng.

## 14. Khoản vay ngoại tệ

Nếu giải ngân bằng USD/EUR và hoàn trả bằng cùng loại tiền, phải đối chiếu:

- Số tiền gốc ngoại tệ đã giải ngân.
- Số ngoại tệ thực nhận lại.
- Tỷ giá kế toán tại ngày giải ngân và ngày hoàn trả.
- Tỷ giá quy đổi hạn mức.
- Phí chuyển tiền và phí ngân hàng đại lý.
- Chênh lệch tỷ giá theo chính sách kế toán/hợp đồng.

Không lấy số VND hoàn trả quy đổi theo tỷ giá hiện tại để mặc định bằng số gốc ngoại tệ ban đầu. Nếu hợp đồng cho phép trả bằng đồng tiền khác, phải dùng tỷ giá tất toán theo điều khoản và ghi nhận chênh lệch riêng.

Nếu hoàn trả ngoại tệ về sau thời điểm giải ngân, giá trị quy đổi hạn mức có thể khác dù số dư gốc ngoại tệ giảm đúng số tiền. Đây là hai phép đo riêng; không dùng chênh lệch tỷ giá quản trị để thay đổi số tiền gốc của khoản vay.

## 15. Phân biệt hủy một lần rút và chấm dứt hạn mức

### 15.1. Hủy một lần rút

Chỉ hủy một yêu cầu cụ thể. Hạn mức tổng vẫn có thể tiếp tục hiệu lực và khách hàng có thể gửi yêu cầu khác nếu hợp đồng cho phép.

### 15.2. Chấm dứt phần hạn mức chưa sử dụng

Ngân hàng hoặc khách hàng có thể chấm dứt cam kết chưa sử dụng theo điều khoản. Cần xác định:

- Phần hạn mức chưa sử dụng còn bao nhiêu.
- Có phí cam kết/hủy không.
- Ngày chấm dứt có hiệu lực.
- Các yêu cầu rút đang chờ xử lý.
- Nghĩa vụ đã giải ngân còn tồn tại.
- Tài sản bảo đảm có tiếp tục bảo đảm dư nợ hiện hữu không.

Chấm dứt hạn mức chưa sử dụng không xóa dư nợ đã giải ngân.

### 15.3. Giảm hạn mức sau khi hoàn trả

Nếu ngân hàng quyết định giảm hạn mức sau khi khách trả lại tiền, phải có quyết định điều chỉnh. Không tự giảm hạn mức được duyệt chỉ vì một lần giải ngân bị hoàn trả.

## 16. Thẩm quyền và phê duyệt

### 16.1. Người đề nghị

Yêu cầu phải do người đại diện hoặc người được ủy quyền hợp lệ của bên vay gửi. Đối với doanh nghiệp, cần kiểm tra thẩm quyền theo điều lệ, nghị quyết và hồ sơ tín dụng. Không chỉ dựa vào email của nhân viên kế toán nếu người đó không có quyền thay đổi nghĩa vụ vay.

### 16.2. Đơn vị kiểm tra

Tùy mô hình ngân hàng, các bộ phận có thể tham gia:

- Quan hệ khách hàng/tín dụng: xác minh nhu cầu, lý do và hồ sơ.
- Vận hành tín dụng: kiểm tra trạng thái giải ngân, bút toán và khoản rút.
- Thanh toán: tra cứu lệnh chuyển tiền, thu hồi hoặc tiền hoàn.
- Kế toán: xác định bút toán đảo/thu gốc, lãi và phí.
- Quản lý tài sản bảo đảm: xác định tác động đến tài sản và đăng ký.
- Pháp chế/tuân thủ: rà soát căn cứ hợp đồng và giới hạn pháp lý khi cần.
- Cấp phê duyệt: chấp thuận hủy, hoàn trả, miễn phí hoặc điều chỉnh điều kiện trong thẩm quyền.

### 16.3. Ma trận thẩm quyền

Ngân hàng cần phân biệt:

- Hủy yêu cầu chưa được phê duyệt.
- Hủy lần rút đã được phê duyệt nhưng chưa hạch toán.
- Đảo bút toán do lỗi kỹ thuật/ghi trùng.
- Chấp nhận khách hàng trả trước hạn.
- Miễn/hoàn phí.
- Điều chỉnh lịch trả nợ.
- Chấm dứt hạn mức hoặc giải chấp tài sản.

Các trường hợp có thể thuộc cấp phê duyệt khác nhau. Nhân viên vận hành không được tự biến một khoản trả nợ trước hạn thành đảo giao dịch để né phí hoặc thay đổi ngày tính lãi.

### 16.4. Hồ sơ phê duyệt

Lưu:

- Đề nghị và lý do.
- Mã giao dịch giải ngân gốc.
- Số tiền đã sử dụng/chưa sử dụng.
- Bằng chứng dòng tiền.
- Tác động dư nợ, lãi, phí, hạn mức và tài sản.
- Phương án hạch toán.
- Cấp phê duyệt, thời điểm và điều kiện kèm theo.
- Thông báo/chấp thuận của khách hàng.

## 17. Các tình huống ngoại lệ

| Tình huống | Rủi ro | Quy tắc xử lý |
|---|---|---|
| Khách hủy trước khi ghi sổ | Khoản rút có thể vẫn đang được dành hạn mức | Hủy mã gốc và giải phóng phần dành sau xác nhận |
| Đã ghi tăng dư nợ nhưng tiền chưa vào tài khoản | Có thể lỗi bút toán hoặc chuyển tiền chưa rõ | Tra cứu tài khoản đối ứng, clearing và lệnh thanh toán; không tự ghi giảm |
| Tiền còn trong tài khoản nhưng có nhiều nguồn tiền | Không xác định được phần giải ngân còn lại | Truy vết dòng tiền, không dùng số dư cuối làm bằng chứng duy nhất |
| Tiền chuyển sang tài khoản khác cùng khách hàng | Có thể nhầm là đã dùng hoặc chưa dùng | Kiểm tra chủ tài khoản, giao dịch tiếp theo và mục đích |
| Tiền đã chuyển nhà cung cấp nhưng chưa giao hàng | Khách chưa nhận hàng nhưng tiền đã sử dụng | Xử lý hợp đồng/thu hồi từ nhà cung cấp; giảm dư nợ khi tiền về |
| Lệnh chuyển tiền đang timeout | Không biết tiền đã đi hay chưa | Tra cứu mã lệnh gốc, không gửi lệnh thu hồi/chi mới trùng |
| Nhà cung cấp hoàn tiền một phần | Có thể giảm dư nợ sai số tiền | Hạch toán theo tiền thực nhận, phần còn lại tiếp tục theo dõi |
| Khách chỉ sử dụng một phần | Đảo toàn bộ sẽ xóa dư nợ đã dùng | Chỉ xử lý phần chưa sử dụng được xác minh |
| Khoản giải ngân bị ghi trùng | Dư nợ và tiền có thể tăng hai lần | Xác minh một hay hai lần chuyển tiền, đảo đúng bút toán trùng |
| Hai lần giải ngân độc lập cùng số tiền | Có thể bị nhầm thành ghi trùng | Đối chiếu hai khế ước/lệnh và hai lần chuyển tiền |
| Khách đã trả nhưng tiền đang clearing | Giảm dư nợ trước khi nhận tiền | Chỉ giảm gốc khi tiền được xác nhận theo quy tắc |
| Phí trả trước hạn | Có thể thu sai hoặc hoàn sai | Áp dụng đúng hợp đồng và phê duyệt |
| Tài khoản khách bị phong tỏa | Tiền có thể không được tự do hoàn trả | Xác định quyền xử lý và yêu cầu pháp lý |
| Tài sản bảo đảm dùng chung nhiều khoản vay | Giải chấp nhầm khi hoàn trả một khoản | Kiểm tra toàn bộ nghĩa vụ được bảo đảm |
| Khoản vay ngoại tệ | Sai lệch quy đổi và phí | Đối chiếu gốc ngoại tệ, tỷ giá và phí riêng |
| Hạn mức đã hết thời hạn rút | Không được rút lại sau khi trả | Kiểm tra thời gian hiệu lực và tính quay vòng |

## 18. Phân biệt retry cùng lệnh giải ngân với hai lần giải ngân hợp lệ

### 18.1. Một lệnh giải ngân bị gửi lại

Khách hàng đề nghị rút 2 tỷ đồng theo mã DRAW-001. Ngân hàng đã ghi nhận yêu cầu và gửi lệnh giải ngân nhưng kênh phản hồi bị timeout. Hệ thống hoặc người dùng gửi lại cùng mã và cùng nội dung.

Đây là retry cùng một lần rút:

- Tra cứu DRAW-001 và trạng thái xử lý gốc.
- Nếu khoản vay đã tăng dư nợ và tiền đã ghi Có/chuyển đi, trả kết quả gốc.
- Nếu đã dành hạn mức nhưng chưa hạch toán, tiếp tục xử lý cùng lệnh hoặc hủy theo quyền.
- Không tạo thêm khế ước nhận nợ hoặc bút toán tăng dư nợ.
- Không chuyển tiền lần hai.
- Không thu phí giải ngân lần hai.

Nếu cùng mã nhưng số tiền, đồng tiền, tài khoản nhận hoặc người thụ hưởng khác, phải coi là xung đột dữ liệu và đưa vào kiểm tra; không cập nhật nội dung lệnh gốc.

### 18.2. Hai lần giải ngân độc lập

Khách hàng có hai hóa đơn riêng và đề nghị:

- DRAW-001: giải ngân 2 tỷ đồng thanh toán nhà cung cấp A.
- DRAW-002: giải ngân 2 tỷ đồng thanh toán nhà cung cấp B.

Nếu hai lần rút có chỉ thị, hồ sơ, phê duyệt và mã riêng, đây có thể là hai lần giải ngân hợp lệ. Ngân hàng phải kiểm tra hạn mức, mục đích và điều kiện cho cả hai; tổng dư nợ tăng 4 tỷ đồng nếu cả hai đều được giải ngân.

Không kết luận là trùng chỉ vì cùng khách hàng và cùng số tiền. Ngược lại, hai bút toán cùng mã lần rút và chỉ có một chỉ thị không được coi là hai khoản vay hợp lệ.

### 18.3. Bảng phân biệt

| Tiêu chí | Retry cùng lệnh | Hai lần giải ngân độc lập |
|---|---|---|
| Chỉ thị khách hàng | Một đề nghị rút | Hai đề nghị rút riêng |
| Mã lần rút | Cùng mã gốc | Hai mã khác nhau |
| Chứng từ | Cùng bộ hồ sơ/nhu cầu | Có thể là hai hóa đơn/nhu cầu riêng |
| Phê duyệt | Một quyết định cho lệnh gốc | Hai lần rút được kiểm tra trong phạm vi phê duyệt |
| Bút toán dư nợ | Một hiệu ứng tăng gốc | Hai hiệu ứng tăng gốc |
| Chuyển tiền | Một lần thanh toán thực tế | Hai khoản thanh toán riêng |
| Phí | Một lần theo lệnh gốc | Tính riêng theo từng lần nếu biểu phí quy định |
| Xử lý | Trả trạng thái gốc/tiếp tục cùng lệnh | Kiểm tra hạn mức và điều kiện từng lệnh |

### 18.4. Phát hiện bút toán trùng

Khi có hai bút toán cùng số tiền, cần so sánh:

- Mã hợp đồng và khế ước nhận nợ.
- Mã lần rút và mã yêu cầu.
- Tài khoản Nợ/Có.
- Mã thanh toán và người thụ hưởng.
- Thời điểm tạo, hạch toán và gửi lệnh.
- Số tiền thực tế đã chuyển.
- Nhật ký retry và phản hồi.

Chỉ đảo phần trùng sau khi xác định một nghĩa vụ đã được ghi nhận hai lần. Không đảo một giao dịch hợp lệ chỉ dựa vào sự giống nhau về số tiền.

## 19. Giao dịch chưa rõ kết quả và xử lý timeout

### 19.1. Vì sao timeout không đồng nghĩa chưa giải ngân?

Ngân hàng có thể đã ghi tăng dư nợ và chuyển tiền, nhưng phản hồi về kênh giao dịch bị mất. Nếu người dùng gửi lại lệnh, hệ thống có thể tạo lần giải ngân thứ hai. Ngược lại, nếu tự đánh dấu thất bại và giải phóng hạn mức trong khi tiền đã chuyển, ngân hàng sẽ ghi nhận thiếu dư nợ hoặc sai trạng thái cam kết.

### 19.2. Trình tự tra cứu

1. Tìm theo mã yêu cầu giải ngân gốc.
2. Kiểm tra trạng thái phê duyệt và reservation hạn mức.
3. Kiểm tra bút toán cho vay và tài khoản đối ứng.
4. Kiểm tra lệnh thanh toán, mã tham chiếu và trạng thái clearing.
5. Xác nhận tiền đã ghi Có tài khoản khách hàng/người thụ hưởng hay chưa.
6. Kiểm tra giao dịch trả lại/hoàn tiền nếu có.
7. Chỉ cập nhật trạng thái sau khi các bằng chứng liên quan khớp.

### 19.3. Quy tắc theo kết quả

| Kết quả tra cứu | Hành động |
|---|---|
| Chưa hạch toán, chưa chuyển tiền | Có thể hủy yêu cầu và giải phóng reservation sau phê duyệt |
| Đã hạch toán, tiền đã vào tài khoản khách | Xử lý như giải ngân đã hoàn tất; nếu khách trả lại, ghi nhận khoản hoàn trả/trả nợ |
| Đã hạch toán, tiền đã chuyển người thụ hưởng | Tra cứu thanh toán; không coi là chưa sử dụng |
| Lệnh thanh toán đang chờ | Giữ trạng thái chưa rõ; tra cứu/thu hồi lệnh gốc |
| Lệnh bị từ chối, tiền không rời ngân hàng | Xác minh bút toán đối ứng rồi đảo/hủy theo quy trình |
| Tiền đã được hoàn về | Đối chiếu tiền thực nhận và phê duyệt giảm dư nợ |
| Không có đủ bằng chứng | Giữ trạng thái chờ xử lý, không tạo bút toán đảo suy đoán |

### 19.4. Hàng đợi giao dịch chưa rõ

Hồ sơ cần có:

- Mã khoản vay và mã lần giải ngân.
- Số tiền/đồng tiền.
- Thời điểm yêu cầu, phê duyệt, hạch toán và gửi thanh toán.
- Trạng thái từng hệ thống.
- Số tiền đã ghi nhận và số tiền chưa xác minh.
- Đơn vị/người phụ trách.
- Hạn xử lý và lần cập nhật gần nhất.
- Kết quả tra soát và bút toán cuối cùng.

Không để khoản giải ngân timeout tự động chuyển sang “đã hủy” hoặc “đã hoàn trả” chỉ vì hết thời gian chờ kỹ thuật.

## 20. Tải cao, độ trễ và tính đúng của dư nợ

Khi nhiều chi nhánh/kênh số đồng thời gửi yêu cầu giải ngân, trả nợ hoặc hoàn tác, ngân hàng phải bảo đảm mỗi mã giao dịch chỉ tạo một hiệu ứng tài chính. Tốc độ xử lý phải đi cùng tính đúng của dư nợ, số dư tài khoản và hạn mức.

### 20.1. Chỉ số cần theo dõi

Theo dõi riêng:

- Thời gian kiểm tra điều kiện giải ngân.
- Thời gian phê duyệt.
- Thời gian dành hạn mức.
- Thời gian ghi tăng dư nợ.
- Thời gian ghi Có tài khoản/chuyển tiền.
- Thời gian xác nhận người thụ hưởng.
- Thời gian nhận tiền hoàn.
- Thời gian hạch toán giảm dư nợ/đảo.
- Thời gian cập nhật lịch trả nợ và hạn mức.
- Thời gian xử lý giao dịch chưa rõ.

Theo dõi p50, p95, p99, tỷ lệ timeout, tỷ lệ lệnh retry, tỷ lệ bút toán chờ đảo và tuổi của khoản pending theo sản phẩm, kênh, chi nhánh và đồng tiền. Mục tiêu cụ thể theo SLA của ngân hàng. Ví dụ minh họa: p95 kiểm tra điều kiện và dành hạn mức dưới 2 giây; p95 cập nhật trạng thái sau khi ghi sổ dưới 5 giây. Đây không phải chuẩn chung cho mọi ngân hàng.

### 20.2. Nhiều lệnh cùng sử dụng hạn mức

Ví dụ hạn mức còn khả dụng 10 tỷ đồng. Hai yêu cầu giải ngân độc lập, mỗi yêu cầu 7 tỷ đồng, đến gần như đồng thời:

- Lệnh thứ nhất được dành 7 tỷ đồng.
- Phần còn lại là 3 tỷ đồng.
- Lệnh thứ hai không được chấp nhận 7 tỷ đồng dựa trên số dư hạn mức cũ.

Nếu một lệnh bị hủy trước hạch toán, phần đã dành chỉ được giải phóng sau khi xác nhận lệnh gốc không được thực hiện.

### 20.3. Hai yêu cầu hoàn trả đồng thời

Nếu cùng một mã giải ngân có hai yêu cầu hoàn trả 2 tỷ đồng:

- Hệ thống phải nhận diện cùng mã gốc.
- Chỉ một yêu cầu được xử lý theo số tiền còn phải trả.
- Yêu cầu thứ hai nhận trạng thái đã xử lý/đang xử lý, không tạo bút toán giảm dư nợ lần nữa.

Nếu hai khoản giải ngân độc lập cùng số tiền, mỗi khoản có mã gốc riêng và phải được đối chiếu riêng.

### 20.4. Cập nhật nhất quán

Sau khi hoàn tác/thu nợ:

- Dư nợ gốc giảm đúng số tiền.
- Số dư tiền gửi giảm theo khoản tiền thực trả.
- Lãi/phí được tính lại theo ngày hiệu lực.
- Hạn mức quay vòng được khôi phục đúng điều kiện.
- Lịch trả nợ và trạng thái khoản vay được cập nhật.
- Tài sản bảo đảm chỉ thay đổi khi có quyết định giải chấp/điều chỉnh riêng.

Không cập nhật một hệ thống thành công rồi để hệ thống khác tiếp tục hiển thị dư nợ/hạn mức cũ mà không có trạng thái đồng bộ và cơ chế đối soát.

## 21. Đối soát cuối ngày

Đối soát phải nối được từng yêu cầu giải ngân với bút toán gốc, dòng tiền, hoàn trả/đảo và trạng thái hạn mức.

### 21.1. Đối soát khoản vay

- Tổng giải ngân đã hạch toán theo mã khoản vay/lần rút.
- Tổng bút toán đảo và khoản trả gốc.
- Dư nợ gốc cuối ngày.
- Lãi đã phát sinh/đã điều chỉnh.
- Phí đã thu/hoàn.
- Lịch trả nợ sau điều chỉnh.

### 21.2. Đối soát tài khoản và thanh toán

- Số tiền ghi Có tài khoản khách hàng.
- Số tiền chuyển trực tiếp cho nhà cung cấp.
- Lệnh thanh toán bị từ chối/hủy/đang chờ.
- Tiền hoàn đã về.
- Khoản tiền đang treo tại clearing.
- Các giao dịch chuyển nội bộ giữa tài khoản khách hàng.

### 21.3. Đối soát hạn mức

- Hạn mức được duyệt và thời hạn hiệu lực.
- Dư nợ đã giải ngân.
- Khoản rút đang dành/chờ hạch toán.
- Phần cam kết chưa giải ngân.
- Phần bị tạm dừng.
- Hạn mức còn khả dụng.
- Phần được khôi phục sau trả nợ nếu quay vòng.

### 21.4. Đối soát hồ sơ và phê duyệt

- Đề nghị hủy/hoàn trả.
- Bằng chứng số tiền chưa sử dụng.
- Phê duyệt đúng thẩm quyền.
- Mã bút toán đảo/thu gốc.
- Thông báo cho khách hàng.
- Điều chỉnh tài sản bảo đảm nếu có quyết định riêng.

### 21.5. Danh sách ngoại lệ

Các trường hợp cần đưa vào danh sách:

- Đã ghi tăng dư nợ nhưng không xác định được tiền đối ứng.
- Tiền đã về nhưng chưa giảm dư nợ.
- Dư nợ đã giảm nhưng tiền hoàn chưa được xác nhận.
- Hai bút toán cùng mã giải ngân.
- Một lệnh bị gửi lại tạo thêm khoản dành hạn mức.
- Lãi/phí chưa được điều chỉnh.
- Hạn mức quay vòng chưa được khôi phục hoặc bị khôi phục sai.
- Tiền chuyển nhà cung cấp đang chờ kết quả.
- Hồ sơ hoàn trả thiếu phê duyệt.
- Tài sản bảo đảm bị giải chấp dù còn nghĩa vụ khác.

Mỗi ngoại lệ phải có mã giao dịch, số tiền, đồng tiền, trạng thái, người phụ trách, nguyên nhân, thời hạn xử lý và bút toán kết quả. Không điều chỉnh thủ công số dư để làm khớp báo cáo khi chưa xác định nguyên nhân.

## 22. Ví dụ thực hành: giải ngân 5 tỷ, mới sử dụng 3 tỷ

### 22.1. Dữ kiện

Công ty An Phú được cấp khoản vay vốn lưu động và đã giải ngân vào tài khoản thanh toán:

| Thuộc tính | Giá trị giả định |
|---|---:|
| Số tiền giải ngân | 5.000.000.000 VND |
| Ngày ghi sổ giải ngân | 05/06 |
| Lãi suất | 9%/năm |
| Cơ sở tính lãi | 365 ngày |
| Số tiền đã thanh toán nhà cung cấp | 3.000.000.000 VND |
| Số tiền còn lại được xác minh chưa sử dụng | 2.000.000.000 VND |
| Ngày ngân hàng nhận hoàn trả | 10/06 |
| Phí trả trước hạn | Giả định không thu trong tình huống này |
| Hạn mức | Không quay vòng |

Giả định không có giao dịch chi khác, khoản giữ, tranh chấp hoặc khoản lãi/phí đến hạn chưa thanh toán; ngân hàng chấp thuận nhận lại 2 tỷ đồng và ghi giảm gốc vào ngày 10/06. Để minh họa phép tính, giả sử tính 5 ngày lãi trên toàn bộ 5 tỷ đến ngày hoàn trả; cách đếm ngày thực tế phải theo hợp đồng.

### 22.2. Yêu cầu tự giải

1. Xác định số tiền đã sử dụng và số tiền có thể đề nghị hoàn trả.
2. Tính dư nợ gốc sau khi ngân hàng nhận và hạch toán 2 tỷ đồng.
3. Tính lãi minh họa 5 ngày trước khi hoàn trả.
4. Xác định có được rút lại 2 tỷ đồng đã trả không.
5. Nêu bằng chứng cần có trước khi hạch toán giảm gốc.
6. Nếu khách gửi lệnh hoàn trả hai lần cùng mã, ngân hàng xử lý thế nào?

### 22.3. Đáp án tự kiểm tra

Số tiền đã sử dụng:

~~~text
3.000.000.000 VND
~~~

Số tiền chưa sử dụng có thể xem xét hoàn trả:

~~~text
5.000.000.000 - 3.000.000.000
= 2.000.000.000 VND
~~~

Dư nợ sau khi hoàn trả và hạch toán:

~~~text
5.000.000.000 - 2.000.000.000
= 3.000.000.000 VND
~~~

Lãi minh họa 5 ngày trên 5 tỷ đồng:

~~~text
5.000.000.000 x 9% x 5 / 365
≈ 6.164.384 VND
~~~

Lãi sau ngày hoàn trả được tính trên dư nợ còn lại 3 tỷ đồng theo lịch và điều khoản. Vì hạn mức trong ví dụ không quay vòng, 2 tỷ đồng đã trả không tự động trở thành quyền rút lại. Trước khi giảm gốc cần có sao kê, mã giải ngân, chứng từ thanh toán 3 tỷ, bằng chứng 2 tỷ chưa dùng, tiền hoàn đã về, phê duyệt và cách xử lý lãi/phí. Retry cùng mã hoàn trả chỉ trả trạng thái gốc; không giảm dư nợ thêm 2 tỷ lần nữa.

## 23. Ví dụ ghi nhận lệnh thanh toán trực tiếp cho nhà cung cấp

Ngân hàng giải ngân 4 tỷ đồng trực tiếp cho Nhà cung cấp B theo hóa đơn máy móc. Sau đó khách hàng và nhà cung cấp hủy hợp đồng; nhà cung cấp xác nhận hoàn lại 1,5 tỷ đồng trước, phần còn lại đang tranh chấp.

Ngân hàng cần:

1. Xác định khoản vay 4 tỷ đã được giải ngân và thanh toán.
2. Không coi 4 tỷ là tiền chưa sử dụng chỉ vì nhà cung cấp chưa giao đủ hàng.
3. Xác minh khoản hoàn 1,5 tỷ đã thực nhận, đúng giao dịch và không bị khấu trừ.
4. Hạch toán giảm gốc 1,5 tỷ khi được chấp thuận.
5. Duy trì dư nợ 2,5 tỷ còn lại, đồng thời theo dõi tranh chấp/thu hồi số tiền còn thiếu.
6. Điều chỉnh lãi theo dư nợ và ngày hiệu lực.
7. Không giải chấp tài sản bảo đảm nếu khoản vay hoặc nghĩa vụ khác vẫn còn.

Nếu nhà cung cấp mới hứa hoàn 1,5 tỷ nhưng chưa chuyển tiền, ngân hàng chưa được ghi giảm dư nợ chỉ dựa trên thư xác nhận.

## 24. Mẫu bảng theo dõi yêu cầu hủy/hoàn tác

| Trường | Nội dung cần ghi |
|---|---|
| Loan ID | Mã khoản vay |
| Drawdown ID | Mã lần giải ngân gốc |
| Contract ID | Hợp đồng tín dụng |
| Customer ID | Mã khách hàng |
| Disbursement amount | Số tiền đã giải ngân |
| Currency | Đồng tiền |
| Disbursement date/value date | Ngày ghi sổ/ngày giá trị |
| Original posting IDs | Mã bút toán gốc |
| Beneficiary/payment reference | Người thụ hưởng/mã thanh toán |
| Used amount | Số tiền đã sử dụng được xác minh |
| Unused amount | Số tiền chưa sử dụng được xác minh |
| Pending payment | Khoản đang chờ thanh toán |
| Returned amount | Số tiền đã thực nhận hoàn lại |
| Requested action | Hủy, đảo, hoàn trả hay trả trước hạn |
| Approval | Người/cấp phê duyệt |
| Interest/fee adjustment | Điều chỉnh lãi và phí |
| Principal after action | Dư nợ sau xử lý |
| Limit impact | Tác động hạn mức |
| Collateral impact | Tác động tài sản bảo đảm |
| Status | Chờ, xác minh, được duyệt, đã hạch toán, từ chối |
| Evidence/reference | Sao kê, chứng từ, mã bút toán và tài liệu liên quan |

Trạng thái cần phân biệt “đã nhận đề nghị”, “đang xác minh”, “chờ tiền hoàn”, “chờ phê duyệt”, “được duyệt”, “đã hạch toán”, “từ chối” và “hoàn tất”. Không dùng một trạng thái duy nhất cho cả quá trình.

## 25. Tiêu chí nghiệm thu nghiệp vụ

Các tiêu chí sau kiểm tra việc hủy hoặc hoàn tác giải ngân khi tiền chưa được sử dụng. Điều khoản hợp đồng, biểu phí, ngày giá trị và cấp phê duyệt thực tế phải theo sản phẩm và chính sách ngân hàng.

### 25.1. Nhận diện đúng giao dịch

1. **Đúng khoản vay:** Yêu cầu liên kết đúng khách hàng, hợp đồng và mã lần giải ngân.
2. **Đúng số tiền:** Có số tiền gốc, đồng tiền, ngày ghi sổ và ngày giá trị.
3. **Đúng mục đích:** Xác định mục đích sử dụng vốn đã được duyệt.
4. **Đúng trạng thái:** Phân biệt chưa phê duyệt, đã phê duyệt, đã dành hạn mức, đã hạch toán và đã thanh toán.
5. **Đúng hành động:** Phân biệt hủy yêu cầu, đảo bút toán, hoàn trả, thu hồi thanh toán và trả nợ trước hạn.

### 25.2. Xác minh tiền chưa sử dụng

6. **Sao kê đầy đủ:** Có dòng tiền từ thời điểm giải ngân đến thời điểm đề nghị.
7. **Truy vết nguồn tiền:** Phân biệt tiền giải ngân với nguồn tiền khác trong tài khoản.
8. **Khoản chi:** Các khoản đã chi/đã thanh toán được phân loại theo mục đích.
9. **Chuyển nội bộ:** Chuyển giữa tài khoản cùng khách hàng được truy vết đến tài khoản đích.
10. **Lệnh chờ:** Khoản thanh toán chưa rõ kết quả không được tính là tiền tự do hoàn trả.
11. **Tiền người thụ hưởng:** Xác định người thụ hưởng đã nhận tiền hay chưa.
12. **Tiền mặt:** Không kết luận tiền mặt chưa sử dụng chỉ dựa vào cam kết nếu thiếu căn cứ.
13. **Số tiền một phần:** Tách phần đã sử dụng, chưa sử dụng, đang chờ và bị phong tỏa.

### 25.3. Hủy, hoàn trả và hạch toán

14. **Hủy trước ghi sổ:** Không phát sinh dư nợ cho yêu cầu chưa hạch toán.
15. **Giải phóng reservation:** Hạn mức đã dành chỉ được giải phóng sau khi lệnh gốc được xác nhận hủy.
16. **Hoàn trả sau ghi sổ:** Chỉ giảm dư nợ khi tiền đã được xác nhận và hạch toán.
17. **Đảo đúng phạm vi:** Chỉ đảo phần sai/trùng hoặc phần được chấp thuận; không xóa phần đã sử dụng hợp lệ.
18. **Không đảo toàn bộ:** Giao dịch sử dụng một phần chỉ xử lý phần chưa sử dụng có căn cứ.
19. **Đúng tài khoản đối ứng:** Bút toán phản ánh đúng đường đi tiền thực tế.
20. **Không xóa lịch sử:** Bút toán gốc và bút toán đảo/thu gốc cùng được lưu và liên kết.
21. **Không giảm trước tiền về:** Lệnh chuyển tiền trả nợ chưa xác nhận không làm giảm dư nợ.
22. **Tiền nhà cung cấp hoàn:** Chỉ giảm gốc theo số tiền hoàn thực nhận và được duyệt.

### 25.4. Lãi, phí, hạn mức và tài sản

23. **Lãi đúng ngày:** Lãi tính theo ngày giá trị và số dư gốc thực tế.
24. **Lãi đã thu:** Phần lãi thừa/thiếu được tính lại và xử lý riêng.
25. **Phí:** Phí giải ngân, chuyển tiền, cam kết và trả trước hạn được xử lý theo hợp đồng.
26. **Hạn mức quay vòng:** Chỉ khôi phục phần đã trả nếu sản phẩm và hợp đồng cho phép.
27. **Khoản vay không quay vòng:** Không tự tạo quyền rút lại sau khi hoàn trả.
28. **Cam kết chưa dùng:** Hủy lần rút không tự chấm dứt toàn bộ hạn mức.
29. **Tài sản bảo đảm:** Không tự giải chấp khi còn nghĩa vụ được bảo đảm.
30. **Ngoại tệ:** Số gốc ngoại tệ, tỷ giá thanh toán và giá trị quy đổi hạn mức được đối chiếu riêng.

### 25.5. Phê duyệt, retry và đối soát

31. **Đúng người đề nghị:** Yêu cầu đến từ người có thẩm quyền của bên vay.
32. **Đúng cấp duyệt:** Hủy/đảo/miễn phí/điều chỉnh được phê duyệt theo ma trận.
33. **Retry cùng mã:** Gửi lại cùng mã không tạo thêm dư nợ, khoản dành, chuyển tiền hoặc bút toán hoàn trả.
34. **Hai lần độc lập:** Hai mã lần rút riêng được kiểm tra riêng; không tự coi cùng số tiền là giao dịch trùng.
35. **Timeout:** Timeout không tự động bị coi là chưa giải ngân hoặc đã hủy; phải tra cứu mã gốc.
36. **Độ trễ:** Có p50, p95, p99 cho kiểm tra, dành hạn mức, ghi sổ, chuyển tiền và hoàn tác.
37. **Đối soát cuối ngày:** Core loan, tài khoản, thanh toán, hạn mức và tài sản bảo đảm khớp hoặc có danh sách ngoại lệ.
38. **Trạng thái một vế:** Giao dịch có tiền đã ghi nhưng thanh toán chưa rõ được giữ ở trạng thái chờ xử lý.
39. **Thông báo khách hàng:** Số tiền hoàn, dư nợ còn lại, lãi/phí và hạn mức sau xử lý được thông báo rõ.
40. **Dấu vết:** Đề nghị, bằng chứng, phê duyệt, hủy, đảo, thu gốc và điều chỉnh có người, thời điểm và mã tham chiếu.

## 26. Nguyên tắc vận hành xuyên suốt

Hủy hoặc hoàn tác giải ngân phải bắt đầu từ việc xác định tiền đang ở đâu và giao dịch đã đi đến trạng thái nào. Hủy trước hạch toán không tạo dư nợ; hoàn trả sau khi đã ghi sổ phải được xử lý như một sự kiện thu gốc/đảo hợp lệ theo căn cứ; thu hồi lệnh thanh toán chỉ hoàn tất khi xác nhận tiền đã quay về. Tiền đã chuyển cho nhà cung cấp hoặc đã được khách sử dụng không thể được coi là chưa giải ngân chỉ vì mục đích mua hàng bị hủy.

Số tiền có thể hoàn trả phải được xác minh từ sao kê, bút toán, lệnh thanh toán, người thụ hưởng và dòng tiền thực tế. Nếu chỉ một phần chưa sử dụng, chỉ xử lý phần đó; phần đã sử dụng tiếp tục là dư nợ. Lãi, phí, hạn mức quay vòng, cam kết chưa giải ngân và tài sản bảo đảm cần được cập nhật theo đúng bản chất của sự kiện và hợp đồng.

Retry cùng mã phải trả trạng thái gốc và không tạo thêm dư nợ hoặc hoàn trả; hai lần giải ngân độc lập phải có chỉ thị và mã riêng. Khi timeout hoặc tiền đang clearing, giữ trạng thái chưa rõ, tra cứu mã gốc và đối soát các hệ thống trước khi hủy, đảo hoặc giảm dư nợ. Trong tải cao, mọi kênh phải cùng kiểm tra hạn mức và trạng thái mới nhất để bảo đảm một giao dịch chỉ tạo một hiệu ứng tài chính.
