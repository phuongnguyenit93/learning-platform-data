# Idempotency trước thao tác có tác dụng phụ

Một thao tác có tác dụng phụ làm thay đổi trạng thái bên ngoài lần gọi hiện tại: tạo đơn hàng, trừ tiền, giữ chỗ, tăng số dư, gửi thông báo hoặc phát hành một sự kiện. Nếu client bị timeout sau khi server đã thực hiện thao tác nhưng trước khi nhận phản hồi, client không thể biết chắc thao tác đã thành công hay chưa. Gửi lại yêu cầu có thể tạo tác dụng phụ lần thứ hai. Idempotency giải quyết tình huống này bằng cách nhận diện các lần gửi thuộc cùng một ý định nghiệp vụ và bảo đảm chúng không tạo thêm hiệu ứng ngoài hợp đồng đã định.

Bài học thuộc chương **Timeout và retry**, trong module **VALIDATION_TESTING_TYPE_RELIABILITY_TEST**. Module tập trung vào kiểm thử độ tin cậy qua SLI/SLO, chạy dài hạn, fault injection, failover và khả năng khôi phục sau sự cố; người học cần xây dựng kịch bản đo lỗi phụ thuộc, quá tải, tính nhất quán dữ liệu và xác minh bằng chứng phục hồi theo RTO/RPO. Chủ đề này hướng dẫn đặt idempotency trước ranh giới có side effect, quản lý request lặp và trạng thái chưa rõ sau timeout, rồi kiểm thử để chứng minh dữ liệu không bị nhân đôi khi retry hoặc failover.

Sau bài học, người học có thể:

- Giải thích vì sao timeout không chứng minh một thao tác có side effect đã thất bại.
- Thiết kế idempotency key có phạm vi, thời hạn lưu và ràng buộc payload rõ ràng.
- Ghi nhận trạng thái thao tác nguyên tử với thay đổi nghiệp vụ trong phạm vi một transaction.
- Xử lý request trùng đồng thời, retry, crash và kết quả chưa xác định.
- Mở rộng idempotency qua message broker và dịch vụ bên ngoài bằng outbox, inbox hoặc cơ chế đối soát.
- Thiết kế fault injection và đo SLI/SLO, RTO/RPO cho thao tác có tác dụng phụ.

## 1. Vì sao cần idempotency trước side effect

Một thao tác được gọi là idempotent khi thực hiện lặp lại cùng một ý định không làm thay đổi kết quả cuối vượt quá một lần thực hiện logic. Ví dụ, đặt trạng thái đơn hàng thành CONFIRMED có thể idempotent nếu các lần gọi đều đưa đơn hàng về cùng trạng thái. Ngược lại, lệnh tăng số dư thêm 100.000 đồng không idempotent: gọi hai lần sẽ tăng thêm 200.000 đồng.

Các thao tác có rủi ro tạo hiệu ứng trùng thường gặp:

- Trừ tiền hoặc tạo giao dịch thanh toán.
- Tạo đơn hàng, vé, đặt chỗ hoặc yêu cầu hoàn tiền.
- Giảm tồn kho, cấp phát tài nguyên hoặc giữ lease.
- Gửi email, SMS, push notification hoặc webhook.
- Tạo tài khoản, phát hành chứng thư hoặc cấp mã truy cập.
- Phát thông điệp kích hoạt quy trình ở một dịch vụ khác.

### Timeout tạo ra kết quả chưa rõ

Giả sử client gửi yêu cầu thanh toán:

1. Client gửi request đến payment service.
2. Service ghi giao dịch và commit.
3. Service tạo response thành công.
4. Kết nối bị reset trước khi response đến client.
5. Client chỉ nhìn thấy timeout.

Tại thời điểm đó, giao dịch có thể đã thành công dù client không có bằng chứng. Nếu client tạo request mới với một danh tính mới, service có thể thu tiền lần thứ hai. Nếu client không retry, giao dịch có thể đã hoàn tất nhưng trải nghiệm người dùng vẫn hiển thị thất bại.

Vì vậy cần phân biệt:

- **Kết quả nghiệp vụ:** điều thực sự đã xảy ra, chẳng hạn giao dịch đã commit.
- **Kết quả quan sát được:** điều client nhận được trước khi deadline kết thúc.
- **Kết quả chưa xác định:** client không có đủ bằng chứng để kết luận thành công hay thất bại.

Idempotency cho phép client gửi lại cùng ý định nghiệp vụ bằng một khóa ổn định. Service tra cứu khóa đó và trả lại trạng thái hoặc kết quả đã ghi nhận thay vì lặp lại side effect.

## 2. Phân biệt idempotency, retry và exactly-once

Ba khái niệm liên quan nhưng có vai trò khác nhau:

| Khái niệm | Vai trò | Không tự bảo đảm |
| --- | --- | --- |
| Retry | Gửi lại khi gặp lỗi tạm thời hoặc chưa nhận được phản hồi | Không ngăn side effect trùng |
| Idempotency | Nhận diện các lần gửi thuộc cùng một ý định và giới hạn hiệu ứng lặp | Không tự làm cho mọi dịch vụ bên ngoài có tính idempotent |
| Exactly-once effect | Một hiệu ứng nghiệp vụ được áp dụng đúng một lần trong một phạm vi được xác định | Không phải bảo đảm tổng quát của mạng hoặc mọi hệ thống phân tán |

Mạng có thể làm mất request, response hoặc ACK. Producer có thể gửi lại thông điệp; consumer có thể xử lý xong nhưng ACK bị mất; client có thể timeout sau commit. Do đó, hệ thống thường phải chấp nhận truyền tải ít nhất một lần và xây dựng idempotency/deduplication tại ranh giới xử lý.

Nên mô tả chính xác phạm vi bảo đảm, ví dụ: “mỗi idempotency key trong phạm vi tenant và endpoint chỉ tạo tối đa một giao dịch thanh toán trong thời hạn lưu khóa”. Phát biểu này kiểm chứng được hơn câu “API chạy exactly once”.

## 3. Thiết kế idempotency key

Idempotency key là định danh ổn định của một ý định nghiệp vụ. Client tạo khóa trước lần gửi đầu tiên, lưu khóa cùng payload và sử dụng lại khóa đó cho mọi lần retry của cùng thao tác.

Ví dụ:

    POST /payments
    Idempotency-Key: pay-order-8421
    Content-Type: application/json

    {
      "orderId": "order-8421",
      "amount": 125000,
      "currency": "VND"
    }

Khi service tiếp nhận lần đầu, nó tạo operation record gắn với khóa. Nếu client timeout rồi gửi lại cùng request với cùng khóa, service trả lại kết quả đã lưu hoặc trạng thái đang xử lý. Nếu client dùng khóa mới, service có thể hiểu đó là một ý định mới.

### Các thuộc tính của khóa

1. **Ổn định qua retry:** cùng một thao tác logic phải dùng cùng khóa kể cả khi client restart hoặc kết nối thay đổi.
2. **Duy nhất trong phạm vi:** tránh trùng giữa các thao tác độc lập. Có thể dùng UUID hoặc mã được tạo từ định danh nghiệp vụ và attempt logic phù hợp.
3. **Có phạm vi sở hữu:** thường kết hợp tenant/user, loại thao tác và endpoint để tránh hai caller khác nhau vô tình dùng chung khóa.
4. **Không chứa bí mật:** không đưa access token, thông tin thẻ hoặc dữ liệu cá nhân nhạy cảm vào khóa.
5. **Được lưu đủ lâu:** thời hạn lưu phải bao phủ retry window, thời gian xử lý bất đồng bộ và nhu cầu đối soát.

Không nên tạo idempotency key từ timestamp đơn thuần vì độ phân giải có thể không đủ và hai thao tác có thể trùng thời điểm. Không nên dùng lại một khóa cho hai ý định nghiệp vụ khác nhau.

### Ràng buộc payload bằng request fingerprint

Service nên lưu fingerprint của payload đã chuẩn hóa cùng idempotency key. Khi khóa được gửi lại:

- Cùng khóa, cùng fingerprint: trả lại operation hoặc kết quả cũ.
- Cùng khóa, fingerprint khác: trả lỗi xung đột; không thực hiện side effect.
- Khóa chưa tồn tại: tạo operation mới theo quy trình nguyên tử.

