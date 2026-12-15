# Yêu cầu giao dịch, tính nhất quán và khả năng chấp nhận độ trễ

Một hệ thống đặt vé phải bảo đảm hai người không thể cùng xác nhận một ghế. Nếu người dùng vừa thanh toán xong nhưng màn hình vẫn báo “chưa thanh toán” trong vài giây, trải nghiệm có thể gây hoang mang. Một trang tin tức có thể chấp nhận bài đăng mới xuất hiện chậm vài giây ở một số khu vực. Một hệ thống ghi nhận cảm biến có thể ưu tiên nhận dữ liệu liên tục, rồi tổng hợp và sửa sai lệch sau đó.

Cả ba hệ thống đều lưu dữ liệu, nhưng yêu cầu giao dịch, tính nhất quán và độ trễ rất khác nhau. Chọn một hệ quản trị cơ sở dữ liệu hoặc kiến trúc lưu trữ chỉ dựa vào tốc độ ghi, số lượng người dùng hay nhãn “SQL/NoSQL” dễ dẫn tới thiết kế không đáp ứng nghiệp vụ.

**Lựa chọn giải pháp dữ liệu bắt đầu từ những gì nghiệp vụ cần bảo đảm và những gì nghiệp vụ có thể chấp nhận khi hệ thống chậm, mất kết nối hoặc các bản sao chưa đồng bộ.** Ta cần xác định thao tác nào phải nguyên tử, dữ liệu nào không được mâu thuẫn, người dùng có thể đọc dữ liệu cũ trong bao lâu, thời gian phản hồi tối đa là bao nhiêu và hệ thống nên hành xử thế nào khi một vùng mạng bị chia cắt.

Bài học thuộc chương **Lựa chọn giải pháp** của module DATABASE_FUNDAMENTALS. Nội dung giúp chuyển yêu cầu nghiệp vụ thành yêu cầu giao dịch và consistency, hiểu các mức cô lập và mô hình nhất quán, đánh giá độ trễ khi replication/đọc ghi đa vùng, và lựa chọn giữa giao dịch cục bộ, distributed transaction, Saga hoặc cập nhật bất đồng bộ.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Xác định invariant nghiệp vụ và thao tác nào phải được thực hiện nguyên tử.
- Phân biệt tính nhất quán của dữ liệu theo quy tắc nghiệp vụ với consistency model trong hệ phân tán.
- Giải thích ACID và chọn ranh giới transaction phù hợp.
- Nhận diện các bất thường concurrency và hiểu trade-off của isolation level.
- Phân biệt strong/linearizable consistency, serializability, causal consistency, read-your-writes, bounded staleness và eventual consistency.
- Đánh giá ảnh hưởng của synchronous/asynchronous replication, quorum và replica lag.
- Giải thích CAP và PACELC theo cách gắn với hành vi khi phân vùng mạng và độ trễ bình thường.
- Ước lượng latency budget cho thao tác đọc/ghi, đặc biệt khi cần đồng bộ giữa các vùng.
- Chọn cách xử lý workflow xuyên nhiều service bằng transaction cục bộ, outbox, Saga hoặc distributed transaction.
- So sánh các phương án dựa trên tính đúng đắn, latency, availability, khả năng vận hành và chi phí.
- Viết tiêu chí kiểm thử để xác nhận hệ thống đáp ứng các cam kết đã chọn.

## 2. Bắt đầu từ yêu cầu nghiệp vụ

Trước khi so sánh DBMS, hãy mô tả các thao tác quan trọng và hậu quả nếu dữ liệu sai hoặc cũ.

### 2.1. Xác định invariant

**Invariant** là điều kiện phải luôn đúng theo quy tắc nghiệp vụ, kể cả khi nhiều request xảy ra đồng thời hoặc hệ thống gặp lỗi.

Ví dụ:

- Một ghế chỉ được có tối đa một vé đã xác nhận.
- Số dư tài khoản không được âm nếu sản phẩm không cho phép thấu chi.
- Tổng số lượng phân bổ không vượt quá số lượng tồn có thể bán.
- Một mã giao dịch bên ngoài chỉ được ghi nhận một lần.
- Một đơn đã thanh toán không thể bị chuyển ngược về trạng thái chưa thanh toán bằng event cũ.
- Mỗi chi tiết đơn hàng phải tham chiếu một đơn hàng tồn tại.

Invariant phải được viết rõ. “Dữ liệu phải chính xác” chưa đủ để thiết kế transaction hoặc constraint.

### 2.2. Xác định thao tác và ranh giới nguyên tử

Hãy mô tả từng thao tác theo các câu hỏi:

- Những bản ghi nào phải thay đổi cùng nhau?
- Nếu chỉ một bước thành công thì trạng thái có chấp nhận được không?
- Có cần kiểm tra và cập nhật dữ liệu trong cùng một transaction không?
- Có side effect bên ngoài database như thanh toán, gửi email hoặc publish event không?
- Có thể chạy lại thao tác mà không tạo hiệu ứng hai lần không?

Ví dụ, xác nhận đơn có thể cần tạo order, tạo order items, giữ tồn kho và ghi idempotency record. Những thay đổi nằm trong cùng một database có thể nằm trong một transaction cục bộ. Gọi cổng thanh toán bên ngoài không tự động nằm trong transaction đó.

### 2.3. Xác định độ cũ có thể chấp nhận

Đối với mỗi loại dữ liệu, hỏi:

- Người dùng có thể nhìn thấy dữ liệu cũ trong bao lâu?
- Sau khi ghi, chính người ghi có phải đọc thấy kết quả ngay không?
- Người dùng khác có cần thấy thay đổi ngay không?
- Có chấp nhận kết quả tạm thời khác nhau giữa hai khu vực không?
- Nếu dữ liệu chưa đồng bộ, thao tác tiếp theo có thể gây thiệt hại gì?

Ví dụ:

| Dữ liệu/thao tác | Độ cũ có thể chấp nhận | Lý do |
|---|---|---|
| Số dư trước khi xác nhận chuyển tiền | Không chấp nhận số dư cũ gây chi vượt | Bảo vệ invariant tài chính |
| Trạng thái thanh toán vừa xác nhận | Người trả tiền cần thấy kết quả của chính mình | Tránh gửi lại hoặc hiểu nhầm |
| Số lượt xem bài viết | Có thể trễ vài giây/phút | Không quyết định quyền sở hữu tiền/tài sản |
| Danh sách sản phẩm | Có thể chấp nhận cache cũ ngắn hạn | Thường có thể xác minh giá/tồn ở bước đặt hàng |
| Dashboard phân tích | Có thể trễ theo lịch cập nhật đã công bố | Ưu tiên tổng hợp và chi phí xử lý |

Không áp một consistency model cho mọi bảng chỉ vì chúng nằm trong cùng một ứng dụng.

### 2.4. Xác định latency và availability

Yêu cầu cần có số đo:

- p50, p95, p99 latency mục tiêu.
- Throughput đọc/ghi và đỉnh tải.
- Tỷ lệ lỗi hoặc timeout cho phép.
- Thời gian gián đoạn tối đa.
- RPO: lượng dữ liệu tối đa có thể mất theo thời gian khi khôi phục.
- RTO: thời gian mục tiêu để khôi phục dịch vụ.
- Khu vực địa lý người dùng và dữ liệu.
- Khả năng hoạt động khi mất một node, một vùng hoặc kết nối giữa các vùng.

