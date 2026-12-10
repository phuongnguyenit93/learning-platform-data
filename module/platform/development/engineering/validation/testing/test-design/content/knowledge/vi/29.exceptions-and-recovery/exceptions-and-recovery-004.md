# Thất bại sau khi đã tạo một phần tác dụng phụ

Một request có thể thực hiện nhiều hành động trước khi gặp lỗi. Ví dụ, API tạo đơn hàng đã ghi order vào database và giữ tồn kho, nhưng bước gọi dịch vụ thanh toán bị timeout. Client nhận lỗi và có thể gửi lại request. Nếu hệ thống không xác định được những hành động đã hoàn tất, lần retry có thể tạo thêm đơn, giữ tồn kho lần nữa hoặc tạo payment intent trùng. Ngược lại, nếu hệ thống hoàn tác quá rộng, nó có thể xóa một thay đổi đã được xác nhận hợp lệ.

Đây là tình huống **thất bại sau khi đã tạo một phần tác dụng phụ**. Khi thiết kế test, cần xác định chính xác ranh giới giữa các bước, side effect nào đã xảy ra, bước nào thất bại, hệ thống phải giữ hay bù trừ trạng thái nào, và request được retry hoặc đối soát ra sao.

Trong phạm vi **VALIDATION_TESTING_TEST_DESIGN**, bài học này chuyển quy tắc xử lý ngoại lệ và phục hồi thành test case có tiền điều kiện, điểm gây lỗi, trạng thái trước/sau, tác dụng phụ được phép hoặc bị cấm, expected response và bằng chứng truy vết. Các ví dụ dùng quy trình đơn hàng phân tán; chính sách thực tế phải theo hợp đồng API, mô hình dữ liệu và quy tắc nghiệp vụ của hệ thống.

## 1. Hiểu thất bại sau side effect một phần

Side effect là thay đổi hoặc hành động có tác động ra ngoài giá trị trả về trực tiếp của hàm. Chúng có thể gồm ghi database, tạo tài nguyên, giữ tồn kho, ghi ledger, phát event, gửi notification, gọi dịch vụ ngoài hoặc tạo job nền.

Một luồng nghiệp vụ nhiều bước có thể hoàn tất một số side effect rồi mới thất bại. Ví dụ:

1. Ghi bản ghi đơn hàng.
2. Giữ tồn kho.
3. Tạo yêu cầu thanh toán.
4. Ghi nhận xác nhận thanh toán.
5. Phát sự kiện OrderConfirmed.

Nếu bước 3 timeout, trạng thái không nhất thiết giống trường hợp request thất bại ngay ở bước 1. Hệ thống có thể đã có order và inventory reservation. Payment provider cũng có thể đã tạo payment intent nhưng response bị mất.

### 1.1. Phân biệt lỗi trước và sau side effect

| Thời điểm lỗi | Trạng thái có thể đã tồn tại | Câu hỏi kiểm thử |
|---|---|---|
| Trước bước ghi dữ liệu | Chưa có thay đổi nghiệp vụ | Không có bản ghi hoặc hành động nào được tạo? |
| Trong transaction chưa commit | Thay đổi chưa commit | Rollback có đưa dữ liệu về trạng thái ban đầu? |
| Sau commit nội bộ | Dữ liệu nội bộ đã được xác nhận | Retry có tạo trùng không? |
| Sau khi gọi dịch vụ ngoài | Dịch vụ ngoài có thể đã xử lý | Có thể tra cứu kết quả hoặc gửi lệnh bù trừ? |
| Sau khi phát event | Consumer có thể đã nhận event | Event có bị phát lại và xử lý trùng? |
| Sau khi hoàn tất nhưng trước khi trả response | Nghiệp vụ có thể đã thành công | Client retry có nhận lại kết quả cũ? |

Điểm quan trọng là **response lỗi không chứng minh side effect chưa xảy ra**. Timeout, mất kết nối hoặc lỗi gateway có thể làm client không nhận được kết quả dù server hoặc dependency đã commit.

### 1.2. Ba trạng thái cần phân biệt

Khi một bước thất bại, trạng thái của từng side effect có thể là:

- **Chưa thực hiện:** hành động chưa được gọi hoặc chưa bắt đầu.
- **Đã xác nhận:** hệ thống có bằng chứng hành động đã hoàn tất.
- **Chưa rõ kết quả:** request đã gửi nhưng chưa biết dependency đã commit hay chưa.

Trạng thái chưa rõ rất quan trọng. Không được tự động coi nó là thất bại rồi tạo hành động mới. Cần truy vấn trạng thái, dùng idempotency key hoặc chạy reconciliation theo hợp đồng.

## 2. Mô hình hóa luồng và ranh giới side effect

Trước khi viết test, hãy mô tả luồng nghiệp vụ thành các bước có thể quan sát. Mỗi bước cần có điều kiện bắt đầu, kết quả thành công, lỗi có thể xảy ra và cách phục hồi.

Ví dụ quy trình đặt hàng:

~~~mermaid
flowchart TD
    A["Nhận request tạo đơn"] --> B["Kiểm tra đầu vào và quyền"]
    B --> C["Tạo order"]
    C --> D["Giữ tồn kho"]
    D --> E["Tạo payment intent"]
    E --> F["Xác nhận kết quả thanh toán"]
    F --> G["Phát OrderConfirmed"]
    G --> H["Trả response thành công"]
    E -->|Timeout hoặc lỗi| X["Đưa vào trạng thái cần đối soát"]
    X --> Y["Tra cứu payment hoặc retry an toàn"]
    Y -->|Đã thanh toán| F
    Y -->|Chưa thanh toán và có thể hủy| Z["Hủy order và giải phóng reservation"]
    Y -->|Chưa rõ| W["Giữ trạng thái chờ, tiếp tục reconciliation"]
~~~

Sơ đồ là ví dụ. Thứ tự thật có thể khác: một hệ thống có thể giữ tồn kho trước khi tạo order; hệ thống khác tạo order ở trạng thái DRAFT trước. Test phải dựa trên luồng đã được phê duyệt.

### 2.1. Lập bảng bước và tác dụng phụ

