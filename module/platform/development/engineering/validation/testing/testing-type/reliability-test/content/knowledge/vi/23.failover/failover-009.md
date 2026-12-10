# Đo gián đoạn, lỗi, dữ liệu mất và thời gian phục hồi thực tế

Một hệ thống có thể báo node đã healthy hoặc load balancer đã chuyển traffic nhưng người dùng vẫn chưa hoàn tất được công việc. Database có thể đã được promote nhưng một phần giao dịch đã xác nhận bị thiếu; API có thể trả HTTP 200 nhưng nội dung sai; queue có thể còn backlog khiến trạng thái nghiệp vụ cập nhật chậm. Vì vậy, đánh giá failover và khôi phục sau sự cố phải đo kết quả ở góc nhìn người dùng và dữ liệu, không chỉ dựa vào trạng thái của từng thành phần hạ tầng.

Bài học này thuộc module `VALIDATION_TESTING_TYPE_RELIABILITY_TEST`, tập trung vào SLI/SLO, kiểm thử chạy dài hạn, fault injection, failover và khả năng khôi phục sau sự cố. Trong chương Chuyển đổi dự phòng, nội dung tập trung vào cách đo gián đoạn, tỷ lệ lỗi, dữ liệu mất và thời gian phục hồi thực tế; cách xác định mốc bắt đầu/kết thúc sự cố; cách đối chiếu giao dịch đã xác nhận; và cách chứng minh RTO/RPO bằng telemetry, transaction marker và kết quả kiểm tra nghiệp vụ.

## 1. Vì sao phải đo kết quả thực tế?

Failover thường có nhiều mốc: fault xảy ra, detector phát hiện, bộ điều khiển quyết định, routing được cập nhật, backend mới nhận traffic và người dùng hoàn tất lại thao tác. Những mốc này không đồng nghĩa.

Ví dụ, load balancer chuyển traffic sang vùng dự phòng sau 10 giây. Tuy nhiên, database ở vùng mới cần thêm 15 giây để mở quyền ghi và queue cần 20 giây để xử lý backlog. Nếu chỉ đo thời điểm routing đổi, báo cáo có thể ghi failover mất 10 giây trong khi người dùng cần 45 giây mới sử dụng ổn định được chức năng tạo đơn.

Một phép kiểm thử reliability cần trả lời ít nhất bốn câu hỏi:

1. **Gián đoạn kéo dài bao lâu?** Người dùng bắt đầu bị ảnh hưởng lúc nào, ảnh hưởng kết thúc khi nào và chức năng đã phục hồi ổn định chưa?
2. **Có bao nhiêu lỗi?** Bao nhiêu request, operation hoặc hành trình nghiệp vụ thất bại, bị timeout, trả dữ liệu sai hoặc còn chưa rõ kết quả?
3. **Có dữ liệu nào bị mất hoặc sai lệch?** Giao dịch đã được xác nhận có còn sau failover/restore không; có bản ghi trùng, thiếu hoặc sai thứ tự không?
4. **Thời gian phục hồi thực tế là bao lâu?** RTO và RPO đo từ bằng chứng nào, có đáp ứng mục tiêu đã cam kết không?

Không gộp các câu trả lời thành một con số “failover duration”. Cần tách availability, error rate, data integrity, RTO, RPO và thời gian ổn định sau phục hồi.

## 2. Định nghĩa phạm vi dịch vụ và sự cố trước khi đo

Trước khi chạy thử nghiệm, xác định chính xác dịch vụ và hành trình đang được đánh giá. Một hệ thống có thể vẫn trả lời health check nhưng chức năng nghiệp vụ cốt lõi không sử dụng được.

Ví dụ, với dịch vụ đặt hàng:

- Tra cứu danh mục có thể vẫn hoạt động.
- Tạo đơn có thể thất bại do database chưa promote xong.
- Thanh toán có thể đã được provider chấp nhận nhưng order service chưa ghi nhận kết quả.
- Worker có thể chưa xử lý outbox event nên trạng thái đơn cập nhật chậm.

Nếu chỉ dùng một endpoint `/health`, nhóm sẽ bỏ sót các lỗi nghiệp vụ này. Nên định nghĩa các capability và hành trình người dùng quan trọng, mỗi hành trình có điều kiện thành công, deadline và oracle dữ liệu riêng.

### 2.1. Xác định đơn vị đo

Các đơn vị thường dùng gồm:

- **Request:** một lần gọi API hoặc một lần trao đổi giao thức.
- **Attempt:** một lần thử thực hiện request; retry tạo attempt mới.
- **Logical operation:** một thao tác nghiệp vụ duy nhất, có thể gồm nhiều request/attempt.
- **User journey:** một chuỗi thao tác mà người dùng cần hoàn tất, ví dụ tạo đơn và nhận xác nhận.
- **Transaction/event:** một thay đổi dữ liệu hoặc sự kiện đã được ghi nhận theo semantics của hệ thống.

Không trộn các đơn vị này. Một logical operation có thể có ba attempt do retry; nếu cả ba attempt đều được tính như ba giao dịch nghiệp vụ độc lập, tỷ lệ lỗi và dữ liệu mất sẽ bị diễn giải sai.

Mỗi operation thử nghiệm nên có ID duy nhất, idempotency key khi phù hợp và trạng thái cuối có thể đối soát. Lưu cả attempt ID để phân tích retry và operation ID để tính kết quả nghiệp vụ.