Một câu như “phải nhanh và luôn sẵn sàng” không đủ để chọn kiến trúc. Cần lượng hóa và ưu tiên khi các mục tiêu xung đột.

## 3. Tách hai nghĩa của “tính nhất quán”

Từ consistency thường được dùng cho hai ý khác nhau.

### 3.1. Nhất quán theo quy tắc dữ liệu

Trong ACID, Consistency nói tới việc một transaction đưa database từ trạng thái hợp lệ sang một trạng thái hợp lệ khác, theo các invariant và constraint đã định.

Ví dụ, nếu tồn kho không được âm, transaction bán hàng phải bảo đảm điều kiện đó. Nếu có FK, hàng con không được tham chiếu hàng cha không tồn tại.

Đây là câu hỏi: **dữ liệu có thỏa quy tắc nghiệp vụ và cấu trúc hay không?**

### 3.2. Consistency model trong hệ phân tán

Consistency model mô tả các quan sát mà client có thể nhận được khi dữ liệu được sao chép hoặc cập nhật đồng thời trên nhiều node.

Ví dụ, một client vừa ghi giá trị mới nhưng đọc từ replica chưa đồng bộ nên nhận giá trị cũ. Dữ liệu có thể hợp lệ về constraint nhưng client vẫn quan sát phiên bản cũ.

Đây là câu hỏi: **các client nhìn thấy những phiên bản nào, theo thứ tự nào và vào thời điểm nào?**

Hai nghĩa có liên quan nhưng không thay thế nhau. Một hệ thống có thể bảo vệ constraint tốt ở node ghi nhưng vẫn cho phép đọc stale từ replica. Ngược lại, một hệ thống cung cấp read-after-write vẫn có thể lưu giá trị sai nghiệp vụ nếu validation và transaction thiết kế không đúng.

## 4. Giao dịch và ACID

### 4.1. Atomicity — tính nguyên tử

Một transaction gồm nhiều thao tác được xem như một đơn vị: tất cả cùng commit hoặc các thay đổi trong transaction được rollback.

Ví dụ chuyển tiền nội bộ:

```sql
BEGIN;

UPDATE accounts
SET balance = balance - 500000
WHERE account_id = 101
  AND balance >= 500000;

-- Ứng dụng phải xác nhận đúng một hàng được cập nhật.
-- Nếu không, rollback và trả kết quả nghiệp vụ phù hợp.

UPDATE accounts
SET balance = balance + 500000
WHERE account_id = 202;

INSERT INTO transfers (
    transfer_id, from_account, to_account, amount, status
)
VALUES (
    :transfer_id, 101, 202, 500000, 'COMPLETED'
);

COMMIT;
```

Ví dụ cần bổ sung xử lý kiểm tra số hàng, khóa/điều kiện concurrency, idempotency và lỗi. Ý nghĩa chính là hai cập nhật số dư cùng bản ghi giao dịch phải thành công như một đơn vị trong cùng database.

### 4.2. Consistency — bảo toàn invariant

Transaction phải giữ các quy tắc đã xác định. Constraint như PRIMARY KEY, UNIQUE, FOREIGN KEY, CHECK và NOT NULL giúp database từ chối trạng thái không hợp lệ. Một số invariant phức tạp cần logic transaction, khóa, isolation hoặc thiết kế dữ liệu phù hợp.

### 4.3. Isolation — cô lập đồng thời

Nhiều transaction có thể chạy cùng lúc mà không quan sát những trạng thái trung gian không được phép. Isolation level xác định mức độ tương tác giữa các transaction và những anomaly có thể xuất hiện.

Cô lập mạnh hơn thường giảm một số anomaly nhưng có thể tăng lock, retry, latency hoặc giảm throughput tùy DBMS và workload.

### 4.4. Durability — độ bền

Sau khi commit được xác nhận theo cấu hình durability, dữ liệu phải tồn tại qua các sự cố nằm trong cam kết của hệ thống. Durability phụ thuộc log/redo, flush xuống storage, cấu hình đồng bộ replica, loại storage và chính sách backup/recovery.

Một transaction commit trên primary nhưng chỉ được sao chép bất đồng bộ sang vùng khác có thể vẫn mất bản ghi gần nhất khi primary và storage của nó gặp sự cố nghiêm trọng trước khi replica nhận log. Vì vậy cần đọc durability cùng RPO và replication policy.

### 4.5. ACID không tự bảo đảm mọi thứ ngoài transaction

Rollback database không thể thu hồi email đã gửi, API thanh toán đã gọi hoặc message đã được consumer xử lý. Những side effect đó cần idempotency, outbox, Saga hoặc cơ chế đối soát riêng.

## 5. Chọn ranh giới transaction

### 5.1. Gom những thay đổi cần cùng đúng vào một transaction

Một transaction thường phù hợp khi:

- Các thay đổi cùng database/transaction manager.
- Có invariant cần bảo vệ đồng thời.
- Thao tác đủ ngắn để giữ lock và connection trong thời gian hợp lý.
- Có thể commit hoặc rollback nhanh.
- Có thể xử lý lỗi bằng một kết quả rõ ràng.

Ví dụ: tạo order header, order items và reservation row trong cùng database.

### 5.2. Tránh transaction quá rộng

Transaction kéo dài qua nhiều thao tác người dùng hoặc lời gọi mạng có thể giữ connection/lock, tăng deadlock, làm log phình to và khiến rollback tốn thời gian.

Không mở transaction trước khi gọi payment provider rồi chờ phản hồi trong nhiều giây nếu có thể tách thành workflow. Thay vào đó, ghi trạng thái cần thiết trong transaction ngắn, thực hiện bước ngoài database, rồi cập nhật kết quả bằng transaction tiếp theo cùng idempotency key.

### 5.3. Xác định ranh giới dữ liệu trước ranh giới code

Một hàm ứng dụng có thể gọi nhiều repository, nhưng điều đó không bảo đảm chúng dùng cùng connection hoặc cùng transaction. Ngược lại, một transaction database có thể cập nhật nhiều bảng.

Hãy xác định rõ transaction manager/connection nào sở hữu transaction, những câu lệnh nào tham gia transaction, những thao tác nào nằm ngoài transaction, khi exception xảy ra ai rollback, và khi timeout quanh COMMIT cách tra cứu kết quả là gì.

### 5.4. Dùng idempotency cho request có thể gửi lại

Client, gateway hoặc worker có thể gửi lại request sau timeout. Một idempotency key ổn định giúp nhận diện cùng một ý định nghiệp vụ.

Mẫu thiết kế:

1. Client tạo/gửi operation key.
2. Database lưu key với trạng thái và kết quả cùng transaction nghiệp vụ khi có thể.
3. Unique constraint ngăn key bị xử lý như thao tác mới lần thứ hai.
4. Request lặp lại tra cứu và trả kết quả đã ghi nhận.
5. Nếu cùng key nhưng payload khác, từ chối hoặc xử lý theo hợp đồng rõ ràng.

