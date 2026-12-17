# Ghi nhận tiền tạm ứng trong thời gian giải quyết khi được áp dụng

Khi một khoản chuyển tiền đang được tra soát, khách hàng có thể đã bị ghi Nợ nhưng người hưởng chưa xác nhận nhận tiền, hoặc khoản tiền hoàn trả chưa quay về tài khoản. Trong một số trường hợp được chính sách và thỏa thuận cho phép, ngân hàng có thể cấp một khoản tiền tạm ứng/ghi Có tạm thời để hỗ trợ khách hàng trong thời gian chờ kết quả. Khoản này giúp khách hàng có thể sử dụng một phần hoặc toàn bộ giá trị đang tranh chấp, nhưng không chứng minh giao dịch gốc đã bị hủy, đã được hoàn trả hoặc đã có kết quả cuối cùng.

Tạm ứng phải được quản lý như một nghiệp vụ riêng, liên kết với giao dịch chuyển tiền và hồ sơ tra soát gốc. Ngân hàng cần xác định ai được nhận, số tiền nào được tạm ứng, khoản tiền có được sử dụng ngay không, có quyền thu hồi/đối trừ hay không, thời hạn rà soát và cách xử lý nếu giao dịch gốc về sau được xác nhận thành công hoặc bị trả lại. Không được để khách hàng nhận cả khoản tạm ứng và khoản hoàn trả cuối cùng cho cùng một nghĩa vụ mà không có xử lý đối ứng hợp lệ.

Bài này tập trung vào việc ghi nhận khoản tạm ứng trong thời gian giải quyết tra soát chuyển tiền. Quyền cấp tạm ứng, điều kiện, mức tiền, thời hạn, phí/lãi, khả năng thu hồi và cách hạch toán phụ thuộc sản phẩm, hợp đồng, chính sách rủi ro, thẩm quyền phê duyệt và quy định hiện hành. Các bút toán dưới đây là mô hình nghiệp vụ khái niệm; ngân hàng phải dùng hệ thống tài khoản và chính sách kế toán đã được phê duyệt.

## 1. Bản chất của khoản tạm ứng

### 1.1. Tạm ứng là khoản hỗ trợ có điều kiện trong khi giao dịch chưa rõ kết quả

Tạm ứng là khoản ngân hàng cấp hoặc ghi Có tạm thời cho khách hàng khi một giao dịch đang được xác minh, tra soát hoặc chờ hoàn trả. Khoản tiền có thể được ghi Có vào tài khoản thanh toán, đưa vào một tài khoản chờ sử dụng hoặc cung cấp qua phương thức khác theo sản phẩm.

Tạm ứng không tự làm thay đổi trạng thái thanh toán của giao dịch gốc. Ví dụ, lệnh chuyển 50.000.000 VND đã ghi Nợ tài khoản nguồn nhưng ngân hàng chưa nhận được xác nhận cuối từ ngân hàng thụ hưởng. Ngân hàng có thể xem xét tạm ứng cho khách hàng theo chính sách; lệnh gốc vẫn ở trạng thái đang tra soát/chưa rõ kết quả cho đến khi có bằng chứng từ hệ thống thanh toán và ngân hàng liên quan.

### 1.2. Phân biệt tạm ứng, hoàn trả và bồi hoàn

| Khái niệm | Bản chất | Khi nào phát sinh | Tác động nghiệp vụ |
|---|---|---|---|
| Tạm ứng/ghi Có tạm thời | Khoản cấp trước có điều kiện trong khi kết quả chưa rõ | Khi đủ điều kiện và được phê duyệt | Tăng số dư hoặc khả năng sử dụng của khách hàng; đồng thời theo dõi khoản phải thu/chi phí theo chính sách |
| Hoàn trả (return/refund) | Giá trị giao dịch gốc được trả lại theo quy trình thanh toán | Khi tiền thực sự quay về hoặc có căn cứ ghi nhận hợp lệ | Tất toán khoản chuyển/clearing và hoàn lại khách hàng theo số tiền thực nhận, phí và tỷ giá |
| Đảo bút toán | Bút toán đối ứng để sửa giao dịch đã ghi nhận sai | Khi có căn cứ và quyết định đảo | Tạo bút toán mới liên kết giao dịch gốc; không xóa lịch sử |
| Bồi hoàn/bồi thường | Khoản ngân hàng trả theo trách nhiệm, chính sách hoặc quyết định có thẩm quyền | Khi xác định nghĩa vụ bồi hoàn | Có thể là chi phí hoặc khoản phải trả cuối cùng, không nhất thiết thu hồi được |
| Ứng trước theo tín dụng | Khoản cấp tín dụng theo hợp đồng/hạn mức | Khi khách hàng sử dụng sản phẩm tín dụng | Có thể phát sinh dư nợ, lãi và phí theo hợp đồng tín dụng |

Không gọi khoản tạm ứng là “đã hoàn tiền” khi chưa có return/settlement. Nếu ngân hàng xác định đây là bồi thường cuối cùng hoặc khoản cấp tín dụng, phải ghi nhận đúng bản chất và áp dụng điều khoản tương ứng, không tiếp tục theo dõi như tạm ứng có thể thu hồi.

### 1.3. Phân biệt tiền tạm ứng với số dư giao dịch gốc

Hồ sơ cần thể hiện riêng:

- Số tiền khách hàng đã bị ghi Nợ cho lệnh gốc.
- Số tiền đang chờ tra soát hoặc đang ở ngân hàng trung gian.
- Số tiền tạm ứng đã cấp.
- Số tiền đã hoàn trả từ hệ thống thanh toán.
- Số tiền đã thu hồi/đối trừ khoản tạm ứng.
- Số phí, tỷ giá và khoản chênh lệch được xử lý riêng.

Không cộng khoản tạm ứng vào số tiền thanh toán thành công của lệnh gốc. Cũng không giảm giá trị lệnh gốc chỉ vì ngân hàng đã tạm ứng cho khách hàng.

## 2. Các tình huống có thể xem xét tạm ứng

### 2.1. Khách hàng bị ghi Nợ nhưng trạng thái chuyển tiền chưa rõ

Khách hàng đã bị ghi Nợ tài khoản nguồn; ngân hàng gửi đã phát lệnh hoặc đang xác minh việc phát lệnh, nhưng chưa có kết quả cuối về quyết toán/ghi Có người hưởng. Khách hàng báo người nhận chưa nhận tiền và yêu cầu được sử dụng lại số tiền.

Ngân hàng cần xác định lệnh đã rời hệ thống nội bộ chưa, có bị ngân hàng trung gian giữ không, tiền đã bị trích khỏi Nostro chưa và có thể bị ghi Có cho người hưởng sau đó không. Nếu tiền đã đi khỏi ngân hàng gửi, tạm ứng làm phát sinh rủi ro ngân hàng phải thu hồi từ khách hàng nếu giao dịch cuối cùng vẫn thành công.

### 2.2. Khoản chuyển bị ngân hàng nhận giữ hoặc yêu cầu bổ sung thông tin

Giao dịch có thể đang chờ bổ sung hồ sơ, kiểm tra người hưởng, mục đích, nguồn tiền hoặc kiểm tra tuân thủ. Trong thời gian chờ, tiền có thể nằm tại ngân hàng trung gian hoặc ngân hàng thụ hưởng. Tạm ứng chỉ được xem xét nếu chính sách cho phép và không làm cản trở nghĩa vụ tuân thủ, lệnh phong tỏa hoặc yêu cầu pháp lý.

Không dùng tạm ứng để né kiểm tra AML, cấm vận, xác minh nguồn tiền hoặc quyết định từ chối. Nếu khoản tiền bị phong tỏa theo căn cứ có hiệu lực, ngân hàng không được cấp lại giá trị cho khách hàng trái phạm vi hạn chế.

### 2.3. Khoản hoàn trả đang trên đường về

Ngân hàng nhận hoặc trung gian đã xác nhận return, nhưng tiền chưa được ghi Có vào tài khoản thanh toán/Nostro của ngân hàng gửi. Có thể xem xét tạm ứng nếu có bằng chứng đủ mạnh, chính sách cho phép và thẩm quyền chấp nhận rủi ro thời gian tiền về.

