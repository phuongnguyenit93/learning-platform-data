# Đánh giá việc dùng chung hoặc tách cơ sở dữ liệu giữa hai môi trường

## 1. Blue-Green không chỉ là hai nhóm ứng dụng

Trong module **DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY**, bạn học cách so sánh Recreate, Rolling Update, Blue-Green và Canary theo downtime, tài nguyên và mức rủi ro; thực hành chuyển lưu lượng, kiểm tra sức khỏe, quan sát bản phát hành, bảo đảm tương thích dữ liệu và rollback trên Kubernetes hoặc cloud. Với Blue-Green, một quyết định kiến trúc quan trọng là **Blue và Green sẽ dùng chung cơ sở dữ liệu hay mỗi môi trường có database riêng?**

Blue là môi trường đang phục vụ người dùng. Green là môi trường mới được dựng song song, kiểm tra trước khi chuyển traffic. Có thể chuyển traffic HTTP bằng Service, Gateway, Ingress hoặc load balancer, nhưng thao tác đó không tự chuyển dữ liệu và không tự giải quyết các giao dịch đang ghi.

Database thường tồn tại lâu hơn một phiên bản ứng dụng. Nó lưu trạng thái nghiệp vụ, giao dịch, lịch sử, hàng đợi, phiên hoặc dữ liệu mà nhiều dịch vụ cùng sử dụng. Vì vậy, quyết định dùng chung hay tách database ảnh hưởng trực tiếp đến tính nhất quán, độ phức tạp cutover, khả năng rollback, chi phí và phạm vi sự cố.

Sau bài học, bạn có thể:

- Phân biệt Blue-Green dùng chung database, dùng database riêng và mô hình kết hợp.
- Phân tích ảnh hưởng của mỗi mô hình đến consistency, replication lag, write ownership và rollback.
- Lập kế hoạch migration dữ liệu và schema trước khi chuyển traffic.
- Thiết kế cutover có kiểm soát, ngăn hai môi trường ghi đồng thời ngoài ý muốn.
- Chọn mô hình dựa trên downtime, yêu cầu dữ liệu, năng lực vận hành và mục tiêu phục hồi.

## 2. Ba mô hình dữ liệu thường gặp

### 2.1. Hai môi trường ứng dụng dùng chung một database

Blue và Green có connection string trỏ đến cùng một database hoặc cùng một cụm database. Traffic chính vẫn đi đến Blue; Green được kiểm tra trước khi chuyển. Khi Green bắt đầu phục vụ, cả hai phiên bản có thể cùng đọc/ghi database trong giai đoạn chuyển tiếp hoặc rollback.

```mermaid
flowchart TD
    U[Người dùng] --> R[Gateway / Load Balancer]
    R --> B[Blue: ứng dụng v1]
    R -. sau cutover .-> G[Green: ứng dụng v2]
    B --> D[(Database dùng chung)]
    G --> D
```

Ưu điểm là không cần sao chép toàn bộ dữ liệu sang một database khác. Cả hai môi trường nhìn thấy cùng trạng thái mới nhất; việc chuyển traffic thường đơn giản và ít bước đồng bộ dữ liệu. Chi phí database có thể thấp hơn so với duy trì hai cụm độc lập.

Đổi lại, Blue và Green bị ràng buộc bởi cùng schema, dữ liệu và giới hạn tài nguyên. Migration của Green có thể làm Blue lỗi nếu xóa/đổi cột hoặc thay đổi ý nghĩa dữ liệu quá sớm. Green có thể làm thay đổi record, cache reference hoặc event mà Blue không hiểu. Một lỗi query, connection leak hoặc migration khóa bảng cũng có thể ảnh hưởng cả hai màu.

Điều kiện quan trọng: trong toàn bộ thời gian Blue còn là phương án quay lại, schema và dữ liệu phải tương thích với Blue. Nếu Green ghi giá trị mà v1 không đọc được, chuyển routing về Blue vẫn có thể khiến ứng dụng lỗi.

### 2.2. Mỗi môi trường có database riêng

Blue sử dụng database Blue; Green sử dụng database Green. Green thường được khởi tạo từ snapshot/backup của Blue, sau đó dữ liệu có thể được đồng bộ tiếp bằng replication hoặc change data capture (CDC). Khi cutover, traffic và quyền ghi được chuyển sang database Green theo kế hoạch.

```mermaid
flowchart TD
    U[Người dùng] --> R[Gateway / Load Balancer]
    R --> B[Blue: ứng dụng v1]
    R -. sau cutover .-> G[Green: ứng dụng v2]
    B --> DB[(Database Blue)]
    G --> DG[(Database Green)]
    DB -. snapshot / CDC .-> DG
```

