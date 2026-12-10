# Chuẩn bị dữ liệu có trạng thái và bất biến nghiệp vụ rõ ràng

Kiểm thử độ tin cậy không chỉ cần dữ liệu đủ lớn để tạo tải. Dữ liệu còn phải có trạng thái nghiệp vụ hợp lệ, quan hệ nhất quán giữa các thành phần và điều kiện chuyển trạng thái có thể kiểm chứng. Nếu bộ dữ liệu chỉ gồm những bản ghi độc lập, không có giao dịch đang xử lý, không có message chờ tiêu thụ hoặc không có ràng buộc giữa các dịch vụ, bài kiểm thử có thể bỏ sót lỗi mất dữ liệu, tạo trùng, sai thứ tự và trạng thái nửa hoàn tất sau timeout, retry hoặc failover.

Bài học này thuộc module `VALIDATION_TESTING_TYPE_RELIABILITY_TEST`, tập trung vào mục tiêu SLI/SLO, kiểm thử chạy dài hạn, fault injection, failover và khả năng khôi phục sau sự cố. Mục tiêu là chuẩn bị dữ liệu phản ánh vòng đời nghiệp vụ, xác định các bất biến cần được giữ trong mọi tình huống, xây dựng nguồn đối chiếu độc lập và xác minh dữ liệu sau khi hệ thống gặp lỗi hoặc được khôi phục.

## 1. Vì sao dữ liệu cần có trạng thái nghiệp vụ rõ ràng?

Một bản ghi trong hệ thống thường trải qua nhiều trạng thái. Đơn hàng có thể được tạo, chờ thanh toán, đã thanh toán, đang chuẩn bị, đã giao hoặc bị hủy. Message có thể đang chờ, đang được xử lý, đã xác nhận hoặc được đưa vào dead-letter queue. Một tài khoản có thể đang hoạt động, bị khóa hoặc chờ xác minh.

Các trạng thái này quyết định thao tác nào được phép thực hiện tiếp theo. Nếu dữ liệu thử nghiệm chỉ chứa bản ghi ở trạng thái cuối cùng, nhóm khó kiểm tra những thời điểm có rủi ro cao như:

- Giao dịch đã ghi vào database nhưng message chưa được phát.
- Message đã được consumer nhận nhưng kết quả xử lý chưa commit.
- Thanh toán đã được xác nhận ở nhà cung cấp nhưng dịch vụ đơn hàng chưa cập nhật trạng thái.
- Client bị timeout sau khi server hoàn tất thao tác và gửi lại cùng yêu cầu.
- Failover xảy ra khi replica chưa nhận đủ dữ liệu mới.
- Khôi phục backup đưa các dịch vụ liên quan về những mốc dữ liệu khác nhau.

Dữ liệu có trạng thái giúp tạo đúng điều kiện cho các tình huống đó. Nhóm có thể chủ động đặt một giao dịch ở giữa quy trình, gây lỗi tại một ranh giới cụ thể rồi kiểm tra hệ thống có tiếp tục đúng hay không.

## 2. Bất biến nghiệp vụ là gì?

**Bất biến nghiệp vụ (business invariant)** là một điều kiện phải luôn đúng đối với dữ liệu hoặc hành vi của quy trình, kể cả khi hệ thống xử lý đồng thời, retry, gặp lỗi, chuyển đổi bản sao hoặc khôi phục. Bất biến mô tả điều mà nghiệp vụ không được phép vi phạm; nó không phụ thuộc vào một cách triển khai cụ thể.

Ví dụ với dịch vụ đặt hàng:

- Một yêu cầu tạo đơn có cùng idempotency key chỉ tạo tối đa một đơn hàng nghiệp vụ.
- Tổng tiền đơn hàng phải bằng tổng giá trị các dòng hàng cộng phí và thuế theo quy tắc đã xác định.
- Một đơn đã hủy không được chuyển sang trạng thái đã giao nếu không có quy trình mở lại hợp lệ.
- Số lượng tồn kho được giữ hoặc trừ không được vượt số lượng có thể bán theo chính sách tồn kho.
- Một giao dịch thanh toán đã được xác nhận không được biến mất khỏi lịch sử đối soát.
- Mỗi message nghiệp vụ được xử lý theo chính sách giao nhận đã thiết kế; việc phát lại không được gây tác dụng phụ trùng.

