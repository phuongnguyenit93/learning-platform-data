# Tiêu chí lựa chọn theo gián đoạn, rủi ro, sức chứa và khả năng phục hồi

Không có một chiến lược triển khai phù hợp cho mọi ứng dụng. Một dịch vụ nội bộ có thể chấp nhận dừng vài phút trong cửa sổ bảo trì, trong khi API thanh toán cần duy trì khả năng phục vụ liên tục. Một phiên bản web stateless có thể thay thế nhanh, nhưng một hệ thống xử lý giao dịch hoặc worker có trạng thái cần tính đến kết nối đang mở, message chưa xác nhận và thay đổi dữ liệu.

Lựa chọn chiến lược triển khai cần dựa trên mục tiêu dịch vụ, mức gián đoạn chấp nhận được, phạm vi ảnh hưởng nếu lỗi, sức chứa hạ tầng, khả năng tương thích giữa các phiên bản và thời gian phục hồi. Chiến lược tốt phải chỉ rõ cách đưa phiên bản mới vào hoạt động, cách kiểm tra trước khi mở rộng, điều kiện dừng và phương án quay lại trạng thái an toàn.

## 1. Chiến lược triển khai quyết định điều gì?

Chiến lược triển khai (deployment strategy) mô tả cách thay thế hoặc đưa phiên bản mới vào môi trường đích. Nó xác định:

- Phiên bản cũ và mới có chạy đồng thời hay không.
- Lưu lượng được chuyển sang phiên bản mới theo cách nào và vào thời điểm nào.
- Cần bao nhiêu tài nguyên bổ sung trong quá trình chuyển đổi.
- Người dùng có thể gặp gián đoạn hoặc thấy hành vi khác nhau trong bao lâu.
- Điều kiện nào cho phép mở rộng rollout hoặc yêu cầu dừng.
- Cách phục hồi khi phiên bản mới không đạt tiêu chí.
- Dữ liệu, session, queue và các phụ thuộc được xử lý ra sao trong giai đoạn chuyển tiếp.

Cần phân biệt **deploy** với **release**. Deploy đưa artifact và cấu hình vào môi trường. Release làm cho tính năng hoặc phiên bản được cung cấp đến một nhóm người dùng. Hai việc có thể diễn ra cùng lúc, nhưng cũng có thể tách biệt bằng feature flag hoặc traffic routing.

Một lần triển khai có thể hoàn tất về mặt kỹ thuật nhưng vẫn chưa nên mở rộng cho người dùng. Chẳng hạn, instance mới đã chạy và đạt readiness, nhưng smoke test hoặc guardrail nghiệp vụ chưa đạt. Chiến lược triển khai phải dành chỗ cho việc kiểm tra và quyết định trước khi chuyển sang bước tiếp theo.

## 2. Các yếu tố cần đánh giá trước khi chọn

### Mức gián đoạn chấp nhận được

Xác định ứng dụng có thể ngừng phục vụ trong bao lâu và gián đoạn ảnh hưởng đến chức năng nào. Một số dịch vụ có thể chấp nhận maintenance window; dịch vụ khác cần giữ request liên tục, hoặc ít nhất duy trì khả năng đọc trong khi tạm ngừng ghi.

Cần phân biệt:

- **Downtime toàn phần:** người dùng không thể sử dụng dịch vụ.
- **Suy giảm một phần:** một số chức năng hoặc phân khúc không khả dụng.
- **Gián đoạn kết nối:** request đang mở hoặc session bị ngắt dù dịch vụ mới đã hoạt động.
- **Gián đoạn dữ liệu:** dịch vụ vẫn trả lời nhưng một số thao tác ghi hoặc đọc chưa thể thực hiện an toàn.

Mục tiêu availability và SLO của dịch vụ là căn cứ để đặt giới hạn. Không nên chọn chiến lược chỉ dựa trên việc pipeline có thể chạy nhanh hay không.

### Rủi ro và phạm vi ảnh hưởng

Đánh giá điều gì xảy ra nếu phiên bản mới lỗi: chỉ một instance, một nhóm người dùng, một khu vực hay toàn bộ dịch vụ? Có thể giới hạn tác động bằng canary, phân vùng traffic hoặc feature flag không?

