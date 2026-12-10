# Mutant tương đương và khó khăn khi diễn giải kết quả

Trong **VALIDATION_TESTING_TEST_DESIGN**, kiểm thử đột biến (mutation testing) đánh giá khả năng phát hiện lỗi của bộ test bằng cách tạo các biến thể nhỏ trong mã nguồn rồi chạy test để xem biến thể nào bị phát hiện. Một số mutant làm thay đổi hành vi và cần được test bắt; một số mutant không thể tạo ra khác biệt quan sát được trong miền đầu vào hợp lệ. Nhóm thứ hai được gọi là **mutant tương đương** (equivalent mutant).

Mutant tương đương tạo ra một khó khăn quan trọng khi diễn giải kết quả: test suite có thể không phân biệt được mutant với chương trình gốc dù test đã đủ cho hành vi đang được đặc tả. Nếu tính mọi mutant sống sót là bằng chứng test yếu, mutation score sẽ đánh giá sai chất lượng bộ test. Ngược lại, gắn nhãn tương đương quá dễ dãi có thể che giấu một test còn thiếu.

Sau bài học, người học có thể:

- Giải thích mutant tương đương và phân biệt nó với mutant chưa bị test phát hiện.
- Xác định tính tương đương trong phạm vi miền đầu vào, tiền điều kiện và hành vi quan sát được.
- Nhận diện các nguyên nhân khiến mutant tương đương xuất hiện.
- Phân tích vì sao việc chứng minh tương đương thường khó.
- Diễn giải trạng thái killed, survived, equivalent và invalid một cách chính xác.
- Tính mutation score với mẫu số được xác định rõ.
- Triage mutant sống sót và ghi bằng chứng khi loại mutant tương đương.
- Dùng mutation testing để cải thiện test suite mà không coi mutation score là thước đo duy nhất.

## 1. Mutant và mutation testing

Mutant là một phiên bản mã nguồn được tạo bằng cách thay đổi nhỏ một phần chương trình, thường thông qua một mutation operator. Ví dụ, công cụ có thể:

- Đổi toán tử lớn hơn thành lớn hơn hoặc bằng.
- Đổi AND thành OR.
- Đảo điều kiện Boolean.
- Thay một hằng số bằng giá trị lân cận.
- Xóa một lời gọi hàm hoặc một câu lệnh.
- Thay giá trị trả về.

Mục đích là mô phỏng các lỗi lập trình có thể xảy ra. Bộ test được chạy trên chương trình gốc và từng mutant. Nếu test phát hiện sự khác biệt bằng cách thất bại, mutant được gọi là **killed**. Nếu tất cả test vẫn pass, mutant được gọi là **survived** hoặc chưa bị giết.

### Ví dụ mutation đơn giản

Chương trình gốc:

~~~text
function canEnter(age):
    return age >= 18
~~~

Mutant:

~~~text
function canEnter(age):
    return age > 18
~~~

Hai phiên bản khác nhau tại tuổi 18. Test với age = 18 phải phân biệt được chúng:

| Đầu vào | Chương trình gốc | Mutant | Kết quả test |
|---:|---|---|---|
| 17 | false | false | Không phân biệt |
| 18 | true | false | Giết mutant |
| 19 | true | true | Không phân biệt |

Test chỉ dùng 17 và 19 sẽ không phát hiện thay đổi ở biên. Mutant sống sót cho thấy bộ test thiếu trường hợp có khả năng phân biệt.

### Mutation testing đánh giá điều gì?

Mutation testing kiểm tra xem bộ test có phát hiện một số thay đổi mã có chủ đích hay không. Nó giúp tìm:

- Nhánh hoặc điều kiện chưa được kiểm tra hiệu quả.
- Assertion quá yếu.
- Expected result không đủ chính xác.
- Test chạy qua mã nhưng không quan sát kết quả quan trọng.
- Các trường hợp biên hoặc điều kiện phủ định bị bỏ sót.

Mutation testing không chứng minh chương trình không còn lỗi. Mutant chỉ đại diện cho các thay đổi do mutation operator tạo ra; chúng không bao phủ mọi loại lỗi có thể có.

## 2. Mutant tương đương là gì?

Mutant tương đương là mutant có hành vi quan sát được giống chương trình gốc với mọi đầu vào thuộc miền được xét và theo các quan sát đã xác định. Nói cách khác, không có test hợp lệ nào trong phạm vi đó có thể phân biệt hai phiên bản.