Bất biến khác với một ví dụ dữ liệu cụ thể. “Đơn hàng ORD-100 có tổng tiền 500.000 đồng” là dữ liệu của một trường hợp. “Tổng tiền của mọi đơn phải khớp với các dòng hàng, thuế và phí theo quy tắc tính tiền” là bất biến có thể áp dụng cho nhiều trường hợp.

### 2.1. Phân biệt bất biến với trạng thái và chuyển trạng thái

- **Trạng thái** mô tả tình trạng hiện tại của một đối tượng, ví dụ `PENDING_PAYMENT`.
- **Chuyển trạng thái** mô tả một thay đổi được phép, ví dụ `PENDING_PAYMENT` sang `PAID` khi có xác nhận thanh toán hợp lệ.
- **Bất biến** là điều kiện phải đúng trước, trong hoặc sau các chuyển trạng thái, ví dụ tổng tiền không đổi sau khi thanh toán đã được xác nhận và mọi giao dịch thanh toán phải có mã tham chiếu duy nhất.

Một trạng thái hợp lệ không tự bảo đảm toàn bộ dữ liệu hợp lệ. Đơn hàng có thể mang trạng thái `PAID` nhưng không có giao dịch thanh toán tương ứng; đây là vi phạm bất biến liên kết giữa đơn và thanh toán.

## 3. Xây dựng mô hình trạng thái và quy tắc chuyển đổi

Trước khi tạo fixture, cần mô tả vòng đời của đối tượng nghiệp vụ. Với mỗi trạng thái, xác định điều kiện vào trạng thái, thao tác được phép, sự kiện phát sinh và trạng thái tiếp theo hợp lệ.

Ví dụ mô hình đơn hàng đơn giản:

```mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> PENDING_PAYMENT: Xác nhận đơn
    PENDING_PAYMENT --> PAID: Thanh toán thành công
    PENDING_PAYMENT --> PAYMENT_FAILED: Thanh toán thất bại
    PAYMENT_FAILED --> PENDING_PAYMENT: Thử lại hợp lệ
    PAID --> PROCESSING: Bắt đầu xử lý
    PROCESSING --> SHIPPED: Bàn giao vận chuyển
    SHIPPED --> DELIVERED: Xác nhận giao hàng
    DRAFT --> CANCELLED: Hủy đơn
    PENDING_PAYMENT --> CANCELLED: Hủy theo chính sách
    PAYMENT_FAILED --> CANCELLED: Hủy đơn
```

Đây là mô hình minh họa. Trạng thái thực tế cần dựa trên quy tắc của sản phẩm, chẳng hạn có thể cho phép hoàn tiền sau `PAID`, xử lý giao hàng thất bại hoặc mở lại đơn đã hủy theo quyền đặc biệt.

Với mỗi chuyển trạng thái, ghi rõ:

1. Trạng thái nguồn và trạng thái đích.
2. Điều kiện tiên quyết, quyền và dữ liệu bắt buộc.
3. Thao tác ghi dữ liệu và ranh giới transaction.
4. Sự kiện hoặc message được phát ra.
5. Hành vi khi timeout, retry hoặc nhận message trùng.
6. Bất biến cần đúng sau khi hoàn tất.
7. Cách phục hồi nếu lỗi xảy ra giữa các bước.

Không tạo trạng thái bằng cách sửa trực tiếp một trường mà bỏ qua các quan hệ dữ liệu liên quan. Ví dụ, đặt `order.status = PAID` mà không tạo payment record hoặc ledger entry có thể làm fixture không hợp lệ. Hãy dùng factory, API hoặc quy trình seed có thể tạo ra toàn bộ quan hệ cần thiết.

## 4. Nhóm bất biến cần kiểm tra

Bất biến nên được phân loại để nhóm không chỉ kiểm tra một vài trường dữ liệu mà bỏ qua tính đúng đắn của toàn quy trình.

