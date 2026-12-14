# Hậu điều kiện và việc kiểm tra tác dụng phụ

**Chương:** Ca kiểm thử và bộ kiểm  
**Học phần:** VALIDATION_TESTING_FUNDAMENTALS

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích hậu điều kiện (postcondition) và phân biệt nó với tiền điều kiện, kết quả trực tiếp, trạng thái cuối và tác dụng phụ.
2. Xác định những thay đổi trạng thái phải xảy ra và những tác động không được phép xảy ra sau một hành động.
3. Thiết kế assertion cho dữ liệu, trạng thái, sự kiện, thông báo, giao dịch và tài nguyên liên quan.
4. Kiểm tra tác dụng phụ đồng bộ và bất đồng bộ, bao gồm số lần, nội dung, thứ tự, thời điểm và tính idempotent.
5. Chọn điểm quan sát phù hợp ở UI, API, database, event, log hoặc hệ thống bên ngoài để thu bằng chứng.
6. Phân biệt hậu điều kiện nghiệp vụ với thao tác cleanup của môi trường kiểm thử.
7. Viết test case và tổ chức test suite để phát hiện cả tác động bị thiếu lẫn tác động ngoài ý muốn.

## 1. Vì sao phải kiểm tra điều xảy ra sau thao tác?

Hãy tưởng tượng người dùng nhấn nút “Đặt hàng”. Giao diện hiển thị thông báo thành công và trả về mã đơn. Nếu test chỉ kiểm tra thông báo đó, nó có thể PASS trong khi:

- Bản ghi đơn hàng chưa được lưu.
- Tồn kho chưa được giữ hoặc bị trừ hai lần.
- Payment Gateway đã thu tiền nhưng đơn vẫn ở trạng thái chờ.
- Email xác nhận được gửi hai lần.
- Một sự kiện OrderCreated bị phát với tổng tiền sai.

Một hành động có thể tạo ra nhiều thay đổi ở những thành phần khác nhau. Vì vậy, test case cần mô tả điều gì phải đúng sau khi hành động hoàn tất và điều gì không được xảy ra.

**Hậu điều kiện (postcondition)** là điều kiện phải đúng sau khi một thao tác, ca sử dụng hoặc kịch bản kết thúc, với giả định các tiền điều kiện và điều kiện thực thi đã được đáp ứng. Hậu điều kiện có thể mô tả kết quả trả về, trạng thái dữ liệu, chuyển trạng thái nghiệp vụ, sự kiện phát ra, thông báo gửi đi hoặc những tác động phải được ngăn chặn.

**Tác dụng phụ (side effect)** là tác động của thao tác ngoài giá trị trả về trực tiếp, thường bao gồm thay đổi trạng thái lưu trữ, gửi thông báo, phát sự kiện, gọi dịch vụ ngoài, ghi audit log hoặc tiêu thụ tài nguyên. Tác dụng phụ có thể được yêu cầu, có thể không mong muốn hoặc có thể là tác động cần được kiểm soát.

Ví dụ, thao tác hủy đơn có kết quả trực tiếp là phản hồi “đã nhận yêu cầu hủy”. Hậu điều kiện nghiệp vụ có thể là đơn chuyển sang CANCELLED nếu đủ điều kiện, reservation được giải phóng và yêu cầu hoàn tiền được tạo đúng một lần. Một tác dụng phụ không mong muốn có thể là gửi email “đơn đã giao” hoặc hoàn tiền hai lần.

Kiểm tra hậu điều kiện giúp xác minh toàn bộ tác động có ý nghĩa của hành động, thay vì chỉ nhìn vào phản hồi ngay trước mắt.

## 2. Tiền điều kiện, hành động, kết quả và hậu điều kiện

Một test case có thể được diễn đạt theo mô hình:

1. **Tiền điều kiện (precondition):** trạng thái phải có trước khi thực hiện.
2. **Hành động (action):** thao tác hoặc sự kiện kích hoạt.
3. **Kết quả trực tiếp (immediate result):** phản hồi mà thao tác trả về ngay.
4. **Hậu điều kiện (postcondition):** trạng thái và tác động phải đúng sau khi xử lý hoàn tất.
5. **Bằng chứng (evidence):** cách quan sát để xác nhận các điều kiện.

| Thành phần | Câu hỏi | Ví dụ hủy đơn |
|---|---|---|
| Tiền điều kiện | Trước khi chạy, hệ thống ở trạng thái nào? | Đơn ở trạng thái CONFIRMED, chưa giao, có reservation tồn kho |
| Hành động | Người dùng hoặc hệ thống làm gì? | Người mua gửi yêu cầu hủy hợp lệ |
| Kết quả trực tiếp | Request nhận phản hồi gì? | API trả yêu cầu hủy đã được tiếp nhận |
| Hậu điều kiện | Sau khi xử lý, điều gì phải đúng? | Đơn CANCELLED, reservation được giải phóng, yêu cầu hoàn tiền được tạo theo chính sách |
| Tác động bị cấm | Điều gì không được xảy ra? | Không phát OrderShipped, không hoàn tiền hai lần, không xóa lịch sử đơn |
| Bằng chứng | Kiểm tra ở đâu? | API, trạng thái đơn, reservation, refund record, event và audit log |

