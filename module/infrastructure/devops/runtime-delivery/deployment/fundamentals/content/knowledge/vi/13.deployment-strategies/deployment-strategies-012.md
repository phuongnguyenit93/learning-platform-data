# So sánh các chiến lược khi ứng dụng có trạng thái hoặc dữ liệu dùng chung

Khi ứng dụng giữ trạng thái trong bộ nhớ, ghi dữ liệu vào database, xử lý message hoặc dùng chung storage với các thành phần khác, triển khai phiên bản mới phức tạp hơn việc thay một nhóm container stateless. Trong thời gian rollout, phiên bản cũ và mới có thể cùng chạy, cùng đọc/ghi dữ liệu hoặc cùng xử lý một công việc. Nếu chúng không tương thích, hệ thống có thể mất dữ liệu, ghi đè kết quả, xử lý message trùng hoặc không thể quay lại phiên bản trước.

Vì vậy, chiến lược triển khai phải được chọn dựa trên **cách trạng thái được lưu và chia sẻ**, **khả năng tương thích giữa các phiên bản**, **phạm vi tác động khi chuyển traffic** và **khả năng phục hồi dữ liệu**. Không có chiến lược rollout nào tự bảo đảm an toàn nếu schema, message format, session hoặc tác vụ nền không tương thích.

## 1. Xác định trạng thái nằm ở đâu

Trước khi chọn chiến lược, cần phân biệt các loại trạng thái mà ứng dụng sử dụng:

| Loại trạng thái | Ví dụ | Rủi ro khi thay phiên bản |
|---|---|---|
| Trạng thái trong bộ nhớ instance | Giỏ hàng tạm, session local, cache trong RAM, bộ đếm | Mất khi instance bị thay; không tự chuyển sang instance mới |
| Trạng thái bền vững dùng chung | Database, object storage, file trên shared volume | Phiên bản cũ và mới có thể đọc/ghi cùng dữ liệu theo quy tắc khác nhau |
| Trạng thái truyền qua message | Queue, event log, message đang xử lý, dead-letter queue | Producer mới có thể phát message consumer cũ không hiểu; retry có thể tạo xử lý trùng |
| Trạng thái điều phối | Leader lease, lock, scheduler state, checkpoint | Hai phiên bản có thể cùng nhận vai trò hoặc bỏ lỡ công việc khi chuyển giao |
| Trạng thái phía client | Cookie, token, local storage, kết nối WebSocket | Client có thể tiếp tục gửi dữ liệu theo giao thức hoặc schema cũ |
| Trạng thái cache phân tán | Redis, distributed cache, search index | Key, serialization format hoặc quy tắc invalidation thay đổi giữa các phiên bản |

Ứng dụng được gọi là stateless ở lớp xử lý request khi instance không cần giữ trạng thái phiên duy nhất trong bộ nhớ để xử lý request tiếp theo. Điều đó không có nghĩa toàn hệ thống không có trạng thái: database, queue và cache vẫn có thể là stateful dependencies cần được quản lý khi triển khai.

## 2. Vì sao phiên bản cũ và mới cần tương thích trong giai đoạn chuyển tiếp?

Trong rolling update, canary hoặc blue-green dùng chung database, có thể tồn tại hai phiên bản ứng dụng cùng lúc. Một phiên bản có thể ghi dữ liệu theo schema mới trong khi phiên bản kia chỉ hiểu schema cũ.

Ví dụ, phiên bản `2.4` đọc cột `full_name`; phiên bản `2.5` chuyển sang `first_name` và `last_name`. Nếu migration xóa `full_name` ngay khi bắt đầu rollout, các replica `2.4` còn chạy sẽ lỗi. Nếu `2.5` chỉ ghi hai cột mới, rollback về `2.4` có thể khiến ứng dụng cũ đọc dữ liệu rỗng hoặc sai.

Trước rollout, hãy lập ma trận tương thích:

| Producer/Writer | Consumer/Reader | Câu hỏi cần xác minh |
|---|---|---|
| Ứng dụng cũ | Schema hiện tại | Hoạt động hiện tại có được giữ nguyên không? |
| Ứng dụng mới | Schema hiện tại | Phiên bản mới có chạy trước khi migration hoàn tất không? |
| Ứng dụng cũ | Schema đã mở rộng | Cột mới hoặc index mới có ảnh hưởng code cũ không? |
| Ứng dụng mới | Schema mở rộng | Code mới có thể đọc/ghi đúng cả cấu trúc cũ và mới không? |
| Consumer cũ | Message mới | Consumer cũ có bỏ qua field mới hoặc xử lý format mới không? |
| Consumer mới | Message cũ | Consumer mới có tiếp tục hiểu message đang nằm trong queue không? |

