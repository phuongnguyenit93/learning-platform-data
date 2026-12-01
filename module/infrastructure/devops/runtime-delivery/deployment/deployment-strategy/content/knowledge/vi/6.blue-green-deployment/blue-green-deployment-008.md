# Quay lại môi trường cũ và kiểm tra điều kiện tương thích dữ liệu

> **Chương: Triển khai Blue-Green.** Trong module `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY`, người học so sánh Recreate, Rolling Update, Blue-Green và Canary theo downtime, tài nguyên và mức rủi ro; thực hành chuyển lưu lượng, kiểm tra sức khỏe, quan sát bản phát hành, bảo đảm tương thích dữ liệu và rollback trên Kubernetes hoặc cloud. Bài này đi sâu vào câu hỏi quan trọng nhất sau cutover: **khi Green đã nhận traffic và ghi dữ liệu, Blue còn có thể tiếp quản an toàn hay không?**

## 1. Rollback Blue-Green thực sự có nghĩa gì?

Blue-Green duy trì hai môi trường có khả năng chạy ứng dụng:

- **Blue:** phiên bản hiện tại đã phục vụ người dùng và được xem là môi trường ổn định.
- **Green:** phiên bản mới được triển khai, kiểm tra sức khỏe và chuẩn bị trước khi nhận traffic.

Khi cutover, bộ định tuyến chuyển traffic từ Blue sang Green. Nếu phát hiện lỗi, thao tác rollback thường chuyển traffic trở lại Blue. Việc chuyển routing có thể nhanh, nhưng chỉ khôi phục được dịch vụ nếu Blue vẫn chạy được với **trạng thái dữ liệu hiện tại** và các phụ thuộc mà Green đã thay đổi.

Ví dụ:

```text
Trước cutover:
  Users -> Router -> Blue (v2.4.0) -> Database schema v17
                    Green (v2.5.0) -> kiểm thử, chưa nhận traffic

Sau cutover:
  Users -> Router -> Green (v2.5.0) -> Database schema v18
                    Blue  (v2.4.0) -> còn chạy nhưng không nhận traffic

Khi cần rollback:
  Users -> Router -> Blue (v2.4.0) -> Database schema hiện tại
                    Green (v2.5.0) -> ngừng nhận traffic
```

Sơ đồ này chỉ an toàn nếu Blue có thể đọc và xử lý dữ liệu đang nằm trong schema v18, kể cả dữ liệu được Green tạo hoặc cập nhật sau cutover. Nếu Green ghi giá trị mới mà Blue không hiểu, việc đổi router trở lại Blue có thể khiến lỗi tiếp tục hoặc làm sai dữ liệu.

Do đó, cần tách ba hành động:

1. **Traffic rollback:** chuyển request mới về Blue.
2. **Application rollback:** khởi chạy lại đúng artifact và cấu hình Blue.
3. **Data recovery:** xử lý schema, record hoặc side effect đã phát sinh sau cutover.

Ba hành động có thể có thời gian và điều kiện khác nhau. Traffic rollback không tự đảo ngược migration hoặc dữ liệu.

## 2. Kiểm tra tương thích dữ liệu trước cutover

Trước khi đưa Green vào phục vụ, hãy xác minh cả hai phiên bản với trạng thái dữ liệu trong giai đoạn chuyển tiếp.

### 2.1. Bốn câu hỏi về đọc và ghi

| Kiểm tra | Câu hỏi | Rủi ro nếu không đạt |
| --- | --- | --- |
| Green đọc dữ liệu cũ | Green có đọc được record được tạo bởi Blue trước cutover không? | Green lỗi khi gặp field thiếu, giá trị cũ hoặc schema cũ |
| Green ghi dữ liệu mới | Dữ liệu Green ghi có còn nằm trong định dạng mà Blue hiểu được không? | Rollback về Blue gây lỗi parse hoặc sai nghiệp vụ |
| Blue đọc dữ liệu mới | Blue có đọc được record do Green tạo/cập nhật không? | Blue không thể tiếp quản sau cutover |
| Blue và Green cùng ghi trong giai đoạn overlap | Nếu connection cũ hoặc worker vẫn hoạt động, hai phiên bản có thể cùng ghi mà không xung đột không? | Mất cập nhật, ghi đè, vi phạm invariant hoặc xử lý trùng |

