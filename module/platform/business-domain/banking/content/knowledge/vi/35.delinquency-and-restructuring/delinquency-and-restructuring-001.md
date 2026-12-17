# Thời điểm xác định nghĩa vụ chưa được thanh toán đúng hạn

Một nghĩa vụ khoản vay được xác định là chưa thanh toán đúng hạn khi đã qua mốc thanh toán có hiệu lực theo hợp đồng và quy tắc áp dụng mà ngân hàng chưa nhận đủ số tiền hợp lệ theo tiêu chí tiếp nhận của kênh. Ngày đến hạn trên lịch trả nợ là điểm khởi đầu; thời điểm ngân hàng được coi là đã nhận tiền, ngày giá trị, giờ cắt giao dịch, quy tắc ngày nghỉ và trạng thái clearing quyết định khoản tiền có được tính là thanh toán đúng hạn hay không. Nếu tiền đã được nhận hợp lệ đúng hạn nhưng chưa phân bổ do xử lý nội bộ, phải tra soát theo ngày nhận và ngày giá trị; độ trễ posting tự nó không tạo ra quá hạn.

Không thể kết luận khách hàng đã trả nợ chỉ vì ứng dụng hiển thị “đã gửi lệnh”, ngân hàng gửi tiền đã trừ tài khoản hoặc khách hàng cung cấp ảnh chụp lệnh chuyển. Cần xác định dòng tiền đã đến ngân hàng thụ hưởng theo mốc nào, có được coi là cuối cùng hay còn có thể bị trả lại, khoản tiền thuộc khoản vay nào và đã được phân bổ vào gốc, lãi hay phí ra sao. Ngược lại, nếu tiền đã được nhận hợp lệ đúng hạn nhưng bút toán phân bổ nội bộ chạy chậm, không được tự động ghi nhận khách hàng quá hạn chỉ vì sổ phụ khoản vay cập nhật sau.

Trong bài này, “nghĩa vụ chưa được thanh toán đúng hạn” được xét theo từng cấu phần: gốc, lãi, phí và khoản phải trả khác. Khách hàng có thể đã thanh toán một phần nhưng vẫn còn một cấu phần quá hạn. Số ngày quá hạn (DPD), trạng thái nợ và cách phân loại phải theo quy định, hợp đồng và chính sách có hiệu lực; ví dụ trong bài nêu rõ giả định đếm ngày để người học tính nhất quán.

## 1. Trả lời nghiệp vụ: khi nào một nghĩa vụ trở thành quá hạn?

Để xác định đúng, ngân hàng cần trả lời tuần tự:

1. Nghĩa vụ nào đến hạn: gốc, lãi, phí hay khoản khác?
2. Ngày đến hạn và giờ cuối cùng được thanh toán là khi nào theo hợp đồng?
3. Nếu ngày đến hạn rơi vào ngày nghỉ, ngày nào là ngày thanh toán có hiệu lực?
4. Kênh thanh toán nào được sử dụng và hợp đồng quy định thời điểm nào được coi là ngân hàng đã nhận tiền?
5. Số tiền thực nhận, ngày giá trị và trạng thái cuối cùng là gì?
6. Khoản tiền được phân bổ vào nghĩa vụ nào và còn thiếu bao nhiêu?
7. Sau khi mốc thanh toán qua đi, phần chưa thanh toán bắt đầu được tính quá hạn từ thời điểm nào theo quy tắc áp dụng?

Một nghĩa vụ chỉ được đánh dấu đã thanh toán khi số tiền hợp lệ đã được nhận và phân bổ đủ cho nghĩa vụ đó. Nếu chỉ thanh toán một phần, phần còn lại tiếp tục là nghĩa vụ chưa thanh toán. Nếu giao dịch đang chờ xác nhận hoặc chưa rõ kết quả, giữ trạng thái chờ tra soát; không tự đánh dấu đã trả và cũng không vội tạo một khoản quá hạn do lỗi đồng bộ nội bộ.

### 1.1. Ngày đến hạn không phải lúc nào cũng là ngày bắt đầu tính DPD

Nếu hợp đồng quy định khách hàng được thanh toán đến hết ngày 01/04, thì trong ngày 01/04 khách hàng vẫn còn thời gian thực hiện nghĩa vụ. Theo quy tắc đếm ngày giả định trong bài, phần chưa trả được ghi nhận quá hạn sau khi thời hạn thanh toán kết thúc; ngày 02/04 là ngày quá hạn thứ nhất.

Nếu hợp đồng quy định một giờ cắt cụ thể, ví dụ 17:00 ngày 01/04, nghĩa vụ chưa được thanh toán sau 17:00 có thể chuyển sang quá hạn theo quy tắc đó. Nếu hợp đồng không quy định giờ cụ thể, ngân hàng phải dùng quy tắc ngày làm việc/thời điểm tiếp nhận đã công bố và phù hợp với hợp đồng, không tự đặt một giờ cắt bất kỳ.

### 1.2. Trạng thái “đến hạn”, “chưa thanh toán” và “quá hạn” khác nhau

| Trạng thái | Ý nghĩa | Tác động |
|---|---|---|
| Chưa đến hạn | Chưa tới ngày phải thanh toán | Chưa phải nghĩa vụ quá hạn. |
| Đến hạn trong ngày | Đã tới ngày thanh toán nhưng thời hạn trong ngày chưa kết thúc | Theo dõi số phải thu và số đã nhận; chưa kết luận quá hạn nếu khách hàng còn thời gian. |
| Đã thanh toán đủ | Tiền hợp lệ đã được nhận và phân bổ đủ | Nghĩa vụ kỳ đó được tất toán. |
| Đã thanh toán một phần | Số đã phân bổ nhỏ hơn nghĩa vụ đến hạn | Phần còn thiếu vẫn phải theo dõi; có thể quá hạn sau mốc cuối cùng. |
| Chờ xác nhận/chờ phân bổ | Có lệnh hoặc tiền nhận nhưng chưa đủ căn cứ xác định kết quả | Giữ trạng thái chờ; tra soát dòng tiền, reference và khoản vay. |
| Quá hạn | Đã qua mốc thanh toán có hiệu lực, còn số tiền đến hạn chưa được thanh toán | Ghi nhận phần thiếu và ngày bắt đầu quá hạn theo quy tắc. |
| Đã khắc phục quá hạn | Phần thiếu đã được thanh toán/điều chỉnh hợp lệ | Dư nợ quá hạn hiện tại giảm hoặc hết; lịch sử quá hạn vẫn được lưu. |

## 2. Xác định nghĩa vụ phải trả từ hồ sơ khoản vay

### 2.1. Nguồn xác định nghĩa vụ

Nghĩa vụ đến hạn phải lấy từ hợp đồng tín dụng, phụ lục giải ngân, lịch trả nợ đã có hiệu lực, thỏa thuận sửa đổi/cơ cấu và các quyết định miễn giảm hợp lệ. Không chỉ dựa vào một thông báo nhắc nợ nếu thông báo không khớp với điều khoản đang có hiệu lực.

Hồ sơ cần đối chiếu:

- Mã khách hàng, mã hợp đồng và mã khoản vay.
- Lịch trả nợ hiện hành và phiên bản lịch trước đó.
- Các lần giải ngân và dư nợ gốc theo ngày giá trị.
- Lãi suất, cơ sở tính ngày và kỳ tính lãi.
- Số gốc, lãi, phí đến hạn ở từng kỳ.
- Ngày đến hạn, giờ cắt nếu có và quy tắc ngày nghỉ.
- Điều khoản phân bổ khoản thanh toán.
- Quyết định cơ cấu, gia hạn, miễn giảm hoặc thay đổi nghĩa vụ.
- Trạng thái phong tỏa, tranh chấp, thu hồi hoặc chuyển giao khoản vay nếu có ảnh hưởng đến nơi nhận thanh toán.

### 2.2. Tách nghĩa vụ theo cấu phần

Một kỳ có thể gồm nhiều khoản:

| Cấu phần | Ví dụ | Cách theo dõi |
|---|---|---|
| Gốc đến hạn | Một phần gốc theo lịch trả | Theo dõi số phải trả, số đã phân bổ và số còn thiếu. |
| Lãi trong hạn | Lãi phát sinh theo dư nợ và lãi suất | Theo dõi riêng kỳ lãi và ngày đến hạn. |
| Lãi quá hạn/chậm trả | Lãi áp dụng theo điều khoản và quy định | Tách cơ sở, lãi suất, thời gian và căn cứ tính. |
| Phí | Phí quản lý, phí cam kết, phí trả nợ trước hạn nếu phát sinh | Chỉ thu khi có căn cứ và theo thứ tự phân bổ. |
| Khoản khác | Thuế, chi phí hoặc nghĩa vụ khác theo thỏa thuận | Có mã khoản mục và chứng từ riêng. |

Không cộng mọi cấu phần vào một số tổng rồi chỉ lưu trạng thái “đã trả/chưa trả”. Khi khách hàng trả thiếu, ngân hàng cần biết chính xác phần gốc nào, kỳ lãi nào hoặc khoản phí nào còn thiếu để tính quá hạn và thông báo đúng.

### 2.3. Lịch đã thay đổi phải dùng đúng phiên bản có hiệu lực

Nếu lịch trả nợ được sửa đổi trước ngày đến hạn và có hiệu lực trước kỳ đó, nghĩa vụ phải lấy theo lịch mới. Nếu sửa đổi có hiệu lực sau khi nghĩa vụ đã đến hạn, phần nợ cũ không tự mất đi; cần xác định quyết định có điều chỉnh hồi tố hay chỉ áp dụng cho tương lai.

Không dùng lịch mới để xóa lịch cũ. Lịch cũ là căn cứ xác định nghĩa vụ đã đến hạn, lịch sử thanh toán, số ngày quá hạn và việc cơ cấu có xử lý các khoản quá hạn trước đó hay không.

## 3. Ngày đến hạn, giờ cắt và ngày làm việc

### 3.1. Ngày đến hạn theo hợp đồng

Ngày đến hạn có thể được xác định theo ngày cố định hàng tháng, ngày cuối tháng, số ngày kể từ giải ngân hoặc mốc cụ thể trong lịch trả nợ. Nếu ngày 29, 30 hoặc 31 không tồn tại trong tháng, phải dùng quy tắc ngày cuối tháng hoặc quy tắc thay thế được ghi trong hợp đồng.

Ví dụ, kỳ trả nợ ngày 31 hàng tháng có thể được quy định chuyển sang ngày cuối cùng của tháng nếu tháng đó không có ngày 31. Không tự chuyển sang ngày 01 tháng kế tiếp nếu hợp đồng không nói vậy.

### 3.2. Ngày nghỉ và ngày lễ

Khi ngày đến hạn rơi vào ngày nghỉ, hợp đồng có thể quy định:

- Chuyển sang ngày làm việc kế tiếp.
- Chuyển sang ngày làm việc liền trước.
- Giữ ngày đến hạn nhưng cho phép thanh toán vào ngày làm việc tiếp theo mà không bị coi là quá hạn.
- Áp dụng quy tắc riêng theo kênh thanh toán hoặc loại sản phẩm.

Ngân hàng phải lưu ngày đến hạn theo hợp đồng, ngày điều chỉnh do lịch nghỉ và ngày cuối cùng được coi là thanh toán đúng hạn. Không mặc định mọi sản phẩm đều dùng cùng một quy tắc.

Ví dụ giả định: ngày đến hạn rơi vào Chủ nhật 04/04/2027; hợp đồng quy định chuyển sang ngày làm việc kế tiếp. Nếu lịch ngân hàng xác nhận thứ Hai 05/04 là ngày làm việc, ngày thanh toán hiệu lực là 05/04. Khoản tiền nhận hợp lệ trong thời hạn áp dụng ngày 05/04 không bị coi là trễ chỉ vì lịch gốc ghi 04/04.

### 3.3. Giờ cắt giao dịch

Một số kênh có giờ cắt xử lý hoặc giờ chốt ngày. Cần phân biệt:

- Giờ khách hàng khởi tạo lệnh.
- Giờ ngân hàng gửi nhận lệnh.
- Giờ tiền được ghi Có/settlement tại ngân hàng thụ hưởng.
- Ngày giá trị được xác nhận.
- Giờ hệ thống khoản vay phân bổ tiền.

Giờ cắt phải gắn với kênh, loại tiền và điều khoản. Chuyển tiền nhanh, chuyển tiền liên ngân hàng theo lô, nộp tiền mặt tại quầy, trích nợ tự động và thanh toán qua đối tác có thể có mốc nhận tiền khác nhau.

### 3.4. Múi giờ và thời điểm cuối ngày

Nếu khoản vay, tài khoản thanh toán và hệ thống nhận tiền dùng các múi giờ khác nhau, phải quy đổi về múi giờ nghiệp vụ đã quy định. Không lấy timestamp máy chủ hoặc thời gian hiển thị trên thiết bị khách hàng làm căn cứ duy nhất.

Thời điểm chốt ngày phải nhất quán giữa lịch khoản vay, sổ cái, kênh thanh toán và báo cáo quá hạn. Nếu hệ thống ghi nhận một giao dịch lúc 00:05 ngày kế tiếp nhưng ngân hàng đã nhận tiền theo ngày giá trị trước đó, phải dùng ngày giá trị và bằng chứng thanh toán theo quy tắc, không chỉ dùng thời gian posting.

## 4. Phân biệt lệnh thanh toán với tiền đã được nhận

### 4.1. Các trạng thái thanh toán

| Trạng thái | Bằng chứng | Có được coi là đã thanh toán nghĩa vụ? |
|---|---|---|
| Payment initiated | Khách hàng tạo lệnh | Chưa. |
| Accepted by sending bank | Ngân hàng gửi nhận lệnh | Chưa đủ nếu tiền chưa được chuyển/settle theo quy tắc áp dụng. |
| Debited from payer account | Tài khoản khách hàng đã bị trừ | Chưa đủ trong mọi trường hợp; cần xác định nơi nhận và tính cuối cùng của giao dịch. |
| In clearing/processing | Đang xử lý qua hệ thống thanh toán | Chưa kết luận. |
| Credited/settled to receiving bank | Tiền đã được ghi Có/quyết toán tại ngân hàng nhận theo bằng chứng hợp lệ | Có thể được coi là đã nhận theo hợp đồng/kênh; cần phân bổ vào khoản vay. |
| Allocated to loan | Đã xác định khoản vay và cấu phần nghĩa vụ | Cập nhật số đã thanh toán theo số tiền phân bổ. |
| Returned/reversed | Giao dịch bị trả lại/đảo | Điều chỉnh trạng thái và số tiền đã ghi nhận theo kết quả thực tế. |