Một rollout chỉ an toàn khi mọi tổ hợp phiên bản có thể cùng tồn tại trong giai đoạn chuyển tiếp đều được hỗ trợ, hoặc hệ thống đã có cách cô lập để chúng không cùng xử lý dữ liệu.

## 3. So sánh các chiến lược triển khai

Các chiến lược phổ biến có phạm vi phối hợp và rủi ro khác nhau khi ứng dụng có state:

| Chiến lược | Cách thay thế | Ưu điểm với hệ thống có state | Rủi ro và điều kiện cần |
|---|---|---|---|
| Recreate | Dừng phiên bản cũ rồi tạo phiên bản mới | Tránh hai phiên bản cùng ghi trong thời gian chuyển đổi; dễ hiểu với workload độc quyền | Có downtime; cần dừng công việc an toàn, lưu state bền vững và có kế hoạch khôi phục |
| Rolling update | Thay instance từng đợt | Giữ capacity phục vụ; giảm lượng instance phải thay cùng lúc | Cũ/mới chạy đồng thời; schema, message và session phải tương thích |
| Blue-green | Dựng môi trường mới song song rồi chuyển traffic | Có thể xác minh môi trường mới trước cutover; giữ môi trường cũ làm đường quay lại | Hai môi trường có thể cùng chạm vào dữ liệu dùng chung; cần tránh ghi kép và kiểm soát side effect |
| Canary | Chuyển một phần traffic hoặc workload sang phiên bản mới | Giới hạn phạm vi lỗi và quan sát hành vi dưới tải thật | Cả hai phiên bản cùng tồn tại; cần phân nhóm traffic, dữ liệu tương thích và đo metric đủ tin cậy |
| Shadow traffic | Sao chép request tới phiên bản mới nhưng không để kết quả tác động production | Kiểm tra code mới với request gần thực tế trước khi nhận traffic | Phải chặn write/side effect hoặc dùng dữ liệu cô lập; request có thể chứa thông tin nhạy cảm |
| Phased migration | Chuyển schema/dữ liệu theo từng bước hoặc batch | Kiểm soát được thay đổi dữ liệu lớn và có checkpoint | Tăng thời gian chuyển tiếp; cần quản lý dual-read/write, đối soát và trạng thái giữa các phase |

Recreate có thể phù hợp với worker hoặc service có state trong bộ nhớ nhưng có thể dừng và khởi động lại an toàn. Rolling thường phù hợp khi các phiên bản tương thích và instance có thể thay từng phần. Blue-green hữu ích khi cần xác minh môi trường mới độc lập, nhưng không tự tạo ra database riêng hay bảo đảm rollback dữ liệu. Canary giới hạn phạm vi traffic, nhưng nếu phiên bản mới ghi dữ liệu không tương thích thì chỉ một tỷ lệ nhỏ traffic cũng có thể làm trạng thái chung thay đổi theo cách không thể đảo ngược.

## 4. Recreate: dừng hẳn rồi khởi động phiên bản mới

Recreate dừng các instance cũ trước khi khởi chạy instance mới. Trong khoảng chuyển tiếp, dịch vụ có thể không có instance phục vụ request. Cách này tránh hai phiên bản ứng dụng cùng chạy và cùng ghi dữ liệu, nhưng cần xử lý downtime và trạng thái đang thực hiện.

Recreate có thể phù hợp khi:

- Workload có một instance duy nhất hoặc có leader độc quyền.
- Phiên bản cũ và mới không thể cùng đọc/ghi dữ liệu.
- Công việc đang chạy có thể hoàn tất hoặc checkpoint trước khi dừng.
- Có cửa sổ bảo trì được chấp nhận và client có retry phù hợp.
- Startup của phiên bản mới có thể được xác minh trước khi mở traffic.

