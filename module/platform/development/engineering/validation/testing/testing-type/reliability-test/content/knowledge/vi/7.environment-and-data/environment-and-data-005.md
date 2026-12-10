# Cô lập tài nguyên và dữ liệu giữa các phiên thử nghiệm

Kiểm thử độ tin cậy thường tạo ra tải, thay đổi trạng thái, tiêm lỗi và thực hiện phục hồi. Nếu hai phiên thử nghiệm dùng chung tài nguyên hoặc dữ liệu mà không có ranh giới rõ ràng, một phiên có thể làm sai kết quả của phiên khác: queue còn backlog từ lần chạy trước, cache chứa dữ liệu cũ, một test xóa bản ghi mà test khác đang đọc, hoặc fault injection làm gián đoạn nhầm tenant ngoài phạm vi.

Cô lập môi trường và dữ liệu giúp mỗi phiên thử nghiệm có điều kiện đầu vào xác định, có thể lặp lại, quan sát và dọn dẹp an toàn. Cô lập cũng bảo vệ các nhóm, tenant và hệ thống khác khỏi tác động ngoài dự kiến. Tuy nhiên, không phải mọi dependency đều nên được cô lập hoàn toàn: có những thí nghiệm cần kiểm tra chính xác hành vi của một tài nguyên dùng chung. Khi đó, phạm vi chia sẻ phải được chủ động thiết kế, giới hạn và ghi nhận.

Bài học này thuộc chương **Môi trường và dữ liệu** của module **kiểm thử độ tin cậy**. Mục tiêu là xác định ranh giới tài nguyên và dữ liệu giữa các phiên, chọn chiến lược cô lập phù hợp, quản lý vòng đời dữ liệu thử và xác minh không có nhiễm chéo trước, trong và sau mỗi lần chạy.

## 1. Vì sao phải cô lập các phiên thử nghiệm?

Một phiên thử nghiệm (test run) có thể tạo request, ghi dữ liệu, tiêu thụ message, thay đổi cấu hình, làm tăng tải hoặc chủ động gây lỗi. Khi nhiều phiên chạy đồng thời hoặc liên tiếp, trạng thái của phiên này có thể ảnh hưởng phiên khác.

Các vấn đề thường gặp:

- **Data collision:** hai phiên cùng dùng một account, order ID, customer ID hoặc bản ghi; một phiên ghi đè dữ liệu của phiên kia.
- **Shared queue contamination:** worker của phiên A tiêu thụ message do phiên B tạo, khiến kết quả và số liệu không còn đúng phạm vi.
- **Cache contamination:** cache key trùng nhau làm phiên này đọc kết quả được tạo bởi phiên khác hoặc bởi lần chạy trước.
- **Resource contention:** các phiên tranh CPU, memory, connection pool, disk I/O, network bandwidth hoặc quota; latency tăng không phải do fault đang thử.
- **State leakage:** feature flag, circuit breaker, retry counter, rate limit hoặc cấu hình tạm thời còn tồn tại sau phiên trước.
- **Cleanup race:** thao tác dọn dữ liệu của phiên A xóa tài nguyên mà phiên B vẫn đang sử dụng.
- **Fault spillover:** fault injection nhằm vào một service hoặc tenant nhưng tác động đến workload dùng chung.
- **Non-deterministic result:** cùng một kịch bản cho kết quả khác nhau vì trạng thái nền và dữ liệu ban đầu không giống nhau.
- **Sensitive-data exposure:** dữ liệu thật được sao chép sang môi trường thử mà không có kiểm soát phù hợp.

Cô lập tốt giúp nhóm phân biệt ảnh hưởng của fault injection với nhiễu do môi trường, tăng khả năng tái hiện và giảm rủi ro gây gián đoạn ngoài phạm vi. Nó cũng giúp bằng chứng có thể truy ngược đến đúng experiment, run, phiên bản, tenant và tập dữ liệu.

## 2. Xác định đơn vị và ranh giới cô lập

Trước khi chọn công nghệ, cần xác định một phiên thử nghiệm sở hữu những gì và được phép chia sẻ những gì.

Một ranh giới cô lập nên mô tả:

1. **Experiment ID:** định danh cho một mục tiêu hoặc kế hoạch thí nghiệm.
2. **Run ID:** định danh duy nhất cho mỗi lần chạy độc lập.
3. **Owner:** nhóm hoặc người chịu trách nhiệm tạo, theo dõi và dọn dẹp tài nguyên.
4. **Environment:** môi trường hoặc cụm hạ tầng được phép sử dụng.
5. **Tenant/namespace:** phạm vi dữ liệu và workload mà phiên được phép truy cập.
6. **Resource quota:** giới hạn CPU, memory, storage, network, connection, request rate và số lượng tài nguyên.
7. **Data scope:** tập dữ liệu, schema, database, bucket, topic, cache key hoặc fixture thuộc phiên.
8. **Fault scope:** thành phần được phép tiêm lỗi và những thành phần phải được bảo vệ.
9. **Lifecycle:** thời điểm tạo, xác minh, chạy, thu thập bằng chứng và hủy tài nguyên.
10. **Cleanup policy:** cách xử lý dữ liệu, queue, volume, secret và tài nguyên còn sót lại.

Một run cần có định danh riêng ngay cả khi nhiều run thuộc cùng một experiment. Ví dụ, experiment kiểm tra failover có thể chạy 10 lần. Mỗi lần cần có Run ID riêng để không nhầm metric, transaction, log và dữ liệu phục hồi.

### 2.1. Phân biệt cô lập logic và cô lập vật lý

**Cô lập logic** tạo ranh giới bằng cấu hình và quy ước trong cùng hạ tầng, chẳng hạn tenant ID, namespace, schema riêng, database riêng, queue prefix hoặc cache namespace.

**Cô lập vật lý** tách tài nguyên hạ tầng như cluster, host, network, storage hoặc account cloud. Cách này thường giảm tranh chấp và phạm vi lỗi chung, nhưng tốn chi phí và thời gian cấp phát hơn.

Cô lập logic có thể đủ cho kiểm thử chức năng hoặc kiểm tra dữ liệu của một tenant. Với thí nghiệm quá tải, network partition, node failure hoặc resource exhaustion, dùng chung hạ tầng có thể khiến kết quả bị nhiễu hoặc gây ảnh hưởng ngoài ý muốn. Khi đó cần cân nhắc cụm riêng, node pool riêng, quota chặt hoặc môi trường chuyên biệt.

Không có một cấp cô lập duy nhất phù hợp mọi bài test. Cấp cô lập phải theo mục tiêu kiểm thử và failure domain đang được đánh giá.

## 3. Cô lập tài nguyên tính toán và hạ tầng

### 3.1. Process, container và workload

Với kiểm thử ở cấp process hoặc container, cần xác định workload nào thuộc run nào. Có thể dùng namespace, label, task ID hoặc metadata riêng để theo dõi.

Các điểm cần kiểm soát:

- Mỗi run có label hoặc tag riêng để truy vấn workload và metric.
- CPU/memory request và limit được khai báo để tránh một run chiếm tài nguyên không giới hạn.
- Số replica và placement được ghi nhận trước khi chạy.
- Autoscaling được kiểm soát hoặc ghi nhận để tránh làm thay đổi điều kiện giữa các run.
- Volume tạm có vòng đời gắn với run; volume cần giữ bằng chứng phải có chính sách lưu riêng.
- Health check và readiness xác minh đúng chức năng cần thử.
- Cleanup chỉ xóa workload thuộc run đã kết thúc.

Nếu mục tiêu là đo host hoặc node failure, không nên vô tình đặt toàn bộ workload thử nghiệm lên cùng node mà không ghi nhận. Nếu mục tiêu là kiểm tra sự cô lập giữa tenant, cần xác minh scheduler và network policy không cho phép workload này truy cập workload khác.

### 3.2. CPU, memory và giới hạn tài nguyên

Resource contention có thể làm sai kết quả latency và recovery. Một phiên load test có thể làm CPU của node tăng, khiến phiên fault injection khác ghi nhận thời gian phản hồi xấu dù dependency không thay đổi.

Nên xác định:

- CPU quota, memory limit và mức ưu tiên workload.
- Disk IOPS, dung lượng và giới hạn log.
- Network bandwidth, packet rate và connection limit.
- Số lượng thread, connection pool và file descriptor.
- Quota API hoặc dịch vụ managed.
- Ngưỡng cảnh báo khi tổng tải của môi trường thử vượt kế hoạch.