Có thể diễn đạt:

\[
\forall x \in D,\quad Observe(P,x)=Observe(M,x)
\]

Trong đó:

- P là chương trình gốc.
- M là mutant.
- D là miền đầu vào và trạng thái được quy định.
- Observe là hành vi có ý nghĩa đối với hợp đồng, chẳng hạn đầu ra, trạng thái dữ liệu hoặc tác động quan sát được.

Tính tương đương luôn gắn với **miền áp dụng và cách quan sát**. Hai đoạn mã có thể tương đương với dữ liệu hợp lệ của API nhưng không tương đương nếu xét cả đầu vào sai định dạng. Chúng cũng có thể tương đương về giá trị trả về nhưng khác về log, thời gian, tác động phụ hoặc trạng thái lưu trữ nếu những yếu tố đó thuộc hợp đồng cần kiểm tra.

### Ví dụ: hai biểu thức tương đương trên miền số nguyên

Giả sử quantity được xác thực là số nguyên và thuộc khoảng từ 1 đến 100:

~~~text
Precondition:
    quantity is integer
    1 <= quantity <= 100

Original:
    quantity <= 100

Mutant:
    quantity < 101
~~~

Trên miền số nguyên đã xác định, hai biểu thức luôn có cùng kết quả. Không có đầu vào hợp lệ nào làm chúng khác nhau. Mutant là tương đương trong miền này.

Nếu quantity có thể là số thập phân, miền hợp lệ có thể bao gồm 100.5 hoặc 100.9 tùy quy tắc; khi đó hai biểu thức không còn tương đương trên miền mở rộng. Vì vậy, không thể kết luận chỉ bằng cách nhìn hai toán tử mà bỏ qua kiểu và miền dữ liệu.

### Ví dụ: biểu thức logic dư thừa

Trong logic Boolean hai giá trị:

~~~text
Original:
    allowed = accountActive AND (hasPermission OR NOT hasPermission)

Mutant:
    allowed = accountActive
~~~

Vì B OR NOT B luôn đúng trong logic Boolean hai giá trị, hai biểu thức có cùng kết quả. Tuy nhiên, nếu điều kiện hasPermission có thể là UNKNOWN hoặc null và ngôn ngữ dùng logic ba giá trị, cần đánh giá lại tính tương đương theo ngữ nghĩa thực tế.

### Ví dụ: thay đổi không thể đạt tới

Nếu một nhánh không thể được thực thi trong miền trạng thái hợp lệ, thay đổi bên trong nhánh đó có thể không tạo khác biệt quan sát được:

~~~text
if false:
    result = originalValue
~~~

Thay originalValue bằng một hằng số khác không làm thay đổi kết quả nếu điều kiện thực sự luôn false và không có tác động phụ khác. Đây là dấu hiệu nhánh không thể đạt tới trong phạm vi xét. Trước khi gọi mutant tương đương, cần xác minh điều kiện không thể đúng theo hợp đồng và dữ liệu thực tế.

## 3. Mutant tương đương khác mutant sống sót

Hai khái niệm này không giống nhau:

- **Survived:** các test hiện có đều pass trên mutant. Chưa biết mutant có tương đương hay không.
- **Equivalent:** đã có đủ căn cứ cho thấy mutant không thể tạo khác biệt quan sát được trong miền và phạm vi xác định.

Một mutant sống sót có thể tương đương, nhưng cũng có thể cho thấy bộ test chưa có đầu vào hoặc assertion đủ mạnh.

| Trạng thái | Ý nghĩa | Hành động |
|---|---|---|
| Killed | Có test làm lộ khác biệt | Xem test nào phát hiện và xác minh lỗi logic mà mutant mô phỏng |
| Survived | Không test nào làm mutant thất bại | Triage để tìm test thiếu hoặc đánh giá tương đương |
| Equivalent | Có bằng chứng về cùng hành vi trong miền xét | Ghi lý do và loại khỏi mẫu số theo chính sách |
| Invalid | Mutant không hợp lệ để đánh giá, ví dụ không biên dịch hoặc không tạo được mục tiêu chạy | Ghi riêng và xử lý theo quy tắc công cụ |
| Timeout / Infrastructure error | Không xác định được kết quả vì giới hạn hoặc môi trường | Chạy lại và phân loại; không tự động coi là killed |

