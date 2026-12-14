# Rủi ro mô phỏng khác hợp đồng thật hoặc ràng buộc quá chặt vào cách cài đặt

## Mục tiêu học tập

Test double giúp thay thế một phụ thuộc trong kiểm thử để kiểm soát dữ liệu, phản hồi, lỗi và thời điểm. Nhờ đó, test có thể chạy nhanh, ổn định và tập trung vào hành vi của thành phần đang kiểm tra. Tuy nhiên, một double chỉ là mô hình của phụ thuộc. Nếu mô hình này khác hợp đồng hoặc hành vi của hệ thống thật, test có thể PASS trong khi tích hợp thật thất bại. Một vấn đề khác xuất hiện khi test kiểm tra quá nhiều chi tiết nội bộ: thay đổi cách triển khai nhưng vẫn giữ nguyên hành vi đúng lại khiến test FAIL.

Sau bài học, người học có thể:

- Phân biệt dummy, stub, fake, spy và mock, đồng thời chọn đúng loại cho mục tiêu kiểm thử.
- Nhận diện rủi ro khi phản hồi, trạng thái, lỗi, thời gian hoặc giao thức của double khác phụ thuộc thật.
- Phân biệt kiểm tra hành vi quan sát được với kiểm tra chi tiết triển khai.
- Thiết kế test dựa trên hợp đồng, kiểm thử tích hợp và kiểm thử với phụ thuộc thật ở phạm vi phù hợp.
- Giảm sự phụ thuộc của test vào tên hàm, thứ tự gọi nội bộ hoặc cấu trúc lớp.
- Xác định khi nào cần kiểm tra kết quả, khi nào cần xác minh tương tác và khi nào cần cả hai.
- Duy trì test double, fixture và hợp đồng khi hệ thống thay đổi.

## 1. Test double giải quyết vấn đề gì?

Một thành phần hiếm khi hoạt động một mình. Dịch vụ đặt hàng có thể gọi kho hàng, thanh toán, vận chuyển và thông báo. Khi kiểm thử logic đặt hàng, nếu luôn phải gọi tất cả hệ thống thật thì test sẽ chậm, khó lặp lại và phụ thuộc trạng thái của dịch vụ bên ngoài.

**Test double** là một đối tượng hoặc thành phần thay thế được dùng trong kiểm thử để mô phỏng một phụ thuộc. Double có thể cung cấp dữ liệu, ghi nhận lời gọi, tạo trạng thái đơn giản hoặc giả lập lỗi.

Ví dụ, khi kiểm tra quy tắc tạo đơn, test có thể thay Payment Gateway bằng một stub trả về kết quả thanh toán thành công. Nhóm tập trung xác minh đơn chỉ được chuyển sang trạng thái đã thanh toán sau khi nhận kết quả phù hợp.

Lợi ích thường gặp:

- Cô lập thành phần đang kiểm tra khỏi phụ thuộc không ổn định.
- Tạo được tình huống hiếm như timeout, từ chối hoặc lỗi mạng.
- Điều khiển dữ liệu và trạng thái đầu vào.
- Giảm thời gian và chi phí chạy test.
- Xác minh một tương tác quan trọng đã xảy ra.

Nhưng double không tự chứng minh tích hợp với hệ thống thật hoạt động đúng. Giá trị của test phụ thuộc vào độ trung thực của mô hình và loại kết luận mà test được dùng để hỗ trợ.

## 2. Các loại test double

Các tên dưới đây mô tả những vai trò thường gặp. Trong công cụ và framework khác nhau, cách gọi có thể không hoàn toàn thống nhất.

| Loại | Vai trò | Ví dụ |
| --- | --- | --- |
| Dummy | Được truyền vào để đáp ứng chữ ký nhưng không được dùng trong test | Đối tượng context rỗng |
| Stub | Trả về phản hồi đã định trước khi được gọi | Payment stub trả về APPROVED |
| Fake | Có triển khai hoạt động đơn giản nhưng không dùng hệ thống thật | Repository lưu dữ liệu trong bộ nhớ |
| Spy | Ghi lại lời gọi hoặc đối số để kiểm tra sau | Spy ghi nhận email notification được yêu cầu gửi |
| Mock | Định nghĩa kỳ vọng về tương tác và xác minh kỳ vọng đó | Mock yêu cầu gateway được gọi đúng một lần |