Không chỉ kiểm tra kiểu dữ liệu trong database. Cần kiểm tra ý nghĩa nghiệp vụ: đơn hàng có trạng thái mới, tiền tệ có độ chính xác khác, cách tính thuế thay đổi, event có field bắt buộc mới hoặc dữ liệu được mã hóa bằng key mới đều có thể khiến phiên bản cũ không xử lý được dù schema SQL vẫn hợp lệ.

### 2.2. Ma trận tương thích cần lập

Ví dụ, Blue v2.4 và Green v2.5 dùng chung bảng `orders`:

| Tình huống | Kết quả mong muốn | Cách kiểm tra |
| --- | --- | --- |
| Green đọc order do Blue tạo | Thành công, giữ đúng ý nghĩa field | Chạy contract test trên snapshot dữ liệu Blue |
| Green ghi order mới | Record vẫn có các field/giá trị Blue cần | So sánh record và thử đọc bằng binary Blue |
| Green cập nhật order cũ | Không làm mất thông tin Blue cần | Test update và round-trip bằng cả hai phiên bản |
| Blue đọc order do Green tạo | Thành công hoặc có fallback an toàn | Chạy binary Blue với fixture được Green tạo |
| Blue cập nhật record Green đã thay đổi | Không ghi đè mất dữ liệu mới | Kiểm tra concurrency/version/optimistic locking |
| Event do Green phát ra | Consumer Blue hoặc worker cũ hiểu được | Contract test producer-consumer |

Kết quả cần được ghi thành điều kiện phát hành, không chỉ nhận xét “hai bản tương thích”. Ví dụ: “Blue v2.4 phải đọc được mọi giá trị `status` mà Green v2.5 ghi trong suốt thời gian rollback window”.

## 3. Chiến lược expand-contract cho database

Một cách phổ biến để giữ khả năng rollback là tách thay đổi schema thành nhiều lần phát hành, thay vì thay đổi phá hủy trong một cutover.

### 3.1. Expand — mở rộng schema theo hướng tương thích

Ở giai đoạn đầu, chỉ thêm cấu trúc mới mà không làm hỏng ứng dụng cũ:

- Thêm cột nullable hoặc có default tương thích.
- Thêm bảng/index mới.
- Mở rộng enum hoặc miền giá trị theo cách consumer cũ vẫn chịu được.
- Duy trì cột cũ và cột mới song song.
- Tránh rename/drop cột mà Blue đang cần.

Ví dụ schema cũ:

```sql
CREATE TABLE orders (
    id BIGINT PRIMARY KEY,
    status VARCHAR(20) NOT NULL,
    total_amount DECIMAL(12, 2) NOT NULL
);
```

Green cần lưu mã tiền tệ:

```sql
ALTER TABLE orders
ADD COLUMN currency_code CHAR(3) NULL;
```

Việc thêm cột nullable thường ít phá vỡ ứng dụng cũ hơn thao tác rename/drop, nhưng vẫn phải đánh giá lock, thời gian migration, dung lượng, index và hành vi database cụ thể. Một DDL có vẻ additive vẫn có thể khóa bảng hoặc làm tăng replication lag.

### 3.2. Migrate/backfill — chuyển dữ liệu có kiểm soát

Sau khi schema mới tồn tại:

1. Triển khai code có thể đọc cả dạng cũ và mới.
2. Ghi dữ liệu mới theo quy tắc tương thích.
3. Backfill dữ liệu cũ theo batch có thể tiếp tục sau lỗi.
4. Đối chiếu số lượng record, null count, checksum hoặc invariant nghiệp vụ.
5. Theo dõi replication lag, lock contention và lỗi trong quá trình backfill.

Ví dụ:

```sql
UPDATE orders
SET currency_code = 'VND'
WHERE currency_code IS NULL;
```

Lệnh trên chỉ phù hợp nếu mọi record thiếu currency thực sự là VND. Trong hệ thống thật, giá trị phải lấy từ nguồn nghiệp vụ đáng tin cậy; không gán default chỉ để làm hết NULL.

Backfill nên chia batch, có checkpoint và có khả năng chạy lại an toàn. Nếu bảng lớn, tránh một transaction khổng lồ gây lock kéo dài hoặc tạo áp lực lên database.