### Vì sao không được gắn nhãn equivalent ngay khi mutant sống sót?

Giả sử mutant đổi:

~~~text
refundAmount <= remainingRefundable
~~~

thành:

~~~text
refundAmount < remainingRefundable
~~~

Nếu test suite không có trường hợp hai giá trị bằng nhau, mutant sẽ sống sót. Nhưng đầu vào bằng nhau có thể hợp lệ và tạo khác biệt. Đây là thiếu test giá trị biên, không phải mutant tương đương.

Trước khi loại mutant, cần tìm xem có đầu vào hợp lệ nào làm kết quả khác nhau không. Nếu có, hãy bổ sung test và xác minh mutant bị killed.

## 4. Những nguyên nhân thường tạo mutant tương đương

Mutant tương đương có thể xuất hiện vì nhiều lý do. Hiểu nguyên nhân giúp triage nhanh hơn và tránh loại nhầm mutant có thể phân biệt.

### Ràng buộc miền đầu vào

Một thay đổi chỉ khác nhau ở giá trị nằm ngoài miền hợp lệ:

~~~text
Domain: 1 <= quantity <= 100, quantity is integer

Original: quantity <= 100
Mutant:   quantity < 101
~~~

Giá trị làm hai biểu thức khác nhau không thuộc miền đầu vào. Nếu miền này được bảo đảm ở mọi đường gọi liên quan, mutant tương đương trong phạm vi đó.

### Điều kiện hoặc nhánh không thể đạt tới

Một nhánh có thể không thể xảy ra do:

- Tiền điều kiện luôn loại trừ nó.
- Một trạng thái không được phép tạo ra.
- Điều kiện phía trước luôn chặn đường đi.
- Cấu hình hoặc phiên bản đang xét không kích hoạt tính năng.

Phải có bằng chứng về tính không thể đạt tới. Việc test hiện tại chưa đi vào nhánh không chứng minh nhánh không thể xảy ra.

### Logic dư thừa

Một điều kiện có thể không làm thay đổi kết quả:

~~~text
A AND (B OR NOT B)
~~~

trong logic Boolean hai giá trị tương đương với A. Tương tự, một số phép so sánh có thể dư thừa khi tiền điều kiện đã bảo đảm chúng.

### Giá trị bị ghi đè hoặc không được quan sát

Mutant có thể thay đổi biến trung gian nhưng giá trị đó bị ghi đè trước khi sử dụng:

~~~text
value = original
value = finalValue
return value
~~~

Thay đổi dòng đầu có thể không ảnh hưởng đầu ra. Tuy nhiên, nếu dòng đó có tác động phụ như ghi log, cập nhật trạng thái hoặc gọi dịch vụ, cần xét những quan sát này trước khi kết luận tương đương.

### Kết quả được chuẩn hóa

Hai giá trị nội bộ khác nhau có thể được chuẩn hóa thành cùng một đầu ra theo hợp đồng:

- Chuỗi được trim khoảng trắng.
- Thứ tự thuộc tính JSON không có ý nghĩa.
- Hai mã trạng thái nội bộ được ánh xạ thành cùng mã công khai.

Chỉ gọi tương đương nếu mọi quan sát thuộc phạm vi đều giống nhau. Nếu audit log hoặc trạng thái nội bộ là yêu cầu, khác biệt vẫn có thể quan trọng.

### Mutation operator tạo thay đổi không có ý nghĩa

Một số mutation operator có thể tạo thay đổi mà ngữ nghĩa không đổi trong bối cảnh cụ thể, ví dụ:

- Thay một biểu thức bằng biểu thức đại số tương đương.
- Đổi một hằng số nhưng nhánh sử dụng hằng số không thể đạt tới.
- Xóa điều kiện đã được tiền điều kiện bảo đảm.
- Thay giá trị trả về ở đường đi không được gọi.

Đây là giới hạn của tập mutant được sinh, không phải bằng chứng rằng test suite hoàn hảo.

## 5. Vì sao khó chứng minh một mutant tương đương?

Để chứng minh mutant tương đương, cần xác định rằng không có đầu vào hợp lệ hoặc trạng thái hợp lệ nào làm hai chương trình khác nhau theo quan sát đã định. Điều này có thể đòi hỏi phân tích toàn bộ đường đi, trạng thái, kiểu dữ liệu, tác động phụ và môi trường.