### 2.1. Dummy

Dummy thường được dùng khi một hàm yêu cầu tham số nhưng test không quan tâm đến tham số đó. Dummy nên đơn giản và không tạo side effect. Nếu dummy bắt đầu chứa logic hoặc ảnh hưởng kết quả, nó có thể đã trở thành một loại double khác.

### 2.2. Stub

Stub cung cấp phản hồi đã định trước. Ví dụ, một stub của dịch vụ tỷ giá trả về tỷ giá cố định để test tính tổng tiền. Stub hữu ích khi muốn kiểm tra nhánh xử lý dựa trên kết quả phụ thuộc.

Rủi ro là stub chỉ trả về một phản hồi dễ đoán. Nó có thể bỏ qua trạng thái, lỗi, timeout hoặc quy tắc xác thực mà dịch vụ thật áp dụng.

### 2.3. Fake

Fake là một triển khai thay thế có hành vi thực thi được nhưng đơn giản hơn. Ví dụ, fake repository lưu bản ghi trong bộ nhớ thay vì database. Fake có thể hỗ trợ truy vấn và cập nhật cơ bản, nhưng có thể không mô phỏng transaction, constraint, isolation hoặc độ bền dữ liệu của database thật.

### 2.4. Spy

Spy ghi lại cách thành phần được sử dụng. Nó có thể giúp xác minh một sự kiện cần thiết như gửi thông báo hoặc phát message. Tuy nhiên, kiểm tra quá nhiều lời gọi nội bộ có thể làm test gắn chặt vào cấu trúc hiện tại.

### 2.5. Mock

Mock thường được cấu hình với kỳ vọng về tương tác: hàm nào được gọi, bao nhiêu lần, với đối số nào và thứ tự ra sao. Điều này hữu ích khi bản thân tương tác là một phần của hợp đồng, chẳng hạn không được gửi hai lệnh ghi nợ cho cùng một giao dịch.

Nếu mock xác minh rằng một private helper được gọi đúng ba lần, test có thể thất bại khi nhóm gộp helper thành một lần gọi dù hành vi bên ngoài không đổi. Kỳ vọng nên tập trung vào tương tác có ý nghĩa với người dùng hoặc phụ thuộc.

## 3. Hai nhóm rủi ro chính

### 3.1. Double khác hợp đồng hoặc hành vi thật

Test dùng double có thể PASS vì double trả về dữ liệu quá thuận lợi hoặc bỏ qua quy tắc mà phụ thuộc thật áp dụng. Khi triển khai, hệ thống thật có thể:

- Từ chối payload vì schema hoặc quyền không đúng.
- Trả lỗi khác với lỗi giả lập.
- Có độ trễ, timeout hoặc retry.
- Duy trì trạng thái qua nhiều request.
- Xử lý request trùng theo idempotency.
- Áp dụng transaction, constraint hoặc thứ tự sự kiện.
- Chuẩn hóa dữ liệu theo quy tắc khác.

Đây là **khoảng cách fidelity**: mức độ khác nhau giữa double và phụ thuộc thật trong những khía cạnh quan trọng đối với test.

### 3.2. Test ràng buộc quá chặt vào cách cài đặt

Test có thể kiểm tra tên phương thức nội bộ, thứ tự gọi helper, số lần một hàm private chạy hoặc cấu trúc đối tượng. Những chi tiết này có thể thay đổi khi refactor mà hành vi công khai vẫn giữ nguyên.

Khi đó test trở nên brittle: thay đổi triển khai vô hại cũng làm test hỏng. Nhóm tốn thời gian sửa test thay vì phát hiện regression có ý nghĩa.

Hai rủi ro có thể xuất hiện cùng lúc. Một test vừa dùng mock không trung thực, vừa kiểm tra quá nhiều chi tiết nội bộ: nó không phát hiện lỗi tích hợp thật nhưng lại thất bại thường xuyên khi refactor.

## 4. Double khác hợp đồng thật như thế nào?

Hợp đồng của phụ thuộc không chỉ là chữ ký hàm. Nó có thể bao gồm:

- Cấu trúc request và response.
- Kiểu dữ liệu, trường bắt buộc và quy tắc null.
- Mã trạng thái và cấu trúc lỗi.
- Quyền truy cập và xác thực.
- Quy tắc trạng thái và chuyển trạng thái.
- Idempotency, retry và thứ tự sự kiện.
- Timeout, giới hạn tốc độ và hành vi khi quá tải.
- Tính nhất quán, transaction và tác động phụ.
- Phiên bản API hoặc schema.

Một double chỉ mô phỏng phần được viết trong test. Nếu phần còn lại của hợp đồng không được xác minh ở nơi khác, nhóm có thể có cảm giác an toàn giả.

### 4.1. Ví dụ phản hồi quá đơn giản

Payment stub luôn trả:

~~~json
{
  "status": "APPROVED"
}
~~~

Nhưng dịch vụ thật có thể trả thêm transaction ID, currency, amount, trạng thái xác thực và thông tin lỗi. Nếu code sản phẩm phụ thuộc các trường này mà stub không kiểm tra, test có thể không phát hiện lỗi ánh xạ hoặc xác minh thanh toán.

### 4.2. Ví dụ lỗi không giống thực tế

Stub có thể ném một exception chung cho mọi tình huống. Dịch vụ thật có thể phân biệt:

- Request không hợp lệ: không retry.
- Unauthorized: cần xử lý xác thực.
- Rate limited: retry sau khoảng thời gian được chỉ định.
- Timeout: trạng thái giao dịch có thể chưa rõ.
- Service unavailable: có thể retry theo chính sách.

Nếu tất cả được mô phỏng như một lỗi chung, test có thể xác minh sai logic retry hoặc tạo giao dịch trùng.

### 4.3. Ví dụ trạng thái không được mô phỏng

Fake repository có thể luôn trả về dữ liệu vừa ghi ngay lập tức. Database thật có thể áp dụng transaction, unique constraint, isolation hoặc eventual consistency. Test dựa vào fake có thể không phát hiện lỗi race condition hay vi phạm ràng buộc.

## 5. Hợp đồng cần được kiểm tra ở đâu?

Không cần bỏ test double. Cần bổ sung bằng chứng ở đúng ranh giới để double không trở thành nguồn chân lý duy nhất.

### 5.1. Contract test

Contract test xác minh một bên tiêu thụ và một bên cung cấp thống nhất về giao diện và hành vi hợp đồng. Với API, có thể kiểm tra:

- Method, path và schema.
- Trường bắt buộc, nullable và kiểu dữ liệu.
- Mã trạng thái và cấu trúc lỗi.
- Header, xác thực và version.
- Các ví dụ request/response quan trọng.

Contract test có thể dùng ví dụ hoặc tương tác được ghi lại, nhưng cần được xác minh với provider thật hoặc môi trường provider phù hợp. Một schema được cả consumer và mock tự kiểm tra nhưng chưa từng đối chiếu provider có thể vẫn lỗi thời.

### 5.2. Consumer-driven contract

Trong mô hình consumer-driven contract, bên tiêu thụ mô tả những tương tác mà nó cần; bên cung cấp xác minh rằng phiên bản hiện tại đáp ứng các tương tác đó. Cách này giúp phát hiện thay đổi API gây ảnh hưởng trước khi triển khai tích hợp.

Hợp đồng nên mô tả nhu cầu thực sự của consumer, không ghi lại mọi chi tiết triển khai của provider. Nếu consumer chỉ cần trường status và transactionId, không nên ràng buộc vào các trường nội bộ không có ý nghĩa với nó.

### 5.3. Integration test

Integration test kiểm tra hai hay nhiều thành phần thực sự trao đổi với nhau. Nó có thể phát hiện:

- Sai serialization hoặc deserialization.
- Sai cấu hình endpoint hoặc authentication.
- Schema không tương thích.
- Transaction và constraint khác fake.
- Mapping dữ liệu không đúng.

Integration test thường chậm và cần môi trường hơn unit test, nên chọn các luồng có rủi ro đáng kể thay vì nhân bản toàn bộ suite.

### 5.4. Kiểm thử với phụ thuộc thật

Một số hành vi chỉ có thể được xác minh với dịch vụ thật hoặc sandbox chính thức, ví dụ quy trình xác thực, webhook, thanh toán, giới hạn quota hoặc hành vi retry của nhà cung cấp.

