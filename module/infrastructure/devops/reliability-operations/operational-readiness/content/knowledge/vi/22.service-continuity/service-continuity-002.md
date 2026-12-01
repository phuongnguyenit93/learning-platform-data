# Phân biệt khôi phục từng thành phần với phục hồi hành trình nghiệp vụ

Sau một sự cố production, dashboard có thể chuyển xanh khi database đã nhận kết nối, pod đã chạy, queue đã có consumer và API trả về HTTP 200. Tuy nhiên, người dùng vẫn có thể không hoàn tất được công việc: đơn hàng chưa được xác nhận thanh toán, tồn kho chưa được giữ, thông báo chưa gửi, dữ liệu giữa các hệ thống chưa đồng bộ hoặc một giao dịch đã bị ghi nhận hai lần. Trạng thái khỏe của từng thành phần là tín hiệu cần thiết, nhưng chưa chứng minh dịch vụ đã phục hồi đối với người dùng.

Khôi phục thành phần (component recovery) đưa một hệ thống kỹ thuật riêng lẻ trở lại trạng thái hoạt động, ví dụ khôi phục database, khởi động worker hoặc chuyển traffic sang region dự phòng. Phục hồi hành trình nghiệp vụ (business journey recovery) xác nhận một quy trình đầu-cuối mà người dùng hoặc hệ thống nghiệp vụ phụ thuộc có thể hoàn thành đúng kết quả, đúng thứ tự và với dữ liệu nhất quán. Hành trình có thể đi qua nhiều service, database, queue, nhà cung cấp và bước xử lý bất đồng bộ; vì vậy phục hồi phải kiểm tra cả các bước và trạng thái xuyên suốt.

Trong DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS, đây là một năng lực cốt lõi của liên tục dịch vụ. Module học đánh giá mức sẵn sàng vận hành trước production, từ ownership, SLI/SLO, năng lực hệ thống đến cảnh báo, runbook và ứng phó sự cố. Đội ngũ cần chứng minh rằng sau failover, restore hoặc mitigation, người dùng có thể hoàn tất hành trình quan trọng và dữ liệu không bị thiếu, trùng hay mắc kẹt ở trạng thái trung gian. Operational Readiness Review (ORR) vì vậy phải xem xét tiêu chí phục hồi ở cấp thành phần lẫn cấp nghiệp vụ.

## 1. Hai cấp độ phục hồi

### 1.1. Khôi phục thành phần

Khôi phục thành phần tập trung vào một đơn vị kỹ thuật hoặc một failure domain. Ví dụ:

- Database primary được failover sang replica và chấp nhận kết nối.
- API pod được thay thế, readiness probe thành công.
- Message broker hoạt động lại và consumer có thể poll message.
- Cache cluster được dựng lại và nhận lệnh đọc/ghi.
- Network route hoặc DNS record được khôi phục.
- Một nhà cung cấp bên ngoài báo dịch vụ đã hoạt động bình thường.

Các kiểm tra này trả lời câu hỏi “thành phần có hoạt động không?”. Chúng chưa trả lời được “nghiệp vụ có hoàn tất không?”. Một database có thể nhận query nhưng dữ liệu mới nhất chưa được replicate; một queue có thể nhận message nhưng consumer không xử lý được do schema mismatch; một API có thể trả 200 cho health endpoint trong khi giao dịch thực tế vẫn thất bại.

### 1.2. Phục hồi hành trình nghiệp vụ

Phục hồi hành trình nghiệp vụ kiểm tra kết quả mà người dùng hoặc hệ thống downstream cần đạt được. Ví dụ với hành trình đặt hàng:

1. Người dùng gửi yêu cầu đặt hàng.
2. Hệ thống xác thực và chấp nhận yêu cầu.
3. Tồn kho được giữ hoặc xác nhận khả năng cung ứng.
4. Thanh toán được ủy quyền hoặc thu tiền theo chính sách.
5. Đơn hàng chuyển sang trạng thái hợp lệ.
6. Sự kiện được phát tới kho vận hoặc hệ thống thực hiện đơn.
7. Người dùng nhận được xác nhận nhất quán.

Hành trình chỉ được xem là phục hồi khi các bước quan trọng có thể hoàn tất theo quy tắc nghiệp vụ, hoặc một chế độ degraded được phê duyệt cho phép người dùng tiếp tục với giới hạn đã biết. Nếu API trả thành công nhưng payment state chưa rõ hoặc inventory reservation bị mất, hành trình vẫn chưa phục hồi đầy đủ.

### 1.3. Quan hệ giữa hai cấp độ

Component recovery là nền tảng cho business journey recovery. Một hành trình không thể hoạt động nếu dependency thiết yếu chưa phục hồi. Tuy nhiên, các thành phần khỏe riêng lẻ có thể vẫn không phối hợp được do cấu hình, credential, schema, event backlog, trạng thái giao dịch hoặc dữ liệu không nhất quán.

| Góc nhìn | Component recovery | Business journey recovery |
|---|---|---|
| Đơn vị đánh giá | Host, pod, database, queue, API, region | Quy trình người dùng hoặc nghiệp vụ đầu-cuối |
| Câu hỏi chính | Thành phần có chạy và nhận traffic không? | Người dùng có hoàn tất công việc với kết quả đúng không? |
| Tín hiệu | Health check, process state, CPU, connection, replication | Journey success rate, completion time, business state, reconciliation |
| Phạm vi | Một service hoặc failure domain | Nhiều service, dữ liệu và dependency |
| Kết quả | Thành phần sẵn sàng tham gia | Nghiệp vụ được phục hồi hoặc có degraded mode được chấp nhận |
| Rủi ro còn lại | Tương tác downstream, backlog, dữ liệu và trạng thái giao dịch | Các ngoại lệ nghiệp vụ, giao dịch chưa hoàn tất và ảnh hưởng người dùng |