Thông điệp báo đã phát lệnh return chưa đồng nghĩa ngân hàng gửi đã nhận được giá trị. Nếu tạm ứng dựa trên xác nhận return, cần lưu nguồn xác nhận, mã tham chiếu, số tiền, loại tiền và điều kiện thu hồi nếu return không đến hoặc đến với giá trị khác.

### 2.4. Người hưởng chưa nhận tiền trong khi ngân hàng đang điều tra

Với khoản chuyển đến, khách hàng dự kiến nhận tiền nhưng ngân hàng chưa thể xác nhận đã nhận quyết toán hoặc chưa đủ điều kiện ghi Có. Nếu ngân hàng có sản phẩm ứng trước cho người hưởng, đây là một nghiệp vụ riêng: ngân hàng cấp tiền trước dựa trên đánh giá rủi ro và có quyền thu hồi theo điều khoản. Không ghi nhận khoản tiền chưa nhận từ ngân hàng gửi như tiền thanh toán đã quyết toán.

Tạm ứng cho người hưởng và tạm ứng cho người gửi có rủi ro khác nhau. Hồ sơ phải nêu rõ khách hàng nào được tạm ứng, khoản tiền được cấp dựa trên giao dịch nào và ai chịu nghĩa vụ nếu tiền gốc không đến.

### 2.5. Trường hợp không nên tự động tạm ứng

Không cấp tự động chỉ vì khách hàng yêu cầu hoặc giao dịch quá thời gian dự kiến. Cần dừng/không cấp nếu:

- Không xác minh được giao dịch gốc hoặc khách hàng có quyền yêu cầu.
- Chưa xác định được số tiền thực bị ghi Nợ hoặc số tiền đang chờ.
- Có dấu hiệu gian lận, giả mạo, chiếm đoạt tài khoản hoặc tranh chấp về quyền sở hữu tiền.
- Có lệnh phong tỏa, hạn chế pháp lý hoặc cảnh báo tuân thủ chưa được giải quyết.
- Giao dịch có khả năng đã ghi Có người hưởng nhưng khách hàng yêu cầu cấp thêm mà không có cơ chế thu hồi hợp lệ.
- Khách hàng đang có khoản tạm ứng chưa tất toán vượt giới hạn chính sách.
- Không có căn cứ hợp đồng/chính sách về quyền thu hồi hoặc cách xử lý khoản tạm ứng.
- Số tiền, loại tiền hoặc phí chưa thể xác định đủ tin cậy.

## 3. Điều kiện và thẩm quyền phê duyệt

### 3.1. Điều kiện xác định giao dịch đủ điều kiện

Trước khi xem xét, ngân hàng xác minh:

- Khách hàng và tài khoản có quyền liên quan đến lệnh gốc.
- Mã giao dịch, số tiền, loại tiền, ngày giờ và tài khoản nguồn/đích khớp hồ sơ.
- Lệnh gốc đã có bút toán ghi Nợ/hold hoặc có bằng chứng return đang chờ.
- Trạng thái thanh toán hiện tại được tra cứu từ hệ thống giao dịch và đối tác phù hợp.
- Không có bằng chứng giao dịch đã được hoàn tất/hoàn trả theo cách làm cho yêu cầu tạm ứng không còn căn cứ.
- Không có hạn chế pháp lý/tuân thủ ngăn cấp tiền.
- Khoản tạm ứng nằm trong hạn mức, đối tượng và thời hạn chính sách.
- Có thỏa thuận hoặc căn cứ cho phép thu hồi/đối trừ khi kết quả cuối khác với giả định ban đầu.

Nếu thiếu một điều kiện bắt buộc, chuyển tra soát hoặc cấp có thẩm quyền xem xét ngoại lệ; không tự tạo khoản tạm ứng chỉ để giải quyết khiếu nại nhanh.

### 3.2. Phân quyền theo số tiền và rủi ro

Chính sách cần xác định ai có quyền đề xuất, kiểm tra, phê duyệt và ghi nhận khoản tạm ứng. Ví dụ, nhân viên dịch vụ khách hàng tiếp nhận yêu cầu; vận hành thanh toán xác minh trạng thái; quản lý đơn vị hoặc cấp rủi ro phê duyệt theo hạn mức; kế toán kiểm soát bút toán. Người lập và người duyệt phải tách biệt khi quy định yêu cầu maker-checker.

Quyền phê duyệt có thể phụ thuộc:

- Số tiền tạm ứng và loại tiền.
- Thời gian giao dịch đã pending.
- Loại chuyển tiền và tuyến thanh toán.
- Mức độ chắc chắn của bằng chứng giao dịch/return.
- Nhóm khách hàng và lịch sử xử lý.
- Tổng khoản tạm ứng chưa tất toán của khách hàng.
- Có hay không quyền thu hồi/đối trừ theo hợp đồng.
- Có dấu hiệu gian lận, tuân thủ hoặc tranh chấp hay không.

Không chia nhỏ một khoản tạm ứng thành nhiều khoản để né hạn mức phê duyệt. Nếu có nhiều lệnh liên quan, phải đánh giá tổng rủi ro và tổng số tiền tạm ứng đang mở.

### 3.3. Phê duyệt ngoại lệ

Nếu vượt hạn mức thông thường hoặc thiếu một điều kiện có thể được miễn theo chính sách, phải có phê duyệt ngoại lệ của đúng cấp. Hồ sơ nêu rõ lý do, dữ kiện, rủi ro, biện pháp thu hồi, thời hạn, số tiền và người chịu trách nhiệm. Phê duyệt ngoại lệ không được dùng để bỏ qua lệnh cấm hoặc yêu cầu pháp lý.

### 3.4. Xác nhận của khách hàng

Trước khi cấp tạm ứng, khách hàng cần được thông báo đây là khoản tạm thời, có điều kiện; giao dịch gốc vẫn đang được tra soát; khoản tạm ứng có thể bị thu hồi/đối trừ nếu kết quả cuối xác nhận giao dịch đã thanh toán hoặc tiền gốc được hoàn trả. Cần nêu rõ cách thu hồi, thời hạn, tài khoản dự kiến, phí/lãi nếu có và cách xử lý khi khách hàng không đồng ý.

Không coi việc khách hàng nhận thông báo chung là sự đồng ý cho phép ngân hàng tự động ghi Nợ bất kỳ tài khoản nào. Quyền thu hồi/đối trừ phải có căn cứ hợp đồng, quy định hoặc sự chấp thuận hợp lệ; phạm vi tài khoản và số tiền phải được nêu rõ.

## 4. Xác định số tiền và thời hạn tạm ứng

### 4.1. Số tiền tối đa có thể tạm ứng

Số tiền tạm ứng không mặc nhiên bằng toàn bộ số tiền chuyển. Cần xác định:

- Số tiền khách hàng thực tế đã bị ghi Nợ.
- Phần tiền đã được hoàn/ghi Có lại trước đó.
- Phí đã thu, phí correspondent, thuế và khoản không thuộc giá trị chuyển.
- Phần tiền đang bị giữ theo lệnh pháp lý hoặc hạn chế khác.
- Số tiền đã được tạm ứng trước đó cho cùng giao dịch.
- Giới hạn theo chính sách và mức rủi ro có thể chấp nhận.

Mô hình khái quát:

```text
Giá trị tối đa có thể xem xét tạm ứng
  = Giá trị gốc đủ điều kiện
  - Số tiền đã hoàn/đã được ghi Có cho khách hàng
  - Khoản đã tạm ứng còn hiệu lực cho cùng giao dịch
  - Phần không đủ điều kiện hoặc bị hạn chế
```

Sau đó áp dụng hạn mức tạm ứng và tỷ lệ được phép theo chính sách. Không đưa phí vào số tiền tạm ứng nếu khoản phí không thuộc phạm vi được hỗ trợ hoặc không có căn cứ.

### 4.2. Tạm ứng toàn phần hoặc một phần