Idempotency không thay thế transaction; nó xử lý việc cùng một ý định được gửi nhiều lần.

## 6. Isolation level và anomaly

Các tên isolation level thường gặp theo SQL là Read Uncommitted, Read Committed, Repeatable Read và Serializable. Snapshot/MVCC là cơ chế triển khai phổ biến, nhưng ngữ nghĩa cụ thể khác nhau giữa DBMS và phiên bản.

### 6.1. Dirty read

Transaction A đọc dữ liệu mà transaction B đã sửa nhưng chưa commit. Nếu B rollback, A đã đọc một giá trị chưa bao giờ trở thành trạng thái đã commit.

Read Committed trở lên thường ngăn dirty read, nhưng hãy kiểm tra semantics của DBMS.

### 6.2. Non-repeatable read

Transaction A đọc một hàng hai lần. Giữa hai lần, transaction B commit thay đổi hàng đó. A đọc lần hai thấy giá trị khác.

Isolation level cao hơn hoặc snapshot transaction có thể bảo đảm A nhìn cùng phiên bản theo phạm vi transaction, tùy DBMS.

### 6.3. Phantom read

Transaction A chạy cùng một điều kiện truy vấn hai lần. Transaction B chèn hoặc xóa hàng thỏa điều kiện giữa hai lần; A thấy tập kết quả thay đổi.

Cách ngăn phantom phụ thuộc isolation implementation, predicate/range locking và snapshot semantics của DBMS.

### 6.4. Lost update

Hai transaction cùng đọc giá trị ban đầu rồi ghi giá trị mới dựa trên bản đã đọc. Ghi sau có thể ghi đè thay đổi của ghi trước nếu không có kiểm soát phù hợp.

Có thể giảm bằng atomic update, optimistic concurrency/version column, khóa phù hợp hoặc isolation mạnh hơn.

### 6.5. Write skew

Hai transaction đọc cùng snapshot và cập nhật các hàng khác nhau, nhưng kết hợp hai cập nhật làm vi phạm một invariant chung.

Ví dụ quy tắc luôn phải có ít nhất một bác sĩ trực. Hai transaction cùng thấy có hai bác sĩ trực rồi mỗi transaction cho một người nghỉ; chúng cập nhật hai hàng khác nhau nên có thể cùng commit dưới một số cơ chế snapshot isolation.

Invariant liên quan nhiều hàng cần được bảo vệ bằng Serializable, khóa/điều phối phù hợp hoặc mô hình dữ liệu khiến xung đột được phát hiện.

## 7. So sánh isolation level theo nhu cầu

| Mức cô lập | Ý nghĩa khái quát | Rủi ro/chi phí cần xem |
|---|---|---|
| Read Uncommitted | Có thể cho phép đọc dữ liệu chưa commit ở một số DBMS | Dirty read và kết quả không ổn định; nhiều DBMS triển khai khác với tên chuẩn |
| Read Committed | Mỗi statement đọc dữ liệu đã commit theo semantics của DBMS | Có thể có non-repeatable/phantom giữa các statement |
| Repeatable Read | Giữ kết quả đọc ổn định hơn trong transaction | Phạm vi phantom/write skew phụ thuộc DBMS và implementation |
| Serializable | Kết quả tương đương một thứ tự tuần tự hợp lệ | Có thể lock nhiều hơn hoặc phát sinh serialization retry |
| Snapshot Isolation | Các lần đọc thường dùng snapshot nhất quán | Có thể vẫn có write skew; không đồng nghĩa Serializable |

### 7.1. Chọn theo invariant, không chọn theo tên

- Báo cáo chỉ đọc một snapshot có thể cần snapshot consistency.
- Cập nhật tồn kho cần atomic conditional update hoặc khóa để không bán vượt.
- Chuyển tiền cần bảo vệ cả hai phía và ledger trong cùng transaction.
- Quy tắc liên quan nhiều hàng có thể cần Serializable hoặc một cơ chế khóa rõ.
- Workload đọc nhiều, ghi ít có thể hưởng lợi từ MVCC/read replicas, nhưng cần xem read staleness.

### 7.2. Đo chi phí isolation

Khi thử isolation level, đo throughput giao dịch hoàn tất, p95/p99 latency, lock wait và deadlock, serialization failure/retry rate, CPU/I/O/memory, tỷ lệ transaction rollback và khả năng bảo toàn invariant dưới concurrency.

Không hạ isolation chỉ để giảm latency nếu chưa chứng minh invariant vẫn được bảo vệ.

## 8. Các mô hình nhất quán trong hệ phân tán

### 8.1. Strong consistency và linearizability

Một thao tác đọc/ghi có thể được quan sát như thể nó xảy ra tại một thời điểm duy nhất giữa lúc bắt đầu và kết thúc, đồng thời tôn trọng thứ tự thời gian thực của các thao tác đã hoàn tất.

Linearizability hữu ích cho thao tác cần quan sát một trạng thái mới nhất duy nhất, nhưng có thể yêu cầu phối hợp giữa node và tăng latency hoặc giảm khả năng phục vụ khi mạng phân vùng.

### 8.2. Serializability và strict serializability

Serializability nói rằng kết quả của các transaction tương đương với một thứ tự chạy tuần tự nào đó. Nó không tự yêu cầu thứ tự tuần tự đó phải tôn trọng toàn bộ quan hệ thời gian thực giữa các transaction đã hoàn tất.

Strict serializability kết hợp serializability với yêu cầu thời gian thực gần với linearizable transaction semantics. Không đồng nhất hai thuật ngữ này.

### 8.3. Read-your-writes

Sau khi client ghi một giá trị, những lần đọc tiếp theo của chính client đó phải thấy ít nhất thay đổi vừa ghi.

Có thể thực hiện bằng đọc từ leader/primary sau ghi, session affinity, token/version để chờ replica bắt kịp hoặc routing theo session. Đây là một bảo đảm hữu ích khi người dùng vừa đổi hồ sơ rồi tải lại trang.

### 8.4. Monotonic reads

Một client không nên thấy phiên bản dữ liệu lùi về cũ hơn phiên bản mà chính client đã quan sát trước đó.

Ví dụ client đã thấy đơn ở trạng thái SHIPPED thì request sau không nên đọc replica khác và thấy lại PAID.

### 8.5. Causal consistency

Các thao tác có quan hệ nhân quả phải được quan sát theo thứ tự phù hợp. Nếu một người bình luận sau bài đăng, client không nên thấy bình luận trước khi thấy bài đăng mà nó phụ thuộc.

Causal consistency có thể hữu ích cho ứng dụng cộng tác, nhưng không nhất thiết yêu cầu mọi thao tác độc lập trên toàn hệ thống có một thứ tự toàn cục duy nhất.

### 8.6. Eventual consistency

Nếu ngừng có cập nhật mới và quá trình truyền/đối soát tiếp tục thành công, các bản sao cuối cùng có thể hội tụ về cùng trạng thái.

Eventual consistency không bảo đảm mọi lần đọc đều mới, cũng không tự giải quyết xung đột khi nhiều nơi cùng ghi. Cần có quy tắc conflict resolution, versioning, idempotency và cơ chế repair.