### 2.1. Phản hồi thành công không luôn đồng nghĩa nghiệp vụ đã hoàn tất

Với xử lý bất đồng bộ, API có thể trả 202 Accepted để báo rằng yêu cầu đã được tiếp nhận. Đây không phải bằng chứng rằng mọi tác động phía sau đã hoàn tất.

Ví dụ, API hủy đơn trả 202, sau đó worker xử lý reservation và hoàn tiền. Test cần xác định:

- Hậu điều kiện nào phải đúng ngay sau response?
- Hậu điều kiện nào chỉ đúng sau khi tác vụ nền hoàn tất?
- Trạng thái trung gian hợp lệ là gì?
- Thời hạn chờ và cách xác định kết quả cuối ra sao?

Không được kiểm tra trạng thái cuối ngay lập tức nếu hợp đồng cho phép xử lý bất đồng bộ. Cũng không được đánh dấu PASS chỉ vì request đã được tiếp nhận khi yêu cầu thực tế là đơn phải được hủy và hoàn tiền đúng.

### 2.2. Hậu điều kiện có thể là một tập điều kiện

Một thao tác có thể cần nhiều hậu điều kiện đồng thời:

- Đơn chuyển đúng trạng thái.
- Số tiền không thay đổi ngoài quy tắc.
- Một bản ghi audit được tạo.
- Một sự kiện được phát.
- Không có giao dịch trùng.
- Quyền truy cập của người dùng khác không bị mở rộng.

Test case cần chọn các hậu điều kiện quan trọng theo yêu cầu và rủi ro. Không nên chỉ chọn một assertion dễ thực hiện rồi xem đó là bằng chứng cho toàn bộ hành vi.

## 3. Phân loại hậu điều kiện và tác dụng phụ

Phân loại giúp xác định điểm quan sát và cách kiểm tra.

| Nhóm | Nội dung | Ví dụ |
|---|---|---|
| Kết quả trực tiếp | Giá trị trả về hoặc phản hồi | API trả order ID và trạng thái ACCEPTED |
| Trạng thái nghiệp vụ | Trạng thái của đối tượng sau thao tác | Đơn chuyển từ CONFIRMED sang CANCELLED |
| Trạng thái dữ liệu | Bản ghi, trường, quan hệ hoặc ràng buộc thay đổi | Reservation chuyển từ HELD sang RELEASED |
| Tác động tài chính | Thu tiền, hoàn tiền, ghi nhận công nợ | Tạo đúng một refund theo số tiền còn phải hoàn |
| Sự kiện/message | Event được phát hoặc message được gửi | OrderCancelled được phát với order ID đúng |
| Thông báo | Email, SMS, push hoặc thông báo trong ứng dụng | Người mua nhận email hủy đơn theo mẫu đã duyệt |
| Audit và lịch sử | Ghi lại ai làm gì, khi nào và từ trạng thái nào | Audit record lưu actor, timestamp và lý do |
| Tài nguyên | Khóa, reservation, session, file hoặc quota được cấp/giải phóng | Giải phóng tồn kho đã giữ |
| Bảo mật và quyền | Quyền hoặc khả năng truy cập sau thao tác | Người dùng bị thu hồi quyền sau khi bị vô hiệu hóa |
| Tác động không được phép | Side effect phải vắng mặt | Không gửi email giao hàng khi đơn bị hủy |

Một side effect không tự động là tốt hay xấu. Gửi email xác nhận có thể là tác động được yêu cầu trong hành trình đăng ký; gửi cùng email ba lần là lỗi nếu hợp đồng yêu cầu một lần. Việc đánh giá phải dựa trên căn cứ, không dựa vào suy đoán của người kiểm thử.

## 4. Xác định hậu điều kiện từ yêu cầu

Không nên tự nghĩ ra hậu điều kiện chỉ từ tên nút hoặc thông báo UI. Hãy tìm nguồn căn cứ và phân rã hành vi.

### 4.1. Các nguồn căn cứ

- Yêu cầu nghiệp vụ và acceptance criteria.
- Use case, user story và quy tắc trạng thái.
- API contract và event schema.
- Mô hình dữ liệu, ràng buộc và transaction boundary.
- Chính sách thanh toán, hoàn tiền, thông báo và lưu trữ.
- Quy tắc phân quyền, audit và bảo mật.
- SLA/SLO cho xử lý bất đồng bộ hoặc thông báo.

### 4.2. Đặt câu hỏi cho mỗi hành động

Khi phân tích một hành động, hãy hỏi:

1. Đối tượng nào bị thay đổi?
2. Trạng thái nào phải chuyển và trạng thái nào phải giữ nguyên?
3. Dữ liệu nào được tạo, cập nhật hoặc xóa?
4. Có sự kiện hoặc thông báo nào phải phát?
5. Có dịch vụ ngoài nào được gọi?
6. Tác động nào chỉ được xảy ra tối đa một lần?
7. Nếu bước giữa thất bại, dữ liệu và tác động trước đó được xử lý ra sao?
8. Có audit trail hoặc dấu vết cần lưu không?
9. Có tác động nào tuyệt đối không được xảy ra?
10. Khi nào được xem là hành động hoàn tất?