### 2.2. Định nghĩa điều kiện thành công

Một request chỉ được tính là thành công nếu đáp ứng đầy đủ hợp đồng:

- Kết quả đúng về nội dung và trạng thái.
- Hoàn tất trong deadline nghiệp vụ.
- Tác dụng phụ được ghi nhận đúng một lần theo semantics yêu cầu.
- Dữ liệu có thể đọc lại theo consistency contract.
- Không còn trạng thái unresolved sau thời hạn đối soát.

HTTP 200 không tự động có nghĩa operation thành công. Một API có thể trả response thành công nhưng dữ liệu chưa bền vững, hoặc trả trạng thái “accepted” trong khi xử lý nền chưa hoàn tất. Cần định nghĩa điểm commit/acknowledgment mà nghiệp vụ coi là thành công.

## 3. Phân biệt lỗi, gián đoạn và suy giảm một phần

Một sự cố không nhất thiết làm toàn bộ dịch vụ ngừng hoạt động. Có thể chỉ một vùng, một tenant, một loại request hoặc một dependency bị ảnh hưởng.

| Trạng thái | Mô tả | Cách đo phù hợp |
|---|---|---|
| Complete outage | Không có request hợp lệ nào hoàn tất cho capability đang xét | Thời lượng outage và số operation bị ảnh hưởng |
| Partial outage | Một phần request, vùng, tenant hoặc endpoint thất bại | Error rate phân nhóm và phạm vi người dùng |
| Degraded service | Request vẫn thành công nhưng latency, freshness hoặc capacity không đạt | SLI latency, data age, queue age và saturation |
| Data correctness failure | Dịch vụ trả kết quả nhưng dữ liệu sai, thiếu hoặc trùng | Oracle, invariant và reconciliation |
| Recovery in progress | Một số chức năng đã phục hồi nhưng backlog hoặc replica chưa hội tụ | User SLI, queue drain, replication lag và dữ liệu |
| Stable recovery | Các chức năng quan trọng đáp ứng tiêu chí liên tục trong cửa sổ xác minh | SLI ổn định, không còn lỗi mới và dữ liệu được đối soát |

Nếu chỉ đếm HTTP 5xx, nhóm có thể bỏ sót timeout phía client, kết nối bị reset trước khi có HTTP response, trả dữ liệu cũ hoặc request thành công quá chậm. Cần thu cả kết quả ở client và server.

### 3.1. Phân loại kết quả request

Đối với mỗi attempt, có thể phân loại:

- `SUCCESS`: hoàn tất đúng trong deadline.
- `APPLICATION_ERROR`: ứng dụng trả lỗi có chủ đích hoặc lỗi xử lý.
- `TIMEOUT`: client hoặc gateway hết thời gian chờ.
- `CONNECTION_ERROR`: DNS, TCP, TLS, reset hoặc lỗi transport.
- `REJECTED`: bị từ chối có kiểm soát do rate limit, circuit breaker hoặc maintenance.
- `INVALID_RESPONSE`: response không đúng schema hoặc nội dung mong đợi.
- `CANCELLED`: caller chủ động hủy.
- `PENDING`: operation còn đang xử lý.
- `UNKNOWN/UNRESOLVED`: không thể xác định kết quả cuối tại thời điểm báo cáo.

`TIMEOUT` không chứng minh server không commit. Nếu client mất response sau khi server đã ghi dữ liệu, operation có thể thành công ở phía server. Trạng thái này cần được đối soát bằng operation ID/idempotency key thay vì tính ngay là giao dịch thất bại cuối cùng.

## 4. Xác định cửa sổ gián đoạn

Để đo downtime, phải thống nhất mốc bắt đầu và kết thúc. Một mô hình dùng các mốc sau:

- \(t_f\): thời điểm fault được tiêm hoặc sự cố bắt đầu theo kịch bản.
- \(t_i\): thời điểm đầu tiên có tác động người dùng được quan sát.
- \(t_d\): thời điểm hệ thống phát hiện và xác nhận lỗi.
- \(t_a\): thời điểm quyết định failover/mitigation được đưa ra.
- \(t_m\): thời điểm biện pháp khắc phục bắt đầu có hiệu lực.
- \(t_s\): thời điểm request nghiệp vụ đầu tiên hoàn tất đúng sau sự cố.
- \(t_r\): thời điểm dịch vụ đạt lại tiêu chí phục hồi.
- \(t_{stable}\): thời điểm kết thúc cửa sổ xác minh ổn định.

Các khoảng thời gian có ý nghĩa khác nhau:

\[
T_{impact\_detection} = t_d - t_f
\]

\[
T_{mitigation} = t_m - t_d
\]

\[
T_{first\_success} = t_s - t_i
\]

\[
T_{recovery} = t_r - t_i
\]

\[
T_{stabilization} = t_{stable} - t_r
\]

`T_recovery` nên dùng định nghĩa user-facing đã thống nhất. Nếu dịch vụ cần nhiều capability để được xem là phục hồi, `t_r` là thời điểm tất cả capability bắt buộc đạt điều kiện, không phải thời điểm component đầu tiên chuyển sang healthy.

### 4.1. Xác định thời điểm bắt đầu impact

Trong thử nghiệm có fault được tiêm, `t_f` có thể lấy từ fault controller. Tuy nhiên, fault bắt đầu không nhất thiết gây lỗi người dùng ngay lập tức. Ví dụ, một node bị dừng nhưng load balancer còn đủ backend dự phòng nên không có gián đoạn quan sát được.