| Bước | Hành động | Side effect | Bằng chứng thành công |
|---|---|---|---|
| 1 | Xác thực request | Có thể ghi audit từ chối | Kết quả xác thực và audit |
| 2 | Tạo order | Ghi order và order items | Order ID và trạng thái |
| 3 | Giữ tồn kho | Tạo reservation | Reservation ID và số lượng |
| 4 | Tạo payment intent | Ghi giao dịch ở provider | Payment reference |
| 5 | Xác nhận thanh toán | Cập nhật trạng thái, ledger | Payment state và ledger entry |
| 6 | Phát event | Ghi outbox hoặc publish | Event ID và trạng thái delivery |
| 7 | Trả response | Gửi kết quả cho client | HTTP response |

Bảng này giúp xác định test cần quan sát ở đâu. Ví dụ, một mock xác nhận hàm createPayment đã được gọi không chứng minh payment provider đã tạo intent. Cần dùng sandbox, stub có trạng thái hoặc API tra cứu phù hợp.

### 2.2. Xác định ranh giới commit

Cần phân biệt:
- Commit trong database của service hiện tại.
- Commit tại dependency bên ngoài.
- Ghi event vào outbox.
- Publish event ra broker.
- Consumer commit side effect của nó.
- Gửi response về client.

Mỗi ranh giới có cơ chế xác nhận và phục hồi riêng. Một transaction database thông thường không thể tự rollback một payment đã được provider chấp nhận hoặc một email đã gửi.

## 3. Xác định trạng thái kỳ vọng sau mỗi điểm lỗi

Một test tốt không chỉ ghi “request trả lỗi”. Nó cần nêu trạng thái cuối của từng tài nguyên liên quan.

Ví dụ với order:

| Thành phần | Trước request | Sau lỗi tại payment timeout, theo chính sách chờ đối soát |
|---|---|---|
| Order | Không tồn tại | Tồn tại ở trạng thái PAYMENT_PENDING hoặc RECONCILIATION_REQUIRED |
| Order items | Không tồn tại | Được ghi đúng một lần |
| Inventory reservation | Không tồn tại | Được giữ một lần và có thời hạn/quy tắc xử lý |
| Payment intent | Không tồn tại | Có thể đã tồn tại; cần tra cứu bằng reference |
| Payment ledger | Không có khoản đã thanh toán | Không ghi nhận PAID nếu chưa có xác nhận |
| OrderConfirmed event | Chưa có | Chưa phát |
| Audit | Chưa có | Ghi nhận request và lỗi theo chính sách |

Trạng thái cụ thể cần theo contract. Một hệ thống có thể chọn giải phóng reservation ngay, hệ thống khác giữ trong một khoảng thời gian để tránh overselling. Test cần xác minh đúng chính sách, không áp dụng một kết quả chung cho mọi sản phẩm.

### 3.1. Expected result phải chia theo đối tượng

Với mỗi test, liệt kê:
- Resource chính.
- Bản ghi con.
- Reservation hoặc lock.
- Giao dịch tài chính.
- Event/outbox.
- Notification.
- Tác vụ nền.
- Audit record.

Đối với từng đối tượng, ghi rõ expected count, state, key liên kết và thời điểm kiểm tra. Điều này giúp phát hiện side effect một phần bị bỏ quên.

### 3.2. Phân biệt trạng thái tạm thời và trạng thái cuối

Một hệ thống bất đồng bộ có thể có trạng thái trung gian như PENDING, PROCESSING, COMPENSATING hoặc RECONCILIATION_REQUIRED. Test cần xác định:
- Trạng thái trung gian được phép tồn tại bao lâu.
- Điều kiện để chuyển sang trạng thái cuối.
- Cách quan sát tiến trình.
- Điều gì xảy ra khi tiến trình bị dừng giữa chừng.
- Cách tiếp tục sau khi service khởi động lại.

Không kiểm tra trạng thái cuối ngay lập tức nếu contract mô tả xử lý bất đồng bộ. Dùng polling có timeout và điều kiện kết thúc rõ ràng thay vì sleep cố định.

## 4. Phân loại lỗi theo khả năng phục hồi

Không phải lỗi nào cũng nên retry. Retry một lỗi không thể khắc phục có thể lặp side effect hoặc làm tăng tải.

| Nhóm lỗi | Ví dụ | Hướng xử lý thường gặp |
|---|---|---|
| Validation/permanent | Dữ liệu sai, thiếu trường bắt buộc | Không retry khi request không đổi |
| Authorization | Token không hợp lệ, thiếu quyền | Không retry nghiệp vụ; yêu cầu xác thực/quyền phù hợp |
| Business conflict | Đơn đã đóng, tồn kho không đủ | Trả kết quả theo contract; chỉ thử lại khi điều kiện thay đổi |
| Transient infrastructure | Kết nối tạm thời lỗi, service unavailable | Retry có giới hạn nếu thao tác an toàn |
| Timeout/unknown outcome | Không nhận được response sau khi gửi request | Tra cứu trạng thái hoặc retry với cùng idempotency key |
| Dependency rejection | Provider từ chối thanh toán | Xử lý theo mã từ chối; không retry vô hạn |
| Internal defect | Null reference, invariant bị vi phạm | Ghi nhận, điều tra; retry không phải cách sửa mặc định |
| Compensation failure | Không giải phóng được reservation | Giữ trạng thái cần phục hồi và retry compensation có kiểm soát |

### 4.1. Phân biệt retryable và non-retryable

Test cần xác minh:
- Lỗi nào được retry.
- Số lần retry tối đa.
- Khoảng chờ và backoff.
- Có jitter hay không nếu được yêu cầu.
- Retry dùng cùng request identity hoặc idempotency key nào.
- Khi hết retry, trạng thái và response ra sao.
- Có tạo side effect trùng không.

Không dùng một exception class chung để retry mọi lỗi. Quyết định retry cần dựa trên loại lỗi, trạng thái đã biết và tính idempotent của thao tác.

### 4.2. Kết quả không rõ không phải kết quả thất bại