| Nhóm bất biến | Ví dụ | Cách kiểm chứng |
|---|---|---|
| Tính duy nhất | Một idempotency key không tạo nhiều đơn nghiệp vụ | Đếm bản ghi theo key, đối chiếu request và kết quả |
| Toàn vẹn tham chiếu | Đơn hàng phải tham chiếu khách hàng và các dòng hàng tồn tại | Kiểm tra khóa ngoại hoặc truy vấn đối soát |
| Tính toán | Tổng tiền khớp với số lượng, đơn giá, thuế và phí | Tính lại từ dữ liệu nguồn độc lập |
| Trạng thái hợp lệ | Không chuyển từ trạng thái kết thúc sang trạng thái không được phép | Kiểm tra transition history và state machine |
| Tồn kho/giới hạn | Không bán vượt số lượng được phép | Đối chiếu lượng giữ, lượng bán và lượng còn |
| Tính nhất quán liên dịch vụ | Đơn đã thanh toán có payment record và trạng thái đối soát phù hợp | So sánh order, payment và ledger bằng correlation ID |
| Message | Message không bị mất; phát lại không gây tác dụng phụ trùng | Đối chiếu outbox, broker, consumer result và deduplication key |
| Lịch sử/audit | Thao tác quan trọng có dấu vết và actor phù hợp | Đối chiếu audit log với lịch sử nghiệp vụ |
| Khôi phục | Dữ liệu sau restore giữ các bất biến và điểm khôi phục nằm trong RPO | Chạy bộ kiểm tra bất biến trên dữ liệu phục hồi |

Mỗi bất biến cần có phạm vi, cách tính và mức nhất quán được mong đợi. Ví dụ, một hệ thống có thể cho phép số liệu tổng hợp cập nhật trễ vài giây, nhưng không cho phép giao dịch thanh toán đã xác nhận biến mất. Phải phân biệt eventual consistency được chấp nhận với lỗi dữ liệu thực sự.

## 5. Chuẩn bị dữ liệu theo trạng thái và tình huống

Không nên chỉ tạo một tập dữ liệu gồm các bản ghi “đẹp”. Cần tạo những nhóm dữ liệu phản ánh trạng thái bình thường, biên và đang chuyển tiếp.

### 5.1. Dữ liệu ở trạng thái ổn định

Đây là các bản ghi đã hoàn tất một quy trình và không còn chờ xử lý. Ví dụ: đơn đã giao, hóa đơn đã phát hành, thanh toán đã đối soát hoặc tài khoản đã xác minh. Nhóm dữ liệu này giúp kiểm tra truy vấn, báo cáo, đọc lại và tính toàn vẹn sau một thời gian vận hành.

### 5.2. Dữ liệu đang chuyển trạng thái

Đây là nhóm quan trọng đối với kiểm thử độ tin cậy vì lỗi thường xảy ra giữa các bước:

- Đơn đã tạo nhưng chưa thanh toán.
- Thanh toán đang chờ xác nhận từ bên ngoài.
- Hàng tồn đã được giữ nhưng đơn chưa hoàn tất.
- Outbox đã ghi nhưng message chưa được publish.
- Consumer đã nhận message nhưng chưa commit kết quả.
- Giao dịch đang chờ retry hoặc đang nằm trong dead-letter queue.

Hãy tạo fixture ở những ranh giới transaction hoặc message đã xác định. Sau đó mô phỏng process crash, timeout hoặc failover và kiểm tra hệ thống có thể tiếp tục, bù trừ hoặc đưa giao dịch về trạng thái nhất quán hay không.

### 5.3. Dữ liệu lỗi và trường hợp biên hợp lệ

Tạo dữ liệu có thể kiểm tra các quy tắc từ chối hoặc xử lý đặc biệt:

- Giá trị ở giới hạn min/max, số lượng bằng 0 hoặc giá trị rất lớn trong phạm vi hợp lệ.
- Bản ghi có trường tùy chọn bị thiếu, null hoặc chuỗi rỗng theo schema.
- Nhiều request cập nhật cùng một đối tượng.
- Hai giao dịch cùng giữ một đơn vị tồn kho cuối cùng.
- Timestamp sát ranh giới ngày, múi giờ hoặc thời điểm đổi ngày.
- Message trùng, đến trễ hoặc sai thứ tự trong phạm vi hệ thống cần hỗ trợ.
- Dependency trả kết quả không rõ ràng, ví dụ timeout sau khi thao tác có thể đã được thực hiện.