Các thay đổi ảnh hưởng đến xác thực, thanh toán, quyền truy cập, schema dữ liệu hoặc message contract thường có mức rủi ro cao hơn thay đổi nội dung tĩnh. Cần xem cả xác suất lỗi và mức độ khó phục hồi.

### Sức chứa và chi phí tài nguyên

Một số chiến lược cần chạy phiên bản cũ và mới cùng lúc. Khi đó, cluster phải có đủ CPU, memory, network, connection pool, database capacity và quota để giữ cả hai nhóm instance.

Cần tính đến:

- Số replica tối thiểu phải duy trì trong suốt rollout.
- Số instance bổ sung tối đa khi chạy song song.
- Tài nguyên warm-up, cache và connection pool.
- Tải tăng do smoke test, synthetic traffic hoặc đồng bộ dữ liệu.
- Chi phí tạm thời của môi trường blue-green hoặc canary.
- Khả năng phân bổ instance mới sang node hoặc zone khác khi có sự cố.

Nếu không đủ capacity cho surge, rolling deployment có thể làm thiếu tài nguyên hoặc không tiến triển. Blue-green có thể cần gần gấp đôi capacity của workload trong một khoảng thời gian, tùy cách dùng hạ tầng chung.

### Khả năng phục hồi

Xác định thời gian phát hiện lỗi, thời gian dừng rollout, thời gian chuyển traffic ngược và thời gian để hệ thống đạt readiness trở lại. Cần biết dữ liệu có thể đảo ngược không, phiên bản cũ có đọc được dữ liệu mới không và side effect bên ngoài có thể bù trừ hay không.

Rollback binary thường nhanh hơn phục hồi dữ liệu. Nếu migration không tương thích hoặc phiên bản mới đã tạo giao dịch ngoài hệ thống, chuyển traffic về phiên bản cũ chưa chắc khôi phục được trạng thái nghiệp vụ.

### Trạng thái và tương thích

Ứng dụng stateless thường dễ thay thế hơn ứng dụng giữ session hoặc state trong bộ nhớ. Với workload có trạng thái, cần xem:

- Session người dùng và kết nối dài hạn.
- Message đang xử lý, consumer offset và queue lease.
- Schema database và định dạng dữ liệu.
- Cache, distributed lock, lease và leader ownership.
- API contract giữa service và client.
- Khả năng chạy đồng thời phiên bản cũ và mới.

Nếu hai phiên bản không tương thích, chiến lược chạy song song có thể làm phát sinh lỗi ngay cả khi từng phiên bản chạy tốt riêng lẻ.

## 3. Recreate — dừng cũ rồi tạo mới

Recreate là chiến lược đơn giản: dừng các instance cũ, sau đó triển khai và khởi động instance mới. Trong khoảng giữa hai bước, dịch vụ có thể không có instance phục vụ.

Quy trình cơ bản:

1. Ngừng hoặc drain traffic đến phiên bản cũ.
2. Dừng và giải phóng các instance cũ.
3. Triển khai artifact mới.
4. Khởi động instance mới và chờ readiness.
5. Chạy smoke test, kiểm tra dependency và hành trình chính.
6. Mở traffic trở lại nếu các điều kiện đạt.

**Ưu điểm:**

- Cách thực hiện đơn giản, ít yêu cầu chạy hai phiên bản đồng thời.
- Không cần nhiều capacity bổ sung cho ứng dụng.
- Hữu ích khi phiên bản cũ và mới không thể cùng tồn tại do ràng buộc tài nguyên hoặc trạng thái.
- Phù hợp với ứng dụng nội bộ, batch hoặc dịch vụ có maintenance window được chấp nhận.

**Hạn chế:**

- Có downtime trong lúc thay thế và khởi động.
- Nếu phiên bản mới không khởi động được, thời gian gián đoạn kéo dài.
- Cần chuẩn bị rollback và kiểm tra dữ liệu trước khi dừng phiên bản cũ.
- Không phù hợp với dịch vụ có yêu cầu availability cao nếu không có cơ chế dự phòng khác.