Fingerprint nên được tính trên các trường có ý nghĩa nghiệp vụ sau khi chuẩn hóa, không phụ thuộc thứ tự thuộc tính JSON hoặc metadata không liên quan. Cần xác định rõ trường nào được phép thay đổi giữa các lần gửi.

## 4. Lưu operation record và trạng thái xử lý

Một API đáng tin cậy cần lưu trạng thái thao tác có thể truy vấn. Một mô hình đơn giản:

| Trạng thái | Ý nghĩa | Hành động khi nhận lại cùng khóa |
| --- | --- | --- |
| ACCEPTED | Request đã được ghi nhận | Trả operation ID và trạng thái đã tiếp nhận |
| IN_PROGRESS | Side effect hoặc quy trình đang thực thi | Trả trạng thái đang xử lý; không chạy song song lần nữa |
| SUCCEEDED | Kết quả cuối đã được ghi bền vững | Phát lại response đã lưu |
| FAILED_RETRYABLE | Lỗi tạm thời, có thể tiếp tục theo chính sách | Tiếp tục cùng operation và cùng khóa |
| FAILED_FINAL | Lỗi cuối cùng đã được xác nhận | Phát lại kết quả lỗi đã lưu |
| UNKNOWN | Chưa đủ bằng chứng để kết luận | Tra cứu hoặc đối soát; không tự tạo operation mới |

UNKNOWN có thể là trạng thái nhận biết ở client hoặc trạng thái điều phối phía service. Không được chuyển thành FAILED_FINAL chỉ vì một timeout. Nếu side effect có thể đã xảy ra, cần tra cứu bằng transaction ID, provider reference hoặc nguồn dữ liệu có thẩm quyền.

Ví dụ schema minh họa:

    CREATE TABLE idempotency_record (
        scope_id          VARCHAR(120) NOT NULL,
        idempotency_key   VARCHAR(160) NOT NULL,
        request_hash      VARCHAR(128) NOT NULL,
        operation_id      VARCHAR(80) NOT NULL,
        status            VARCHAR(32) NOT NULL,
        response_code     INTEGER,
        response_body     TEXT,
        created_at        TIMESTAMP NOT NULL,
        updated_at        TIMESTAMP NOT NULL,
        PRIMARY KEY (scope_id, idempotency_key),
        UNIQUE (operation_id)
    );

Đây là schema khái niệm; kiểu dữ liệu, index và chính sách lưu trữ cần điều chỉnh theo hệ quản trị. Khóa duy nhất trên (scope_id, idempotency_key) là hàng rào quan trọng để hai request đồng thời không cùng tạo hai operation record.

## 5. Ghi idempotency và side effect một cách nguyên tử

Trong phạm vi một cơ sở dữ liệu, cách an toàn là dùng transaction để ghi nhận idempotency key, thay đổi nghiệp vụ và kết quả cuối theo một ranh giới commit rõ ràng.

Luồng khái quát:

1. Client gửi request cùng idempotency key.
2. Service chuẩn hóa payload và tính request fingerprint.
3. Service thử tạo idempotency record với khóa duy nhất.
4. Nếu khóa đã tồn tại, đọc record và so sánh fingerprint.
5. Nếu record đã có kết quả cuối, trả lại kết quả đã lưu.
6. Nếu record đang xử lý, trả operation ID/trạng thái hoặc chờ theo hợp đồng.
7. Nếu đây là request mới, thực hiện thay đổi nghiệp vụ và cập nhật record trong cùng transaction.
8. Commit transaction rồi mới trả response thành công.

Ví dụ pseudo-code:

    begin transaction

    record = insert idempotency_record(
        scope_id, key, request_hash, operation_id, 'IN_PROGRESS'
    ) on conflict do nothing

    if record was not inserted:
        existing = select idempotency_record
                   where scope_id = :scope
                     and idempotency_key = :key
        if existing.request_hash != request_hash:
            rollback
            return conflict
        if existing.status is final:
            commit
            return existing.saved_response
        commit
        return existing.operation_status

    apply_business_change()
    save_final_response_and_set_status('SUCCEEDED')
    commit

    return saved_response