### Không gian đầu vào lớn

Một hàm có thể nhận nhiều tham số, cấu trúc lồng nhau, chuỗi dài hoặc dữ liệu có vô số giá trị. Chạy nhiều test mà không tìm thấy khác biệt chỉ cung cấp bằng chứng thực nghiệm, không chứng minh không tồn tại trường hợp phân biệt.

### Phụ thuộc trạng thái và chuỗi sự kiện

Một mutant có thể chỉ khác sau một chuỗi sự kiện dài:

- Tạo đơn.
- Thanh toán một phần.
- Sửa số lượng.
- Hoàn tiền.
- Gửi lại callback.

Test đơn lẻ có thể không phát hiện khác biệt. Muốn kết luận tương đương phải xét các trạng thái và chuỗi thao tác thuộc phạm vi.

### Hệ thống bất đồng bộ và phụ thuộc bên ngoài

Thời điểm callback, retry, cache, queue hoặc dịch vụ bên ngoài có thể làm hành vi thay đổi. Tương đương trong một môi trường giả lập không nhất thiết chứng minh tương đương trong mọi cấu hình được hỗ trợ.

### Hành vi quan sát được không chỉ là giá trị trả về

Hai phiên bản có thể trả cùng response nhưng khác:

- Bản ghi được tạo hoặc cập nhật.
- Số lần gọi dịch vụ bên ngoài.
- Sự kiện phát ra.
- Log kiểm toán.
- Trạng thái giao dịch.
- Thời gian hoặc tài nguyên sử dụng.

Phạm vi quan sát cần được xác định trước. Với quy tắc nghiệp vụ, tác động dữ liệu và giao dịch thường quan trọng ngang với response.

### Yêu cầu có thể mơ hồ hoặc thiếu

Nếu chưa biết giá trị biên có được chấp nhận hay không, chưa thể xác định mutant đổi dấu bằng là equivalent. Nếu chưa rõ null có được xem là thiếu hoặc false, không thể chứng minh hai biểu thức tương đương trong mọi trường hợp.

### Giới hạn lý thuyết

Với chương trình tổng quát, bài toán quyết định hai chương trình có cùng hành vi trên mọi đầu vào có thể không giải được bằng một thuật toán tổng quát trong mọi trường hợp. Vì vậy, công cụ mutation testing thường không tự chứng minh được tất cả mutant tương đương. Việc triage thực tế dựa trên ràng buộc miền, phân tích mã, kiểm tra điều kiện, bằng chứng và đánh giá của người có chuyên môn.

## 6. Quy trình triage mutant sống sót

Khi một mutant sống sót, không nên lập tức sửa test hoặc đánh dấu equivalent. Hãy đi qua các bước có hệ thống.

### Bước 1: Xác minh mutant thực sự được thực thi

Kiểm tra:

- Test có gọi tới hàm hoặc nhánh chứa mutation không?
- Dữ liệu test có đi qua đường chạy đó không?
- Mutant có được nạp đúng trong lần chạy không?
- Có cache, build artifact hoặc cấu hình khiến mã gốc vẫn được chạy không?

Nếu mutant chưa được thực thi, đó là vấn đề reachability hoặc harness, không phải tương đương.

### Bước 2: Kiểm tra oracle và assertion

Hỏi:

- Test có kiểm tra kết quả liên quan không?
- Assertion có đủ cụ thể không?
- Test có chỉ kiểm tra HTTP 200 mà không kiểm tra dữ liệu không?
- Có tác động phụ nào chưa được quan sát?
- Expected có dựa trên quy tắc nguồn độc lập không?

Một test có thể thực thi mutant nhưng vẫn pass vì không quan sát kết quả bị thay đổi.

### Bước 3: Tìm đầu vào phân biệt

Phân tích toán tử hoặc biểu thức bị thay đổi để tìm điều kiện khiến chương trình gốc và mutant cho kết quả khác nhau.

Ví dụ:

~~~text
Original: amount >= limit
Mutant:   amount > limit
~~~

Đầu vào phân biệt là amount = limit. Kiểm tra giá trị này có thuộc miền hợp lệ không. Nếu có, bổ sung test biên.

### Bước 4: Kiểm tra tiền điều kiện và ràng buộc