### 4.3. Viết hậu điều kiện có thể kiểm chứng

Một phát biểu như “đơn được xử lý đúng” chưa đủ cụ thể. Có thể viết:

- Đơn có trạng thái CANCELLED sau khi yêu cầu hủy hoàn tất.
- Reservation của các dòng hàng trong đơn được giải phóng đúng số lượng.
- Nếu đã thu tiền, một refund request với số tiền theo chính sách được tạo.
- Không tồn tại refund thành công thứ hai cho cùng một yêu cầu hủy.
- Không phát event OrderShipped.
- Audit record lưu actor và thời điểm hủy.

Mỗi phát biểu nên xác định đối tượng, điều kiện, giá trị hoặc giới hạn và thời điểm cần đạt. Nếu hậu điều kiện phụ thuộc tác vụ nền, cần ghi deadline hoặc điều kiện hoàn tất.

## 5. So sánh trạng thái trước và sau

Một cách thực tế để kiểm tra hậu điều kiện là ghi nhận trạng thái trước thao tác, thực hiện hành động, sau đó so sánh trạng thái cuối.

### 5.1. State delta

**State delta** là phần thay đổi giữa trạng thái trước và sau. Với một đơn hàng, có thể so sánh:

| Thuộc tính | Trước | Sau mong đợi |
|---|---|---|
| Order status | CONFIRMED | CANCELLED |
| Payment status | CAPTURED | REFUND_PENDING hoặc trạng thái theo chính sách |
| Reserved quantity | 2 | 0 hoặc đã giải phóng đúng 2 |
| Refund records | 0 | 1 yêu cầu hoàn tiền |
| Cancellation audit | Chưa có | 1 bản ghi với actor và timestamp |
| Shipment event | Chưa có | Vẫn không có |

Không chỉ kiểm tra các trường dự kiến đổi. Một số trường phải giữ nguyên, ví dụ order ID, lịch sử giao dịch, chủ sở hữu đơn và thông tin đối soát. Việc kiểm tra các giá trị không đổi giúp phát hiện side effect ngoài ý muốn.

### 5.2. Kiểm tra bất biến

Một bất biến (invariant) phải được giữ trước và sau thao tác hoặc trong mọi trạng thái hợp lệ.

Ví dụ:

- Tổng số tiền đã hoàn không vượt quá số tiền đã thu.
- Một đơn không thể vừa CANCELLED vừa SHIPPED.
- Số lượng tồn kho không âm.
- Một idempotency key không tạo nhiều giao dịch thu tiền thành công.
- Người dùng không thể thay đổi dữ liệu thuộc tài khoản khác.

Một test có thể xác minh state delta cụ thể và bất biến liên quan. Nếu chỉ kiểm tra trường status mà bỏ qua bất biến tài chính, test có thể PASS trong khi hệ thống tạo refund sai.

### 5.3. Snapshot cần có phạm vi

Không nhất thiết chụp toàn bộ database trước và sau mỗi test. Hãy chọn các bản ghi, trường, quan hệ và event liên quan đến hành động. Snapshot quá rộng dễ tạo assertion mong manh và làm test phụ thuộc chi tiết không thuộc hợp đồng.

## 6. Kiểm tra tác dụng phụ dự kiến

Side effect thường nằm ngoài response trực tiếp. Cần xác định chúng có xảy ra đúng không.

### 6.1. Kiểm tra việc tạo bản ghi hoặc cập nhật dữ liệu

Ví dụ sau khi tạo đơn:

- Có đúng một đơn được tạo cho thao tác.
- Chủ sở hữu và dòng sản phẩm đúng.
- Tổng tiền, tiền giảm và phí chính xác.
- Trạng thái ban đầu phù hợp.
- Quan hệ giữa đơn và giao dịch được liên kết đúng.

Tránh chỉ kiểm tra số lượng bản ghi tăng thêm nếu không xác minh nội dung. Một bản ghi sai vẫn có thể làm assertion count PASS.

### 6.2. Kiểm tra event và message

Với event, kiểm tra:

- Event type đúng.
- Entity ID và correlation ID đúng.
- Payload tuân thủ schema.
- Phiên bản schema tương thích.
- Sự kiện phát đúng thời điểm theo hợp đồng.
- Số lần phát phù hợp.
- Không phát sự kiện thuộc trạng thái khác.

Ví dụ, khi đơn chuyển PAID, event OrderPaid phải chứa order ID và payment reference đúng. Nếu gateway trả PENDING, không được phát OrderPaid.

### 6.3. Kiểm tra thông báo

Với email, SMS hoặc push, không chỉ kiểm tra rằng có một yêu cầu gửi. Cần xác minh:

- Người nhận đúng.
- Loại thông báo đúng với trạng thái.
- Nội dung và dữ liệu cá nhân được phép hiển thị đúng.
- Không gửi trùng ngoài chính sách.
- Không gửi khi điều kiện nghiệp vụ chưa đạt.
- Thời điểm gửi nằm trong ngưỡng đã thống nhất.

Trong test, nên dùng mailbox/sandbox hoặc notification sink chuyên dụng. Không gửi thông báo thử tới khách hàng thật.