### 1.4. Không đồng nhất health check với readiness nghiệp vụ

Liveness probe cho biết process còn sống; readiness probe cho biết instance có thể nhận loại traffic được kiểm tra; synthetic check có thể xác minh một phần luồng. Không probe đơn lẻ nào tự động chứng minh toàn bộ hành trình nghiệp vụ đã hoạt động.

Thiết kế health check cần tránh gọi side effect thật hoặc tạo giao dịch không được kiểm soát. Với hành trình quan trọng, dùng synthetic transaction hoặc test account được quản lý, kiểm tra trạng thái ở các bước cần thiết và dọn dữ liệu thử theo quy trình. Kết quả synthetic phải được phân biệt với giao dịch khách hàng thật.

## 2. Xác định hành trình nghiệp vụ quan trọng

### 2.1. Bắt đầu từ mục tiêu người dùng

Liệt kê những việc người dùng, khách hàng hoặc hệ thống downstream cần hoàn thành. Ví dụ:

- Đăng nhập và truy cập dữ liệu được phép.
- Tạo, xác nhận và theo dõi đơn hàng.
- Thanh toán, hoàn tiền hoặc đối soát giao dịch.
- Gửi và nhận thông điệp quan trọng.
- Tiếp nhận, xử lý và hoàn tất yêu cầu hỗ trợ.
- Tạo báo cáo định kỳ hoặc hoàn tất batch trước giờ chốt.
- Đồng bộ dữ liệu giữa hệ thống nguồn và hệ thống đích.

Không nên bắt đầu bằng danh sách server rồi cố suy ra nghiệp vụ nào quan trọng. Bắt đầu từ kết quả người dùng cần đạt được sẽ giúp xác định đúng service, data store, queue và nhà cung cấp nằm trên critical path.

### 2.2. Xác định điểm bắt đầu và kết thúc

Mỗi hành trình cần có:

- **Trigger:** hành động hoặc sự kiện bắt đầu hành trình.
- **Completion condition:** trạng thái nghiệp vụ được xem là hoàn tất.
- **Failure condition:** lỗi hoặc trạng thái nào khiến hành trình không hoàn tất.
- **Deadline:** thời điểm muộn nhất kết quả còn hữu ích.
- **User-visible result:** điều người dùng nhìn thấy hoặc hệ thống downstream nhận được.
- **Owner:** nhóm chịu trách nhiệm cho kết quả đầu-cuối.

Ví dụ, “API trả HTTP 202” có thể chỉ có nghĩa yêu cầu đã được tiếp nhận. Completion condition có thể là đơn hàng đã được xác nhận, payment state đã rõ và sự kiện fulfillment đã được phát bền vững. Đừng định nghĩa thành công ở bước đầu nếu người dùng kỳ vọng kết quả cuối cùng.

### 2.3. Vẽ dependency và critical path

Với từng hành trình, lập sơ đồ service, data store, queue, identity, network và external provider. Đánh dấu:

- Thành phần đồng bộ cần thiết để trả kết quả ngay.
- Thành phần bất đồng bộ cần thiết để hoàn tất sau đó.
- Nguồn dữ liệu chuẩn cho từng trạng thái.
- Dependency có thể failover hoặc thay thế.
- Điểm tạo side effect không thể đảo ngược.
- Điểm có thể buffer, retry, replay hoặc reconciliation.
- Failure domain chung như region, identity provider, network hoặc control plane.

Dependency map phải phản ánh cả đường dữ liệu và đường điều khiển. Một service có thể còn chạy nhưng không thể lấy secret, certificate hoặc cấu hình từ control plane; hành trình vẫn có thể thất bại.

### 2.4. Phân loại criticality

Không phải mọi hành trình đều cần cùng mức phục hồi. Phân loại theo tác động người dùng, tài chính, an toàn, pháp lý, vận hành và phụ thuộc downstream. Ví dụ:

| Mức | Đặc điểm | Cách đặt ưu tiên phục hồi |
|---|---|---|
| Critical | Mất hành trình gây gián đoạn cốt lõi, rủi ro dữ liệu/tài chính lớn | Ưu tiên khôi phục end-to-end, có mục tiêu RTO/RPO rõ |
| High | Ảnh hưởng lớn nhưng có workaround tạm thời | Phục hồi đường chính và theo dõi workaround |
| Standard | Tác động hạn chế hoặc có thể trì hoãn | Phục hồi theo dependency và capacity sau critical flows |
| Best-effort | Có thể chậm hoặc bỏ qua trong thời gian giới hạn | Khôi phục sau khi đường quan trọng ổn định |

Phân loại cần được service owner và business owner thống nhất, không chỉ dựa trên mức độ quan trọng kỹ thuật của một component.

## 3. Xác định RTO, RPO và mục tiêu phục hồi ở cấp hành trình

### 3.1. RTO và RPO không chỉ áp dụng cho một server

- **RTO (Recovery Time Objective):** thời gian mục tiêu để khôi phục dịch vụ hoặc hành trình tới mức hoạt động đã định nghĩa sau gián đoạn.
- **RPO (Recovery Point Objective):** mức mất dữ liệu tối đa có thể chấp nhận, thường biểu diễn bằng khoảng thời gian dữ liệu.
- **MTPD/MAO:** khoảng thời gian gián đoạn tối đa mà nghiệp vụ có thể chịu được, theo cách định nghĩa của tổ chức.
- **Service level objective:** mục tiêu chất lượng/độ tin cậy trong điều kiện vận hành, có thể bao gồm availability, latency và completion rate.