Pseudo-code cần được triển khai theo khả năng transaction và cú pháp của hệ quản trị. Khi hai request cùng khóa đến đồng thời, unique constraint hoặc cơ chế khóa phải quyết định một request sở hữu operation; request còn lại đọc kết quả sau khi transaction phù hợp kết thúc.

### Vì sao cần transaction

Nếu service ghi idempotency record rồi crash trước khi ghi thay đổi nghiệp vụ, lần retry có thể nhìn thấy khóa đã tồn tại nhưng không biết cần tiếp tục hay trả kết quả. Nếu service ghi side effect trước rồi crash trước khi lưu kết quả idempotency, lần retry có thể tạo side effect lần hai.

Transaction giúp hai thay đổi trong cùng database commit hoặc rollback cùng nhau. Tuy nhiên, transaction database không bao trùm một API bên ngoài, SMS provider hoặc payment gateway. Những side effect qua mạng cần cơ chế bổ sung.

## 6. Xử lý request trùng đồng thời

Hai request cùng idempotency key có thể đến gần như đồng thời do client retry, proxy retry hoặc người dùng bấm nút nhiều lần. Chỉ kiểm tra “key chưa tồn tại” rồi insert mà không có ràng buộc đồng bộ sẽ tạo race condition:

1. Request A kiểm tra key và không thấy.
2. Request B cũng kiểm tra key và không thấy.
3. Cả hai cùng thực hiện side effect.
4. Cả hai cùng lưu kết quả hoặc ghi hai bản ghi.

Cần dùng unique constraint, atomic insert, transaction isolation hoặc khóa phân tán phù hợp. Ràng buộc ở database thường là hàng rào cuối cùng đáng tin cậy hơn một bước kiểm tra ở tầng ứng dụng.

### Quyết định khi khóa đã tồn tại

- Nếu request fingerprint khác, trả conflict.
- Nếu trạng thái SUCCEEDED hoặc FAILED_FINAL, trả lại kết quả cuối đã lưu.
- Nếu trạng thái IN_PROGRESS, trả operation ID và trạng thái đang chạy; có thể dùng Retry-After hoặc endpoint truy vấn.
- Nếu trạng thái FAILED_RETRYABLE, tiếp tục theo chính sách với cùng operation, có lease hoặc cơ chế đảm bảo chỉ một worker xử lý tại một thời điểm.
- Nếu trạng thái UNKNOWN, chuyển sang tra cứu/đối soát trước khi quyết định chạy lại side effect.

Không nên để request trùng chờ khóa vô hạn. Deadline, thời gian chờ lock và trạng thái đang xử lý cần được công bố rõ trong hợp đồng API.

## 7. Side effect ở hệ thống bên ngoài

Một database transaction không thể atomically commit cùng một hệ thống thanh toán hoặc nhà cung cấp email độc lập nếu không có giao thức phối hợp được cả hai bên hỗ trợ. Ví dụ, service có thể gọi payment gateway thành công rồi crash trước khi ghi kết quả về database. Lần retry không thể biết chỉ từ database local rằng gateway đã thu tiền.

Các cách xử lý:

### Truyền idempotency key sang provider

Nếu provider hỗ trợ, gửi một reference ổn định cho cùng ý định nghiệp vụ. Provider sẽ deduplicate request trong phạm vi và thời hạn mà họ cam kết. Lưu provider transaction ID và kết quả trả về để đối soát.

### Operation registry và tra cứu provider

Lưu operation trước khi gọi provider. Nếu response bị mất, dùng reference ổn định để tra cứu trạng thái giao dịch tại provider. Chỉ retry lệnh tạo side effect khi provider xác nhận chưa có giao dịch hoặc hợp đồng provider bảo đảm retry cùng key là an toàn.

### Saga và hành động bù trừ

Với quy trình nhiều dịch vụ, ghi nhận từng bước và trạng thái điều phối. Nếu một bước hoàn tất còn bước tiếp theo thất bại cuối cùng, chạy hành động bù trừ đã thiết kế, ví dụ hủy giữ chỗ hoặc hoàn tiền. Hành động bù trừ cũng cần idempotency key riêng và có thể được retry.