### 6.4. Kiểm tra tác động tài nguyên

Một thao tác có thể tạo hoặc giải phóng:

- Reservation tồn kho.
- Lock hoặc lease.
- Session và token.
- File, bản export hoặc object storage.
- Hạn mức sử dụng hoặc quota.
- Job trong hàng đợi.

Kiểm tra cả việc cấp phát và giải phóng. Ví dụ, khi hủy đặt chỗ, reservation phải được giải phóng theo chính sách; nếu không, tài nguyên có thể bị giữ mãi.

## 7. Kiểm tra tác dụng phụ không mong muốn

Một phần quan trọng của hậu điều kiện là xác minh những gì **không được xảy ra**.

### 7.1. Negative assertion

Negative assertion kiểm tra sự vắng mặt của một tác động, ví dụ:

- Không tạo đơn nếu validation thất bại.
- Không trừ tồn kho nếu thanh toán bị từ chối và quy tắc yêu cầu không giữ hàng.
- Không gửi email giao hàng khi đơn mới chỉ được tạo.
- Không phát OrderPaid khi giao dịch PENDING.
- Không tạo refund lần hai khi callback bị gửi lặp.
- Không để người dùng không có quyền đọc dữ liệu.

Negative assertion thường khó hơn kiểm tra một giá trị hiện hữu. Không thấy bản ghi ngay sau thao tác chưa chứng minh rằng bản ghi sẽ không xuất hiện sau vài giây do tác vụ bất đồng bộ.

### 7.2. Xác định cửa sổ quan sát

Để kết luận một side effect không xảy ra, cần biết:

- Hệ thống có thể phát tác động trễ trong bao lâu?
- Event hoặc job được xử lý bất đồng bộ hay không?
- Nguồn quan sát có độ trễ hoặc eventual consistency không?
- Deadline nào được hợp đồng/SLO cho phép?
- Có cần kiểm tra cả queue, database và provider sandbox không?

Ví dụ, nếu email có thể được gửi trong vòng 60 giây, test không nên kiểm tra “không có email” ngay sau 100 mili giây rồi PASS. Hãy chờ hết cửa sổ được quy định hoặc kiểm tra trạng thái hàng đợi theo cơ chế có thể quan sát.

### 7.3. Không thể chứng minh sự vắng mặt tuyệt đối bằng một lần quan sát

Một test chỉ chứng minh rằng side effect không được quan sát trong phạm vi nguồn và khoảng thời gian đã kiểm tra. Báo cáo cần nêu giới hạn này. Với tác động rủi ro cao, cần thêm cơ chế kiểm soát như idempotency constraint, unique key, audit, reconciliation hoặc monitoring.

## 8. Tính nhất quán khi nhiều tác dụng phụ cùng xảy ra

Một hành động có thể cập nhật nhiều hệ thống. Không phải mọi bước đều hoàn tất trong cùng một transaction.

### 8.1. Atomicity và tính nhất quán nghiệp vụ

Ví dụ tạo đơn hàng có thể gồm:

1. Tạo order record.
2. Giữ tồn kho.
3. Tạo payment intent.
4. Phát OrderCreated.

Nếu bước 3 thất bại sau khi bước 1 và 2 thành công, hệ thống phải có quy tắc phục hồi: rollback, giải phóng reservation, giữ đơn ở trạng thái chờ hoặc cho phép retry. Expected cần xuất phát từ thiết kế và yêu cầu đã thống nhất.

Test nên kiểm tra trạng thái sau lỗi một phần, không chỉ kiểm tra happy path. Những câu hỏi quan trọng:

- Có bản ghi mồ côi không?
- Reservation có bị giữ quá hạn không?
- Retry có tạo bản ghi/giao dịch trùng không?
- Event đã phát có phản ánh trạng thái thật không?
- Có cơ chế bù trừ (compensation) không?

### 8.2. Eventual consistency

Một số hệ thống cập nhật các thành phần theo thời gian. Ngay sau khi ghi đơn, read model hoặc lịch sử người dùng có thể chưa cập nhật. Test phải phân biệt:

- Trạng thái trung gian được phép.
- Trạng thái cuối bắt buộc.
- Deadline để đạt trạng thái cuối.
- Trạng thái lỗi nếu vượt deadline.

Không nên dùng assertion tức thời cho dữ liệu được thiết kế cập nhật bất đồng bộ, nhưng cũng không được chờ vô hạn hoặc chấp nhận trạng thái cuối sai.

### 8.3. Outbox, retry và idempotency

Một hệ thống có thể lưu event vào outbox trong cùng transaction với thay đổi dữ liệu, rồi publisher gửi event sau. Test có thể xác minh:

- Thay đổi nghiệp vụ và outbox record cùng được ghi hoặc cùng thất bại theo thiết kế.
- Publisher gửi event đúng payload.
- Retry không làm mất event.
- Consumer xử lý event lặp mà không lặp side effect.
- Trạng thái cuối vẫn nhất quán.

Idempotency đặc biệt quan trọng với thanh toán, tạo đơn, gửi thông báo và webhook. Khi một request hoặc event được nhận lặp, hệ thống cần cho kết quả tương đương với một lần xử lý theo hợp đồng.