Một database có RTO 30 phút không đồng nghĩa hành trình thanh toán được phục hồi trong 30 phút. Hành trình có thể còn cần failover API, khôi phục credential, replay queue, reconciliation và xác minh payment provider. Mục tiêu ở cấp hành trình phải bao gồm các bước cần thiết và thời gian chờ giữa chúng.

### 3.2. Đặt RTO theo completion condition

Định nghĩa rõ thời điểm bắt đầu đo và điều kiện kết thúc. Ví dụ, với hành trình tạo đơn hàng, RTO có thể kết thúc khi người dùng có thể tạo đơn mới và các đơn bị ảnh hưởng trong sự cố đã được phân loại/đối soát. Nếu chỉ tính đến lúc API trả 200, RTO sẽ bỏ qua backlog và giao dịch chưa hoàn tất.

Có thể dùng nhiều mốc:

- **Technical restore time:** thành phần thiết yếu hoạt động.
- **Traffic restore time:** traffic được phục vụ trở lại ở mức kiểm soát.
- **Journey restore time:** hành trình nghiệp vụ hoàn tất với kết quả hợp lệ.
- **Backlog/data recovery time:** tác vụ trễ và sai lệch dữ liệu được xử lý hoặc có kế hoạch được chấp nhận.

Các mốc này giúp phân biệt “dịch vụ đã mở lại” với “nghiệp vụ đã ổn định”.

### 3.3. RPO theo nguồn dữ liệu và trạng thái nghiệp vụ

Một hành trình có thể lưu dữ liệu ở nhiều nơi với semantics khác nhau: database giao dịch, outbox, broker, cache, search index và hệ thống bên ngoài. Xác định dữ liệu nào là nguồn chuẩn, dữ liệu nào có thể tái tạo và dữ liệu nào cần đối soát.

RPO của database không tự động đại diện cho event đã publish hoặc side effect tại provider. Nếu payment provider đã thu tiền nhưng database restore về thời điểm trước đó, hệ thống có thể cần reconciliation để nhận diện giao dịch đã xảy ra. Cần xác định RPO theo dữ liệu nghiệp vụ và trạng thái giao dịch, không chỉ theo snapshot của một store.

### 3.4. Error budget và degraded operation

Với một số hành trình, có thể chấp nhận degraded mode trong một cửa sổ: ví dụ cho phép đọc nhưng tạm dừng ghi, tiếp nhận yêu cầu vào durable queue nhưng xử lý sau, hoặc dùng provider dự phòng với giới hạn. Degraded mode cần có SLI riêng, giới hạn thời gian, thông báo phù hợp và điều kiện quay về chế độ bình thường.

Không tính degraded mode là full recovery nếu các chức năng cốt lõi vẫn không thể hoàn tất. Ghi rõ trạng thái nào được phục hồi, trạng thái nào bị hạn chế và business owner nào chấp nhận rủi ro.

## 4. Thiết kế thứ tự phục hồi theo dependency

### 4.1. Phục hồi theo dependency graph

Thứ tự khởi động lại các component cần dựa trên quan hệ phụ thuộc và trạng thái dữ liệu. Một thứ tự thường gặp có thể là:

1. Khôi phục nền tảng nền: network, DNS, identity, secrets và control plane.
2. Khôi phục data plane và nguồn dữ liệu chuẩn: storage, database, replication.
3. Khôi phục messaging và integration: broker, outbox publisher, consumer dependencies.
4. Khôi phục service nền và API theo dependency.
5. Khôi phục worker, scheduler và batch theo thứ tự nghiệp vụ.
6. Mở traffic có kiểm soát và chạy synthetic/business validation.
7. Replay backlog, reconciliation và hoàn tất trạng thái trung gian.

Đây là thứ tự khung; kiến trúc cụ thể có thể khác. Một số worker cần được giữ pause cho tới khi database migration, schema compatibility hoặc provider state được xác nhận. Không khởi động toàn bộ consumer ngay khi broker vừa khỏe nếu message cũ có thể gây side effect sai.

### 4.2. Phân biệt control plane và data plane

Control plane quản lý cấu hình, identity, policy, orchestration hoặc secret distribution; data plane xử lý traffic và dữ liệu thực tế. Một hệ thống có thể giữ data plane đang chạy nhưng không thể scale hoặc thay instance khi control plane lỗi. Ngược lại, control plane healthy không chứng minh data plane đã xử lý được request.

Runbook cần xác định thành phần nào cần phục hồi trước để có thể quản lý các thành phần khác, và cách hoạt động an toàn nếu một control plane chưa sẵn sàng.

### 4.3. Kiểm tra compatibility trước khi kết nối lại

Sau restore/failover, kiểm tra:

- Schema và version của database, event và consumer tương thích.
- Secret, certificate, DNS và endpoint trỏ tới đúng môi trường/region.
- Replication lag và dữ liệu mới nhất đã được xác định.
- Consumer offset/checkpoint phù hợp với trạng thái data store.
- Feature flag, routing và configuration không còn giá trị tạm thời sai.
- Provider idempotency reference và transaction status có thể tra cứu.

Kết nối các component không tương thích có thể làm hỏng dữ liệu hoặc tạo duplicate. Readiness cần có bước xác minh trước khi mở traffic.

### 4.4. Warm-up và traffic ramp-up

Một component healthy chưa chắc chịu được full load ngay sau failover. Cache có thể lạnh, connection pool cần warm-up, replica mới có thể chưa đủ capacity và autoscaling có thể cần thời gian. Tăng traffic theo từng bước, theo dõi latency, error rate, saturation và business completion rate. Đặt ngưỡng dừng/rollback trước khi bắt đầu.