Nếu kết nối bị ngắt sau khi gửi lệnh thanh toán, client không thể biết provider đã xử lý chưa. Test nên mô phỏng riêng:
- Provider chưa nhận request.
- Provider nhận nhưng chưa xử lý.
- Provider đã commit nhưng response bị mất.
- Provider trả response nhưng service chết trước khi ghi kết quả nội bộ.

Các tình huống này có thể cần cùng một response bên ngoài nhưng phải dẫn đến quy trình đối soát khác nhau.

## 5. Transaction nội bộ và rollback

Transaction database giúp nhóm các thay đổi nội bộ thành một đơn vị commit hoặc rollback. Tuy nhiên, phạm vi transaction phải được xác định rõ.

### 5.1. Atomicity trong một database

Giả sử tạo order và order items trong cùng transaction. Nếu ghi item thứ hai thất bại trước commit, cả order và items phải rollback nếu contract yêu cầu atomicity.

Test:
1. Chuẩn bị database ở trạng thái ban đầu.
2. Gửi request tạo order có nhiều item.
3. Inject lỗi ở thao tác ghi item sau khi order đã được insert trong transaction.
4. Xác minh response lỗi.
5. Đọc lại database.
6. Xác minh không có order hoặc item nào được commit.
7. Xác minh không có event nghiệp vụ được publish trước commit.

### 5.2. Rollback không hoàn tác side effect bên ngoài

Nếu service gọi payment provider hoặc gửi email trước khi transaction nội bộ commit, rollback database không thu hồi được hành động bên ngoài.

Test cần tìm ra thứ tự thực tế:
- External call trước hay sau commit?
- Nếu external call thành công nhưng commit nội bộ fail thì làm gì?
- Có compensation hoặc reconciliation không?
- Có thể truy vấn kết quả của external call bằng reference nào?

Một thiết kế thường giảm rủi ro là chỉ publish công việc bên ngoài sau khi ghi nhận trạng thái nội bộ bền vững, ví dụ qua transactional outbox. Tuy nhiên, test phải theo kiến trúc thực tế.

### 5.3. Kiểm tra rollback đầy đủ

Ngoài bảng chính, kiểm tra:
- Bảng con.
- Sequence hoặc mã nghiệp vụ nếu contract yêu cầu không tiêu thụ.
- Reservation.
- Outbox.
- Audit.
- Cache hoặc index phụ.
- Bản ghi idempotency.

Không phải mọi sequence hoặc log kỹ thuật đều cần rollback. Phải phân biệt dữ liệu nghiệp vụ với metadata vận hành.

## 6. Compensation trong quy trình phân tán

Khi nhiều service hoặc provider tham gia, một transaction phân tán duy nhất thường không khả thi. Hệ thống có thể dùng **compensation (hành động bù trừ)** để đưa nghiệp vụ về trạng thái được chấp nhận sau khi một bước thất bại.

Ví dụ:
- Giữ tồn kho thành công.
- Thanh toán bị từ chối.
- Hệ thống gửi lệnh giải phóng reservation.
- Order chuyển sang PAYMENT_FAILED hoặc CANCELLED theo contract.

Compensation không nhất thiết xóa lịch sử. Nó thường tạo một hành động mới để đảo hoặc cân bằng tác động nghiệp vụ.

### 6.1. Bảng hành động và bù trừ

| Hành động đã hoàn tất | Compensation có thể có | Điều cần xác minh |
|---|---|---|
| Giữ tồn kho | Giải phóng reservation | Số lượng được trả đúng một lần |
| Tạo payment authorization | Void authorization | Không ghi nhận capture thành công |
| Capture payment | Refund | Ledger và refund reference khớp |
| Tạo shipment | Hủy shipment nếu còn cho phép | Không gửi hàng ngoài ý muốn |
| Tạo job | Cancel job | Worker không tiếp tục xử lý |
| Tạo subscription | Cancel subscription | Không phát sinh kỳ tính phí tiếp theo |

Không phải hành động nào cũng có thể bù trừ hoàn toàn. Email đã gửi không thể thu hồi; một shipment đã giao không thể đơn giản đảo ngược. Test cần xác minh quy trình xử lý ngoại lệ cho các side effect không thể đảo.

### 6.2. Compensation phải idempotent

Compensation có thể bị retry do timeout hoặc worker restart. Gửi lệnh release reservation hai lần không được giải phóng gấp đôi hoặc làm sai số lượng tồn kho.

Test:
- Gửi cùng compensation một lần.
- Gửi lại cùng compensation.
- Gửi đồng thời hai request compensation.
- Mô phỏng response bị mất sau khi compensation commit.
- Xác minh trạng thái cuối và số lượng side effect.

### 6.3. Compensation có thể thất bại

Nếu bước giải phóng tồn kho cũng timeout, hệ thống cần giữ trạng thái có thể phục hồi. Test cần xác minh:
- Reservation không bị xem là đã giải phóng khi chưa có xác nhận.
- Order được đánh dấu cần xử lý bù trừ.
- Có retry có giới hạn hoặc dead-letter/manual review theo chính sách.
- Reconciliation có thể tìm lại reservation còn treo.
- Không phát event OrderCancelled như thể compensation đã hoàn tất nếu contract yêu cầu chờ xác nhận.

## 7. Saga và quản lý tiến trình nhiều bước

Saga mô hình hóa một quy trình phân tán thành các bước cục bộ, mỗi bước có thể có compensation. Khi một bước thất bại, orchestration hoặc choreography quyết định tiếp tục, retry, bù trừ hoặc chuyển sang xử lý thủ công.

### 7.1. Orchestration

Một coordinator điều khiển thứ tự bước và lưu trạng thái tiến trình.

Test cần xác minh:
- Bước tiếp theo chỉ chạy khi bước trước đạt điều kiện.
- Lỗi ở một bước tạo trạng thái saga phù hợp.
- Retry không chạy lại side effect đã xác nhận nếu không an toàn.
- Compensation chạy theo thứ tự đã định.
- Saga có thể tiếp tục sau khi coordinator restart.

### 7.2. Choreography

