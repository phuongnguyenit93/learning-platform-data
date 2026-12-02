# Làm nóng bộ nhớ đệm, kết nối và tài nguyên trước khi nhận tải

Một ứng dụng vừa khởi động có thể chưa đạt hiệu năng ổn định. Bộ nhớ đệm còn trống, connection pool chưa mở đủ kết nối, runtime chưa biên dịch các đoạn mã thường dùng, thread pool chưa có worker hoặc chỉ mục tìm kiếm chưa được nạp. Nếu hệ thống chuyển toàn bộ lưu lượng đến instance ngay lúc đó, request đầu tiên có thể chậm, timeout hoặc tạo tải đột biến lên database và các dịch vụ phụ thuộc.

Warm-up là quá trình chuẩn bị những thành phần cần thiết trước khi một instance nhận tải phục vụ. Trong **DEVOPS_DEPLOYMENT_FUNDAMENTALS**, warm-up nối giai đoạn khởi động ứng dụng với readiness gate và điều phối lưu lượng. Mục tiêu là để instance bắt đầu phục vụ ở trạng thái có thể dự đoán, không làm ảnh hưởng đến instance đang chạy và không tạo thêm rủi ro cho dependency dùng chung.

## 1. Cold start và warm-up

**Cold start** là trạng thái khởi đầu khi một tiến trình hoặc instance chưa có trạng thái runtime cần thiết để phục vụ ổn định. Tùy ứng dụng, cold start có thể bao gồm:

- Nạp thư viện, module, class và cấu hình.
- Khởi tạo runtime, JIT compiler hoặc framework.
- Tạo thread pool và worker.
- Mở kết nối database, cache, message broker và dịch vụ bên ngoài.
- Nạp dữ liệu tham chiếu, metadata hoặc chỉ mục vào bộ nhớ.
- Làm nóng cache cục bộ và cache dùng chung.
- Khởi tạo TLS session, DNS cache hoặc connection reuse.
- Nạp model, rule set hoặc tài nguyên lớn khác.

Cold start không nhất thiết là lỗi. Nó là trạng thái tự nhiên của một instance mới. Vấn đề xảy ra khi hệ thống coi instance vừa khởi động là đã sẵn sàng nhận tải lớn trong khi các thành phần quan trọng còn đang khởi tạo.

**Warm-up** là tập thao tác có kiểm soát để đưa các thành phần cần thiết đến trạng thái hoạt động phù hợp. Warm-up có thể chạy tự động trong quá trình startup, được kích hoạt bởi pipeline, hoặc diễn ra sau khi instance được tạo nhưng trước khi nhận traffic người dùng.

Cần phân biệt warm-up với readiness:

- Warm-up thực hiện công việc chuẩn bị, ví dụ mở kết nối, nạp cache và chạy request thử.
- Readiness đánh giá instance đã đủ điều kiện nhận request mới hay chưa.
- Routing quyết định instance nào thực sự nhận traffic.
- Monitoring xác nhận hiệu năng và hành vi sau khi traffic bắt đầu.

Warm-up thành công là một đầu vào cho readiness, nhưng không thay thế readiness probe hoặc kiểm tra ở cấp release.

## 2. Vì sao cần làm nóng trước khi nhận tải?

### Giảm độ trễ ở những request đầu tiên

Khi cache chưa có dữ liệu, request phải đọc từ nguồn gốc như database hoặc dịch vụ bên ngoài. Khi connection pool chưa được tạo, request đầu tiên có thể phải trả thêm chi phí thiết lập kết nối và TLS handshake. Runtime có thể cần biên dịch hoặc tối ưu mã trong lúc xử lý request thật. Những chi phí này làm p95 hoặc p99 latency tăng mạnh ở giai đoạn đầu.

### Tránh dồn tải lên dependency

Nếu nhiều instance mới cùng khởi động và đồng loạt nạp dữ liệu, database hoặc cache server có thể nhận một lượng truy vấn lớn trong thời gian ngắn. Warm-up có giới hạn concurrency, chia theo đợt và có backoff giúp phân tán tải.

### Giữ hiệu năng nhất quán khi rollout

Trong rolling update hoặc autoscaling, instance mới có thể có trạng thái cache và runtime khác với instance đang phục vụ. Warm-up giúp giảm chênh lệch trước khi bộ định tuyến chuyển request đến instance mới.