### 3.3. Contract — loại bỏ cấu trúc cũ sau khi hết rollback window

Chỉ khi:

- Không còn phiên bản Blue hoặc consumer cũ cần field cũ.
- Rollback window đã kết thúc và quyết định giữ Green đã được xác nhận.
- Dữ liệu mới đã được backfill và đối chiếu.
- Các báo cáo, job, ETL, consumer và truy vấn ad hoc đã chuyển sang cấu trúc mới.

...mới cân nhắc xóa cột cũ hoặc dọn cấu trúc tương thích tạm thời. Contract thường là một release riêng sau cutover, không nên gộp vào migration của Green nếu vẫn cần khả năng quay lại Blue.

### 3.4. Timeline minh họa

```text
Release A — Expand
  DB: thêm currency_code (nullable)
  App Blue: vẫn dùng status/total_amount
  App Green: đọc được cả record cũ và mới

Release B — Migrate
  DB: backfill currency_code, kiểm tra dữ liệu
  App: đọc theo cấu trúc mới, vẫn giữ field cũ
  Rollback về Blue vẫn được hỗ trợ

Release C — Blue-Green cutover
  Green nhận traffic, ghi theo hợp đồng tương thích
  Blue được giữ lại trong rollback window

Release D — Contract (sau khi chốt không rollback)
  Xác nhận không còn consumer cũ
  Loại bỏ field/cấu trúc cũ trong lần phát hành riêng
```

## 4. Các kiểu thay đổi khiến rollback dữ liệu nguy hiểm

| Thay đổi | Vì sao Blue có thể không tương thích | Hướng xử lý |
| --- | --- | --- |
| Drop/rename cột Blue đang đọc | Query hoặc ORM của Blue thất bại | Giữ cột cũ qua rollback window; contract sau |
| Thêm giá trị enum mới | Blue có thể reject hoặc rơi vào nhánh xử lý sai | Dùng giá trị trung gian tương thích, kiểm tra consumer cũ |
| Thay đổi đơn vị/ý nghĩa field | Dữ liệu vẫn đúng kiểu nhưng sai nghĩa với Blue | Version hóa field, chuyển đổi có kiểm chứng |
| Green ghi format JSON mới | Parser Blue có thể thất bại hoặc bỏ qua dữ liệu quan trọng | Giữ format cũ hoặc version hóa payload |
| Thay đổi event/message schema | Consumer cũ không parse hoặc xử lý sai | Schema registry, backward/forward compatibility và contract test |
| Thay đổi encryption key | Blue không giải mã được dữ liệu mới | Giữ key cũ trong thời gian cần thiết, hỗ trợ nhiều key/version |
| Thay đổi unique constraint hoặc invariant | Dữ liệu mới có thể vi phạm giả định của Blue | Kiểm tra invariant, migration theo giai đoạn |
| Green xóa hoặc hợp nhất record | Blue kỳ vọng record cũ vẫn tồn tại | Soft-delete/tombstone, audit và quy trình phục hồi |
| Thay đổi thứ tự hoặc semantics trạng thái | Blue diễn giải sai vòng đời nghiệp vụ | Version hóa state machine và mapping tương thích |

Điểm cốt lõi: tương thích dữ liệu bao gồm **schema, giá trị, semantics và hành vi ghi**, không chỉ khả năng kết nối tới cùng database.

## 5. Chọn cách xử lý dữ liệu khi rollback

Không phải mọi lỗi sau cutover đều cần khôi phục database. Hãy phân loại:

### 5.1. Chỉ cần chuyển traffic về Blue

Có thể chỉ cần traffic rollback khi:

- Green chưa thay đổi schema theo hướng phá vỡ Blue.
- Dữ liệu Green ghi vẫn được Blue đọc và xử lý đúng.
- Không có side effect ngoài database không thể đảo ngược.
- Blue vẫn có đủ capacity và dependency để nhận toàn bộ traffic.

Ví dụ: Green chỉ thay đổi UI/API logic, database contract không đổi, và contract test chứng minh Blue đọc được record do Green tạo. Khi đó, chuyển routing có thể đủ để phục hồi dịch vụ.

### 5.2. Cần dừng ghi hoặc chuyển sang chế độ chỉ đọc

Nếu chưa biết dữ liệu Green mới ghi có an toàn cho Blue không, có thể cần:

1. Tạm dừng nhận thao tác ghi.
2. Chờ request/transaction đang chạy hoàn tất.
3. Chụp trạng thái và lưu log/audit cần thiết.
4. Đối chiếu schema và các record bị ảnh hưởng.
5. Chuyển traffic về Blue ở chế độ read-only hoặc giới hạn chức năng.
6. Mở lại ghi sau khi xác minh invariant.

Write freeze giúp giảm biến động trong lúc chuyển đổi, nhưng gây ảnh hưởng nghiệp vụ và cần được tính vào RTO. Nếu Blue không đọc được dữ liệu Green đã ghi, write freeze một mình không giải quyết được vấn đề; vẫn cần transform/repair hoặc forward-fix.

### 5.3. Cần migration ngược hoặc chuyển đổi dữ liệu

Migration ngược chỉ an toàn nếu có thể đảo chiều mà không mất thông tin và đã được kiểm thử. Một phép chuyển đổi như đổi đơn vị, làm tròn số, gộp record hoặc xóa field có thể mất thông tin nên không thể đảo ngược bằng một câu SQL đơn giản.

Nếu cần transform:

- Tạo mapping rõ từ format Green về format Blue.
- Chạy trên bản sao dữ liệu hoặc staging với dữ liệu đại diện.
- Kiểm tra số lượng, checksum và invariant.
- Xác định cách xử lý record được cập nhật đồng thời.
- Có audit trail và khả năng chạy lại an toàn.
- Chỉ cho phép traffic ghi trở lại khi dữ liệu đã được xác nhận.

### 5.4. Cần forward-fix thay vì rollback

Nếu Green đã ghi dữ liệu không thể chuyển về format Blue mà không mất thông tin, hướng an toàn có thể là sửa tiến lên:

- Giữ Green hoặc phiên bản hotfix tương thích.
- Dừng chức năng gây lỗi bằng feature flag nếu có thể.
- Sửa bug và phát hành bản mới theo đường triển khai đã kiểm chứng.
- Không đưa Blue trở lại nếu Blue sẽ đọc sai dữ liệu hiện tại.

Rollback về một binary cũ không phải lúc nào cũng là hành động phục hồi đúng. Quyết định phải dựa trên khả năng tương thích dữ liệu và mức độ an toàn nghiệp vụ.

### 5.5. Khôi phục backup/PITR — lựa chọn có thể mất dữ liệu mới

Restore snapshot hoặc point-in-time recovery (PITR) có thể đưa database về trạng thái trước cutover, nhưng mọi giao dịch hợp lệ sau mốc phục hồi có nguy cơ bị mất. Cần đánh giá:

- RPO cho phép mất bao nhiêu dữ liệu.
- Có thể replay transaction/event sau thời điểm backup không.
- Tác động đến các dịch vụ khác cùng dùng database.
- Cách tránh xử lý lại side effect như gửi thanh toán, email, webhook.
- Thời gian restore và xác minh có đáp ứng RTO không.

Không restore toàn bộ database chỉ để rollback một ứng dụng nếu database dùng chung nhiều dịch vụ mà chưa đánh giá tác động. Backup là phương án phục hồi dữ liệu, không phải nút undo vô hại.

## 6. Những vùng trạng thái ngoài database phải kiểm tra

Blue-Green thường chia sẻ hoặc tương tác với nhiều hệ thống ngoài ứng dụng. Một cutover và rollback cần rà soát:

| Thành phần | Câu hỏi tương thích |
| --- | --- |
| Message queue/event bus | Green đã phát message schema mới chưa? Consumer Blue có đọc được không? |
| Worker/background job | Blue và Green có cùng chạy scheduler/consumer, xử lý trùng hoặc tranh lease không? |
| Cache | Key format, serialization và invalidation có tương thích giữa hai phiên bản không? |
| Session | Session tạo bởi Green có được Blue đọc không? Session có nằm trong memory của một môi trường không? |
| File/object storage | Green có đổi path, metadata, format hoặc encryption không? |
| Search index | Mapping/index mới có tương thích query của Blue không? |
| External API | Green có thay đổi contract, token scope, webhook hoặc side effect không? |
| Feature flag | Trạng thái flag có được giữ nhất quán khi chuyển traffic không? |
| Scheduler/cron | Hai môi trường có thể cùng chạy job gây gửi trùng hoặc ghi trùng không? |
| Encryption/key management | Blue có còn quyền và key để đọc dữ liệu Green ghi không? |