## 9. Kiểm tra side effect theo cấp độ

Không phải cấp độ nào cũng cần kiểm tra cùng một cách.

| Cấp độ | Cách kiểm tra phù hợp | Ví dụ |
|---|---|---|
| Unit | Kiểm tra giá trị trả về, collaborator được gọi đúng và không gọi khi không đủ điều kiện | Hàm validation không yêu cầu gửi email nếu dữ liệu không hợp lệ |
| Component | Fake/spy để kiểm tra tương tác và trạng thái của module | Order component phát đúng event khi chuyển PAID |
| Integration | Kiểm tra dữ liệu, transaction, queue hoặc adapter thực | Một order tạo đúng outbox event và reservation |
| System/E2E | Kiểm tra kết quả nghiệp vụ và tác động quan sát được xuyên hệ thống | Người mua nhận đúng trạng thái đơn, không có charge trùng |
| Acceptance | Xác minh hậu điều kiện theo nhu cầu người dùng và tiêu chí chấp nhận | Hủy đăng ký khóa học giải phóng chỗ theo chính sách |

### 9.1. Test double không phải bằng chứng cho side effect thật

Spy có thể chứng minh một hàm gửi email được gọi với người nhận và nội dung dự kiến trong unit test. Nó không chứng minh provider thật đã nhận hoặc gửi email. Cần contract/integration test với sandbox nếu rủi ro yêu cầu xác minh adapter và giao thức.

### 9.2. Tránh kiểm tra quá sâu chi tiết nội bộ

Không nên yêu cầu một test E2E biết tên bảng hoặc private method nếu đó không phải hợp đồng cần kiểm tra. Kiểm tra qua API, giao diện, event hoặc trạng thái nghiệp vụ có ý nghĩa sẽ bền vững hơn. Truy vấn dữ liệu nội bộ có thể cần thiết để xác minh bất biến, nhưng nên giới hạn vào điểm quan sát được thiết kế cho kiểm thử.

## 10. Thiết kế test case với hậu điều kiện

### 10.1. Mẫu test case

| Trường | Nội dung cần ghi |
|---|---|
| ID / tên | Mã duy nhất và hành vi được kiểm tra |
| Mục tiêu | Rủi ro hoặc quy tắc cần xác minh |
| Căn cứ | Requirement, AC, contract và phiên bản |
| Tiền điều kiện | Trạng thái ban đầu, quyền, dữ liệu và dependency |
| Hành động | Bước thao tác hoặc request/event |
| Kết quả trực tiếp | Response hoặc phản hồi ngay |
| Hậu điều kiện dương | Trạng thái/tác động phải xuất hiện |
| Hậu điều kiện âm | Trạng thái/tác động không được xuất hiện |
| Cửa sổ hoàn tất | Thời điểm hoặc deadline cần đạt |
| Điểm quan sát | UI, API, DB, event, audit, provider sandbox |
| Bằng chứng | ID, log, trace, response và trạng thái |
| Cleanup | Cách dọn dữ liệu thử sau khi giữ bằng chứng |

### 10.2. Ví dụ test case: hủy đơn đã thanh toán

Giả sử chính sách đã xác nhận:

- Đơn CONFIRMED chưa giao có thể được hủy.
- Nếu đã thu tiền, hệ thống tạo một yêu cầu hoàn tiền toàn bộ.
- Đơn chuyển CANCELLED khi yêu cầu hủy được chấp nhận.
- Tồn kho được giải phóng theo chính sách.
- Email hủy đơn được gửi một lần qua sandbox.

| Thuộc tính | Nội dung |
|---|---|
| ID | ORD-CANCEL-006 |
| Mục tiêu | Xác minh hậu điều kiện và side effect khi hủy đơn đã thanh toán |
| Tiền điều kiện | Đơn CONFIRMED, payment CAPTURED, reservation đang HELD, chưa giao |
| Hành động | Chủ đơn gửi yêu cầu hủy |
| Kết quả trực tiếp | API trả trạng thái yêu cầu được tiếp nhận |
| Hậu điều kiện dương | Đơn CANCELLED; một refund request đúng số tiền; reservation RELEASED; audit ghi actor và thời điểm; email sandbox được gửi |
| Hậu điều kiện âm | Không phát OrderShipped; không có refund thứ hai; không xóa lịch sử đơn |
| Cửa sổ hoàn tất | Theo SLA xử lý hủy và thông báo đã quy định |
| Bằng chứng | Order ID, refund ID, reservation ID, event ID, email sandbox ID, trace ID |
| Cleanup | Đóng dữ liệu thử và giao dịch sandbox theo quy trình |

### 10.3. Các assertion nên tách theo ý nghĩa

Thay vì viết một assertion chung “cancel succeeded”, hãy kiểm tra:

1. Trạng thái đơn đã đạt CANCELLED.
2. Refund request tồn tại đúng một lần và có amount chính xác.
3. Reservation được giải phóng đúng số lượng.
4. Audit record có actor và timestamp.
5. Notification được gửi đúng người nhận đúng một lần.
6. Không có shipment event hoặc side effect trái quy tắc.