Ưu điểm là cách ly dữ liệu và tải database giữa hai môi trường. Green có thể thử migration hoặc thay đổi schema mà không tác động trực tiếp database Blue. Có thể kiểm tra khả năng restore, nâng cấp database engine, index hoặc cấu hình trên Green trước khi chuyển traffic. Khi Blue đang phục vụ, một lỗi ghi dữ liệu thử nghiệm trên Green không làm thay đổi database Blue nếu hai hệ thống thực sự độc lập.

Đổi lại, dữ liệu hai bên không tự đồng nhất. Snapshot chỉ phản ánh trạng thái tại một thời điểm; các giao dịch phát sinh sau snapshot phải được đồng bộ hoặc xử lý khi cutover. Replication có độ trễ, có thể cần thời gian catch-up và phải xử lý thứ tự giao dịch, conflict, sequence/identity, large object, extension, quyền và các phụ thuộc ngoài database. Nếu Green đã nhận ghi mới, chuyển về Blue sẽ cần đồng bộ ngược hoặc đối soát dữ liệu; không thể chỉ đổi connection string và giả định dữ liệu tự quay lại.

Mô hình này phù hợp khi yêu cầu cách ly cao, thay đổi database lớn, cần kiểm tra nâng cấp engine hoặc cần giảm blast radius. Nó đòi hỏi quy trình dữ liệu và năng lực vận hành mạnh hơn.

### 2.3. Mô hình kết hợp

Không phải mọi thành phần dữ liệu đều cần chọn chung hoặc tách theo cùng một cách. Hệ thống có thể dùng chung database giao dịch chính nhưng tách cache, search index, analytics store hoặc queue consumer. Một mô hình khác là Green dùng database clone để kiểm tra read-only, trong khi thao tác ghi nghiệp vụ vẫn bị chặn cho đến cutover.

```mermaid
flowchart TD
    B[Blue v1] --> D[(Database giao dịch dùng chung)]
    G[Green v2] --> D
    B --> CB[(Cache Blue)]
    G --> CG[(Cache Green)]
    B --> QB[(Queue / consumer Blue)]
    G --> QG[(Queue / consumer Green)]
    D -. snapshot / read replica .-> DG[(Bản sao kiểm thử)]
```

Mô hình kết hợp có thể giảm rủi ro ở những thành phần dễ bị ảnh hưởng bởi format mới, nhưng làm tăng số đường kết nối và cấu hình cần kiểm soát. Cần ghi rõ thành phần nào dùng chung, thành phần nào tách riêng, ai là chủ sở hữu ghi và dữ liệu được đồng bộ theo chiều nào.

## 3. So sánh dùng chung và tách database

| Tiêu chí | Database dùng chung | Database riêng cho Blue và Green |
| --- | --- | --- |
| Nguồn dữ liệu | Một nguồn trạng thái chính | Hai bản dữ liệu cần đồng bộ và quản lý quyền ghi |
| Tính mới của dữ liệu | Hai môi trường nhìn thấy cùng dữ liệu đã commit | Green có thể trễ so với Blue do replication lag |
| Độ phức tạp chuẩn bị | Thấp hơn nếu schema tương thích | Cao hơn: snapshot, replication/CDC, kiểm tra consistency và cutover |
| Cách ly lỗi | Thấp; query/migration/tải của một màu có thể ảnh hưởng màu kia | Cao hơn về database và tài nguyên; lỗi ở ứng dụng hoặc hệ thống ngoài vẫn có thể lan |
| Kiểm tra migration | Phải giữ tương thích với phiên bản đang dùng chung DB | Có thể thử migration trên bản sao Green trước cutover |
| Cutover | Chủ yếu đổi routing ứng dụng, nhưng cần quản lý write/compatibility | Cần chuyển routing và quyền ghi/nguồn dữ liệu; phải bắt kịp thay đổi cuối |
| Rollback sau khi Green đã ghi | Có thể chuyển về Blue nếu Blue hiểu mọi dữ liệu Green đã ghi | Cần đồng bộ ngược, reconcile hoặc phục hồi có kiểm soát |
| Tài nguyên/chi phí | Thường ít tốn database hơn, nhưng tải có thể tăng khi cả hai cùng chạy | Tốn thêm compute/storage/backup/monitoring và chi phí replication |
| Phù hợp | Thay đổi ứng dụng tương thích schema, cutover đơn giản, database đủ capacity | Migration lớn, nâng cấp engine, cần cách ly hoặc yêu cầu kiểm thử độc lập |

Không có mô hình nào tự động an toàn hơn trong mọi trường hợp. Database riêng tạo ranh giới cách ly tốt hơn nhưng làm phát sinh bài toán đồng bộ và cutover dữ liệu. Database dùng chung đơn giản hóa nguồn dữ liệu nhưng yêu cầu tương thích chặt chẽ giữa các phiên bản.