Nếu thí nghiệm cần đo hành vi khi tài nguyên cạn, hãy dành một failure domain riêng hoặc thiết lập giới hạn rõ ràng cho chính workload thử. Không để một run vô tình tiêu thụ tài nguyên của hệ thống dùng chung.

### 3.3. Network và fault injection

Network policy, subnet, security group hoặc service mesh có thể tạo ranh giới giữa các phiên. Cần kiểm tra cả traffic đi và đến, DNS, egress, service discovery và đường quản trị.

Khi tiêm latency, packet loss hoặc network partition:

- Target phải được định danh rõ bằng run label, test tenant hoặc endpoint mô phỏng.
- Fault rule có thời hạn và cách gỡ tự động hoặc thủ công đã kiểm chứng.
- Không áp dụng rule rộng hơn phạm vi đã phê duyệt.
- Có kênh quản trị/quan sát độc lập để dừng fault nếu đường dữ liệu chính bị lỗi.
- Có kiểm tra xác nhận fault chỉ tác động đúng target.
- Sau khi gỡ lỗi, xác minh route, connection và policy trở lại trạng thái ban đầu.

Một rule chặn toàn bộ traffic đến database dùng chung có thể ảnh hưởng nhiều phiên khác. Nếu cần kiểm tra dependency chung, hãy dùng simulator hoặc môi trường riêng và mô tả rõ thí nghiệm đang cố ý chia sẻ dependency nào.

## 4. Cô lập dữ liệu giữa các phiên

Dữ liệu thường là nguồn nhiễm chéo khó phát hiện nhất. Hai phiên có thể chạy trên workload riêng nhưng vẫn dùng chung database, object storage, cache hoặc message broker.

Các chiến lược phổ biến:

| Chiến lược | Cách làm | Mức cô lập và lưu ý |
|---|---|---|
| Tenant riêng | Mỗi run có tenant ID riêng, mọi truy vấn lọc theo tenant | Nhẹ và nhanh; cần xác minh mọi đường truy cập đều áp dụng tenant scope |
| Schema riêng | Mỗi run dùng schema riêng trong cùng database | Tách bảng và migration tốt hơn; vẫn chia sẻ instance, CPU, storage và connection |
| Database riêng | Mỗi run có database hoặc database clone riêng | Cô lập dữ liệu mạnh hơn; cần quản lý quota, tạo và hủy database |
| Instance riêng | Cấp database instance hoặc cluster riêng | Cô lập tài nguyên và dữ liệu tốt hơn; chi phí và thời gian cấp phát cao |
| Snapshot/clone | Tạo bản sao từ snapshot hoặc seed đã chuẩn bị | Tạo baseline nhanh; cần kiểm tra tính nhất quán và dữ liệu nhạy cảm |
| Prefix/namespace | Dùng prefix riêng cho object, key, topic hoặc cache | Dễ triển khai; mọi producer/consumer và cleanup phải tuân thủ prefix |

Cần lựa chọn theo mục tiêu. Nếu kiểm thử consistency giữa nhiều replica, một database clone riêng có thể phù hợp hơn tenant dùng chung. Nếu kiểm thử hành vi tenant isolation, chính việc nhiều tenant cùng dùng database mới là điều cần giữ; khi đó phải dùng dữ liệu và quyền truy cập được kiểm soát để chứng minh ranh giới logic.

### 4.1. Quy tắc định danh dữ liệu

Dùng định danh có thể truy vết và tránh trùng lặp. Ví dụ:

- experiment: **REL-EXP-CHECKOUT-012**
- run: **REL-EXP-CHECKOUT-012-R03**
- tenant: **test-rel-exp-checkout-012-r03**
- order ID: **test-rel-exp-checkout-012-r03-order-0001**
- object prefix: **reliability/REL-EXP-CHECKOUT-012/R03/**
- message attribute: **experiment_id** và **run_id**

Tên định danh nên có giới hạn độ dài và ký tự theo hệ thống đích. Không đưa secret, token hoặc dữ liệu cá nhân vào tên resource.

Một Run ID duy nhất giúp nhóm lọc log, metric, trace, message và bản ghi dữ liệu. Nếu chỉ gắn Experiment ID mà không gắn Run ID, dữ liệu của nhiều lần lặp có thể bị trộn.

## 5. Cô lập database và transaction

Database có nhiều lớp trạng thái cần quản lý: schema, bảng, sequence, transaction, lock, connection pool, replica và cache query.

Các lựa chọn:

- **Schema riêng:** thuận tiện cho run ngắn và dữ liệu quan hệ; cần quản lý migration và quyền truy cập.
- **Database clone:** phù hợp khi cần baseline dữ liệu giống nhau giữa các run.
- **Instance riêng:** phù hợp với bài test resource exhaustion, database failover hoặc replication.
- **Tenant partition:** phù hợp khi mục tiêu là kiểm tra tenant isolation hoặc luồng nghiệp vụ trên cùng service.

Các vấn đề cần chú ý:

- Connection pool dùng chung có thể làm các run tranh connection.
- Lock hoặc long-running transaction từ run cũ có thể ảnh hưởng run mới.
- Sequence/ID generator dùng chung có thể tạo xung đột hoặc làm dữ liệu khó đối soát.
- Migration chạy đồng thời có thể làm schema thay đổi giữa các lần thử.
- Cleanup theo thời gian tạo có thể xóa bản ghi của run khác nếu không lọc đúng owner.
- Replica lag và cache có thể khiến hai run nhìn thấy trạng thái khác nhau.
- Transaction rollback không thể tự hoàn tác side effect đã gửi ra message broker, email, webhook hoặc hệ thống ngoài.

Nếu cần reset dữ liệu, xác định rõ reset ở lớp nào. Rollback transaction chỉ phù hợp với thay đổi nằm trong transaction đó. Với workflow phân tán, cần cơ chế bù trừ, reconciliation hoặc tạo database clone mới.

### 5.1. Snapshot và seed dữ liệu

Snapshot hoặc seed giúp các run bắt đầu từ trạng thái có thể so sánh. Cần ghi:

- ID và thời điểm tạo snapshot.
- Phiên bản schema và migration đã áp dụng.
- Bộ dữ liệu và cách tạo dữ liệu.
- Trạng thái transaction và consistency tại thời điểm snapshot.
- Cách clone, restore và kiểm tra tính toàn vẹn.
- Quy tắc thay đổi dữ liệu sau khi clone.
- Chính sách xóa snapshot sau khi hết thời hạn.

Snapshot chỉ hữu ích khi trạng thái nhất quán. Nếu snapshot nhiều thành phần riêng lẻ ở các thời điểm khác nhau, dữ liệu liên kết có thể không khớp. Với hệ thống phân tán, cần một checkpoint hoặc quy trình snapshot nhất quán theo thiết kế.

## 6. Cô lập message broker, queue và event stream

Queue và stream có trạng thái tích lũy. Message có thể tồn tại sau khi run kết thúc, consumer có thể giữ offset hoặc subscription, và retry/dead-letter queue có thể chứa dữ liệu của nhiều phiên.

Các cách cô lập:

- Topic hoặc queue riêng cho từng run.
- Consumer group riêng với offset độc lập.
- Message attribute chứa experiment/run ID.
- Routing key hoặc partition key riêng.
- Prefix cho dead-letter queue và retry queue.
- TTL hoặc retention phù hợp với thời gian lưu bằng chứng.
- Quy trình kiểm tra và dọn message sau khi run hoàn tất.

Nếu dùng chung queue, cần xác định consumer có lọc đúng run ID không và liệu thứ tự message có bị ảnh hưởng bởi phiên khác không. Chỉ lọc ở producer là chưa đủ; consumer và công cụ cleanup cũng phải áp dụng cùng quy tắc.

Đối với thí nghiệm throughput hoặc queue contention, có thể chủ ý dùng chung broker để đo hành vi khi tải cạnh tranh. Khi đó cần định nghĩa load profile của từng run, giới hạn quota, theo dõi consumer lag và không diễn giải kết quả như thể các run hoàn toàn độc lập.

## 7. Cô lập cache, object storage và dịch vụ phụ trợ

### 7.1. Cache

Cache có thể làm kết quả khác nhau giữa cold start và warm state. Dùng key namespace theo run hoặc tenant để tránh ghi đè dữ liệu, nhưng phải đảm bảo bài test đang mô phỏng đúng hành vi cache của production.

Cần xác định:

- Cache có được chia sẻ có chủ đích không?
- Key có chứa tenant/run namespace không?
- TTL và eviction policy có được ghi lại không?
- Có cần warm-up trước mỗi run không?
- Khi reset, cache có được xóa đúng phạm vi không?
- Cache invalidation có lan sang tenant hoặc run khác không?

Nếu mục tiêu là kiểm tra cache stampede hoặc shared-cache contention, không nên tách cache đến mức loại bỏ chính hành vi cần kiểm tra. Hãy thiết kế một thí nghiệm chuyên biệt với tải và phạm vi rõ ràng.

### 7.2. Object storage và file

Dùng bucket hoặc prefix riêng cho từng run. Đường dẫn nên chứa experiment ID và run ID; quyền truy cập chỉ cho principal của phiên thử nghiệm. Cleanup phải xác minh prefix trước khi xóa.

Cần kiểm tra multipart upload còn dở, object version, lifecycle policy, event notification và file tạm. Một object bị xóa có thể kích hoạt event hoặc workflow khác, vì vậy cleanup phải tính đến side effect.

### 7.3. Email, webhook và hệ thống ngoài

Dùng sandbox, simulator hoặc endpoint giả lập để ngăn gửi thông báo thật, tạo thanh toán thật hoặc gọi API bên ngoài ngoài dự kiến. Nếu bài test cần kiểm tra dependency thật, giới hạn tenant, quota, danh tính và dữ liệu; ghi rõ người chịu trách nhiệm và cách dừng.

Không nên dùng dữ liệu người dùng thật trong một phiên thử chỉ vì môi trường staging có kết nối đến production service. Các endpoint ngoài phải được khai báo rõ trong manifest và kiểm tra trước khi chạy.

## 8. Quản lý dữ liệu thử và bảo vệ dữ liệu

Dữ liệu thử nên đại diện cho hành vi cần đo nhưng không mang rủi ro không cần thiết.

Các lựa chọn:

- **Synthetic data:** tạo dữ liệu giả với cấu trúc và phân bố phù hợp; dễ kiểm soát và reset.
- **Masked data:** dữ liệu từ nguồn thật đã được biến đổi để giảm khả năng nhận diện; cần kiểm tra các trường liên kết và khả năng suy ra danh tính.
- **Anonymized data:** dữ liệu đã loại bỏ khả năng nhận diện theo quy trình được đánh giá; không nên tự gọi dữ liệu là anonymous chỉ vì đã bỏ tên.
- **Fixture/seed:** bộ dữ liệu nhỏ, cố định và được phiên bản hóa để tái hiện một tình huống.
- **Generated workload data:** dữ liệu được tạo theo profile tải và kích thước cần kiểm tra.

Dữ liệu cần đáp ứng:

- Không chứa secret, access token, password hoặc credential thật.
- Không sao chép dữ liệu nhạy cảm sang môi trường có kiểm soát yếu hơn.
- Có owner, nguồn gốc, thời hạn lưu và quy tắc xóa.
- Có định danh duy nhất cho run.
- Có thể đối soát trước và sau thí nghiệm.
- Không tạo side effect ngoài dự kiến như gửi thanh toán, email hoặc webhook thật.

Nếu phải dùng bản sao dữ liệu sản xuất, cần theo quy trình bảo vệ dữ liệu của tổ chức, kiểm soát quyền truy cập và xác minh biến đổi trước khi cấp cho môi trường thử. Dữ liệu bị mask vẫn có thể nhạy cảm nếu các thuộc tính kết hợp có thể nhận diện người dùng.

## 9. Ngăn nhiễm chéo giữa các run đồng thời

Khi nhiều run chạy song song, ngoài việc đặt namespace riêng còn cần kiểm soát các tài nguyên dùng chung.

Một ma trận sở hữu có thể giúp:

| Tài nguyên | Cách gắn owner | Kiểm tra trước run | Cleanup |
|---|---|---|---|
| Workload | Experiment ID + Run ID label | Không có workload trùng owner | Xóa workload đúng label |
| Database/schema | Database hoặc schema riêng | Migration và seed đúng phiên bản | Drop đúng database/schema |
| Queue/topic | Run-specific name hoặc attribute | Consumer group và offset riêng | Xóa queue/topic hoặc xử lý retention |
| Cache | Key prefix riêng | Namespace trống hoặc warm state đã định | Xóa prefix của run |
| Object storage | Bucket/prefix riêng | Quyền truy cập và prefix đúng | Xóa đúng prefix sau khi lưu evidence |
| Secret/config | Secret reference riêng hoặc bản cấu hình versioned | Không trỏ nhầm môi trường | Thu hồi hoặc xóa secret tạm |
| Network fault rule | Target selector có run scope | Rule chỉ match target đã định | Gỡ rule và xác minh route |
| Test data | Run ID và seed version | Không trùng dữ liệu run khác | Reconcile rồi xóa theo owner |

Đối với tài nguyên không thể tách hoàn toàn, hãy dùng reservation hoặc lock có lease, giới hạn số run đồng thời và công bố lịch sử dụng. Lock cần có timeout/lease để tránh tài nguyên bị khóa vĩnh viễn khi runner chết. Không dùng lock như cách che giấu tranh chấp chưa được hiểu rõ.

### 9.1. Giới hạn mức chạy đồng thời

Số run song song nên dựa trên capacity và mục tiêu thí nghiệm. Nếu muốn đo hiệu năng của một service trong trạng thái bình thường, chạy nhiều load test đồng thời có thể làm sai kết quả. Nếu muốn đo khả năng chịu tải cạnh tranh, mức song song chính là một biến thử nghiệm và cần được kiểm soát.

Cần ghi:

- Số run tối đa đồng thời.
- Quota tổng và quota mỗi run.
- Tài nguyên dùng chung.
- Chính sách ưu tiên và giới hạn traffic.
- Điều kiện ngừng cấp run mới khi môi trường bận hoặc không ổn định.
- Cách nhận diện tác động giữa các run.

## 10. Vòng đời môi trường và dữ liệu cho một run

Một quy trình chuẩn giúp giảm trạng thái sót lại:

1. **Allocate:** cấp namespace, tenant, database, queue, cache và resource quota theo manifest.
2. **Seed:** tạo dữ liệu từ fixture hoặc snapshot có phiên bản.
3. **Verify isolation:** xác minh run chỉ nhìn thấy tài nguyên và dữ liệu thuộc phạm vi.
4. **Baseline:** chạy kiểm tra chức năng, metric và invariant trước khi tiêm lỗi.
5. **Execute:** chạy tải hoặc fault injection theo kịch bản.
6. **Observe:** thu thập metric, log, trace, event, timestamp và kết quả nghiệp vụ.
7. **Recover:** gỡ lỗi, phục hồi dependency, xử lý backlog và đối soát dữ liệu.
8. **Capture evidence:** lưu manifest, kết quả, snapshot hoặc audit cần thiết.
9. **Teardown:** dừng workload, thu hồi fault rule, secret, queue, database và dữ liệu tạm theo chính sách.
10. **Verify cleanup:** xác nhận không còn resource hoặc side effect của run; nếu phải giữ lại bằng chứng, chuyển sang kho lưu có retention rõ.

Không nên teardown ngay khi test runner báo hoàn tất. Cần xác minh recovery và thu thập bằng chứng trước khi xóa dữ liệu. Ngược lại, không nên giữ tài nguyên vô thời hạn vì dễ gây chi phí và nhiễm chéo cho run sau.

## 11. Kiểm tra cô lập trước khi bắt đầu

Một preflight tốt nên xác minh cả ranh giới và dữ liệu:

- Run ID chưa được sử dụng.
- Namespace/tenant/schema/queue/prefix đã được cấp đúng.
- Principal chỉ có quyền truy cập cần thiết.
- Không có endpoint production hoặc tài khoản thật ngoài phạm vi.
- Dữ liệu seed có đúng phiên bản và trạng thái.
- Không có backlog hoặc cache cũ trong phạm vi run, trừ khi đó là điều kiện thử có chủ đích.
- Quota và resource limit đã áp dụng.
- Fault rule chưa bật trước thời điểm bắt đầu.
- Dashboard và log có thể lọc theo experiment/run ID.
- Có đường dừng thí nghiệm và người điều hành.
- Cleanup chỉ nhắm đến resource có owner phù hợp.

Một bước xác minh hữu ích là tạo một bản ghi thử trong namespace của run A, sau đó xác minh run B không thể đọc hoặc sửa bản ghi đó nếu mục tiêu là tenant isolation. Cũng cần kiểm tra quyền quản trị và job nền, vì chúng có thể bỏ qua filter tenant của ứng dụng.

## 12. Ví dụ: hai phiên kiểm thử cùng chạy trên một nền tảng

Giả sử hai nhóm cùng kiểm tra order service:

- Run A thử dependency timeout và retry.
- Run B thử failover khi một replica dừng.

Nếu cả hai dùng cùng tenant, database schema, queue và cache, kết quả có thể bị nhiễm chéo. Run A có thể tạo pending order trong lúc Run B đang đếm giao dịch; worker của Run B có thể tiêu thụ message của Run A; fault injection của Run B có thể làm Run A mất replica.

Một cấu hình cô lập phù hợp có thể là:

| Thành phần | Run A | Run B |
|---|---|---|
| Tenant | **rel-a** | **rel-b** |
| Database | Schema **run_a** | Schema **run_b** hoặc clone riêng |
| Queue | Topic/consumer group A | Topic/consumer group B |
| Cache | Prefix **run-a:** | Prefix **run-b:** |
| Object storage | Prefix **/runs/A/** | Prefix **/runs/B/** |
| Fault scope | Inventory simulator của A | Replica thuộc test pool B |
| Metrics | Label **run_id=A** | Label **run_id=B** |

Nếu mục tiêu là kiểm tra database dùng chung chịu tải từ nhiều tenant, hai run có thể cố ý chia sẻ database. Khi đó cần tách dữ liệu và danh tính, định nghĩa tổng tải, theo dõi contention và ghi rõ kết quả phản ánh hành vi chia sẻ. Cô lập dữ liệu không có nghĩa luôn tách mọi tài nguyên; nó có nghĩa biết chính xác cái gì đang chia sẻ và vì sao.

## 13. Mẫu manifest cho một phiên thử nghiệm

Manifest nên là nguồn mô tả thống nhất về owner, resource, data, fault scope và cleanup. Ví dụ:

~~~yaml
experiment_id: REL-ENV-ISOLATION-004
run_id: REL-ENV-ISOLATION-004-R02
owner: reliability-test-team
environment: staging-reliability
purpose: Verify dependency timeout without cross-run contamination

isolation:
  tenant_id: rel-env-r004-r02
  namespace: reliability-r004-r02
  database_schema: run_r02
  queue_prefix: rel-r004-r02
  cache_prefix: rel-r004-r02:
  object_prefix: reliability/REL-ENV-ISOLATION-004/R02/

resources:
  cpu_limit: "4"
  memory_limit: "8Gi"
  max_concurrency: 200
  network_scope: test-namespace-only

data:
  source: synthetic-fixture
  seed_version: orders-fixture-v3
  reset_strategy: recreate-schema
  contains_sensitive_data: false
  retention_hours: 24

fault:
  target: inventory-simulator
  type: timeout
  scope: tenant-only
  duration_minutes: 3

evidence:
  metrics_label: run_id
  log_field: run_id
  trace_attribute: experiment.run_id
  reconciliation_required: true

lifecycle:
  allocated_at: null
  started_at: null
  recovered_at: null
  teardown_at: null

cleanup:
  delete_workloads: true
  delete_schema: true
  delete_queue_prefix: true
  delete_cache_prefix: true
  delete_object_prefix: true
  preserve_evidence: true
~~~

Các trường và giá trị chỉ minh họa. Hệ thống thực tế cần dùng tên resource hợp lệ, chính sách quota và retention được phê duyệt. Không đưa credential vào manifest; chỉ tham chiếu đến secret đã được cấp quyền.

## 14. Tiêu chí đạt cho một bài kiểm tra cô lập

Có thể xem việc cô lập đạt yêu cầu khi:

- Mỗi run có Experiment ID và Run ID duy nhất.
- Mọi tài nguyên có owner và phạm vi rõ ràng.
- Run không đọc hoặc sửa dữ liệu của run khác nếu không được thiết kế chia sẻ.
- Queue, cache, object storage và log có thể phân biệt theo run.
- Resource contention nằm trong giới hạn hoặc được ghi nhận là biến thử.
- Fault injection chỉ tác động đến target đã định.
- Cleanup không xóa hoặc sửa tài nguyên của owner khác.
- Dữ liệu và bằng chứng cần thiết được giữ đến khi hoàn tất phân tích.
- Sau teardown không còn workload, rule, secret hoặc dữ liệu tạm ngoài chính sách retention.
- Có thể tái tạo trạng thái ban đầu cho lần chạy tiếp theo.

Nếu thí nghiệm cố ý kiểm tra tài nguyên dùng chung, tiêu chí cần chuyển thành: shared resource được khai báo, tải và quyền truy cập được kiểm soát, mọi run được nhận diện, và tác động ngoài phạm vi được ngăn chặn. Không đánh giá một thí nghiệm chia sẻ có chủ đích là thất bại chỉ vì nó không tách database; phải xét mục tiêu thực tế của bài test.

## 15. Những sai lầm thường gặp

- **Chỉ tách namespace ứng dụng:** database, queue, cache hoặc object storage vẫn dùng chung và có thể nhiễm chéo.
- **Dùng chung test account:** một run đổi trạng thái account làm run khác thất bại.
- **Chỉ lọc dữ liệu ở UI:** backend, worker, scheduled job hoặc cleanup có thể truy cập ngoài tenant scope.
- **Dựa vào rollback transaction để dọn mọi side effect:** message, webhook, cache và hệ thống ngoài không tự rollback theo database.
- **Dùng chung queue mà không gắn run ID:** consumer có thể nhận message của phiên khác.
- **Cleanup theo prefix quá rộng:** thao tác xóa có thể tác động tài nguyên của run khác.
- **Không quản lý trạng thái giữa các lần lặp:** circuit breaker, cache, backlog hoặc replica lag còn sót lại.
- **Không giới hạn resource quota:** một load test có thể làm nhiễu hoặc gây outage cho môi trường dùng chung.
- **Cho rằng staging luôn an toàn:** staging có thể kết nối đến dịch vụ thật hoặc chia sẻ tài nguyên với nhóm khác.
- **Xóa bằng chứng quá sớm:** dữ liệu đã bị dọn trước khi hoàn tất đối soát và phân tích.
- **Giữ dữ liệu tạm quá lâu:** resource rác làm tăng chi phí, tạo xung đột và ảnh hưởng run sau.
- **Không phân biệt chia sẻ có chủ đích với nhiễm chéo:** dùng chung dependency có thể là mục tiêu thử nghiệm, nhưng phải được ghi trong thiết kế.

## 16. Checklist trước và sau mỗi phiên thử nghiệm

- [ ] Experiment ID và Run ID duy nhất đã được tạo.
- [ ] Owner, môi trường và phạm vi tài nguyên đã được xác định.
- [ ] Workload, tenant, database/schema, queue, cache và object storage có ranh giới rõ.
- [ ] Quyền truy cập tuân theo phạm vi tối thiểu cần thiết.
- [ ] Dữ liệu seed/snapshot có phiên bản và có thể đối soát.
- [ ] Không có credential hoặc dữ liệu nhạy cảm ngoài chính sách.
- [ ] Resource quota, concurrency và fault scope đã được cấu hình.
- [ ] Metrics, logs và traces gắn được với Run ID.
- [ ] Preflight xác minh không có trạng thái sót lại hoặc nhiễm chéo.
- [ ] Trong thí nghiệm, fault injection chỉ tác động đúng target.
- [ ] Sau thí nghiệm, backlog, transaction và consistency đã được xác minh.
- [ ] Evidence được lưu trước khi teardown.
- [ ] Cleanup chỉ xóa tài nguyên của đúng run.
- [ ] Teardown đã được xác minh và tài nguyên còn giữ có retention rõ.
- [ ] Kết luận nêu rõ tài nguyên nào dùng riêng, tài nguyên nào cố ý dùng chung.

## 17. Ghi nhớ

Cô lập môi trường và dữ liệu giúp mỗi phiên thử nghiệm có trạng thái đầu vào xác định, có thể lặp lại và không làm sai lệch kết quả của phiên khác. Ranh giới cần bao phủ workload, tài nguyên tính toán, network, database, queue, cache, object storage, dữ liệu và quyền truy cập. Run ID, manifest, seed version và cleanup có owner giúp truy vết toàn bộ vòng đời.

Không phải mọi tài nguyên đều phải tách riêng: một số thí nghiệm cần kiểm tra hành vi khi nhiều phiên hoặc tenant cùng dùng dependency. Điều quan trọng là xác định rõ tài nguyên nào được chia sẻ, giới hạn tác động, thu thập bằng chứng và ngăn nhiễm chéo ngoài thiết kế. Một phiên chỉ được xem là hoàn tất khi đã xác minh phục hồi, lưu bằng chứng và kiểm tra cleanup theo chính sách.