Các service phản ứng với event của nhau. Test cần xác minh:
- Event có schema và correlation ID đúng.
- Consumer chỉ thực hiện hành động khi nhận event phù hợp.
- Event trùng không tạo side effect trùng.
- Event đến sai thứ tự được xử lý theo contract.
- Lỗi consumer không làm mất khả năng tiếp tục hoặc đối soát.

### 7.3. Bảng trạng thái saga minh họa

| Trạng thái | Ý nghĩa | Hành động tiếp theo |
|---|---|---|
| STARTED | Tiến trình được tạo | Bắt đầu bước đầu |
| ORDER_CREATED | Order đã ghi | Giữ tồn kho |
| INVENTORY_RESERVED | Reservation đã xác nhận | Tạo payment intent |
| PAYMENT_PENDING | Chưa rõ kết quả thanh toán | Tra cứu hoặc chờ callback |
| PAYMENT_CONFIRMED | Thanh toán đã xác nhận | Hoàn tất order và event |
| COMPENSATING | Đang bù trừ | Chạy compensation còn thiếu |
| COMPENSATED | Bù trừ hoàn tất | Đóng tiến trình theo chính sách |
| MANUAL_REVIEW | Không thể tự phục hồi | Chờ người vận hành |
| COMPLETED | Quy trình hoàn tất | Không chạy lại bước nghiệp vụ |

Tên và số trạng thái tùy hệ thống. Test phải xác minh transition hợp lệ, transition bị cấm và hành vi khi restart ở từng trạng thái trung gian.

## 8. Outbox, inbox và xử lý event

Event delivery là nguồn phổ biến của side effect một phần. Service có thể commit dữ liệu nhưng chết trước khi publish event, hoặc publish event thành công nhưng không ghi nhận được kết quả gửi.

### 8.1. Transactional outbox

Outbox ghi thay đổi domain và event record trong cùng transaction nội bộ. Một publisher riêng đọc outbox rồi gửi event ra broker.

Test cần xác minh:
- Transaction rollback thì không có outbox event tương ứng.
- Transaction commit thì event record tồn tại.
- Publisher restart vẫn gửi event chưa được xác nhận.
- Publish thành công nhưng đánh dấu sent thất bại có thể dẫn đến gửi lại.
- Event trùng không tạo side effect trùng ở consumer.

### 8.2. Inbox hoặc deduplication tại consumer

Consumer có thể lưu event ID đã xử lý. Khi nhận event trùng, nó bỏ qua hoặc trả kết quả idempotent theo contract.

Test:
1. Gửi event lần đầu.
2. Xác minh consumer tạo side effect đúng.
3. Gửi lại cùng event ID.
4. Xác minh side effect không tăng.
5. Gửi event ID mới nhưng payload tương tự.
6. Xác minh quy tắc nghiệp vụ phân biệt event mới và event trùng.

### 8.3. Event đến sai thứ tự

Ví dụ OrderCreated đến sau OrderCancelled do delay hoặc retry. Consumer cần kiểm tra version, sequence hoặc trạng thái hiện tại để không đưa order từ CANCELLED về CREATED.

Test nên tạo event có version tăng/giảm, event trùng và event đến đảo thứ tự. Expected state phải theo quy tắc ordering và version đã công bố.

## 9. Idempotency và chống tạo side effect trùng

Idempotency giúp một request được gửi lại mà không tạo thêm hiệu ứng nghiệp vụ ngoài dự kiến. Cơ chế có thể dùng idempotency key, business key, unique constraint hoặc event ID.

### 9.1. Phạm vi idempotency

Hợp đồng cần xác định:
- Key có phạm vi theo user, tenant, endpoint hay toàn hệ thống?
- Key được giữ trong bao lâu?
- Cùng key, cùng payload trả kết quả nào?
- Cùng key, payload khác trả lỗi gì?
- Hai request đồng thời cùng key được xử lý ra sao?
- Khi xử lý đầu tiên còn đang chạy, request sau chờ, nhận trạng thái đang xử lý hay conflict?

### 9.2. Ma trận test idempotency

| Lần gọi | Key | Payload | Expected |
|---|---|---|---|
| 1 | K-01 | P-01 | Tạo side effect theo contract |
| 2 | K-01 | P-01 | Không tạo side effect mới |
| 3 | K-01 | P-02 | Conflict hoặc lỗi theo contract |
| 4 | K-02 | P-01 | Là request mới nếu key scope cho phép |
| Đồng thời | K-03 | P-03 | Chỉ một lần xử lý nghiệp vụ |

Test cần kiểm tra không chỉ response mà cả số lượng order, reservation, payment intent, event và notification.

### 9.3. Unique constraint là lớp bảo vệ bổ sung

Idempotency key ở tầng ứng dụng có thể gặp race condition. Unique constraint hoặc cơ chế lưu key nguyên tử giúp bảo đảm chỉ một request thắng khi hai request chạy đồng thời.

Test concurrency nên dùng barrier để hai request cùng bắt đầu gần như đồng thời, rồi xác minh chỉ một kết quả nghiệp vụ được commit. Không dùng sleep tùy ý để giả lập race.

## 10. Retry, backoff và giới hạn thử lại

Retry có thể phục hồi lỗi tạm thời, nhưng retry thiếu kiểm soát làm tăng tải và lặp side effect.

Test cần xác minh:
- Chỉ lỗi được phân loại retryable mới được retry.
- Số lần thử tối đa đúng.
- Backoff theo cấu hình.
- Jitter nếu được yêu cầu.
- Retry dùng cùng operation identity.
- Hết retry thì tiến trình chuyển trạng thái phù hợp.
- Không retry vô hạn với lỗi permanent.
- Retry sau restart tiếp tục từ checkpoint bền vững.

### 10.1. Không retry mù khi kết quả chưa rõ

Nếu payment provider timeout, hệ thống nên truy vấn theo merchant reference hoặc idempotency key trước khi tạo payment intent mới. Test phải mô phỏng provider đã commit nhưng response mất, sau đó xác minh lần retry tra cứu kết quả cũ.

### 10.2. Retry ở nhiều tầng

Client, API gateway, service và message broker có thể cùng retry. Tổng số lần gọi thực tế có thể lớn hơn dự kiến.