Nếu mọi đầu vào phân biệt đều nằm ngoài miền hợp lệ, xác minh miền đó có được bảo đảm ở đúng ranh giới:

- Schema hoặc validator.
- Hợp đồng API.
- Kiểu dữ liệu.
- Quy tắc nghiệp vụ.
- Mọi đường gọi nội bộ liên quan.

Không dựa vào một giao diện để kết luận API hoặc job nền không thể gửi dữ liệu khác.

### Bước 5: Phân tích tác động quan sát được

So sánh:

- Response.
- Trạng thái dữ liệu.
- Sự kiện.
- Lời gọi tích hợp.
- Log hoặc audit.
- Tài nguyên nếu thuộc mục tiêu.

Nếu có khác biệt thuộc hợp đồng, mutant không tương đương dù đầu ra chính giống nhau.

### Bước 6: Ghi kết luận và bằng chứng

Phân loại:

- Bổ sung test để kill.
- Xác nhận equivalent và ghi lý do.
- Ghi invalid nếu mutant không thể đánh giá.
- Chuyển sang điều tra nếu kết quả không ổn định hoặc thiếu bằng chứng.

Không để trạng thái “survived” bị đổi thành “equivalent” chỉ để làm mutation score cao hơn hoặc dễ đọc hơn.

## 7. Ví dụ triage: mutant thay đổi dấu so sánh

Giả sử yêu cầu cho phép hoàn tiền khi số tiền yêu cầu không vượt số tiền còn có thể hoàn:

~~~text
allowRefund = refundAmount <= remainingRefundable
~~~

Mutant:

~~~text
allowRefund = refundAmount < remainingRefundable
~~~

### Trường hợp miền cho phép bằng đúng giới hạn

Nếu refundAmount có thể bằng remainingRefundable, đầu vào phân biệt là:

| refundAmount | remainingRefundable | Gốc | Mutant |
|---:|---:|---|---|
| 99 | 100 | Cho phép | Cho phép |
| 100 | 100 | Cho phép | Từ chối |
| 101 | 100 | Từ chối | Từ chối |

Mutant không tương đương. Test tại đúng biên phải giết mutant.

### Trường hợp miền đã loại trừ bằng giới hạn

Giả sử hợp đồng đã quy định refundAmount luôn nhỏ hơn remainingRefundable do một khoản dự phòng bắt buộc và mọi đường gọi đều bảo đảm điều kiện này. Khi đó, không tồn tại đầu vào hợp lệ bằng nhau trong miền đang xét. Hai biểu thức có thể tương đương trong miền bị giới hạn.

Tuy nhiên, cần xác minh:

- Quy tắc dự phòng có thực sự là yêu cầu không?
- Validator có chạy ở mọi đường gọi không?
- Tác vụ nền hoặc tích hợp có thể bỏ qua validator không?
- Có API nội bộ khác dùng cùng hàm không?

Nếu một đường gọi hợp lệ có thể truyền hai giá trị bằng nhau, mutant lại không tương đương.

## 8. Ví dụ triage: mutant thay đổi logic nhưng điều kiện dư thừa

Giả sử yêu cầu xác nhận:

~~~text
quantity is integer
1 <= quantity <= 100
~~~

Implementation:

~~~text
valid = quantity >= 1 AND quantity <= 100
~~~

Mutant:

~~~text
valid = quantity >= 1 AND quantity < 101
~~~

Trên miền số nguyên, hai biểu thức tương đương. Để kết luận:

1. Xác minh quantity thực sự là số nguyên ở ranh giới hàm.
2. Xác minh không có caller truyền số thập phân.
3. Xác minh phép ép kiểu không làm thay đổi miền đầu vào.
4. Xác minh giá trị được quan sát chỉ là kết quả validation và không có tác động phụ khác.
5. Ghi rõ miền áp dụng là số nguyên từ 1 đến 100.

Nếu kiểu dữ liệu thực tế là decimal, giá trị 100.5 làm biểu thức gốc sai và mutant cũng sai nếu dùng <101; nhưng giá trị 100.9 vẫn sai cả hai. Giá trị 100.0 tương đương. Để thấy khác biệt, cần xét giá trị nằm trong khoảng 100 đến 101: biểu thức gốc từ chối, mutant chấp nhận. Vì vậy, nếu miền decimal có những giá trị đó, mutant không tương đương.