Ghi rõ môi trường và giới hạn: sandbox có thể không mô phỏng đầy đủ tải, dữ liệu hoặc vận hành production. Không gọi test sandbox là bằng chứng đầy đủ cho mọi hành vi production.

## 6. Fidelity: chọn điều gì phải mô phỏng chính xác?

Không phải double cần mô phỏng mọi chi tiết. Mục tiêu là giữ đúng những thuộc tính có ảnh hưởng đến kết luận của test.

### 6.1. Các chiều fidelity

| Chiều | Câu hỏi cần đặt ra |
| --- | --- |
| Schema | Double có nhận/trả đúng kiểu và trường theo hợp đồng không? |
| Semantics | Trạng thái và ý nghĩa nghiệp vụ có giống thật không? |
| State | Các lần gọi có ảnh hưởng trạng thái sau đó như phụ thuộc thật không? |
| Errors | Lỗi, mã trạng thái và điều kiện retry có tương ứng không? |
| Timing | Độ trễ, timeout và thứ tự phản hồi có được mô phỏng khi liên quan không? |
| Concurrency | Xung đột và request đồng thời có được kiểm tra ở nơi phù hợp không? |
| Side effects | Message, giao dịch hoặc thông báo có được tạo đúng số lần không? |
| Security | Xác thực, quyền và ranh giới tenant có được giữ đúng không? |

### 6.2. Fidelity theo mục tiêu test

Nếu test chỉ kiểm tra cách hiển thị một nhãn dựa trên trạng thái trả về, stub đơn giản có thể đủ. Nếu test kiểm tra retry và idempotency, double cần mô hình trạng thái và request trùng, hoặc cần integration test với provider.

Hãy ghi rõ double mô phỏng những gì và không mô phỏng những gì. Một test nhỏ, có phạm vi rõ, đáng tin hơn một fake phức tạp nhưng không ai hiểu giới hạn.

### 6.3. Đừng xây một bản sao của hệ thống thật

Nếu fake tái tạo quá nhiều logic nghiệp vụ của provider, nó có thể mang cùng defect hoặc diverge theo cách khó phát hiện. Chỉ mô hình hóa hành vi cần cho test. Phần logic quan trọng nên được xác minh bằng contract hoặc integration test.

## 7. Ràng buộc quá chặt vào cách cài đặt

Test nên kiểm tra điều gì mà hệ thống hứa hẹn, không phải mọi bước nội bộ mà code hiện đang thực hiện.

### 7.1. Kiểm tra kết quả quan sát được

Ví dụ chức năng tạo đơn:

- Đầu vào: giỏ hàng hợp lệ.
- Kết quả: đơn được tạo với tổng tiền đúng.
- Trạng thái: đơn ở trạng thái chờ thanh toán.
- Tác động: một yêu cầu thanh toán được phát ra theo hợp đồng.

Đây là các hành vi có ý nghĩa. Test không nhất thiết phải biết service gọi private helper A trước helper B hoặc dùng ba lớp mapper.

### 7.2. Dấu hiệu test đang kiểm tra chi tiết triển khai

- Assert số lần gọi private method.
- Assert thứ tự các helper nội bộ không thuộc hợp đồng.
- Kiểm tra cấu trúc object nội bộ thay vì kết quả bên ngoài.
- Mock mọi lớp trong cùng module.
- Dùng reflection để xác minh biến hoặc phương thức private.
- Test fail sau refactor dù API và hành vi không đổi.

Các dấu hiệu này không tự động chứng minh test sai. Đôi khi số lần gọi một cổng thanh toán hoặc thứ tự phát sự kiện là một yêu cầu quan trọng. Cần hỏi: chi tiết này có phải điều người dùng, consumer hoặc hệ thống phụ thuộc cần được bảo đảm không?

### 7.3. Khi nào kiểm tra tương tác là đúng?

Kiểm tra tương tác có ý nghĩa khi hành động đó là một phần của hợp đồng:

- Không được ghi nợ hai lần.
- Phải phát một sự kiện sau khi đơn được xác nhận.
- Không gửi email khi người dùng đã tắt thông báo.
- Không gọi dịch vụ ngoài khi dữ liệu đầu vào không hợp lệ.
- Phải ghi audit event cho một hành động nhạy cảm.

