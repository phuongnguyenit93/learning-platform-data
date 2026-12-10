# Saga, bù trừ và tình huống bước bù cũng thất bại

Trong một hệ thống gồm nhiều dịch vụ, một nghiệp vụ thường đi qua nhiều cơ sở dữ liệu và nhiều ranh giới mạng. Ví dụ, đặt hàng có thể cần giữ tồn kho, thu tiền, tạo vận đơn và gửi thông báo. Mỗi dịch vụ có thể hoàn tất giao dịch cục bộ của mình, nhưng toàn bộ chuỗi không nằm trong một giao dịch ACID duy nhất. Nếu một bước ở cuối thất bại, các bước trước đó có thể đã ghi dữ liệu hoặc tạo tác động bên ngoài.

Saga là cách tổ chức nghiệp vụ phân tán thành một chuỗi giao dịch cục bộ có thể tiến triển độc lập. Với mỗi giao dịch đã hoàn tất, hệ thống định nghĩa một hành động bù tương ứng để đưa nghiệp vụ về một trạng thái được chấp nhận khi chuỗi không thể tiếp tục. Saga giúp kiểm soát tính nhất quán cuối cùng; nó không tạo ra một lệnh rollback nguyên tử xuyên qua tất cả dịch vụ.

Bài học này tập trung vào cách mô hình hóa Saga, thiết kế hành động bù và kiểm thử trường hợp chính hành động bù cũng thất bại. Đây là phần quan trọng của kiểm thử độ tin cậy: hệ thống phải giữ được trạng thái có thể giải thích, phục hồi được tiến trình và cung cấp bằng chứng rằng các bất biến nghiệp vụ đã được khôi phục.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích giao dịch cục bộ, Saga và hành động bù khác nhau như thế nào.
- Xác định thứ tự thực hiện và thứ tự bù dựa trên phụ thuộc nghiệp vụ.
- Thiết kế trạng thái bền vững cho Saga đang chạy, đang bù và bù thất bại.
- Xử lý retry, timeout, thông điệp trùng lặp và sự cố xảy ra sau khi dịch vụ đã commit.
- Xây dựng kịch bản fault injection để chứng minh Saga không báo hoàn tất sai khi một bước bù chưa thành công.
- Thu thập số liệu và bằng chứng phục hồi, bao gồm thời gian hoàn tất bù, độ tồn đọng và khả năng đáp ứng RTO/RPO.

## 1. Saga giải quyết vấn đề gì?

Giả sử dịch vụ Đơn hàng, Kho hàng và Thanh toán dùng các cơ sở dữ liệu riêng. Một giao dịch cơ sở dữ liệu thông thường chỉ bảo đảm nguyên tử trong phạm vi tài nguyên mà nó quản lý. Nếu dịch vụ Đơn hàng gọi Kho hàng, rồi gọi Thanh toán, lỗi mạng có thể xuất hiện giữa bất kỳ hai lời gọi nào. Một timeout cũng không cho biết chắc chắn dịch vụ nhận yêu cầu đã rollback hay đã commit nhưng phản hồi bị thất lạc.

Saga biểu diễn quy trình thành các giao dịch cục bộ:

| Bước tiến | Giao dịch cục bộ | Hành động bù thường gặp |
|---|---|---|
| T1 | Tạo đơn ở trạng thái chờ | Hủy đơn hoặc chuyển đơn sang trạng thái không thể tiếp tục |
| T2 | Giữ một lượng hàng trong kho | Nhả phần hàng đã giữ |
| T3 | Thu tiền | Hoàn tiền hoặc hủy ủy quyền thanh toán |
| T4 | Tạo yêu cầu giao hàng | Hủy yêu cầu giao nếu hãng vận chuyển cho phép |

Nếu T4 thất bại sau khi T1, T2 và T3 đã commit, Saga thực hiện các hành động bù tương ứng theo thứ tự phụ thuộc, thường là C3, C2 rồi C1. Kết quả cuối cùng có thể là đơn bị hủy, hàng được trả lại tồn khả dụng và khoản tiền được hoàn. Các thao tác này diễn ra qua nhiều giao dịch độc lập nên có một khoảng thời gian hệ thống ở trạng thái trung gian.