### 8.7. Bounded staleness

Hệ thống cho phép đọc dữ liệu cũ trong giới hạn xác định, ví dụ không quá 2 giây hoặc không quá một số phiên bản.

Đây là cách chuyển “có thể chậm một chút” thành tiêu chí kiểm thử. Cần định nghĩa cách đo tuổi dữ liệu, hành vi khi vượt giới hạn và liệu request phải chờ, đọc leader hay trả lỗi.

### 8.8. Consistency không phải một công tắc duy nhất

Một sản phẩm có thể cung cấp mức consistency khác nhau theo loại request, read preference, session token, transaction hoặc cấu hình. Khi đánh giá DBMS, phải xem API và semantics cụ thể của thao tác đang dùng, không chỉ nhãn marketing.

## 9. Replication: đồng bộ hay bất đồng bộ?

### 9.1. Synchronous replication

Primary chỉ xác nhận commit sau khi replica hoặc nhóm replica đạt điều kiện xác nhận theo cấu hình.

Ưu điểm có thể gồm giảm cửa sổ mất dữ liệu đã xác nhận khi node chính gặp sự cố và hỗ trợ đọc nhất quán hơn tùy giao thức.

Chi phí:

- Thêm network round-trip vào commit.
- Latency phụ thuộc node xa nhất trong nhóm xác nhận.
- Một replica chậm hoặc đường mạng kém có thể làm commit chậm.
- Khi mất kết nối, hệ thống có thể chặn hoặc từ chối ghi tùy thiết kế.

Synchronous không tự động đồng nghĩa mọi read ở mọi replica đều linearizable. Cần xem commit acknowledgment, read routing, failover và fencing.

### 9.2. Asynchronous replication

Primary có thể xác nhận commit trước khi replica nhận và áp dụng thay đổi.

Ưu điểm:

- Commit thường có latency thấp hơn.
- Replica chậm ít ảnh hưởng trực tiếp đến ghi primary.
- Phù hợp cho read scaling và một số nhu cầu phân tích.

Rủi ro:

- Replica lag làm đọc stale.
- Primary hỏng trước khi log được truyền có thể mất một số ghi đã xác nhận.
- Failover có thể cần chọn replica và chấp nhận RPO khác 0.
- Client đọc sau ghi từ replica có thể chưa thấy thay đổi của mình.

### 9.3. Read replica và read-after-write

Một mẫu thường gặp là ghi vào primary và đọc báo cáo từ replica. Nếu client vừa ghi rồi đọc ngay từ replica bất đồng bộ, có thể thấy dữ liệu cũ.

Các cách xử lý:

- Route read-after-write về primary trong một khoảng hoặc theo session.
- Chờ replica áp dụng tới log position/version cần thiết.
- Trả version token cho client và chỉ đọc replica đã theo kịp.
- Cho phép UI hiển thị trạng thái “đang đồng bộ” nếu nghiệp vụ chấp nhận.
- Không dùng replica cho quyết định cần trạng thái mới nhất nếu không có bảo đảm phù hợp.

### 9.4. Quorum read/write

Trong một số hệ phân tán, thao tác đọc/ghi cần xác nhận từ một số node. Với N replica, R read acknowledgments và W write acknowledgments, điều kiện R + W > N có thể tạo giao nhau giữa tập node đọc và tập node ghi.

Tuy nhiên, **R + W > N không tự nó bảo đảm linearizability**. Còn phụ thuộc protocol, version ordering, leader/lease, conflict resolution, read repair và cách xử lý concurrent writes. Phải xem semantics được hệ thống cụ thể cam kết.

## 10. CAP và PACELC trong quyết định kiến trúc

### 10.1. CAP nói về lúc có network partition

Trong một hệ phân tán, khi mạng bị chia cắt khiến các node không thể trao đổi với nhau, không thể đồng thời bảo đảm:

- **Consistency** theo nghĩa strong/linearizable consistency.
- **Availability** theo nghĩa mọi request tới node không lỗi đều nhận được phản hồi hợp lệ.
- **Partition tolerance:** hệ thống tiếp tục xử lý khi phân vùng mạng xảy ra.

Vì mạng phân vùng là một khả năng thực tế, hệ thống phải quyết định hành vi khi không thể phối hợp.

- Hướng ưu tiên consistency có thể từ chối, chặn hoặc timeout một số thao tác không thể xác minh trạng thái mới nhất.
- Hướng ưu tiên availability có thể chấp nhận thao tác ở nhiều phía và cần xử lý xung đột/hội tụ sau.

Không diễn giải CAP đơn giản là “chọn hai trong ba” cho mọi tình huống bình thường. Trade-off quan trọng xuất hiện khi partition xảy ra.

### 10.2. PACELC bổ sung trade-off khi không có partition

PACELC diễn đạt thêm rằng:

- Nếu có partition (P), hệ thống phải cân nhắc Availability (A) hoặc Consistency (C).
- Else (E), trong điều kiện bình thường, hệ thống vẫn phải cân nhắc Latency (L) hoặc Consistency (C).

Ngay cả khi mạng hoạt động bình thường, chờ xác nhận từ node xa để có bảo đảm mạnh hơn cũng tăng latency. Đọc local replica nhanh hơn có thể đồng nghĩa chấp nhận dữ liệu cũ.

### 10.3. Hãy viết hành vi mong muốn thay vì chỉ gắn nhãn CP/AP

Thay vì nói “ứng dụng này phải CP”, hãy viết:

- Khi mất liên lạc với leader, thao tác chuyển tiền phải trả lỗi/đợi; không được ghi ở hai phía.
- Trang danh mục vẫn phục vụ đọc từ replica trong tối đa 5 giây dữ liệu cũ.
- Khi replica vượt ngưỡng lag, hệ thống chuyển đọc quan trọng về primary.
- Nếu một vùng bị cô lập, người dùng ở vùng đó có thể xem dữ liệu đã đồng bộ nhưng không được xác nhận đặt ghế.

Các tiêu chí này có thể kiểm thử và giúp chọn kiến trúc cụ thể hơn.

## 11. Độ trễ và vị trí địa lý

### 11.1. Latency của một thao tác gồm nhiều thành phần

Một request database có thể chịu:

- Thời gian chờ connection pool.
- Network round-trip giữa ứng dụng và DBMS.
- Thời gian thực thi query.
- Thời gian chờ lock/queue.
- Thời gian ghi log và flush.
- Thời gian chờ replica/quorum acknowledgment.
- Serialization/deserialization và xử lý ứng dụng.

Nếu mỗi bước thêm một round-trip, latency tổng có thể tăng nhanh. Hãy giảm số lượt trao đổi tuần tự và giữ transaction ngắn.

### 11.2. Đồng bộ đa vùng có chi phí vật lý

Ứng dụng ở châu Á nhưng primary ở châu Âu có thể phải trả network round-trip xuyên lục địa cho mỗi thao tác. Nếu commit còn đợi replica đồng bộ ở một vùng thứ ba, độ trễ tăng thêm.

Không thể cấu hình để loại bỏ hoàn toàn thời gian truyền tín hiệu vật lý. Có thể đặt compute gần dữ liệu, dùng leader theo vùng, nhóm transaction, hoặc chấp nhận replica đọc stale cho những luồng phù hợp.