## 4. Rủi ro khi Blue và Green dùng chung database

### 4.1. Schema không tương thích

Ví dụ v1 đọc cột `customer_name`; v2 chuyển sang `buyer_name` và xóa cột cũ trong cùng lần phát hành. Nếu Green gặp lỗi sau cutover và cần chuyển về Blue, v1 có thể không khởi động hoặc query thất bại vì cột đã bị xóa.

Giải pháp thường dùng là **Expand → Migrate → Contract**:

1. **Expand:** thêm cột/bảng mới theo cách v1 vẫn chạy được; chưa xóa cấu trúc cũ.
2. **Migrate:** triển khai v2 đọc được dữ liệu cũ và mới; backfill dữ liệu theo lô. Nếu dual-write, cần xác định nguồn dữ liệu chuẩn và xử lý trường hợp chỉ một trong hai lần ghi thành công.
3. **Contract:** chỉ xóa cột hoặc ngừng hỗ trợ format cũ sau khi Blue không còn là phương án rollback và không còn client/job nào phụ thuộc.

Migration expand thường được triển khai trước hoặc độc lập với cutover ứng dụng. Migration contract nên để ở release sau khi đã hết cửa sổ rollback.

### 4.2. Thay đổi ý nghĩa dữ liệu

Không chỉ thay đổi tên cột mới gây lỗi. Ví dụ v2 ghi enum `PAYMENT_AUTHORIZED`, trong khi v1 chỉ biết `PENDING`, `PAID` và `FAILED`. Query hoặc business logic của v1 có thể xử lý sai trạng thái mới dù schema không đổi.

Trước cutover, lập ma trận giá trị và hành vi mà từng phiên bản hỗ trợ. Có thể dùng giá trị trung gian tương thích, feature flag hoặc trì hoãn ghi format mới cho đến khi không cần rollback về v1. Kiểm thử dữ liệu do v2 ghi bằng chính binary v1 là một bước cần có khi muốn giữ khả năng quay lại.

### 4.3. Cạnh tranh ghi và tác vụ chạy hai lần

Trong lúc hai môi trường cùng chạy, cả Blue và Green có thể chạy worker, scheduler hoặc CronJob. Nếu cùng xử lý một hàng đợi hoặc cùng quét bảng công việc, một tác vụ có thể bị xử lý hai lần, ghi đè kết quả hoặc gửi thông báo trùng.

Hãy xác định quyền sở hữu cho từng writer:

- API Blue và Green có được phép cùng ghi bảng giao dịch không?
- Worker nào được consume queue trong giai đoạn overlap?
- CronJob nào được chạy; có leader election, distributed lock hoặc fencing token không?
- Retry có idempotent không; có unique constraint/idempotency key để chặn xử lý trùng không?
- Có giao dịch dài hoặc job đã bắt đầu trước cutover cần drain không?

Nếu không cần Green xử lý ghi trước cutover, hãy giữ Green ở chế độ read-only hoặc tắt worker/scheduler. Nếu cần test chức năng ghi, dùng dữ liệu tổng hợp hoặc database clone cách ly, tránh tạo side effect production.

### 4.4. Tài nguyên database dùng chung

Hai môi trường ứng dụng có thể tạo gần gấp đôi số connection, query, cache warm-up và tác vụ migration. Một bản release có thể không gây lỗi logic nhưng làm connection pool hoặc CPU database vượt ngưỡng. Cần tính tổng connection từ replica Blue, replica Green, worker, job và công cụ quản trị; theo dõi query latency, lock wait, IOPS, storage, replication hoặc cache hit rate nếu có.

### 4.5. Cache, queue và dịch vụ ngoài cũng là trạng thái dùng chung

Chỉ kiểm tra database là chưa đủ. Blue và Green có thể dùng chung Redis, message broker, object storage, search index, identity provider hoặc API đối tác. Nếu v2 thay serializer cache hoặc schema event, v1 có thể lỗi dù database vẫn tương thích.

Hãy lập danh sách trạng thái cần đánh giá cùng database: cache key/TTL/serialization, event schema, consumer group, offset, session/token, file object, webhook và tác vụ bất đồng bộ. Blue-Green chỉ tách ứng dụng và database không tự cách ly những hệ thống còn lại.

## 5. Rủi ro khi Blue và Green dùng database riêng

### 5.1. Snapshot không phải dữ liệu đồng bộ liên tục

Giả sử tạo snapshot database Blue lúc 10:00. Green được restore từ snapshot đó lúc 10:10. Mọi giao dịch commit trên Blue từ 10:00 đến 10:10 chưa có trong Green, trừ khi có cơ chế replication hoặc được áp dụng lại. Nếu chuyển traffic ngay, người dùng có thể không thấy đơn hàng vừa tạo, số dư hoặc trạng thái thanh toán mới nhất.