Ngân hàng có thể cấp toàn bộ hoặc một phần giá trị đủ điều kiện. Ví dụ khách hàng bị ghi Nợ 100.000.000 VND; chính sách chỉ cho tạm ứng 80% khi chưa có xác nhận từ ngân hàng trung gian. Số tiền tạm ứng tối đa là 80.000.000 VND, phần còn lại tiếp tục chờ kết quả.

Nếu cấp một phần, thông báo cần nêu rõ số tiền được tạm ứng, phần chưa được tạm ứng và lý do ở mức được phép. Không hiển thị tổng số dư tăng như thể toàn bộ giao dịch gốc đã được hoàn.

### 4.3. Xác định loại tiền và tỷ giá

Nếu lệnh gốc bằng ngoại tệ nhưng tài khoản khách hàng bằng VND, phải xác định khoản tạm ứng bằng đồng tiền nào và tỷ giá nào được áp dụng. Có thể căn cứ số VND đã bị ghi Nợ, số ngoại tệ gốc hoặc giá trị thực tế dự kiến hoàn. Không lấy tỷ giá ngày tạm ứng để thay thế tỷ giá giao dịch gốc nếu hợp đồng không quy định.

Nếu sau đó tiền return về bằng ngoại tệ với số tiền hoặc phí khác, ngân hàng đối chiếu theo từng đồng tiền, xác định chênh lệch tỷ giá và phí theo thỏa thuận. Không tự động coi chênh lệch là số tiền khách hàng phải chịu.

### 4.4. Thời hạn tạm ứng và mốc rà soát

Khoản tạm ứng phải có ngày cấp, thời hạn, ngày rà soát tiếp theo và điều kiện kết thúc. Thời hạn phụ thuộc loại tra soát, tuyến thanh toán và chính sách; không dùng một thời hạn chung cho mọi giao dịch.

Trước khi hết hạn, ngân hàng kiểm tra tiến độ tra soát, vị trí tiền, kết quả đối tác và khả năng thu hồi. Nếu chưa có kết quả, cấp có thẩm quyền quyết định gia hạn, chuyển khoản tạm ứng thành khoản phải thu/ứng trước theo sản phẩm, hoặc xử lý theo chính sách tổn thất. Không để khoản tạm ứng mở vô thời hạn mà không có người phụ trách.

## 5. Vòng đời khoản tạm ứng

### 5.1. Các trạng thái nghiệp vụ

| Trạng thái | Ý nghĩa | Tác động chính |
|---|---|---|
| `REQUESTED` | Khách hàng/đơn vị đề nghị tạm ứng | Chưa thay đổi số dư |
| `ELIGIBILITY_CHECK` | Đang xác minh lệnh gốc, tiền và điều kiện | Chưa ghi nhận khoản tạm ứng |
| `PENDING_APPROVAL` | Đủ dữ liệu, chờ người có thẩm quyền | Chưa tăng số dư khách hàng |
| `APPROVED` | Được duyệt, chờ ghi nhận | Chưa coi là tiền đã cấp nếu bút toán chưa thành công |
| `ADVANCED` | Khoản tạm ứng đã được ghi nhận/cấp | Số dư hoặc khả năng sử dụng tăng theo sản phẩm; khoản tạm ứng được theo dõi riêng |
| `REVIEW_DUE` | Đến hạn rà soát | Phải kiểm tra trạng thái giao dịch gốc và nghĩa vụ thu hồi |
| `RECOVERY_PENDING` | Đang thu hồi/đối trừ khoản tạm ứng | Theo dõi số tiền đã yêu cầu và số tiền thực thu |
| `PARTIALLY_RECOVERED` | Đã thu hồi một phần | Còn dư khoản tạm ứng chưa tất toán |
| `SETTLED` | Khoản tạm ứng đã được thu hồi/tất toán hoặc chuyển loại theo quyết định | Không còn số dư tạm ứng mở |
| `WRITTEN_OFF` | Được xử lý thành tổn thất theo thẩm quyền | Không còn theo dõi như khoản phải thu có thể thu hồi, nhưng vẫn giữ hồ sơ |
| `REJECTED` | Đề nghị không được chấp thuận | Không phát sinh khoản tạm ứng |

Trạng thái khoản tạm ứng độc lập với trạng thái giao dịch gốc. Ví dụ giao dịch gốc có thể `PENDING_INVESTIGATION` trong khi khoản tạm ứng là `ADVANCED`; khi giao dịch gốc được xác nhận thành công, khoản tạm ứng chuyển sang `RECOVERY_PENDING`.

### 5.2. Tiếp nhận yêu cầu

Ghi nhận khách hàng, tài khoản, mã giao dịch gốc, số tiền đã ghi Nợ/đang chờ, lý do yêu cầu và bằng chứng khách hàng đã liên hệ tra soát. Không tạo hồ sơ tạm ứng tách rời không có liên kết với lệnh gốc.

### 5.3. Xác minh trạng thái và vị trí tiền

Tra cứu sổ giao dịch, bút toán Nợ/Có, khoản giữ, thông điệp thanh toán, tài khoản clearing/Nostro, phản hồi ngân hàng trung gian/thụ hưởng và các yêu cầu return/recall. Nếu không xác định được giao dịch đã đi đến đâu, ghi rõ trạng thái unknown và không giả định tiền đang ở ngân hàng gửi.

### 5.4. Tính số tiền và kiểm tra hạn mức

Tính giá trị đủ điều kiện, trừ khoản đã hoàn/tạm ứng, kiểm tra hạn mức theo khách hàng và giao dịch. Nếu nhiều lệnh cùng khách hàng đang được yêu cầu tạm ứng, đánh giá tổng khoản mở để không vượt hạn mức tổng.

### 5.5. Phê duyệt và ghi nhận

Sau khi đủ điều kiện và được phê duyệt, tạo một mã tạm ứng riêng, liên kết với mã giao dịch gốc. Ghi Có cho khách hàng hoặc cấp tiền qua phương thức được duyệt, đồng thời ghi nhận khoản phải thu/chi phí theo chính sách. Lưu số tiền, loại tiền, tỷ giá, ngày hiệu lực, ngày rà soát và điều kiện thu hồi.

### 5.6. Theo dõi tra soát và rà soát định kỳ

Khoản tạm ứng không kết thúc việc tra soát. Đơn vị phụ trách vẫn phải theo dõi ngân hàng đối tác, phản hồi, vị trí tiền và deadline. Mỗi lần có kết quả mới phải đánh giá lại khoản tạm ứng và cập nhật trạng thái, không chờ đến ngày hết hạn mới xử lý.

### 5.7. Tất toán khoản tạm ứng

Khoản tạm ứng kết thúc khi được thu hồi/đối trừ hợp lệ, được thay thế bằng khoản hoàn trả cuối cùng, được chuyển thành bồi hoàn/chi phí theo quyết định, hoặc được xử lý tổn thất theo thẩm quyền. Phải xác định rõ số dư còn lại bằng không hoặc đã được phân loại lại đúng bản chất.

## 6. Tác động đến số dư khách hàng và khả năng sử dụng

### 6.1. Ghi Có tạm thời vào tài khoản thanh toán

Khi ngân hàng cấp tạm ứng 80.000.000 VND vào tài khoản thanh toán, số dư sổ cái và số dư khả dụng có thể tăng tương ứng nếu khoản tiền được phép sử dụng ngay. Nếu sản phẩm chỉ cho xem khoản tạm ứng nhưng chưa cho rút/chuyển, phải hiển thị riêng và không cộng vào khả dụng.

Giao diện cần phân biệt “số dư từ giao dịch đã hoàn tất” với “khoản tạm ứng đang chờ xử lý”. Không làm khách hàng hiểu rằng ngân hàng đã nhận được tiền return hoặc lệnh gốc chắc chắn thất bại.

### 6.2. Tạm ứng có hạn chế sử dụng

Chính sách có thể cho phép ghi nhận khoản tạm ứng nhưng giữ một phần hoặc toàn bộ đến khi đủ điều kiện. Khi đó cần thể hiện riêng số dư sổ cái, số dư khả dụng và khoản bị hạn chế. Không gộp khoản tạm ứng chưa sử dụng được vào số dư khả dụng.