## 5. Khôi phục dữ liệu và bảo toàn tính nhất quán

### 5.1. Nguồn chuẩn và bản sao

Với từng loại dữ liệu, xác định system of record, replica, backup, cache và derived store. Sau restore, biết bản nào là nguồn chuẩn và thời điểm dữ liệu tương ứng. Không để hai region cùng nhận ghi nếu cơ chế conflict resolution chưa được định nghĩa.

### 5.2. Kiểm tra replication và failover

Trước khi promote replica, xác định replication lag, transaction đã commit nhưng chưa replicate, split-brain risk và fencing. Nếu có khả năng mất một phần write, ghi rõ khoảng dữ liệu cần reconciliation. Không chỉ dựa vào trạng thái “replica promoted” của công cụ.

### 5.3. Idempotency và duplicate side effect

Khi replay event hoặc retry tác vụ sau restore, cùng một ý định nghiệp vụ có thể được xử lý lại. Consumer cần idempotency key ổn định, inbox/processed state và quy tắc xử lý unknown outcome. Side effect bên ngoài như payment, email, shipment hoặc provisioning cần tra trạng thái trước khi gửi lại nếu kết quả lần trước không rõ.

### 5.4. Reconciliation

Reconciliation so sánh trạng thái giữa các hệ thống để tìm bản ghi thiếu, trùng hoặc không khớp. Có thể kiểm tra:

- Số lượng bản ghi theo trạng thái và khoảng thời gian.
- Tập business key ở nguồn và đích.
- Tổng tiền, số lượng hoặc các aggregate có invariant.
- Outbox event đã publish và consumer đã áp dụng.
- Giao dịch provider so với trạng thái nội bộ.
- Queue/DLQ và tác vụ chưa hoàn tất.

Không nên chỉ so tổng số lượng nếu các bản ghi có thể thay thế nhau. Cần chọn key, checksum hoặc invariant phù hợp và có quy trình xử lý mismatch.

### 5.5. Xử lý trạng thái trung gian

Một giao dịch có thể ở trạng thái `PENDING`, `AUTHORIZED`, `CAPTURED`, `FULFILLMENT_PENDING` hoặc `UNKNOWN`. Sau sự cố, xác định trạng thái nào là hợp lệ, trạng thái nào cần retry, compensation hoặc manual review. Không tự chuyển mọi bản ghi pending sang success để làm sạch dashboard.

## 6. Xây dựng SLI cho hành trình nghiệp vụ

### 6.1. Đo completion rate thay vì chỉ đo HTTP success

Một API có thể trả HTTP 202 cho mọi yêu cầu hợp lệ, nhưng worker downstream có thể thất bại sau đó. Vì vậy cần SLI đo tỷ lệ hành trình hoàn tất trong deadline và với trạng thái hợp lệ.

Ví dụ:

```text
Journey completion rate =
  số journey hoàn tất hợp lệ trong cửa sổ thời gian
  -------------------------------------------------
  số journey đủ điều kiện được bắt đầu trong cửa sổ đó
```

Định nghĩa rõ denominator, loại bỏ test/synthetic traffic nếu cần và xử lý journey chưa tới deadline. Không tính các journey đang chờ hợp lệ là lỗi quá sớm.

### 6.2. Đo thời gian đầu-cuối

Đo từ trigger đến completion condition, bao gồm queue wait, retry và dependency. Có thể báo p50/p95/p99 theo loại hành trình, nhưng cần bảo vệ cardinality và privacy khi phân tách theo tenant/user.

### 6.3. Đo consistency và backlog

Một số SLI bổ sung:

- Tỷ lệ giao dịch ở trạng thái không hợp lệ.
- Số mismatch chưa được xử lý.
- Tuổi của journey pending lâu nhất.
- Tỷ lệ event được áp dụng trong deadline.
- Tỷ lệ duplicate được ngăn chặn và tỷ lệ unknown outcome.
- Thời gian drain backlog sau phục hồi.

Chọn các tín hiệu phản ánh rủi ro nghiệp vụ, không chỉ khả năng chạy của component.

### 6.4. Gắn SLI với owner

Mỗi SLI cần owner, nguồn dữ liệu, query/definition, cadence, alert threshold và runbook. Với hành trình liên service, chỉ định một end-to-end owner chịu trách nhiệm kết quả và các component owner cung cấp dữ liệu/khắc phục phần của mình.

## 7. Phục hồi theo trạng thái: full, degraded và partial

### 7.1. Full recovery

Full recovery nghĩa là hành trình quan trọng hoạt động theo semantics bình thường, SLI đạt tiêu chí, dữ liệu nhất quán và các dependency thiết yếu sẵn sàng. Backlog hoặc ngoại lệ còn lại phải nằm trong giới hạn đã định nghĩa hoặc được chuyển thành follow-up có owner.

### 7.2. Degraded recovery

Degraded recovery cho phép một tập chức năng giới hạn hoạt động để giảm tác động. Ví dụ:

- Chỉ cho phép đọc, tạm dừng thao tác ghi.
- Nhận yêu cầu vào durable queue nhưng thông báo xử lý chậm.
- Tắt chức năng phụ thuộc provider lỗi, giữ các chức năng độc lập.
- Chuyển sang provider dự phòng với quota hoặc feature hạn chế.
- Tạm hoãn báo cáo/batch không thiết yếu.

Degraded mode cần được thiết kế trước, có giới hạn thời gian, capacity, thông báo, dữ liệu được giữ và điều kiện thoát. Không bật một workaround không rõ semantics trong lúc incident rồi mặc định coi là phục hồi.