Không kết luận “đã trả” chỉ từ trạng thái phía ngân hàng gửi. Cũng không kết luận “quá hạn” nếu tiền đã được ngân hàng nhận hợp lệ đúng hạn và chỉ chậm cập nhật ở hệ thống khoản vay.

### 4.2. Ngày giá trị có thể khác ngày posting

Ngày giá trị là ngày được dùng để xác định hiệu lực tài chính theo quy tắc giao dịch. Ngày posting là ngày bút toán được ghi vào sổ. Nếu tiền được nhận đúng hạn nhưng posting vào sáng hôm sau, ngân hàng cần dùng ngày giá trị/điều khoản tiếp nhận để xác định việc trả đúng hạn.

Ví dụ: tiền được ngân hàng nhận hợp lệ lúc 16:59 ngày 01/04, nhưng batch phân bổ vào khoản vay chạy lúc 02:00 ngày 02/04. Nếu hợp đồng quy định mốc nhận tiền tại ngân hàng thụ hưởng và ngày giá trị là 01/04, khoản tiền được tính đúng hạn; posting muộn không tự tạo quá hạn.

### 4.3. Tiền vào tài khoản chờ phân bổ

Nếu ngân hàng nhận tiền nhưng nội dung chuyển khoản thiếu mã khoản vay, tiền có thể được ghi nhận vào tài khoản chờ phân bổ. Cần phân biệt:

- Tiền đã được nhận và xác định chắc chắn thuộc khách hàng/khoản vay.
- Tiền đã được nhận nhưng chưa đủ thông tin để phân bổ.
- Tiền mới được báo có tạm thời hoặc còn khả năng bị trả lại.

Nếu xác định được người trả, khoản vay và ngày giá trị, việc chậm phân bổ nội bộ phải được xử lý theo quy tắc ngày nhận tiền; không đẩy rủi ro lỗi vận hành sang khách hàng. Nếu chưa xác định được chủ thể hoặc nghĩa vụ, không tự ý gán khoản tiền vào một khoản vay chỉ vì số tiền gần bằng số đến hạn.

### 4.4. Giao dịch bị trả lại sau khi đã báo có

Nếu khoản thanh toán đã được ghi nhận nhưng sau đó bị trả lại hoặc đảo, phải xác định giao dịch ban đầu là tạm thời hay cuối cùng, ngày hiệu lực của reversal và quy tắc khôi phục nghĩa vụ. Nếu tiền không còn thuộc ngân hàng, số đã thanh toán phải được điều chỉnh ngược tương ứng. Không xóa lịch sử lần nhận và lần trả lại; cần lưu cả hai sự kiện để đối soát.

## 5. Xác định phần nghĩa vụ còn thiếu sau phân bổ

### 5.1. Công thức theo từng khoản mục

Với từng cấu phần nghĩa vụ:

\[
OutstandingDue_j = DueAmount_j - ValidAllocatedPayment_j
\]

Trong đó ValidAllocatedPayment là số tiền đã nhận hợp lệ và được phân bổ vào đúng khoản mục theo điều khoản. Số còn thiếu không được âm; khoản trả thừa phải được xử lý theo quy tắc số dư có hoặc trả trước.

Tổng nghĩa vụ còn thiếu tại thời điểm kiểm tra:

\[
TotalOutstandingDue = \sum_j \max(0, OutstandingDue_j)
\]

Một nghĩa vụ được coi là đã thanh toán đủ khi tất cả khoản mục đến hạn trong phạm vi đó đã được thanh toán hoặc điều chỉnh hợp lệ.

### 5.2. Thứ tự phân bổ

Thứ tự phân bổ phụ thuộc hợp đồng, quy định và chính sách sản phẩm. Có thể có thứ tự cho phí, lãi quá hạn, lãi trong hạn, gốc quá hạn và gốc trong hạn; cũng có sản phẩm quy định khác. Không tự dùng thứ tự của thẻ tín dụng cho khoản vay trả góp hoặc ngược lại.

Khi khách hàng thanh toán một khoản tiền, cần lưu:

- Tổng số tiền thực nhận.
- Payment reference và ngày giá trị.
- Số phân bổ vào phí.
- Số phân bổ vào lãi theo từng kỳ.
- Số phân bổ vào gốc theo từng tranche/kỳ.
- Số tiền chưa phân bổ hoặc thừa.
- Số dư nghĩa vụ sau phân bổ.

### 5.3. Trả một phần vẫn có thể phát sinh quá hạn

Nếu khách hàng phải trả 113 triệu và đã trả hợp lệ 110 triệu, 3 triệu còn thiếu vẫn là nghĩa vụ chưa được thanh toán. Phần thiếu có thể là gốc, lãi hoặc phí tùy thứ tự phân bổ. DPD của phần thiếu được xác định từ mốc quá hạn của nghĩa vụ đó, không phải từ ngày khách hàng trả phần lớn tiền.

### 5.4. Trả thừa không tự động xóa khoản quá hạn khác

Nếu khách hàng trả thừa cho một kỳ nhưng còn thiếu nghĩa vụ của khoản vay khác, không tự động bù trừ giữa các khoản vay nếu hợp đồng hoặc chỉ thị không cho phép. Một khoản thanh toán thừa có thể được giữ là số dư có hoặc phân bổ trả trước theo quy tắc; nó không tự xóa nợ quá hạn ở khoản vay khác.

## 6. Tính ngày quá hạn và DPD

### 6.1. Nguyên tắc

DPD (Days Past Due) là số ngày một nghĩa vụ đã quá hạn theo quy tắc xác định ngày đến hạn và ngày bắt đầu quá hạn. Trong nhiều quy trình, ngày sau ngày đến hạn là ngày quá hạn thứ nhất nếu nghĩa vụ chưa được thanh toán; tuy nhiên, quy tắc tính cụ thể phải theo định nghĩa sản phẩm, quy định phân loại nợ và báo cáo áp dụng.

Không tự lấy ngày hiện tại trừ ngày đến hạn nếu ngày đến hạn đã được điều chỉnh do ngày nghỉ hoặc có thỏa thuận mới. Cũng không dùng một DPD duy nhất để thay cho trạng thái riêng của gốc, lãi và khoản phải thu khác nếu quy định yêu cầu theo dõi từng cấu phần.

### 6.2. Công thức minh họa

Theo giả định đếm ngày lịch trong bài:

\[
DPD = \max(0, CurrentDate - EffectiveDueDate)
\]

Trong đó ngày bắt đầu DPD là ngày lịch kế tiếp sau ngày cuối cùng được thanh toán đúng hạn. Nếu khoản thiếu được thanh toán vào ngày đang xét, DPD hiện tại có thể về 0 sau khi posting/ghi nhận hợp lệ, nhưng lịch sử đã từng quá hạn vẫn phải được lưu.

### 6.3. DPD theo từng nghĩa vụ