### Giảm lỗi do tài nguyên chưa sẵn sàng

Một ứng dụng có thể mở cổng HTTP trước khi connection pool, local index hoặc worker được tạo xong. Warm-up và readiness gate giúp ngăn request đi vào một instance chưa đáp ứng được hợp đồng phục vụ.

### Hỗ trợ dự đoán capacity

Nếu thời gian warm-up được đo và quản lý, đội vận hành có thể ước lượng thời gian từ lúc tạo instance đến lúc nó đóng góp capacity. Điều này quan trọng khi autoscaler cần phản ứng với tải tăng nhanh.

## 3. Những thành phần thường cần warm-up

Không phải mọi ứng dụng đều cần làm nóng tất cả thành phần. Hãy xác định những thao tác có ảnh hưởng đáng kể đến latency, throughput, tính đúng đắn hoặc khả năng phục vụ.

| Thành phần | Trạng thái lạnh | Công việc warm-up thường gặp |
|---|---|---|
| Cache ứng dụng | Chưa có key hoặc dữ liệu tham chiếu | Nạp tập dữ liệu thường dùng, xác minh TTL và version |
| Connection pool | Chưa có kết nối hoặc chỉ có kết nối tối thiểu | Tạo kết nối theo nhu cầu, kiểm tra xác thực và TLS |
| Runtime/JIT | Mã chưa được thực thi hoặc tối ưu | Chạy đường đi đại diện để runtime thực hiện tối ưu |
| Thread/worker pool | Worker chưa tạo hoặc chưa hoạt động | Khởi tạo worker, kiểm tra queue và concurrency |
| Local index | Chỉ mục chưa nạp vào bộ nhớ | Mở index, xác minh version và thực hiện truy vấn mẫu |
| DNS/TLS/client | Cache DNS trống, chưa có session | Phân giải endpoint và tạo kết nối thử |
| Model/rule set | Model hoặc bộ quy tắc chưa được nạp | Nạp tài nguyên, kiểm tra checksum và chạy inference/test mẫu |
| File/system cache | Trang dữ liệu chưa nằm trong cache | Đọc trước các tệp hoặc vùng dữ liệu cần thiết |

### Cache

Cache có thể nằm trong bộ nhớ của từng instance, trong Redis hoặc một dịch vụ cache dùng chung. Warm-up cache cục bộ thường cần thực hiện trên từng instance; warm-up cache dùng chung cần tránh nhiều instance cùng nạp một tập key giống nhau.

Cần xác định key nào đáng làm nóng dựa trên tần suất truy cập, chi phí tính toán và mức độ mới của dữ liệu. Nạp toàn bộ dữ liệu chỉ vì có thể làm được thường tốn thời gian và bộ nhớ, đồng thời tạo tải không cần thiết.

### Connection pool

Connection pool giúp tái sử dụng kết nối thay vì thiết lập kết nối mới cho từng request. Khi warm-up, có thể tạo một số kết nối ban đầu, xác minh xác thực và thực hiện truy vấn nhẹ. Không nên mở tối đa số kết nối ngay lập tức nếu database có giới hạn connection hoặc nhiều replica đang khởi động cùng lúc.

### Runtime và JIT

Một số runtime biên dịch hoặc tối ưu mã sau khi chương trình đã chạy. Những đường đi được thực thi thường xuyên có thể có hiệu năng tốt hơn sau một thời gian. Warm-up bằng request đại diện có thể giúp runtime bắt đầu tối ưu trước khi traffic lớn đến.

Hiệu quả phụ thuộc runtime, workload và cách tối ưu. Không phải ứng dụng nào cũng có JIT, và việc chạy vài request thử không bảo đảm mọi đường đi đã được tối ưu. Cần đo thực tế thay vì giả định warm-up luôn làm tăng hiệu năng.

### Thread pool và worker

Một số framework tạo worker lười khi có công việc đầu tiên. Việc khởi tạo worker trước giúp tránh chi phí tạo thread hoặc tải module vào thời điểm request thật đến. Tuy nhiên, tạo quá nhiều worker có thể làm tăng memory footprint và contention.

### Index, model và dữ liệu tham chiếu