Vì vậy, báo cáo nên lưu cả `t_f` và `t_i`. Nếu mục tiêu là đo thời gian phát hiện fault, dùng `t_f`. Nếu mục tiêu là downtime người dùng, dùng cửa sổ từ `t_i` đến `t_r` theo quy ước đã định.

Với sự cố thực tế không có timestamp fault injection, dùng bằng chứng đầu tiên đáng tin cậy về impact: synthetic probe thất bại, request lỗi, alert hoặc telemetry. Ghi rõ mốc đó là ước lượng nếu không có thời điểm chính xác.

### 4.2. Xác định phục hồi ổn định

Một request thành công đầu tiên không đủ chứng minh dịch vụ đã phục hồi. Hệ thống có thể vẫn flapping, queue còn tăng, replica chưa bắt kịp hoặc một phần client tiếp tục dùng endpoint cũ.

Có thể yêu cầu:

- SLI thành công và latency đạt ngưỡng trong một cửa sổ liên tục.
- Tất cả vùng/client group quan trọng đều có probe thành công.
- Không có error burst mới trong cửa sổ xác minh.
- Queue/backlog giảm về mức chấp nhận được hoặc có xu hướng drain ổn định.
- Replica lag và dữ liệu nghiệp vụ đạt tiêu chí.
- Không còn fault, routing rule hoặc trạng thái failover chưa hoàn tất.

Thời lượng cửa sổ ổn định cần được xác định trước theo chu kỳ traffic và mục tiêu dịch vụ. Không chọn cửa sổ sau khi đã nhìn kết quả chỉ để làm cho bài thử đạt.

## 5. Đo availability và error rate

Availability nên phản ánh khả năng hoàn tất đúng chức năng theo hợp đồng, không chỉ trạng thái process hoặc cổng TCP.

### 5.1. Availability theo request

Một cách tính theo request:

\[
Availability = \frac{Good\ Requests}{Eligible\ Requests} \times 100\%
\]

Trong đó:

- `Good Requests` là request hợp lệ hoàn tất đúng trong deadline và đáp ứng điều kiện correctness.
- `Eligible Requests` là tổng request hợp lệ thuộc phạm vi SLI, bao gồm request thất bại do lỗi dịch vụ.

Phải quy định cách xử lý request do client hủy, request không hợp lệ, health probe và traffic thử nghiệm. Không loại request thất bại khỏi mẫu số chỉ vì nó không đến được backend; nếu người dùng đã cố sử dụng dịch vụ và DNS/connection lỗi, đó vẫn có thể là lỗi availability của hành trình.

### 5.2. Error rate

\[
Error\ Rate = \frac{Failed\ Eligible\ Requests}{Eligible\ Requests} \times 100\%
\]

Nếu một logical operation có nhiều attempt, báo riêng error rate theo attempt và tỷ lệ operation thất bại cuối cùng. Một request timeout rồi retry thành công có thể là attempt failure nhưng operation success; điều đó vẫn ảnh hưởng latency và tài nguyên.

### 5.3. Availability theo thời gian

Trong một số SLO, availability được đo theo thời gian mà capability sẵn sàng. Khi đó:

\[
Availability_{time} = \frac{Total\ Eligible\ Time - Downtime}{Total\ Eligible\ Time} \times 100\%
\]

Nếu chỉ một phần tenant hoặc vùng bị ảnh hưởng, cần tính theo phạm vi tương ứng thay vì ghi toàn hệ thống down. Có thể báo cả tỷ lệ thời gian theo vùng và tỷ lệ request thành công toàn cục để tránh che khuất partial outage.

### 5.4. Error budget trong cửa sổ sự cố

Nếu SLO availability là 99,9% trong một cửa sổ, error budget là 0,1% request hợp lệ hoặc phần thời gian tương ứng theo cách đo đã chọn. Một sự cố ngắn nhưng traffic rất cao có thể tiêu thụ nhiều request error budget hơn một sự cố dài ở thời điểm ít tải.

Đừng quy đổi request-based SLO thành downtime theo phút nếu traffic không đồng đều mà không nêu giả định. Báo đúng đơn vị SLO và impact thực tế.

## 6. Đo phạm vi và mức độ ảnh hưởng

Một con số error rate tổng có thể che giấu nhóm người dùng bị ảnh hưởng nghiêm trọng. Nên phân rã theo:

- Capability/endpoint và luồng nghiệp vụ.
- Region, zone, cluster và backend.
- Tenant hoặc nhóm khách hàng thử nghiệm.
- Client type, runtime, address family hoặc network path.
- Request class, priority và loại giao dịch.
- Operation state: success, failed, pending, unresolved.

Với mỗi nhóm, ghi số request/operation bị ảnh hưởng, thời gian impact, mức độ suy giảm và thời điểm phục hồi. Không dùng user ID hoặc operation ID làm metric label cardinality cao; dùng log/trace có kiểm soát và ID giả lập trong thử nghiệm.

### 6.1. User journey và synthetic probe

Synthetic probe nên thực hiện hành trình gần với thao tác người dùng, không chỉ gọi health endpoint. Ví dụ, probe đặt một đơn thử, đọc lại đơn, xác minh trạng thái và dọn dữ liệu thử theo quy trình.

Probe cần:

- Chạy từ nhiều vùng hoặc network vantage point đại diện.
- Dùng tenant/dataset riêng, có ID dễ truy vết.
- Đo DNS, connect, TLS, request latency và business completion riêng.
- Có timeout hợp lý và không tạo tải quá lớn.
- Dùng idempotency để tránh duplicate khi probe retry.
- Không tính dữ liệu test vào số liệu nghiệp vụ thật ngoài ý muốn.

Probe chỉ là một góc nhìn. Kết hợp với request telemetry thật hoặc load generator để hiểu tác động ở quy mô lớn.

## 7. Đo dữ liệu mất sau failover hoặc restore

Khôi phục dịch vụ mà mất giao dịch đã được xác nhận có thể không đáp ứng yêu cầu reliability. Cần xác định rõ giao dịch nào được xem là đã commit, đã ACK hoặc đã bền vững trước sự cố.

### 7.1. Phân biệt trạng thái giao dịch

Một operation có thể ở các trạng thái:

- **Submitted:** client đã gửi request.
- **Accepted:** server xác nhận đã nhận xử lý.
- **Committed:** thay đổi được commit theo semantics của hệ thống.
- **Acknowledged:** client nhận xác nhận cuối cùng.
- **Replicated/durable:** dữ liệu đã đạt mức replicate/flush được yêu cầu.
- **Visible:** dữ liệu có thể đọc qua đường đọc được kiểm tra.

Các mốc này có thể không đồng thời. Nếu server commit nhưng response bị mất, client có thể đánh dấu timeout trong khi giao dịch thực tế đã tồn tại. Nếu API trả accepted trước khi worker xử lý xong, accepted không đồng nghĩa completed.

Để đo data loss, dùng manifest độc lập ghi operation ID, idempotency key, commit/ack status và timestamp theo nguồn đáng tin cậy. Sau failover hoặc restore, đọc trạng thái dữ liệu từ hệ thống phục hồi và đối chiếu với manifest.

### 7.2. Transaction marker và sequence

Một phương pháp là ghi marker có sequence tăng dần hoặc ID duy nhất cùng với transaction nghiệp vụ. Marker cần nằm trong cùng transaction hoặc có quan hệ nhất quán với dữ liệu cần kiểm tra.

Sau failover:

1. Lấy danh sách marker đã được xác nhận trước sự cố.
2. Đọc marker còn tồn tại trên hệ thống đã phục hồi.
3. Tìm marker đã ACK nhưng thiếu.
4. Tìm marker xuất hiện nhiều lần hoặc có trạng thái sai.
5. Đối chiếu các bảng/event liên quan theo operation ID.
6. Ghi nhận điểm dữ liệu mới nhất có thể phục hồi.

Không chỉ dùng row count tổng. Hai tập dữ liệu có cùng số bản ghi vẫn có thể khác nhau về nội dung, thứ tự hoặc quan hệ. Dùng checksum theo partition/range, version và bất biến nghiệp vụ để phát hiện sai lệch.

### 7.3. Phân loại dữ liệu mất và không rõ kết quả

| Kết quả sau phục hồi | Diễn giải | Cách xử lý |
|---|---|---|
| ACK trước sự cố, dữ liệu còn và đúng | Giao dịch được bảo toàn | PASS theo kiểm tra dữ liệu tương ứng |
| ACK trước sự cố, dữ liệu thiếu | Giao dịch đã xác nhận bị mất | Tính vào data loss/RPO và điều tra replication/restore |
| Timeout trước sự cố, dữ liệu tồn tại | Kết quả client không rõ nhưng server đã commit | Đối soát và bảo đảm retry idempotent |
| Không ACK, dữ liệu không tồn tại | Có thể là request chưa commit | Phân loại theo hợp đồng; không tự tính là mất giao dịch đã xác nhận |
| Dữ liệu xuất hiện nhiều lần | Duplicate side effect hoặc replay sai | Kiểm tra deduplication, idempotency và event replay |
| Bản ghi tồn tại nhưng quan hệ thiếu | Trạng thái nghiệp vụ không nhất quán | Đối soát toàn bộ aggregate/transaction |
| Dữ liệu mới hơn bị ghi lùi | Replica hoặc restore point cũ được dùng | Kiểm tra version, timeline và write fencing |

Các operation không rõ kết quả cần được giữ ở trạng thái `UNRESOLVED` cho đến khi đối soát. Không âm thầm chuyển chúng thành success hoặc failure để làm đẹp báo cáo.

## 8. Đo RPO thực tế

RPO (Recovery Point Objective) là mức mất dữ liệu tối đa có thể chấp nhận được sau sự cố. RPO cần gắn với loại dữ liệu và semantics nghiệp vụ, không chỉ một con số replication lag.

Một cách đo thời gian là xác định:

- `t_failure`: thời điểm sự cố làm mất nguồn dữ liệu hoặc khiến phải khôi phục.
- `t_recovery_point`: thời điểm mới nhất mà dữ liệu đã phục hồi có thể chứng minh là nhất quán và sử dụng được.

Khi hai mốc cùng dùng timeline đáng tin cậy:

\[
RPO_{actual} = t_{failure} - t_{recovery\_point}
\]

Nếu RPO thực tế lớn hơn mục tiêu, bài thử không đạt. Nếu hệ thống không mất dữ liệu đã xác nhận nhưng còn một số request in-flight chưa rõ kết quả, báo riêng unresolved operations; không gộp chúng thành confirmed data loss.