Một khoản vay có thể có:

- Gốc kỳ 01/04 còn thiếu từ 02/04.
- Lãi kỳ 01/05 còn thiếu từ 02/05.
- Phí phát sinh ngày 10/05 và đến hạn ngày 20/05.

Mỗi nghĩa vụ có ngày đến hạn riêng. Nếu chỉ dùng ngày quá hạn cũ nhất cho toàn bộ số dư, báo cáo có thể làm mất chi tiết từng kỳ. Ngân hàng có thể đồng thời báo DPD lớn nhất/oldest delinquency cho khoản vay theo quy tắc, nhưng phải truy nguyên về từng nghĩa vụ gốc.

### 6.4. Khi thanh toán một phần

Nếu khách hàng trả một phần vào ngày 02/04:

- Phần đã phân bổ được giảm hoặc tất toán.
- Phần còn thiếu tiếp tục có DPD tính từ ngày bắt đầu quá hạn của nghĩa vụ ban đầu, trừ khi quy định có cách tính khác.
- Không đặt lại DPD về 0 chỉ vì có một khoản thanh toán bất kỳ.
- Nếu phần thiếu được thanh toán đủ, trạng thái quá hạn hiện tại được khắc phục; lịch sử DPD vẫn được lưu.

### 6.5. Không nhầm DPD với số ngày chậm của lệnh thanh toán

Khách hàng có thể khởi tạo lệnh trước hạn nhưng tiền đến ngân hàng nhận sau hạn. Số ngày từ lúc tạo lệnh đến khi tiền đến không nhất thiết là DPD; phải căn cứ mốc thanh toán được công nhận theo hợp đồng. Ngược lại, nếu tiền đến đúng hạn nhưng posting muộn, độ trễ posting không nên làm tăng DPD nếu ngân hàng đã nhận tiền hợp lệ.

## 7. Tình huống thực hành: nghĩa vụ 113 triệu và khoản thanh toán một phần

### 7.1. Dữ kiện

Khoản vay LN-450 có kỳ trả ngày 01/04/2027. Theo lịch có hiệu lực và quy tắc giả định:

| Khoản mục đến hạn | Số tiền |
|---|---:|
| Gốc | 100.000.000 VND |
| Lãi | 12.000.000 VND |
| Phí | 1.000.000 VND |
| **Tổng phải trả** | **113.000.000 VND** |

Giả định cho bài tập:

- Hạn thanh toán cuối cùng là 17:00 ngày 01/04/2027, giờ Việt Nam.
- Chỉ tiền đã được ngân hàng thụ hưởng nhận hợp lệ trước hoặc đúng 17:00 mới được tính thanh toán đúng hạn.
- Ngày bắt đầu DPD là ngày lịch kế tiếp sau hạn cuối.
- Thứ tự phân bổ khoản tiền là phí, lãi, rồi gốc.
- Không có miễn giảm, cơ cấu hoặc khoản phải thu khác.

### 7.2. Sự kiện trong ngày đến hạn

| Thời điểm | Sự kiện | Trạng thái |
|---|---|---|
| 01/04 09:00 | Hệ thống tạo nghĩa vụ đến hạn 113 triệu | Đến hạn trong ngày |
| 01/04 16:58 | Khách hàng gửi lệnh thanh toán 110 triệu | Mới khởi tạo |
| 01/04 16:59 | Ngân hàng thụ hưởng nhận tiền hợp lệ 110 triệu | Đã nhận đúng hạn |
| 01/04 17:05 | Hệ thống khoản vay phân bổ tiền | Posting sau giờ cắt nhưng ngày giá trị 01/04 |
| 02/04 08:30 | Hệ thống tính lại số còn thiếu | Còn 3 triệu gốc chưa trả |
| 02/04 10:00 | Khách hàng chuyển thêm 3 triệu bằng giao dịch riêng | Nhận và phân bổ hợp lệ |

### 7.3. Phân bổ khoản 110 triệu

Theo thứ tự giả định:

| Khoản mục | Phải trả | Phân bổ từ 110 triệu | Còn thiếu |
|---|---:|---:|---:|
| Phí | 1.000.000 | 1.000.000 | 0 |
| Lãi | 12.000.000 | 12.000.000 | 0 |
| Gốc | 100.000.000 | 97.000.000 | 3.000.000 |
| **Tổng** | **113.000.000** | **110.000.000** | **3.000.000** |

Đến hết 17:00 ngày 01/04, khoản vay còn thiếu 3 triệu gốc. Theo quy tắc giả định, phần gốc thiếu trở thành quá hạn từ ngày 02/04. Việc hệ thống phân bổ lúc 17:05 không làm thay đổi kết luận vì tiền đã được ngân hàng nhận hợp lệ lúc 16:59 và ngày giá trị là 01/04.

### 7.4. Khoản 3 triệu ngày 02/04

Khoản thanh toán 3 triệu lúc 10:00 ngày 02/04 là giao dịch riêng. Khi tiền được nhận và phân bổ hợp lệ vào phần gốc còn thiếu:

- Gốc đến hạn kỳ 01/04 được thanh toán đủ.
- Dư nợ gốc giảm thêm 3 triệu.
- Trạng thái quá hạn hiện tại của nghĩa vụ này được khắc phục.
- Theo giả định đếm ngày, nghĩa vụ đã có DPD lịch sử 1 ngày.
- Nếu phát sinh lãi quá hạn hoặc phí chậm trả, chỉ tính khi hợp đồng và quy định cho phép, trên đúng cơ sở và thời gian.

Không được xóa lịch sử sự kiện quá hạn chỉ vì khách hàng đã thanh toán vào ngày hôm sau.

### 7.5. Nếu lệnh 110 triệu chỉ được ngân hàng nhận lúc 17:03

Nếu khách hàng khởi tạo lệnh lúc 16:58 nhưng tiền chỉ được ngân hàng thụ hưởng nhận lúc 17:03 và ngày giá trị là 02/04, theo giả định trong bài, toàn bộ nghĩa vụ 113 triệu chưa được thanh toán đúng hạn tại 17:00. Khi tiền 110 triệu đến ngày 02/04, ngân hàng phân bổ theo thứ tự; còn thiếu 3 triệu và các phần đã thanh toán có ngày giá trị sau hạn. Việc xác định DPD và khoản mục còn quá hạn phải dựa trên lịch sử phân bổ và quy định, không dựa vào giờ khách hàng nhấn nút gửi.

Nếu kênh thanh toán có quy tắc ngày giá trị khác và xác nhận tiền được coi là nhận ngày 01/04, phải áp dụng đúng quy tắc đó. Ví dụ 17:03 không tự quyết định kết quả nếu hợp đồng/kênh có quy định khác.

## 8. Cơ cấu lại nợ và thay đổi thời điểm đến hạn

### 8.1. Cơ cấu phải có hiệu lực rõ ràng

Khi khoản vay được cơ cấu, cần xác định:

- Quyết định/phụ lục nào có hiệu lực.
- Ngày hiệu lực và ngày áp dụng lịch mới.
- Gốc, lãi, phí nào đã đến hạn trước cơ cấu.
- Phần nào được gia hạn, điều chỉnh hoặc miễn giảm.
- Lãi suất và lịch trả mới.
- Cách xử lý số ngày quá hạn đã phát sinh trước ngày cơ cấu.
- Cách báo cáo lịch sử quá hạn và trạng thái hiện tại.