Một hành động bù là một nghiệp vụ mới có ý nghĩa riêng. Nó không xóa lịch sử đã xảy ra và không nhất thiết khôi phục chính xác mọi giá trị trước đó. Ví dụ, email đã gửi không thể thu hồi; hàng đã rời kho có thể cần quy trình trả hàng; khoản thanh toán đã quyết toán có thể phải hoàn tiền thay vì xóa giao dịch. Vì vậy, hãy mô tả rõ trạng thái nghiệp vụ đích mà hành động bù cần đạt được.

## 2. Hai cách điều phối Saga

**Orchestration (điều phối tập trung):** một bộ điều phối lưu trạng thái Saga và quyết định bước tiếp theo. Các dịch vụ thực hiện lệnh và trả kết quả. Bộ điều phối có thể biết bước nào đã commit, bước nào đang chờ và hành động bù nào còn dang dở. Cách này thuận tiện khi quy trình có nhiều nhánh hoặc cần theo dõi tiến độ rõ ràng.

**Choreography (điều phối bằng sự kiện):** mỗi dịch vụ phát sự kiện khi hoàn tất phần việc của mình; dịch vụ tiếp theo phản ứng với sự kiện đó. Cách này giảm phụ thuộc trực tiếp vào một bộ điều phối, nhưng luồng nghiệp vụ và trạng thái toàn cục có thể khó quan sát hơn. Cần có cơ chế tương quan sự kiện, phát hiện thiếu bước và xác định ai chịu trách nhiệm kích hoạt hành động bù.

Dù chọn cách nào, hệ thống vẫn cần một bản ghi bền vững về tiến trình. Không được chỉ dựa vào bộ nhớ của tiến trình đang chạy: khi worker khởi động lại, nó phải biết Saga đã hoàn tất những giao dịch nào và còn hành động bù nào cần tiếp tục.

## 3. Thiết kế hành động bù an toàn

### 3.1. Xác định bất biến và trạng thái đích

Trước khi viết mã, hãy nêu các bất biến nghiệp vụ có thể kiểm tra được. Với ví dụ đặt hàng:

- Một đơn đã hủy không được tiếp tục tạo vận đơn mới.
- Số lượng hàng đã giữ phải được giải phóng đúng một lần, hoặc được ghi nhận rõ là đang chờ giải phóng.
- Tổng tiền đã thu phải được đối soát với số tiền đã hoàn hoặc trạng thái hoàn tiền đang chờ.
- Một Saga không được mang trạng thái `COMPENSATED` nếu vẫn còn hành động bù bắt buộc chưa đạt kết quả.

Các bất biến này là tiêu chí để kiểm thử. Chỉ kiểm tra HTTP 200 hoặc trạng thái của một dịch vụ riêng lẻ là chưa đủ; cần đối chiếu trạng thái xuyên suốt các dịch vụ tham gia.

### 3.2. Bù theo quan hệ phụ thuộc

Thông thường, hành động bù chạy theo thứ tự ngược với các giao dịch tiến. Nếu T3 phụ thuộc vào T2, hệ thống thường hoàn tất C3 trước C2. Thứ tự ngược giúp tránh giải phóng tài nguyên mà một bước đã commit sau đó vẫn đang sử dụng.

Đây là quy tắc mặc định, không phải công thức cứng cho mọi nghiệp vụ. Một số hành động bù độc lập có thể chạy song song nếu mô hình nghiệp vụ chứng minh điều đó an toàn. Hãy ghi rõ quan hệ phụ thuộc, điều kiện chạy song song và cách tổng hợp kết quả. Không tự ý chạy tiếp các bước bù có phụ thuộc vào một bước đang thất bại.

### 3.3. Idempotency và xử lý yêu cầu lặp

Một yêu cầu bù có thể được gửi lại vì timeout, retry của hàng đợi hoặc worker khởi động lại. Do đó, hành động bù cần có khóa idempotency ổn định, thường kết hợp `sagaId`, `stepId` và loại hành động. Gửi lại cùng một yêu cầu phải trả về kết quả đã ghi nhận hoặc tiếp tục an toàn, không tạo tác động nghiệp vụ lần thứ hai.