### 8.1. RPO theo số giao dịch

Trong workload có marker sequence, báo thêm:

- Số transaction đã ACK trước sự cố.
- Số transaction ACK còn tồn tại sau phục hồi.
- Số transaction ACK bị thiếu.
- Sequence/version cuối cùng đã phục hồi.
- Số operation duplicate hoặc unresolved.

Một RPO thời gian nhỏ vẫn có thể tương ứng với nhiều giao dịch bị mất khi throughput cao. Vì vậy, báo cả cửa sổ thời gian và số lượng/loại dữ liệu bị ảnh hưởng.

### 8.2. RPO khác replication lag hiện tại

Replication lag là trạng thái tại một thời điểm và có thể chỉ đo receive/apply position. RPO thực tế chỉ được chứng minh sau khi chọn recovery point, promote hoặc restore và đối chiếu dữ liệu. Một replica có lag thấp nhưng thiếu transaction quan trọng hoặc không thể promote an toàn vẫn có thể không đáp ứng RPO.

Nếu dùng backup, recovery point là thời điểm nhất quán của backup/log chain có thể restore, không nhất thiết là thời điểm backup job kết thúc. Phải kiểm tra restore thực tế và transaction log được áp dụng đến đâu.

## 9. Đo RTO thực tế

RTO (Recovery Time Objective) là mục tiêu thời gian khôi phục dịch vụ sau sự cố. RTO thực tế cần dựa trên định nghĩa “dịch vụ phục hồi” đã thống nhất.

Một cách đo phổ biến:

\[
RTO_{actual} = t_{service\_recovered} - t_{service\_impact}
\]

`service_recovered` phải là thời điểm capability quan trọng có thể hoàn tất đúng và đáp ứng điều kiện phục hồi, không chỉ là lúc process chạy lại hoặc DNS được cập nhật.

### 9.1. Phân rã RTO

Có thể phân rã thời gian phục hồi thành:

| Giai đoạn | Ví dụ nội dung |
|---|---|
| Detection | Probe, alert và xác nhận sự cố |
| Decision | Chọn failover, replica hoặc recovery point |
| Fencing/Isolation | Ngăn primary cũ hoặc thành phần lỗi tiếp tục gây tác động |
| Provision/Promotion | Cấp tài nguyên, promote replica, khởi động dịch vụ |
| Routing | Cập nhật DNS, load balancer, service discovery và client path |
| Warm-up | Cache, connection pool, index và worker sẵn sàng |
| Backlog drain | Xử lý queue và operation còn pending |
| Validation | Kiểm tra request nghiệp vụ và consistency |

Các giai đoạn có thể chạy song song. Báo cáo nên dùng timestamp thực tế, chỉ rõ phần nào chồng lấn và không cộng các khoảng thời gian trùng nhau như thể chúng nối tiếp.

### 9.2. Phục hồi chức năng khác phục hồi toàn bộ capacity

Một dịch vụ có thể khôi phục chức năng cốt lõi trước khi đạt đủ capacity bình thường. Nếu SLO yêu cầu 100% traffic hoặc throughput nhất định, cần đo cả thời điểm phục hồi chức năng tối thiểu và thời điểm capacity trở lại bình thường.

Ví dụ:

- 20 giây: request tạo đơn bắt đầu thành công ở vùng dự phòng.
- 35 giây: các endpoint đọc/ghi quan trọng đạt SLI.
- 2 phút: queue backlog được drain.
- 8 phút: capacity và phân bố traffic trở lại cấu hình bình thường.

Có thể báo các mốc riêng. Không chọn mốc 20 giây để tuyên bố toàn hệ thống đã phục hồi nếu backlog hoặc dữ liệu còn chưa hội tụ.

## 10. Kiểm tra correctness sau phục hồi

Availability và RTO đạt không đảm bảo dữ liệu đúng. Sau failover hoặc restore, kiểm tra các bất biến nghiệp vụ và kỹ thuật.

Ví dụ với dịch vụ đặt hàng:

- Mỗi idempotency key chỉ tạo một logical order.
- Order đã xác nhận thanh toán có payment reference tương ứng.
- Inventory reservation không bị mất hoặc trừ hai lần.
- Outbox event và message consumer không tạo duplicate side effect.
- Trạng thái order không lùi về version cũ.
- Ledger tổng hợp khớp với các giao dịch liên quan.
- Queue không còn message bị bỏ sót ngoài dead-letter policy.

### 10.1. Kiểm tra tính toàn vẹn

Các phép kiểm tra có thể gồm:

- Count theo partition hoặc khoảng thời gian.
- Checksum/hash theo batch hoặc key range.
- So sánh sequence/version và transaction marker.
- Kiểm tra foreign key hoặc quan hệ giữa aggregate.
- Đối chiếu ledger hoặc nguồn sự thật độc lập.
- Kiểm tra duplicate theo idempotency key.
- Kiểm tra invariant nghiệp vụ, ví dụ tổng debit/credit cân bằng.

Chọn phép kiểm tra đủ mạnh nhưng phù hợp quy mô. Một full table scan có thể làm hệ thống phục hồi quá tải; có thể dùng marker, checksum phân vùng và kiểm tra bất biến trọng yếu trước, sau đó chạy reconciliation sâu hơn.

### 10.2. Queue và tác vụ nền

Một API có thể đã trả thành công nhưng worker chưa xử lý hết message. Đo:

- Queue depth và tuổi message cũ nhất.
- Consumer lag và tốc độ drain.
- Số message retry/dead-letter.
- Số operation pending/unresolved.
- Thời điểm trạng thái nghiệp vụ cuối cùng hội tụ.

Nếu queue tăng nhanh hơn tốc độ xử lý, dịch vụ chưa phục hồi ổn định dù request mới đã thành công. Xác định rõ RTO của API và RTO của toàn bộ quy trình nghiệp vụ có bao gồm xử lý nền hay không.

## 11. Thiết kế phép đo và telemetry

Để các mốc có thể so sánh, mọi sự kiện trong thử nghiệm cần có run ID và timestamp có nguồn rõ ràng. Đồng hồ giữa các node phải được đồng bộ ở mức phù hợp; duration trong một tiến trình nên đo bằng monotonic clock.

### 11.1. Event timeline

Một timeline tối thiểu có thể ghi:

| Event | Trường cần lưu |
|---|---|
| Fault injected | run ID, fault ID, target, timestamp, profile |
| First user impact | probe/operation ID, capability, vantage point, result |
| Detection | detector, threshold, health state và timestamp |
| Failover decision | decision ID, candidate, reason, quorum/replica position |
| Mitigation applied | routing/promotion/fencing action và timestamp |
| First success | operation ID, backend/region, latency và correctness result |
| Stable recovery | cửa sổ xác minh, SLI, queue, replica và data checks |
| Reconciliation complete | marker range, missing/duplicate/unresolved count |

Không chỉ lưu timestamp. Lưu cả định nghĩa event và nguồn phát sinh để người đọc biết timestamp đại diện cho “lệnh đã gửi”, “lệnh đã áp dụng” hay “kết quả đã quan sát”.

### 11.2. Đồng hồ và sai số đo

Nếu timestamp từ client, control plane và database khác nhau, clock skew có thể làm timeline sai thứ tự. Ghi nguồn clock, timezone, độ chính xác và offset quan sát được. Dùng monotonic duration khi đo thời gian trong cùng tiến trình. Với sự kiện phân tán, dùng đồng hồ đã đồng bộ và ghi sai số có thể có.

Nếu sai số clock là ±500 ms, không nên kết luận chênh lệch 100 ms giữa hai giai đoạn là chính xác. Báo khoảng đo hoặc mức độ tin cậy phù hợp.

### 11.3. Telemetry cần có

| Nhóm | Chỉ số/bằng chứng |
|---|---|
| User-facing | Synthetic journey success, request success, latency p95/p99, timeout và error code |
| Routing | Backend/zone được chọn, traffic share, connection drain và endpoint cũ/mới |
| Detection | Probe result, health transition, alert và detector timeline |
| Capacity | CPU, memory, connection pool, queue, network và saturation |
| Data replication | Receive/flush/apply lag, log position, quorum và promotion candidate |
| Data correctness | Marker, sequence, checksum, missing/duplicate record và invariant |
| Recovery | RTO actual, RPO actual, backlog drain và stable recovery window |
| Control actions | Fault ID, failover decision, fencing, routing change và cleanup result |

## 12. Thiết kế kiểm thử fault injection và failover

Một bài kiểm thử nên bắt đầu bằng giả thuyết cụ thể, trạng thái ban đầu và tiêu chí đạt. Chọn một fault chính trong mỗi lần thử để xác định quan hệ nguyên nhân-kết quả; sau đó mới kết hợp nhiều fault để kiểm tra tương tác.

### 12.1. Các kịch bản cơ bản

| Kịch bản | Mục tiêu đo | Bằng chứng chính |
|---|---|---|
| Dừng một backend | Error window và traffic chuyển đổi | Request timeline, backend ID, probe và routing state |
| Mất primary database | RTO/RPO và dữ liệu đã ACK | Promotion timeline, marker, replica position và fencing |
| Mất một zone | Phạm vi ảnh hưởng và capacity vùng còn lại | SLI theo vùng, traffic share, latency và saturation |
| Dependency timeout | Partial degradation và retry impact | Attempt/operation state, dependency latency và circuit breaker |
| Network partition | Split-brain, quorum và dữ liệu phân nhánh | Epoch, fencing token, write result và reconciliation |
| Cache/data store restart | Cold start, backlog và correctness | Cache hit/miss, rebuild, queue và operation markers |
| Restore từ backup | RTO/RPO của quy trình restore | Backup point, log replay, restore duration và checksum |
| Queue consumer dừng | Thời gian drain và trạng thái nghiệp vụ | Queue age, consumer lag, dead-letter và operation completion |
| Failback | Tác động khi đưa node/vùng cũ trở lại | Replica catch-up, traffic ramp-up, duplicate/missing data |
| Overload sau failover | Capacity và ổn định sau chuyển đổi | Queue, saturation, request errors và stable window |

### 12.2. Baseline trước thử nghiệm

Trước khi tiêm lỗi:

1. Xác minh phiên bản, topology, replica, quorum và cấu hình routing.
2. Kiểm tra health của dependency và chức năng nghiệp vụ.
3. Chạy workload nền đủ đại diện và đo SLI/SLO.
4. Tạo manifest operation ID/marker đã biết và lưu trạng thái dữ liệu ban đầu.
5. Ghi queue depth, replica lag, connection pool và capacity.
6. Xác minh dashboard, log, trace, synthetic probe và clock sync.
7. Chốt guardrail, kill switch và điều kiện cleanup.