Ví dụ khoản tạm ứng 50.000.000 VND, trong đó 20.000.000 VND được phép sử dụng ngay và 30.000.000 VND đang bị giữ theo điều kiện sản phẩm. Số dư khả dụng chỉ tăng 20.000.000 VND; 30.000.000 VND còn lại phải được trình bày rõ là khoản tạm ứng hạn chế.

### 6.3. Công thức số dư khả dụng

Mô hình khái quát:

```text
Số dư khả dụng mới
  = Số dư khả dụng trước tạm ứng
  + Phần tạm ứng được phép sử dụng
  - Khoản giữ/hạn chế mới
  - Khoản thu hồi/đối trừ đã có hiệu lực
```

Không cộng toàn bộ khoản tạm ứng nếu chỉ một phần được sử dụng. Khi thu hồi, phải giảm khả dụng theo đúng số tiền được ghi Nợ hợp lệ; không vừa giảm số dư vừa giữ nguyên một hold đã được chuyển thành bút toán.

### 6.4. Tác động hạn mức

Khoản tạm ứng có thể không phải là giao dịch chuyển tiền mới của khách hàng, nhưng có thể làm tăng dư nợ phải thu của ngân hàng hoặc sử dụng hạn mức hỗ trợ theo chính sách. Cần phân biệt:

- Hạn mức chuyển tiền của lệnh gốc.
- Hạn mức tạm ứng/ghi Có tạm thời.
- Hạn mức thấu chi/tín dụng của khách hàng (nếu có).
- Hạn mức tổng khoản tạm ứng chưa tất toán theo khách hàng/đơn vị.

Không giải phóng hạn mức chuyển tiền gốc chỉ vì đã tạm ứng. Cũng không coi khoản tạm ứng là một khoản chuyển tiền thứ hai để tiêu thụ lại hạn mức chuyển tiền, trừ khi chính sách quy định rõ.

## 7. Bút toán kế toán và sổ theo dõi

### 7.1. Ghi nhận khoản tạm ứng có thể thu hồi

Nếu ngân hàng ghi Có tạm thời vào tài khoản khách hàng và có quyền thu hồi theo thỏa thuận, bút toán khái niệm có thể là:

| Tài khoản | Nợ | Có |
|---|---:|---:|
| Khoản phải thu tạm ứng/ứng trước khách hàng hoặc tài khoản theo dõi phù hợp | 80.000.000 VND | |
| Tiền gửi phải trả khách hàng | | 80.000.000 VND |

Khoản phải thu tạm ứng phản ánh quyền đòi lại theo điều khoản; tiền gửi phải trả khách hàng tăng do ghi Có. Tên tài khoản và cách phân loại thực tế theo chính sách kế toán của ngân hàng. Không ghi giảm khoản thanh toán gốc nếu giao dịch gốc vẫn đang được tra soát.

### 7.2. Tạm ứng theo cơ chế hạn chế sử dụng

Nếu tiền được ghi nhận nhưng chưa khả dụng toàn bộ, sổ phụ cần theo dõi phần được sử dụng và phần bị giữ. Bút toán tổng hợp có thể vẫn ghi nhận khoản phải thu và nghĩa vụ tiền gửi theo số tiền cấp, trong khi khoản hold là dữ liệu quản lý khả dụng. Không tạo thêm bút toán Nợ/Có chỉ để phản ánh hold nếu quy trình kế toán không yêu cầu.

### 7.3. Thu hồi khoản tạm ứng từ tài khoản khách hàng

Khi có căn cứ thu hồi và khách hàng đã được thông báo/đồng ý theo điều khoản, ngân hàng ghi Nợ tài khoản khách hàng và giảm khoản phải thu tạm ứng:

| Tài khoản | Nợ | Có |
|---|---:|---:|
| Tiền gửi phải trả khách hàng | 80.000.000 VND | |
| Khoản phải thu tạm ứng/ứng trước khách hàng | | 80.000.000 VND |

Nếu chỉ thu hồi một phần, ghi theo số tiền thực thu và giữ số dư khoản phải thu còn lại. Không tự động ghi Nợ tài khoản khác ngoài phạm vi ủy quyền/căn cứ được phép.

### 7.4. Đối trừ với khoản hoàn trả của giao dịch gốc

Nếu giao dịch gốc bị return và tiền thực tế quay về, ngân hàng có thể dùng giá trị return để tất toán khoản tạm ứng theo điều khoản. Ví dụ đã tạm ứng 80.000.000 VND, tiền return thực nhận quy đổi là 80.000.000 VND. Ngân hàng ghi nhận tiền return và thu hồi/đối trừ khoản phải thu tạm ứng; không ghi Có khách hàng thêm 80.000.000 VND mà không xử lý khoản tạm ứng đã cấp.

Nếu tiền return chỉ là 78.000.000 VND do phí/tỷ giá hoặc khấu trừ được xác nhận, ngân hàng phải xác định phần chênh lệch do ai chịu. Không tự coi 2.000.000 VND còn lại là nợ khách hàng nếu hợp đồng không cho phép.

### 7.5. Chuyển thành bồi hoàn hoặc xử lý tổn thất

Nếu kết quả tra soát xác định ngân hàng phải bồi hoàn cuối cùng hoặc quyết định miễn thu hồi theo chính sách, khoản phải thu tạm ứng được phân loại lại/ghi giảm theo phê duyệt và ghi nhận chi phí hoặc khoản phải trả phù hợp. Không giữ khoản phải thu giả định khi ngân hàng không còn quyền thu hồi.

### 7.6. Phí và lãi

Không tự động tính lãi hoặc phí cho khoản tạm ứng chỉ vì có số dư phải thu. Nếu khoản tạm ứng là sản phẩm tín dụng, áp dụng hợp đồng tín dụng, lãi suất, phí, kỳ hạn và thông tin công bố. Nếu là ghi Có tạm thời để xử lý tra soát, cách tính phí/lãi phải được quy định rõ và phù hợp pháp luật/chính sách. Không thu phí tạm ứng hai lần do retry hoặc gia hạn hồ sơ nếu điều khoản không cho phép.

## 8. Kết quả giao dịch gốc và cách tất toán tạm ứng

### 8.1. Giao dịch gốc được xác nhận đã thanh toán thành công

Nếu ngân hàng nhận xác nhận người hưởng đã nhận tiền hoặc có bằng chứng settlement cuối cùng, ngân hàng đánh giá khoản tạm ứng đã cấp cho người gửi. Nếu tạm ứng có quyền thu hồi, chuyển sang `RECOVERY_PENDING`, thông báo khách hàng và thu hồi theo thỏa thuận. Không tự động ghi Nợ nếu chưa có căn cứ hợp lệ.

Nếu khách hàng được tạm ứng là người hưởng của một khoản chuyển đến và sau đó ngân hàng nhận tiền gốc, ngân hàng dùng tiền gốc để tất toán khoản tạm ứng theo điều khoản. Không ghi Có người hưởng lần thứ hai.

### 8.2. Giao dịch gốc bị từ chối và tiền return về

Khi tiền return thực tế được nhận và đối soát, ngân hàng xác định số tiền, loại tiền, phí và tỷ giá. Nếu khách hàng đã được tạm ứng, dùng return để thu hồi/đối trừ khoản tạm ứng trước khi ghi phần còn lại cho khách hàng.

Ví dụ khoản chuyển 100.000.000 VND bị ghi Nợ; ngân hàng tạm ứng 80.000.000 VND. Sau đó tiền gốc được return đầy đủ 100.000.000 VND. Nếu thỏa thuận cho phép đối trừ, ngân hàng thu hồi 80.000.000 VND tạm ứng từ giá trị return và ghi Có thêm 20.000.000 VND còn lại cho khách hàng. Tổng khách hàng nhận từ tạm ứng và return là 100.000.000 VND, không phải 180.000.000 VND.

### 8.3. Giao dịch gốc bị hủy nhưng tiền chưa về

Thông báo hủy/recall thành công ở mức thông điệp chưa chắc tiền đã quay về. Nếu chưa nhận được giá trị, khoản tạm ứng tiếp tục được theo dõi theo chính sách. Không tất toán khoản phải thu tạm ứng chỉ dựa trên yêu cầu hủy hoặc trạng thái “recall sent”.