Recreate có thể là lựa chọn hợp lý khi downtime được chấp nhận, quy trình đơn giản có giá trị hơn việc duy trì traffic liên tục và dữ liệu có thể được bảo vệ trong maintenance window.

## 4. Rolling deployment — thay thế từng nhóm instance

Rolling deployment thay instance cũ theo từng đợt, trong khi các instance còn lại tiếp tục phục vụ. Thay vì dừng toàn bộ ứng dụng, bộ điều phối tạo hoặc cập nhật một nhóm instance mới, chờ readiness rồi tiếp tục thay nhóm kế tiếp.

Quy trình tổng quát:

~~~mermaid
flowchart TD
    A["Bắt đầu rollout"] --> B["Tạo hoặc cập nhật một nhóm instance"]
    B --> C["Chờ readiness và smoke test"]
    C --> D{"Nhóm mới đạt tiêu chí?"}
    D -- "Không" --> E["Dừng rollout và phục hồi"]
    D -- "Có" --> F["Rút một nhóm instance cũ"]
    F --> G{"Còn instance cũ?"}
    G -- "Có" --> B
    G -- "Không" --> H["Xác minh toàn bộ phiên bản mới"]
~~~

Các tham số thường gặp:

- **Max surge:** số instance bổ sung tối đa trong lúc rollout.
- **Max unavailable:** số instance tối đa có thể tạm thời không phục vụ.
- **Readiness gate:** điều kiện để instance mới được nhận traffic.
- **Drain timeout:** thời gian cho request hoặc job đang chạy hoàn tất.
- **Progress deadline:** giới hạn thời gian để rollout đạt tiến triển.

**Ưu điểm:**

- Có thể duy trì dịch vụ mà không cần tạo môi trường thứ hai hoàn chỉnh.
- Mức sử dụng tài nguyên tăng theo surge được cấu hình.
- Có thể dừng rollout khi một nhóm instance không đạt health hoặc guardrail.
- Phù hợp với ứng dụng stateless và workload có thể chạy đồng thời nhiều phiên bản.

**Hạn chế:**

- Phiên bản cũ và mới cùng chạy, nên cần tương thích API, schema, message và cấu hình.
- Trong một thời gian, người dùng có thể được phục vụ bởi hai phiên bản.
- Rollback có thể phức tạp nếu phiên bản mới đã ghi dữ liệu theo định dạng mới.
- Nếu readiness hoặc drain thiết kế sai, rollout có thể gây lỗi request hoặc thiếu capacity.

Rolling deployment phù hợp khi ứng dụng hỗ trợ version overlap và đội ngũ có kiểm soát tốt readiness, drain, capacity cùng tương thích dữ liệu. Với thay đổi không tương thích, cần tách migration thành các bước tương thích ngược trước khi rolling.

## 5. Blue-green — chuyển traffic giữa hai môi trường

Blue-green duy trì hai môi trường có khả năng chạy ứng dụng: môi trường đang phục vụ (blue) và môi trường chuẩn bị phiên bản mới (green). Đội ngũ triển khai và kiểm tra green trước, sau đó chuyển traffic từ blue sang green qua router, load balancer hoặc cơ chế DNS phù hợp.

Quy trình:

1. Blue tiếp tục phục vụ người dùng.
2. Deploy phiên bản mới lên green.
3. Kiểm tra cấu hình, dependency, readiness, smoke test và dữ liệu.
4. Chuyển traffic sang green theo kế hoạch.
5. Theo dõi guardrail và kết quả nghiệp vụ.
6. Giữ blue trong thời gian rollback được xác định.
7. Chỉ giải phóng blue sau khi hết cửa sổ phục hồi và xác nhận ổn định.

**Ưu điểm:**

- Có thể chuyển traffic nhanh sau khi green đã sẵn sàng.
- Có môi trường cũ còn nguyên để chuyển traffic trở lại.
- Có thể kiểm tra green trước khi người dùng thật truy cập.
- Hữu ích cho thay đổi cần chuyển đổi rõ ràng giữa hai tập instance.

**Hạn chế:**