Ví dụ, `releaseReservation(sagaId, reservationId)` phải bảo đảm một lần giữ hàng chỉ được giải phóng một lần. Nếu yêu cầu thứ nhất đã commit nhưng phản hồi bị mất, yêu cầu thứ hai không được cộng tồn kho thêm lần nữa.

Idempotency cần được bảo đảm ở nơi tạo tác động, không chỉ ở bộ điều phối. Bộ điều phối có thể gửi trùng do không biết chắc kết quả của lời gọi trước. Dịch vụ đích cần lưu khóa và kết quả xử lý đủ lâu để bao phủ khoảng retry và thời gian phục hồi dự kiến.

### 3.4. Ghi nhận tiến trình bền vững

Mỗi chuyển trạng thái quan trọng cần được lưu trước khi hệ thống phụ thuộc vào nó để quyết định bước tiếp theo. Một bản ghi Saga tối thiểu thường có:

- `sagaId`, loại nghiệp vụ và mã tương quan để truy vết.
- Trạng thái tổng thể và phiên bản trạng thái.
- Danh sách bước, kết quả commit, kết quả bù và số lần thử.
- Thời điểm bắt đầu, lần cập nhật gần nhất, hạn xử lý và lỗi gần nhất.
- Khóa idempotency hoặc tham chiếu đến bản ghi chống xử lý trùng.

Nếu dùng transactional outbox, cập nhật trạng thái và ghi sự kiện cần được commit trong cùng giao dịch cục bộ. Consumer nên dùng inbox hoặc cơ chế deduplication để xử lý thông điệp ít nhất một lần một cách an toàn. Cần kiểm tra cả trường hợp commit thành công nhưng tiến trình chết trước khi phát thông điệp, và trường hợp thông điệp được phát lại sau khi consumer đã xử lý.

## 4. Khi hành động bù cũng thất bại

Đây là tình huống cần được mô hình hóa ngay từ đầu. Ví dụ, bước thu tiền đã thành công, bước tạo vận đơn thất bại, rồi dịch vụ hoàn tiền lại không truy cập được. Saga chưa thể được xem là đã rollback hay đã bù xong. Khoản tiền vẫn có thể đang bị giữ hoặc đã thu, tùy mô hình thanh toán.

Phân biệt ba kết quả:

1. **Bù thành công:** dịch vụ đích xác nhận hành động bù đã đạt trạng thái nghiệp vụ yêu cầu.
2. **Bù thất bại có thể thử lại:** lỗi tạm thời như timeout, giới hạn lưu lượng hoặc dịch vụ phụ thuộc đang gián đoạn. Kết quả có thể chưa rõ; cần truy vấn hoặc gửi lại bằng khóa idempotency.
3. **Bù thất bại cần can thiệp:** lỗi nghiệp vụ không thể tự khắc phục, dữ liệu không hợp lệ, vượt quá chính sách retry hoặc trạng thái bên ngoài cần người vận hành xử lý.

Không được diễn giải timeout thành thất bại chắc chắn. Dịch vụ có thể đã commit hành động bù nhưng phản hồi không đến nơi. Trước khi gửi một hành động có nguy cơ lặp tác động, hãy truy vấn theo mã giao dịch hoặc khóa idempotency, hoặc gửi lại theo hợp đồng idempotent đã được kiểm chứng.

### 4.1. Mô hình trạng thái đề xuất

Tên trạng thái có thể khác nhau giữa các hệ thống, nhưng phải phân biệt rõ tiến trình chưa kết thúc và tiến trình đã được khôi phục:

| Trạng thái | Ý nghĩa | Hành vi tiếp theo |
|---|---|---|
| `RUNNING` | Các bước tiến đang được thực hiện | Chạy bước kế tiếp khi điều kiện thỏa mãn |
| `COMPENSATING` | Saga đã quyết định bù | Thực hiện các hành động bù theo thứ tự đã định nghĩa |
| `COMPENSATION_PENDING` | Có ít nhất một hành động bù đang chờ retry hoặc kết quả xác minh | Giữ bản ghi, lên lịch thử lại và theo dõi tuổi tồn đọng |
| `COMPENSATION_FAILED` | Bù không thể tự hoàn tất theo chính sách hiện tại | Đưa vào hàng đợi xử lý lỗi hoặc yêu cầu can thiệp |
| `MANUAL_REVIEW` | Cần người có thẩm quyền xác minh hoặc thực hiện bước nghiệp vụ | Ghi người xử lý, quyết định và bằng chứng |
| `COMPENSATED` | Tất cả hành động bù bắt buộc đã đạt trạng thái đích | Đóng Saga và cho phép đối soát hoàn tất |
| `COMPLETED` | Tất cả bước tiến đã hoàn tất | Đóng Saga thành công |

`COMPENSATION_PENDING` và `COMPENSATION_FAILED` không phải trạng thái thành công. Chỉ chuyển sang `COMPENSATED` sau khi xác minh mọi hành động bù bắt buộc. Nếu một hành động bù chỉ tạo yêu cầu hoàn tiền và việc hoàn tiền còn chờ cổng thanh toán, trạng thái nên phản ánh đang chờ xác nhận thay vì khẳng định tiền đã về tài khoản.

### 4.2. Chính sách retry và chuyển xử lý

Với lỗi tạm thời, dùng retry có giới hạn, backoff tăng dần và jitter để tránh nhiều Saga cùng dồn tải vào một dịch vụ vừa phục hồi. Chính sách cần quy định rõ:

- Nhóm lỗi nào được retry và nhóm lỗi nào cần xác minh hoặc can thiệp.
- Số lần thử, khoảng chờ, thời hạn tối đa và điều kiện dừng.
- Cách tránh hai worker đồng thời xử lý cùng một hành động bù.
- Cách lưu lỗi, kết quả xác minh và lần thử tiếp theo.
- Điều kiện đưa vào dead-letter queue hoặc hàng đợi xử lý thủ công.

Không retry vô hạn mà không có giới hạn tuổi tồn đọng và cảnh báo. Ngược lại, không chuyển lỗi mạng tạm thời sang xử lý thủ công ngay lập tức nếu hệ thống có thể phục hồi tự động trong ngưỡng SLO. Quyết định phải dựa trên mức độ quan trọng của nghiệp vụ, thời hạn xử lý và hậu quả khi chậm bù.

Khi cần can thiệp, màn hình vận hành nên hiển thị `sagaId`, bước bù, dịch vụ đích, số lần thử, lỗi gần nhất, số tiền hoặc tài nguyên liên quan và hành động được phép. Mọi thao tác thủ công phải có người thực hiện, thời gian, lý do và kết quả kiểm chứng trong audit log. Không cho phép nút “đánh dấu đã bù” chỉ để đóng cảnh báo nếu chưa có bằng chứng từ hệ thống đích.

## 5. Kiểm thử độ tin cậy cho Saga và bước bù

Kiểm thử cần chứng minh hai điều: hệ thống giữ được bất biến trong khi Saga chưa kết thúc, và hệ thống có thể hội tụ về trạng thái nghiệp vụ hợp lệ sau khi lỗi được xử lý. Hãy kiểm tra cả trạng thái của bộ điều phối lẫn dữ liệu thực tế tại các dịch vụ tham gia.

### 5.1. Ma trận tình huống