Không bắt đầu nếu baseline đã suy giảm hoặc còn operation unresolved từ lần thử trước mà chưa được xử lý.

### 12.3. Trong thời gian fault

Tiêm lỗi theo profile đã định và ghi timestamp. Thu thập request/operation outcome liên tục. Không chỉ ghi lỗi đầu tiên; cần theo dõi số request thất bại, thời gian mỗi nhóm bị ảnh hưởng và thời điểm chức năng bắt đầu phục hồi.

Nếu có retry, ghi attempt ID và idempotency key để phân biệt nhiều attempt của cùng một operation. Nếu một request timeout, giữ trạng thái unresolved đến khi có thể đối soát.

### 12.4. Sau khi failover

Kiểm tra endpoint mới thực sự nhận traffic, transaction marker còn tồn tại, quyền ghi duy nhất được bảo đảm và queue đang drain. Tiếp tục probe trong cửa sổ ổn định đã định. Sau đó mới kết thúc phép thử và xác minh fault đã gỡ.

## 13. Ví dụ tính RTO, RPO và error rate

Giả sử nhóm chạy thử failover cho dịch vụ đặt hàng. Fault bắt đầu lúc 10:00:00. Synthetic probe đầu tiên quan sát lỗi tạo đơn lúc 10:00:03. Hệ thống xác nhận primary không khả dụng lúc 10:00:08, bắt đầu promotion lúc 10:00:10 và routing chuyển sang vùng dự phòng lúc 10:00:18. Request tạo đơn đầu tiên hoàn tất đúng lúc 10:00:27. Sau đó queue drain và tất cả kiểm tra nghiệp vụ đạt lúc 10:01:10; cửa sổ ổn định kết thúc lúc 10:03:10.

Theo định nghĩa phục hồi nghiệp vụ, nếu `t_i = 10:00:03` và `t_r = 10:01:10`, thì:

\[
RTO_{actual} = 67\ seconds
\]

Routing switch chỉ mất 18 giây kể từ fault start, nhưng không phải RTO nghiệp vụ. Nếu mục tiêu RTO là 60 giây tính từ user impact, bài thử vượt mục tiêu 7 giây.

Giả sử trước fault có 50.000 logical operation đã được ACK. Sau phục hồi, manifest cho thấy 49.998 operation còn đúng, một operation đã được xác minh là thiếu và một operation còn unresolved. Báo cáo phải ghi:

- 1 operation ACK bị mất đã xác minh.
- 1 operation chưa xác định, cần reconciliation.
- 0 duplicate operation nếu oracle xác nhận không có bản ghi trùng.

Nếu timestamp của recovery point là 09:59:58 và fault xảy ra lúc 10:00:00, RPO thời gian đo được là 2 giây. Tuy nhiên, số operation bị mất vẫn phải báo riêng; RPO thời gian nhỏ không làm cho giao dịch bị mất trở nên không quan trọng.

Giả sử trong cửa sổ impact có 12.000 request hợp lệ, trong đó 480 request thất bại cuối cùng và 11.520 request thành công đúng. Error rate là:

\[
Error\ Rate = \frac{480}{12000} \times 100\% = 4\%
\]

Nếu một phần trong 480 request timeout rồi retry thành công, báo thêm attempt error rate và logical operation failure rate. Không đếm cùng một operation nhiều lần khi đánh giá kết quả nghiệp vụ.

## 14. Báo cáo mức độ ảnh hưởng và recovery

Một báo cáo có thể trình bày theo cấu trúc:

| Chỉ số | Kết quả cần ghi |
|---|---|
| Fault profile | Loại fault, target, thời lượng và run ID |
| Impact start/end | Mốc đầu tiên bị ảnh hưởng và mốc phục hồi theo định nghĩa |
| Downtime | Khoảng thời gian capability không đáp ứng SLI |
| Degradation window | Khoảng thời gian vẫn phục vụ nhưng latency/error/freshness suy giảm |
| Request errors | Tổng request hợp lệ, attempt lỗi và logical operation lỗi |
| User scope | Region, tenant, endpoint và nhóm client bị ảnh hưởng |
| Data loss | ACK transaction thiếu, thời điểm recovery point và số lượng |
| Data correctness | Duplicate, stale, invariant mismatch và unresolved operation |
| RTO actual | Từ user impact đến capability phục hồi theo tiêu chí |
| RPO actual | Khoảng dữ liệu có thể mất và số transaction thực tế bị thiếu |
| Stable recovery | Cửa sổ SLI ổn định, backlog và replication lag |
| Evidence | Dashboard, trace, log, marker manifest và checksum |

Phân biệt **observed**, **derived** và **estimated**. Ví dụ, request timestamp là observed; downtime được tính từ hai timestamp là derived; thời điểm bắt đầu impact trong sự cố không có probe có thể là estimated. Ghi nguồn và độ tin cậy của từng mốc.

## 15. Những sai lầm thường gặp