Không nhầm dữ liệu biên hợp lệ với dữ liệu tùy tiện vi phạm schema. Nếu mục tiêu là kiểm tra xử lý dữ liệu không hợp lệ, hãy phân loại riêng và xác định phản hồi mong đợi, chẳng hạn từ chối có kiểm soát, cách ly hoặc đưa vào hàng đợi lỗi.

### 5.4. Dữ liệu có tính đồng thời

Để kiểm tra race condition, chuẩn bị nhiều actor cùng tác động lên một đối tượng hoặc tài nguyên. Ví dụ, hai khách hàng cùng đặt sản phẩm cuối cùng, hai worker cùng nhận một message hoặc một thao tác hủy chạy đồng thời với xác nhận thanh toán.

Ghi lại thứ tự sự kiện dự kiến, correlation ID và kết quả hợp lệ. Không mặc định thứ tự hoàn tất giống thứ tự gửi request. Bất biến phải được giữ trong mọi lịch thực thi được hệ thống cho phép, ví dụ chỉ một đơn được giữ đơn vị tồn kho cuối cùng hoặc chỉ một tác dụng phụ thanh toán được ghi nhận.

## 6. Dùng nguồn đối chiếu độc lập để kiểm tra bất biến

Một bài kiểm thử không thể xác minh tính đúng đắn nếu chỉ đọc lại dữ liệu từ chính đường xử lý đang bị kiểm thử. Nếu cả hệ thống ghi và hệ thống đọc đều dùng cùng dữ liệu sai, kết quả tự đối chiếu có thể vẫn cho cảm giác đúng.

Hãy chuẩn bị **oracle** hoặc nguồn đối chiếu độc lập, chẳng hạn:

- Danh sách ID giao dịch và kết quả mong đợi được lưu ngoài database đang thử.
- File fixture bất biến có checksum hoặc manifest.
- Nhật ký sự kiện từ bộ tạo tải với timestamp và correlation ID.
- Tổng số lượng, tổng tiền hoặc checksum được tính từ dữ liệu đầu vào trước khi chạy.
- Kết quả kỳ vọng của state machine cho từng chuỗi sự kiện.

Ví dụ, trước khi chạy 10.000 giao dịch tạo đơn, bộ tạo tải lưu ID request, idempotency key, số lượng, đơn giá, tổng tiền kỳ vọng và thời điểm gửi. Sau thử nghiệm, truy vấn database, payment record, outbox và consumer result; đối chiếu với manifest để tìm request mất, tạo trùng hoặc chuyển trạng thái sai.

Oracle phải độc lập đủ với thành phần được thử. Không lưu danh sách kỳ vọng duy nhất trong database đang được kiểm tra failover hoặc restore. Nếu nguồn đối chiếu cũng có thể bị ảnh hưởng, ghi rõ giới hạn và tạo bản sao riêng có thể kiểm tra tính toàn vẹn.

## 7. Chuẩn bị dữ liệu cho retry và idempotency

Trong hệ thống phân tán, client có thể timeout dù server đã hoàn tất thao tác. Client gửi lại request có thể tạo tác dụng phụ trùng nếu API không xử lý idempotency đúng.

Với thao tác có tác dụng phụ, chuẩn bị dữ liệu kiểm thử có:

- Idempotency key duy nhất theo nghiệp vụ hoặc theo request logic.
- Request body và hash để xác định việc dùng lại key với payload khác.
- Mã giao dịch bên ngoài hoặc payment reference.
- Trạng thái trước và sau thao tác.
- Danh sách số lần gửi, retry và kết quả quan sát được.

Các trường hợp cần thử:

1. Gửi cùng key và cùng payload nhiều lần; hệ thống trả cùng kết quả logic và chỉ tạo một tác dụng phụ.
2. Gửi cùng key nhưng payload khác; hệ thống từ chối hoặc xử lý theo hợp đồng API, không âm thầm tạo giao dịch mới.
3. Timeout sau khi server đã commit; client retry và không tạo đơn hoặc thanh toán trùng.
4. Consumer nhận lại message sau khi đã xử lý; kết quả nghiệp vụ không bị áp dụng lần hai.
5. Failover xảy ra trước khi trạng thái idempotency được replicate; kiểm tra hành vi có thể gây trùng và cách hệ thống bảo vệ.