Không được tự động bù trừ khi kết quả bước gốc còn UNKNOWN. Nếu khoản tiền có thể đã được thu, gửi lệnh hoàn tiền mà chưa tra cứu có thể tạo một giao dịch hoàn không tương ứng.

## 8. Outbox và inbox cho message broker

Trong hệ thống bất đồng bộ, database và message broker thường không nằm trong cùng một transaction. Nếu service commit dữ liệu rồi publish event nhưng crash trước khi publish, consumer không nhận được sự kiện. Nếu publish thành công nhưng ACK bị mất, publisher có thể gửi lại.

### Transactional outbox

Service ghi thay đổi nghiệp vụ và một outbox record trong cùng transaction:

    begin transaction
      update orders set status = 'CONFIRMED'
       where order_id = :order_id;

      insert into outbox(event_id, aggregate_id, event_type, payload)
      values (:event_id, :order_id, 'OrderConfirmed', :payload);
    commit

Publisher đọc outbox và gửi event. Nếu gửi lại, event ID vẫn giữ nguyên. Publisher đánh dấu đã gửi sau khi nhận xác nhận theo chính sách. Có thể có duplicate delivery, nên consumer vẫn cần deduplicate.

### Inbox hoặc processed-event registry

Consumer ghi event ID đã xử lý cùng với thay đổi nghiệp vụ trong cùng transaction. Nếu event được giao lại, consumer thấy ID đã có và không áp dụng side effect lần nữa.

| Tình huống | Cách xử lý |
| --- | --- |
| Producer crash trước publish | Outbox record còn lại để publisher gửi sau |
| Broker nhận event nhưng ACK producer bị mất | Producer có thể gửi lại cùng event ID |
| Consumer crash trước commit | Transaction rollback; event có thể được xử lý lại |
| Consumer commit nhưng ACK broker bị mất | Event được giao lại; inbox nhận ra event ID đã xử lý |
| Replay event sau restore | Deduplication theo event ID và trạng thái nghiệp vụ |

Outbox/inbox không biến mạng thành exactly-once transport. Chúng giúp tạo hiệu ứng nghiệp vụ idempotent trong phạm vi transaction và định danh được thiết kế.

## 9. Thời hạn lưu khóa và vòng đời dữ liệu

Nếu xóa idempotency record quá sớm, một request cũ được gửi lại sau thời hạn có thể bị coi là thao tác mới. Nếu lưu mãi mãi, bảng record có thể tăng không giới hạn và làm chậm truy vấn.

Thời hạn retention cần xét:

- Deadline và retry window phía client.
- Thời gian xử lý bất đồng bộ và thời gian chờ provider.
- Khả năng retry sau outage hoặc failover.
- Thời gian lưu message và khả năng redelivery.
- Nhu cầu đối soát, khiếu nại và audit.
- Yêu cầu pháp lý hoặc nghiệp vụ về dữ liệu.

Có thể chuyển record cũ sang trạng thái archive hoặc lưu dấu vết tối thiểu sau khi hết thời hạn response replay. Nhưng nếu hệ thống vẫn có khả năng nhận lại request cũ, cần một quy tắc rõ để không tạo side effect mới ngoài ý muốn.

Không chỉ xóa record theo created_at. Một operation còn IN_PROGRESS hoặc UNKNOWN không nên bị dọn chỉ vì quá tuổi. Cần timeout xử lý, điều tra hoặc reconciliation trước khi đóng trạng thái.

## 10. Kiểm thử idempotency và fault injection

Kiểm thử cần tạo lỗi đúng quanh ranh giới side effect và xác minh số lượng hiệu ứng nghiệp vụ. Chỉ kiểm tra API trả HTTP 200 hoặc 500 là chưa đủ.

### Quy trình kiểm thử