Ứng dụng tìm kiếm có thể cần mở index và nạp metadata; dịch vụ machine learning có thể cần tải model; dịch vụ định giá có thể cần nạp bảng quy tắc. Cần xác minh version, checksum, kích thước và tính toàn vẹn trước khi đưa instance vào phục vụ.

## 4. Thiết kế trình tự warm-up

Warm-up nên diễn ra theo thứ tự phụ thuộc. Không nên nạp cache trước khi biết schema hoặc version của dữ liệu tương thích; không nên chạy truy vấn nghiệp vụ trước khi xác thực connection pool; không nên công bố instance trước khi các thành phần bắt buộc đã hoàn tất.

Một trình tự tổng quát:

~~~mermaid
flowchart TD
    A[Tạo instance] --> B[Nạp cấu hình và identity]
    B --> C[Khởi tạo runtime và framework]
    C --> D[Mở kết nối dependency]
    D --> E[Kiểm tra schema và version]
    E --> F[Nạp cache/index/model cần thiết]
    F --> G[Chạy warm-up request đại diện]
    G --> H[Kiểm tra tài nguyên và trạng thái]
    H --> I{Warm-up đạt?}
    I -->|Không| J[Giữ Not Ready và điều tra]
    I -->|Đạt| K[Readiness gate]
    K --> L[Publish endpoint]
    L --> M[Nhận traffic theo rollout policy]
~~~

### Bước 1: Nạp cấu hình và identity

Ứng dụng cần có endpoint, timeout, credential reference và quyền truy cập trước khi kết nối dependency. Cấu hình phải được validate để tránh khởi tạo với giá trị sai.

### Bước 2: Khởi tạo runtime

Nạp framework, module, serializer, route và các thành phần nội bộ. Những lỗi khởi tạo cơ bản nên được phát hiện ở giai đoạn này.

### Bước 3: Kết nối dependency

Tạo kết nối ban đầu đến database, cache, broker hoặc dịch vụ thiết yếu. Kiểm tra quyền và protocol bằng thao tác nhẹ, có timeout.

### Bước 4: Nạp dữ liệu cần thiết

Nạp cache, index, model hoặc rule set theo version. Chỉ tải phần dữ liệu cần cho chức năng sẽ phục vụ.

### Bước 5: Chạy request warm-up

Thực hiện một số thao tác đại diện để khởi tạo đường xử lý thường dùng. Request cần an toàn, có giới hạn và không gây tác dụng phụ nghiệp vụ.

### Bước 6: Đánh giá readiness

Kiểm tra những điều kiện cần thiết để phục vụ. Khi đạt, đánh dấu instance Ready và chờ hệ thống định tuyến cập nhật endpoint.

## 5. Warm-up cache có kiểm soát

Cache giúp giảm độ trễ và tải lên nguồn dữ liệu, nhưng warm-up cache có thể tạo tải lớn nếu thiết kế không đúng.

### Chọn dữ liệu cần nạp

Ưu tiên các nhóm dữ liệu:

- Có tần suất truy cập cao.
- Có chi phí truy vấn hoặc tính toán lớn.
- Ít thay đổi trong khoảng thời gian warm-up.
- Cần thiết cho luồng nghiệp vụ chính.
- Có thể nạp với chi phí và bộ nhớ dự đoán được.

Không nhất thiết nạp mọi key. Có thể dùng thống kê truy cập, danh sách key quan trọng, mẫu dữ liệu đại diện hoặc chiến lược lazy loading cho phần còn lại.

### Chống cache stampede

Nếu nhiều replica cùng khởi động và cùng yêu cầu một key chưa có trong cache, chúng có thể đồng loạt truy vấn nguồn gốc. Đây là cache stampede. Một số biện pháp:

- Dùng single-flight hoặc request coalescing để hợp nhất các lần tải cùng key.
- Giới hạn concurrency khi nạp cache.
- Chia warm-up theo batch và có khoảng nghỉ.
- Dùng jitter để các instance không bắt đầu cùng thời điểm.
- Dùng stale-while-revalidate nếu nghiệp vụ cho phép dùng dữ liệu cũ trong thời gian làm mới.
- Áp dụng backoff khi nguồn gốc trả lỗi hoặc bị throttling.

### Quản lý TTL và invalidation