Không khẳng định “exactly once” chỉ dựa vào việc broker hoặc client gửi một lần. Trong nhiều hệ thống phân tán, message có thể được giao lại; thiết kế thường cần xử lý at-least-once kết hợp idempotency, deduplication hoặc transaction phù hợp để đạt hiệu quả nghiệp vụ mong muốn.

## 8. Chuẩn bị dữ liệu cho giao dịch liên dịch vụ

Một quy trình có thể cập nhật nhiều dịch vụ mà không có một transaction ACID xuyên suốt. Khi đó, trạng thái trung gian là bình thường và cần được quản lý bằng saga, outbox/inbox, retry hoặc thao tác bù trừ.

Ví dụ luồng đặt hàng:

```mermaid
flowchart TD
    A[Nhận yêu cầu tạo đơn] --> B[Giữ tồn kho]
    B --> C[Tạo đơn PENDING_PAYMENT]
    C --> D[Phát sự kiện OrderCreated]
    D --> E[Yêu cầu thanh toán]
    E --> F{Thanh toán thành công?}
    F -->|Có| G[Đơn PAID]
    F -->|Không| H[Giải phóng tồn kho hoặc chờ xử lý]
    G --> I[Tiếp tục xử lý giao hàng]
```

Đối với mỗi bước, cần xác định dữ liệu được ghi ở đâu, message nào được tạo, khóa tương quan nào liên kết các bản ghi và thao tác bù trừ khi bước sau thất bại. Fixture nên bao gồm trạng thái tại từng điểm chuyển tiếp:

| Điểm xảy ra lỗi | Dữ liệu có thể tồn tại | Điều cần xác minh |
|---|---|---|
| Sau khi giữ tồn kho, trước khi tạo đơn | Reservation có nhưng order chưa có | Reservation có timeout hoặc được giải phóng đúng hạn không? |
| Sau khi ghi order, trước khi publish event | Order có nhưng consumer chưa biết | Outbox có giữ event để publish lại không? |
| Sau khi payment provider xử lý, trước khi nhận phản hồi | Payment có thể đã thành công nhưng order vẫn pending | Retry có dùng cùng reference/idempotency key không? |
| Sau khi consumer xử lý, trước khi ack message | Tác dụng phụ có thể đã hoàn tất nhưng message chưa ack | Redelivery có tạo tác dụng phụ trùng không? |
| Sau khi failover, trước khi replica đồng bộ hết | Một số bản ghi/event có thể chưa có ở node mới | RPO, transaction marker và đối soát có phát hiện phần thiếu không? |

Mục tiêu không phải buộc mọi dịch vụ có trạng thái đồng bộ tức thời. Mục tiêu là xác định trạng thái nhất quán cuối cùng cần đạt, khoảng thời gian eventual consistency được chấp nhận và quy tắc bù trừ khi quy trình không thể hoàn tất.

## 9. Xác định bất biến theo thời gian và mức nhất quán

Một số bất biến phải đúng ngay sau khi API trả thành công; một số khác có thể chỉ đúng sau khi các consumer xử lý xong. Cần phân biệt rõ:

- **Bất biến tức thời:** phải đúng tại thời điểm transaction commit hoặc API xác nhận, ví dụ một idempotency key không tạo hai đơn.
- **Bất biến cuối cùng:** phải đúng sau khi các tác vụ bất đồng bộ hoàn tất, ví dụ đơn đã thanh toán sẽ có ledger entry và message thông báo được xử lý.
- **Điều kiện tạm thời được chấp nhận:** trạng thái trung gian có giới hạn, ví dụ order ở `PENDING_PAYMENT` trong thời gian chờ provider.
- **Giới hạn thời gian hội tụ:** khoảng thời gian tối đa để các bản sao hoặc dịch vụ liên quan đạt trạng thái nhất quán theo yêu cầu.

Nếu chỉ chạy assertion ngay sau request, một hệ thống eventual consistency có thể bị đánh dấu sai. Ngược lại, nếu chờ vô hạn cho dữ liệu hội tụ, lỗi message bị mất hoặc consumer bị kẹt có thể bị che khuất. Hãy đặt deadline rõ ràng, quan sát trạng thái trung gian và xác minh kết quả cuối cùng trong thời hạn.

Ví dụ: sau khi API trả `202 Accepted`, hệ thống được phép cập nhật báo cáo trong vòng 30 giây, nhưng payment ledger phải được ghi bền vững trước khi trả trạng thái `PAID`. Bộ kiểm thử cần có hai assertion với thời điểm kiểm tra khác nhau và deadline tương ứng.