1. Chọn thao tác có side effect và xác định nguồn dữ liệu có thẩm quyền.
2. Tạo idempotency key ổn định cho từng ý định nghiệp vụ.
3. Ghi trạng thái ban đầu, operation ID, transaction ID, event ID và số lượng side effect.
4. Chạy request bình thường để tạo baseline.
5. Gửi lại cùng request nhiều lần, gồm cả các request đồng thời.
6. Tiêm lỗi trước khi server nhận, trong lúc xử lý, sau commit và trước khi response đến client.
7. Tra cứu operation record và dữ liệu đích bằng định danh ổn định.
8. Retry cùng key; xác minh response được phát lại và side effect không tăng.
9. Thử cùng key nhưng payload khác; xác minh conflict và không có side effect mới.
10. Restart hoặc failover service ở các thời điểm khác nhau; xác minh operation được tiếp tục hoặc tra cứu an toàn.
11. Replay message hoặc outbox event; xác minh consumer deduplicate.
12. Đối soát dữ liệu, lưu bằng chứng và đánh giá SLI/SLO cùng RTO/RPO.

### Ma trận fault injection

| Kịch bản | Tác động có thể tạo ra | Điều cần xác minh |
| --- | --- | --- |
| Mất request trước khi service nhận | Client không biết request có đến hay chưa | Không có side effect; retry cùng key tạo tối đa một operation |
| Mất response trước khi commit | Client timeout, thao tác có thể chưa hoàn tất | Operation có thể tiếp tục an toàn hoặc được retry theo cùng key |
| Mất response sau commit | Client không nhận được kết quả dù side effect đã xảy ra | Retry trả kết quả cũ; không tạo side effect lần hai |
| Hai request cùng key đồng thời | Race condition ở bước kiểm tra và tạo record | Unique constraint chỉ cho một operation sở hữu key |
| Cùng key nhưng payload khác | Một khóa đại diện cho hai ý định khác nhau | Conflict được trả về; dữ liệu gốc không đổi |
| Crash giữa ghi operation và side effect | Trạng thái có thể bị bỏ dở | Transaction bảo đảm rollback hoặc record cho phép tiếp tục có kiểm soát |
| Provider xử lý nhưng response bị mất | Side effect bên ngoài có thể đã thành công | Tra cứu provider bằng reference; retry an toàn theo hợp đồng |
| Producer crash sau commit trước publish | Event chưa được gửi | Outbox còn record để publisher tiếp tục |
| Consumer commit nhưng ACK bị mất | Event có thể được giao lại | Inbox/dedup ngăn áp dụng side effect lần hai |
| Failover khi operation IN_PROGRESS | Worker cũ và worker mới có thể cùng tiếp tục | Lease/fencing ngăn xử lý song song; kết quả cuối được đối soát |
| Restore về recovery point cũ | Idempotency record hoặc business record có thể thiếu | Đối chiếu operation, transaction và event trước khi replay |
| Khóa hết retention rồi request cũ được gửi lại | Request có thể bị xem như mới | Hợp đồng retention và quy tắc xử lý request cũ được thực thi |

Một thử nghiệm chỉ hợp lệ nếu lỗi đã được tiêm và quan sát đúng vị trí. Nếu không chứng minh được response bị mất sau commit, không thể dùng lượt chạy đó để khẳng định tình huống nguy hiểm nhất đã được kiểm thử.

## 11. SLI/SLO cho thao tác có side effect

Tỷ lệ HTTP success không đo đầy đủ idempotency. Cần theo dõi cả kết quả nghiệp vụ, duplicate effect, trạng thái chưa rõ và thời gian giải quyết.

| SLI | Cách đo | Ý nghĩa |
| --- | --- | --- |
| Duplicate side-effect rate | Số hiệu ứng trùng trên tổng ý định nghiệp vụ | Đo tính đúng đắn của idempotency |
| Idempotency replay rate | Số request nhận lại kết quả cũ trên tổng request | Hiểu mức retry và redelivery |
| Key/payload conflict rate | Số lần cùng key có fingerprint khác | Phát hiện client dùng sai khóa |
| Unknown operation backlog | Số thao tác chưa xác định theo tuổi | Đo công việc cần tra cứu/đối soát |
| Operation completion rate | Thao tác đạt trạng thái cuối đúng hạn / thao tác được tiếp nhận | Đo khả năng hoàn tất nghiệp vụ |
| Reconciliation time | Thời gian từ lúc unknown đến khi có kết luận cuối | Đo khả năng giải quyết trạng thái mơ hồ |
| Provider mismatch rate | Chênh lệch giữa trạng thái local và provider | Đo tính nhất quán liên hệ thống |
| Retry amplification | Số lần gọi backend trên mỗi operation logic | Phát hiện retry storm |