Warm-up không nên nạp dữ liệu đã lỗi thời mà không có quy tắc. Cần kiểm tra TTL, version và cơ chế invalidation. Nếu cache được nạp từ snapshot, snapshot cần có timestamp hoặc revision để ứng dụng biết dữ liệu có còn phù hợp hay không.

Khi release thay đổi schema hoặc cách diễn giải cache value, nên có version namespace hoặc cơ chế tương thích để hai phiên bản ứng dụng cùng tồn tại trong rollout không đọc nhầm định dạng.

### Cache cục bộ và cache dùng chung

Cache cục bộ thuộc từng instance, nên mỗi replica có thể phải tự nạp. Cache dùng chung như Redis chỉ cần một lần nạp cho cả nhóm, nhưng cần phối hợp để tránh nhiều instance tranh nhau ghi cùng dữ liệu. Hai loại cache có thể được dùng đồng thời với chính sách đồng bộ rõ ràng.

## 6. Warm-up connection pool và client

Kết nối đến dependency có chi phí: DNS lookup, TCP handshake, TLS handshake, xác thực và thiết lập session. Nếu tất cả request đầu tiên đều phải làm các bước này, độ trễ ban đầu có thể tăng.

### Connection pool

Một chiến lược warm-up an toàn có thể:

1. Khởi tạo pool với min idle nhỏ.
2. Mở một số kết nối thử theo giới hạn.
3. Xác thực credential và TLS.
4. Chạy truy vấn nhẹ hoặc health operation.
5. Tăng pool theo nhu cầu và chính sách max size.
6. Theo dõi thời gian lấy connection, số connection idle/active và lỗi tạo kết nối.

Không nên đặt min pool bằng max pool cho mọi replica nếu database không đủ capacity. Ví dụ, 20 replica cùng tạo 30 kết nối sẽ tạo 600 kết nối ngay cả khi lưu lượng ban đầu thấp. Hãy tính tổng kết nối tối đa của mọi workload và giới hạn của database.

### HTTP/gRPC client

Client kết nối đến dịch vụ khác có thể cần warm-up DNS, TLS session, HTTP connection pool hoặc HTTP/2 channel. Có thể gửi request kiểm tra an toàn để tạo connection và xác minh endpoint.

Cần giữ đúng hostname và TLS validation. Không tắt xác minh certificate chỉ để warm-up thành công. Nếu DNS có TTL ngắn hoặc endpoint thay đổi theo vùng, cần theo dõi khả năng refresh DNS và tái tạo connection.

### Message broker

Worker có thể cần tạo channel, xác thực, khai báo subscription hoặc xác nhận quyền consume. Warm-up cần tránh ack message nghiệp vụ hoặc tạo message giả vào topic thật. Có thể dùng health operation, queue thử nghiệm hoặc cơ chế kiểm tra metadata riêng.

## 7. Warm-up runtime, thread pool và đường xử lý

Một số chi phí chỉ xuất hiện khi một đường xử lý được thực thi lần đầu:

- Nạp class/module hoặc tạo serializer.
- Tạo thread và worker.
- Compile template hoặc query plan.
- JIT compile các đoạn mã thường dùng.
- Nạp model hoặc rule set vào bộ nhớ.
- Tạo cấu trúc dữ liệu và index cục bộ.

Warm-up request nên đại diện cho đường xử lý thường gặp nhưng phải an toàn. Ví dụ, một API tính giá có thể chạy phép tính với dữ liệu fixture; một dịch vụ tìm kiếm có thể chạy truy vấn mẫu trên index; một dịch vụ chuyển đổi ảnh có thể xử lý một ảnh mẫu không chứa dữ liệu người dùng.

Không nên dùng request tạo thanh toán, gửi email thật, phát message nghiệp vụ hoặc thay đổi dữ liệu production chỉ để làm nóng runtime. Nếu cần kiểm tra write path, dùng transaction có rollback, sandbox hoặc fixture được cô lập và có cơ chế xác minh không để lại tác dụng phụ.

### Warm-up không bảo đảm hiệu năng cho mọi workload

JIT và cache phụ thuộc mẫu truy cập. Nếu request warm-up không đại diện, runtime có thể tối ưu một đường hiếm gặp trong khi đường chính vẫn lạnh. Nên chọn mẫu theo telemetry thực tế và kiểm tra tác động sau khi nhận tải.