Không tự động xóa DPD đã phát sinh trước ngày cơ cấu. Nếu quyết định có hiệu lực hồi tố hoặc điều chỉnh một nghĩa vụ đã đến hạn, phải có căn cứ rõ và lưu lịch cũ, lịch mới, ngày hiệu lực, số tiền điều chỉnh.

### 8.2. Cơ cấu trước ngày đến hạn

Nếu lịch mới được phê duyệt và có hiệu lực trước ngày đến hạn cũ, nghĩa vụ kỳ đó được xác định theo lịch mới trong phạm vi quyết định. Lịch cũ vẫn được lưu nhưng không dùng để đánh dấu quá hạn cho nghĩa vụ đã được thay thế hợp lệ.

### 8.3. Cơ cấu sau khi đã quá hạn

Nếu khách hàng đã quá hạn trước khi quyết định cơ cấu có hiệu lực, trạng thái quá hạn đã phát sinh phải được giữ trong lịch sử. Lịch mới có thể thay đổi ngày phải trả trong tương lai hoặc xử lý khoản quá hạn theo quyết định, nhưng không được tự xóa dấu vết quá hạn cũ.

### 8.4. Gia hạn không đồng nghĩa miễn lãi

Gia hạn ngày trả gốc có thể làm thay đổi thời điểm đến hạn gốc; lãi vẫn có thể tiếp tục phát sinh theo hợp đồng hoặc thỏa thuận mới. Miễn lãi, giảm lãi, hoãn thu lãi và vốn hóa lãi là các nghiệp vụ khác nhau. Cần có căn cứ và cách hạch toán riêng.

### 8.5. Thỏa thuận thanh toán không chính thức

Lời hứa trả nợ, email trao đổi hoặc ghi chú của nhân viên không tự thay đổi ngày đến hạn nếu chưa có phê duyệt/văn bản có hiệu lực theo quy trình. Không dừng DPD chỉ vì khách hàng hẹn ngày khác.

## 9. Bút toán và biến động số dư

Tên tài khoản dưới đây mang tính mô tả; sơ đồ tài khoản thực tế phụ thuộc quy định kế toán và hệ thống ngân hàng.

### 9.1. Ghi nhận nghĩa vụ đến hạn

Việc đến hạn có thể là chuyển trạng thái trong sổ khoản vay hoặc tái phân loại khoản phải thu theo quy định; không nhất thiết tạo dòng tiền. Ví dụ theo dõi:

| Thành phần | Số phải thu đến hạn |
|---|---:|
| Gốc | 100.000.000 |
| Lãi | 12.000.000 |
| Phí | 1.000.000 |

Số phải thu được liên kết với kỳ trả nợ, ngày đến hạn và mã khoản vay.

### 9.2. Nhận và phân bổ 110 triệu đúng hạn

Khi ngân hàng nhận 110 triệu và phân bổ phí 1 triệu, lãi 12 triệu, gốc 97 triệu:

| Nợ | Có | Số tiền |
|---|---|---:|
| Tiền gửi/tiền nhận thanh toán | | 110.000.000 |
| | Phí phải thu/doanh thu phí theo trạng thái | 1.000.000 |
| | Lãi phải thu/thu nhập lãi theo trạng thái | 12.000.000 |
| | Cho vay khách hàng – dư nợ gốc | 97.000.000 |

Sau posting, khoản phải thu kỳ đó còn 3 triệu gốc. Dư nợ gốc giảm đúng 97 triệu, không giảm đủ 100 triệu.

### 9.3. Chuyển phần còn thiếu sang quá hạn

Khi qua mốc thanh toán mà 3 triệu gốc chưa được thanh toán, ngân hàng cập nhật trạng thái phần gốc còn thiếu sang quá hạn theo quy định. Tùy hệ thống kế toán, có thể có bút toán tái phân loại giữa tài khoản cho vay trong hạn và quá hạn; đây là thay đổi phân loại, không phải thu tiền và không làm giảm tổng dư nợ gốc.

### 9.4. Nhận 3 triệu còn thiếu ngày hôm sau

Khi nhận 3 triệu và phân bổ vào gốc quá hạn:

| Nợ | Có | Số tiền |
|---|---|---:|
| Tiền gửi/tiền nhận thanh toán | Cho vay khách hàng – dư nợ gốc quá hạn | 3.000.000 |

Nếu trước đó ngân hàng đã tái phân loại gốc quá hạn, bút toán thu làm giảm dư nợ quá hạn. Nếu hệ thống chỉ theo dõi trạng thái trong sổ phụ, cập nhật số dư và trạng thái tương ứng. Không vừa ghi thu 3 triệu vào gốc trong hạn, vừa ghi giảm gốc quá hạn cho cùng khoản tiền.

### 9.5. Giao dịch chờ phân bổ

Nếu ngân hàng đã nhận tiền nhưng chưa xác định khoản vay, có thể ghi nhận vào tài khoản chờ phân bổ theo chính sách:

| Nợ | Có | Số tiền |
|---|---|---:|
| Tiền gửi/tiền nhận thanh toán | Tiền nhận chờ phân bổ | Số tiền thực nhận |

Khi xác định đúng khoản vay và nghĩa vụ, chuyển từ tài khoản chờ sang các khoản phải thu tương ứng. Việc phân bổ muộn phải dùng ngày giá trị và quy tắc nhận tiền để đánh giá đúng hạn; không tự coi ngày chuyển khỏi tài khoản chờ là ngày khách hàng mới trả.

### 9.6. Đảo giao dịch

Nếu khoản thanh toán bị trả lại sau khi đã ghi nhận, ngân hàng đảo đúng các cấu phần đã phân bổ, khôi phục khoản phải thu/gốc còn nợ và cập nhật trạng thái quá hạn theo ngày hiệu lực. Không đảo toàn bộ khoản vay nếu chỉ một phần giao dịch bị trả lại.

## 10. Phân biệt retry cùng khoản thanh toán với hai khoản thanh toán hợp lệ

### 10.1. Retry cùng một lệnh

Khách hàng thanh toán 110 triệu bằng reference PAY-4501. Ngân hàng đã nhận tiền, phân bổ và ghi sổ; phản hồi về ứng dụng bị timeout nên kênh gửi lại cùng PAY-4501.

Kết quả đúng:

- Tra cứu PAY-4501, mã giao dịch thanh toán và bút toán gốc.
- Trả lại trạng thái đã nhận/phân bổ của giao dịch ban đầu.
- Không ghi Có tiền nhận thêm 110 triệu.
- Không phân bổ giảm nghĩa vụ thêm 110 triệu.
- Không tạo biên nhận hoặc giao dịch thu thứ hai.
- Không thay đổi DPD thêm lần nữa.

### 10.2. Hai khoản thanh toán hợp lệ từ cùng một tài khoản

Khách hàng dùng cùng tài khoản thanh toán để thực hiện:

- PAY-4501: 110 triệu, reference riêng, dòng tiền đã được ghi nợ và ngân hàng thụ hưởng nhận hợp lệ.
- PAY-4502: 3 triệu, reference khác, dòng tiền riêng và được ngân hàng nhận hợp lệ ngày hôm sau.