- Có thể cần gần gấp đôi tài nguyên ứng dụng trong giai đoạn song song.
- Dữ liệu dùng chung khiến rollback không đơn giản như chuyển router.
- Session, cache, queue và side effect bên ngoài có thể không đồng bộ giữa hai môi trường.
- DNS switching có thể chịu ảnh hưởng của cache và TTL; không phải mọi client chuyển ngay.
- Nếu cả hai môi trường dùng chung database, phiên bản cũ và mới phải tương thích với cùng schema.

Blue-green không tự tạo ra database độc lập. Trong nhiều kiến trúc, hai môi trường dùng chung database hoặc dịch vụ ngoài. Khi đó, cần thiết kế migration theo expand-and-contract, kiểm soát writer và xác minh dữ liệu trước khi chuyển traffic.

## 6. Canary — mở phiên bản mới cho một phần nhỏ lưu lượng

Canary release đưa phiên bản mới đến một tỷ lệ nhỏ traffic hoặc một nhóm người dùng trước. Đội ngũ so sánh hành vi của nhóm canary với baseline hoặc nhóm đang chạy phiên bản ổn định. Nếu các guardrail đạt trong cửa sổ quan sát, tỷ lệ traffic được mở rộng dần.

Ví dụ tỷ lệ rollout:

~~~text
0% -> 5% -> 10% -> 25% -> 50% -> 100%
~~~

Các bước không nhất thiết phải theo tỷ lệ cố định. Mức tăng cần dựa trên lượng traffic, độ nhạy của chỉ số và khả năng phát hiện lỗi.

**Ưu điểm:**

- Giới hạn blast radius khi phiên bản mới có lỗi.
- Cho phép quan sát trên traffic thực tế trước khi mở rộng.
- Có thể dừng hoặc chuyển traffic về phiên bản ổn định.
- Hữu ích cho thay đổi có rủi ro hoặc tác động khó dự đoán trong môi trường thử.

**Hạn chế:**

- Cần routing có thể phân chia traffic hoặc người dùng.
- Cần đủ lượng mẫu để đánh giá có ý nghĩa.
- Phải phân biệt tác động của phiên bản với mùa vụ, chiến dịch hoặc biến động traffic.
- Có thể phức tạp khi request của cùng một user đi qua nhiều version hoặc workflow kéo dài.
- Không tự ngăn lỗi dữ liệu nếu canary ghi vào hệ thống dùng chung.

Canary chỉ đáng tin khi đo đúng chỉ số. Ngoài CPU, memory, error rate và latency, cần theo dõi kết quả nghiệp vụ như tỷ lệ thanh toán thành công, đơn hàng hợp lệ hoặc tỷ lệ hoàn thành tác vụ. Một canary có HTTP 2xx tốt nhưng tạo dữ liệu sai vẫn là thất bại.

## 7. Traffic shifting và weighted routing

Traffic shifting là việc chuyển tỷ lệ request giữa các phiên bản hoặc backend. Nó có thể là một phần của canary, blue-green hoặc progressive delivery.

Ví dụ router phân phối:

| Backend | Trọng số |
|---|---:|
| Version ổn định | 90% |
| Version mới | 10% |

Trọng số là tỷ lệ phân phối dự kiến, không bảo đảm chính xác số request trong mọi khoảng thời gian. Khi traffic thấp, phân phối thực tế có thể lệch đáng kể.

Có nhiều cách chọn nhóm traffic:

- **Random percentage:** chọn một tỷ lệ request hoặc session.
- **Sticky assignment:** giữ người dùng ở cùng một phiên bản trong một khoảng thời gian.
- **Header/cookie routing:** định tuyến theo header, cookie hoặc thuộc tính request.
- **Tenant/region routing:** mở cho một nhóm tenant, khu vực hoặc tài khoản.
- **Hash-based routing:** dùng hash ổn định của định danh để phân nhóm nhất quán.

Sticky assignment có thể cải thiện trải nghiệm với workflow nhiều bước, nhưng không nên dùng để thay thế tính tương thích giữa phiên bản. Session có thể mất khi client đổi thiết bị, reconnect hoặc backend bị thay thế.