Trong các trường hợp này, test có thể xác minh số lần, đối số hoặc thứ tự ở ranh giới phụ thuộc. Nên tránh xác minh lời gọi nội bộ không có ý nghĩa nghiệp vụ.

## 8. Ví dụ xuyên suốt: đặt hàng và thanh toán

Giả sử Order Service nhận giỏ hàng, tính tổng, tạo đơn và yêu cầu Payment Gateway xử lý thanh toán.

### 8.1. Một test quá phụ thuộc mock

Test có thể:

1. Mock phương thức calculateTotal.
2. Mock repository.save.
3. Mock paymentClient.charge.
4. Assert calculateTotal được gọi một lần.
5. Assert repository.save được gọi trước paymentClient.charge.
6. Assert một helper private được gọi đúng hai lần.

Test này có thể PASS dù tổng tiền được tính sai trong implementation thật, payload gửi sang gateway thiếu currency hoặc database không lưu được đơn. Nó cũng có thể FAIL sau refactor dù hành vi công khai vẫn đúng.

### 8.2. Thiết kế theo hành vi

Một test ở mức service có thể:

- Cung cấp giỏ hàng với giá và giảm giá đã biết.
- Dùng stub cho gateway trả trạng thái APPROVED cùng transaction ID.
- Gọi hành vi đặt hàng qua public interface.
- Xác minh kết quả trả về có tổng tiền và trạng thái đúng.
- Xác minh một yêu cầu thanh toán được gửi với amount, currency và order reference đúng.
- Xác minh trạng thái đơn được lưu theo quy tắc.

Test vẫn dùng double, nhưng chỉ kiểm tra tương tác cần thiết tại ranh giới và kết quả mà consumer quan sát.

### 8.3. Bổ sung test hợp đồng và tích hợp

Thêm các kiểm tra khác:

- Contract test xác minh request/response của Payment Gateway.
- Integration test xác minh mapping và persistence với database test.
- Sandbox test xác minh một luồng thanh toán đại diện.
- Test lỗi xác minh declined, timeout, unauthorized và retry.

Không một test đơn lẻ nào phải chứng minh tất cả. Tập bằng chứng được chia theo mục tiêu và tầng.

## 9. Kiểm tra trạng thái và chuỗi tương tác

Một stub chỉ trả về response tĩnh có thể không đủ cho phụ thuộc có trạng thái.

### 9.1. Stateful fake

Ví dụ fake inventory có thể:

- Khởi tạo tồn kho bằng 5.
- Khi reserve 2 sản phẩm, tồn kho còn 3.
- Khi release 1 sản phẩm, tồn kho thành 4.
- Từ chối reserve nếu số lượng vượt tồn kho.

Fake cần mô hình đúng các quy tắc mà test phụ thuộc. Nếu fake không kiểm tra giới hạn tồn kho, test có thể chấp nhận một hành vi mà service thật sẽ từ chối.

### 9.2. Thứ tự sự kiện

Với luồng thanh toán:

1. Gửi yêu cầu tạo payment.
2. Nhận trạng thái pending.
3. Nhận webhook approved.
4. Xác minh đơn chuyển sang paid.

Double cần phản ánh chuỗi sự kiện liên quan nếu test kiểm tra trạng thái sau webhook. Một stub chỉ trả approved ngay trong lần gọi đầu không thể xác minh luồng pending và callback.

### 9.3. Retry và idempotency

Nếu phụ thuộc thật có idempotency key, test cần xác minh:

- Retry cùng key không tạo side effect trùng.
- Cùng key nhưng payload khác được xử lý theo hợp đồng.
- Timeout có thể xảy ra trước hoặc sau commit.
- Kết quả lần đầu có thể được trả lại cho lần retry.

Nếu mock luôn trả thành công tức thì, các nhánh quan trọng này không được kiểm tra.

## 10. Lỗi và thời gian trong test double

Double thường được dùng để mô phỏng tình huống lỗi khó tạo. Nhưng mô hình lỗi phải giống ngữ nghĩa thật.

### 10.1. Mô phỏng đúng loại lỗi