## 10. Tạo bộ dữ liệu có thể tái lập và làm sạch an toàn

Để so sánh các lần chạy, dữ liệu cần có thể tạo lại hoặc khôi phục về trạng thái ban đầu. Một bộ fixture tốt nên có manifest ghi:

- Phiên bản schema và phiên bản dữ liệu.
- Seed ngẫu nhiên và quy tắc sinh ID.
- Số lượng bản ghi theo loại và trạng thái.
- Phân bố key, tenant, payload, thời gian và dữ liệu nóng/lạnh.
- Các quan hệ và bất biến được kỳ vọng.
- Checksum hoặc hash của file đầu vào quan trọng.
- Cách nạp, snapshot, reset và dọn dữ liệu.

Nên dùng namespace, tenant hoặc ID tiền tố riêng cho mỗi lần chạy để tránh va chạm với dữ liệu khác. Khi chạy song song, mỗi worker cần vùng dữ liệu riêng hoặc cơ chế phân vùng an toàn. Không xóa toàn bộ bảng dùng chung chỉ để làm sạch một lần thử.

Với bài failover hoặc restore, giữ lại bản manifest và nguồn đối chiếu bên ngoài hệ thống đang phục hồi. Nếu reset dữ liệu sau mỗi lần chạy, hãy xác minh reset không làm thay đổi cấu hình, index, sequence, quyền hoặc trạng thái cache theo cách ảnh hưởng kết quả.

## 11. Dữ liệu nhạy cảm và chất lượng fixture

Dữ liệu thử nghiệm nên tránh chứa thông tin cá nhân, thông tin thanh toán, token, mật khẩu, khóa mã hóa hoặc bí mật vận hành. Ưu tiên dữ liệu tổng hợp hoặc dữ liệu đã ẩn danh/giả danh theo chính sách của tổ chức.

Khi tạo dữ liệu tổng hợp, giữ những đặc điểm quan trọng cho hành vi hệ thống:

- Phân bố kích thước và độ dài trường.
- Quan hệ khóa ngoại và số lượng bản ghi liên quan.
- Tỷ lệ trạng thái, bản ghi mới/cũ và trường hợp biên.
- Skew theo tenant, khách hàng hoặc key nóng.
- Timestamp, thứ tự sự kiện và khoảng cách giữa các thao tác.
- Tỷ lệ trùng, null hoặc dữ liệu thiếu nếu chúng hợp lệ trong miền nghiệp vụ.

Không dùng dữ liệu giả ngẫu nhiên mà không kiểm tra bất biến. Ví dụ, tạo đơn với tổng tiền không khớp các dòng hàng sẽ làm assertion thất bại ngay cả khi hệ thống xử lý đúng. Tạo fixture qua factory có validation hoặc nạp theo một quy trình seed có kiểm tra giúp tránh dữ liệu sai ngay từ đầu.

## 12. Quy trình chuẩn bị dữ liệu cho một thử nghiệm

1. **Chọn luồng nghiệp vụ và câu hỏi kiểm thử:** xác định chức năng, dependency, loại lỗi và SLI/SLO cần đánh giá.
2. **Mô tả state machine:** liệt kê trạng thái, chuyển trạng thái, điều kiện tiên quyết, sự kiện và thao tác bù trừ.
3. **Định nghĩa bất biến:** nêu điều kiện duy nhất, toàn vẹn tham chiếu, tính toán, trạng thái, message và tính nhất quán liên dịch vụ.
4. **Chọn các trạng thái cần tạo:** dữ liệu ổn định, đang chuyển tiếp, lỗi hợp lệ, đồng thời và biên.
5. **Tạo oracle độc lập:** lưu ID, marker, kết quả kỳ vọng, checksum và lịch sử sự kiện ngoài thành phần đang thử.
6. **Nạp và xác minh fixture:** kiểm tra schema, quan hệ, số lượng, trạng thái và bất biến trước khi chạy.
7. **Chạy workload và gây lỗi:** thực hiện retry, timeout, process crash, dependency fault hoặc failover theo kịch bản.
8. **Đối soát sau thử nghiệm:** kiểm tra dữ liệu, message, giao dịch, trạng thái và các deadline hội tụ.
9. **Lưu bằng chứng và dọn môi trường:** giữ manifest, kết quả, log/metric/trace và làm sạch đúng namespace.