Khi chuyển traffic, cần xác định cách xử lý request đang mở, kết nối keep-alive, WebSocket và stream. Router đổi trọng số không nhất thiết di chuyển kết nối hiện hữu; kết nối cũ có thể tiếp tục đến backend cũ cho đến khi đóng hoặc hết thời hạn.

## 8. Feature flag — tách triển khai mã khỏi việc bật tính năng

Feature flag là cơ chế bật/tắt hành vi ở runtime theo điều kiện. Đội ngũ có thể deploy mã mới nhưng giữ tính năng ở trạng thái off, sau đó mở cho nhóm nội bộ, một tenant, một khu vực hoặc một tỷ lệ người dùng.

Feature flag hữu ích khi:

- Cần tách deploy khỏi release.
- Muốn giới hạn đối tượng sử dụng tính năng mới.
- Cần tắt nhanh một chức năng có vấn đề mà không phải rollback toàn bộ ứng dụng.
- Muốn chạy thử nghiệm có nhóm đối chứng.
- Muốn triển khai backend trước khi giao diện hoặc client mới được phát hành.

Cần quản lý vòng đời flag:

- Có owner, mục đích và ngày dự kiến loại bỏ.
- Giá trị mặc định an toàn nếu hệ thống flag không truy cập được.
- Quyền thay đổi flag được kiểm soát và audit.
- Không dùng flag làm cơ chế bảo vệ secret hoặc thay thế authorization.
- Kiểm tra các tổ hợp flag để tránh số lượng trạng thái tăng ngoài kiểm soát.
- Xóa code path cũ và flag không còn cần thiết sau khi rollout hoàn tất.

Tắt flag có thể ngăn người dùng gọi vào tính năng mới, nhưng không tự đảo ngược dữ liệu đã ghi hoặc side effect đã gửi. Nếu tính năng mới thay đổi schema, queue hoặc dữ liệu bên ngoài, cần phương án phục hồi riêng.

## 9. Shadow deployment — kiểm tra phiên bản mới mà chưa phục vụ kết quả

Shadow deployment sao chép hoặc phát lại một phần request đến phiên bản mới để quan sát cách xử lý, trong khi response của phiên bản mới không được trả cho người dùng. Phiên bản hiện tại vẫn là nguồn kết quả chính.

Cách này hữu ích để so sánh:

- Response hoặc quyết định của hai phiên bản.
- Latency và mức sử dụng tài nguyên.
- Tương thích với payload thực tế.
- Khác biệt về logic trong các trường hợp dữ liệu đa dạng.

Rủi ro quan trọng là request shadow có thể tạo side effect. Không được phát lại thao tác thanh toán, gửi email, ghi đơn hàng hoặc phát message thật nếu chưa cô lập side effect. Cần dùng chế độ read-only, sandbox, dữ liệu giả lập hoặc adapter chặn lệnh ghi.

Shadow traffic cũng cần kiểm soát dữ liệu cá nhân và thông tin nhạy cảm. Chỉ sao chép những trường cần thiết, áp dụng masking và chính sách truy cập phù hợp.

## 10. So sánh các chiến lược

| Chiến lược | Downtime | Capacity bổ sung | Blast radius | Khả năng chuyển ngược | Yêu cầu chính |
|---|---|---|---|---|---|
| Recreate | Thường có | Thấp | Có thể toàn dịch vụ | Phụ thuộc việc giữ artifact cũ và dữ liệu | Chấp nhận maintenance window |
| Rolling | Thấp nếu thiết kế tốt | Thấp đến vừa | Tăng dần theo từng đợt | Dừng rollout hoặc thay lại instance | Tương thích version overlap |
| Blue-green | Thấp ở thời điểm chuyển traffic | Cao | Có thể chuyển cả traffic cùng lúc | Nhanh ở lớp routing nếu dữ liệu tương thích | Hai môi trường và kiểm soát dữ liệu |
| Canary | Thấp nếu routing liên tục | Vừa | Giới hạn theo tỷ lệ/nhóm | Dừng mở rộng và chuyển traffic về | Metric, đủ mẫu và routing |
| Traffic shifting | Phụ thuộc cách áp dụng | Tùy kiến trúc | Điều chỉnh theo trọng số | Có thể đổi trọng số ngược | Router hỗ trợ phân phối |
| Feature flag | Không cần downtime riêng để bật flag | Thường thấp | Giới hạn theo nhóm tính năng/người dùng | Tắt flag nhanh | Flag service và code path an toàn |
| Shadow | Không thay đổi traffic trả kết quả | Vừa đến cao | Không tác động response nếu cô lập đúng | Dừng shadow traffic | Chặn side effect và bảo vệ dữ liệu |