Đối với một số runtime, warm-up quá nhiều có thể tiêu thụ CPU và làm tăng thời gian startup. Cần cân bằng chi phí chuẩn bị với lợi ích latency.

## 8. Điều phối warm-up khi nhiều replica khởi động

Trong rolling update hoặc autoscaling, nhiều replica có thể được tạo cùng lúc. Nếu mỗi replica tự nạp cùng dữ liệu, tạo cùng số kết nối và chạy cùng bộ request, hệ thống phụ thuộc có thể bị quá tải.

Các biện pháp điều phối:

- Giới hạn số instance warm-up đồng thời.
- Thêm jitter vào thời điểm bắt đầu.
- Chia dữ liệu thành batch nhỏ.
- Dùng rate limit hoặc semaphore cho tác vụ warm-up.
- Ưu tiên warm-up theo vùng hoặc nhóm instance.
- Theo dõi tải dependency và dừng warm-up khi vượt ngưỡng.
- Tránh warm-up lại toàn bộ dữ liệu khi chỉ cần refresh một phần.

Một controller hoặc pipeline có thể điều phối warm-up theo từng nhóm. Tuy nhiên, ứng dụng vẫn cần tự bảo vệ vì instance có thể được tạo bởi autoscaler, node recovery hoặc thao tác thủ công ngoài pipeline.

### Warm-up theo vùng

Trong hệ thống nhiều vùng, nên làm nóng instance theo từng vùng để tránh dồn kết nối về một dependency tập trung. Nếu dữ liệu hoặc cache có locality theo vùng, warm-up nên lấy từ endpoint gần nhất hoặc replica phù hợp.

## 9. Warm-up và readiness gate

Readiness gate nên phản ánh trạng thái cần thiết sau warm-up. Có thể mô hình hóa một số điều kiện:

- Startup hoàn tất.
- Cấu hình hợp lệ.
- Connection pool tối thiểu đã sẵn sàng.
- Cache/index/model bắt buộc đã nạp hoặc có fallback hợp lệ.
- Warm-up request hoàn tất.
- Tài nguyên không vượt ngưỡng cạn kiệt.
- Ứng dụng không ở trạng thái maintenance hoặc draining.

Không nên đòi hỏi mọi cache phải đầy hoặc mọi connection pool đạt max size trước khi Ready. Điều đó có thể kéo dài startup và tạo tải không cần thiết. Chỉ những thành phần thiết yếu cho khả năng phục vụ mới nên là gate bắt buộc.

### Phân biệt startup probe và readiness probe

Startup probe cho phép ứng dụng có đủ thời gian hoàn tất khởi tạo. Readiness probe xác định ứng dụng có nhận request mới được hay không. Nếu warm-up là một phần của startup, readiness nên giữ false cho đến khi warm-up thiết yếu hoàn tất.

Nếu warm-up tiếp tục diễn ra nền sau khi instance đã Ready, cần xác định rõ phần chức năng nào đã đủ điều kiện phục vụ và phần nào còn ở chế độ degraded. Không nên đánh dấu Ready cho toàn bộ API nếu các endpoint chính vẫn cần dữ liệu chưa nạp.

## 10. Warm-up trong rolling update, canary và autoscaling

### Rolling update

Trong rolling update, instance mới được khởi động và warm-up trước khi instance cũ bị loại khỏi pool. Chính sách maxSurge và maxUnavailable phải tính đến thời gian warm-up và capacity bổ sung. Nếu warm-up kéo dài, rollout có thể bị đình trệ; pipeline cần có timeout và thu thập bằng chứng.

### Canary

Canary nên hoàn tất warm-up trước khi nhận traffic người dùng. Sau đó chuyển một tỷ lệ nhỏ traffic và quan sát hiệu năng. Warm-up chỉ xác nhận trạng thái ban đầu; canary mới kiểm chứng hành vi với request thật.

### Blue-green

Môi trường green cần được warm-up trong khi blue tiếp tục phục vụ. Trước cutover, xác minh cache, connection, index và các dependency của green. Sau cutover, giữ blue trong cửa sổ rollback nếu dữ liệu và schema tương thích.

### Autoscaling