Nếu Blue và Green cùng khởi động worker, phải bảo đảm chỉ một bên được quyền chạy job độc quyền hoặc job có idempotency/fencing. Việc chuyển HTTP traffic không tự chuyển quyền sở hữu queue consumer và scheduler.

## 7. Dual-write và đồng bộ dữ liệu: dùng khi nào?

Một số migration cần ghi đồng thời vào cấu trúc cũ và mới để Blue/Green cùng hoạt động. Dual-write có thể hữu ích nhưng làm tăng độ phức tạp:

- Một lần ghi có thể thành công ở database cũ nhưng thất bại ở database mới.
- Retry có thể ghi trùng nếu không có idempotency.
- Hai bản ghi có thể lệch thứ tự hoặc cập nhật đè nhau.
- Transaction phân tán giữa hai hệ thống không tự có tính nguyên tử.
- Backfill có thể ghi đè một cập nhật mới nếu không có version/checkpoint.

Nếu dùng dual-write, cần thiết kế rõ:

1. Nguồn dữ liệu chuẩn (source of truth) trong từng giai đoạn.
2. Outbox/CDC hoặc cơ chế phát thay đổi bền vững.
3. Idempotency key và version/sequence để phát hiện trùng hoặc out-of-order.
4. Cách retry, dead-letter và reconcile sai lệch.
5. Metric độ trễ đồng bộ và ngưỡng dừng cutover.
6. Quy trình ngừng dual-write sau khi hết rollback window.

Không bật dual-write chỉ để “cho chắc”. Nếu cùng một transaction cần cập nhật hai nơi, phải giải thích rõ cách phục hồi khi một phía thất bại và ai là nguồn dữ liệu chuẩn.

## 8. Quy trình Blue-Green cutover và rollback

### Giai đoạn A — Trước khi tạo Green

1. Ghi nhận release ID, artifact digest, config revision và trạng thái Blue.
2. Kiểm tra Green đọc được dữ liệu hiện tại.
3. Áp dụng migration expand tương thích; không drop/rename cấu trúc Blue cần.
4. Xác nhận worker, queue, scheduler và side effect không chạy trùng.
5. Xác định rollback window, RTO/RPO, điều kiện dừng và người ra quyết định.
6. Kiểm tra Blue còn chạy được, đủ capacity và giữ được quyền truy cập database/secret.

### Giai đoạn B — Khởi động và kiểm tra Green

1. Triển khai Green bằng artifact đã pin digest và cấu hình đã review.
2. Kiểm tra startup/readiness, dependency, database connectivity và schema compatibility.
3. Chạy smoke test và synthetic transaction.
4. Nếu cần, chạy shadow/read-only traffic để quan sát mà không tạo side effect.
5. Xác minh không có job/consumer Green ghi dữ liệu ngoài kế hoạch.

### Giai đoạn C — Cutover

1. Quyết định chuyển traffic theo release gate.
2. Chuyển router/Ingress/load balancer sang Green.
3. Xử lý kết nối đang tồn tại ở Blue theo chính sách drain.
4. Theo dõi metric theo phiên bản: error rate, latency, saturation và lỗi nghiệp vụ.
5. Theo dõi write volume, schema errors, queue lag, replication lag và data invariant.
6. Giữ Blue sẵn sàng trong rollback window; không xóa image, config hoặc quyền truy cập cần thiết.

### Giai đoạn D — Quyết định giữ Green hay rollback

Định nghĩa ngưỡng trước cutover, ví dụ:

| Tín hiệu | Hành động |
| --- | --- |
| 5xx hoặc lỗi nghiệp vụ vượt ngưỡng release | Dừng tăng traffic/đánh giá rollback |
| p95/p99 latency tăng kéo dài | Kiểm tra saturation và dependency; rollback nếu vượt SLO |
| Lỗi đọc/ghi schema hoặc event tăng | Dừng ghi/chức năng liên quan; đánh giá tương thích |
| Phát hiện record sai invariant hoặc mất dữ liệu | Ngừng thao tác ghi liên quan, kích hoạt quy trình data incident |
| Queue lag hoặc consumer duplicate tăng | Tạm dừng worker/consumer gây lỗi và reconcile |
| Không có lỗi, metric ổn định đủ cửa sổ | Tiếp tục giữ Green, đóng rollback window theo phê duyệt |