Ví dụ này cho thấy kiểu dữ liệu và miền giá trị là bằng chứng thiết yếu khi phân tích mutant.

## 9. Diễn giải mutation score

Mutation score thường được tính bằng tỷ lệ mutant hợp lệ, không tương đương, bị test giết:

\[
Mutation\ Score =
\frac{Killed}{TotalMutants - EquivalentMutants - InvalidMutants}
\times 100\%
\]

Nếu công cụ tách mutant invalid hoặc không biên dịch khỏi tập hợp đánh giá, cần loại chúng theo quy ước báo cáo đã thống nhất. Công thức và cách xử lý mutant timeout có thể khác giữa công cụ, vì vậy phải ghi rõ chính sách.

### Ví dụ tính điểm

Giả sử chiến dịch tạo 30 mutant:

- 18 mutant bị killed.
- 6 mutant survived.
- 4 mutant được xác nhận equivalent.
- 2 mutant invalid vì không thể biên dịch hoặc chạy.

Tập mutant hợp lệ dùng để tính điểm có 24 mutant không tương đương:

\[
30 - 4 - 2 = 24
\]

Mutation score:

\[
\frac{18}{24} \times 100\% = 75\%
\]

Sáu mutant survived vẫn cần được triage. Không được tự động gắn chúng là equivalent.

### Báo cáo cả số lượng và tỷ lệ

Một báo cáo nên hiển thị:

| Chỉ số | Số lượng |
|---|---:|
| Tổng mutant được sinh | 30 |
| Killed | 18 |
| Survived chưa phân loại | 6 |
| Equivalent đã xác nhận | 4 |
| Invalid | 2 |
| Mutation score đã điều chỉnh | 75% |

Chỉ báo một con số 75% sẽ che mất thông tin rằng còn sáu mutant chưa được giải thích. Cần theo dõi trạng thái triage và xu hướng theo thời gian.

### Mutation score cao không bảo đảm chất lượng tuyệt đối

Điểm cao có thể đến từ:

- Bộ mutation operator dễ bị phát hiện.
- Phạm vi mã nhỏ hoặc ít logic.
- Nhiều mutant tương đương bị loại.
- Assertion tập trung vào các thay đổi dễ nhận thấy.

Điểm thấp có thể phản ánh thiếu test, nhưng cũng có thể do nhiều mutant sống sót chưa được phân loại hoặc harness chưa chạy đúng. Hãy đọc danh sách mutant và test liên quan, không chỉ nhìn tỷ lệ.

## 10. Tác động của mutant tương đương tới bộ test

Mutant tương đương không thể bị giết bằng test hợp lệ nếu tính tương đương đã được chứng minh trong phạm vi. Việc cố tạo test để giết nó có thể dẫn tới một trong các vấn đề:

- Tạo đầu vào ngoài miền hợp lệ.
- Kiểm tra một chi tiết triển khai không thuộc hợp đồng.
- Viết assertion dựa trên giả định chưa được xác nhận.
- Thay đổi yêu cầu để phù hợp với mutant thay vì kiểm tra hành vi mong muốn.

### Không ép test phải giết mọi mutant

Mục tiêu là kiểm tra hành vi cần thiết và tăng khả năng phát hiện lỗi có ý nghĩa. Một mutant tương đương không chỉ ra thiếu sót trong bộ test nếu không có đầu vào hợp lệ nào phân biệt được.

### Không loại mutant chỉ vì khó giết

Một mutant khó bị giết có thể biểu thị:

- Nhánh chưa được chạy.
- Điều kiện biên bị bỏ qua.
- Assertion không quan sát tác động.
- Miền dữ liệu được hiểu sai.
- Một lỗi chỉ xuất hiện trong chuỗi trạng thái hiếm.

Phải có bằng chứng trước khi loại.

### Tập trung vào mutant đại diện lỗi có ý nghĩa

Ưu tiên các mutation operator mô phỏng lỗi có thể xảy ra trong codebase:

- Đổi dấu so sánh tại biên.
- Đảo điều kiện quyền hoặc trạng thái.
- Đổi AND/OR.
- Thay hằng số nghiệp vụ.
- Bỏ lời gọi cập nhật hoặc kiểm tra.
- Thay giá trị trả về.
- Bỏ xử lý lỗi hoặc nhánh fallback.