Luồng tổng quát:

```mermaid
flowchart TD
    A[Chọn luồng và câu hỏi kiểm thử] --> B[Mô tả state machine]
    B --> C[Định nghĩa business invariants]
    C --> D[Tạo fixture theo trạng thái]
    D --> E[Lưu oracle và manifest độc lập]
    E --> F[Validate dữ liệu trước thử nghiệm]
    F --> G[Chạy workload và fault injection]
    G --> H[Đối soát bất biến và dữ liệu sau lỗi]
    H --> I[Lưu bằng chứng và dọn dữ liệu an toàn]
```

## 13. Ví dụ thực tế: kiểm thử đơn hàng và thanh toán

Giả sử luồng đặt hàng có các thành phần order service, inventory service, payment service và message broker. Nhóm cần kiểm tra điều gì xảy ra khi timeout hoặc failover xảy ra giữa các bước.

### 13.1. Chuẩn bị fixture

Tạo các nhóm dữ liệu:

- Đơn `DRAFT` chưa xác nhận.
- Đơn `PENDING_PAYMENT` đã giữ tồn kho.
- Đơn có payment request đang chờ phản hồi.
- Đơn `PAID` đã có payment reference và ledger entry.
- Đơn có event trong outbox nhưng chưa publish.
- Message đã được consumer nhận nhưng chưa ack.
- Đơn đã hủy và reservation đã được giải phóng.
- Hai request đồng thời tranh chấp đơn vị tồn kho cuối cùng.

Mỗi đơn có order ID, customer ID, idempotency key, payment reference, correlation ID và expected state. Nguồn oracle lưu số lượng, đơn giá, tổng tiền, số lượng tồn kho trước/sau và trạng thái mong đợi.

### 13.2. Định nghĩa bất biến

1. Một idempotency key tạo tối đa một đơn hàng.
2. Tổng tiền order bằng tổng các dòng hàng và các khoản điều chỉnh theo quy tắc tính tiền.
3. Một payment reference chỉ liên kết với một tác dụng phụ thanh toán hợp lệ.
4. Đơn `PAID` có payment record được xác nhận.
5. Tồn kho không âm và reservation được giải phóng nếu đơn bị hủy theo chính sách.
6. Message phát lại không tạo thêm ledger entry hoặc trừ tồn kho lần nữa.
7. Sau thời hạn hội tụ, trạng thái order, payment, inventory và ledger khớp quy tắc liên dịch vụ.

### 13.3. Gây lỗi tại ranh giới

| Điểm gây lỗi | Cách thử | Assertion sau thử nghiệm |
|---|---|---|
| Sau khi giữ tồn kho | Dừng order service trước khi ghi order | Reservation được giải phóng hoặc quy trình phục hồi tạo đúng order; không giữ tồn vô hạn |
| Sau khi ghi order, trước publish event | Dừng tiến trình publisher | Outbox còn event và được publish lại; không mất thông báo |
| Sau khi payment provider xử lý | Làm mất phản hồi trước khi order service nhận kết quả | Retry không tạo thanh toán trùng; đối soát xác định được kết quả provider |
| Sau khi consumer ghi kết quả, trước ack | Dừng consumer | Redelivery không tạo tác dụng phụ thứ hai |
| Trong lúc database failover | Duy trì request ghi có marker | Giao dịch đã xác nhận còn tồn tại theo cam kết; không có split-brain hoặc ghi trùng |

### 13.4. Đối soát và kết luận

Sau mỗi lần chạy, lấy manifest độc lập để đối chiếu order, payment, inventory, outbox, broker result và ledger. Kiểm tra số lượng, tổng tiền, trạng thái, quan hệ tham chiếu, duplicate key và message chưa xử lý. Chờ đến deadline hội tụ đã định, nhưng không bỏ qua message tồn đọng hoặc giao dịch đã vượt thời hạn.