### Giai đoạn E — Rollback

1. Dừng hoặc giới hạn write nếu cần để tránh phát sinh thêm dữ liệu không tương thích.
2. Xác nhận Blue có thể đọc và ghi trạng thái hiện tại.
3. Chuyển router về Blue.
4. Drain connection ở Green và ngăn worker/scheduler chạy trùng.
5. Chạy smoke test trên Blue, kiểm tra giao dịch và data invariant.
6. Nếu dữ liệu cần transform, thực hiện quy trình đã phê duyệt trước khi mở lại ghi.
7. Ghi nhận release ID, thời gian, số giao dịch ảnh hưởng và hành động phục hồi.

### Giai đoạn F — Đóng rollback window và contract

Khi Green ổn định đủ thời gian và được chấp nhận:

- Gỡ Blue theo quy trình có kiểm soát.
- Chuyển worker, scheduler và quyền sở hữu job về trạng thái mục tiêu.
- Chỉ sau đó mới thực hiện migration contract xóa cấu trúc cũ.
- Lưu hồ sơ release và bằng chứng tương thích.

## 9. Ví dụ trên Kubernetes: đổi Service selector và quay lại

Một cách đơn giản để triển khai Blue-Green trên Kubernetes là duy trì hai Deployment riêng và một Service active trỏ tới một màu tại một thời điểm. Ví dụ dưới đây minh họa ba tài nguyên:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api-blue
  namespace: production
spec:
  replicas: 3
  selector:
    matchLabels:
      app: orders-api
      track: blue
  template:
    metadata:
      labels:
        app: orders-api
        track: blue
    spec:
      containers:
        - name: api
          image: registry.example.com/team/orders-api@sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa
          ports:
            - name: http
              containerPort: 8080
          readinessProbe:
            httpGet:
              path: /readyz
              port: http
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api-green
  namespace: production
spec:
  replicas: 3
  selector:
    matchLabels:
      app: orders-api
      track: green
  template:
    metadata:
      labels:
        app: orders-api
        track: green
    spec:
      containers:
        - name: api
          image: registry.example.com/team/orders-api@sha256:bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb
          ports:
            - name: http
              containerPort: 8080
          readinessProbe:
            httpGet:
              path: /readyz
              port: http
---
apiVersion: v1
kind: Service
metadata:
  name: orders-api-active
  namespace: production
spec:
  selector:
    app: orders-api
    track: blue
  ports:
    - name: http
      port: 80
      targetPort: http
  type: ClusterIP
```

Trong ví dụ, Blue và Green có label `track` khác nhau. Service active ban đầu chọn Blue. Sau khi Green Ready và qua kiểm thử, thay selector:

```bash
kubectl patch service orders-api-active -n production \
  -p '{"spec":{"selector":{"app":"orders-api","track":"green"}}}'
kubectl get endpointslice -n production \
  -l kubernetes.io/service-name=orders-api-active -o wide
```

Nếu cần rollback traffic về Blue và đã xác minh tương thích dữ liệu:

```bash
kubectl patch service orders-api-active -n production \
  -p '{"spec":{"selector":{"app":"orders-api","track":"blue"}}}'
kubectl get endpointslice -n production \
  -l kubernetes.io/service-name=orders-api-active -o wide
```

Các lệnh trên chỉ thay selector của Service. EndpointSlice và proxy cần thời gian cập nhật; connection đã mở có thể tiếp tục đi tới Pod Green cho đến khi drain/timeout. Nếu có Ingress, service mesh hoặc cloud load balancer bên ngoài, phải xác minh đường định tuyến thực tế của các tầng đó.

Ví dụ cũng chưa bao gồm resource request/limit, PodDisruptionBudget, security context, secret, migration và policy. Trong môi trường thật, dùng manifest/Helm/GitOps đã review và pin image bằng digest. Không scale Blue về 0 ngay sau cutover nếu Blue còn là phương án rollback.

### 9.1. Xác minh trước và sau khi đổi selector

Trước cutover:

```bash
kubectl get deployment orders-api-blue orders-api-green -n production
kubectl get pods -n production -l app=orders-api -o wide --show-labels
kubectl get endpointslice -n production \
  -l kubernetes.io/service-name=orders-api-active -o yaml