### 11.3. Phân biệt latency của người dùng và latency durability

Một API có thể phản hồi nhanh sau khi ghi vào queue hoặc local log, nhưng dữ liệu chưa chắc đã được commit bền vững ở database chính hay replica.

Cần định nghĩa response “success” nghĩa là gì:

- Đã nhận request vào memory?
- Đã ghi vào durable local log?
- Đã commit trên primary?
- Đã được xác nhận bởi quorum?
- Đã được áp dụng ở vùng DR?

Không gọi tất cả các trạng thái này là “đã lưu” nếu yêu cầu nghiệp vụ cần mức bảo đảm khác nhau.

### 11.4. Tối ưu latency không được phá invariant

Ví dụ có thể cache số lượng tồn kho để hiển thị nhanh. Nhưng bước xác nhận đơn phải kiểm tra và giữ tồn kho bằng thao tác nguyên tử ở nguồn có thẩm quyền. Cache có thể phục vụ trải nghiệm, không nên là nơi quyết định cuối cùng cho một invariant tài chính/hàng hóa nếu cache stale có thể gây bán vượt.

## 12. Giao dịch xuyên nhiều service

### 12.1. Vì sao transaction cục bộ không bao trùm cả hệ thống?

Trong microservices, Order Service, Inventory Service và Payment Service có thể sở hữu database riêng. Một transaction SQL ở Order DB không thể tự rollback thay đổi đã commit trong Inventory DB hoặc giao dịch đã hoàn tất ở cổng thanh toán.

Nếu workflow cần nhiều service, phải thiết kế trạng thái trung gian, điều phối và khôi phục.

### 12.2. Distributed transaction và two-phase commit

Two-phase commit (2PC) phối hợp nhiều resource manager:

1. **Prepare:** coordinator yêu cầu các participant chuẩn bị commit và giữ trạng thái cần thiết.
2. **Commit/Abort:** nếu tất cả participant sẵn sàng, coordinator yêu cầu commit; nếu có participant từ chối, coordinator yêu cầu abort.

Ưu điểm là có thể cung cấp atomic commit xuyên các participant khi mọi thành phần hỗ trợ đúng protocol.

Chi phí và rủi ro:

- Coordinator hoặc participant có thể gặp sự cố trong lúc quyết định.
- Một số transaction có thể ở trạng thái in-doubt và giữ resource.
- Network round-trip và lock duration tăng.
- Tất cả hệ thống tham gia phải hỗ trợ protocol và vận hành recovery.
- Không phù hợp để giữ transaction mở qua tương tác người dùng hoặc lời gọi mạng dài.

Không mặc định 2PC là lựa chọn tốt nhất cho mọi workflow nhiều service.

### 12.3. Saga

Saga chia workflow thành nhiều transaction cục bộ. Mỗi bước có thể có một hành động bù trừ (compensation) nếu bước sau thất bại.

Ví dụ đặt hàng:

1. Tạo đơn ở trạng thái PENDING.
2. Reserve inventory.
3. Yêu cầu payment authorization.
4. Xác nhận đơn.
5. Nếu thanh toán thất bại, release inventory và đánh dấu đơn thất bại.

Compensation là một nghiệp vụ mới nhằm khôi phục trạng thái chấp nhận được; nó không phải rollback vật lý mọi side effect. Ví dụ không thể “thu hồi” email đã gửi, và hoàn tiền có thể là một giao dịch mới có phí/thời gian.

Saga cần trạng thái workflow bền vững, timeout, retry, idempotency, xử lý event trùng và quy trình đối soát khi compensation thất bại.

### 12.4. Transactional outbox

Khi một service cần vừa cập nhật database vừa phát event, có rủi ro commit thành công nhưng publish thất bại, hoặc publish thành công rồi transaction rollback.

Transactional outbox giải quyết bằng cách ghi business data và outbox event trong cùng transaction cục bộ:

```sql
BEGIN;

UPDATE orders
SET status = 'CONFIRMED'
WHERE order_id = :order_id;

INSERT INTO outbox_events (
    event_id, aggregate_id, event_type, payload, created_at
)
VALUES (
    :event_id, :order_id, 'OrderConfirmed', :payload, CURRENT_TIMESTAMP
);

COMMIT;
```

Một relay đọc outbox và publish message sau commit. Relay có thể publish lặp nếu mất ACK, nên consumer phải idempotent theo event ID. Outbox bảo đảm event được lưu cùng thay đổi nghiệp vụ; nó không tự tạo exactly-once end-to-end cho mọi broker và consumer.

### 12.5. Chọn 2PC hay Saga?

- Dùng transaction cục bộ nếu dữ liệu thuộc cùng ranh giới database.
- Cân nhắc 2PC khi atomic commit xuyên resource là yêu cầu cứng, participant hỗ trợ protocol và latency/availability chấp nhận được.
- Cân nhắc Saga khi workflow dài, nhiều service độc lập và nghiệp vụ có thể mô tả bước bù trừ/trạng thái trung gian.
- Dùng outbox để ghi nhận event bền vững cùng thay đổi cục bộ.
- Dù chọn cách nào, vẫn cần idempotency, timeout, observability và reconciliation.

## 13. Ma trận lựa chọn theo workload

| Workload | Yêu cầu giao dịch/consistency | Độ trễ có thể chấp nhận | Hướng kiến trúc thường phù hợp |
|---|---|---|---|
| Chuyển tiền nội bộ | Cập nhật debit/credit và ledger nguyên tử; bảo vệ số dư | Có thể chờ xác nhận mạnh trong phạm vi hợp lý | Transaction ACID trong nguồn dữ liệu có thẩm quyền; concurrency control và idempotency |
| Đặt ghế/đặt phòng | Một tài nguyên không được xác nhận cho hai khách | Có thể từ chối/chờ khi không xác minh được trạng thái | Atomic reservation, unique/conditional update, lease/expiry rõ ràng |
| Danh mục sản phẩm | Đọc nhiều, thay đổi ít; cache cũ ngắn hạn có thể chấp nhận | Vài giây có thể phù hợp tùy giá/tồn | Primary cho cập nhật, cache/read replica cho đọc không quyết định |
| Feed/bình luận | Thứ tự nhân quả trong một luồng có thể quan trọng; hội tụ toàn cục không phải lúc nào cũng cần | Một số giây có thể chấp nhận | Event-driven, causal/read-your-writes ở nơi cần, eventual consistency cho phân phối |
| Telemetry/sự kiện | Tiếp nhận nhanh, duplicate có thể xảy ra, tổng hợp sau | Có thể xử lý theo batch/stream | Append/event ingestion, idempotent processing, partitioning và aggregate |
| Báo cáo BI | Snapshot theo mốc, dữ liệu mới nhất tức thời không bắt buộc | Phút/giờ tùy SLA | Warehouse/replica, ETL/ELT và reconciliation |
| Hồ sơ người dùng | Người dùng cần thấy thay đổi vừa thực hiện; dữ liệu phụ trợ có thể trễ | Read-your-writes thường hữu ích | Primary/sticky session hoặc version-aware replica read |
| Giá/tồn kho lúc checkout | Không chấp nhận stale data gây sai cam kết mua bán | Chờ kiểm tra authoritative state | Xác nhận lại và reserve atomically ở nguồn có thẩm quyền |