Nếu một operator liên tục tạo mutant tương đương do miền dữ liệu hoặc cấu trúc code, cân nhắc cấu hình lại operator hoặc ghi nhận mẫu tương đương đó.

## 11. Quản lý mutant tương đương trong thực tế

Mutant tương đương cần được ghi nhận có thể kiểm tra lại, không chỉ loại bỏ khỏi báo cáo.

### Ghi nhận lý do loại trừ

Mỗi mutant equivalent nên có:

- Mutant ID và vị trí thay đổi.
- Mutation operator.
- Miền đầu vào và tiền điều kiện.
- Lý do hai phiên bản tương đương.
- Phân tích đầu vào phân biệt có thể có.
- Bằng chứng từ kiểu dữ liệu, validator hoặc quy tắc.
- Phạm vi quan sát đã xem xét.
- Người review và ngày xác nhận nếu quy trình yêu cầu.

### Giữ trạng thái trong công cụ

Nếu công cụ hỗ trợ đánh dấu equivalent, dùng trạng thái đó và ghi lý do. Nếu không, duy trì danh sách loại trừ được version control cùng cấu hình mutation testing.

Không xóa mutant khỏi lịch sử mà không để lại dấu vết. Khi code hoặc miền dữ liệu thay đổi, một mutant từng tương đương có thể trở thành mutant phân biệt được.

### Đánh giá lại khi yêu cầu thay đổi

Ví dụ, quantity trước đây chỉ nhận số nguyên từ 1 đến 100. Phiên bản mới cho phép số thập phân. Mutant dùng <101 thay cho <=100 có thể không còn tương đương trên miền mới.

Khi thay đổi:

- Kiểm tra lại tiền điều kiện.
- Tái đánh giá danh sách equivalent.
- Chạy lại mutation testing.
- Cập nhật test biên và regression.
- Cập nhật mutation score và báo cáo.

### Tránh lạm dụng danh sách loại trừ

Danh sách equivalent tăng nhanh có thể che giấu mutation operator kém hoặc test suite thiếu. Định kỳ review:

- Tỷ lệ equivalent theo operator.
- Tỷ lệ equivalent theo module.
- Các lý do tương đương lặp lại.
- Các mutant bị loại mà không có bằng chứng.
- Các mutant có thể được loại bằng cấu hình operator tốt hơn.

## 12. Quy trình triage và báo cáo mutant

1. **Nhận mutant sống sót:** lấy ID, vị trí, operator và kết quả chạy.
2. **Xác minh thực thi:** xác nhận test đã đi qua mã bị thay đổi.
3. **Kiểm tra oracle:** xác nhận assertion quan sát hành vi bị tác động.
4. **Tìm đầu vào phân biệt:** phân tích điều kiện hoặc giá trị khiến hai phiên bản khác nhau.
5. **Kiểm tra miền:** xác nhận đầu vào phân biệt có hợp lệ và có thể đi tới mục tiêu không.
6. **Xem xét tác động:** so sánh output, trạng thái, sự kiện và side effect.
7. **Phân loại:** survived cần test, equivalent có bằng chứng, invalid hoặc chưa xác định.
8. **Cập nhật test:** bổ sung test để kill nếu mutant biểu thị lỗi có ý nghĩa.
9. **Ghi loại trừ:** lưu lý do và phạm vi nếu mutant tương đương.
10. **Tính lại score:** dùng mẫu số đã thống nhất và báo cáo trạng thái chưa phân loại.

### Mẫu báo cáo một mutant

~~~text
Mutant ID:
Source location:
Mutation operator:
Original expression:
Mutated expression:

Execution status:
- Killed / Survived / Equivalent / Invalid / Inconclusive

Tests executed:
Was mutated code reached:
Observable outputs:
Side effects checked:

Input domain:
Preconditions:
Distinguishing input:
Is distinguishing input valid:

Equivalence rationale:
Evidence:
Related Requirement / Rule / Risk ID:
Action:
- Add test / Exclude as equivalent / Fix harness / Investigate

Reviewer:
Review date:
~~~