```

Xác minh:

- Đủ số Pod Green Ready và không có lỗi startup.
- Smoke test trực tiếp Green hoặc qua Service kiểm thử riêng thành công.
- Green đọc được dữ liệu hiện có và không ghi dữ liệu ngoài kế hoạch trong giai đoạn test.
- Blue còn Ready, có đủ capacity để tiếp nhận traffic nếu rollback.
- Cấu hình, secret và quyền database của cả hai môi trường còn hợp lệ.

Sau cutover, kiểm tra selector, EndpointSlice, target health ở LB, release annotation, metric theo màu và giao dịch nghiệp vụ. Không kết luận thành công chỉ từ lệnh patch trả về thành công.

## 10. Tình huống thực tế

### Tình huống A — Thêm field tùy chọn

Green thêm field `delivery_note` nullable. Blue không biết field này nhưng không xóa hoặc ghi đè dữ liệu ngoài các cột nó quản lý. Green đọc được record cũ và Blue đọc được record Green tạo.

**Đánh giá:** Có thể rollback bằng traffic switch nếu contract test chứng minh hai phiên bản tương thích và không có consumer khác bị ảnh hưởng. Giữ cột mới trong rollback window; chưa thực hiện contract migration.

### Tình huống B — Thêm trạng thái đơn hàng mới

Green ghi `status = 'AWAITING_PICKUP'`, nhưng Blue chỉ hiểu `PENDING`, `PAID`, `CANCELLED`.

**Đánh giá:** Không thể mặc định chuyển traffic về Blue. Blue có thể reject record, hiển thị sai hoặc thực hiện hành động sai. Cần cập nhật Blue để hiểu giá trị mới trước, dùng mapping tương thích, hoặc giới hạn Green không ghi trạng thái mới trong rollback window.

### Tình huống C — Đổi cấu trúc JSON event

Green phát event có field mới bắt buộc và đổi semantics của một field hiện tại. Một consumer Blue cũ vẫn đọc topic.

**Đánh giá:** Kiểm tra backward/forward compatibility của schema và tất cả consumer. Có thể phát event versioned mới hoặc dual-publish theo giai đoạn. Chỉ chuyển traffic HTTP không giải quyết được consumer đang chạy nền.

### Tình huống D — Migration xóa cột cũ

Green migration drop cột `legacy_code`, trong khi Blue vẫn query cột đó. Green đã phục vụ giao dịch trong 10 phút.

**Đánh giá:** Chuyển router về Blue sẽ khiến query lỗi. Không được coi traffic switch là rollback hoàn chỉnh. Cần forward-fix hoặc phục hồi schema/dữ liệu theo kế hoạch đã thử nghiệm; migration contract lẽ ra phải chờ rollback window kết thúc.

## 11. Bài thực hành: quyết định có thể quay lại Blue hay không

### Bối cảnh

Một hệ thống đặt hàng chuyển từ Blue v2.4 sang Green v2.5. Hai môi trường dùng chung database. Green thêm cột `fulfillment_state`, cập nhật một số order và phát event `OrderFulfillmentUpdated`. Blue v2.4 không biết cột mới và consumer Blue chỉ nhận các event version 1.

Thông tin nhóm đã biết:

- Migration thêm cột mới nhưng chưa drop cột cũ.
- Green ghi `fulfillment_state = 'PICKING'` cho một số đơn.
- Event mới có thêm field `warehouse_id`.
- Một worker Blue cũ vẫn đang consume cùng queue.
- Blue vẫn còn chạy và health check thành công.

### Nhiệm vụ

1. Xác định vì sao health check thành công chưa đủ chứng minh Blue rollback an toàn.
2. Lập ma trận đọc/ghi giữa Blue và Green cho record order và event.
3. Chọn cách xử lý trạng thái `PICKING` để Blue không diễn giải sai.
4. Xác định worker nào được phép consume trong lúc cutover/rollback.
5. Đề xuất thứ tự dừng ghi, chuyển traffic, kiểm tra dữ liệu và mở lại traffic.
6. Xác định điều kiện nào cho phép traffic rollback đơn giản và điều kiện nào buộc forward-fix.

### Gợi ý lời giải

Blue health check chỉ xác nhận process và dependency theo probe, không xác nhận Blue hiểu mọi record Green đã ghi. Trước rollback phải kiểm tra Blue có hỗ trợ `fulfillment_state` mới hay không, hoặc bảo đảm Green không tạo giá trị mà Blue không hiểu trong rollback window. Worker Blue cũ có thể reject event hoặc xử lý sai; phải dừng/upgrade consumer hoặc phát event version tương thích.

Nếu Blue không hiểu trạng thái `PICKING`, không mở lại ghi trên Blue chỉ bằng cách đổi Service selector. Có thể giữ Green, sửa tiến lên, hoặc chạy mapping dữ liệu đã kiểm thử trước khi đưa Blue trở lại. Cần kiểm tra queue lag, event redelivery, duplicate và invariant order trước khi đóng sự cố.

## 12. Checklist tương thích dữ liệu trước khi giữ Green

| Nhóm | Kiểm tra cần có |
| --- | --- |
| Schema | Không drop/rename cấu trúc Blue còn cần trong rollback window |
| Read compatibility | Blue và Green đọc được record do phiên bản còn lại tạo |
| Write compatibility | Dữ liệu Green ghi vẫn nằm trong miền giá trị Blue xử lý đúng |
| Semantics | Trạng thái, đơn vị, enum và quy tắc nghiệp vụ giữ ý nghĩa tương thích |
| Migration | Expand/backfill/contract tách giai đoạn; có thời gian và lock estimate |
| Concurrency | Hai phiên bản overlap không làm mất cập nhật hoặc ghi trùng |
| Events/queue | Producer và mọi consumer tương thích schema; ack/retry/idempotency rõ |
| Worker/scheduler | Không chạy job độc quyền ở cả hai môi trường nếu thiếu fencing |
| Cache/session | Key, serialization và session được chia sẻ/phiên bản hóa phù hợp |
| External side effects | Payment, email, webhook và API bên ngoài không bị phát lại sai |
| Security/keys | Blue còn quyền và key để đọc dữ liệu mới |
| Recovery | RTO/RPO, forward-fix, transform, backup/PITR và điều kiện mở lại ghi đã thử |

## 13. Checklist rollback Blue-Green

Trước khi chuyển traffic về Blue:

- Xác định lỗi là lỗi ứng dụng, cấu hình, dependency hay dữ liệu.
- Xác nhận Blue có thể đọc trạng thái database hiện tại.
- Kiểm tra event, queue, cache, session và side effect phát sinh từ Green.
- Quyết định có cần write freeze hoặc giới hạn chức năng không.
- Xác nhận Blue image/config/secret còn tồn tại và được phép sử dụng.
- Kiểm tra capacity, readiness và dependency của Blue.
- Xác định người quyết định rollback và tiêu chí hoàn tất.

Sau khi chuyển:

- Xác minh router, EndpointSlice/target group và kết nối mới đi về Blue.
- Drain Green; ngừng worker/scheduler để không chạy trùng.
- Chạy smoke test và giao dịch nghiệp vụ an toàn.
- Đối chiếu dữ liệu, queue lag, lỗi schema và duplicate.
- Chỉ mở lại thao tác ghi khi dữ liệu được xác nhận tương thích.
- Ghi nhận RTO, giao dịch ảnh hưởng, quyết định dữ liệu và release ID.

## Ghi nhớ

Blue-Green giúp chuyển traffic nhanh giữa hai môi trường, nhưng rollback chỉ an toàn khi môi trường cũ hiểu được **toàn bộ trạng thái dữ liệu mà môi trường mới đã tạo ra**. Hãy kiểm tra read compatibility, write compatibility, semantics, event, worker, cache và side effect trước cutover.

Giữ migration theo hướng expand-contract: thêm cấu trúc tương thích, migrate/backfill và đối chiếu dữ liệu, duy trì cấu trúc cũ trong rollback window, rồi mới contract sau khi quyết định không quay lại. Nếu Green đã ghi dữ liệu Blue không hiểu, traffic switch không đủ; cần write freeze, transform có kiểm chứng, forward-fix hoặc phục hồi dữ liệu theo RPO/RTO đã thống nhất.