Đây là các hướng thường gặp, không phải công thức bắt buộc. Cùng một workload có thể cần nhiều đường đọc/ghi với bảo đảm khác nhau.

## 14. Case study: chọn giải pháp cho hệ thống bán vé

Giả sử hệ thống có ba chức năng:

- Tìm kiếm sự kiện và xem sơ đồ ghế.
- Giữ ghế trong một khoảng thời gian để người dùng thanh toán.
- Xác nhận vé sau khi thanh toán thành công.

### 14.1. Viết invariant

- Một ghế không có hai reservation đang hiệu lực cùng lúc.
- Reservation hết hạn có thể được giải phóng.
- Một payment provider transaction chỉ được áp dụng một lần.
- Vé chỉ được xác nhận khi reservation hợp lệ và thanh toán được xác minh.
- Một event cũ không được làm reservation đã xác nhận quay về trạng thái chờ.

### 14.2. Phân loại độ nhất quán

- Tìm kiếm sự kiện/sơ đồ ghế: có thể dùng read replica/cache với độ trễ ngắn, vì đây là màn hình tham khảo.
- Giữ ghế: cần kiểm tra trạng thái authoritative và cập nhật nguyên tử.
- Thanh toán: dùng idempotency key, trạng thái payment và đối soát với provider.
- Hiển thị vé vừa mua: cần read-your-writes để người mua thấy kết quả của chính mình.

### 14.3. Mô hình giữ ghế

```sql
BEGIN;

UPDATE seats
SET reservation_id = :reservation_id,
    reserved_until = :expires_at,
    status = 'RESERVED'
WHERE seat_id = :seat_id
  AND (
      status = 'AVAILABLE'
      OR (
          status = 'RESERVED'
          AND reserved_until < CURRENT_TIMESTAMP
      )
  );

-- Chỉ thành công nếu đúng một hàng được cập nhật.
-- Nếu không, ghế đã được giữ/xác nhận bởi yêu cầu khác.

INSERT INTO reservations (
    reservation_id, seat_id, customer_id, status, expires_at
)
VALUES (
    :reservation_id, :seat_id, :customer_id, 'PENDING', :expires_at
);

COMMIT;
```

Ví dụ minh họa cần constraint/thiết kế phù hợp để seat và reservation không lệch nhau; kiểm tra row count và xử lý mọi nhánh trong transaction. DBMS có thể dùng row lock, conditional update hoặc unique constraint trên reservation đang hoạt động tùy mô hình.

### 14.4. Thanh toán không nằm trong transaction SQL giữ ghế

Một workflow phù hợp:

1. Commit reservation với expiry.
2. Gửi yêu cầu payment với idempotency key.
3. Nhận callback/event thanh toán.
4. Xác minh chữ ký và trạng thái từ provider.
5. Trong transaction cục bộ, kiểm tra reservation còn hợp lệ, ghi payment result và xác nhận vé.
6. Nếu thất bại/hết hạn, chạy compensation: hủy reservation hoặc hoàn tiền theo chính sách.
7. Reconcile các trường hợp callback trễ hoặc mất.

Nếu payment thành công sau khi reservation hết hạn và ghế đã được bán cho người khác, đây là tình huống nghiệp vụ phải có quy tắc xử lý (hoàn tiền, đổi ghế hoặc review), không thể giải quyết chỉ bằng cách tăng isolation level.

### 14.5. Chọn độ trễ theo bước

Search có thể trả nhanh từ cache. Reserve cần một transaction authoritative, có thể chậm hơn một chút. Payment provider có latency và failure riêng; UI nên thể hiện trạng thái đang xử lý thay vì giả định đồng bộ tức thời. Vé đã xác nhận cần đọc theo cơ chế read-your-writes.

Cách phân tách này đặt consistency mạnh ở nơi bảo vệ invariant, và chấp nhận stale data ở nơi hậu quả thấp hơn.

## 15. Yêu cầu dữ liệu cho hệ thống đa vùng

### 15.1. Một leader hay nhiều leader?

- **Single leader/primary:** ghi tập trung giúp đơn giản hóa thứ tự cập nhật và invariant, nhưng request từ vùng xa có thể chậm và failover cần thiết kế.
- **Multi-leader:** ghi gần người dùng hơn, nhưng cùng dữ liệu có thể được cập nhật ở nhiều nơi; cần giải quyết conflict và bảo vệ invariant toàn cục.
- **Leader theo partition/shard:** mỗi nhóm dữ liệu có leader riêng, có thể tăng locality nhưng transaction qua nhiều shard phức tạp hơn.

Không chọn multi-leader chỉ để giảm latency nếu cùng một tài nguyên có thể bị cập nhật cạnh tranh ở nhiều vùng.

### 15.2. Phân vùng dữ liệu theo quyền sở hữu

Có thể phân vùng theo tenant, tài khoản, khu vực hoặc aggregate để phần lớn transaction diễn ra trong một shard/region. Chọn partition key cần cân nhắc:

- Các thao tác thường cùng truy cập những dữ liệu nào?
- Có hot key hoặc phân bố lệch không?
- Có yêu cầu transaction xuyên partition không?
- Có thể di chuyển tenant/partition không?
- Quy định residency hoặc locality có giới hạn vị trí dữ liệu không?

Partitioning tốt giảm cross-node coordination, nhưng không tự giải quyết mọi consistency requirement.

### 15.3. Failover và fencing

Khi primary cũ mất kết nối, hệ thống phải tránh trường hợp primary cũ và primary mới cùng nhận ghi (split brain). Cần leader election, lease/epoch/fencing token hoặc cơ chế tương đương được DBMS/cluster hỗ trợ.

Một endpoint DNS đổi sang node mới chưa đủ nếu node cũ vẫn có thể nhận request. Failover cần xác nhận node nào có quyền ghi và cách xử lý transaction chưa rõ kết quả.

## 16. Cách viết yêu cầu có thể kiểm thử

Tránh câu chung chung như “strong consistency”, “low latency” hoặc “high availability” nếu không chỉ rõ phạm vi.

Ví dụ yêu cầu cụ thể:

| Yêu cầu mơ hồ | Yêu cầu có thể kiểm thử |
|---|---|
| Dữ liệu phải mới | Sau khi cập nhật hồ sơ thành công, cùng client đọc lại phải thấy version vừa ghi. |
| Đặt ghế phải an toàn | Trong mọi thử nghiệm cạnh tranh, tối đa một reservation active được xác nhận cho mỗi seat_id. |
| Báo cáo gần realtime | 99% thay đổi nguồn xuất hiện trong dashboard trong vòng 60 giây. |
| Database phải nhanh | p95 của thao tác đọc sản phẩm dưới 150 ms tại tải mục tiêu và p99 dưới 400 ms. |
| Hệ thống phải chịu lỗi vùng | Khi mất một vùng, thao tác tìm kiếm vẫn hoạt động; thao tác xác nhận ghế có thể từ chối thay vì tạo booking không chắc chắn. |
| Không mất giao dịch | Mọi transaction đã được xác nhận theo durability contract phải phục hồi được trong RPO đã định. |