| Tình huống | Cách tạo lỗi | Điều cần xác minh |
|---|---|---|
| Bước tiến thất bại trước commit | Làm dịch vụ trả lỗi trước khi ghi dữ liệu | Không chạy bù cho bước chưa commit; các bước trước được bù đúng thứ tự |
| Commit thành công, phản hồi bị mất | Cho dịch vụ commit rồi cắt kết nối trước khi trả kết quả | Bộ điều phối xác minh được kết quả; retry không tạo giao dịch trùng |
| Bước bù timeout | Cho dịch vụ bù xử lý chậm hơn timeout của caller | Không kết luận sai rằng bù chắc chắn thất bại; truy vấn hoặc retry an toàn |
| Bước bù commit, phản hồi bị mất | Dịch vụ đích ghi nhận bù rồi làm mất phản hồi | Lần thử sau không hoàn tiền hoặc nhả hàng lần thứ hai |
| Dịch vụ bù ngừng hoạt động | Từ chối kết nối hoặc làm dịch vụ không sẵn sàng trong thời gian kiểm soát | Saga giữ trạng thái chờ; retry có giới hạn; cảnh báo theo tuổi tồn đọng |
| Bù thất bại liên tiếp | Trả lỗi tạm thời đến khi vượt ngưỡng retry | Chuyển đúng trạng thái lỗi hoặc xử lý thủ công; không báo `COMPENSATED` |
| Thông điệp trùng hoặc sai thứ tự | Phát lại và đảo thứ tự sự kiện | Deduplication, kiểm tra phiên bản và chuyển trạng thái hợp lệ |
| Worker khởi động lại | Dừng worker sau khi ghi trạng thái nhưng trước bước tiếp theo | Worker mới khôi phục từ bản ghi bền vững và tiếp tục đúng bước |
| Hai yêu cầu hủy đồng thời | Gửi hai lệnh hủy cho cùng một Saga | Chỉ một tiến trình bù hiệu lực; kết quả cuối nhất quán |
| Bù một phần thành công | Cho một số bước bù thành công, một bước bù thất bại | Lưu từng kết quả; không lặp bước đã xong; chỉ tiếp tục bước còn thiếu |

### 5.2. Kịch bản ví dụ: hoàn tiền thất bại

Giả sử đơn hàng đã giữ hàng và thu tiền thành công. Tạo vận đơn thất bại nên hệ thống bắt đầu bù: hoàn tiền, sau đó nhả hàng và cập nhật đơn theo quy tắc nghiệp vụ.

Một kịch bản kiểm thử có thể thực hiện như sau:

1. Tạo đơn thử nghiệm với mã tương quan cố định; xác nhận T1, T2 và T3 đã commit.
2. Tiêm lỗi vào dịch vụ vận chuyển để T4 thất bại có kiểm soát.
3. Cho yêu cầu hoàn tiền gặp timeout. Ở lần thử này, cấu hình cổng thanh toán chưa xử lý yêu cầu để kết quả thực sự còn chờ.
4. Xác minh Saga chuyển sang trạng thái bù đang chờ; bản ghi vẫn chứa tham chiếu giao dịch thu tiền và hành động hoàn tiền cần xử lý.
5. Khôi phục dịch vụ thanh toán và cho worker retry. Xác minh chỉ có một giao dịch hoàn tiền hiệu lực, dù yêu cầu có thể được gửi nhiều lần.
6. Xác minh các bước bù còn lại hoàn tất theo phụ thuộc, trạng thái đơn và tồn kho đạt bất biến đã định nghĩa, rồi Saga mới chuyển sang `COMPENSATED`.
7. Đối chiếu log, sự kiện, bản ghi giao dịch và số liệu thời gian để chứng minh tiến trình đã hội tụ.

Nếu môi trường thử nghiệm cần mô phỏng trường hợp cổng thanh toán đã hoàn tiền nhưng phản hồi bị mất, hãy tạo một biến thể riêng: cho cổng thanh toán commit hoàn tiền, sau đó cắt kết nối. Lần retry phải nhận ra kết quả đã có và không phát sinh khoản hoàn thứ hai.

Ví dụ tiêu chí theo dạng Given/When/Then:

```gherkin
Given một Saga đã thu tiền thành công và bước tạo vận đơn thất bại
And dịch vụ hoàn tiền tạm thời không khả dụng
When bộ điều phối bắt đầu quy trình bù
Then Saga phải ở trạng thái chờ bù hoặc lỗi bù có thể quan sát được
And Saga không được chuyển sang COMPENSATED
And yêu cầu hoàn tiền phải có khóa idempotency ổn định

Given dịch vụ hoàn tiền đã phục hồi
When worker gửi lại hành động bù cho cùng khóa idempotency
Then chỉ có một giao dịch hoàn tiền hiệu lực
And các bước bù còn thiếu tiếp tục theo thứ tự phụ thuộc
And Saga chỉ chuyển sang COMPENSATED sau khi xác minh đủ kết quả
```