Các đặc tính trong bảng là xu hướng thường gặp. Kết quả thực tế phụ thuộc kiến trúc, cách cấu hình routing, dữ liệu dùng chung và quy trình vận hành.

## 11. Chọn chiến lược theo yêu cầu và ràng buộc

Có thể dùng các câu hỏi sau để thu hẹp lựa chọn:

1. Downtime có được chấp nhận không? Nếu có, recreate có thể đủ đơn giản. Nếu không, cần rolling, blue-green hoặc traffic shifting.
2. Có đủ capacity chạy song song không? Nếu không, cần tính lại surge hoặc chọn cách thay thế theo đợt.
3. Phiên bản cũ và mới có tương thích với cùng API, schema và message không? Nếu không, phải xử lý compatibility trước khi rollout.
4. Có cần giới hạn người dùng chịu ảnh hưởng? Nếu có, canary, weighted routing hoặc feature flag phù hợp.
5. Có cần so sánh output mà chưa cho phiên bản mới phục vụ? Nếu có, shadow deployment có thể hữu ích khi side effect được cô lập.
6. Dữ liệu có thể đảo ngược không? Nếu không, ưu tiên rollout có kiểm soát, migration tương thích và forward-fix.
7. Có đủ telemetry để quyết định mở rộng hoặc dừng? Nếu không, cần xây dựng health, metric và business verification trước.
8. Thời gian phục hồi mục tiêu là bao lâu? Chiến lược phải đáp ứng thời gian phát hiện, chuyển traffic và xác minh sau phục hồi.

### Ma trận gợi ý lựa chọn

| Điều kiện chính | Chiến lược thường phù hợp | Điều cần xác minh |
|---|---|---|
| Ứng dụng nội bộ, chấp nhận downtime, ít trạng thái | Recreate | Thời gian maintenance và rollback |
| Stateless service, nhiều replica, version tương thích | Rolling | Max surge, max unavailable và readiness |
| Cần chuyển traffic nhanh, có capacity dự phòng | Blue-green | Dữ liệu dùng chung, session và routing |
| Rủi ro cao, cần thử trên một phần traffic thật | Canary | Đủ mẫu, guardrail và khả năng dừng |
| Muốn bật theo tenant hoặc nhóm người dùng | Feature flag | Flag ownership, default và audit |
| Muốn so sánh output mà chưa trả kết quả mới | Shadow | Không tạo side effect, dữ liệu được bảo vệ |
| Thay đổi schema không tương thích | Chưa rollout trực tiếp | Expand-and-contract hoặc kế hoạch chuyển đổi nhiều giai đoạn |

Không nên chọn chiến lược chỉ vì công cụ triển khai hỗ trợ sẵn. Công cụ cung cấp cơ chế, còn đội ngũ phải chứng minh cơ chế đó đáp ứng mục tiêu dịch vụ và đặc tính dữ liệu.

## 12. Capacity planning trong quá trình rollout

Capacity planning xác định hệ thống có đủ tài nguyên để phục vụ traffic hiện tại trong khi triển khai phiên bản mới hay không.

Với rolling deployment, một ước lượng đơn giản cho số instance đồng thời là:

~~~text
Số instance tối đa trong rollout
    = số instance mong muốn + maxSurge
~~~

Ví dụ, dịch vụ có 10 replica và maxSurge bằng 2 có thể cần capacity cho tối đa 12 replica trong giai đoạn tạo instance mới. Đây chỉ là cách tính số replica; cần tính thêm tài nguyên warm-up, sidecar, cache và tải phát sinh.

Với blue-green, nếu hai môi trường chạy đầy đủ cùng lúc, compute của ứng dụng có thể gần gấp đôi trong thời gian chuyển tiếp. Tuy nhiên, database hoặc dịch vụ dùng chung có thể trở thành bottleneck do cả hai phiên bản cùng kết nối.