Test tích hợp cần xác định:
- Tầng nào chịu trách nhiệm retry.
- Retry budget tổng.
- Deadline của request.
- Timeout mỗi bước.
- Cách tránh retry storm.
- Correlation ID và attempt number.

Không nhân retry vô hạn ở từng tầng. Hãy xác minh tổng hành vi theo chính sách.

## 11. Điểm gây lỗi và fault injection

Để kiểm tra phục hồi, cần chủ động tạo lỗi ở các ranh giới side effect. Fault injection có thể dùng mock có trạng thái, proxy mạng, test hook hoặc sandbox dependency.

### 11.1. Danh sách điểm gây lỗi

Với quy trình order minh họa, có thể inject lỗi:
1. Trước khi tạo order.
2. Sau khi insert order nhưng trước commit.
3. Sau khi commit order.
4. Sau khi giữ inventory.
5. Sau khi provider nhận payment request nhưng trước response.
6. Sau khi provider commit nhưng response bị mất.
7. Sau khi payment được xác nhận nhưng trước khi cập nhật order.
8. Sau khi ghi outbox nhưng trước publish.
9. Sau khi publish nhưng trước khi đánh dấu outbox sent.
10. Sau khi consumer commit nhưng trước ack.
11. Sau khi mọi side effect hoàn tất nhưng trước khi trả response.

Mỗi điểm tạo ra một trạng thái khác nhau. Không gộp mọi lỗi thành một test “dependency unavailable”.

### 11.2. Fault injection phải có tính xác định

Nên dùng:
- Test hook tại ranh giới đã xác định.
- Stub có thể cấu hình trả lỗi ở lần gọi thứ N.
- Proxy có thể ngắt response sau khi upstream đã xử lý.
- Barrier để điều khiển thứ tự concurrency.
- Fake clock để kiểm tra timeout/backoff.
- Sandbox có khả năng tra cứu giao dịch.

Tránh phụ thuộc vào sleep dài hoặc lỗi mạng ngẫu nhiên. Test cần tái lập để kết quả có thể điều tra.

### 11.3. Kiểm tra lỗi xảy ra đúng một lần

Có thể cấu hình dependency:
- Lần đầu thành công, lần thứ hai timeout.
- Nhận request và commit nhưng không gửi response.
- Trả 503 trong một số attempt rồi phục hồi.
- Trả lỗi permanent ngay từ đầu.
- Gửi callback trùng hoặc callback đến trễ.

Ghi lại số lần gọi và side effect để xác minh retry policy.

## 12. Thiết kế test case theo điểm lỗi

Một test case fault recovery nên mô tả rõ trigger, điểm lỗi và oracle.

| Trường | Nội dung |
|---|---|
| Test Case ID | Mã duy nhất |
| Requirement/Flow ID | Quy tắc hoặc luồng nghiệp vụ |
| Initial state | Trạng thái dữ liệu ban đầu |
| Request/Command | Đầu vào kích hoạt luồng |
| Failure point | Bước và thời điểm inject lỗi |
| Failure type | Timeout, rejection, crash, connection loss... |
| Confirmed effects | Side effect đã xác nhận trước lỗi |
| Unknown effects | Side effect chưa rõ kết quả |
| Expected response | Status, body, error code |
| Expected final/intermediate state | Trạng thái từng resource |
| Compensation | Hành động bù trừ cần có |
| Retry policy | Có retry, bao nhiêu lần, cùng key nào |
| Forbidden effects | Những thay đổi không được xảy ra |
| Evidence | DB snapshot, provider reference, event ID, logs |
| Recovery trigger | Callback, retry, scheduler hoặc operator |
| Traceability | Requirement, Test ID, build và run ID |

### 12.1. Expected result theo từng bước

Không ghi một kết quả chung như “đã rollback”. Hãy ghi:
- Order có tồn tại không?
- Reservation có tồn tại không?
- Payment provider đã xử lý chưa?
- Ledger đã ghi chưa?
- Outbox event có chưa?
- Event đã publish chưa?
- Consumer đã tạo side effect chưa?
- Compensation đã hoàn tất chưa?

Nếu có trạng thái chưa rõ, ghi rõ cách xác minh và trạng thái chờ được phép.

## 13. Ví dụ xuyên suốt: thanh toán timeout sau khi giữ tồn kho

Giả sử quy tắc:
- Request hợp lệ tạo một order.
- Hệ thống giữ đủ tồn kho trước khi thanh toán.
- Payment provider nhận một payment intent cho order.
- Order chỉ chuyển PAID sau khi có xác nhận thanh toán.
- Nếu provider không xử lý thanh toán, hệ thống giải phóng reservation và đưa order về trạng thái phù hợp.
- Mỗi order chỉ có một payment intent hiệu lực theo idempotency key.

### 13.1. Trạng thái ban đầu

- Không có order cho operation key.
- Tồn kho sản phẩm là 10.
- Không có reservation.
- Không có payment intent.
- Không có ledger entry.
- Không có OrderConfirmed event.

### 13.2. Kịch bản provider đã commit nhưng response bị mất

1. Client gửi request tạo order với key K-100.
2. Order service tạo order O-100.
3. Inventory service giữ 2 sản phẩm.
4. Payment service gửi request tới provider với idempotency key ổn định.
5. Provider tạo payment intent P-100.
6. Response từ provider bị mất trên đường về.
7. Order service nhận timeout và đánh dấu kết quả thanh toán chưa rõ.
8. Client nhận response theo contract, có thể là trạng thái đang xử lý hoặc lỗi có thể tra cứu.
9. Worker reconciliation truy vấn provider bằng reference.
10. Nếu provider xác nhận intent đã tạo và chưa capture, hệ thống tiếp tục quy trình theo chính sách.

Expected:
- Chỉ một order O-100.
- Chỉ một reservation cho 2 sản phẩm.
- Chỉ một payment intent hiệu lực.
- Không có ledger PAID khi chưa capture/confirm.
- Không có OrderConfirmed event trước khi đủ điều kiện.
- Có trạng thái hoặc reference để tra cứu.
- Retry cùng key không tạo intent thứ hai.