Không gom mọi lỗi thành một exception. Hãy mô phỏng các lớp lỗi có cách xử lý khác nhau:

- Lỗi xác thực hoặc phân quyền.
- Lỗi dữ liệu/validation.
- Rate limit.
- Timeout.
- Service unavailable.
- Conflict hoặc duplicate.
- Lỗi không xác định.

Expected result phải theo hợp đồng: lỗi nào retry, lỗi nào không retry, lỗi nào cần hoàn tác và lỗi nào có trạng thái giao dịch chưa rõ.

### 10.2. Thời gian và timeout

Stub trả về ngay lập tức có thể không phát hiện code xử lý timeout sai. Dùng clock hoặc scheduler giả lập khi có thể để kiểm tra:

- Timeout trước khi nhận response.
- Response đến sát deadline.
- Retry delay và số lần retry.
- Cancellation.
- Deadline bị truyền qua các service.

Không dùng sleep dài không ổn định nếu có thể điều khiển thời gian bằng fake clock hoặc cơ chế đồng bộ của test.

### 10.3. Không giả lập lỗi bằng cách làm test mất kiểm soát

Một fake có thể ném exception ngẫu nhiên theo thời gian, nhưng điều đó làm kết quả khó tái lập. Hãy cấu hình điều kiện kích hoạt lỗi rõ ràng, ghi input và run ID, rồi kiểm tra từng nhánh riêng.

## 11. Cách giảm brittle test

### 11.1. Ưu tiên public behavior

Gọi API hoặc public interface mà consumer sử dụng. Assert kết quả, trạng thái và side effect có ý nghĩa. Tránh kiểm tra private method nếu nó không phải hợp đồng.

### 11.2. Giữ mock ở ranh giới

Thường chỉ cần thay thế phụ thuộc ngoài module hoặc hệ thống không kiểm soát. Nếu mock từng lớp bên trong cùng một module, test có thể chỉ kiểm tra cách các mock được nối với nhau.

### 11.3. Dùng test data rõ ràng

Tên dữ liệu nên mô tả ý nghĩa:

- cartEligibleForFreeShipping.
- paymentDeclined.
- inventoryAtZero.

Tránh dữ liệu tùy tiện mà không giải thích tại sao nó được chọn. Fixture rõ giúp người đọc hiểu test đang chứng minh quy tắc nào.

### 11.4. Không assert thứ tự không cần thiết

Nếu hợp đồng chỉ yêu cầu hai sự kiện đều được phát ra nhưng không quy định thứ tự, test không nên buộc thứ tự nội bộ. Nếu thứ tự có ý nghĩa, ví dụ phải lưu đơn trước khi phát sự kiện, hãy kiểm tra tại ranh giới có thể quan sát được.

### 11.5. Dùng assertion theo ý nghĩa

Ưu tiên:

- Đơn được tạo với trạng thái mong đợi.
- Một payment request với số tiền đúng được gửi.
- Người dùng không nhận thông báo khi đã tắt.

Hạn chế:

- Một helper có tên cụ thể được gọi đúng số lần.
- Một biến private có giá trị nhất định.
- Một lớp mapper được khởi tạo đúng thứ tự.

### 11.6. Khi refactor, hỏi test đang bảo vệ điều gì

Nếu test fail sau refactor, xác định:

- Hành vi công khai đã thay đổi không?
- Hợp đồng với phụ thuộc đã thay đổi không?
- Chỉ có cấu trúc nội bộ thay đổi?
- Double có đang mô phỏng sai hợp đồng?

Không xóa test chỉ vì nó gây phiền. Hãy sửa assertion để kiểm tra đúng cam kết hoặc cập nhật hợp đồng nếu hành vi thực sự thay đổi.

## 12. Chọn giữa double và phụ thuộc thật