Đây là hai khoản thanh toán độc lập nếu mỗi khoản có một dòng tiền thực tế, mã giao dịch riêng và không phải bản gửi lại của cùng lệnh. Ngân hàng phải ghi nhận cả hai. PAY-4501 thanh toán phần lớn nghĩa vụ; PAY-4502 thanh toán 3 triệu gốc còn thiếu. Không gộp PAY-4502 thành retry PAY-4501 chỉ vì cùng tài khoản nguồn và cùng khoản vay.

Nếu hai khoản độc lập cùng được nhận trước hạn và khoản thứ hai vượt số phải trả, phần thừa phải được xử lý theo chỉ thị và hợp đồng: trả trước gốc, giữ số dư có hoặc hoàn lại. Không đánh dấu cùng một khoản mục đã được thanh toán hai lần.

### 10.3. Bảng phân biệt

| Dấu hiệu | Retry cùng lệnh | Hai khoản thanh toán độc lập |
|---|---|---|
| Payment reference | Cùng reference gốc hoặc có liên kết retry | Reference khác nhau |
| Mã giao dịch ngân hàng | Một giao dịch gốc, có thể nhiều lần truyền thông điệp | Hai mã giao dịch/dòng tiền riêng |
| Tài khoản nguồn | Có thể giống nhau | Có thể giống nhau |
| Số tiền | Thường giống nhau nhưng không phải dấu hiệu quyết định duy nhất | Có thể bằng hoặc khác nhau |
| Dòng tiền thực tế | Một lần ghi nợ/nhận tiền | Hai lần ghi nợ/nhận tiền |
| Phân bổ khoản vay | Một lần | Mỗi khoản một lần |
| DPD | Không thay đổi lần hai do retry | Giảm phần nghĩa vụ còn thiếu khi khoản thứ hai được phân bổ |
| Đối soát | Một posting gốc, nhiều lần gửi | Hai posting và hai chứng từ |

Không deduplicate chỉ theo tài khoản nguồn, số tiền và thời điểm gần nhau. Hai lệnh độc lập có thể cùng tài khoản, cùng số tiền và được gửi liên tiếp; cần đối chiếu reference, mã giao dịch thanh toán và dòng tiền.

## 11. Ngoại lệ và cách xử lý

| Tình huống | Kiểm tra nghiệp vụ | Kết quả mong đợi |
|---|---|---|
| Ngày đến hạn rơi vào ngày nghỉ | Kiểm tra điều khoản và lịch ngày làm việc | Xác định ngày thanh toán hiệu lực theo quy tắc; không tự đánh dấu quá hạn theo ngày lịch gốc. |
| Ngày đến hạn ngày 31 không tồn tại | Kiểm tra quy tắc ngày cuối tháng | Dùng ngày thay thế theo hợp đồng. |
| Không quy định giờ cắt | Kiểm tra điều khoản và quy tắc tiếp nhận đã công bố | Không tự đặt giờ cắt; dùng mốc hợp lệ được xác định. |
| Khách hàng gửi lệnh trước hạn, tiền đến sau hạn | Kiểm tra trạng thái settlement và ngày giá trị | Xác định theo mốc nhận tiền của kênh/hợp đồng, không theo thời gian nhấn nút. |
| Tiền nhận đúng hạn, posting ngày sau | Đối chiếu ngày giá trị và bằng chứng ngân hàng nhận | Không ghi quá hạn do chậm posting nội bộ nếu tiền đã nhận hợp lệ. |
| Tiền vào tài khoản chờ phân bổ | Xác minh khách hàng, khoản vay và ngày giá trị | Chờ phân bổ; không tự gán vào khoản vay chưa xác định. |
| Thanh toán một phần | Đối chiếu thứ tự phân bổ | Phần đã phân bổ được thanh toán; phần còn thiếu vẫn theo dõi và có thể quá hạn. |
| Thanh toán thừa | Kiểm tra nghĩa vụ và chỉ thị | Xử lý số dư có/hoàn trả/trả trước theo hợp đồng. |
| Giao dịch bị trả lại sau báo Có | Kiểm tra finality, reversal và ngày hiệu lực | Đảo phần đã ghi nhận và khôi phục nghĩa vụ đúng một lần. |
| Cơ cấu có hiệu lực trước ngày đến hạn | Kiểm tra lịch mới và phạm vi thay thế | Dùng lịch mới cho nghĩa vụ được điều chỉnh hợp lệ. |
| Cơ cấu có hiệu lực sau khi đã quá hạn | Kiểm tra quyết định và điều khoản hồi tố | Giữ lịch sử quá hạn; chỉ điều chỉnh phần được quyết định rõ. |
| Khách hàng hứa trả vào ngày khác | Kiểm tra văn bản sửa đổi/phê duyệt | Không thay ngày đến hạn nếu chưa có hiệu lực. |
| Miễn giảm một phần phí/lãi | Kiểm tra quyết định và ngày hiệu lực | Giảm đúng khoản mục; không tự xóa gốc hoặc khoản khác. |
| Hai khoản vay cùng một khách hàng | Đối chiếu mã khoản vay và chỉ thị phân bổ | Không dùng tiền của khoản vay này trả khoản vay khác nếu không có căn cứ. |
| Hai giao dịch độc lập cùng tài khoản nguồn | Kiểm tra hai reference và hai dòng tiền | Ghi nhận cả hai nếu hợp lệ; xử lý phần thừa theo quy tắc. |
| Cùng payment reference được gửi lại | Tra cứu giao dịch gốc và posting | Một lần nhận tiền, một lần phân bổ. |
| Giao dịch trả nợ chưa rõ kết quả cuối ngày | Tra cứu payment rail, sao kê và sổ khoản vay | Giữ trạng thái chờ, có người xử lý và hạn tra soát. |
| Hệ thống lịch và sổ khoản vay lệch | Đối chiếu lịch có hiệu lực, ngày giá trị và bút toán | Sửa theo giao dịch gốc; không tự thay ngày đến hạn. |
| Ngày giá trị bị cập nhật sau tra soát | Kiểm tra bằng chứng và quyền phê duyệt điều chỉnh | Tính lại trạng thái đúng ngày hiệu lực, lưu lịch sử trước/sau. |
| Khoản thu bị đảo sau khi đã khắc phục quá hạn | Đối chiếu số tiền bị trả và ngày hiệu lực | Khôi phục phần nghĩa vụ tương ứng; tính lại DPD theo quy tắc. |

## 12. Tải cao, độ trễ và tính đúng của trạng thái quá hạn

Khi hàng nghìn khoản vay đến hạn cùng ngày, nhiều kênh thanh toán gửi thông báo đồng thời và batch phân bổ chạy sau giờ cắt, ngân hàng phải giữ đúng trạng thái nghĩa vụ tại thời điểm xác định. Tốc độ cập nhật quan trọng, nhưng không được làm sai số tiền đã trả, ngày giá trị hoặc DPD.

### 12.1. Độ trễ cần theo dõi