Các con số là ví dụ minh họa; phải được xác định từ nhu cầu thực tế và benchmark.

## 17. Kiểm thử consistency, transaction và latency

### 17.1. Kiểm thử concurrency

Tạo nhiều client đồng thời thực hiện cùng invariant:

- Nhiều người giữ cùng một ghế.
- Hai request trừ cùng một số dư.
- Hai worker xử lý cùng event.
- Hai transaction cùng cập nhật trạng thái theo điều kiện.

Xác minh kết quả cuối và số side effect, không chỉ kiểm tra từng request có nhận HTTP 200 hay không.

### 17.2. Kiểm thử stale reads

Sau một write, đọc từ primary, replica cùng vùng, replica vùng khác, cache và API read model. Đo thời gian tới khi tất cả nơi cần thiết nhìn thấy version mới. Kiểm tra read-your-writes và monotonic reads nếu đó là cam kết.

### 17.3. Kiểm thử network partition và node failure

Kiểm tra hành vi khi:

- Mất kết nối giữa application và database.
- Mất kết nối giữa primary và replica.
- Một replica chậm hoặc ngừng phản hồi.
- Leader failover trong lúc transaction đang chạy.
- Client mất ACK ngay sau COMMIT.
- Consumer xử lý event nhưng mất ACK và nhận lại event.

Ghi rõ thao tác nào được chấp nhận, thao tác nào bị từ chối và cách tra cứu kết quả chưa xác định.

### 17.4. Benchmark latency và throughput

Đo p50/p95/p99 ở tải bình thường và tải đỉnh. Tách connect, pool wait, query, lock wait, commit và replication acknowledgment nếu có thể. Benchmark phải dùng dữ liệu và phân bố gần thực tế, không chỉ bảng rỗng hoặc cache nóng.

### 17.5. Kiểm thử recovery

- Khôi phục backup.
- Promote replica.
- Kiểm tra log/event replay.
- Đối soát transaction đã commit và chưa rõ kết quả.
- Xác minh không phát lại side effect hai lần.
- Đo RPO/RTO thực tế so với mục tiêu.

## 18. Ma trận quyết định tổng hợp

Trước khi chọn giải pháp, chấm từng phương án theo các tiêu chí sau:

| Tiêu chí | Câu hỏi đánh giá |
|---|---|
| Atomicity | Có transaction cho tất cả thay đổi cần cùng thành công không? |
| Isolation | Có bảo vệ invariant khi nhiều request cạnh tranh không? |
| Read consistency | Client cần strong, read-your-writes, causal hay eventual? |
| Staleness budget | Dữ liệu cũ tối đa bao lâu và ở luồng nào? |
| Commit durability | Khi nào được phép trả success? Có cần synchronous replica/quorum? |
| Latency | p95/p99 có đạt ở vùng người dùng và tải mục tiêu không? |
| Availability | Khi mất node/vùng, thao tác nào tiếp tục và thao tác nào phải từ chối? |
| Conflict handling | Nếu nhiều nơi cùng ghi, giải quyết conflict thế nào? |
| Distributed workflow | Có cần 2PC, Saga, outbox hay chỉ transaction cục bộ? |
| Operations | Có thể backup, restore, failover, monitor và debug không? |
| Cost | Chi phí compute, storage, network, replica và vận hành là bao nhiêu? |
| Portability | Có phụ thuộc mạnh vào API/consistency semantics riêng của vendor không? |

Không nhất thiết phương án có điểm cao nhất ở mọi tiêu chí là lựa chọn tốt. Hãy xác định tiêu chí bắt buộc, tiêu chí có thể đánh đổi và mức chấp nhận được.

## 19. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách làm phù hợp |
|---|---|---|
| Chọn database trước khi viết invariant | Kiến trúc không bảo vệ được quy tắc quan trọng | Viết invariant và transaction scope trước |
| Đồng nhất ACID consistency với distributed consistency | Nhầm constraint hợp lệ với việc đọc phiên bản mới nhất | Xác định hai yêu cầu riêng |
| Cho rằng Serializable luôn cần cho mọi query | Giảm throughput và tăng retry không cần thiết | Chọn isolation theo anomaly/invariant |
| Cho rằng Repeatable Read ở mọi DBMS giống nhau | Bất ngờ về phantom/write skew | Kiểm tra semantics và test trên engine cụ thể |
| Đọc replica ngay sau khi ghi mà không có guarantee | Người dùng thấy trạng thái cũ | Read-your-writes routing/version token |
| Chọn eventual consistency mà không có conflict policy | Bản sao có thể không hội tụ theo ý nghĩa nghiệp vụ | Versioning, merge rules và reconciliation |
| Nghĩ quorum R + W > N tự bảo đảm linearizability | Có thể bỏ qua concurrent writes và protocol semantics | Đọc guarantee của thuật toán cụ thể |
| Gọi external API bên trong transaction dài | Giữ lock/connection, tăng latency | Workflow trạng thái, Saga và outbox |
| Retry request với key mới sau timeout | Tạo giao dịch trùng | Giữ operation/idempotency key |
| Dùng cache làm nguồn quyết định tồn kho | Có thể bán vượt hoặc xác nhận sai | Kiểm tra authoritative state lúc commit |
| Chỉ benchmark trung bình | Bỏ qua tail latency và tải đỉnh | Đo percentile và workload thực |
| Chỉ test happy path | Bỏ qua partition, failover và ambiguous commit | Failure injection và recovery test |

## 20. Quy trình lựa chọn giải pháp

Có thể dùng trình tự sau trong một dự án:

1. Liệt kê các nghiệp vụ đọc/ghi quan trọng.
2. Viết invariant và xác định hậu quả nếu vi phạm.
3. Gom các thay đổi cần atomic vào transaction boundary.
4. Xác định anomaly cần ngăn và isolation phù hợp.
5. Phân loại dữ liệu theo consistency model và staleness budget.
6. Đặt latency, throughput, availability, RPO và RTO mục tiêu.
7. Xác định topology: một vùng, primary/replica, sharding hay multi-region.
8. Đánh giá replication sync/async và hành vi failover.
9. Xác định workflow xuyên service: local transaction, outbox, Saga hay 2PC.
10. Benchmark và thử lỗi dưới tải thực tế.
11. Đánh giá khả năng vận hành, phục hồi, bảo mật và chi phí.
12. Ghi lại quyết định, trade-off, giả định và tiêu chí xem xét lại.

```mermaid
flowchart TD
    A["Nghiệp vụ và workload"] --> B["Viết invariant"]
    B --> C["Xác định transaction boundary"]
    C --> D["Chọn isolation/concurrency control"]
    D --> E["Xác định consistency và stale-read budget"]
    E --> F["Đặt latency, availability, RPO/RTO"]
    F --> G["Chọn topology và replication"]
    G --> H["Thiết kế distributed workflow"]
    H --> I["Benchmark và failure testing"]
    I --> J{"Đạt tiêu chí?"}
    J -->|"Không"| K["Điều chỉnh giả định/kiến trúc"]
    K --> C
    J -->|"Có"| L["Ghi quyết định và vận hành"]
```