### 7.3. Partial recovery

Partial recovery là trạng thái chỉ một phần region, tenant, route hoặc chức năng hoạt động. Cần xác định rõ nhóm nào được phục vụ, nhóm nào chưa, cách tránh định tuyến sai và cách giữ dữ liệu cho nhóm bị ảnh hưởng.

Một region healthy không có nghĩa toàn bộ dịch vụ đã phục hồi nếu traffic còn bị giới hạn hoặc dữ liệu giữa các region chưa đồng bộ. Báo cáo cần nêu phạm vi partial và kế hoạch phục hồi phần còn lại.

### 7.4. Điều kiện quay lại full mode

Trước khi bật lại chức năng đã tắt, xác nhận dependency phục hồi ổn định, dữ liệu đã đối soát, backlog có capacity xử lý, feature flag/config đã được review và người chịu trách nhiệm chấp nhận rủi ro. Thay đổi từ degraded sang full mode cũng cần theo dõi và có thể rollback.

## 8. Quy trình phục hồi hành trình đầu-cuối

### Bước 1: Khai báo incident và xác định hành trình

Chọn business journey bị ảnh hưởng, severity, user impact, owner và completion condition. Xác định hành trình nào cần ưu tiên trước và có degraded mode được phê duyệt không.

### Bước 2: Chụp trạng thái ban đầu

Ghi nhận SLI, queue age, pending transactions, data replication state, provider status và các thay đổi gần thời điểm incident. Bảo toàn evidence theo runbook trước khi thực hiện hành động có thể làm mất dấu vết.

### Bước 3: Xác định critical path và dependency

Dùng dependency map để phân loại component cần phục hồi trước, component có thể trì hoãn và component có fallback. Xác định failure domain chung và các điểm tạo side effect.

### Bước 4: Khôi phục nền tảng và dữ liệu

Khôi phục network, identity, secrets, control plane, storage/database và messaging theo thứ tự đã kiểm thử. Xác minh version, replication, fencing, backup point và data source of truth.

### Bước 5: Khôi phục service và consumer có kiểm soát

Khởi động service theo dependency; giữ consumer hoặc scheduler ở trạng thái pause nếu cần. Kiểm tra config, credential, endpoint, schema và health trước khi mở traffic. Tăng tải theo từng bước.

### Bước 6: Kiểm tra một journey đại diện

Chạy synthetic transaction hoặc test flow được kiểm soát. Kiểm tra trigger, từng trạng thái trung gian, completion condition và dữ liệu downstream. Không chỉ kiểm tra endpoint trả mã thành công.

### Bước 7: Replay backlog và xử lý trạng thái chưa hoàn tất

Xác định message có thể replay an toàn, thứ tự, idempotency và deadline. Phân loại poison message, expired task và unknown outcome. Giới hạn tốc độ replay để không làm quá tải dependency vừa phục hồi.

### Bước 8: Reconcile dữ liệu và side effect

Đối chiếu source/target, provider records, outbox/inbox, queue và trạng thái nghiệp vụ. Xử lý mismatch bằng retry, compensation hoặc manual review theo policy.

### Bước 9: Xác minh SLI và mở rộng traffic

Theo dõi journey completion rate, end-to-end latency, error rate, pending age, mismatch và saturation. Tăng traffic theo từng giai đoạn khi các điều kiện đạt.

### Bước 10: Chuyển sang monitoring và kết thúc

IC/service owner xác nhận full hoặc degraded recovery, ghi phần còn lại, owner và deadline. Thông báo trạng thái phù hợp và chuyển các việc dài hạn sang problem/post-incident tracking.

## 9. Decision matrix khi component khỏe nhưng hành trình chưa phục hồi

| Quan sát | Ý nghĩa có thể có | Bước tiếp theo |
|---|---|---|
| API health xanh, journey completion thấp | API chỉ kiểm tra process; downstream hoặc business state lỗi | Chạy synthetic journey và lần theo trace/event |
| Database khỏe, giao dịch pending tăng | Consumer, outbox hoặc dependency chưa xử lý | Kiểm tra event lag, worker và state transition |
| Broker khỏe, backlog không giảm | Consumer lỗi, partition skew hoặc dependency throttling | Kiểm tra consume rate, retry, DLQ và oldest age |
| Payment provider khỏe, payment state nội bộ không rõ | Side effect có thể thành công nhưng response bị mất | Tra provider reference và reconciliation trước retry |
| Region dự phòng nhận traffic, dữ liệu sai lệch | Replication lag, split-brain hoặc cutover chưa hoàn tất | Kiểm tra source of truth, fencing và data reconciliation |
| Queue đã drain, người dùng vẫn thiếu kết quả | Message bị drop, lỗi logic hoặc bước cuối chưa hoàn tất | Đối chiếu journey ID và business invariant |
| Synthetic flow thành công, khách hàng vẫn lỗi | Test path không đại diện, segment/tenant hoặc dữ liệu khác | Phân tách theo route, tenant class, region và account state |
| Component healthy nhưng latency vẫn cao | Warm-up, cache cold, saturation hoặc dependency chậm | Ramp traffic, kiểm tra capacity và end-to-end spans |

Decision matrix giúp người trực không kết thúc incident chỉ vì các health dashboard đã xanh.

## 10. Ví dụ: phục hồi hành trình đặt hàng và thanh toán

Giả sử một sự cố region khiến Order API, database primary và message consumer gián đoạn. Database được failover sang replica; pod mới chạy; broker chấp nhận kết nối. Dashboard component đều chuyển xanh nhưng khách hàng vẫn thấy đơn hàng ở trạng thái `PENDING`, một số payment không rõ kết quả và kho vận chưa nhận được event.