SLO phải nêu rõ phạm vi khóa, cửa sổ đo, loại side effect và cách tính mẫu số. Ví dụ, mục tiêu có thể yêu cầu không có giao dịch thanh toán trùng trong tập kiểm thử, phần lớn thao tác được giải quyết trong deadline và mọi trạng thái unknown vượt ngưỡng tuổi phải có quy trình đối soát. Ngưỡng cụ thể cần dựa trên rủi ro nghiệp vụ và baseline.

### Bất biến nghiệp vụ cần kiểm tra

- Một idempotency key trong phạm vi xác định tạo tối đa một hiệu ứng nghiệp vụ.
- Cùng key và cùng payload luôn trả về cùng operation/result có ý nghĩa.
- Cùng key nhưng payload khác không thay đổi dữ liệu đã ghi.
- Mọi thao tác đã xác nhận thành công có bản ghi bền vững tương ứng.
- Mọi event đã áp dụng có event ID và trạng thái consumer có thể truy nguyên.
- Không có operation UNKNOWN bị âm thầm chuyển thành thành công hoặc thất bại.
- Replay sau failover không làm thay đổi kết quả cuối ngoài quy tắc.

## 12. Failover, khôi phục và bằng chứng RTO/RPO

Sau restart hoặc failover, service có thể mất cache idempotency trong bộ nhớ, worker đang xử lý có thể dừng và request cũ có thể được gửi lại. Nguồn sự thật phải là dữ liệu bền vững, không phải cache local.

Quy trình xác minh:

1. Ghi thời điểm phát hiện sự cố, bắt đầu failover và thời điểm service nhận request trở lại.
2. Kiểm tra operation registry, unique key và business record đã được phục hồi.
3. Kiểm tra outbox/inbox, provider reference và transaction log.
4. Xác định operation nào đã commit, đang chạy, chưa tiếp nhận hoặc còn unknown.
5. Khôi phục worker và lease theo cơ chế fencing để không có hai worker cùng thực hiện một operation.
6. Retry/replay bằng cùng idempotency key hoặc event ID.
7. Đối chiếu số lượng side effect và bất biến nghiệp vụ.
8. Theo dõi đến khi backlog unknown được giải quyết hoặc có chủ sở hữu cùng thời hạn rõ ràng.

### Đo RTO

RTO nên được đo đến khi luồng nghiệp vụ quan trọng có thể tiếp nhận và giải quyết thao tác trong giới hạn SLO, không chỉ đến khi API trả health check thành công. Với thao tác bất đồng bộ, cần tính cả thời gian khôi phục worker và xử lý backlog.

### Đo RPO

RPO cần xác định những operation record, transaction và event đã được xác nhận bền vững trước sự cố có còn sau restore/failover hay không. Dùng operation ID, transaction ID, event ID, sequence number hoặc log position để đối chiếu; không dựa riêng vào timestamp hoặc số lượng record.

### Hồ sơ bằng chứng

| Bằng chứng | Nội dung cần lưu |
| --- | --- |
| Request identity | Scope, idempotency key, request fingerprint |
| Operation state | Operation ID, trạng thái, thời điểm chuyển trạng thái |
| Business effect | Transaction ID, record ID, số lượng side effect |
| External provider | Provider reference, trạng thái tra cứu và response |
| Messaging | Event ID, outbox/inbox, offset và consumer state |
| Fault timeline | Thời điểm tiêm lỗi, commit, mất response, retry và phục hồi |
| Failover | Recovery point, lease/epoch, worker owner và thời điểm cutover |
| SLI/SLO | Duplicate rate, unknown backlog, completion latency, retry amplification |
| RTO/RPO | Timeline phục hồi và đối chiếu dữ liệu bền vững |

Không tuyên bố đạt RPO chỉ vì database đã khởi động hoặc API trả thành công. Phải xác minh các thao tác đã xác nhận commit và side effect tương ứng vẫn nhất quán sau khôi phục.

## 13. Những lỗi thường gặp