Cần kiểm tra:

- CPU và memory request/limit.
- Số connection tối đa đến database và broker.
- Network throughput và load balancer connection capacity.
- Storage IOPS, volume attachment và quota.
- Khả năng schedule trên nhiều node/zone.
- Autoscaling có phản ứng kịp với traffic và surge không.
- Chi phí tăng tạm thời và giới hạn quota của cloud provider.

Không dùng autoscaling làm giả định duy nhất rằng rollout luôn đủ capacity. Autoscaling có độ trễ, quota có giới hạn và instance mới cần thời gian khởi động. Cần có capacity buffer hoặc kế hoạch rollout chậm hơn khi tài nguyên gần ngưỡng.

## 13. Rollback, roll-forward và giới hạn của việc quay lại

Rollback thường được hiểu là đưa hệ thống về phiên bản trước. Nhưng cần xác định chính xác phần nào được quay lại:

- Binary hoặc container image.
- Routing hoặc traffic weight.
- Feature flag.
- Cấu hình.
- Schema và dữ liệu.
- Side effect tại hệ thống ngoài.

Có thể rollback nhanh ở lớp routing nếu phiên bản cũ vẫn chạy và dữ liệu tương thích. Nhưng không nên rollback schema hoặc dữ liệu bằng cách xóa cột, khôi phục snapshot hay chạy migration ngược nếu chưa đánh giá tác động đến các giao dịch phát sinh sau snapshot.

**Roll-forward** là triển khai phiên bản sửa lỗi tiến về phía trước khi rollback không an toàn hoặc không khả thi. Ví dụ, nếu phiên bản mới đã ghi dữ liệu theo schema mở rộng, một hotfix tương thích có thể sửa logic trong khi giữ schema.

Trước rollout, cần ghi rõ:

- Artifact cũ còn được giữ trong registry bao lâu?
- Có thể khởi động lại phiên bản cũ với cấu hình hiện tại không?
- Phiên bản cũ có đọc được dữ liệu do phiên bản mới ghi không?
- Có side effect nào không thể hoàn tác không?
- Có feature flag hoặc route control để giảm tác động tức thời không?
- Ai quyết định rollback hoặc roll-forward?
- Tiêu chí xác nhận phục hồi là gì?

Rollback plan chưa được diễn tập chỉ là giả định. Với thay đổi quan trọng, nên thử phục hồi trong staging hoặc môi trường tương đương và ghi lại thời gian thực tế.

## 14. Ví dụ lựa chọn chiến lược cho một API đặt hàng

Giả sử Orders API có 12 replica, phục vụ giao dịch cả ngày. Phiên bản mới sửa quy tắc tính phí và nâng thư viện bảo mật. Dịch vụ có SLO availability cao, database dùng chung và worker tiêu thụ sự kiện đơn hàng.

Phân tích:

- Recreate không phù hợp vì downtime toàn phần không được chấp nhận.
- Rolling có thể phù hợp nếu phiên bản cũ và mới cùng đọc/ghi schema trong giai đoạn overlap.
- Blue-green cần capacity bổ sung đáng kể và phải bảo đảm hai môi trường không xung đột khi cùng ghi đơn hàng.
- Canary phù hợp để giới hạn tác động của logic tính phí, nhưng cần theo dõi tỷ lệ đơn hàng hợp lệ, sai lệch số tiền và payment success.
- Feature flag có thể tách phần logic tính phí mới khỏi việc deploy binary.
- Shadow có thể so sánh kết quả tính phí mới với kết quả hiện tại ở chế độ không ghi dữ liệu, nếu đầu vào và side effect được cô lập.

Một kế hoạch có thể kết hợp rolling để thay binary, giữ feature flag tắt ban đầu, sau đó bật cho nhân viên nội bộ, tiếp đến canary 5% traffic và mở rộng theo guardrail. Cách kết hợp này cần kiểm soát shared database, idempotency key và event schema để phiên bản cũ/mới hoạt động đồng thời an toàn.

Các điều kiện mở rộng có thể gồm:

- Readiness của mọi replica mới đạt.
- Smoke test tạo đơn thử và đối soát số tiền đúng.
- Error rate và p95 latency không vượt guardrail.
- Không phát hiện duplicate order hoặc event.
- Payment success và queue lag nằm trong ngưỡng.
- Có đủ lượng mẫu và thời gian quan sát.

Nếu sai lệch tính phí xuất hiện, dừng mở rộng, tắt flag và điều tra dữ liệu đã ghi. Nếu đã có đơn hàng sai, cần quy trình đối soát hoặc điều chỉnh nghiệp vụ; rollback binary không tự sửa đơn hàng đó.

## 15. Release gate và quan sát trong quá trình triển khai

Mỗi giai đoạn rollout nên có một checkpoint với bằng chứng và quyết định rõ ràng.

**Trước rollout:**

- Xác nhận artifact, digest, source và cấu hình.
- Xác minh compatibility giữa các phiên bản.
- Kiểm tra capacity, quota, database connection và network.
- Diễn tập migration, shutdown, drain và rollback.
- Đặt baseline, guardrail, stop condition và người quyết định.

**Trong rollout:**

- Theo dõi readiness, error rate, latency và saturation.
- Quan sát tỷ lệ traffic thực tế đến từng version.
- Chạy smoke test và synthetic journey.
- Theo dõi business metric và duplicate side effect.
- Chỉ tăng tỷ lệ khi đủ mẫu và mọi guardrail đạt.
- Dừng rollout nếu phát hiện lỗi nghiêm trọng hoặc không đủ bằng chứng.

**Sau rollout:**

- Xác minh toàn bộ instance đang chạy digest dự kiến.
- Kiểm tra dữ liệu, queue, event và các hành trình chính.
- Theo dõi đủ cửa sổ sau phát hành.
- Giữ artifact và cấu hình phiên bản trước trong thời gian phục hồi đã định.
- Ghi lại quyết định, sai lệch và kết quả thực tế.

Không có cảnh báo không đồng nghĩa rollout thành công nếu hệ thống chưa thu thập đủ traffic hoặc chưa kiểm tra đúng hành trình. Release gate cần quy định rõ trạng thái “chưa đủ bằng chứng” và không tự động xem đó là pass.

## 16. Checklist lựa chọn chiến lược triển khai

Trước khi quyết định chiến lược, hãy xác nhận:

- [ ] Downtime tối đa và các chức năng cần duy trì được xác định.
- [ ] Phạm vi ảnh hưởng và rủi ro của thay đổi được đánh giá.
- [ ] Có đủ capacity cho số instance cũ/mới chạy đồng thời.
- [ ] API, schema, message và cấu hình tương thích trong thời gian overlap.
- [ ] Session, kết nối dài, queue và công việc đang chạy có cách drain.
- [ ] Chiến lược routing và nhóm người dùng nhận phiên bản mới được xác định.
- [ ] Có readiness, smoke test, business metric và guardrail phù hợp.
- [ ] Có điều kiện dừng và người có quyền quyết định.
- [ ] Rollback hoặc roll-forward được đánh giá cùng tác động dữ liệu.
- [ ] Artifact cũ và cấu hình cần thiết được giữ đủ lâu để phục hồi.
- [ ] Thời gian phát hiện, chuyển traffic và phục hồi đáp ứng mục tiêu dịch vụ.
- [ ] Kết quả rollout và bằng chứng sau phát hành được lưu lại.

Chiến lược triển khai là quyết định về cách phân phối rủi ro theo thời gian, lưu lượng và tài nguyên. Recreate đơn giản nhưng có downtime; rolling thay từng nhóm và cần tương thích phiên bản; blue-green hỗ trợ chuyển traffic nhanh nhưng tốn capacity; canary giới hạn blast radius và cần đủ dữ liệu quan sát; feature flag và shadow hỗ trợ kiểm soát hành vi theo cách riêng. Chọn đúng chiến lược khi đội ngũ hiểu rõ yêu cầu availability, sức chứa, trạng thái dữ liệu và khả năng phục hồi, rồi kiểm chứng các giả định bằng release gate và thử nghiệm trước khi mở rộng.