Instance do autoscaler tạo ra thường xuất hiện khi tải đã tăng. Nếu thời gian warm-up dài, capacity mới có thể đến quá muộn. Cần tính warm-up duration vào scaling policy:

- Duy trì một mức capacity dự phòng.
- Scale sớm dựa trên tín hiệu dự báo hoặc queue depth.
- Giảm thời gian khởi động bằng image nhỏ và cache layer phù hợp.
- Giữ pool hoặc cache dùng chung khi kiến trúc cho phép.
- Dùng readiness để instance chưa warm-up không nhận traffic.
- Tránh scale-out quá nhiều làm dependency bị quá tải bởi warm-up.

## 11. Warm-up an toàn: giới hạn tác dụng phụ và tài nguyên

Warm-up có thể tự tạo sự cố nếu nó tiêu thụ quá nhiều tài nguyên hoặc tác động vào hệ thống thật.

### Bảo vệ dependency

- Đặt timeout cho mọi thao tác warm-up.
- Giới hạn concurrency và số lần retry.
- Dùng backoff có jitter khi dependency lỗi.
- Dừng hoặc giảm tốc warm-up khi database, cache hoặc broker quá tải.
- Không retry vô hạn.
- Không thực hiện migration nặng trên mọi replica.
- Tránh tải dữ liệu trùng lặp nếu có thể chia sẻ snapshot hoặc cache dùng chung.

### Bảo vệ dữ liệu và nghiệp vụ

- Dùng fixture hoặc dữ liệu thử nghiệm được phép.
- Không gửi email, SMS, webhook hoặc thanh toán thật.
- Không tạo message nghiệp vụ không thể phân biệt với message thật.
- Nếu cần kiểm tra ghi, dùng sandbox, transaction rollback hoặc vùng dữ liệu cô lập.
- Đảm bảo thao tác warm-up idempotent nếu có thể được chạy lại.
- Gắn nhãn telemetry để phân biệt warm-up request với traffic người dùng.

### Bảo vệ tài nguyên instance

Warm-up có thể làm CPU và memory tăng cao. Cần theo dõi:

- CPU usage và throttling.
- Memory resident set, heap và garbage collection.
- Số thread và worker.
- Connection count và pool wait time.
- Cache size, hit ratio và eviction.
- Startup duration và warm-up duration.

Nếu warm-up làm instance chạm memory limit hoặc gây OOM, tăng thời gian chờ readiness không giải quyết được nguyên nhân. Cần tối ưu dữ liệu nạp, batch size, concurrency hoặc resource request/limit.

## 12. Quan sát và đo hiệu quả warm-up

Cần có số liệu để biết warm-up có thực sự cải thiện trải nghiệm hay chỉ kéo dài startup.

Các metric hữu ích:

| Metric | Ý nghĩa |
|---|---|
| startup_duration_seconds | Thời gian từ process start đến startup hoàn tất |
| warmup_duration_seconds | Thời gian thực hiện các bước warm-up |
| readiness_delay_seconds | Thời gian từ start đến khi instance Ready |
| cache_warmup_items_total | Số key hoặc item đã nạp |
| cache_hit_ratio | Tỷ lệ truy cập cache thành công |
| connection_pool_ready | Số kết nối đã sẵn sàng trong pool |
| connection_acquire_latency | Thời gian chờ lấy connection |
| warmup_failures_total | Số lần warm-up thất bại theo loại bước |
| warmup_concurrency | Số tác vụ warm-up đang chạy đồng thời |

Nên gắn nhãn service, release, environment, region và instance. Không đưa secret, dữ liệu cá nhân hoặc giá trị key nhạy cảm vào label.

So sánh trước và sau warm-up bằng các chỉ số:

- p50, p95 và p99 latency trong giai đoạn đầu.
- Error rate và timeout ở request đầu tiên.
- Thời gian đến request thành công đầu tiên.
- Tải database/cache trong giai đoạn startup.
- Tổng thời gian từ scale request đến khi instance đóng góp capacity.
- Chi phí CPU/memory và thời gian khởi động.

Một warm-up tốt không chỉ làm request đầu tiên nhanh hơn; nó cần cải thiện hiệu năng mà không làm tăng quá mức thời gian scale, chi phí hoặc tải dependency.

## 13. Ví dụ cấu hình warm-up cho orders-api