### 13.3. Kịch bản provider xác nhận từ chối

Nếu provider xác nhận payment bị từ chối:
- Order chuyển sang PAYMENT_FAILED hoặc trạng thái được định nghĩa.
- Reservation được giải phóng đúng một lần nếu chính sách yêu cầu.
- Không có ledger capture thành công.
- Không phát OrderConfirmed.
- Event PaymentFailed hoặc OrderPaymentFailed được phát theo contract.
- Retry cùng key trả kết quả nhất quán; muốn thanh toán lại phải dùng quy trình hoặc attempt mới được cho phép.

### 13.4. Kịch bản compensation thất bại

Giả lập inventory service timeout khi giải phóng reservation:
- Order không được đánh dấu CANCELLED hoàn tất nếu contract yêu cầu chờ release.
- Reservation vẫn được ghi nhận là chưa giải phóng hoặc đang chờ.
- Saga chuyển COMPENSATING hoặc MANUAL_REVIEW theo chính sách.
- Worker retry compensation với cùng operation identity.
- Gửi lại lệnh release không làm tồn kho tăng gấp đôi.
- Sau khi release thành công, trạng thái order và reservation được đồng bộ.

## 14. Kiểm tra restart và phục hồi tiến trình

Một lỗi có thể làm process hoặc worker dừng sau khi đã commit side effect nhưng trước khi lưu checkpoint tiếp theo.

Test cần:
1. Khởi chạy luồng.
2. Cho hoàn tất một hoặc nhiều side effect.
3. Dừng process tại điểm đã xác định.
4. Khởi động lại worker/service.
5. Cho recovery job tiếp tục.
6. Xác minh tiến trình không bỏ sót hoặc lặp side effect.
7. Kiểm tra trạng thái cuối và lịch sử attempt.

### 14.1. Checkpoint phải bền vững

Nếu trạng thái tiến trình chỉ nằm trong memory, restart có thể làm mất thông tin về bước đã hoàn tất. Test nên xác minh checkpoint hoặc saga state được lưu bền vững trước khi worker chuyển sang bước tiếp theo theo contract.

### 14.2. Recovery nhiều lần

Restart nhiều lần tại cùng một điểm để xác minh recovery idempotent. Không nên chỉ test một lần restart thành công; lỗi có thể tái diễn trong quá trình phục hồi.

### 14.3. Lease và worker đồng thời

Nếu job được xử lý bằng worker có lease:
- Lease hết hạn có thể khiến worker khác nhận lại job.
- Worker cũ có thể vẫn đang chạy.
- Hai worker có thể cùng cố hoàn tất compensation.

Test cần xác minh fencing token, version hoặc cơ chế khóa ngăn worker cũ ghi đè kết quả mới. Kiểm tra side effect vẫn chỉ xảy ra đúng số lần.

## 15. Concurrency và race condition

Một phần side effect có thể được tạo bởi request đồng thời. Các test quan trọng gồm:
- Hai request cùng idempotency key.
- Hai request khác key nhưng cùng business key duy nhất.
- Hủy order trong khi payment đang xử lý.
- Callback payment đến cùng lúc với timeout reconciliation.
- Hai worker cùng chạy compensation.
- Event trùng đến nhiều consumer instance.

### 15.1. Điều kiện đồng thời phải được kiểm soát

Dùng barrier hoặc latch để đưa hai luồng đến cùng điểm trước khi cho tiếp tục. Ghi lại thứ tự sự kiện và trạng thái. Tránh dựa vào timing ngẫu nhiên.

### 15.2. Invariant nghiệp vụ

Ví dụ:
- Một order không thể vừa PAID vừa CANCELLED.
- Reservation không thể giải phóng nhiều hơn số lượng đã giữ.
- Một idempotency key không tạo hai order.
- Một payment capture không tạo hai ledger entry.
- Event version cũ không ghi đè trạng thái mới.
- Compensation không đảo ngược một giao dịch đã hoàn tất hợp lệ.

Các invariant này nên được kiểm tra sau mọi interleaving được tạo.

## 16. Reconciliation và xử lý sai lệch

Reconciliation là quá trình so sánh trạng thái giữa các hệ thống để tìm và xử lý giao dịch không đồng nhất.

Ví dụ:
- Provider có payment intent nhưng order service không lưu reference.
- Order đã PAYMENT_FAILED nhưng reservation còn tồn tại.
- Outbox event đã publish nhưng chưa đánh dấu sent.
- Ledger có capture nhưng order chưa chuyển PAID.
- Worker đã hoàn tất compensation nhưng saga state chưa cập nhật.

### 16.1. Test reconciliation

Tạo fixture sai lệch có kiểm soát:
1. Chỉ ghi trạng thái ở một hệ thống.
2. Bỏ qua callback hoặc làm mất response.
3. Chạy reconciliation.
4. Xác minh hệ thống tìm được bản ghi bằng correlation/reference.
5. Kiểm tra hành động sửa trạng thái.
6. Chạy reconciliation lần hai.
7. Xác minh lần hai không tạo side effect mới.

### 16.2. Không tự sửa khi thiếu bằng chứng

Nếu hai hệ thống có dữ liệu mâu thuẫn và không xác định được kết quả, hệ thống có thể chuyển MANUAL_REVIEW. Test cần xác minh:
- Không tự đánh dấu thành công hoặc thất bại khi chưa đủ bằng chứng.
- Có thông tin để người vận hành điều tra.
- Không lộ dữ liệu nhạy cảm.
- Có cơ chế đóng hoặc tiếp tục case sau quyết định được phê duyệt.

### 16.3. Đối soát phải có giới hạn

Test cần kiểm tra:
- Cửa sổ thời gian truy vấn.
- Phân trang kết quả provider.
- Rate limit và retry.
- Giao dịch cũ hoặc đã đóng.
- Reference trùng.
- Dữ liệu đến trễ.
- Reconciliation chạy lặp và chạy đồng thời.

## 17. Quan sát và bằng chứng phục hồi

Một test recovery chỉ có thể kết luận chắc chắn khi có bằng chứng về trạng thái ở các hệ thống liên quan.