## 21. Bài tập tình huống

**Tình huống 1 — Chuyển tiền.** Hai tài khoản nằm trong cùng một database. Một giao dịch phải trừ bên gửi và cộng bên nhận. Những thay đổi nào cần nằm trong transaction?

**Gợi ý:** hai cập nhật số dư và bản ghi ledger/transfer cần được commit như một đơn vị. Bổ sung kiểm tra số dư, concurrency control và idempotency cho request lặp.

**Tình huống 2 — Ghế xem trên sơ đồ.** Sơ đồ ghế có thể trễ 2 giây, nhưng xác nhận ghế không được trùng. Có cần cùng mức consistency cho cả hai luồng không?

**Gợi ý:** không. Màn hình xem có thể dùng cache/replica với staleness budget; thao tác reserve phải kiểm tra authoritative state và cập nhật nguyên tử.

**Tình huống 3 — Read replica.** Người dùng đổi địa chỉ, API ghi thành công nhưng request GET tiếp theo đọc replica và trả địa chỉ cũ. Bảo đảm nào đang thiếu?

**Gợi ý:** read-your-writes. Có thể route session về primary, dùng version token hoặc đợi replica áp dụng version vừa ghi.

**Tình huống 4 — Write skew.** Hai bác sĩ trực cùng ca. Mỗi transaction thấy còn hai người trực rồi cho một người nghỉ; kết quả không còn ai trực. Vì sao snapshot read có thể chưa đủ?

**Gợi ý:** hai transaction cập nhật hai hàng khác nhau nhưng vi phạm invariant chung. Cần Serializable, khóa/điều phối hoặc mô hình dữ liệu khiến xung đột được phát hiện.

**Tình huống 5 — Dashboard.** Dashboard kinh doanh chấp nhận dữ liệu chậm 5 phút nhưng cần p95 dưới 1 giây. Nên ưu tiên yêu cầu nào?

**Gợi ý:** đọc từ warehouse/replica hoặc aggregate đã chuẩn bị; freshness SLA 5 phút cho phép tách luồng phân tích khỏi transaction OLTP.

**Tình huống 6 — Mất mạng giữa hai vùng.** Vùng A không liên lạc được vùng B. Đặt ghế cùng một sự kiện ở cả hai vùng có thể gây điều gì?

**Gợi ý:** nếu cả hai vùng nhận ghi độc lập, cùng ghế có thể được xác nhận hai lần. Có thể chọn một leader/owner cho tài nguyên hoặc từ chối xác nhận ở vùng không thể phối hợp.

**Tình huống 7 — Synchronous replica xa.** Commit phải chờ replica ở vùng cách xa hàng nghìn km. Điều gì xảy ra với latency?

**Gợi ý:** network round-trip và thời gian flush/apply/ack của replica cộng vào đường commit. Đo p95/p99; cân nhắc replica gần hơn, nhóm xác nhận khác hoặc phân vùng quyền sở hữu.

**Tình huống 8 — Async failover.** Primary commit rồi hỏng trước khi replica nhận transaction cuối. Rủi ro là gì?

**Gợi ý:** một số write đã được xác nhận có thể mất khi promote replica. RPO phụ thuộc replication lag và failover policy; cần công bố durability contract.

**Tình huống 9 — Outbox.** Service cập nhật đơn hàng rồi publish event trực tiếp. Database commit thành công nhưng broker unavailable. Điều gì có thể xảy ra?

**Gợi ý:** trạng thái đơn đã đổi nhưng event không được phát. Ghi outbox cùng transaction rồi relay sau commit; consumer xử lý idempotent.

**Tình huống 10 — Saga.** Payment đã được capture nhưng bước reserve inventory thất bại. Có thể rollback payment bằng ROLLBACK SQL không?

**Gợi ý:** không. Đây là side effect bên ngoài. Cần compensation như void/refund theo API provider, workflow trạng thái và đối soát.

**Tình huống 11 — Quorum.** Nhóm có N=5, W=3, R=3 và kết luận đã có linearizability vì R+W>5. Kết luận này có đủ không?

**Gợi ý:** chưa. Giao nhau quorum không tự xác định thứ tự concurrent write hoặc read semantics. Cần xem protocol, versioning, leader/fencing và conflict handling.

**Tình huống 12 — Eventual consistency.** Hai vùng cùng cập nhật hồ sơ địa chỉ khi bị partition. Khi kết nối phục hồi, hệ thống phải làm gì?

**Gợi ý:** áp dụng conflict policy có ý nghĩa nghiệp vụ, version/causal metadata hoặc review. Không đơn giản chọn timestamp lớn hơn nếu đồng hồ lệch hoặc cập nhật có ý nghĩa khác nhau.

**Tình huống 13 — Transaction quá dài.** Ứng dụng mở transaction, gọi payment provider và chờ 8 giây. Hậu quả tiềm ẩn?

**Gợi ý:** giữ connection/lock lâu, tăng contention và timeout. Tách workflow thành trạng thái bền vững, lời gọi ngoài DB và transaction cục bộ ngắn.

**Tình huống 14 — Ambiguous commit.** Client mất kết nối sau COMMIT và không biết transaction thành công chưa. Cách tránh tạo giao dịch lần hai?

**Gợi ý:** tra cứu cùng operation ID/idempotency key; không tạo key mới cho cùng ý định. Lưu kết quả và key trong transaction nghiệp vụ khi có thể.

**Tình huống 15 — Chọn isolation.** Một màn hình báo cáo tổng hợp không ghi dữ liệu nhưng chạy query dài. Có nhất thiết dùng Serializable không?

**Gợi ý:** không mặc định. Xác định snapshot/freshness requirement và anomaly có ảnh hưởng hay không; dùng isolation phù hợp để tránh chi phí không cần thiết.

## Tổng kết

**Yêu cầu giao dịch, consistency và latency phải được xác định theo từng nghiệp vụ trước khi chọn DBMS hoặc kiến trúc.** Hãy bắt đầu từ invariant, xác định những thay đổi cần atomic, chọn isolation để bảo vệ trước concurrency, rồi xác định client cần strong consistency, read-your-writes, causal consistency, bounded staleness hay eventual consistency.

Replication và topology quyết định thêm latency, RPO và hành vi khi node/vùng gặp lỗi. Synchronous replication có thể tăng độ bền theo cấu hình nhưng thêm round-trip; asynchronous replication thường giảm latency nhưng có cửa sổ stale read và mất dữ liệu khi failover. CAP/PACELC giúp mô tả trade-off lúc partition và trong điều kiện bình thường, nhưng quyết định thực tế phải được viết thành hành vi có thể kiểm thử.

Với workflow nhiều service, transaction cục bộ kết hợp outbox/Saga thường cần trạng thái và compensation rõ ràng; 2PC chỉ phù hợp khi yêu cầu atomic commit xuyên participant đủ mạnh và chi phí phối hợp được chấp nhận. **Một giải pháp tốt là giải pháp bảo vệ đúng invariant quan trọng, đáp ứng staleness và latency đã cam kết, đồng thời có thể vận hành và phục hồi trong các tình huống lỗi dự kiến.**