- **Tạo key mới mỗi lần retry:** service coi mỗi lần gửi là ý định mới và tạo side effect trùng. Hãy lưu và dùng lại khóa của thao tác logic.
- **Không kiểm tra payload:** cùng key có thể bị dùng cho yêu cầu khác. Hãy lưu fingerprint và trả conflict khi khác nội dung.
- **Chỉ kiểm tra key ở tầng ứng dụng:** hai request đồng thời có thể cùng vượt qua bước kiểm tra. Hãy dùng unique constraint hoặc cơ chế nguyên tử.
- **Ghi side effect trước idempotency record:** crash có thể khiến lần retry thực hiện side effect lần nữa. Hãy xác định ranh giới transaction hoặc provider reference.
- **Đánh dấu FAILED khi timeout:** thao tác có thể đã commit. Hãy giữ UNKNOWN và tra cứu nguồn có thẩm quyền.
- **Xóa khóa khi operation còn chạy:** request cũ có thể được thực hiện lại. Không dọn record đang IN_PROGRESS hoặc UNKNOWN khi chưa xử lý.
- **Cho rằng database transaction bao trùm provider:** transaction local không rollback được giao dịch bên ngoài. Dùng provider idempotency, query hoặc saga.
- **Không deduplicate ở consumer:** broker redelivery có thể áp dụng event hai lần. Ghi event ID cùng thay đổi nghiệp vụ trong transaction.
- **Dùng cache local làm nguồn idempotency:** restart hoặc failover làm mất trạng thái. Lưu bền vững và có cơ chế truy vấn nhất quán.
- **Không tính retry ở nhiều tầng:** số lần gọi backend có thể tăng theo cấp số nhân. Thống nhất retry owner, deadline và budget.
- **Đóng đối soát khi còn UNKNOWN:** rủi ro bị đẩy sang vận hành. Giữ backlog có chủ sở hữu và thời hạn xử lý.

## 14. Bài tập vận dụng

Một dịch vụ bán vé nhận yêu cầu thanh toán. Client gửi request với idempotency key, service gọi payment provider, provider đã thu tiền nhưng response bị mất khi kết nối reset. Service chưa kịp ghi provider transaction ID vào database. Sau đó client retry và hệ thống đồng thời thực hiện failover sang instance khác.

Hãy thiết kế cách xử lý và kiểm thử, trả lời:

1. Những định danh nào cần được tạo và lưu trước khi gọi provider?
2. Làm thế nào dùng cùng idempotency key hoặc provider reference để tra cứu giao dịch đã thu tiền?
3. Vì sao instance mới không được tự gọi lệnh thu tiền với một khóa mới?
4. Cần có những trạng thái operation nào để biểu diễn kết quả chưa rõ và xử lý tiếp sau failover?
5. Nếu provider không hỗ trợ idempotency hoặc query theo reference, cần quy trình đối soát nào trước khi retry?
6. Làm thế nào kiểm tra hai request đồng thời không tạo hai operation và cùng key nhưng payload khác bị từ chối?
7. Những bằng chứng nào chứng minh không có khoản thu trùng và RTO/RPO đạt mục tiêu?

Một lời giải tốt phải xác định được ranh giới side effect ở provider, dùng định danh ổn định, giữ trạng thái UNKNOWN khi thiếu bằng chứng, tra cứu trước khi retry và đối soát dữ liệu sau failover. Nếu không thể xác định provider đã thực hiện giao dịch hay chưa, hệ thống cần chuyển sang quy trình xử lý có kiểm soát thay vì gửi lệnh thu mới.

## Kết luận

Idempotency cần được thiết kế trước ranh giới có side effect để request lặp không tạo thêm hiệu ứng ngoài ý muốn. Client phải giữ khóa ổn định; service cần ràng buộc khóa với payload, lưu operation record bền vững và xử lý request đồng thời bằng cơ chế nguyên tử. Với database, transaction có thể gắn idempotency record với thay đổi nghiệp vụ; với provider và message broker, cần reference ổn định, outbox/inbox, tra cứu hoặc hành động bù trừ. Kiểm thử phải làm mất response trước và sau commit, tạo request trùng đồng thời, restart và failover; sau đó xác minh bất biến dữ liệu, SLI/SLO và bằng chứng phục hồi theo RTO/RPO.