- P95/P99 từ khi ngân hàng nhận tiền đến khi khoản vay được cập nhật số đã thanh toán.
- P95/P99 từ khi qua giờ cắt đến khi xác định danh sách nghĩa vụ còn thiếu.
- Thời gian đối chiếu payment reference với sao kê/clearing.
- Tuổi tồn đọng khoản tiền đã nhận nhưng chưa phân bổ.
- Thời gian xử lý giao dịch trả lại/đảo.
- Thời gian cập nhật DPD sau khi thu đủ phần còn thiếu.
- Tỷ lệ giao dịch retry, posting trùng, khoản vay bị đánh dấu quá hạn sai do chậm đồng bộ.

SLA cần tách thời gian xử lý nội bộ khỏi thời gian chờ ngân hàng gửi, clearing, đối tác thanh toán hoặc khách hàng bổ sung mã tham chiếu.

### 12.2. Tính đúng khi nhiều khoản thanh toán cùng đến

- Mỗi payment reference chỉ tạo một dòng tiền và một lần phân bổ.
- Hai reference độc lập có hai dòng tiền riêng được ghi nhận cả hai.
- Không deduplicate chỉ theo tài khoản nguồn, số tiền hoặc thời gian gần nhau.
- Tổng tiền phân bổ không vượt tổng tiền thực nhận.
- Một khoản mục đến hạn không được giảm dưới 0; phần thừa xử lý riêng.
- Gốc, lãi và phí phải giảm đúng cấu phần.
- DPD tính theo ngày đến hạn có hiệu lực và mốc thanh toán được công nhận.
- Khoản đã nhận đúng hạn không bị đánh dấu quá hạn chỉ do posting muộn.
- Khoản bị trả lại phải khôi phục nghĩa vụ theo đúng phần bị đảo.
- Cơ cấu chỉ thay đổi nghĩa vụ từ ngày hiệu lực và phạm vi được phê duyệt.

### 12.3. Giao dịch chưa rõ kết quả

Nếu tài khoản khách hàng đã bị trừ nhưng ngân hàng thụ hưởng chưa xác nhận, tra cứu mã giao dịch, trạng thái clearing và tài khoản nhận. Không yêu cầu khách hàng gửi lại bằng mã mới trước khi xác định giao dịch đầu tiên thành công hay thất bại.

Nếu tiền đã vào ngân hàng nhưng chưa gắn được khoản vay, ghi nhận chờ phân bổ và tra cứu theo tên người trả, số tiền, ngày giá trị, nội dung chuyển và mã giao dịch. Nếu đủ căn cứ tiền thuộc nghĩa vụ đến hạn, áp dụng quy tắc ngày nhận tiền; không để lỗi mapping nội bộ tự tạo DPD sai.

Nếu khoản thanh toán đã được phân bổ nhưng phản hồi kênh số mất, truy vấn trạng thái gốc và trả lại kết quả; không tạo lần phân bổ mới. Nếu hai khoản độc lập cùng đến, kiểm tra hai dòng tiền và cập nhật lần lượt trên số nghĩa vụ còn lại sau mỗi lần phân bổ.

## 13. Đối soát cuối ngày

### 13.1. Đối soát nghĩa vụ đến hạn

Đối chiếu:

1. Lịch trả nợ có hiệu lực tại ngày kiểm tra.
2. Ngày đến hạn, ngày nghỉ được điều chỉnh và giờ cắt.
3. Gốc, lãi, phí và khoản khác phải trả theo từng kỳ.
4. Các quyết định cơ cấu, gia hạn, miễn giảm hoặc điều chỉnh có hiệu lực.
5. Số tiền đã nhận và ngày giá trị.
6. Số tiền đã phân bổ vào từng khoản mục.
7. Phần còn thiếu và ngày bắt đầu quá hạn.
8. DPD hiện tại và lịch sử quá hạn.

### 13.2. Đối soát dòng tiền và sổ khoản vay

Đối chiếu mã thanh toán, tài khoản nguồn/nhận, số tiền, ngày giờ, ngày giá trị, trạng thái clearing, posting và reversal. Mỗi dòng tiền phải được phân bổ đúng một lần; tổng phân bổ phải bằng hoặc nhỏ hơn số tiền nhận hợp lệ. Phần chưa phân bổ phải có trạng thái và người xử lý.

### 13.3. Đối soát với sổ cái

Đối chiếu tiền nhận, tài khoản chờ phân bổ, gốc trong hạn/quá hạn, lãi phải thu, phí và các khoản điều chỉnh. Nếu hệ thống tái phân loại gốc từ trong hạn sang quá hạn, tổng dư nợ gốc không thay đổi chỉ vì tái phân loại. Khi thu gốc quá hạn, số dư quá hạn giảm theo tiền thực phân bổ.

### 13.4. Các sai lệch cần phát hiện

- Dùng ngày lịch gốc dù ngày đến hạn đã được chuyển do ngày nghỉ.
- Đánh dấu quá hạn theo ngày posting dù tiền đã nhận hợp lệ đúng hạn.
- Đánh dấu đã trả theo lệnh initiated dù tiền chưa đến ngân hàng thụ hưởng.
- Khoản tiền chờ phân bổ bị gán nhầm vào khoản vay.
- Thanh toán một phần nhưng hệ thống đánh dấu toàn kỳ đã tất toán.
- Thu lãi bị ghi giảm gốc hoặc thu gốc bị ghi vào lãi.
- Retry cùng reference tạo hai lần giảm nghĩa vụ.
- Hai khoản thanh toán độc lập bị gộp thành một và bỏ mất một dòng tiền.
- Khoản thanh toán bị trả lại nhưng trạng thái quá hạn không được khôi phục.
- Cơ cấu mới xóa lịch sử DPD trước ngày hiệu lực.
- DPD bị đặt lại về 0 khi chỉ thanh toán một phần.
- Số tiền đến hạn trong lịch khác số đã ghi nhận ở sổ khoản vay.

Mỗi sai lệch cần có mã khoản vay, kỳ đến hạn, cấu phần nghĩa vụ, payment reference, số tiền, ngày giá trị, trạng thái, bút toán và người xử lý. Không sửa DPD thủ công nếu chưa xác định nguyên nhân và căn cứ điều chỉnh.

## 14. Tiêu chí nghiệm thu nghiệp vụ

Các tiêu chí sau dùng để kiểm tra thời điểm xác định nghĩa vụ chưa được thanh toán đúng hạn. Giờ cắt, ngày nghỉ, ngày giá trị, thứ tự phân bổ và DPD phải được cấu hình theo hợp đồng và quy định áp dụng.