Vì vậy, phải xác định điểm đồng bộ cuối cùng và độ trễ cho phép. Nếu yêu cầu gần như không mất dữ liệu, cần replication/CDC phù hợp và một giai đoạn ngắn quiesce/freeze write để Green bắt kịp trước cutover.

### 5.2. Replication lag và tính nhất quán

Replication bất đồng bộ thường có độ trễ. Một giao dịch đã commit trên Blue chưa chắc đã có ngay trên Green. Cần đo lag theo thời gian hoặc vị trí log (ví dụ LSN/GTID tùy hệ quản trị), đặt ngưỡng chấp nhận, và xác nhận Green đã nhận mọi thay đổi trước điểm cutover.

Nếu replication đồng bộ, có thể giảm nguy cơ mất dữ liệu đã xác nhận nhưng đổi lại độ trễ ghi và khả năng sẵn sàng phụ thuộc hệ thống replication. Không giả định “replication enabled” đồng nghĩa hai database hoàn toàn giống nhau; cần kiểm tra trạng thái, lỗi apply, sequence, schema, object và các loại dữ liệu không được replication tự động bao phủ.

### 5.3. Hai chiều ghi gây xung đột

Nếu Blue và Green đều nhận ghi trong cùng giai đoạn, thay đổi có thể đi theo hai hướng và tạo conflict. Một CDC pipeline một chiều từ Blue sang Green không tự giải quyết ghi phát sinh ở Green; khi muốn quay lại Blue, phải có cơ chế reverse replication được thiết kế và thử nghiệm, hoặc quy trình đối soát/merge riêng.

Đối với database giao dịch, cách an toàn thường là **một nguồn ghi có thẩm quyền tại một thời điểm**. Khi chuyển quyền ghi, phải có bước fencing: ngăn writer cũ tiếp tục ghi sau khi quyền đã chuyển. Có thể thực hiện bằng cách dừng ứng dụng/worker, thu hồi quyền ghi, đổi endpoint/credential hoặc dùng cơ chế lease/epoch phù hợp với kiến trúc. Chỉ đổi load balancer không bảo đảm writer cũ đã dừng.

### 5.4. Rollback không đơn giản là chuyển lại connection string

Sau khi Green nhận traffic, người dùng có thể tạo giao dịch mới chỉ tồn tại ở database Green. Nếu lập tức chuyển traffic về Blue, những giao dịch đó có thể biến mất khỏi góc nhìn của ứng dụng, gây mất đơn, sai số dư hoặc trạng thái không nhất quán.

Trước khi cutover, phải quyết định cách xử lý dữ liệu mới nếu rollback:

- Replicate thay đổi Green về Blue theo chiều ngược đã được kiểm chứng.
- Reconcile/merge theo khóa nghiệp vụ, version và quy tắc conflict.
- Giữ Green là nguồn dữ liệu chính trong khi rollback riêng ứng dụng về binary cũ, nếu schema và contract tương thích.
- Dừng ghi, đối soát và thực hiện forward-fix thay vì quay database về bản cũ.
- Restore từ backup chỉ khi đã xác định rõ RPO, write nào sẽ mất và có chấp thuận phù hợp.

Không chạy reverse replication tùy tiện. Nếu cả hai phía đã nhận ghi, có thể cần giải quyết xung đột, khóa định danh, thứ tự giao dịch, sequence và tác động ngoài database. Thao tác phục hồi phải dựa trên runbook đã diễn tập.

## 6. Lập kế hoạch cutover khi dùng chung database

Với database dùng chung, trọng tâm là schema/data compatibility, quyền writer và tải database. Một trình tự tham khảo:

1. Ghi lại schema hiện tại, phiên bản migration, backup status và baseline hiệu năng.
2. Triển khai các migration **Expand** tương thích với v1; kiểm tra lock, thời gian chạy và ảnh hưởng tải.
3. Dựng Green với cấu hình kết nối đúng; trước cutover, giữ chức năng ghi/worker không cần thiết ở chế độ tắt hoặc read-only.
4. Chạy smoke test an toàn trên Green. Dùng dữ liệu thử nghiệm hoặc các endpoint chỉ đọc; không phát sinh giao dịch production ngoài ý muốn.
5. Kiểm tra v1 đọc được dữ liệu mà v2 có thể ghi, bao gồm enum, null/default và trạng thái mới.
6. Xác định thời điểm chuyển traffic; drain request dài, quản lý session và worker theo kế hoạch.
7. Chuyển route sang Green, theo dõi metric ứng dụng và database; xác nhận chỉ writer dự kiến đang hoạt động.
8. Giữ Blue trong cửa sổ rollback. Không thực hiện migration Contract cho đến khi quyết định giữ Green và hết nhu cầu quay lại v1.