Quy trình nên dừng nhận công việc mới, drain request/message, lưu checkpoint, xác nhận state đã bền vững, dừng phiên bản cũ rồi mới khởi chạy phiên bản mới. Nếu phiên bản mới không khởi động được, cần biết cách khởi động lại phiên bản cũ và liệu schema/dữ liệu có còn tương thích.

Recreate không làm thay đổi dữ liệu tự động. Nếu migration phá hủy được chạy trước khi phiên bản mới khởi động, việc khởi động lại phiên bản cũ có thể vẫn thất bại. Vì thế, cần tách migration phá hủy khỏi bước thay process hoặc có phương án restore/roll-forward đã kiểm chứng.

## 5. Rolling update: thay từng nhóm instance

Rolling update tạo instance mới theo từng đợt, chờ readiness rồi mới giảm instance cũ. Chiến lược này giữ một phần capacity trong suốt rollout và phù hợp với service có nhiều replica.

Với hệ thống có state, cần chú ý:

- **Schema compatibility:** phiên bản cũ và mới có thể cùng hoạt động trong khi rollout.
- **Session:** session local phải được chuyển sang store dùng chung hoặc client phải chấp nhận reconnect/đăng nhập lại.
- **Message processing:** consumer cũ và mới phải hiểu message trong queue; cần tránh hai worker cùng xử lý một công việc ngoài ý muốn.
- **Cache format:** thay đổi serialization hoặc cache key cần có giai đoạn tương thích và invalidation rõ ràng.
- **Capacity:** instance mới và cũ chạy đồng thời có thể làm tăng kết nối database, memory, CPU và số consumer.
- **Shutdown:** instance cũ phải drain request và checkpoint công việc trước khi kết thúc.

Ví dụ Deployment trong Kubernetes có thể dùng `maxSurge` để tạo thêm Pod mới và `maxUnavailable` để giới hạn số Pod cũ được thay cùng lúc. Những tham số này kiểm soát capacity của Pod, không giải quyết tự động tính tương thích schema hoặc quyền ghi dữ liệu.

Rolling phù hợp khi ứng dụng được thiết kế để nhiều phiên bản cùng tồn tại trong một khoảng thời gian. Nếu điều đó không đúng, cần chọn Recreate hoặc chuẩn bị một giai đoạn chuyển đổi tương thích trước rollout.

## 6. Blue-green: môi trường song song nhưng state có thể vẫn dùng chung

Blue-green tạo môi trường green mới trong khi blue tiếp tục phục vụ. Sau khi green được xác minh, traffic được chuyển sang green; blue được giữ trong rollback window.

Với ứng dụng có state, cần xác định môi trường nào được phép ghi vào từng nguồn dữ liệu:

- Nếu blue và green cùng ghi vào một database, schema phải tương thích với cả hai phiên bản.
- Nếu mỗi môi trường có database riêng, cần chiến lược đồng bộ, replication, cutover dữ liệu và xác định nguồn dữ liệu chính.
- Nếu cả hai cùng tiêu thụ queue, cần tránh xử lý trùng message hoặc phát sinh side effect từ môi trường chưa được chọn.
- Nếu session nằm trong memory của blue, chuyển traffic sang green có thể làm mất session hoặc buộc client đăng nhập lại.
- Nếu cache dùng chung, format và quy tắc invalidation phải tương thích trong rollback window.

Một phương án an toàn là cho green chạy ở chế độ read-only hoặc không nhận side effect trong bước validation. Khi green đạt gate, chuyển quyền ghi/consumer theo một trình tự rõ ràng rồi mới chuyển traffic. Việc giữ blue không có nghĩa blue vẫn được phép tiếp tục ghi dữ liệu sau cutover.

Rollback về blue chỉ an toàn nếu blue đọc được dữ liệu đã được green tạo ra và không có migration phá vỡ tương thích. Nếu không, cần roll-forward hoặc phục hồi dữ liệu theo quy trình riêng.

## 7. Canary: giới hạn traffic nhưng vẫn bảo vệ dữ liệu chung

Canary chuyển một phần request, tenant hoặc nhóm người dùng sang phiên bản mới. Nhóm vận hành so sánh error rate, latency và kết quả nghiệp vụ giữa canary với baseline trước khi tăng tỷ lệ.

Canary giúp giới hạn số người dùng chịu ảnh hưởng, nhưng không nhất thiết giới hạn phạm vi thay đổi dữ liệu. Một request trong nhóm canary có thể cập nhật một bản ghi dùng chung mà phiên bản cũ sẽ đọc sau đó. Vì vậy:

- Dùng schema và message format tương thích với phiên bản cũ.
- Xác định canary có được phép ghi hay chỉ đọc trong giai đoạn đầu.
- Nếu có side effect, dùng idempotency và audit để nhận diện thao tác đã thực hiện.
- Không gửi request canary tới cùng một nghiệp vụ hai lần nếu không có cơ chế chống trùng.
- So sánh metric theo phiên bản để không che lấp lỗi canary trong số liệu tổng thể.
- Xác định tiêu chí dừng và cách đưa traffic về phiên bản cũ trước khi bắt đầu.

Canary có thể được kết hợp với feature flag hoặc phân nhóm tenant. Tuy nhiên, nếu tenant dùng chung dữ liệu hoặc có tương tác chéo, ranh giới traffic không đồng nghĩa với ranh giới dữ liệu. Phải đánh giá quan hệ dữ liệu trước khi xem nhóm canary là độc lập.

## 8. Shadow traffic: kiểm tra phiên bản mới mà không tạo side effect

Shadow traffic sao chép request production sang phiên bản mới để so sánh phản hồi hoặc đo hiệu năng, trong khi phản hồi của phiên bản mới không được trả về người dùng. Cách này có thể giúp phát hiện lỗi tương thích trước cutover.

Với hệ thống stateful, shadow request phải được kiểm soát chặt:

- Phiên bản shadow nên chạy read-only hoặc dùng database/cache cô lập.
- Chặn gửi email, thanh toán, webhook, message, job hoặc bất kỳ side effect nào.
- Nếu cần so sánh write path, dùng bản sao dữ liệu hoặc môi trường mô phỏng, không ghi song song vào production.
- Loại bỏ hoặc mask dữ liệu nhạy cảm theo chính sách trước khi nhân bản request.
- Giữ correlation ID để so sánh kết quả mà không làm lộ payload.
- Đo chênh lệch phản hồi, query, latency và lỗi; không để shadow traffic làm tăng tải dependency quá mức.

Nếu chỉ nhân bản HTTP request mà không vô hiệu hóa write, shadow deployment có thể tạo đơn hàng, thanh toán hoặc gửi thông báo hai lần. Do đó, cần thiết kế chế độ shadow trong ứng dụng và kiểm tra side effect ở cả thư viện, consumer và dependency.

## 9. Thay đổi database theo mô hình expand-and-contract

Khi schema thay đổi, nên tách việc mở rộng cấu trúc khỏi việc xóa cấu trúc cũ. Mô hình expand-and-contract giúp phiên bản cũ và mới cùng hoạt động trong giai đoạn chuyển tiếp.

Một trình tự điển hình:

1. **Expand:** thêm cột, bảng hoặc index mới theo cách không làm code cũ lỗi.
2. **Deploy compatibility code:** phiên bản ứng dụng mới hiểu cấu trúc cũ và mới; nếu cần, ghi cả hai dạng trong giai đoạn chuyển tiếp.
3. **Backfill:** chuyển dữ liệu cũ theo batch có checkpoint, giới hạn tải và khả năng chạy lại.
4. **Validate:** so sánh số lượng, tổng hợp, khóa ngoại và invariant nghiệp vụ.
5. **Switch reads/writes:** chuyển dần sang cấu trúc mới, theo dõi lỗi và hiệu năng.
6. **Observe rollback window:** xác nhận không còn consumer cũ và phiên bản mới hoạt động ổn định.
7. **Contract:** xóa cột, bảng hoặc index cũ trong một thay đổi riêng sau khi không còn phụ thuộc.

```mermaid
flowchart TD
    A[Schema cu] --> B[Expand: them schema moi]
    B --> C[Deploy code tuong thich cu va moi]
    C --> D[Backfill theo batch]
    D --> E[Validate va doi chieu]
    E --> F[Chuyen doc/ghi sang schema moi]
    F --> G[Het rollback window va xac nhan consumer]
    G --> H[Contract: xoa schema cu]
```

Dual-write cần được dùng thận trọng. Nếu ghi hai nơi mà không có transaction hoặc cơ chế đối soát, một lần ghi có thể thành công ở nơi này nhưng thất bại ở nơi kia. Có thể cần transactional outbox, CDC, retry có idempotency hoặc một nguồn dữ liệu chuẩn để giảm sai lệch.