| Mã | Điều kiện kiểm tra | Kết quả mong đợi |
|---|---|---|
| DL-01 | Nghĩa vụ đến hạn 01/04, được thanh toán đến hết ngày | Chưa đánh dấu quá hạn trước khi hết thời hạn thanh toán. |
| DL-02 | Hợp đồng quy định giờ cắt 17:00 | Áp dụng đúng mốc 17:00 và múi giờ nghiệp vụ. |
| DL-03 | Không có giờ cắt trong hợp đồng | Không tự đặt giờ cắt tùy ý; dùng quy tắc tiếp nhận hợp lệ đã xác định. |
| DL-04 | Ngày đến hạn rơi vào ngày nghỉ, hợp đồng chuyển sang ngày làm việc kế tiếp | Dùng ngày đã điều chỉnh làm ngày thanh toán hiệu lực. |
| DL-05 | Ngày đến hạn ngày 31 không tồn tại trong tháng | Áp dụng đúng quy tắc ngày cuối tháng/điều khoản thay thế. |
| DL-06 | Khách hàng khởi tạo lệnh trước hạn nhưng tiền đến sau hạn | Xác định theo mốc nhận tiền/ngày giá trị được công nhận, không theo giờ nhấn nút. |
| DL-07 | Tiền nhận đúng hạn, posting khoản vay ngày sau | Không đánh dấu quá hạn do chậm posting nội bộ nếu ngày giá trị hợp lệ đúng hạn. |
| DL-08 | Lệnh thanh toán mới initiated, chưa có xác nhận nhận tiền | Chưa ghi nhận nghĩa vụ đã thanh toán. |
| DL-09 | Tiền đã nhận nhưng chưa rõ khoản vay | Theo dõi chờ phân bổ; không tự gán khoản vay. |
| DL-10 | Nghĩa vụ 113 triệu, nhận 110 triệu, phân bổ phí1m+lãi12m+gốc97m | Còn thiếu 3 triệu gốc. |
| DL-11 | Hạn cuối 17:00 ngày 01/04, còn thiếu 3 triệu sau cut-off | Theo quy tắc giả định, phần thiếu quá hạn từ 02/04. |
| DL-12 | Phần thiếu 3 triệu được nhận và phân bổ ngày 02/04 | Nghĩa vụ hiện tại được khắc phục; lịch sử DPD 1 ngày vẫn lưu theo giả định. |
| DL-13 | Khoản thanh toán 110 triệu chỉ đến lúc 17:03, ngày giá trị 02/04 | Theo giả định, không được tính thanh toán đúng hạn tại cut-off 17:00 ngày 01/04. |
| DL-14 | Một kỳ có gốc, lãi và phí | Theo dõi số phải trả/đã trả/còn thiếu riêng từng cấu phần. |
| DL-15 | Thanh toán một phần | Chỉ giảm nghĩa vụ theo số đã phân bổ; phần còn lại tiếp tục theo dõi quá hạn khi qua mốc. |
| DL-16 | Trả thừa một kỳ | Xử lý số dư có/trả trước theo hợp đồng; không tự bù khoản vay khác. |
| DL-17 | Cơ cấu có hiệu lực trước ngày đến hạn | Dùng lịch mới cho nghĩa vụ được thay thế hợp lệ. |
| DL-18 | Cơ cấu có hiệu lực sau khi đã quá hạn | Giữ lịch sử quá hạn; chỉ điều chỉnh theo phạm vi và ngày hiệu lực được duyệt. |
| DL-19 | Khách hàng chỉ hứa trả vào ngày sau | Không thay đổi ngày đến hạn/DPD khi chưa có sửa đổi có hiệu lực. |
| DL-20 | Miễn giảm 2 triệu phí/lãi được phê duyệt | Giảm đúng khoản mục và ngày hiệu lực; không thay đổi cấu phần khác. |
| DL-21 | Payment reference PAY-4501 được gửi lại sau timeout | Không tạo dòng tiền hoặc phân bổ lần hai. |
| DL-22 | PAY-4501 110 triệu và PAY-4502 3 triệu là hai dòng tiền riêng từ cùng tài khoản | Ghi nhận cả hai; khoản thứ hai thanh toán phần thiếu nếu được phân bổ hợp lệ. |
| DL-23 | Hai khoản thanh toán cùng số tiền và cùng tài khoản nhưng reference riêng | Không deduplicate chỉ theo tài khoản/số tiền/thời gian; xác minh hai dòng tiền. |
| DL-24 | Khoản thanh toán bị trả lại sau khi đã ghi nhận | Đảo đúng phần đã phân bổ và khôi phục nghĩa vụ tương ứng. |
| DL-25 | Gốc quá hạn được tái phân loại | Tổng dư nợ gốc không thay đổi do tái phân loại. |
| DL-26 | Thu 3 triệu gốc quá hạn | Giảm gốc quá hạn 3 triệu; không ghi giảm thêm gốc trong hạn cho cùng giao dịch. |
| DL-27 | Hai khoản vay cùng khách hàng | Phân bổ đúng mã khoản vay; không tự bù trừ giữa hai khoản. |
| DL-28 | Hàng loạt khoản thanh toán tới gần giờ cắt | Trạng thái nghĩa vụ tính theo ngày giá trị và mốc nhận; không phụ thuộc thứ tự batch cập nhật màn hình. |
| DL-29 | Cuối ngày có payment chưa rõ kết quả | Có reference, trạng thái clearing, số tiền, ngày giá trị, người tra soát và hạn xử lý. |
| DL-30 | Sổ khoản vay, sổ cái và báo cáo DPD lệch nhau | Có sai lệch theo khoản vay/kỳ/khoản mục, bút toán và người xử lý; không sửa DPD thiếu căn cứ. |

## 15. Checklist xác định quá hạn tại thời điểm chốt

Trước khi kết luận một nghĩa vụ chưa được thanh toán đúng hạn, cần xác nhận:

- [ ] Đúng khoản vay, hợp đồng và phiên bản lịch trả nợ có hiệu lực.
- [ ] Đúng cấu phần nghĩa vụ: gốc, lãi, phí hoặc khoản khác.
- [ ] Đúng ngày đến hạn và quy tắc ngày nghỉ/ngày cuối tháng.
- [ ] Đúng giờ cắt và múi giờ nếu hợp đồng/kênh quy định.
- [ ] Đã kiểm tra trạng thái tiền thực nhận, clearing và ngày giá trị.
- [ ] Đã phân biệt ngày nhận tiền với ngày posting nội bộ.
- [ ] Đã phân bổ tiền theo đúng thứ tự và đúng kỳ/tranche.
- [ ] Đã xác định số tiền còn thiếu theo từng cấu phần.
- [ ] Đã áp dụng đúng ngày bắt đầu DPD và quy tắc đếm ngày.
- [ ] Đã kiểm tra quyết định cơ cấu/gia hạn/miễn giảm có hiệu lực.
- [ ] Đã kiểm tra giao dịch bị trả lại/đảo và các lần retry.
- [ ] Đã lưu lịch sử trạng thái trước/sau, mã giao dịch và chứng từ.
- [ ] Đã đối chiếu sổ khoản vay, sổ cái, dòng tiền và báo cáo quá hạn.
- [ ] Giao dịch chưa rõ kết quả có trạng thái chờ, người phụ trách và hạn tra soát.

Thời điểm xác định quá hạn phải dựa trên nghĩa vụ có hiệu lực, mốc thanh toán được hợp đồng công nhận và số tiền thực sự đã được phân bổ. Lệnh thanh toán chưa hoàn tất không tự xóa nghĩa vụ; posting chậm sau khi tiền đã được nhận đúng hạn cũng không tự tạo quá hạn. Khi chỉ trả một phần, phần thiếu vẫn phải theo dõi theo cấu phần và ngày đến hạn ban đầu. Retry cùng reference chỉ là lần gửi lại một giao dịch; hai khoản thanh toán độc lập từ cùng tài khoản phải được ghi nhận riêng theo hai dòng tiền và hai tham chiếu hợp lệ.