Giả sử orders-api chạy trên Kubernetes, phụ thuộc PostgreSQL, Redis và một dịch vụ tính giá. Khi khởi động, ứng dụng cần tạo connection pool, nạp bảng quy tắc giá và làm nóng một nhóm cache quan trọng.

Manifest minh họa:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
spec:
  replicas: 3
  minReadySeconds: 15
  strategy:
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: orders-api
  template:
    metadata:
      labels:
        app: orders-api
    spec:
      containers:
        - name: orders-api
          image: registry.example/orders-api:2.4.0
          ports:
            - name: http
              containerPort: 8080
          env:
            - name: WARMUP_ENABLED
              value: "true"
            - name: WARMUP_MAX_CONCURRENCY
              value: "2"
            - name: WARMUP_TIMEOUT_SECONDS
              value: "90"
          startupProbe:
            httpGet:
              path: /health/startup
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 30
          readinessProbe:
            httpGet:
              path: /health/ready
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 3
          livenessProbe:
            httpGet:
              path: /health/live
              port: http
            periodSeconds: 10
            timeoutSeconds: 2
            failureThreshold: 3
~~~

Cấu hình này chỉ minh họa cơ chế. Ứng dụng phải thực hiện warm-up nội bộ và chỉ trả readiness thành công khi các bước bắt buộc đạt. Startup probe cho phép thời gian khởi động dài; readiness ngăn instance chưa sẵn sàng nhận traffic; liveness kiểm tra process có còn tiến triển.

Một trình tự thực tế:

1. Đọc cấu hình và xác minh workload identity.
2. Tạo connection pool PostgreSQL với số kết nối ban đầu giới hạn.
3. Kiểm tra Redis và nạp tập key ưu tiên theo batch.
4. Nạp version của bảng quy tắc giá và xác minh checksum.
5. Chạy phép tính giá với fixture không tạo giao dịch.
6. Ghi warm-up completion metric và chuyển readiness sang true.
7. Chờ endpoint được publish, sau đó nhận traffic theo rollout policy.

Nếu Redis lỗi nhưng ứng dụng có fallback và cache không bắt buộc cho mọi request, warm-up có thể đánh dấu phần cache là degraded và vẫn cho phép readiness theo hợp đồng dịch vụ. Nếu PostgreSQL là dependency bắt buộc, instance không nên Ready khi connection pool không thể sử dụng.

## 14. Khi warm-up thất bại hoặc kéo dài

Warm-up thất bại cần được phân loại theo bước, thay vì chỉ báo một trạng thái chung.

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| Kết nối database chậm | DNS, TLS, auth hoặc database quá tải | Kiểm tra latency từng bước, giảm concurrency |
| Cache nạp rất lâu | Tập key quá lớn hoặc nguồn gốc chậm | Giảm phạm vi, chia batch, ưu tiên key quan trọng |
| OOM khi nạp index/model | Dữ liệu quá lớn hoặc memory limit thấp | Dùng lazy loading, chia partition hoặc điều chỉnh tài nguyên |
| JIT warm-up không cải thiện | Request mẫu không đại diện | Chọn lại workload mẫu và đo lại |
| Nhiều replica warm-up đồng thời | Autoscaling hoặc rollout không được điều phối | Giới hạn concurrency, thêm jitter |
| Readiness không đạt dù warm-up xong | Probe sai path/port hoặc state không được cập nhật | Kiểm tra endpoint và trạng thái ứng dụng |
| Warm-up liên tục retry | Dependency lỗi hoặc retry policy thiếu giới hạn | Dùng backoff, timeout và dừng có kiểm soát |

Quy trình điều tra:

1. Xác định bước warm-up cuối cùng đã hoàn tất.
2. Đọc log và metric theo instance/release.
3. Kiểm tra timeout, retry và dependency tương ứng.
4. Xác minh resource pressure và giới hạn của container.
5. Kiểm tra dữ liệu hoặc version được nạp.
6. Quyết định retry có giới hạn, giảm phạm vi warm-up hoặc giữ instance Not Ready.
7. Chỉ tiếp tục rollout sau khi nguyên nhân đã được xử lý và readiness đạt.