Bằng chứng có thể gồm:
- Request ID và correlation ID.
- Saga/operation ID.
- Idempotency key ở dạng an toàn.
- Order ID, reservation ID và payment reference.
- Event ID và version.
- Attempt number.
- Trạng thái trước/sau.
- Timestamp của từng bước.
- Kết quả compensation.
- Kết quả reconciliation.

Không ghi secret hoặc token đầy đủ vào log/test artifact. Dùng dữ liệu giả lập và che thông tin nhạy cảm.

### 17.1. Log, metric và trace

Test quan sát có thể xác minh:
- Lỗi có log đúng severity.
- Correlation ID nối được các bước.
- Retry và compensation có metric.
- Tiến trình stuck được phát hiện.
- Alert được phát theo ngưỡng đã định.
- Log không ghi payload nhạy cảm.

Không nên kiểm tra nguyên văn toàn bộ log nếu nội dung không thuộc contract. Ưu tiên event name, field cấu trúc và trace linkage.

### 17.2. Bằng chứng từ mock và hệ thống thật

Mock hữu ích để kiểm soát lỗi, nhưng mock call chỉ chứng minh code đã gọi collaborator. Với test tích hợp, cần xác minh trạng thái sandbox, outbox, broker test hoặc database để chứng minh side effect thực sự đã xảy ra.

## 18. Bộ test case mẫu

Các test dưới đây minh họa phạm vi cần kiểm tra. Expected response và trạng thái cụ thể phải theo contract của sản phẩm.

| Test ID | Điểm lỗi | Expected state và side effect |
|---|---|---|
| TC-REC-01 | Lỗi trước khi ghi order | Không có order, reservation, payment intent |
| TC-REC-02 | Lỗi khi ghi order trong transaction | Rollback order và order items |
| TC-REC-03 | Lỗi sau commit order, trước reservation | Order ở trạng thái có thể retry; không có reservation |
| TC-REC-04 | Reservation thành công, payment chưa gọi | Một reservation; recovery tiếp tục hoặc bù theo policy |
| TC-REC-05 | Provider timeout trước khi xử lý | Không có payment intent; retry có kiểm soát |
| TC-REC-06 | Provider commit, response bị mất | Tra cứu intent cũ; không tạo intent trùng |
| TC-REC-07 | Payment bị từ chối | Không ghi PAID; compensation theo policy |
| TC-REC-08 | Release reservation timeout | Giữ trạng thái chờ; retry idempotent |
| TC-REC-09 | Outbox commit, publisher dừng | Event còn trong outbox và được gửi sau restart |
| TC-REC-10 | Publish thành công, ack/mark sent mất | Có thể publish lại; consumer dedupe |
| TC-REC-11 | Consumer commit, ack mất | Redelivery không tạo side effect trùng |
| TC-REC-12 | Service restart giữa saga | Recovery từ checkpoint bền vững |
| TC-REC-13 | Hai request cùng idempotency key | Chỉ một nghiệp vụ được commit |
| TC-REC-14 | Callback và reconciliation đồng thời | Trạng thái cuối hợp lệ, không capture/refund trùng |
| TC-REC-15 | Compensation thất bại nhiều lần | Chuyển trạng thái cần xử lý, không giả báo hoàn tất |
| TC-REC-16 | Reconciliation chạy hai lần | Lần sau không tạo side effect mới |
| TC-REC-17 | Event đến sai thứ tự | Version/state guard ngăn ghi đè trạng thái |
| TC-REC-18 | Hết retry budget | Trạng thái và cảnh báo theo policy |
| TC-REC-19 | Timeout sau khi mọi side effect hoàn tất | Retry trả kết quả cũ, không tạo thêm tác dụng phụ |
| TC-REC-20 | User không có quyền retry/tra cứu | Không tiết lộ hoặc thay đổi operation của user khác |

### 18.1. Phân nhóm theo mức rủi ro

Ưu tiên test có thể gây:
- Ghi nhận thanh toán sai.
- Mất hoặc giữ tồn kho vô thời hạn.
- Tạo giao dịch hoặc order trùng.
- Phát event sai trạng thái.
- Không thể phục hồi sau restart.
- Rò rỉ dữ liệu giữa tenant.
- Không phát hiện giao dịch sai lệch.

Các lỗi chỉ ảnh hưởng log hoặc metadata có thể có mức ưu tiên khác, tùy hậu quả và khả năng phát hiện.

## 19. Quy trình thực hiện một test recovery

Một quy trình có thể dùng cho từng điểm lỗi:

1. Đọc requirement, API contract và state transition liên quan.
2. Xác định side effect và commit boundary.
3. Chọn trạng thái ban đầu có thể tái lập.
4. Ghi expected state của từng resource.
5. Chọn failure point và loại lỗi.
6. Inject lỗi theo cách xác định.
7. Gửi request hoặc kích hoạt command.
8. Thu response và correlation ID.
9. Kiểm tra side effect đã xác nhận, chưa xảy ra và chưa rõ.
10. Chạy retry, compensation hoặc reconciliation theo kịch bản.
11. Xác minh trạng thái cuối và invariant.
12. Chạy lại thao tác để kiểm tra idempotency.
13. Lưu bằng chứng và liên kết Requirement ID/Test Case ID.
14. Dọn dữ liệu fixture và dependency sandbox.

### 19.1. Tách assertion theo giai đoạn

Có thể chia thành:
- Assertion ngay sau lỗi.
- Assertion sau retry.
- Assertion sau compensation.
- Assertion sau reconciliation.
- Assertion sau restart.

Cách chia này giúp phân biệt hệ thống sai ngay sau lỗi với hệ thống phục hồi sai ở bước tiếp theo.

### 19.2. Timeout của test không phải timeout của hệ thống

Test runner có thể timeout trong khi hệ thống vẫn đang xử lý. Cần phân biệt:
- Request timeout phía client.
- Timeout gateway.
- Timeout dependency.
- Timeout test runner.
- Deadline của saga hoặc job.

Bằng chứng cần ghi timeout nào đã xảy ra. Không dùng một timeout duy nhất rồi suy ra mọi tầng đã dừng.