Không phải mọi thay đổi đều cần dual-write. Nếu schema mới có thể được suy ra từ dữ liệu cũ hoặc ứng dụng có thể đọc cả hai dạng trong một khoảng, hãy chọn cách đơn giản nhất vẫn bảo đảm tương thích và khả năng phục hồi.

## 10. Message, event và consumer tương thích phiên bản

Trong hệ thống bất đồng bộ, producer và consumer có thể được triển khai ở thời điểm khác nhau. Message đã nằm trong queue có thể được tạo bởi phiên bản cũ nhưng chỉ được xử lý sau khi consumer mới được triển khai, hoặc ngược lại.

Các nguyên tắc:

- Ưu tiên schema evolution tương thích: thêm field optional có default hợp lý, không đổi ý nghĩa field hiện có và không tái sử dụng field cũ cho mục đích khác.
- Consumer nên bỏ qua field chưa biết nếu định dạng và hợp đồng cho phép.
- Producer chỉ ngừng phát format cũ sau khi consumer cũ đã được loại bỏ và backlog cũ đã được xử lý.
- Lưu schema version hoặc event type version khi cần phân biệt format.
- Dùng idempotency key và deduplication cho message có side effect.
- Kiểm tra dead-letter queue và khả năng replay trước khi chuyển consumer.

Nếu cần thay đổi phá vỡ tương thích, có thể phát song song event version mới trong giai đoạn chuyển tiếp, dùng adapter hoặc tạo topic/queue mới rồi chuyển consumer theo từng bước. Cần tránh để hai consumer cùng xử lý một event nghiệp vụ nếu không có cơ chế phân quyền hoặc idempotency.

## 11. Session, cache và trạng thái trong bộ nhớ

Một ứng dụng có thể giữ session, giỏ hàng tạm, workflow hoặc cache trong RAM của từng instance. Khi triển khai thay thế instance, trạng thái này sẽ mất trừ khi được lưu hoặc chuyển giao.

Các lựa chọn thiết kế:

- **Externalize state:** lưu session/workflow trong database hoặc distributed cache dùng chung.
- **Stateless token:** dùng token có chữ ký để client mang trạng thái cần thiết, với thời hạn và cơ chế thu hồi phù hợp.
- **Sticky session:** giữ client ở cùng instance trong một khoảng thời gian; cần hiểu rằng instance vẫn có thể bị thay thế và sticky routing không bảo vệ dữ liệu khỏi mất mát.
- **Graceful drain:** ngừng nhận session mới, cho session hiện tại hoàn tất hoặc yêu cầu client reconnect.
- **Versioned serialization:** nếu state được serialize vào cache/store, bảo đảm phiên bản cũ và mới có thể đọc trong giai đoạn chuyển tiếp.
- **Cache namespace:** dùng key/version namespace mới khi format thay đổi, sau đó chuyển và dọn cache cũ có kiểm soát.

Sticky session chỉ giảm việc chuyển request giữa các instance; nó không thay thế lưu trữ bền vững. Nếu phiên bản mới thay đổi cấu trúc session, cần hỗ trợ đọc cả format cũ và mới hoặc chủ động hết hạn session theo kế hoạch đã thông báo.

## 12. StatefulSet, volume và workload có định danh ổn định

Một số workload cần danh tính ổn định, thứ tự khởi động hoặc volume riêng, ví dụ database node, broker hoặc hệ thống lưu trữ phân tán. Kubernetes StatefulSet cung cấp định danh Pod ổn định và thường gắn với PersistentVolumeClaim riêng cho từng replica, nhưng không tự bảo đảm ứng dụng có thể nâng cấp an toàn.

Trước khi rollout stateful workload, cần:

- Xác định thứ tự nâng cấp và điều kiện quorum/replication của ứng dụng.
- Kiểm tra phiên bản giao thức giữa các node cũ và mới có tương thích không.
- Xác minh backup, snapshot và khả năng restore volume.
- Xác định volume có thể attach lại ở node khác hay bị giới hạn topology.
- Kiểm tra partition, leader election, replication lag và trạng thái cluster trước mỗi bước.
- Không thay nhiều node cùng lúc nếu làm mất quorum hoặc giảm redundancy dưới ngưỡng.
- Chuẩn bị cách dừng rollout và khôi phục node nếu upgrade thất bại.