Không nên đánh dấu Ready bằng tay để vượt qua warm-up bị lỗi. Nếu một bước không thiết yếu, hãy xác định rõ chức năng nào có thể chạy degraded và thể hiện điều đó trong hợp đồng readiness.

## 15. Những lỗi thiết kế thường gặp

- **Cho nhận traffic ngay sau khi process start:** request đầu tiên chịu chi phí khởi tạo và có thể timeout.
- **Warm-up toàn bộ dữ liệu:** startup kéo dài, memory tăng và nguồn gốc bị quá tải.
- **Mọi replica cùng nạp cache:** tạo cache stampede và connection spike.
- **Warm-up không có timeout:** instance có thể chờ vô hạn và làm rollout đình trệ.
- **Retry liên tục khi dependency lỗi:** tăng tải đúng lúc hệ thống đang yếu.
- **Dùng thao tác nghiệp vụ thật làm warm-up:** tạo giao dịch, gửi thông báo hoặc phát message không mong muốn.
- **Không version hóa cache/index/model:** instance mới có thể nạp dữ liệu không tương thích với release.
- **Readiness chỉ kiểm tra HTTP listener:** bỏ qua cache, connection hoặc dữ liệu bắt buộc.
- **Liveness kiểm tra dependency:** lỗi ngoài gây restart hàng loạt.
- **Không tính warm-up vào autoscaling:** capacity mới đến sau khi tải đã tăng.
- **Không đo hiệu quả:** không biết warm-up có cải thiện latency hay chỉ làm startup chậm hơn.
- **Không có cơ chế degraded mode:** một thành phần phụ lỗi khiến toàn bộ dịch vụ không thể nhận traffic.

## 16. Checklist trước khi cho instance nhận tải

### Thiết kế warm-up

- [ ] Đã xác định thành phần nào cần warm-up và lý do.
- [ ] Có thứ tự khởi tạo theo dependency.
- [ ] Dữ liệu cache/index/model có version và cách xác minh.
- [ ] Warm-up request an toàn, không tạo tác dụng phụ nghiệp vụ.
- [ ] Có timeout, retry giới hạn, backoff và concurrency limit.
- [ ] Có cơ chế chống cache stampede và tránh tải đồng loạt.

### Tài nguyên và dependency

- [ ] Connection pool phù hợp với giới hạn tổng của database.
- [ ] DNS, TLS, identity và quyền dependency được xác minh.
- [ ] CPU/memory đủ cho warm-up mà không gây OOM hoặc throttling kéo dài.
- [ ] Cache có TTL, invalidation và fallback phù hợp.
- [ ] Worker, broker và index đã ở trạng thái cần thiết cho workload.

### Readiness và rollout

- [ ] Startup probe cho phép thời gian khởi tạo hợp lý.
- [ ] Readiness chỉ đạt sau khi các thành phần thiết yếu sẵn sàng.
- [ ] Liveness kiểm tra process, không tạo restart dây chuyền do dependency.
- [ ] Instance chưa Ready không nhận traffic.
- [ ] Rolling/canary/blue-green tính đến warm-up duration và capacity.
- [ ] Có timeout và cách dừng rollout khi warm-up thất bại.

### Quan sát

- [ ] Ghi startup duration, warm-up duration và readiness delay.
- [ ] Theo dõi cache hit ratio, pool wait time và warm-up failures.
- [ ] Phân biệt warm-up request với traffic người dùng.
- [ ] Có dashboard theo release và instance.
- [ ] Đo latency/error rate sau khi instance bắt đầu nhận tải.

## Kết luận

Warm-up chuẩn bị cache, connection pool, runtime, worker và dữ liệu cần thiết trước khi instance nhận tải. Quy trình này cần có thứ tự, giới hạn tài nguyên, timeout và kiểm soát tác dụng phụ. Readiness gate xác nhận những thành phần thiết yếu đã sẵn sàng; routing chỉ đưa instance vào phục vụ sau khi trạng thái được cập nhật.

Khi warm-up được tích hợp với rolling update, canary và autoscaling, instance mới có thể đóng góp capacity mà không tạo cú sốc lên dependency hoặc làm tăng lỗi ở những request đầu tiên. Hiệu quả cần được đo bằng thời gian sẵn sàng, latency, error rate và chi phí tài nguyên để bảo đảm phần chuẩn bị thực sự cải thiện chất lượng phát hành.