## 20. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách khắc phục |
|---|---|---|
| Thấy response lỗi thì giả định không có side effect | Bỏ sót dữ liệu đã commit | Kiểm tra từng resource và dependency |
| Retry request với key mới sau timeout | Tạo giao dịch trùng | Giữ operation identity và tra cứu kết quả |
| Rollback database rồi cho rằng provider cũng rollback | Trạng thái phân tán không nhất quán | Dùng compensation hoặc reconciliation |
| Xem timeout là provider chưa xử lý | Tạo payment intent trùng | Mô phỏng commit rồi mất response |
| Chỉ kiểm tra HTTP response | Bỏ sót reservation, event hoặc ledger | Kiểm tra state và evidence bên ngoài |
| Compensation không idempotent | Giải phóng hoặc hoàn tiền nhiều lần | Retry cùng compensation identity |
| Bỏ qua compensation failure | Tiến trình bị kẹt nhưng báo hoàn tất | Giữ trạng thái chờ và retry có kiểm soát |
| Không test restart | Mất checkpoint hoặc lặp bước | Dừng process tại từng ranh giới |
| Dùng sleep để tạo race | Test flaky | Dùng barrier, latch hoặc test hook |
| Chỉ mock provider | Không chứng minh side effect thực | Dùng sandbox hoặc trạng thái fake có kiểm soát |
| Không kiểm tra event trùng | Consumer xử lý nhiều lần | Dedupe theo event ID/version |
| Không đối soát trạng thái mâu thuẫn | Giao dịch treo lâu dài | Thiết kế reconciliation và manual review |
| Gộp lỗi permanent và transient | Retry vô ích hoặc bỏ lỡ phục hồi | Phân loại exception rõ |
| Không ghi correlation/reference | Không thể điều tra | Lưu ID liên kết qua các service |

## 21. Mẫu báo cáo lỗi một phần và phục hồi

~~~text
Test Case: TC-REC-06
Requirement: REQ-ORDER-PAYMENT-09
Operation ID: OP-100
Order ID: O-100
Failure point: Payment provider response lost after provider commit
Failure type: Unknown outcome / timeout

Initial state:
  order: absent
  reservation: absent
  payment intent: absent

Confirmed before failure:
  order: O-100 created
  reservation: R-100 for quantity 2
  provider payment reference: unknown to caller

Expected after timeout:
  order: PAYMENT_PENDING or RECONCILIATION_REQUIRED
  reservation: held once
  payment ledger: no captured payment
  OrderConfirmed event: absent
  operation reference: queryable

Recovery:
  query provider with stable idempotency/reference
  reuse existing payment intent if found
  do not create a second intent

Final assertions:
  order count for operation: 1
  reservation count: 1
  effective payment intent count: 1
  captured ledger entry count: 0 until confirmed
  duplicate business event count: 0

Evidence:
  request trace: TRACE-100
  saga ID: SAGA-100
  provider reference: PAY-100
  database snapshot: SNAP-100
  event query: EVT-100

Result: PASS / FAIL / BLOCKED
~~~

Đây là mẫu minh họa. Báo cáo thật cần lấy ID và trạng thái từ test run. Không đưa token, credential hoặc dữ liệu cá nhân thật vào artifact.

## 22. Checklist review

**Luồng và side effect**
- Từng bước nghiệp vụ và ranh giới commit đã được mô tả?
- Side effect nội bộ và bên ngoài đã được liệt kê?
- Có phân biệt chưa thực hiện, đã xác nhận và chưa rõ kết quả?
- Có xác định trạng thái tạm thời và trạng thái cuối?

**Failure injection**
- Có test lỗi trước, trong và sau commit?
- Có mô phỏng provider commit nhưng response bị mất?
- Có kiểm tra timeout, crash, rejection và event redelivery?
- Failure point có thể tái lập mà không phụ thuộc sleep ngẫu nhiên?

**Retry và compensation**
- Lỗi retryable và permanent đã được phân loại?
- Retry có giới hạn và dùng cùng operation identity?
- Idempotency được kiểm tra cả khi request đồng thời?
- Compensation có idempotent?
- Compensation failure có trạng thái chờ và đường phục hồi?
- Không giả định rollback nội bộ hoàn tác side effect bên ngoài?

**Restart và reconciliation**
- Checkpoint được lưu bền vững?
- Worker restart có tiếp tục đúng bước?
- Reconciliation tìm được giao dịch bằng reference?
- Chạy reconciliation lần hai không tạo side effect mới?
- Sai lệch không thể tự giải quyết được chuyển manual review?

**Trạng thái và bằng chứng**
- Có kiểm tra order, reservation, payment, ledger, event và notification?
- Có kiểm tra forbidden side effects?
- Có xác minh event trùng và event sai thứ tự?
- Correlation ID, operation ID và evidence liên kết được các service?
- Test phân biệt lỗi ứng dụng với lỗi môi trường?
- Cleanup không xóa bằng chứng cần thiết trước khi xác minh?

## 23. Kết luận

Thất bại sau khi đã tạo một phần tác dụng phụ cần được kiểm thử theo từng ranh giới thực thi và commit. Response lỗi không cho biết đầy đủ điều gì đã xảy ra ở database, dependency, broker hoặc worker. Test phải phân biệt side effect chưa thực hiện, đã xác nhận và chưa rõ kết quả; sau đó xác minh retry, compensation, restart và reconciliation đưa hệ thống đến trạng thái được hợp đồng cho phép.

Một bộ test recovery có giá trị cần inject lỗi tại các điểm cụ thể, ghi trạng thái của từng resource, kiểm tra invariant và chứng minh thao tác lặp không tạo side effect trùng. Với quy trình phân tán, compensation và reconciliation là các hành động nghiệp vụ riêng cần được kiểm tra như những luồng có thể thất bại. Khi failure point, operation identity, trạng thái trước/sau và evidence được liên kết với Requirement ID và Test Case ID, nhóm có thể đánh giá khả năng phục hồi bằng kết quả quan sát được thay vì chỉ dựa vào response hoặc log.