### 5.3. Fault injection có kiểm soát

Fault injection phải có phạm vi và điều kiện dừng rõ ràng. Ưu tiên môi trường kiểm thử hoặc sandbox của nhà cung cấp, dữ liệu giả lập và tài khoản không tạo giao dịch tài chính thật. Có thể tiêm lỗi tại ranh giới cụ thể: trước commit, sau commit, trước khi phát sự kiện, khi nhận sự kiện, trong lúc gọi hành động bù hoặc khi worker lưu tiến trình.

Mỗi lần thử cần ghi lại cấu hình lỗi, thời điểm bắt đầu/kết thúc, mã Saga, bước bị tác động và điều kiện phục hồi. Chỉ kết luận một thử nghiệm đạt khi đã xác minh dữ liệu cuối cùng và trạng thái ở tất cả dịch vụ liên quan, không chỉ dựa vào log của thành phần điều phối.

## 6. SLI, SLO và bằng chứng phục hồi

Độ tin cậy của Saga cần được đo bằng kết quả nghiệp vụ và thời gian xử lý. Một số SLI hữu ích:

- Tỷ lệ Saga hoàn tất thành công trong thời hạn nghiệp vụ.
- Tỷ lệ hành động bù hoàn tất thành công, phân biệt lần đầu và sau retry.
- Thời gian từ lúc quyết định bù đến lúc tất cả hành động bù đạt trạng thái đích.
- Số Saga đang chờ bù, số Saga vượt ngưỡng tuổi và thời gian tồn đọng lớn nhất.
- Số lần xử lý trùng bị chặn, số lỗi bù chuyển sang xử lý thủ công và số lần đối soát phát hiện sai lệch.
- Độ trễ hàng đợi và thời gian từ khi dịch vụ phụ thuộc phục hồi đến khi Saga tồn đọng được xử lý xong.

SLO phải gắn với yêu cầu nghiệp vụ. Ví dụ, một loại đơn có thể yêu cầu 99% Saga được giải quyết trong một khoảng thời gian đã thống nhất; một nghiệp vụ hoàn tiền có thể có hạn xử lý riêng theo cam kết với khách hàng. Không chọn ngưỡng tùy ý: xác định từ tác động của việc chậm bù, khả năng của hệ thống phụ thuộc và cam kết dịch vụ.

Khi kiểm thử khôi phục sau sự cố, cần thu thập ít nhất:

| Bằng chứng | Cách sử dụng |
|---|---|
| Bản ghi Saga trước và sau sự cố | Xác định bước cuối cùng đã được lưu bền vững và bước cần tiếp tục |
| Nhật ký giao dịch ở từng dịch vụ | Xác minh commit và hành động bù thực tế, phát hiện tác động trùng |
| Outbox/inbox và trạng thái hàng đợi | Xác định sự kiện bị giữ lại, phát lại hoặc xử lý trùng |
| Thời điểm dịch vụ phục hồi và thời điểm Saga hội tụ | Đo thời gian phục hồi và độ trễ xử lý tồn đọng |
| Đối soát bất biến nghiệp vụ | Chứng minh tiền, hàng, đơn và vận đơn ở trạng thái tương thích |
| Audit log của thao tác thủ công | Truy vết quyết định khi tự động hóa không thể hoàn tất |

**RTO** trong bài toán này có thể được đo từ lúc quy trình phục hồi được kích hoạt đến lúc bộ điều phối và worker có thể tiếp tục xử lý an toàn, hoặc đến lúc dịch vụ nghiệp vụ đạt mức hoạt động đã cam kết. Phải ghi rõ điểm bắt đầu và điều kiện kết thúc để các lần đo có thể so sánh.