### 10.1. Xác định hành trình

Hành trình quan trọng gồm tạo đơn, giữ tồn kho, xác thực/thu tiền, xác nhận đơn và phát event fulfillment. Completion condition là đơn hàng có trạng thái hợp lệ, payment state được xác định và fulfillment event được phát bền vững. Service owner và business owner thống nhất hành trình này có ưu tiên cao.

### 10.2. Kiểm tra component và dữ liệu

Đội vận hành xác nhận database primary mới đang nhận ghi, replication point và khả năng có transaction cuối chưa được replicate. Outbox table được kiểm tra cùng message broker offset. Consumer chưa được mở toàn bộ vì cần xác nhận schema và trạng thái giao dịch trước replay.

### 10.3. Xử lý payment unknown outcome

Một số request payment timeout trước khi Order service ghi nhận kết quả. Không gửi lại charge ngay. Dùng payment attempt ID để truy vấn provider, phân loại `CAPTURED`, `AUTHORIZED`, `NOT_FOUND` hoặc `UNKNOWN`, sau đó cập nhật trạng thái nội bộ hoặc đưa vào manual review. Cách này tránh thu tiền hai lần.

### 10.4. Replay event và reconciliation

Sau khi xác nhận outbox và consumer compatibility, nhóm replay event theo thứ tự và tốc độ giới hạn. Consumer dùng idempotency key để bỏ qua event đã commit. Nhóm đối chiếu order, inventory reservation, payment và fulfillment event theo order ID; các mismatch được đưa vào reconciliation queue có owner.

### 10.5. Kiểm tra journey và traffic

Chạy synthetic order bằng test account, xác minh toàn bộ trạng thái tới fulfillment acknowledgement và kiểm tra không tạo side effect thật ngoài phạm vi. Sau đó tăng traffic theo từng bước, theo dõi completion rate, end-to-end latency, queue age, payment mismatch và database saturation.

### 10.6. Quyết định trạng thái phục hồi

Nếu người dùng có thể tạo đơn mới nhưng một nhóm giao dịch cũ vẫn cần reconciliation, dịch vụ có thể ở trạng thái partial/degraded recovery theo policy. Chỉ công bố full recovery khi completion condition và tiêu chí dữ liệu đạt; các giao dịch ngoại lệ phải có owner, deadline và thông tin phù hợp cho Support.

Ví dụ cho thấy component recovery đã hoàn thành nhưng business journey recovery còn cần xử lý unknown outcome, replay, reconciliation và validation.

## 11. Quan sát và cảnh báo ở cấp hành trình

### 11.1. Journey-level metrics

Nên theo dõi các tín hiệu như:

- Journey start count và completion count.
- Completion rate trong deadline.
- End-to-end duration và percentile.
- Số journey pending theo tuổi.
- Tỷ lệ journey thất bại ở từng bước.
- Số giao dịch ở trạng thái unknown hoặc invalid.
- Số mismatch và tuổi mismatch chưa xử lý.
- Backlog drain rate sau phục hồi.
- Tỷ lệ synthetic journey thành công.

Không đưa user ID hoặc transaction ID có cardinality cao vào metric labels. Dùng correlation reference trong logs/traces có kiểm soát để điều tra từng journey.

### 11.2. Component metrics vẫn cần thiết

Giữ metrics về CPU, memory, connection pool, database replication, queue lag, consumer error và dependency latency. Chúng giúp giải thích tại sao journey SLI thay đổi. Dashboard nên cho phép đi từ journey thất bại tới component liên quan.

### 11.3. Alert theo business impact

Alert có thể kích hoạt khi journey completion rate giảm, pending age vượt deadline, mismatch tăng hoặc một bước quan trọng bị kẹt. Kết hợp burn rate SLO và component alert để xác định cả tác động lẫn dấu hiệu nguyên nhân.

Không tạo alert cho mọi trạng thái pending tức thời nếu đó là trạng thái bình thường của workflow bất đồng bộ. Định nghĩa thời gian chờ hợp lệ, deadline và severity theo loại hành trình.

### 11.4. Dashboard recovery

Dashboard phục hồi nên có:

- Component health và dependency status.
- Journey completion rate, end-to-end latency và pending age.
- Replication lag, data restore point và reconciliation status.
- Queue depth, oldest message age, retry và DLQ.
- Provider/third-party status và unknown outcomes.
- Traffic ramp, saturation và error budget burn.
- Full/degraded/partial recovery state cùng owner.

## 12. Kiểm thử và diễn tập phục hồi đầu-cuối

### 12.1. Kiểm thử restore không dừng ở việc database mở được

Sau backup restore hoặc database failover, chạy các truy vấn xác minh schema, data range, invariant và transaction reference. Tiếp tục kiểm tra service có thể đọc/ghi, event có thể phát, consumer có thể áp dụng và người dùng hoàn tất journey.

### 12.2. Diễn tập dependency failure

Mô phỏng một dependency quan trọng không khả dụng, ví dụ payment provider hoặc identity service. Xác minh degraded mode, timeout, retry, circuit breaker, thông báo và điều kiện quay lại full mode. Đảm bảo một dependency phục hồi không tự động kích hoạt toàn bộ traffic nếu dữ liệu chưa được đối soát.

### 12.3. Diễn tập region failover

Kiểm tra DNS/traffic shift, data replication, fencing, credential, secret, queue/consumer state và capacity region dự phòng. Sau failover, chạy business journey synthetic và reconciliation. Đo cả technical restore time lẫn journey restore time.

### 12.4. Diễn tập replay và backlog recovery