Nếu API trả thành công nhưng một order marker bị mất sau failover, bài thử không đạt bất biến về tính bền vững. Nếu một message được phát lại nhưng ledger chỉ ghi một lần, cơ chế idempotency đã bảo vệ tác dụng phụ trong tình huống đó. Nếu order và payment cuối cùng khớp nhưng mất 4 phút để hội tụ trong khi yêu cầu là 30 giây, bài thử vẫn không đạt deadline nhất quán dù dữ liệu cuối cùng không mất.

## 14. Những sai lầm thường gặp

- **Chỉ tạo dữ liệu ở trạng thái hoàn tất:** bỏ qua ranh giới transaction và message, nơi nhiều lỗi reliability xảy ra.
- **Đặt trực tiếp status mà không tạo quan hệ liên quan:** fixture trông hợp lệ nhưng vi phạm bất biến ngay từ đầu.
- **Chỉ kiểm tra HTTP status:** phản hồi thành công không chứng minh dữ liệu đúng, bền vững hoặc không bị tạo trùng.
- **Đối chiếu bằng chính hệ thống đang thử:** dữ liệu sai có thể tự xác nhận lẫn nhau nếu nguồn oracle không độc lập.
- **Cho rằng retry luôn an toàn:** thao tác có tác dụng phụ cần idempotency hoặc cơ chế deduplication phù hợp.
- **Đòi hỏi nhất quán tức thời ở mọi nơi:** có thể đánh dấu sai hệ thống eventual consistency; cần định nghĩa deadline hội tụ.
- **Chờ vô hạn để dữ liệu hội tụ:** có thể che giấu consumer bị kẹt hoặc message bị mất; phải có thời hạn kiểm tra.
- **Không tạo dữ liệu đang xử lý:** không kiểm tra được timeout, failover và phục hồi giữa các bước.
- **Dùng dữ liệu sản xuất không kiểm soát:** có thể đưa dữ liệu nhạy cảm vào môi trường thử hoặc làm sai phạm vi truy cập.
- **Không lưu manifest và seed:** khó tái hiện lỗi hoặc xác định dữ liệu nào đã được thử.
- **Dọn dữ liệu quá rộng:** có thể xóa dữ liệu của lần chạy khác hoặc làm hỏng môi trường dùng chung.

## 15. Tiêu chí hoàn tất và báo cáo

Một bộ dữ liệu kiểm thử độ tin cậy có thể tái sử dụng cần có:

1. State machine và danh sách trạng thái hợp lệ của đối tượng nghiệp vụ.
2. Quy tắc chuyển trạng thái, điều kiện tiên quyết, sự kiện và thao tác bù trừ.
3. Danh sách bất biến với phạm vi, công thức hoặc quy tắc kiểm tra rõ ràng.
4. Fixture bao gồm trạng thái ổn định, đang chuyển tiếp, trường hợp biên và dữ liệu đồng thời cần thiết.
5. Manifest, seed, ID/correlation marker và nguồn oracle độc lập.
6. Kết quả validation trước thử nghiệm: schema, quan hệ, số lượng, trạng thái và bất biến.
7. Kịch bản workload, retry, timeout, fault injection hoặc failover đã sử dụng.
8. Kết quả đối soát sau thử nghiệm, deadline hội tụ, dữ liệu mất/trùng và giới hạn còn lại.
9. Cách lưu bằng chứng, bảo vệ dữ liệu nhạy cảm và dọn môi trường an toàn.

Trong báo cáo, nêu rõ bất biến nào đã được kiểm tra, bằng chứng lấy từ đâu, thời điểm kiểm tra và kết quả. Nếu một bất biến chỉ được kiểm tra sau khi hệ thống hội tụ, ghi rõ deadline. Nếu nguồn oracle không độc lập hoặc dữ liệu fixture chưa bao phủ một trạng thái quan trọng, ghi nhận giới hạn thay vì kết luận toàn bộ quy trình đã đáng tin cậy.

Chuẩn bị dữ liệu có trạng thái và bất biến rõ ràng giúp biến các yêu cầu nghiệp vụ thành phép kiểm tra có thể lặp lại. Khi kết hợp state machine, fixture tại ranh giới lỗi, idempotency, oracle độc lập và đối soát sau phục hồi, nhóm có thể phát hiện những lỗi mà kiểm tra availability hoặc mã phản hồi đơn thuần không nhìn thấy: giao dịch mất, tác dụng phụ trùng, trạng thái sai và dữ liệu không nhất quán giữa các dịch vụ.