### 8.4. Giao dịch gốc vẫn chưa rõ kết quả đến hết thời hạn

Nếu đối tác chưa trả lời, ngân hàng tiếp tục tra soát, xin gia hạn hoặc xử lý theo chính sách khoản tạm ứng. Có thể chuyển sang khoản phải thu có kỳ hạn/biện pháp thu hồi khác nếu hợp đồng cho phép. Không tự kết luận giao dịch thất bại chỉ vì đã quá thời gian dự kiến.

### 8.5. Tạm ứng không được thu hồi đầy đủ

Nếu khách hàng không đủ số dư để thu hồi, ngân hàng phải xem xét cách thu theo hợp đồng: thu một phần, lịch trả, chuyển dư nợ hoặc biện pháp khác được phép. Không tự tạo thấu chi hoặc ghi Nợ vượt số dư nếu không có hạn mức. Nếu không có quyền thu hồi hoặc không thể thu hồi, chuyển cấp có thẩm quyền phân loại tổn thất/bồi hoàn.

### 8.6. Phát hiện đã có khoản hoàn trước khi cấp tạm ứng

Nếu đối soát cho thấy tiền return/ghi Có đã được ghi nhận trước thời điểm cấp tạm ứng nhưng dữ liệu cập nhật chậm, ngân hàng phải dừng giải ngân hoặc thu hồi khoản cấp nhầm theo quy trình. Cần lưu nguyên nhân sai lệch và xử lý nếu khách hàng đã sử dụng khoản tiền. Không ghi đè lịch sử để làm như khoản tạm ứng chưa từng phát sinh.

## 9. Tình huống tạm ứng cho người gửi và người hưởng

### 9.1. Tạm ứng cho người gửi tiền

Người gửi đã bị ghi Nợ nhưng không biết người hưởng đã nhận tiền hay chưa. Khoản tạm ứng ghi Có lại cho người gửi có thể làm số dư tăng trong khi lệnh gốc vẫn có thể hoàn tất sau đó. Nếu giao dịch gốc thành công, ngân hàng cần thu hồi khoản tạm ứng theo điều khoản; nếu giao dịch bị return, đối trừ tiền return với khoản tạm ứng.

Hồ sơ cần nêu rõ khách hàng là người gửi, tài khoản đã bị ghi Nợ, khoản tạm ứng cấp vào tài khoản nào và quyền thu hồi khi lệnh gốc được xác nhận thành công.

### 9.2. Tạm ứng cho người hưởng

Người hưởng báo chưa nhận được khoản chuyển đến hoặc có bằng chứng chuyển tiền nhưng ngân hàng chưa nhận settlement. Nếu sản phẩm cho phép ứng trước, ngân hàng cấp tiền cho người hưởng dựa trên rủi ro ngân hàng gửi/đối tác và điều khoản thu hồi nếu tiền không đến.

Khi tiền gốc đến, ngân hàng không ghi Có thêm cho người hưởng; dùng giá trị nhận được để tất toán khoản tạm ứng. Nếu tiền gốc không đến hoặc bị từ chối, xử lý nghĩa vụ của người được ứng theo hợp đồng. Không ghi nhận khoản tiền chưa nhận từ đối tác như tiền gửi đã quyết toán.

### 9.3. Không cấp cho cả hai phía cho cùng một khoản tiền

Ngân hàng cần kiểm soát để không tạm ứng cho người gửi và người hưởng đồng thời đối với cùng một khoản chuyển nếu không có cơ chế được phê duyệt đặc biệt. Nếu một bên đã được cấp, hồ sơ liên kết phải cảnh báo cho bên xử lý còn lại để tránh tổng giá trị ngân hàng cấp vượt mức rủi ro được chấp thuận.

## 10. Retry, giao dịch trùng và khoản tạm ứng

### 10.1. Retry cùng lệnh không tạo tạm ứng mới

Nếu khách hàng gửi lại yêu cầu tra soát hoặc yêu cầu tạm ứng cùng mã hồ sơ do timeout, ngân hàng tra cứu hồ sơ gốc và trả trạng thái hiện tại. Không tạo khoản tạm ứng mới, không ghi Có khách hàng lần hai và không tạo thêm khoản phải thu.

Mỗi khoản tạm ứng có mã riêng, liên kết với giao dịch gốc. Một giao dịch gốc có thể có nhiều lần liên hệ/attempt nhưng chỉ được cấp tổng số tiền tạm ứng trong giới hạn đã phê duyệt.

### 10.2. Hai lệnh chuyển độc lập cùng số tiền/người hưởng

Nếu khách hàng có hai lệnh chuyển độc lập, mỗi lệnh có mã riêng và cả hai đang tra soát, phải đánh giá tạm ứng riêng theo từng giao dịch. Không gộp hai hồ sơ chỉ vì số tiền/người hưởng giống nhau. Ngược lại, phải đánh giá tổng khoản tạm ứng mở theo khách hàng và hạn mức tổng.

### 10.3. Một giao dịch gốc bị ghi Nợ hai lần

Nếu cùng một chỉ thị bị ghi Nợ hai lần do lỗi retry, đây là sai sót xử lý. Ngân hàng cần xác định bút toán trùng, xử lý đảo/hoàn và phí theo chính sách sai sót. Không dùng khoản tạm ứng như cách thay thế cho việc sửa lỗi hạch toán; phải điều chỉnh giao dịch gốc đúng bản chất.

### 10.4. Hai giao dịch độc lập bị nhầm là một

Nếu hai chỉ thị độc lập bị hệ thống gộp thành một và chỉ một khoản ghi Nợ/settlement được thực hiện, cần xử lý lệnh còn thiếu theo chỉ thị khách hàng và trạng thái hiện tại. Không tạo tạm ứng để bù cho giao dịch chưa được thực hiện nếu chưa xác định khách hàng muốn tiếp tục thanh toán hay hủy nghĩa vụ.

### 10.5. Retry của nghiệp vụ thu hồi

Khi gửi lại lệnh thu hồi/đối trừ khoản tạm ứng do timeout, dùng cùng mã yêu cầu thu hồi. Tra cứu bút toán đã ghi Nợ và số dư khoản phải thu trước khi gửi lại. Không thu hồi hai lần cùng số tiền chỉ vì kênh chưa nhận được phản hồi.

## 11. Ngoại lệ và rủi ro cần kiểm soát

| Tình huống | Rủi ro | Hướng xử lý |
|---|---|---|
| Tạm ứng khi giao dịch gốc chưa được xác minh | Cấp tiền không có căn cứ | Dừng phê duyệt; xác minh mã lệnh, bút toán và trạng thái thanh toán |
| Tạm ứng toàn bộ dù chính sách chỉ cho một phần | Vượt hạn mức rủi ro | Tính lại giá trị đủ điều kiện và giới hạn theo chính sách |
| Đã return nhưng dữ liệu chưa đồng bộ | Cấp tạm ứng trùng với khoản đã hoàn | Tra cứu clearing/Nostro và lịch sử ghi Có trước khi cấp |
| Tạm ứng cho người gửi và người hưởng cùng lúc | Ngân hàng cấp gấp đôi cho một giao dịch | Liên kết hồ sơ hai phía và kiểm tra tổng rủi ro |
| Giao dịch gốc sau đó thành công | Khách hàng giữ cả tiền tạm ứng và giá trị chuyển | Thu hồi/đối trừ theo căn cứ và thông báo |
| Giao dịch gốc bị return | Khách hàng nhận tạm ứng và return hai lần | Đối trừ return với khoản tạm ứng; chỉ ghi phần còn lại |
| Return message đã phát nhưng tiền chưa về | Hoàn/đối trừ quá sớm | Giữ khoản tạm ứng mở đến khi có bằng chứng giá trị về hoặc căn cứ khác |
| Tạm ứng bị retry | Ghi Có và khoản phải thu trùng | Dùng mã tạm ứng/idempotency; tra cứu bút toán trước retry |
| Hai lệnh độc lập cùng số tiền bị gộp | Bỏ sót một yêu cầu tạm ứng hợp lệ | Tra cứu theo từng mã giao dịch gốc và nghĩa vụ |
| Khách hàng không đủ số dư khi thu hồi | Tạo thấu chi ngoài hợp đồng | Thu theo lịch/cơ chế được phép hoặc chuyển xử lý rủi ro |
| Tài khoản khách hàng bị phong tỏa | Ghi Có/thu hồi trái lệnh hạn chế | Kiểm tra phạm vi lệnh; xin quyết định pháp lý/tuân thủ nếu cần |
| Tỷ giá return khác tỷ giá tạm ứng | Chênh lệch không rõ bên chịu | Đối chiếu số tiền từng đồng tiền và điều khoản tỷ giá/phí |
| Phí correspondent bị trừ | Khách hàng bị thiếu tiền hoàn | Xác định phí thực tế, bên chịu phí và bút toán riêng |
| Khoản tạm ứng quá hạn | Không theo dõi được khoản phải thu | Cảnh báo, rà soát, gia hạn/chuyển loại/thu hồi theo thẩm quyền |
| Không có quyền thu hồi trong hợp đồng | Ghi Nợ khách hàng trái căn cứ | Dừng thu hồi; chuyển pháp chế/rủi ro xác định hướng xử lý |
| Nhầm tạm ứng với bồi thường cuối cùng | Phân loại kế toán và nghĩa vụ sai | Xác định bản chất, phê duyệt chuyển loại và lưu lý do |