Nếu có lỗi, có thể chuyển traffic về Blue khi schema và dữ liệu vẫn tương thích. Nếu Green đã ghi dữ liệu mới, kiểm tra v1 có đọc được các thay đổi đó không trước khi chuyển. Không đảo migration phá hủy chỉ để khớp với binary cũ.

## 7. Lập kế hoạch cutover khi dùng database riêng

Với database riêng, trọng tâm là đồng bộ dữ liệu và chuyển quyền ghi. Quy trình dưới đây là mẫu khái niệm; cách thực hiện phụ thuộc hệ quản trị, replication engine, cloud database và yêu cầu RPO/RTO.

### Giai đoạn A: chuẩn bị và seed dữ liệu

1. Tạo database Green với phiên bản engine, extension, collation, timezone, encoding, parameter và quyền tương ứng.
2. Áp dụng schema tương thích hoặc migration đã được kiểm tra trên bản sao.
3. Tạo snapshot/backup nhất quán từ Blue và restore vào Green, hoặc dùng cơ chế seed phù hợp.
4. Thiết lập replication/CDC một chiều từ Blue sang Green nếu cần theo kịp write đang tiếp diễn.
5. Xác nhận các bảng, index, sequence/identity, constraint, large object, stored procedure và quyền đã được chuyển đầy đủ.

### Giai đoạn B: kiểm chứng khi Blue vẫn là nguồn ghi

1. Theo dõi replication lag và lỗi apply; đặt ngưỡng tối đa trước khi được phép cutover.
2. So sánh số lượng record, checksum/hash theo lô hoặc tổng hợp nghiệp vụ phù hợp. Chú ý các bảng thay đổi liên tục và dữ liệu có thể không so sánh bằng một câu count đơn giản.
3. Chạy query kiểm tra, contract test và smoke test read-only trên Green.
4. Kiểm tra hiệu năng, connection pool, index, query plan và capacity của Green.
5. Xác định rõ replication có bao phủ DDL, sequence, large object và các loại dữ liệu cần thiết hay không.

### Giai đoạn C: chuyển quyền ghi và traffic

1. Thông báo cửa sổ cutover và chuẩn bị điều phối.
2. Dừng hoặc quiesce các writer trên Blue: API, worker, CronJob, consumer và tác vụ batch liên quan.
3. Chờ các transaction đang mở kết thúc hoặc xử lý theo quy trình; xác nhận không còn writer cũ.
4. Chờ replication catch up đến điểm đồng bộ cuối cùng; xác minh lag đạt ngưỡng chấp nhận và dữ liệu quan trọng khớp.
5. Fencing Blue để không thể tiếp tục ghi; ghi nhận mốc chuyển quyền sở hữu dữ liệu.
6. Bật quyền ghi cho Green, xác nhận kết nối ứng dụng trỏ đúng database và chạy kiểm tra nghiệp vụ có kiểm soát.
7. Chuyển traffic sang Green; quan sát lỗi, latency, dữ liệu và queue.

### Giai đoạn D: sau cutover

1. Theo dõi database Green là nguồn ghi có thẩm quyền.
2. Giữ database Blue ở trạng thái read-only hoặc cách ly ghi trong thời gian rollback đã định.
3. Ghi lại giao dịch mới phát sinh trên Green và cơ chế phục hồi nếu cần quay lại.
4. Chỉ tắt replication/loại Blue khi đã hết cửa sổ rollback và dữ liệu được xác nhận.

Trong nhiều hệ thống, bước quiesce và catch-up tạo ra một khoảng ngắn không nhận write hoặc phải xếp hàng request. Cần đo và thông báo khoảng này. Nếu yêu cầu gần như zero downtime, cần kiến trúc replication, routing và write ownership phức tạp hơn; không thể đạt chỉ bằng việc tạo hai database và đổi DNS.

## 8. Kiểm tra tính nhất quán dữ liệu

Không chỉ so sánh số lượng record. Chọn phép kiểm tra dựa trên invariant nghiệp vụ và đặc điểm database.

| Phạm vi | Kiểm tra gợi ý | Lưu ý |
| --- | --- | --- |
| Số lượng record | Count theo bảng hoặc phân vùng | Dữ liệu đang ghi có thể làm hai lần đếm lệch tạm thời |
| Nội dung | Checksum/hash theo khóa hoặc theo batch | Chuẩn hóa cách serialize và bỏ qua cột biến động không liên quan |
| Quan hệ | Foreign key, orphan record, constraint violation | Xác minh cả constraint đã được tạo và validate |
| Giao dịch | Tổng tiền, số đơn, trạng thái thanh toán, ledger balance | So sánh invariant nghiệp vụ quan trọng hơn tổng count |
| Thứ tự thay đổi | LSN/GTID/offset hoặc watermark CDC | Xác nhận Green đã apply đến mốc cuối cùng cần thiết |
| Sequence/identity | Giá trị sequence tiếp theo và khóa đã dùng | Tránh trùng ID khi Green bắt đầu ghi |
| Dữ liệu ngoài bảng | Large object, file/object storage, extension, procedure | Có thể cần cơ chế copy riêng |
| Quyền và bảo mật | Role, grants, encryption, network access, audit | Không sao chép quyền rộng hơn mức cần thiết |