- **Dùng thời điểm routing đổi làm RTO:** người dùng có thể chưa hoàn tất được thao tác.
- **Dùng health check làm tiêu chí phục hồi:** process healthy không chứng minh nghiệp vụ đúng.
- **Chỉ đếm HTTP 5xx:** bỏ sót DNS/connect timeout, reset, response sai và thao tác quá chậm.
- **Gộp request với logical operation:** retry làm sai mẫu số và số giao dịch thất bại.
- **Coi timeout là giao dịch không commit:** server có thể đã ghi dữ liệu trước khi response bị mất.
- **Coi replica lag là RPO thực tế:** cần promote/restore và đối chiếu dữ liệu sau phục hồi.
- **Chỉ so sánh row count:** cùng số bản ghi vẫn có thể thiếu hoặc trùng giao dịch khác nhau.
- **Không đo partial outage:** một region hoặc capability có thể lỗi dù availability tổng vẫn cao.
- **Dừng probe sau request thành công đầu tiên:** bỏ sót flapping và backlog chưa drain.
- **Không kiểm tra dữ liệu nền:** API có thể phục hồi trước khi queue và workflow hội tụ.
- **Bỏ qua unresolved operations:** kết luận data loss hoặc success quá sớm.
- **Không ghi sai số clock:** timeline giữa client, control plane và database có thể sai thứ tự.
- **Không lưu baseline và manifest:** không có cơ sở chứng minh giao dịch nào bị mất hoặc dữ liệu nào đã thay đổi.
- **Báo một con số recovery duy nhất:** che giấu thời gian phục hồi chức năng, capacity và dữ liệu khác nhau.

## 16. Quy trình đo gián đoạn, lỗi, dữ liệu mất và phục hồi

1. **Chọn capability và user journey:** định nghĩa thao tác cần bảo vệ, phạm vi người dùng và điều kiện thành công.
2. **Chốt SLI/SLO và RTO/RPO:** thống nhất đơn vị request/operation, cửa sổ đo và recovery semantics.
3. **Thiết lập baseline:** đo availability, latency, error rate, queue, replica và trạng thái dữ liệu.
4. **Tạo manifest:** lưu operation ID, idempotency key, transaction marker và danh sách giao dịch đã ACK.
5. **Định nghĩa timeline:** fault start, first impact, detection, mitigation, first success, recovery và stable window.
6. **Tiêm fault:** dùng một kịch bản có phạm vi, thời lượng và guardrail rõ ràng.
7. **Thu kết quả liên tục:** request outcome, attempt, operation state, backend, telemetry và control action.
8. **Xác minh recovery:** probe hành trình người dùng, latency, error rate, capacity và queue drain.
9. **Đối soát dữ liệu:** kiểm tra ACK transaction, missing/duplicate, version, checksum và invariant.
10. **Tính RTO/RPO actual:** dùng các mốc và recovery point đã chứng minh; báo cả số operation bị ảnh hưởng.
11. **Xác minh ổn định và cleanup:** gỡ fault, kiểm tra routing/replica, tiếp tục probe trong cửa sổ quy định.
12. **Báo cáo:** lưu bằng chứng, sai số, giả định, giới hạn và hành động khắc phục.

Luồng tổng quát:

```mermaid
flowchart TD
    A[Chọn user journey và SLI/SLO] --> B[Chốt RTO/RPO và điều kiện thành công]
    B --> C[Baseline và transaction manifest]
    C --> D[Tiêm fault có kiểm soát]
    D --> E[Đo impact, error và timeline]
    E --> F[Failover/restore và user recovery]
    F --> G[Đối soát transaction và dữ liệu]
    G --> H[Tính RTO/RPO thực tế]
    H --> I[Stable window, cleanup và báo cáo]
```

## 17. Tiêu chí hoàn tất và bằng chứng cần lưu

Một bài kiểm thử có thể được đánh giá lại khi báo cáo có đủ:

- Capability, user journey, phạm vi người dùng và điều kiện thành công.
- SLI/SLO, RTO/RPO mục tiêu và cách định nghĩa downtime.
- Fault profile, run ID, target, thời điểm và điều kiện dừng.
- Timeline có nguồn cho first impact, detection, mitigation, first success, recovery và stable recovery.
- Tổng request hợp lệ, attempt, logical operation, lỗi, pending và unresolved.
- Phân rã impact theo endpoint, vùng, tenant và client group.
- Manifest giao dịch đã ACK, transaction marker, sequence và recovery point.
- Số giao dịch mất, duplicate, sai lệch và unresolved sau failover/restore.
- RTO actual, RPO actual, error rate và thời gian backlog drain.
- Log, metric, trace, probe result, checksum và nguồn dữ liệu oracle.
- Clock source, sai số timestamp, giả định và giới hạn telemetry.
- Kết quả cleanup và xác minh không còn fault hoặc trạng thái chuyển đổi dở dang.

Kết luận phải nêu rõ mục tiêu nào đạt, mục tiêu nào không đạt và bằng chứng nào hỗ trợ kết luận. Nếu chỉ đo được routing update mà chưa có user-facing success, chưa thể khẳng định RTO nghiệp vụ đã đạt. Nếu chưa đối chiếu giao dịch đã ACK sau restore, chưa thể kết luận RPO thực tế. Nếu còn operation unresolved, phải giữ rõ trạng thái đó và tiếp tục reconciliation.

Đo gián đoạn, lỗi, dữ liệu mất và thời gian phục hồi thực tế giúp biến một bài failover thành bằng chứng về khả năng phục vụ và bảo toàn dữ liệu. Khi xác định đúng cửa sổ impact, phân biệt request với logical operation, đối chiếu transaction đã xác nhận và xác minh dịch vụ ổn định sau phục hồi, nhóm có thể đánh giá RTO/RPO bằng kết quả người dùng và dữ liệu thực tế thay vì chỉ dựa trên trạng thái hạ tầng.