### 11.1. Khách hàng khiếu nại về việc thu hồi

Nếu khách hàng không đồng ý khoản thu hồi, ngân hàng phải cung cấp căn cứ theo phạm vi được phép: giao dịch gốc đã được xác nhận thành công, điều khoản tạm ứng, số tiền đã cấp và cách tính khoản thu hồi. Nếu tranh chấp về quyền thu hồi, chuyển bộ phận khiếu nại/pháp chế; không tiếp tục ghi Nợ ngoài phạm vi đã được phép.

### 11.2. Tạm ứng đã được sử dụng hết

Việc khách hàng đã chi tiêu khoản tạm ứng không làm mất nghĩa vụ hoàn trả nếu điều khoản quy định có quyền thu hồi. Ngân hàng cần áp dụng quy trình nhắc nợ/thu hồi hợp lệ, đánh giá khả năng trả và không tự ý tạo khoản vay mới hoặc lãi/phí ngoài thỏa thuận.

### 11.3. Giao dịch gốc thành công sau khi khoản tạm ứng đã được tất toán

Nếu khoản tạm ứng đã được chuyển loại hoặc đóng nhưng sau đó nhận được bằng chứng giao dịch gốc thành công, ngân hàng rà soát lại quyết định và quyền thu hồi. Nếu vẫn còn quyền và nghĩa vụ, mở hồ sơ thu hồi/điều chỉnh mới có liên kết với hồ sơ cũ. Không sửa ngược trạng thái lịch sử mà không lưu dấu vết.

## 12. Đối soát khoản tạm ứng và giao dịch gốc

### 12.1. Ba lớp cần đối chiếu

Đối soát phải xem đồng thời:

1. **Giao dịch gốc:** mã chuyển tiền, số tiền, loại tiền, tài khoản nguồn/đích, trạng thái, thông điệp thanh toán và kết quả đối tác.
2. **Khoản tạm ứng:** mã tạm ứng, số tiền được duyệt, số tiền đã ghi Có/cấp, phần được sử dụng, phần hạn chế và số dư còn mở.
3. **Thu hồi/return:** số tiền return thực nhận, phí/tỷ giá, số tiền đã đối trừ/thu hồi, số tiền còn phải thu và bút toán cuối.

Không đối chiếu chỉ theo tổng số tiền tài khoản vì khoản tạm ứng và khoản return có thể cùng xuất hiện trong một ngày nhưng phục vụ cùng một giao dịch gốc.

### 12.2. Dữ liệu cần đối chiếu

- Mã giao dịch gốc và mã tham chiếu ngân hàng/đối tác.
- Bút toán ghi Nợ khách hàng, hold và số dư trước/sau.
- Sao kê Nostro/clearing và trạng thái tiền tại ngân hàng trung gian.
- Mã hồ sơ tra soát, yêu cầu bổ sung thông tin, recall/return.
- Mã khoản tạm ứng, quyết định phê duyệt, số tiền, loại tiền và ngày cấp.
- Bút toán ghi Có tạm ứng, tài khoản phải thu và số dư khoản tạm ứng.
- Bằng chứng khách hàng đã được thông báo/đồng ý điều kiện thu hồi.
- Giá trị return thực nhận, phí, tỷ giá và ngày giá trị.
- Bút toán thu hồi/đối trừ, số dư phải thu còn lại và trạng thái tất toán.

### 12.3. Bảng tình huống đối soát

| Tình huống | Giao dịch gốc | Tạm ứng | Kết quả đúng |
|---|---|---|---|
| Chưa rõ kết quả, chưa tạm ứng | Pending/unknown | Không có | Tiếp tục tra soát; không phát sinh ghi Có tạm ứng |
| Đã tạm ứng, giao dịch gốc pending | Pending/unknown | Outstanding | Giữ khoản tạm ứng mở và theo dõi deadline |
| Giao dịch gốc thành công | Completed/settled | Outstanding | Thu hồi theo căn cứ; không coi là return |
| Giao dịch gốc bị return, tiền về đủ | Returned/settled | Outstanding | Đối trừ return với tạm ứng; ghi phần dư hợp lệ cho khách hàng |
| Return message đã có, tiền chưa về | Return pending | Outstanding | Chưa tất toán khoản tạm ứng chỉ từ thông điệp |
| Tạm ứng bị ghi Có hai lần do retry | Một mã tạm ứng | Hai bút toán | Phát hiện lỗi trùng, điều chỉnh có tham chiếu |
| Hai giao dịch gốc độc lập cùng số tiền | Hai mã gốc | Hai hồ sơ riêng nếu được duyệt | Đối soát từng khoản; kiểm tra hạn mức tổng |
| Thu hồi đã ghi Nợ nhưng phản hồi timeout | Giao dịch gốc theo trạng thái riêng | Recovery posted | Retry tra cứu trạng thái; không thu Nợ lần hai |

### 12.4. Đối soát cuối ngày

Cuối ngày, đối chiếu tổng khoản tạm ứng được phê duyệt với số bút toán ghi Có thực tế; tổng khoản thu hồi với bút toán ghi Nợ; tổng return nhận được với sao kê Nostro/clearing; và số dư các khoản phải thu tạm ứng còn mở. Mỗi khoản mở cần có mã giao dịch gốc, ngày cấp, số tiền, hạn rà soát, trạng thái tra soát và người phụ trách.

Phải phát hiện các trường hợp:

- Có phê duyệt nhưng chưa ghi Có tạm ứng.
- Đã ghi Có khách hàng nhưng chưa ghi nhận khoản phải thu/chi phí đối ứng theo chính sách.
- Tạm ứng đã thu hồi nhưng hồ sơ vẫn báo outstanding.
- Return đã về nhưng chưa đối trừ/hoàn khách hàng.
- Tạm ứng và return cùng được ghi Có khách hàng mà không có bút toán đối ứng.
- Một mã tạm ứng có nhiều lần ghi Có hoặc thu hồi.
- Một giao dịch gốc có nhiều khoản tạm ứng vượt giới hạn.

### 12.5. Xử lý giao dịch chưa rõ kết quả

Nếu ngân hàng gửi yêu cầu tra soát hoặc thu hồi nhưng chưa nhận phản hồi, giữ trạng thái unknown/pending. Tra cứu theo mã giao dịch gốc và mã yêu cầu. Không cấp thêm tạm ứng chỉ vì chưa nhận được phản hồi; nếu cần tăng mức tạm ứng, phải có đánh giá và phê duyệt mới trong giới hạn chính sách.

Nếu timeout xảy ra sau khi ghi Có tạm ứng, tra cứu mã tạm ứng và bút toán trước khi gửi lại yêu cầu. Nếu đã ghi Có, chỉ trả trạng thái đã cấp; không ghi Có lần hai. Nếu timeout khi thu hồi, tra cứu bút toán Nợ và khoản phải thu trước khi retry.