Nếu một assertion thất bại, báo cáo sẽ chỉ ra hậu điều kiện nào không đạt. Điều này giúp triage và sửa lỗi dễ hơn.

## 11. Ví dụ khác: cập nhật hồ sơ người dùng

Không phải side effect nào cũng liên quan tiền hoặc giao dịch. Với thao tác đổi địa chỉ email:

**Tiền điều kiện**

- Người dùng đã đăng nhập.
- Email mới chưa thuộc tài khoản khác.
- Người dùng có thể hoàn tất bước xác minh theo chính sách.

**Hành động**

- Người dùng yêu cầu đổi email sang địa chỉ mới.

**Hậu điều kiện dương**

- Email mới ở trạng thái PENDING_VERIFICATION cho đến khi xác minh thành công.
- Email cũ vẫn được dùng để đăng nhập trong thời gian chờ nếu chính sách quy định.
- Một verification message được tạo cho địa chỉ mới.
- Audit ghi nhận yêu cầu đổi email mà không lưu token bí mật dạng rõ.

**Hậu điều kiện âm**

- Không thay email chính thức trước khi xác minh nếu chính sách yêu cầu xác minh trước.
- Không gửi thông báo xác minh tới một địa chỉ khác.
- Không làm thay đổi mật khẩu, role hoặc session ngoài quy tắc.
- Không tiết lộ token xác minh trong log.

**Sau khi xác minh**

- Email chính thức chuyển sang địa chỉ mới.
- Token cũ không còn dùng được.
- Session hoặc thông tin bảo mật được cập nhật theo chính sách.
- Audit lưu kết quả xác minh.

Ví dụ này cho thấy hậu điều kiện có thể thay đổi theo giai đoạn. Test cần xác định rõ trạng thái sau yêu cầu và trạng thái sau khi xác minh, không gộp chúng thành một bước.

## 12. Phân biệt hậu điều kiện với cleanup

Cleanup là thao tác khôi phục hoặc dọn dữ liệu thử sau khi test hoàn tất. Nó phục vụ môi trường kiểm thử, không phải hậu điều kiện nghiệp vụ của hành động được kiểm tra.

| Nội dung | Hậu điều kiện nghiệp vụ | Cleanup của test |
|---|---|---|
| Mục tiêu | Xác minh sản phẩm đã thực hiện đúng hành vi | Trả môi trường về trạng thái có thể dùng lại |
| Thời điểm | Sau hành động theo hợp đồng | Sau khi đã thu bằng chứng |
| Ví dụ | Đơn được tạo, thanh toán đúng, tồn kho giữ đúng | Hủy đơn test hoặc reset dữ liệu sau kiểm tra |
| Nguồn quyết định | Requirement, policy, contract | Quy trình test data/environment |
| Có được dùng để thay expected không? | Không | Không |

Không được cleanup trước khi xác minh hậu điều kiện. Ví dụ, nếu test xóa đơn ngay sau khi API trả thành công rồi chỉ kiểm tra rằng đơn không còn, nó đã phá mất bằng chứng cần thiết.

### 12.1. Cleanup phải an toàn và có thể chạy khi test thất bại

- Giữ lại ID và bằng chứng trước khi dọn.
- Dùng dữ liệu riêng theo test run.
- Dùng fixture teardown hoặc finally để dọn khi assertion thất bại.
- Không xóa dữ liệu dùng chung của test khác.
- Với giao dịch tài chính hoặc thông báo, chỉ cleanup qua sandbox/cơ chế được phép.
- Nếu cleanup thất bại, ghi nhận riêng để tránh che giấu kết quả test ban đầu.

### 12.2. Một số dữ liệu không thể hoàn tác đơn giản

Email đã gửi, webhook đã nhận hoặc audit record có thể không thể xóa. Khi đó, dùng sink/sandbox, đánh dấu dữ liệu thử, hoặc thiết kế test sao cho side effect được cô lập. Không giả định mọi tác động đều có thể rollback.

## 13. Tổ chức test suite theo hậu điều kiện

Một test suite tốt nhóm các test theo hành vi hoặc rủi ro để dễ hiểu, chạy và bảo trì.

### 13.1. Nhóm theo hành vi nghiệp vụ

Ví dụ suite Order Cancellation:

- Hủy đơn chưa thanh toán.
- Hủy đơn đã thanh toán.
- Không cho hủy đơn đã giao.
- Hủy đơn với reservation đã hết hạn.
- Retry yêu cầu hủy.
- Callback refund đến lặp.
- Thông báo hủy được gửi đúng một lần.

Mỗi test kiểm tra một nhánh hoặc tổ hợp có ý nghĩa. Không nên tạo một test duy nhất chứa mọi trạng thái và nhiều nhánh điều kiện khó đọc.

### 13.2. Nhóm theo side effect

Có thể tổ chức thêm các nhóm kiểm tra:

- Persistence: dữ liệu tạo/cập nhật/xóa.
- Events: event type, payload, số lần và thứ tự.
- Notifications: người nhận, nội dung, số lần, thời điểm.
- Financial: charge/refund và đối soát.
- Resources: reservation, lock, quota và session.
- Audit/security: actor, quyền và dấu vết.