Tạo backlog đại diện, giới hạn consumer, phục hồi dependency rồi replay theo tốc độ đã định. Xác minh ordering, idempotency, deadline, DLQ và downstream capacity. Đo thời gian drain và tỷ lệ journey hoàn tất sau replay.

### 12.5. Kiểm thử partial recovery

Mô phỏng chỉ một region hoặc một chức năng được phục hồi. Xác minh traffic routing, user messaging, data isolation và cách tránh ghi trùng khi region cũ quay lại. Kiểm tra người trực có thể phân biệt partial với full recovery trên dashboard.

### 12.6. Tiêu chí đạt của bài diễn tập

Một bài diễn tập đạt khi:

- Component phục hồi theo thứ tự và trong mục tiêu đã đặt.
- Critical journey hoàn tất trong RTO hoặc degraded mode được phê duyệt.
- Dữ liệu đáp ứng RPO và invariant được kiểm tra.
- Duplicate, missing event và unknown outcome được xử lý theo policy.
- Backlog được drain trong capacity đã dự báo.
- SLI cấp hành trình trở lại mục tiêu và được duy trì trong cửa sổ xác minh.
- Owner, quyết định và evidence được ghi đầy đủ.

## 13. Runbook phục hồi hành trình nghiệp vụ

Runbook cần nêu:

1. Journey nào bị ảnh hưởng, owner và completion condition.
2. Severity, user impact, RTO/RPO và degraded mode đã được duyệt.
3. Dependency graph và critical path.
4. Thứ tự khôi phục nền tảng, data, messaging, service và worker.
5. Điều kiện pause/resume consumer và mở traffic.
6. Kiểm tra data source of truth, replication và fencing.
7. Cách xử lý unknown outcome, duplicate, expired task và DLQ.
8. Synthetic/business validation và test account được phép.
9. Reconciliation query/report, invariant và người phê duyệt mismatch resolution.
10. Journey SLI, dashboard, alert và tiêu chí full/degraded/partial recovery.
11. Điều kiện dừng, rollback và escalation.
12. Cách thông báo Support/stakeholder và bàn giao ngoại lệ còn lại.

Không đưa credential, dữ liệu khách hàng hoặc câu lệnh thay đổi dữ liệu không có kiểm soát vào runbook. Các truy vấn reconciliation cần được review, giới hạn phạm vi và thử trong môi trường đại diện.

## 14. Bằng chứng cho Operational Readiness Review

| Hạng mục | Bằng chứng cần chuẩn bị | Cách xác minh |
|---|---|---|
| Journey inventory | Danh sách journey quan trọng, trigger, completion/failure condition và owner | Business owner xác nhận hành trình phản ánh công việc thực tế |
| Dependency map | Service, data store, queue, identity, network và provider | Tabletop một failure domain và xác định critical path |
| RTO/RPO | Mục tiêu ở cấp component và journey, cách đo | Diễn tập và đo technical/journey restore time, data point |
| Recovery sequence | Thứ tự restore, pause/resume và traffic ramp | Chạy recovery exercise có checkpoint |
| Data integrity | Source of truth, replication, backup, invariant và reconciliation | Đối chiếu dữ liệu sau restore/failover |
| Idempotency/replay | Stable key, inbox/outbox, replay và DLQ policy | Replay duplicate/late events và kiểm tra side effect |
| Degraded mode | Chức năng giới hạn, thời hạn, capacity và exit condition | Diễn tập dependency outage và xác minh user journey |
| Journey SLI | Completion rate, end-to-end latency, pending age và mismatch | Synthetic transaction và dashboard query |
| Runbook | Các bước, stop condition, owner, validation và escalation | Người trực khác thực hiện tabletop không cần tác giả hướng dẫn |
| Exercise results | Scenario, timeline, metrics, kết quả và gaps | Review kết quả với service/business/platform owners |
| Communications | User impact, status update và Support guidance | Diễn tập thông báo partial/degraded/full recovery |

### 14.1. Tiêu chí sẵn sàng

Khả năng phục hồi hành trình nghiệp vụ có thể được xem là sẵn sàng khi:

- Các hành trình quan trọng và completion condition được định nghĩa.
- Có owner đầu-cuối và owner cho dependency thiết yếu.
- Dependency graph và thứ tự phục hồi được ghi trong runbook.
- RTO/RPO được xác định ở cấp phù hợp và đã được diễn tập.
- Nguồn dữ liệu chuẩn, replication, backup và fencing được hiểu rõ.
- Có cách xử lý unknown outcome, duplicate, replay và reconciliation.
- Degraded/partial mode có giới hạn và điều kiện quay về full mode.
- Journey SLI đo completion và latency đầu-cuối, không chỉ health của component.
- Có synthetic/business validation an toàn và có thể tái hiện.
- Người trực biết khi nào component đã phục hồi nhưng journey vẫn chưa đạt.
- Evidence ORR gồm kết quả diễn tập, gaps, owner và thời hạn khắc phục.

Nếu chỉ có bằng chứng pod/database/broker healthy mà chưa có một hành trình đại diện hoàn tất và dữ liệu được xác minh, chưa đủ cơ sở kết luận business continuity đã sẵn sàng.

## 15. Checklist phục hồi thành phần và hành trình

### Xác định hành trình

- [ ] Có danh sách business journey quan trọng và thứ tự ưu tiên.
- [ ] Mỗi journey có trigger, completion condition và failure condition.
- [ ] Có user impact, deadline và owner đầu-cuối.
- [ ] Có dependency map và critical path cập nhật.

### Khôi phục component