**RPO** phản ánh lượng tiến trình đã được xác nhận nhưng có thể mất sau sự cố. Với bản ghi Saga và các chuyển trạng thái quan trọng, hãy xác định rõ dữ liệu nào phải được lưu bền vững trước khi phát lệnh tiếp theo. Sau khi khôi phục, so sánh bản ghi đã xác nhận trước sự cố với bản ghi phục hồi để tìm bước bị mất hoặc sự kiện chưa được phát. Mục tiêu RPO có thể khác nhau theo hệ thống; không mặc định mọi kiến trúc đều có RPO bằng không.

Một bài kiểm thử phục hồi đạt yêu cầu khi hệ thống khôi phục trong ngưỡng RTO đã định, mất dữ liệu không vượt RPO, không tạo tác động nghiệp vụ trùng và cuối cùng đưa mọi Saga liên quan về trạng thái hợp lệ. Nếu một hành động bù cần người xử lý, kết quả phải được ghi nhận là chuyển sang quy trình can thiệp có kiểm soát, không tính nhầm là đã tự động phục hồi hoàn tất.

## 7. Những lỗi thiết kế và kiểm thử thường gặp

- **Coi bù là rollback:** dẫn đến kỳ vọng sai rằng mọi tác động có thể bị xóa. Hãy mô hình hóa hành động nghiệp vụ ngược và trạng thái đích thực tế.
- **Đánh dấu Saga kết thúc ngay khi gửi yêu cầu bù:** việc gửi lệnh không chứng minh dịch vụ đích đã thực hiện. Chỉ xác nhận hoàn tất khi có kết quả đáng tin cậy.
- **Retry mà không có idempotency:** có thể hoàn tiền hai lần, nhả hàng nhiều lần hoặc tạo nhiều yêu cầu hủy.
- **Không lưu tiến trình trước khi gọi dịch vụ:** worker khởi động lại không thể biết bước nào đã commit.
- **Nuốt lỗi sau khi hết retry:** làm Saga bị treo mà không có cảnh báo hoặc đường xử lý tiếp theo.
- **Kiểm thử chỉ trên bộ điều phối:** trạng thái tổng thể có thể đúng trong khi dữ liệu ở dịch vụ đích đã sai. Cần đối chiếu nguồn dữ liệu có thẩm quyền.
- **Không thử trường hợp commit thành công nhưng phản hồi thất lạc:** đây là nguồn phổ biến của xử lý trùng và kết luận sai về trạng thái.
- **Chạy bù song song khi chưa phân tích phụ thuộc:** có thể tạo ra trạng thái không hợp lệ hoặc làm một bước bù mất điều kiện thực hiện.

## 8. Quy trình thực hành

Khi thiết kế hoặc đánh giá một Saga, hãy thực hiện theo trình tự sau:

1. Vẽ các bước tiến, dữ liệu được ghi và tác động bên ngoài của từng bước.
2. Xác định bất biến nghiệp vụ và trạng thái đích sau khi thành công, sau khi bù, cũng như khi bù chưa hoàn tất.
3. Định nghĩa hành động bù, thứ tự phụ thuộc, khóa idempotency và điều kiện xác minh kết quả.
4. Thiết kế bản ghi tiến trình bền vững, retry có giới hạn, cảnh báo và quy trình can thiệp.
5. Tạo ma trận lỗi bao gồm lỗi trước commit, sau commit, timeout, thông điệp trùng, khởi động lại và thất bại của chính bước bù.
6. Chạy thử nghiệm có kiểm soát; đối chiếu trạng thái Saga với dữ liệu ở tất cả dịch vụ tham gia.
7. Đo thời gian xử lý, độ tồn đọng, tỷ lệ bù thành công và kết quả phục hồi so với SLO, RTO/RPO.
8. Lưu bằng chứng đủ để người khác tái hiện và xác minh kết luận.

Một Saga đáng tin cậy không phải là Saga không bao giờ gặp lỗi. Đó là Saga có thể nhận biết chính xác phần việc đã hoàn tất, giữ lại phần việc chưa được bù, thử lại an toàn, chuyển trường hợp không thể tự phục hồi đến đúng người xử lý và chỉ công bố trạng thái cuối khi có bằng chứng nghiệp vụ tương ứng.