## 13. Yêu cầu khi tải cao và quản lý nhiều khoản tạm ứng

### 13.1. Độ trễ theo từng chặng

Đo riêng thời gian:

- Tiếp nhận yêu cầu tạm ứng và xác minh khách hàng.
- Tra cứu trạng thái giao dịch gốc, hold, ledger, clearing/Nostro.
- Đánh giá điều kiện, tính số tiền và kiểm tra hạn mức.
- Phê duyệt và ghi nhận khoản tạm ứng.
- Cập nhật số dư khả dụng và thông báo khách hàng.
- Theo dõi RFI/recall/return và rà soát đến hạn.
- Đối trừ/thu hồi, ghi nhận return và tất toán khoản phải thu.

Theo dõi thông lượng đỉnh, p95/p99, tỷ lệ timeout, số hồ sơ chờ phê duyệt, số khoản quá hạn, giá trị tạm ứng đang mở và tuổi khoản chưa rõ kết quả. Ngưỡng thời gian cần theo sản phẩm, kênh và SLA được phê duyệt; không đặt một thời gian chung cho mọi tra soát.

### 13.2. Tính đúng số dư khi nhiều yêu cầu đồng thời

Khi khách hàng có nhiều giao dịch đang tra soát, tổng tạm ứng đã cấp và đang chờ cấp phải được tính trước khi phê duyệt. Hai yêu cầu cùng tham chiếu một giao dịch gốc không được cấp hai lần. Hai giao dịch gốc độc lập có thể được tạm ứng riêng, nhưng tổng phải nằm trong hạn mức khách hàng và ngân hàng.

Nếu hai nhân viên đồng thời xử lý cùng hồ sơ, chỉ một quyết định cấp tiền được ghi nhận. Nếu một khoản đã được phê duyệt và ghi Có, lần xử lý còn lại phải đọc trạng thái mới và không cấp trùng.

### 13.3. Tính đúng khi giao dịch gốc và tạm ứng cập nhật đồng thời

Có thể tiền return về cùng lúc nhân viên đang phê duyệt tạm ứng, hoặc lệnh gốc chuyển sang completed trong khi khoản tạm ứng đang được ghi Có. Ngân hàng cần kiểm tra lại trạng thái gốc ngay trước khi ghi nhận tạm ứng và kiểm soát việc cập nhật đồng thời. Nếu return đã được ghi nhận, dừng cấp tạm ứng; nếu tạm ứng đã cấp, xử lý đối trừ khi return về.

### 13.4. Cảnh báo và tuổi khoản

Theo dõi khoản tạm ứng theo ngày cấp, hạn rà soát, số tiền còn mở, trạng thái giao dịch gốc, số lần gia hạn và đơn vị phụ trách. Cảnh báo khi gần đến hạn, quá hạn, đối tác không phản hồi, khách hàng không đủ số dư thu hồi hoặc phát hiện return chưa được đối trừ.

### 13.5. Không để tải cao tạo ghi Có/thu hồi trùng

Một mã tạm ứng chỉ được ghi Có một lần theo số tiền được duyệt. Một khoản thu hồi chỉ được ghi Nợ một lần cho cùng mã yêu cầu. Retry dùng cùng mã; hai giao dịch gốc độc lập dùng mã tạm ứng riêng. Không chạy lại toàn bộ batch tạm ứng hoặc thu hồi khi chưa đối soát các dòng đã hoàn tất.

## 14. Hồ sơ và dấu vết kiểm toán

Mỗi khoản tạm ứng cần có hồ sơ đủ để tái dựng lý do cấp tiền, quyền phê duyệt, tác động số dư và kết quả thu hồi. Tối thiểu lưu:

| Nhóm dữ liệu | Nội dung |
|---|---|
| Giao dịch gốc | Mã lệnh, tài khoản nguồn/đích, người gửi/người hưởng, số tiền, loại tiền, ngày giá trị và trạng thái |
| Tra soát | Mã hồ sơ, lý do, RFI/recall/return, ngân hàng liên quan, deadline và bằng chứng phản hồi |
| Điều kiện | Tiêu chí đủ điều kiện, hạn mức áp dụng, kết quả kiểm tra tuân thủ và căn cứ không bị hạn chế |
| Tạm ứng | Mã tạm ứng, số tiền, loại tiền, tỷ giá, ngày cấp, ngày hiệu lực, thời hạn và phần được sử dụng |
| Phê duyệt | Người đề xuất, người kiểm tra, người duyệt, cấp duyệt, lý do và ngoại lệ |
| Khách hàng | Thông báo điều kiện, xác nhận, quyền thu hồi/đối trừ, tài khoản áp dụng và thời điểm |
| Kế toán | Bút toán Nợ/Có, tài khoản phải thu/chi phí, số dư khoản tạm ứng và phí/lãi nếu có |
| Thu hồi | Mã thu hồi, số tiền, ngày ghi Nợ, số tiền thực thu, phần còn lại và phương thức thu |
| Return | Số tiền thực nhận, loại tiền, phí correspondent, tỷ giá, ngày giá trị và bút toán đối trừ |
| Lịch sử | Các lần retry, điều chỉnh, gia hạn, thay đổi trạng thái, người xử lý và lý do |

Không xóa giao dịch gốc khi cấp tạm ứng. Không ghi đè khoản tạm ứng cũ khi tăng/giảm số tiền; phải tạo bút toán điều chỉnh có tham chiếu và phê duyệt. Nếu khoản tạm ứng được chuyển thành bồi thường hoặc tổn thất, lưu quyết định và căn cứ phân loại.

## 15. Tiêu chí nghiệm thu nghiệp vụ

Các tiêu chí sau xác nhận khoản tạm ứng được cấp có điều kiện, ghi nhận đúng số dư và được tất toán theo kết quả giao dịch gốc. Hạn mức, tỷ lệ tạm ứng, thời hạn, quyền thu hồi, phí/lãi và cách hạch toán phải theo chính sách/hợp đồng đã phê duyệt.