- [ ] Thứ tự phục hồi network, identity, data, messaging và service đã được xác định.
- [ ] Health/readiness check có phạm vi rõ.
- [ ] Replication, backup point, fencing và compatibility đã được kiểm tra.
- [ ] Consumer, scheduler và traffic được mở theo từng bước.
- [ ] Có ngưỡng dừng và rollback khi ramp-up.

### Phục hồi journey và dữ liệu

- [ ] Có synthetic/business validation cho hành trình quan trọng.
- [ ] Journey SLI đo completion rate và end-to-end latency.
- [ ] Pending, unknown outcome và trạng thái trung gian được phân loại.
- [ ] Replay có idempotency, ordering và tốc độ giới hạn.
- [ ] Reconciliation kiểm tra key, count, aggregate và invariant.
- [ ] Side effect ngoài được xác minh trước khi retry.

### Degraded mode và bàn giao

- [ ] Degraded/partial mode có phạm vi, thời hạn và thông báo.
- [ ] Có điều kiện quay lại full mode.
- [ ] Backlog và mismatch còn lại có owner, deadline và dashboard.
- [ ] Stakeholder/Support nhận đúng trạng thái phục hồi.
- [ ] Incident record có evidence và quyết định.

### ORR và diễn tập

- [ ] Đã diễn tập restore/failover ở cấp component.
- [ ] Đã diễn tập ít nhất một business journey đầu-cuối.
- [ ] Đã đo technical restore time và journey restore time.
- [ ] Đã kiểm tra RPO và reconciliation.
- [ ] Đã diễn tập replay/backlog và degraded recovery.
- [ ] Findings có owner và thời hạn xử lý.

## 16. Những sai lầm thường gặp

**Đóng incident khi health check chuyển xanh.** Component có thể chạy nhưng journey chưa hoàn tất. Kiểm tra completion condition và business SLI.

**Định nghĩa thành công bằng HTTP 200/202.** API có thể chỉ tiếp nhận yêu cầu. Theo dõi trạng thái cuối và tác vụ bất đồng bộ.

**Chỉ kiểm thử restore database.** Hành trình còn phụ thuộc queue, service, credential, provider và reconciliation. Thử end-to-end sau restore.

**Mở toàn bộ consumer ngay sau khi broker khỏe.** Message cũ có thể gây side effect lặp hoặc áp dụng sai thứ tự. Kiểm tra schema, idempotency, ordering và data state trước replay.

**Tin rằng failover không mất dữ liệu.** Replica có thể có lag hoặc transaction cuối chưa replicate. Xác định data point và reconciliation requirement.

**Coi queue drain là business completion.** Consumer có thể ack message nhưng nghiệp vụ vẫn lỗi hoặc trạng thái downstream chưa cập nhật. Kiểm tra kết quả đầu-cuối.

**Không kiểm tra unknown outcome của provider.** Timeout không chứng minh side effect chưa xảy ra. Tra provider reference trước khi retry.

**Không có degraded mode được định nghĩa.** Workaround tự phát có thể tạo dữ liệu sai hoặc kỳ vọng sai cho người dùng. Chuẩn bị mode, giới hạn và exit condition trước.

**Chỉ đo RTO của component.** Thời gian phục hồi hành trình có thể dài hơn vì replay, reconciliation và validation. Đo cả hai.

**Không gán owner cho mismatch còn lại.** Dịch vụ có thể mở lại nhưng giao dịch ngoại lệ bị bỏ quên. Mỗi mismatch cần owner, deadline và tiêu chí đóng.

## 17. Duy trì khả năng phục hồi trong vòng đời dịch vụ

Hành trình nghiệp vụ và dependency thay đổi khi thêm tính năng, region, provider, queue, bước xác thực hoặc quy trình fulfillment. Mỗi thay đổi có thể làm thay đổi critical path, RTO/RPO, data source of truth và cách xử lý khi một thành phần lỗi. Service owner cần cập nhật journey inventory và dependency map cùng với kiến trúc và runbook.

Định kỳ đo journey completion rate, end-to-end latency, pending age, reconciliation mismatch và thời gian drain backlog. Sau mỗi incident, so sánh technical restore time với journey restore time để xác định phần thời gian bị tiêu tốn ở data recovery, replay, provider verification hoặc business validation. Cập nhật mục tiêu và capacity dựa trên bằng chứng thực tế.

Diễn tập không chỉ dừng ở failover component. Hãy diễn tập một người dùng thực hiện hành trình đại diện sau restore, một giao dịch có unknown outcome, một queue backlog cần replay và một trạng thái partial/degraded. Lưu evidence, quyết định, dữ liệu đối soát và action item. Khi kiến trúc hoặc dependency thay đổi, chạy lại bài tập liên quan trước khi coi quy trình cũ còn hợp lệ.

Service owner chịu trách nhiệm kết quả đầu-cuối; component owner khôi phục và xác minh từng hệ thống; data owner xác định source of truth và reconciliation; platform/operations owner điều phối thứ tự phục hồi và capacity; business owner chấp nhận degraded mode và ngoại lệ nghiệp vụ; incident commander điều phối quyết định và thông tin. Các vai trò phải có đầu mối rõ trong hồ sơ bàn giao.

Phục hồi thành công không chỉ có nghĩa các thành phần kỹ thuật đã hoạt động. Nó có nghĩa người dùng hoặc hệ thống downstream có thể hoàn tất hành trình với kết quả đúng, dữ liệu được kiểm chứng và các ngoại lệ còn lại có người chịu trách nhiệm. Khi ORR kiểm tra được cả component recovery lẫn business journey recovery, tổ chức có cơ sở tốt hơn để quyết định triển khai, failover và bàn giao dịch vụ an toàn.