Với database cluster, thứ tự nâng cấp có thể phụ thuộc vai trò primary/replica và khả năng replication giữa phiên bản. Hãy theo quy trình nâng cấp được hỗ trợ bởi hệ quản trị hoặc nhà cung cấp; không áp dụng rolling update chung chung cho stateful cluster mà chưa xác minh compatibility matrix.

## 13. Chọn chiến lược theo đặc tính hệ thống

Có thể dùng các câu hỏi sau để chọn chiến lược:

1. **Có thể chạy đồng thời hai phiên bản không?** Nếu không, cân nhắc Recreate hoặc một bước chuyển đổi có downtime được kiểm soát.
2. **State có nằm trong memory instance không?** Nếu có, externalize state, drain hoặc chấp nhận session reset có thông báo.
3. **Hai phiên bản có đọc/ghi cùng schema không?** Nếu chưa, cần expand-and-contract hoặc migration theo phase trước rollout.
4. **Có message backlog hoặc producer/consumer độc lập không?** Nếu có, kiểm tra schema evolution và thứ tự nâng cấp.
5. **Có thể giới hạn phạm vi traffic không?** Nếu có, Canary giúp phát hiện lỗi với phạm vi nhỏ; nếu không, dùng cutover có gate rõ.
6. **Có thể dựng môi trường độc lập không?** Nếu có, Blue-green giúp kiểm tra trước cutover; nhưng cần quản lý dữ liệu dùng chung.
7. **Có side effect không thể thu hồi không?** Nếu có, Shadow phải chặn side effect; Canary cần giới hạn và idempotency.
8. **Có cần thứ tự hoặc quorum không?** Nếu có, dùng rollout theo từng node/role theo hướng dẫn của hệ thống stateful.
9. **Rollback có an toàn với dữ liệu đã ghi không?** Nếu không, chuẩn bị roll-forward, restore hoặc compensation thay vì chỉ giữ image cũ.

## 14. Ma trận lựa chọn minh họa

| Đặc tính hệ thống | Chiến lược thường phù hợp | Điều kiện cần có |
|---|---|---|
| API stateless, nhiều replica, schema tương thích | Rolling hoặc Canary | Readiness tốt, đủ capacity, metric theo phiên bản |
| Service có session local | Recreate có drain, hoặc Rolling sau khi externalize session | Lưu session dùng chung hoặc chấp nhận reconnect có kiểm soát |
| Ứng dụng stateful dùng chung database | Rolling/Canary sau expand-and-contract; Blue-green nếu dữ liệu tương thích | Compatibility matrix, migration phase, kiểm soát write |
| Worker xử lý queue | Rolling hoặc Recreate theo consumer group | Drain, ACK/NACK đúng, idempotency và schema message tương thích |
| Database/broker cluster | Stateful upgrade theo từng node/role | Quorum, replication, backup/restore và quy trình nâng cấp được hỗ trợ |
| Thay đổi lớn cần kiểm tra với request thật | Shadow trước, sau đó Canary hoặc Blue-green | Chặn write/side effect trong shadow và bảo vệ dữ liệu nhạy cảm |
| Thay đổi không tương thích, có downtime được chấp nhận | Recreate hoặc migration theo maintenance window | Backup/restore, dừng writer và kế hoạch phục hồi đã thử |

Đây là hướng dẫn lựa chọn ban đầu. Kiến trúc thực tế có thể kết hợp nhiều chiến lược: shadow để kiểm tra, expand schema, canary một nhóm request, rolling phần còn lại rồi contract schema sau rollback window.

## 15. Ví dụ: nâng cấp nền tảng đặt hàng có database và queue

Giả sử hệ thống có `orders-api`, `order-worker`, PostgreSQL và queue. Phiên bản mới bổ sung trường `delivery_window` cho đơn hàng và thêm field vào event `OrderCreated`.

Một kế hoạch theo phase có thể là:

1. **Chuẩn bị schema:** thêm cột nullable `delivery_window`, chưa xóa field cũ.
2. **Chuẩn bị consumer:** triển khai worker có thể đọc cả event cũ và event mới; field mới được xử lý khi có mặt.
3. **Deploy API tương thích:** API mới vẫn ghi các trường mà worker cũ cần, đồng thời ghi field mới theo quy tắc tương thích.
4. **Canary API:** chuyển một nhóm traffic nhỏ, theo dõi lỗi tạo đơn, latency và dữ liệu được ghi.
5. **Deploy worker:** rollout consumer mới, xác minh backlog và dead-letter queue.
6. **Backfill nếu cần:** cập nhật đơn cũ theo batch, có checkpoint và đối soát.
7. **Tăng traffic:** mở rộng API mới khi các invariant và metric đạt.
8. **Kết thúc chuyển đổi:** ngừng phát event cũ sau khi không còn consumer cũ và backlog đã xử lý.
9. **Contract:** chỉ xóa field/schema cũ sau khi rollback window kết thúc và mọi consumer đã chuyển.

Nếu canary phát hiện lỗi, traffic có thể quay về API cũ vì schema vẫn giữ field cũ và event mới vẫn tương thích với consumer cũ. Nếu migration đã xóa field cũ hoặc event mới đã phá vỡ consumer cũ, rollback có thể không còn an toàn; vì vậy bước contract được tách riêng và thực hiện sau.

## 16. Những sai lầm thường gặp

- **Cho rằng Blue-green luôn rollback được:** hai môi trường có thể cùng ghi database và green có thể tạo dữ liệu blue không hiểu.
- **Cho rằng Canary chỉ giới hạn dữ liệu bị ảnh hưởng:** một request canary vẫn có thể thay đổi dữ liệu dùng chung hoặc phát side effect toàn hệ thống.
- **Chạy rolling khi schema không tương thích:** phiên bản cũ và mới cùng chạy có thể đọc/ghi sai dữ liệu.
- **Shadow traffic nhưng không chặn write:** request nhân bản có thể tạo giao dịch hoặc message trùng.
- **Dual-write không có đối soát:** hai lần ghi có thể lệch nhau khi một phía thất bại.
- **Chỉ rollback image:** bỏ qua migration, message đã phát, cache format và side effect bên ngoài.
- **Dựa vào sticky session để bảo vệ state:** instance bị thay thế vẫn làm mất session trong memory.
- **Nâng cấp nhiều node stateful cùng lúc:** có thể làm mất quorum hoặc replication redundancy.
- **Xóa schema cũ ngay khi code mới chạy:** consumer hoặc phiên bản cũ còn tồn tại có thể bị lỗi.
- **Không kiểm tra message backlog:** event cũ có thể được xử lý sau khi consumer đã đổi phiên bản.

## 17. Checklist trước khi chọn chiến lược triển khai

- [ ] Đã lập danh sách trạng thái trong memory, database, cache, queue, volume và client.
- [ ] Đã xác định writer, reader, producer, consumer và owner của từng nguồn state.
- [ ] Đã kiểm tra khả năng tương thích giữa phiên bản cũ/mới với schema và message format.
- [ ] Đã xác định có thể chạy đồng thời hai phiên bản hay cần Recreate/maintenance window.
- [ ] Đã chọn phạm vi rollout và cách giới hạn traffic phù hợp.
- [ ] Đã kiểm soát side effect, idempotency, duplicate message và job overlap.
- [ ] Đã chuẩn bị session migration, cache strategy và connection draining.
- [ ] Đã xác minh backup/restore, checkpoint và phương án phục hồi dữ liệu.
- [ ] Đã xác định điều kiện dừng, rollback, roll-forward hoặc compensation.
- [ ] Đã chuẩn bị metric kỹ thuật và nghiệp vụ theo dõi từng phiên bản.
- [ ] Đã xác định thứ tự rollout giữa API, worker, schema và stateful dependencies.
- [ ] Đã tách bước contract hoặc xóa dữ liệu cũ khỏi giai đoạn cần giữ khả năng rollback.

Với hệ thống có trạng thái hoặc dữ liệu dùng chung, lựa chọn chiến lược triển khai phải bắt đầu từ vòng đời của dữ liệu và các consumer, sau đó mới quyết định cách thay instance hoặc chuyển traffic. Rolling, blue-green, canary, recreate và shadow đều có thể hữu ích nếu các điều kiện tương thích, side effect và phục hồi được thiết kế rõ. Khi trạng thái đã được chuyển đổi an toàn và mọi consumer đã rời cấu trúc cũ, nhóm mới nên hoàn tất contract và dọn tài nguyên chuyển tiếp.