| Tình huống | Lựa chọn thường phù hợp | Bằng chứng bổ sung |
| --- | --- | --- |
| Logic thuần, phụ thuộc ngoài không liên quan | Không cần double hoặc dùng dummy nhỏ | Unit test |
| Kiểm tra nhánh theo response | Stub | Contract/integration cho response |
| Kiểm tra tương tác quan trọng | Spy hoặc mock tại ranh giới | Test hành vi và side effect |
| Cần repository nhanh, trạng thái đơn giản | Fake | Integration với database thật |
| Kiểm tra schema và mapping API | Contract test, provider verification | Integration test |
| Kiểm tra transaction, isolation hoặc constraint | Database test thật hoặc container test | Regression trên schema mục tiêu |
| Kiểm tra sandbox/đối tác | Sandbox thật khi phù hợp | Ghi giới hạn sandbox |
| Kiểm tra timeout/rate limit hiếm | Stub có điều khiển hoặc proxy mô phỏng | Test tích hợp đại diện |

Không có lựa chọn duy nhất cho mọi dự án. Quyết định phụ thuộc rủi ro, chi phí, độ ổn định và loại bằng chứng cần thu thập.

## 13. Quản lý vòng đời test double

Double cũng là mã kiểm thử và có thể lỗi thời.

### 13.1. Gắn double với hợp đồng

Mỗi double quan trọng nên có:

- Phụ thuộc mà nó mô phỏng.
- Hợp đồng hoặc schema liên quan.
- Hành vi được mô phỏng.
- Những hành vi không được mô phỏng.
- Test sử dụng double.
- Cách xác minh double còn tương thích.

### 13.2. Cập nhật khi hợp đồng thay đổi

Khi API hoặc provider thay đổi:

1. Xem xét consumer và hợp đồng.
2. Cập nhật schema/fixture cần thiết.
3. Cập nhật double và test liên quan.
4. Chạy contract verification.
5. Chạy integration test đại diện.
6. Ghi thay đổi và phiên bản tương thích.

Không chỉ cập nhật mock để test xanh nếu chưa biết provider thật đã thay đổi ra sao.

### 13.3. Kiểm tra chính double

Fake phức tạp có thể cần test riêng để xác minh những quy tắc mà nó tuyên bố mô phỏng. Ví dụ fake repository cần test lưu, đọc, unique key và transaction giả lập nếu các thuộc tính đó được dùng trong suite.

Tuy nhiên, test fake không thay thế test với implementation thật. Nó chỉ chứng minh fake hoạt động như thiết kế của fake.

### 13.4. Tránh double dùng chung quá rộng

Một global mock hoặc fake dùng chung nhiều suite có thể khiến thay đổi ở một nơi ảnh hưởng test khác. Ưu tiên cấu hình rõ theo test, reset trạng thái và tránh mutable global state.

## 14. Ví dụ thiết kế test theo nhiều tầng

Yêu cầu: khi thanh toán được xác nhận thành công, đơn chuyển sang PAID và phát một sự kiện OrderPaid. Nếu thanh toán bị từ chối, đơn không được chuyển sang PAID.

### 14.1. Unit/service test

Dùng stub cho Payment Gateway:

~~~text
Test: payment approved
Given:
- Đơn ORD-101 đang ở trạng thái PENDING_PAYMENT
- Gateway stub trả APPROVED với transaction ID TX-101
When:
- Gọi public operation confirmPayment
Then:
- Kết quả trả về xác nhận thành công
- Trạng thái đơn là PAID
- Có một OrderPaid event với order ID đúng
~~~

Đây là test tập trung vào logic service. Mock/spy chỉ cần kiểm tra event ở ranh giới nếu phát event là một cam kết.

### 14.2. Test nhánh từ chối

~~~text
Test: payment declined
Given:
- Đơn ORD-102 đang ở PENDING_PAYMENT
- Gateway stub trả DECLINED
When:
- Gọi confirmPayment
Then:
- Đơn không chuyển sang PAID
- Không phát OrderPaid event
- Kết quả thể hiện thanh toán bị từ chối theo hợp đồng
~~~

### 14.3. Contract test

Xác minh request gửi đến gateway có amount, currency, merchant reference và idempotency key đúng. Xác minh response APPROVED/DECLINED có schema và trường bắt buộc phù hợp với provider.

### 14.4. Integration test

Chạy service với database test và adapter gateway phù hợp để kiểm tra transaction, mapping và lưu trạng thái. Nếu mục tiêu là kiểm tra webhook, gửi callback theo schema thật và xác minh trạng thái được cập nhật đúng.

### 14.5. Kết luận theo phạm vi