| Mã | Điều kiện kiểm tra | Kết quả mong đợi |
|---|---|---|
| BANK-ADV-01 | Khách hàng đề nghị tạm ứng nhưng chưa xác định được giao dịch gốc | Không cấp tiền; yêu cầu xác minh mã giao dịch và quyền khách hàng |
| BANK-ADV-02 | Lệnh gốc đã ghi Nợ nhưng trạng thái settlement chưa rõ | Có thể xem xét theo chính sách; giữ nguyên trạng thái tra soát của lệnh gốc |
| BANK-ADV-03 | Giao dịch gốc đã hoàn tất và không còn căn cứ tạm ứng | Từ chối đề nghị mới hoặc chuyển xử lý thu hồi nếu khoản đã cấp |
| BANK-ADV-04 | Có lệnh phong tỏa/hạn chế pháp lý ngăn cấp tiền | Không cấp trái phạm vi hạn chế; chuyển đúng cấp xử lý |
| BANK-ADV-05 | Tạm ứng vượt hạn mức nhân viên | Chuyển đúng cấp phê duyệt; không chia nhỏ để né hạn mức |
| BANK-ADV-06 | Hai nhân viên đồng thời xử lý cùng mã giao dịch gốc | Chỉ một khoản tạm ứng được ghi nhận trong phạm vi phê duyệt |
| BANK-ADV-07 | Khách hàng chưa chấp thuận điều kiện thu hồi theo yêu cầu sản phẩm | Không ghi nhận tạm ứng có quyền thu hồi cho đến khi có căn cứ hợp lệ |
| BANK-ADV-08 | Tạm ứng 80.000.000 VND theo phê duyệt | Tạo mã tạm ứng riêng, liên kết lệnh gốc và lưu số tiền/ngày cấp/thời hạn |
| BANK-ADV-09 | Ghi Có tạm ứng vào tài khoản thanh toán | Số dư tăng đúng số tiền; trạng thái tạm ứng được hiển thị riêng với hoàn trả cuối cùng |
| BANK-ADV-10 | Tạm ứng chỉ được sử dụng một phần | Số dư khả dụng chỉ tăng phần được phép; phần còn lại hiển thị là khoản hạn chế |
| BANK-ADV-11 | Tạm ứng được ghi nhận nhưng chưa cho sử dụng | Không cộng khoản bị hạn chế vào số dư khả dụng |
| BANK-ADV-12 | Tạm ứng bị gửi lại cùng mã sau timeout | Tra cứu bút toán gốc; không ghi Có hoặc tăng khoản phải thu lần hai |
| BANK-ADV-13 | Hai giao dịch gốc độc lập cùng số tiền/người hưởng | Tạo hai hồ sơ tạm ứng riêng nếu được duyệt; kiểm tra hạn mức tổng khách hàng |
| BANK-ADV-14 | Một giao dịch gốc đã có khoản tạm ứng 80.000.000 VND, yêu cầu cấp thêm 80.000.000 VND | Trừ khoản đã cấp khi tính giá trị còn đủ điều kiện; không vượt hạn mức/tổng giá trị gốc |
| BANK-ADV-15 | Giao dịch gốc sau đó được xác nhận thanh toán thành công | Chuyển khoản tạm ứng sang thu hồi theo điều khoản; không coi giao dịch gốc là return |
| BANK-ADV-16 | Giao dịch gốc bị return và tiền về đủ 100.000.000 VND, đã tạm ứng 80.000.000 VND | Đối trừ 80.000.000 VND; chỉ ghi Có phần còn lại 20.000.000 VND cho khách hàng |
| BANK-ADV-17 | Return message đã gửi nhưng tiền chưa về | Không tất toán khoản tạm ứng chỉ từ thông điệp; tiếp tục theo dõi return pending |
| BANK-ADV-18 | Tiền return về thấp hơn giá trị gốc do phí/tỷ giá | Đối chiếu số tiền thực nhận và điều khoản; không tự động bắt khách hàng chịu chênh lệch |
| BANK-ADV-19 | Khách hàng là người hưởng được tạm ứng trước khi tiền gốc đến | Theo dõi khoản ứng trước riêng; khi tiền gốc về không ghi Có người hưởng lần hai |
| BANK-ADV-20 | Cùng giao dịch gốc có yêu cầu tạm ứng từ người gửi và người hưởng | Cảnh báo liên kết; không cấp hai phía trái chính sách hoặc vượt tổng rủi ro |
| BANK-ADV-21 | Thu hồi toàn bộ khoản tạm ứng 80.000.000 VND có căn cứ | Ghi Nợ khách hàng/đối trừ hợp lệ và giảm khoản phải thu đúng 80.000.000 VND |
| BANK-ADV-22 | Chỉ thu hồi được 30.000.000 VND trên khoản 80.000.000 VND | Ghi nhận đã thu 30.000.000; số dư phải thu còn 50.000.000 VND |
| BANK-ADV-23 | Khách hàng không đủ số dư khi thu hồi | Xử lý theo lịch/cơ chế hợp đồng; không tự tạo thấu chi hoặc ghi Nợ vượt quyền |
| BANK-ADV-24 | Không có căn cứ hợp đồng/quy định cho quyền thu hồi | Không tự ghi Nợ tài khoản; chuyển pháp chế/rủi ro quyết định |
| BANK-ADV-25 | Khoản tạm ứng quá hạn rà soát | Cảnh báo và giao người phụ trách; gia hạn/chuyển loại/thu hồi theo thẩm quyền |
| BANK-ADV-26 | Tạm ứng được quyết định chuyển thành bồi thường cuối cùng | Phân loại lại, ghi nhận chi phí/khoản phải trả phù hợp và lưu phê duyệt |
| BANK-ADV-27 | Tạm ứng bị từ chối | Không phát sinh bút toán ghi Có hoặc khoản phải thu tạm ứng |
| BANK-ADV-28 | Giao dịch gốc đã return trước khi ghi nhận tạm ứng nhưng dữ liệu đồng bộ muộn | Dừng cấp hoặc xử lý cấp nhầm; không ghi nhận hai lần giá trị cho khách hàng |
| BANK-ADV-29 | Timeout sau khi ghi Có tạm ứng | Tra cứu mã tạm ứng; retry không ghi Có lần hai |
| BANK-ADV-30 | Timeout sau khi ghi Nợ thu hồi | Tra cứu bút toán; retry không thu hồi lần hai |
| BANK-ADV-31 | Đối soát cuối ngày khoản tạm ứng đang mở | Khớp mã gốc, mã tạm ứng, số tiền đã cấp, phải thu, return và số dư còn lại |
| BANK-ADV-32 | Một khoản tạm ứng có nhiều lần điều chỉnh | Lưu từng bút toán điều chỉnh, giá trị trước/sau, lý do và phê duyệt |
| BANK-ADV-33 | Tải giao dịch đạt đỉnh đã thống nhất | Đạt p95/p99; không ghi Có/thu hồi trùng và không vượt hạn mức tổng |
| BANK-ADV-34 | Tra cứu lịch sử một khoản đã tất toán | Tái dựng được lệnh gốc, quyết định tạm ứng, bút toán, return/thu hồi và số dư cuối |

### Ví dụ kiểm tra tổng hợp

Khách hàng A có tài khoản thanh toán VND. A chuyển 100.000.000 VND cho người hưởng B; ngân hàng đã ghi Nợ A và gửi lệnh qua ngân hàng trung gian. B chưa xác nhận nhận tiền. Ngân hàng nhận được thông tin khoản chuyển đang được giữ để tra soát và chưa có kết quả settlement cuối. Theo chính sách giả định, ngân hàng được tạm ứng tối đa 80% số tiền gốc đủ điều kiện, khách hàng đã chấp thuận điều kiện thu hồi nếu lệnh gốc sau đó được xác nhận thành công. Cấp có thẩm quyền phê duyệt tạm ứng 80.000.000 VND. Sau đó ngân hàng trung gian trả lại toàn bộ 100.000.000 VND; giả định không có phí/tỷ giá làm giảm số tiền return và điều khoản cho phép đối trừ khoản tạm ứng từ tiền return.

Kết quả cần quan sát:

1. Giao dịch gốc vẫn ở trạng thái đang tra soát; việc tạm ứng không chuyển trạng thái lệnh gốc thành `RETURNED` hoặc `COMPLETED`.
2. Ngân hàng tạo mã tạm ứng riêng, liên kết mã lệnh gốc, lưu căn cứ đủ điều kiện, phê duyệt, xác nhận khách hàng và thời hạn rà soát.
3. Khi ghi Có tạm ứng 80.000.000 VND, tài khoản A tăng đúng 80.000.000 VND theo mức khả dụng được phép; đồng thời ghi nhận khoản phải thu tạm ứng theo chính sách. Không ghi Có 100.000.000 VND.
4. Khi tiền return 100.000.000 VND thực sự về và được đối soát, ngân hàng dùng 80.000.000 VND để tất toán khoản tạm ứng theo thỏa thuận; chỉ ghi Có thêm 20.000.000 VND cho A.
5. Tổng giá trị A nhận lại từ tạm ứng và return là 100.000.000 VND. Không để A nhận 180.000.000 VND và không ghi nhận return như một giao dịch mới không liên quan.
6. Nếu return message đến nhưng tiền chưa về, khoản tạm ứng vẫn được theo dõi mở; không đối trừ/tất toán chỉ từ thông điệp.
7. Nếu thay vào đó lệnh gốc được xác nhận đã thanh toán thành công cho B, ngân hàng chuyển khoản tạm ứng sang thu hồi theo điều khoản; không ghi Có return cho A.
8. Đối soát cuối ngày thể hiện một giao dịch gốc, một khoản tạm ứng 80.000.000 VND, một giá trị return 100.000.000 VND, một bút toán đối trừ 80.000.000 VND và một lần ghi Có phần còn lại 20.000.000 VND.

Khi nghiệm thu, cần đối chiếu trạng thái thanh toán gốc, bút toán ghi Nợ, bằng chứng tiền return thực nhận, quyết định tạm ứng, quyền thu hồi, số dư khách hàng, khoản phải thu, phí/tỷ giá và bút toán đối trừ. Chỉ có thông điệp return hoặc yêu cầu của khách hàng chưa đủ để kết luận tiền đã quay về và khoản tạm ứng có thể tất toán.