## 13. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách cải thiện |
|---|---|---|
| Coi mọi mutant survived là equivalent | Bỏ sót lỗ hổng test suite | Triage và tìm đầu vào phân biệt |
| Coi mọi mutant phải bị killed | Ép test ngoài miền hoặc kiểm tra chi tiết không thuộc hợp đồng | Chỉ loại mutant tương đương khi có bằng chứng |
| Không xác định miền đầu vào | Kết luận tương đương sai | Ghi kiểu, miền, tiền điều kiện và caller |
| Chỉ so sánh giá trị trả về | Bỏ qua trạng thái và tác động phụ | Xác định đầy đủ các quan sát thuộc hợp đồng |
| Nhầm mutant chưa được thực thi với equivalent | Bỏ sót đường chạy chưa bao phủ | Kiểm tra reachability và harness |
| Dùng mutation score mà không nêu mẫu số | Báo cáo không thể so sánh | Ghi killed, survived, equivalent và invalid riêng |
| Loại mutant không có lý do | Score bị nâng giả tạo | Lưu bằng chứng và người review |
| Dùng test ngoài miền để kill mutant | Test không đại diện hành vi hợp lệ | Xác minh miền trước khi thêm test |
| Không đánh giá lại mutant khi yêu cầu đổi | Danh sách loại trừ lỗi thời | Version hóa miền và rà soát khi thay đổi |
| Chỉ tối ưu điểm số | Tăng test số lượng nhưng không tăng khả năng phát hiện lỗi có ý nghĩa | Review từng mutant và chất lượng oracle |

## 14. Mẫu ma trận truy vết

| Mutant ID | Requirement / Rule ID | Test liên quan | Trạng thái | Bằng chứng / hành động |
|---|---|---|---|---|
| MUT-AGE-01 | RULE-AGE-01 | TC-AGE-BOUND-01 | Killed | Test tuổi đúng tại ngưỡng |
| MUT-REFUND-02 | RULE-REFUND-03 | TC-REFUND-BOUND-02 | Killed | Test số tiền bằng giới hạn |
| MUT-QTY-04 | RULE-QTY-01 | Không có test phân biệt | Equivalent | Miền số nguyên 1..100 làm hai biểu thức tương đương |
| MUT-AUTH-03 | RULE-AUTH-02 | Cần bổ sung | Survived | Chưa có test cho quyền bị thu hồi |

Các ID là ví dụ minh họa. Trong dự án, dùng ID thực tế từ công cụ mutation và hệ thống quản lý test. Mỗi kết luận equivalent cần trỏ tới bằng chứng miền hoặc phân tích logic, không chỉ ghi “không thể kill”.

## 15. Checklist trước khi chốt kết quả mutation testing

- [ ] Mutation operator và phạm vi mã được xác định.
- [ ] Mỗi mutant có trạng thái chạy rõ ràng.
- [ ] Mutant survived đã được xác minh là có thực thi.
- [ ] Oracle và assertion đã được kiểm tra.
- [ ] Đã tìm đầu vào phân biệt cho mutant nghi ngờ.
- [ ] Miền đầu vào và tiền điều kiện được lấy từ yêu cầu hoặc hợp đồng.
- [ ] Tính tương đương được đánh giá theo mọi quan sát thuộc phạm vi.
- [ ] Mutant equivalent có lý do và bằng chứng.
- [ ] Mutant invalid hoặc lỗi hạ tầng được báo cáo riêng.
- [ ] Không dùng đầu vào ngoài miền chỉ để giết mutant.
- [ ] Mutation score dùng mẫu số đã công bố.
- [ ] Số lượng killed, survived, equivalent và invalid được hiển thị riêng.
- [ ] Mutant chưa phân loại không bị ẩn trong báo cáo.
- [ ] Danh sách equivalent được đánh giá lại khi code hoặc yêu cầu thay đổi.
- [ ] Kết quả mutation testing được dùng để cải thiện test, không phải mục tiêu điểm số đơn lẻ.

## Kết luận

Mutant tương đương là biến thể mã không tạo khác biệt quan sát được trong miền đầu vào và phạm vi hành vi đã xác định. Mutant sống sót chỉ cho biết bộ test hiện tại chưa làm nó thất bại; cần triage để phân biệt thiếu test, thiếu oracle, không thể đạt tới và tương đương thực sự. Khi ghi rõ miền, tiền điều kiện, bằng chứng và chính sách loại trừ, nhóm có thể diễn giải mutation score trung thực, tập trung bổ sung test có giá trị và tránh chạy theo việc giết mọi mutant bằng mọi giá.