Với bảng lớn, thực hiện so sánh theo batch hoặc partition để tránh tạo tải đột biến. Nếu dữ liệu thay đổi liên tục, dùng watermark hoặc chốt một thời điểm quiesce để so sánh phần cuối. Lưu câu truy vấn, phạm vi, thời điểm, kết quả, sai lệch và người xác nhận.

## 9. Chọn mô hình theo yêu cầu

| Điều kiện | Mô hình thường phù hợp | Cần chứng minh |
| --- | --- | --- |
| Chỉ thay đổi code, schema không đổi hoặc tương thích ngược | Dùng chung database | v1/v2 cùng đọc ghi an toàn; tải DB đủ cho overlap |
| Thêm field/cột theo Expand → Migrate → Contract | Dùng chung database | v1 chịu được schema mở rộng; v2 hỗ trợ dữ liệu cũ; chưa Contract trong cửa sổ rollback |
| Migration lớn, thay engine hoặc thay cấu trúc sâu | Database Green riêng | Snapshot/CDC, consistency, cutover, quyền writer và rollback đã được diễn tập |
| Cần kiểm tra Green mà không tác động production data | Database clone riêng, read-only hoặc dữ liệu tổng hợp | Không phát sinh write/side effect vào nguồn thật; dữ liệu được bảo vệ đúng chính sách |
| Cần cách ly tải hoặc phạm vi sự cố database | Database riêng | Có capacity, backup, monitoring và vận hành độc lập cho cả hai |
| Yêu cầu cutover rất nhanh nhưng không thể chấp nhận mất write | Có thể dùng chung DB hoặc tách với replication đồng bộ/catch-up chặt | Phải chứng minh write ownership, thời điểm commit, fencing và RPO thực tế |
| Không có đội ngũ vận hành replication/CDC | Thường ưu tiên dùng chung nếu schema tương thích | Tránh tạo mô hình tách database vượt quá năng lực vận hành; nếu cần tách, đơn giản hóa cutover hoặc thuê managed capability đã hiểu rõ |

Nếu yêu cầu rollback nhanh sau cutover, hãy đánh giá cả dữ liệu sẽ phát sinh trong khoảng rollback. Database dùng chung có thể giúp cả hai màu thấy cùng write, nhưng chỉ khi binary cũ hiểu format đó. Database riêng cách ly tốt hơn trước cutover, nhưng sau khi Green nhận write thì quay lại Blue phức tạp hơn. Đây là trade-off phải ghi rõ trong change plan.

## 10. Thực hành Blue-Green trên Kubernetes hoặc cloud

Giả sử dịch vụ `orders` có hai Deployment `orders-blue` và `orders-green`. Service `orders` định tuyến đến Blue trước cutover. Database là dịch vụ managed bên ngoài cluster; ứng dụng nhận thông tin kết nối từ cấu hình và Secret được quản lý an toàn.

### 10.1. Mô hình dùng chung database

```mermaid
flowchart LR
    R[Service / Gateway] -->|trước cutover| B[orders-blue v1]
    R -. sau cutover .-> G[orders-green v2]
    B --> D[(orders-db)]
    G --> D
```

Trước cutover, xác nhận Blue và Green trỏ đến đúng database endpoint. Không in giá trị connection string hoặc password ra terminal/log. Kiểm tra v2 tương thích với schema hiện tại và v1 đọc được dữ liệu mà v2 có thể ghi. Tắt worker/scheduler Green trước khi cho phép xử lý công việc thật nếu chưa đến thời điểm chuyển quyền.

Một manifest Service đơn giản có thể chọn Blue bằng label:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: orders
  namespace: demo
spec:
  selector:
    app: orders
    color: blue
  ports:
    - name: http
      port: 80
      targetPort: 8080
```

Sau khi kiểm tra Green và dữ liệu tương thích, cập nhật selector sang `color: green` theo quy trình đã duyệt. Việc đổi selector chỉ chuyển traffic tới Pod phù hợp; nó không đổi database, dừng worker Blue hoặc đảm bảo giao dịch đang mở đã kết thúc. Những phần này cần runbook riêng.

### 10.2. Mô hình database riêng

```mermaid
flowchart LR
    R[Service / Gateway] -->|trước cutover| B[orders-blue v1]
    R -. sau cutover .-> G[orders-green v2]
    B --> DB[(orders-db-blue)]
    G --> DG[(orders-db-green)]
    DB -->|snapshot + CDC| DG