Nhóm theo side effect giúp tìm khoảng trống, nhưng cần giữ liên kết tới hành trình và requirement để tránh tạo test rời rạc không rõ mục tiêu.

### 13.3. Phân tầng chạy suite

| Nhóm | Ví dụ | Nhịp chạy |
|---|---|---|
| Fast unit/component | Hậu điều kiện logic và tương tác với fake/spy | Mỗi thay đổi nhỏ |
| Integration | Persistence, transaction, outbox, queue | CI theo thay đổi liên quan |
| E2E/acceptance | Hành trình và kết quả nghiệp vụ xuyên hệ thống | Pull request smoke, staging hoặc trước phát hành |
| Reliability/async | Retry, duplicate, timeout, eventual consistency | Theo rủi ro và lịch kiểm thử |

Không cần chạy mọi test ở mọi lần commit. Nhưng các test quan trọng phải có nhịp chạy và tiêu chí phát hành rõ ràng.

## 14. Những lỗi thường gặp khi kiểm tra hậu điều kiện

| Cách làm chưa tốt | Hệ quả | Cách cải thiện |
|---|---|---|
| Chỉ kiểm tra response 200 | Bỏ sót dữ liệu hoặc side effect sai | Kiểm tra trạng thái và tác động theo hợp đồng |
| Chỉ kiểm tra một trường status | Có thể bỏ sót refund, tồn kho, event hoặc audit | Liệt kê hậu điều kiện dương và âm |
| Kiểm tra side effect ngay lập tức | Báo lỗi giả với xử lý bất đồng bộ | Chờ theo điều kiện và deadline |
| Không kiểm tra tác động bị cấm | Có thể phát sinh email, charge hoặc event sai | Thêm negative assertion có cửa sổ quan sát |
| Dùng mock để kết luận provider thật đã chạy | Bằng chứng chỉ phản ánh mock | Bổ sung contract/sandbox/integration test |
| Cleanup trước khi thu bằng chứng | Mất trạng thái cần kiểm tra | Xác minh và lưu artifact trước cleanup |
| Không kiểm tra số lần side effect | Có thể gửi/trừ/hoàn tiền lặp | Kiểm tra count, idempotency key và entity liên quan |
| Dựa vào một bảng DB duy nhất | Có thể bỏ sót event hoặc tác động ngoài hệ thống | Chọn điểm quan sát theo bất biến và kiến trúc |
| Assertion quá sâu vào chi tiết nội bộ | Test dễ vỡ khi refactor | Ưu tiên hợp đồng và trạng thái nghiệp vụ |
| Không ghi thời điểm hoàn tất | Không đánh giá được SLA hoặc độ trễ | Ghi timestamp và deadline |

## 15. Checklist thiết kế và thực thi

### Trước khi viết test

- [ ] Đã xác định tiền điều kiện và hành động.
- [ ] Expected và hậu điều kiện có căn cứ rõ ràng.
- [ ] Đã liệt kê trạng thái phải đổi và trạng thái phải giữ nguyên.
- [ ] Đã xác định side effect dự kiến và side effect bị cấm.
- [ ] Đã xác định điểm quan sát và test oracle.
- [ ] Đã làm rõ xử lý đồng bộ/bất đồng bộ và deadline.

### Khi thực thi

- [ ] Ghi trạng thái trước thao tác.
- [ ] Thực hiện hành động đúng dữ liệu và quyền.
- [ ] Kiểm tra kết quả trực tiếp.
- [ ] Kiểm tra state delta và bất biến.
- [ ] Kiểm tra số lần, nội dung và thứ tự side effect.
- [ ] Kiểm tra negative assertion trong cửa sổ quan sát phù hợp.
- [ ] Lưu bằng chứng trước cleanup.

### Sau khi thực thi

- [ ] Phân loại PASS/FAIL/BLOCKED/INCONCLUSIVE.
- [ ] Ghi rõ hậu điều kiện nào đạt/chưa đạt.
- [ ] Tạo defect nếu có sai lệch.
- [ ] Cleanup an toàn và không ảnh hưởng test khác.
- [ ] Ghi giới hạn quan sát và rủi ro còn lại.

## 16. Bài tập vận dụng

### Bài tập 1 — Hậu điều kiện cho thao tác chuyển tiền

**Tình huống:** Người dùng chuyển 500.000 đồng từ tài khoản A sang tài khoản B. Hãy nêu tiền điều kiện, hậu điều kiện dương và hậu điều kiện âm.

**Gợi ý đáp án:**

Tiền điều kiện: tài khoản A hoạt động, người dùng có quyền, số dư đủ, tài khoản B hợp lệ, hạn mức cho phép.

Hậu điều kiện dương:

- Một giao dịch chuyển tiền có ID duy nhất được ghi nhận.
- Số dư A giảm 500.000 đồng và số dư B tăng 500.000 đồng theo quy tắc phí.
- Hai bút toán có cùng tham chiếu giao dịch và nhất quán.
- Audit ghi actor, thời điểm và tài khoản liên quan.
- Thông báo được tạo theo chính sách.

Hậu điều kiện âm:

- Không ghi nợ hai lần khi request retry.
- Không tạo giao dịch thành công nếu số dư không đủ.
- Không làm thay đổi tài khoản C không liên quan.
- Không để chỉ ghi nợ A mà không có cơ chế xử lý tương ứng cho B.

### Bài tập 2 — Kiểm tra tác động bất đồng bộ

**Tình huống:** API tạo tài khoản trả 202. Email xác minh được gửi bởi worker nền trong vòng 30 giây. Hãy xác định kết quả trực tiếp, hậu điều kiện và cách kiểm tra.

**Gợi ý đáp án:**

- Kết quả trực tiếp: request được tiếp nhận, trả registration ID hoặc trạng thái PENDING.
- Hậu điều kiện: tài khoản ở trạng thái chờ xác minh; một verification message được tạo/gửi tới email đúng; token có thời hạn và chưa được sử dụng.
- Negative assertion: không đánh dấu tài khoản VERIFIED trước khi xác minh; không gửi email tới địa chỉ khác; không lộ token trong log.
- Cách kiểm tra: chờ email sandbox theo deadline, xác minh recipient/template/token metadata; kiểm tra trạng thái tài khoản trước và sau khi dùng token.

### Bài tập 3 — Phát hiện test chỉ kiểm tra kết quả trực tiếp

**Tình huống:** Test hủy đơn chỉ xác nhận API trả 200. Hãy liệt kê ít nhất sáu hậu điều kiện hoặc side effect cần xem xét.

**Gợi ý đáp án:**

- Đơn chuyển sang CANCELLED.
- Reservation được giải phóng.
- Refund request được tạo nếu đơn đã thu tiền.
- Không có refund trùng.
- Event OrderCancelled được phát đúng payload.
- Không phát OrderShipped.
- Email hủy được gửi đúng người nhận theo chính sách.
- Audit record ghi actor và thời điểm.
- Lịch sử đơn vẫn còn truy cập được theo quyền.

### Bài tập 4 — Cleanup hay hậu điều kiện?

**Tình huống:** Test tạo đơn thành công, sau đó xóa đơn ngay lập tức rồi kiểm tra rằng không còn bản ghi đơn. Test báo PASS.

**Gợi ý đáp án:**

Test đã kiểm tra cleanup thay vì hậu điều kiện tạo đơn. Cần xác minh đơn được tạo đúng, dữ liệu và side effect liên quan đạt, lưu bằng chứng rồi mới cleanup. Kết quả cleanup nên được báo riêng.

## 17. Câu hỏi tự kiểm tra

**Câu 1.** Hậu điều kiện là gì?  
**Đáp án:** Điều kiện phải đúng sau một hành động hoặc kịch bản, dựa trên tiền điều kiện và quy tắc đã xác định.

**Câu 2.** Vì sao response HTTP 202 không chứng minh một tác vụ nền đã hoàn tất?  
**Đáp án:** 202 thường chỉ xác nhận yêu cầu đã được tiếp nhận; xử lý và side effect có thể diễn ra sau đó.

**Câu 3.** Tác dụng phụ có luôn là lỗi không?  
**Đáp án:** Không. Side effect có thể là kết quả được yêu cầu; lỗi nằm ở việc tác động sai, thiếu, thừa, sai thời điểm hoặc sai số lần.

**Câu 4.** Negative assertion cần chú ý điều gì?  
**Đáp án:** Cần xác định nguồn quan sát, cửa sổ thời gian và độ trễ bất đồng bộ; không thấy tác động ngay lập tức chưa chứng minh nó sẽ không xuất hiện.

**Câu 5.** Cleanup khác hậu điều kiện thế nào?  
**Đáp án:** Hậu điều kiện xác minh hành vi sản phẩm; cleanup khôi phục hoặc dọn môi trường sau khi đã thu bằng chứng.

**Câu 6.** Vì sao cần kiểm tra idempotency khi retry?  
**Đáp án:** Để bảo đảm request/event lặp không tạo side effect trùng như charge, refund, đơn hàng hoặc thông báo.

**Câu 7.** Có thể dùng spy trong unit test để chứng minh email provider thật đã gửi email không?  
**Đáp án:** Không. Spy chỉ chứng minh lời gọi trong phạm vi test double; cần kiểm tra adapter/provider bằng contract hoặc sandbox nếu cần.

## Ghi nhớ

Một test case đầy đủ không dừng ở phản hồi trực tiếp. Nó xác định **tiền điều kiện, hành động, hậu điều kiện dương, hậu điều kiện âm và bằng chứng quan sát**. Hãy kiểm tra trạng thái trước/sau, bất biến, dữ liệu, event, thông báo, audit, tài nguyên và tác động bên ngoài theo rủi ro.

Với xử lý bất đồng bộ, cần phân biệt trạng thái tiếp nhận với trạng thái hoàn tất và chờ theo deadline có căn cứ. Kiểm tra sự vắng mặt của side effect phải có cửa sổ quan sát và giới hạn rõ. Thu bằng chứng trước khi cleanup; không để thao tác dọn dữ liệu thay thế việc xác minh hành vi. Khi thiết kế test suite, nhóm các trường hợp theo hành vi và tác động để dễ chạy, chẩn đoán và bảo trì.