Unit/service test PASS chứng minh logic đã hoạt động với phản hồi do stub cung cấp. Contract test PASS cung cấp bằng chứng về hợp đồng. Integration test PASS cung cấp bằng chứng về tương tác giữa các thành phần đã chạy. Không gộp các kết quả này thành tuyên bố toàn bộ hệ thống thanh toán đạt nếu còn nhánh hoặc môi trường chưa được kiểm tra.

## 15. Checklist review test có dùng double

1. **Mục tiêu:** Test đang xác minh hành vi nào?
2. **Ranh giới:** Double thay thế phụ thuộc nào và vì sao?
3. **Loại double:** Dummy, stub, fake, spy hay mock có phù hợp không?
4. **Hợp đồng:** Schema, semantics, lỗi và trạng thái nào cần giữ đúng?
5. **Fidelity:** Double đang mô phỏng phần nào và bỏ qua phần nào?
6. **Trạng thái:** Các lần gọi liên tiếp có hành vi phù hợp không?
7. **Thời gian:** Timeout, retry hoặc thứ tự sự kiện có liên quan không?
8. **Tương tác:** Assertion có kiểm tra một cam kết bên ngoài hay chi tiết nội bộ?
9. **Brittleness:** Refactor không đổi hành vi có làm test fail không?
10. **Bằng chứng bổ sung:** Có contract hoặc integration test cho ranh giới quan trọng không?
11. **Bảo trì:** Ai cập nhật double khi hợp đồng đổi?
12. **Giới hạn:** Báo cáo có nói rõ những gì test này chưa chứng minh không?

## 16. Bài tập tự kiểm tra

Một Order Service dùng mock cho Inventory Service. Mock luôn trả available = true và không lưu trạng thái. Test tạo hai đơn liên tiếp, mỗi đơn đặt 4 sản phẩm. Tồn kho thật ban đầu chỉ có 5 sản phẩm. Cả hai test đều PASS.

Ngoài ra, test xác minh private method checkInventory được gọi đúng hai lần. Nhóm phát triển refactor để gộp logic kiểm tra tồn kho, không thay đổi API hoặc hành vi nghiệp vụ, nhưng test bắt đầu FAIL.

Hãy xác định hai vấn đề, đề xuất test double và kiểm thử bổ sung phù hợp.

<details>
<summary>Gợi ý đáp án</summary>

- **Khoảng cách fidelity:** mock luôn trả available = true và không giữ trạng thái, nên không mô phỏng tồn kho giảm sau đơn đầu. Test không phát hiện tổng số lượng đặt vượt tồn kho.
- **Ràng buộc triển khai:** assertion private method được gọi đúng hai lần kiểm tra chi tiết nội bộ. Refactor hợp lệ làm test fail dù hợp đồng bên ngoài không đổi.
- **Thiết kế lại:** dùng fake inventory có trạng thái để kiểm tra luồng service và xác minh đơn thứ hai chỉ được chấp nhận nếu còn đủ tồn kho. Fake phải mô phỏng quy tắc reserve/release mà test cần.
- **Bằng chứng tích hợp:** thêm integration test với database hoặc inventory service test để xác minh cập nhật tồn kho, transaction và ràng buộc đồng thời.
- **Assertion:** kiểm tra kết quả đặt hàng, số lượng đã reserve và trạng thái đơn. Chỉ xác minh một tương tác tại ranh giới nếu đó là cam kết, ví dụ một yêu cầu reserve với đúng order ID và quantity.
- **Contract:** xác minh request/response inventory theo schema và semantics thật, bao gồm trạng thái insufficient stock.

</details>

## Ghi nhớ

Test double giúp cô lập phụ thuộc nhưng chỉ mô phỏng một phần hành vi của hệ thống thật. Nếu schema, trạng thái, lỗi, thời gian hoặc side effect khác hợp đồng, test có thể PASS giả. Nếu assertion gắn vào private method, thứ tự helper hoặc cấu trúc nội bộ, test có thể FAIL khi refactor vô hại. Hãy chọn double theo mục tiêu, giữ đúng semantics quan trọng, xác minh ranh giới bằng contract và integration test, đồng thời ưu tiên hành vi quan sát được. Báo cáo phải nêu rõ double đã mô phỏng điều gì và bằng chứng nào còn thiếu.