```

Trong mô hình này, Blue và Green có endpoint database riêng được cấu hình qua Secret/connection configuration của mỗi Deployment. Trước khi chuyển traffic, cần xác minh Green đã bắt kịp dữ liệu và đã có quyền ghi theo kế hoạch. Không chỉ thay selector Service: Service chọn Pod, còn connection string nằm trong cấu hình ứng dụng. Nếu thay database endpoint, phải triển khai cấu hình cho đúng màu và xác minh bằng thông tin định danh an toàn (ví dụ database name/cluster ID không nhạy cảm) thay vì in credential.

### 10.3. Các bước quan sát

```bash
# Xác nhận cluster và workload trước cutover.
kubectl config current-context
kubectl -n demo get deployments,pods -l app=orders -L color

# Xem Service đang chọn màu nào và EndpointSlice hiện tại.
kubectl -n demo get service orders -o yaml
kubectl -n demo get endpointslices -l kubernetes.io/service-name=orders

# Theo dõi rollout của Green.
kubectl -n demo rollout status deployment/orders-green --timeout=180s
kubectl -n demo describe deployment orders-green
```

Đối với database, dùng dashboard/CLI của hệ quản trị hoặc cloud provider để kiểm tra replication lag, connection, transaction, backup và trạng thái read-only/read-write. Lưu bằng chứng đã redact. Không ghi password, token, Secret manifest hoặc dữ liệu cá nhân vào báo cáo.

## 11. Lập kế hoạch rollback cho hai mô hình

### 11.1. Dùng chung database

Rollback thường gồm:

1. Dừng tăng traffic Green hoặc chuyển route về Blue.
2. Xác nhận Blue vẫn khỏe và schema/data hiện tại còn tương thích.
3. Tắt worker hoặc tác vụ Green nếu chúng có thể tiếp tục tạo side effect.
4. Theo dõi lỗi nghiệp vụ, DB, cache và queue sau khi quay lại.
5. Giữ schema mở rộng; không rollback migration phá hủy chỉ để đưa database về trạng thái cũ nếu không cần thiết.

Điều kiện tiên quyết là Blue có thể đọc mọi dữ liệu Green đã ghi. Nếu không, cần forward-fix hoặc xử lý dữ liệu trước khi chuyển.

### 11.2. Database riêng

Rollback cần một quyết định dữ liệu rõ ràng:

1. Dừng hoặc quiesce write trên Green để chốt tập giao dịch phát sinh sau cutover.
2. Xác định thay đổi nào đã được đồng bộ ngược sang Blue, thay đổi nào chưa.
3. Chạy reverse replication hoặc reconciliation đã được thiết kế và kiểm thử; giải quyết conflict theo khóa nghiệp vụ và thứ tự giao dịch.
4. Xác minh invariant, sequence/identity, ledger và các side effect ngoài database.
5. Fencing Green để ngăn tiếp tục ghi; chuyển quyền ghi về Blue theo mốc đã xác nhận.
6. Chuyển traffic về Blue và theo dõi toàn bộ luồng nghiệp vụ.

Nếu không có cách đồng bộ ngược an toàn, có thể phải giữ Green là nguồn dữ liệu chính và chỉ rollback binary/logic ứng dụng về phiên bản tương thích, hoặc thực hiện forward-fix. Không được tuyên bố rollback hoàn tất chỉ vì Service đã trỏ lại Blue.

### 11.3. Các câu hỏi bắt buộc trong runbook

- Ai có quyền dừng write và xác nhận không còn transaction đang chạy?
- Làm thế nào để ngăn Blue và Green cùng ghi khi chỉ một bên được phép làm primary?
- RPO chấp nhận được là bao nhiêu; có giao dịch nào được phép mất không?
- Replication/CDC chạy một chiều hay hai chiều; đã thử tình huống failover và conflict chưa?
- Có thể đưa schema và dữ liệu về trạng thái tương thích không; thao tác nào không thể đảo ngược?
- Các event đã phát, email, thanh toán, webhook và job đang chạy được đối soát thế nào?
- Điều kiện nào cho phép mở lại traffic và kết thúc sự cố?

## 12. Bài tập tình huống

Một nền tảng thương mại điện tử chuẩn bị phát hành `orders` v2. Blue đang chạy trên ba replica và dùng database PostgreSQL managed. Green được dựng ở một node pool riêng. v2 cần thêm cột `delivery_window`, thay đổi enum trạng thái giao hàng và bổ sung index lớn. Đội vận hành muốn giữ khả năng quay về v1 trong 30 phút đầu sau cutover. Dịch vụ nhận đơn liên tục; không được mất giao dịch đã xác nhận. Hệ thống hiện có thể tạo snapshot và dùng CDC một chiều từ Blue sang Green.

Hãy phân tích và trả lời:

1. Nếu Blue và Green dùng chung database, cần triển khai schema theo thứ tự nào để v1 vẫn chạy được?
2. Nếu dùng database riêng, snapshot tại thời điểm T0 chưa đủ vì sao? Những giao dịch nào cần CDC chuyển sang Green?
3. Trước cutover, cần kiểm tra replication lag và consistency ở những bảng/invariant nào?
4. Làm sao bảo đảm chỉ một môi trường có quyền ghi sau khi chuyển? Hãy nêu bước quiesce, catch-up và fencing.
5. Nếu Green đã nhận 200 đơn mới và sau đó phát hiện lỗi, điều kiện gì phải đạt trước khi quay về database Blue?
6. Nếu không có reverse CDC đã thử nghiệm, phương án rollback nào an toàn hơn việc đổi connection string ngay lập tức?
7. Chọn mô hình và nêu trade-off về downtime, tài nguyên, mức cách ly và khả năng rollback.

### Hướng phân tích tham khảo

Với database dùng chung, thêm `delivery_window` theo cách nullable hoặc có default tương thích, triển khai code v2 đọc cả dữ liệu cũ và mới, trì hoãn việc xóa/đổi enum cũ cho đến khi hết nhu cầu rollback. Index lớn cần đánh giá cách tạo ít khóa hoặc online theo khả năng PostgreSQL và phiên bản đang dùng. Blue phải tiếp tục chạy được trong toàn bộ cửa sổ 30 phút.

Với database riêng, snapshot chỉ cung cấp dữ liệu đến T0. CDC phải chuyển mọi giao dịch commit sau T0 sang Green, bao gồm thay đổi đơn hàng, trạng thái thanh toán/giao hàng và bảng liên quan. Trước cutover, dừng writer Blue, chờ transaction hoàn tất, chờ CDC apply đến watermark cuối, xác minh các invariant và sequence, rồi fencing Blue trước khi bật writer Green.

Nếu Green đã nhận 200 đơn mới, không thể chuyển về Blue chỉ vì có snapshot cũ. Cần reverse CDC hoặc reconciliation đã được thử nghiệm để chuyển các đơn và side effect hợp lệ về Blue; nếu không có, giữ Green làm nguồn dữ liệu chính và rollback ứng dụng về binary tương thích hoặc forward-fix. Chọn database riêng khi yêu cầu cách ly/migration đáng kể đủ để biện minh cho độ phức tạp CDC và rollback; chọn database dùng chung nếu thay đổi có thể mở rộng tương thích và ưu tiên cutover đơn giản.

## 13. Checklist trước khi quyết định dùng chung hay tách database

- [ ] Đã lập danh sách toàn bộ thành phần có trạng thái: database, cache, queue, object storage, search, session và worker.
- [ ] Đã xác định nguồn dữ liệu có thẩm quyền trong từng giai đoạn.
- [ ] Đã đánh giá schema, enum, null/default, constraint và ý nghĩa dữ liệu giữa v1/v2.
- [ ] Đã xác định Blue và Green có thể cùng ghi hay phải có một writer duy nhất.
- [ ] Nếu dùng chung DB, đã chứng minh Blue đọc được dữ liệu do Green tạo ra trong cửa sổ rollback.
- [ ] Nếu tách DB, đã kiểm tra snapshot, CDC/replication lag, DDL, sequence, object và consistency.
- [ ] Đã có kế hoạch quiesce, catch-up, fencing và chuyển quyền ghi.
- [ ] Đã xác định cách xử lý dữ liệu phát sinh sau cutover nếu rollback.
- [ ] Đã đánh giá capacity, connection pool, backup, monitoring và chi phí của cả hai mô hình.
- [ ] Đã kiểm thử runbook cutover/rollback trong môi trường phù hợp.
- [ ] Đã lưu bằng chứng, người xác nhận, RPO/RTO và rủi ro còn lại.

Blue-Green giúp tách hai môi trường ứng dụng để kiểm tra và chuyển traffic có kiểm soát. Quyết định database dùng chung hay riêng xác định cách hai môi trường nhìn thấy, thay đổi và phục hồi trạng thái nghiệp vụ. Dùng chung database đơn giản hóa đồng bộ nhưng đòi hỏi tương thích giữa hai phiên bản. Tách database tăng cách ly nhưng yêu cầu snapshot/replication, chuyển quyền ghi và kế hoạch rollback dữ liệu có kỷ luật. Hãy chọn theo yêu cầu consistency, downtime, năng lực vận hành và hậu quả nếu phải quay lại sau khi Green đã nhận giao dịch thật.
